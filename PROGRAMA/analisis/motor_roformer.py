# -*- coding: utf-8 -*-
"""
motor_roformer.py - (22-dic, mejora 2575) La voz sola con Mel-Band RoFormer, para voz_limpia.py. NO corre dentro del
programa: lo arranca voz_limpia con el Python del motor de IA (torch con CUDA).

La red es la de Wang, Lu y Kong (arXiv 2310.01809), escrita aquí solo para separar; los pesos, los de Kim Jensen
(MelBandRoformer.ckpt, MIT). MEDIDO en 16 trozos del XV del 19-dic (10 min): unos 5 s por minuto de audio y 2,6 GB.

    python motor_roformer.py <tarea.json>
    tarea: {"modelo": <ckpt>, "ffmpeg": <ruta>, "resto_db": -18, "libre_gb": 3.5,
            "tramos": [{"ruta", "ini", "fin", "sale": <wav>}]}
Una línea JSON por tramo: {"sale", "voz_db", "resto_db"} o {"sale", "error"}; {"error"} si no puede empezar; {"fin": 1}.
"""
import json
import os
import subprocess
import sys

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

SR, N_FFT, SALTO, BANDAS = 44100, 2048, 441, 60
DIM, CAPAS, CABEZAS, DIM_C = 384, 6, 8, 64
TROZO_S, SOLAPE, LOTE = 8.0, 2, 2
SIN_VENTANA = 0x08000000 if os.name == "nt" else 0


def _bandas_mel():
    """Qué frecuencias entran en cada banda mel (escala de Slaney, la de librosa.filters.mel): matriz de sí/no."""
    def a_mel(f):
        f = np.asarray(f, float)
        return np.where(f >= 1000.0, 15.0 + np.log(np.maximum(f, 1e-9) / 1000.0) / (np.log(6.4) / 27.0), f * 3 / 200.0)

    def a_hz(m):
        return np.where(m >= 15.0, 1000.0 * np.exp(np.log(6.4) / 27.0 * (m - 15.0)), m * 200.0 / 3)
    frec = np.linspace(0, SR / 2.0, 1 + N_FFT // 2)
    p = a_hz(np.linspace(a_mel(0.0), a_mel(SR / 2.0), BANDAS + 2))
    d, r = np.diff(p), p[:, None] - frec[None]
    w = np.maximum(0, np.minimum(-r[:-2] / d[:-1, None], r[2:] / d[1:, None])).astype(np.float32)
    w *= (2.0 / (p[2:] - p[:-2]))[:, None].astype(np.float32)
    w[0, 0] = w[-1, -1] = 1.0
    return torch.from_numpy(w > 0)


class Norma(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.esc = d ** 0.5
        self.gamma = nn.Parameter(torch.ones(d))

    def forward(self, x):
        return F.normalize(x, dim=-1) * self.esc * self.gamma


class Giro(nn.Module):
    """La posición de cada trozo, girando la mitad de los valores (rotary embedding)."""
    def __init__(self, d):
        super().__init__()
        self.freqs = nn.Parameter(1.0 / (10000 ** (torch.arange(0, d, 2).float() / d)))

    def forward(self, x):
        n = torch.arange(x.shape[-2], device=x.device, dtype=torch.float32)
        f = (n[:, None] * self.freqs.float()[None]).repeat_interleave(2, -1)
        a, b = x[..., 0::2], x[..., 1::2]
        return x * f.cos().to(x.dtype) + torch.stack((-b, a), -1).flatten(-2) * f.sin().to(x.dtype)


class Atencion(nn.Module):
    def __init__(self, d, giro):
        super().__init__()
        self.rotary_embed = giro
        self.norm = Norma(d)
        self.to_qkv = nn.Linear(d, CABEZAS * DIM_C * 3, bias=False)
        self.to_gates = nn.Linear(d, CABEZAS)
        self.to_out = nn.Sequential(nn.Linear(CABEZAS * DIM_C, d, bias=False), nn.Dropout(0.0))

    def forward(self, x):
        x = self.norm(x)
        b, n, _ = x.shape
        q, k, v = self.to_qkv(x).view(b, n, 3, CABEZAS, DIM_C).permute(2, 0, 3, 1, 4)
        o = F.scaled_dot_product_attention(self.rotary_embed(q), self.rotary_embed(k), v)
        o = o * self.to_gates(x).permute(0, 2, 1)[..., None].sigmoid()
        return self.to_out(o.transpose(1, 2).reshape(b, n, -1))


class Paso(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.net = nn.Sequential(Norma(d), nn.Linear(d, d * 4), nn.GELU(), nn.Dropout(0.0), nn.Linear(d * 4, d),
                                 nn.Dropout(0.0))

    def forward(self, x):
        return self.net(x)


class Bloque(nn.Module):
    def __init__(self, d, giro):
        super().__init__()
        self.layers = nn.ModuleList([nn.ModuleList([Atencion(d, giro), Paso(d)])])
        self.norm = Norma(d)

    def forward(self, x):
        for atiende, piensa in self.layers:
            x = atiende(x) + x
            x = piensa(x) + x
        return self.norm(x)


class Bandas(nn.Module):
    def __init__(self, d, entradas):
        super().__init__()
        self.entradas = entradas
        self.to_features = nn.ModuleList([nn.Sequential(Norma(e), nn.Linear(e, d)) for e in entradas])

    def forward(self, x):
        return torch.stack([f(p) for p, f in zip(x.split(self.entradas, -1), self.to_features)], -2)


class Mascara(nn.Module):
    def __init__(self, d, entradas, prof=2):
        super().__init__()
        self.to_freqs = nn.ModuleList()
        for e in entradas:
            dims, capas = (d,) + (d * 4,) * prof + (e * 2,), []
            for i in range(len(dims) - 1):
                capas.append(nn.Linear(dims[i], dims[i + 1]))
                if i < len(dims) - 2:
                    capas.append(nn.Tanh())
            self.to_freqs.append(nn.Sequential(nn.Sequential(*capas), nn.GLU(dim=-1)))

    def forward(self, x):
        return torch.cat([f(b) for b, f in zip(x.unbind(-2), self.to_freqs)], -1)


class VozRoformer(nn.Module):
    """El sonido estéreo -> la voz sola: una máscara para cada frecuencia en cada momento."""
    def __init__(self):
        super().__init__()
        m = _bandas_mel()
        idx = torch.arange(m.shape[1])[None].expand(BANDAS, -1)[m]
        self.register_buffer("idx", (idx[:, None] * 2 + torch.arange(2)).flatten(), persistent=False)
        self.register_buffer("cuantas", m.sum(0).repeat_interleave(2).float(), persistent=False)
        entradas = [int(4 * n) for n in m.sum(1)]                       # 2 canales x (parte real, imaginaria)
        en_tiempo, en_frec = Giro(DIM_C), Giro(DIM_C)
        self.layers = nn.ModuleList([nn.ModuleList([Bloque(DIM, en_tiempo), Bloque(DIM, en_frec)])
                                     for _ in range(CAPAS)])
        self.band_split = Bandas(DIM, entradas)
        self.mask_estimators = nn.ModuleList([Mascara(DIM, entradas)])

    def forward(self, a):                                               # a: (lote, 2, muestras) a 44,1 kHz
        b, c, n = a.shape
        v = torch.hann_window(N_FFT, device=a.device)
        e = torch.stft(a.reshape(-1, n).float(), N_FFT, SALTO, N_FFT, v, return_complex=True)
        fr, t = e.shape[-2:]
        e = e.view(b, c, fr, t).transpose(1, 2).reshape(b, fr * c, t)
        x = torch.view_as_real(e[:, self.idx]).permute(0, 2, 1, 3).flatten(2)
        x = self.band_split(x.to(next(self.band_split.parameters()).dtype))
        for por_tiempo, por_frec in self.layers:
            q = x.shape
            x = por_tiempo(x.transpose(1, 2).reshape(-1, q[1], DIM)).view(b, q[2], q[1], DIM).transpose(1, 2)
            x = por_frec(x.reshape(-1, q[2], DIM)).view(q)
        m = self.mask_estimators[0](x).float()
        m = torch.view_as_complex(m.view(b, t, -1, 2).transpose(1, 2).contiguous())
        suma = torch.zeros_like(e).index_add_(1, self.idx, m)           # las bandas se pisan: la media de sus máscaras
        e = e * (suma / self.cuantas.clamp(min=1e-8)[None, :, None])
        e = e.view(b, fr, c, t).transpose(1, 2).reshape(b * c, fr, t)
        return torch.istft(e, N_FFT, SALTO, N_FFT, v, length=n).view(b, c, n)


def cargar(ckpt, disp):
    m = VozRoformer()
    d = torch.load(ckpt, map_location="cpu", weights_only=True)
    faltan, sobran = m.load_state_dict(d.get("state_dict", d), strict=False)
    if faltan or sobran:
        raise RuntimeError("el modelo no cuadra: faltan %s, sobran %s" % (faltan[:4], sobran[:4]))
    return m.eval().to(disp)


@torch.inference_mode()
def separar(m, a, disp):
    """a: (2, muestras) float32 a 44,1 kHz -> la voz sola, igual de larga: trozos de 8 s que se pisan con fundido."""
    largo = int(TROZO_S * SR)
    paso = largo // SOLAPE
    borde, n = largo - paso, a.shape[-1]
    x = torch.from_numpy(np.array(a, np.float32))
    x = F.pad(x[None], (borde, borde + (paso - n % paso) % paso), mode="reflect" if n > borde + paso else "constant")[0]
    out, peso = torch.zeros_like(x), torch.zeros(x.shape[-1])
    ven = torch.hann_window(largo) + 1e-4
    inicios = list(range(0, x.shape[-1] - 1, paso))
    for k in range(0, len(inicios), LOTE):
        grupo = inicios[k:k + LOTE]
        y = torch.stack([F.pad(x[:, i:i + largo], (0, max(0, i + largo - x.shape[-1]))) for i in grupo]).to(disp)
        for i, q in zip(grupo, m(y).float().cpu()):
            j = min(largo, x.shape[-1] - i)
            out[:, i:i + j] += q[:, :j] * ven[:j]
            peso[i:i + j] += ven[:j]
    return (out / peso.clamp(min=1e-4))[:, borde:borde + n].numpy()


def leer(ffmpeg, ruta, ini, fin, sr=SR):
    # aresample: en muchos videos de celular el sonido empieza 0,08-0,17 s después que la imagen (MEDIDO: 22 de 50 tomas);
    # sin ese silencio delante, la voz del principio de la toma iría adelantada a la boca. atrim en vez de «-ss»: al saltar
    # dentro de un AAC, ffmpeg cae hasta 39 ms antes o después (MEDIDO); leído desde el principio, en su muestra
    corte = "aresample=async=1:first_pts=0,atrim=start=%.3f:end=%.3f" % (ini, fin)
    r = subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-t", "%.3f" % (fin + 0.5), "-i", ruta, "-map", "0:a:0",
                        "-af", corte, "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True,
                       creationflags=SIN_VENTANA)
    x = np.frombuffer(r.stdout[:len(r.stdout) // 8 * 8], np.float32).reshape(-1, 2).T.copy()
    nivel = np.sqrt((x ** 2).mean(1)) + 1e-9 if x.size else np.ones(2)
    if nivel.min() < nivel.max() * 0.05:                                # un canal muerto: el vivo a los dos lados
        x[int(nivel.argmin())] = x[int(nivel.argmax())]
    return x


def guardar(ffmpeg, ruta, x, sr=SR):
    """WAV de 48 kHz y 24 bits (como lo quiere DaVinci), entero o nada: se escribe aparte y se cambia de nombre."""
    tmp = ruta + ".tmp.wav"
    r = subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
                        "-ar", "48000", "-c:a", "pcm_s24le", tmp], input=x.T.astype(np.float32).tobytes(),
                       capture_output=True, creationflags=SIN_VENTANA)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-200:])
    os.replace(tmp, ruta)


def decir(**k):
    sys.stdout.write(json.dumps(k) + "\n")
    sys.stdout.flush()


def main(tarea):
    libre = torch.cuda.mem_get_info()[0] / 2.0 ** 30 if torch.cuda.is_available() else 0.0
    disp = tarea.get("disp") or ("cuda" if libre >= float(tarea.get("libre_gb") or 0) else "")
    if not disp:
        decir(error="sin sitio en la tarjeta (%.1f GB libres)" % libre)
        return
    m = cargar(tarea["modelo"], disp)
    db = lambda z: round(20 * float(np.log10(np.sqrt((z ** 2).mean()) + 1e-9)), 1)
    for t in tarea["tramos"]:
        try:
            x = leer(tarea["ffmpeg"], t["ruta"], t["ini"], t["fin"])
            if x.shape[1] < SR // 2:
                raise RuntimeError("sin audio")
            v = separar(m, x, disp)
            guardar(tarea["ffmpeg"], t["sale"], v + (x - v) * 10 ** (float(tarea["resto_db"]) / 20.0))
            decir(sale=t["sale"], voz_db=db(v), resto_db=db(x - v))
        except Exception as ex:
            decir(sale=t["sale"], error=("%s: %s" % (ex.__class__.__name__, ex))[:200])


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        main(json.load(f))
    decir(fin=1)

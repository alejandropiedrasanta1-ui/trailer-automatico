# -*- coding: utf-8 -*-
"""
motor_isolator.py - (25-dic) La voz sola con Voice Isolator 1.5 (Inworld AI, 22-dic-2026), para voz_limpia.py. NO corre
dentro del programa: lo arranca voz_limpia con el Python del motor de IA (torch con CUDA).

Quita lo que rodea a la voz (música, gente, viento, ruido) a 48 kHz y deja la voz EN SU LUGAR, con el eco natural del sitio:
no suena a estudio. La red está escrita aquí, solo para separar y sin compilar nada (el paquete de sus autores pide Triton o
mamba-ssm para ir rápido, que no hay en Windows); da lo mismo que la suya (probar_voz_limpia.py --igual).

  Red y pesos: inworld-ai/voice-isolator, Copyright 2026 Inworld AI, licencia Apache-2.0 (su copia y su NOTICE van junto al
  modelo). Aquí: reescrita y recortada (Apache-2.0, sección 4b).

    python motor_isolator.py <tarea.json>
    tarea: {"modelo": <denoiser.safetensors>, "ffmpeg": <ruta>, "resto_db": -18, "libre_gb": 3, "voces": "todas",
            "sin_eco": <pesos de motor_sineco, o None>,
            "tramos": [{"ruta", "ini", "fin", "sale": <wav>, "resto_db", "deja": [[a, b]], "deja_db"}]}
resto_db: cuánto se baja lo que rodea a la voz; en los segundos «deja» de la toma (aplausos, risas) solo deja_db.
Una línea JSON por tramo: {"sale", "voz_db", "resto_db", "eco"} o {"sale", "error"}; {"error"} si no puede empezar; {"fin": 1}.
"""
import json
import math
import os
import struct
import sys

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voz_archivo import COME_MAX, decir, guardar, leer, limpio, retumba, se_come  # noqa: E402

SR, N_FFT, SALTO, ANCHO, CABEZAS = 48000, 2048, 480, 512, 8
ESTADO, CONV, TOPE_RESIDUO = 16, 4, 0.5
TROZO_S, SOLAPE_S = 8.0, 2.0
BLOQUE, BLOQUE_BYTES = 64, 1 << 28      # cuántos cuadros se preparan juntos al recorrer el tiempo
VOCES = {"principal": 0, "todas": 1}    # quien más se oye, o todos los que hablan


def _bandas():
    """Las 46 bandas (principio, fin) en que se parte cada cuadro: finas abajo y anchas arriba."""
    n, hz, out, i = N_FFT // 2 + 1, SR / N_FFT, [], 0
    for ancho, hasta in ((100, 1000), (250, 4000), (500, 8000), (1000, 16000), (2000, 24000)):
        w, tope = max(1, round(ancho / hz)), min(n, round(hasta / hz))
        while i < tope:
            out.append((i, min(i + w, tope)))
            i = out[-1][1]
    return out + ([(i, n)] if i < n else [])


def _atiende(qkv, giro, exclusiva):
    """La atención de siempre; con «exclusiva», a cada trozo se le quita lo que ya sabía de sí mismo."""
    b, n, _ = qkv.shape
    q, k, v = qkv.view(b, n, 3, CABEZAS, -1).permute(2, 0, 3, 1, 4).unbind(0)
    if giro:
        m = q.shape[-1] // 2
        ang = torch.outer(torch.arange(n, device=q.device, dtype=torch.float32),
                          10000.0 ** (-torch.arange(0, m, device=q.device, dtype=torch.float32) / m))
        c, s = ang.cos().to(q.dtype), ang.sin().to(q.dtype)
        q, k = (torch.cat((x[..., :m] * c - x[..., m:] * s, x[..., :m] * s + x[..., m:] * c), -1) for x in (q, k))
    o = F.scaled_dot_product_attention(q, k, v)
    if exclusiva:
        o32, v32 = o.float(), v.float()
        o = (o32 - (o32 * v32).sum(-1, keepdim=True) / (v32 * v32).sum(-1, keepdim=True).clamp_min(1e-6) * v32).to(o.dtype)
    return o.transpose(1, 2).reshape(b, n, -1)


class _EnTiempo(nn.Module):
    def __init__(self):
        super().__init__()
        self.norm1, self.norm2 = nn.LayerNorm(ANCHO), nn.LayerNorm(ANCHO)
        self.attn = nn.ModuleDict({"qkv": nn.Linear(ANCHO, 3 * ANCHO), "proj": nn.Linear(ANCHO, ANCHO)})
        self.ffn = nn.Sequential(nn.Linear(ANCHO, 4 * ANCHO), nn.GELU(), nn.Identity(), nn.Linear(4 * ANCHO, ANCHO))

    def forward(self, x):
        x = x + self.attn["proj"](_atiende(self.attn["qkv"](self.norm1(x)), True, True))
        return x + self.ffn(self.norm2(x))


class _EnBandas(nn.Module):
    def __init__(self):
        super().__init__()
        self.self_attn = nn.MultiheadAttention(ANCHO, CABEZAS, batch_first=True)
        self.linear1, self.linear2 = nn.Linear(ANCHO, 4 * ANCHO), nn.Linear(4 * ANCHO, ANCHO)
        self.norm1, self.norm2 = nn.LayerNorm(ANCHO), nn.LayerNorm(ANCHO)

    def forward(self, x):
        a = self.self_attn
        x = x + a.out_proj(_atiende(F.linear(self.norm1(x), a.in_proj_weight, a.in_proj_bias), False, False))
        return x + self.linear2(F.gelu(self.linear1(self.norm2(x))))


class _Atencion(nn.Module):
    def __init__(self):
        super().__init__()
        self.time_transformer, self.band_transformer = _EnTiempo(), _EnBandas()

    def forward(self, x):                               # x: (lote, bandas, cuadros, ancho)
        b, n, t, d = x.shape
        x = self.time_transformer(x.reshape(b * n, t, d)).view(b, n, t, d).transpose(1, 2)
        return self.band_transformer(x.reshape(b * t, n, d)).view(b, t, n, d).transpose(1, 2)


def recorrer(u, paso, a, b, c, d, z):
    """El recorrido de Mamba, cuadro a cuadro: h = exp(paso·a)·h + paso·b·u, y = c·h + d·u, con su compuerta z. Una sola
    orden a la tarjeta por cuadro (lo demás se prepara y se cierra por bloques): por eso no hace falta compilar nada."""
    u, paso, b, c = (x.float().transpose(0, 1) for x in (u, paso, b, c))        # el tiempo, delante: cada cuadro, seguido
    cabe = max(1, min(BLOQUE, BLOQUE_BYTES // max(1, u.shape[1] * a.numel() * 4)))
    ys, h = [], None
    for i in range(0, u.shape[0], cabe):
        p = paso[i:i + cabe].contiguous()
        cae = torch.exp(p[..., None] * a)
        entra = (p * u[i:i + cabe])[..., None] * b[i:i + cabe, :, None, :]
        for x, q in zip(cae.unbind(0), entra.unbind(0)):
            h = q if h is None else q.addcmul_(x, h)
        ys.append((entra * c[i:i + cabe, :, None, :]).sum(-1))
        h = h.clone()
    return (torch.cat(ys) + u * d).transpose(0, 1) * F.silu(z.float())


class Mamba(nn.Module):
    def __init__(self, ancho=ANCHO, abre=2):
        super().__init__()
        dentro, self.rango = abre * ancho, math.ceil(ancho / 16)
        self.in_proj = nn.Linear(ancho, 2 * dentro, bias=False)
        self.conv1d = nn.Conv1d(dentro, dentro, CONV, groups=dentro, padding=CONV - 1)
        self.x_proj = nn.Linear(dentro, self.rango + 2 * ESTADO, bias=False)
        self.dt_proj = nn.Linear(self.rango, dentro)
        self.A_log = nn.Parameter(torch.zeros(dentro, ESTADO))
        self.D = nn.Parameter(torch.ones(dentro))
        self.out_proj = nn.Linear(dentro, ancho, bias=False)

    def forward(self, x):
        xz = self.in_proj(x)
        u, z = xz.chunk(2, -1)
        v = u.transpose(1, 2)
        v = F.conv1d(v, self.conv1d.weight.to(v.dtype), self.conv1d.bias.to(v.dtype), padding=CONV - 1, groups=v.shape[1])
        u = F.silu(v[..., :x.shape[1]]).transpose(1, 2)
        dt, b, c = self.x_proj(u).split([self.rango, ESTADO, ESTADO], -1)
        paso = F.softplus(F.linear(dt, self.dt_proj.weight).float() + self.dt_proj.bias.float())
        return self.out_proj(recorrer(u, paso, -torch.exp(self.A_log.float()), b, c, self.D.float(), z).to(xz.dtype))


class IdaYVuelta(nn.Module):
    """Mamba hacia delante y hacia atrás, juntas."""
    def __init__(self, ancho=ANCHO, abre=2):
        super().__init__()
        self.forward_blocks, self.backward_blocks = Mamba(ancho, abre), Mamba(ancho, abre)
        self.output_proj, self.norm = nn.Linear(2 * ancho, ancho), nn.LayerNorm(ancho)

    def forward(self, x):
        return self.norm(self.output_proj(torch.cat((self.forward_blocks(x) + x,
                                                     self.backward_blocks(x.flip(1)).flip(1) + x), -1)))


class _Mamba2(nn.Module):
    def __init__(self):
        super().__init__()
        self.time_mamba, self.freq_mamba = IdaYVuelta(), IdaYVuelta()

    def forward(self, x):
        b, n, t, d = x.shape
        x = x.reshape(b * n, t, d)
        x = (x + self.time_mamba(x)).view(b, n, t, d).transpose(1, 2).reshape(b * t, n, d)
        return (x + self.freq_mamba(x)).view(b, t, n, d).transpose(1, 2).contiguous()


class _Salida(nn.Module):
    """De cada banda, una máscara y un retoque para cada frecuencia."""
    def __init__(self, bandas):
        super().__init__()
        self.condition = nn.Linear(2, 2 * ANCHO)
        self.heads = nn.ModuleList([nn.Sequential(nn.LayerNorm(ANCHO), nn.Linear(ANCHO, ANCHO), nn.GELU(),
                                                  nn.Linear(ANCHO, 4 * (b - a))) for a, b in bandas])

    def forward(self, x):
        b, _, t, _ = x.shape
        esc, mas = self.condition(torch.tensor([1.0, 0.0], device=x.device)).chunk(2, -1)
        x = x * (1 + esc) + mas
        return torch.cat([h(x[:, i]).float().view(b, t, -1, 4) for i, h in enumerate(self.heads)], 2).transpose(1, 2)


class VozSola(nn.Module):
    """El sonido (mono, 48 kHz) -> la voz sola. Lo del modelo que separa canciones no se carga: aquí se limpia a quien habla."""
    def __init__(self, con_mando=True):
        super().__init__()
        self.bandas = _bandas()
        self.encoders = nn.ModuleList([nn.Sequential(nn.LayerNorm(2 * (b - a)), nn.Linear(2 * (b - a), ANCHO))
                                       for a, b in self.bandas])
        self.band_embedding = nn.Parameter(torch.zeros(len(self.bandas), ANCHO))
        self.blocks = nn.ModuleList([_Mamba2() if i % 2 else _Atencion() for i in range(7)])
        self.denoise_decoder = _Salida(self.bandas)
        self.policy_embedding = nn.Embedding(2, ANCHO) if con_mando else None
        self.quien = VOCES["todas"]

    def forward(self, a):                               # a: (lote, muestras)
        v = torch.hann_window(N_FFT, device=a.device)
        with torch.autocast(a.device.type, enabled=False):
            e = torch.stft(a.float(), N_FFT, SALTO, window=v, center=True, return_complex=True,
                           pad_mode="reflect" if a.shape[-1] > N_FFT // 2 else "constant")
        p = torch.view_as_real(e).transpose(1, 2)
        x = torch.stack([f(p[:, :, i:j].flatten(2)) for (i, j), f in zip(self.bandas, self.encoders)], 1)
        x = x + self.band_embedding[None, :, None]
        if self.policy_embedding is not None:
            x = x + self.policy_embedding.weight[self.quien][None, None, None]
        for b in self.blocks:
            x = b(x)
        r = self.denoise_decoder(x)
        with torch.autocast(a.device.type, enabled=False):
            mas = torch.tanh(r[..., 2:].contiguous())
            mas = mas / torch.linalg.vector_norm(mas, dim=-1, keepdim=True).clamp(min=1) * (TOPE_RESIDUO * e.abs()[..., None])
            e = e * torch.view_as_complex((2 * torch.tanh(r[..., :2])).contiguous()) + torch.view_as_complex(mas)
            return a + torch.istft(e, N_FFT, SALTO, window=v, center=True, length=a.shape[-1])


def leer_pesos(ruta, quita=()):
    """{nombre: tensor} de un .safetensors, sin librerías: su cabecera es un JSON y detrás van los números."""
    tipos = {"F32": torch.float32, "F16": torch.float16, "BF16": torch.bfloat16}
    with open(ruta, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        cab = json.loads(f.read(n))
        cab.pop("__metadata__", None)
        out = {}
        for k, t in cab.items():
            if not k.startswith(tuple(quita)):
                f.seek(8 + n + t["data_offsets"][0])
                b = bytearray(f.read(t["data_offsets"][1] - t["data_offsets"][0]))
                out[k] = torch.frombuffer(b, dtype=tipos[t["dtype"]]).reshape(t["shape"])
    return out


def cargar(ruta, disp):
    p = leer_pesos(ruta, ("vocals", "accompaniment", "stereo"))
    m = VozSola("policy_embedding.weight" in p)
    faltan, sobran = m.load_state_dict(p, strict=False)
    if faltan or sobran:
        raise RuntimeError("el modelo no cuadra: faltan %s, sobran %s" % (faltan[:4], sobran[:4]))
    return m.eval().to(disp)


@torch.inference_mode()
def separar(m, a, disp):
    """a: (muestras,) float32 a 48 kHz -> la voz sola, igual de larga: ventanas de 8 s que se pisan 2 con cruce; la última
    acaba en el final y mira hacia atrás (como sus autores)."""
    x, n = torch.from_numpy(np.array(a, np.float32)).to(disp), len(a)
    largo, pisa = int(TROZO_S * SR), int(SOLAPE_S * SR)

    def una(y):
        with torch.autocast(disp.split(":")[0], torch.bfloat16, enabled=disp.startswith("cuda")):
            return m(y[None])[0].float()
    if n <= largo:
        return una(x).cpu().numpy()
    out, peso = torch.zeros(n, device=disp), torch.zeros(n, device=disp)
    ini = list(range(0, n - largo, largo - pisa)) + [n - largo]
    for k, i in enumerate(ini):
        w = torch.ones(largo, device=disp)
        if k:
            e = ini[k - 1] + largo - pisa - i
            w[:e] = 0.0
            w[e:e + pisa] = torch.linspace(0.0, 1.0, pisa, device=disp)
        if i + largo < n:
            w[-pisa:] = torch.linspace(1.0, 0.0, pisa, device=disp)
        out[i:i + largo] += una(x[i:i + largo]) * w
        peso[i:i + largo] += w
    return (out / peso.clamp(min=1e-6)).cpu().numpy()


def _menos_eco(ruta, v, disp, red, todas=False):
    """(mejora 3057) (la misma voz con menos eco, a cuánto baja entonces el lugar), si retumba. (None, 0): si no, o si algo falla.
    todas (mejora 3075): también a quien habla en un salón o en un cuarto; ahí el lugar se queda como estaba, y si la red se comiera
    parte de lo dicho, esa voz va como la dejó el aislador."""
    nave = retumba(v)
    if not ruta or not disp.startswith("cuda") or not (nave or todas):
        return None, 0.0
    try:
        torch.cuda.empty_cache()
        if not red:
            import motor_sineco
            red.extend((motor_sineco, motor_sineco.cargar(ruta, disp)))
        seca = red[0].quitar(red[1], v, disp)
        if nave:
            return seca, red[0].LUGAR_DB
        return (None if se_come(v, seca) > COME_MAX else seca), 0.0
    except Exception:
        return None, 0.0
    finally:
        torch.cuda.empty_cache()


def main(tarea):
    libre = torch.cuda.mem_get_info()[0] / 2.0 ** 30 if torch.cuda.is_available() else 0.0
    disp = tarea.get("disp") or ("cuda" if torch.cuda.is_available() and libre >= float(tarea.get("libre_gb") or 0) else "")
    if not disp and torch.backends.mps.is_available():          # Mac con Apple Silicon: su propia tarjeta
        disp = "mps"
    if not disp:
        decir(error="sin sitio en la tarjeta (%.1f GB libres)" % libre)
        return
    m = cargar(tarea["modelo"], disp)
    m.quien = VOCES.get(tarea.get("voces"), VOCES["todas"])
    db, red = lambda z: round(20 * float(np.log10(np.sqrt((z ** 2).mean()) + 1e-9)), 1), []
    for t in tarea["tramos"]:
        try:
            x = leer(tarea["ffmpeg"], t["ruta"], t["ini"], t["fin"], SR)
            if x.shape[1] < SR // 2:
                raise RuntimeError("sin audio")
            v = separar(m, x.mean(0), disp)
            seca, baja = _menos_eco(tarea.get("sin_eco"), v, disp, red, bool(tarea.get("eco_todas")))
            t = dict(t, resto_db=min(float(t.get("resto_db", tarea["resto_db"])), baja))
            guardar(tarea["ffmpeg"], t["sale"], limpio(t, x, v, tarea["resto_db"], SR, seca), SR)
            decir(sale=t["sale"], voz_db=db(v), resto_db=db(x - v), eco=int(seca is not None))
        except Exception as ex:
            decir(sale=t["sale"], error=("%s: %s" % (ex.__class__.__name__, ex))[:200])


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as _f:
        main(json.load(_f))
    decir(fin=1)

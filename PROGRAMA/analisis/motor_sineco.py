# -*- coding: utf-8 -*-
"""
motor_sineco.py - (25-dic, mejora 3057) Los votos y la prédica con menos eco de iglesia, para motor_isolator.py (mismo proceso, con el
Python del motor de IA): la voz que él ya separó pasa por RE-USE, que le quita la cola que deja la nave.

RE-USE (NVIDIA, 2026, licencia OpenMDW-1.1; 0,04 GB, su licencia va junto al modelo). La red está escrita aquí, con el Mamba de
motor_isolator (la de sus autores pide mamba-ssm, que no hay en Windows). MEDIDO en cinco trozos de la ceremonia de la boda 62, con
lo que guarda el programa:
  - el eco: 0,15 s después de cada frase (90 finales) queda a -19 dB de la voz; con el eco, a -9;
  - el timbre: el cuerpo de la voz (200-400 Hz) no cambia, lo grave baja 2,4 dB y de 400 Hz para arriba sube 3 o 4: más clara y más
    cerca, no hueca (sin huecos: lo que más se aparta un tercio de octava de lo de al lado son 2,8 dB);
  - las palabras: Cohere falla 31 de 236 de texto sabido; con el eco, 23. Lo que se dice muy bajito, como el final de los votos,
    queda 2 o 3 dB más bajo;
  - el tiempo: 0,65 s por segundo de voz y 2,3 GB, trabajando a 24 kHz. A 48 tarda el triple, y a 16 pierde más palabras.
"""
import os
import sys

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motor_isolator import SR, IdaYVuelta, leer_pesos  # noqa: E402

ANCHO, PASOS, HZ = 64, 30, 24000
N_FFT, SALTO = HZ // 25, HZ // 200              # cuadros de 40 ms cada 5
TROZO_S, PISA_S, LOTE = 4.0, 1.0, 2
# del eco y del lugar se deja esto: sin nada, una voz en la iglesia suena a estudio. MEDIDO en los votos: 0,15 s después de cada frase
# quedaba el eco 5 dB por debajo de la voz; así queda a 14 (con -10 y el lugar a -14, a 9: casi no se nota; sin dejar nada, a 22)
QUEDA_DB, LUGAR_DB = -18.0, -20.0


def _tres(conv):
    return nn.Sequential(conv, nn.InstanceNorm2d(ANCHO, affine=True), nn.PReLU(ANCHO))


class _Paso(nn.Module):
    """Mamba a lo largo del tiempo y luego a lo largo de las frecuencias."""
    def __init__(self):
        super().__init__()
        self.time_mamba, self.freq_mamba = IdaYVuelta(ANCHO, 4), IdaYVuelta(ANCHO, 4)

    def forward(self, x):
        b, c, t, f = x.shape
        x = x.permute(0, 3, 2, 1).reshape(b * f, t, c)
        x = (self.time_mamba(x) + x).view(b, f, t, c).permute(0, 2, 1, 3).reshape(b * t, f, c)
        return (self.freq_mamba(x) + x).view(b, t, f, c).permute(0, 3, 1, 2)


class _Agranda(nn.Module):
    def __init__(self, k, veces):
        super().__init__()
        self.veces, self.conv = veces, nn.Conv2d(ANCHO, ANCHO * veces, k)

    def forward(self, x):
        o = self.conv(F.pad(x, (1, 1, 0, 0)))
        b, n, h, w = o.shape
        return o.view(b, self.veces, n // self.veces, h, w).permute(0, 2, 3, 4, 1).reshape(b, n // self.veces, h, -1)


class _Densa(nn.Module):
    def __init__(self):
        super().__init__()
        self.dense_block = nn.ModuleList([_tres(nn.Conv2d(ANCHO * (i + 1), ANCHO, (3, 3), dilation=(2 ** i, 1),
                                                          padding=(2 ** i, 1))) for i in range(4)])

    def forward(self, x):
        todo = x
        for m in self.dense_block:
            x = m(todo)
            todo = torch.cat([x, todo], 1)
        return x


class _Entra(nn.Module):
    def __init__(self):
        super().__init__()
        self.dense_conv_1, self.dense_block = _tres(nn.Conv2d(2, ANCHO, 1)), _Densa()
        self.dense_conv_2 = _tres(nn.Conv2d(ANCHO, ANCHO, (1, 3), stride=(4, 2)))

    def forward(self, x):
        return self.dense_conv_2(self.dense_block(self.dense_conv_1(x)))


class _Sale(nn.Module):
    """Lo fuerte que suena cada frecuencia, o su fase."""
    def __init__(self, fase):
        super().__init__()
        self.dense_block, self.fase = _Densa(), fase
        self.up_conv1, self.up_conv2 = _tres(_Agranda((1, 3), 2)), _tres(_Agranda((1, 3), 4))
        if fase:
            self.phase_conv_r, self.phase_conv_i = nn.Conv2d(ANCHO, 1, 1), nn.Conv2d(ANCHO, 1, 1)
        else:
            self.final_conv = nn.Conv2d(ANCHO, 1, 1)

    def forward(self, x):
        x = self.up_conv2(self.up_conv1(self.dense_block(x)).permute(0, 1, 3, 2)).permute(0, 1, 3, 2)
        return torch.atan2(self.phase_conv_i(x).float(), self.phase_conv_r(x).float()) if self.fase else self.final_conv(x).float()


class SinEco(nn.Module):
    def __init__(self, pasos=PASOS):
        super().__init__()
        self.dense_encoder, self.TSMamba = _Entra(), nn.ModuleList([_Paso() for _ in range(pasos)])
        self.mask_decoder, self.phase_decoder = _Sale(False), _Sale(True)

    def forward(self, y):
        """y: (trozos, muestras) a HZ -> lo mismo, sin eco."""
        ven = torch.hann_window(N_FFT, device=y.device)
        e = torch.stft(y, N_FFT, SALTO, N_FFT, ven, center=True, return_complex=True)
        with torch.autocast(y.device.type, torch.bfloat16, enabled=y.is_cuda):
            x = torch.stack((torch.log1p(e.abs()), e.angle()), 1).transpose(2, 3)
            t, f = x.shape[2:]
            x = self.dense_encoder(F.pad(x, (0, 2, 0, 2)))
            for b in self.TSMamba:
                x = b(x)
            cuanto, fase = (d(x)[:, 0, :t, :f].transpose(1, 2) for d in (self.mask_decoder, self.phase_decoder))
        cuanto = torch.expm1(F.relu(cuanto))
        calla = (cuanto == 0).float().mean(1) > 0.5          # (como sus autores) un cuadro casi vacío, vacío del todo
        cuanto = cuanto.masked_fill(calla[:, None], 0.0)
        return torch.istft(torch.polar(cuanto, fase), N_FFT, SALTO, N_FFT, ven, center=True, length=y.shape[1])


def cargar(ruta, disp):
    m, p = SinEco(), leer_pesos(ruta)
    faltan, sobran = m.load_state_dict(p, strict=False)
    if faltan or sobran:
        raise RuntimeError("el modelo del eco no cuadra: faltan %s, sobran %s" % (faltan[:4], sobran[:4]))
    return m.eval().to(disp)


def _cambia_hz(x, de, a):
    """De una frecuencia de muestreo a otra, por su espectro (el motor no trae scipy ni torchaudio)."""
    n, m = len(x), int(round(len(x) * a / float(de)))
    f, g = np.fft.rfft(x), np.zeros(m // 2 + 1, complex)
    k = min(len(f), len(g))
    g[:k] = f[:k]
    return (np.fft.irfft(g, m) * m / n).astype(np.float32)


@torch.inference_mode()
def quitar(m, voz, disp):
    """voz: (muestras,) float32 a 48 kHz, ya separada -> la misma, igual de larga, con el eco a QUEDA_DB."""
    x = torch.from_numpy(_cambia_hz(voz, SR, HZ)).to(disp)
    n, largo, pisa = len(x), int(TROZO_S * HZ), int(PISA_S * HZ)
    x = F.pad(x, (0, max(0, largo - n)))
    ini = list(range(0, len(x) - largo, largo - pisa)) + [len(x) - largo]
    cruce = torch.ones(largo, device=disp)
    cruce[:pisa] = torch.linspace(0.001, 1.0, pisa, device=disp)
    cruce[-pisa:] = torch.linspace(1.0, 0.001, pisa, device=disp)
    out, peso = torch.zeros_like(x), torch.zeros_like(x)
    for k in range(0, len(ini), LOTE):
        for i, y in zip(ini[k:k + LOTE], m(torch.stack([x[i:i + largo] for i in ini[k:k + LOTE]]))):
            out[i:i + largo] += y * cruce
            peso[i:i + largo] += cruce
    seca = np.resize(_cambia_hz((out / peso)[:n].cpu().numpy(), HZ, SR), len(voz))
    return seca + voz * 10 ** (QUEDA_DB / 20.0)

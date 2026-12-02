"""Los dos avisos sonoros del programa (sonidos hechos por código + la voz de Windows en español):
AVISO_ERROR.wav = «dun dun» grave + «Por favor, revisa un error.»; AVISO_TERMINADO.wav = «pling» brillante + «Proyecto
terminado.». 48 kHz estéreo, pico a -1 dBFS. Uso: python hacer_avisos.py <carpeta_voces> <carpeta_salida>"""
import os
import subprocess
import sys
import wave

import numpy as np

SR = 48000
VOCES, SALIDA = sys.argv[1], sys.argv[2]


def leer_voz(ruta):
    tmp = ruta + ".48k.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", ruta, "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", tmp],
                   check=True)
    with wave.open(tmp) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768.0
    os.remove(tmp)
    i = np.flatnonzero(np.abs(x) > 0.01)           # sin silencio al principio ni al final
    return x[max(0, i[0] - 240):i[-1] + 2400] if len(i) else x


def env(n, ataque, caida):
    t = np.arange(n) / SR
    return np.minimum(1.0, t / ataque) * np.exp(-t / caida)


def nota_grave(f, dur):
    """Un golpe grave y redondo: fundamental + armónicos que se apagan antes (como un timbal suave)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k, a in ((1, 1.0), (2, 0.45), (3, 0.22), (4, 0.10), (0.5, 0.35)):
        s += a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / (0.55 / max(k, 1) ** 0.6))
    s *= env(n, 0.006, 0.9)
    return s


def campana(f, dur):
    """Un «pling» de campanita: parciales de campana (1, 2,76, 5,4, 8,9) con caída exponencial."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k, a, c in ((1.0, 1.0, 0.55), (2.76, 0.45, 0.25), (5.40, 0.22, 0.12), (8.93, 0.10, 0.06)):
        s += a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / c)
    return s * env(n, 0.002, 2.0)


def eco(x, ms=110, fb=0.28, veces=4):
    d = int(ms / 1000 * SR)
    y = np.concatenate([x, np.zeros(d * veces)])
    for k in range(1, veces + 1):
        y[d * k:d * k + len(x)] += x * (fb ** k)
    return y


def juntar(*partes):
    return np.concatenate(partes)


def silencio(s):
    return np.zeros(int(s * SR))


def guardar(x, nombre):
    x = x / (np.max(np.abs(x)) + 1e-9) * 10 ** (-1 / 20)
    est = np.stack([x, x], 1)
    os.makedirs(SALIDA, exist_ok=True)
    with wave.open(os.path.join(SALIDA, nombre), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((est * 32767).astype(np.int16).tobytes())
    print(nombre, "%.2f s" % (len(x) / SR))


# «dun dun»: re grave y luego la (más grave), con un poco de sala
dun = juntar(nota_grave(146.83, 0.42), silencio(0.06), nota_grave(110.0, 0.9))
dun = eco(dun, 120, 0.22, 3) * 0.95
voz_e = leer_voz(os.path.join(VOCES, "voz_error_sabina.wav"))
guardar(juntar(dun, silencio(0.25), voz_e * 0.9, silencio(0.3)), "AVISO_ERROR.wav")

# «pling»: mi agudo y si agudo (sube: «se logró»), con brillo
pling = campana(1318.5, 1.1)
pling[int(0.13 * SR):] += 0.85 * campana(1975.5, 1.1)[:len(pling) - int(0.13 * SR)]
pling = eco(pling, 90, 0.25, 3) * 0.7
voz_ok = leer_voz(os.path.join(VOCES, "voz_ok_sabina.wav"))
guardar(juntar(pling[:int(0.75 * SR)], voz_ok * 0.9, silencio(0.3)), "AVISO_TERMINADO.wav")

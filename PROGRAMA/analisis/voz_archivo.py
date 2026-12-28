# -*- coding: utf-8 -*-
"""
voz_archivo.py - (25-dic) Leer el sonido de un tramo de una toma y guardar la voz limpia: lo mismo para las IA que limpian
(motor_isolator, motor_roformer y motor_sineco, con el Python del motor de IA). Solo numpy y ffmpeg.
"""
import json
import os
import subprocess
import sys

import numpy as np

SIN_VENTANA = 0x08000000 if os.name == "nt" else 0
LEJOS_S, ANTES_S = 60.0, 10.0      # de un tramo más allá de LEJOS_S no se lee la toma desde el principio: desde ANTES_S antes
# el volumen: MEDIDO en 20 voces de la boda 62, 11 quedan por debajo de -28 LUFS (los votos, -39) y mezcla.nivelar sube 12 dB como
# mucho: se quedaban debajo de la canción. La voz sale de aquí a VOZ_DB o más; nunca se sube tanto que se oiga el lugar (PISO_DB)
VOZ_DB, PISO_DB, PICO_DB, SUBE_DB = -23.0, -38.0, -3.0, 24.0
REACCION_SOBRE_DB = 4.0            # un aplauso junto a la cámara, como mucho esto más fuerte que quien habla


def leer(ffmpeg, ruta, ini, fin, sr=48000):
    """(2, muestras) float32 de los segundos [ini, fin] de la toma, contados desde su primer cuadro."""
    # aresample: en muchos videos de celular el sonido empieza 0,08-0,17 s después que la imagen (MEDIDO: 22 de 50 tomas);
    # sin ese silencio delante, la voz del principio de la toma iría adelantada a la boca. atrim en vez de «-ss» hasta el sitio:
    # al saltar justo ahí dentro de un AAC, ffmpeg cae hasta 39 ms antes o después (MEDIDO). Saltando 10 s antes y contando con
    # atrim cae en su muestra (MEDIDO en 14 tomas AAC y 6 cortes con el sonido tarde): una ceremonia de una hora en una sola
    # toma ya no se lee entera por cada voz
    salto = ini - ANTES_S if ini > LEJOS_S else 0.0
    corte = "aresample=async=1:first_pts=0,atrim=start=%.3f:end=%.3f" % (ini - salto, fin - salto)
    r = subprocess.run([ffmpeg, "-v", "error", "-nostdin"] + (["-ss", "%.3f" % salto] if salto else [])
                       + ["-t", "%.3f" % (fin - salto + 0.5), "-i", ruta, "-map", "0:a:0", "-af", corte, "-ac", "2",
                          "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, creationflags=SIN_VENTANA)
    x = np.frombuffer(r.stdout[:len(r.stdout) // 8 * 8], np.float32).reshape(-1, 2).T.copy()
    nivel = np.sqrt((x ** 2).mean(1)) + 1e-9 if x.size else np.ones(2)
    if nivel.min() < nivel.max() * 0.05:                                # un canal muerto: el vivo a los dos lados
        x[int(nivel.argmin())] = x[int(nivel.argmax())]
    return x


def a_16k(x):
    """De 48 a 16 kHz, sin scipy ni torchaudio: por su espectro, con un respiro en las puntas."""
    n, aire = len(x) // 3, 4800
    y = np.pad(x[:n * 3], (aire, aire + (-(n * 3 + 2 * aire)) % 6))
    f = np.fft.rfft(y)[:len(y) // 6 + 1]
    f[-160:] *= np.linspace(1.0, 0.0, 160)
    return (np.fft.irfft(f, len(y) // 3) / 3.0)[aire // 3:aire // 3 + n].astype(np.float32)


def cola(x):
    """Cuánto retumba quien habla (x: mono a 16 kHz): (dB que cae en 0,16 s tras lo fuerte, qué parte de su vaivén late sílaba a
    sílaba -3 a 8 veces por segundo-, cuánto vaivén tiene). En una nave cae despacio y casi no late."""
    n = 320
    e = 10 * np.log10((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-10)
    alto = np.flatnonzero(e[:-8] > np.percentile(e, 80))
    cae = float(np.median(e[alto] - e[alto + 8])) if len(alto) else 9.0
    w = np.lib.stride_tricks.sliding_window_view(x, 1024)[::256] * np.hanning(1024)
    v = np.sqrt((np.abs(np.fft.rfft(w, axis=1))[:, 16:256] ** 2).sum(1))
    v = v / (v.mean() + 1e-9)
    q, f = np.abs(np.fft.rfft(v - v.mean())) ** 2, np.fft.rfftfreq(len(v), 256.0 / 16000)
    return cae, float(q[(f >= 3) & (f <= 8)].sum() / (q[(f > 0.3) & (f <= 20)].sum() + 1e-9)), float(v.std())


NAVE_S, NAVE_CAE_DB, NAVE_LATE = 8.0, 4.0, 0.17


def retumba(a):
    """¿Quien habla está en una nave que retumba? (a: la voz ya separada, mono a 48 kHz, el tramo entero) MEDIDO en 29 trozos de la
    boda 62: los 11 de la iglesia caen de 2,0 a 3,4 dB y laten del 10 al 15 %; de los demás, el que cae así late un 19 o más."""
    if len(a) < NAVE_S * 48000:
        return False
    cae, late, _vaiven = cola(a_16k(a))
    return cae < NAVE_CAE_DB and late < NAVE_LATE


COME_MAX = 0.06                # (mejora 3075) MEDIDO en cuatro voces de una boda: de 0 a 1,6 %


def se_come(antes, luego, sr=48000):
    """(25-dic, mejora 3075) Qué parte de lo que se dice (0-1) casi desaparece al quitar el eco: cuadros de 20 ms de voz fuerte que
    bajan más de 14 dB respecto a lo que baja el resto."""
    n = sr // 50
    a, b = [10 * np.log10((np.asarray(x)[:len(x) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-12) for x in (antes, luego)]
    alto = a > np.percentile(a, 95) - 18.0
    return float((a - b - np.median((a - b)[alto]) > 14.0)[alto].mean()) if alto.any() else 0.0


def guardar(ffmpeg, ruta, x, sr=48000):
    """WAV de 48 kHz y 24 bits (como lo quiere DaVinci), entero o nada: se escribe aparte y se cambia de nombre."""
    tmp = ruta + ".tmp.wav"
    r = subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
                        "-ar", "48000", "-c:a", "pcm_s24le", tmp], input=x.T.astype(np.float32).tobytes(),
                       capture_output=True, creationflags=SIN_VENTANA)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-200:])
    os.replace(tmp, ruta)


def lugar(t, n, resto_db, sr=48000):
    """Cuánto se deja de lo que rodea a la voz en cada muestra del tramo: poco, y donde la gente aplaude o ríe ([a, b] o
    [a, b, dB] de «deja»), casi todo."""
    g = np.full(n, 10 ** (float(t.get("resto_db", resto_db)) / 20.0), np.float32)
    poco, rampa = float(g[0]) if n else 0.0, 0.4
    for q in t.get("deja") or []:
        a, b, alto = q[0], q[1], 10 ** (float(q[2] if len(q) > 2 else t.get("deja_db", -2.0)) / 20.0)
        rampa = q[3] if len(q) > 3 else 0.4
        s = np.arange(n, dtype=np.float64) / sr + t["ini"]
        sube = np.clip(np.minimum((s - a) / rampa + 1.0, (b - s) / rampa + 1.0), 0.0, 1.0)
        g = np.maximum(g, (poco + (alto - poco) * (0.5 - 0.5 * np.cos(np.pi * sube))).astype(np.float32))
    return g


def _cuadros(x, sr):
    """La energía de cada 20 ms."""
    n = sr // 50
    return (x[:, :x.shape[1] // n * n].reshape(x.shape[0], -1, n) ** 2).mean((0, 2))


def habla_db(v, sr=48000):
    """A cuánto suena quien habla, sin contar sus silencios."""
    e = _cuadros(v, sr)
    return 10 * float(np.log10(e[e >= np.percentile(e, 95) * 0.01].mean() + 1e-12)) if len(e) else -120.0


# (26-dic, mejora 3110; MEDIDO en el video de 15 min de una boda) en la misma toma, los votos a -21 LUFS y el sacerdote, junto al micrófono, a
# -12: subir la toma entera no cambia eso. Cada rato de voz se lleva a lo normal de la toma
PAREJA_S = 2.0                     # a cada lado, para saber a cuánto habla quien habla ahora (una frase: los acentos se quedan)
PAREJA_CALLA_DB = 26.0             # más abajo que esto no habla nadie: es lo que quedó del lugar
PAREJA_DEJA_DB = 2.0               # diferencias de menos no se tocan
PAREJA_SUBE_DB, PAREJA_BAJA_DB = 14.0, 4.0


def pareja(v, sr=48000):
    """Cuánto subir o bajar la voz en cada muestra para que todos los que hablan se oigan a la misma altura; None si ya lo están."""
    db = 10 * np.log10(_cuadros(v, sr) + 1e-12)              # cada 20 ms
    paso, lado = 10, int(PAREJA_S * 50)
    if len(db) < 4 * paso:
        return None
    alto, nivel = float(np.percentile(db, 95)), []
    for k in range(0, len(db), paso):
        q = db[max(0, k - lado):k + lado]
        tope = float(np.percentile(q, 95))
        nivel.append(10 * float(np.log10((10 ** (q[q > tope - 12.0] / 10)).mean())) if tope > alto - PAREJA_CALLA_DB else np.nan)
    nivel, sitio = np.array(nivel), np.arange(len(nivel), dtype=np.float64)
    habla = ~np.isnan(nivel)
    if habla.sum() < 5:
        return None
    falta = float(np.percentile(nivel[habla], 60)) - nivel[habla]
    g = np.clip(np.sign(falta) * np.maximum(0.0, np.abs(falta) - PAREJA_DEJA_DB), -PAREJA_BAJA_DB, PAREJA_SUBE_DB)
    if np.abs(g).max() < 1.0:
        return None
    g = np.interp(sitio, sitio[habla], g)                    # donde nadie habla, de camino al siguiente
    w = np.hanning(11)[1:-1]
    g = np.convolve(np.pad(g, 4, mode="edge"), w / w.sum(), mode="valid")
    return (10 ** (np.interp(np.arange(v.shape[1]) / float(sr), sitio * paso * 0.02, g) / 20.0)).astype(np.float32)


# (27-dic, mejora 3180; MEDIDO en el video de 15 min de una boda: tres silencios de 5 a 9 s en los votos, casi mudos) sin eco y con el lugar 14 dB
# más bajo, una pausa larga suena a que se cortó el sonido. Ahí vuelve el lugar, despacio y siempre por debajo de quien habla
PAUSA_S = 2.5                      # de menos es la respiración de quien habla
PAUSA_CALLA_DB = 26.0              # tan por debajo de lo que se dice, nadie habla
PAUSA_RUIDO_S = 0.12               # un golpe o una tos más cortos no parten la pausa
PAUSA_LUGAR_DB = 16.0              # el lugar, ahí, tanto por debajo de quien habla…
PAUSA_TOPE_DB = -2.0               # …y nunca más fuerte que como se grabó
PAUSA_COLA_S, PAUSA_ANTES_S, PAUSA_RAMPA_S = 0.6, 0.2, 1.0      # tras la última palabra, antes de la siguiente, y lo que tarda en volver


def pausas(v, sr=48000):
    """[[a, b]] en segundos: donde nadie habla durante PAUSA_S o más, también antes de la primera palabra y después de la última."""
    habla = 10 * np.log10(_cuadros(v, sr) + 1e-12) > habla_db(v, sr) - PAUSA_CALLA_DB
    borde = np.flatnonzero(np.diff(np.concatenate([[0], habla.astype(np.int8), [0]])))
    dichos = [(i, j) for i, j in zip(borde[::2], borde[1::2]) if (j - i) * 0.02 >= PAUSA_RUIDO_S]
    if not dichos:
        return []
    n, out = len(habla), []
    for i, j in zip([0] + [d[1] for d in dichos], [d[0] for d in dichos] + [n]):
        if (j - i) * 0.02 >= PAUSA_S:
            out.append([i * 0.02 + (PAUSA_COLA_S if i else 0.0), j * 0.02 - (PAUSA_ANTES_S if j < n else 0.0)])
    return out


def limpio(t, x, voz, resto_db, sr=48000, suena=None):
    """Lo que se guarda: la voz (al centro), el lugar por debajo, con sus dos lados, y todo más fuerte si se grabó bajito.
    suena (mejora 3057): cómo se oye esa voz, si ya no es como se separó (con menos eco)."""
    v = voz[None] if voz.ndim == 1 else voz
    otro = x - v
    v = v if suena is None else suena[None]
    todos = pareja(v, sr) if t.get("pareja") else None
    v = v if todos is None else v * todos
    dice = habla_db(v, sr)
    if dice < -70.0:                                         # ahí nadie habla
        return v + otro * lugar(t, x.shape[1], resto_db, sr)
    baja, deja = float(t.get("resto_db", resto_db)), []
    for a, b in t.get("deja") or []:
        q = otro[:, max(0, int((a - t["ini"]) * sr)):max(0, int((b - t["ini"]) * sr))]
        fuerte = 10 * float(np.log10((q ** 2).mean() + 1e-12)) if q.size else -120.0
        deja.append([a, b, max(baja, min(float(t.get("deja_db", -2.0)), dice + REACCION_SOBRE_DB - fuerte))])
    for a, b in pausas(v, sr) if t.get("pausas") else ():
        q = otro[:, int(a * sr):int(b * sr)]
        cuanto = min(PAUSA_TOPE_DB, dice - PAUSA_LUGAR_DB - 10 * float(np.log10((q ** 2).mean() + 1e-12))) if q.size else baja
        if cuanto > baja + 1.0:                              # (la subida y la bajada, dentro de la pausa)
            deja.append([t["ini"] + a + PAUSA_RAMPA_S, t["ini"] + b - PAUSA_RAMPA_S, cuanto, PAUSA_RAMPA_S])
    y = v + otro * lugar(dict(t, deja=deja), x.shape[1], resto_db, sr)
    piso = 10 * float(np.log10(np.median(_cuadros(otro, sr)) + 1e-12)) + baja
    sube = min(VOZ_DB - dice, PISO_DB - piso, SUBE_DB, PICO_DB - 20 * float(np.log10(np.abs(y).max() + 1e-9)))
    return y * 10 ** (max(0.0, sube) / 20.0)


def decir(**k):
    sys.stdout.write(json.dumps(k) + "\n")
    sys.stdout.flush()

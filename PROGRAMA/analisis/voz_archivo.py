# -*- coding: utf-8 -*-
"""
voz_archivo.py - (25-dic) Leer el sonido de un tramo de una toma y guardar la voz limpia: lo mismo para las tres IA que limpian
(motor_isolator y motor_roformer, con el Python del motor de IA; voz_ligera, dentro del programa). Solo numpy y ffmpeg.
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


def limpio(t, x, voz, resto_db, sr=48000):
    """Lo que se guarda: la voz (al centro), el lugar por debajo, con sus dos lados, y todo más fuerte si se grabó bajito."""
    v = voz[None] if voz.ndim == 1 else voz
    otro, dice = x - v, habla_db(v, sr)
    if dice < -70.0:                                         # ahí nadie habla
        return v + otro * lugar(t, x.shape[1], resto_db, sr)
    baja, deja = float(t.get("resto_db", resto_db)), []
    for a, b in t.get("deja") or []:
        q = otro[:, max(0, int((a - t["ini"]) * sr)):max(0, int((b - t["ini"]) * sr))]
        fuerte = 10 * float(np.log10((q ** 2).mean() + 1e-12)) if q.size else -120.0
        deja.append([a, b, max(baja, min(float(t.get("deja_db", -2.0)), dice + REACCION_SOBRE_DB - fuerte))])
    y = v + otro * lugar(dict(t, deja=deja), x.shape[1], resto_db, sr)
    piso = 10 * float(np.log10(np.median(_cuadros(otro, sr)) + 1e-12)) + baja
    sube = min(VOZ_DB - dice, PISO_DB - piso, SUBE_DB, PICO_DB - 20 * float(np.log10(np.abs(y).max() + 1e-9)))
    return y * 10 ** (max(0.0, sube) / 20.0)


def decir(**k):
    sys.stdout.write(json.dumps(k) + "\n")
    sys.stdout.flush()

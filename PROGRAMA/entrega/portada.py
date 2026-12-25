# -*- coding: utf-8 -*-
"""
portada.py - (5-dic, mejora 59, la persona: «aplica todo») La PORTADA de cada video terminado, para YouTube, Facebook o
el reel: junto al video, «<video> - PORTADA.jpg» (como el .txt de los capítulos), del mismo tamaño que el video (1920 de
ancho o 1080x1920 en vertical).

Cómo elige: CANDIDATOS cuadros parejos entre el 12 % y el 88 % del video (ni la intro de fotos ni el fundido final),
cada uno chico; gana el más nítido, con buena luz y color (sin quemar ni a oscuras), y se saca ese cuadro entero. Solo
ffmpeg y numpy, sin IA ni tarjeta: ~3 s por video. Si el video no cambió, la portada que ya está se deja.

    hacer(ruta_video, log=None) -> ruta del .jpg o None
    hacer_todas(rutas_videos, log=None)
"""
import os
import subprocess

import rutas

CANDIDATOS = 18
DESDE, HASTA = 0.12, 0.88
CHICO = 256
SUFIJO = " - PORTADA.jpg"


def _ff(args, timeout=60):
    return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "2"] + args,
                          capture_output=True, timeout=timeout, creationflags=getattr(rutas, "SIN_VENTANA", 0))


def _duracion(ruta):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta],
                       capture_output=True, text=True, timeout=30, creationflags=getattr(rutas, "SIN_VENTANA", 0))
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def _gris(ruta, t):
    """El cuadro de t segundos, chico, como arreglo RGB (numpy) o None."""
    import numpy as np
    r = _ff(["-ss", "%.2f" % t, "-i", ruta, "-frames:v", "1", "-vf", "scale=%d:-2" % CHICO,
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    if r.returncode or not r.stdout:
        return None
    n = len(r.stdout) // 3
    alto = n // CHICO
    if alto < 8:
        return None
    return np.frombuffer(r.stdout[:alto * CHICO * 3], dtype=np.uint8).reshape(alto, CHICO, 3).astype(np.float32)


def puntaje(img):
    """Más alto = mejor portada: nítida (bordes), luz media (ni quemada ni oscura) y con color."""
    import numpy as np
    y = img.mean(axis=2)
    nitidez = float(np.abs(np.diff(y, axis=0)).mean() + np.abs(np.diff(y, axis=1)).mean())
    luz = float(y.mean())
    quemado = float((y > 245).mean())
    oscuro = float((y < 18).mean())
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    color = float(np.sqrt(((r - g) ** 2).mean() + ((0.5 * (r + g) - b) ** 2).mean()))
    luz_bien = 1.0 - min(1.0, abs(luz - 120.0) / 120.0)
    return nitidez * (0.5 + luz_bien) * (1.0 + color / 120.0) * (1.0 - min(0.9, 2.0 * quemado + 1.5 * oscuro))


def hacer(ruta, log=None, destino=None, ancho=None):
    """destino/ancho (8-dic, mejora 58): la portada en otro sitio y mas chica (la imagen de la notificacion)."""
    if not ruta or not os.path.isfile(ruta):
        return None
    destino = destino or (os.path.splitext(ruta)[0] + SUFIJO)
    try:
        if os.path.isfile(destino) and os.path.getmtime(destino) >= os.path.getmtime(ruta):
            return destino
    except OSError:
        pass
    dur = _duracion(ruta)
    if dur < 3:
        return None
    from concurrent.futures import ThreadPoolExecutor
    tiempos = [dur * (DESDE + (HASTA - DESDE) * k / float(CANDIDATOS - 1)) for k in range(CANDIDATOS)]
    with ThreadPoolExecutor(3) as ex:
        imgs = list(ex.map(lambda t: _gris(ruta, t), tiempos))
    mejor = max(((puntaje(i), t) for i, t in zip(imgs, tiempos) if i is not None), default=None)
    if mejor is None:
        return None
    tmp = destino + ".parte.jpg"
    r = _ff(["-y", "-ss", "%.2f" % mejor[1], "-i", ruta, "-frames:v", "1"] +
            (["-vf", "scale=%d:-2" % ancho] if ancho else []) + ["-q:v", "2", tmp])
    if r.returncode or not os.path.isfile(tmp):
        return None
    rutas.reemplazar(tmp, destino)
    if log:
        log("Portada: %s (segundo %.1f)." % (os.path.basename(destino), mejor[1]))
    return destino


def hacer_todas(rutas_videos, log=None):
    hechas = 0
    for r in rutas_videos or []:
        try:
            hechas += bool(hacer(r, log))
        except Exception as ex:
            if log:
                log("Aviso: no se pudo hacer la portada de %s (%s)" % (os.path.basename(r), ex))
    return hechas

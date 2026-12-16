# -*- coding: utf-8 -*-
"""
fotos_derechas.py - Las fotos verticales que la camara guarda ACOSTADAS con la orientacion en el EXIF (30-nov).

La persona (boda 14-nov ZONA 11, de 30 min): «hay tomas al revés». Eran 234 de 797 fotos de una Canon (y su copia
de DxO) con EXIF Orientation = 8: el archivo esta acostado y la camara dice como girarlo. El programa las mira bien
(PIL exif_transpose al analizar) pero DaVinci ignora esa etiqueta y las ponia de lado en la linea.

A DaVinci se le da una COPIA derecha (como un proxy, en DATOS/fotos_derechas; el original no se toca ni se mueve):
    derecha(ruta)            -> la ruta que se importa (la misma si no hace falta girarla)
    preparar(rutas, log)     -> crea las copias que falten, varias a la vez
    original_de(ruta)        -> de la copia a la foto original (el media pool sigue usando la ruta original)
"""
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import rutas

CARPETA = os.path.join(rutas.DATOS, "fotos_derechas")
GIRADAS = (2, 3, 4, 5, 6, 7, 8)          # EXIF Orientation distinta de 1 (normal)
CALIDAD = 95
_orient = {}
_copias = {}
_candado = threading.Lock()


def _orientacion(ruta):
    k = os.path.normcase(ruta)
    if k not in _orient:
        o = 1
        if ruta.lower().endswith((".jpg", ".jpeg")):
            try:
                from PIL import Image
                with Image.open(ruta) as im:
                    o = int(im.getexif().get(274, 1) or 1)
            except Exception:
                o = 1
        _orient[k] = o
    return _orient[k]


def _copia(ruta):
    try:
        tam = os.path.getsize(ruta)
    except OSError:
        tam = 0
    base, _ = os.path.splitext(os.path.basename(ruta))
    return os.path.join(CARPETA, "%s_%d.jpg" % (base, tam))


def derecha(ruta):
    """La ruta que va a DaVinci: la copia derecha si la foto esta guardada girada (y la copia ya existe), si no ella."""
    if _orientacion(ruta) not in GIRADAS:
        return ruta
    c = _copia(ruta)
    if os.path.isfile(c):
        with _candado:
            _copias[os.path.normcase(c)] = ruta
        return c
    return ruta


def original_de(ruta):
    """De una copia derecha a su foto original (o la misma ruta)."""
    k = os.path.normcase(ruta or "")
    with _candado:
        if k in _copias:
            return _copias[k]
    return ruta


def _hacer(ruta):
    from PIL import Image, ImageOps
    c = _copia(ruta)
    if os.path.isfile(c):
        return True
    tmp = c + ".tmp.jpg"
    try:
        with Image.open(ruta) as im0:
            exif = im0.getexif()
            im = ImageOps.exif_transpose(im0).convert("RGB")
        exif[274] = 1                                      # ya esta derecha
        im.save(tmp, "JPEG", quality=CALIDAD, subsampling=0, exif=exif.tobytes())
        os.replace(tmp, c)
        return True
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def preparar(rutas_fotos, log=print):
    """Crea las copias derechas de las fotos giradas que aun no la tienen. Devuelve cuantas hay giradas."""
    giradas = [r for r in dict.fromkeys(rutas_fotos) if _orientacion(r) in GIRADAS]
    faltan = [r for r in giradas if not os.path.isfile(_copia(r))]
    if faltan:
        os.makedirs(CARPETA, exist_ok=True)
        if log:
            log("Enderezando %d fotos verticales guardadas de lado (DaVinci no lee el giro de la cámara)…" % len(faltan))
        try:                                               # (4-dic) un procesador grande, mas a la vez (14700F: 14)
            import rendimiento
            n = max(2, min(8, (os.cpu_count() or 4) - 2), rendimiento.a_la_vez(2, 14))
        except Exception:
            n = max(2, min(8, (os.cpu_count() or 4) - 2))
        with ThreadPoolExecutor(n) as ex:
            list(ex.map(_hacer, faltan))
    for r in giradas:
        derecha(r)                                         # registra copia -> original
    return len(giradas)

# -*- coding: utf-8 -*-
"""
gestos.py - (1.9.28, la persona: «aplica todo» de la lista de IAs) Ojos cerrados, sonrisa y mirada de las caras con
MediaPipe Face Landmarker (Google, Apache 2.0; recursos/modelos/face_landmarker.task, 3,7 MB, CPU): 478 puntos de la
cara y 52 «blendshapes» (parpadeo de cada ojo, sonrisa...) y la matriz de la cabeza (hacia donde mira).

Su detector solo ve caras GRANDES (en una foto abierta de 6000 px no encontraba ninguna): las caras las busca YuNet
(caras.detectar) y MediaPipe mira cada una recortada.

mirada_foto(ruta) -> {"v": MIRADA_V, "ojos": abiertos|cerrados|no_se_ve, "sonrie", "mira", "fuente": "mediapipe"} de
las caras principales (la mas grande y las de su tamaño), con el mismo formato que vision_ia.mirada (la IA grande): asi
build_trailers._gesto sirve igual. gestos_img(img) -> [{"alto", "cierre", "sonrisa", "giro"}] por cara.
"""
import math
import os
import sys
import threading
import types

import rutas

MODELO = "face_landmarker.task"
MIRADA_V = 1                      # = vision_ia.MIRADA_V (el formato de la cache «mirada» es el mismo)
CIERRE = 0.45                     # parpadeo (0-1) de los DOS ojos desde el que la cara cuenta con los ojos cerrados
SONRISA = 0.35                    # sonrisa (0-1, media de las dos comisuras) desde la que sonrie
GIRO_MIRA = 22.0                  # grados de giro o inclinacion de la cabeza hasta los que «mira a la camara»
PRINCIPAL = 0.6                   # caras principales: las de al menos esta parte del alto de la mas grande
LADO_FOTO = 2000                  # la foto se lee a este lado (las caras chicas siguen teniendo detalle)

_det = {}
_candado = threading.Lock()


def _ruta_modelo():
    return os.path.join(rutas.RECURSOS, "modelos", MODELO)


def disponible():
    if os.environ.get("TRAILER_GESTOS") == "0" or not os.path.isfile(_ruta_modelo()):
        return False
    try:
        import caras
        return caras.disponible() and _mp() is not None
    except Exception:
        return False


def _mp():
    """mediapipe sin matplotlib (solo lo usan sus dibujos, y en el programa no va: se le da un modulo vacio)."""
    for n in ("matplotlib", "matplotlib.pyplot"):
        sys.modules.setdefault(n, types.ModuleType(n))
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import vision, BaseOptions  # noqa: F401
        return mp
    except Exception:
        return None


def _detector():
    hilo = threading.get_ident()            # un detector por hilo (MediaPipe no es seguro entre hilos)
    with _candado:
        if hilo not in _det:
            mp = _mp()
            from mediapipe.tasks.python import vision, BaseOptions
            with open(_ruta_modelo(), "rb") as f:
                datos = f.read()            # por bytes: una ruta con acentos o en el .exe a veces no la abre
            op = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=datos), num_faces=1,
                                              output_face_blendshapes=True,
                                              output_facial_transformation_matrixes=True)
            _det[hilo] = (mp, vision.FaceLandmarker.create_from_options(op))
        return _det[hilo]


def _giro(m):
    """Grados de giro (izquierda-derecha) e inclinacion (arriba-abajo) de la cabeza por su matriz 4x4."""
    try:
        r = [[float(m[i][j]) for j in range(3)] for i in range(3)]
        guinada = math.degrees(math.atan2(-r[2][0], math.hypot(r[2][1], r[2][2])))
        cabeceo = math.degrees(math.atan2(r[2][1], r[2][2]))
        return max(abs(guinada), abs(cabeceo))
    except Exception:
        return None


def gestos_img(img):
    """[{alto (parte del alto de la imagen), cierre 0-1, sonrisa 0-1, giro grados}] de cada cara (de mayor a menor)."""
    import numpy as np
    import caras
    h, w = img.shape[:2]
    mp, det = _detector()
    out = []
    for x, y, cw, ch, _, _ in caras.detectar(img)[:8]:
        lado = 2.0 * max(cw, ch)                      # recorte cuadrado: la cara ocupa la mitad (como en una selfie)
        cx, cy = x + cw / 2.0, y + ch / 2.0
        x0, y0 = int(max(0, cx - lado / 2)), int(max(0, cy - lado / 2))
        x1, y1 = int(min(w, cx + lado / 2)), int(min(h, cy + lado / 2))
        if x1 - x0 < 48 or y1 - y0 < 48:
            continue
        rec = np.ascontiguousarray(img[y0:y1, x0:x1])
        try:
            r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rec))
        except Exception:
            continue
        if not r.face_blendshapes:
            continue
        b = {c.category_name: c.score for c in r.face_blendshapes[0]}
        out.append({"alto": round(ch / float(h), 3),
                    "cierre": round(min(b.get("eyeBlinkLeft", 0.0), b.get("eyeBlinkRight", 0.0)), 3),
                    "sonrisa": round((b.get("mouthSmileLeft", 0.0) + b.get("mouthSmileRight", 0.0)) / 2.0, 3),
                    "giro": _giro(r.facial_transformation_matrixes[0]) if r.facial_transformation_matrixes else None})
    out.sort(key=lambda c: -c["alto"])
    return out


def _leer(ruta):
    import numpy as np
    from PIL import Image, ImageOps
    with Image.open(ruta) as im:
        im.draft("RGB", (LADO_FOTO, LADO_FOTO))     # JPG: lo decodifica ya chico (rapido)
        im = ImageOps.exif_transpose(im).convert("RGB")
        if max(im.size) > LADO_FOTO:
            im.thumbnail((LADO_FOTO, LADO_FOTO))
        return np.asarray(im)


def resumen(cs):
    """De las caras de una imagen, el formato de la cache «mirada» (las principales mandan)."""
    if not cs:
        return {"v": MIRADA_V, "ojos": "no_se_ve", "sonrie": False, "mira": False, "fuente": "mediapipe"}
    grande = cs[0]["alto"]
    princ = [c for c in cs if c["alto"] >= PRINCIPAL * grande]
    cerrados = any(c["cierre"] >= CIERRE for c in princ)
    return {"v": MIRADA_V, "ojos": "cerrados" if cerrados else "abiertos",
            "sonrie": any(c["sonrisa"] >= SONRISA for c in princ),
            "mira": all(c["giro"] is not None and c["giro"] <= GIRO_MIRA for c in princ),
            "cierre": round(max(c["cierre"] for c in princ), 2), "fuente": "mediapipe"}


def mirada_foto(ruta):
    try:
        return resumen(gestos_img(_leer(ruta)))
    except Exception:
        return None

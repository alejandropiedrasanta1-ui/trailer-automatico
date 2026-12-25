# -*- coding: utf-8 -*-
"""
malla_cara.py - (25-dic, la persona no quiere código de nadie con acceso a internet junto a las caras de una boda) Lo que hacía
MediaPipe Face Landmarker para gestos.py, con sus TRES MISMAS redes (Google, Apache-2.0; recursos/modelos/cara_malla, 3,6 MB) en
ONNX Runtime y las cuentas de alrededor en numpy: 478 puntos de la cara, sus 52 gestos y hacia dónde mira la cabeza.

Por qué no MediaPipe: desde la 1.0 su librería manda a Google, cada minuto, que en esa IP se están leyendo caras, cuántas y cuánto
tarda (ni fotos ni nombres), y Google dice que no habrá forma de apagarlo. Además eran 84 MB y arrastraba PortAudio.

    leer(rgb) -> None (sin cara) o {"puntos": (478, 3) en partes de la imagen, "gestos": {nombre: 0-1}, "postura": matriz 4x4}

Los pasos y sus números son los de su código (github.com/google-ai-edge/mediapipe, Apache-2.0): face_detector_graph.cc,
face_landmarks_detector_graph.cc, face_blendshapes_graph.cc, geometry_pipeline.cc y procrustes_solver.cc.
"""
import math
import os
import threading

import rutas

CARPETA = os.path.join(rutas.RECURSOS, "modelos", "cara_malla")
ARCHIVOS = ("donde.onnx", "puntos.onnx", "gestos.onnx", "cara_media.npy")
CARA_MIN = 0.5                    # seguridad mínima del detector y de la malla (las de fábrica)
JUNTAS = 0.5                      # dos detecciones que se pisan más que esto son la misma cara
AIRE = 1.5                        # la malla mira la cara con la mitad más de sitio
# los 146 puntos que miran los gestos, y los 52 nombres
DE_GESTOS = (0, 1, 4, 5, 6, 7, 8, 10, 13, 14, 17, 21, 33, 37, 39, 40, 46, 52, 53, 54, 55, 58, 61, 63, 65, 66, 67, 70, 78, 80, 81, 82, 84, 87, 88, 91, 93,
             95, 103, 105, 107, 109, 127, 132, 133, 136, 144, 145, 146, 148, 149, 150, 152, 153, 154, 155, 157, 158, 159, 160, 161, 162, 163, 168, 172,
             173, 176, 178, 181, 185, 191, 195, 197, 234, 246, 249, 251, 263, 267, 269, 270, 276, 282, 283, 284, 285, 288, 291, 293, 295, 296, 297,
             300, 308, 310, 311, 312, 314, 317, 318, 321, 323, 324, 332, 334, 336, 338, 356, 361, 362, 365, 373, 374, 375, 377, 378, 379, 380, 381,
             382, 384, 385, 386, 387, 388, 389, 390, 397, 398, 400, 402, 405, 409, 415, 454, 466, 468, 469, 470, 471, 472, 473, 474, 475, 476, 477)
GESTOS = ("_neutral", "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekPuff", "cheekSquintLeft",
          "cheekSquintRight", "eyeBlinkLeft", "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight", "eyeLookInLeft", "eyeLookInRight",
          "eyeLookOutLeft", "eyeLookOutRight", "eyeLookUpLeft", "eyeLookUpRight", "eyeSquintLeft", "eyeSquintRight", "eyeWideLeft", "eyeWideRight",
          "jawForward", "jawLeft", "jawOpen", "jawRight", "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight",
          "mouthFunnel", "mouthLeft", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthPressLeft", "mouthPressRight", "mouthPucker", "mouthRight",
          "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "mouthSmileLeft", "mouthSmileRight", "mouthStretchLeft",
          "mouthStretchRight", "mouthUpperUpLeft", "mouthUpperUpRight", "noseSneerLeft", "noseSneerRight")
_redes = {}
_candado = threading.Lock()


def disponible():
    return all(os.path.isfile(os.path.join(CARPETA, f)) for f in ARCHIVOS)


def probar():
    """Abre las redes y las corre una vez (una imagen gris: ninguna cara). Si algo falta o no carga, lo dice con un error."""
    import numpy as np
    gris = np.full((64, 64, 3), 128, np.uint8)
    leer(gris)
    _red("puntos.onnx"), _red("gestos.onnx"), _red("cara_media.npy")


def _red(nombre):
    """La red (o la cara media), una para todos los hilos: en el procesador, onnxruntime las corre a la vez sin estorbarse."""
    with _candado:
        if nombre not in _redes:
            import numpy as np
            ruta = os.path.join(CARPETA, nombre)
            if nombre.endswith(".npy"):
                _redes[nombre] = np.load(ruta).astype(np.float64)
            else:
                import onnxruntime as ort
                ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema
                op = ort.SessionOptions()
                op.log_severity_level, op.intra_op_num_threads, op.inter_op_num_threads = 3, 1, 1
                with open(ruta, "rb") as f:                      # por bytes: una ruta con acentos no siempre la abre
                    _redes[nombre] = ort.InferenceSession(f.read(), op, providers=["CPUExecutionProvider"])
        return _redes[nombre]


def _recorta(rgb, cx, cy, ancho, alto, giro, lado, repite):
    """El rectángulo girado de la imagen (en píxeles), a lado x lado. (25-dic, MEDIDO) No vale cualquier recorte: las redes notan un
    solo nivel de color, y con el warpPerspective de hoy los puntos se corrían hasta 2 px. Es el de siempre de OpenCV —posiciones a
    1/32 de píxel, por bloques de 64 columnas— con las cuentas en su mismo orden: así el detector da lo mismo que daba MediaPipe."""
    import cv2
    import numpy as np
    esquinas = cv2.boxPoints(((float(cx), float(cy)), (float(ancho), float(alto)), math.degrees(giro)))
    m = cv2.invert(cv2.getPerspectiveTransform(np.float32(esquinas), np.float32([[0, lado], [0, 0], [lado, 0], [lado, lado]])))[1]
    y, x = np.arange(lado, dtype=np.float64)[:, None], np.arange(lado)
    bloque, resto = (x // 64 * 64).astype(np.float64)[None], (x % 64).astype(np.float64)[None]
    x0, y0, w0 = (m[k, 0] * bloque + m[k, 1] * y + m[k, 2] for k in range(3))
    w = 32.0 / (w0 + m[2, 0] * resto)
    px, py = np.rint((x0 + m[0, 0] * resto) * w).astype(np.int64), np.rint((y0 + m[1, 0] * resto) * w).astype(np.int64)
    return cv2.remap(rgb, np.dstack([px >> 5, py >> 5]).astype(np.int16), ((py & 31) * 32 + (px & 31)).astype(np.uint16), cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REPLICATE if repite else cv2.BORDER_CONSTANT)


_anclas = []


def _centros():
    """Los 896 sitios donde mira el detector: dos por casilla de 16 x 16 y seis por casilla de 8 x 8."""
    if not _anclas:
        import numpy as np
        r = []
        for n, veces in ((16, 2), (8, 6)):
            y, x = np.mgrid[0:n, 0:n]
            r.append(np.repeat(np.stack([(x.ravel() + 0.5) / n, (y.ravel() + 0.5) / n], 1), veces, 0))
        _anclas.append(np.concatenate(r).astype(np.float32))
    return _anclas[0]


def _donde(rgb):
    """(centro x, y, ancho, alto, giro) de la cara más segura, con su aire, en píxeles; None si no hay."""
    import numpy as np
    h, w = rgb.shape[:2]
    lado = max(h, w)                                             # la foto entera, cuadrada con franjas negras
    x = _recorta(rgb, w * 0.5, h * 0.5, lado, lado, 0.0, 128, False).astype(np.float32) / 127.5 - 1.0
    cajas, notas = _red("donde.onnx").run(None, {"entrada": x[None]})
    notas = 1.0 / (1.0 + np.exp(-np.clip(notas[0, :, 0], -80.0, 80.0)))
    si = np.flatnonzero(notas >= CARA_MIN)
    if not len(si):
        return None
    c, a, q = _centros()[si], cajas[0, si] / 128.0, notas[si]
    # xmin, ymin, xmax, ymax y los dos ojos, en partes del cuadrado
    v = np.concatenate([a[:, :2] + c - a[:, 2:4] / 2, a[:, :2] + c + a[:, 2:4] / 2, a[:, 4:6] + c, a[:, 6:8] + c], 1)
    m = int(np.argmax(q))
    ix = np.minimum(v[:, 2], v[m, 2]) - np.maximum(v[:, 0], v[m, 0])
    iy = np.minimum(v[:, 3], v[m, 3]) - np.maximum(v[:, 1], v[m, 1])
    cruce = np.clip(ix, 0, None) * np.clip(iy, 0, None)
    area = (v[:, 2] - v[:, 0]) * (v[:, 3] - v[:, 1])
    junto = cruce / np.maximum(area + area[m] - cruce, 1e-12) > JUNTAS
    junto[m] = True
    k = (v[junto] * q[junto, None]).sum(0) / q[junto].sum()      # la media de las que son la misma, según su nota
    k = (k - 0.5) * lado + np.tile([w * 0.5, h * 0.5], 4)
    giro = -math.atan2(-(k[7] - k[5]), k[6] - k[4])              # los ojos, a nivel
    giro -= 2 * math.pi * math.floor((giro + math.pi) / (2 * math.pi))
    return (k[0] + k[2]) / 2, (k[1] + k[3]) / 2, (k[2] - k[0]) * AIRE, (k[3] - k[1]) * AIRE, giro


def _ajuste(de, a, raiz):
    """La matriz 4x4 (giro, un solo tamaño y sitio) que mejor lleva los puntos `de` a `a`; raiz: la de los pesos."""
    import numpy as np
    d, b, t = de * raiz, a * raiz, float((raiz * raiz).sum())
    centro = (d * raiz).sum(1, keepdims=True) / t
    dc = d - centro * raiz
    u, _s, vt = np.linalg.svd(b @ dc.T)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:
        u[:, 2] *= -1
    r = u @ vt
    r = r * float(((r @ dc) * b).sum() / (dc * d).sum())
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = r, ((b - r @ d) * raiz).sum(1) / t
    return m


def _postura(puntos, w, h):
    """La matriz 4x4 de la cabeza: la cara media de Google llevada a estos puntos, con una cámara de 63 grados."""
    import numpy as np
    media = _red("cara_media.npy")
    can, raiz = media[:, :3].T, np.sqrt(media[:, 3])
    alto = 2.0 * math.tan(math.radians(63.0) / 2)
    ancho = w * alto / h
    p = puntos[:len(media)].T.astype(np.float64).copy()
    p[1] = 1.0 - p[1]
    p = p * np.array([[ancho], [alto], [ancho]]) + np.array([[-ancho / 2], [-alto / 2], [0.0]])
    fondo = p[2].mean()

    def metrico(tam):
        q = p.copy()
        q[2] = (q[2] - fondo + 1.0) / tam
        q[:2] *= q[2]
        q[2] *= -1.0
        return q
    uno = p.copy()
    uno[2] *= -1.0
    t1 = float(np.linalg.norm(_ajuste(can, uno, raiz)[:3, 0]))
    t2 = float(np.linalg.norm(_ajuste(can, metrico(t1), raiz)[:3, 0]))
    return _ajuste(can, metrico(t1 * t2), raiz)


def leer(rgb):
    """rgb: la cara recortada con aire (alto, ancho, 3) uint8. None si no se ve ninguna."""
    import numpy as np
    d = _donde(rgb)
    if d is None:
        return None
    h, w = rgb.shape[:2]
    cx, cy, ancho, alto, giro = d
    x = _recorta(rgb, cx, cy, ancho, alto, giro, 256, True).astype(np.float32) / 255.0
    p, hay, _ = _red("puntos.onnx").run(None, {"entrada": x[None]})
    if 1.0 / (1.0 + math.exp(-min(80.0, max(-80.0, float(hay.ravel()[0]))))) < CARA_MIN:
        return None
    p = p.reshape(478, 3).astype(np.float64) / 256.0
    c, s = math.cos(giro), math.sin(giro)
    a, b = (p[:, 0] - 0.5) * ancho, (p[:, 1] - 0.5) * alto
    hondo = math.hypot(c * ancho / w, s * ancho / h)            # lo que mide de lado a lado, ya girada: así escala la profundidad
    q = np.stack([(c * a - s * b + cx) / w, (s * a + c * b + cy) / h, p[:, 2] * hondo], 1)
    g = _red("gestos.onnx").run(None, {"entrada": (q[list(DE_GESTOS), :2] * [w, h]).astype(np.float32)[None]})[0]
    return {"puntos": q, "gestos": dict(zip(GESTOS, g.ravel().tolist())), "postura": _postura(q, w, h)}

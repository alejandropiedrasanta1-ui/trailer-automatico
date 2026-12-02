# -*- coding: utf-8 -*-
"""
cortes_ia.py - (1.9.30, 1-dic, la persona: «pule más el análisis de los cortes»; «sí, las dos» IAs locales) TransNetV2,
la IA hecha para encontrar cambios de plano, en ONNX (recursos/modelos/transnetv2, MIT, 31 MB; corre en CPU con
onnxruntime, sin tarjeta). Lee el video a 48x27, de 100 en 100 cuadros (25 de margen a cada lado, avanza 50) y da por
cuadro la probabilidad de que AHÍ empiece otro plano (corte) y la de estar dentro de una transición (fundido).

    probabilidades(ruta, fps)  -> (corte[n], transicion[n]) en 0-1, o None si no está el modelo

La usa plantilla_ref.detectar para los cortes que se le escapan a los píxeles.
"""
import os
import subprocess

import rutas

MODELO = os.path.join(rutas.RECURSOS, "modelos", "transnetv2", "transnetv2.onnx")
_sesion = {}


def disponible():
    return os.path.isfile(MODELO)


def _modelo():
    if "s" not in _sesion:
        import onnxruntime as ort
        op = ort.SessionOptions()
        op.intra_op_num_threads = max(1, (os.cpu_count() or 4) // 2)
        _sesion["s"] = ort.InferenceSession(MODELO, op, providers=["CPUExecutionProvider"])
    return _sesion["s"]


def probabilidades(ruta, fps=None):
    """(corte, transicion): arrays de 0-1 por cuadro del video (a su fps, o al dado). None sin modelo o sin cuadros."""
    import numpy as np
    if not disponible():
        return None
    vf = ("fps=%g," % fps if fps else "") + "scale=48:27"
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, timeout=900, creationflags=rutas.SIN_VENTANA)
    tam = 48 * 27 * 3
    n = len(r.stdout) // tam
    if n < 2:
        return None
    cu = np.frombuffer(r.stdout[:n * tam], np.uint8).reshape(n, 27, 48, 3).astype(np.float32)
    fin = 25 + 50 - (n % 50 if n % 50 else 50)
    todo = np.concatenate([np.repeat(cu[:1], 25, 0), cu, np.repeat(cu[-1:], fin, 0)])
    s = _modelo()
    nombre = s.get_inputs()[0].name
    uno, varios = [], []
    for p in range(0, len(todo) - 99, 50):
        a, b = s.run(None, {nombre: todo[p:p + 100][None]})
        uno.append(a[0, 25:75, 0])
        varios.append(b[0, 25:75, 0])
    # (MEDIDO: este ONNX ya da probabilidades 0-1; con otra sigmoide encima todo salía ~0,5)
    return np.concatenate(uno)[:n].astype(float), np.concatenate(varios)[:n].astype(float)


def cortes(ruta, fps=None, umbral=0.5):
    """[(cuadro, probabilidad)] donde la IA ve que empieza otro plano (máximos locales sobre el umbral)."""
    pr = probabilidades(ruta, fps)
    if pr is None:
        return []
    p = pr[0]
    return [(i, float(p[i])) for i in range(len(p))
            if p[i] >= umbral and p[i] >= p[max(0, i - 1)] and p[i] >= p[min(len(p) - 1, i + 1)]]

# -*- coding: utf-8 -*-
"""
vista_ligera.py - La «vista» de cada cuadro con un modelo CHICO que aprendio de la IA grande (30-nov, la persona: «que
incluso con un modelo pequeño haga lo de un grande», «no necesitas un modelo que ocupe toda la GPU y vaya lento»).

Gemma 4 (o Qwen3-VL 8B) mira cada cuadro en ~0,8 s y ocupa ~9 GB de video; con la tarjeta ocupada, 10 s por cuadro.
Aqui: la huella de CLIP ViT-L/14 (ya cargada para la IA de las tomas) + el detector de caras YuNet, ~140 ms por cuadro.
MEDIDO HONESTO (entrenar con unos eventos y probar en OTRO; 2.036 veredictos de la IA grande: boda 14-nov y Zacapa
15-nov con Gemma, XV con Qwen3-VL): una cabeza que lo decide todo NO generaliza (en Zacapa coincidia 56 %: lo subjetivo,
«sin cabeza», depende del maestro y del evento), y los momentos clave tampoco. Lo que SI generaliza y es lo que decide:
  - de cabeza: caras solo al girar el cuadro -> precision 88 %, recall 91 % (la regla de oro: nada torcido)
  - techo / piso: CLIP contra frases -> techo 83-100 %; piso 85 % malo por algun motivo
  - «sirve» seguro: la cabeza da p <= 0,10 -> 16-45 % de los cuadros, de ellos malos segun la IA grande 1,7-8,5 %
  - el momento de la toma (momento()): 73-75 % en otro evento, 88 % cuando esta segura
Lo dudoso va a la IA grande (cascada); sin ella (modo liviano) se toma como que sirve.

    disponible()        -> el modelo (recursos/modelos/vista_ligera.json) y CLIP estan
    juzgar(jpg_b64)     -> {"p": prob. de que NO sirva, "motivo": clave de vision_ia.MOTIVOS o "", "etiquetas": [...],
                            "seguro": True si la cascada no necesita a la IA grande} o None
Entrenamiento (scratch cabeza/final.py): pares (huella, veredicto) de los cuadros guardados; reentrenar con mas eventos.
"""
import base64
import io
import json
import os
import threading

import rutas

MODELO = "vista_ligera.json"
_m = {"modelo": None, "probado": False}
_candado = threading.Lock()


def _cargar():
    if _m["probado"]:
        return _m["modelo"]
    with _candado:
        if not _m["probado"]:
            _m["probado"] = True
            try:
                import numpy as np
                with open(os.path.join(rutas.RECURSOS, "modelos", MODELO), encoding="utf-8") as f:
                    j = json.load(f)
                j["_w"] = np.array(j["malo"]["w"], np.float32)
                j["_mu"] = np.array(j["mu"], np.float32)
                j["_sd"] = np.array(j["sd"], np.float32)
                _m["modelo"] = j
            except Exception:
                _m["modelo"] = None
    return _m["modelo"]


def disponible():
    if os.environ.get("TRAILER_VISTA_LIGERA") == "0" or not _cargar():
        return False
    try:
        import ia_tomas
        import caras
        return ia_tomas.con_clip() and caras.disponible()
    except Exception:
        return False


def _caras_de(img):
    """Las 8 medidas de caras de una imagen (las mismas del entrenamiento)."""
    import numpy as np
    import caras
    h, w = img.shape[:2]
    cs = caras.detectar(img, alto_min=0.02)
    if not cs:
        return [0, 0, 0, 0, 0.5, 0.5, 0, 0]
    altos = [c[3] / h for c in cs]
    k = int(np.argmax(altos))
    x, y, cw, ch = cs[k][:4]
    grandes = sum(1 for a in altos if a >= caras.ALTO_MIN)
    borde = float(y < 0.02 * h or x < 0.01 * w or x + cw > 0.99 * w)
    return [grandes, len(cs), max(altos), max(c[5] for c in cs), (y + ch / 2) / h, (x + cw / 2) / w, borde, sum(altos)]


def medidas_caras(img):
    """Derecha + girada 180, 90 y 270 (si solo hay caras girando el cuadro, esta de cabeza o acostada)."""
    import numpy as np
    m0 = _caras_de(img)
    m180 = _caras_de(np.ascontiguousarray(img[::-1, ::-1]))
    m90 = _caras_de(np.ascontiguousarray(np.rot90(img, 1)))
    m270 = _caras_de(np.ascontiguousarray(np.rot90(img, 3)))
    return m0 + [m180[0], m180[2], m90[0], m90[2], m270[0], m270[2]]


def momento(huellas):
    """(MAQUILLAJE|IGLESIA|FIESTA, prob) de una toma por el promedio de sus huellas CLIP (ia_tomas), o (None, 0) si el
    modelo no esta tan seguro (umbral del modelo). Aprendido de la IA grande: 73-75 % en un evento que no vio y 88 %
    cuando esta segura; CLIP «a ciegas» (por texto) acertaba 49 %. Solo se usa SIN la IA grande."""
    j = _cargar()
    if not j or "momento" not in j or huellas is None or not len(huellas):
        return None, 0.0
    import numpy as np
    v = np.asarray(huellas, np.float32).mean(0)
    v /= max(1e-6, float(np.linalg.norm(v)))
    s = np.array(j["momento"]["W"], np.float32) @ v + np.array(j["momento"]["b"], np.float32)
    e = np.exp(s - s.max())
    p = e / e.sum()
    k = int(p.argmax())
    if p[k] < j["momento"].get("umbral", 0.7):
        return None, float(p[k])
    return j["momento"]["clases"][k], float(p[k])


def _sig(x):
    import math
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, x))))


def _frases(j):
    """Huellas de texto (techo, piso, neutras) del modelo, una vez."""
    if "_T" not in j:
        import ia_tomas
        fr = j["frases"]
        textos = fr["techo"] + fr["piso"] + fr["neutras"]
        r = ia_tomas._pedir({"textos": textos})
        if not r:
            return None
        j["_nt"], j["_np"] = len(fr["techo"]), len(fr["piso"])     # antes que _T: otro hilo lee _T y luego estos
        j["_T"] = ia_tomas._vectores(r["emb"])
    return j["_T"]


def juzgar(jpg_b64, log=None):
    """La vista ligera de un cuadro (jpg en base64, como los de vision_ia.cuadros). None si no se puede.
    (v2, validada ENTRE eventos: la cabeza general no generaliza lo subjetivo, «sin cabeza» / «sin cara»; eso queda para
    la IA grande) Decide sola SOLO lo que acierta en eventos que no vio:
      - de cabeza: no hay caras derechas y SI aparecen girando el cuadro 180/90/270 (precision 88 %, recall 91 %)
      - techo / piso: CLIP contra frases (techo 83-100 %; piso: 85 % malo por algun motivo)
      - sirve: la cabeza aprendida da p <= sirve_seguro (de esos, la IA grande veia malos 1,7-8,5 %)
    Lo demas: «seguro» False (la cascada se lo pasa a la IA grande; sin ella, se toma como que sirve)."""
    j = _cargar()
    if not j or not jpg_b64:
        return None
    try:
        import numpy as np
        from PIL import Image
        import ia_tomas
        if not ia_tomas._arrancar(log):
            return None
        r = ia_tomas._pedir({"imgs": [jpg_b64]})
        if not r:
            return None
        h = ia_tomas._vectores(r["emb"])[0].astype(np.float32)
        img = np.asarray(Image.open(io.BytesIO(base64.b64decode(jpg_b64))).convert("RGB"))
        m = medidas_caras(img)
        if m[0] == 0 and (m[8] > 0 or m[10] > 0 or m[12] > 0):
            return {"p": 1.0, "motivo": "de_cabeza", "etiquetas": [], "seguro": True}
        T = _frases(j)
        if T is not None:
            s = (T @ h) * 100.0
            e = np.exp(s - s.max())
            e /= e.sum()
            nt, npi = j["_nt"], j["_np"]
            u = j["frases"].get("umbral", 0.5)
            if e[:nt].sum() >= u:
                return {"p": float(e[:nt].sum()), "motivo": "techo", "etiquetas": [], "seguro": True}
            if e[nt:nt + npi].sum() >= u:
                return {"p": float(e[nt:nt + npi].sum()), "motivo": "piso", "etiquetas": [], "seguro": True}
        f = (np.array(m, np.float32) - j["_mu"]) / j["_sd"] * j["esc_caras"]
        p = _sig(float(np.concatenate([h, f]) @ j["_w"] + j["malo"]["b"]))
        return {"p": round(p, 3), "motivo": "", "etiquetas": [], "seguro": p <= j.get("sirve_seguro", 0.1)}
    except Exception:
        return None

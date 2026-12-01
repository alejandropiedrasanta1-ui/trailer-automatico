# -*- coding: utf-8 -*-
"""
hablantes.py - (1.9.28, la persona: «aplica todo» de la lista de IAs) QUIEN HABLA en cada frase de la transcripcion de
Whisper (voz_local), como lo trae la de DaVinci (campo «speaker»): escenas_ia.pasajes_de ya lo usa para quedarse con la
voz de UNA persona (el pastor, el brindis) y no con el publico; con Whisper todas las frases salian de la misma voz.

pyannote pide aceptar sus condiciones con una cuenta de Hugging Face; en su lugar: la huella de voz de cada frase con
WavLM x-vector (microsoft/wavlm-base-plus-sv, en el motor de CLIP: ia_tomas.huellas_voz) y se agrupan por parecido
(coseno >= MISMA_VOZ con el centro de un grupo). Las frases cortas (menos de MIN_S) toman la voz de la frase vecina.

etiquetar(ruta, segmentos) -> ["1", "2", ...] (una por segmento de Whisper: {"ini", "fin"}) o None.
"""
import subprocess

import rutas

SR = 16000
MIN_S = 1.0                 # frases mas cortas no se miden (la huella sale mala): heredan la de al lado
MAX_S = 8.0                 # de cada frase se mide como mucho esto (el centro)
MISMA_VOZ = 0.86            # coseno de WavLM x-vector desde el que dos frases son de la misma persona (el de su ficha)


def disponible():
    try:
        import ia_tomas
        return ia_tomas.con_voces()
    except Exception:
        return False


def _audio(ruta):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, timeout=600, creationflags=getattr(rutas, "SIN_VENTANA", 0))
    return np.frombuffer(r.stdout, np.float32)


def agrupar(embs, umbral=MISMA_VOZ):
    """Grupos por parecido: cada huella va al grupo cuyo centro se le parece mas (si pasa el umbral) o abre uno."""
    import numpy as np
    centros, cuantos, grupo = [], [], []
    for e in embs:
        e = e / max(1e-9, float(np.linalg.norm(e)))
        if centros:
            sim = [float(e @ (c / max(1e-9, float(np.linalg.norm(c))))) for c in centros]
            k = int(np.argmax(sim))
            if sim[k] >= umbral:
                centros[k] = centros[k] + e
                cuantos[k] += 1
                grupo.append(k)
                continue
        centros.append(e.copy())
        cuantos.append(1)
        grupo.append(len(centros) - 1)
    # el grupo con mas frases es «1», el siguiente «2»...
    orden = {k: str(n + 1) for n, k in enumerate(sorted(range(len(centros)), key=lambda k: -cuantos[k]))}
    return [orden[g] for g in grupo]


def etiquetar(ruta, segmentos):
    if not segmentos or not disponible():
        return None
    import ia_tomas
    au = _audio(ruta)
    if len(au) < SR:
        return None
    medir, trozos = [], []
    for i, s in enumerate(segmentos):
        a, b = float(s["ini"]), float(s["fin"])
        if b - a < MIN_S:
            continue
        m = (a + b) / 2.0
        a, b = max(a, m - MAX_S / 2), min(b, m + MAX_S / 2)
        t = au[int(a * SR):int(b * SR)]
        if len(t) >= int(MIN_S * SR):
            medir.append(i)
            trozos.append(t)
    if not trozos:
        return None
    embs = ia_tomas.huellas_voz(trozos)
    if embs is None:
        return None
    voces = dict(zip(medir, agrupar(list(embs))))
    out = []
    for i, s in enumerate(segmentos):              # las cortas: la de la frase medida mas cercana en el tiempo
        if i in voces:
            out.append(voces[i])
        else:
            c = (float(s["ini"]) + float(s["fin"])) / 2.0
            j = min(voces, key=lambda k: abs((float(segmentos[k]["ini"]) + float(segmentos[k]["fin"])) / 2.0 - c))
            out.append(voces[j])
    return out

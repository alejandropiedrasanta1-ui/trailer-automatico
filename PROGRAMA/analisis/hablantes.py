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


def _audio(ruta, sacado=None):
    import numpy as np
    if sacado:                                   # (23-dic, mejora 2838) el que ya oyó Whisper: no se saca dos veces
        try:
            return np.fromfile(sacado, np.float32)
        except OSError:
            pass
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


RETENER_S = 20.0               # (17-dic) el motor local queda vivo entre toma y toma (Whisper tarda 1-3 s por toma)


def _con_pyannote(au, segmentos):
    """(1-dic, la persona aceptó sus condiciones en Hugging Face; solo en ESTA PC, ia_local) QUIEN HABLA con pyannote
    speaker-diarization-community-1: cada frase de Whisper toma el hablante con mas tiempo encima de ella (o el turno mas
    cercano). MEDIDO: 11 s por 35 s de audio en el procesador. «1» = el que mas habla. None si no esta o falla."""
    try:
        import ia_local
        if not ia_local.disponible():
            return None
        ia_local.usar()
        try:
            turnos = ia_local.diarizar(au, SR)
        finally:
            ia_local.soltar(retener_s=RETENER_S)       # (17-dic) la toma siguiente llega en segundos
    except Exception:
        return None
    if not turnos:
        return None
    tiempo = {}
    for a, b, h in turnos:
        tiempo[h] = tiempo.get(h, 0.0) + (b - a)
    orden = {h: str(n + 1) for n, h in enumerate(sorted(tiempo, key=lambda h: -tiempo[h]))}
    out = []
    for s in segmentos:
        a, b = float(s["ini"]), float(s["fin"])
        encima = {}
        for ta, tb, h in turnos:
            x = min(b, tb) - max(a, ta)
            if x > 0:
                encima[h] = encima.get(h, 0.0) + x
        if encima:
            out.append(orden[max(encima, key=encima.get)])
        else:
            c = (a + b) / 2.0
            out.append(orden[min(turnos, key=lambda t: min(abs(t[0] - c), abs(t[1] - c)))[2]])
    return out


def etiquetar(ruta, segmentos, audio=None):
    if not segmentos:
        return None
    try:
        import ia_local
        local = ia_local.disponible()
    except Exception:
        local = False
    if not local and not disponible():
        return None
    au = _audio(ruta, audio)
    if len(au) < SR:
        return None
    if local:                                     # (1-dic) pyannote, si esta en esta PC; si falla, WavLM como antes
        voces = _con_pyannote(au, segmentos)
        if voces:
            return voces
    if not disponible():
        return None
    import ia_tomas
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

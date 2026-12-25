# -*- coding: utf-8 -*-
"""
canales_audio.py - (mejoras 2003 y 2004) El sonido de una toma que ENTRA a la línea (voz original, momento en vivo,
aplausos y risas de verdad, sonido natural) con los canales bien puestos en DaVinci.

El análisis ya lo midió (analizar_material._dos_canales, mejora 1883):
- «audio_un_lado» («izquierdo»/«derecho»): un micrófono a un solo canal; el otro, mudo. En DaVinci se oía de un lado.
  Con la 2003, el canal vivo va a los DOS lados.
- «audio_contrafase» (la correlación, < -0,5): un canal invertido; al pasarlo a mono (un celular, una bocina) se anula.
  Con la 2004, un solo canal a los dos lados. La API de DaVinci no invierte la fase de un canal
  (TimelineItem.SetSourceAudioChannelMapping solo elige qué canal de la fuente va a cada lado): con el mismo canal en
  los dos lados se oye lo mismo que invirtiendo uno, y en mono ya no se anula.
Solo se toca un clip estéreo de 2 canales (lo que se midió); lo demás se queda como estaba.
"""
import json


def _activa(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def que_hacer(it):
    """(qué, lado) para la toma: ("un_lado", 1|2), ("contrafase", 1) o (None, None)."""
    it = it or {}
    lado = it.get("audio_un_lado")
    if lado in ("izquierdo", "derecho") and _activa(2003):
        return "un_lado", (1 if lado == "izquierdo" else 2)
    if it.get("audio_contrafase") is not None and _activa(2004):
        return "contrafase", 1
    return None, None


def mapeo_nuevo(actual, lado):
    """El mapeo (dict para SetSourceAudioChannelMapping) con el canal `lado` (1 izquierdo, 2 derecho) de la pista
    estéreo de `actual` (lo que da GetSourceAudioChannelMapping, ya leído) en los dos lados; None si no es una pista
    estéreo de 2 canales o si ya está así."""
    tm = (actual or {}).get("track_mapping") or {}
    if len(tm) != 1:
        return None
    clave, pista = next(iter(tm.items()))
    idx = list((pista or {}).get("channel_idx") or [])
    if str((pista or {}).get("type") or "").lower() != "stereo" or len(idx) != 2 or not all(idx):
        return None
    canal = idx[lado - 1]
    if idx == [canal, canal]:
        return None
    return {"track_mapping": {clave: {"channel_idx": [canal, canal], "mute": bool(pista.get("mute", False)),
                                      "type": pista.get("type")}}}


def arreglar(x, it, cuenta=None):
    """x: el clip de audio (TimelineItem) de la toma it ya puesto en la línea. Devuelve "un_lado", "contrafase" o
    None (nada que hacer, o DaVinci no dejó). cuenta: dict {qué: n} que se va sumando."""
    que, lado = que_hacer(it)
    if que is None or x is None:
        return None
    try:
        nuevo = mapeo_nuevo(json.loads(x.GetSourceAudioChannelMapping() or "{}"), lado)
        if nuevo is None or not x.SetSourceAudioChannelMapping(json.dumps(nuevo)):
            return None
    except Exception:
        return None
    if cuenta is not None:
        cuenta[que] = cuenta.get(que, 0) + 1
    return que


def texto(cuenta):
    """Lo que se hizo, para el registro ("" si nada)."""
    partes = []
    if cuenta.get("un_lado"):
        partes.append("%d con el sonido de un solo lado, ahora a los dos (mejora 2003)" % cuenta["un_lado"])
    if cuenta.get("contrafase"):
        partes.append("%d en contrafase, con un solo canal a los dos lados (mejora 2004)" % cuenta["contrafase"])
    return ("Audio de las tomas: " + "; ".join(partes) + ".") if partes else ""

# -*- coding: utf-8 -*-
"""
mezcla.py - Mezcla de sonido medida: cada cancion y cada SFX de la timeline a su nivel.

Mide el volumen real (LUFS, EBU R128) del tramo exacto que suena de cada clip de audio y le pone la
ganancia que lo lleva al objetivo de su pista:
  MUSICA ............ -18 LUFS   (todas las canciones iguales: no hay saltos entre actos)
  SFX WHOOSH ........ -22        (presente en el corte)
  SFX CAMPANAS/GRITOS -23
  SFX CHISPA ........ -24
  SFX PUBLICO ....... -25        (ambiente bajo la musica)
  VOZ ............... -10        (la voz original: pastor, brindis, discursos; ver la nota en OBJETIVOS)
Los trozos cortos (cortes ritmicos de la intro) usan la ganancia de su misma cancion. El masterizado del
render deja despues todo el video a -14 LUFS. Cache en PROGRAMA\\datos\\analisis\\volumen.json.
"""
import os
import re
import json
import subprocess

# (1.5.7, la persona: «mejora los sfx») los efectos acompañan, no tapan la musica: 2-3 dB mas bajos que antes
# (30-nov, la persona: los SFX «se oyen poco») 3-4 dB mas arriba, siempre bajo la musica (-18): se sienten sin tapar
OBJETIVOS = [("MUSICA", -18.0), ("WHOOSH", -20.5), ("CAMPANAS", -22.0), ("GRITO", -23.0),
             ("CHISPA", -23.5), ("PUBLICO", -24.0), ("SFX", -22.5), ("VOZ", -10.0)]
# VOZ: se mide el audio de camara ENTERO (voz + ambiente), y despues el aislamiento de voz de Resolve le quita el
# ambiente: con -15 la voz quedaba unos 6 dB por debajo de la musica de alrededor (medido en el video final).
# (26-dic, mejora 3111; MEDIDO en el de 15 min de una boda: los discursos, ya limpios, y los bailes salían a -12 LUFS y la canción sola del final, a -20)
# lo que va EN VIVO y suena tal como se mide, sin que DaVinci lo aísle después: 3 dB sobre la música, y no 8
VIVO = -15.0
GANANCIA = (-18.0, 12.0)        # dB maximos que se baja / sube un clip
MIN_SEG = 1.0                   # clips mas cortos usan la ganancia de su cancion
import rutas
SIN_VENTANA = rutas.SIN_VENTANA


def objetivo_de(pista):
    p = (pista or "").upper()
    if "BAJA" in p:                 # la musica bajada debajo de la voz ya trae su nivel (build_trailers.bajar_musica)
        return None
    return next((v for k, v in OBJETIVOS if k in p), None)


def es_voz_limpia(ruta):
    """(22-dic, mejora 2575) ¿Es una voz ya separada de la música y del murmullo (analisis/voz_limpia)?"""
    return os.path.basename(os.path.dirname(ruta or "")).lower() == "voz_limpia"


def _tal_cual(it):
    """(mejora 3111) ¿Ese clip de VOZ suena como se mide? (sin el aislamiento de voz de DaVinci, que le quita el ambiente)"""
    try:
        return rutas.mejora(3111) and not (it.GetVoiceIsolationState() or {}).get("isEnabled")
    except Exception:
        return False


def medir_lufs(ruta, ini, dur):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", "%.3f" % max(0.0, ini), "-t", "%.3f" % dur,
                        "-i", ruta, "-vn", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600, creationflags=SIN_VENTANA)
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    v = float(i[-1]) if i else None
    return v if v is not None and v > -60 else None


def nivelar(tl, fps, base, log=print):
    """Ajusta AudioVolume de cada clip de audio de la timeline. Devuelve cuantos se ajustaron."""
    cache_ruta = os.path.join(rutas.ANALISIS, "volumen.json")
    try:
        with open(cache_ruta, encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        cache = {}
    largos, cortos = [], []
    for t in range(1, tl.GetTrackCount("audio") + 1):
        obj = objetivo_de(tl.GetTrackName("audio", t))
        if obj is None:
            continue
        tl.SetTrackLock("audio", t, False)
        for it in tl.GetItemListInTrack("audio", t) or []:
            mpi = it.GetMediaPoolItem()
            ruta = mpi.GetClipProperty("File Path") if mpi else ""
            if not ruta or not os.path.exists(ruta):
                continue
            dur = it.GetDuration() / float(fps)
            # (mejora 2575) la voz limpia se mide ya sin el ambiente: va al nivel de la voz aislada, no a -10
            suyo = VOZ_DAVINCI if es_voz_limpia(ruta) else VIVO if obj == -10.0 and _tal_cual(it) else obj
            (largos if dur >= MIN_SEG else cortos).append((t, suyo, it, ruta, it.GetLeftOffset() / float(fps), dur))
    ganancia_de = {}
    n = 0

    def poner(it, g):
        g = round(max(GANANCIA[0], min(GANANCIA[1], g)), 1)
        try:
            ok = it.SetProperties({"AudioVolume": g})
        except Exception:
            ok = False
        if not ok:
            try:
                ok = it.SetProperty("AudioVolume", g)
            except Exception:
                ok = False
        return bool(ok)

    for t, obj, it, ruta, ini, dur in largos:
        clave = "%s|%.2f|%.2f" % (ruta, ini, dur)
        if clave not in cache:
            cache[clave] = medir_lufs(ruta, ini, dur)
        medido = cache[clave]
        if medido is None:
            continue
        g = obj - medido
        ganancia_de.setdefault((t, ruta), g)
        n += poner(it, g)
    for t, obj, it, ruta, ini, dur in cortos:       # cortes ritmicos: misma ganancia que su cancion
        g = ganancia_de.get((t, ruta))
        if g is None:
            g = next((v for (pt, pr), v in ganancia_de.items() if pr == ruta), None)
        if g is not None:
            n += poner(it, g)
    os.makedirs(os.path.dirname(cache_ruta), exist_ok=True)
    with open(cache_ruta, "w", encoding="utf-8") as f:
        json.dump(cache, f)
    return n


# (1.9.46, la persona eligio «Voces niveladas en DaVinci» de lo nuevo de 21.2.1) DaVinci mide cada clip de la linea
# (TimelineItem.AnalyzeAudioLevels): ya con el aislamiento de voz puesto, que ffmpeg no puede medir (por eso la VOZ iba
# a -10 «en crudo», a ojo). Cada voz queda en VOZ_DAVINCI y, todas parejas, entre ellas a menos de 1 dB.
VOZ_DAVINCI = -16.0             # LUFS de la voz ya aislada: 2 dB sobre la musica (-18)
TOLERANCIA_DB = 0.7


def _modo_loudness(tl):
    """El modo de medida de DaVinci por sonoridad (ITU / EBU), no los de pico."""
    try:
        modos = tl.GetNormalizeAudioModes() or []
    except Exception:
        return None
    for clave in ("1770", "EBU", "R128", "ATSC", "Loud"):
        m = next((x for x in modos if clave.lower() in x.lower() and "peak" not in x.lower()), None)
        if m:
            return m
    return next((x for x in modos if "peak" not in x.lower()), None)


def voces_davinci(tl, log=print, meta=VOZ_DAVINCI):
    """Lleva cada clip de las pistas VOZ a VOZ_DAVINCI medido por DaVinci (despues de nivelar). Devuelve cuantas
    voces ajusto, o None si esta version de DaVinci no mide (antes de 21.2.1): entonces queda lo de nivelar().
    meta: otro volumen (las plantillas: según lo fuerte que va su canción, voz_sobre)."""
    modo = _modo_loudness(tl)
    if not modo:
        return None
    hechas, cortas = 0, []
    for t in range(1, tl.GetTrackCount("audio") + 1):
        if "VOZ" not in (tl.GetTrackName("audio", t) or "").upper():
            continue
        for it in tl.GetItemListInTrack("audio", t) or []:
            # (MEDIDO el 2-dic en 21.2.1: AnalyzeAudioLevels cuenta el volumen del clip y SU aislamiento de voz —la
            # musica bajo 7,5 LUFS aislada en el clip—, pero NO el de la pista) solo las voces aisladas en el clip:
            # las demas siguen con lo de nivelar() (medido en crudo, con su objetivo pensado para eso)
            try:
                if not (it.GetVoiceIsolationState() or {}).get("isEnabled"):
                    continue
            except Exception:
                continue
            try:
                med = (it.AnalyzeAudioLevels(modo) or {}).get("Integrated")
            except Exception:
                return None if hechas == 0 else hechas
            if med is None or med <= -60:
                continue
            falta = meta - float(med)
            if abs(falta) < TOLERANCIA_DB:
                continue
            try:
                vol = float(it.GetProperty("AudioVolume") or 0.0)
            except Exception:
                vol = 0.0
            g = round(max(GANANCIA[0], min(GANANCIA[1], vol + falta)), 1)
            try:
                ok = it.SetProperties({"AudioVolume": g}) or it.SetProperty("AudioVolume", g)
            except Exception:
                ok = False
            hechas += bool(ok)
            queda = float(med) + (g - vol if ok else 0.0)
            if queda < meta - 2.0:                # (25-dic, VISTO: decía «llevada a -16» y se había quedado en -27, sin oírse)
                cortas.append(queda)
    if hechas > len(cortas):
        log("Voces medidas por DaVinci (ya aisladas) y llevadas a %.0f LUFS: %d." % (meta, hechas - len(cortas)))
    if cortas:
        log("Aviso: %d voz(es) no llegan a su volumen (%.0f LUFS): se quedan en %s." % (
            len(cortas), meta, ", ".join("%.0f" % q for q in cortas)))
    return hechas


def voz_sobre(cancion):
    """(25-dic, mejora 3074) A cuánto va una voz (LUFS) sobre una canción que suena a `cancion` y baja debajo de ella. Con la música a su
    nivel de siempre (-18), VOZ_DAVINCI; las plantillas llevan la suya como viene (la Horizontal 2, a -8): 3 dB menos que ella."""
    return VOZ_DAVINCI if cancion is None else max(VOZ_DAVINCI, min(-11.0, cancion - 3.0))

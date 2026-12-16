# -*- coding: utf-8 -*-
"""
orden_linea.py - (16-dic, la persona: «quiero que seas más ordenado al meter los videos y armarlos, haz una estructura de
video más profesional») La línea queda como la deja un editor, al final del armado de cada versión (antes del render):

  nombrar_pistas      (mejora 2025) toda pista sin nombre («Video 1», «Audio 2» o vacía) se llama por lo que lleva:
                      TOMAS, TOMAS DE APOYO, FOTOS, TEXTOS, AJUSTE, EFECTOS, VOZ, MUSICA, MUSICA DE LA PLANTILLA, SFX.
                      Las que ya tienen nombre (las de la plantilla de la persona) no se tocan.
  marcar_capitulos    (mejora 2026) los marcadores de capítulo de la plantilla (MAQUILLAJE, IGLESIA, FIESTA) quedaban
                      donde estaban en la PLANTILLA, no donde el armado puso cada capítulo: se quitan de la línea del
                      evento (la plantilla no se toca) y van donde empieza cada capítulo de verdad, con su color (el de
                      sus clips) y su largo (marcador con duración: en la regla se ve el tramo); más el final de baile o
                      tierno y el cierre de la boda.
  enlazar_en_vivo     (mejora 2027) la toma que suena con su sonido (VOZ) queda enlazada con su imagen: al retocarla se
                      mueven juntas.

Todo por la API (nada de Fusion ni cuadros), en la línea ya asentada; cada paso por separado: si uno falla, los demás
siguen y se dice en el registro.
"""
import os
import re

try:
    import mejoras
except Exception:            # pragma: no cover
    mejoras = None

# el color del marcador de cada capítulo = el de sus clips (build_trailers.COLORES); la apertura, crema
COLOR_CAPITULO = {"APERTURA": "Cream", "MAQUILLAJE": "Purple", "IGLESIA": "Green", "FIESTA": "Pink"}
COLOR_MOMENTO = "Yellow"         # el final de la fiesta y el cierre
CAPITULOS = ("MAQUILLAJE", "IGLESIA", "FIESTA")
NOMBRE_DEFECTO = re.compile(r"^\s*(v[ií]deo|audio|subt[ií]tulos?|subtitle)?\s*\d*\s*$", re.I)
EXT_VIDEO = (".mp4", ".mov", ".mts", ".m2ts", ".avi", ".mkv", ".mxf", ".m4v", ".wmv", ".insv")
EXT_FOTO = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".dng", ".webp", ".bmp")
MUSICA_MIN_S = 20.0              # un audio suelto más largo que esto es música; más corto, SFX


def _activa(n):
    try:
        return mejoras.activa(n) if mejoras else True
    except Exception:
        return True


def _min_seg(s):
    s = max(0, int(round(s)))
    return "%d:%02d" % (s // 60, s % 60)


def _ruta(x):
    try:
        mpi = x.GetMediaPoolItem()
        return (mpi.GetClipProperty("File Path") or "") if mpi else ""
    except Exception:
        return ""


def _es_de_plantilla(ruta):
    try:
        import rutas
        return bool(rutas.es_video_de_plantilla(ruta))
    except Exception:
        return False


def _clase_video(x):
    r = _ruta(x).lower()
    if r.endswith(EXT_VIDEO):
        return "toma"
    if r.endswith(EXT_FOTO):
        return "efecto" if r.endswith(".png") else "foto"
    n = (x.GetName() or "").lower()
    if "adjustment" in n or "ajuste" in n:
        return "ajuste"
    if any(k in n for k in ("text", "titulo", "título", "title", "frase", "gracias")):
        return "texto"
    return "efecto"


def _clase_audio(x, fps):
    r = _ruta(x)
    if r.lower().endswith(EXT_VIDEO):
        return "plantilla" if _es_de_plantilla(r) else "voz"
    try:
        dur_s = float(x.GetDuration()) / float(fps)
    except Exception:
        dur_s = 0.0
    return "musica" if dur_s >= MUSICA_MIN_S else "sfx"


NOMBRE_VIDEO = {"toma": "TOMAS", "foto": "FOTOS", "texto": "TEXTOS", "ajuste": "AJUSTE", "efecto": "EFECTOS"}
NOMBRE_AUDIO = {"voz": "VOZ", "musica": "MUSICA", "plantilla": "MUSICA DE LA PLANTILLA", "sfx": "SFX"}


def nombrar_pistas(tl, fps=24, log=print):
    """(mejora 2025) Las pistas sin nombre, por lo que llevan. Devuelve cuántas se nombraron."""
    if not _activa(2025):
        return 0
    usados, cambios = set(), []
    for tipo in ("video", "audio"):
        for t in range(1, (tl.GetTrackCount(tipo) or 0) + 1):
            usados.add((tl.GetTrackName(tipo, t) or "").strip().upper())
    for tipo in ("video", "audio"):
        for t in range(1, (tl.GetTrackCount(tipo) or 0) + 1):
            actual = (tl.GetTrackName(tipo, t) or "").strip()
            if not NOMBRE_DEFECTO.match(actual):
                continue
            items = tl.GetItemListInTrack(tipo, t) or []
            if not items:
                continue
            clases = {}
            for x in items:
                k = _clase_video(x) if tipo == "video" else _clase_audio(x, fps)
                clases[k] = clases.get(k, 0) + 1
            k = max(clases.items(), key=lambda kv: kv[1])[0]
            if tipo == "video":
                nombre = NOMBRE_VIDEO.get(k, "VIDEO")
                if k == "toma" and t > 1:
                    nombre = "TOMAS DE APOYO"
            else:
                nombre = NOMBRE_AUDIO.get(k, "AUDIO")
            base, n = nombre, 2
            while nombre.upper() in usados:
                nombre, n = "%s %d" % (base, n), n + 1
            if tl.SetTrackName(tipo, t, nombre):
                usados.add(nombre.upper())
                cambios.append("%s%d %s" % ("V" if tipo == "video" else "A", t, nombre))
    if cambios and log:
        log("Pistas con nombre: %s." % ", ".join(cambios))
    return len(cambios)


def _poner_marcador(tl, f, color, nombre, nota, dur, dato):
    """AddMarker en f; si ya hay uno en ese cuadro (un ACTO de la plantilla), en el siguiente libre (hasta 3)."""
    for k in range(4):
        try:
            if tl.AddMarker(int(f) + k, color, nombre, nota, max(1, int(dur) - k), dato):
                return int(f) + k
        except Exception:
            return None
    return None


def marcar_capitulos(tl, zonas, fps, extra=(), n_planos=None, log=print):
    """(mejora 2026) zonas = [(capítulo, inicio_f, fin_f)] en cuadros desde el inicio de la línea (como sus marcadores);
    extra = [(cuadro, nombre, nota)] (el final de la fiesta, el cierre). Quita los marcadores de capítulo de la
    plantilla y los pone donde quedó cada capítulo. Devuelve cuántos puso."""
    if not _activa(2026) or not zonas:
        return 0
    quitados = 0
    for f, m in list((tl.GetMarkers() or {}).items()):
        n = str(m.get("name") or "").strip().upper()
        if n in CAPITULOS or n == "APERTURA" or str(m.get("customData") or "").startswith("trailer:"):
            try:
                if tl.DeleteMarkerAtFrame(int(f)):
                    quitados += 1
            except Exception:
                pass
    puestos = []
    for k, (cap, z0, z1) in enumerate(zonas):
        if z1 - z0 < fps:
            continue
        nota = "Capítulo %d de %d · %s – %s (%s)%s" % (
            k + 1, len(zonas), _min_seg(z0 / float(fps)), _min_seg(z1 / float(fps)), _min_seg((z1 - z0) / float(fps)),
            " · %d planos" % n_planos[cap] if n_planos and n_planos.get(cap) else "")
        f = _poner_marcador(tl, z0, COLOR_CAPITULO.get(cap, "Sand"), cap, nota, z1 - z0, "trailer:capitulo")
        if f is not None:
            puestos.append("%s %s" % (cap, _min_seg(z0 / float(fps))))
    for f0, nombre, nota in extra or ():
        if f0 is None:
            continue
        f = _poner_marcador(tl, f0, COLOR_MOMENTO, nombre, nota, 1, "trailer:momento")
        if f is not None:
            puestos.append("%s %s" % (nombre, _min_seg(f0 / float(fps))))
    if log and (puestos or quitados):
        log("Marcadores de capítulo: %s (%d de la plantilla quitados: marcaban dónde iba cada capítulo en la "
            "plantilla, no en este video)." % (", ".join(puestos), quitados))
    return len(puestos)


def enlazar_en_vivo(tl, log=print):
    """(mejora 2027) La toma en vivo y su sonido (misma toma, mismo cuadro de inicio) enlazadas. Devuelve cuántas."""
    if not _activa(2027):
        return 0
    imagenes = {}
    for t in range(1, (tl.GetTrackCount("video") or 0) + 1):
        for x in tl.GetItemListInTrack("video", t) or []:
            try:
                mpi = x.GetMediaPoolItem()
                if mpi:
                    imagenes.setdefault((mpi.GetUniqueId(), int(x.GetStart())), x)
            except Exception:
                pass
    n = 0
    for t in range(1, (tl.GetTrackCount("audio") or 0) + 1):
        for a in tl.GetItemListInTrack("audio", t) or []:
            try:
                mpi = a.GetMediaPoolItem()
                v = imagenes.get((mpi.GetUniqueId(), int(a.GetStart()))) if mpi else None
                if v is not None and not (a.GetLinkedItems() or []) and tl.SetClipsLinked([v, a], True):
                    n += 1
            except Exception:
                pass
    if n and log:
        log("Tomas en vivo: %d con su sonido enlazado (se mueven juntas al retocar)." % n)
    return n


def ordenar(tl, fps, zonas=None, extra=(), n_planos=None, log=print):
    """Los tres pasos, cada uno por su lado. Devuelve {paso: cuántos}."""
    out = {}
    for nombre, fn in (("pistas", lambda: nombrar_pistas(tl, fps, log)),
                       ("capitulos", lambda: marcar_capitulos(tl, zonas, fps, extra, n_planos, log)),
                       ("en_vivo", lambda: enlazar_en_vivo(tl, log))):
        try:
            out[nombre] = fn()
        except Exception as ex:
            out[nombre] = 0
            if log:
                log("Orden de la línea (%s): no se pudo (%s)" % (nombre, ex))
    return out

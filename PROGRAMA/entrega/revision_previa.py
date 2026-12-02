# -*- coding: utf-8 -*-
"""
revision_previa.py - (1.9.46, la persona eligio «Revisión antes del render» de lo nuevo de DaVinci 21.2.1) Antes de
renderizar, cada línea ya armada se mira EN DaVinci (Timeline.ExportFrame, nuevo en 21.2): un cuadro en la mitad de
cada plano. Así se encuentra lo que antes solo aparecía en el video terminado, cuando ya se había gastado el render:

  - clips sin enlazar (el archivo ya no está): se reenlazan solos (motor.reenlazar) y se vuelve a mirar;
  - «Media Offline» (el cuadro rojo de DaVinci) y cuadros en negro donde debería haber imagen.

Lo que siga mal queda con un marcador morado «REVISAR (ANTES DEL RENDER)» en la línea, en una hoja con esos cuadros
(EVENTO TERMINADO - <evento>/REVISAR/<línea> (antes del render).jpg, que la pantalla de trabajo enseña: «Hoja
REVISAR: …») y en el registro. Nunca frena el armado: si algo de esto falla, se sigue como antes.
"""
import base64
import io
import os
import time

import rutas

MAX_CUADROS = 60                 # por línea (un cuadro por video distinto; si hay más, se reparten parejo)
LADO = 160                       # cada cuadro se pide así de chico: solo se mide su luz y su color
NEGRO_LUZ = 10                   # luz media (0-255) por debajo de esto, y casi sin variación: negro
NEGRO_VARIA = 6
MARCADOR = "REVISAR (ANTES DEL RENDER)"
CARPETA_REVISAR = "REVISAR"


def _ruta_media(item):
    try:
        mpi = item.GetMediaPoolItem()
        return (mpi.GetClipProperty("File Path") or "") if mpi is not None else ""
    except Exception:
        return ""


def _es_texto(ruta):
    """Los PNG de los textos y las secuencias de captions no se miran (son transparentes: dan «negro»)."""
    r = ruta.lower()
    return r.endswith((".png", ".tif", ".tiff", ".exr")) or "%" in r


def sin_enlazar(timeline):
    """[(item, ruta)] de los planos de video cuyo archivo ya no está."""
    out = []
    for pista in range(1, (timeline.GetTrackCount("video") or 0) + 1):
        for it in timeline.GetItemListInTrack("video", pista) or []:
            r = _ruta_media(it)
            if r and not _es_texto(r) and not os.path.exists(r):
                out.append((it, r))
    return out


def _medir(datos):
    """(luz media, variación, rojo) de un cuadro en base64."""
    from PIL import Image, ImageStat
    im = Image.open(io.BytesIO(base64.b64decode(datos))).convert("RGB")
    st = ImageStat.Stat(im)
    r, g, b = st.mean
    luz = 0.299 * r + 0.587 * g + 0.114 * b
    varia = sum(st.stddev) / 3.0
    return luz, varia, r - max(g, b)


def _planos(timeline):
    """[(cuadro de la línea, nombre)] UN cuadro por cada video distinto de la pista 1 (en la mitad del primer plano que
    lo usa). (MEDIDO el 2-dic: DaVinci tarda 0,34 s por cuadro, también en hoja: uno por plano eran 26 s en una línea de
    75 planos; uno por video, ~9 s) Lo que puede salir negro en un plano suelto se mira aparte, sin cuadros
    (_fuera_del_video)."""
    st = timeline.GetStartFrame()
    out, vistos = [], set()
    for it in timeline.GetItemListInTrack("video", 1) or []:
        r = _ruta_media(it)
        if not r or _es_texto(r) or r in vistos:
            continue
        a, b = it.GetStart() - st, it.GetEnd() - st
        if b - a >= 3:
            vistos.add(r)
            out.append((int(a + (b - a) // 2), it.GetName() or os.path.basename(r)))
    if len(out) > MAX_CUADROS:
        paso = len(out) / float(MAX_CUADROS)
        out = [out[int(k * paso)] for k in range(MAX_CUADROS)]
    return out


def _fuera_del_video(timeline):
    """[(cuadro, motivo, nombre)] de los planos que piden más de lo que dura su video (esa parte sale en negro): se
    compara el final del tramo usado con los cuadros del archivo, sin pedirle imagen a DaVinci."""
    st = timeline.GetStartFrame()
    out = []
    for pista in range(1, (timeline.GetTrackCount("video") or 0) + 1):
        for it in timeline.GetItemListInTrack("video", pista) or []:
            r = _ruta_media(it)
            if not r or _es_texto(r) or r.lower().endswith((".jpg", ".jpeg")):
                continue
            try:
                total = int(it.GetMediaPoolItem().GetClipProperty("Frames") or 0)
                fin = int(it.GetSourceEndFrame())
            except Exception:
                continue
            if total and fin > total + 1:
                out.append((int(it.GetStart() - st), "se sale del video (negro al final)", it.GetName() or ""))
    return out


def revisar_linea(resolve, project, timeline, log=print):
    """Mira una línea. Devuelve [(cuadro, motivo, nombre)] de lo que sigue mal."""
    malos = []
    perdidos = sin_enlazar(timeline)
    if perdidos:
        log("Antes del render: %d planos sin su archivo en «%s»; los reenlazo." % (len(perdidos), timeline.GetName()))
        try:
            import motor
            motor.reenlazar(project, log)
        except Exception as ex:
            log("Aviso: no se pudieron reenlazar (%s)" % ex)
        st = timeline.GetStartFrame()
        malos += [(int(it.GetStart() - st), "sin archivo: %s" % os.path.basename(r), it.GetName() or "")
                  for it, r in sin_enlazar(timeline)]
    malos += _fuera_del_video(timeline)
    try:
        project.SetCurrentTimeline(timeline)
    except Exception:
        pass
    vistos = 0
    for cuadro, nombre in _planos(timeline):
        try:
            res = timeline.ExportFrame(cuadro, {"outputType": "encodedString", "encodedImageFormat": "jpg",
                                                "maxDimension": LADO, "quality": 70}) or {}
        except Exception:
            res = {}
        if not res.get("success") or not res.get("data"):
            continue
        vistos += 1
        try:
            luz, varia, rojo = _medir(res["data"])
        except Exception:
            continue
        if rojo > 90 and luz < 120:
            malos.append((cuadro, "Media Offline", nombre))
        elif luz < NEGRO_LUZ and varia < NEGRO_VARIA:
            malos.append((cuadro, "en negro", nombre))
    if vistos == 0:
        log("Antes del render: DaVinci no dio cuadros de «%s» (esta versión no exporta cuadros); se sigue." %
            timeline.GetName())
    return malos


def _hoja(timeline, evento, malos, fps, log):
    """La hoja con los cuadros de lo que sigue mal (Timeline.ExportThumbnails), en REVISAR/."""
    try:
        carpeta = os.path.join(rutas.carpeta_terminado(evento), CARPETA_REVISAR)
        os.makedirs(carpeta, exist_ok=True)
        nombre = rutas.limpiar_nombre(rutas.nombre_video(timeline.GetName()))
        ruta = os.path.join(carpeta, "%s (antes del render).jpg" % nombre)
        cuadros = [{"frameOffset": c, "label": "%d:%02d %s" % (c // fps // 60, c // fps % 60, motivo)}
                   for c, motivo, _n in malos[:24]]
        res = timeline.ExportThumbnails(cuadros, {"outputType": "file", "filePath": ruta, "maxDimension": 2400,
                                                  "quality": 85}) or {}
        if res.get("success") and os.path.isfile(ruta):
            log("Hoja REVISAR: %s (%d avisos)" % (ruta, len(malos)))
            return ruta
    except Exception as ex:
        log("Aviso: la hoja de antes del render no se hizo (%s)" % ex)
    return None


def revisar(evento, etiquetas, log=print):
    """Las líneas de este armado (por su etiqueta), antes de renderizar. Devuelve cuántos avisos quedaron."""
    if os.environ.get("TRAILER_REVISION_PREVIA") == "0" or not evento:
        return 0
    import motor
    t0 = time.time()
    total = 0
    with motor.CANDADO:
        r = motor.conectar_resolve(log)
        p = r.GetProjectManager().GetCurrentProject()
        lineas = [p.GetTimelineByIndex(i) for i in range(1, p.GetTimelineCount() + 1)]
        lineas = [t for t in lineas if t is not None and (t.GetName() or "").startswith(evento + " - ")
                  and (not etiquetas or rutas.etiqueta_de(t.GetName()) in etiquetas)]
        if not lineas:
            return 0
        log("== Revisión antes del render: %d líneas ==" % len(lineas))
        for tl in lineas:
            try:
                fps = int(round(float(tl.GetSetting("timelineFrameRate") or 24)))
            except Exception:
                fps = 24
            try:
                malos = revisar_linea(r, p, tl, log)
            except Exception as ex:
                log("Aviso: no pude revisar «%s» antes del render (%s)" % (tl.GetName(), ex))
                continue
            if not malos:
                log("Antes del render: «%s» bien (cada plano con imagen y su archivo)." % tl.GetName())
                continue
            total += len(malos)
            st = tl.GetStartFrame()
            for cuadro, motivo, nombre in malos:
                try:
                    tl.AddMarker(st + cuadro, "Purple", MARCADOR, "%s · %s" % (motivo, nombre), 1)
                except Exception:
                    pass
            log("REVISAR (ANTES DEL RENDER) «%s»: %d planos (%s). Quedan marcadores morados en la línea." % (
                tl.GetName(), len(malos), ", ".join(sorted({m for _c, m, _n in malos}))))
            _hoja(tl, evento, malos, fps, log)
        try:
            if not motor._sin_titulo(p.GetName()):
                r.GetProjectManager().SaveProject()
        except Exception:
            pass
    log("Revisión antes del render en %.0f s: %s." % (time.time() - t0, "%d avisos" % total if total else "todo bien"))
    return total

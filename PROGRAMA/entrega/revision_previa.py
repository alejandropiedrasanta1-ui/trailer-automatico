# -*- coding: utf-8 -*-
"""
revision_previa.py - (1.9.46, la persona eligio «Revisión antes del render» de lo nuevo de DaVinci 21.2.1) Antes de
renderizar, cada línea ya armada se mira EN DaVinci (Timeline.ExportFrame, nuevo en 21.2): un cuadro en la mitad de
cada plano. Así se encuentra lo que antes solo aparecía en el video terminado, cuando ya se había gastado el render:

  - clips sin enlazar (el archivo ya no está): se reenlazan solos (motor.reenlazar) y se vuelve a mirar;
  - «Media Offline» (el cuadro rojo de DaVinci) y cuadros en negro donde debería haber imagen.

(22-dic, mejora 2605) Y lo que sabe el juez de las tomas (armado/juez_plan.linea_vista) de cada plano tal como quedó en
la línea, sin IA ni cuadros nuevos: los que da por malos (no hubo con qué cambiarlos) y los que nadie llegó a mirar.

Lo que siga mal queda con un marcador morado «REVISAR (ANTES DEL RENDER)» en la línea, en una hoja con esos cuadros
(EVENTO TERMINADO - <evento>/REVISAR/<línea> (antes del render).jpg, que la pantalla de trabajo enseña: «Hoja
REVISAR: …») y en el registro. Nunca frena el armado: si algo de esto falla, se sigue como antes.
"""
import base64
import io
import json
import os
import time

import rutas

MAX_CUADROS = 60                 # por línea (un cuadro por video distinto; si hay más, se reparten parejo)
LADO = 160                       # cada cuadro se pide así de chico: solo se mide su luz y su color
NEGRO_LUZ = 10                   # luz media (0-255) por debajo de esto, y casi sin variación: negro
NEGRO_VARIA = 6
ROJO_DE_VERDAD = 45              # (2704) lo que el rojo pasa del verde y del azul en una escena con luz roja
MARCADOR = "REVISAR (ANTES DEL RENDER)"
CARPETA_REVISAR = "REVISAR"
AVISO_MAX = 12                   # los que se nombran, con su segundo, en el registro (la hoja y los marcadores, todos)


def _corto(nombre):
    """«010» de «VIDEO HORIZONTAL 010 A-ROLL…», como los nombra el juez."""
    try:
        import nota_plan
        return nota_plan.nombre_corto(nombre)
    except Exception:
        return os.path.splitext(str(nombre))[0][:24]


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


# (9-dic, la persona: «que se arme en segundos»; MEDIDO en la boda 27-nov: la revisión de 5 líneas, 174 s de los 10 min
# antes del render, a 0,68 s por cuadro que da DaVinci) Un video que DaVinci ya enseñó BIEN (con imagen, ni «Media
# Offline» ni negro) no se le vuelve a pedir: ni en la línea siguiente del mismo armado ni al rearmar. Queda en
# datos/analisis/revision_previa_vistos.json por archivo (nombre, tamaño y fecha: si el archivo cambia, se mira otra
# vez). Lo demás de la revisión (archivos sin enlazar, huecos, planos más largos que su video) se hace SIEMPRE: no
# pide cuadros. Interruptor 101; TRAILER_REVISION_RECORDAR=0 lo apaga.
_VISTOS = {"datos": None, "sucio": False}
VISTOS_MAX = 20000


def _archivo_vistos():
    return os.path.join(rutas.ANALISIS, "revision_previa_vistos.json")


def _recordar():
    if os.environ.get("TRAILER_REVISION_RECORDAR", "").strip() == "0":
        return False
    try:
        import mejoras
        return mejoras.activa(101)
    except Exception:
        return True


def _clave_video(ruta):
    try:
        s = os.stat(ruta)
        return "%s|%d|%d" % (os.path.basename(ruta), s.st_size, int(s.st_mtime))
    except OSError:
        return None


def _vistos():
    if _VISTOS["datos"] is None:
        try:
            with open(_archivo_vistos(), encoding="utf-8") as f:
                d = json.load(f)
            _VISTOS["datos"] = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            _VISTOS["datos"] = {}
    return _VISTOS["datos"]


def _guardar_vistos():
    if not _VISTOS["sucio"] or _VISTOS["datos"] is None:
        return
    try:
        d = _VISTOS["datos"]
        if len(d) > VISTOS_MAX:                   # lo más viejo, fuera
            for k in sorted(d, key=d.get)[:len(d) - VISTOS_MAX]:
                d.pop(k, None)
        os.makedirs(rutas.ANALISIS, exist_ok=True)
        with open(_archivo_vistos() + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(_archivo_vistos() + ".tmp", _archivo_vistos())
        _VISTOS["sucio"] = False
    except (OSError, TypeError, ValueError):
        pass


def _planos(timeline, ya=None):
    """[(cuadro de la línea, nombre, clave del video, plano)] UN cuadro por cada video distinto de la pista 1 (en la mitad
    del primer plano que lo usa). (MEDIDO el 2-dic: DaVinci tarda 0,34 s por cuadro, también en hoja: uno por plano
    eran 26 s en una línea de 75 planos; uno por video, ~9 s) Lo que puede salir negro en un plano suelto se mira
    aparte, sin cuadros (_fuera_del_video). `ya`: claves de los videos que DaVinci ya enseñó bien (no se piden)."""
    st = timeline.GetStartFrame()
    out, vistos, sabidos = [], set(), 0
    for it in timeline.GetItemListInTrack("video", 1) or []:
        r = _ruta_media(it)
        if not r or _es_texto(r) or r in vistos:
            continue
        a, b = it.GetStart() - st, it.GetEnd() - st
        if b - a >= 3:
            vistos.add(r)
            k = _clave_video(r) if ya is not None else None
            if k and k in ya:
                sabidos += 1
                continue
            out.append((int(a + (b - a) // 2), it.GetName() or os.path.basename(r), k, it))
    if len(out) > MAX_CUADROS:
        paso = len(out) / float(MAX_CUADROS)
        out = [out[int(k * paso)] for k in range(MAX_CUADROS)]
    _planos.sabidos = sabidos
    return out


def _roja_de_verdad(it):
    """(23-dic, mejora 2704) DaVinci enseñó el plano en rojo: ¿es su «Media Offline» o la escena es así (una pista de
    baile con luz roja)? Se mira el mismo segundo en el archivo: si ahí también es rojo, no hay nada que avisar."""
    try:
        import orientacion
        mpi = it.GetMediaPoolItem()
        t = (float(it.GetSourceStartFrame()) + float(it.GetSourceEndFrame())) / 2.0 / float(mpi.GetClipProperty("FPS"))
        jpg = orientacion._jpeg(_ruta_media(it), t, LADO)
        return bool(jpg) and _medir(base64.b64encode(jpg))[2] > ROJO_DE_VERDAD
    except Exception:
        return False


def _fuera_del_video(timeline):
    """[(cuadro, motivo, nombre)] de los planos que piden más de lo que dura su video (esa parte sale en negro): se
    compara el final del tramo usado con los cuadros del archivo, sin pedirle imagen a DaVinci. (2704) El cuadro es
    donde empieza lo negro, no donde empieza el plano."""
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
                en = int(it.GetStart() - st)
                try:
                    ini, largo = int(it.GetSourceStartFrame()), int(it.GetEnd() - it.GetStart())
                    if _mejora(2704) and fin > ini:
                        en += int(max(0.0, min(1.0, (total - ini) / float(fin - ini))) * largo)
                except Exception:
                    pass
                out.append((en, "se sale del video (negro al final)", it.GetName() or ""))
    return out


# (2-dic, la persona: «pule para que no exista ningún cuadro negro») MEDIDO en su Plantilla 3 (blackdetect): 32 cuadros
# negros de 1 cuadro, 29 justo en un corte: la toma de 29,97 o 59,94 c/s en una línea de 25 entraba 1 cuadro corta
# (endFrame redondeado) y los lentos igual («plano lento 3 quedó de 136 cuadros (hueco 137)»); en DaVinci, 19 huecos en la
# pista 1 de esa línea. Antes del render, todo hueco donde ninguna pista tiene imagen (los PNG de textos y captions no
# cuentan: son transparentes) se tapa alargando el plano de antes (TimelineItem.SetEnd) o adelantando el de después
# (SetStart); y el plano que pide más de lo que dura su archivo (negro al final) se recorta a su final y el hueco se tapa.
HUECO_MAX_F = 48                 # un hueco más largo no es un desfase de redondeo: se avisa (y se intenta igual)
CAPAS = ("LUZ", "PERSONA")       # overlays.PISTA y persona_delante.PISTA: dejan ver lo de abajo


def _es_capa(it, pista):
    """(23-dic, mejora 2704) ¿El clip deja ver lo que tiene debajo (un destello, un quemado de película: «Pantalla»)?"""
    try:
        return pista > 1 and int(it.GetProperty("CompositeMode") or 0) != 0
    except Exception:
        return False


def _cubren(timeline):
    """[(inicio, fin exclusivo, pista, item)] de los planos con imagen (con archivo, no PNG de texto) de todas las pistas
    de video encendidas, por inicio. (2704) Los destellos no cuentan: van centrados en los cortes, justo donde queda el
    hueco de 1 cuadro, y con ellos encima el hueco no se veía ni se tapaba."""
    out, capas = [], _mejora(2704)
    for pista in range(1, (timeline.GetTrackCount("video") or 0) + 1):
        try:
            if timeline.GetIsTrackEnabled("video", pista) is False:
                continue
            if capas and pista > 1 and (timeline.GetTrackName("video", pista) or "").strip().upper() in CAPAS:
                continue
        except Exception:
            pass
        for it in timeline.GetItemListInTrack("video", pista) or []:
            r = _ruta_media(it)
            if not r or _es_texto(r) or (capas and _es_capa(it, pista)):
                continue
            try:
                if it.GetClipEnabled() is False:
                    continue
            except Exception:
                pass
            out.append((int(it.GetStart()), int(it.GetEnd()), pista, it))
    return sorted(out, key=lambda t: (t[0], t[2]))


def huecos(timeline):
    """[(desde, hasta)] cuadros de la línea (de su inicio al último plano) que ninguna pista cubre con imagen."""
    tramos = _cubren(timeline)
    out, hasta = [], int(timeline.GetStartFrame())
    for a, b, _p, _it in tramos:
        if a > hasta:
            out.append((hasta, a))
        hasta = max(hasta, b)
    return out


def tapar_huecos(timeline, log=print, hacer=True):
    """Tapa los huecos sin imagen y recorta lo que se pasa de su archivo (ver arriba). Devuelve (tapados, quedan).
    hacer=False: solo cuenta (para probar sin tocar la línea)."""
    recortados = 0
    for a, b, _p, it in _cubren(timeline):
        try:
            off = float(it.GetRightOffset() or 0)
        except Exception:
            continue
        if off <= -1.0 and (b - a) + off > 2:
            if not hacer or it.SetEnd(b + int(off)):
                recortados += 1
    hs = huecos(timeline)
    tapados, quedan = 0, []
    tramos = _cubren(timeline)
    for g0, g1 in hs:
        if g1 - g0 > HUECO_MAX_F:
            log("Aviso: hueco sin imagen de %d cuadros en «%s» (cuadro %d)." % (g1 - g0, timeline.GetName(),
                                                                               g0 - timeline.GetStartFrame()))
        if not hacer:
            tapados += 1
            continue
        antes = sorted([t for t in tramos if t[1] == g0], key=lambda t: t[2])
        despues = sorted([t for t in tramos if t[0] == g1], key=lambda t: t[2])
        ok = False
        for _a, _b, _p, it in antes:
            try:
                if float(it.GetRightOffset() or 0) >= (g1 - g0) and it.SetEnd(g1):
                    ok = True
                    break
            except Exception:
                pass
        if not ok:
            for _a, _b, _p, it in despues:
                try:
                    if float(it.GetLeftOffset()) >= (g1 - g0) and it.SetStart(g0):
                        ok = True
                        break
                except Exception:
                    pass
        if ok:
            tapados += 1
        else:
            quedan.append((g0, g1))
    try:
        # (2-dic, VISTO en la HORIZONTAL 3: la música pasaba 8,9 s de su archivo y la línea acababa 9 s después de la
        # imagen; la API no deja recortar ese audio) si algo sigue después de la última imagen, la entrada y la salida
        # de la línea van a la imagen: «Renderizar lo editado» (motor.renderizar_editado) renderiza solo eso
        tramos_f = _cubren(timeline)
        st_l = timeline.GetStartFrame()
        fin_img = max(b for _a, b, _p, _it in tramos_f) if tramos_f else None
        if hacer and fin_img is not None and timeline.GetEndFrame() > fin_img + 1:
            if timeline.SetMarkInOut(0, int(fin_img - st_l - 1)):
                log("Antes del render: «%s»: después de la última imagen solo hay audio (%.1f s): entrada y salida "
                    "marcadas en la imagen." % (timeline.GetName(), (timeline.GetEndFrame() - fin_img) /
                                                float(timeline.GetSetting("timelineFrameRate") or 24)))
    except Exception:
        pass
    if recortados or tapados or quedan:
        log("Antes del render: «%s»: %d hueco%s sin imagen tapado%s%s%s." % (
            timeline.GetName(), tapados, "" if tapados == 1 else "s", "" if tapados == 1 else "s",
            "; %d plano%s recortado%s a su archivo" % (recortados, "" if recortados == 1 else "s",
                                                       "" if recortados == 1 else "s") if recortados else "",
            "; %d sin tapar (sin material a los lados)" % len(quedan) if quedan else ""))
    return tapados, quedan


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _a_la_pagina(etq, cuadro, datos, luz, ok, log, carpetas):
    """(22-dic, mejora 2621, para la página del armado) «cuadro revisado | {…}»: el cuadro que DaVinci acaba de enseñar,
    guardado en vistas_previas/revision/<línea>/<cuadro>.jpg (lo de la vez pasada se quita al empezar la línea)."""
    if not _mejora(2621):
        return
    try:
        import vista_previa
        carpeta = os.path.join(rutas.DATOS, "vistas_previas", "revision", vista_previa._seguro(etq))
        if carpeta not in carpetas:
            os.makedirs(carpeta, exist_ok=True)
            for f in os.listdir(carpeta):            # solo lo que escribe esto: <número>.jpg
                if f.endswith(".jpg") and f[:-4].isdigit():
                    os.remove(os.path.join(carpeta, f))
            carpetas.add(carpeta)
        ruta = os.path.join(carpeta, "%d.jpg" % cuadro)
        with open(ruta, "wb") as f:
            f.write(base64.b64decode(datos))
        log("cuadro revisado | " + json.dumps({"l": etq, "f": int(cuadro), "luz": int(round(luz)), "ok": int(bool(ok)),
                                               "j": ruta}, ensure_ascii=False))
    except Exception:
        pass


def _resumen(avisos, sin_ver):
    """Cómo acabó la revisión: «todo bien», «3 avisos», «1 aviso y 2 videos sin revisar» (lo leen la página y el registro)."""
    partes = []
    if avisos:
        partes.append("%d aviso%s" % (avisos, "" if avisos == 1 else "s"))
    if sin_ver:
        partes.append("%d video%s sin revisar" % (sin_ver, "" if sin_ver == 1 else "s"))
    return " y ".join(partes) or "todo bien"


def _del_juez(timeline, log):
    """(22-dic, mejora 2605; VISTO corte por corte en el XV 19-dic: la revisión del video terminado dijo «nada fuera de
    lugar» en tres videos con 14 planos malos, y de siete planos no había visto un cuadro nadie) [(cuadro, motivo,
    nombre)] de los planos de la línea, tal como quedaron, que el juez de las tomas da por malos; los que nadie miró,
    al registro. Con su memoria: ni IA ni cuadros nuevos (0,2-0,5 s por línea)."""
    if not _mejora(2605):
        return []
    try:
        import juez_plan
        import nota_plan
        planos = juez_plan.linea_vista(rutas.etiqueta_de(timeline.GetName()))
        if not planos:
            return []
        fps = float(timeline.GetSetting("timelineFrameRate") or 24)
        sin = juez_plan.seguidos([dict(x, malo="") for x in planos if not x["n"]])
        malos = juez_plan.seguidos([x for x in planos if x["malo"]])

        def di(xs):
            return ", ".join("%s (%s%s)" % (juez_plan._mmss(x["s"]), nota_plan.nombre_corto(x["item"]["ruta"]),
                                            ", " + x["malo"] if x["malo"] else "") for x in xs[:12]) + (
                " …" if len(xs) > 12 else "")
        if malos:
            log("Antes del render: «%s»: %d plano%s que el juez da por malo%s y no hubo con qué cambiar: %s." % (
                timeline.GetName(), len(malos), "" if len(malos) == 1 else "s", "" if len(malos) == 1 else "s", di(malos)))
        if sin and juez_plan.la_conoce(planos):
            log("Antes del render: «%s»: %d de %d planos sin que el juez los haya mirado: %s." % (
                timeline.GetName(), sum(x["k"] for x in sin), len(planos), di(sin)))
        return [(int(x["s"] * fps), "se ve mal: %s" % x["malo"], os.path.basename(x["item"]["ruta"])) for x in malos]
    except Exception as ex:
        log("Aviso: no se cruzó «%s» con el juez de las tomas (%s)" % (timeline.GetName(), ex))
        return []


def _del_plan(timeline, malos, log):
    """(23-dic, mejora 2819; VISTO en la boda 14-nov: el de 30 min salió con la misma toma diez veces seguidas y esta revisión
    dijo que estaba bien, porque cada plano por sí mismo lo estaba) [(cuadro, motivo, toma)] de lo que se nota al ver el video
    de corrido y el plan no pudo arreglar (armado/revisar_plan.py), si sigue en la línea; sin repetir lo que ya dijo el juez."""
    if not _mejora(2819):
        return []
    try:
        import revisar_plan
        fps = _fps(timeline)
        ya = [c / fps for c, _m, _n in malos]
        xs = [x for x in revisar_plan.en_la_linea(rutas.etiqueta_de(timeline.GetName()))
              if x["clase"] not in ("malo", "espaldas") or not any(abs(x["s"] - t) < 6.0 for t in ya)]
        return [(int(x["s"] * fps), x["que"].replace(", ", " "), x["toma"]) for x in xs]
    except Exception as ex:
        log("Aviso: no se leyó lo que quedó del plan de «%s» (%s)" % (timeline.GetName(), ex))
        return []


TRANSPARENTES = ("texto_transparente.png", "texto_vertical.png")      # las del programa (build_trailers.png_texto): sobre ellas va cada texto


def avisar_vacios(timeline, log=print):
    """(25-dic, VISTO en la boda 62: el velo de los títulos iba puesto en todos los videos, VACÍO, y nadie lo decía) Un texto o un velo del
    programa es una imagen transparente SUYA con su composición de Fusion dentro; sin ella no se ve nada. Los que estén así, al registro: solo
    se dice, la línea no se toca. Devuelve sus nombres."""
    vacios = []
    for t in range(1, int(timeline.GetTrackCount("video") or 0) + 1):
        for it in timeline.GetItemListInTrack("video", t) or []:
            medio = it.GetMediaPoolItem()
            if medio is None or it.GetClipEnabled() is False or it.GetFusionCompCount() != 0:       # (None: DaVinci no lo sabe)
                continue
            if os.path.basename(str(medio.GetClipProperty("File Path") or "")).lower() in TRANSPARENTES:
                vacios.append((it.GetName() or "").strip())
    if vacios:
        log("Aviso: «%s»: %d texto%s sin su composición de Fusion, así que no se ve%s: %s." % (
            timeline.GetName(), len(vacios), "" if len(vacios) == 1 else "s", "" if len(vacios) == 1 else "n", ", ".join(sorted(set(vacios)))))
    return vacios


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
    try:
        project.SetCurrentTimeline(timeline)
    except Exception:
        pass
    try:
        avisar_vacios(timeline, log)
    except Exception as ex:
        log("Aviso: no se pudieron revisar los textos de «%s» (%s)" % (timeline.GetName(), ex))
    try:                                         # (2-dic) ningún cuadro negro: los huecos, tapados
        _t, quedan = tapar_huecos(timeline, log)
        st_q = timeline.GetStartFrame()
        malos += [(int(g0 - st_q), "hueco sin imagen (%d cuadros)" % (g1 - g0), "") for g0, g1 in quedan]
    except Exception as ex:
        log("Aviso: no se pudieron revisar los huecos de «%s» (%s)" % (timeline.GetName(), ex))
    malos += _fuera_del_video(timeline)
    malos += _del_juez(timeline, log)
    malos += _del_plan(timeline, malos, log)
    vistos, etq, carpetas = 0, rutas.etiqueta_de(timeline.GetName()), set()
    ya = _vistos() if _recordar() else None
    por_ver, sin_dar = _planos(timeline, ya), []
    for cuadro, nombre, clave, it in por_ver:
        medida = None
        for _otra in range(2 if _mejora(2704) else 1):       # el que sale mal se pide otra vez: que no sea un tropiezo
            try:
                res = timeline.ExportFrame(cuadro, {"outputType": "encodedString", "encodedImageFormat": "jpg",
                                                    "maxDimension": LADO, "quality": 70}) or {}
                if not res.get("success") or not res.get("data"):
                    continue
                luz, varia, rojo = _medir(res["data"])
            except Exception:
                continue
            medida = res["data"]
            fuera, negro = rojo > 90 and luz < 120, luz < NEGRO_LUZ and varia < NEGRO_VARIA
            if not (fuera or negro):
                break
        if medida is None:
            sin_dar.append(cuadro)
            continue
        vistos += 1
        if fuera and _mejora(2704) and _roja_de_verdad(it):
            fuera = False
        _a_la_pagina(etq, cuadro, medida, luz, not (fuera or negro), log, carpetas)
        if fuera:
            malos.append((cuadro, "Media Offline", nombre))
        elif negro:
            malos.append((cuadro, "en negro", nombre))
        elif ya is not None and clave:
            ya[clave] = int(time.time())
            _VISTOS["sucio"] = True
    if ya is not None:
        _guardar_vistos()
        revisar_linea.sabidos = getattr(revisar_linea, "sabidos", 0) + getattr(_planos, "sabidos", 0)
        revisar_linea.pedidos = getattr(revisar_linea, "pedidos", 0) + len(por_ver)
    if vistos == 0 and por_ver:
        log("Antes del render: DaVinci no dio cuadros de «%s» (esta versión no exporta cuadros); se sigue." %
            timeline.GetName())
    elif sin_dar:
        log("Antes del render: «%s»: DaVinci no dio %d de %d cuadros (%s): esos planos, sin mirar." % (
            timeline.GetName(), len(sin_dar), len(por_ver), ", ".join(_minuto(c, _fps(timeline)) for c in sin_dar[:12])))
    return malos


def _fps(timeline):
    try:
        return float(timeline.GetSetting("timelineFrameRate") or 24)
    except Exception:
        return 24.0


def _minuto(cuadro, fps):
    """«1:07» del cuadro de la línea (con sus 29,97: a los 30 min, contar 30 por segundo se va 2 s)."""
    s = int(cuadro / float(fps or 24) + 1e-6)
    return "%d:%02d" % (s // 60, s % 60)


def _hoja(timeline, evento, malos, fps, log):
    """La hoja con los cuadros de lo que sigue mal (Timeline.ExportThumbnails), en REVISAR/."""
    try:
        carpeta = rutas.por_dentro(evento, CARPETA_REVISAR)     # (7-dic) por dentro: fuera solo los videos
        os.makedirs(carpeta, exist_ok=True)
        nombre = rutas.limpiar_nombre(rutas.nombre_video(timeline.GetName()))
        ruta = os.path.join(carpeta, "%s (antes del render).jpg" % nombre)
        cuadros = [{"frameOffset": c, "label": "%s %s" % (_minuto(c, fps), motivo)} for c, motivo, _n in malos[:24]]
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
    total = sin_ver = 0                          # sin_ver: los videos que no se pudieron revisar (24-dic: salían «todo bien»)
    with motor.CANDADO:
        r = motor.conectar_resolve(log)
        p = r.GetProjectManager().GetCurrentProject()
        lineas = [p.GetTimelineByIndex(i) for i in range(1, p.GetTimelineCount() + 1)]
        lineas = [t for t in lineas if t is not None and (t.GetName() or "").startswith(evento + " - ")
                  and (not etiquetas or rutas.etiqueta_de(t.GetName()) in etiquetas)]
        if not lineas:
            return 0
        log("== Revisión antes del render: %d líneas ==" % len(lineas))
        revisar_linea.sabidos = revisar_linea.pedidos = 0
        for tl in lineas:
            fps = _fps(tl)
            try:
                malos = sorted(revisar_linea(r, p, tl, log), key=lambda m: m[0])
            except Exception as ex:
                sin_ver += 1
                log("Aviso: no pude revisar «%s» antes del render (%s)" % (tl.GetName(), ex))
                continue
            if not malos:
                log("Antes del render: «%s» bien (cada plano con imagen y su archivo)." % tl.GetName())
                continue
            total += len(malos)
            for cuadro, motivo, nombre in malos:
                try:                             # (22-dic) cuenta desde el inicio de la línea, no desde su código de
                    for k in range(4):           # tiempo (como en revision_ia.marcar); ocupado, el cuadro siguiente
                        if tl.AddMarker(int(cuadro) + k, "Purple", MARCADOR, "%s · %s" % (motivo, nombre), 1):
                            break
                except Exception:
                    pass
            log("REVISAR (ANTES DEL RENDER) «%s»: %d plano%s: %s%s. Quedan marcadores morados en la línea." % (
                tl.GetName(), len(malos), "" if len(malos) == 1 else "s", ", ".join(
                    "%s %s%s" % (_minuto(c, fps), m, " (%s)" % _corto(n) if n else "") for c, m, n in malos[:AVISO_MAX]),
                " …" if len(malos) > AVISO_MAX else ""))
            _hoja(tl, evento, malos, fps, log)
        try:
            if not motor._sin_titulo(p.GetName()):
                rutas.guardar_proyecto(r.GetProjectManager())
        except Exception:
            pass
    if getattr(revisar_linea, "sabidos", 0):
        log("Revisión antes del render: %d videos que DaVinci ya había enseñado bien no se le pidieron otra vez (%d "
            "cuadros pedidos)." % (revisar_linea.sabidos, getattr(revisar_linea, "pedidos", 0)))
    log("Revisión antes del render en %.0f s: %s." % (time.time() - t0, _resumen(total, sin_ver)))
    return total

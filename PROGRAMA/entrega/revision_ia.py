# -*- coding: utf-8 -*-
"""
revision_ia.py - (1.5.7) Revisión final con la IA local: mira el VIDEO TERMINADO como lo vería la persona.

La persona (2026-11-16, «aplica todo»): «revisión final con IA: que mire cada corte del video final y avise o corrija si se
coló algo negro, borroso o la pantalla de una cámara». Tras el render, la IA local (vision_ia: Qwen3-VL en Ollama) mira un
cuadro cada pocos segundos del video final (como mucho CUADROS_MAX) y dice dónde se ve el piso, una cámara o su pantalla, algo
borroso o a oscuras. renderizar.py lo anota en el registro y pone un marcador ROJO «REVISAR (IA)» en ese punto de la línea
de DaVinci: se cambia ese plano a mano y se pulsa «Renderizar lo editado». Sin IA local no hace nada.
"""
import os
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

import rutas

# (18-nov, medido en la boda: 270 cuadros de 4 videos en 253 s, 180 del de 15 min) las tomas ya pasaron por la IA
# cuadro por cuadro al analizar y lo negro / congelado lo mira masterizar.revisar_cortes: 100 bastan (15 min: uno cada 9 s)
CUADROS_MAX = 100
SIN_REVISAR_INICIO_S, SIN_REVISAR_FINAL_S = 3.0, 6.0    # la boda: marcaba 0:01 en todos (el fundido de la plantilla)
CUADROS_SIN_GPU = 30         # si el modelo no cabe en la GPU (DaVinci abierto), una muestra mas chica
PASO_MIN_S = 3.0
COLOR = "Red"
NOMBRE_MARCA = "REVISAR (IA)"
NOTA = ("La IA local ve aquí algo que no debería ir en el video (el piso, una cámara o su pantalla, borroso o a oscuras). "
        "Cambia este plano y pulsa «Renderizar lo editado» en el programa.")
COLOR_AUDIO = "Yellow"           # (1.5.9) lo que oye earshot en el audio final (oido.revisar_audio)
MARCA_AUDIO = "REVISAR (AUDIO)"
NOTA_AUDIO = ("El oído oye aquí un clic, un hueco de silencio o saturación en el audio. Escúchalo; si molesta, pon un "
              "fundido corto en el corte y pulsa «Renderizar lo editado» en el programa.")
COLOR_IMAGEN = "Purple"          # (1.6.0) cuadros negros o congelados en el video final (masterizar.revisar_cortes)
MARCA_IMAGEN = "REVISAR (IMAGEN)"
NOTA_IMAGEN = ("Aquí el video se queda en negro o congelado (un hueco en la línea o un clip sin su archivo). Llena el "
               "hueco o vuelve a enlazar el clip y pulsa «Renderizar lo editado» en el programa.")


def _duracion(ruta):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", ruta],
                       capture_output=True, text=True, errors="replace", timeout=60, creationflags=rutas.SIN_VENTANA)
    try:
        return float(json.loads(r.stdout)["format"]["duration"])
    except Exception:
        return 0.0


FUNDIDO_S = 0.4          # (1.8.7) cerca de un corte se ven dos imagenes a la vez (el fundido): no se pregunta
CERCA_INSTANTE_S = 2.0   # un cuadro del video final cuenta como ya visto si la IA vio bien su toma a menos de esto
PLANO_CORTO_S = 8.0      # (2605) un plano así de corto está visto si el juez de las tomas lo miró (2-3 cuadros)
SIN_VER_MAX = 24         # (2605) cuadros de más que se preguntan, como mucho, por los planos que no miró nadie…
SIN_VER_JUEZ = 40        # …y planos que juzga la IA grande al terminar, si está en la tarjeta (~1 s cada uno)
CONFIRMAR_S = 1.2        # (1.8.7) cada aviso se confirma con otro cuadro de la MISMA toma a esta distancia
AL_REVES_FUERZA, AL_REVES_VENTAJA = 6.0, 3.0   # (1.8.7) caras giradas claras antes de preguntarle a la IA de vista


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _codigo(mpi, s0, fps):
    """(23-dic, mejora 2809) El código de tiempo con que empieza ese video, que DaVinci suma a su segundo de origen."""
    try:
        import vista_previa
        return vista_previa.codigo_de(mpi, s0, float(mpi.GetClipProperty("FPS") or fps) or fps)
    except Exception:
        return 0.0


class _Tramos(list):
    """Los tramos de una línea (tramos_vistos) y, en `juez`, lo que el juez de las tomas sabe de cada plano a la vista
    (mejora 2605: armado/juez_plan.linea_vista); None si no se pudo saber. conoce: vio bastante de esta línea para que
    «no lo miró nadie» quiera decir algo (sin la IA grande no ve ninguno: entonces todo sigue como antes)."""
    juez = None
    conoce = False


def _lo_del_juez(tl, clips, items, fps, desde):
    """(22-dic, mejora 2605; VISTO en el XV 19-dic: con DaVinci llenando la tarjeta, la vista ligera miró 10 cuadros de 3
    videos en 54 s y dijo «nada fuera de lugar»; tenían 14 planos malos) Cada plano de la línea, tal como quedó, cruzado
    con lo que el juez de cuadros ya vio al armar. Lo malo que ya lleva su marcador de antes del render no se repite."""
    if not _mejora(2605):
        return None
    try:
        import juez_plan
        import revision_previa
        r = juez_plan.linea_vista(None, list(items.values()), {
            "nombre": tl.GetName(), "video": clips, "ancho": float(tl.GetSetting("timelineResolutionWidth") or 1920),
            "alto": float(tl.GetSetting("timelineResolutionHeight") or 1080)})
        antes = (desde - tl.GetStartFrame()) / fps
        dichos = [f / fps - antes for f, m in (tl.GetMarkers() or {}).items()
                  if (m or {}).get("name") == revision_previa.MARCADOR]
        for x in r or ():
            if x["malo"] and any(x["t0"] - 0.2 <= t <= x["t1"] + 0.2 for t in dichos):
                x["malo"] = ""
        return r
    except Exception:
        return None


def tramos_vistos(tl, desde_frame=None):
    """[(ini_s, fin_s, pista, ya_visto, origen)] de cada clip de material de la linea, en segundos del video final.
    ya_visto: no se pregunta en todo el clip (aerea, foto o vertical con relleno: son asi a proposito).
    origen: (seg_ini, seg_fin, [(segundo, bueno)]) la parte de la toma que usa el clip (GetSourceStartTime / EndTime:
    vale tambien en camara lenta y conformado) y lo que la IA vio en ella al analizar (vision_ia.instantes, cada 3 s).
    (19-nov) La revision final no vuelve a preguntar lo que la IA ya vio bien: es la misma imagen con color y estabilizador.
    (1.8.7) Antes se decidia por clip entero (todos sus instantes buenos), y casi ningun clip pasaba: ahora cuadro por
    cuadro (_visto)."""
    import persona_delante as pdl
    try:
        with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
            import juez_plan
            items = juez_plan.Tomas(json.load(f).get("items"))        # (2605) por su ruta o, si los movieron, por su nombre
    except Exception:
        return []
    fps = float(tl.GetSetting("timelineFrameRate") or 24)
    desde = tl.GetStartFrame() if desde_frame is None else desde_frame
    try:
        horizontal = float(tl.GetSetting("timelineResolutionWidth") or 16) >= float(
            tl.GetSetting("timelineResolutionHeight") or 9)
    except Exception:
        horizontal = True
    pistas = range(1, tl.GetTrackCount("video") + 1)
    encendida = {}
    for v in pistas:
        try:
            encendida[v] = bool(tl.GetIsTrackEnabled("video", v))
        except Exception:
            encendida[v] = True
    # (1.8.7, MEDIDO) GetIsTrackEnabled da False en TODAS las pistas de una linea que no es la activa (el de 30 min con el
    # de 15 abierto): la revision no salteaba nada del de 30 y marcaba sus aereas. Solo se cree si alguna dice que si.
    if not any(encendida.values()):
        encendida = dict.fromkeys(pistas, True)
    out, clips = _Tramos(), []
    for v in pistas:
        if not encendida[v]:                       # (revision) una pista apagada no es lo que se ve
            continue
        for it in tl.GetItemListInTrack("video", v) or []:
            if not pdl._es_material(it):
                continue
            ok, origen = False, None
            try:
                m = it.GetMediaPoolItem()
                ruta_m = m.GetClipProperty("File Path") or ""
                d = items.get(ruta_m)
                if d:                                # (2605) el plano, como en vista_previa._items
                    s0, s1 = (float(it.GetSourceStartTime()), float(it.GetSourceEndTime())) if d.get(
                        "tipo") == "video" else (0.0, 1.0)
                    tc = _codigo(m, s0, fps) if d.get("tipo") == "video" else 0.0
                    s0, s1 = s0 - tc, s1 - tc
                    clips.append({"pista": v, "t0": (it.GetStart() - desde) / fps, "t1": (it.GetEnd() - desde) / fps,
                                  "ruta": ruta_m, "src": s0, "src_dur": max(0.04, s1 - s0)})
                inst = [(float(x[0]), x[2] is True) for x in ((d or {}).get("ia") or {}).get("instantes") or []
                        if len(x) > 2]
                # (1.8.7, visto en NUESTRA BODA: 13 marcas rojas por video y casi todas falsas) lo que es asi a proposito
                # no se pregunta: las aereas («no se ve ninguna cara»), las fotos (los anillos de cerca: «gente sin
                # cabeza») y los videos verticales en la linea horizontal (sus lados difuminados: «algo pegado al lente»)
                if d and (d.get("tipo") in ("dron", "foto") or (horizontal and not d.get("horizontal", True))):
                    ok = True
                elif inst:
                    try:
                        s0, s1 = float(it.GetSourceStartTime()), float(it.GetSourceEndTime())
                        tc = _codigo(m, s0, fps)
                        s0, s1 = s0 - tc, s1 - tc
                    except Exception:
                        s0 = s1 = None
                    if s0 is not None and s1 > s0:
                        origen = (s0, s1, inst)
                    else:                          # sin la parte de la toma: como antes, todo el clip bien o nada
                        fps_m = float(m.GetClipProperty("FPS") or fps) or fps
                        los = (it.GetLeftOffset() / fps_m, it.GetLeftOffset() / fps)
                        dur = (it.GetEnd() - it.GetStart()) / fps
                        rango = [x for x in inst if min(los) - 1.5 <= x[0] <= max(los) + 2 * dur + 1.5]
                        ok = bool(rango) and all(b for _, b in rango)
            except Exception:
                ok = False
            out.append(((it.GetStart() - desde) / fps, (it.GetEnd() - desde) / fps, v, ok, origen))
    out.juez = _lo_del_juez(tl, clips, items, fps, desde)
    if out.juez:
        import juez_plan
        out.conoce = juez_plan.la_conoce(out.juez)
    return out


def _visto(tramos, t):
    """¿Hace falta NO preguntar por el segundo t? Si: en el fundido de un corte (dos imagenes a la vez: la IA veia «algo
    pegado al lente»), en lo que es asi a proposito (aereas, fotos, verticales con relleno) o si la IA ya vio bien ESE
    momento de la toma al analizar (a menos de CERCA_INSTANTE_S)."""
    cerca = [x for x in tramos if x[0] - FUNDIDO_S <= t < x[1] + FUNDIDO_S]
    if not cerca:
        return False
    arriba = max(cerca, key=lambda x: x[2])
    if not (arriba[0] + FUNDIDO_S <= t < arriba[1] - FUNDIDO_S):
        return True
    for x in getattr(tramos, "juez", None) or ():    # (2605) el juez de las tomas ya vio ese plano (o nadie lo vio)
        if x["t0"] <= t < x["t1"]:
            if x["n"] and x["t1"] - x["t0"] <= PLANO_CORTO_S:
                return True
            if not x["n"] and tramos.conoce:
                return False
            break                                    # uno largo, o el juez no conoce la línea: como siempre
    if arriba[3]:
        return True
    origen = arriba[4] if len(arriba) > 4 else None
    if not origen:
        return False
    s0, s1, inst = origen
    seg = s0 + (t - arriba[0]) * (s1 - s0) / max(1e-6, arriba[1] - arriba[0])
    vistos = [b for x, b in inst if abs(x - seg) <= CERCA_INSTANTE_S]
    return bool(vistos) and all(vistos)


def _otro_cuadro(tramos, t):
    """Un segundo de la MISMA toma a CONFIRMAR_S de t (despues o, si no cabe, antes), lejos de los cortes; None si no hay
    o si no se sabe donde empieza y acaba la toma."""
    cerca = [x for x in tramos or [] if x[0] <= t < x[1]]
    if not cerca:
        return None
    ini, fin = max(cerca, key=lambda x: x[2])[:2]
    for t2 in (t + CONFIRMAR_S, t - CONFIRMAR_S):
        if ini + FUNDIDO_S <= t2 < fin - FUNDIDO_S:
            return round(t2, 1)
    return None


class _Cuadros:
    """(30-nov, MEDIDO en el de 3 min: cada cuadro se sacaba DOS veces, 0,38 s para la IA y 0,33 s para «al revés»)
    Un solo ffmpeg por cuadro (640 px, como orientacion) y de ahi la imagen de 448 para la IA."""

    def __init__(self):
        import threading
        self._d, self._lock = {}, threading.Lock()

    def rgb(self, ruta, t):
        k = (ruta, round(t, 1))
        with self._lock:
            if k in self._d:
                return self._d[k]
        import orientacion as ori
        img = ori._cuadro(ruta, t)
        with self._lock:
            self._d[k] = img
        return img

    def jpg64(self, ruta, t, lado=448):
        img = self.rgb(ruta, t)
        if img is None:
            return None
        import io
        import base64
        from PIL import Image
        im = Image.fromarray(img)
        im.thumbnail((lado, lado))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=85)
        return base64.b64encode(b.getvalue()).decode()


def _al_reves(ruta, t, cuadros=None):
    """(1.8.7) ¿El cuadro t del video TERMINADO se ve girado (de cabeza o de lado)? Las caras (YuNet) se ven derechas
    claramente mejor en otra rotacion y la IA de vista lo confirma (orientacion.py)."""
    try:
        import numpy as np
        import orientacion as ori
        img = cuadros.rgb(ruta, t) if cuadros is not None else ori._cuadro(ruta, t)
        if img is None:
            return False
        f = [ori._fuerza(np.ascontiguousarray(np.rot90(img, q))) for q in range(4)]
        q = max(range(4), key=lambda i: f[i])
        if q == 0 or f[q] < AL_REVES_FUERZA or f[q] < AL_REVES_VENTAJA * max(f[0], 0.5):
            return False
        return ori._por_ia(img) == q * 90
    except Exception:
        return False


CARPETA_REVISAR = "REVISAR"
HOJA_REVISAR_MAX = 24


def hoja_revisar(ruta, malos, cuadros, log=print):
    """(1.9.38, la persona eligio «revisión final más estricta»: «que te enseñe con miniaturas lo que encontró») Una hoja
    con el cuadro de cada aviso del video terminado, su minuto y el motivo, en EVENTO TERMINADO - <evento>/REVISAR/
    <video>.jpg: se ve en un vistazo qué cambiar, sin buscar los marcadores en DaVinci. Sin avisos, la hoja vieja se
    quita (es nuestra, del render anterior). Nunca frena la entrega."""
    try:
        import vision_ia
        # (7-dic) por dentro del programa: en EVENTO TERMINADO solo los videos
        carpeta = rutas.por_dentro(rutas.evento_de_video(ruta), CARPETA_REVISAR)
        salida = os.path.join(carpeta, os.path.splitext(os.path.basename(ruta))[0] + ".jpg")
        if not malos:
            if os.path.isfile(salida):
                os.remove(salida)
            return None
        from PIL import Image, ImageDraw, ImageFont
        ancho, alto, col = 480, 270, 4
        lista = malos[:HOJA_REVISAR_MAX]
        filas = (len(lista) + col - 1) // col
        hoja = Image.new("RGB", (col * ancho, filas * (alto + 44)), (14, 15, 16))
        try:
            letra = ImageFont.truetype("segoeui.ttf", 22)
        except Exception:
            letra = ImageFont.load_default()
        d = ImageDraw.Draw(hoja)
        for i, (t, motivo) in enumerate(lista):
            x, y = (i % col) * ancho, (i // col) * (alto + 44)
            img = cuadros.rgb(ruta, t)
            if img is not None:
                im = Image.fromarray(img)
                im.thumbnail((ancho - 8, alto - 8))
                hoja.paste(im, (x + (ancho - im.width) // 2, y + 4 + (alto - 8 - im.height) // 2))
            texto = "%d:%02d  %s" % (t // 60, t % 60, vision_ia.MOTIVOS.get(motivo, motivo))
            d.text((x + 10, y + alto + 8), texto, fill=(242, 184, 75), font=letra)
        os.makedirs(carpeta, exist_ok=True)
        hoja.save(salida, quality=86)
        log("Hoja REVISAR: %s (%d avisos con su cuadro)" % (salida, len(lista)))
        return salida
    except Exception as ex:
        log("Aviso: no se pudo hacer la hoja REVISAR de %s (%s)" % (os.path.basename(ruta), ex))
        return None


def _ligera_lista():
    try:
        import mejoras
        import vista_ligera
        return mejoras.activa(391) and vista_ligera.disponible()
    except Exception:
        return False


def _con_vista_ligera(ligera, malos, cuadros, vistos, cuantos, log):
    """(14-dic, mejora 391 de las 200) Con la IA grande fuera de la tarjeta (DaVinci la ocupa tras el render) la revisión
    del video final se quedaba en «lo visto al analizar». Ahora esos cuadros los mira la vista ligera (CLIP + caras,
    ~0,15 s por cuadro) y solo cuenta lo que ella decide segura (de cabeza, techo, piso: lo que acierta en eventos que
    no vio), confirmado en un segundo cuadro de la misma toma como hace la IA grande."""
    try:
        import mejoras
        if not mejoras.activa(391):
            return
        import vista_ligera
        import ia_tomas
        if not vista_ligera.disponible():
            return
    except Exception:
        return
    import time
    t0 = time.time()
    ia_tomas.usar()
    try:
        def malo(ruta, t):
            j = vista_ligera.juzgar(cuadros.jpg64(ruta, t, 448), log)
            return j["motivo"] if j and j.get("seguro") and j.get("motivo") else ""
        hallados = []
        for ruta, t in ligera:
            m = malo(ruta, t)
            cuantos[ruta] = cuantos.get(ruta, 0) + 1
            if m:
                t2 = _otro_cuadro((vistos or {}).get(ruta), t)
                if t2 is None or malo(ruta, t2):
                    hallados.append((ruta, t, m))
        for ruta, t, m in hallados:
            if not any(abs(t - x) < 0.5 for x, _ in malos[ruta]):
                malos[ruta].append((t, m))
        log("Revisión con la vista ligera (sin la IA grande): %d cuadros en %.0f s, %d avisos." % (
            len(ligera), time.time() - t0, len(hallados)))
    except Exception as ex:
        log("Aviso: la vista ligera no pudo revisar (%s)" % ex)
    finally:
        ia_tomas.soltar()


def _los_del_juez(rutas_, vistos, con_ia, log):
    """(mejora 2605) {ruta: [(segundo, motivo)]} los planos del video terminado que el juez de las tomas da por malos.
    con_ia: la IA grande está en la tarjeta: los que nadie había mirado los juzga ahora, en la toma original y como se ven
    en la línea (2 cuadros por plano, SIN_VER_JUEZ planos como mucho), y quedan en su memoria."""
    out, juzgados = {}, 0
    try:
        import juez_plan
        for ruta in rutas_:
            planos = getattr((vistos or {}).get(ruta), "juez", None)
            if not planos:
                continue
            sin = [x for x in planos if not x["n"]]
            if sin and con_ia:
                fresco = juez_plan._Fresco(log)
                try:
                    if sin[0].get("linea"):
                        fresco.se_ve(sin[0]["linea"] == "v", [x["item"] for x in planos])
                    sin = sin[:max(0, SIN_VER_JUEZ - juzgados)]
                    juzgados += len(sin)
                    van = [(x.get("visto") or x["item"], x["a"], x["l"]) for x in sin]     # (2608) tal como se armó
                    fresco.adelantar(van)
                    with juez_plan.vara(sin[0].get("largo") if sin else False):      # (2800) con la vara de ese video
                        for x, z in zip(sin, van):
                            x["malo"] = fresco.juez(*z)
                            x["n"] = int(fresco.visto(*z))
                finally:
                    fresco.cerrar()
            malos = juez_plan.seguidos([x for x in planos if x["malo"]])
            if malos:
                out[ruta] = [(x["s"], x["malo"]) for x in malos]
            faltan = sum(1 for x in planos if not x["n"])
            if faltan < len(planos):
                log("Revisión con el juez de las tomas de %s: %d planos a la vista, %d malo%s sin decir%s." % (
                    os.path.basename(ruta), len(planos), len(malos), "" if len(malos) == 1 else "s",
                    "; %d que nadie ha mirado" % faltan if faltan else ""))
    except Exception as ex:
        log("Aviso: no se cruzó el video terminado con el juez de las tomas (%s)" % ex)
    return out


def revisar(ruta, log=print):
    """[segundos] del video final donde la IA local ve algo que no deberia ir; None si no hay IA local."""
    return revisar_varios([ruta], log).get(ruta)


def revisar_varios(rutas_, log=print, vistos=None):
    """{ruta: [segundos]} de varios videos finales con UNA sola cola de preguntas a la IA (None si no hay IA local).
    vistos: {ruta: tramos_vistos(...)}; esos cuadros no se preguntan otra vez.
    (18-nov, medido en la boda: 4 videos uno tras otro = 34 + 160 + 15 + 50 s) Por separado, al final de cada video
    quedaban hilos ociosos y el de 1 min no llenaba las PARALELO preguntas a la vez del servidor propio."""
    try:
        import vision_ia
    except Exception:
        return {}
    # (8-dic noche, VISTO: «Revision con IA: 0 cuadros de 3 videos») con todo ya visto al analizar no hay preguntas:
    # la IA no se enciende para nada (antes se abría su servidor de nuevo, recién cerrado para el render); con Gemma
    # en el equipo se enciende más abajo, y solo si queda algún cuadro por preguntar
    hay_gemma = vision_ia.gemma_instalada()
    modelo = vision_ia.MODELO_GEMMA if hay_gemma else vision_ia.modelo(log)
    # (14-dic, mejora 391; VISTO en la prueba del 1 min: «Sin IA grande (solo 4,1 GB libres)» y la revisión no se hacía)
    # sin ninguna IA grande, la vista ligera mira la muestra chica
    sin_grande = not modelo
    if sin_grande and not _ligera_lista() and not any(getattr(t, "juez", None) for t in (vistos or {}).values()):
        return {}
    import time
    t0 = time.time()
    duraciones = {r: _duracion(r) for r in rutas_}

    def repartir(maximo):
        pedidos, cuantos, saltados, todos, de_mas = [], {}, 0, [], 0
        for ruta in rutas_:
            dur = duraciones[ruta]
            paso = max(PASO_MIN_S, dur / float(maximo))
            t = max(SIN_REVISAR_INICIO_S, paso / 2.0)      # la entrada (fundido desde negro) y la tarjeta final no
            n = 0
            tramos = (vistos or {}).get(ruta) or []
            while dur > 1 and t < dur - SIN_REVISAR_FINAL_S:
                todos.append((ruta, round(t, 1)))
                if tramos and _visto(tramos, t):
                    saltados += 1
                else:
                    pedidos.append((ruta, round(t, 1)))
                    n += 1
                t += paso
            # (2605) y un cuadro de cada plano que nadie miró, por corto que sea (hasta SIN_VER_MAX)
            for x in tramos.juez if getattr(tramos, "conoce", False) else ():
                if de_mas < SIN_VER_MAX and not x["n"] and x["t1"] - x["t0"] > 2 * FUNDIDO_S and not any(
                        r == ruta and x["t0"] <= t2 < x["t1"] for r, t2 in pedidos):
                    pedidos.append((ruta, round((x["t0"] + x["t1"]) / 2.0, 1)))
                    n, de_mas = n + 1, de_mas + 1
            cuantos[ruta] = n
        return pedidos, cuantos, saltados, todos

    # (1.9.34, «sigue puliendo los tiempos»; MEDIDO en el XV 21-nov: «0 cuadros de 1 videos en 348 s») si todo ya se vio
    # al analizar no hay nada que preguntarle a la IA: ni se carga en la tarjeta (en_gpu la cargaba y, con DaVinci
    # llenando la GPU, la volvia a cargar: 5 min para nada). Solo si hay preguntas se mira si cabe en la GPU.
    # (1.9.38) «maximo» vivia solo dentro de repartir y el resumen del final lo usaba: NameError al terminar y se
    # perdian TODAS las marcas de la revision (desde 1.9.34). Ahora la muestra usada queda aqui.
    maximo = CUADROS_MAX
    pedidos, cuantos, saltados, todos = repartir(maximo)
    ligera = []                                  # (mejora 391) lo que mira la vista ligera si la IA grande no puede
    if sin_grande:
        maximo = CUADROS_SIN_GPU
        pedidos, cuantos, saltados, todos = repartir(maximo)
        ligera, pedidos, cuantos = list(pedidos), [], dict.fromkeys(rutas_, 0)
    elif pedidos and hay_gemma:
        modelo = vision_ia.modelo(log)
        if not modelo:                           # no cabe ahora en la tarjeta: queda lo visto al analizar
            log("Revisión con IA: la IA local no está disponible ahora (%s): queda lo visto al analizar." %
                vision_ia.quien_ocupa())
            ligera = list(pedidos)
            modelo, pedidos, cuantos = vision_ia.MODELO_GEMMA, [], dict.fromkeys(rutas_, 0)
    if pedidos and not vision_ia.en_gpu():
        # (3-dic, la persona: «analiza cuál IA no sirve y descártala, consume recursos y no hace nada»; MEDIDO en su
        # registro: fuera de la GPU, 13-23 s POR CUADRO en el procesador, todos los núcleos llenos —Windows trabado—
        # para revisar 2-4 cuadros que ya se habían visto al analizar) sin la GPU no se pregunta: lo visto al analizar
        # y la revisión técnica (negros, congelados, audio) siguen
        log("Revisión con IA: el modelo no cabe en la tarjeta (%s): queda lo visto al analizar." % vision_ia.quien_ocupa())
        maximo = CUADROS_SIN_GPU
        pedidos, cuantos, saltados, todos = repartir(maximo)
        ligera = list(pedidos)
        pedidos, cuantos = [], dict.fromkeys(rutas_, 0)        # (la búsqueda de tomas al revés, barata, sigue)

    cuadros = _Cuadros()

    def uno(par):                       # (16-nov) la misma regla que al analizar: techo, de cabeza, gente sin cara...
        ruta, t = par
        img = cuadros.jpg64(ruta, t, 448)
        if not img:
            return ruta, t, ""
        try:
            return ruta, t, vision_ia._ver_cuadro(modelo, img)[1]
        except Exception:
            return ruta, t, ""
    malos = {r: [] for r in rutas_}
    del_juez = _los_del_juez(rutas_, vistos, modelo and pedidos, log)
    for r in rutas_:                             # (2605) lo que el juez acaba de mirar no se pregunta otra vez
        if getattr((vistos or {}).get(r), "juez", None):
            pedidos = [(r2, t) for r2, t in pedidos if r2 != r or not _visto(vistos[r], t)]
    with ThreadPoolExecutor(vision_ia.a_la_vez()) as ex:
        for ruta, t, motivo in ex.map(uno, pedidos):
            if motivo:
                malos[ruta].append((t, motivo))
    # (1.8.7, MEDIDO en NUESTRA BODA) segunda mirada: cada aviso se confirma con otro cuadro de la misma toma (una cabeza
    # delante del lente sigue ahi 1 s despues; «gente sin cabeza» en el baile, de noche y de lejos, no se repetia)
    otra = {(r, t): _otro_cuadro((vistos or {}).get(r), t) for r in rutas_ for t, _ in malos[r]}
    pedir = [(r, t2) for (r, _t), t2 in otra.items() if t2 is not None]
    if pedir:
        segunda = set()
        with ThreadPoolExecutor(vision_ia.a_la_vez()) as ex:
            for ruta, t2, motivo in ex.map(uno, pedir):
                if motivo:
                    segunda.add((ruta, t2))
        antes = sum(len(v) for v in malos.values())
        for r in rutas_:
            malos[r] = [(t, x) for t, x in malos[r] if otra.get((r, t)) is None or (r, otra[(r, t)]) in segunda]
        quitados = antes - sum(len(v) for v in malos.values())
        if quitados:
            log("Revision con IA: %d avisos no se repitieron en la segunda mirada (quitados)." % quitados)
    # (23-dic, COMPROBADO con un cuadro de techo) lo de la vista ligera va DESPUÉS: ya trae su segundo cuadro, y arriba
    # se le preguntaba a la IA grande, que en ese caso está apagada: no contestaba y se quitaban TODOS sus avisos
    if ligera:
        _con_vista_ligera(ligera, malos, cuadros, vistos, cuantos, log)
    # (1.8.7, la persona: «verifica que no haya tomas al revés, que la IA reconozca eso») en TODOS los cuadros (tambien
    # los ya vistos al analizar: lo girado lo hace DaVinci, no la toma), caras en las 4 rotaciones y, si parece girado,
    # la IA de vista lo confirma
    # (30-nov) esta pasada es ffmpeg + caras (procesador): mas a la vez que las preguntas a la IA (en liviano, igual)
    a_la_vez = vision_ia.PARALELO
    try:
        import rendimiento
        if not rendimiento.liviano():
            a_la_vez = max(a_la_vez, min(8, (os.cpu_count() or 4) // 2))
    except Exception:
        pass
    t_giro = time.time()
    with ThreadPoolExecutor(a_la_vez) as ex:
        for ruta, t, girado in ex.map(lambda par: par + (_al_reves(par[0], par[1], cuadros),), todos):
            if girado and not any(abs(t - x) < 0.5 for x, _ in malos[ruta]):
                malos[ruta].append((t, "al_reves"))
    log("Revision con IA: tomas al revés buscadas en %d cuadros en %.0f s (%d a la vez)." % (
        len(todos), time.time() - t_giro, a_la_vez))
    for r in rutas_:
        malos[r] += [(t, m) for t, m in del_juez.get(r, ()) if not any(abs(t - x) < 0.5 for x, _ in malos[r])]
        malos[r].sort()
        hoja_revisar(r, malos[r], cuadros, log)
    out = {}
    for ruta in rutas_:
        m = malos[ruta]
        if m:
            log("REVISAR (IA) %s: %s" % (os.path.basename(ruta), ", ".join(
                "%d:%02d %s" % (t // 60, t % 60, vision_ia.MOTIVOS.get(x, x)) for t, x in m[:12])
                + (" …" if len(m) > 12 else "")))
        else:
            log("Revision con IA de %s: nada fuera de lugar (%d cuadros)." % (os.path.basename(ruta), cuantos[ruta]))
        out[ruta] = [t for t, _ in m]
    s = time.time() - t0
    n_vistos = len(pedidos) + len(ligera)
    log("Revision con IA: %d cuadros de %d videos en %.0f s (%.2f s por cuadro, %d a la vez%s%s)." % (
        n_vistos, len(rutas_), s, s / max(1, n_vistos), vision_ia.PARALELO,
        "" if maximo == CUADROS_MAX else ", modelo fuera de la GPU: muestra chica",
        ", %d ya vistos al analizar" % saltados if saltados else ""))
    return out


def marcar(timeline, segundos, desde_frame=0, color=COLOR, nombre=NOMBRE_MARCA, nota=NOTA):
    """Marcadores rojos «REVISAR (IA)» en la linea, en esos segundos del video (desde_frame: donde empezo el render).
    (1.5.9) Con color/nombre/nota, los amarillos del audio."""
    fps = float(timeline.GetSetting("timelineFrameRate") or 24)
    try:                                 # (19-nov) los de un render anterior se quitan: si no, se duplicaban
        for f, m in (timeline.GetMarkers() or {}).items():
            if m.get("name") == nombre:
                timeline.DeleteMarkerAtFrame(f)
    except Exception:
        pass
    n = 0
    for s in segundos or []:
        try:
            n += bool(timeline.AddMarker(int(desde_frame + s * fps), color, nombre, nota, 1, ""))
        except Exception:
            pass
    return n

# -*- coding: utf-8 -*-
"""
ruido.py - Reduccion de ruido de cada toma, con la fuerza que pide SU ruido. El mismo proceso para cualquier video.

Cada video se mide (analisis/ruido_tomas.py) y recibe uno de 5 niveles en el nodo 1 de su clip ("REDUCCION DE RUIDO"):
    N1 limpia · N2 poco ruido · N3 ruido medio · N4 ruido alto · N5 ruido muy alto
Cada nivel es un DCTL (XV_RUIDO_N1.dctl ... N5) con el mismo filtro bilateral que respeta los bordes, mas abierto y mas
fuerte cuanto mas ruido: limpia siempre el ruido de color y, en la luz, con toda la fuerza solo en las sombras (donde
vive el ruido); en los tonos medios nunca pasa de LUMA_MEDIOS para no borrar textura. Ninguna toma se queda sin filtro.

Por que niveles: con un solo filtro para todo, las tomas limpias perdian detalle y las ruidosas quedaban a medias.
Medido con ruido puesto a proposito (PSNR contra la toma limpia): una toma limpia con N1 queda 1.2 dB mejor que con el
filtro unico de antes; con ruido de 5.6/255, N5 da +3 dB y con 8.9/255, +3.9 dB.

El control «Quitar ruido» (0 a 100, 60 de fabrica) sube o baja un nivel o dos a todas las tomas; 0 lo apaga.
XV_REDUCCION_RUIDO.dctl se sigue escribiendo (equivale a N2) para las lineas armadas con versiones anteriores.
"""
import os

import rutas
DIR_LUT_MCP = rutas.DIR_LUT_MCP
ARCHIVO = "XV_REDUCCION_RUIDO.dctl"
RUTA_RESOLVE = "MCP/" + ARCHIVO
DEFECTO = 60
#          borde   luma   croma  paso  grueso
# paso 2 = recoge de mas lejos (manchas grandes); grueso = cuanto usa esa limpieza amplia para la LUZ de las sombras
NIVELES = {1: (0.016, 0.18, 0.85, 1, 0.0), 2: (0.026, 0.40, 1.00, 1, 0.0), 3: (0.040, 0.58, 1.00, 2, 0.5),
           4: (0.058, 0.76, 1.00, 2, 0.7), 5: (0.085, 0.90, 1.00, 2, 0.85)}
NOMBRES = {0: "apagada", 1: "limpia", 2: "poco ruido", 3: "ruido medio", 4: "ruido alto", 5: "ruido muy alto",
           "davinci": "con el ruido de DaVinci"}
# El ruido propio de DaVinci Studio (temporal y espacial) limpia mucho mas que un DCTL, pero no se puede configurar por
# API. La persona lo deja UNA vez a su gusto en un clip (pagina Color) y aqui se guarda ese grado (.drx): al armar se
# aplica a todas las tomas, el mismo para cualquier video, y el DCTL del nodo 1 queda transparente (N0).
DIR_DAVINCI = os.path.join(rutas.DATOS, "ruido_davinci")
RUTA_DRX = os.path.join(DIR_DAVINCI, "ruido.drx")
RUTA_DRX_INFO = os.path.join(DIR_DAVINCI, "ruido.json")
# (2-dic, la persona: «puse otro nodo, el nodo 2 es de nitidez [UltraSharpen (IA) 0,209], analízalo y aplícalo a todos los
# videos») el NODO 2 de la persona, aparte del ruido: cada toma de video lleva el nodo 1 de siempre (el ruido, con
# «Quitar ruido») y en el 2 este, tal cual (drx_nodos copia su nodo 2). capturar_nodo2() lo guarda del clip de DaVinci.
RUTA_NODO2 = os.path.join(DIR_DAVINCI, "nodo2.drx")
RUTA_NODO2_INFO = os.path.join(DIR_DAVINCI, "nodo2.json")
ETIQUETA_DAVINCI = "RUIDO DE DAVINCI"
# medida de ruido_tomas x1000 -> de N1 a N5. Con ruido puesto a proposito: 0.8/255 da 5 a 6; 1.5/255, 9 a 11;
# 3.1/255, 16 a 20; 5.6/255, 28 a 36. Una toma limpia da de 2.5 a 3.6.
UMBRALES = (5.0, 9.0, 16.0, 28.0)
LUMA_MEDIOS = 0.32                          # tope de la limpieza de luz fuera de las sombras (19-nov: 0,40 -> 0,32, mas textura de piel y pelo; con la nitidez, mismo grano)
# (19-nov, la persona: «un poco de nitidez») realce de bordes por nivel: (fuerza, umbral del ruido que queda). Mas en las
# tomas limpias, casi nada en las ruidosas (ahi realzaria el grano). TOPE: lo maximo que mueve un pixel (sin halos).
# (26-nov, la persona: «mejora la nitidez... resultados más bonitos») un 30 % más de realce en las tomas limpias y con
# poco ruido, algo más en las medias, y el tope un poco más alto; en las muy ruidosas casi igual (realzaría el grano).
# Antes: {1: 0.55, 2: 0.45, 3: 0.32, 4: 0.20, 5: 0.10}, tope 0,035.
# (26-nov, noche, la persona: «quita la nitidez, ya que Ultra Sharpen es mejor; si no, el monte o cosas así se ven muy
# falso») el realce de bordes del DCTL queda en CERO en todos los niveles: la nitidez la pone el UltraSharpen de DaVinci
# (nitidez_davinci). Lo de la tarde (0,72 / 0,58 / 0,38 / 0,22 / 0,10, tope 0,045) hacía el follaje artificial.
# (26-nov, más tarde, la persona tras ver la muestra: «quita el UltraSharpen y solo deja la nitidez en 15») la nitidez
# vuelve a ser la del programa, suave: 0,15 en todos los niveles (0,10 en el de más ruido, como antes, para no marcar
# el grano); el UltraSharpen queda APAGADO (TRAILER_ULTRA=1 lo enciende para probar).
NITIDEZ = {1: (0.22, 0.004), 2: (0.20, 0.005), 3: (0.18, 0.007), 4: (0.15, 0.010), 5: (0.10, 0.014)}   # (1.9.28: 0,15 -> 0,22/0,20/0,18 en las limpias, «más nitidez»; las ruidosas igual)
TOPE_NITIDEZ = 0.035
# UltraSharpen de DaVinci Studio (ResolveFX). DaVinci 21 deja AÑADIR un efecto a un clip por la API
# (TimelineItem.AddEffect("ofx", id), ids en Resolve.GetEffectsList) pero NO cambiar sus valores: entra con los de
# fábrica. El id va en el idioma de DaVinci («Resolve FX/ResolveFX – Nitidez/UltraSharpen»): se busca por el nombre.
ULTRA_SHARPEN = os.environ.get("TRAILER_ULTRA", "0") == "1"      # apagado de fábrica: la persona no lo quiere
ULTRA_NOMBRES = ("ultrasharpen", "ultra sharpen")
_ULTRA = {"id": None, "buscado": False}


def buscar_ultra(resolve=None):
    """El id del UltraSharpen en este DaVinci (None si no lo trae: versión gratuita o anterior a la 21)."""
    if _ULTRA["buscado"]:
        return _ULTRA["id"]
    try:
        if resolve is None:
            import DaVinciResolveScript as dvr
            resolve = dvr.scriptapp("Resolve")
        for e in resolve.GetEffectsList("video") or []:
            if e.get("category") == "ofx" and str(e.get("name") or "").strip().lower() in ULTRA_NOMBRES:
                _ULTRA["id"] = e.get("id")
                break
        _ULTRA["buscado"] = True
    except Exception:
        pass                                     # sin conexión todavía: se busca otra vez en el próximo clip
    return _ULTRA["id"]


def nitidez_davinci(item):
    """Pone el UltraSharpen de DaVinci en el clip de video (una sola vez). True si quedó puesto."""
    if not ULTRA_SHARPEN:
        return False
    try:
        if not es_video(item):
            return False
        ide = buscar_ultra()
        if not ide:
            return False
        for e in item.GetEffects("ofx") or []:
            if str((e.GetInfo() or {}).get("name") or "").strip().lower() in ULTRA_NOMBRES:
                return True
        return item.AddEffect("ofx", ide) is not None
    except Exception:
        return False
NIVEL_SIN_MEDIDA = 2                        # si un video no se pudo medir
# (1.9.3) el ajuste de DaVinci guardado, desde «ruido medio» (N3); (1.9.28, la persona: «solo en tomas ruidosas»)
# desde «ruido alto» (N4): en la boda del 14-nov N3 era el 29 % de las tomas y el temporal casi duplica el render;
# N4-N5 son el 3 % (GoPro/celular de noche). Las de N1-N3 llevan el DCTL del programa (liviano).
# (1.9.28, mas tarde, la persona: «que tenga reducción de ruido a cada toma, no importa si es de día o de noche») EN
# TODAS: el ajuste de DaVinci desde N1. El render tarda mas (el temporal casi lo duplica).
DRX_DESDE = 1
# (2-dic, «sigue mejorando la rapidez… está tardando demasiado»; MEDIDO: el render es ~90 % del armado —el de 30 min,
# 2417 s; el de 3 min, 305 s, 1,7 s por s de video— con UltraNR + temporal Y el nodo «2 NITIDEZ» (UltraSharpen IA) en
# CADA toma) la persona eligió «solo donde hace falta»: el ajuste de DaVinci desde N2 (las N1, ~27 % de las tomas medidas,
# ya limpias, llevan el DCTL liviano del programa: siguen con reducción de ruido) y su nodo 2 de nitidez solo en los
# planos un poco blandos (build_trailers.plano_blando); en los demás queda APAGADO (DaVinci no lo calcula al renderizar)
# con la etiqueta «2 NITIDEZ (no hace falta)» (se prende a mano en DaVinci; «Nitidez» de Ajustes no lo toca).
# TRAILER_RUIDO_TODAS=1 vuelve a ponerlo todo en todas.
# (3-dic, MEDIDO en DaVinci con el 3 min del XV 21-nov: 20 s en 37-42 s con la Reducción de ruido de DaVinci y 6 s sin
# ella; la intro 59,5 -> 13 s: es el 80-85 % del render; a 100 % en una toma de noche, sin ella apenas más grano en la
# ropa oscura) la persona eligió «Only very noisy (N4+)»: el ajuste de DaVinci solo desde N4 (XV 3 %, boda 14-nov 14 %
# de las tomas); N1-N3 llevan el DCTL liviano del programa (siguen con reducción de ruido).
SOLO_DONDE_HACE_FALTA = os.environ.get("TRAILER_RUIDO_TODAS") != "1"
if SOLO_DONDE_HACE_FALTA:
    DRX_DESDE = 4
ETIQUETA_SIN_NITIDEZ = "2 NITIDEZ (no hace falta)"
# (1.9.6, «como la foto del evento, con esa claridad y nitidez») las variantes «nítidas» (plantilla del tráiler)
NITIDO_X, NITIDO_TOPE_X, CLARIDAD_NITIDO = 1.0, 1.0, 0.45   # (26-nov) la nitidez ya no se multiplica en las plantillas
#                                                             (era 1,8 y 1,6): 0,15 en todo, como pidió la persona
NITIDO_POR_NIVEL = {1: 1.0, 2: 0.85, 3: 0.6, 4: 0.35, 5: 0.2}     # cuanto de lo «nítido» en cada nivel de ruido
# (1.9.6, «mejora quitar el ruido») en las tomas con ruido alto / muy alto (GoPro de noche) los medios tonos se limpian
# mas (LUMA_MEDIOS 0,32 dejaba el grano en la ropa oscura y las paredes); en las limpias, igual que antes
MEDIOS_POR_NIVEL = {4: 0.45, 5: 0.55}


def archivo(n, nitido=False):
    return "XV_RUIDO_N%d%s.dctl" % (int(n), "_NITIDO" if nitido and int(n) > 0 else "")


def ruta_resolve(n, nitido=False):
    return "MCP/" + archivo(n, nitido) if int(n) > 0 else RUTA_RESOLVE


# (1.9.28, 1-dic) el ajuste DE FABRICA que viaja con el programa (si la persona no guardo el suyo, va este): SOLO un
# nodo con la reduccion de ruido de DaVinci que eligio la persona en la toma mas ruidosa de la boda 14-nov (VIDEO 069).
# (1-dic, tarde, la persona: «aunque tarde más no importa… debe quedar hermosamente bien; para todos los videos y
# plantillas, este es el primer nodo») con ULTRANR: temporal 4 cuadros, Mejor calidad, rango Amplia, Lum/Crom 12,4,
# Mov 50, Combinar 2,2; espacial UltraNR (IA) con su perfil de ruido analizado (Lum 12,1 / Crom 9,6), Combinar 2,0.
# Medido en la 069: ruido 2,44 -> 0,86 con el mismo detalle y menos grano en las texturas; el render tarda ~2,6x.
# (Los de antes, sin UltraNR y el del clip 089, quedan en datos/ruido_davinci/anteriores.)
# «Quitar ruido» ENCENDIDO = este nodo en TODAS las tomas de video (horizontal, vertical 9:16, plantillas, de dia y de
# noche); APAGADO = ninguna toma lleva reduccion de ruido (ni la de DaVinci ni la del DCTL).
RUTA_DRX_FABRICA = os.path.join(rutas.RECURSOS, "ruido", "ruido_fabrica.drx")


HERRAMIENTAS_NITIDEZ = ("desenfoque", "blur", "nitidez", "sharpen", "ultrasharpen", "enfoque")


def drx_trae_nitidez(drx):
    """(1.9.28) True si el ajuste de DaVinci guardado trae su propia nitidez (lo dice su .json: las herramientas del
    nodo al capturarlo)."""
    import json
    try:
        with open(os.path.splitext(drx)[0] + ".json", encoding="utf-8") as f:
            info = json.load(f)
    except Exception:
        return False
    if "nitidez" in info:
        return bool(info["nitidez"])
    return any(any(k in str(t).lower() for k in HERRAMIENTAS_NITIDEZ) for t in info.get("herramientas") or [])


def drx_activo(intensidad=DEFECTO):
    """Ruta del ajuste de ruido de DaVinci guardado (el de la persona o, si no hay, el de fabrica con UltraNR), o None
    si no hay ninguno o si «Quitar ruido» esta en 0."""
    if int(intensidad) <= 0:
        return None
    for r in (RUTA_DRX, RUTA_DRX_FABRICA):
        if os.path.isfile(r):
            return r
    return None


def estado_davinci():
    """Lo guardado: {"hay", "fecha", "clip", "linea", "herramientas", "de_ruido"}."""
    import json
    info = {"hay": os.path.isfile(RUTA_DRX)}
    if info["hay"]:
        try:
            with open(RUTA_DRX_INFO, encoding="utf-8") as f:
                info.update(json.load(f))
        except Exception:
            pass
        info["hay"] = True
    return info


def quitar_davinci():
    for r in (RUTA_DRX, RUTA_DRX_INFO):
        try:
            os.remove(r)
        except OSError:
            pass


def es_de_ruido(herramienta):
    """¿Ese renglon de «herramientas del nodo» es la reduccion de ruido? Viene en el idioma de DaVinci
    («Reducción de ruido», «Noise Reduction»...). El DCTL del programa («LUT: XV_RUIDO_N3») no cuenta."""
    t = str(herramienta).lower()
    if t.startswith("lut"):
        return False
    return any(p in t for p in ("ruido", "noise", "denois", "rausch", "bruit", "rumore", "ruído"))


def capturar_de_resolve(resolve, log=print):
    """Guarda el grado del clip que DaVinci tiene bajo el cursor (donde la persona dejo el ruido a su gusto).
    Devuelve lo mismo que estado_davinci(). Lanza RuntimeError con un mensaje claro si no se puede."""
    import glob
    import json
    import shutil
    import time
    p = resolve.GetProjectManager().GetCurrentProject()
    tl = p.GetCurrentTimeline() if p else None
    if tl is None:
        raise RuntimeError("Abre en DaVinci la línea de tiempo donde dejaste el ruido a tu gusto.")
    item = tl.GetCurrentVideoItem()
    if item is None or not es_video(item):
        raise RuntimeError("Pon el cursor de DaVinci sobre el clip de video donde ajustaste el ruido.")
    g = item.GetNodeGraph()
    herramientas = []
    for n in range(1, int(g.GetNumNodes() or 0) + 1):
        herramientas += [str(t) for t in (g.GetToolsInNode(n) or [])]
    alb = p.GetGallery().GetCurrentStillAlbum()
    still = tl.GrabStill()
    if not still or alb is None:
        raise RuntimeError("DaVinci no dejó capturar ese clip: abre la página Color sobre él y vuelve a intentar.")
    tmp = os.path.join(DIR_DAVINCI, "captura")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    try:
        ok = alb.ExportStills([still], tmp, "ruido", "drx")
    finally:
        try:
            alb.DeleteStills([still])                # la captura no se queda en la galeria de la persona
        except Exception:
            pass
    drx = sorted(glob.glob(os.path.join(tmp, "*.drx")), key=os.path.getmtime)
    if not ok or not drx:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError("DaVinci no pudo guardar el ajuste de ese clip.")
    os.replace(drx[-1], RUTA_DRX)
    shutil.rmtree(tmp, ignore_errors=True)
    info = {"fecha": time.strftime("%Y-%m-%d %H:%M"), "clip": item.GetName(), "linea": tl.GetName(),
            "herramientas": herramientas, "de_ruido": [t for t in herramientas if es_de_ruido(t)]}
    with open(RUTA_DRX_INFO, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    log("Ajuste de ruido de DaVinci guardado del clip %s (%s)." % (info["clip"], ", ".join(info["de_ruido"]) or
                                                                  "sin reducción de ruido a la vista"))
    return estado_davinci()


def _exportar_grado(resolve, nombre):
    """El grado del clip bajo el cursor de DaVinci, exportado a un .drx en DIR_DAVINCI/captura. (ruta, item, linea)."""
    import glob
    import shutil
    p = resolve.GetProjectManager().GetCurrentProject()
    tl = p.GetCurrentTimeline() if p else None
    if tl is None:
        raise RuntimeError("Abre en DaVinci la línea de tiempo del clip.")
    item = tl.GetCurrentVideoItem()
    if item is None or not es_video(item):
        raise RuntimeError("Pon el cursor de DaVinci sobre el clip de video.")
    alb = p.GetGallery().GetCurrentStillAlbum()
    still = tl.GrabStill()
    if not still or alb is None:
        raise RuntimeError("DaVinci no dejó capturar ese clip: abre la página Color sobre él y vuelve a intentar.")
    tmp = os.path.join(DIR_DAVINCI, "captura")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    try:
        ok = alb.ExportStills([still], tmp, nombre, "drx")
    finally:
        try:
            alb.DeleteStills([still])                # la captura no se queda en la galeria de la persona
        except Exception:
            pass
    drx = sorted(glob.glob(os.path.join(tmp, "*.drx")), key=os.path.getmtime)
    if not ok or not drx:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError("DaVinci no pudo guardar el ajuste de ese clip.")
    return drx[-1], item, tl


def capturar_nodo2(resolve, log=print):
    """(2-dic) Guarda el NODO 2 del clip bajo el cursor (la nitidez de la persona: UltraSharpen) para ponerlo en todas
    las tomas de video. Devuelve el info guardado. RuntimeError con un mensaje claro si no se puede."""
    import json
    import shutil
    import time
    g = None
    p = resolve.GetProjectManager().GetCurrentProject()
    tl = p.GetCurrentTimeline() if p else None
    item = tl.GetCurrentVideoItem() if tl else None
    if item is not None:
        g = item.GetNodeGraph()
    if g is None or int(g.GetNumNodes() or 0) < 2:
        raise RuntimeError("Pon el cursor de DaVinci sobre el clip que tiene tu nodo 2.")
    etiqueta = str(g.GetNodeLabel(2) or "").strip() or "2 NITIDEZ"
    herramientas = [str(t) for t in (g.GetToolsInNode(2) or [])]
    ruta, item, tl = _exportar_grado(resolve, "nodo2")
    os.makedirs(DIR_DAVINCI, exist_ok=True)
    os.replace(ruta, RUTA_NODO2)
    shutil.rmtree(os.path.join(DIR_DAVINCI, "captura"), ignore_errors=True)
    info = {"fecha": time.strftime("%Y-%m-%d %H:%M"), "clip": item.GetName(), "linea": tl.GetName(),
            "etiqueta": etiqueta, "herramientas": herramientas}
    with open(RUTA_NODO2_INFO, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    log("Nodo 2 guardado del clip %s: «%s» (%s); va en todas las tomas de video." % (
        info["clip"], etiqueta, ", ".join(herramientas) or "vacío"))
    return info


_NODO2_CACHE = {"t": 0.0, "v": True}


def nodo2_encendido():
    """(2-dic, la persona: «al activar eso [Ajustes > Nitidez] activa el nodo 2») El interruptor «Nitidez» (estado
    «nitidez», encendido de fábrica) decide si va el nodo 2 de la persona. Leído del estado como mucho cada 10 s."""
    import time
    if os.environ.get("TRAILER_NODO2") in ("0", "1"):
        return os.environ["TRAILER_NODO2"] == "1"
    if time.time() - _NODO2_CACHE["t"] > 10:
        try:
            import motor
            _NODO2_CACHE["v"] = motor.leer_estado().get("nitidez", True) is not False
        except Exception:
            _NODO2_CACHE["v"] = True
        _NODO2_CACHE["t"] = time.time()
    return _NODO2_CACHE["v"]


def nodo2_persona(aunque_apagado=False):
    """El .drx con el nodo 2 de la persona (capturar_nodo2), o None (sin guardar, o con «Nitidez» apagado salvo
    aunque_apagado). TRAILER_NODO2=0 lo apaga."""
    if os.environ.get("TRAILER_NODO2") == "0" or not (aunque_apagado or nodo2_encendido()):
        return None
    try:
        import drx_nodos
        return RUTA_NODO2 if os.path.isfile(RUTA_NODO2) and drx_nodos.cuantos(RUTA_NODO2) >= 2 else None
    except Exception:
        return None


def _etiqueta_nodo2(drx_color):
    """La etiqueta del nodo 2: la de la persona si es su nodo 2 guardado; si no, «2 COLOR»."""
    if drx_color and os.path.normcase(drx_color) == os.path.normcase(RUTA_NODO2):
        try:
            import json
            with open(RUTA_NODO2_INFO, encoding="utf-8") as f:
                return str(json.load(f).get("etiqueta") or "2 NITIDEZ")
        except Exception:
            return "2 NITIDEZ"
    return ETIQUETA_NODO2


def aplicar_nodo2_linea(timeline, log=print):
    """(2-dic, «aplícalo a todos los videos») En una línea ya armada: cada toma de video con su nodo 2 vacío recibe el
    nodo 2 de la persona. La API no agrega nodos: se pone el grado entero (drx_nodos), con el nodo 1 de siempre (el
    ruido de DaVinci guardado si lo tenía, o vacío) y su LUT y etiqueta como estaban. Devuelve cuántas tomas cambió."""
    n2 = nodo2_persona()
    if not n2 or timeline is None:
        return 0
    import drx_nodos
    hechos, sin = 0, 0
    por_ruido = {}
    for t in range(1, timeline.GetTrackCount("video") + 1):
        for it in timeline.GetItemListInTrack("video", t) or []:
            if not es_video(it):
                continue
            g = it.GetNodeGraph()
            if g is None or int(g.GetNumNodes() or 0) < 1:
                continue
            if int(g.GetNumNodes() or 0) >= 2 and list(g.GetToolsInNode(2) or []):
                continue                             # su nodo 2 ya trae algo (su nitidez o un color): no se toca
            herr1 = [str(x) for x in (g.GetToolsInNode(1) or [])]
            con_ruido = any(es_de_ruido(x) for x in herr1)
            if con_ruido not in por_ruido:
                por_ruido[con_ruido] = drx_nodos.para(drx_activo() if con_ruido else None, n2)
            d2 = por_ruido[con_ruido]
            try:
                lut1 = g.GetLUT(1) or ""
            except Exception:
                lut1 = ""
            etiqueta1 = g.GetNodeLabel(1) or ""
            try:
                ok = bool(d2) and it.GetNodeGraph().ApplyGradeFromDRX(d2, 0)
            except Exception:
                ok = False
            if not ok:
                sin += 1
                continue
            g = it.GetNodeGraph()
            if lut1:
                g.SetLUT(1, lut1)                    # el LUT que tenía el nodo 1 (el filtro del programa), igual
            if etiqueta1:
                g.SetNodeLabel(1, etiqueta1)
            g.SetNodeLabel(2, _etiqueta_nodo2(n2))
            g.SetNodeEnabled(2, True)
            hechos += 1
    log("Nodo 2 de la persona puesto en %d tomas de video%s." % (hechos, " (%d no se dejaron)" % sin if sin else ""))
    return hechos


def encender_nodo2_linea(timeline, si, log=print):
    """(2-dic, «al activar Nitidez activa el nodo 2») En la línea abierta: encendido, el nodo 2 de la persona en cada
    toma de video (las que no lo tienen lo reciben: aplicar_nodo2_linea) y prendido; apagado, ese nodo 2 apagado (no se
    borra: al volver a encender se prende). Devuelve cuántas tomas cambió."""
    if timeline is None or not os.path.isfile(RUTA_NODO2):
        return 0
    _NODO2_CACHE.update(t=__import__("time").time(), v=bool(si))
    etiqueta = _etiqueta_nodo2(RUTA_NODO2)
    hechos = aplicar_nodo2_linea(timeline, lambda m: None) if si else 0
    for t in range(1, timeline.GetTrackCount("video") + 1):
        for it in timeline.GetItemListInTrack("video", t) or []:
            if not es_video(it):
                continue
            g = it.GetNodeGraph()
            try:
                if g is None or int(g.GetNumNodes() or 0) < 2 or (g.GetNodeLabel(2) or "") != etiqueta:
                    continue
                if bool(g.GetNodeEnabled(2)) != bool(si):
                    g.SetNodeEnabled(2, bool(si))
                    hechos += 1
            except Exception:
                pass
    log("Nitidez (nodo 2) %s en %d tomas de la línea abierta." % ("encendida" if si else "apagada", hechos))
    return hechos


def encender_nodo3_linea(timeline, si, log=print):
    """(2-dic) Ajustes «Igualar luz y color» = el nodo 3 «3 COLOR»: en la línea abierta se prende o se apaga en cada toma
    de video que lo tiene (no se borra). Devuelve cuántas tomas cambió."""
    if timeline is None:
        return 0
    hechos = 0
    for t in range(1, timeline.GetTrackCount("video") + 1):
        for it in timeline.GetItemListInTrack("video", t) or []:
            if not es_video(it):
                continue
            g = it.GetNodeGraph()
            try:
                if g is None or int(g.GetNumNodes() or 0) < 3:
                    continue
                if bool(g.GetNodeEnabled(3)) != bool(si):
                    g.SetNodeEnabled(3, bool(si))
                    hechos += 1
            except Exception:
                pass
    log("Igualar luz y color (nodo 3) %s en %d tomas de la línea abierta." % ("encendido" if si else "apagado", hechos))
    return hechos


def encender_nodo1_linea(timeline, si, log=print):
    """(2-dic, la persona: «y este [Quitar ruido] al nodo 1») En la línea abierta: el nodo 1 de cada toma de video con la
    reducción de ruido de DaVinci se prende o se apaga (no se borra). Devuelve cuántas tomas cambió."""
    if timeline is None:
        return 0
    hechos = 0
    for t in range(1, timeline.GetTrackCount("video") + 1):
        for it in timeline.GetItemListInTrack("video", t) or []:
            if not es_video(it):
                continue
            g = it.GetNodeGraph()
            try:
                if g is None or int(g.GetNumNodes() or 0) < 1:
                    continue
                if not any(es_de_ruido(str(x)) for x in (g.GetToolsInNode(1) or [])):
                    continue
                if bool(g.GetNodeEnabled(1)) != bool(si):
                    g.SetNodeEnabled(1, bool(si))
                    hechos += 1
            except Exception:
                pass
    log("Quitar ruido (nodo 1) %s en %d tomas de la línea abierta." % ("encendido" if si else "apagado", hechos))
    return hechos


def nivel(intensidad):
    i = int(intensidad)
    return "Apagada" if i <= 0 else "Suave" if i <= 40 else "Normal" if i <= 70 else "Fuerte"


def ajuste(intensidad):
    """Cuantos niveles sube o baja el control «Quitar ruido»."""
    i = int(intensidad)
    return -2 if i <= 15 else -1 if i <= 40 else 0 if i <= 70 else 1 if i <= 90 else 2


def nivel_base(medida):
    """Nivel (1 a 5) que pide el ruido medido de un video."""
    if not medida:
        return NIVEL_SIN_MEDIDA
    s = 1000.0 * max(float(medida.get("luz") or 0), float(medida.get("sombra") or 0))
    return 1 + sum(s >= u for u in UMBRALES)


def nivel_para(medida, intensidad):
    """Nivel final de un video: 0 = apagada (control en 0); si no, de 1 a 5."""
    if int(intensidad) <= 0:
        return 0
    return max(1, min(5, nivel_base(medida) + ajuste(intensidad)))


TRANSPARENTE = """// XV - REDUCCION DE RUIDO apagada (intensidad 0): deja pasar la imagen tal cual.
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    return make_float3(p_R, p_G, p_B);
}
"""

PLANTILLA = """// XV - REDUCCION DE RUIDO nivel @N@ de 5 (@NOMBRE@). Nodo 1 de cada clip.
// Generado por el programa Trailer automatico. Filtro bilateral 5x5 que respeta los bordes:
// limpia el ruido de color (croma) y el de luz (luma), este mas en las sombras que en las altas luces.

__CONSTANT__ float SIGMA_BORDE = @BORDE@f;
__CONSTANT__ float FUERZA_LUMA = @LUMA@f;
__CONSTANT__ float FUERZA_CROMA = @CROMA@f;
__CONSTANT__ int PASO_CROMA = @PASO@;
__CONSTANT__ float GRUESO_LUMA = @GRUESO@f;
__CONSTANT__ float LUMA_MEDIOS = @MEDIOS@f;
__CONSTANT__ float NITIDEZ = @NITIDEZ@f;
__CONSTANT__ float UMBRAL_NITIDEZ = @UMBRAL@f;
__CONSTANT__ float TOPE_NITIDEZ = @TOPE@f;
__CONSTANT__ float CLARIDAD = @CLARIDAD@f;

__DEVICE__ float luma(float r, float g, float b)
{
    return 0.2126f * r + 0.7152f * g + 0.0722f * b;
}

__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, __TEXTURE__ p_TexR, __TEXTURE__ p_TexG, __TEXTURE__ p_TexB)
{
    float r0 = _tex2D(p_TexR, p_X, p_Y);
    float g0 = _tex2D(p_TexG, p_X, p_Y);
    float b0 = _tex2D(p_TexB, p_X, p_Y);
    float y0 = luma(r0, g0, b0);
    float inv_borde = 1.0f / (2.0f * SIGMA_BORDE * SIGMA_BORDE);
    float inv_croma = 1.0f / (8.0f * SIGMA_BORDE * SIGMA_BORDE);
    float sy = 0.0f, wy = 0.0f, scb = 0.0f, scr = 0.0f, wc = 0.0f, sg = 0.0f, wg = 0.0f, sd = 0.0f, wd = 0.0f;
    float sn = 0.0f, wn = 0.0f;
    // la nitidez se mide a la escala que se VE: una toma 4K va a una linea HD (la mitad), asi que de 2 en 2 pixeles
    int esc = p_Width > 2600 ? 2 : 1;
    for (int dy = -2; dy <= 2; dy++)
    {
        for (int dx = -2; dx <= 2; dx++)
        {
            float d2 = (float)(dx * dx + dy * dy);
            int x = p_X + dx;
            int y = p_Y + dy;
            x = x < 0 ? 0 : (x >= p_Width ? p_Width - 1 : x);
            y = y < 0 ? 0 : (y >= p_Height ? p_Height - 1 : y);
            float yy = luma(_tex2D(p_TexR, x, y), _tex2D(p_TexG, x, y), _tex2D(p_TexB, x, y));
            float dl = yy - y0;
            float wd0 = _expf(-d2 / 4.5f);
            float w = wd0 * _expf(-dl * dl * inv_borde);
            sy += w * yy;
            wy += w;
            int xn = p_X + dx * esc;             // nitidez: la zona a la escala que se ve, limpia (bilateral) y desenfocada
            int yn = p_Y + dy * esc;
            xn = xn < 0 ? 0 : (xn >= p_Width ? p_Width - 1 : xn);
            yn = yn < 0 ? 0 : (yn >= p_Height ? p_Height - 1 : yn);
            float yq = luma(_tex2D(p_TexR, xn, yn), _tex2D(p_TexG, xn, yn), _tex2D(p_TexB, xn, yn));
            float dq = yq - y0;
            float wq = wd0 * _expf(-dq * dq * inv_borde);
            sn += wq * yq;
            wn += wq;
            sd += wd0 * yq;
            wd += wd0;
            int xc = p_X + dx * PASO_CROMA;
            int yc = p_Y + dy * PASO_CROMA;
            xc = xc < 0 ? 0 : (xc >= p_Width ? p_Width - 1 : xc);
            yc = yc < 0 ? 0 : (yc >= p_Height ? p_Height - 1 : yc);
            float r = _tex2D(p_TexR, xc, yc);
            float g = _tex2D(p_TexG, xc, yc);
            float b = _tex2D(p_TexB, xc, yc);
            float yv = luma(r, g, b);
            float dc = yv - y0;
            float w2 = _expf(-d2 / 8.0f) * _expf(-dc * dc * inv_croma);
            scb += w2 * (b - yv);
            scr += w2 * (r - yv);
            wc += w2;
            float w3 = _expf(-d2 / 8.0f) * _expf(-dc * dc * inv_borde);
            sg += w3 * yv;
            wg += w3;
        }
    }
    // La fuerza entera del nivel solo en las sombras (1 en lo oscuro, 0 desde 0.35): ahi vive el ruido. En los tonos
    // medios nunca pasa de LUMA_MEDIOS, para no borrar textura (hojas, tela, pelo) aunque el nivel sea alto, y en las
    // altas luces baja otro 30 por ciento.
    float sombra = _saturatef((0.35f - y0) / 0.25f);
    float medios = _fminf(FUERZA_LUMA, LUMA_MEDIOS);
    float fl = (medios + (FUERZA_LUMA - medios) * sombra) * (1.0f - 0.30f * _saturatef((y0 - 0.60f) / 0.40f));
    // en las sombras, la luz tambien se limpia con las muestras lejanas: quita el ruido de manchas de las tomas de noche
    float yb = sy / wy;
    yb = yb + GRUESO_LUMA * sombra * (sg / wg - yb);
    float yf = y0 + fl * (yb - y0);
    // (19-nov, la persona: «un poco de nitidez para mejorar la calidad») NITIDEZ de bordes, no de grano: el detalle es
    // la imagen ya limpia (el bilateral respeta los bordes) menos la desenfocada; lo que no pasa de UMBRAL_NITIDEZ es
    // ruido que quedo y no se toca; nunca mueve mas de TOPE_NITIDEZ (sin halos) y en las sombras va a la mitad.
    float det = sn / wn - sd / wd;
    float mag = _fabs(det);
    det = det * _saturatef((mag - UMBRAL_NITIDEZ) / UMBRAL_NITIDEZ);
    float realce = NITIDEZ * (1.0f - 0.5f * sombra) * det;
    yf = yf + _clampf(realce, -TOPE_NITIDEZ, TOPE_NITIDEZ);
    // (1.9.6, la persona: «como la foto del evento, con esa claridad y nitidez») CLARIDAD: contraste local de los
    // tonos medios (la luz contra la de su alrededor, a 12 pixeles de la escala que se ve), como en Lightroom; nada en
    // sombras ni altas luces (no ensucia ni quema) y con tope. 0 en los niveles de siempre.
    if (CLARIDAD > 0.0f)
    {
        int rr = 12 * esc;
        float sl = 0.0f;
        for (int k = 0; k < 8; k++)
        {
            float ang = 0.785398f * (float)k;
            int xa = p_X + (int)(rr * _cosf(ang));
            int ya = p_Y + (int)(rr * _sinf(ang));
            xa = xa < 0 ? 0 : (xa >= p_Width ? p_Width - 1 : xa);
            ya = ya < 0 ? 0 : (ya >= p_Height ? p_Height - 1 : ya);
            sl += luma(_tex2D(p_TexR, xa, ya), _tex2D(p_TexG, xa, ya), _tex2D(p_TexB, xa, ya));
        }
        float medio = _saturatef(1.0f - _fabs(yf - 0.45f) / 0.35f);
        yf = yf + _clampf(CLARIDAD * medio * (yf - sl / 8.0f), -0.06f, 0.06f);
    }
    float cb = (b0 - y0) + FUERZA_CROMA * (scb / wc - (b0 - y0));
    float cr = (r0 - y0) + FUERZA_CROMA * (scr / wc - (r0 - y0));
    float r1 = cr + yf;
    float b1 = cb + yf;
    float g1 = (yf - 0.2126f * r1 - 0.0722f * b1) / 0.7152f;
    return make_float3(r1, g1, b1);
}
"""


def fuente(n, nitido=False):
    """Texto del DCTL del nivel n (0 = transparente). nitido: (1.9.6) mas nitidez y CLARIDAD (contraste local)."""
    n = int(n)
    if n <= 0:
        return TRANSPARENTE
    n = max(1, min(5, n))
    borde, luma, croma, paso, grueso = NIVELES[n]
    nitidez, umbral = NITIDEZ[n]
    tope, claridad = TOPE_NITIDEZ, 0.0
    if not nitidez_activa():               # (1.9.39) sin nitidez: el filtro del programa solo quita ruido
        nitidez, nitido = 0.0, False
    if nitido:
        # (1.9.6, la persona: «mejora quitar el ruido») lo «nítido» entero solo en las tomas limpias: en las ruidosas
        # realzaba el grano que el filtro acababa de quitar
        k = NITIDO_POR_NIVEL.get(n, 1.0)
        nitidez = nitidez * (1.0 + (NITIDO_X - 1.0) * k)
        tope = TOPE_NITIDEZ * (1.0 + (NITIDO_TOPE_X - 1.0) * k)
        claridad = CLARIDAD_NITIDO * k
    cambios = {"@N@": str(n), "@NOMBRE@": NOMBRES[n] + (", nítido" if nitido else ""), "@BORDE@": "%.4f" % borde,
               "@LUMA@": "%.3f" % luma, "@CROMA@": "%.3f" % croma, "@PASO@": str(int(paso)), "@GRUESO@": "%.3f" % grueso,
               "@MEDIOS@": "%.3f" % MEDIOS_POR_NIVEL.get(n, LUMA_MEDIOS), "@NITIDEZ@": "%.3f" % nitidez,
               "@UMBRAL@": "%.4f" % umbral,
               "@TOPE@": "%.3f" % tope, "@CLARIDAD@": "%.3f" % claridad}
    texto = PLANTILLA
    for clave, valor in cambios.items():
        texto = texto.replace(clave, valor)
    return texto


# ------------------------------------------------------------------------------------------------ NITIDEZ (2.º paso)
# (1-dic, la persona: «crea en ajustes el botón de nitidez… en base a la reducción de ruido que ya se hizo, empieza
# desde esa base para crear nitidez… que se enfoque bien») Ajustes > «Nitidez» (estado «nitidez», encendido de
# fabrica; TRAILER_NITIDEZ=0/1 manda para probar). Va en el LUT del nodo 1, DESPUES de UltraNR (DaVinci aplica el LUT
# tras su reduccion de ruido en el mismo nodo). Solo la luz; el detalle fino que no pasa de UMBRAL (grano) no sube;
# lo ya muy contrastado sube poco (RODILLA: follaje); nunca pasa del min/max de sus 3x3 vecinos mas HALO (sin halos);
# la mitad en la piel y menos en las sombras.
# MEDIDO sobre UltraNR (boda 14-nov, 069/018/074, mismos cuadros; ruido Immerkaer x1000, detalle p99 del gradiente,
# halo = sobreimpulso x1000 junto a los bordes): elegida la «media» = detalle +7/+12/+12 %, zonas lisas 0,62/0,42/0,53
# (el original 1,81/0,71/0,85), halo 0,11/0,84/1,16. UltraSharpen de fabrica: detalle +30 % pero halo 4,2-5,2 y grano
# de vuelta; «Más nítido» de DaVinci: halo 5,8 y lisas 1,23; «Nitidez de bordes» +0 % con halo 1,8; «Atenuación y
# nitidez» suaviza (-3 %); «Destaque de textura» de fabrica no cambia nada. La «fuerte» (CANT 1,40): +11/+18/+17 % con
# halo 0,24/1,56/2,16 y el grano de las lisas como el original.
NITIDEZ_ARCHIVO = "XV_NITIDEZ.dctl"
NITIDEZ_ARCHIVO_CLARIDAD = "XV_NITIDEZ_CLARIDAD.dctl"     # plantillas «nítidas»: la misma + la claridad de 1.9.6
NITIDEZ_VALORES = {"CANT": 0.95, "SIGMA": 1.0, "UMBRAL": 0.004, "HALO": 0.12, "PIEL": 0.55, "RODILLA": 0.06}
# (1-dic, la persona: «que se enfoque bien, que no haya tomas borrosas» -> «sí») los planos UN POCO BLANDOS (enfoque del
# tramo entre FOCO_ABS_MIN y FOCO_ABS_BIEN del tipico de la mejor camara: build_trailers.plano_blando; los de menos ya
# quedan fuera) llevan la «fuerte»: medida sobre UltraNR +11/+18/+17 % de detalle, halo 0,24-2,2 (el doble que la media,
# aun la mitad que UltraSharpen); en una toma nitida subia el grano de las lisas al del original, por eso solo en las
# blandas, donde hay menos detalle fino que exagerar.
NITIDEZ_ARCHIVO_FUERTE = "XV_NITIDEZ_FUERTE.dctl"
NITIDEZ_VALORES_FUERTE = dict(NITIDEZ_VALORES, CANT=1.40, RODILLA=0.07)
_NIT_CACHE = {"t": 0.0, "v": True}


def nitidez_activa():
    """¿Va la nitidez? (Ajustes > «Nitidez»; leido del estado como mucho cada 10 s). (1.9.39, 1-dic, la persona: «quita
    la nitidez, solo el ruido en el nodo 1») APAGADA siempre, como el color (TRAILER_NITIDEZ=1 la vuelve a poner): el
    nodo 1 lleva solo la reduccion de ruido y su LUT queda transparente."""
    import time
    if os.environ.get("TRAILER_NITIDEZ") != "1":
        return False
    if os.environ.get("TRAILER_NITIDEZ") in ("0", "1"):
        return os.environ["TRAILER_NITIDEZ"] == "1"
    if time.time() - _NIT_CACHE["t"] > 10:
        try:
            import motor
            _NIT_CACHE["v"] = motor.leer_estado().get("nitidez", True) is not False
        except Exception:
            _NIT_CACHE["v"] = True
        _NIT_CACHE["t"] = time.time()
    return _NIT_CACHE["v"]


def ruta_nitidez(claridad=False, blanda=False):
    if blanda and not claridad:
        return "MCP/" + NITIDEZ_ARCHIVO_FUERTE
    return "MCP/" + (NITIDEZ_ARCHIVO_CLARIDAD if claridad else NITIDEZ_ARCHIVO)


NITIDEZ_PLANTILLA = r"""// XV - NITIDEZ (segundo paso, despues de quitar el ruido): solo luz, sin halos, sin realzar el grano
__CONSTANT__ float CANT = @CANT@f;      // fuerza del realce
__CONSTANT__ float SIGMA = @SIGMA@f;    // radio (px de la linea)
__CONSTANT__ float UMBRAL = @UMBRAL@f;  // por debajo: grano, no se realza
__CONSTANT__ float HALO = @HALO@f;      // cuanto puede pasar del min/max de sus vecinos (fraccion del rango)
__CONSTANT__ float PIEL = @PIEL@f;      // fuerza en la piel
__CONSTANT__ float RODILLA = @RODILLA@f;// el detalle grande (follaje, bordes duros) sube poco
__CONSTANT__ float CLARIDAD = @CLARIDAD@f;

__DEVICE__ float lum(float r, float g, float b) { return 0.2126f * r + 0.7152f * g + 0.0722f * b; }

__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, __TEXTURE__ p_TexR, __TEXTURE__ p_TexG, __TEXTURE__ p_TexB)
{
    float r0 = _tex2D(p_TexR, p_X, p_Y);
    float g0 = _tex2D(p_TexG, p_X, p_Y);
    float b0 = _tex2D(p_TexB, p_X, p_Y);
    float y0 = lum(r0, g0, b0);
    float s = 0.0f, w = 0.0f, mn = y0, mx = y0;
    float inv = 1.0f / (2.0f * SIGMA * SIGMA);
    for (int dy = -2; dy <= 2; dy++)
    {
        for (int dx = -2; dx <= 2; dx++)
        {
            int x = p_X + dx; int y = p_Y + dy;
            x = x < 0 ? 0 : (x >= p_Width ? p_Width - 1 : x);
            y = y < 0 ? 0 : (y >= p_Height ? p_Height - 1 : y);
            float yy = lum(_tex2D(p_TexR, x, y), _tex2D(p_TexG, x, y), _tex2D(p_TexB, x, y));
            float wk = _expf(-(float)(dx * dx + dy * dy) * inv);
            s += wk * yy; w += wk;
            if (dx >= -1 && dx <= 1 && dy >= -1 && dy <= 1) { mn = _fminf(mn, yy); mx = _fmaxf(mx, yy); }
        }
    }
    float d = y0 - s / w;
    float a = _fabs(d);
    float dc = d * _saturatef((a - UMBRAL) / UMBRAL);
    dc = dc / (1.0f + _fabs(dc) / RODILLA);
    float mxc = _fmaxf(r0, _fmaxf(g0, b0)), mnc = _fminf(r0, _fminf(g0, b0));
    float sat = (mxc - mnc) / _fmaxf(mxc, 1e-4f);
    float piel = (r0 > g0 && g0 > b0) ? _saturatef(1.0f - _fabs(sat - 0.33f) / 0.22f) * _saturatef((y0 - 0.12f) / 0.10f) : 0.0f;
    float sombra = _saturatef((0.18f - y0) / 0.12f);
    float k = CANT * (1.0f - (1.0f - PIEL) * piel) * (1.0f - 0.6f * sombra);
    float yf = y0 + k * dc;
    float m = HALO * (mx - mn) + 0.002f;
    yf = _clampf(yf, mn - m, mx + m);
    if (CLARIDAD > 0.0f)
    {
        int rr = p_Width > 2600 ? 24 : 12;
        float sl = 0.0f;
        for (int q = 0; q < 8; q++)
        {
            float ang = 0.785398f * (float)q;
            int xa = p_X + (int)(rr * _cosf(ang));
            int ya = p_Y + (int)(rr * _sinf(ang));
            xa = xa < 0 ? 0 : (xa >= p_Width ? p_Width - 1 : xa);
            ya = ya < 0 ? 0 : (ya >= p_Height ? p_Height - 1 : ya);
            sl += lum(_tex2D(p_TexR, xa, ya), _tex2D(p_TexG, xa, ya), _tex2D(p_TexB, xa, ya));
        }
        float medio = _saturatef(1.0f - _fabs(yf - 0.45f) / 0.35f);
        yf = yf + _clampf(CLARIDAD * medio * (yf - sl / 8.0f), -0.06f, 0.06f);
    }
    float dl = yf - y0;
    return make_float3(r0 + dl, g0 + dl, b0 + dl);
}
"""


def fuente_nitidez(claridad=0.0, valores=None):
    t = NITIDEZ_PLANTILLA.replace("@CLARIDAD@", "%.3f" % claridad)
    for k, v in (valores or NITIDEZ_VALORES).items():
        t = t.replace("@%s@" % k, "%.4f" % v)
    return t


def escribir(intensidad, copia_en=None):
    """Escribe los DCTL de los 5 niveles (y el de siempre) en la carpeta de LUTs de Resolve, y una copia opcional.
    Devuelve la ruta del de siempre."""
    textos = {archivo(n): fuente(n) for n in NIVELES}
    textos.update({archivo(n, True): fuente(n, True) for n in NIVELES})      # (1.9.6) las «nítidas»
    textos[archivo(0)] = TRANSPARENTE                            # cuando el ruido lo quita DaVinci (ajuste guardado)
    textos[NITIDEZ_ARCHIVO] = fuente_nitidez()                   # (1-dic) el 2.º paso, tras UltraNR
    textos[NITIDEZ_ARCHIVO_FUERTE] = fuente_nitidez(0.0, NITIDEZ_VALORES_FUERTE)   # los planos un poco blandos
    textos[NITIDEZ_ARCHIVO_CLARIDAD] = fuente_nitidez(CLARIDAD_NITIDO * NITIDO_POR_NIVEL[1])
    textos[ARCHIVO] = fuente(nivel_para(None, intensidad))       # lineas de versiones anteriores: nivel 2 +- el control
    for d in [DIR_LUT_MCP] + ([copia_en] if copia_en else []):
        os.makedirs(d, exist_ok=True)
        for nombre, texto in textos.items():
            with open(os.path.join(d, nombre), "w", encoding="utf-8") as f:
                f.write(texto)
    return os.path.join(DIR_LUT_MCP, ARCHIVO)


def es_video(item):
    mpi = item.GetMediaPoolItem()
    if mpi is None:
        return False
    ruta = (mpi.GetClipProperty("File Path") or "").lower()
    return not ruta.endswith((".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".heic", ".webp"))


ETIQUETA_NODO1, ETIQUETA_NODO2 = "1 RUIDO Y NITIDEZ", "2 COLOR"


def _grado_persona():
    """(1.9.39, la persona: «¿puedo configurar el nodo y así se queda para cualquier video, y igual el nodo 2?») El
    grado guardado en Ajustes («Guardar el del clip actual») si trae DOS nodos o mas: es la configuracion completa de
    la persona (nodo 1 ruido y nitidez, nodo 2 su color) y va TAL CUAL a cada toma de video."""
    try:
        import drx_nodos
        return RUTA_DRX if os.path.isfile(RUTA_DRX) and drx_nodos.cuantos(RUTA_DRX) >= 2 else None
    except Exception:
        return None


def _dos_nodos(item, drx_ruido=None, drx_color=None):
    """(1.9.39, la persona: «quiero que en color sea 2 nodos: uno del ruido y la nitidez y el otro de color») Pone al clip
    el grado de dos nodos (drx_nodos.py): el ruido de `drx_ruido` (o ninguno) en el 1 y el nodo 2 vacio o el de la
    persona. Devuelve el grafo nuevo, o None si no se pudo (sigue con un nodo, como antes)."""
    try:
        import drx_nodos
        d2 = drx_nodos.para(drx_ruido, drx_color)
        if not d2 or not item.GetNodeGraph().ApplyGradeFromDRX(d2, 0):
            return None
        g = item.GetNodeGraph()
        if g is None or int(g.GetNumNodes() or 0) < 2:
            return None
        g.SetNodeLabel(2, _etiqueta_nodo2(drx_color))
        g.SetNodeEnabled(2, True)
        return g
    except Exception:
        return None


def nodo_color(item):
    """En que nodo va el color del clip: el 3 si tiene tres (2-dic: «3 COLOR» de la persona, después de su nitidez), el
    2 si tiene dos («2 COLOR»), si no el 1 (como antes)."""
    try:
        n = int(item.GetNodeGraph().GetNumNodes() or 0)
        return 3 if n >= 3 else 2 if n >= 2 else 1
    except Exception:
        return 1


# (2-dic, la persona: «nodo 3 COLOR» para «Igualar luz y color»; viendo los renders: suave (+5→+10 % de color) casi no
# se notaba —«sigue sin aplicarse»— y quedó la FUERTE en su línea) la receta del nodo 3: el DCTL de dctl/ (verdes, piel
# cuidada, contraste y hombro en las luces) y la fuerza de la corrección por toma (build_trailers la lee).
# TRAILER_NODO3=suave|fuerte la cambia; el estado «color_nodo3» también.
RECETAS_NODO3 = {
    "suave": {"dctl": "XV_COLOR_NODO3.dctl", "VIVEZA": 1.10, "SAT_TOPE_VIVO": 1.14, "FUERZA_EXPOSICION": 0.55,
              "PENDIENTE_LIMITES": (0.92, 1.10)},
    "fuerte": {"dctl": "XV_COLOR_NODO3_FUERTE.dctl", "VIVEZA": 1.25, "SAT_TOPE_VIVO": 1.30, "FUERZA_EXPOSICION": 0.85,
               "PENDIENTE_LIMITES": (0.88, 1.20)},
}


def receta_nodo3():
    nombre = os.environ.get("TRAILER_NODO3", "")
    if nombre not in RECETAS_NODO3:
        try:
            import motor
            nombre = str(motor.leer_estado().get("color_nodo3") or "fuerte")
        except Exception:
            nombre = "fuerte"
    return RECETAS_NODO3.get(nombre, RECETAS_NODO3["fuerte"])


def tiene_nodo3():
    """¿Los nodos guardados de la persona traen el nodo 3 (el color)?"""
    try:
        import drx_nodos
        return os.path.isfile(RUTA_NODO2) and drx_nodos.cuantos(RUTA_NODO2) >= 3
    except Exception:
        return False


def asegurar_dctl_nodo3(project=None):
    """Copia los DCTL del nodo 3 a la carpeta de LUT de DaVinci si faltan o cambiaron y refresca su lista. Devuelve la
    ruta para SetLUT («MCP/…»)."""
    import shutil
    receta = receta_nodo3()
    for f in ("XV_COLOR_NODO3.dctl", "XV_COLOR_NODO3_FUERTE.dctl"):
        o, d = os.path.join(rutas.DCTL, f), os.path.join(rutas.DIR_LUT_MCP, f)
        try:
            if os.path.isfile(o) and (not os.path.isfile(d) or os.path.getsize(d) != os.path.getsize(o)):
                os.makedirs(rutas.DIR_LUT_MCP, exist_ok=True)
                shutil.copy2(o, d)
                if project is not None:
                    project.RefreshLUTList()
        except Exception:
            pass
    return "MCP/" + receta["dctl"]


def aplicar(item, intensidad, medida=None, drx=None, nitido=False, blanda=False):
    """Pone la reduccion de ruido de un clip. Devuelve como quedo: "persona" (su grado de dos nodos tal cual),
    "davinci", el nivel (0 a 5) o None si no se pudo. (1.9.39) El clip queda en DOS nodos: «1 RUIDO Y NITIDEZ» (el
    ajuste de DaVinci guardado o el filtro del programa, y la nitidez en su LUT) y «2 COLOR» (vacio: el color, si lo
    hay, lo pone el armado ahi). Si los dos nodos no se pueden poner, como antes: todo en el nodo 1."""
    g = item.GetNodeGraph()
    if g is None:
        return None
    nit = nitidez_activa()
    persona = _grado_persona()
    n2 = nodo2_persona()                         # (2-dic) su nodo 2 (la nitidez UltraSharpen), en todas las tomas
    if int(intensidad) <= 0:
        # (1-dic, la persona: «si desactivo ese botón ya no quita el ruido en ninguna toma») APAGADO: el nodo 1 sin
        # reduccion, sin el ajuste de DaVinci; solo la nitidez si su boton esta encendido (y su nodo 2, si lo guardo)
        g2 = _dos_nodos(item, None, n2 or persona)
        g = g2 or g
        # (1.9.39) sin nitidez y con los dos nodos nuevos: el nodo 1 sin ningun LUT (ni el transparente)
        ok = g.SetLUT(1, ruta_nitidez(nitido, blanda)) if nit else (True if g2 else g.SetLUT(1, "MCP/" + archivo(0)))
        g.SetNodeLabel(1, "1 SIN QUITAR RUIDO" + ((" + NITIDEZ FUERTE" if blanda and not nitido else " + NITIDEZ")
                                                   if nit else ""))
        g.SetNodeEnabled(1, True)
        return 0 if ok else None
    if persona:
        # su configuracion completa, tal cual: ni la nitidez del programa ni su color se tocan
        try:
            if g.ApplyGradeFromDRX(persona, 0):
                return "persona"
        except Exception:
            pass
    if nit:
        nitidez_davinci(item)                    # (1.9.11) el UltraSharpen de DaVinci: apagado de fabrica (TRAILER_ULTRA)
    # (1.9.3) el ruido de DaVinci solo en las tomas con ruido medio o mas; (1-dic) DRX_DESDE = 1: en TODAS las tomas de
    # video, con el ajuste guardado (UltraNR de fabrica)
    # (14-dic, MEDIDO en DaVinci con la Plantilla 5 de la boda 14-nov: 299 s con su reducción y 35 s sin ella = 88 % del
    # render; con «Quitar ruido» en 100 el +2 del control la ponía en el 90 % de las tomas, y ruidosas de verdad eran el
    # 15 %. La persona eligió «solo en las ruidosas») la de DaVinci, por el ruido MEDIDO de la toma (nivel_base); el
    # control sube la fuerza del filtro del programa en las demás, y bajándolo también se la quita a las medidas
    if drx and min(nivel_base(medida), nivel_para(medida, intensidad)) >= DRX_DESDE:
        g2 = _dos_nodos(item, drx, n2)
        aplicado = g2 is not None
        if not aplicado:
            try:
                aplicado = g.ApplyGradeFromDRX(drx, 0)
            except Exception:
                aplicado = False
        if aplicado:
            g = g2 or item.GetNodeGraph() or g
            # (1-dic) SEGUNDO PASO, la nitidez, en el LUT del MISMO nodo: DaVinci lo aplica DESPUES de su reduccion de
            # ruido (medido: un damero de 1 px puesto por DCTL sale intacto con UltraNR + temporal), o sea sobre la
            # imagen ya limpia. Con el boton «Nitidez» apagado, o si el ajuste guardado YA trae nitidez de DaVinci,
            # transparente: nunca dos nitideces juntas
            if nit and not drx_trae_nitidez(drx):
                g.SetLUT(1, ruta_nitidez(nitido, blanda))
            elif g2 is None:                     # un nodo (como antes): el LUT que tuviera, transparente
                g.SetLUT(1, "MCP/" + archivo(0))
            # (1.9.39, «quita la nitidez, solo el ruido en el nodo 1») sin nitidez: el nodo 1 sin LUT, «1 RUIDO»
            g.SetNodeLabel(1, (ETIQUETA_NODO1 + (" FUERTE" if blanda and not nitido else "")) if nit else "1 RUIDO")
            g.SetNodeEnabled(1, True)
            _nitidez_donde_hace_falta(g, g2 is not None and n2, blanda)
            return "davinci"
    n = nivel_para(medida, intensidad)
    g2 = _dos_nodos(item, None, n2)
    g = g2 or g
    ok = g.SetLUT(1, ruta_resolve(n, nitido))
    g.SetNodeLabel(1, (ETIQUETA_NODO1 if nit else "1 RUIDO") + (" N%d" % n if n else ""))
    g.SetNodeEnabled(1, True)
    _nitidez_donde_hace_falta(g, g2 is not None and n2, blanda)
    return n if ok else None


def _nitidez_donde_hace_falta(g, n2, blanda):
    """(2-dic) Su nodo 2 de nitidez (UltraSharpen IA, lo más lento del render junto al temporal) solo en los planos un
    poco blandos: en los demás queda apagado (DaVinci se lo salta) con otra etiqueta, para que «Nitidez» de Ajustes no lo prenda."""
    if not (SOLO_DONDE_HACE_FALTA and n2) or blanda:
        return
    try:
        g.SetNodeEnabled(2, False)
        g.SetNodeLabel(2, ETIQUETA_SIN_NITIDEZ)
    except Exception:
        pass


def aplicar_a_item(item, intensidad, medida=None):
    """Como aplicar(), solo con el filtro del programa. Devuelve True si se pudo."""
    return aplicar(item, intensidad, medida) is not None


def resumen(cuenta):
    """{como quedo: cuantos clips} -> «12 limpia, 30 poco ruido» (para el registro)."""
    return ", ".join("%d %s" % (cuenta[k], NOMBRES.get(k, str(k))) for k in sorted(cuenta, key=str))

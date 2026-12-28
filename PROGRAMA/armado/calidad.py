# -*- coding: utf-8 -*-
"""
calidad.py - (5-dic, la persona: «aprovecha DaVinci Resolve al máximo… puedes poner optical flow o aumentar la calidad
de la imagen, upscale x2 enhanced; deja la opción de activar en Ajustes, igual optical flow») Dos mejoras de imagen de
DaVinci Studio, cada una con su interruptor en Ajustes y APAGADAS de fábrica (las dos alargan el render):

  FLUJO ÓPTICO (estado «flujo_optico», TRAILER_FLUJO=0/1): el proyecto pasa de «cuadro más cercano» a «Optical Flow» con
  Speed Warp rápido (Project.SetSetting imageRetimeInterpolation / imageMotionEstimationMode). Solo trabaja donde hay
  que INVENTAR cuadros: tomas de 25-30 c/s (o del celular, con cuadros de más y de menos) puestas a velocidad real en
  una línea de 24. Las de 30 c/s al 80 % (1 y 3 min) y las de 60 c/s en cámara lenta ya caen cuadro por cuadro: no
  cuestan nada. La cámara lenta de siempre sigue con su Speed Warp por clip.

  SUPER SCALE x2 ENHANCED (estado «super_escala», TRAILER_SUPER=0/1): SOLO en las tomas de VIDEO del evento (menos de
  3K) que una línea saca AGRANDADAS al menos 1,25 veces (`SS_DESDE`): una horizontal de 1080 llenando una línea
  vertical (1,78), un acercamiento, una toma de 720 o la entrega en 4K (MediaPoolItem.SetClipProperty("Super Scale",
  2, nitidez, ruido): con los 4 argumentos es el «2x Enhanced»). Una toma de 1080 punto por punto en una línea de
  1080 NO lo lleva: (5-dic, la persona, mirando el 1 min con y sin: «no veo diferencia») DaVinci la agranda al doble
  y la vuelve a achicar: casi nada a la vista y el render × 3 (117 → 386 s). Como el Super Scale es del clip y lo
  comparten todas las líneas, el render va por TANDAS (`tandas`): cada línea se renderiza con las tomas como ELLA las
  necesita. Las de 4K, las fotos y lo que no es material (luces, plantillas, fondos del programa) no se tocan; el
  que la persona haya puesto a mano en una toma, tampoco.

MEDIDO el 5-dic en «PRUEBA TIEMPOS» (boda 14-nov, video de 30 min, 20 s de render con el ruido en 100, RTX 5070 Ti):
  base 1,35 s por segundo de video · flujo óptico 1,90 (Enhanced rápido), 2,10 (Enhanced mejor), 1,98 (Speed Warp
  rápido: el más limpio, sin el velo de los otros) · Super Scale x2 Enhanced 3,85.
  Flujo: los cuadros REPETIDOS de las tomas de celular bajan de 29 a 7 y de 13 a 2; el salto de las de 29,97 de 1,5 a
  1,2 veces la mediana. Super Scale: el encuadre NO se mueve (0,00 px; tampoco con el estabilizador propio en Fusion ni
  con zoom) y la nitidez medida sube +96 % en una toma 2520x1080 y +205 % en una con letras (se leen); +12 % en una
  toma ya borrosa. Un cuadro suelto pasa de 0,18 a 0,49 s.
"""
import os
import time

import rutas

FLUJO_MODO = "speedWarpFaster"          # el más limpio de los tres medidos y casi igual de rápido
FLUJO_DE_FABRICA = ("nearest", "standardFaster")      # como viene el proyecto molde
SS_NITIDEZ = 0.5                        # «Medium» de DaVinci
SS_RUIDO = 0.25                         # bajo: el ruido ya lo quita el nodo de la persona (UltraNR)
SS_LADO_MAX = 3000                      # una toma de 4K ya trae más puntos que el video: no gana nada
SS_DESDE = 1.25                         # se pone donde la toma sale agrandada al menos esto en la línea
FLUJO_COSTO = 1.25                      # render estimado: +47 % solo en los tramos de otra cadencia
SUPER_COSTO = 2.9                       # render de un tramo con Super Scale en todas sus tomas
SUPER_PARTE_V = 0.6                     # de una línea vertical, lo que suele ser toma horizontal agrandada
VIDEO = (".mp4", ".mov", ".m4v", ".mts", ".m2ts", ".avi", ".mkv", ".mxf", ".3gp", ".webm", ".wmv", ".mpg")


def _si(clave, entorno, est=None):
    v = os.environ.get(entorno)
    if v in ("0", "1"):
        return v == "1"
    if est is None:
        import motor
        est = motor.leer_estado()
    return bool((est or {}).get(clave))


def flujo_activo(est=None):
    return _si("flujo_optico", "TRAILER_FLUJO", est)


def super_activo(est=None):
    return _si("super_escala", "TRAILER_SUPER", est)


def factor_render(est=None, parte_vertical=0.0):
    """Por cuánto se alarga el render con lo encendido (para estimar el tiempo antes de armar). parte_vertical = qué
    parte de lo que se renderiza es 9:16 (ahí el Super Scale sí trabaja; en lo horizontal de 1080, no)."""
    f = 1.0
    try:
        if est is None:
            import motor
            est = motor.leer_estado()
        if flujo_activo(est):
            f *= FLUJO_COSTO
        if super_activo(est):
            parte = 1.0 if est.get("entrega_4k") else max(0.0, min(1.0, parte_vertical)) * SUPER_PARTE_V
            f *= 1.0 + (SUPER_COSTO - 1.0) * parte
    except Exception:
        pass
    return f


def poner_flujo(project, si, log=print):
    """Deja el proyecto con Optical Flow (o como venía de fábrica si lo habíamos puesto nosotros). True si cambió."""
    quiero = ("opticalFlow", FLUJO_MODO) if si else FLUJO_DE_FABRICA
    try:
        ahora = (str(project.GetSetting("imageRetimeInterpolation")), str(project.GetSetting("imageMotionEstimationMode")))
    except Exception:
        ahora = None
    if ahora == quiero:
        return False
    if not si and (ahora is None or ahora != ("opticalFlow", FLUJO_MODO)):
        return False                             # no lo pusimos nosotros (la persona eligió otra cosa): se respeta
    ok = bool(project.SetSetting("imageRetimeInterpolation", quiero[0]))
    ok = bool(project.SetSetting("imageMotionEstimationMode", quiero[1])) and ok
    if not ok:
        log("Aviso: DaVinci no aceptó el cambio de Optical Flow (%s / %s)." % quiero)
    return ok


def _propio(ruta):
    """¿Es del programa (luces, fondos, plantillas, pack) y no material del evento?"""
    r = os.path.abspath(ruta).lower()
    for base in (getattr(rutas, "PROGRAMA", ""), getattr(rutas, "DATOS", "")):
        if base and r.startswith(os.path.abspath(base).lower() + os.sep):
            # por dentro también vive material del evento (1 MATERIAL en DATOS/trabajo) y las tomas rescatadas
            return not any(os.sep + c + os.sep in r for c in ("trabajo", "1 material", "rescates", "rescate", "tomas_firmes"))
    try:
        return bool(rutas.es_video_de_plantilla(ruta))
    except Exception:
        return False


def _info(m, cache):
    """(item, ancho, alto) de esa toma si es VIDEO del evento con menos de 3K; None si no (foto, 4K, del programa)."""
    k = m.GetUniqueId()
    if k not in cache:
        cache[k] = None
        try:
            ruta = str(m.GetClipProperty("File Path") or "")
            if ruta.lower().endswith(VIDEO) and not _propio(ruta):
                w, h = (int(v) for v in str(m.GetClipProperty("Resolution") or "").lower().split("x")[:2])
                if w > 0 and h > 0 and max(w, h) < SS_LADO_MAX:
                    cache[k] = (m, w, h)
        except Exception:
            pass
    return k, cache[k]


def _ampliacion(x, w, h, ancho, alto, modo):
    """Cuántas veces se AGRANDA esa toma al ponerla en la línea (1 = punto por punto; 1,78 = una horizontal de 1080
    llenando una línea vertical). Cuenta cómo se ajusta al cuadro (del clip o de la línea) y su zoom."""
    try:
        d = x.GetProperty() or {}
    except Exception:
        d = {}
    try:
        if int(round(abs(float(d.get("RotationAngle") or 0)))) % 180 == 90:
            w, h = h, w                                    # girada de lado
    except (TypeError, ValueError):
        pass
    cabe, llena = min(ancho / float(w), alto / float(h)), max(ancho / float(w), alto / float(h))
    try:
        esc = int(d.get("Scaling") or 0)                   # 0 la línea · 1 recortar · 2 caber · 3 llenar · 4 estirar
    except (TypeError, ValueError):
        esc = 0
    if esc == 1 or (esc == 0 and modo == "centerCrop"):
        base = 1.0
    elif esc == 2 or (esc == 0 and modo == "scaleToFit"):
        base = cabe
    else:
        base = llena
    try:
        z = max(abs(float(d.get("ZoomX") or 1)), abs(float(d.get("ZoomY") or 1)))
    except (TypeError, ValueError):
        z = 1.0
    return base * z


def quieren(tl, salida=1.0, cache=None):
    """Qué tomas de video del evento salen AGRANDADAS en esa línea: {id: (item, True/False)}. salida = cuánto más
    grande que la línea es el archivo que se entrega (2 con la entrega en 4K)."""
    cache = {} if cache is None else cache
    try:
        ancho, alto = int(tl.GetSetting("timelineResolutionWidth")), int(tl.GetSetting("timelineResolutionHeight"))
        modo = str(tl.GetSetting("timelineInputResMismatchBehavior") or "scaleToFit")
        pistas = int(tl.GetTrackCount("video") or 0)
    except Exception:
        return {}
    out, arriba = {}, set()
    for t in range(pistas, 0, -1):                         # de arriba abajo
        for x in tl.GetItemListInTrack("video", t) or []:
            try:
                m = x.GetMediaPoolItem()
                if m is None:
                    continue
                k, inf = _info(m, cache)
                if inf is None:
                    continue
                # la MISMA toma debajo de sí misma es su relleno desenfocado (un vertical en lo horizontal): no cuenta
                sitio = (k, x.GetStart())
                if sitio in arriba:
                    continue
                arriba.add(sitio)
                si = _ampliacion(x, inf[1], inf[2], ancho, alto, modo) * salida >= SS_DESDE
            except Exception:
                continue
            out[k] = (m, si or (k in out and out[k][1]))
    return out


def _nuestro(m):
    """¿Ese clip tiene el Super Scale que pone el programa (x2 con su nitidez y su ruido)?"""
    try:
        if int(float(m.GetClipProperty("Super Scale") or 1)) != 2:
            return False
        return abs(float(m.GetClipProperty("SuperScale Sharpness") or -1) - SS_NITIDEZ) < 0.01 and \
            abs(float(m.GetClipProperty("SuperScale Noise Reduction") or -1) - SS_RUIDO) < 0.01
    except Exception:
        return False


def _fijar(tomas, r=None):
    """Deja cada toma con el Super Scale del programa (True) o sin él (False): {id: (item, bool)}. El que haya puesto
    la persona a mano (otro tamaño u otra nitidez) no se toca. Devuelve la cuenta."""
    r = r if r is not None else {"puestas": 0, "ya": 0, "quitadas": 0, "sin": 0, "fallidas": 0}
    for m, si in tomas.values():
        try:
            if _nuestro(m):
                if si:
                    r["ya"] += 1
                elif m.SetClipProperty("Super Scale", 1):
                    r["quitadas"] += 1
                continue
            if not si:
                r["sin"] += 1
            elif int(float(m.GetClipProperty("Super Scale") or 1)) != 1:
                r["ya"] += 1                               # uno de la persona: se respeta
            elif m.SetClipProperty("Super Scale", 2, SS_NITIDEZ, SS_RUIDO) and _nuestro(m):
                r["puestas"] += 1                          # leído de vuelta: DaVinci lo tiene puesto de verdad
            else:
                r["fallidas"] += 1
        except Exception:
            continue
    return r


def _unir(a, b):
    """Junta lo que piden dos líneas: una toma lo lleva si alguna la saca agrandada."""
    for k, (m, si) in b.items():
        a[k] = (m, si or (k in a and a[k][1]))
    return a


def poner_super(lineas, si, log=print, salida=1.0):
    """Super Scale x2 Enhanced SOLO en las tomas de video que esas líneas sacan agrandadas (o se quita el nuestro de
    todas). Devuelve {puestas, ya, quitadas, sin, fallidas}."""
    cache, tomas = {}, {}
    for tl in lineas:
        _unir(tomas, quieren(tl, salida, cache))
    if not si:
        tomas = {k: (m, False) for k, (m, _) in tomas.items()}
    return _fijar(tomas)


def _salida(est):
    return 2.0 if (est or {}).get("entrega_4k") else 1.0


def poner(project, lineas, log=print, est=None):
    """Aplica lo encendido en Ajustes a ese proyecto y esas líneas (ya conectados). True si cambió algo."""
    if est is None:
        import motor
        est = motor.leer_estado()
    fl, su = flujo_activo(est), super_activo(est)
    t0 = time.time()
    cambio = False
    try:
        if poner_flujo(project, fl, log):
            cambio = True
            log("Optical Flow %s en el proyecto%s." % (
                "encendido" if fl else "apagado",
                " (Speed Warp rápido: movimiento fluido en las tomas de otra cadencia)" if fl else ""))
    except Exception as ex:
        log("Aviso: no se pudo cambiar el Optical Flow (%s)" % ex)
    try:
        r = poner_super(lineas, su, log, _salida(est))
        if r["puestas"] or r["quitadas"]:
            cambio = True
        if su:
            con = r["puestas"] + r["ya"]
            if con or r["fallidas"]:
                log("Super Scale x2 Enhanced: puesto y comprobado en las %d tomas que salen agrandadas (las otras %d van "
                    "punto por punto: ahí no da nada y no gasta render) en %.0f s." % (
                        con, r["sin"] + r["quitadas"], time.time() - t0))
            else:
                log("Super Scale x2 Enhanced: ninguna toma sale agrandada en %s: no hace falta (el render no se alarga)."
                    % ("estas líneas" if len(lineas) != 1 else "esta línea"))
            if r["fallidas"]:
                log("Aviso: DaVinci no aceptó el Super Scale en %d tomas: esas salen como siempre." % r["fallidas"])
        elif r["quitadas"]:
            log("Super Scale quitado de %d tomas (apagado en Ajustes)." % r["quitadas"])
    except Exception as ex:
        log("Aviso: no se pudo poner el Super Scale (%s)" % ex)
    return cambio


def ajustar_linea(tl, est=None):
    """El proyecto propio de un video (una sola línea): sus tomas con el Super Scale que ESA línea pide (el clip llega
    como lo dejó el último render del armado, que pudo ser el de otra línea). Devuelve la cuenta."""
    if est is None:
        import motor
        est = motor.leer_estado()
    return poner_super([tl], super_activo(est), salida=_salida(est))


def tandas(project, jobs, log=print, est=None):
    """Los renders repartidos en TANDAS: [(ids de trabajos, preparar)]. El Super Scale es del clip en el media pool, o
    sea que lo comparten todas las líneas: una horizontal de 1080 (punto por punto) no debe pagar el que necesita la
    vertical hecha con esas mismas tomas. Van juntos los trabajos que piden lo mismo de cada toma que comparten;
    preparar() deja las tomas como esa tanda las quiere justo antes de renderizarla. Apagado o con un solo pedido:
    una tanda, como siempre (preparar None = no hay nada que tocar)."""
    todos = [j["JobId"] for j in jobs]
    if est is None:
        import motor
        est = motor.leer_estado()
    if not super_activo(est) or not jobs:
        return [(todos, None)]
    lineas = {}
    for i in range(1, int(project.GetTimelineCount() or 0) + 1):
        tl = project.GetTimelineByIndex(i)
        if tl is not None:
            lineas[tl.GetName()] = tl
    cache, grupos = {}, []                                  # grupos: [[ids, {id: (item, bool)}, [etiquetas]]]
    for j in jobs:
        tl = lineas.get(j.get("TimelineName"))
        q = {}
        if tl is not None:
            try:
                sal = max(1.0, float(j.get("FormatWidth") or 0) / float(tl.GetSetting("timelineResolutionWidth")))
            except Exception:
                sal = _salida(est)
            q = quieren(tl, sal, cache)
        for g in grupos:
            if all(g[1][k][1] == v[1] for k, v in q.items() if k in g[1]):
                g[0].append(j["JobId"])
                g[1].update(q)
                g[2].append(rutas.etiqueta_de(j.get("TimelineName") or ""))
                break
        else:
            grupos.append([[j["JobId"]], dict(q), [rutas.etiqueta_de(j.get("TimelineName") or "")]])

    def hacer(tomas, nombres):
        def preparar():
            t0 = time.time()
            r = _fijar(tomas)
            con = r["puestas"] + r["ya"]
            if con or r["quitadas"] or r["fallidas"]:
                log("Super Scale x2 Enhanced para %s: en %d tomas que salen agrandadas; %d van punto por punto y salen "
                    "tal cual (%.0f s)." % (", ".join(nombres), con, r["sin"] + r["quitadas"], time.time() - t0))
            if r["fallidas"]:
                log("Aviso: DaVinci no aceptó el Super Scale en %d tomas: esas salen como siempre." % r["fallidas"])
        return preparar
    return [(g[0], hacer(g[1], g[2])) for g in grupos]


def aplicar(evento, etiquetas=None, log=print):
    """Antes del render de un armado: lo encendido en Ajustes, en las líneas de ESTE armado. True si cambió algo."""
    if not evento:
        return False
    import motor
    est = motor.leer_estado()
    with motor.CANDADO:
        r = motor.conectar_resolve(log)
        p = r.GetProjectManager().GetCurrentProject()
        lineas = [p.GetTimelineByIndex(i) for i in range(1, int(p.GetTimelineCount() or 0) + 1)]
        lineas = [t for t in lineas if t is not None and (t.GetName() or "").startswith(evento + " - ")
                  and (not etiquetas or rutas.etiqueta_de(t.GetName()) in etiquetas)]
        if not lineas:
            return False
        cambio = poner(p, lineas, log, est)
        if cambio:
            try:
                if not motor._sin_titulo(p.GetName()):
                    rutas.guardar_proyecto(r.GetProjectManager())
            except Exception:
                pass
    return cambio

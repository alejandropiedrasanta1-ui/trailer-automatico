# -*- coding: utf-8 -*-
"""
armar_ref.py - (18-nov) Arma un video del evento CON UNA PLANTILLA DE REFERENCIA (plantilla_ref.py): sus cortes, su
musica y su forma de cambiar de plano; las tomas, las del evento.

    linea = armar(resolve, project, info, evento, analisis, salida, log)

  1. LAS TOMAS: las elige el planificador de siempre (receta._planes, formato de la plantilla: reglas, caras, sin piso
     ni borrosas, en el orden del dia), de la version cuyo plan tenga al menos tantos planos como huecos; se reparten
     a lo largo del dia (de los preparativos a la fiesta). Cada hueco lleva SU duracion exacta.
  2. LA LINEA «<evento> - PLANTILLA N», del tamaño de la plantilla (vertical: 1080 x 1920) y a sus cuadros por segundo;
     las tomas en V1 (sin su sonido) y la musica de la plantilla en A1, entera. NADA de otra musica.
  3. COMO CAMBIA: «fundido» -> Cross Dissolve; «destello» -> el DESTELLO propio (overlays) centrado en el corte;
     «corte» -> seco. El final con logo de la plantilla lo ocupa la mejor foto (la del final de siempre).
  4. COLOR: la misma correccion por plano (DCTL) y el look suave del 1 min, en un grupo «PLANTILLA».
  5. RENDER en cola como las demas (VIDEO FINAL PLANTILLA N.mov): renderizar.py lo saca y lo masteriza a -14 LUFS.
"""
import json
import math
import os
import re
import time

import rutas

PISTA_V, PISTA_A = 1, 1
FUNDIDO_F = 10                         # cuadros del Cross Dissolve
# (5-dic, VISTO en la hoja de cuadros de las 14 BODA: tomas enteras desenfocadas) el Blur del pack con lo que dura el
# fundido de la referencia (hasta 2,5 s) tapa casi todo un plano corto: tope en segundos y en parte de la toma
PACK_SUAVE_MAX_S = 0.5
PACK_SUAVE_MAX_TOMA = 0.3
DCTL_COLOR = "MCP/XV_CORRECCION_COLOR.dctl"
LOOK = "MCP/XV_1min_CINE_TEAL_ORANGE_REC709.cube"


def _look_local(g):
    """El look que el guardian de color simula: ninguno con build_trailers.ACTIVAR_LUT apagado (1.9.28, natural
    limpio). `g` = las globales de build_trailers."""
    return os.path.join(rutas.PROGRAMA, "dctl", os.path.basename(LOOK)) if g.get("ACTIVAR_LUT", True) else None
GRUPO = "PLANTILLA"
# (19-nov, la persona: «agrégales al inicio el texto de los nombres... mejora la estabilidad... un poco de cámara lenta
# para algunas tomas, no todo tan rápido»)
TITULO_INI_S, TITULO_MAX_S, TITULO_PARTE = 0.3, 3.6, 0.22   # el titulo con los nombres al inicio (s, parte del video)
LENTO_VEL = 0.5                        # camara lenta al 50 % con Speed Warp
LENTO_MIN_S = 1.4                      # solo en huecos largos (en uno corto no se nota y se pierde el ritmo)
DESTELLO_OPACIDAD = 60.0               # % de los destellos blancos en las plantillas
DESTELLO_CALIDO_OPACIDAD = 90.0        # (1.9.6) la luz calida de «denis y iris» se ve como en la referencia
DESTELLO_CALCADO_OPACIDAD = 45.0       # (30-nov) con la referencia calcada (su luz ya medida: 90 era el doble)
LENTO_PARTE = 0.25                     # como mucho 1 de cada 4 planos, los mas firmes
_POR_RUTA = {}                         # (1.9.3) {ruta: clip} del media pool, uno por armado (rutas._armado_id)


def _clips_vivos(clips):
    """(2-dic, MEDIDO en una prueba real: DaVinci se cerró armando la Plantilla 2, se volvió a abrir y los 3 reintentos
    fallaron con «'NoneType' object is not callable»: los clips guardados en _POR_RUTA eran del DaVinci de antes) ¿Los
    clips guardados siguen siendo de ESTE DaVinci? Se pregunta a uno (barato)."""
    try:
        c = next(iter((clips or {}).values()), None)
        return c is not None and c.GetName() is not None
    except Exception:
        return False


def _clips(carpeta):
    out = list(carpeta.GetClipList() or [])
    for sub in carpeta.GetSubFolderList() or []:
        out += _clips(sub)
    return out


def _carpeta(mp, padre, nombre):
    return next((f for f in padre.GetSubFolderList() or [] if f.GetName() == nombre), None) or mp.AddSubFolder(padre, nombre)


_MOMENTO_POOL = {"MAQUILLAJE": "01 MAQUILLAJE", "IGLESIA": "02 IGLESIA", "FIESTA": "03 FIESTA",
                 "DESCARTADOS": "99 DESCARTADOS"}      # como build_trailers.CARPETAS_MOMENTO


def _carpeta_toma(mp, root, evento, it, top):
    """(21-dic, mejora 2505; la persona: «ordena mejor las carpetas») Dónde va en el media pool una toma que la plantilla
    importa: «03 VIDEO\\<evento>\\02 IGLESIA\\CAMARA|CELULAR|DRON» o «04 FOTOS\\<evento>\\03 FIESTA», como las ordena
    build_trailers.organizar_pool (antes caía suelta en «03 VIDEO» / «04 FOTOS»). Apagada, la raíz de siempre."""
    raiz = _carpeta(mp, root, top)
    try:
        import mejoras
        if not mejoras.activa(2505):
            return raiz
    except Exception:
        pass
    mom = "DESCARTADOS" if it.get("descartar") else str(it.get("momento") or "").upper()
    nombre = _MOMENTO_POOL.get(mom, "00 SIN MOMENTO")
    if it.get("por") == "orden (otro)":              # (24-dic) un «Otro»: 01 INICIO, 02 MEDIO y 03 FINAL
        import otro
        nombre = nombre[:3] + otro.PERFIL["momentos"].get(mom, nombre[3:]).upper()
    f = _carpeta(mp, _carpeta(mp, raiz, str(evento or "EVENTO")), nombre)
    if top == "03 VIDEO":
        fu = "DRON" if it.get("tipo") == "dron" or it.get("origen_hora") == "dji" else \
            ("CELULAR" if it.get("origen_hora") == "iphone" else "CAMARA")
        f = _carpeta(mp, f, fu)
    return f


PESO_MOMENTO = {"MAQUILLAJE": 0.25, "IGLESIA": 0.30, "FIESTA": 0.45}     # como la apertura de las versiones


# (1.8.7, la persona: «varía de tomas entre plantillas para que cada plantilla sea diferente entre la otra») lo que
# ya usaron las plantillas anteriores de este armado (motor.armar_plantillas_ref lo vacia al empezar)
_VARIEDAD = {"tomas": [], "frases": set()}


def reiniciar_variedad():
    _VARIEDAD["tomas"] = []
    _VARIEDAD["frases"] = set()
    _VARIEDAD["intros"] = 0
    _VARIEDAD["fotos"] = set()                       # (23-dic) si no, cada vuelta del juez elegía otras fotos


_PLANES_G = {}      # (8-dic) el plan previo (receta._planes) de este material y formato, una vez y no por plantilla


def _golpes_de(ritmo):
    """[(segundo, fuerza 0-1)] los golpes de la canción (de cada parte, en una mezcla)."""
    partes = ritmo.get("partes") or [dict(ritmo, desde=0.0)]
    sale = [(float(g) + float(pa.get("desde") or 0.0), float(f)) for pa in partes
            for g, f in zip(pa.get("golpes") or [], pa.get("acentos") or [])]
    tope = max([f for _g, f in sale] or [0.0])
    return [(g, f / tope) for g, f in sale] if tope > 0 else []


def _planes_de(receta, analisis, tipo_evento, formato):
    """(8-dic, MEDIDO en la boda del 27-nov: receta._planes planea las 4 versiones del programa —y las de 15/30 hasta 4
    veces si se acortan— en 3-8 s, y elegir_tomas lo pedía otra vez en CADA plantilla: 5 plantillas, 15-40 s de lo
    mismo) El mismo material, tipo, formato y decisiones a mano dan el mismo plan previo: se hace una vez por armado."""
    items = analisis.get("items") or []
    try:
        import motor
        e = motor.leer_estado()
        dec = (tuple(sorted(e.get("tomas_no") or [])), tuple(sorted(e.get("tomas_si") or [])))
    except Exception:
        dec = None
    clave = (id(analisis), len(items), tipo_evento, formato, dec)
    g = _PLANES_G.get(clave)
    if g is None:
        if len(_PLANES_G) >= 2:
            _PLANES_G.clear()
        ficha = _clave_final(items, tipo_evento, formato, dec)
        planes = _final_guardado(ficha, items)
        if planes is not None:                   # (9-dic, mejora 103) el plan adelantado de ESTE armado ya planeó
            t = time.time()
            g = receta._planes(analisis, tipo_evento, formato, preparar=True, veces=getattr(_final_guardado, "veces", 0))
            g["PLANES"] = planes
            _planes_de.cortos = getattr(_planes_de, "cortos", 0) + 1
            _planes_de.ultimo = "corto, %.1f s" % (time.time() - t)
        else:
            t = time.time()
            g = receta._planes(analisis, tipo_evento, formato)
            _planes_de.ultimo = "entero, %.1f s" % (time.time() - t)
            _guardar_final(ficha, g)
        _PLANES_G[clave] = g
    largo = __import__("juez_plan").EN_LARGO
    if largo[0]:                                 # (mejora 2800) aquí, la vara de los cortos: sobra de lo mejor
        largo[0] = False
        if g.get("plan") is not None:
            g["plan"]._vistas, g["plan"]._pref = {}, {}
    return g


# (9-dic, mejora 103, la persona: «mejoras las plantillas para que se arme en segundos»; MEDIDO en la boda del 27-nov,
# rearmado de 02:23: 15 s callados al empezar AUTOMATICO 1 y otros 15 s al empezar Horizontal 1 —la primera plantilla
# de cada formato—: receta._planes planeaba los 4 videos del programa hasta 3 veces solo para saber cuál es el PLANO
# FINAL —la última toma de la fiesta del video más largo—; lo demás que deja —personas, caras y frases de cada toma— lo
# hace main() en 0,3 s antes de planear) El plan adelantado de este mismo armado (motor._plan_a_la_vez, en su proceso,
# a la vez que DaVinci abre) ya planea entero: deja el plano final en datos/analisis/plan_previo_final.json con la
# FICHA del armado (TRAILER_PLAN_FICHA) y el armado solo prepara. Sin ficha, sin ese archivo o con otro material, otro
# tipo de evento u otras decisiones a mano: se planea entero, como antes. Interruptor 103.
def _ficha_plan():
    try:
        import mejoras
        if not mejoras.activa(103):
            return ""
    except Exception:
        return ""
    return (os.environ.get("TRAILER_PLAN_FICHA") or "").strip()


def _archivo_final():
    return os.path.join(rutas.ANALISIS, "plan_previo_final.json")


def _clave_final(items, tipo_evento, formato, dec):
    ficha = _ficha_plan()
    if not ficha:
        return ""
    import hashlib
    rutas_h = hashlib.md5("|".join(sorted(str(i.get("ruta") or "") for i in items)).encode("utf-8", "replace"))
    return "|".join((ficha, str(tipo_evento), str(formato), str(len(items)), rutas_h.hexdigest()[:16],
                     hashlib.md5(repr(dec).encode("utf-8", "replace")).hexdigest()[:8]))


def _guardar_final(clave, g):
    """El plano final del plan entero (el de armar_ref.elegir_tomas), para el otro proceso de este armado."""
    if not clave:
        return
    try:
        import datetime
        d = {"hay": False, "cuando": int(time.time()), "veces": int(g.get("PLANIFICADAS") or 0)}
        for ver, _tpl, _intro, zz in sorted(g.get("PLANES") or [], key=lambda x: -x[0].get("seg", 0)):
            if zz and zz[-1][3]:
                pieza = {}
                for k, v in zz[-1][3][-1].items():
                    if k == "item":
                        pieza["ruta"] = (v or {}).get("ruta")
                    elif isinstance(v, datetime.datetime):
                        pieza[k] = {"__fecha__": v.isoformat()}
                    elif isinstance(v, (bool, int, float, str, type(None))):
                        pieza[k] = v
                    else:
                        return                   # algo que no se sabe guardar: el otro proceso planea entero
                if not pieza.get("ruta"):
                    return
                d = {"hay": True, "cuando": int(time.time()), "seg": ver.get("seg", 0), "zona": zz[-1][0],
                     "pieza": pieza, "veces": int(g.get("PLANIFICADAS") or 0)}
                break
        archivo = _archivo_final()
        try:
            with open(archivo, encoding="utf-8") as f:
                todo = json.load(f)
        except (OSError, ValueError):
            todo = {}
        ficha = clave.split("|", 1)[0]
        todo = {k: v for k, v in todo.items() if k.split("|", 1)[0] == ficha}    # solo lo de este armado
        todo[clave] = d
        tmp = "%s.%d.tmp" % (archivo, os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(todo, f, ensure_ascii=False)
        os.replace(tmp, archivo)
    except Exception:
        pass


def _final_guardado(clave, items):
    """Los PLANES mínimos (solo el plano final) que dejó el plan adelantado de este armado, o None si hay que planear."""
    if not clave:
        return None
    try:
        import datetime
        with open(_archivo_final(), encoding="utf-8") as f:
            d = json.load(f).get(clave)
        if not isinstance(d, dict) or not d.get("veces"):
            return None
        _final_guardado.veces = int(d["veces"])  # cuántas veces planeó el plan entero (build_trailers: VECES_PLAN)
        if not d.get("hay"):
            return []                            # el plan entero tampoco traía final
        pieza = dict(d["pieza"])
        item = next((i for i in items if i.get("ruta") == pieza.get("ruta")), None)
        if item is None:
            return None
        del pieza["ruta"]
        for k, v in list(pieza.items()):
            if isinstance(v, dict):
                pieza[k] = datetime.datetime.fromisoformat(v["__fecha__"])
        pieza["item"] = item
        return [({"seg": d.get("seg", 0), "sufijo": "plan adelantado"}, None, None,
                 [(d.get("zona") or "FIESTA", 0, 0, [pieza])])]
    except Exception:
        return None


def _de_todo(tipo_evento):
    """(24-dic) ¿El evento es de tipo «Otro» (deporte, viajes, un negocio)? nucleo/otro.py"""
    import otro
    return otro.es(tipo_evento)


def planificador(analisis, tipo_evento, vertical=False):
    """(mejora 2350) El planificador de los tráilers con el material del evento (como en elegir_tomas): para medir
    cuánto de una toma se ve bien (Planificador.utiles) antes de armar."""
    import importlib.util
    s = importlib.util.spec_from_file_location("receta", rutas.codigo("receta.py"))
    receta = importlib.util.module_from_spec(s)
    s.loader.exec_module(receta)
    g = _planes_de(receta, analisis, tipo_evento, "vertical" if vertical else "horizontal")
    fps = float(getattr(receta, "FPS", 24))
    plan = g["Planificador"](g["decisiones"](list(analisis.get("items") or [])), fps)
    plan.vids = [v for v in plan.vids if not v.get("ladeada")]
    return plan


SIN_ELLOS_NOVIA = 0.3          # si la novia se ve en menos de esta parte de la toma, no es de ella
SIN_ELLOS_QUEDAN = 5            # y se quita si de la ceremonia quedan al menos estas tomas con ellos


def sin_los_novios(items):
    """(26-dic, mejora 3114; VISTO en la Horizontal 1 de una boda: en mitad de los votos, cinco segundos de invitados llevando las ofrendas por el
    pasillo; la IA escribió «los novios caminan hacia el altar») [las tomas de la ceremonia, ya empezada, donde no se reconoce a ninguno de los
    dos ni se ve a la novia]. La entrada del cortejo es antes; la gente a la salida, después: esas se quedan. [] si sin ellas falta material."""
    def con_ellos(i):
        ve = [x for x in (i.get("ia_tomas") or {}).get("festejada") or [] if isinstance(x, (int, float))]
        return bool((i.get("der") or {}).get("pareja")) or not ve or sum(x >= 0.6 for x in ve) >= SIN_ELLOS_NOVIA * len(ve)
    misa = sorted((i for i in items if i.get("tipo") == "video" and i.get("momento") == "IGLESIA" and i.get("hora") and not i.get("descartar")),
                  key=lambda i: str(i["hora"]))
    rito = [i for i in misa if (i.get("der") or {}).get("sub") not in ("entrada", "salida") and (i.get("der") or {}).get("pareja")]
    if not rito or sum(map(con_ellos, misa)) < SIN_ELLOS_QUEDAN:
        return []
    return [i for i in misa if not con_ellos(i) and str(rito[0]["hora"]) < str(i["hora"]) < str(rito[-1]["hora"])]


def elegir_tomas(analisis, info, tipo_evento, log=print, con_g=False):
    """[(item, ini, dur_s)] una por hueco (sin el final con logo), en el orden del dia, y el plano final.
    (19-nov, visto en la Plantilla 3) Antes se tomaban planos de ~1 s del plan de 1 / 3 min y se ALARGABAN al hueco
    (hasta 3,8 s): el alargue se metia en lo que el planificador habia evitado (el piso, torcidas). Ahora el
    planificador elige, para CADA hueco, un tramo bueno de ESE largo (Planificador.zona con corte = su duracion)."""
    if _de_todo(tipo_evento) and info.get("solo") != "dron":     # (24-dic) un «Otro»: por parecido a la referencia
        import sys
        import elegir_otro
        return elegir_otro.elegir_tomas(sys.modules[__name__], analisis, info, log, con_g)
    import importlib.util
    import random
    s = importlib.util.spec_from_file_location("receta", rutas.codigo("receta.py"))
    receta = importlib.util.module_from_spec(s)
    s.loader.exec_module(receta)
    g = _planes_de(receta, analisis, tipo_evento, "vertical" if info.get("vertical", True) else "horizontal")
    fps = float(getattr(receta, "FPS", 24))
    items = g["decisiones"](list(analisis.get("items") or []))    # (sin videos de plantilla: decisiones los saca)
    vertical = bool(info.get("vertical", True))
    fotos_intro_v = []
    if vertical and info.get("automatico") and _mejora_n(2365):
        fotos_intro_v = [i for i in items if i.get("tipo") == "foto"]     # (mejora 2365) solo para su intro
    if vertical:
        # (7-dic, la persona: «los verticales solo aceptan las tomas verticales, ya no acepta tomas horizontales ni las
        # de dron, tampoco acepta fotos; nueva regla: aplica para todas las plantillas verticales y las automáticas del
        # 1 al 3») antes AUTOMATICO 1-3 tomaban también el dron (recortado a 9:16) y las demás verticales, todo
        antes = len(items)
        items = [i for i in items if solo_vertical(i)]
        log("Plantilla «%s»: solo tomas verticales (%d); fuera %d fotos, tomas horizontales y de dron." % (
            info.get("nombre") or "", len(items), antes - len(items)))
        if not items:
            raise RuntimeError("no hay tomas verticales para «%s»" % (info.get("nombre") or ""))
    if info.get("automatico"):                       # (7-dic) la cabina de fotos y lo que no cuadra con su hora, fuera
        malas_i = incoherentes(items)
        fuera_i = [i for i in items if i.get("ruta") in malas_i]
        if fuera_i and len(fuera_i) < len(items):
            items = [i for i in items if i.get("ruta") not in malas_i]
            log("Plantilla «%s»: %d toma%s que no cuadra%s con su hora, fuera (la IA ve preparativos en plena "
                "ceremonia o fiesta, como en la cabina de fotos): %s." % (
                    info.get("nombre") or "", len(fuera_i), "" if len(fuera_i) == 1 else "s",
                    "" if len(fuera_i) == 1 else "n", ", ".join((i.get("nombre") or "")[:26] for i in fuera_i[:6])))
    else:                                            # (20-dic, mejora 2377) la cabina de fotos, fuera de TODA plantilla
        fuera_i = [i for i in items if en_cabina(i)]
        if fuera_i and len(fuera_i) < len(items):
            items = [i for i in items if not en_cabina(i)]
            log("Plantilla «%s»: %d toma%s de la cabina de fotos, fuera: %s." % (
                info.get("nombre") or "", len(fuera_i), "" if len(fuera_i) == 1 else "s",
                ", ".join((i.get("nombre") or "")[:26] for i in fuera_i[:6])))
    if str(tipo_evento or "").lower() == "boda" and info.get("solo") != "dron" and _mejora_n(3114):
        otros = {id(i) for i in sin_los_novios(items)}
        if otros:
            log("Plantilla «%s»: %d toma%s de invitados en plena ceremonia, fuera: %s." % (
                info.get("nombre") or "", len(otros), "" if len(otros) == 1 else "s",
                ", ".join((i.get("nombre") or "")[:22] for i in items if id(i) in otros)))
            items = [i for i in items if id(i) not in otros]
    plan = g["Planificador"](items, fps)
    plan.vids = [v for v in plan.vids if not v.get("ladeada")]     # (26-nov) las acostadas solo se enderezan en el video 16:9
    if info.get("solo") == "dron":                   # (mejora 2350) el VIDEO DRON: lo mejor del dron, al golpe (video_dron)
        # (17-dic, auditoría) lo de CADA plantilla se reinicia más abajo, pero el dron sale antes: armar() usaba las fotos
        # de la intro, los calcados, los lentos y las rampas de la plantilla armada justo antes en el mismo proceso
        # (motor arma el dron tras armar_plantillas_ref) y podía poner fotos del evento en lugar de tomas de dron
        elegir_tomas.fotos, elegir_tomas.calcados = {}, set()
        elegir_tomas.plan, elegir_tomas.paso_calidad = plan, g.get("PASO_CALIDAD", 0.5)
        calcar.fotos, calcar.vel, calcar.rampa = {}, {}, {}
        import video_dron
        elegidas = video_dron.elegir(plan, info, log)
        return (elegidas, None, g) if con_g else (elegidas, None)
    plan.usados = {}
    # (1.8.7) lo que ya salio en otra plantilla no esta libre (otra parte de la toma si) y su imagen cuenta como escena
    # ya vista: cada plantilla sale con tomas distintas
    por_ruta = {v["ruta"]: v for v in getattr(plan, "vids", [])}
    plan.otras_plantillas = {t[0] for t in _VARIEDAD["tomas"]}      # esos videos pesan menos en esta plantilla
    for ruta, a, b, h in _VARIEDAD["tomas"]:
        plan.usados.setdefault(ruta, []).append((a, b))
        if h is not None and ruta in por_ruta and hasattr(plan, "escenas"):
            plan.escenas.append((por_ruta[ruta], h))
    try:
        plan.poner_estorbo_duro(True)
    except Exception:
        pass
    planos_antes = list(info.get("planos") or [])    # (7-dic) los de la canción, por si hay que volver a planear
    de_la_cancion = info.get("_de_la_cancion") or planos_antes       # (mejora 2652) los primeros, sin alargar
    intro_antes = set(_VARIEDAD.get("fotos") or ()), _VARIEDAD.get("intros", 0)
    if info.get("automatico") and info.get("ritmo"):
        try:                                         # (7-dic) con pocas tomas buenas, menos cortes (y más largos)
            import automaticas
            n_buenas = tomas_buenas(plan, max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)))
            nuevos = automaticas.replanear(info, n_buenas)
            if nuevos:
                log("  plantilla: %d tomas buenas para %d cortes: van %d planos más largos (al golpe fuerte), sin "
                    "seguir la misma toma en varios cortes." % (n_buenas, len(info["planos"]), len(nuevos)))
                info["planos"] = nuevos
        except Exception as ex:
            log("  plantilla: los cortes de siempre (%s)" % ex)
    # (18-dic) la intro, DESPUÉS de replanear (que rehace los planos desde el ritmo)
    if not vertical and info.get("automatico"):
        _intro_corta(info, log)                      # (mejora 2366) la intro de fotos a un golpe por foto
    if fotos_intro_v and not _intro_en_vertical(info, log):
        fotos_intro_v = []                           # (mejora 2365) sin sitio para la intro: como siempre
    if vertical and info.get("automatico"):
        _ritmo_variado(info, log)                    # (mejora 2368) sin metralleta pareja
    huecos = list(info["planos"])
    zonas = [m for m in ("MAQUILLAJE", "IGLESIA", "FIESTA") if plan.capacidad_f(m, (1.0, 3.0)) > 0]
    if not zonas:
        raise RuntimeError("no hay tomas buenas para la plantilla")
    largo_total = sum(h["dur"] for h in huecos) or 1.0
    # (19-nov, visto: 4 tomas distintas en 9 huecos, el arco 3 veces seguidas) el peso de cada momento segun lo que
    # tiene de BUENO: la fiesta de la boda tenia 3 tomas buenas y se llevaba el 45 % de los huecos
    cap = {m: plan.capacidad_f(m, (1.0, 3.0)) / fps for m in zonas}
    peso = {m: PESO_MOMENTO[m] * min(1.0, cap[m] / (largo_total * PESO_MOMENTO[m] * 3.0)) for m in zonas}
    total_p = sum(peso.values()) or 1.0
    momento_de, acum = [], 0.0                       # a que momento del dia va cada hueco (en orden)
    for h in huecos:
        pos = (acum + h["dur"] / 2.0) / largo_total
        acum += h["dur"]
        limite, elegido = 0.0, zonas[-1]
        for m in zonas:
            limite += peso[m] / total_p
            if pos <= limite:
                elegido = m
                break
        momento_de.append(elegido)
    # (1-dic, la persona: «detecta cómo están armadas, por ejemplo al principio es baile y luego fiesta») si la plantilla
    # trae su ESTRUCTURA (plantilla_ref.estructura: lo que se ve en cada plano), cada hueco va a SU momento; el reparto
    # por posición de arriba queda para las que no se saben. Un momento sin tomas buenas toma el más cercano del día.
    por_estructura = _momentos_de_estructura(huecos, zonas)
    if por_estructura:
        momento_de = por_estructura
        log("Plantilla «%s»: cada hueco a su momento según cómo está armada (%s)." % (
            info.get("nombre") or "", _resumen_estructura(info)))
    # (5-dic, la persona: «trata de armar reels buenos que tengan de todo un poco del evento dependiendo de las
    # plantillas y su duración»; MEDIDO en BODA 14: 62 s casi todo «maquillaje» con 8 tomas de maquillaje: la misma toma
    # 10 veces) si un momento pide más huecos de los que dan sus tomas (1,5 por toma), o un reel de 15 s o más sale de
    # un solo momento habiendo otros, los huecos van en el orden del día (maquillaje > iglesia > fiesta) según lo que
    # hay de cada uno
    try:
        from collections import Counter as _Cm
        n_tomas = {m: sum(1 for v in plan.vids if v.get("tipo") != "foto" and (v.get("momento") == m or any(
            t_[2] == m for t_ in v.get("tramos") or [] if len(t_) > 2))) for m in zonas}
        cuenta_m = _Cm(momento_de)
        pasa = [m for m in zonas if cuenta_m[m] > 1.5 * max(1, n_tomas[m]) + 1]
        uno_solo = len(set(momento_de)) == 1 and len([m for m in zonas if n_tomas[m] >= 2]) > 1 and largo_total >= 15
        if pasa or uno_solo:
            w = {m: PESO_MOMENTO[m] * min(1.0, 1.5 * n_tomas[m] / float(max(1, len(huecos)))) for m in zonas
                 if n_tomas[m]}
            tot_w = sum(w.values()) or 1.0
            nuevo_m, acum_m = [], 0.0
            for h in huecos:
                pos = (acum_m + h["dur"] / 2.0) / largo_total
                acum_m += h["dur"]
                lim_m, eleg = 0.0, [m for m in zonas if m in w][-1]
                for m in zonas:
                    if m not in w:
                        continue
                    lim_m += w[m] / tot_w
                    if pos <= lim_m:
                        eleg = m
                        break
                nuevo_m.append(eleg)
            log("  plantilla: de todo un poco del evento (%s): %s." % (
                "pocas tomas de " + ", ".join(m.lower() for m in pasa) if pasa else "era de un solo momento",
                " > ".join("%s %d" % (m.lower(), c) for m, c in _Cm(nuevo_m).items())))
            momento_de = nuevo_m
    except Exception as ex:
        log("  plantilla: reparto por momentos sin cambiar (%s)." % ex)
    if info.get("automatico"):                       # (8-dic) el cambio de momento, al empezar una frase de la canción
        try:
            import pulido_ia
            n_fr = pulido_ia.momentos_a_la_frase(momento_de, huecos, info)
            if n_fr:
                log("  plantilla: %d cambio%s de momento corrido%s al inicio de una frase de la canción (la fiesta, en "
                    "la subida si queda cerca)." % (n_fr, "" if n_fr == 1 else "s", "" if n_fr == 1 else "s"))
        except Exception as ex:
            log("  plantilla: cambios de momento sin llevar a la frase (%s)" % ex)
    try:                                             # (18-dic, mejora 2364) la fiesta, donde cambia la música
        momento_de = _fiesta_desde_cambio(info, huecos, momento_de, plan, zonas, log)
    except Exception as ex:
        log("  plantilla: la fiesta sin llevar al cambio de música (%s)" % ex)
    rng = random.Random(4242 + sum(ord(ch) for ch in str(info.get("nombre") or "")))    # (1.8.7) otra por plantilla
    # (19-nov, visto: 6 tomas distintas en 20 huecos) hueco por hueco el planificador no sabe que tomas ya puso: se le
    # pide la ZONA ENTERA de cada momento (su manera de variar), con planos al menos tan largos como el hueco mas largo,
    # y cada uno se RECORTA a su hueco desde el principio de su tramo bueno (nunca se alarga: no entra nada malo)
    elegidas_grupo = {}
    k = 0
    while k < len(huecos):
        j = k
        while j + 1 < len(huecos) and momento_de[j + 1] == momento_de[k]:
            j += 1
        grupo = list(range(k, j + 1))
        largo = max(float(huecos[i]["dur"]) for i in grupo)
        try:
            piezas, _r = plan.zona([momento_de[k]], int(round(len(grupo) * largo * 1.08 * fps)),
                                   (largo, largo * 1.15), rng, True)
        except Exception:
            piezas = []
        piezas = [p for p in piezas if p.get("tipo") != "foto" and p.get("dur_f", 0) >= int(largo * fps) - 1]
        for i, p in zip(grupo, piezas):
            elegidas_grupo[i] = (p.get("item") or {}, float(p.get("ini") or 0.0), float(huecos[i]["dur"]))
        k = j + 1
    elegidas = []
    for n_h, (h, m) in enumerate(zip(huecos, momento_de)):
        if n_h in elegidas_grupo:
            elegidas.append(elegidas_grupo[n_h])
            continue
        dur = float(h["dur"])
        piezas = []
        anterior = elegidas[-1][0].get("nombre") if elegidas else None
        for momentos in _de_a_uno(m, zonas):         # su momento; si no, (1-dic) el más cercano del día primero
            try:
                piezas, reusos = plan.zona(momentos, int(round(dur * fps)), (dur, dur * 1.0001), rng, True)
            except Exception:
                piezas, reusos = [], 0
            piezas = [p for p in piezas if p.get("tipo") != "foto"]
            if piezas and not reusos and (piezas[0].get("item") or {}).get("nombre") != anterior:
                break
        if not piezas:                               # sin tramo bueno de ese largo: la anterior otra vez (nunca
            if elegidas:                             # un hueco vacio: las tomas se correrian de sus huecos)
                it0, ini0, _d = elegidas[-1]
                elegidas.append((it0, ini0, dur))
            continue
        p = piezas[0]
        elegidas.append((p.get("item") or {}, float(p.get("ini") or 0.0), dur))
    n_dron = _poner_dron(plan, elegidas, huecos, momento_de, fps)
    # (1.9.10, VISTO en una plantilla de 5 tomas: 3 aéreas y la misma aérea de la fiesta DOS veces) En una plantilla
    # ninguna toma (archivo) sale dos veces mientras haya otra buena, y aéreas solo las de _poner_dron (una por cada
    # DRON_CADA_HUECOS huecos): las demás se cambian por una toma con gente de su momento. Repetir es lo último.
    try:
        tope_dron, vistas, aereas, cambiadas = max(1, len(huecos) // DRON_CADA_HUECOS), set(), 0, 0
        inis = {}                                    # (1-dic) ruta -> segundos ya usados de esa toma

        def otra_parte(p):
            """(1-dic) Con la estructura de la plantilla: otra parte (lejos de lo ya usado) de una toma de SU momento,
            usada una sola vez, antes que una toma de otro momento (MAX_USOS_TOMA 2, «otra parte libre de una toma»)."""
            it_p = p.get("item") or {}
            usados = inis.get(it_p.get("ruta")) or []
            return (por_estructura and p.get("tipo") != "foto" and it_p.get("tipo") != "dron" and len(usados) == 1
                    and all(abs(float(p.get("ini") or 0.0) - u) >= OTRA_PARTE_S for u in usados))
        for i, (it_e, ini_e, dur_e) in enumerate(list(elegidas)):
            ruta_e, es_dron = it_e.get("ruta"), it_e.get("tipo") == "dron"
            if ruta_e not in vistas and not (es_dron and aereas >= tope_dron):
                vistas.add(ruta_e)
                inis.setdefault(ruta_e, []).append(float(ini_e))
                aereas += es_dron
                continue
            m = momento_de[i] if i < len(momento_de) else zonas[-1]
            otra = None
            for momentos in _de_a_uno(m, zonas) * 2:
                # (1-dic) de SU momento, con la estructura, varios candidatos: para hallar otra parte de una toma
                cuantos = PARECE_CANDIDATAS if (por_estructura and momentos == [m]) else 1
                try:
                    piezas, _r = plan.zona(momentos, int(round(dur_e * fps * cuantos)), (dur_e, dur_e * 1.0001), rng,
                                           True)
                except Exception:
                    piezas = []
                otra = next((p for p in piezas if p.get("tipo") != "foto" and (p.get("item") or {}).get("tipo") != "dron"
                             and (p.get("item") or {}).get("ruta") not in vistas), None)
                if otra is None and momentos == [m]:
                    otra = next((p for p in piezas if otra_parte(p)), None)
                if otra:
                    break
            if otra:
                elegidas[i] = (otra["item"], float(otra.get("ini") or 0.0), dur_e)
                vistas.add(otra["item"].get("ruta"))
                inis.setdefault(otra["item"].get("ruta"), []).append(float(otra.get("ini") or 0.0))
                cambiadas += 1
            else:
                vistas.add(ruta_e)
                inis.setdefault(ruta_e, []).append(float(ini_e))
                aereas += es_dron
        if cambiadas:
            log("  plantilla: %d toma%s repetida%s o aérea%s de más cambiada%s por otra del evento." % (
                (cambiadas,) + (("", "", "", "") if cambiadas == 1 else ("s", "s", "s", "s"))))
    except Exception as ex:
        log("  plantilla: no se pudo quitar lo repetido (%s)" % ex)
    try:                                             # (26-nov) que cada hueco muestre lo que muestra la referencia
        parecidas = parecerse(plan, elegidas, huecos, momento_de, fps, rng)
        if parecidas:
            log("  plantilla: %d toma%s cambiada%s por otra que muestra lo mismo que la referencia (%s)." % (
                len(parecidas), "" if len(parecidas) == 1 else "s", "" if len(parecidas) == 1 else "s",
                "; ".join(parecidas[:4]) + ("…" if len(parecidas) > 4 else "")))
    except Exception as ex:
        log("  plantilla: no se pudo emparejar con la referencia (%s)" % ex)
    calcados = set()
    try:                                             # (30-nov) cada plano, el instante del evento que más se le parece
        # (8-dic noche, mejora 97) TRAILER_SIN_CALCAR=1: la prueba en seco al compilar no enciende el motor CLIP ni
        # usa la tarjeta (MEDIDO en BODA 6: calcar 73 de los 98 s); solo se usa en herramientas/probar_en_seco.py
        if os.environ.get("TRAILER_SIN_CALCAR", "").strip() != "1":
            calcados = calcar(plan, elegidas, huecos, fps, log, info)
    except Exception as ex:
        log("  plantilla: no se pudo calcar la referencia (%s)" % ex)
    # (30-nov) que planos son la MISMA escena que la referencia (su color se calca: armar, look_ref.escribir_lut_pares)
    elegir_tomas.calcados = {round(float(huecos[i]["ini"]), 2) for i in calcados if i < len(huecos)}
    try:                                             # (30-nov) que no se vea lo mismo varias veces seguidas (CLIP)
        n_var = variar(plan, elegidas, huecos, momento_de, fps, rng, calcados)
        if n_var:
            log("  plantilla: %d toma%s cambiada%s por otra que se ve distinta a las de al lado." % (
                n_var, "" if n_var == 1 else "s", "" if n_var == 1 else "s"))
    except Exception as ex:
        log("  plantilla: no se pudo variar por imagen (%s)" % ex)
    elegir_tomas.plan = plan                         # (2-dic) para la emoción de los lentos (_elegir_lentos)
    elegir_tomas.paso_calidad = g.get("PASO_CALIDAD", 0.5)
    try:                                             # (2-dic, «le falta más emoción») lo más emotivo de cada momento
        n_emo, e_antes, e_ahora = emocionar(plan, elegidas, huecos, momento_de, fps, rng, calcados)
        if n_emo:
            log("  plantilla: %d toma%s cambiada%s por otra más emotiva del mismo momento (emoción media %.2f → %.2f)."
                % (n_emo, "" if n_emo == 1 else "s", "" if n_emo == 1 else "s", e_antes, e_ahora))
    except Exception as ex:
        log("  plantilla: no se pudo buscar lo más emotivo (%s)" % ex)
    try:                                             # (2-dic, «pule el final») el último plano, de la festejada
        if _cierre_con_ella(plan, elegidas, huecos, momento_de, calcados):
            log("  plantilla: el último plano antes de la foto final es de la festejada.")
    except Exception as ex:
        log("  plantilla: no se pudo cerrar con la festejada (%s)" % ex)
    try:                                             # (5-dic) cada hueco se mueve como su plano de la referencia
        n_mov, p_antes, p_ahora = como_se_mueve(plan, elegidas, huecos, momento_de, info, calcados, log)
        elegir_tomas.movimiento = (p_antes, p_ahora)
        if p_antes is not None:
            log("  plantilla: movimiento de cámara como la referencia %.0f %% → %.0f %% (%d plano%s movido%s dentro "
                "de su toma)." % (100 * p_antes, 100 * p_ahora, n_mov, "" if n_mov == 1 else "s", "" if n_mov == 1 else "s"))
    except Exception as ex:
        log("  plantilla: sin repaso del movimiento de cámara (%s)" % ex)
    elegir_tomas.fotos = {}
    try:                                             # (1.9.10) 1 a 3 fotos del evento, solo si el evento trae fotos
        # (30-nov) calcada la referencia, las fotos son las que ELLA tiene (calcar.fotos), no 3 repartidas
        if vertical and fotos_intro_v:               # (mejora 2365) fotos SOLO en su intro, dibujada en vertical
            plan_f = g["Planificador"](fotos_intro_v, fps)
            elegir_tomas.fotos = _fotos_intro(plan_f, huecos, False)
        elif vertical:                               # (7-dic) plantilla vertical: ninguna foto (solo_vertical)
            elegir_tomas.fotos = {}
        elif info.get("automatico"):                 # (7-dic) automaticas.py: fotos SOLO en su intro (si la tiene)
            elegir_tomas.fotos = _fotos_intro(plan, huecos, bool(info.get("vertical", True)))
        else:
            elegir_tomas.fotos = dict(calcar.fotos) if len(calcados) >= 0.5 * len(huecos) else \
                _elegir_fotos(plan, elegidas, huecos, bool(info.get("vertical", True)))
        if elegir_tomas.fotos:
            log("  plantilla: %d foto%s del evento (%s)." % (
                len(elegir_tomas.fotos), "" if len(elegir_tomas.fotos) == 1 else "s",
                ", ".join(f.get("nombre") or "" for f in elegir_tomas.fotos.values())))
    except Exception as ex:
        log("  plantilla: sin fotos (%s)" % ex)
    if n_dron:
        log("  plantilla: %d toma%s aérea%s (abre el video%s)." % (
            n_dron, "" if n_dron == 1 else "s", "" if n_dron == 1 else "s",
            " y los cambios de momento" if n_dron > 1 else ""))
    try:                                             # (5-dic) cada corte de la referencia se VE: nunca la misma seguida
        n_seg = sin_seguidas(plan, elegidas, huecos, momento_de, fps, rng)
        if n_seg:
            log("  plantilla: %d planos cambiados para que no siga la misma toma tras un corte." % n_seg)
    except Exception as ex:
        log("  plantilla: sin repaso de tomas seguidas (%s)" % ex)
    try:
        n_tr = sin_mismo_tramo(elegidas, getattr(plan, "vids", None) or ())
        if n_tr:
            log("  plantilla: %d plano%s movido%s a otra parte de su toma (no se ve dos veces lo mismo)." % (
                n_tr, "" if n_tr == 1 else "s", "" if n_tr == 1 else "s"))
    except Exception as ex:
        log("  plantilla: sin repaso de tramos repetidos (%s)" % ex)
    try:                                             # (7-dic) los grupos posando, como mucho TOPE_POSADO_PL
        n_pos = menos_posado(plan, elegidas, huecos, momento_de, calcados)
        if n_pos:
            log("  plantilla: %d plano%s de grupos posando cambiado%s por otro de su momento (tope %d %%)." % (
                n_pos, "" if n_pos == 1 else "s", "" if n_pos == 1 else "s", round(100 * TOPE_POSADO_PL)))
    except Exception as ex:
        log("  plantilla: sin tope a lo posado (%s)" % ex)
    try:
        n_ord = en_orden_del_dia(elegidas, huecos, momento_de, calcados, plan)
        if n_ord:
            log("  plantilla: %d plano%s puesto%s en el orden del día (maquillaje > ceremonia > fiesta)." % (
                n_ord, "" if n_ord == 1 else "s", "" if n_ord == 1 else "s"))
    except Exception as ex:
        log("  plantilla: sin repaso del orden del día (%s)" % ex)
    if info.get("automatico") and not vertical and _mejora_n(2658):
        try:                                         # (23-dic) lo bueno que aún no sale, antes que repetir
            n_ns = lo_que_no_salio(plan, elegidas, momento_de, getattr(elegir_tomas, "fotos", None) or (), set(calcados),
                                   vertical, max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)))
            if n_ns:
                log("  plantilla: %d toma%s buena%s que no salía%s entra%s en lugar de una que ya se repetía." % (
                    n_ns, "" if n_ns == 1 else "s", "" if n_ns == 1 else "s", "" if n_ns == 1 else "n",
                    "" if n_ns == 1 else "n"))
        except Exception as ex:
            log("  plantilla: sin buscar las tomas que no salían (%s)" % ex)
    if info.get("automatico"):                       # (7-dic) las automáticas, en orden cronológico ENTERAS
        try:
            # (la que entra en vez de un trozo repetido, de un tramo bueno: no solo el mínimo para entrar, 0,20)
            n_cr = en_orden_cronologico(elegidas, huecos, tipo_evento, plan,
                                        max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)))
            log("  plantilla: en orden cronológico (lo que pasó el día, en orden: %d plano%s movido%s; los cortes, "
                "al golpe de la música; %d plano%s sin los novios / la festejada cambiado%s)." % (
                    n_cr, "" if n_cr == 1 else "s", "" if n_cr == 1 else "s", en_orden_cronologico.sueltos,
                    "" if en_orden_cronologico.sueltos == 1 else "s", "" if en_orden_cronologico.sueltos == 1 else "s"))
        except Exception as ex:
            log("  plantilla: sin orden cronológico (%s)" % ex)
        # (8-dic, la persona: «mejorar el ritmo, la música, los títulos y el orden de la historia») con lo que la IA
        # grande dice de cada toma de principio a fin (ia['detalle']): pulido_ia. Todo a su hora: el orden no se rompe
        try:
            import pulido_ia
            piso_p = max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2))
            n_fu = pulido_ia.momentos_fuertes(plan, elegidas, huecos, piso_p)
            if n_fu:
                log("  plantilla: %d plano%s plano%s cambiado%s por lo que más emociona de su momento (IA: 4-5 de 5), "
                    "a su hora." % (n_fu, "" if n_fu == 1 else "s", "" if n_fu == 1 else "s", "" if n_fu == 1 else "s"))
            fases_n = pulido_ia.fases_completas(plan, elegidas, huecos, piso_p)
            if fases_n:
                log("  plantilla: entra una toma de %s (esa parte del día no salía)." % ", ".join(fases_n))
            n_co = pulido_ia.cortes_a_la_toma(plan, elegidas, huecos, info, piso_p)
            if n_co:
                info["planos"] = list(huecos)        # armar usa info["planos"] con elegidas
                log("  plantilla: %d corte%s corrido%s a otro compás: el plano largo, para la toma que lo pide (cámara "
                    "que se mueve, emoción); el corto, para la quieta o el detalle." % (
                        n_co, "" if n_co == 1 else "s", "" if n_co == 1 else "s"))
        except Exception as ex:
            log("  plantilla: sin el pulido con la IA grande (%s)" % ex)
    elegidas = _orden_a_mano(elegidas, huecos, info["nombre"], log)
    if info.get("automatico"):                       # (7-dic) la misma toma en dos planos seguidos: uno solo
        try:
            n_un = unir_corridas(elegidas, huecos, momento_de, elegir_tomas.fotos)
            if n_un:
                info["planos"] = list(huecos)        # armar usa info["planos"] con elegidas (como replanear)
                log("  plantilla: %d corte%s dentro de la misma toma quitado%s: van en un plano más largo (%d "
                    "planos)." % (n_un, "" if n_un == 1 else "s", "" if n_un == 1 else "s", len(huecos)))
        except Exception as ex:
            n_un = 0
            log("  plantilla: sin unir las tomas corridas (%s)" % ex)
        # (VISTO en la prueba en seco de AUTOMATICO 3, boda del 27-nov: 15 cortes para 13 tomas que entraron en orden;
        # el pastel V031 quedó en UN plano de 10,6 s, tres trozos unidos) si hubo que unir, se planea otra vez (una
        # sola) con tantos cortes como tomas distintas entraron: los planos se reparten al golpe fuerte de la canción
        if n_un and info.get("ritmo") and not info.get("_replaneada") and planos_antes:
            try:
                import automaticas
                info2 = dict(info, planos=planos_antes, _replaneada=True, _de_la_cancion=de_la_cancion)
                nuevos = automaticas.replanear(info2, len(huecos))
                if nuevos and len(nuevos) < len(planos_antes):
                    info2["planos"] = nuevos
                    log("  plantilla: otra vez, con %d cortes al golpe fuerte (las tomas que de verdad entran)." %
                        (len(nuevos) - 1))
                    # (23-dic, VISTO en seco con el XV 19-dic) las fotos de este intento no salieron: vuelven a estar
                    # libres (la intro se quedaba con las segundas mejores)
                    _VARIEDAD["fotos"], _VARIEDAD["intros"] = intro_antes
                    r = elegir_tomas(analisis, info2, tipo_evento, log, con_g)
                    info["planos"] = info2["planos"]
                    return r
            except Exception as ex:
                log("  plantilla: sin volver a planear (%s)" % ex)
    if info.get("automatico") and info.get("ritmo"):  # (9-dic) ya con los cortes definitivos: ningún plano eterno
        try:
            n_iv = intercalar_largos(plan, elegidas, huecos, info, momento_de, elegir_tomas.fotos,
                                     float(g.get("UMBRAL_PLANO", 0.2) or 0.2))
            if n_iv:
                info["planos"] = list(huecos)
                log("  plantilla: %d plano%s de más de %d s con un corte de ida y vuelta a otra toma de su momento, al "
                    "compás de la canción (%d planos)." % (n_iv, "" if n_iv == 1 else "s", int(LARGO_MAX_S), len(huecos)))
            n_ql = getattr(intercalar_largos, "quedan", 0)
            if n_ql:
                log("  plantilla: %d plano%s sigue%s largo%s: no hay otra toma buena de ese momento con que cortarlo "
                    "(con más tomas del evento, más cortes)." % (n_ql, "" if n_ql == 1 else "s", "" if n_ql == 1 else "n",
                                                                 "" if n_ql == 1 else "s"))
        except Exception as ex:
            log("  plantilla: sin los cortes de ida y vuelta (%s)" % ex)
        try:                                         # (2018) con los cortes definitivos: cada frase remata arriba
            import pulido_ia
            n_ar = pulido_ia.frases_terminan_arriba(plan, elegidas, huecos, info,
                                                    max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)))
            if n_ar:
                log("  plantilla: %d frase%s de la canción remata%s con su plano que más emociona." % (
                    n_ar, "" if n_ar == 1 else "s", "" if n_ar == 1 else "n"))
        except Exception as ex:
            log("  plantilla: sin rematar las frases (%s)" % ex)
        try:                                         # (2034) cada plano con la energía que pide su parte de la canción
            import pulido_ia
            n_en, n_eo = pulido_ia.energia_al_compas(plan, elegidas, huecos, info,
                                                     max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)))
            if n_en or n_eo:
                log("  plantilla: al compás de la canción: %d plano%s con el tramo de su toma que se mueve como la "
                    "música (fuerte: movimiento, vals, aplausos; suave: lo quieto) y %d con otra toma de su momento, a "
                    "su hora." % (n_en, "" if n_en == 1 else "s", n_eo))
        except Exception as ex:
            log("  plantilla: sin la energía al compás (%s)" % ex)
    try:                                             # (14-dic) la regla: una toma, en 2 sitios como mucho
        n_dm = sin_tomas_de_mas(plan, elegidas, momento_de, getattr(elegir_tomas, "fotos", None) or (), calcados,
                                bool(info.get("automatico")), bool(info.get("vertical")))
        if n_dm:
            log("  plantilla: %d plano%s de una toma que salía en más de %d sitios cambiado%s por otra de su momento." % (
                n_dm, "" if n_dm == 1 else "s", USOS_TOMA, "" if n_dm == 1 else "s"))
        if getattr(sin_tomas_de_mas, "quedan", 0):
            log("  plantilla: %d toma%s sigue%s en más de %d sitios: no hay otra buena de ese momento (falta "
                "material)." % (sin_tomas_de_mas.quedan, "" if sin_tomas_de_mas.quedan == 1 else "s",
                                "" if sin_tomas_de_mas.quedan == 1 else "n", USOS_TOMA))
    except Exception as ex:
        log("  plantilla: sin revisar las tomas de más (%s)" % ex)
    del_avance = set()
    if _mejora_2306() and info.get("automatico"):   # (16-dic) el inicio: un poco de cada momento del día
        try:
            if partir_avance(elegidas, huecos, momento_de, info, getattr(elegir_tomas, "fotos", None) or (), bool(info.get("vertical"))):
                info["planos"] = list(huecos)
            cambio_av = avance_de_todo(plan, elegidas, huecos, info, getattr(elegir_tomas, "fotos", None) or (),
                                       calcados, bool(info.get("vertical")),
                                       max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)))
            del_avance = set(getattr(avance_de_todo, "ultimo", []) or [])
            if del_avance:
                log("  plantilla: el inicio es un avance del día (%d planos: %s; %d cambiados)." % (
                    len(del_avance), " > ".join(m.lower() for m in getattr(avance_de_todo, "momentos", [])),
                    len(cambio_av)))
        except Exception as ex:
            log("  plantilla: sin el avance del inicio (%s)" % ex)
    if _mejora_2305():                               # (16-dic) ni dos seguidos desde el mismo sitio (CLIP o DINOv2)
        try:
            n_ms = sin_mismo_sitio_seguido(plan, elegidas, momento_de, getattr(elegir_tomas, "fotos", None) or (),
                                           set(calcados) | del_avance, bool(info.get("automatico")),
                                           bool(info.get("vertical")),
                                           max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)))
            if n_ms:
                log("  plantilla: %d plano%s que se veía%s desde el mismo sitio que el de al lado cambiado%s por otra "
                    "toma de su momento." % (n_ms, "" if n_ms == 1 else "s", "" if n_ms == 1 else "n",
                                             "" if n_ms == 1 else "s"))
            if getattr(sin_mismo_sitio_seguido, "quedan", 0):
                log("  plantilla: %d par%s seguido%s desde el mismo sitio se queda%s: no hay otra toma buena de ese "
                    "momento a esa hora." % (sin_mismo_sitio_seguido.quedan,
                                             "" if sin_mismo_sitio_seguido.quedan == 1 else "es",
                                             "" if sin_mismo_sitio_seguido.quedan == 1 else "s",
                                             "" if sin_mismo_sitio_seguido.quedan == 1 else "n"))
        except Exception as ex:
            log("  plantilla: sin revisar los planos desde el mismo sitio (%s)" % ex)
    try:
        n_mv, n_bo = sin_trozo_repetido(plan, elegidas, getattr(elegir_tomas, "fotos", None) or ())
        if n_mv:
            log("  plantilla: %d plano%s enseñaba%s un trozo de su toma que ya había salido: va%s a otra parte buena "
                "de ella." % (n_mv, "" if n_mv == 1 else "s", "" if n_mv == 1 else "n", "" if n_mv == 1 else "n"))
        if n_bo:
            log("  plantilla: %d plano%s se metía%s en lo que se ve mal de su toma (el arranque, el final, al piso): "
                "corrido%s a su parte buena." % (n_bo, "" if n_bo == 1 else "s", "" if n_bo == 1 else "n",
                                                  "" if n_bo == 1 else "s"))
    except Exception as ex:
        log("  plantilla: sin revisar los trozos repetidos (%s)" % ex)
    if _mejora_2308():                               # (16-dic) ningún plano en lo que se ve mal de su toma
        try:
            n_tc, n_tm = sin_tramo_malo(plan, elegidas, momento_de, getattr(elegir_tomas, "fotos", None) or (),
                                        set(calcados), bool(info.get("automatico")), bool(info.get("vertical")),
                                        max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)))
            if n_tc or n_tm or getattr(sin_tramo_malo, "quedan", 0):
                log("  plantilla: planos en lo que se ve mal de su toma (movida, al piso, desenfocada): %d corrido%s a "
                    "su parte buena, %d cambiado%s por otra toma de su momento, %d se queda%s (no hay otra)." % (
                        n_tc, "" if n_tc == 1 else "s", n_tm, "" if n_tm == 1 else "s", sin_tramo_malo.quedan,
                        "" if sin_tramo_malo.quedan == 1 else "n"))
        except Exception as ex:
            log("  plantilla: sin revisar los planos en lo malo (%s)" % ex)
    if _mejora_2307():                               # (16-dic) no el mismo tema (vestido, anillos) una y otra vez
        try:
            n_te = sin_mismo_tema(plan, elegidas, momento_de, getattr(elegir_tomas, "fotos", None) or (),
                                  set(calcados) | del_avance, bool(info.get("automatico")), bool(info.get("vertical")),
                                  max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)))
            if n_te or getattr(sin_mismo_tema, "quedan", 0):
                log("  plantilla: %d plano%s del mismo tema que los de al lado (otra toma del vestido, de los anillos...) "
                    "cambiado%s por otra toma de su momento; %d se queda%s (no hay otra)." % (
                        n_te, "" if n_te == 1 else "s", "" if n_te == 1 else "s", sin_mismo_tema.quedan,
                        "" if sin_mismo_tema.quedan == 1 else "n"))
        except Exception as ex:
            log("  plantilla: sin revisar el mismo tema (%s)" % ex)
    el_juez_repasa.del_mosaico = el_juez_repasa.de_la_fiesta = ()
    n_mo = None
    if vertical and info.get("automatico") and info.get("ritmo") and _mejora_n(2652):
        try:                                         # (23-dic) pocas tomas verticales: lo bueno, troceado y alternado
            import mosaico
            fr_mo = None
            if _mejora_n(2690):                      # si lo limpio no llena la canción, manda lo que ve el juez
                import juez_plan
                fr_mo = juez_plan._Fresco(log, not (con_g or os.environ.get("TRAILER_JUEZ_CUADROS") == "1"))
                fr_mo.se_ve(True, analisis.get("items") or (), tipo_evento)
            try:
                n_mo = mosaico.aplicar(plan, elegidas, huecos, momento_de, de_la_cancion,
                                       getattr(elegir_tomas, "fotos", None) or (), solo_vertical, _festejada,
                                       [t_[:3] for t_ in _VARIEDAD["tomas"]], _gente, _golpes_de(info["ritmo"]), fr_mo)
            finally:
                if fr_mo is not None:
                    fr_mo.cerrar()
            if n_mo:
                info["planos"] = list(huecos)
                log("  plantilla: pocas tomas verticales (%d): en vez de %d planos largos, %d, alternando los trozos "
                    "buenos de cada una donde corta la canción." % (n_mo[2], n_mo[0], n_mo[1]))
                if mosaico.aplicar.nivel:
                    log("  plantilla: lo limpio no llenaba la canción: entra también %s." %
                        mosaico.NIVELES[mosaico.aplicar.nivel])
                    el_juez_repasa.del_mosaico = set(mosaico.aplicar.bien)
        except Exception as ex:
            log("  plantilla: sin alternar las pocas tomas verticales (%s)" % ex)
    rp = None
    if info.get("automatico") and info.get("ritmo") and not n_mo and _mejora_n(2795):
        try:                                         # (23-dic) el video ENTERO a la vez: ninguna escena se lo come
            import sys
            import reparto
            de_rp = dict(ar=sys.modules[__name__], plan=plan, elegidas=elegidas, huecos=huecos, momento_de=momento_de,
                         fotos=getattr(elegir_tomas, "fotos", None) or (), avance=del_avance, vertical=vertical, info=info)
            rp = reparto.aplicar(**de_rp)
            if rp:
                info["planos"] = list(huecos)
                log("  plantilla: repartido por las escenas del día: %s." % rp)
        except Exception as ex:
            log("  plantilla: sin repartir por escenas (%s)" % ex)
    if _mejora_n(2524):                              # (22-dic) el juez: segunda revisión con los planos definitivos
        try:
            # (2527) los motores del juez (la IA grande, CLIP, ffmpeg) solo en el armado de verdad (armar: con_g); en
            # los planes que no se arman (la ventana, el previo, las estructuras), lo medido y su memoria
            el_juez_repasa.motores = bool(con_g) or os.environ.get("TRAILER_JUEZ_CUADROS") == "1"
            # (22-dic, 2608; MEDIDO) las tomas del evento y qué es, los mismos con los que mide el armado: sin eso, en una
            # boda el juez buscaba a «la quinceañera» y la franja que miraba no era la que después se ponía
            el_juez_repasa.evento = (analisis.get("items") or (), tipo_evento)
            _ojo_del_plan(plan, log, bool(info.get("vertical")))     # (mejora 2553) y para los lentos y el final
            rj = el_juez_repasa(plan, elegidas, momento_de, getattr(elegir_tomas, "fotos", None) or (),
                                set(calcados), bool(info.get("automatico")), bool(info.get("vertical")),
                                max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)), log)
            if rp and rj["malos"]:               # (2795) lo que cambió el juez, repartido otra vez con lo que ya vio
                try:
                    rj = reparto.tras_el_juez(rj, lambda: el_juez_repasa(
                        plan, elegidas, momento_de, getattr(elegir_tomas, "fotos", None) or (), set(calcados),
                        bool(info.get("automatico")), bool(info.get("vertical")),
                        max(0.5, float(g.get("UMBRAL_PLANO", 0.2) or 0.2)), log), **de_rp)
                except Exception as ex:
                    log("  plantilla: el reparto, como lo dejó el juez (%s)" % ex)
                info["planos"] = list(huecos)
            elegir_tomas.juez = rj
            if rj["malos"]:
                log("  plantilla: el juez (segunda revisión antes de armar) vio %d plano%s malo%s de %d (%s; %d "
                    "barrido%s en cuadros frescos%s): %d a otro trozo de su toma, %d a otra toma de su momento, %d "
                    "tapado%s con el plano de al lado, que dura más; %d se queda%s (no hay con qué)." % (
                        rj["malos"], "" if rj["malos"] == 1 else "s", "" if rj["malos"] == 1 else "s", rj["vistos"],
                        ", ".join("%s %d" % mc for mc in rj["motivos"].most_common(3)), rj["barridos"],
                        "" if rj["barridos"] == 1 else "s",
                        "; la IA grande miró %d" % rj["grande"] if rj.get("grande") else "",
                        rj["trozo"], rj["toma"], rj["sigue"],
                        "" if rj["sigue"] == 1 else "s", rj["quedan"], "" if rj["quedan"] == 1 else "n"))
                if rj.get("lejos") or rj.get("menos"):
                    log("  plantilla: de esos recambios, %d son un trozo LEJANO de su misma toma y %d el trozo menos "
                        "malo (el juez de cuadros lo deja en la raya por algo leve) de un plano malo sin vuelta." % (
                            rj.get("lejos", 0), rj.get("menos", 0)))
        except Exception as ex:
            log("  plantilla: sin la segunda revisión del juez (%s)" % ex)
    if info.get("automatico") and info.get("ritmo") and not vertical:
        try:                                         # (2032) con los planos definitivos: una frase en blanco y negro
            import pulido_ia
            bn_f = pulido_ia.frase_en_blanco_y_negro(plan, elegidas, huecos, info)
            if bn_f:
                info["planos"] = list(huecos)
                log("  plantilla: en blanco y negro %s (la parte más suave de la canción, con lo que más emociona)." %
                    " y ".join("%d-%d s" % (a, b) for a, b in bn_f))
        except Exception as ex:
            log("  plantilla: sin el blanco y negro (%s)" % ex)
    try:                                             # (mejora 2395) el cierre de las automáticas: lo más bonito
        v_fin = _final_bonito(plan, elegidas, huecos)
        if v_fin is not None:
            log("  plantilla: el último plano es lo más bonito de la fiesta (%s)." % (
                v_fin.get("nombre") or os.path.basename(v_fin.get("ruta") or ""))[:150])
    except Exception as ex:
        log("  plantilla: el último plano sin revisar (%s)" % ex)
    elegir_tomas.revisar = []
    if _mejora_n(2815) and plan is not None and info.get("solo") != "dron":    # (23-dic) y la última mirada, de corrido
        try:
            import revisar_plan
            elegir_tomas.revisar = revisar_plan.revisar_plantilla(
                plan, elegidas, huecos, momento_de, getattr(elegir_tomas, "fotos", None) or (),
                set(calcados) | del_avance | {k for k, h in enumerate(huecos) if h.get("fiesta")},     # (3104) la fiesta ya va compuesta entera
                vertical, analisis.get("items") or (), tipo_evento, solo_vertical if vertical else None, log)
        except Exception as ex:
            log("  plantilla: sin mirar el plan entero de corrido (%s)" % ex)
    if info.get("automatico") and info.get("solo") != "dron" and plan is not None and _mejora_n(3105):
        try:                                         # (27-dic) de la bata al vestido, nunca al revés
            import reparto
            n_po = reparto.preparativos_en_orden(__import__("sys").modules[__name__], plan, elegidas, huecos,
                                                 set(getattr(elegir_tomas, "fotos", None) or ()) | set(calcados) | del_avance, vertical)
            if n_po:
                log("  plantilla: %d cambio%s de sitio entre los planos de los preparativos: ella, de la bata al vestido." % (n_po, "" if n_po == 1 else "s"))
        except Exception as ex:
            log("  plantilla: los preparativos, como estaban (%s)" % ex)
    for it_e, ini_e, dur_e in elegidas:                 # (1.8.7) para que las siguientes plantillas usen otras
        if it_e.get("ruta"):
            try:
                h_e = plan.huella(it_e, ini_e + dur_e / 2.0) if it_e.get("vista") else None
            except Exception:
                h_e = None
            _VARIEDAD["tomas"].append((it_e["ruta"], ini_e, ini_e + dur_e, h_e))
    final = None
    for ver, _tpl, _intro, zz in sorted(g.get("PLANES") or [], key=lambda x: -x[0].get("seg", 0)):
        if zz and zz[-1][3]:                         # el final de siempre: la mejor foto de la persona (o su plano)
            final = dict(zz[-1][3][-1])              # (8-dic) copia: el plan previo se comparte entre plantillas
            break
    if vertical and final is not None and not solo_vertical(final.get("item") or {}):
        # (7-dic) en una vertical el final con logo tampoco es foto ni toma horizontal: un tramo vertical de la fiesta
        largo_f = float(info.get("dur") or 0.0) - (float(huecos[-1].get("fin") or 0.0) if huecos else 0.0)
        final = _final_vertical(plan, elegidas, largo_f)
    log("  plantilla: %d huecos, %d con un tramo bueno de su largo (%d tomas distintas): %s." % (
        len(huecos), len(elegidas), len({e[0].get("nombre") for e in elegidas}),
        " · ".join("%s %d" % (m.lower(), momento_de.count(m)) for m in zonas)))
    anotar_usos(info, huecos, elegidas)
    if con_g:
        return elegidas, final, g
    return elegidas, final


def _ventana_ordenada(t0, t1):
    """(18-dic, VISTO en seco con la boda 6-dic, Horizontal 1: la 088 seguía en 3 sitios, 1 par desde el mismo sitio y 32
    planos del mismo tema «se quedan (no hay otra)») La hora del plano de antes y la del de después, de menor a mayor:
    en el tramo final de fiesta (al ritmo, no a la hora) el de antes se grabó 47 min DESPUÉS que el de después y la
    ventana [antes, después] salía vacía —ninguna toma cabía y los repasos se rendían sin buscar—."""
    if t0 is not None and t1 is not None and t0 > t1:
        return t1, t0
    return t0, t1


def sin_tomas_de_mas(plan, elegidas, momento_de, fotos=(), fijos=(), cronologico=False, vertical=False, piso=0.5):
    """(14-dic, la persona: «sigue puliendo»; regla «sin repetir: 2 usos por toma»; VISTO en seco en HORIZONTAL 3 de
    la boda 14-nov: la 071 de la fiesta en 3 sitios desde la primera elección —tras elegir, plan.zona ya no da nada y
    el cambio de repetidas se rinde— con 86 videos para 74 huecos) Tras todos los pasos de elegir_tomas: la toma que
    sale en más de USOS_TOMA sitios cede sus planos sueltos de menos calidad (nunca el cierre, uno calcado de la
    referencia ni medio A-apoyo-A) a la mejor parte buena (Planificador.utiles, puntaje ≥ piso, lejos de lo ya visto)
    de otra toma de su momento que sale menos de USOS_TOMA veces y no es la de al lado; en las automáticas (en orden
    cronológico), solo una grabada entre el plano de antes y el de después. Si no hay, se queda (falta material:
    sin_tomas_de_mas.quedan). Cambia elegidas en su sitio y devuelve cuántos cambió."""
    sin_tomas_de_mas.quedan = 0
    if plan is None or not hasattr(plan, "puntaje"):
        return 0
    piezas = piezas_por_toma(elegidas, fotos)
    vistos = {r: [(float(elegidas[i][1] or 0.0), float(elegidas[i][1] or 0.0) + float(elegidas[i][2] or 0.0))
                  for pz in pzs for i in pz] for r, pzs in piezas.items()}
    ultimo = len(elegidas) - 1
    n = 0

    def calidad(i):
        try:
            return float(plan.puntaje(elegidas[i][0], float(elegidas[i][1] or 0.0), float(elegidas[i][2] or 0.0)))
        except Exception:
            return 0.0

    def hora_vecina(i, paso):
        j = i + paso
        while 0 <= j < len(elegidas):
            if j not in fotos and (elegidas[j][0] or {}).get("tipo") == "video":
                return _instante(elegidas[j][0], elegidas[j][1])
            j += paso
        return None

    for ruta in [r for r, pzs in piezas.items() if len(pzs) > USOS_TOMA]:
        sueltos = [pz[0] for pz in piezas[ruta] if len(pz) == 1 and pz[0] != ultimo and pz[0] not in fijos]
        sobran = len(piezas[ruta]) - USOS_TOMA
        # (18-dic, VISTO en seco con la boda 6-dic: la 088 en los planos 60, 64 y 67 —el 67, el cierre—; solo se probaba
        # el 60, el de menos calidad, y sin sustituta se rendía) si el peor no tiene con qué cambiarse, el siguiente
        for i in sorted(sueltos, key=calidad):
            if sobran <= 0:
                break
            it, ini, dur = elegidas[i]
            dur = float(dur or 0.0)
            m = momento_de[i] if i < len(momento_de) and momento_de[i] else it.get("momento")
            al_lado = {(elegidas[j][0] or {}).get("ruta") for j in (i - 1, i + 1) if 0 <= j < len(elegidas)}
            t0, t1 = _ventana_ordenada(*((hora_vecina(i, -1), hora_vecina(i, 1)) if cronologico else (None, None)))
            mejor = None
            # (18-dic, VISTO en la XV 13-dic: la Horizontal 1 —TRAILER PLANTILLA 4— con «1 toma sigue en más de 2 sitios:
            # no hay otra buena de ese momento») en las automáticas la que entra ya va grabada entre el plano de antes y
            # el de después: si ninguna de su momento cabe, una de otro momento a esa hora (el borde ceremonia/fiesta)
            pasadas = [(0.0, True)]
            if cronologico and (t0 is not None or t1 is not None):     # (18-dic) y a su hora, de otro momento; luego
                pasadas += ([(0.0, False)] if m else []) + [(MISMO_SITIO_HOLGURA_S, True)]   # hasta 5 min fuera
            for holgura, con_momento in pasadas:
                if mejor is not None:
                    break
                for v in getattr(plan, "vids", None) or []:
                    r = v.get("ruta")
                    if not r or r == ruta or r in al_lado or v.get("tipo") != "video" or v.get("descartar") \
                            or v.get("ladeada") or len(piezas.get(r, [])) >= USOS_TOMA or (vertical and not solo_vertical(v)):
                        continue
                    if con_momento and m and not (v.get("momento") == m
                                                  or any(mm == m for _a, _b, mm in v.get("tramos") or [])):
                        continue
                    try:
                        buenos = plan.utiles(v, [m] if (m and con_momento) else None)
                    except Exception:
                        continue
                    lejos = [(a - INTERCALAR_LEJOS_S, b + INTERCALAR_LEJOS_S) for a, b in vistos.get(r, [])]
                    for a_u, b_u in restar_tramos(buenos, lejos):
                        x = float(a_u)
                        while x + dur <= float(b_u) + 1e-6:
                            h = _instante(v, x) if cronologico else None
                            if not cronologico or (h is not None and (t0 is None or h >= t0 - holgura)
                                                   and (t1 is None or h <= t1 + holgura)):
                                try:
                                    sc = float(plan.puntaje(v, x, dur))
                                except Exception:
                                    sc = 0.0
                                sc -= 0.08 * len(piezas.get(r, []))          # primero las que menos se ven
                                if sc >= piso - 0.08 * USOS_TOMA and (mejor is None or sc > mejor[0]):
                                    mejor = (sc, v, x)
                            x += 0.5
            if mejor is None:
                continue
            _sc, v, x = mejor
            elegidas[i] = (v, round(x, 3), elegidas[i][2])
            piezas[ruta] = [pz for pz in piezas[ruta] if pz != [i]]
            piezas.setdefault(v["ruta"], []).append([i])
            vistos.setdefault(v["ruta"], []).append((x, x + dur))
            n += 1
            sobran -= 1
        if len(piezas[ruta]) > USOS_TOMA:
            sin_tomas_de_mas.quedan += 1
    return n


MISMO_SITIO_HOLGURA_S = 300.0   # (mejora 2305) la toma que entra puede ser de hasta 5 min antes/después de sus vecinos


def sin_mismo_sitio_seguido(plan, elegidas, momento_de, fotos=(), fijos=(), cronologico=False, vertical=False,
                            piso=0.5):
    """(16-dic, mejora 2305; la persona: «sí, conéctalo», DINOv2 a las plantillas. MEDIDO en seco con la boda 14-nov:
    variar deja 0 pares seguidos que se ven igual, pero en las automáticas en_orden_cronologico los vuelve a juntar —el
    peinado desde tres tomas seguidas, la caja de los anillos dos veces, los novios sentados—: Plantilla 4 de 0 a 5,
    Plantilla 5 de 0 a 3 y con intercalar_largos 6) Tras todos los pasos: dos planos seguidos de tomas DISTINTAS que se
    ven igual (CLIP >= VARIEDAD_CLIP) o desde el mismo sitio (DINOv2 >= DINO_MISMO, mejora 2304) -> el segundo (si no se
    puede, el primero) pasa a la mejor parte buena (Planificador.utiles, puntaje >= piso, lejos de lo ya visto) de otra
    toma de su momento que sale menos de USOS_TOMA veces, no es la de al lado y no se ve igual a ninguno de los dos de
    al lado; en las automáticas, grabada entre el plano de antes y el de después (el orden del día no se rompe) y, si no
    hay, hasta MISMO_SITIO_HOLGURA_S fuera. Nunca el cierre, uno calcado ni medio A-apoyo-A (el apoyo ya se elige sin el
    mismo sitio en intercalar_largos). Si no hay, se queda (sin_mismo_sitio_seguido.quedan). MEDIDO en seco (pares
    seguidos que se ven igual o desde el mismo sitio, sin -> con): Plantilla 2 2 -> 0, Plantilla 4 9 -> 2, Plantilla 5
    7 -> 1; vueltas atrás de más de 1 h, las mismas (con 2 min de holgura la 4 quedaba en 6). Devuelve cuántos cambió."""
    sin_mismo_sitio_seguido.quedan = 0
    if plan is None or not hasattr(plan, "puntaje") or not hasattr(plan, "clip_en"):
        return 0
    piezas = piezas_por_toma(elegidas, fotos)
    vistos = {r: [(float(elegidas[i][1] or 0.0), float(elegidas[i][1] or 0.0) + float(elegidas[i][2] or 0.0))
                  for pz in pzs for i in pz] for r, pzs in piezas.items()}
    sueltos = {pz[0] for pzs in piezas.values() for pz in pzs if len(pz) == 1}
    ultimo = len(elegidas) - 1

    def huella(i):
        it = elegidas[i][0] or {}
        if not it.get("ruta"):
            return None, None
        t = 0.0 if it.get("tipo") == "foto" else float(elegidas[i][1] or 0.0) + float(elegidas[i][2] or 0.0) / 2.0
        return _huellas_en(plan, it, t)

    def ruta_de(i):
        return (elegidas[i][0] or {}).get("ruta")

    def iguales(i, j):
        return ruta_de(i) and ruta_de(j) and ruta_de(i) != ruta_de(j) and _repite(huella(i), [huella(j)])

    def hora_vecina(i, paso):
        j = i + paso
        while 0 <= j < len(elegidas):
            if j not in fotos and (elegidas[j][0] or {}).get("tipo") == "video":
                return _instante(elegidas[j][0], elegidas[j][1])
            j += paso
        return None

    def movible(i):
        it = elegidas[i][0] or {}
        return i != ultimo and i not in fijos and i not in fotos and i in sueltos and it.get("tipo") == "video"

    def cambiar(i, holgura=0.0, con_momento=True):
        it, ini, dur = elegidas[i]
        dur = float(dur or 0.0)
        ruta = it.get("ruta")
        m = momento_de[i] if i < len(momento_de) and momento_de[i] else it.get("momento")
        lados = [j for j in (i - 1, i + 1) if 0 <= j < len(elegidas)]
        al_lado = {ruta_de(j) for j in lados}
        h_lados = [huella(j) for j in lados]
        t0, t1 = _ventana_ordenada(*((hora_vecina(i, -1), hora_vecina(i, 1)) if cronologico else (None, None)))
        mejor = None
        for v in getattr(plan, "vids", None) or []:
            r = v.get("ruta")
            if not r or r == ruta or r in al_lado or v.get("tipo") != "video" or v.get("descartar") \
                    or v.get("ladeada") or len(piezas.get(r, [])) >= USOS_TOMA or (vertical and not solo_vertical(v)):
                continue
            if con_momento and m and not (v.get("momento") == m
                                          or any(mm == m for _a, _b, mm in v.get("tramos") or [])):
                continue
            try:
                buenos = plan.utiles(v, [m] if (m and con_momento) else None)
            except Exception:
                continue
            lejos = [(a - INTERCALAR_LEJOS_S, b + INTERCALAR_LEJOS_S) for a, b in vistos.get(r, [])]
            for a_u, b_u in restar_tramos(buenos, lejos):
                x = float(a_u)
                while x + dur <= float(b_u) + 1e-6:
                    cand, x = x, x + 0.5
                    if cronologico:
                        h = _instante(v, cand)
                        if h is None or (t0 is not None and h < t0 - holgura) or (t1 is not None and h > t1 + holgura):
                            continue
                    try:
                        sc = float(plan.puntaje(v, cand, dur)) - 0.08 * len(piezas.get(r, []))
                    except Exception:
                        continue
                    if sc < piso - 0.08 * USOS_TOMA or (mejor is not None and sc <= mejor[0]):
                        continue
                    if _repite(_huellas_en(plan, v, cand + dur / 2.0), h_lados):
                        continue
                    mejor = (sc, v, cand)
        if mejor is None:
            return False
        _sc, v, x = mejor
        piezas[ruta] = [pz for pz in piezas.get(ruta, []) if pz != [i]]
        piezas.setdefault(v["ruta"], []).append([i])
        vistos.setdefault(v["ruta"], []).append((x, x + dur))
        elegidas[i] = (v, round(x, 3), elegidas[i][2])
        sueltos.add(i)
        return True

    n = 0
    for k in range(1, len(elegidas)):
        if not iguales(k - 1, k):
            continue
        # primero entre la hora de antes y la de después; si no hay, hasta MISMO_SITIO_HOLGURA_S fuera (en el mismo rato
        # del día no se nota; un salto desde el mismo sitio, sí)
        # (18-dic) y en las automáticas, a su hora aunque sea de otro momento (VISTO en la boda 6-dic: «2 pares seguidos
        # desde el mismo sitio se quedan: no hay otra toma buena de ese momento a esa hora»)
        intentos = [(0.0, True), (MISMO_SITIO_HOLGURA_S, True)] + ([(0.0, False)] if cronologico else [])
        if any(movible(j) and cambiar(j, hg, cm) for hg, cm in intentos for j in (k, k - 1)):
            n += 1
        else:
            sin_mismo_sitio_seguido.quedan += 1
    return n


AVANCE_PARTE = 0.09             # (mejora 2306) el avance dura esta parte de la plantilla...
AVANCE_MIN_S, AVANCE_MAX_S = 5.0, 16.0      # ... entre esto (s)...
AVANCE_PLANOS = (3, 8)          # ... y entre estos planos
AVANCE_EMO = 1.0                # lo que pesa la emoción del tramo (0 a ~3,5) junto al puntaje (0-1) al elegir
AVANCE_MISMA_CLAVE = 0.6        # lo que baja un tramo con el mismo momento clave (anillos, vals...) que otro del avance
AVANCE_PLANO_MAX_S = 6.5        # el avance acaba antes de un plano más largo que esto
AVANCE_DESDE_S = 40.0           # (2874) un video más corto que esto, sin avance (VISTO en el AUTOMATICO 2 de la boda 62: 10 de sus 24 s, y
#                                 la salida de la iglesia y el novio con el pastel, antes del maquillaje, parecían un desorden)


AVANCE_MISMA_ESCENA = 1.2       # (27-dic, mejora 3105; VISTO: de siete planos del avance, dos del ramo) otro plano de una escena que ya sale en el avance
AVANCE_ENTRADA = 0.8            # …y la entrada a la recepción se guarda para el golpe donde entra la fiesta (reparto.py, 3103)


def _escena_del_dia(v):
    """(nombre, lugar en el día) de la escena de esa toma (escenas_dia) o (None, None)."""
    e = ((v or {}).get("der") or {}).get("escena") or {}
    return e.get("nombre"), e.get("n")


def partir_avance(elegidas, huecos, momento_de, info, fotos=(), vertical=False):
    """(27-dic, mejora 3105; VISTO en la Horizontal 1: en el avance, 4,8 s seguidos de la mesa del pastel) Los huecos del avance de más de compás y
    medio, partidos en su compás. Cambia elegidas, huecos y momento_de; cuántos partió."""
    cs = sorted(float(c) for c in (info.get("ritmo") or {}).get("compases") or [])
    if vertical or not info.get("automatico") or len(cs) < 8 or not _mejora_n(3105):
        return 0
    paso = sorted(b - a for a, b in zip(cs, cs[1:]))[len(cs) // 2]
    if paso < 1.2:
        paso *= 2.0
    n_h, s, n = min(len(elegidas), len(huecos)), 0, 0
    while s < n_h and (s in fotos or huecos[s].get("foto_intro") or (elegidas[s][0] or {}).get("tipo") == "foto"):
        s += 1
    if s >= n_h - 4:
        return 0
    t0, total, k = float(huecos[s]["ini"]), float(huecos[n_h - 1]["fin"]) - float(huecos[0]["ini"]), s
    hasta = t0 + max(AVANCE_MIN_S, min(AVANCE_MAX_S, AVANCE_PARTE * total)) + paso
    while k < min(len(elegidas), len(huecos)) - 1 and float(huecos[k]["fin"]) <= hasta + 0.1:
        a, b = float(huecos[k]["ini"]), float(huecos[k]["fin"])
        c = min((x for x in cs if a + 0.8 <= x <= b - 0.8), key=lambda x: abs(x - (a + b) / 2.0), default=None)
        if b - a > 1.6 * paso and c is not None and not any(f > k for f in fotos):
            it, ini, _d = elegidas[k]
            huecos[k:k + 1] = [dict(huecos[k], fin=round(c, 3), dur=round(c - a, 3)), dict(huecos[k], ini=round(c, 3), dur=round(b - c, 3), entra="corte")]
            elegidas[k:k + 1] = [(it, ini, round(c - a, 3)), (it, round(float(ini or 0.0) + c - a, 3), round(b - c, 3))]
            if k < len(momento_de):
                momento_de.insert(k, momento_de[k])
            n += 1
        k += 1
    return n


def avance_de_todo(plan, elegidas, huecos, info, fotos=(), fijos=(), vertical=False, piso=0.5):
    """(16-dic, mejora 2306; la persona: «si los primeros inicios dice un poquito de tomas de maquillaje, un poquito de
    tomas del vals, un poquito de todo eso para hacer la intro junto con las fotos, entonces estas tomas tienen que ir
    acá». VISTO en seco en Horizontal 1 de la boda 14-nov: los primeros 17 s, 11 planos rápidos, todos de preparativos
    —la caja de los anillos 6 veces—) En las automáticas, los primeros planos tras las fotos de la intro (AVANCE_PARTE
    de la plantilla, hasta el inicio de una frase de la canción) son un AVANCE del día: lo que más emociona de cada
    momento que tiene tomas buenas, en orden del día (preparativos, ceremonia, fiesta; cuántos de cada uno según
    PESO_MOMENTO, al menos uno). Cada plano, de una toma distinta, en un tramo bueno (Planificador.utiles, puntaje >=
    piso) que no se ve en el resto del video (INTERCALAR_LEJOS_S), sin pasar de USOS_TOMA, sin verse igual ni desde el
    mismo sitio que el de antes (CLIP/DINOv2) y, si se puede, con otro momento clave que los demás del avance. Lo que
    no encuentra se queda como estaba. Devuelve los índices del avance que cambió (para no moverlos después)."""
    avance_de_todo.ultimo = []
    if plan is None or not hasattr(plan, "utiles") or not hasattr(plan, "puntaje") or not info.get("automatico"):
        return []
    n_h = min(len(elegidas), len(huecos))
    total = float(huecos[n_h - 1]["fin"]) - float(huecos[0]["ini"]) if n_h else 0.0
    s = 0
    while s < n_h and (s in fotos or huecos[s].get("foto_intro") or (elegidas[s][0] or {}).get("tipo") == "foto"):
        s += 1
    if s >= n_h - 2:
        return []
    t0 = float(huecos[s]["ini"])
    if total < AVANCE_DESDE_S and _mejora_n(2874):
        return []
    meta = t0 + max(AVANCE_MIN_S, min(AVANCE_MAX_S, AVANCE_PARTE * total))
    try:
        import pulido_ia
        _cs, frases, _sub = pulido_ia._frases(info)
    except Exception:
        frases = set()
    cerca = [f for f in frases if t0 + AVANCE_MIN_S <= f <= t0 + AVANCE_MAX_S]
    if cerca:                                       # acaba donde empieza una frase de la canción, si hay una cerca
        meta = min(cerca, key=lambda f: abs(f - meta))
    idx = []
    for i in range(s, n_h - 1):                      # el cierre nunca
        if float(huecos[i]["ini"]) >= meta - 0.25 or len(idx) >= AVANCE_PLANOS[1]:
            break
        if i in fijos or i in fotos or huecos[i].get("foto_intro"):
            break
        if float(elegidas[i][2] or 0.0) > AVANCE_PLANO_MAX_S:
            break                                    # un avance es de cortes cortos (VISTO: 7,2 s de mesa decorada)
        idx.append(i)
    if len(idx) < AVANCE_PLANOS[0]:
        return []
    zonas = [m for m in ORDEN_DIA if plan.capacidad_f(m, (1.0, 3.0)) > 0] if hasattr(plan, "capacidad_f") else []
    if len(zonas) < 2:
        return []
    try:
        import analizar_material
        es_deco = analizar_material.es_decoracion
        hacen = frozenset(getattr(analizar_material, "ETIQUETAS_HACEN", ()))
    except Exception:
        es_deco, hacen = (lambda _v: False), frozenset()

    def de_gente(v):
        """El avance es de la GENTE: toma principal (A-roll), la festejada, algo que la gente hace o un momento clave;
        nunca decoración sola ni posados (VISTO: «mesa con pastel y letras», «lugar de ceremonia con sillas»)."""
        try:
            ia = v.get("ia") or {}
            det = ia.get("detalle") or {}
            et = set(ia.get("etiquetas") or ())
            fuerte = bool(v.get("prota")) or str(det.get("papel") or "").upper().startswith("A") or bool(et & hacen) \
                or str(det.get("clave") or "ninguno").lower() not in ("", "ninguno", "ninguna", "nada")
            return fuerte and not es_deco(v) and not _posado(v)
        except Exception:
            return False

    en_avance = set(idx)
    usos, vistos = {}, {}
    for i in range(len(elegidas)):
        if i in en_avance:
            continue
        it = elegidas[i][0] or {}
        r = it.get("ruta")
        if r and it.get("tipo") != "foto":
            usos[r] = usos.get(r, 0) + 1
            a = float(elegidas[i][1] or 0.0)
            vistos.setdefault(r, []).append((a, a + float(elegidas[i][2] or 0.0)))

    def del_momento(v, m):
        return v.get("momento") == m or any(len(t_) > 2 and t_[2] == m for t_ in v.get("tramos") or [])

    vids = [v for v in getattr(plan, "vids", None) or [] if v.get("tipo") == "video" and v.get("ruta")
            and not v.get("descartar") and not v.get("ladeada") and usos.get(v["ruta"], 0) < USOS_TOMA
            and (not vertical or solo_vertical(v)) and de_gente(v)]
    hay = {m: sum(1 for v in vids if del_momento(v, m)) for m in zonas}

    prev0 = None
    if s > 0 and (elegidas[s - 1][0] or {}).get("ruta"):
        it_p = elegidas[s - 1][0]
        prev0 = _huellas_en(plan, it_p, 0.0 if it_p.get("tipo") == "foto" else float(elegidas[s - 1][1] or 0.0))
    memo = {}

    def nota(v, cand, dur):
        k = (v["ruta"], round(cand, 2), round(dur, 2))
        if k not in memo:
            try:
                pu = float(plan.puntaje(v, cand, dur))
            except Exception:
                pu = -1.0
            memo[k] = None if pu < piso else pu + AVANCE_EMO * _emocion_tramo(plan, v, cand, dur)
        return memo[k]

    escenas_p = set()                                # (3105) las escenas del día que ya salen en el avance
    con_escenas = not vertical and _mejora_n(3105)

    def buscar(i, m, puestos, claves_p, prev, tras=None):
        """(puntaje, toma, segundo, claves, huella) del mejor tramo de gente del momento m para el hueco i, o None."""
        dur = float(elegidas[i][2] or 0.0)
        mejor = None
        for v in vids:
            r = v["ruta"]
            if r in puestos or r == tras or not del_momento(v, m):
                continue
            try:
                buenos = plan.utiles(v, [m])
            except Exception:
                continue
            lejos = [(a - INTERCALAR_LEJOS_S, b + INTERCALAR_LEJOS_S) for a, b in vistos.get(r, [])]
            for a_u, b_u in restar_tramos(buenos, lejos):
                x = float(a_u)
                while x + dur <= float(b_u) + 1e-6:
                    cand, x = x, x + 0.5
                    sc = nota(v, cand, dur)
                    if sc is None:
                        continue
                    cl = {str(c[1]).lower() for c in (v.get("ia_tomas") or {}).get("clave") or []
                          if len(c) >= 3 and cand - 1.0 <= float(c[0]) <= cand + dur + 1.0}
                    if cl & claves_p:
                        sc -= AVANCE_MISMA_CLAVE
                    if con_escenas:
                        n_e, k_e = _escena_del_dia(v)
                        sc -= AVANCE_MISMA_ESCENA * (k_e is not None and k_e in escenas_p) + AVANCE_ENTRADA * (n_e == "entrada a la recepción")
                    if mejor is not None and sc <= mejor[0]:
                        continue
                    hd = _huellas_en(plan, v, cand + dur / 2.0) if prev is not None else None
                    if prev is not None and _repite(hd, [prev]):
                        continue
                    mejor = (sc, v, cand, cl, hd)
        return mejor

    # (VISTO en Horizontal 2: la ceremonia no cabía en los huecos de 6 y 4 s y sí en uno de 2 s) qué momento puede llenar
    # cada hueco y, en orden del día, el reparto que cubre más momentos con más emoción; el avance puede acabar antes
    z = [m for m in zonas if hay.get(m, 0) > 0]
    if len(z) < 2:
        return []
    tabla = {}
    for k, i in enumerate(idx):
        for m in z:
            r_b = buscar(i, m, set(), set(), None)
            tabla[(k, m)] = r_b[0] if r_b else None
    mejor_de = {}                                    # (k, j, cubiertos) -> (puntaje, de dónde viene)
    for j, m in enumerate(z):
        if tabla[(0, m)] is not None:
            mejor_de[(0, j, 1 << j)] = (tabla[(0, m)], None)
    for k in range(1, len(idx)):
        for (kk, j, mask), (sc, _b) in list(mejor_de.items()):
            if kk != k - 1:
                continue
            for j2 in range(j, len(z)):
                s2 = tabla[(k, z[j2])]
                if s2 is None:
                    continue
                clave = (k, j2, mask | (1 << j2))
                if clave not in mejor_de or sc + s2 > mejor_de[clave][0]:
                    mejor_de[clave] = (sc + s2, (kk, j, mask))
    if not mejor_de:
        return []
    fin = max(mejor_de, key=lambda c: (bin(c[2]).count("1"), c[0] + 1 >= AVANCE_PLANOS[0], mejor_de[c][0]))
    if bin(fin[2]).count("1") < 2 or fin[0] + 1 < min(AVANCE_PLANOS[0], len(z)):
        return []
    orden, c = [], fin
    while c is not None:
        orden.append(z[c[1]])
        c = mejor_de[c][1]
    orden.reverse()
    usar = idx[:len(orden)]
    tras = (elegidas[usar[-1] + 1][0] or {}).get("ruta") if usar[-1] + 1 < len(elegidas) else None
    res, puestos, claves_p, prev = [], set(), set(), prev0
    for n_o, (i, m) in enumerate(zip(usar, orden)):
        mej = buscar(i, m, puestos, claves_p, prev, tras if n_o == len(orden) - 1 else None)
        res.append((i, m, mej))
        if mej is not None:
            puestos.add(mej[1]["ruta"])
            claves_p |= mej[3]
            escenas_p.add(_escena_del_dia(mej[1])[1])
            prev = mej[4]
        else:
            it_i = elegidas[i][0] or {}
            if it_i.get("ruta"):
                puestos.add(it_i["ruta"])
                prev = _huellas_en(plan, it_i, float(elegidas[i][1] or 0.0) + float(elegidas[i][2] or 0.0) / 2.0)
    while len(res) > 2 and res[-1][2] is None:
        res.pop()                                    # el último no tiene toma: el avance acaba antes
    cambiados, hecho = [], []
    for i, m, mej in res:
        if mej is None:
            continue
        _sc, v, x, _cl, _hd = mej
        if v is not (elegidas[i][0] or {}) or abs(float(elegidas[i][1] or 0.0) - x) > 0.01:
            cambiados.append(i)
        elegidas[i] = (v, round(x, 3), elegidas[i][2])
        hecho.append(m)
    avance_de_todo.ultimo = [i for i, _m, mej in res if mej is not None]
    avance_de_todo.momentos = hecho
    return cambiados


TEMA_CLIP = 0.86                # (mejora 2307) dos tomas son «del mismo tema» (otra del vestido colgado, de la caja de
#                                 los anillos) desde este coseno de CLIP de toda la toma (la media de 3 cuadros). MEDIDO en
#                                 la boda 5-dic: anillos entre sí 0,95 (mín 0,91), vestido 0,89; temas distintos p95 0,81
TEMA_VENTANA = 5                # ... en cada TEMA_VENTANA planos seguidos...
TEMA_MAX = 2                    # ... como mucho estos del mismo tema
TEMA_HOLGURA_S = (0.0, 300.0, 1800.0)   # la toma que entra: entre las horas de al lado y, si no hay, hasta esto fuera
MALO_HOLGURA_S = (0.0, 300.0, 1800.0)   # (2308) MEDIDO: a 1 h salía la 060 57 min atrás en plena ceremonia
DECO_HOLGURA_S = (0.0, 300.0, 1800.0, 3600.0)   # (2307) la decoración se graba horas antes: para cortar la racha, gente hasta 1 h fuera
DECO_SEGUIDOS = 2               # ... y no más de estos planos de decoración (sin gente) seguidos (VISTO: 6 en la ceremonia)
_TEMA_MEMO = {}


def _tema_de(plan, it):
    """Huella CLIP de TODA la toma (media de 3 cuadros, largo 1) o None; una vez por toma."""
    r = (it or {}).get("ruta")
    if not r or (it or {}).get("tipo") != "video":
        return None
    if r not in _TEMA_MEMO:
        d = float(it.get("dur") or 0.0)
        hs = []
        for x in (0.3, 0.5, 0.7):
            try:
                h = plan.clip_en(it, d * x)
            except Exception:
                h = None
            if h is not None:
                hs.append(h)
        if hs:
            import numpy as _np
            m = _np.mean(hs, axis=0)
            n = float(_np.linalg.norm(m))
            _TEMA_MEMO[r] = m / n if n > 0 else None
        else:
            _TEMA_MEMO[r] = None
    return _TEMA_MEMO[r]


def sin_mismo_tema(plan, elegidas, momento_de, fotos=(), fijos=(), cronologico=False, vertical=False, piso=0.5):
    """(16-dic, mejora 2307; la persona: «quiero que el video sea súper profesional, no solo tomas ahí»; VISTO en
    Horizontal 1 de la boda 5-dic: unos 40 s alternando el vestido colgado y la caja de los anillos —tomas distintas,
    desde otro sitio, pero el mismo tema—) En cada TEMA_VENTANA planos seguidos, como mucho TEMA_MAX de tomas DISTINTAS
    del mismo tema (CLIP de la toma entera >= TEMA_CLIP): el que pasa va a la mejor parte buena de otra toma de su
    momento de otro tema (que sale menos de USOS_TOMA veces, lejos de lo ya visto, sin verse igual a los de al lado; en
    las automáticas, grabada entre el plano de antes y el de después y, si no hay, hasta MISMO_SITIO_HOLGURA_S fuera).
    Nunca el cierre, fotos, calcados ni lo fijo. Si no hay, se queda (sin_mismo_tema.quedan). Devuelve cuántos cambió.
    Igual con la decoración (analizar_material.es_decoracion): el plano que sería el DECO_SEGUIDOS+1 de decoración
    seguido va a una toma DE GENTE (sin_mismo_tema.deco = cuántos; VISTO: 6 planos de lugar preparado en la ceremonia)."""
    sin_mismo_tema.quedan = sin_mismo_tema.deco = 0
    if plan is None or not hasattr(plan, "puntaje") or not hasattr(plan, "clip_en"):
        return 0
    piezas = piezas_por_toma(elegidas, fotos)
    vistos = {r: [(float(elegidas[i][1] or 0.0), float(elegidas[i][1] or 0.0) + float(elegidas[i][2] or 0.0))
                  for pz in pzs for i in pz] for r, pzs in piezas.items()}
    sueltos = {pz[0] for pzs in piezas.values() for pz in pzs if len(pz) == 1}
    ultimo = len(elegidas) - 1

    def ruta_de(i):
        return (elegidas[i][0] or {}).get("ruta")

    def tema(i):
        return None if i in fotos else _tema_de(plan, elegidas[i][0] or {})

    def mismo(a, b):
        return a is not None and b is not None and float(a @ b) >= TEMA_CLIP

    try:
        import analizar_material
        _deco = analizar_material.es_decoracion
    except Exception:
        _deco = (lambda _v: False)

    def es_deco(v):
        try:
            return (v or {}).get("tipo") == "video" and bool(_deco(v))
        except Exception:
            return False

    def deco(i):
        return 0 <= i < len(elegidas) and i not in fotos and es_deco(elegidas[i][0])

    def racha_deco(i):
        """Con el plano i de decoración, ¿habría más de DECO_SEGUIDOS seguidos?"""
        a = i
        while deco(a - 1):
            a -= 1
        b = i
        while deco(b + 1):
            b += 1
        return b - a + 1 > DECO_SEGUIDOS

    def cambiar(i, holgura):
        cerca = [j for j in range(max(0, i - TEMA_VENTANA + 1), min(len(elegidas), i + TEMA_VENTANA)) if j != i]
        temas_cerca = [tema(j) for j in cerca]

        def vale(v):
            if es_deco(v) and racha_deco(i):
                return False
            tv = _tema_de(plan, v)
            return tv is not None and sum(1 for tc in temas_cerca if mismo(tv, tc)) < TEMA_MAX
        if _otra_de_su_momento(plan, elegidas, i, piezas, vistos, momento_de, fotos, cronologico, vertical, piso,
                               holgura, vale):
            sueltos.add(i)
            return True
        return False

    def movible(i):
        it = elegidas[i][0] or {}
        return i != ultimo and i not in fijos and i not in fotos and i in sueltos and it.get("tipo") == "video"

    n = 0
    for k in range(len(elegidas)):
        tk = tema(k)
        if tk is None:
            continue
        antes = [j for j in range(max(0, k - TEMA_VENTANA + 1), k) if ruta_de(j) != ruta_de(k) and mismo(tema(j), tk)]
        por_deco = deco(k) and all(deco(k - d) for d in range(1, DECO_SEGUIDOS + 1))
        if len(antes) < TEMA_MAX and not por_deco:
            continue
        if movible(k) and any(cambiar(k, hg) for hg in (DECO_HOLGURA_S if por_deco else TEMA_HOLGURA_S)):
            n += 1
            sin_mismo_tema.deco += bool(por_deco)
        else:
            sin_mismo_tema.quedan += 1
    return n


def _ini_en_lo_bueno(plan, it, ini, dur, libres=None):
    """(mejora 2308) El segundo de la toma, lo más cerca de `ini`, donde un plano de `dur` no enseña más de
    RECORTE_TOLERA_S de lo que se ve mal (Planificador.utiles: movida, al piso, desenfocada, el arranque...), dentro de
    `libres` [(a, b)] si se da. None si no hay o sin plan. Videos y aéreas (las fotos, como siempre)."""
    if plan is None or not hasattr(plan, "utiles") or (it or {}).get("tipo") not in ("video", "dron"):
        return None
    try:
        buenos = plan.utiles(it)
    except Exception:
        return None
    largo = float(it.get("dur") or 0.0)
    ini = float(ini or 0.0)
    tol = RECORTE_TOLERA_S / 2.0
    mejor = None
    for a, b in buenos:
        a2 = max(0.0, float(a) - tol)
        b2 = float(b) + tol
        if largo:
            b2 = min(b2, largo - 0.05)
        for a3, b3 in ([(a2, b2)] if libres is None else
                       [(max(a2, float(a_l)), min(b2, float(b_l))) for a_l, b_l in libres]):
            if b3 - a3 < dur:
                continue
            x0 = min(max(ini, a3), b3 - dur)
            xs = sorted({x0} | {a3 + 0.25 * k for k in range(int((b3 - dur - a3) / 0.25) + 1)},
                        key=lambda x: abs(x - ini))
            for x in xs:
                if mejor is not None and abs(x - ini) >= abs(mejor - ini):
                    break
                if not _arranca_en(plan, it, x, dur):
                    mejor = x
                    break
    return None if mejor is None else round(mejor, 3)


def _arranca_en(plan, it, ini, dur):
    """(mejora 2309) ¿La cámara arranca o para dentro del plano? (Planificador.arranca_en; False sin él)"""
    f = getattr(plan, "arranca_en", None)
    try:
        return bool(f(it, float(ini or 0.0), float(dur or 0.0))) if f is not None else False
    except Exception:
        return False


def _malo_en(plan, it, ini, dur):
    """Segundos del plano (ini, dur) que caen fuera de lo bueno de su toma (Planificador.utiles); 0 sin plan."""
    if plan is None or not hasattr(plan, "utiles") or (it or {}).get("tipo") not in ("video", "dron"):
        return 0.0
    try:
        buenos = plan.utiles(it)
    except Exception:
        return 0.0
    a0, b0 = float(ini or 0.0), float(ini or 0.0) + float(dur or 0.0)
    return max(0.0, (b0 - a0) - sum(max(0.0, min(b, b0) - max(a, a0)) for a, b in buenos))


RATO_PLANOS = 3                # (2607) el recambio no vuelve, si hay otro, a lo que se ve a tantos planos o menos


def _otra_de_su_momento(plan, elegidas, i, piezas, vistos, momento_de, fotos=(), cronologico=False, vertical=False,
                        piso=0.5, holgura=0.0, vale=None):
    """(mejoras 2307 y 2308) Cambia el plano i por la mejor parte buena (Planificador.utiles de su momento, puntaje ≥
    piso − 0,08 × USOS_TOMA, lejos de lo ya visto de esa toma) de OTRA toma de su momento que sale menos de USOS_TOMA
    veces, no es la de al lado ni se ve igual a los de al lado (_repite); en las automáticas (cronologico), grabada entre
    la hora del plano de antes y la del de después, ± holgura. vale(v) filtra más. Pone al día elegidas, piezas
    (piezas_por_toma) y vistos ({ruta: [(a, b)]}). True si cambió."""
    it, ini, dur = elegidas[i]
    it = it or {}
    dur = float(dur or 0.0)
    ruta = it.get("ruta")
    m = momento_de[i] if i < len(momento_de) and momento_de[i] else it.get("momento")
    tipo = "dron" if it.get("tipo") == "dron" else "video"        # una aérea, por otra aérea

    def ruta_de(j):
        return (elegidas[j][0] or {}).get("ruta")

    def hora_vecina(paso):
        j = i + paso
        while 0 <= j < len(elegidas):
            if j not in fotos and (elegidas[j][0] or {}).get("tipo") == "video" and \
                    (elegidas[j][0] or {}).get("reloj") != "dudoso":
                return _instante(elegidas[j][0], elegidas[j][1])
            j += paso
        return None

    al_lado = {ruta_de(j) for j in (i - 1, i + 1) if 0 <= j < len(elegidas)}
    h_lados = [_huellas_en(plan, elegidas[j][0], float(elegidas[j][1] or 0.0) + float(elegidas[j][2] or 0.0) / 2.0)
               for j in (i - 1, i + 1) if 0 <= j < len(elegidas) and ruta_de(j) and j not in fotos]
    # (23-dic, de la 2607; MEDIDO en las plantillas del XV 19-dic: 5 de 23 recambios se veían igual que un plano a 2 o 3
    # de distancia, porque aquí solo se miraba el de al lado) si hay otra, ni una toma que sale ahí mismo ni algo igual
    rato = [j for j in range(max(0, i - RATO_PLANOS), min(len(elegidas), i + RATO_PLANOS + 1))
            if j != i and j not in fotos and ruta_de(j)] if _mejora_n(2607) and tipo == "video" else []
    rutas_rato = {ruta_de(j) for j in rato}
    h_rato = [_huellas_en(plan, elegidas[j][0], float(elegidas[j][1] or 0.0) + float(elegidas[j][2] or 0.0) / 2.0)
              for j in rato]
    t0, t1 = _ventana_ordenada(*((hora_vecina(-1), hora_vecina(1)) if cronologico else (None, None)))
    mejor = None
    # (20-dic, mejora 2381; MEDIDO en seco con la boda 27-nov: menos_posado y en_orden_cronologico dejaban los grupos
    # posando en su tope —7 de 70 en la PLANTILLA 4— y estas dos pasadas, que van después, los subían a 11; en la 5, de
    # 5 a 9 de 64) con el tope de lo posado lleno, la que entra no es otro grupo posando (como en_orden_cronologico)
    sin_posado = False
    if _mejora_n(2381):
        n_pos = sum(1 for k, e in enumerate(elegidas) if k != i and _posado(e[0] or {})
                    and (e[0] or {}).get("tipo") not in ("dron", "foto"))
        sin_posado = n_pos >= max(1, int(math.ceil(TOPE_POSADO_PL * len(elegidas))))
    # (18-dic, VISTO en la Horizontal 2 de la boda 6-dic: «1 se queda (no hay otra)» en lo que se ve mal y 27 del mismo
    # tema) en las automáticas la que entra ya va grabada entre el plano de antes y el de después: si ninguna de su
    # momento cabe, una de otro momento a esa hora (el borde de dos momentos), como en sin_tomas_de_mas
    pasadas = (True, False) if (cronologico and m and (t0 is not None or t1 is not None)) else (True,)
    for con_momento in pasadas:
        if mejor is not None:
            break
        for v in getattr(plan, "vids", None) or []:
            r = v.get("ruta")
            if not r or r == ruta or r in al_lado or v.get("tipo") != tipo or v.get("descartar") \
                    or v.get("ladeada") or len(piezas.get(r, [])) >= USOS_TOMA or (vertical and not solo_vertical(v)):
                continue
            if con_momento and m and not (v.get("momento") == m
                                          or any(len(t_) > 2 and t_[2] == m for t_ in v.get("tramos") or [])):
                continue
            if cronologico and v.get("reloj") == "dudoso":
                continue                                 # su hora no vale para ponerla en su sitio del día
            if vale is not None and not vale(v):
                continue
            if sin_posado and _posado(v):
                continue
            try:
                buenos = plan.utiles(v, [m] if (m and con_momento) else None)
            except Exception:
                continue
            lejos = [(a - INTERCALAR_LEJOS_S, b + INTERCALAR_LEJOS_S) for a, b in vistos.get(r, [])]
            for a_u, b_u in restar_tramos(buenos, lejos):
                x = float(a_u)
                while x + dur <= float(b_u) + 1e-6:
                    cand, x = x, x + 0.5
                    if cronologico:
                        h = _instante(v, cand)
                        if h is None or (t0 is not None and h < t0 - holgura) or (t1 is not None and h > t1 + holgura):
                            continue
                    try:
                        sc = float(plan.puntaje(v, cand, dur)) - 0.08 * len(piezas.get(r, []))
                    except Exception:
                        continue
                    nueva = r not in rutas_rato
                    if sc < piso - 0.08 * USOS_TOMA or (mejor is not None and (nueva, sc) <= mejor[0]):
                        continue
                    if _arranca_en(plan, v, cand, dur):
                        continue
                    hd = _huellas_en(plan, v, cand + dur / 2.0) if h_lados or h_rato else None
                    if h_lados and _repite(hd, h_lados):
                        continue
                    if nueva and h_rato and _repite(hd, h_rato):
                        nueva = False
                        if mejor is not None and (nueva, sc) <= mejor[0]:
                            continue
                    mejor = ((nueva, sc), v, cand)
    if mejor is None:
        return False
    _sc, v, x = mejor
    if ruta:                                         # el plano sale de su pieza (un A-apoyo-A partido queda en dos)
        nuevas = []
        for pz in piezas.get(ruta, []):
            if i in pz:
                nuevas += [p for p in ([q for q in pz if q < i], [q for q in pz if q > i]) if p]
            else:
                nuevas.append(pz)
        piezas[ruta] = nuevas
    piezas.setdefault(v["ruta"], []).append([i])
    vistos.setdefault(v["ruta"], []).append((x, x + dur))
    elegidas[i] = (v, round(x, 3), elegidas[i][2])
    return True


GRUPO_CORRE_S = 8.0      # (mejora 2582) lo más que se corre junta una toma partida por su apoyo


def lo_que_no_salio(plan, elegidas, momento_de, fotos=(), fijos=(), vertical=False, piso=0.5):
    """(23-dic, mejora 2658; VISTO en seco en las Horizontal 1 y 2 del XV 19-dic: 29 tomas al elegir y 20 en el video —la
    emoción, lo posado y los cortes de ida y vuelta traen otra vez las de siempre: el saxofonista tres veces, los abrazos
    cinco— con la entrada a la iglesia y los abrazos de afuera sin salir) Antes de ordenar el día, cada toma buena que aún
    no sale (de la mejor a la peor: Planificador.utiles y puntaje ≥ piso) ocupa el plano de su mismo momento que menos se
    pierde de una toma que ya sale dos veces o más; primero, de las que pasan de USOS_TOMA. Nunca el cierre, uno calcado
    ni otro grupo posando con su tope lleno. Cambia elegidas en su sitio y devuelve cuántas entraron."""
    if plan is None or not hasattr(plan, "utiles") or not hasattr(plan, "puntaje"):
        return 0
    usos = {}
    for i, (it, _ini, _dur) in enumerate(elegidas):
        if i not in fotos and (it or {}).get("ruta"):
            usos[it["ruta"]] = usos.get(it["ruta"], 0) + 1

    def valor(it, ini, dur):
        try:
            return float(plan.puntaje(it, float(ini or 0.0), float(dur or 0.0)))
        except Exception:
            return 0.0
    n, ultimo = 0, len(elegidas) - 1
    n_pos = sum(1 for i, e in enumerate(elegidas) if i not in fotos and _posado(e[0] or {}))
    tope_pos = max(1, int(math.ceil(TOPE_POSADO_PL * len(elegidas))))
    fuera = []
    for v in getattr(plan, "vids", None) or []:
        if v.get("tipo") != "video" or not v.get("ruta") or v["ruta"] in usos or v.get("descartar") or v.get("ladeada") \
                or (vertical and not solo_vertical(v)):
            continue
        for m in sorted({v.get("momento")} | {t_[2] for t_ in v.get("tramos") or [] if len(t_) > 2}, key=str):
            try:
                buenos = [(float(a), float(b)) for a, b in plan.utiles(v, [m])]
            except Exception:
                continue
            a, b = max(buenos, key=lambda q: valor(v, q[0], min(q[1] - q[0], 3.0)) if q[1] - q[0] >= TOMA_BUENA_S else -1.0,
                       default=(0.0, 0.0))
            if b - a >= TOMA_BUENA_S:
                fuera.append((-valor(v, a, min(b - a, 3.0)), v["ruta"], str(m), v, buenos))
    for _p, ruta, m, v, buenos in sorted(fuera, key=lambda q: q[:3]):
        if ruta in usos or (n_pos >= tope_pos and _posado(v)):
            continue
        mejor = None
        for i, (it, ini, dur) in enumerate(elegidas):
            if i in fotos or i in fijos or i == ultimo or (it or {}).get("tipo") != "video" \
                    or usos.get(it.get("ruta"), 0) < 2 \
                    or str(momento_de[i] if i < len(momento_de) else it.get("momento")) != m:
                continue
            dur = float(dur or 0.0)
            v0, sobra = valor(it, ini, dur), usos[it["ruta"]] > USOS_TOMA
            for a, b in buenos:
                x = a
                while x + dur <= b + 1e-6:
                    sc = valor(v, x, dur)
                    if sc >= piso and (mejor is None or (sobra, sc - v0) > mejor[0]) and not _arranca_en(plan, v, x, dur):
                        mejor = ((sobra, sc - v0), i, x)
                    x += 0.5
        if mejor is None:
            continue
        _k, i, x = mejor
        n_pos += bool(_posado(v)) - bool(_posado(elegidas[i][0]))
        usos[elegidas[i][0]["ruta"]] -= 1
        usos[ruta] = 1
        elegidas[i] = (v, round(x, 3), elegidas[i][2])
        n += 1
    return n


def _grupo_en_lo_bueno(plan, elegidas, pz, otras):
    """(22-dic, mejora 2582; VISTO en AUTOMATICO 2 del XV 19-dic: la V005 de 12,5 a 25,9 s, partida por su apoyo, enseñaba
    1,4 s desenfocados teniendo 13,5 s buenos seguidos desde el 10,5: ningún trozo se podía correr solo) Los trozos de
    una toma partida por su apoyo se corren JUNTOS, lo menos posible (hasta GRUPO_CORRE_S), a donde ninguno enseña lo que
    se ve mal, sin pisar otra parte ya puesta de esa toma (otras = las demás piezas). Los segundos que se corre, o None."""
    it = elegidas[pz[0]][0]
    trozos = [(float(elegidas[j][1] or 0.0), float(elegidas[j][2] or 0.0)) for j in pz]
    a0, b0 = min(a for a, _d in trozos), max(a + d for a, d in trozos)
    puestas = [(min(float(elegidas[j][1] or 0.0) for j in q) - TROZO_SEPARA_S,
                max(float(elegidas[j][1] or 0.0) + float(elegidas[j][2] or 0.0) for j in q) + TROZO_SEPARA_S) for q in otras if q]
    for k in range(1, int(GRUPO_CORRE_S / 0.25) + 1):
        for x in (-0.25 * k, 0.25 * k):
            if a0 + x < 0.0 or b0 + x > float(it.get("dur") or 0.0) or any(
                    min(b0 + x, b) - max(a0 + x, a) > 0 for a, b in puestas):
                continue
            if sum(_malo_en(plan, it, a + x, d) for a, d in trozos) <= RECORTE_TOLERA_S and not any(
                    _arranca_en(plan, it, a + x, d) for a, d in trozos):
                return x
    return None


def sin_tramo_malo(plan, elegidas, momento_de, fotos=(), fijos=(), cronologico=False, vertical=False, piso=0.5):
    """(16-dic, mejora 2308; la persona: «no quiero ninguna toma movida, ni tomas que apunten al piso o al techo»;
    VISTO en seco en la boda 14-nov: 7 planos de Horizontal 1 y 8 de Horizontal 2 en lo que el propio programa da por
    malo —la 070 al pasto y ladeada, la 067 barriendo al piso, la 073 desenfocada—: al ordenar por la hora, una toma
    pensada para un hueco corto pasaba a uno largo y se estiraba hasta su parte mala, y el repaso de lo repetido solo
    la corría si cabía) Al final de elegir_tomas, todo plano de video que enseña más de RECORTE_TOLERA_S de lo que se ve
    mal de su toma: 1) se corre al sitio bueno más cercano de la misma toma sin pisar sus otros planos; 2) si no hay y
    no es el cierre ni fijo, va a otra toma de su momento a su hora (_otra_de_su_momento, hasta TEMA_HOLGURA_S fuera;
    el trozo de un A-apoyo-A también, si la toma no pasa así de USOS_TOMA sitios). Si tampoco, se queda (sin_tramo_malo.quedan). Devuelve
    (corridos, cambiados)."""
    sin_tramo_malo.quedan = 0
    if plan is None or not hasattr(plan, "utiles") or not hasattr(plan, "puntaje"):
        return 0, 0
    piezas = piezas_por_toma(elegidas, fotos)
    vistos = {r: [(float(elegidas[i][1] or 0.0), float(elegidas[i][1] or 0.0) + float(elegidas[i][2] or 0.0))
                  for pz in pzs for i in pz] for r, pzs in piezas.items()}
    ultimo = len(elegidas) - 1
    corridos = cambiados = 0
    # de atrás adelante: en un A-apoyo-A lo malo suele ser el final (la toma sigue y llega a lo movido); quitar primero
    # el último trozo deja la pieza entera (sin partirla en dos sitios de la toma)
    for i in reversed(range(len(elegidas))):
        if i in fotos:
            continue
        it, ini, dur = elegidas[i]
        it = it or {}
        dur = float(dur or 0.0)
        if it.get("tipo") not in ("video", "dron") or (_malo_en(plan, it, ini, dur) <= RECORTE_TOLERA_S
                                                        and not _arranca_en(plan, it, ini, dur)):
            continue
        ruta = it.get("ruta")
        suelto = any(pz == [i] for pz in piezas.get(ruta, []))
        pz_i = next((pz for pz in piezas.get(ruta, []) if i in pz), [i])
        partida = 1 if pz_i[0] < i < pz_i[-1] else 0     # quitar uno del medio deja la toma en un sitio más
        se_puede = suelto or len(piezas.get(ruta, [])) + partida <= USOS_TOMA
        if suelto:
            otros = [(a, b) for (a, b) in vistos.get(ruta, []) if abs(a - float(ini or 0.0)) > 1e-3]
            libres = restar_tramos([(0.0, float(it.get("dur") or 0.0))],
                                   [(a - TROZO_SEPARA_S, b + TROZO_SEPARA_S) for a, b in otros])
            x = _ini_en_lo_bueno(plan, it, ini, dur, libres)
            if x is not None:
                vistos[ruta] = otros + [(x, x + dur)]
                elegidas[i] = (elegidas[i][0], x, elegidas[i][2])
                corridos += 1
                continue
        elif len(pz_i) > 1 and _mejora_n(2582) and not any(j in fijos for j in pz_i):
            x = _grupo_en_lo_bueno(plan, elegidas, pz_i, [q for q in piezas.get(ruta, []) if q is not pz_i])
            if x is not None:
                for j in pz_i:
                    elegidas[j] = (elegidas[j][0], round(float(elegidas[j][1] or 0.0) + x, 3), elegidas[j][2])
                vistos[ruta] = [(float(elegidas[j][1] or 0.0), float(elegidas[j][1] or 0.0) + float(elegidas[j][2] or 0.0))
                                for q in piezas.get(ruta, []) for j in q]
                corridos += 1
                continue
        if se_puede and i != ultimo and i not in fijos and any(
                _otra_de_su_momento(plan, elegidas, i, piezas, vistos, momento_de, fotos, cronologico, vertical, piso,
                                    hg) for hg in MALO_HOLGURA_S):
            cambiados += 1
        else:
            sin_tramo_malo.quedan += 1
    return corridos, cambiados


SIGUE_MAX_S = 12.0       # (mejora 2524) lo más que dura un plano que «sigue» para tapar al malo de al lado


def el_juez_repasa(plan, elegidas, momento_de, fotos=(), fijos=(), cronologico=False, vertical=False, piso=0.5,
                   log=None):
    """(22-dic, mejora 2524; la persona: «si es necesario una segunda revisión antes de renderizar hazlo con otras IA
    de juez para que no se le pasen tomas malas»; VISTO en cuadros en las PLANTILLA 4 y 5 del XV 13-dic: de los 5-6
    planos que sin_tramo_malo deja «porque no hay otra», 2 eran malos de verdad —la 027 a los 36,1 s, la cámara
    yéndose al techo, y la 020 a los 9 s, un barrido— y los demás, el baile bien grabado que la medida da por «grabada
    sin querer») Con los planos ya definitivos, el juez del plan (juez_plan.veredicto: la vista, la IA cuadro a
    cuadro, la de principio a fin y CLIP; lo que queda con UNA duda, el movimiento entre cuadros frescos del trozo
    exacto: juez_plan.barrido) mira cada plano de video. El que da por malo: 1) va al trozo más cercano de su toma del
    que ningún juez dice nada; 2) a otra toma de su momento (_otra_de_su_momento) que el juez no dé por mala; 3) si no
    hay, el plano de ANTES sigue (o el de después empieza antes) hasta SIGUE_MAX_S: un corte menos antes que una toma
    mala. Si tampoco, se queda. Ni el cierre ni las fotos; los calcados (fijos) solo el paso 1. Devuelve {"vistos",
    "malos", "trozo", "toma", "sigue", "quedan", "barridos", "motivos", "grande"}. Lo dudoso (UNA duda, o un cuadro
    que la IA dio por malo y la toma entera desmintió: juez_plan.desmentidos) lo mira además la IA GRANDE en dos
    cuadros frescos si cabe en la tarjeta (juez_plan._Fresco; en seco, no)."""
    import collections
    import juez_plan
    r = {"vistos": 0, "malos": 0, "trozo": 0, "toma": 0, "sigue": 0, "quedan": 0, "barridos": 0, "grande": 0,
         "motivos": collections.Counter()}
    if plan is None or not hasattr(plan, "utiles") or not hasattr(plan, "vista"):
        return r
    fresco = juez_plan._Fresco(log, not getattr(el_juez_repasa, "motores", True))
    # (mejora 2600) mira lo que se va a ver: la toma ya recortada
    fresco.se_ve(vertical, *getattr(el_juez_repasa, "evento", (getattr(plan, "vids", ()), "xv")))
    piezas = piezas_por_toma(elegidas, fotos)
    vistos = {ru: [(float(elegidas[i][1] or 0.0), float(elegidas[i][1] or 0.0) + float(elegidas[i][2] or 0.0))
                   for pz in pzs for i in pz] for ru, pzs in piezas.items()}
    ultimo = len(elegidas) - 1
    mirados = [0]

    def juicio(it, ini, dur):
        v = juez_plan.veredicto(plan, it, ini, dur)
        if (it.get("ruta"), round(ini, 3)) in getattr(el_juez_repasa, "del_mosaico", ()):
            # (2690) la medida lo marcaba y el juez de cuadros lo vio bien de punta a punta: manda lo que se ve
            v = dict(v, malo=False, seguros=[], dudas=[], mirar=False)
        if (it.get("ruta"), round(ini, 3)) in getattr(el_juez_repasa, "de_la_fiesta", ()):
            return dict(v, malo=False, seguros=[], dudas=[], mirar=False)      # (3104) un plano corto de la fiesta: manda la nota de su instante
        if juez_plan.hay_duda(v):
            mirados[0] += 1
            if fresco.barrido(it, ini, dur):
                v["seguros"].append((juez_plan.JUECES[5], "movida"))
                v["malo"] = True
            else:
                m = fresco.malo(it, ini, dur)
                if m:
                    v["seguros"].append((juez_plan.JUECES[4], m))
                    v["malo"] = True
        if not v["malo"]:                                # (2525) el juez de cuadros mira TODOS los planos
            m = fresco.juez(it, ini, dur)
            if m:
                v["seguros"].append((juez_plan.JUECES[4], m))
                v["malo"] = True
        return v

    def limpio(it, x, dur, estricto=True, tope=True):
        # estricto: ni un cuadro que la IA dio por malo y la toma entera desmintió (VISTO: 11 de 13 de esos son
        # buenos, así que a falta de otro valen de recambio antes que dejar el plano malo)
        v = juez_plan.veredicto(plan, it, x, dur)
        return not v["malo"] and not v["dudas"] and not (estricto and v.get("mirar")) \
            and v.get("firme", 0.0) <= 0.0 and not _arranca_en(plan, it, x, dur) \
            and not (_mejora_n(2536) and fresco.mancha(it, x, dur)) \
            and not fresco.juez(it, x, dur, tope)        # (2525) el recambio también lo mira el juez de cuadros

    def pasable(it, x, dur):
        # (2536) a falta de un recambio limpio, EL MENOS MALO: lo que el análisis da por bueno y el juez de cuadros
        # deja pasar o JUSTO en la raya por algo leve (juez_plan.MOTIVOS_LEVES); nunca algo delante, a oscuras…
        v = juez_plan.veredicto(plan, it, x, dur)
        return not v["malo"] and not v["dudas"] and v.get("firme", 0.0) <= 0.0 \
            and not _arranca_en(plan, it, x, dur) and not fresco.mancha(it, x, dur) and fresco.leve(it, x, dur)

    def grave(it, x, dur, v):
        # (2536) malo SIN vuelta: lo dice el análisis o un barrido, o el juez de cuadros por algo que no es leve
        return not v["seguros"] or any(j != juez_plan.JUECES[4] or m not in juez_plan.MOTIVOS_LEVES
                                       for j, m in v["seguros"]) or not fresco.leve(it, x, dur)

    def sale_de_su_pieza(i, ruta):
        nuevas = []
        for pz in piezas.get(ruta, []):
            if i in pz:
                nuevas += [q_ for q_ in ([q for q in pz if q < i], [q for q in pz if q > i]) if q_]
            else:
                nuevas.append(pz)
        piezas[ruta] = nuevas

    try:
        if fresco.todo:                                  # (2527) los cuadros de todo el plan, de 4 en 4 y de una vez
            antes, dudosos = [], []
            for i, e in enumerate(elegidas):
                it_e, a_e, l_e = (e[0] or {}), float(e[1] or 0.0), float(e[2] or 0.0)
                if i in fotos or i == ultimo or it_e.get("tipo") not in ("video", "dron") or not it_e.get("ruta") \
                        or l_e <= 0:
                    continue
                v_e = juez_plan.veredicto(plan, it_e, a_e, l_e)
                if v_e["malo"]:
                    continue
                antes.append((it_e, a_e, l_e))
                if juez_plan.hay_duda(v_e):
                    dudosos.append(antes[-1])
            fresco.adelantar(antes, dudosos)
            if getattr(juez_plan, "SOLO_MIRA", [False])[0]:      # (2813) sin buscar recambios: el plan se rehace
                return r
        _el_juez_mira(r, juicio, limpio, sale_de_su_pieza, plan, elegidas, momento_de, fotos, fijos, cronologico,
                      vertical, piso, piezas, vistos, ultimo, (pasable, grave))
        if r["quedan"] and (r["trozo"] or r["toma"] or r["sigue"]) and _mejora_n(2536):
            # (2536) SEGUNDA VUELTA solo a los que se quedaron: lo que se movió después pudo dejarles sitio (VISTO en
            # la PLANTILLA 5: el trozo de en medio de la 026, encerrado entre los otros dos de su toma)
            r2 = {"vistos": 0, "malos": 0, "trozo": 0, "toma": 0, "sigue": 0, "quedan": 0,
                  "motivos": collections.Counter()}
            _el_juez_mira(r2, juicio, limpio, sale_de_su_pieza, plan, elegidas, momento_de, fotos, fijos,
                          cronologico, vertical, piso, piezas, vistos, ultimo, (pasable, grave),
                          set(r.get("cuales") or ()))
            for k_ in ("trozo", "toma", "sigue", "lejos", "menos"):
                r[k_] = r.get(k_, 0) + r2.get(k_, 0)
            r["quedan"], r["cuales"] = r2["quedan"], r2.get("cuales") or []
        if fresco.todo and _mejora_n(2604):
            _el_juez_mejora(r, fresco, juicio, limpio, sale_de_su_pieza, plan, elegidas, momento_de, fotos, fijos,
                            cronologico, vertical, piso, piezas, vistos, ultimo)
    finally:
        r["barridos"], r["grande"] = fresco.barridos, 0 if juez_plan.SOLO_MIRA[0] else fresco.n_grande
        fresco.cerrar()
    return r


def _el_juez_mejora(r, fresco, juicio, limpio, sale_de_su_pieza, plan, elegidas, momento_de, fotos, fijos, cronologico,
                    vertical, piso, piezas, vistos, ultimo):
    """(22-dic, mejora 2604; VISTO en la PLANTILLA 4 del XV 19-dic: seguían puestas la quinceañera de espaldas —029 @3,5,
    notas 4 4 6 6 6 6 4 4—, unas mesas —032 @2, 6 5 4 4 4— y el baile oscuro —037 @14,8, 6 4 4—: los dos segundos de
    muestra pasaban y la memoria del juez ya las tenía por flojas) La última vuelta: los planos que pasan pero son
    flojos (juez_plan._Fresco.flojo), los peores primero, se cambian SOLO si hay otro que el juez ve claramente mejor
    (juez_plan.FLOJO_GANA). Si no, se quedan: ni el de al lado se alarga ni se cuenta como que falta."""
    import collections
    import juez_plan
    flojos = []
    for i, (it, ini, dur) in enumerate(elegidas):
        if i in fotos or i == ultimo or (it or {}).get("tipo") != "video" or i in (r.get("cuales") or ()):
            continue
        m = fresco.flojo(it, float(ini or 0.0), float(dur or 0.0))
        if m:
            flojos.append((fresco.media(it, float(ini or 0.0), float(dur or 0.0)), i, m))
    r["mejor"], r["flojos"], n0 = 0, [], fresco.n_juez
    fresco.suave = True
    try:
        for k, (nota, i, m) in enumerate(sorted(flojos)):
            if k < juez_plan.FLOJOS_MAX and fresco.n_juez - n0 < juez_plan.FLOJOS_CUADROS:
                de = (elegidas[i][0].get("ruta"), elegidas[i][1])

                def mejor(it, a, l):
                    return (fresco.media(it, a, l) or 0.0) >= nota + juez_plan.FLOJO_GANA

                def juicio_s(it, a, l):
                    v = juicio(it, a, l)
                    if not v["malo"] and (it.get("ruta"), a) != de and not mejor(it, a, l):
                        v["seguros"].append((juez_plan.JUECES[4], "floja"))
                        v["malo"] = True
                    return v
                r3 = {"vistos": 0, "malos": 0, "trozo": 0, "toma": 0, "sigue": 0, "quedan": 0,
                      "motivos": collections.Counter()}
                _el_juez_mira(r3, juicio_s, lambda it, x, l, *q: limpio(it, x, l, *q) and mejor(it, x, l),
                              sale_de_su_pieza, plan, elegidas, momento_de, fotos, fijos, cronologico, vertical, piso,
                              piezas, vistos, ultimo, None, {i}, False,
                              # (23-dic, mejora 2870; VISTO en la Horizontal 2 de la boda 62: la novia con su ramo, floja, por la
                              # salida de la casa, 17 min después del plano que le seguía) este cambio es por gusto y ya nadie
                              # vuelve a ordenar: a su hora, 5 min como mucho
                              MALO_HOLGURA_S[:2] if cronologico and _mejora_n(2870) else MALO_HOLGURA_S)
                if r3["trozo"] or r3["toma"]:
                    r["mejor"] += 1
                    continue
            r["flojos"].append((i, m))
    finally:
        fresco.suave = False


LEJOS_PRUEBAS = 6        # (mejora 2536) trozos LEJANOS de su misma toma que el juez prueba si ninguno cercano vale
CORRER_PASOS = 32        # (mejora 2536) cuartos de segundo que se corre hacia fuera la punta de una toma partida
OTRA_TOMA_PRUEBAS = 4    # (mejora 2536) tomas de su momento que el juez prueba, una tras otra, por cada holgura
SIGUE_INSERTO_MAX_S = 18.0   # (mejora 2536) lo más que dura la toma que sigue de corrido al quitar su apoyo malo


def _trozo_lejano(plan, it, ini, dur, otros, limpio, m=None):
    """(22-dic, mejora 2536; VISTO en el tráiler del XV 13-dic: «8 se quedan (no hay con qué)» con una toma de 191 s
    —la 026, alguien cruzando delante— de la que solo se probaron los trozos de al lado del malo) Otro trozo de la
    MISMA toma, LEJOS del malo: sus partes buenas (Planificador.utiles, las de su momento si las tiene) sin lo ya
    visto (otros = [(a, b)]), de mejor a peor puntaje y cada prueba en otra zona de la toma, hasta LEJOS_PRUEBAS; el
    juez de cuadros las mira sin su tope de rechazos por toma. El segundo donde empieza, o None."""
    try:
        buenos = plan.utiles(it, [m]) if m else []
        if not buenos and (not m or it.get("momento") == m or not it.get("tramos")):
            buenos = plan.utiles(it)
    except Exception:
        return None
    cands = []
    for a_u, b_u in restar_tramos(buenos, [(a - TROZO_SEPARA_S, b + TROZO_SEPARA_S) for a, b in otros]):
        x = float(a_u)
        while x + dur <= float(b_u) + 1e-6:
            if abs(x - ini) >= dur:                      # ni un cuadro del trozo que el juez dio por malo
                try:
                    cands.append((float(plan.puntaje(it, x, dur)), x))
                except Exception:
                    pass
            x += 0.5
    cands.sort(reverse=True)
    probados = []
    for _sc, x in cands:
        if any(abs(x - p) < max(dur, 2.0) for p in probados):
            continue
        probados.append(x)
        if limpio(it, x, dur, False, False):
            return x
        if len(probados) >= LEJOS_PRUEBAS:
            break
    return None


def _el_juez_mira(r, juicio, limpio, sale_de_su_pieza, plan, elegidas, momento_de, fotos, fijos, cronologico, vertical,
                  piso, piezas, vistos, ultimo, menos=None, solo=None, seguir=True, holguras=MALO_HOLGURA_S):
    """El recorrido de el_juez_repasa (aparte para soltar los motores del juez pase lo que pase). seguir=False (2604):
    sin el paso 3, el plano de al lado no se alarga. holguras: cuánto puede salirse la otra toma de la hora de sus vecinos."""
    import copy
    import juez_plan
    for i in range(len(elegidas)):
        if i in fotos or i == ultimo or (solo is not None and i not in solo):
            continue
        it, ini, dur = elegidas[i]
        it, ini, dur = (it or {}), float(ini or 0.0), float(dur or 0.0)
        ruta = it.get("ruta")
        if it.get("tipo") not in ("video", "dron") or not ruta or dur <= 0:
            continue
        r["vistos"] += 1
        v = juicio(it, ini, dur)
        if not v["malo"]:
            continue
        r["malos"] += 1
        r["motivos"][(v["seguros"] or v["dudas"])[0][1]] += 1
        pz_i = next((pz for pz in piezas.get(ruta, []) if i in pz), [i])
        suelto = pz_i == [i]
        largo = float(it.get("dur") or 0.0)
        if suelto:                                   # 1) otro trozo de su toma, el más cercano
            otros = [(a, b) for (a, b) in vistos.get(ruta, []) if abs(a - ini) > 1e-3]
            libres = restar_tramos([(0.0, max(0.0, largo - 0.05))],
                                   [(a - TROZO_SEPARA_S, b + TROZO_SEPARA_S) for a, b in otros])
            cands = sorted((a + 0.25 * k for a, b in libres if b - a >= dur
                            for k in range(int((b - a - dur) / 0.25) + 1)), key=lambda x: abs(x - ini))
            if any(j in juez_plan.JUECES[4:6] for j, _m in v["seguros"]):
                # lo dijo un cuadro FRESCO (un barrido, la IA grande): el recambio no pisa ese trozo
                cands = [x for x in cands if x + dur <= ini + 1e-3 or x >= ini + dur - 1e-3]
            x = next((x for x in cands if limpio(it, x, dur)), None)
            if x is None:
                x = next((x for x in cands if limpio(it, x, dur, False)), None)
            if x is None and _mejora_n(2536):
                m_i = momento_de[i] if i < len(momento_de) else None
                x = _trozo_lejano(plan, it, ini, dur, otros, limpio, m_i)
                r["lejos"] = r.get("lejos", 0) + (1 if x is not None else 0)
                if x is None and menos and menos[1](it, ini, dur, v):
                    # nada limpio y el plano es malo sin vuelta: el trozo MENOS MALO, cerca primero y luego lejos
                    cerca = []
                    for c in cands:
                        if all(abs(c - p_) >= 1.0 for p_ in cerca):
                            cerca.append(c)
                        if len(cerca) >= LEJOS_PRUEBAS:
                            break
                    x = next((c for c in cerca if menos[0](it, c, dur)), None)
                    if x is None:
                        x = _trozo_lejano(plan, it, ini, dur, otros,
                                          lambda it_, x_, d_, *_a: menos[0](it_, x_, d_), m_i)
                    r["menos"] = r.get("menos", 0) + (1 if x is not None else 0)
            if x is not None:
                vistos[ruta] = otros + [(x, x + dur)]
                elegidas[i] = (elegidas[i][0], round(x, 3), elegidas[i][2])
                r["trozo"] += 1
                continue
        elif (i in (pz_i[0], pz_i[-1]) or _mejora_n(2536)) and _mejora_n(2528):
            # (22-dic, mejora 2528) el trozo de una toma PARTIDA por un inserto (la toma sigue tras el plano de corte):
            # el primero o el último de su pieza se corre hasta 3 s hacia fuera, sin pisar lo demás de su toma
            # (2536) el de EN MEDIO de una toma partida en tres también se corre, a un lado y al otro
            sentidos = (1,) if i == pz_i[-1] else ((-1,) if i == pz_i[0] else (-1, 1))
            otros = [(a, b) for (a, b) in vistos.get(ruta, []) if abs(a - ini) > 1e-3]
            x = None
            corridos = []                            # (2536) hasta 8 s hacia fuera (antes 3), y el menos malo
            for sentido in sentidos:
                for k in range(1, (CORRER_PASOS if _mejora_n(2536) else 12) + 1):
                    c = ini + sentido * 0.25 * k
                    if c < 0 or c + dur > largo - 0.05 or any(c < b + 0.05 and c + dur > a - 0.05 for a, b in otros):
                        break
                    corridos.append(c)
                    if limpio(it, c, dur):
                        x = c
                        break
                if x is not None:
                    break
            if x is None and menos and _mejora_n(2536) and menos[1](it, ini, dur, v):
                x = next((c for c in corridos[1::2] if menos[0](it, c, dur)), None)
                r["menos"] = r.get("menos", 0) + (1 if x is not None else 0)
            if x is not None:
                vistos[ruta] = otros + [(x, x + dur)]
                elegidas[i] = (elegidas[i][0], round(x, 3), elegidas[i][2])
                r["trozo"] += 1
                continue
        if i in fijos:
            r["quedan"] += 1
            r.setdefault("cuales", []).append(i)
            continue
        partida = 1 if pz_i[0] < i < pz_i[-1] else 0
        if suelto or len(piezas.get(ruta, [])) + partida <= USOS_TOMA:      # 2) otra toma de su momento
            antes = (elegidas[i], copy.deepcopy(piezas), copy.deepcopy(vistos))
            hecho = False
            otras = _mejora_n(2536)                  # (2536) si el juez no quiere la que entra, prueba OTRA toma
            rechazadas = set()
            for hg in holguras:
                for _vez in range(OTRA_TOMA_PRUEBAS if otras else 1):
                    if not _otra_de_su_momento(plan, elegidas, i, piezas, vistos, momento_de, fotos, cronologico,
                                               vertical, piso, hg,
                                               (lambda v_: v_.get("ruta") not in rechazadas) if rechazadas else None):
                        break
                    nv = elegidas[i]
                    if not juicio(nv[0] or {}, float(nv[1] or 0.0), float(nv[2] or 0.0))["malo"]:
                        hecho = True
                        break
                    if otras:
                        rechazadas.add((nv[0] or {}).get("ruta"))
                    elegidas[i] = antes[0]           # el juez tampoco la quiere: como estaba, y a probar otra
                    piezas.clear()
                    piezas.update(copy.deepcopy(antes[1]))
                    vistos.clear()
                    vistos.update(copy.deepcopy(antes[2]))
                if hecho:
                    break
            if hecho:
                r["toma"] += 1
                continue
        if not seguir:
            r["quedan"] += 1
            continue
        hecho = False                                # 3) el plano de al lado sigue: un corte menos
        # (2536) el apoyo malo metido ENTRE dos trozos seguidos de una misma toma (A-apoyo-A): la toma A sigue de
        # corrido (VISTO en el XV 13-dic, Horizontal 1 y 2: la 020 —un salón casi vacío, de espaldas— cortaba el vals
        # y la pista de baile, y no había otra toma de esa hora)
        if _mejora_n(2536) and 0 < i < len(elegidas) - 1 and (i - 1) not in fotos and (i + 1) not in fotos:
            ita, inia, dura = elegidas[i - 1]
            ita, inia, dura = (ita or {}), float(inia or 0.0), float(dura or 0.0)
            ra = ita.get("ruta")
            pz_a = next((pz for pz in piezas.get(ra, []) if (i - 1) in pz), [])
            x = inia + dura
            if ra and ra != ruta and ita.get("tipo") in ("video", "dron") and (i + 1) in pz_a \
                    and abs(float(elegidas[i + 1][1] or 0.0) - (x + dur)) < 0.3:
                a_j = float(elegidas[pz_a[0]][1] or 0.0)
                b_j = float(elegidas[pz_a[-1]][1] or 0.0) + float(elegidas[pz_a[-1]][2] or 0.0)
                if b_j - a_j <= SIGUE_INSERTO_MAX_S and (limpio(ita, x, dur) or limpio(ita, x, dur, False)):
                    sale_de_su_pieza(i, ruta)
                    vistos[ruta] = [(a, b) for (a, b) in vistos.get(ruta, []) if abs(a - ini) > 1e-3]
                    pz_a.append(i)
                    pz_a.sort()
                    vistos.setdefault(ra, []).append((x, x + dur))
                    elegidas[i] = (elegidas[i - 1][0], round(x, 3), elegidas[i][2])
                    r["sigue"] += 1
                    continue
        for paso, estricto in ((-1, True), (1, True), (-1, False), (1, False)):
            j = i + paso
            if not (0 <= j < ultimo) or j in fotos:
                continue
            itj, inij, durj = elegidas[j]
            itj, inij, durj = (itj or {}), float(inij or 0.0), float(durj or 0.0)
            rj = itj.get("ruta")
            if itj.get("tipo") not in ("video", "dron") or not rj or rj == ruta:
                continue
            pz_j = next((pz for pz in piezas.get(rj, []) if j in pz), [j])
            a_j = float(elegidas[pz_j[0]][1] or 0.0)
            b_j = float(elegidas[pz_j[-1]][1] or 0.0) + float(elegidas[pz_j[-1]][2] or 0.0)
            if (b_j - a_j) + dur > SIGUE_MAX_S or (paso < 0 and pz_j[-1] != j) or (paso > 0 and pz_j[0] != j):
                continue
            x = b_j if paso < 0 else a_j - dur
            if x < 0 or x + dur > float(itj.get("dur") or 0.0) - 0.05:
                continue
            if any(x < b + TROZO_SEPARA_S and x + dur > a - TROZO_SEPARA_S
                   for a, b in vistos.get(rj, []) if not (a >= a_j - 1e-3 and b <= b_j + 1e-3)):
                continue
            if not limpio(itj, x, dur, estricto):
                continue
            sale_de_su_pieza(i, ruta)
            vistos[ruta] = [(a, b) for (a, b) in vistos.get(ruta, []) if abs(a - ini) > 1e-3]
            for pz in piezas.get(rj, []):
                if j in pz:
                    pz.append(i)
                    pz.sort()
            vistos.setdefault(rj, []).append((x, x + dur))
            elegidas[i] = (elegidas[j][0], round(x, 3), elegidas[i][2])
            r["sigue"] += 1
            hecho = True
            break
        if not hecho:
            r["quedan"] += 1
            r.setdefault("cuales", []).append(i)
    return r


TROZO_PISA_S = 0.2       # (12-dic) dos planos de la misma toma que comparten más que esto enseñan lo mismo dos veces
TROZO_SEPARA_S = 0.5     # el que se mueve queda al menos esto lejos de lo que ya salió de su toma


def sin_trozo_repetido(plan, elegidas, fotos=(), paso=0.25):
    """(12-dic, la persona: «que los videos sean mejor armados»; VISTO en seco en TRAILER PLANTILLA 5 con la boda
    del 14-nov: la toma 022 en dos planos, 1,2-2,2 s y 0,8-4,8 s —los mismos cuadros dos veces y el segundo metido en
    lo que su nombre manda recortar— y la 007 igual) Tras todos los cambios de elegir_tomas (la anterior otra vez si un
    hueco no halla tramo, emoción, variedad, dron...), los planos de una toma que se pisan se colocan OTRA VEZ juntos
    en sus tramos buenos (Planificador.utiles): el más largo primero, cada uno lo más cerca de donde estaba y lejos
    (TROZO_SEPARA_S) de los ya puestos; el que no cabe se queda donde estaba. Solo se aplica si lo repetido baja.
    Cambia elegidas en su sitio y devuelve (cuántos dejaron de repetir, cuántos salieron de un borde malo)."""
    # (14-dic) por PIEZAS (piezas_por_toma): el A-apoyo-A del corte de ida y vuelta se mueve entero; moverlo por mitades
    # lo volvía dos sitios de la toma (usos_reales)
    por_ruta = piezas_por_toma(elegidas, fotos)

    def ventana(pz, x=None):
        a0 = float(elegidas[pz[0]][1] or 0.0)
        b0 = float(elegidas[pz[-1]][1] or 0.0) + float(elegidas[pz[-1]][2] or 0.0)
        return (a0, b0) if x is None else (x, x + b0 - a0)

    def mover(pz, x):
        d = x - float(elegidas[pz[0]][1] or 0.0)
        for i in pz:
            elegidas[i] = (elegidas[i][0], round(float(elegidas[i][1] or 0.0) + d, 3), elegidas[i][2])

    def pisado(ventanas):
        return sum(max(0.0, min(b1, b2) - max(a1, a2)) for k, (a1, b1) in enumerate(ventanas)
                   for a2, b2 in ventanas[k + 1:])

    movidos, bordes = 0, 0
    for ruta, piezas in por_ruta.items():
        antes = [ventana(pz) for pz in piezas]
        if len(piezas) < 2 or pisado(antes) <= TROZO_PISA_S:
            continue
        it = elegidas[piezas[0][0]][0]
        try:
            buenos = plan.utiles(it)
        except Exception:
            buenos = [(0.0, float(it.get("dur") or 0.0))]
        nuevo, puestos = {}, []
        for n in sorted(range(len(piezas)), key=lambda n: -(antes[n][1] - antes[n][0])):
            ini, dur = antes[n][0], antes[n][1] - antes[n][0]
            libres = restar_tramos(buenos, [(a - TROZO_SEPARA_S, b + TROZO_SEPARA_S) for a, b in puestos])
            cands = [a + paso * k for a, b in libres if b - a >= dur for k in range(int((b - a - dur) / paso) + 1)]
            if cands:
                ini = min(cands, key=lambda x: abs(x - ini))
            nuevo[n] = ini
            puestos.append((ini, ini + dur))
        if pisado([ventana(pz, nuevo[n]) for n, pz in enumerate(piezas)]) + 1e-6 >= pisado(antes):
            continue                                 # no mejora: como estaba
        for n, pz in enumerate(piezas):
            if abs(nuevo[n] - antes[n][0]) > 0.05:
                mover(pz, nuevo[n])
                movidos += len(pz)
    # (12-dic, VISTO en PLANTILLA 4: la 007 en 0,3-5,1 s con sus tramos buenos en 2,5-9,0 —su nombre: «RECORTAR 0-2 S»)
    # juntar cortes de la misma toma o el corte de ida y vuelta alargan un plano sin mirar los BORDES malos de su toma
    # (arranque malo, final malo, acomodando la cámara): se corre hacia dentro si cabe sin pisar otro plano de la toma.
    # Solo los bordes: dentro, la fiesta de noche usa a propósito un criterio más suelto (_tramos_vivo).
    for ruta, piezas in por_ruta.items():
        it = elegidas[piezas[0][0]][0]
        try:
            buenos = plan.utiles(it)
        except Exception:
            continue
        if not buenos:
            continue
        lo, hi = buenos[0][0], buenos[-1][1]
        for n, pz in enumerate(piezas):
            ini, b0 = ventana(pz)
            dur = b0 - ini
            if hi - lo < dur or (ini >= lo - 0.1 and b0 <= hi + 0.1):
                continue
            x = min(max(ini, lo), hi - dur)
            otros = [ventana(q) for m, q in enumerate(piezas) if m != n]
            if all(min(b, x + dur) - max(a, x) <= TROZO_PISA_S for a, b in otros):
                mover(pz, x)
                bordes += len(pz)
    # (mejora 2031, VISTO en la hoja de Horizontal 2 de la boda 5-dic: la 070 de 52,5 a 58,5 s —su nombre: «RECORTAR
    # 53,5-90 S (AL PISO O SIN GENTE Y MOVIDA)»—, 5 s de pasto en plena ceremonia: el corte de ida y vuelta la alargaba)
    # también lo malo de EN MEDIO: un plano que enseña más de RECORTE_TOLERA_S de lo que se ve mal de su toma se corre al
    # sitio más cercano donde no lo enseña (la pieza entera, sin pisar otro plano de la toma); si no hay, se queda. La
    # fiesta no: de noche usa a propósito un criterio más suelto (_tramos_vivo)
    if _mejora_2031():
        for ruta, piezas in por_ruta.items():
            it = elegidas[piezas[0][0]][0]
            if it.get("tipo") in ("foto", "dron"):
                continue
            try:
                buenos = plan.utiles(it)
            except Exception:
                continue
            largo = float(it.get("dur") or 0.0)
            if not buenos or not largo:
                continue
            for n, pz in enumerate(piezas):
                a0, b0 = ventana(pz)
                if _momento_en(it, a0) == "FIESTA":
                    continue
                trozos = [(float(elegidas[i][1] or 0.0) - a0, float(elegidas[i][2] or 0.0)) for i in pz]

                def malo(x):
                    return sum(d - sum(max(0.0, min(b, x + r + d) - max(a, x + r)) for a, b in buenos)
                               for r, d in trozos)
                if malo(a0) <= RECORTE_TOLERA_S:
                    continue
                otros = [ventana(q) for m, q in enumerate(piezas) if m != n]
                mejor, x = None, 0.0
                while x + (b0 - a0) <= largo + 1e-6:
                    if (mejor is None or abs(x - a0) < abs(mejor - a0)) and malo(x) <= RECORTE_TOLERA_S \
                            and all(min(b, x + b0 - a0) - max(a, x) <= TROZO_PISA_S for a, b in otros):
                        mejor = x
                    x += paso
                if mejor is not None:
                    mover(pz, mejor)
                    bordes += len(pz)
    return movidos, bordes


def restar_tramos(tramos, quitar):
    """[(a, b)] menos [(a, b)]: lo que queda de los tramos sin lo que se quita."""
    out = list(tramos)
    for q0, q1 in quitar:
        nuevo = []
        for a, b in out:
            if q1 <= a or q0 >= b:
                nuevo.append((a, b))
                continue
            if q0 > a:
                nuevo.append((a, q0))
            if q1 < b:
                nuevo.append((q1, b))
        out = nuevo
    return out


# ------------------------------------------------------------------------------- EL MOVIMIENTO DE LA REFERENCIA
# (5-dic, la persona: «me interesa entregar reels bonitos… si es una plantilla que me gustó, tienes que analizarla y
# adaptarla para que el material entre ahí. Eso es en sí tu trabajo») Lo que hace bonita una plantilla no es solo QUÉ
# se ve y CUÁNTO dura cada plano, también CÓMO SE MUEVE la cámara: un paneo que sigue al anterior, un plano quieto
# entre dos que se mueven. plantilla_ref.movimientos mide cada plano de la referencia ([dx, dy, zoom], px por cuadro)
# con la misma medida que el barrido del material (vista["pan"], cada 0,5 s). Aquí, cada hueco busca DENTRO DE SU MISMA
# TOMA (no cambia lo elegido por momento, emoción ni variedad) el tramo que se mueve como su plano: quieto si la
# referencia está quieta, hacia el mismo lado si la referencia panea o sube. Sin perder calidad (MOV_CALIDAD) ni pisar
# lo que ya usa otro hueco. Lo calcado y el último plano (la festejada) no se tocan.
MOV_PARECE = 0.55        # un hueco que ya se parece esto, se deja
MOV_MEJORA = 0.3         # el tramo nuevo tiene que parecerse al menos esto más
MOV_CALIDAD = 0.9        # y valer al menos esto de lo que valía el elegido
MOV_MOVIDA = 2.0         # px por cuadro: con la referencia quieta, esto de barrido ya no se parece nada
MOV_PASO_S = 0.25
MOV_OTRA_TOMA = 0.4      # tan poco parecido sin arreglo en su toma: se busca otra toma de su momento
MOV_OTRA_PARECE = 0.7    # que se parezca al menos esto y valga MOV_CALIDAD de la elegida
VERTICAL_ESCALA = 1920.0 / 1080.0    # una toma horizontal en un reel 9:16 se ve agrandada: su paneo, también


def mov_parecido(m, r):
    """0-1: cuánto se parece el movimiento m (dx, dy) al de la referencia r (dx, dy[, zoom])."""
    import plantilla_ref
    q = plantilla_ref.MOV_QUIETA
    rm, mm = math.hypot(r[0], r[1]), math.hypot(m[0], m[1])
    if rm < q:
        if len(r) > 2 and abs(r[2]) >= q:           # la referencia se acerca o se aleja: sin dirección que copiar
            return 1.0 if mm < MOV_MOVIDA else 0.5
        return max(0.0, 1.0 - max(0.0, mm - q) / MOV_MOVIDA)
    if mm < 0.6 * q:
        return 0.15                                 # la referencia se mueve y la toma está quieta
    cos = (m[0] * r[0] + m[1] * r[1]) / (mm * rm)
    return max(0.0, cos) * (0.5 + 0.5 * min(mm, rm) / max(mm, rm))


def _mov_tramo(v, ini, dur, escala, paso=0.5):
    pan = (v.get("vista") or {}).get("pan") or []
    a, b = int(ini / paso), int(math.ceil((ini + dur) / paso))
    trozo = [q for q in pan[a:b] if q and len(q) >= 2]
    if not trozo:
        return None
    return (escala * sum(q[0] for q in trozo) / len(trozo), escala * sum(q[1] for q in trozo) / len(trozo))


def como_se_mueve(plan, elegidas, huecos, momento_de, info, fijos=(), log=None):
    """Mueve en su sitio el inicio de cada toma para que se mueva como su plano de la referencia. Devuelve
    (cuántos, parecido medio antes, después) o (0, None, None) si la plantilla no tiene el movimiento medido."""
    import plantilla_ref
    if info.get("mov") != plantilla_ref.MOV_V and info.get("carpeta"):
        try:                                        # se mide una vez (0,3 s) y queda en su info.json
            ref = [os.path.join(info["carpeta"], f) for f in os.listdir(info["carpeta"])
                   if f.lower().startswith("referencia.")]
            if ref and plantilla_ref.movimientos(info, ref[0], log):
                plantilla_ref._guardar_info(info)
        except Exception:
            pass
    if not any(h.get("mov") for h in huecos):
        return 0, None, None
    paso = float(getattr(elegir_tomas, "paso_calidad", 0.5) or 0.5)
    por_ruta = {v["ruta"]: v for v in getattr(plan, "vids", [])}
    vertical = bool(info.get("vertical", True))
    antes, ahora, n = [], [], 0
    for i, (it, ini, dur) in enumerate(list(elegidas)):
        r = huecos[i].get("mov") if i < len(huecos) else None
        v = por_ruta.get(it.get("ruta"))
        if not r or v is None or v.get("tipo") not in ("video",) or not (v.get("vista") or {}).get("pan"):
            continue
        escala = VERTICAL_ESCALA if vertical and v.get("horizontal", True) else 1.0
        m0 = _mov_tramo(v, ini, dur, escala, paso)
        if m0 is None:
            continue
        p0 = mov_parecido(m0, r)
        antes.append(p0)
        if p0 >= MOV_PARECE or i in fijos or i == len(elegidas) - 1:
            ahora.append(p0)
            continue
        otros = [(e_ini, e_ini + e_dur) for j, (e_it, e_ini, e_dur) in enumerate(elegidas)
                 if j != i and e_it.get("ruta") == it.get("ruta")]
        try:
            rangos = plan.utiles(v, [momento_de[i]] if i < len(momento_de) else None)
            calidad0 = plan.puntaje(v, ini, dur)
        except Exception:
            ahora.append(p0)
            continue
        mejor = None
        for a, b in rangos:
            x = a
            while x + dur <= b + 1e-6:
                if any(x < ob and x + dur > oa for oa, ob in otros):
                    x += MOV_PASO_S
                    continue
                m = _mov_tramo(v, x, dur, escala, paso)
                if m is not None:
                    p = mov_parecido(m, r)
                    if p >= p0 + MOV_MEJORA and (mejor is None or p > mejor[0]):
                        if plan.puntaje(v, x, dur) >= MOV_CALIDAD * calidad0:
                            mejor = (p, x)
                x += MOV_PASO_S
        if mejor is None and p0 < MOV_OTRA_TOMA:
            # (5-dic) ningún tramo de SU toma se mueve así: otra toma de su momento que no salga en esta plantilla,
            # igual de buena y en lo libre (sin lo que ya usaron otras plantillas)
            en_uso = {e[0].get("ruta") for e in elegidas}
            for w in getattr(plan, "vids", []):
                if w.get("tipo") != "video" or w["ruta"] in en_uso or w.get("ladeada") or \
                        not (w.get("vista") or {}).get("pan") or w.get("ruta") in getattr(plan, "otras_plantillas", ()):
                    continue
                esc_w = VERTICAL_ESCALA if vertical and w.get("horizontal", True) else 1.0
                try:
                    rangos_w = plan.libres(w, [momento_de[i]] if i < len(momento_de) else None)
                except Exception:
                    continue
                for a, b in rangos_w:
                    x = a
                    while x + dur <= b + 1e-6:
                        m = _mov_tramo(w, x, dur, esc_w, paso)
                        if m is not None:
                            p = mov_parecido(m, r)
                            if p >= MOV_OTRA_PARECE and (mejor is None or p > mejor[0]) and \
                                    plan.puntaje(w, x, dur) >= MOV_CALIDAD * calidad0:
                                mejor = (p, x, w)
                        x += MOV_PASO_S * 2
        if mejor is None:
            ahora.append(p0)
            continue
        elegidas[i] = (mejor[2] if len(mejor) > 2 else it, round(mejor[1], 2), dur)
        ahora.append(mejor[0])
        n += 1
    if not antes:
        return 0, None, None
    return n, sum(antes) / len(antes), sum(ahora) / len(ahora)


# (5-dic) EL PANEO DE LA REFERENCIA SOBRE UNA TOMA QUIETA: una toma horizontal en un reel 9:16 deja ver solo una
# franja (~32 % del ancho): si su plano de la referencia panea y la toma está quieta, la franja la RECORRE a la misma
# velocidad y hacia el mismo lado (como haría un editor con un keyframe), centrada en lo importante (cam «fija») y sin
# pasar de PANEO_MAX de la franja (lo importante no sale del cuadro). Apagado hasta verlo en DaVinci, como «seguir a
# la persona» (vertical.SEGUIR, el mismo vertical.aplicar_camino): TRAILER_PANEO_FRANJA=1 lo prende.
PANEO_REF = os.environ.get("TRAILER_PANEO_FRANJA") == "1"
# (5-dic, VISTO en DaVinci en BODA 14: el plano de la ceremonia se desliza a la izquierda como la referencia, sin bordes)
# la toma VERTICAL quieta con el movimiento de su plano de la referencia (plan_movimiento): de fábrica;
# TRAILER_MOVIMIENTO_REF=0 lo apaga
MOV_REF = os.environ.get("TRAILER_MOVIMIENTO_REF", "1") != "0"
PANEO_MAX = 0.6
PANEO_MIN = 0.04         # menos recorrido (en fracción de la franja) no se nota: no se pone


def paneos_virtuales(elegidas, info, cams, lentos, vt):
    """Cambia en su sitio cams[k] de «fija» a un camino que panea como el plano k de la referencia. Devuelve cuántos."""
    import plantilla_ref
    q = plantilla_ref.MOV_QUIETA
    n = 0
    W = 108.0 if info.get("vertical", True) else 192.0
    for k, ((it, ini, _d), h) in enumerate(zip(elegidas, info.get("planos") or [])):
        cam = cams[k] if k < len(cams) else None
        r = h.get("mov")
        if not cam or "fija" not in cam or not r or k in lentos or abs(r[0]) < q or abs(r[0]) < abs(r[1]):
            continue
        dur = float(h["fin"]) - float(h["ini"])
        m = _mov_tramo(it, ini, dur, VERTICAL_ESCALA)
        if m is None or math.hypot(m[0], m[1]) >= q:
            continue                              # la toma ya se mueve: no se le suma otro movimiento
        fr = vt.franja(float(it.get("ancho") or 1920), float(it.get("alto") or 1080), 1080, 1920)
        # px por cuadro (10 c/s, W de ancho) -> fracción del ancho del reel por segundo -> fracción de la toma
        v = -(r[0] * 10.0 / W) * fr               # el contenido va a la derecha = la ventana va a la izquierda
        recorrido = max(-PANEO_MAX * fr, min(PANEO_MAX * fr, v * dur))
        if abs(recorrido) < PANEO_MIN * fr:
            continue
        c0 = float(cam["fija"])
        a, b = c0 - recorrido / 2.0, c0 + recorrido / 2.0
        lo, hi = fr / 2.0 + 0.01, 1.0 - fr / 2.0 - 0.01
        if hi - lo < abs(recorrido):
            continue
        corr = max(lo - min(a, b), 0.0) - max(max(a, b) - hi, 0.0)
        cams[k] = {"t": [round(ini, 3), round(ini + dur, 3)], "c": [round(a + corr, 4), round(b + corr, 4)],
                   "paneo_ref": True}
        n += 1
    return n


FUSION_SIN_VISOR = os.environ.get("TRAILER_FUSION_SIN_VISOR", "1") != "0"   # ver armar: 3b en la página Media
# (5-dic, la persona: «mejora los SFX, están muy simples») un whoosh suave del banco (banco_sfx.reel) en cada fundido
# donde la música de la referencia no trae ya uno; TRAILER_SFX_REEL=0 lo apaga (la plantilla suena solo con su música)
SFX_REEL = os.environ.get("TRAILER_SFX_REEL", "1") != "0"
MOV_REF_SIZE = 1.12     # una toma que llena el cuadro: se acerca esto para tener por dónde moverse
MOV_REF_ZOOM_MAX = 0.15  # lo más que se acerca (o aleja) en un plano si la referencia hace zoom


def plan_movimiento(item, ini, hueco, vertical=True):
    """(5-dic) Para una toma QUIETA que llena el cuadro (vertical en el reel, u horizontal en una horizontal) y su plano
    de la referencia que se mueve: {"size": (inicio, fin), "x": (inicio, fin), "y": (inicio, fin)} del Transform
    (Fusion: centro 0-1, y hacia arriba), o None si no hace falta o no se puede."""
    import plantilla_ref
    q = plantilla_ref.MOV_QUIETA
    r = hueco.get("mov")
    if not r:
        return None
    dur = float(hueco["fin"]) - float(hueco["ini"])
    m = _mov_tramo(item, ini, dur, 1.0)
    if m is None or math.hypot(m[0], m[1]) >= q or dur <= 0:
        return None
    W, H = (108.0, 192.0) if vertical else (192.0, 108.0)
    z = r[2] if len(r) > 2 else 0.0
    if abs(z) >= q and abs(z) >= math.hypot(r[0], r[1]):
        cambio = max(-MOV_REF_ZOOM_MAX, min(MOV_REF_ZOOM_MAX, 4.0 * z / W * 10.0 * dur))
        if abs(cambio) < 0.02:
            return None
        s0, s1 = (1.0, 1.0 + cambio) if cambio > 0 else (1.0 - cambio, 1.0)
        return {"size": (s0, s1), "x": (0.5, 0.5), "y": (0.5, 0.5)}
    if math.hypot(r[0], r[1]) < q:
        return None
    tope = 0.9 * (MOV_REF_SIZE - 1.0)
    dx = max(-tope, min(tope, r[0] * 10.0 / W * dur))       # fracción del cuadro que se corre el contenido
    dy = max(-tope, min(tope, r[1] * 10.0 / H * dur))
    if math.hypot(dx, dy) < 0.01:
        return None
    # Fusion: mover el centro a la derecha corre la imagen a la derecha; y crece hacia ARRIBA (la imagen baja si y baja)
    return {"size": (MOV_REF_SIZE, MOV_REF_SIZE), "x": (0.5 - dx / 2.0, 0.5 + dx / 2.0),
            "y": (0.5 + dy / 2.0, 0.5 - dy / 2.0)}


def aplicar_movimiento(x, mov, log=None, fps=None):
    """Pone el movimiento (plan_movimiento) en el clip de la línea: un Transform «MOVIMIENTO REF» de Fusion con un
    keyframe al principio y otro al final (lineal, como un paneo de cámara), después de lo que ya llegue a MediaOut (el
    estabilizador), y lo hace suyo para que llegue al render. True si quedó."""
    try:
        # el 1, como vertical.aplicar_camino: _hacer_suyo exporta el 1 (con el estabilizador) y lo importa como el activo
        comp = x.GetFusionCompByIndex(1) if x.GetFusionCompCount() else None
        comp = comp or x.AddFusionComp()
    except Exception:
        comp = None
    if comp is None:
        return False
    comp.Lock()
    try:
        mi, mo = comp.FindTool("MediaIn1"), comp.FindTool("MediaOut1")
        if mi is None or mo is None:
            return False
        tr = comp.FindTool("MOVIMIENTO_REF")
        if tr is None:
            tr = comp.AddTool("Transform", -32768, -32768)
            tr.SetAttrs({"TOOLS_Name": "MOVIMIENTO_REF"})
            antes = mo.Input.GetConnectedOutput()
            tr.ConnectInput("Input", antes.GetTool() if antes is not None else mi)
            mo.ConnectInput("Input", tr)
        at = comp.GetAttrs() or {}
        f0 = int(at.get("COMPN_RenderStart", 0) or 0)
        f1 = f0 + max(1, int(x.GetDuration() or 1) - 1)
        if fps and _mejora_n(2893):
            # el comp va en cuadros de la TOMA (estabilizar.paso_comp): con una de 30 en una línea de 24 el movimiento se
            # acababa al 80 % del plano y el resto quedaba quieto
            import estabilizar
            _paso, n_c = estabilizar.paso_comp(x, fps, float(mov.get("vel") or 1.0))
            f0 = estabilizar.base_comp(f0)
            f1 = f0 + max(1, int(n_c) - 1)
        tr.Center = comp.XYPath()
        camino = tr.Center.GetConnectedOutput().GetTool()
        camino.X = comp.BezierSpline()
        camino.Y = comp.BezierSpline()
        tr.Size = comp.BezierSpline()
        for entrada, (a, b) in ((camino.X, mov["x"]), (camino.Y, mov["y"]), (tr.Size, mov["size"])):
            entrada.GetConnectedOutput().GetTool().SetKeyFrames({f0 - 2: {1: a}, f0: {1: a}, f1: {1: b}, f1 + 2: {1: b}},
                                                                True)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo poner el movimiento de la referencia (%s)" % ex)
        return False
    finally:
        comp.Unlock()
    import estabilizar
    return estabilizar._hacer_suyo(x, log)


USOS_PLANTILLAS = "usos_plantillas.json"
# (21-dic, mejora 2391) True mientras motor.estructuras_del_resto planea las plantillas que NO están marcadas: su plan va
# a la bóveda, pero no a usos_plantillas.json (los metadatos de cada toma dicen en qué plantillas SALIÓ, no en cuáles
# podría salir)
SOLO_ESTRUCTURA = False
FIRMA_ESTRUCTURA = None      # (mejora 2486) la firma con que motor.estructuras_del_resto planea: va con la estructura


def anotar_usos(info, huecos, elegidas):
    """(1-dic, la persona: «con los metadatos sabes qué toma debería ir ahí») Lo que el armado eligió para cada hueco de
    esta plantilla queda en DATOS/analisis/usos_plantillas.json ({plantilla: [[ruta, segundo de la plantilla, desde de
    la toma, lo que muestra el plano]]}); los metadatos de cada toma lo dicen («PLANTILLA XV 1 en 0:13 (desde 0:02 de la
    toma)»: receta.usos_ref). Calcularlo aparte, sin DaVinci, costaba 227 s por 3 plantillas."""
    if SOLO_ESTRUCTURA:
        estructura_a_la_boveda(info, huecos, elegidas)
        return
    try:
        import rutas
        ruta = os.path.join(rutas.ANALISIS, USOS_PLANTILLAS)
        try:
            with open(ruta, encoding="utf-8") as f:
                todo = json.load(f)
        except (OSError, ValueError):
            todo = {}
        todo[str(info.get("nombre") or "?")] = [
            [it.get("ruta"), round(float(h.get("ini") or 0.0), 2), round(float(ini or 0.0), 2),
             h.get("que") or ", ".join((h.get("etiquetas") or [])[:2])]
            for (it, ini, _d), h in zip(elegidas, huecos) if it and it.get("ruta")]
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta + ".tmp", "w", encoding="utf-8") as f:
            json.dump(todo, f, ensure_ascii=False)
        os.replace(ruta + ".tmp", ruta)
    except Exception:
        pass
    estructura_a_la_boveda(info, huecos, elegidas)


def estructura_a_la_boveda(info, huecos, elegidas):
    """(21-dic, mejora 2391; la persona: «dentro de los metadatos puedes hacer la estructura de todas las plantillas
    horizontales y verticales para que ya solo lo lea el programa») El plan de esta plantilla, plano a plano (en qué
    segundo va, cuánto dura, qué toma, desde dónde, su momento y lo que muestra), queda en la bóveda del evento y junto
    al material (boveda.guardar_estructura). Las tomas van por nombre y tamaño, no por ruta. No lanza nunca."""
    try:
        import boveda
        import rutas
        planos = []
        for k, ((it, ini, dur), h) in enumerate(zip(elegidas, huecos), 1):
            if not it or not it.get("ruta"):
                continue
            try:
                tam = os.path.getsize(it["ruta"])
            except OSError:
                tam = 0
            planos.append({"n": k, "en": round(float(h.get("ini") or 0.0), 2), "dura": round(float(dur or 0.0), 2),
                           "toma": os.path.basename(it["ruta"]), "tam": tam, "desde": round(float(ini or 0.0), 2),
                           "tipo": it.get("tipo") or "", "momento": it.get("momento") or "",
                           "que": h.get("que") or ", ".join((h.get("etiquetas") or [])[:2])})
        if not planos:
            return
        try:
            raices = [r for r in rutas.fuentes() if os.path.isdir(r)]
        except Exception:
            raices = []
        boveda.guardar_estructura(str(info.get("nombre") or "?"), {
            "vertical": bool(info.get("vertical", True)), "automatica": bool(info.get("automatico")),
            "dura": round(float(info.get("dur") or info.get("duracion") or 0.0), 2), "motor": info.get("motor") or "",
            "tomas": len({p["toma"] for p in planos}), "planos": planos,
            **({"firma": FIRMA_ESTRUCTURA} if FIRMA_ESTRUCTURA else {})}, raices)
    except Exception:
        pass


# (26-nov, la persona: «el que analiza las plantillas, que lo analice bien cada detalle, que sea más inteligente»; antes:
# «las plantillas no se acoplan a los cortes y TOMAS») plantilla_ref.tipos_de_plano (TIPOS 2) apunta en cada plano de la
# referencia lo que la IA ve, con las mismas etiquetas con que describe las tomas del evento. Aquí, hueco por hueco, si
# la toma elegida no muestra eso y hay otra BUENA de su mismo momento que sí, se cambia. Lo concreto pesa el doble que
# «quién sale»; «exterior», «risas» y «bancas» no deciden nada.
PESO_ETIQUETA = dict({e: 2.0 for e in ("anillos", "zapatos", "vestido", "traje", "maquillaje", "peinado", "pastel",
                                       "brindis", "beso", "votos", "altar", "sacerdote", "cortejo", "primer_baile",
                                       "baile", "dj", "comida", "mesa", "entrada", "dron", "detalle", "lagrimas")},
                     **{e: 1.0 for e in ("novia", "novio", "festejada", "familia", "grupo", "niños")})
PARECE_BASTA = 0.6                     # con esta parte de lo que pide la referencia, la toma ya se parece: no se toca
PARECE_GANA = 1.0                      # la otra tiene que ganarle al menos por esto (una etiqueta de «quién sale»)
PARECE_CANDIDATAS = 10                 # cuántos tramos buenos de ese largo se le piden al planificador para comparar
PARECE_FUERA = 2.0                     # para traer una toma de OTRO momento del día tiene que ganar por algo concreto


ORDEN_DIA = ("MAQUILLAJE", "IGLESIA", "FIESTA")
def _cercanos(m, zonas):
    """(1-dic) Los momentos con tomas, del más cercano en el día al más lejano (sin m primero si no está): en una
    plantilla de baile, cuando la fiesta no alcanza, antes la iglesia (o la recepción) que el maquillaje. Antes era
    «cualquiera» en el orden del día, y el maquillaje entraba primero."""
    if m not in ORDEN_DIA:
        return list(zonas)
    i = ORDEN_DIA.index(m)
    return sorted(zonas, key=lambda z: (abs(ORDEN_DIA.index(z) - i), -ORDEN_DIA.index(z)))


def _de_a_uno(m, zonas):
    """[[m], [el más cercano], ...]: plan.zona elige lo mejor de TODOS los momentos que recibe; de a uno, manda el orden."""
    return [[m]] + [[z] for z in _cercanos(m, zonas) if z != m]


OTRA_PARTE_S = 10.0             # (1-dic) otra parte de la misma toma: al menos así de lejos de la ya usada


def _momentos_de_estructura(huecos, zonas):
    """[momento por hueco] desde pl["momento_tramo"] de la plantilla, o None si no la trae (o casi no)."""
    ms = [h.get("momento_tramo") for h in huecos]
    if not huecos or sum(1 for m in ms if m in ORDEN_DIA) < 0.8 * len(huecos):
        return None
    out = []
    for m in ms:
        if m not in ORDEN_DIA:
            m = out[-1] if out else "FIESTA"
        if m not in zonas:                            # sin tomas buenas de ese momento: el más cercano que sí tiene
            i = ORDEN_DIA.index(m)
            m = min(zonas, key=lambda z: (abs(ORDEN_DIA.index(z) - i), -ORDEN_DIA.index(z)))
        out.append(m)
    return out


def _resumen_estructura(info):
    try:
        import plantilla_ref
        return plantilla_ref.resumen_estructura(info) or "sin saber"
    except Exception:
        return "?"


# (1-dic) lo que mostraban CLIP (momentos clave) y Florence-2 (qué se ve) de cada foto y toma también cuenta para
# parecerse al plano de la referencia: las fotos de un evento grande no pasan por Gemma y no tenían NINGUNA etiqueta
CLAVE_ETIQUETA = {"vals": "baile", "baile": "baile", "primer baile": "primer_baile", "beso": "beso",
                  "anillos": "anillos", "pastel": "pastel", "brindis": "brindis", "llanto": "lagrimas",
                  "bendicion": "sacerdote"}


def _etiquetas_de(item):
    et = set((item.get("ia") or {}).get("etiquetas") or [])
    if item.get("tipo") == "dron":
        et.add("dron")
    for x in (item.get("ia_tomas") or {}).get("clave") or []:
        if len(x) > 1 and x[1] in CLAVE_ETIQUETA:
            et.add(CLAVE_ETIQUETA[x[1]])
    flo = (item.get("florence") or {}).get("en")
    if flo and not (item.get("ia") or {}).get("escena"):
        try:
            import florence
            import plantilla_ref
            for e in florence.etiquetas(flo):
                if e in plantilla_ref.FLORENCE_A_ETIQUETA:
                    et.add(plantilla_ref.FLORENCE_A_ETIQUETA[e])
        except Exception:
            pass
    return et


def puntos_parecido(ref, item):
    """Cuánto de lo que muestra el plano de la referencia (sus etiquetas) se ve también en la toma."""
    et = _etiquetas_de(item)
    return sum(PESO_ETIQUETA.get(e, 0.0) for e in set(ref) if e in et)


# (30-nov, la persona: «mejora el análisis de plantillas nuevas» y «el armado profesional» con «denis y iris») Además
# de las etiquetas, cuánto SE VE parecida la toma al plano de la referencia: coseno de las huellas de CLIP (plano:
# plantilla_ref.huellas_clip; toma: ia_tomas, Planificador.clip_en). Medido entre cuadros: la misma escena 0,85 o más,
# el mismo tipo de plano (un detalle de manos, un plano abierto de pista) 0,65-0,8, nada que ver 0,4-0,5.
PARECE_CLIP = 2.0                      # puntos (como una etiqueta concreta) si se parece del todo
PARECE_CLIP_DESDE = 0.55               # coseno desde el que empieza a contar ...
PARECE_CLIP_HASTA = 0.85               # ... y desde el que vale PARECE_CLIP entero


def _puntos_clip(hc, plan, item, ini, dur):
    if hc is None or plan is None or not hasattr(plan, "clip_en"):
        return 0.0
    h = plan.clip_en(item, float(ini or 0.0) + dur / 2.0)
    if h is None:
        return 0.0
    s = float(h @ hc)
    return PARECE_CLIP * max(0.0, min(1.0, (s - PARECE_CLIP_DESDE) / (PARECE_CLIP_HASTA - PARECE_CLIP_DESDE)))


CALCAR_MIN = 0.72                      # (30-nov) coseno de CLIP desde el que un instante del evento «es» ese plano
CALCAR_SEPARACION = 0.6                # s entre dos usos de la misma toma
CALCAR_FINO_S = 2.5                    # (30-nov, 2.a vuelta) alrededor del mejor cuadro cada 2 s se busca a 4 c/s...
CALCAR_FINO_FPS = 4.0
CALCAR_FINO_PASO = 0.25                # ...el inicio exacto, de 0,25 en 0,25 s
CALCAR_CANDIDATAS = 4                  # tomas candidatas por plano que se miran fino
CALCAR_FOTO = 0.85                     # una foto del evento entra en vez del video si se parece al menos esto...
CALCAR_FOTO_GANA = 0.03                # ...y le gana al mejor video por esto


REF_HUELLAS_V = 1


def _ref_huellas(ref_video, huecos, franjas, alto_ref, log=print):
    """Huellas de CLIP de 3 instantes (20, 50 y 80 %) de cada plano de la referencia, sin las franjas de cine.
    (5-dic, MEDIDO en BODA 14: 48 s de 69 al elegir las tomas, ~195 ffmpeg en CADA armado, y la referencia no cambia)
    Se guardan una vez en DATOS/plantillas_ref_huellas (nunca en la carpeta de la plantilla: la de fábrica va al repo)."""
    import hashlib
    import numpy as np
    try:
        firma = hashlib.sha1(json.dumps([os.path.basename(ref_video), os.path.getsize(ref_video),
                                         [(round(float(h["ini"]), 3), round(float(h["dur"]), 3)) for h in huecos],
                                         str(franjas or ""), CALCAR_PUNTOS, REF_HUELLAS_V]).encode("utf-8")).hexdigest()
        ruta_g = os.path.join(rutas.DATOS, "plantillas_ref_huellas", firma[:20] + ".npz")
    except (OSError, TypeError, ValueError):
        ruta_g = None
    if ruta_g and os.path.exists(ruta_g):
        try:
            with np.load(ruta_g) as z:
                return {int(k[1:]): z[k] for k in z.files}
        except Exception:
            pass
    out = _ref_huellas_medir(ref_video, huecos, franjas, alto_ref, log)
    if ruta_g and out:
        try:
            os.makedirs(os.path.dirname(ruta_g), exist_ok=True)
            tmp = ruta_g + ".escribiendo.npz"
            np.savez(tmp, **{"h%d" % i: v for i, v in out.items()})
            os.replace(tmp, ruta_g)
        except OSError:
            pass
    return out


def _ref_huellas_medir(ref_video, huecos, franjas, alto_ref, log=print):
    import numpy as np
    import ia_tomas
    import orientacion
    if not ia_tomas._arrancar(log):
        return {}
    m_fr = re.match(r"crop=\d+:(\d+):\d+:(\d+)", str(franjas or ""))
    out = {}
    for i, h in enumerate(huecos):
        ini, dur = float(h["ini"]), float(h["dur"])
        ims = []
        for f in CALCAR_PUNTOS:
            im = orientacion._cuadro(ref_video, ini + dur * f)
            if im is None:
                break
            if m_fr:
                hh = im.shape[0]
                y0 = int(round(int(m_fr.group(2)) / float(alto_ref) * hh))
                im = im[y0:y0 + int(round(int(m_fr.group(1)) / float(alto_ref) * hh))]
            ims.append(np.ascontiguousarray(im))
        if len(ims) == len(CALCAR_PUNTOS):
            hs, _ = ia_tomas._clip(ims)
            if hs is not None:
                out[i] = hs
    return out


def calcar(plan, elegidas, huecos, fps, log=print, info=None):
    """(30-nov, la persona con «denis y iris»: «pule más, por el ejemplo no es igual al resultado: las tomas, la intro,
    los SFX, las transiciones, la calidad». VISTO plano a plano: los cortes, fundidos y blanco y negro caían en su sitio,
    pero las TOMAS no: la referencia abre con los anillos, la mesa y el maquillaje y salía el vestido; 41 de 77 planos
    de la fiesta) Para cada plano de la referencia, el INSTANTE del evento que más se le parece por la imagen (huellas
    de CLIP cada 2 s de cada toma, ia_tomas) dentro de lo que se ve bien (plan.utiles). Primero los planos con el
    parecido más claro; la misma toma puede volver (la referencia también repite), nunca el mismo tramo. Solo cambia si
    el parecido pasa CALCAR_MIN y le gana a lo que había. Devuelve el conjunto de huecos calcados.
    (30-nov, 2.a vuelta, la persona: «compara frame a frame hasta lograr exactamente igual». MEDIDO cuadro a cuadro: con
    la busqueda cada 2 s, parecido medio 0,78 y solo 8 de 77 planos >= 0,90) Ahora: (1) las 4 tomas candidatas por el
    cuadro cada 2 s; (2) en cada una, cuadros a 4 c/s alrededor y el INICIO exacto (de 0,25 en 0,25 s) con el que sus
    cuadros al 20, 50 y 80 % del plano se parecen a los de la referencia; (3) dentro de toda la toma, no solo de lo que
    el filtro de calidad dejo (si el editor lo uso, vale); (4) las fotos del evento tambien: si una se parece mas que
    cualquier video, va la foto (elegir_tomas.fotos_calcadas)."""
    import numpy as np
    calcar.fotos, calcar.vel, calcar.rampa = {}, {}, {}
    try:
        import ia_tomas
        hs = ia_tomas.leer_huellas()
    except Exception:
        return set()
    # (5-dic) el motor de CLIP (~15 s en arrancar) solo si hace falta: las huellas de la referencia quedan guardadas
    # (_ref_huellas) y las de las tomas vienen del análisis; arranca en fino() o al medir la referencia la 1.a vez
    if not hs or plan is None or not ia_tomas.con_clip():
        return set()
    ref_v = [os.path.join(info.get("carpeta") or "", f) for f in os.listdir(info.get("carpeta") or ".")
             if f.lower().startswith("referencia.")] if info and info.get("carpeta") else []
    if not ref_v:
        return set()

    def clave(r):
        try:
            return "%s|%d" % (os.path.basename(r), os.path.getsize(r))
        except OSError:
            return None
    tomas, prohibido = [], {}
    for v in plan.vids:
        k = clave(v["ruta"]) if v.get("tipo") == "video" else None
        if v.get("nombre") in (getattr(plan, "accidentales", None) or []):
            continue                             # (30-nov) grabada por accidente: el armado ya la deja fuera entera
        if k in hs and len(hs[k][0]):
            tomas.append((v, np.asarray(hs[k][0], np.float32), hs[k][1]))
            # (30-nov, la persona: «REGLA DE ORO: ninguna toma torcida o foto») aunque se busque fuera del filtro de
            # calidad, NUNCA un instante que la IA vio de cabeza, al revés, al piso, al techo o tapado (±1,5 s)
            prohibido[v["ruta"]] = [(float(x[0]) - CALCAR_PROHIBIDO_S, float(x[0]) + CALCAR_PROHIBIDO_S)
                                    for x in (v.get("ia") or {}).get("instantes") or []
                                    if len(x) > 3 and x[2] is False and x[3] in CALCAR_MOTIVOS_PROHIBIDOS]
            # (30-nov, la persona viendo la Plantilla 2: «sigues agarrando tomas malas: se ven los tambaleos y cuando
            # apunto arriba y abajo») se buscaba en TODA la toma: tambien en lo que las medidas dejan fuera (temblor,
            # barrido al subir o bajar la camara, desenfocado, quemado, a oscuras). Ahora eso tampoco: las mismas cuentas
            # del armado (Planificador.vista)
            try:
                prohibido[v["ruta"]] += [(float(a), float(b)) for a, b in plan.vista(v)[0]]
            except Exception:
                pass
    fotos = []
    for f in getattr(plan, "fotos", None) or []:
        k = clave(f["ruta"])
        if k in hs and len(hs[k][0]):
            fotos.append((f, hs[k][1][0]))
    if not tomas:
        return set()
    n = min(len(huecos), len(elegidas))
    t0 = time.time()
    # (30-nov) lo calcado se guarda (5 min de CLIP): con las mismas tomas, la misma referencia y los mismos ajustes, se
    # reusa tal cual en el siguiente armado
    import hashlib
    firma = hashlib.sha1(json.dumps([sorted(clave(v["ruta"]) or "" for v, _, _ in tomas),
                                     sorted(clave(f["ruta"]) or "" for f, _ in fotos),
                                     [(round(float(h["ini"]), 2), round(float(h["dur"]), 2)) for h in huecos[:n]],
                                     clave(ref_v[0]), CALCAR_PUNTOS, [str(x) for x in CALCAR_FORMAS], CALCAR_MIN,
                                     CALCAR_FOTO, CALCAR_MOTIVOS_PROHIBIDOS, CALCAR_V]).encode("utf-8")).hexdigest()
    ruta_c = os.path.join(rutas.ANALISIS, "calcar.json")
    try:
        with open(ruta_c, encoding="utf-8") as fh:
            guardado = json.load(fh)
    except Exception:
        guardado = {}
    previo = (guardado.get(info.get("nombre") or "") or {})
    if previo.get("firma") == firma:
        por_clave = {clave(v["ruta"]): v for v, _, _ in tomas}
        por_clave_f = {clave(f["ruta"]): f for f, _ in fotos}
        calcados, sims = set(), []
        for i_s, r in (previo.get("res") or {}).items():
            i = int(i_s)
            if i >= n:
                continue
            if r[0] == "foto" and r[1] in por_clave_f:
                calcar.fotos[i] = por_clave_f[r[1]]
            elif r[0] != "foto" and r[0] in por_clave:
                v, x, forma = por_clave[r[0]], float(r[1]), r[2]
                dur = elegidas[i][2]
                if isinstance(forma, list):
                    calcar.rampa[i] = float(forma[1])
                    elegidas[i] = (v, x, dur)
                elif float(forma) < 1.0:
                    calcar.vel[i] = float(forma)
                    elegidas[i] = (v, max(0.0, x - dur * (1.0 - float(forma)) / 2.0), dur)
                else:
                    calcar.vel[i] = 1.0
                    elegidas[i] = (v, x, dur)
            else:
                continue
            calcados.add(i)
            sims.append(float(r[-1]))
        if log and sims:
            log("  plantilla: %d planos calcados de la referencia (guardados del armado anterior; parecido medio %.2f)."
                % (len(sims), sum(sims) / len(sims)))
        return calcados
    res_g = {}
    R = _ref_huellas(ref_v[0], huecos[:n], info.get("franjas"), info.get("alto") or 1080, log)
    refs = [(i, R[i]) for i in range(n) if i in R and elegidas[i][0].get("tipo") != "dron"]
    mejores = []
    for i, r3 in refs:
        hm = r3.mean(0)
        hm = hm / max(1e-6, float(np.linalg.norm(hm)))
        top = max(float((m @ hm).max()) for _, _, m in tomas)
        mejores.append((top, i, r3, hm))
    mejores.sort(key=lambda x: -x[0])
    usados = {}
    calcados, sims, fotos_puestas = set(), [], set()
    cache = {}

    def fino(v, t, dur):
        """El mejor inicio (parecido, x) de la toma v cerca del segundo t para un plano de dur s."""
        a0 = max(MARGEN_CALCAR, t - CALCAR_FINO_S - dur / 2.0)
        a1 = min(float(v.get("dur") or 0.0) - MARGEN_CALCAR, t + CALCAR_FINO_S + dur / 2.0)
        if a1 - a0 < dur:
            return None
        k = (v["ruta"], round(a0, 2), round(a1, 2))
        if k not in cache:
            if not ia_tomas._arrancar(log):
                return None
            cs = ia_tomas.cuadros_tramo(v["ruta"], a0, a1, CALCAR_FINO_FPS)
            hs_, _ = ia_tomas._clip([c[1] for c in cs]) if cs else (None, None)
            cache[k] = (np.array([c[0] for c in cs]), hs_) if hs_ is not None else None
        return cache[k]
    for top, i, r3, hm in mejores:
        if top < CALCAR_MIN:
            continue
        it0, ini0, dur = elegidas[i]
        cand = []
        for v, ts, m in tomas:
            s = m @ hm
            j = int(np.argmax(s))
            cand.append((float(s[j]), v, float(ts[j])))
        cand.sort(key=lambda c: -c[0])
        mejor = None
        for s0, v, t in cand[:CALCAR_CANDIDATAS]:
            if s0 < CALCAR_MIN:
                break
            f = fino(v, t, dur)
            if f is None:
                continue
            tt, H = f
            # (30-nov, la persona: «tiene speed ramp en algunas tomas y cámara lenta: mira tal cual como se hace»)
            # cada forma de velocidad: normal, lenta entera, o rampa (normal hasta la fraccion fr y luego lenta)
            for forma in CALCAR_FORMAS:
                if forma != 1.0 and _ya_lenta(v):  # (mejora 2002) ya lenta: solo a su velocidad
                    continue

                def fuente(q, fm=forma):          # segundo de la toma (desde x) que se ve en la parte q del plano
                    if fm == 1.0:
                        return q * dur
                    if fm == LENTO_VEL:
                        return q * dur * LENTO_VEL
                    fr = fm[1]
                    return q * dur if q <= fr else fr * dur + (q - fr) * dur * LENTO_VEL
                span = fuente(1.0)
                x = tt[0]
                while x + span <= tt[-1] + 1e-6:
                    if all(x + span + CALCAR_SEPARACION <= u0 or x >= u1 + CALCAR_SEPARACION
                           for u0, u1 in usados.get(v["ruta"], [])) and \
                            all(x + span <= p0 or x >= p1 for p0, p1 in prohibido.get(v["ruta"], [])):
                        idx = [int(np.argmin(np.abs(tt - (x + fuente(q))))) for q in CALCAR_PUNTOS]
                        s = float(np.mean([H[idx[q]] @ r3[q] for q in range(len(CALCAR_PUNTOS))]))
                        s -= 0.0 if forma == 1.0 else CALCAR_LENTO_CASTIGO if forma == LENTO_VEL else CALCAR_RAMPA_CASTIGO
                        if mejor is None or s > mejor[0]:
                            mejor = (s, v, x, forma)
                    x += CALCAR_FINO_PASO
        # una foto del evento que se parezca mas
        fmejor = max(((float(hf @ hm), f) for f, hf in fotos if f["ruta"] not in fotos_puestas),
                     key=lambda c: c[0], default=None)
        if fmejor and fmejor[0] >= CALCAR_FOTO and (mejor is None or fmejor[0] > mejor[0] + CALCAR_FOTO_GANA):
            calcar.fotos[i] = fmejor[1]
            fotos_puestas.add(fmejor[1]["ruta"])
            calcados.add(i)
            sims.append(fmejor[0])
            res_g[str(i)] = ["foto", clave(fmejor[1]["ruta"]), round(fmejor[0], 4)]
            continue
        if mejor is None or mejor[0] < CALCAR_MIN:
            continue
        s, v, x, forma = mejor
        if isinstance(forma, tuple):             # rampa: normal hasta fr y luego lenta (dos clips en armar)
            calcar.rampa[i] = forma[1]
            ini_e, span = float(x), forma[1] * dur + (1 - forma[1]) * dur * LENTO_VEL
        elif forma < 1.0:
            # en lento, armar empieza la fuente en ini + hueco * (1 - vel) / 2: ini para que lo que se ve empiece en x
            calcar.vel[i] = forma
            ini_e, span = max(0.0, float(x) - dur * (1.0 - forma) / 2.0), dur * forma
        else:
            calcar.vel[i] = 1.0
            ini_e, span = float(x), dur
        elegidas[i] = (v, ini_e, dur)
        usados.setdefault(v["ruta"], []).append((float(x), float(x) + span))
        calcados.add(i)
        sims.append(s)
        res_g[str(i)] = [clave(v["ruta"]), round(float(x), 3), list(forma) if isinstance(forma, tuple) else forma,
                         round(s, 4)]
    try:                                         # para el siguiente armado
        guardado[info.get("nombre") or ""] = {"firma": firma, "res": res_g}
        os.makedirs(rutas.ANALISIS, exist_ok=True)
        with open(ruta_c + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(guardado, fh)
        os.replace(ruta_c + ".tmp", ruta_c)
    except Exception:
        pass
    if log and sims:
        log("  plantilla: %d planos calcados de la referencia cuadro a cuadro (%d fotos; parecido medio %.2f; %.0f s)."
            % (len(sims), len(calcar.fotos), sum(sims) / len(sims), time.time() - t0))
    return calcados


calcar.fotos, calcar.vel, calcar.rampa = {}, {}, {}
CALCAR_PUNTOS = (0.1, 0.3, 0.5, 0.7, 0.9)     # partes del plano que se comparan (5: se ve donde cambia la velocidad)
CALCAR_FORMAS = (1.0, 0.5, ("rampa", 0.35), ("rampa", 0.5), ("rampa", 0.65))
CALCAR_RAMPA_CASTIGO = 0.015           # una rampa tiene que parecerse algo mas que la velocidad normal
CALCAR_V = 2                           # sube si cambia como se calca: lo guardado en calcar.json deja de valer
#                                        (2, 30-nov: fuera tambien lo que las medidas descartan: temblor, barrido...)
CALCAR_PROHIBIDO_S = 1.5
CALCAR_MOTIVOS_PROHIBIDOS = ("de_cabeza", "al_reves", "piso", "techo", "tapado", "equipo", "nada")
CALCAR_LENTO_CASTIGO = 0.01           # el lento tiene que parecerse algo mas que el normal para elegirse
MARGEN_CALCAR = 0.3                   # s del principio y el final de cada toma que no se usan (arranque de la camara)


VARIEDAD_CLIP = 0.88                   # (30-nov) dos tomas «se ven igual» desde este coseno de CLIP...
VARIEDAD_VENTANA = 3                   # ... contra las de los huecos de antes
# (16-dic, mejora 2304; la persona: «sí, conéctalo» a las plantillas) o desde el MISMO sitio y ángulo según DINOv2
# (como build_trailers.DINO_MISMO: medido 14 de 19 repeticiones sin falsos; CLIP con su 0,88, 8 de 19). Se SUMA a CLIP
# y solo cuenta si los dos tienen su huella (Planificador.dino_en: None con la mejora apagada o lo analizado antes)
DINO_MISMO = 0.82                      # (17-dic, mejora 2355) el de DINOv3 grande (build_trailers.DINO_MISMO)


def _huellas_en(plan, it, t):
    """(huella de CLIP, huella de DINOv2) de la toma en el segundo t; cada una o None."""
    h = plan.clip_en(it, t)
    d = plan.dino_en(it, t) if hasattr(plan, "dino_en") else None
    return h, d


def _repite(hd, cerca):
    """¿(clip, dino) se ve igual (CLIP >= VARIEDAD_CLIP) o desde el mismo sitio (DINOv2 >= DINO_MISMO) que alguna de
    `cerca` [(clip, dino)]?"""
    h, d = hd
    for o, od in cerca:
        if h is not None and o is not None and float(h @ o) >= VARIEDAD_CLIP:
            return True
        if d is not None and od is not None and float(d @ od) >= DINO_MISMO:
            return True
    return False


SEGUIDA_VENTANA = 2            # (5-dic) la misma toma no vuelve en los 2 huecos siguientes
MISMO_PLANO_REF = 0.92         # parecido CLIP entre dos planos de la referencia para ser el MISMO plano (no un corte)


def sin_seguidas(plan, elegidas, huecos, momento_de, fps, rng):
    """(5-dic, la persona: «los cortes tampoco están bien»; MEDIDO en BODA 14: 11 s de la MISMA toma —la novia en el
    balcón— donde la referencia cambia de plano 5 veces: los cortes caían en su sitio pero no se veían) Si un hueco
    lleva la misma toma que uno de los SEGUIDA_VENTANA anteriores, va otra de su momento que no esté cerca; si no hay,
    otra de cualquier momento. No se toca si la referencia también sigue en el mismo plano (CLIP ≥ MISMO_PLANO_REF) ni
    las aéreas que abren. Devuelve cuántos cambió."""
    import plantilla_ref
    import numpy as np
    cambios = 0
    usadas = {}
    for it, _i, _d in elegidas:
        usadas[it.get("ruta")] = usadas.get(it.get("ruta"), 0) + 1
    for i in range(1, len(elegidas)):
        it, ini, dur = elegidas[i]
        antes = {elegidas[j][0].get("ruta") for j in range(max(0, i - SEGUIDA_VENTANA), i)}
        if it.get("ruta") not in antes:
            continue
        prev = elegidas[i - 1][0].get("ruta")
        cerca = set(antes)                       # la nueva tampoco puede ser la del hueco siguiente
        if i + 1 < len(elegidas):
            cerca.add(elegidas[i + 1][0].get("ruta"))
        if it.get("ruta") == prev and i < len(huecos):
            a, b = plantilla_ref.clip_de(huecos[i - 1]), plantilla_ref.clip_de(huecos[i])
            if a is not None and b is not None and float(np.dot(a, b)) >= MISMO_PLANO_REF:
                # la referencia también sigue en el mismo plano: la toma SIGUE hacia adelante (MEDIDO en BODA 14: tras
                # el corte volvía 0,5 s atrás y se veía lo mismo dos veces)
                ini_p, dur_p = float(elegidas[i - 1][1] or 0.0), float(elegidas[i - 1][2])
                if float(it.get("dur") or 0.0) >= ini_p + dur_p + dur:
                    elegidas[i] = (it, ini_p + dur_p, dur)
                continue
        m = momento_de[i] if i < len(momento_de) else None
        otros = [z for z in ("MAQUILLAJE", "IGLESIA", "FIESTA") if z != m]
        mejor = None
        for momentos in ([m] if m else [], otros):
            if not momentos:
                continue
            try:
                piezas, _r = plan.zona(momentos, int(round(dur * fps * 3)), (dur, dur * 1.0001), rng, True)
            except Exception:
                piezas = []
            cand = [p for p in piezas if p.get("tipo") != "foto" and (p.get("item") or {}).get("ruta")
                    and p["item"]["ruta"] not in cerca and p["item"].get("tipo") != "dron"
                    and p.get("dur_f", 0) >= int(dur * fps) - 1]
            if cand:                             # la menos usada primero (otra toma, no la misma de siempre)
                mejor = min(cand, key=lambda p: usadas.get(p["item"]["ruta"], 0))
                break
        if mejor is None:
            # (5-dic, MEDIDO en BODA 13 y 14: la zona no daba otra y quedaba la misma toma tras el corte) cualquier toma
            # del evento que no esté cerca y dure lo que pide el hueco, la menos usada (de su momento primero)
            libres = [v for v in getattr(plan, "vids", []) if v.get("ruta") and v["ruta"] not in cerca
                      and v.get("tipo") not in ("dron", "foto") and float(v.get("dur") or 0.0) >= dur + 0.4]
            if libres:
                v = min(libres, key=lambda v_: (v_.get("momento") != m, usadas.get(v_["ruta"], 0)))
                mejor = {"item": v, "ini": max(0.0, (float(v.get("dur") or 0.0) - dur) / 2.0)}
        if mejor is None:
            continue
        usadas[it.get("ruta")] = max(0, usadas.get(it.get("ruta"), 1) - 1)
        usadas[mejor["item"]["ruta"]] = usadas.get(mejor["item"]["ruta"], 0) + 1
        elegidas[i] = (mejor["item"], float(mejor.get("ini") or 0.0), dur)
        cambios += 1
    return cambios


RANGO_DIA = {"MAQUILLAJE": 0, "IGLESIA": 1, "FIESTA": 2}


def en_orden_del_dia(elegidas, huecos, momento_de, fijos=(), plan=None):
    """(5-dic, MEDIDO en las 14 BODA: «F C F C C F F C F C» en BODA 5, ceremonia y fiesta alternadas: con 14 plantillas
    del mismo evento las tomas de un momento se gastan y entran las del momento vecino donde caiga) Dentro de cada tramo
    de huecos del MISMO momento (el de la plantilla), las tomas van por el orden del día (orden estable: lo demás que se
    decidió —variedad, emoción— queda). No se mueven el primero, el último (el cierre), las aéreas, las fotos ni los
    calcados; cada toma tiene que dar para su hueco nuevo; nunca dos veces seguidas la misma toma. Devuelve cuántos
    cambió."""
    n = len(elegidas)

    def movible(i, ultimo=False):
        it = elegidas[i][0]
        return ((0 < i < n - 1 or (ultimo and i == n - 1)) and i not in fijos and it.get("tipo") not in ("dron", "foto")
                and it.get("ruta") and it.get("momento") in RANGO_DIA)

    # (VISTO en BODA 2, 5, 8 y 12: después de la fiesta, el último plano volvía al maquillaje o a la ceremonia: el cierre
    # con ella no halló toma libre de su momento) el último entra al orden si va antes en el día que los de su tramo
    ult_entra = False
    if n > 2 and movible(n - 1, True):
        rango_u = RANGO_DIA[elegidas[n - 1][0]["momento"]]
        m_u = momento_de[n - 1] if n - 1 < len(momento_de) else None
        antes = [RANGO_DIA[elegidas[i][0]["momento"]] for i in range(n - 1) if movible(i)
                 and (i >= len(momento_de) or momento_de[i] == m_u)]
        ult_entra = bool(antes) and rango_u < max(antes)

    def cabe(it, ini, dur):
        largo = float(it.get("dur") or 0.0)
        if largo and largo < dur + 0.05:
            return None
        if plan is not None and _mejora_2308():     # (2308) en un hueco más largo, su parte buena
            x = _ini_en_lo_bueno(plan, it, ini, dur)
            if x is not None:
                return x
        return max(0.0, min(float(ini or 0.0), largo - dur - 0.05)) if largo else float(ini or 0.0)
    cambios = 0
    k = 0
    while k < n:
        j = k
        while j + 1 < n and j + 1 < len(momento_de) and momento_de[j + 1] == momento_de[k]:
            j += 1
        pos = [i for i in range(k, j + 1) if movible(i, ult_entra)]
        k = j + 1
        if len(pos) < 2:
            continue
        tomas = [elegidas[i] for i in pos]
        if any(elegidas[i][0].get("ruta") == elegidas[i + 1][0].get("ruta") for i in pos if i + 1 in pos):
            continue                                 # la toma que SIGUE tras el corte (sin_seguidas): ese tramo, igual
        tope_r = max(RANGO_DIA[e[0]["momento"]] for e in tomas)
        # (el cierre) de lo último del día, la festejada al final
        nuevas = sorted(tomas, key=lambda e: (RANGO_DIA[e[0]["momento"]],
                                              (n - 1) in pos and RANGO_DIA[e[0]["momento"]] == tope_r
                                              and bool(e[0].get("prota"))))
        if [id(e) for e in nuevas] == [id(e) for e in tomas]:
            continue
        # nunca la misma toma seguida: si quedan dos juntas, la segunda se cambia con la siguiente del mismo momento
        for a in range(1, len(nuevas)):
            if nuevas[a][0].get("ruta") == nuevas[a - 1][0].get("ruta"):
                b = next((b for b in range(a + 1, len(nuevas)) if nuevas[b][0].get("ruta") != nuevas[a][0].get("ruta")
                          and nuevas[b][0]["momento"] == nuevas[a][0]["momento"]), None)
                if b is not None:
                    nuevas[a], nuevas[b] = nuevas[b], nuevas[a]
        puestas = []
        for i, e in zip(pos, nuevas):
            ini = cabe(e[0], e[1], float(huecos[i]["dur"]))
            if ini is None:
                break
            puestas.append((i, (e[0], ini, float(huecos[i]["dur"]))))
        else:
            vecinos_ok = all(elegidas[i - 1][0].get("ruta") != e[0].get("ruta") or (i - 1) in pos
                             for i, e in puestas) and all(i + 1 >= n or (i + 1) in pos or
                                                          elegidas[i + 1][0].get("ruta") != e[0].get("ruta")
                                                          for i, e in puestas)
            if not vecinos_ok:
                continue
            for (i, e), viejo in zip(puestas, tomas):
                if e[0] is not elegidas[i][0]:
                    cambios += 1
                elegidas[i] = e
    return cambios


def _instante(it, ini):
    """Segundos (desde el año 1) del instante que muestra el plano: la hora de su archivo + el segundo de la toma.
    None si el archivo no trae hora."""
    import datetime
    try:
        dt = datetime.datetime.fromisoformat(str(it["hora"]))
    except (KeyError, TypeError, ValueError):
        return None
    return dt.replace(tzinfo=None).toordinal() * 86400.0 + dt.hour * 3600 + dt.minute * 60 + dt.second \
        + float(ini or 0.0)


# (7-dic, la persona, «este es el orden cronológico»: la lista de lo que pasa en unos XV y en una boda) dentro de cada
# momento del día, en qué orden va lo que ve la IA de las tomas (ia_tomas.FRASES). Lo que no es ninguno va por su hora
# entre los de al lado. Preparación: maquillaje, detalles, vestirse, sesión (por la hora).
ORDEN_MOMENTOS = {
    "xv": {"IGLESIA": ("entrada", "bendicion", "abrazo", "salida"),
           "FIESTA": ("entrada", "discurso", "zapatillas", "corona", "muneca", "vals", "primer baile", "sorpresa",
                      "velas", "brindis", "pastel", "hora loca", "baile")},
    "boda": {"IGLESIA": ("entrada", "votos", "anillos", "arras", "lazo", "bendicion", "firma", "beso", "salida"),
             "FIESTA": ("entrada", "primer baile", "vals", "brindis", "discurso", "pastel", "ramo", "liga",
                        "hora loca", "baile")},
}
CLAVE_CERCA_S = 1.0                    # la clave de un plano: la que la IA vio en su tramo (± esto)
SEGUIDA_MAX_S = 60.0                   # mover un plano más que esto fuera de su hora: mejor la toma corrida
DRON_SEGUIDOS = 2                      # aéreas seguidas como mucho en las automáticas (en orden se juntan todas)
DRON_PISO = 0.25                       # en vez de una aérea de más, vale una toma algo menos buena (mínimo normal 0,20)
ESCENA_S = 180.0                       # una escena: lo grabado en 3 min de reloj (la firma, el corte del pastel…)
ESCENA_PARTE = 0.10                    # como mucho esta parte de los planos en una escena (1 min: 3 de 31; 3 min: 5)
ESCENA_MIN = 3
# (7-dic, la persona viendo las vistas previas: «hay tomas incoherentes, debes analizarlo bien») en las automáticas cada
# plano cuenta la historia de ELLA / ELLOS: menos que esto de festejada (ia_tomas, CLIP) es un plano suelto (el paje,
# la planta del árbol, la señora al teléfono, la mesa de regalos, testigos firmando, invitados): se cambia. MEDIDO en
# 29 tramos de la boda del 28-nov vistos a ojo: los novios 0,55-0,99; lo suelto 0,00-0,48
FESTEJADA_MIN = 0.5
SUELTO_OTRO_HOLGURA = 1.25             # (mejora 2030) un plano sin ellos, de otro momento solo hasta su parte × esto + 1
RECORTE_TOLERA_S = 0.5                 # (mejora 2031) lo que puede pisar de lo que se ve mal el tramo que entra
CIERRE_FESTEJADA = 0.6                 # el último plano, bien de ella / ellos
CIERRE_DESPUES = 0.15                  # el cierre de la festejada: lo que resta cada plano grabado después de él
CIERRE_REPITE = 0.3                    # y lo que resta si su toma ya sale antes (otro tramo, sin pisarlo)


def _momento_en(it, ini):
    for tr in it.get("tramos") or []:
        if len(tr) > 2 and float(tr[0]) <= float(ini or 0.0) < float(tr[1]):
            return tr[2]
    return it.get("momento")


def _clave_en(it, ini, dur):
    """Lo que la IA de las tomas vio en ese tramo (la clave más segura) o None."""
    a, b = float(ini or 0.0) - CLAVE_CERCA_S, float(ini or 0.0) + float(dur or 0.0) + CLAVE_CERCA_S
    vistas = [x for x in (it.get("ia_tomas") or {}).get("clave") or [] if len(x) > 2 and a <= float(x[0]) <= b]
    return max(vistas, key=lambda x: float(x[2] or 0))[1] if vistas else None


def en_orden_cronologico(elegidas, huecos, tipo_evento="xv", plan=None, umbral=0.5):
    """(7-dic, la persona: «debe ser en orden cronológico los videos de las plantillas nuevas que crearás», «y al ritmo
    de la música», y la lista de lo que pasa en unos XV y en una boda) En las plantillas automáticas (automaticas.py)
    TODOS los planos van en el orden en que pasó el día: primero el momento (maquillaje > ceremonia > fiesta), dentro de
    él el paso de ORDEN_MOMENTOS que la IA vio en el plano (entrada, votos, anillos, arras… / zapatillas, corona, vals,
    velas…) y si no vio ninguno, su hora (la del archivo + el segundo de la toma) entre los de al lado. Los huecos no
    cambian de largo: los cortes siguen al golpe de la música; cada plano toma el largo de su nuevo hueco (corrido
    dentro de su toma si hace falta) y uno que no cabe va en el siguiente donde quepa. Nunca la misma toma dos veces
    seguidas. Devuelve cuántos movió."""
    # los huecos de la intro de fotos (foto_intro) no entran: ahí van fotos y se gastaría lo primero del día
    en_orden_cronologico.sueltos = 0
    pos = [i for i in range(min(len(elegidas), len(huecos))) if not huecos[i].get("foto_intro")]
    n = len(pos)
    if n < 2:
        return 0
    # (VISTO con la boda del 28-nov: la «bendición» de las 15:57 iba antes de la «firma» de las 15:32 al ordenar por la
    # lista; y en esa boda la salida fue a las 15:00, antes de la firma civil: cada evento varía) MANDA LA HORA REAL de
    # cada plano (el día pasa en el orden de la lista); la lista solo ubica los planos cuyo reloj es dudoso o no tienen
    pasos = ORDEN_MOMENTOS.get(str(tipo_evento or "xv").lower(), ORDEN_MOMENTOS["xv"])
    datos = {}                                       # id(plano) -> (momento, clave, paso o None, hora fiable o None)
    for e in [elegidas[i] for i in pos]:
        m = _momento_en(e[0], e[1])
        c = _clave_en(e[0], e[1], e[2])
        lista = pasos.get(m) or ()
        bruta = _instante(e[0], e[1])
        h = bruta if e[0].get("reloj") != "dudoso" else None
        datos[id(e)] = (m, c, float(lista.index(c)) if c in lista else None, h, bruta)
    fiables = [d for d in datos.values() if d[3] is not None]
    origen = min((d[3] for d in fiables), default=0.0)
    fiab_ev, dud_ev = {}, {}                         # momento -> horas (principio y fin) de las tomas del evento
    fiab_ini = {}                                    # (mejora 2028) momento -> hora de inicio de cada toma fiable
    for v in getattr(plan, "vids", None) or []:
        t_v = _instante(v, 0.0) if v.get("tipo") not in ("foto", "dron") else None
        if t_v is not None:
            m_v = _momento_en(v, 0.0)
            (dud_ev if v.get("reloj") == "dudoso" else fiab_ev).setdefault(m_v, []).extend(
                (t_v, t_v + float(v.get("dur") or 0.0)))
            if v.get("reloj") != "dudoso":
                fiab_ini.setdefault(m_v, []).append(t_v)
    dudosa_en_su_tramo = _mejora_2028()

    def desde_el_anterior(m, lo, hi):
        """(mejora 2028, VISTO en Horizontal 2 de la boda 5-dic: la decoración del salón, grabada a las 10:40 y dada por
        FIESTA, hacía empezar la fiesta antes que la ceremonia y la 085 —el baile de las 15:37, reloj dudoso— caía entre
        los preparativos y la ceremonia) el tramo de un momento empieza en su primera toma fiable grabada DESPUÉS de la
        mitad del momento anterior del día (la mediana de sus inicios: lo grabado en la mañana para otro momento, como la
        decoración, no cuenta), si aun así le queda más de un minuto. MEDIDO en la boda 5-dic: la fiesta pasa de
        10:40-16:16 a 15:07-16:16 (la ceremonia, mediana 12:34)."""
        r = RANGO_DIA.get(m)
        if r is None:
            return lo
        previos = [m2 for m2 in fiab_ini if RANGO_DIA.get(m2, 99) < r and len(fiab_ini[m2]) >= 3]
        if not previos:
            return lo
        anterior = max(previos, key=lambda m2: RANGO_DIA[m2])
        ini_ant = sorted(fiab_ini[anterior])
        mitad = ini_ant[len(ini_ant) // 2]
        nuevo = min((t for t in fiab_ini.get(m) or () if t >= mitad), default=lo)
        return nuevo if lo < nuevo < hi - 60.0 else lo

    def mediana(xs):
        xs = sorted(xs)
        return xs[len(xs) // 2] if xs else None

    def estimar(m, c, p, bruta):
        """La hora de un plano sin reloj fiable: la de los de su misma clave; si no, su lugar entre los de SU cámara
        llevado al tramo de su momento que sí se sabe (VISTO en la boda del 28-nov: la cámara horizontal de reloj dudoso
        venía con horas repartidas a partes iguales, una cada 20 min: su ORDEN vale, la hora no); si no, entre los
        pasos de la lista de su momento; si no, el medio de su momento; si no, por el orden del día."""
        t = mediana([d[3] for d in fiables if c and d[1] == c and d[0] == m])
        if t is not None:
            return t
        if bruta is not None:
            # con TODO el material del evento (VISTO en la de 3 min del 28-nov: con solo los planos elegidos, la
            # iglesia «empezaba» en la firma —el primero fiable puesto— y la H011, la novia con su familia antes de la
            # ceremonia, caía en medio de la firma; y cada plano cambiado movía la hora de todos los dudosos)
            suyas = sorted(dud_ev.get(m) or ()) or \
                sorted(d[4] for d in datos.values() if d[0] == m and d[3] is None and d[4] is not None)
            tramo = sorted(fiab_ev.get(m) or ()) or sorted(d[3] for d in fiables if d[0] == m)
            if tramo:
                lo, hi = tramo[0], tramo[-1]
                if dudosa_en_su_tramo:
                    lo = desde_el_anterior(m, lo, hi)
                    # (mejora 2028) las tomas dudosas del momento, centradas en su tramo y con el espacio que hay entre
                    # ellas (su reloj corre bien aunque no esté en hora); apretadas solo si no caben. Antes se estiraban
                    # a todo el tramo: con UNA sola, su principio y su fin contaban como dos tomas y su primer trozo
                    # caía al empezar el momento; con dos (la 069 de las 12:57 y la 084 de las 13:38, en la boda 5-dic)
                    # la primera iba antes del salón vacío de las 10:36). Si ya caen dentro del tramo, su hora se
                    # queda (la 069, la novia en el altar a las 12:57, salía antes de la entrada de las 12:39)
                    if suyas and lo <= suyas[0] and suyas[-1] <= hi:
                        return bruta
                    if suyas:
                        ancho = suyas[-1] - suyas[0]
                        apriete = min(1.0, (hi - lo) / ancho) if ancho > 1.0 else 1.0
                        return (lo + hi) / 2.0 + (bruta - (suyas[0] + suyas[-1]) / 2.0) * apriete
                if len(suyas) < 2 or suyas[-1] - suyas[0] < 1.0:
                    return (lo + hi) / 2.0
                return lo + (bruta - suyas[0]) / (suyas[-1] - suyas[0]) * (hi - lo)
        if p is not None:
            con = [(d[2], d[3]) for d in fiables if d[0] == m and d[2] is not None]
            antes = [t_ for p_, t_ in con if p_ <= p]
            despues = [t_ for p_, t_ in con if p_ > p]
            if antes:
                return max(antes) + 1.0
            if despues:
                return min(despues) - 1.0
        t = mediana([d[3] for d in fiables if d[0] == m])
        return t if t is not None else origen + RANGO_DIA.get(m, 1) * 4 * 3600.0

    entran = None                                    # (24-dic, mejora 2892) la fachada desde el aire, antes de entrar
    if _mejora_2892():
        try:
            import orden_escenas
            entran = min((t for t in (_instante(v, 0.0) for v in getattr(plan, "vids", None) or [] if v.get("tipo") == "video"
                                      and v.get("reloj") != "dudoso" and ((v.get("der") or {}).get("escena") or {}).get(
                                          "nombre") == "entrada a la iglesia") if t is not None), default=None)
        except Exception:
            entran = None

    def clave(e):
        m, c, p, h, bruta = datos[id(e)]
        if entran is not None and orden_escenas.solo_el_lugar(e[0]):
            return entran - 1.0
        if h is not None:
            return h
        t = estimar(m, c, p, bruta)
        # (7-dic, VISTO en la de 3 min del 28-nov: tres trozos de la H011 —la novia con su familia, cámara de reloj
        # dudoso— quedaron entre la firma de él y la de ella: H011 V034 H011 V035 H011) la hora de lo dudoso es una
        # estimación y la de cada trozo sale un poco distinta: los trozos de una misma toma que caen cerca van JUNTOS,
        # a la hora del primero y en su orden
        grupo = [(t, bruta)]
        for x in orden:
            if x is not e and x[0].get("ruta") == e[0].get("ruta") and id(x) in datos:
                m_x, c_x, p_x, _h, b_x = datos[id(x)]
                t_x = estimar(m_x, c_x, p_x, b_x)
                if abs(t_x - t) <= SEGUIDA_MAX_S:
                    grupo.append((t_x, b_x))
        if len(grupo) == 1 or bruta is None:
            return t
        b0 = min(b for _t, b in grupo if b is not None) if any(b is not None for _t, b in grupo) else bruta
        return min(t_ for t_, _b in grupo) + 0.0001 * (bruta - b0)

    con_lo_bueno = _mejora_2308()

    def cabe(it, ini, dur):
        if it.get("tipo") == "foto":
            return float(ini or 0.0)
        largo = float(it.get("dur") or 0.0)
        if largo and largo < dur + 0.05:
            return None
        if con_lo_bueno:                             # (2308) en un hueco más largo, su parte buena (no se estira a lo malo)
            x = _ini_en_lo_bueno(plan, it, ini, dur)
            if x is not None:
                return x
        return max(0.0, min(float(ini or 0.0), largo - dur - 0.05)) if largo else float(ini or 0.0)

    orden = [elegidas[i] for i in pos]               # (clave junta los trozos de una toma dudosa: mira `orden`)
    orden = sorted(orden, key=clave)
    ruta = lambda k: orden[k][0].get("ruta") if 0 <= k < len(orden) else None
    usadas = {e[0].get("ruta") for e in elegidas}

    def otra_toma(a, t0=None, t1=None, sin_dron=False, a_cualquier_hora=False, otra_parte=False, minimo=None,
                  vale_t=None, otro_momento=False, dudosas=False, solo_momentos=None):
        """(VISTO en la boda del 28-nov: la última toma, de 19:26, en dos trozos seguidos; la única salida era atrasar
        una de 18:57, 29 min fuera de orden) En vez de mover planos: OTRA toma sin usar del mismo momento, grabada
        entre el plano de antes y el de después del trozo a cambiar (orden[a]) —o entre t0 y t1; o a cualquier hora,
        y entonces va a SU lugar del día—, en su mejor tramo del largo del hueco (Planificador.puntaje, desde
        «umbral» o «minimo»). Con otra_parte, también OTRO tramo (que no pise los suyos) de una toma ya puesta una
        sola vez (2 usos por toma, como mucho). vale_t(hora) dice si esa hora sirve; otro_momento: de cualquier
        momento del día; dudosas: también las de reloj dudoso, a la hora que se les estima (hora_en). (puntaje,
        video, segundo) o None."""
        if plan is None or not hasattr(plan, "puntaje"):
            return None
        m = datos[id(orden[a])][0]
        if t0 is None:
            t0 = clave(orden[a - 1]) if a > 0 else clave(orden[a]) - 600.0
        if t1 is None:
            t1 = clave(orden[a + 1]) if a + 1 < len(orden) else clave(orden[a]) + 600.0
        dur = float(huecos[pos[min(a, len(pos) - 1)]]["dur"])
        mejor = None
        piso = umbral if minimo is None else minimo
        # (7-dic, VISTO en la de 3 min de la boda del 27-nov: 25 cambios «sin los novios» traían de vuelta los grupos
        # posando —salen los novios con la familia— y quedaban en 21 %) con el tope de lo posado lleno, ni uno más
        malo_fuera = _mejora_2031()
        n_pos = sum(1 for k, e in enumerate(orden) if k != a and _posado(e[0]))
        sin_posado = n_pos >= max(1, int(math.ceil(TOPE_POSADO_PL * len(orden))))
        for v in getattr(plan, "vids", None) or []:
            suyos = [(float(e[1]), float(e[2])) for e in orden if e[0].get("ruta") == v.get("ruta")]
            # lo que cuenta es lo puesto AHORA (VISTO en la de 3 min del 28-nov: las tomas que un paso anterior quitó
            # —por llenar una escena o por no salir los novios en ese tramo— quedaban vetadas y 6 aéreas seguidas no
            # tenían con qué cambiarse: de 90 videos, 34 libres)
            if not v.get("ruta") or len(suyos) > 1 or (suyos and not otra_parte) \
                    or v.get("tipo") == "foto" or (v.get("reloj") == "dudoso" and not dudosas) \
                    or float(v.get("dur") or 0.0) < dur + 0.6 or (not otro_momento and _momento_en(v, 0.0) != m) \
                    or (solo_momentos is not None and _momento_en(v, 0.0) not in solo_momentos) \
                    or (sin_dron and v.get("tipo") == "dron") or (sin_posado and _posado(v)):
                continue
            x = 0.3
            # (mejora 2031, VISTO en la hoja de Horizontal 2 de la boda 5-dic: la 070 de 52,5 a 58,5 s —su nombre:
            # «RECORTAR 53,5-90 S (AL PISO O SIN GENTE Y MOVIDA)»—, 5 s de pasto) el tramo que entra, sin más de
            # RECORTE_TOLERA_S en lo que se ve mal de su toma (Planificador.utiles). La fiesta no: de noche usa a
            # propósito un criterio más suelto (_tramos_vivo)
            buenos_v = None
            if malo_fuera and _momento_en(v, 0.0) != "FIESTA":
                try:
                    buenos_v = plan.utiles(v)
                except Exception:
                    buenos_v = None
            # (7-dic, VISTO en la de 3 min del 28-nov: la 056, de 154 s, mirada cada 6 s no daba con sus tramos de los
            # novios —los de la serie «festejada» van cada 2 s— y quedaban 4 aéreas seguidas) como mucho cada 2 s
            paso = min(2.0, max(0.5, (float(v["dur"]) - dur) / 24.0)) if a_cualquier_hora else 0.5
            while x + dur <= float(v["dur"]) - 0.3:
                t = hora_en(v, x, dur) if v.get("reloj") == "dudoso" else _instante(v, x)
                if t is not None and (a_cualquier_hora or t0 <= t <= t1) \
                        and (not buenos_v or dur - sum(max(0.0, min(b_u, x + dur) - max(a_u, x))
                                                       for a_u, b_u in buenos_v) <= RECORTE_TOLERA_S) \
                        and all(x + dur + 1.0 <= i0 or x >= i0 + d0 + 1.0 for i0, d0 in suyos) \
                        and (vale_t is None or vale_t(t)) and suya(v, x, dur):
                    try:
                        sc = plan.puntaje(v, x, dur)
                    except Exception:
                        sc = 0.0
                    # (7-dic, VISTO en la de 3 min de la boda del 27-nov: un tercio eran grupos posando para la foto;
                    # «salen los novios» los dejaba pasar) un grupo posando vale la mitad
                    if _posado(v):
                        sc *= POSADO_EMO
                    if sc >= piso and (mejor is None or sc > mejor[0]):
                        mejor = (sc, v, x)
                x += paso
        return mejor

    def suya(v, x, dur, piso=FESTEJADA_MIN):
        """¿El tramo cuenta su historia? (salen la festejada / los novios, o es aéreo, o no se sabe)"""
        f = _festejada(v, x, dur)
        return v.get("tipo") == "dron" or f is None or f >= piso

    def datos_de(v, x, dur):
        """(momento, clave, paso, hora fiable o None, hora del archivo) del tramo, como los de `datos`."""
        m_v = _momento_en(v, x)
        lista_v = pasos.get(m_v) or ()
        c_v = _clave_en(v, x, dur)
        bruta = _instante(v, x)
        return (m_v, c_v, float(lista_v.index(c_v)) if c_v in lista_v else None,
                bruta if v.get("reloj") != "dudoso" else None, bruta)

    def hora_en(v, x, dur):
        """La hora a la que iría el tramo (la estimada si el reloj es dudoso)."""
        m_v, c_v, p_v, h_v, bruta = datos_de(v, x, dur)
        return h_v if h_v is not None else estimar(m_v, c_v, p_v, bruta)

    def poner(k, v, x):
        """La toma v (desde el segundo x) en vez de orden[k], con su momento, su clave y su hora."""
        nuevo = (v, x, orden[k][2])
        datos[id(nuevo)] = datos_de(v, x, orden[k][2])
        orden[k] = nuevo
        usadas.add(v["ruta"])

    # (7-dic, la persona: «sí, arréglalo» a «¿que el video cierre con un plano de los novios en la fiesta?»; VISTO en
    # la boda del 28-nov: en orden cerraba lo último que se grabó, un invitado de las 19:26) el último plano es de la
    # festejada / los novios (prota) en la FIESTA, lo más emotivo de lo último de la fiesta (cada plano grabado después
    # resta CIERRE_DESPUES); lo grabado después de él se cambia por otra toma de antes, para que todo siga en orden
    fin, t_fin = None, None
    ult = orden[-1] if orden else None
    if ult is not None and ult[0].get("tipo") not in ("dron", "foto") and datos[id(ult)][0] == "FIESTA" \
            and suya(ult[0], ult[1], ult[2], CIERRE_FESTEJADA) \
            and (ult[0].get("prota") or _festejada(ult[0], ult[1], ult[2]) is not None):
        fin = ult                                    # ya cierra ella
    elif ult is not None and plan is not None:
        dur_f = float(huecos[pos[-1]]["dur"])
        ts_f = [clave(e) for e in orden[:-1]]
        mejor_f = None
        for v in getattr(plan, "vids", None) or []:
            sabe = bool((v.get("ia_tomas") or {}).get("festejada"))
            if (not sabe and not v.get("prota")) or v.get("tipo") in ("dron", "foto") or v.get("ladeada") \
                    or not v.get("ruta") or v.get("reloj") == "dudoso" or float(v.get("dur") or 0.0) < dur_f + 0.6:
                continue
            suyos = [(k, float(e[1]), float(e[2])) for k, e in enumerate(orden[:-1]) if e[0].get("ruta") == v["ruta"]]
            try:
                buenos = plan.utiles(v, ["FIESTA"])
            except Exception:
                buenos = [(0.3, float(v["dur"]) - 0.3)]
            for a_u, b_u in buenos:
                x = float(a_u)
                while x + dur_f <= float(b_u):
                    h = _instante(v, x)
                    # (VISTO en la de 3 min: el último hueco dura 5,9 s y las tomas de ella en la fiesta ya salían
                    # antes) puede tomar el tramo de un plano de antes de su misma toma: ese plano se cambia por otro
                    pisa = [k for k, i0, d0 in suyos if not (x + dur_f + 1.0 <= i0 or x >= i0 + d0 + 1.0)]
                    if h is not None and _momento_en(v, x) == "FIESTA" and len(suyos) - len(pisa) < 2 \
                            and suya(v, x, dur_f, CIERRE_FESTEJADA):
                        gente = _gente(v, x, dur_f)
                        if gente is None or gente >= EMOCION_GENTE:
                            sc = _emocion_tramo(plan, v, x, dur_f) - CIERRE_REPITE * bool(suyos) \
                                - CIERRE_DESPUES * (sum(1 for y in ts_f if y > h) + len(pisa))
                            if mejor_f is None or sc > mejor_f[0]:
                                mejor_f = (sc, v, x, pisa)
                    x += EMOCION_PASO_S
        if mejor_f is not None:
            poner(len(orden) - 1, mejor_f[1], mejor_f[2])
            fin = orden[-1]
            t_fin = clave(fin)
            for k in range(len(orden) - 1):          # lo de después del cierre y lo que pisa: otra toma de antes
                if clave(orden[k]) > t_fin or k in mejor_f[3]:
                    antes = lambda t: t <= t_fin
                    o = otra_toma(k, sin_dron=True, a_cualquier_hora=True, vale_t=antes) \
                        or otra_toma(k, sin_dron=True, a_cualquier_hora=True, otra_parte=True, vale_t=antes) \
                        or otra_toma(k, sin_dron=True, a_cualquier_hora=True, minimo=DRON_PISO, vale_t=antes) \
                        or otra_toma(k, sin_dron=True, a_cualquier_hora=True, vale_t=antes, otro_momento=True)
                    if o is not None:
                        poner(k, o[1], o[2])
            orden.sort(key=clave)
    if fin is not None:
        t_fin = clave(fin)

    # (7-dic, la persona viendo las vistas previas: «hay tomas incoherentes, debes analizarlo bien»; VISTO en la boda del
    # 28-nov: el paje dos veces, tres planos de la planta del árbol, la señora al teléfono, la mesa de regalos, invitados
    # sueltos) un plano sin la festejada / los novios (festejada < FESTEJADA_MIN) se cambia por uno de ellos: de esa
    # hora si hay; si no, de su momento, que va a SU hora; otro tramo de una ya puesta; uno menos bueno; de otro momento
    antes_fin = lambda t: t_fin is None or t <= t_fin
    # (mejora 2030, VISTO en seco en Horizontal 2 de la boda 5-dic: 5 planos de la ceremonia —la misma toma dos veces
    # seguidas— se cambiaban por preparativos: la caja de los anillos en 8 planos, el vestido colgado en otros 8, 40 %
    # del video) un plano que se cambia por uno de OTRO momento, solo a uno que no pase de su parte (los planos que
    # traía × SUELTO_OTRO_HOLGURA + 1); si no hay, el plano se queda (o se une a su toma)
    from collections import Counter as _Cs
    base_m = _Cs(datos[id(e)][0] for e in orden) if _mejora_2030() else None

    def libres_m():
        """(mejora 2030) Los momentos que aún no pasan de su parte (None: cualquiera)."""
        if base_m is None:
            return None
        ahora_m = _Cs(datos[id(e2)][0] for e2 in orden)
        return {m2 for m2, n2 in base_m.items() if ahora_m[m2] < n2 * SUELTO_OTRO_HOLGURA + 1}

    for k in range(len(orden)):
        e = orden[k]
        if e is fin or e[0].get("tipo") in ("dron", "foto") or suya(e[0], e[1], e[2]):
            continue
        libres = libres_m()
        o = otra_toma(k, sin_dron=True) \
            or otra_toma(k, sin_dron=True, a_cualquier_hora=True, vale_t=antes_fin) \
            or otra_toma(k, sin_dron=True, a_cualquier_hora=True, otra_parte=True, vale_t=antes_fin) \
            or otra_toma(k, sin_dron=True, a_cualquier_hora=True, minimo=DRON_PISO, vale_t=antes_fin) \
            or otra_toma(k, sin_dron=True, a_cualquier_hora=True, minimo=DRON_PISO, vale_t=antes_fin, otro_momento=True,
                         solo_momentos=libres)
        if o is not None:
            poner(k, o[1], o[2])
            en_orden_cronologico.sueltos += 1
    orden.sort(key=clave)
    if fin is not None and orden[-1] is not fin:
        orden.remove(fin)
        orden.append(fin)

    # (VISTO en la boda del 28-nov: la firma civil —15:32 a 15:34— se llevaba 6 de los 31 planos de AUTOMATICO 1 y el
    # pastel 8 de la PLANTILLA 4: en orden, lo que más se grabó se come el video y la historia del día no se cuenta)
    # en ESCENA_S segundos del día, como mucho «tope» planos (ESCENA_PARTE de los planos, desde ESCENA_MIN): se quedan
    # los de un momento clave distinto y los repartidos en la escena; los demás se cambian por la mejor toma sin usar
    # de ese momento del día que no llene otra escena, que va a SU hora
    tope = max(ESCENA_MIN, int(round(len(orden) * ESCENA_PARTE)))
    ts = []

    def contar():
        ts[:] = sorted(clave(e) for e in orden)

    def cabe_escena(t, lista=None):
        """¿Un plano más a la hora t deja toda escena de ESCENA_S segundos en «tope» planos o menos? (lista: las horas
        de los planos que quedan; si no, las de todos). Nunca después del cierre."""
        if t_fin is not None and t > t_fin:
            return False
        cerca = [x for x in (ts if lista is None else lista) if t - ESCENA_S <= x <= t + ESCENA_S]
        for p in [x for x in cerca if x <= t] + [t]:
            if sum(1 for x in cerca if p <= x <= p + ESCENA_S) + (1 if t <= p + ESCENA_S else 0) > tope:
                return False
        return True

    def otra_para(k, t0=None, t1=None, escena=True, otro_momento=False):
        """La que entra en vez de orden[k] sin llenar ninguna escena (escena=False: aunque la llene): una de esa hora
        (t0-t1) si se da; si no, la mejor sin usar de ese momento (otro_momento: de cualquiera), que va a su hora;
        otro tramo de una ya puesta una vez; una menos buena."""
        vale = cabe_escena if escena else (lambda t: t_fin is None or t <= t_fin)
        o = otra_toma(k, t0, t1, sin_dron=True, vale_t=vale) if t0 is not None else None
        return o or otra_toma(k, sin_dron=True, a_cualquier_hora=True, vale_t=vale, otro_momento=otro_momento) \
            or otra_toma(k, sin_dron=True, a_cualquier_hora=True, otra_parte=True, vale_t=vale,
                         otro_momento=otro_momento) \
            or otra_toma(k, sin_dron=True, a_cualquier_hora=True, minimo=DRON_PISO, vale_t=vale,
                         otro_momento=otro_momento)

    sin_arreglo = set()
    for _vuelta in range(len(orden)):
        contar()
        llena = None
        for i in range(len(orden)):
            if id(orden[i]) in sin_arreglo:
                continue
            j = i
            while j + 1 < len(orden) and ts[j + 1] - ts[i] <= ESCENA_S:
                j += 1
            if j - i + 1 > tope:
                llena = (i, j)
                break
        if llena is None:
            break
        i, j = llena
        idx = list(range(i, j + 1))
        quedan_e, vistas_c = [k for k in idx if orden[k] is fin], set()      # el cierre se queda
        for k in idx:                                # los de un momento clave distinto (votos, anillos, beso…)
            c = datos[id(orden[k])][1]
            if c and c not in vistas_c and len(quedan_e) < tope:
                quedan_e.append(k)
                vistas_c.add(c)
        for q in range(tope):                        # y los repartidos en la escena: el primero, el último…
            k = i + int(round(q * (len(idx) - 1) / float(max(1, tope - 1))))
            if len(quedan_e) < tope and k not in quedan_e:
                quedan_e.append(k)
        for k in idx:
            if len(quedan_e) < tope and k not in quedan_e:
                quedan_e.append(k)
        hecho = False
        for k in [k for k in idx if k not in quedan_e]:
            o = otra_para(k)
            if o is not None:
                poner(k, o[1], o[2])
                contar()
                hecho = True
        if not hecho:
            sin_arreglo.add(id(orden[i]))
        orden.sort(key=clave)

    es_dron = lambda k: 0 <= k < len(orden) and orden[k][0].get("tipo") == "dron"
    # (VISTO en la boda del 28-nov: en orden, las 5 tomas de dron —voladas de 17:10 a 17:15— quedaban juntas: hasta 6
    # planos seguidos de árboles y techos sin gente; y entre 17:04 y 17:31 no había otra toma) como mucho DRON_SEGUIDOS
    # aéreas seguidas: se quedan la primera y otra en medio de la tanda; las demás se cambian por otra toma (no aérea)
    # de esa misma hora y, si no hay, por la mejor sin usar de ese momento del día, que va a SU hora: el día gana un
    # plano donde hay material y las aéreas quedan de a dos
    cambio_d, a = False, 0
    contar()
    while a < len(orden):
        if not es_dron(a):
            a += 1
            continue
        b = a
        while es_dron(b + 1):
            b += 1
        if b - a + 1 > DRON_SEGUIDOS:
            t0 = clave(orden[a - 1]) if a > 0 else clave(orden[a]) - 600.0
            t1 = clave(orden[b + 1]) if b + 1 < len(orden) else clave(orden[b]) + 600.0
            quedan_d = {a, a + (b - a + 1) // 2}
            for k in [k for k in range(a, b + 1) if k not in quedan_d]:
                # sin llenar de más ninguna escena; si no se puede, mandan las aéreas (VISTO en la de 3 min: la
                # fiesta ya llena y 3-4 aéreas seguidas): una escena con un plano de más, o un plano más de otro
                # momento del día (la ceremonia), se nota menos
                # y si ni así: una de reloj dudoso, a su hora estimada (VISTO en la de 3 min del 28-nov, con «salen
                # los novios» medido en todo el plano: 6 aéreas seguidas; ya llevaba 11 planos de esa cámara)
                o = otra_para(k, t0, t1) or otra_para(k, t0, t1, escena=False) \
                    or otra_para(k, escena=False, otro_momento=True) \
                    or otra_toma(k, sin_dron=True, a_cualquier_hora=True, minimo=DRON_PISO, otro_momento=True,
                                 dudosas=True, vale_t=lambda t: t_fin is None or t <= t_fin)
                if o is not None:
                    poner(k, o[1], o[2])
                    contar()
                    cambio_d = True
        a = b + 1
    if cambio_d:
        orden.sort(key=clave)

    def misma_escena(p, *qs):
        """¿El plano p es de la misma escena que los trozos qs (la toma partida)? Grabado a menos de SEGUIDA_MAX_S y
        del mismo momento clave (la firma de él y la de ella: CLIP 0,85; el pastel desde las dos cámaras: 0,87) o que se
        ve casi igual (CLIP ≥ VARIEDAD_CLIP: la bendición desde el mismo sitio, 0,92). MEDIDO en la boda del 28-nov:
        lo de otra escena que se metía entre dos trozos, 0,57-0,81"""
        if p[0].get("tipo") in ("dron", "foto"):
            return False
        for q in qs:
            if q[0].get("tipo") in ("dron", "foto") or abs(clave(p) - clave(q)) > SEGUIDA_MAX_S:
                continue
            c = datos[id(p)][1]
            if c and c == datos[id(q)][1]:
                return True
            # el mismo celular a menos de SEGUIDA_MAX_S: la misma escena (VISTO en la boda del 28-nov: el pastel
            # 077-076-077, 20 s atrás y adelante; CLIP 0,86)
            if p[0].get("camara") and p[0].get("camara") == q[0].get("camara"):
                return True
            try:
                hp = _huellas_en(plan, p[0], float(p[1]) + float(p[2]) / 2.0)
                hq = _huellas_en(plan, q[0], float(q[1]) + float(q[2]) / 2.0)
                if _repite(hp, [hq]):            # (mejora 2304) o desde el mismo sitio según DINOv2
                    return True
            except Exception:
                pass
        return False

    # (7-dic, VISTO en la prueba en seco de AUTOMATICO 1-3 de la boda del 27-nov: el pastel V031 en dos y tres trozos
    # seguidos —entre el pastel y el cierre no había otra toma— y la persona: «los cortes son de la misma toma») antes de
    # dejar la toma corrida: la mejor toma SIN USAR de su momento —o de otro— a cualquier hora, que va a SU lugar del
    # día sin llenar ninguna escena ni pasar del cierre (el día gana un plano donde hay material)
    intentados = set()
    for _vuelta in range(len(orden)):
        contar()
        par = next((a for a in range(1, len(orden)) if ruta(a) and ruta(a) == ruta(a - 1)
                    and (id(orden[a - 1]), id(orden[a])) not in intentados), None)
        if par is None:
            break
        intentados.add((id(orden[par - 1]), id(orden[par])))
        for k in (par, par - 1):
            if orden[k] is fin:
                continue
            sin_k, c_k = list(ts), clave(orden[k])
            if sin_k:
                sin_k.pop(min(range(len(sin_k)), key=lambda i: abs(sin_k[i] - c_k)))
            o = otra_toma(k, sin_dron=True, a_cualquier_hora=True, vale_t=lambda t: cabe_escena(t, sin_k)) \
                or otra_toma(k, sin_dron=True, a_cualquier_hora=True, vale_t=lambda t: cabe_escena(t, sin_k),
                             otro_momento=True, solo_momentos=libres_m())
            if o is not None:
                antes_o = list(orden)
                poner(k, o[1], o[2])
                orden.sort(key=clave)
                # (VISTO: la V006, de 4,5 s, iba a su hora en un hueco de 4,8 s; al final pasaba al siguiente y quedaba
                # 18:03 > 15:38 > 18:31) solo si en su lugar del día cada toma cabe en su hueco
                if all(cabe(e[0], e[1], float(huecos[pos[i]]["dur"])) is not None for i, e in enumerate(orden)):
                    break
                orden[:] = antes_o
                if o[1].get("ruta") not in {e[0].get("ruta") for e in orden}:
                    usadas.discard(o[1].get("ruta"))

    seguir = set()                                 # trozos que siguen corridos al de antes (misma toma, sin corte)
    contar()
    for a in range(1, len(orden)):                   # nunca la misma toma seguida (A1 A2 juntas)
        if not ruta(a) or ruta(a) != ruta(a - 1):
            continue
        # el segundo trozo o el primero: el que tenga mejor toma para cambiarse (sin repetir con su otro vecino)
        cands = []
        for k in (a, a - 1):
            if orden[k] is fin:                      # el cierre no se cambia
                continue
            # sin alargar una tanda de aéreas ni llenar de más una escena (sin contar el plano que sale)
            sin_k, c_k = list(ts), clave(orden[k])
            if sin_k:
                sin_k.pop(min(range(len(sin_k)), key=lambda i: abs(sin_k[i] - c_k)))
            o = otra_toma(k, sin_dron=es_dron(k - 1) or es_dron(k + 1), vale_t=lambda t: cabe_escena(t, sin_k))
            vecino = ruta(k - 1) if k == a - 1 else ruta(k + 1)
            if o is not None and o[1].get("ruta") != vecino:
                cands.append((o, k))
        if cands:
            (_sc, v, x), k = max(cands, key=lambda c: c[0][0])
            poner(k, v, x)
            contar()
            continue
        # (VISTO en la boda del 28-nov: siempre adelantar la siguiente dejaba 17:04 > dron 17:10 > 17:04) de las dos
        # salidas, la que menos se sale del orden: adelantar la siguiente de otra toma (… A1 Y A2 …) o atrasar la
        # anterior de otra toma (… A1 X A2 …)
        # (7-dic, la persona: «hay tomas incoherentes»; VISTO en la boda del 28-nov: la bendición 058-059-058-059 y la
        # firma 035-034-035, dos clips seguidos del mismo celular desde el mismo sitio: meter el otro clip de la MISMA
        # escena entre los dos trozos es un ida y vuelta del tiempo con el mismo encuadre) solo se mete un plano de otra
        # escena; si no, la toma sigue corrida
        # Y con reloj dudoso (la toma o el plano a meter) su hora es estimada: meterlo entre los dos trozos es un
        # orden al azar (VISTO en la de 3 min del 28-nov: H011 V034 H011 V035 H011, la familia y la firma mezcladas)
        dudosa = lambda k_: orden[k_][0].get("reloj") == "dudoso"
        opciones = []
        b = next((b for b in range(a + 1, len(orden)) if ruta(b) != ruta(a) and ruta(b) != ruta(a - 1)
                  and orden[b] is not fin), None)
        if b is not None and not dudosa(a) and not dudosa(b) and not misma_escena(orden[b], orden[a - 1], orden[a]):
            opciones.append((clave(orden[b]) - clave(orden[a]), "adelantar", b))
        x = a - 2
        if x >= 0 and ruta(x) != ruta(a) and ruta(x - 1) != ruta(a - 1) and not dudosa(a) and not dudosa(x) \
                and not misma_escena(orden[x], orden[a - 1], orden[a]):
            opciones.append((clave(orden[a - 1]) - clave(orden[x]), "atrasar", x))
        # (VISTO en la boda del 28-nov: 19:26 en dos trozos al final y entre 18:57 y 19:26 nada bueno; atrasar dejaba
        # 29 min fuera de orden) si moverse cuesta más de SEGUIDA_MAX_S, el 2.º trozo SIGUE donde acaba el 1.º: en la
        # línea son dos clips contiguos de la misma toma y no se ve ningún corte (una toma corrida, en orden)
        costo = min((o[0] for o in opciones), default=None)
        if costo is None or costo > SEGUIDA_MAX_S:
            seguir.add(id(orden[a]))
            continue
        _c, como, k = min(opciones, key=lambda o: o[0])
        if como == "adelantar":
            orden.insert(a, orden.pop(k))
        else:                                        # X A1 A2 -> A1 X A2
            orden[x], orden[a - 1] = orden[a - 1], orden[x]
    kf = next((k for k, e in enumerate(orden) if e is fin), None)
    if kf is not None and kf != len(orden) - 1:      # el cierre, siempre el último
        orden.append(orden.pop(kf))
    nuevas, quedan = [], list(orden)
    for i in pos:                                    # el largo de cada hueco no cambia: los cortes siguen al golpe
        dur = float(huecos[i]["dur"])
        k = next((k for k, e in enumerate(quedan) if cabe(e[0], e[1], dur) is not None), None)
        if k is None:                                # ninguna cabe: queda la que estaba
            return 0
        e = quedan.pop(k)
        ini = cabe(e[0], e[1], dur)
        if id(e) in seguir and nuevas and nuevas[-1][0] is e[0]:
            sigue = float(nuevas[-1][1]) + float(nuevas[-1][2])     # justo donde acabó el trozo de antes
            if abs((cabe(e[0], sigue, dur) or -1.0) - sigue) < 0.01:
                ini = sigue
        nuevas.append((e[0], ini, dur))
    movidos = sum(1 for i, e in zip(pos, nuevas) if e[0] is not elegidas[i][0])
    for i, e in zip(pos, nuevas):
        elegidas[i] = e
    return movidos


TRAMO_CHOQUE = 0.3                     # parte del plano que puede repetir lo ya visto de la misma toma
TRAMO_BORDE_S = 0.2                    # lo que se deja al principio y al final de la toma


def sin_mismo_tramo(elegidas, vids=()):
    """(5-dic, MEDIDO en BODA 6 y 14 con 27 tomas para 40 huecos: la 020 de 5,7 a 7,4 s y luego de 5,8 a 6,9 s; la 023
    de 0,9 a 3,3 s tres veces) Un plano que repite más de TRAMO_CHOQUE de un tramo ya usado de su toma se mueve a la
    parte libre más cercana de esa misma toma (si la toma da para tanto); si no, a la toma de `vids` sin usar, del
    mismo momento primero, que no esté en los planos de al lado. Devuelve cuántos movió."""
    tramos = {}
    n = 0
    for i, (it, ini, dur) in enumerate(elegidas):
        ruta = it.get("ruta")
        if not ruta or it.get("tipo") == "foto":
            continue
        ini, dur = float(ini or 0.0), float(dur)
        total = float(it.get("dur") or 0.0)
        usados = tramos.setdefault(ruta, [])

        def choca(a):
            return any(min(a + dur, b1) - max(a, b0) > TRAMO_CHOQUE * dur for b0, b1 in usados)
        if usados and choca(ini) and total > dur + 2 * TRAMO_BORDE_S:
            cands = [TRAMO_BORDE_S, total - dur - TRAMO_BORDE_S] + [b1 for _b0, b1 in usados] + \
                [b0 - dur for b0, _b1 in usados]
            cands = [c for c in cands if TRAMO_BORDE_S <= c <= total - dur - TRAMO_BORDE_S and not choca(c)]
            if cands:
                ini = min(cands, key=lambda c: abs(c - ini))
                elegidas[i] = (it, ini, dur)
                n += 1
            else:
                cerca = {elegidas[j][0].get("ruta") for j in range(max(0, i - SEGUIDA_VENTANA),
                                                                   min(len(elegidas), i + 2))}
                libres = [v for v in vids if v.get("ruta") and v["ruta"] not in cerca and v.get("tipo") not in
                          ("dron", "foto") and float(v.get("dur") or 0.0) >= dur + 2 * TRAMO_BORDE_S
                          and not tramos.get(v["ruta"])]
                if libres:
                    v = min(libres, key=lambda v_: (v_.get("momento") != it.get("momento"),
                                                    -float(v_.get("dur") or 0.0)))
                    it, ruta = v, v["ruta"]
                    ini = max(TRAMO_BORDE_S, (float(v.get("dur") or 0.0) - dur) / 2.0)
                    elegidas[i] = (it, ini, dur)
                    usados = tramos.setdefault(ruta, [])
                    n += 1
        usados.append((ini, ini + dur))
    return n


def variar(plan, elegidas, huecos, momento_de, fps, rng, fijos=()):
    """(30-nov, VISTO en el de 3 min de la boda 14-nov ZONA 11 con la Plantilla 2: el vestido colgado en ~10 de los
    primeros 20 huecos —9 clips distintos del celular, todos del mismo vestido—) Una toma que se ve casi igual a las de
    los VARIEDAD_VENTANA huecos de antes se cambia por otra de su momento que se vea distinta y que se parezca lo mas
    posible a su plano de la referencia. Devuelve cuantas cambio."""
    import plantilla_ref
    if plan is None or not hasattr(plan, "clip_en"):
        return 0
    vistas = {e[0].get("ruta") for e in elegidas}

    def huella(e):                       # (clip, dino): (mejora 2304) también el mismo sitio según DINOv2
        return _huellas_en(plan, e[0], float(e[1] or 0.0) + e[2] / 2.0)
    hs = [huella(e) for e in elegidas]
    n = 0
    for i, (it, ini, dur) in enumerate(list(elegidas)):
        cerca = [h for h in hs[max(0, i - VARIEDAD_VENTANA):i] if h[0] is not None]
        if i in fijos or hs[i][0] is None or not cerca or it.get("tipo") == "dron" or not _repite(hs[i], cerca):
            continue
        m = momento_de[i] if i < len(momento_de) else None
        ref = [e for e in (huecos[i].get("etiquetas") if i < len(huecos) else None) or [] if PESO_ETIQUETA.get(e)]
        hc = plantilla_ref.clip_de(huecos[i]) if i < len(huecos) else None
        try:
            piezas, _r = plan.zona([m] if m else ["MAQUILLAJE", "IGLESIA", "FIESTA"],
                                   int(round(dur * fps * PARECE_CANDIDATAS)), (dur, dur * 1.0001), rng, True)
        except Exception:
            piezas = []
        mejor = None
        for p in piezas:
            item = p.get("item") or {}
            if p.get("tipo") == "foto" or not item.get("ruta") or item["ruta"] in vistas or item.get("tipo") == "dron":
                continue
            if p.get("dur_f", 0) < int(dur * fps) - 1:
                continue
            hp = _huellas_en(plan, item, float(p.get("ini") or 0.0) + dur / 2.0)
            if hp[0] is None or _repite(hp, cerca):
                continue
            sc = puntos_parecido(ref, item) + _puntos_clip(hc, plan, item, p.get("ini"), dur)
            if mejor is None or sc > mejor[0]:
                mejor = (sc, p, hp)
        if mejor is None:
            continue
        vistas.discard(it.get("ruta"))
        elegidas[i] = (mejor[1]["item"], float(mejor[1].get("ini") or 0.0), dur)
        vistas.add(mejor[1]["item"]["ruta"])
        hs[i] = mejor[2]
        n += 1
    return n


# (2-dic, la persona viendo su Plantilla 3: «los momentos no son los mejores, le falta más emoción») El planificador
# reparte las tomas por largo y calidad; la emoción (caras de HSEmotion, aplausos y gritos, el vals, el abrazo, el beso,
# la festejada) apenas pesaba en una plantilla. Ahora cada hueco que no se calcó de la referencia busca, en SU momento,
# un tramo bastante más emotivo que siga pareciéndose a su plano, y los lentos van en lo más emotivo.
EMO_CLAVES = {"vals": 1.0, "primer baile": 1.0, "beso": 1.0, "llanto": 1.0, "abrazo": 0.9, "sorpresa": 0.9,
              "anillos": 0.8, "entrada": 0.8, "brindis": 0.7, "bendicion": 0.7, "baile": 0.6, "pastel": 0.6}
EMOCION_GANA = 0.35            # lo que tiene que ganar la otra toma para cambiarla
EMOCION_PARECIDO = 0.5         # puntos de parecido a la referencia que se pueden perder a cambio
EMOCION_USOS = 2               # como mucho así de veces la misma toma en la plantilla (build_trailers.MAX_USOS_TOMA)
EMOCION_PASO_S = 1.0           # cada cuánto se prueba un inicio dentro de los tramos buenos
EMOCION_CALIDAD = 0.15         # calidad (Planificador.puntaje, 0-1,2) que se puede perder a cambio
EMOCION_OTRO_MOMENTO = 0.25    # una toma de otro momento del día en el hueco cuenta así de menos (se cambia antes)
EMOCION_GENTE = 0.6            # (VISTO en la hoja antes/después) la otra toma tiene que tener gente (ia_tomas «gente»):
#                                el sonido de la fiesta subía la «emoción» de la pista de baile VACÍA
DETALLE_ETIQ = {"mesa", "pastel", "detalle", "zapatos", "anillos", "flores", "decoracion", "letras", "dulces"}
GENTE_ETIQ = {"grupo", "baile", "vals", "beso", "abrazo", "novios", "festejada", "chambelanes"}


def _gente(item, ini, dur):
    """Cuánta gente se ve en el tramo (ia_tomas «gente», 0-1), o None si no se sabe."""
    ia = (item or {}).get("ia_tomas") or {}
    serie, paso = ia.get("gente") or [], float(ia.get("paso") or 2.0)
    i0 = max(0, int(float(ini or 0.0) / paso))
    v = [x for x in serie[i0:max(i0 + 1, int((float(ini or 0.0) + float(dur or 0.0)) / paso) + 1)] if x is not None]
    return sum(v) / len(v) if v else None


def _festejada(item, ini, dur):
    """(7-dic) Cuánto salen la festejada / los novios en el tramo (ia_tomas «festejada», CLIP, 0-1), o None si no se
    sabe. Lo MENOS de los cuadros mirados que lo encierran (el de antes de que empiece y el de después de que acabe):
    VISTO en la boda del 28-nov: la 063 de 0,3 a 1,2 s, entre 0,82 (los novios al fondo) y 0,17 (una invitada de
    negro de espaldas, lo que se veía), y la 056 de 82 a 84 s (0,68 y 0,43: una señora con la planta) pasaban por la
    media."""
    ia = (item or {}).get("ia_tomas") or {}
    serie, paso = ia.get("festejada") or [], float(ia.get("paso") or 2.0)
    a, b = float(ini or 0.0), float(ini or 0.0) + float(dur or 0.0)
    i0 = max(0, int(a / paso))
    i1 = max(i0, int(math.ceil(b / paso - 1e-6)))
    v = [x for x in serie[i0:i1 + 1] if x is not None]
    return min(v) if v else None


def _hueco_detalle(hueco):
    """(VISTO en la HORIZONTAL 3: su principio son DETALLES —el retrato en el caballete, la mesa de dulces con el
    «15», el pastel con las letras del nombre—) un plano de la referencia sin gente: ahí no se busca emoción."""
    et = set(hueco.get("etiquetas") or [])
    return (bool(et & DETALLE_ETIQ) and not et & GENTE_ETIQ) or float(hueco.get("gente_clip", 1.0) or 0.0) < 0.5


POSADO_EMO = 0.5        # (7-dic) la sonrisa a la cámara de gente posando para la foto no es emoción del momento
_POSADOS = {}


def _posado(item):
    """(7-dic) analizar_material.es_posado, una vez por toma."""
    clave = (item or {}).get("ruta") or id(item)
    if clave not in _POSADOS:
        try:
            import analizar_material
            _POSADOS[clave] = analizar_material.es_posado(item)
        except Exception:
            _POSADOS[clave] = False
    return _POSADOS[clave]


def _emocion_tramo(plan, item, ini, dur):
    """Cuánto emociona el tramo [ini, ini + dur] de una toma (0 a ~3,5): caras (ia_tomas «emo»), momento clave cerca
    («clave»), belleza (CLIP + LAION, «nota»), el sonido (Planificador.emocion: aplausos, gritos, lo que dijo el oído)
    y la festejada."""
    ia = (item or {}).get("ia_tomas") or {}
    paso = float(ia.get("paso") or 2.0)
    a, b = float(ini or 0.0), float(ini or 0.0) + float(dur or 0.0)

    def ventana(serie, p):
        if not serie:
            return []
        i0 = max(0, int(a / p))
        return [x for x in serie[i0:max(i0 + 1, int(b / p) + 1)] if x is not None]
    emo = max(ventana(ia.get("emo"), paso) or [0.0])
    notas = ventana(ia.get("nota"), paso)
    belleza = max(0.0, min(1.0, (sum(notas) / len(notas) - 4.3) / 0.8)) if notas else 0.4
    clave = max([EMO_CLAVES.get(str(c[1]).lower(), 0.3) * float(c[2]) for c in ia.get("clave") or []
                 if len(c) >= 3 and a - 1.0 <= float(c[0]) <= b + 1.0] or [0.0])
    audio = 0.0
    if plan is not None and hasattr(plan, "emocion") and item.get("ruta"):
        try:
            pc = float(getattr(elegir_tomas, "paso_calidad", 0.5) or 0.5)
            s = ventana(plan.emocion(item), pc)
            audio = sum(s) / len(s) if s else 0.0
        except Exception:
            audio = 0.0
    if _posado(item):              # (7-dic, boda 27-nov: la familia posando ganaba 37 de los 64 planos del de 3 min)
        emo *= POSADO_EMO
    return emo + 0.3 * audio + 0.6 * belleza + clave + (0.45 if item.get("prota") else 0.0)


def emocionar(plan, elegidas, huecos, momento_de, fps, rng, fijos=()):
    """Cambia en su sitio las tomas por otra de su momento bastante más emotiva (EMOCION_GANA) que no pierda el parecido
    con su plano de la referencia (EMOCION_PARECIDO) ni se vea igual a las de al lado. Devuelve (cambios, emoción media
    antes, después)."""
    import plantilla_ref
    if plan is None:
        return 0, 0.0, 0.0
    # (MEDIDO en el XV 21-nov: sus 26 videos ya estaban TODOS en los 74 huecos) como en el resto del programa, otra
    # parte de una toma ya usada vale si queda a OTRA_PARTE_S de lo usado y la toma no pasa de EMOCION_USOS
    usos = {}
    for j, e in enumerate(elegidas):
        if e[0].get("ruta"):
            usos.setdefault(e[0]["ruta"], []).append((j, float(e[1] or 0.0)))

    # con poco material cada toma sale más veces (otras partes): el tope es su parte justa (huecos ÷ videos). (VISTO:
    # con el tope en lo que ya había, el plano general fijo de la pista —16 usos— se llevaba aún más huecos)
    n_vids = len([v for v in getattr(plan, "vids", None) or [] if v.get("tipo") != "dron"]) or 1
    # (14-dic, VISTO en seco en HORIZONTAL 3 y TRAILER PLANTILLA 2 de la boda 14-nov —86 videos para 74 y 60 huecos—:
    # con «+ 1» siempre, una toma de fiesta llegaba a 3 sitios y, tras el cierre, a 4) con material de sobra el tope es
    # la regla (EMOCION_USOS); la holgura de «+ 1» solo cuando cada toma ya tiene que salir más veces que eso
    justa = int(math.ceil(len(elegidas) / float(n_vids)))
    tope = EMOCION_USOS if justa <= EMOCION_USOS else justa + 1

    def libre(ruta, ini_p, i):
        """Otra parte de la MISMA toma del hueco no suma usos; otra toma, solo si no pasa su parte justa."""
        otros = [u for j, u in usos.get(ruta, []) if j != i]
        misma = ruta == (elegidas[i][0] or {}).get("ruta")
        return (misma or len(otros) < tope) and all(abs(ini_p - u) >= OTRA_PARTE_S for u in otros)
    antes = [_emocion_tramo(plan, e[0], e[1], e[2]) for e in elegidas]
    ahora = list(antes)
    con_clip = hasattr(plan, "clip_en")
    n = 0
    for i, (it, ini, dur) in enumerate(list(elegidas)):
        if i in fijos or i >= len(huecos) or it.get("tipo") in ("dron", "foto") or not it.get("ruta"):
            continue
        if _hueco_detalle(huecos[i]):
            continue
        m = momento_de[i] if i < len(momento_de) else None
        if m is None:
            continue
        ref = [e for e in huecos[i].get("etiquetas") or [] if PESO_ETIQUETA.get(e)]
        hc = plantilla_ref.clip_de(huecos[i])
        parecido = puntos_parecido(ref, it) + _puntos_clip(hc, plan, it, ini, dur)
        cerca = []
        if con_clip:
            for e in elegidas[max(0, i - VARIEDAD_VENTANA):i]:
                h = _huellas_en(plan, e[0], float(e[1] or 0.0) + e[2] / 2.0)
                if h[0] is not None:
                    cerca.append(h)
        # (MEDIDO: tras elegir, plan.zona ya no da nada —cada toma llegó a su tope de usos—) los tramos buenos de cada
        # toma de ese momento (plan.utiles: sin lo que se ve mal), cada EMOCION_PASO_S, con calidad no peor
        try:
            cal_ahora = plan.puntaje(it, ini, dur)
        except Exception:
            cal_ahora = 0.0
        de_su_momento = (plan.momento_en(it, ini + dur / 2.0) if hasattr(plan, "momento_en") else m) == m
        base = ahora[i] - (0.0 if de_su_momento else EMOCION_OTRO_MOMENTO)
        mejor = None
        for v in getattr(plan, "vids", None) or []:
            if v.get("tipo") == "dron" or v.get("ladeada") or not v.get("ruta"):
                continue
            if not (v.get("momento") == m or any(mm == m for _a, _b, mm in v.get("tramos") or [])):
                continue
            try:
                buenos = plan.utiles(v, [m])
            except Exception:
                continue
            for a_u, b_u in buenos:
                ini_p = a_u
                while ini_p + dur <= b_u:
                    cand_t, ini_p = ini_p, ini_p + EMOCION_PASO_S
                    if not libre(v["ruta"], cand_t, i):
                        continue
                    sc = _emocion_tramo(plan, v, cand_t, dur)
                    if sc < base + EMOCION_GANA or (mejor is not None and sc <= mejor[0]):
                        continue
                    gente = _gente(v, cand_t, dur)
                    if gente is not None and gente < EMOCION_GENTE:
                        continue
                    try:
                        if plan.puntaje(v, cand_t, dur) < cal_ahora - EMOCION_CALIDAD:
                            continue
                    except Exception:
                        pass
                    if puntos_parecido(ref, v) + _puntos_clip(hc, plan, v, cand_t, dur) < parecido - EMOCION_PARECIDO:
                        continue
                    if cerca and _repite(_huellas_en(plan, v, cand_t + dur / 2.0), cerca):
                        continue
                    mejor = (sc, {"item": v, "ini": cand_t})
        if mejor is None:
            continue
        usos[it.get("ruta")] = [(j, u) for j, u in usos.get(it.get("ruta"), []) if j != i]
        elegidas[i] = (mejor[1]["item"], float(mejor[1].get("ini") or 0.0), dur)
        usos.setdefault(mejor[1]["item"]["ruta"], []).append((i, elegidas[i][1]))
        ahora[i] = mejor[0]
        n += 1
    k = float(len(elegidas) or 1)
    return n, sum(antes) / k, sum(ahora) / k


# (7-dic, VISTO en la de 3 min de la boda del 27-nov: con la emoción de lo posado a la mitad aún eran 13 de 64 planos
# —21 %—: la sesión de fotos con la familia son 43 tomas de la fiesta) como en el armado (build_trailers.TOPE_POSADO),
# los grupos posando llenan como mucho este tanto de los planos; los demás, otro tramo de su momento
TOPE_POSADO_PL = 0.1


def menos_posado(plan, elegidas, huecos, momento_de, fijos=()):
    """Deja como mucho TOPE_POSADO_PL de los planos en grupos posando (los más emotivos) y cambia en su sitio los demás
    por el tramo más emotivo de su momento que no sea posado, esté libre y no repita la toma de al lado. Devuelve
    cuántos cambió."""
    if plan is None:
        return 0
    posados = [i for i, e in enumerate(elegidas) if i not in fijos and i < len(huecos) and _posado(e[0])
               and e[0].get("tipo") not in ("dron", "foto")]
    tope = max(1, int(math.ceil(TOPE_POSADO_PL * len(elegidas))))
    if len(posados) <= tope:
        return 0
    posados.sort(key=lambda i: _emocion_tramo(plan, *elegidas[i]))
    usos = {}
    for j, e in enumerate(elegidas):
        if e[0].get("ruta"):
            usos.setdefault(e[0]["ruta"], []).append((j, float(e[1] or 0.0)))
    n_vids = len([v for v in getattr(plan, "vids", None) or [] if v.get("tipo") != "dron"]) or 1
    tope_usos = max(EMOCION_USOS, int(math.ceil(len(elegidas) / float(n_vids)))) + 1
    con_clip = hasattr(plan, "clip_en")
    n = 0
    for i in posados[:len(posados) - tope]:
        it, ini, dur = elegidas[i]
        m = momento_de[i] if i < len(momento_de) else None
        if m is None:
            continue
        vecinos = {(elegidas[j][0] or {}).get("ruta") for j in (i - 1, i + 1) if 0 <= j < len(elegidas)}
        cerca = []
        if con_clip:
            for e in elegidas[max(0, i - VARIEDAD_VENTANA):i] + elegidas[i + 1:i + 1 + VARIEDAD_VENTANA]:
                h = _huellas_en(plan, e[0], float(e[1] or 0.0) + e[2] / 2.0)
                if h[0] is not None:
                    cerca.append(h)
        mejor = None
        for v in getattr(plan, "vids", None) or []:
            if v.get("tipo") in ("dron", "foto") or v.get("ladeada") or not v.get("ruta") or _posado(v) \
                    or v["ruta"] in vecinos:
                continue
            if not (v.get("momento") == m or any(mm == m for _a, _b, mm in v.get("tramos") or [])):
                continue
            otros = [u for j, u in usos.get(v["ruta"], []) if j != i]
            if len(otros) >= tope_usos:
                continue
            try:
                buenos = plan.utiles(v, [m])
            except Exception:
                continue
            for a_u, b_u in buenos:
                t = a_u
                while t + dur <= b_u:
                    cand, t = t, t + EMOCION_PASO_S
                    if any(abs(cand - u) < OTRA_PARTE_S for u in otros):
                        continue
                    sc = _emocion_tramo(plan, v, cand, dur)
                    if mejor is not None and sc <= mejor[0]:
                        continue
                    gente = _gente(v, cand, dur)
                    if gente is not None and gente < EMOCION_GENTE:
                        continue
                    if cerca and _repite(_huellas_en(plan, v, cand + dur / 2.0), cerca):
                        continue
                    mejor = (sc, v, cand)
        if mejor is None:
            continue
        usos[it.get("ruta")] = [(j, u) for j, u in usos.get(it.get("ruta"), []) if j != i]
        elegidas[i] = (mejor[1], float(mejor[2]), dur)
        usos.setdefault(mejor[1]["ruta"], []).append((i, float(mejor[2])))
        n += 1
    return n


def parecerse(plan, elegidas, huecos, momento_de, fps, rng):
    """Cambia en su sitio las tomas de los huecos que no muestran lo que su plano de la referencia. Devuelve una linea
    por cambio («hueco 3: anillos, detalle»). No toca las aéreas que puso _poner_dron ni repite una toma ya usada.
    (30-nov) Con huellas de CLIP, tambien por lo que SE VE (_puntos_clip), aunque el plano no tenga etiquetas."""
    import plantilla_ref
    hechos = []
    vistas = {e[0].get("ruta") for e in elegidas}
    for i, (it, ini, dur) in enumerate(list(elegidas)):
        if i >= len(huecos):
            break
        ref = [e for e in huecos[i].get("etiquetas") or [] if PESO_ETIQUETA.get(e)]
        hc = plantilla_ref.clip_de(huecos[i])
        if (not ref and hc is None) or it.get("tipo") == "dron":
            continue
        tope = sum(PESO_ETIQUETA[e] for e in set(ref)) + (PARECE_CLIP if hc is not None else 0.0)
        tiene = puntos_parecido(ref, it) + _puntos_clip(hc, plan, it, ini, dur)
        if tiene >= PARECE_BASTA * tope:
            continue
        m = momento_de[i] if i < len(momento_de) else None
        if m is None:
            continue
        mejor, mejor_p, gana = None, tiene, PARECE_GANA
        # primero en SU momento (el orden del dia se queda); si ahi no hay nada que lo muestre y la referencia pide algo
        # concreto (anillos, pastel, vestido...), en los demas momentos, y solo si gana por algo concreto
        otros = [z for z in ("MAQUILLAJE", "IGLESIA", "FIESTA") if z != m]
        for momentos, pide in (([m], PARECE_GANA), (otros, PARECE_FUERA)):
            if mejor is not None and mejor_p >= PARECE_BASTA * tope:
                break
            try:
                piezas, _r = plan.zona(momentos, int(round(dur * fps * PARECE_CANDIDATAS)), (dur, dur * 1.0001), rng,
                                       True)
            except Exception:
                piezas = []
            for p in piezas:
                item = p.get("item") or {}
                if p.get("tipo") == "foto" or not item.get("ruta") or item["ruta"] in vistas:
                    continue
                if item.get("tipo") == "dron" and "dron" not in ref:
                    continue
                if p.get("dur_f", 0) < int(dur * fps) - 1:
                    continue
                pp = puntos_parecido(ref, item) + _puntos_clip(hc, plan, item, p.get("ini"), dur)
                if pp > mejor_p and pp >= tiene + pide:
                    mejor, mejor_p, gana = p, pp, pide
        if mejor is not None and mejor_p >= tiene + gana:
            vistas.discard(it.get("ruta"))
            elegidas[i] = (mejor["item"], float(mejor.get("ini") or 0.0), dur)
            vistas.add(mejor["item"]["ruta"])
            hechos.append("hueco %d: %s" % (i + 1, ", ".join(sorted(set(ref) & _etiquetas_de(mejor["item"])))
                                            or "se ve parecida"))
    return hechos


ACERCAR_CARA = {"cerca": 0.20, "medio": 0.11}   # (1.9.10) alto de la cara (parte del cuadro) que se busca en cada tipo
ACERCAR_MAX = 1.6                      # lo más que se acerca una toma 4K en una línea de 1080 (nítido hasta 2,0)
ACERCAR_HD = 1.12                      # una toma HD: casi nada (se vería blanda)
ACERCAR_MIN = 1.06                     # por menos no vale la pena tocarla
ACERCAR_CARA_Y = 0.40                  # dónde queda lo importante: un poco arriba del centro


def _acercar(x, item, ini, dur, plano, ancho, alto, zs, ps, tipo_evento):
    """(1.9.10, la persona: «las plantillas no se acoplan a los cortes y TOMAS»; visto: la referencia son detalles y
    planos medios y salían planos abiertos) Acerca la toma VERTICAL del evento a lo que es ese plano en la referencia
    (info plano «detalle» / «cerca» / «medio», plantilla_ref.tipos_de_plano), centrada en la persona principal (la
    festejada si se reconoce; si no, la cara más grande): «cerca» y «medio» hasta que su cara mida ACERCAR_CARA;
    «detalle» lo más que deja la toma, mirando al ramo y las manos (bajo la cara). Sin caras medidas no se toca (no se
    sabe a dónde mirar). Zoom, Pan y Tilt del clip (PROBADO en DaVinci: Pan + mueve a la derecha y Tilt + hacia
    arriba, en pixeles de la línea). Devuelve el zoom puesto (1.0 = nada)."""
    if plano not in ("detalle", "cerca", "medio") or item.get("tipo") != "video" or item.get("horizontal", True) \
            or item.get("ladeada") or _de_cabeza(item):
        return 1.0
    try:
        import statistics
        import vertical as vt
        med = vt.medir(item, ini, dur, ps, tipo_evento, ia=False) or {}
        filas = [f for f in med.get("caras") or [] if f]
        if os.environ.get("TRAILER_DIAG_REF"):
            print("   acercar %s %s: %d cuadros, %d con caras, %s" % (plano, item.get("nombre"), len(med.get("caras") or []),
                  len(filas), [(c[0], c[3], c[4]) for f in filas[:3] for c in f[:2]]))
        if not filas:
            return 1.0
        prin = [max(f, key=lambda c: (c[5], c[4])) for f in filas]
        cx, cy, ca = (statistics.median(c[k] for c in prin) for k in (0, 3, 4))
        if max(c[0] for c in prin) - min(c[0] for c in prin) > 0.25 or max(c[3] for c in prin) - min(c[3] for c in prin) > 0.25:
            return 1.0                               # se mueve mucho por el cuadro: acercada se saldría
        lado = min(float(item.get("ancho") or 0), float(item.get("alto") or 0))
        zmax = (min(ACERCAR_MAX, lado / float(ancho)) if lado >= 1.5 * ancho else ACERCAR_HD) / max(1.0, zs)
        if plano == "detalle":
            z, oy = zmax, min(0.85, cy + 2.2 * ca)
        else:
            z, oy = ACERCAR_CARA[plano] / max(0.01, ca), min(0.85, cy + 0.6 * ca)
        z = max(1.0, min(zmax, z))
        if z < ACERCAR_MIN:
            return 1.0
        pan = (0.5 - cx) * ancho * z
        tilt = (oy - ACERCAR_CARA_Y) * alto * z
        tope_x, tope_y = (ancho * z - ancho) / 2.0, (alto * z - alto) / 2.0
        x.SetProperty("ZoomX", z)
        x.SetProperty("ZoomY", z)
        x.SetProperty("Pan", round(max(-tope_x, min(tope_x, pan)), 1))
        x.SetProperty("Tilt", round(max(-tope_y, min(tope_y, tilt)), 1))
        return z
    except Exception:
        return 1.0


VELO_TITULO_PLANTILLA = 0.18           # (1.9.10) velo oscuro detrás del título de la plantilla (en los tráilers 0,55:
#                                        sobre una pared blanca se veía una mancha gris antes de que salieran las letras)
FOTO_HUECO_S = (1.0, 3.6)              # (1.9.10) una foto va en un hueco de este largo (más corto no se ve; más largo aburre)


def _es_captura(ruta):
    """Una captura que el programa sacó de un video para la intro (motor.capturas_intro), no una foto del evento."""
    return os.path.basename(ruta).upper().startswith("CAPTURA") or \
        os.path.normcase(os.path.abspath(rutas.CAPTURAS)) in os.path.normcase(os.path.abspath(ruta))


def _fotos_buenas(plan, vertical, capturas=False):
    """Las fotos del evento que valen para una plantilla (nítidas, bien expuestas, no capturas del video), las de la
    persona festejada primero. En 9:16 solo verticales. capturas=True: SOLO las capturas del video, con las mismas
    exigencias (para la intro de un evento sin fotos: _fotos_intro)."""
    # (las capturas ya son los mejores cuadros de sus tomas —motor.capturas_intro— y a veces no traen medidas)
    fotos = [f for f in getattr(plan, "fotos", None) or [] if f.get("ruta")
             and (f.get("nitidez") is not None or capturas)
             and (f.get("quemado") or 0.0) < 0.08 and 0.22 <= (f.get("brillo") or 0.5) <= 0.62
             and (f.get("ia") or {}).get("util") is not False
             and (not vertical or not f.get("horizontal", True))
             and _es_captura(f["ruta"]) == bool(capturas)]
    fotos.sort(key=lambda f: (-(bool(f.get("prota")) and len(f.get("caras") or []) <= 3), -bool(f.get("prota")),
                              -float(f.get("nitidez") or 0)))
    return fotos


def solo_vertical(it):
    """¿Entra en una plantilla vertical? (7-dic, la persona: «los verticales solo aceptan las tomas verticales, ya no
    acepta tomas horizontales ni las de dron, tampoco acepta fotos»; todas las plantillas verticales y AUTOMATICO 1-3)
    Solo los videos grabados en vertical."""
    return it.get("tipo") == "video" and not it.get("horizontal", True)


INCOHERENTE_ACCION = 0.5               # parte de las acciones vistas que dicen «maquillaje» para no cuadrar con su hora


def incoherente(it):
    """(7-dic, la persona viendo AUTOMATICO 1-3 de la boda del 27-nov: «la sección de tomas feas y no de momentos
    bonitos»; VISTO en su hoja: 7 s de la cabina de fotos —paredes blancas acolchadas, gente posando de espaldas a
    nuestra cámara— entre el baile y el pastel) ¿La toma NO cuenta lo que pasaba a su hora? Por su hora es de la
    ceremonia o la fiesta, pero la IA ve preparativos: Gemma dice MAQUILLAJE o el reconocedor de acciones dice
    «maquillaje» en INCOHERENTE_ACCION o más de sus ventanas (el fondo blanco de la cabina parece el cuarto donde se
    arreglan). MEDIDO en la boda del 27-nov (797 archivos): marca solo V025, V027 y V028 (la cabina), H118 y H119 (la
    cabina desde la cámara grande) y H024 (un camarógrafo). Solo en las plantillas automáticas (elegir_tomas)."""
    if (it or {}).get("tipo") != "video" or it.get("momento") not in ("IGLESIA", "FIESTA"):
        return False
    if (it.get("ia") or {}).get("momento") == "MAQUILLAJE":
        return True
    top = (it.get("acciones") or {}).get("top") or []
    return bool(top) and sum(1 for t in top if len(t) > 1 and t[1] == "maquillaje") >= INCOHERENTE_ACCION * len(top)


MAQUILLAJE_TARDE_S = 900.0             # (8-dic) preparativos 15 min después de empezar la ceremonia: no cuadran


def en_cabina(it):
    """(20-dic, auditoría; mejora 2377) ¿La toma es de la cabina de fotos? Lo dice la IA de las tomas mirando lo que ES
    (ia_tomas.cabina_de, de su huella guardada), no de rebote por «maquillaje»: con las IA grandes del 17-dic la regla
    de la hora dejó de verla y AUTOMATICO 1 de la boda del 27-nov salió con 12 s de cabina. Las que por su hora son de
    los preparativos no cuentan (el cuarto donde se arreglan, de paredes blancas, es lo que más se le parece: 0,033)."""
    if not ((it or {}).get("ia_tomas") or {}).get("cabina_v"):
        return False
    try:
        import ia_tomas
        return ia_tomas.es_cabina(it)
    except Exception:
        return False


def incoherentes(items):
    """Las rutas de las tomas que no cuadran con su hora (incoherente) y, por el CONTEXTO, la que queda en medio de
    dos de ellas de su misma cámara a menos de ESCENA_S de cada una (VISTO en la boda del 27-nov: la V026, una pareja de
    invitados en la cabina, entre la V025 y la V027 del mismo minuto; la IA la vio «pareja sonriendo»)."""
    malas = {i.get("ruta") for i in items if i.get("ruta") and (incoherente(i) or en_cabina(i))}
    # (8-dic, VISTO en la PLANTILLA 4 de la boda del 27-dic: la H116 —la cabina, «ayuda con el peinado»— salía en 2:28
    # porque la IA ya le había cambiado el momento a MAQUILLAJE y incoherente solo mira las de ceremonia o fiesta) por
    # la HORA: lo que la IA ve de preparativos grabado más de MAQUILLAJE_TARDE_S después de que empezó la ceremonia
    # (la 3.a toma de IGLESIA: una mal puesta temprano no cuenta). MEDIDO: marca V025, V027, H116, H118 y H119.
    try:
        iglesia = sorted(t for t in (_instante(i, 0.0) for i in items if i.get("tipo") == "video" and i.get("ruta")
                                     and i.get("momento") == "IGLESIA") if t is not None)
        if len(iglesia) >= 3:
            for i in items:
                if i.get("tipo") != "video" or not i.get("ruta") or i["ruta"] in malas:
                    continue
                if "MAQUILLAJE" not in (i.get("momento"), (i.get("ia") or {}).get("momento")):
                    continue
                t = _instante(i, 0.0)
                if t is not None and t > iglesia[2] + MAQUILLAJE_TARDE_S:
                    malas.add(i["ruta"])
    except Exception:
        pass
    if not malas:
        return malas
    por_cam = {}
    for i in items:
        t = _instante(i, 0.0) if i.get("tipo") == "video" and i.get("ruta") else None
        if t is not None:
            por_cam.setdefault(i.get("camara") or "", []).append((t, i))
    extra = set()
    for lista in por_cam.values():
        lista.sort(key=lambda x: x[0])
        for k in range(1, len(lista) - 1):
            (ta, a), (t, i), (tb, b) = lista[k - 1], lista[k], lista[k + 1]
            if i["ruta"] not in malas and a["ruta"] in malas and b["ruta"] in malas \
                    and t - ta <= ESCENA_S and tb - t <= ESCENA_S:
                extra.add(i["ruta"])
    return malas | extra


def unir_corridas(elegidas, huecos, momento_de=None, fotos=None):
    """(7-dic, la persona viendo AUTOMATICO 1-3 de la boda del 27-nov: «los cortes son de la misma toma»; VISTO en la
    prueba en seco de las tres: el pastel V031 en dos planos seguidos, el 2.º justo donde acaba el 1.º —en_orden_cronologico
    lo deja «corrido» cuando no hay otra toma de esa hora con que separarlos—: en la línea eran dos clips con un corte al
    golpe sin cambio de imagen, cada uno con su movimiento y su estabilizado) Dos planos seguidos de la misma toma van en
    UNO: sus huecos se juntan (se va el corte de en medio; los de antes y después siguen al golpe) y el plano sigue
    corrido desde donde empezaba el primero (si no cabe en la toma, acaba donde acababa el segundo). Cambia elegidas,
    huecos, momento_de y fotos ({hueco: foto}) en su sitio; los huecos de foto no se tocan. Devuelve cuántos unió."""
    n, k = 0, 1
    while k < min(len(elegidas), len(huecos)):
        a, b = elegidas[k - 1], elegidas[k]
        ha, hb = huecos[k - 1], huecos[k]
        it = a[0] or {}
        if not it.get("ruta") or it.get("ruta") != (b[0] or {}).get("ruta") or it.get("tipo") == "foto" \
                or ha.get("foto_intro") or hb.get("foto_intro") or (fotos and (k - 1 in fotos or k in fotos)):
            k += 1
            continue
        largo = float(hb["fin"]) - float(ha["ini"])
        tope = float(it.get("dur") or 0.0) - TRAMO_BORDE_S
        ini = float(a[1])
        if ini + largo > tope:
            ini = float(b[1]) + float(b[2]) - largo
            if ini < TRAMO_BORDE_S or ini + largo > tope + 1e-6:
                k += 1
                continue
        huecos[k - 1:k + 1] = [dict(ha, fin=hb["fin"], dur=round(largo, 3),
                                    **({"final_fiesta": True} if hb.get("final_fiesta") else {}))]
        elegidas[k - 1:k + 1] = [(a[0], round(ini, 3), round(largo, 3))]
        if momento_de is not None and k < len(momento_de):
            del momento_de[k]
        if fotos:
            for f in sorted(x for x in list(fotos) if x > k):
                fotos[f - 1] = fotos.pop(f)
        n += 1
    return n


LARGO_MAX_S = 7.0                     # intercalar_largos: un plano más largo lleva un corte de ida y vuelta
LARGO_RITMO_EXP = 1.2                 # (mejora 2033) ... ese tope × (fuerza de su parte de la canción)^-esto
LARGO_RITMO = (0.7, 1.4)              # ... entre estas veces: lo fuerte, desde 4,9 s; lo más suave, hasta 9,8 s (mejora
#                                       2035, la persona, 16-dic: «sí, hasta ~10 s en lo suave»), pero solo en una parte con
LARGO_SUAVE_F = 0.8                   # esta fuerza o menos; lo demás, los 7 s de «ningún plano eterno» (9-dic)
INTERCALAR_PRIMERO_S = 3.5            # lo mínimo que se ve la toma antes de irse a la de apoyo
# (22-dic, mejora 2582; MEDIDO en seco en la Horizontal 1 de los XV 13-dic y 19-dic con la canción de fiesta, de compases
# de 3,34 s: los planos de tres compases —10 s, en lo MÁS fuerte de la canción— no se podían abrir, porque hasta el segundo
# compás no pasaban 3,5 s) con un compás así de largo o más, la toma se va al primer compás
INTERCALAR_COMPAS_S = 2.8
# (mejora 2582; VISTO en la Horizontal 2 del XV 19-dic, sin fotos para el cierre: la misma toma del pastel 14 s hasta el
# negro) el último plano también se abre si dura más que esto, y al volver se queda al menos esto para cerrar
FINAL_ABRE_S = 8.5
FINAL_CIERRA_S = 4.0
INTERCALAR_RESTO_S = 1.8              # lo mínimo que queda de la toma al volver
INTERCALAR_APOYO_S = 4.5              # la toma de apoyo dura dos compases si caben en esto; si no, uno
INTERCALAR_USOS = 2                   # una toma no hace de apoyo más de estas veces en el video
USOS_TOMA = 2                         # (regla) una toma sale en a lo más estos sitios del video (A-apoyo-A cuenta uno)


def usos_reales(elegidas, fotos=()):
    """{ruta: en cuántos sitios sale}: el plano que el corte de ida y vuelta (intercalar_largos) parte en A-apoyo-A
    cuenta UNO —la toma sigue donde iba—, como lo ve quien mira el video; los huecos de fotos (elegir_tomas.fotos: la
    intro de fotos y las fotos sueltas; ahí elegidas guarda un video que no se ve) no cuentan."""
    return {r: len(pz) for r, pz in piezas_por_toma(elegidas, fotos, solo_video=False).items()}


def piezas_por_toma(elegidas, fotos=(), solo_video=True):
    """{ruta: [[índices de elegidas], ...]}: cada PIEZA, los planos que se ven como uno (el A-apoyo-A del corte de ida y
    vuelta: tras la de apoyo la toma sigue donde iba). Sin los huecos de fotos; con solo_video, solo videos y aéreas."""
    por_ruta, fin = {}, {}
    for i, (it, ini, dur) in enumerate(elegidas):
        r = (it or {}).get("ruta")
        if not r or i in fotos or (solo_video and it.get("tipo") not in ("video", "dron")):
            continue
        ini, dur = float(ini or 0.0), float(dur or 0.0)
        piezas = por_ruta.setdefault(r, [])
        if i >= 2 and fin.get(r, (None,))[0] == i - 2 and abs(ini - (fin[r][1] + float(elegidas[i - 1][2] or 0.0))) < 0.1:
            piezas[-1].append(i)
        else:
            piezas.append([i])
        fin[r] = (i, ini + dur)
    return por_ruta
INTERCALAR_LEJOS_S = 3.0              # el tramo de apoyo, a esto de lo que ya se ve de esa toma (otra parte)
# (mejora 2029, VISTO en seco en Horizontal 2 de la boda 5-dic: la decoración del salón de las 12:03 se abría con el baile
# de las 16:15, «del mismo momento» FIESTA, y el video volvía 4 h atrás) el apoyo, grabado cerca de la hora del plano que
# abre: primero a esto o menos; si no hay, a INTERCALAR_CERCA_MAX_S; si tampoco, a cualquier hora de su momento antes
# que pasar de USOS_TOMA (sin repetir: 2 usos por toma)
INTERCALAR_CERCA_S = 1200.0
INTERCALAR_CERCA_MAX_S = 3600.0
# (16-dic, VISTO en seco en Horizontal 2 con las tomas que elige la 2304/2305: «cualquier hora de su momento» volvía a
# abrir la decoración de las 12:03 con el baile de las 16:15 —la fiesta es un momento de 5 h—) a cualquier hora, pero
# una toma de reloj fiable a esto como mucho; las de reloj dudoso valen (su hora no se sabe)
INTERCALAR_LEJOS_MAX_S = 7200.0


def _apoyo_al_medio(elegidas, huecos, compases, k):
    """(22-dic, mejora 2582; VISTO en AUTOMATICO 2 del XV 19-dic, con 5 tomas buenas: 3,3 s de la toma · el apoyo · 10 s
    de la misma toma, y ya ninguna otra con que abrirla) El plano k sigue largo y va detrás de su apoyo: el apoyo se
    corre, de compás en compás, a donde los dos trozos de la toma quedan más parejos. La toma sigue corriendo debajo,
    como siempre. True si así ninguno de los dos pasa de LARGO_MAX_S."""
    if k < 2 or not huecos[k - 1].get("apoyo") \
            or (elegidas[k][0] or {}).get("ruta") != (elegidas[k - 2][0] or {}).get("ruta"):
        return False
    (it, ini, _d1), (v, ini_v, d_v) = elegidas[k - 2:k]
    a, b = float(huecos[k - 2]["ini"]), float(huecos[k]["fin"])
    ahora, mejor = max(float(huecos[k - 1]["ini"]) - a, b - float(huecos[k]["ini"])), None
    for j, c1 in enumerate(compases):
        for c2 in compases[j + 1:j + 3] if a < c1 < b else ():
            uno, dos = c1 - a, b - c2
            if abs(c2 - c1 - float(d_v)) > 0.15 or min(uno, dos) < INTERCALAR_RESTO_S or max(uno, dos) > ahora - 0.5:
                continue
            x = (round(max(uno, dos), 1), -c1)
            if mejor is None or x < mejor[0]:
                mejor = (x, c1, c2)
    if mejor is None:
        return False
    _x, c1, c2 = mejor
    huecos[k - 2] = dict(huecos[k - 2], fin=round(c1, 3), dur=round(c1 - a, 3))
    huecos[k - 1] = dict(huecos[k - 1], ini=round(c1, 3), fin=round(c2, 3), dur=round(c2 - c1, 3))
    huecos[k] = dict(huecos[k], ini=round(c2, 3), dur=round(b - c2, 3))
    elegidas[k - 2] = (it, ini, round(c1 - a, 3))
    elegidas[k - 1] = (v, ini_v, round(c2 - c1, 3))
    elegidas[k] = (it, round(float(ini) + (c2 - a), 3), round(b - c2, 3))
    return max(c1 - a, b - c2) <= LARGO_MAX_S


def intercalar_largos(plan, elegidas, huecos, info, momento_de=None, fotos=None, piso=0.5):
    """(9-dic, la persona viendo «Horizontal 2» —TRAILER PLANTILLA 5— de la boda del 5-dic: «no está al ritmo los cortes
    de la canción»; MEDIDO en seco con sus datos: los 27 cortes caían EXACTOS en un compás, pero con pocas tomas
    `replanear` y `unir_corridas` dejaron planos de 8, 14, 16 y 20 s sobre una canción de 120 golpes por minuto: la
    música golpea y la imagen no cambia) En una automática, un plano de más de LARGO_MAX_S se abre con un corte de IDA
    Y VUELTA: la toma se ve hasta un compás, entra otra toma del MISMO momento del día uno o dos compases, y vuelve la
    primera donde iría si hubiera seguido corriendo (como en una boda editada a mano). Si lo que queda sigue largo, otra
    vez. La de apoyo es un tramo que sirve (`plan.utiles`, puntaje ≥ piso) de una toma de ESE momento (MEDIDO: ese
    evento tenía 22 videos horizontales para 2:55, todos ya puestos, pero con 50-160 s buenos sin usar en varios), a
    INTERCALAR_LEJOS_S o más de lo que ya se ve de ella (otra parte de la toma, no lo mismo) y que no hace de apoyo
    más de INTERCALAR_USOS veces; primero las que menos salen. Sin toma de apoyo, el plano se queda como estaba
    (`intercalar_largos.quedan` = cuántos siguen largos). No toca la intro de fotos ni el plano del cierre. Cambia
    elegidas, huecos, momento_de y fotos en su sitio. Devuelve cuántos cortes de ida y vuelta puso."""
    intercalar_largos.quedan = 0
    if not _mejora_n(2582):
        return _intercalar(plan, elegidas, huecos, info, momento_de, fotos, piso, 1)
    antes = (list(elegidas), [dict(h) for h in huecos], list(momento_de or ()), dict(fotos or {}))
    n = _intercalar(plan, elegidas, huecos, info, momento_de, fotos, piso, 1)
    if intercalar_largos.quedan:                 # (2582) no alcanzó para todos: repartido, un corte a cada uno primero
        quedan, otra = intercalar_largos.quedan, antes
        n2 = _intercalar(plan, otra[0], otra[1], info, otra[2] if momento_de is not None else None, otra[3], piso, 0)
        if intercalar_largos.quedan < quedan:
            n = n2
            elegidas[:], huecos[:] = otra[0], otra[1]
            if momento_de is not None:
                momento_de[:] = otra[2]
            if fotos:
                fotos.clear()
                fotos.update(otra[3])
        else:
            intercalar_largos.quedan = quedan
    return n


def _intercalar(plan, elegidas, huecos, info, momento_de, fotos, piso, vuelta):
    """Lo de intercalar_largos. vuelta 1: cada plano largo se abre hasta que deja de serlo, en orden; 0 (mejora 2582;
    VISTO en AUTOMATICO 2 del XV 19-dic, con 5 tomas: el primer plano largo se llevaba dos apoyos y el de 13 s de más
    allá se quedaba sin ninguno): primero un corte a CADA plano largo y después los que sigan largos."""
    import bisect
    compases = sorted(float(c) for c in ((info.get("ritmo") or {}).get("compases") or []))
    if len(compases) < 4:
        return 0
    intercalar_largos.quedan = 0
    cerca_hora = _mejora_2029()
    de_apoyo, ocupado = {}, {}
    for it, ini, dur in elegidas:
        r = (it or {}).get("ruta")
        if r:
            ocupado.setdefault(r, []).append((float(ini), float(ini) + float(dur)))
    solo_v = bool(info.get("vertical"))
    candidatas = [v for v in (getattr(plan, "vids", None) or [])
                  if v.get("ruta") and v.get("tipo") != "foto" and not v.get("descartar")
                  and (not solo_v or solo_vertical(v))]

    def apoyo(k, largo, momento, evita, tope=float("inf"), t_ref=None, cerca=None, no_como=None):
        # no_como (mejora 2305): [(clip, dino)] del plano que abre: el apoyo no se ve igual ni desde el mismo sitio
        mejor = None
        for v in candidatas:
            r = v["ruta"]
            if r in evita or de_apoyo.get(r, 0) >= INTERCALAR_USOS or len(ocupado.get(r, [])) >= tope:
                continue
            if cerca is not None and t_ref is not None:      # (mejora 2029) cerca de la hora del plano que abre
                if v.get("reloj") == "dudoso" or v.get("tipo") == "dron":
                    continue
                t_v0 = _instante(v, 0.0)
                if t_v0 is None or t_v0 > t_ref + cerca or t_v0 + float(v.get("dur") or 0.0) < t_ref - cerca:
                    continue
            elif t_ref is not None and v.get("reloj") != "dudoso" and v.get("tipo") != "dron":
                t_v0 = _instante(v, 0.0)                     # a cualquier hora, pero no a medio día de distancia
                if t_v0 is not None and (t_v0 > t_ref + INTERCALAR_LEJOS_MAX_S
                                         or t_v0 + float(v.get("dur") or 0.0) < t_ref - INTERCALAR_LEJOS_MAX_S):
                    continue
            if momento and not (v.get("momento") == momento
                                or any(mm == momento for _a, _b, mm in v.get("tramos") or [])):
                continue                                     # la boda no se mezcla: el apoyo es de ese rato del día
            try:
                rangos = plan.utiles(v, [momento] if momento else None)
            except Exception:
                continue
            lejos = INTERCALAR_LEJOS_S
            for u_a, u_b in rangos:
                x = float(u_a)
                while x + largo <= float(u_b) + 1e-6:
                    t_x = _instante(v, x) if cerca is not None and t_ref is not None else None
                    if t_x is not None and abs(t_x - t_ref) > cerca:
                        x += 0.5
                        continue
                    if all(x + largo <= o_a - lejos or x >= o_b + lejos for o_a, o_b in ocupado.get(r, [])):
                        # la de apoyo no tiene que llevar a la festejada (los invitados, un detalle, el lugar)
                        try:
                            sc = float(plan.puntaje(v, x, largo))
                        except Exception:
                            sc = 0.0
                        if sc >= piso:
                            sc -= 0.08 * len(ocupado.get(r, []))  # primero las que menos se ven
                            if (mejor is None or sc > mejor[0]) and not (
                                    no_como and _repite(_huellas_en(plan, v, x + largo / 2.0), no_como)):
                                mejor = (sc, v, x)
                    x += 0.5
        return mejor

    # (mejora 2033, MEDIDO en seco: con el tope fijo de 7 s lo SUAVE de la canción —donde van los planos largos— salía
    # partido en ida y vuelta y con más cortes que lo fuerte: el largo contra la fuerza pasaba de -0,45 a +0,09 en
    # Horizontal 1) el tope sigue la fuerza de su parte de la canción (LARGO_RITMO_EXP): lo fuerte se corta antes, lo
    # suave respira (hasta LARGO_RITMO[1] veces, ~10 s; los planos del plan de la canción, hasta automaticas.RITMO_TOPE_S)
    r_lt = info.get("ritmo") or {}
    gs_lt, ac_lt = r_lt.get("golpes") or [], r_lt.get("acentos") or []

    def _fz_lt(a, b):
        xs = [float(x) for g, x in zip(gs_lt, ac_lt) if a - 0.05 <= float(g) < b - 0.05]
        return sum(xs) / len(xs) if xs and sum(xs) > 0 else None
    ref_lt = None
    if gs_lt and len(gs_lt) == len(ac_lt) and _mejora_2033():
        brutos = [x for x in (_fz_lt(float(h_["ini"]), float(h_["fin"])) for h_ in huecos if not h_.get("foto_intro")) if x]
        ref_lt = math.exp(sum(math.log(x) for x in brutos) / len(brutos)) if brutos else None

    def tope_largo(a, b):
        x = _fz_lt(a, b) if ref_lt else None
        if not x:
            return LARGO_MAX_S
        try:
            f_ = x / ref_lt
            hi_ = LARGO_RITMO[1] if (f_ <= LARGO_SUAVE_F and _mejora_2035()) else 1.0
            return LARGO_MAX_S * min(hi_, max(LARGO_RITMO[0], f_ ** -LARGO_RITMO_EXP))
        except Exception:
            return LARGO_MAX_S
    n, k, ultima = 0, 0, None
    con_82 = _mejora_n(2582)
    while True:
        if k >= min(len(elegidas), len(huecos)) - (0 if con_82 else 1):      # el del cierre no se toca
            if vuelta:
                break
            vuelta, k, ultima = 1, 0, None
            continue
        it, ini, dur = elegidas[k]
        h = huecos[k]
        it = it or {}
        h_ini, h_fin = float(h["ini"]), float(h["fin"])
        cierre = k == min(len(elegidas), len(huecos)) - 1    # (2582) ...salvo que sea eterno
        if (h_fin - h_ini <= (FINAL_ABRE_S if cierre else tope_largo(h_ini, h_fin)) or not it.get("ruta")
                or it.get("tipo") == "foto" or h.get("foto_intro") or (h.get("final_fiesta") and not (cierre and con_82))
                or (fotos and k in fotos)):
            k += 1
            ultima = None
            continue
        primero = INTERCALAR_PRIMERO_S
        if con_82:
            j_c = bisect.bisect_right(compases, h_ini + 0.08) - 1
            paso_c = compases[j_c + 1] - compases[j_c] if 0 <= j_c < len(compases) - 1 else 0.0
            if INTERCALAR_COMPAS_S <= paso_c < primero + 0.1:
                primero = paso_c - 0.15
        i1 = bisect.bisect_left(compases, h_ini + primero - 1e-6)
        cortes = []                                          # dos compases de apoyo si caben; si no, uno
        for pasos in (2, 1):
            i2 = i1 + pasos
            if i2 < len(compases) and h_fin - compases[i2] >= (FINAL_CIERRA_S if cierre else INTERCALAR_RESTO_S) \
                    and (pasos == 1 or compases[i2] - compases[i1] <= INTERCALAR_APOYO_S + 1e-6):
                cortes.append((compases[i1], compases[i2]))
        if not cortes:
            k += 1
            ultima = None
            continue
        momento = it.get("momento") or (momento_de[k] if momento_de is not None and k < len(momento_de) else None)
        evita = {it["ruta"], ultima} | {(elegidas[j][0] or {}).get("ruta") for j in (k - 1, k + 1) if 0 <= j < len(elegidas)}
        x = None
        # (mejora 2029) la hora del plano que abre (la del corte de ida); con reloj dudoso, la de su vecino más cercano
        # de reloj fiable (VISTO: la 069, dudosa, se abría con una toma de las 13:49 entre planos de las 12:34)
        t_ref = None
        if cerca_hora and it.get("reloj") != "dudoso":
            t_ref = _instante(it, float(ini) + (cortes[0][0] - h_ini))
        elif cerca_hora:
            for j in sorted((j for j in range(len(elegidas)) if j != k), key=lambda j: abs(j - k))[:6]:
                e_j = elegidas[j][0] or {}
                if e_j.get("ruta") and e_j.get("tipo") not in ("foto", "dron") and e_j.get("reloj") != "dudoso":
                    t_ref = _instante(e_j, float(elegidas[j][1] or 0.0))
                    if t_ref is not None:
                        break
        # (14-dic, VISTO en seco en TRAILER PLANTILLA 5 de la boda 14-nov: 35 → 63 planos y la 070 de la fiesta en 3
        # sitios —4 planos— con 38 videos de fiesta) primero una toma que aún no sale USOS_TOMA veces; si no hay, como antes.
        # (mejora 2029) en cada paso, primero a 20 min, luego a 1 h y luego a cualquier hora de su momento: antes que la
        # cercanía, no pasar de USOS_TOMA (VISTO en Horizontal 2: con la cercanía primero, la 072 de la ceremonia salía en
        # 4 sitios; sin «cualquier hora», la 078 —los votos— en 3, y ahora entra la 084, de las 13:38)
        # (16-dic, mejora 2305; MEDIDO en seco con la boda 14-nov: el apoyo salía desde el mismo sitio que el plano que
        # abre —otra cámara del peinado, la caja de los anillos otra vez—: un salto de ida y otro de vuelta) primero todo
        # sin un apoyo que se vea igual o desde el mismo sitio (CLIP o DINOv2); si no hay, como antes (no queda eterno)
        no_como = None
        if _mejora_2305() and hasattr(plan, "clip_en"):
            try:
                h_a = _huellas_en(plan, it, float(ini) + (cortes[0][0] - h_ini) / 2.0)
                no_como = [h_a] if h_a[0] is not None or h_a[1] is not None else None
            except Exception:
                no_como = None
        # (2658) y antes que ninguna, una que aún no salió, a 1 h como mucho
        de_estreno = ((1, evita),) if _mejora_n(2658) and not info.get("vertical") else ()
        for evitar_igual in ((no_como, None) if no_como else (None,)):
            for tope, sin in de_estreno + ((USOS_TOMA, evita), (USOS_TOMA, evita - {ultima}),
                              (float("inf"), evita), (float("inf"), evita - {ultima}), (float("inf"), {it["ruta"]})):
                for cerca in ((INTERCALAR_CERCA_S, INTERCALAR_CERCA_MAX_S) + ((None,) if tope != 1 else ())
                              if t_ref is not None else (None,)):
                    for c1, c2 in cortes:                    # si no hay otra, vale la de apoyo de antes o la vecina
                        x = apoyo(k, c2 - c1, momento, sin, tope, t_ref, cerca, evitar_igual)
                        if x is not None:
                            break
                    if x is not None:
                        break
                if x is not None:
                    break
            if x is not None:
                break
        if x is None:
            if not (vuelta and con_82 and not cierre and _apoyo_al_medio(elegidas, huecos, compases, k)):
                intercalar_largos.quedan += vuelta
            k += 1
            ultima = None
            continue
        _sc, v_x, ini_x = x
        huecos[k:k + 1] = [dict({q: w for q, w in h.items() if q != "final_fiesta"}, fin=round(c1, 3), dur=round(c1 - h_ini, 3)),
                           {"ini": round(c1, 3), "fin": round(c2, 3), "dur": round(c2 - c1, 3), "entra": "corte",
                            "apoyo": True},
                           dict(h, ini=round(c2, 3), dur=round(h_fin - c2, 3), entra="corte")]
        elegidas[k:k + 1] = [(it, round(float(ini), 3), round(c1 - h_ini, 3)),
                             (v_x, round(ini_x, 3), round(c2 - c1, 3)),
                             (it, round(float(ini) + (c2 - h_ini), 3), round(h_fin - c2, 3))]
        if momento_de is not None and k < len(momento_de):
            momento_de[k:k + 1] = [momento_de[k]] * 3
        if fotos:
            for f in sorted((q for q in list(fotos) if q > k), reverse=True):
                fotos[f + 2] = fotos.pop(f)
        de_apoyo[v_x["ruta"]] = de_apoyo.get(v_x["ruta"], 0) + 1
        ocupado.setdefault(v_x["ruta"], []).append((ini_x, ini_x + (c2 - c1)))
        ultima = v_x["ruta"] if vuelta else None
        n += 1
        k += 2 if vuelta else 3                              # lo que queda de la toma se mira otra vez
    for k in range(1, min(len(elegidas), len(huecos))):      # la misma toma tras un corte sigue, nunca salta atrás
        (it_a, ini_a, dur_a), (it_b, ini_b, dur_b) = elegidas[k - 1], elegidas[k]
        if (it_a or {}).get("ruta") and it_a.get("ruta") == (it_b or {}).get("ruta") and it_a.get("tipo") != "foto":
            sigue = float(ini_a) + float(dur_a)
            if not 0.0 < sigue - float(ini_b) < 3.0:
                continue
            if sigue + float(dur_b) <= float(it_b.get("dur") or 0.0) - TRAMO_BORDE_S:
                elegidas[k] = (it_b, round(sigue, 3), dur_b)
            elif float(ini_b) - float(dur_a) >= TRAMO_BORDE_S and not (
                    k > 1 and (elegidas[k - 2][0] or {}).get("ruta") == it_a.get("ruta")):
                elegidas[k - 1] = (it_a, round(float(ini_b) - float(dur_a), 3), dur_a)   # el de antes acaba donde sigue
    return n


TOMA_BUENA_S = 1.5                    # tomas_buenas: el tramo que tiene que dar cada toma


def tomas_buenas(plan, umbral=0.5):
    """(7-dic, VISTO en AUTOMATICO 1-3 de la boda del 27-nov: 31-37 cortes con unas 25 tomas verticales buenas, y la
    misma toma seguía corrida varios cortes) Cuántas tomas distintas dan un plano bueno: un tramo útil de TOMA_BUENA_S
    con la festejada / los novios (o sin saberse) que vale «umbral» (Planificador.puntaje; un grupo posando, la mitad),
    y en cada escena (ESCENA_S de reloj) como mucho las que deja el tope de en_orden_cronologico."""
    horas = []
    for v in getattr(plan, "vids", None) or []:
        if v.get("tipo") == "foto" or not v.get("ruta"):
            continue
        try:
            utiles = plan.utiles(v)
        except Exception:
            utiles = [(0.3, float(v.get("dur") or 0.0) - 0.3)]
        buena = False
        for a, b in utiles:
            x = float(a)
            while not buena and x + TOMA_BUENA_S <= float(b) + 1e-6:
                f = _festejada(v, x, TOMA_BUENA_S)
                if v.get("tipo") == "dron" or f is None or f >= FESTEJADA_MIN:
                    try:
                        sc = plan.puntaje(v, x, TOMA_BUENA_S)
                    except Exception:
                        sc = 0.0
                    buena = sc * (POSADO_EMO if _posado(v) else 1.0) >= umbral
                x += 1.0
        if buena:
            h = _instante(v, 0.0)
            horas.append(h if h is not None else 0.0)
    horas.sort()
    n = len(horas)
    for _vuelta in range(3):                         # el tope de cada escena depende de cuántos planos hay
        tope = max(ESCENA_MIN, int(round(n * ESCENA_PARTE)))
        puestas = []
        for h in horas:
            if sum(1 for p in puestas if h - ESCENA_S <= p <= h) < tope:
                puestas.append(h)
        n = len(puestas)
    return n


def _final_vertical(plan, elegidas, largo):
    """(7-dic) El final con logo de una plantilla vertical (nunca foto ni toma horizontal: solo_vertical): el mejor tramo
    de «largo» s de una toma vertical de la FIESTA (si no hay, de cualquier momento) que no esté en los últimos planos.
    {"item", "ini"} o None."""
    if largo <= 0.5:
        return None
    ultimas = {e[0].get("ruta") for e in elegidas[-3:]}
    for solo_fiesta in (True, False):
        mejor = None
        for v in getattr(plan, "vids", None) or []:
            d = float(v.get("dur") or 0.0)
            if not solo_vertical(v) or v.get("ruta") in ultimas or d < largo + 0.6 \
                    or (solo_fiesta and _momento_en(v, 0.0) != "FIESTA"):
                continue
            x = 0.3
            while x + largo <= d - 0.3:
                try:
                    sc = plan.puntaje(v, x, largo)
                except Exception:
                    sc = 0.0
                if mejor is None or sc > mejor[0]:
                    mejor = (sc, v, x)
                x += 1.0
        if mejor is not None:
            return {"item": mejor[1], "ini": mejor[2]}
    return None


def _fiesta_desde_cambio(info, huecos, momento_de, plan, zonas, log=print):
    """(18-dic, la persona: «es la misma música para todo… ya que es en la noche debería haber otra música de fiesta»;
    mejora 2364) La Horizontal 1 cambia a la canción de fiesta en info «fiesta_desde»: si el evento tiene tomas de fiesta,
    los huecos desde ahí son de la FIESTA; los de antes se quedan como los repartió el día (MEDIDO en seco con el XV
    13-dic: pasar a la ceremonia la fiesta de antes del cambio dejaba la ceremonia sin tomas y el orden del día metía la
    fiesta aún antes, a los 74 s; así la fiesta empieza a los 93 s y la música de fiesta entra a los 120). Sin tomas de
    fiesta o sin ese dato, como estaba."""
    fd = info.get("fiesta_desde")
    if fd is None or "FIESTA" not in zonas:
        return momento_de
    try:
        import mejoras
        if not mejoras.activa(2364):
            return momento_de
    except Exception:
        pass
    n_f = sum(1 for v in plan.vids if v.get("tipo") != "foto" and (v.get("momento") == "FIESTA" or any(
        len(t_) > 2 and t_[2] == "FIESTA" for t_ in v.get("tramos") or [])))
    if n_f < 2:
        log("  plantilla: la canción cambia a la fiesta en el %.0f s, pero el evento casi no tiene tomas de fiesta: "
            "sigue el reparto del día." % float(fd))
        return momento_de
    nuevo, t, cambiados = [], 0.0, 0
    for h, m in zip(huecos, momento_de):
        medio = t + float(h["dur"]) / 2.0
        t += float(h["dur"])
        m2 = "FIESTA" if medio >= float(fd) else m
        cambiados += m2 != m
        nuevo.append(m2)
    if cambiados:
        log("  plantilla: la fiesta desde el %.0f s, donde la música cambia a la de fiesta (%d hueco%s)." % (
            float(fd), cambiados, "" if cambiados == 1 else "s"))
    return nuevo


def _mejora_2320():
    """(mejora 2320) Las 8 fotos de la intro de las horizontales, repartidas por el día (_fotos_intro_del_dia)."""
    try:
        import mejoras
        return mejoras.activa(2320)
    except Exception:
        return True


def _fotos_intro_del_dia(plan, buenas, n, usadas):
    """(16-dic, la persona: «pule más las intros para poder adaptarse a las plantillas horizontales») Las n fotos de la
    intro como las elige la intro de los videos del programa (Planificador.intro: repartidas por el día, sin dos casi
    iguales —_intro_variada—, sin ojos cerrados, las menos nítidas y menos bellas fuera, las FAVORITAS primero y con el
    mismo revelado). Antes iban las n más nítidas: VISTO en seco con la boda 13-dic, Horizontal 1 salía con 7 fotos de
    los mismos 2 s (la novia saludando a su mamá, 16:18:18-20) y Horizontal 2 con dos casi iguales; en el armado de
    verdad, 4 de la firma. [] si no se puede (van las más nítidas, como antes)."""
    if not hasattr(plan, "intro") or not hasattr(plan, "fotos_usadas") or len(buenas) < n:
        return []
    guardado = (plan.fotos, plan.fotos_usadas)
    k = _VARIEDAD.get("intros", 0)                 # la 2.ª plantilla del armado, otro desfase (como 1 y 3 min)
    try:
        plan.fotos = sorted(buenas, key=lambda f: str(f.get("hora") or ""))
        plan.fotos_usadas = set(usadas)
        sel = [p["item"] for p in plan.intro(k)]   # (saca len(INTRO_CORTES) = 8, como los huecos de la intro)
    except Exception:
        return []
    finally:
        plan.fotos, plan.fotos_usadas = guardado
    _VARIEDAD["intros"] = k + 1
    vistas, out = set(), []
    for f in sel:
        if f.get("ruta") and f["ruta"] not in vistas:
            vistas.add(f["ruta"])
            out.append(f)
    return out[:n]


def _fotos_intro(plan, huecos, vertical):
    """(7-dic, PLANTILLA 4: «fotos en la intro») {hueco: foto} para los huecos marcados «foto_intro» (automaticas.py),
    las mejores fotos del evento en el orden del día (la intro cuenta el día de corrido). Sin fotos: {} (van tomas)."""
    sitios = [k for k, h in enumerate(huecos) if h.get("foto_intro")]
    if not sitios:
        return {}
    usadas = _VARIEDAD.setdefault("fotos", set())
    buenas = _fotos_buenas(plan, vertical)
    if len(buenas) < len(sitios) and not vertical:
        # (11-dic, la persona: «la intro que escoja reemplaza la intro de las plantillas horizontales»; VISTO: la boda
        # del 5-dic, 43 videos y ningún JPG) sin fotos, la intro sale de las CAPTURAS del video, como en los videos
        # del programa (motor.capturas_intro); antes esos huecos se llenaban con tomas y la intro elegida no salía
        buenas = buenas + _fotos_buenas(plan, vertical, capturas=True)
    libres = _fotos_intro_del_dia(plan, buenas, len(sitios), usadas) if _mejora_2320() else []
    if len(libres) < len(sitios):
        libres = [f for f in buenas if f["ruta"] not in usadas][:len(sitios)]
    # (8-dic, PLANTILLA 5) con dos horizontales automáticas en el mismo armado, la segunda se quedaba sin fotos para su
    # intro (la primera gastó las mejores): se completa con las que ya salieron en OTRO video. Dentro de un video
    # ninguna foto se repite (cada hueco lleva una distinta) ni hay fotos después de la intro
    if len(libres) < len(sitios):
        libres += [f for f in buenas if f["ruta"] in usadas][:len(sitios) - len(libres)]
    libres.sort(key=lambda f: str(f.get("hora") or ""))
    if _mejora_n(2796):                              # (23-dic) una captura, a la hora de su video
        try:
            import intro_fotos
            libres.sort(key=lambda f: intro_fotos.su_hora(f, getattr(plan, "items", None) or ()))
        except Exception:
            pass
    out = {}
    for k, f in zip(sitios, libres):
        out[k] = f
        usadas.add(f["ruta"])
    return out


def _elegir_fotos(plan, elegidas, huecos, vertical):
    """(1.9.10, la persona: «si hay fotos agrega 1 o 3 fotos al video de plantillas... siempre que tengas fotos; si no
    hay fotos no agregues») {número de hueco: foto} con 1 foto (plantilla de hasta 6 planos), 2 (hasta 14) o 3: las
    mejores del evento (como la foto final de los tráilers: nítida, bien expuesta, sin quemar, la IA no la descartó;
    primero los retratos de la persona festejada), del formato de la plantilla (en 9:16 solo verticales: una horizontal
    se recortaría al centro), repartidas por el video, nunca en el primer plano (el título), ni en el último, ni sobre
    una aérea, y cada plantilla con fotos distintas. Sin fotos que valgan: {}."""
    fotos = [f for f in getattr(plan, "fotos", None) or [] if f.get("ruta") and f.get("nitidez") is not None
             and f.get("quemado", 0.0) < 0.08 and 0.22 <= f.get("brillo", 0.5) <= 0.62
             and (f.get("ia") or {}).get("util") is not False
             and (not vertical or not f.get("horizontal", True))
             # (VISTO al probar) las CAPTURAS que el programa saca del video para la intro NO son fotos del evento:
             # «si no hay fotos no agregues fotos»
             and not os.path.basename(f["ruta"]).upper().startswith("CAPTURA")
             and os.path.normcase(os.path.abspath(rutas.CAPTURAS)) not in os.path.normcase(os.path.abspath(f["ruta"]))]
    if not fotos:
        return {}
    usadas = _VARIEDAD.setdefault("fotos", set())
    libres = [f for f in fotos if f["ruta"] not in usadas] or fotos
    libres.sort(key=lambda f: (-(bool(f.get("prota")) and len(f.get("caras") or []) <= 3), -bool(f.get("prota")),
                               -float(f.get("nitidez") or 0)))
    sitios = [k for k in range(1, len(huecos) - 1) if k < len(elegidas)
              and FOTO_HUECO_S[0] <= float(huecos[k]["dur"]) <= FOTO_HUECO_S[1]
              and (elegidas[k][0] or {}).get("tipo") != "dron"]
    cuantas = min(len(libres), len(sitios), 1 if len(huecos) <= 6 else 2 if len(huecos) <= 14 else 3)
    if cuantas < 1:
        return {}
    out = {}
    for j in range(cuantas):                         # repartidas: a 1/2; a 1/3 y 2/3; a 1/4, 1/2 y 3/4 del video
        meta = len(huecos) * (j + 1) / float(cuantas + 1)
        k = min((s for s in sitios if s not in out and s - 1 not in out and s + 1 not in out),
                key=lambda s: abs(s - meta), default=None)
        if k is None:
            break
        out[k] = libres[j]
        usadas.add(libres[j]["ruta"])
    return out


DRON_HUECO_MIN_S = 1.2               # un hueco mas corto no deja ver una aerea
DRON_CADA_HUECOS = 8                   # como mucho una aerea por cada tantos huecos (y al menos una si hay dron)


def _poner_dron(plan, elegidas, huecos, momento_de, fps):
    """(26-nov, la persona: «si te paso tomas de drone, también mételas en las plantillas para que todo vaya bonito»)
    Las plantillas pedian las tomas por puntaje y el dron (sin gente) casi nunca ganaba. Si el evento trae dron, una
    aerea ABRE la plantilla y otra entra en cada cambio de momento (maquillaje -> iglesia -> fiesta), con el mismo
    planificador de los tráilers (Planificador.dron_clave: la mejor aerea libre de ese momento, sin despegue ni
    aterrizaje, y la cuenta como usada). Como mucho una por cada DRON_CADA_HUECOS huecos; el hueco conserva su
    duracion. Devuelve cuantas puso."""
    try:
        if not any(v.get("tipo") == "dron" for v in getattr(plan, "vids", [])):
            return 0
        tope = max(1, len(huecos) // DRON_CADA_HUECOS)
        sitios = [0] + [i for i in range(1, len(huecos)) if momento_de[i] != momento_de[i - 1]]
        n = 0
        for i in sitios:
            if n >= tope or i >= len(elegidas):
                break
            dur = float(huecos[i]["dur"])
            if dur < DRON_HUECO_MIN_S or (elegidas[i][0] or {}).get("tipo") == "dron":
                continue
            lf = int(round(dur * fps))
            p = None
            for _intento in range(4):            # (1.9.10) una aérea en la que la IA no ve nada (pared, techo, cielo)
                p = plan.dron_clave([momento_de[i]], lf) or (plan.dron_clave(None, lf) if i == 0 else None)
                if not (p and p.get("item")):    # no abre ni separa momentos: se pide la siguiente mejor
                    break
                try:
                    import encuadre
                    if not encuadre.aereo_vacio(p["item"]["ruta"], float(p.get("ini") or 0.0) + dur / 2.0):
                        break
                except Exception:
                    break
                p = None
            if p and p.get("item"):
                elegidas[i] = (p["item"], float(p.get("ini") or 0.0), dur)
                n += 1
        return n
    except Exception:
        return 0


def id_toma(item, ini):
    """Como se reconoce una toma de la plantilla entre lo que se ve en Material y lo que se arma."""
    return "%s@%.1f" % ((item or {}).get("nombre", ""), float(ini or 0.0))


def _orden_a_mano(elegidas, huecos, clave, log=print):
    """(19-nov, la persona: «si son 10 tomas, 8 tomas, yo puedo mover las tomas que necesito») el orden que puso en
    «Qué entra al video» (estado orden_planos[nombre de la plantilla]). Cada HUECO conserva su duracion (son los cortes
    de la plantilla: nunca se agrega ni se quita uno); solo cambia que toma va en cada uno."""
    try:
        import motor
        orden = (motor.leer_estado().get("orden_planos") or {}).get(clave) or []
    except Exception:
        orden = []
    if not orden:
        return elegidas
    por_id = {}
    for e in elegidas:
        por_id.setdefault(id_toma(e[0], e[1]), []).append(e)
    nueva, usadas = [], set()
    for i in orden:
        if por_id.get(i):
            e = por_id[i].pop(0)
            nueva.append(e)
            usadas.add(id(e))
    nueva += [e for e in elegidas if id(e) not in usadas]
    out = []
    for (item, ini, _d), h in zip(nueva, huecos):
        dur = float(h["dur"])
        largo = float(item.get("dur") or 0.0)
        out.append((item, max(0.0, min(ini, largo - dur)) if largo > dur else ini, dur))
    log("  plantilla: en el orden que pusiste a mano.")
    return out


def plan_ventana(analisis, info, tipo_evento="xv"):
    """Para Material > «Qué entra al video»: los HUECOS de la plantilla (uno por corte) con la toma de cada uno y, al
    final, la foto que reemplaza al logo. [{"ruta","nombre","tipo","t","momento","id","dur"}]"""
    elegidas, final = elegir_tomas(analisis, info, tipo_evento, lambda *_a: None)
    planos = []
    for (item, ini, dur), h in zip(elegidas, info["planos"]):
        planos.append({"ruta": item.get("ruta"), "nombre": item.get("nombre"), "tipo": item.get("tipo"),
                       "t": round(float(h["ini"]), 1), "momento": item.get("momento") or "FIESTA",
                       "id": id_toma(item, ini), "dur": round(dur, 1)})
    if final is not None and float(info.get("final") or 0) > 0.5:
        it = final.get("item") or {}
        planos.append({"ruta": it.get("ruta"), "nombre": it.get("nombre"), "tipo": it.get("tipo") or "foto",
                       "t": round(float(info["planos"][-1]["fin"]) if info["planos"] else 0, 1), "momento": "INTRO",
                       "id": "", "dur": round(float(info["final"]), 1)})
    return planos


def _temblor_del_analisis(it, a, l):
    """(mejora 2778) El temblor medio del trozo [a, a + l] según el análisis (it["temblor"], cada medio segundo); None si esa
    toma no lo tiene."""
    try:
        t = it.get("temblor") or []
        q = [float(x) for x in t[int(a / 0.5):max(int(a / 0.5) + 1, int(math.ceil((a + l) / 0.5)))] if x is not None]
        return sum(q) / len(q) if q else None
    except (TypeError, ValueError):
        return None


def _medir_temblor(elegidas, info, log):
    """La correccion del estabilizador propio de cada toma en su hueco (en paralelo; lo medido queda guardado)."""
    try:
        import estabilizar as est
    except Exception as ex:
        log("  plantilla: sin estabilizador (%s)" % ex)
        return None, [None] * len(elegidas)
    from concurrent.futures import ThreadPoolExecutor
    # (23-dic, mejora 2778; VISTO en el armado de la boda 62: 3 min 51 s callado, leyendo otra vez 57 planos de 4K para nada
    # más que ordenar cuáles son firmes para la cámara lenta: nada se estabiliza, 2503) el temblor ya lo midió el análisis,
    # cada medio segundo. MEDIDO en 85 planos: el mismo orden (Spearman 0,85) y 44 de los 51 firmes, los mismos
    del_analisis = est.apagado() and _mejora_n(2778)

    def medir(par):
        (it, ini, _d), hueco = par
        if it.get("tipo") == "foto" or not it.get("ruta"):
            return None
        if del_analisis:
            t = _temblor_del_analisis(it, ini, float(hueco["fin"]) - float(hueco["ini"]))
            if t is not None:
                return {"antes": t}
        try:
            return est.calcular(it["ruta"], ini, float(hueco["fin"]) - float(hueco["ini"]), it.get("dur"))
        except Exception:
            return None
    with ThreadPoolExecutor(8) as ex:
        medidas = list(ex.map(medir, zip(elegidas, info["planos"])))
    try:
        est.guardar()
    except Exception:
        pass
    return est, medidas


def _alturas_de_pie(elegidas, info, lentos, analisis, tipo_evento, log):
    """(22-dic, mejora 2608; la persona: «sin cabeza, fuera»; VISTO en las PLANTILLA 4 y 5 del XV 19-dic: la toma de pie
    010 llenaba el 16:9 con el tercio del medio de su alto y la quinceañera salía SIN CABEZA) En una línea horizontal, a
    qué altura va cada toma DE PIE: [{"alto": centro de 0 a 1} o None (al centro, como siempre) por hueco]. La misma
    medida que miró el juez (juez_plan.de_pie)."""
    out = [None] * len(elegidas)
    try:
        van = []
        for k, (it, ini, _d) in enumerate(elegidas):
            if it.get("tipo") != "video" or it.get("horizontal", True) or not it.get("ruta") or it.get("ladeada") \
                    or it.get("girar") or _de_cabeza(it):
                continue
            dur = float(info["planos"][k]["fin"]) - float(info["planos"][k]["ini"])
            if k in lentos:                          # lo que se ve en cámara lenta: la mitad del centro (ver armar)
                ini, dur = ini + dur * (1 - LENTO_VEL) / 2.0, dur * LENTO_VEL
            van.append((k, (it, float(ini or 0.0), dur)))
        if not van or not _mejora_n(2608):
            return out
        import juez_plan
        for (k, _z), c in zip(van, juez_plan.de_pie([z for _k, z in van], analisis.get("items") or (), tipo_evento, log)):
            if abs(c - 0.5) >= 0.01:
                out[k] = {"alto": c}
        n = sum(1 for x in out if x)
        if n:
            log("  plantilla: %d de %d tomas de pie, a la altura de la cara (en horizontal se ve un tercio de su alto)." % (
                n, len(van)))
    except Exception as ex:
        log("  plantilla: las tomas de pie van al centro (%s)" % ex)
    return out


def _a_la_cara(x, item, alto_c, ancho, alto, zs=1.0):
    """(mejora 2608) Sube o baja la toma de pie para que la línea horizontal enseñe el trozo de su alto centrado en
    alto_c (0-1, de arriba abajo), sin descubrir bordes. El Tilt de DaVinci (+ hacia arriba) va, como el Pan
    (vertical.unidad_pan), en los píxeles de la toma ajustada entera —que mide el alto de la línea— y no en los de la
    línea: por eso (alto_c - 0,5) x alto. zs: lo que acerca el estabilizador. True si quedó."""
    try:
        w, h = float(item.get("ancho") or 1920), float(item.get("alto") or 1080)
        llena = float(ancho) * max(w, h) / max(1.0, min(w, h)) / float(alto)      # cuántas veces el alto de la línea mide
        tope = max(0.0, (1.0 - 1.0 / llena) / 2.0) * alto
        return bool(x.SetProperty("Tilt", round(max(-tope, min(tope, (alto_c - 0.5) * zs * alto)), 1)))
    except Exception:
        return False


def _medir_vertical(elegidas, info, lentos, analisis, tipo_evento, log):
    """(1.9.1, la persona: «si escojo plantillas, igual armas con lo de video en horizontal adaptado a vertical para
    llenar las plantillas; pule más eso») La franja 9:16 de cada toma HORIZONTAL (vertical.py: la festejada al centro,
    sin cortar caras): (modulo, [camino o None por hueco]). Los lentos, fijos (Speed Warp + un comp que se mueve no se
    probo); los demas siguen a la persona si el hueco es largo."""
    vacio = [None] * len(elegidas)
    if not info.get("vertical", True):
        return None, _alturas_de_pie(elegidas, info, lentos, analisis, tipo_evento, log)
    try:
        import vertical as vt
    except Exception as ex:
        log("  plantilla: sin encuadre vertical (%s)" % ex)
        return None, vacio
    from concurrent.futures import ThreadPoolExecutor
    if any(e[0].get("tipo") == "video" and e[0].get("horizontal", True) for e in elegidas):
        vt.preparar(log=log)                      # la IA de vista en la GPU (si cabe) y su presupuesto de tiempo
    ps = vt.protas(analisis.get("items") or [], tipo_evento)

    def medir(k):
        it, ini, h = elegidas[k][0], elegidas[k][1], info["planos"][k]
        if it.get("tipo") != "video" or not it.get("horizontal", True) or not it.get("ruta") or _de_cabeza(it):
            return None
        hueco_s = float(h["fin"]) - float(h["ini"])
        if k in lentos:                           # lo que se ve en camara lenta: la mitad del centro (ver armar)
            ini_s, dur_s = ini + hueco_s * (1 - LENTO_VEL) / 2.0, hueco_s * LENTO_VEL
        else:
            ini_s, dur_s = ini, hueco_s
        fr = vt.franja(float(it.get("ancho") or 1920), float(it.get("alto") or 1080), 1080, 1920)
        try:
            return vt.camino(vt.medir(it, ini_s, dur_s, ps, tipo_evento), fr, hueco_s, mover=k not in lentos)
        except Exception:
            return None
    t0 = time.time()
    with ThreadPoolExecutor(8) as ex:
        cams = list(ex.map(medir, range(len(elegidas))))
    vt.guardar()
    horiz = [c for (it, _i, _d), c in zip(elegidas, cams) if it.get("tipo") == "video" and it.get("horizontal", True)]
    if horiz:
        log("  plantilla: %d tomas horizontales en 9:16 (%.0f s): %s." % (len(horiz), time.time() - t0,
                                                                          vt.resumen(horiz)))
    return vt, cams


def _mejora_2892():
    """(mejora 2892) La fachada de la iglesia desde el aire va antes de que entren (en_orden_cronologico)."""
    try:
        import mejoras
        return mejoras.activa(2892)
    except Exception:
        return True


def _mejora_2028():
    """(mejora 2028) La hora estimada de una toma de reloj dudoso, dentro de SU tramo del día (en_orden_cronologico)."""
    try:
        import mejoras
        return mejoras.activa(2028)
    except Exception:
        return True


def _mejora_2029():
    """(mejora 2029) El apoyo de ida y vuelta, grabado cerca de la hora del plano que abre (intercalar_largos)."""
    try:
        import mejoras
        return mejoras.activa(2029)
    except Exception:
        return True


def _mejora_2030():
    """(mejora 2030) El reparto de las automáticas por escenas distintas de cada momento (elegir_tomas)."""
    try:
        import mejoras
        return mejoras.activa(2030)
    except Exception:
        return True


def _mejora_2035():
    try:
        import mejoras
        return mejoras.activa(2035)
    except Exception:
        return True


def _mejora_2033():
    try:
        import mejoras
        return mejoras.activa(2033)
    except Exception:
        return True


def _mejora_2031():
    """(mejora 2031) La toma que entra en el orden del día, sin pisar lo que se ve mal de ella (en_orden_cronologico)."""
    try:
        import mejoras
        return mejoras.activa(2031)
    except Exception:
        return True


def _mejora_2305():
    """(mejora 2305) Ni dos planos seguidos desde el mismo sitio, al final (sin_mismo_sitio_seguido)."""
    try:
        import mejoras
        return mejoras.activa(2305)
    except Exception:
        return True


def _mejora_2308():
    """(mejora 2308) Ningún plano en lo que se ve mal de su toma (cabe() y sin_tramo_malo)."""
    try:
        import mejoras
        return mejoras.activa(2308)
    except Exception:
        return True


def _mejora_2307():
    """(mejora 2307) Como mucho TEMA_MAX planos del mismo tema en TEMA_VENTANA seguidos (sin_mismo_tema)."""
    try:
        import mejoras
        return mejoras.activa(2307)
    except Exception:
        return True


def _mejora_2306():
    """(mejora 2306) El avance «de todo un poco» al inicio de las automáticas (avance_de_todo)."""
    try:
        import mejoras
        return mejoras.activa(2306)
    except Exception:
        return True


def _ya_lenta(it):
    """(mejora 2002) La toma YA es cámara lenta grabada («lenta_grabada» del análisis): ni lenta ni rampa encima."""
    if not (it or {}).get("lenta_grabada"):
        return False
    try:
        import mejoras
        return mejoras.activa(2002)
    except Exception:
        return True


def _ojo_del_plan(plan, log=None, vertical=None):
    """(22-dic, mejora 2553) El juez de cuadros para los planos en cámara lenta y el final de ESTA plantilla
    (juez_plan.OjoLento), con motores solo donde los tiene el_juez_repasa. Queda en el plan (Planificador.ojo)."""
    if plan is None or not hasattr(plan, "ojo"):
        return
    plan.__dict__.pop("_ojo", None)
    if plan.ojo() is not None:
        import juez_plan
        plan._ojo = juez_plan.OjoLento(log, not getattr(el_juez_repasa, "motores", True))
        if vertical is not None:                     # (mejora 2600) lo lento y el cierre, mirados ya recortados
            plan._ojo.se_ve(vertical, *getattr(el_juez_repasa, "evento", (getattr(plan, "vids", ()), "xv")))


def _elegir_lentos(elegidas, info, medidas):
    """Los planos en camara lenta: huecos largos (no el primero), 1 de cada 4 como mucho. (2-dic, «le falta más
    emoción») de los más firmes (el 60 % con menos temblor), los MÁS EMOTIVOS (_emocion_tramo); antes, solo los firmes."""
    cand = [k for k, (_e, h) in enumerate(zip(elegidas, info["planos"]))
            if k > 0 and medidas[k] and float(h["fin"]) - float(h["ini"]) >= LENTO_MIN_S
            and (_e[0].get("tipo") != "foto")]
    cand.sort(key=lambda k: medidas[k].get("antes") or 0)
    n = int(round(len(info["planos"]) * LENTO_PARTE))
    firmes = cand[:max(n, int(len(cand) * 0.6))]
    plan = getattr(elegir_tomas, "plan", None)
    try:
        valor = {k: _emocion_tramo(plan, elegidas[k][0], elegidas[k][1], elegidas[k][2]) for k in firmes}
        firmes.sort(key=lambda k: -valor[k])
    except Exception:
        valor = None
    van = []

    def repartidos(ya):
        """(22-dic, mejora 2583) Los firmes, del que más vale al que menos, repartidos por tomas y escenas y mejor donde se
        la ve de cara a ella (Planificador.lentos_repartidos). ya: la lista de los que van (crece mientras se pide)."""
        if not valor or plan is None or not hasattr(plan, "lentos_repartidos") or not _mejora_n(2583):
            return iter(firmes)
        return plan.lentos_repartidos(
            [(0.05 + max(0.0, valor[k]), k, elegidas[k][0], float(elegidas[k][1] or 0.0),
              float(info["planos"][k]["fin"]) - float(info["planos"][k]["ini"]), k) for k in firmes],
            lambda: [(elegidas[k][0], float(elegidas[k][1] or 0.0), k) for k in ya])

    def los_primeros():                          # como si todos fueran a salir elegidos
        ya = []
        for k in repartidos(ya):
            if len(ya) >= n:
                break
            ya.append(k)
        return ya
    ojo = plan.ojo() if plan is not None and hasattr(plan, "ojo") else None
    if ojo is None:
        return set(los_primeros())
    # (22-dic, mejora 2553) el juez de cuadros mira, cada medio segundo, lo que se vería en lento: algo delante, a oscuras
    # o sin cabeza se nota el doble. El que no pasa va a su velocidad y el lento es el siguiente. Antes, en una plantilla
    # nadie lo miraba (la revisión de la cámara lenta del análisis solo la leían los videos del programa)

    def trozo(k):
        l_h = float(info["planos"][k]["fin"]) - float(info["planos"][k]["ini"])
        return elegidas[k][0], float(elegidas[k][1] or 0.0) + l_h * (1.0 - LENTO_VEL) / 2.0, l_h * LENTO_VEL
    try:
        ojo.mirar([trozo(k) for k in los_primeros()])
        for k in repartidos(van):
            if len(van) >= n:
                break
            t = trozo(k)
            ojo.mirar([t])
            if plan.sucio_en(*t):
                ojo.anota_fuera(*t)
                continue
            van.append(k)
        if ojo.resumen() and ojo.f.log:
            ojo.f.log(ojo.resumen("en cámara lenta y el final"))
        return set(van)
    except Exception as ex:
        if type(ex).__name__ == "Detenido":
            raise
        return set(los_primeros())


def _sobran_cuadros(item, fps_linea):
    """(8-dic noche, mejora 73) True si la toma, al 50 %, sigue dando un cuadro REAL por cada cuadro de la línea (60 c/s
    en una línea de 30, 50 en una de 25): la cámara lenta sale con sus cuadros y Speed Warp (la IA que inventa cuadros,
    lo más caro del render) no hace falta."""
    try:
        import mejoras
        return float((item or {}).get("fps") or 0) * LENTO_VEL >= float(fps_linea or 0) - 0.05 > 0 and \
            mejoras.activa(73)
    except Exception:
        return False


def _poner_lento(resolve, x, item=None, fps_linea=None):
    try:
        ok = bool(x.SetSpeed({"Percentage": round(LENTO_VEL * 100.0, 2), "PitchCorrection": False,
                              "StretchKeyframesToFit": False, "RippleTimeline": False}))
    except Exception:
        ok = False
    if ok and _sobran_cuadros(item, fps_linea):
        try:                  # dicho a las claras: el proyecto trae Speed Warp de fábrica (calidad.poner_flujo)
            x.SetProperty("RetimeProcess", getattr(resolve, "RETIME_NEAREST", 1))
        except Exception:
            pass
    elif ok:
        try:
            x.SetProperty("RetimeProcess", resolve.RETIME_OPTICAL_FLOW)
            # (1.9.3, medido: Faster tarda la mitad y no se ve diferencia; build_trailers.SPEED_WARP_MEJOR)
            mejor = os.environ.get("TRAILER_SPEED_WARP", "").lower() == "better"
            x.SetProperty("MotionEstimation", resolve.MOTION_EST_SPEED_WARP_BETTER if mejor else
                          getattr(resolve, "MOTION_EST_SPEED_WARP_FASTER", resolve.MOTION_EST_SPEED_WARP_BETTER))
        except Exception:
            pass
    return ok


FRANJAS = (0.50, 0.30, 0.70, 0.22, 0.78)   # donde puede ir el titulo (desde arriba), en orden de preferencia
MEDIA_FRANJA = 0.08                         # medio alto del titulo (fraccion del alto)


def _cuadro_rgb(ruta, t, vertical, centro=0.5):
    """El cuadro de la toma en el segundo t, como se ve en la linea (9:16: la franja de `centro`, de 0 a 1 del ancho;
    1.9.1, vertical.py la corre a lo importante)."""
    import io
    import subprocess
    import numpy as np
    from PIL import Image
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.2f" % max(0.0, t), "-i", ruta,
                            "-frames:v", "1", "-vf", "scale=720:720:force_original_aspect_ratio=decrease",
                            "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "3", "-"],
                           capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA)
        im = Image.open(io.BytesIO(r.stdout)).convert("RGB")
    except Exception:
        return None
    w, h = im.size
    prop = 9 / 16.0 if vertical else 16 / 9.0
    if w / float(h) > prop + 0.01:                   # mas ancho que la linea: se recorta a los lados
        nw = int(h * prop)
        x0 = max(0, min(w - nw, int(round(centro * w - nw / 2.0))))
        im = im.crop((x0, 0, x0 + nw, h))
    elif w / float(h) < prop - 0.01:
        nh = int(w / prop)
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    return np.asarray(im)


def _franja_sin_caras(elegidas, info, lentos, ini_s, fin_s, log, centros=None):
    """(19-nov, la persona: «siempre que no tape la cara el caption del intro») La altura (Fusion: 0 abajo, 1 arriba)
    donde el titulo no tapa ninguna cara de las tomas que hay debajo mientras se ve. None si no se pudo mirar.
    centros: la franja 9:16 de cada toma (1.9.1: las horizontales ya no se ven al centro)."""
    try:
        import caras
        if not caras.disponible():
            return None
    except Exception:
        return None
    vertical = bool(info.get("vertical", True))
    cajas, mirados, pedidos = [], 0, []
    for k, ((item, ini, _d), h) in enumerate(zip(elegidas, info["planos"])):
        h0, h1 = float(h["ini"]), float(h["fin"])
        a, b = max(h0, ini_s), min(h1, fin_s)
        if b <= a or item.get("tipo") == "foto" or not item.get("ruta"):
            continue
        for t in (a + (b - a) * x for x in (0.15, 0.5, 0.85)):
            if k in lentos:
                src = ini + (h1 - h0) * (1 - LENTO_VEL) / 2 + (t - h0) * LENTO_VEL
            else:
                src = ini + (t - h0)
            pedidos.append((item["ruta"], src, vertical, (centros or {}).get(k, 0.5)))
    # (23-nov, MEDIDO: 4-8 s por plantilla sacando estos cuadros uno tras otro) ffmpeg a la vez; las caras, en orden
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex:
        imagenes = list(ex.map(lambda p: _cuadro_rgb(*p), pedidos))
    for img in imagenes:
        if img is None:
            continue
        mirados += 1
        alto = float(img.shape[0])
        for c in caras.detectar(img):
            cajas.append((c[1] / alto, (c[1] + c[3]) / alto, c[3] / alto))
    if not mirados:
        return None

    def tapa(centro):
        f0, f1 = centro - MEDIA_FRANJA, centro + MEDIA_FRANJA
        return sum(max(0.0, min(f1, y1 + 0.03) - max(f0, y0 - 0.03)) * (1 + 4 * hh) for y0, y1, hh in cajas)
    mejor = min(FRANJAS, key=lambda c: (round(tapa(c), 3), FRANJAS.index(c)))
    log("  plantilla: título %s (%d caras en %d cuadros del inicio%s)." % (
        {0.5: "al centro", 0.3: "arriba", 0.22: "arriba", 0.7: "abajo", 0.78: "abajo"}[mejor], len(cajas), mirados,
        "" if tapa(mejor) == 0 else "; ninguna franja quedaba libre del todo, va donde menos tapa"))
    return 1.0 - mejor


def _mover_titulo(it, y):
    comp = it.GetFusionCompByIndex(1)
    if comp is None:
        return
    for nombre in ("Template", "VeloForma"):
        tool = comp.FindTool(nombre)
        if tool is not None:
            try:
                tool.SetInput("Center", {1: 0.5, 2: y, 3: 0.0})
            except Exception:
                pass


def _textos(g, tipo_evento, nombre_xv, frase, analisis):
    """(nombre, subtitulo) del titulo del inicio, como el TEXTO NOMBRE de las versiones."""
    try:
        perfil = g["cargar_perfil"](tipo_evento)
    except Exception:
        perfil = {}
    anio = str(analisis.get("fecha") or "")[:4]

    def fmt(s):
        return (s or "").replace("{nombre}", nombre_xv).replace("{fecha}", "").replace("{anio}", anio).strip(" ·-")
    nombre = nombre_xv or fmt(perfil.get("titulo"))
    sub = fmt(frase) or (fmt(perfil.get("frase")) if nombre_xv else "")
    return nombre, sub


def _de_cabeza(item):
    """(1.8.7) La toma se ve de cabeza en DaVinci (la misma regla que build_trailers.de_cabeza: la orientacion medida de
    lo que se ve; sin medida, la rotacion de 180 del archivo). Antes las plantillas no la giraban."""
    g = (item or {}).get("girar")
    if g is not None:
        return g == 180
    try:
        return abs(int(float((item or {}).get("rotacion") or 0))) % 360 == 180
    except (TypeError, ValueError):
        return False


def _centrar_aereo(x, item, t, ancho, alto, dur_s=0.0):
    """(1.8.7) Una toma de dron horizontal en la plantilla 9:16 llena la altura y solo se ve su franja del centro (un
    tercio del ancho): con la iglesia a un lado se veia el cielo o los techos (la persona, 20-nov: «hay tomas aéreas que
    no apuntan a nada... centra al objeto que se está grabando»). La IA local de vista (encuadre.sujeto_aereo) ubica lo
    importante y la imagen se corre para dejarlo al centro, sin descubrir bordes. True si la movio."""
    try:
        import encuadre
        s = encuadre.sujeto_aereo(item["ruta"], t)
        if not s and dur_s > 1.0:                 # (1.9.10) en el medio no vio nada claro: un poco antes y después
            s = encuadre.sujeto_aereo(item["ruta"], t - dur_s * 0.3) or encuadre.sujeto_aereo(item["ruta"], t + dur_s * 0.3)
        if not s:
            return False
        w, h = float(item.get("ancho") or 16), float(item.get("alto") or 9)
        img_w = alto * max(w, h) / min(w, h)              # Fill: la altura de la linea manda, el ancho sobra
        holgura = max(0.0, (img_w - ancho) / 2.0)
        pan = max(-holgura, min(holgura, (0.5 - s[0]) * img_w))   # DaVinci: Pan = posicion X (derecha +)
        if abs(pan) < 0.03 * ancho:                       # ya estaba al centro
            return False
        import vertical                                   # (26-nov) el Pan no va en pixeles de la linea: unidad_pan
        return bool(x.SetProperty("Pan", round(pan / vertical.unidad_pan(w, h, ancho, alto), 1)))
    except Exception:
        return False


def _hay_pack():
    try:
        import packs
        return packs.instalado()
    except Exception:
        return False


def _overlays_verticales():
    try:
        import packs
        return bool(packs.overlays_verticales())
    except Exception:
        return False


def _largo_pack(item, largo, fps):
    """Cuadros de la transición del pack: los de la referencia, sin pasar de PACK_SUAVE_MAX_S ni de PACK_SUAVE_MAX_TOMA
    de la toma que entra (su Blur deja borroso todo lo que cubre)."""
    tope = int(round(PACK_SUAVE_MAX_S * fps))
    try:
        tope = min(tope, int(item.GetDuration() * PACK_SUAVE_MAX_TOMA))
    except Exception:
        pass
    return max(6, min(largo, tope))


def _transicion_pack(item, rol, dur):
    """(1.9.39, la persona: «ya no uses transiciones genéricas, usa esas») la transicion del pack de efectos (packs.py,
    mWedding) para ese rol; False sin pack o si DaVinci no la acepta (entonces va la de siempre)."""
    try:
        import packs
        return packs.poner(item, rol, dur, "start")
    except Exception:
        return False


# ---- (2-dic) la música de la plantilla que se CORTA antes que el video ---------------------------------------------
# La persona (2-dic, su Plantilla 3, bajada de TikTok): «la música se cortó y ya no hay música, los cortes no están bien
# hechos». MEDIDO: la referencia suena de 0 a 61 s y luego 153 s de silencio digital (plantilla_ref.musica_hasta); el
# video salió mudo desde el minuto y los cortes de esa parte iban al ritmo de una canción que no tenemos. Ahora suena la
# de la plantilla hasta donde llega y siguen canciones del programa (musica_propia, del estilo del tipo de evento),
# encadenadas: la primera desde su principio y la ÚLTIMA acabando con su final natural justo al terminar el video
# (como el resto del programa); y los cortes de esa parte se llevan al golpe más cercano de la canción nueva.
RELLENO_ENTRA_S = 0.5           # la canción entra este tanto antes de que se apague la de la plantilla...
RELLENO_SALE_S = 0.8            # ...que se apaga en su último tramo (el corte de TikTok es en seco)
RELLENO_CRUCE_S = 2.0           # cruce entre dos canciones del programa
RELLENO_COLA_MIN_S = 20.0       # una canción del programa no entra para sonar menos que esto
RELLENO_TARDE_MAX_S = 15.0      # una sola canción puede empezar hasta así de adentro para acabar con su final
RELLENO_LENTO_S = 2.6           # planos de media así de largos o más en esa parte: canción romántica
GOLPE_TOL_S = 0.25              # un corte se lleva al golpe si está a esto o menos
GOLPE_PLANO_MIN_S = 0.5         # ningún plano queda más corto que esto al moverlo


# ---- (22-dic, mejora 2580) los cortes, al ritmo de la canción que de verdad SUENA ---------------------------------------
# MEDIDO en el armado real de la Horizontal 1 del XV 19-dic, con «Música cristiana»: sus cortes salían del compás de la
# canción de antes (2,2 s) y encima sonaba otra (2,04 s y, en la fiesta, 3,34 s): el 49 % caía en un golpe (al azar, 27 %)
# y el 22 % en un compás. La Horizontal 2, que conserva la suya: 100 % y 96 %.
SUENA_GOLPE_TOL_S = 0.45        # al acabar, un corte se corre hasta esto para caer en el golpe más cercano...
SUENA_COMPAS_TOL_S = 0.25       # ...y si hay un inicio de compás a esto o menos, a él


def al_ritmo_de_lo_que_suena(info, tipo_evento, log=print):
    """(mejora 2580) Con la música cristiana puesta (info «musica_cristiana»), los cortes de una automática se planean con
    los golpes, compases y fuerza de ESA mezcla (automaticas.ritmo_de_mezcla), no con los de la canción que ya no suena.
    Copia de info con «ritmo» y «planos» nuevos; la misma info si no se puede (se queda como estaba)."""
    if not (_mejora_n(2580) and info.get("automatico") and (info.get("ritmo") or {}).get("golpes")):
        return info
    import automaticas
    r = _ritmo_que_suena(info, tipo_evento)
    if not r:
        return info
    n_fotos = sum(1 for p in info.get("planos") or [] if p.get("foto_intro"))
    corte = automaticas.CORTE_VERTICAL if info.get("vertical") else automaticas.CORTE_HORIZONTAL
    planos = automaticas._planear(r, float(info["dur"]), corte, n_fotos,
                                  semilla=sum(ord(ch) for ch in str(info.get("nombre") or "")))
    if len(planos) < 0.5 * len(info.get("planos") or []) or abs(float(planos[-1]["fin"]) - float(info["dur"])) > 0.5:
        return info                                  # (un compás mal medido no deja el video en cuatro planos)
    log("  plantilla: los cortes, al ritmo de la música que de verdad suena (%d cortes, %d golpes; mejora 2580)." % (
        len(planos) - 1, len(r["golpes"])))
    return dict(info, ritmo=r, planos=planos)


def _ritmo_que_suena(info, tipo_evento, vistos=None, escena=None):
    """El «ritmo» (automaticas.ritmo_de_mezcla) de la música cristiana de info; None si no se pudo medir."""
    import automaticas
    import musica_cristiana
    return automaticas.ritmo_de_mezcla(info["musica_cristiana"], musica_cristiana.plan(info, tipo_evento, vistos, escena),
                                       float(info["dur"]))


def cortes_a_lo_que_suena(info, elegidas, fps, log=print):
    """(mejora 2580) Con la música ya definitiva (el cambio de canción se corre a un corte que se ve: 2540, y lo que sigue
    suena corrido), cada corte que quedó fuera de golpe va al inicio de compás a SUENA_COMPAS_TOL_S o al golpe más cercano
    (hasta SUENA_GOLPE_TOL_S). La toma de antes dura un poco más o un poco menos y la de después empieza ese tanto
    después o antes: ningún cuadro cambia de sitio. Ni las fotos de la intro ni un plano a menos de GOLPE_PLANO_MIN_S.
    Cambia elegidas y pone info["planos"] nuevos. Devuelve cuántos corrió."""
    import bisect
    r = info.get("ritmo") or {}
    golpes, compases = sorted(r.get("golpes") or []), sorted(r.get("compases") or [])
    if len(golpes) < 8:
        return 0
    planos = [dict(p) for p in info.get("planos") or []]
    n = min(len(planos), len(elegidas))

    def cerca(xs, t, tol):
        i = bisect.bisect_left(xs, t)
        xs = [x for x in xs[max(0, i - 1):i + 1] if abs(x - t) <= tol]
        return min(xs, key=lambda x: abs(x - t)) if xs else None
    corridos, mov = 0, {}
    for k in range(1, n):
        t = float(planos[k]["ini"])
        if planos[k].get("foto_intro") or planos[k - 1].get("foto_intro") or (cerca(compases, t, 0.6 / fps) is not None):
            continue
        ya = cerca(golpes, t, 0.6 / fps) is not None     # ya en un golpe: solo se corre a un compás
        g_ = cerca(compases, t, SUENA_COMPAS_TOL_S)
        if g_ is None and not ya:
            g_ = cerca(golpes, t, SUENA_GOLPE_TOL_S)
        if g_ is None:
            continue
        nuevo = round(round(g_ * fps) / float(fps), 3)
        d = nuevo - t
        (it_a, ini_a, dur_a), (it_b, ini_b, dur_b) = elegidas[k - 1][:3], elegidas[k][:3]
        if abs(d) < 0.5 / fps or dur_a + d < GOLPE_PLANO_MIN_S or dur_b - d < GOLPE_PLANO_MIN_S:
            continue
        largo_a = float((it_a or {}).get("video_dur") or (it_a or {}).get("dur") or 0.0)
        if (d > 0 and largo_a and ini_a + dur_a + d > largo_a - 0.05) or (d < 0 and ini_b + d < 0.0):
            continue                                 # no hay más toma por ese lado
        elegidas[k - 1] = (it_a, ini_a, dur_a + d) + tuple(elegidas[k - 1][3:])
        elegidas[k] = (it_b, ini_b + d, dur_b - d) + tuple(elegidas[k][3:])
        planos[k - 1].update(fin=nuevo, dur=round(nuevo - float(planos[k - 1]["ini"]), 3))
        planos[k].update(ini=nuevo, dur=round(float(planos[k]["fin"]) - nuevo, 3))
        mov[round(t, 2)] = d
        corridos += 1
    if corridos:
        info["planos"] = planos
        info["destellos"] = [round(float(x) + next((v for t, v in mov.items() if abs(float(x) - t) <= 0.3), 0.0), 2)
                             for x in info.get("destellos") or []]
        log("  plantilla: %d corte%s corrido%s al golpe de la música que suena (mejora 2580)." % (
            corridos, "" if corridos == 1 else "s", "" if corridos == 1 else "s"))
    return corridos


ELEGIR_VUELTAS = 4


def _elegir_con_el_juez(analisis, info, tipo_evento, log):
    """(23-dic, mejora 2655; VISTO en los AUTOMATICO del XV 19-dic, con 11 tomas verticales: el juez vio malos 2 y 3 planos
    de la hora loca y ya no quedaba otra toma con qué cambiarlos; repartiendo el video de otra manera, sí) elegir_tomas y, si
    al juez le quedan planos malos sin recambio, otra vez sabiendo ya lo que vio (mejora 2654), mientras vea algo nuevo: se
    queda la vuelta con menos malos (la primera, a igualdad). `info` queda con los planos de esa vuelta. (elegidas, final, g)."""
    import copy

    def copia(d):
        return {k: list(v) if isinstance(v, list) else set(v) if isinstance(v, set) else v for k, v in d.items()}
    funciones = (elegir_tomas, calcar, el_juez_repasa)       # lo que dejan apuntado para el resto del armado

    def foto(info_x, r_x):
        return dict(info_x), copia(_VARIEDAD), [(f, dict(f.__dict__)) for f in funciones], r_x
    info_0, variedad_0 = copy.deepcopy(info), copia(_VARIEDAD)
    elegir_tomas.juez = None
    r = elegir_tomas(analisis, info, tipo_evento, log, con_g=True)
    rj = getattr(elegir_tomas, "juez", None) or {}
    if not _mejora_n(2655) or not rj.get("quedan") or not rj.get("grande"):
        return r                                 # nada malo, o nada nuevo mirado: otra vuelta saldría igual
    mejor, quedan, cuenta = foto(info, r), rj["quedan"], [rj["quedan"]]
    for _vez in range(ELEGIR_VUELTAS):
        _VARIEDAD.clear()
        _VARIEDAD.update(copia(variedad_0))
        info_n = copy.deepcopy(info_0)
        elegir_tomas.juez = None
        log("  plantilla: otra vuelta, sabiendo ya lo que vio el juez.")
        try:
            r_n = elegir_tomas(analisis, info_n, tipo_evento, log, con_g=True)
        except Exception as ex:
            log("  plantilla: la otra vuelta no salió (%s)" % ex)
            break
        rj = getattr(elegir_tomas, "juez", None) or {}
        if not rj.get("vistos"):                 # sin el juez no se puede comparar
            break
        cuenta.append(rj["quedan"])
        if rj["quedan"] < quedan:
            mejor, quedan = foto(info_n, r_n), rj["quedan"]
        if not rj["quedan"] or not rj.get("grande"):
            break
    log("  plantilla: planos malos sin recambio en cada vuelta: %s; va la de %d." % (
        " > ".join(str(n) for n in cuenta), quedan))
    info.clear()
    info.update(mejor[0])
    _VARIEDAD.clear()
    _VARIEDAD.update(mejor[1])
    for f, d in mejor[2]:
        f.__dict__.clear()
        f.__dict__.update(d)
    return mejor[3]


def musica_y_tomas(info, analisis, tipo_evento, fps, log=print):
    """La música de la plantilla y sus tomas, lo primero de `armar` (aparte para planear en seco lo mismo que arma):
    (info, falta_musica, elegidas, final, g)."""
    falta_musica = None
    musica_cr = None
    try:                                          # (mejora 2502) «Música cristiana»: el mismo armado, otra música
        import musica_cristiana
        musica_cr = musica_cristiana.hacer(info, tipo_evento, log)
    except Exception as ex:
        log("Aviso: plantilla «%s»: sin música cristiana (%s): suena la suya." % (info.get("nombre"), ex))
    if musica_cr:
        info = dict(info, musica_cristiana=musica_cr)
        try:                                      # (mejora 2580) los cortes, al ritmo de la que suena
            info = al_ritmo_de_lo_que_suena(info, tipo_evento, log)
        except Exception as ex:
            log("  plantilla: los cortes, al ritmo de la canción de antes (%s)" % ex)
    else:
        try:                                      # (2-dic) la música de la plantilla que se corta (TikTok): sigue otra
            falta_musica = _musica_que_falta(info, tipo_evento, log)
            if falta_musica and not falta_musica.get("completa"):   # y los cortes de esa parte, a su ritmo (antes
                info = _cortes_al_golpe(info, falta_musica, fps, log)  # de elegir las tomas); con la completa, los suyos
        except Exception as ex:
            log("  plantilla: no se pudo completar la música (%s)" % ex)
            falta_musica = None
    elegidas, final, g = _elegir_con_el_juez(analisis, info, tipo_evento, log)
    vistos, de_escena = [], []
    if musica_cr and _mejora_n(2540):             # (22-dic) el cambio de canción, en un corte donde la imagen cambia
        try:
            antes = list(getattr(musica_cristiana.hacer, "cambios", None) or [])
            vistos = _cortes_que_se_ven(getattr(elegir_tomas, "plan", None), elegidas, info["planos"],
                                        getattr(elegir_tomas, "fotos", None) or {}) if antes else []
            if vistos:
                de_escena = list(getattr(_cortes_que_se_ven, "escena", None) or [])
                otra = musica_cristiana.hacer(info, tipo_evento, lambda *_a: None, cortes_vistos=vistos,
                                              cortes_escena=de_escena)
                ahora = list(getattr(musica_cristiana.hacer, "cambios", None) or [])
                if otra:
                    info = dict(info, musica_cristiana=otra, cambio_musica=ahora[0] if ahora else None)
                    if ahora and abs(ahora[0] - antes[0]) > 0.05:
                        log("  plantilla: el cambio de canción pasa del %.1f s al %.1f s, donde %s (en el %.1f s seguía "
                            "la misma escena)." % (antes[0], ahora[0], "empieza otra escena" if any(
                                abs(ahora[0] - c) < 0.05 for c in de_escena) else "la imagen cambia de toma", antes[0]))
                    elif ahora:
                        log("  plantilla: el cambio de canción (%.1f s) cae en un corte donde la imagen cambia de toma."
                            % ahora[0])
            elif antes:
                log("  plantilla: el cambio de canción se queda en el %.1f s (sin un corte cerca donde la imagen cambie)."
                    % antes[0])
        except Exception as ex:
            log("  plantilla: el cambio de canción se queda en su corte (%s)" % ex)
    if musica_cr and _mejora_n(2580):
        try:                                      # ya con la música definitiva: ningún corte fuera de su golpe
            r = _ritmo_que_suena(info, tipo_evento, vistos or None, de_escena or None)
            if r:
                info["ritmo"] = r
                cortes_a_lo_que_suena(info, elegidas, fps, log)
        except Exception as ex:
            log("  plantilla: los cortes sin ajustar al golpe final (%s)" % ex)
    return info, falta_musica, elegidas, final, g


def _papel_relleno(info, hasta):
    """El papel de la canción que sigue (musica_propia): «romantica» si esa parte va lenta (planos largos), si no
    «fiesta» o «epica» según el momento que muestra la plantilla ahí (info «estructura»)."""
    planos = [p for p in info.get("planos") or [] if float(p["ini"]) >= hasta - 0.5]
    media = sum(float(p["dur"]) for p in planos) / len(planos) if planos else 3.0
    if media >= RELLENO_LENTO_S:
        return "romantica"
    mom = next((e.get("momento") for e in info.get("estructura") or []
                if float(e.get("desde", 0)) <= hasta < float(e.get("hasta", 0))), None)
    return "fiesta" if mom == "FIESTA" else "epica"


def _cadena(hueco_s, pistas):
    """[(ruta, segundo de inicio en la canción, segundo de fin, segundo en que entra contando desde el corte)] que
    llenan hueco_s. pistas: [(ruta, entrada, final natural)]. La última acaba con su final natural al terminar."""
    pistas = [p for p in pistas if p[2] - p[1] >= RELLENO_COLA_MIN_S]
    if not pistas or hueco_s <= 0:
        return []
    largo = lambda p: p[2] - p[1]
    justas = [p for p in pistas if 0.0 <= largo(p) - hueco_s <= RELLENO_TARDE_MAX_S]
    if justas:                                       # una sola, empezando un poco adentro
        r, _e, f = min(justas, key=lambda p: largo(p) - hueco_s)
        return [(r, f - hueco_s, f, 0.0)]
    ultima = min(pistas, key=largo)
    t_ult = hueco_s - largo(ultima)
    if t_ult <= 0:                                   # ni la más corta cabe entera: desde su principio, con fundido
        return [(ultima[0], ultima[1], ultima[1] + hueco_s, 0.0)]
    largas = sorted([p for p in pistas if p[0] != ultima[0]], key=lambda p: -largo(p)) or [ultima]
    out, t, k = [], 0.0, 0
    while t < t_ult - 0.01 and k < 12:
        r, e, f = largas[k % len(largas)]
        k += 1
        if t + largo((r, e, f)) >= t_ult + RELLENO_CRUCE_S:
            out.append((r, e, e + (t_ult + RELLENO_CRUCE_S - t), t))
            break
        out.append((r, e, f, t))                     # suena entera y la siguiente entra en su final (como un disco)
        t += largo((r, e, f))
        if t_ult + RELLENO_CRUCE_S - t < 8.0:        # lo que queda no da para otra: la última entra ya
            t_ult = t - RELLENO_CRUCE_S
            break
    out.append((ultima[0], ultima[1], ultima[2], max(0.0, t_ult)))
    return out


def _musica_que_falta(info, tipo_evento, log=print):
    """None si la música de la plantilla llega al final; si no {"hasta": s, "papel", "canciones": [(ruta, ini, fin,
    segundo de la línea)]}. (2-dic) Si la persona dejó la canción COMPLETA en la carpeta de la plantilla y es la misma
    grabación: {"hasta", "completa": (ruta, segundo de la canción en el 0 de la plantilla)}, aunque no esté cortada."""
    import plantilla_ref
    hasta = plantilla_ref.musica_hasta(info, log)
    dur = float(info.get("dur") or 0.0)
    cancion = plantilla_ref.cancion_completa(info, log)
    if cancion:
        al = plantilla_ref.alinear_cancion(info, cancion, log)
        if al and os.path.basename(cancion) == plantilla_ref.ALARGADA:
            log("  plantilla: su música venía cortada a los %d s: suena la MISMA canción alargada con ella misma hasta "
                "el final (sin otra canción)." % int(hasta or 0))
        if al:
            if os.path.basename(cancion) != plantilla_ref.ALARGADA:
                log("  plantilla: suena su canción completa («%s», desde %d:%02d) en lugar de la de la referencia." % (
                    os.path.basename(cancion), al["ini"] // 60, al["ini"] % 60))
            return {"hasta": hasta or dur, "completa": (cancion, float(al["ini"])), "canciones": []}
        log("Aviso: plantilla «%s»: «%s» no es la misma grabación que su música (parecido %.2f): no se usa." % (
            info.get("nombre"), os.path.basename(cancion), float((info.get("cancion_alineada") or {}).get("parecido")
                                                                 or 0.0)))
    if hasta is None or hasta >= dur - plantilla_ref.MUSICA_CORTADA_S:
        return None
    try:
        import musica_propia
        cat = musica_propia.catalogo(tipo_evento)
        if not cat:                                  # con «música de la plantilla» en Ajustes: las del tipo de evento
            q = musica_propia.POR_TIPO.get(str(tipo_evento or "xv").lower(), "EMOTIVO")
            est_t = next((n for n in musica_propia.estilos() if q in n.upper()), "")
            for p in (musica_propia.pistas(est_t) if est_t else []):
                if not p["quitada"]:
                    cat.setdefault(p["papel"], []).append(p["ruta"])
    except Exception as ex:
        log("Aviso: plantilla «%s»: sin canciones del programa para seguir la música (%s)." % (info.get("nombre"), ex))
        return None
    papel = _papel_relleno(info, hasta)
    orden = [papel] + [x for x in ("romantica", "epica", "fiesta") if x != papel]
    pistas = []
    for x in orden:
        for r in cat.get(x) or []:
            m = musica_propia.medidas(r)
            if m and m[1] - m[0] >= RELLENO_COLA_MIN_S:
                pistas.append((r, float(m[3] or m[0]), float(m[4] or m[1])))
        if pistas:
            papel = x
            break
    entra = max(0.0, hasta - RELLENO_ENTRA_S)
    canciones = [(r, a, b, entra + t) for r, a, b, t in _cadena(dur - entra, pistas)]
    if not canciones:
        log("Aviso: plantilla «%s»: su música acaba en %d:%02d y no hay canciones del programa para seguir." % (
            info.get("nombre"), hasta // 60, hasta % 60))
        return None
    log("  plantilla: su música acaba en %d:%02d (de %d:%02d): siguen %s del programa (%s), la última con su final." % (
        hasta // 60, hasta % 60, dur // 60, dur % 60, ", ".join(os.path.splitext(os.path.basename(c[0]))[0]
                                                                 for c in canciones), papel))
    return {"hasta": hasta, "papel": papel, "canciones": canciones}


def _cortes_al_golpe(info, falta, fps, log=print):
    """Copia de info con los cortes de la parte sin música llevados al golpe (o, mejor, al inicio de compás) más
    cercano de las canciones nuevas (±GOLPE_TOL_S). Los destellos que caían en un corte movido se mueven con él."""
    import ritmo
    tramos = [(r, a, t, b - a) for r, a, b, t in falta["canciones"]]
    golpes = [f / float(fps) for f in ritmo.golpes(None, fps, None, log, tramos=tramos)]
    compases = [f / float(fps) for f in (ritmo.ULTIMO.get("compases") or [])]
    if len(golpes) < 8:
        return info
    planos = [dict(p) for p in info.get("planos") or []]
    desde = float(falta["hasta"]) + 0.2
    movidos, mov = 0, {}
    for k in range(1, len(planos)):
        t = float(planos[k]["ini"])
        if t < desde:
            continue
        cerca_c = [c for c in compases if abs(c - t) <= GOLPE_TOL_S]
        cerca_g = [g_ for g_ in golpes if abs(g_ - t) <= GOLPE_TOL_S]
        if not (cerca_c or cerca_g):
            continue
        nuevo = min(cerca_c or cerca_g, key=lambda x: abs(x - t))
        nuevo = round(round(nuevo * fps) / float(fps), 3)
        a_ant = float(planos[k - 1]["ini"])
        fin_k = float(planos[k]["fin"])
        if nuevo - a_ant < GOLPE_PLANO_MIN_S or fin_k - nuevo < GOLPE_PLANO_MIN_S or abs(nuevo - t) < 0.5 / fps:
            continue
        planos[k - 1]["fin"] = nuevo
        planos[k - 1]["dur"] = round(nuevo - a_ant, 3)
        planos[k]["ini"] = nuevo
        planos[k]["dur"] = round(fin_k - nuevo, 3)
        mov[round(t, 2)] = nuevo - t
        movidos += 1
    if not movidos:
        return info
    destellos = []
    for d in info.get("destellos") or []:
        delta = next((v for t, v in mov.items() if abs(float(d) - t) <= 0.3), 0.0)
        destellos.append(round(float(d) + delta, 2))
    log("  plantilla: %d cortes de la parte sin su música llevados al golpe de la canción nueva." % movidos)
    return dict(info, planos=planos, destellos=destellos)


def _musica_para_davinci(info, musica, log=print):
    """(8-dic, VISTO: «Acceso denegado» al rehacer la música de AUTOMATICO 1; Restart Manager: la tenía abierta DaVinci
    Resolve, y la siguió teniendo después de cerrar y borrar el proyecto del evento) a DaVinci va una COPIA de la música
    de una automática (DATOS/musica_automaticas/<nombre> <tamaño>.m4a, una por versión de la música): la de la plantilla
    nunca queda abierta y se puede rehacer cuando haga falta. Si no se puede copiar, la de la plantilla."""
    try:
        import shutil
        destino = os.path.join(os.path.dirname(os.path.dirname(info["carpeta"])), "musica_automaticas")
        os.makedirs(destino, exist_ok=True)
        st_ = os.stat(musica)
        copia = os.path.join(destino, "%s %d %d.m4a" % (info.get("nombre") or "AUTOMATICA", st_.st_size,
                                                       int(st_.st_mtime)))
        if not (os.path.isfile(copia) and os.path.getsize(copia) == st_.st_size):
            shutil.copyfile(musica, copia + ".tmp")
            os.replace(copia + ".tmp", copia)
        return copia
    except Exception as ex:
        log("  plantilla: la música va de su carpeta (sin copia: %s)" % ex)
        return musica


ESCENA_CLIP, ESCENA_DINO = 0.80, 0.70   # por debajo de los DOS, el corte es a OTRA escena (MEDIDO en el XV 13-dic:
#                                         dron > baile 0,76 y 0,42; dos trozos del mismo baile 0,83-0,93 y 0,80-0,90)


def _cortes_que_se_ven(plan, elegidas, planos, fotos=()):
    """(22-dic, mejora 2540; la persona: «el tráiler tiene un corte a otra música muy brusco y no lo difumina con un
    corte de otra toma». MEDIDO en la línea armada del XV 13-dic: la canción cambiaba en el 120,07 s, un corte entre
    dos trozos del mismo baile —toma 025 > 023 > 025—, que no se nota) Los segundos de la línea donde la imagen CAMBIA
    de verdad: el corte entre dos planos seguidos de tomas distintas que no se ven igual ni desde el mismo sitio
    (_repite: CLIP y DINOv2), sin contar las fotos."""
    def huella(i):
        it = elegidas[i][0] or {}
        if plan is None or not it.get("ruta"):
            return None, None
        t = 0.0 if it.get("tipo") == "foto" else float(elegidas[i][1] or 0.0) + float(elegidas[i][2] or 0.0) / 2.0
        try:
            return _huellas_en(plan, it, t)
        except Exception:
            return None, None
    n = min(len(elegidas), len(planos))
    hs = [huella(i) for i in range(n)]
    out, escena = [], []
    for i in range(1, n):
        a, b = elegidas[i - 1][0] or {}, elegidas[i][0] or {}
        if not a.get("ruta") or not b.get("ruta") or a["ruta"] == b["ruta"] or i in fotos or (i - 1) in fotos:
            continue
        if _repite(hs[i], [hs[i - 1]]):
            continue
        t = round(float(planos[i].get("ini") or 0.0), 3)
        out.append(t)
        (h, d), (o, od) = hs[i], hs[i - 1]
        if h is not None and o is not None and float(h @ o) < ESCENA_CLIP and \
                (d is None or od is None or float(d @ od) < ESCENA_DINO):
            escena.append(t)                         # otra escena: ni se parece ni es el mismo sitio
    _cortes_que_se_ven.escena = escena
    return out


def _musica_de(info):
    """La música que suena en el video de la plantilla: la cristiana hecha a su medida (mejora 2502) o su musica.m4a."""
    return info.get("musica_cristiana") or os.path.join(info.get("carpeta") or "", "musica.m4a")


def _musica_del_plan(info, falta=None):
    """(mejora 2623) La música que _poner_musica va a poner, con el formato de vista_previa._items, para dibujar su onda
    mientras caen los clips."""
    dur = float(info.get("dur") or 0.0)

    def trozo(pista, t0, t1, ruta, src):
        return {"pista": pista, "t0": round(t0, 3), "t1": round(t1, 3), "ruta": ruta, "src": round(src, 3),
                "src_dur": round(t1 - t0, 3)}
    if falta and falta.get("completa"):
        return [trozo(PISTA_A, 0.0, dur, falta["completa"][0], float(falta["completa"][1] or 0.0))]
    out = [trozo(PISTA_A, 0.0, float(falta["hasta"]) if falta else dur, _musica_de(info), 0.0)]
    for k, (ruta, a, b, t) in enumerate((falta or {}).get("canciones") or []):
        out.append(trozo(PISTA_A + 1 + k % 2, float(t), float(t) + float(b) - float(a), ruta, float(a)))
    return [x for x in out if x["t1"] > x["t0"] and os.path.isfile(x["ruta"])]


def _poner_musica(mp, tl, root, info, falta, st, fps, log=print):
    """La música de la plantilla (hasta donde suena, si se corta) y las canciones que siguen, en pistas «MUSICA»
    alternas para que se crucen, al mismo volumen que la de la plantilla. Devuelve cuántos clips puso."""
    musica = _musica_de(info)
    if info.get("automatico") and not info.get("musica_cristiana"):
        musica = _musica_para_davinci(info, musica, log)
    mp.SetCurrentFolder(_carpeta(mp, _carpeta(mp, root, "05 MUSICA"), "PLANTILLAS"))
    m = mp.ImportMedia([musica]) or []
    if not m:
        return 0
    # (2-dic, PROBADO en DaVinci 21.2.1: un clip de SOLO audio cuenta sus cuadros a 24 c/s —GetClipProperty("FPS") 24—
    # aunque la línea vaya a 25 o 30; con los cuadros de la línea la música de la HORIZONTAL 3, de 214,4 s, ocupaba 223,3 s
    # —8,9 s de silencio pasado su archivo— y la línea acababa 9 s DESPUÉS de la imagen: negro si se renderiza entera)
    # los cuadros de la fuente se cuentan a SU velocidad; donde va en la línea, a la de la línea
    dur_s = float(info.get("dur") or 0)
    dur_f = int(round(dur_s * fps))
    if falta and falta.get("completa"):              # (2-dic) la canción completa que dejó la persona, entera
        ruta_c, ini_c = falta["completa"]
        c = mp.ImportMedia([ruta_c]) or []
        if c:
            af = _fps_clip(c[0], fps)
            a_f = int(round(ini_c * af))
            r = mp.AppendToTimeline([{"mediaPoolItem": c[0], "startFrame": a_f, "endFrame": a_f + int(round(dur_s * af)),
                                      "mediaType": 2,
                                      "trackIndex": PISTA_A, "recordFrame": st}]) or []
            if r:
                try:
                    import mezcla
                    ref_l = mezcla.medir_lufs(musica, 0.0, min(60.0, float(falta["hasta"] or 60.0)))
                    med = mezcla.medir_lufs(ruta_c, ini_c, min(60.0, float(falta["hasta"] or 60.0)))
                    if ref_l is not None and med is not None:
                        r[0].SetProperty("AudioVolume", round(max(mezcla.GANANCIA[0], min(mezcla.GANANCIA[1],
                                                                                            ref_l - med)), 1))
                    if _fin_natural_de(ruta_c) > ini_c + dur_f / fps + 1.0:      # la canción sigue: se apaga
                        r[0].SetFades({"FadeIn": 0, "FadeOut": int(2.0 * fps)})
                except Exception:
                    pass
                return 1
        log("  plantilla: no se pudo poner la canción completa: va la de la referencia.")
        falta = None if not plantilla_ref_cortada(info) else falta
    mf = _fps_clip(m[0], fps)
    if not falta or falta.get("completa"):           # suena entera: como siempre
        mp.AppendToTimeline([{"mediaPoolItem": m[0], "startFrame": 0, "endFrame": int(round(dur_s * mf)), "mediaType": 2,
                              "trackIndex": PISTA_A, "recordFrame": st}])
        return 1
    hasta_f = int(round(float(falta["hasta"]) * mf))
    puestos = 0
    r0 = mp.AppendToTimeline([{"mediaPoolItem": m[0], "startFrame": 0, "endFrame": hasta_f, "mediaType": 2,
                               "trackIndex": PISTA_A, "recordFrame": st}]) or []
    if r0:
        puestos += 1
        try:
            r0[0].SetFades({"FadeIn": 0, "FadeOut": int(RELLENO_SALE_S * fps)})
        except Exception:
            pass
    try:
        tl.SetTrackName("audio", PISTA_A, "MUSICA PLANTILLA")
    except Exception:
        pass
    pistas = []                                      # dos pistas más para que las canciones se crucen
    for nombre_p in ("MUSICA 2", "MUSICA 3"):
        if not (tl.AddTrack("audio", "stereo") or tl.AddTrack("audio")):
            break
        pistas.append(tl.GetTrackCount("audio"))
        tl.SetTrackName("audio", pistas[-1], nombre_p)
    if not pistas:
        pistas = [PISTA_A]
    # mismo volumen que la música de la plantilla (sus ultimos 30 s, que es lo que se oye antes del cruce)
    try:
        import mezcla
        ref_lufs = mezcla.medir_lufs(musica, max(0.0, falta["hasta"] - 30.0), min(30.0, falta["hasta"]))
    except Exception:
        mezcla, ref_lufs = None, None
    canciones = falta["canciones"]
    for k, (ruta, a, b, t) in enumerate(canciones):
        c = mp.ImportMedia([ruta]) or []
        if not c:
            continue
        af = _fps_clip(c[0], fps)                 # los cuadros de la canción, a SU velocidad (24 en un audio)
        r = mp.AppendToTimeline([{"mediaPoolItem": c[0], "startFrame": int(round(a * af)),
                                  "endFrame": int(round(a * af)) + int(round((b - a) * af)), "mediaType": 2,
                                  "trackIndex": pistas[k % len(pistas)], "recordFrame": st + int(round(t * fps))}]) or []
        if not r:
            log("  plantilla: no se pudo poner la canción %s." % os.path.basename(ruta))
            continue
        puestos += 1
        ultima = k == len(canciones) - 1
        entra = int(0.3 * fps) if k == 0 else int(min(RELLENO_CRUCE_S, 1.5) * fps)
        sale = 0 if ultima and b >= _fin_natural(ruta) - 0.5 else int(RELLENO_CRUCE_S * fps)
        try:
            r[0].SetFades({"FadeIn": entra, "FadeOut": sale})
        except Exception:
            pass
        if mezcla is not None and ref_lufs is not None:
            try:
                med = mezcla.medir_lufs(ruta, a + min(10.0, (b - a) / 3.0), min(30.0, b - a))
                if med is not None:
                    g_ = round(max(mezcla.GANANCIA[0], min(mezcla.GANANCIA[1], ref_lufs - med)), 1)
                    r[0].SetProperty("AudioVolume", g_)
            except Exception:
                pass
    return puestos


def _fps_clip(clip, defecto):
    """Los cuadros por segundo con que DaVinci cuenta la FUENTE de un clip (24 en uno de solo audio)."""
    try:
        return float(clip.GetClipProperty("FPS") or 0) or float(defecto)
    except Exception:
        return float(defecto)


def plantilla_ref_cortada(info):
    try:
        import plantilla_ref
        return plantilla_ref.musica_cortada(info)
    except Exception:
        return False


def _fin_natural_de(ruta):
    """Hasta dónde suena un archivo cualquiera (s)."""
    try:
        import plantilla_ref
        return float(plantilla_ref.fin_de_musica(ruta) or 0.0)
    except Exception:
        return 0.0


def _fin_natural(ruta):
    try:
        import musica_propia
        return float(musica_propia.medidas(ruta)[4] or musica_propia.medidas(ruta)[1])
    except Exception:
        return 0.0


# ---- (2-dic, la persona: «pule más el inicio y el final y los captions»; «aprovecha los plugins de mWedding») ----------
# VISTO en su Plantilla 3 contra la referencia: acababa en una foto con barras negras quieta 4,5 s, sin cierre, y el
# último plano era gente con zancos en vez de la festejada. Ahora el último plano es de ella y la foto final llena el
# cuadro con la TARJETA FINAL del pack (fecha y nombre). (2-dic, más tarde: «que no exista ningún cuadro negro») sin
# fundidos desde o hacia negro: la primera imagen entra entera y la foto final se queda hasta el último cuadro.


SFX_AUTO_MARGEN_S = 1.0           # nada a menos de esto del final de la intro de fotos (trae su propio sonido)
SFX_AUTO_TRAMO_S = 6.0            # un cambio de momento cuenta si el de antes y el nuevo duran al menos esto seguidos
SONIDO_VISTO_EN = ("TRAILER PLANTILLA 5",)     # (26-dic, mejora 3100) dónde suena lo que pasa en cada plano (sonido_visto): la Horizontal 2


def sfx_automatica(tl, mp, root, info, fps, elegidas, lentos=(), log=print, items=()):
    """(21-dic, mejora 2394; la persona: «mejora… los SFX de todas las plantillas») Las plantillas AUTOMÁTICAS
    (Horizontal 1 y 2, AUTOMATICO 1-3) cortan todo «al corte»: el whoosh de los fundidos (banco_sfx.reel) nunca les
    tocaba y sonaban solo con su música. Ahora llevan el diseño sonoro de los videos del programa (banco_sfx.disenar,
    pista «DISEÑO SONORO»): subida que termina en un golpe donde la canción pasa a la de FIESTA (info «fiesta_desde»,
    si el evento tiene tomas de fiesta), un aire suave en cada cambio de momento del día, un golpe grave suave donde
    entra una cámara lenta y otro al empezar el último plano. Nunca sobre la intro de fotos (trae su SFX dentro) ni
    sobre una voz (pista VOZ). Las plantillas de la persona no se tocan: su música ya trae sus sonidos. Devuelve
    {tipo: cuántos} o {}."""
    # (27-dic, 3106; VISTO en el registro: «solo» es «vertical» en las AUTOMATICO 1-3, y desde el principio salían sin un solo sonido)
    if not (SFX_REEL and info.get("automatico") and (not info.get("solo") or info.get("solo") == "vertical" and _mejora_n(3106)) and _mejora_n(2394)):
        return {}
    import banco_sfx
    if not banco_sfx.hay():
        return {}
    huecos = list(info.get("planos") or [])
    pares = [(e, h) for e, h in zip(elegidas, huecos) if e and e[0]]
    if len(pares) < 4:
        return {}
    st = tl.GetStartFrame()

    def cuadro(h):
        return int(round(float(h.get("ini") or 0.0) * fps))
    evitar = []
    fin_intro = max([float(h.get("fin") or 0.0) for _e, h in pares if h.get("foto_intro")] or [0.0])
    if fin_intro:
        evitar.append((0, int(round((fin_intro + SFX_AUTO_MARGEN_S) * fps))))
    voces = []
    try:                                             # las voces clave (mejora 2385): nada encima
        for k in range(1, int(tl.GetTrackCount("audio") or 0) + 1):
            if str(tl.GetTrackName("audio", k) or "").strip().upper().startswith("VOZ"):
                voces += [(x.GetStart() - st, x.GetEnd() - st) for x in tl.GetItemListInTrack("audio", k) or []]
    except Exception:
        pass
    evitar += voces
    # los capítulos de verdad: tandas seguidas del mismo momento del día de al menos SFX_AUTO_TRAMO_S (VISTO en seco
    # con la boda 19-dic: el avance del principio cambia de momento cada 2-3 s y salían 9 «cambios» en la Horizontal 1)
    tandas = []                                      # [momento, cuadro donde empieza, segundos]
    for (it, _ini, _dur), h in pares:
        if h.get("foto_intro") or it.get("tipo") == "foto":
            continue
        m = it.get("momento") or (tandas[-1][0] if tandas else "")
        if tandas and tandas[-1][0] == m:
            tandas[-1][2] += float(h.get("dur") or 0.0)
        else:
            tandas.append([m, cuadro(h), float(h.get("dur") or 0.0)])
    trans = [(b[1], "suave") for a, b in zip(tandas, tandas[1:])
             if a[2] >= SFX_AUTO_TRAMO_S and b[2] >= SFX_AUTO_TRAMO_S]        # cambia el capítulo: un aire que pasa
    cambios = {c for c, _m in trans}
    for k, ((it, _ini, _dur), h) in enumerate(pares):
        if k in (lentos or ()) and not h.get("foto_intro") and cuadro(h) not in cambios:
            trans.append((cuadro(h), "lento"))       # entra una cámara lenta: golpe grave suave
    fiesta = None
    try:
        fd = float(info.get("cambio_musica") or info.get("fiesta_desde") or 0.0)   # (2540) donde cambia la canción
        if fd > 0 and any((e[0] or {}).get("momento") == "FIESTA" for e, _h in pares):
            fiesta = int(round(fd * fps))
    except (TypeError, ValueError):
        fiesta = None
    final = cuadro(pares[-1][1])
    efe = _carpeta(mp, _carpeta(mp, root, "06 EFECTOS"), "SFX BANCO")
    entra = entra_la_fiesta(info) if _mejora_n(3106) else None      # (27-dic, 3106) la fiesta entra en una frase de la canción: también se oye
    if fiesta is None and entra is not None:
        fiesta = int(round(float(entra) * fps))
    if _mejora_n(3100) and (_mejora_n(3106) or str(info.get("nombre") or "").upper() in SONIDO_VISTO_EN):
        # (la persona: «hay SFX que no cuadran») lo que se ve es lo que suena; de lo de antes quedan los aires de cambio de capítulo que no
        # coincidan con nada, y ningún golpe: caían en las cámaras lentas, que son los abrazos y los detalles
        try:
            import sonido_visto
            mus = _musica_de(info)
            visto = sonido_visto.poner(tl, mp, efe, fps, [(float(h.get("ini") or 0.0), float(h.get("dur") or _d or 0.0), it, float(a_ or 0.0))
                                                          for (it, a_, _d), h in pares], mus, [(a / float(fps), b / float(fps)) for a, b in voces],
                                       (fin_intro + SFX_AUTO_MARGEN_S) if fin_intro else 0.0, items, banco_sfx._volumen_musica(tl, mus), log)
            if _mejora_n(3106):                          # las frases que se escriben, el marco que se dibuja y las columnas que entran
                import textos_movimiento
                pide = [("LAPIZ", t + 0.08, e) for t, _n, a_mano, e in textos_movimiento.PUESTOS if a_mano]
                pide += sonido_visto.pedidos(info.get("_graficos"))
                sonido_visto.de_graficos(tl, mp, efe, fps, pide, mus, [(a / float(fps), b / float(fps)) for a, b in voces], banco_sfx._volumen_musica(tl, mus), log)
            if visto or _mejora_n(3106):
                abren = [(t + gs[-1],) * 2 for que, t, _n, gs in info.get("_graficos") or [] if que in ("anillo", "mosaico")]      # (ese corte ya lleva su aire)
                trans = [(c, m) for c, m in trans if m == "suave" and not any(a - 0.8 < c / float(fps) < b + 0.8 for a, b in list(sonido_visto.ULTIMO) + abren)]
                final = None
        except Exception as ex:
            log("  plantilla: sin el sonido de lo que pasa (%s)" % ex)
    cuenta = banco_sfx.disenar(tl, mp, efe, fps, float(info.get("dur") or 0.0), transiciones=trans, fiesta=fiesta,
                               final=final, evitar=evitar, log=None, fiesta_suave=not info.get("fiesta_desde") and not info.get("cambio_musica"))
    if cuenta:
        try:
            banco_sfx.ajustar(tl, fps, log=lambda *_a: None)
        except Exception:
            pass
        log("  plantilla: diseño sonoro (%s)." % ", ".join(
            "%d %s" % (v, k.replace("_", " ")) for k, v in sorted(cuenta.items())))
    return cuenta or {}


def _entrada_y_final(tl, mp, root, g, info, fps, st, final_desde, con_texto, nombre_xv, frase, tipo_evento, analisis,
                     log=print):
    """La tarjeta final del pack sobre la foto final. (2-dic, la persona: «que no exista ningún cuadro negro») ya sin
    fundido desde negro al empezar ni al negro al terminar: la primera imagen entra entera y la foto final se queda
    hasta el último cuadro."""
    hechos = []
    if final_desde is not None and con_texto and _hay_pack():
        fin_f = int(round(float(info.get("dur") or 0) * fps))
        dur_t = fin_f - final_desde - int(0.3 * fps)
        if dur_t >= int(2.0 * fps):
            p1, p2 = _textos(g, tipo_evento, nombre_xv, frase, analisis)
            if not (nombre_xv or p1):                # (24-dic) un «Otro» sin nombre: sin tarjeta
                return
            tl.AddTrack("video")
            pt = tl.GetTrackCount("video")
            tl.SetTrackName("video", pt, "TARJETA FINAL")
            png = g["png_texto"](mp, root, bool(info.get("vertical", True)))
            if png is not None and g["nuevo_texto"](tl, mp, png, pt, final_desde + int(0.2 * fps), dur_t,
                                                    "TEXTO FINAL", nombre_xv or p1 or "", p2, False, fps):
                hechos.append("tarjeta final del pack")
    if hechos:
        log("  plantilla: %s." % ", ".join(hechos))


# (21-dic, mejora 2501; la persona: «pule la plantilla de dron para que tenga intro y final») el VIDEO DRON empezaba y
# acababa solo con imagen: ahora abre con el NOMBRE del evento sobre el primer vuelo (y un golpe grave al entrar) y
# cierra con la TARJETA FINAL (nombre y fecha) sobre el último plano, que se aleja y se funde a negro con la música
FINAL_NEGRO_S = 3.0              # (mejora 2542) el último plano de una automática se funde a negro en esto
DRON_TITULO_DESDE_S = 0.6          # el nombre entra cuando ya se ve el vuelo (no en el primer cuadro)
DRON_TITULO_S = (2.4, 4.2)         # lo que dura en pantalla (mínimo para leerse, máximo)
DRON_FINAL_S = (2.6, 5.0)          # la tarjeta final
DRON_FINAL_DESDE_S = 0.4           # tras el corte al último plano
DRON_ENTRE_S = 1.5                 # aire entre el nombre y la tarjeta final en un video corto
DRON_LINEA_DESDE_S = 1.2           # (mejora 2541) su apertura propia: abre limpio y la línea entra en esto
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre")


def _fecha_larga(fecha):
    """«2026-12-19…» -> «19 de diciembre de 2026» (o "" si no se entiende)."""
    try:
        a, m, d = str(fecha or "")[:10].split("-")
        return "%d de %s de %s" % (int(d), _MESES[int(m) - 1], a)
    except (ValueError, IndexError):
        return ""


def dron_textos(g, tipo_evento, nombre_xv, frase, fecha_lugar, analisis):
    """((título, línea) de la apertura, (título, línea) de la tarjeta final) del VIDEO DRON; un par vacío no va."""
    p1, p2 = _textos(g, tipo_evento, nombre_xv, frase, analisis)
    p1 = " ".join(str(p1 or "").split())
    if not p1:
        return ("", ""), ("", "")
    fecha = " ".join(str(fecha_lugar or "").split()) or _fecha_larga(analisis.get("fecha"))
    dron_textos.con_frase = False
    if _mejora_n(2541):
        # (22-dic, la persona: «las intros del dron no me gusta que sea la misma intro de los videos horizontales»)
        # su apertura NO es el nombre (así abren los horizontales): la frase del evento con el diseño de las frases
        # o, sin frase, la FECHA con el título de fechas del pack (VISTO en el armado de verdad: la fecha con el
        # diseño de frase salía entre comillas); el nombre queda para su tarjeta final, en grande
        p2 = " ".join(str(p2 or "").split())
        dron_textos.con_frase = bool(p2)
        if p2:
            return (p2, ""), (p1, fecha)
        larga = _fecha_larga(analisis.get("fecha"))
        return (larga or fecha, fecha if larga and fecha != larga else ""), (p1, fecha)
    return (p1, p2 or fecha), (p1, fecha)


def dron_tiempos(planos_f, total_f, fps, desde_s=DRON_TITULO_DESDE_S):
    """(cuadro, largo) de la apertura y de la tarjeta final, en cuadros desde el inicio de la línea, o None la que no
    cabe. planos_f: [(inicio, largo)] de cada plano. La apertura nunca pisa la tarjeta final (DRON_ENTRE_S entre las
    dos) y la tarjeta va sobre el último plano, hasta casi el final (la imagen se funde a negro debajo)."""
    if not planos_f or total_f <= 0:
        return None, None
    a_u, l_u = planos_f[-1]
    fin = total_f - int(0.15 * fps)
    f_ini = a_u + int(DRON_FINAL_DESDE_S * fps)
    f_ini = min(f_ini, fin - int(DRON_FINAL_S[0] * fps))
    f_ini = max(f_ini, fin - int(DRON_FINAL_S[1] * fps))
    final = (f_ini, fin - f_ini) if fin - f_ini >= int(DRON_FINAL_S[0] * fps) else None
    t_ini = int(desde_s * fps)
    tope = (final[0] if final else fin) - int(DRON_ENTRE_S * fps)
    t_dur = min(int(DRON_TITULO_S[1] * fps), tope - t_ini)
    titulo = (t_ini, t_dur) if t_dur >= int(DRON_TITULO_S[0] * fps) else None
    return titulo, final


def dron_intro_y_final(tl, mp, root, g, info, fps, nombre_xv, frase, fecha_lugar, tipo_evento, analisis, log=print):
    """La apertura (TEXTO NOMBRE) y la tarjeta final (TEXTO FINAL) del VIDEO DRON en su pista TEXTOS, con el título del
    pack si está (si no, el del programa), y su golpe grave al entrar cada una (banco_sfx.disenar, pista DISEÑO
    SONORO). Devuelve lo que puso."""
    if not _mejora_n(2501):
        return []
    st = tl.GetStartFrame()
    planos = sorted((x for x in tl.GetItemListInTrack("video", PISTA_V) or [] if x.GetMediaPoolItem() is not None),
                    key=lambda x: x.GetStart())
    total_f = int(round(float(info.get("dur") or 0.0) * fps))
    propia = _mejora_n(2541)                      # su apertura propia: una línea (diseño de frase), sin golpe
    import video_dron
    llega = video_dron.entra_en(info) if propia and _mejora_n(2894) else None
    titulo, final = dron_tiempos([(x.GetStart() - st, x.GetDuration()) for x in planos], total_f, fps,
                                 llega if llega is not None else DRON_LINEA_DESDE_S if propia else DRON_TITULO_DESDE_S)
    if llega is not None and titulo:                 # (2894) se va antes del cambio de plano
        abre = next((p for p, q in zip(info.get("planos") or [], info.get("dron_tomas") or []) if q.get("tras_rampa")), None)
        if abre:
            titulo = (titulo[0], max(int(DRON_TITULO_S[0] * fps), min(titulo[1], int((abre["fin"] - 0.1) * fps) - titulo[0])))
    (a1, a2), (f1, f2) = dron_textos(g, tipo_evento, nombre_xv, frase, fecha_lugar, analisis)
    hechos, golpe_t, golpe_f = [], None, None
    con_frase = bool(propia and getattr(dron_textos, "con_frase", False))
    rol_a = ("TEXTO FRASE" if con_frase else "TEXTO FECHA") if propia else "TEXTO NOMBRE"
    rol_f = "TEXTO NOMBRE" if propia else "TEXTO FINAL"      # (2541) el nombre, grande, al final (antes: la fecha)
    if (titulo and a1) or (final and f1):
        png = g["png_texto"](mp, root, False)
        if png is not None:
            tl.AddTrack("video")
            pt = tl.GetTrackCount("video")
            tl.SetTrackName("video", pt, "TEXTOS")
            if titulo and a1 and g["nuevo_texto"](tl, mp, png, pt, titulo[0], titulo[1], rol_a, a1, a2, con_frase,
                                                  fps):
                hechos.append("«%s» al entrar%s" % (a1, " (su apertura propia, sin el nombre)" if propia else ""))
                sitio = video_dron.sitio_apertura(info) if _mejora_n(2894) else 0.0
                if sitio:
                    alto_l = float(tl.GetSetting("timelineResolutionHeight") or 1080)
                    for x_t in tl.GetItemListInTrack("video", pt) or []:
                        if x_t.GetStart() - st == titulo[0]:
                            x_t.SetProperty("Tilt", round(sitio * alto_l, 1))
                            hechos.append("en el cielo, sin tapar el lugar" if sitio > 0 else "debajo, sin tapar el lugar")
                golpe_t = None if propia else titulo[0]
            if final and f1 and g["nuevo_texto"](tl, mp, png, pt, final[0], final[1], rol_f, f1, f2, False, fps):
                hechos.append("tarjeta final con «%s»" % f1 if propia else "tarjeta final")
                if _mejora_n(2893):                    # (24-dic) por encima de los novios, no sobre sus caras
                    sube, chica = video_dron.subir_titulo(info)
                    if sube > 0.0:
                        alto_l = float(tl.GetSetting("timelineResolutionHeight") or 1080)
                        for x_t in tl.GetItemListInTrack("video", pt) or []:
                            if x_t.GetStart() - st == final[0]:
                                if chica < 1.0:
                                    x_t.SetProperty("ZoomX", chica)
                                    x_t.SetProperty("ZoomY", chica)
                                x_t.SetProperty("Tilt", round(sube * alto_l, 1))
                                hechos.append("el nombre, por encima de los novios")
                golpe_f = planos[-1].GetStart() - st if planos else final[0]
    if golpe_t is not None or golpe_f is not None or llega is not None:
        try:
            import banco_sfx
            if banco_sfx.hay():
                efe = _carpeta(mp, _carpeta(mp, root, "06 EFECTOS"), "SFX BANCO")
                aire = [(int(round(llega * fps)), "suave")] if llega is not None else ()    # (2894) el frenazo, con su aire
                c = banco_sfx.disenar(tl, mp, efe, fps, float(info.get("dur") or 0.0), aire, titulo=golpe_t, final=golpe_f,
                                      log=None)
                if c:
                    banco_sfx.ajustar(tl, fps, log=lambda *_a: None)
                    hechos.append("%d golpe%s" % (sum(c.values()), "" if sum(c.values()) == 1 else "s"))
        except Exception as ex:
            log("  video de dron: sin golpes en el título (%s)" % ex)
    if hechos:
        log("  video de dron: %s." % ", ".join(hechos))
    return hechos


def _bonito(plan, v, t, dur):
    """(21-dic, mejora 2395; la persona: «mejora los finales de las plantillas») Lo bonito del tramo para CERRAR, como
    en los videos del programa (mejora 2384, Planificador.bonito: beso, primer baile, vals y bengalas arriba; un
    discurso, abajo): multiplica el puntaje del último plano de las plantillas. 1.0 con la mejora apagada."""
    if not _mejora_n(2395):
        return 1.0
    try:
        return float(plan.bonito(v, t, dur))
    except Exception:
        return 1.0


FINAL_BONITO_GANA = 1.15        # el tramo nuevo le tiene que ganar por esto al que ya cerraba
FINAL_BONITO_APARTE_S = 1.0     # y quedar así de lejos de lo ya usado de su toma
FINAL_BONITO_PRUEBA = 12        # cuántos candidatos se prueban contra el tope de usos por toma


FINAL_CARA = (0.35, 1.0)        # (mejora 2771) = build_trailers.HEROE_CARA: lo que pesa en el cierre que se vea SU cara
FINAL_CARA_PRUEBAS = 12         # en cuántos cierres se la busca, de los mejores
FINAL_JUEZ_CADA_S = 1.0        # (mejora 2553) = juez_plan.FINAL_CADA_S: el último plano se mira cada segundo
FINAL_FEO = 0.3                # …y si el juez le ve algo malo vale esto de lo suyo (build_trailers.HEROE_SUCIO)


def _los_que_la_ensenan(plan, ojo, candidatos, dur, it, ini, actual):
    """(23-dic, mejora 2771; VISTO en las plantillas del XV 19-dic: el cierre con ella de espaldas o la cara de quien la
    abraza) Los candidatos a cerrar [(puntaje, orden, toma, desde)] con el puntaje multiplicado por cuánto se ve SU
    cara, reconocida cuadro a cuadro (juez_plan.OjoLento.su_cara), y solo los que así le ganan al que ya cerraba
    (it, ini). Si en ninguno se la reconoce, los de siempre."""
    items, tipo = getattr(el_juez_repasa, "evento", (getattr(plan, "items", None) or (), "xv"))
    de_antes = [c for c in candidatos if c[0] > actual * FINAL_BONITO_GANA]
    van, por = [], {}
    for c in sorted(candidatos, key=lambda c: (-c[0], c[1])):
        ya = por.setdefault(c[2]["ruta"], [])
        if len(van) >= FINAL_CARA_PRUEBAS:
            break
        if len(ya) < 4 and all(abs(c[3] - y) >= max(1.0, 0.7 * dur) for y in ya):
            ya.append(c[3])
            van.append(c)
    trozos = [(c[2], c[3], dur) for c in van] + ([(it, float(ini or 0.0), dur)] if it.get("tipo") != "foto" else [])
    ven = ojo.su_cara(trozos, items or getattr(plan, "items", None) or (), tipo)
    if not any(ven[:len(van)]):
        return de_antes

    def con(sc, x):
        return sc * (FINAL_CARA[0] + FINAL_CARA[1] * (x or 0.0))
    suyo = con(actual, ven[len(van)] if len(ven) > len(van) else None) * FINAL_BONITO_GANA
    medidos = {c[1] for c in van}
    out = [(con(c[0], x), c[1], c[2], c[3]) for c, x in zip(van, ven)]
    out += [(con(c[0], None), c[1], c[2], c[3]) for c in de_antes if c[1] not in medidos]
    return [c for c in out if c[0] > suyo]


def _final_bonito(plan, elegidas, huecos):
    """(21-dic, mejora 2395; la persona: «mejora los finales de las plantillas»; VISTO en seco con la boda 19-dic: las
    Horizontal 1 y 2 cerraban con el pastel —lo último que pasó: los planos van en el orden del día— habiendo primer
    baile) El último plano de una AUTOMÁTICA (hueco «final_fiesta», el que se funde a negro) es, como en los videos del
    programa, el tramo más bonito de la FIESTA: emoción medida + la festejada, por lo bonito que vio la IA (_bonito:
    beso, primer baile, vals, bengalas…), con gente, sin dron y sin repetir lo que ya salió de esa toma. Solo cambia si
    le gana por FINAL_BONITO_GANA al que estaba. Devuelve la toma nueva o None."""
    if not _mejora_n(2395) or plan is None or not elegidas or len(huecos) < len(elegidas):
        return None
    i = len(elegidas) - 1
    if not huecos[i].get("final_fiesta"):
        return None
    it, ini, dur = elegidas[i]
    usados = {}
    for j, e in enumerate(elegidas):
        if j != i and e[0].get("ruta"):
            usados.setdefault(e[0]["ruta"], []).append((float(e[1] or 0.0), float(e[1] or 0.0) + float(e[2] or 0.0)))

    def puntos(v, t):
        return (_emocion_tramo(plan, v, t, dur) + (1.0 if v.get("prota") else 0.0)) * _bonito(plan, v, t, dur)
    actual = puntos(it, ini) if it.get("tipo") != "foto" else 0.0
    # (22-dic, mejora 2553) el juez de cuadros mira el último plano, que nadie miraba (el_juez_repasa se lo salta)
    ojo = plan.ojo() if hasattr(plan, "ojo") else None

    def feo(v, t):
        if ojo is None or v.get("tipo") == "foto":
            return False
        ojo.mirar([(v, float(t or 0.0), float(dur))], FINAL_JUEZ_CADA_S)
        return plan.sucio_en(v, float(t or 0.0), float(dur), FINAL_JUEZ_CADA_S)
    # (mejora 2585; VISTO en AUTOMATICO 2 del XV 19-dic: cerraba con 6 s que ya habían salido un plano antes)
    repite = _mejora_n(2585) and any(min(float(ini or 0.0) + dur, ub) - max(float(ini or 0.0), ua) > 0.5 * dur
                                     for ua, ub in usados.get(it.get("ruta"), []))
    actual_feo = feo(it, ini) or repite
    if actual_feo:
        actual *= FINAL_FEO
    con_cara = ojo is not None and _mejora_n(2771)
    piso = actual * FINAL_BONITO_GANA * (FINAL_CARA[0] / sum(FINAL_CARA) if con_cara else 1.0)
    candidatos = []
    for v in getattr(plan, "vids", None) or []:
        if v.get("tipo") == "dron" or v.get("ladeada") or not v.get("ruta"):
            continue
        if not (v.get("momento") == "FIESTA" or any(mm == "FIESTA" for _a, _b, mm in v.get("tramos") or [])):
            continue
        try:
            buenos = plan.utiles(v, ["FIESTA"])
        except Exception:
            continue
        for a_u, b_u in buenos:
            t = a_u
            while t + dur <= b_u:
                if all(t + dur + FINAL_BONITO_APARTE_S <= ua or t >= ub + FINAL_BONITO_APARTE_S
                       for ua, ub in usados.get(v["ruta"], [])):
                    gente = _gente(v, t, dur)
                    if gente is None or gente >= EMOCION_GENTE:
                        sc = puntos(v, t)
                        if sc > piso:
                            candidatos.append((sc, len(candidatos), v, t))
                t += EMOCION_PASO_S
    if con_cara and candidatos:
        candidatos = _los_que_la_ensenan(plan, ojo, candidatos, dur, it, ini, actual)
    # el mejor que no deje ninguna toma en más sitios de los que ya había (usos_reales: A-apoyo-A cuenta uno)
    fotos_h = getattr(elegir_tomas, "fotos", None) or ()

    def tope_usos():
        try:
            reales = usos_reales(elegidas, fotos_h)
            return max(reales.values()) if reales else 0
        except Exception:
            return 0
    antes = (it, ini, dur)
    limite = max(USOS_TOMA, tope_usos())
    # (23-dic, mejora 2646; VISTO en la Horizontal 2 del XV 19-dic: cerraba con la festejada de espaldas, que el juez ya
    # daba por mala: los 12 que se probaban eran el mismo trozo corrido medio segundo, o una toma que ya no cabe) lo que
    # se rechaza no se vuelve a probar: ni esa toma si ya sale demasiado, ni lo que pisa la mitad del trozo feo
    variado, pruebas, llenas, feos = _mejora_n(2646), 0, set(), {}
    for _sc, _k, v, t in sorted(candidatos, key=lambda c: (-c[0], c[1])):
        r_v = v.get("ruta")
        if variado and (r_v in llenas or any(abs(t - x) < dur / 2.0 for x in feos.get(r_v, ()))):
            continue
        if pruebas >= FINAL_BONITO_PRUEBA:
            break
        pruebas += 1
        if v is it and abs(t - float(ini or 0.0)) < 0.5 and not actual_feo:
            return None                              # el de ahora ya es el mejor que cabe
        if feo(v, t):
            feos.setdefault(r_v, []).append(t)
            continue
        elegidas[i] = (v, t, dur)
        if tope_usos() <= limite:
            return v
        elegidas[i] = antes
        llenas.add(r_v)
    return None


def _cierre_con_ella(plan, elegidas, huecos, momento_de, fijos=()):
    """El último plano antes de la foto final: la festejada (prota), lo más emotivo de su momento (_emocion_tramo),
    con gente y sin repetir lo ya usado de esa toma. True si lo cambió."""
    if plan is None or not elegidas:
        return False
    i = len(elegidas) - 1
    it, ini, dur = elegidas[i]
    if i in fijos or it.get("tipo") in ("foto", "dron") or i >= len(huecos) or _hueco_detalle(huecos[i]):
        return False
    m = momento_de[i] if i < len(momento_de) else None
    usados = {}
    for j, e in enumerate(elegidas):
        if j != i and e[0].get("ruta"):
            usados.setdefault(e[0]["ruta"], []).append(float(e[1] or 0.0))
    actual = (_emocion_tramo(plan, it, ini, dur) + (1.0 if it.get("prota") else 0.0)) * _bonito(plan, it, ini, dur)
    try:                                          # una toma de otro momento del día no cierra (VISTO: la ceremonia
        if m and plan.momento_en(it, ini + dur / 2.0) != m:            # al final de la fiesta): cualquiera
            actual = 0.0                                                # de ella en su momento gana
    except Exception:
        pass
    mejor = None
    # (14-dic) primero una toma de ella que aún no sale EMOCION_USOS veces (VISTO: el cierre llevaba la 048 a 4 sitios)
    for tope in (EMOCION_USOS, float("inf")):
        if mejor is None:
            mejor = _cierre_mejor(plan, dur, m, usados, actual, tope)
    if mejor is None:
        return False
    elegidas[i] = (mejor[1], mejor[2], dur)
    return True


def _cierre_mejor(plan, dur, m, usados, actual, tope):
    """El tramo de la festejada más emotivo que el actual, entre las tomas que salen menos de tope veces."""
    mejor = None
    for v in getattr(plan, "vids", None) or []:
        if not v.get("prota") or v.get("tipo") == "dron" or v.get("ladeada") or not v.get("ruta"):
            continue
        if len(usados.get(v["ruta"], [])) >= tope:
            continue
        if m and not (v.get("momento") == m or any(mm == m for _a, _b, mm in v.get("tramos") or [])):
            continue
        try:
            buenos = plan.utiles(v, [m] if m else None)
        except Exception:
            continue
        for a_u, b_u in buenos:
            t = a_u
            while t + dur <= b_u:
                if all(abs(t - u) >= OTRA_PARTE_S for u in usados.get(v["ruta"], [])):
                    gente = _gente(v, t, dur)
                    if gente is None or gente >= EMOCION_GENTE:
                        sc = (_emocion_tramo(plan, v, t, dur) + 1.0) * _bonito(plan, v, t, dur)
                        if sc > actual and (mejor is None or sc > mejor[0]):
                            mejor = (sc, v, t)
                t += EMOCION_PASO_S
    return mejor


# (2-dic, la persona: «coloca abajo poner captions, ya que algunas plantillas no tienen y quisiera poner»; eligió
# «frases con estilo») Plantilla SIN captions propios + interruptor «Poner captions» (estado «captions_plantillas»):
# los captions del programa, como en la Horizontal 1: el capítulo de cada momento y frases que nombran lo que se ve
# (build_trailers.frase_para: «Mi primer vals» solo sobre el vals), con el título del pack si está (nuevo_texto), en
# 16:9 o 9:16 (png_texto), nunca encima de otro texto (nombre, tarjeta final) y a la medida de un reel corto.
CAPTIONS_PROPIOS_MARGEN_S = 1.5         # s libres al inicio y antes del final
TEXTOS_MOV_EN = ("TRAILER PLANTILLA 5",)       # (26-dic, mejora 3101) dónde van los textos en movimiento (textos_movimiento) con la 3102 apagada: la Horizontal 2
# (8-dic, VISTO en AUTOMATICO 1-3 de la boda con «Poner captions»: los títulos del pack son de 16:9 y en 9:16 «mWedding 2
# Title 07» —la frase en mayúsculas— se salía por los dos lados y «mWedding Title 13» empezaba en el centro y se cortaba a
# la derecha; «mWedding 2 Description 01» —la frase chica entre comillas, centrada— sí cabe) en vertical solo estos; el
# capítulo, sin ninguno que quepa, va con el diseño propio
TITULOS_PACK_VERTICAL = {"mWedding 2 Description 01"}
# (8-dic, VISTO en el mismo render: «El amor es paciente, el amor es bondadoso» —41 letras— se cortaba por los dos lados
# todo el rato; «Cada detalle, pensado para hoy» —30— llena el 84 % del ancho) en 9:16, frases de hasta tantas letras
FRASE_VERTICAL_MAX = 30


# (8-dic noche, VISTO en AUTOMATICO 1 de la boda del 27-nov con «Poner captions»: «Dos almas, un mismo camino» en letra
# blanca fina sobre el mantel blanco y «Cada detalle, pensado para hoy» sobre el maletín de maquillaje no se leían; el
# título del pack no trae sombra, el diseño propio sí) detrás de la frase del pack, en 9:16, una franja oscura suave a
# la altura de la letra (87,5 % del alto, medido en el render), que entra y sale con ella. TRAILER_SOMBRA_CAPTIONS=0
SOMBRA_CAPTION_Y = 0.875         # centro de la letra de «mWedding 2 Description 01» en 9:16 (de arriba abajo)
SOMBRA_CAPTION_ALTO = 0.055      # desviación de la franja, en partes del alto
SOMBRA_CAPTION_FUERZA = 0.70     # lo más oscuro (0-1), en el centro (0,58: VISTO 21:03, sobre el mantel blanco aún flojo)
SOMBRA_CAPTION_FUNDIDO_S = 0.6
# la letra del pack es chica en 9:16 (≈ 2 % del alto): el clip del texto se agranda y se sube lo justo para que la
# frase quede a la misma altura (sobre la franja). TRAILER_FRASE_ESCALA=1 lo deja como venía
FRASE_VERTICAL_ESCALA = float(os.environ.get("TRAILER_FRASE_ESCALA", "1.18") or 1.18)


# (8-dic noche, VISTO en el render de AUTOMATICO 1: «Cada detalle, pensado para hoy» —32 letras con sus comillas—
# agrandada 1,18 tocaba los dos bordes del cuadro; «Hoy y para siempre» —20— ocupaba el 61 %) MEDIDO en esos y en «Dos almas, un mismo camino» (90 %): cada
# letra ocupa hasta el 2,7 % del ancho por cada 1,0 de tamaño. La frase se agranda hasta ocupar como mucho el 86 % del ancho.
FRASE_ANCHO_LETRA = 0.0272
FRASE_ANCHO_MAX = 0.86
FRASE_ESCALA_MIN = 0.88


def _escala_frase(texto):
    """El tamaño de un caption vertical: FRASE_VERTICAL_ESCALA, menos si la frase es larga y se saldría del cuadro."""
    n = len(str(texto or "").strip(" \"“”«»'")) + 2
    return max(FRASE_ESCALA_MIN, min(FRASE_VERTICAL_ESCALA, FRASE_ANCHO_MAX / (FRASE_ANCHO_LETRA * n)))


def _agrandar_frase(tl, pt, ini, alto, log, texto=""):
    """El texto recién puesto en la pista pt (empieza en ini): más grande, a la misma altura. True si quedó."""
    z = _escala_frase(texto) if texto else FRASE_VERTICAL_ESCALA
    if abs(z - 1.0) < 0.01:
        return False
    st = tl.GetStartFrame()
    it = next((x for x in tl.GetItemListInTrack("video", pt) or [] if x.GetStart() == st + ini), None)
    if it is None:
        return False
    sube = (SOMBRA_CAPTION_Y - 0.5) * (z - 1.0) * alto        # lo que el agrandado la bajó, en píxeles
    ok = bool(it.SetProperty("ZoomX", z)) and bool(it.SetProperty("ZoomY", z))
    return bool(it.SetProperty("Tilt", sube)) and ok


def _sombra_caption_png(ancho, alto):
    """El PNG de la franja oscura (se hace una vez por tamaño, en DATOS/textos/captions). Ruta o None."""
    d = os.path.join(rutas.DATOS, "textos", "captions")
    ruta = os.path.join(d, "SOMBRA_FRASE_%dx%d_v3.png" % (ancho, alto))
    if os.path.isfile(ruta):
        return ruta
    try:
        import numpy as np
        from PIL import Image
        os.makedirs(d, exist_ok=True)
        y = (np.arange(alto, dtype=np.float32) / alto - SOMBRA_CAPTION_Y) / SOMBRA_CAPTION_ALTO
        x = (np.arange(ancho, dtype=np.float32) / ancho - 0.5) / 0.5
        a = np.exp(-0.5 * y ** 2)[:, None] * (1.0 - 0.30 * x ** 4)[None, :]
        im = np.zeros((alto, ancho, 4), dtype=np.uint8)
        im[..., 3] = np.clip(a * SOMBRA_CAPTION_FUERZA * 255.0, 0, 255).astype(np.uint8)
        Image.fromarray(im, "RGBA").save(ruta)
        return ruta
    except Exception:
        return None


def _poner_sombra_caption(tl, mp, clip, ps, ini, dur, fps, g):
    """La franja en su pista, lo que dura la frase, con fundido. True si quedó."""
    st = tl.GetStartFrame()
    r = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": dur - 1, "trackIndex": ps,
                              "recordFrame": st + ini, "mediaType": 1}])
    it = r[0] if r else None
    if it is None:
        return False
    try:
        if it.GetDuration() != dur:
            it.SetRightOffset(g["_der"](it) + it.GetDuration() - dur)
        it.SetName("SOMBRA FRASE")
        k = int(SOMBRA_CAPTION_FUNDIDO_S * fps)
        it.SetFades({"FadeIn": k, "FadeOut": k})
    except Exception:
        pass
    return True


def _frase_mejor(g, lista, usadas, vistas):
    """(8-dic, la persona viendo AUTOMATICO 1-3: «pule más con captions»; VISTO en seco: las tres con las mismas tres
    frases y la general «Que la fiesta nunca termine» sobre el primer baile) La frase que NOMBRA lo que se ve («Bailar
    contigo toda la vida» sobre el baile) antes que una general, y una que no salió en otra plantilla de este armado
    antes que una repetida; frase_para sigue decidiendo si encaja. None si ninguna."""
    otras = _VARIEDAD.setdefault("frases", set())

    def pide(f):
        p = set()
        for patron, claves in g["FRASE_MOMENTO"]:
            if re.search(patron, g["_sin_tildes"](f)):
                p |= claves
        return p

    concretas = [f for f in lista if pide(f) & vistas]
    for cand, usa in ((concretas, usadas | otras), (lista, usadas | otras), (concretas, usadas), (lista, usadas)):
        if cand:
            texto = g["frase_para"](cand, usa, vistas)
            if texto is not None:
                return texto
    return None


def captions_propios(tl, mp, root, g, info, fps, con_toma, tipo_evento, log=print, ya_ocupado=(), tomas=()):
    """Pone los captions del programa en una plantilla que no los trae. Devuelve cuántos quedaron. ya_ocupado:
    tramos (cuadros desde el inicio) que ya llevan texto dibujado (el caption de la intro de composición)."""
    perfil = g["cargar_perfil"](tipo_evento) or {}
    caps, frases = perfil.get("capitulos") or {}, perfil.get("frases") or {}
    if not g.get("CAPITULOS_EN_VIDEO", False):      # (8-dic, la persona: «no quiero capítulos, solo palabras bonitas»)
        caps = {}
    if not (caps or frases) or not con_toma:
        return 0
    st = tl.GetStartFrame()
    total = float(info.get("dur") or 0) or max(
        (x.GetEnd() - st) / float(fps) for x in tl.GetItemListInTrack("video", 1) or [] if x is not None)
    largo = total >= g["LARGO_DESDE_SEG"]
    corto = total < 60
    # un reel de 15-30 s: frases más cortas y menos aire entre ellas (las de 1 min: 7,5 s y 12 s)
    dur_frase = g["TEXTOS_LARGOS"]["frase"] if largo else (min(g["DUR_FRASE"], max(3.5, total * 0.22)) if corto
                                                          else g["DUR_FRASE"])
    dur_cap = g["TEXTOS_LARGOS"]["capitulo"] if largo else min(g["DUR_CAPITULO"], dur_frase)
    sep = int((g["TEXTOS_LARGOS"]["separacion"] if largo else (max(3.0, total * 0.12) if corto
                                                                 else g["SEPARACION_TEXTOS"])) * fps)
    # lo que ya tiene texto (nombre, tarjeta final, títulos del pack): las pistas que no son de tomas
    ocupado = [(int(a_o), int(b_o)) for a_o, b_o in ya_ocupado]
    for t in range(2, tl.GetTrackCount("video") + 1):
        nombre_p = (tl.GetTrackName("video", t) or "").strip().upper()
        for x in tl.GetItemListInTrack("video", t) or []:
            if x.GetMediaPoolItem() is None or nombre_p.startswith(("TEXTO", "CAPTION")) or \
                    (x.GetName() or "").upper().startswith("TEXTO"):
                ocupado.append((x.GetStart() - st, x.GetEnd() - st))
    # las tomas en orden y sus momentos (MAQUILLAJE, IGLESIA, FIESTA...)
    piezas = []
    for x, it, a0, d0 in con_toma:
        try:
            piezas.append((x.GetStart() - st, x.GetEnd() - st, it, a0, d0))
        except Exception:
            continue
    piezas.sort(key=lambda p: p[0])
    zonas = []
    for p in piezas:
        mom = str((p[2] or {}).get("momento") or "").upper()
        if zonas and zonas[-1][0] == mom:
            zonas[-1][2] = max(zonas[-1][2], p[1])
            zonas[-1][3].append(p)
        else:
            zonas.append([mom, p[0], p[1], [p]])
    fin = int((total - CAPTIONS_PROPIOS_MARGEN_S) * fps)
    ini_min = int(CAPTIONS_PROPIOS_MARGEN_S * fps)

    def libre(a, b):
        return ini_min <= a and b <= fin and all(b + sep <= x0 or a >= x1 + sep for x0, x1 in ocupado)

    def vistas_en(a, b, lista):
        v = set()
        for x0, x1, it, a0, d0 in lista:
            if x0 < b and x1 > a:
                v |= g["claves_pieza"]({"item": it, "tipo": it.get("tipo"), "ini": a0, "dur_f": d0 * fps}, fps)
        return v

    cortes = sorted({p[0] for p in piezas})

    def al_corte(f):
        cerca = [c for c in cortes if abs(c - f) <= 1.5 * fps]
        return (min(cerca, key=lambda c: abs(c - f)) if cerca else int(f)) + int(g["TRAS_CORTE_S"] * fps)

    # (8-dic noche) la franja oscura va en SU pista, debajo de TEXTOS: solo en 9:16 y con el pack (su letra no trae
    # sombra; el diseño propio ya lleva halo)
    ps, sombra = None, None
    try:
        con_pack = bool(info.get("vertical", True)) and g["_packs"]() is not None
    except Exception:
        con_pack = False
    if con_pack and os.environ.get("TRAILER_SOMBRA_CAPTIONS", "1") != "0":
        tl.AddTrack("video")
        ps = tl.GetTrackCount("video")
        tl.SetTrackName("video", ps, "SOMBRA TEXTOS")
    tl.AddTrack("video")
    pt = tl.GetTrackCount("video")
    tl.SetTrackName("video", pt, "TEXTOS")
    png = g["png_texto"](mp, root, bool(info.get("vertical", True)))
    if png is None:
        return 0
    if ps is not None:
        try:
            a_s, h_s = (1080, 1920) if bool(info.get("vertical", True)) else (1920, 1080)
            ruta_s = _sombra_caption_png(a_s, h_s)
            sombra = g["buscar_clip"](root, os.path.splitext(os.path.basename(ruta_s))[0]) if ruta_s else None
            if sombra is None and ruta_s:
                r_s = mp.ImportMedia([ruta_s])           # queda en 06 EFECTOS\GRAFICOS (png_texto la dejó abierta)
                sombra = r_s[0] if r_s else None
        except Exception as ex:
            log("  plantilla: sin la franja oscura detrás de las frases (%s)" % ex)
    cada = next(s for hasta, s in g["CADA_FRASE"] if total <= hasta)
    nuevo = g["nuevo_texto"]
    try:
        pk = g["_packs"]() if bool(info.get("vertical", True)) else None
    except Exception:
        pk = None
    if pk is not None and isinstance(getattr(pk, "TITULOS", None), dict):
        def nuevo(*a, _poner=g["nuevo_texto"]):
            """En 9:16, solo los títulos del pack que caben (TITULOS_PACK_VERTICAL); los demás roles, como siempre."""
            antes_t = {r: pk.TITULOS.get(r) for r in ("frase", "capitulo")}
            for r, lista_t in antes_t.items():
                pk.TITULOS[r] = [t for t in (lista_t or []) if t in TITULOS_PACK_VERTICAL]
            try:
                return _poner(*a)
            finally:
                pk.TITULOS.update(antes_t)
    if _mejora_n(3101) and (_mejora_n(3102) or str(info.get("nombre") or "").upper() in TEXTOS_MOV_EN and not bool(info.get("vertical", True))) \
            and os.environ.get("TRAILER_EDITOR", "").strip().lower() != "propio":
        try:                                       # (26-dic) escritos a mano, o la palabra grande detrás de la gente
            import textos_movimiento
            nuevo = textos_movimiento.con(nuevo, root, lambda mp_, r_: _carpeta(mp_, _carpeta(mp_, r_, "06 EFECTOS"), "TEXTOS EN MOVIMIENTO"), con_toma, float(fps), log,
                                            vertical=bool(info.get("vertical", True)), total=total,
                                            vale=lambda a_, b_: ini_min <= a_ and b_ <= fin and all(b_ <= x0 or a_ >= x1 for x0, x1 in ocupado))
            sombra = None                          # (traen la suya)
        except Exception as ex:
            log("  plantilla: los textos, como siempre (%s)" % ex)
    # (23-dic, mejora 2790; VISTO en la Horizontal 2 de la boda 14-nov: «QUE LA FIESTA NUNCA TERMINE» sobre la bendición en
    # la casa y «Bailar contigo toda la vida» que seguía sobre una camioneta) la frase, por lo que se ve mientras está
    et, planos_t, d_todo = None, [], int(dur_frase * fps)
    if _mejora_n(2790):
        try:
            import escena_texto as et
            et.poner_tomas(tomas or [p[2] for p in piezas])
            planos_t = [(x0, x1, {"item": it, "ini": a0, "vel": d0 * fps / float(max(1, x1 - x0))}, False)
                        for x0, x1, it, a0, d0 in piezas]
        except Exception as ex:
            et = None
            log("  plantilla: las frases no miran lo que hay debajo (%s)" % ex)
    largos = sorted({d_todo, int(0.75 * d_todo), int(et.FRASE_MIN_S * fps)}, reverse=True) if et and not corto else [d_todo]
    largos = [x for x in largos if x <= d_todo]
    n, usadas, n_som = 0, set(), 0
    caps_seguidos = True     # (8-dic, VISTO en seco en AUTOMATICO 3: un «Capítulo III» solo, sin I ni II) los capítulos
    #                          van en orden: si el de un momento no cupo, los que siguen tampoco
    for mom, z0, z1, lista_p in zonas:
        d_c = int(dur_cap * fps)
        a = al_corte(z0)
        # el capítulo, solo desde 1 min y si el momento da para él (en un reel, «Capítulo II» sobra: frases)
        if mom in caps:
            puesto = False
            if caps_seguidos and z1 - z0 >= d_c + 2 * fps and total >= 55 and libre(a, a + d_c):
                p1, p2 = (caps[mom] + [""])[:2]
                if nuevo(tl, mp, png, pt, a, d_c, "TEXTO CAPITULO " + mom, p1, p2, False, fps):
                    ocupado.append((a, a + d_c))
                    n += 1
                    puesto = True
            caps_seguidos = caps_seguidos and puesto
        lista = frases.get(mom) or [f for v in frases.values() for f in v]
        if bool(info.get("vertical", True)):          # (8-dic) las largas no caben en 9:16
            lista = [f for f in lista if len(f) <= FRASE_VERTICAL_MAX]
        d_f = int(dur_frase * fps)
        cuantas = max(1, min(len(lista), int((z1 - z0) / float(max(cada, dur_frase * 2) * fps) + 0.5)))
        for j in range(cuantas):
            centro = z0 + (j + 0.5) * (z1 - z0) / float(cuantas)
            desvios = sorted(range(-int((z1 - z0) / 2), int((z1 - z0) / 2) + 1, max(1, int(fps // 2))), key=abs)
            try:                                     # (8-dic) antes, sobre el plano que más emociona de su trozo
                import pulido_ia
                desvios = pulido_ia.donde_la_frase(desvios, centro, lista_p, (z1 - z0) / (2.0 * cuantas))
            except Exception:
                pass
            for d_f, desv in [(d_, x_) for d_ in largos for x_ in desvios]:
                a = al_corte(centro + desv - d_f / 2)
                if a < z0 or a + d_f > z1 + d_f // 2 or not libre(a, a + d_f):   # puede salir un poco del momento
                    continue
                if et:                                   # (2790)
                    v_f = vistas_en(a, a + d_f, lista_p)
                    texto = et.frase(et.debajo(planos_t, a, a + d_f, fps), lista, usadas, tipo_evento,
                                     lambda f_: g["frase_para"]([f_], (), v_f) is not None,
                                     _VARIEDAD.setdefault("frases", set()),
                                     FRASE_VERTICAL_MAX if bool(info.get("vertical", True)) else None)
                else:
                    texto = _frase_mejor(g, lista, usadas, vistas_en(a, a + d_f, lista_p))
                if texto is None:
                    continue
                if nuevo(tl, mp, png, pt, a, d_f, "TEXTO FRASE %s %d" % (mom or "X", j + 1), texto, "",
                                    True, fps):
                    if sombra is not None:
                        try:
                            n_som += 1 if _poner_sombra_caption(tl, mp, sombra, ps, a, d_f, fps, g) else 0
                            _agrandar_frase(tl, pt, a, h_s, log, texto)
                        except Exception:
                            pass
                    ocupado.append((a, a + d_f))
                    usadas.add(texto)
                    _VARIEDAD.setdefault("frases", set()).add(texto)
                    n += 1
                break
    gracias = perfil.get("gracias")
    if gracias and total >= 180:
        d_g = int((g["TEXTOS_LARGOS"]["gracias"] if largo else g["DUR_GRACIAS"]) * fps)
        finales = [o[0] for o in ocupado if o[0] > fin - 20 * fps]
        a = min(finales + [fin]) - sep - d_g
        if libre(a, a + d_g) and nuevo(tl, mp, png, pt, a, d_g, "TEXTO GRACIAS", gracias, "", False, fps):
            n += 1
    if not n:
        try:
            tl.DeleteTrack("video", pt)
        except Exception:
            pass
    if ps is not None and not n_som:
        try:
            tl.DeleteTrack("video", ps)
        except Exception:
            pass
    log("  plantilla: %d captions del programa (la plantilla no trae los suyos)%s." % (
        n, "; %d con su franja oscura detrás para que se lean" % n_som if n_som else ""))
    return n


INTRO_V_FOTOS = 8                # (mejora 2365) las fotos de la intro de una vertical, una por golpe
INTRO_V_S = (2.4, 7.5)           # lo que puede durar esa intro (18-dic: AUTOMATICO 2 no tenía corte entre 3 y 6 s)
INTRO_V_FOTO_MIN = 0.38          # lo menos que dura cada foto de esa intro


def _intro_en_vertical(info, log=print):
    """(18-dic, mejora 2365; la persona: «en las verticales puedes poner la opción de crear intros con fotos, así como
    las horizontales en forma vertical») Una vertical AUTOMÁTICA empieza con 8 fotos del evento al golpe de su canción
    (los planos de los primeros INTRO_V_S segundos se rehacen como huecos «foto_intro», hasta un corte que ya tenía) y
    encima, la intro de composición en 9:16 (_intro_composicion). Cambia info (una vez). True si la lleva."""
    if not _mejora_n(2365):
        return False
    planos = list(info.get("planos") or [])
    if planos and planos[0].get("foto_intro") and info.get("intro_v"):
        return True                                  # (ya la lleva)
    if not planos or any(p.get("foto_intro") for p in planos):
        return False
    golpes = [float(x) for x in (info.get("ritmo") or {}).get("golpes") or [] if float(x) > 0.25]
    paso = (golpes[-1] - golpes[0]) / max(1, len(golpes) - 1) if len(golpes) > 1 else 0.5
    quiero = golpes[INTRO_V_FOTOS] if len(golpes) > INTRO_V_FOTOS else INTRO_V_FOTOS * paso
    cortes = [float(p["fin"]) for p in planos[:-1] if INTRO_V_S[0] <= float(p["fin"]) <= INTRO_V_S[1]
              and float(p["fin"]) / INTRO_V_FOTOS >= INTRO_V_FOTO_MIN]
    if not cortes:
        return False
    fin = min(cortes, key=lambda c: abs(c - quiero))
    dentro = [g for g in golpes if 0.3 < g < fin - 0.3]
    if len(dentro) >= INTRO_V_FOTOS - 1:            # 7 bordes en golpes repartidos parejo
        bordes = [dentro[int(round(k * (len(dentro) - 1) / float(INTRO_V_FOTOS - 2)))] for k in range(INTRO_V_FOTOS - 1)]
    else:
        bordes = [fin * k / float(INTRO_V_FOTOS) for k in range(1, INTRO_V_FOTOS)]
    bordes = [0.0] + sorted(set(round(b, 3) for b in bordes)) + [round(fin, 3)]
    if len(bordes) != INTRO_V_FOTOS + 1 or min(b - a for a, b in zip(bordes, bordes[1:])) < 0.25:
        bordes = [round(fin * k / float(INTRO_V_FOTOS), 3) for k in range(INTRO_V_FOTOS + 1)]
    resto = [p for p in planos if float(p["ini"]) >= fin - 1e-3]
    intro = [{"ini": a, "fin": b, "dur": round(b - a, 3), "entra": "corte", "foto_intro": True}
             for a, b in zip(bordes, bordes[1:])]
    info["planos"] = intro + resto
    info["intro_v"] = True
    log("Plantilla «%s»: empieza con %d fotos del evento al golpe (%.1f s) y su intro en vertical (mejora 2365)." % (
        info.get("nombre") or "", INTRO_V_FOTOS, fin))
    return True


INTRO_CORTA_MIN_S = 1.2          # (mejora 2366) lo menos que dura un plano de video nuevo tras la intro corta


def _fase(nombre, texto, log=print):
    """(27-dic, mejora 3170; MEDIDO armando las siete plantillas: de 40 a 85 s quitándole el temblor a cada una y hasta 80 con sus textos, y la página no decía
    nada) lo que empieza con ESTA plantilla, a la página en ese segundo: el mismo aviso de los videos del programa (build_trailers.fase). "" = ya acabó."""
    if os.environ.get("TRAILER_PAGINA") == "1" and _mejora_n(2826) and _mejora_n(3170):
        log("  @fase %s | %s" % (rutas.nombre_video(nombre), texto))


def _mejora_n(n):
    """mejoras.activa(n); False si no se puede saber (las de la propuesta 2 van apagadas de fábrica)."""
    try:
        import mejoras
        return bool(mejoras.activa(n))
    except Exception:
        return False


def _intro_corta(info, log=print):
    """(18-dic, mejora 2366; la persona: «verifica con cuál llama la atención, cuál retiene a la gente»; MEDIDO con el
    juez de retención en la Horizontal 1 del XV 13-dic: el primer corte de video llegaba a los 10,9 s, 8 fotos de 2
    golpes) La intro de fotos de una horizontal automática a UN golpe por foto (~5 s); lo que sobra hasta donde acababa,
    en planos de video al compás de la canción. Cambia info (una vez). True si la acortó."""
    if not _mejora_n(2366):
        return False
    planos = list(info.get("planos") or [])
    k = 0
    while k < len(planos) and planos[k].get("foto_intro"):
        k += 1
    if k < 4:
        return False
    fin = float(planos[k - 1]["fin"])
    ritmo = info.get("ritmo") or {}
    golpes = [float(x) for x in ritmo.get("golpes") or [] if 0.25 < float(x) < fin]
    if len(golpes) < k:
        return False
    bordes = [0.0] + golpes[:k]                      # una foto por golpe
    nuevo_fin = bordes[-1]
    if fin - nuevo_fin < INTRO_CORTA_MIN_S:
        return abs(fin - nuevo_fin) < 0.05           # (ya estaba corta: True)
    cs = [float(x) for x in ritmo.get("compases") or [] if nuevo_fin + INTRO_CORTA_MIN_S <= float(x) <= fin - INTRO_CORTA_MIN_S]
    cortes_v = [nuevo_fin]
    for c in cs:
        if c - cortes_v[-1] >= INTRO_CORTA_MIN_S:
            cortes_v.append(c)
    cortes_v.append(fin)
    intro = [dict(planos[j], ini=round(a, 3), fin=round(b, 3), dur=round(b - a, 3))
             for j, (a, b) in enumerate(zip(bordes, bordes[1:]))]
    videos = [{"ini": round(a, 3), "fin": round(b, 3), "dur": round(b - a, 3), "entra": "corte"}
              for a, b in zip(cortes_v, cortes_v[1:])]
    info["planos"] = intro + videos + planos[k:]
    info["intro_corta"] = True
    log("Plantilla «%s»: intro de %d fotos en %.1f s (antes %.1f) y %d plano%s de video al compás hasta el %.1f s "
        "(mejora 2366)." % (info.get("nombre") or "", k, nuevo_fin, fin, len(videos), "" if len(videos) == 1 else "s", fin))
    return True


RACHA_PAREJA = 3                 # (mejora 2368) planos seguidos del mismo largo desde los que se reparten en un ciclo
CICLO_SUAVE = (2, 1, 1, 3, 1, 2)                     # en compases
CICLO_FUERTE = (1, 0.5, 0.5, 2, 1, 1, 0.5, 0.5, 3)
PULSO_RAFAGA = 4.0               # (= automaticas.PULSO_MIN) desde este pulso la canción marca el golpe: ráfagas
PAREJO_S = 0.15                  # «el mismo largo»: a menos de esto


def _ritmo_variado(info, log=print):
    """(18-dic, mejora 2368; la persona: «que llame la atención, que retenga a la gente»; MEDIDO: en AUTOMATICO 1 19 de
    26 planos duraban 1,9 s, una metralleta pareja —variedad 0,35—) En una vertical automática, cada racha de
    RACHA_PAREJA o más planos del mismo largo (un compás) se reparte en un CICLO de largos (en compases): suave
    (pulso < PULSO_RAFAGA) 2-1-1-3-1-2, respiros largos; fuerte, 1-½-½-2-1-1-½-½-3, ráfagas en el golpe. Los cortes caen
    en el compás (o su mitad) y el largo de la racha no cambia. Ni el primero (el título), ni el último (el final), ni
    los de la intro. Cambia info (una vez). Devuelve cuántas rachas cambió."""
    if not _mejora_n(2368) or info.get("ritmo_variado"):
        return 0
    pl = list(info.get("planos") or [])
    if len(pl) < 6:
        return 0
    fuerte = float((info.get("ritmo") or {}).get("pulso") or 0.0) >= PULSO_RAFAGA
    ciclo = CICLO_FUERTE if fuerte else CICLO_SUAVE
    out, k, rachas = [], 0, 0
    while k < len(pl):
        j = k
        while j + 1 < len(pl) and abs(float(pl[j + 1]["dur"]) - float(pl[k]["dur"])) < PAREJO_S:
            j += 1
        a0, a1 = k, j
        if a0 == 0:
            a0 = 1                                   # el título, como estaba
        if a1 == len(pl) - 1:
            a1 -= 1                                  # el final, como estaba
        racha = pl[a0:a1 + 1]
        if len(racha) >= RACHA_PAREJA and not any(p.get("foto_intro") or p.get("titulo") for p in racha):
            out += pl[k:a0]
            d = float(racha[0]["dur"])
            t0, t1 = float(racha[0]["ini"]), float(racha[-1]["fin"])
            t, c, nuevos = t0, rachas, []
            while t1 - t > 1e-3:
                u = ciclo[c % len(ciclo)] * d
                c += 1
                if t1 - (t + u) < 0.5 * d:          # lo que quedaría al final, junto al último
                    u = t1 - t
                nuevos.append(dict(racha[0], ini=round(t, 3), fin=round(t + u, 3), dur=round(u, 3), entra="corte"))
                t += u
            out += nuevos
            out += pl[a1 + 1:j + 1]
            rachas += 1
        else:
            out += pl[k:j + 1]
        k = j + 1
    if rachas:
        info["planos"] = out
        info["ritmo_variado"] = True
        log("Plantilla «%s»: %d racha%s de planos del mismo largo con un ciclo de largos %s (mejora 2368)." % (
            info.get("nombre") or "", rachas, "" if rachas == 1 else "s", "con ráfagas" if fuerte else "con respiros"))
    return rachas


def _mejora_2376():
    try:
        import mejoras
        return mejoras.activa(2376)
    except Exception:
        return True


FINAL_FOTOS_S = (4.0, 8.5)       # (mejora 2543) el final con fotos y el nombre ocupa los últimos huecos: entre esto
FINAL_FOTOS_N = 8                # sus fotos (distintas de las de la intro)
FINAL_FOTOS_NEGRO_S = 2.2        # y se funde a negro en esto


FINAL_CARAS_MAX = 3                    # un retrato suyo: ella y como mucho otras dos caras
FINAL_CARA_ALTO = 0.2                  # la cara, de este alto del cuadro o más, cuenta entera
FINAL_POR_CARAS = {1: 1.0, 2: 0.8, 3: 0.7}   # sola vale más que acompañada
FINAL_HABLA = 0.4                      # alguien habla con micrófono (la foto es de quien habla, no de ella)


def _alguien_habla(f):
    """¿La foto es de alguien que habla con micrófono? (lo que CLIP ve —ia_tomas «vistas»— o lo que Gemma puso en
    el nombre). VISTO en el XV 13-dic: FOTO 158, la señora del micrófono en grande y la festejada de perfil en la
    esquina, entraba en el cierre por nítida."""
    vistas = [str(v[0]).lower() for v in ((f.get("ia_tomas") or {}).get("vistas") or []) if v]
    nombre = os.path.basename(str(f.get("ruta") or "")).upper()
    return any("micr" in v for v in vistas) or "MICROFONO" in nombre or "MICRÓFONO" in nombre


def _retratos_cierre(plan, buenas, n):
    """(22-dic, mejora 2543; VISTO en el armado de verdad del XV 13-dic: el cierre «Mis XV años» salía con un invitado
    en primer plano, la señora del micrófono y gente de espaldas: «prota» solo dice que la festejada SALE en la foto)
    Las n fotos del cierre: RETRATOS de la persona festejada (ella y como mucho FINAL_CARAS_MAX caras, sin ojos
    cerrados), una por cada tramo del día y, en cada tramo, la que más vale (nítida, bella, con buen gesto, la cara
    grande y lo que CLIP ve de «la festejada»), sin dos casi iguales (CLIP, como la intro). En el orden del día, con
    el mejor retrato al final (en el abanico es la foto que queda entera, encima). [] si no hay n."""
    import sys
    bt = sys.modules.get(type(plan).__module__)
    gesto = getattr(bt, "_gesto", None) or (lambda f: 1.0)
    umbral = float(getattr(bt, "INTRO_PARECIDA", 0.9))
    cand = [f for f in buenas if f.get("prota") and 1 <= len(f.get("caras") or []) <= FINAL_CARAS_MAX
            and gesto(f) > 0]
    if len(cand) < n:
        return []

    def vec(f):
        try:
            return plan.clip_en(f, 0.0)
        except Exception:
            return None

    def parecida(a, b):
        va, vb = vec(a), vec(b)
        return va is not None and vb is not None and float(va @ vb) >= umbral

    def vale(f):
        it = f.get("ia_tomas") or {}
        nota = (it.get("nota") or [None])[0]
        emo = (it.get("emo") or [0.0])[0] or 0.0
        fest = (it.get("festejada") or [None])[0]
        try:
            bella = float(plan.nota_bella(nota))
        except Exception:
            bella = 1.0
        cara = min(1.0, float(f.get("cara_alto") or 0.0) / FINAL_CARA_ALTO)
        return (float(f.get("nitidez") or 0.0) ** 0.5 * gesto(f) * bella * (1.0 + 0.15 * min(1.0, emo))
                * (0.6 + 0.4 * cara) * (0.6 + 0.4 * (0.5 if fest is None else max(0.0, min(1.0, float(fest)))))
                * FINAL_POR_CARAS.get(len(f.get("caras") or []), 0.7)
                * (FINAL_HABLA if _alguien_habla(f) else 1.0))

    cand.sort(key=lambda f: str(f.get("hora") or ""))
    sel = []
    for j in range(n):
        grupo = cand[j * len(cand) // n:(j + 1) * len(cand) // n]
        libres = [f for f in grupo if not any(parecida(f, s) for s in sel)]
        if libres:
            sel.append(max(libres, key=vale))
    for f in sorted(cand, key=vale, reverse=True):       # un tramo sin foto distinta: la mejor de las que quedan
        if len(sel) >= n:
            break
        if not any(f is s for s in sel) and not any(parecida(f, s) for s in sel):
            sel.append(f)
    if len(sel) < n:
        return []
    sel.sort(key=lambda f: str(f.get("hora") or ""))
    mejor = max(sel, key=vale)
    sel = [f for f in sel if f is not mejor] + [mejor]
    return sel


def _focos_cierre(sel, rutas_sel, analisis, tipo_evento):
    """{ruta derecha: caras de la persona festejada} de las fotos del cierre (caras.cajas_de): cada foto se recorta
    hacia ELLA. {} sin IA de caras o si no se la reconoce (el recorte va entonces hacia la cara más grande)."""
    try:
        import caras
        import vertical
        ps = vertical.protas((analisis or {}).get("items") or [], tipo_evento)
        if ps is None or not len(ps):
            return {}
        out = {}
        for f, r in zip(sel, rutas_sel):
            c = caras.cajas_de(f, ps)
            if c:
                out[r] = c
        return out
    except Exception:
        return {}


def _final_composicion(info, plan, fotos_en, derecha, fps, log, texto=None, analisis=None, tipo_evento="xv",
                       aparte=False):
    """(22-dic, mejora 2543; la persona, tras ver el tráiler del XV 13-dic: «mejora el final», «un final con fotos y
    el nombre de la quinceañera o que diga Mis XV») El tráiler HORIZONTAL automático cierra con un clip de fotos del
    evento (la composición de la intro elegida, intro_fotos.py: hace pareja con ella) con el nombre escrito encima,
    que se queda hasta el fundido a negro. Ocupa los últimos huecos (FINAL_FOTOS_S; el último solo si ya dura 4 s) y
    lleva FINAL_FOTOS_N fotos repartidas por el día que NO salieron en la intro (primero las de la persona festejada).
    Devuelve {"hecho", "sitios", "desde" (cuadro donde empieza), "n"} o None (cierra la toma de la fiesta, como
    antes): vertical, sin fotos de sobra, apagada, o una intro que no es de composición. aparte (mejora 2587): «hecho»
    es el trabajo en su hilo (intro_fotos.EnSuHilo): se recoge al ponerlo."""
    import intro_fotos
    import motor
    if not info.get("automatico") or info.get("solo") or info.get("vertical", True) or not _mejora_n(2543):
        return None
    clave = str(os.environ.get("TRAILER_FINAL") or motor.leer_estado().get("final_tipo") or
                os.environ.get("TRAILER_INTRO") or motor.leer_estado().get("intro_tipo") or "abanico").lower()
    if clave == "fiesta" and _mejora_n(2546):        # (22-dic) elegido en la ventana: sin fotos, la toma de la fiesta
        log("  plantilla: el final, sin fotos (elegido en la página Horizontal): cierra la última toma de la fiesta.")
        return None
    if not intro_fotos.es(clave):                    # las de Ajustes (zoom, destello…) son fotos sueltas: no cierran
        clave = "abanico"
    if not bool(info.get("vertical", True)):
        intro_fotos = _en_su_tamano(intro_fotos, clave)
    planos = info.get("planos") or []
    sitios, largo = [], 0.0
    for k in range(len(planos) - 1, 0, -1):
        if planos[k].get("foto_intro") or k in fotos_en or str(planos[k].get("titulo") or "").strip():
            break
        sitios.insert(0, k)
        largo += float(planos[k]["dur"])
        if largo >= FINAL_FOTOS_S[0]:
            break
    if not sitios or not FINAL_FOTOS_S[0] <= largo <= FINAL_FOTOS_S[1]:
        return None
    desde = int(round(float(planos[sitios[0]]["ini"]) * fps))
    n = int(round(float(planos[-1]["fin"]) * fps)) - desde
    if any(float(cp.get("fin") or cp.get("ini") or 0) > desde / float(fps) for cp in info.get("captions") or []):
        texto = None                                 # ahí la plantilla pone un caption suyo (no van dos)
    en_intro = {os.path.normcase(f["ruta"]) for f in fotos_en.values() if f.get("ruta")}
    buenas = [f for f in _fotos_buenas(plan, False) if os.path.normcase(f["ruta"]) not in en_intro]
    if len(buenas) < FINAL_FOTOS_N and _mejora_n(2641):
        # (22-dic, mejora 2641; VISTO en el XV 19-dic, 50 videos y ninguna foto: el tráiler cerraba con una toma suelta)
        # sin fotos del evento, con las capturas del video que no salieron en la intro (motor._sacar_capturas)
        buenas += [f for f in _fotos_buenas(plan, False, capturas=True) if os.path.normcase(f["ruta"]) not in en_intro]
    if len(buenas) < FINAL_FOTOS_N:
        return None
    sel = _retratos_cierre(plan, buenas, FINAL_FOTOS_N)
    if not sel:
        sel = _fotos_intro_del_dia(plan, [f for f in buenas if f.get("prota")], FINAL_FOTOS_N, set()) or \
            _fotos_intro_del_dia(plan, buenas, FINAL_FOTOS_N, set())
        if len(sel) < FINAL_FOTOS_N:
            prota = [f for f in buenas if f.get("prota")]
            base = prota if len(prota) >= FINAL_FOTOS_N else buenas
            base = sorted(base, key=lambda f: str(f.get("hora") or ""))
            paso = len(base) / float(FINAL_FOTOS_N)
            sel = [base[min(len(base) - 1, int(j * paso + paso / 2.0))] for j in range(FINAL_FOTOS_N)]
        sel = sorted(sel, key=lambda f: str(f.get("hora") or ""))
    rutas_sel = [derecha(f["ruta"]) for f in sel]
    focos = _focos_cierre(sel, rutas_sel, analisis, tipo_evento)

    def hacer(log_):
        return intro_fotos.hacer(clave, rutas_sel, fps, n=n,
                                 log=lambda t: log_("  plantilla: el final con fotos. " + t), cola=3,
                                 texto=(tuple(texto[:2]) + ("cierre",)) if texto else None, focos=focos)
    hecho = intro_fotos.EnSuHilo(hacer) if aparte else hacer(log)
    if focos:
        log("  plantilla: en %d de las %d fotos del cierre, el recorte va hacia la persona festejada." % (
            len(focos), len(sel)))
    return {"hecho": hecho, "sitios": set(sitios), "desde": desde, "n": n, "texto": texto, "fotos": sel}


def _intro_composicion(info, fotos_en, derecha, fps, log, texto=None, aparte=False):
    """(9-dic, la persona: «en la página de Horizontal abajo deja un icono de ver más y metes estas intros, y la que
    seleccione le aplicas la intro; esto aplica para todos los horizontales») Si en «Ver más» hay elegida una intro de
    composición (estado «intro_tipo», intro_fotos.py) y la plantilla HORIZONTAL trae su intro de fotos (huecos
    «foto_intro» seguidos desde el principio, todos con foto), la intro se hace con ESAS fotos como un clip que dura
    lo mismo que esos huecos, con cada foto entrando donde empieza el suyo (los golpes de la canción). Devuelve
    {"hecho", "sitios", "bordes"} o None (van las fotos sueltas, como siempre). texto: (nombre, línea) del caption
    de apertura dentro del clip; no va si la plantilla ya pone un caption suyo durante la intro (no van dos). aparte
    (mejora 2587): «hecho» es el trabajo en su hilo (intro_fotos.EnSuHilo): se recoge al ponerlo."""
    import intro_fotos
    import motor
    vertical = bool(info.get("vertical", True))
    if vertical and not info.get("intro_v"):        # (mejora 2365) solo la vertical con su intro de fotos
        return None
    # (11-dic, la persona: «la intro que escoja reemplaza la intro de las plantillas horizontales») también las de
    # Ajustes (Zoom, la de fábrica, Destello, B/N…: intro_fotos.es_base); antes con ellas iban las fotos sueltas
    clave = str(os.environ.get("TRAILER_INTRO") or motor.leer_estado().get("intro_tipo") or "zoom").lower()
    if not (intro_fotos.es(clave) or intro_fotos.es_base(clave)):
        return None
    if vertical:                                     # a 1080x1920 (18-dic, mejora 2376: todas, también las de Ajustes)
        intro_fotos = intro_fotos.vertical()
        clave = intro_fotos.clave_vertical(clave if (intro_fotos.es(clave) or _mejora_2376()) else "rafaga")
    else:
        intro_fotos = _en_su_tamano(intro_fotos, clave)
    planos = info.get("planos") or []
    sitios = [k for k, h in enumerate(planos) if h.get("foto_intro")]
    if len(sitios) < 2 or sitios != list(range(len(sitios))) or any(k not in fotos_en for k in sitios):
        return None
    bordes = [0] + [int(round(float(planos[k]["fin"]) * fps)) for k in sitios]
    fin_s = bordes[-1] / float(fps)
    if texto and (any(float(cp.get("ini") or 0) < fin_s for cp in info.get("captions") or []) or
                  any(str(pl.get("titulo") or "").strip() and float(pl.get("ini") or 0) < fin_s for pl in planos)):
        texto = None                              # ahí la plantilla pone su caption o el título del nombre
    rutas_i = [derecha(fotos_en[k]["ruta"]) for k in sitios]

    def hacer(log_):
        focos = None
        if info.get("_evento") and _mejora_n(2797):  # (23-dic) cada foto, recortada hacia los novios (la festejada)
            focos = intro_fotos.focos_de(rutas_i, (info["_evento"][0] or {}).get("items"), info["_evento"][1])
        return intro_fotos.hacer(clave, rutas_i, fps, n=bordes[-1],
                                 log=lambda t: log_("  plantilla: " + t[0].lower() + t[1:]),
                                 marcas=bordes if len(sitios) == 8 else None, cola=3, texto=texto,
                                 **({"focos": focos} if focos else {}))
    hecho = intro_fotos.EnSuHilo(hacer) if aparte else hacer(log)
    return {"hecho": hecho, "sitios": set(sitios), "bordes": bordes, "texto": texto}


def _fotos_derechas_de(fotos_en, final, log):
    """(30-nov, «hay tomas al revés») Las fotos verticales guardadas de lado van como copia derecha (fotos_derechas):
    {ruta} -> la que se pone."""
    try:
        import fotos_derechas as fd
        fd.preparar([f["ruta"] for f in fotos_en.values()] +
                    ([final["item"]["ruta"]] if final is not None and (final.get("item") or {}).get("tipo") == "foto"
                     else []), log)
        return fd.derecha
    except Exception:
        return lambda r: r


def clip_de_la_intro(info, fotos_en, derecha, fps, log, g, analisis, tipo_evento, nombre_xv="", frase="",
                     con_texto=True, aparte=False):
    """_intro_composicion con su caption de apertura (9-dic): el nombre y su línea."""
    txt = None
    if con_texto:
        try:
            import intro_fotos
            p1, p2 = _textos(g, tipo_evento, nombre_xv, frase, analisis)
            anio = str(analisis.get("fecha") or "")[:4]
            txt = intro_fotos.texto_apertura(p1, p2, ((g["cargar_perfil"](tipo_evento) or {}).get("frase") or "")
                                             .replace("{nombre}", nombre_xv or "").replace("{fecha}", "")
                                             .replace("{anio}", anio), anio)
        except Exception:
            txt = None
    return _intro_composicion(dict(info, _evento=(analisis, tipo_evento)), fotos_en, derecha, fps, log, txt, aparte)


def clip_del_final(info, fotos_en, derecha, fps, log, g, analisis, tipo_evento, nombre_xv="", frase="",
                   con_texto=True, aparte=False):
    """_final_composicion (mejora 2543) con el nombre y la fecha encima."""
    txt = None
    if con_texto:
        p1, _p2 = _textos(g, tipo_evento, nombre_xv, frase, analisis)
        fecha = str(analisis.get("fecha") or "")
        txt = (p1, " · ".join(reversed(fecha[:10].split("-"))) if len(fecha) >= 10 else "") if p1 else None
    return _final_composicion(info, getattr(elegir_tomas, "plan", None), fotos_en or {}, derecha, fps, log, txt,
                              analisis=analisis, tipo_evento=tipo_evento, aparte=aparte)


def clips_de_fotos(info, final, fps, log, *datos):
    """(22-dic, mejora 2587) Recién elegidas las tomas, los dos clips de fotos (la intro y el final) empiezan a hacerse en
    su hilo, mientras se mide el temblor y DaVinci arma la línea: {"fps", "intro", "final"}, cada uno lo que da su función
    (o el error, que sale donde siempre). None si van en su sitio de siempre (sin fotos, apagada, equipo liviano).
    datos: g, analisis, tipo_evento, nombre_xv, frase, con_texto."""
    import intro_fotos
    fotos_en = dict(getattr(elegir_tomas, "fotos", None) or {})
    if not fotos_en or not intro_fotos.a_la_vez():
        return None
    derecha, ya = _fotos_derechas_de(fotos_en, final, log), {"fps": fps}
    for que, clip in (("intro", clip_de_la_intro), ("final", clip_del_final)):
        try:
            ya[que] = clip(info, fotos_en, derecha, fps, log, *datos, aparte=True)
        except Exception as ex:
            ya[que] = ex
    return ya


def _recoger_clip(ya, que, fps, log, hacer):
    """El clip de fotos `que` que se estaba haciendo (clips_de_fotos), ya listo; si no se adelantó, hacer()."""
    if not ya or que not in ya or abs(float(ya["fps"]) - float(fps)) > 1e-6:
        return hacer()
    c = ya[que]
    if isinstance(c, Exception):
        raise c
    if c is not None:
        c["hecho"] = c["hecho"].recoger(log)
    return c


VOZ_CLAVE_INI_S = 8.0          # (mejora 2385) ninguna voz en los primeros segundos (la intro y el título)
VOZ_CLAVE_FIN_S = 6.0          # ni sobre el final
VOZ_CLAVE_SEPARA_S = 5.0       # entre una voz y la siguiente, la música sola al menos esto
VOZ_CLAVE_MIN_S = 120.0        # las plantillas de menos (1 min) siguen solo con su música


def _traer_las_de_voz(mp, por_ruta, voces, evento, log):
    """(26-dic, VISTO en un armado real: al pastor se le eligió la frase, se le limpió la voz y no salió, sin un aviso) Armando solo
    plantillas, en DaVinci están nada más las tomas que se ven, y la de una voz puede no estar: se importa, en su carpeta."""
    antes = mp.GetCurrentFolder()
    for v in voces:
        ruta = v["item"].get("ruta") or ""
        if os.path.normcase(ruta) in por_ruta:
            continue
        try:
            mp.SetCurrentFolder(_carpeta_toma(mp, mp.GetRootFolder(), evento, v["item"], "03 VIDEO"))
            for c in mp.ImportMedia([ruta]) or []:
                por_ruta[os.path.normcase(c.GetClipProperty("File Path") or "")] = c
        except Exception as ex:
            log("  Aviso: la toma de una voz no se pudo traer a DaVinci (%s)." % str(ex)[:120])
    if antes:
        mp.SetCurrentFolder(antes)


def _en_su_tamano(intro_fotos, clave):
    """El módulo que dibuja esa intro (o ese cierre) de un video acostado: a 3840x2160 si va a salir en 4K y esa intro ya sabe (intro_fotos.doble)."""
    try:
        import preajuste
        return intro_fotos.doble(clave) if preajuste.doble_intro() > 1 else intro_fotos
    except Exception:
        return intro_fotos


def entra_la_fiesta(info):
    """(27-dic, mejora 3103) El segundo en que entra la fiesta de verdad, o None. El plan se hace aparte, con su propia ficha: aquí lo dicen sus huecos."""
    if info.get("fiesta_entra") is not None:
        return float(info["fiesta_entra"])
    return next((float(h["ini"]) for h in info.get("planos") or [] if h.get("fiesta")), None)


def voces_clave(tl, mp, por_ruta, items, info, g, fps, log=print, evento=""):
    """(21-dic, mejora 2385; la persona: «quiero que el video, la plantilla de 3 minutos, también tenga sonido», y
    eligió «voces clave» en Horizontal 1 y 2) En una HORIZONTAL AUTOMÁTICA de 2 min o más (TRAILER PLANTILLA 4 y 5),
    hasta 2 frases de voz original suenan sobre la música, que baja debajo. Las frases son las de siempre
    (`build_trailers.elegir_voces` con la versión `PLANTILLA_VOZ`: solo quien habla de corrido —la prédica, los votos—,
    la frase entera, nunca groserías ni la letra de una canción). Dónde va cada una, mirando la línea YA armada: 1) en
    SINCRONÍA, si un plano enseña esa misma toma a velocidad normal mientras se dice (la voz empieza donde la imagen
    llega a su primera palabra, o un poco antes del corte); 2) si no, al empezar el plano de ESE momento del día más
    cercano en la hora, que no sea de su misma toma (se vería hablar sin sincronía). Ninguna en los primeros
    VOZ_CLAVE_INI_S ni en los últimos VOZ_CLAVE_FIN_S, y VOZ_CLAVE_SEPARA_S de música sola entre dos. Las pone
    `poner_voces` (pista VOZ, aislada y nivelada) y `bajar_musica` baja la canción sin escalón. Devuelve cuántas puso."""
    if not info.get("automatico") or info.get("vertical", True) or info.get("solo") \
            or float(info.get("dur") or 0.0) < VOZ_CLAVE_MIN_S:
        return 0
    if info.get("musica_cristiana") and _mejora_n(2539):
        # (22-dic, mejora 2539; la persona, tras oír el tráiler del XV 13-dic: «cuando esté la música cristiana no se
        # escucha porque la música tiene voz, además de que es poco tiempo para que un sermón entre o unas palabras:
        # no debe tener voz») la canción cristiana es CANTADA: la voz original encima no se entiende
        log("  plantilla: con la música cristiana (cantada) va SIN voz original.")
        return 0
    if "PLANTILLA_VOZ" not in g or not g["voz_activa"](g["PLANTILLA_VOZ"]):
        return 0
    videos = [it for it in items if it.get("tipo") != "foto" and it.get("ruta")]
    if not any("pasajes" in it for it in videos):         # lo que se entendió de cada toma (transcripción guardada)
        import escenas_ia
        escenas_ia.aplicar(items)
    st = tl.GetStartFrame()
    de_clip = {}
    for it in videos:
        c = por_ruta.get(os.path.normcase(it["ruta"]))
        if c is not None:
            try:
                de_clip[c.GetUniqueId()] = (it, c)
            except Exception:
                pass
    planos = []                                           # lo que de verdad quedó en la pista de las tomas
    for x in tl.GetItemListInTrack("video", PISTA_V) or []:
        try:
            mpi = x.GetMediaPoolItem()
            par = de_clip.get(mpi.GetUniqueId()) if mpi is not None else None
        except Exception:
            par = None
        if par is None:
            continue
        it, c = par
        try:
            vf = float(g["fps_de"](c, it))
            s0 = x.GetSourceStartFrame() / vf
            a, d = int(x.GetStart() - st), int(x.GetDuration())
        except Exception:
            continue
        s1 = vel = None
        try:
            s1 = x.GetSourceEndFrame() / vf
            vel = (s1 - s0) / max(1e-6, d / float(fps))
        except Exception:
            pass
        try:
            mom = g["Planificador"].momento_en(it, s0)
        except Exception:
            mom = it.get("momento")
        planos.append({"a": a, "d": d, "it": it, "s0": s0, "s1": s1, "vel": vel, "mom": mom})
    if not planos:
        return 0
    planos.sort(key=lambda p: p["a"])
    zonas = []
    for m in ("IGLESIA", "FIESTA"):
        suyos = [p for p in planos if p["mom"] == m]
        if suyos:
            zonas.append((m, min(p["a"] for p in suyos), max(p["a"] + p["d"] for p in suyos), []))
    if not zonas:
        return 0
    # (27-dic, 3103; VISTO en las Horizontales 1 y 2: con la fiesta al ritmo, el pastor bendecía encima del ramo) lo que se dijo antes de la fiesta, y lo
    # de quien bendice, no suena sobre la fiesta; y ninguna voz en el avance del principio
    import reparto

    def antes_de(it_):
        return (it_ or {}).get("momento") != "FIESTA" or (((it_.get("der") or {}).get("escena") or {}).get("nombre")) in reparto.ANTES
    del_dia = {m: k for k, m in enumerate(ORDEN_DIA)}
    con_lado = _mejora_n(3103) and entra_la_fiesta(info) is not None
    fin_av = max([planos[k]["a"] for k in range(1, len(planos)) if del_dia.get(planos[k]["mom"], 9) < del_dia.get(planos[k - 1]["mom"], -1)] or [0]) if con_lado else 0

    def su_sitio(v, p):
        if not con_lado:
            return p["mom"] == v["zona"]
        if antes_de(v["item"]) or str(v.get("tipo") or "").lower() in ("pastor", "sacerdote", "padre"):
            return p["a"] >= fin_av and antes_de(p["it"]) and p["mom"] in ("IGLESIA", v["zona"])
        return p["a"] >= fin_av and p["mom"] == v["zona"] and not antes_de(p["it"])
    voces = g["elegir_voces"](items, g["PLANTILLA_VOZ"], zonas, fps, ())
    if not voces:
        log("  plantilla: sin voces clave (en este evento nadie habla de corrido en la ceremonia ni en la fiesta).")
        return 0
    total = int(tl.GetEndFrame() - st)
    desde, hasta = int(VOZ_CLAVE_INI_S * fps), total - int(VOZ_CLAVE_FIN_S * fps)
    for v in voces:                                       # dónde querría ir cada una
        largo = int(round((v["fin"] - v["ini"]) * fps))
        ruta_v = v["item"].get("ruta")
        opciones = []
        for p in planos:                                  # 1) en sincronía con su imagen
            if p["it"].get("ruta") == ruta_v and p["vel"] is not None and abs(p["vel"] - 1.0) <= 0.03 \
                    and p["s0"] < v["fin"] - 0.5 and p["s1"] > v["ini"] + 0.5:
                opciones.append((p["a"] + int(round((v["ini"] - p["s0"]) * fps)), True))
        t_v = _instante(v["item"], v["ini"])

        def lejos(p):
            t_p = _instante(p["it"], p["s0"])
            return abs(t_p - t_v) if t_p is not None and t_v is not None else 9e9
        for p in sorted((p for p in planos if su_sitio(v, p) and p["it"].get("ruta") != ruta_v), key=lejos):
            opciones.append((p["a"], False))              # 2) al empezar un plano de ese momento, cerca en la hora
        v["_opciones"], v["_largo"] = opciones, largo
    def a_destiempo(v, pos, largo):
        """(VISTO en la prueba en DaVinci con la boda 19-dic: la voz empezaba sobre otra toma y seguía sobre un plano de
        SU toma que enseñaba otro segundo: se le vería hablar sin sincronía) ¿Algún plano de la toma de la voz, de los
        que quedan bajo ella, enseña otro instante del que se oye (o va en lento)?"""
        for p in planos:
            if p["it"].get("ruta") != v["item"].get("ruta") or p["a"] >= pos + largo or p["a"] + p["d"] <= pos:
                continue
            if p["vel"] is None or abs(p["vel"] - 1.0) > 0.03:
                return True
            junto = max(pos, p["a"])                      # el primer cuadro en que se ven y se oyen a la vez
            if abs((p["s0"] + (junto - p["a"]) / float(fps)) - (v["ini"] + (junto - pos) / float(fps))) > 0.1:
                return True
        return False

    puestas, ocupado = [], []
    entra_f = int(entra_la_fiesta(info) * fps) if con_lado else None
    for v in voces:
        for pos, sincro in v.pop("_opciones"):
            largo = v["_largo"]
            if entra_f is not None and pos < entra_f < pos + largo - int(0.3 * fps):
                continue                              # (VISTO: la bendición seguía sonando 4 s sobre la entrada al salón) ninguna voz pisa la entrada de la fiesta
            sep = int(VOZ_CLAVE_SEPARA_S * fps)
            if pos < desde or pos + largo > hasta or any(pos < b + sep and pos + largo > a - sep for a, b in ocupado) \
                    or a_destiempo(v, pos, largo):
                continue
            v["pos"], v["sincro"] = pos, sincro
            ocupado.append((pos, pos + largo))
            puestas.append(v)
            break
        v.pop("_largo", None)
    if not puestas:
        log("  plantilla: sin voces clave (ninguna cabe sin pisar la intro, el final ni otra voz).")
        return 0
    _traer_las_de_voz(mp, por_ruta, puestas, evento, log)
    callado, g["print"] = g.get("print"), log             # (lo que cuenta la limpieza de la voz, al registro: aquí se perdía)
    try:
        tramos = g["poner_voces"](tl, mp, por_ruta, puestas, fps)
    finally:
        if callado is None:
            g.pop("print", None)
        else:
            g["print"] = callado
    if len(tramos or []) < len(puestas):
        log("  Aviso: %d voz(es) clave no se pudieron poner en la línea." % (len(puestas) - len(tramos or [])))
    if not tramos:
        log("  plantilla: las voces clave no se pudieron poner en la línea.")
        return 0
    bajadas = 0
    if _mejora_n(2837):
        # (23-dic, mejora 2837; OÍDO en la Horizontal 2 de la boda 62: los votos no se entendían) bajar_musica busca las
        # pistas «MUSICA…» y la de la plantilla, cuando su canción va entera, aún no tiene nombre (_poner_musica solo se lo
        # pone si se corta): «baja debajo en 0 tramos» en TODOS los armados del registro. Y la voz iba como la grabó la
        # cámara (-39 LUFS los votos, -34 la bendición): a su nivel, como en los videos largos
        try:
            if not g["_pistas_musica"](tl):
                tl.SetTrackName("audio", PISTA_A, "MUSICA PLANTILLA")
            import mezcla
            meta = mezcla.VOZ_DAVINCI
            if _mejora_n(3074) and _musica_de(info):      # (25-dic) su canción va mucho más fuerte que en los demás videos
                meta = mezcla.voz_sobre(mezcla.medir_lufs(_musica_de(info), 20.0, 60.0))
            medidas = mezcla.voces_davinci(tl, log, meta)  # las que aísla DaVinci, medidas por él (None o 0: ninguna)
            t_voz = g["pista_voz"](tl)
            for x in tl.GetItemListInTrack("audio", t_voz) or []:
                v = next((v for a, _b, v in tramos if a == x.GetStart()), None)
                if v is None or medidas and not v.get("limpia"):
                    continue
                # (25-dic, mejora 3051) la que ya limpió la IA se mide en SU wav: DaVinci no la mide (no la aísla él: con
                # otra voz al lado se quedaba como la grabó la cámara) y en la toma cruda contaban también la canción y la gente
                ruta, ini = v["item"]["ruta"], v["ini"]
                if v.get("limpia") or v.get("subida"):    # (su propio wav: con la toma cruda salían 12 dB de más)
                    ruta, ini = x.GetMediaPoolItem().GetClipProperty("File Path"), x.GetLeftOffset() / float(fps)
                med = mezcla.medir_lufs(ruta, ini, v["fin"] - v["ini"])
                if med is not None:
                    x.SetProperty("AudioVolume", round(max(0.0, min(mezcla.GANANCIA[1], meta - med)), 1))
        except Exception as ex:
            log("  plantilla: la voz queda como se grabó (%s)" % ex)
    try:
        bajadas = g["bajar_musica"](tl, mp, tramos, fps)
    except Exception as ex:
        log("  plantilla: la música no se pudo bajar debajo de la voz (%s)" % ex)
    for a, b, v in tramos:
        log("  plantilla: voz clave a los %d s (%.1f s, %s%s): «%s»" % (
            (a - st) / fps, (b - a) / float(fps), str(v.get("tipo") or "").lower(),
            ", en sincronía con su imagen" if v.get("sincro") else "", " ".join(str(v.get("texto") or "").split())[:400]))
    log("  plantilla: %d %s clave sobre la música (baja debajo en %d tramo%s)." % (
        len(tramos), "voz" if len(tramos) == 1 else "voces", bajadas, "" if bajadas == 1 else "s"))
    return len(tramos)


def armar(resolve, project, info, evento, analisis, salida, tipo_evento="xv", log=print, nombre_archivo=None,
          nombre_xv="", frase="", con_texto=True, con_destellos=True, con_fundidos=True, con_captions=False,
          fecha_lugar=""):
    """Arma la linea de la plantilla y deja su render en cola. Devuelve el nombre de la linea. con_captions (2-dic):
    si la plantilla no trae captions, van los del programa (captions_propios)."""
    t0 = time.time()
    mp = project.GetMediaPool()
    root = mp.GetRootFolder()
    nombre = "%s - %s%s" % (evento, info["nombre"], "" if info.get("vertical", True) or info.get("solo") == "dron"
                            else " HORIZONTAL")      # (mejora 2350) «<evento> - VIDEO DRON»
    fps = float(info.get("fps") or 30.0)
    ancho, alto = (1080, 1920) if info.get("vertical", True) else (1920, 1080)
    info, falta_musica, elegidas, final, g = musica_y_tomas(info, analisis, tipo_evento, fps, log)
    if _mejora_n(2815):                              # lo que quedó, con su minuto, para la revisión antes del render
        try:
            import revisar_plan
            revisar_plan.guardar(rutas.etiqueta_de(nombre), [] if info.get("solo") == "dron" else
                                 list(getattr(elegir_tomas, "revisar", None) or []))
        except Exception as ex:
            log("  plantilla: los avisos del plan, sin guardar (%s)" % ex)
    # (8-dic) la historia de la plantilla, para la página de armado (como «capitulos …» de las versiones): sus
    # momentos del día con cada toma y lo que la IA grande vio en ella; «capitulo k | i/n» al poner cada plano
    cap_de, cap_tot, cap_va, cap_dicho = [], {}, {}, [None, 0]
    try:
        import pulido_ia
        caps_v, cap_de = pulido_ia.capitulos(elegidas, info["planos"], info, g["cargar_perfil"](tipo_evento) or {},
                                             getattr(elegir_tomas, "fotos", None) or {})
        for c_k in cap_de:
            cap_tot[c_k] = cap_tot.get(c_k, 0) + 1
        if caps_v:
            log("capitulos %s | %s" % (nombre, json.dumps(caps_v, ensure_ascii=False)))
    except Exception as ex:
        cap_de = []
        log("capitulos ? | sin contar: %s" % ex)
    datos_c = (g, analisis, tipo_evento, nombre_xv, frase, con_texto)
    try:                                          # (mejora 2587) los clips de fotos se van haciendo desde ya
        clips_ya = clips_de_fotos(info, final, fps, log, *datos_c)
    except Exception:
        clips_ya = None
    t_med = time.time()
    est, medidas = _medir_temblor(elegidas, info, log)
    # (mejora 2503) ninguna toma se estabiliza (ni zoom ni gelatina), pero lo medido sigue eligiendo las tomas firmes
    # para la cámara lenta (_elegir_lentos): sin medir, el 21-dic la Horizontal 2 salió con 0 lentos en vez de 15
    sin_estab = est is not None and est.apagado()
    if sin_estab:
        import tomas_firmes
        log("  plantilla: sin estabilizar en DaVinci (las que tiemblan entran ya firmes); lo medido solo elige los lentos." if tomas_firmes.activo() else
            "  plantilla: sin estabilizar las tomas (como se grabaron); lo medido solo elige los lentos.")
    lentos = _elegir_lentos(elegidas, info, medidas)
    vel_c = getattr(calcar, "vel", None) or {}
    if len(vel_c) >= 0.5 * len(elegidas):          # (30-nov) calcada: lento donde lo tiene la referencia
        lentos = {k for k, v_ in vel_c.items() if v_ < 1.0 and k < len(elegidas)}
    ya_l = {k for k in lentos if _ya_lenta(elegidas[k][0])}       # (mejora 2002) ya grabadas en lento
    if ya_l:
        lentos = set(lentos) - ya_l
        log("  plantilla: %d toma%s ya grabada%s en cámara lenta: a su velocidad." % (
            len(ya_l), "" if len(ya_l) == 1 else "s", "" if len(ya_l) == 1 else "s"))
    if info.get("solo") == "dron" and any(p.get("sujeto") for p in info.get("dron_tomas") or []):
        lentos = set()                                # (2893) cada momento del dron ya trae su velocidad (video_dron.velocidad_de)
    log("  plantilla: temblor medido en %d tomas (%.0f s); %d en cámara lenta." % (
        sum(1 for m in medidas if m), time.time() - t_med, len(lentos)))
    vt, cams = _medir_vertical(elegidas, info, lentos, analisis, tipo_evento, log)     # (1.9.1) horizontal en 9:16
    if vt is not None and PANEO_REF:
        try:                                      # (5-dic) el paneo de la referencia sobre la toma quieta
            n_pv = paneos_virtuales(elegidas, info, cams, lentos, vt)
            if n_pv:
                log("  plantilla: %d toma%s quieta%s con el paneo de su plano de la referencia (la ventana 9:16 la "
                    "recorre)." % (n_pv, "" if n_pv == 1 else "s", "" if n_pv == 1 else "s"))
        except Exception as ex:
            log("  plantilla: sin paneos de la referencia (%s)" % ex)
    a_mover = []                                  # (clip, camino, segundo de la toma, zoom del estabilizador, franja)
    a_mover_ref = []                              # (clip, plan_movimiento): tomas quietas que se mueven como la referencia
    # la linea anterior de esta plantilla (rearmar): fuera
    def _con_nombre():
        return [project.GetTimelineByIndex(i) for i in range(1, project.GetTimelineCount() + 1)
                if project.GetTimelineByIndex(i).GetName() == nombre]

    def _soltar_abierta():
        # (17-dic, auditoría) Resolve NO borra la línea abierta (build_trailers lo hace igual): al rearmar con la línea
        # vieja a la vista, DeleteTimelines no hacía nada, CreateEmptyTimeline con el mismo nombre daba None y los
        # reintentos del motor («no puso los planos») fallaban igual. Se abre otra antes de borrar
        try:
            actual = project.GetCurrentTimeline()
            if actual is not None and actual.GetName() == nombre:
                otra = next((project.GetTimelineByIndex(i) for i in range(1, project.GetTimelineCount() + 1)
                             if project.GetTimelineByIndex(i).GetName() != nombre), None)
                if otra is not None:
                    project.SetCurrentTimeline(otra)
        except Exception:
            pass
    viejas = _con_nombre()
    if viejas:
        _soltar_abierta()
        mp.DeleteTimelines(viejas)
    eventos = next((f for f in root.GetSubFolderList() or [] if "EVENTOS" in f.GetName()), root)
    mp.SetCurrentFolder(_carpeta(mp, eventos, evento))
    quedan = bool(viejas) and bool(_con_nombre())    # era la única línea del proyecto: no se pudo soltar
    tl = None
    for _intento in range(4):                     # justo después de borrar, Resolve a veces tarda en soltar el nombre
        tl = mp.CreateEmptyTimeline(nombre + " (nueva)" if quedan else nombre)
        if tl is not None:
            break
        time.sleep(1.5)
    if tl is None:
        raise RuntimeError("DaVinci no creó la línea %s" % nombre)
    project.SetCurrentTimeline(tl)
    if quedan:                                    # la nueva ya abierta: la vieja se puede borrar y la nueva toma su nombre
        try:
            mp.DeleteTimelines(_con_nombre())
            tl.SetName(nombre)
        except Exception:
            pass
    for k, v in (("useCustomSettings", "1"), ("timelineResolutionWidth", str(ancho)),
                 ("timelineResolutionHeight", str(alto)), ("timelineFrameRate", ("%g" % fps)),
                 ("timelineOutputResolutionWidth", str(ancho)), ("timelineOutputResolutionHeight", str(alto))):
        # (23-nov, MEDIDO en DaVinci, scratch probar_ajustes.py) NO se gana mirando antes con GetSetting: poner un valor
        # que ya esta es gratis (0,00 s); lo que tarda es el cambio de verdad (useCustomSettings 0,3 s, ancho 0,2, alto
        # 0,5) y la llamada SIGUIENTE, sea cual sea, espera ~0,3 s a que la linea se asiente (probado: 16,7 s contra 14,3)
        tl.SetSetting(k, v)
    fps = float(tl.GetSetting("timelineFrameRate") or fps)
    try:                                          # (1.9.6) las franjas de cine de la referencia («denis y iris»)
        m = re.match(r"crop=(\d+):(\d+):(\d+):(\d+)", info.get("franjas") or "")
        if m and info.get("alto"):
            _w, h_c, _x, y_c = (int(v) for v in m.groups())
            k = alto / float(info["alto"])
            arriba, abajo = int(round(y_c * k)), int(round((info["alto"] - h_c - y_c) * k))
            # (MEDIDO) la API pide los BORDES de lo que se ve, no margenes: sin franjas da {Top 0, Bottom 1080,
            # Left 0, Right 1920}; {Bottom 118, Right 0} dejaba la imagen vacia y el video salia NEGRO entero
            if arriba + abajo >= 8 and tl.SetOutputBlanking({"Top": arriba, "Bottom": alto - abajo, "Left": 0,
                                                             "Right": ancho}):
                log("  plantilla: franjas de cine como la referencia (%d px arriba, %d abajo)." % (arriba, abajo))
    except Exception as ex:
        log("  plantilla: no se pudieron poner las franjas (%s)" % ex)
    st = tl.GetStartFrame()
    # los clips del evento que hacen falta (ya estan en el media pool; si no, se importan)
    # (1.9.3, MEDIDO: el pool entero en cada plantilla, 3 s de GetClipProperty al rearmar) un recorrido por armado
    marca = (project.GetName(), getattr(rutas, "_armado_id", None))
    if marca[1] and _POR_RUTA.get("marca") == marca and _clips_vivos(_POR_RUTA.get("clips")):
        por_ruta = _POR_RUTA["clips"]
    else:
        por_ruta = {os.path.normcase(c.GetClipProperty("File Path") or ""): c for c in _clips(root)}
        _POR_RUTA.update(marca=marca, clips=por_ruta)
    faltan = [it.get("ruta") for it, _a, _b in elegidas if it.get("ruta") and os.path.normcase(it["ruta"]) not in por_ruta]
    if faltan:                                    # (mejora 2505) cada una en su carpeta: evento, momento y cámara
        grupos, vistos = {}, set()
        for it, _a, _b in elegidas:
            r_ = it.get("ruta")
            if r_ and r_ in faltan and r_ not in vistos:
                vistos.add(r_)
                dest = _carpeta_toma(mp, root, evento, it, "03 VIDEO")
                grupos.setdefault(dest.GetUniqueId(), (dest, []))[1].append(r_)
        for dest, lista in grupos.values():
            mp.SetCurrentFolder(dest)
            for c in mp.ImportMedia(sorted(lista)) or []:
                por_ruta[os.path.normcase(c.GetClipProperty("File Path") or "")] = c
    # (1.9.10) un clip del pool que DaVinci leyó de OTRO video con este nombre (otro evento) sale BOCA ABAJO en el
    # render: se relee antes de usarlo (rutas.clip_al_dia), una vez por armado
    frescos, releidos = _POR_RUTA.setdefault("frescos", set()), 0
    if _POR_RUTA.get("frescos_de") != marca:
        frescos.clear()
        _POR_RUTA["frescos_de"] = marca
    for it, _a, _b in elegidas:
        r_n = os.path.normcase(it.get("ruta") or "")
        if r_n and r_n not in frescos and r_n in por_ruta:
            frescos.add(r_n)
            releidos += bool(rutas.clip_al_dia(por_ruta[r_n], it["ruta"]))
            if it.get("hdr") == "HLG":             # (1-dic) video HDR del iPhone: entra convertido a Rec.709 (hdr.py)
                try:
                    import hdr
                    hdr.entrada(por_ruta[r_n], it)
                except Exception as ex:
                    log("  plantilla: no se pudo poner la conversión HDR (%s)" % ex)
    if releidos:
        log("  plantilla: %d clips del media pool eran de otro video con el mismo nombre: releídos." % releidos)
    # 1) las tomas, cada una en su hueco
    puestos, pos_f, a_estabilizar, n_lentos, n_centradas = [], 0, [], 0, 0
    n_rampas = 0
    extra_hueco = []                              # (30-nov) la 2.a parte de un speed ramp tambien es de su hueco
    calc_set = getattr(elegir_tomas, "calcados", None) or set()
    rampas_c = dict(getattr(calcar, "rampa", None) or {}) if calc_set else {}
    firmes, rampas_f = [None] * len(elegidas), dict(rampas_c)      # (las rampas de los calcados: con las de la referencia, que se suman aquí abajo, no)
    # (30-nov) el plano que no se calco (otra boda) lleva el speed ramp que midio la referencia (plantilla_ref.velocidades)
    vel_cc = getattr(calcar, "vel", None) or {}
    for k_r, ((it_r, _i, _d), h_r) in enumerate(zip(elegidas, info["planos"])):
        # y el calcado al que CLIP no le vio diferencia de velocidad (forma normal) pero la referencia si la tiene
        # medida por su movimiento (el CLIP de 5 cuadros casi no distingue una rampa de un plano normal)
        if h_r.get("rampa") and k_r not in rampas_c and k_r not in lentos and (it_r or {}).get("tipo") == "video" and \
                not _ya_lenta(it_r) and (round(float(h_r.get("ini", -1)), 2) not in calc_set or vel_cc.get(k_r) == 1.0):
            rampas_c[k_r] = float(h_r["rampa"])
    n_cerca = 0
    try:
        import vertical as _vt_c
        ps_cerca = _vt_c.protas(analisis.get("items") or [], tipo_evento)
    except Exception:
        ps_cerca = ()
    con_toma = []                                 # (clip, toma, segundo de origen, segundos de origen) para color y ruido
    fotos_en, clips_foto = dict(getattr(elegir_tomas, "fotos", None) or {}), {}
    derecha = _fotos_derechas_de(fotos_en, final, log)
    if fotos_en:                                  # (1.9.10) las fotos del evento que van en la plantilla
        try:
            hay_f = {os.path.normcase(derecha(f["ruta"])) for f in fotos_en.values()}
            falt_f = sorted(r for r in hay_f if r not in por_ruta)
            if falt_f:                            # (mejora 2505) en su carpeta: evento y momento
                grupos_f = {}
                for f in fotos_en.values():
                    r_f = derecha(f["ruta"])
                    if os.path.normcase(r_f) in falt_f:
                        dest_f = _carpeta_toma(mp, root, evento, f, "04 FOTOS")
                        lista_f = grupos_f.setdefault(dest_f.GetUniqueId(), (dest_f, []))[1]
                        if r_f not in lista_f:
                            lista_f.append(r_f)
                for dest_f, lista_f in grupos_f.values():
                    mp.SetCurrentFolder(dest_f)
                    for c_f in mp.ImportMedia(lista_f) or []:
                        por_ruta[os.path.normcase(c_f.GetClipProperty("File Path") or "")] = c_f
            clips_foto = {k_f: por_ruta.get(os.path.normcase(derecha(f["ruta"]))) for k_f, f in fotos_en.items()}
        except Exception as ex:
            log("  plantilla: no se pudieron traer las fotos (%s)" % ex)
    n_fotos, fotos_cabe = 0, []                    # (2959) fotos_cabe: los clips de las fotos, para darles su movimiento al final
    intro_c = None                                # (9-dic) la intro de composición elegida en «Ver más» (horizontal)
    try:
        intro_c = _recoger_clip(clips_ya, "intro", fps, log,
                                lambda: clip_de_la_intro(info, fotos_en, derecha, fps, log, *datos_c))
        if intro_c is not None:
            import overlays as _ov_i
            dir_i = _carpeta(mp, _carpeta(mp, root, "06 EFECTOS"), "OVERLAYS")
            intro_c["dir"], intro_c["clip"] = dir_i, _ov_i._clip(mp, dir_i, intro_c["hecho"]["video"])
            if intro_c["clip"] is None:
                intro_c = None
    except Exception as ex:
        intro_c = None
        log("  plantilla: la intro elegida no se pudo hacer (%s); van las fotos de siempre." % ex)
    final_c = None                                # (22-dic, mejora 2543) el final con fotos y el nombre
    try:
        final_c = _recoger_clip(clips_ya, "final", fps, log,
                                lambda: clip_del_final(info, fotos_en, derecha, fps, log, *datos_c))
        if final_c is not None:
            import overlays as _ov_f
            dir_f = _carpeta(mp, _carpeta(mp, root, "06 EFECTOS"), "OVERLAYS")
            final_c["clip"] = _ov_f._clip(mp, dir_f, final_c["hecho"]["video"])
            if final_c["clip"] is None:
                final_c = None
    except Exception as ex:
        final_c = None
        log("  plantilla: el final con fotos no se pudo hacer (%s); cierra la toma de la fiesta." % ex)
    if _mejora_n(2623):                           # la línea antes de ponerla, para la pantalla de trabajo
        try:
            import vista_previa
            sec_p, pos_p, rit_p = [], 0, info.get("ritmo") or {}
            for k_p, ((it_p, ini_p, _d_p), h_p) in enumerate(zip(elegidas, info["planos"])):
                fin_p, foto_p = int(round(float(h_p["fin"]) * fps)), fotos_en.get(k_p) if fotos_en else None
                sec_p.append((1, pos_p, {"item": foto_p or it_p, "ini": 0.0 if foto_p else ini_p, "dur_f": fin_p - pos_p,
                                         "vel": LENTO_VEL if k_p in lentos and not foto_p else 1.0,
                                         "_cap": cap_de[k_p] if k_p < len(cap_de) else None,
                                         "tipo": "foto" if foto_p else (it_p or {}).get("tipo")}))
                pos_p = fin_p
            ext_p = {"audio": _musica_del_plan(info, falta_musica)}
            if rit_p.get("golpes"):
                ext_p["ritmo"] = {"g": [round(float(x), 2) for x in rit_p.get("golpes") or []],
                                  "c": [round(float(x), 2) for x in rit_p.get("compases") or []]}
            vista_previa.anotar_plan(nombre, fps, 0, sec_p, log, ext_p)
        except Exception:
            pass
    # (26-dic, mejora 3120) sin temblor ni gelatina y con la persona quieta: la toma ya corregida, como archivo; la que no queda mejor va como se
    # grabó. (27-dic, mejora 3170) con el plan ya anunciado: la página enseña ESTE video mientras se le quita el temblor, y no el de antes
    _fase(nombre, "dejando firmes las tomas", log)
    try:
        import tomas_firmes
        carpeta_f = mp.GetCurrentFolder()
        firmes = tomas_firmes.de_plantilla(elegidas, info, lentos, rampas_f, fps, LENTO_VEL, log)
        if info.get("solo") == "dron":
            import video_dron
            firmes = video_dron.con_su_vuelo(info, elegidas, firmes, fps, log)
        tomas_firmes.importar(mp, evento, firmes, por_ruta, log)
        if carpeta_f is not None:
            mp.SetCurrentFolder(carpeta_f)
    except Exception as ex:
        if type(ex).__name__ == "Detenido":
            raise
        log("  plantilla: sin tomas firmes (%s)" % ex)
    _fase(nombre, "poniendo %d planos en la línea de DaVinci" % len(elegidas), log)
    for k, ((item, ini, dur), hueco) in enumerate(zip(elegidas, info["planos"])):
        if k < len(cap_de):                       # (8-dic) la página enciende el capítulo que se llena
            c_k = cap_de[k]
            cap_va[c_k] = cap_va.get(c_k, 0) + 1
            if c_k != cap_dicho[0] or cap_va[c_k] == cap_tot[c_k] or \
                    cap_va[c_k] - cap_dicho[1] >= max(1, cap_tot[c_k] // 4):
                cap_dicho[:] = [c_k, cap_va[c_k]]
                log("capitulo %d | %d/%d" % (c_k, cap_va[c_k], cap_tot[c_k]))
        if final_c is not None and k in final_c["sitios"]:
            largo_ff = int(round(float(hueco["fin"]) * fps)) - pos_f
            ini_c = max(0, pos_f - final_c["desde"])
            r_c = mp.AppendToTimeline([{"mediaPoolItem": final_c["clip"], "startFrame": ini_c,
                                        "endFrame": ini_c + largo_ff, "mediaType": 1, "trackIndex": PISTA_V,
                                        "recordFrame": st + pos_f}]) or []
            if r_c and r_c[0].GetDuration() >= largo_ff:
                if r_c[0].GetDuration() > largo_ff:
                    r_c[0].SetRightOffset((r_c[0].GetRightOffset() or 0) + r_c[0].GetDuration() - largo_ff)
                puestos.append((r_c[0], hueco))
                pos_f += largo_ff
                if not final_c.get("puesto"):
                    log("  plantilla: cierra con %d fotos y «%s» (%.1f s), que se funden a negro." % (
                        len(final_c["fotos"]), (final_c.get("texto") or ("sin nombre",))[0],
                        final_c["n"] / float(fps)))
                final_c["puesto"] = True
                continue
            if r_c:                                  # no llenó el hueco: fuera, y cierra la toma de siempre
                try:
                    tl.DeleteClips(r_c, False)
                except Exception:
                    pass
            log("  plantilla: el final con fotos no entró en el hueco %d; cierra la toma de la fiesta." % (k + 1))
            final_c["sitios"] = set()
        if intro_c is not None and k in intro_c["sitios"]:
            # (9-dic) el trozo del clip de la intro que toca en este hueco (la intro va seguida, en la pista de video:
            # el título y las luces quedan encima como siempre)
            largo_ff = int(round(float(hueco["fin"]) * fps)) - pos_f
            r_i = mp.AppendToTimeline([{"mediaPoolItem": intro_c["clip"], "startFrame": pos_f,
                                        "endFrame": pos_f + largo_ff, "mediaType": 1, "trackIndex": PISTA_V,
                                        "recordFrame": st + pos_f}]) or []
            if r_i and r_i[0].GetDuration() >= largo_ff:
                if r_i[0].GetDuration() > largo_ff:
                    r_i[0].SetRightOffset((r_i[0].GetRightOffset() or 0) + r_i[0].GetDuration() - largo_ff)
                puestos.append((r_i[0], hueco))
                n_fotos += 1
                pos_f += largo_ff
                intro_c["puesta"] = True
                continue
            if r_i:                                  # no llenó el hueco: fuera, y desde aquí las fotos de siempre
                try:
                    tl.DeleteClips(r_i, False)
                except Exception:
                    pass
            log("  plantilla: la intro elegida no entró en el hueco %d; siguen las fotos de siempre." % (k + 1))
            intro_c["sitios"] = set()
        if clips_foto.get(k) is not None:
            # una foto en la línea dura lo que dice DaVinci aunque se pida más: se pone seguida hasta llenar el hueco
            largo_ff = int(round(float(hueco["fin"]) * fps)) - pos_f
            hecho, primera = 0, None
            cabe_f = _mejora_n(2959) and ancho > alto       # su movimiento lo pone foto_cabe, sin cortar cabezas
            trozos_f = []
            while 2 <= largo_ff - hecho:
                r_f = mp.AppendToTimeline([{"mediaPoolItem": clips_foto[k], "startFrame": 0, "endFrame": largo_ff - hecho,
                                            "mediaType": 1, "trackIndex": PISTA_V, "recordFrame": st + pos_f + hecho}]) or []
                if not r_f or r_f[0].GetDuration() < 1:
                    break
                if r_f[0].GetDuration() > largo_ff - hecho:      # más larga que lo que falta: se recorta
                    r_f[0].SetRightOffset((r_f[0].GetRightOffset() or 0) + r_f[0].GetDuration() - (largo_ff - hecho))
                try:
                    if not r_f[0].SetProperties({"Scaling": resolve.SCALE_FILL}):
                        r_f[0].SetProperty("Scaling", resolve.SCALE_FILL)
                except Exception:
                    pass
                try:                                 # (5-dic, MEDIDO en BODA 1 y 4: «congelado 2,2 s» = la foto
                    #                                  quieta) zoom lento, como las fotos dentro de los tráilers
                    if not cabe_f:
                        r_f[0].SetProperty("DynamicZoomEnabled", True)
                        r_f[0].SetProperty("DynamicZoomEase", resolve.DYNAMIC_ZOOM_EASE_IN_AND_OUT)
                except Exception:
                    pass
                primera = primera or r_f[0]
                trozos_f.append((r_f[0], hecho))
                hecho += r_f[0].GetDuration()
            if primera is not None and hecho >= largo_ff - 1:
                if cabe_f:
                    fotos_cabe += [(x_, fotos_en[k], x_.GetDuration(), n_fotos, d_, hecho) for x_, d_ in trozos_f]
                puestos.append((primera, hueco))
                n_fotos += 1
                pos_f += largo_ff
                continue
            if hecho:                                # no llenó el hueco: fuera lo puesto y va la toma de video
                try:
                    tl.DeleteClips([x_ for x_ in tl.GetItemListInTrack("video", PISTA_V) or []
                                    if x_.GetStart() >= st + pos_f], False)
                except Exception:
                    pass
        c = por_ruta.get(os.path.normcase(item.get("ruta") or ""))
        largo_f = int(round(float(hueco["fin"]) * fps)) - pos_f
        if c is None or largo_f < 2:
            pos_f += max(0, largo_f)
            continue
        sfps = float(c.GetClipProperty("FPS") or fps)
        fr_rampa = rampas_c.get(k)
        if fr_rampa and largo_f >= 2 * fps * 0.4:
            # (30-nov, la persona: «tiene speed ramp en algunas tomas: mira tal cual como se hace») como la referencia:
            # velocidad normal hasta fr_rampa del hueco y luego camara lenta, sin corte en la toma (dos clips seguidos,
            # el segundo empieza donde acaba el primero; SetSpeed no hace curvas)
            d1 = int(round(largo_f * fr_rampa))
            d2 = largo_f - d1
            a1 = int(ini * sfps)
            b1 = a1 + int(round(d1 * sfps / fps))
            b2 = b1 + int(round(d2 * sfps / fps))
            cf, af, bf = tomas_firmes.usar(firmes[k], c, a1, b2, sfps) if firmes[k] else (c, a1, b2)
            mf = af + (b1 - a1 if cf is c else int(round((b1 - a1) / sfps * firmes[k]["fps"])))
            r1 = mp.AppendToTimeline([{"mediaPoolItem": cf, "startFrame": af, "endFrame": mf, "mediaType": 1,
                                       "trackIndex": PISTA_V, "recordFrame": st + pos_f}]) or []
            r2 = mp.AppendToTimeline([{"mediaPoolItem": cf, "startFrame": mf, "endFrame": bf, "mediaType": 1,
                                       "trackIndex": PISTA_V, "recordFrame": st + pos_f + d1}]) or [] if r1 else []
            if r1 and r2:
                for x_ in (r1[0], r2[0]):
                    try:
                        if not x_.SetProperties({"Scaling": resolve.SCALE_FILL}):
                            x_.SetProperty("Scaling", resolve.SCALE_FILL)
                        if _de_cabeza(item):
                            x_.SetProperty("RotationAngle", 180.0)
                    except Exception:
                        pass
                    if vt is None and cams[k]:                # (2608) la toma de pie, a la altura de la cara
                        _a_la_cara(x_, item, cams[k]["alto"], ancho, alto)
                puestos.append((r1[0], hueco))
                extra_hueco.append((r2[0], hueco))
                con_toma.append((r1[0], item, a1 / sfps, (b1 - a1) / sfps))
                con_toma.append((r2[0], item, b1 / sfps, (b2 - b1) / sfps * LENTO_VEL))
                if _poner_lento(resolve, r2[0], item, fps):
                    n_rampas += 1
                if est is not None and medidas[k] and not sin_estab:   # (30-nov) las dos partes, a su velocidad
                    a_estabilizar.append((r1[0], medidas[k], a1 / sfps, 1.0))
                    a_estabilizar.append((r2[0], medidas[k], b1 / sfps, LENTO_VEL))
                pos_f += largo_f
                continue
            for r_ in (r1, r2):                       # no entraron los dos: fuera y va como siempre
                if r_:
                    try:
                        tl.DeleteClips([r_[0]], False)
                    except Exception:
                        pass
        lento = k in lentos
        if lento:
            # (19-nov, probado) SetSpeed conserva el largo en la linea y usa menos fuente desde el inicio (con la
            # mitad de fuente quedaba medio hueco negro): se pone el hueco entero empezando donde se centra lo que se ve
            hueco_s = largo_f / fps
            a = int((ini + hueco_s * (1 - LENTO_VEL) / 2) * sfps)
            b = a + int(round(largo_f * sfps / fps))
        else:
            a = int(ini * sfps)
            # (18-nov, probado) endFrame NO entra: con «- 1» cada toma quedaba 1 cuadro corta y en cada corte habia un
            # cuadro negro (en los fundidos se veia oscuro)
            b = a + int(round(largo_f * sfps / fps))
        cf, af, bf = tomas_firmes.usar(firmes[k], c, a, b, sfps) if firmes[k] else (c, a, b)      # (3120) la ya corregida
        r = mp.AppendToTimeline([{"mediaPoolItem": cf, "startFrame": af, "endFrame": bf, "mediaType": 1,
                                  "trackIndex": PISTA_V, "recordFrame": st + pos_f}]) or []
        if r and cf is not c and int(r[0].GetDuration() or 0) < largo_f - 1:
            # (27-dic, VISTO en la Horizontal 2: medio segundo en NEGRO) DaVinci puso menos cuadros de los pedidos del archivo corregido: la toma original
            log("  plantilla: el plano %d, con su toma original (la corregida daba %d cuadros de %d)." % (k + 1, int(r[0].GetDuration() or 0), largo_f))
            tl.DeleteClips([r[0]], False)
            cf, af, bf = c, a, b
            r = mp.AppendToTimeline([{"mediaPoolItem": c, "startFrame": a, "endFrame": b, "mediaType": 1, "trackIndex": PISTA_V, "recordFrame": st + pos_f}]) or []
        if r:
            x, vel_d = r[0], 1.0
            puestos.append((x, hueco))
            if info.get("solo") == "dron":         # (mejora 2350, la persona: «no tomas quietas: agrégale una animación
                try:                              # de zoom in, etc.») cada plano del VIDEO DRON con su zoom animado
                    import video_dron
                    vel_d = video_dron.velocidad_de(info, k)
                    if vel_d != 1.0:                  # (2893) un paseo lento por el lugar, más rápido: que se sienta el vuelo
                        if x.SetSpeed({"Percentage": round(vel_d * 100.0, 2), "PitchCorrection": False,
                                       "StretchKeyframesToFit": False, "RippleTimeline": False}):
                            # a toda velocidad los cuadros se mezclan (como el barrido de una cámara); si no, tal cual
                            x.SetProperty("RetimeProcess", getattr(resolve, "RETIME_FRAME_BLEND", 2) if vel_d >= 1.8 and
                                          _mejora_n(2894) else getattr(resolve, "RETIME_NEAREST", 1))
                            if x.GetDuration() != largo_f:
                                log("  video de dron: el plano %d quedó de %d cuadros (hueco %d)." % (
                                    k + 1, x.GetDuration(), largo_f))
                        else:
                            vel_d = 1.0
                    pm_d = video_dron.movimiento(info, k, largo_f / fps)
                    if pm_d:
                        a_mover_ref.append((x, dict(pm_d, vel=vel_d)))
                except Exception as ex:
                    log("  video de dron: el plano %d, sin su movimiento (%s)." % (k + 1, ex))
            try:                                  # (19-nov) el dron horizontal llena el 9:16 (sin franjas negras)
                if not x.SetProperties({"Scaling": resolve.SCALE_FILL}):
                    x.SetProperty("Scaling", resolve.SCALE_FILL)
            except Exception:
                pass
            if _de_cabeza(item):                  # (1.8.7) se ve de cabeza (orientacion medida): se gira
                try:
                    x.SetProperty("RotationAngle", 180.0)
                except Exception:
                    pass
            if alto > ancho and item.get("tipo") == "dron" and item.get("horizontal", True) and \
                    _centrar_aereo(x, item, (a + b) / (2.0 * sfps), ancho, alto, (b - a) / sfps):
                n_centradas += 1
            # (30-nov) en lento se ve la MITAD de la fuente: el cuadro del medio (color, ruido) es el de esa mitad
            con_toma.append((x, item, a / sfps, (b - a) / sfps * (LENTO_VEL if lento else 1.0)))
            zs = 1.0 if cf is c else float(firmes[k]["zoom"])      # lo que acerca el estabilizador (la franja se mide sin el)
            if lento and _poner_lento(resolve, x, item, fps):
                n_lentos += 1
                if x.GetDuration() != largo_f:          # el hueco exacto: ni se come el siguiente ni deja negro
                    log("  plantilla: plano lento %d quedó de %d cuadros (hueco %d)." % (k + 1, x.GetDuration(), largo_f))
                # (30-nov, la persona: «mejora la estabilidad») el lento tambien, a su velocidad (antes iba sin
                # estabilizar: justo los planos largos y emotivos)
                if est is not None and medidas[k] and not sin_estab:
                    a_estabilizar.append((x, medidas[k], a / sfps, LENTO_VEL))
            elif info.get("solo") == "dron" and video_dron.entra_en(info) is not None and k <= 3:
                pass                              # (2894) el vuelo de entrada, de corrido: sin el acercón del estabilizador
            elif est is not None and medidas[k] and not sin_estab:
                # (15-dic) desde el cuadro donde empieza el clip (int() lo deja hasta 1 cuadro antes de «ini»): con la
                # corrección corrida un cuadro, el temblor rápido no se quita
                a_estabilizar.append((x, medidas[k], a / sfps, vel_d))
                zs = float(medidas[k].get("zoom") or 1.0)
            cam = cams[k] if vt is not None else None
            if vt is None and cams[k]:            # (2608) línea horizontal: la toma de pie, a la altura de la cara
                _a_la_cara(x, item, cams[k]["alto"], ancho, alto, zs)
            if cam:                               # (1.9.1) la toma horizontal: la franja de lo importante
                fr = vt.franja(float(item.get("ancho") or 1920), float(item.get("alto") or 1080), ancho, alto)
                if "fija" in cam:
                    try:
                        x.SetProperty("Pan", vt.pan_para(cam["fija"], float(item.get("ancho") or 1920),
                                                         float(item.get("alto") or 1080), ancho, alto, 1.0, zs))
                    except Exception:
                        pass
                else:                             # se mueve: va en Fusion, detras del estabilizador (3b)
                    a_mover.append((x, cam, a / sfps, zs, fr))
            elif hueco.get("plano") and not lento and alto > ancho and \
                    round(float(hueco.get("ini", -1)), 2) not in (getattr(elegir_tomas, "calcados", None) or set()):
                # (1.9.10) la toma vertical, tan cerca como la referencia (30-nov: no en un plano calcado: ya es ese)
                cerca = _acercar(x, item, a / sfps, (b - a) / sfps, hueco["plano"], ancho, alto, zs, ps_cerca,
                                 tipo_evento) > 1.0
                n_cerca += cerca
                # (5-dic) la toma vertical quieta donde la referencia se mueve: el mismo movimiento (MOV_REF)
                pm = plan_movimiento(item, ini, hueco) if MOV_REF and not cerca and \
                    not item.get("horizontal", True) and item.get("tipo") != "foto" else None
                if pm:
                    a_mover_ref.append((x, pm))
            elif alto < ancho and not lento and _de_todo(tipo_evento) and MOV_REF and item.get("tipo") == "video" and \
                    item.get("horizontal", True):
                # (24-dic) «su cámara»: en un «Otro» acostado, la toma quieta también se mueve como su plano de la referencia
                # (en una vertical ya lo hacía; en horizontal, el mismo Transform que el VIDEO DRON)
                pm = plan_movimiento(item, ini, hueco, False)
                if pm:
                    a_mover_ref.append((x, pm))
        pos_f += largo_f
    n_huecos = len(info.get("planos") or [])
    if n_huecos >= 3 and len(puestos) < 0.5 * n_huecos:
        # (5-dic, VISTO en BODA 4: «lista: 1 planos», 0 de 1 fotos, y se renderizó casi vacía) DaVinci no aceptó las
        # tomas en la línea: se arma otra vez (motor lo reintenta con conexión nueva)
        raise RuntimeError("DaVinci no puso los planos (%d de %d)" % (len(puestos), n_huecos))
    if rampas_c:
        log("  plantilla: %d de %d speed ramps como la referencia (normal y luego cámara lenta)." % (n_rampas, len(rampas_c)))
    if fotos_en:
        log("  plantilla: %d de %d fotos puestas." % (n_fotos, len(fotos_en)))
    if n_cerca:
        log("  plantilla: %d toma%s acercada%s a la persona, como el plano de la referencia." % (
            n_cerca, "" if n_cerca == 1 else "s", "" if n_cerca == 1 else "s"))
    # 2) el final con logo: la foto / el plano del final de siempre
    final_f = int(round(float(info.get("dur") or 0) * fps)) - pos_f
    final_desde = pos_f if (final_f > fps and final is not None) else None
    if final_f > fps and final is not None:
        r_fin = (final.get("item") or {}).get("ruta") or ""
        if r_fin and (final.get("item") or {}).get("tipo") == "foto":
            r_fin = derecha(r_fin)                 # (30-nov) la foto final de lado, derecha
        c = por_ruta.get(os.path.normcase(r_fin))
        if c is None and r_fin:
            r_imp = mp.ImportMedia([r_fin]) or []
            c = r_imp[0] if r_imp else None
        if c is not None:
            es_foto = (final.get("item") or {}).get("tipo") == "foto"
            if es_foto:
                # (visto) una foto en la linea dura lo que dice DaVinci (~1,5 s) aunque se pida mas: se pone seguida
                # hasta llenar el final (es la misma imagen: no se ve el corte)
                hecho, primero = 0, None
                while hecho < final_f:
                    r = mp.AppendToTimeline([{"mediaPoolItem": c, "startFrame": 0, "endFrame": final_f - hecho,
                                              "mediaType": 1, "trackIndex": PISTA_V,
                                              "recordFrame": st + pos_f + hecho}]) or []
                    if not r or r[0].GetDuration() < 1:
                        break
                    try:                           # (2-dic, VISTO: la foto 3:2 salía con barras negras a los lados)
                        if not r[0].SetProperties({"Scaling": resolve.SCALE_FILL}):
                            r[0].SetProperty("Scaling", resolve.SCALE_FILL)
                    except Exception:
                        pass
                    primero = primero or r[0]
                    if _mejora_n(2959) and ancho > alto:
                        fotos_cabe.append((r[0], final["item"], r[0].GetDuration(), n_fotos, hecho, max(final_f, hecho + r[0].GetDuration())))
                    hecho += r[0].GetDuration()
                    puestos.append((r[0], {"entra": "fundido" if r[0] is primero else "corte"}))
            else:
                sfps = float(c.GetClipProperty("FPS") or fps)
                a = int(float(final.get("ini") or 0) * sfps)
                r = mp.AppendToTimeline([{"mediaPoolItem": c, "startFrame": a, "endFrame": a + int(final_f * sfps / fps),
                                          "mediaType": 1, "trackIndex": PISTA_V, "recordFrame": st + pos_f}]) or []
                if r:
                    puestos.append((r[0], {"entra": "fundido"}))
    # 3) la musica de la plantilla, entera; (2-dic) si se corta antes que el video, hasta ahí y siguen canciones
    musica = _musica_de(info)
    if not (os.path.exists(musica) and os.path.getsize(musica) >= 1000):      # (1.8.0) que no salga muda sin avisar
        log("Aviso: la plantilla «%s» no tiene su música: el video sale sin canción." % info.get("nombre", ""))
    else:
        try:
            _poner_musica(mp, tl, root, info, falta_musica, st, fps, log)
        except Exception as ex:
            log("Aviso: plantilla «%s»: la música no se pudo completar (%s)." % (info.get("nombre", ""), ex))
    if fotos_cabe:                                # (25-dic, mejora 2959) sin dejar a nadie sin cabeza: foto_cabe
        try:
            import foto_cabe
            foto_cabe.medir([f_[1] for f_ in fotos_cabe], log)
            try:                                  # la de pie entra entera, con los lados llenos (si DaVinci trae ese efecto)
                lados = g["_efecto_relleno"]()
            except Exception:
                lados = None
            r_fc = foto_cabe.poner(fotos_cabe, fps, resolve, mp, tl, lados, log)
            log("  plantilla: %d foto%s con su movimiento sin cortar cabezas%s." % (
                r_fc["movidas"], "" if r_fc["movidas"] == 1 else "s", "; %d quietas" % r_fc["quietas"] if r_fc["quietas"] else ""))
        except Exception as ex:
            log("Aviso: las fotos de la plantilla quedan sin movimiento (%s)" % ex)
    # 3b) estabilizador propio (ANTES del primer render del clip: DaVinci reusa lo ya renderizado)
    n_est = 0
    # (5-dic, MEDIDO: DaVinci se CAÍA al hacer suyo el comp del estabilizador —export/import—: en el armado real de las
    # 07:38 en BODA 12 y en 4 de 5 pruebas de BODA 14, siempre justo tras «Cut page playhead should not be in sub
    # frame!»: el visor de la línea dibuja el clip mientras se le cambia el comp) los pasos de Fusion se hacen en la
    # página Media, sin visor de la línea, y se vuelve a Edición
    sin_visor = FUSION_SIN_VISOR and bool(a_estabilizar or a_mover or a_mover_ref)
    if sin_visor:
        try:
            resolve.OpenPage("media")
        except Exception:
            sin_visor = False
    for x, c, ini, vel_e in a_estabilizar:
        try:
            if est.aplicar(x, c, fps, ini, vel=vel_e, log=log):
                n_est += 1
        except Exception:
            pass
    n_mov = 0                                     # (1.9.1) la franja 9:16 que sigue a la persona, despues
    for x, cam, ini, zs, fr in a_mover:
        try:
            vel = est.velocidad(x) if est is not None else 1.0
            if vt.aplicar_camino(x, cam, fps, ini, vel, zs, 1.0, fr, log):
                # (5-dic) lo armado por script en un comp no llega al render hasta exportarlo e importarlo
                # (estabilizar._hacer_suyo, MEDIDO en 1.9.28); el camino se ponía DESPUÉS del estabilizador y se perdía
                import estabilizar as _est_h
                n_mov += bool(_est_h._hacer_suyo(x, log))
        except Exception:
            pass
    if a_mover:
        log("  plantilla: %d de %d tomas siguen a la persona en el 9:16." % (n_mov, len(a_mover)))
    n_ref = 0
    for x, pm in a_mover_ref:
        try:
            n_ref += bool(aplicar_movimiento(x, pm, log, fps))
        except Exception:
            pass
    if a_mover_ref and info.get("solo") == "dron":
        log("  video de dron: %d de %d planos con su zoom animado." % (n_ref, len(a_mover_ref)))
    elif a_mover_ref:
        log("  plantilla: %d de %d tomas quietas con el movimiento de cámara de la referencia." % (n_ref, len(a_mover_ref)))
    if sin_visor:
        try:
            resolve.OpenPage("edit")
        except Exception:
            pass
    # 3c) el titulo con los nombres al inicio (encima de todo; los brillos de overlays lo buscan por su nombre)
    titulo = ""
    t_tit = TITULO_INI_S
    n_cap = 0                                     # captions de la referencia puestos
    try:
        p1, p2 = _textos(g, tipo_evento, nombre_xv, frase, analisis)
        try:                                      # (2-dic) los títulos del pack con el nombre, la fecha y la frase
            perfil_p = g["cargar_perfil"](tipo_evento) or {}
            g["DATOS_PACK"].update(nombres=nombre_xv or p1 or "", fecha=str(analisis.get("fecha") or "")[:10] or None,
                                   lugar="", subtitulo=(perfil_p.get("frase") or "").replace("{nombre}",
                                                                                             nombre_xv).strip())
        except Exception:
            pass
        # (30-nov) donde la referencia tiene texto de edicion (plantilla_ref.textos_de_la_referencia), ahi va el titulo
        grupos_t = []
        # el titulo es el texto que mas veces aparece (los nombres); los demas pueden ser letreros que la IA leyo
        from collections import Counter as _C
        import edicion_ref as _er                 # (5-dic) «ZoomCut», «CapCut»: nombres de efectos, no títulos
        cuenta_t = _C(str(p_.get("titulo")).strip().lower() for p_ in info.get("planos") or []
                      if p_.get("titulo") and not _er.es_basura(p_.get("titulo")))
        el_titulo = cuenta_t.most_common(1)[0][0] if cuenta_t else None
        for pl_t in info.get("planos") or []:
            if not pl_t.get("titulo") or str(pl_t["titulo"]).strip().lower() != el_titulo:
                continue
            a_t, b_t = float(pl_t["ini"]), float(pl_t["ini"]) + float(pl_t["dur"])
            if grupos_t and a_t - grupos_t[-1][1] < 0.1:
                grupos_t[-1][1] = b_t
            else:
                grupos_t.append([a_t, b_t, pl_t["titulo"]])
        calc_t = getattr(elegir_tomas, "calcados", None) or set()
        if grupos_t and not nombre_xv and len(calc_t) >= 0.5 * len(info.get("planos") or []):
            p1 = grupos_t[0][2]                   # la referencia es de ESTE evento: su texto tal cual
        # (1-dic, 1.9.29, la persona: «analiza los captions y las transiciones para replicarlas igual») con sus
        # captions medidos línea por línea (edicion_ref): ELLOS, en su sitio, su color, su franja, su letra y su tiempo,
        # en vez del título del programa; si una línea es un nombre, va el del evento
        de_otro = _de_todo(tipo_evento)
        if de_otro and info.get("captions"):
            # (24-dic) los textos de una referencia cualquiera son de quien la hizo (su marca, su nombre): no se copian. Donde
            # ella pone su nombre va el de la persona, si lo escribió
            suyos = [c_ for c_ in info["captions"] if c_.get("nombre")] if nombre_xv else []
            log("  plantilla: los textos de la referencia no se copian%s." % (
                "; tu nombre va donde ella pone el suyo" if suyos else ""))
            info = dict(info, captions=suyos)
        if info.get("captions") and con_texto:
            import edicion_ref
            efe_c = _carpeta(mp, root, "06 EFECTOS")
            st_c = tl.GetStartFrame()

            def vistas_en(a_c, b_c):
                vistas = set()
                for x_c, it_c, a0_c, d0_c in con_toma:
                    try:
                        xs = (x_c.GetStart() - st_c) / float(fps)
                        xe = xs + x_c.GetDuration() / float(fps)
                    except Exception:
                        continue
                    if xs < b_c and xe > a_c:
                        vistas |= g["claves_pieza"]({"item": it_c, "tipo": it_c.get("tipo"), "ini": a0_c,
                                                     "dur_f": d0_c * fps}, fps)
                return vistas

            et_c = None
            if _mejora_n(2790):
                try:
                    import escena_texto as et_c
                    et_c.poner_tomas(analisis.get("items"))
                except Exception:
                    et_c = None

            def va_c(texto_c, a_c, b_c):
                """(23-dic, mejora 2790) ¿La línea va con lo que se ve debajo?"""
                planos_c = [(int(x_c.GetStart() - st_c), int(x_c.GetStart() - st_c + x_c.GetDuration()),
                             {"item": it_c, "ini": a0_c, "vel": d0_c * fps / float(max(1, x_c.GetDuration()))}, False)
                            for x_c, it_c, a0_c, d0_c in con_toma]
                ves = et_c.debajo(planos_c, int(a_c * fps), int(b_c * fps), fps)
                return not ves or et_c.va(texto_c, ves, et_c.una_escena(ves)[1])

            def encaja(texto_c, a_c, b_c):
                """(1.9.41) «Mi primer vals» de la referencia solo si debajo, en ESTE evento, se ve el vals."""
                try:
                    if et_c is not None and not va_c(texto_c, a_c, b_c):
                        return False
                except Exception:
                    pass
                return g["frase_para"]([texto_c], set(), vistas_en(a_c, b_c)) is not None
            frases_ev = (g["cargar_perfil"](tipo_evento) or {}).get("frases") or {}
            usadas_ev = set()

            def frase_de(cap_f):
                """(5-dic, «mensajes bonitos dependiendo de la ocasión») la frase del evento para una línea que no cuadra:
                la del momento de ese plano, que vaya con lo que se ve, del largo más parecido a la original."""
                a_c, b_c = float(cap_f["ini"]), float(cap_f["fin"])
                mid = (a_c + b_c) / 2.0
                mom = next((p_.get("momento") for p_ in info.get("planos") or []
                            if float(p_["ini"]) <= mid < float(p_["ini"]) + float(p_["dur"])), None)
                lista = frases_ev.get(mom) or [f_ for v_ in frases_ev.values() for f_ in v_]
                largo = len(str(cap_f.get("texto") or ""))
                lista = sorted(lista, key=lambda f_: abs(len(f_) - largo))
                try:
                    if et_c is not None:
                        lista = [f_ for f_ in lista if va_c(f_, a_c, b_c)]
                except Exception:
                    pass
                f_ = g["frase_para"](lista, usadas_ev, vistas_en(a_c, b_c)) if "frase_para" in g else \
                    next((x_ for x_ in lista if x_ not in usadas_ev), None)
                if f_:
                    usadas_ev.add(f_)
                return f_
            # (2-dic, «pule los captions; aprovecha los plugins de mWedding») el bloque del nombre (el nombre y lo que lo
            # acompaña) con el título del pack, con su velo: nada de recortes de la referencia sobre el nombre nuevo
            png_n = g["png_texto"](mp, root, bool(info.get("vertical", True))) if _hay_pack() else None

            def poner_nombre(ini_n, dur_n, pt_n):
                if png_n is None:
                    return False
                return bool(g["nuevo_texto"](tl, mp, png_n, pt_n, ini_n, dur_n, "TEXTO NOMBRE XV",
                                             nombre_xv or p1 or "", p2 if nombre_xv else "", False, fps))
            # (5-dic, la persona: «los captions verticales no están bien… como la referencia») el nombre va con la
            # letra, el tamaño, las mayúsculas, el aire y el sitio del de la referencia (png_linea), ya no con el
            # título del pack («Luis & Lesbia» + «2026» + «NUESTRA HISTORIA DE AMOR» encima de todas)
            n_cap = edicion_ref.poner_captions(tl, mp, _carpeta(mp, efe_c, "CAPTIONS"), info, fps,
                                               nombre_xv or p1 or "", log,
                                               encaja=encaja if "frase_para" in g else None,
                                               nombre_real=bool(nombre_xv), poner_nombre=None,
                                               frase_de=frase_de if frases_ev else None, tipo_evento=tipo_evento)
            if n_cap:
                titulo = "captions de la referencia (%d líneas)" % n_cap
                p1 = ""                            # el título del programa ya no va
        # (5-dic) con sus textos revisados a mano y ninguno puesto, tampoco: lo que la IA leyó en los planos eran
        # letreros, bordados o la marca de CapCut (BODA 9, 14, 1)
        if p1 and con_texto and not n_cap and (not grupos_t or info.get("captions_a_mano")):
            # (5-dic, VISTO en BODA 11: la referencia no trae ni un texto y salía «Luis & Lesbia» encima) sin texto en
            # la referencia no se inventa un título («Poner captions» es aparte: captions_propios)
            log("  plantilla: la referencia no trae texto: sin título encima (como ella).")
            p1 = ""
        if p1 and con_texto:
            tl.AddTrack("video")
            pt = tl.GetTrackCount("video")
            tl.SetTrackName("video", pt, "TEXTOS")
            png = g["png_texto"](mp, root, bool(info.get("vertical", True)))
            total_s = float(info.get("dur") or 0)
            d = int(min(TITULO_MAX_S, max(2.0, total_s * TITULO_PARTE)) * fps)
            if grupos_t:
                t_tit = grupos_t[0][0]
                d = max(int(1.5 * fps), int((grupos_t[0][1] - grupos_t[0][0]) * fps))
            if png is not None and g["nuevo_texto"](tl, mp, png, pt, int(t_tit * fps), d, "TEXTO NOMBRE XV",
                                                      p1, "", False, fps):     # solo los nombres
                titulo = p1
                for a_t, b_t, _tx in grupos_t[1:3]:   # y las otras veces que la referencia lo vuelve a poner
                    try:
                        g["nuevo_texto"](tl, mp, png, pt, int(a_t * fps), max(int(1.5 * fps), int((b_t - a_t) * fps)),
                                         "TEXTO NOMBRE XV", p1, "", False, fps)
                    except Exception:
                        pass
                # (1.9.10, VISTO en la hoja de contacto: una MANCHA GRIS detrás de «Nuestra boda» mientras se escribe,
                # sobre una pared blanca) el velo elíptico oscuro del título sale entero antes que las letras; en la
                # plantilla va mucho más suave: la lectura la dan el halo y la sombra de la propia letra
                try:
                    for it_ in tl.GetItemListInTrack("video", pt) or []:
                        comp_t = it_.GetFusionCompByIndex(1)
                        velo_t = comp_t.FindTool("Velo") if comp_t else None
                        if velo_t is not None:       # (VISTO en DaVinci) la mancha era el velo elíptico, no el halo
                            velo_t.SetInput("TopLeftAlpha", VELO_TITULO_PLANTILLA)
                except Exception:
                    pass
                y = _franja_sin_caras(elegidas, info, lentos, t_tit, t_tit + d / fps, log,
                                      {k: vt.centro_medio(c) for k, c in enumerate(cams) if c} if vt else None)
                if y is not None and abs(y - 0.5) > 0.01:
                    for it_ in tl.GetItemListInTrack("video", pt) or []:
                        _mover_titulo(it_, y)
    except Exception as ex:
        log("  plantilla: sin título de nombres (%s)" % ex)
    # 4) como cambia de plano
    fundidos = destellos = negros = 0
    cortes_destello = []
    cortes_suaves = []                            # (5-dic) donde funde: ahí va el whoosh suave (banco_sfx.reel)
    for it, hueco in puestos[1:]:
        entra = hueco.get("entra")
        if entra in ("fundido", "negro") and con_fundidos:
            cortes_suaves.append(it.GetStart() - st)
        if entra == "fundido" and con_fundidos:   # (19-nov) apagado en Material: corte seco
            # (1.9.6) lo que dura el fundido en la referencia («trans», s); si no cabe en el material, el de siempre
            largo = int(round(float(hueco.get("trans") or 0) * fps)) or FUNDIDO_F
            hecho = con_pack = False
            # (1.9.39) como pasa la referencia de una toma a otra -> la transicion del pack: con luz = Brighten, por
            # gris = Desaturation (plantilla_ref._gris_en), el resto = Blur
            rol = "luz" if hueco.get("luz") else ("desaturar" if hueco.get("gris") else "suave")
            if _hay_pack():
                largo = _largo_pack(it, largo, fps)
            for dur_t in dict.fromkeys((largo, max(FUNDIDO_F, largo // 2), FUNDIDO_F)):
                if _transicion_pack(it, rol, dur_t):
                    fundidos += 1
                    hecho = con_pack = True
                    break
                if rol != "suave" and _transicion_pack(it, "suave", dur_t):
                    fundidos += 1
                    hecho, rol = True, "suave"
                    break
                if _hay_pack():                        # (1.9.39) con el pack, nunca la generica
                    continue
                for al in ("center", "right", "left"):
                    try:
                        if it.AddTransition({"type": "Cross Dissolve", "category": "simple", "position": "start",
                                             "alignment": al, "duration": dur_t}):
                            fundidos += 1
                            hecho = True
                            break
                    except Exception:
                        pass
                if hecho:
                    break
            if hueco.get("luz") and con_destellos and not (con_pack and rol == "luz"):
                cortes_destello.append(it.GetStart() - st)   # (1.9.6) la luz entra DURANTE el fundido (con el pack,
                #                                              la lleva su Brighten: no dos luces)
        elif entra == "negro" and con_fundidos:
            # (1.9.10, la persona: «las plantillas aún no se acoplan a los cortes») la referencia baja a NEGRO y abre la
            # toma nueva: «Dip To Color Dissolve» (PROBADO en DaVinci: negro en el corte), con lo que tarda en apagarse
            # («sale») más lo que tarda en abrir («trans»); si el material no da para tanto, más corto
            largo = int(round((float(hueco.get("sale") or 0) + float(hueco.get("trans") or 0)) * fps)) or FUNDIDO_F
            hecho = False
            if _hay_pack():
                largo = _largo_pack(it, largo, fps)
            # (2-dic, la persona: «que no exista ningún cuadro negro») donde la referencia baja a negro, un fundido
            # entre las dos tomas (con el pack, su Blur), sin pasar por negro
            for dur_t in dict.fromkeys((largo, max(6, largo // 2), 6)):
                if _transicion_pack(it, "suave", dur_t):
                    negros += 1
                    hecho = True
                    break
                if _hay_pack():                        # (1.9.39) con el pack, nunca la generica
                    continue
                for al in ("center", "right", "left"):
                    try:
                        if it.AddTransition({"type": "Cross Dissolve", "category": "simple", "position": "start",
                                             "alignment": al, "duration": dur_t}):
                            negros += 1
                            hecho = True
                            break
                    except Exception:
                        pass
                if hecho:
                    break
        elif entra == "destello" and con_destellos:     # apagado en Material: corte seco
            if _hay_pack():
                # (1.9.39) el destello del corte: en VERTICAL, un quemado de pelicula del pack de overlays de la persona
                # (overlays.poner_pack); en horizontal, el Brighten de mWedding
                if info.get("vertical", True) and _overlays_verticales():
                    cortes_destello.append(it.GetStart() - st)
                elif _transicion_pack(it, "luz", _largo_pack(it, int(round(float(hueco.get("trans") or 0.3) * fps)),
                                                             fps)):
                    destellos += 1
                continue
            cortes_destello.append(it.GetStart() - st)
    if SFX_REEL and cortes_suaves:
        try:                                         # (5-dic, «mejora los SFX, están muy simples»)
            import banco_sfx
            if banco_sfx.hay():
                efe_s = _carpeta(mp, root, "06 EFECTOS")
                banco_sfx.reel(tl, mp, _carpeta(mp, efe_s, "SFX BANCO"), fps, cortes_suaves,
                               _musica_de(info), log=log)
        except Exception as ex:
            log("  plantilla: sin whoosh en los fundidos (%s)" % ex)
    try:
        _entrada_y_final(tl, mp, root, g, info, fps, st, final_desde, con_texto, nombre_xv, frase, tipo_evento, analisis,
                         log)
    except Exception as ex:
        log("  plantilla: sin fundidos de entrada y salida (%s)" % ex)
    if con_captions and not n_cap:                   # (2-dic) «Poner captions»: la plantilla no trae los suyos
        _fase(nombre, "poniendo los títulos y textos", log)
        try:
            captions_propios(tl, mp, root, g, info, fps, con_toma, tipo_evento, log,
                             ya_ocupado=[(0, intro_c["bordes"][-1])] if intro_c and intro_c.get("texto") else (),
                             tomas=analisis.get("items") or ())
        except Exception as ex:
            log("  plantilla: sin captions del programa (%s)" % ex)
    info.pop("_graficos", None)
    if info.get("automatico") and info.get("solo") in (None, "", "vertical") and any(_mejora_n(n_g) for n_g in (3107, 3108, 3160, 3161, 3162)) and \
            os.environ.get("TRAILER_EDITOR", "").strip().lower() != "propio":
        try:                                         # (27-dic, mejoras 3107 y 3108) el marco que se dibuja y las tres imágenes a la vez
            import sys
            import graficos_mov
            info["_graficos"] = graficos_mov.de_plantilla(sys.modules[__name__], tl, mp, root, info, fps, con_toma, tipo_evento, analisis.get("items") or [], log,
                                                          nombre_xv or "")
        except Exception as ex:
            log("  plantilla: sin gráficos en movimiento (%s)" % ex)
    if con_destellos and not _hay_pack():            # (1.9.10) los destellos que la referencia tiene DENTRO de una toma
        #                                              (1.9.39: con el pack, ni overlays ni flashes viejos)
        for s_d in info.get("destellos") or []:
            cortes_destello.append(int(round(float(s_d) * fps)))
        # (1-dic, 1.9.29) los BLANCOS como flash blanco (edicion_ref.medir_destellos); los demás, la luz de siempre
        try:
            import edicion_ref
            efe_f = _carpeta(mp, root, "06 EFECTOS")
            blancos = edicion_ref.poner_flashes(tl, mp, _carpeta(mp, efe_f, "CAPTIONS"), info, fps, log)
            if blancos:
                cortes_destello = [c for c in cortes_destello
                                   if all(abs(c - int(round(b_ * fps))) > int(0.4 * fps) for b_ in blancos)]
        except Exception as ex:
            log("  plantilla: flashes blancos no puestos (%s)" % ex)
    # (19-nov, la persona: «satura mucho en el inicio... solo un caption elegante, sin tanto brillo») el titulo va
    # SIN brillos y ningun destello lo tapa
    if titulo and not titulo.startswith("captions de la referencia"):   # (1.9.29) con captions: los destellos, como ella
        fin_titulo = int((t_tit + TITULO_MAX_S) * fps) + int(0.5 * fps)
        # (30-nov) el titulo ya no va siempre al empezar: solo se quitan los destellos que caen ENCIMA de el
        cortes_destello = [c for c in cortes_destello if c > fin_titulo or c < int(t_tit * fps) - int(0.3 * fps)]
        for it_ in tl.GetItemListInTrack("video", tl.GetTrackCount("video")) or []:
            if (it_.GetName() or "").upper().startswith("TEXTO NOMBRE"):
                it_.SetName("TEXTO PLANTILLA")          # overlays.poner busca «TEXTO NOMBRE» para los brillos
    if cortes_destello:
        try:
            import overlays
            efe = _carpeta(mp, root, "06 EFECTOS")
            dir_ov = _carpeta(mp, efe, "OVERLAYS")
            # (1.9.6) la referencia con luz en los fundidos («denis y iris»): luz calida que cruza, no la raya de lente
            calido = any(p.get("luz") for p in info.get("planos") or [])
            # (1-dic, 1.9.29, «pule más el análisis de los cortes»; MEDIDO en la XV 1: sus destellos duran 0,1-0,3 s y
            # la luz puesta duraba 1,2 s) cada uno con lo que dura en la referencia (x2,5: sube y baja) y su fuerza
            medidos = [d for d in info.get("destellos_color") or [] if d.get("color") != "blanco"]
            largos, fuerzas = {}, {}
            for c in cortes_destello:
                m_d = min(medidos, key=lambda d: abs(float(d["t"]) * fps - c), default=None)
                if m_d is not None and abs(float(m_d["t"]) * fps - c) < 0.35 * fps:
                    largos[c] = max(5, int(round(float(m_d["dur"]) * 2.5 * fps)))
                    fuerzas[c] = float(m_d.get("fuerza") or 0)
            destellos = sum(1 for e, _s in overlays.poner(resolve, tl, mp, dir_ov, fps, tipo_evento, info.get("vertical", True),
                                           cortes_destello, log, calido=calido, largos=largos or None) if e == "DESTELLO")
            # (19-nov, la persona: «sin tanto brillo») los destellos de la plantilla, mas suaves que en las versiones
            for v in range(1, tl.GetTrackCount("video") + 1):
                if (tl.GetTrackName("video", v) or "").strip().upper() == overlays.PISTA:
                    for it_ in tl.GetItemListInTrack("video", v) or []:
                        try:
                            # (30-nov) calcada la referencia, su luz va mas suave: MEDIDO con 90 %, los planos con
                            # destello salian 5,2 mas claros y mas amarillos que la referencia (los demas, 1,4)
                            calc_o = len(getattr(elegir_tomas, "calcados", None) or ()) >= \
                                0.5 * len(info.get("planos") or [])
                            op = (DESTELLO_CALCADO_OPACIDAD if calc_o else
                                  DESTELLO_CALIDO_OPACIDAD if calido else DESTELLO_OPACIDAD)
                            if fuerzas:                  # (1.9.29) con la fuerza medida de SU destello
                                medio = (it_.GetStart() + it_.GetEnd()) / 2.0 - st
                                c_d = min(fuerzas, key=lambda c: abs(c - medio))
                                if abs(c_d - medio) < 0.5 * fps and fuerzas[c_d] > 0:
                                    op = max(35.0, min(100.0, 30.0 + fuerzas[c_d] * 220.0))
                            it_.SetProperty("Opacity", op)
                        except Exception:
                            pass
        except Exception as ex:
            log("  plantilla: no se pudieron poner los destellos (%s)" % ex)
    if intro_c is not None and intro_c.get("puesta"):     # (9-dic) la intro de composición: su destello y su sonido
        try:
            import intro_fotos as _if_i
            _if_i.poner_destello(resolve, tl, mp, intro_c["dir"], intro_c["hecho"], intro_c["bordes"][-1])
            # (16-dic, mejora 2322) el sonido de la intro, a la altura de la canción mientras dura (no a 0 dB)
            vol_s = _if_i.volumen_sfx(intro_c["hecho"], _musica_de(info),
                                      intro_c["bordes"][-1] / float(fps))
            con_s = _if_i.poner_sfx(tl, mp, intro_c["dir"], intro_c["hecho"], 0, fps, volumen=vol_s)
            log("  plantilla: intro «%s» hecha con las %d fotos%s." % (
                _if_i.nombre(intro_c["hecho"]["clave"]), len(intro_c["bordes"]) - 1,
                (" y su sonido (%+.1f dB, a la altura de la canción)" % vol_s if vol_s is not None else " y su sonido")
                if con_s else ""))
        except Exception as ex:
            log("  plantilla: el destello o el sonido de la intro no entraron (%s)" % ex)
    # 5a) (19-nov, la persona: «aplica reducción de ruido y mejorar el color de la toma... sin saturación, reglas de
    # que no sature o exponga demasiado») lo mismo que las versiones: el ruido medido de cada toma con su nivel y el
    # CDL por plano de build_trailers.cdl_para (exposicion hacia la luz de su momento con topes, negros limpios,
    # balance con los grises; la saturacion SOLO baja, nunca pasa la de camara)
    n_ruido = n_color = n_bn = 0
    # (1-dic, 1.9.31, la persona: «NO apliques color a las plantillas VERTICALES, solo si hay tomas de blanco y negro; y
    # lo de ruido siempre activado si en Ajustes está activado») vertical: ni CDL, ni base DCTL, ni look, ni la LUT de
    # la referencia, ni el filtro «nítido»; solo el blanco y negro de sus planos así. El ruido y la nitidez, como Ajustes
    # (1.9.39, 1-dic, la persona: «ahorita no uses LUT ni nada de color grading») build_trailers.SIN_COLOR: ninguna
    # plantilla lleva color (ni CDL, ni base, ni look, ni el color o el blanco y negro de la referencia)
    nada_color = bool(g.get("SIN_COLOR"))
    sin_color = bool(info.get("vertical", True)) or nada_color
    look_ref_lut, look_bn_lut, imgs = None, None, {}
    lut_calcada = bn_calcada = False              # (30-nov) las LUT aprendidas de planos iguales (sin base ni CDL)
    es_calcado = lambda x_: False
    try:
        import ruido as rd
        import motor
        intensidad = motor.leer_estado().get("ruido")
        intensidad = int(intensidad) if intensidad is not None else rd.DEFECTO
        rd.escribir(intensidad, os.path.join(rutas.DATOS, "dctl"))
        project.RefreshLUTList()
        drx = rd.drx_activo(intensidad)
        medidas = {}
        if intensidad > 0:                       # (1.9.6) tambien con el de DaVinci: decide a que tomas va
            _fase(nombre, "poniendo ruido, nitidez y color en %d planos" % len(con_toma), log)
            try:
                import ruido_tomas
                medidas = ruido_tomas.medir_varios(sorted({(it_.get("ruta"), None) for _x, it_, _a, _d in con_toma
                                                           if it_.get("ruta")}), log)
            except Exception as ex:
                log("  plantilla: ruido sin medir (%s); nivel normal." % ex)
        items = list(analisis.get("items") or [])
        objetivos = g["objetivos_de_luz"](items)
        sat_evento = g["objetivo_de_saturacion"](items)
        # (1.8.2) la MISMA revision de color que las versiones (color_guardia): cada plano medido con forma de onda y
        # vectorscopio antes de ponerle su CDL; si quema, aplasta negros, satura o tiñe, se suaviza
        cdls, vigilados = {}, {}
        for x, it_, a_s, d_s in ([] if sin_color else con_toma):
            if it_.get("tipo") != "foto":
                c0 = g["cdl_para"]({"item": it_, "tipo": it_.get("tipo"), "ini": a_s, "dur_f": d_s * 24.0},
                                   objetivos.get(it_.get("momento"), 0.42), sat_evento)
                if c0:
                    cdls[id(x)] = c0
        try:
            import color_guardia
            imgs = color_guardia.cuadros([(it_.get("ruta"), round(a_s + d_s / 2.0, 1)) for x, it_, a_s, d_s in con_toma
                                          if id(x) in cdls])
            trabajos = {id(x): (cdls[id(x)], imgs.get((it_.get("ruta"), round(a_s + d_s / 2.0, 1))))
                        for x, it_, a_s, d_s in con_toma if id(x) in cdls}
            for k, (c, f, _t) in color_guardia.vigilar_varios(
                    {k: v for k, v in trabajos.items() if v[1] is not None},
                    _look_local(g)).items():
                cdls[k] = c
                if f:
                    vigilados[k] = f
        except Exception as ex:
            log("  plantilla: color sin medir (%s); va el calculado." % ex)
        hueco_de = {id(it): h for it, h in puestos + extra_hueco}
        calc_c = getattr(elegir_tomas, "calcados", None) or set()
        hay_calco = len(calc_c) >= 0.5 * len(info.get("planos") or [])

        def es_calcado(x_):
            return hay_calco and round(float((hueco_de.get(id(x_)) or {}).get("ini", -1)), 2) in calc_c
        for x, it_, a_s, d_s in con_toma:
            if it_.get("tipo") == "foto":
                continue
            try:
                # (1.9.6) la plantilla del tráiler: filtro «nítido» (mas nitidez y claridad, como las fotos del evento)
                # (30-nov) el calcado SIN el filtro «nítido» (claridad: subia los medios; medido: luz +2,8 y el blanco y
                # negro +6,8 sobre la referencia, que ya trae su acabado)
                nv = rd.aplicar(x, intensidad, medidas.get(os.path.normcase(it_.get("ruta") or "")), drx,
                                nitido=bool(info.get("color_ref")) and not es_calcado(x) and not sin_color)
                if nv is not None:
                    n_ruido += 1
            except Exception as ex:
                nv = None
                log("  plantilla: ruido no puesto en un plano (%s)" % ex)
            if nv == "persona" or nada_color:      # (1.9.39) su grado de dos nodos o sin color: nada encima
                # (5-dic, VISTO con comparar_plantilla en BODA 2: su plano en blanco y negro de 14,2 s salía a color) el
                # B/N es de la EDICIÓN de la plantilla, no color (vigente de color: «solo el blanco y negro de sus
                # planos así»): sin color, en el nodo del color (vacío); con los nodos de la persona, en el 1 (el del
                # ruido, sin primarias), para no tocar su nodo de color
                if (hueco_de.get(id(x)) or {}).get("bn"):
                    try:
                        nodo = 1 if nv == "persona" else rd.nodo_color(x)
                        if x.SetCDL({"NodeIndex": str(nodo), "Slope": "1 1 1", "Offset": "0 0 0", "Power": "1 1 1",
                                     "Saturation": "0"}):
                            n_bn += 1
                    except Exception:
                        pass
                continue
            try:
                cdl = cdls.get(id(x))
                if es_calcado(x) and not sin_color:
                    # (30-nov, «el color exactamente igual») el plano calcado va LIMPIO: sin CDL ni la base DCTL; todo
                    # el color lo pone la LUT aprendida de la toma ORIGINAL contra la referencia (lo mismo que se midio)
                    cdl = {"NodeIndex": "1", "Slope": "1 1 1", "Offset": "0 0 0", "Power": "1 1 1", "Saturation": "1"}
                if (hueco_de.get(id(x)) or {}).get("bn"):     # (1.9.6) en blanco y negro como la referencia
                    cdl = dict(cdl or {"NodeIndex": "1", "Slope": "1 1 1", "Offset": "0 0 0", "Power": "1 1 1"},
                               Saturation="0")
                    n_bn += 1
                if cdl:                               # (1.9.39) en el nodo «2 COLOR» (el 1 es el del ruido)
                    cdl = dict(cdl, NodeIndex=str(rd.nodo_color(x)))
                if cdl and x.SetCDL(cdl):
                    n_color += 1
            except Exception:
                pass
        # (1.9.6, «pule más, no es igual al ejemplo») el COLOR de la referencia: una LUT que lleva la luz, el contraste
        # y el tono de estas tomas (con su CDL) a los de la referencia (look_ref), en el grupo de ESTA plantilla
        if (info.get("color_ref") or sin_color) and not nada_color:
            try:
                import look_ref
                fotos = [look_ref.aplicar_cdl(imgs[(it_.get("ruta"), round(a_s + d_s / 2.0, 1))], cdls.get(id(x)) or {})
                         for x, it_, a_s, d_s in con_toma
                         if imgs.get((it_.get("ruta"), round(a_s + d_s / 2.0, 1))) is not None
                         and not (hueco_de.get(id(x)) or {}).get("bn")]
                ev = look_ref.estadisticas(fotos) if not sin_color else None
                # (1.9.6, la persona: «mejora el color COMO LA FOTO DEL EVENTO, con esa claridad y nitidez») el
                # objetivo son las FOTOS de este evento (editadas, claras y limpias); si no hay, el de la referencia
                meta, de_que = look_ref.de_fotos(analisis.get("items") or []), "las fotos del evento"
                if not meta:
                    meta, de_que = info.get("color_ref"), "la referencia"
                # (1.9.6, la persona: «mejora el blanco y negro») los planos en blanco y negro con SU LUT: neutra, con la
                # luz y el contraste de los de la referencia (antes: CDL sin color + la LUT de color = gris plano teñido)
                fotos_bn = [look_ref.aplicar_cdl(imgs[(it_.get("ruta"), round(a_s + d_s / 2.0, 1))], cdls.get(id(x)) or {})
                            for x, it_, a_s, d_s in con_toma
                            if imgs.get((it_.get("ruta"), round(a_s + d_s / 2.0, 1))) is not None
                            and (hueco_de.get(id(x)) or {}).get("bn")]
                ev_bn = look_ref.estadisticas(fotos_bn) if fotos_bn else None
                if ev_bn:
                    ref_bn = (info.get("color_ref") or {}).get("bn") or {"media": [40.0, 0, 0], "desv": [26.0, 0, 0]}
                    nombre_bn = "REF_%s_BN.cube" % re.sub(r"[^\w]+", "_", "%s %s" % (info.get("nombre"), evento)).strip("_")
                    look_ref.escribir_lut_bn(ev_bn, ref_bn, os.path.join(rutas.DIR_LUT_MCP, nombre_bn))
                    look_bn_lut = "MCP/" + nombre_bn
                    log("  plantilla: blanco y negro de cine (luz %.0f -> %.0f, contraste %.0f -> %.0f, neutro)." % (
                        ev_bn["media"][0], ref_bn["media"][0], ev_bn["desv"][0], ref_bn["desv"][0]))
                # (30-nov, la persona: «mira el color final del video de referencia, aplícalo tal cual, son las mismas
                # tomas») los planos calcados (la MISMA escena) dan pares toma / referencia: la LUT se aprende de ellos
                calc = getattr(elegir_tomas, "calcados", None) or set()
                pares, pares_bn = [], []
                ref_v = [os.path.join(info.get("carpeta") or "", f) for f in os.listdir(info.get("carpeta") or ".")
                         if f.lower().startswith("referencia.")] if info.get("carpeta") else []
                if calc and ref_v:
                    import color_guardia
                    m_fr = re.match(r"crop=\d+:(\d+):\d+:(\d+)", str(info.get("franjas") or ""))
                    alto_ref = float(info.get("alto") or 1080)
                    des_ref = [float(s_) for s_ in info.get("destellos") or []]
                    for x, it_, a_s, d_s in con_toma:
                        h = hueco_de.get(id(x)) or {}
                        if round(float(h.get("ini", -1)), 2) not in calc:
                            continue
                        # (30-nov, MEDIDO: en los planos con destello el render salia 5,4 mas claro y el blanco y negro
                        # 10,9) la luz de la referencia viene HORNEADA en su imagen y la plantilla pone la suya encima:
                        # esos planos no ensenan el color (si no, la luz se cuenta dos veces)
                        a_h, b_h = float(h.get("ini", 0)), float(h.get("ini", 0)) + float(h.get("dur", 0))
                        if h.get("luz") or h.get("entra") == "destello" or any(a_h <= s_ <= b_h for s_ in des_ref):
                            continue
                        src = imgs.get((it_.get("ruta"), round(a_s + d_s / 2.0, 1)))
                        ref = color_guardia.cuadro(ref_v[0], float(h["ini"]) + float(h["dur"]) / 2.0)
                        if src is None or ref is None:
                            continue
                        if m_fr:                       # sin las franjas de cine de la referencia
                            hh = ref.shape[0]
                            y0 = int(round(int(m_fr.group(2)) / alto_ref * hh))
                            y1 = y0 + int(round(int(m_fr.group(1)) / alto_ref * hh))
                            ref = ref[y0:y1]
                        # la toma ORIGINAL (el plano calcado va sin CDL ni base: es_calcado)
                        if h.get("bn"):                # (30-nov) el blanco y negro tambien, de sus planos iguales
                            pares_bn.append((look_ref.aplicar_cdl(src, {"Saturation": "0"}), ref))
                        else:
                            pares.append((src, ref))
                if len(pares_bn) >= look_ref.PARES_MIN:
                    nombre_bn = "REF_%s_BN.cube" % re.sub(r"[^\w]+", "_", "%s %s" % (info.get("nombre"), evento)).strip("_")
                    cb = look_ref.escribir_lut_pares(pares_bn, os.path.join(rutas.DIR_LUT_MCP, nombre_bn))
                    if cb:
                        look_bn_lut = "MCP/" + nombre_bn
                        bn_calcada = True
                        log("  plantilla: blanco y negro de la referencia TAL CUAL, de %d planos iguales (luz %.0f -> %.0f)."
                            % (cb["pares"], cb["luz"][0], cb["luz"][1]))
                nombre_lut = "REF_%s.cube" % re.sub(r"[^\w]+", "_", "%s %s" % (info.get("nombre"), evento)).strip("_")
                calcado = look_ref.escribir_lut_pares(pares, os.path.join(rutas.DIR_LUT_MCP, nombre_lut))                     if pares and not sin_color else None
                if calcado:
                    project.RefreshLUTList()
                    look_ref_lut = "MCP/" + nombre_lut
                    lut_calcada = True
                    log("  plantilla: color de la referencia TAL CUAL, aprendido de %d planos iguales (luz %.0f -> %.0f, "
                        "saturación x%.2f, tono sombras/medios/luces %s)." % (
                            calcado["pares"], calcado["luz"][0], calcado["luz"][1], calcado["croma"], calcado["tono"]))
                elif ev:
                    # sin planos iguales: el de la referencia por sus medidas (antes, el de las fotos del evento)
                    if info.get("color_ref"):
                        meta, de_que = info["color_ref"], "la referencia"
                    # (1-dic, la persona: «a veces me colocas muy verde los videos o magentas… que el color no lo
                    # arruines») de OTRA boda solo se lleva la luz y el contraste: el tono (a/b) y el color quedan los
                    # del evento (si no, la toma se teñia hacia el verde o el magenta de la referencia)
                    meta = {"media": [meta["media"][0], ev["media"][1], ev["media"][2]],
                            "desv": [meta["desv"][0], ev["desv"][1], ev["desv"][2]]}
                    look_ref.escribir_lut(ev, meta, os.path.join(rutas.DIR_LUT_MCP, nombre_lut))
                    project.RefreshLUTList()
                    look_ref_lut = "MCP/" + nombre_lut
                    log("  plantilla: color como %s (luz %.0f -> %.0f, contraste %.0f -> %.0f, tono %+.0f/%+.0f -> "
                        "%+.0f/%+.0f)." % (de_que, ev["media"][0], meta["media"][0], ev["desv"][0], meta["desv"][0],
                                           ev["media"][1], ev["media"][2], meta["media"][1], meta["media"][2]))
            except Exception as ex:
                log("  plantilla: sin el color de la referencia (%s)" % ex)
        if vigilados:
            log("  plantilla: color medido plano por plano, %d con la corrección suavizada." % len(vigilados))
    except Exception as ex:
        log("  plantilla: sin ruido ni color por toma (%s)" % ex)
    # 5) color: correccion por plano y look suave, en su grupo
    try:
        # (1.9.6) con el color de la referencia, un grupo PROPIO de esta plantilla y evento (el grupo «PLANTILLA» lo
        # comparten todas las lineas de plantilla del proyecto: cambiarle el look cambiaria las de Reels)
        nombre_g = GRUPO if not look_ref_lut else "%s %s - %s" % (GRUPO, info.get("nombre"), evento)
        if sin_color:                       # (1.9.31) su propio grupo, sin base ni look («PLANTILLA» lo comparten)
            nombre_g = GRUPO + (" SIN COLOR" if nada_color else " VERTICAL SIN COLOR")
        grupo = next((g for g in project.GetColorGroupsList() or [] if g.GetName() == nombre_g), None) or \
            project.AddColorGroup(nombre_g)
        pre, post = grupo.GetPreClipNodeGraph(), grupo.GetPostClipNodeGraph()
        if not sin_color:
            pre.SetLUT(1, DCTL_COLOR)
            pre.SetNodeLabel(1, "1 BASE (TODAS LAS TOMAS)")     # (1.8.2) como las versiones: el orden de la cadena
        if sin_color:
            pre.SetNodeLabel(1, "SIN COLOR" if nada_color else "1 SIN COLOR (PLANTILLA VERTICAL)")
            pre.SetNodeEnabled(1, False)
            post.SetNodeLabel(1, "SIN LOOK" if nada_color else "3 SIN LOOK (PLANTILLA VERTICAL)")
            post.SetNodeEnabled(1, False)
        elif look_ref_lut or g.get("ACTIVAR_LUT", True):
            post.SetLUT(1, look_ref_lut or LOOK)
            post.SetNodeLabel(1, "3 COLOR DE LA REFERENCIA" if look_ref_lut else "3 LOOK CINE TEAL ORANGE (SIN QUEMAR NI SATURAR)")
            post.SetNodeEnabled(1, True)
        else:                       # (1.9.28, propuesta «2 NATURAL LIMPIO»: sin look) como las versiones
            post.SetNodeLabel(1, "3 LOOK APAGADO (NATURAL LIMPIO)")
            post.SetNodeEnabled(1, False)
        if n_bn:
            log("  plantilla: %d planos en blanco y negro como la referencia." % n_bn)
        grupo_bn = None
        if look_bn_lut:                                  # (1.9.6) los de blanco y negro, en su grupo con su LUT
            nombre_bn = nombre_g + " BN"
            grupo_bn = next((g for g in project.GetColorGroupsList() or [] if g.GetName() == nombre_bn), None) or \
                project.AddColorGroup(nombre_bn)
            if not sin_color:
                grupo_bn.GetPreClipNodeGraph().SetLUT(1, DCTL_COLOR)
                grupo_bn.GetPreClipNodeGraph().SetNodeLabel(1, "1 BASE (TODAS LAS TOMAS)")
            grupo_bn.GetPostClipNodeGraph().SetLUT(1, look_bn_lut)
            grupo_bn.GetPostClipNodeGraph().SetNodeLabel(1, "3 BLANCO Y NEGRO DE LA REFERENCIA")
        # (30-nov, «el color exactamente igual») los planos calcados, en grupos SIN la base DCTL: la toma original entra
        # directo a la LUT aprendida contra la referencia (es lo que se midio)
        def grupo_limpio(nombre_gl, lut, etiqueta):
            gl = next((g_ for g_ in project.GetColorGroupsList() or [] if g_.GetName() == nombre_gl), None) or \
                project.AddColorGroup(nombre_gl)
            gl.GetPostClipNodeGraph().SetLUT(1, lut)
            gl.GetPostClipNodeGraph().SetNodeLabel(1, etiqueta)
            return gl
        grupo_c = grupo_limpio(nombre_g + " CALCADA", look_ref_lut, "COLOR DE LA REFERENCIA (CALCADO)") \
            if lut_calcada else None
        grupo_cbn = grupo_limpio(nombre_g + " CALCADA BN", look_bn_lut, "BLANCO Y NEGRO DE LA REFERENCIA (CALCADO)") \
            if bn_calcada else None
        n_calc = 0

        def es_foto(it):                 # (1.9.28, la persona: «a las fotos no les pongas nada de color»)
            try:
                mpi = it.GetMediaPoolItem()
                return os.path.splitext(mpi.GetClipProperty("File Path") or "")[1].lower() in (
                    ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".webp")
            except Exception:
                return False
        for it, h in puestos + extra_hueco:
            if es_foto(it):
                continue
            if es_calcado(it) and h.get("bn") and grupo_cbn is not None:
                it.AssignToColorGroup(grupo_cbn)
                n_calc += 1
            elif es_calcado(it) and not h.get("bn") and grupo_c is not None:
                it.AssignToColorGroup(grupo_c)
                n_calc += 1
            else:
                it.AssignToColorGroup(grupo_bn if grupo_bn is not None and h.get("bn") else grupo)
        if n_calc:
            log("  plantilla: %d planos con el color calcado de la referencia (sin base ni CDL)." % n_calc)
    except Exception as ex:
        log("  plantilla: color sin grupo (%s)" % ex)
    # 5a2) (21-dic, mejora 2385) voces clave en las horizontales automáticas de ~3 min, con la línea ya armada
    _fase(nombre, "voces y mezcla del sonido", log)
    try:
        if not _de_todo(tipo_evento):                # (24-dic) votos y discursos: en un «Otro» no hay
            voces_clave(tl, mp, por_ruta, analisis.get("items") or [], info, g, fps, log, evento)
    except Exception as ex:
        log("  plantilla: sin voces clave (%s)" % ex)
    # 5a3) (21-dic, mejora 2394) diseño sonoro de las automáticas: subida y golpe donde entra la fiesta, aire en cada
    # cambio de momento, golpe grave suave en la cámara lenta y al empezar el último plano
    _fase(nombre, "capítulos listos; whoosh, efectos de sonido y luces", log)
    try:
        sfx_automatica(tl, mp, root, info, fps, elegidas, lentos, log, analisis.get("items") or [])
    except Exception as ex:
        log("  plantilla: sin diseño sonoro (%s)" % ex)
    # 5b) (mejoras 2025 y 2027, 16-dic, la persona: «más ordenado… una estructura de video más profesional») las pistas
    # sin nombre por lo que llevan (TOMAS, MUSICA DE LA PLANTILLA…) y la toma en vivo enlazada con su sonido
    _fase(nombre, "ordenando la línea: pistas, capítulos y tomas en vivo", log)
    try:
        import orden_linea
        orden_linea.nombrar_pistas(tl, fps, log)
        orden_linea.enlazar_en_vivo(tl, log)
    except Exception as ex:
        log("  plantilla: no se pudo ordenar la línea (%s)" % ex)
    if info.get("solo") == "dron":                # (21-dic, mejora 2501) su apertura con el nombre y su tarjeta final
        try:
            dron_intro_y_final(tl, mp, root, g, info, fps, nombre_xv, frase, fecha_lugar, tipo_evento, analisis, log)
        except Exception as ex:
            log("  video de dron: sin título de entrada ni tarjeta final (%s)" % ex)
    if info.get("solo") == "dron" and con_fundidos:
        # (mejora 2350, VISTO en la prueba: la imagen acababa de golpe con la música ya apagada) el VIDEO DRON no es una
        # plantilla calcada: su último plano se funde a negro con el fundido de su música, como el final de las versiones
        try:
            import video_dron
            ult = max((x for x in tl.GetItemListInTrack("video", PISTA_V) or [] if x.GetMediaPoolItem() is not None),
                      key=lambda x: x.GetStart())
            n_f = min(int(round(video_dron.FUNDIDO_S * fps)), max(2, ult.GetDuration() - 1))
            if not any(ult.AddTransition({"type": "Cross Dissolve", "category": "simple", "position": "end",
                                          "alignment": al, "duration": n_f}) for al in ("left", "center")):
                log("  video de dron: no se pudo poner el fundido a negro del final.")
            if video_dron.entra_en(info) is not None:                   # (2894) y entra de negro
                pri = min((x for x in tl.GetItemListInTrack("video", PISTA_V) or [] if x.GetMediaPoolItem() is not None),
                          key=lambda x: x.GetStart())
                n_e = min(int(round(video_dron.ENTRADA_NEGRO_S * fps)), max(2, pri.GetDuration() - 1))
                if not any(pri.AddTransition({"type": "Cross Dissolve", "category": "simple", "position": "start",
                                              "alignment": al, "duration": n_e}) for al in ("right", "center")):
                    log("  video de dron: no se pudo poner la entrada desde negro.")
        except Exception as ex:
            log("  video de dron: sin fundido a negro al final (%s)" % ex)
    if info.get("automatico") and not info.get("solo") and _mejora_n(2542):
        # (22-dic, mejora 2542; la persona: «mejora el final». MEDIDO en el tráiler del XV 13-dic: el brillo del último
        # plano seguía en 105-115 hasta el último cuadro: acababa de golpe, sin fundirse a negro) el último plano de una
        # automática se funde a negro en sus últimos FINAL_NEGRO_S (con la cola de eco de la música, si la lleva)
        try:
            ult = max((x for x in tl.GetItemListInTrack("video", PISTA_V) or [] if x.GetMediaPoolItem() is not None),
                      key=lambda x: x.GetStart())
            con_fotos = bool(final_c is not None and final_c.get("puesto"))
            n_f = min(int(round((FINAL_FOTOS_NEGRO_S if con_fotos else FINAL_NEGRO_S) * fps)),
                      max(2, int(ult.GetDuration() * (0.5 if con_fotos else 0.7))))
            if any(ult.AddTransition({"type": "Cross Dissolve", "category": "simple", "position": "end",
                                      "alignment": al, "duration": n_f}) for al in ("left", "center")):
                log("  plantilla: el último plano se funde a negro (%.1f s)." % (n_f / float(fps)))
            else:
                log("  plantilla: no se pudo poner el fundido a negro del final.")
        except Exception as ex:
            log("  plantilla: sin fundido a negro al final (%s)" % ex)
    # 6) render en cola, como las demas lineas
    total = int(round(float(info.get("dur") or 0) * fps))
    tl.SetMarkInOut(st, st + total - 1, "all")
    os.makedirs(salida, exist_ok=True)
    for job in project.GetRenderJobList() or []:
        if job.get("TimelineName") == nombre:
            project.DeleteRenderJob(job.get("JobId"))
    try:                                   # (1.9.28) el preajuste de entrega, como las versiones (entrega/preajuste.py)
        import preajuste
        k4 = ancho > alto and preajuste.en_4k() and preajuste.linea_en_4k(tl, log)
        if k4:
            ancho, alto = 3840, 2160
        preajuste.poner(resolve, project, k4, log)
    except Exception:
        pass
    project.SetRenderSettings({"SelectAllFrames": False, "MarkIn": st, "MarkOut": st + total - 1, "TargetDir": salida,
                               "CustomName": nombre_archivo or rutas.nombre_entrega(nombre, float(info.get("dur") or 0) / 60.0),  # 1.9.41
                               "FormatWidth": ancho,
                               "FormatHeight": alto})
    en_cola = bool(project.AddRenderJob())
    if (ancho, alto) != (1920, 1080):
        project.SetRenderSettings({"FormatWidth": 1920, "FormatHeight": 1080})     # Entrega vuelve a lo de siempre
    try:                                         # (5-dic) para verla con doble clic antes del render
        import vista_previa
        vista_previa.anotar(tl, nombre, log, {"transiciones": [        # (mejora 2623)
            [round(float(h_t.get("ini") or 0.0), 3), h_t["entra"]] for h_t in info.get("planos") or []
            if h_t.get("entra") in ("fundido", "negro", "destello")]})
    except Exception:
        pass
    log("%s lista: %d planos con la musica de la plantilla, %d fundidos y %d destellos como ella, %d estabilizados, "
        "%d en cámara lenta, %d aéreas centradas, %d con color por toma, %d sin ruido, título «%s»%s (%.0f s)." % (
            nombre, len(puestos), fundidos + negros, destellos, n_est + sum(1 for f in firmes or [] if f and f.get("clip") is not None), n_lentos, n_centradas, n_color, n_ruido, titulo or "—",
            "" if en_cola else "; NO quedo en la cola de render", time.time() - t0))
    _fase(nombre, "", log)
    return nombre

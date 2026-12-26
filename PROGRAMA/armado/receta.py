# -*- coding: utf-8 -*-
"""
receta.py - La RECETA de cada toma, para los metadatos: en que plantilla y en que minuto iria, que correccion de color
le toca y cuanta reduccion de ruido.

(18-nov, la persona: «si necesitas más metadatos, como sugerir: estas tomas podrían ir en las plantillas tal y tal en el
minuto y segundo tal, o corrección de color tal y tal, y aplicar reducción de ruido») Sale del mismo plan y de las
mismas cuentas que usa el armado, pero SIN DaVinci (como el plan previo): las cuatro duraciones en horizontal y en
vertical, la correccion por toma (cdl_para) y el nivel de ruido medido (ruido_tomas -> ruido.nivel_para).

    calcular(analisis, tipo_evento) -> {ruta en minusculas: {"usos": texto, "color": texto, "ruido": texto}}

Los minutos son los del PLAN: en el armado los cortes se ajustan al golpe de la musica, asi que pueden moverse medio
segundo. Sirve para saber de un vistazo (en Windows o en DaVinci) donde entra cada toma y con que ajuste.
"""
import json
import os
import collections

import rutas

FPS = 24.0


def _t(seg):
    return "%d:%02d" % (int(seg) // 60, int(seg) % 60)


def _planes(analisis, tipo, formato, solo_definir=False, preparar=False, veces=0):
    import motor
    with open(os.path.join(rutas.RECURSOS, "plantillas_marcadores.json"), encoding="utf-8") as f:
        plantillas = json.load(f)
    ruta = rutas.codigo("build_trailers.py")
    g = {"__name__": "build_trailers", "resolve": motor._ResolveFalso(plantillas), "BASE": rutas.BASE,
         "ANALISIS": analisis, "EVENTO": None, "SOLO": None, "REHACER": True, "DRY_RUN": True, "SIN_RESOLVE": True,
         "TIPO_EVENTO": tipo, "VERTICALES": True, "FORMATO": formato, "print": lambda *a, **k: None,
         "SOLO_DEFINIR": solo_definir, "SOLO_PREPARAR": preparar, "VECES_PLAN": veces}
    exec(rutas.compilado(ruta), g)                # (mejora 2544) compilado una vez, no en cada plan
    return g


def _cruce(a, b):
    """Lo que esta en los dos juegos de tramos [(ini, fin)]."""
    out = []
    for a0, a1 in a:
        for b0, b1 in b:
            if max(a0, b0) < min(a1, b1):
                out.append((max(a0, b0), min(a1, b1)))
    return sorted(out)


def _duda_de_foco():
    """(mejora 2775) ¿El enfoque dudoso lo decide la IA, y no la medida?"""
    try:
        import mejoras
        return mejoras.activa(2775)
    except Exception:
        return True


def tramos_fuera(videos, tipo_evento="xv"):
    """({ruta: [(ini, fin)]}, {rutas grabadas por accidente}) los tramos de cada toma que las MEDIDAS ya dejan fuera del
    montaje: desenfocado, luces reventadas, barrido, temblor fuerte, a oscuras o torcido (Planificador.vista, las mismas
    cuentas del armado, sin lo que vio la IA), y las tomas que el armado ya deja fuera enteras (Planificador.accidentales).
    En un video vertical, solo lo que queda fuera en los DOS formatos (cada uno mide contra sus camaras).

    (18-nov, «mejora los analizadores, que hagan más rápido») La revision cuadro por cuadro de la IA no pregunta por esos
    tramos: en la XV del 8-nov eran 30 de 69 min de video. videos: entradas del cache del analisis
    (con «vista», «temblor», «color», «camara»).
    (23-dic, mejora 2775) El enfoque dudoso NO sale de aquí: de noche la cuenta se equivoca y lo decide la IA al mirarlo."""
    limpios, duda = [], _duda_de_foco()
    for d in videos:
        if d.get("tipo") == "foto" or not d.get("ruta"):
            continue
        c = dict(d)
        c.pop("descartar", None)
        if c.get("ia"):
            # (23-dic, mejora 2775) tampoco cuenta lo que dijo «de principio a fin»: para tirar una toma entera hacen falta
            # dos testigos, y el segundo es justo preguntarle cuadro por cuadro
            c["ia"] = {k: v for k, v in c["ia"].items() if k != "instantes" and not (duda and k == "detalle")}
        limpios.append(c)
    if not limpios:
        return {}, set()
    try:                                         # (23-nov) las personas de cada toma, como en el armado: con ellas se
        import escenas_ia                        # sabe que camara «se ve» (build_trailers._enfoque_evento)
        escenas_ia.aplicar_personas(limpios, None, tipo_evento)
    except Exception:
        pass
    formatos =("horizontal", "vertical") if any(not c.get("horizontal", True) for c in limpios) else ("horizontal",)
    plan = {}
    for f in formatos:
        g = _planes({"items": limpios, "fecha": None}, tipo_evento, f, True)
        g["FOCO_DE_LA_IA"] = duda
        plan[f] = g["Planificador"](limpios, FPS)
    out, accidentales = {}, set()
    for c in limpios:
        tramos = plan["horizontal"].vista(c)[0]
        accidental = c["nombre"] in plan["horizontal"].accidentales
        if not c.get("horizontal", True):
            tramos = _cruce(tramos, plan["vertical"].vista(c)[0])
            accidental = accidental and c["nombre"] in plan["vertical"].accidentales
        out[c["ruta"]] = [(round(a, 2), round(b, 2)) for a, b in tramos]
        if accidental:                           # grabada por accidente: el armado ya la deja fuera entera
            accidentales.add(c["ruta"])
    return out, accidentales


# (8-dic tarde, la persona: «si hay tomas malas que hay que recortar anótalo también en los metadatos o en el nombre del
# video», «que indiques el corte, en dónde se debe hacer») los CORTES de cada toma con las cuentas del armado
# (Planificador.vista: el motivo de cada medio segundo): qué tramos se usan y cuáles se recortan y por qué
CORTE_MIN_S = 2.0             # un tramo bueno más corto que esto no alcanza para un plano: no se anota como «usar»
CORTE_TRAMOS = 3              # como mucho se nombran estos tramos de cada clase (los más largos; el resto, «+N»)


def _seg(x):
    """«4 S» o «4,5 S» sin la S: segundos con media décima a lo sumo (va en el nombre del archivo: sin puntos)."""
    x = round(float(x) * 2) / 2.0
    return ("%d" % x) if x == int(x) else ("%.1f" % x).replace(".", ",")


def _tramos_de(por, paso):
    """[(ini, fin, motivo)] seguidos del mapa de medios segundos («» = bueno)."""
    out = []
    for i, m in enumerate(por):
        if out and out[-1][2] == m:
            out[-1][1] = (i + 1) * paso
        else:
            out.append([i * paso, (i + 1) * paso, m])
    return [tuple(x) for x in out]


def _juntar_malos(malos):
    """Los tramos malos pegados son UN corte: (a, b, «motivo que más dura y el segundo»)."""
    out = []
    for a, b, m in malos:
        if out and abs(out[-1][1] - a) < 0.01:
            out[-1][1] = b
            out[-1][2][m] += b - a
        else:
            out.append([a, b, collections.Counter({m: b - a})])
    return [(a, b, " y ".join(k for k, _ in mot.most_common(2))) for a, b, mot in out]


# (25-dic, mejora 3087; MIRADOS los tramos de 42 tomas de la boda 62: «al piso o sin gente» con los novios en cuadro) el armado junta
# en ese motivo todo lo que la IA dio por malo, y de 396 cuadros 316 eran gente DE ESPALDAS y 18 el piso. Aquí, lo que ella dijo de
# ese tramo; y «grabada sin querer» es lo que mide: un tirón de la cámara. Solo cambia el texto: qué se corta lo decide el armado
JUNTADO, TIRON = "al piso o sin gente", "grabada sin querer"
DIJO_LA_IA = {"techo": "al techo", "piso": "al piso", "pared": "a una pared", "tapado": "algo delante", "tapada": "algo delante",
              "equipo": "algo delante", "estorbo": "algo delante", "nada": "no se ve nada", "sin_sujeto": "sin gente",
              "de_cabeza": "de cabeza", "al_reves": "al revés", "sin_cabeza": "de espaldas", "espaldas": "de espaldas",
              "sin_cara": "sin caras", "borrosa": "desenfocada", "barrida": "movida", "oscura": "oscura",
              "texto_encima": "con texto encima"}


def _motivo_dicho(c, a, b, m):
    """El motivo de un tramo malo con sus palabras: lo que la IA dijo de los cuadros que caen en él (o al lado)."""
    if m == TIRON:
        return "un tirón"
    if m != JUNTADO:
        return m
    ia = c.get("ia") or {}
    dicho = [(float(x[0]), x[3]) for x in ia.get("instantes") or [] if len(x) > 3 and x[2] is False]
    dicho += [(float(x[0]), x[1]) for x in (ia.get("detalle") or {}).get("cuadros") or [] if len(x) == 2 and x[1] != "bien"]
    for lado in (0.5, 2.5):
        cuenta = collections.Counter(DIJO_LA_IA[k] for t, k in dicho if a - lado <= t <= b + lado and k in DIJO_LA_IA)
        if cuenta:
            return cuenta.most_common(1)[0][0]
    return m


NOTA_TRAMOS = 6               # tramos malos que se le cuentan a la IA de cada toma, como mucho


def notas_tecnicas(videos, tipo_evento="xv"):
    """{ruta: «desenfocada 4,5-5 s; movida 8-9,5 s»} lo que las MEDIDAS de cada medio segundo (enfoque, barrido,
    temblor, luz, tirones: Planificador.vista, sin lo que vio la IA) ven mal en la toma ENTERA. (8-dic noche, la
    persona: lo que pasa entre cuadro y cuadro —alguien cruza medio segundo, un desenfoque fugaz— la IA no lo ve) Se
    le pasa a la IA como nota técnica al mirar la toma de principio a fin (vision_ia.detalle)."""
    limpios = []
    for d in videos:
        if d.get("tipo") == "foto" or not d.get("ruta"):
            continue
        c = dict(d)
        c.pop("descartar", None)
        if c.get("ia"):
            c["ia"] = {k: v for k, v in c["ia"].items() if k not in ("instantes", "detalle")}
        limpios.append(c)
    if not limpios:
        return {}
    try:
        import escenas_ia
        escenas_ia.aplicar_personas(limpios, None, tipo_evento)
    except Exception:
        pass
    formatos = ("horizontal", "vertical") if any(not c.get("horizontal", True) for c in limpios) else ("horizontal",)
    g = {f: _planes({"items": limpios, "fecha": None}, tipo_evento, f, True) for f in formatos}
    # (23-dic, mejora 2775; VISTO en la boda 62: con «desenfocada en 0-54 s» en la nota, la IA contestaba «borrosa» en los 12
    # cuadros de tomas que se ven nítidas, y ella misma, sin la nota, los daba por buenos) el enfoque dudoso no se le dice:
    # lo ve ella; en la nota queda lo que pasa entre cuadro y cuadro
    for f in formatos:
        g[f]["FOCO_DE_LA_IA"] = _duda_de_foco()
    plan = {f: g[f]["Planificador"](limpios, FPS) for f in formatos}
    paso = float(g["horizontal"].get("PASO_CALIDAD", 0.5))
    out = {}
    for c in limpios:
        p = plan["horizontal" if c.get("horizontal", True) else "vertical"]
        p.vista(c)
        dur = float(c.get("dur") or 0.0)
        tr = _juntar_malos([(a, min(b, dur) if dur else b, m)
                            for a, b, m in _tramos_de(list(p._mapas.get(c["ruta"]) or []), paso) if m])
        tr = [(a, b, m) for a, b, m in tr if b - a >= paso / 2.0]
        if tr:
            out[c["ruta"]] = "; ".join("%s en %s-%s s" % (m, _seg(a), _seg(b)) for a, b, m in tr[:NOTA_TRAMOS]) + (
                " (y %d tramos más)" % (len(tr) - NOTA_TRAMOS) if len(tr) > NOTA_TRAMOS else "")
    return out


def cortes(videos, tipo_evento="xv"):
    """{ruta en minúsculas: {"veredicto": "buena" | "recortar" | "mala", "buenos": [(a, b)], "malos": [(a, b, motivo)],
    "texto": «usar 4,5-8,5 s · recortar 0-4,5 s (acomodando la cámara) y 8,5-10,7 s (movida)», "papel": "A" | "B" | ""}}
    de cada video. Un vertical se mide como vertical (va a las plantillas 9:16); los demás, como horizontal."""
    limpios = [dict(d) for d in videos if d.get("tipo") != "foto" and d.get("ruta")]
    if not limpios:
        return {}
    try:
        import escenas_ia
        escenas_ia.aplicar_personas(limpios, None, tipo_evento)
    except Exception:
        pass
    try:
        import analizar_material as am
    except Exception:
        am = None
    formatos = ("horizontal", "vertical") if any(not c.get("horizontal", True) for c in limpios) else ("horizontal",)
    g = {f: _planes({"items": limpios, "fecha": None}, tipo_evento, f, True) for f in formatos}
    for f in formatos:
        # (23-dic) el nombre del archivo sale de lo medido en el análisis, siempre igual: con lo que el juez recuerda de cada
        # armado, una toma pasaba a «TOMA MALA» de un armado a otro y se renombraba, y los proyectos ya hechos la perdían
        g[f]["Planificador"].sin_juez = True
    plan = {f: g[f]["Planificador"](limpios, FPS) for f in formatos}
    paso = float(g["horizontal"].get("PASO_CALIDAD", 0.5))
    out = {}
    for c in limpios:
        p = plan["horizontal" if c.get("horizontal", True) else "vertical"]
        p.vista(c)
        dur = float(c.get("dur") or 0.0)
        por = list(p._mapas.get(c["ruta"]) or [])
        tr = [(a, min(b, dur) if dur else b, m) for a, b, m in _tramos_de(por, paso)]
        buenos = [(a, b) for a, b, m in tr if not m and b - a >= CORTE_MIN_S]
        dicho = _motivo_dicho if am is None or am._mejora(3087) else (lambda _c, _a, _b, m: m)
        malos = _juntar_malos([(a, b, dicho(c, a, b, m)) for a, b, m in tr if m and b - a >= paso / 2.0])
        cortos = [(a, b, "muy corto") for a, b, m in tr if not m and b - a < CORTE_MIN_S]
        accidental = c.get("nombre") in p.accidentales
        if not por:
            ver, texto = "", ""
        elif accidental or not buenos:
            mot = collections.Counter()
            for a, b, m in malos:
                for k in m.split(" y "):
                    mot[k] += b - a
            ver = "mala"
            texto = "toma mala, no usar (%s)" % (" y ".join(m for m, _ in mot.most_common(2)) or "muy corta")
        elif not malos and not cortos:
            ver, texto = "buena", "buena completa, %s s" % _seg(dur)
        else:
            ver = "recortar"
            usar = sorted(sorted(buenos, key=lambda x: x[0] - x[1])[:CORTE_TRAMOS])
            quitar = sorted(sorted(malos, key=lambda x: x[0] - x[1])[:CORTE_TRAMOS])
            texto = "usar %s%s" % (", ".join("%s-%s s" % (_seg(a), _seg(b)) for a, b in usar),
                                   " (+%d)" % (len(buenos) - len(usar)) if len(buenos) > len(usar) else "")
            if quitar:
                texto += " · recortar %s%s" % (" y ".join("%s-%s s (%s)" % (_seg(a), _seg(b), m) for a, b, m in quitar),
                                               " (+%d)" % (len(malos) - len(quitar)) if len(malos) > len(quitar) else "")
        out[os.path.normcase(c["ruta"])] = {"veredicto": ver, "buenos": buenos, "malos": malos, "texto": texto,
                                            "papel": am.papel(c) if am is not None else ""}
    return out


def _color(g, item, objetivos, sat_evento):
    if not item.get("color") or item.get("tipo") == "foto":
        return ""
    try:
        cdl = g["cdl_para"]({"item": item, "tipo": item.get("tipo"), "ini": 0.0,
                             "dur_f": int(float(item.get("dur") or 1.0) * FPS), "momento": item.get("momento")},
                            objetivos.get(item.get("momento"), 0.42), sat_evento)
    except Exception:
        return ""
    if not cdl:
        return ""
    pend = [float(x) for x in cdl["Slope"].split()]
    media = sum(pend) / 3.0
    pot, des, sat = float(cdl["Power"].split()[0]), float(cdl["Offset"].split()[0]), float(cdl["Saturation"])
    partes = ["exposición %+d %%" % round((media - 1.0) * 100)]
    if abs(pot - 1.0) >= 0.01:
        partes.append("medios (gamma) %.2f" % pot)
    if abs(des) >= 0.003:
        partes.append("negros %+.3f" % des)
    bal = [round((p / media - 1.0) * 100) for p in pend]
    if any(bal):
        partes.append("balance R %+d %% G %+d %% B %+d %%" % tuple(bal))
    partes.append("saturación %d %%" % round(sat * 100))
    neutro = abs(media - 1.0) < 0.02 and abs(pot - 1.0) < 0.01 and not any(bal) and sat >= 0.99
    return "casi no necesita (ya está bien)" if neutro else ", ".join(partes)


def _ruido(item, medidas, intensidad):
    if item.get("tipo") == "foto":
        return ""
    try:
        import ruido
        import ruido_tomas
        m = medidas.get(ruido_tomas._clave(item["ruta"]))
        if not isinstance(m, dict):
            return ""
        n = ruido.nivel_para(m, intensidad)
        nombre = {0: "apagada", 1: "muy poca", 2: "poca", 3: "media", 4: "alta", 5: "muy alta"}.get(n, "")
        return "nivel %d de 5 (%s)" % (n, nombre)
    except Exception:
        return ""


MOTIVOS_FUERA = {"sin_cara": "No se ve la cara", "sin_cabeza": "De espaldas o sin cabeza",
                 "piso": "Apunta al piso",
                 "techo": "Apunta al techo", "tapado": "Algo la tapa", "pared": "Apunta a la pared",
                 "de_cabeza": "De cabeza", "equipo": "La cámara tapa", "nada": "No se entiende"}
MOMENTO_CORTO = 8             # con menos tomas buenas que esto, los videos largos repiten planos de ese momento


def plan_ventana(analisis, tipo_evento="xv"):
    """(18-nov, la persona eligio la propuesta A: «Qué entra al video») Para Material: el plan de CADA version, plano
    por plano, y las tomas que quedan fuera con su motivo en pocas palabras. Sin DaVinci (el mismo plan previo).

        {"versiones": [(clave, texto)], "planos": {clave: [{"ruta", "nombre", "tipo", "t", "momento"}]},
         "fuera": [{"ruta", "nombre", "tipo", "motivo", "a_mano"}], "a_mano_si": [nombres], "videos": n,
         "cortos": [(momento, tomas buenas)]}"""
    out = {"versiones": [], "planos": {}, "fuera": [], "a_mano_si": [], "videos": 0, "cortos": []}
    g0 = None
    for formato in ("horizontal", "vertical"):
        try:
            g = _planes(analisis, tipo_evento, formato)
        except Exception:
            continue
        g0 = g0 or g
        for ver, _tpl, intro, zonas in g.get("PLANES") or []:
            suf = str(ver.get("sufijo", ""))
            clave = ("V " if formato == "vertical" else "") + suf
            planos, t = [], 0.0
            ide = g.get("id_plano") or (lambda p: "")
            for p in intro or []:
                planos.append((p["item"], t, "INTRO", ide(p), p.get("dur_f", 0) / FPS))
                t += p.get("dur_f", 0) / FPS
            for _zona, z0, _z1, piezas in zonas:
                t = z0 / FPS
                for p in piezas:
                    planos.append((p["item"], t, p["item"].get("momento") or "FIESTA", ide(p), p.get("dur_f", 0) / FPS))
                    t += p.get("dur_f", 0) / FPS
            out["versiones"].append((clave, ("Vertical " if formato == "vertical" else "") + suf.replace("min", " min")))
            out["planos"][clave] = [{"ruta": i.get("ruta"), "nombre": i.get("nombre"), "tipo": i.get("tipo"),
                                     "t": round(t0, 1), "momento": mom, "id": ide_, "dur": round(dur, 1)}
                                    for i, t0, mom, ide_, dur in planos]
    if g0 is None:
        return out
    items = g0["decisiones"](analisis.get("items") or [])
    plan = g0["Planificador"](items, FPS)
    try:
        import vision_ia
    except Exception:
        vision_ia = None
    vids = [i for i in items if i.get("tipo") != "foto"]
    out["videos"] = len(vids)
    buenas, lista_buenas = {}, []
    for i in vids:
        accidental = i.get("nombre") in plan.accidentales
        if i.get("a_mano") == "si":
            out["a_mano_si"].append(i.get("nombre"))
        if not (i.get("descartar") or accidental):
            buenas[i.get("momento")] = buenas.get(i.get("momento"), 0) + 1
            lista_buenas.append({"ruta": i.get("ruta"), "nombre": i.get("nombre"), "tipo": i.get("tipo"),
                                 "momento": i.get("momento") or "FIESTA", "horizontal": i.get("horizontal", True),
                                 "motivo": "Buena, sin usar"})
            continue
        motivo = "No sirve"
        if i.get("a_mano") == "no":
            motivo = "La quitaste tú"
        elif accidental:
            motivo = "Desenfocada o movida"
        elif i.get("otro_dia"):                  # (1.9.3) de otro evento: grabada despues del dia de este
            motivo = "Grabada otro día (%s)" % i["otro_dia"]
        elif vision_ia is not None:
            _parte, m = vision_ia.parte_mala(i.get("ia"), i.get("tipo") == "dron")
            motivo = MOTIVOS_FUERA.get(m, motivo)
        out["fuera"].append({"ruta": i.get("ruta"), "nombre": i.get("nombre"), "tipo": i.get("tipo"), "motivo": motivo,
                             "a_mano": i.get("a_mano")})
    out["cortos"] = [(m, buenas.get(m, 0)) for m in ("MAQUILLAJE", "IGLESIA", "FIESTA") if buenas.get(m, 0) < MOMENTO_CORTO]
    try:                                     # (18-nov) las versiones con orden puesto a mano
        import motor
        out["a_mano_orden"] = {k: bool(v) for k, v in (motor.leer_estado().get("orden_planos") or {}).items()}
    except Exception:
        out["a_mano_orden"] = {}
    try:                                     # (19-nov) las plantillas elegidas en Material: sus huecos, uno por corte
        import motor
        import plantilla_ref
        import armar_ref
        elegidas = motor.leer_estado().get("plantillas_ref") or []
        for info in plantilla_ref.lista():
            if info["nombre"] in elegidas:
                out["planos"][info["nombre"]] = armar_ref.plan_ventana(analisis, info, tipo_evento)
                out["versiones"].append((info["nombre"], info["nombre"].title()))
    except Exception as ex:
        out["error_plantillas"] = str(ex)
    # (19-nov, la persona: «si solo hay 10 o 20 escenas que las ponga, y abajo las que posiblemente sí y abajo las
    # descartadas») por version: las tomas buenas que no entraron (1.9.1: en lo vertical tambien las horizontales, que
    # ahora entran recortadas a lo importante: build_trailers.HORIZONTAL_EN_VERTICAL)
    out["posibles"] = {}
    for clave, _t in out["versiones"]:
        usadas = {x.get("ruta") for x in out["planos"].get(clave) or []}
        out["posibles"][clave] = [b for b in lista_buenas if b["ruta"] not in usadas]
    return out


def calcular(analisis, tipo_evento="xv", usos_planes=None, con_cortes=True, sin_plan=()):
    """{ruta: {"usos", "color", "ruido"}} de cada toma. (7-dic, MEDIDO en la boda 27-nov: 111-155 s callados en CADA
    armado antes de «Metadatos escritos») lo caro es dónde iría cada toma en las versiones del programa (el plan entero
    de las 4 duraciones, horizontal y vertical); usos_planes: eso mismo de la vez pasada (calcular.usos_planes), que no
    depende de lo que eligieron las plantillas (usos_ref, que se lee siempre de nuevo).
    (25-dic, mejora 3080) con_cortes=False: sin el papel ni los cortes (ya se tienen: cortes()); sin_plan: las rutas de las que
    el plan guardado no sabe (o cambiaron de momento): de esas no se dice que «no entran».
    """
    calcular.usos_planes = None
    try:
        import motor
        intensidad = motor.leer_estado().get("ruido")
        intensidad = 60 if intensidad is None else intensidad
    except Exception:
        intensidad = 60
    usos, g0 = {}, None
    if usos_planes is not None:
        usos = {k: {n: [tuple(x) for x in l] for n, l in d.items()} for k, d in usos_planes.items()}
        try:                                     # solo las funciones del armado (el color), sin planear nada
            g0 = _planes(analisis, tipo_evento, "horizontal", solo_definir=True)
        except Exception:
            g0 = None
    for formato in (() if usos_planes is not None else ("horizontal", "vertical")):
        try:
            g = _planes(analisis, tipo_evento, formato)
        except Exception:
            continue
        g0 = g0 or g
        for ver, _tpl, intro, zonas in g.get("PLANES") or []:
            nombre = ("VERTICAL " if formato == "vertical" else "") + str(ver.get("sufijo", "")).upper().replace("MIN", " MIN")
            pos = 0
            for p in intro or []:
                usos.setdefault(os.path.normcase(p["item"]["ruta"]), {}).setdefault(nombre, []).append((pos / FPS, None))
                pos += p.get("dur_f", 0)
            for _zona, z0, _z1, piezas in zonas:
                pos = z0
                for p in piezas:
                    usos.setdefault(os.path.normcase(p["item"]["ruta"]), {}).setdefault(nombre, []).append(
                        (pos / FPS, p.get("ini")))
                    pos += p.get("dur_f", 0)
    calcular.usos_planes = {k: {n: [list(x) for x in l] for n, l in d.items()} for k, d in usos.items()}
    # (1-dic, la persona: «con los metadatos sabes qué toma debería ir ahí») y en las plantillas de referencia elegidas
    # (las de la persona y las de fábrica: armar_ref.elegir_tomas, sin DaVinci), con su estructura
    try:
        usos_ref(analisis, tipo_evento, usos)
    except Exception:
        pass
    out = {}
    try:
        import ruido_tomas
        medidas = ruido_tomas.leer_cache()
    except Exception:
        medidas = {}
    items = analisis.get("items") or []
    objetivos, sat_evento = {}, None
    if g0 is not None:
        try:
            objetivos, sat_evento = g0["objetivos_de_luz"](items), g0["objetivo_de_saturacion"](items)
        except Exception:
            pass
    try:                                         # (8-dic tarde) el papel (A-roll / B-roll) y los cortes de cada toma
        notas = cortes(items, tipo_evento) if con_cortes else {}
    except Exception:
        notas = {}
    for it in items:
        k = os.path.normcase(it.get("ruta") or "")
        u = usos.get(k) or {}
        partes = []
        for nombre in sorted(u, key=lambda n: (n.startswith("VERTICAL"), int("".join(c for c in n if c.isdigit()) or 0))):
            veces = sorted(u[nombre])
            texto = ", ".join(_t(t) for t, _ in veces[:3]) + ("…" if len(veces) > 3 else "")
            desde = veces[0][1]
            partes.append("%s en %s%s" % (nombre, texto, " (desde %s de la toma)" % _t(desde) if desde else ""))
        out[k] = {"usos": " · ".join(partes) if partes else
                  ("no entra en ninguna plantilla" if g0 is not None and k not in sin_plan else ""),
                  "color": _color(g0, it, objetivos, sat_evento) if g0 is not None else "",
                  "ruido": _ruido(it, medidas, intensidad)}
        if notas.get(k):
            out[k]["papel"], out[k]["cortes"] = notas[k].get("papel") or "", notas[k].get("texto") or ""
    return out


def plantillas_elegidas():
    """[(nombre, info)] de las plantillas de referencia que salen en el armado (motor._plantillas_a_armar)."""
    import motor
    elegidas, infos, _ = motor._plantillas_a_armar(motor.leer_estado(), motor.tres_como_referencia())
    return [(n, infos[n]) for n in elegidas if n in infos and infos[n].get("planos")]


def usos_ref(analisis, tipo_evento, usos):
    """Suma a usos {ruta: {plantilla: [(segundo de la plantilla, desde de la toma)]}} lo que el ULTIMO armado eligio
    en cada plantilla de referencia que sigue elegida (armar_ref.anotar_usos). Devuelve cuantas plantillas."""
    import rutas
    try:
        with open(os.path.join(rutas.ANALISIS, "usos_plantillas.json"), encoding="utf-8") as f:
            todo = json.load(f)
    except (OSError, ValueError):
        return 0
    vivas = {os.path.normcase(it.get("ruta") or "") for it in analisis.get("items") or []}
    n = 0
    for nombre, _info in plantillas_elegidas():
        for ruta, t, ini, *_ in todo.get(nombre) or []:
            k = os.path.normcase(ruta or "")
            if k in vivas:
                usos.setdefault(k, {}).setdefault(nombre, []).append((float(t), float(ini)))
        n += nombre in todo
    return n

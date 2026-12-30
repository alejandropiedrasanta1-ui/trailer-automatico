"""derivados_personas.py - (21-dic, mejoras 2427 a 2438: «Personas» de las 100 de análisis y metadatos) Datos de las
PERSONAS sacados de lo que cada item YA trae (`caras`, `cara_alto`, `mirada`, `ia`, `ia_tomas`, `florence`): no abre
ningún archivo, no usa la tarjeta y no toca `descartar`, `prota` ni el momento. Todo queda en it["der"].

    aplicar(items, log=None)   -> {"dato": cuántos items lo llevan}        (536 items: centésimas de segundo)
    lineas(it)                 -> [("PERSONAS", texto), ...] para los metadatos legibles
    evento(items, tipo=None)   -> lo del EVENTO: la pareja con su papel, la familia, los candidatos a equipo
    faltan(items_del_plan, items) -> las personas importantes que no salen en un plan (2429; no está enganchada)

Qué deja en it["der"] (cada dato detrás de su interruptor):
    pareja      2427  ["novia", "novio"] | ["novia"] | []  (boda: las dos personas que más salen JUNTAS)
    familia     2428  ["Persona 3", ...]: de la lista corta del evento (las que más salen con la pareja en la ceremonia)
    plano       2430  "primer plano" | "medio" | "general" | "sin cara" (por el alto de la cara más grande)
    miran       2431  "camara" | "entre ellos" | "altar" | "abajo" | "otro lado", con miran_por = "medida" | "ia"
    sonrisa     2432  foto: "rie" | "sonrie" (de `mirada`); video: emo_tramos = [[ini, fin], ...] (emoción en las caras)
    tapado      2433  "si" | "parte" | "posible", con tapado_por (de dónde sale) y tapado_s (tramos, en video)
    ninos, mayores 2434  1 si el texto de la IA los nombra (no hay edad medida en las caras)
    gente       2436  "1" | "2" | "grupo chico" | "multitud" | "sin cara" | "nadie", con n_caras
    posado      2437  "grupo", con posado_por = "medida" (foto) | "ia" (analizar_material.es_posado)
    equipo_cand 2438  ["Persona 40"]: candidatos a fotógrafo o equipo que salen en el item (solo se marcan)
"""
import json
import os
import re

CLAVES = ("de_parte", "pareja", "familia", "plano", "miran", "miran_por", "sonrisa", "emo_tramos", "tapado", "tapado_por",
          "tapado_s", "ninos", "mayores", "gente", "n_caras", "posado", "posado_por", "equipo_cand")

# ---- la pareja y la familia
PAREJA_ENTRE = 6            # la pareja se busca entre las tantas caras que más salen
PAREJA_JUNTOS_MIN = 3       # y deben salir juntas al menos en tantos archivos
PRINCIPAL_MIN = 0.08        # = escenas_ia.PROTA_MINIMO: parte de lo analizado en que debe salir una persona principal
FAMILIA = 8                 # la lista corta del evento
FAMILIA_MIN = 3             # en al menos tantos archivos junto a la pareja
SOLA_VECES = 2.0            # sin texto que lo diga, la novia es quien sale sola al menos tantas veces más que el otro
# ---- el tamaño del plano (alto de la cara más grande, parte del lado corto del cuadro)
PRIMER_PLANO = 0.28         # = build_trailers.CERRADO_ALTO (un primer plano para el armado)
PLANO_MEDIO = 0.11          # MEDIDO boda 19-dic: los 6 «medio» de la 12B van de 0,08 a 0,17; los «general», mediana 0,07
# ---- cuántas personas
GRUPO_CHICO = 3
MULTITUD = 7
GENTE_CLIP = 0.6            # CLIP «gente» desde el que hay personas aunque no se vea ninguna cara
# ---- emoción en las caras por tramo (ia_tomas.emo, HSEmotion)
EMO_TRAMO = 0.35            # = build_trailers.EMO_CARAS_MIN
# ---- tapado
TAPA = ("espaldas", "tapada", "estorbo")          # etiquetas de la 12B (detalle.cuadros, limpio.malos)
TAPADO_SI = 0.5             # desde esta parte de los cuadros vistos, la toma entera va tapada
TAPADO_GENTE = 0.8          # CLIP «gente» desde el que, sin ninguna cara, puede que estén de espaldas
TAPADO_TXT = re.compile(r"de espaldas|espaldas? de|tapad[ao]|tapando|tapa a |en primer plano|entre invitados")
# ---- lo que se lee del texto de la IA (español: la 12B; inglés: Florence-2)
NINOS = re.compile(r"\bniñ[oa]s?\b|\bbeb[eé]s?\b|\bpajecit|\b(?:child|children|kids?|baby|babies|toddler|infant)\b"
                   r"|\blittle (?:girl|boy)s?\b")
MAYORES = re.compile(r"\babuel[oa]s?\b|\bancian[oa]s?\b|\bseñor(?:a)? mayor\b|\badult[oa]s? mayor(?:es)?\b"
                     r"|\b(?:elderly|grandm\w+|grandf\w+|grandparents?)\b|\bold (?:man|woman|lady|couple)\b")
ELLA = re.compile(r"\b(?:bride|woman|girl|lady)\b|\bnovia\b|\bmujer\b")
EL = re.compile(r"\b(?:groom|man|boy|gentleman)\b|\bnovio\b|\bhombre\b")
CAMARA = re.compile(r"\b(?:photographer|videographer|cameraman|tripod)\b|\bholding a camera\b|\bwith a camera\b"
                    r"|\bfot[oó]graf[oa]\b|\bcamar[oó]graf[oa]\b|\bcon (?:una |la )?c[aá]mara\b|\btripi[eé]\b")
MIRAN_CAMARA = re.compile(r"mir\w+ a (?:la )?c[aá]mara|\bposan(?:do)?\b|looking at the camera|posing for")
SE_MIRAN = re.compile(r"\bse miran\b|mir[aá]ndose|frente a frente|cara a cara|looking at each other"
                      r"|looking into each other")
AL_ALTAR = re.compile(r"(?:frente|hacia|mirando) al (?:altar|sacerdote|oficiante|pastor)")
EQUIPO_VECES = 2            # un candidato a equipo sale «con cámara» al menos en tantos archivos
EQUIPO_PARTE = 0.4          # y en esta parte de los archivos en que sale

ULTIMO = {}                 # lo del evento de la última vez que corrió aplicar() (la pareja, la familia, el equipo)


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


# ---------------------------------------------------------------------------- un lugar con gente no es «sin sujeto»
LUGAR_ESTADOS = ("sin_sujeto", "techo")   # lo que la 12B dice de un cuadro donde «no hay a quién mirar»
LUGAR_GENTE = 0.8           # CLIP «gente» en ese cuadro desde el que sí hay a quién mirar
LUGAR_BELLEZA = 6.0         # y la primera mirada de la toma: útil y con esta belleza
LUGAR_MALA_PARTE = 0.66     # = vision_ia.DETALLE_MALA_PARTE (la toma entera es mala con esta parte de cuadros malos)


# ------------------------------------------------------------------ para llamar «mala» a una toma, dos testigos (2590)
TESTIGO_PREGUNTADOS = 4     # con al menos tantos cuadros preguntados uno por uno (lo que las medidas sacaron no cuenta)
TESTIGO_SIRVE = 0.7         # ...y esta parte de «sí sirve», la toma NO es mala entera
TESTIGO_SIRVE_NOTA = 0.52   # (22-dic) lo mismo con la pregunta de editor (2555), más dura: un «sí» es un 5 o más. MEDIDO en
#                             las 8 «malas enteras» del XV 19-dic analizado desde cero: las 4 con trozos que sirven (los
#                             invitados comiendo con la festejada riendo al final), de 0,54 a 0,62; las malas, 0,50 o menos
TESTIGO_CERCA = 3.0         # un cuadro toma la respuesta del instante más cercano, a esta distancia como mucho
TESTIGO_NO_PREGUNTADOS = 6  # y al revés: con tantos preguntados, esta parte de «sin cabeza» y sin el festejado ni los
TESTIGO_NO = 0.8            # novios a la vista, la toma es mala aunque «de principio a fin» diga «bien»
TESTIGO_PROTA = 0.3         # CLIP «festejada» (mediana de la toma) desde el que sí está a la vista
CUADRO_CERCA = 1.6          # (2591) en una toma que no es mala, a esta: es el mismo segundo (se pregunta cada 3 s)
TAPADA_ENTERA = 0.75          # (2803) parte de sus cuadros con alguien delante desde la que la toma entera queda fuera
CUADRO_FIRME = ("espaldas", "piso")   # (2591) lo que se queda aunque el otro testigo diga que sirve


def segundo_testigo(it, cs):
    """(22-dic, mejora 2590; en el XV 19-dic había 4 tomas aprovechables con «TOMA MALA, NO USAR» en el nombre.) La
    pregunta «de principio a fin» contesta por la toma entera: cuando la da por mala REPITE la misma palabra en todos sus
    cuadros (12 «techo» seguidos, 9 «sin_sujeto», 11 «espaldas»). El otro testigo ya está guardado: la misma IA grande
    cuadro por cuadro (ia["instantes"]), una pregunta por cuadro. MEDIDO en las 21 tomas «malas» de tres eventos (131
    tomas), mirándolas una por una: con «sí sirve» en 0,76 o más de los cuadros preguntados, las 10 tenían trozos que
    sirven; con 0,63 o menos, malas de verdad.
    -> los cuadros con lo que dijo el instante más cercano (lo que las medidas ya sacan queda a su cargo), o None si el
    segundo testigo no la salva: no hay bastantes cuadros preguntados, o él también dice que no."""
    ia = (it or {}).get("ia") or {}
    if ia.get("instantes_con") != "gemma-4-12b":
        return None
    try:
        ins = [(float(x[0]), x[2]) for x in ia.get("instantes") or () if isinstance(x, (list, tuple)) and len(x) > 2]
        dichos = [s for _t, s in ins if s is not None]
        parte = TESTIGO_SIRVE_NOTA if ia.get("instantes_dicho") else TESTIGO_SIRVE
        if len(dichos) < TESTIGO_PREGUNTADOS or sum(1 for s in dichos if s) < parte * len(dichos):
            return None
        out = []
        for t, estado in cs:
            q, s = min(ins, key=lambda x: abs(x[0] - float(t)))
            out.append([t, "bien" if s is not False and abs(q - float(t)) <= TESTIGO_CERCA else estado])
        return out
    except (TypeError, ValueError):
        return None


def tapada_entera(it):
    """(23-dic, mejora 2803; VISTO en la boda 62: 206 s de la ceremonia de los pétalos con un señor de espaldas pegado a la
    cámara en los 12 cuadros, y salía 7 veces) ¿De principio a fin alguien tapa casi todos sus cuadros (TAPADA_ENTERA)?
    Cuadro por cuadro la IA contesta que sirve —a los novios se les ve la cara al fondo—, así que ese testigo no la salva."""
    cs = [c for c in (((it or {}).get("ia") or {}).get("detalle") or {}).get("cuadros") or ()
          if isinstance(c, (list, tuple)) and len(c) == 2]
    return len(cs) >= 4 and sum(1 for c in cs if c[1] == "tapada") >= TAPADA_ENTERA * len(cs)


def cuadro_desmentido(it, cs):
    """(22-dic, mejora 2591) Lo mismo, cuadro a cuadro, en una toma que NO es mala: «de principio a fin» también repite
    la palabra en media toma (9 «techo» en las telas y flores del salón, 9 «borrosa» en una pareja bailando) mientras,
    preguntada por ese mismo segundo, la IA grande dice que sirve. MIRADOS 48 de los 81 cuadros en que se contradicen
    (131 tomas de tres eventos): «sin_sujeto» 8 de 8 buenos (la festejada sonriendo bajo el arco), «borrosa» 10 de 14,
    «barrida», «oscura» y «tapada» 5 de 7, «techo» la mitad; «espaldas» no: 7 de 11 lo estaban de verdad, y es regla
    de la persona. -> los cuadros con los desmentidos en «bien» (o los mismos)."""
    ia = (it or {}).get("ia") or {}
    if ia.get("instantes_con") != "gemma-4-12b":
        return cs
    try:
        ins = [(float(x[0]), x[2]) for x in ia.get("instantes") or () if isinstance(x, (list, tuple)) and len(x) > 2]
        if not ins:
            return cs
        out = []
        for t, estado in cs:
            if estado != "bien" and estado not in CUADRO_FIRME:
                q, s = min(ins, key=lambda x: abs(x[0] - float(t)))
                if s is True and abs(q - float(t)) <= CUADRO_CERCA:
                    estado = "bien"
            out.append([t, estado])
        return out
    except (TypeError, ValueError):
        return cs


def lugar_con_gente(it):
    """(21-dic, mejora 2520; MEDIDO con el banco con verdad —`banco_ia.py juzgar`— en el XV 13-dic: la 034, que se
    acerca a la carpa iluminada con los invitados en sus mesas, y la 022, que baja del techo de luces a las mesas,
    quedaban «TOMA MALA» con TODOS sus cuadros «sin_sujeto» / «techo», aunque la primera mirada las daba por útiles
    —belleza 7 y 6— y CLIP veía gente en cada cuadro —0,93 de media—. En las 427 tomas que la 12B tiene vistas en lo
    analizado de D:, de las 56 que da por malas la regla solo cambia esas dos, con umbrales 0,8 / 6 o 0,7 / 5.)
    -> (cuadros, mala, rescatados) del «de principio a fin» de la 12B: un cuadro «sin_sujeto» o «techo» donde CLIP ve
    gente (LUGAR_GENTE) pasa a «bien» si la primera mirada dio la toma por útil con LUGAR_BELLEZA, y `mala` se
    recalcula como en vision_ia.detalle. Piso, borrosa, tapada, espaldas, barrida y oscura no se tocan. No escribe en
    el item: lo guardado queda como lo dijo la IA.
    (22-dic, mejora 2590) Es la ÚNICA puerta de «toma mala»: si sigue mala, decide el segundo testigo de arriba."""
    cs, mala, n = _por_el_lugar(it)
    if mala and n >= 0 and _mejora(2590) and not (_mejora(2803) and tapada_entera(it)):
        otros = segundo_testigo(it, cs)
        if otros is not None:
            return otros, False, sum(1 for a, b in zip(cs, otros) if a[1] != b[1]) + n
    if not mala and n >= 0 and _mejora(2590) and solo_invitados_sin_cara(it):
        return cs, True, n
    if not mala and n >= 0 and _mejora(2591):
        otros = cuadro_desmentido(it, cs)
        return otros, False, sum(1 for a, b in zip(cs, otros) if a[1] != b[1]) + n
    return cs, mala, max(n, 0)


def _por_el_lugar(it):
    """Lo de la 2520. -> (cuadros, mala, rescatados); rescatados = -1 si no hay «de principio a fin» de la 12B."""
    ia = (it or {}).get("ia") or {}
    det = ia.get("detalle") or {}
    crudos = [list(c) for c in det.get("cuadros") or () if isinstance(c, (list, tuple)) and len(c) == 2]
    mala = bool(det.get("mala"))
    if not crudos or det.get("ia") != "12B":
        return crudos, mala, -1
    if not _mejora(2520):
        return crudos, mala, 0
    try:
        if ia.get("util") is not True or float(ia.get("belleza") or 0) < LUGAR_BELLEZA:
            return crudos, mala, 0
        tm = it.get("ia_tomas") or {}
        gente = [float(x) for x in tm.get("gente") or ()]
        paso = float(tm.get("paso") or 2.0)
        if not gente or paso <= 0:
            return crudos, mala, 0
        cs = [[c[0], "bien"] if (c[1] in LUGAR_ESTADOS
                                 and gente[min(int(float(c[0]) / paso), len(gente) - 1)] >= LUGAR_GENTE) else c
              for c in crudos]
    except (TypeError, ValueError):
        return crudos, mala, 0
    n = sum(1 for a, b in zip(crudos, cs) if a[1] != b[1])
    if n and mala:
        mala = sum(1 for c in cs if c[1] != "bien") >= LUGAR_MALA_PARTE * len(cs)
    return cs, mala, n


def solo_invitados_sin_cara(it):
    """(22-dic, mejora 2590) True si cuadro por cuadro la IA grande dijo «sin cabeza» en casi toda la toma (TESTIGO_NO) y
    ni la festejada ni los novios están a la vista. VISTO en el XV 19-dic: «19:50:25», un jardín a oscuras con invitados
    de espaldas, 8 de 9 «sin cabeza», entraba entera porque «de principio a fin» decía «bien». En 131 tomas de tres
    eventos solo cambia esa; el vals, la misa y la salida —donde sí sale quien importa— siguen como estaban."""
    ia = (it or {}).get("ia") or {}
    try:
        dichos = [x for x in ia.get("instantes") or () if isinstance(x, (list, tuple)) and len(x) > 2 and x[2] is not None]
        sin = sum(1 for x in dichos if x[2] is False and len(x) > 3 and x[3] == "sin_cabeza")
        if len(dichos) < TESTIGO_NO_PREGUNTADOS or sin < TESTIGO_NO * len(dichos):
            return False
        if (ia.get("detalle") or {}).get("quien") not in ("invitados", "lugar", "nadie", None, ""):
            return False
        ve = sorted(float(x) for x in (it.get("ia_tomas") or {}).get("festejada") or ())
        return not ve or ve[len(ve) // 2] < TESTIGO_PROTA
    except (TypeError, ValueError):
        return False


def cabeza_falsa(it, t):
    """(21-dic, mejora 2521; la persona: «quédate con las IA grandes y mejóralas». MEDIDO: de los 443 instantes que la
    pasada cuadro por cuadro de la 12B da por malos en lo analizado de D:, 377 —el 85 %— son «sin_cabeza», 109 tomas.
    Mirando 24 al azar de 3 eventos: 1 lo estaba de verdad, 5 eran malos por otra cosa —una espalda que tapa, a
    oscuras— y 18 eran cuadros BUENOS: el primer baile, la ceremonia, la festejada bailando. Cada uno sacaba ~3 s.)
    True si el «sin_cabeza» del instante t NO se sostiene: la misma 12B, mirando la toma de principio a fin, dio por
    «bien» los cuadros que lo rodean (el de antes y el de después; en una punta, el único que tiene). En la muestra
    eso deja pasar los 18 buenos y sostiene los 3 malos claros (su cuadro vecino dice espaldas, tapada o borrosa).
    Con la toma mala entera, o sin el «de principio a fin» de la 12B, no desmiente nada."""
    if not _mejora(2521) or (((it or {}).get("ia") or {}).get("detalle") or {}).get("ia") != "12B":
        return False
    cs, mala, _n = lugar_con_gente(it)
    if mala or len(cs) < 3:
        return False
    try:
        t = float(t)
        antes = [c[1] for c in cs if float(c[0]) <= t]
        despues = [c[1] for c in cs if float(c[0]) > t]
    except (TypeError, ValueError):
        return False
    vecinos = antes[-1:] + despues[:1]
    return bool(vecinos) and all(e == "bien" for e in vecinos)


# (2896) los capítulos donde la gente está haciendo o mirando algo. Fuera a propósito: «salida» y «pastel» (ahí SÍ se posa
# para la foto, y mucho) y «entrada»
NO_POSAN = {"bendición de la familia", "baile con la mamá", "primer baile", "vals", "baile libre", "baile sorpresa",
            "hora loca", "brindis", "ramo", "liga", "votos", "anillos", "lazo", "lectura", "bendición"}
NO_POSAN_CLIP = {"baile", "vals", "bendicion"}      # lo que ven las IA de acciones (acciones.ACCIONES)
NO_POSAN_VENTANAS = 0.4                             # en esta parte de las ventanas de la toma, y en 3 o más
NO_POSAN_DICE = 0.7                                 # y si la frase de la IA también dice que posan, en casi todas


def posado_falso(it):
    """(24-dic, mejora 2896; la persona: «mejora todas las IAs». VISTO en la boda 62, con hojas de contacto: de 23 tomas que
    la 12B llamó «posan», 18 no posaban: la familia echándoles pétalos, él bailando con su mamá, los novios oyendo el
    brindis; y el armado las trataba como «la familia posando», que sale una sola vez) True si ese «posan» NO se sostiene:
    el capítulo de la toma, que sale de varios testigos, o las IA de acciones dicen que pasa otra cosa. Solo con lo
    guardado: no usa la tarjeta ni cambia el item."""
    det = ((it or {}).get("ia") or {}).get("detalle") or {}
    if det.get("accion") != "posan" or not _mejora(2896):
        return False
    top = [x for x in ((it or {}).get("acciones") or {}).get("top") or [] if len(x) > 1]
    if any(x[1] == "posar" for x in top):            # otra IA también los vio posar
        return False
    # (VISTO en la boda 19-dic y el XV 13-dic: «posan en la pista para una foto», un grupo ante la cortina de luces) si la
    # frase de la 12B también dice que posan, no basta un capítulo sacado de sus vecinas: tiene que ser seguro
    dice = bool(re.search(r"\bposa(n|ndo)?\b", str(det.get("que_pasa") or "").lower()))
    der = (it or {}).get("der") or {}
    if str(der.get("sub") or "") in NO_POSAN and (der.get("sub_firme") or not dice):
        return True
    n = sum(1 for x in top if x[1] in NO_POSAN_CLIP)
    return n >= 3 and n >= (NO_POSAN_DICE if dice else NO_POSAN_VENTANAS) * len(top)


def sin_falsos(it):
    """(22-dic, mejora 2595) Los instantes «cuadro por cuadro» de la toma con los «sin cabeza» desmentidos (cabeza_falsa) en
    buenos: lo mismo que cuenta el armado. Con ellos decide analizar_material si la toma queda fuera ENTERA. VISTO en el XV
    19-dic: «20:06:52», el arco de flores con luces, se llamaba «USAR 0-9 S» y estaba descartada («de cabeza en el 60 %»)
    por un «sin cabeza» que la toma entera desmiente. -> la lista nueva, o None si nada cambia."""
    ins = ((it or {}).get("ia") or {}).get("instantes") or []
    out, n = [], 0
    for x in ins:
        if isinstance(x, (list, tuple)) and len(x) > 3 and x[2] is False and x[3] == "sin_cabeza" and cabeza_falsa(it, x[0]):
            x, n = [x[0], x[1], True, ""] + list(x[4:]), n + 1
        out.append(x)
    return out if n else None


# ------------------------------------------------------------------------------------------------ lo que trae el item
def _caras(it):
    c = (it or {}).get("caras")
    return [str(x) for x in c] if isinstance(c, (list, tuple)) else None


def _texto(it):
    """Todo lo que la IA dijo de ese item, en minúsculas: la escena y lo que pasa (12B) y la descripción (Florence-2)."""
    ia = it.get("ia") or {}
    det = ia.get("detalle") or {}
    flo = it.get("florence") or {}
    partes = [ia.get("escena"), det.get("que_pasa"), " ".join(str(e) for e in ia.get("etiquetas") or []),
              flo.get("es"), flo.get("en")]
    return " ".join(str(p) for p in partes if p).lower()


def _en_ceremonia(it):
    """La toma es de la ceremonia: por su momento o por lo que vio la IA (el momento por la hora puede ir corrido:
    en la boda 19-dic la ceremonia quedó como MAQUILLAJE hasta la corrección de la 2386)."""
    if str(it.get("momento") or "").upper() in ("IGLESIA", "CEREMONIA"):
        return True
    ia = it.get("ia") or {}
    if str(ia.get("momento") or "").upper() == "IGLESIA" or (ia.get("detalle") or {}).get("fase") == "ceremonia":
        return True
    try:
        return float(((it.get("ia_tomas") or {}).get("mom") or {}).get("IGLESIA") or 0.0) >= 0.6
    except (TypeError, ValueError):
        return False


def _tipo_evento(items):
    """El tipo de evento: el del programa (estado) y, si no se sabe, «boda» cuando la IA nombra a los novios."""
    try:
        import rutas
        with open(rutas.ESTADO, encoding="utf-8") as f:
            t = str(json.load(f).get("tipo_evento") or "").lower()
        if t:
            return t
    except Exception:
        pass
    n = 0
    for it in items:
        ia = it.get("ia") or {}
        if (ia.get("detalle") or {}).get("quien") in ("novios", "novio") or "novio" in (ia.get("etiquetas") or []):
            n += 1
            if n >= 3:
                return "boda"
    return None


def _numero(nombre):
    m = re.search(r"(\d+)\s*$", nombre)
    return int(m.group(1)) if m else 10 ** 9


# ------------------------------------------------------------------------------------------------------ lo del evento
def evento(items, tipo=None):
    """Lo que se sabe de las personas del EVENTO con las caras ya reconocidas:
        {"tipo", "analizados", "pareja": [{"persona", "papel", "papel_por", "archivos"}], "juntos",
         "familia": [{"persona", "con_pareja", "ceremonia", "archivos"}], "equipo": [{"persona", "con_camara",
         "archivos"}]}
    La PAREJA (2427): en boda, las dos personas que más salen JUNTAS entre las que más salen (hoy `prota` son las dos
    caras en más archivos, sin mirar si salen juntas). La FAMILIA (2428): las que más salen en el mismo archivo que la
    pareja durante la ceremonia. El EQUIPO (2438): caras que la IA describe con cámara en la mano en buena parte de sus
    archivos; solo candidatos. No lanza nunca."""
    try:
        return _evento(items, tipo)
    except Exception:
        return {"tipo": tipo, "analizados": 0, "pareja": [], "juntos": 0, "familia": [], "equipo": []}


def _evento(items, tipo):
    tipo = (tipo or _tipo_evento(items) or "").lower() or None
    cuenta, por_item, analizados = {}, [], 0
    for it in items:
        c = _caras(it)
        por_item.append(set(c) if c else set())
        if c is None:
            continue
        analizados += 1
        for p in set(c):
            cuenta[p] = cuenta.get(p, 0) + 1
    orden = sorted(cuenta, key=lambda p: (-cuenta[p], _numero(p), p))
    minimo = max(3, PRINCIPAL_MIN * analizados)
    fuertes = [p for p in orden[:PAREJA_ENTRE] if cuenta[p] >= minimo]
    out = {"tipo": tipo, "analizados": analizados, "pareja": [], "juntos": 0, "familia": [], "equipo": []}
    # ---- la pareja (o, fuera de boda, la festejada: la cara en más archivos, como `prota`)
    principales = []
    if tipo == "boda" and len(fuertes) >= 2:
        juntos = {}
        fs = set(fuertes)
        for s in por_item:
            v = sorted(s & fs)
            for i, a in enumerate(v):
                for b in v[i + 1:]:
                    juntos[(a, b)] = juntos.get((a, b), 0) + 1
        if juntos:
            par = max(juntos, key=lambda k: (juntos[k], cuenta[k[0]] + cuenta[k[1]], -_numero(k[0]) - _numero(k[1])))
            if juntos[par] >= PAREJA_JUNTOS_MIN:
                principales = sorted(par, key=lambda p: (-cuenta[p], _numero(p)))
                out["juntos"] = juntos[par]
        if not principales:
            principales = fuertes[:2]                  # no salen juntas: quedan las dos que más salen (como `prota`)
    elif fuertes:
        principales = fuertes[:1]
    papeles = _papeles(items, por_item, principales, tipo)
    out["pareja"] = [{"persona": p, "papel": papeles[p][0], "papel_por": papeles[p][1], "archivos": cuenta[p]}
                     for p in principales]
    # ---- la familia: quién sale más en el mismo archivo que la pareja, en la ceremonia
    ps = set(principales)
    con, cer = {}, {}
    for it, s in zip(items, por_item):
        if not (s & ps):
            continue
        en_cer = _en_ceremonia(it)
        for p in s - ps:
            con[p] = con.get(p, 0) + 1
            if en_cer:
                cer[p] = cer.get(p, 0) + 1
    # con al menos tres personas vistas en la ceremonia manda la ceremonia; si no (XV sin misa, ceremonia sin
    # reconocer), todo el evento, que es lo que ya hacía `cercano` con cuatro
    base = cer if sum(1 for p in cer if cer[p] >= FAMILIA_MIN) >= 3 else con
    fam = [p for p in sorted(base, key=lambda p: (-base[p], -con.get(p, 0), _numero(p))) if base[p] >= FAMILIA_MIN]
    out["familia"] = [{"persona": p, "con_pareja": con.get(p, 0), "ceremonia": cer.get(p, 0), "archivos": cuenta[p]}
                      for p in fam[:FAMILIA]]
    # ---- candidatos a fotógrafo o equipo: la IA los describe con cámara en buena parte de sus archivos
    camara = {}
    for it, s in zip(items, por_item):
        if s and (CAMARA.search(_texto(it)) or (it.get("ia") or {}).get("equipo") is True):
            for p in s - ps:
                camara[p] = camara.get(p, 0) + 1
    fam_s = {f["persona"] for f in out["familia"]}
    out["equipo"] = [{"persona": p, "con_camara": camara[p], "archivos": cuenta[p]}
                     for p in sorted(camara, key=lambda p: (-camara[p], _numero(p)))
                     if p not in fam_s and camara[p] >= EQUIPO_VECES and camara[p] >= EQUIPO_PARTE * cuenta[p]]
    out["lados"] = _de_parte(items, por_item, out) if _mejora(3191) else {}
    return out


LADO_VECES, LADO_PARTE = 4, 0.75   # con cuántas veces a solas con uno de los dos se sabe de parte de quién viene
ARREGLA_VECES, ARREGLA_PARTE = 8, 0.9      # quien maquilla o peina: siempre con la novia y casi nunca después


def _de_parte(items, por_item, out):
    """(26-dic, mejora 3191; MEDIDO en la boda 62, las 26 caras que más salen: 20 contra 2, 23 contra 1, 29 contra 0) {persona: "de
    parte de la novia" | "de parte del novio" | "la arregla"}: con quién de los dos sale cuando el otro no está. Quien solo sale con
    la novia en los preparativos, y nunca más, es quien la maquilla o la peina."""
    papel = {p["persona"]: p["papel"] for p in out["pareja"]}
    if out["tipo"] != "boda" or set(papel.values()) != {"novia", "novio"}:
        return {}
    veces, total, antes = {}, {}, {}
    for it, s in zip(items, por_item):
        sale = {papel[p] for p in s if p in papel}
        for p in s - set(papel):
            total[p] = total.get(p, 0) + 1
            if it.get("momento") == "MAQUILLAJE" and sale == {"novia"}:
                antes[p] = antes.get(p, 0) + 1
            if len(sale) == 1:
                v = veces.setdefault(p, {"novia": 0, "novio": 0})
                v[next(iter(sale))] += 1
    lados = {}
    for p, v in veces.items():
        n, cual = v["novia"] + v["novio"], max(v, key=v.get)
        if antes.get(p, 0) >= ARREGLA_VECES and antes[p] >= ARREGLA_PARTE * total[p] and p not in {f["persona"] for f in out["familia"]}:
            lados[p] = "arregla a la novia"
        elif n >= LADO_VECES and v[cual] >= LADO_PARTE * n:
            lados[p] = "de parte de la novia" if cual == "novia" else "de parte del novio"
    return lados


def _papeles(items, por_item, principales, tipo):
    """{persona: (papel, de dónde sale)}. En boda, novia y novio: primero por el texto de la IA en los archivos donde
    esa persona sale SOLA (solo nombra a una mujer o solo a un hombre); si el texto no decide, la novia es quien sale
    sola bastante más veces (los retratos de la sesión son de ella) y se dice que es «probable»."""
    if tipo != "boda" or len(principales) != 2:
        return {p: ("festejada" if tipo != "boda" else "pareja", "cara en más archivos") for p in principales}
    sola, ella, el = {}, {}, {}
    for it, s in zip(items, por_item):
        if len(s) != 1:
            continue
        p = next(iter(s))
        if p not in principales:
            continue
        sola[p] = sola.get(p, 0) + 1
        t = _texto(it)
        de_ella, de_el = bool(ELLA.search(t)), bool(EL.search(t))
        if de_ella and not de_el:
            ella[p] = ella.get(p, 0) + 1
        elif de_el and not de_ella:
            el[p] = el.get(p, 0) + 1
    a, b = principales
    voto = {p: ella.get(p, 0) - el.get(p, 0) for p in principales}
    if voto[a] != voto[b] and max(abs(voto[a]), abs(voto[b])) >= 2:
        novia = a if voto[a] > voto[b] else b
        por = "texto de la IA"
    elif sola.get(a, 0) >= max(3, SOLA_VECES * sola.get(b, 0)):
        novia, por = a, "probable: sale más veces sola"
    elif sola.get(b, 0) >= max(3, SOLA_VECES * sola.get(a, 0)):
        novia, por = b, "probable: sale más veces sola"
    else:
        return {p: ("pareja", "no se distingue quién es quién") for p in principales}
    return {p: ("novia" if p == novia else "novio", por) for p in principales}


def faltan(items_del_plan, items, tipo=None):
    """(21-dic, mejora 2429) «Quién falta en el video»: las personas importantes del evento (la pareja y la familia)
    que NO salen en ningún item de un plan. items_del_plan: items, rutas o {"ruta": ...} de lo que entra al video.
    Devuelve [{"persona", "papel", "archivos", "mejor": nombre del item donde mejor sale}] ([] = no falta nadie, o no
    se sabe). No está enganchada al armado: es para avisar o para reponer un plano."""
    if not _mejora(2429):
        return []
    try:
        ev = evento(items, tipo)
        por_ruta = {os.path.normcase(str(it.get("ruta") or "")): it for it in items}
        vistos = set()
        for x in items_del_plan or []:
            if isinstance(x, dict) and "caras" not in x:
                x = por_ruta.get(os.path.normcase(str(x.get("ruta") or "")))
            elif not isinstance(x, dict):
                x = por_ruta.get(os.path.normcase(str(x)))
            vistos.update(_caras(x or {}) or [])
        importantes = [(p["persona"], p["papel"], p["archivos"]) for p in ev["pareja"]] + \
                      [(p["persona"], "familia", p["archivos"]) for p in ev["familia"]]
        out = []
        for persona, papel, n in importantes:
            if persona in vistos:
                continue
            donde = [it for it in items if persona in (_caras(it) or []) and not it.get("descartar")]
            mejor = max(donde, key=_nota, default=None)
            out.append({"persona": persona, "papel": papel, "archivos": n,
                        "mejor": mejor.get("nombre") if mejor else None})
        return out
    except Exception:
        return []


def _nota(it):
    """Qué tan buena es la toma para enseñar a alguien: la nota de belleza de CLIP (la mejor de sus tramos)."""
    try:
        return max(float(x) for x in (it.get("ia_tomas") or {}).get("nota") or [0.0])
    except (TypeError, ValueError):
        return 0.0


# --------------------------------------------------------------------------------------------------- datos por item
def _cara_rel(it):
    """El alto de la cara más grande como parte del lado CORTO del cuadro (en un vertical el alto es el lado largo:
    la misma cara daría un plano más abierto de lo que es), o None si no se midió."""
    a = it.get("cara_alto")
    if a is None:
        return None
    try:
        a = float(a)
        w, h = float(it.get("ancho_visto") or 0), float(it.get("alto_visto") or 0)
        if w > 0 and h > w:
            a *= h / w
        return a
    except (TypeError, ValueError):
        return None


def _plano(it):
    rel = _cara_rel(it)
    if rel is None:
        return None
    if rel <= 0:
        return "sin cara"
    return "primer plano" if rel >= PRIMER_PLANO else "medio" if rel >= PLANO_MEDIO else "general"


def _n_caras(it):
    """Cuántas caras: las personas reconocidas (en video, las distintas de sus cuadros) o, en foto, las que contó la
    mirada si son más (cuenta hasta 8)."""
    c = _caras(it)
    n = len(c) if c else 0
    try:
        n = max(n, int((it.get("mirada") or {}).get("caras") or 0))
    except (TypeError, ValueError):
        pass
    return n, c is not None or bool(it.get("mirada"))


def _media(v):
    v = [float(x) for x in v or [] if isinstance(x, (int, float))]
    return sum(v) / len(v) if v else None


def _gente(it):
    n, sabido = _n_caras(it)
    if not sabido:
        return None, n
    if n == 0:
        g = _media((it.get("ia_tomas") or {}).get("gente"))
        return ("sin cara" if g is not None and g >= GENTE_CLIP else "nadie"), 0
    return ("1" if n == 1 else "2" if n == 2 else "grupo chico" if n < MULTITUD else "multitud"), n


def _miran(it, texto):
    m = it.get("mirada") or {}
    if it.get("tipo") == "foto" and m.get("caras") and m.get("ojos") in ("abiertos", "cerrados"):
        if SE_MIRAN.search(texto):
            return "entre ellos", "ia"
        if m.get("mira"):
            return "camara", "medida"
        return ("abajo" if m.get("abajo") else "otro lado"), "medida"
    if SE_MIRAN.search(texto):
        return "entre ellos", "ia"
    if MIRAN_CAMARA.search(texto):
        return "camara", "ia"
    if AL_ALTAR.search(texto):
        return "altar", "ia"
    return None, None


def _unir(tramos, pegado=0.01):
    out = []
    for a, b in sorted(tramos):
        if out and a <= out[-1][1] + pegado:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [[round(a, 2), round(b, 2)] for a, b in out]


def _emo_tramos(it):
    t = it.get("ia_tomas") or {}
    try:
        paso = float(t.get("paso") or 0.0)
    except (TypeError, ValueError):
        return []
    if paso <= 0:
        return []
    return _unir([[i * paso, (i + 1) * paso] for i, e in enumerate(t.get("emo") or [])
                  if isinstance(e, (int, float)) and e >= EMO_TRAMO])


def _tapado(it, texto):
    """(nivel, de dónde sale, tramos en segundos). Por orden de confianza: los cuadros que la 12B etiquetó «espaldas» o
    «tapada», los tramos que su revisión fina marcó «espaldas» o «estorbo», su frase y, lo más flojo, gente sin ninguna
    cara reconocida (de espaldas o lejos). No hay cuerpos medidos: ver el informe de la 2433."""
    ia = it.get("ia") or {}
    det = ia.get("detalle") or {}
    cuadros = [c for c in det.get("cuadros") or [] if isinstance(c, (list, tuple)) and len(c) >= 2]
    malos = [c for c in cuadros if c[1] in TAPA]
    tramos = []
    for m in (ia.get("limpio") or {}).get("malos") or []:
        if isinstance(m, (list, tuple)) and len(m) >= 5 and m[1] in TAPA:
            try:
                tramos.append([max(0.0, float(m[3])), float(m[4])])
            except (TypeError, ValueError):
                pass
    if malos:
        parte = len(malos) / float(len(cuadros))
        if not tramos:                                   # sin revisión fina: el segundo de cada cuadro tapado
            tramos = [[max(0.0, float(c[0]) - 0.5), float(c[0]) + 0.5] for c in malos
                      if isinstance(c[0], (int, float))]
        return ("si" if parte >= TAPADO_SI else "parte"), "ia: %d de %d cuadros" % (len(malos), len(cuadros)), \
            _unir(tramos)
    if tramos:
        return "parte", "ia: revisión fina", _unir(tramos)
    frase = " ".join(str(x) for x in (ia.get("escena"), det.get("que_pasa")) if x).lower()
    if TAPADO_TXT.search(frase):
        return "si", "ia: su frase", []
    if it.get("tipo") != "dron" and _n_caras(it) == (0, True):
        g = _media((it.get("ia_tomas") or {}).get("gente"))
        if g is not None and g >= TAPADO_GENTE:
            return "posible", "medida: gente sin ninguna cara (de espaldas o lejos)", []
    return None, None, []


def _posado(it):
    """(2437) El posado de GRUPO. En video, lo que ya decide analizar_material.es_posado (la escena de la IA): no se
    repite su regla. En foto, por MEDIDA: tres caras o más, las principales mirando a la cámara y con los ojos leídos."""
    if it.get("tipo") == "foto":
        m = it.get("mirada") or {}
        try:
            n = int(m.get("caras") or 0)
        except (TypeError, ValueError):
            n = 0
        if n >= GRUPO_CHICO and m.get("mira") and m.get("ojos") in ("abiertos", "cerrados"):
            return "medida"
        return None
    try:
        import analizar_material
        return "ia" if analizar_material.es_posado(it) else None
    except Exception:
        return None


def aplicar(items, log=None):
    """Añade a cada item sus datos de personas en it["der"] (ver arriba) y deja lo del evento en ULTIMO. No lanza
    nunca. Devuelve {"dato": cuántos items lo llevan}."""
    cuenta = {}
    try:
        items = [it for it in (items or []) if isinstance(it, dict)]
        con = {n: _mejora(n) for n in range(2427, 2439)}
        ev = evento(items) if (con[2427] or con[2428] or con[2438]) else {}
        ULTIMO.clear()
        ULTIMO.update(ev)
        papel = {p["persona"]: p["papel"] for p in ev.get("pareja") or []}
        hay_pareja = con[2427] and ev.get("tipo") == "boda" and len(papel) == 2
        familia = [p["persona"] for p in ev.get("familia") or []] if con[2428] else []
        equipo = [p["persona"] for p in ev.get("equipo") or []] if con[2438] else []
        lados = ev.get("lados") or {}
        for it in items:
            try:
                _uno(it, con, papel, hay_pareja, familia, equipo, cuenta)
                suyos = {p: lados[p] for p in _caras(it) or () if p in lados}
                if suyos and isinstance(it.get("der"), dict):
                    it["der"]["de_parte"] = suyos
            except Exception:
                continue
        if log and ev.get("pareja") and hay_pareja:
            log("  personas: la pareja es %s (juntos en %d archivos); familia cercana: %d." % (
                " y ".join("%s (%s)" % (p["persona"], p["papel"]) for p in ev["pareja"]), ev.get("juntos") or 0,
                len(familia)))
    except Exception as ex:
        if log:
            try:
                log("  (los datos de personas no se pudieron sacar: %s)" % ex)
            except Exception:
                pass
    return cuenta


def _uno(it, con, papel, hay_pareja, familia, equipo, cuenta):
    der = it.get("der")
    if not isinstance(der, dict):
        der = {}                                         # se cuelga del item solo si queda algo que guardar
    for k in CLAVES:                                     # lo de otra pasada no se queda si hoy ya no toca
        der.pop(k, None)

    def pon(k, v):
        der[k] = v
        it["der"] = der
        cuenta[k] = cuenta.get(k, 0) + 1
    caras = _caras(it)
    texto = _texto(it)
    if hay_pareja and caras is not None:                                        # 2427
        orden = {"novia": 0, "novio": 1}
        pon("pareja", sorted({papel[c] for c in caras if c in papel}, key=lambda p: orden.get(p, 2))
            if len(set(papel.values())) == 2 else [c for c in papel if c in caras])
    if familia and caras:                                                       # 2428
        f = [p for p in familia if p in caras]
        if f:
            pon("familia", f)
    if con[2430]:
        p = _plano(it)
        if p:
            pon("plano", p)
    if con[2436]:
        g, n = _gente(it)
        if g:
            pon("gente", g)
            der["n_caras"] = n
    if con[2431]:
        m, por = _miran(it, texto)
        if m:
            pon("miran", m)
            der["miran_por"] = por
    if con[2432]:
        if it.get("tipo") == "foto":
            mi = it.get("mirada") or {}
            if mi.get("rie") or mi.get("sonrie"):
                pon("sonrisa", "rie" if mi.get("rie") else "sonrie")
        else:
            e = _emo_tramos(it)
            if e:
                pon("emo_tramos", e)
    if con[2433]:
        nivel, por, tramos = _tapado(it, texto)
        if nivel:
            pon("tapado", nivel)
            der["tapado_por"] = por
            if tramos:
                der["tapado_s"] = tramos[:12]
    if con[2434]:
        if NINOS.search(texto):
            pon("ninos", 1)
        if MAYORES.search(texto):
            pon("mayores", 1)
    if con[2437]:
        por = _posado(it)
        if por:
            pon("posado", "grupo")
            der["posado_por"] = por
    if equipo and caras:                                                        # 2438
        e = [p for p in equipo if p in caras]
        if e:
            pon("equipo_cand", e)


# ------------------------------------------------------------------------------------------------ para leer
def _seg(x):
    return ("%.1f" % x).rstrip("0").rstrip(".").replace(".", ",")


def lineas(it):
    """[("PERSONAS", texto)] de lo que este módulo dejó en it["der"] ([] si nada)."""
    try:
        d = (it or {}).get("der") or {}
        out = []
        p = d.get("pareja")
        if p:                                            # sin ninguno de los dos no se dice nada (la mayoría)
            out.append("Pareja: %s" % ("la novia y el novio" if p == ["novia", "novio"] else
                                       "los dos" if len(p) == 2 else
                                       ("solo %s" % ({"novia": "la novia", "novio": "el novio"}.get(p[0], p[0])))))
        if d.get("familia"):
            es = d.get("personajes") or {}               # (3298) «Familia cercana: mamá del novio (probable), hombre de traje gris»
            out.append("Familia cercana: %s" % ", ".join(es.get(x) or x for x in d["familia"]))
        if d.get("gente"):
            n = d.get("n_caras") or 0
            out.append({"1": "Una persona", "2": "Dos personas", "nadie": "Sin gente",
                        "sin cara": "Hay gente, pero ninguna cara de frente"}.get(d["gente"]) or
                       "%s (%d caras)" % ("Grupo chico" if d["gente"] == "grupo chico" else "Multitud", n))
        if d.get("plano") and d["plano"] != "sin cara":
            a = it.get("cara_alto")
            out.append("Plano %s%s" % ("medio" if d["plano"] == "medio" else d["plano"],
                                       " (la cara mide el %d %% del alto)" % round(100 * float(a)) if a else ""))
        if d.get("miran"):
            out.append("%s (%s)" % ({"camara": "Miran a la cámara", "entre ellos": "Se miran entre ellos",
                                     "altar": "Miran al altar", "abajo": "Miran hacia abajo",
                                     "otro lado": "No miran a la cámara"}.get(d["miran"], d["miran"]),
                                    "medido" if d.get("miran_por") == "medida" else "lo dice la IA"))
        if d.get("sonrisa"):
            out.append("Se ríen" if d["sonrisa"] == "rie" else "Sonríen")
        if d.get("emo_tramos"):
            out.append("Emoción en las caras: %s" % ", ".join(
                "%s-%s s" % (_seg(a), _seg(b)) for a, b in d["emo_tramos"][:6]))
        if d.get("posado"):
            out.append("Posado de grupo (%s)" % ("medido" if d.get("posado_por") == "medida" else "lo dice la IA"))
        if d.get("tapado"):
            t = d.get("tapado_s") or []
            out.append("%s%s (%s)" % (
                {"si": "Sujeto tapado (espaldas o algo delante)", "parte": "Sujeto tapado en parte",
                 "posible": "Puede que estén de espaldas"}.get(d["tapado"], d["tapado"]),
                ": " + ", ".join("%s-%s s" % (_seg(a), _seg(b)) for a, b in t[:6]) if t else "",
                d.get("tapado_por") or ""))
        if d.get("ninos") or d.get("mayores"):
            out.append("Salen %s (lo dice la IA)" % " y ".join(
                x for x in ("niños" if d.get("ninos") else "", "personas mayores" if d.get("mayores") else "") if x))
        if d.get("equipo_cand"):
            out.append("Posible fotógrafo o equipo: %s" % ", ".join(d["equipo_cand"]))
        return [("PERSONAS", t) for t in out]
    except Exception:
        return []

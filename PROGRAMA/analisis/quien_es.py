# -*- coding: utf-8 -*-
"""quien_es.py - ¿De verdad son los novios? Segunda pregunta, solo donde la frase y los testigos no cuadran (26-dic, mejora 3097).

VISTO en la boda 62: «Los novios caminan por el pasillo hacia el altar» eran invitados con las ofrendas, y «Los novios posan de
espaldas», la novia bailando con su papá. La IA grande mira 12 cuadros de la toma sin saber cómo son los novios: a cualquier
pareja de traje y vestido la llama así. Pero el análisis ya tiene testigos: las caras reconocidas de la pareja (der.pareja), si
la novia se ve (ia_tomas.festejada, cada 2 s), lo que pasa justo antes y después. Aquí:

    dudosas(items)   las tomas cuya frase nombra a la novia o al novio y ningún testigo lo sostiene (MEDIDO: 10 de 137)
    preguntar(...)   otra vez a la IA grande, SOLO por esas, enseñándole antes una foto de los novios de ese día y, si la hay,
                     una de la novia entrando con quien la entrega (así reconoce el baile con su papá)

MEDIDO en UNA boda con 13 dudosas (miradas a ojo) y 10 de control (las caras de la pareja reconocidas o su capítulo seguro): su
«novio: no» falla en 7 de las 9 de control donde él sale (de noche no distingue su traje), y de las 4 veces que dijo que no salía
NINGUNO, una era el novio con su mamá. Por eso no se cree en sus sí y sus no, sino en la frase: vale si no nombra a los novios ni a
«una pareja» y no vio a ninguno, o si habla de la novia con otro hombre. Creyéndole siempre, 11 frases buenas habrían quedado peor;
así, 5 corregidas y ninguna peor. 4 s por toma, de dos en dos.

Una vez por toma: queda en ia["quien_es"] con la frase de la que se dudó, y si esa frase no cambia no se vuelve a preguntar. La
frase nueva la usa metadatos.frase_de; lo de antes no se borra."""
import json
import os
import re

import rutas

V = 1
SE_VE = 0.6                 # la novia se ve en ese cuadro (SigLIP, 0-1)
CASI_NUNCA = 0.30           # si se ve en menos de esta parte de la toma, la frase que la nombra es dudosa
TOPE = 24                   # tomas por evento: es una duda, no otro análisis
CUADROS = 5
LADO = 512
VECINO_S = 420.0            # lo de justo antes o después: hasta 7 min
BAILES_S = 600.0            # los bailes de familia: hasta 10 min de cuando el novio baila con su mamá
PAPA_S = 300.0              # y el de la novia con su papá, pegado a ese

_mejora = rutas.mejora

PROMPT = (
    "Son imágenes de UNA boda. %(refs)s\n"
    "Las %(n)d últimas son cuadros en orden de una misma toma de video (%(hora)s, %(momento)s).%(antes)s%(despues)s\n"
    "Alguien escribió de esta toma: «%(frase)s», pero puede que esas personas NO sean los novios. Mira quién sale de verdad "
    "comparando con la referencia: la ropa (el color exacto del traje del novio), el pelo, el cuerpo y la cara. No supongas.\n"
    "Responde SOLO un JSON:\n"
    "\"novia\": true si en la toma se ve a la novia (su vestido blanco, su velo o su corona); si no, false;\n"
    "\"novio\": true solo si se ve a un hombre con el MISMO traje que el novio de la referencia; si no, false;\n"
    "\"acompana\": si sale la novia con un hombre que no es el novio: \"quien la entrego\" si es el hombre de la foto de la "
    "entrada, \"otro hombre\" si es otro; si no, \"nadie\";\n"
    "\"que_pasa\": qué pasa en la toma, una frase en español de 6 a 12 palabras, sin nombrar a los novios si no salen y sin "
    "hablar de la cámara ni de esta pregunta.")
FORMATO = {"type": "object", "required": ["novia", "novio", "acompana", "que_pasa"], "properties": {
    "novia": {"type": "boolean"}, "novio": {"type": "boolean"},
    "acompana": {"type": "string", "enum": ["quien la entrego", "otro hombre", "nadie"]}, "que_pasa": {"type": "string"}}}
MOMENTO = {"MAQUILLAJE": "los preparativos, antes de la ceremonia", "IGLESIA": "la ceremonia en la iglesia", "FIESTA": "la fiesta"}


def nombra(frase):
    """A quién de los novios nombra la frase como quien sale: {"novia", "novio"}. «Los zapatos de la novia» no la nombra."""
    f = re.sub(r"\b(?:de|del|para|a) (?:la |el |los )?(?:novi[oa]s?|boda)\b(?= *(?:$|[,.;]|en |sobre |y |con ))", " ", str(frase or "").lower())
    if re.search(r"\b(?:novios|reci[eé]n casados|esposos)\b", f):
        return {"novia", "novio"}
    return {x for x in ("novia", "novio") if re.search(r"\b%s\b" % x, f)}


def _der(it):
    return it.get("der") if isinstance(it.get("der"), dict) else {}


def _segundo(it):
    import derivados
    t = derivados._dt(it)
    return t.timestamp() if t is not None else None


def _parte_novia(it):
    """En qué parte de la toma se ve a la novia (0-1), o None si no se midió."""
    f = [x for x in (it.get("ia_tomas") or {}).get("festejada") or [] if isinstance(x, (int, float))]
    return sum(x >= SE_VE for x in f) / float(len(f)) if f else None


def _frase(it):
    """La frase con la que se dudó: la de siempre, sin lo que esta pregunta ya contestó."""
    import metadatos
    ia = it.get("ia") or {}
    return metadatos.frase_de(dict(it, ia={k: v for k, v in ia.items() if k != "quien_es"}))


def duda(it, frase, de_la_mama=()):
    """Por qué no es de fiar que la frase nombre a los novios ("" si lo es): ningún testigo sostiene al que nombra."""
    d, dice, parte = _der(it), nombra(frase), _parte_novia(it)
    if not dice or d.get("sub_firme") or it.get("tipo") != "video" or parte is None:
        return ""
    cara = set(d.get("pareja") or ())
    if "novia" in dice and "novia" not in cara and parte < CASI_NUNCA and "novio" not in cara:
        return "la novia casi no se ve y no se reconoce a ninguno de los dos"
    if "novio" not in dice or "novio" in cara:
        return ""
    if it.get("momento") == "MAQUILLAJE":
        return "antes de la ceremonia, y al novio no se le reconoce"
    if it.get("momento") == "FIESTA" and _cerca(it, de_la_mama, BAILES_S):
        return "entre los bailes con la familia, y al novio no se le reconoce"
    return ""


def _cerca(it, otras, segundos):
    t = _segundo(it)
    return t is not None and any(abs(t - x) <= segundos for x in otras)


def _de_la_mama(items):
    """Los segundos de las tomas en que el novio baila con su mamá."""
    return [t for t in (_segundo(v) for v in items if v.get("tipo") == "video" and _der(v).get("sub") == "baile con la mamá") if t]


def dudosas(items):
    """[(toma, frase, por qué)] de las que hay que preguntar otra vez, en orden de hora. Las ya contestadas, no."""
    vids = sorted((it for it in items if it.get("tipo") == "video" and not it.get("error") and it.get("ia")),
                  key=lambda i: str(i.get("hora") or ""))
    out, baile = [], _de_la_mama(vids)
    for it in vids:
        if it.get("descartar"):
            continue
        frase = _frase(it)
        por = duda(it, frase, baile)
        q = (it.get("ia") or {}).get("quien_es") or {}
        if por and not (q.get("v") == V and q.get("de") == frase):
            out.append((it, frase, por))
    return out[:TOPE]


def referencias(items):
    """(foto de los novios juntos, foto de la novia entrando con quien la entrega), o None donde no haya. De las fotos."""
    fotos = [i for i in items if i.get("tipo") == "foto" and not i.get("descartar") and os.path.exists(str(i.get("ruta") or ""))]
    juntos, entrada = [], []
    for i in fotos:
        d = _der(i)
        cara, n = set(d.get("pareja") or ()), int(d.get("n_caras") or 0)
        clara = (3 if d.get("miran") == "camara" else 0) + (2 if n <= 3 else 0) + float(i.get("cara_alto") or 0)
        if cara == {"novia", "novio"} and i.get("momento") in ("IGLESIA", "FIESTA"):
            juntos.append((clara, i))
        elif cara == {"novia"} and i.get("momento") == "IGLESIA" and d.get("sub") == "entrada" and 2 <= n <= 6:
            entrada.append((clara, i))
    mejor = lambda xs: max(xs, key=lambda x: x[0])[1] if xs else None
    return mejor(juntos), mejor(entrada)


def _vecinas(it, items):
    """(lo de justo antes, lo de justo después): las frases de las tomas vecinas del mismo momento."""
    t, antes, despues = _segundo(it), None, None
    if t is None:
        return "", ""
    for v in items:
        if v is it or v.get("tipo") != "video" or v.get("momento") != it.get("momento") or v.get("descartar"):
            continue
        t2 = _segundo(v)
        if t2 is None or abs(t2 - t) > VECINO_S or not (v.get("ia") or {}):
            continue
        if t2 < t and (antes is None or t2 > antes[0]):
            antes = (t2, v)
        elif t2 > t and (despues is None or t2 < despues[0]):
            despues = (t2, v)
    return tuple(_frase(x[1])[:110] if x else "" for x in (antes, despues))


def _tiempos(it):
    """Los cuadros que se le enseñan: repartidos por la toma, lejos de lo que ya se sabe que es malo."""
    dur = float(it.get("dur") or 0)
    malos = {round(float(c[0]), 1) for c in ((it.get("ia") or {}).get("detalle") or {}).get("cuadros") or [] if len(c) == 2 and c[1] != "bien"}
    out = [dur * (k + 0.5) / CUADROS for k in range(CUADROS)]
    return [t if not any(abs(t - m) < 0.6 for m in malos) else min(dur - 0.2, t + 0.9) for t in out]


def preguntar(it, frase, items, refs, base=None, log=None):
    """{"novia", "novio", "acompana", "que_pasa"} de esa toma, None si contestó algo roto y False si no contestó."""
    import vision_ia
    nombre = vision_ia.MODELO_GEMMA if base else vision_ia.modelo(log)
    if not nombre:
        return False
    imgs, dichas = [], []
    juntos, entrada = refs
    a = vision_ia._foto(juntos["ruta"], LADO) if juntos else None
    b = vision_ia._foto(entrada["ruta"], LADO) if entrada else None
    if not a:
        return False
    imgs.append(a)
    dichas.append("La imagen 1 es la referencia: la novia y el novio ese día.")
    if b:
        imgs.append(b)
        dichas.append("La imagen 2: la novia entrando a la iglesia con quien la entrega (casi siempre su papá), que NO es el novio.")
    n = 0
    for f in vision_ia.cuadros(it["ruta"], _tiempos(it), LADO):
        try:
            x = f.result()
        except Exception:
            x = None
        if x:
            imgs.append(x)
            n += 1
    if n < 2:
        return False
    antes, despues = _vecinas(it, items)
    texto = PROMPT % {"refs": " ".join(dichas), "n": n, "hora": "a las " + str(it.get("hora") or "")[11:16],
                      "momento": MOMENTO.get(it.get("momento"), "en el evento"), "frase": frase,
                      "antes": " Justo antes: «%s»." % antes if antes else "",
                      "despues": " Justo después: «%s»." % despues if despues else ""}
    cuerpo = {"model": nombre, "stream": False, "format": FORMATO, "keep_alive": "10m",
              "options": {"temperature": 0, "num_predict": 140, "num_ctx": vision_ia.NUM_CTX},
              "messages": [{"role": "user", "content": texto, "images": imgs}]}
    pedir = (lambda c: vision_ia._pedir_uno("/api/chat", c, timeout=300.0, base=base)) if base else \
        (lambda c: vision_ia._pedir("/api/chat", c, timeout=300.0))
    try:
        d = json.loads(pedir(cuerpo)["message"]["content"])
    except (OSError, TimeoutError):
        return False
    except Exception:
        return None
    return d if isinstance(d, dict) and str(d.get("que_pasa") or "").strip() else None


def lo_dicho(d, it, frase, de_la_mama=()):
    """Lo que se guarda de su respuesta. La frase nueva, solo si es de fiar: no sale ninguno de los dos, o habla de la novia con
    otro hombre (o de ella arreglándose, antes de la ceremonia). Si no, la de antes vale."""
    novia, novio = bool(d.get("novia")), bool(d.get("novio"))
    q = {"v": V, "de": frase, "novia": novia, "novio": novio, "acompana": str(d.get("acompana") or "nadie")}
    nueva = " ".join(str(d.get("que_pasa") or "").split()).strip(" .«»\"")
    dice = nombra(nueva)
    if len(nueva.split()) < 4 or (novia and novio):
        return q
    if not novia and not novio:
        vale = not dice and not re.search(r"\bpareja\b", nueva, re.I)
    else:
        vale = novia and dice == {"novia"} and (it.get("momento") == "MAQUILLAJE" or bool(re.search(r"\bhombre\b", nueva, re.I)))
    if not vale:
        return q
    if novia and it.get("momento") == "FIESTA" and re.search(r"\bbail", nueva, re.I) and _cerca(it, de_la_mama, PAPA_S):
        nueva = "La novia baila con su papá"              # pegado al del novio con su mamá, ella sola con otro hombre en la pista
    q["que_pasa"] = nueva[:1].upper() + nueva[1:]
    return q


def revisar(items, guardar, log=print):
    """Pregunta por las dudosas y deja la respuesta en su ia["quien_es"]. guardar(toma): para que quede en la caché. Devuelve
    cuántas frases cambiaron. Solo con la IA grande, y nunca con la persona esperando (lo decide quien llama)."""
    if not _mejora(3097):
        return 0
    import metadatos
    if str(metadatos._tipo_evento() or "").lower() != "boda":
        return 0
    pend = dudosas(items)
    if not pend:
        return 0
    refs = referencias(items)
    import vision_ia
    if not refs[0] or not vision_ia.solo_grande() or not (vision_ia.modelo(log) and vision_ia.grande()):
        return 0
    import time
    from concurrent.futures import ThreadPoolExecutor
    t0, mama, n = time.time(), _de_la_mama(items), 0

    def una(x):
        rutas.revisar_parada()
        return x, preguntar(x[0], x[1], items, refs, log=log)
    with ThreadPoolExecutor(2) as ex:
        for (it, frase, _por), d in ex.map(una, pend):
            if d is False:                                # no contestó: la próxima vez
                continue
            q = lo_dicho(d, it, frase, mama) if d else {"v": V, "de": frase}
            it["ia"] = dict(it.get("ia") or {}, quien_es=q)
            guardar(it)
            n += bool(q.get("que_pasa"))
    if log:
        log("¿Son los novios? %d tomas dudosas, preguntadas otra vez en %.0f s: %d no lo eran y su frase cambió." % (
            len(pend), time.time() - t0, n))
    return n

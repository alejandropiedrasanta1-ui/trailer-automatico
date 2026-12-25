# -*- coding: utf-8 -*-
"""
escena_texto.py - (23-dic, mejoras 2790 y 2791) QUÉ SE VE debajo de un texto, para que ninguna frase ni título diga otra cosa.

VISTO en los videos que la persona recibió de su boda del 14-nov: «El pastel» sobre el ramo, «La salida» sobre la ENTRADA
a la recepción, «Que la fiesta nunca termine» y «Brindemos por el amor» sobre los novios arrodillados en la bendición de
la casa, «El brindis» sobre gente bailando, y «Bailar contigo toda la vida» que empezaba en el baile y seguía sobre una
camioneta. Cada frase salía de la lista de su momento del día (FIESTA = desde que salen de la iglesia) y las generales iban
«con todo»; cada título, de UNA palabra de la IA.

Aquí la escena de un plano sale de varios testigos, y solo de los segundos que se usan: lo que la IA grande escribió de cada
cuadro (ia.instantes_dicho), sus marcas (ia.instantes), CLIP (ia_tomas.clave), X-CLIP (acciones), lo que dijo de la toma
entera (ia.detalle, ia.escena), el capítulo con testigos (der.sub) y las tomas de al lado (la bendición en la casa). Si no
se ponen de acuerdo, no se sabe (None): ahí no va ningún título, y de frases solo las que valen con todo.
No lee videos ni usa la tarjeta: solo lo ya analizado.
"""
import re
import unicodedata

VE_MIN = 1.5            # lo que hace falta para dar una escena por vista (un testigo y medio)…
VE_GANA = 0.5           # …y lo que tiene que sacarle a la segunda
TITULO_MIN = 1.75       # para ponerle título, un poco más
CORREGIR_MIN = 2.25     # y para cambiar el título por el de lo que de verdad se ve, más todavía
PLANO_MIN_S = 0.5       # un plano que asoma menos que esto bajo el texto (el fundido) no cuenta
MARGEN_S = 1.5          # los cuadros mirados hasta aquí a los lados del trozo cuentan
VECINAS_S = 1200.0      # la bendición en la casa: tomas del mismo lugar a menos de esto
FRASE_MIN_S = 5.0       # una frase se acorta hasta esto antes que cruzar a otra escena

# lo que dice la IA (palabras) -> escena
PALABRAS = (("vals", r"\bvals\b|primer baile"), ("baile", r"\bbail"), ("brindis", r"\bbrind|\bcopas?\b|champ[a]?an"),
            ("pastel", r"\bpastel"), ("ramo", r"(lanz|tir|avient)\w* (el|su) ramo"), ("liga", r"\bliga\b"),
            ("bendicion", r"\bbendi|arrodill|de rodillas|agua bendita|cabeza (baja|inclinada)|mirada baja|\brez|\borand|"
                          r"\britual\b|(en|sobre) la cabeza"),
            ("salida", r"\bsal(en|iendo|ida)\b"),
            ("entrada", r"\bentra(n|ndo|da)\b|\bporton\b|bajo (cortinas|telas)|caminan(do)? hacia la camara"),
            ("anillos", r"\banillo"), ("votos", r"\bvotos\b|(tomandose|tomados|dandose|dan) (de )?las manos"),
            ("misa", r"\baltar\b|sacerdote|iglesia|oficiante"), ("palabras", r"\bhabla|microfono|discurso"),
            ("comida", r"\bcomiendo|\bcenando|banquete"), ("preparativos", r"maquill|\bpein|\barregla|zapat|perfume|accesorio|\bvelo\b"))
# las marcas de la IA, de CLIP y de X-CLIP -> escena
MARCA = {"primer_baile": "vals", "primer baile": "vals", "vals": "vals", "baile": "baile", "sorpresa": "sorpresa",
         "baile_sorpresa": "sorpresa", "hora loca": "hora loca", "hora_loca": "hora loca", "brindis": "brindis",
         "pastel": "pastel", "ramo": "ramo", "liga": "liga", "bendicion": "bendicion", "entrada": "entrada",
         "salida": "salida", "anillos": "anillos", "votos": "votos", "beso": "beso", "lazo": "lazo", "arras": "arras",
         "firma": "firma", "discurso": "palabras", "velas": "velas", "corona": "corona", "coronacion": "corona",
         "zapatillas": "zapatillas", "zapatilla": "zapatillas", "muneca": "muneca", "ultima_muneca": "muneca",
         "maquillaje": "preparativos", "baile libre": "baile", "coronación": "corona", "última muñeca": "muneca",
         "bendición": "bendicion", "comida": "comida", "lectura": "misa"}
GRUPO = {"vals": "baile", "sorpresa": "baile", "hora loca": "baile", "anillos": "misa", "votos": "misa", "beso": "misa",
         "lazo": "misa", "arras": "misa", "firma": "misa"}
SOLO_FIESTA = {"vals", "baile", "sorpresa", "hora loca", "brindis", "pastel", "ramo", "liga", "velas", "corona",
               "zapatillas", "muneca", "comida"}
SOLO_IGLESIA = {"votos", "anillos", "lazo", "arras", "firma", "misa"}

# una frase que nombra o da por hecho algo -> las escenas sobre las que puede ir (las demás frases, con todo)
# («fiesta» = se ve fiesta, sin saber cuál; «manana» = en la casa, antes de la ceremonia, sin que nadie se arregle)
FESTIVAS = {"baile", "ramo", "brindis", "liga", "fiesta"}
SERIAS = {"bendicion", "misa", "palabras", "pastel", "comida"}
PIDE = ((r"\bvals\b", {"vals"}), (r"\bbail", {"baile"}), (r"\bbrind", {"brindis"}), (r"\bpastel\b", {"pastel"}),
        (r"comience la fiesta|\ba celebrar\b", FESTIVAS | {"entrada"}),
        (r"(?<!comience la )fiesta|(?<!\ba )celebr|\breir\b|\brisas\b", FESTIVAS),
        (r"\bnoche\b", FESTIVAS | {"entrada", "pastel"}),
        (r"\baltar\b|tod[oa]s? list|list[oa]s? para|nervios|cada detalle|a punto de|pequenos detalles",
         {"preparativos"}), (r"comienzo de|asi empieza", {"preparativos", "manana"}),
        (r"amor es paciente|dos almas|si, para toda|\bfe\b|\bdios\b|bendic|bendec", {"misa", "salida", "bendicion"}))
# frases propias de lo que se ve, antes que las del momento (van con las mismas reglas: «noche», solo de noche)
FRASES = {"boda": {"bendicion": ("Con la bendición de nuestra familia", "Una bendición para toda la vida",
                                 "De la mano de quienes más nos quieren", "Bendecidos desde hoy"),
                   "entrada": ("Recién casados", "Aquí empieza nuestra vida juntos"),
                   "salida": ("Recién casados",), "pastel": ("El momento más dulce",)},
          "xv": {"bendicion": ("Con la bendición de mi familia", "Una bendición para mi nueva etapa"),
                 "entrada": ("Llegó mi gran noche",), "pastel": ("El momento más dulce",)}}
# la clave de un momento en vivo (build_trailers.TITULO_VIVO) -> la escena que tiene que verse
TITULO = {"baile": "baile", "vals": "vals", "discurso": "palabras", "mensajes": "palabras"}
CORREGIDO = ("entrada", "salida", "ramo", "pastel", "brindis", "bendicion", "baile")


def _st(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "").lower()) if unicodedata.category(c) != "Mn")


def _grupo(e, momento):
    if e in ("entrada", "bendicion") and momento == "IGLESIA":
        return "misa"                                # caminar por el pasillo y la bendición son parte de la ceremonia
    return GRUPO.get(e, e)


def _de_palabras(texto):
    t = _st(texto).replace("pista de baile", "pista")
    out = {e for e, patron in PALABRAS if re.search(patron, t)}
    if "misa" in out and re.search(r"\bsal(en|iendo|ida)\b|(frente a|afuera de|fuera de) (la|una) iglesia", t) and \
            not re.search(r"\baltar\b|sacerdote|oficiante", t):
        out.discard("misa")                          # «salen de la iglesia» no es la misa
        out.add("salida")
    return out


def _bendice(it):
    """0-1: cuánto dicen CLIP y X-CLIP que en esta toma se bendice a alguien."""
    ac = [x for x in ((it.get("acciones") or {}).get("top") or []) if len(x) > 1]
    parte = sum(1 for x in ac if x[1] == "bendicion") / float(len(ac)) if ac else 0.0
    clip = sum(1 for x in ((it.get("ia_tomas") or {}).get("clave") or []) if x[1] == "bendicion")
    return min(1.0, max(parte if len(ac) > 1 else 0.0, clip / 4.0))


def _hora(it):
    m = re.search(r"T(\d+):(\d+):(\d+)", str((it or {}).get("hora") or ""))
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else None


_VECINAS = {}


def poner_tomas(items):
    """Las tomas del evento (una vez por armado): dónde y a qué hora se bendice fuera de la iglesia."""
    _VECINAS.clear()
    _HECHO.clear()
    for it in items or ():
        if it.get("tipo") == "video" and it.get("momento") == "FIESTA" and _bendice(it) >= 0.5 and _hora(it) is not None:
            _VECINAS.setdefault((it.get("der") or {}).get("lugar"), []).append(_hora(it))


def _entre_bendiciones(it):
    """¿Hay al menos dos bendiciones en su mismo lugar y a su misma hora? (la casa, antes de la fiesta)"""
    lugar, h = (it.get("der") or {}).get("lugar"), _hora(it)
    if lugar is None or h is None:
        return False
    return sum(1 for x in _VECINAS.get(lugar) or () if abs(x - h) <= VECINAS_S) >= 3


_HECHO = {}             # lo ya mirado de cada trozo (se prueban cientos de sitios por texto)


def testigos(it, a=None, b=None):
    """{escena: fuerza} de lo que se ve en esa toma entre los segundos a y b (None = entera, o una foto)."""
    clave = ((it or {}).get("ruta"), None if a is None else round(a, 1), None if b is None else round(b, 1))
    if clave not in _HECHO:
        _HECHO[clave] = _testigos(it, a, b)
    return _HECHO[clave]


def _testigos(it, a=None, b=None):
    it = it or {}
    mom, ia, out = it.get("momento") or "", it.get("ia") or {}, {}
    a, b = (-1e9, 1e9) if a is None else (a - MARGEN_S, b + MARGEN_S)

    def suma(e, f):
        if not e or f <= 0 or (mom != "FIESTA" and e in SOLO_FIESTA):
            return
        if mom == "FIESTA" and e in SOLO_IGLESIA:
            if e in ("votos", "misa"):               # la pareja quieta y seria en la casa: la IA la llama «votos»
                e, f = "bendicion", 0.4 * f
            else:
                return
        out[e] = out.get(e, 0.0) + f

    def parte(listas, peso):                         # cada escena, por la parte de los cuadros mirados en que sale
        for e in {x for l in listas for x in l}:
            suma(e, peso * sum(1 for l in listas if e in l) / float(len(listas)))
    dicho = []
    for t, x in (ia.get("instantes_dicho") or {}).items():
        try:
            dicho.append((float(t), x[1]))
        except (TypeError, ValueError, IndexError):
            pass
    cerca = [d for t, d in dicho if a <= t <= b]
    if not cerca and dicho and a > -1e8:
        t, d = min(dicho, key=lambda x: abs(x[0] - (a + b) / 2.0))
        cerca = [d] if abs(t - (a + b) / 2.0) <= 6.0 else []
    if cerca:
        parte([_de_palabras(d) for d in cerca], 1.0)

    def marcas(lista, minimo):
        por = {}
        for x in lista or ():
            try:
                if a <= float(x[0]) <= b and float(x[2] if len(x) > 2 and x[2] is not None else 1.0) >= minimo:
                    por.setdefault(round(float(x[0]), 1), set()).add(MARCA.get(str(x[1]).lower()))
            except (TypeError, ValueError, IndexError):
                pass
        return por
    ins = []
    for x in ia.get("instantes") or ():
        try:
            if a <= float(x[0]) <= b:
                ins.append({MARCA.get(str(e).lower()) for e in x[1] or ()})
        except (TypeError, ValueError, IndexError):
            pass
    if ins:
        parte([{e for e in l if e} for l in ins], 0.7)
    clip = marcas((it.get("ia_tomas") or {}).get("clave"), 0.65)
    if clip:
        pasos = max(1.0, (min(b, float(it.get("dur") or 2.0)) - max(a, 0.0)) / float((it.get("ia_tomas") or {}).get("paso")
                                                                                    or 2.0)) if a > -1e8 else len(clip)
        for e in {x for l in clip.values() for x in l}:
            suma(e, min(1.0, 1.2 * sum(1 for l in clip.values() if e in l) / pasos))
    acc = marcas((it.get("acciones") or {}).get("top"), 0.36)
    if acc:
        for e in {x for l in acc.values() for x in l}:
            suma(e, (0.5 if e == "entrada" else 0.8) * sum(1 for l in acc.values() if e in l) / len(acc))
    det = ia.get("detalle") if isinstance(ia.get("detalle"), dict) else {}
    corta = 1.0 if float(it.get("dur") or 0) <= 60.0 or a <= -1e8 else 0.7      # lo de la toma ENTERA, menos si es larga
    suma(MARCA.get(str(det.get("clave") or "").lower()), corta)
    for e in _de_palabras(det.get("que_pasa")):
        suma(e, 0.5 * corta)
    for e in _de_palabras(ia.get("escena")):
        suma(e, 0.3 * corta)
    d = it.get("der") or {}
    suma(MARCA.get(str(d.get("sub") or "").lower()), 0.5 if d.get("sub_por") in ("testigos", "accion") else 0.2)
    # (VISTO en el de 30 min de la boda 62: los novios de la mano diciendo sus votos se quedaban sin «Los votos», 1,53 de 1,75)
    # lo que se OYE ahí también es testigo
    if any(pa.get("tipo") in ("VOTOS", "DECLARACION") and float(pa.get("ini") or 0.0) <= b and float(pa.get("fin") or 0.0) >= a
           for pa in it.get("pasajes") or ()):
        suma("votos", 0.5)
    if mom == "IGLESIA":
        suma("misa", 0.8)
    elif mom == "MAQUILLAJE":
        suma("preparativos", 0.9 + (0.7 if det.get("fase") == "preparativos" else 0.0))
    elif mom == "FIESTA" and _entre_bendiciones(it):
        suma("bendicion", 1.2)
        for e in ("pastel", "brindis", "comida"):    # (VISTO) los platos con flores de la bendición: «cortan el pastel»
            if e in out:
                out[e] *= 0.6
    if out.get("vals"):                              # un vals también es bailar
        out["baile"] = out.get("baile", 0.0) + out["vals"]
    if it.get("tipo") == "dron" and mom == "FIESTA":
        out = {e: 0.5 * f for e, f in out.items()}
    return out


AUN_NO = ("salida de la casa", "antes de la ceremonia")      # (escenas_dia) nadie se ha casado todavía


def escena(it, a=None, b=None):
    """(escena, {testigos}) que se ve ahí, o (None, …) si no se sabe. La escena es la del grupo («baile» para el vals)."""
    t = testigos(it, a, b)
    # (VISTO en la boda 62: la 013 y el dron 002, ella saliendo de su casa a las 15:42, eran «salida» y su frase, «Recién casados»)
    # la hora y el lugar ya dijeron que es antes de la ceremonia: ni la salida de la iglesia ni la misa
    if (((it or {}).get("der") or {}).get("escena") or {}).get("nombre") in AUN_NO:
        return "manana", t
    mom, por = (it or {}).get("momento") or "", {}
    for e, f in t.items():
        g = _grupo(e, mom)
        por[g] = max(por.get(g, 0.0), f)
    orden = sorted(por.items(), key=lambda x: -x[1])
    if not orden or orden[0][1] < VE_MIN or (len(orden) > 1 and orden[0][1] - orden[1][1] < VE_GANA):
        if mom == "IGLESIA" and orden and orden[0][0] in ("misa", "salida") and orden[0][1] >= 1.0:
            return orden[0][0], t                    # en la iglesia, entre la misa y la salida las frases son las mismas
        # (VISTO: el ramo de la 074, entre «ramo», «baile» y «entrada») todo es de fiesta y nada es solemne: «fiesta»
        festivo = sum(f for g, f in por.items() if g in FESTIVAS)
        if mom == "FIESTA" and festivo >= 1.6 and all(f < 0.5 for g, f in por.items() if g in SERIAS):
            return "fiesta", t
        return ("manana" if mom == "MAQUILLAJE" else None), t
    return orden[0][0], t


# ------------------------------------------------------------------ los planos que hay debajo de un texto
def linea(zonas):
    """[(inicio, fin, pieza, de apoyo)] en cuadros de todas las piezas del video (las de encima, después)."""
    out = []
    for _n, z0, _z1, piezas in zonas:
        pos = z0
        for p in piezas or ():
            out.append((pos, pos + p["dur_f"], p, False))
            for off, q in p.get("cortes_vivo") or ():
                out.append((pos + off, pos + off + q["dur_f"], q, True))
            pos += p["dur_f"]
    return out


def debajo(planos, a, b, fps):
    """[(toma, segundo, segundo final, s que se ve)] de lo que se VE entre los cuadros a y b (lo de apoyo tapa)."""
    bordes = sorted({a, b} | {x for p in planos for x in p[:2] if a < x < b})
    out = []
    for x0, x1 in zip(bordes, bordes[1:]):
        aqui = [p for p in planos if p[0] <= x0 < p[1]]
        if not aqui:
            continue
        i0, _i1, p, _ap = next((q for q in aqui if q[3]), aqui[0])
        it, s = p.get("item") or {}, (x1 - x0) / float(fps)
        if p.get("tipo") == "foto" or it.get("tipo") == "foto" or p.get("ini") is None:
            out.append((it, None, None, s))
            continue
        vel = float(p.get("vel") or 1.0)
        out.append((it, float(p["ini"]) + (x0 - i0) / float(fps) * vel, float(p["ini"]) + (x1 - i0) / float(fps) * vel, s))
    return [x for x in out if x[3] >= PLANO_MIN_S] or out


def _cerca(x, y):
    """¿Dos planos de la misma toma, o del mismo rato, lugar y momento del día?"""
    if x.get("ruta") == y.get("ruta"):
        return True
    h, k = _hora(x), _hora(y)
    lx, ly = (x.get("der") or {}).get("lugar"), (y.get("der") or {}).get("lugar")
    return x.get("momento") == y.get("momento") and h is not None and k is not None and abs(h - k) <= 420.0 and \
        (lx is None or ly is None or lx == ly)


def una_escena(ves):
    """(vale, escena): si todo lo que se ve debajo es UNA escena (un texto nunca cruza de una a otra)."""
    if not ves:
        return False, None
    es = [escena(it, s0, s1)[0] for it, s0, s1, _d in ves]
    momentos = {it.get("momento") for it, _a, _b, _d in ves}
    if len(momentos) > 1:
        return False, None
    sabidas = {e for e in es if e and e != "fiesta"}
    if len(sabidas) > 1:
        return False, None
    if (None in es or "fiesta" in es) and any(not _cerca(ves[0][0], v[0]) for v in ves[1:]):
        return False, None
    if len(sabidas) == 0 or None in es or "fiesta" in es:
        for (x, a0, b0, _d), (y, a1, b1, _e) in zip(ves, ves[1:]):   # lo que más se ve en uno, algo tiene que verse en el otro
            if x.get("ruta") != y.get("ruta"):       # (VISTO: del ramo a los hombres que bailan en la misma carpa)
                tx, ty = testigos(x, a0, b0), testigos(y, a1, b1)
                if any(t and u.get(max(t, key=t.get), 0.0) < 0.5 <= max(t.values()) for t, u in ((tx, ty), (ty, tx))):
                    return False, None
    if "fiesta" in es and None not in es:
        return (True, "fiesta") if sabidas <= FESTIVAS else (False, None)
    return True, (es[0] if None not in es else None)


def _de_noche(ves):
    return all((it.get("der") or {}).get("luz_dia") in (None, "", "noche") and (_hora(it) is None or not 6 <= _hora(it) // 3600
                                                                                 < 18) for it, _a, _b, _d in ves)


def _entre(it, a, b, escenas):
    """No se sabe cuál es, pero todas las que pueden ser están en `escenas` (entre «ramo» y «entrada»: «¡A celebrar!»)."""
    mom, t = (it or {}).get("momento") or "", testigos(it, a, b)
    tope = max(t.values(), default=0.0)
    return tope >= VE_MIN and all(_grupo(e, mom) in escenas for e, f in t.items() if f >= tope - VE_GANA)


def _con_gente(it):
    ia = (it or {}).get("ia") or {}
    det = ia.get("detalle") if isinstance(ia.get("detalle"), dict) else {}
    t = " ".join([str(ia.get("escena") or ""), str(det.get("que_pasa") or "")] + [str(x) for x in ia.get("etiquetas") or ()])
    return bool(re.search(r"famili|invitad|grupo|cortejo|amig|acompan|padrin|gente|personas", _st(t)))


def va(frase, ves, e=None):
    """¿La frase va con lo que se ve? (e = la escena de una_escena; None = no se sabe: solo las que valen con todo)"""
    t = _st(frase)
    for patron, escenas in PIDE:
        if not re.search(patron, t):
            continue
        if "vals" in escenas:
            if e != "baile" or any(testigos(it, a, b).get("vals", 0.0) < 1.0 for it, a, b, _d in ves):
                return False
        elif e not in escenas and not (e is None and all(_entre(it, a, b, escenas) for it, a, b, _d in ves)):
            return False
        if "noche" in patron and not _de_noche(ves):
            return False
    if re.search(r"rodead[oa]s? de quien|toda la familia", t) and not all(_con_gente(it) for it, _a, _b, _d in ves):
        return False                                 # (VISTO: ella sola con el padre ante el altar)
    return True


def frase(ves, lista, usadas, tipo, extra=None, otras=(), largo_max=None):
    """La frase para lo que se ve en `ves` (debajo): la propia de esa escena, la que la nombra o una que vale con todo;
    None si ninguna (mejor sin frase). extra(frase) -> bool: lo que además pide el programa. otras: las que ya salieron
    en otra plantilla de este armado (se dejan para el final)."""
    ok, e = una_escena(ves)
    if not ok:
        return None
    mom = ves[0][0].get("momento")
    propias = [f for f in (FRASES.get(tipo) or {}).get(e) or () if not (e == "salida" and mom != "IGLESIA")
               and not (e == "entrada" and mom == "IGLESIA")]
    nombran = [f for f in lista if e and any(re.search(p, _st(f)) and e in es for p, es in PIDE)]
    todas = list(dict.fromkeys(propias + nombran + list(lista)))
    for quita in (set(usadas) | set(otras), set(usadas)):
        for f in todas:
            if f not in quita and (largo_max is None or len(f) <= largo_max) and va(f, ves, e) and \
                    (extra is None or f in propias or any(re.search(p, _st(f)) for p, _es in PIDE) or extra(f)):
                return f
    return None


def titulo(clave, ves, nombre, nombres, ya=()):
    """(título, clave) para lo que se ve en `ves`, o None: el de la clave si TODO lo que se ve lo muestra; si no, el de lo
    que de verdad se ve (nombres: clave -> título) cuando está muy claro."""
    ok, e = una_escena(ves)
    if not ok or e is None:
        return None
    mom = ves[0][0].get("momento")
    ts = [testigos(it, a, b) for it, a, b, _d in ves]
    pide = TITULO.get(clave, clave)
    if nombre and _grupo(pide, mom) == e and min(t.get(pide, 0.0) for t in ts) >= TITULO_MIN and \
            not (pide == "salida" and mom != "IGLESIA"):
        return nombre, clave
    if e in CORREGIDO and e not in ya and nombres.get(e) and not (e == "salida" and mom != "IGLESIA") and \
            min(t.get(e, 0.0) for t in ts) >= (TITULO_MIN if _grupo(pide, mom) == e else CORREGIR_MIN):
        return nombres[e], e
    return None


def acto_va(textos, ves, largo=False):
    """¿El «acto» fijo de la plantilla («¡A celebrar!», «Para siempre») va con lo que se ve? En los largos, además, sobre
    una sola escena (en el de 1 min los planos duran 1-2 s)."""
    if not ves:
        return True
    if len({it.get("momento") for it, _a, _b, _d in ves}) > 1 or (largo and not una_escena(ves)[0]):
        return False
    return all(va(t, [v], escena(v[0], v[1], v[2])[0]) for t in textos if t for v in ves)

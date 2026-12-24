# -*- coding: utf-8 -*-
"""
escenas_dia.py - (23-dic, mejora 2787) Qué ESCENA del día es cada toma: preparativos, salida de la casa, entrada a la
iglesia, votos y anillos, salida, bendición en la casa, entrada a la recepción, primer baile, brindis, ramo, liga, pastel,
baile… con su principio y su fin, para que el montaje cuente cada una entera antes de pasar a la siguiente.
VISTO en la boda 62: mirando cada toma SOLA, el novio que lanza la caja a los solteros era «brindis», la bendición en la
casa «pastel» y los bailes con los papás «baile libre». Una escena son tomas SEGUIDAS: aquí se lee el día en orden y se
escoge el reparto que mejor explica todas a la vez (cambiar de escena cuesta; más si las tomas van pegadas), con lo que YA
está analizado (la IA grande, los momentos clave, las acciones, lo que se oye y el lugar por GPS). Ni tarjeta ni archivos.
MEDIDO: 0,01-0,05 s por evento.

  it["der"]["escena"] = {"nombre": "brindis", "n": 9, "ini": "2026-11-14T19:01:35", "fin": "2026-11-14T19:04:56",
                         "fuerza": 2.4}
  n = su lugar en el día (1, 2, 3…): dos ratos de baile separados por el pastel son dos escenas, con su n cada una.
  fuerza = cuánto la muestra ESA toma por sí sola (0 = la tomó de sus vecinas; desde 1, se ve de verdad).
  lista(items) -> las escenas en orden, cada una con sus tomas. Las tomas sin hora fiable («dudoso») no llevan escena.
"""
import datetime
import re
import unicodedata

VACIA = {"MAQUILLAJE": "preparativos", "IGLESIA": "ceremonia", "FIESTA": "fiesta"}    # lo que es si nada dice otra cosa
# en la iglesia hay orden: se llega, se entra, el rito (en el orden que sea) y se sale
ORDEN_IGLESIA = {"antes de la ceremonia": 0, "entrada a la iglesia": 1, "salida de la iglesia": 3}
UNA_VEZ = ("entrada a la recepción", "primer baile", "vals", "ramo", "liga", "pastel", "brindis", "última muñeca",
           "zapatilla", "coronación", "baile sorpresa", "velas", "piñata")
SOLO = {"boda": ("primer baile", "ramo", "liga", "votos y anillos", "lazo"),
        "xv": ("vals", "última muñeca", "zapatilla", "coronación", "baile sorpresa"),
        "cumpleanos": ("velas", "piñata")}                   # (VISTO: CLIP ve «velas» en los centros de mesa de unos XV)
# la entrada y la salida se cortan donde dejan de verse: lo de más allá son abrazos, fotos y gente esperando
PUNTAS = {"entrada a la iglesia": "antes de la ceremonia", "salida de la iglesia": "después de la ceremonia"}
# escenas que son un rato de otra: en los votos también se ve el altar, y en la hora loca, bailar. Lo que dice la grande
# suma a la chica si la chica se ve (VISTO: los anillos perdían contra «ceremonia» y la hora loca contra «baile»)
DENTRO_DE = {"votos y anillos": "ceremonia", "lazo": "ceremonia", "firma": "ceremonia", "hora loca": "baile",
             "primer baile": "baile", "vals": "baile", "baile sorpresa": "baile"}
SIGUE_S = 240                 # los bailes con los papás van pegados al primer baile: a no más de esto uno de otro
PAUSA_LARGA_S = 45 * 60       # la misma escena tras una pausa así es otra escena (el baile de antes y el de después de cenar)
VUELVE_S = 20 * 60            # lo que pasa una vez y vuelve a verse más lejos que esto no es eso
LIGA_S = 15 * 60              # la liga va detrás del ramo, a no más de esto
# el subcapítulo de derivados, la palabra de la 12B, las acciones de X-CLIP y los momentos de CLIP -> la escena
DE_IGLESIA = {"entrada": "entrada a la iglesia", "votos": "votos y anillos", "anillos": "votos y anillos", "lazo": "lazo",
              "salida": "salida de la iglesia", "firma": "firma", "beso": "ceremonia", "bendición": "ceremonia",
              "bendicion": "ceremonia", "lectura": "ceremonia"}
DE_FIESTA = {"entrada": "entrada a la recepción", "primer baile": "primer baile", "primer_baile": "primer baile",
             "vals": "vals", "brindis": "brindis", "comida": "comida", "pastel": "pastel", "ramo": "ramo", "liga": "liga",
             "última muñeca": "última muñeca", "ultima_muneca": "última muñeca", "zapatilla": "zapatilla",
             "coronación": "coronación", "coronacion": "coronación", "baile sorpresa": "baile sorpresa",
             "baile_sorpresa": "baile sorpresa", "velas": "velas", "piñata": "piñata", "pinata": "piñata",
             "hora loca": "hora loca", "hora_loca": "hora loca", "baile libre": "baile", "baile": "baile",
             "discurso": "palabras"}
TEXTO = {
    "IGLESIA": ((r"\b(esperan|espera) .{0,40}(entrada|puerta)|camioneta|vehiculo|\bcarro\b|\bauto\b", "antes de la ceremonia", 1.0),
                (r"\bentra(n|ndo)?\b|hacia el altar", "entrada a la iglesia", 0.6),
                (r"\bsale(n)?\b|\bsaliendo\b|afuera de la iglesia|tras la ceremonia", "salida de la iglesia", 1.2),
                (r"altar|sacerdote|arrodill|oficia", "ceremonia", 0.6)),
    "FIESTA": ((r"\bentra(n|ndo)\b.{0,30}(recepcion|salon|fiesta)|bajo un arco|por un arco", "entrada a la recepción", 1.2),
               (r"\bprimer baile\b", "primer baile", 0.5), (r"\bvals\b", "vals", 0.7),
               (r"\bbrinda(n|ndo)?\b|\bcopas?\b|champan|vino espumoso", "brindis", 1.0),
               (r"\bbanda\b|\bmusicos?\b|saxofon|mariachi|teclado|\ben (el|un) escenario\b", "música en vivo", 1.6),
               (r"\bpastel(es)?\b", "pastel", 1.0), (r"\bramo\b.{0,30}(invitadas|solteras)|lanza el ramo", "ramo", 1.2),
               (r"\b(la|una) liga\b", "liga", 1.5), (r"\bmuneca\b", "última muñeca", 1.2),
               (r"zapatill|zapato.{0,30}(festejada|quinceanera)|(calza|pone).{0,20}zapat", "zapatilla", 1.2),
               (r"(coloca|pone).{0,20}corona|\bcoronacion\b", "coronación", 1.2),
               (r"\bcom(en|iendo)\b|sentados en (las )?mesas", "comida", 0.7),
               (r"\bbaila(n|ndo)?\b", "baile", 0.5))}


def _normal(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _t(it):
    try:
        return datetime.datetime.fromisoformat(str(it["hora"])[:19])
    except (KeyError, TypeError, ValueError):
        return None


def _fin(it):
    return _t(it) + datetime.timedelta(seconds=float(it.get("dur") or 0) if it.get("tipo") != "foto" else 0)


def _parte(lista, dur, paso):
    """{palabra: parte de la toma en que se ve} de [[segundo, palabra, nota]…]."""
    n = max(1.0, float(dur or 0) / float(paso or 2.0))
    out = {}
    for x in lista or ():
        if isinstance(x, (list, tuple)) and len(x) > 1:
            out[str(x[1])] = out.get(str(x[1]), 0) + 1
    return {k: min(1.0, v / n) for k, v in out.items()}


def _vale(nombre, tipo):
    """La escena en ese tipo de evento: en unos XV no hay ramo ni votos, y su primer baile ES el vals (y al revés)."""
    if nombre == "primer baile" and tipo == "xv":
        return "vals"
    if nombre == "vals" and tipo == "boda":
        return "primer baile"
    if any(nombre in s for t, s in SOLO.items() if t != tipo) and nombre not in SOLO.get(tipo, ()) and tipo:
        return None
    return nombre


def _senales(it, tipo):
    """({escena: fuerza}, la fuerza sin las palabras de la 12B: lo que confirman CLIP y las acciones) de UNA toma."""
    mom = it.get("momento")
    if mom not in ("IGLESIA", "FIESTA"):
        return {}, {}
    tabla = DE_IGLESIA if mom == "IGLESIA" else DE_FIESTA
    ia, d = it.get("ia") or {}, it.get("der") or {}
    det = ia.get("detalle") or {}
    f, ven = {}, {}

    def pon(palabra, w, visto=False, directo=False):
        n = _vale(palabra if directo else tabla.get(palabra), tipo) if (directo or palabra in tabla) else None
        if n and w > 0:
            f[n] = f.get(n, 0.0) + w
            if visto:
                ven[n] = ven.get(n, 0.0) + w
    if d.get("sub") and d.get("sub_mom") == mom:
        pon(d["sub"], {"testigos": 1.4, "al lado": 0.8}.get(d.get("sub_por"), 0.6))
    # la 12B llama «votos» a toda pareja ante el altar y «primer baile» a toda pareja que baila: eso, casi nada
    clave = str(det.get("clave") or "")
    pon(clave, {"votos": 0.0, "primer_baile": 0.4, "anillos": 0.5, "brindis": 0.7}.get(clave, 1.0))
    dur = float(it.get("dur") or 0)
    acc = _parte([x for x in (it.get("acciones") or {}).get("top") or () if len(x) < 3 or float(x[2] or 0) >= 0.35], dur,
                 (it.get("acciones") or {}).get("paso") or 4.0)
    for k, p in acc.items():
        pon(k, p * (1.3 if k in ("brindis", "pastel", "vals") else 0.8), True)
    tm = it.get("ia_tomas") or {}
    for k, p in _parte(tm.get("clave"), dur, tm.get("paso")).items():
        if k in ("primer baile", "vals", "baile", "entrada"):
            pon(k, 0.8 * min(1.0, 2 * p), True)
        elif k not in ("abrazo", "beso", "bendicion", "lazo", "votos"):
            pon(k, 1.5 * min(1.0, 2 * p), True)
    for e in ia.get("etiquetas") or ():
        if e not in ("votos", "ramo", "entrada"):            # «ramo» es también el que lleva en la mano
            pon(e, 0.3)
    texto = _normal("%s. %s" % (det.get("que_pasa") or "", ia.get("escena") or ""))
    for patron, nombre, w in TEXTO[mom]:
        if re.search(patron, texto):
            pon(nombre, w, directo=True)
    if mom == "IGLESIA":
        if tuple(d.get("momento_por_voz") or ())[1:2] == ("votos",):
            pon("votos y anillos", 1.0, True, directo=True)
        if det.get("accion") in ("ritual", "hablan"):
            pon("ceremonia", 0.7, directo=True)
        if {"altar", "sacerdote"} & set(ia.get("etiquetas") or ()):
            pon("ceremonia", 0.5, directo=True)
        if det.get("accion") == "caminan":
            pon("entrada a la iglesia", 0.3, directo=True)
            pon("salida de la iglesia", 0.3, directo=True)
    elif det.get("accion") == "bailan" and not ({"hora loca", "primer baile", "vals"} & set(f)):
        pon("baile", 0.5, directo=True)
    # él solo ante los invitados (ni una novia a la vista): si va detrás del ramo es la liga (ver _con_la_liga)
    if mom == "FIESTA" and tipo == "boda" and "novia" not in texto and re.search(r"\bnovio\b|\bhombres?\b", texto) \
            and re.search(r"invitad|\bgrupo\b|hombres bailando", texto):
        f["_el_solo"] = 1.0
    return f, ven


def _con_la_liga(filas):
    """(VISTO en la boda 62: la caja que el novio lanza a los solteros, 5 min después del ramo, era «brindis») Detrás del
    ramo, él solo ante los invitados es la liga."""
    ramo = [_fin(it) for it, f, ven in filas if ven.get("ramo", 0) >= 0.7 and "_el_solo" not in f]
    for it, f, ven in filas:
        if f.pop("_el_solo", None) and any(-60 <= (_t(it) - r).total_seconds() <= LIGA_S for r in ramo):
            f["liga"] = f.get("liga", 0.0) + 1.6
            f.pop("ramo", None)


def _sin_confirmar(filas):
    """Lo que pasa una vez y en ALGUNA toma del evento se ve claro (CLIP o las acciones): donde solo lo dice la palabra
    de la 12B y nada más lo ve, vale poco."""
    claras = {}
    for it, _f, ven in filas:
        for n, w in ven.items():
            if n in UNA_VEZ and w >= 1.0:
                claras.setdefault(n, []).append(_t(it))
    for it, f, ven in filas:
        for n in list(f):
            if n in claras and not ven.get(n) and \
                    min(abs((_t(it) - t).total_seconds()) for t in claras[n]) > VUELVE_S:
                f[n] *= 0.25


def _cuesta(hueco):
    """Cambiar de escena entre dos tomas: pegadas, mucho; tras una pausa, casi nada."""
    return 1.5 if hueco < 60 else 1.1 if hueco < 240 else 0.7 if hueco < 900 else 0.3


def _reparto(filas, mom):
    """El reparto de escenas del tramo de un momento que mejor explica todas sus tomas a la vez (programación dinámica)."""
    vacia = VACIA[mom]
    nombres = sorted({n for _it, f, _v in filas for n in f} | {vacia})
    orden = {n: ORDEN_IGLESIA.get(n, 2) if mom == "IGLESIA" else 0 for n in nombres}

    def nota(f, n):
        w = f.get(n, 0.0)
        return w + (0.35 if n == vacia else 0.0) + (0.8 * f.get(DENTRO_DE[n], 0.0) if n in DENTRO_DE and w >= 0.8 else 0.0)
    mejor = {n: (nota(filas[0][1], n), [n]) for n in nombres}
    for (a, _f, _v), (it, f, _v2) in zip(filas, filas[1:]):
        paso = _cuesta((_t(it) - _fin(a)).total_seconds())
        nuevo = {}
        for n in nombres:
            op = [(v - (0.0 if m == n else paso), m, cam) for m, (v, cam) in mejor.items() if orden[m] <= orden[n]]
            if op:
                v, _m, cam = max(op, key=lambda x: (x[0], x[1] == n))
                nuevo[n] = (v + nota(f, n), cam + [n])
        mejor = nuevo
    return max(mejor.values(), key=lambda x: x[0])[1]


def _de_la_casa(filas):
    """El lugar (GPS) de los preparativos, y desde cuándo hay fiesta en otro lado: lo de la FIESTA en la casa antes de eso
    es la bendición (VISTO en la boda 62: con sahumerio y agua bendita, 17:50 a 18:14)."""
    def lugares(mom):
        c = {}
        for it, _f, _v in filas:
            n = (it.get("der") or {}).get("lugar")
            if it.get("momento") == mom and n is not None:
                c[n] = c.get(n, 0) + 1
        return c
    m, f = lugares("MAQUILLAJE"), lugares("FIESTA")
    if not m or not f:
        return None, None, None
    casa = max(sorted(m), key=m.get)
    otras = [_t(it) for it, _f, _v in filas if it.get("momento") == "FIESTA"
             and (it.get("der") or {}).get("lugar") not in (None, casa)]
    igl = [_t(it) for it, _f, _v in filas if it.get("momento") == "IGLESIA"
           and (it.get("der") or {}).get("lugar") not in (None, casa)]
    return casa, min(otras) if len(otras) >= 3 else None, min(igl) if len(igl) >= 3 else None


def _nombrar(filas, tipo):
    """El nombre de la escena de cada fila, en su orden."""
    casa, sale, iglesia = _de_la_casa(filas)
    nombres = [None] * len(filas)
    for k, (it, _f, _v) in enumerate(filas):
        aqui = casa is not None and (it.get("der") or {}).get("lugar") == casa
        if aqui and it.get("momento") == "FIESTA" and sale is not None and _t(it) < sale:
            nombres[k] = "bendición en la casa"
        elif aqui and it.get("momento") == "IGLESIA" and iglesia is not None and _t(it) < iglesia:
            nombres[k] = "salida de la casa"
        elif it.get("momento") not in VACIA:
            nombres[k] = "sin momento"
        elif it.get("momento") == "MAQUILLAJE":
            nombres[k] = "preparativos"
    k = 0
    while k < len(filas):
        if nombres[k] is not None:
            k += 1
            continue
        j = k
        while j < len(filas) and nombres[j] is None and filas[j][0]["momento"] == filas[k][0]["momento"]:
            j += 1
        nombres[k:j] = _reparto(filas[k:j], filas[k][0]["momento"])
        k = j
    # los bailes con los papás y los padrinos: pegados al primer baile (o al vals), y la 12B ve ahí a la pareja o a ella
    # bailando para todos (VISTO en la boda 62: el novio con su mamá y la novia con su papá, 18:49 a 18:59)
    for k in range(1, len(filas)):
        if nombres[k - 1] in ("primer baile", "vals") and nombres[k] == "baile":
            j, hasta = k, k
            while j < len(filas) and nombres[j] == "baile" and \
                    (_t(filas[j][0]) - _fin(filas[j - 1][0])).total_seconds() <= SIGUE_S:
                j += 1
                if ((filas[j - 1][0].get("ia") or {}).get("detalle") or {}).get("clave") in ("primer_baile", "vals"):
                    hasta = j
            nombres[k:hasta] = [nombres[k - 1]] * (hasta - k)
    for k in range(1, len(filas)):                           # una toma de baile pegada a la hora loca sigue siendo ella
        if nombres[k - 1] == "hora loca" and nombres[k] == "baile" and \
                (_t(filas[k][0]) - _fin(filas[k - 1][0])).total_seconds() <= SIGUE_S:
            nombres[k] = "hora loca"
    # las puntas: una toma que por sí sola no enseña el vals, y a más de SIGUE_S de la última que sí, ya no es el vals
    for n in UNA_VEZ + tuple(PUNTAS):
        for pos in (range(len(filas)), range(len(filas) - 1, -1, -1)):
            ultima = None
            for k in pos:
                if nombres[k] != n:
                    ultima = None if ultima is None or nombres[k] in UNA_VEZ else ultima
                    continue
                it, f, _v = filas[k]
                if f.get(n, 0) >= (1.2 if n in PUNTAS else 0.5):
                    ultima = it
                elif ultima is not None and max((_t(it) - _fin(ultima)).total_seconds(),
                                                (_t(ultima) - _fin(it)).total_seconds()) > SIGUE_S:
                    nombres[k] = PUNTAS.get(n) or ("baile" if f.get("baile", 0) >= 0.5 else "fiesta")
    k = 0
    while k < len(filas):                                    # y un rato en que nadie entra ni sale de verdad, tampoco
        j = k + 1
        while j < len(filas) and nombres[j] == nombres[k]:
            j += 1
        if nombres[k] in PUNTAS and max(filas[x][1].get(nombres[k], 0) for x in range(k, j)) < 1.2:
            nombres[k:j] = [PUNTAS[nombres[k]]] * (j - k)
        k = j
    # lo que pasa una vez: vale su rato más claro; lo que quedó lejos es el baile o la fiesta
    for n in UNA_VEZ:
        ratos = []
        for k, (it, f, _v) in enumerate(filas):
            if nombres[k] == n:
                if ratos and (_t(it) - _fin(filas[ratos[-1][-1]][0])).total_seconds() <= VUELVE_S:
                    ratos[-1].append(k)
                else:
                    ratos.append([k])
        if len(ratos) > 1:
            bueno = max(ratos, key=lambda r: sum(filas[k][1].get(n, 0) for k in r))
            for r in ratos:
                for k in r if r is not bueno else ():
                    f = filas[k][1]
                    nombres[k] = "baile" if f.get("baile", 0) + f.get("primer baile", 0) + f.get("vals", 0) >= 0.5 else "fiesta"
    return nombres


def aplicar(items, tipo=""):
    """Pone it["der"]["escena"] a cada toma, dron y foto con hora fiable. Devuelve cuántas escenas tiene el día."""
    for it in items:
        if isinstance(it.get("der"), dict):
            it["der"].pop("escena", None)
    buenos = [it for it in items if it.get("reloj") != "dudoso" and _t(it) is not None and it.get("origen_hora") != "archivo"]
    vids = sorted((it for it in buenos if it.get("tipo") != "foto"), key=lambda it: (_t(it), it.get("nombre") or ""))
    if not vids:
        return 0
    filas = [(it,) + _senales(it, tipo) for it in vids]
    _con_la_liga(filas)
    _sin_confirmar(filas)
    nombres = _nombrar(filas, tipo)
    escenas = []
    for (it, f, _v), n in zip(filas, nombres):
        e = escenas[-1] if escenas else None
        if e is None or e["nombre"] != n or e["momento"] != it.get("momento") \
                or (_t(it) - e["fin"]).total_seconds() > PAUSA_LARGA_S and n != "preparativos":
            e = {"nombre": n, "momento": it.get("momento"), "ini": _t(it), "fin": _fin(it), "tomas": []}
            escenas.append(e)
        e["fin"] = max(e["fin"], _fin(it))
        e["tomas"].append((it, f.get(n, 1.0 if n in ("preparativos", "salida de la casa", "bendición en la casa") else 0.0)))
    for k, e in enumerate(escenas):
        ficha = {"nombre": e["nombre"], "n": k + 1, "ini": e["ini"].isoformat(timespec="seconds"),
                 "fin": e["fin"].isoformat(timespec="seconds")}
        for it, w in e["tomas"]:
            it.setdefault("der", {})["escena"] = dict(ficha, fuerza=round(w, 1))
    for it in buenos:                                        # cada foto, la escena que se grababa a esa hora en su momento
        if it.get("tipo") != "foto":
            continue
        t = _t(it)
        cerca = [(max((e["ini"] - t).total_seconds(), (t - e["fin"]).total_seconds(), 0.0), k)
                 for k, e in enumerate(escenas) if e["momento"] == it.get("momento")]
        if cerca and min(cerca)[0] <= 600:
            k = min(cerca)[1]
            e = escenas[k]
            it.setdefault("der", {})["escena"] = {
                "nombre": e["nombre"], "n": k + 1, "ini": e["ini"].isoformat(timespec="seconds"),
                "fin": e["fin"].isoformat(timespec="seconds"), "fuerza": 0.0}
    return len(escenas)


def lista(items):
    """[{"n", "nombre", "momento", "ini", "fin", "tomas": [items en orden]}] — las escenas del día, en orden."""
    out = {}
    for it in sorted((i for i in items if ((i.get("der") or {}).get("escena") or {}).get("n")), key=lambda i: str(i["hora"])):
        e = it["der"]["escena"]
        out.setdefault(e["n"], {"n": e["n"], "nombre": e["nombre"], "momento": it.get("momento"), "ini": e["ini"],
                                "fin": e["fin"], "tomas": []})["tomas"].append(it)
    return [out[n] for n in sorted(out)]

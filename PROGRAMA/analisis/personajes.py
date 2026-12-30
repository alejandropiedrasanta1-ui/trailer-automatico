# -*- coding: utf-8 -*-
"""personajes.py - (29-dic, mejora 3298; la persona: «que identifique las personas y los personajes principales y momentos claves, que tenga más
contexto») El reparto del evento: quién es cada cara que se repite, y los momentos clave con su hora, quién sale y su mejor toma.

VISTO en la boda 62: la familia salía como «Persona 3 (de parte del novio)» en 56 archivos, y la novia y el novio repetidos como «Persona 1» y
«Persona 2». Las caras ya estaban reconocidas (caras.py) y de parte de quién vienen también (derivados_personas); faltaba cómo es cada una.

    preguntar(items)   la IA grande mira UNA vez cuatro recortes de cada persona que más sale: hombre o mujer, edad, ropa y oficio (solo si se ve)
    aplicar(items)     sin IA: con eso y con quién sale en las fotos de pocos, quién es. it["der"]["personajes"] = {"Persona 3": "mamá del novio"}
    lineas(items)      PERSONAJES PRINCIPALES y MOMENTOS CLAVE del RESUMEN        hoja(ruta)   sus caras, con su nombre, en una imagen

Papá y mamá no los dice la IA (no puede saberlo): son el hombre y la mujer mayores del mismo lado que más salen juntos con ellos en las fotos de
pocos, y se escribe «probable». A quien no se sabe quién es se le describe: «mujer mayor de vestido morado». Lo contestado queda en
personajes.json con sus archivos: si las caras se vuelven a numerar, se reconoce por ellos. No lanza nunca."""
import collections
import json
import os
import re

import rutas

V = 1
MIN_ARCHIVOS = 6            # con menos, es un invitado más
TOPE = 14                   # personas por evento
FOTOS, MIRA = 4, 9          # recortes que se le enseñan, y fotos en las que se busca su cara más grande
LADO = 384
MISMO = 0.6                 # parte de sus archivos en común para ser la misma persona de la otra vez
POCOS = 6                   # hasta tantas caras: una foto de familia, no de grupo
PADRES_JUNTOS = 3           # veces que salen los dos con ellos en fotos de pocos
SEXOS, EDADES = ("mujer", "hombre"), ("niño", "adolescente", "joven", "adulto", "mayor")
OFICIOS = ("sacerdote o pastor", "fotógrafo o camarógrafo", "músico o cantante", "maquillista o peinadora", "mesero", "dama de honor", "paje o niña de las flores",
           "chambelán", "ninguno")
PROMPT = ("Son %(n)d recortes de fotos de %(fiesta)s. En el CENTRO de todos está la MISMA persona (puede haber otras a los lados: no hables de ellas). "
          "Mira a esa persona en todos y responde SOLO un JSON:\n"
          "\"sexo\": \"mujer\" o \"hombre\" (también si es niña o niño);\n"
          "\"edad\": \"niño\" (menos de 12), \"adolescente\", \"joven\" (18 a 35), \"adulto\" (35 a 55) o \"mayor\" (más de 55);\n"
          "\"ropa\": lo que lleva puesto en la mayoría, de 2 a 6 palabras en español, con su color: \"vestido largo morado\", \"traje gris y corbata roja\";\n"
          "\"oficio\": solo si su ropa o lo que hace lo demuestra (sotana o estola, cámara en la mano, instrumento…); si no, \"ninguno\".")
FORMATO = {"type": "object", "required": ["sexo", "edad", "ropa", "oficio"], "properties": {
    "sexo": {"type": "string", "enum": list(SEXOS)}, "edad": {"type": "string", "enum": list(EDADES)}, "ropa": {"type": "string"},
    "oficio": {"type": "string", "enum": list(OFICIOS)}}}
FIESTAS = {"boda": "una boda", "xv": "una fiesta de quince años", "bautizo": "un bautizo", "graduacion": "una graduación", "cumpleanos": "un cumpleaños"}
_mejora = rutas.mejora


def activo():
    if not _mejora(3298):
        return False
    try:
        import otro
        return not otro.activo()
    except Exception:
        return True


def _tipo():
    import metadatos
    return str(metadatos._tipo_evento() or "").lower()


def _ruta():
    return os.path.join(rutas.ANALISIS, "personajes.json")


def _carpeta():
    return os.path.join(rutas.ANALISIS, "personajes")


def _leer():
    try:
        with open(_ruta(), encoding="utf-8") as f:
            d = json.load(f)
        return [p for p in d.get("personas") or [] if isinstance(p, dict)] if d.get("version") == V else []
    except (OSError, ValueError):
        return []


def _id(it):
    """El archivo, con su nombre de antes y la hora de su cámara: no cambia al renombrarlo ni al ponerla en hora."""
    return "%s|%s" % (it.get("nombre_original") or it.get("nombre"), str(it.get("hora_camara") or it.get("hora"))[:19])


def _gente(items):
    """{persona: [sus archivos]}, de la que más sale a la que menos."""
    g = collections.defaultdict(list)
    for it in items:
        for p in dict.fromkeys(it.get("caras") or ()):
            if isinstance(p, str):
                g[p].append(it)
    return dict(sorted(g.items(), key=lambda x: (-len(x[1]), x[0])))


def _evento(items):
    import derivados_personas
    ev = derivados_personas.evento(items)
    return {p["persona"]: p["papel"] for p in ev.get("pareja") or []}, ev.get("lados") or {}


def _quienes(items):
    pareja, lados = _evento(items)
    g = _gente(items)
    return pareja, lados, g, [p for p in g if p not in pareja and len(g[p]) >= MIN_ARCHIVOS][:TOPE]


def _fichas(guardadas, g, van):
    """{persona: su ficha guardada}, por los archivos en los que sale. Cada ficha es de UNA persona: el papá y la mamá salen siempre en las mismas
    fotos, y con los archivos solos una se llevaba la de la otra (manda entonces el nombre que tenía al preguntarse)."""
    pares = []
    for p in van:
        ids = {_id(i) for i in g[p]}
        for n, f in enumerate(guardadas):
            suyos = set(f.get("archivos") or ())
            comun = len(ids & suyos)
            if comun >= 3 and comun >= MISMO * min(len(ids), len(suyos)):
                pares.append((comun / float(len(ids | suyos)), f.get("persona") == p, -n, p))
    out, usadas = {}, set()
    for _parecido, _mismo, n, p in sorted(pares, reverse=True):
        if p not in out and -n not in usadas:
            out[p] = guardadas[-n]
            usadas.add(-n)
    return out


# ------------------------------------------------------------------ lo que se pregunta (una vez por persona)
def _sitios(por):
    """{clave: ["Persona 3", None, …]}: de quién es cada cara guardada de ese archivo, en el orden en que se detectan."""
    import caras
    import numpy as np
    todas, de, _c, nombre = caras._grupos(por)
    como = {k: [np.asarray(v, np.float32) for v in hs] for k, hs in por.items()}
    out = {k: [None] * len(hs) for k, hs in por.items()}
    usadas = collections.defaultdict(set)
    for (k, v), j in zip(todas, de):
        n = next((n for n, o in enumerate(como[k]) if n not in usadas[k] and o.shape == v.shape and np.array_equal(o, v)), None)
        if n is not None:
            usadas[k].add(n)
            out[k][n] = nombre[j] if j >= 0 else None
    return out


def _recorte(it, sitio, cuantas):
    """(lo grande que se ve su cara, la imagen de la persona de la cabeza a la cintura), o None si ahí no se la encuentra. sitio: cuál de las
    caras de la foto es (COMPROBADO con los novios: 51 de 51). Sirve también para un evento analizado con otra huella, que no se puede comparar."""
    import caras
    from PIL import Image
    img = caras._imagenes(it)[0]
    vistas = list(caras.detectar(img))
    if len(vistas) != cuantas:                             # no son las mismas caras de entonces: no se adivina
        return None
    h, w = img.shape[:2]
    x, y, a, b = (float(z) for z in vistas[sitio][:4])
    x0, x1 = max(0, int(x - 1.1 * a)), min(w, int(x + 2.1 * a))
    y0, y1 = max(0, int(y - 0.6 * b)), min(h, int(y + 4.4 * b))
    if x1 - x0 < 40 or y1 - y0 < 60:
        return None
    im = Image.fromarray(img[y0:y1, x0:x1].copy())
    im.thumbnail((LADO, LADO * 3 // 2))
    tapa = any(n != sitio and v[3] > 1.15 * b and x0 < v[0] + v[2] / 2.0 < x1 and y0 < v[1] + v[3] / 2.0 < y1 for n, v in enumerate(vistas))
    return b * (0.35 if tapa else 1.0), im                 # (con otro más grande delante, el último: parecería que se habla de él)


def _recortes(suyos, donde):
    """Hasta FOTOS recortes suyos, de fotos separadas en el día, con la cara más grande que se encuentre."""
    fotos = sorted((i for i in suyos if i.get("tipo") == "foto" and not i.get("descartar") and os.path.isfile(i.get("ruta") or "")), key=lambda i: str(i.get("hora")))
    if not fotos:
        return []
    fotos.sort(key=lambda i: len(i.get("caras") or ()))                  # donde hay pocos, se la ve más grande
    pocas = sorted(fotos[:3 * MIRA], key=lambda i: str(i.get("hora")))
    pocas = [pocas[int(k * len(pocas) / MIRA)] for k in range(MIRA)] if len(pocas) > MIRA else pocas
    vistos = []
    for it in pocas:
        rutas.revisar_parada()
        try:
            r = _recorte(it, *donde[id(it)]) if id(it) in donde else None
        except Exception:
            r = None
        if r:
            vistos.append((r[0], r[1], it))
    vistos.sort(key=lambda x: -x[0])
    return vistos[:FOTOS]


def _contesta(imgs, tipo, log):
    import base64
    import io
    import vision_ia
    en64 = []
    for im in imgs:
        b = io.BytesIO()
        im.save(b, "JPEG", quality=88)
        en64.append(base64.b64encode(b.getvalue()).decode("ascii"))
    cuerpo = {"model": vision_ia.modelo(log), "stream": False, "format": FORMATO, "keep_alive": "10m",
              "options": {"temperature": 0, "num_predict": 90, "num_ctx": vision_ia.NUM_CTX},
              "messages": [{"role": "user", "content": PROMPT % {"n": len(en64), "fiesta": FIESTAS.get(tipo, "un evento")}, "images": en64}]}
    d = json.loads(vision_ia._pedir("/api/chat", cuerpo, timeout=300.0)["message"]["content"])
    if d.get("sexo") not in SEXOS or d.get("edad") not in EDADES:
        return None
    ropa = " ".join(re.sub(r"[^\w\sáéíóúñü,-]", " ", str(d.get("ropa") or "")).lower().split()[:7]).strip(" ,")
    return {"sexo": d["sexo"], "edad": d["edad"], "ropa": ropa, "oficio": d["oficio"] if d.get("oficio") in OFICIOS else "ninguno"}


def preguntar(items, log=print):
    """Cómo es cada persona que se repite. Solo con la IA grande y sin la persona esperando (lo decide quien llama). -> cuántas nuevas."""
    if not activo():
        return 0
    import time
    import caras
    import vision_ia
    if not caras.disponible() or not vision_ia.solo_grande():
        return 0
    _pareja, _lados, g, van = _quienes(items)
    guardadas = _leer()
    ya = _fichas(guardadas, g, van)
    faltan = [p for p in van if p not in ya]
    if not faltan or not (vision_ia.modelo(log) and vision_ia.grande()):
        return 0
    t0, tipo, guardado, por, clave_de = time.time(), _tipo(), caras.leer(), {}, {}
    for it in items:
        try:
            k = caras._clave(it["ruta"])
        except (OSError, KeyError):
            continue
        if k in guardado:
            por[k], clave_de[id(it)] = guardado[k], k
    sitios = _sitios(por)
    os.makedirs(_carpeta(), exist_ok=True)
    n = nuevas = 0
    for p in faltan:
        rutas.revisar_parada()
        # con el nombre que le da hoy la agrupación (los del item pueden ser de otra pasada)
        votos = collections.Counter(x for it in g[p] for x in set(sitios.get(clave_de.get(id(it)), ())) - {None})
        hoy = p if votos.get(p, 0) >= MISMO * len(g[p]) else next((x for x, c in votos.most_common(3) if c >= MISMO * len(g[p]) and x not in _pareja), None)
        if hoy is None:
            continue
        donde = {}
        for it in g[p]:
            s = sitios.get(clave_de.get(id(it))) or []
            if hoy in s:
                donde[id(it)] = (s.index(hoy), len(s))
        vistos = _recortes(g[p], donde)
        nadie = {"persona": p, "archivos": [_id(i) for i in g[p]], "sin": True}       # (no se la vuelve a buscar cada vez que se suelta el evento)
        if len(vistos) < 2:
            guardadas.append(nadie)
            nuevas += 1
            continue
        try:
            d = _contesta([v[1] for v in vistos], tipo, log)
        except (OSError, TimeoutError):
            break                                          # la IA no contesta: la próxima vez
        except Exception:
            d = None
        if not d:
            guardadas.append(nadie)
            nuevas += 1
            continue
        ficha = dict(d, persona=p, archivos=[_id(i) for i in g[p]], foto=_id(vistos[0][2]), imagen="p%s.jpg" % re.sub(r"\W", "", _id(vistos[0][2]))[-24:])
        try:
            vistos[0][1].save(os.path.join(_carpeta(), ficha["imagen"]), quality=90)
        except OSError:
            ficha.pop("imagen")
        guardadas.append(ficha)
        n += 1
        nuevas += 1
    if nuevas:
        tmp = _ruta() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": V, "personas": guardadas[-400:]}, f, ensure_ascii=False)
        os.replace(tmp, _ruta())
        if n and log:
            log("Los personajes del evento: la IA grande miró a %d personas que se repiten, en %.0f s." % (n, time.time() - t0))
    return n


# ------------------------------------------------------------------ quién es cada una (sin IA)
def como_es(f):
    """«mujer mayor de vestido morado», «niña de vestido blanco»."""
    ella = f["sexo"] == "mujer"
    base = {"niño": "niña" if ella else "niño", "adolescente": "muchacha" if ella else "muchacho", "joven": "mujer joven" if ella else "hombre joven",
            "adulto": "mujer" if ella else "hombre", "mayor": "mujer mayor" if ella else "hombre mayor"}[f["edad"]]
    return base + (" de " + f["ropa"] if f.get("ropa") else "")


def _oficio(f):
    o, ella = f.get("oficio") or "ninguno", f["sexo"] == "mujer"
    return {"sacerdote o pastor": "" if ella else "sacerdote", "fotógrafo o camarógrafo": "fotógrafa" if ella else "fotógrafo", "músico o cantante": "cantante" if ella else "músico",
            "maquillista o peinadora": "maquillista", "mesero": "mesera" if ella else "mesero", "dama de honor": "dama de honor" if ella else "",
            "paje o niña de las flores": ("niña de las flores" if ella else "paje") if f["edad"] == "niño" else "", "chambelán": "" if ella else "chambelán"}.get(o, "")


def _padres(items, fichas, lados, pareja):
    """{persona: «mamá del novio»}: de cada lado, el hombre y la mujer que ya no son jóvenes y más salen LOS DOS con ellos en fotos de pocos."""
    grandes = {p: f["sexo"] for p, f in fichas.items() if f["edad"] in ("adulto", "mayor") and not _oficio(f)}
    boda = set(pareja.values()) == {"novia", "novio"}
    papel = {v: k for k, v in pareja.items()}
    grandes = {p: s for p, s in grandes.items() if p not in _de_honor(fichas)}
    juntos = {"novia": collections.Counter(), "novio": collections.Counter()} if boda else {"": collections.Counter()}
    for it in items:
        c = set(it.get("caras") or ())
        if it.get("tipo") != "foto" or not c & set(pareja) or len(c) > POCOS:
            continue
        ellos = [p for p in c if grandes.get(p) == "hombre"]
        ellas = [p for p in c if grandes.get(p) == "mujer"]
        for a in ellos:
            for b in ellas:
                for lado in juntos:
                    if not boda or (papel[lado] in c and all("de la novia" in lados.get(x, "") if lado == "novia" else "del novio" in lados.get(x, "") for x in (a, b))):
                        juntos[lado][(a, b)] += 1
    out = {}
    for lado, c in juntos.items():
        dos = c.most_common(2)
        if not dos or dos[0][1] < PADRES_JUNTOS or (len(dos) > 1 and dos[0][1] < 1.5 * dos[1][1]):
            continue                                       # no está claro: se les describe
        a, b = dos[0][0]
        de = {"novia": " de la novia", "novio": " del novio"}.get(lado, " de la festejada" if "festejada" in papel else "")
        out[a], out[b] = "papá%s (probable)" % de, "mamá%s (probable)" % de
    return out


HONOR = 3                   # cuántos vestidos igual hacen un cortejo


def _de_honor(fichas):
    """{persona: «caballero de honor» | «dama de honor»}: los que van vestidos IGUAL (tres o más), mejor que «hombre joven de traje gris (4)»."""
    iguales = collections.defaultdict(list)
    for p, f in fichas.items():
        if f["edad"] in ("adolescente", "joven", "adulto") and f.get("ropa") and f.get("oficio") in ("ninguno", "chambelán", "dama de honor", None):
            iguales[(f["sexo"], f["ropa"])].append(p)
    return {p: "dama de honor" if s == "mujer" else "caballero de honor" for (s, _r), ps in iguales.items() if len(ps) >= HONOR for p in ps}


def reparto(items):
    """[{"persona", "es", "como", "lado", "archivos", "de", "a", "foto", "imagen"}]: los protagonistas primero."""
    pareja, lados, g, van = _quienes(items)
    guardadas = _leer()
    fichas = {p: f for p, f in _fichas(guardadas, g, van).items() if not f.get("sin")}
    padres = _padres(items, fichas, lados, pareja)
    if set(pareja.values()) == {"novia", "novio"}:         # (en unos XV se quedan como los llama la IA: chambelanes y damas)
        padres = dict(_de_honor(fichas), **padres)
    de_id = {_id(i): i for i in items}
    out, usados = [], collections.Counter()
    for p in sorted(pareja, key=lambda x: {"novia": 0, "festejada": 0, "novio": 1}.get(pareja[x], 2)) + van:
        horas = sorted(str(i.get("hora"))[11:16] for i in g.get(p) or () if i.get("hora") and i.get("reloj") != "dudoso") or [""]
        x = {"persona": p, "archivos": len(g.get(p) or ()), "de": horas[0], "a": horas[-1], "lado": lados.get(p, ""), "como": "", "foto": None, "imagen": None}
        f = fichas.get(p)
        if p in pareja:
            x["es"] = pareja[p]
            x["foto"] = _su_foto(g.get(p) or (), p)
        elif f:
            x["como"] = como_es(f)
            x["es"] = padres.get(p) or _oficio(f) or ("" if not lados.get(p, "").startswith("arregla") else "la arregla") or x["como"]
            x["foto"], x["imagen"] = de_id.get(f.get("foto")), f.get("imagen")
        elif lados.get(p):
            x["es"] = ""
        else:
            continue
        if x["es"] and p not in pareja:
            usados[x["es"]] += 1
            if usados[x["es"]] > 1:
                x["es"] += " (%d)" % usados[x["es"]]
        out.append(x)
    return out


def _su_foto(suyos, p):
    """Su mejor retrato: sola o con quien menos, sonriendo, con los ojos abiertos y la cara grande."""
    f = [i for i in suyos if i.get("tipo") == "foto" and not i.get("descartar")]

    def vale(i):
        m = i.get("mirada") or {}
        caja = m.get("caja") or (0, 0, 0, 0)
        return (len(i.get("caras") or ()) == 1, m.get("ojos") == "abiertos", bool(m.get("sonrie")), bool(m.get("mira")), float(caja[3] or 0))
    return max(f, key=vale, default=None)


ULTIMO = {"reparto": []}


def aplicar(items, log=None):
    """it["der"]["personajes"] = {"Persona 3": "mamá del novio (probable)"} en cada archivo donde sale. -> cuántos archivos."""
    for it in items:
        if isinstance(it.get("der"), dict):
            it["der"].pop("personajes", None)
    ULTIMO["reparto"] = []
    if not activo():
        return 0
    ULTIMO["reparto"] = quien = reparto(items)
    es = {x["persona"]: x["es"] or "" for x in quien}
    n = 0
    for it in items:
        suyos = {p: es[p] for p in it.get("caras") or () if es.get(p)}
        if suyos:
            it.setdefault("der", {})["personajes"] = suyos
            n += 1
    return n


# ------------------------------------------------------------------ para leer
MOMENTOS = {"entrada": "Entrada", "votos": "Votos", "anillos": "Anillos", "lazo": "Lazo", "beso": "Beso", "firma": "Firma", "bendición": "Bendición",
            "salida": "Salida", "bendición de la familia": "Bendición de la familia", "primer baile": "Primer baile", "vals": "Vals", "baile con la mamá": "Baile con la mamá",
            "baile con el papá": "Baile con el papá", "brindis": "Brindis", "pastel": "Pastel", "ramo": "Ramo", "liga": "Liga", "hora loca": "Hora loca", "coronación": "Coronación",
            "zapatilla": "Cambio de zapatilla", "última muñeca": "Última muñeca", "velas": "Velas", "piñata": "Piñata", "baile sorpresa": "Baile sorpresa"}
OTRA_VEZ_S = 2700.0         # dos veces lo mismo separadas más que esto son dos momentos (la entrada a la iglesia y la del salón)


def _hora_s(it):
    import datetime
    try:
        return datetime.datetime.fromisoformat(str(it.get("hora"))[:19]).timestamp()
    except ValueError:
        return None


def _nota(it):
    ia, m = it.get("ia") or {}, it.get("mirada") or {}
    if it.get("tipo") == "foto":
        return (2 * bool(it.get("prota")) + (m.get("ojos") == "abiertos") + bool(m.get("sonrie")), float(it.get("nitidez") or 0))
    d = ia.get("detalle") or {}
    return (d.get("veredicto") == "buena", float(d.get("emocion") or 0), float(ia.get("belleza") or 0))


def momentos(items):
    """[{"que", "de", "a", "donde", "quienes", "video", "segundo", "foto", "n"}] por orden del día."""
    import metadatos
    con = sorted(((_hora_s(i), i) for i in items if (i.get("der") or {}).get("sub") in MOMENTOS and i.get("reloj") != "dudoso" and _hora_s(i)), key=lambda x: x[0])
    grupos, abierto = [], {}
    for t, i in con:
        s = (i["der"]["sub"], i.get("momento") if i["der"]["sub"] in ("entrada", "salida", "bendición") else "")
        if s in abierto and t - abierto[s][-1][0] <= OTRA_VEZ_S:
            abierto[s].append((t, i))
        else:
            abierto[s] = [(t, i)]
            grupos.append(abierto[s])
    out = []
    for g in grupos:
        its = [i for _t, i in g]
        videos = [i for i in its if i.get("tipo") != "foto"]
        if not videos and len(its) < 3:                    # una foto suelta que CLIP confundió no es un momento
            continue
        bien = lambda x: [i for i in x if not i.get("descartar")] or x
        v = max(bien(videos), key=_nota, default=None)
        f = max(bien([i for i in its if i.get("tipo") == "foto"]), key=_nota, default=None)
        quienes = collections.Counter()
        for i in its:
            quienes.update(x for x in metadatos._personas_campo(i, i.get("caras")) if not x.startswith("Persona "))
        orden = {"Novia": 0, "Festejada": 0, "Novio": 1}
        top = [p for p, _n in sorted(quienes.items(), key=lambda x: (orden.get(x[0], 2), -x[1])) if p in orden or quienes[p] >= 2 or len(its) <= 2][:5]
        que = MOMENTOS[its[0]["der"]["sub"]]
        if its[0]["der"]["sub"] in ("entrada", "salida"):
            que += {"IGLESIA": " a la iglesia" if que == "Entrada" else " de la iglesia", "FIESTA": " a la fiesta" if que == "Entrada" else ""}.get(its[0].get("momento"), "")
        s = (v or {}).get("der", {}).get("mejor_s")
        out.append({"que": que, "de": str(its[0]["hora"])[11:16], "a": str(its[-1]["hora"])[11:16], "donde": metadatos._lugar(v or f), "quienes": top, "video": v,
                    "segundo": s if isinstance(s, (int, float)) else None, "foto": f, "n": len(its)})
    return out


def _corto(it):
    return re.split(r" [AB]-ROLL| - | \(", os.path.splitext(str(it.get("nombre") or ""))[0])[0]


def lineas(items):
    """Los dos apartados del RESUMEN; [] si no hay nadie reconocido (y entonces va el de siempre)."""
    if not activo():
        return []
    cabe = lambda h: h["de"] if h["de"] == h["a"] else "%s a %s" % (h["de"], h["a"])
    mayus = lambda s: s[:1].upper() + s[1:]
    out = []
    ms = momentos(items)
    if ms:
        out += ["", "MOMENTOS CLAVE"]
        for m in ms:
            out.append("  %-15s%s%s%s" % (cabe(m), m["que"], " · " + m["donde"] if m["donde"] else "", " · " + ", ".join(m["quienes"]) if m["quienes"] else ""))
            mejor = []
            if m["video"]:
                mejor.append("%s%s" % (_corto(m["video"]), " en %d:%02d" % (int(m["segundo"]) // 60, int(m["segundo"]) % 60) if m["segundo"] is not None else ""))
            if m["foto"]:
                mejor.append(_corto(m["foto"]))
            out.append("                 lo mejor: " + " · ".join(mejor))
    quien = [x for x in reparto(items) if x["es"] or x["lado"]]
    if quien:
        out += ["", "PERSONAJES PRINCIPALES"]
        for x in quien:
            nombre = mayus(x["es"] or x["persona"])
            mas = [y for y in (x["como"] if x["como"] and not x["es"].startswith(x["como"]) else "", x["lado"], "en %d archivos, %s" % (x["archivos"], cabe(x)),
                               "su foto: " + _corto(x["foto"]) if x["foto"] else "") if y]
            out.append("  %s · %s" % (nombre, " · ".join(mas)))
    return out


def hoja(items, ruta):
    """PERSONAS.jpg: la cara de cada personaje con quién es debajo. False si no hay con qué."""
    from PIL import Image, ImageDraw, ImageFont
    quien = [x for x in reparto(items) if x["es"] and x["imagen"] and os.path.isfile(os.path.join(_carpeta(), x["imagen"]))]
    if not quien:
        return False
    a, h, col = 260, 390, min(7, len(quien))
    filas = -(-len(quien) // col)
    lienzo = Image.new("RGB", (col * a, filas * (h + 74)), (16, 20, 22))
    d = ImageDraw.Draw(lienzo)
    letra = ImageFont.load_default(17)
    for r in ("C:/Windows/Fonts/segoeui.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            letra = ImageFont.truetype(r, 18)              # (la de fábrica de Pillow no trae acentos: «Mam□ del novio»)
            break
        except OSError:
            pass
    for k, x in enumerate(quien):
        px, py = (k % col) * a, (k // col) * (h + 74)
        with Image.open(os.path.join(_carpeta(), x["imagen"])) as im:
            im = im.convert("RGB")
            z = max((a - 12) / im.width, h / im.height)
            im = im.resize((max(1, round(im.width * z)), max(1, round(im.height * z))))
            q = (im.width - (a - 12)) // 2
            lienzo.paste(im.crop((q, 0, q + a - 12, h)), (px + 6, py + 6))
        texto, renglones = (x["es"][:1].upper() + x["es"][1:]).split(), [""]
        for w in texto:
            if d.textlength((renglones[-1] + " " + w).strip(), font=letra) > a - 20 and renglones[-1]:
                renglones.append("")
            renglones[-1] = (renglones[-1] + " " + w).strip()
        for r, t in enumerate(renglones[:3]):
            d.text((px + 8, py + h + 10 + 20 * r), t, font=letra, fill=(240, 236, 226))
    lienzo.save(ruta, quality=88)
    return True

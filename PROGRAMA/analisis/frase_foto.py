# -*- coding: utf-8 -*-
"""frase_foto.py - Qué se ve en cada foto, en una frase corta, con lo que YA hay guardado de ella (26-dic, mejora 3095).

VISTO en la boda 62: con más de MAX_FOTOS_IA fotos la IA grande no las mira, y 728 fotos decían «Maquillaje · foto» o «Fiesta
· foto de los novios · corona y vestido». De cada una sí queda la descripción de Florence-2, en inglés y con una gramática
muy fija («The image shows a bride walking down the aisle of a church, holding a bouquet…»: sale una frase en 1.535 de las
1.536 fotos de tres eventos; contra la imagen solo se miraron las de esta boda), quién sale (las caras), lo que dijo CLIP y el capítulo del video de esa hora. Aquí se juntan:

    QUIÉN (las caras mandan sobre lo que cree Florence) + QUÉ HACE + CON QUIÉN o CON QUÉ + DÓNDE

Sin IA, sin tarjeta y sin abrir la foto. Lo que Florence inventa a menudo no se dice si nadie más lo sostiene: el beso, los
anillos, el pastel, la iglesia en plena fiesta. "" si no hay nada que decir (el título queda como antes)."""
import re

LARGO = 90                  # letras como mucho: se lee de un vistazo en el Explorador y en el catálogo
DE_NOVIA = r"(?:wedding|white|bridal) (?:dress|gown)|\bveil\b"
VE_NOVIA = 0.55             # «festejada» de la foto (SigLIP: la novia o la quinceañera se ve, 0-1) para creer que es ella

NUM = {"two": "dos", "three": "tres", "four": "cuatro", "five": "cinco", "six": "seis", "several": "varios", "many": "muchos"}
# de quién habla: palabra inglesa -> (singular, plural, género)
GENTE = {"man": ("un hombre", "hombres", "m"), "woman": ("una mujer", "mujeres", "f"), "girl": ("una niña", "niñas", "f"),
         "boy": ("un niño", "niños", "m"), "child": ("un niño", "niños", "m"), "kid": ("un niño", "niños", "m"),
         "baby": ("un bebé", "bebés", "m"), "person": ("una persona", "personas", "f"), "priest": ("el sacerdote", "sacerdotes", "m"),
         "lady": ("una mujer", "mujeres", "f"), "gentleman": ("un hombre", "hombres", "m"), "toddler": ("un niño", "niños", "m"),
         "musician": ("un músico", "músicos", "m"), "photographer": ("el fotógrafo", "fotógrafos", "m"),
         "bridesmaid": ("una dama", "damas", "f"), "groomsman": ("un padrino", "padrinos", "m")}
PLURAL = {"men": "man", "women": "woman", "girls": "girl", "boys": "boy", "children": "child", "kids": "kid", "babies": "baby",
          "people": "person", "persons": "person", "priests": "priest", "ladies": "lady", "gentlemen": "gentleman",
          "musicians": "musician", "bridesmaids": "bridesmaid", "groomsmen": "groomsman", "toddlers": "toddler"}
_ADJ = r"(?:young |little |small |older |old |elderly |middle-aged |beautiful |pregnant |large |big |smiling |happy |newborn |bald )*"
_UNO = "|".join(GENTE)
_MAS = "|".join(PLURAL)

# las cosas de una foto de detalle, en el orden en que se dicen: (regex, cómo se dice)
COSAS = (
    (r"wedding rings?|\brings?\b", "anillos"), (r"shoes?|sneakers|heels|sandals|footwear", "zapatos"), (r"tiaras?|crowns?", "corona"),
    (r"bouquets?", "ramo"), (r"cakes?\b", "pastel"), (r"veil", "velo"), (r"wedding dress|gown|\bdress(?:es)?\b", "vestido"),
    (r"perfumes?", "perfume"), (r"necklaces?|earrings?|jewel\w*|bracelets?|pearls", "joyas"),
    (r"make-?up|lipsticks?|brush(?:es)?|palettes?|cosmetics?", "maquillaje"), (r"\bhats?\b", "sombrero"), (r"watch(?:es)?", "reloj"),
    (r"pillows?|cushions?", "almohada"), (r"candles?", "velas"), (r"petals", "pétalos"), (r"flowers?|roses?|floral|wreath", "flores"),
    (r"invitations?|envelopes?|cards?", "invitación"), (r"books?|bible", "libro"), (r"rosar(?:y|ies)|beads", "rosario"),
    (r"wine glass(?:es)?|champagne|glass(?:es)? of", "copas"), (r"gifts?|presents?", "regalos"), (r"balloons?", "globos"),
    (r"teddy bears?|dolls?|toys?|stuffed", "peluche"), (r"food|dessert|cupcakes?|cookies|fruits?|snacks", "comida"),
    (r"suit\b|jacket|blazer", "traje"), (r"\bties?\b|bow ?tie", "corbata"), (r"mirror", "espejo"), (r"\bsign\b|letters|signboard", "letrero"),
    (r"boxes|\bbox\b", "cajas"), (r"bottles?", "botellas"), (r"plates?|cutlery|napkins?|dishes", "platos"),
    (r"scissors|comb\b", "peines"), (r"lights|chandeliers?|lanterns?", "luces"), (r"balloon arch|\barch(?:way)?\b", "arco"))
# dónde y sobre qué está un detalle
SOBRE = ((r"\bbed\b", "la cama"), (r"\btable\b|\bdesk\b|\bcounter", "una mesa"), (r"\bcouch|\bsofa", "un sillón"),
         (r"\bchairs?\b", "una silla"))


def _primera(texto):
    t = " ".join(str(texto or "").split())
    t = re.sub(r"^(?:the|this) (?:image|photo|picture) (?:shows|features|is of|depicts|is) ", "", t, flags=re.I)
    return re.split(r"(?<=[a-z\)])\. ", t)[0].rstrip(". ").lower()


def _sujeto(p):
    """De quién habla la descripción: {"que": pareja | novia | novio | par | grupo | varios | uno | cosa, "de": palabra, "n"}."""
    a = r"(?:an? |the )?"
    if re.match(a + r"(?:happy |young |beautiful )?(?:bride and (?:a |her |the )?groom|groom and (?:a |his |the )?bride|newly ?wed\w*|wedding couple)", p):
        return {"que": "pareja"}
    if re.match(a + _ADJ + r"bride\b", p):
        con = re.match(a + _ADJ + r"bride and (?:her|the|a|two|three|four) (?:%s)?(\w+)" % _ADJ, p)
        return {"que": "novia", "con": con.group(1) if con else ""}
    if re.match(a + _ADJ + r"groom\b", p):
        con = re.match(a + _ADJ + r"groom and (?:his|the|a|two|three|four) (?:%s)?(\w+)" % _ADJ, p)
        return {"que": "novio", "con": con.group(1) if con else ""}
    if re.match(a + _ADJ + r"(?:man and (?:an? )?%swoman|woman and (?:an? )?%sman|couple)\b" % (_ADJ, _ADJ), p):
        return {"que": "par"}
    m = re.match(a + _ADJ + r"(?:group|crowd|bunch|row|line) of " + _ADJ + r"(men and women|%s)?" % _MAS, p)
    if m:
        de = m.group(1) or "people"
        return {"que": "grupo", "de": "person" if " " in de else PLURAL[de]}
    m = re.match(r"(two|three|four|five|six|several|many|some) " + _ADJ + r"(%s)(?: and (?:an?|one|two|three|four) %s(%s|%s))?" % (
        _MAS, _ADJ, _UNO, _MAS), p)
    if m:
        otra = m.group(3)
        return {"que": "varios", "n": m.group(1), "de": PLURAL[m.group(2)], "y": PLURAL.get(otra, otra)}
    if re.match(a + _ADJ + r"family\b", p):
        return {"que": "familia"}
    m = re.match(a + _ADJ + r"(%s)(?: and (?:an?|her|his|one|two|three|four) %s(%s|%s|mother|father|son|daughter|family))?\b" % (
        _UNO, _ADJ, _UNO, _MAS), p)
    if m:
        otra = m.group(2)
        return {"que": "uno", "de": m.group(1), "y": PLURAL.get(otra, otra)}
    if re.match(r"(?:people|guests)\b", p):
        return {"que": "grupo", "de": "person"}
    return {"que": "cosa"}


def _mucha(s):
    return s["que"] in ("grupo", "familia") or (s["que"] == "varios" and s.get("n") not in ("two",))


def _quien(item, s, tipo, momento, sub, p, t):
    """(cómo se le dice, ¿plural?, género, con quién, ¿son los festejados?). Las caras reconocidas mandan: antes de la
    ceremonia y en la entrada la novia va con su papá, y Florence dice «bride and groom» de cualquier hombre a su lado."""
    der = item.get("der") if isinstance(item.get("der"), dict) else {}
    pareja = set(der.get("pareja") or ())
    fest = (item.get("ia_tomas") or {}).get("festejada") or []
    se_ve = max(fest) >= VE_NOVIA if fest else False
    caras = int(der.get("n_caras") or len(item.get("caras") or ()) or 0)
    suyos = "su familia" if der.get("familia") else ""
    if tipo == "boda" and se_ve and not pareja and re.search(DE_NOVIA, t) and (s["que"] == "par" or s.get("de") == "woman"):
        s = dict(s, que="pareja" if s["que"] == "par" else "novia")       # de perfil o con el velo no se le reconoce la cara
    abrazo_de_fiesta = momento == "FIESTA" and sub not in ("primer baile", "vals", "beso") and re.search(r"embrac|\bhug", p)
    if tipo == "boda" and abrazo_de_fiesta and s["que"] in ("pareja", "par") and len(pareja) < 2 and (pareja or se_ve):
        # MIRADOS: en la fiesta, si solo se reconoce a uno, el abrazo es con un invitado que los felicita
        return ("el novio", False, "m", "", True) if pareja == {"novio"} else ("la novia", False, "f", "", True)
    if suyos and momento == "MAQUILLAJE" and s.get("de") == "man" and _mucha(s):
        suyos = "su cortejo"                          # los de traje igual que posan con el novio: su familia no es seguro
    if tipo != "boda":
        # un XV, un cumpleaños: la festejada es una; «bride and groom» es ella con cualquiera
        if tipo != "otro" and (item.get("prota") or (tipo == "xv" and s["que"] in ("pareja", "novia") and se_ve)):
            return "la festejada" if tipo == "xv" else "la persona festejada", False, "f", "un hombre" if s["que"] in ("pareja", "par") else suyos or (
                "sus invitados" if _mucha(s) or caras >= 4 else ""), True
        pareja = set()
    elif {"novia", "novio"} <= pareja or (s["que"] == "pareja" and se_ve and not (
            momento == "MAQUILLAJE" or (momento == "IGLESIA" and sub == "entrada")) and not (
            pareja and der.get("familia") and re.search(r"danc|embrac", p) and "mam" in sub)):
        return "los novios", True, "m", (suyos if _mucha(s) or caras >= 4 else "") or (
            "sus invitados" if s["que"] == "grupo" or caras >= 5 else ""), True
    if "novia" in pareja or (tipo == "boda" and s["que"] in ("novia", "pareja") and se_ve and not pareja):
        if s.get("con") in ("bridesmaids", "bridesmaid"):
            return "la novia", False, "f", "sus damas", True
        otra = {"pareja": "un hombre", "par": "un hombre", "novio": "un hombre"}.get(s["que"]) or {
            "man": "un hombre"}.get(s.get("de"), "") if not _mucha(s) and caras < 3 else ""
        if (s["que"] == "varios" and not _mucha(s)) or (s["que"] == "uno" and s.get("de") == "woman" and s.get("y") in ("woman", "girl")):
            otra = {"woman": "una mujer", "girl": "una niña"}.get(s.get("y") or s.get("de"), "")
        return "la novia", False, "f", otra or (suyos if _mucha(s) or caras >= 3 else "") or (
            "" if not (_mucha(s) or caras >= 3) else "otras personas" if momento == "MAQUILLAJE" else
            "su familia" if sub == "entrada" else "sus invitados"), True
    if "novio" in pareja:
        otra = {"pareja": "una mujer", "par": "una mujer", "novia": "una mujer"}.get(s["que"], "") if not _mucha(s) and caras < 3 else ""
        return "el novio", False, "m", otra or (suyos if _mucha(s) or caras >= 3 else "") or (
            "" if not (_mucha(s) or caras >= 3) else "su cortejo" if momento == "MAQUILLAJE" else "sus invitados"), True
    # nadie conocido: lo que dice Florence, sin «bride» ni «groom» (cualquiera de blanco o de traje se lo parece)
    que, de = s["que"], s.get("de")
    if que in ("pareja", "par"):
        return "una pareja", False, "f", "", False
    if que in ("novia", "novio"):
        return ("una mujer" if que == "novia" else "un hombre"), False, "f" if que == "novia" else "m", "", False
    if que == "familia":
        return "una familia", False, "f", "", False
    if que == "grupo":
        if de == "person":
            return (("varias personas", True, "f") if momento == "MAQUILLAJE" or tipo == "otro" else ("invitados", True, "m")) + ("", False)
        return "un grupo de %s" % GENTE[de][1], False, "m", "", False
    if que == "varios":
        g, n = GENTE[de][2], s["n"]
        num = {"several": "varias" if g == "f" else "varios", "many": "muchas" if g == "f" else "muchos",
               "some": "unas" if g == "f" else "unos"}.get(n) or NUM[n]
        t = "%s %s" % (num, GENTE[de][1])
        if s.get("y") in GENTE:
            t, g = "%s y %s" % (t, GENTE[s["y"]][0]), "m" if "m" in (g, GENTE[s["y"]][2]) else "f"
        return t, True, g, "", False
    if que == "uno":
        t, _p, g = GENTE[de]
        y = s.get("y")
        if y in GENTE:
            return "%s y %s" % (t, GENTE[y][0]), True, "m" if "m" in (g, GENTE[y][2]) else "f", "", False
        return t, False, g, "", False
    return "", False, "m", "", False


def _hace(p, t, s, quien, item, momento, sub, claves):
    """Lo que hace: (frase con {v} hecha, ¿ya dice dónde?). `p` = la primera oración; `t` = la descripción entera."""
    texto, plural, g, _con, _suyo = quien
    v = lambda uno, varios: varios if plural else uno
    ado = lambda r: r + ("os" if plural and g == "m" else "as" if plural else "o" if g == "m" else "a")
    iglesia = momento == "IGLESIA"
    if re.search(r"playing (?:a |an |the )?(?:musical|keyboard|guitar|drum|saxophone|trumpet|piano|violin|accordion|instrument)|holding (?:a |an )?"
                 r"(?:musical|saxophone|guitar|trumpet|violin)|\bband\b|musicians?", p) and not quien[4]:
        return "toca", v("toca", "tocan") + " música", False
    if re.search(r"kiss", p) and ("beso" in claves or sub == "beso") and (plural or s["que"] in ("pareja", "par")):
        return "besa", v("se besa", "se besan"), False
    if re.search(r"dancing|first dance|\bdance\b(?! floor)", p):
        if sub == "primer baile" and quien[4]:
            return "baila", v("baila su primer baile", "bailan su primer baile"), True
        return "baila", v("baila", "bailan") + (" en la pista" if "dance floor" in p else ""), "dance floor" in p
    if re.search(r"cutting (?:their|the|a|her|his)?.*cake", p) and (sub == "pastel" or "pastel" in claves):
        return "parte", v("parte", "parten") + " el pastel", True
    if re.search(r"exchang\w+ (?:their )?(?:wedding )?rings|(?:putting|placing) (?:a |the )?(?:wedding )?rings?", p) and iglesia:
        if sub == "votos" and "anillos" not in claves:
            return "votos", "en los votos", True
        if sub in ("anillos", "") or "anillos" in claves:
            return "anillos", v("se pone el anillo", "se ponen los anillos"), False
    if re.search(r"getting married|exchang\w+ vows", p) and iglesia:
        return "altar", "frente al altar", True
    if re.search(r"toasting|raising (?:a |their |her |his )?(?:wine |champagne )?glass|sharing a (?:toast|drink)", p):
        return "brinda", v("brinda", "brindan"), False
    if re.search(r"drinking", p):
        return "bebe", v("bebe", "beben") + (" de una botella" if "bottle" in p else ""), False
    if re.search(r"kneel", p):
        return "rodillas", "de rodillas", False
    if re.search(r"walking|coming (?:out|down)|entering", p):
        if re.search(r"\baisle\b", p) and iglesia:
            # MIRADAS: Florence dice «walking down the aisle» de los novios posando ante el altar, 9 de cada 10 veces
            if quien[4] and (sub not in ("entrada", "salida") or (plural and sub == "entrada")):
                return "", "", False
            return "camina", v("camina", "caminan") + " por el pasillo de la iglesia", True
        if re.search(r"\baisle\b", p) and momento == "FIESTA" and sub == "entrada":
            return "camina", v("entra a la recepción", "entran a la recepción"), True
        if re.search(r"out of (?:a |the )?church", p) and iglesia:
            return "camina", v("sale de la iglesia", "salen de la iglesia"), True
        if re.search(r"\baisle\b", p):
            return "", "", False
        return "camina", v("camina", "caminan"), False
    if re.search(r"embrac|\bhug", p):
        if plural or s["que"] in ("pareja", "par"):
            return "abraza", v("se abraza", "se abrazan"), False
        return "abraza", "se abraza", False
    if re.search(r"singing", p):
        return "canta", v("canta", "cantan"), False
    if re.search(r"(?:holding|speaking|talking|singing)[^,.]*microphone", p):
        return "habla", v("habla", "hablan") + " con un micrófono", False
    if re.search(r"clapping", p):
        return "aplaude", v("aplaude", "aplauden"), False
    if re.search(r"(?:talking on|holding|using|looking at)[^,.]*(?:phone|telephone)", p):
        return "celular", "con el celular", False
    if re.search(r"\beating\b", p):
        return "come", v("come", "comen"), False
    if re.search(r"shaking hands", p):
        return "mano", "se dan la mano", False
    if re.search(r"\bposing|\bposed", p):
        return "posa", v("posa", "posan"), False
    if re.search(r"\bsitting|\bseated", p):
        if iglesia and re.search(r"\bpews?|bench", t):
            return "sentado", "en las bancas de la iglesia", True
        donde = next((d for r, d in ((r"\bon (?:the |a )?(?:edge of (?:a |the )?|top of (?:a |the )?)?(?:\w+ )?bed\b", " en la cama"),
                                     (r"\bcouch|\bsofa", " en un sillón"), (r"\btables?\b|\bdesk\b", " a la mesa"),
                                     (r"\bstairs|\bsteps", " en las gradas"), (r"\bcar\b|\bvan\b|\bvehicle", " en el auto"))
                      if re.search(r, p)), "")
        if iglesia:                                   # «a la mesa» es el reclinatorio
            return "", "", False
        return "sentado", ado("sentad") + donde, bool(donde)
    if re.search(r"\blying|\blaying", p) and s["que"] != "cosa":
        return "acostado", ado("acostad"), False
    if re.search(r"\bsmiling", p):
        return "sonrie", v("sonríe", "sonríen"), False
    return "", "", False


CON_QUE = (                 # lo que lleva en la mano: (regex tras «holding», singular, plural)
    (r"bouquets?|flowers?|rose", "un ramo", "ramos"), (r"umbrellas?", "un paraguas", "paraguas"), (r"candles?", "una vela", "velas"),
    (r"chalice", "el cáliz", "el cáliz"), (r"books?|bible", "un libro", "un libro"), (r"pillows?|cushion", "un cojín", "un cojín"),
    (r"(?:wine |champagne )?glass(?:es)?\b", "una copa", "copas"), (r"plates?|food|tray", "un plato", "platos"),
    (r"bottles?", "una botella", "botellas"), (r"baskets?", "una canasta", "canastas"), (r"gifts?|presents?|\bbox", "un regalo", "regalos"),
    (r"balloons?", "globos", "globos"), (r"sparklers?", "luces de bengala", "luces de bengala"), (r"teddy|doll", "un peluche", "un peluche"),
    (r"\bbab(?:y|ies)|child", "un niño en brazos", "un niño en brazos"), (r"signs?\b", "un letrero", "un letrero"),
    (r"make-?up|brush", "su maquillaje", "su maquillaje"), (r"masks?", "una máscara", "máscaras"))


def _con_que(p, quien):
    m = re.search(r"\bholding (?:up )?(?:hands and )?([^,.]{3,60})", p)
    if not m:
        return ""
    for r, uno, varios in CON_QUE:
        if re.search(r"\b(?:%s)" % r, m.group(1)):
            if uno == "un ramo" and quien[4] and quien[2] == "f":
                return "su ramo"
            return varios if quien[1] else uno
    return ""


def _donde(p, t, momento, item, sub):
    if momento == "IGLESIA" and re.search(r"\baltar\b", p):
        return "frente al altar"
    if momento == "IGLESIA" and sub == "salida":
        return "a la salida de la iglesia"
    if momento == "IGLESIA" and re.search(r"in front of (?:a |the )?(?:\w+ ){0,2}building|outside|\bstreet\b|\bsidewalk\b", t):
        return "frente a la iglesia"
    if re.search(r"\b(?:wedding |floral |flower )?arch(?:way)?\b", p):
        return "bajo un arco"
    if re.search(r"\bon (?:a |the )?(?:top of (?:a |the )?)?stage\b", p) and momento == "FIESTA":
        return "en el escenario"
    if re.search(r"\bin front of (?:a |the )?(?:\w+ ){0,2}mirror", p):
        return "frente al espejo"
    if re.search(r"\b(?:car|van|truck|vehicle)\b", p):
        return "junto al auto"
    if re.search(r"\b(?:stairs|steps)\b", p):
        return "en las gradas"
    if re.search(r"\bcake\b", p) and sub == "pastel":
        return "junto al pastel"
    if re.search(r"\bdance floor\b", p) and momento == "FIESTA":
        return "en la pista"
    if momento != "IGLESIA" and re.search(r"(?:around|at|in front of|behind|next to) (?:a |the )?(?:\w+ ){0,2}tables?\b", p):
        return "junto a la mesa"
    if re.search(r"\b(?:garden|field|lawn|grass|park|trees?|forest)\b", p) and momento != "IGLESIA":
        return "en el jardín"
    if momento == "IGLESIA" and re.search(r"\bchurch\b|\bpews?\b|\bpriest", p):
        return "en la iglesia"
    return ""


def _detalle(p, t):
    """Una foto sin gente: «Zapatos, corona y ramo en la cama»."""
    cosas = []
    for texto in (p, t):
        halladas = sorted((m.start(), dicho) for r, dicho in COSAS for m in [re.search(r"\b(?:%s)" % r, texto)] if m)
        cosas += [d for _x, d in halladas if d not in cosas]
        if len(cosas) >= 2:
            break
    if not cosas:
        return ""
    cosas = [c for c in cosas if not (c == "flores" and "ramo" in cosas[:3])][:3]
    sobre = next((d for r, d in SOBRE if re.search(r, p)), "")
    return (", ".join(cosas[:-1]) + (" y " if len(cosas) > 1 else "") + cosas[-1]) + (" en " + sobre if sobre else "")


# lo que pasa en ese capítulo cuando salen los festejados: {capítulo: frase}; y si no se les ve la cara
DEL_CAPITULO = {"bendición de la familia": "La familia bendice a los novios", "ramo": "La novia lanza el ramo",
                "liga": "El novio lanza la liga", "lazo": "Les ponen el lazo a los novios"}
SIN_ELLOS = {"ramo": "El lanzamiento del ramo", "liga": "El lanzamiento de la liga"}
QUIEN_CAPITULO = {"ramo": ("la novia",), "liga": ("el novio",)}
# dónde o en qué, cuando solo se sabe quién sale
EN_QUE = {"entrada": "en la entrada", "salida": "a la salida de la iglesia", "brindis": "en el brindis", "pastel": "junto al pastel",
          "hora loca": "en la hora loca", "bendición de la familia": "en la bendición de la familia", "votos": "en los votos",
          "anillos": "en los anillos", "ramo": "en el lanzamiento del ramo", "liga": "en el lanzamiento de la liga"}
# (28-dic, mejora 3230) dónde están cuando nadie dice qué hacen: sin inventar que «posan»
EN_EL_ACTO = {"baile libre": "en el baile", "brindis": "en el brindis", "hora loca": "en la hora loca", "primer baile": "en el primer baile",
              "vals": "en el vals"}
DE_LOS_DOS = ("primer baile", "vals", "beso", "brindis", "pastel")        # aquí el novio está aunque no se le vea la cara
EN_MOMENTO = {"MAQUILLAJE": "en los preparativos", "IGLESIA": "en la iglesia", "FIESTA": "en la fiesta"}
REGALO = r"\b(?:gifts?|presents?|package|parcel|(?:gift|white|wrapped) box|exchanging \w+ (?:gifts|presents))\b"


def _activa(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _sin_el(item, der, sub):
    """(28-dic, mejora 3230; MIRADAS las 40 de la boda 62) En la fiesta, si se reconocieron TODAS las caras de la foto y ninguna es la
    del novio, «bride and groom» de Florence es la novia con un invitado (la abraza, le lleva un regalo). Fuera de la fiesta no:
    en la iglesia él está de espaldas."""
    caras, n = item.get("caras") or (), int(der.get("n_caras") or 0)
    return (item.get("momento") == "FIESTA" and sub not in DE_LOS_DOS and "novio" not in (der.get("pareja") or ())
            and 0 < n <= len(caras) and _activa(3230))


def _may(f):
    f = " ".join(f.split())[:LARGO]
    return f[:1].upper() + f[1:]


def frase(item, tipo="boda"):
    """La frase de una foto, con mayúscula y sin punto; "" si no hay nada que decir de ella."""
    t = " ".join(str((item.get("florence") or {}).get("en") or "").split()).lower()
    if not t:
        return ""
    p = _primera(t)
    der = item.get("der") if isinstance(item.get("der"), dict) else {}
    momento, sub = str(item.get("momento") or ""), str(der.get("sub") or "")
    claves = {str(c[1]) for c in (item.get("ia_tomas") or {}).get("clave") or () if len(c) > 1}
    s = _sujeto(p)
    quien = _quien(item, s, tipo, momento, sub, p, t)
    if quien[0] == "los novios" and tipo == "boda" and _sin_el(item, der, sub):
        quien = ("la novia", False, "f", quien[3] or ("sus invitados" if int(der["n_caras"]) >= 3 else ""), True)
    texto, plural, _g, con, suyo = quien
    if sub == "pastel" and der.get("plano") == "sin cara" and "cake" in t and _activa(3230):
        return _may(_detalle(p, t)) or "El pastel en la mesa"
    if not texto or (s["que"] == "cosa" and not suyo and not (item.get("caras") or ())):
        return _may(_detalle(p, t))
    if tipo == "boda" and suyo and sub in DEL_CAPITULO and texto in QUIEN_CAPITULO.get(sub, (texto,)):
        return DEL_CAPITULO[sub]
    if tipo == "boda" and sub in SIN_ELLOS and not suyo:
        return SIN_ELLOS[sub]
    if sub == "baile con la mamá" and re.search(r"danc|embrac|hug", p):
        return "El novio baila con su mamá"
    pelo = re.search(r"\bhair (?:done|styled|cut|combed|brushed)|comb\w* (?:her|the|another|a)\b.*hair|"
                     r"(?:curling|styling|brushing|braiding|fixing|doing)[^,.]*hair", p)
    cara = re.search(r"makeup (?:done|applied)|appl\w+ (?:some |her )?(?:make-?up|lipstick)|(?:putting|doing)[^,.]*make-?up", p)
    if momento == "MAQUILLAJE":
        if pelo or cara:
            return "%s a %s" % ("Peinan" if pelo else "Maquillan", texto if suyo else "una mujer")
        vistas = {str(x[0]) for x in (item.get("ia_tomas") or {}).get("vistas") or ()}
        if suyo and _g == "f" and "sitting" in p and vistas & {"maquillaje", "peinado"}:
            return "Arreglan a %s" % texto
    clave, hace, ya = _hace(p, t, s, quien, item, momento, sub, claves)
    que = _con_que(p, quien)
    if clave == "abraza" and texto == "los novios" and momento == "FIESTA" and int(der.get("n_caras") or 0) >= 3 and \
            sub not in ("primer baile", "vals", "beso"):
        clave, hace, con = "", "", con or "sus invitados"
    if suyo and momento == "FIESTA" and re.search(REGALO, t) and clave in ("", "camina", "posa", "sonrie", "anillos", "mano", "abraza"):
        return _may("%s %s un regalo" % (texto, "reciben" if plural else "recibe"))
    donde = "" if ya else _donde(p, t, momento, item, sub)
    if clave == "abraza" and not plural:
        if not suyo:                                  # dos que se abrazan sin que se les vea la cara: a menudo, el novio y un amigo
            return _may("un abrazo " + (donde or EN_QUE.get(sub) or EN_MOMENTO.get(momento, "")))
        hace, con = "abraza a %s" % ("un familiar" if der.get("familia") or momento == "MAQUILLAJE" else "un invitado"), ""
    if suyo and sub == "brindis" and not hace and not der.get("posado"):
        hace = "brindan" if plural else "brinda"
    if suyo and re.search(r"\bpriest\b", p) and momento == "IGLESIA" and not hace:
        return _may("%s con el sacerdote" % texto)
    if clave == "toca" and sub == "baile libre" and s["que"] in ("pareja", "par") and _activa(3230):
        clave, hace = "baila", "baila"                # los que tocan son los de atrás
    en_acto = ""
    if not hace and (der.get("posado") or der.get("miran") == "camara"):
        # (3230) mirar a la cámara en pleno baile o brindis no es posar: se dice dónde están, y «posa» solo si lo dice Florence
        en_acto = EN_EL_ACTO.get(sub, "") if _activa(3230) else ""
        hace = "" if en_acto else "posan" if plural else "posa"
    if que in ("ramos", "un ramo") and texto == "los novios":
        que = "el ramo"
    partes = [texto] + ([hace] if hace else [])
    if con:
        partes.append("con " + con)
    elif que and clave not in ("habla", "toca"):
        partes.append("con " + que)
    if en_acto or donde:
        partes.append(en_acto or donde)
    if len(partes) == 1:                              # solo quién: en qué parte del día
        partes.append(EN_QUE.get(sub) or EN_MOMENTO.get(momento, ""))
    return _may(" ".join(partes))

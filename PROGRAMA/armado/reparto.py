# -*- coding: utf-8 -*-
"""
reparto.py - (23-dic, mejora 2795) El reparto del tráiler por ESCENAS del día.

VISTO en la Horizontal 2 de la boda 62: 19 planos seguidos (73 de 175 s) de la bendición en la casa, grabados desde el mismo
sitio, y 30 s para toda la fiesta. Cada repaso de armar_ref.elegir_tomas mira un plano y sus vecinos y todos hacen bien lo
suyo, pero ninguno mira el video ENTERO: el que quita lo repetido mete una toma de la bendición, el del orden la deja ahí, el
que cambia lo feo trae otra. Aquí, con todo ya elegido, se mira junto: cuánto dura cada escena, cuáles faltan, el orden del
día, lo que se repite y cuánto vale cada trozo; y se cambian los planos que haga falta (los cortes siguen siendo los de la
canción).

Una ESCENA = lo grabado de corrido en un mismo sitio: tomas del mismo momento del día, sin más de HUECO_S entre una y otra y que
se ven parecido (CLIP). Una toma de cámara con el reloj dudoso va con la escena a la que se parece.
"""
import math
import random
import re

import juez_plan
import mosaico

HUECO_S = 480.0                 # entre dos tomas con más que esto en medio, otra escena
PAUSA_S = 45.0                  # con una pausa más corta que esta y algo de parecido, sigue la misma
PARECE = (0.80, 0.72)           # parecido (CLIP de la toma entera) para seguir en la misma escena tras una pausa, o de corrido
LARGAS = ("preparativos", "ceremonia", "fiesta", "baile")      # de estas, varias: se siguen partiendo por el parecido
PARECE_DUDOSA = 0.88            # una toma de reloj dudoso va con la escena a la que se parece esto o más…
OTRO_MOMENTO = 0.04             # …o más todavía, si esa escena es de otro momento del día
PARECE_ENTRE = 0.84             # entre dos de reloj dudoso
DUDA_S = 5400.0                 # hasta dónde puede estar equivocada la hora que se le estimó
PARTE_MAX = 0.18                # de una escena, como mucho esta parte del video (la regla: una quinta parte)…
PARTE_RESTA = 2.0               # …y cada segundo de más resta esto
PLANO_MAX_S = 6.0               # ningún plano más largo (se parte en un golpe de su canción)
PLANO_MIN_S = 2.0
# si no cuadra (faltan tomas: algo se repite o el día vuelve atrás), otra vez: (plano más largo, ¿también lo movido que la IA vio
# bien?, huecos cortos seguidos que se juntan hasta este largo)
INTENTOS = ((PLANO_MAX_S, False, 0.0), (4.2, False, 0.0), (4.2, False, 4.3), (4.2, True, 0.0), (4.2, True, 4.3),
            (PLANO_MAX_S, True, 0.0))
OTRA_VEZ = ((PLANO_MAX_S, True, 0.0), (4.2, True, 0.0), (PLANO_MAX_S, True, 4.3), (4.2, True, 4.3))     # (2872) si aún queda algo repetido
INTENTOS_H = ((PLANO_MAX_S, False, 0.0), (PLANO_MAX_S, False, 0.0), (4.2, False, 0.0))      # con más tomas, nada movido
FALTA_SUMA = 2.2                # cuánto se gana al darle su primer segundo a una escena que aún no sale (baja según se llena)
RATO_S = 300.0                  # …y si es de más de este rato antes, no puede ser
HORA_RESTA = 4.0                # dentro de una escena, un plano grabado antes que el anterior
IGUAL_RESTA = 1.6               # dos seguidos que se ven igual
CERCA_RESTA = 0.8               # la misma toma con un solo plano en medio
USO_RESTA = 0.8                 # la segunda vez que sale una toma
NO = (2.0, 12.0)                # lo que no puede ser (la misma toma seguida o una tercera vez, un trozo que ya se vio, volver
                                # atrás en el día): poco al empezar, para poder pasar por ahí; prohibido al acabar
LEJOS_S = (3.0, 1.0)            # entre dos trozos de una toma; en vertical (pocas tomas), un poco menos…
USOS_VERTICAL = 3               # …y una toma larga puede salir una tercera vez
TERCERA_RESTA = 3.0             # …si no hay con qué
ABRE_VALE = 2.0                 # el primer plano del video cuenta doble
YA_RESTA = 0.15                 # un segundo que ya salió en otra plantilla de este armado
MARCADO_RESTA = 0.3             # un segundo que algo marcó como movido y entra porque la IA lo vio bien
VERTICAL_RESTA = 0.3            # una toma vertical en un video horizontal: se ve un tercio de su alto
ESPALDA_RESTA = 0.45            # donde el juez vio a la gente de espaldas o cortada
SUCIO_RESTA = 0.8               # lo que el juez o la IA dan por malo
ARRANCA_RESTA = 0.3             # la cámara arranca o para dentro del trozo
TROZOS = 5                      # los que se prueban de cada toma y largo
ELLA_SUMA = 0.15                # que salga la festejada (los novios)
JUEZ_MALA, JUEZ_BIEN = 4, 6      # la nota de un cuadro que no entra, y la que salva uno marcado (movido, oscuro)
DECO_RESTA = 4.0                # cada plano de solo cosas (la mesa, los zapatos) que pase de DECO_PARTE de los planos
DECO_PARTE = 0.05
COSAS_PARTE, COSAS_MIN = 0.12, 2        # (2873) lo mismo con lo que la IA DESCRIBE como solo cosas: hasta esto de los planos
SIN_MIRAR_RESTA = 0.12          # donde el juez de cuadros aún no ha mirado, si de las demás ya se sabe
SIGUE_S = 0.35                  # (2872) un plano que empieza donde acabó el de antes, de la misma toma, es el MISMO plano…
SIGUE_RESTA = 3.0               # …pero se pierde un corte de la canción: solo si no hay otra cosa buena (VISTO en la Horizontal 2 de
#                                 la boda 62, que tiene tomas de sobra: sin esto, ocho pares seguidos y 39 tomas en vez de 44)
CORRIDO_S, CORRIDO_RESTA = 5.0, 1.0     # …y cada segundo que el rato entero pase de esto resta: mejor largo que repetido
PASOS = 14000                   # del recocido, como mucho: 400 por plano
CALOR = (2.5, 0.04)
SEMILLA = 2795


# (23-dic, mejora 2873; VISTO en seco en el AUTOMATICO 1 de la boda 62: zapatos, corona y ramo en 6 de sus 8 primeros planos, 23 s de
# 62) «solo cosas» salía de las etiquetas de la IA, y a «Zapatos, flores y perfume sobre una cama» no le había puesto la suya
# (27-dic, mejoras 3103, 3104 y 3105; la persona: «mejora la edición de las plantillas». VISTO en la Horizontal 1 de la boda 62: la canción pasa a la de
# fiesta en 1:50 y ahí se veía la bendición de rodillas en la casa; el ramo, 23 s seguidos al final; y la hora loca, que sí la había, en ningún sitio)
ANTES = ("preparativos", "salida de la casa", "entrada a la iglesia", "ceremonia", "votos y anillos", "lazo", "firma", "salida de la iglesia",
         "bendición en la casa")       # lo que pasa antes de la fiesta de verdad, aunque el análisis lo dé por FIESTA
FIESTA_ENTRE = (0.54, 0.70)     # en una canción que no cambia, la fiesta entra al empezar la frase que más sube, entre estas partes del video
FIESTA_SUBE = 1.04              # …si de verdad sube esto (la fuerza de sus dos frases contra las dos de antes); si no, donde caiga
PESO_CASA = 0.12                # de lo de antes de la fiesta, la parte que le toca a la bendición en la casa (como PESO_MOMENTO)
GUSTA = {"entrada a la recepción": 1.3, "primer baile": 0.7, "vals": 0.7, "brindis": 0.9, "comida": 0.3, "música en vivo": 0.6, "baile": 1.3,
         "hora loca": 1.4, "ramo": 0.9, "liga": 0.6}      # en la fiesta, lo que más baila pesa más
ESCENA_PARTE = 0.07             # una escena de UN sitio (el ramo, el pastel, la bendición) llena como mucho esta parte del video…
ESCENA_MIN_S = 5.0              # …o esto
FUERTE, MEDIO = 0.80, 0.55      # la fuerza de una frase contra lo más fuerte de su fiesta: cortes de un compás y medios, de uno y dos, o de dos
FORMAS = {"entra": ((2.0, 1.0, 1.0), (2.0, 1.0, 1.0)), "fuerte": ((1.0, 0.5, 0.5, 1.0, 1.0), (1.0, 1.0, 1.0, 0.5, 0.5), (0.5, 0.5, 1.0, 1.0, 1.0)),
          "medio": ((1.0, 1.0, 1.0, 1.0), (1.0, 1.0, 0.5, 0.5, 1.0)), "suave": ((1.0, 1.0, 2.0), (2.0, 1.0, 1.0))}
UNIDAD_S = (1.45, 2.9)          # un compás más corto cuenta de dos en dos; uno más largo, por mitades
MEDIO_MIN_S = 0.9               # medio compás más corto que esto no da tiempo a verse
RAPIDO_S = 2.4                  # en la fiesta, a un plano de este largo o menos le sirve lo movido que la IA vio bien
FIESTA_S = (4.5, 16.0)          # y ahí, el mismo tope para todas: el más bajo que llena la fiesta, entre estos (el brindis salía siete veces seguidas)
LIMPIA = 0.35                   # una toma es limpia si nada marca esta parte de ella (plan._mapas); con dos así en su escena de la fiesta, las demás sobran
DICHO_PESA = (0.55, 0.3)        # en la fiesta manda la nota que la IA le puso a ESE instante (un 10 suma esto; un 3 lo resta); en lo demás, algo
#                                 menos (VISTO: la novia bajando del carro con la cabeza cortada, un 3, habiendo tres segundos después un 7)
SONRIE_SUMA = 0.2               # si en ese instante alguien ríe o sonríe, en la fiesta
MEDIO_PESA = 0.35               # lo que manda el centro de un plano corto: es lo que se ve
DICHO_S = 1.1                   # …el que caiga dentro del segundo o a esto de su centro
DICHO_VALE = 7                  # un instante con esta nota o más sirve para un plano corto de la fiesta aunque haya alguien delante o la cámara se mueva…
DICHO_ANCHO_S = 1.5             # …esto a cada lado (la IA miró uno cada 3 s)
DICHO_NO = ("desenfocada", "luces reventadas", "a oscuras", "arranque malo", "final malo", "acomodando la cámara")      # …si no se ve mal de verdad
DICHO_RESTA = (0.12, 0.4)       # y pierde solo esto contra uno limpio; si el juez de cuadros le vio algo delante, esto otro: entra si no hay con qué
LLENA_PARTE = 0.75              # en la fiesta, una escena llena como mucho esta parte de lo bueno que tiene (VISTO: tres veces el mismo segundo de hora loca)
QUEMA_MAX = 0.06                # …y lo quemado (vista.quem): el foco del escenario de frente deja el cuadro blanco
LUZ_MIN = 0.17                  # la luz media de un plano corto (color[0]); una toma buena de noche, 0,30
PASOS_FIESTA = 34000            # con la fiesta en planos cortos hay el doble de huecos: más pasos del recocido
NITIDO = 17.0                   # lo nítido que tiene que estar cada medio segundo de un plano corto (vista.nit; una toma buena de noche, 30)
_BEBEN = re.compile(r"botella|bebida|cerveza|licor|bebiendo|\btragos?\b|borrach", re.I)      # alguien bebiendo no es un recuerdo bonito (el brindis, sí)
COSAS_SEGUIDAS = 3.0            # (3105) dos planos seguidos de solo cosas (VISTO: de cinco a seis en fila); un detalle puede ir en cualquier sitio de los preparativos
GANCHO_S = 2.8                  # y ese primer plano, corto: si el hueco es más largo, se parte
GANCHO_SUMA = 6.0               # (3105) un reel no abre con la mesa de los zapatos: su primer plano es el instante más bonito de ella o de los dos, del momento del
#                                 día que sea, y de ahí se cuenta el día en orden (VISTO: los AUTOMATICO 1 y 2 abrían con tres planos casi iguales de la mesa)
FUERA_RESTA = 14.0              # un plano de antes de la fiesta con la canción de fiesta, o al revés
ENTRA_SUMA = 6.0                # el plano que cae en el golpe donde entra la fiesta: la primera escena de ella (los novios entrando)
_DE_QUIEN = re.compile(r"\bde (?:la |el |una? |mis? )?(?:novi[oa]s?|quincea[ñn]era|festejad[oa]|bodas?|xv|quince)\b", re.I)
_GENTE = re.compile(r"\b(?:mujer|hombre|se[ñn]ora?|novi[oa]|festejad|quincea|persona|gente|invitad|ni[ñn][oa]|joven|jóven|chic[oa]|pareja|mam[aá]"
                    r"|pap[aá]|madre|padre|famili|alguien|manos?\b|bail|sacerdote|pastor|grupo|amig|dama|bebé|cantante|m[uú]sic)", re.I)
_COSAS = re.compile(r"zapat|tacon|tacón|accesori|\bramo|anillo|corona|tiara|joya|joyer|aretes|collar|perfume|vestido|velo\b|pastel|flores|"
                    r"\bmesas?\b|decora|detalle|almohad|invitaci|letrero|\bvelas?\b|\bcopas?\b|caja|regalo|charola|bandeja", re.I)


def solo_cosas(v):
    """¿Lo que la IA escribió de esa toma son solo cosas (zapatos, ramo, pastel), sin nadie?"""
    ia = v.get("ia") or {}
    vio = [str(ia.get("escena") or "")] + [str(q[1] if len(q) > 1 else "") for q in (ia.get("instantes_dicho") or {}).values()
                                           if isinstance(q, (list, tuple))]
    vio = [_DE_QUIEN.sub("", t) for t in vio if t.strip()]
    return bool(vio) and sum(1 for t in vio if _COSAS.search(t) and not _GENTE.search(t)) >= 0.7 * len(vio)


def _activa(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _del_dia(v):
    """(nombre, lugar en el día) de la escena de la toma (escenas_dia), o None si no se sabe."""
    e = (v.get("der") or {}).get("escena") or {}
    return (e.get("nombre"), e.get("n")) if e.get("n") else None


def escenas(ar, plan, tomas):
    """[{momento, t0, t1, tomas}] en el orden del día."""
    import numpy as np
    orden = {m: k for k, m in enumerate(ar.ORDEN_DIA)}
    lugar = lambda v: (v.get("der") or {}).get("lugar") if (v.get("der") or {}).get("lugar_por") == "gps" else None

    def media(ts):
        m = np.mean(ts, axis=0)
        return m / (float(np.linalg.norm(m)) or 1.0)
    out, sueltas = [], []
    de_fiar = lambda v: v.get("reloj") != "dudoso" and ar._instante(v, 0.0) is not None
    for v in sorted((q for q in tomas if de_fiar(q)), key=lambda q: (orden.get(q.get("momento"), 1), ar._instante(q, 0.0))):
        t, h = ar._instante(v, 0.0), ar._tema_de(plan, v)
        e = out[-1] if out else None
        pausa = t - e["t1"] if e else 0.0
        sigue = e is not None and e["m"] == v.get("momento") and pausa <= HUECO_S \
            and (lugar(v) is None or e["lugar"] is None or lugar(v) == e["lugar"])
        n, n_e = _del_dia(v), _del_dia(e["tomas"][-1]) if e else None
        if sigue and n and n_e and (n != n_e or n[0] not in LARGAS):
            sigue = n == n_e                         # (mejora 2787) si ya se sabe qué escena del día es cada una, manda eso
        elif sigue and h is not None and e["hs"]:
            # con la escena entera o con lo último que se grabó de ella (la cámara va girando)
            se_parece = max(float(h @ media(e["hs"])), float(h @ e["hs"][-1]))
            sigue = se_parece >= PARECE[1 if pausa <= PAUSA_S else 0]
        if not sigue:
            e = {"m": v.get("momento"), "t0": t, "t1": t, "tomas": [], "hs": [], "lugar": None}
            out.append(e)
        e["tomas"].append(v)
        e["t1"] = max(e["t1"], t + float(v.get("dur") or 0.0))
        e["lugar"] = e["lugar"] if e["lugar"] is not None else lugar(v)
        if h is not None:
            e["hs"].append(h)
    for v in (q for q in tomas if not de_fiar(q)):
        # la de reloj dudoso, a la escena a la que se parece mucho: de su momento o, si el parecido es aún mayor, de otro
        # (VISTO: la novia en bata con su ramo, dada por FIESTA a las 22:35, salía entre el pastel y el baile)
        h, t, mejor = ar._tema_de(plan, v), ar._instante(v, 0.0), None
        for e in out:
            if h is None or not e["hs"]:
                continue
            suyo = e["m"] == v.get("momento")
            p = max(float(h @ x) for x in e["hs"]) - (0.0 if suyo else OTRO_MOMENTO)
            if p >= PARECE_DUDOSA and (mejor is None or p > mejor[0]) and \
                    (not suyo or t is None or e["t0"] - DUDA_S <= t <= e["t1"] + DUDA_S):
                mejor = (p, e)
        if mejor:
            mejor[1]["tomas"].append(v)
        else:
            sueltas.append((v, h))
    for v, h in sueltas:                             # las que no se parecen a ninguna: entre ellas, por parecido
        t = ar._instante(v, 0.0)
        for e in out:
            if e.get("dudosa") and e["m"] == v.get("momento") and h is not None and e["hs"] and \
                    max(float(h @ x) for x in e["hs"]) >= PARECE_ENTRE:
                break
        else:
            e = {"m": v.get("momento"), "t0": t or 0.0, "t1": t or 0.0, "tomas": [], "hs": [], "lugar": None, "dudosa": True}
            out.append(e)
        e["tomas"].append(v)
        if h is not None:
            e["hs"].append(h)
        if t is not None:
            e["t0"] = min(e["t0"], t) if e["t0"] else t
            e["t1"] = max(e["t1"], t)
    for e in out:
        ts = sorted(ar._instante(v, 0.0) or 0.0 for v in e["tomas"] if de_fiar(v) or e.get("dudosa"))
        e["t"] = ts[len(ts) // 2] if ts else e["t0"]
    out.sort(key=lambda e: (orden.get(e["m"], 1), e["t"]))
    return out


def partir(huecos, desde, golpes, max_s=PLANO_MAX_S):
    """Los huecos de más de max_s desde `desde`, partidos en un golpe de la canción (el más centrado y fuerte)."""
    k = desde
    while k < len(huecos):
        h = huecos[k]
        a, b = float(h["ini"]), float(h["fin"])
        if b - a <= max(PLANO_MAX_S if h.get("final_fiesta") else max_s, 2 * PLANO_MIN_S - 0.1) + 0.05:
            k += 1
            continue
        n = max(2, int(math.ceil((b - a) / max_s - 0.02)))          # en cuántos queda, más o menos iguales
        meta = a + (b - a) / n
        dentro = [(g, f) for g, f in golpes if a + PLANO_MIN_S <= g <= min(b - PLANO_MIN_S, a + max_s + 0.05)]
        c = min(dentro, key=lambda q: abs(q[0] - meta) - 0.8 * q[1])[0] if dentro else meta
        resto = dict(h, ini=round(c, 3), dur=round(b - c, 3), entra="corte")
        huecos[k] = {q: v for q, v in dict(h, fin=round(c, 3), dur=round(c - a, 3)).items() if q != "final_fiesta"}
        huecos.insert(k + 1, resto)
        k += 1


def _metas(es, valen, total, pesos, por_escena=None, gusta=None):
    """[segundos] lo que le toca a cada escena: su parte del momento del día (pesos), según lo bueno que tiene y lo que gusta de ella."""
    fuerza = [math.sqrt(min(60.0, s)) * (0.4 + q) * (gusta or {}).get(_nombre(e), 1.0) if s >= PLANO_MIN_S else 0.0 for (s, q), e in zip(valen, es)]
    por_m = {}
    for e, f in zip(es, fuerza):
        por_m[e["m"]] = por_m.get(e["m"], 0.0) + f
    suma = sum(pesos.get(m, 0.3) for m, f in por_m.items() if f > 0) or 1.0
    # de una escena con una sola toma cabe un plano: dos seguidos de la misma toma no van
    topes = [min((por_escena[n] if por_escena else PARTE_MAX * total) * 0.95, 5.0 if len(e["tomas"]) == 1 else 1e9) for n, e in enumerate(es)]
    metas = [total * pesos.get(e["m"], 0.3) / suma * f / por_m[e["m"]] if f > 0 else 0.0 for e, f in zip(es, fuerza)]
    for _v in range(6):                              # lo que le sobra a la que pasa de su tope, a las demás
        sobra = sum(max(0.0, x - y) for x, y in zip(metas, topes))
        caben = [k for k, x in enumerate(metas) if 0 < x < topes[k]]
        if sobra < 0.1 or not caben:
            break
        base = sum(metas[k] for k in caben)
        metas = [min(x, topes[k]) + (sobra * x / base if k in caben else 0.0) for k, x in enumerate(metas)]
    return metas


def _nombre(e):
    """El nombre de la escena del día (escenas_dia) de esa escena, o None."""
    return next((n[0] for n in (_del_dia(v) for v in e["tomas"]) if n), None)


def de_fiesta(es):
    """[bool] por escena: ¿es de la fiesta DE VERDAD (de la entrada a la recepción en adelante)? La bendición en la casa, no."""
    return [e["m"] == "FIESTA" and _nombre(e) not in ANTES for e in es]


def donde_entra(info, huecos, desde=0):
    """(3103) El segundo en que entra la fiesta: donde la canción cambia a la de fiesta (info «fiesta_desde») o, si no cambia, al empezar la
    frase que más sube entre FIESTA_ENTRE del video. None = no se sabe."""
    if info.get("fiesta_desde") is not None:
        return float(info["fiesta_desde"])
    r = info.get("ritmo") or {}
    g, a = [float(x) for x in r.get("golpes") or []], [float(x) for x in r.get("acentos") or []]
    if len(g) < 24 or len(g) != len(a):
        return None
    try:
        import pulido_ia
        cs, frases, _sub = pulido_ia._frases(info)
    except Exception:
        return None
    if not frases or len(cs) < 8:
        return None
    total, frase = float(huecos[-1]["fin"]), 4 * sorted(y - x for x, y in zip(cs, cs[1:]))[len(cs) // 2]

    def fuerza(x, y):
        q = [v for t, v in zip(g, a) if x - 0.05 <= t < y - 0.05]
        return sum(q) / len(q) if q else 0.0
    caben = []
    for t in sorted(frases):
        if FIESTA_ENTRE[0] * total <= t <= FIESTA_ENTRE[1] * total and t > float(huecos[desde]["ini"]) + frase:
            antes, luego = fuerza(t - 2 * frase, t), fuerza(t, t + 2 * frase)
            caben.append((luego / antes if antes > 0 else 0.0, -abs(t / total - 0.60), t))
    if not caben:
        return None
    sube, _c, t = max(caben)
    return t if sube >= FIESTA_SUBE else max(caben, key=lambda q: q[1])[2]


def a_la_fiesta(ho, desde, info, fiesta_t):
    """(3104) Los cortes de la fiesta, frase a frase: donde la canción va fuerte, un plano por compás y algunos de medio; donde baja, de dos. Antes
    eran los mismos planos de 4 a 10 s de toda la canción. El último hueco (el cierre) no se toca. True si los cambió."""
    r, fin = info.get("ritmo") or {}, float(ho[-1]["ini"])
    # (VISTO en la Horizontal 1) con dos canciones pegadas, los compases medidos de corrido salen torcidos justo en el empalme: los de la suya
    for p in r.get("partes") or ():
        d0 = float(p.get("desde") or 0.0)
        if d0 - 0.5 <= fiesta_t < float(p.get("hasta") or 0.0) - 8.0 and len(p.get("compases") or ()) >= 6:
            r = {"compases": [d0 + float(x) for x in p["compases"]], "golpes": [d0 + float(x) for x in p.get("golpes") or []], "acentos": p.get("acentos") or []}
    cs = [c for c in sorted(float(x) for x in r.get("compases") or []) if fiesta_t - 0.06 <= c <= fin + 0.06]
    g, a = [float(x) for x in r.get("golpes") or []], [float(x) for x in r.get("acentos") or []]
    if len(cs) < 6 or len(g) != len(a):
        return False
    paso = sorted(y - x for x, y in zip(cs, cs[1:]))[len(cs) // 2]
    if paso < UNIDAD_S[0]:
        cs, paso = cs[::2], paso * 2.0
    elif paso > UNIDAD_S[1]:
        mitad = [min((x for x in g if c < x < d), key=lambda x: abs(x - (c + d) / 2.0), default=None) for c, d in zip(cs, cs[1:])]
        cs, paso = sorted(cs + [m for m in mitad if m is not None]), paso / 2.0
    if not UNIDAD_S[0] <= paso <= UNIDAD_S[1]:
        return False
    if fin - cs[-1] > 0.25:
        cs.append(fin)
    else:
        cs[-1] = fin

    def fuerza(x, y):
        q = [v for t, v in zip(g, a) if x - 0.05 <= t < y - 0.05]
        return sum(q) / len(q) if q else 0.0
    todas = sorted(fuerza(x, y) for x, y in zip(cs, cs[1:]))
    tope = todas[int(0.85 * (len(todas) - 1))] or 1.0
    cortes, k, vez = [cs[0]], 0, {}
    while k < len(cs) - 1:
        f = fuerza(cs[k], cs[min(k + 4, len(cs) - 1)]) / tope
        que = "fuerte" if f >= FUERTE else "medio" if f >= MEDIO else "suave"
        formas = FORMAS[que] if k else FORMAS["entra"][:1] if f >= MEDIO else FORMAS["entra"][1:]
        n = vez.get(que, 0)
        vez[que] = n + 1
        u = float(k)
        for largo in formas[n % len(formas)]:
            u += largo
            if u >= len(cs) - 1 - 1e-6:
                break
            c0 = int(u)
            if u == c0:
                cortes.append(cs[c0])
                continue
            medio = (cs[c0] + cs[c0 + 1]) / 2.0
            c = min((x for x in g if cs[c0] < x < cs[c0 + 1]), key=lambda x: abs(x - medio), default=medio)
            if min(c - cs[c0], cs[c0 + 1] - c) >= MEDIO_MIN_S:
                cortes.append(c)
        k += 4
    cortes = sorted({round(c, 3) for c in cortes if c < fin - MEDIO_MIN_S}) + [fin]
    i = next((q for q in range(desde, len(ho)) if float(ho[q]["fin"]) > cortes[0] + 0.05), None)
    if i is None or i >= len(ho) - 1:
        return False
    nuevos = []
    if cortes[0] - float(ho[i]["ini"]) >= 1.2:       # el plano de antes acaba justo donde entra la fiesta
        nuevos.append(dict(ho[i], fin=round(cortes[0], 3), dur=round(cortes[0] - float(ho[i]["ini"]), 3)))
    elif i > desde:
        ho[i - 1] = dict(ho[i - 1], fin=round(cortes[0], 3), dur=round(cortes[0] - float(ho[i - 1]["ini"]), 3))
    else:
        cortes[0] = float(ho[i]["ini"])
    nuevos += [{"ini": round(x, 3), "fin": round(y, 3), "dur": round(y - x, 3), "entra": "corte", "fiesta": True} for x, y in zip(cortes, cortes[1:])]
    ho[i:-1] = nuevos
    return True


def aplicar(ar, plan, elegidas, huecos, momento_de, fotos=(), avance=(), vertical=False, info=None):
    """Cambia en su sitio elegidas, huecos y momento_de. Devuelve lo que hizo, en una línea, o None si no cambió nada."""
    aplicar.de, info = {}, info or {}
    n_t = min(len(elegidas), len(huecos))
    fijos = [k for k in range(n_t) if k in fotos or huecos[k].get("foto_intro") or k in avance]
    desde = max(fijos, default=-1) + 1
    if n_t - desde < 4 or len(elegidas) != len(huecos) or not hasattr(plan, "utiles"):
        return None
    # las que tienen poca parte buena («accidentales»), también en vertical, si la IA les vio algo bueno (y en la fiesta: 3104, para sus planos cortos)
    viva = _activa(3104) and not vertical
    pocas = [v for v in getattr(plan, "vids_accidentales", None) or [] if mosaico.algo_bueno(v) and (vertical or v.get("momento") == "FIESTA")] \
        if vertical or viva else []
    tomas = [v for v in list(plan.vids) + pocas if v.get("tipo") in ("video", "dron") and v.get("ruta") and not v.get("descartar")
             and not v.get("ladeada") and (not vertical or ar.solo_vertical(v))]
    if viva and sum(1 for v in tomas if v.get("horizontal") and v.get("momento") == "FIESTA" and (_del_dia(v) or ("",))[0] not in ANTES) >= 10:
        # (3104) habiendo con qué, en la fiesta de un video horizontal ninguna toma vertical: de ella se ve un tercio
        tomas = [v for v in tomas if v.get("horizontal") is not False or v.get("tipo") == "dron" or v.get("momento") != "FIESTA" or (_del_dia(v) or ("",))[0] in ANTES]
    es = escenas(ar, plan, tomas)
    if viva:                                         # (3104; VISTO: el ramo tras una cabeza a oscuras y la banda tras unas piernas, habiendo otras tomas buenas)
        def limpia(v):
            por = (getattr(plan, "_mapas", None) or {}).get(v["ruta"]) or []
            return not por or sum(1 for m in por if not m or m == "movida") >= LIMPIA * len(por)
        sobran, sabe = set(), _sabe(plan)
        for e, si in zip(es, de_fiesta(es)):
            buenas = [v for v in e["tomas"] if limpia(v)] if si else []
            if si and len(buenas) < 2:               # si no, las que al menos tienen un instante bueno
                sobran |= {v["ruta"] for v in e["tomas"] if v not in buenas and not _ratos_dichos(plan, v, sabe)}
            if len(buenas) >= 2:
                sobran |= {v["ruta"] for v in e["tomas"]} - {v["ruta"] for v in buenas}
        if sobran:
            tomas = [v for v in tomas if v["ruta"] not in sobran]
            es = escenas(ar, plan, tomas)
    if len(es) < 2:
        return None
    if not vertical and _activa(3103) and sum(de_fiesta(es)) >= 2:      # (3103) la canción de fiesta, con la fiesta de verdad
        t_f = donde_entra(info, huecos, desde)
        if t_f is not None and float(huecos[desde]["ini"]) + 8.0 <= t_f <= float(huecos[-1]["ini"]) - 12.0:
            info["fiesta_entra"] = round(t_f, 3)     # (también lo usan los sonidos y los textos)
    de = aplicar.de = {v["ruta"]: n for n, e in enumerate(es) for v in e["tomas"]}
    antes, mejor = _cuenta(elegidas, huecos, de, fotos, desde), None
    for vez, (max_s, tolera, junta_s) in enumerate(INTENTOS + (OTRA_VEZ if _activa(2872) else ()) if vertical else INTENTOS_H):
        q = _componer(ar, plan, elegidas, huecos, fotos, vertical, info, tomas, es, de, desde, n_t, max_s, tolera, junta_s, vez)
        if q and (mejor is None or q[0] < mejor[0]):
            mejor = q
        if q and not q[0]:
            break
    if mejor is None:
        return None
    faltas, nuevas, ho, dichos = mejor
    ar.el_juez_repasa.de_la_fiesta = dichos          # (3104) el juez de cuadros los daba por malos («algo delante»): en un plano corto de la fiesta, no
    ahora = _cuenta(nuevas, ho, de, fotos, desde)
    aplicar.cuenta = (antes, ahora, faltas)
    elegidas[:], huecos[:] = nuevas, ho
    momento_de[:] = [momento_de[k] if k < min(desde, len(momento_de)) else (nuevas[k][0].get("momento") or None)
                     for k in range(len(ho))]
    return "%d escenas (antes %d), la que más dura %.0f %% del video (antes %.0f %%), el plano más largo %.1f s (antes " \
           "%.1f s), %d vueltas atrás (antes %d)" % (
               ahora["escenas"], antes["escenas"], ahora["parte"], antes["parte"], ahora["largo"], antes["largo"],
               ahora["atras"], antes["atras"])


def tras_el_juez(rj, repasa, **k):
    """El juez miró los planos y cambió los malos uno a uno, cada uno por lo que tenía cerca: si cambió alguno, el video se
    reparte otra vez sabiendo ya lo que vio y se vuelve a mirar. Queda como estaba si así le quedan más malos. Devuelve lo
    que dijo el juez del plan que queda."""
    if not rj.get("malos"):
        return rj
    el, ho, mo = k["elegidas"], k["huecos"], k["momento_de"]
    antes, cuenta = (list(el), [dict(h) for h in ho], list(mo)), getattr(aplicar, "cuenta", None)
    if not aplicar(**k):
        return rj
    otra = repasa()
    if otra.get("quedan", 0) > rj.get("quedan", 0):
        el[:], ho[:], mo[:] = antes
        aplicar.cuenta = cuenta
        return rj
    return dict(otra, malos=rj["malos"] + otra.get("malos", 0), motivos=rj["motivos"] + otra["motivos"],
                **{q: rj.get(q, 0) + otra.get(q, 0) for q in ("trozo", "toma", "sigue", "barridos", "grande")})


def _componer(ar, plan, elegidas, huecos, fotos, vertical, info, tomas, es, de, desde, n_t, max_s, tolera,
              junta_s=0.0, vez=0):
    """(faltas, elegidas, huecos) el video entero, con planos de max_s como mucho, o None si
    como estaba era mejor. tolera: también lo que solo falla por movido y la IA vio bien."""
    ho, el = [dict(h) for h in huecos], list(elegidas)
    golpes = ar._golpes_de(info.get("ritmo") or {}) if info.get("ritmo") else []
    fiesta_t, verdad = info.get("fiesta_entra"), de_fiesta(es)
    viva = fiesta_t is not None and not vertical and _activa(3104)
    if viva:
        a_la_fiesta(ho, desde, info, float(fiesta_t))
    partir(ho, desde, golpes, max_s)
    k = desde
    while k + 2 < len(ho):                           # (el del cierre se queda como está)
        if not (viva and float(ho[k + 1]["fin"]) > float(fiesta_t) + 0.05) and float(ho[k + 1]["fin"]) - float(ho[k]["ini"]) <= junta_s:
            ho[k] = dict(ho[k], fin=ho[k + 1]["fin"], dur=round(float(ho[k + 1]["fin"]) - float(ho[k]["ini"]), 3))
            del ho[k + 1]
        else:
            k += 1
    if vertical and _activa(3105) and desde < len(ho) - 3 and not ho[desde].get("foto_intro") and float(ho[desde]["dur"]) > GANCHO_S:
        a_g, b_g = float(ho[desde]["ini"]), float(ho[desde]["fin"])
        c_g = min((g for g, _f in golpes if a_g + 1.5 <= g <= min(a_g + GANCHO_S, b_g - 1.0)), key=lambda g: abs(g - a_g - 2.1), default=None)
        if c_g is not None:
            ho[desde:desde + 1] = [dict(ho[desde], fin=round(c_g, 3), dur=round(c_g - a_g, 3)), dict(ho[desde], ini=round(c_g, 3), dur=round(b_g - c_g, 3), entra="corte")]
    n_h = len(ho)
    # cada hueco nuevo empieza con lo que hoy se ve ahí
    el = el[:desde]
    for h in ho[desde:]:
        k = next((q for q in range(desde, n_t) if float(huecos[q]["ini"]) - 0.01 <= float(h["ini"]) < float(huecos[q]["fin"]) - 0.01),
                 n_t - 1)
        it, ini, _d = elegidas[k]
        el.append((it, round(float(ini or 0.0) + float(h["ini"]) - float(huecos[k]["ini"]), 3), float(h["dur"])))
    try:
        ar._final_bonito(plan, el, ho)               # el cierre, primero: es el único plano que no va a su hora
    except Exception:
        pass
    sabe, por_ruta = _sabe(plan), {v["ruta"]: n for n, v in enumerate(tomas)}
    esc = [de[v["ruta"]] for v in tomas]
    hora = [ar._instante(v, 0.0) if v.get("reloj") != "dudoso" else None for v in tomas]
    ya = list((getattr(ar, "_VARIEDAD", None) or {}).get("tomas") or ())
    mirado, seg = any(sabe.notas(v) for v in tomas if v.get("tipo") == "video"), {}

    def segundo(n, t):                               # lo que vale el segundo de la toma n que empieza en t
        c = (n, t)
        if c not in seg:
            v = tomas[n]
            s = math.sqrt(max(0.0, min(1.0, float(plan.puntaje(v, t, 1.0)) / mosaico.PUNTAJE_TOPE)))
            vio = mosaico.lo_que_vio(v, t, 1.0)
            s += mosaico.VIO_PESA * vio - (MARCADO_RESTA if (tolera or viva and verdad[esc[n]]) and mosaico.movido(plan, v, t) else 0.0)
            cerca = [q for q in sabe.notas(v) if t - 0.3 <= q[0] <= t + 1.3]
            if cerca:
                s = max(s, min(0.9, max(0.1, (min(q[1] for q in cerca) - 3.5) / 5.0)))
                s += mosaico.JUEZ_PESA * max(-1.0, min(1.0, (sum(q[1] for q in cerca) / len(cerca) - 5.5) / 3.0))
                s -= ESPALDA_RESTA * sum(1 for q in cerca if q[2] == "cortada o de espaldas") / float(len(cerca))
            elif mirado and v.get("tipo") == "video":
                s -= SIN_MIRAR_RESTA
            if any(ru == v["ruta"] and t < b and t + 1.0 > a for ru, a, b, _h in ya):
                s -= YA_RESTA
            if viva and verdad[esc[n]]:              # (3104) VISTO: con los brazos arriba, un 10; la novia riendo con los del sombrero, un 8
                d_ = _dicho(v, t)
                if any(a - 0.01 <= t and t + 1.0 <= b + 0.01 for a, b in dichos[n]):
                    s = max(s, 0.45 + 0.45 * d_)
                s += DICHO_PESA[0] * d_ + SONRIE_SUMA * _sonrie(v, t) - 0.4 * (not _nitidos(v, [(t, t + 1.0)]))
            elif not vertical and _activa(3105):
                d_ = _dicho(v, t)                    # (un 4 o menos: la cabeza cortada, de espaldas, el piso)
                s += DICHO_PESA[1] * d_ - 0.5 * (d_ <= -0.7)
            seg[c] = s
        return seg[c]
    rapido, trozo = {}, {}

    def por_encima(n, x, d):                         # lo que vale un trozo, sin preguntar si algo lo ensucia
        c = (n, x, round(d, 2))
        if c not in rapido:
            v, k = tomas[n], max(1, int(round(d)))
            ss = [segundo(n, round((x + (d - 1.0) * i / max(1, k - 1)) / mosaico.PASO) * mosaico.PASO) for i in range(k)]
            f = ar._festejada(v, x, d) if v.get("tipo") == "video" else None
            junto = 0.6 * sum(ss) / k + 0.4 * min(ss)
            if viva and verdad[esc[n]] and d <= RAPIDO_S:
                junto += MEDIO_PESA * (segundo(n, round((x + d / 2.0 - 0.5) / mosaico.PASO) * mosaico.PASO) - junto)
            rapido[c] = junto + ELLA_SUMA * (float(f) if f is not None else 0.3) \
                - ((6.0 if viva and verdad[esc[n]] else 1.0) * VERTICAL_RESTA if not vertical and v.get("horizontal") is False else 0.0)
        return rapido[c]

    def vale(n, x, d):
        c = (n, x, round(d, 2))
        if c not in trozo and d <= RAPIDO_S and any(a - 0.01 <= x and x + d <= b + 0.01 for a, b in dichos[n]):
            tapado = any(q[1] <= 4 and x - 0.2 <= q[0] <= x + d + 0.2 for q in sabe.notas(tomas[n]))
            trozo[c] = por_encima(n, x, d) - DICHO_RESTA[tapado]
        if c not in trozo:
            v, resta = tomas[n], 0.0
            try:
                malo = v.get("tipo") == "video" and juez_plan.veredicto(plan, v, x, d)["malo"]
                resta = SUCIO_RESTA * bool(malo or plan.sucio_en(v, x, d)) + ARRANCA_RESTA * bool(ar._arranca_en(plan, v, x, d))
            except Exception:
                pass
            trozo[c] = por_encima(n, x, d) - resta
        return trozo[c]
    buenos = [_ratos(plan, v, sabe, tolera) for v in tomas]
    # (3104) para los planos cortos de la fiesta, también lo que solo falla por movido y la IA vio bien, y sus mejores instantes aunque haya gente delante
    dichos = [_ratos_dichos(plan, v, sabe) if viva and verdad[esc[n]] else [] for n, v in enumerate(tomas)]
    cortos = [_juntos(buenos[n] + _nitidos(v, _ratos(plan, v, sabe, True)) + dichos[n]) if viva and verdad[esc[n]] else buenos[n] for n, v in enumerate(tomas)]

    def sirve(n, d):
        return cortos[n] if d <= RAPIDO_S else buenos[n]
    listas = {}

    def lista(d):                                    # {escena: [(toma, inicio)]} lo mejor de cada toma para ese largo
        c = round(d, 2)
        if c not in listas:
            por = listas[c] = {}
            for n in range(len(tomas)):
                xs = {}
                for a, b in sirve(n, d):
                    x = math.ceil(a / mosaico.PASO - 1e-6) * mosaico.PASO
                    while x + d <= b + 1e-6:
                        xs[x] = por_encima(n, x, d)
                        x += mosaico.PASO
                pone, mira = [], 0
                for x in sorted(xs, key=lambda q: -xs[q]):
                    if len(pone) >= TROZOS or mira >= 3 * TROZOS or (pone and xs[x] < xs[pone[0]] - 0.35):
                        break
                    if all(abs(x - y) >= max(1.0, d / 2.0) for y in pone):
                        mira += 1
                        if vale(n, x, d) > xs[x] - SUCIO_RESTA + 0.01:       # nada malo a la vista
                            pone.append(x)
                if pone:
                    por.setdefault(esc[n], []).extend((n, x) for x in pone)
        return listas[c]
    durs = [float(h["dur"]) for h in ho]
    total = sum(durs[k] for k in range(n_h) if k not in fotos and not ho[k].get("foto_intro"))
    corto = lista(min(durs[desde:]))
    valen = []
    for n, e in enumerate(es):
        qs = sorted((vale(m, x, min(durs[desde:])) for m, x in corto.get(n, ())), reverse=True)
        valen.append((sum(b - a for v in e["tomas"] for a, b in cortos[por_ruta[v["ruta"]]]) if qs and qs[0] > 0.25 else 0.0,
                      sum(qs[:3]) / max(1, len(qs[:3]))))
    # (3105) una escena de un solo sitio (el ramo, el pastel, la bendición) no llena más que su parte; los preparativos, la ceremonia y el baile ya se
    # parten por lo que se ve
    por_escena = [min(PARTE_MAX * total, max(ESCENA_MIN_S, ESCENA_PARTE * total))
                  if not vertical and _activa(3105) and _nombre(e) and _nombre(e) not in LARGAS else PARTE_MAX * total for n, e in enumerate(es)]
    tapa = _tapados(ar, plan, ho, fotos, info) if not vertical and _activa(3103) else set()      # (3103) lo que tapa el cierre de fotos
    if viva:
        hay = [LLENA_PARTE * valen[n][0] if verdad[n] else 0.0 for n in range(len(es))]
        llena = 1.03 * sum(durs[k] for k in range(desde, n_h) if float(ho[k]["ini"]) >= float(fiesta_t) - 0.05 and k not in tapa)
        tope = FIESTA_S[0]
        while tope < FIESTA_S[1] and sum(min(tope, x) for x in hay) < llena:
            tope += 0.25
        por_escena = [max(2.0, min(tope, hay[n])) if verdad[n] else p for n, p in enumerate(por_escena)]
    if fiesta_t is None:
        metas = _metas(es, valen, total, ar.PESO_MOMENTO, por_escena)
        fiesta_t = info.get("fiesta_desde")
    else:                                            # (3103) lo de antes llena lo de antes, y la fiesta, desde que entra
        en = sum(durs[k] for k in range(desde, n_h) if float(ho[k]["ini"]) >= float(fiesta_t) - 0.05)
        de_antes = _metas([dict(e, m="CASA") if e["m"] == "FIESTA" else e for e in es], [(0.0, 0.0) if verdad[n] else q for n, q in enumerate(valen)],
                          max(1.0, total - en), dict(ar.PESO_MOMENTO, CASA=PESO_CASA), por_escena)
        de_noche = _metas(es, [q if verdad[n] else (0.0, 0.0) for n, q in enumerate(valen)], en, ar.PESO_MOMENTO, por_escena, GUSTA)
        metas = [x + (min(y, por_escena[n]) if viva and verdad[n] else y) for n, (x, y) in enumerate(zip(de_antes, de_noche))]
    ult = n_h - 1
    # lo que ya está puesto y no se toca: el avance y el cierre
    quietos = {}
    for k in [q for q in range(desde) if q not in fotos and not ho[q].get("foto_intro")] + [ult]:
        r = (el[k][0] or {}).get("ruta")
        if r in por_ruta:
            quietos[k] = (por_ruta[r], float(el[k][1] or 0.0))
    libres = list(range(desde, ult))
    # (3103) lo que tapa el cierre de fotos con el nombre no se ve: ni gasta tomas ni llena escenas. Y el golpe donde entra la fiesta, con su entrada
    golpe = next((k for k in libres if viva and float(ho[k]["ini"]) >= float(fiesta_t) - 0.05), None)
    primera = next((n for n, x in enumerate(verdad) if x and valen[n][0] > 0), None)
    gancho = desde if vertical and desde < ult - 2 and not ho[desde].get("foto_intro") and _activa(3105) else None
    tope_dron = max(1, len(libres) // ar.DRON_CADA_HUECOS)
    aereas = [n for n, v in enumerate(tomas) if v.get("tipo") == "dron"]
    try:
        import analizar_material
        cosas = [n for n, v in enumerate(tomas) if v.get("tipo") == "video" and analizar_material.es_decoracion(v)]
    except Exception:
        cosas = []
    tope_deco = max(1, int(round(DECO_PARTE * len(libres))))
    objetos = [n for n, v in enumerate(tomas) if v.get("tipo") == "video" and solo_cosas(v)] if _activa(2873) else []
    tope_cosas = max(COSAS_MIN, int(round(COSAS_PARTE * len(libres))))
    if vertical and _activa(3105):                   # (en un reel corto, uno basta)
        tope_cosas = 1 if total < 40.0 else 2
    quietas = set(objetos) | set(cosas)
    usos, lejos = (USOS_VERTICAL, LEJOS_S[1]) if vertical else (ar.USOS_TOMA, LEJOS_S[0])
    parecidos = {}

    def igual(p, dp, q, dq):
        a, b = (p[0], round(p[1] + dp / 2.0)), (q[0], round(q[1] + dq / 2.0))
        c = (a, b) if a <= b else (b, a)
        if c not in parecidos:
            parecidos[c] = ar._repite(ar._huellas_en(plan, tomas[a[0]], a[1]), [ar._huellas_en(plan, tomas[b[0]], b[1])])
        return parecidos[c]

    # (23-dic, mejora 2872; VISTO en seco en el AUTOMATICO 1 de la boda 62, con doce tomas verticales para 17 planos: la novia con
    # el ramo, el mismo trozo dos veces seguidas) sin tomas bastantes, un plano más largo antes que repetir: dos huecos seguidos
    # con la toma de corrido no son un corte; el mismo trozo otra vez, dos faltas
    seguir = _activa(2872)

    def sigue(ps, k):
        a, b = ps.get(k - 1), ps.get(k)
        return seguir and a is not None and b is not None and a[0] == b[0] and abs(b[1] - a[1] - durs[k - 1]) <= SIGUE_S

    def par(ps, k):                                  # (lo que resta, faltas) el plano k por el que tiene justo antes
        a, b = ps.get(k - 1), ps.get(k)
        if a is None or b is None:
            return 0.0, 0
        if sigue(ps, k):                             # (lo que dura el rato entero, en toma; en la fiesta, un corte es un corte: 3104)
            return SIGUE_RESTA * (2.5 if viva and k in libres and float(ho[k]["ini"]) > float(fiesta_t) else 1.0), 0
        if a[0] == b[0]:
            junto = min(a[1] + durs[k - 1], b[1] + durs[k]) - max(a[1], b[1])
            return HORA_RESTA * (b[1] < a[1]), 1 + (seguir and junto > 0.3 * min(durs[k - 1], durs[k]))
        r, mal = IGUAL_RESTA if igual(a, durs[k - 1], b, durs[k]) else 0.0, 0
        if k - 1 >= desde and k < ult and k - 1 != gancho:
            if _activa(3105) and (a[0] in quietas or b[0] in quietas) and tomas[a[0]].get("momento") == tomas[b[0]].get("momento") == "MAQUILLAJE":
                if a[0] in quietas and b[0] in quietas:
                    return r + COSAS_SEGUIDAS, 0
                if b[0] in quietas:
                    return r, 0
                j = k - 2                            # el orden, contra el último plano con gente (de la bata al vestido, nunca al revés)
                while j >= desde and j != gancho and j in ps and ps[j][0] in quietas:
                    j -= 1
                if j < desde or j == gancho or j not in ps:
                    return r, 0
                a = ps[j]
            ea, eb = esc[a[0]], esc[b[0]]
            mal = int(eb < ea)                       # el día no vuelve atrás
            if ea == eb and hora[a[0]] is not None and hora[b[0]] is not None and \
                    hora[b[0]] + b[1] < hora[a[0]] + a[1]:
                r += HORA_RESTA
                mal = int(hora[b[0]] + b[1] < hora[a[0]] + a[1] - RATO_S)
        return r, mal

    def dos(ps, k):
        return CERCA_RESTA if k - 2 in ps and k in ps and ps[k - 2][0] == ps[k][0] else 0.0

    def suelto(ps, k):
        n, x = ps[k]
        r = durs[k] * vale(n, x, durs[k]) * (ABRE_VALE if k == 0 else 0.3 if k in tapa else 1.0)      # lo primero que se ve, de lo mejor
        if k == golpe and esc[n] == primera:
            r += ENTRA_SUMA
        if k == gancho:
            v = tomas[n]
            sale = str((v.get("ia") or {}).get("escena") or "").lower()
            r += GANCHO_SUMA * (_dicho(v, x + durs[k] / 2.0 - 0.5) + 0.6 * bool(v.get("prota")) - 1.5 * (n in quietas) + 0.4 * (esc[n] > 0 and v.get("momento") != "MAQUILLAJE")
                                + 1.0 * bool(re.search(r"\bnovia|novios|pareja|quincea|festejad", sale)))
        if fiesta_t is not None and k >= desde:
            entro = float(ho[k]["ini"]) >= float(fiesta_t) - 0.05
            if entro and not (verdad[esc[n]] if info.get("fiesta_entra") else tomas[n].get("momento") == "FIESTA"):
                r -= FUERA_RESTA if info.get("fiesta_entra") else 4.0
            elif not entro and info.get("fiesta_entra") and verdad[esc[n]]:
                r -= FUERA_RESTA                     # (3103) ni la fiesta antes de su canción
        return r

    def toma(sitios, ps, n):                         # (lo que resta, faltas) una toma por salir varias veces
        ks, largo = [k for k in sitios.get(n, ()) if k not in tapa] if tapa else sitios.get(n, ()), 0.0
        if len(ks) < 2:
            return 0.0, 0
        if seguir:                                   # lo que va de corrido cuenta una vez, y resta lo que dura de más el rato ENTERO
            # (MEDIDO en seco, por parejas: 12 s seguidos de una toma en la Horizontal 2 sin ceremonia; así, 8)
            corridos = []
            for k in sorted(ks):
                if corridos and corridos[-1][2] == k - 1 and sigue(ps, k):
                    corridos[-1][1:] = [ps[k][1] + durs[k], k]
                else:
                    corridos.append([ps[k][1], ps[k][1] + durs[k], k])
            largo = CORRIDO_RESTA * sum(max(0.0, b - a - CORRIDO_S) for a, b, k in corridos if b - a > durs[k] + 0.1)
            ks = corridos
            if len(ks) < 2:
                return largo, 0
            tr = sorted((a, b) for a, b, _k in corridos)
        else:
            tr = sorted((ps[k][1], ps[k][1] + durs[k]) for k in ks)
        return largo + USO_RESTA + TERCERA_RESTA * max(0, len(ks) - 2), \
            max(0, len(ks) - usos) + sum(1 for a, b in zip(tr, tr[1:]) if b[0] < a[1] + lejos)

    def escena(dura, n):
        s, m = dura.get(n, 0.0), metas[n]
        g = FALTA_SUMA * m * (1.0 - math.exp(-s / m)) if m > 0.1 else -0.5 * s
        return g - PARTE_RESTA * max(0.0, s - por_escena[n])

    def junta(ps):
        sitios, dura = {}, {}
        for k, (n, _x) in ps.items():
            sitios.setdefault(n, []).append(k)
            dura[esc[n]] = dura.get(esc[n], 0.0) + durs[k] * (k not in tapa)
        return sitios, dura

    def vuelo(sitios):
        return 3.0 * max(0, sum(len(sitios.get(n, ())) for n in aereas) - tope_dron) \
            + DECO_RESTA * max(0, sum(len(sitios.get(n, ())) for n in cosas) - tope_deco) \
            + DECO_RESTA * (2.5 if vertical and _activa(3105) else 1.0) * max(0, sum(len(sitios.get(n, ())) for n in objetos) - tope_cosas)

    def cuentas(ps, sitios, dura, cuales, k1, k2, ns, ess):
        """(lo que vale, faltas) de esos planos, parejas, tomas y escenas."""
        v, mal = sum(suelto(ps, k) for k in cuales) + sum(escena(dura, n) for n in ess) - vuelo(sitios), 0
        for q in [par(ps, k) for k in k1] + [toma(sitios, ps, n) for n in ns]:
            v -= q[0]
            mal += q[1]
        return v - sum(dos(ps, k) for k in k2), mal

    def todo(ps):
        sitios, dura = junta(ps)
        v, mal = cuentas(ps, sitios, dura, ps, ps, ps, list(sitios), range(len(es)))
        return v - NO[1] * mal
    azar = random.Random(SEMILLA + vez)
    # de salida: las escenas en su orden, cada una con los huecos que le tocan
    ps, k = dict(quietos), desde
    sale = [n for n in range(len(es)) if metas[n] > 0]
    suma = sum(metas[n] for n in sale) or 1.0
    corre, largo, va = 0.0, sum(durs[q] for q in libres), 0
    for q in libres:
        pos, lleva, toca = (corre + durs[q] / 2.0) / largo * suma, 0.0, sale[-1]
        corre += durs[q]
        for n in sale:
            lleva += metas[n]
            if lleva >= pos:
                toca = n
                break
        por, antes_n = lista(durs[q]), ps[q - 1][0] if q - 1 in ps else None
        caben = sorted((e for e in por if e >= va and metas[e] > 0), key=lambda e: abs(e - max(toca, va))) or sorted(por, reverse=True)
        li = next((xs for xs in ([c for c in por[e] if c[0] != antes_n] for e in caben) if xs), None) or \
            next((por[e] for e in caben), None)
        if li is None:
            return None                              # ni un trozo bueno de ese largo en todo el evento
        ps[q] = azar.choice(li)
        va = max(va, esc[ps[q][0]]) if q != gancho else va
    sitios, dura = junta(ps)
    t, mal = cuentas(ps, sitios, dura, ps, ps, ps, list(sitios), range(len(es)))
    mejor = (t - NO[1] * mal, dict(ps))
    # (3105: con los detalles cambiando de sitio, a los reels de 17 planos no les bastaban 6800 pasos y ella salía vestida de novia antes de maquillarse)
    pasos = min(PASOS_FIESTA, 1600 * len(libres)) if vertical and _activa(3105) else min(PASOS_FIESTA if viva else PASOS, 400 * len(libres))
    for i in range(pasos):
        calor = CALOR[0] * (CALOR[1] / CALOR[0]) ** (i / float(pasos))
        no = NO[0] * (NO[1] / NO[0]) ** (i / float(pasos))
        q, que, cambia = azar.choice(libres), azar.random(), {}
        e0 = esc[ps[q - 1][0]] if q > desde and q - 1 != gancho else 0
        e1 = esc[ps[q + 1][0]] if q + 1 < ult and q != gancho else len(es) - 1
        if q == gancho:
            que *= 0.5                               # (el gancho solo cambia de trozo: los demás no se corren por él)
        w = azar.choice(libres) if _activa(3105) and ps[q][0] in quietas and azar.random() < 0.25 else q
        if w != q and gancho not in (q, w) and tomas[ps[q][0]].get("momento") == tomas[ps[w][0]].get("momento") == "MAQUILLAJE":
            a_, b_ = ps[q], ps[w]                    # (3105) un detalle cambia de sitio con otro plano de los preparativos
            xs = [y for y in lista(durs[q]).get(esc[b_[0]], ()) if y[0] == b_[0]]
            ys = [y for y in lista(durs[w]).get(esc[a_[0]], ()) if y[0] == a_[0]]
            if not xs or not ys:
                continue
            cambia = {q: min(xs, key=lambda y: abs(y[1] - b_[1])), w: min(ys, key=lambda y: abs(y[1] - a_[1]))}
        elif que < 0.5:                                # otro trozo, de su escena, la de antes, la de después o una de en medio
            por = lista(durs[q])
            caben = [e for e in por if e0 <= e <= e1 and metas[e] > 0]
            if not caben:
                continue
            cambia[q] = azar.choice(por[azar.choice(caben)])
        elif que < 0.65:                             # un poco antes o después
            n, x = ps[q][0], ps[q][1] + azar.choice((-1.0, -0.5, 0.5, 1.0))
            if seguir and que > 0.58:                # o de corrido con el de antes o con el que sigue
                if azar.random() < 0.5 and q - 1 >= desde and q - 1 in ps:
                    n, x = ps[q - 1][0], round(ps[q - 1][1] + durs[q - 1], 3)
                elif q + 1 < ult:
                    n, x = ps[q + 1][0], round(ps[q + 1][1] - durs[q], 3)
            if not any(a - 0.01 <= x and x + durs[q] <= b + 0.01 for a, b in sirve(n, durs[q])):
                continue
            cambia[q] = (n, x)
        else:                                        # sale un plano y entra otro más allá: los de en medio se corren uno
            w = azar.choice(libres) if azar.random() < 0.3 else \
                min(max(desde, q + azar.choice((-5, -3, -2, -1, 1, 2, 3, 5))), ult - 1)
            if w == q or w == gancho:
                continue
            paso = 1 if w > q else -1
            for c in range(q, w, paso):
                p = ps[c + paso]
                de_ella = lista(durs[c]).get(esc[p[0]], ())
                xs = [y for y in de_ella if y[0] == p[0]] or de_ella      # si no cabe en ese largo, otra de su escena
                if not xs and viva:                  # (3104) o de la que sigue (VISTO: un trozo de 1 s en medio no dejaba pasar a los demás y la
                    al = ps.get(c + 2 * paso) if min(q, w) <= c + 2 * paso <= max(q, w) else None      # hora loca se quedaba con cinco huecos)
                    xs = lista(durs[c]).get(esc[al[0]], ()) if al else ()
                    xs = xs or lista(durs[c]).get(esc[(cambia.get(c - paso) or p)[0]], ())
                if not xs:
                    break
                cambia[c] = min(xs, key=lambda y: abs(y[1] - p[1]))
            if len(cambia) < abs(w - q):
                continue
            f0 = esc[ps[w][0]] if paso > 0 else esc[ps[w - 1][0]] if w > desde else 0
            f1 = (esc[ps[w + 1][0]] if w + 1 < ult else len(es) - 1) if paso > 0 else esc[ps[w][0]]
            caben = [e for e in lista(durs[w]) if f0 <= e <= f1 and metas[e] > 0]
            if not caben:
                continue
            cambia[w] = azar.choice(lista(durs[w])[azar.choice(caben)])
        toca1 = {k for c in cambia for k in ((c, c + 1, c + 2, c + 3, c + 4) if _activa(3105) else (c, c + 1))} & set(ps)
        toca2 = {k for c in cambia for k in (c, c + 2)} & set(ps)
        ns = {ps[c][0] for c in cambia} | {n for n, _x in cambia.values()}
        ess = {esc[n] for n in ns}

        def pon(nuevos):
            for c, p in nuevos.items():
                n0 = ps[c][0]
                sitios[n0].remove(c)
                dura[esc[n0]] -= durs[c] * (c not in tapa)
                ps[c] = p
                sitios.setdefault(p[0], []).append(c)
                dura[esc[p[0]]] = dura.get(esc[p[0]], 0.0) + durs[c] * (c not in tapa)
        era = {c: ps[c] for c in cambia}
        v0, m0 = cuentas(ps, sitios, dura, cambia, toca1, toca2, ns, ess)
        pon(cambia)
        v1, m1 = cuentas(ps, sitios, dura, cambia, toca1, toca2, ns, ess)
        sube = v1 - v0 - no * (m1 - m0)
        if sube >= 0 or azar.random() < math.exp(sube / calor):
            t, mal = t + v1 - v0, mal + m1 - m0
            if t - NO[1] * mal > mejor[0] + 1e-6:
                mejor = (t - NO[1] * mal, dict(ps))
        else:
            pon(era)
    ps = mejor[1]
    # (2872) de corrido DE VERDAD: ni un tirón de 0,3 s al pasar al trozo que sigue (cuáles siguen, antes de mover ninguno: al
    # correr el segundo, el tercero dejaba de seguirlo y se quedaba con medio segundo de salto)
    for k in [q for q in libres if sigue(ps, q)]:
        x, n = round(ps[k - 1][1] + durs[k - 1], 3), ps[k][0]
        if x + durs[k] <= float(tomas[n].get("dur") or 0.0) - 0.05 and \
                any(a - SIGUE_S - 0.01 <= x and x + durs[k] <= b + SIGUE_S + 0.01 for a, b in sirve(n, durs[k])):
            ps[k] = (n, x)
    nuevas = el[:desde] + [(tomas[ps[k][0]], round(ps[k][1], 3), durs[k]) for k in libres] + [el[ult]]
    _componer.dichos = {(tomas[ps[k][0]]["ruta"], round(ps[k][1], 3)) for k in libres if durs[k] <= RAPIDO_S and
                        any(a - 0.01 <= ps[k][1] and ps[k][1] + durs[k] <= b + 0.01 for a, b in dichos[ps[k][0]])}
    viejas = {k: (por_ruta[(el[k][0] or {}).get("ruta")], float(el[k][1] or 0.0)) for k in range(desde, n_h)
              if (el[k][0] or {}).get("ruta") in por_ruta}
    viejas.update(quietos)
    if todo(ps) <= todo(viejas):                     # como estaba ya era lo mejor
        return None
    sitios, dura = junta(ps)
    return cuentas(ps, sitios, dura, ps, ps, ps, list(sitios), range(len(es)))[1], nuevas, ho, _componer.dichos


def preparativos_en_orden(ar, plan, elegidas, huecos, fijos=(), vertical=False):
    """(3105; VISTO en el AUTOMATICO 1 armado de verdad: vestida de novia a los 13 s y otra vez en camiseta, maquillándose, a los 22) Lo último del plan: los
    planos de ella en los preparativos, a su hora; los de solo cosas se quedan donde están. Cambia de sitio las tomas, no los cortes. Cuántos cambió."""
    sabe, n = _sabe(plan), 0

    def es_suyo(k):
        v = elegidas[k][0] or {}
        return k not in fijos and not huecos[k].get("foto_intro") and v.get("tipo") == "video" and v.get("momento") == "MAQUILLAJE" and not solo_cosas(v) and \
            v.get("reloj") != "dudoso" and ar._instante(v, 0.0) is not None and not (vertical and k == 0)

    def cabe(e, d):
        """Dónde empieza ese trozo si dura d, dentro de lo bueno de su toma y cerca de donde estaba; None si no cabe."""
        x, mejor = float(e[1] or 0.0), None
        for a, b in _ratos(plan, e[0], sabe, True):
            if b - a >= d - 0.01:
                y = min(max(x, a), b - d)
                if mejor is None or abs(y - x) < abs(mejor - x):
                    mejor = y
        largo = float(e[0].get("dur") or 0.0)
        if mejor is None and largo >= d + 0.8:       # (en lo bueno faltaba una décima, y ella seguía al revés) manda el orden
            mejor = min(max(x, 0.4), largo - d - 0.4)
        return mejor
    ks = [k for k in range(min(len(elegidas), len(huecos)) - 1) if es_suyo(k)]
    for _v in ks:
        movio = False
        for i, j in zip(ks, ks[1:]):
            a, b = elegidas[i], elegidas[j]
            if ar._instante(a[0], float(a[1] or 0.0)) <= ar._instante(b[0], float(b[1] or 0.0)) + 60.0:
                continue
            x, y = cabe(b, float(a[2])), cabe(a, float(b[2]))
            if x is None or y is None:
                continue
            elegidas[i], elegidas[j] = (b[0], round(x, 3), a[2]), (a[0], round(y, 3), b[2])
            n, movio = n + 1, True
        if not movio:
            break
    return n


def _dicho(v, t):
    """-1..1: la nota que la IA grande le puso al instante de ese segundo (ia.instantes_dicho, uno cada 3 s): 10 = 1, 6,5 = 0, 3 = -1. Sin instante
    cerca, un poco menos que nada: lo que nadie miró no gana a lo que se vio bien."""
    mejor = None
    for q, x in ((v.get("ia") or {}).get("instantes_dicho") or {}).items():
        try:
            lejos, nota = abs(float(q) - (t + 0.5)), float(x[0])
        except (TypeError, ValueError, IndexError):
            continue
        if lejos <= DICHO_S and (mejor is None or lejos < mejor[0]):
            mejor = (lejos, nota)
    return -0.15 if mejor is None else max(-1.0, min(1.0, (mejor[1] - 6.5) / 3.5))


def _juntos(ratos):
    """Los ratos que se pisan, unidos."""
    out = []
    for a, b in sorted(ratos):
        if out and a <= out[-1][1] + 0.01:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def _ratos_dichos(plan, v, sabe):
    """[(a, b)] alrededor de cada instante que la IA grande vio BIEN (DICHO_VALE o más) y que no se ve mal de verdad (borroso, a oscuras). VISTO: la hora
    loca entera quedaba fuera porque el juez de cuadros pide que no haya nadie delante, y en una pista llena siempre hay alguien."""
    por, dur = list((getattr(plan, "_mapas", None) or {}).get(v["ruta"]) or []), float(v.get("dur") or 0.0)
    notas, out = sabe.notas(v), []
    for q, x in ((v.get("ia") or {}).get("instantes_dicho") or {}).items():
        try:
            t, nota, dice = float(q), float(x[0]), str(x[1] if len(x) > 1 else "")
        except (TypeError, ValueError, IndexError):
            continue
        cerca = [c for c in notas if abs(c[0] - t) <= 1.0]
        if nota < DICHO_VALE or _BEBEN.search(dice) or any(c[1] <= 2 or c[2] in ("borrosa", "movida", "a oscuras") for c in cerca):
            continue
        if nota < DICHO_VALE + 1 and not _algo_pasa(v, t):
            continue                                 # un 7 pelado no basta: que se vea una risa, un baile, un brindis (VISTO: la fila de los regalos, a oscuras)
        a, b = max(0.3, t - DICHO_ANCHO_S), min(dur - mosaico.BORDE_S, t + DICHO_ANCHO_S)
        malo = [k for k in range(int(a / mosaico.PASO), min(len(por), int(math.ceil(b / mosaico.PASO)))) if (por[k] or "") in DICHO_NO]
        antes, luego = [k for k in malo if (k + 0.5) * mosaico.PASO <= t], [k for k in malo if (k + 0.5) * mosaico.PASO > t]
        if any(abs((k + 0.5) * mosaico.PASO - t) <= 0.5 for k in malo):
            continue
        a, b = max(a, (max(antes) + 1) * mosaico.PASO if antes else a), min(b, min(luego) * mosaico.PASO if luego else b)
        if b - a >= 1.0:
            out += [r for r in _nitidos(v, [(a, b)]) if r[0] <= t <= r[1]]
    return _juntos(out)


def _algo_pasa(v, t):
    """¿En ese instante la IA marcó algo que pasa (risas, baile, brindis, beso…)?"""
    return any(len(q) > 1 and abs(float(q[0]) - t) <= 0.6 and set(q[1] or ()) - {"votos", "entrada"} for q in (v.get("ia") or {}).get("instantes") or [])


def _nitidos(v, ratos):
    """De esos ratos, lo que está nítido (vista.nit, cada medio segundo), en trozos de 1 s o más. Sin esa medida, como estaban."""
    nit = (v.get("vista") or {}).get("nit") or []
    if len(nit) < 2:
        return list(ratos)
    paso, out, luz, quema = float(v.get("dur") or 0.0) / len(nit), [], v.get("color") or [], (v.get("vista") or {}).get("quem") or []
    for a, b in ratos:
        ini = None
        for k in range(int(a / paso), min(len(nit), int(math.ceil(b / paso - 1e-6))) + 1):
            bien = k < min(len(nit), int(math.ceil(b / paso - 1e-6))) and float(nit[k]) >= NITIDO and \
                (k >= len(luz) or not luz[k] or float(luz[k][0]) >= LUZ_MIN) and (k >= len(quema) or float(quema[k]) <= QUEMA_MAX)
            if bien and ini is None:
                ini = max(a, k * paso)
            elif not bien and ini is not None:
                if min(b, k * paso) - ini >= 0.95:
                    out.append((ini, min(b, k * paso)))
                ini = None
    return out


def _sonrie(v, t):
    """¿En ese segundo la IA vio a alguien riendo o sonriendo?"""
    return any(len(q) > 1 and abs(float(q[0]) - (t + 0.5)) <= DICHO_S and {"risas", "sonrisa"} & set(q[1] or ()) for q in (v.get("ia") or {}).get("instantes") or [])


def _tapados(ar, plan, ho, fotos, info):
    """{hueco} los del final que tapa el cierre de fotos con el nombre (armar_ref._final_composicion, 2543), si lo va a haber."""
    try:
        import motor
        est = motor.leer_estado()
        if not info.get("automatico") or info.get("solo") or info.get("vertical") or not _activa(2543) or \
                str(est.get("final_tipo") or "").lower() == "fiesta":
            return set()
        if len(ar._fotos_buenas(plan, False)) < ar.FINAL_FOTOS_N + len(fotos or ()):
            return set()
        sitios, largo = set(), 0.0
        for k in range(len(ho) - 1, 0, -1):
            if ho[k].get("foto_intro") or k in fotos or str(ho[k].get("titulo") or "").strip():
                break
            sitios.add(k)
            largo += float(ho[k]["dur"])
            if largo >= ar.FINAL_FOTOS_S[0]:
                break
        return sitios if ar.FINAL_FOTOS_S[0] <= largo <= ar.FINAL_FOTOS_S[1] else set()
    except Exception:
        return set()


def _ratos(plan, v, sabe, tolera=False):
    """[(a, b)] lo que sirve de la toma: lo que nada marca y lo marcado que el juez de cuadros ya miró y vio bien."""
    try:
        por = []
        if v.get("tipo") == "video":
            plan.vista(v)
            por = list(plan._mapas.get(v["ruta"]) or [])
        if not por:
            return [(float(a), float(b)) for a, b in plan.utiles(v, [v.get("momento")] if v.get("tramos") else None)]
        notas = sabe.notas(v)
        ok = []
        for k, m in enumerate(por):
            t = (k + 0.5) * mosaico.PASO
            cerca = [q[1] for q in notas if abs(q[0] - t) <= mosaico.JUEZ_CERCA_S]
            m = m or ""
            if tolera and m in mosaico.MOVIDO and not cerca and mosaico.lo_que_vio(v, t - 0.5, 1.0) > 0.0:
                m = ""
            if m.startswith("ya la vio"):                # (el mapa del plan ya cuenta lo que dijo el juez)
                cerca = [0]
            ok.append((not m and (not cerca or min(cerca) > JUEZ_MALA)) or bool(cerca) and min(cerca) >= JUEZ_BIEN)
        ratos, k, dur = [], 0, float(v.get("dur") or 0.0)
        while k < len(ok):
            j = k
            while j < len(ok) and ok[j]:
                j += 1
            if j > k:
                ratos.append((max(k * mosaico.PASO, mosaico.PASO), min(j * mosaico.PASO, dur - mosaico.BORDE_S)))
            k = max(j, k + 1)
        if v.get("tramos"):
            suyos = [(a, b) for a, b, m in v["tramos"] if m == v.get("momento")]
            ratos = [(max(a, c), min(b, d)) for a, b in ratos for c, d in suyos]
        return [(a, b) for a, b in ratos if b - a >= 1.0]
    except Exception:
        return []


class _Nada:
    @staticmethod
    def notas(_v):
        return []


def _sabe(plan):
    """Lo que el juez de cuadros ya miró (su memoria: aquí no se mira nada nuevo)."""
    try:
        return mosaico.Sabe(plan, plan.ojo().f)
    except Exception:
        return _Nada


def _cuenta(elegidas, huecos, de, fotos=(), desde=0):
    """Cómo queda un plan: escenas distintas, la parte del video de la más larga, el plano más largo, vueltas atrás."""
    dura, atras, va = {}, 0, None
    largo = 0.0
    for k, (e, h) in enumerate(zip(elegidas, huecos)):
        if k in fotos or h.get("foto_intro"):
            continue
        n = de.get((e[0] or {}).get("ruta"))
        d = float(h["dur"])
        largo = max(largo, d)
        dura[n] = dura.get(n, 0.0) + d
        if n is not None and desde <= k < len(elegidas) - 1:
            atras += va is not None and n < va
            va = n
    return {"escenas": len([n for n in dura if n is not None]), "dura": dura, "largo": largo, "atras": atras,
            "parte": 100.0 * max([s for n, s in dura.items() if n is not None], default=0.0) / (sum(dura.values()) or 1.0)}

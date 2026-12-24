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


def _metas(es, valen, total, pesos):
    """[segundos] lo que le toca a cada escena: su parte del momento del día (pesos), según lo bueno que tiene."""
    fuerza = [math.sqrt(min(60.0, s)) * (0.4 + q) if s >= PLANO_MIN_S else 0.0 for s, q in valen]
    por_m = {}
    for e, f in zip(es, fuerza):
        por_m[e["m"]] = por_m.get(e["m"], 0.0) + f
    suma = sum(pesos.get(m, 0.3) for m, f in por_m.items() if f > 0) or 1.0
    # de una escena con una sola toma cabe un plano: dos seguidos de la misma toma no van
    topes = [min(PARTE_MAX * total * 0.95, 5.0 if len(e["tomas"]) == 1 else 1e9) for e in es]
    metas = [total * pesos.get(e["m"], 0.3) / suma * f / por_m[e["m"]] if f > 0 else 0.0 for e, f in zip(es, fuerza)]
    for _v in range(6):                              # lo que le sobra a la que pasa de su tope, a las demás
        sobra = sum(max(0.0, x - y) for x, y in zip(metas, topes))
        caben = [k for k, x in enumerate(metas) if 0 < x < topes[k]]
        if sobra < 0.1 or not caben:
            break
        base = sum(metas[k] for k in caben)
        metas = [min(x, topes[k]) + (sobra * x / base if k in caben else 0.0) for k, x in enumerate(metas)]
    return metas


def aplicar(ar, plan, elegidas, huecos, momento_de, fotos=(), avance=(), vertical=False, info=None):
    """Cambia en su sitio elegidas, huecos y momento_de. Devuelve lo que hizo, en una línea, o None si no cambió nada."""
    aplicar.de, info = {}, info or {}
    n_t = min(len(elegidas), len(huecos))
    fijos = [k for k in range(n_t) if k in fotos or huecos[k].get("foto_intro") or k in avance]
    desde = max(fijos, default=-1) + 1
    if n_t - desde < 4 or len(elegidas) != len(huecos) or not hasattr(plan, "utiles"):
        return None
    # las que tienen poca parte buena («accidentales»), también en vertical, si la IA les vio algo bueno
    pocas = [v for v in getattr(plan, "vids_accidentales", None) or [] if mosaico.algo_bueno(v)] if vertical else []
    tomas = [v for v in list(plan.vids) + pocas if v.get("tipo") in ("video", "dron") and v.get("ruta") and not v.get("descartar")
             and not v.get("ladeada") and (not vertical or ar.solo_vertical(v))]
    es = escenas(ar, plan, tomas)
    if len(es) < 2:
        return None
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
    faltas, nuevas, ho = mejor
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
    partir(ho, desde, golpes, max_s)
    k = desde
    while k + 2 < len(ho):                           # (el del cierre se queda como está)
        if float(ho[k + 1]["fin"]) - float(ho[k]["ini"]) <= junta_s:
            ho[k] = dict(ho[k], fin=ho[k + 1]["fin"], dur=round(float(ho[k + 1]["fin"]) - float(ho[k]["ini"]), 3))
            del ho[k + 1]
        else:
            k += 1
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
            s += mosaico.VIO_PESA * vio - (MARCADO_RESTA if tolera and mosaico.movido(plan, v, t) else 0.0)
            cerca = [q for q in sabe.notas(v) if t - 0.3 <= q[0] <= t + 1.3]
            if cerca:
                s = max(s, min(0.9, max(0.1, (min(q[1] for q in cerca) - 3.5) / 5.0)))
                s += mosaico.JUEZ_PESA * max(-1.0, min(1.0, (sum(q[1] for q in cerca) / len(cerca) - 5.5) / 3.0))
                s -= ESPALDA_RESTA * sum(1 for q in cerca if q[2] == "cortada o de espaldas") / float(len(cerca))
            elif mirado and v.get("tipo") == "video":
                s -= SIN_MIRAR_RESTA
            if any(ru == v["ruta"] and t < b and t + 1.0 > a for ru, a, b, _h in ya):
                s -= YA_RESTA
            seg[c] = s
        return seg[c]
    rapido, trozo = {}, {}

    def por_encima(n, x, d):                         # lo que vale un trozo, sin preguntar si algo lo ensucia
        c = (n, x, round(d, 2))
        if c not in rapido:
            v, k = tomas[n], max(1, int(round(d)))
            ss = [segundo(n, round((x + (d - 1.0) * i / max(1, k - 1)) / mosaico.PASO) * mosaico.PASO) for i in range(k)]
            f = ar._festejada(v, x, d) if v.get("tipo") == "video" else None
            rapido[c] = 0.6 * sum(ss) / k + 0.4 * min(ss) + ELLA_SUMA * (float(f) if f is not None else 0.3) \
                - (VERTICAL_RESTA if not vertical and v.get("horizontal") is False else 0.0)
        return rapido[c]

    def vale(n, x, d):
        c = (n, x, round(d, 2))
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
    listas = {}

    def lista(d):                                    # {escena: [(toma, inicio)]} lo mejor de cada toma para ese largo
        c = round(d, 2)
        if c not in listas:
            por = listas[c] = {}
            for n in range(len(tomas)):
                xs = {}
                for a, b in buenos[n]:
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
        valen.append((sum(b - a for v in e["tomas"] for a, b in buenos[por_ruta[v["ruta"]]]) if qs and qs[0] > 0.25 else 0.0,
                      sum(qs[:3]) / max(1, len(qs[:3]))))
    metas = _metas(es, valen, total, ar.PESO_MOMENTO)
    fiesta_t = info.get("fiesta_desde")
    ult = n_h - 1
    # lo que ya está puesto y no se toca: el avance y el cierre
    quietos = {}
    for k in [q for q in range(desde) if q not in fotos and not ho[q].get("foto_intro")] + [ult]:
        r = (el[k][0] or {}).get("ruta")
        if r in por_ruta:
            quietos[k] = (por_ruta[r], float(el[k][1] or 0.0))
    libres = list(range(desde, ult))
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
        if sigue(ps, k):
            return SIGUE_RESTA, 0                    # (lo que dura el rato entero, en toma)
        if a[0] == b[0]:
            junto = min(a[1] + durs[k - 1], b[1] + durs[k]) - max(a[1], b[1])
            return HORA_RESTA * (b[1] < a[1]), 1 + (seguir and junto > 0.3 * min(durs[k - 1], durs[k]))
        r, mal = IGUAL_RESTA if igual(a, durs[k - 1], b, durs[k]) else 0.0, 0
        if k - 1 >= desde and k < ult:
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
        r = durs[k] * vale(n, x, durs[k]) * (ABRE_VALE if k == 0 else 1.0)      # lo primero que se ve, de lo mejor
        if fiesta_t is not None and k >= desde and float(ho[k]["ini"]) >= float(fiesta_t) - 0.05 and tomas[n].get("momento") != "FIESTA":
            r -= 4.0
        return r

    def toma(sitios, ps, n):                         # (lo que resta, faltas) una toma por salir varias veces
        ks, largo = sitios.get(n, ()), 0.0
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
        return g - PARTE_RESTA * max(0.0, s - PARTE_MAX * total)

    def junta(ps):
        sitios, dura = {}, {}
        for k, (n, _x) in ps.items():
            sitios.setdefault(n, []).append(k)
            dura[esc[n]] = dura.get(esc[n], 0.0) + durs[k]
        return sitios, dura

    def vuelo(sitios):
        return 3.0 * max(0, sum(len(sitios.get(n, ())) for n in aereas) - tope_dron) \
            + DECO_RESTA * max(0, sum(len(sitios.get(n, ())) for n in cosas) - tope_deco) \
            + DECO_RESTA * max(0, sum(len(sitios.get(n, ())) for n in objetos) - tope_cosas)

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
        va = max(va, esc[ps[q][0]])
    sitios, dura = junta(ps)
    t, mal = cuentas(ps, sitios, dura, ps, ps, ps, list(sitios), range(len(es)))
    mejor = (t - NO[1] * mal, dict(ps))
    pasos = min(PASOS, 400 * len(libres))
    for i in range(pasos):
        calor = CALOR[0] * (CALOR[1] / CALOR[0]) ** (i / float(pasos))
        no = NO[0] * (NO[1] / NO[0]) ** (i / float(pasos))
        q, que, cambia = azar.choice(libres), azar.random(), {}
        e0 = esc[ps[q - 1][0]] if q > desde else 0
        e1 = esc[ps[q + 1][0]] if q + 1 < ult else len(es) - 1
        if que < 0.5:                                # otro trozo, de su escena, la de antes, la de después o una de en medio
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
            if not any(a - 0.01 <= x and x + durs[q] <= b + 0.01 for a, b in buenos[n]):
                continue
            cambia[q] = (n, x)
        else:                                        # sale un plano y entra otro más allá: los de en medio se corren uno
            w = azar.choice(libres) if azar.random() < 0.3 else \
                min(max(desde, q + azar.choice((-5, -3, -2, -1, 1, 2, 3, 5))), ult - 1)
            if w == q:
                continue
            paso = 1 if w > q else -1
            for c in range(q, w, paso):
                p = ps[c + paso]
                de_ella = lista(durs[c]).get(esc[p[0]], ())
                xs = [y for y in de_ella if y[0] == p[0]] or de_ella      # si no cabe en ese largo, otra de su escena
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
        toca1 = {k for c in cambia for k in (c, c + 1)} & set(ps)
        toca2 = {k for c in cambia for k in (c, c + 2)} & set(ps)
        ns = {ps[c][0] for c in cambia} | {n for n, _x in cambia.values()}
        ess = {esc[n] for n in ns}

        def pon(nuevos):
            for c, p in nuevos.items():
                n0 = ps[c][0]
                sitios[n0].remove(c)
                dura[esc[n0]] -= durs[c]
                ps[c] = p
                sitios.setdefault(p[0], []).append(c)
                dura[esc[p[0]]] = dura.get(esc[p[0]], 0.0) + durs[c]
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
                any(a - SIGUE_S - 0.01 <= x and x + durs[k] <= b + SIGUE_S + 0.01 for a, b in buenos[n]):
            ps[k] = (n, x)
    nuevas = el[:desde] + [(tomas[ps[k][0]], round(ps[k][1], 3), durs[k]) for k in libres] + [el[ult]]
    viejas = {k: (por_ruta[(el[k][0] or {}).get("ruta")], float(el[k][1] or 0.0)) for k in range(desde, n_h)
              if (el[k][0] or {}).get("ruta") in por_ruta}
    viejas.update(quietos)
    if todo(ps) <= todo(viejas):                     # como estaba ya era lo mejor
        return None
    sitios, dura = junta(ps)
    return cuentas(ps, sitios, dura, ps, ps, ps, list(sitios), range(len(es)))[1], nuevas, ho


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

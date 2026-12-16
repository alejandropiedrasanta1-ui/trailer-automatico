# -*- coding: utf-8 -*-
"""
pulido_ia.py - (8-dic) Ritmo, música, títulos y orden de la historia con lo que la IA grande dice de cada toma.

La persona (8-dic, tras el pase «de principio a fin» de Gemma 4 12B): «ok, pues mejorar el ritmo, la música, los títulos
y el orden de la historia». Cada toma trae ahora `ia['detalle']` (vision_ia.detalle, DETALLE_V 2): qué pasa, quién, el
plano, cómo se mueve la cámara, la fase del día, la emoción (1-5) y de dónde a dónde sirve. Aquí se usa en las
plantillas AUTOMÁTICAS (armar_ref.elegir_tomas), sin tocar lo que ya decide el resto:

  HISTORIA  momentos_a_la_frase   el cambio de momento (preparativos > ceremonia > fiesta) cae al empezar una frase de
                                  la canción, y la fiesta entra en la subida si queda cerca
            momentos_fuertes      lo que más emociona (4-5 de 5) entra en vez de lo más plano (1-2) de su momento, a su
                                  hora (el orden del día no se rompe)
            fases_completas       ninguna parte del día con tomas buenas (preparativos, ceremonia, sesión, recepción,
                                  fiesta) se queda sin salir
  RITMO     cortes_a_la_toma      el corte entre dos planos se corre a otro compás para que el plano LARGO sea el de la
                                  toma que lo pide (cámara que se mueve, emoción) y el corto el de la quieta o el detalle
  TÍTULOS   claves_de_la_ia       lo que la IA dice que pasa (beso, anillos, baile, pastel…) cuenta para elegir la frase
            donde_la_frase        la frase va sobre el plano que más emociona de su trozo

Todo es «si se puede»: sin `detalle` en las tomas, o sin compases fiables en la canción, no cambia nada.
"""
import re

DETALLE_V = 2
EMO_ALTA = 4                 # desde aquí una toma «emociona» (IA, 1-5)
EMO_BAJA = 2                 # hasta aquí es plana: es la que cede su lugar
CAMBIOS_PARTE = 0.25         # como mucho esta parte de los planos cambia por emoción
FASES = ("preparativos", "ceremonia", "sesion", "recepcion", "fiesta")
FASE_MIN_TOMAS = 2           # una fase «existe» en el evento si tiene al menos estas tomas que sirven
FASES_MIN_PLANOS = 8         # en un reel de menos planos no se fuerza cada fase
PESO_CAMARA = {"paneo": 1.0, "siguiendo": 1.0, "caminando": 0.95, "suave": 0.8, "fija": 0.55, "desordenada": 0.4}
PESO_PLANO = {"detalle": -0.15, "gran_general": 0.1}
PESO_EMOCION = 0.12          # por cada punto de emoción sobre (o bajo) 3
CORTE_GANA = 0.3             # lo que tiene que mejorar el reparto (peso x segundos) para correr un corte
CORTE_FRASE = 0.6            # lo que vale que el corte caiga al empezar una frase que no tenía corte
CORTE_TOL = 0.06             # s: un corte «en» un compás
SUBIDA_CERCA_S = 6.0         # la fiesta entra en la subida de la canción si su entrada queda a menos de esto
FRASE_CERCA = 1              # el cambio de momento se corre como mucho estos planos para caer en una frase
TOMA_CORTA_S = 20.0          # lo que la IA dice de la toma ENTERA vale para elegir la frase solo en tomas así de cortas
CLAVES_IA = ((r"\bbes[oa]", "beso"), (r"\banillo", "anillos"), (r"\bvotos\b", "votos"), (r"\bpastel\b", "pastel"),
             (r"\bbrind|\bcopas\b", "brindis"), (r"\bvals\b", "vals"), (r"primer baile", "primer baile"),
             (r"\bbail", "baile"), (r"\babraz", "abrazo"), (r"lagrim|\bllor", "llanto"), (r"\baplau", "aplausos"))


MEJOR_INSTANTE_GANA = 0.04    # (mejora 23) lo que suma al puntaje el tramo que contiene el mejor instante de la IA


def det(it):
    """Lo que la IA grande dijo de la toma (ia['detalle'] al día) o {}."""
    d = ((it or {}).get("ia") or {}).get("detalle")
    return d if isinstance(d, dict) and (d.get("v") or 0) >= DETALLE_V else {}


def emocion(it):
    try:
        return int(det(it).get("emocion") or 0)
    except (TypeError, ValueError):
        return 0


def fase(it):
    f = str(det(it).get("fase") or "").lower()
    return f if f in FASES else ""


def sirve(it):
    d = det(it)
    return bool(d) and not d.get("mala") and d.get("sirve") is not False and d.get("veredicto") != "mala"


def _sin_tildes(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------------------------------------------ la música
def _frases(info):
    """(dónde puede ir un corte, inicios de frase, subida) de la canción de una automática. Con compases parejos, los
    cortes van en compases y hay frases; si no (AUTOMATICO 1 con Boda 14: compases que no cuadran), en los golpes
    fuertes de la canción, sin frases. ([], set(), None) si la canción no trae ritmo."""
    r = (info or {}).get("ritmo") or {}
    try:
        import automaticas
        cs = automaticas._compases_limpios(r.get("compases"))
        n_frase = int(automaticas.FRASE_COMPASES)
        if len(cs) < 2:
            fuertes = [float(x) for x in automaticas.golpes_fuertes(r.get("golpes"), r.get("compases"))]
            sub = r.get("subida")
            sub = min(fuertes, key=lambda x: abs(x - sub)) if sub and fuertes else None
            return fuertes, set(), sub
    except Exception:
        return [], set(), None
    m = sorted(b - a for a, b in zip(cs, cs[1:]))[(len(cs) - 1) // 2]
    ancla, subida = 0, r.get("subida")
    if subida:
        k = min(range(len(cs)), key=lambda i: abs(cs[i] - subida))
        if abs(cs[k] - subida) <= 0.35 * m:
            ancla = k
        else:
            subida = None
    return cs, {round(cs[i], 3) for i in range(len(cs)) if (i - ancla) % n_frase == 0}, (cs[ancla] if subida else None)


def _en(t, puntos, tol=CORTE_TOL):
    return any(abs(t - p) <= tol for p in puntos)


def momentos_a_la_frase(momento_de, huecos, info):
    """El cambio de momento cae al empezar una frase de la canción (corrido como mucho FRASE_CERCA planos) y la FIESTA
    entra en la subida si su entrada queda a menos de SUBIDA_CERCA_S. Cambia momento_de en su sitio; cuántos movió."""
    cs, frases, subida = _frases(info)
    n = min(len(momento_de), len(huecos))
    if not frases or n < 4:
        return 0
    movidos = 0
    for b in range(1, n):
        if momento_de[b] == momento_de[b - 1]:
            continue
        antes, ahora = momento_de[b - 1], momento_de[b]
        t = float(huecos[b]["ini"])
        destino = None
        if subida is not None and ahora == "FIESTA" and abs(t - subida) <= SUBIDA_CERCA_S and not _en(t, [subida]):
            destino = next((j for j in range(1, n) if _en(float(huecos[j]["ini"]), [subida])), None)
        if destino is None and not _en(t, frases):
            cerca = [j for j in range(max(1, b - FRASE_CERCA), min(n - 1, b + FRASE_CERCA) + 1)
                     if j != b and _en(float(huecos[j]["ini"]), frases)]
            destino = min(cerca, key=lambda j: abs(j - b)) if cerca else None
        if destino is None or destino == b:
            continue
        lo, hi = min(b, destino), max(b, destino)
        # entre el cambio viejo y el nuevo no puede haber OTRO cambio de momento, y cada momento conserva un plano
        if any(momento_de[j] != (antes if destino < b else ahora) for j in range(lo, hi)):
            continue
        if destino < b and sum(1 for x in momento_de[:b] if x == antes) - (b - destino) < 1:
            continue
        if destino > b and sum(1 for x in momento_de[b:] if x == ahora) - (destino - b) < 1:
            continue
        for j in range(lo, hi):
            momento_de[j] = ahora if destino < b else antes
        movidos += 1
    return movidos


# ------------------------------------------------------------------------------------------------ la historia
def _hora(ar, it, ini):
    if (it or {}).get("reloj") == "dudoso":
        return None
    return ar._instante(it, ini)


def _vecinas(ar, elegidas, k):
    """(hora del plano fiable de antes, del de después) del plano k; None si no hay."""
    antes = despues = None
    for j in range(k - 1, -1, -1):
        antes = _hora(ar, elegidas[j][0], elegidas[j][1])
        if antes is not None:
            break
    for j in range(k + 1, len(elegidas)):
        despues = _hora(ar, elegidas[j][0], elegidas[j][1])
        if despues is not None:
            break
    return antes, despues


def _mejor_tramo(ar, plan, v, dur, umbral, t0, t1):
    """(puntaje, segundo) del mejor tramo de «dur» de la toma v, dentro de lo que la IA dice que sirve, con los novios /
    la festejada, grabado entre t0 y t1. None si no hay."""
    d = det(v)
    largo = float(v.get("dur") or 0.0)
    a = max(0.3, float(d.get("ini_s") or 0.0))
    # (8-dic noche, ERROR visto al repasar: `fin_s` son los segundos que SOBRAN al final —vision_ia.detalle—, no el
    # segundo donde acaba lo que sirve; se leía al revés y 49 de 177 tomas de la boda del 27-nov —las que la IA manda
    # recortar al final— no daban ningún tramo aquí: nunca entraban como «momento fuerte»)
    b = largo - max(0.3, float(d.get("fin_s") or 0.0))
    # (mejora 23) el mejor instante que señaló la IA grande: a igualdad, el tramo que lo contiene
    try:
        import mejoras
        mejor_s = float(d["mejor_s"]) if d.get("mejor_s") is not None and mejoras.activa(19) else None
    except Exception:
        mejor_s = None
    mejor, x = None, a
    while x + dur <= b + 0.01:
        t = ar._instante(v, x)
        if t is not None and (t0 is None or t >= t0) and (t1 is None or t <= t1):
            f = ar._festejada(v, x, dur)
            if f is None or f >= ar.FESTEJADA_MIN:
                try:
                    sc = plan.puntaje(v, x, dur)
                except Exception:
                    sc = 0.0
                if sc >= umbral and mejor_s is not None and x <= mejor_s <= x + dur:
                    sc += MEJOR_INSTANTE_GANA
                if sc >= umbral and (mejor is None or sc > mejor[0]):
                    mejor = (sc, x)
        x += 0.5
    return mejor


def _candidatas(ar, plan, elegidas, vale):
    usadas = {e[0].get("ruta") for e in elegidas}
    out = [v for v in getattr(plan, "vids", None) or []
           if v.get("ruta") and v.get("ruta") not in usadas and v.get("tipo") not in ("foto", "dron")
           and v.get("reloj") != "dudoso" and sirve(v) and not ar._posado(v) and vale(v)]
    out.sort(key=lambda v: (-emocion(v), -float((v.get("ia") or {}).get("belleza") or 0.0)))
    return out


def momentos_fuertes(plan, elegidas, huecos, umbral=0.5):
    """Las tomas que más emocionan (IA: EMO_ALTA o más) y no entraron toman el lugar del plano más plano (EMO_BAJA o
    menos) de su mismo momento del día, a su hora: entre el plano de antes y el de después. El último plano (el cierre)
    y la intro de fotos no se tocan. Devuelve cuántos cambió."""
    import armar_ref as ar
    n = min(len(elegidas), len(huecos))
    if n < 4 or not hasattr(plan, "puntaje"):
        return 0
    tope = max(1, int(CAMBIOS_PARTE * n))
    cambios = 0
    for v in _candidatas(ar, plan, elegidas, lambda v: emocion(v) >= EMO_ALTA):
        if cambios >= tope:
            break
        m_v = ar._momento_en(v, 0.0)
        mejor = None
        for k in range(n - 1):
            it, ini, dur = elegidas[k]
            if huecos[k].get("foto_intro") or it.get("tipo") in ("foto", "dron") or not det(it) \
                    or emocion(it) > EMO_BAJA or emocion(it) < 1 or ar._momento_en(it, ini) != m_v \
                    or float(v.get("dur") or 0.0) < dur + 0.6:
                continue
            t0, t1 = _vecinas(ar, elegidas, k)
            tr = _mejor_tramo(ar, plan, v, dur, umbral, t0, t1)
            if tr and (mejor is None or (emocion(it), -tr[0]) < (mejor[0], -mejor[1])):
                mejor = (emocion(it), tr[0], k, tr[1])
        if mejor:
            _e, _sc, k, x = mejor
            elegidas[k] = (v, x, elegidas[k][2])
            cambios += 1
    return cambios


def fases_completas(plan, elegidas, huecos, umbral=0.5):
    """Cada fase del día que el evento tiene con tomas que sirven (FASE_MIN_TOMAS) sale al menos una vez: la mejor toma
    de la fase que falta toma el lugar del plano más plano de una fase que sale dos veces o más, a su hora. Devuelve
    las fases que entraron."""
    import armar_ref as ar
    n = min(len(elegidas), len(huecos))
    if n < FASES_MIN_PLANOS or not hasattr(plan, "puntaje"):
        return []
    hay = {}
    for v in getattr(plan, "vids", None) or []:
        if v.get("tipo") not in ("foto", "dron") and sirve(v) and fase(v):
            hay[fase(v)] = hay.get(fase(v), 0) + 1
    entraron = []
    for f in FASES:
        puestas = [fase(e[0]) for e in elegidas[:n]]
        if hay.get(f, 0) < FASE_MIN_TOMAS or f in puestas:
            continue
        for v in _candidatas(ar, plan, elegidas, lambda v, f=f: fase(v) == f):
            mejor = None
            for k in range(n - 1):
                it, ini, dur = elegidas[k]
                fk = fase(it)
                if huecos[k].get("foto_intro") or it.get("tipo") in ("foto", "dron") or not fk \
                        or puestas.count(fk) < 2 or emocion(it) >= EMO_ALTA or float(v.get("dur") or 0.0) < dur + 0.6:
                    continue
                t0, t1 = _vecinas(ar, elegidas, k)
                tr = _mejor_tramo(ar, plan, v, dur, umbral, t0, t1)
                if tr and (mejor is None or (emocion(it), -tr[0]) < (mejor[0], -mejor[1])):
                    mejor = (emocion(it), tr[0], k, tr[1])
            if mejor:
                _e, _sc, k, x = mejor
                elegidas[k] = (v, x, elegidas[k][2])
                entraron.append(f)
                break
    return entraron


# ------------------------------------------------------------------------------------------------ el ritmo
def peso(it):
    """Cuánto tiempo «pide» una toma: la cámara que se mueve y lo que emociona, más; lo quieto y el detalle, menos.
    None si la IA no la vio de principio a fin."""
    d = det(it)
    if not d or (it or {}).get("tipo") in ("foto", "dron"):
        return None
    w = PESO_CAMARA.get(str(d.get("camara") or "").lower(), 0.7) + PESO_PLANO.get(str(d.get("plano") or "").lower(), 0.0)
    e = emocion(it)
    if e:
        w += PESO_EMOCION * (e - 3)
    return w


def _acomodar(plan, it, ini, dur_antes, dur, umbral):
    """El segundo desde el que la toma da «dur» (corrida hacia atrás si hace falta) sin salir de lo que sirve ni perder
    calidad; None si no da."""
    d = det(it)
    largo = float(it.get("dur") or 0.0)
    fin = (largo - max(0.05, float(d.get("fin_s") or 0.0))) if largo else None   # fin_s = lo que sobra al final
    lo = max(0.0, float(d.get("ini_s") or 0.0))
    x = float(ini or 0.0)
    if fin is not None and x + dur > fin:
        x = fin - dur
    if x < lo - 0.01 or x < 0:
        return None
    try:
        antes, ahora = plan.puntaje(it, float(ini or 0.0), dur_antes), plan.puntaje(it, x, dur)
    except Exception:
        return None
    return x if ahora >= max(0.9 * umbral, 0.9 * antes) else None


def cortes_a_la_toma(plan, elegidas, huecos, info, umbral=0.5):
    """El corte entre dos planos seguidos se corre a OTRO compás de la canción (nunca fuera del ritmo, nunca un corte de
    inicio de frase ni el de la subida) para que el plano largo sea el de la toma que lo pide (peso): un paneo o lo que
    emociona necesita tiempo; un detalle quieto se lee en un compás. Cambia huecos y elegidas en su sitio; cuántos
    cortes corrió."""
    cs, frases, subida = _frases(info)
    n = min(len(elegidas), len(huecos))
    if not cs or n < 4 or not hasattr(plan, "puntaje"):
        return 0
    try:
        import automaticas
        minimo = float(automaticas.MIN_PLANO_S)
    except Exception:
        minimo = 1.0
    crudos = sorted(float(x) for x in ((info or {}).get("ritmo") or {}).get("compases") or [])
    pasos = sorted(b - a for a, b in zip(crudos, crudos[1:])) or sorted(b - a for a, b in zip(cs, cs[1:]))
    minimo = max(minimo, 0.9 * pasos[(len(pasos) - 1) // 2])     # ningún plano de menos de un compás
    fijos = set(frases) | ({round(subida, 3)} if subida is not None else set())
    # los largos que ya eligió el plan de la canción mandan: ningún plano más corto ni más largo que los que hay a su
    # lado de la subida (antes, planos más largos; después, más cortos: automaticas.CORTE_VERTICAL)
    rangos = {}
    for j in range(1, n - 1):
        lado = subida is not None and float(huecos[j]["ini"]) >= subida - CORTE_TOL
        lo_r, hi_r = rangos.get(lado, (1e9, 0.0))
        rangos[lado] = (min(lo_r, float(huecos[j]["dur"])), max(hi_r, float(huecos[j]["dur"])))
    corridos, k = 0, 2
    while k < n - 1:                                 # ni el primer corte (la apertura) ni el último (el cierre)
        h1, h2 = huecos[k - 1], huecos[k]
        (i1, x1, d1), (i2, x2, d2) = elegidas[k - 1], elegidas[k]
        c = float(h2["ini"])
        w1, w2 = peso(i1), peso(i2)
        if w1 is None or w2 is None or h1.get("foto_intro") or h2.get("foto_intro") or _en(c, fijos) \
                or not _en(c, cs) or i1.get("ruta") == i2.get("ruta") or abs(float(h1["fin"]) - c) > CORTE_TOL:
            k += 1
            continue
        a0, b1 = float(h1["ini"]), float(h2["fin"])
        vale = w1 * d1 + w2 * d2
        mejor = None
        for x in cs:
            if abs(x - c) <= CORTE_TOL or x - a0 < minimo or b1 - x < minimo:
                continue
            n1, n2 = x - a0, b1 - x
            lo_r, hi_r = rangos.get(subida is not None and a0 >= subida - CORTE_TOL, (minimo, 1e9))
            if min(n1, n2) < lo_r - CORTE_TOL or max(n1, n2) > hi_r + CORTE_TOL:
                continue
            nuevo = w1 * n1 + w2 * n2 + (CORTE_FRASE if _en(x, fijos) else 0.0)
            if nuevo - vale < CORTE_GANA or (mejor is not None and nuevo <= mejor[0]):
                continue
            y1, y2 = _acomodar(plan, i1, x1, d1, n1, umbral), _acomodar(plan, i2, x2, d2, n2, umbral)
            if y1 is None or y2 is None:
                continue
            mejor = (nuevo, x, y1, y2)
        if mejor is None:
            k += 1
            continue
        _v, x, y1, y2 = mejor
        huecos[k - 1] = dict(h1, fin=round(x, 3), dur=round(x - a0, 3))
        huecos[k] = dict(h2, ini=round(x, 3), dur=round(b1 - x, 3))
        elegidas[k - 1] = (i1, y1, round(x - a0, 3))
        elegidas[k] = (i2, y2, round(b1 - x, 3))
        corridos += 1
        k += 2                                       # el plano que acaba de cambiar de largo no vuelve a cambiar
    return corridos


FRASE_ARRIBA_GANA = 1        # (2018) la que remata la frase emociona al menos esto más (IA, 1-5) que la que cerraba


def _mejora_activa(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def frases_terminan_arriba(plan, elegidas, huecos, info, umbral=0.5):
    """(15-dic, mejora 2018: la 626 de las 1000, «cada frase musical termina arriba»; MEDIDO en TRAILER PLANTILLA 4 y 5:
    en 7 de 38 frases de la boda 5-dic y 16 de 38 de la 14-nov el plano que cierra la frase de 4 compases emocionaba un
    punto menos que otro de la MISMA frase y el mismo momento) El último plano de cada frase es el que más emociona de
    esa frase (IA 1-5, al menos FRASE_ARRIBA_GANA más): se cambian de puesto, cada toma con un tramo bueno del largo de
    su hueco nuevo (_acomodar), sin dejar la misma toma seguida. Ni la intro de fotos, ni el primer plano, ni el cierre.
    Cambia elegidas en su sitio; cuántas frases cambió."""
    import armar_ref as ar
    _cs, frases, _sub = _frases(info)
    n = min(len(elegidas), len(huecos))
    if not frases or n < 4 or not hasattr(plan, "puntaje") or not _mejora_activa(2018):
        return 0
    fr = sorted(frases)
    hechos = 0
    for a, b in zip(fr, fr[1:] + [float("inf")]):
        idx = [k for k in range(1, n - 1) if a - CORTE_TOL <= float(huecos[k]["ini"]) < b - CORTE_TOL
               and not huecos[k].get("foto_intro")]
        if len(idx) < 2:
            continue
        u = idx[-1]
        if b != float("inf") and abs(float(huecos[u]["fin"]) - b) > CORTE_TOL:
            continue                                 # el último no llega al final de la frase: no la remata
        iu, xu, du = elegidas[u]
        if (iu or {}).get("tipo") != "video" or not det(iu):
            continue
        m = ar._momento_en(iu, xu)
        mejor = None
        for j in idx[:-1]:
            ij, xj, dj = elegidas[j]
            if (ij or {}).get("tipo") != "video" or not det(ij) or ij.get("ruta") == iu.get("ruta") \
                    or ar._momento_en(ij, xj) != m or emocion(ij) < emocion(iu) + FRASE_ARRIBA_GANA:
                continue
            if mejor is not None and (emocion(ij), j) <= (emocion(mejor[0][0]), mejor[1]):
                continue
            mejor = (elegidas[j], j)
        if mejor is None:
            continue
        (ij, xj, dj), j = mejor
        # ninguna toma seguida de sí misma en sus puestos nuevos
        lado_u = {(elegidas[k][0] or {}).get("ruta") for k in (u - 1, u + 1) if 0 <= k < n and k != j}
        lado_j = {(elegidas[k][0] or {}).get("ruta") for k in (j - 1, j + 1) if 0 <= k < n and k != u}
        if ij.get("ruta") in lado_u or iu.get("ruta") in lado_j:
            continue
        yj, yu = _acomodar(plan, ij, xj, dj, du, umbral), _acomodar(plan, iu, xu, du, dj, umbral)
        if yj is None or yu is None:
            continue
        elegidas[u] = (ij, yj, du)
        elegidas[j] = (iu, yu, dj)
        hechos += 1
    return hechos


# ------------------------------------------------------------------------------------------------ los títulos
def claves_de_la_ia(it):
    """Los momentos que la IA grande nombra en «qué pasa» (beso, anillos, baile, pastel…), solo en tomas cortas (lo que
    dice vale para la toma ENTERA: en una larga, la frase del beso caería sobre los votos)."""
    d = det(it)
    if not d or float((it or {}).get("dur") or 0.0) > TOMA_CORTA_S:
        return set()
    texto = _sin_tildes(d.get("que_pasa") or "")
    return {clave for patron, clave in CLAVES_IA if re.search(patron, texto)}


def donde_la_frase(desvios, centro, piezas, cerca):
    """Los corrimientos donde probar una frase, en el orden de siempre (lo más cerca del centro de su trozo) pero antes
    los que caen sobre un plano que emociona (EMO_ALTA), dentro de su trozo (± cerca cuadros). piezas: (cuadro inicial,
    cuadro final, item, …) de cada plano."""
    def nivel(dv):
        if abs(dv) > cerca:
            return 0
        f = centro + dv
        for p in piezas:
            if p[0] <= f < p[1]:
                e = emocion(p[2])
                return 2 if e >= EMO_ALTA + 1 else (1 if e >= EMO_ALTA else 0)
        return 0
    return sorted(desvios, key=lambda dv: -nivel(dv))


# ------------------------------------------------------------------------------------ la historia, para la página
# (8-dic, la persona: «pulir las animaciones del armado ahora que ya sabes cómo va a ser el armado y el análisis más
# complejo») las PLANTILLAS no tenían «la historia por capítulos» de la página de armado (solo las versiones:
# build_trailers.capitulos_de): ahora cada plantilla manda la suya, con lo que la IA grande vio de cada toma
CAP_FASE = {"sesion": "La sesión", "recepcion": "La recepción"}       # lo que solo sabe la IA (el reloj no lo separa)
CAP_MOMENTO = {"MAQUILLAJE": "Los preparativos", "IGLESIA": "La ceremonia", "FIESTA": "La celebración"}
CAP_Z = {"sesion": "IGLESIA", "recepcion": "FIESTA"}
CAP_MAX = 6                  # capítulos en la página (caben 4 a la vez; los demás se corren solos)
CAP_TOMAS = 9                # tomas por fila
CAP_TEXTO = 96               # letras de «qué pasa» que viajan por toma


def capitulos(elegidas, huecos, info=None, perfil=None, fotos=None):
    """La historia de una plantilla para la página de armado: ([{t, a, b, n, seg, h, z, tomas, ts, portada, ia, em}],
    [capítulo de cada plano]). Los capítulos son los momentos del día en el orden en que salen (preparativos,
    ceremonia, celebración: armar_ref._momento_en) y, donde la IA grande lo vio, la sesión y la recepción; un momento
    de un solo plano se une al de al lado. «ia» = lo que la IA vio en cada toma («qué pasa»), «em» = su emoción 1-5
    (la página lo dice cuando la toma cae en su sitio); la portada, la toma que más emociona."""
    import os
    import armar_ref as ar
    caps_p = (perfil or {}).get("capitulos") or {}
    fotos = fotos or {}
    n = min(len(elegidas), len(huecos))

    def titulo(z):
        x = caps_p.get(z)
        return (x[0] if isinstance(x, (list, tuple)) and x else x if isinstance(x, str) else "") \
            or CAP_MOMENTO.get(z) or "El día"

    grupos = []
    for k in range(n):
        it = fotos.get(k) or elegidas[k][0] or {}
        if k in fotos or it.get("tipo") == "foto":
            if grupos and grupos[-1]["c"] != "intro":            # una foto suelta entre tomas: con su vecina
                grupos[-1]["ks"].append(k)
                continue
            c, t, z = "intro", "La intro", "INTRO"
        else:
            z = ar._momento_en(it, elegidas[k][1]) or ""
            f = fase(it)
            c, t = (f, CAP_FASE[f]) if f in CAP_FASE else (z or "dia", titulo(z))
            z = CAP_Z.get(f, z) if f in CAP_FASE else z
        if grupos and grupos[-1]["c"] == c:
            grupos[-1]["ks"].append(k)
        else:
            grupos.append({"c": c, "t": t, "z": z, "ks": [k]})

    def unir(i):                                                 # el grupo i, al de antes (o al de después)
        j = i - 1 if i > 0 else i + 1
        grupos[j]["ks"] = sorted(grupos[j]["ks"] + grupos[i]["ks"])
        del grupos[i]
        i = 1
        while i < len(grupos):                                   # y los iguales que quedan juntos, en uno
            if grupos[i]["c"] == grupos[i - 1]["c"]:
                grupos[i - 1]["ks"] += grupos[i]["ks"]
                del grupos[i]
            else:
                i += 1

    while len(grupos) > 1:
        cuenta = {}
        for g in grupos:
            cuenta[g["c"]] = cuenta.get(g["c"], 0) + 1
        sueltos = [i for i, g in enumerate(grupos) if len(g["ks"]) < 2 and g["c"] != "intro"
                   and (cuenta[g["c"]] > 1 or len(grupos) > 3)]
        if not sueltos and len(grupos) > CAP_MAX:
            sueltos = [min((i for i, g in enumerate(grupos) if g["c"] != "intro"),
                           key=lambda i: len(grupos[i]["ks"]))]
        if not sueltos:
            break
        unir(sueltos[0])

    subida = ((info or {}).get("ritmo") or {}).get("subida")
    out, cap_de, vistos = [], [0] * n, set()
    for i, g in enumerate(grupos):
        t = g["t"]
        if g["c"] in vistos and g["c"] != "intro":
            t = "Sigue " + t[:1].lower() + t[1:]
        vistos.add(g["c"])
        tomas, ts, ia, em, horas, vids, fts = [], {}, {}, {}, [], set(), set()
        mejor, seg = (None, -1.0, -1.0), 0.0
        for k in g["ks"]:
            cap_de[k] = i
            it = fotos.get(k) or elegidas[k][0] or {}
            largo = max(0.0, float(huecos[k]["fin"]) - float(huecos[k]["ini"]))
            seg += largo
            nombre = os.path.basename(str(it.get("ruta") or ""))
            if not nombre:
                continue
            es_foto = k in fotos or it.get("tipo") == "foto"
            (fts if es_foto else vids).add(nombre)
            e = 0 if es_foto else emocion(it)
            if (e, largo) > mejor[1:]:
                mejor = (nombre, e, largo)
            if nombre not in tomas:
                tomas.append(nombre)
                if not es_foto:
                    ts[nombre] = round(float(elegidas[k][1] or 0.0) + 0.25 * largo, 2)
                    d = det(it)
                    que = " ".join(str(d.get("que_pasa") or "").split())
                    if que:
                        ia[nombre] = que if len(que) <= CAP_TEXTO else que[:CAP_TEXTO - 1].rstrip() + "…"
                    if e:
                        em[nombre] = e
            if not es_foto and it.get("hora") and it.get("reloj") != "dudoso":
                horas.append(str(it["hora"])[11:16])
        if vids:
            a = "%d toma%s" % (len(vids), "" if len(vids) == 1 else "s")
        else:
            a = "%d foto%s" % (len(fts), "" if len(fts) == 1 else "s")
        dentro = subida is not None and g["ks"] and \
            float(huecos[g["ks"][0]]["ini"]) <= float(subida) < float(huecos[g["ks"][-1]]["fin"])
        fuertes = sum(1 for x in em.values() if x >= EMO_ALTA)
        b = "aquí sube la canción" if dentro else (
            "%d que emociona%s" % (fuertes, "" if fuertes == 1 else "n") if fuertes else "")
        tomas = tomas[:CAP_TOMAS]
        if mejor[0] and mejor[0] not in tomas:
            tomas[-1:] = [mejor[0]]
        out.append({"t": t, "a": a, "b": b, "vivo": False, "n": len(g["ks"]), "seg": round(seg, 1), "fotos": [],
                    "tomas": tomas, "ts": {x: ts[x] for x in tomas if x in ts}, "portada": mejor[0] or "",
                    "z": g["z"], "h": min(h for h in horas if len(h) == 5) if any(len(h) == 5 for h in horas) else "",
                    "ia": {x: ia[x] for x in tomas if x in ia}, "em": {x: em[x] for x in tomas if x in em}})
    return out, cap_de

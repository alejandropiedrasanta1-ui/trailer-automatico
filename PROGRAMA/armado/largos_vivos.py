# -*- coding: utf-8 -*-
"""
largos_vivos.py - (27-dic; la persona: «Falta el 15 y 30 y 45 minutos que tenga todo esto verdad») Las mejoras 3103 a 3105 de las plantillas cortas, en
los videos LARGOS del programa, que los arma build_trailers. VISTO en los planes de 15, 30 y 45 min de la boda 62 (hojas de cuadros, plano por plano):

  EL PRINCIPIO (3105)   el resumen de minuto y medio enseñaba la bendición en la casa en 11 o 12 planos seguidos (20-24 s del mismo cuarto, varios con una
                        espalda tapando) y abría con tres planos de solo cosas (los zapatos, el ramo, los accesorios).
  LOS PREPARATIVOS (3105)  de tres a cuatro planos de solo cosas en fila: 13 a 18 s sin ver a nadie.
  LA FIESTA (3103, 3104)   dos rezos de 30 s encima de la canción de fiesta o del final, y con ellos el video VOLVÍA a la casa: los últimos 35 s del de 30
                        min eran otra vez la bendición. Además, algún plano movido o flojo, y fotos de gente bebiendo de la botella.

Solo cambia planos sueltos que van con música. Lo que va en vivo, los bloques de fotos de un momento, el cierre y los cortes a los golpes no se tocan.
"""
import re

import rutas

RES_ESCENA, RES_BAILE = 3, 5          # del resumen, como mucho estos planos de una escena de un solo sitio, y estos del baile (el resto, de lo que no salía)…
RES_COSAS, RES_COSAS_LEJOS = 2, 4     # …y estos de solo cosas, a esto uno de otro
RES_FOTOS = 0.25                      # fotos en el resumen, hasta esta parte (la regla de los largos)
VARIOS_SITIOS = ("preparativos", "ceremonia", "entrada a la iglesia", "salida de la iglesia")      # estas no se cuentan: pasan en varios sitios
NOTA = 7.0                            # la nota que la IA le puso al instante que entra, como poco (reparto.DICHO_VALE)
FLOJO = 5.5                           # en lo montado al ritmo, un plano cuya mejor nota no llega a esto se cambia, si hay uno de NOTA…
VUELVE_TRAS = 4                       # …de una toma que no salga a estos planos (build_trailers.FIESTA_VUELVE_TRAS)
USOS = 3                              # ni más de estas veces en los capítulos (pocas_veces.TOPE)
BORROSO, BORROSO_PARTE = 13.0, 0.25   # …o el que está borroso (vista.nit: una toma buena de noche, 30) en esta parte de lo que se ve
MISMA_ESCENA = (1.6, 0.8)             # lo que resta entrar al lado de un plano de su misma escena, y a dos o tres (VISTO: tres brindis seguidos)
YA_ESCENA = 0.5                       # …y por cada plano de su escena que ya lleve esa parte (VISTO: cinco del ramo en el último minuto)
IGUALES_S, IGUALES_BITS = 40.0, 14    # dos fotos de la misma ráfaga (menos de esto entre ellas, la misma gente) o casi iguales (dHash) son la misma
PARECIDAS = (21, 10, 60.0)            # dos fotos seguidas casi iguales: dHash, si es la misma gente en menos de estos segundos; o este otro, sea cual sea
OTRA_FOTO_S = 900.0                   # la que entra por la repetida: de su escena y a menos de esto
VIVO_BASTA_S = 45.0                   # de una escena que ya se oye en vivo esto, no hace falta otra voz sobre la música
DICHO_S = 1.4                         # lo que la IA dijo de un instante vale a esto de él (miró uno cada 3 s)
SEPARA_S = 0.4                        # de lo que ya sale de esa toma
FOTO_CERCA_S = 2400.0                 # la foto que entra por otra, de menos de esto en el día
_COSA_EN = re.compile(r"\b(shoes?|sandals?|heels|bouquets?|flowers?|dress|rings?|jewel\w*|necklace|perfume|cakes?|bed|table|crown|tiara|veil|tray|pillows?|box(?:es)?)\b", re.I)
_GENTE_EN = re.compile(r"\b(wom[ae]n|m[ae]n|people|persons?|bride|groom|girls?|boys?|child(?:ren)?|kids?|couples?|group|crowd|family|lad(?:y|ies)|guys?|guests?|dancers?)\b", re.I)
_BEBE_EN = re.compile(r"\bdrink|\bbottles?\b|\bbeers?\b|\bliquor|\balcohol", re.I)


def _mejora(n):
    return rutas.mejora(n)


def escena(it):
    return (((it or {}).get("der") or {}).get("escena") or {}).get("nombre") or ""


def de_antes(it):
    """¿Esa toma o foto es de antes de la fiesta DE VERDAD (de la entrada al salón en adelante)? La bendición en la casa lo es, aunque el análisis la ponga
    en FIESTA (reparto.ANTES)."""
    import reparto
    return (it or {}).get("momento") in ("MAQUILLAJE", "IGLESIA") or escena(it) in reparto.ANTES


def _despues(it, entrada):
    """¿Pasó cuando ya habían entrado al salón? Una boda civil en el salón tiene sus votos en plena fiesta: eso no es «de antes»."""
    a, b = _hora({"item": it}), _hora({"item": entrada})
    return a is not None and b is not None and (it or {}).get("reloj") != "dudoso" and a > b


def tope_del_resumen(e):
    return RES_BAILE if e in ("baile", "fiesta", "hora loca") else RES_ESCENA


def _dice(it):
    return str(((it or {}).get("florence") or {}).get("en") or "")


def solo_cosas(it):
    """¿Solo se ven cosas (zapatos, ramo, vestido), sin nadie? De una toma, lo que escribió la IA; de una foto, lo que dice Florence."""
    import reparto
    if (it or {}).get("tipo") != "foto":
        return reparto.solo_cosas(it or {})
    t = _dice(it)
    return bool(_COSA_EN.search(t)) and not _GENTE_EN.search(t) and not it.get("caras")


def bebe(it, a=0.0, b=0.0):
    """¿Alguien bebiendo de la botella en esa foto, o en ese trozo de la toma? El brindis, no: es un recuerdo."""
    import reparto
    if escena(it) in ("brindis", "pastel"):
        return False
    if (it or {}).get("tipo") == "foto":
        return bool(_BEBE_EN.search(_dice(it)))
    return any(reparto._BEBEN.search(d) for t, _n, d in _dichos(it) if a - DICHO_S <= t <= b + DICHO_S)


def sin_nadie(f):
    """¿Una foto de la fiesta donde no se ve una sola cara, ni es la del pastel? VISTO: la nuca de una niña junto a los parlantes, seis segundos."""
    return f.get("tipo") == "foto" and not f.get("caras") and not (f.get("mirada") or {}).get("caras") and bool(f.get("mirada")) and \
        escena(f) not in ("pastel", "comida") and not solo_cosas(f)


def _dichos(it):
    """[(segundo, nota, qué)] lo que la IA grande dijo de cada instante de la toma."""
    out = []
    for q, x in ((it.get("ia") or {}).get("instantes_dicho") or {}).items():
        try:
            out.append((float(q), float(x[0]), str(x[1] if len(x) > 1 else "")))
        except (TypeError, ValueError, IndexError):
            pass
    return sorted(out)


def _fijo(p):
    """Lo que no se cambia: va en vivo, es de un bloque de fotos de un momento, el cierre, o alguien lo está diciendo."""
    return bool(p.get("en_vivo") or p.get("cortes_vivo") or p.get("bloque_clave") or p.get("heroe") or p.get("final") or p.get("sincro") or p.get("habla")
                or p.get("dron_clave") or p.get("intro") or not p.get("item"))


# ------------------------------------------------------------------------------------------------- con qué
class _Mesa(object):
    """Lo que hay para cambiar un plano: los instantes de NOTA o más de cada toma, nítidos, que no salen en otra parte ni van enteros en vivo."""

    def __init__(self, zonas, plan, fps, g):
        import revisar_plan
        self.zonas, self.plan, self.fps = zonas, plan, float(fps)
        self.rev = revisar_plan.Revision(plan, "largo", False, getattr(plan, "items", None) or list(plan.vids), g.get("TIPO_EVENTO") or "xv")

    def puestos(self, menos=None):
        out = {}
        for _n, _a, _b, ps in self.zonas:
            for p in ps:
                for q in [p] + [c for _o, c in p.get("cortes_vivo") or []]:
                    if q is not menos and q.get("tipo") != "foto" and q.get("item"):
                        a = float(q.get("ini") or 0.0)
                        out.setdefault(q["item"].get("ruta"), []).append((a, a + q["dur_f"] / self.fps))
        return out

    def ventana(self, v, x, dur_f):
        """(inicio, segundos) de la toma que se verían (lo de 30 c/s en la línea de 24 enseña el 80 %)."""
        import nota_plan
        return nota_plan.ventana({"item": v, "ini": x, "dur_f": dur_f}, self.fps)

    def nota(self, p):
        """La mejor nota de lo que enseña ese plano; None si nadie lo miró."""
        a, l = self.ventana(p["item"], float(p.get("ini") or 0.0), p["dur_f"])
        ns = [n for t, n, _d in _dichos(p["item"]) if a - 0.4 <= t <= a + l + 0.4]
        return max(ns) if ns else None

    def flojo(self, p):
        """¿Un plano de lo montado al ritmo que se ve flojo? Lo dice la nota de la IA, o está movido o borroso."""
        n = self.nota(p)
        a, l = self.ventana(p["item"], float(p.get("ini") or 0.0), p["dur_f"])
        nit = ((p["item"].get("vista") or {}).get("nit") or [])[int(a / 0.5):int((a + l) / 0.5) + 1]
        return (n is not None and n < FLOJO) or bool(nit) and sum(1 for x in nit if x < BORROSO) >= BORROSO_PARTE * len(nit)

    def nitido(self, v, a, l):
        import reparto
        r = reparto._nitidos(v, [(a, a + l)])
        return bool(r) and sum(y - x for x, y in r) >= 0.8 * l

    def buenos(self, v, dur_f, puestos):
        """[(nota, segundo)] dónde puede empezar un plano de esos cuadros con uno de sus mejores instantes en medio."""
        l, dura, out = dur_f / self.fps, float(v.get("dur") or 0.0), []
        ocupa = list(puestos.get(v.get("ruta")) or ())
        try:
            ocupa += [(a, b) for a, b in self.plan.reservado(v)]          # un baile o unas palabras van enteros, nunca un trozo suelto
        except Exception:
            pass
        dichos = _dichos(v)
        for t, nota, _d in dichos:
            x = min(max(0.3, t - l / 2.0), dura - l - 0.3)
            if nota < NOTA or x < 0.25 or not x <= t <= x + l or any(x < b + SEPARA_S and x + l > a - SEPARA_S for a, b in ocupa):
                continue
            a, s = self.ventana(v, x, dur_f)
            if bebe(v, a, a + s) or any(n <= 4 for q, n, _e in dichos if a <= q <= a + s) or not self.nitido(v, a, s) or self.rev.datos(v, a, s)["malo"]:
                continue
            out.append((nota, round(x, 2)))
        return out

    def video(self, dur_f, vale, gusta=None, menos=None):
        """(toma, segundo) el mejor instante libre de las tomas que valen; gusta(v): lo que suma o resta cada una."""
        puestos, mejor = self.puestos(menos), None
        for v in self.plan.vids:
            if v.get("tipo") != "video" or v.get("descartar") or not vale(v):
                continue
            for nota, x in self.buenos(v, dur_f, puestos):
                q = nota + (gusta(v) if gusta else 0.0) + 0.4 * bool(v.get("prota")) - 1.2 * (v.get("horizontal") is False)
                if mejor is None or q > mejor[0]:
                    mejor = (q, v, x)
        return mejor and mejor[1:]

    def foto(self, vale, gusta=None):
        """La mejor foto que no sale en el video. En la película, ninguna: va sin fotos."""
        if self.plan.sin_fotos():
            return None
        ya = [q["item"] for _n, _a, _b, ps in self.zonas for p in ps for q in [p] + [c for _o, c in p.get("cortes_vivo") or []] if q.get("tipo") == "foto" and q.get("item")]
        salen, mejor = {f.get("ruta") for f in ya}, None
        for f in self.plan.fotos_evento:
            if f.get("ruta") in salen or f.get("descartar") or bebe(f) or solo_cosas(f) or not f.get("caras") or not vale(f) or any(_la_misma(f, x) for x in ya):
                continue
            m = f.get("mirada") or {}
            q = float(((f.get("ia_tomas") or {}).get("nota") or [4.5])[0]) + 0.5 * bool(m.get("sonrie")) + 0.3 * bool(m.get("mira")) + 0.3 * bool(f.get("prota")) + \
                (gusta(f) if gusta else 0.0)
            if mejor is None or q > mejor[0]:
                mejor = (q, f)
        return mejor and mejor[1]

    def cambia(self, ps, k, v, x=0.0):
        """El plano k pasa a ser ese, con su mismo largo: el corte sigue en su golpe."""
        p = ps[k]
        if v.get("tipo") == "foto":
            q = {"tipo": "foto", "item": v, "dur_f": p["dur_f"], "orden": p.get("orden"), "momento": v.get("momento"), "hash": None}
            try:
                q["hash"] = int(str(v.get("dhash")), 16) if v.get("dhash") else None
            except ValueError:
                pass
        else:
            q = self.plan._pieza(v, x, p["dur_f"], False)
        q.update({c: p[c] for c in ("fiesta_ritmo", "relleno") if p.get(c)}, repasado=True)
        ps[k] = q


def _la_misma(f, x):
    """¿Dos fotos que son la misma? De la misma ráfaga y con la misma gente, o casi iguales. VISTO: la misma pareja, dos veces en medio minuto."""
    a, b = _hora({"item": f}), _hora({"item": x})
    if a is not None and b is not None and abs(a - b) <= IGUALES_S and set(f.get("caras") or ()) & set(x.get("caras") or ()):
        return True
    try:
        return (int(str(f["dhash"]), 16) ^ int(str(x["dhash"]), 16)).bit_count() <= IGUALES_BITS
    except (KeyError, TypeError, ValueError):
        return False


# ------------------------------------------------------------------------------------------------- el resumen del principio
def sobran_del_resumen(ps):
    """[(k, por qué)] de los planos del resumen: los de solo cosas que van pegados o pasan de RES_COSAS, y los de una escena de un solo sitio que pasan de
    RES_ESCENA (se quedan los de video y los que mejor se ven, repartidos)."""
    out, cosas = [], []
    for k, p in enumerate(ps):
        if solo_cosas(p.get("item")):
            if len(cosas) >= RES_COSAS or (cosas and k - cosas[-1] < RES_COSAS_LEJOS):
                out.append((k, "cosas"))
            else:
                cosas.append(k)
    por = {}
    for k, p in enumerate(ps):
        e = escena(p.get("item"))
        if e and e not in VARIOS_SITIOS:
            por.setdefault(e, []).append(k)
    for e, ks in por.items():
        if len(ks) > tope_del_resumen(e):
            def vale(k):
                it = ps[k]["item"]
                ns = [n for _t, n, _d in _dichos(it)]
                return (ps[k].get("tipo") != "foto", max(ns) if ns else float(((it.get("ia_tomas") or {}).get("nota") or [0.0])[0]))
            quedan = sorted(ks, key=vale, reverse=True)[:tope_del_resumen(e)]
            out += [(k, "escena") for k in ks if k not in quedan]
    return sorted(out)


def _resumen(mesa, log):
    """Cambia lo que sobra del resumen por lo mejor que no enseñaba. {por qué: cuántos}."""
    ps = next((z[3] for z in mesa.zonas if z[0] == "APERTURA"), None)
    hechos = {}
    if not ps or len(ps) < 12:
        return hechos
    for k, por in sobran_del_resumen(ps):
        p = ps[k]
        if _fijo(p):
            continue
        fiesta = por == "escena" and p.get("momento") == "FIESTA"
        van = {(q.get("item") or {}).get("ruta") for q in ps}
        cuenta = {}
        for j, q in enumerate(ps):
            if j != k:
                cuenta[escena(q.get("item"))] = cuenta.get(escena(q.get("item")), 0) + 1

        def vale(v):
            e = escena(v)
            return v.get("ruta") not in van and v.get("momento") == p.get("momento") and (e in VARIOS_SITIOS or cuenta.get(e, 0) < tope_del_resumen(e)) and not solo_cosas(v) and \
                not (fiesta and de_antes(v))

        def gusta(v):
            return -(0.0 if escena(v) in VARIOS_SITIOS else 0.8) * cuenta.get(escena(v), 0)
        # antes una toma acostada; si no hay, una foto; y una de pie, que aquí se ve cortada, lo último
        r = mesa.video(p["dur_f"], lambda v: vale(v) and v.get("horizontal") is not False, gusta, p)
        pocas = sum(1 for q in ps if q.get("tipo") == "foto") < RES_FOTOS * len(ps) or p.get("tipo") == "foto"
        f = mesa.foto(vale, gusta) if r is None and pocas else None
        r = r or (mesa.video(p["dur_f"], vale, gusta, p) if f is None else None)
        if r or f is not None:
            mesa.cambia(ps, k, *(r or (f,)))
            hechos[por] = hechos.get(por, 0) + 1
    return hechos


def abre_con_gente(ps):
    """El resumen no abre con la mesa de los zapatos: si su primer plano es de solo cosas, primero va el siguiente en el que sale alguien. Si cambió."""
    if len(ps) < 6 or not solo_cosas(ps[0].get("item")) or _fijo(ps[0]):
        return False
    con = [k for k in range(1, 6) if not solo_cosas(ps[k].get("item")) and not _fijo(ps[k]) and ps[k].get("momento") == ps[0].get("momento")]
    if not con:
        return False
    k = next((k for k in con if ps[k].get("tipo") != "foto" and ps[k]["item"].get("prota")), con[0])
    ps.insert(0, ps.pop(k))
    return True


# ------------------------------------------------------------------------------------------------- los preparativos
def cosas_repartidas(cosas):
    """El orden nuevo de los planos de un capítulo (sus lugares de ahora) para que nunca vayan dos seguidos de solo cosas. cosas: [bool] por plano. Los de gente
    se quedan en su orden: ella va de la bata al vestido."""
    gente, obj = [k for k, c in enumerate(cosas) if not c], [k for k, c in enumerate(cosas) if c]
    if not any(a and b for a, b in zip(cosas, cosas[1:])) or len(obj) > len(gente):
        return list(range(len(cosas)))
    antes = [sum(1 for g in gente if g < o) for o in obj]          # tras cuántos de gente va cada uno
    sitio = []
    for a in antes:                                                # hacia delante, uno por hueco
        sitio.append(max(a, sitio[-1] + 1 if sitio else 1))
    tope = len(gente)
    for i in range(len(sitio) - 1, -1, -1):                        # y si se acabó el capítulo, hacia atrás
        sitio[i] = min(sitio[i], tope)
        tope = sitio[i] - 1
    out = []
    for n in range(len(gente) + 1):
        out += [o for o, s in zip(obj, sitio) if s == n]
        if n < len(gente):
            out.append(gente[n])
    return out


def _preparativos(mesa):
    """Los planos de solo cosas, repartidos entre los de gente. Cuántos cambiaron de sitio."""
    n = 0
    for nombre, _a, _b, ps in mesa.zonas:
        if nombre != "MAQUILLAJE" or any(p.get("en_vivo") for p in ps):
            continue
        orden = cosas_repartidas([solo_cosas(p.get("item")) and not _fijo(p) for p in ps])
        n += sum(1 for i, k in enumerate(orden) if i != k)
        ps[:] = [ps[k] for k in orden]
    return n


# ------------------------------------------------------------------------------------------------- las fotos
def casi_iguales(f, x):
    """¿Se ven como la misma foto? VISTO en el de 45: ella con la cola del vestido, dos veces seguidas; el sacerdote con el micrófono, igual."""
    try:
        bits = (int(str(f["dhash"]), 16) ^ int(str(x["dhash"]), 16)).bit_count()
    except (KeyError, TypeError, ValueError):
        return False
    a, b = _hora({"item": f}), _hora({"item": x})
    return bits <= PARECIDAS[1] or (bits <= PARECIDAS[0] and a is not None and b is not None and abs(a - b) <= PARECIDAS[2] and bool(set(f.get("caras") or ()) & set(x.get("caras") or ())))


def _fotos(mesa):
    """La foto que se ve igual a una de los dos planos de antes, por otra de su escena y de su rato. Cuántas."""
    n = 0
    for _nombre, _a, _b, ps in mesa.zonas:
        for k in range(1, len(ps)):
            p, h = ps[k], _hora(ps[k])
            if p.get("tipo") != "foto" or _fijo(p) or h is None or not any(q.get("tipo") == "foto" and q.get("item") and casi_iguales(p["item"], q["item"]) for q in ps[max(0, k - 2):k]):
                continue
            lejos = lambda x: abs((_hora({"item": x}) or 0.0) - h)      # noqa: E731
            f = mesa.foto(lambda x: x.get("momento") == p.get("momento") and escena(x) == escena(p["item"]) and lejos(x) <= OTRA_FOTO_S, lambda x: -lejos(x) / 300.0)
            if f is not None:
                mesa.cambia(ps, k, f)
                n += 1
    return n


# ------------------------------------------------------------------------------------------------- la fiesta
def entra(piezas):
    """El plano de la zona FIESTA donde empieza la fiesta de verdad (la entrada al salón); None si no se sabe."""
    return next((k for k, p in enumerate(piezas) if escena(p.get("item")) and not de_antes(p.get("item"))), None)


def sitios_de_la_voz(v, piezas, ini, largo, sitios, fps=24):
    """(3103) De los planos donde esa voz puede empezar, los que valen: lo que se dijo antes de la fiesta (la bendición, el sacerdote) nunca suena sobre la
    fiesta, y nada suena sobre lo que va montado al ritmo. VISTO en los de 15 y 30 min de la boda 62: el rezo de la casa sobre el pachangón y en el cierre,
    y con él el video volvía a la casa (una voz se viste con su momento). Y si de esa misma escena ya se oye en vivo VIVO_BASTA_S o más, tampoco antes: en el
    de 30, un séptimo rezo sobre la imagen que se acababa de ver. Mejor sin voz: esas palabras ya van enteras en su sitio."""
    k0 = entra(piezas)
    if k0 is None:
        return list(sitios)
    ritmo = [(ini[k], ini[k] + p["dur_f"]) for k, p in enumerate(piezas) if p.get("fiesta_ritmo")]
    if (de_antes(v.get("item")) or v.get("tipo") == "PASTOR") and not _despues(v.get("item"), piezas[k0].get("item")):
        en_vivo = sum(p["dur_f"] for p in piezas if p.get("en_vivo") and not p.get("show") and escena(p.get("item")) == escena(v.get("item")))
        return [j for j in sitios if ini[j] + largo <= ini[k0]] if en_vivo < VIVO_BASTA_S * fps else []
    return [j for j in sitios if not any(ini[j] < b and ini[j] + largo > a for a, b in ritmo)]


def _fiesta(mesa, log):
    """De la entrada al salón en adelante, en lo que va con música: nada de antes, nada flojo en lo montado al ritmo y nadie bebiendo de la botella."""
    hechos = {}
    for nombre, _z0, _z1, ps in mesa.zonas:
        k0 = entra(ps) if nombre == "FIESTA" else None
        if k0 is None:
            continue
        usos = {}
        for zona, _a, _b, qs in mesa.zonas:
            for q in qs if zona != "APERTURA" else ():
                if q.get("tipo") != "foto":
                    usos[(q.get("item") or {}).get("ruta")] = usos.get((q.get("item") or {}).get("ruta"), 0) + 1
        k_r = next((k for k, p in enumerate(ps) if p.get("fiesta_ritmo")), len(ps))
        cierra = {(p.get("item") or {}).get("ruta") for p in ps if p.get("heroe") or p.get("final")}
        for k in range(k0, len(ps)):
            p = ps[k]
            if _fijo(p):
                continue
            it, foto = p["item"], p.get("tipo") == "foto"
            a, l = (0.0, 0.0) if foto else mesa.ventana(it, float(p.get("ini") or 0.0), p["dur_f"])
            por = "de antes" if de_antes(it) and not _despues(it, ps[k0]["item"]) else "bebiendo" if bebe(it, a, a + l) else "flojo" if (p.get("fiesta_ritmo") and mesa.flojo(p) if not foto else sin_nadie(it)) else None
            if por is None:
                continue
            cerca = {(ps[j].get("item") or {}).get("ruta") for j in range(max(0, k - VUELVE_TRAS), min(len(ps), k + VUELVE_TRAS + 1)) if j != k}
            lados = {j - k: escena(ps[j].get("item")) for j in range(max(0, k - 3), min(len(ps), k + 4)) if j != k}
            lleva = [escena(q.get("item")) for j, q in enumerate(ps[k_r:], k_r) if j != k]
            r = f = None
            if not foto or por == "de antes":
                r = mesa.video(p["dur_f"], lambda v: v.get("momento") == "FIESTA" and not de_antes(v) and v["ruta"] not in cerca | cierra and usos.get(v["ruta"], 0) < USOS,
                               lambda v: -sum(MISMA_ESCENA[abs(j) > 1] for j, e in lados.items() if e == escena(v)) - 0.5 * usos.get(v["ruta"], 0) -
                               YA_ESCENA * lleva.count(escena(v)), p)
            if r is None and (foto or por == "de antes"):    # una foto, por otra de su rato (el día va en orden)
                h, e = _hora(p), escena(it)
                lejos = lambda x: 0.0 if por == "de antes" or h is None or _hora({"item": x}) is None else abs(_hora({"item": x}) - h)      # noqa: E731
                f = mesa.foto(lambda x: x.get("momento") == "FIESTA" and not de_antes(x) and lejos(x) <= FOTO_CERCA_S, lambda x: 1.0 * (escena(x) == e) - lejos(x) / 1200.0)
            if r is None and f is None:
                continue
            if r is not None:
                usos[it.get("ruta")] = usos.get(it.get("ruta"), 1) - 1
                usos[r[0]["ruta"]] = usos.get(r[0]["ruta"], 0) + 1
            mesa.cambia(ps, k, *(r or (f,)))
            hechos[por] = hechos.get(por, 0) + 1
    return hechos


def _hora(p):
    import datetime
    try:
        return datetime.datetime.fromisoformat((p.get("item") or {})["hora"]).timestamp()
    except Exception:
        return None


# ------------------------------------------------------------------------------------------------- todo
def repasar(ver, zonas, plan, fps, g, golpes=None, compases=(), log=print):
    """Lo que las plantillas cortas ya corrigen (3103 a 3105), en un largo: tras la última mirada al plan y antes de que el juez vea lo nuevo. Cada plano que
    cambia dura lo mismo; los que cambian de sitio vuelven a los golpes de la canción. Devuelve cuántos planos tocó."""
    import pocas_veces
    largos, tocados = lambda: [(id(p), p["dur_f"]) for p in ps_], 0
    mesa = _Mesa(zonas, plan, fps, g)
    if _mejora(3105):
        h = _resumen(mesa, log)
        if h:
            tocados += sum(h.values())
            g["_usos_al_dia"](zonas, plan, fps)
            log("%s: el resumen del principio, más variado: %s." % (ver["sufijo"], ", ".join(filter(None, (
                "%d de una escena que se repetía" % h["escena"] if h.get("escena") else "", "%d de solo cosas" % h["cosas"] if h.get("cosas") else "")))))
            try:                                         # lo nuevo, a su hora (como todo el resumen)
                import orden_escenas
                orden_escenas.adelanto(zonas, plan, fps, g, golpes, compases)
            except Exception as ex:
                log("%s: el resumen cambiado, sin volver a ordenar (%s)" % (ver["sufijo"], ex))
        for nombre, z0, _z1, ps_ in zonas:
            if nombre == "APERTURA":
                antes = largos()
                if abre_con_gente(ps_):
                    pocas_veces._al_golpe(ps_, antes, z0, g, golpes, fps, 1.0, compases)
                    tocados += 1
                    log("%s: el resumen abre con ella y no con cosas sobre una mesa." % ver["sufijo"])
            elif nombre == "MAQUILLAJE":
                antes = largos()
                n = _preparativos(mesa)
                if n:
                    pocas_veces._al_golpe(ps_, antes, z0, g, golpes, fps, 1.0, compases)
                    tocados += n
                    log("%s: los detalles de los preparativos, repartidos entre los planos de gente (iban en fila)." % ver["sufijo"])
        n = _fotos(mesa)
        if n:
            tocados += n
            log("%s: %d foto%s casi igual%s a la de al lado, por otra de su rato." % (ver["sufijo"], n, "" if n == 1 else "s", "" if n == 1 else "es"))
    if _mejora(3103) or _mejora(3104):
        h = _fiesta(mesa, log)
        if h:
            tocados += sum(h.values())
            log("%s: en la fiesta, %s: por instantes mejores de esa noche." % (ver["sufijo"], ", ".join("%d %s" % (n, q) for q, n in sorted(h.items()))))
    if tocados:
        g["_usos_al_dia"](zonas, plan, fps)
        try:                                             # y ninguna toma queda pegada a sí misma
            pocas_veces.sin_pares(zonas, plan, fps, g, g["_pasa_el_juez"](plan), golpes, compases, lambda nom: g["pelicula_corte"](ver, nom)[0])
        except Exception as ex:
            log("%s: los saltos a la misma toma, sin mirar (%s)" % (ver["sufijo"], ex))
    return tocados

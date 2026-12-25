# -*- coding: utf-8 -*-
"""revisar_plan.py - (23-dic, mejoras 2815 y 2816) EL PLAN ENTERO, MIRADO DE CORRIDO antes de armar, como lo mira una persona.

VISTO en la boda 14-nov armada con la 1.9.140: en el de 30 min la misma toma —la 019, el maquillaje— DIEZ veces seguidas
desde el minuto 1:33 (y siempre desde el segundo 1), tomas en vivo tapadas con ellas mismas, el baile de las 9 de la noche en
medio de la cena, y en el tráiler la bendición de la casa casi un tercio del video. Cada paso del plan miraba su parte y nadie
el conjunto: el registro solo dijo «Nota del plan 30min: 58/100» y se armó así.

Aquí se mira el plan YA terminado, sin IA ni cuadros nuevos (lo medido y la memoria del juez de cuadros), y se busca:
  pegada    la misma toma dos veces seguidas, con salto          repite    el mismo trozo de una toma, otra vez
  tapa      una toma en vivo tapada con ella misma               usos      una toma en más de USOS sitios
  iguales   dos planos casi iguales a menos de IGUALES_S         hora      un plano de otra hora en medio de una escena
  momento   preparativos en la fiesta, fiesta en la ceremonia    come      una escena que se lleva el tráiler
  malo      el juez lo dio por malo (o nadie lo ha mirado)       espaldas  de espaldas más de la mitad del plano
  largo     un plano demasiado largo para su formato             vuelve    en el final al ritmo, la que acaba de salir
Cada fallo pesa (PESO) y para cada uno se prueba UN arreglo con lo que hay: otro trozo bueno, de esa toma o de otra de su
momento; partirlo en dos; o que la toma siga de corrido. Un arreglo entra solo si el plan ENTERO pesa menos que antes (nunca
cambia un fallo por otro). Lo que va en vivo, la intro, el héroe y el cierre no se tocan: solo se dicen. Lo que queda se
guarda (DATOS/revisar_plan/<línea>.json) y lo enseña la revisión antes del render (entrega/revision_previa.py).

Vale para los videos del programa (zonas de build_trailers: revisar_zonas) y para las plantillas (elegir_tomas de armar_ref:
revisar_plantilla). MEDIDO: 0,3-3 s por video.
"""
import bisect
import collections
import json
import os
import re
import time

PESO = {"pegada": 10.0, "repite": 8.0, "tapa": 6.0, "momento": 8.0, "malo": 8.0, "sin_mirar": 2.0, "espaldas": 4.0,
        "flojo": 1.5, "hora": 9.0, "iguales": 3.0, "usos": 2.0, "largo": 3.0, "come": 0.5, "vuelve": 2.0}
GANA = 1.4                       # un arreglo entra si el plan entero baja al menos esto (que no se cambie por cambiar)
USOS = 2                         # la misma toma, en estos sitios como mucho (la regla de la persona)
TOMA_LARGA_S = 180.0             # en un video largo, una misa de 20 min en una sola toma sale más veces: una más por cada tanto
USOS_LARGO = 4                   # sin material (30 min de una boda de 78) se busca hasta aquí: lo pesa cada sitio de más
USOS_RESUMEN = 1                 # (25-dic, mejora 2951) en el resumen del principio de un video largo, cada toma una vez: son asomos
USOS_CON_RESUMEN = 4             # ...y mejor una que, con él, no salga más que esto en el video entero (pocas_veces.TOPE + 1)
VUELVE_TRAS = 4                  # (25-dic, mejora 2954) en el final al ritmo, una toma vuelve tras estos planos de otras (FIESTA_VUELVE_TRAS)
USOS_REPITE = 3                  # (2856) …y para no enseñar el MISMO trozo otra vez, hasta estos más: pesa menos que repetirlo
MIRA_S = 1.6                     # la IA mira la toma cada 3 s: su cuadro vale por lo que tiene a los lados
HORA_LEJOS_S = 60 * 60.0         # en un video largo, un recambio no se trae de más lejos que esto en el día
MISA_LEJOS_S = 12 * 60.0         # ... y la ceremonia tiene su orden: los votos no van antes que la entrada
SIGUE_S = 32.0                   # hasta esto dura una toma que sigue de corrido en lugar de lo que no iba
SIGUE_RESUMEN_S = 4.5            # (2951) ...y en el resumen, esto (pocas_veces.RESUMEN_S)
SEGUIDA_S = 0.35                 # un plano que sigue donde acabó el otro es UN plano
VUELVE_S = 2.0                   # toma - otra - toma: la toma sigue por debajo (hasta esto de más)
IGUALES_S = 20.0                 # dos planos casi iguales a menos de esto se notan
IGUALES = (0.93, 0.89)           # (clip, dino) los dos desde esto: el mismo encuadre con la misma gente
IGUALES_LARGO = (0.95, 0.93)     # en un video largo la ceremonia con dos cámaras se parece siempre: solo lo calcado
HORA_S = 30 * 60.0               # de otra hora: al menos esto lejos de los dos lados...
HORA_ESCENA_S = 10 * 60.0        # ...que son de la misma escena (menos de esto uno de otro)
HORA_FIN_S = 60.0                # el final es una mezcla de la fiesta a propósito: ahí no se sigue el día
ABRE_PARTE, ABRE_MAX_S = 0.15, 180.0    # el principio de un tráiler es un adelanto de todo el día: ahí se mezcla
HORA_LADOS = 3                   # se mira hasta estos planos a cada lado (un intruso puede ser de varios planos)
LADO_K = 14                      # lo que un plano cambia a su alrededor no pasa de estos planos a cada lado
HORA_CERCA = 5                   # y entre las dos escenas, cuál manda se mira en estos planos a cada lado
ATRAS_S = 5 * 60.0               # (2870) en un video corto, un plano más de esto posterior al que le sigue va al revés
ESCENA_HUECO_S = 6 * 60.0        # tomas grabadas con menos de esto entre una y otra: la misma escena
MISMA_ESCENA = (0.88, 0.80)      # (clip, dino) el mismo cuarto con la misma gente, aunque cambie el encuadre
COME = 0.24                      # una escena se come un video corto desde esta parte de su tiempo...
COME_MIN = 4                     # ...y con al menos estos planos
LARGO_S = {"corto": 7.0, "plantilla": 9.0, "largo": 27.0}     # un plano normal (lo en vivo va entero)
CANDS = 7                        # recambios que se prueban de verdad por fallo (los de más nota)
VECES = 3                        # pasadas (un arreglo puede dejar sitio a otro)
# (25-dic, mejora 2952; VISTO en seco en la película de la boda 62: con la PC cargada los 4 s de reloj que había aquí cortaban la
# revisión a medias —8 planos cambiados en vez de 17— y el mismo evento salía con otro plan cada vez) lo que se mira se cuenta en
# trozos de toma valorados, igual en cualquier equipo; el reloj queda solo por si algo se atasca
TOPE_MIRADOS = 150000            # MEDIDO en los cuatro largos de esa boda: de 5.500 a 36.000 (1-3 s)
TOPE_S = 60.0
MITAD_S = {"corto": 1.0, "plantilla": 1.0, "largo": 2.4}      # al partir, cada parte al menos esto
PARTES = 4
DE_AHI = (0.86, 0.80)            # (clip, dino) una toma sin hora de fiar que se ve así de parecida a lo de al lado es de esa escena
AVISOS_MAX = 12
LINEA_S = 2.0                    # el segundo del plan y el de la línea armada (los cortes se ajustan al golpe)

# lo que el juez de cuadros escribió que se ve (solo lo que no engaña: «ceremonia», «vestido» o «flores» salen en todo el día)
SE_VE = (
    ("MAQUILLAJE", re.compile(r"maquill|pein[áa]|cabello|en (la|una) cama|sobre (la|una) cama|prepar[áa]ndo|preparando (el|un|su) "
                              r"vestido|perfume|frente al espejo|ayud\w+ (a la \w+ )?a (vestir|poner)", re.I)),
    ("IGLESIA", re.compile(r"\baltar\b|sacerdote|\biglesia\b|\bmisa\b|intercambi\w+ (de )?anillos", re.I)),
    ("FIESTA", re.compile(r"bailando|pista de baile|cortando (el|un) pastel|brind[áai]|\bDJ\b|banquete", re.I)),
)
BAILE = re.compile(r"bail|\bpista\b|saltando|cantando|brind|\bramo\b|abraz|bes[áa]ndo|sombrero|m[úu]sico|\bbanda\b", re.I)
SE_VE_PARTE = 0.6                # de los cuadros mirados del plano
SE_VE_PREP = 0.3
SE_VE_MIN = 2
ORDEN = {"MAQUILLAJE": 0, "IGLESIA": 1, "FIESTA": 2}


def _activa(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


class Plano(object):
    """Un plano del plan: de dónde sale (it, a, l: los segundos de la toma que SE VEN) y dónde cae en la línea (t, d)."""
    __slots__ = ("it", "ruta", "a", "l", "t", "d", "zona", "mom", "tipo", "vivo", "fijo", "baile", "hora", "encima", "pieza",
                 "nuevo", "suyos", "hue")

    def __init__(self, **k):
        for x in self.__slots__:
            setattr(self, x, k.get(x))

    def con(self, **k):
        p = Plano(**{x: getattr(self, x) for x in self.__slots__})
        p.suyos = p.hue = None                           # lo que se apunta de él (Revision._de_este, huellas): de nuevo
        for x, v in k.items():
            setattr(p, x, v)
        return p


def _segundos(it, x=0.0):
    """La hora de ese instante en segundos, o None si su reloj no es de fiar."""
    import datetime
    if (it or {}).get("reloj") == "dudoso" or not (it or {}).get("hora"):
        return None
    try:
        return datetime.datetime.fromisoformat(it["hora"]).timestamp() + float(x)
    except Exception:
        return None


class Revision(object):
    """Lo que hace falta para mirar un plan: el planificador, el juez (solo su memoria), el formato."""

    def __init__(self, plan, formato, vertical=False, items=(), tipo="xv", estricto=True):
        import juez_plan
        self.jp, self.plan, self.formato, self.vertical = juez_plan, plan, formato, bool(vertical)
        self.fr = juez_plan._Fresco(None, True)
        if vertical or not estricto:
            self.fr.se_ve(bool(vertical), items or plan.vids, tipo)
        self.fr.estricto = bool(estricto)
        self._datos, self._pares, self._hue, self._notas, self._libres = {}, {}, {}, {}, {}
        self._textos, self.fin = None, 0.0
        self.t0, self.mirados = time.time(), 0           # mirados: trozos de toma que se han valorado (TOPE_MIRADOS)
        try:                                             # el índice del juez, con todas las tomas: se hace UNA vez
            for v in plan.vids:
                self.fr._de_memoria(v)
                break
            for v in plan.vids:
                self.fr._indice[1].setdefault(self.fr._toma(v), [])
        except Exception:
            pass

    # ------------------------------------------------------------------------------------- lo que se sabe de un trozo
    def textos(self, it):
        """[(segundo, lo que el juez escribió que se ve)] de esa toma."""
        if self._textos is None:
            self._textos = collections.defaultdict(list)
            for k, v in self.jp._memoria().items():
                try:
                    de, t = k.rsplit("|", 1)
                    if isinstance(v[0], (int, float)) and len(v) > 2 and v[2]:
                        self._textos[de.split("|", 1)[1] if de.startswith("rec") else de].append((float(t), str(v[2])))
                except Exception:
                    pass
        return self._textos.get(self.fr._toma(it), ())

    def se_ve(self, it, a, l):
        """El momento del día que se VE en ese trozo («MAQUILLAJE», «IGLESIA», «FIESTA») o "" si no está claro."""
        xs = [x for t, x in self.textos(it) if a - 0.5 <= t <= a + l + 0.5]
        if len(xs) < SE_VE_MIN:
            return ""
        c = collections.Counter(m for x in xs for m, rx in SE_VE if rx.search(x))
        if not c:
            return ""
        (m, n) = c.most_common(1)[0]
        # «preparándose», «en la cama» no se dicen de otra cosa: con menos basta, si nadie dice nada de otro momento
        parte = SE_VE_PARTE if m != "MAQUILLAJE" or len(c) > 1 else SE_VE_PREP
        return m if n >= parte * len(xs) and all(k == m or v < 0.25 * len(xs) for k, v in c.items()) else ""

    def datos(self, it, a, l):
        """{"malo", "flojo", "n", "media", "se_ve"} de lo que enseña ese trozo. Una vez por trozo."""
        k = (it["ruta"], round(a, 1), round(l, 1))
        d = self._datos.get(k)
        if d is None:
            fr = self.fr
            fr.malas.clear()
            fr.rechazos.clear()
            suyos = fr._suyos(it, a, l) if it.get("tipo") == "video" else []
            malo = fr.juez(it, a, l) if suyos else ""
            if not malo:
                try:
                    v = self.jp.veredicto(self.plan, it, a, l)
                    # lo que solo mide la máquina no gana al juez, que sí miró el plano y lo dio por bueno
                    if v["malo"] and not (suyos and min(suyos)[0] >= 6):
                        malo = (v["seguros"] or v["dudas"])[0][1]
                except Exception:
                    pass
            # la IA que ve la toma de principio a fin también cuenta: esa ventana la miró y la dio por buena
            if it.get("tipo") == "dron" and self._feo_aereo(it, a, l):
                malo = "aérea fea"
            visto = bool(suyos) or any(x[2] is True and a - MIRA_S <= x[0] <= a + l + MIRA_S for x in
                                       (it.get("ia") or {}).get("instantes") or () if len(x) > 2)
            flojo = "" if malo or not suyos else fr.flojo(it, a, l)
            d = self._datos[k] = {"malo": str(malo or ""), "flojo": flojo, "n": len(suyos), "visto": visto,
                                  "media": fr.media(it, a, l) if suyos else None, "se_ve": self.se_ve(it, a, l)}
        return d

    def _feo_aereo(self, it, a, l):
        """Una aérea que el juez vio fea en la mitad o más de sus cuadros (un callejón con carros delante), con 3 mirados."""
        ns = [n for t, n, _m in self.fr._de_memoria(it) if a - 0.05 <= t <= a + l + 0.05]
        return len(ns) >= 3 and 2 * sum(1 for n in ns if n <= 3) >= len(ns)

    def huellas(self, p):
        if p.hue is None:
            p.hue = self._huellas(p)
        return p.hue

    def _huellas(self, p):
        k = (p.ruta, round(p.a + p.l / 2.0, 1))
        if k not in self._hue:
            hs = []
            for f in ("clip_en", "dino_en"):
                try:
                    hs.append(getattr(self.plan, f)(p.it, p.a + p.l / 2.0))
                except Exception:
                    hs.append(None)
            self._hue[k] = hs
        return k, self._hue[k]

    def iguales(self, p, q):
        (ka, a), (kb, b) = self.huellas(p), self.huellas(q)
        k = (ka, kb)
        if k not in self._pares:
            c0, d0 = IGUALES_LARGO if self.formato == "largo" else IGUALES
            self._pares[k] = bool(a[0] is not None and b[0] is not None and a[1] is not None and b[1] is not None
                                  and float(a[0] @ b[0]) >= c0 and float(a[1] @ b[1]) >= d0)
        return self._pares[k]

    # ------------------------------------------------------------------------------------- los fallos
    def fallos(self, ps):
        """[(clase, peso, k, detalle)] de todo el plan."""
        largo = self.formato == "largo"
        out = [(c, w, k, x) for k, p in enumerate(ps) if p.tipo in ("video", "dron") for c, w, x in self._de_este(p)]
        out += self._repeticiones(ps, largo) + self._parecidos(ps) + self._horas(ps, largo)
        if not largo:
            out += self._escenas(ps) + (self._al_reves(ps) if _activa(2870) else [])
        return out

    def _de_este(self, p):
        """[(clase, peso, detalle)] lo que falla en el plano por sí mismo. Una vez por plano."""
        if p.suyos is None:
            out = [("tapa", PESO["tapa"], r) for r in p.encima or () if r == p.ruta]
            d = self.datos(p.it, p.a, p.l)
            if p.vivo:                                   # va entero: solo lo que se ve mal casi todo
                if d["n"] >= 6 and (d["media"] or 9.0) < 5.0:
                    out.append(("malo", PESO["malo"], d["malo"] or d["flojo"]))
            elif d["malo"]:
                out.append(("malo", PESO["malo"], d["malo"]))
            elif d["flojo"]:
                q = "espaldas" if d["flojo"] == "de espaldas" else "flojo"
                out.append((q, PESO[q], d["flojo"]))
            elif not d["visto"] and p.tipo == "video" and p.d >= 0.8:
                out.append(("sin_mirar", PESO["sin_mirar"], ""))
            if p.d > LARGO_S[self.formato] and not p.vivo and not p.fijo and not (
                    isinstance(p.pieza, dict) and p.pieza.get("apoyo_largo")):      # la larga y muda va así a propósito
                out.append(("largo", PESO["largo"], p.d))
            v = d["se_ve"]
            if v and p.zona in ORDEN and v != p.zona and ("MAQUILLAJE" in (v, p.zona) or (v == "FIESTA" and p.zona == "IGLESIA")):
                out.append(("momento", PESO["momento"], v))
            p.suyos = out
        return p.suyos

    def peso_ahi(self, ps, k, n, rutas):
        """Lo que pesa todo lo que depende de los n planos desde el k: lo suyo, lo de sus lados y las veces que salen esas tomas.
        (La diferencia entre dos planes que solo cambian ahí es la misma que con el plan entero, y tarda 10 veces menos)."""
        if self.formato != "largo":
            return peso(self.fallos(ps))                 # corto: también cuenta lo que ocupa cada escena
        i0 = max(0, k - LADO_K)
        cerca = ps[i0:k + n + LADO_K]
        return sum(w for p in ps[k:k + n] if p.tipo in ("video", "dron") for _c, w, _d in self._de_este(p)) \
            + peso(self._repeticiones(ps, True, rutas)) + peso(self._parecidos(cerca)) + peso(self._horas(cerca, True))

    def _repeticiones(self, ps, largo, solo=None):
        out, sitios = [], collections.defaultdict(list)
        antes = None
        for k, p in enumerate(ps):
            if solo is not None and p.ruta not in solo:
                continue
            if p.tipo in ("video", "dron"):
                if antes is not None and antes == k - 1 and ps[antes].ruta == p.ruta \
                        and abs(ps[antes].a + ps[antes].l - p.a) > SEGUIDA_S:
                    out.append(("pegada", PESO["pegada"], k, antes))
                sitios[(p.ruta, largo and p.zona == "APERTURA")].append(k)
                antes = k
                # (25-dic, mejora 2954; VISTO en seco en la película de la boda 62: el final al ritmo se armaba sin ida y vuelta y
                # esta misma revisión lo dejaba 074-089-074 y 076-072-076: «toma - otra - toma» le parecía una sola que sigue) ahí
                # son cortes de baile, no una toma larga con algo encima
                if p.baile and largo and _activa(2954):
                    j = next((j for j in range(k - 1, max(-1, k - 1 - VUELVE_TRAS), -1) if ps[j].ruta == p.ruta
                              and (ps[j].baile or j == k - 1)), None)
                    # (y el primero, con otra toma que el de antes aunque siga de corrido: ahí entra la canción y se tiene que ver el corte)
                    if j is not None and not (j == k - 1 and ps[j].baile and abs(ps[j].a + ps[j].l - p.a) <= SEGUIDA_S):
                        out.append(("vuelve", PESO["vuelve"], k, j))
            else:
                antes = None
        for (_r, ap), ks in sitios.items():
            if len(ks) < 2:
                continue
            # (25-dic, mejora 2951; VISTO en seco en la película de la boda 62: a cinco planos flojos del resumen los cambió por la
            # 089, la 076, la 072 y la 022, que ya salían en él: con USOS, y con «toma - otra - toma» contando como un sitio, tres
            # veces la 089 no pesaban nada) en el resumen cuenta cada vez que sale
            una = ap and _activa(2951)
            for i, k in enumerate(ks):                   # el mismo trozo otra vez
                p = ps[k]
                for j in ks[:i]:
                    q = ps[j]
                    comun = min(p.a + p.l, q.a + q.l) - max(p.a, q.a)
                    if comun > 0.3 * min(p.l, q.l) and comun > 0.4:
                        out.append(("repite", PESO["repite"], k, j))
                        break
            n, fin, t_fin = 0, None, 0.0
            for k in ks:                                 # los sitios (una toma que sigue tras un inserto es uno solo)
                p = ps[k]
                sigue = fin is not None and -SEGUIDA_S <= p.a - fin <= (p.t - t_fin) + VUELVE_S
                if not sigue or (una and p.t - t_fin > 0.1):     # en el resumen, solo lo pegado y de corrido es el mismo asomo
                    n += 1
                    if n > (USOS_RESUMEN if una else USOS + (int(float(p.it.get("dur") or 0.0) / TOMA_LARGA_S) if largo else 0)):
                        out.append(("usos", PESO["usos"], k, n))
                fin, t_fin = p.a + p.l, p.t + p.d
        return out

    def _parecidos(self, ps):
        out = []
        for k, p in enumerate(ps):
            if p.tipo != "video" or p.vivo:
                continue
            for j in range(k - 1, -1, -1):
                q = ps[j]
                if p.t - (q.t + q.d) > IGUALES_S:
                    break
                if q.tipo == "video" and not q.vivo and q.ruta != p.ruta and self.iguales(q, p):
                    out.append(("iguales", PESO["iguales"], k, j))
                    break
        return out

    def _horas(self, ps, largo):
        """Un plano de otra hora METIDO en una escena: a los dos lados, cerca, la misma escena; él, de otra hora."""
        out = self._metidos(ps)
        if not largo:
            return out
        ya = {f[2] for f in out}
        fin = self.fin or (ps[-1].t + ps[-1].d if ps else 0.0)
        hs = [None if p.baile or p.zona == "APERTURA" else p.hora for p in ps]
        for k, p in enumerate(ps):
            if hs[k] is None or k in ya:
                continue
            h, z = hs[k], p.zona
            cerca = [[hs[j] for j in r if hs[j] is not None and ps[j].zona == z]
                     for r in (range(max(0, k - HORA_LADOS), k), range(k + 1, min(len(ps), k + 1 + HORA_LADOS)))]
            lados = [[x for x in xs if abs(x - h) > HORA_S] for xs in cerca]
            # (VISTO en el de 30 min: la cena de las 6 entre los bailes de las 8 y las 9) o de otra hora que TODO lo de al lado
            solo = min(map(len, cerca)) >= 2 and all(abs(x - h) > HORA_LEJOS_S for xs in cerca for x in xs)
            if not lados[0] or not lados[1]:
                continue
            de = [x for x in lados[0] for y in lados[1] if abs(x - y) < HORA_ESCENA_S] or (lados[0] if solo else [])
            if not de or p.t > fin - HORA_FIN_S or any(
                    self._misma_escena(p, ps[j]) for j in range(max(0, k - HORA_LADOS), min(len(ps), k + HORA_LADOS + 1))
                    if hs[j] is not None and abs(hs[j] - h) > HORA_S):
                continue                                 # el mismo altar media hora después no se nota
            # dos escenas trenzadas: la que sobra es la que menos se ve ahí
            suyo = ajeno = 0.0
            for q in ps[max(0, k - HORA_CERCA):k + HORA_CERCA + 1]:
                if q.hora is not None and q.zona == p.zona and not q.baile:
                    suyo += q.d if abs(q.hora - p.hora) < HORA_ESCENA_S else 0.0
                    ajeno += q.d if abs(q.hora - de[0]) < HORA_ESCENA_S else 0.0
            if suyo < ajeno:
                out.append(("hora", PESO["hora"], k, ""))
        return out

    def _metidos(self, ps):
        """(VISTO en la PLANTILLA 5 de la boda 14-nov: el primer baile, de noche, en medio de la bendición en la casa) Un plano
        entre dos de la MISMA escena que ni se ve como ellos ni es de su hora; sin hora de fiar, si uno baila y los otros no."""
        out, fin = [], self.fin or (ps[-1].t + ps[-1].d if ps else 0.0)
        for k in range(1, len(ps) - 1):
            a, p, b = ps[k - 1], ps[k], ps[k + 1]
            if not a.tipo == p.tipo == b.tipo == "video" or p.vivo or p.baile or p.zona == "APERTURA" \
                    or p.t < ABRE_PARTE * min(fin, ABRE_MAX_S) or p.ruta in (a.ruta, b.ruta):
                continue
            if p.hora is not None and (a.hora is None or b.hora is None or min(abs(p.hora - a.hora), abs(p.hora - b.hora)) < HORA_S):
                continue
            if a.ruta == b.ruta or self._misma_escena(p, a) or self._misma_escena(p, b):
                continue
            ha, hb = self.huellas(a)[1][0], self.huellas(b)[1][0]
            if not self._misma_escena(a, b) and not (       # el mismo cuarto, minutos después y desde otro lado
                    a.hora is not None and b.hora is not None and abs(a.hora - b.hora) < HORA_ESCENA_S
                    and ha is not None and hb is not None and float(ha @ hb) >= MISMA_ESCENA[0]):
                continue
            if p.hora is None:
                x, y, z = (self._es_baile(q.it, q.a, q.l) for q in (a, p, b))
                if x == y or z == y:
                    continue
            out.append(("hora", PESO["hora"], k, ""))
        return out

    def _al_reves(self, ps):
        """(23-dic, mejora 2870; VISTO en seco en el de 1 min y la Horizontal 2 de la boda 62: el primer baile, de las 18:52, justo
        antes de la entrada a la fiesta, de las 18:40; al cambiar un plano flojo esta misma revisión lo dejaba así, porque 12
        minutos no le parecían otra hora) En un video corto lo que pasó después no sale antes. De cada pareja al revés cuenta el
        que más desordena su alrededor. El adelanto del principio y el último plano son libres."""
        fin = self.fin or (ps[-1].t + ps[-1].d if ps else 0.0)
        con = [k for k, p in enumerate(ps[:-1]) if p.tipo in ("video", "dron") and p.hora is not None and p.zona != "APERTURA"
               and p.t >= ABRE_PARTE * min(fin, ABRE_MAX_S)]

        def rompe(i):
            h = ps[con[i]].hora
            return sum(ps[k].hora - h > ATRAS_S for k in con[max(0, i - 4):i]) + sum(h - ps[k].hora > ATRAS_S for k in con[i + 1:i + 5])
        return [("hora", PESO["hora"], con[i] if rompe(i) >= rompe(i + 1) else con[i + 1], "") for i in range(len(con) - 1)
                if ps[con[i]].hora - ps[con[i + 1]].hora > ATRAS_S]

    def _escenas(self, ps):
        """Lo mismo que se lleva un video corto: planos de la misma hora que se ven casi igual (el mismo cuarto con la misma
        gente), aunque sean de tomas distintas. El vals y el baile, no: son la fiesta."""
        con = [k for k, p in enumerate(ps) if p.tipo == "video" and p.hora is not None]
        total = sum(p.d for p in ps) or 1.0
        out, vistos = [], set()
        for k in con:
            if k in vistos:
                continue
            grupo, cola = {k}, [k]
            while cola:                                  # lo que se parece a uno de ellos, también
                p = ps[cola.pop()]
                for j in con:
                    if j not in grupo and abs(ps[j].hora - p.hora) < ESCENA_HUECO_S and (
                            ps[j].ruta == p.ruta or self._misma_escena(p, ps[j])):
                        grupo.add(j)
                        cola.append(j)
            vistos |= grupo
            s = sum(ps[j].d for j in grupo)
            if len(grupo) < COME_MIN or s <= COME * total or 2 * sum(
                    1 for j in grupo if self._es_baile(ps[j].it, ps[j].a, ps[j].l)) >= len(grupo):
                continue
            peor = max((j for j in grupo if not ps[j].fijo), default=k)
            out.append(("come", PESO["come"] * (s - COME * total), peor, (s / total, sorted(grupo))))
        return out

    def _misma_escena(self, p, q):
        (ka, a), (kb, b) = self.huellas(p), self.huellas(q)
        k = ("e", ka, kb)
        if k not in self._pares:
            self._pares[k] = all(x is not None and y is not None and float(x @ y) >= n for x, y, n in zip(a, b, MISMA_ESCENA))
        return self._pares[k]

    # ------------------------------------------------------------------------------------- los arreglos
    def _libre(self, v, mom, suyos):
        kk = (v["ruta"], mom)
        if kk not in self._libres:
            try:
                self._libres[kk] = self.plan.utiles(v, [mom] if mom else None)
            except Exception:
                self._libres[kk] = []
        us = sorted(suyos)
        out = []
        for a, b in self._libres[kk]:
            for x, y in us:
                if y <= a or x >= b:
                    continue
                if x > a:
                    out.append((a, x))
                a = max(a, y)
            if b > a:
                out.append((a, b))
        return out

    def _de_ella(self, v):
        """([segundos], [notas], [de espaldas]) que el juez recuerda de la toma, en orden."""
        if v["ruta"] not in self._notas:
            xs = sorted((t, n, m) for t, n, m in self.fr._de_memoria(v))
            self._notas[v["ruta"]] = ([x[0] for x in xs], [min(x[1], 6) if x[2] == "cortada o de espaldas" else x[1]
                                                           for x in xs])
        return self._notas[v["ruta"]]

    def _es_de_ahi(self, ps, k, v, x):
        try:
            hs = self.plan.clip_en(v, x), self.plan.dino_en(v, x)
        except Exception:
            return False
        for j in (k - 2, k - 1, k + 1, k + 2):
            if 0 <= j < len(ps) and ps[j].zona == ps[k].zona and ps[j].tipo in ("video", "dron"):
                if all(a is not None and b is not None and float(a @ b) >= n
                       for a, b, n in zip(hs, self.huellas(ps[j])[1], DE_AHI)):
                    return True
        return False

    def _es_baile(self, v, x, l):
        xs = [q for t, q in self.textos(v) if x - 0.5 <= t <= x + l + 0.5] or [      # nadie miró ese rato: lo que es la toma
            str((v.get("ia") or {}).get("escena") or "")]
        return bool(xs) and 2 * sum(1 for q in xs if BAILE.search(q)) >= len(xs)

    def limpia(self, it, x, l):
        """¿Ese trozo está entero dentro de lo que se ve bien de la toma?"""
        try:
            return any(a - 0.05 <= x and x + l <= b + 0.05 for a, b in self.plan.utiles(it))
        except Exception:
            return False

    def recambios(self, ps, k, l, vale, evitar=(), repite=False):
        """[(nota, toma, segundo)] los mejores trozos libres de l segundos para el sitio k, de su momento. repite (mejora 2856;
        VISTO en el de 30 min de la boda 62: 11 s de un baile a los 20:21 y otra vez a los 22:53, con 25 s buenos de esa toma sin
        enseñar): lo que falla es que el trozo ya salió; otra parte de SU toma no la usa más, y una muy larga puede salir más veces."""
        repite = repite and self.formato == "largo" and _activa(2856)
        p, out = ps[k], []
        # la hora que le toca a ese sitio: la de sus vecinos (la suya puede ser justo lo que falla)
        hs = sorted(ps[j].hora for j in range(max(0, k - HORA_LADOS), min(len(ps), k + HORA_LADOS + 1))
                    if ps[j].hora is not None and ps[j].zona == p.zona) if self.formato == "largo" or p.hora is None else ()
        suya = hs[len(hs) // 2] if hs else p.hora
        mom = p.mom or p.zona
        cerca = {ps[j].ruta for j in range(max(0, k - 2), min(len(ps), k + 3)) if j != k} | set(evitar)
        # (mejora 2951) en el resumen, primero lo que ahí no sale ni sale ya demasiado en los capítulos (con las siete mejores de la
        # noche delante, no se llegaba a probar); y (2954) en el final al ritmo, lo que no acaba de salir ni sale enseguida
        ya = set()
        if self.formato == "largo" and p.baile and _activa(2954):
            ya = {ps[j].ruta for j in range(max(0, k - VUELVE_TRAS), min(len(ps), k + VUELVE_TRAS + 1)) if j != k}
        if self.formato == "largo" and p.zona == "APERTURA" and _activa(2951):
            en = collections.Counter(q.ruta for q in ps if q.zona != "APERTURA" and q.tipo in ("video", "dron"))
            ya = {r for r, n in en.items() if n >= USOS_CON_RESUMEN} | {q.ruta for j, q in enumerate(ps) if j != k and q.zona == "APERTURA"}
        veces, puestos = collections.Counter(), collections.defaultdict(list)
        for j, q in enumerate(ps):
            if q.tipo in ("video", "dron"):
                veces[q.ruta] += (q.zona == "APERTURA") == (p.zona == "APERTURA")
                if j != k:                               # (lo que falla es verlo dos veces: con acabar donde empieza el otro, basta)
                    puestos[q.ruta].append((q.a - (0.05 if repite else 0.4), q.a + q.l + (0.05 if repite else 0.4)))
        for v in self.plan.vids:
            if v.get("tipo") != p.tipo or v.get("descartar") or not vale(v) or \
                    (v["ruta"] in cerca and not (repite and v["ruta"] == p.ruta)):      # (pegada a sí misma ya pesa lo suyo)
                continue
            if mom in ORDEN and not (v.get("momento") == mom or any(m == mom for _a, _b, m in v.get("tramos") or [])):
                continue
            n_v = veces[v["ruta"]] - (v["ruta"] == p.ruta)
            if n_v >= (USOS if self.formato != "largo" else USOS_LARGO + USOS_REPITE * repite) and not (repite and v["ruta"] == p.ruta):
                continue
            ts, ns = self._de_ella(v) if p.tipo == "video" else ((), ())
            suyos = []
            for a, b in self._libre(v, mom if mom in ORDEN else None, puestos[v["ruta"]]):
                if b - a < l:
                    continue
                pasos = max(1, min(40, int(b - a - l) + 1))
                self.mirados += pasos
                for i in range(pasos):
                    x = a + (b - a - l) * (i / float(max(1, pasos - 1)) if pasos > 1 else 0.5)
                    if p.tipo == "video":
                        i0, i1 = bisect.bisect_left(ts, x), bisect.bisect_right(ts, x + l)
                        if i1 <= i0 or min(ns[i0:i1]) <= 4:
                            continue
                        nota = sum(ns[i0:i1]) / float(i1 - i0)
                    else:
                        if self._feo_aereo(v, x, l):
                            continue
                        nota = 7.0
                    try:
                        nota += 1.5 * float(self.plan.puntaje(v, x, l))
                    except Exception:
                        pass
                    suyos.append((nota - 0.6 * n_v, x))
            suyos.sort(reverse=True)
            for nota, x in suyos[:2]:
                h = _segundos(v, x)
                if p.baile and not self._es_baile(v, x, l):
                    continue                             # el final al ritmo: gente bailando, no la cena de antes
                if h is None and p.hora is not None and not p.baile and self.formato == "largo" \
                        and not self._es_de_ahi(ps, k, v, x + l / 2.0):
                    continue                             # sin hora de fiar, solo si se ve como lo de al lado
                lejos = abs(h - suya) / 3600.0 if h is not None and suya is not None else 0.5
                if p.zona != "APERTURA" and not p.baile and lejos * 3600.0 > (
                        1.5 * HORA_LEJOS_S if self.formato != "largo" else MISA_LEJOS_S if p.zona == "IGLESIA" else HORA_LEJOS_S):
                    continue                             # cada momento a su hora: tampoco en un tráiler
                out.append((nota - 1.2 * min(3.0, lejos), v, x))
        out.sort(key=lambda c: (c[1]["ruta"] in ya, -c[0]))
        return out[:CANDS]


# ------------------------------------------------------------------------------------------------- arreglar
FUERA = ("flojo", "vuelve")      # lo que no se dice (pasa, pero hay cosas mejores)


def peso(fs):
    return sum(f[1] for f in fs)


def _arreglar(rev, ps, hacer, vale, partir, log=None):
    """Prueba un arreglo por fallo y se queda con el que más baja el peso del plan ENTERO. hacer(plano, toma, segundo, d) da
    el plano nuevo de ese largo. Cambia ps en su sitio. -> (fallos que quedan, [(clase, segundo, de, a)])."""
    rev.fin = ps[-1].t + ps[-1].d if ps else 0.0         # al mirar solo un trozo, dónde acaba el video
    hechos, fs = [], rev.fallos(ps)
    for _vez in range(VECES):
        cambio, vistos = False, set()
        cuanto = collections.Counter()                   # primero el plano al que más cosas le pasan
        for f in fs:
            cuanto[f[2]] += f[1]
        orden = sorted(fs, key=lambda f: (-cuanto[f[2]], f[2], -f[1]))
        cola = []
        for f in orden:                                  # de una pareja (pegada, iguales, hora…) se prueba también el otro
            ks = [f[2]]
            if f[0] in ("pegada", "repite", "iguales", "vuelve"):
                ks.append(f[3])
            elif f[0] == "usos":                         # (2951) lo que pasa en el resumen se arregla en el resumen, y al revés
                ks += [j for j, q in enumerate(ps) if q.ruta == ps[f[2]].ruta and (rev.formato != "largo" or not _activa(2951)
                       or (q.zona == "APERTURA") == (ps[f[2]].zona == "APERTURA"))]
            elif f[0] == "come":
                ks = f[3][1]
            cola += [(f[0], ps[k]) for k in ks]
        for clase, p in cola:
            if rev.mirados > TOPE_MIRADOS or time.time() - rev.t0 > (TOPE_S if _activa(2952) else 4.0):
                return fs, hechos
            if id(p) in vistos or p not in ps or p.fijo or p.vivo or p.tipo not in ("video", "dron"):
                continue
            vistos.add(id(p))
            k = ps.index(p)
            mejor, eran = None, {}
            for q in _pruebas(rev, ps, k, hacer, vale, partir, clase == "repite"):
                n_ps = ps[:k] + q + ps[k + 1:]
                rutas = frozenset([p.ruta] + [x.ruta for x in q])
                if rutas not in eran:
                    eran[rutas] = rev.peso_ahi(ps, k, 1, rutas)
                w = rev.peso_ahi(n_ps, k, len(q), rutas) - eran[rutas]
                w -= 0.02 * sum((rev.datos(x.it, x.a, x.l)["media"] or 6.0) for x in q) / len(q)
                if w <= -GANA and (mejor is None or w < mejor[0]):
                    mejor = (w, n_ps, q)
            if mejor is not None:
                _w, ps[:], q = mejor
                fs = rev.fallos(ps)
                hechos.append((clase, p.t, p, q))
                cambio = True
        if not cambio:
            break
    return fs, hechos


def _pruebas(rev, ps, k, hacer, vale, partir, repite=False):
    """Lo que se puede poner en el sitio k: [[plano]] o [[plano, plano]]. repite: su fallo es que ese trozo ya salió."""
    p = ps[k]
    out = []
    # la toma de al lado, que siga de corrido: en un video largo, cualquiera (un corte menos antes que algo que no va); en un
    # tráiler, si ya era la misma
    for j in (k - 1, k + 1):
        q = ps[j] if 0 <= j < len(ps) else None
        if q is None or q.tipo not in ("video", "dron") or q.zona != p.zona or q.vivo \
                or (q.ruta != p.ruta and (rev.formato != "largo" or q.d + p.d > (
                    SIGUE_RESUMEN_S if p.zona == "APERTURA" and _activa(2951) else SIGUE_S))):
            continue
        l = p.d * q.l / max(1e-6, q.d)
        x = q.a + q.l if j < k else q.a - l
        # limpia y sin enseñar otra vez lo que ya sale en otro sitio
        if rev.limpia(q.it, x, l) and not any(
                o is not p and o is not q and o.ruta == q.ruta and o.a < x + l - 0.1 and o.a + o.l > x + 0.1
                and (rev.formato != "largo" or o.zona != "APERTURA") for o in ps):
            out.append([hacer(p, q.it, x, p.d)])
    out += [[hacer(p, v, x, p.d)] for _n, v, x in rev.recambios(ps, k, p.l, vale, (), repite)]
    if partir and p.d >= 2 * MITAD_S[rev.formato] and (len(out) < 3 or p.d > LARGO_S[rev.formato]):
        for parte in (0.5, 0.35, 0.65):
            d1 = partir(p, p.t + p.d * parte) - p.t
            d2 = p.d - d1
            if min(d1, d2) < MITAD_S[rev.formato]:
                continue
            uno = rev.recambios(ps, k, p.l * d1 / p.d, vale, () if repite else (p.ruta,), repite)[:3]
            dos = rev.recambios(ps, k, p.l * d2 / p.d, vale, () if repite else (p.ruta,), repite)[:3]
            suyo1, suyo2 = hacer(p, p.it, p.a, d1), hacer(p, p.it, p.a + p.l - p.l * d2 / p.d, d2, d1)
            out += [[hacer(p, v, x, d1), suyo2] for _n, v, x in uno] + [[suyo1, hacer(p, v, x, d2, d1)] for _n, v, x in dos]
            out += [[hacer(p, v, x, d1), hacer(p, w, y, d2, d1)] for _n, v, x in uno[:2] for _m, w, y in dos if w is not v][:3]
        for n in range(3, PARTES + 1):                   # lo bueno viene en trozos cortos: tres o cuatro tomas en su sitio
            if p.d / n < MITAD_S[rev.formato]:
                break
            cortes = [0.0] + [partir(p, p.t + p.d * i / n) - p.t for i in range(1, n)] + [p.d]
            q, n_ps = [], ps[:k] + ps[k + 1:]
            for i in range(n):
                d = cortes[i + 1] - cortes[i]
                if d < 0.85 * MITAD_S[rev.formato]:
                    break
                hueco = p.con(d=d, l=p.l * d / p.d, t=p.t + cortes[i])
                r = rev.recambios(n_ps[:k + i] + [hueco] + n_ps[k + i:], k + i, hueco.l, vale, (), repite)[:1]
                x = hacer(p, r[0][1], r[0][2], d, cortes[i]) if r else None
                if x is None:
                    break
                q.append(x)
                n_ps.insert(k + i, x)
            if len(q) == n:
                out.append(q)
    return [q for q in out if all(x is not None for x in q)]


# ------------------------------------------------------------------------------------------------- lo que se dice
def _mmss(s):
    return "%d:%02d" % (int(s) // 60, int(s) % 60)


def _corta(ruta):
    import nota_plan
    return nota_plan.nombre_corto(ruta)


SE_LLAMA = {"MAQUILLAJE": "los preparativos", "IGLESIA": "la ceremonia", "FIESTA": "la fiesta"}
MALO_ES = {"algo delante": "alguien se atraviesa delante", "al piso o sin gente": "la cámara va al piso",
           "aérea fea": "la toma aérea no luce (carros o gente delante)", "movida": "sale movido", "borrosa": "sale borroso", "desenfocada": "sale desenfocado", "a oscuras": "está muy oscuro",
           "cortada o de espaldas": "la gente sale cortada o de espaldas",
           "gente de espaldas o sin cabeza": "la gente sale de espaldas o sin cabeza", "floja": "no destaca nada"}


def decir(ps, fs):
    """[{"s", "que", "toma", "clase"}] en palabras de la persona, en orden y sin decir dos veces lo mismo: diez planos
    seguidos de la misma toma son UN aviso."""
    out, grupos = [], collections.OrderedDict()
    for f in sorted(fs, key=lambda f: (f[2], -f[1])):
        clase, _w, k, det = f
        if clase in FUERA:
            continue
        p = ps[k]
        if clase == "usos" and p.zona == "APERTURA" and det <= USOS:
            continue                                     # (2951) dos asomos de lo mismo en el resumen se arreglan si se puede; no se dicen
        if clase in ("usos", "sin_mirar"):
            grupos.setdefault((clase, p.ruta if clase == "usos" else ""), []).append((k, det))
        elif clase in ("pegada", "repite"):
            grupos.setdefault(("pegada" if clase == "pegada" or det == k - 1 else "repite", p.ruta), []).append((k, det))
        else:
            grupos.setdefault((clase, k), []).append((k, det))
    ya = set()
    for (clase, _x), xs in grupos.items():
        k, det = xs[0]
        p = ps[k]
        s, que = p.t, ""
        if clase == "pegada":
            k0 = min(det, k)
            n = len({j for x, y in xs for j in (x, y)})
            s, que = ps[k0].t, "la misma toma %d veces seguidas" % n
            ya.add(p.ruta)
        elif clase == "repite":
            if p.ruta in ya:
                continue
            que = "se repite el mismo momento que ya salió en %s" % _mmss(ps[det].t)
            ya.add(p.ruta)
        elif clase == "usos":
            if p.ruta in ya:
                continue
            n = max(d for _k, d in xs)
            que = "la misma toma sale %d veces en el video" % n
        elif clase == "tapa":
            que = "la toma se tapa con ella misma"
        elif clase == "iguales":
            que = "se ve casi igual que lo de %s" % _mmss(ps[det].t)
        elif clase == "hora":
            que = "se mete en medio de otra escena (es de otra hora)"
        elif clase == "momento":
            que = "se ven %s en medio de %s" % (SE_LLAMA.get(det, det), SE_LLAMA.get(p.zona, p.zona)) if det == "MAQUILLAJE" \
                else "se ve %s en medio de %s" % (SE_LLAMA.get(det, det), SE_LLAMA.get(p.zona, p.zona))
        elif clase == "come":
            que = "una sola escena ocupa %d de cada 100 segundos" % round(100 * det[0])
            s = min(ps[j].t for j in det[1])
        elif clase == "malo":
            que = "%s%s" % (MALO_ES.get(det, det or "se ve mal"), " (va entero y con su sonido)" if p.vivo else "")
        elif clase == "espaldas":
            que = "salen de espaldas casi todo el plano"
        elif clase == "largo":
            que = "un solo plano de %d segundos" % round(det)
        elif clase == "sin_mirar":
            que = "%d plano%s que la IA no llegó a mirar" % (len(xs), "" if len(xs) == 1 else "s")
        out.append({"s": round(s + 0.2, 2), "que": que, "toma": _corta(p.ruta), "clase": clase,
                    "peso": round(sum(PESO.get(clase, 1.0) for _q in xs), 1)})
    out.sort(key=lambda x: x["s"])
    return out


def _archivo(etq):
    import rutas
    import vista_previa
    return os.path.join(rutas.DATOS, "revisar_plan", vista_previa._seguro(etq) + ".json")


def guardar(etq, avisos):
    """Lo que queda, para la revisión antes del render (una lista vacía también: la de antes ya no vale)."""
    try:
        f = _archivo(etq)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f + ".tmp", "w", encoding="utf-8") as h:
            json.dump({"t": int(time.time()), "avisos": avisos}, h, ensure_ascii=False)
        os.replace(f + ".tmp", f)
    except Exception:
        pass


def leer(etq):
    try:
        with open(_archivo(etq), encoding="utf-8") as h:
            return json.load(h).get("avisos") or []
    except (OSError, ValueError):
        return []


def en_la_linea(etq, avisos=None):
    """(mejora 2819) Los avisos del plan que SIGUEN en la línea tal como quedó en DaVinci (vistas_previas): si la persona cambió
    esa toma, o el armado puso otra, ese aviso ya no va. Lo más grave, en su orden."""
    import vista_previa
    avisos = leer(etq) if avisos is None else avisos
    try:
        with open(vista_previa.ruta_json(etq), encoding="utf-8") as h:
            clips = [(float(c["t0"]), float(c["t1"]), _corta(c["ruta"])) for c in json.load(h).get("video") or () if c.get("ruta")]
    except Exception:
        clips = None
    if clips is not None:
        avisos = [x for x in avisos if any(n == x["toma"] and a - LINEA_S <= x["s"] <= b + LINEA_S for a, b, n in clips)]
    avisos = [x for x in avisos if x["clase"] != "sin_mirar"]        # eso ya lo cuenta el juez, plano a plano
    return sorted(sorted(avisos, key=lambda x: -x["peso"])[:AVISOS_MAX], key=lambda x: x["s"])


CLASE_ES = {"pegada": "la misma toma seguida", "repite": "un trozo repetido", "tapa": "una toma tapada con ella misma",
            "usos": "una toma muy usada", "iguales": "planos casi iguales", "hora": "de otra hora",
            "momento": "de otro momento del día", "come": "una escena que se comía el video", "malo": "se veía mal",
            "sin_mirar": "sin mirar", "espaldas": "de espaldas", "largo": "demasiado largo", "flojo": "flojo",
            "vuelve": "una toma que iba y venía"}


def _cuenta(nombre, antes, fs, hechos, avisos, seg, log):
    c = collections.Counter(h[0] for h in hechos)
    if antes:
        log("%s: el plan, mirado de corrido: %d cosa%s que se notan%s; quedan %d (%.1f s)." % (
            nombre, antes, "" if antes == 1 else "s", "" if not hechos else "; %d plano%s cambiado%s (%s)" % (
                len(hechos), "" if len(hechos) == 1 else "s", "" if len(hechos) == 1 else "s",
                ", ".join("%s %d" % (CLASE_ES.get(k, k), n) for k, n in c.most_common(5))), len(avisos), seg))
    if avisos:
        gordos = sorted(avisos, key=lambda x: -x["peso"])[:AVISOS_MAX]
        log("%s: para mirar: %s%s" % (nombre, " · ".join("%s %s (%s)" % (_mmss(x["s"]), x["que"], x["toma"])
                                                        for x in sorted(gordos, key=lambda x: x["s"])),
                                     " …" if len(avisos) > len(gordos) else "."))


# ------------------------------------------------------------------------------------------------- los videos del programa
def de_zonas(zonas, plan, fps):
    """Los planos de las zonas de build_trailers, en orden."""
    import juez_plan
    import nota_plan
    out, fps_f = [], float(fps)
    for nom, z0, _z1, piezas in zonas:
        pos = z0
        for p in piezas:
            it = p.get("item") or {}
            tipo = p.get("tipo") if p.get("tipo") == "foto" or it.get("tipo") in ("video", "dron") else "otro"
            a, l = nota_plan.ventana(p, fps) if tipo in ("video", "dron") else (0.0, 0.0)
            out.append(Plano(it=it, ruta=it.get("ruta") or "", a=a, l=l, t=pos / fps_f, d=p["dur_f"] / fps_f, zona=nom,
                             mom=p.get("momento") or it.get("momento"), tipo=tipo,
                             vivo=bool(p.get("en_vivo") and not p.get("apoyo_largo")),
                             fijo=bool(juez_plan._fijo(p) or p.get("ini_exacto") or p.get("vel")),
                             baile=bool(p.get("fiesta_ritmo")), hora=_segundos(it, a) if tipo in ("video", "dron") else None,
                             encima=[(q.get("item") or {}).get("ruta") for _o, q in p.get("cortes_vivo") or ()
                                     if q.get("tipo") != "foto" and not q.get("parche_vivo")], pieza=p))
            pos += p["dur_f"]
    return out


def _sin_taparse(ps):
    """La toma en vivo tapada con ella misma: fuera lo que la tapaba (debajo está ella, con su sonido)."""
    n = 0
    for p in ps:
        if p.encima and p.ruta in p.encima:
            q = p.pieza
            antes = len(q["cortes_vivo"])
            q["cortes_vivo"] = [(o, c) for o, c in q["cortes_vivo"] if c.get("tipo") == "foto" or c.get("parche_vivo")
                                or (c.get("item") or {}).get("ruta") != p.ruta]
            n += antes - len(q["cortes_vivo"])
            p.encima, p.suyos = [r for r in p.encima if r != p.ruta], None
    return n


def revisar_zonas(zonas, plan, ver, fps, g, log=print):
    """(mejora 2815) La última mirada a un video del programa, con el plan ya terminado. Arregla en su sitio lo que puede y
    devuelve los avisos que quedan. (2816 apagada: solo mira)."""
    import nota_plan
    t0, fps_f = time.time(), float(fps)
    largo = plan.es_largo()
    vert = bool(g.get("VERTICAL"))
    items = getattr(plan, "items", None) or list(plan.vids)
    rev = Revision(plan, "largo" if largo else "corto", vert, items, g.get("TIPO_EVENTO") or "xv")
    ps = de_zonas(zonas, plan, fps)
    primeros = rev.fallos(ps)
    antes, hechos, fs = len(decir(ps, primeros)), [], primeros
    if _activa(2816):
        n_t = _sin_taparse(ps)
        golpes = sorted(float(x) / fps_f for x in (getattr(plan, "golpes_v", None) or ()))    # van en cuadros

        def hacer(p, v, x, d, despues=0.0):
            n = int(round(d * fps_f))
            pz = {"tipo": v["tipo"], "item": v, "ini": max(0.0, float(x)), "dur_f": n, "vel": 1.0}
            pz.pop("vel")
            a, l = nota_plan.ventana(pz, fps)
            pz["ini"] = max(0.0, pz["ini"] - (a - pz["ini"]) if a > pz["ini"] else pz["ini"])
            a, l = nota_plan.ventana(pz, fps)
            if a + l > float(v.get("dur") or 0.0) - 0.05:
                return None
            return p.con(it=v, ruta=v["ruta"], a=a, l=l, t=p.t + despues, d=d, hora=_segundos(v, a), encima=None, pieza=pz,
                         nuevo=True)

        def partir(p, t):
            if golpes:
                i = bisect.bisect_left(golpes, t)
                c = min(golpes[max(0, i - 1):i + 1], key=lambda x: abs(x - t), default=t)
                t = c if abs(c - t) <= 1.0 else t
            return round(t * fps_f) / fps_f

        tiene = {bool(p.it.get("horizontal", True)) for p in ps if p.tipo == "video"}

        def vale(v):
            return v.get("tipo") == "dron" or bool(v.get("horizontal", True)) in tiene
        fs, hechos = _arreglar(rev, ps, hacer, vale, partir)
        if n_t:
            hechos += [("tapa", 0.0, None, ())] * n_t
        _a_zonas(zonas, ps, plan, fps, g)
    avisos = decir(ps, fs)
    _cuenta(ver["sufijo"], antes, fs, hechos, avisos, time.time() - t0, log)
    revisar_zonas.ultimo = (ps, fs, hechos)
    return avisos


def _a_zonas(zonas, ps, plan, fps, g):
    """Los planos nuevos, a sus zonas (con lo que build_trailers espera de una pieza) y el cuaderno de usos al día."""
    k = 0
    por = collections.defaultdict(list)
    for p in ps:
        por[p.zona].append(p)
    if not any(p.nuevo for p in ps):
        return
    for nom, _z0, _z1, piezas in zonas:
        suyos = por.get(nom) or []
        total = sum(p["dur_f"] for p in piezas)
        nuevas = []
        for p in suyos:
            if p.nuevo:
                q = plan._pieza(p.it, p.pieza["ini"], p.pieza["dur_f"], False)
                q["repasado"] = True
                if p.baile:
                    q["fiesta_ritmo"] = True
                nuevas.append(q)
            else:
                nuevas.append(p.pieza)
        falta = total - sum(q["dur_f"] for q in nuevas)
        if falta and nuevas:                             # un cuadro de redondeo al partir
            q = next((q for q in nuevas if q.get("repasado")), None)
            if q is not None:
                q["dur_f"] += falta
        piezas[:] = nuevas
        k += len(nuevas)
    if g.get("_usos_al_dia"):
        g["_usos_al_dia"](zonas, plan, fps)


# ------------------------------------------------------------------------------------------------- las plantillas
def revisar_plantilla(plan, elegidas, huecos, momento_de, fotos=(), fijos=(), vertical=False, items=(), tipo="xv", vale=None,
                      log=print):
    """(mejora 2815) Lo mismo para una plantilla: elegidas = [(toma, segundo, largo)] en su sitio; cada hueco dura lo que la
    canción manda, así que solo se cambia lo que enseña."""
    t0 = time.time()
    rev = Revision(plan, "plantilla", vertical, items, tipo, False)
    ps, t = [], 0.0
    ultimo = len(elegidas) - 1
    for i, (it, ini, dur) in enumerate(elegidas):
        it, d = it or {}, float(dur or 0.0)
        h = huecos[i] if i < len(huecos) else {}
        t = float(h.get("ini", t) or 0.0)
        foto = i in fotos or it.get("tipo") not in ("video", "dron") or not it.get("ruta")
        # (VISTO en la PLANTILLA 5: el altar puesto en un hueco de «preparativos», a la hora de salir de la casa, se cambiaba por
        # unos zapatos) lo que vale es de qué momento es la toma, no el nombre del hueco
        m = it.get("momento") or (momento_de[i] if i < len(momento_de) else None)
        ps.append(Plano(it=it, ruta=it.get("ruta") or "", a=float(ini or 0.0), l=d, t=t, d=d, zona=m, mom=m, tipo="foto" if foto else it["tipo"], vivo=False,
                        fijo=i == ultimo or i in fijos, baile=False, hora=None if foto else _segundos(it, ini or 0.0),
                        pieza=i))
        t += d
    primeros = rev.fallos(ps)
    antes, hechos, fs = len(decir(ps, primeros)), [], primeros
    if _activa(2816):
        def hacer(p, v, x, d, despues=0.0):
            if x < 0 or x + d > float(v.get("dur") or 0.0) - 0.05:
                return None
            return p.con(it=v, ruta=v["ruta"], a=float(x), l=d, hora=_segundos(v, x), nuevo=True)
        tiene = {bool(p.it.get("horizontal", True)) for p in ps if p.tipo == "video"}

        def sirve(v):
            return (vale is None or vale(v)) and (v.get("tipo") == "dron" or bool(v.get("horizontal", True)) in tiene)
        fs, hechos = _arreglar(rev, ps, hacer, sirve, None)
        for p in ps:
            if p.nuevo:
                elegidas[p.pieza] = (p.it, round(p.a, 3), elegidas[p.pieza][2])
    avisos = decir(ps, fs)
    _cuenta("  plantilla", antes, fs, hechos, avisos, time.time() - t0, log)
    revisar_zonas.ultimo = (ps, fs, hechos)
    return avisos

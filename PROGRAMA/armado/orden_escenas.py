# -*- coding: utf-8 -*-
"""orden_escenas.py - En los videos largos, cada escena del día entera y a su hora (23-dic-2026, mejoras 2845 a 2849).

VISTO en el video de 30 min que recibió la persona (boda 14-nov): tras el maquillaje, la SALIDA de la iglesia desde el dron;
la fachada cuatro veces, dos en medio de los votos; la bendición de la casa partida por el baile de las 18:42 y por el ramo de
las 21:13; el pastel y el ramo, diez veces uno tras otro. La causa: el armado ordena cada capítulo por la hora
(Planificador.orden_del_dia) y luego sus propios pasos lo deshacen, porque un corte a la MISMA toma les cuesta 10 y meter la
noche en medio de la tarde, 7; y a una toma con el reloj dudoso volver atrás no le cuesta nada.

Aquí se hace al revés y al final de todo: primero la hora y luego la toma. Las partes de una toma que iban repartidas se juntan
en un plano seguido (sin salto no hay corte que tapar), y solo si de verdad hay salto se busca con qué separarlas, dentro de
SU escena. El tiempo que sobra (el dron que se repetía, lo que se veía dos veces) lo llena lo que falta de ese capítulo.

repasar(ver, zonas, plan, fps, g, golpes, compases): lo llama build_trailers con sus globales (g), como juez_plan.repasar.
"""
import itertools

HUECO_ESCENA_S = 480.0       # más de 8 min sin grabar nada: otra escena
CORRIDO_S = 45.0             # dos partes de una toma a menos de esto son el mismo rato: van en un plano seguido
APOYO_LEJOS_S = 360.0        # (2848) lo que se pone encima de un momento en vivo, a no más de 6 min de él
PLANO_S = 30.0               # un plano seguido más largo va en varios, uno detrás de otro sin salto
CRECE_HASTA_S = 60.0         # hasta esto se alarga un rato para llenar lo que sobra
AIRE_S = 32.0                # (2871) un rato sin palabras ni baile más largo que esto se airea…
AIRE_CADA_S = 17.0           # …con otra toma de su rato más o menos cada tanto
AIRE_TOMA_S = (4.0, 6.5)     # lo que dura cada una de esas
AIRE_LEJOS_S = 1200.0        # y de no más lejos que esto en el día
AIRE_PRESTA_S = 12.0         # si nadie tiene nada libre, se meten dentro los planos cortos (hasta esto) de su lado…
AIRE_PRESTA_H = (0.0, 900.0)         # …que pasaron DESPUÉS, hasta un cuarto de hora (VISTO: la novia entrando por el pasillo en
#                              medio de su entrega ante el altar, que es de dos minutos más tarde)
RATO_S = 180.0               # dentro de una escena, lo que cuesta volver atrás: 0,4 cada 3 min, hasta 3
DRON_ESCENA_S = 8.0          # (2846) el dron, para abrir una escena: 6 a 8 s
DRON_SI_FALTA_S = 15.0       # ...y si no hay con qué llenar, hasta aquí
PUENTE_S = 15.0              # lo que la vista descarta en medio de un rato, si el juez lo da por bueno: se cruza, no se corta
TRAER_S, TRAER_LEJOS_S = 16.0, 2700.0      # y si en su escena no hay: un plano de hasta 16 s de los 45 min de alrededor
SEPARA_S = 6.0               # el trozo de otra toma de la escena que se pone entre dos partes de una con salto
TROZO_MIN_S = 3.0            # lo menos que dura un trozo que entra a llenar
NUEVA_S = 8.0                # y lo más, si es de una toma que no salía
FUERA_S = 600.0              # un plano de más de 10 min antes que algo que ya salió está fuera de su hora
SALTOS_DE_MAS = 2            # …ni más cortes a la misma toma que estos
MALO_DE_MAS_S = 15.0         # ordenar no puede costar más segundos malos que estos en un capítulo
PESA_MISMA, PESA_ANTES, PESA_DRON = 12.0, 0.15, 14.0
FIJAS = ("sincro", "habla", "en_vivo", "multicam", "rampa", "reaccion", "bloque_clave", "intro", "cortes_vivo",
         "abre_con_apoyo", "final", "heroe", "toma_final", "fiesta_ritmo")
SUELTAS = ("vel", "ini_exacto", "alargado", "estabilizar", "juez", "juez_partes", "sin_seguido", "dron_clave", "variedad",
           "relleno")        # lo que un plano deja de llevar cuando enseña otro rato


# ------------------------------------------------------------------ qué es cada toma y a qué hora pasó
ESCENA_ES = {"ramo": "ramo", "pastel": "pastel", "brindis": "brindis", "entrada a la recepción": "entrada",
             "bendición en la casa": "bendicion", "votos y anillos": "bendicion", "ceremonia": "bendicion", "lazo": "bendicion"}
ESCENA_ES.update((e, "baile") for e in ("primer baile", "vals", "baile", "hora loca", "baile sorpresa", "liga", "música en vivo"))


def clase(it):
    """Lo que se ve en la toma, según la IA: «bendicion», «entrada», «ramo», «pastel», «brindis», «baile» o «»."""
    e = ((it.get("der") or {}).get("escena") or {}).get("nombre")
    if e in ESCENA_ES:
        return ESCENA_ES[e]
    if e and it.get("momento") == "IGLESIA":         # (VISTO en la boda 62: ella entrando a la iglesia era «pastel» y el dron de la
        return "bendicion"                           # salida, «entrada») ya se sabe qué escena de la ceremonia es: no se adivina
    ia, top = it.get("ia") or {}, {}
    for x in (it.get("acciones") or {}).get("top") or ():
        if len(x) > 2:
            top[x[1]] = max(top.get(x[1], 0.0), float(x[2] or 0.0))
    dice, et = str(ia.get("escena") or "").lower(), set(ia.get("etiquetas") or ())
    if "ramo" in dice and ("lanza" in dice or "atrapa" in dice):
        return "ramo"
    if top.get("pastel", 0.0) >= 0.7 or ("pastel" in dice and top.get("bendicion", 0.0) < 0.5):
        return "pastel"
    if "brind" in dice or "brindis" in et:
        return "brindis"
    if et & {"altar", "sacerdote", "votos"} or top.get("bendicion", 0.0) >= 0.5:
        return "bendicion"
    if top.get("entrada", 0.0) >= 0.75:
        return "entrada"
    if et & {"baile", "primer_baile", "dj"} or max(top.get("baile", 0.0), top.get("vals", 0.0)) >= 0.4:
        return "baile"
    return ""


FESTIVAS = ("ramo", "pastel", "brindis", "baile")


def _dada(it):
    """La escena que ya le puso el análisis (mejora 2787, escenas_dia.py: it["der"]["escena"] = {"nombre", "n", …}), o None."""
    e = (it.get("der") or {}).get("escena")
    return "%s %s" % (e.get("n"), e.get("nombre")) if isinstance(e, dict) and e.get("n") else None


def dia(items, hora, dudosas=True):
    """{ruta: (hora de la toma en s, escena)} de los videos y el dron. hora(it): su datetime. Las tomas con el reloj bueno
    parten el día en escenas (HUECO_ESCENA_S; el pastel, aparte). A una con el reloj dudoso la hora se
    le corrige con lo que se ve: un baile no pasa en medio de una bendición ni antes de entrar a la fiesta, y nunca antes
    que la toma anterior de su cámara. Si la toma ya trae su escena (_dada), manda."""
    tomas = sorted((it for it in items if it.get("tipo") in ("video", "dron") and it.get("ruta") and it.get("hora")), key=hora)
    t0 = {it["ruta"]: hora(it).timestamp() for it in tomas}
    dura = {it["ruta"]: float(it.get("dur") or 0.0) for it in tomas}
    ratos = []                                       # [inicio, fin, [tomas de reloj bueno]]
    for it in tomas:
        if it.get("reloj") == "dudoso":
            continue
        a, b = t0[it["ruta"]], t0[it["ruta"]] + dura[it["ruta"]]
        if ratos and a - ratos[-1][1] <= HUECO_ESCENA_S:
            ratos[-1][1] = max(ratos[-1][1], b)
            ratos[-1][2].append(it)
        else:
            ratos.append([a, b, [it]])
    entradas = [t0[i["ruta"]] + dura[i["ruta"]] for _a, _b, r in ratos for i in r
                if i.get("momento") == "FIESTA" and i.get("tipo") == "video" and clase(i) == "entrada"]
    antes = {}
    for it in tomas:                                 # (2847) las de reloj dudoso
        r = it["ruta"]
        if not dudosas or it.get("reloj") != "dudoso" or it.get("momento") != "FIESTA" or clase(it) not in FESTIVAS:
            continue
        for a, b, suyas in ratos:
            serias = sum(1 for i in suyas if clase(i) in ("bendicion", "entrada"))
            if a <= t0[r] < b and 2 * serias >= len(suyas):
                t0[r] = b + 1.0
        if entradas and t0[r] < max(entradas):
            t0[r] = max(entradas) + 1.0
        cam = str(it.get("camara") or "")
        t0[r] = max(t0[r], antes.get(cam, 0.0) + 1.0)
        antes[cam] = t0[r]
    esc, n, fin, ultima = {}, 0, None, None
    for it in sorted(tomas, key=lambda i: t0[i["ruta"]]):
        r, dada, c = it["ruta"], _dada(it), clase(it)
        k = next((k for k, (a, b, _s) in enumerate(ratos) if a <= t0[r] <= b), None)
        if dada is not None:
            esc[r] = dada
        elif k is not None:
            esc[r] = "%d%s" % (k, c if c == "pastel" and it.get("momento") == "FIESTA" else "")
        else:                                        # dudosa, fuera de todo rato: con las de su clase que van seguidas
            if fin is None or ultima != c or t0[r] - fin > 2 * HUECO_ESCENA_S:
                n += 1
            esc[r], ultima, fin = "s%d" % n, c, t0[r] + dura[r]
    return {r: (t0[r], esc[r]) for r in t0}


def medir(planos, d):
    """(escenas partidas, planos fuera de su hora) de [(ruta, segundo de la toma)] de UN capítulo, en su orden: cuántas
    veces se vuelve a una escena que ya se había dejado y cuántos planos son de más de FUERA_S antes que algo que ya salió."""
    vistas, ult, partidas, fuera, tope = set(), None, 0, 0, None
    for r, s in planos:
        if r not in d:
            continue
        h, e = d[r][0] + s, d[r][1]
        if e != ult:
            partidas += e in vistas
            vistas.add(e)
            ult = e
        if tope is not None and h < tope - FUERA_S:
            fuera += 1
        tope = h if tope is None else max(tope, h)
    return partidas, fuera


# ------------------------------------------------------------------ un capítulo
class _Capitulo:
    """Los planos de un capítulo en `unidades`: listas de planos que van pegados (un rato seguido, un bloque de fotos)."""

    def __init__(self, nombre, piezas, plan, fps, g, d, pasa, justo=False):
        """justo: el material no da para llenar lo que sobre: no se quita nada, solo se junta y se ordena."""
        self.justo, self.serias = justo, None
        self.nombre, self.plan, self.fps, self.g, self.d, self.pasa = nombre, plan, float(fps), g, d, pasa
        self.piezas = piezas
        self._ks = {}

    # --- lo que se ve de una toma
    def ve(self, p):
        return self.g["_se_ve"](p, self.fps)

    def ruta(self, p):
        return (p.get("item") or {}).get("ruta")

    def h(self, p):
        """La hora del día de lo que enseña el plano, en segundos."""
        r = self.ruta(p)
        if p.get("tipo") == "foto" or r not in self.d:
            return p["orden"].timestamp() if p.get("orden") is not None else 0.0
        return self.d[r][0] + self.ve(p)[0]

    def escena(self, p):
        r = self.ruta(p)
        if r in self.d and p.get("tipo") != "foto":
            return self.d[r][1]
        h = self.h(p)
        return min(self.d.values(), key=lambda x: abs(x[0] - h), default=(0, ""))[1]

    def suelto(self, p):
        return p.get("tipo") in ("video", "dron") and p.get("item") is not None and not any(p.get(k) for k in FIJAS)

    def salta(self, a, b):
        return self.ruta(a) is not None and self.ruta(a) == self.ruta(b) and "foto" not in (a.get("tipo"), b.get("tipo")) \
            and not self.g["_de_corrido"](a, b, self.fps)

    def k(self, it):
        """Segundos de toma por segundo de línea (30 c/s en la línea de 24: 0,8)."""
        if it["ruta"] not in self._ks:
            a, b = self.ve({"tipo": it["tipo"], "item": it, "dur_f": int(100 * self.fps), "ini": 5.0})
            self._ks[it["ruta"]] = (b - a) / 100.0
        return self._ks[it["ruta"]]

    def poner(self, base, it, x, dur_f):
        """El plano `base` enseñando la toma `it` desde el segundo x, con dur_f cuadros."""
        p = {k: v for k, v in base.items() if k not in SUELTAS}
        p.update(tipo=it["tipo"], item=it, dur_f=int(dur_f), ini=5.0)
        p["ini"] = round(max(0.0, self.g["_ini_que_ensena"](p, x, self.fps)), 3)
        a, b = self.ve(p)
        p["orden"], p["hash"] = self.g["_hora"](it, a), self.plan.huella(it, (a + b) / 2.0)
        p["momento"] = self.plan.momento_en(it, (a + b) / 2.0)
        return p

    def trozos(self, base, it, x, dur_f):
        """El rato de la toma desde x, dur_f cuadros: planos de PLANO_S como mucho, uno detrás de otro sin salto."""
        n = max(1, int(-(-int(dur_f) // int(PLANO_S * self.fps))))
        res, quedan = [], int(dur_f)
        for i in range(n):
            res.append(self.poner(base, it, x, quedan // (n - i)))
            x, quedan = self.ve(res[-1])[1], quedan - res[-1]["dur_f"]
        return res

    def bien(self, p):
        a, b = self.ve(p)
        return self.pasa(p, a, b - a)

    def malo_s(self, ps):
        """Los cuadros de esos planos que el juez da por malos."""
        return sum(p["dur_f"] for p in ps if not self.bien(p))

    def orilla(self, it, dur_f):
        """Lo que la toma tiene que dar antes y después de lo que se ve (a 30 c/s en la línea de 24, el 80 % del medio)."""
        n = max(1, int(-(-int(dur_f) // int(PLANO_S * self.fps))))
        return (1.0 - self.k(it)) / 2.0 * dur_f / n / self.fps

    def cabe(self, it, x, dur_f):
        o = self.orilla(it, dur_f)
        return x >= o - 0.05 and x + dur_f / self.fps * self.k(it) + o <= float(it.get("dur") or 0.0) - 0.1

    def limpio(self, it, x, dur_f):
        return self.cabe(it, x, dur_f) and all(self.bien(p) for p in self.trozos({}, it, x, dur_f))

    def todas(self):
        return [p for u in self.unidades for p in u] + self.cola

    def libre(self, it, sin=(), propias=(), junta=False, reserva=True):
        """Los ratos buenos de la toma que nadie enseña, más lo que ya enseñaban `propias`. junta (para hacer de varias
        partes un rato seguido): cuenta también lo del final al ritmo (sus planos se corren luego: cola_en_su_sitio), lo que
        va entero si las partes ya estaban ahí, y cruza hasta PUENTE_S que la vista descarta y el juez no."""
        g, r = self.g, it["ruta"]
        fuera = [self.ve(p) for p in (self.todas() if not junta else [p for u in self.unidades for p in u] + self.quietas)
                 if self.ruta(p) == r and p.get("tipo") != "foto" and not any(p is q for q in sin)]
        fuera += list(self.antes.get(r, ()))
        entero = list(g["_reservado_de"](self.plan, it)) if reserva else []
        if not junta or not any(min(b, y) - max(a, x) > 0.5 for a, b in propias for x, y in entero):
            fuera += entero
        ls = sorted([list(x) for x in g["restar"](self.plan.utiles(it, [self.nombre]), fuera)] + [list(w) for w in propias])
        res = []
        for a, b in ls:
            if res and a <= res[-1][1] + 0.05:
                res[-1][1] = max(res[-1][1], b)
            else:
                res.append([a, b])
        if junta:
            unidos = res[:1]
            for a, b in res[1:]:
                x = unidos[-1][1]
                if a - x <= PUENTE_S and not any(min(a, v) - max(x, u) > 0.05 for u, v in fuera) and self.pasa_todo(it, x, a):
                    unidos[-1][1] = b
                else:
                    unidos.append([a, b])
            res = unidos
        return res

    def pasa_todo(self, it, a, b):
        """¿Da el juez por buenos todos los segundos de a a b, de dos en dos?"""
        n = max(1, int((b - a) // 2))
        p = {"tipo": it["tipo"], "item": it, "dur_f": int(2 * self.fps), "ini": a}
        return all(self.pasa(p, a + (b - a) * i / n, max(1.0, (b - a) / n)) for i in range(n))

    # --- los pasos
    def repasar(self, dron, dudosas, apoyos, solo_fiesta):
        """La lista nueva de planos del capítulo, o None si no cuadra el tiempo. Lo del final al ritmo no se toca."""
        ps, g = self.piezas, self.g
        fin = next((k for k, p in enumerate(ps) if p.get("fiesta_ritmo") or p.get("final") or p.get("heroe")
                    or p.get("toma_final")), len(ps))
        cuerpo, self.cola = ps[:fin], [dict(p) for p in ps[fin:]]
        self.quietas = [p for p in self.cola if not p.get("fiesta_ritmo") or p.get("final") or p.get("heroe") or p.get("vel")]
        if len(cuerpo) < 3:
            return None
        propios = {}
        for p in ps:
            if p.get("tipo") != "foto" and self.ruta(p):
                propios.setdefault(self.ruta(p), []).append(g["_fuente"](p, self.fps))
        self.antes = {r: [w for w in ws if not any(g["_es_propio"](w, *f) for f in propios.get(r, ()))]
                      for r, ws in self.plan.usados.items()}
        self.unidades = []
        for p in cuerpo:                             # lo que va pegado se mueve junto
            u = self.unidades[-1][-1] if self.unidades else None
            if u is not None and ((p.get("bloque_clave") and p.get("bloque_clave") == u.get("bloque_clave")
                                   and (p.get("tipo") == "foto" or self.escena(p) == self.escena(u)))
                                  or (p.get("rampa") and u.get("rampa")) or p.get("multicam") or p.get("reaccion")
                                  or (g["_de_corrido"](u, p, self.fps) and not self.suelto(u) and not self.suelto(p))):
                self.unidades[-1].append(p)
            else:
                self.unidades.append([p])
        self.sobra, self.quitadas, self.ajenas = 0, [], []
        if dudosas and self.nombre == "FIESTA" and not self.justo:      # (2847) lo de antes de la fiesta con la hora inventada no se cuenta en ella
            for u in list(self.unidades):
                it = u[0].get("item") or {}
                if self.quitable(u) and it.get("reloj") == "dudoso" and _dada(it) is None and clase(it) == "bendicion":
                    self.quitar(u)
                    self.ajenas.append(u)
        if dron and not self.justo:
            self.dron_corto()
        self.juntar()
        self.llenar()
        self.ordenar()
        self.sin_saltos()
        if self.sobra:                               # no hubo con qué: vuelve algo de lo que se quitó
            self.devolver()
            self.ordenar()
        self.airear()
        self.cola_en_su_sitio()
        if solo_fiesta and self.nombre == "FIESTA":
            self.cola_de_fiesta()
        self.n_apoyos = self.apoyos() if apoyos else 0
        return None if self.sobra else [p for u in self.unidades for p in u] + self.cola

    def quitable(self, u):
        return all(self.suelto(p) for p in u)

    def quitar(self, u):
        self.unidades = [x for x in self.unidades if x is not u]
        self.sobra += sum(p["dur_f"] for p in u)
        self.quitadas.append(u)

    def dron_corto(self):
        """(2846) Un plano de dron por escena, de DRON_ESCENA_S como mucho."""
        por = {}
        for u in self.unidades:
            if len(u) == 1 and u[0].get("tipo") == "dron" and self.suelto(u[0]):
                por.setdefault(self.escena(u[0]), []).append(u)
        for us in por.values():
            def vale(u):
                a, b = self.ve(u[0])
                return float(self.plan.puntaje(u[0]["item"], a, b - a))
            tope_v = max(vale(u) for u in us)        # de las buenas, la primera: abre la escena
            mejor = min((u for u in us if vale(u) >= tope_v - 0.2), key=lambda u: self.h(u[0]))
            for u in us:
                if u is not mejor:
                    self.quitar(u)
            p, tope = mejor[0], int(DRON_ESCENA_S * self.fps)
            if p["dur_f"] > tope:
                self.sobra += p["dur_f"] - tope
                mejor[0] = self.poner(p, p["item"], self.ve(p)[0], tope)

    def juntar(self):
        """Las partes de cada toma que son del mismo rato, en un plano seguido; lo que se veía dos veces, fuera."""
        por = {}
        for u in self.unidades:
            if len(u) == 1 and self.suelto(u[0]) and (self.justo or u[0].get("tipo") == "video"):
                por.setdefault(self.ruta(u[0]), []).append(u)
        for r, us in por.items():
            vivos = sorted(self.ve(p) for v in self.unidades for p in v if self.ruta(p) == r and not self.suelto(p)
                           and p.get("tipo") != "foto")
            us.sort(key=lambda u: self.ve(u[0])[0])
            grupos = [[us[0]]]
            for u in us[1:]:
                a, b = max(self.ve(q[0])[1] for q in grupos[-1]), self.ve(u[0])[0]
                if b - a <= CORRIDO_S and not any(x < b and y > a for x, y in vivos):
                    grupos[-1].append(u)
                else:
                    grupos.append([u])
            for gr in grupos:
                self.un_rato(us[0][0]["item"], gr, vivos)

    def un_rato(self, it, gr, vivos):
        """Los planos del grupo, uno detrás de otro sin salto; y pegados a lo que va en vivo de su toma, si está al lado."""
        k, mias = self.k(it), [u[0] for u in gr]
        ven = sorted(self.ve(p) for p in mias)
        tope = min([x for x, _y in vivos if x >= ven[0][0] - 0.1] or [1e9])
        base = max([y for x, y in vivos if x < ven[0][0]] or [-1.0])
        largo = sum(p["dur_f"] for p in mias)
        al_lado = tope - ven[-1][1] <= CORRIDO_S or (base >= 0.0 and ven[0][0] - base <= CORRIDO_S)
        if len(gr) == 1 and not al_lado:
            return
        ls = [(max(a, base), min(b, tope)) for a, b in self.libre(it, mias, ven, True)]
        ls = [(a, b) for a, b in ls if b - a > 1.0 and b > ven[0][0] - CORRIDO_S and a < ven[-1][1] + CORRIDO_S]
        s = largo / self.fps * k
        malos, mejor = self.malo_s(mias) + int(2 * self.fps) * (self.malo_s(mias) > 0), None
        for a, b in ls:
            if b - a < s - 0.02:
                continue
            for x in sorted({min(max(ven[0][0], a), b - s), a, b - s} | {a + 0.5 * j for j in range(int(max(0.0, b - s - a) / 0.5) + 1)},
                            key=lambda x: abs(x - ven[0][0]))[:80]:
                if not self.cabe(it, x, largo):
                    continue
                pega = abs(x + s - tope) < 0.06 or abs(x - base) < 0.06
                c = (self.malo_s(self.trozos({}, it, x, largo)),
                     (0.0 if pega or not al_lado else 1.0) + abs(x - ven[0][0]) / 600.0)
                if mejor is None or c < mejor[0]:
                    mejor = (c, x)
        if mejor is not None and mejor[0][0] <= malos:
            if len(gr) > 1 or mejor[0][1] < 1.0:
                self.cambiar(gr, self.trozos(mias[0], it, mejor[1], largo))
            return
        if len(gr) == 1:                             # pegado a lo que va en vivo y no cabe entero: lo que quepa
            ls = [(a, b) for a, b in ls if abs(a - base) < 0.06 or abs(b - tope) < 0.06]
            if not ls or max(b - a for a, b in ls) < 0.6 * s:
                return
        # no cabe de una vez: en los menos ratos buenos que alcancen, y lo que ni así cabe sobra (era lo mismo dos veces)
        fin = float(it.get("dur") or 0.0) - 0.1
        for i, (a, b) in enumerate(ls):              # sin contar con lo que la toma no da en sus puntas
            for _otra in range(3):
                o = self.orilla(it, min(largo, (b - a) / k * self.fps))
                a, b = max(a, o), min(b, fin - o)
            ls[i] = (a, b, int(max(0.0, b - a) / k * self.fps))
        ls = sorted((w for w in ls if w[2] >= TROZO_MIN_S * self.fps), key=lambda w: -w[2])[:8]

        def visto(ws):
            return sum(max(0.0, min(w[1], y) - max(w[0], x)) for w in ws for x, y in ven)
        elige = []
        for n in range(1, len(ls) + 1):
            elige = max(itertools.combinations(ls, n), key=lambda ws: (min(largo, sum(w[2] for w in ws)), visto(ws)))
            if sum(w[2] for w in elige) >= largo:
                break
        reparte, queda = [], largo
        for i, (a, b, f) in enumerate(sorted(elige, key=lambda w: w[2])):    # el más corto, entero; el largo cede
            f = min(f, queda - int(TROZO_MIN_S * self.fps) * (len(elige) - i - 1))
            if f >= TROZO_MIN_S * self.fps:
                reparte.append((a, f))
                queda -= f
        if self.justo and queda or not reparte or self.malo_s([p for a, f in reparte for p in self.trozos({}, it, a, f)]) > malos:
            if len(gr) > 2:                          # todo junto no: por partes, partiendo donde más lejos quedan
                corte = max(range(1, len(gr)), key=lambda i: self.ve(gr[i][0])[0] - self.ve(gr[i - 1][0])[1])
                self.un_rato(it, gr[:corte], vivos)
                self.un_rato(it, gr[corte:], vivos)
            return
        self.cambiar(gr, *[self.trozos(mias[0], it, a, f) for a, f in sorted(reparte)])
        self.sobra += queda

    def cambiar(self, gr, *nuevas):
        k = min(i for i, u in enumerate(self.unidades) if any(u is x for x in gr))
        delante = [u for u in self.unidades[:k] if not any(u is x for x in gr)]
        detras = [u for u in self.unidades[k:] if not any(u is x for x in gr)]
        self.unidades = delante + [list(n) for n in nuevas] + detras

    # --- llenar lo que sobra
    def llenar(self):
        """El tiempo que sobra: tomas buenas del capítulo que no salían, lo que ya sale un poco más largo, otro rato de una
        toma si su escena tiene con qué separarlo y, lo último, el dron más largo."""
        minimo = int(TROZO_MIN_S * self.fps)
        salen = {self.ruta(p) for p in self.todas()}
        suyas = sorted((v for v in self.plan.vids if v.get("tipo") == "video" and not v.get("descartar") and v["ruta"] in self.d
                        and (v.get("momento") == self.nombre or any(len(t) > 2 and t[2] == self.nombre for t in v.get("tramos") or ()))
                        and not (v.get("reloj") == "dudoso" and self.nombre == "FIESTA" and clase(v) == "bendicion")),
                       key=lambda v: self.d[v["ruta"]][0])
        for v in suyas:
            if self.sobra >= minimo and v["ruta"] not in salen:
                self.meter(self.trozo_bueno(v, self.libre(v), NUEVA_S))
        for hasta in (PLANO_S, CRECE_HASTA_S, 1.5 * CRECE_HASTA_S):
            if hasta > CRECE_HASTA_S:                # lo que se dice en una toma que no salió: mejor su imagen que algo malo
                salen = {self.ruta(p) for p in self.todas()}
                for v in suyas:
                    if self.sobra >= minimo and v["ruta"] not in salen:
                        self.meter(self.trozo_bueno(v, self.libre(v, reserva=False), 2 * NUEVA_S))
            for u in sorted(self.unidades, key=lambda u: sum(p["dur_f"] for p in u)):
                if self.sobra > 0 and u[0].get("tipo") == "video":
                    self.crecer(u, hasta)
        for v in suyas:
            for w in self.libre(v):
                if self.sobra >= minimo and w[1] - w[0] >= TROZO_MIN_S and self.hay_con_que(v):
                    self.meter(self.trozo_bueno(v, [w], PLANO_S))
        for u in self.unidades:
            if self.sobra > 0 and u[0].get("tipo") == "dron":
                self.crecer(u, DRON_SI_FALTA_S)
        for u in sorted(self.unidades, key=lambda u: sum(p["dur_f"] for p in u)):
            if self.sobra > 0 and u[0].get("tipo") == "video":
                self.crecer(u, PLANO_S, True)

    def meter(self, q):
        if q:
            self.unidades.append(q)
            self.sobra -= sum(p["dur_f"] for p in q)

    def hay_con_que(self, v):
        """¿Hay en su escena planos de otras tomas para separar otro rato de esta?"""
        suyos = [u for u in self.unidades if self.escena(u[0]) == self.d[v["ruta"]][1]]
        mias = sum(1 for u in suyos if self.ruta(u[0]) == v["ruta"])
        return len(suyos) - mias >= mias

    def trozo_bueno(self, v, ls, tope_s):
        k, mejor, minimo = self.k(v), None, int(TROZO_MIN_S * self.fps)
        for a, b in ls:
            f = min(self.sobra, int(tope_s * self.fps), int((b - a) / k * self.fps))
            if 0 < self.sobra - f < minimo and f > 2 * minimo:
                f = self.sobra - minimo
            if f < minimo:
                continue
            l = f / self.fps * k
            for j in range(int(max(0.0, b - a - l) / 0.5) + 1):
                x = a + 0.5 * j
                s = float(self.plan.puntaje(v, x, l))
                if s >= self.g["umbral_plano"](v) and (mejor is None or s > mejor[0]) and self.limpio(v, x, f):
                    mejor = (s, x, f)
        return self.trozos({}, v, mejor[1], mejor[2]) if mejor else None

    def crecer(self, u, hasta_s, como_sea=False):
        """El rato sigue (o empieza antes) dentro de lo bueno de su toma."""
        if not self.quitable(u) or any(p.get("vel") for p in u):
            return
        it, k, f0 = u[0]["item"], self.k(u[0]["item"]), sum(p["dur_f"] for p in u)
        a, b = self.ve(u[0])[0], self.ve(u[-1])[1]
        w = next((w for w in self.libre(it, u, [(a, b)], True) if w[0] <= a + 0.01 and w[1] >= b - 0.01), None)
        mas, medio = min(self.sobra, int(hasta_s * self.fps) - f0), int(self.fps // 2)
        if w is None or mas <= 0:
            return
        ya = not como_sea or self.limpio(it, a, f0)      # lo que ya se ve mal solo crece si no hay otra cosa
        while mas > 0:
            l = (f0 + mas) / self.fps * k
            x = max(min(a, w[1] - l), w[0], self.orilla(it, f0 + mas))
            if x + l <= w[1] + 0.01 and (not ya or self.limpio(it, x, f0 + mas)):
                u[:] = self.trozos(u[0], it, x, f0 + mas)
                self.sobra -= mas
                return
            mas -= medio

    def devolver(self):
        """Lo que se quitó y no se pudo llenar vuelve, lo último que se quitó primero."""
        for u in sorted(reversed(self.quitadas), key=lambda u: any(u is x for x in self.ajenas)):
            if self.sobra <= 2 * self.fps and any(u is x for x in self.ajenas):
                break
            f = sum(p["dur_f"] for p in u)
            if self.sobra < self.fps:
                break
            if f > self.sobra:
                u, f = self.trozos(u[0], u[0]["item"], self.ve(u[0])[0], self.sobra), self.sobra
            self.meter(list(u))
        for u in sorted(self.unidades, key=lambda u: -sum(p["dur_f"] for p in u)):     # lo que quede: al plano más largo
            p = u[-1]
            if self.sobra <= 0:
                return
            if self.suelto(p) and not p.get("vel"):
                q = dict(p, dur_f=p["dur_f"] + self.sobra)
                if self.g["_fuente"](q, self.fps)[1] <= float(p["item"].get("dur") or 0.0) - 0.3:
                    p["dur_f"] += self.sobra
                    self.sobra = 0

    def airear(self):
        """(23-dic, mejora 2871; VISTO en seco, ya con el juez de verdad, en el de 30 min de la boda 62: el juez descartó otras
        tomas de la misa y la 019, los novios sentados vistos de lado, sin una palabra, crecía hasta 89 segundos) Un rato largo
        que no va en vivo se corta con otras tomas de su escena o de su rato, que nadie enseñaba: la toma sigue por debajo,
        como con dos cámaras. Si ninguna tiene nada libre, con los planos cortos que iban detrás: entran en medio y la toma sigue
        donde se quedó. Nada cambia de largo. Sin con qué, se queda entera. Cuántas entraron."""
        try:
            import mejoras
            if not mejoras.activa(2871):
                return 0
        except Exception:
            return 0
        n, k_u = 0, 0
        while k_u < len(self.unidades):
            u, k_u = self.unidades[k_u], k_u + 1
            f0 = sum(p["dur_f"] for p in u)
            if f0 <= AIRE_S * self.fps or u[0].get("tipo") != "video" or not self.quitable(u) or any(p.get("vel") for p in u) \
                    or len({self.ruta(p) for p in u}) != 1 or any(p.get("cortes_vivo") for p in u):
                continue
            it, h, esc = u[0]["item"], self.h(u[0]), self.escena(u[0])
            vecinas = {self.ruta(x[j]) for x, j in ([(self.unidades[k_u - 2], -1)] if k_u >= 2 else []) + (
                [(self.unidades[k_u], 0)] if k_u < len(self.unidades) else [])}
            pide, entran = max(1, int(round(f0 / self.fps / AIRE_CADA_S)) - 1), []
            minimo, tope = (int(x * self.fps) for x in AIRE_TOMA_S)
            otras = sorted((v for v in self.plan.vids if v.get("tipo") == "video" and not v.get("descartar") and v["ruta"] in self.d
                            and v["ruta"] != it["ruta"] and (self.d[v["ruta"]][1] == esc or abs(self.d[v["ruta"]][0] - h) <= AIRE_LEJOS_S)
                            and (v.get("momento") == self.nombre or any(len(t) > 2 and t[2] == self.nombre for t in v.get("tramos") or ()))),
                           key=lambda v: (self.d[v["ruta"]][1] != esc, v["ruta"] in vecinas, abs(self.d[v["ruta"]][0] - h)))
            otras = [v for v in otras if self.d[v["ruta"]][0] >= h - 60.0]        # (y nada de antes: el día no vuelve atrás)
            for vuelta in (0, 1):                    # una de cada toma; si faltan, otra más de las que tengan
                for v in otras:
                    if len(entran) >= pide:
                        break
                    ks, mejor = self.k(v), None
                    puestas = [self.ve(q) for q in entran if self.ruta(q) == v["ruta"]]
                    if len(puestas) != vuelta:
                        continue
                    for a, b in self.g["restar"](self.libre(v), [(x - 8.0, y + 8.0) for x, y in puestas]):
                        f = min(tope, int((b - a) / ks * self.fps))
                        if f < minimo:
                            continue
                        l = f / self.fps * ks
                        for j in range(int(max(0.0, b - a - l) / 0.5) + 1):
                            x = a + 0.5 * j
                            s = float(self.plan.puntaje(v, x, l))
                            if s >= self.g["umbral_plano"](v) and (mejor is None or s > mejor[0]) and self.limpio(v, x, f):
                                mejor = (s, x, f)
                    if mejor:
                        entran.append(self.poner({}, v, mejor[1], mejor[2]))
            metidas, prestadas, i0 = [[q] for q in entran], [], k_u - 1
            for j in sorted((j for j in range(max(0, i0 - 4), min(len(self.unidades), i0 + 5)) if j != i0), key=lambda j: abs(j - i0)):
                w = self.unidades[j]
                if len(metidas) >= pide:
                    break
                if not self.quitable(w) or any(p.get("vel") or p.get("cortes_vivo") or p.get("tipo") != "video" for p in w) \
                        or self.ruta(w[0]) == it["ruta"] \
                        or sum(p["dur_f"] for p in w) > AIRE_PRESTA_S * self.fps or self.ruta(w[0]) in {self.ruta(m[0]) for m in metidas} \
                        or not AIRE_PRESTA_H[0] <= self.h(w[0]) - h <= AIRE_PRESTA_H[1]:
                    continue
                quedan = [y for y in self.unidades if y is not w and not any(y is z for z in prestadas)]
                m = next(i for i, y in enumerate(quedan) if y is u)
                if any(self.salta(quedan[i][-1], quedan[i + 1][0]) for i in range(max(0, m - 5), min(len(quedan) - 1, m + 5))):
                    continue                         # al sacarlo quedarían juntos dos trozos de una misma toma
                prestadas.append(w)
                metidas.append(w)
            if not metidas:
                continue
            metidas.sort(key=lambda w: self.h(w[0]))
            solo, x, kt, nuevas = f0 - sum(q["dur_f"] for q in entran), self.ve(u[0])[0], self.k(it), []
            for i, w in enumerate(metidas + [None]):
                f = solo // (len(metidas) + 1 - i)
                nuevas.append(self.trozos(u[0], it, x, f))
                solo, x = solo - f, x + f / self.fps * kt
                if w is not None:
                    nuevas.append(list(w))
                    if not any(w is z for z in prestadas):       # la nueva tapa ese rato; la prestada, no: sigue donde iba
                        x += w[0]["dur_f"] / self.fps * kt
            if sum(p["dur_f"] for w in nuevas for p in w) != f0 + sum(p["dur_f"] for w in prestadas for p in w):
                continue
            self.unidades = [y for y in self.unidades if not any(y is z for z in prestadas)]
            i0 = next(i for i, y in enumerate(self.unidades) if y is u)
            self.unidades[i0:i0 + 1] = nuevas
            k_u, n = i0 + len(nuevas), n + len(metidas)
        self.n_aire = n
        return n

    def apoyos(self):
        """(2848; VISTO: la entrega de la novia y el pasillo, encima de los votos) Lo que se pone encima de un momento en vivo
        es de SU escena y de ese rato: si no, otra toma que sí lo sea; si no hay y debajo se ve bien, nada. Cuántos cambió."""
        n = 0
        for i, u in enumerate(self.unidades):
            for m, p in enumerate(u):
                cs, quedan = p.get("cortes_vivo") or [], []
                for off, q in cs:
                    r = self.ruta(q)
                    if not p.get("en_vivo") or q.get("tipo") != "video" or r not in self.d or q["item"] is p["item"] \
                            or q.get("acercado_vivo") or q.get("multicam"):
                        quedan.append((off, q))
                        continue
                    h, l = self.h(p) + off / self.fps, q["dur_f"] / self.fps
                    if self.d[r][1] == self.escena(p) and abs(self.h(q) - h) <= APOYO_LEJOS_S:
                        quedan.append((off, q))
                        continue
                    nueva = None
                    for v in sorted((v for v in self.plan.vids if v.get("tipo") == "video" and not v.get("descartar")
                                     and v["ruta"] in self.d and v is not p["item"] and self.d[v["ruta"]][1] == self.escena(p)
                                     and v.get("horizontal", True)), key=lambda v: abs(self.d[v["ruta"]][0] - h)):
                        s = l * self.k(v)
                        xs = [a + 0.5 * j for a, b in self.libre(v) for j in range(int(max(0.0, b - a - s) / 0.5) + 1) if b - a >= s
                              and abs(self.d[v["ruta"]][0] + a + 0.5 * j - h) <= APOYO_LEJOS_S]
                        xs = [x for x in xs if self.limpio(v, x, q["dur_f"])]
                        if xs:
                            nueva = self.poner(q, v, max(xs, key=lambda x: float(self.plan.puntaje(v, x, s))), q["dur_f"])
                            self.antes.setdefault(v["ruta"], []).append(self.ve(nueva))
                            break
                    a = self.ve(p)[0] + off / self.fps
                    if nueva is None and not self.pasa_todo(p["item"], a, a + l):
                        quedan.append((off, q))      # tapa algo malo y no hay otra cosa
                        continue
                    n += 1
                    if nueva is not None:
                        quedan.append((off, nueva))
                if len(quedan) != len(cs) or any(x is not y for x, y in zip(quedan, cs)):
                    u[m] = dict(p, cortes_vivo=quedan)
        return n

    def seria(self, p):
        """¿Enseña el plano una bendición o la ceremonia, o es de una escena en la que casi todo lo es (los invitados que miran)?"""
        def suya(it):
            return clase(it) == "bendicion" and "baile" not in ((it.get("ia") or {}).get("etiquetas") or ())
        if p.get("tipo") not in ("video", "dron") or not p.get("item"):
            return False
        if self.serias is None:
            por = {}
            for v in self.plan.vids:
                if v["ruta"] in self.d:
                    por.setdefault(self.d[v["ruta"]][1], []).append(suya(v))
            self.serias = {e for e, s in por.items() if 2 * sum(s) >= len(s)}
        return suya(p["item"]) or (self.escena(p) in self.serias and clase(p["item"]) not in FESTIVAS)

    def cola_de_fiesta(self):
        """(2849) En el final, solo fiesta: el plano que enseñe una bendición pasa a otra toma de baile, brindis, ramo o
        pastel que no salga pegada."""
        for i, p in enumerate(self.cola):
            if any(p is q for q in self.quietas) or not self.seria(p):
                continue
            lado = {self.ruta(self.cola[j]) for j in (i - 1, i + 1) if 0 <= j < len(self.cola)}
            veces = [self.ruta(q) for q in self.cola]
            for v in sorted((v for v in self.plan.vids if v.get("tipo") == "video" and v.get("momento") == "FIESTA" and not v.get("descartar")
                             and clase(v) in FESTIVAS and v["ruta"] not in lado and v["ruta"] in self.d), key=lambda v: veces.count(v["ruta"])):
                l = p["dur_f"] / self.fps * self.k(v)
                xs = [a + 0.5 * j for a, b in self.libre(v) for j in range(int(max(0.0, b - a - l) / 0.5) + 1) if b - a >= l]
                xs = [x for x in xs if self.limpio(v, x, p["dur_f"])]
                if xs:
                    self.cola[i] = self.poner(p, v, max(xs, key=lambda x: float(self.plan.puntaje(v, x, l))), p["dur_f"])
                    break

    def cola_en_su_sitio(self):
        """El plano del final al ritmo que quedaría enseñando lo que ya sale en un rato seguido, a otra parte buena de su toma."""
        for i, p in enumerate(self.cola):
            if any(p is q for q in self.quietas) or p.get("tipo") != "video":
                continue
            (a, b), it = self.ve(p), p["item"]
            if not any(min(b, y) - max(a, x) > 0.3 for x, y in (self.ve(q) for u in self.unidades for q in u if q.get("item") is it)):
                continue
            xs = [u0 + 0.5 * j for u0, u1 in self.libre(it, [p]) for j in range(int(max(0.0, u1 - u0 - (b - a)) / 0.5) + 1)
                  if u1 - u0 >= b - a]
            for x in sorted(xs, key=lambda x: -float(self.plan.puntaje(it, x, b - a))):
                q = dict(self.poner(p, it, x, p["dur_f"]))
                if self.bien(q):
                    self.cola[i] = q
                    break

    # --- el orden
    def ordenar(self):
        """Las escenas por su hora; dentro de cada una, por la hora de cada plano, y si dos partes de una toma quedarían
        seguidas con salto, algo de esa misma escena en medio."""
        por = {}
        for u in self.unidades:
            por.setdefault(self.escena(u[0]), []).append(u)
        orden, previa = [], None
        for us in sorted(por.values(), key=lambda us: min(self.h(u[0]) for u in us)):
            us.sort(key=lambda u: self.h(u[0]))
            nn = ([previa] if previa else []) + us
            n0, n = len(nn) - len(us), len(nn)
            if len(us) > 1:
                hs = [self.h(u[0]) for u in nn]

                def atras(i, j):                     # j sale después de i siendo de antes
                    return min(3.0, 0.4 * (hs[i] - hs[j]) / RATO_S) * (5.0 if nn[i][0].get("en_vivo") and nn[j][0].get("en_vivo") else 1.0) \
                        if hs[i] - hs[j] > 5.0 else 0.0
                # el dron nunca parte una toma en dos: cuesta más que el salto
                cuantas = {}
                for u in us:
                    cuantas[self.ruta(u[0])] = cuantas.get(self.ruta(u[0]), 0) + 1
                w = [[0.0 if i == j else PESA_MISMA * self.salta(nn[i][-1], nn[j][0]) + atras(i, j)
                      + (PESA_DRON if i >= n0 and nn[j][0].get("tipo") == "dron" and cuantas.get(self.ruta(nn[i][-1]), 0) > 1
                         else 0.0) for j in range(n)] for i in range(n)]
                v = [[0.0 if i == j else PESA_ANTES * atras(i, j) + (1.0 if hs[i] - hs[j] > 5.0 and self.ruta(nn[i][0]) == self.ruta(nn[j][0])
                                                                     else 0.0) for j in range(n)] for i in range(n)]
                if n - n0 <= 6:                      # pocas: todos los órdenes
                    def cuesta(o):
                        o = list(range(n0)) + list(o)
                        return sum(w[x][y] for x, y in zip(o, o[1:])) + sum(v[x][y] for i, x in enumerate(o) for y in o[i + 1:])
                    us = [nn[i] for i in min(itertools.permutations(range(n0, n)), key=cuesta)]
                else:
                    us = [nn[i] for i in self.g["_mejor_orden"](w, [list(range(n))], n0, v)[1] if i >= n0]
            orden += us
            previa = us[-1]
        self.unidades = orden

    def sin_saltos(self):
        """Lo que aun así salta dentro de la misma toma: la parte más corta sale si lo demás puede cubrirla."""
        dejar = []
        for _vuelta in range(40):
            par = next(((x, y) for x, y in zip(self.unidades, self.unidades[1:]) if self.salta(x[-1], y[0])
                        and not any(y is q for q in dejar)), None)
            if par is None:
                return
            if not (self.quitable(par[0]) or self.quitable(par[1])):     # los dos en vivo: solo se pueden separar
                if not (self.partir_otra(*par) or self.traer_otra(*par)):
                    dejar.append(par[1])
                continue
            u = min((q for q in par if self.quitable(q)), key=lambda q: sum(p["dur_f"] for p in q))
            guardado, sobra, quitadas = [(q, list(q)) for q in self.unidades], self.sobra, list(self.quitadas)
            self.quitar(u)
            self.quitadas = quitadas
            r = self.ruta(u[0])
            guard_antes = list(self.antes.get(r, ()))        # que no vuelva a entrar el mismo trozo
            self.antes.setdefault(r, []).append(self.ve(u[0]))
            self.llenar()
            self.antes[r] = guard_antes
            if self.sobra > sobra:
                for q, planos in guardado:
                    q[:] = planos
                self.unidades, self.sobra = [q for q, _p in guardado], sobra
                if not (self.partir_otra(*par) or self.traer_otra(*par)):
                    dejar.append(par[1])
                continue
            self.ordenar()


    def traer_otra(self, x, y):
        """Lo último: entre x e y, un plano corto del capítulo que pasó cerca, aunque sea de otra escena. True si había."""
        cand = []
        for k, q in enumerate(self.unidades):
            if q is x or q is y or len(q) != 1 or self.ruta(q[0]) == self.ruta(x[0]) or sum(p["dur_f"] for p in q) > TRAER_S * self.fps \
                    or not (self.quitable(q) or q[0].get("tipo") == "foto" and not q[0].get("bloque_clave")):
                continue
            lejos = abs(self.h(q[0]) - self.h(y[0]))
            if lejos <= TRAER_LEJOS_S and not (0 < k < len(self.unidades) - 1
                                               and self.salta(self.unidades[k - 1][-1], self.unidades[k + 1][0])):
                cand.append((lejos, k))
        if not cand:
            return False
        q = self.unidades.pop(min(cand)[1])
        self.unidades.insert(next(k for k, u in enumerate(self.unidades) if u is y), q)
        return True

    def partir_otra(self, x, y):
        """Entre x e y, de la misma toma y con salto, el final de un rato largo de OTRA toma de su escena: el rato sigue
        entero y sin salto, solo que su última parte se ve más tarde. True si había."""
        parte, r, e = int(SEPARA_S * self.fps), self.ruta(x[0]), self.escena(x[0])
        cand = []
        for k, q in enumerate(self.unidades):
            f = sum(p["dur_f"] for p in q)
            if q is x or q is y or not self.quitable(q) or q[0].get("tipo") != "video" or any(p.get("vel") for p in q) \
                    or self.ruta(q[0]) == r or self.escena(q[0]) != e or f < 2 * parte:
                continue
            cand.append((-(f // parte), abs(self.h(q[-1]) - self.h(y[0])), k))
        if not cand:
            return False
        q = self.unidades[min(cand)[2]]
        f, it, a = sum(p["dur_f"] for p in q), q[0]["item"], self.ve(q[0])[0]
        q[:] = self.trozos(q[0], it, a, f - parte)
        i = next(k for k, u in enumerate(self.unidades) if u is y)
        self.unidades.insert(i, [self.poner(q[0], it, self.ve(q[-1])[1], parte)])
        return True


# ------------------------------------------------------------------ el video
def _planos(ps, fps, g):
    return [((p.get("item") or {}).get("ruta"), g["_se_ve"](p, fps)[0]) for p in ps if p.get("tipo") != "foto" and p.get("item")
            and not (p.get("fiesta_ritmo") or p.get("final") or p.get("heroe"))]


def _saltos(ps, fps, g):
    return sum(1 for a, b in zip(ps, ps[1:]) if a.get("tipo") != "foto" and b.get("tipo") != "foto"
               and (a.get("item") or {}).get("ruta") == (b.get("item") or {}).get("ruta") and not g["_de_corrido"](a, b, fps))


def _al_golpe(ps, nombre, z0, ver, fps, g, golpes, compases):
    """Los cortes que se movieron, a su golpe de la canción; lo que iba seguido sigue sin salto, y el final de la fiesta
    empieza en un corte, si hay uno a menos de 3 s."""
    seguidos = [g["_de_corrido"](a, b, fps) for a, b in zip(ps, ps[1:])]

    def coser():
        for a, b, si in list(zip(ps, ps[1:], seguidos)):
            if not si or g["_de_corrido"](a, b, fps):
                continue
            (a0, a1), b0 = g["_se_ve"](a, fps), g["_se_ve"](b, fps)[0]
            p, x = (b, a1) if not b.get("en_vivo") else (a, b0 - (a1 - a0))
            if p.get("en_vivo") or x < 0.0 or x + (g["_se_ve"](p, fps)[1] - g["_se_ve"](p, fps)[0]) > float(p["item"].get("dur") or 0.0) - 0.1:
                continue
            p["ini"] = round(max(0.0, g["_ini_que_ensena"](p, x, fps)), 3)
            p["orden"] = g["_hora"](p["item"], g["_se_ve"](p, fps)[0])
    fiesta_f, pos, cerca = ver.get("fiesta_f"), z0, None
    g["al_ritmo"](ps, z0, z0 + sum(p["dur_f"] for p in ps), golpes, fps, g["pelicula_corte"](ver, nombre)[0], compases)
    for k, p in enumerate(ps[:-1]):
        pos += p["dur_f"]
        if fiesta_f and abs(pos - fiesta_f) < 3 * fps and (cerca is None or abs(pos - fiesta_f) < abs(cerca[1] - fiesta_f)):
            cerca = k, pos
    if cerca and cerca[1] != fiesta_f:
        g["_mover_corte"](ps, cerca[0], int(fiesta_f) - cerca[1], fps)
    coser()


# ------------------------------------------------------------------ el resumen del principio
ADENTRO = ("ceremonia", "votos y anillos", "lazo", "firma", "entrada a la iglesia")
GENTE_ETIQUETAS = ("novia", "novio", "pareja", "festejada", "quinceañera", "cortejo", "damas", "familia", "niños", "invitados",
                   "grupo", "padres", "gente")
JUNTAS_S = 1200.0                # para no pegar dos planos casi iguales, uno se adelanta a otro de hasta estos segundos antes


def llegada_a_la_iglesia(items, hora):
    """La hora en que empiezan a entrar a la iglesia (s), por las tomas con el reloj bueno; None si no se grabó."""
    hs = [hora(it).timestamp() for it in items if it.get("tipo") == "video" and it.get("hora") and it.get("reloj") != "dudoso"
          and ((it.get("der") or {}).get("escena") or {}).get("nombre") == "entrada a la iglesia"]
    return min(hs) if hs else None


def solo_el_lugar(it):
    """(24-dic, mejora 2892; VISTO en Horizontal 2 y en el resumen del de 30 min de la boda 62: la fachada desde el aire después
    de que ella ya iba por el pasillo) ¿Una aérea de la iglesia grabada con todos adentro, donde no se ve a nadie? No cuenta lo
    que pasó a esa hora: dice dónde es, y va antes de entrar."""
    if it.get("tipo") != "dron" or it.get("momento") != "IGLESIA":
        return False
    ets = [str(e).lower() for e in (it.get("ia") or {}).get("etiquetas") or []]
    return bool(ets) and not any(e in GENTE_ETIQUETAS for e in ets) \
        and ((it.get("der") or {}).get("escena") or {}).get("nombre") in ADENTRO


def adelanto(zonas, plan, fps, g, golpes=None, compases=()):
    """(24-dic, mejora 2892; VISTO en el de 30 min de la boda 62: la salida de la iglesia en medio de la bendición de la casa, el
    ramo partiendo el primer baile y el brindis en medio del ramo; lo que el juez y los recambios iban poniendo caía donde había
    sitio) El resumen del principio de los largos, también a su hora: cada plano con su largo, dos casi iguales nunca seguidos y
    los cortes otra vez a los golpes de la canción. Devuelve cuántos cambiaron de sitio."""
    import mejoras
    import pocas_veces
    nombre, z0, _z1, ps = next((z for z in zonas if z[0] == "APERTURA"), (None, 0, 0, ()))
    if nombre is None or len(ps) < 4 or any(p.get("en_vivo") or p.get("cortes_vivo") or not p.get("item") for p in ps):
        return 0
    d, hora = dia(plan.vids, g["_hora"], mejoras.activa(2847)), g["_hora"]
    entran = llegada_a_la_iglesia(plan.vids, hora)

    def cuando(p):
        it = p["item"]
        m = p.get("momento") or it.get("momento")
        k = g["ZONAS"].index(m) if m in g["ZONAS"] else len(g["ZONAS"])
        if entran is not None and solo_el_lugar(it):
            return k, entran - 1.0
        if it.get("ruta") in d:
            return k, d[it["ruta"]][0] + float(p.get("ini") or 0.0)
        return k, (hora(it).timestamp() if it.get("hora") else 0.0)
    if any(cuando(p)[1] <= 0.0 for p in ps):         # alguno sin hora: no se adivina
        return 0
    antes, juntos = [(id(p), p["dur_f"]) for p in ps], []
    for p in ps:                                     # lo que va de corrido no se separa
        if juntos and g["_de_corrido"](juntos[-1][-1], p, fps):
            juntos[-1].append(p)
        else:
            juntos.append([p])
    quedan = sorted(juntos, key=lambda u: cuando(u[0]))
    orden = [quedan.pop(0)]
    while quedan:
        (k0, h0), ult = cuando(quedan[0][0]), orden[-1][-1]
        otras = [i for i, u in enumerate(quedan[:4]) if cuando(u[0])[0] == k0 and not plan._parecidas(ult, u[0])]
        k = next((i for i in otras if cuando(quedan[i][0])[1] - h0 <= JUNTAS_S), 0)
        if k == 0 and quedan[0][0]["item"].get("ruta") == ult["item"].get("ruta"):
            # la misma toma dos veces seguidas es un salto: antes una de más tarde o, si no hay, ésta un plano más atrás
            if otras:
                k = otras[0]
            elif len(orden) > 1 and not any(plan._parecidas(u[0], quedan[0][0]) for u in orden[-3:-1]):
                orden.insert(len(orden) - 2, quedan.pop(0))
                continue
        orden.append(quedan.pop(k))
    nuevo = [p for u in orden for p in u]
    n = sum(1 for (i, _l), p in zip(antes, nuevo) if i != id(p))
    if n:
        ps[:] = nuevo
        pocas_veces._al_golpe(ps, antes, z0, g, golpes, fps, 1.0, compases)
        g["_usos_al_dia"](zonas, plan, fps)
    return n


def repasar(ver, zonas, plan, fps, g, golpes=None, compases=()):
    """Pone cada capítulo del video largo en orden (ver arriba). Cambia `zonas` en su sitio y devuelve lo que hay que decir."""
    import mejoras
    dice, memo = [], {}
    g["_usos_al_dia"](zonas, plan, fps)
    d, pasa = dia(plan.vids, g["_hora"], mejoras.activa(2847)), g["_pasa_el_juez"](plan)

    def limpio(p, a, l):
        c = (p["item"]["ruta"], round(a, 2), round(l, 2))
        if c not in memo:
            memo[c] = bool(pasa(p, a, l))
        return memo[c]
    for nombre, z0, z1, ps in zonas:
        if nombre not in g["ZONAS"] or len(ps) < 4:
            continue
        antes, sal0, malo0 = medir(_planos(ps, fps, g), d), _saltos(ps, fps, g), None
        cap = nuevo = None
        for justo in (False, True):
            c = _Capitulo(nombre, list(ps), plan, fps, g, d, limpio, justo)
            n = c.repasar(*(mejoras.activa(m) for m in (2846, 2847, 2848, 2849)))
            if n is None or sum(p["dur_f"] for p in n) != sum(p["dur_f"] for p in ps):
                continue
            malo0 = c.malo_s([p for p in ps if p.get("tipo") == "video"]) if malo0 is None else malo0
            ahora, sal1 = medir(_planos(n, fps, g), d), _saltos(n, fps, g)
            if sum(ahora) <= sum(antes) and sal1 <= sal0 + SALTOS_DE_MAS \
                    and c.malo_s([p for p in n if p.get("tipo") == "video"]) <= malo0 + MALO_DE_MAS_S * fps:
                cap, nuevo = c, n
                break
        if nuevo is None:
            dice.append("%s: las escenas, como estaban (con este material no quedaban mejor)." % nombre)
            continue
        if [id(p) for p in nuevo] == [id(p) for p in ps]:
            continue
        for p in ps:                                 # los usos de antes, fuera, y los de ahora
            if p.get("tipo") != "foto" and (p.get("item") or {}).get("ruta"):
                us, f = plan.usados.setdefault(p["item"]["ruta"], []), g["_fuente"](p, fps)
                j = next((j for j, w in enumerate(us) if g["_es_propio"](w, *f)), None)
                if j is not None:
                    us.pop(j)
        dron0, dron1 = (sum(p["dur_f"] for p in x if p.get("tipo") == "dron") / float(fps) for x in (ps, nuevo))
        cuerpo = nuevo[:len(nuevo) - len(cap.cola)]
        _al_golpe(cuerpo, nombre, z0, ver, fps, g, golpes, compases)
        marcas = {(p.get("item") or {}).get("ruta"): p["juez"] for p in ps if p.get("juez")}
        ps[:] = cuerpo + cap.cola
        for p in ps:                                 # lo que el juez dejó marcado sigue marcado si se sigue viendo mal
            r = (p.get("item") or {}).get("ruta")
            if r in marcas and not p.get("juez") and cap.suelto(p) and not cap.bien(p):
                p["juez"] = marcas[r]
        for p in ps:
            if p.get("tipo") != "foto" and (p.get("item") or {}).get("ruta"):
                plan.usados.setdefault(p["item"]["ruta"], []).append(g["_fuente"](p, fps))
        if sum(antes) or cap.n_apoyos or getattr(cap, "n_aire", 0) or abs(dron0 - dron1) >= 1:
            dice.append("%s: cada escena entera y a su hora: escenas partidas %d -> %d, planos fuera de su hora %d -> %d%s." % (
                nombre, antes[0], ahora[0], antes[1], ahora[1],
                (", dron %.0f -> %.0f s" % (dron0, dron1) if abs(dron0 - dron1) >= 1 else "")
                + (", %d tomas de apoyo de otra escena cambiadas" % cap.n_apoyos if cap.n_apoyos else "")
                + (", %d tomas más dentro de los ratos largos sin palabras" % cap.n_aire if getattr(cap, "n_aire", 0) else "")))
    g["_usos_al_dia"](zonas, plan, fps)
    return dice

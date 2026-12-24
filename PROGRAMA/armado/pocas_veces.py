# -*- coding: utf-8 -*-
"""(23-dic, mejora 2782) En los videos largos (15, 30 y 45 min y la película), cada toma sale POCAS VECES y de corrido.

VISTO en el de 30 min que recibió la persona (boda 62): el maquillaje entero era la 019 diez veces seguidas —los mismos 8
segundos— con 60 s buenos de otras 16 tomas sin salir en ninguna parte; la 089 y la 072, diez veces cada una. Dos causas: a
los huecos de 8 s solo les valía una toma con 8 s buenos de corrido (las que tienen 4 o 6 no entraban nunca), y lo que
faltaba se llenaba con muchos trozos cortos de las tomas largas en vez de con uno largo.

Con el capítulo ya elegido y antes de llevar los cortes a la música, el plano que repite lo ya visto, o que es de una toma
que ya salió TOPE veces, deja su sitio y ese tiempo se llena, por este orden, con: 1) lo que sigue en otro plano de su misma
toma (dos trozos se vuelven uno), 2) tomas buenas que aún no salen o salen una vez, en trozos de lo que cada una da, 3) lo que
sigue en los demás planos del capítulo. La duración no cambia. Lo que va en vivo, el final y lo protegido no se tocan."""


TOPE = 3                      # veces que sale una toma, contando lo que va en vivo y lo que tapa por encima (sin el resumen)
MIN_S = {"15min": 2.5, "pelicula": 2.5}     # lo menos que dura un trozo nuevo (los demás, 3 s)
MIN_LARGO_S = 3.0
PLANO_S = {"15min": 18.0, "pelicula": 18.0}      # hasta cuánto crece un plano (los demás, 30 s)...
PLANO_LARGO_S = 30.0
PLANO_JUNTO_X = 1.5           # ...y juntando dos trozos de la misma toma, o si no queda otra, hasta esto más
DRON_S = 15.0                 # una vista aérea no crece más que esto (en el de 45 min, un tercio más)
MARCAS = {"juez", "juez_cambio", "sin_reservado", "_sin_relleno"}     # apuntes de los repasos: el plano es normal
DE_SU_HORA_S = 2400.0         # lo que cambia de sitio o entra al final no viene de más lejos en el día
MAX_SUELTO = 3                # desde aquí deja su sitio a las que aún no salen
RESUMEN_S = 4.5               # en el resumen del principio, un plano no dura más que esto
DRON_PARTE = 0.25             # ni entran más si ya llenan esta parte del capítulo
RITMO_S = 8.0                 # un plano del final al ritmo tampoco
REPITE = 0.25                 # un plano que enseña esta parte de lo ya visto, repite
BORDE_S = 0.35                # el corte aún se corre al golpe: no se apura la punta de lo bueno
SEPARA_S = 0.5


def _ruta(p):
    return ((p.get("item") or {}).get("ruta") or "") if p.get("tipo") != "foto" else ""


class Capitulo:
    def __init__(self, piezas, nombre, antes, plan, fps, g, pasa=None):
        self.ps, self.nombre, self.plan, self.fps, self.g = piezas, nombre, plan, float(fps), g
        suf = getattr(plan, "sufijo", "")
        self.mn, self.mx = MIN_S.get(suf, MIN_LARGO_S), PLANO_S.get(suf, PLANO_LARGO_S)
        self.dron_s = DRON_S * (4.0 / 3.0 if suf == "45min" else 1.0)
        self.pasa = pasa
        self.antes = {}                          # lo que ya salió en los capítulos de antes (el resumen, no)
        for n, _a, _b, ps in antes:
            if n != "APERTURA":
                self._suma(self.antes, ps)
        self.nuevas, self.memo = 0, {}
        self.adelanto = False                    # el resumen del principio puede asomar lo que luego va entero
        self.sencillo = False                    # vale también una toma sencilla, si el juez no le ve nada malo

    # ---- cuentas
    def _tramo(self, p):
        a = float(p.get("ini") or 0.0)
        return a, a + p["dur_f"] / self.fps * float(p.get("vel") or 1.0)

    def _suma(self, en, ps):
        for p in ps:
            for q in [p] + [c for _o, c in p.get("cortes_vivo") or []]:
                if _ruta(q):
                    en.setdefault(_ruta(q), []).append((self._tramo(q), q))

    def usos(self):
        u = {r: list(x) for r, x in self.antes.items()}
        self._suma(u, self.ps)
        return u

    @staticmethod
    def veces(tramos):
        """Cuántas veces se ve: dos trozos que siguen de corrido son uno."""
        n, fines = 0, []
        for (a, b), _p in tramos:
            n += not any(abs(a - f) <= 0.15 for f in fines)
            fines.append(b)
        return n

    def suelto(self, p):
        g = self.g
        return p.get("tipo") in ("video", "dron") and bool(_ruta(p)) and not p.get("en_vivo") and not p.get("vel") \
            and not g["Planificador"]._protegida(p) and not set(p) - g["PIEZA_MOVIBLE"] - g["MISMA_TOMA_SUELTA"] - MARCAS

    def repite(self, p, u):
        """Qué parte de lo que enseña el plano sale también en otro sitio."""
        a, b = self._tramo(p)
        otros = [t for t, q in u.get(_ruta(p), ()) if q is not p]
        return 1.0 - sum(y - x for x, y in self.g["restar"]([(a, b)], otros)) / max(1e-6, b - a)

    # ---- lo bueno que queda
    def buenos(self, v):
        if v["ruta"] not in self.memo:
            u = self.plan.utiles(v, [self.nombre])
            if v.get("tipo") == "video" and getattr(self.plan, "reservar", False) and not self.adelanto:
                u = self.g["restar"](u, self.plan.reservado(v))
            self.memo[v["ruta"]] = u
        return self.memo[v["ruta"]]

    def lo_que_vale(self, v):
        """[(a, b)] de la toma que un plano puede enseñar (vale), de MIN_LARGO_S en MIN_LARGO_S."""
        out = []
        for a, b in self.buenos(v):
            x = a
            while x + MIN_LARGO_S <= b + 1e-6:
                y = b if b - x < 2 * MIN_LARGO_S else x + MIN_LARGO_S
                if self.vale(v, x, y - x):
                    if out and x - out[-1][1] < 0.01:
                        out[-1] = (out[-1][0], y)
                    else:
                        out.append((x, y))
                x = y
        return out

    def libre(self, v, u, sin=None):
        quita = [(a - SEPARA_S, b + SEPARA_S) for (a, b), q in u.get(v["ruta"], ()) if q is not sin]
        return self.g["restar"](self.buenos(v), quita)

    def vale(self, v, a, l, p=None):
        if self.plan.puntaje(v, a, l) < (0.0 if self.sencillo else self.g["umbral_plano"](v)) or self.g["_toca_malo"](self.plan, v, a, l, 0.2):
            return False
        return self.pasa is None or self.pasa(dict(p or {}, item=v, tipo=v.get("tipo")), a, l)

    def tope_s(self, p, junto=False):
        v = p["item"]
        t = self.mx * (PLANO_JUNTO_X if junto else 1.0)
        if p.get("fiesta_ritmo"):
            return min(t, RITMO_S)
        if v.get("tipo") == "dron":
            return min(t, self.dron_s * (PLANO_JUNTO_X if junto else 1.0))
        return min(t, float(self.g["ALARGAR_MUDA_S"])) if self.g["toma_muda"](v) else t

    def crece(self, p, df, u, junto=False, menos=False):
        """(cuadros que gana, inicio nuevo) si el plano sigue en su toma hasta df cuadros más; menos: vale una parte."""
        v, (a, b) = p["item"], self._tramo(p)
        df = min(df, int(self.tope_s(p, junto) * self.fps) - p["dur_f"])
        if df < (int(1.0 * self.fps) if menos else 1):
            return 0, a
        hueco = next(((x, y) for x, y in self.libre(v, u, p) if x <= a + 0.3 and b - 0.3 <= y), None)
        if hueco is None:
            return 0, a
        x0, y0 = min(a, hueco[0] + BORDE_S), max(b, hueco[1] - BORDE_S)
        cabe = int((y0 - x0) * self.fps) - p["dur_f"]
        if cabe < (int(1.0 * self.fps) if menos else df):
            return 0, a
        df = min(df, cabe)
        for parte in (1.0, 0.7, 0.4) if menos else (1.0,):
            d = int(df * parte)
            l = (p["dur_f"] + d) / self.fps
            for x in sorted({min(max(x0, a), y0 - l), x0, y0 - l, max(x0, b - l)}, key=lambda x: abs(x - a)):
                if x >= x0 - 1e-6 and x + l <= y0 + 1e-6 and self.vale(v, x, l, p):
                    if d >= int(8 * self.fps) and self.g["_mejora"](2764) and l > self.g["EN_VIVO_QUIETA_MAX_S"] \
                            and self.plan._no_cambia(v, x, l):
                        return 0, a              # quieta y callada: no se alarga (2764)
                    return d, x
        return 0, a

    def estira(self, p, d, x):
        g = self.g
        l = (p["dur_f"] + d) / self.fps
        g["_mover_uso"](self.plan, p, x, x + l, self.fps)
        p["ini"], p["dur_f"], p["alargado"] = x, p["dur_f"] + d, True
        p["orden"], p["hash"] = g["_hora"](p["item"], x), self.plan.huella(p["item"], x + l / 2.0)

    # ---- sitio en el capítulo
    def pegado(self, i, r):
        """¿Un plano de la toma r puesto en el sitio i tocaría otro de su toma?"""
        return any(0 <= k < len(self.ps) and _ruta(self.ps[k]) == r for k in (i - 1, i))

    def sitio(self, q):
        """Dónde va por su hora, sin tocar otro plano de su toma ni meterse en el final al ritmo."""
        ps = self.ps
        fin = next((k for k, p in enumerate(ps) if p.get("fiesta_ritmo") or p.get("final") or p.get("heroe")), len(ps))
        ini = 1 if ps and (ps[0].get("dron_clave") or ps[0].get("tipo") == "dron") else 0
        if ini > fin:
            return None

        def mal(i):
            m = sum((x["orden"] - q["orden"]).total_seconds() > 60 for x in ps[ini:i] if x.get("orden") is not None)
            return m + sum((q["orden"] - x["orden"]).total_seconds() > 60 for x in ps[i:fin] if x.get("orden") is not None)
        # entre dos partes de lo mismo que van de corrido, tampoco
        van = [i for i in range(ini, fin + 1) if not self.pegado(i, _ruta(q)) and not (
            0 < i < len(ps) and _ruta(ps[i - 1]) and _ruta(ps[i - 1]) == _ruta(ps[i]))
            and not (i < len(ps) and (ps[i].get("sesion_sigue") or ps[i].get("multicam")))]
        return min(van, key=mal) if van else None

    def quita(self, j):
        self.g["_quitar_uso"](self.plan, self.ps[j], self.fps)
        return self.ps.pop(j)

    def se_puede_quitar(self, j):
        ps = self.ps
        return len(ps) >= 3 and not (j + 1 < len(ps) and (ps[j + 1].get("multicam") or ps[j + 1].get("sesion_sigue")))

    def salto(self, i):
        """¿Entre el plano i - 1 y el i se ve la misma toma dos veces, sin seguir de corrido?"""
        ps = self.ps
        if not 0 < i < len(ps) or not _ruta(ps[i]) or _ruta(ps[i - 1]) != _ruta(ps[i]):
            return False
        return not self.g["_de_corrido"](ps[i - 1], ps[i], self.fps)

    def separa(self):
        """Donde quedó un salto a la misma toma, un plano suelto de otra en medio (el de hora más cercana, que al irse no deje
        otro salto). False si alguno se queda."""
        ps = self.ps
        for _v in range(len(ps)):
            i = next((i for i in range(1, len(ps)) if self.salto(i)), None)
            if i is None:
                return True
            r, mejor = _ruta(ps[i]), None
            for j, p in enumerate(ps):
                if not self.suelto(p) or _ruta(p) == r or bool(p.get("fiesta_ritmo")) != bool(ps[i].get("fiesta_ritmo")) \
                        or not 0 < j < len(ps) - 1 or (_ruta(ps[j - 1]) and _ruta(ps[j - 1]) == _ruta(ps[j + 1])) \
                        or ps[j + 1].get("multicam") or ps[j + 1].get("sesion_sigue"):
                    continue
                c = min(abs((p["orden"] - ps[k]["orden"]).total_seconds()) for k in (i - 1, i))
                if c <= DE_SU_HORA_S and (mejor is None or c < mejor[0]):
                    mejor = (c, j)
            if mejor is None:
                return False
            p = ps.pop(mejor[1])
            ps.insert(i - 1 if mejor[1] < i else i, p)
        return False

    # ---- las tres maneras de llenar lo que deja
    def juntar(self, j, u):
        """Otro plano suelto de su misma toma, en este capítulo, dura lo de los dos."""
        p, mejor = self.ps[j], None
        for i, q in enumerate(self.ps):
            if i == j or _ruta(q) != _ruta(p) or not self.suelto(q) or bool(q.get("fiesta_ritmo")) != bool(p.get("fiesta_ritmo")):
                continue
            u2 = dict(u, **{_ruta(p): [t for t in u[_ruta(p)] if t[1] is not p]})
            d, x = self.crece(q, p["dur_f"], u2, junto=True)
            if d == p["dur_f"] and (mejor is None or q["dur_f"] < mejor[0]):
                mejor = (q["dur_f"], q, d, x)
        if mejor is None:
            return False
        self.quita(j)
        self.estira(*mejor[1:])
        return True

    def candidatas(self, u, hasta, visto=False, corto=0.0):
        """[(nota, toma, a, b)] trozos buenos de este momento de tomas que han salido menos de `hasta` veces. visto: también lo
        que ya se vio (solo cuando el video pide más de lo que hay), lo menos visto primero."""
        g, plan, out = self.g, self.plan, []
        gente = self.nombre in g["MOMENTOS_GENTE"]
        aereo = sum(p["dur_f"] for p in self.ps if p.get("tipo") == "dron") / float(max(1, sum(p["dur_f"] for p in self.ps)))
        for v in plan.vids:
            n = self.veces(sorted(u.get(v["ruta"], ()), key=lambda t: t[0]))
            if n >= hasta or v.get("descartar") or not (v.get("momento") == self.nombre or any(
                    t[2] == self.nombre for t in v.get("tramos") or [] if len(t) > 2)):
                continue
            if v.get("tipo") == "dron" and (hasta < TOPE or aereo > DRON_PARTE):
                continue                         # el dron tiene su tope: entra después de lo demás
            pena = 0.6 * n + (0.8 if gente and v.get("tipo") == "video" and g["_es_decoracion"](v) else 0.0) \
                + (0.0 if v.get("horizontal", True) else 0.15)
            for a, b in self.buenos(v) if visto else self.libre(v, u):
                a, b = a + BORDE_S * 0.5, b - BORDE_S
                if b - a >= (corto or self.mn):
                    out.append((float(plan.puntaje(v, a, b - a)) - pena, v, a, b))
        return sorted(out, key=lambda c: -c[0])

    def trozo(self, v, a, b, df, u=None):
        """El mejor trozo de hasta df cuadros en [a, b] (o lo más largo que valga), o None: (inicio, cuadros)."""
        tope = min(df, int((b - a) * self.fps), int((self.dron_s if v.get("tipo") == "dron" else self.mx) * self.fps
                                                    * (PLANO_JUNTO_X if u is not None else 1.0)))
        for d in (tope, int(tope * 0.75), int(tope * 0.5)):
            if d < int(self.mn * self.fps):
                break
            l, mejor, x = d / self.fps, None, a
            while x + l <= b + 1e-6:
                s = float(self.plan.puntaje(v, x, l))
                if u is not None:                # lo menos visto
                    s -= 2.0 * (1.0 - sum(q - p for p, q in self.g["restar"](
                        [(x, x + l)], [t for t, _q in u.get(v["ruta"], ())])) / l)
                if (mejor is None or s > mejor[0]) and self.vale(v, x, l):
                    mejor = (s, x)
                x += 0.5
            if mejor is not None:
                return mejor[1], d
        return None

    def con_nuevas(self, df, u, hasta, visto=False, menos=""):
        """Mete planos nuevos hasta llenar df cuadros (nunca de la toma `menos`). Devuelve los que faltan."""
        mn = int(self.mn * self.fps)
        for _s, v, a, b in self.candidatas(u, hasta, visto):
            if df < mn:
                break
            if v["ruta"] == menos or self.veces(sorted(u.get(v["ruta"], ()), key=lambda t: t[0])) >= hasta:
                continue
            t = self.trozo(v, a, b, df, u if visto else None)
            if t is None:
                continue
            x, d = t
            if 0 < df - d < mn:                  # que lo que quede sirva para otro
                d = df - mn if df - mn >= mn else d
            q = self.plan._pieza(v, x, d)
            i = self.sitio(q)
            if i is None:
                self.g["_quitar_uso"](self.plan, q, self.fps)
                continue
            self.ps.insert(i, q)
            u.setdefault(v["ruta"], []).append((self._tramo(q), q))
            df -= d
            self.nuevas += 1
        return df

    def otra_al_ritmo(self, j, p, u, visto=False):
        """En el final al ritmo, otra toma de la fiesta en el mismo hueco (el corte no se mueve); visto: aunque sea un instante de
        lo que ya se vio (un repaso de lo mejor), antes que la misma toma cuatro veces. True si la hubo."""
        cerca, l = {_ruta(q) for q in self.ps[max(0, j - 2):j + 2]}, p["dur_f"] / self.fps
        desde = min([q["orden"] for q in self.ps if q.get("fiesta_ritmo")] + [p["orden"]])
        for hasta in (2, TOPE) if visto else (1, 2, TOPE):
            for _s, v, a, b in self.candidatas(u, hasta, visto, corto=l):
                if v["ruta"] in cerca or v["ruta"] == _ruta(p) or v.get("tipo") == "dron" \
                        or (self.g["_hora"](v, a) - desde).total_seconds() < -DE_SU_HORA_S:
                    continue                     # la fiesta acaba bailando: lo de antes de ella, no
                x = a
                while x + l <= b + 1e-6:
                    if self.vale(v, x, l):
                        q = self.plan._pieza(v, x, p["dur_f"])
                        self.ps.insert(j, dict({k: w for k, w in p.items() if k != "estabilizar" and k not in MARCAS}, **{
                            k: q[k] for k in ("tipo", "item", "ini", "orden", "momento", "hash")}))
                        self.nuevas += 1
                        return True
                    x += 0.5
        return False

    def con_los_demas(self, df, u, junto=False, solo=None):
        """Los demás planos sueltos siguen en su toma, los más cortos primero. Devuelve los cuadros que faltan."""
        for _v in range(2):
            for p in sorted((q for q in self.ps if self.suelto(q) and (solo is None or solo(q))), key=lambda q: q["dur_f"]):
                if df < 1:
                    return 0
                d, x = self.crece(p, df, u, junto, menos=True)
                if d and 0 < df - d < int(0.5 * self.fps):
                    d2, x2 = self.crece(p, df, u, True)
                    d, x = (d2, x2) if d2 else (d, x)
                if d:
                    self.estira(p, d, x)
                    df -= d
                    u = self.usos()
        return df

    def cabe_en_los_demas(self, u, sin):
        """Cuadros que los demás planos aún pueden crecer (por arriba)."""
        s = 0
        for p in self.ps:
            if p is not sin and self.suelto(p):
                a, b = self._tramo(p)
                h = next(((x, y) for x, y in self.libre(p["item"], u, p) if x <= a + 0.3 and b - 0.3 <= y), None)
                if h:
                    s += max(0, min(int((h[1] - h[0] - 2 * BORDE_S) * self.fps), int(self.tope_s(p) * self.fps)) - p["dur_f"])
        return s

    # ---- todo junto
    def _copia(self):
        return self.g["_estado_plan"](self.plan), [(p, dict(p)) for p in self.ps]

    def _vuelve(self, c):
        self.g["_estado_plan"](self.plan, c[0])
        for p, d in c[1]:
            p.clear()
            p.update(d)
        self.ps[:] = [p for p, _d in c[1]]

    def cambia(self, j, repite, ultimo):
        """El plano j deja su sitio. True si su tiempo quedó lleno."""
        p, df = self.ps[j], self.ps[j]["dur_f"]
        ritmo = bool(p.get("fiesta_ritmo"))
        total = sum(q["dur_f"] for q in self.ps)
        u = self.usos()
        if not self.se_puede_quitar(j):
            return False
        c, antes = self._copia(), sum(self.salto(i) for i in range(1, len(self.ps)))
        if self.juntar(j, u):
            if sum(self.salto(i) for i in range(1, len(self.ps))) <= antes or self.separa():
                return True
            self._vuelve(c)
        self.quita(j)
        u = self.usos()
        if ritmo:
            falta = 0 if self.otra_al_ritmo(j, p, u) else self.con_los_demas(df, u, solo=lambda q: q.get("fiesta_ritmo"))
            if falta == df and ultimo and self.otra_al_ritmo(j, p, u, True):
                falta = 0
        else:
            falta = self.con_nuevas(df, u, 1)
            falta = self.con_nuevas(falta, self.usos(), 2) if falta else 0
            falta = self.con_los_demas(falta, self.usos()) if falta else 0
            falta = self.con_nuevas(falta, self.usos(), TOPE) if falta else 0
            falta = self.con_los_demas(falta, self.usos(), True) if falta else 0
            if falta and ultimo:
                self.sencillo = True
                falta = self.con_nuevas(falta, self.usos(), 2)
                falta = self.con_los_demas(falta, self.usos(), True) if falta else 0
                self.sencillo = False
            if falta and ultimo:                 # el video pide más de lo que hay: lo menos visto, en trozos largos
                falta = self.con_nuevas(falta, self.usos(), TOPE, visto=True, menos=_ruta(p))
        if falta:                                # unos cuadros que no caben en ningún plano nuevo
            q = next((q for q in sorted(self.ps, key=lambda q: -q["dur_f"]) if falta <= int(0.5 * self.fps)
                      and self.suelto(q) and self._tramo(q)[1] + falta / self.fps < float(q["item"].get("dur") or 0) - 0.3), None)
            if q is None:
                self._vuelve(c)
                return False
            q["dur_f"] += falta
        if sum(self.salto(i) for i in range(1, len(self.ps))) > antes and not self.separa():
            self._vuelve(c)
            return False
        assert sum(q["dur_f"] for q in self.ps) == total, "la duración cambió"
        return True

    def repasa(self):
        """{cambiados, nuevas, quedan}: primero lo que repite, luego lo que pasa del tope."""
        r = {"repetian": 0, "de_mas": 0, "quedan": 0}
        for ultimo in (False, True):
            malos = set()
            for _vez in range(4 * len(self.ps) + 40):
                u = self.usos()
                n = {k: self.veces(sorted(x, key=lambda t: t[0])) for k, x in u.items()}
                cola = []
                for j, p in enumerate(self.ps):
                    if id(p) in malos or not self.suelto(p):
                        continue
                    rep, pasa = self.repite(p, u), n[_ruta(p)] - TOPE
                    if (rep >= REPITE and not ultimo) or pasa > 0:
                        cola.append((-(pasa > 0), -rep, p["dur_f"], j, rep))
                if not cola:
                    break
                _a, _b, _c, j, rep = min(cola)
                p = self.ps[j]
                if self.cambia(j, rep, ultimo):
                    r["repetian" if rep >= REPITE else "de_mas"] += 1
                else:
                    malos.add(id(p))
        # lo que aún no salió, antes que una tercera vez de la misma toma
        for p in sorted((p for p in self.ps if self.suelto(p) and not p.get("fiesta_ritmo")), key=lambda p: p["dur_f"]):
            u, j = self.usos(), next((i for i, x in enumerate(self.ps) if x is p), None)
            if j is None or not self.se_puede_quitar(j) or self.veces(sorted(u[_ruta(p)], key=lambda t: t[0])) < MAX_SUELTO:
                continue
            c, total, antes = self._copia(), p["dur_f"], sum(self.salto(i) for i in range(1, len(self.ps)))
            n0 = self.nuevas
            self.quita(j)
            falta = self.con_nuevas(total, self.usos(), 1)
            falta = self.con_los_demas(falta, self.usos()) if falta and falta < total else falta
            if falta or (sum(self.salto(i) for i in range(1, len(self.ps))) > antes and not self.separa()):
                self._vuelve(c)
                self.nuevas = n0
            else:
                r["de_mas"] += 1
        aqui = {_ruta(p) for p in self.ps}
        r["quedan"] = sum(max(0, self.veces(sorted(x, key=lambda t: t[0])) - TOPE) for k, x in self.usos().items() if k in aqui)
        r["nuevas"] = self.nuevas
        return r


def repartir(piezas, nombre, antes, plan, fps, g, pasa=None):
    """Cambia `piezas` (un capítulo) en su sitio. Devuelve la cuenta, o None si no hacía falta."""
    c = Capitulo(piezas, nombre, antes, plan, fps, g, pasa)
    total = sum(p["dur_f"] for p in piezas)
    guarda = c._copia()
    try:
        r = c.repasa()
        assert sum(p["dur_f"] for p in piezas) == total and min(p["dur_f"] for p in piezas) > 0
    except Exception:
        c._vuelve(guarda)
        raise
    return r if r["repetian"] or r["de_mas"] or r["quedan"] else None


def _al_golpe(ps, antes, z0, g, golpes, fps, lo, compases):
    """Los planos que cambiaron de largo o de sitio, otra vez a los golpes de la canción. Si cambió algo."""
    ahora = [(id(p), p["dur_f"]) for p in ps]
    if ahora == antes:
        return False
    k0 = next((k for k, (x, y) in enumerate(zip(antes, ahora)) if x != y), 0)
    fin = next((k for k, (x, y) in enumerate(zip(antes[::-1], ahora[::-1])) if x != y), 0)
    trozo = ps[k0:len(ps) - fin]
    if golpes and len(trozo) > 1:
        d0 = z0 + sum(p["dur_f"] for p in ps[:k0])
        g["al_ritmo"](trozo, d0, d0 + sum(p["dur_f"] for p in trozo), golpes, fps, lo, compases or ())
    return True


def sin_pares(zonas, plan, fps, g, pasa=None, golpes=None, compases=(), corte_de=None):
    """Lo último: donde aún se ve la misma toma dos veces seguidas, otra en medio, o las dos partes en un plano, o una de las
    dos deja su sitio; y lo que ya seguía de corrido, en un solo plano. Cuántos quitó."""
    n = 0
    for nombre, z0, _z1, ps in zonas:
        c = Capitulo(ps, nombre, [z for z in zonas if z[3] is not ps], plan, fps, g, pasa)
        i = 1
        while i < len(ps):                       # lo que sigue de corrido es UN plano (si no, uno de los dos va en lento)
            x, y = ps[i - 1], ps[i]
            if c.suelto(x) and c.suelto(y) and _ruta(x) == _ruta(y) and g["_de_corrido"](x, y, fps) \
                    and bool(x.get("fiesta_ritmo")) == bool(y.get("fiesta_ritmo")):
                desde = g["_se_ve"](x, fps)[0]
                x["dur_f"] += y["dur_f"]
                x["ini"] = max(0.15, g["_ini_que_ensena"](x, desde, fps))
                x["alargado"] = True
                ps.pop(i)
                n += 1
            else:
                i += 1
        for _v in range(len(ps)):
            i = next((i for i in range(1, len(ps)) if c.salto(i) and not ps[i].get("abre_con_apoyo")), None)
            if i is None:
                break
            antes, copia = [(id(p), p["dur_f"]) for p in ps], c._copia()
            hay = sum(c.salto(k) for k in range(1, len(ps)))
            ok = c.separa()
            if not ok:
                c._vuelve(copia)
                ok = any(c.suelto(ps[j]) and (c.juntar(j, c.usos()) or c.cambia(j, 0.0, True)) for j in (i, i - 1))
            if not ok or sum(c.salto(k) for k in range(1, len(ps))) >= hay:
                c._vuelve(copia)
                break
            n += 1
            _al_golpe(ps, antes, z0, g, golpes, fps, corte_de(nombre) if nombre != "APERTURA" else 1.0, compases)
    return n


def resumen_variado(zonas, plan, fps, g, pasa=None):
    """El resumen del principio enseña cada toma UNA vez: la que sale dos o tres, o que con él pasa del tope en el video entero, le
    deja ese hueco, del mismo largo, a otra de su momento que en el resumen no sale. Cuántas cambió."""
    ps = next((z[3] for z in zonas if z[0] == "APERTURA"), None)
    n = 0
    if not ps:
        return n
    for j in range(len(ps) - 1, 0, -1):
        p, r = ps[j], _ruta(ps[j])
        en_ap = [_ruta(q) for q in ps]
        u = {}
        c = Capitulo(ps, p.get("momento") or (p.get("item") or {}).get("momento") or "", [], plan, fps, g, pasa)
        c.adelanto, u_ap = True, {}
        c._suma(u, [q for z in zonas for q in z[3]])
        c._suma(u_ap, ps)
        if not r or not c.suelto(p) or c.veces(sorted(u[r], key=lambda t: t[0])) <= TOPE + (en_ap.count(r) < 2):
            continue
        l, mejor = p["dur_f"] / float(fps), None
        for _s, v, a, b in c.candidatas(u, TOPE + 1, True, corto=l):
            if v["ruta"] in en_ap or v.get("tipo") != p.get("tipo"):
                continue
            x = a
            while x + l <= b + 1e-6:
                s = float(plan.puntaje(v, x, l)) - (0.5 if any(x < y1 and y0 < x + l for (y0, y1), _q in u.get(v["ruta"], ())) else 0.0)
                if (mejor is None or s > mejor[0]) and c.vale(v, x, l):
                    mejor = (s, v, x)
                x += 0.5
        if mejor is not None:
            q = plan._pieza(mejor[1], mejor[2], p["dur_f"], marcar=False)
            ps[j] = dict({k: w for k, w in p.items() if k != "estabilizar" and k not in MARCAS}, **{
                k: q[k] for k in ("tipo", "item", "ini", "orden", "momento", "hash")})
            n += 1
            continue
        lados = [k for k in (j - 1, j + 1) if 0 < k < len(ps) and c.suelto(ps[k]) and ps[k]["dur_f"] + p["dur_f"] <= RESUMEN_S * fps]
        if 0 < j < len(ps) - 1 and _ruta(ps[j - 1]) != _ruta(ps[j + 1]):
            for k in sorted(lados, key=lambda k: ps[k]["dur_f"]):     # o el de al lado dura lo de los dos
                d, x = c.crece(ps[k], p["dur_f"], u_ap, True)
                if d == p["dur_f"]:
                    c.estira(ps[k], d, x)
                    ps.pop(j)
                    n += 1
                    break
    return n


def otra_vez(zonas, plan, fps, g, pasa=None, golpes=None, compases=(), corte_de=None):
    """Con el video entero ya puesto (el cierre, los bailes, lo que cambió de sitio) y antes de que lo mire el juez: lo mismo
    otra vez, mirando todos los capítulos, y los cortes que se corrieron, a su golpe. Deja además plan.usos con las veces que
    sale cada toma de verdad: el juez elige sus recambios por ahí. Devuelve cuántos planos cambió."""
    n = 0
    for nombre, z0, _z1, ps in zonas:
        if nombre == "APERTURA":
            continue
        antes = [(id(p), p["dur_f"]) for p in ps]
        r = repartir(ps, nombre, [z for z in zonas if z[3] is not ps], plan, fps, g, pasa)
        if _al_golpe(ps, antes, z0, g, golpes, fps, corte_de(nombre), compases):
            n += r["repetian"] + r["de_mas"] if r else 0
    n += resumen_variado(zonas, plan, fps, g, pasa)
    usos = {}
    Capitulo([], "", [], plan, fps, g)._suma(usos, [p for z in zonas if z[0] != "APERTURA" for p in z[3]])
    for v in plan.vids:
        plan.usos[v["ruta"]] = Capitulo.veces(sorted(usos.get(v["ruta"], ()), key=lambda t: t[0]))
    plan.tope_recambio = TOPE                    # (juez_plan._otro_trozo)
    return n


def apoyos_sin_pegar(zonas, fps, se_sabe_malo=lambda it, a, b: True):
    """(mejora 2780) Encima de un momento en vivo nunca va su misma toma, ni la que se ve justo antes o justo después: ahí
    no parece otra cámara, parece un brinco. Ni una que ya salió TOPE veces. Se quita ese apoyo y la toma sigue entera. Cuántos
    quitó."""
    n = 0
    todos = [p for _n, _a, _b, ps in sorted(zonas, key=lambda z: z[1]) for p in ps]
    usos = {}
    for nom, _a, _b, ps in zonas:
        for q in [x for p in ps if nom != "APERTURA" for x in [p] + [c for _o, c in p.get("cortes_vivo") or []]]:
            usos[_ruta(q)] = usos.get(_ruta(q), 0) + 1
    for k, p in enumerate(todos):
        cs = p.get("cortes_vivo")
        if not cs:
            continue
        quedan = []
        for o, q in sorted(cs, key=lambda c: c[0]):
            r, toca = _ruta(q), []
            if o <= 0.3 * fps:
                antes = todos[k - 1] if k else {}
                ult = [c for x, c in antes.get("cortes_vivo") or [] if x + c["dur_f"] >= antes["dur_f"] - 0.3 * fps]
                toca.append(_ruta(ult[-1] if ult else antes))
            if o + q["dur_f"] >= p["dur_f"] - 0.3 * fps and k + 1 < len(todos):
                sig = todos[k + 1]
                pri = [c for x, c in sig.get("cortes_vivo") or [] if x <= 0.3 * fps]
                toca.append(_ruta(pri[0] if pri else sig))
            if quedan and quedan[-1][0] + quedan[-1][1]["dur_f"] >= o - 0.3 * fps and _ruta(quedan[-1][1]) == r:
                a, b = float(quedan[-1][1].get("ini") or 0.0) + quedan[-1][1]["dur_f"] / fps, float(q.get("ini") or 0.0)
                if abs(a - b) > 0.15:
                    toca.append(r)
            # ni la que ya sale demasiado, salvo si tapa algo que el juez sabe malo
            a = float(p.get("ini") or 0.0) + o / float(fps)
            if r and (r == _ruta(p) or r in toca or (
                    usos.get(r, 0) > TOPE and not (o <= 0 and p.get("abre_con_apoyo"))
                    and not (q.get("parche_vivo") and usos.get(r, 0) <= TOPE + 2 and se_sabe_malo(p["item"], a, a + q["dur_f"] / float(fps))))):
                usos[r] = usos.get(r, 0) - 1
                n += 1
                continue
            quedan.append((o, q))
        p["cortes_vivo"] = quedan
        if p.get("abre_con_apoyo") and not (quedan and quedan[0][0] <= 0):
            p.pop("abre_con_apoyo")
    return n

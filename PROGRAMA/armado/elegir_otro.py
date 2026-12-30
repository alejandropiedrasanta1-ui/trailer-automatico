# -*- coding: utf-8 -*-
"""
elegir_otro.py - Las tomas de un video de tipo «Otro» (24-dic; nucleo/otro.py dice qué es): deporte, viajes, moda, un negocio…

    elegir_tomas(ar, analisis, info, log, con_g)     lo que armar_ref.elegir_tomas hace en un evento (mismo resultado)

En un evento se busca a los novios, el orden del día y los momentos. Aquí, no: cada hueco de la referencia lleva la toma que
mejor junta dos cosas, lo bien que se ve y lo que se parece al plano que ocupa ese hueco:
    · contenido       la huella de imagen (CLIP) del plano contra la de cada trozo de cada toma
    · cámara          hacia dónde se mueve (plantilla_ref.movimientos contra el barrido medido de la toma)
    · tipo de plano   detalle, cerca, medio, abierto o aéreo
    · gente           cuánta se ve
Los cortes, la música y la forma de cambiar de plano son los de la referencia: aquí no se mueve ninguno (salvo un hueco más
largo que todas las tomas juntas, que se parte en dos, y entonces se dice).

El parecido de CLIP no se mira en crudo: entre dos partidos distintos da 0,75 y entre un dibujo y otro 0,6. Se mira cuánto
destaca cada trozo entre todos los del material PARA ESE hueco; si ninguno destaca, pesa menos y manda lo bien que se ve.
"""
import math
import os
import random

PASO = 0.5                   # s: cada cuánto se prueba un inicio dentro de la toma (como PASO_CALIDAD)
MARGEN_S = 0.3               # s de cada punta de la toma que no se usan (el dedo en el botón)
TROZOS = 3                   # trozos de cada toma que se guardan para cada hueco (los mejores, sin pisarse)
CANDIDATOS = 70              # por hueco, los que se siguen mirando al repartir
# (24-dic, MEDIDO: con contenido 0,42 y cámara 0,13, 21 de 25 planos de una referencia de deporte llevaban su mismo deporte; así, 23
# —de los otros dos no había más tomas—. En dos referencias de verdad, el parecido no baja: 0,65 y 0,72)
PESO = {"calidad": 0.28, "contenido": 0.50, "camara": 0.10, "plano": 0.09, "gente": 0.06}
HORA_PESO = 0.04             # a igualdad, lo grabado antes sale antes
HORA_PESO_AUTO = 0.55        # sin una referencia que imitar (AUTOMATICO, Horizontal): en el orden en que se grabó
DESTACA = 0.05               # lo que el mejor trozo tiene que sacarle al del montón para que el contenido pese entero
REPITE = (0.0, 0.12, 0.45, 0.80)     # lo que resta volver a la misma toma (2.ª, 3.ª, 4.ª vez): de dos no pasa si hay otra
PISA = 4.0                   # el mismo trozo dos veces: nunca, si hay otra cosa
CERCA_S, CERCA = 1.5, 0.15   # dos trozos de la misma toma a menos de esto se ven como el mismo plano
SEGUIDA = 0.70               # la misma toma a los dos lados de un corte (y la referencia sí cambia de imagen)
IGUAL, IGUAL_RESTA = 0.93, 0.25      # dos tomas seguidas que se ven iguales
REF_SIGUE = 0.95             # la referencia sigue en el mismo plano a los dos lados del corte
OTRA_PLANTILLA = 0.10        # la toma ya salió en otro video de este armado
FLOJO, FLOJO_RESTA = 0.45, 0.30      # lo que vale (y resta) un trozo fuera de lo bueno: solo si no hay nada mejor
HORIZONTAL_EN_VERTICAL = 0.12        # lo que resta recortar una toma acostada en un video de pie
FOTO_RESTA = 0.16            # y una foto en el sitio de un video (solo si faltan tomas)
FOTO_S = (0.4, 4.5)          # huecos en los que cabe una foto
POCAS = 0.6                  # con menos tomas que esta parte de los huecos, entran también las fotos
VUELTAS = 12
JUEZ_PRUEBAS = 6             # recambios que mira el juez por cada plano que da por malo
JUEZ_CEDE = 0.45             # y lo que puede perder de parecido o de variedad el que entra
# (29-dic, MIRADO en la boda 62: con «un cuadro malo, fuera» se iba la novia entrando a la iglesia —siete cuadros de 8 y dos de 4— y entraban
# trozos que el juez no había visto nunca) un plano con esta nota media se queda, y el que entra está visto y le saca al menos esto
JUEZ_SE_QUEDA, JUEZ_GANA = 6.5, 1.0

# de más cerca a más lejos: dos vecinos se parecen a medias. El tipo de cada plano lo dicen la IA grande o las caras; si no se sabe,
# no cuenta (24-dic, PROBADO y descartado: adivinarlo con CLIP acierta la mitad de las veces)
CLASES = ("detalle", "cerca", "medio", "abierto", "aereo")
PLANO_IA = {"gran_general": "abierto", "general": "abierto", "medio": "medio", "primer_plano": "cerca", "detalle": "detalle"}


# LO QUE SE VE MAL, SIN LAS VARAS DE UNA BODA (24-dic; VISTO con 60 tomas de diez temas: de las que se veían bien, las de una boda
# tiraban enteras la carrera —el fondo corre: «movida»—, el ciclismo —la cuesta: «ladeada»— y la cocina —lo que salta en la
# sartén: «movida», «al piso»—). Aquí un barrido o un temblor solo es malo si de verdad quita nitidez; la cámara inclinada, el
# suelo y seguir a alguien son parte de la toma. Lo que la IA vio malo (al techo, tapado, de cabeza) sigue fuera.
BORROSA = 0.22               # nitidez contra lo normal de SU cámara (0,2 una toma desenfocada de verdad; 0,3 un cielo o una pared)
BORROSA_MIN = 2.5            # y con menos que esto no se distingue nada
CAIDA = 0.40                 # o cae a esta parte de la que tiene 2 s alrededor: se fue de foco un momento
BARRE, TIEMBLA, SIN_FOCO = 5.5, 4.2, 0.65        # se mueve así Y pierde esta parte de su nitidez: barrido
PUNTA = (3.0, 2.0, 0.85)     # en el primer segundo y el último, con menos ya es acomodar la cámara
OSCURA, QUEMADA = 0.07, 0.35
BORDE_S = 0.25
TORCIDA, TORCIDA_VALE = (25, 0.20, 0.16), 0.55   # cámara inclinada (build_trailers.TORCIDA): puede ser la cuesta o un descuido
DELANTE_VALE = 0.55          # alguien cruza por delante de una cámara quieta (juez_plan.pasan_delante): mejor otro trozo


def vista(v, ref):
    """([(a, b)] que no se usan, [0-1 de cada medio segundo], [motivo o «»]) de una toma, como Planificador.vista. ref: la
    nitidez normal de su cámara."""
    vi = v.get("vista") or {}
    nit, quem, pan = vi.get("nit") or [], vi.get("quem") or [], vi.get("pan") or []
    tem, col = v.get("temblor") or [], v.get("color") or []
    dur = float(v.get("dur") or 0.0)
    n = len(nit) or int(math.ceil(dur / PASO))
    de_ia = {}                                       # lo que vio la IA: medio segundo -> motivo
    inst = [x for x in (v.get("ia") or {}).get("instantes") or [] if isinstance(x, (list, tuple)) and len(x) >= 3]
    ts = sorted(float(x[0]) for x in inst)
    medio = (sorted(b - a for a, b in zip(ts, ts[1:]))[(len(ts) - 1) // 2] if len(ts) > 1 else 3.0) / 2.0
    for x in inst:
        if x[2] is False and (len(x) < 4 or x[3] != "estorbo"):
            for i in range(max(0, int((float(x[0]) - medio) / PASO)), min(n, int(math.ceil((float(x[0]) + medio) / PASO)))):
                de_ia[i] = "al piso o sin gente" if len(x) > 3 and x[3] in ("piso", "techo", "pared") else "algo delante"
    for c in ((v.get("ia") or {}).get("detalle") or {}).get("cuadros") or ():
        if isinstance(c, (list, tuple)) and len(c) == 2 and c[1] != "bien":
            for i in range(max(0, int((float(c[0]) - 0.75) / PASO)), min(n, int(math.ceil((float(c[0]) + 0.75) / PASO)))):
                de_ia.setdefault(i, {"oscura": "oscura", "tapada": "algo delante", "piso": "al piso o sin gente",
                                     "techo": "al piso o sin gente"}.get(c[1], "desenfocada"))
    giro, pico, eje = vi.get("giro") or [], vi.get("pico") or [], vi.get("eje") or []
    try:
        import juez_plan
        delante = juez_plan.pasan_delante(v)
    except Exception:
        delante = ()
    factor, por = [], []
    for i in range(n):
        x = float(nit[i]) if i < len(nit) else None
        cerca = max([float(q) for q in nit[max(0, i - 4):i + 5]] or [0.0])
        p = math.hypot(float(pan[i][0]), float(pan[i][1])) if i < len(pan) and pan[i] else 0.0
        t = float(tem[i]) if i < len(tem) else 0.0
        luz = float(col[i][0]) if i < len(col) and col[i] else 0.3
        q = float(quem[i]) if i < len(quem) else 0.0
        punta = i < 2 or i >= n - 2
        mot = ""
        if i in de_ia:
            mot = de_ia[i]
        elif luz < OSCURA:
            mot = "oscura"
        elif x is not None and (x < max(BORROSA_MIN, BORROSA * ref) or (x < CAIDA * cerca and cerca >= 0.3 * ref)):
            mot = "movida" if p > BARRE or t > TIEMBLA else "desenfocada"
        elif x is not None and (p > BARRE or t > TIEMBLA) and x < SIN_FOCO * cerca:
            mot = "movida"
        elif x is not None and punta and (p > PUNTA[0] or t > PUNTA[1]) and x < PUNTA[2] * cerca:
            mot = "acomodando la cámara"
        elif q >= QUEMADA:
            mot = "luces reventadas"
        por.append(mot)
        if mot:
            factor.append(0.0)
            continue
        f = 1.0 if x is None or ref <= 0 else 0.7 + 0.3 * min(1.0, x / (0.8 * ref))
        f *= 1.0 - 0.35 * min(1.0, max(0.0, t - 1.0) / 7.0)         # firme gana, si lo demás es igual
        if i < len(giro) and i < len(pico) and i < len(eje) and giro[i] >= TORCIDA[0] and pico[i] >= TORCIDA[1] and eje[i] <= TORCIDA[2]:
            f *= TORCIDA_VALE
        if i in delante:
            f *= DELANTE_VALE
        factor.append(f * (1.0 - 0.5 * min(1.0, max(0.0, q - 0.03) / QUEMADA)))
    tramos, i = [], 0
    while i < n:
        if not por[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and por[j + 1]:
            j += 1
        tramos.append((i * PASO - BORDE_S, (j + 1) * PASO + BORDE_S))
        i = j + 1
    return tramos, factor, por


def _reparto(ar):
    """El planificador con lo del programa (personas, cámaras, medidas de cada medio segundo), sin planear nada."""
    import importlib.util
    import rutas
    s = importlib.util.spec_from_file_location("receta", rutas.codigo("receta.py"))
    receta = importlib.util.module_from_spec(s)
    s.loader.exec_module(receta)
    return receta


class _Toma:
    """Una toma, medida cada medio segundo: lo que vale, cómo se mueve, qué enseña."""

    def __init__(self, v, plan, vertical, escala_v):
        import numpy as np
        self.v, self.ruta, self.dur = v, v["ruta"], float(v.get("dur") or 0.0)
        self.foto = v.get("tipo") == "foto"
        self.dron = v.get("tipo") == "dron"
        self.recorta = vertical and (self.dron or v.get("horizontal", True))
        self.n = max(1, int(math.ceil(self.dur / PASO))) if not self.foto else 1
        self.malo, factor = ([], [1.0]) if self.foto else plan.vista(v)
        f = np.ones(self.n, np.float32)
        f[:min(self.n, len(factor))] = np.asarray(factor[:self.n], np.float32) if len(factor) else 1.0
        self.factor = f
        pan = [q for q in ((v.get("vista") or {}).get("pan") or [])]
        self.pan = np.zeros((self.n, 2), np.float32)
        for i, q in enumerate(pan[:self.n]):
            if q and len(q) >= 2:
                self.pan[i] = (float(q[0]), float(q[1]))
        self.hay_pan = bool(pan)
        self.escala = escala_v if self.recorta else 1.0
        tm = v.get("ia_tomas") or {}
        self.nota = self._serie(tm.get("nota"), tm.get("paso"))
        self.cal = self._serie(tm.get("cal"), tm.get("paso"))
        self.gente = self._serie(tm.get("gente"), tm.get("paso"))
        self.plano = "aereo" if self.dron else PLANO_IA.get(str(((v.get("ia") or {}).get("detalle") or {}).get("plano") or ""))
        self.hora, self.vale = 0.5, None
        self.ts, self.h, self.cerca = (), None, None
        self._ini = {}

    def sumas(self):
        """Lo mismo, sumado de corrido: el promedio de cualquier tramo sale de una resta (MEDIDO: con 74 huecos, de 40 s a 10)."""
        import numpy as np
        self.s_vale = np.concatenate([[0.0], np.cumsum(self.vale, dtype=np.float64)])
        self.s_pan = np.concatenate([np.zeros((1, 2)), np.cumsum(self.pan * self.escala, axis=0, dtype=np.float64)])
        self.s_gente = None if self.gente is None else np.concatenate([[0.0], np.cumsum(self.gente, dtype=np.float64)])
        if self.h is not None:                           # el cuadro de CLIP más cercano a cada medio segundo
            t = (np.arange(self.n) + 0.5) * PASO
            self.cerca = np.abs(np.asarray(self.ts)[None, :] - t[:, None]).argmin(axis=1)

    def inicios(self, d):
        """(inicios, ¿son de lo bueno?) donde cabe un plano de d segundos."""
        import numpy as np
        k = round(d, 3)
        if k not in self._ini:
            for estricto in (True, False):
                xs = [x for a, b in self.tramos(estricto) for x in Reparto._inicios(a, b, d)]
                if xs or not estricto:
                    break
            self._ini[k] = np.asarray(xs, np.float64), estricto
        return self._ini[k]

    def _serie(self, xs, paso):
        """Lo que CLIP midió cada `paso` s, en medios segundos (None si no hay)."""
        import numpy as np
        ys = [(i, float(x)) for i, x in enumerate(xs or []) if isinstance(x, (int, float))]
        if not ys:
            return None
        p = float(paso or 2.0)
        t = (np.arange(self.n) + 0.5) * PASO
        return np.interp(t, [i * p for i, _ in ys], [x for _, x in ys]).astype(np.float32)

    def huellas(self, par):
        import numpy as np
        if par is None or not len(par[0]):
            return
        self.ts, self.h = np.asarray(par[0], np.float32), np.asarray(par[1], np.float32)

    def media(self, serie, x, d):
        """El promedio de la serie (cada medio segundo) en el tramo [x, x + d]."""
        a = min(self.n - 1, max(0, int(x / PASO)))
        b = min(self.n, max(a + 1, int(math.ceil((x + d) / PASO - 1e-6))))
        return float(serie[a:b].mean())

    def tramos(self, estricto=True):
        """[(a, b)] de donde se puede sacar un plano: sin las puntas y, estricto, sin lo que se ve mal."""
        m = MARGEN_S if self.dur >= 2.0 else 0.05
        u = [(m, self.dur - m)]
        if self.dron and self.dur > 14.0:
            u = [(3.0, self.dur - 3.0)]                  # el despegue y el aterrizaje
        if estricto:
            for a, b in sorted(list(self.malo) + [tuple(o[:2]) for o in self.v.get("oscuros") or []]):
                u = [t for x, y in u for t in ((x, min(y, a)), (max(x, b), y)) if t[1] - t[0] > 0.05]
        return u


def _normal(xs, bajo=10, alto=90):
    """(centro, escala) para llevar una medida a 0-1 según lo que hay en ESTE material."""
    import numpy as np
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    a, b = np.percentile(np.concatenate(xs), [bajo, alto])
    return float(a), max(1e-3, float(b - a))


def _tomas(plan, items, vertical, huecos, log):
    """Las tomas que pueden entrar: en un video de pie, las de pie; si no alcanzan, también las acostadas (recortadas a lo
    importante) y el dron. En uno acostado, las acostadas y el dron; las de pie, solo si no alcanzan."""
    vids = [i for i in items if i.get("tipo") in ("video", "dron") and not i.get("descartar") and not i.get("ladeada")
            and i.get("ruta") and float(i.get("dur") or 0.0) >= 0.6]
    suyas = [i for i in vids if (i.get("tipo") == "video" and not i.get("horizontal", True)) == bool(vertical)]
    otras = [i for i in vids if i not in suyas]
    alcanza = len(suyas) >= min(len(huecos), max(8, int(0.5 * len(huecos))))
    if otras and not alcanza:
        if suyas:
            log("  otro: solo %d toma%s de %s para %d planos: entran también las de %s%s." % (
                len(suyas), "" if len(suyas) == 1 else "s", "pie" if vertical else "lado", len(huecos),
                "lado" if vertical else "pie", " (recortadas a lo importante)" if vertical else ""))
        return suyas + otras
    return suyas or otras


def _plano_de(hueco):
    if hueco.get("aerea"):
        return "aereo"
    return hueco.get("plano") if hueco.get("plano") in CLASES else None


def _gente_de(hueco):
    """0-1: cuánta gente se ve en ese plano de la referencia, o None."""
    if isinstance(hueco.get("gente_clip"), (int, float)):
        return float(hueco["gente_clip"])
    g = hueco.get("gente")
    return None if not isinstance(g, (int, float)) or "etiquetas" not in hueco else min(1.0, float(g) / 2.0)


def _parecido_plano(a, b):
    if not a or not b:
        return None
    d = abs(CLASES.index(a) - CLASES.index(b))
    return 1.0 if d == 0 else 0.5 if d == 1 else 0.0


def _camaras(mov, ref):
    """armar_ref.mov_parecido de muchos tramos a la vez: 0-1, cuánto se mueve cada uno como el plano de la referencia."""
    import numpy as np
    import armar_ref as ar
    import plantilla_ref
    q = plantilla_ref.MOV_QUIETA
    rx, ry = float(ref[0]), float(ref[1])
    rm, mm = math.hypot(rx, ry), np.hypot(mov[:, 0], mov[:, 1])
    if rm < q:
        if len(ref) > 2 and abs(float(ref[2])) >= q:     # se acerca o se aleja: sin dirección que copiar
            return np.where(mm < ar.MOV_MOVIDA, 1.0, 0.5)
        return np.maximum(0.0, 1.0 - np.maximum(0.0, mm - q) / ar.MOV_MOVIDA)
    con = np.maximum(mm, 1e-6)
    cos = (mov[:, 0] * rx + mov[:, 1] * ry) / (con * rm)
    return np.where(mm < 0.6 * q, 0.15, np.maximum(0.0, cos) * (0.5 + 0.5 * np.minimum(con, rm) / np.maximum(con, rm)))


class Reparto:
    """Para cada hueco, cuánto vale cada trozo de cada toma; y el reparto que más suma sin repetir."""

    def __init__(self, ar, plan, tomas, huecos, info, usadas=(), rng=None):
        import numpy as np
        import plantilla_ref
        self.ar, self.plan, self.tomas, self.huecos, self.info = ar, plan, tomas, huecos, info
        self.auto = bool(info.get("automatico"))
        self.rng = rng or random.Random(24)
        self.usadas = {}
        for ruta, a, b in usadas:
            self.usadas.setdefault(ruta, []).append((float(a), float(b)))
        self.ref = [plantilla_ref.clip_de(h) for h in huecos]
        n, c = _normal([t.nota for t in tomas]), _normal([t.cal for t in tomas])
        for t in tomas:
            s = 0.60 * t.factor
            s = s + (0.28 * np.clip((t.nota - n[0]) / n[1], 0.0, 1.0) if n and t.nota is not None else 0.14)
            s = s + (0.12 * np.clip((t.cal - c[0]) / c[1], 0.0, 1.0) if c and t.cal is not None else 0.06)
            t.vale = s
        horas = sorted({str(t.v.get("hora") or "") for t in tomas})
        for t in tomas:
            t.hora = horas.index(str(t.v.get("hora") or "")) / float(max(1, len(horas) - 1))
        total = sum(float(h["dur"]) for h in huecos) or 1.0
        self.pos, x = [], 0.0
        for h in huecos:
            self.pos.append((x + float(h["dur"]) / 2.0) / total)
            x += float(h["dur"])
        for t in tomas:
            t.sumas()
        # con pocas tomas, más trozos de cada una: con 3, un solo video repetía sus 3 mejores momentos todo el rato
        self.trozos = max(TROZOS, int(math.ceil(2.0 * len(huecos) / max(1, len(tomas)))))
        self.cand = [self._candidatos(i) for i in range(len(huecos))]
        self.elegido = [None] * len(huecos)

    # ---- lo que vale cada trozo en un hueco
    def _candidatos(self, i):
        import numpy as np
        h, d, r = self.huecos[i], float(self.huecos[i]["dur"]), self.ref[i]
        mov, plano, gente = h.get("mov"), _plano_de(h), _gente_de(h)
        columnas = []                                    # por toma: [de qué toma, x, contenido, cámara, plano, gente, calidad, resta]
        for k, t in enumerate(self.tomas):
            pl = _parecido_plano(plano, t.plano)
            resta = (HORA_PESO_AUTO if self.auto and r is None else HORA_PESO) * abs(self.pos[i] - t.hora) + \
                (HORIZONTAL_EN_VERTICAL if t.recorta else 0.0) + (FOTO_RESTA if t.foto else 0.0)
            if t.foto:
                if not FOTO_S[0] <= d <= FOTO_S[1]:
                    continue
                xs, bueno = np.zeros(1), True
                c = np.full(1, float(t.h[0] @ r) if r is not None and t.h is not None else np.nan)
                m = np.full(1, np.nan if not mov else 0.6 if max(abs(float(q)) for q in mov) < 0.35 else 0.4)
                g, q = np.full(1, np.nan), np.full(1, float(t.vale.mean()))
            else:
                xs, bueno = t.inicios(d)
                if not len(xs):
                    continue
                a = np.minimum(t.n - 1, (xs / PASO).astype(int))
                b = np.minimum(t.n, np.maximum(a + 1, np.ceil((xs + d) / PASO - 1e-6).astype(int)))
                largo = (b - a).astype(np.float64)
                q = (t.s_vale[b] - t.s_vale[a]) / largo
                nada = np.full(len(xs), np.nan)
                c = nada
                if r is not None and t.cerca is not None:
                    s_c = np.concatenate([[0.0], np.cumsum((t.h @ r)[t.cerca], dtype=np.float64)])
                    c = (s_c[b] - s_c[a]) / largo
                m = _camaras((t.s_pan[b] - t.s_pan[a]) / largo[:, None], mov) if mov and t.hay_pan else nada
                g = 1.0 - np.abs(gente - (t.s_gente[b] - t.s_gente[a]) / largo) if gente is not None and t.s_gente is not None else nada
            res = np.full(len(xs), resta)
            if not bueno:
                q, res = q * FLOJO, res + FLOJO_RESTA
            for u0, u1 in self.usadas.get(t.ruta, ()):   # ya salió en otro video de este armado
                res = res + OTRA_PLANTILLA * np.where((xs < u1) & (xs + d > u0), 2.5, 0.4)
            columnas.append((np.full(len(xs), k), xs, c, m, np.full(len(xs), np.nan if pl is None else pl), g, q, res,
                             np.full(len(xs), not bueno)))
        if not columnas:
            return []
        de, xs, c, m, pl, g, q, res, flojo = (np.concatenate(z) for z in zip(*columnas))
        hay = ~np.isnan(c)
        pesa, z = 0.0, np.full(len(c), np.nan)
        if hay.any():                                    # cuánto destaca cada trozo entre lo que hay para este hueco
            medio, tope = np.percentile(c[hay], [50, 98])
            pesa = float(np.clip((tope - medio) / DESTACA, 0.0, 1.0))
            z = np.clip((c - medio) / max(1e-4, float(tope - medio)), -0.5, 1.15)
        suma, pesos = np.zeros(len(xs)), np.zeros(len(xs))
        for nombre, val in (("calidad", q), ("contenido", z), ("camara", m), ("plano", pl), ("gente", g)):
            w = PESO[nombre] * (pesa if nombre == "contenido" else 1.0)
            esta = ~np.isnan(val)
            suma[esta] += w * val[esta]
            pesos[esta] += w
        s = suma / np.maximum(pesos, 1e-6) - res
        van, por, aparte = [], {}, max(0.8 * d, 0.5)
        nulo = lambda x: None if np.isnan(x) else float(x)        # noqa: E731
        for k in np.argsort(-s):                         # de cada toma, sus mejores trozos sin pisarse
            ya = por.setdefault(int(de[k]), [])
            if len(ya) >= self.trozos or any(abs(xs[k] - y) < aparte for y in ya):
                continue
            ya.append(xs[k])
            van.append({"t": self.tomas[int(de[k])], "x": float(xs[k]), "s": float(s[k]), "clip": nulo(c[k]), "cam": nulo(m[k]),
                        "plano": nulo(pl[k]), "q": float(q[k]), "flojo": bool(flojo[k])})
            if len(van) >= max(CANDIDATOS, 2 * len(self.huecos)):
                break
        return van

    @staticmethod
    def _inicios(a, b, d):
        if b - a < d - 1e-6:
            return []
        n = int((b - a - d) / PASO + 1e-6)
        return [a + k * PASO for k in range(n + 1)] or [a]

    # ---- el reparto
    def _seguidos(self, i, e, o):
        """Lo que resta que el hueco i (e) y el i + 1 (o) vayan seguidos."""
        ri, rj = self.ref[i], self.ref[i + 1]
        sigue = float(ri @ rj) if ri is not None and rj is not None else 0.0
        d = float(self.huecos[i]["dur"])
        if e["t"] is o["t"]:
            if sigue >= REF_SIGUE:                       # la referencia sigue en el mismo plano: la toma sigue corrida
                return 0.0 if 0.0 <= o["x"] - (e["x"] + d) <= 0.6 else 0.30
            return SEGUIDA
        if e["t"].h is None or o["t"].h is None:
            return 0.0
        c = float(self._huella(e, d) @ self._huella(o, float(self.huecos[i + 1]["dur"])))
        tope = max(IGUAL, sigue + 0.02)
        return IGUAL_RESTA * min(1.0, (c - tope) / 0.04 + 0.4) if c > tope else 0.0

    @staticmethod
    def _huella(e, d):
        import numpy as np
        t = e["t"]
        return t.h[int(np.argmin(np.abs(t.ts - (e["x"] + d / 2.0))))] if not t.foto else t.h[0]

    def _repetir(self, i, e, van):
        """Lo que resta usar en i una toma que ya está en otros huecos."""
        d, veces, resta = float(self.huecos[i]["dur"]), 0, 0.0
        for j, o in enumerate(van):
            if j == i or o is None or o["t"] is not e["t"]:
                continue
            veces += 1
            dj = float(self.huecos[j]["dur"])
            hueco = max(o["x"] - (e["x"] + d), e["x"] - (o["x"] + dj))
            if e["t"].foto or hueco < -0.05:
                resta += PISA
            elif hueco < CERCA_S and abs(i - j) > 1:
                resta += CERCA
        return resta + REPITE[min(veces, len(REPITE) - 1)] + max(0, veces - len(REPITE) + 1) * 0.35

    def _vale(self, i, e, van):
        s = e["s"] - self._repetir(i, e, van)
        if i and van[i - 1] is not None:
            s -= self._seguidos(i - 1, van[i - 1], e)
        if i + 1 < len(van) and van[i + 1] is not None:
            s -= self._seguidos(i, e, van[i + 1])
        return s

    def repartir(self):
        """[elegido por hueco]: primero los huecos que más pierden sin su mejor toma; luego, cambios mientras sume."""
        n = len(self.huecos)
        van = [None] * n

        def apuro(i):
            c = self.cand[i]
            otra = next((e["s"] for e in c if e["t"] is not c[0]["t"]), -1.0) if c else 9.0
            return -(c[0]["s"] - otra) if c else 9.0
        for i in sorted(range(n), key=apuro):
            if self.cand[i]:
                van[i] = max(self.cand[i], key=lambda e: self._vale(i, e, van))
        orden = [i for i in range(n) if self.cand[i]]
        for _v in range(VUELTAS):
            cambios = 0
            self.rng.shuffle(orden)
            for i in orden:
                actual = self._vale(i, van[i], van)
                mejor = max(self.cand[i], key=lambda e: self._vale(i, e, van))
                if mejor is not van[i] and self._vale(i, mejor, van) > actual + 1e-6:
                    van[i] = mejor
                    cambios += 1
            for k in range(len(orden) - 1):              # y de a dos: la toma que quieren los dos, para el que más gana
                i, j = orden[k], orden[k + 1]
                if van[i]["t"] is van[j]["t"]:
                    continue
                ei = next((e for e in self.cand[i] if e["t"] is van[j]["t"]), None)
                ej = next((e for e in self.cand[j] if e["t"] is van[i]["t"]), None)
                if ei is None or ej is None:
                    continue
                antes = self._vale(i, van[i], van) + self._vale(j, van[j], van)
                prueba = list(van)
                prueba[i], prueba[j] = ei, ej
                if self._vale(i, ei, prueba) + self._vale(j, ej, prueba) > antes + 1e-6:
                    van = prueba
                    cambios += 1
            if not cambios:
                break
        self.elegido = van
        return van

    def con_el_juez(self, malo, fijos=()):
        """(29-dic, mejora 3270) Cada plano elegido lo mira el juez: malo(elegido, segundos, None o el que saldría) -> motivo o «». El que
        da por malo cede a su mejor recambio que el juez deje pasar; si no hay, se queda (nunca un hueco vacío)."""
        import collections
        van, r = self.elegido, {"vistos": 0, "malos": 0, "cambiados": 0, "quedan": [], "motivos": collections.Counter()}
        caen = []
        for i, e in enumerate(van):
            if e is None or e["t"].foto or i in fijos:
                continue
            r["vistos"] += 1
            m = malo(e, float(self.huecos[i]["dur"]), None)
            if m:
                caen.append(i)
                r["motivos"][m] += 1
        r["malos"] = len(caen)
        for i in caen:
            e, d = van[i], float(self.huecos[i]["dur"])
            suelo = self._vale(i, e, van) - JUEZ_CEDE
            otros = sorted(((self._vale(i, o, van), k, o) for k, o in enumerate(self.cand[i])
                            if o is not e and not o["t"].foto and not o["flojo"]), key=lambda x: (-x[0], x[1]))
            nuevo = next((o for v, _k, o in otros[:JUEZ_PRUEBAS] if v >= suelo and not malo(o, d, e)), None)
            if nuevo is None:
                r["quedan"].append(i)
            else:
                van[i] = nuevo
                r["cambiados"] += 1
        return r

    def medidas(self):
        """Lo que quedó, en números (para el registro y las pruebas)."""
        van = [(i, e) for i, e in enumerate(self.elegido) if e is not None]
        usos = {}
        for _i, e in van:
            usos[e["t"].ruta] = usos.get(e["t"].ruta, 0) + 1

        def media(xs):
            xs = [x for x in xs if x is not None]
            return round(sum(xs) / len(xs), 3) if xs else None
        azar = []                                        # el parecido de una toma cualquiera, para saber si se nota
        for i, _e in van:
            cs = [c["clip"] for c in self.cand[i] if c["clip"] is not None]
            if cs:
                azar.append(sorted(cs)[len(cs) // 2])
        return {"huecos": len(self.huecos), "llenos": len(van), "tomas": len(usos), "mas_usada": max(usos.values() or [0]),
                "parecido": media([e["clip"] for _i, e in van]), "parecido_medio": media(azar),
                "camara": media([e["cam"] for _i, e in van]), "plano": media([e["plano"] for _i, e in van]),
                "flojos": sum(1 for _i, e in van if e["flojo"]), "fotos": sum(1 for _i, e in van if e["t"].foto)}


def _partir_largos(huecos, tomas, log):
    """Un hueco más largo que la mejor toma no se puede llenar: se parte por la mitad (lo único que mueve los cortes)."""
    largo = max([b - a for t in tomas if not t.foto for a, b in t.tramos(False)] or [0.0])
    out, partidos = [], 0
    for h in huecos:
        d = float(h["dur"])
        if largo <= 0 or d <= largo + 1e-6:
            out.append(h)
            continue
        n = int(math.ceil(d / largo))
        partidos += 1
        for k in range(n):
            a, b = float(h["ini"]) + d * k / n, float(h["ini"]) + d * (k + 1) / n
            out.append(dict(h, ini=round(a, 3), fin=round(b, 3), dur=round(b - a, 3), entra=h.get("entra") if k == 0 else "corte"))
    if partidos:
        log("  otro: %d plano%s de la referencia dura%s más que cualquiera de tus tomas (%.1f s): va%s en dos o más." % (
            partidos, "" if partidos == 1 else "s", "" if partidos == 1 else "n", largo, "" if partidos == 1 else "n"))
    return out


def _final(rep, info, elegidas):
    """El final con logo de la referencia (su imagen casi negra): el trozo que mejor se ve de una toma que no esté al lado."""
    largo = float(info.get("dur") or 0.0) - (float(rep.huecos[-1].get("fin") or 0.0) if rep.huecos else 0.0)
    if largo <= 0.5:
        return None
    cerca = {e[0].get("ruta") for e in elegidas[-3:]}
    mejor = None
    for t in rep.tomas:
        if t.foto or t.ruta in cerca:
            continue
        for a, b in t.tramos():
            for x in rep._inicios(a, b, largo):
                s = t.media(t.vale, x, largo) - (HORIZONTAL_EN_VERTICAL if t.recorta else 0.0)
                if mejor is None or s > mejor[0]:
                    mejor = (s, t, x)
    return None if mejor is None else {"item": mejor[1].v, "ini": mejor[2]}


def elegir_tomas(ar, analisis, info, log=print, con_g=False):
    """[(toma, inicio, duración)] una por hueco, y el plano final: lo mismo que devuelve armar_ref.elegir_tomas (y deja apuntado
    lo mismo en ella), elegido como dice arriba. info["planos"] solo cambia si un hueco se tuvo que partir."""
    import otro
    receta = _reparto(ar)
    vertical = bool(info.get("vertical", True))
    g = receta._planes(analisis, otro.TIPO, "vertical" if vertical else "horizontal", preparar=True)
    items = [otro.limpia(i) for i in g["decisiones"](list(analisis.get("items") or []))]
    plan = g["Planificador"](items, float(getattr(receta, "FPS", 24)))
    huecos = list(info["planos"])
    fotos_intro = {}
    if info.get("automatico"):                           # las del programa: su intro de fotos y su ritmo, como siempre
        huecos, fotos_intro = _de_las_automaticas(ar, plan, info, items, vertical, log)
    vids = _tomas(plan, items, vertical, huecos, log)
    if not vids:
        raise RuntimeError("no hay tomas para «%s»" % (info.get("nombre") or ""))
    tomas = [_Toma(v, plan, vertical, ar.VERTICAL_ESCALA) for v in vids]
    if len(vids) < POCAS * len(huecos) and not info.get("automatico"):
        fotos = [f for f in items if f.get("tipo") == "foto" and not f.get("descartar")
                 and bool(f.get("horizontal", True)) != vertical]
        if fotos:
            log("  otro: pocas tomas (%d para %d planos): entran también tus fotos (%d)." % (len(vids), len(huecos), len(fotos)))
            tomas += [_Toma(f, plan, vertical, 1.0) for f in fotos]
    try:
        import ia_tomas
        hs = ia_tomas.leer_huellas()
        for t in tomas:
            try:
                t.huellas(hs.get("%s|%d" % (os.path.basename(t.ruta), os.path.getsize(t.ruta))))
            except OSError:
                pass
    except Exception as ex:
        log("  otro: sin las huellas de imagen (%s): se elige por cómo se ven." % ex)
    huecos = _partir_largos(huecos, tomas, log)
    if not any(h.get("mov") for h in huecos) and info.get("carpeta") and not info.get("automatico"):
        try:                                             # el movimiento de la referencia: una vez, y queda en su info.json
            import plantilla_ref
            ref = [os.path.join(info["carpeta"], f) for f in os.listdir(info["carpeta"]) if f.lower().startswith("referencia.")]
            if ref and plantilla_ref.movimientos(info, ref[0], log):
                plantilla_ref._guardar_info(info)
        except Exception:
            pass
    rng = random.Random(4242 + sum(ord(ch) for ch in str(info.get("nombre") or "")))
    rep = Reparto(ar, plan, tomas, huecos, info, [x[:3] for x in ar._VARIEDAD["tomas"]], rng)
    van = rep.repartir()
    _que_lo_vea_el_juez(rep, items, vertical, set(fotos_intro), con_g, log)
    elegidas, fotos_en, sin_nada = [], dict(fotos_intro), 0
    de_video = [e for e in van if e is not None and not e["t"].foto]
    for i, (h, e) in enumerate(zip(huecos, van)):
        d = float(h["dur"])
        if e is None:                                    # ni partido cupo nada: la de antes, nunca un hueco vacío
            sin_nada += 1
            e = van[i - 1] if i and van[i - 1] is not None else (de_video[0] if de_video else None)
            if e is None:
                raise RuntimeError("ninguna toma da para los planos de «%s»" % (info.get("nombre") or ""))
        if e["t"].foto:
            fotos_en[i] = e["t"].v
            e = de_video[i % len(de_video)] if de_video else e       # debajo, por si DaVinci no pone la foto
        elegidas.append((e["t"].v, round(float(e["x"]), 2), d))
    info["planos"] = list(huecos)
    m = rep.medidas()
    f = ar.elegir_tomas
    f.plan, f.paso_calidad, f.fotos, f.calcados = plan, g.get("PASO_CALIDAD", 0.5), fotos_en, set()
    f.movimiento, f.revisar, f.juez, f.otro = (None, m["camara"]), [], None, m
    # a su velocidad: aquí la cámara lenta es la de la referencia (sus speed ramps: hueco["rampa"]), no 1 de cada 4
    ar.calcar.fotos, ar.calcar.rampa = {}, {}
    ar.calcar.vel = {i: 1.0 for i in range(len(elegidas))}
    for it, ini, d in elegidas:                          # para que el siguiente video de este armado use otras
        ar._VARIEDAD["tomas"].append((it["ruta"], ini, ini + d, None))
    log("  otro: %d planos con los cortes de la referencia, %d tomas distintas (la que más sale, %d ve%s)%s%s." % (
        len(elegidas), m["tomas"], m["mas_usada"], "z" if m["mas_usada"] == 1 else "ces",
        "; parecido con su plano %.2f (una toma cualquiera: %.2f)" % (m["parecido"], m["parecido_medio"])
        if m["parecido"] is not None else "; sin huellas de imagen: por cómo se ven",
        "; cámara %.0f %%" % (100 * m["camara"]) if m["camara"] is not None else ""))
    if m["flojos"] or sin_nada:
        log("  otro: %d plano%s sin una toma buena de su largo: va lo mejor que hay (con más material, mejor)." % (
            m["flojos"] + sin_nada, "" if m["flojos"] + sin_nada == 1 else "s"))
    try:
        ar.anotar_usos(info, huecos, elegidas)
    except Exception:
        pass
    final = _final(rep, info, elegidas)
    return (elegidas, final, g) if con_g else (elegidas, final)


def _que_lo_vea_el_juez(rep, items, vertical, fijos, con_g, log):
    """(29-dic, mejora 3270; VISTO en la boda 62 armada como «Otro»: en los tráilers nadie miraba lo elegido, y la revisión del video ya
    hecho encontró 8 planos con alguien delante de la cámara) El juez de cuadros, con su pregunta sin fiesta (vision_otro.PROMPT_JUEZ): que nadie
    salga, o de espaldas, aquí no es malo, así que no se le piden las medidas de cabezas ni de novios."""
    try:
        import mejoras
        if not mejoras.activa(3270):
            return None
        import juez_plan
        import otro
        fresco = juez_plan._Fresco(log, not (con_g or os.environ.get("TRAILER_JUEZ_CUADROS") == "1"))
        fresco.se_ve(vertical, items, otro.TIPO)
        try:
            fresco.adelantar([(e["t"].v, float(e["x"]), float(rep.huecos[i]["dur"])) for i, e in enumerate(rep.elegido)
                              if e is not None and not e["t"].foto and i not in fijos])

            def malo(e, d, sale):
                x = float(e["x"])
                it = fresco._como_se_ve(e["t"].v, x, d)
                m = fresco._juez_muestra(it, x, d, sale is not None) or (fresco.mancha(it, x, d) if fresco.todo else "")
                nota = fresco.media(it, x, d)
                if sale is None:                         # del plan: solo si de verdad se ve mal, no por un instante
                    return m if m and (nota is None or nota < JUEZ_SE_QUEDA) else ""
                if m or nota is None:
                    return m or "sin mirar"
                x0, d0 = float(sale["x"]), d
                de_antes = fresco.media(fresco._como_se_ve(sale["t"].v, x0, d0), x0, d0)
                return "" if nota >= (de_antes or 0.0) + JUEZ_GANA else "no gana"
            r = rep.con_el_juez(malo, fijos)
        finally:
            fresco.cerrar()
    except Exception as ex:
        log("  otro: sin la revisión del juez (%s)" % ex)
        return None
    if r["malos"]:
        n = len(r["quedan"])
        log("  otro: el juez vio %d plano%s malo%s de %d (%s): %d por otra toma%s." % (
            r["malos"], "" if r["malos"] == 1 else "s", "" if r["malos"] == 1 else "s", r["vistos"],
            ", ".join("%s %d" % mc for mc in r["motivos"].most_common(3)), r["cambiados"],
            "; %d se queda%s, no hay con qué" % (n, "" if n == 1 else "n") if n else ""))
    return r


def _de_las_automaticas(ar, plan, info, items, vertical, log):
    """AUTOMATICO 1-3 y Horizontal 1-2 en un «otro»: sus cortes al ritmo y su intro de fotos, con lo que hay."""
    buenas = sum(1 for v in items if v.get("tipo") in ("video", "dron") and not v.get("descartar")
                 and (v.get("tipo") == "video" and not v.get("horizontal", True)) == vertical)
    if info.get("ritmo"):
        try:
            import automaticas
            nuevos = automaticas.replanear(info, max(1, 2 * buenas))
            if nuevos:
                info["planos"] = nuevos
        except Exception as ex:
            log("  otro: los cortes de siempre (%s)" % ex)
    fotos = {}
    try:
        if vertical:
            ar._ritmo_variado(info, log)
        else:
            ar._intro_corta(info, log)
            fotos = ar._fotos_intro(plan, info["planos"], False)
    except Exception as ex:
        log("  otro: sin fotos en la intro (%s)" % ex)
    return list(info["planos"]), fotos

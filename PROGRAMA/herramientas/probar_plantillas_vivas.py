# -*- coding: utf-8 -*-
"""probar_plantillas_vivas.py - (27-dic) Prueba fija de las mejoras 3103 a 3108: la fiesta con su canción y al ritmo, el avance, los gráficos en movimiento y
sus sonidos, en las plantillas cortas y en los videos de 15, 30 y 45 min. Sin DaVinci, sin tarjeta y sin material: con datos inventados. Sale con 1 si algo falla."""
import os, sys
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: F401
import armar_ref, graficos_mov, largos_vivos, reparto, sonido_visto
sys.stdout.reconfigure(encoding="utf-8")
MAL = []


def ve(bien, dice):
    print(("  bien  " if bien else "  MAL   ") + dice)
    if not bien:
        MAL.append(dice)


def toma(n, mom, escena, k, **m):
    return dict({"ruta": "x%s.mov" % n, "nombre": n, "tipo": "video", "momento": mom, "horizontal": True, "dur": 30.0, "der": {"escena": {"nombre": escena, "n": k}}}, **m)


es = [{"m": "IGLESIA", "tomas": [toma("a", "IGLESIA", "votos y anillos", 4)]}, {"m": "FIESTA", "tomas": [toma("b", "FIESTA", "bendición en la casa", 7)]},
      {"m": "FIESTA", "tomas": [toma("c", "FIESTA", "entrada a la recepción", 8)]}, {"m": "FIESTA", "tomas": [toma("d", "FIESTA", "hora loca", 20)]}]
ve(reparto.de_fiesta(es) == [False, False, True, True], "la bendición en la casa no es la fiesta; la entrada al salón, sí")
# una canción de 120 s con compases de 2 s que sube a los 72 s
g = [i * 0.5 for i in range(240)]
ritmo = {"golpes": g, "acentos": [10.0 if x >= 72 else 6.0 for x in g], "compases": [i * 2.0 for i in range(60)], "subida": 72.0}
hu = [{"ini": i * 4.0, "fin": i * 4.0 + 4.0, "dur": 4.0} for i in range(30)]
ve(abs((reparto.donde_entra({"ritmo": ritmo}, hu) or 0) - 72.0) < 0.1, "sin cambio de canción, la fiesta entra en la frase que sube")
ve(reparto.donde_entra({"fiesta_desde": 50.0}, hu) == 50.0, "si la canción cambia, ahí")
ho = [dict(h) for h in hu]
ok = reparto.a_la_fiesta(ho, 0, {"ritmo": ritmo}, 72.0)
seg = [h for h in ho if h.get("fiesta")]
ve(ok and abs(seg[0]["ini"] - 72.0) < 0.06 and ho[-1] == hu[-1], "los cortes de la fiesta empiezan en su golpe y el cierre no se toca")
ve(all(abs(a["fin"] - b["ini"]) < 0.002 for a, b in zip(ho, ho[1:])) and min(h["dur"] for h in ho) >= 0.85, "sin huecos ni planos de menos de 0,85 s")
ve(len(seg) >= 18 and sum(h["dur"] for h in seg) / len(seg) < 2.4, "y van al compás: %d planos de %.1f s de media" % (len(seg), sum(h["dur"] for h in seg) / max(1, len(seg))))


class Plan:
    _mapas = {}


class Sabe:
    @staticmethod
    def notas(_v):
        return []


v = toma("f", "FIESTA", "hora loca", 20, vista={"nit": [30.0] * 40 + [6.0] * 20}, ia={"instantes_dicho": {
    "4.5": [8, "novia riendo con sus amigas"], "10.5": [3, "alguien de espaldas"], "13.5": [8, "alguien bebiendo de una botella"], "25.5": [9, "todos bailando"]}, "instantes": []})
r = reparto._ratos_dichos(Plan, v, Sabe)
ve(len(r) == 1 and r[0][0] <= 4.5 <= r[0][1], "de la hora loca, solo el instante bueno, nítido y sin botellas (%s)" % r)
el, hq, mo = [(toma("t%d" % i, "FIESTA", "ramo", 16), 0.0, h["dur"]) for i, h in enumerate(hu[:20])], [dict(h) for h in hu[:20]], ["FIESTA"] * 20
n = armar_ref.partir_avance(el, hq, mo, {"automatico": True, "ritmo": ritmo})
ve(n >= 1 and len(el) == len(hq) == len(mo) and max(h["dur"] for h in hq[:3]) <= 2.1, "el avance, sin planos de compás y medio o más")
# ella, de la bata al vestido, aunque un plano no quepa donde tocaría; los detalles no se mueven
hh = lambda n, h, d, **m: toma(n, "MAQUILLAJE", "preparativos", 1, hora="2026-11-14T%s:00" % h, dur=d, ia={"escena": m.pop("dice", "La novia sonríe")}, **m)
v1, v2, v3, ob = hh("vestido", "15:24", 30.0), hh("bata", "12:47", 30.0), hh("maquillaje", "13:42", 30.0), hh("zapatos", "11:46", 30.0, dice="Zapatos y ramo sobre la cama")


class PlanH:
    _mapas = {}
    @staticmethod
    def utiles(v, _m=None):
        return [(0.5, v["dur"] - 0.5)]
    @staticmethod
    def vista(_v):
        return None


ep = [(v1, 5.0, 3.0), (ob, 1.0, 2.0), (v3, 4.0, 2.0), (v2, 3.0, 4.0), (v1, 12.0, 3.0), (v1, 20.0, 3.0)]
hp = [{"ini": 0.0, "fin": 3.0, "dur": 3.0}] * 6
reparto.preparativos_en_orden(armar_ref, PlanH, ep, hp)
ve([e[0]["nombre"] for e in ep] == ["bata", "zapatos", "maquillaje", "vestido", "vestido", "vestido"] and [e[2] for e in ep] == [3.0, 2.0, 2.0, 4.0, 3.0, 3.0],
   "ella, de la bata al vestido, y los detalles en su sitio (%s)" % [e[0]["nombre"] for e in ep])
# los gráficos
ve(all(graficos_mov.icono_de(m, t) in graficos_mov.ICONOS for m in ("MAQUILLAJE", "IGLESIA", "FIESTA", "") for t in ("boda", "xv", "bautizo", "graduacion", "cumpleanos", "otro")),
   "cada capítulo de cada evento tiene su icono")
W, H = 320, 180
c = [graficos_mov.cuadro_marco(t, 4.0, W, H, "anillos").sum() for t in (0.0, 0.7, 2.0, 3.99)]
ve(c[0] < 1 and 0 < c[1] < c[2] and c[3] < 0.05 * c[2], "el marco se dibuja, se queda y se va")
pl, x = [], 0
for mom, esc, d in (("IGLESIA", "ceremonia", 4), ("IGLESIA", "votos y anillos", 4), ("CASA", "bendición en la casa", 6), ("FIESTA", "entrada a la recepción", 2), ("FIESTA", "brindis", 1),
                    ("FIESTA", "brindis", 2), ("FIESTA", "brindis", 2), ("FIESTA", "ramo", 4)):
    pl.append({"a": x, "b": x + d * 30, "mom": mom, "escena": esc, "nota": 0.0})
    x += d * 30
m = graficos_mov.donde_marcos(pl, lambda a, b: True, 30.0, False, 180.0)
ve([(a // 30, q) for a, _n, q in m] == [(4, "IGLESIA"), (16, "FIESTA")], "los anillos en los votos y las copas en el brindis, aunque lo corten varios planos (%s)" % m)
ve(not graficos_mov.donde_marcos(pl, lambda a, b: False, 30.0, False, 180.0), "donde hay un texto, ningún marco")
ve(len(graficos_mov.donde_marcos(pl, lambda a, b: True, 30.0, True, 60.0)) == 1, "en un reel, uno solo")
# los sonidos
s = lambda e: [q[1] for q in sonido_visto.que_suena(toma("s", "FIESTA", e, 9), 2.0)]
ve(s("ramo") == ["RAMO VUELA"] and s("entrada a la recepción") == ["ENTRAN"] and not s("bendición en la casa") and not s("brindis"), "suena lo que se ve, por la escena del día")
# ---- los videos de 15, 30 y 45 min (largos_vivos y lo de los largos de graficos_mov y sonido_visto)
F = 24


def plano(mom, esc, s, cosas=False, foto=False, **m):
    """Un plano de un largo: su toma, y s segundos en la línea."""
    n = "p%d" % (plano.n)
    plano.n += 1
    it = toma(n, mom, esc, 5, tipo="foto" if foto else "video", ia={"escena": "Zapatos y ramo sobre la cama" if cosas else "La novia sonríe"}, prota=not cosas)
    if foto:
        it.update(caras=[] if cosas else ["ella"], florence={"en": "A pair of shoes and a bouquet on a bed" if cosas else "A woman in a wedding dress"})
    return dict({"tipo": it["tipo"], "item": it, "ini": 3.0, "dur_f": int(s * F), "momento": mom}, **m)


plano.n = 0
cosa, gente = plano("MAQUILLAJE", "preparativos", 3, cosas=True), plano("MAQUILLAJE", "preparativos", 3)
ve(largos_vivos.solo_cosas(plano("MAQUILLAJE", "preparativos", 3, True, True)["item"]) and not largos_vivos.solo_cosas(plano("MAQUILLAJE", "preparativos", 3, False, True)["item"])
   and largos_vivos.solo_cosas(cosa["item"]) and not largos_vivos.solo_cosas(gente["item"]), "largo: se sabe qué foto y qué toma son de solo cosas")
o = largos_vivos.cosas_repartidas([False, False, True, True, True, True, False, False, False, False, False, True, False])
c = [k in (2, 3, 4, 5, 11) for k in o]
ve(sorted(o) == list(range(13)) and not any(a and b for a, b in zip(c, c[1:])) and [k for k in o if k not in (2, 3, 4, 5, 11)] == [0, 1, 6, 7, 8, 9, 10, 12],
   "largo: cuatro detalles en fila se reparten y la gente sigue en su orden (%s)" % o)
ve(largos_vivos.cosas_repartidas([False, True, False]) == [0, 1, 2] and largos_vivos.cosas_repartidas([True, True, True]) == [0, 1, 2], "largo: si ya está bien, o no hay con quién, no se toca")
res = [cosa, plano("MAQUILLAJE", "preparativos", 2, True), plano("MAQUILLAJE", "preparativos", 2, True)] + [plano("MAQUILLAJE", "preparativos", 2) for _ in range(3)] + \
    [plano("FIESTA", "bendición en la casa", 2, foto=k % 2 == 1) for k in range(8)] + [plano("FIESTA", "ramo", 2) for _ in range(2)]
q = largos_vivos.sobran_del_resumen(res)
ve([k for k, p in q if p == "cosas"] == [1, 2] and len([1 for k, p in q if p == "escena"]) == 8 - largos_vivos.RES_ESCENA and all(res[k]["tipo"] == "foto" for k, p in q if p == "escena"
                                                                                                                                       and k in (7, 9, 11, 13)),
   "largo: del resumen sobran los zapatos seguidos y la bendición de más, las fotos primero (%s)" % q)
ve(largos_vivos.abre_con_gente(res) and not largos_vivos.solo_cosas(res[0]["item"]), "largo: el resumen abre con ella")
fo = lambda d, h, c: {"dhash": d, "hora": "2026-11-14T16:57:%02d" % h, "caras": c}      # noqa: E731
ve(largos_vivos.casi_iguales(fo("0f0f", 1, ["a"]), fo("0f0e", 50, [])) and largos_vivos.casi_iguales(fo("fffff", 1, ["a"]), fo("0", 5, ["a"])) and
   not largos_vivos.casi_iguales(fo("fffff", 1, ["a"]), fo("0", 5, ["b"])) and not largos_vivos.casi_iguales(fo("ffffffffff", 1, ["a"]), fo("0", 5, ["a"])),
   "largo: se sabe cuándo dos fotos seguidas son la misma")
fi = [plano("FIESTA", "bendición en la casa", 70, en_vivo=True), plano("FIESTA", "bendición en la casa", 6), plano("FIESTA", "bendición en la casa", 40), plano("FIESTA", "entrada a la recepción", 60, en_vivo=True, show=True),
      plano("FIESTA", "brindis", 3), plano("FIESTA", "baile", 4, foto=True), plano("FIESTA", "baile", 4, foto=True), plano("FIESTA", "vals", 4, foto=True, bloque_clave="vals"),
      plano("FIESTA", "primer baile", 90, en_vivo=True, show=True), plano("FIESTA", "baile", 4, fiesta_ritmo=True), plano("FIESTA", "ramo", 4, fiesta_ritmo=True), plano("FIESTA", "hora loca", 4, fiesta_ritmo=True), plano("FIESTA", "ramo", 7, heroe=True)]
ini = [sum(p["dur_f"] for p in fi[:k]) for k in range(len(fi))]
rezo, brindis = {"item": fi[0]["item"], "tipo": "PASTOR"}, {"item": fi[4]["item"], "tipo": "BRINDIS"}
poco = [dict(fi[0], dur_f=30 * F)] + fi[1:]
ve(largos_vivos.entra(fi) == 3 and largos_vivos.sitios_de_la_voz(rezo, poco, ini, 20 * F, [1, 2, 4, 9], F) == [1, 2] and largos_vivos.sitios_de_la_voz(brindis, fi, ini, 5 * F, [1, 4, 9], F) == [1, 4],
   "largo: un rezo, solo antes de la fiesta; y nada hablado sobre lo que va al ritmo")
ve(largos_vivos.sitios_de_la_voz(rezo, fi, ini, 20 * F, [1, 2, 4, 9], F) == [], "largo: y si de esa escena ya se oye más de un minuto en vivo, ni ahí")
fi[3]["item"]["hora"], civil = "2026-11-14T18:40:00", {"item": toma("v", "FIESTA", "votos y anillos", 6, hora="2026-11-14T20:00:00"), "tipo": "VOTOS"}
ve(largos_vivos.sitios_de_la_voz(civil, fi, ini, 5 * F, [1, 4, 9], F) == [1, 4], "largo: los votos de una boda civil, dichos ya en el salón, no son «de antes»")
zo = [("APERTURA", 0, 0, res), ("MAQUILLAJE", 2000, 0, [plano("MAQUILLAJE", "preparativos", 6), plano("MAQUILLAJE", "preparativos", 4, True), plano("MAQUILLAJE", "preparativos", 5), plano("MAQUILLAJE", "preparativos", 200)]),
      ("IGLESIA", 7200, 0, [plano("IGLESIA", "entrada a la iglesia", 7), plano("IGLESIA", "votos y anillos", 60, en_vivo=True), plano("IGLESIA", "ceremonia", 5, foto=True), plano("IGLESIA", "votos y anillos", 80, en_vivo=True, votos=True)]),
      ("FIESTA", 7200 + 152 * F, 0, fi)]
pl = graficos_mov.planos_de_largo(zo, F)
ve([q["mom"] for q in pl if q["zona"] == "FIESTA"][:4] == ["CASA"] * 3 + ["FIESTA"] and [q["vivo"] for q in pl if q["zona"] == "FIESTA"] == [True, False, False, True, False, False, False, True, True, False, False, False, True],
   "largo: se sabe qué va en vivo, qué es un bloque del vals y qué es de la casa")
todo = lambda a, b: True      # noqa: E731
m = graficos_mov.donde_marcos_largo(pl, todo, F)
voto = 7200 + 67 * F
ve([q for _a, _n, q in m] == ["MAQUILLAJE", "IGLESIA", "FIESTA"] and m[1][0] == voto and all(not p["vivo"] for a, n, _q in m for p in pl if p["a"] < a + n and p["b"] > a),
   "largo: el corazón, los anillos en el plano que presenta los votos y las copas en el brindis; nada en vivo (%s)" % [(round(a / F, 1), q) for a, _n, q in m])
ve(all(b[0] - a[0] >= graficos_mov.LARGO_CADA_S * F for a, b in zip(m, m[1:])), "largo: y de un marco a otro, unos minutos")
t = graficos_mov.donde_tres_largo(pl, todo, F, zo[3][1] + ini[3], zo[3][1] + ini[-1], 2)
ve(len(t) == 2 and all(not p["vivo"] and p["mom"] == "FIESTA" for a, n, _t in t for p in pl if p["a"] < a + n and p["b"] > a) and all(graficos_mov.LARGO_TRES_S[0] <= n / F <= graficos_mov.LARGO_TRES_S[1] for _a, n, _t in t)
   and t[1][0] - t[0][0] >= graficos_mov.LARGO_TRES_LEJOS_S * F, "largo: las tres a la vez, de corte a corte, dos veces y nunca sobre lo que va en vivo ni el vals (%s)" % [round(a / F) for a, _n, _t in t])
gm_plan = graficos_mov.plan_de_largo(zo, F, {"seg": 1800, "fiesta_f": zo[3][1] + ini[3], "fiesta_modo": "baile"}, "boda", [], [], [], None, log=lambda *_a: None, buenos=[])
ve(gm_plan[0] == [] and len(gm_plan[1]) == 3, "largo: sin tres tomas que quepan, solo los marcos")
bu = [(20.0 - k, toma("c%d" % k, "FIESTA", ("brindis", "ramo", "pastel", "liga", "baile", "música en vivo")[k % 6], 30 + k, ia={"escena": "La novia baila"}), 4.0, [0.4, 0.4, 0.4, 0.5, 0.5, 0.6]) for k in range(6)]
gm_plan = graficos_mov.plan_de_largo(zo, F, {"seg": 1800, "fiesta_f": zo[3][1] + ini[3], "fiesta_modo": "baile"}, "boda", [], [], [], None, log=lambda *_a: None, buenos=bu)
ve([len(x["tomas"]) for x in gm_plan[0]] == [3, 3] and len({v["ruta"] for x in gm_plan[0] for v, _a, _x in x["tomas"]}) == 6 and all(x["golpes"][0] == 0.0 and len(x["golpes"]) == 3 for x in gm_plan[0]),
   "largo: cada vez, con otras tomas")
ve(not graficos_mov.plan_de_largo(zo, F, {"seg": 1800}, "boda", [], [(0, 10 ** 6)], log=lambda *_a: None)[1], "largo: donde hay un texto o una voz, ningún marco")
oido = {"paso": 4.0, "vitores": [0.0, 0.0, 0.9, 0.9, 0.0], "aplausos": [0.0] * 5}
ra = lambda **k: dict(toma("r", "FIESTA", "ramo", 9), **k)      # noqa: E731
g_l = lambda it, s0, muda=True: [c["tipo"] for c in sonido_visto.guion_de_largo([(100.0, 6.0, it, s0, muda), (110.0, 200.0, toma("z", "FIESTA", "baile", 3), 0.0, True)], 900.0, {"RAMO VUELA": ["x"]})]      # noqa: E731
ve(g_l(ra(oido=oido), 8.0) == ["RAMO VUELA"] and not g_l(ra(oido=oido), 0.0) and not g_l(ra(), 8.0) and not g_l(ra(oido=oido), 8.0, False),
   "largo: gente celebrando, solo donde el oído la oyó y la toma va muda")
# ---- las tomas de pie llenan la pantalla en los largos, y nunca sin cabeza (27-dic, mejora 3150)
import types  # noqa: E402
import bt_suelto  # noqa: E402
import juez_plan  # noqa: E402
_f = bt_suelto.funciones(("_de_pie", "de_pie_llenas")) if hasattr(bt_suelto, "funciones") else None
if _f is None:
    import re as _re
    _s = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "armado", "build_trailers.py"), encoding="utf-8").read().replace("\r\n", "\n")
    _g = {"DE_PIE_LLENA_MIN": 1000, "VERTICAL": False, "_mejora": lambda n: True, "TIPO_EVENTO": "boda", "aviso": print, "_se_ve": lambda p, fps: (p["ini"], p["ini"] + 3.0),
          "resolve": types.SimpleNamespace(SCALE_FILL=3)}
    for _n in ("_de_pie", "de_pie_llenas"):
        exec(_re.search(r"^def %s\(.*?(?=^\S)" % _n, _s, _re.S | _re.M).group(0), _g)
    _f = _g


class _Clip:
    def __init__(self):
        self.d = {}

    def SetProperty(self, k, v):
        self.d[k] = v
        return True


def _pie(**m):
    return dict({"tipo": "video", "ini": 1.0, "zoom": 1.1, "item": dict({"horizontal": False, "ancho": 2160, "alto": 3840}, **m)})


_ps = [(_pie(), _Clip()), (_pie(), _Clip()), (_pie(ancho=720, alto=1280), _Clip()), (_pie(horizontal=True, ancho=3840, alto=2160), _Clip()), (_pie(ladeada=90), _Clip())]
_antes, juez_plan.de_pie = juez_plan.de_pie, lambda t, i=(), tipo="", log=None, sin_saber=0.5: [0.3, sin_saber][:len(t)]
_n = _f["de_pie_llenas"](_ps, 30.0, [])
juez_plan.de_pie = _antes
ve(_n == 1 and _ps[0][0].get("llena") == 0.3 and _ps[0][1].d.get("Scaling") == 3 and _ps[0][1].d.get("Tilt", 0) < 0, "la toma de pie llena la pantalla a la altura de la cara: %s" % _ps[0][1].d)
ve(not _ps[1][0].get("llena") and not _ps[1][1].d, "sin saber dónde está la cabeza, no se recorta")
ve(not any(_p[0].get("llena") for _p in _ps[2:]), "ni la de pocos puntos, ni la acostada, ni la que se endereza")

# ---- la segunda tanda de gráficos (graficos_mas, 27-dic: 3160, 3161 y 3162) y las cabezas de lo grabado (3163)
import graficos_mas as gma
import preajuste
ve([gma.iniciales(n, t) for n, t in (("María y José", "boda"), ("Ana & Luis", "boda"), ("Mi boda", "boda"), ("Ana", "boda"), ("Valeria Sofía", "xv"), ("MIS XV AÑOS", "xv"))] ==
   [["M", "J"], ["A", "L"], [], [], ["V"], []], "monograma: dos nombres en una boda, uno en unos XV, y nada si no es un nombre")
P = lambda a, b, mom, **k: dict({"a": int(a * 30), "b": int(b * 30), "mom": mom, "escena": "", "nota": 0.0, "it": {}, "ruta": "x", "s0": 0.0, "dur": b - a}, **k)      # noqa: E731
pa = [P(0, 3, "MAQUILLAJE"), P(3, 6, "MAQUILLAJE"), P(6, 9, "IGLESIA"), P(9, 12, "IGLESIA"), P(12, 15, "FIESTA"), P(15, 18, "FIESTA"), P(18, 21, "FIESTA"), P(21, 24, "FIESTA"), P(24, 27, "FIESTA")]
si = lambda a, b: True      # noqa: E731
an = gma.donde_anillo(pa, si, 30.0, 5)
ve([round((a + n0) / 30.0) for a, n0, _n1, _x, _y in an] == [6, 12], "anillo: justo en los cambios de capítulo")
ve(not gma.donde_anillo(pa, lambda a, b: False, 30.0, 5) and not gma.donde_anillo([dict(p, vivo=True) for p in pa], si, 30.0, 5) and not gma.donde_anillo(pa, si, 30.0, 5, lambda q: None),
   "anillo: ni con un texto, ni en lo que va en vivo, ni si no se sabe cómo se ve el plano")
c0, c1 = gma.centro_anillo([], [], 1920, 1080), gma.centro_anillo([(0.44, 0.22, 0.56, 0.46)], [], 1920, 1080)
ve(c0 == (0.5, 0.46) and c1 is not None and c1 != c0, "anillo: con una cara en medio, se va a otro sitio (%s)" % (c1,))
ve(gma.centro_anillo([(x / 10.0, y / 10.0, x / 10.0 + 0.1, y / 10.0 + 0.1) for x in range(10) for y in range(10)], [], 1920, 1080) is None, "anillo: si cruzaría caras en todas partes, no sale")
mo = gma.donde_mosaico(pa, si, 30.0, 12 * 30, 27 * 30, 1)
ve(len(mo) == 1 and mo[0][0] >= 360 and gma.MOS_S[0] <= mo[0][1] / 30.0 <= gma.MOS_S[1] and mo[0][3]["a"] == mo[0][0] + mo[0][1], "mosaico: en la fiesta, de corte a corte, y se abre en el plano que sigue")
ve(not gma.donde_mosaico([dict(p, vivo=True) for p in pa], si, 30.0, 0, 27 * 30, 1) and not gma.donde_mosaico(pa, si, 30.0, 12 * 30, 27 * 30, 1, centro=lambda q: 0.1), "mosaico: ni en vivo, ni si la gente no queda en el hueco de en medio")
for w, h in ((1920, 1080), (1080, 1920), (3840, 2160)):
    cs, (x, y, an_, al_) = gma.celdas(w, h)
    m_ = __import__("numpy").zeros((h, w), int)
    for a, b, c, d in cs + [(x, y, an_, al_)]:
        m_[b:b + d, a:a + c] += 1
    ve(m_.max() == 1 and (m_ == 0).mean() < 0.03 and len(cs) == 4, "mosaico %dx%d: cuatro celdas y el hueco, sin pisarse" % (w, h))
r_ = [gma.reparto_corto(v, t, k, 60.0) for v, t, k in ((False, 180, 4), (False, 175, 5), (True, 24, 1), (True, 60, 2))]
ve(r_[0][0][0] != r_[1][0][0] and r_[2][1] == 1 and r_[3][1] == 2, "reparto: las dos horizontales no llevan lo mismo, y en un reel corto va uno solo")
import sonido_visto as sv_
ve([p[0] for p in sv_.pedidos([("anillo", 10.0, 1.6, [0.85]), ("monograma", 30.0, 4.0, [])])] == ["BRILLO", "COLUMNA CENTRO", "LAPIZ", "BRILLO"] and
   len(sv_.pedidos([("mosaico", 5.0, 4.0, [0, 0.5, 1.0, 1.5, 3.3])])) == 5, "los gráficos nuevos suenan con lo que ya hay")
import cabezas
def cuerpo(y0, ojos, hombros, x=(0.3, 0.6), q=0.9):
    """una persona de y0 a 0,99 con los ojos y los hombros a esa altura"""
    p = [[sum(x) / 2, ojos, q]] * 5 + [[sum(x) / 2, hombros, 0.9]] * 2 + [[0.5, 0.7, 0.9]] * 10
    return ([x[0], y0, x[1], 0.99], 0.95, p)
ve(cabezas.de_cuadro([cuerpo(0.0, 0.0, 0.05), cuerpo(0.0, 0.0, 0.04, (0.62, 0.9))])[0] >= 0.9, "cabezas: dos del cuello para abajo")
ve(cabezas.de_cuadro([cuerpo(0.10, 0.2, 0.33)])[0] == 0 and cabezas.de_cuadro([cuerpo(0.10, 0.0, 0.33, q=0.1)])[0] == 0, "cabezas: entero, o de espaldas pero con la cabeza dentro, no cuenta")
ve(cabezas.de_cuadro([cuerpo(0.0, 0.0, 0.05), ([0.7, 0.1, 0.8, 0.7], 0.9, cuerpo(0.1, 0.2, 0.3)[2])])[0] >= 0.9, "cabezas: los invitados del fondo no tapan que a quien manda no se le ve")
ve(cabezas.de_cuadro([([0.4, 0.4, 0.5, 0.6], 0.9, cuerpo(0.4, 0.45, 0.5)[2])])[0] == -1, "cabezas: donde nadie es grande, no se juzga")
class _T:
    pass
_T.__module__ = "davinci_virtual"
os.environ["TRAILER_4K"] = "1"
ve(preajuste.doble(object()) == 2 and preajuste.doble(object(), True) == 1 and preajuste.doble(_T()) == 1, "4K: se dibuja al doble en lo horizontal; en lo vertical y sin DaVinci, como siempre")
os.environ.pop("TRAILER_4K")
# ---- el anillo: por fuera sigue justo el cuadro que venía detrás del último que enseña la línea (27-dic, VISTO: salía la misma toma cinco segundos después)
import shutil  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import numpy as np  # noqa: E402
import textos_movimiento as _tm  # noqa: E402
_dir = tempfile.mkdtemp(prefix="anillo_")


def _numerada(nombre, desde, n, tc):
    """Una toma de mentira a 30 c/s que lleva arriba, en blanco y negro, el número de cada cuadro, y el código de tiempo de su archivo."""
    r = os.path.join(_dir, nombre)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "320x180", "-r", "30", "-i", "-", "-timecode", tc, "-c:v", "libx264", "-qp", "0", "-g", "12",
                          "-pix_fmt", "yuv420p", r], stdin=subprocess.PIPE, creationflags=rutas.SIN_VENTANA)
    for k in range(desde, desde + n):
        q = np.full((180, 320), 90, np.uint8)
        for j in range(10):
            q[:40, j * 32:j * 32 + 32] = 235 if k >> j & 1 else 16
        p.stdin.write(q.tobytes())
    p.stdin.close()
    p.wait()
    return r


class _Clip:
    """Un clip de la línea que cuenta como el DaVinci de verdad: los segundos, desde el código de tiempo de su archivo; los cuadros, desde el primero."""

    def __init__(self, ruta, tc, a, b, n):
        self.r, self.tc, self.a, self.b, self.n = ruta, tc, a, b, n

    GetMediaPoolItem = lambda s: s      # noqa: E731
    GetClipProperty = lambda s, k=None: {"File Path": s.r, "Start TC": s.tc, "FPS": 30.0}.get(k)      # noqa: E731
    GetStart, GetEnd, GetFusionCompCount = (lambda s: 0), (lambda s: s.n), (lambda s: 0)
    GetProperty = lambda s, k=None: {"ZoomX": 1.0, "ZoomY": 1.0}.get(k, 0.0)      # noqa: E731
    GetSourceStartFrame, GetSourceEndFrame = (lambda s: s.a), (lambda s: s.b)
    GetSourceStartTime = lambda s: __import__("vista_previa").segundos_tc(s.tc, 30.0) + s.a / 30.0      # noqa: E731
    GetSourceEndTime = lambda s: __import__("vista_previa").segundos_tc(s.tc, 30.0) + s.b / 30.0      # noqa: E731


def _primero(clip, s0, dur, fps):
    """El número del primer cuadro de fuera, leído del anillo ya dibujado; None si ese anillo no se pone."""
    _tm._YA["vertical"] = False
    va = gma.como_sale(clip, _it, s0, dur, fps)
    if va is None:
        return None
    f = os.path.join(_dir, "a.mov")
    gma.dibujar_anillo(va, 3, 3, fps, 320, 180, f)
    q = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-vf", "select=eq(n\\,3)", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True,
                                     creationflags=rutas.SIN_VENTANA).stdout, np.uint8).reshape(180, 320)
    return sum(int(q[20, j * 32 + 16] > 128) << j for j in range(10))


try:
    _toma, _firme = _numerada("toma.mov", 0, 300, "07:40:12:18"), _numerada("toma - FIRME 1,5 S abc123 45-150.mov", 45, 150, "00:00:01:15")
    _it = {"ruta": _toma, "tipo": "video", "ancho": 1920, "alto": 1080}
    # (la línea enseña hasta el cuadro 119 de la toma; en lenta, hasta el 89; de 30 a 24, hasta el 107)
    _casos = (("normal", _Clip(_toma, "07:40:12:18", 60, 120, 60), 2.0, 2.0, 30.0, 120), ("en cámara lenta", _Clip(_toma, "07:40:12:18", 60, 90, 60), 2.0, 1.0, 30.0, 90),
              ("con toma firme", _Clip(_firme, "00:00:01:15", 15, 75, 60), 2.0, 2.0, 30.0, 120), ("firme y en lenta", _Clip(_firme, "00:00:01:15", 15, 45, 60), 2.0, 1.0, 30.0, 90),
              ("de 30 a 24", _Clip(_toma, "07:40:12:18", 60, 108, 48), 2.0, 1.6, 24.0, 108))
    for _que, _c, _s, _d, _f, _toca in _casos:
        _sale = _primero(_c, _s, _d, _f)
        ve(_sale == _toca, "anillo, plano %s: por fuera sigue el cuadro %s (sale el %s)" % (_que, _toca, _sale))
    ve(_primero(_Clip(_toma, "07:40:12:18", 210, 270, 60), 2.0, 2.0, 30.0) is None and _primero(_Clip(_toma, "07:40:12:18", 60, 120, 60), 2.0, 1.0, 30.0) is None,
       "anillo: si DaVinci enseña otro trozo, u otra velocidad, de los que puso el programa, no va")
finally:
    shutil.rmtree(_dir, ignore_errors=True)
_osc = np.full((90, 160), 0.3, np.float32)
_ves = _osc.copy()
_ves[25:75, 50:110] = 0.9
ve(gma.centro_anillo([], [], 1920, 1080, [_osc]) == (0.5, 0.46) and (gma.centro_anillo([], [], 1920, 1080, [_ves]) or (0.5, 0))[0] not in (0.42, 0.5, 0.58) and
   gma.centro_anillo([], [], 1920, 1080, [_osc + 0.6]) is None, "anillo: sobre un vestido blanco se aparta, y si todo es claro no sale")

print("TODO BIEN" if not MAL else "FALLAN %d" % len(MAL))
sys.exit(1 if MAL else 0)

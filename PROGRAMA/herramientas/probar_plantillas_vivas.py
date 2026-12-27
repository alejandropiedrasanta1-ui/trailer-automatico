# -*- coding: utf-8 -*-
"""probar_plantillas_vivas.py - (27-dic) Prueba fija de las mejoras 3103 a 3108: la fiesta con su canción y al ritmo, el avance, los gráficos en movimiento y
sus sonidos. Sin DaVinci, sin tarjeta y sin material: con datos inventados. Sale con 1 si algo falla."""
import os, sys
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: F401
import armar_ref, graficos_mov, reparto, sonido_visto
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
print("TODO BIEN" if not MAL else "FALLAN %d" % len(MAL))
sys.exit(1 if MAL else 0)

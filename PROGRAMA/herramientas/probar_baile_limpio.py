# -*- coding: utf-8 -*-
"""
probar_baile_limpio.py - (30-dic, mejora 3304) Lo borroso o vacío de un baile se tapa poco y solo en 15 y 30 min. Con tomas de mentira: sin IA, sin
tarjeta y sin material. Sale con 1 si algo falla.

    python PROGRAMA/herramientas/probar_baile_limpio.py
"""
import datetime
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(AQUI), "armado"), os.path.join(os.path.dirname(AQUI), "nucleo")]
import baile_limpio as b                                              # noqa: E402

MAL, FPS = [], 24.0


def ver(que, bien):
    print("  %s %s" % ("bien" if bien else "MAL ", que))
    if not bien:
        MAL.append(que)


def toma(nombre, dur=60.0, borroso=(), barre=(), instantes=(), hora="20:00:00", **mas):
    n = int(dur * 2)
    nit = [3.0 if any(x <= i / 2.0 < y for x, y in borroso) else 10.0 for i in range(n)]
    pan = [[6.0, 0.0] if any(x <= i / 2.0 < y for x, y in barre) else [0.5, 0.0] for i in range(n)]
    return dict({"tipo": "video", "nombre": "VIDEO %s" % nombre, "ruta": "C:/nada/%s.MOV" % nombre, "dur": dur, "horizontal": True, "momento": "FIESTA", "hora": hora, "der": {"sub": "baile libre"},
                 "vista": {"nit": nit, "pan": pan}, "ia": {"instantes": [list(x) for x in instantes], "instantes_dicho": {"%.1f" % x[0]: [8, ""] for x in instantes if x[2]}}}, **mas)


def hora_de(v, t=0.0):
    return datetime.datetime.fromisoformat("2026-11-28T" + v["hora"]) + datetime.timedelta(seconds=t)


class Plan:
    fps = FPS

    def __init__(self, *vids):
        self.vids = list(vids)

    def _otra_camara(self, *_a):
        return None

    def _tramos_apoyo(self, w, _m, sin_voz=False):
        return [(0.0, w["dur"])]

    def _pieza(self, w, x, lf):
        return {"tipo": "video", "item": w, "ini": x, "dur_f": lf}


def armar(v, *otras, sufijo="30min", **mas):
    p = dict({"item": v, "ini": 0.0, "dur_f": int(v["dur"] * FPS), "show": True, "en_vivo": True}, **mas)
    r = b.repasar({"sufijo": sufijo}, [("FIESTA", 0, p["dur_f"], [p])], Plan(v, *otras), FPS, hora_de, lambda m: None)
    return p, r


bien = [(1.5 + 3 * i, [], True, "") for i in range(20)]
orquesta = toma("HORIZONTAL 094", instantes=bien, hora="20:01:00")
malo = toma("HORIZONTAL 095", borroso=[(24.0, 27.5)], barre=[(24.0, 27.5)])
print("== solo lo que no enseña el baile")
ver("borroso y con la cámara barriendo: se tapa, y solo ese rato", [(round(x), round(y)) for x, y in b.elegir(b.ratos_malos(malo, 0, 60), 0, 60)] == [(24, 28)])
ver("que salgan de espaldas no se toca", not b.ratos_malos(toma("A", instantes=[(t, [], False, "sin_cabeza") for t, *_ in bien]), 0, 60))
ver("con un solo testigo tampoco (las bengalas alrededor del novio y su mamá)", not b.ratos_malos(toma("B", instantes=[(25.5, [], False, "nada")]), 0, 60)
    and not b.ratos_malos(toma("C", borroso=[(24.0, 27.5)]), 0, 60))
ver("con los dos, sí", len(b.ratos_malos(toma("D", borroso=[(24.0, 27.0)], instantes=[(22.5, [], None, "medidas"), (25.5, [], False, "tapado")]), 0, 60)) == 1)
ver("donde la IA vio bien el baile, nunca", not b.ratos_malos(toma("E", borroso=[(24.0, 27.0)], barre=[(24.0, 27.0)], instantes=[(24.5, [], True, ""), (26.5, [], True, "")]), 0, 60))
print("== sin abusar")
lleno = toma("F", dur=120.0, borroso=[(10 * i, 10 * i + 4) for i in range(1, 11)], barre=[(10 * i, 10 * i + 4) for i in range(1, 11)])
e = b.elegir(b.ratos_malos(lleno, 0, 120), 0, 120)
ver("de diez ratos malos, dos como mucho", len(e) == b.POR_BAILE and all(y - x <= b.PARCHE[1] + 0.01 for x, y in e))
ver("lejos de cómo empieza y de cómo acaba", not b.elegir([(0.5, 3.0, 9.0), (57.5, 59.5, 9.0)], 0, 60))
ver("un baile corto casi no se toca", len(b.elegir([(5, 7, 9), (12, 14, 8)], 0, 20)) <= 1 and not b.elegir([(4, 7, 9)], 0, 10))
print("== con qué, y en cuáles")
p, r = armar(malo, orquesta)
ver("una toma de video de ese mismo rato, sin fotos", len(r) == 1 and [q["item"]["nombre"] for _o, q in p["cortes_vivo"]] == ["VIDEO HORIZONTAL 094"])
ver("en su sitio", abs(p["cortes_vivo"][0][0] / FPS - 23.7) < 0.2)
ver("en el de 15, también; en 1 y 3 minutos, en el de 45 y en la película, nunca", armar(malo, orquesta, sufijo="15min")[1] and not any(
    armar(malo, orquesta, sufijo=s)[1] for s in ("1min", "3min", "45min", "pelicula")))
ver("sin nada bueno que poner, el baile se queda como está", "cortes_vivo" not in armar(malo)[0] and "cortes_vivo" not in armar(
    malo, dict(orquesta, hora="21:30:00"), toma("V", instantes=bien, horizontal=False), toma("X", instantes=bien, momento="IGLESIA"))[0])
ver("un discurso o unos votos no se tocan aquí", not armar(malo, orquesta, show=False)[1] and not armar(malo, orquesta, mensaje=True)[1])
ver("y lo que la persona marcó «Úsala de todos modos», tampoco", not armar(dict(malo, forzada=True), orquesta)[1])

ver("la entrada de los novios no es un baile", not armar(dict(malo, der={"sub": "entrada"}), orquesta)[1])
ver("sin capítulo, por lo que hacen", b.es_baile({"acciones": {"top": [[0, "vals", 1], [4, "baile", 1], [8, "ninguna", 1]]}}) and not b.es_baile({"acciones": {"top": [[0, "entrada", 1]]}}))
cabeza = toma("HORIZONTAL 060", instantes=[(t, [], False, "de_cabeza") for t, *_ in bien])
otra = Plan(malo, cabeza)
otra._otra_camara = lambda v, x, lf: {"tipo": "video", "item": cabeza, "ini": x, "dur_f": lf}
p = {"item": malo, "ini": 0.0, "dur_f": int(60 * FPS), "show": True, "en_vivo": True}
ver("la otra cámara, solo si se ve bien", not b.repasar({"sufijo": "30min"}, [("FIESTA", 0, p["dur_f"], [p])], otra, FPS, hora_de, lambda m: None))

print("TODO BIEN" if not MAL else "MAL: %d" % len(MAL))
sys.exit(1 if MAL else 0)

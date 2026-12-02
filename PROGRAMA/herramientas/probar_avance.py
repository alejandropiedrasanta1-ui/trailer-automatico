"""(2-dic) Prueba fija de la pantalla de avance (interfaz/progreso.py), sin Qt ni DaVinci: repite una corrida de
«Renderizar lo editado» de 3 videos (sale uno a la vez, como la de NATALIA RAMIREZ que no cuadraba) y un armado
continuado, y comprueba que cada numero cuadra: el render sigue hasta que salen TODOS, «Masterizar» no empieza antes,
«este paso» nunca pasa del total, los pasos que no se hacen quedan «saltado» y cada video tiene su hora de salida.

    python PROGRAMA/herramientas/probar_avance.py          (sale «OK» o el primer numero que no cuadra)

Correrla despues de tocar progreso.py, ETAPAS_VISTA o lo que el armado escribe al renderizar."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "interfaz"))
import progreso  # noqa: E402


PASOS = [("analizar", "Analizar"), ("ia", "IA y oído"), ("armar", "Armar"), ("revisar", "Revisar"),
         ("render", "Renderizar"), ("master", "Masterizar")]
ETAPAS = [("Analizando", "analizar"), ("Revisando el material", "analizar"), ("Viendo cada toma con la IA", "ia"),
          ("La IA local revisa", "ia"), ("El oído (earshot) escucha", "ia"), ("Conectando con DaVinci", "armar"),
          ("Armando timelines", "armar"), ("== Plantillas:", "armar"), ("Revisión antes del render", "revisar"),
          ("Revisando antes del render", "revisar"), ("Renderizando", "render"), ("Masterizando", "master"),
          ("Audio masterizado", "master"), ("Escuchando el audio", "master"), ("Revisando con IA", "master"),
          ("Proxies y plantillas", "master")]
EV = "XV 2026-11-21"


def ver(pg, t, rotulo):
    e = pg.estado(t)
    fila = "  ".join("%s:%s%s%s" % (c[:4], d["estado"][:4], "(" + d["detalle"] + ")" if d["detalle"] else "",
                                    "[" + d["tiempo"] + "]" if d["tiempo"] else "") for c, d in e["pasos"].items())
    a = e["activo"]
    rp = e["pasos"][a]["resta"] if a else -1
    print("%-28s f=%3d%%  resto=%s  paso=%s  ahora=%s\n    %s" % (
        rotulo, e["f"] * 100, None if e["resto"] is None else round(e["resto"] / 60, 1),
        round(rp / 60, 1) if rp >= 0 else "-", e["ahora"], fila))
    if e["resto"] is not None and rp >= 0:
        assert rp <= e["resto"] + 1, "el paso dice que falta mas que el total"
    return e


def editado():
    print("=== Renderizar lo editado: 3 videos, de a uno ===")
    vers = ["3min", "30min", "HORIZONTAL 3 HORIZONTAL"]
    est = {"analizar": 0, "ia": 0, "armar": 60, "revisar": 35, "render": 1500, "master": 300}
    t = 1000.0
    pg = progreso.Progreso(PASOS, ETAPAS, est, vers, t, 0, saltar=("analizar", "ia", "revisar"))
    L = lambda m, dt=0: (pg.linea(m, t + dt))
    ver(pg, t, "inicio")
    L("== Conectando con DaVinci Resolve ==", 1)
    L("== Renderizando lo editado en su proyecto: VIDEO FINAL HORIZONTAL 3 MIN, VIDEO FINAL HORIZONTAL 30 MIN, "
      "HORIZONTAL 3 HORIZONTAL - 2026-11-21 ==", 47)
    pg.avance(45, "Renderizando", t + 47)
    ver(pg, t + 48, "render empieza")
    nombres = ["VIDEO FINAL HORIZONTAL 3 MIN", "VIDEO FINAL HORIZONTAL 30 MIN", "HORIZONTAL 3 HORIZONTAL"]
    dur = [300, 2400, 200]
    t0 = t + 50
    for k, (n, d) in enumerate(zip(nombres, dur)):
        etq = progreso.etiqueta("%s - %s" % (EV, n))
        pg.linea("Renderizando 1 timelines: %s - %s" % (EV, n), t0)
        for pct in (10, 50, 93):
            pg.linea("  %d s  %s Rendering %d%%" % (d * pct / 100, etq, pct), t0 + d * pct / 100)
            pg.avance(45 + int(50.0 * k / 3) + int(pct * 0.5 / 3), "Renderizando", t0 + d * pct / 100)
        ver(pg, t0 + d * 0.93, "video %d al 93%%" % (k + 1))
        pg.linea("Fin del render en %d s" % d, t0 + d)
        pg.linea("%s - %s: Complete  C:\\x\\%s.mov (500 MB)" % (EV, n, n), t0 + d)
        pg.linea("Audio masterizado: %s.mov  (antes -17.9 LUFS / -1 dBTP -> ahora -13.9 LUFS / -1.0 dBTP)" % n, t0 + d + 20)
        pg.linea("Escuchando el audio de %s.mov" % n, t0 + d + 25)
        pg.linea("LISTO: %s.mov ya está terminado en su carpeta." % n, t0 + d + 60)
        e = ver(pg, t0 + d + 61, "video %d listo" % (k + 1))
        if k < 2:
            assert e["activo"] == "render", "Masterizar empezo con videos por renderizar"
            salen = pg.salen(t0 + d + 61)
            assert set(salen) == set(vers[k + 1:]), salen
            assert sorted(salen.values()) == [salen[v] for v in vers[k + 1:]], "salen en otro orden"
            assert abs(max(salen.values()) - (t0 + d + 61) - e["pasos"]["render"]["resta"]) < 15, "hora != este paso"
        t0 += d + 80
    e = ver(pg, t0, "todo renderizado")
    pg.terminar(t0 + 5)
    e = ver(pg, t0 + 5, "fin")
    assert all(e["pasos"][c]["estado"] == "saltado" for c in ("analizar", "ia", "revisar"))


def armado_continuado():
    print("\n=== Armado continuado: 1 y 3 min ya renderizados antes del corte, falta el 30 min ===")
    vers = ["1min", "3min", "30min"]
    est = {"analizar": 30, "ia": 60, "armar": 400, "revisar": 35, "render": 1500, "master": 300}
    t = 0.0
    pg = progreso.Progreso(PASOS, ETAPAS, est, vers, t, 0)
    pg.linea("== Continúa el armado de XV donde se quedó (renderizando) ==", 0)
    pg.linea("== Analizando material ==", 1)
    pg.linea("Material YA ANALIZADO: 40 videos y 300 fotos", 5)
    pg.linea("== Conectando con DaVinci Resolve ==", 6)
    pg.linea("== Armando timelines ==", 30)
    for n in ("1 MIN", "3 MIN", "30 MIN"):
        pg.linea("%s - VIDEO FINAL HORIZONTAL %s ya estaba armada antes del corte: sigue la siguiente versión." % (EV, n), 31)
    ver(pg, 32, "armado saltado")
    pg.linea("Revisando antes del render", 33)
    pg.linea("Ya estaban renderizados antes del corte: 1min, 3min. Falta: 30min.", 40)
    pg.linea("Renderizando 1 timelines: %s - VIDEO FINAL HORIZONTAL 30 MIN" % EV, 41)
    pg.linea("  100 s  30min Rendering 50%", 600)
    pg.avance(70, "Renderizando", 600)
    e = ver(pg, 600, "30 min al 50%")
    assert e["activo"] == "render" and e["pasos"]["armar"]["detalle"].startswith("3"), e["pasos"]["armar"]
    pg.linea("%s - VIDEO FINAL HORIZONTAL 30 MIN: Complete  C:\\x.mov (5000 MB)" % EV, 1200)
    pg.linea("Audio masterizado: x.mov  (antes -17 LUFS / -1 dBTP -> ahora -14.0 LUFS / -1.0 dBTP)", 1220)
    e = ver(pg, 1221, "30 min listo")
    assert e["activo"] == "master"


editado()
armado_continuado()
print("\nOK")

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


def analizar_junto():
    """(23-dic, mejora 2820) «Analizar» con la IA, el oído y el juez dentro: los avances nunca bajan ni se quedan quietos, lo
    que falta no sube, el juez cuenta, y lo que se guarda sigue partido en «analizar» e «ia» (lo aprendido de antes sirve)."""
    print("\n=== Analizar: videos, IA, oído y juez en un paso ===")
    cinco = [x for x in PASOS if x[0] != "ia"]
    est = {"analizar": 300, "ia": 3000, "armar": 200, "revisar": 30, "render": 400, "master": 200}
    pg = progreso.Progreso(cinco, ETAPAS + [("El juez mira las tomas", "ia")], est, ["30min", "1min"], 0.0, 100)
    guion = [(3.0 * k, "  %d/100  V%03d.MP4 | x" % (k, k)) for k in range(1, 101)]
    guion += [(300, "Viendo cada toma con la IA local (gemma-4-12b): 100 archivos..."), (301, "La IA local vio 100 tomas en 1 s."),
              (302, "La IA local revisa cada toma cuadro por cuadro (uno cada 3 s)")]
    guion += [(302 + 7 * k, "  IA revisión %d/100  cuadros" % k) for k in range(1, 101)]
    guion += [(1003, "La IA local revisó 100 cuadros en 700 s"), (1004, "La IA ve de principio a fin 100 tomas: qué pasa")]
    guion += [(1004 + 3 * k, "  IA fin %d/100  V.MP4: algo" % k) for k in range(1, 101)]
    guion += [(1305, "De principio a fin (Gemma 4 12B): 100 tomas vistas en 300 s"), (1310, "  «AUTOMATICO 1» lista: 26 planos al golpe"),
              (1340, "El juez mira las tomas elegidas mientras DaVinci abre"), (1341, "Voces: Whisper escucha 50 tomas antes de hacer el plan.")]
    guion += [(1341 + 5 * k, "  %d/50 escuchados (9 s)" % k) for k in range(1, 51)]
    guion += [(1600, "Voces: 50 de 50 tomas escuchadas en 250 s")]
    guion += [(1600 + 20 * k, "  el juez lleva %d cuadros." % (30 * k)) for k in range(1, 100)]
    guion += [(3600, "El juez revisó antes de armar 3000 cuadros nuevos en 2000 s"), (3602, "== Conectando con DaVinci Resolve ==")]
    antes, k, quieto = None, 0, 0
    for t in range(0, 3604, 2):
        while k < len(guion) and guion[k][0] <= t:
            pg.linea(guion[k][1], guion[k][0])
            k += 1
        e = pg.estado(t)
        a = e["pasos"]["analizar"]
        if antes and e["activo"] == "analizar":
            assert a["pct"] >= antes[0] and e["f"] >= antes[1], "un avance volvió atrás en %d s" % t
            assert a["resta"] < 0 or antes[2] < 0 or a["resta"] <= antes[2], "lo que falta subió en %d s" % t
            quieto = quieto + 2 if a["pct"] == antes[0] else 0
            assert quieto < 90 or a["pct"] > 0.9, "el avance lleva %d s quieto en el segundo %d" % (quieto, t)
        antes = (a["pct"], e["f"], a["resta"])
        if t in (150, 900, 1500, 2600):
            ver(pg, t, "%d s" % t)
        if t == 2600:
            assert "juez" in e["ahora"] and "Juez" in a["tramos"], e["ahora"]
            assert not pg.listas, "un plan adelantado contó como video armado"
    r = pg.tiempos()
    assert r["analizar"] == 300 and r["ia"] == 3302 and r["ia_juez"] == 2000 and r["ia_voces"] == 259, r


def paso_acabado():
    """(25-dic, VISTO en la boda 62: dos minutos con «guardando el proyecto», que son 0,03 s) Lo último que hizo DaVinci con un video no se
    queda puesto cuando ya empezó el que sigue."""
    print("\n=== Un paso que acabó no se queda puesto ===")
    cinco = [x for x in PASOS if x[0] != "ia"]
    pg = progreso.Progreso(cinco, ETAPAS, {k: 100 for k, _n in cinco}, ["1min", "VERTICAL 1min"], 0.0)
    for t, m in ((1, "== Conectando con DaVinci Resolve =="), (2, "== Armando timelines =="),
                 (3, "  @fase %s - VIDEO FINAL HORIZONTAL 1 MIN | poniendo efectos de sonido y luces" % EV),
                 (9, "%s - VIDEO FINAL HORIZONTAL 1 MIN lista: 39 clips, 0 igualados en color" % EV),
                 (9, "  @fase %s - VIDEO FINAL HORIZONTAL 1 MIN | guardando el proyecto" % EV)):
        pg.linea(m, t)
    assert "guardando" in pg.estado(9)["ahora"], pg.estado(9)["ahora"]
    pg.linea("  @fase %s - VIDEO FINAL HORIZONTAL 1 MIN |" % EV, 10)       # (la línea llega sin el espacio del final)
    pg.linea("== Formato vertical (9:16): lo vertical y lo horizontal recortado a lo importante ==", 10)
    pg.linea("== Analizando material ==", 11)
    ver(pg, 60, "ya hace el vertical")
    assert "guardando" not in pg.estado(60)["ahora"], pg.estado(60)["ahora"]


def ya_analizado():
    """(25-dic, mejora 3073; la persona: «ya hay un evento analizado y dice 30 minutos… y termina todo en 7») Un día en que el juez
    tardó 20 min no vale para los siguientes, y se cuentan los videos que salen: ni un vertical de más, ni los proxies apagados."""
    print("\n=== Un evento ya analizado, tras un armado raro ===")
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nucleo"))
    import motor
    import rutas
    raro = {"estimado": {"analizar": 30, "armar": 351, "render": 1236, "master": 408, "revisar": 25},
            "real": {"analizar": 129, "ia": 1723, "armar": 595, "render": 312, "master": 210, "revisar": 12,
                     "ia_mira": 424, "ia_voces": 32, "ia_juez": 1228}}
    motor.leer_tiempos, rutas.proxies_activos, motor._perfil = lambda: [raro], lambda: False, lambda: "normal"
    sale = {"1min": 60.0, "VIDEO DRON": 22.0}
    p = motor.estimar_partes(137, 54.8, ["1min"], [], True, 0, est={}, salen=sale)
    s = motor.segundos_en_total(p)
    print("dice %.1f min (tardó 7,0; decía 36)" % (s / 60))
    assert s < 15 * 60, "un evento ya analizado de 7 min se calcula en %.0f" % (s / 60)
    pg = progreso.Progreso([x for x in PASOS if x[0] != "ia"], ETAPAS, p, ["1min"], 0.0, 0, duraciones=sale, tramos=motor.tramos_analisis(p))
    assert abs(pg.estado(0.0)["resto"] - s) < 15, "la página no dice lo mismo que la sala: %.0f y %.0f s" % (pg.estado(0.0)["resto"], s)


def paso_ya_hecho():
    """(28-dic, la persona: «se saltó un paso o qué pasó») boda 62, 14:54: con las voces ya escuchadas, el oído salía apagado entre la IA y el juez."""
    def corre(lineas, repasa=False):
        pg, t = progreso.Progreso([x for x in PASOS if x[0] != "ia"], ETAPAS, {"analizar": 30, "ia": 300, "armar": 300}, ["30min"], 0.0, 0,
                                  tramos={"ia": 60, "oido": 30, "juez": 200}), 0.0
        pg.repasa = repasa
        for m in lineas:
            t += 4.0
            pg.linea(m, t)
            pg.estado(t)
            assert not repasa or pg.ahora not in progreso._YA_VISTO, "con todo ya analizado dice «%s»" % pg.ahora
        return {x["n"]: (x["e"], x["f"]) for x in pg._tramos(t)}
    antes = ["== Analizando material ==", "Material YA ANALIZADO: 137 videos y 728 fotos (no se vuelven a analizar): directo a las plantillas.",
             "Momento de cada archivo: 643 seguros, 220 probables y 2 dudosos", "Viendo cada toma con la IA: ya vio 125; lo que dijo de 3"]
    juez = "El juez mira las tomas elegidas mientras DaVinci abre (lo ya mirado no se repite)."
    r = corre(antes)
    assert r["Oído"][0] == "pendiente", "el oído sale hecho antes de que le toque: %s" % r
    r = corre(antes + [juez], True)
    print("rearmado, el juez mira:", r)
    assert r["Oído"] == ("hecho", 1.0) and r["Juez"][0] == "activo", "el oído, ya hecho, sale apagado: %s" % r
    r = corre(antes + [juez, "Voces: Whisper escucha 5 tomas"])
    assert r["Oído"][0] == "activo", "si de verdad escucha, tiene que verse: %s" % r
    r = corre(["== Analizando material ==", "La IA local revisa cada toma: 3 de 10", juez])
    assert r["Oído"][0] != "hecho", "material nuevo sin escuchar no puede salir hecho: %s" % r


ya_analizado()
paso_ya_hecho()
editado()
armado_continuado()
paso_acabado()
PASOS = [x for x in PASOS if x[0] != "ia"]          # las dos corridas otra vez, con «Analizar» en un solo paso (2820)
print("\n########## con «Analizar» en un solo paso")
armado_continuado()
PASOS = PASOS[:1] + [("ia", "IA y oído")] + PASOS[1:]
analizar_junto()
print("\nOK")

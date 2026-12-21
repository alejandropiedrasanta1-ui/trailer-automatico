# -*- coding: utf-8 -*-
"""
storyboard.py - (16-nov) El plan de una version SIN abrir DaVinci, para mirarlo antes de armar: un cuadro del medio de
cada plano, con su toma, su lugar en el video y lo que vio la IA local en ese tramo (los cuadros que no sirven).

La persona (2026-11-16): «me estás entregando videos muy mediocres». Antes de armar y renderizar (una hora), se mira esto.

Uso (con los datos del programa, o los de otra carpeta con TRAILER_DATOS / TRAILER_BASE):
    python PROGRAMA/herramientas/storyboard.py 1min salida.jpg [--vertical] [--evento NOMBRE] [--tipo boda]
Imprime una linea por plano: momento, segundo, toma (L = camara lenta, E = estabilizar), ini y duracion en la toma, y
MALOS con los cuadros que la IA marco en ese tramo (deberia salir vacio).
"""
import os
import sys
os.environ.setdefault("TRAILER_NO_ESCRIBIR_MATERIAL", "1")   # (15-dic) en seco no se escribe NADA en las carpetas del material
import json
import math
import re
import argparse
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402
import motor  # noqa: E402
import analizar_material as am  # noqa: E402

FUENTE = "C\\:/Windows/Fonts/arial.ttf" if os.name == "nt" else "/System/Library/Fonts/Supplemental/Arial.ttf"


def planear(version, formato="horizontal", evento="", tipo="xv"):
    an = am.analizar(rutas.BASE, log=lambda m: None)
    with open(os.path.join(rutas.RECURSOS, "plantillas_marcadores.json"), encoding="utf-8") as f:
        plantillas = json.load(f)
    ruta = rutas.codigo("build_trailers.py")
    g = {"__name__": "build_trailers", "resolve": motor._ResolveFalso(plantillas), "BASE": rutas.BASE, "ANALISIS": an,
         "EVENTO": evento or None, "SOLO": [version], "REHACER": True, "DRY_RUN": True, "SIN_RESOLVE": True,
         "TIPO_EVENTO": tipo, "VERTICALES": True, "FORMATO": formato, "print": lambda *a, **k: print(*a)}
    with open(ruta, encoding="utf-8") as f:
        exec(compile(f.read(), ruta, "exec"), g)
    planear.g = g                    # (21-dic) todo lo de build_trailers (PLAN, funciones) para nota_plan y plan_seco
    return g.get("PLANES") or []


def cuadro(it, t, texto, salida):
    # (26-nov) la hoja muestra la toma como saldra: de cabeza -> girada 180; acostada (ladeada) -> enderezada
    giro = {180: "hflip,vflip,", 270: "transpose=1,", 90: "transpose=2,"}.get(it.get("ladeada") or it.get("girar") or 0, "")
    if not giro and it.get("girar") is None and abs(int(float(it.get("rotacion") or 0))) % 360 == 180:
        giro = "hflip,vflip,"
    filtro = (giro + "scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2,"
              "drawtext=fontfile='%s':text='%s':x=3:y=3:fontsize=11:fontcolor=yellow:box=1:boxcolor=black@0.6"
              % (FUENTE, re.sub(r"[^A-Za-z0-9 .()]", " ", texto)))
    entrada = ["-i", it["ruta"]] if it["tipo"] == "foto" else ["-ss", "%.2f" % t, "-i", it["ruta"]]
    subprocess.run(["ffmpeg", "-v", "error", "-y"] + entrada + ["-vf", filtro, "-frames:v", "1", salida],
                   creationflags=rutas.SIN_VENTANA)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("version")
    a.add_argument("salida")
    a.add_argument("--vertical", action="store_true")
    a.add_argument("--evento", default="")
    a.add_argument("--tipo", default="xv")
    a.add_argument("--fps", type=float, default=24.0)
    o = a.parse_args()
    planes = planear(o.version, "vertical" if o.vertical else "horizontal", o.evento, o.tipo)
    from nota_plan import ventana, _malo_ia     # (armado/nota_plan.py, por rutas)
    if not planes:
        print("sin plan")
        return 1
    _, _, _, zonas = planes[0]
    tmp = o.salida + "_cuadros"
    os.makedirs(tmp, exist_ok=True)
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    k = 0
    for nombre, z0, _, piezas in zonas:
        pos = z0
        for p in piezas:
            it = p["item"]
            dur_s = p["dur_f"] / o.fps * p.get("vel", 1.0)
            ini = p.get("ini", 0.0)
            # (6-dic) lo que SE VE: lo lento va centrado en su ventana y lo de 30 c/s al 80 % (como el armado)
            ini_v, dur_v = ventana(p, o.fps)
            # (21-dic) MALOS con la MISMA regla que la nota y el armado (nota_plan._malo_ia: al dron no se le piden caras;
            # margen de 0,5 s): antes salía el «sin_cabeza» de las aéreas y lo que caía a 1,5 s fuera del plano
            inst = [x for x in (it.get("ia") or {}).get("instantes") or [] if ini_v - 0.5 <= x[0] <= ini_v + dur_v + 0.5]
            malos = ["%.0f:%s" % (x[0], x[3] if len(x) > 3 else "?") for x in inst if _malo_ia(it, x)]
            texto = "%s %5.1fs %s %s%s%s" % (nombre[:4], pos / o.fps, os.path.basename(it["ruta"])[:34].replace("VIDEO ", ""),
                                            "L" if p.get("vel", 1) < 1 else "", "E" if p.get("estabilizar") else "",
                                            " VIVO" if p.get("en_vivo") else "")   # lo en vivo va entero: no se cambia
            print("%-60s ini=%6.1f dur=%4.1f %s" % (texto, ini, dur_s, ("MALOS " + ",".join(malos)) if malos else ""))
            for off, q in p.get("cortes_vivo") or []:   # (2-dic) lo que va ENCIMA de un momento en vivo
                print("      %s %6.1fs  %-40s %4.1f s" % (
                    "PARCHE" if q.get("parche_vivo") else "APOYO ", ini + off / o.fps,
                    ("FOTO " if q.get("tipo") == "foto" else "") + os.path.basename(q["item"]["ruta"])[:34],
                    q["dur_f"] / o.fps))
            cuadro(it, ini_v + dur_v / 2.0, texto, os.path.join(tmp, "%03d.jpg" % k))
            k += 1
            pos += p["dur_f"]
    cols = 6
    # (26-nov, VISTO con ffmpeg 9) la hoja se arma con Pillow: con el filtro tile de ffmpeg, la foto final llega en otro
    # formato de color que los cuadros de video, ffmpeg rehacia el filtro y la hoja salia negra con solo el ultimo cuadro
    from PIL import Image
    hoja = Image.new("RGB", (320 * cols, 180 * int(math.ceil(k / float(cols)))))
    for i in range(k):
        try:
            with Image.open(os.path.join(tmp, "%03d.jpg" % i)) as im:
                hoja.paste(im.convert("RGB"), (320 * (i % cols), 180 * (i // cols)))
        except OSError:
            pass                                    # el cuadro no salio: su casilla queda negra
    hoja.save(o.salida, quality=88)
    print("planos: %d -> %s" % (k, o.salida))
    return 0


if __name__ == "__main__":
    sys.exit(main())

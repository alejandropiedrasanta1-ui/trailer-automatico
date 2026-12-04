# -*- coding: utf-8 -*-
"""
capturar.py - (3-dic) Las capturas de Tráiler automático para la web (cinemaproductions.shop/trailer), de la ventana REAL
desde el código, con datos aparte (no toca tu material, tus datos ni DaVinci) y SIN fotos de clientes: las de Unsplash de
recursos/inicio_fotos (licencia libre). Cada guion corre en su propio proceso (trailer_xv con un Guion propio en el gancho
de medir_fluidez) y graba la ventana a 1700 px; luego se pasan a webp 1400x971.

  python PROGRAMA/herramientas/capturas_web/capturar.py            todas: inicio, trabajo (analizando + capitulos), ajustes
  python PROGRAMA/herramientas/capturas_web/capturar.py trabajo    solo una
  --web     además las deja en WEB CINEMA PRODUCTIONS/PROGRAMA/web/img (app-inicio, app-analizando, app-capitulos,
            app-ajustes, centro/app-trailer, centro/mini-trailer); luego subir ?v= en los <img> y el zip a Hostinger.

Nunca: portadas de plantillas (son de terceros), «Sin pedir» en la licencia ni el «Falta material» del Inicio vacío.
"""
import os
import sys
import json
import shutil
import tempfile
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(os.path.dirname(AQUI))
FOTOS = os.path.join(PROG, "recursos", "inicio_fotos")
WEB_IMG = os.path.join(os.path.dirname(os.path.dirname(PROG)), "WEB CINEMA PRODUCTIONS", "PROGRAMA", "web", "img")
GUIONES = {"inicio": "guion_inicio", "trabajo": "guion_trabajo", "ajustes": "guion_ajustes"}
A_LA_WEB = {"inicio": ["app-inicio.webp", "centro/app-trailer.webp"], "analizando": ["app-analizando.webp"],
            "capitulos": ["app-capitulos.webp", "centro/mini-trailer.webp"], "ajustes": ["app-ajustes.webp"]}

LANZAR = r'''
import os, sys
sys.path.insert(0, %(aqui)r)
sys.path.insert(0, os.path.join(%(prog)r, "interfaz"))
import %(guion)s as g
sys.modules["medir_fluidez"] = g
sys.argv = [os.path.join(%(prog)r, "interfaz", "trailer_xv.py")]
import trailer_xv
trailer_xv.main()
'''


def material(zona):
    """Un evento de prueba: las 18 fotos de boda de Unsplash con nombre de cámara y 3 videos de 8 s hechos con ellas."""
    m = os.path.join(zona, "material", "Boda Ana y José")
    os.makedirs(m, exist_ok=True)
    bodas = sorted(f for f in os.listdir(FOTOS) if f.startswith("boda_"))
    for i, f in enumerate(bodas):
        shutil.copy2(os.path.join(FOTOS, f), os.path.join(m, "DSC_0%d.jpg" % (137 + 37 * i)))
    for k in range(3):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", os.path.join(FOTOS, bodas[k + 2]),
                        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "8", "-vf",
                        "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
                        "zoompan=z='1+0.0008*on':d=200:s=1920x1080:fps=25", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-shortest", os.path.join(m, "C000%d.MP4" % (k + 1))], check=True)
    return m


def correr(nombre, zona, salida):
    datos = os.path.join(zona, "datos_" + nombre)
    os.makedirs(os.path.join(datos, "analisis"), exist_ok=True)
    with open(os.path.join(datos, "analisis", "estado_programa.json"), "w", encoding="utf-8") as f:
        json.dump({"renderizar": False}, f)
    env = dict(os.environ, TRAILER_DATOS=datos, TRAILER_BASE=os.path.join(zona, "trabajo_" + nombre), TRAILER_LIBERAR="0",
               TRAILER_AVISOS="0", TRAILER_VISION_MODELO="ninguno", TRAILER_MEDIR_FLUIDEZ=salida, PYTHONIOENCODING="utf-8",
               RESOLVE_SCRIPT_LIB=os.path.join(zona, "no_hay", "fusionscript"), RESOLVE_SCRIPT_API=os.path.join(zona, "no_hay"))
    if nombre == "inicio":
        env["CAP_MATERIAL"] = material(zona)
    codigo = LANZAR % {"aqui": AQUI, "prog": PROG, "guion": GUIONES[nombre]}
    subprocess.run([sys.executable, "-c", codigo], env=env, timeout=240)


def main(args):
    nombres = [a for a in args if a in GUIONES] or list(GUIONES)
    zona = tempfile.mkdtemp(prefix="capturas_web_")
    salida = os.path.join(zona, "capturas")
    os.makedirs(salida)
    for n in nombres:
        correr(n, zona, salida)
    from PIL import Image
    for png in sorted(os.listdir(salida)):
        base = os.path.splitext(png)[0]
        im = Image.open(os.path.join(salida, png)).convert("RGB").resize((1400, 971), Image.LANCZOS)
        im.save(os.path.join(salida, base + ".webp"), "WEBP", quality=84, method=6)
        if "--web" in args:
            for d in A_LA_WEB.get(base, []):
                im.save(os.path.normpath(os.path.join(WEB_IMG, d)), "WEBP", quality=84, method=6)
                print("web:", d)
    print("capturas en", salida)


if __name__ == "__main__":
    main(sys.argv[1:])

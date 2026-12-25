# -*- coding: utf-8 -*-
"""probar_novios.py - (25-dic) ¿Van a los novios el visor, el encuadre y el marco vertical de «Isla»? De punta a punta, sin abrir el programa: una
ventana de mentira pregunta (datos_analisis._Obra) y otro proceso, que hace de análisis, contesta (_Novios), con las fotos libres del programa.

  python PROGRAMA/herramientas/probar_novios.py                          qué contesta, cuánto tarda y si la segunda vez ya lo sabía
  python PROGRAMA/herramientas/probar_novios.py --hoja h.jpg [foto …]    además, dibujado sobre cada una (o sobre esas)"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)


def hijo():
    """Lo que hace el proceso del análisis: contestar mientras dure. (Hasta que le borren su archivo; esperando en la entrada, Windows no deja cargar
    onnxruntime en el otro hilo.)"""
    import datos_analisis
    import rutas
    datos_analisis._Novios.en_marcha(lambda m: print(m, flush=True))
    while os.path.isfile(os.path.join(rutas.DATOS, "sigue")):
        time.sleep(0.1)


def pregunta(fotos, seg=40.0):
    """{foto: [x, y, ancho, alto] o []}, segundos hasta la primera y hasta la última."""
    import datos_analisis as da
    import rutas
    from PySide6.QtCore import QUrl
    sigue = os.path.join(rutas.DATOS, "sigue")
    open(sigue, "w").close()
    llega, dicho, t = {}, {}, []
    urls = {QUrl.fromLocalFile(f).toString(): f for f in fotos}

    def entregar(d, parte=False):
        if d.get("novios"):
            t.append(time.perf_counter())
            llega.update(d["novios"])
    # (la mitad, como las fotos que Isla turna en la sala; las otras, como las tomas de la línea que pide datos_armado)
    van = list(urls)
    v = SimpleNamespace(isla=SimpleNamespace(_fotos=van[::2]), _url_de_ruta=lambda r: QUrl.fromLocalFile(str(r)).toString() if r else "")
    datos = da.Datos(v, entregar)
    p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--hijo"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, encoding="utf-8")

    def oye():
        for s in p.stdout:
            dicho.update({k: 1 for k in __import__("json").loads(s.split(" | ", 1)[1])})
            datos.linea(s.strip(), {})
    threading.Thread(target=oye, daemon=True).start()
    datos.esperar()
    datos.novios(van[1::2])
    t0 = time.perf_counter()
    while len(dicho) < len(fotos) and len(llega) < len(fotos) and time.perf_counter() - t0 < seg:
        time.sleep(0.02)
    time.sleep(0.4)
    datos.terminar()
    os.remove(sigue)
    fin = p.wait(20)
    return {f: llega.get(u) or [] for u, f in urls.items()}, (t[0] - t0 if t else 0.0), (t[-1] - t0 if t else 0.0), len(dicho), fin


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("fotos", nargs="*")
    a.add_argument("--hoja")
    a.add_argument("--hijo", action="store_true", help=argparse.SUPPRESS)
    a = a.parse_args()
    suyo = None
    if not a.hijo:
        suyo = tempfile.mkdtemp(prefix="probar_novios_")
        os.environ.update(TRAILER_DATOS=suyo, TRAILER_PAGINA="1", TRAILER_LIBERAR="0", PYTHONIOENCODING="utf-8")
    for c in ("nucleo", "interfaz", "analisis"):
        sys.path.insert(0, os.path.join(PROG, c))
    import rutas  # noqa: F401
    if a.hijo:
        return hijo()
    fotos = [os.path.abspath(f) for f in a.fotos] or sorted(glob.glob(os.path.join(rutas.RECURSOS, "isla_fotos", "*.jpg")))[:24]
    try:
        hay, uno, todas, dichas, fin = pregunta(fotos)
        print("%d fotos: contestó %d, con alguien de frente %d · la primera a los %.1f s y la última a los %.1f (abrir ese proceso incluido) · acabó con %s" % (
            len(fotos), dichas, sum(1 for c in hay.values() if c), uno, todas, fin))
        for f, c in hay.items():
            print("  %-16s %s" % (os.path.basename(f)[-16:], "x %.2f  y %.2f  ancho %.2f  alto %.2f" % (c[0] + c[2] / 2, c[1] + c[3] / 2, c[2], c[3]) if c else "— (al centro)"))
        otra, uno, _t, dichas, _f = pregunta(fotos)
        print("otra vez: %s, a los %.2f s" % ("lo mismo, ya lo sabía" if otra == hay else "NO DIJO LO MISMO", uno))
        if a.hoja:
            from PIL import Image, ImageDraw
            n = min(4, len(fotos))
            h = Image.new("RGB", (n * 404 + 4, -(-len(fotos) // n) * 274 + 4), "#808080")
            for i, (f, c) in enumerate(hay.items()):
                im = Image.open(f).convert("RGB")
                im.thumbnail((400, 270))
                if c:
                    ImageDraw.Draw(im).rectangle([c[0] * im.width, c[1] * im.height, (c[0] + c[2]) * im.width, (c[1] + c[3]) * im.height], outline="white", width=3)
                h.paste(im, (4 + i % n * 404, 4 + i // n * 274))
            h.save(a.hoja)
        return 0 if otra == hay and any(hay.values()) else 1
    finally:
        shutil.rmtree(suyo, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

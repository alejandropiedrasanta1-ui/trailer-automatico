# -*- coding: utf-8 -*-
"""antes_despues.py - (25-dic, la persona: «mejora todas las secciones y pestañas, menos texto y más motions») Todas las secciones de la ventana en
los dos estilos, con sus palabras contadas, repartidas en varias ventanas a la vez (invisibles y con datos aparte) para que tarde poco.

  python PROGRAMA/herramientas/capturas_web/antes_despues.py tomar antes                        todo, en los dos estilos
  python PROGRAMA/herramientas/capturas_web/antes_despues.py tomar despues --solo ajustes,popup_atras [--estilo isla]
  python PROGRAMA/herramientas/capturas_web/antes_despues.py palabras antes despues              la tabla: cuántas había y cuántas hay
  python PROGRAMA/herramientas/capturas_web/antes_despues.py hoja antes despues --solo ajustes,sala -o hoja.jpg
Queda en PROGRAMA/datos/pruebas/pulido_149/<nombre>/<estilo>/ (fuera de git)."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(os.path.dirname(AQUI))
BASE = os.path.join(PROG, "datos", "pruebas", "pulido_149")
SECCIONES = [["inicio", "encima", "horizontal"], ["vertical", "ajustes"], ["sala", "aviso", "empieza", "final", "terminado"], ["cola", "error"]]
A_LA_VEZ = 5


def popups():
    with open(os.path.join(AQUI, "guion_popups.py"), encoding="utf-8") as f:
        t = f.read()
    t = t[t.index("formas = ["):t.index("solo = [")]
    vistos = []
    for n in re.findall(r'\("([a-z_]+)", (?:lambda|self\.|w\.)', t):
        if n not in vistos:
            vistos.append(n)
    return vistos


def tomar(nombre, estilos, solo):
    partes = []
    for e in estilos:
        s = [[x for x in g if not solo or x in solo] for g in SECCIONES]
        partes += [(e, "secciones", {"CAP_SECCIONES": ",".join(g)}) for g in s if g]
        p = [x for x in popups() if not solo or "popup_" + x in solo or "popups" in solo]
        partes += [(e, "popups", {"CAP_POPUPS": ",".join(p[i:i + 11])}) for i in range(0, len(p), 11)]

    def una(x):
        estilo, guion, mas = x
        env = dict(os.environ, TRAILER_ESTILO=estilo, TRAILER_LIBERAR="0", TRAILER_NO_ESCRIBIR_MATERIAL="1", CAP_PLANTILLAS="1", PYTHONIOENCODING="utf-8", **mas)
        if guion == "popups":                                # (a su tamaño de siempre, y el mismo en los dos estilos)
            env.setdefault("CAP_ANCHO", "1600")
            env.setdefault("CAP_ALTO", "900")
        r = subprocess.run([sys.executable, os.path.join(AQUI, "capturar.py"), guion], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        m = re.search(r"capturas en (.+)", r.stdout)
        if not m:
            return "FALLA %s %s: %s" % (estilo, guion, (r.stdout + r.stderr)[-600:])
        de, a = m.group(1).strip(), os.path.join(BASE, nombre, estilo)
        os.makedirs(a, exist_ok=True)
        try:
            with open(os.path.join(de, "palabras.json"), encoding="utf-8") as f:
                nuevas = json.load(f)
        except OSError:                                      # (solo cintas: no se cuenta nada)
            nuevas = {}
        from PIL import Image
        for png in os.listdir(de):
            if png.endswith(".png"):
                Image.open(os.path.join(de, png)).convert("RGB").save(os.path.join(a, re.sub(r"^secciones_|\.png$", "", png) + ".jpg"), quality=90)
        shutil.rmtree(os.path.dirname(de), ignore_errors=True)       # (la carpeta temporal que hizo capturar.py)
        malos = [x for x in r.stdout.splitlines() if x.startswith(("MAL", "paso"))]
        return estilo, nuevas, malos
    with ThreadPoolExecutor(A_LA_VEZ) as ex:
        for r in ex.map(una, partes):
            if isinstance(r, str):
                print(r)
                continue
            estilo, nuevas, malos = r
            a = os.path.join(BASE, nombre, estilo, "palabras.json")
            d = leer(nombre, estilo)
            d.update(nuevas)
            with open(a, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
            for x in malos:
                print(estilo, x)
    for e in estilos:
        d = leer(nombre, e)
        print("%s · %s: %d secciones, %d palabras" % (nombre, e, len(d), sum(x["p"] for x in d.values())))


def leer(nombre, estilo):
    try:
        with open(os.path.join(BASE, nombre, estilo, "palabras.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def palabras(a, b, solo=()):
    for e in ("clasico", "isla"):
        x, y = leer(a, e), leer(b, e)
        filas = [(k, x.get(k), y.get(k)) for k in list(x) + [k for k in y if k not in x] if not solo or k in solo]
        print("== %s: %d -> %d palabras" % (e, sum(f[1]["p"] for f in filas if f[1] and f[2]), sum(f[2]["p"] for f in filas if f[1] and f[2])))
        print("  ".join("%s %s>%s" % (k, m["p"] if m else "-", n["p"] if n else "-") for k, m, n in filas))


def hoja(a, b, solo, salida, ancho=620):
    """Por fila, una sección: clásico antes y después, Isla antes y después, con sus palabras."""
    from PIL import Image, ImageDraw, ImageFont
    letra = lambda t: ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoeuib.ttf"), t)      # noqa: E731
    filas = [k for k in solo if any(os.path.isfile(os.path.join(BASE, b, e, k + ".jpg")) for e in ("clasico", "isla"))]
    alto = round(ancho * 9 / 16)
    im = Image.new("RGB", (4 * (ancho + 20) + 20, 70 + len(filas) * (alto + 66)), "#F4F4F6")
    d = ImageDraw.Draw(im)
    for c, t in enumerate(("Antes", "Después", "Antes · Isla", "Después · Isla")):
        d.text((24 + c * (ancho + 20), 18), t, fill="#111114", font=letra(30))
    for f, k in enumerate(filas):
        y = 70 + f * (alto + 66)
        for c, (n, e) in enumerate(((a, "clasico"), (b, "clasico"), (a, "isla"), (b, "isla"))):
            r, p = os.path.join(BASE, n, e, k + ".jpg"), leer(n, e).get(k)
            if os.path.isfile(r):
                g = Image.open(r)
                g.thumbnail((ancho, alto), Image.LANCZOS)
                im.paste(g, (20 + c * (ancho + 20), y))
            if p:
                d.text((24 + c * (ancho + 20), y + alto + 8), "%s · %d palabras" % (k.replace("popup_", "aviso: "), p["p"]), fill="#55555C", font=letra(21))
    im.save(salida, quality=88)
    print(salida, im.size)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("que", choices=("tomar", "palabras", "hoja"))
    ap.add_argument("nombres", nargs="+")
    ap.add_argument("--solo", default="")
    ap.add_argument("--estilo", default="clasico,isla")
    ap.add_argument("-o", default="hoja.jpg")
    o = ap.parse_args()
    solo = [x for x in o.solo.split(",") if x]
    if o.que == "tomar":
        tomar(o.nombres[0], o.estilo.split(","), solo)
    elif o.que == "palabras":
        palabras(o.nombres[0], o.nombres[1], solo)
    else:
        hoja(o.nombres[0], o.nombres[1], solo or list(leer(o.nombres[1], "isla")), o.o)

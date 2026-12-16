# -*- coding: utf-8 -*-
"""
hoja_claves.py - (15-dic, las 1000 mejoras: 1580 «hoja de cada clave» y 1581 «hoja de lo descartado») Para ver de un
vistazo si las IAs aciertan, sin abrir DaVinci ni cargar ninguna IA: cuadros al azar de cada momento clave que vio CLIP
o X-CLIP (ia_tomas «clave»; con «fuera» los que _claves_unicas sacó de su tramo del día) o de cada motivo por el que la
vista tiró un cuadro (ia «instantes»: sin cabeza, estorbo, piso...). Solo LEE datos/analisis/material.json; el cuadro sale
del archivo con ffmpeg (la foto, de la foto). Como las hojas a mano del 3-dic (hoja_ias.py), pero para cualquier evento.

    python PROGRAMA/herramientas/hoja_claves.py claves [--n 6] [--solo liga,entrada] [--salida CARPETA]
    python PROGRAMA/herramientas/hoja_claves.py descartes [--n 12] [--salida CARPETA]
    python PROGRAMA/herramientas/hoja_claves.py lista cuadros.json [--salida hoja.jpg]    ([[ruta, segundo, texto], ...])

Con TRAILER_DATOS=<carpeta> mira el análisis de otros datos. Las hojas quedan en datos/analisis/hojas (o en --salida).
Se mide así: de cada hoja, cuántos cuadros SÍ son lo que dice (precisión de esa clave o de ese motivo en ese evento).
"""
import os
import sys
import io
import json
import random
import argparse
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402

ANCHO, ALTO, COLUMNAS = 320, 180, 4
FOTO = (".jpg", ".jpeg", ".png")


def _items():
    with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
        return json.load(f).get("items") or []


def _cuadro(ruta, t):
    """El cuadro de ese segundo (PIL, ya chico) o None."""
    from PIL import Image, ImageOps
    try:
        if ruta.lower().endswith(FOTO):
            im = ImageOps.exif_transpose(Image.open(ruta)).convert("RGB")
        else:
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.2f" % max(0.0, float(t)), "-i", ruta, "-frames:v", "1",
                                "-vf", "scale=%d:-2" % ANCHO, "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                               capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA)
            if not r.stdout:
                return None
            im = Image.open(io.BytesIO(r.stdout)).convert("RGB")
        im.thumbnail((ANCHO, ALTO))
        return im
    except Exception:
        return None


def hoja(celdas, titulo, salida):
    """celdas: [(ruta, segundo, texto)] -> una hoja JPG de COLUMNAS por fila con el texto debajo de cada cuadro."""
    from PIL import Image, ImageDraw, ImageFont
    try:
        letra = ImageFont.truetype("segoeui.ttf", 15)
        grande = ImageFont.truetype("segoeuib.ttf", 20)
    except Exception:
        letra = grande = ImageFont.load_default()
    filas = max(1, (len(celdas) + COLUMNAS - 1) // COLUMNAS)
    h = Image.new("RGB", (COLUMNAS * ANCHO, 34 + filas * (ALTO + 40)), (14, 15, 16))
    d = ImageDraw.Draw(h)
    d.text((8, 6), titulo, fill=(242, 184, 75), font=grande)
    for i, (ruta, t, texto) in enumerate(celdas):
        x, y = (i % COLUMNAS) * ANCHO, 34 + (i // COLUMNAS) * (ALTO + 40)
        im = _cuadro(ruta, t)
        if im is not None:
            h.paste(im, (x + (ANCHO - im.width) // 2, y + (ALTO - im.height) // 2))
        d.text((x + 6, y + ALTO + 2), str(texto)[:44], fill=(230, 230, 230), font=letra)
        d.text((x + 6, y + ALTO + 20), "%s @ %.1f s" % (os.path.basename(ruta)[:30], float(t)), fill=(150, 150, 150),
               font=letra)
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    h.save(salida, quality=85)
    return salida


def _nombre(texto):
    return "".join(c if c.isalnum() else "_" for c in texto)[:40]


def claves(n=6, solo=None):
    """{clave: [(ruta, segundo, texto)]} de lo que vio CLIP / X-CLIP en todo el evento."""
    grupos = {}
    for it in _items():
        ia = it.get("ia_tomas") or {}
        for campo in ("clave", "clave_fuera"):
            for x in ia.get(campo) or []:
                if len(x) < 3 or (solo and x[1] not in solo):
                    continue
                fuente = x[3] if len(x) > 3 else "clip"
                grupos.setdefault(x[1], []).append((it["ruta"], float(x[0] or 0.0), "%s %.2f %s%s" % (
                    x[1], float(x[2]), fuente, " (fuera)" if campo == "clave_fuera" else "")))
    return grupos


def descartes(n=12):
    """{motivo: [(ruta, segundo, texto)]} de los cuadros que la vista dio por malos."""
    grupos = {}
    for it in _items():
        for x in (it.get("ia") or {}).get("instantes") or []:
            if len(x) > 3 and x[2] is False and x[3]:
                grupos.setdefault(str(x[3]), []).append((it["ruta"], float(x[0] or 0.0), str(x[3])))
    return grupos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=("claves", "descartes", "lista"))
    ap.add_argument("archivo", nargs="?")
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--solo", default="")
    ap.add_argument("--salida", default="")
    a = ap.parse_args()
    if a.que == "lista":
        with open(a.archivo, encoding="utf-8") as f:
            celdas = [(x[0], x[1], x[2] if len(x) > 2 else "") for x in json.load(f)]
        salida = a.salida or os.path.splitext(a.archivo)[0] + ".jpg"
        print(hoja(celdas, "%d cuadros de %s" % (len(celdas), os.path.basename(a.archivo)), salida))
        return
    n = a.n or (6 if a.que == "claves" else 12)
    grupos = claves(n, set(a.solo.split(",")) if a.solo else None) if a.que == "claves" else descartes(n)
    carpeta = a.salida or os.path.join(rutas.ANALISIS, "hojas")
    azar = random.Random(0)                       # los mismos cuadros cada vez: se puede comparar antes y después
    for k, lista in sorted(grupos.items(), key=lambda kv: -len(kv[1])):
        archivos = len({r for r, _t, _x in lista})
        muestra = azar.sample(lista, min(n, len(lista)))
        sal = hoja(muestra, "%s: %d cuadros en %d archivos (%d al azar)" % (k, len(lista), archivos, len(muestra)),
                   os.path.join(carpeta, "%s_%s.jpg" % (a.que, _nombre(k))))
        print("%-14s %4d cuadros %4d archivos  %s" % (k, len(lista), archivos, sal))


if __name__ == "__main__":
    main()

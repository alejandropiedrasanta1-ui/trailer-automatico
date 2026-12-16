# -*- coding: utf-8 -*-
"""
comparar_capturas.py - (15-dic, mejora 1200) ¿Cambió algo de la ventana sin querer? Saca las fotos de cada página
(Inicio, Tráilers, Plantillas, Ajustes) a varios tamaños y escalas con `medir_fluidez.py capturas` (la ventana real,
con datos aparte y «menos movimiento» para que el mosaico y el astrolabio no se muevan), las guarda con la versión de
config/version.txt y las compara con las de la versión anterior por zonas: lo que cambió sale marcado en rojo en una
hoja por foto (antes | ahora | cambios) y en un resumen.

  python PROGRAMA/herramientas/comparar_capturas.py                     5 tamaños x 2 escalas (~6 min) y compara
  python PROGRAMA/herramientas/comparar_capturas.py --tams 1366x728 --escalas 1      solo uno (~25 s)
  python PROGRAMA/herramientas/comparar_capturas.py --solo-comparar [--contra 1.9.111] [--con 1.9.112]

Deja todo en DATOS/fluidez/versiones/<versión>/ (cap_*.png) y DATOS/fluidez/versiones/hojas_<versión>_vs_<otra>/
(hoja_*.jpg + resumen.txt). Si la versión ya tenía fotos, las nuevas van en <versión>_2, _3... Una zona cuenta como
cambiada si su diferencia media pasa de UMBRAL (en 0-255, tras un suavizado que se come el ruido del JPG y del texto
suavizado). Sale 1 si alguna foto cambió (con «menos movimiento», dos pasadas de la misma versión dan 0 %; a veces
el mosaico de fotos del fondo del Inicio queda corrido unos píxeles: zonas sueltas en sus bordes, no es la ventana).
"""
import os
import re
import sys
import glob
import shutil
import subprocess

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(PROG, "nucleo"))
import rutas  # noqa: E402

TAMS = ["880x580", "1146x960", "1366x728", "1920x1080", "2293x960"]
ESCALAS = ["1", "1.5"]
UMBRAL = 8              # diferencia media de una zona (0-255) para contarla como cambiada (--umbral)
ZONA = 16               # lado de la zona, en píxeles de la foto reducida a 1200 de ancho (--zona)
CARPETA = os.path.join(rutas.DATOS, "fluidez", "versiones")


def version():
    try:
        with open(os.path.join(rutas.CONFIG_PROG, "version.txt"), encoding="utf-8") as f:
            return f.read().strip() or "sin-version"
    except OSError:
        return "sin-version"


def capturar(tams, escalas):
    """Una pasada de medir_fluidez.py capturas por tamaño y escala; devuelve la carpeta de esta versión."""
    v = version()
    destino, n = os.path.join(CARPETA, v), 2
    while os.path.isdir(destino) and os.listdir(destino):
        destino, n = os.path.join(CARPETA, "%s_%d" % (v, n)), n + 1
    os.makedirs(destino, exist_ok=True)
    salida = os.path.join(rutas.DATOS, "fluidez")
    for esc in escalas:
        for tam in tams:
            eti = "%s@%s" % (tam, esc)
            for viejo in glob.glob(os.path.join(salida, "cap_*")):
                try:
                    os.remove(viejo)
                except OSError:
                    pass
            env = dict(os.environ, TRAILER_MEDIR_TAM=tam, TRAILER_MEDIR_ETIQUETA=eti, TRAILER_QUIETO="1",
                       QT_SCALE_FACTOR=esc, TRAILER_LIBERAR=os.environ.get("TRAILER_LIBERAR", "0"))
            print("fotos %s ..." % eti, flush=True)
            subprocess.run([sys.executable, os.path.join(AQUI, "medir_fluidez.py"), "capturas"], env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            hechas = [f for f in glob.glob(os.path.join(salida, "cap_*.png"))]
            for f in hechas:
                shutil.copy2(f, destino)
            if not hechas:
                print("   sin fotos (la ventana se cerró antes): %s" % eti)
    return destino


def anterior(actual, contra=None):
    if contra:
        r = os.path.join(CARPETA, contra)
        return r if os.path.isdir(r) else None
    otras = [d for d in glob.glob(os.path.join(CARPETA, "*")) if os.path.isdir(d)
             and not os.path.basename(d).startswith("hojas_") and os.path.normcase(d) != os.path.normcase(actual)
             and glob.glob(os.path.join(d, "cap_*.png"))]
    return max(otras, key=os.path.getmtime) if otras else None


def comparar(antes_dir, ahora_dir):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    hojas = os.path.join(CARPETA, "hojas_%s_vs_%s" % (os.path.basename(ahora_dir), os.path.basename(antes_dir)))
    os.makedirs(hojas, exist_ok=True)
    filas, cambiadas = [], 0
    for ruta in sorted(glob.glob(os.path.join(ahora_dir, "cap_*.png"))):
        nombre = os.path.basename(ruta)
        vieja = os.path.join(antes_dir, nombre)
        if not os.path.isfile(vieja):
            filas.append("  nueva (no había antes)   %s" % nombre)
            continue
        a, b = Image.open(vieja).convert("RGB"), Image.open(ruta).convert("RGB")
        nota = ""
        if a.size != b.size:
            nota = "  tamaño %dx%d -> %dx%d" % (a.size + b.size)
        ancho = min(1200, b.width)
        alto = round(b.height * ancho / b.width)
        a2 = a.resize((ancho, alto), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.2))
        b2 = b.resize((ancho, alto), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.2))
        dif = ImageChops.difference(a2, b2).convert("L")
        marcada = b.resize((ancho, alto), Image.LANCZOS)
        d = ImageDraw.Draw(marcada, "RGBA")
        zonas = total = 0
        px = dif.load()
        for y0 in range(0, alto, ZONA):
            for x0 in range(0, ancho, ZONA):
                x1, y1 = min(ancho, x0 + ZONA), min(alto, y0 + ZONA)
                s = n = 0
                for y in range(y0, y1, 2):              # una de cada 2 filas y columnas: basta y va 4 veces más rápido
                    for x in range(x0, x1, 2):
                        s += px[x, y]
                        n += 1
                total += 1
                if n and s / n > UMBRAL:
                    zonas += 1
                    d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(255, 40, 40, 70), outline=(255, 40, 40, 220))
        pct = 100.0 * zonas / max(1, total)
        if zonas or nota:
            cambiadas += 1
        filas.append("  %5.1f %% cambiado   %s%s" % (pct, nombre, nota))
        if zonas or nota:                              # la hoja: antes | ahora | cambios
            lado = 600
            h = round(alto * lado / ancho)
            hoja = Image.new("RGB", (lado * 3 + 20, h + 28), (20, 20, 22))
            for i, im in enumerate((a.resize((ancho, alto)), b.resize((ancho, alto)), marcada)):
                hoja.paste(im.resize((lado, h), Image.LANCZOS), (i * (lado + 10), 28))
            dd = ImageDraw.Draw(hoja)
            for i, t in enumerate(("antes: " + os.path.basename(antes_dir), "ahora: " + os.path.basename(ahora_dir),
                                   "cambios: %.1f %%" % pct)):
                dd.text((i * (lado + 10) + 6, 8), t, fill=(230, 230, 230))
            hoja.save(os.path.join(hojas, "hoja_" + nombre[4:-4] + ".jpg"), "JPEG", quality=85)
    faltan = sorted(set(map(os.path.basename, glob.glob(os.path.join(antes_dir, "cap_*.png")))) -
                    set(map(os.path.basename, glob.glob(os.path.join(ahora_dir, "cap_*.png")))))
    filas += ["  ya no está              %s" % f for f in faltan]
    texto = "Capturas %s comparadas con %s (zona %d px, umbral %d):\n%s\n%d de %d fotos cambiaron.\n" % (
        os.path.basename(ahora_dir), os.path.basename(antes_dir), ZONA, UMBRAL, "\n".join(filas), cambiadas,
        len(filas))
    with open(os.path.join(hojas, "resumen.txt"), "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto + "Hojas en " + hojas)
    return 1 if cambiadas else 0


def main(argv):
    def arg(nombre, defecto):
        return argv[argv.index(nombre) + 1] if nombre in argv and argv.index(nombre) + 1 < len(argv) else defecto
    global UMBRAL, ZONA
    UMBRAL, ZONA = float(arg("--umbral", UMBRAL)), int(arg("--zona", ZONA))
    tams = [t for t in re.split(r"[,\s]+", arg("--tams", ",".join(TAMS))) if t]
    escalas = [e for e in re.split(r"[,\s]+", arg("--escalas", ",".join(ESCALAS))) if e]
    if "--solo-comparar" in argv:
        ahora = os.path.join(CARPETA, arg("--con", version()))
    else:
        ahora = capturar(tams, escalas)
    antes = anterior(ahora, arg("--contra", None))
    if antes is None:
        print("Fotos guardadas en %s; no hay otra versión con que comparar (la próxima vez sí)." % ahora)
        return 0
    return comparar(antes, ahora)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))

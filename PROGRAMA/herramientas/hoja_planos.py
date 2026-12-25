# -*- coding: utf-8 -*-
"""hoja_planos.py <video terminado> <línea> [carpeta] [ancho=300] [filas=11] [cols=2]: el video YA RENDERIZADO, plano a plano.

Hojas de contacto con cada plano QUE SE VE (la pista de arriba manda), 3 cuadros por plano (uno cada ~3 s en los largos) sacados
del video terminado, y su rótulo: nº, minuto, duración, toma (H022 = VIDEO HORIZONTAL 022, V = vertical, D = dron, C = captura,
F = foto), segundo de la toma (@; en las cámaras con código de tiempo, con él sumado) y velocidad (x0.50). Al lado deja
`<línea>_planos.json` con la lista.

`<línea>` es lo que escribió el armado en `<DATOS>/vistas_previas` (30min, VERTICAL 1min, TRAILER PLANTILLA 5 HORIZONTAL, VIDEO
DRON…) o la ruta de ese .json. Sin [carpeta]: PROGRAMA/datos/pruebas/hojas/<línea> (fuera de git: salen clientes).

(23-dic, por qué existe: la boda 62 salió con el plan en seco sin quejas y el video de 30 min llevaba la misma toma de maquillaje
diez veces seguidas, 62 % del tiempo fuera de orden y «El pastel» sobre el ramo. Solo se vio mirando el video terminado plano a
plano.) Otra carpeta de datos: TRAILER_DATOS. Un video de 30 min tarda ~2 min, solo procesador y en prioridad baja."""
import io
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
SIN_VENTANA = 0x08000000 if os.name == "nt" else 0
BAJA = 0x4000 if os.name == "nt" else 0          # BELOW_NORMAL_PRIORITY_CLASS
LETRA = {"VIDEO HORIZONTAL": "H", "VIDEO VERTICAL": "V", "DRON": "D", "CAPTURA": "C", "FOTO": "F"}


def corto(ruta):
    b = os.path.basename(ruta or "?")
    m = re.match(r"(VIDEO HORIZONTAL|VIDEO VERTICAL|DRON|CAPTURA|FOTO) (\d+)", b)
    return LETRA[m.group(1)] + m.group(2) if m else b[:18]


def la_linea(nombre):
    if os.path.isfile(nombre):
        return nombre
    sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
    import rutas
    c = os.path.join(rutas.DATOS, "vistas_previas")
    r = os.path.join(c, nombre + ".json")
    if not os.path.isfile(r):
        hay = sorted(f[:-5] for f in os.listdir(c) if f.endswith(".json")) if os.path.isdir(c) else []
        raise SystemExit("No está «%s» en %s. Hay: %s" % (nombre, c, ", ".join(hay) or "ninguna línea"))
    return r


def se_ven(d):
    """[(desde, hasta, clip o None)] lo que se ve en cada momento: de los clips de video que caen ahí, el de arriba."""
    clips = [c for c in d["video"] if c["t1"] - c["t0"] > 0.05]
    bordes = sorted({round(x, 3) for c in clips for x in (c["t0"], c["t1"])})
    out = []
    for a, b in zip(bordes, bordes[1:]):
        m = (a + b) / 2.0
        encima = [c for c in clips if c["t0"] <= m < c["t1"]]
        c = max(encima, key=lambda x: x["pista"]) if encima else None
        if out and out[-1][2] is c:
            out[-1][1] = b
        else:
            out.append([a, b, c])
    return out


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    from PIL import Image, ImageDraw, ImageFont
    video, linea = sys.argv[1], la_linea(sys.argv[2])
    op = dict(a.split("=", 1) for a in sys.argv[3:] if re.match(r"(ancho|filas|cols)=", a))
    nom = os.path.splitext(os.path.basename(linea))[0]
    sueltos = [a for a in sys.argv[3:] if not re.match(r"(ancho|filas|cols)=", a)]
    sal = sueltos[0] if sueltos else os.path.join(os.path.dirname(AQUI), "datos", "pruebas", "hojas", nom)
    os.makedirs(sal, exist_ok=True)
    with open(linea, encoding="utf-8") as f:
        d = json.load(f)
    de_pie = d.get("alto", 1080) > d.get("ancho", 1920)
    W = int(op.get("ancho", 170 if de_pie else 300))
    H = int(round(W * d.get("alto", 1080) / float(d.get("ancho", 1920))))
    filas, cols = int(op.get("filas", 4 if de_pie else 11)), int(op.get("cols", 4 if de_pie else 2))
    planos, lista = [], []
    for n, (a, b, c) in enumerate(se_ven(d)):
        largo = b - a
        if largo < 0.2:
            continue
        k = 3 if largo <= 9 else min(9, 3 * int(round(largo / 9.0 + 0.49)))
        ts = [a + largo * x for x in (0.12, 0.5, 0.88)] if k == 3 else [a + largo * (i + 0.5) / k for i in range(k)]
        vel = c["src_dur"] / max(0.01, c["t1"] - c["t0"]) if c else 0.0
        lista.append({"n": n, "a": round(a, 2), "b": round(b, 2), "toma": corto(c["ruta"]) if c else "NEGRO",
                      "pista": c["pista"] if c else 0, "src": round(c["src"] + (a - c["t0"]) * vel, 2) if c else 0,
                      "vel": round(vel, 2), "archivo": os.path.basename(c["ruta"]) if c else ""})
        planos.append(ts)
    with open(os.path.join(sal, nom + "_planos.json"), "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=0)

    def cuadro(t):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "2", "-ss", "%.3f" % t, "-i", video,
                            "-frames:v", "1", "-vf", "scale=%d:%d" % (W, H), "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "3",
                            "-"], capture_output=True, creationflags=SIN_VENTANA | BAJA)
        try:
            return Image.open(io.BytesIO(r.stdout)).convert("RGB")
        except Exception:
            return Image.new("RGB", (W, H), (120, 0, 0))     # rojo: ese cuadro no se pudo sacar

    with ThreadPoolExecutor(4) as ex:
        imagenes = list(ex.map(cuadro, [t for ts in planos for t in ts]))
    try:
        letra = ImageFont.truetype("arialbd.ttf", 15)
    except OSError:
        letra = ImageFont.load_default()
    trozos, i = [], 0
    for k, ts in enumerate(planos):
        for g in range(0, len(ts), 3):
            trozos.append((k, g, imagenes[i + g:i + min(g + 3, len(ts))]))
        i += len(ts)
    hojas = []
    for h in range(0, len(trozos), filas * cols):
        q = trozos[h:h + filas * cols]
        hoja = Image.new("RGB", (cols * (3 * (W + 2) + 8), ((len(q) + cols - 1) // cols) * (H + 24)), (20, 20, 20))
        dib = ImageDraw.Draw(hoja)
        for j, (k, g, ims) in enumerate(q):
            x0, y0, e = (j % cols) * (3 * (W + 2) + 8), (j // cols) * (H + 24), lista[k]
            dib.text((x0 + 3, y0 + 2), "#%d  %d:%04.1f  %.1fs  %s @%.1f%s%s" % (
                e["n"], e["a"] // 60, e["a"] % 60, e["b"] - e["a"], e["toma"], e["src"],
                "" if abs(e["vel"] - 1) < 0.03 or e["toma"] == "NEGRO" else "  x%.2f" % e["vel"], "  (sigue)" if g else ""),
                font=letra, fill=(170, 170, 170) if g else (255, 225, 0))
            for m, im in enumerate(ims):
                hoja.paste(im, (x0 + m * (W + 2), y0 + 22))
        hojas.append(os.path.join(sal, "%s_%02d.jpg" % (nom, len(hojas) + 1)))
        hoja.save(hojas[-1], quality=86)
    print("%d planos · %d hojas en %s" % (len(planos), len(hojas), sal))


if __name__ == "__main__":
    main()

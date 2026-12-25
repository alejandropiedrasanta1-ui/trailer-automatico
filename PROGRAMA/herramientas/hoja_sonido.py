# -*- coding: utf-8 -*-
"""
hoja_sonido.py - (24-dic, la persona: «mejora todas las IAs») Comprobar con los OJOS lo que el oído dice que oyó: por cada
tramo, tres cuadros del video y su espectrograma (0-7 kHz) en una sola imagen. Así se supo que una «risa segura» era una
madre hablando entre sollozos y otra, un carraspeo.

    python PROGRAMA/herramientas/hoja_sonido.py <salida.jpg> "<video>|<ini>|<fin>" ["<video>|<ini>|<fin>" ...]
    python PROGRAMA/herramientas/hoja_sonido.py <salida.jpg> --evento <material.json> [risas|aplausos|vitores] [--tope 12]
                                            los tramos que el oído guardó en ese análisis (item["oido"]["clap"])

Cómo leerlo: una RISA son pulsos seguidos con rayas de voz («ja-ja-ja», 4-6 por segundo) y casi siempre un soplo detrás; un
GRITO, rayas largas que suben o bajan; los APLAUSOS, una franja llena de motitas de arriba abajo; un LLANTO, voz normal
rota por golpes muy juntos y soplos. Las rayas verdes son el principio y el final del tramo; abajo, una marca por segundo.
Solo lee: no escribe nada en el material. Va en segundo plano, con dos lecturas a la vez.
"""
import io
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ALTO, CUADRO, ONDA = 118, 210, 620
AIRE_S = 1.5                    # segundos de margen a cada lado del tramo
SIN_VENTANA = 0x08000000 | 0x4000 if os.name == "nt" else 0


def _ffmpeg(orden):
    return subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "2"] + orden, capture_output=True, timeout=90,
                          stdin=subprocess.DEVNULL, creationflags=SIN_VENTANA).stdout


def cuadro(video, t):
    """El cuadro clave más cercano (basta para ver quién ríe y es varias veces más rápido que el exacto)."""
    from PIL import Image
    try:
        b = _ffmpeg(["-noaccurate_seek", "-skip_frame", "nokey", "-ss", "%.2f" % max(0.0, t), "-i", video, "-frames:v", "1",
                     "-vf", "scale=-2:%d" % ALTO, "-f", "image2pipe", "-c:v", "mjpeg", "-"])
        return Image.open(io.BytesIO(b)).convert("RGB")
    except Exception:
        return Image.new("RGB", (CUADRO, ALTO), (60, 0, 0))


def espectro(video, a, b):
    import numpy as np
    from PIL import Image
    x = np.frombuffer(_ffmpeg(["-ss", "%.2f" % a, "-t", "%.2f" % (b - a), "-i", video, "-vn", "-ac", "1", "-ar", "16000",
                               "-f", "s16le", "-"]), np.int16).astype(np.float32) / 32768.0
    x = np.pad(x, (0, max(0, int((b - a) * 16000) - len(x))))
    n = 640
    tr = np.lib.stride_tricks.sliding_window_view(x, n)[::max(80, len(x) // ONDA)] * np.hanning(n)
    e = 20 * np.log10(np.abs(np.fft.rfft(tr, axis=1))[:, :int(7000 / 16000.0 * n)] + 1e-6).T[::-1]
    lo, hi = np.percentile(e, 20), np.percentile(e, 99.7)
    im = Image.fromarray((np.clip((e - lo) / (hi - lo + 1e-6), 0, 1) * 255).astype(np.uint8)).resize((ONDA, ALTO))
    return Image.merge("RGB", (im, im.point(lambda v: int(v * 0.85)), im.point(lambda v: int(90 + v * 0.3))))


def hoja(salida, tramos):
    """tramos: [(video, ini, fin, letrero)]"""
    from PIL import Image, ImageDraw, ImageFont
    try:
        letra = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        letra = ImageFont.load_default()
    im = Image.new("RGB", (CUADRO * 3 + ONDA + 20, (ALTO + 26) * len(tramos)), (18, 18, 22))
    d = ImageDraw.Draw(im)
    with ThreadPoolExecutor(2) as ex:
        cuadros = [[ex.submit(cuadro, v, a + (b - a) * f) for f in (0.15, 0.5, 0.85)] for v, a, b, _l in tramos]
        ondas = [ex.submit(espectro, v, max(0.0, a - AIRE_S), b + AIRE_S) for v, a, b, _l in tramos]
        for n, (_v, a, b, letrero) in enumerate(tramos):
            y, x0, ini, fin = n * (ALTO + 26), CUADRO * 3 + 10, max(0.0, a - AIRE_S), b + AIRE_S
            d.text((6, y + 4), ("%.1f-%.1f s  %s" % (a, b, letrero))[:150], font=letra, fill=(255, 220, 120))
            for k, c in enumerate(cuadros[n]):
                c = c.result()
                c.thumbnail((CUADRO - 4, ALTO))
                im.paste(c, (k * CUADRO, y + 24))
            im.paste(ondas[n].result(), (x0, y + 24))
            for t in (a, b):
                q = x0 + int((t - ini) / (fin - ini) * ONDA)
                d.line((q, y + 24, q, y + 24 + ALTO), fill=(0, 255, 120))
            for s in range(int(ini) + 1, int(fin) + 1):
                q = x0 + int((s - ini) / (fin - ini) * ONDA)
                d.line((q, y + 18 + ALTO, q, y + 24 + ALTO), fill=(255, 255, 255))
    im.save(salida, quality=85)
    return salida


def del_evento(material, que, tope):
    with open(material, encoding="utf-8") as f:
        items = json.load(f).get("items") or []
    out = []
    for it in items:
        for s in (((it.get("oido") or {}).get("clap") or {}).get(que) or []):
            if it.get("ruta") and os.path.isfile(it["ruta"]):
                out.append((float(s[2]), (it["ruta"], float(s[0]), float(s[1]), "%s (%s) %s" % (que, s[3], it.get("nombre") or ""))))
    return [x for _z, x in sorted(out, key=lambda x: -x[0])[:tope]]


def main(a):
    if len(a) < 2 or a[0] in ("-h", "--help"):
        print(__doc__)
        return 1
    if a[1] == "--evento":
        resto = a[3:]
        tope = int(resto[resto.index("--tope") + 1]) if "--tope" in resto else 12
        que = next((x for x in resto if x in ("risas", "aplausos", "vitores", "llanto")), "risas")
        tramos = del_evento(a[2], que, tope)
    else:
        tramos = []
        for x in a[1:]:
            v, ini, fin = x.rsplit("|", 2)
            tramos.append((v, float(ini), float(fin), os.path.basename(v)))
    if not tramos:
        print("No hay ningún tramo que enseñar (¿está el video en su sitio?).")
        return 1
    print(hoja(a[0], tramos))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))

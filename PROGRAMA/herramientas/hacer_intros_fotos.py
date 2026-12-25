# -*- coding: utf-8 -*-
"""hacer_intros_fotos.py - Los ejemplos de las intros de fotos «de composición» (armado/intro_fotos.py) para la ventana.

Por cada intro: el clip tal como lo hace el armado (con 8 fotos de muestra de recursos/inicio_fotos, Unsplash), su SFX,
la música de intro de un estilo desde su principio (como la coloca el programa: sus golpes caen a 1,7 y 3,35 s) y
2,5 s de «video» con el destello de entrada.

    recursos/audio/INTROS/<clave>.mp4     el ejemplo con sonido (lleva SFX de la biblioteca: fuera de git)
    recursos/intros_fotos/<clave>.jpg     su miniatura (para «Ver más» de la página Horizontal)

    python PROGRAMA/herramientas/hacer_intros_fotos.py            todas
    python PROGRAMA/herramientas/hacer_intros_fotos.py giro luz   solo esas
    python PROGRAMA/herramientas/hacer_intros_fotos.py --tiempos  cuánto tarda cada clip (sin escribir ejemplos)
    python PROGRAMA/herramientas/hacer_intros_fotos.py --hoja <carpeta> [claves] [300] [--vertical]   5 cuadros de cada una
    python PROGRAMA/herramientas/hacer_intros_fotos.py --detalle <carpeta> [claves] [--vertical]   12 cuadros de cada
                                                       .mp4 que dejó --hoja (la intro entera: detalle_<clave>.jpg)
    (sin opciones REHACE los ejemplos de «Ver más»: pisa recursos/audio/INTROS y recursos/intros_fotos)
"""
import math
import os
import subprocess
import sys
import tempfile
import time
import wave

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nucleo"))
import rutas  # noqa: E402  (pone el código en sys.path)
import intro_fotos as IF  # noqa: E402

BODA = ["boda_01", "boda_03", "boda_10", "boda_11", "boda_14", "boda_17", "boda_09", "boda_18"]
XV = ["xv_26", "xv_20", "xv_28", "xv_25", "xv_30", "xv_33", "xv_27", "xv_31"]
FOTOS = {"polaroids": XV, "mosaico": XV, "muro": XV, "abanico": XV}
VIDEO = {"polaroids": "xv_21", "mosaico": "xv_21", "muro": "xv_32", "abanico": "xv_32", "tira": "boda_18",
         "glitch": "boda_13"}
MUSICA = {"luz": "4 EMOTIVO", "polaroids": "4 EMOTIVO", "abanico": "4 EMOTIVO", "tira": "3 CLASICO",
          "glitch": "2 JUVENIL", "mosaico": "2 JUVENIL", "vuelo": "2 JUVENIL"}
MINIATURA = {"rafaga": 0.42, "polaroids": 0.89, "tira": 0.36, "mosaico": 0.75, "muro": 0.45, "luz": 0.40,
             "glitch": 0.52, "giro": 0.58, "abanico": 0.79, "vuelo": 0.52}      # parte de la intro que se ve (ya asentada)
COLA_S = 2.5
TEXTO_XV, TEXTO_BODA = ("Valeria", "MIS XV AÑOS"), ("Ana & Luis", "NUESTRA BODA")   # el caption de apertura del ejemplo


def foto(n):
    return os.path.join(rutas.RECURSOS, "inicio_fotos", n + ".jpg")


def clip_zoom(tmp):
    """La intro «Zoom» de siempre (cada foto se aleja suave, cortes 7-6-5-5-5-4-4-4) como clip, para que en «Ver más»
    se pueda comparar y volver a ella. Su sonido: XV_RAMPA_ZOOM.wav."""
    import numpy as np
    L = IF._Lienzo()
    fs = [L.cubrir(L.leer(foto(n)), 2208, 1242) for n in BODA]
    cortes = [7, 6, 5, 5, 5, 4, 4, 4]
    video = os.path.join(tmp, "zoom_clip.mp4")
    ff = IF._ffmpeg_video(video, 24)
    for i, c in enumerate(cortes):
        for g in range(c):
            img = L.acabado(L.afin(fs[i], IF.W / 2, IF.H / 2, (1 / 1.15) * (1.13 - 0.018 * g), 0, reflejo=True))
            ff.stdin.write((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
    ff.stdin.close()
    ff.wait()
    sfx = next((r for r in (os.path.join(rutas.AUDIO, "XV_RAMPA_ZOOM.wav"),
                            os.path.join(rutas.RECURSOS, "sfx", "XV_RAMPA.wav")) if os.path.isfile(r)), None)
    return {"video": video, "sfx": sfx, "cuadros": sum(cortes)}


def ejemplo(clave, tmp):
    import cv2
    import numpy as np
    fps = 24
    hecho = clip_zoom(tmp) if clave == "zoom" else \
        IF.hacer(clave, [foto(n) for n in FOTOS.get(clave, BODA)], fps, log=lambda t: None,
                 texto=TEXTO_XV if clave in FOTOS else TEXTO_BODA)
    n = hecho["cuadros"]
    cola = int(COLA_S * fps)
    # el sonido: la música de intro desde su principio + el SFX de la intro, a -14 LUFS
    mus = os.path.join(rutas.RECURSOS, "musica", MUSICA.get(clave, "1 CINE LATINO"), "01 INTRO.mp3")
    total = (n + cola) / float(fps)
    b = np.zeros((int(total * IF.SR), 2), np.float32)
    y = IF._leer_audio(mus)[:len(b)]
    b[:len(y)] += y * (0.14 / (np.sqrt((y ** 2).mean()) + 1e-6))
    if hecho["sfx"]:
        s = IF._leer_audio(hecho["sfx"])[:len(b)]
        b[:len(s)] += s * 1.1
    k = int(0.6 * IF.SR)
    b[-k:] *= np.linspace(1, 0, k, dtype=np.float32)[:, None] ** 1.5
    wav = os.path.join(tmp, clave + ".wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(IF.SR)
        w.writeframes((np.clip(b * 0.7, -1, 1) * 32767).astype("<i2").tobytes())
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    fin = r[r.rfind("Summary:"):]
    lufs = float(fin.split("I:")[1].split("LUFS")[0]) if "I:" in fin else -14.0
    # la imagen: el clip + la «primera toma» (una foto que se acerca) con el destello
    L = IF._Lienzo()
    toma = L.cubrir(L.leer(foto(VIDEO.get(clave, "boda_07"))), 2112, 1188, nitidez=0.4)
    sal_v = os.path.join(rutas.AUDIO, "INTROS", clave + ".mp4")
    os.makedirs(os.path.dirname(sal_v), exist_ok=True)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "960x540", "-r", str(fps), "-i", "-",
         "-i", wav, "-af", "volume=%.2fdB,alimiter=limit=0.84:level=false" % (-14.0 - lufs),
         "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
         "-movflags", "+faststart", "-shortest", sal_v], stdin=subprocess.PIPE)
    cap = cv2.VideoCapture(hecho["video"])
    mini, j = None, 0
    while True:
        ok, im = cap.read()
        if not ok:
            break
        ch = cv2.resize(im, (960, 540), interpolation=cv2.INTER_AREA)
        if mini is None and j >= int(n * MINIATURA.get(clave, 0.5)):
            mini = cv2.resize(im, (480, 270), interpolation=cv2.INTER_AREA)
        ff.stdin.write(ch.tobytes())
        j += 1
    cap.release()
    for g in range(cola):
        img = L.afin(toma, 960 + 0.25 * g, 540, (1 / 1.1) * (1.005 + 0.07 * g / 72.0), 0, reflejo=True)
        img = L.acabado(img + 0.92 * math.exp(-g / 2.4) * max(0.0, 1.0 - g / float(IF.DESTELLO_F)) ** 0.5)
        ch = cv2.resize((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), (960, 540), interpolation=cv2.INTER_AREA)
        ff.stdin.write(ch.tobytes())
    ff.stdin.close()
    ff.wait()
    sal_m = os.path.join(rutas.RECURSOS, "intros_fotos", clave + ".jpg")
    os.makedirs(os.path.dirname(sal_m), exist_ok=True)
    if mini is not None:
        cv2.imencode(".jpg", mini, [cv2.IMWRITE_JPEG_QUALITY, 86])[1].tofile(sal_m)
    return j, sal_v


def hoja(carpeta, claves, cuadros=0, vertical=False):
    """(9-dic) Para MIRAR un cambio en las intros sin DaVinci ni música: 5 cuadros de cada una (la entrada del caption,
    ya asentado y su salida) en `carpeta`/hoja.jpg. cuadros: otro largo (300 = las plantillas, a 30 c/s). (18-dic)
    vertical: a 1080x1920, como en las plantillas verticales (intro_fotos.vertical())."""
    import cv2
    import numpy as np
    M = IF.vertical() if vertical else IF
    tam = (203, 360) if vertical else (640, 360)
    fps = 30 if cuadros else 24
    os.makedirs(carpeta, exist_ok=True)
    filas = []
    for c in claves:
        t0 = time.time()
        v = os.path.join(carpeta, c + ".mp4")
        n = M.render_video(c, [foto(x) for x in FOTOS.get(c, BODA)], v, fps=fps, n=cuadros or None,
                           texto=TEXTO_XV if c in FOTOS else TEXTO_BODA)
        cap, fotogramas = cv2.VideoCapture(v), []
        while True:
            ok, im = cap.read()
            if not ok:
                break
            fotogramas.append(im)
        cap.release()
        j0, e, s, fin = M.tiempos_texto(n, fps)
        quiero = [int(j0 + 0.3 * e), int(j0 + 0.7 * e), int(j0 + 1.5 * e), int(fin - s), int(fin - 0.4 * s)]
        fila = np.hstack([cv2.resize(fotogramas[min(len(fotogramas) - 1, q)], tam, interpolation=cv2.INTER_AREA)
                          for q in quiero])
        cv2.putText(fila, "%s  %d" % (c, n) if vertical else "%s  %d cuadros  %s" % (c, n, quiero), (10, 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        filas.append(fila)
        print("%-10s %3d cuadros  %5.1f s" % (c, n, time.time() - t0), flush=True)
    sal = os.path.join(carpeta, "hoja.jpg")
    cv2.imencode(".jpg", np.vstack(filas), [cv2.IMWRITE_JPEG_QUALITY, 84])[1].tofile(sal)
    return sal


def detalle(carpeta, claves, vertical=False, cuantos=12):
    """(20-dic) La intro ENTERA de un vistazo: `cuantos` cuadros repartidos de cada <clave>.mp4 que --hoja dejó en
    `carpeta` (el primero y el último incluidos: el arranque y el cuadro que casa con el corte al video), en
    `carpeta`/detalle_<clave>.jpg, cada cuadro con su número. La hoja solo enseña los 5 cuadros del caption."""
    import cv2
    import numpy as np
    tam, col = ((270, 480), 6) if vertical else ((480, 270), 4)
    hechas = []
    for c in claves:
        cap, fotogramas = cv2.VideoCapture(os.path.join(carpeta, c + ".mp4")), []
        while True:
            ok, im = cap.read()
            if not ok:
                break
            fotogramas.append(im)
        cap.release()
        if not fotogramas:
            continue
        n = len(fotogramas)
        celdas = []
        for q in sorted({int(round(i * (n - 1) / float(cuantos - 1))) for i in range(cuantos)}):
            ch = cv2.resize(fotogramas[q], tam, interpolation=cv2.INTER_AREA)
            cv2.putText(ch, str(q), (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
            cv2.putText(ch, str(q), (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            celdas.append(ch)
        while len(celdas) % col:
            celdas.append(np.zeros_like(celdas[0]))
        sal = os.path.join(carpeta, "detalle_%s.jpg" % c)
        cv2.imencode(".jpg", np.vstack([np.hstack(celdas[i:i + col]) for i in range(0, len(celdas), col)]),
                     [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(sal)
        hechas.append(sal)
    return hechas


if __name__ == "__main__":
    args = sys.argv[1:]
    conocidas = ("--hoja", "--detalle", "--tiempos", "--vertical")
    if any(a.startswith("-") and a not in conocidas for a in args):
        # (20-dic) «--help» o una opción mal escrita REHACÍA los ejemplos de «Ver más» (pisa recursos/…): ahora solo
        # enseña la ayuda
        print(__doc__)
        sys.exit(0 if any(a in ("-h", "--help", "--ayuda") for a in args) else 2)
    claves = [a for a in args if a in IF.ESTILOS or a == "zoom"] or ["zoom"] + IF.ORDEN
    if "--detalle" in args:                          # --detalle <carpeta> [claves] [--vertical]: de los .mp4 de --hoja
        k = args.index("--detalle")
        print("\n".join(detalle(args[k + 1], [c for c in claves if c != "zoom" or "zoom" in args],
                                vertical="--vertical" in args)))
    elif "--hoja" in args:                           # --hoja <carpeta> [claves] [cuadros]
        k = args.index("--hoja")
        # (11-dic) la Zoom y las otras de Ajustes también, si se piden: en las plantillas horizontales van como clip
        print(hoja(args[k + 1], [c for c in claves if c != "zoom" or "zoom" in args],
                   next((int(a) for a in args[k + 2:] if a.isdigit()), 0), vertical="--vertical" in args))
    elif "--tiempos" in args:
        with tempfile.TemporaryDirectory() as tmp:
            for c in [x for x in claves if x != "zoom"]:
                t0 = time.time()
                n = IF.render_video(c, [foto(x) for x in FOTOS.get(c, BODA)], os.path.join(tmp, c + ".mp4"))
                print("%-10s %3d cuadros  %5.1f s" % (c, n, time.time() - t0), flush=True)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            for c in claves:
                t0 = time.time()
                n, v = ejemplo(c, tmp)
                print("%-10s %3d cuadros de intro  %5.1f s  %s (%.1f MB)" % (c, n, time.time() - t0, os.path.basename(v),
                                                                           os.path.getsize(v) / 1e6), flush=True)

# -*- coding: utf-8 -*-
"""
probar_motor_propio.py - (25-dic) ¿Este equipo sabe sacar un video SIN ningún editor? En dos o tres minutos, en Windows y en Mac, sin tomas de
nadie, sin DaVinci y sin tocar los datos del programa: se hace su propio material, arma con él un video de 15 segundos que lleva de todo
(intro de fotos, barras de cine, lados de una toma vertical, títulos, transiciones, zoom de fotos, cámara lenta, luces, dos voces y música), lo
saca con todo lo que este equipo tenga para codificar y mira lo que salió.

    python probar_motor_propio.py --mini                    todo; al final, TODO BIEN (sale 0) o qué salió mal (sale 1)
    python probar_motor_propio.py --mini --salida <carpeta> deja ahí los videos, hoja.jpg y resultado.json (sin esto, los borra)
    python probar_motor_propio.py --mini --solo procesador,nvidia,fallos       solo eso (nvidia · amd · intel · apple · procesador · fallos)
    python probar_motor_propio.py --mini --exige apple      además, falla si este equipo no tiene ese codificador
    python probar_motor_propio.py --mini --ffmpeg <carpeta> con ESE ffmpeg: el que lleva dentro el programa ya compilado, no el del equipo
    python probar_motor_propio.py --mini --solo apple,fallos --veces 20       los fallos de la tarjeta, veinte veces: lo que solo se atasca a veces
    python probar_motor_propio.py --mini --referencia       rehace la imagen de referencia (después de cambiar algo que se ve; mirarla)

QUÉ MIRA en cada video: cuadros y duración, ninguno en negro, la imagen contra la de referencia (probar_motor_propio.jpg, aquí al lado), el
sonido a -14 LUFS, la música que baja con las voces y cada voz en su sitio.
LOS CAMINOS: NVIDIA (NVENC), AMD (AMF), Intel (Quick Sync), Apple (VideoToolbox) y el procesador (x265). El que este equipo no tiene se dice, y
aun así se comprueba que su ffmpeg entienda lo que se le pide.
LOS FALLOS: hace que el codificador se caiga, se trabe o saque mal la imagen a la mitad: el video tiene que salir igual, con el procesador, y
la barra no puede retroceder. También que un video cortado siga donde iba.
SI SE ATASCA (31-dic, VISTO en macOS 26, una de tres: hora y media sin moverse): a los ATASCO_S de una prueba dice en qué línea está cada hilo y qué
ffmpeg siguen vivos, y acaba en rojo.
"""
import faulthandler
import functools
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
REFERENCIA = os.path.join(AQUI, "probar_motor_propio.jpg")
FPS, W, H, CUADROS = 24, 1920, 1080, 360
MIRA = (12, 32, 50, 66, 78, 88, 104, 118, 130, 146, 160, 172, 186, 196, 208, 216, 236, 260, 284, 294, 304, 314, 326, 340, 350)
VW, VH, COL = 320, 180, 5                            # cada cuadro de la hoja, y cuántos por fila
# cuánto puede cambiar un cuadro (de 0 a 255). COMPROBADO estropeándolos: con esto canta un cuadro corrido, un 3 % más oscuro, los colores de
# otra norma y un título, el crédito o el subtítulo que falten
MEDIA_MAX, TROZO_MAX = 2.5, 8.0
CAMINOS = {"nvidia": ("hevc_nvenc", "NVIDIA"), "amd": ("hevc_amf", "AMD"), "intel": ("hevc_qsv", "Intel"),
           "apple": ("hevc_videotoolbox", "Apple"), "procesador": ("libx265", "Procesador")}
T0 = time.time()


ATASCO_S = 420


def atento(que):
    """Desde aquí, ATASCO_S para esa prueba. Si se pasa: los ffmpeg vivos, la línea en que está cada hilo, y fuera."""
    def cuenta():
        if parar.wait(ATASCO_S - 5):
            return
        di("ATASCADO en «%s» (%d s)" % (que, ATASCO_S))
        if os.name != "nt":
            print(subprocess.run("ps -axo pid,ppid,stat,etime,wchan,command | grep -i -E 'ffmpeg|motor_propio' | grep -v grep", shell=True,
                                 capture_output=True, text=True, timeout=20).stdout, flush=True)
    if getattr(atento, "parar", None):
        atento.parar.set()
    parar = atento.parar = threading.Event()
    faulthandler.dump_traceback_later(ATASCO_S, exit=True, file=sys.stdout)
    threading.Thread(target=cuenta, daemon=True).start()


def di(m):
    print("%5.0f s  %s" % (time.time() - T0, m), flush=True)


def ff(*a, entra=None):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *a], input=entra, capture_output=True)
    if r.returncode:
        raise RuntimeError("ffmpeg: " + r.stderr.decode("utf-8", "replace")[-400:])
    return r.stdout


# ------------------------------------------------------------------ el material, inventado
def _letra(peso, tam):
    import rutas
    from PIL import ImageFont
    return ImageFont.truetype(os.path.join(rutas.RECURSOS, "fuentes", "Montserrat-%s.ttf" % peso), tam)


COLORES = ((90, 60, 200), (200, 120, 60), (70, 150, 60), (60, 90, 160), (160, 60, 120), (40, 130, 190), (150, 150, 50), (90, 90, 90))


@functools.lru_cache(maxsize=16)
def _fondo(n, w, h):
    """El cielo y el número de esa escena (lo que no se mueve)."""
    import numpy as np
    from PIL import Image, ImageDraw
    a = np.array(COLORES[n % 8], np.float32)
    u = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    im = np.repeat((1.0 - u) * (a * 0.45) + u * np.minimum(255.0, a * 0.7 + 105.0), w, axis=1)
    p = Image.fromarray(np.clip(im + 0.5, 0, 255).astype(np.uint8))
    ImageDraw.Draw(p).text((int(0.80 * w), int(0.20 * h)), str(n + 1), font=_letra("Bold", int(190 * h / 1080.0)), fill=(255, 255, 255))
    return np.asarray(p)


def dibujo(n, w, h, corre=0.0):
    """Una «escena» de mentira: cielo, cerros, luces y una pareja. n cambia sus colores y es el número que lleva; corre (0-1) la mueve."""
    import cv2
    import numpy as np
    im, a = _fondo(n, w, h).copy(), COLORES[n % 8]
    s, dx = h / 1080.0, corre * 0.18 * w

    def xy(x, y):
        return int(round(x * w + dx * (0.35 if y < 0.6 else 1.0))), int(round(y * h))
    for k in range(9):                               # luces
        cv2.circle(im, xy(0.04 + 0.118 * k, 0.10 + 0.05 * math.sin(2.1 * k + n)), int(26 * s), (190, 225, 255), -1, cv2.LINE_AA)
    cv2.ellipse(im, xy(0.22, 1.02), (int(0.42 * w), int(0.34 * h)), 0, 180, 360, tuple(float(x) * 0.35 for x in a), -1, cv2.LINE_AA)
    cv2.ellipse(im, xy(0.86, 1.05), (int(0.46 * w), int(0.42 * h)), 0, 180, 360, tuple(float(x) * 0.25 for x in a), -1, cv2.LINE_AA)
    x, y = 0.40, 0.42                                # ella y él
    piel, vestido, traje = (150, 180, 225), (240, 240, 245), (70, 45, 30)
    cv2.fillPoly(im, [np.array([xy(x - 0.018, y + 0.09), xy(x + 0.018, y + 0.09), xy(x + 0.085, y + 0.48), xy(x - 0.085, y + 0.48)], np.int32)],
                 vestido, cv2.LINE_AA)
    cv2.circle(im, xy(x, y + 0.035), int(0.055 * h), piel, -1, cv2.LINE_AA)
    cv2.fillPoly(im, [np.array([xy(x + 0.09, y + 0.06), xy(x + 0.165, y + 0.06), xy(x + 0.17, y + 0.48), xy(x + 0.085, y + 0.48)], np.int32)],
                 traje, cv2.LINE_AA)
    cv2.circle(im, xy(x + 0.127, y), int(0.055 * h), piel, -1, cv2.LINE_AA)
    return im


def _video(ruta, cuadros, w, h, fps, *como, sonido=None):
    """Los cuadros BGR de un generador, hechos video como lo haría una cámara."""
    ent = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (w, h), "-r", fps, "-i", "-"]
    if sonido:
        ent += ["-i", sonido, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k"]
    p = subprocess.Popen(ent + ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", *como, "-colorspace", "bt709", "-color_primaries",
                                "bt709", "-color_trc", "bt709", "-color_range", "tv", ruta], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for im in cuadros:
        p.stdin.write(memoryview(im).cast("B"))
    p.stdin.close()
    e = p.stderr.read()
    if p.wait():
        raise RuntimeError("ffmpeg: " + e.decode("utf-8", "replace")[-300:])


def _onda(ruta, x, sr):
    import numpy as np
    import wave
    x = np.clip(np.atleast_2d(x.T).T * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(ruta, "wb") as f:
        f.setnchannels(x.shape[1])
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(x.tobytes())


VOZ = {1: 700.0, 2: 1100.0}                          # dónde se oye cada voz de mentira (Hz); la música, en 262


def _voz(cual, segundos, sr):
    """Algo que suena a sílabas: un tono con sus armónicos que se abre y se cierra cuatro veces por segundo."""
    import numpy as np
    t = np.arange(int(segundos * sr)) / float(sr)
    abre = 0.25 + 0.75 * np.sin(2 * np.pi * 2.0 * t) ** 2
    return abre * sum(g * np.sin(2 * np.pi * VOZ[cual] * k * t) for k, g in ((1, 0.30), (2, 0.10), (3, 0.05)))


def material(c):
    """Todo en la carpeta c. {nombre: ruta}"""
    import cv2
    import numpy as np
    os.makedirs(c, exist_ok=True)
    m = {n: os.path.join(c, n) for n in ("camara 4k.mp4", "celular.mp4", "fiesta 60.mp4", "luz.mp4", "intro.mp4", "vertical.jpg", "musica.wav",
                                         "voz 1.wav", "voz 2.wav", "golpe.wav")}
    m["fotos"] = []
    for n in range(8):
        r = os.path.join(c, "foto %d.jpg" % (n + 1))
        cv2.imencode(".jpg", dibujo(n, 2400, 1600), [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tofile(r)
        m["fotos"].append(r)
    cv2.imencode(".jpg", dibujo(6, 1200, 1800), [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tofile(m["vertical.jpg"])
    sr = 48000
    t = np.arange(16 * sr) / float(sr)
    acorde = sum(g * np.sin(2 * np.pi * f * t) for f, g in ((130.8, 0.20), (261.6, 0.20), (329.6, 0.10), (392.0, 0.08)))
    pulso = 0.75 + 0.25 * np.exp(-6.0 * (t % 0.5))
    _onda(m["musica.wav"], np.stack([acorde * pulso, acorde * pulso * 0.9], 1), sr)
    v = _voz(1, 4.0, sr)
    _onda(m["voz 1.wav"], np.stack([v, v * 0.0], 1), sr)       # solo en el lado izquierdo, como un micrófono de cámara
    _onda(m["voz 2.wav"], _voz(2, 4.0, 44100), 44100)
    r = np.random.default_rng(3).normal(0.0, 0.25, sr)
    _onda(m["golpe.wav"], r * np.hanning(sr), sr)
    x264 = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "12"]
    # la cámara: 4K a 29,97, con su grano; el celular: H.265 acostado con la marca de girarlo; la fiesta: 60 cuadros por segundo y con voz
    grano = cv2.merge([np.random.default_rng(5).normal(0.0, 5.0, (1080 + 40, 1920 + 40)).round().astype(np.int16)] * 3)

    def camara():
        for k in range(100):
            g = grano[(k * 7) % 40:(k * 7) % 40 + 1080, (k * 13) % 40:(k * 13) % 40 + 1920]
            yield cv2.resize(cv2.add(dibujo(1, 1920, 1080, k / 100.0), g, dtype=cv2.CV_8U), (3840, 2160), interpolation=cv2.INTER_LINEAR)
    _video(m["camara 4k.mp4"], camara(), 3840, 2160, "30000/1001", *x264, sonido=m["musica.wav"])
    acostado = os.path.join(c, "acostado.mp4")
    _video(acostado, (cv2.rotate(dibujo(2, 1080, 1920, k / 60.0), cv2.ROTATE_90_CLOCKWISE) for k in range(60)), 1920, 1080, "30", "-c:v",
           "libx265", "-preset", "ultrafast", "-crf", "14", "-x265-params", "log-level=error", "-tag:v", "hvc1")
    ff("-display_rotation", "90", "-i", acostado, "-c", "copy", m["celular.mp4"])
    _video(m["fiesta 60.mp4"], (dibujo(4, 1920, 1080, k / 90.0) for k in range(90)), 1920, 1080, "60", *x264, sonido=m["voz 1.wav"])

    def luz():
        ys, xs = np.mgrid[0:1:270j, 0:1:480j].astype(np.float32)
        for k in range(38):
            g = np.exp(-(((xs - 0.1 - 0.8 * k / 38.0) / 0.22) ** 2 + ((ys - 0.2) / 0.5) ** 2))[..., None]
            yield cv2.resize((g * np.float32([40, 120, 230])).astype(np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)
    _video(m["luz.mp4"], luz(), W, H, "24", *x264)
    import intro_fotos
    # la intro de verdad, con la mitad de sus cuadros (es lo que más tarda de todo esto) y las caras dichas: no todos los equipos las hallan igual
    caras = [(0.363, 0.40, 0.073, 0.11), (0.490, 0.365, 0.073, 0.11)]
    intro_fotos.render_video("abanico", m["fotos"], m["intro.mp4"], fps=FPS, n=40, texto=("Nuestra boda", "NUESTRA HISTORIA DE AMOR"),
                             focos={r: caras for r in m["fotos"]})
    return m


# ------------------------------------------------------------------ la línea de 15 s
def linea(m, serifa="FogtwoNo5"):
    """La línea neutra (docs/LINEA.md) con todo lo que sabe hacer el motor."""
    v43 = 0.8008                                     # de 29,97 a 24: cada cuadro, uno
    cs, ts = [], []

    def clip(i, pista, desde, hasta, ruta="", tipo="video", **k):
        cs.append(dict({"id": i, "pista": pista, "desde": desde, "dura": hasta - desde, "tipo": tipo, "ruta": ruta}, **k))

    def texto(clip_, desde, hasta, que, fuente, peso, tam, y, estilo, x=0.5, efectos=None, **k):
        if clip_ not in {c["id"] for c in cs}:
            clip(clip_, 5, desde, hasta, tipo="titulo", **({"efectos": efectos} if efectos else {}))
        ts.append(dict({"id": "%s-%d" % (clip_, len(ts)), "clip": clip_, "desde": desde, "dura": hasta - desde, "texto": que, "fuente": fuente,
                        "peso": peso, "tam": tam, "color": "#FFFFFF", "x": x, "y": y, "estilo": estilo}, **k))
    clip("a", 1, 80, 120, m["camara 4k.mp4"], en_s=0.2, fps_fuente=29.97, velocidad=v43, ruido=4,
         claves=[{"prop": "zoom", "cuadro": 0, "valor": 1.0, "curva": "suave"}, {"prop": "zoom", "cuadro": 39, "valor": 1.12, "curva": "suave"}])
    clip("b", 1, 120, 164, m["celular.mp4"], en_s=0.2, fps_fuente=30.0, velocidad=0.8, ajuste="entera", giro_archivo=90, ruido=3,
         efectos=[{"tipo": "relleno_lados"}])
    clip("c", 1, 164, 196, m["fotos"][3], "foto", efectos=[{"tipo": "zoom_lento"}])
    clip("d", 1, 196, 220, m["vertical.jpg"], "foto", ajuste="entera",
         efectos=[{"tipo": "fondo_borroso", "zoom": 0.30, "x": 0, "y": 0, "luz": 0.62}])
    clip("e", 1, 220, 296, m["camara 4k.mp4"], en_s=0.35, fps_fuente=29.97, velocidad=v43, ruido=4)
    clip("f", 1, 296, 336, m["fiesta 60.mp4"], en_s=0.2, fps_fuente=60.0, velocidad=0.3, entre_cuadros="inventa", voltea="h", zoom=1.1, giro=2,
         claves=[{"prop": "x", "cuadro": 0, "valor": -40, "curva": "lineal"}, {"prop": "x", "cuadro": 39, "valor": 40, "curva": "lineal"}],
         tono=[{"pendiente": [1.12, 1.0, 0.9], "desplazo": [0.02, 0.0, -0.01], "potencia": [0.95, 1.0, 1.0], "satura": 0.8}])
    clip("g", 1, 336, 360, m["fiesta 60.mp4"], en_s=0.9, fps_fuente=60.0, velocidad=0.4, sale=14,
         efectos=[{"tipo": "luz", "gana": 1.05, "contraste": 0.08, "satura": 0.7},
                  {"tipo": "bordes", "gana": 0.55, "ancho": 0.8, "alto": 0.45, "suave": 0.2}, {"tipo": "grano", "fuerza": 0.25}])
    clip("luz", 4, 300, 330, m["luz.mp4"], en_s=0.1, fps_fuente=24.0, modo="pantalla", opacidad=0.8, entra=6, sale=6)
    clip("barras", 6, 40, 116, tipo="color", color="#000000", efectos=[{"tipo": "barras", "alto": 0.128}])
    clip("destello", 7, 79, 91, tipo="color", color="#FFFFFF", opacidad=0.7, sale=11)
    clip("intro", 9, 0, 80, m["intro.mp4"], en_s=0.0, fps_fuente=24.0, velocidad=0.5, ajuste="entera")
    velo = [{"tipo": "velo", "color": "#000000", "fuerza": 0.25, "forma": {"x": 0.5, "y": 0.5, "ancho": 0.9, "alto": 0.2, "suave": 0.16}}]
    texto("credito", 90, 118, "UN FILM DE", "Montserrat", "Light", 38.0, 0.5, "credito", x=0.355)
    texto("credito", 90, 118, "CINEMA PRODUCTIONS", "Montserrat", "SemiBold", 36.0, 0.5, "credito", x=0.541)
    texto("boda", 126, 160, "NUESTRA BODA", serifa, "Regular", 150.0, 0.80, "titulo", entra=1, sale=1,
          detalle={"aparece": [4, 16], "letras": "centro"})
    texto("siempre", 170, 194, "Para siempre", "Great Vibes", "Regular", 170.0, 0.78, "escritura", entra=1, sale=6,
          detalle={"escribe": [1, 14], "crece": 1.045})
    texto("sueno", 200, 220, "Un sueño que empieza", serifa, "Regular", 90.0, 0.5, "frase")
    texto("entrada", 298, 334, "La entrada", serifa, "Regular", 119.0, 0.46, "escritura", efectos=velo, entra=1, sale=1,
          detalle={"letras": "izquierda", "aparece": [2, 13], "se_va": [27, 35]})
    texto("entrada", 298, 334, "QUE COMIENCE LA FIESTA", "Montserrat", "Regular", 38.0, 0.56, "subtitulo", entra=8, sale=8,
          detalle={"espacio": [1.22, 1.42], "aparece": [4, 14]})

    def pasa(en, dura, corte, tipo, sale, entra):
        return {"pista": 1, "en": en, "dura": dura, "corte": corte, "tipo": tipo, "nombre": "", "sale": sale, "entra": entra}

    def suena(i, pista, desde, hasta, ruta, de, en_s=0.0, **k):
        return dict({"id": i, "pista": pista, "desde": desde, "dura": hasta - desde, "ruta": ruta, "en_s": en_s, "de": de}, **k)
    baja = [[0, -8], [118, -8], [126, -22], [196, -22], [204, -8], [294, -8], [302, -22], [338, -22], [346, -8], [359, -8]]
    izq = json.dumps({"track_mapping": {"1": {"channel_idx": [1, 1], "mute": False, "type": "stereo"}}})
    return {"v": 1, "nombre": "PRUEBA - MINI", "evento": "PRUEBA", "fps": 24.0, "ancho": W, "alto": H, "cuadros": CUADROS, "clips": cs, "textos": ts,
            "transiciones": [pasa(117, 6, 120, "disolver", "a", "b"), pasa(158, 12, 164, "disolver", "b", "c"),
                             pasa(190, 12, 196, "negro", "c", "d"), pasa(214, 12, 220, "disolver", "d", "e"),
                             pasa(293, 6, 296, "disolver", "e", "f"), pasa(333, 6, 336, "disolver", "f", "g")],
            "audio": [suena("m", 2, 0, 360, m["musica.wav"], "musica", claves_db=baja, sale=20),
                      suena("v1", 1, 126, 196, m["fiesta 60.mp4"], "voz", 0.1, db=-4.0, limpia=60, canales=izq, entra=4, sale=4),
                      suena("v2", 1, 302, 338, m["voz 2.wav"], "voz", 0.3, db=-4.0, limpia=75, entra=4, sale=4),
                      suena("s", 7, 156, 176, m["golpe.wav"], "sfx", db=-10.0),
                      suena("n", 8, 220, 296, m["camara 4k.mp4"], "ambiente", 0.35, db=-30.0)],
            "marcas": []}


# ------------------------------------------------------------------ mirar lo que salió
def cuadros_de(video):
    import numpy as np
    q = ff("-i", video, "-an", "-vf", "scale=%d:%d:flags=area+accurate_rnd+full_chroma_int:in_color_matrix=bt709:out_range=pc,"
           "format=bgr24" % (VW, VH), "-f", "rawvideo", "-")
    return np.frombuffer(q, np.uint8).reshape(-1, VH, VW, 3)


def distancia(a, b):
    """(diferencia media, la del trozo que más cambia) entre dos cuadros de la hoja, de 0 a 255."""
    import cv2
    import numpy as np
    d = a.astype(np.float32) - b.astype(np.float32)
    trozos = cv2.resize(d, (VW // 20, VH // 20), interpolation=cv2.INTER_AREA)
    return float(np.abs(d).mean()), float(np.abs(trozos).max())


class Notas:
    def __init__(self):
        self.mal, self.dice = [], []

    def ver(self, bien, que):
        (self.dice if bien else self.mal).append(que)


def sonido(video, n, desde=0):
    """-14 LUFS, la música abajo con las voces y cada voz en su sitio."""
    import masterizar
    import numpy as np
    if not masterizar.masterizar(video, lambda t: None):
        return n.ver(False, "no se pudo dejar el sonido a -14")
    lufs, pico = masterizar.medir(video)
    n.ver(lufs is not None and abs(lufs + 14.0) <= 0.6, "%.1f LUFS" % (lufs if lufs is not None else -99))
    n.ver(pico is not None and pico <= -0.3, "pico %.1f dB" % (pico if pico is not None else 0))
    a = np.frombuffer(ff("-i", video, "-vn", "-ar", "48000", "-ac", "2", "-f", "f32le", "-"), np.float32).reshape(-1, 2)
    n.ver(abs(len(a) / 48000.0 - CUADROS / FPS) < 0.08, "%.2f s de sonido" % (len(a) / 48000.0))

    def nivel(cuadro, hz, lado):
        i = int((cuadro - desde) / FPS * 48000)
        y = a[i:i + 24000, lado] * np.hanning(24000)
        return 20 * math.log10(float(np.abs(np.fft.rfft(y))[int(hz / 2.0) - 3:int(hz / 2.0) + 4].max()) + 1e-6)
    for quien, dentro, hz in (("1", 150, VOZ[1]), ("2", 312, VOZ[2])):
        baja = nivel(60, 261.6, 0) - nivel(dentro, 261.6, 0)
        n.ver(abs(baja - 14.0) < 2.0, "música -%.0f dB con la voz %s" % (baja, quien))
        n.ver(min(nivel(dentro, hz, z) - nivel(60, hz, z) for z in (0, 1)) > 25, "voz %s en su sitio y por los dos lados" % quien)


def imagen(video, ref, n, cuadros=CUADROS, desde=0, sin_letra=False):
    """Los cuadros del video (para la hoja), ya comparados con los de referencia."""
    import numpy as np
    im = cuadros_de(video)
    n.ver(len(im) == cuadros, "%d cuadros" % len(im))
    # en negro solo puede estar en medio de la transición a negro y en el fundido del final
    negros = [k + desde for k, x in enumerate(im) if x.mean() < 6 and not (193 <= k + desde <= 198 or k + desde >= 355 or k + desde <= 1)]
    n.ver(not negros, "sin cuadros negros" if not negros else "%d cuadros negros (el %d)" % (len(negros), negros[0]))
    lenta = [np.abs(im[k - desde].astype(int) - im[k - 1 - desde]).mean() for k in range(301, 330) if 0 < k - desde < len(im)]
    if lenta:
        n.ver(min(lenta) > 0.05, "la cámara lenta no repite cuadros")
    peor = (0.0, 0.0, 0)
    for j, k in enumerate(MIRA):
        if ref is None or not 0 <= k - desde < len(im) or (sin_letra and k in (130, 146, 208, 216, 304, 314, 326)):
            continue
        a, b = distancia(im[k - desde], ref[j])
        if a > MEDIA_MAX or b > TROZO_MAX:
            n.ver(False, "el cuadro %d no es el de referencia (%.1f; %.0f en un trozo)" % (k, a, b))
        peor = max(peor, (a, b, k))
    if ref is not None:
        n.ver(True, "igual a la referencia (el que más, %.1f de 255)" % peor[0])
    return im


def leer_referencia():
    import cv2
    import numpy as np
    if not os.path.isfile(REFERENCIA):
        return None
    h = cv2.imdecode(np.fromfile(REFERENCIA, np.uint8), cv2.IMREAD_COLOR)
    return [h[j // COL * VH:(j // COL + 1) * VH, j % COL * VW:(j % COL + 1) * VW] for j in range(len(MIRA))]


def hoja(filas):
    import cv2
    import numpy as np
    return cv2.imencode(".jpg", np.vstack([np.hstack(f) for f in filas]), [
        cv2.IMWRITE_JPEG_QUALITY, 94, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])[1]


# ------------------------------------------------------------------ los fallos, provocados
class Estropeado:
    """subprocess con un codificador que falla: se cae («cae»), se queda quieto («traba») o saca otra imagen («mal»). Donde no hay tarjeta,
    debajo trabaja el procesador haciéndose pasar por ella."""

    def __init__(self, como, codec, args, real, cuando=0.35):
        self.como, self.codec, self.args, self.real, self.veces, self.cuando = como, codec, args, real, 0, cuando

    def __getattr__(self, n):
        return getattr(subprocess, n)

    def Popen(self, cmd, **k):
        if self.codec not in cmd:
            return subprocess.Popen(cmd, **k)
        cmd, self.veces = list(cmd), self.veces + 1
        if not self.real:
            i = cmd.index(self.codec)
            cmd[i:i + 1 + len(self.args)] = ["libx265", "-preset", "ultrafast", "-crf", "20", "-x265-params", "log-level=error:info=0:bframes=0"]
        if self.como == "mal":
            i = cmd.index("-vf") + 1
            cmd[i] = "negate," + cmd[i]
        if self.como == "traba":                     # ni lee, ni escribe, ni acaba
            cmd = ["ffmpeg", "-v", "error", "-nostdin", "-re", "-f", "lavfi", "-i", "anullsrc", "-t", "600", "-f", "null", "-"]
        p = subprocess.Popen(cmd, **k)
        if self.como == "cae":
            threading.Timer(self.cuando, p.kill).start()
        return p


def pedazo(l, desde, hasta):
    return dict(l, entrega={"desde": desde, "hasta": hasta, "ancho": W, "alto": H, "nombre": "", "carpeta": ""})


def con_fallo(como, l, sale, real, ref, sin_letra, cuando=0.35):
    """Un trozo de la línea con el codificador estropeado: tiene que salir entero igual, sin que la barra retroceda. real: el de la tarjeta de
    este equipo, si tiene."""
    import motor_propio as mp
    if real:
        hay(real)                                    # (deja puestas sus opciones)
    codec, args = real or "hevc_nvenc", list(mp._COD["args"] if real and mp._COD["args"] else mp._MANERAS[real or "hevc_nvenc"][0])
    n, dicho, barra, ventana = Notas(), [], [], []
    antes = (mp.subprocess, mp.TRABADO_S, mp.RESPIRO_S)
    mp._COD.update(n=codec, args=args, visto=set(), fallos=0)
    mp.LECTOR["no"].clear()
    mp.subprocess, mp.TRABADO_S, mp.RESPIRO_S = Estropeado(como, codec, args, real, cuando), 12.0 if como == "traba" else antes[1], 0.1
    # (28-dic: con 3 s, en un equipo ocupado al 100 % el procesador sano también «se quedaba trabado» y la prueba fallaba sola)
    if not real:
        os.environ["TRAILER_LEE"] = "qsv"            # (de paso: una tarjeta que no lee las tomas)
    fin = threading.Event()

    def espia():
        import rutas
        while not fin.wait(0.15):
            try:
                with open(os.path.join(rutas.DATOS, "editor_propio", "ahora.json"), encoding="utf-8") as f:
                    d = json.load(f)
                if d.get("video") == os.path.basename(sale):
                    ventana.append((d["pct"], d["paso"]))
            except (OSError, ValueError):
                pass
    h = threading.Thread(target=espia, daemon=True)
    h.start()
    t = time.time()
    try:
        mp.hacer(l, sale, barra.append, log=dicho.append)
    except Exception as ex:
        n.ver(False, "no salió el video: %s" % str(ex)[:160])
    finally:
        fin.set()
        h.join(2)
        veces = mp.subprocess.veces
        mp.subprocess, mp.TRABADO_S, mp.RESPIRO_S = antes
        os.environ.pop("TRAILER_LEE", None)
        mp._COD.update(n=None, args=None, visto=set(), fallos=0)
        mp.LECTOR["no"].clear()
    if not n.mal:
        e = l["entrega"]
        imagen(sale, ref, n, e["hasta"] - e["desde"], e["desde"], sin_letra)
        n.ver(veces > 0 and any("procesador, tarda más" in x for x in dicho), "siguió con el procesador")
        n.ver(all(x.startswith(("Aviso", "Editor propio")) for x in dicho), "a la persona no le sale nada")
        n.ver(barra == sorted(barra) and barra[-1] == 100.0, "la barra no retrocede")
        n.ver([p for p, _q in ventana] == sorted(p for p, _q in ventana) and not {"cortado", "fallo"} & {q for _p, q in ventana},
              "ni la de la ventana")
        if not [p for p, _q in ventana] == sorted(p for p, _q in ventana):
            di("lo que vio la ventana: %s" % " ".join("%s%s" % (p, "" if q == "tomas" else " " + q) for p, q in ventana))
    n.seg = time.time() - t
    return n


def cortado(l, sale, ref, sin_letra):
    """Se corta en cuanto acaba un tramo y se vuelve a pedir: lo que ya estaba hecho no se repite."""
    import glob
    import motor_propio as mp
    import rutas
    n, sitio = Notas(), os.path.join(rutas.DATOS, "editor_propio", "tramos")
    shutil.rmtree(sitio, ignore_errors=True)
    mp._COD.update(n="libx265", args=None)

    def hechos():
        return {f: os.path.getmtime(f) for f in glob.glob(os.path.join(sitio, "*", "??????_??????.mp4"))}
    t = time.time()
    os.environ["TRAILER_GUARDAR_TRAMOS"] = "1"
    os.environ["TRAILER_TRAMOS_A_LA_VEZ"] = "1"          # (28-dic: pocos a la vez y un trozo de cuatro: en un equipo ocupado acababan todos juntos y no quedaba nada que seguir)
    try:
        try:
            mp.hacer(l, sale, cancelado=lambda: bool(hechos()))
            n.ver(False, "no se dejó cortar")
        except mp.Cortado:
            pass
        antes = hechos()
        n.ver(not os.path.isfile(sale), "a medias no deja ningún video")
        mp.hacer(l, sale)
        luego = hechos()
        n.ver(bool(antes) and len(luego) > len(antes) and all(luego.get(f) == x for f, x in antes.items()),
              "sigue donde iba (%d de %d tramos ya estaban)" % (len(antes), len(luego)))
        e = l["entrega"]
        imagen(sale, ref, n, e["hasta"] - e["desde"], e["desde"], sin_letra)
    except Exception as ex:
        n.ver(False, "%s: %s" % (type(ex).__name__, str(ex)[:160]))
    os.environ.pop("TRAILER_GUARDAR_TRAMOS", None)
    os.environ.pop("TRAILER_TRAMOS_A_LA_VEZ", None)
    shutil.rmtree(sitio, ignore_errors=True)
    mp._COD.update(n=None, args=None)
    n.seg = time.time() - t
    return n


def diez_bits(sal):
    """Una toma de 10 bits (las tomas firmes, el HDR de un celular) recortada en cuatro sitios seguidos, pares e impares: los cuatro con sus
    colores. (28-dic: en los impares la imagen salía morada y verde, y solo donde no hay una NVIDIA que la lea.)"""
    import cv2
    import motor_propio as mp
    n, toma, quieta, t = Notas(), os.path.join(sal, "diez bits.mov"), os.path.join(sal, "diez bits.png"), time.time()
    im = dibujo(1, 3840, 2160)
    cv2.imencode(".png", im)[1].tofile(quieta)
    ff("-loop", "1", "-framerate", "24", "-i", quieta, "-frames:v", "30", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p10le",
       "-c:v", "libx265", "-preset", "ultrafast", "-crf", "14", "-x265-params", "log-level=error", "-tag:v", "hvc1", "-colorspace", "bt709",
       "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", toma)
    cs = [{"id": "z%d" % k, "pista": 1, "desde": k * 24, "dura": 24, "tipo": "video", "ruta": toma, "en_s": 0.0, "fps_fuente": 24.0, "ruido": 2,
           "zoom": 2.0, "x": float(k)} for k in range(4)]       # (al doble de tamaño: cada píxel que se corre es uno de la toma)
    l = {"v": 1, "nombre": "PRUEBA - DIEZ BITS", "evento": "PRUEBA", "fps": 24.0, "ancho": W, "alto": H, "cuadros": 96, "clips": cs, "textos": [],
         "transiciones": [], "audio": [], "marcas": []}
    mp._COD.update(n=None, args=None, visto=set(), fallos=0)
    os.environ["TRAILER_CODIFICADOR"] = "libx265"        # (que también la lea el procesador)
    try:
        mp.hacer(l, os.path.join(sal, "diez bits sale.mov"))
        debe = cv2.resize(im[540:1620, 960:2880], (VW, VH), interpolation=cv2.INTER_AREA)
        va = [distancia(debe, x)[0] for x in cuadros_de(os.path.join(sal, "diez bits sale.mov"))[12::24]]
        n.ver(len(va) == 4 and max(va) < 4.0, "los cuatro recortes con sus colores (el que más, %.1f de 255)" % max(va or [255.0]))
    except Exception as ex:
        n.ver(False, "%s: %s" % (type(ex).__name__, str(ex)[:160]))
    os.environ.pop("TRAILER_CODIFICADOR", None)
    mp._COD.update(n=None, args=None, visto=set(), fallos=0)
    n.seg = time.time() - t
    return n


# ------------------------------------------------------------------ cada camino
def hay(codec):
    """(¿codifica aquí?, por qué no). Que este equipo no lo tenga no es un fallo; que ffmpeg no entienda lo que se le pide, sí."""
    import motor_propio as mp
    mp._COD.update(n=None, args=None, visto=set(), fallos=0)
    os.environ["TRAILER_CODIFICADOR"] = codec
    try:
        if mp.codificador() == codec:
            return True, ""
    finally:
        os.environ.pop("TRAILER_CODIFICADOR", None)
    if sys.platform == "darwin":                     # (preguntárselo otra vez a mano podría no volver)
        return False, "la tarjeta de este equipo no contesta"
    if codec not in subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout:
        return False, "este ffmpeg no lo trae"
    mp._COD["args"] = None
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=1280x720:r=24", "-frames:v", "3", "-pix_fmt", "nv12"]
                       + mp._args_cod(codec, 24) + ["-f", "null", "-"], capture_output=True, text=True).stderr
    for malo in ("Unrecognized option", "Option not found", "Error setting option", "Undefined constant", "Unable to parse", "not found for"):
        if malo in r:
            return None, "MAL PEDIDO: " + r.strip().splitlines()[0][:150]
    return False, "este equipo no lo tiene"


def camino(codec, l, sale, ref, sin_letra):
    import motor_propio as mp
    n, dicho, t = Notas(), [], time.time()
    n.im = None
    mp._COD.update(n=None, args=None, visto=set(), fallos=0)
    os.environ["TRAILER_CODIFICADOR"] = codec
    try:
        mp.hacer(l, sale, log=dicho.append)
        n.seg = time.time() - t
        n.dice.append("%.1f veces más rápido que verlo" % (CUADROS / FPS / n.seg))
        avisos = [x for x in dicho if x.startswith("Aviso")]
        n.ver(not avisos, "sin tropiezos" if not avisos else avisos[0][:200])
        n.im = imagen(sale, ref, n, sin_letra=sin_letra)
        sonido(sale, n)
    except Exception as ex:
        n.seg = time.time() - t
        n.ver(False, "no salió el video: %s: %s" % (type(ex).__name__, str(ex)[:200]))
    finally:
        os.environ.pop("TRAILER_CODIFICADOR", None)
    return n


def mini(sal, solo=(), exige=(), rehacer=False, veces=1):
    import cv2
    import numpy
    import motor_propio as mp
    import textos_propios
    mp.TRAMO_S = 3.0                                 # (en trozos cortos, para que 15 s sean varios que unir)
    todos = ["apple"] if sys.platform == "darwin" else ["nvidia", "amd", "intel"]
    quiere = [q for q in todos + ["procesador", "fallos"] if not solo or q in solo] if not rehacer else ["procesador"]
    v = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0].split(" ")
    di("%s" % shutil.which("ffmpeg"))
    di("ffmpeg %s · OpenCV %s · numpy %s · Python %s · %s · %s hilos" % (v[2] if len(v) > 2 else "?", cv2.__version__, numpy.__version__,
                                                                    sys.version.split()[0], sys.platform, os.cpu_count()))
    sin_letra = not os.path.basename(textos_propios.archivo_fuente("FogtwoNo5")).startswith("Fogtwo")
    if sin_letra:
        di("AVISO: aquí no está la letra FogtwoNo5: los títulos van en otra y esos cuadros no se comparan")
    m = material(os.path.join(sal, "material"))
    l = linea(m)
    with open(os.path.join(sal, "linea.json"), "w", encoding="utf-8") as f:
        json.dump(l, f, ensure_ascii=False, indent=1)
    di("material hecho")
    ref = None if rehacer else leer_referencia()
    if ref is None and not rehacer:
        di("AVISO: falta la imagen de referencia (%s)" % os.path.basename(REFERENCIA))
    malos, filas, res, tienen = [], [list(ref)] if ref else [], {}, []

    def cuenta(nombre, n):
        di("%s  %s · %.0f s · %s" % ("BIEN" if not n.mal else "MAL ", nombre, n.seg, " · ".join(n.mal or n.dice)))
        res[nombre] = {"bien": not n.mal, "segundos": round(n.seg, 1), "mal": n.mal, "dice": n.dice}
        if n.mal:
            malos.append("%s: %s" % (nombre, "; ".join(n.mal)))
    for q in [q for q in quiere if q != "fallos"]:
        codec, nombre = CAMINOS[q]
        atento(nombre)
        si, porque = (True, "") if codec == "libx265" else hay(codec)
        if si is not True:
            di("--    %s: %s" % (nombre, porque))
            res[nombre] = {"bien": None if si is False else False, "mal": [porque] if si is None else [], "dice": [porque]}
            if si is None or q in exige:
                malos.append("%s: %s" % (nombre, porque))
            continue
        tienen += [codec] if codec != "libx265" else []
        n = camino(codec, l, os.path.join(sal, "video %s.mov" % q), ref, sin_letra)
        cuenta(nombre, n)
        if n.im is not None and len(n.im) == CUADROS:
            filas.append([n.im[k] for k in MIRA])
    if "procesador" in quiere and not rehacer:
        cuenta("Una toma de 10 bits recortada", diez_bits(sal))
    if "fallos" in quiere:
        trozo = pedazo(l, 196, 296)
        for vez in range(1, veces):                      # (las de más: solo la que se cae, cada una un poco antes o después)
            que = "Si la tarjeta se cae a la mitad, vez %d" % vez
            atento(que)
            cuenta(que, con_fallo("cae", trozo, os.path.join(sal, "fallo cae %d.mov" % vez), tienen[0] if tienen else "", ref, sin_letra, 0.1 + 0.07 * (vez % 12)))
        for como, que in (("cae", "Si la tarjeta se cae a la mitad"), ("traba", "Si se queda trabada"), ("mal", "Si saca mal la imagen")):
            atento(que)
            cuenta(que, con_fallo(como, trozo, os.path.join(sal, "fallo %s.mov" % como), tienen[0] if tienen else "", ref, sin_letra))
        atento("cortado")
        cuenta("Si se corta y se vuelve a pedir", cortado(pedazo(l, 100, 340), os.path.join(sal, "cortado.mov"), ref, sin_letra))
    if rehacer and filas and not malos:
        hoja([filas[0][i:i + COL] for i in range(0, len(MIRA), COL)]).tofile(REFERENCIA)
        di("referencia nueva: %s (míralo antes de darla por buena)" % REFERENCIA)
    elif len(filas) > 1:                             # arriba la referencia; debajo, cada camino
        hoja([f[i:i + COL] for i in range(0, len(MIRA), COL) for f in filas]).tofile(os.path.join(sal, "hoja.jpg"))
    with open(os.path.join(sal, "resultado.json"), "w", encoding="utf-8") as f:
        json.dump({"bien": not malos, "segundos": round(time.time() - T0), "equipo": sys.platform, "caminos": res}, f, ensure_ascii=False, indent=1)
    faulthandler.cancel_dump_traceback_later()
    atento.parar.set()
    di("TODO BIEN" if not malos else "MAL:\n        " + "\n        ".join(malos))
    return 1 if malos else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    A = sys.argv[1:]
    if "--mini" not in A:
        print(__doc__)
        sys.exit(2)

    def lista(k):
        return [x.strip().lower() for x in A[A.index(k) + 1].split(",")] if k in A else []
    ZONA = os.path.abspath(A[A.index("--salida") + 1]) if "--salida" in A else tempfile.mkdtemp(prefix="motor_propio_")
    os.makedirs(ZONA, exist_ok=True)
    os.environ.update(TRAILER_CASA=ZONA, TRAILER_DATOS=os.path.join(ZONA, "datos"), TRAILER_EDITOR="propio", TRAILER_SIN_DAVINCI="1",
                      TRAILER_LIBERAR="0", TRAILER_AVISOS="0", TRAILER_PRIORIDAD="0", TRAILER_IA_DESCARGA="0", TRAILER_NO_ESCRIBIR_MATERIAL="1")
    for _k in ("TRAILER_CODIFICADOR", "TRAILER_LEE", "TRAILER_DIRECTO", "TRAILER_TRAMOS_A_LA_VEZ", "TRAILER_GUARDAR_TRAMOS"):
        os.environ.pop(_k, None)
    sys.path[:0] = [AQUI, os.path.join(PROG, "nucleo")]
    import rutas  # noqa: E402  (pone las demás carpetas en sys.path)
    if "--ffmpeg" in A:                              # (después de rutas, que pone delante el suyo)
        os.environ["PATH"] = os.path.abspath(A[A.index("--ffmpeg") + 1]) + os.pathsep + os.environ.get("PATH", "")
    if os.path.normcase(os.path.abspath(rutas.DATOS)) != os.path.normcase(os.path.join(ZONA, "datos")):
        sys.exit("No empiezo: iba a escribir en los datos del programa (%s)" % rutas.DATOS)
    try:
        salio = mini(ZONA, lista("--solo"), lista("--exige"), "--referencia" in A, int((lista("--veces") or ["1"])[0]))
    finally:
        if "--salida" not in A:
            shutil.rmtree(ZONA, ignore_errors=True)
    sys.exit(salio)

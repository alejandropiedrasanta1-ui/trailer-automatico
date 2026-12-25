# -*- coding: utf-8 -*-
"""
estabilizar.py - (16-nov) Estabilizador propio: quita el temblor, conserva los paneos y acerca lo MINIMO.

La persona (2026-11-16): «hay tomas que no apuntan a nada, tal vez el error es al estabilizarlo, que se arruina la toma
ya que esta muy movida»; y luego, con un script de Fusion de otro autor («Stabilize Tracker Transform»): «mira esta
opcion para estabilizar en Fusion… ¿sirve, o mejor crea algo mejor tu?». Ese script es manual (en cada toma hay que
poner el tracker o dibujar una forma) y su licencia no deja incluirlo en otro programa; este hace lo mismo SOLO, en
cada plano del armado:

1. MIDE el movimiento cuadro a cuadro del tramo que usa el plano (y medio segundo antes y despues): la imagen chica
   en gris (ffmpeg), partida en 12 tejas; en cada teja, correlacion de fase (FFT) -> cuanto se movio; con las 12 se
   ajusta un movimiento de camara (desplazamiento + giro) y se descartan las tejas que no concuerdan (la gente que
   baila o cruza no arrastra la medida).
2. SEPARA el temblor del movimiento que la camara queria hacer: el camino de la camara se suaviza (gaussiana de
   ~1 s; un paneo parejo pasa entero y uno brusco queda suave) y la correccion es «camino suave - camino real».
3. ZOOM MINIMO: el acercamiento justo para que la correccion no deje ver bordes. Si pasa de ZOOM_MAX, se suaviza menos
   (se sigue mas a la camara) y, si aun asi no alcanza, se corrige solo una parte. Nunca deforma la imagen (solo
   mueve, gira y acerca: sin perspectiva).
4. Se APLICA en DaVinci como un Transform de Fusion («ESTABILIZADOR») en el clip, con un keyframe por cuadro: se ve,
   se puede retocar o apagar en la pagina Fusion, y no crea archivos nuevos.

calcular(ruta, ini, dur, ...) -> {"t0", "fps", "cx", "cy", "ang", "zoom", "antes", "despues"} o None
aplicar(item, corr, fps_linea, ini, vel) -> True si quedo puesto
"""
import os
import json
import math
import subprocess
import threading

import numpy as np

import rutas

ANCHO = 384                   # px de ancho de la imagen con que se mide (alto proporcional)
TEJAS = (4, 3)                # columnas x filas de tejas para la correlacion de fase
PICO_MIN = 0.06               # una teja sin un pico claro (pared lisa, cielo) no vota
MARGEN_S = 0.5                # se mide un poco antes y despues del plano: el suavizado no se tuerce en los bordes
# (19-nov, la persona: «pule más la estabilidad») primero 1,6 s (casi de tripode); si el zoom no alcanza, mas suelto
SUAVES_S = (1.6, 1.0, 0.6, 0.35)   # suavizado (s) que se prueba, de mas firme a mas suelto, hasta que el zoom alcance
ZOOM_MAX = 1.08               # nunca se acerca mas que esto en tomas HD (se notaria)
ZOOM_MAX_4K = 1.18            # (19-nov) en tomas de 4K o mas la linea es HD: sobra resolucion, acercar 18 % no se nota
ANCHO_4K = 3000               # px del lado mayor desde el que una toma cuenta como 4K
GIRO_MAX = 3.0                # grados de giro que se corrigen como mucho
# (15-dic, mejora 1496, la persona: «no estabiliza bien, sale todo gelatinoso, tambalea») «gel» de cada plano = lo que
# el estabilizador NO puede quitar: la mediana de lo que los puntos del fondo se apartan del movimiento rígido (mover,
# girar, acercar) de un cuadro al siguiente, en px de la imagen chica por cuadro, por el zoom del plano. Es la
# gelatina del obturador (la FX30 en 4K lee la imagen en ~0,45 de cuadro: MEDIDO, cizalla contra cambio de velocidad en
# 1.329 pares de 14 tramos de la boda 5-dic, 0,50 en x y 0,39 en y), lo que vibra dentro del cuadro y el paralaje. Un
# afín (con cizalla) solo quita ~10 % de eso: no se arregla con el Transform. MEDIDO en 16 planos de 5-dic (FX30 4K):
# gel ~ 0,08 + 0,22 x antes (r 0,75) y, ya estabilizado, es ~66 veces lo rígido que queda («despues»): lo único que se
# ve moverse es la gelatina; estabilizar menos NO la baja (está en la toma: con y sin corrección da lo mismo), solo le
# devuelve el temblor. En el teléfono del 14-nov: 0,13 + 0,13 x antes. ~6 % de los planos pasan de GEL_AVISO.
# Solo se mide y se guarda (estabilizar.json): el armado puede preferir los tramos con poca (ver mapa id=armado).
GEL_AVISO = 0.25              # px/cuadro de la imagen chica (~1,25 px en la línea HD): desde aquí la gelatina se nota


def apagado():
    """(21-dic, mejora 2503; la persona: «en ninguna plantilla estabilices las tomas, ya que haces cosas raras como zoom
    extremo o efecto gelatina») True = ninguna toma se estabiliza (ni se mide para eso): ni en las plantillas
    (armar_ref) ni en los videos del programa (build_trailers.estabilizar). TRAILER_ESTABILIZAR=1 lo vuelve a poner."""
    if os.environ.get("TRAILER_ESTABILIZAR", "").strip() == "1":
        return False
    try:
        import mejoras
        return mejoras.activa(2503)
    except Exception:
        return True


def _con_gelatina():
    try:
        import mejoras
        return mejoras.activa(1496)
    except Exception:
        return True


# (15-dic, mejora 1497; la revisión del 15 min de 5-dic: «082 en 13:00,8 ×7,3 y 084 en 12:21,7 ×4,8: el encuadre salta
# y cambia de zoom en la fiesta llena de gente y luces») MEDIDO: esos dos NO empeoraban: su fondo quedó -71 % y -73 %
# (flujo denso DIS en las bandas del borde, render contra toma). Engañó medir el render con los puntos: en 082 un cambio
# de luz (UN par dio 86 px y 42°; sin él, -65 %) y en 084 el desenfoque de la transición del final y la mujer en primer
# plano. Los que SÍ empeoraban el fondo (7 de 101 en ese render) eran bailes llenos de gente, sin fondo a la vista.
# GUARDIÁN: se simula la corrección sobre los cuadros chicos y se mide el temblor del fondo con OTRO método que los
# puntos (DIS en las bandas de arriba, izquierda y derecha, donde hay textura; la mediana de las tres): si no baja
# GUARDA_MIN, se prueba a media fuerza; si tampoco, ese plano no se estabiliza (y no se acerca). En 27 planos de 5-dic
# quitó 3 (079@674, 089@733, 092@790: fondo igual o peor con zoom de 1,16-1,18), dejó 082@722 a media fuerza (bajaba
# solo 14 %) y los otros 23 idénticos; en 13 del teléfono de 14-nov (todos mejoran) no tocó ninguno. Cuesta ~0,2 s
# por plano con el procesador (1,19x el cálculo con la lectura incluida). (Probado y NO puesto: un RANSAC propio que pesa las
# zonas y los bordes del cuadro: la mediana solo bajó 5 % y empeoró 3 de 28.)
GUARDA_MIN = 0.15             # lo que tiene que bajar el temblor del fondo para estabilizar con toda la fuerza
GUARDA_PISO = 0.06            # px de la imagen chica: con menos temblor de fondo no se juzga (es ruido de la medida)
GUARDA_CUADROS = 90           # cuadros del centro del plano que mira el guardián (~3 s; con 60 la medida es más ruidosa)
_DIS = threading.local()      # (16-dic) un DIS por hilo: compartido entre los 8 hilos de armar_ref._medir_temblor
                              # corrompía la memoria (Python se cerró con 0xC0000374 en la prueba de DaVinci)


def _con_guardian():
    try:
        import mejoras
        return mejoras.activa(1497)
    except Exception:
        return True


def _mover(cuadros, cx, cy, ca, z):
    """La corrección (cx, cy en px de la imagen chica, ca en radianes, z) sobre los cuadros, como el Transform."""
    import cv2
    n, h, w = cuadros.shape
    c = np.array([(w - 1) / 2.0, (h - 1) / 2.0])
    out = np.empty_like(cuadros)
    for k in range(n):
        co, si = math.cos(ca[k]) * z, math.sin(ca[k]) * z
        R = np.array([[co, -si], [si, co]])
        t = c + np.array([cx[k], cy[k]]) - R @ c
        out[k] = cv2.warpAffine(cuadros[k], np.hstack([R, t[:, None]]), (w, h), flags=cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_REPLICATE)
    return out


def _temblor_fondo(cuadros, fps):
    """Temblor del FONDO con flujo denso (DIS, no los puntos): en las bandas de arriba, izquierda y derecha, la mediana
    del flujo donde hay textura; la mediana de las tres bandas (una con gente no manda)."""
    import cv2
    n, h, w = cuadros.shape
    dis = getattr(_DIS, "d", None)
    if dis is None:
        dis = _DIS.d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
    zonas = ((slice(0, h // 4), slice(0, w)), (slice(0, h), slice(0, w // 8)), (slice(0, h), slice(w - w // 8, w)))
    mov = np.zeros((len(zonas), max(0, n - 1), 3))
    for k in range(1, n):
        f = dis.calc(cuadros[k - 1], cuadros[k], None)
        g = np.abs(cv2.Sobel(cuadros[k - 1], cv2.CV_16S, 1, 0)).astype(np.int32) + \
            np.abs(cv2.Sobel(cuadros[k - 1], cv2.CV_16S, 0, 1))
        for i, (sy, sx) in enumerate(zonas):
            gg = g[sy, sx].ravel()
            q = int(len(gg) * 0.7)
            m = gg > np.partition(gg, q)[q]
            if m.any():
                mov[i, k - 1, :2] = np.median(f[sy, sx].reshape(-1, 2)[m], axis=0)
    return float(np.median([temblor(m, fps) for m in mov]))


def _guardian(tramo, cx, cy, ca, z, fps):
    """(fuerza que queda: 1, 0,5 o 0; temblor del fondo antes; después)."""
    try:
        if len(tramo) > GUARDA_CUADROS:      # basta el centro del plano: el costo no crece con los planos largos
            i = (len(tramo) - GUARDA_CUADROS) // 2
            tramo, cx, cy, ca = (x[i:i + GUARDA_CUADROS] for x in (tramo, cx, cy, ca))
        h, w = tramo.shape[1:]
        a = _temblor_fondo(tramo, fps)
        d = _temblor_fondo(_mover(tramo, cx, cy, ca, z), fps)
        if a < GUARDA_PISO or d <= a * (1 - GUARDA_MIN):
            return 1.0, a, d
        z2 = max(1.0, zoom_para(cx * 0.5, cy * 0.5, ca * 0.5, w, h))
        d2 = _temblor_fondo(_mover(tramo, cx * 0.5, cy * 0.5, ca * 0.5, z2), fps)
        if d2 <= a * (1 - GUARDA_MIN / 2):
            return 0.5, a, d2
        return 0.0, a, min(d, d2)
    except Exception:                    # sin OpenCV o algo raro: se deja como estaba
        return 1.0, 0.0, 0.0


_GPU = {"sirve": True, "fallos": 0}


# (16-dic, mejora 1498) EL MISMO RITMO en _info y leer(): ffmpeg entrega los cuadros (rawvideo) al r_frame_rate de la
# toma, duplicando donde el teléfono no grabó un cuadro, y aquí se contaban al avg_frame_rate. En las cámaras son iguales
# (5-dic: 97 de 97 tomas), pero en 64 de 87 tomas del teléfono de 14-nov no (066: llegan a 30 y se contaban a 27,16):
# índice y segundo no casaban, la corrección se estiraba hasta un 10 % y caía corrida (MEDIDO: releer el mismo tramo
# desde t0 daba otros cuadros). Ahora fps = r_frame_rate (el de los cuadros que de verdad llegan; si es raro, el
# promedio, y entonces leer() se lo pide a ffmpeg con «-r»). Lo guardado con el ritmo viejo NO se vuelve a medir:
# calcular() le corrige t0 y fps (_ritmo_guardado).
_INFO = {}


def _con_ritmo():
    try:
        import mejoras
        return mejoras.activa(1498)
    except Exception:
        return True


def _fraccion(txt):
    try:
        a, _, b = (txt or "").partition("/")
        v = float(a) / float(b or 1)
        return v if v > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def _sonda(ruta):
    """{"avg", "r", "r_txt", "r_bueno", "w", "h"} de la toma con UN ffprobe por archivo (guardado en _INFO)."""
    if ruta in _INFO:
        return _INFO[ruta]
    d = {}
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height,avg_frame_rate,r_frame_rate:stream_side_data=rotation", "-of",
                            "default=nw=1", ruta], capture_output=True, text=True, errors="replace", timeout=30,
                           creationflags=rutas.SIN_VENTANA)
        for linea in r.stdout.splitlines():
            k, _, v = linea.partition("=")
            d.setdefault(k.strip(), v.strip())
    except Exception:
        pass
    avg = _fraccion(d.get("avg_frame_rate") or "30/1") or 30.0
    rr = _fraccion(d.get("r_frame_rate"))
    try:
        w, h = int(d["width"]), int(d["height"])
        if abs(int(float(d.get("rotation", 0) or 0))) % 180 == 90:
            w, h = h, w
    except (KeyError, ValueError):
        w = h = 0
    s = {"avg": avg, "r": rr or avg, "r_txt": d.get("r_frame_rate") or "",
         "r_bueno": bool(rr and 5.0 <= rr <= 240.0 and 0.5 <= rr / avg <= 2.0), "w": w, "h": h}
    if w and h:                       # un fallo pasajero (disco dormido) no queda guardado
        _INFO[ruta] = s
    return s


def _ritmo(ruta):
    """(fps con que se cuentan los cuadros, lo que hay que pedirle a ffmpeg con «-r» o None)."""
    s = _sonda(ruta)
    if not _con_ritmo() or abs(s["avg"] - s["r"]) < 0.01:
        return s["avg"], None             # la cámara (o la mejora apagada): como siempre
    if s["r_bueno"]:
        return s["r"], ["-r", s["r_txt"]]
    return s["avg"], ["-r", "%.6f" % s["avg"]]


def _info(ruta):
    """(1.8.0, auditoria) fps, ancho y alto (ya girados) de la toma con UN ffprobe por archivo: antes eran 3 por plano
    (122 ms cada uno, ~0,37 s de los ~0,61 s que tarda estabilizar un plano). (mejora 1498) fps = el de los cuadros
    que entrega leer()."""
    s = _sonda(ruta)
    return _ritmo(ruta)[0], s["w"], s["h"]


def _ritmo_guardado(c, ruta, ini):
    """(mejora 1498) Lo guardado antes con el ritmo viejo en una toma de ritmo variable: el valor k de su lista es el
    del cuadro que llegó en el segundo a + k / r_frame_rate, no a + k / promedio. Se corrige SIN leer el video: el
    mismo primer cuadro (k0), su segundo y el fps de verdad. Lo que el promedio dejó corto al final (~avg/r del plano)
    queda con el último valor (_valor)."""
    if not (c and _con_ritmo()):
        return c
    s = _sonda(ruta)
    if not s["r_bueno"] or abs(s["avg"] - s["r"]) < 0.01 or abs(float(c.get("fps", 0)) - s["avg"]) > 1e-3:
        return c                           # cámara, o ya medido con el ritmo de verdad
    k0 = int(round(min(max(float(ini), 0.0), MARGEN_S) * c["fps"]))
    a = c["t0"] - k0 / c["fps"]
    return dict(c, t0=a + k0 / s["r"], fps=s["r"])


def leer(ruta, ini, dur, ancho=ANCHO):
    """Los cuadros del tramo, en gris y chicos: (array n x alto x ancho uint8, fps) o (None, fps)."""
    fps, pedir = _ritmo(ruta)
    if not (5.0 <= fps <= 240.0):
        fps = 30.0
    # (18-nov, la persona: «mejora el proceso en paralelo con GPU al 100») leer el tramo era lo mas lento del armado
    # (0,70 s por plano decodificando 4K con el procesador); con la tarjeta de video, 0,33 s. Si la GPU no puede con
    # ese archivo (o no hay), sale vacio y se lee con el procesador como antes.
    # (19-nov) el alto se fija aqui: con «-2» ffmpeg redondeaba distinto (682 contra 684 en los 4K girados) y
    # ninguna toma vertical se media
    alto = _alto(ruta, ancho)
    if not alto:
        return None, fps
    datos = b""
    import rendimiento
    with rendimiento.decodificar(ruta) as tarjeta:   # (7-dic) la FX30 (4:2:2) con NVDEC: con «auto», el procesador
        for gpu in ((tarjeta,) if _GPU["sirve"] else ()) + ([],):
            try:
                r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error"] + gpu + [
                                    "-ss", "%.3f" % max(0.0, ini), "-t", "%.3f" % dur, "-i", ruta, "-an"] + (pedir or []) + [
                                    "-vf", "scale=%d:%d,format=gray" % (ancho, alto), "-f", "rawvideo", "-pix_fmt",
                                    "gray", "-"],
                                   capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA)
                datos = r.stdout
            except Exception:
                datos = b""
            if datos:
                break
            if gpu:
                _GPU["fallos"] += 1
                if _GPU["fallos"] >= 3:          # esta PC no decodifica con la tarjeta: no se insiste
                    _GPU["sirve"] = False
    if not datos:
        return None, fps
    if len(datos) % (ancho * alto):
        return None, fps
    n = len(datos) // (ancho * alto)
    return np.frombuffer(datos, np.uint8).reshape(n, alto, ancho), fps


def _alto(ruta, ancho):
    _, w, h = _info(ruta)
    if not (w and h):
        return None
    alto = int(round(ancho * h / float(w)))
    return alto + (alto % 2)


def _ventana(h, w):
    return np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)


def _subpixel(r, py, px):
    """Pico con decimales (parabola en cada eje)."""
    h, w = r.shape

    def eje(m, c, p):
        d = m - 2.0 * c + p
        return 0.0 if abs(d) < 1e-9 else 0.5 * (m - p) / d
    dy = eje(r[(py - 1) % h, px], r[py, px], r[(py + 1) % h, px])
    dx = eje(r[py, (px - 1) % w], r[py, px], r[py, (px + 1) % w])
    return py + dy, px + dx


def _corr_fase(fa, fb, forma):
    """Cuanto se movio el contenido de la teja b respecto de la a: (dx, dy, pico)."""
    R = fb * np.conj(fa)
    R /= np.abs(R) + 1e-9
    r = np.fft.irfft2(R, s=forma)
    k = int(np.argmax(r))
    py, px = divmod(k, forma[1])
    pico = float(r[py, px])
    y, x = _subpixel(r, py, px)
    if y > forma[0] / 2.0:
        y -= forma[0]
    if x > forma[1] / 2.0:
        x -= forma[1]
    return x, y, pico


def _tejas(h, w):
    """[(y0, y1, x0, x1, cy, cx)] de cada teja (centro relativo al centro de la imagen)."""
    cols, filas = TEJAS
    th, tw = h // filas, w // cols
    out = []
    for i in range(filas):
        for j in range(cols):
            y0, x0 = i * th, j * tw
            out.append((y0, y0 + th, x0, x0 + tw, y0 + th / 2.0 - h / 2.0, x0 + tw / 2.0 - w / 2.0))
    return out


def _ajustar(c, u, peso):
    """Movimiento de camara (tx, ty, giro en radianes) que mejor explica los desplazamientos u de las tejas con centro
    c (minimos cuadrados con pesos; giro pequeno: u = t + giro x (-y, x)). Quita las tejas que no concuerdan."""
    usar = peso > 0
    sol = (0.0, 0.0, 0.0)
    for _ in range(3):
        if usar.sum() < 4:
            return None
        cy, cx = c[usar, 0], c[usar, 1]
        n = len(cx)
        A = np.zeros((2 * n, 3))
        b = np.zeros(2 * n)
        A[:n, 0], A[:n, 2], b[:n] = 1.0, -cy, u[usar, 0]
        A[n:, 1], A[n:, 2], b[n:] = 1.0, cx, u[usar, 1]
        W = np.sqrt(np.concatenate([peso[usar], peso[usar]]))
        x, *_ = np.linalg.lstsq(A * W[:, None], b * W, rcond=None)
        sol = (float(x[0]), float(x[1]), float(x[2]))
        pred = np.stack([sol[0] - sol[2] * c[:, 0], sol[1] + sol[2] * c[:, 1]], axis=1)
        res = np.hypot(*(u - pred).T)
        lim = max(0.75, 2.5 * float(np.median(res[usar])))
        nuevo = usar & (res <= lim)
        if nuevo.sum() == usar.sum():
            break
        usar = nuevo
    return sol


def _puntos(cuadros, resid=None):
    """(19-nov, la persona: «busca IAs para estabilizar las tomas movidas, mejora ese flujo») El movimiento siguiendo
    puntos (OpenCV: esquinas + Lucas-Kanade + RANSAC, lo que usan vidstab y Gyroflow sin giroscopio): la gente que se
    mueve queda fuera del ajuste. Medido en las 14 tomas mas movidas de la boda, con jueces independientes (flujo
    denso DIS y el propio LK): quita 44 % / 94 % del temblor contra 40 % / 33 % de las tejas por fase, y mide en 5,1 s
    contra 6,6 s. Devuelve (movimiento, [pares que no se pudieron medir]) o None sin OpenCV."""
    try:
        import cv2
    except Exception:
        return None
    n = len(cuadros)
    out = np.zeros((max(0, n - 1), 3))
    fallan = []
    p0 = None
    for k in range(1, n):
        a, b = cuadros[k - 1], cuadros[k]
        if p0 is None or len(p0) < PUNTOS_MIN * 2:
            p0 = cv2.goodFeaturesToTrack(a, 300, 0.01, 8)
        if p0 is None or len(p0) < PUNTOS_MIN:
            fallan.append(k - 1)
            p0 = None
            continue
        p1, st, _e = cv2.calcOpticalFlowPyrLK(a, b, p0, None, winSize=(21, 21), maxLevel=3)
        ok = st.ravel() == 1
        M = None
        if ok.sum() >= PUNTOS_MIN:
            M, dentro = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.5)
        if M is None:
            fallan.append(k - 1)
            p0 = None
            continue
        # (1.9.28, MEDIDO con temblor conocido sobre 7 tomas firmes de la boda) el desplazamiento de M es desde la
        # ESQUINA (0, 0); las tejas (_ajustar) y el Transform de Fusion giran desde el CENTRO. Asi, en las tomas que se
        # ladean, cada grado metia ~4 px (de 384) de vaiven falso: error 1,45 px/cuadro contra 0,24 al pasarlo al centro
        # (= lo que mide RAFT, la IA de flujo optico, que no mejoro a los puntos y tarda 2-3 s por cuadro sin GPU)
        cy0, cx0 = (a.shape[0] - 1) / 2.0, (a.shape[1] - 1) / 2.0
        tx = M[0, 0] * cx0 + M[0, 1] * cy0 + M[0, 2] - cx0
        ty = M[1, 0] * cx0 + M[1, 1] * cy0 + M[1, 2] - cy0
        out[k - 1] = (tx, ty, math.atan2(M[1, 0], M[0, 0]))
        if resid is not None and dentro is not None and (dentro.ravel() == 1).any():   # (mejora 1496) la gelatina
            d = dentro.ravel() == 1
            q0, q1 = p0[ok].reshape(-1, 2)[d], p1[ok].reshape(-1, 2)[d]
            resid[k - 1] = float(np.median(np.hypot(*(q1 - (q0 @ M[:, :2].T + M[:, 2])).T)))
        # los puntos que siguen sirviendo pasan al cuadro siguiente (no se buscan de nuevo cada vez)
        p0 = p1[ok][dentro.ravel() == 1].reshape(-1, 1, 2) if dentro is not None else None
    return out, fallan


PUNTOS_MIN = 12               # puntos seguidos que hacen falta para fiarse del ajuste (si no, las tejas por fase)


def movimiento(cuadros, resid=None):
    """(tx, ty, giro) de cada cuadro respecto del anterior (n-1 filas), en px de la imagen chica y radianes. Siguiendo
    puntos (_puntos); los pares que asi no se pudieron medir, con las tejas por fase (_fase)."""
    r = _puntos(cuadros, resid)
    if r is None:
        out, malos = _fase(cuadros, con_fallos=True)
    else:
        out, fallan = r
        malos = []
        for k in fallan:
            m, f = _fase(cuadros[k:k + 2], con_fallos=True)
            out[k] = m[0]
            if f:
                malos.append(k)
    return _rellenar(out, malos)


def _rellenar(out, malos):
    """(1.8.0, auditoria) Un par que ni los puntos ni la fase pudieron medir valia 0 = «la camara no se movio»: en un
    paneo rapido con desenfoque eso cortaba el camino y la correccion metia un tiron de un cuadro (MEDIDO: paneo de
    6 px/cuadro con un hueco, salto de 8,3 px contra 0,07 sin hueco). Ahora se rellena con lo de los vecinos."""
    if not len(malos) or len(malos) >= len(out):
        return out
    buenos = np.setdiff1d(np.arange(len(out)), malos)
    for c in range(out.shape[1]):
        out[malos, c] = np.interp(malos, buenos, out[buenos, c])
    return out


def _fase(cuadros, con_fallos=False):
    """(tx, ty, giro) de cada cuadro respecto del anterior con correlacion de fase en tejas. Donde no se pudo medir
    (cuadro liso), 0."""
    n, h, w = cuadros.shape
    tejas = _tejas(h, w)
    win = {}
    centros = np.array([[t[4], t[5]] for t in tejas], np.float64)
    prev = None
    out = np.zeros((max(0, n - 1), 3))
    fallos = []
    for k in range(n):
        f = cuadros[k].astype(np.float32)
        ffts = []
        for (y0, y1, x0, x1, _, _) in tejas:
            t = f[y0:y1, x0:x1]
            forma = t.shape
            if forma not in win:
                win[forma] = _ventana(*forma)
            ffts.append((np.fft.rfft2((t - t.mean()) * win[forma]), forma))
        if prev is not None:
            u = np.zeros((len(tejas), 2))
            peso = np.zeros(len(tejas))
            for i, ((fa, forma), (fb, _)) in enumerate(zip(prev, ffts)):
                dx, dy, pico = _corr_fase(fa, fb, forma)
                u[i] = (dx, dy)
                peso[i] = pico if pico >= PICO_MIN else 0.0
            sol = _ajustar(centros, u, peso)
            if sol is not None:
                out[k - 1] = sol
            else:
                fallos.append(k - 1)
        prev = ffts
    return (out, fallos) if con_fallos else out


def _suavizar(x, sigma):
    """Gaussiana con los bordes reflejados en punta (un paneo parejo sigue derecho hasta el final)."""
    n = len(x)
    if n < 3 or sigma <= 0:
        return x.copy()
    r = int(min(n - 1, max(1, round(3 * sigma))))
    izq = 2 * x[0] - x[r:0:-1]
    der = 2 * x[-1] - x[-2:-r - 2:-1]
    ext = np.concatenate([izq, x, der])
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / float(sigma)) ** 2)
    k /= k.sum()
    return np.convolve(ext, k, mode="same")[r:r + n]


def zoom_max(ruta):
    """Lo maximo que se puede acercar esa toma: ZOOM_MAX_4K si es de 4K o mas (la linea es HD), si no ZOOM_MAX."""
    _, w, h = _info(ruta)
    return ZOOM_MAX_4K if max(w, h) >= ANCHO_4K else ZOOM_MAX


def zoom_para(cx, cy, ca, w, h):
    """Acercamiento que hace falta para que, movida (cx, cy px) y girada (ca rad), la imagen siga cubriendo el cuadro."""
    z = 1.0
    for px, py in ((w / 2.0, h / 2.0), (-w / 2.0, h / 2.0), (w / 2.0, -h / 2.0), (-w / 2.0, -h / 2.0)):
        c, s = np.cos(ca), np.sin(ca)
        xs = c * (px - cx) + s * (py - cy)
        ys = -s * (px - cx) + c * (py - cy)
        z = max(z, float(np.max(np.abs(xs))) / (w / 2.0), float(np.max(np.abs(ys))) / (h / 2.0))
    return z


def temblor(mov, fps):
    """Temblor (px por cuadro de la imagen chica) = lo que se mueve de mas sobre el camino suave de ~0,2 s."""
    if len(mov) < 4:
        return 0.0
    x, y = np.cumsum(mov[:, 0]), np.cumsum(mov[:, 1])
    s = max(1.0, 0.2 * fps)
    return float(np.mean(np.hypot(np.diff(x - _suavizar(x, s)), np.diff(y - _suavizar(y, s)))))


VERSION = 5                  # (1.9.28: 5, el desplazamiento de los puntos desde el centro; 19-nov: 4, mas firme y zoom 1,18 en 4K; 3, siguiendo puntos; 2, los girados no se median) sube si cambia la cuenta: lo guardado deja de valer
_guardado = {"datos": None, "sucio": False}
_candado = __import__("threading").Lock()


def _archivo():
    return os.path.join(rutas.ANALISIS, "estabilizar.json")


def _clave(ruta, ini, dur):
    return "%s|%d|%.2f|%.2f" % (os.path.basename(ruta), os.path.getsize(ruta), ini, dur)


def _del_disco():
    try:
        with open(_archivo(), encoding="utf-8") as f:
            j = json.load(f)
        return j.get("planos", {}) if j.get("version") == VERSION else {}
    except Exception:
        return {}


def _fecha_disco():
    try:
        return os.path.getmtime(_archivo())
    except OSError:
        return None


def _leer_guardado():
    """Lo medido. (9-dic, mejora 102) Si OTRO proceso guardó desde la última lectura (el plan de las plantillas, que
    corre a la vez que el armado), lo suyo se junta con lo de aquí: lo de la memoria manda."""
    with _candado:
        fecha = _fecha_disco()
        if _guardado["datos"] is None:
            _guardado["datos"] = _del_disco()
            _guardado["fecha"] = fecha
        elif fecha != _guardado.get("fecha"):
            for k, v in _del_disco().items():
                _guardado["datos"].setdefault(k, v)
            _guardado["fecha"] = fecha
        return _guardado["datos"]


def guardar():
    """Deja en el disco lo medido en este armado (lo llama el armado al terminar de estabilizar)."""
    with _candado:
        if not _guardado["sucio"] or _guardado["datos"] is None:
            return
        try:
            os.makedirs(rutas.ANALISIS, exist_ok=True)
            if _fecha_disco() != _guardado.get("fecha"):       # (9-dic) otro proceso guardó: lo suyo no se pierde
                for k, v in _del_disco().items():
                    _guardado["datos"].setdefault(k, v)
            tmp = "%s.%d.tmp" % (_archivo(), os.getpid())
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"version": VERSION, "planos": _guardado["datos"]}, f, default=rutas.a_json)
            os.replace(tmp, _archivo())
            _guardado["fecha"] = _fecha_disco()
            _guardado["sucio"] = False
        except (OSError, TypeError, ValueError):
            pass


def calcular(ruta, ini, dur, dur_video=None):
    """La correccion de un plano (ver _calcular). (18-nov, la persona: «con el análisis ya deberías saber dónde ir de
    una vez») Lo ya medido de un plano (mismo archivo, mismo tramo) se guarda en datos/analisis/estabilizar.json: al
    volver a armar, o en otra version que usa el mismo plano, no se vuelve a leer el video."""
    try:
        k = _clave(ruta, ini, dur)
    except OSError:
        return _calcular(ruta, ini, dur, dur_video)
    datos = _leer_guardado()
    guardian = _con_guardian()
    # (mejora 1497) lo guardado antes del guardián (sin «fuerza») se usa tal cual: lo analizado no se vuelve a analizar
    # (la persona, «por ley»); el guardián mira solo lo que se mide nuevo
    if k in datos:
        c = datos[k] or None
    else:
        c = _calcular(ruta, ini, dur, dur_video)
        with _candado:
            datos[k] = c or 0
            _guardado["sucio"] = True
    if c and guardian and c.get("fuerza") == 0:
        return None                        # el guardián vio que el fondo no queda más quieto: no se estabiliza
    return _ritmo_guardado(c, ruta, ini)


def _calcular(ruta, ini, dur, dur_video=None):
    """La correccion de un plano: lo que hay que mover, girar y acercar cada cuadro del tramo [ini, ini + dur] de la
    toma. Devuelve {"t0": segundo del primer valor en la toma, "fps", "cx", "cy" (fraccion del ancho / alto, + =
    derecha / abajo), "ang" (grados, + = horario), "zoom", "antes", "despues" (temblor medido)} o None."""
    a = max(0.0, ini - MARGEN_S)
    b = ini + dur + MARGEN_S
    if dur_video:
        b = min(b, dur_video)
    cuadros, fps = leer(ruta, a, b - a)
    if cuadros is None or len(cuadros) < 6:
        return None
    n, h, w = cuadros.shape
    tope = zoom_max(ruta)
    res = np.full(max(0, n - 1), np.nan) if _con_gelatina() else None
    mov = movimiento(cuadros, res)
    X = np.concatenate([[0.0], np.cumsum(mov[:, 0])])
    Y = np.concatenate([[0.0], np.cumsum(mov[:, 1])])
    A = np.concatenate([[0.0], np.cumsum(mov[:, 2])])
    k0 = int(round((ini - a) * fps))
    k1 = min(n, k0 + int(round(dur * fps)) + 1)
    if k1 - k0 < 3:
        return None
    mejor = None
    for sigma_s in SUAVES_S:
        sg = sigma_s * fps
        cx = _suavizar(X, sg) - X
        cy = _suavizar(Y, sg) - Y
        ca = np.clip(_suavizar(A, sg) - A, -math.radians(GIRO_MAX), math.radians(GIRO_MAX))
        tramo = slice(k0, k1)
        z = zoom_para(cx[tramo], cy[tramo], ca[tramo], w, h)
        mejor = (z, cx, cy, ca)
        if z <= tope:
            break
    z, cx, cy, ca = mejor
    if z > tope:                           # ni siguiendo mas a la camara alcanza: se corrige solo una parte
        f = (tope - 1.0) / (z - 1.0)
        cx, cy, ca = cx * f, cy * f, ca * f
        z = tope
    tramo = slice(k0, k1)
    guarda = {}
    if _con_guardian():                    # (mejora 1497) ¿de verdad queda más quieto el fondo?
        f, ga, gd = _guardian(cuadros[tramo], cx[tramo], cy[tramo], ca[tramo], z, fps)
        guarda = {"fuerza": f, "fondo": [round(ga, 3), round(gd, 3)]}
        if f == 0.5:
            cx, cy, ca = cx * f, cy * f, ca * f
            z = max(1.0, zoom_para(cx[tramo], cy[tramo], ca[tramo], w, h))
        # con fuerza 0 se guarda la corrección entera (si se apaga la mejora sirve) y calcular() no la usa
    corr_mov = np.stack([np.diff(X + cx), np.diff(Y + cy), np.diff(A + ca)], axis=1)
    gel = {}
    if res is not None and np.isfinite(res[k0:k1 - 1]).any():
        gel = {"gel": round(float(np.nanmedian(res[k0:k1 - 1])) * float(z), 3)}
    return dict(gel, **guarda, **{"t0": a + k0 / fps, "fps": fps,
            "cx": (cx[tramo] / w).round(5).tolist(), "cy": (cy[tramo] / h).round(5).tolist(),
            "ang": np.degrees(ca[tramo]).round(4).tolist(), "zoom": round(float(z) * 1.003, 4),
            "antes": round(temblor(mov[k0:k1 - 1], fps), 3), "despues": round(temblor(corr_mov[k0:k1 - 1], fps), 3)})


def _valor(corr, t):
    """Correccion (cx, cy, ang) en el segundo t de la toma (interpolada)."""
    i = (t - corr["t0"]) * corr["fps"]
    n = len(corr["cx"])
    i = min(max(i, 0.0), n - 1.0)
    i0 = int(math.floor(i))
    i1 = min(n - 1, i0 + 1)
    f = i - i0
    return tuple(corr[k][i0] * (1 - f) + corr[k][i1] * f for k in ("cx", "cy", "ang"))


def velocidad(item, defecto=1.0):
    """Velocidad real del clip en la linea (0-1). Las tomas de 29,97 fps en una linea de 24 van al 80 %: cada cuadro de
    la linea muestra un cuadro de la toma (visto el 16-nov: GetSpeed() = 80,08 % en todos los planos)."""
    try:
        return float((item.GetSpeed() or {}).get("Percentage", defecto * 100.0)) / 100.0
    except Exception:
        return defecto


def fps_toma(item):
    """(mejora 1499) Cuadros por segundo de la toma segun DaVinci (propiedad FPS del clip del media pool), o None."""
    try:
        mp = item.GetMediaPoolItem()
        v = float(str(mp.GetClipProperty("FPS") or "").split()[0].replace(",", "."))
        return v if 5.0 <= v <= 240.0 else None
    except Exception:
        return None


def paso_comp(item, fps_linea, vel):
    """(mejora 1499) -> (segundos de la toma por cuadro del comp, cuadros del comp que cubre el clip).
    MEDIDO el 16-dic en DaVinci («PRUEBA TROZOS Y TEXTOS»): el comp de Fusion de un clip va en cuadros de la TOMA, no
    de la linea (un trozo de 458 cuadros al 100 % de una toma de 29,97 en una linea de 24: comp 0-570). Al 80 % es lo
    mismo cuadro a cuadro; a velocidad real cada cuadro del comp es 1/29,97 s y hay 1,25 veces mas: con vel / fps de la
    linea la correccion caia en otro cuadro y se acababa al 80 % del clip (el fondo temblaba +150 % en vez de -75 %)."""
    dur = int(item.GetDuration() or 0)
    ft = None
    try:
        import mejoras
        if mejoras.activa(1499):
            ft = fps_toma(item)
    except Exception:
        ft = fps_toma(item)
    if not ft or vel <= 0:
        return vel / float(fps_linea), dur
    return 1.0 / ft, int(round(dur * vel * ft / float(fps_linea)))


def base_comp(f0):
    """(mejora 1499) El cuadro del comp que es el primero del clip: SIEMPRE el 0 (MEDIDO el 16-dic: COMPN_GlobalStart =
    -cuadros de la toma antes del clip). COMPN_RenderStart vale 0 en un comp nuevo, pero tras hacerlo suyo (export e
    import) trae margen: -3, -6, -12; tomarlo por el primero corria la correccion (y la franja 9:16, que va despues
    del estabilizador) esos cuadros antes."""
    try:
        import mejoras
        return 0 if mejoras.activa(1499) else f0
    except Exception:
        return 0


def aplicar(item, corr, fps_linea, ini, vel=None, log=None):
    """Pone la correccion en el clip de la linea: un Transform de Fusion («ESTABILIZADOR») entre MediaIn y MediaOut,
    con un keyframe por cuadro (centro y giro) y el zoom justo. Cada cuadro del comp avanza vel / fps_linea segundos
    de la toma (vel: la velocidad real del clip). Hay que ponerlo ANTES del primer render del clip: DaVinci reusa lo
    ya renderizado de un clip y no ve los cambios hechos por script en su comp (probado el 16-nov). True si quedo."""
    vel = velocidad(item) if vel is None else vel
    try:
        comp = item.GetFusionCompByIndex(1) if item.GetFusionCompCount() else None
        comp = comp or item.AddFusionComp()
    except Exception:
        comp = None
    if comp is None:
        return False
    comp.Lock()
    try:
        mi, mo = comp.FindTool("MediaIn1"), comp.FindTool("MediaOut1")
        if mi is None or mo is None:
            return False
        tr = comp.FindTool("ESTABILIZADOR") or comp.AddTool("Transform", -32768, -32768)
        tr.SetAttrs({"TOOLS_Name": "ESTABILIZADOR"})
        tr.ConnectInput("Input", mi)
        mo.ConnectInput("Input", tr)
        tr.SetInput("Size", float(corr["zoom"]))
        # el cuadro 0 del comp es el primero del clip en la linea (probado el 16-nov); el rango de render que dice
        # Fusion al crearlo puede ser mas corto que el plano (0-27 en uno de 37): se ponen keys en TODO el plano
        at = comp.GetAttrs() or {}
        f0 = int(at.get("COMPN_RenderStart", 0) or 0)
        paso, n_comp = paso_comp(item, fps_linea, vel)
        base = base_comp(f0)                      # el cuadro 0 del plano = el segundo «ini» de la toma
        f0 = min(f0, base)
        f1 = base + n_comp + 1
        f0 -= 2
        tr.Center = comp.XYPath()
        camino = tr.Center.GetConnectedOutput().GetTool()
        camino.X = comp.BezierSpline()            # X e Y animadas por separado: si no, cada valor pisa al anterior
        camino.Y = comp.BezierSpline()
        tr.Angle = comp.BezierSpline()
        kx, ky, ka = {}, {}, {}
        for f in range(f0, f1 + 1):
            cx, cy, ang = _valor(corr, ini + (f - base) * paso)
            kx[f] = {1: 0.5 + cx}                 # Fusion: x hacia la derecha, y hacia ARRIBA
            ky[f] = {1: 0.5 - cy}
            ka[f] = {1: -ang}                     # Fusion: angulo + = antihorario
        # (16-nov) cada curva de UNA vez (SetKeyFrames): un keyframe por llamada eran ~300 llamadas por plano y, con
        # los ~180 planos del de 15 min, el puente con DaVinci se cayo sin aviso
        for entrada, keys in ((camino.X, kx), (camino.Y, ky), (tr.Angle, ka)):
            entrada.GetConnectedOutput().GetTool().SetKeyFrames(keys, True)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo poner el estabilizador (%s)" % ex)
        return False
    finally:
        comp.Unlock()
    return _hacer_suyo(item, log)


def _hacer_suyo(item, log=None):
    """(1.9.28) Lo armado por script en un comp NO llega al render (MEDIDO en 1.9.0 con la intro: el comp queda «no
    modificado» y DaVinci renderiza el vacio; ni un Transform fijo a 3x se veia, en foto ni en video). Exportarlo y
    volver a importarlo lo hace suyo (como build_trailers._intro_comp). El estabilizador NO lo hacia: en el video de
    1 min de la boda 14-nov, con «4 estabilizados», el temblor medido del render era el de las tomas sin tocar."""
    import tempfile
    ruta = os.path.join(tempfile.gettempdir(), "trailer_estab_%d_%d.comp" % (os.getpid(), id(item) % 100000))
    try:
        if not item.ExportFusionComp(ruta, 1) or item.ImportFusionComp(ruta) is None:
            if log:
                log("Aviso: DaVinci no tomó el estabilizador de un plano.")
            return False
        return True
    finally:
        try:
            os.remove(ruta)                       # (el .comp temporal es nuestro, no material)
        except OSError:
            pass

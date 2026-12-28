# -*- coding: utf-8 -*-
"""
graficos_mas.py - (27-dic, mejoras 3160, 3161 y 3162; la persona: «sigue puliendo… y mejora los motion graphics en las plantillas») La segunda tanda de gráficos
en movimiento, hermanos del marco y las tres imágenes a la vez (graficos_mov, que los pone en la línea):

  ANILLO (3160)     al cambiar de capítulo, una línea fina dibuja un anillo sobre el plano que se va; en el corte se abre y por dentro ya se ve el que llega.
  MOSAICO (3161)    en la fiesta, cuatro imágenes entran al golpe de la canción alrededor del video, que sigue vivo en medio; en el corte se apartan y el plano
                    siguiente queda a pantalla completa. Lo de en medio es el video de verdad, no una copia: ahí nada puede saltar.
  MONOGRAMA (3162)  las iniciales de los novios (o la de la festejada) escritas a pluma dentro de su anillo, sobre un plano del lugar, donde no hay nadie.

Lo que se dibuja encima es un clip con transparencia (ProRes 4444), al tamaño del video. Lo de elegir el sitio es puro y se prueba en seco (probar_plantillas_vivas).
"""
import math
import os
import re
import subprocess

import rutas

GRUESO = 0.0034                       # del lado corto: un pelo más que el marco, que va en la orilla y no sobre la imagen
PIEDRA = 0.060                        # del lado corto: el alto de lo que el anillo lleva arriba (su piedra o su corona)
ANILLO_R = 0.150                      # del lado corto: el anillo antes de abrirse
ANILLO_ANTES_S, ANILLO_ABRE_S = 0.85, 0.80
ANILLO_LADO_S = 1.25                  # lo que duran, como poco, el plano que se va y el que llega
MOS_LADO = 0.285                      # del lado largo: las dos franjas de imágenes; en medio queda el video
MOS_HUECO = 0.0065                    # del ancho de un video acostado: la línea que las separa
MOS_S = (2.3, 4.6)                    # lo que dura armado, hasta el corte
MOS_ABRE_S = 0.70
MOS_AIRE = 1.06                       # el acercamiento lento de cada imagen
MONO_S = (2.6, 4.4)
MONO_R = 0.200
MONO_VELO = 0.36                      # lo que se oscurece por dentro el anillo del monograma, para que se lea sobre una fachada clara
MONO_ENTRA_S, MONO_SALE_S = 1.35, 0.60
LUGAR = re.compile(r"\b(fachada|vista a[eé]rea|desde arriba|desde el aire|paisaje|atardecer|cielo|volc[aá]n|monta[ñn]a|exterior de|iglesia por fuera|sal[oó]n vac[ií]o|jard[ií]n|"
                   r"torre|campanario|pueblo|ciudad|calle vac[ií]a)\b", re.I)
ALGUIEN = re.compile(r"\b(novi[oa]s?|mujer|hombre|personas?|ni[ñn][oa]s?|invitad|gente|pareja|quincea[ñn]er|familia|sacerdote|padrino|madrina|grupo|bail)", re.I)
NO_NOMBRE = {"MI", "MIS", "NUESTRA", "NUESTRO", "NUESTROS", "BODA", "BODAS", "XV", "15", "AÑOS", "ANOS", "QUINCE", "QUINCEAÑERA", "FAMILIA", "EVENTO", "PRUEBA", "BAUTIZO",
             "GRADUACION", "GRADUACIÓN", "CUMPLEAÑOS", "FIESTA", "DE", "DEL", "LA", "LAS", "LOS", "EL", "SR", "SRA", "DON", "DOÑA"}


def _expo(x):
    return 1.0 if x >= 1 else 0.0 if x <= 0 else 1 - 2 ** (-10 * x)


def _io(x):
    x = min(1.0, max(0.0, x))
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


# ---------------------------------------------------------------- el anillo
DIAMANTE = [[(18, 40), (34, 16), (66, 16), (82, 40), (50, 84), (18, 40)], [(18, 40), (82, 40)]]


def _adorno(tipo):
    """Lo que lleva el anillo arriba: su piedra en una boda, la corona en unos XV; en lo demás, nada."""
    import graficos_mov as gm
    t = str(tipo or "").lower()
    return DIAMANTE if t.startswith("boda") else gm.ICONOS["corona"][:2] if t in ("xv", "quince") else []


class _Aro:
    """Una circunferencia fina y su sombra, por distancia (sin dientes a ningún tamaño): los píxeles donde cae y lo que pinta en cada uno."""

    def __init__(self, W, H, cx, cy):
        import numpy as np
        y, x = np.ogrid[0:H, 0:W]
        x, y = x.astype(np.float32) - cx, y.astype(np.float32) - cy
        self.k = min(W, H) / 1080.0
        self.D = np.sqrt(x * x + y * y)
        self.A = np.mod(np.arctan2(x, -y) / (2 * math.pi), 1.0).astype(np.float32)          # la vuelta, de 0 (arriba) a 1, como un reloj
        self.lejos = float(np.sqrt(max(cx, W - cx) ** 2 + max(cy, H - cy) ** 2))

    def linea(self, R, vuelta=1.0, desde=0.0, fuerza=1.0, grueso=None, sombra=0.50):
        """(índices, blanco 0-1, sombra 0-1) del arco de radio R que va de `desde` a `vuelta`."""
        import numpy as np
        g, s = (grueso or GRUESO * 1080 * self.k), 9.0 * self.k
        q = np.flatnonzero(np.abs(self.D - R) < g / 2 + 3 * s)
        d, a = np.abs(self.D.ravel()[q] - R), self.A.ravel()[q]
        punta = g / max(1.0, 2 * math.pi * R)
        va = np.clip((vuelta * (1 + 2 * punta) - a) / punta, 0, 1) * (np.clip((a - desde) / punta, 0, 1) if desde > 0 else 1.0) * fuerza
        return q, np.clip(g / 2 + 0.5 - d, 0, 1) * va, np.exp(-(d / s) ** 2) * sombra * va


def _encima(lienzo, q, blanco, sombra):
    """Pinta esa línea (y su sombra) sobre el lienzo BGRA de color directo."""
    import numpy as np
    import graficos_mov as gm
    z = lienzo.reshape(-1, 4)
    v = z[q].astype(np.float32)
    a0 = v[:, 3] / 255.0
    a1 = sombra + a0 * (1 - sombra)                   # primero la sombra…
    c1 = v[:, :3] * (a0 * (1 - sombra) / np.maximum(a1, 1e-6))[:, None]
    a2 = blanco + a1 * (1 - blanco)                   # …y encima la línea
    c2 = (np.float32(gm.BLANCO)[None] * blanco[:, None] + c1 * (a1 * (1 - blanco))[:, None]) / np.maximum(a2, 1e-6)[:, None]
    z[q] = np.concatenate([np.clip(c2, 0, 255), np.clip(a2 * 255.0, 0, 255)[:, None]], 1).astype(np.uint8)


def _piedra(lienzo, trazos, cx, cy, R, q, fuerza, k):
    """Lo que el anillo lleva arriba, apoyado en su línea."""
    alto = PIEDRA * 1080 * k
    _pintar_icono(lienzo, trazos, cx, cy - R - 0.34 * alto, alto, q, fuerza, k)


def _pintar_icono(lienzo, trazos, cx, cy, alto, q, fuerza, k):
    """Un icono de línea (trazos en una caja de 100) dibujado hasta q."""
    import numpy as np
    import graficos_mov as gm
    if q <= 0 or fuerza <= 0:
        return
    H, W = lienzo.shape[:2]
    m = int(alto * 0.75)
    x0, y0, x1, y1 = max(0, int(cx) - m), max(0, int(cy) - m), min(W, int(cx) + m), min(H, int(cy) + m)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return
    c = np.zeros(((y1 - y0) * 2, (x1 - x0) * 2), np.uint8)
    for t in trazos:
        gm._trazo(c, [((cx + (px - 50) * alto / 100.0 - x0) * 2, (cy + (py - 50) * alto / 100.0 - y0) * 2) for px, py in t], q, GRUESO * 1080 * k * 2 * 0.9)
    import cv2
    c = cv2.resize(c, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0 * fuerza
    s = np.minimum(0.45, cv2.GaussianBlur(c, (0, 0), 6.0 * k) * 1.2)
    f, col = np.mgrid[y0:y1, x0:x1]
    _encima(lienzo, (f * W + col).ravel(), c.ravel(), s.ravel())


def dibujar_anillo(sale_de, n0, n1, fps, W, H, sale, centro=(0.5, 0.46), tipo="boda"):
    """El anillo: n0 cuadros antes del corte (se dibuja solo sobre el plano que se va) y n1 después (se abre: por dentro, transparente, ya se ve el que llega; por
    fuera sigue el que se fue, leído de su toma). sale_de: {ruta, fuera, vel, zoom} del plano que se va."""
    import cv2
    import numpy as np
    import graficos_mov as gm
    import textos_movimiento as tm
    k, (cx, cy) = min(W, H) / 1080.0, (centro[0] * W, centro[1] * H)
    aro, R0, adorno = _Aro(W, H, cx, cy), ANILLO_R * min(W, H), _adorno(tipo)
    # (un tercio de cuadro antes: el primero que se lee es justo el que sigue, no el de después)
    lee = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", "%.4f" % max(0.0, sale_de["fuera"] - 0.33 * sale_de.get("paso", 1.0 / fps)), "-t", "%.3f" % (n1 / float(fps) * sale_de["vel"] + 0.6), "-i", sale_de["ruta"], "-an", "-vf",
                            "setpts=(PTS-STARTPTS)/%.5f,fps=%g,scale=%d:%d:force_original_aspect_ratio=increase:flags=lanczos,crop=%d:%d%s" % (
                                sale_de["vel"], fps, W, H, W, H, tm._recorte(sale_de.get("zoom"), W, H)), "-f", "rawvideo", "-pix_fmt", "bgra", "-"],
                           stdout=subprocess.PIPE, creationflags=rutas.SIN_VENTANA)
    p, ult, lienzo = gm._escribir(W, H, fps, sale), None, np.zeros((H, W, 4), np.uint8)
    try:
        for f in range(n0 + n1):
            t = f / float(fps)
            if f < n0:
                q = _io(t / (n0 / float(fps) - 0.08))
                lienzo[:] = 0
                R, fuerza = R0 * (1.0 + 0.05 * (1 - _expo(t / 0.6))), 1.0
                vuelta = q
            else:
                t1 = (f - n0) / float(fps)
                b = lee.stdout.read(W * H * 4)
                if len(b) == W * H * 4:
                    ult = np.frombuffer(b, np.uint8).reshape(H, W, 4)
                if ult is None:                      # (no hay más toma: el último cuadro no se conoce) sin lo de fuera, el corte se ve entero
                    lienzo[:] = 0
                    dentro = 0.0
                else:
                    abre = _io((t1 - 0.10) / (ANILLO_ABRE_S - 0.16))
                    dentro = min(1.0, _expo(t1 / 0.24) + 0.02)
                    lienzo[:] = cv2.convertScaleAbs(ult, alpha=1.0 - 0.30 * abre) if abre > 0 else ult
                abre = _io((t1 - 0.10) / (ANILLO_ABRE_S - 0.16))
                R = R0 + (aro.lejos + 12 * k - R0) * abre
                if ult is not None:
                    lienzo[..., 3] = np.clip((aro.D - (R * dentro if abre <= 0 else R)) * 255.0 + 127.0, 0, 255)
                vuelta, fuerza = 1.0, 1.0 - _io((abre - 0.35) / 0.6)
            if fuerza > 0.01:
                _encima(lienzo, *aro.linea(R, vuelta, 0.0, fuerza))
                _encima(lienzo, *aro.linea(R - 9.0 * k, vuelta * 0.97, 0.0, 0.55 * fuerza, 1.5 * k, 0.0))      # una segunda línea, más fina, por dentro
            if adorno:
                _piedra(lienzo, adorno, cx, cy, R, _io((t - 0.05) / 0.45), fuerza, k)
            p.stdin.write(memoryview(lienzo).cast("B"))
    finally:
        try:
            lee.kill()
        except Exception:
            pass
    gm._cerrar(p, sale)


def _ritmo(ruta):
    """Los cuadros por segundo de ese archivo, o None si no son parejos (un celular que grabó a saltos: ahí un cuadro no dice su segundo)."""
    if ruta not in _RITMOS:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate,avg_frame_rate", "-of", "csv=p=0", ruta], capture_output=True, text=True,
                           timeout=60, creationflags=rutas.SIN_VENTANA).stdout.strip().split("\n")[0]
        try:
            a, b = (float(q.split("/")[0]) / float(q.split("/")[1]) for q in r.strip(",").split(",")[:2])
            _RITMOS[ruta] = a if a > 0 and abs(a - b) <= 0.005 * a else None
        except (ValueError, IndexError, ZeroDivisionError):
            _RITMOS[ruta] = None
    return _RITMOS[ruta]


_RITMOS = {}


def como_sale(x, it, s0, dur, fps):
    """{ruta, fuera (el segundo de su archivo del cuadro que seguiría al último que se ve), vel, zoom, entra, paso} de ese clip de la línea, o None si no se sabe cómo se
    ve (un efecto encima, girado, de otra forma) o no se puede asegurar. s0, dur: lo que el programa puso, en segundos de la TOMA.
    (27-dic, VISTO en el AUTOMATICO 1: al abrirse el anillo, por fuera salía la misma toma cinco segundos después) DaVinci cuenta los segundos de un clip desde el
    CÓDIGO DE TIEMPO de su archivo, y el de una toma firme empieza en el segundo de la toma del que salió (00:00:05:01), no en cero. Aquí todo se cuenta desde el
    primer cuadro del archivo, y lo que dice DaVinci tiene que coincidir con lo que el programa puso, al empezar y al acabar; si no, None: ahí no va el anillo."""
    import textos_movimiento as tm
    import vista_previa
    if tm._limpio(x, it) is not True:
        return None
    c = x.GetMediaPoolItem()
    ruta, n = str(c.GetClipProperty("File Path") or ""), max(1.0, float(x.GetEnd() - x.GetStart()))
    f = _ritmo(ruta) if os.path.isfile(ruta) else None
    if not f:
        return None
    if os.path.normcase(os.path.abspath(ruta)) == os.path.normcase(os.path.abspath(it["ruta"])):
        desde = 0.0
    else:
        m = re.search(r" (\d+)-\d+(?: \(\d+\))?\.\w+$", ruta)      # el de una toma firme dice en su nombre en qué cuadro de la toma empieza (tomas_firmes._nombre)
        if not m or "FIRME" not in os.path.basename(ruta).upper():
            return None
        desde = int(m.group(1)) / f
    a, b = float(s0) - desde, float(s0) + float(dur) - desde
    cerca, dicen = max(2.5 / f, 1.5 / fps), []
    try:                                             # en segundos, quitándole su código de tiempo; o en cuadros, si así no casa
        q0, q1 = float(x.GetSourceStartTime()), float(x.GetSourceEndTime())
        tc = vista_previa.segundos_tc(c.GetClipProperty("Start TC"), f)
        dicen += [(q0 - tc, q1 - tc), (q0, q1)]
    except Exception:
        pass
    try:
        dicen.append((x.GetSourceStartFrame() / f, x.GetSourceEndFrame() / f))
    except Exception:
        pass
    for p, q in dicen:
        if p >= -1.0 / f and q > p and abs(p - a) <= cerca and abs(q - b) <= cerca:
            return {"ruta": ruta, "entra": max(0.0, p), "fuera": q, "vel": max(0.05, (q - p) * fps / n), "zoom": tm._zoom(x), "paso": 1.0 / f}
    return None


def _un_cuadro(sale_de, s, W, H):
    """El cuadro (BGR, a un cuarto) de ese segundo del archivo, como se ve en la línea."""
    import numpy as np
    import textos_movimiento as tm
    w, h = W // 2 // 2 * 2, H // 2 // 2 * 2
    o = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % max(0.0, s), "-i", sale_de["ruta"], "-frames:v", "1", "-vf", "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d%s" % (
        w, h, w, h, tm._recorte(sale_de.get("zoom"), w, h)), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA).stdout
    return np.frombuffer(o, np.uint8).reshape(h, w, 3) if len(o) == w * h * 3 else None


# el sitio que se prefiere, y los demás: una rejilla por todo el cuadro, sin las orillas
SITIOS_ANILLO = ((0.5, 0.46),) + tuple((round(0.18 + 0.04 * i, 2), round(0.28 + 0.06 * j, 2)) for j in range(8) for i in range(17))
SITIOS_ANILLO_V = ((0.5, 0.42),) + tuple((round(0.26 + 0.06 * i, 2), round(0.22 + 0.06 * j, 2)) for j in range(10) for i in range(9))
CLARO, SE_VE = 0.62, 0.80             # una línea blanca se distingue sobre lo que tiene menos luz que CLARO; en esta parte de la vuelta, como poco


def _se_vera(gris, cx, cy, R):
    """(de 0 a 1, en qué parte de su vuelta el anillo de centro (cx, cy) y radio R —partes del ancho y del alto— se distingue de ese cuadro (gris 0-1), y su piedra casi
    la mitad como poco; la luz que tiene detrás)."""
    import numpy as np
    h, w = gris.shape
    t = np.linspace(0, 2 * math.pi, 120, endpoint=False)
    v = [gris[np.clip((cy + r * R[1] * np.sin(t)) * h, 0, h - 1).astype(int), np.clip((cx + r * R[0] * np.cos(t)) * w, 0, w - 1).astype(int)] for r in (0.95, 1.0, 1.05)]
    x, y = np.meshgrid(np.linspace(-0.18, 0.18, 7), np.linspace(-1.34, -1.06, 6))
    piedra = gris[np.clip((cy + y * R[1]) * h, 0, h - 1).astype(int), np.clip((cx + x * R[0]) * w, 0, w - 1).astype(int)]
    return min(float((np.median(v, axis=0) < CLARO).mean()), 0.35 + float((piedra < CLARO).mean())), float(np.mean(v))


def centro_anillo(caras_a, caras_b, W, H, grises=()):
    """Dónde va el anillo: donde su línea y su piedra no crucen ninguna cara del plano que se va (caras_a: [(x0, y0, x1, y1)] de 0 a 1), donde se vea (27-dic, VISTO: en
    blanco sobre el vestido, casi no se notaba; grises: cuadros 0-1 de ese plano) y, si se puede, sobre la cara del que llega (caras_b), que es lo primero que se verá
    por dentro. None si no hay dónde."""
    c, mejor = float(min(W, H)), None
    R = ANILLO_R * c

    def cruza(caja, cx, cy):
        """¿La línea pasa por encima de esa caja (en píxeles)? Entera por dentro o entera por fuera, no."""
        x0, y0, x1, y1 = caja
        cerca = math.hypot(max(x0 - cx, 0, cx - x1), max(y0 - cy, 0, cy - y1))
        return cerca < R + 0.012 * c and math.hypot(max(abs(x0 - cx), abs(x1 - cx)), max(abs(y0 - cy), abs(y1 - cy))) > R - 0.020 * c
    sitios = SITIOS_ANILLO if W >= H else SITIOS_ANILLO_V
    for sx, sy in sitios:
        cx, cy, pisa = sx * W, sy * H, False
        if not (R * 1.5 < cx < W - R * 1.5 and R * 1.6 < cy < H - R * 1.3):
            continue
        pelo = 0.0
        for x0, y0, x1, y1 in caras_a:
            x0, x1, y0, y1 = x0 * W, x1 * W, y0 * H, y1 * H
            m, w, h = 0.18 * (y1 - y0), x1 - x0, y1 - y0
            arriba = x0 - m < cx + 0.05 * c and x1 + m > cx - 0.05 * c and y0 - m < cy - R + 0.01 * c and y1 + m > cy - R - 0.08 * c      # la piedra
            if cruza((x0 - m, y0 - m, x1 + m, y1 + m), cx, cy) or arriba:
                pisa = True
                break
            # (VISTO: sin tocar la cara, el anillo iba sobre el pelo y la corona) mejor tampoco sobre su cabeza, si hay otro sitio
            pelo = max(pelo, 0.6 * cruza((x0 - 0.9 * w, y0 - 0.8 * h, x1 + 0.9 * w, y1 + 0.5 * h), cx, cy) * min(1.0, h / (0.12 * H)))
        if pisa:
            continue
        ven = [_se_vera(g, sx, sy, (R / W, R / H)) for g in grises] or [(1.0, 0.0)]
        ve, luz = min(q[0] for q in ven), max(q[1] for q in ven)
        if ve < SE_VE:
            continue
        b = min([math.hypot((x0 + x1) / 2 * W - cx, (y0 + y1) / 2 * H - cy) / c for x0, y0, x1, y1 in caras_b] or [0.3])
        v = 0.30 * math.hypot(cx - sitios[0][0] * W, cy - sitios[0][1] * H) / c + 0.8 * min(1.0, b) + pelo + 1.5 * (1.0 - ve) + 0.9 * max(0.0, luz - 0.30)
        if mejor is None or v < mejor[0]:
            mejor = (v, (sx, sy))
    return mejor and mejor[1]


def sitio_anillo(va, llega, W, H):
    """centro_anillo con las caras de verdad: las de los últimos instantes del plano que se va y la primera del que llega (los dos, como_sale)."""
    import cv2
    import numpy as np
    import textos_movimiento as tm
    ims = [im for im in (_un_cuadro(va, va["fuera"] - s * va["vel"], W, H) for s in (0.70, 0.35, 0.06)) if im is not None]
    b = _un_cuadro(llega, llega["entra"] + 0.10, W, H) if llega else None
    return centro_anillo([c for q in ims for c in tm._cajas(q) if c[3] - c[1] >= 0.02], [c for c in (tm._cajas(b) if b is not None else []) if c[3] - c[1] >= 0.03], W, H,
                         [cv2.cvtColor(q, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0 for q in ims]) if ims else None


ORDEN = {"MAQUILLAJE": 0, "IGLESIA": 1, "FIESTA": 2}


def donde_anillo(planos, libre, fps, cuantos=1, vale=None, aparte=(), fundidos=()):
    """[(cuadro donde empieza, cuadros antes, cuadros después, el plano que se va, el que llega)] En los cambios de capítulo —de los preparativos a la ceremonia, de la
    ceremonia a la fiesta—, de corte limpio, con los dos planos largos y sin nada encima. Primero, la entrada a la ceremonia. vale(plano): ¿se sabe cómo se ve
    ese plano en la línea? (por fuera del anillo se dibuja él). aparte: [cuadros] de otros gráficos, para no ir pegado. fundidos: [(a, b)] los que haya entre planos: con
    uno cortito, el anillo se abre donde empieza; con uno largo, no va."""
    out, n0, n1 = [], int(round(ANILLO_ANTES_S * fps)), int(round(ANILLO_ABRE_S * fps))
    for a, b in zip(planos, planos[1:]):
        x, y = ORDEN.get(a.get("mom")), ORDEN.get(b.get("mom"))
        if x is None or y is None or y <= x or b["a"] > a["b"] + 1 or min(a["b"] - a["a"], b["b"] - b["a"]) < ANILLO_LADO_S * fps or a.get("vivo") or b.get("vivo") or \
                a.get("foto") or b.get("foto"):
            continue
        f = next((q for q in fundidos if q[0] <= b["a"] + 2 and q[1] >= b["a"] - 2), None)
        c = b["a"] if f is None else min(b["a"], int(f[0]))
        if (f is not None and f[1] - f[0] > 0.4 * fps) or not libre(c - n0, c + n1) or (vale is not None and not vale(a)):
            continue
        out.append((0 if y == 1 else 1, c - n0, n0, n1, a, b))
    out = [o for o in out if all(abs(o[1] - z) >= 6.0 * fps for z in aparte)]
    return sorted((o[1:] for o in sorted(out, key=lambda o: o[:2])[:cuantos]), key=lambda o: o[0])


# ---------------------------------------------------------------- el mosaico
def celdas(W, H):
    """Las cuatro celdas [(x, y, ancho, alto)] (en el orden en que entran) y el hueco del medio (x, y, ancho, alto) donde sigue el video."""
    g = int(round(MOS_HUECO * max(W, H))) // 2 * 2
    if W >= H:
        an, al = int(round(MOS_LADO * W)) // 2 * 2, (H - g) // 2
        return [(0, 0, an, al), (W - an, H - al, an, al), (W - an, 0, an, al), (0, H - al, an, al)], (an + g, 0, W - 2 * (an + g), H)
    an, al = (W - g) // 2, int(round(MOS_LADO * H)) // 2 * 2
    return [(0, 0, an, al), (W - an, H - al, an, al), (W - an, 0, an, al), (0, H - al, an, al)], (0, al + g, W, H - 2 * (al + g))


def dibujar_mosaico(cuatro, n0, n1, fps, W, H, sale, golpes=(0.0, 0.5, 1.0, 1.5)):
    """Cuatro imágenes que entran una tras otra en esos segundos alrededor del video (que sigue en medio) y, a los n0 cuadros, se apartan a los lados en n1 cuadros.
    cuatro: [(toma, segundo, [centros a lo ancho], centro a lo alto)]."""
    import cv2
    import numpy as np
    import graficos_mov as gm
    cs, (mx, my, mw, mh) = celdas(W, H)
    ac, dur, lee, tam = W >= H, (n0 + n1) / float(fps), [], []
    for (v, a, cx, cy), (_x, _y, an, al) in zip(cuatro, cs):
        forma = 9 / 16.0 if v.get("horizontal") is False else 16 / 9.0
        h2 = max(al, an / forma) * MOS_AIRE
        w2, h2 = int(math.ceil(h2 * forma / 2.0)) * 2, int(math.ceil(h2 / 2.0)) * 2
        x = np.interp(np.arange(n0 + n1) / float(fps), [(j + 0.5) * dur / len(cx) for j in range(len(cx))], cx)
        s = max(3, int(0.45 * fps))
        nucleo = np.exp(-0.5 * (np.arange(-3 * s, 3 * s + 1) / float(s)) ** 2)
        tam.append((w2, h2, np.convolve(np.pad(x, 3 * s, mode="edge"), nucleo / nucleo.sum(), "valid"), cy))
        lee.append(subprocess.Popen(["ffmpeg", "-v", "error", "-ss", "%.3f" % a, "-t", "%.3f" % (dur + 0.5), "-i", v["ruta"], "-an", "-vf",
                                     "fps=%g,scale=%d:%d:flags=lanczos" % (fps, w2, h2), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, creationflags=rutas.SIN_VENTANA))
    p, ult, blanco = gm._escribir(W, H, fps, sale), [None] * 4, tuple(int(c) for c in gm.BLANCO) + (255,)
    g = mx - cs[0][2] if ac else my - cs[0][3]
    try:
        for f in range(n0 + n1):
            t, lienzo = f / float(fps), np.zeros((H, W, 4), np.uint8)
            abre = _expo((f - n0) / float(fps) / MOS_ABRE_S) if f >= n0 else 0.0
            fuera = int(round(abre * ((cs[0][2] if ac else cs[0][3]) + g)))
            llega = [0.0] * 4
            for i, (x, y, an, al) in enumerate(cs):
                w2, h2, xs, cy = tam[i]
                b = lee[i].stdout.read(w2 * h2 * 3)
                if len(b) == w2 * h2 * 3:
                    ult[i] = np.frombuffer(b, np.uint8).reshape(h2, w2, 3)
                if t < golpes[i] - 1e-6 or ult[i] is None:
                    continue
                e = llega[i] = _expo((t - golpes[i]) / 0.60)
                z = 1.0 + (MOS_AIRE - 1.0) * (0.15 + 0.85 * min(1.0, (t - golpes[i]) / max(0.5, dur - golpes[i])))
                ch = min(float(h2), max(al, an * h2 / float(w2)) * MOS_AIRE / z)
                cw = min(float(w2), ch * an / float(al))
                ch = cw * al / float(an)
                x0, y0 = max(0.0, min(w2 - cw, xs[f] * w2 - cw / 2.0)), max(0.0, min(h2 - ch, cy * h2 - 0.42 * ch))
                col = cv2.warpAffine(ult[i], np.array([[an / cw, 0, -x0 * an / cw], [0, al / ch, -y0 * al / ch]], np.float32), (an, al), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                primero = i in (0, 3)                # las de la izquierda (o arriba) y las de la derecha (o abajo)
                if ac:                               # entra desde su orilla de arriba o de abajo; al abrirse, se va hacia su lado
                    dx, dy = (-fuera if primero else fuera), int(round((1 - e) * al)) * (-1 if y == 0 else 1)
                else:
                    dx, dy = int(round((1 - e) * an)) * (-1 if x == 0 else 1), (-fuera if y == 0 else fuera)
                X0, Y0, X1, Y1 = max(0, x + dx), max(0, y + dy), min(W, x + dx + an), min(H, y + dy + al)
                if ac:                               # nunca sobre la celda de al lado
                    Y0, Y1 = max(Y0, y), min(Y1, y + al)
                else:
                    X0, X1 = max(X0, x), min(X1, x + an)
                if X1 > X0 and Y1 > Y0:
                    lienzo[Y0:Y1, X0:X1, :3] = col[Y0 - y - dy:Y1 - y - dy, X0 - x - dx:X1 - x - dx]
                    lienzo[Y0:Y1, X0:X1, 3] = 255
            # las líneas: la larga de cada lado crece con sus dos imágenes; la corta, entre ellas, con la segunda
            for lado, (i, j) in enumerate(((0, 3), (1, 2))):
                q, r = (llega[i] + llega[j]) / 2.0, min(llega[i], llega[j])
                if ac:
                    lx = (cs[0][2] - fuera) if lado == 0 else (mx + mw + fuera)
                    largo = int(round(q * H / 2.0))
                    lienzo[H // 2 - largo:H // 2 + largo, max(0, lx):max(0, min(W, lx + g))] = blanco
                    a0, a1 = (-fuera, cs[0][2] - fuera) if lado == 0 else (W - cs[0][2] + fuera, W + fuera)
                    m, c = int(round(r * cs[0][2] / 2.0)), (a0 + a1) // 2
                    if m > 0:
                        lienzo[cs[0][3]:H - cs[0][3], max(0, c - m):max(0, min(W, c + m))] = blanco
                else:
                    ly = (cs[0][3] - fuera) if lado == 0 else (my + mh + fuera)
                    largo = int(round(((llega[0] + llega[2]) if lado == 0 else (llega[1] + llega[3])) / 2.0 * W / 2.0))
                    lienzo[max(0, ly):max(0, min(H, ly + g)), W // 2 - largo:W // 2 + largo] = blanco
                    a0, a1 = (-fuera, cs[0][3] - fuera) if lado == 0 else (H - cs[0][3] + fuera, H + fuera)
                    m, c = int(round((min(llega[0], llega[2]) if lado == 0 else min(llega[1], llega[3])) * cs[0][3] / 2.0)), (a0 + a1) // 2
                    if m > 0:
                        lienzo[max(0, c - m):max(0, min(H, c + m)), cs[0][2]:W - cs[0][2]] = blanco
            p.stdin.write(memoryview(lienzo).cast("B"))
    finally:
        for q in lee:
            try:
                q.kill()
            except Exception:
                pass
    gm._cerrar(p, sale)


def donde_mosaico(planos, libre, fps, desde, hasta, cuantos=1, aparte=(), lejos_s=20.0, centro=None, gusta=0.55, golpes=()):
    """[(cuadro, cuadros hasta el corte, {los planos que quedan en medio}, el plano al que se abre)] Entre `desde` y `hasta` de la fiesta. Se abre siempre en un corte,
    a un plano que dure; empieza MOS_S antes, en un corte o en un golpe de la canción (en medio sigue el video: ahí no hace falta un corte). centro(plano): de 0 a 1,
    cuánto tiene a su gente en medio, que es lo único que se ve de él; None, no se sabe. aparte: [cuadros] de otros gráficos."""
    n1, cand, gs = int(round(MOS_ABRE_S * fps)), [], sorted(golpes or ())
    cortes = {q["a"] for q in planos}
    for j, (p, s) in enumerate(zip(planos, planos[1:])):
        c = s["a"]
        if s["mom"] != "FIESTA" or s.get("vivo") or s.get("foto") or c > p["b"] + 1 or s["b"] - c < n1 + 0.4 * fps or not desde + MOS_S[0] * fps <= c <= hasta - n1:
            continue
        i = j
        while i > 0 and planos[i]["a"] > c - MOS_S[1] * fps and planos[i - 1]["b"] >= planos[i]["a"] - 1:
            i -= 1
        for a in {q["a"] for q in planos[i:j + 1]} | {int(round(g)) for g in gs if c - MOS_S[1] * fps <= g <= c - MOS_S[0] * fps} | {int(c - 3.3 * fps)}:
            n = c - a
            medio = [q for q in planos[i:j + 1] if q["b"] > a]
            if a < desde or not MOS_S[0] * fps <= n <= MOS_S[1] * fps or not medio or medio[0]["a"] > a or any(q.get("vivo") or q["mom"] != "FIESTA" for q in medio) or not libre(a, c + n1):
                continue
            v = -0.5 * sum(max(0.0, q["nota"]) for q in medio if q["escena"] in ("ramo", "entrada a la recepción", "pastel")) - 0.3 * abs(n / float(fps) - 3.3) + 0.5 * (a in cortes) + \
                0.2 * any(abs(a - g) <= 1 for g in gs) - 0.4 * any(q.get("foto") for q in medio)
            cand.append((v, a, n, medio, s))
    out, visto = [], {}
    for _k in range(int(cuantos)):
        libres = sorted((c for c in cand if all(abs(c[1] - z) >= lejos_s * fps for z in list(aparte) + [o[0] for o in out])),
                        key=lambda c: -(c[0] - 1.0 * abs((c[1] - desde) / float(max(1, hasta - desde)) - (0.62 if not out else 0.35))))
        for c in libres[:16]:
            suyos = c[3] + [c[4]]
            for x in suyos:
                if centro is not None and x["a"] not in visto:
                    visto[x["a"]] = None if x.get("foto") else centro(x)
            if all(visto.get(x["a"]) is None or visto[x["a"]] >= gusta for x in suyos):
                out.append((c[1], c[2], frozenset(x["a"] for x in c[3]), c[4]))
                break
        else:
            break
    return sorted(out, key=lambda o: o[0])


def _en_medio(q, ps, tipo, W, H):
    """De 0 a 1, en qué parte de ese plano la gente que manda está en el hueco del medio del mosaico; None si no se le ve la cara a nadie."""
    import vertical as vt
    v, (x, y, w, h) = q["it"], celdas(W, H)[1]
    m = vt.medir(v, q["s0"], max(0.6, q["dur"]), ps, tipo, ia=False)
    filas = [max(f, key=lambda c: (c[5], c[4])) for f in (m or {}).get("caras") or [] if f]
    filas = [c for c in filas if c[4] >= 0.045]
    if not filas or len(filas) < 0.4 * len(m["caras"]):
        return None
    dentro = (lambda c: x / float(W) + 0.01 <= c[0] <= (x + w) / float(W) - 0.01) if W >= H else (lambda c: y / float(H) + 0.02 <= c[3] <= (y + h) / float(H) - 0.02)
    return sum(1 for c in filas if dentro(c)) / float(len(filas))


def cuatro_de(buenos, dur, cuantas=4):
    """[(toma, segundo, [centros])] las cuatro del mosaico: de tomas distintas (si no alcanza, de una misma toma pero lejos) y con ella en dos como poco."""
    out = []
    for lejos in (None, 10.0):
        for c in buenos:
            v, a, xs, suya = c[1], c[2], c[3], (c[4] if len(c) > 4 else None)
            if len(out) >= cuantas or any(o[0]["ruta"] == v["ruta"] and (lejos is None or abs(o[1] - a) < lejos + dur) for o in out):
                continue
            if suya is False and sum(1 for o in out if o[3] is False) >= cuantas - 2:
                continue
            out.append((v, a, xs, suya))
    return [o[:3] for o in out] if len(out) == cuantas else []


def _a_lo_alto(v, a, dur, ps, tipo):
    """A qué altura (0-1) lleva la cara en ese trozo; 0,36 si no se sabe."""
    import vertical as vt
    cs = sorted(max(f, key=lambda c: (c[5], c[4]))[3] for f in (vt.medir(v, a, dur, ps, tipo, ia=False) or {}).get("caras") or [] if f)
    return cs[len(cs) // 2] if cs else 0.36


def mosaicos(planos, libre, fps, desde, hasta, items, tipo, W, H, golpes, cuantos=1, aparte=(), lejos_s=20.0, todos=(), log=print, buenos=None, centro=None):
    """Los mosaicos de un video, con sus imágenes: [{"que", "a", "n0", "n", "cuatro", "golpes"}]. items: las tomas de la fiesta que valen; golpes: en cuadros de la línea."""
    import graficos_mov as gm
    import vertical as vt
    import reparto
    ps = vt.protas(todos or items, tipo) if buenos is None else ()
    sitios = donde_mosaico(planos, libre, fps, desde, hasta, cuantos, aparte, lejos_s, centro or ((lambda q: _en_medio(q, ps, tipo, W, H)) if buenos is None else None), golpes=golpes)
    out, usadas = [], set()
    if not sitios:
        return []
    largo = max(n for _a, n, _t, _s in sitios) / float(fps) + MOS_ABRE_S

    def sirve(v, x, y):
        r = reparto._nitidos(v, [(x, y)])
        return bool(r) and sum(q - p for p, q in r) >= 0.8 * (y - x)
    (_x, _y, an, al) = celdas(W, H)[0][0]
    for a, n, _medio, _sigue in sitios:
        puestos = [(q["ruta"], q["s0"], q["s0"] + q["dur"]) for q in planos if not q.get("foto") and q.get("zona") != "APERTURA"]
        bs = buenos if buenos is not None else gm.caben_en_columna(items, puestos, largo, sirve, tipo, todos or items, W, H, 40, 3, gm._cual_es_ella(todos or items), celda=(an, al))
        c4 = gm._que_acaban_bien(lambda mal, n=n: {0: (cuatro_de([c for c in bs if c[1]["ruta"] not in usadas and (c[1]["ruta"], c[2], round(n / float(fps) + 0.2, 2)) not in mal], largo),
                                                       n / float(fps) + 0.2)},
                                 (lambda v, s, d, xs: gm._acaba_en_cara(v, s, d, xs, an, al)) if buenos is None else None)[0][0]
        if len(c4) < 4:
            log("  sin el mosaico de la fiesta a los %.0f s: solo %d instantes que quepan." % (a / float(fps), len({c[1]["ruta"] for c in bs})))
            continue
        usadas |= {v["ruta"] for v, _s, _x2 in c4}
        entra = [0.0]
        for x in sorted(golpes or ()):
            if len(entra) < 4 and (x - a) / float(fps) >= entra[-1] + 0.34 and (x - a) / float(fps) <= n / float(fps) - 0.75:
                entra.append((x - a) / float(fps))
        while len(entra) < 4:
            entra.append(min(entra[-1] + 0.42, n / float(fps) - 0.5))
        out.append({"que": "mosaico", "a": a, "n0": n, "n": n + int(round(MOS_ABRE_S * fps)), "golpes": entra + [n / float(fps)],
                    "cuatro": [(v, s, xs, _a_lo_alto(v, s, largo, ps, tipo) if buenos is None else 0.36) for v, s, xs in c4]})
    return out


# ---------------------------------------------------------------- el monograma
def iniciales(nombre, tipo="boda"):
    """[«M», «J»] de «María y José» (en una boda, dos o nada); [«V»] de «Valeria Sofía» en unos XV, un bautizo o una graduación. [] si eso no es un nombre."""
    t = " ".join(str(nombre or "").replace("·", " ").split())
    partes = [p for p in re.split(r"\s+(?:y|e|&|\+|and)\s+|\s*[&+]\s*", t, flags=re.I) if p.strip()]
    out = []
    for p in partes:
        pal = [w for w in re.split(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", p) if w]
        if not pal or pal[0].upper() in NO_NOMBRE or len(pal[0]) < 2 or any(w.upper() in ("BODA", "XV", "EVENTO", "PRUEBA", "BAUTIZO", "QUINCEAÑERA") for w in pal):
            return []
        out.append(pal[0][0].upper())
    boda = str(tipo or "").lower().startswith("boda")
    return out if len(out) == (2 if boda else 1) else out[:2] if len(out) == 2 else []


def _tinta(letra, alto, fuente="GreatVibes-Regular.ttf"):
    """(máscara 0-1 de la letra, mapa 0-1 de cuándo llega la pluma a cada punto): la tinta corre por dentro del trazo desde su punta de la izquierda."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(os.path.join(rutas.RECURSOS, "fuentes", fuente), max(16, int(round(alto * 2.6))))
    x0, y0, x1, y1 = f.getbbox(letra)
    m = 8
    im = Image.new("L", (x1 - x0 + 2 * m, y1 - y0 + 2 * m), 0)
    ImageDraw.Draw(im).text((m - x0, m - y0), letra, font=f, fill=255, stroke_width=max(1, int(round(alto * 0.016))), stroke_fill=255)
    e = alto / float(im.height - 2 * m)
    im = np.asarray(im.resize((max(4, int(round(im.width * e))), max(4, int(round(im.height * e)))), Image.LANCZOS), np.float32) / 255.0
    c = 230.0 / max(im.shape)
    b = (cv2.resize(im, None, fx=c, fy=c, interpolation=cv2.INTER_AREA) > 0.30).astype(np.uint8)
    n, et, st, _c = cv2.connectedComponentsWithStats(b)
    d, va = np.zeros(b.shape, np.float32), 0.0
    cruz, caja = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3)), np.ones((3, 3), np.uint8)
    for i in sorted((i for i in range(1, n) if st[i][4] > 12), key=lambda i: st[i][0]):
        suyo = (et == i).astype(np.uint8)
        ys, xs = np.nonzero(suyo)
        j = int(np.argmin(xs + 0.35 * ys))
        lleno, paso = np.zeros_like(suyo), 0
        lleno[ys[j], xs[j]] = 1
        while paso < 2500:
            sig = cv2.dilate(lleno, caja if paso % 3 == 0 else cruz) & suyo
            nuevo = sig & ~lleno & 1
            if not nuevo.any():
                break
            paso += 1
            d[nuevo > 0] = va + paso
            lleno = sig
        va += paso * 0.9
    d /= max(1.0, d.max())
    fuera = d.copy()
    for _k in range(5):                              # lo de alrededor, como su trazo más cercano: al agrandar no quedan orillas sin tinta
        q = cv2.dilate(fuera, caja)
        fuera = np.where(b > 0, d, np.where(fuera > 0, fuera, q))
    return im, cv2.resize(fuera, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR)


def dibujar_monograma(letras, n, fps, W, H, sale, centro=(0.5, 0.45), tipo="boda", fuerza=0.5):
    """El anillo se dibuja, la pluma escribe las iniciales dentro, se quedan un momento y se van como vinieron. fuerza: la de la sombra (más, cuanto más claro el fondo)."""
    import cv2
    import numpy as np
    import graficos_mov as gm
    c, k, dur = min(W, H), min(W, H) / 1080.0, n / float(fps)
    cx, cy, R, adorno = centro[0] * W, centro[1] * H, MONO_R * c, _adorno(tipo)
    alto = (0.185 if len(letras) > 1 else 0.235) * c
    ts = [_tinta(x, alto) for x in letras]
    y_ = _tinta("&", alto * 0.42) if len(letras) > 1 else None
    piezas, x = [], 0.0                              # [(máscara, mapa, x, y, cuándo empieza, cuánto tarda)]
    if len(ts) == 1:
        piezas = [(ts[0][0], ts[0][1], -ts[0][0].shape[1] / 2.0, -ts[0][0].shape[0] / 2.0, 0.35, 0.95)]
    else:
        a, b = ts[0][0].shape[1], ts[1][0].shape[1]
        junto = 0.16 * c * 0.42
        ancho = a + b + junto
        esc = min(1.0, 1.62 * R / ancho)
        if esc < 0.999:                              # dos iniciales anchas (M y W): que quepan en su anillo
            ts = [tuple(cv2.resize(q, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA) for q in t) for t in ts]
            y_ = tuple(cv2.resize(q, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA) for q in y_)
            a, b, junto = ts[0][0].shape[1], ts[1][0].shape[1], junto * esc
            ancho = a + b + junto
        x = -ancho / 2.0
        piezas = [(ts[0][0], ts[0][1], x, -ts[0][0].shape[0] / 2.0 - 0.012 * c, 0.30, 0.75), (y_[0], y_[1], x + a + junto / 2.0 - y_[0].shape[1] / 2.0, 0.020 * c, 0.80, 0.35),
                  (ts[1][0], ts[1][1], x + a + junto, -ts[1][0].shape[0] / 2.0 + 0.012 * c, 0.85, 0.75)]
    aro, lienzo, p, quieto = _Aro(W, H, cx, cy), np.zeros((H, W, 4), np.uint8), gm._escribir(W, H, fps, sale), False
    m = int(R + 60 * k)
    X0, Y0, X1, Y1 = max(0, int(cx) - m), max(0, int(cy) - m), min(W, int(cx) + m), min(H, int(cy) + m)
    fila, col = np.mgrid[Y0:Y1, X0:X1]
    ind = (fila * W + col).ravel()
    dentro = np.clip((R - aro.D[Y0:Y1, X0:X1]) / (3.0 * k) + 0.5, 0, 1)
    for f in range(n):
        t = f / float(fps)
        if not (quieto and MONO_ENTRA_S + 0.30 < t < dur - MONO_SALE_S - 0.02):
            va, borra = _io((t - 0.02) / (MONO_ENTRA_S - 0.25)), _io((t - (dur - MONO_SALE_S)) / MONO_SALE_S)
            capa = np.zeros((Y1 - Y0, X1 - X0), np.float32)
            for ms, d, px, py, i0, tarda in piezas:
                q = _io((t - i0) / tarda) * 0.5 + 0.5 * min(1.0, max(0.0, (t - i0) / tarda))
                tm = ms * np.clip((q * 1.10 - d) / 0.08, 0, 1) * (1 - np.clip((borra * 1.10 - d) / 0.10, 0, 1))
                u, w = int(round(cx + px)) - X0, int(round(cy + py)) - Y0
                a0, b0, a1, b1 = max(0, u), max(0, w), min(capa.shape[1], u + tm.shape[1]), min(capa.shape[0], w + tm.shape[0])
                capa[b0:b1, a0:a1] = np.maximum(capa[b0:b1, a0:a1], tm[b0 - w:b1 - w, a0 - u:a1 - u])
            lienzo[:] = 0
            chica = cv2.resize(capa, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
            som = lambda s: cv2.resize(cv2.GaussianBlur(chica, (0, 0), s * k / 4.0), (capa.shape[1], capa.shape[0]))      # noqa: E731
            sombra = np.minimum(0.80, fuerza * (0.95 * som(34.0) + 1.25 * som(8.0)))
            velo = MONO_VELO * (0.75 + 0.5 * fuerza) * _io((t - 0.10) / 0.7) * (1 - borra) * dentro
            sombra = velo + sombra * (1 - velo)
            _encima(lienzo, ind, capa.ravel(), sombra.ravel())
            _encima(lienzo, *aro.linea(R, va, borra, 1.0, None, 0.30 + 0.35 * fuerza))
            _encima(lienzo, *aro.linea(R - 9.0 * k, va * 0.97, borra, 0.55, 1.5 * k, 0.0))
            if adorno:
                _piedra(lienzo, adorno, cx, cy, R, _io((t - 0.10) / 0.5), 1.0 - borra, k)
            quieto = MONO_ENTRA_S + 0.25 < t < dur - MONO_SALE_S - 0.02
        p.stdin.write(memoryview(lienzo).cast("B"))
    gm._cerrar(p, sale)


def es_del_lugar(it):
    """¿Esa toma es del lugar —la fachada, el pueblo desde el aire, el salón— y no de nadie?"""
    ia = it.get("ia") or {}
    dice, quien = str(ia.get("escena") or ""), str((ia.get("detalle") or {}).get("quien") or "").lower()
    if it.get("tipo") not in ("video", "dron") or it.get("caras") or ALGUIEN.search(dice):
        return False
    return it.get("tipo") == "dron" or quien == "lugar" or bool(LUGAR.search(dice))


def es_un_detalle(it):
    """¿Esa toma es de una cosa —los zapatos, el ramo, los anillos, la mesa— y no sale nadie? (27-dic, VISTO en una boda con nombres: solo dos tomas del lugar, y
    las iniciales no salieron. Hay casi siempre: son las tomas de apoyo de los preparativos)."""
    ia = it.get("ia") or {}
    quien = str((ia.get("detalle") or {}).get("quien") or "").lower()
    return it.get("tipo") == "video" and not it.get("caras") and quien in ("objeto", "nadie", "lugar") and not ALGUIEN.search(str(ia.get("escena") or ""))


def donde_monograma(planos, libre, fps, aparte=()):
    """[(cuadro, cuadros, el plano)] en qué planos cabe: los del lugar y, después, los de un detalle; que duren lo suyo y sin nada encima. [] si no hay."""
    out = []
    for q in sorted((q for q in planos if es_del_lugar(q.get("it") or {}) or es_un_detalle(q.get("it") or {})), key=lambda q: not es_del_lugar(q.get("it") or {})):
        if q.get("foto") or any(abs(q["a"] - z) < 6.0 * fps for z in aparte):
            continue
        for tarde in (0.07, 0.8, 1.4, 2.0, 2.6):         # al entrar el plano o, si ahí hay una luz o un texto que se va, un poco después
            a = q["a"] + int(tarde * fps)
            n = int(min(q["b"] - a - 2, MONO_S[1] * fps))
            if n >= MONO_S[0] * fps and libre(a, a + n):
                out.append((a, n, q))
                break
    return out


def sitio_monograma(va, dur, W, H):
    """(centro, fuerza de la sombra) donde el plano está más liso y más oscuro, sin una cara debajo; None si no hay dónde. va: como_sale."""
    import cv2
    import numpy as np
    import textos_movimiento as tm
    ims = [q for q in (_un_cuadro(va, va["entra"] + (va["fuera"] - va["entra"]) * x, W, H) for x in (0.12, 0.5, 0.88)) if q is not None]
    if not ims:
        return None
    caras_, mejor, r = [c for q in ims for c in tm._cajas(q, 0.6)], None, 1.25 * MONO_R * min(W, H)
    for i, (sx, sy) in enumerate(((0.5, 0.45), (0.5, 0.36), (0.32, 0.42), (0.68, 0.42), (0.27, 0.56), (0.73, 0.56)) if W >= H else ((0.5, 0.40), (0.5, 0.30), (0.5, 0.52), (0.5, 0.64))):
        cx, cy = sx * W, min(H - r * 1.05, max(r * 1.35, sy * H))
        x0, x1, y0, y1 = (cx - r) / W, (cx + r) / W, (cy - r * 1.2) / H, (cy + r) / H
        if any(c[0] < x1 and c[2] > x0 and c[1] < y1 and c[3] > y0 for c in caras_):
            continue
        z = [cv2.cvtColor(q[int(y0 * q.shape[0]):int(y1 * q.shape[0]), int(x0 * q.shape[1]):int(x1 * q.shape[1])], cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0 for q in ims]
        luz = float(np.mean([np.percentile(q, 75) for q in z]))
        v = 1.6 * float(np.mean([cv2.Laplacian(q, cv2.CV_32F).std() for q in z])) + 0.8 * max(0.0, luz - 0.35) + 0.03 * i
        if mejor is None or v < mejor[0]:
            mejor = (v, (sx, cy / H), min(1.0, max(0.35, 0.35 + (luz - 0.30) * 1.1)))
    return mejor and mejor[1:]


# ---------------------------------------------------------------- todos juntos, sin cansar
SEPARA_S = 6.0                        # de un gráfico a otro, como poco


def reparto_corto(vertical, total, turno, fiesta_s):
    """(los gráficos que se prueban, por orden; cuántos caben; cuántos marcos y cuántos anillos, como mucho) en un video corto. Cambia de una plantilla a otra (turno)
    para que dos del mismo evento no lleven los mismos: en la Horizontal 1, las tres imágenes a la vez; en la 2, el mosaico; en una fiesta larga, los dos. En un
    reel, uno solo (dos desde los 40 s): el que toque o, si no hay dónde, el siguiente."""
    if vertical:
        return [["marco", "mosaico", "anillo"], ["anillo", "marco", "mosaico"], ["mosaico", "anillo", "marco"]][turno % 3], 1 if total < 40 else 2, 1, 1
    juntas = ["tres", "mosaico"] if turno % 2 == 0 else ["mosaico", "tres"]
    largo = total >= 150
    return juntas[:2 if fiesta_s >= 75 else 1] + ["si no"] + juntas[1:] + ["monograma", "anillo", "marco"], 7 if largo else 4, 2 if largo else 1, 2 if largo else 1


def anillos(planos, libre, fps, W, H, clip_de, cuantos=1, aparte=(), log=print, fundidos=()):
    """Los anillos de un video, con su sitio: [{"que", "a", "n0", "n", "va", "centro", "golpes"}]. clip_de(plano): como_sale, o None."""
    out, sabe = [], {}

    def de(q):
        if q["a"] not in sabe:
            try:
                sabe[q["a"]] = clip_de(q)
            except Exception:
                sabe[q["a"]] = None
        return sabe[q["a"]]
    for a, n0, n1, sale_, entra_ in donde_anillo(planos, libre, fps, 4, de, aparte, fundidos):
        if len(out) >= cuantos:
            break
        va = de(sale_)
        va = dict(va, fuera=va["fuera"] - (entra_["a"] - a - n0) / float(fps) * va["vel"])
        c = sitio_anillo(va, de(entra_), W, H)
        if c is None:
            log("  sin el anillo a los %.1f s: cruzaría una cara, o no se vería sobre lo claro." % ((a + n0) / float(fps)))
            continue
        out.append({"que": "anillo", "a": a, "n0": n0, "n": n0 + n1, "va": va, "centro": c, "golpes": [n0 / float(fps)]})
    return out


def monogramas(planos, libre, fps, W, H, nombre, tipo, clip_de, aparte=(), log=print):
    """[{"que", "a", "n", "letras", "centro", "fuerza", "golpes"}] el monograma, si hay nombres y un plano del lugar donde quepa; si no, []."""
    letras = iniciales(nombre, tipo)
    donde = donde_monograma(planos, libre, fps, aparte) if letras else []
    for a, n, q in donde[:8]:
        try:
            va = clip_de(q) or {"ruta": q["ruta"], "entra": q["s0"], "fuera": q["s0"] + q["dur"], "vel": 1.0, "zoom": None}
            s = sitio_monograma(va, n / float(fps), W, H)
        except Exception:
            s = None
        if s:
            return [{"que": "monograma", "a": a, "n": n, "letras": letras, "centro": s[0], "fuerza": round(s[1], 2), "golpes": []}]
    if letras:                                       # (que se sepa por qué: con nombres puestos se esperan)
        log("  las iniciales %s no salen: %s." % (" y ".join(letras), "ningún plano del lugar o de un detalle dura lo suyo sin nada encima" if not donde else "sin un sitio liso en los %d planos que valían" % len(donde)))
    return []


def dibujado(g, fps, W, H, tipo, hecho):
    """El clip de ese gráfico, ya dibujado (hecho(clave, dibuja) = el guardado o recién hecho)."""
    if g["que"] == "anillo":
        va = g["va"]
        return hecho(["anillo", 2, W, H, fps, g["n0"], g["n"], va["ruta"], round(va["fuera"], 2), round(va["vel"], 3), [round(float(x), 3) for x in va.get("zoom") or ()], g["centro"], tipo],
                     lambda f: dibujar_anillo(va, g["n0"], g["n"] - g["n0"], fps, W, H, f, g["centro"], tipo))
    if g["que"] == "mosaico":
        return hecho(["mosaico", 1, W, H, fps, g["n0"], g["n"], [round(x, 3) for x in g["golpes"]], [[v["ruta"], round(a, 2), [round(x, 3) for x in xs], round(y, 3)] for v, a, xs, y in g["cuatro"]]],
                     lambda f: dibujar_mosaico(g["cuatro"], g["n0"], g["n"] - g["n0"], fps, W, H, f, g["golpes"]))
    return hecho(["monograma", 1, W, H, fps, g["n"], g["letras"], g["centro"], g["fuerza"], tipo], lambda f: dibujar_monograma(g["letras"], g["n"], fps, W, H, f, g["centro"], tipo, g["fuerza"]))

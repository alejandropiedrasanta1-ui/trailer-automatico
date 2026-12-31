# -*- coding: utf-8 -*-
"""
sitio_texto.py - (15-dic, mejoras 1723, 1725, 1730 y 2105) Que cada texto en pantalla se lea: cuánto dura, qué tan
grande, dónde va para no tapar caras y si el fondo es tan claro que lo lava.

VISTO en la revisión de editor del 15 min de la boda 5-dic (rend_f/textos.jpg): «Te elijo hoy, mañana y siempre» cruzaba
los ojos de la novia y «Para siempre» le tapaba la boca (los textos iban siempre en el mismo sitio), dos títulos seguidos
de 1,4 y 1,6 s no se alcanzaban a leer, «Dos almas, un mismo camino» y «Que la fiesta nunca termine» salían diminutos y
«EL AMOR ES PACIENTE…» blanco sobre cielo claro se lavaba.

Aquí va solo lo que no toca DaVinci (build_trailers.leer_a_tiempo y textos_a_su_sitio lo aplican en la línea):
  - lectura_s(texto): los segundos que hace falta para leerlo.
  - mirar(ruta, t): las caras y la luz del cuadro del segundo t de una toma (un cuadro con ffmpeg + YuNet en el
    procesador; guardado en datos/analisis/sitio_texto.json: lo mirado no se vuelve a mirar).
  - a_pantalla(...): pasa una caja de la toma a la pantalla (encaje, zoom, paneo).
  - luz_bajo(...): lo claro de la toma detrás de una caja de la pantalla.
  - elegir_y(...): la altura del texto que no tapa caras (y la de fondo más oscuro si el fondo es claro), dentro del área
    segura.
"""
import io
import json
import os
import subprocess
import threading

import rutas

VERSION = 2                  # 2 (15-dic): la luz por celda es su mediana (unas letras finas no la suben)
LEER_POR_PALABRA = 0.35      # (mejora 1723) s por palabra...
LEER_BASE = 1.0              # ...más esto (entrar, ubicar el texto)...
LEER_MIN = 2.0               # ...y nunca menos que esto
SEGURA = (0.08, 0.92)        # el área segura de títulos, en alto (0 abajo, 1 arriba, como el Center de Fusion)
ALTURAS = (0.19, 0.5, 0.80, 0.30, 0.70)   # (mejora 1725) dónde puede ir un texto (tercio de abajo, centro, arriba...)
CARA_CRECE = 0.35            # la caja de la cara crece esto por cada lado (frente, pelo, boca y barbilla)
MARGEN_TEXTO = 0.015         # aire alrededor de la caja del texto
LUZ_CLARA = 0.58             # (mejora 2105) lo claro detrás del texto (luz_bajo) desde esto: el blanco se lava
LUZ_MEJOR = 0.12             # otra altura sin caras con lo claro al menos esto más oscuro: se prefiere
TAPA_MEJOR = 0.05            # sin sitio libre de caras: moverse solo si tapa al menos esto menos
GRILLA = (18, 32)            # la luz del cuadro, en filas x columnas (una línea de texto: 1-2 filas)
CLARO_PARTE = 0.75           # la luz «de lo claro» detrás del texto: la que deja abajo a esta parte del área
ANCHO_PANTALLA, ALTO_PANTALLA = 1920.0, 1080.0
_candado = threading.Lock()
_cache = {}


def _archivo():
    return os.path.join(rutas.ANALISIS, "sitio_texto.json")


def palabras(texto):
    return len([w for w in str(texto or "").replace("\n", " ").split() if any(ch.isalnum() for ch in w)])


def lectura_s(texto):
    """Segundos en pantalla para leer el texto: LEER_POR_PALABRA por palabra + LEER_BASE, al menos LEER_MIN."""
    return max(LEER_MIN, LEER_POR_PALABRA * palabras(texto) + LEER_BASE)


def _leer():
    if not _cache:
        try:
            with open(_archivo(), encoding="utf-8") as f:
                d = json.load(f)
            if d.get("v") == VERSION:
                _cache.update(d.get("datos") or {})
        except (OSError, ValueError):
            pass
        _cache.setdefault("_", 1)
    return _cache


def guardar():
    with _candado:
        if len(_cache) <= 1:
            return
        try:
            os.makedirs(os.path.dirname(_archivo()), exist_ok=True)
            tmp = _archivo() + ".%d.tmp" % os.getpid()
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": VERSION, "datos": _cache}, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, _archivo())
        except (OSError, TypeError, ValueError):
            pass


def _clave(ruta, t):
    try:
        return "%s|%d|%.1f" % (os.path.basename(ruta), os.path.getsize(ruta), round(float(t), 1))
    except OSError:
        return None


def _cuadro(ruta, t, lado=960):
    """El cuadro del segundo t (derecho: ffmpeg aplica el giro del celular), RGB uint8, o None."""
    try:
        import numpy as np
        from PIL import Image
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.2f" % max(0.0, t), "-i", ruta,
                            "-frames:v", "1", "-vf", "scale=%d:%d:force_original_aspect_ratio=decrease" % (lado, lado),
                            "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "3", "-"],
                           capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
        if not r.stdout:
            return None
        return np.asarray(Image.open(io.BytesIO(r.stdout)).convert("RGB"))
    except Exception:
        return None


def medir_imagen(img):
    """{"ar": ancho/alto, "caras": [[x0, y0, x1, y1] de 0 a 1, y desde arriba], "luz": GRILLA de luz 0-1 (la mediana
    de cada celda: unas letras blancas finas encima no la suben)}."""
    import numpy as np
    h, w = img.shape[:2]
    caras_v = []
    try:
        import caras
        vistas = caras.detectar(img, alto_min=0.03)
        for x, y, cw, ch, _pts, _p in vistas + caras.mas_de_cerca(img, vistas, 0.03):       # (3305) la novia con velo también es una cara
            caras_v.append([round(max(0.0, x / w), 4), round(max(0.0, y / h), 4),
                            round(min(1.0, (x + cw) / w), 4), round(min(1.0, (y + ch) / h), 4)])
    except Exception:
        pass
    g = img.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32) / 255.0
    f, c = GRILLA
    hh, ww = (h // f) * f, (w // c) * c
    luz = np.median(g[:hh, :ww].reshape(f, hh // f, c, ww // c).transpose(0, 2, 1, 3).reshape(f, c, -1), axis=2)
    return {"ar": round(w / float(h), 4), "caras": caras_v, "luz": [[round(float(v), 3) for v in fila] for fila in luz]}


def mirar(ruta, t, leer=None):
    """Lo de medir_imagen en el segundo t de la toma (guardado: no se vuelve a mirar). leer: de dónde sacar el cuadro
    (su proxy, más liviano; la clave sigue siendo la toma). None si no se pudo leer."""
    k = _clave(ruta, t)
    with _candado:
        c = _leer()
        if k and k in c:
            return c[k]
    img = _cuadro(leer or ruta, t)
    res = medir_imagen(img) if img is not None else None
    if k and res is not None:
        with _candado:
            _leer()[k] = res
    return res


def a_pantalla(caja, ar, zoom=1.0, pan=0.0, tilt=0.0, ancho=ANCHO_PANTALLA, alto=ALTO_PANTALLA):
    """[x0, y0, x1, y1] de la toma (0-1, y desde arriba) a la pantalla (0-1, y desde ABAJO como Fusion): la toma entra
    entera en la línea de ancho x alto (encaje con franjas si no tiene su forma), agrandada por zoom y corrida por
    Pan / Tilt (píxeles de la línea; Tilt + = arriba)."""
    ar_linea = ancho / float(alto)
    sw = min(1.0, ar / ar_linea) * zoom
    sh = min(1.0, ar_linea / ar) * zoom
    dx, dy = pan / float(ancho), tilt / float(alto)
    x0, x1 = 0.5 + (caja[0] - 0.5) * sw + dx, 0.5 + (caja[2] - 0.5) * sw + dx
    arriba, abajo = 0.5 + (caja[1] - 0.5) * sh, 0.5 + (caja[3] - 0.5) * sh       # desde arriba
    return [x0, 1.0 - abajo + dy, x1, 1.0 - arriba + dy]


def _desde_pantalla(caja, ar, zoom=1.0, pan=0.0, tilt=0.0, ancho=ANCHO_PANTALLA, alto=ALTO_PANTALLA):
    """Lo contrario de a_pantalla: una caja de la pantalla (y desde abajo) a la toma (y desde arriba)."""
    ar_linea = ancho / float(alto)
    sw = min(1.0, ar / ar_linea) * zoom
    sh = min(1.0, ar_linea / ar) * zoom
    dx, dy = pan / float(ancho), tilt / float(alto)
    x0, x1 = 0.5 + (caja[0] - dx - 0.5) / sw, 0.5 + (caja[2] - dx - 0.5) / sw
    arriba = 0.5 + ((1.0 - (caja[3] - dy)) - 0.5) / sh
    abajo = 0.5 + ((1.0 - (caja[1] - dy)) - 0.5) / sh
    return [x0, arriba, x1, abajo]


def _crecer(c, k):
    w, h = c[2] - c[0], c[3] - c[1]
    return [c[0] - k * w, c[1] - k * h, c[2] + k * w, c[3] + k * h]


def _cruce(a, b):
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def caja_texto(y, alto, ancho, cx=0.5):
    """La caja de un texto con su centro en (cx, y) (y desde abajo)."""
    return [cx - ancho / 2.0 - MARGEN_TEXTO, y - alto / 2.0 - MARGEN_TEXTO,
            cx + ancho / 2.0 + MARGEN_TEXTO, y + alto / 2.0 + MARGEN_TEXTO]


def tapa(caja, caras_p):
    """Cuánto tapa la caja a las caras (de pantalla, y desde abajo): suma de la parte de cada cara tapada, pesada por
    lo grande que es (una cara grande tapada es peor que una del fondo)."""
    t = 0.0
    for c in caras_p:
        cc = _crecer(c, CARA_CRECE)
        area = max(1e-6, (cc[2] - cc[0]) * (cc[3] - cc[1]))
        t += _cruce(caja, cc) / area * min(1.0, (c[3] - c[1]) * 6.0)
    return t


def luz_bajo(caja_p, medida, zoom=1.0, pan=0.0, tilt=0.0, ancho=ANCHO_PANTALLA, alto=ALTO_PANTALLA):
    """La luz de lo claro de la toma detrás de la caja (de pantalla): la que deja por debajo a CLARO_PARTE del área
    (una camisa blanca o un pedazo de cielo debajo de unas letras las lava aunque el resto sea oscuro); None si no se
    sabe."""
    if not medida or not medida.get("luz"):
        return None
    luz = medida["luz"]
    f, c = len(luz), len(luz[0])
    x0, y0, x1, y1 = _desde_pantalla(caja_p, medida.get("ar") or 16 / 9.0, zoom, pan, tilt, ancho, alto)
    celdas = []
    for i in range(f):
        for j in range(c):
            w = max(0.0, min(x1, (j + 1.0) / c) - max(x0, j / float(c))) * max(0.0, min(y1, (i + 1.0) / f) - max(y0, i / float(f)))
            if w > 0:
                celdas.append((luz[i][j], w))
    peso = sum(w for _, w in celdas)
    if peso <= 1e-9:
        return None
    acum = 0.0
    for v, w in sorted(celdas):
        acum += w
        if acum >= CLARO_PARTE * peso:
            return v
    return celdas[-1][0]


def elegir_y(y_ahora, alto, ancho, vistas, alturas=ALTURAS, cx=0.5, alto_total=None):
    """(mejoras 1725 y 2105) La altura (centro, desde abajo) para un texto de ese alto y ancho (partes de la pantalla;
    alto_total: el del bloque entero si es más que el de sus letras, para no sacarlo del área segura).
    vistas: [(caras de pantalla, función luz(caja) -> 0-1 o None)] de los cuadros que quedan debajo del texto.
    Se queda donde está si ahí no tapa caras y el fondo no es claro. Si tapa, entre las alturas SIN caras manda la luz
    (15-dic, VISTO en DaVinci: «Te elijo hoy, mañana y siempre» bajó de la cara de la novia a su bata blanca y «hoy,
    mañana y» no se leía): nunca una clara si hay otra que no lo es (de esas, la más cerca de su sitio) y, si todas son
    claras, la de menos luz; si ninguna queda sin caras, de las que tapan menos la que menos tapa sin ser clara (si no
    hay, la que menos tapa). Si no tapa pero el fondo es claro, otra sin caras con lo claro LUZ_MEJOR más oscuro (la que
    no es clara más cerca, o la más oscura). Sobre fondo claro build_trailers enciende la sombra (_halo_claro).
    Devuelve (y, tapa_antes, tapa_despues, luz_antes, luz_despues)."""
    def medir(y):
        caja = caja_texto(y, alto, ancho, cx)
        t = sum(tapa(caja, cs) for cs, _ in vistas)
        ls = [f(caja) for _, f in vistas if f]
        ls = [x for x in ls if x is not None]
        return t, (max(ls) if ls else None)
    cand = [y_ahora] + [y for y in alturas if abs(y - y_ahora) > 0.03]
    media = max(alto, alto_total or 0.0) / 2.0
    cand = [y for y in cand if SEGURA[0] <= y - media and y + media <= SEGURA[1]] or [y_ahora]
    med = {y: medir(y) for y in cand}
    t0, l0 = med.get(y_ahora, medir(y_ahora))

    def luz(y):
        return med[y][1] if med[y][1] is not None else LUZ_CLARA - 0.01      # sin saber: ni clara ni oscura

    def de_las_libres(libres):
        oscuras = [y for y in libres if luz(y) < LUZ_CLARA]
        if oscuras:
            return min(oscuras, key=lambda y: abs(y - y_ahora))
        return min(libres, key=lambda y: (luz(y), abs(y - y_ahora)))
    mejor = y_ahora
    libres = [y for y in cand if med[y][0] <= 1e-3]
    if t0 > 1e-3:
        if libres:
            mejor = de_las_libres(libres)
        else:                                    # ninguna sin caras: de las que tapan menos, mejor una que no sea clara
            menos = [y for y in cand if med[y][0] < t0 - TAPA_MEJOR]
            no_claras = [y for y in menos if luz(y) < LUZ_CLARA]
            if no_claras or menos:
                mejor = min(no_claras or menos, key=lambda y: (round(med[y][0], 2), round(luz(y), 2), abs(y - y_ahora)))
    elif l0 is not None and l0 >= LUZ_CLARA:
        limpias = [y for y in libres if luz(y) <= l0 - LUZ_MEJOR]
        if limpias:
            mejor = de_las_libres(limpias)
    t1, l1 = med.get(mejor, (t0, l0))
    return mejor, t0, t1, l0, l1

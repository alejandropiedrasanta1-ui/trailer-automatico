# -*- coding: utf-8 -*-
"""
textos_movimiento.py - (26-dic, mejora 3101; la persona, sobre la Horizontal 2: «agrega motion graphics a los textos, un rediseño por completo»; de cuatro
bocetos eligió «el 3 con el 2, variado, que se lea bien») Las frases del video, dibujadas aquí y puestas como un clip con transparencia:

  - A MANO: la frase se escribe sola, como con pluma, y se va igual. En una o dos líneas, donde mejor se lea.
  - DETRÁS DE ELLOS: en un momento grande, la palabra fuerte de la frase («Recién CASADOS») enorme, con la gente DELANTE.

Que se lea: antes de dibujar mira lo que habrá debajo (los planos de verdad, con sus tiempos): la frase va al sitio con menos gente, más oscuro y más
liso, con más sombra cuanto más claro sea el fondo; y la palabra grande solo entra si la gente tapa TAPADO_MAX de ella como mucho, y ninguna letra
casi entera. Si algo falla, la frase sale como siempre (build_trailers.nuevo_texto).
"""
import hashlib
import json
import re
import os
import subprocess

from concurrent.futures import ThreadPoolExecutor

import rutas

VERSION = 7
MANO, FINA, GRANDE = "GreatVibes-Regular.ttf", "Montserrat-Medium.ttf", "Montserrat-SemiBold.ttf"
TAPADO_MAX, LETRA_MAX = 0.20, 0.72    # de la palabra entera, y de una sola letra
GRANDE_MIN_S, GRANDE_MAX_S = 3.2, 5.0  # lo que dura la palabra grande (dentro de UN plano: los huecos son los de su gente)
QUIETA_S = 2.9                        # lo que se queda entera una frase escrita
GRANDES_POR_VIDEO = 2
SITIOS_V = ((0.50, 0.72), (0.50, 0.25), (0.40, 0.68), (0.60, 0.68), (0.40, 0.29), (0.60, 0.29), (0.50, 0.58))      # en vertical, lejos de los botones de las redes
SITIOS = ((0.50, 0.80), (0.29, 0.76), (0.71, 0.76), (0.29, 0.27), (0.71, 0.27), (0.50, 0.24), (0.50, 0.52))
# la frase -> (a mano, la palabra grande, lo que sigue)
FUERTES = {"recién casados": ("Recién", "Casados", ""), "que la fiesta nunca termine": ("Que la", "Fiesta", "nunca termine"), "hoy y para siempre": ("Hoy y para", "Siempre", ""),
           "una noche para recordar": ("Una", "Noche", "para recordar"), "dos almas, un mismo camino": ("Dos", "Almas", "un mismo camino"), "brindemos por el amor": ("Brindemos por el", "Amor", ""),
           "un momento para siempre": ("Un momento para", "Siempre", ""), "lista para brillar": ("Lista para", "Brillar", ""), "mi primer vals": ("Mi primer", "Vals", ""),
           "mis xv años": ("Mis", "XV", "años"), "por fin, esposos": ("Por fin,", "Esposos", "")}
_YA = {"grandes": 0, "sitio": None}
PUESTOS = []                         # [(segundo, segundos, ¿a mano?, lo que tarda en escribirse)] de este video (sonido_visto le pone su lápiz)


def _chico(W, H):
    """El tamaño con que se mira lo de debajo, en el formato del video."""
    return (480, 270) if W >= H else (270, 480)


def reiniciar(vertical=False):
    del PUESTOS[:]
    _YA.update(grandes=0, sitio=None, puestos=[], vertical=bool(vertical))


def _expo(x):
    return 1.0 if x >= 1 else 0.0 if x <= 0 else 1 - 2 ** (-10 * x)


def _io(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _fuente(nombre, tam):
    from PIL import ImageFont
    return ImageFont.truetype(os.path.join(rutas.RECURSOS, "fuentes", nombre), max(8, int(round(tam * 2))))


def _letras(txt, nombre, tam, sep=0.0, gordo=0):
    """([(máscara, x)] de cada letra, ancho, dónde queda la línea de base dentro de la máscara), en píxeles de salida."""
    import numpy as np
    from PIL import Image, ImageDraw
    f = _fuente(nombre, tam)
    (sube, baja), p, x, out = f.getmetrics(), int(tam), 0.0, []
    for i, c in enumerate(txt):
        va = f.getlength(c)
        if c != " ":
            im = Image.new("L", (int(va) + 4 * p, sube + baja + 2 * p), 0)
            ImageDraw.Draw(im).text((2 * p, p), c, font=f, fill=255, stroke_width=gordo, stroke_fill=255)
            out.append((np.asarray(im.resize((im.width // 2, im.height // 2), Image.LANCZOS), np.float32) / 255, x / 2 - p))
        x += va + ((f.getlength(txt[i:i + 2]) - va - f.getlength(txt[i + 1])) if i + 1 < len(txt) else 0) + sep * tam * 2
    return out, (x - sep * tam * 2) / 2, (sube + p) / 2


def _pega(capa, m, x, y, a=1.0):
    import cv2
    import numpy as np
    x0, y0 = int(np.floor(x)), int(np.floor(y))
    m = cv2.warpAffine(m, np.float32([[1, 0, x - x0], [0, 1, y - y0]]), (m.shape[1] + 1, m.shape[0] + 1))
    (h, w), (H, W) = m.shape, capa.shape
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if X1 > X0 and Y1 > Y0:
        capa[Y0:Y1, X0:X1] = np.maximum(capa[Y0:Y1, X0:X1], m[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] * a)


def en_lineas(txt):
    """La frase en una línea, o en dos parejas si es larga (nunca acaba una en «la», «de», «y»…)."""
    if len(txt) <= 17:
        return [txt]
    p, mejor = txt.split(), None
    for k in range(1, len(p)):
        a, b = " ".join(p[:k]), " ".join(p[k:])
        if p[k - 1].lower().strip(",") in ("la", "el", "de", "y", "a", "un", "una", "por", "para", "que", "los", "en", "con", "se", "del", "mi", "tu"):
            continue
        if mejor is None or abs(len(a) - len(b)) < mejor[0]:
            mejor = (abs(len(a) - len(b)), [a, b])
    return mejor[1] if mejor else [txt]


# ---------------------------------------------------------------- lo que hay debajo
CARAS = {}                            # {cuadro de la línea: 0-1 donde hay una cara (con su aire)}, de lo último que se miró
CAJAS = {}                            # y las caras una a una: [(x0, y0, x1, y1)] de 0 a 1


def _cajas(im, minimo=0.0):
    """Las caras de ese cuadro (BGR), también las chicas del fondo (se mira a su tamaño y al doble): [(x0, y0, x1, y1)] de 0 a 1.
    minimo: lo segura que tiene que estar la red (en una toma sin nadie, unos zapatos le parecen una cara). Sin la red, ninguna."""
    import cv2
    out = []
    try:
        import caras
        red = next(v for k, v in vars(caras).items() if isinstance(v, str) and "yunet" in v.lower() and v.lower().endswith(".onnx"))
        red = red if os.path.isfile(red) else next(os.path.join(d, os.path.basename(red)) for b in (rutas.RECURSOS, rutas.DATOS) for d, _s, fs in os.walk(b) if os.path.basename(red) in fs)
        for esc, seguro in ((1.0, 0.42), (1.9, 0.5)):
            g = im if esc == 1.0 else cv2.resize(im, None, fx=esc, fy=esc, interpolation=cv2.INTER_CUBIC)
            _n, f = cv2.FaceDetectorYN.create(red, "", (g.shape[1], g.shape[0]), max(seguro, minimo)).detect(g)
            out += [(q[0] / g.shape[1], q[1] / g.shape[0], (q[0] + q[2]) / g.shape[1], (q[1] + q[3]) / g.shape[0]) for q in ([] if f is None else f)]
    except Exception:
        pass
    return [tuple(float(v) for v in c) for c in out]


def _caras(im, cajas=None):
    """Dónde hay caras en ese cuadro, con su pelo y su cuello: 0-1, del tamaño del cuadro."""
    import numpy as np
    H, W = im.shape[:2]
    m = np.zeros((H, W), np.float32)
    for x0, y0, x1, y1 in (_cajas(im) if cajas is None else cajas):
        w, h = x1 - x0, y1 - y0
        m[max(0, int((y0 - 0.6 * h) * H)):max(0, int((y1 + 0.35 * h) * H)), max(0, int((x0 - 0.4 * w) * W)):max(0, int((x1 + 0.4 * w) * W))] = 1.0
    return m


def _recorte(zoom, mw, mh):
    """El trozo que se ve de una toma acercada en la línea, para ffmpeg."""
    z, pan, tilt = zoom or (1.0, 0.0, 0.0)
    if z <= 1.005 and abs(pan) < 1 and abs(tilt) < 1:
        return ""
    w, h, e = mw / max(1.0, z), mh / max(1.0, z), min(mw, mh) / 1080.0
    x, y = min(mw - w, max(0.0, (mw - w) / 2 - pan * e / z)), min(mh - h, max(0.0, (mh - h) / 2 + tilt * e / z))
    return ",crop=%d:%d:%d:%d,scale=%d:%d" % (int(w) // 2 * 2, int(h) // 2 * 2, int(x), int(y), mw, mh)


def _a_la_vez():
    """Cuántos planos se miran juntos: tres; en un equipo modesto, uno."""
    try:
        import rendimiento
        return 1 if rendimiento.liviano() else max(1, min(3, (os.cpu_count() or 4) // 4))
    except Exception:
        return 1


def _debajo(planos, cuadros, fps, W=480, H=270, gente=True):
    """[(gris 0-1, gente 0-1, ¿el sitio de la gente es exacto?)] de la línea en esos cuadros. planos: [{a, b, ruta, s0, vel, limpio}]. De cada toma se
    saca UNA vez el trozo, en pequeño (abrir el original por cada cuadro eran 2 s cada uno)."""
    import shutil
    import tempfile
    import cv2
    import numpy as np
    por, visto, (mw, mh) = {}, {}, (1024, 576) if W >= H else (576, 1024)
    for c in cuadros:
        k = next((i for i, q in enumerate(planos) if q["a"] <= c < q["b"]), None)
        por.setdefault(k, []).append(c)
    tmp = tempfile.mkdtemp(prefix="texto_")

    def uno(i, cs):
        p = planos[i]
        ts = [p["s0"] + (c - p["a"]) / float(fps) * p["vel"] for c in cs]
        t0, chico = max(0.0, min(ts) - 0.4), os.path.join(tmp, "%d.mp4" % i)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % t0, "-t", "%.3f" % (max(ts) - t0 + 0.4), "-i", p["ruta"], "-an", "-vf",
                        "fps=30,scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d%s" % (mw, mh, mw, mh, _recorte(p.get("zoom"), mw, mh)), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", "-g", "8",
                        "-pix_fmt", "yuv420p", chico], capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
        o = subprocess.run(["ffmpeg", "-v", "error", "-i", chico, "-vf", "scale=%d:%d:flags=area" % (W, H), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA).stdout
        g = np.frombuffer(o, np.uint8)
        g = g[:g.size // (W * H * 3) * (W * H * 3)].reshape(-1, H, W, 3)
        r = [max(0.0, t - t0) for t in ts]
        A = {}
        if gente and len(g):
            try:
                import recorte
                A = recorte.alfas(chico, r, previos=0) or {}
            except Exception:
                A = {}
        for c, t in zip(cs, r):
            a = A.get(t)
            a = np.zeros((H, W), np.float32) if a is None else cv2.resize(np.asarray(a, np.float32), (W, H), interpolation=cv2.INTER_AREA)
            im = g[min(len(g) - 1, int(round(t * 30)))] if len(g) else None
            if im is not None and len(r) <= 10:             # (a tamaño grande: las caras de los invitados del fondo son chicas)
                q = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", chico, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                                                 capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA).stdout, np.uint8)
                q = q.reshape(mh, mw, 3) if q.size == mh * mw * 3 else im
                CAJAS[c] = _cajas(q, 0.0 if p.get("gente", True) else 0.8)
                CARAS[c] = cv2.resize(_caras(q, CAJAS[c]), (W, H), interpolation=cv2.INTER_AREA)
                if CAJAS[c] or p.get("gente", True):         # (en un detalle sin nadie, lo recortado es el ramo o los zapatos: no tiene cabeza)
                    CARAS[c] = np.maximum(CARAS[c], _cabezas(a))
                if p["limpio"] == 0.5:                       # (con un efecto encima puede moverse un poco)
                    CARAS[c] = cv2.dilate(CARAS[c], np.ones((15, 15), np.uint8))
            visto[c] = (cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255 if im is not None else np.full((H, W), 0.5, np.float32), a, p["limpio"] if A else False)
    try:
        with ThreadPoolExecutor(_a_la_vez()) as ex:            # (27-dic) los planos, a la vez: casi todo es esperar a ffmpeg
            list(ex.map(lambda x: uno(*x), [(i, cs) for i, cs in por.items() if i is not None]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return [visto.get(c) or (np.full((H, W), 0.5, np.float32), np.zeros((H, W), np.float32), False) for c in cuadros]


# ---------------------------------------------------------------- las dos composiciones
def _cabezas(a):
    """La parte de arriba de cada persona recortada: donde está su cabeza aunque la red de caras no la vea (de lado, de espaldas, lejos)."""
    import cv2
    import numpy as np
    m, (n, et, st, _c) = np.zeros_like(a), cv2.connectedComponentsWithStats((a > 0.45).astype(np.uint8))
    for i in range(1, n):
        x, y, w, h, s = st[i]
        if s > 60:
            alto = int(max(6, min(h * 0.45, w * 0.9)))
            m[max(0, y - 4):y + alto][et[max(0, y - 4):y + alto] == i] = 1.0
    return cv2.dilate(m, np.ones((9, 9), np.uint8))


def _a_mano(txt, vistas, W, H, caras=()):
    """Dónde y cómo va la frase escrita: {capas: [máscara de cada línea], x: [(desde, hasta)], fuerza}."""
    import cv2
    import numpy as np
    k, lineas, vert = min(W, H) / 1080.0, en_lineas(txt), H > W
    tam = (232 if len(txt) <= 14 else 206 if len(lineas) == 1 else 184) * k
    L = [_letras(x, MANO, tam, gordo=2) for x in lineas]
    ancho = max(a for _m, a, _b in L)
    while ancho > W * 0.80:
        tam *= 0.93
        L = [_letras(x, MANO, tam, gordo=2) for x in lineas]
        ancho = max(a for _m, a, _b in L)
    paso, corre = tam * 0.86, (tam * 0.42 if len(L) == 2 else 0.0)          # la segunda línea, un poco a la derecha: como se escribe
    todo_w, todo_h = ancho + corre, tam * 0.62 + paso * (len(L) - 1)
    mejor = None
    # (26-dic, la persona: «el texto tapa caras») una cara no se tapa NUNCA, tampoco las del fondo: el sitio que roce una no vale; sin ninguno, no hay frase
    tapa = np.maximum.reduce([x for x in caras if x is not None]) if any(x is not None for x in caras) else None
    for sx, sy, dx in [(x, y, d) for x, y in (SITIOS_V if vert else SITIOS) for d in (0.0, -0.06, 0.06, -0.12, 0.12)]:
        cx = min(W * 0.95 - todo_w / 2, max(W * 0.05 + todo_w / 2, (sx + dx) * W))
        cy = min(H * (0.80 if vert else 0.91) - todo_h / 2, max(H * (0.13 if vert else 0.11) + todo_h / 2, sy * H))
        q, luz = 0.02 * abs(dx) / 0.06, 0.0
        if tapa is not None:
            h, w = tapa.shape
            z = tapa[max(0, int((cy - todo_h * 0.80) / H * h)):int((cy + todo_h * 0.80) / H * h), max(0, int((cx - todo_w / 2) / W * w) - 5):int((cx + todo_w / 2) / W * w) + 6]
            if z.size and z.max() > 0.25:
                continue
        for g, a, _l in vistas:
            h, w = g.shape
            y0, y1, x0, x1 = [int(v) for v in ((cy - todo_h * 0.62) / H * h, (cy + todo_h * 0.62) / H * h, (cx - todo_w / 2) / W * w, (cx + todo_w / 2) / W * w)]
            zg, za = g[max(0, y0):y1, max(0, x0):x1], a[max(0, y0):y1, max(0, x0):x1]
            if zg.size:
                q += (2.2 * np.maximum(0, zg - 0.42).mean() + 0.9 * za.mean() + 0.8 * cv2.Laplacian(zg, cv2.CV_32F).std() * 2.0) / len(vistas)
                luz += float(np.percentile(zg, 80)) / len(vistas)
        q += (0.05 if (sx, sy) == _YA["sitio"] else 0.0) + (0.10 if sy == 0.52 else 0.0)
        if mejor is None or q < mejor[0]:
            mejor = (q, cx, cy, (sx, sy), luz)
    if mejor is None:
        return None
    _q, cx, cy, sitio, luz = mejor
    _YA["sitio"] = sitio
    capas, tramos = [], []
    for n, (ms, a, base) in enumerate(L):
        x0 = cx - todo_w / 2 + (corre if n else 0.0) if len(L) == 2 else cx - a / 2
        y = cy - todo_h / 2 + tam * 0.50 + n * paso
        c = np.zeros((H, W), np.float32)
        for m, x in ms:
            _pega(c, m, x0 + x, y - base)
        capas.append(c)
        tramos.append((x0 - 0.30 * tam, x0 + a + 0.45 * tam, y))
    return {"capas": capas, "x": tramos, "tam": tam, "nota": _q, "fuerza": float(min(0.88, max(0.45, 0.45 + (luz - 0.35) * 0.95))), "luz": luz, "sitio": sitio, "lineas": lineas}


def al_doble(que, W, H, e):
    """Lo mismo que decidió _a_mano o _detras para un video de W x H, para dibujarlo `e` veces más grande: el mismo sitio, el mismo grosor y los mismos tiempos,
    con las letras hechas a ese tamaño (27-dic: en un video en 4K, DaVinci agrandaba las de 1080)."""
    import numpy as np
    if e == 1:
        return que
    q = dict(que)
    if "capas" in que:
        q.update(capas=[], x=[(a * e, b * e, y * e) for a, b, y in que["x"]], tam=que["tam"] * e)
        for txt, (a, _b, y) in zip(que["lineas"], q["x"]):
            ms, _an, base = _letras(txt, MANO, q["tam"], gordo=2 * e)
            c = np.zeros((H * e, W * e), np.float32)
            for m, x in ms:
                _pega(c, m, a + 0.30 * q["tam"] + x, y - base)
            q["capas"].append(c)
        return q
    ms, an, base = _letras(que["gran"], GRANDE, 330 * min(W, H) / 1080.0 * e)
    q.update(letras=ms, an=an, base=base, cy=que["cy"] * e, alto=que["alto"] * e)
    return q


def _detras(partes, vistas, W, H, caras=(), cajas=()):
    """La palabra grande, donde la gente menos la tapa, y todo SIN una cara debajo: ni de la palabra (salvo la de quien va delante de ella), ni de lo
    escrito a mano, ni de la línea fina (26-dic, VISTO en el armado real: «nunca termine» caía sobre un invitado). None si no hay dónde."""
    import cv2
    import numpy as np
    mano, gran, fino = partes
    vert, k, (ch, cw) = H > W, min(W, H) / 1080.0, vistas[0][0].shape
    ex, ey = cw / float(W), ch / float(H)
    ms, an, base = _letras(gran.upper(), GRANDE, 330 * k)
    z = min(1.18, W * (0.92 if W > H else 0.84) / an)      # (27-dic, VISTO: «CASADOS» casi tocaba las orillas del vertical) en un celular, con aire a los lados
    alto = 0.70 * 330 * k * z
    am = _letras(mano, MANO, 172 * k, gordo=2)[1]
    af = _letras(fino.upper(), FINA, 30 * k, 0.42, 1)[1] if fino else 0

    def toca(lado, largo, y0, y1):
        x0 = (W * 0.065 if lado == "izq" else W * 0.935 - largo) - 12 * k
        a, b, c, d = max(0, int(y0 * ey)), max(1, int(y1 * ey) + 1), max(0, int(x0 * ex)), int((x0 + largo + 24 * k) * ex) + 1
        return any(x is not None and x[a:b, c:d].size and x[a:b, c:d].max() > 0.2 for x in caras)

    def pisa(toda):                              # una cara del fondo (de quien no va delante) bajo una letra grande
        for (_g, a, _l), cj in zip(vistas, cajas):
            for x0, y0, x1, y1 in cj or ():
                w, h = x1 - x0, y1 - y0
                nucleo = a[max(0, int(y0 * ch)):int(y1 * ch) + 1, max(0, int(x0 * cw)):int(x1 * cw) + 1]
                if nucleo.size and nucleo.mean() > 0.5:
                    continue
                s = (slice(max(0, int((y0 - 0.4 * h) * ch)), max(1, int((y1 + 0.2 * h) * ch) + 1)), slice(max(0, int((x0 - 0.25 * w) * cw)), max(1, int((x1 + 0.25 * w) * cw) + 1)))
                if toda[s].size and (toda[s] * (1 - a[s])).max() > 0.25:
                    return True
        return False
    mejor = None
    for cy in ((0.21, 0.25, 0.29, 0.34, 0.40, 0.66) if vert else (0.32, 0.36, 0.42, 0.48, 0.54)):
        cubre, peor, toda = 0.0, 0.0, np.zeros((ch, cw), np.float32)
        for m, x in ms:
            capa = np.zeros((H, W), np.float32)
            _pega(capa, cv2.resize(m, None, fx=z, fy=z), W / 2 - an * z / 2 + x * z, cy * H + alto / 2 - base * z)
            c = cv2.resize(capa, (cw, ch), interpolation=cv2.INTER_AREA)
            toda = np.maximum(toda, c)
            t = float(np.mean([(c * a).sum() / (c.sum() + 1e-6) for _g, a, _l in vistas]))
            cubre += t / len(ms)
            peor = max(peor, t)
        q = cubre + abs(cy - (0.29 if vert else 0.42)) * 0.25
        if cubre > TAPADO_MAX or peor > LETRA_MAX or (mejor is not None and q >= mejor[0]) or pisa(cv2.dilate(toda, np.ones((3, 9), np.uint8))):
            continue
        y_m, y_f = cy * H - alto / 2 - 30 * k, cy * H + alto / 2 + 74 * k
        z1, z2 = max(0, int((cy * H - 259 * k) * ey)), max(1, int((cy * H - 108 * k) * ey))
        claro = {l: float(np.mean([g[z1:z2, s].mean() + a[z1:z2, s].mean() for g, a, _l in vistas])) for l, s in (("izq", slice(int(0.0625 * cw), int(0.417 * cw))), ("der", slice(int(0.583 * cw), int(0.9375 * cw))))}
        for l in (("izq", "der") if claro["izq"] <= claro["der"] + 0.12 else ("der", "izq")):
            otro = "der" if l == "izq" else "izq"
            f = next((x for x in (otro, l) if not fino or not toca(x, af, y_f - 40 * k, y_f + 14 * k)), None)
            if f is not None and not toca(l, am, y_m - 150 * k, y_m + 45 * k):
                mejor = (q, cy, cubre, peor, l, f)
                break
    if mejor is None:
        return None
    _q, cy, cubre, peor, lado, fl = mejor
    return {"gran": gran.upper(), "letras": ms, "an": an, "base": base, "z": z, "cy": cy * H, "alto": alto, "tapado": cubre, "peor": peor, "mano": mano, "fino": fino, "lado": lado, "fino_lado": fl,
            "luz": float(np.mean([np.percentile(g[max(0, int((cy * H - 259 * k) * ey)):max(2, int((cy * H + 130 * k) * ey))], 75) for g, _a, _l in vistas]))}


def _encima(C, A, gris, a):
    """Suma una capa (transparencia recta, en gris) por encima de lo que hay."""
    n = a + A * (1 - a)
    return (gris * a + C * A * (1 - a)) / (n + 1e-6), n


def en_orden(hacer, n, hilos=4):
    """hacer(0), hacer(1)… hacer(n - 1), en su orden y calculando `hilos` a la vez (numpy y OpenCV sueltan el candado mientras trabajan)."""
    import collections
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max(1, min(hilos, (os.cpu_count() or 4) // 2))) as ex:
        cola = collections.deque()
        for f in range(n):
            cola.append(ex.submit(hacer, f))
            if len(cola) > hilos:
                yield cola.popleft().result()
        while cola:
            yield cola.popleft().result()


def dibujar(que, n, fps, W, H, sale, huecos=None):
    """El clip con transparencia (ProRes 4444). que: lo de _a_mano o _detras; huecos: función cuadro -> gente (0-1) que va delante. Solo calcula la
    zona del texto, y los cuadros en que nada se mueve se repiten (la pantalla entera en cada cuadro: 67 s por frase; así, 3)."""
    import cv2
    import numpy as np
    k, dur, escrito = min(W, H) / 1080.0, n / float(fps), "capas" in que
    gordo = 2 * max(1, int(round(k)))                    # (el engorde de la letra es de 1 px en 1080: en 4K, de 2)
    if escrito:
        ys, m_ = [y for _a, _b, y in que["x"]], 150 * k
        R = (int(max(0, min(ys) - que["tam"] - m_)), int(min(H, max(ys) + que["tam"] * 0.6 + m_)), int(max(0, min(a for a, _b, _y in que["x"]) - m_)), int(min(W, max(b for _a, b, _y in que["x"]) + m_)))
        dl = [min(1.5, max(0.75, 0.30 + (b - a) / (W * 0.62))) for a, b, _y in que["x"]]
        ini = [0.08] + [0.08 + dl[0] * 0.80] * (len(dl) - 1)
        capas = [c[R[0]:R[1], R[2]:R[3]] for c in que["capas"]]
        quieto = (max(i + d for i, d in zip(ini, dl)) + 0.05, dur - 0.72)
    else:
        mano, am, bm = _letras(que["mano"], MANO, 172 * k, gordo=gordo)
        fino, af, bf = _letras(que["fino"].upper(), FINA, 30 * k, 0.42, gordo // 2) if que["fino"] else ([], 0, 0)
        x_m, y_m = W * 0.065 if que["lado"] == "izq" else W * 0.935 - am, que["cy"] - que["alto"] / 2 - 30 * k
        R = (int(max(0, y_m - 230 * k)), int(min(H, que["cy"] + que["alto"] / 2 + 150 * k)), 0, W)
        capa_m = np.zeros((R[1] - R[0], W), np.float32)
        for m, x in mano:
            _pega(capa_m, m, x_m + x, y_m - bm - R[0])
        grandes = [(cv2.resize(m, None, fx=que["z"], fy=que["z"], interpolation=cv2.INTER_AREA if que["z"] < 1 else cv2.INTER_CUBIC), x * que["z"]) for m, x in que["letras"]]
        quieto = (9e9, 0)
    h, w = R[1] - R[0], R[3] - R[2]
    X, Y = np.arange(R[2], R[3], dtype=np.float32)[None, :], np.arange(R[0], R[1], dtype=np.float32)[:, None]
    lienzo = np.zeros((H, W, 4), np.uint8)

    def blur(m, s):
        return cv2.resize(cv2.GaussianBlur(cv2.resize(m, (w // 4, h // 4), interpolation=cv2.INTER_AREA), (0, 0), max(0.6, s / 4.0)), (w, h))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "%dx%d" % (W, H), "-r", "%g" % fps, "-i", "-", "-c:v", "prores_ks",
                          "-profile:v", "4444", "-pix_fmt", "yuva444p10le"] + (["-qscale:v", "9"] if k > 1 else []) + ["-vendor", "apl0", sale + ".parte.mov"],
                         stdin=subprocess.PIPE, creationflags=rutas.SIN_VENTANA)

    def cuadro(f):
        """La zona del texto en ese cuadro (gris con transparencia), o None si es la misma que la de antes."""
        t = f / float(fps)
        if f and quieto[0] < t < quieto[1]:
            return None
        C, A, va = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32), _io((t - (dur - 0.70)) / 0.62)
        if escrito:
            capa, luz, r, s = np.zeros((h, w), np.float32), None, 50 * k, que["fuerza"]
            for c, (a, b, y), d, i0 in zip(capas, que["x"], dl, ini):
                q, xi = _io((t - i0) / d), X + (Y - y) * 0.28
                capa = np.maximum(capa, c * np.clip((a + q * (b - a + r) - xi) / r, 0, 1) * (1 - np.clip((a + va * (b - a + r) - xi) / r, 0, 1)))
                if 0.02 < q < 0.97:                                  # la luz de la pluma
                    luz = np.exp(-(((X - a - q * (b - a) + 8 * k) ** 2 + (Y - y + 26 * k) ** 2) / (2 * (30 * k) ** 2))) * 0.30
            C, A = _encima(C, A, 6.0, np.minimum(0.92, blur(capa, 46 * k) * 1.12 * s + blur(capa, 9 * k) * 1.5 * s))
            if luz is not None:
                C, A = _encima(C, A, 246.0, luz)
            C, A = _encima(C, A, 252.0, capa)
        else:
            tras = np.zeros((h, w), np.float32)
            for i, (m, x) in enumerate(grandes):                      # sube desde su propia base, letra a letra, y camina despacio
                e = _expo((t - 0.10 - i * 0.045) / 0.85)
                _pega(tras, m, W / 2 - que["an"] * que["z"] / 2 + x + (t - dur / 2) * 7 * k, que["cy"] + que["alto"] / 2 - que["base"] * que["z"] + (1 - e) * que["alto"] * 1.08 - R[0], min(1.0, e * 2))
            tras[max(0, int(que["cy"] + que["alto"] / 2 + 8 * k) - R[0]):] = 0
            tras *= 1 - va
            C, A = _encima(C, A, 6.0, np.minimum(0.6, blur(tras, 26 * k) * (0.22 + 0.45 * max(0.0, que["luz"] - 0.45))))
            C, A = _encima(C, A, 250.0, tras * 0.96)
            if huecos is not None:
                A = A * (1 - huecos(f)[R[0]:R[1]])                    # la gente, delante
            capa = capa_m * np.clip((x_m - 60 * k + _io((t - 0.62) / 0.85) * (am + 170 * k) - X) / (46 * k), 0, 1) * (1 - va)
            if fino:
                c2, x_f = np.zeros((h, w), np.float32), W * 0.935 - af if que["fino_lado"] == "der" else W * 0.065
                for i, (m, x) in enumerate(fino):
                    e = _io((t - 1.05 - i * 0.02) / 0.45)
                    _pega(c2, m, x_f + x, que["cy"] + que["alto"] / 2 + 74 * k - bf + (1 - e) * 14 * k - R[0], e * (1 - va))
                capa = np.maximum(capa, c2)
            s = min(0.85, max(0.42, 0.42 + (que["luz"] - 0.35) * 0.9))
            C, A = _encima(C, A, 6.0, np.minimum(0.9, blur(capa, 30 * k) * 1.12 * s + blur(capa, 8 * k) * 1.5 * s))
            C, A = _encima(C, A, 252.0, capa)
        C = np.clip(C, 0, 255).astype(np.uint8)
        return cv2.merge([C, C, C, np.clip(A * 255, 0, 255).astype(np.uint8)])
    for z in en_orden(cuadro, n):
        if z is not None:
            lienzo[R[0]:R[1], R[2]:R[3]] = z
        p.stdin.write(memoryview(lienzo).cast("B"))
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("no se pudo escribir el texto")
    os.replace(sale + ".parte.mov", sale)


def _candidatos(planos, a, d, minimo, vale=None):
    """Los planos donde podría ir esa frase: el suyo y los del mismo momento, sin acercar y con tiempo; primero donde menos gente hay, y luego los más cercanos."""
    suyo = max(planos, key=lambda q: min(q["b"], a + d) - max(q["a"], a))
    lejos = lambda q: abs((q["a"] + q["b"]) / 2.0 - a - d / 2.0)
    out = [q for q in planos if q["limpio"] and q["b"] - q["a"] >= minimo and q.get("mom") == suyo.get("mom") and (vale is None or vale(q["a"] + 4, q["a"] + 4 + minimo)) and
           not any(q["a"] < y + 150 and q["b"] > x - 150 for x, y in _YA.setdefault("puestos", []))]
    return sorted(out, key=lejos)[:5]


def hacer(txt, a, d, planos, fps, W=1920, H=1080, vale=None, e=1):
    """_hacer, con la red que recorta a la gente abierta UNA vez para toda la frase (recorte.abierta)."""
    import recorte
    with recorte.abierta():
        return _hacer(txt, a, d, planos, fps, W, H, vale, e)


def _hacer(txt, a, d, planos, fps, W=1920, H=1080, vale=None, e=1):
    """{mov, a, n, estilo, dice} de la frase que iba en los cuadros [a, a+d), dentro de UN plano y sin tapar una cara; None si no hay dónde. planos: ver _debajo.
    e: se decide todo en W x H y se dibuja e veces más grande (2 en un video en 4K)."""
    import cv2
    import numpy as np
    carpeta = os.path.join(rutas.DATOS, "textos_mov")
    os.makedirs(carpeta, exist_ok=True)

    def ruta(que):
        return os.path.join(carpeta, hashlib.md5(json.dumps([VERSION, txt, que, W * e, H * e, fps], sort_keys=True).encode("utf-8")).hexdigest() + ".mov")

    def mira(i0, n, xs, ademas=(), ya=None):
        cs = sorted({i0 + int(n * x) for x in xs} | set(ademas))
        v = [ya[c] for c in cs] if ya and all(c in ya for c in cs) else _debajo(planos, cs, fps, *chico)
        return (v, [CARAS.get(c) for c in cs], [CAJAS.get(c) for c in cs]) if all(x[2] for x in v) else None

    def escrita(v):
        antes = _YA["sitio"]
        q = _a_mano(txt, v[0], W, H, v[1])
        _YA["sitio"] = antes
        return q
    partes = FUERTES.get(txt.strip().strip("«»\"“”.").lower())
    entera = int((1.1 + 0.7 * len(en_lineas(txt)) + QUIETA_S + 0.7) * fps)
    vert, chico = H > W, _chico(W, H)
    minimo = int((3.3 if len(en_lineas(txt)) == 1 else 4.4) * fps)       # (27-dic, VISTO en el de 1 min) escribirse, leerse y borrarse: con menos, no da tiempo
    grandes, frases = [], []
    rapida = (0.08, 0.5, 0.92)
    van = [(p, p["a"] + 4, int(min(p["b"] - 7 - p["a"], entera))) for p in _candidatos(planos, a, d, int((2.6 if vert else 3.3) * fps), vale)]
    cs_ = sorted({i0 + int(n * x) for _p, i0, n in van for x in rapida})
    ya = dict(zip(cs_, _debajo(planos, cs_, fps, *chico))) if cs_ else {}                    # (27-dic) todos de una vez: a la vez y con la red ya abierta
    for p, i0, n in van:                                                                    # una mirada rápida a cada plano…
        v = mira(i0, n, rapida, ya=ya)
        if v is None:
            continue
        if partes and _YA["grandes"] < _YA.get("tope_g", GRANDES_POR_VIDEO) and all(x[2] is True for x in v[0]):
            q = _detras(partes, v[0], W, H, v[1], v[2])
            if q is not None:
                grandes.append((q["tapado"] + 0.002 * abs(i0 - a) / fps, i0, int(min(n, GRANDE_MAX_S * fps)), p))
        q = escrita(v) if n >= minimo else None
        if q is not None:
            frases.append((q["nota"] + 1.2 * float(np.mean([x[1].mean() for x in v[0]])) + 0.004 * abs(i0 - a) / fps, i0, n, p))
    for grande, lista in ((True, grandes), (False, frases)):       # …y la mejor, de verdad: nueve momentos, y si en uno roza una cara, la siguiente
        for _t, i0, n, p in sorted(lista, key=lambda x: x[0]):
            v = mira(i0, n, (0.03, 0.15, 0.27, 0.38, 0.5, 0.62, 0.73, 0.85, 0.97))
            q = None if v is None else _detras(partes, v[0], W, H, v[1], v[2]) if grande else escrita(v)
            if q is None:
                continue
            _YA["puestos"].append((i0, i0 + n))
            vistas_ = "%d caras miradas, ninguna debajo" % max([len(x or ()) for x in v[2]] or [0])
            if not grande:
                _YA["sitio"] = q["sitio"]
                sale = ruta(["mano", [round(x) for x in q["x"][0]], round(q["fuerza"], 2), n])
                if not os.path.isfile(sale):
                    dibujar(al_doble(q, W, H, e), n, fps, W * e, H * e, sale)
                return {"mov": sale, "a": i0, "n": n, "estilo": "a mano", "dice": vistas_}
            sale = ruta(["detras", p["ruta"], round(p["s0"], 2), round(p["vel"], 3), i0 - p["a"], n, round(q["cy"], 1), q["lado"], q["fino_lado"]])
            if not os.path.isfile(sale):
                cs = list(range(0, n, 3)) + [n - 1]
                ge = [x[1] for x in _debajo(planos, [i0 + c for c in cs], fps, W // 2, H // 2)]

                def huecos(f):
                    j = min(len(cs) - 2, f // 3)
                    w = (f - cs[j]) / float(max(1, cs[j + 1] - cs[j]))
                    return cv2.resize(np.clip(ge[j] * (1 - w) + ge[j + 1] * w, 0, 1), (W * e, H * e))
                dibujar(al_doble(q, W, H, e), n, fps, W * e, H * e, sale, huecos)
            _YA["grandes"] += 1
            return {"mov": sale, "a": i0, "n": n, "estilo": "detrás de ellos", "dice": "tapada un %d %%; %s" % (round(q["tapado"] * 100), vistas_)}
    # (27-dic, mejora 3102) en un reel los planos duran 1 o 2 s: la frase cruza los cortes, y se mira también justo después de cada uno
    n = max(minimo, min(int(d), entera))
    for corre in (0.0, 0.6, -0.6, 1.4, -1.4, -2.7, 2.7):
        i0 = int(a + corre * fps)
        if i0 < 0 or i0 + n > planos[-1]["b"] or not (vale is None or vale(i0, i0 + n)) or any(i0 < y + 90 and i0 + n > x - 90 for x, y in _YA["puestos"]):
            continue
        v = mira(i0, n, (0.03, 0.18, 0.34, 0.5, 0.66, 0.82, 0.97), [q["a"] + 2 for q in planos if i0 < q["a"] < i0 + n])
        q = None if v is None else escrita(v)
        if q is not None:
            _YA["puestos"].append((i0, i0 + n))
            _YA["sitio"] = q["sitio"]
            sale = ruta(["mano", [round(x) for x in q["x"][0]], round(q["fuerza"], 2), n])
            if not os.path.isfile(sale):
                dibujar(al_doble(q, W, H, e), n, fps, W * e, H * e, sale)
            return {"mov": sale, "a": i0, "n": n, "estilo": "a mano", "dice": "cruza %d cortes; %d caras miradas, ninguna debajo" % (sum(i0 < q_["a"] < i0 + n for q_ in planos), max([len(x or ()) for x in v[2]] or [0]))}
    return None


def _limpio(x, it):
    """¿Se sabe dónde cae cada cosa en ese plano? True: tal cual, o acercado con el zoom del clip (_zoom lo repite aquí); 0.5: lleva un efecto encima, que
    lo mueve poco (vale para lo escrito a mano, con más margen); False: no se sabe."""
    try:
        w, h = float(it.get("ancho_visto") or it.get("ancho") or 0), float(it.get("alto_visto") or it.get("alto") or 0)
        if not h or abs(w / h - (9 / 16.0 if _YA.get("vertical") else 16 / 9.0)) > 0.02 or it.get("tipo") == "foto" or abs(float(x.GetProperty("RotationAngle") or 0)) > 0.001:
            return False
        if abs(float(x.GetProperty("ZoomX") or 1) - float(x.GetProperty("ZoomY") or 1)) > 0.01 or not 0.99 <= float(x.GetProperty("ZoomX") or 1) <= 2.0:
            return False
        return 0.5 if x.GetFusionCompCount() else True
    except Exception:
        return False


def _zoom(x):
    """(cuánto se acerca, pan, tilt) de ese clip, en px de la línea."""
    try:
        return tuple(float(x.GetProperty(k) or v) for k, v in (("ZoomX", 1.0), ("Pan", 0.0), ("Tilt", 0.0)))
    except Exception:
        return 1.0, 0.0, 0.0


def _su_carpeta(mp, root):
    for nombre in ("06 EFECTOS", "TEXTOS EN MOVIMIENTO"):
        root = next((f for f in root.GetSubFolderList() or [] if (f.GetName() or "").upper() == nombre), None) or mp.AddSubFolder(root, nombre) or root
    return root


def _memoria(clave=None, r=None):
    """Lo ya decidido para una frase sobre los mismos planos (rearmar no lo vuelve a mirar). Con r, lo guarda."""
    p = os.path.join(rutas.DATOS, "textos_mov", "hechos.json")
    try:
        with open(p, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        m = {}
    if r is None:
        return m.get(clave)
    m[clave] = r
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".parte", "w", encoding="utf-8") as f:
        json.dump(dict(list(m.items())[-400:]), f, ensure_ascii=False)
    os.replace(p + ".parte", p)


GENTE = re.compile(r"\b(novi[oa]|mujer|hombre|persona|niñ|invitad|gente|pareja|festejad|quinceañer|maquillador|madre|padre|mam[aá]|pap[aá]|abuel|señor|joven|jóven|dama|chambel|"
                   r"sacerdote|pastor|cura|amig|famili|grupo|banda|cantante|músic|music|bail|manos?|alguien|cortejo|oficiante|meser|camarer|fot[oó]gr|animador)")


def _hay_gente(it):
    """¿Sale alguien en esa toma? Solo es un detalle (zapatos, ramo, anillos) si no se reconoció a nadie Y lo que vio la IA no nombra a nadie: con «caras» vacío
    había 30 tomas de una boda, varias con invitados de cara pequeña (MEDIDO el 27-dic)."""
    if it.get("caras") is None or it["caras"]:
        return True
    ia = it.get("ia") or {}
    dice = " ".join([str(ia.get("escena") or "")] + [str(x) for x in ia.get("etiquetas") or []]).lower()
    cosa = r"\b(zapat\w*|tacones|ramo|vestido|velo|anillos?|corona|tiara|aretes|joyas?|perfume|liga|detalles?|accesorios?)( \w+)? (de|para) (la |una |su )?(novia|quinceañera|festejada)"
    return not str(ia.get("escena") or "").strip() or bool(GENTE.search(re.sub(cosa, " ", dice)))


def con(como_siempre, root, carpeta_de, con_toma, fps, log=print, vertical=False, vale=None, total=0.0):
    """La función que pone cada texto, con la misma firma que build_trailers.nuevo_texto."""
    reiniciar(vertical)
    _YA.update(tope_g=1 if vertical else 4 if total >= 480 else GRANDES_POR_VIDEO, tope=2 if vertical and 0 < total < 60 else 99)     # (en un reel, dos como mucho: el texto cansa)
    planos, (W, H) = [], (1080, 1920) if vertical else (1920, 1080)

    def poner(tl, mp, png, pt, a, d, nombre, p1, p2, frase, fps_):
        if p2 or not (frase or str(nombre).startswith("TEXTO GRACIAS")):      # (las gracias también: VISTO en la Horizontal 1, encima de los invitados)
            return como_siempre(tl, mp, png, pt, a, d, nombre, p1, p2, frase, fps_)
        st = tl.GetStartFrame()
        if not planos:
            for x, it, s0, dur in con_toma:
                i, j = x.GetStart() - st, x.GetEnd() - st
                planos.append({"a": i, "b": j, "ruta": it.get("ruta"), "s0": float(s0), "vel": float(dur) * fps / max(1.0, float(j - i)), "limpio": _limpio(x, it), "mom": it.get("momento"), "gente": _hay_gente(it), "zoom": _zoom(x)})
            planos.sort(key=lambda q: q["a"])
        try:
            if len(_YA["puestos"]) >= _YA["tope"]:
                return False
            import preajuste
            e = preajuste.doble(tl, vertical)
            clave = hashlib.md5(json.dumps([VERSION, p1, int(a), int(d), W * e, fps, _YA["grandes"], _YA["puestos"], [[q["a"], q["b"], q["ruta"], round(q["s0"], 2), round(q["vel"], 3), q["limpio"], q["zoom"]]
                                                                                                                  for q in planos]]).encode("utf-8")).hexdigest()
            r = _memoria(clave)
            if r and (r.get("no") or os.path.isfile(r.get("mov") or "")):
                r = None if r.get("no") else r
                if r:
                    _YA["puestos"].append((r["a"], r["a"] + r["n"]))
                    _YA["grandes"] += r["estilo"] != "a mano"
            else:
                r = hacer(p1, int(a), int(d), planos, fps, W, H, vale, e)
                _memoria(clave, r or {"no": True})
            if r is None:
                log("  plantilla: «%s» no sale: no hay un plano donde no tape una cara." % p1)
                return False
            antes = mp.GetCurrentFolder()
            mp.SetCurrentFolder((carpeta_de or _su_carpeta)(mp, root))
            c = (mp.ImportMedia([r["mov"]]) or [None])[0]
            if antes:
                mp.SetCurrentFolder(antes)
            y = c and mp.AppendToTimeline([{"mediaPoolItem": c, "startFrame": 0, "endFrame": r["n"] - 1, "mediaType": 1, "trackIndex": pt, "recordFrame": st + r["a"]}])
            if not y:
                raise RuntimeError("DaVinci no puso el clip")
            log("  plantilla: «%s» %s a los %.1f s (%s)." % (p1, r["estilo"], r["a"] / float(fps), r["dice"]))
            PUESTOS.append((r["a"] / float(fps), r["n"] / float(fps), r["estilo"] == "a mano", min(2.4, 0.9 + 0.8 * (len(en_lineas(p1)) - 1) + 0.012 * len(p1))))
            return True
        except Exception as ex:
            log("  Aviso: «%s» sale con el texto de siempre (%s)." % (p1, str(ex)[:140]))
            return como_siempre(tl, mp, png, pt, a, d, nombre, p1, p2, frase, fps_)
    return poner

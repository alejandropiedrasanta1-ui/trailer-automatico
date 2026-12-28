# -*- coding: utf-8 -*-
"""
graficos_mov.py - (27-dic, mejoras 3107 y 3108; la persona: «agrega más motion graphics… a las plantillas») Gráficos en movimiento para las plantillas,
sin una palabra más: el texto cansa, el movimiento no.

  MARCO (3108)     una línea fina que se dibuja sola alrededor de la imagen, con un icono de línea en medio (dos anillos en la ceremonia, dos copas en la
                   fiesta, un corazón o una corona en los preparativos), y se va como vino. Uno por capítulo, en un plano tranquilo y sin texto.
  TRES A LA VEZ (3107)  en la fiesta de un video horizontal, tres instantes distintos entran uno tras otro al golpe de la canción, en tres columnas.
                   Ahí caben ENTERAS las tomas verticales, que en un video horizontal se veían cortadas a un tercio.
  EN LOS LARGOS    (27-dic; la persona: «Falta el 15 y 30 y 45 minutos que tenga todo esto verdad») lo mismo en los videos de 15, 30 y 45 min que arma
                   build_trailers (de_largo): solo donde manda la música, nunca sobre lo que va en vivo, un baile, un vals o alguien hablando.

Todo se dibuja aquí (numpy y OpenCV) en un clip con transparencia (ProRes 4444), como los textos en movimiento, y va en su pista encima de las tomas.
"""
import hashlib
import itertools
import json
import math
import os
import re
import subprocess

import rutas

VERSION = 6
PISTA = "GRAFICOS"
BLANCO = (246.0, 248.0, 250.0)        # (BGR) blanco apenas cálido
MARGEN = 0.062                        # del lado corto: lo que el marco se mete hacia dentro
GRUESO = 0.0030                       # del lado corto: la línea
ICONO = 0.112                         # del lado corto: el alto del icono
MARCO_S = (3.0, 5.2)                  # lo que dura el marco: lo que dure su plano, entre esto
ENTRA_S, SALE_S = 1.05, 0.62
POR_VIDEO = 3                         # marcos por video; en un reel, uno
AIRE_S = 0.6                          # aire con un texto
TRES_COLUMNAS_S = (2.9, 4.6)          # lo que duran las tres columnas
HUECO = 0.0065                        # del ancho: lo que separa las columnas
NOTA_TRES = 7                         # la nota que la IA le puso al instante de cada columna, como poco
SEPARA_S = 1.5                        # de lo que ya sale de esa toma
MIRADAS = 6                           # las veces que se busca la cara en el trozo de una columna
CARA_MIN = 0.075                      # …y lo alta que tiene que ser (parte del alto de la toma)
ELLA_SUMA = 1.5                       # que la de la columna sea ella (la novia), si se sabe cuál de los dos es
AIRE_ZOOM = 1.06                      # el acercamiento lento de cada columna
# los videos largos
LARGO_MARCO_S = (2.7, 5.2)            # lo que dura un marco
LARGO_CADA_S = 170.0                  # y de uno a otro, al menos esto (uno cada tres o cuatro minutos, como mucho)
LARGO_ANTES_S = 100.0                 # si su escena va en vivo (los votos), en el plano que la presenta: el más cercano, hasta esto antes
LARGO_TRES_S = (2.9, 5.6)             # lo que duran las tres columnas: ahí los planos son más largos
LARGO_TRES_CADA = 900.0               # una vez por cada tanto de video (15 min, una; 30, dos; 45, tres)…
LARGO_TRES_LEJOS_S = 60.0             # …y nunca más cerca que esto
LARGO_RITMO = 1.5                     # lo que suma que lo de debajo vaya cortado al ritmo (el final de la fiesta), que es donde más lucen
LARGO_MIRA = (150, 12)                # los instantes en los que se busca la cara: cuántos y de cada toma (hay que llenar hasta tres veces)
LARGO_GUSTA = 10.0                    # (VISTO en el de 45: una invitada a contraluz y un cantante quemado por el foco) lo que vale una columna, como poco: la nota de su
#                                       instante más lo que se les ve la cara a los novios. Mejor una vez menos que con cualquiera
LARGO_OTRA_VEZ_S = 150.0              # sin tres instantes sin estrenar, vale uno que se vio hace más de esto
LARGO_ESCENA = {"MAQUILLAJE": ("preparativos",), "IGLESIA": ("votos y anillos", "ceremonia"), "FIESTA": ("brindis",)}      # la de cada icono
BAILES = re.compile(r"baile|vals|coreograf|hora loca", re.I)      # sobre un baile no va un marco


def _mejora(n):
    return rutas.mejora(n)


def _doble(tl, vertical=False):
    """2 si ese video sale en 4K (se dibuja al doble, con el mismo aspecto); si no, 1."""
    import preajuste
    return preajuste.doble(tl, vertical)


def _expo(x):
    x = max(0.0, min(1.0, x))
    return 1.0 if x >= 1.0 else 1.0 - 2.0 ** (-10.0 * x)


def _io(x):
    x = max(0.0, min(1.0, x))
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


# ---------------------------------------------------------------- los iconos: trazos en una caja de 100 x 100
def _circulo(cx, cy, r, a0=-90.0, vuelta=360.0, n=90):
    return [(cx + r * math.cos(math.radians(a0 + vuelta * i / n)), cy + r * math.sin(math.radians(a0 + vuelta * i / n))) for i in range(n + 1)]


def _curva(*p, n=40):
    """Una Bézier cúbica (o varias pegadas: 4, 7, 10… puntos)."""
    out = []
    for k in range(0, len(p) - 1, 3):
        a, b, c, d = p[k:k + 4]
        for i in range(n + 1 if k == 0 else n):
            t = (i if k == 0 else i + 1) / float(n)
            u = 1 - t
            out.append(tuple(u ** 3 * a[j] + 3 * u * u * t * b[j] + 3 * u * t * t * c[j] + t ** 3 * d[j] for j in (0, 1)))
    return out


def _girado(pts, cx, cy, g):
    c, s = math.cos(math.radians(g)), math.sin(math.radians(g))
    return [(cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c) for x, y in pts]


def _copa(x, g):
    """Una copa de champán de perfil, girada g grados."""
    t = [_curva((x - 11, 12), (x - 12, 38), (x - 8, 52), (x, 54), (x + 8, 52), (x + 12, 38), (x + 11, 12)), [(x - 11, 12), (x + 11, 12)],
         [(x, 54), (x, 84)], [(x - 11, 86), (x + 11, 86)], [(x - 11.3, 27), (x + 11.3, 27)]]
    return [_girado(q, x, 60, g) for q in t]


ICONOS = {
    # dos anillos enlazados, el de ella con su piedra
    "anillos": [_circulo(36, 58, 25, 200), _circulo(66, 58, 25, -20, -360), [(57, 31), (62, 22), (70, 22), (75, 31), (66, 41), (57, 31)], [(57, 31), (75, 31)]],
    "copas": _copa(30, 14) + _copa(70, -14) + [[(50, 2), (50, 9)], [(41, 5), (44, 11)], [(59, 5), (56, 11)]],
    "corazon": [_curva((50, 86), (18, 62), (6, 46), (6, 32), (6, 16), (20, 8), (32, 10), (41, 11), (47, 18), (50, 26)),
                _curva((50, 86), (82, 62), (94, 46), (94, 32), (94, 16), (80, 8), (68, 10), (59, 11), (53, 18), (50, 26))],
    "corona": [[(12, 76), (6, 30), (29, 54), (50, 16), (71, 54), (94, 30), (88, 76), (12, 76)], [(14, 86), (86, 86)], _circulo(50, 11, 4), _circulo(5, 25, 4), _circulo(95, 25, 4)],
    "estrella": [[(50 + (40 if i % 2 == 0 else 15) * math.sin(math.radians(i * 36)), 50 - (40 if i % 2 == 0 else 15) * math.cos(math.radians(i * 36))) for i in range(11)]],
    # una paloma de un solo trazo (la ceremonia de un bautizo o unos XV)
    "paloma": [_curva((8, 34), (26, 30), (38, 38), (48, 50), (58, 30), (74, 16), (94, 12), (90, 34), (80, 48), (68, 56), (70, 72), (54, 84), (34, 80), (40, 74), (42, 70), (40, 64),
                      (28, 60), (16, 50), (8, 34))],
}


def icono_de(momento, tipo):
    """Qué icono lleva el marco de cada capítulo, según el evento."""
    m, boda = str(momento or "").upper(), str(tipo or "").lower().startswith("boda")
    if m == "IGLESIA":
        return "anillos" if boda else "paloma"
    if m == "FIESTA":
        return "copas" if boda else "estrella"
    return "corazon" if boda or str(tipo or "").lower() not in ("xv", "quince", "cumpleanos", "cumpleaños") else "corona"


def _trazo(lienzo, pts, q, grueso, desde=0.0):
    """Dibuja de `desde` a `q` (0-1) del largo de la línea, con suavizado."""
    import cv2
    import numpy as np
    if q <= desde + 1e-4 or len(pts) < 2:
        return
    p = np.asarray(pts, np.float64)
    l = np.concatenate([[0.0], np.cumsum(np.hypot(*(p[1:] - p[:-1]).T))])
    a, b = desde * l[-1], q * l[-1]
    en = lambda s: np.array([np.interp(s, l, p[:, 0]), np.interp(s, l, p[:, 1])])
    v = np.vstack([en(a)[None], p[(l > a) & (l < b)], en(b)[None]])
    cv2.polylines(lienzo, [np.round(v * 16).astype(np.int32)], False, 255, max(1, int(round(grueso))), cv2.LINE_AA, 4)


def _del_marco(W, H, abajo=True):
    """Los dos trazos del marco: salen de los lados del icono y se juntan enfrente. Devuelve (trazos, centro del icono)."""
    c = min(W, H)
    m, hueco, x0 = MARGEN * c, ICONO * c * 0.86, W / 2.0
    y_i, y_o = (H - m, m) if abajo else (m, H - m)
    izq = [(x0 - hueco, y_i), (m, y_i), (m, y_o), (x0, y_o)]
    der = [(x0 + hueco, y_i), (W - m, y_i), (W - m, y_o), (x0, y_o)]
    return [izq, der], (x0, y_i)


def cuadro_marco(t, dur, W, H, icono, abajo=True, S=None):
    """La capa (0-1) del marco en el segundo t. S: a cuántas veces su tamaño se dibuja (para que la línea fina no tiemble). En 4K, a su tamaño: es el MISMO
    lienzo de donde sale el de 1080, sin encoger."""
    import cv2
    import numpy as np
    k = min(W, H)
    S = S or (1 if k > 1080 else 2)
    capa = np.zeros((H * S, W * S), np.uint8)
    lados, (cx, cy) = _del_marco(W, H, abajo)
    sale = _io((t - (dur - SALE_S)) / SALE_S)
    q = _io((t - 0.18) / ENTRA_S)
    for pts in lados:
        _trazo(capa, [(x * S, y * S) for x, y in pts], q, GRUESO * k * S, sale)
    trazos, e = ICONOS.get(icono) or ICONOS["corazon"], ICONO * k / 100.0
    largo = [sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(p, p[1:])) for p in trazos]
    va, suma = _io(t / (ENTRA_S * 0.9)), float(sum(largo)) or 1.0
    antes = 0.0
    for p, l in zip(trazos, largo):                  # cada trazo, detrás del anterior, pisándose un poco
        a, b = 0.72 * antes / suma, 0.72 * antes / suma + 0.28 + 0.72 * l / suma
        antes += l
        x = max(0.0, min(1.0, (va - a) / max(1e-6, b - a)))
        _trazo(capa, [((cx + (px - 50) * e) * S, (cy + (py - 50) * e) * S) for px, py in p], x, GRUESO * k * S * 1.05, _io((t - (dur - SALE_S)) / (SALE_S * 0.8)))
    return (capa if S == 1 else cv2.resize(capa, (W, H), interpolation=cv2.INTER_AREA)).astype(np.float32) / 255.0


def _escribir(W, H, fps, sale):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "%dx%d" % (W, H), "-r", "%g" % fps, "-i", "-", "-c:v", "prores_ks",
                             "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-qscale:v", "9", "-vendor", "apl0", sale + ".parte.mov"], stdin=subprocess.PIPE,
                            creationflags=rutas.SIN_VENTANA)


def _cerrar(p, sale):
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("no se pudo escribir el gráfico")
    os.replace(sale + ".parte.mov", sale)


def _pintar(lienzo, c, donde, k):
    """La capa c (0-1) en blanco sobre el lienzo, con una sombra muy leve para que se lea sobre un vestido blanco; solo en las zonas `donde` [(y0, y1, x0, x1)],
    que tienen que llevar dentro todo lo dibujado (en 4K, la pantalla entera eran 0,5 s por cuadro)."""
    import cv2
    import numpy as np
    for y0, y1, x0, x1 in donde:
        q = c[y0:y1, x0:x1]
        h, w = q.shape
        s = cv2.resize(cv2.GaussianBlur(cv2.resize(q, (w // 4, h // 4), interpolation=cv2.INTER_AREA), (0, 0), 2.4 * k), (w, h))
        q = q * 0.96
        a = q + np.minimum(0.45, s * 1.5) * (1 - q)
        r = q / np.maximum(a, 1e-6)
        lienzo[y0:y1, x0:x1] = cv2.merge([np.minimum(255.0, BLANCO[0] * r), np.minimum(255.0, BLANCO[1] * r), np.minimum(255.0, BLANCO[2] * r), a * 255.0]).astype(np.uint8)


def _orilla(W, H, k):
    """Las zonas donde cae el marco, con su sombra y su icono: arriba y abajo enteras, y los dos lados. A múltiplos de 4."""
    c = min(W, H)
    m = MARGEN * c + 48 * k
    y, x = int(math.ceil((m + ICONO * c / 2.0) / 8)) * 8, int(math.ceil(m / 8)) * 8
    return [(0, y, 0, W), (H - y, H, 0, W), (y, H - y, 0, x), (y, H - y, W - x, W)]


def dibujar_marco(n, fps, W, H, sale, icono, abajo=True):
    """El clip del marco: se dibuja solo, se queda quieto y se va como vino."""
    import numpy as np
    dur, p, quieto = n / float(fps), _escribir(W, H, fps, sale), False
    lienzo, k = np.zeros((H, W, 4), np.uint8), min(W, H) / 1080.0
    donde = _orilla(W, H, k)
    for f in range(n):
        t = f / float(fps)
        if not (quieto and ENTRA_S + 0.25 < t < dur - SALE_S - 0.02):
            _pintar(lienzo, cuadro_marco(t, dur, W, H, icono, abajo), donde, k)
            quieto = ENTRA_S + 0.2 < t < dur - SALE_S - 0.02
        p.stdin.write(memoryview(lienzo).cast("B"))
    _cerrar(p, sale)


# ---------------------------------------------------------------- tres a la vez
def _columna(vertical, ancho, alto):
    """La parte del ancho de la toma que se ve en una columna de ancho x alto."""
    return min(1.0, (ancho / float(alto)) / (9 / 16.0 if vertical else 16 / 9.0))


def _seguir(v, a, dur, ancho, alto, vt, ps, tipo, suya=False):
    """([x], cuánto gusta) por dónde va la columna (centro 0-1 en MIRADAS momentos del trozo) siguiendo a los novios o a la festejada, con lo que ya usa el
    video vertical (vertical.medir y vertical.camino: su cara reconocida, sin partir ninguna). (None, 0) si no se le ve la cara casi todo el trozo. suya: solo vale la de ps."""
    import numpy as np
    ver = v.get("horizontal") is False
    m = vt.medir(v, a, dur, ps, tipo, ia=False)
    filas = list((m or {}).get("caras") or [])
    if len(filas) < 3:
        return None, 0.0
    suyas = [max([c[4] for c in q if c[5]] or [0.0]) for q in filas]
    todas = [max([c[4] for c in q] or [0.0]) for q in filas]
    n = float(len(filas))
    es_de_ella = sum(1 for x in suyas if x >= CARA_MIN) / n
    grande = sum(1 for x in todas if x >= 1.7 * CARA_MIN) / n
    if es_de_ella < 0.6 and (suya or grande < 0.8):
        return None, 0.0
    cam = None if ver else vt.camino(m, _columna(ver, ancho, alto), dur)
    if cam is None:
        xs = [0.5] * MIRADAS
        if not ver:
            return None, 0.0
    elif cam.get("t"):
        xs = [float(x) for x in np.interp([(k + 0.5) * dur / MIRADAS for k in range(MIRADAS)], [float(t) - (a if cam["t"][0] >= a - 0.01 else 0.0) for t in cam["t"]], cam["c"])]
    else:
        xs = [float(cam["fija"])] * MIRADAS
    # (VISTO: la cámara se iba y la columna acababa en un hombro) la cara, dentro de la columna casi todo el trozo y también al final
    parte, ts = _columna(ver, ancho, alto), [float(t) for t in m.get("t") or []]
    ts = [t - (a if ts[0] >= a - 0.01 else 0.0) for t in ts]
    cx = np.interp(ts, [(k + 0.5) * dur / MIRADAS for k in range(MIRADAS)], xs)
    dentro = [any((c[5] or not suya and c[4] >= 1.7 * CARA_MIN) and c[4] >= 0.8 * CARA_MIN and c[1] >= x - parte / 2 - 0.012 and c[2] <= x + parte / 2 + 0.012 for c in q) for q, x in zip(filas, cx)]
    if sum(dentro) < 0.8 * len(dentro) or not any(dentro[-2:]) or not any(dentro[:2]):
        return None, 0.0
    return xs, 2.5 * es_de_ella + min(3.0, 14.0 * sorted(todas)[len(todas) // 2])


def _acaba_en_cara(v, a, dur, xs, ancho=(1920 - 2 * HUECO * 1920) / 3.0, alto=1080):
    """(27-dic; VISTO en el de 45 min, a los 36:26: la columna acababa en el pecho del novio) ¿Hay una cara dentro de la columna en el último instante que se
    ve? Mira tres cuadros de su medio segundo final y pide dos, uno de ellos el último o el de antes. Sin la red de caras, no se sabe: sí."""
    import caras
    import vertical as vt
    if not caras.disponible():
        return True
    parte, bien = _columna(v.get("horizontal") is False, ancho, alto), []
    for _t, img in vt._cuadros(vt._fuente(v), max(0.0, a + dur - 0.56), 0.75, 3):
        h, w = img.shape[:2]
        x = float(xs[-1])
        bien.append(any(float(c[3]) >= 0.8 * CARA_MIN * h and c[0] / w >= x - parte / 2 - 0.02 and (c[0] + c[2]) / w <= x + parte / 2 + 0.02 for c in caras.detectar(img, vt.CARA_MIN)))
    return sum(bien) >= 2 or not bien


def _que_acaban_bien(elige, acaba):
    """Lo que da elige(las que no) —{sitio: ([(toma, segundo, [centros])], segundos)}—, otra vez hasta que todas sus columnas acaben en una cara."""
    mal, visto = set(), {}
    while True:
        van = elige(mal)
        for t, dura in (van.values() if acaba else ()):
            for v, a, xs in t:
                k = (v["ruta"], a, round(dura, 2))
                if k not in visto:
                    visto[k] = acaba(v, a, dura, xs)
                if not visto[k]:
                    mal.add(k)
        if not any((v["ruta"], a, round(dura, 2)) in mal for t, dura in van.values() for v, a, _xs in t):
            return van


def elegir_tres(items, puestos, dur, sirve, tipo="boda", todos=(), W=1920, H=1080, log=None):
    """[(toma, segundo, [centros])] tres instantes de la fiesta que no salen ya, de tomas distintas, con la cara dentro de la columna de principio a fin, o
    None. items: las tomas de la fiesta de verdad; puestos: [(ruta, a, b)] lo que ya se ve; sirve(v, a, b): ¿está nítido ese trozo?; todos: el
    material entero (de ahí sale cómo son los novios)."""
    buenos = caben_en_columna(items, puestos, dur, sirve, tipo, todos, W, H)
    elegir_tres.vistos = [(round(c[0], 1), c[1].get("nombre"), round(c[2], 1)) for c in buenos]
    out = _que_acaban_bien(lambda mal: {0: (_tres_de([c for c in buenos if (c[1]["ruta"], c[2], round(dur, 2)) not in mal], dur), dur)},
                           _acaba_en_cara)[0][0]
    if len(out) < 3:
        if log:
            log("  plantilla: sin las tres imágenes a la vez: solo hay %d instantes de fiesta que quepan en una columna." % len(out))
        return None
    return [out[1], out[0], out[2]]                  # la mejor, en medio


def _cual_es_ella(todos):
    """(boda) 0 o 1: cuál de los dos que más salen es la novia: a la que más se ve en los preparativos. None si no está claro, o si solo hay una."""
    cuenta, antes = {}, {}
    for it in todos:
        for n in set(it.get("caras") or ()):
            cuenta[n] = cuenta.get(n, 0) + 1
            antes[n] = antes.get(n, 0) + (it.get("momento") == "MAQUILLAJE")
    dos = sorted(cuenta, key=lambda n: -cuenta[n])[:2]
    a, b = ([antes[n] for n in dos] + [0, 0])[:2]
    return None if len(dos) < 2 or max(a, b) < 5 or max(a, b) < 1.5 * min(a, b) else int(b > a)


def caben_en_columna(items, puestos, dur, sirve, tipo="boda", todos=(), W=1920, H=1080, cuantos=36, por_toma=3, ella=None, celda=None):
    """[(cuánto gusta, toma, segundo, [centros], ¿es ella?)] los instantes de NOTA_TRES o más, nítidos y sin estrenar, en los que la cara cabe en una columna de
    principio a fin, el mejor primero. Mira los `cuantos` de más nota, hasta `por_toma` de cada toma. ella: cuál de los dos es la novia (_cual_es_ella): si se
    sabe, primero se la busca a ella, y ¿es ella? lo dice su cara; si no, None (lo dirá lo que la IA escribió). celda: (ancho, alto) si no es una de tres columnas."""
    from concurrent.futures import ThreadPoolExecutor
    import vertical as vt
    ps = vt.protas(todos or items, tipo)
    (an, al), cand = celda or ((W - 2 * HUECO * W) / 3.0, H), []
    for v in items:
        ia = v.get("ia") or {}
        for q, x in (ia.get("instantes_dicho") or {}).items():
            try:
                t, nota, dice = float(q), float(x[0]), str(x[1] if len(x) > 1 else "")
            except (TypeError, ValueError, IndexError):
                continue
            a = min(max(0.3, t - dur / 2.0), float(v.get("dur") or 0.0) - dur - 0.3)
            if nota < NOTA_TRES or a < 0.2 or re.search(r"de espaldas|botella|bebida|cerveza|bebiendo", dice, re.I) or not sirve(v, a, a + dur) or \
                    any(r == v.get("ruta") and a < y + SEPARA_S and a + dur > z - SEPARA_S for r, z, y in puestos):
                continue
            cand.append((nota + (1.0 if v.get("horizontal") is False else 0.0) + 0.5 * bool(v.get("prota")), v, a))
    vistos, mirar = {}, []
    for nota, v, a in sorted(cand, key=lambda c: -c[0]):
        if vistos.get(v["ruta"], 0) < por_toma and len(mirar) < cuantos:
            vistos[v["ruta"]] = vistos.get(v["ruta"], 0) + 1
            mirar.append((nota, v, a))

    def uno(c):
        try:
            if ella is not None and len(ps) > 1:
                xs, gusta = _seguir(c[1], c[2], dur, an, al, vt, [ps[ella]], tipo, True)
                if xs:
                    return xs, gusta + ELLA_SUMA, True
            return _seguir(c[1], c[2], dur, an, al, vt, ps, tipo) + ((False if ella is not None and len(ps) > 1 else None),)
        except Exception:
            return None, 0.0, None
    with ThreadPoolExecutor(4) as ex:
        hecho = list(ex.map(uno, mirar))
    return sorted(((nota + gusta, v, a, xs, suya) for (nota, v, a), (xs, gusta, suya) in zip(mirar, hecho) if xs), key=lambda c: -c[0])


def _tres_de(buenos, dur, sin_ella=3):
    """[(toma, segundo, [centros])] hasta tres de los que caben: de tomas distintas y, si se puede, de escenas distintas; ella, en dos como poco (si no hay con
    qué, hasta `sin_ella` columnas sin ella)."""
    sabe = {(c[1]["ruta"], c[2]): c[4] for c in buenos if len(c) > 4 and c[4] is not None}

    def con_ella(v, a):
        """¿Sale ella (o los dos)? Lo dice su cara en la columna; si no se sabe cuál es, el instante; si no, la escena."""
        if (v["ruta"], a) in sabe:
            return sabe[(v["ruta"], a)]
        dicho = [str(x[1]) for q, x in ((v.get("ia") or {}).get("instantes_dicho") or {}).items() if a - 0.5 <= float(q) <= a + dur + 0.5 and len(x) > 1]
        return bool(re.search(r"novia|novios|pareja|quincea|festejad", " ".join(dicho or [str((v.get("ia") or {}).get("escena") or "")]), re.I))
    out = []
    for escena_distinta, solos in ((True, 0), (True, 1), (False, 1), (False, sin_ella)):      # (VISTO: el novio solo en las tres) ella, en dos como poco
        for v, a, xs in (c[1:4] for c in buenos):
            n_e = ((v.get("der") or {}).get("escena") or {}).get("n")
            if not con_ella(v, a) and sum(1 for o in out if not con_ella(o[0], o[1])) >= solos:
                continue
            if len(out) < 3 and v["ruta"] not in [o[0]["ruta"] for o in out] and not (
                    escena_distinta and n_e is not None and n_e in [((o[0].get("der") or {}).get("escena") or {}).get("n") for o in out]):
                out.append((v, a, xs))
    return out


def dibujar_tres(tres, n, fps, W, H, sale, golpes=(0.0, 0.5, 1.0)):
    """Tres columnas que entran una tras otra (la de en medio, desde arriba) en esos segundos, siguen a su gente, respiran un poco y se van en el corte."""
    import cv2
    import numpy as np
    g = int(round(HUECO * W)) // 2 * 2
    an = (W - 2 * g) // 3
    xs, dur = [0, an + g, 2 * (an + g)], n / float(fps)
    lee, tam, donde = [], [], []
    for v, a, cx in tres:
        ver = v.get("horizontal") is False
        parte = _columna(ver, an, H)
        w2 = int(math.ceil(an * AIRE_ZOOM / parte / 2.0)) * 2
        h2 = int(round(w2 * (16 / 9.0 if ver else 9 / 16.0) / 2.0)) * 2
        tam.append((w2, h2))
        ts = [(k + 0.5) * dur / len(cx) for k in range(len(cx))]
        x = np.interp(np.arange(n) / float(fps), ts, cx)
        s = max(3, int(0.45 * fps))                  # la columna no salta de una mirada a otra: se desliza
        nucleo = np.exp(-0.5 * (np.arange(-3 * s, 3 * s + 1) / float(s)) ** 2)
        x = np.convolve(np.pad(x, 3 * s, mode="edge"), nucleo / nucleo.sum(), "valid")
        # de una toma acostada solo se lee lo que la columna llega a enseñar (en 4K, la toma entera eran 28 MB por cuadro y columna)
        i0, wl, fx, corta, iw = 0.0, w2, 1.0, "", int(v.get("ancho") or 0)
        if not ver and iw >= 1280 and iw > int(v.get("alto") or iw):
            r, bordes = iw / float(w2), [max(0.0, min(w2 - an, q * w2 - an / 2.0)) for q in x]
            c0 = max(0, int((min(bordes) - 8) * r) // 2 * 2)
            cw = min(iw - c0, int((max(bordes) + an * AIRE_ZOOM + 8) * r - c0) // 2 * 2 + 2)
            i0, wl, corta = c0 / r, int(round(cw / r)), ",crop=%d:ih:%d:0" % (cw, c0)
            fx = wl * r / cw                         # (el redondeo de su ancho, para que nada se corra ni medio píxel)
        donde.append((x, parte, i0, wl, fx))
        lee.append(subprocess.Popen(["ffmpeg", "-v", "error", "-ss", "%.3f" % a, "-t", "%.3f" % (dur + 0.5), "-i", v["ruta"], "-an", "-vf",
                                     "fps=%g%s,scale=%d:%d:flags=lanczos" % (fps, corta, wl, h2), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                                    stdout=subprocess.PIPE, creationflags=rutas.SIN_VENTANA))
    p = _escribir(W, H, fps, sale)
    ult = [None] * 3
    try:
        for f in range(n):
            t, lienzo = f / float(fps), np.zeros((H, W, 4), np.uint8)
            for i in range(3):
                (w2, h2), (_x, _p, i0, wl, fx) = tam[i], donde[i]
                b = lee[i].stdout.read(wl * h2 * 3)
                if len(b) == wl * h2 * 3:
                    ult[i] = np.frombuffer(b, np.uint8).reshape(h2, wl, 3)
                if t < golpes[i] - 1e-6 or ult[i] is None:
                    continue
                e = _expo((t - golpes[i]) / 0.62)
                z = 1.0 + (AIRE_ZOOM - 1.0) * (0.15 + 0.85 * min(1.0, (t - golpes[i]) / max(0.5, dur - golpes[i])))
                ch = min(h2, h2 / z)                 # lo que se ve de alto y de ancho, acercándose despacio
                cw = ch * an / float(H)
                x0 = (max(0.0, min(w2 - cw, donde[i][0][f] * w2 - cw / 2.0)) - i0) * fx
                cw *= fx
                y0 = (h2 - ch) * (0.5 if tres[i][0].get("horizontal") is False else 0.35)
                M = np.array([[an / cw, 0, -x0 * an / cw], [0, H / ch, -y0 * H / ch]], np.float32)
                col = cv2.warpAffine(ult[i], M, (an, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                corre = int(round((1.0 - e) * H)) * (-1 if i == 1 else 1)      # la de en medio baja; las otras suben
                ya, yb = max(0, corre), min(H, H + corre)
                if yb > ya:
                    lienzo[ya:yb, xs[i]:xs[i] + an, :3] = col[ya - corre:yb - corre]
                    lienzo[ya:yb, xs[i]:xs[i] + an, 3] = 255
            for j, x in enumerate((an, 2 * an + g)):     # las líneas blancas entre columnas crecen con cada una que entra
                q = int(round(_expo((t - golpes[j + 1]) / 0.7) * H / 2.0)) if t >= golpes[j + 1] else 0
                if q > 0:
                    lienzo[H // 2 - q:H // 2 + q, x:x + g] = (int(BLANCO[0]), int(BLANCO[1]), int(BLANCO[2]), 255)
            p.stdin.write(memoryview(lienzo).cast("B"))
    finally:
        for q in lee:
            try:
                q.kill()
            except Exception:
                pass
    _cerrar(p, sale)


# ---------------------------------------------------------------- en la línea
def _carpeta():
    d = os.path.join(rutas.DATOS, "textos_mov")
    os.makedirs(d, exist_ok=True)
    return d


def _hecho(clave, hacer):
    """El clip ya dibujado con esa clave, o recién hecho."""
    f = os.path.join(_carpeta(), "graf_" + hashlib.md5(json.dumps([VERSION] + list(clave)).encode("utf-8")).hexdigest() + ".mov")
    if not os.path.isfile(f):
        hacer(f)
    return f


# cada marco, sobre lo que su icono dice: los anillos en los votos, las copas en el brindis (VISTO: «copas» sobre la bendición en la casa no cuadra)
DONDE = {"IGLESIA": ("votos y anillos", "ceremonia", "salida de la iglesia", "entrada a la iglesia"), "FIESTA": ("brindis", "vals", "primer baile", "baile", "pastel"),
         "MAQUILLAJE": ("preparativos",)}


def de_plantilla(ar, tl, mp, root, info, fps, con_toma, tipo, items, log=print, nombre=""):
    """Los gráficos de una plantilla automática ya armada: mira qué se ve en cada plano, busca su sitio y los pone. [(que, segundo, segundos, [golpes])]."""
    import graficos_mas as gma
    import reparto
    import textos_movimiento
    st, vertical = tl.GetStartFrame(), bool(info.get("vertical", True))
    W, H = (1080, 1920) if vertical else (1920, 1080)
    textos_movimiento._YA["vertical"] = vertical
    planos, ocupa = [], []
    for x, it, s0, dur in con_toma:
        n_e = ((it or {}).get("der") or {}).get("escena") or {}
        casa = it.get("momento") == "FIESTA" and n_e.get("nombre") in reparto.ANTES
        planos.append({"a": x.GetStart() - st, "b": x.GetEnd() - st, "mom": "CASA" if casa else it.get("momento"), "escena": n_e.get("nombre"), "ruta": it.get("ruta"),
                       "s0": float(s0), "dur": float(dur), "it": it, "nota": reparto._dicho(it, float(s0) + float(dur) / 2.0 - 0.5), "foto": it.get("tipo") == "foto", "x": x})
    planos.sort(key=lambda q: q["a"])
    for t in range(2, int(tl.GetTrackCount("video") or 1) + 1):
        for x in tl.GetItemListInTrack("video", t) or []:
            ocupa.append((x.GetStart() - st, x.GetEnd() - st))
    for h in info.get("planos") or []:
        if h.get("foto_intro"):
            ocupa.append((int(float(h["ini"]) * fps), int(float(h["fin"]) * fps)))
    aire = int(AIRE_S * fps)
    libre = lambda a, b: all(b <= p - aire or a >= q + aire for p, q in ocupa)
    # el avance del principio no lleva marco: ahí el día aún no va en orden
    orden = {m: k for k, m in enumerate(ar.ORDEN_DIA)}
    ini, visto = 0, [q for q in planos if q["mom"] in orden]
    for k in range(1, len(visto)):
        if orden[visto[k]["mom"]] < orden[visto[k - 1]["mom"]]:
            ini = visto[k]["a"]
    tres, mas, marcos, t_f = None, [], [], ar.entra_la_fiesta(info)
    suyos, total = [q for q in planos if q["a"] >= ini], max([q["b"] for q in planos] or [0])
    orden_g, caben, n_marcos, n_anillos = gma.reparto_corto(vertical, total / float(fps), int((re.findall(r"\d+", str(info.get("nombre") or "")) or ["0"])[-1]), total / float(fps) - float(t_f or 0) if t_f else 0.0)
    clip_de = lambda q: gma.como_sale(q["x"], q["it"], q["s0"], q["dur"], fps)      # noqa: E731

    def ya():
        return [(t["desde"], t["desde"] + t["n"]) for t in ([tres] if tres else [])] + [(g["a"], g["a"] + g["n"]) for g in mas]

    def cabe(a, b):
        """Sin un texto encima, y lejos de los demás gráficos."""
        return libre(a, b) and all(b <= p - gma.SEPARA_S * fps or a >= q + gma.SEPARA_S * fps for p, q in ya())
    for que in list(orden_g):
        faltan = caben - len(ya()) - len(marcos)
        if faltan <= 0:
            break
        if que == "si no":                           # el segundo de la fiesta, solo si el primero no encontró con qué
            if tres or any(g["que"] == "mosaico" for g in mas):
                orden_g = [x for x in orden_g if x not in ("tres", "mosaico")]
        elif que == "tres" and que in orden_g and not tres and not vertical and _mejora(3107) and t_f is not None:
            tres = _donde_tres(planos, info, t_f, fps, cabe, items, tipo, W, H, log)
        elif que == "mosaico" and que in orden_g and _mejora(3161) and t_f is not None and not any(g["que"] == que for g in mas):
            de_fiesta = [v for v in items if v.get("tipo") == "video" and v.get("momento") == "FIESTA" and not v.get("descartar") and v.get("ruta") and
                         (reparto._del_dia(v) or ("",))[0] not in reparto.ANTES and os.path.isfile(v["ruta"]) and not (vertical and v.get("horizontal", True))]
            mas += gma.mosaicos(suyos, cabe, fps, float(t_f) * fps + 4.0 * fps, total - 3.0 * fps, de_fiesta, tipo, W, H, _golpes_de_la_linea(info, fps), 1, todos=items, log=log)
        elif que == "monograma" and _mejora(3162):
            mas += gma.monogramas(suyos, cabe, fps, W, H, nombre, tipo, clip_de, log=log)
        elif que == "anillo" and _mejora(3160):
            for _k in range(min(n_anillos, faltan)):
                mas += gma.anillos(suyos, cabe, fps, W, H, clip_de, 1, log=log)
        elif que == "marco" and _mejora(3108):
            marcos = donde_marcos(suyos, cabe, fps, vertical, total / float(fps))[:min(n_marcos if mas else POR_VIDEO, faltan)]
    if not (tres or mas or marcos):
        return []
    carpeta, e = ar._carpeta(mp, ar._carpeta(mp, root, "06 EFECTOS"), "GRAFICOS EN MOVIMIENTO"), _doble(tl, vertical)
    return _a_la_linea(tl, mp, carpeta, fps, _dibujados([tres] if tres else [], marcos, fps, W * e, H * e, tipo, mas), log)


def _golpes_de_la_linea(info, fps):
    """[cuadro] los golpes de la canción (o de las dos, cada una desde donde entra) de una plantilla."""
    r = info.get("ritmo") or {}
    return sorted(float(x) * fps for p in (r.get("partes") or [{"desde": 0.0, "golpes": r.get("golpes") or []}]) for x in [float(p.get("desde") or 0.0) + float(y) for y in p.get("golpes") or []])


def _donde_tres(planos, info, entra_t, fps, libre, items, tipo, W, H, log):
    """Dónde y con qué van las tres imágenes a la vez: en la fiesta, de corte a corte, donde los planos de debajo son los más flojos. None si no caben."""
    import reparto
    t_f, hasta = float(entra_t) * fps, max(q["b"] for q in planos)
    fiesta = [q for q in planos if q["a"] >= t_f - 2]
    largo, mejor = hasta - t_f, None
    for i, q in enumerate(fiesta):
        n = 0
        for j in range(i, len(fiesta)):
            n = fiesta[j]["b"] - q["a"]
            if n > TRES_COLUMNAS_S[1] * fps:
                break
            if n < TRES_COLUMNAS_S[0] * fps or not libre(q["a"], q["a"] + n):
                continue
            donde = (q["a"] - t_f) / float(largo or 1)
            if not 0.18 <= donde <= 0.80:
                continue
            tapa = fiesta[i:j + 1]
            v = -sum(max(0.0, 0.4 + p["nota"]) for p in tapa) - 1.6 * sum(1 for p in tapa if p["escena"] in ("ramo", "entrada a la recepción", "pastel")) - 1.2 * abs(donde - 0.45)
            if mejor is None or v > mejor[0]:
                mejor = (v, q["a"], n, {p["a"] for p in tapa})
    if mejor is None:
        log("  plantilla: sin las tres imágenes a la vez: ningún hueco libre de corte a corte en la fiesta.")
        return None
    _v, a, n, tapa = mejor
    g = sorted(float(x) * fps for p in ((info.get("ritmo") or {}).get("partes") or [{"desde": 0.0, "golpes": (info.get("ritmo") or {}).get("golpes") or []}])
               for x in [float(p.get("desde") or 0.0) + float(y) for y in p.get("golpes") or []])
    entra = [0.0]
    for x in g:
        if len(entra) < 3 and (x - a) / fps >= entra[-1] + 0.40 and (x - a) / fps < n / float(fps) - 1.2:
            entra.append((x - a) / float(fps))
    while len(entra) < 3:
        entra.append(entra[-1] + 0.5)
    dur = n / float(fps)
    de_verdad = [v for v in items if v.get("tipo") == "video" and v.get("momento") == "FIESTA" and not v.get("descartar") and v.get("ruta") and
                 (reparto._del_dia(v) or ("",))[0] not in reparto.ANTES and os.path.isfile(v["ruta"])]
    puestos = [(q["ruta"], q["s0"], q["s0"] + q["dur"]) for q in planos if q["a"] not in tapa]

    def sirve(v, x, y):
        r = reparto._nitidos(v, [(x, y)])
        return bool(r) and sum(q - p for p, q in r) >= 0.8 * (y - x)
    tomas = elegir_tres(de_verdad, puestos, dur, sirve, tipo, items, W, H, log)
    return {"desde": a, "n": n, "tomas": tomas, "golpes": entra} if tomas else None


def donde_marcos(planos, libre, fps, vertical, total):
    """[(cuadro, cuadros, momento)] uno por capítulo, sobre la escena que dice su icono (DONDE), de corte en adelante y sin texto encima. Puede seguir sobre
    varios planos seguidos de esa escena: la imagen cambia y el marco se queda."""
    out, tope = [], 1 if vertical else POR_VIDEO if total >= 90 else 2
    for m in ("IGLESIA", "FIESTA", "MAQUILLAJE"):
        mejor = None
        for k, q in enumerate(planos):
            if q["mom"] != m or (k and planos[k - 1]["escena"] == q["escena"] and planos[k - 1]["mom"] == m and planos[k - 1]["b"] >= q["a"] - 1 and
                                 q["b"] - q["a"] < MARCO_S[0] * fps):
                continue
            fin = q["b"]
            for p in planos[k + 1:]:
                if p["mom"] != m or p["escena"] != q["escena"] or p["a"] > fin + 1 or fin - q["a"] >= MARCO_S[1] * fps:
                    break
                fin = p["b"]
            n = int(min(fin - q["a"], MARCO_S[1] * fps))
            if n < MARCO_S[0] * fps or not libre(q["a"], q["a"] + n):
                continue
            gusta = DONDE[m].index(q["escena"]) if q["escena"] in DONDE[m] else len(DONDE[m])
            v = -2.0 * gusta + n / float(fps) + 0.5 * q["nota"]
            if mejor is None or v > mejor[0]:
                mejor = (v, q["a"], n)
        if mejor:
            out.append((mejor[1], mejor[2], m))
    return sorted(out[:tope])


def _dibujados(tres, marcos, fps, W, H, tipo, mas=()):
    """[(qué, cuadro, cuadros, clip, [golpes])] cada gráfico, ya dibujado. mas: los de graficos_mas."""
    cola = [("tres a la vez", t["desde"], t["n"], _hecho(
        ["tres", W, H, fps, t["n"], [round(g, 3) for g in t["golpes"]], [[v.get("ruta"), round(a, 2), [round(y, 3) for y in x]] for v, a, x in t["tomas"]]],
        lambda f, t=t: dibujar_tres(t["tomas"], t["n"], fps, W, H, f, t["golpes"])), list(t["golpes"])) for t in tres]
    for a, n, m in marcos:
        ic = icono_de(m, tipo)
        cola.append(("marco con %s" % ic, a, n, _hecho(["marco", W, H, fps, n, ic], lambda f, n=n, ic=ic: dibujar_marco(n, fps, W, H, f, ic)), []))
    if mas:
        import graficos_mas as gma
        cola += [(g["que"], g["a"], g["n"], gma.dibujado(g, fps, W, H, tipo, _hecho), list(g["golpes"])) for g in mas]
    return sorted(cola, key=lambda c: c[1])


def _a_la_linea(tl, mp, carpeta, fps, cola, log=print):
    """Los clips dibujados, en su pista. [(que, segundo, segundos, [golpes])] de lo puesto."""
    if not cola:
        return []
    tl.AddTrack("video")
    pt = tl.GetTrackCount("video")
    tl.SetTrackName("video", pt, PISTA)
    st, out, antes = tl.GetStartFrame(), [], mp.GetCurrentFolder()
    mp.SetCurrentFolder(carpeta)
    try:
        for que, a, n, f, gs in cola:
            c = (mp.ImportMedia([f]) or [None])[0]
            y = c and mp.AppendToTimeline([{"mediaPoolItem": c, "startFrame": 0, "endFrame": n - 1, "mediaType": 1, "trackIndex": pt, "recordFrame": st + a}])
            if y:
                out.append((que, a / float(fps), n / float(fps), gs))
    finally:
        if antes:
            mp.SetCurrentFolder(antes)
    if out:
        log("  plantilla: gráficos en movimiento (%s)." % ", ".join("%s a los %.1f s" % (q, t) for q, t, _d, _g in out))
    return out


# ---------------------------------------------------------------- en los videos largos (build_trailers)
def planos_de_largo(zonas, fps):
    """Los planos de un video largo, como los quiere lo de aquí abajo: [{a, b (cuadros), zona, mom, escena, ruta, s0, dur, it, nota, vivo, foto, baile}]. vivo: suena
    el evento, alguien habla, es un bloque de fotos de un momento o el cierre: ahí encima no va nada."""
    import largos_vivos
    import reparto
    out = []
    for zona, z0, _z1, ps in zonas:
        x = int(z0)
        for p in ps:
            it, n = p.get("item") or {}, int(p.get("dur_f") or 0)
            s0, dur, foto = float(p.get("ini") or 0.0), n / float(fps), p.get("tipo") == "foto"
            vivo = bool(p.get("en_vivo") and not p.get("apoyo_largo")) or any(p.get(k) for k in ("show", "votos", "sincro", "habla", "bloque_clave", "heroe", "final", "coreografia", "mensaje"))
            out.append({"a": x, "b": x + n, "zona": zona, "mom": "CASA" if it.get("momento") == "FIESTA" and largos_vivos.de_antes(it) else it.get("momento"),
                        "escena": largos_vivos.escena(it), "ruta": it.get("ruta"), "s0": s0, "dur": dur, "it": it, "foto": foto, "vivo": vivo, "vel": float(p.get("vel") or 1.0),
                        "votos": bool(p.get("votos")), "cosas": largos_vivos.solo_cosas(it), "baile": bool(BAILES.search(largos_vivos.escena(it))),
                        "ritmo": bool(p.get("fiesta_ritmo")), "nota": 0.0 if foto else reparto._dicho(it, s0 + dur / 2.0 - 0.5)})
            x += n
    return out


def donde_marcos_largo(planos, libre, fps, tipo="boda"):
    """[(cuadro, cuadros, momento)] Un marco al entrar la escena de su icono: el corazón al empezar los preparativos, los anillos en los votos (que van en vivo y
    enteros: en el plano que los presenta) y las copas en el brindis. De corte en adelante, sin nada encima ni debajo que sea en vivo o un baile."""
    out = []
    for m in ("IGLESIA", "FIESTA", "MAQUILLAJE"):         # si dos quedan cerca, manda el de los votos
        suyos = [q for q in planos if q["zona"] == m]
        nombres = LARGO_ESCENA[m] + (() if str(tipo or "").lower().startswith("boda") or m != "FIESTA" else ("pastel",))
        de_ella = next(([q for q in suyos if q["escena"] == e] for e in nombres if any(q["escena"] == e for q in suyos)), [])
        if not de_ella:
            continue
        entra = next((q["a"] for q in de_ella if q["votos"]), de_ella[0]["a"])
        mejor = None
        for k, q in enumerate(suyos):
            if q["vivo"] or q["baile"] or q["mom"] == "CASA":
                continue
            fin = q["b"]
            for p in suyos[k + 1:]:                       # si el plano es corto, sigue sobre los de su misma escena
                if fin - q["a"] >= LARGO_MARCO_S[0] * fps or p["vivo"] or p["baile"] or p["escena"] != q["escena"] or p["a"] > fin + 1:
                    break
                fin = p["b"]
            n, menos = int(min(fin - q["a"], LARGO_MARCO_S[1] * fps)), max(1, int(0.25 * fps))
            while n >= LARGO_MARCO_S[0] * fps and not libre(q["a"], q["a"] + n):         # si detrás viene un texto, se va antes
                n -= menos
            lejos = (q["a"] - entra) / float(fps)
            suya = q["escena"] == de_ella[0]["escena"]
            if n < LARGO_MARCO_S[0] * fps or any(abs(q["a"] - a) < LARGO_CADA_S * fps for a, _n, _m in out) or \
                    not (-LARGO_ANTES_S <= lejos <= (45.0 if suya else 0.0)) or (m == "FIESTA" and not suya):
                continue
            v = -abs(lejos) - 25.0 * (not suya) - 12.0 * q["cosas"]
            if mejor is None or v > mejor[0]:
                mejor = (v, q["a"], n)
        if mejor:
            out.append((mejor[1], mejor[2], m))
    return sorted(out)


def donde_tres_largo(planos, libre, fps, desde, hasta, cuantas):
    """[(cuadro, cuadros, {los planos que tapa})] Dónde van las tres columnas en un largo: de corte a corte, entre `desde` y `hasta` (lo que va con la canción de
    fiesta), donde lo de debajo es más flojo —una foto antes que un buen plano— y repartidas."""
    cand = []
    for i, q in enumerate(planos):
        if q["a"] < desde or q["zona"] != "FIESTA":
            continue
        for j in range(i, len(planos)):
            p = planos[j]
            n = p["b"] - q["a"]
            if p["vivo"] or p["mom"] != "FIESTA" or (j > i and p["a"] > planos[j - 1]["b"] + 1) or n > LARGO_TRES_S[1] * fps or p["b"] > hasta:
                break
            if n < LARGO_TRES_S[0] * fps or not libre(q["a"], q["a"] + n):
                continue
            tapa = planos[i:j + 1]
            v = -sum(max(0.0, 0.4 + p["nota"]) for p in tapa) - 1.6 * sum(1 for p in tapa if p["escena"] in ("ramo", "entrada a la recepción", "pastel") and not p["foto"]) - \
                0.25 * abs(n / float(fps) - 4.2) + LARGO_RITMO * any(p["ritmo"] for p in tapa)
            cand.append((v, q["a"], n, frozenset(p["a"] for p in tapa)))
    out, desde = [], min([c[1] for c in cand] or [desde])      # (lo de antes, si va en vivo, no cuenta)
    largo = max(1.0, float(hasta - desde))
    for _k in range(int(cuantas)):
        def vale(c):
            """Lo flojo de debajo y, si ya hay otra, lo lejos que cae de ella (la noche entera, no todas juntas)."""
            return c[0] + (2.5 * min(1.0, min(abs(c[1] - o[1]) for o in out) / (largo / max(1.0, float(cuantas)))) if out else -1.2 * abs((c[1] - desde) / largo - 0.45))
        libres = [c for c in cand if all(abs(c[1] - o[1]) >= LARGO_TRES_LEJOS_S * fps for o in out)]
        if not libres:
            break
        out.append(max(libres, key=vale))
    return sorted((a, n, tapa) for _v, a, n, tapa in out)


def _golpes_de(a, n, golpes, fps):
    """[0, segundos, segundos] cuándo entra cada columna: la primera en el corte y las otras dos en los golpes que siguen."""
    entra = [0.0]
    for x in sorted(golpes or ()):
        if len(entra) < 3 and (x - a) / float(fps) >= entra[-1] + 0.40 and (x - a) / float(fps) < n / float(fps) - 1.2:
            entra.append((x - a) / float(fps))
    while len(entra) < 3:
        entra.append(entra[-1] + 0.5)
    return entra


def _mas_corta(c, largo, dura):
    """La misma columna en un trozo más corto: por dónde va la cara, en sus mismos segundos."""
    import numpy as np
    v, a, xs = c
    k = np.arange(len(xs)) + 0.5
    return v, a, [float(x) for x in np.interp(k * dura / len(xs), k * largo / len(xs), xs)]


def plan_de_largo(zonas, fps, ver, tipo, items, ocupa, golpes=(), reservado=None, W=1920, H=1080, log=print, buenos=None, colas=()):
    """Todo lo que lleva un largo, sin tocar DaVinci: ({"desde", "n", "tomas", "golpes"} de cada «tres a la vez», [(cuadro, cuadros, momento)] de los marcos).
    ocupa: [(a, b)] en cuadros lo que no se puede pisar (textos, voces); colas: donde aún suena el evento, aunque ya se vea otra cosa (las tres imágenes, ahí
    tampoco; un marco, sí); reservado(toma): lo que solo va entero y en vivo. buenos: lo que daría caben_en_columna (las pruebas)."""
    import largos_vivos
    import reparto
    planos, aire = planos_de_largo(zonas, fps), int(AIRE_S * fps)
    # donde empieza un capítulo ya hay una luz que pasa y su aire
    ocupa = list(ocupa) + [(int(z[1]) - int(1.0 * fps), int(z[1]) + int(0.7 * fps)) for z in zonas]
    libre = lambda a, b: all(b <= p - aire or a >= q + aire for p, q in ocupa)      # noqa: E731
    tres, marcos = [], []
    k0 = next((q["a"] for q in planos if q["zona"] == "FIESTA" and q["mom"] == "FIESTA" and q["escena"]), None)
    if _mejora(3107) and H < W and ver.get("fiesta_f") and ver.get("fiesta_modo") == "baile" and k0 is not None:
        cierra = next((q["a"] for q in reversed(planos) if not q["vivo"]), planos[-1]["a"])
        hasta = min(int(ver.get("cierre_f") or cierra), planos[-1]["a"] - int(2.0 * fps))
        de_verdad = [v for v in items if v.get("tipo") == "video" and v.get("momento") == "FIESTA" and not v.get("descartar") and v.get("ruta") and
                     not largos_vivos.de_antes(v) and os.path.isfile(v["ruta"])]

        def sirve(v, x, y):
            r = reparto._nitidos(v, [(x, y)])
            return bool(r) and sum(q - p for p, q in r) >= 0.8 * (y - x)
        reserva = [(v["ruta"], x, y) for v in de_verdad for x, y in reservado(v)] if reservado else []      # (un baile va entero: ni un trozo en una columna)
        sin_colas = lambda a, b: libre(a, b) and all(b <= p or a >= q for p, q in colas)      # noqa: E731
        sitios = donde_tres_largo(planos, sin_colas, fps, max(int(ver["fiesta_f"]), k0), hasta + int(1.0 * fps),
                                  max(1, int(float(ver.get("seg") or 0) / LARGO_TRES_CADA + 0.5)))
        largo = max([n for _a, n, _t in sitios] or [0]) / float(fps)       # se miran las caras una sola vez, con lo que dura la más larga
        acaba = (lambda v, a, d, xs: _acaba_en_cara(v, a, d, _mas_corta((v, a, xs), largo, d)[2])) if buenos is None else None
        if sitios and buenos is None:
            buenos = [c for c in caben_en_columna(de_verdad, reserva, largo, sirve, tipo, items, W, H, *LARGO_MIRA, _cual_es_ella(items)) if c[0] >= LARGO_GUSTA]
        def reparte(orden, mal=()):
            """{sitio: sus tres} llenándolos en ese orden, siempre con otras tomas; y lo que valen. mal: lo que ahí no acaba en una cara."""
            out, ya, vale = {}, set(), 0.0
            for k in orden:
                (a, n, tapa), t = sitios[k], []
                for cerca in (None, LARGO_OTRA_VEZ_S):    # lo que no sale en el video; si no alcanza, algo que se vio hace rato (el resumen no cuenta: es un asomo)
                    puestos = [(q["ruta"], q["s0"], q["s0"] + q["dur"]) for q in planos if q["a"] not in tapa and not q["foto"] and q["zona"] != "APERTURA" and
                               (cerca is None or abs(q["a"] - a) <= cerca * fps or q["a"] <= a <= q["b"])]
                    if len(t) < 3:
                        t = _tres_de([c for c in buenos if c[1]["ruta"] not in ya and (c[1]["ruta"], c[2], round(n / float(fps), 2)) not in mal and not any(
                            r == c[1]["ruta"] and c[2] < y + SEPARA_S and c[2] + largo > x - SEPARA_S for r, x, y in puestos)], largo, 2)
                if len(t) == 3:
                    out[k], ya = t, ya | {v["ruta"] for v, _a, _x in t}
                    vale += sum(c[0] for c in buenos if any(c[1] is v and c[2] == x for v, x, _y in t))
            return out, (len(out), vale)
        # (VISTO en el de 45: las dos primeras veces se llevaban lo que la última necesitaba) en el orden que llena más sitios con lo mejor
        def elige(mal):
            return {k: (t, sitios[k][1] / float(fps)) for k, t in max((reparte(o, mal) for o in itertools.permutations(range(len(sitios)))), key=lambda r: r[1])[0].items()}
        llenos = {k: t for k, (t, _d) in _que_acaban_bien(elige, acaba).items()} if sitios else {}
        for k, t in sorted(llenos.items()):
            a, n, _tapa = sitios[k]
            tres.append({"desde": a, "n": n, "tomas": [_mas_corta(c, largo, n / float(fps)) for c in (t[1], t[0], t[2])], "golpes": _golpes_de(a, n, golpes, fps)})
        if len(tres) < len(sitios):
            log("  las tres imágenes a la vez: %d de %d (no hay más instantes de fiesta que quepan en una columna)." % (len(tres), len(sitios)))
    if _mejora(3108):
        puesto = [(t["desde"], t["desde"] + t["n"]) for t in tres]
        marcos = donde_marcos_largo(planos, lambda a, b: libre(a, b) and all(b <= p or a >= q for p, q in puesto), fps, tipo)
    return tres, marcos


def _ocupado(tl, fps):
    """[(a, b)] en cuadros lo que ya va encima de las tomas (textos, títulos, la intro). Lo apagado y sus fundidos, no."""
    st, out = tl.GetStartFrame(), []
    for t in range(2, int(tl.GetTrackCount("video") or 1) + 1):
        for x in tl.GetItemListInTrack("video", t) or []:
            try:
                if x.GetClipEnabled() and "dissolve" not in str(x.GetName() or "").lower():
                    out.append((x.GetStart() - st, x.GetEnd() - st))
            except Exception:
                continue
    return out


LARGO_MOSAICO_CADA = 1200.0           # un mosaico por cada tanto de video, y lejos de las tres imágenes a la vez
LARGO_APARTE_S = 25.0                 # de un gráfico de la segunda tanda a cualquier otro


def _mas_de_largo(tl, zonas, fps, ver, tipo, items, ocupa, golpes, reservado, vivos, tres, marcos, nombre, W, H, log):
    """La segunda tanda (graficos_mas) en un largo, después de lo de siempre: un anillo donde el resumen pasa de los preparativos a la ceremonia, un mosaico en la fiesta y
    el monograma sobre un plano del lugar. Donde hay un fundido o la luz de un capítulo, nada."""
    import graficos_mas as gma
    import largos_vivos
    planos, st, aire = planos_de_largo(zonas, fps), tl.GetStartFrame(), int(AIRE_S * fps)
    en_v1, fundidos = {}, []
    for x in tl.GetItemListInTrack("video", 1) or []:
        if x.GetMediaPoolItem() is not None:
            en_v1[x.GetStart() - st] = x
        else:                                        # un fundido entre dos planos
            fundidos.append((x.GetStart() - st, x.GetEnd() - st))
    puestos = [(t["desde"], t["desde"] + t["n"]) for t in tres] + [(a, a + n) for a, n, _m in marcos]
    luces, mas = [(int(z[1]) - int(1.0 * fps), int(z[1]) + int(0.7 * fps)) for z in zonas], []

    def cabe(a, b):
        return all(b <= p - aire or a >= q + aire for p, q in list(ocupa) + luces) and all(b <= p or a >= q for p, q in vivos) and \
            all(b <= p - LARGO_APARTE_S * fps or a >= q + LARGO_APARTE_S * fps for p, q in puestos + [(g["a"], g["a"] + g["n"]) for g in mas])

    def clip_de(q):
        x = en_v1.get(q["a"])
        return gma.como_sale(x, q["it"], q["s0"], q["dur"] * q["vel"], fps) if x is not None else None      # (lento, o de 30 a 24: gasta menos toma)
    if _mejora(3161) and ver.get("fiesta_f"):
        de_fiesta = [v for v in items if v.get("tipo") == "video" and v.get("momento") == "FIESTA" and not v.get("descartar") and v.get("ruta") and not largos_vivos.de_antes(v) and
                     os.path.isfile(v["ruta"]) and not (reservado and reservado(v))]
        k0 = next((q["a"] for q in planos if q["zona"] == "FIESTA" and q["mom"] == "FIESTA" and q["escena"]), 0)
        hasta = int(ver.get("cierre_f") or planos[-1]["a"]) - int(2.0 * fps)
        mas += gma.mosaicos([q for q in planos if q["zona"] == "FIESTA"], cabe, fps, max(int(ver["fiesta_f"]), k0), hasta, de_fiesta, tipo, W, H, golpes,
                            max(1, int(float(ver.get("seg") or 0) / LARGO_MOSAICO_CADA + 0.5)), lejos_s=LARGO_APARTE_S, todos=items, log=log)
    if _mejora(3162):
        mas += gma.monogramas([q for q in planos if q["zona"] != "APERTURA"], cabe, fps, W, H, nombre, tipo, clip_de, log=log)
    if _mejora(3160):
        mas += gma.anillos(planos, cabe, fps, W, H, clip_de, 1, log=log, fundidos=fundidos)
    return mas


def de_largo(tl, mp, carpeta, zonas, fps, ver, tipo, items, voces=(), vivos=(), golpes=(), reservado=None, log=print, nombre=""):
    """(27-dic; la persona: «Falta el 15 y 30 y 45 minutos que tenga todo esto verdad») Los gráficos de un video largo ya puesto en la línea, con sus textos: busca
    su sitio y los pone en su pista. voces: [(a, b)] en cuadros, quien habla sobre la música; vivos: donde suena el evento. [(qué, segundo, segundos, [golpes])]."""
    (W, H), e = (1920, 1080), _doble(tl)
    ocupa = _ocupado(tl, fps) + [(int(a) - int(0.5 * fps), int(b) + int(0.5 * fps)) for a, b in voces]
    tres, marcos = plan_de_largo(zonas, fps, ver, tipo, items, ocupa, golpes, reservado, W, H, log, colas=vivos)
    try:
        mas = _mas_de_largo(tl, zonas, fps, ver, tipo, items, ocupa, golpes, reservado, vivos, tres, marcos, nombre, W, H, log)
    except Exception as ex:                          # lo de siempre no se queda sin salir por lo nuevo
        mas = []
        log("  los gráficos en movimiento, sin los nuevos (%s)" % ex)
    return _a_la_linea(tl, mp, carpeta, fps, _dibujados(tres, marcos, fps, W * e, H * e, tipo, mas), log)

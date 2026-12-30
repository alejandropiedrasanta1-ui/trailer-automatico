# -*- coding: utf-8 -*-
"""firme.py - (26-dic) Tomas firmes: sin temblor, sin gelatina y con la persona quieta en el cuadro. Las CUENTAS.

La persona (26-dic): «sin que tambaleen, pura gelatina», «alguna IA local», «puntos de rastreo», como el Stabilizer de
vanbeek.tools; y tras ver la prueba: «si metelo pero pulelo mas». Reemplaza a estabilizar.py, que mandó apagar el 21-dic por
«zoom extremo» y «efecto gelatina».

LA IDEA. La cámara no toma el cuadro de golpe: lo lee línea a línea, de arriba abajo, en 5-20 ms (la «lectura»). Si tiembla
mientras lee, las líneas de abajo salen corridas respecto de las de arriba: eso es la gelatina, y mover, girar o acercar el
cuadro entero no la quita. Aquí se busca UN recorrido de la cámara en el tiempo, c(t) (mover x/y, girar, acercar y las dos
inclinaciones de la perspectiva), que explique a la vez los puntos de TODOS los cuadros, cada punto en el instante de su línea
(T + lectura x altura). Con él cada línea vuelve a donde estaría si el cuadro se hubiera tomado de golpe desde una cámara
firme: nada se deforma a ojo (ni caras ni líneas rectas), solo se deshace lo que hizo la cámara.

  leer()       los cuadros del tramo, chicos y tal como están GUARDADOS (sin girar: así la lectura va siempre de arriba abajo),
               con el segundo de verdad de cada uno (los del teléfono no van parejos)
  seguir()     puntos de un cuadro al siguiente, con la luz pareja (las luces de fiesta no los pierden)
  recorrido()  c(t) y la lectura de esa toma, con todos los puntos a la vez y sin los que no van con el fondo
  persona()    por dónde va la persona (la silueta de recorte.py y los puntos que caen dentro)
  alisar()     el recorrido más liso que cabe en el margen del acercamiento (barrera + Newton, exacto); con persona, el que
               además la deja quieta a ella
  mapa()       de dónde sale cada pixel de la salida
  regla()      OTRA medida (flujo denso, no los puntos) para juzgar antes y después: temblor, balanceo, gelatina

Todo en numpy y OpenCV (scipy no viaja en el instalador). La decisión por toma, los archivos y DaVinci, en tomas_firmes.py.
"""
import json
import math
import re
import subprocess

import cv2
import numpy as np

import rutas

ANCHO = 960                      # ancho de lo que se mira (la imagen guardada, sin girar)
L = ANCHO / 2.0                  # todo va en px de esa imagen; girar, acercar e inclinar, en px que mueven el borde
KN = 2                           # nudos del recorrido por cuadro
KB = 12                          # nudos por bloque (mas que los que toca una pareja de cuadros)
NC = 6                           # x, y, girar, acercar, perspectiva x, perspectiva y
ZOOM_MAX = 1.12                  # la persona: nada de acercar mas
PESOS = (1.0, 60.0, 1500.0)      # que tan caro es moverse, acelerar y dar tirones
_PTS = re.compile(rb"pts_time:\s*(-?[\d.]+)")
_SONDA = {}


# ------------------------------------------------------------------------------------------------------------- lectura
def sonda(ruta):
    """Lo que dice el archivo de su video (un ffprobe por archivo): ancho y alto GUARDADOS, giro, ritmos, color, codigo."""
    if ruta in _SONDA:
        return _SONDA[ruta]
    pide = ["ffprobe", "-v", "error", "-show_entries",
            "stream=codec_type,codec_name,profile,width,height,avg_frame_rate,r_frame_rate,pix_fmt,color_range,"
            "color_space,color_transfer,color_primaries,start_time,nb_frames,bit_rate:stream_side_data=rotation:"
            "stream_tags=timecode:format=duration:format_tags=timecode", "-of", "json", ruta]
    try:
        r = subprocess.run(pide, capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA)
    except subprocess.TimeoutExpired:            # (29-dic, VISTO en un 30 min: con el disco a tope, dos tomas quedaron sin dejar firmes por esto)
        r = subprocess.run(pide, capture_output=True, timeout=180, creationflags=rutas.SIN_VENTANA)
    j = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
    v = next((x for x in j.get("streams") or [] if x.get("codec_type") == "video"), {})
    tcs = [(x.get("tags") or {}).get("timecode") for x in (j.get("streams") or []) + [j.get("format") or {}]]

    def frac(x):
        a, _, b = str(x or "0/1").partition("/")
        try:
            return float(a) / float(b or 1)
        except (ValueError, ZeroDivisionError):
            return 0.0
    giro = [x.get("rotation") for x in v.get("side_data_list") or [] if x.get("rotation") is not None]
    s = {"w": int(v.get("width") or 0), "h": int(v.get("height") or 0), "giro": int(round(float(giro[0]))) % 360 if giro else 0,
         "fps": frac(v.get("avg_frame_rate")), "r": frac(v.get("r_frame_rate")), "r_txt": v.get("r_frame_rate") or "",
         "ini": float(v.get("start_time") or 0.0), "dur": float((j.get("format") or {}).get("duration") or 0.0),
         "pix": v.get("pix_fmt") or "", "rango": v.get("color_range"), "matriz": v.get("color_space"),
         "curva": v.get("color_transfer"), "primarios": v.get("color_primaries"), "codec": v.get("codec_name"),
         "n": int(v.get("nb_frames") or 0), "tc": next((t for t in tcs if t), "")}
    if s["w"] and s["h"]:
        _SONDA[ruta] = s
    return s


def leer(ruta, a, dur, ancho=ANCHO, color=False, hilos=0, tarjeta=(), cada=1):
    """(cuadros n x alto x ancho [x 3], segundo de cada uno) del tramo, SIN girar y con los tiempos de verdad (en las tomas del
    telefono la separacion cambia). cada: uno de cada tantos cuadros. (None, None) si no se pudo."""
    s = sonda(ruta)
    if not s["w"]:
        return None, None
    alto = 2 * int(round(s["h"] * ancho / float(s["w"]) / 2.0))
    pf, ch = ("bgr24", 3) if color else ("gray", 1)
    for gpu in (tuple(tarjeta), ()) if tarjeta else ((),):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "info"] + list(gpu) + (
                            ["-threads", str(hilos)] if hilos else []) + [
                            "-noautorotate", "-copyts", "-ss", "%.4f" % (max(0.0, a) + s["ini"]), "-t", "%.4f" % dur, "-i", ruta,
                            "-map", "0:v:0", "-vf", ("select=not(mod(n\\,%d))," % cada if cada > 1 else "") +
                            "scale=%d:%d:flags=area,format=%s,showinfo=checksum=0" % (ancho, alto, pf),
                            "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", pf, "-"], capture_output=True,
                           timeout=600, creationflags=rutas.SIN_VENTANA)
        n = len(r.stdout) // (ancho * alto * ch)
        t = np.array([float(x) for x in _PTS.findall(r.stderr)][:n], float)
        if n >= (1 if cada > 1 else 3) and len(t) == n:
            q = np.frombuffer(r.stdout[:n * ancho * alto * ch], np.uint8)
            return q.reshape((n, alto, ancho) + ((3,) if color else ())), t - s["ini"]
    return None, None


# ------------------------------------------------------------------------------------------------------------- puntos
def pareja(g):
    """La imagen con la luz pareja: cada zona, con su propio brillo y contraste (un foco que se prende no la cambia)."""
    f = g.astype(np.float32)
    m = cv2.blur(f, (49, 49))
    d = f - m
    s = cv2.sqrt(cv2.blur(d * d, (49, 49)))
    return np.clip(d / (s + 6.0) * 40.0 + 128.0, 0, 255).astype(np.uint8)


_LK = dict(winSize=(23, 23), maxLevel=4, criteria=(3, 20, 0.01))


def _esquinas(p, cw=32, ch=27):
    """La mejor esquina de cada casilla de la imagen (repartidas: una tela con mucho dibujo no manda)."""
    e = cv2.cornerMinEigenVal(p, 7, ksize=3)
    h, w = p.shape
    ny, nx = h // ch, w // cw
    c = e[:ny * ch, :nx * cw].reshape(ny, ch, nx, cw).swapaxes(1, 2).reshape(ny, nx, -1)
    k, v = c.argmax(-1), c.max(-1).ravel()
    yy, xx = np.mgrid[0:ny, 0:nx]
    q = np.stack([xx * cw + k % cw, yy * ch + k // cw], -1).reshape(-1, 2).astype(np.float32)
    return q[v > max(4e-5, np.percentile(v, 15))]


def _par(p0, p1):
    """Los puntos de un cuadro y donde estan en el siguiente: (N x 2, N x 2), ida y vuelta comprobadas."""
    a = _esquinas(p0)
    vacio = np.zeros((0, 2))
    if len(a) < 12:
        return vacio, vacio
    b, s, _ = cv2.calcOpticalFlowPyrLK(p0, p1, a, None, **_LK)
    c, t, _ = cv2.calcOpticalFlowPyrLK(p1, p0, b, None, **_LK)
    h, w = p0.shape
    ok = (s.ravel() == 1) & (t.ravel() == 1) & (np.abs(a - c).max(1) < 0.7) & (b[:, 0] > 2) & (b[:, 1] > 2) & \
        (b[:, 0] < w - 3) & (b[:, 1] < h - 3)
    return a[ok].astype(float), b[ok].astype(float)


def seguir(G, hilos=4):
    """Los puntos de cada pareja de cuadros seguidos: [(N x 2 en el cuadro k, N x 2 en el k + 1)]."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max(1, hilos)) as ex:
        P = list(ex.map(pareja, G))
        return list(ex.map(lambda k: _par(P[k], P[k + 1]), range(len(P) - 1)))


# ------------------------------------------------------------------------------------------------------------- recorrido
def _J(x, y):
    """Lo que mueve cada componente en (x, y) (px / L desde el centro): filas de x y filas de y."""
    o, z = np.ones_like(x), np.zeros_like(x)
    return np.stack([o, z, -y, x, x * x, x * y], -1), np.stack([z, o, x, y, x * y, y * y], -1)


def _bs(t, t0, h, nk):
    q = (np.asarray(t, float) - t0) / h
    j = np.clip(np.floor(q).astype(int), 0, nk - 4)
    u = q - j
    return j, np.stack([(1 - u) ** 3, 3 * u ** 3 - 6 * u ** 2 + 4, -3 * u ** 3 + 3 * u ** 2 + 3 * u + 1, u ** 3], -1) / 6.0


class Curva:
    """El recorrido de la camara en el tiempo (spline cubica pareja): curva(t) -> (..., 6)."""

    def __init__(self, t0, h, C):
        self.t0, self.h, self.C = float(t0), float(h), np.asarray(C, float)

    def __call__(self, t):
        j, B = _bs(t, self.t0, self.h, len(self.C))
        return sum(B[..., m, None] * self.C[j + m] for m in range(4))


def _tri(D, E, g):
    """Sistema simetrico por bloques (D en la diagonal, E entre cada bloque y el siguiente)."""
    n = len(D)
    W, y = [None] * n, [None] * n
    d, b = D[0], g[0]
    for i in range(n):
        if i:
            d = D[i] - E[i - 1].T @ W[i - 1]
            b = g[i] - E[i - 1].T @ y[i - 1]
        if i < n - 1:
            r = np.linalg.solve(d, np.column_stack([E[i], b]))
            W[i], y[i] = r[:, :-1], r[:, -1]
        else:
            y[i] = np.linalg.solve(d, b)
    x = [None] * n
    x[-1] = y[-1]
    for i in range(n - 2, -1, -1):
        x[i] = y[i] - W[i] @ x[i + 1]
    return np.array(x)


class _Banda:
    """Suma de matrices chicas sobre nudos seguidos, para resolver por bloques."""

    def __init__(self, nk, kb=KB, nc=NC):
        self.kb, self.nc, self.nb = kb, nc, (nk + kb - 1) // kb
        self.m = kb * nc
        self.M = np.zeros((self.nb + 1, 2 * self.m, 2 * self.m))
        self.g = np.zeros((self.nb + 1, 2 * self.m))

    def suma(self, j, A, b=None):
        i = j // self.kb
        o = (j - i * self.kb) * self.nc
        s = o + len(A)
        self.M[i, o:s, o:s] += A
        if b is not None:
            self.g[i, o:s] += b

    def resolver(self, base=None):
        m = self.m
        M = self.M if base is None else self.M + base
        D = M[:, :m, :m].copy()
        D[1:] += M[:-1, m:, m:]
        g = self.g[:, :m].copy()
        g[1:] += self.g[:-1, m:]
        D += 1e-6 * np.eye(m)
        return _tri(D[:self.nb], M[:self.nb, :m, m:], g[:self.nb]).reshape(-1, self.nc)


# cuanto cuesta que cada componente cambie de velocidad entre nudos (la perspectiva, la que peor se ve, algo mas)
_SUAVE = np.array([0.25, 0.25, 0.25, 0.25, 1.0, 1.0])
_ATADA, _KAPPA = 4.0, 0.25          # sin puntos que lo digan, la perspectiva cambia como en un giro de una lente normal


def _regular(nk):
    b = _Banda(nk)
    d2 = np.outer([1, -2, 1], [1, -2, 1]).astype(float)
    A = np.kron(d2, np.diag(_SUAVE))
    q = np.zeros((2, NC))
    q[0, 4], q[0, 0], q[1, 5], q[1, 1] = 1.0, -_KAPPA, 1.0, -_KAPPA
    Q = np.kron(np.array([[1.0, -1.0], [-1.0, 1.0]]), _ATADA * q.T @ q)
    Q += np.kron(np.array([[1.0, -1.0], [-1.0, 1.0]]), np.diag([1e-3] * NC))
    for j in range(nk - 1):
        if j < nk - 2:
            b.suma(j, A)
        b.suma(j, Q)
    b.suma(0, np.kron(np.ones((4, 4)), np.eye(NC)) * 1e-2)      # donde empieza da igual: en cero
    return b.M


class _Pares:
    """Las parejas de puntos, listas para el ajuste con cualquier lectura."""

    def __init__(self, T, pares, alto):
        self.T, self.P = np.asarray(T, float), []
        for k, (a, b) in enumerate(pares):
            x0, y0 = (a[:, 0] + 0.5) / L - 1.0, (a[:, 1] + 0.5 - alto / 2.0) / L
            x1, y1 = (b[:, 0] + 0.5) / L - 1.0, (b[:, 1] + 0.5 - alto / 2.0) / L
            Jx, Jy = _J((x0 + x1) / 2, (y0 + y1) / 2)
            self.P.append((k, Jx, Jy, b - a, (a[:, 1] + 0.5) / alto, (b[:, 1] + 0.5) / alto))
        self.h = float(np.median(np.diff(self.T))) / KN
        self.t0 = self.T[0] - self.h * (1 + 1.2 * KN)          # (sitio para una lectura al reves)

    def nk(self, lect):
        return int(math.ceil((self.T[-1] + max(lect, 0.0) - self.t0) / self.h)) + 4

    def disenio(self, lect):
        """Por pareja: (primer nudo, Ax, Ay, d) o None si no hay puntos o falta un trozo de video."""
        nk, out = self.nk(lect), []
        for k, Jx, Jy, d, f0, f1 in self.P:
            if len(d) < 12:
                out.append(None)
                continue
            j0, B0 = _bs(self.T[k] + lect * f0, self.t0, self.h, nk)
            j1, B1 = _bs(self.T[k + 1] + lect * f1, self.t0, self.h, nk)
            jb = int(j0.min())
            n = int(j1.max()) + 4 - jb
            if n > KB:
                out.append(None)
                continue
            t = np.zeros((len(d), n))
            f = np.arange(len(d))[:, None]
            t[f, (j1 - jb)[:, None] + np.arange(4)] += B1
            t[f, (j0 - jb)[:, None] + np.arange(4)] -= B0
            out.append((jb, (t[:, :, None] * Jx[:, None, :]).reshape(len(d), -1),
                        (t[:, :, None] * Jy[:, None, :]).reshape(len(d), -1), d))
        return nk, out


def _primeros_pesos(pares):
    """Cuanto se cree cada punto antes de empezar: los que van con el movimiento comun de su pareja."""
    out = []
    for a, b in pares:
        if len(a) < 12:
            out.append(np.zeros(len(a)))
            continue
        M, _ = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=2.5, maxIters=1500, confidence=0.995)
        if M is None:
            out.append(np.zeros(len(a)))
            continue
        r = np.hypot(*(b - (a @ M[:, :2].T + M[:, 2])).T)
        out.append(1.0 / (1.0 + (r / 3.0) ** 2) ** 2)
    return out


def _ajusta(D, nk, reg, w, escalas):
    """Vueltas de minimos cuadrados que van soltando lo que no va con el fondo. (C, pesos, coste con la ultima escala)."""
    C, coste = None, 0.0
    for e in escalas:
        b = _Banda(nk)
        for q, wi in zip(D, w):
            if q is None:
                continue
            j, Ax, Ay, d = q
            b.suma(j, Ax.T @ (wi[:, None] * Ax) + Ay.T @ (wi[:, None] * Ay), Ax.T @ (wi * d[:, 0]) + Ay.T @ (wi * d[:, 1]))
        C = b.resolver(reg)
        coste, w2 = 0.0, []
        for q, wi in zip(D, w):
            if q is None:
                w2.append(wi)
                continue
            j, Ax, Ay, d = q
            c = C[j:j + Ax.shape[1] // NC].ravel()
            r2 = (d[:, 0] - Ax @ c) ** 2 + (d[:, 1] - Ay @ c) ** 2
            v = r2 / (e * e)
            coste += float((r2 / (1.0 + v)).sum())
            w2.append(1.0 / (1.0 + v) ** 2)
        w = w2
    return C, w, coste


def recorrido(T, pares, alto, lectura=None, previa=None, fondo=None, al_reves=False):
    """El recorrido de la camara: {"curva", "lectura" (s), "votan" (0-1 por pareja), "lecturas" (coste por lectura probada)}.
    lectura: la que se sabe (s); si no, se busca la que mejor explica los puntos (con previa = (s, cuanto se cree) si se conoce la
    camara). fondo: por pareja, que puntos son del fondo (sin gente)."""
    if fondo is not None:
        pares = [(a[q], b[q]) if q is not None and q.sum() >= 40 else (a, b) for (a, b), q in zip(pares, fondo)]
    P = _Pares(T, pares, alto)
    w0 = _primeros_pesos(pares)
    pas = float(np.median(np.diff(P.T)))
    probadas = {}
    if lectura is None:
        # media muestra: basta para la lectura, que es UN numero para toda la toma
        M = _Pares(T, [(a[::2], b[::2]) for a, b in pares], alto)
        wm = [x[::2] for x in w0]
        # negativa: hay lentes de telefono puestas al reves, que leen de abajo arriba
        cand = [f * pas for f in ((-0.48, -0.32, -0.16) if al_reves else ()) + (0.0, 0.16, 0.32, 0.48, 0.64, 0.8)]

        def coste(l_):
            nk, D = M.disenio(l_)
            c = _ajusta(D, nk, _regular(nk), wm, (2.0, 1.0, 0.8))[2]
            if previa:
                c += previa[1] * ((l_ - previa[0]) / pas) ** 2
            probadas[round(l_ * 1000, 2)] = c
            return c
        v = [coste(x) for x in cand]
        k = int(np.argmin(v))
        lectura = cand[k]
        if 0 < k < len(cand) - 1:                # el fondo de la parabola
            a_, b_, c_ = v[k - 1], v[k], v[k + 1]
            den = a_ - 2 * b_ + c_
            if den > 0:
                lectura += (cand[1] - cand[0]) * 0.5 * (a_ - c_) / den
    nk, D = P.disenio(lectura)
    C, w, _c = _ajusta(D, nk, _regular(nk), w0, (2.5, 1.6, 1.1, 0.8, 0.65, 0.6))
    votan = np.array([float((x > 0.3).mean()) * min(1.0, len(x) / 120.0) if len(x) and q is not None else 0.0
                      for x, q in zip(w, D)])
    return {"curva": Curva(P.t0, P.h, C), "lectura": float(lectura), "votan": votan, "pesos": w, "lecturas": probadas}


# ------------------------------------------------------------------------------------------------------------- persona
def gauss(X, s):
    """Suavizado de lado a lado (la punta se refleja al reves: un paneo parejo sigue derecho hasta el final)."""
    X = np.asarray(X, float)
    n = len(X)
    r = int(min(n - 1, math.ceil(3 * s)))
    if r < 1:
        return X.copy()
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / float(s)) ** 2)
    k /= k.sum()
    Y = np.concatenate([2 * X[0] - X[1:r + 1][::-1], X, 2 * X[-1] - X[-r - 1:-1][::-1]])
    return np.stack([np.tensordot(k, Y[i:i + 2 * r + 1], axes=(0, 0)) for i in range(n)])


def persona(T, pares, M, alto, ancla=False):
    """Por donde va la persona, con sus siluetas M {cuadro: mascara 0-1 alto x ANCHO} y los puntos que caen dentro.
    -> {"P": centro por cuadro (px), "puntos": cuantos la siguen, "area": parte del cuadro, "silueta": f(k) -> mascara,
    "fondo": por pareja, que puntos no son gente} o None si no hay nadie claro. ancla: en cada silueta se vuelve a mirar donde esta (una toma
    larga: en un minuto se le pierde el rastro, o es otra persona)."""
    ks = sorted(M)
    n = len(T)
    if not ks:
        return None
    yy, xx = np.mgrid[0:alto, 0:ANCHO]
    area = float(np.mean([(M[k] > 0.5).mean() for k in ks]))
    c0 = None
    P, dP, npt, de = np.full((n, 2), np.nan), np.full((n - 1, 2), np.nan), np.zeros(n - 1), np.zeros(n, int)
    fondo = []
    actual, desde = ks[0], None
    for k in range(n - 1):
        if k in M or desde is None:
            actual = k if k in M else ks[0]
            m = M[actual]
            w = np.where(m > 0.5, m, 0.0) * np.exp(-((xx - ANCHO / 2.0) / (0.33 * ANCHO)) ** 2)
            if w.sum() > 200:
                c = np.array([(w * xx).sum(), (w * yy).sum()]) / w.sum()
                fil = np.where((m > 0.5).any(1))[0]
                tope = fil[0] + 0.62 * (fil[-1] - fil[0]) if len(fil) else alto      # cabeza y torso: los pies van a su aire
                if c0 is None or ancla:
                    c0 = c
                    P[k] = c
                nucleo = ((m > 0.6) & (np.abs(xx - c[0]) < 0.24 * ANCHO) & (yy < tope)).astype(np.uint8)
            else:
                nucleo = np.zeros((alto, ANCHO), np.uint8)
            fuera = cv2.dilate((m > 0.25).astype(np.uint8), np.ones((13, 13), np.uint8))
            desde = P[k].copy() if np.isfinite(P[k]).all() else np.zeros(2)
        de[k] = actual
        a, b = pares[k]
        ido = (P[k] - desde) if np.isfinite(P[k]).all() else np.zeros(2)
        if len(a):
            q = np.round(a - ido).astype(int)
            dentro = (q[:, 0] >= 0) & (q[:, 1] >= 0) & (q[:, 0] < ANCHO) & (q[:, 1] < alto)
            qx, qy = q[:, 0].clip(0, ANCHO - 1), q[:, 1].clip(0, alto - 1)
            es = dentro & (nucleo[qy, qx] > 0)
            fondo.append(~(dentro & (fuera[qy, qx] > 0)))
        else:
            es = np.zeros(0, bool)
            fondo.append(np.zeros(0, bool))
        paso = None
        if es.sum() >= 10:
            A, B = a[es], b[es]
            R, _ = cv2.estimateAffinePartial2D(A, B, method=cv2.RANSAC, ransacReprojThreshold=2.0, maxIters=1500, confidence=0.99)
            if R is not None and np.isfinite(P[k]).all():
                r = np.hypot(*(B - (A @ R[:, :2].T + R[:, 2])).T)
                paso = R[:, :2] @ P[k] + R[:, 2] - P[k]
                npt[k] = int((r < 2.5).sum())
        dP[k] = paso if paso is not None else np.nan
        if np.isfinite(P[k]).all():
            P[k + 1] = P[k] + (paso if paso is not None else 0.0)
    de[n - 1] = actual
    if c0 is None:
        return None
    primero = int(np.where(np.isfinite(P[:, 0]))[0][0])
    P[:primero] = P[primero]
    ini = {k: P[k] for k in ks}

    def silueta(k):
        d = P[k] - ini[de[k]]
        return cv2.warpAffine(M[de[k]], np.float32([[1, 0, d[0]], [0, 1, d[1]]]), (ANCHO, alto))
    return {"P": P, "pasos": dP, "puntos": npt, "area": area, "silueta": silueta, "fondo": fondo}


def donde_va(per, curva, T, lect, alto):
    """(centro de la persona por cuadro en px / L desde el centro, y lo que mide J ahi) para alisar(): donde se perdio, se supone
    que fue con el fondo. Un pelo suavizado: el ruido de los puntos no se le pasa al fondo."""
    n = len(T)
    p = np.zeros((n, 2))
    p[0] = (per["P"][0] + 0.5) / L - (1.0, alto / 2.0 / L)
    hh = alto / 2.0 / L
    for k in range(n - 1):
        d = per["pasos"][k] / L
        if not np.isfinite(d).all():
            Jx, Jy = _J(p[k, 0], p[k, 1])
            f = min(1.0, max(0.0, (p[k, 1] + hh) / (2 * hh)))
            v = curva(T[k + 1] + lect * f) - curva(T[k] + lect * f)
            d = np.array([Jx @ v, Jy @ v]) / L
        p[k + 1] = np.clip(p[k] + d, -1.6, 1.6)                                     # (perdida del todo, no se va al infinito)
    p = gauss(p, 0.7)
    Jx, Jy = _J(p[:, 0], p[:, 1])
    f = np.clip((p[:, 1] + hh) / (2 * hh), 0, 1)
    c = curva(np.asarray(T) + lect * f)
    q = np.stack([p[:, 0] * L - (Jx * c).sum(1), p[:, 1] * L - (Jy * c).sum(1)], 1)
    return p, (q, np.stack([Jx, Jy], 1))


# ------------------------------------------------------------------------------------------------------------- alisar
def _dif(T, orden):
    """Diferencias de ese orden con cuadros que no van parejos (en unidades del cuadro mediano)."""
    n = len(T)
    dt = np.diff(T) / np.median(np.diff(T))
    D = np.diff(np.eye(n), axis=0) / dt[:, None]
    for _ in range(orden - 1):
        D = np.diff(D, axis=0)
    return D


class Borde:
    """Los puntos del borde de la salida y lo que no pueden pasar: esquinas y medios de los lados."""

    def __init__(self, alto, curva, T, lect):
        hw, hh = 1.0, alto / 2.0 / L
        q = [(sx * hw, sy * hh, e, sx if e == 0 else sy) for sx in (-1, 1) for sy in (-1, 1) for e in (0, 1)]
        q += [(-hw, 0.0, 0, -1), (hw, 0.0, 0, 1), (0.0, -hh, 1, -1), (0.0, hh, 1, 1)]
        self.x, self.y = np.array([v[0] for v in q]), np.array([v[1] for v in q])
        self.eje, self.lado = np.array([v[2] for v in q]), np.array([v[3] for v in q], float)
        self.alto, self.hh = alto, hh
        f = (self.y + hh) / (2 * hh)
        self.c = curva(np.asarray(T)[:, None] + lect * f[None, :])                   # cuadros x borde x 6

    def limites(self, z, extra=0.0, vecinos=0):
        """a (borde x 6) y v (cuadros x borde): hace falta a . S >= v. extra: cuanto se deja pasar el borde (parte del ancho) donde un
        cuadro de los `vecinos` de cada lado tiene lo que falta (relleno)."""
        Jx, Jy = _J(self.x / z, self.y / z)
        a = np.where(self.eje[:, None] == 0, Jx, Jy) * self.lado[:, None]
        m = np.where(self.eje == 0, 1.0, self.hh) * L * (1.0 - 1.0 / z)
        v = np.einsum("kbc,bc->kb", self.c, a) - m
        if np.any(extra) and vecinos:
            n = len(v)
            u = np.stack([v[max(0, k - vecinos):k + vecinos + 1].min(0) for k in range(n)]) + 3.0
            v = np.minimum(v, np.maximum(u, v - np.broadcast_to(np.asarray(extra, float).reshape(-1, 1), (n, 1)) * 2 * L))
        return a, v


def alisar(T, borde, z, S0, gente=None, wp=(0.0, 0.0), pesos=PESOS, holgura=0.4, cuadros=None, extra=0.0, vecinos=0, sigue=None):
    """El recorrido S (cuadros x 6) mas liso que cabe con el acercamiento z. gente = (q, J): donde sale la persona en la salida
    es q + J . S; wp, lo que cuesta que se mueva y que acelere. cuadros: cuanto importa cada uno (lo que no se ve, menos). sigue: los
    primeros cuadros, ya decididos (una toma larga se hace por ventanas: esta sale de la anterior, con su misma velocidad). Devuelve
    (S, cuanto se sale del borde en px, si algo no cabe)."""
    n = len(T)
    Q = np.zeros((n, n))
    pc = np.ones(n) if cuadros is None else np.asarray(cuadros, float)

    def dif(o):
        return _dif(T, o) * np.sqrt(np.min([pc[i:n - o + i] for i in range(o + 1)], 0))[:, None]
    for w, o in zip(pesos, (1, 2, 3)):
        D = dif(o)
        Q += w * D.T @ D
    H = np.kron(Q, np.eye(NC))
    lin = np.zeros((n, NC))
    # el acercar de la salida, atado al de la toma: si no, acercarse sin fin siempre cabria (nunca toca un borde)
    f = np.arange(n) * NC + 3
    H[f, f] += 0.3
    lin[:, 3] -= 0.3 * gauss(S0[:, 3], 0.5 / float(np.median(np.diff(T))))
    if gente is not None and (wp[0] or wp[1]):
        q, J = gente                                                                # cuadros x 2, cuadros x 2 x 6
        R = sum(w * dif(o).T @ dif(o) for w, o in zip(wp, (1, 2)) if w)
        H += np.einsum("kl,kec,led->kcld", R, J, J).reshape(n * NC, n * NC)
        lin = np.einsum("kl,kec,le->kc", R, J, q)
    if sigue is not None and len(sigue):
        f = np.arange(len(sigue) * NC)
        H[f, f] += 1e6
        lin[:len(sigue)] -= 1e6 * sigue
    fb = 4
    m = fb * NC
    nb = (n + fb - 1) // fb
    tot = nb * m
    G = np.zeros((tot, tot))
    G[:n * NC, :n * NC] = H
    for i in range(n * NC, tot):
        G[i, i] = 1.0
    D0 = np.stack([G[i * m:(i + 1) * m, i * m:(i + 1) * m] for i in range(nb)])
    E0 = np.stack([G[i * m:(i + 1) * m, (i + 1) * m:(i + 2) * m] for i in range(nb - 1)]) if nb > 1 else np.zeros((0, m, m))
    a, v = borde.limites(z, extra, vecinos)
    v = v + holgura
    S = S0.copy()
    s = S @ a.T - v
    falta = np.maximum(0.0, 0.6 - s)               # lo que ni en el punto de partida cabe: se afloja solo ahi (y se avisa)
    v = v - falta
    HS = (H @ S.ravel()).reshape(n, NC) + lin

    def valor(S_, s_, mu, HS_):
        return 0.5 * float((S_ * (HS_ + lin)).sum()) - mu * float(np.log(s_).sum())
    aa = np.einsum("bc,bd->bcd", a, a)
    for mu in (300.0, 60.0, 12.0, 2.5, 0.5, 0.1):
        for _ in range(9):
            s = S @ a.T - v
            g = HS - mu * (1.0 / s) @ a
            W = mu * np.einsum("kb,bcd->kcd", 1.0 / s ** 2, aa)
            D = D0.copy()
            for k in range(n):
                i, o = k // fb, (k % fb) * NC
                D[i, o:o + NC, o:o + NC] += W[k]
            gg = np.zeros(tot)
            gg[:n * NC] = -g.ravel()
            p = _tri(D, E0, gg.reshape(nb, m)).ravel()[:n * NC].reshape(n, NC)
            ds, Hp = p @ a.T, (H @ p.ravel()).reshape(n, NC)
            baja = float((g * p).sum())
            neg = ds < 0
            t = min(1.0, 0.98 * float((s[neg] / -ds[neg]).min())) if neg.any() else 1.0
            v0 = valor(S, s, mu, HS)
            while t > 1e-7 and valor(S + t * p, s + t * ds, mu, HS + t * Hp) > v0 + 1e-4 * t * baja:
                t *= 0.5
            S, HS = S + t * p, HS + t * Hp
            if -baja < 1e-3 * mu * n:
                break
    return S, float(falta.max())


# ------------------------------------------------------------------------------------------------------------- mapa
PM = 8                                             # el mapa se calcula cada 8 px y se amplia (entre medias es recto: milesimas)


def _campo(curva, T, lect, alto, S, z, x, y):
    """De donde sale cada (x, y) de la salida (px / L desde el centro; x e y, listas): dos matrices len(y) x len(x)."""
    hh = alto / 2.0 / L
    x, y = np.asarray(x, float) / z, np.asarray(y, float) / z
    ent = y.copy()
    for _ in range(3):                             # la fila de la que sale dice el instante, y el instante la fila
        d = curva(T + lect * np.clip((ent + hh) / (2 * hh), -0.1, 1.1)) - S
        ent = y + (d[:, 1] + d[:, 3] * y + d[:, 5] * y * y) / L
    a, b, r, s, e, g = [d[:, i:i + 1] / L for i in range(NC)]
    X, Y = x[None, :], y[:, None]
    return X + a - r * Y + s * X + e * X * X + g * X * Y, Y + b + r * X + s * Y + e * X * Y + g * Y * Y


def mapa(curva, T, lect, alto, S, z, ow, oh, sw=None, sh=None, zona=None, ajuste=None, junto=False):
    """Los dos mapas de cv2.remap (salida ow x oh) sobre una toma de sw x sh. zona: solo ese trozo de la salida (x0, y0, x1, y1).
    ajuste: 2 x 3 (en px / L), lo que hay que correr ademas segun la posicion en la salida (relleno). junto: en uno solo de dos capas."""
    sw, sh = sw or ow, sh or oh
    x0, y0, x1, y1 = zona or (0, 0, ow, oh)
    zw, zh = x1 - x0, y1 - y0
    hh = alto / 2.0 / L
    nx, ny = -(-zw // PM) + 2, -(-zh // PM) + 2       # una casilla de mas a cada lado: el borde tambien sale exacto
    x, y = ((np.arange(nx) - 0.5) * PM + x0) / ow * 2 - 1, (((np.arange(ny) - 0.5) * PM + y0) / oh * 2 - 1) * hh
    X, Y = _campo(curva, T, lect, alto, S, z, x, y)
    if ajuste is not None:
        X = X + ajuste[0][0] * x[None, :] + ajuste[0][1] * y[:, None] + ajuste[0][2]
        Y = Y + ajuste[1][0] * x[None, :] + ajuste[1][1] * y[:, None] + ajuste[1][2]
    # (los dos en una llamada: MEDIDO, 16 ms en vez de 26 por cuadro de 4K, y sale lo mismo)
    m = cv2.resize(np.dstack([(X + 1) * (sw / 2.0) - 0.5, (Y / hh + 1) * (sh / 2.0) - 0.5]).astype(np.float32), (nx * PM, ny * PM),
                   interpolation=cv2.INTER_LINEAR)[PM:PM + zh, PM:PM + zw]
    return m if junto else (np.ascontiguousarray(m[..., 0]), np.ascontiguousarray(m[..., 1]))


# ------------------------------------------------------------------------------------------------------------- relleno
# En las tomas muy movidas el recorte no alcanza. En vez de acercar mas, lo que falta en el borde se saca de los cuadros vecinos
# (la camara tembló: un instante antes o despues SI lo grabo), puesto en su sitio con el mismo recorrido y acabado de casar con
# flujo optico contra lo que se ve al lado
VECINOS = 12
EXTRA = 0.035                                      # cuanto borde se puede rellenar, a cada lado (parte del ancho)
PLUMA = 0.012                                      # lo que se funde con el cuadro (parte del ancho)


def _dentro(X, Y, w, h):
    """A cuantos px del borde de la toma cae cada punto (negativo: fuera)."""
    return np.minimum(np.minimum(X, w - 1 - X), np.minimum(Y, h - 1 - Y))


def _cuales(curva, T, lect, alto, S, z, k, vecinos, antes=()):
    """Los cuadros vecinos que tienen lo que le falta al k, del mas cercano al mas lejano: ([(j, zona)], cuanto queda sin tapar)."""
    hh = alto / 2.0 / L
    x, y = np.linspace(-1, 1, 65), np.linspace(-hh, hh, 37)

    def dentro(j):
        X, Y = _campo(curva, T[j], lect, alto, S, z, x, y)
        return np.minimum(1 - np.abs(X), hh - np.abs(Y)) * L
    d = dentro(k)
    falta = d < 1.0
    if not falta.any():
        return [], 0.0
    out, queda = [], falta.copy()
    # el mismo salto que tapo TODO el cuadro de antes (lo rellenado no va saltando de un instante a otro, y no se busca de mas)
    for salto in antes if len(antes) == 1 else ():
        j = k + salto
        if 0 <= j < len(T) and (dentro(j)[falta] > 0.3).all():
            f, c = np.where(falta)
            return [(j, (x[c.min()], y[f.min()], x[c.max()], y[f.max()]))], 0.0
    # primero los que tapan un buen trozo; en la segunda vuelta, lo que haya quedado suelto
    for paso, minimo in [(p, max(1, 0.05 * falta.sum())) for p in range(1, vecinos + 1)] + [(p, 1) for p in range(1, 2 * vecinos)]:
        for j in (k - paso, k + paso):
            if not 0 <= j < len(T):
                continue
            tapa = queda & (dentro(j) > 0.3)
            if tapa.sum() >= minimo:
                f, c = np.where(tapa)
                out.append((j, (x[c.min()], y[f.min()], x[c.max()], y[f.max()])))
                queda &= ~tapa
            if not queda.any():
                return out, 0.0
    return out, float(queda.sum()) / d.size


def plan_relleno(G, T, curva, lect, alto, S, z, ks, vecinos=VECINOS, topes=None):
    """{cuadro: [(vecino, zona en px de salida / tamaño, ajuste 2 x 3, ganancia, error)]} para los cuadros ks, y lo peor: (error de las
    costuras en niveles de gris, percentil 90; parte del cuadro que nadie tapa). topes: (error, hueco) de los que no vale: se mira
    primero uno de cada cuatro cuadros y, si ya se pasan, no se sigue."""
    w, plan, errores, hueco = ANCHO, {}, [], 0.0
    hh = alto / 2.0 / L
    ks = list(ks)
    muestra = ks[::4] if topes else []
    for n, k in enumerate(muestra + [k for k in ks if k not in set(muestra)]):
        if topes and n == len(muestra) and (hueco > topes[1] or (len(errores) > 4 and np.percentile(errores, 75) > topes[0])):
            return plan, (float(np.percentile(errores, 90)) if errores else 0.0, hueco)
        js, queda = _cuales(curva, T, lect, alto, S[k], z, k, vecinos, [x[0] - (k - 1) for x in plan.get(k - 1, ())])
        hueco = max(hueco, queda)
        if not js:
            continue
        Xk, Yk = mapa(curva, T[k], lect, alto, S[k], z, w, alto)
        base = cv2.remap(G[k], Xk, Yk, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        dk = _dentro(Xk, Yk, w, alto)
        for j, (x0, y0, x1, y1) in js:
            # la zona que tapa, con sitio de sobra hacia dentro para casarla
            m = 0.17
            zx0, zx1 = int(max(0, (x0 - m + 1) / 2 * w)), int(min(w, (x1 + m + 1) / 2 * w) + 0.999)
            zy0, zy1 = int(max(0, (y0 - m + hh) / (2 * hh) * alto)), int(min(alto, (y1 + m + hh) / (2 * hh) * alto) + 0.999)
            zona = (zx0, zy0, zx1, zy1)
            q = (slice(zy0, zy1), slice(zx0, zx1))
            Xj, Yj = mapa(curva, T[j], lect, alto, S[k], z, w, alto, zona=zona)
            otro = cv2.remap(G[j], Xj, Yj, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            comun = (dk[q] > 2) & (_dentro(Xj, Yj, w, alto) > 2) & (dk[q] < 0.075 * w)
            aj, gan, err = np.zeros((2, 3)), 1.0, 99.0
            if comun.sum() > 400:
                a, b = np.ascontiguousarray(base[q]), np.ascontiguousarray(otro)
                f = _dis().calc(a, b, None)
                yy, xx = np.where(comun)
                paso = max(1, len(yy) // 3000)
                yy, xx = yy[::paso], xx[::paso]
                nx, ny = (xx + zx0 + 0.5) / w * 2 - 1, ((yy + zy0 + 0.5) / alto * 2 - 1) * hh
                tex = (np.abs(cv2.Sobel(a, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(a, cv2.CV_32F, 0, 1)))[yy, xx]
                d = f[yy, xx].astype(float)
                cx, cy = nx.mean(), ny.mean()
                A = np.stack([nx - cx, ny - cy, np.ones_like(nx)], 1)
                p = np.minimum(tex, 60.0) + 1.0
                ww = p.copy()
                R = np.diag([0.02, 0.02, 1e-6]) * p.sum()
                for e in (3.0, 1.5, 1.0, 0.7):
                    c = np.linalg.solve(A.T @ (ww[:, None] * A) + R, A.T @ (ww[:, None] * d))
                    ww = p / (1 + (np.hypot(*(d - A @ c).T) / e) ** 2) ** 2
                # el flujo va de la base al vecino en px de la salida: en la toma es casi lo mismo (entre z)
                aj = np.array([[c[0, i], c[1, i], c[2, i] - c[0, i] * cx - c[1, i] * cy] for i in (0, 1)]) / L / z
                Xj, Yj = mapa(curva, T[j], lect, alto, S[k], z, w, alto, zona=zona, ajuste=aj)
                otro = cv2.remap(G[j], Xj, Yj, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                cerca = comun & (dk[q] < 0.03 * w)
                if cerca.sum() < 100:
                    cerca = comun
                u, v = a[cerca].astype(float), otro[cerca].astype(float)
                gan = float(np.clip((u.mean() + 4) / (v.mean() + 4), 0.75, 1.33))
                err = float(np.abs(cv2.blur(a.astype(np.float32) - otro.astype(np.float32) * gan, (5, 5)))[cerca].mean())
            errores.append(err)
            plan.setdefault(int(k), []).append((int(j), (zx0 / w, zy0 / alto, zx1 / w, zy1 / alto), aj, gan, err))
    return plan, (float(np.percentile(errores, 90)) if errores else 0.0, hueco)


def cuadro(toma, k, T, curva, lect, alto, S, z, parches=(), interpola=cv2.INTER_CUBIC, cero=0.0, tope=None, mapas=None):
    """El cuadro k ya corregido (un plano de imagen, del tamaño que tenga): toma(j) da el plano del cuadro j. parches: lo que le toca
    en el plan de relleno. cero: el valor que no cambia al igualar la luz del vecino (el negro, o el gris en los planos de color). mapas:
    los de este cuadro y este tamaño, si ya se tienen."""
    im = toma(k)
    h, w = im.shape[:2]
    m = mapas if mapas is not None else mapa(curva, T[k], lect, alto, S, z, w, h, junto=True)
    X, Y = m[..., 0], m[..., 1]
    out = cv2.remap(im, m, None, interpola, borderMode=cv2.BORDER_REPLICATE)
    if parches:
        pl = max(2.0, PLUMA * w)
        suma, peso, zonas = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32), []
        for j, (x0, y0, x1, y1), aj, gan, _e in parches:
            zona = (int(x0 * w), int(y0 * h), min(w, int(math.ceil(x1 * w - 1e-6))), min(h, int(math.ceil(y1 * h - 1e-6))))
            # (la zona del plan trae sitio de sobra, que sirvio para casarla: aqui, solo donde a este cuadro le falta algo)
            f = _dentro(X[zona[1]:zona[3]:8, zona[0]:zona[2]:8], Y[zona[1]:zona[3]:8, zona[0]:zona[2]:8], w, h) < pl + 1.0
            if not f.any():
                continue
            fy, fx = np.where(f.any(1))[0], np.where(f.any(0))[0]
            zona = (zona[0] + max(0, fx[0] * 8 - 8), zona[1] + max(0, fy[0] * 8 - 8), min(zona[2], zona[0] + fx[-1] * 8 + 9),
                    min(zona[3], zona[1] + fy[-1] * 8 + 9))
            q = (slice(zona[1], zona[3]), slice(zona[0], zona[2]))
            Xj, Yj = mapa(curva, T[j], lect, alto, S, z, w, h, zona=zona, ajuste=aj)
            b = np.clip((_dentro(Xj, Yj, w, h) + 1.0) / pl, 0, 1) * (1.0 - peso[q])
            v = cv2.remap(toma(j), Xj, Yj, interpola, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            suma[q] += b * ((v - np.float32(cero)) * np.float32(gan) + np.float32(cero))
            peso[q] += b
            zonas.append(q)
        for q in zonas:                            # solo donde hay parche: el resto del cuadro ni se toca
            p = peso[q]
            ve = (1.0 - np.clip((_dentro(X[q], Y[q], w, h) - 0.5) / pl, 0, 1)) * np.minimum(1.0, p * 50.0)
            m = out[q].astype(np.float32) * (1 - ve) + suma[q] / np.maximum(p, 1e-3) * ve
            out[q] = np.where(ve > 0, np.clip(m + 0.5, 0, 255 if out.dtype == np.uint8 else 65535).astype(out.dtype), out[q])
            peso[q] = 0.0                          # (dos zonas que se pisan: una sola vez)
    return out if tope is None else cv2.min(out, tope)


def dobla(curva, T, S):
    """Cuanto dobla la imagen la correccion en su peor cuadro: la perspectiva y el acercar, en px de una imagen de 960 (29-dic, mejora 3299). MEDIDO en
    ocho tomas: 23 a 102 las que se ven bien (una de regalos, 102, mirada) y 371 la que salia con el fondo hecho un remolino."""
    d = np.abs(curva(np.asarray(T, float)) - np.asarray(S, float))
    return float(d[:, 3:6].max()) if len(d) else 0.0


def se_sale(curva, T, lect, alto, S, z):
    """Cuanto se sale del cuadro la peor esquina, en % del ancho (0: nada de borde a la vista)."""
    peor = 0.0
    hh = alto / 2.0 / L
    x, y = np.linspace(-1, 1, 9), np.linspace(-hh, hh, 9)
    for k, t in enumerate(T):
        X, Y = _campo(curva, t, lect, alto, S[k], z, x, y)
        peor = max(peor, float(np.abs(X).max()) - 1.0, float(np.abs(Y).max()) - hh)
    return max(0.0, peor) * 50.0


# ------------------------------------------------------------------------------------------------------------- regla
RW = 480
_DIS = {}


def _dis():
    import threading
    k = threading.get_ident()
    if k not in _DIS:
        _DIS[k] = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
        _DIS[k].setUseMeanNormalization(True)
    return _DIS[k]


def regla(G, T, gente=None, hilos=4):
    """La otra medida, que no usa los puntos: flujo denso por tejas, solo del fondo (gente = mascaras 0-1 por cuadro o None).
    Devuelve las series acumuladas en px de un video de 1920 de ancho: "xy" (n x 2, el fondo), "estira" (n x 2: lo que la ultima
    linea se corre de lado y de alto respecto de la primera) y "persona" (n x 2) o None."""
    from concurrent.futures import ThreadPoolExecutor
    h0, w0 = G[0].shape[:2]
    rh = int(round(h0 * RW / float(w0)))
    g = [cv2.resize(x, (RW, rh), interpolation=cv2.INTER_AREA) for x in G]
    m = None if gente is None else [cv2.resize(x, (RW, rh), interpolation=cv2.INTER_AREA) for x in gente]
    NX, NY = 10, 9
    yc, xc = np.mgrid[0:NY, 0:NX]
    cx, cy = ((xc + 0.5) / NX * 2 - 1).ravel(), ((yc + 0.5) / NY * 2 - 1).ravel()
    A = np.stack([np.ones_like(cx), cx, cy], 1)

    def uno(k):
        f = _dis().calc(g[k], g[k + 1], None)
        t = np.abs(cv2.Sobel(g[k], cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g[k], cv2.CV_32F, 0, 1))
        fo = np.ones((rh, RW), bool) if m is None else m[k] < 0.2
        d, w = np.zeros((NY * NX, 2)), np.zeros(NY * NX)
        for i in range(NY):
            for j in range(NX):
                s = (slice(i * rh // NY, (i + 1) * rh // NY), slice(j * RW // NX, (j + 1) * RW // NX))
                q = fo[s] & (t[s] > 24)
                if q.sum() > 60:
                    d[i * NX + j] = np.median(f[s][q], 0)
                    w[i * NX + j] = min(1.0, q.sum() / 400.0)
        z = np.zeros((3, 2))
        if (w > 0).sum() >= 8:
            med = np.median(d[w > 0], 0)
            r = np.hypot(*(d - med).T)
            v = w / (1 + (r / 2.0) ** 2) ** 2
            for e in (1.5, 1.0, 0.6, 0.5, 0.4):
                z = np.linalg.solve(A.T @ (v[:, None] * A) + np.diag([1e-6, 0.3, 0.3]), A.T @ (v[:, None] * d))
                r = np.hypot(*(d - A @ z).T)
                v = w / (1 + (r / e) ** 2) ** 2
        pe = np.full(2, np.nan)
        if m is not None:
            q = (m[k] > 0.7) & (t > 24)
            fil = np.where((m[k] > 0.7).any(1))[0]
            if len(fil) > 10:
                q[int(fil[0] + 0.62 * (fil[-1] - fil[0])):] = False
            if q.sum() > 150:
                pe = np.median(f[q], 0)
        return z, pe, float((v > 0.3).sum()) if (w > 0).sum() >= 8 else 0.0
    with ThreadPoolExecutor(max(1, hilos)) as ex:
        R = list(ex.map(uno, range(len(g) - 1)))
    Z = np.array([r[0] for r in R])                      # n-1 x (1, x, y) x (dx, dy)
    esc = 1920.0 / RW
    ac = lambda q: np.concatenate([np.zeros((1, q.shape[1])), np.cumsum(q, 0)]) * esc      # noqa: E731
    asp = rh / float(RW)
    # de lado: dx con la altura mas dy con el ancho (un giro los tiene iguales y contrarios); de alto: dy con la altura menos
    # dx con el ancho (al acercar crecen igual)
    lado = 2 * (Z[:, 2, 0] + Z[:, 1, 1] * asp)
    alto_ = 2 * (Z[:, 2, 1] - Z[:, 1, 0] * asp)
    pe = np.array([r[1] for r in R])
    hay = np.isfinite(pe[:, 0])
    return {"xy": ac(Z[:, 0, :]), "estira": ac(np.stack([lado, alto_], 1)), "tejas": np.array([r[2] for r in R]),
            "persona": ac(np.nan_to_num(pe)) if hay.mean() > 0.6 else None, "T": np.asarray(T, float)}


def regla_fase(G, T, gente=None, hilos=4):
    """Una segunda opinion, para cuando el flujo se confunde (humo, luces que se mueven): cuanto se corrio cada teja del fondo, por
    correlacion de fase. Solo da "xy"; se compara igual que regla()."""
    from concurrent.futures import ThreadPoolExecutor
    n = 96
    esc = RW / float(G[0].shape[1])
    g = [cv2.resize(x, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA).astype(np.float32) for x in G]
    h, w = g[0].shape
    m = None if gente is None else [cv2.resize(x, (w, h), interpolation=cv2.INTER_AREA) for x in gente]
    v = cv2.createHanningWindow((n, n), cv2.CV_32F)
    ys, xs = np.linspace(4, h - n - 4, 3).astype(int), np.linspace(4, w - n - 4, 6).astype(int)

    def uno(k):
        d = []
        for y in ys:
            for x in xs:
                q = (slice(y, y + n), slice(x, x + n))
                if m is not None and (m[k][q] > 0.3).mean() > 0.35:
                    continue
                c, r = cv2.phaseCorrelate(g[k][q], g[k + 1][q], v)
                if r > 0.12 and abs(c[0]) < 30 and abs(c[1]) < 30:
                    d.append(c)
        if len(d) < 4:
            return np.zeros(2)
        d = np.array(d)
        z = np.median(d, 0)
        for e in (2.0, 1.0, 0.6):
            p = 1 / (1 + (np.hypot(*(d - z).T) / e) ** 2) ** 2
            z = (d * p[:, None]).sum(0) / p.sum()
        return z
    with ThreadPoolExecutor(max(1, hilos)) as ex:
        R = np.array(list(ex.map(uno, range(len(g) - 1))))
    xy = np.concatenate([np.zeros((1, 2)), np.cumsum(R, 0)]) * 1920.0 / RW
    return {"xy": xy, "estira": np.zeros_like(xy), "persona": None, "T": np.asarray(T, float)}


def _rms(X):
    return float(np.sqrt((np.asarray(X) ** 2).sum(-1).mean()))


def rapido(X, s):
    """Lo que se mueve mas rapido que `s` cuadros, sin contar lo que acelera o frena parejo (un vuelo que arranca no es un temblor): el
    suavizado se aplica dos veces."""
    r = X - gauss(X, s)
    return r - gauss(r, s)


def resumen(r, desde=0, hasta=None):
    """{"tiembla", "balancea", "p_tiembla", "p_balancea", "estira"} en px de 1920, en el trozo que se ve."""
    f = 1.0 / float(np.median(np.diff(r["T"])))
    q = slice(desde, hasta)
    alta = lambda X, s: _rms((X - gauss(X, s * f))[q])            # noqa: E731
    tiembla = lambda X: _rms(rapido(X, 0.15 * f)[q])               # noqa: E731
    out = {"tiembla": tiembla(r["xy"]), "balancea": alta(r["xy"], 0.9), "estira": alta(r["estira"], 0.3)}
    if r["persona"] is not None:
        out.update(p_tiembla=tiembla(r["persona"]), p_balancea=alta(r["persona"], 0.9))
    return out


def gelatina(antes, desp=None):
    """La gelatina LIMPIA: de lo que se estiran las lineas, solo lo que va con la velocidad de la camara (eso es la lectura linea
    a linea; la gente y la profundidad no la siguen). (parte del cuadro que dura la lectura, px que corre la ultima linea, lo
    seguro del dato 0-1); con `desp`, lo mismo de la toma ya corregida contra la velocidad de la ORIGINAL."""
    T = antes["T"]
    f = 1.0 / float(np.median(np.diff(T)))
    v = np.gradient(antes["xy"], axis=0)                                                      # px por cuadro
    v = v - gauss(v, 0.25 * f)
    e = (desp or antes)["estira"]
    e = e - gauss(e, 0.25 * f)
    vv, ev, ee = float((v * v).sum()), float((v * e).sum()), float((e * e).sum())
    if vv < 1e-9:
        return 0.0, 0.0, 0.0
    b = ev / vv
    return b, b * _rms(v), float(ev / math.sqrt(vv * ee)) if ee > 0 else 0.0

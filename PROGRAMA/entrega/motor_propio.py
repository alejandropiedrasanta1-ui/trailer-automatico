# -*- coding: utf-8 -*-
"""
motor_propio.py - (25-dic, la persona: «debe funcionar con DaVinci Free y Studio y Premiere Pro, y sin ellos también») De la línea
neutra (docs/LINEA.md) al video terminado, sin ningún editor: solo el ffmpeg, numpy y OpenCV que ya trae el programa.

    hacer(linea, salida, avance, cancelado, log)    el video entero (avance recibe 0-100; cancelado() corta)
    cuadro(linea, f)                                un cuadro suelto de la línea (BGR), para revisar antes de entregar
    codificador()                                   con qué se codifica aquí: NVENC, QuickSync, AMF, VideoToolbox o x265

CÓMO VA: la línea se parte en tramos, varios a la vez (_partes). Donde solo se ve una toma quieta y sin nada encima, un ffmpeg la lee,
la limpia y la codifica de un tirón (_directo). Lo demás, en tramos de unos TRAMO_S segundos: un ffmpeg por toma entrega solo los
cuadros que se ven, ya en su tamaño y recortados; aquí se componen (movimiento, fundidos, luces en «Pantalla», textos) y otro ffmpeg
los codifica en H.265 (_hacer_tramo). La tarjeta que codifica también lee las tomas (_lector); si algo no puede con ella, lo hace el
procesador. Los tramos quedan en DATOS/editor_propio/tramos/<huella de la línea>: si se corta,
al volver solo se hacen los que faltan. Lo que se está haciendo (el cuadro, la toma, lo que falta) queda en ahora.json y
ahora.jpg para la ventana (Ahora). Al final se unen sin recodificar, con la mezcla del sonido (voz, música, efectos y
ambiente con sus volúmenes, bajadas y fundidos). El -14 LUFS lo pone después masterizar, como siempre.

SI LA TARJETA FALLA A MEDIAS (se queda sin memoria, se traba o saca mal la imagen), hacer() sigue con menos tramos a la vez y, si vuelve
a fallar, rehace el video con el procesador: solo queda dicho en el registro. Se prueba con herramientas/probar_motor_propio.py --mini.
"""
import bisect
import collections
import contextlib
import hashlib
import json
import math
import os
import re
import select
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import rutas

VERSION = 4                    # cambia la huella de los tramos guardados: súbela si cambia lo que se ve
TRAMO_S = 10.0
SR = 48000
NADA = getattr(rutas, "SIN_VENTANA", 0)
_CV = {}


def _cv2():
    if "m" not in _CV:
        import cv2
        cv2.setNumThreads(2)                     # el reparto lo hacen los tramos; cada uno, sin acaparar
        _CV["m"] = cv2
    return _CV["m"]


class Cortado(Exception):
    pass


class SinCodificador(RuntimeError):
    """El codificador se cayó (no la toma ni la línea)."""


class Trabado(SinCodificador):
    """Ni acaba ni falla: con este ya no se vuelve a probar."""


# ------------------------------------------------------------------ ningún ffmpeg espera para siempre
TRABADO_S = 120.0              # un controlador de video roto no falla: se queda quieto. Pasado esto sin moverse, se corta
RESPIRO_S = 2.0                # lo que se espera antes de repetir un tramo que la tarjeta no pudo (que otro programa la suelte)
_ESPERAS, _VIGIA = {}, {}


def _vigilar():
    while True:
        time.sleep(min(1.0, TRABADO_S / 4.0))
        for p, t in list(_ESPERAS.items()):
            if time.monotonic() - t > TRABADO_S and p.poll() is None:
                p.trabado = True
                p.kill()


# (31-dic, VISTO en macOS 26, tres de tres con probar_motor_propio.py --veces 20: hora y media sin moverse) el ffmpeg que se cae mientras usa la tarjeta de
# Apple puede quedarse «saliendo» para siempre (ps lo da como E): ni está ni acaba, su tubo sigue abierto y quien le escribía o lo leía no volvía nunca, ni
# matándolo. En Mac se espera por ratos, mirando si sigue ahí de verdad. (En Windows el tubo se rompe con el proceso: como siempre)
MUERTO_S = 3.0                 # lo que se le espera al tubo de un ffmpeg que ya no está (puede quedar algo suyo por leer)


def _se_acabo(p, desde):
    """¿Ya no hay a quién esperar? desde: cuándo fue la última vez que se movió."""
    if getattr(p, "trabado", False):
        return True
    ya = time.monotonic()
    if ya - max(desde, getattr(p, "mirado", 0)) <= MUERTO_S:
        return False
    if p.poll() is not None:
        return True
    p.mirado = ya
    if sys.platform != "darwin":
        return False
    try:
        r = subprocess.run(["/bin/ps", "-o", "stat=", "-p", str(p.pid)], stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
    except Exception:
        return False
    # (dos veces seguidas: uno sano también pasa por ahí un instante, al acabar)
    antes, p.saliendo = getattr(p, "saliendo", False), bool(re.search(rb"[EZ]", r.stdout)) or not r.stdout.strip()
    return antes and p.saliendo


def _escribirle(p, datos):
    """Un cuadro entero al ffmpeg. OSError si ya no está."""
    v = memoryview(datos).cast("B")
    if os.name == "nt":
        return p.stdin.write(v)
    fd, n, desde = p.stdin.fileno(), 0, time.monotonic()
    os.set_blocking(fd, False)
    while n < len(v):
        try:
            n += os.write(fd, v[n:n + 1048576])
            desde = time.monotonic()
        except BlockingIOError:
            if not _se_mueve(fd, select.POLLOUT) and _se_acabo(p, desde):
                raise BrokenPipeError("el codificador ya no está") from None


def _se_mueve(fd, que):
    """Un cuarto de segundo, como mucho, a que ese tubo tenga algo o sitio."""
    q = select.poll()
    q.register(fd, que)
    return bool(q.poll(250))


def _leerle(p, v):
    """Lo que haya, en v; 0 = se acabó."""
    if os.name == "nt":
        return p.stdout.readinto(v)
    crudo, n, desde = p.stdout.raw, 0, time.monotonic()
    os.set_blocking(crudo.fileno(), False)
    while n < len(v):
        x = crudo.readinto(v[n:])
        if x is None:                                # (nada por ahora)
            if n:
                break
            if not _se_mueve(crudo.fileno(), select.POLLIN) and _se_acabo(p, desde):
                break
        elif not x:
            break
        else:
            n += x
    return n


def _que_acabe(p, tope=900):
    """Espera a que ese ffmpeg termine; si lo cortaron por quedarse quieto y ni así se va, OSError."""
    fin, cortado = time.monotonic() + tope, None
    while True:
        try:
            return p.wait(0.5)
        except subprocess.TimeoutExpired:
            cortado = cortado or time.monotonic()
            if time.monotonic() - cortado > MUERTO_S and _se_acabo(p, cortado):
                raise OSError("ni cortándolo se va") from None
            if time.monotonic() > fin:
                p.trabado = True
                p.kill()


def _renglones(p):
    """Lo que va diciendo, renglón a renglón."""
    if os.name == "nt":
        yield from p.stdout
        return
    queda, trozo = b"", memoryview(bytearray(4096))
    while True:
        n = _leerle(p, trozo)
        if not n:
            break
        *filas, queda = (queda + bytes(trozo[:n])).split(b"\n")
        yield from (f + b"\n" for f in filas)
    if queda:
        yield queda


@contextlib.contextmanager
def _esperando(p):
    """Mientras se espera a ese ffmpeg (que dé un cuadro, que lo tome o que acabe)."""
    if not _VIGIA:
        _VIGIA["hilo"] = threading.Thread(target=_vigilar, daemon=True, name="ffmpeg trabado")
        _VIGIA["hilo"].start()
    _ESPERAS[p] = time.monotonic()
    try:
        yield
    finally:
        _ESPERAS.pop(p, None)


# ------------------------------------------------------------------ con qué se codifica
_COD = {"n": None, "args": None, "visto": set(), "fallos": 0}
# de cada codificador, varias maneras de pedirle lo mismo: las opciones cambian de nombre entre versiones de ffmpeg (la 9 solo
# entiende «-spatial-aq»; las de antes, «-spatial_aq») y entre tarjetas. Se queda la primera que codifica de verdad
_NV = ["-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "20", "-b:v", "0", "-maxrate", "45M", "-bufsize", "90M"]
_MANERAS = {
    "hevc_nvenc": [_NV + ["-spatial-aq", "1", "-aq-strength", "8", "-rc-lookahead", "16", "-bf", "0"],
                   _NV + ["-spatial_aq", "1", "-aq-strength", "8", "-rc-lookahead", "16", "-bf", "0"],
                   _NV, ["-rc", "vbr", "-cq", "20", "-b:v", "0"]],
    # (Intel: calidad pareja, calidad fija y, en los chips que no saben ninguna de las dos, por peso)
    "hevc_qsv": [["-preset", "slow", "-global_quality", "20", "-bf", "0"], ["-global_quality", "20", "-bf", "0"], ["-q:v", "21", "-bf", "0"],
                 ["-b:v", "18M", "-maxrate", "36M"], ["-b:v", "18M"]],
    "hevc_amf": [["-quality", "quality", "-rc", "cqp", "-qp_i", "19", "-qp_p", "21"], ["-rc", "cqp", "-qp_i", "19", "-qp_p", "21"],
                 ["-b:v", "18M", "-maxrate", "36M"], ["-b:v", "18M"]],
    "hevc_videotoolbox": [["-q:v", "66", "-allow_sw", "1"], ["-b:v", "16M", "-allow_sw", "1"]],
}


def _args_cod(n, fps, liviano=False):
    if n in _MANERAS:
        return ["-c:v", n] + list(_COD["args"] or _MANERAS[n][0]) + ["-g", str(int(round(fps * 2)))]
    return ["-c:v", "libx265", "-preset", "veryfast" if liviano else "fast", "-crf", "19", "-x265-params",
            "log-level=error:info=0:bframes=0:keyint=%d" % int(round(fps * 2))]


def codificador():
    """El primero que de verdad codifica en este equipo (se prueba con 3 cuadros; una vez por proceso)."""
    if _COD["n"]:
        return _COD["n"]
    pedido = os.environ.get("TRAILER_CODIFICADOR", "").strip()
    orden = [pedido] if pedido else (["hevc_videotoolbox"] if sys.platform == "darwin" else ["hevc_nvenc", "hevc_qsv", "hevc_amf"])
    for n in orden:
        for manera in _MANERAS.get(n, ()):
            _COD["args"] = manera
            # (sin subprocess.run: al pasarse de tiempo lo mata y espera a que se vaya, y en Mac puede no irse nunca. 31-dic, VISTO)
            try:
                p = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=c=gray:s=1280x720:r=24", "-frames:v", "3",
                                      "-pix_fmt", "nv12"] + _args_cod(n, 24) + ["-f", "null", "-"], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NADA)
            except OSError:
                continue
            try:
                if _que_acabe(p, 40 if sys.platform == "darwin" else 120) == 0:
                    _COD["n"] = n
                    return n
            except OSError:                          # (ni contesta ni se va: a esa tarjeta ya no se le pregunta más)
                break
    _COD.update(n="libx265", args=None)
    return "libx265"


LECTOR = {"no": set()}         # (códec, formato de color) que la tarjeta de este equipo no sabe leer: a la primera, el procesador


def _lee_con(m, c):
    """Con qué se lee ESA toma: lo del equipo, salvo que lleve LUT o que la tarjeta ya haya dicho que no a otra igual."""
    d = _sonda(c["ruta"])
    return "" if c.get("lut") or (d.get("codec"), d.get("pix")) in LECTOR["no"] else m.lee


def _lector(cod):
    """Con qué se leen las tomas: la tarjeta que codifica también las lee. TRAILER_LEE lo fija (cuda, d3d11va, videotoolbox o
    procesador)."""
    pide = os.environ.get("TRAILER_LEE", "").strip().lower()
    if pide:
        return "" if pide == "procesador" else pide
    return {"hevc_nvenc": "cuda", "hevc_qsv": "d3d11va", "hevc_amf": "d3d11va", "hevc_videotoolbox": "videotoolbox"}.get(cod, "")


# ------------------------------------------------------------------ una toma, cuadro a cuadro
def _sonda(ruta):
    import davinci_virtual
    return davinci_virtual.sondear(ruta)


def _suave(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3.0 - 2.0 * u)


def _serie(c, prop, k, base):
    """El valor de esa propiedad en el cuadro k del clip (sus claves, en rectas o suaves)."""
    ks = c["_claves"].get(prop)
    if not ks:
        return base
    if k <= ks[0][0]:
        return ks[0][1]
    if k >= ks[-1][0]:
        return ks[-1][1]
    lo, hi = 0, len(ks) - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if ks[m][0] <= k:
            lo = m
        else:
            hi = m
    (a, va, cu), (b, vb) = ks[lo], ks[hi][:2]
    if cu == "fija":
        return va
    u = (k - a) / float(b - a)
    return va + (vb - va) * (_suave(u) if cu == "suave" else u)


class Geometria:
    """Dónde cae la imagen de un clip en la línea: escala, sitio y giro de cada cuadro."""

    def __init__(self, m, c, fw, fh):
        self.m, self.c = m, c
        W, H = m.W, m.H
        self.cuarto = 0                              # giros de 90, 180 o 270: los hace ffmpeg y la toma cuenta ya girada
        g = float(c.get("giro") or 0.0)
        esc = (min if c.get("ajuste") == "entera" else max)(W / float(fw), H / float(fh))
        if not c["_claves"].get("giro") and abs(g / 90.0 - round(g / 90.0)) < 1e-3:
            self.cuarto = int(round(g / 90.0)) % 4
            g = 0.0
        self.fw, self.fh = (fh, fw) if self.cuarto in (1, 3) else (fw, fh)
        self.esc, self.giro = esc, g
        self.lento = next((e for e in c.get("efectos") or [] if e["tipo"] == "zoom_lento"), None)
        self.quieta = not c["_claves"] and not self.lento and abs(g) < 1e-3

    def en(self, k):
        """(escala de la toma a la línea, x del centro, y del centro, giro) en el cuadro k."""
        c, m = self.c, self.m
        z = _serie(c, "zoom", k, float(c.get("zoom") or 1.0))
        x = _serie(c, "x", k, float(c.get("x") or 0.0)) * m.S
        y = _serie(c, "y", k, float(c.get("y") or 0.0)) * m.S
        g = _serie(c, "giro", k, self.giro)
        if self.lento:                               # una foto dentro del video nunca queda quieta: se aleja despacio
            # el «Dynamic Zoom» de DaVinci tal cual. MEDIDO en 6 fotos del de 30 min de la boda 62: de 1,25 a 1, con el trozo que se ve
            # creciendo parejo (de 0,8 a 1), desde que entra en su fundido hasta que sale del otro; lo que la foto esté corrida no cambia
            a, n = c["_a"] - c["desde"], c["_b"] - c["_a"]
            z /= 0.8 + 0.2 * min(1.0, max(0.0, (k - a) / float(max(1, n - 1))))
        return self.esc * z, m.W / 2.0 + x, m.H / 2.0 - y, g

    def region(self, ks):
        """El trozo de la toma (x, y, ancho, alto en sus píxeles) que se llega a ver en esos cuadros."""
        a, b, x1, y1 = 1e9, 1e9, -1e9, -1e9
        for k in ks:
            s, cx, cy, g = self.en(k)
            co, si = math.cos(math.radians(g)), math.sin(math.radians(g))
            for px, py in ((0, 0), (self.m.W, 0), (0, self.m.H), (self.m.W, self.m.H)):
                dx, dy = (px - cx) / s, (py - cy) / s
                u, v = dx * co - dy * si + self.fw / 2.0, dx * si + dy * co + self.fh / 2.0
                a, b, x1, y1 = min(a, u), min(b, v), max(x1, u), max(y1, v)
        a, b = max(0.0, a), max(0.0, b)
        return a, b, max(2.0, min(self.fw, x1) - a), max(2.0, min(self.fh, y1) - b)

    def matriz(self, k, origen, sx, sy):
        """La afín que lleva la imagen base (origen + píxel / escala) al cuadro."""
        import numpy as np
        s, cx, cy, g = self.en(k)
        co, si = math.cos(math.radians(g)), math.sin(math.radians(g))      # + = contra el reloj, con la y hacia abajo
        ox, oy = origen
        A, B = s * co / sx, s * si / sy
        C, D = -s * si / sx, s * co / sy
        rx, ry = ox - self.fw / 2.0, oy - self.fh / 2.0
        return np.float32([[A, B, cx + s * (co * rx + si * ry)], [C, D, cy + s * (-si * rx + co * ry)]])


# el ruido medido de la toma (1-5, lo dice el armado) -> hqdn3d: espacial de luz y color, temporal de luz y color. Puesto para que el
# grano que queda sea el de la entrega de DaVinci (sus DCTL N3-N5 y UltraNR en las de noche); N1 y N2 no lo necesitan
RUIDO = {3: "1.0:2.0:2.0:3.5", 4: "2.5:4.0:5.0:7.0", 5: "4.0:6.0:8.0:10.0"}
FILTRO_GIRO = {1: "transpose=2", 2: "hflip,vflip", 3: "transpose=1"}
FILTRO_ARCHIVO = {270: "transpose=1", 90: "transpose=2", 180: "hflip,vflip"}     # lo que hace ffmpeg solo cuando lee el procesador


def _par(n):
    return max(2, int(round(n / 2.0)) * 2)


class Fuente:
    """Los cuadros de un video de k0 a k1 (cuadros del clip), en orden: solo los que hacen falta, ya en BGR y a su tamaño."""

    def __init__(self, m, c, k0, k1, abre=True):
        import numpy as np
        self.m, self.c, self.np = m, c, np
        d = _sonda(c["ruta"])
        self.d = d
        fps = float(c.get("fps_fuente") or d.get("fps") or 24.0)
        self.geo = Geometria(m, c, float(d.get("ancho") or 1920), float(d.get("alto") or 1080))
        n = int(d.get("cuadros") or 1)
        if d.get("dur"):
            n = min(n, max(1, int(d["dur"] * fps + 0.5))) if d.get("media") and abs(d["media"] - fps) / fps < 0.002 else \
                max(1, int(d["dur"] * fps - 0.5))
        self.k0 = k0
        vel = float(c.get("velocidad") or 1.0)
        if c.get("curva"):
            pares = sorted((float(a), float(b)) for a, b in c["curva"])
            segs = np.interp(np.arange(k0, k1 + 1), [p[0] for p in pares], [p[1] for p in pares])
        else:
            segs = float(c.get("en_s") or 0.0) + np.arange(k0, k1 + 1) / m.fps * vel
        pos = np.clip(segs * fps, 0.0, n - 1.0)
        r = float(np.median(np.diff(pos))) if len(pos) > 1 else 1.0
        como = c.get("entre_cuadros") or "repite"
        self.inventa = r < 0.95 and como in ("inventa", "mezcla") or (      # (30 c/s en una línea de 24, con el flujo óptico puesto)
            como == "inventa" and r < 2.5 and abs(r - round(r)) > 0.01)
        self.flujo = como == "inventa"
        self.dos = r > 1.4 and como == "mezcla"
        base = np.floor(pos + 0.02).astype(int)
        self.frac = pos - base
        self.idx = base - base[0]
        quiere = set(self.idx.tolist())
        if self.inventa or self.dos:
            quiere |= set((self.idx + 1).tolist())
        quiere = sorted(i for i in quiere if base[0] + i <= n - 1) or [0]
        self.quiere, self.fps_c, self.base0 = quiere, fps, int(base[0])
        self._sitio(k0, k1)
        if abre:
            self._abrir(_lee_con(m, c))
        self.leidos, self.ultimo, self.guard, self.acabo = 0, None, {}, False
        self.pares = {}

    def _sitio(self, k0, k1):
        """Qué trozo de la toma hace falta y a qué tamaño: (x, y, ancho, alto) en sus píxeles -> self.w x self.h."""
        g, W, H = self.geo, self.m.W, self.m.H
        self.relleno = any(e["tipo"] in ("relleno_lados", "fondo_borroso") for e in self.c.get("efectos") or [])
        if g.quieta and not self.relleno:            # lo normal: ffmpeg ya entrega el trozo que se ve, a su tamaño
            s, cx, cy, _g = g.en(k0)
            x, y, w, h = g.region([k0])
            self.x0, self.y0 = int(round(cx + (x - g.fw / 2.0) * s)), int(round(cy + (y - g.fh / 2.0) * s))
            self.w = max(2, min(W - self.x0, int(round(w * s))))
            self.h = max(2, min(H - self.y0, int(round(h * s))))
            if abs(self.w - W) <= 1 and self.x0 == 0:
                self.w = W
            if abs(self.h - H) <= 1 and self.y0 == 0:
                self.h = H
            self.fija = True
        else:                                        # se mueve: una base con todo lo que se verá, y cada cuadro se coloca aquí
            ks = range(k0, k1 + 1)
            x, y, w, h = (0.0, 0.0, g.fw, g.fh) if self.relleno else g.region(ks)
            s = max(g.en(k)[0] for k in ks)
            for e in self.c.get("efectos") or ():    # (el fondo va borroso: con el tamaño de lo que va delante sobra)
                if e["tipo"] == "fondo_borroso":
                    s = max(W / g.fw, H / g.fh) * float(e.get("zoom") or 1.0)
            s = min(1.0, s)
            x, y = math.floor(x), math.floor(y)
            w, h = min(g.fw - x, math.ceil(w) + 2), min(g.fh - y, math.ceil(h) + 2)
            self.w, self.h = max(2, int(round(w * s))), max(2, int(round(h * s)))
            self.origen, self.sx, self.sy = (x, y), self.w / float(w), self.h / float(h)
            self.fija = False
        self.trozo = (int(round(x)), int(round(y)), int(round(w)), int(round(h)))

    def filtros(self, lee):
        """(lo que va antes de -i, los filtros hasta dejar la toma derecha, en su trozo y sin ruido, con qué se escala lo que falte:
        None = ya está a su tamaño, en yuv420p). lee (_lector): «cuda», la NVIDIA la lee y la achica y el procesador solo recorta;
        «d3d11va» o «videotoolbox», la tarjeta la lee y el procesador hace lo demás; «», todo el procesador."""
        c, d, g = self.c, self.d, self.geo
        x, y, w, h = self.trozo
        fps, limpia = self.fps_c, RUIDO.get(int(c.get("ruido") or 0))
        fi, entero = [], (x, y) == (0, 0) and (w, h) == (int(g.fw), int(g.fh))
        # «Super Scale» puesto en Ajustes y la toma sale agrandada: Lanczos y la nitidez adaptable de AMD (CAS), que es libre
        afila = "cas=strength=0.55:planes=1" if c.get("agranda") and self.w > 1.2 * w else ""
        if c.get("nitidez"):                         # «Nitidez» de Ajustes, en los planos un poco blandos
            afila = "cas=strength=%.2f:planes=1" % (NITIDEZ * float(c["nitidez"]))
        pasos = [f for f in ("hqdn3d=" + limpia if limpia else "", afila) if f] if not c.get("lut") else []
        media = float(d.get("media") or fps)
        if abs(media - fps) / fps > 0.0004:          # cadencia variable (un celular): a cuadros parejos por su hora
            fi.append("fps=%s:round=near" % _fraccion(fps))
        if self.quiere != list(range(len(self.quiere))):
            fi.append("select='%s'" % _elige(self.quiere))
        gira = [f for f in ("hflip" if "h" in str(c.get("voltea") or "") else "", "vflip" if "v" in str(c.get("voltea") or "") else "",
                            FILTRO_GIRO.get(g.cuarto, "")) if f]
        if lee == "cuda":
            ex, ey = self.w / float(w), self.h / float(h)
            tw, th = _par(g.fw * ex), _par(g.fh * ey)                    # la toma entera, ya a su tamaño (derecha)
            acostada = (int(d.get("giro") or 0) in (90, 270)) != (g.cuarto in (1, 3))
            fi.append("scale_cuda=%d:%d:interp_algo=lanczos:format=yuv420p,hwdownload,format=yuv420p" % ((th, tw) if acostada else (tw, th)))
            fi += [f for f in (FILTRO_ARCHIVO.get(int(d.get("giro") or 0), ""),) if f] + gira
            if not entero:
                fi.append("crop=%d:%d:%d:%d:exact=1" % (min(tw, self.w), min(th, self.h), max(0, min(tw - self.w, int(round(x * ex)))),
                                                        max(0, min(th - self.h, int(round(y * ey))))))
            bien = min(tw, self.w) == self.w and min(th, self.h) == self.h
            return ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda", "-noautorotate"], fi + pasos, None if bien else "bicubic"
        if lee:                                      # (la tarjeta entrega nv12 o p010: recortarlos en un punto impar cambia U por V)
            fi.append("format=yuv420p|yuv420p10le")
        if c.get("lut"):
            r_lut = _ruta_lut(c["lut"])
            if r_lut:
                fi.append("scale=in_color_matrix=%s:in_range=tv:out_range=pc,format=gbrp10le,lut3d=file='%s'" % (
                    _matriz(d), r_lut.replace("\\", "/").replace(":", "\\:")))
        fi += gira
        if not entero:
            # (28-dic, VISTO en un vertical con tomas firmes, que van en 10 bits: la imagen entera morada y verde) en un punto impar, ffmpeg
            # corta por la mitad el color de un video de 10 bits: se empieza un píxel de la TOMA antes, que no se nota. (Con la LUT ya va en RGB.)
            fi.append("crop=%d:%d:%d:%d:exact=1" % (w, h, x if c.get("lut") else x - x % 2, y))
        como = "lanczos" if w > self.w or afila else "bicubic"
        if pasos:                                    # (en YUV y ya al tamaño del video: el grano que queda es el que se ve)
            fi += ["scale=%d:%d:flags=%s+accurate_rnd" % (_par(self.w), _par(self.h), como), "format=yuv420p"] + pasos
            como = None if (_par(self.w), _par(self.h)) == (self.w, self.h) else "bicubic"
        return ["-hwaccel", lee] if lee else [], fi, como

    def _abrir(self, lee):
        """El ffmpeg de esta toma: sus cuadros, en BGR y a su tamaño, por un tubo."""
        c, fps = self.c, self.fps_c
        self.lee = lee
        entrada, fi, como = self.filtros(lee)
        fi += ["scale=%d:%d:flags=%s+accurate_rnd+full_chroma_int:in_color_matrix=%s:out_range=pc" % (
            self.w, self.h, como or "bicubic", _matriz(self.d))] + _con_tono(c) + ["format=bgr24"]
        t0 = max(0.0, (self.base0 - 0.25) / fps)
        cmd = ["ffmpeg", "-v", "error", "-nostdin", "-threads", "1" if lee else str(self.m.hilos_dec)] + entrada + [
            "-ss", "%.6f" % t0, "-i", c["ruta"], "-an", "-sn", "-dn", "-map", "0:v:0", "-vf", ",".join(fi), "-fps_mode", "passthrough",
            "-frames:v", str(len(self.quiere)), "-f", "rawvideo", "-"]
        self.p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  bufsize=self.w * self.h * 3, creationflags=NADA)
        self.err = []
        threading.Thread(target=lambda p=self.p, e=self.err: e.append(p.stderr.read()), daemon=True).start()

    def _leer(self, i):
        """El cuadro i (desde el primero pedido); si la toma se acabó, el último que hubo."""
        np = self.np
        if i in self.guard:
            return self.guard[i]
        while self.leidos < len(self.quiere) and self.quiere[self.leidos] <= i and not self.acabo:
            a = np.empty((self.h, self.w, 3), np.uint8)
            v, n = memoryview(a).cast("B"), 0
            while n < len(v):
                with _esperando(self.p):
                    x = _leerle(self.p, v[n:])
                if not x:
                    self.acabo = True
                    break
                n += x
            if self.acabo:
                break
            j = self.quiere[self.leidos]
            self.leidos += 1
            self.ultimo = a
            self.guard[j] = a
            for q in [q for q in self.guard if q < i - 1]:
                self.guard.pop(q)
        if i in self.guard:
            return self.guard[i]
        if self.acabo and self.lee and self.leidos < len(self.quiere):
            # la tarjeta no lee esta toma (su códec, o no le queda memoria): lo que falta, el procesador
            self.cerrar()
            if not self.leidos:
                LECTOR["no"].add((self.d.get("codec"), self.d.get("pix")))
            self.quiere, self.leidos, self.acabo = self.quiere[self.leidos:], 0, False
            self._abrir("")
            return self._leer(i)
        if self.ultimo is None:
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.p.wait(10)
            raise RuntimeError("%s no dio ni un cuadro (%s)" % (os.path.basename(self.c["ruta"]), b"".join(
                x for x in self.err if x).decode("utf-8", "replace")[-300:].strip()))
        return self.guard[max(self.guard)] if self.guard else self.ultimo

    def base(self, k):
        j = min(max(0, k - self.k0), len(self.idx) - 1)
        i, u = int(self.idx[j]), float(self.frac[j])
        a = self._leer(i)
        if self.dos:
            return _cv2().addWeighted(a, 0.5, self._leer(i + 1), 0.5, 0)
        if not self.inventa or u < 0.07:
            return a
        b = self._leer(i + 1)
        if u > 0.93 or b is a:
            return b
        if not self.flujo:
            return _cv2().addWeighted(a, 1.0 - u, b, u, 0)
        if i not in self.pares:
            self.pares = {i: _flujos(a, b)}
        return _entre(a, b, self.pares[i], u)

    def cerrar(self):
        try:
            self.p.stdout.close()
            self.p.kill()
            self.p.wait(5)
        except Exception:
            pass


def _elige(ns):
    """La expresión de «select» con esos cuadros: las seguidas juntas y sumadas de dos en dos (ffmpeg no acepta una cuenta de más
    de ~100 sumas en fila: una toma de más de 4 s no se dejaba leer)."""
    filas = []
    for n in ns:
        if filas and n == filas[-1][1] + 1:
            filas[-1][1] = n
        else:
            filas.append([n, n])
    t = ["eq(n\\,%d)" % a if a == b else "between(n\\,%d\\,%d)" % (a, b) for a, b in filas]
    while len(t) > 1:
        t = ["(%s+%s)" % (t[i], t[i + 1]) if i + 1 < len(t) else t[i] for i in range(0, len(t), 2)]
    return t[0]


def _fraccion(f):
    for n in (24, 30, 48, 60, 120):
        if abs(f - n / 1.001) < 0.006:
            return "%d000/1001" % n
    return "%g" % f


def _matriz(d):
    """La matriz de color con que se lee la toma (sin marca: la de alta definición, como DaVinci)."""
    m = str(d.get("matriz") or "")
    return {"bt2020nc": "bt2020", "bt2020c": "bt2020", "smpte170m": "bt601", "bt470bg": "bt601"}.get(m, "bt709")


def _ruta_lut(lut):
    n = os.path.basename(str(lut).replace("\\", "/"))
    for r in (lut, os.path.join(rutas.PROGRAMA, "dctl", n), os.path.join(rutas.PROGRAMA, "dctl", n + ".cube")):
        if str(r).lower().endswith(".cube") and os.path.isfile(r):
            return r
    return None


# ------------------------------------------------------------------ «Igualar luz y color» y «Nitidez» de Ajustes
NITIDEZ = 0.70                 # fuerza de CAS con «nitidez» 1 (medida contra dctl/XV_NITIDEZ_FUERTE, lo que lleva en DaVinci)
LADO_CUBO = 33


def _cdl(x, p):
    """La corrección de luz de DaVinci (ASC CDL): pendiente, desplazo, potencia y saturación (con la luz de Rec.709)."""
    import numpy as np
    x = np.power(np.clip(x * np.array(p["pendiente"]) + np.array(p["desplazo"]), 0.0, 1.0), np.array(p["potencia"]))
    y = (x * np.array([0.2126, 0.7152, 0.0722])).sum(-1, keepdims=True)
    return np.clip(y + (x - y) * float(p["satura"]), 0.0, 1.0)


# dctl/XV_COLOR_NODO3.dctl y ..._FUERTE.dctl: (verdes, piel, viveza, contraste, medio, hombro)
RECETAS = {"suave": (0.35, 1.02, 1.10, 0.22, 0.38, 0.82), "fuerte": (0.70, 1.06, 1.25, 0.45, 0.38, 0.82)}


def _receta(x, cual):
    """Lo mismo que hace el DCTL del nodo 3: verdes más vivos, piel cuidada, contraste en la luz y las luces dobladas sin quemar."""
    import numpy as np
    verdes, piel, viveza, contraste, medio, hombro = RECETAS[cual]
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    mx, mn = x.max(-1), x.min(-1)
    c = mx - mn + 1e-6
    h = np.where(mx == r, np.fmod((g - b) / c, 6.0), np.where(mx == g, (b - r) / c + 2.0, (r - g) / c + 4.0))
    h = np.where(h < 0.0, h + 6.0, h) * 60.0

    def ventana(a, z, borde):
        return np.minimum(np.clip((h - (a - borde)) / borde, 0, 1), np.clip((z + borde - h) / borde, 0, 1))
    colorido = np.clip((c / (mx + 1e-6) - 0.06) / 0.10, 0, 1)
    k = (1.0 + verdes * ventana(58.0, 165.0, 15.0) * colorido) * (1.0 - ventana(8.0, 45.0, 12.0) * colorido * (1.0 - piel / viveza))
    luz = np.array([0.2126, 0.7152, 0.0722])
    y = (x * luz).sum(-1)
    x = y[..., None] + k[..., None] * (x - y[..., None])
    lo = np.maximum((x * luz).sum(-1), 1e-4)
    q = np.clip(lo, 0, 1)
    t = np.where(q < medio, q / (2.0 * medio), 0.5 + (q - medio) / (2.0 * (1.0 - medio)))
    t = t + contraste * (t * t * (3.0 - 2.0 * t) - t)
    x = x * (np.where(t < 0.5, t * 2.0 * medio, medio + (t - 0.5) * 2.0 * (1.0 - medio)) / lo)[..., None]
    m = x.max(-1)
    m2 = hombro + (1.0 - hombro) * (1.0 - np.exp(-(np.maximum(m, hombro) - hombro) / (1.0 - hombro)))
    return np.clip(x * np.where(m > hombro, m2 / np.maximum(m, 1e-6), 1.0)[..., None], 0.0, 1.0)


def _tono(x, pasos):
    for p in pasos:
        x = _receta(x, p["receta"]) if p.get("receta") else _cdl(x, p)
    return x


def _con_tono(c):
    """Los filtros de su corrección de color (la toma llega en RGB): un cubo hecho una vez con esos pasos."""
    pasos = c.get("tono")
    if not pasos:
        return []
    import numpy as np
    ruta = os.path.join(rutas.DATOS, "editor_propio", "cubos", hashlib.sha1(json.dumps([1, LADO_CUBO, pasos], sort_keys=True).encode()
                                                                            ).hexdigest()[:16] + ".cube")
    if not os.path.isfile(ruta):
        e = np.linspace(0.0, 1.0, LADO_CUBO)
        b, g, r = np.meshgrid(e, e, e, indexing="ij")        # en un .cube el rojo es el que corre primero
        x = _tono(np.stack([r, g, b], -1).reshape(-1, 3), pasos)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        tmp = "%s.%d.tmp" % (ruta, threading.get_ident())
        with open(tmp, "w", encoding="ascii") as f:
            f.write("LUT_3D_SIZE %d\n" % LADO_CUBO + "".join("%.6f %.6f %.6f\n" % tuple(q) for q in x))
        os.replace(tmp, ruta)
    return ["format=gbrp10le", "lut3d=file='%s':interp=tetrahedral" % ruta.replace("\\", "/").replace(":", "\\:")]


def _flujos(a, b):
    """El movimiento de un cuadro al otro (en los dos sentidos), medido en pequeño."""
    cv2 = _cv2()
    h, w = a.shape[:2]
    f = min(1.0, 720.0 / max(w, h))
    t = (max(16, int(w * f)), max(16, int(h * f)))
    ga, gb = (cv2.cvtColor(cv2.resize(x, t, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for x in (a, b))
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    return dis.calc(ga, gb, None), dis.calc(gb, ga, None), w / float(t[0])


_MALLA = {}


def _malla(h, w):
    import numpy as np
    m = _MALLA.get((h, w))
    if m is None:
        if len(_MALLA) > 5:
            _MALLA.clear()
        m = _MALLA[(h, w)] = _cv2().merge(list(np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))))
    return m


def _entre(a, b, fl, u):
    """El cuadro que falta entre dos, a la fracción u: cada uno se lleva a su sitio siguiendo el movimiento y se funden."""
    import numpy as np
    cv2 = _cv2()
    f01, f10, esc = fl
    h, w = a.shape[:2]
    ft0 = cv2.addWeighted(f01, -(1.0 - u) * u, f10, u * u, 0)
    ft1 = cv2.addWeighted(f01, (1.0 - u) * (1.0 - u), f10, -u * (1.0 - u), 0)

    def llevar(im, ft):
        ft = cv2.scaleAdd(cv2.resize(ft, (w, h), interpolation=cv2.INTER_LINEAR), esc, _malla(h, w))
        return cv2.remap(im, ft, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    ia, ib = llevar(a, ft0), llevar(b, ft1)
    # donde los dos no se ponen de acuerdo (algo que aparece o se tapa), manda el más cercano en el tiempo (medido en pequeño)
    t = (max(16, w // 4), max(16, h // 4))
    dif = cv2.absdiff(cv2.resize(ia, t, interpolation=cv2.INTER_AREA), cv2.resize(ib, t, interpolation=cv2.INTER_AREA))
    dif = cv2.GaussianBlur(cv2.cvtColor(dif, cv2.COLOR_BGR2GRAY), (0, 0), 0.8).astype(np.float32)
    p = np.clip((dif - 14.0) / 30.0, 0.0, 1.0)
    if float(p.mean()) > 0.25:                       # un destello o un cambio de plano: sin inventar
        return a if u < 0.5 else b
    pb = cv2.resize(u * (1.0 - p) + (1.0 if u >= 0.5 else 0.0) * p, (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.blendLinear(ia, ib, 1.0 - pb, pb)


class Foto:
    """Una foto (o un gráfico) ya leída al tamaño que se va a ver."""

    def __init__(self, m, c, k0, k1):
        import numpy as np
        cv2 = _cv2()
        d = _sonda(c["ruta"])
        fw, fh = float(d.get("ancho") or 1920), float(d.get("alto") or 1080)
        self.geo = g = Geometria(m, c, fw, fh)
        s = max(g.en(k)[0] for k in range(k0, k1 + 1))
        modo = cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION
        if s < 0.26:
            modo = cv2.IMREAD_REDUCED_COLOR_4 | cv2.IMREAD_IGNORE_ORIENTATION
        elif s < 0.52:
            modo = cv2.IMREAD_REDUCED_COLOR_2 | cv2.IMREAD_IGNORE_ORIENTATION
        im = cv2.imdecode(np.fromfile(c["ruta"], np.uint8), modo)
        if im is None:
            from PIL import Image
            im = np.asarray(Image.open(c["ruta"]).convert("RGB"))[..., ::-1].copy()
        for _ in range(g.cuarto):
            im = cv2.rotate(im, cv2.ROTATE_90_COUNTERCLOCKWISE)
        if "h" in str(c.get("voltea") or ""):
            im = im[:, ::-1].copy()
        s = min(1.0, s)
        w, h = max(2, int(round(g.fw * s))), max(2, int(round(g.fh * s)))
        if (w, h) != (im.shape[1], im.shape[0]):
            im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA if w < im.shape[1] else cv2.INTER_CUBIC)
        self.im, self.origen, self.sx, self.sy = im, (0.0, 0.0), w / g.fw, h / g.fh
        self.fija = False
        self.relleno = any(e["tipo"] in ("relleno_lados", "fondo_borroso") for e in c.get("efectos") or [])
        self.hecha = None

    def base(self, _k):
        return self.im

    def cerrar(self):
        self.im = self.hecha = None


# ------------------------------------------------------------------ el tramo: todas las capas de cada cuadro
LADOS_QUITA, LADOS_DESENFOQUE = 0.05, 6.0 / 1080.0
# el «Cine Bars» del molde: el alto de cada barra en un cuadro de 1080, cada 3 cuadros de sus 76. MEDIDO en dos renders de DaVinci (los
# tres primeros valores, supuestos: ahí lo tapa la intro)
TELON = (540, 539, 536, 530, 520, 507, 489, 468, 443, 415, 383, 347, 308, 264, 222, 184, 148, 117, 90, 66, 46, 29, 16, 7, 1, 0)


class Montaje:
    """La línea lista para pintar: qué capas hay en cada cuadro y cómo se ve cada una."""

    def __init__(self, linea, hilos_dec=4, lee=""):
        self.l, self.lee = linea, lee                # lee: con qué se leen las tomas (_lector)
        e = linea.get("entrega") or {}
        self.fps = float(linea["fps"])
        self.S = float(e.get("ancho") or linea["ancho"]) / float(linea["ancho"])
        self.W, self.H = int(round(linea["ancho"] * self.S)) // 2 * 2, int(round(linea["alto"] * self.S)) // 2 * 2
        self.hilos_dec = hilos_dec
        self.clips = {}
        por = {}
        for c in linea["clips"]:
            c = dict(c)
            c["_a"], c["_b"] = int(c["desde"]), int(c["desde"]) + int(c["dura"])
            cl = {}
            for q in c.get("claves") or []:
                cl.setdefault(q["prop"], []).append((float(q["cuadro"]), float(q["valor"]), q.get("curva") or "lineal"))
            c["_claves"] = {p: sorted(v) for p, v in cl.items()}
            self.clips[c["id"]] = c
            por.setdefault(int(c["pista"]), []).append(c)
        self.tr = {}
        for t in linea.get("transiciones") or []:
            t = dict(t)
            self.tr.setdefault(int(t["pista"]), []).append(t)
            a, b = int(t["en"]), int(t["en"]) + int(t["dura"])
            for lado in ("sale", "entra"):
                c = self.clips.get(t.get(lado))
                if c is not None:
                    c["_a"], c["_b"] = min(c["_a"], a), max(c["_b"], b)
        # por pista: los clips en orden y dónde empieza cada uno (el de un cuadro se halla por mitades: el de 30 min tiene ~900)
        self.pistas = []
        for np_, cs in sorted(por.items()):
            cs.sort(key=lambda c: c["desde"])
            ts = sorted(self.tr.get(np_, ()), key=lambda t: t["en"])
            self.pistas.append((np_, cs, [c["desde"] for c in cs], ts, [t["en"] for t in ts]))
        self.textos = {}
        vistos = []
        for t in sorted(linea.get("textos") or [], key=lambda t: -float(t.get("tam") or 0)):
            n = "".join(ch for ch in t["texto"].upper() if ch.isalnum())     # el mismo título dos veces a la vez: solo el grande
            if any(n == v[0] and t["desde"] < v[2] and t["desde"] + t["dura"] > v[1] for v in vistos):
                continue
            vistos.append((n, t["desde"], t["desde"] + t["dura"]))
            self.textos.setdefault(t.get("clip"), []).append(t)
        self._pint, self._can, self._vel = {}, threading.Lock(), {}

    # --- qué se ve
    def _fuerza(self, c, f):
        k, d = f - int(c["desde"]), int(c["dura"])
        v = _serie(c, "opacidad", k, float(c.get("opacidad", 1.0)))
        if c.get("entra") and k < c["entra"]:
            v *= max(0.0, (k + 0.5) / float(c["entra"]))
        if c.get("sale") and k >= d - c["sale"]:
            v *= max(0.0, (d - k - 0.5) / float(c["sale"]))
        return max(0.0, min(1.0, v))

    def capas(self, f):
        """De abajo a arriba: [(clip, cuadro del clip, fuerza, mezcla)]; mezcla = (otro clip, su cuadro, cuánto del otro)."""
        out = []
        for _np, clips, inicios, ts, ens in self.pistas:
            i = bisect.bisect_right(ens, f) - 1
            t = ts[i] if i >= 0 and f < ts[i]["en"] + ts[i]["dura"] else None
            if t is not None:
                u = (f - t["en"] + 0.5) / float(t["dura"])
                a, b = self.clips.get(t.get("sale")), self.clips.get(t.get("entra"))
                if a is not None and b is not None:
                    out.append((a, f - a["desde"], self._fuerza(a, min(f, a["desde"] + a["dura"] - 1)), (b, f - b["desde"], u, t)))
                    continue
                c = a or b
                if c is not None and c["desde"] <= f < c["desde"] + c["dura"]:
                    out.append((c, f - c["desde"], self._fuerza(c, f) * ((1.0 - u) if a is not None else u), None))
                    continue
            i = bisect.bisect_right(inicios, f) - 1
            c = clips[i] if i >= 0 and f < clips[i]["desde"] + clips[i]["dura"] else None
            if c is not None:
                out.append((c, f - c["desde"], self._fuerza(c, f), None))
        # lo que queda tapado entero por una capa de encima no se pide
        for i in range(len(out) - 1, 0, -1):
            c, k, v, mez = out[i]
            if v >= 0.999 and self._tapa(c, k) and (mez is None or self._tapa(mez[0], mez[1])):
                return out[i:]
        return out

    def sola(self, f):
        """La toma de ese cuadro si es UNA sola, quieta, que lo tapa todo y sin nada encima; None si hay que componerlo."""
        q = self.capas(f)
        if len(q) != 1 or q[0][3] is not None or q[0][2] < 0.999:
            return None
        c = q[0][0]
        if "_sola" not in c:
            c["_sola"] = False
            if c["tipo"] == "video" and not (c.get("recorte") or c.get("lut") or c.get("curva") or c["_claves"] or c.get("efectos")
                                             or self.l.get("franjas")) and self._tapa(c, 0):
                r = float(c.get("fps_fuente") or _sonda(c["ruta"]).get("fps") or 24.0) * float(c.get("velocidad") or 1.0) / self.fps
                c["_sola"] = r > 0.999 and c.get("entre_cuadros") in (None, "repite")
        return c if c["_sola"] else None

    def _tapa(self, c, k):
        if c["tipo"] not in ("video", "foto") or c.get("modo", "normal") != "normal" or c.get("recorte"):
            return False
        if "_llena" not in c:
            if any(e["tipo"] in ("relleno_lados", "fondo_borroso") for e in c.get("efectos") or []):
                c["_llena"] = True
            else:
                d = _sonda(c["ruta"])
                g = Geometria(self, c, float(d.get("ancho") or 1), float(d.get("alto") or 1))
                ok = bool(d.get("ancho"))
                for q in sorted({0, int(c["dura"]) - 1} | {int(p[0]) for v in c["_claves"].values() for p in v[:: max(1, len(v) // 8)]}):
                    s, cx, cy, gi = g.en(q)
                    w, h = g.fw * s / 2.0 + 1.5, g.fh * s / 2.0 + 1.5
                    ok = ok and abs(gi) < 6 and cx - w <= 0 and cx + w >= self.W and cy - h <= 0 and cy + h >= self.H
                c["_llena"] = ok
        return c["_llena"]

    # --- pintar
    def _pintor(self, t):
        with self._can:
            p = self._pint.get(t["id"])
            if p is None:
                import textos_propios
                d = dict(t, tam=float(t.get("tam") or 40) * self.S)
                p = self._pint[t["id"]] = textos_propios.Texto(d, self.W, self.H, self.fps)
        return p

    def _velo(self, e):
        """La mancha oscura y suave que va detrás de un título: su alfa (uint8→float32), hecha una vez."""
        import numpy as np
        cv2 = _cv2()
        f = e.get("forma")
        clave = json.dumps(e, sort_keys=True)
        with self._can:
            if clave not in self._vel:
                W, H = self.W // 4, self.H // 4
                if not f:
                    a = np.full((self.H, self.W), float(e.get("fuerza", e.get("alfa", 0.3))), np.float32)
                elif e["tipo"] == "velo" if "tipo" in e else False:
                    # detrás de un título: una sombra sin borde. Abajo, el degradado de siempre desde el pie del cuadro; en
                    # medio, una mancha que se apaga sola hacia los lados (la elipse de Fusion se veía como una franja)
                    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
                    alto = f["alto"] * W / float(H)
                    if f["y"] > 0.68:
                        a = np.clip((ys / H - (f["y"] - 1.9 * alto)) / max(0.05, 2.1 * alto), 0.0, 1.0)
                        a = a * a * (3 - 2 * a) * 0.9
                    else:
                        r = ((xs / W - f["x"]) / (0.62 * f["ancho"])) ** 2 + ((ys / H - f["y"]) / (1.0 * alto)) ** 2
                        a = np.exp(-1.6 * r) * 0.85
                    a = cv2.resize(a, (self.W, self.H), interpolation=cv2.INTER_CUBIC) * float(e.get("fuerza", 0.5))
                else:                                # en Fusion el ancho y el alto de la elipse van en anchos de imagen
                    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
                    dx = (xs / W - f["x"]) / max(0.05, f["ancho"] / 2.0)
                    dy = (ys / H - f["y"]) / max(0.02, f["alto"] / 2.0 * W / float(H))
                    r = np.sqrt(dx * dx + dy * dy)
                    b = max(0.25, f["suave"] * 4.0)
                    a = np.clip((1.0 + b / 2.0 - r) / b, 0.0, 1.0)
                    a = cv2.resize(a * a * (3 - 2 * a), (self.W, self.H), interpolation=cv2.INTER_CUBIC) * float(e.get("fuerza", 0.5))
                self._vel[clave] = a.astype(np.float32)
            return self._vel[clave]

    def imagen(self, c, k, fuentes):
        """(x, y, BGR) de una toma o una foto en su cuadro k."""
        cv2 = _cv2()
        s = fuentes(c)
        im = s.base(k)
        if s.fija:
            return self._efectos(c, k, s.x0, s.y0, im)
        if s.relleno:
            return self._con_fondo(c, k, s, im)
        if isinstance(s, Foto) and s.geo.quieta:
            if s.hecha is None:
                s.hecha = cv2.warpAffine(im, s.geo.matriz(k, s.origen, s.sx, s.sy), (self.W, self.H), flags=cv2.INTER_LINEAR,
                                         borderMode=cv2.BORDER_REPLICATE if self._tapa(c, k) else cv2.BORDER_CONSTANT)
            return self._efectos(c, k, 0, 0, s.hecha)
        borde = cv2.BORDER_REPLICATE if self._tapa(c, k) else cv2.BORDER_CONSTANT
        est = next((e for e in c.get("efectos") or [] if e["tipo"] == "estela"), None)
        if est and k > 0:                            # el desenfoque del propio movimiento: varios instantes de ese cuadro
            import numpy as np
            sub, ob = 6, float(est.get("obturador") or 180.0) / 360.0
            suma = np.zeros((self.H, self.W, 3), np.float32)
            for j in range(sub):
                q = k + (j / float(sub - 1) - 0.5) * ob
                cv2.accumulate(cv2.warpAffine(im, s.geo.matriz(q, s.origen, s.sx, s.sy), (self.W, self.H), flags=cv2.INTER_LINEAR,
                                              borderMode=borde), suma)
            out = cv2.convertScaleAbs(suma, alpha=1.0 / sub)
        else:
            out = cv2.warpAffine(im, s.geo.matriz(k, s.origen, s.sx, s.sy), (self.W, self.H),
                                 flags=cv2.INTER_CUBIC if s.sx > 0.999 else cv2.INTER_LINEAR, borderMode=borde)
        return self._efectos(c, k, 0, 0, out)

    def _estirada(self, k, s, im):
        """La toma entera (vertical en un video horizontal) y los lados llenos con ella misma estirada: el «Blanking Fill» de DaVinci.
        MEDIDO en 5 tomas del de 30 min de la boda 62 (error 1,4 de 255): le quita un 5 % a cada lado, estira lo que queda hasta llenar
        el cuadro, con su misma luz, y desenfoca 6 px (en 1080) antes de estirar."""
        cv2 = _cv2()
        W, H = self.W, self.H
        M = s.geo.matriz(k, s.origen, s.sx, s.sy)
        h, w = im.shape[:2]
        x0, y0, x1, y1 = M[0, 2], M[1, 2], M[0, 2] + M[0, 0] * w, M[1, 2] + M[1, 1] * h
        qx, qy = (LADOS_QUITA, 0.0) if x1 - x0 < W - 1 else (0.0, LADOS_QUITA)         # a los lados, o arriba y abajo
        trozo = im[int(round(h * qy)):int(round(h * (1 - qy))), int(round(w * qx)):int(round(w * (1 - qx)))]
        chico = 1.0 / 3.0                            # (desenfocado se hace en pequeño: se ve igual y cuesta diez veces menos)
        ch = cv2.resize(trozo, (max(8, int((x1 - x0) * (1 - 2 * qx) * chico)), max(8, int((y1 - y0) * (1 - 2 * qy) * chico))),
                        interpolation=cv2.INTER_AREA)
        ch = cv2.GaussianBlur(ch, (0, 0), LADOS_DESENFOQUE * min(W, H) * chico, borderType=cv2.BORDER_REPLICATE)
        out = cv2.resize(ch, (W, H), interpolation=cv2.INTER_CUBIC)
        fr = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_AREA if abs(M[0, 0]) < 0.6 else cv2.INTER_LINEAR)
        a, b = max(0, int(math.ceil(x0 + (x1 - x0) * qx))), min(W, int(x1 - (x1 - x0) * qx))
        c, d = max(0, int(math.ceil(y0 + (y1 - y0) * qy))), min(H, int(y1 - (y1 - y0) * qy))
        out[c:d, a:b] = fr[c:d, a:b]
        return 0, 0, out

    def _con_fondo(self, c, k, s, im):
        """La toma achicada (los novios lejos uno del otro) y, detrás, ella misma grande, desenfocada y más oscura."""
        cv2 = _cv2()
        W, H = self.W, self.H
        e = next(e for e in c["efectos"] if e["tipo"] in ("relleno_lados", "fondo_borroso"))
        if e["tipo"] == "relleno_lados":
            return self._estirada(k, s, im)
        h, w = im.shape[:2]
        z = max(W / float(w), H / float(h)) * 1.12
        f = max(1.0, min(w, h) / 200.0)
        ch = cv2.resize(im, (max(8, int(w / f)), max(8, int(h / f))), interpolation=cv2.INTER_AREA)
        ch = cv2.GaussianBlur(ch, (0, 0), max(2.0, min(ch.shape[:2]) * 0.05))
        import numpy as np
        sx, sy = ch.shape[1] / float(w), ch.shape[0] / float(h)
        M = np.float32([[z / sx, 0, W / 2.0 - z * w / 2.0], [0, z / sy, H / 2.0 - z * h / 2.0]])
        out = cv2.warpAffine(ch, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        out = cv2.convertScaleAbs(out, alpha=float(e.get("luz") or 0.62))
        # el frente, achicado: su escala y su sitio vienen con el efecto
        base = max(W / s.geo.fw, H / s.geo.fh) * float(e.get("zoom") or 1.0)
        cx, cy = W / 2.0 + float(e.get("x") or 0) * self.S, H / 2.0 - float(e.get("y") or 0) * self.S
        M = np.float32([[base / s.sx, 0, cx - base * s.geo.fw / 2.0], [0, base / s.sy, cy - base * s.geo.fh / 2.0]])
        fr = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_AREA if abs(M[0, 0]) < 0.6 else cv2.INTER_LINEAR)
        x0, y0 = max(0, int(math.ceil(M[0, 2]))), max(0, int(math.ceil(M[1, 2])))
        x1, y1 = min(W, int(M[0, 2] + M[0, 0] * w)), min(H, int(M[1, 2] + M[1, 1] * h))
        out[y0:y1, x0:x1] = fr[y0:y1, x0:x1]
        return 0, 0, out

    def _efectos(self, c, k, x, y, im):
        cv2 = _cv2()
        for e in c.get("efectos") or ():
            t = e["tipo"]
            if t == "luz" or t == "bordes":
                import numpy as np
                if t == "luz":
                    if e.get("satura", 1.0) < 0.999:
                        g = cv2.cvtColor(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
                        im = cv2.addWeighted(im, float(e["satura"]), g, 1.0 - float(e["satura"]), 0)
                    a = float(e.get("gana") or 1.0) * (1.0 + float(e.get("contraste") or 0.0))
                    if abs(a - 1.0) > 1e-3:
                        im = cv2.convertScaleAbs(im, alpha=a, beta=-127.0 * float(e.get("contraste") or 0.0))
                elif im.shape[:2] == (self.H, self.W):
                    m = self._velo({"forma": {"x": 0.5, "y": 0.5, "ancho": e["ancho"], "alto": e["alto"], "suave": e["suave"]},
                                    "fuerza": 1.0, "de": "bordes"})
                    g = float(e.get("gana") or 1.0)
                    im = cv2.multiply(im, cv2.merge([(g + (1.0 - g) * m).astype(np.float32)] * 3), dtype=cv2.CV_8U)
            elif t == "grano":
                import numpy as np
                r = np.random.default_rng(int(c["desde"]) + k)
                g = r.normal(0.0, 22.0 * float(e.get("fuerza") or 0.1), (self.H // 2, self.W // 2)).astype(np.float32)
                g = cv2.merge([cv2.resize(g, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR)] * 3)
                im = cv2.add(im, g, dtype=cv2.CV_8U)
        return x, y, im

    def pintar(self, f, fuentes):
        """El cuadro f de la línea, en BGR."""
        import numpy as np
        cv2 = _cv2()
        W, H = self.W, self.H
        lienzo, mio = None, False                    # mio: se puede escribir encima sin estropear una foto guardada
        for c, k, v, mez in self.capas(f):
            if v <= 0.002 and mez is None:
                continue
            if c["tipo"] == "titulo" or c["tipo"] == "color":
                if lienzo is None:
                    lienzo, mio = np.zeros((H, W, 3), np.uint8), True
                elif not mio:
                    lienzo, mio = lienzo.copy(), True
                self._rotulo(lienzo, c, k, v)
                continue
            x, y, im = self.imagen(c, k, fuentes)
            if mez is not None:
                c2, k2, u, t = mez
                im = self._pasar(self._entero(x, y, im), self._entero(*self.imagen(c2, k2, fuentes)), u, t)
                x = y = 0
            h, w = im.shape[:2]
            modo = c.get("modo", "normal")
            if modo == "normal" and v >= 0.999 and (w, h) == (W, H):
                lienzo, mio = im, mez is not None
                continue
            if lienzo is None:
                lienzo, mio = np.zeros((H, W, 3), np.uint8), True
            elif not mio:
                lienzo, mio = lienzo.copy(), True
            a = lienzo[y:y + h, x:x + w]
            im = im[:a.shape[0], :a.shape[1]]
            if modo == "pantalla":
                b = cv2.convertScaleAbs(im, alpha=v) if v < 0.999 else im
                r = cv2.add(a, cv2.subtract(b, cv2.multiply(a, b, scale=1.0 / 255.0)))
            elif modo == "suma":
                r = cv2.addWeighted(a, 1.0, im, v, 0)
            elif modo == "multiplica":
                r = cv2.addWeighted(a, 1.0 - v, cv2.multiply(a, im, scale=1.0 / 255.0), v, 0)
            elif v >= 0.999:
                r = im
            elif not a.any():                        # hacia o desde negro: con un grano mínimo, que no se vean escalones
                r = _oscurecer(im, v, f)
            else:
                r = cv2.addWeighted(a, 1.0 - v, im, v, 0)
            lienzo[y:y + h, x:x + w] = r
        if lienzo is None:
            lienzo = np.zeros((H, W, 3), np.uint8)
        fr = self.l.get("franjas")
        if fr:
            lienzo = lienzo if mio else lienzo.copy()
            lienzo[:int(round(fr[0] * H))] = 0
            lienzo[H - int(round(fr[1] * H)):] = 0
        return lienzo

    def _entero(self, x, y, im):
        import numpy as np
        if im.shape[:2] == (self.H, self.W):
            return im
        out = np.zeros((self.H, self.W, 3), np.uint8)
        h, w = im.shape[:2]
        out[y:y + h, x:x + w] = im[:self.H - y, :self.W - x]
        return out

    def _pasar(self, a, b, u, t):
        """Una transición entre dos tomas. La de siempre, el fundido; las largas (cambio de capítulo), además, con un soplo de
        desenfoque en medio, que es lo que hacía el pack."""
        cv2 = _cv2()
        tipo = t.get("tipo")
        if tipo == "negro":
            return cv2.convertScaleAbs(a, alpha=max(0.0, 1.0 - 2.0 * u)) if u < 0.5 else cv2.convertScaleAbs(b, alpha=2.0 * u - 1.0)
        if t["dura"] >= 0.45 * self.fps and tipo in ("disolver", "otra"):
            fu = math.sin(math.pi * u) ** 2
            s = fu * self.W * 0.0055
            if s > 0.8:
                a, b = _desenfoca(a, s), _desenfoca(b, s)
        w = _suave(u)
        return cv2.addWeighted(a, 1.0 - w, b, w, 0)

    def _rotulo(self, lienzo, c, k, v):
        """Un título (su velo y sus letras) o un color liso con su forma, sobre lo que ya hay."""
        import numpy as np
        cv2 = _cv2()
        W, H = self.W, self.H
        ef = c.get("efectos") or []
        barras = next((e for e in ef if e["tipo"] == "barras"), None)
        if barras:                                   # se abren como un telón, de cerradas a nada (en proporción a lo que dura el clip)
            n = int(round(float(np.interp(k * 76.0 / max(1, int(c["dura"])), range(0, 76, 3), TELON)) / 1080.0 * H))
            if n:
                lienzo[:n] = 0
                lienzo[H - n:] = 0
            return
        velo = next((e for e in ef if e["tipo"] in ("velo", "mascara")), None)
        if c["tipo"] == "color" and velo is None:
            col = str(c.get("color") or "#000000")
            if col.upper() == "#000000":
                cv2.convertScaleAbs(lienzo, dst=lienzo, alpha=1.0 - v)
            else:
                liso = np.empty_like(lienzo)
                liso[:] = [int(col[i:i + 2], 16) for i in (5, 3, 1)]
                cv2.addWeighted(lienzo, 1.0 - v, liso, v, 0, dst=lienzo)
            return
        if velo:
            a = self._velo(velo)
            filas = np.flatnonzero(a.max(axis=1) > 0.004)
            if len(filas):
                y0, y1 = int(filas[0]), int(filas[-1]) + 1
                m = 1.0 - a[y0:y1] * v
                lienzo[y0:y1] = cv2.multiply(lienzo[y0:y1], cv2.merge([m, m, m]), dtype=cv2.CV_8U)
        for t in self.textos.get(c["id"], ()):
            r = self._pintor(t).cuadro(k + int(c["desde"]) - int(t["desde"]))
            if r is None:
                continue
            x, y, color, alfa = r
            h, w = alfa.shape
            x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
            if x1 <= x0 or y1 <= y0:
                continue
            q = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
            a = alfa[q][..., None] * v
            z = lienzo[y0:y1, x0:x1]
            lienzo[y0:y1, x0:x1] = cv2.convertScaleAbs(z * (1.0 - a) + color[q] * v)


def _desenfoca(im, s):
    cv2 = _cv2()
    f = max(1, int(s / 2.5))
    if f > 1:
        ch = cv2.resize(im, (im.shape[1] // f, im.shape[0] // f), interpolation=cv2.INTER_AREA)
        return cv2.resize(cv2.GaussianBlur(ch, (0, 0), s / f), (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(im, (0, 0), s)


_GRANO = {}


def _oscurecer(im, v, f):
    """im x v con un grano de menos de un nivel: un fundido a negro en 8 bits, sin escalones."""
    import numpy as np
    k = im.shape
    if k not in _GRANO:
        r = np.random.default_rng(7)
        _GRANO[k] = r.random((k[0] + 64, k[1] + 64, 1)).astype(np.float32)
    g = _GRANO[k]
    dy, dx = (f * 17) % 64, (f * 29) % 64
    return np.clip(im * np.float32(v) + g[dy:dy + k[0], dx:dx + k[1]] * min(1.0, v * 60.0), 0, 255).astype(np.uint8)


class _Fuentes:
    """Las tomas abiertas de un tramo: se abren al llegar a ellas con justo los cuadros que se verán, y se cierran al pasar."""

    def __init__(self, m, quiere):
        self.m, self.quiere, self.abiertas = m, quiere, {}

    def __call__(self, c):
        s = self.abiertas.get(c["id"])
        if s is None:
            k0, k1 = self.quiere[c["id"]]
            s = self.abiertas[c["id"]] = (Foto if c["tipo"] == "foto" else Fuente)(self.m, c, k0, k1)
        return s

    def soltar(self, f):
        for i in [i for i in self.abiertas if self.m.clips[i]["desde"] + self.quiere[i][1] < f]:
            self.abiertas.pop(i).cerrar()

    def cerrar(self):
        for s in self.abiertas.values():
            s.cerrar()
        self.abiertas = {}


def _lo_que_quiere(m, a, b):
    """{id del clip: (primer cuadro, último)} de lo que de verdad se ve en [a, b)."""
    q = {}
    for f in range(a, b):
        for c, k, _v, mez in m.capas(f):
            for cc, kk in [(c, k)] + ([(mez[0], mez[1])] if mez else []):
                if cc["tipo"] in ("video", "foto"):
                    v = q.get(cc["id"])
                    q[cc["id"]] = (kk, kk) if v is None else (min(v[0], kk), max(v[1], kk))
    return q


def cuadro(linea, f):
    """El cuadro f de la línea (BGR)."""
    m = Montaje(linea)
    fu = _Fuentes(m, _lo_que_quiere(m, f, f + 1))
    try:
        return m.pintar(f, fu)
    finally:
        fu.cerrar()


def _tramos(linea, a, b):
    """[(desde, hasta)]: unos TRAMO_S segundos cada uno, cortando donde cambia la toma y nada se está fundiendo."""
    fps = float(linea["fps"])
    largo = int(TRAMO_S * fps)
    dentro = [(t["en"] - 1, t["en"] + t["dura"] + 1) for t in linea.get("transiciones") or []]
    cortes = sorted({int(c["desde"]) for c in linea["clips"] if c["tipo"] in ("video", "foto")
                     and not any(x < c["desde"] < y for x, y in dentro)})
    out, x = [], a
    while x < b:
        if b - x <= largo * 1.4:
            out.append((x, b))
            break
        cerca = [c for c in cortes if x + largo * 0.6 <= c <= x + largo * 1.4]
        y = min(cerca, key=lambda c: abs(c - x - largo)) if cerca else x + largo
        out.append((x, y))
        x = y
    return out


DIRECTO_S, DIRECTO_MAX_S = 2.5, 45.0


def _partes(m, a, b):
    """[(desde, hasta, id de la toma o None)]: lo que es una toma sola de al menos DIRECTO_S lo hace ffmpeg de un tirón (_directo);
    lo demás (textos, fundidos, movimientos, fotos), los tramos compuestos cuadro a cuadro. TRAILER_DIRECTO=0: todo compuesto."""
    if os.environ.get("TRAILER_DIRECTO") == "0":
        return [(x, y, None) for x, y in _tramos(m.l, a, b)]
    filas, ini, quien = [], a, (m.sola(a) or {}).get("id")
    for f in range(a + 1, b + 1):
        q = (m.sola(f) or {}).get("id") if f < b else a            # (al final, cualquier cosa distinta)
        if q != quien or f == b:
            filas.append((ini, f, quien))
            ini, quien = f, q
    out, x = [], a
    for i, j, q in filas:
        if q is None or j - i < DIRECTO_S * m.fps:
            continue
        if i > x:
            out += [(p, r, None) for p, r in _tramos(m.l, x, i)]
        n = max(1, int(math.ceil((j - i) / (DIRECTO_MAX_S * m.fps))))
        cortes = [i + (j - i) * z // n for z in range(n + 1)]
        out += [(p, r, q) for p, r in zip(cortes, cortes[1:])]
        x = j
    return out + ([(p, r, None) for p, r in _tramos(m.l, x, b)] if x < b else [])


def _bien(ruta, n):
    """Si ese tramo está entero (su número de cuadros), la huella de su codificación (para unirlos sin tocarlos tienen que ser
    iguales); "" si no lo está."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_data_hash", "md5", "-show_entries",
                            "stream=nb_read_packets,extradata_hash", "-of", "json", ruta], capture_output=True, text=True, timeout=600,      # (una PC muy cargada)
                           creationflags=NADA)
        s = json.loads(r.stdout)["streams"][0]
        return str(s.get("extradata_hash") or "?") if int(s.get("nb_read_packets") or 0) == n else ""
    except Exception:
        return ""


# iguales en todos los tramos, compuestos o de un tirón: se unen sin volver a codificar (el color lo manda el último filtro, no la opción)
_FINAL = "setsar=1,format=%s,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709"
_MARCAS_COD = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-chroma_sample_location",
               "left", "-tag:v", "hvc1", "-video_track_timescale", "90000"]


def _directo(m, c, a, b, ruta, cod, paso, cancelado, ahora=None):
    """[a, b) es una toma sola y quieta: ffmpeg la lee, la deja a su tamaño y la codifica de un tirón, sin pasar cuadro a cuadro por
    Python. Da exactamente los mismos cuadros; si algo no cuadra, RuntimeError y ese tramo se compone como los demás."""
    n, d = b - a, _sonda(c["ruta"])
    s = Fuente(m, c, a - c["desde"], b - 1 - c["desde"], abre=False)
    if not (s.fija and (s.x0, s.y0, s.w, s.h) == (0, 0, m.W, m.H)) or s.inventa or s.dos or len(s.quiere) != n:
        raise RuntimeError("esa toma hay que componerla")
    fr, tmp = _fraccion(m.fps), ruta + ".tmp.mp4"
    # (-t: que la lectura acabe con el último cuadro; el filtro fps suelta cada cuadro al llegar el siguiente, y sin fin leía la toma
    # entera por uno)
    varia = abs(float(d.get("media") or s.fps_c) - s.fps_c) / s.fps_c > 0.0004
    trozo = ["-ss", "%.6f" % max(0.0, (s.base0 - 0.25) / s.fps_c), "-t", "%.6f" % ((s.quiere[-1] + 1.0) / s.fps_c + (0.15 if varia else 0.0))]
    lee = _lee_con(m, c)
    for lee in [lee, ""] if lee else [""]:           # si la tarjeta no la lee, el procesador, también de un tirón
        entrada, fi, como = s.filtros(lee)
        if c.get("tono"):
            fi += ["scale=%d:%d:flags=%s+accurate_rnd+full_chroma_int:in_color_matrix=%s:out_range=pc" % (
                m.W, m.H, como or "bicubic", _matriz(d))] + _con_tono(c) + ["scale=flags=bicubic+accurate_rnd:out_color_matrix=bt709:out_range=tv"]
        elif como or _matriz(d) != "bt709" or str(d.get("rango") or "tv") != "tv":
            fi.append("scale=%d:%d:flags=%s+accurate_rnd:in_color_matrix=%s:out_color_matrix=bt709:out_range=tv" % (
                m.W, m.H, como or "bicubic", _matriz(d)))
        fi += ["settb=1/90000", "setpts=N/((%s)*TB)" % fr, "fps=%s" % fr, _FINAL % ("yuv420p" if cod == "libx265" else "nv12")]
        cmd = ["ffmpeg", "-v", "error", "-nostdin", "-nostats", "-y", "-progress", "pipe:1", "-stats_period", "0.4", "-threads",
               "1" if lee else str(m.hilos_dec)] + entrada + trozo + ["-i", c["ruta"], "-an", "-sn", "-dn", "-map", "0:v:0", "-vf",
               ",".join(fi), "-frames:v", str(n)] + _args_cod(cod, m.fps, _liviano()) + _MARCAS_COD + [tmp]
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NADA)
        err, hechos = [], 0
        h = threading.Thread(target=lambda p=p, err=err: err.append(p.stderr.read()), daemon=True)
        h.start()
        try:
            with _esperando(p):
                for x in _renglones(p):
                    if cancelado():
                        raise Cortado()
                    if x.startswith(b"frame="):
                        q = min(n, int(x[6:].strip() or 0))
                        if q > hechos:
                            _ESPERAS[p] = time.monotonic()
                            paso(q - hechos)
                            hechos = q
                            if ahora is not None:
                                ahora.cuadro((a, b), a + q - 1, None)
                with contextlib.suppress(OSError):   # (ni cortándolo se va: abajo se ve que no acabó)
                    _que_acabe(p)
            h.join(5)
        finally:
            if p.poll() is None:
                p.kill()
        if p.returncode == 0 and _bien(tmp, n):
            paso(n - hechos)
            os.replace(tmp, ruta)
            return
        paso(-hechos)
        if lee and not hechos:
            LECTOR["no"].add((d.get("codec"), d.get("pix")))
    if getattr(p, "trabado", False) and cod != "libx265":
        raise Trabado("se quedó trabado")
    raise RuntimeError("ffmpeg no la pudo hacer de un tirón (%s)" % b"".join(q for q in err if q).decode("utf-8", "replace")[-200:].strip())


def _se_ve(ruta, k, im):
    """¿El cuadro k de ese tramo es el que se compuso? (algunos controladores codifican sin quejarse y sale verde, corrido o en negro)"""
    import numpy as np
    cv2 = _cv2()
    w, h = 160, max(2, int(round(160.0 * im.shape[0] / im.shape[1])) // 2 * 2)
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", ruta, "-vf", "select='eq(n\\,%d)',scale=%d:%d:flags=area+accurate_rnd:"
                        "in_color_matrix=bt709:out_range=pc,format=bgr24" % (k, w, h), "-frames:v", "1", "-f", "rawvideo", "-"],
                       capture_output=True, timeout=300, creationflags=NADA)
    if len(r.stdout) != w * h * 3:
        return False
    x = np.frombuffer(r.stdout, np.uint8).reshape(h, w, 3).astype(np.float32)
    return float(np.abs(x - cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)).mean()) < 9.0


def _hacer_tramo(m, a, b, ruta, cod, paso, cancelado, ahora=None):
    fu = _Fuentes(m, _lo_que_quiere(m, a, b))
    tmp = ruta + ".tmp.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (m.W, m.H), "-r", _fraccion(m.fps), "-i",
           "-", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=bicubic+accurate_rnd,%s" % (
               _FINAL % ("yuv420p" if cod == "libx265" else "nv12"))] + _args_cod(cod, m.fps, _liviano()) + _MARCAS_COD + [tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=NADA)
    err, mira = [], None                             # (lo primero que hace una tarjeta se comprueba que se vea)
    mide = cod != "libx265" and (cod, m.W, m.H) not in _COD["visto"]
    h = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True)
    h.start()

    def con_el(hace):
        """Lo que se le pide al codificador; si se cae o se traba en eso, SinCodificador."""
        try:
            with _esperando(p):
                return hace()
        except OSError as ex:                        # (el tubo roto: ya no está)
            p.kill()
            h.join(5)
            raise SinCodificador("el codificador se cortó: %s" % (b"".join(x for x in err if x).decode("utf-8", "replace")[-300:].strip() or ex))
        finally:
            if getattr(p, "trabado", False):
                raise Trabado("se quedó trabado")
    try:
        for f in range(a, b):
            if cancelado():
                raise Cortado()
            im = m.pintar(f, fu)
            if not im.flags["C_CONTIGUOUS"]:
                im = im.copy()
            if ahora is not None:
                ahora.cuadro((a, b), f, im)
            if mide and f == (a + b) // 2:
                mira = im.copy()
            con_el(lambda im=im: _escribirle(p, im))
            fu.soltar(f)
            paso(1)
        con_el(p.stdin.close)
        con_el(lambda: _que_acabe(p))
        h.join(5)
        if p.returncode != 0:
            raise SinCodificador("no se pudo codificar (%s)" % b"".join(x for x in err if x).decode("utf-8", "replace")[-300:].strip())
    finally:
        fu.cerrar()
        if p.poll() is None:
            p.kill()
    if mira is not None and _bien(tmp, b - a):
        if not _se_ve(tmp, (a + b) // 2 - a, mira):
            raise Trabado("la imagen que saca no es la del video")
        if float(mira[::16, ::16].mean()) > 20:      # (en un cuadro casi negro no se nota: se mira otro)
            _COD["visto"].add((cod, m.W, m.H))
    os.replace(tmp, ruta)


# ------------------------------------------------------------------ el sonido
def _cadena_audio(c, canales):
    """Los filtros de una pista. La voz limpia (lo que en Studio hace Voice Isolation): MEDIDO en las dos voces de la plantilla de la
    boda 62 contra el render de DaVinci, al 60 % lo que hace es quitar los graves del lugar; con solo un paso alto en 100 Hz
    quedan iguales graves, medios y agudos. Un quitarruido más fuerte le comía 8 dB de agudos a la voz (sonaba apagada). Su
    nivelador de diálogo («pareja») no pide nada: con las dos mezclas YA masterizadas, la voz queda a -1,6 y +1,0 dB de la suya (los
    +3 dB que llevó unas horas salieron de comparar la mía sin masterizar)."""
    f = []
    if canales == 1:
        f.append("pan=stereo|c0=0.7071*c0|c1=0.7071*c0")
    lim = float(c.get("limpia") or 0)
    if lim > 0:
        f.append("highpass=f=100")
    if lim >= 70:                                    # en los largos el aislamiento va más fuerte (se colaba el DJ)
        f.append("afftdn=nr=5:nf=-50")
    v = float(c.get("velocidad") or 1.0)
    while v > 2.0:
        f.append("atempo=2.0")
        v /= 2.0
    while 0 < v < 0.5:
        f.append("atempo=0.5")
        v *= 2.0
    if abs(v - 1.0) > 0.002:
        f.append("atempo=%.5f" % v)
    return f


def _un_canal(c):
    """Si la toma solo tiene un canal vivo (canales_audio lo dejó dicho en el clip): 0 (izquierdo), 1 (derecho) o None."""
    try:
        d = json.loads(c.get("canales") or "{}")
        for t in (d.get("track_mapping") or {}).values():
            idx = t.get("channel_idx") or []
            if len(idx) == 2 and idx[0] == idx[1]:
                return int(idx[0]) - 1
    except Exception:
        pass
    return None


def _leer_audio(c, fps):
    """El sonido de un clip, en estéreo a 48 kHz (float32), del largo que ocupa en la línea."""
    import numpy as np
    n = int(round(c["dura"] / fps * SR))
    v = float(c.get("velocidad") or 1.0)
    d = _sonda(c["ruta"])
    f = _cadena_audio(c, int(d.get("canales") or 2))
    uno = _un_canal(c)
    if uno is not None and int(d.get("canales") or 2) >= 2:
        f.insert(0, "pan=stereo|c0=c%d|c1=c%d" % (uno, uno))
    f.append("aresample=%d:async=1:first_pts=0" % SR)
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-ss", "%.6f" % max(0.0, float(c.get("en_s") or 0.0)), "-t", "%.6f" % (n / float(SR) * v + 0.25),
           "-i", c["ruta"], "-vn", "-sn", "-dn", "-map", "0:a:0", "-af", ",".join(f), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=1800, creationflags=NADA)
    x = np.frombuffer(r.stdout[:len(r.stdout) // 8 * 8], np.float32).reshape(-1, 2)
    if not len(x) and r.returncode:
        raise RuntimeError("%s: %s" % (os.path.basename(c["ruta"]), r.stderr.decode("utf-8", "replace")[-160:].strip()))
    if len(x) < n:
        x = np.concatenate([x, np.zeros((n - len(x), 2), np.float32)])
    return x[:n].copy()


def mezclar(linea, a, b, ruta, log=None, cancelado=lambda: False):
    """La mezcla de [a, b) en un archivo de float32 estéreo a 48 kHz (en disco: un video de 45 min no cabe en una PC chica)."""
    import numpy as np
    fps = float(linea["fps"])
    N = int(round((b - a) / fps * SR))
    if N <= 0:
        return None
    mezcla = np.memmap(ruta, np.float32, "w+", shape=(N, 2))
    clips = [c for c in linea.get("audio") or [] if c["desde"] < b and c["desde"] + c["dura"] > a and os.path.isfile(c["ruta"])]
    seguidos = {}
    for c in clips:                                  # el trozo que sigue donde acaba el anterior va sin fundido de seguridad
        for d in clips:
            if d is not c and d["ruta"] == c["ruta"] and d["pista"] == c["pista"] and abs(d["desde"] - c["desde"] - c["dura"]) <= 1 and \
                    abs(d.get("en_s", 0) - c.get("en_s", 0) - c["dura"] / fps) < 1.5 / fps:
                seguidos[(id(c), "fin")] = seguidos[(id(d), "ini")] = True
    can = threading.Lock()

    def uno(c):
        if cancelado():
            return
        x = _leer_audio(c, fps)
        n = len(x)
        if c.get("claves_db"):
            ks = sorted((float(p), float(q)) for p, q in c["claves_db"])
            db = np.interp(np.arange(n) / float(SR) * fps, [p[0] for p in ks], [p[1] for p in ks])
            x *= np.power(10.0, db / 20.0).astype(np.float32)[:, None]
        else:
            x *= np.float32(10.0 ** (float(c.get("db") or 0.0) / 20.0))
        seguro = int(0.003 * SR)
        for lado, cu in (("ini", int(c.get("entra") or 0)), ("fin", int(c.get("sale") or 0))):
            m = min(n, int(round(cu / fps * SR)))
            if m < seguro and not seguidos.get((id(c), lado)):
                m = min(n, seguro)
            if m > 1:
                r = np.linspace(0.0, 1.0, m, dtype=np.float32)[:, None]
                if lado == "ini":
                    x[:m] *= r
                else:
                    x[n - m:] *= r[::-1]
        i = int(round((c["desde"] - a) / fps * SR))
        i0, i1 = max(0, i), min(N, i + n)
        if i1 > i0:
            with can:
                mezcla[i0:i1] += x[i0 - i:i1 - i]
    grave = None
    with ThreadPoolExecutor(6) as ex:
        for c, fu in [(c, ex.submit(uno, c)) for c in clips]:
            try:
                fu.result()
            except Exception as e:
                grave = grave or (e if c.get("de") in ("musica", "voz") else None)
                if log:
                    log("Aviso: un sonido no entró en la mezcla (%s)" % str(e)[:160])
    mezcla.flush()
    mezcla = None                                    # (suelta el archivo)
    if grave is not None:                            # (sin su música o su voz no se entrega)
        raise RuntimeError("no se pudo leer un sonido: %s" % str(grave)[:200])
    return ruta


# ------------------------------------------------------------------ lo que está haciendo ahora mismo, para la ventana
AHORA_S = 0.7


class Ahora:
    """Cada AHORA_S, en DATOS/editor_propio: ahora.json y ahora.jpg (el cuadro que se está haciendo). Su forma, en docs/LINEA.md
    («El avance»). La ventana solo los lee. Nunca falla hacia afuera."""

    def __init__(self, linea, m, salida, tramos, a, b, cual=(1, 1), piso=0.0, suelo=0.0):
        self.l, self.m, self.a, self.b, self.t0 = linea, m, a, b, time.time()
        self.piso, self.suelo = piso, suelo          # (al volver a empezar con el procesador, el % sigue desde donde iba)
        self.d = {"v": 1, "evento": linea.get("evento") or "", "linea": linea.get("nombre") or "", "video": os.path.basename(salida),
                  "cual": cual[0], "cuantos": cual[1], "paso": "tomas", "seg": round(a / m.fps, 2), "toma": "", "ruta": ""}
        self.tramos = {t: 0 for t in tramos}
        self.vivo, self.de_antes, self.can, self.fin, self.visto = {}, 0, threading.Lock(), threading.Event(), 0.0
        self.carpeta = os.path.join(rutas.DATOS, "editor_propio")
        self.hilo = threading.Thread(target=self._latir, daemon=True, name="ahora")
        self.hilo.start()

    def cuadro(self, tramo, f, im):
        """Lo llama cada tramo con lo que acaba de pintar (guardar la referencia no cuesta nada); im None: lo hace ffmpeg solo."""
        with self.can:
            self.tramos[tramo] = f + 1 - tramo[0]
            self.vivo[tramo] = (f, im)

    def tramo_hecho(self, tramo, ya_estaba=False):
        with self.can:
            self.tramos[tramo] = tramo[1] - tramo[0]
            self.vivo.pop(tramo, None)
            if ya_estaba:
                self.de_antes += tramo[1] - tramo[0]

    def _latir(self):
        while not self.fin.wait(AHORA_S):
            self._escribir()

    def paso(self, que):
        self.d["paso"] = que
        self._escribir()

    def _escribir(self):
        try:
            with self.can:
                hechos = sum(self.tramos.values())
                tramos = [[round(x / self.m.fps, 2), round(y / self.m.fps, 2), round(n / float(y - x), 3)]
                          for (x, y), n in sorted(self.tramos.items())]
                f, im = self.vivo[min(self.vivo)] if self.vivo else (None, None)
            if f is not None and im is None:         # de un tirón: ese cuadro se saca aparte, cada pocos segundos
                if time.time() - self.visto > 4.0:
                    im, self.visto = cuadro(self.l, f), time.time()
                else:
                    f = None
            va, total = time.time() - self.t0, float(self.b - self.a)
            nuevos = hechos - self.de_antes
            d = dict(self.d, pct=round(max(self.suelo, self.piso + (100.0 - self.piso) * hechos / total), 1), hecho_s=round(hechos / self.m.fps, 1), tramos=tramos,
                     total_s=round(total / self.m.fps, 1), hora=round(time.time(), 1),
                     falta_s=0 if self.d["paso"] in ("listo", "cortado", "fallo") else
                     round((total - hechos) * va / nuevos + 3.0) if va > 4 and nuevos > 24 else None)
            self.suelo = max(self.suelo, d["pct"])   # (28-dic: un tramo que la tarjeta no pudo se repite desde su principio: la barra lo espera)
            if f is not None:
                c = next((c for c, _k, _v, _m in reversed(self.m.capas(f)) if c["tipo"] in ("video", "foto")
                          and c.get("modo", "normal") == "normal"), None)
                ve = {"seg": round(f / self.m.fps, 2), "toma": (c or {}).get("nombre") or "", "ruta": (c or {}).get("ruta") or ""}
                self.d.update(ve)                    # (al acabar queda la última que se vio)
                d.update(ve)
                cv2 = _cv2()
                e = 480.0 / max(im.shape[:2])
                ok, b = cv2.imencode(".jpg", cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 82])
                self._poner("ahora.jpg", b.tobytes())
            self._poner("ahora.json", json.dumps(d, ensure_ascii=False).encode("utf-8"))
        except Exception:
            pass

    def _poner(self, nombre, b):
        r = os.path.join(self.carpeta, nombre)
        with open(r + ".tmp", "wb") as g:
            g.write(b)
        for _ in range(5):                           # la ventana puede estar leyéndolo en ese instante
            try:
                os.replace(r + ".tmp", r)
                return
            except PermissionError:
                time.sleep(0.02)

    def acabar(self, que, error=None):
        self.fin.set()
        self.hilo.join(2)
        if error:
            self.d["error"] = str(error)[:300]
        if que:
            self.paso(que)


# ------------------------------------------------------------------ todo junto
def _huella(linea, cod, W, H):
    d = {k: v for k, v in linea.items() if k not in ("audio", "marcas", "entrega", "nombre", "evento", "pistas")}
    ids = {c["id"]: n for n, c in enumerate(linea["clips"])}         # (los identificadores cambian al rearmar la misma línea)
    d["clips"] = [dict(c, id=ids[c["id"]]) for c in linea["clips"]]
    d["transiciones"] = [dict(x, sale=ids.get(x.get("sale")), entra=ids.get(x.get("entra"))) for x in linea.get("transiciones") or []]
    d["textos"] = [dict(x, id=0, clip=ids.get(x.get("clip"))) for x in linea.get("textos") or []]
    marcas = []
    for c in linea["clips"]:
        try:
            marcas.append(int(os.path.getmtime(c["ruta"]))) if c.get("ruta") else None
        except OSError:
            marcas.append(0)
    return hashlib.sha1(json.dumps([VERSION, cod, W, H, d, marcas], sort_keys=True).encode()).hexdigest()[:16]


def _liviano():
    try:
        import rendimiento
        return bool(rendimiento.liviano())
    except Exception:
        return False


def _hilos(lee=""):
    """Cuántos tramos a la vez. TRAILER_TRAMOS_A_LA_VEZ lo fija (para medir)."""
    n = os.cpu_count() or 4
    if os.environ.get("TRAILER_TRAMOS_A_LA_VEZ", "").isdigit():
        return max(1, int(os.environ["TRAILER_TRAMOS_A_LA_VEZ"]))
    h = max(1, min(2, n // 4)) if _liviano() else max(1, min(6, n // 4))
    if lee == "cuda":                                # MEDIDO: ~1 GB de tarjeta por tramo (sus dos lectores y su codificador)
        try:
            import rendimiento
            libre = rendimiento.vram_libre_gb()
            if libre is not None:
                h = max(1, min(h, int(libre - 0.5)))
        except Exception:
            pass
    return h


def hacer(linea, salida, avance=None, cancelado=None, log=None, cual=(1, 1)):
    """La línea neutra hecha video en `salida` (.mov o .mp4, H.265 + AAC). Lanza Cortado si se canceló. cual: (este, de cuántos)."""
    log = log or (lambda _m: None)
    cancelado = cancelado or (lambda: False)
    e = linea.get("entrega") or {}
    a, b = int(e.get("desde") or 0), int(e.get("hasta") or linea.get("cuadros") or 0)
    if b <= a:
        raise RuntimeError("la línea está vacía")
    faltan = sorted({c["ruta"] for c in linea["clips"] if c.get("ruta") and c["tipo"] in ("video", "foto") and not os.path.isfile(c["ruta"])})
    mudos = sorted({(c.get("de") or "", c["ruta"]) for c in linea.get("audio") or [] if not os.path.isfile(c["ruta"])})
    faltan += [r for de, r in mudos if de in ("musica", "voz") and r not in faltan]        # (sin su música o su voz no se entrega)
    if any(de not in ("musica", "voz") for de, _r in mudos):
        log("Aviso: faltan %d efectos de sonido; el video sale sin ellos." % sum(de not in ("musica", "voz") for de, _r in mudos))
    if faltan:
        raise RuntimeError("no encuentro %d archivo%s del material: %s" % (len(faltan), "" if len(faltan) == 1 else "s",
                                                                         ", ".join(os.path.basename(f) for f in faltan[:3])))
    va = [0.0]                                       # lo que ya marca la barra: aunque haya que volver a empezar, nunca retrocede

    def anda(p, piso=0.0):
        va[0] = max(va[0], piso + (100.0 - piso) * p / 100.0)
        if avance:
            avance(va[0])
    cod = codificador()
    if cod == "libx265":
        return _con(cod, linea, salida, a, b, anda, cancelado, log, cual)
    # la tarjeta puede fallar a medias (se llenó su memoria, no deja más codificadores a la vez, la usa otro programa): lo que falta, con la
    # mitad de tramos a la vez y luego de uno en uno; y si tampoco, todo con el procesador (los tramos de uno y otro no se pueden unir)
    hilos = _hilos(_lector(cod))
    for hilos in (hilos, max(1, hilos // 2), 1) if hilos > 1 else (1, 1):
        try:
            return _con(cod, linea, salida, a, b, anda, cancelado, log, cual, hilos, suelo=va[0])
        except SinCodificador as ex:
            porque = ex
            va[0] = max(va[0], getattr(ex, "pct", 0.0))      # (28-dic) la ventana cuenta también lo que iba a medias: se sigue desde ahí
            log("Aviso: %s falló con %d a la vez (%s)." % (cod, hilos, str(ex)[:200]))
            if isinstance(ex, Trabado):
                break
    log("Aviso: %s no pudo con el video: lo hago con el procesador, tarda más." % cod)
    shutil.rmtree(porque.carpeta, ignore_errors=True)
    _COD["fallos"] += 2 if isinstance(porque, Trabado) else 1
    if _COD["fallos"] > 1:                           # (una vez pudo ser la memoria: el video siguiente la prueba de nuevo)
        _COD["n"] = "libx265"
    piso = va[0]
    return _con("libx265", linea, salida, a, b, lambda p: anda(p, piso), cancelado, log, cual, piso=piso, suelo=piso)


VIEJOS_DIAS = 10


def _limpiar_viejos():
    """Los tramos de un video que se cortó y nadie siguió en VIEJOS_DIAS (son del programa, no del material)."""
    raiz = os.path.join(rutas.DATOS, "editor_propio", "tramos")
    try:
        for n in os.listdir(raiz):
            c = os.path.join(raiz, n)
            if os.path.isdir(c) and time.time() - os.path.getmtime(c) > VIEJOS_DIAS * 86400:
                shutil.rmtree(c, ignore_errors=True)
    except OSError:
        pass


def _sitio_tramos(huella, salida, segundos):
    """Dónde se van dejando los tramos (y la mezcla): en los datos del programa o, si en ese disco no caben, junto al video. Si ya hay
    de un corte anterior, donde estén. Un minuto pide unos 110 MB (los tramos y el sonido), y otro tanto al unirlos."""
    aqui = os.path.join(rutas.DATOS, "editor_propio", "tramos", huella)
    alla = os.path.join(os.path.dirname(os.path.abspath(salida)), ".haciendo", huella)
    for c in (aqui, alla):
        if os.path.isdir(c):
            return c
    pide = segundos / 60.0 * 115e6 + 300e6

    def libre(c):
        while c and not os.path.isdir(c):
            c = os.path.dirname(c)
        try:
            return shutil.disk_usage(c).free
        except OSError:
            return 0
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    c = aqui if libre(rutas.DATOS) >= pide or libre(os.path.dirname(os.path.abspath(salida))) < 2 * pide else alla
    os.makedirs(c, exist_ok=True)
    return c


def _con(cod, linea, salida, a, b, avance, cancelado, log, cual, hilos=None, piso=0.0, suelo=0.0):
    lee = _lector(cod)
    hilos = hilos or _hilos(lee)
    m = Montaje(linea, hilos_dec=max(2, (os.cpu_count() or 4) // (hilos + 1)), lee=lee)
    t0 = time.time()
    _limpiar_viejos()
    carpeta = _sitio_tramos(_huella(linea, cod, m.W, m.H), salida, (b - a) / m.fps)
    tramos = _partes(m, a, b)
    solos = sum(y - x for x, y, q in tramos if q)
    log("Editor propio: %d x %d, %d cuadros en %d tramos (%d %% de un tirón), %d a la vez, con %s; las tomas las lee %s." % (
        m.W, m.H, b - a, len(tramos), round(100.0 * solos / (b - a)), hilos, cod, {"": "el procesador"}.get(m.lee, "la tarjeta (%s)" % m.lee)))
    hechos, can, fallo = {"n": 0}, threading.Lock(), []
    ahora = Ahora(linea, m, salida, [(x, y) for x, y, _q in tramos], a, b, cual, piso, suelo)
    try:
        return _hacer(linea, salida, m, tramos, a, b, cod, hilos, carpeta, ahora, hechos, can, fallo, avance, cancelado, log, t0)
    except (Cortado, KeyboardInterrupt, SystemExit):
        ahora.acabar("cortado")
        raise
    except SinCodificador as ex:
        ex.carpeta = carpeta
        ahora.acabar(*(("fallo", ex) if cod == "libx265" else (None,)))          # (con la tarjeta, hacer() sigue de otra manera)
        ex.pct = ahora.suelo
        raise
    except BaseException as ex:
        ahora.acabar("fallo", ex)
        raise


def _hacer(linea, salida, m, tramos, a, b, cod, hilos, carpeta, ahora, hechos, can, fallo, avance, cancelado, log, t0):

    def paso(n):
        with can:
            hechos["n"] += n
            v = hechos["n"]
        if avance and v // 12 != (v - n) // 12:
            avance(max(0.0, min(97.0, 96.0 * v / float(b - a))))
    rutas_t, sellos = [], {}

    def uno(x, y, toma, solo_compuesto=False):
        r = os.path.join(carpeta, "%06d_%06d.mp4" % (x, y))
        ya = "" if solo_compuesto or not os.path.isfile(r) else _bien(r, y - x)
        if ya:                                       # ya hecho antes de un corte
            sellos[r] = ya
            paso(y - x)
            ahora.tramo_hecho((x, y), True)
            return r
        for como in (["directo"] if toma and not solo_compuesto else []) + ["compuesto", "otra vez"]:
            if cancelado() or fallo:
                raise Cortado()
            mio = [0]

            def suma(n):
                mio[0] += n
                paso(n)
            try:
                if como == "directo":
                    _directo(m, m.clips[toma], x, y, r, cod, suma, lambda: cancelado() or bool(fallo), ahora)
                else:
                    _hacer_tramo(m, x, y, r, cod, suma, lambda: cancelado() or bool(fallo), ahora)
                sellos[r] = _bien(r, y - x)
                if not sellos[r]:
                    raise (RuntimeError if como == "directo" or cod == "libx265" else SinCodificador)("salió incompleto")
                ahora.tramo_hecho((x, y))
                return r
            except (Cortado, Trabado):
                raise
            except Exception as ex:
                paso(-mio[0])
                if como == "otra vez":
                    raise
                if como != "directo":
                    time.sleep(RESPIRO_S if isinstance(ex, SinCodificador) else 0.2)
                log("Aviso: el tramo %.1f-%.1f s falló (%s): lo intento %s." % (
                    x / m.fps, y / m.fps, str(ex)[:200], "cuadro a cuadro" if como == "directo" else "otra vez"))
    audio = os.path.join(carpeta, "mezcla_%d_%d.f32" % (a, b))
    listo = os.path.splitext(audio)[0] + ".m4a"

    def sonar():
        """La mezcla, y de una vez codificada mientras se hacen los tramos (en un video de 30 min eran 40 s al final, esperándola)."""
        if not mezclar(linea, a, b, audio, log, cancelado):
            return None
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", audio, "-c:a", "aac", "-b:a",
                            "320k", listo], stdin=subprocess.DEVNULL, capture_output=True, timeout=1800, creationflags=NADA)
        if r.returncode:
            raise RuntimeError(r.stderr.decode("utf-8", "replace")[-200:])
        return listo
    with ThreadPoolExecutor(hilos + 1, thread_name_prefix="tramo") as ex:
        fa = ex.submit(sonar)
        # primero lo que más tarda (lo compuesto, lo más largo): que al final no se quede uno solo trabajando
        fus = {ex.submit(uno, x, y, q): (x, y, q) for x, y, q in sorted(tramos, key=lambda z: ((z[1] - z[0]) * (0.25 if z[2] else 1.0)),
                                                                        reverse=True)}
        for fu in as_completed(list(fus)):
            try:
                rutas_t.append((fus[fu], fu.result()))
            except Exception as exx:
                fallo.append(exx)
        if not fa.done():
            ahora.paso("sonido")
        try:
            con_audio = fa.result()
        except Exception as exx:                     # (un video sin sonido no se entrega: otra vez y, si no, falla)
            if not (fallo or cancelado()):
                log("Aviso: la mezcla del sonido falló (%s): la hago otra vez." % exx)
                con_audio = sonar()
    if cancelado():
        raise Cortado()
    if fallo:
        raise min(fallo, key=lambda x: (isinstance(x, Cortado), not isinstance(x, Trabado), not isinstance(x, SinCodificador)))
    if len(set(sellos.values())) > 1:                # uno de un tirón salió codificado distinto: se rehace compuesto, como los demás
        bueno = next((sellos[r] for (_x, _y, q), r in rutas_t if not q), None) or collections.Counter(sellos.values()).most_common(1)[0][0]
        for k, ((x, y, q), r) in enumerate(rutas_t):
            if sellos[r] != bueno:
                log("Aviso: el tramo %.1f-%.1f s salió con otra codificación: lo rehago." % (x / m.fps, y / m.fps))
                rutas_t[k] = ((x, y, q), uno(x, y, q, True))
        if len(set(sellos.values())) > 1:            # (unidos así, unos se verían y otros no)
            raise (RuntimeError if cod == "libx265" else Trabado)("cada tramo sale con otra codificación")
    t1 = time.time()
    ahora.paso("uniendo")
    lista = os.path.join(carpeta, "lista.txt")
    with open(lista, "w", encoding="utf-8") as f:
        f.write("".join("file '%s'\n" % r.replace("\\", "/").replace("'", "'\\''") for _k, r in sorted(rutas_t, key=lambda z: z[0][0])))
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    ext = os.path.splitext(salida)[1] or ".mov"
    tmp = os.path.splitext(salida)[0] + ".haciendo" + ext
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lista]
    if con_audio:
        cmd += ["-i", con_audio, "-map", "0:v:0", "-map", "1:a:0", "-c:a", "copy"]
    cmd += ["-c:v", "copy", "-tag:v", "hvc1", "-movflags", "+faststart", tmp]
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=1800, creationflags=NADA)
    if r.returncode != 0:
        raise RuntimeError("no se pudieron unir los tramos (%s)" % r.stderr.decode("utf-8", "replace")[-300:])
    if not _bien(tmp, b - a):
        raise RuntimeError("el video no salió entero")
    rutas.reemplazar(tmp, salida)
    if os.environ.get("TRAILER_GUARDAR_TRAMOS") != "1":
        shutil.rmtree(carpeta, ignore_errors=True)
        if os.path.basename(os.path.dirname(carpeta)) == ".haciendo":
            try:
                os.rmdir(os.path.dirname(carpeta))
            except OSError:
                pass
    ahora.acabar("listo")
    if avance:
        avance(100.0)
    log("Editor propio: %s, %.0f s de video en %.0f s (%.1f veces más rápido que verlo)%s." % (
        os.path.basename(salida), (b - a) / m.fps, time.time() - t0, (b - a) / m.fps / max(0.1, time.time() - t0),
        "" if time.time() - t1 < 5 else ", unir %.0f s" % (time.time() - t1)))
    return salida

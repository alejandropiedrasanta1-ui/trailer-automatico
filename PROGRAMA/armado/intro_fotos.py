# -*- coding: utf-8 -*-
"""intro_fotos.py - Las intros de fotos «de composición» de los videos HORIZONTALES (9-dic).

(9-dic, la persona pidió 10 propuestas en video y luego: «en la página de Horizontal abajo deja un icono de ver más y
metes estas intros, y la que seleccione le aplicas la intro; esto aplica para todos los horizontales») Las intros de
siempre (zoom, destello, b/n, rampas) son 8 fotos sueltas con un efecto cada una. Estas juntan varias fotos en pantalla
(polaroids, mosaico, abanico…): no caben en 8 clips, así que la intro se HACE aquí con las 8 fotos del evento como UN
clip (OpenCV + ffmpeg, 1920x1080) con su SFX ya mezclado, y el armado la pone ENCIMA de las 8 fotos de la línea (que
siguen debajo, con el mismo largo: nada del plan cambia).

Duran 40 u 80 cuadros a 24 c/s: la música de la intro (01 INTRO.mp3, 144 por minuto) trae un golpe a 1,7 s y otro mayor
a 3,35 s, así que el final de la intro cae en uno de los dos sin tocar la música. Con otro largo (el de 1 min con la
canción de la persona, 2,06 s) la misma animación se estira o se aprieta.

    ESTILOS / ORDEN            las 10 (clave -> nombre, cuadros, texto)
    es(clave) · cortes(clave)  ¿es una de estas? · lo que dura cada una de las 8 fotos en la línea (suman sus cuadros)
    hacer(clave, fotos, fps, n, log, texto=(título, línea))   -> {"video", "sfx", "destello", "cuadros"} (guardado:
                               no se rehace); texto = el caption de apertura, dentro del clip (texto_apertura)
    poner(resolve, tl, mp, carpeta_mp, hecho, ini_f, log)   el clip en la pista INTRO FOTOS y el destello en LUZ

Nada pesado al importar (lo carga la ventana para la lista): numpy y cv2 entran al hacer el clip.
"""
import glob
import hashlib
import math
import os
import sys
import subprocess
import weakref
import wave

import rutas

W, H, SR = 1920, 1080, 48000
K = max(1, min(W, H) // 1080)         # (27-dic) 2 en la copia que dibuja a 3840x2160 (doble): lo que va en píxeles se multiplica
EN_4K = ("abanico",)                  # las intros que ya saben dibujarse a ese tamaño; las demás, a 1920 y DaVinci las agranda, como siempre
ADELANTE = max(0, int(os.environ.get("TRAILER_INTRO_ADELANTE", "3")))   # cuadros calculados a la vez (0 = de uno en uno)
ADELANTE_MAX, ADELANTE_PARTE = 6, 0.4  # (mejora 2325) sin TRAILER_INTRO_ADELANTE: según el procesador (_adelante)
PISTA = "INTRO FOTOS"
PISTA_SFX = "INTRO SFX"
SFX_COLA_S = 2.6                       # lo que suena el SFX después del impacto (con 40 cuadros = lo que dura la rampa)
DESTELLO_F = 12                        # cuadros del destello blanco con que entra el video
VERSION = 7                            # al cambiar una animación, sube: rehace los clips guardados (2: 11-dic, _ESPERA; 3: 12-dic, _LLEGA; 4: 18-dic, giro/tira/polaroids/vuelo; 5: las 11 en vertical; 6: 20-dic, abanico y vuelo sobre el título; 7: 20-dic, vuelo/abanico/polaroids enteros en el cuadro, mosaico sin caras bajo el título)
AY_VERTICAL = 0.34                     # (mejora 2320) dónde se recorta una foto vertical en un cuadro apaisado (0 arriba)

ESTILOS = {
    "rafaga": {"nombre": "Ráfaga", "cuadros": 40, "corto": "Disparos de cámara",
               "texto": "Cada foto es un disparo: flash, golpe de zoom y un visor que enfoca; se acelera hasta el video."},
    "polaroids": {"nombre": "Polaroids", "cuadros": 80, "corto": "Caen sobre la mesa",
                  "texto": "Las fotos caen una a una sobre la mesa y la última se acerca hasta llenar la pantalla."},
    "tira": {"nombre": "Película", "cuadros": 40, "corto": "Tira de cine en sepia",
             "texto": "Una tira de cine en sepia avanza de foto en foto y la última se abre hacia el video a color."},
    "mosaico": {"nombre": "Mosaico", "cuadros": 80, "corto": "Un mural que se arma",
                "texto": "Las 8 fotos entran de los lados hasta armar un mural y la cámara se mete en él."},
    "muro": {"nombre": "Muro", "cuadros": 80, "corto": "Columnas que suben y bajan",
             "texto": "Columnas de fotos inclinadas que suben y bajan a saltos con la música; al final la cámara se mete."},
    "luz": {"nombre": "Luz suave", "cuadros": 80, "corto": "Fundidos con luz cálida",
            "texto": "Las fotos se funden una en otra con movimiento lento y una luz cálida que cruza."},
    "glitch": {"nombre": "Glitch", "cuadros": 40, "corto": "Colores partidos, de fiesta",
               "texto": "Cortes rápidos con los colores partidos, franjas corridas y golpe de zoom."},
    "giro": {"nombre": "Giro", "cuadros": 40, "corto": "Cada foto entra girando",
             "texto": "Cada foto entra girando sobre la anterior, con estela."},
    "abanico": {"nombre": "Abanico", "cuadros": 80, "corto": "Se abren como cartas",
                "texto": "Las fotos salen de un mazo y se abren en abanico; el mazo se cierra y entra el video."},
    "vuelo": {"nombre": "Vuelo", "cuadros": 80, "corto": "La cámara vuela entre fotos",
              "texto": "La cámara vuela hacia adelante entre fotos que flotan con luces de fondo; la última llena la pantalla."},
    # (18-dic, intro «Fotos en 3D»; la persona: «sigue puliendo las intros de las plantillas de fotos», con Depth Anything 3)
    "profundidad": {"nombre": "Fotos en 3D", "cuadros": 80, "corto": "La cámara entra en cada foto",
                    "texto": "Cada foto cobra profundidad: las personas se separan del fondo y la cámara se mete entre "
                             "ellas; la última se abre con un destello hacia el video."},
}
ORDEN = list(ESTILOS)
_CORTES = {"rafaga": [9, 7, 6, 5, 4, 4, 3, 2]}


def es(clave):
    """Una intro de composición («Ver más»). Las de Ajustes (BASE: Zoom…) no: build_trailers las hace con Fusion."""
    c = str(clave or "").lower()
    return c in ESTILOS and not ESTILOS[c].get("base")


def es_base(clave):
    """(11-dic) Una de las 7 de Ajustes (Zoom, Destello, B/N…): en las plantillas horizontales también va como clip."""
    return str(clave or "").lower() in BASE


def nombre(clave):
    return ESTILOS[clave]["nombre"]


def cortes(clave):
    """Lo que dura en la línea cada una de las 8 fotos que quedan debajo del clip (suman los cuadros de la intro)."""
    return list(_CORTES.get(clave) or [ESTILOS[clave]["cuadros"] // 8] * 8)


# En qué cuadro de la animación empieza a entrar cada una de las 8 fotos: al armar, cada entrada se lleva al cuadro
# donde empieza SU foto en la línea (en las horizontales automáticas, cada 2 golpes de la canción: automaticas.py).
_INICIOS = {"rafaga": [0, 9, 16, 22, 27, 31, 35, 38], "polaroids": [9 * k for k in range(8)],
            "tira": [5 * k for k in range(8)], "mosaico": [7.5 * k for k in range(8)],
            "muro": [10 * k for k in range(8)], "luz": [10 * k for k in range(8)],
            "glitch": [5 * k for k in range(8)], "giro": [5 * k for k in range(8)],
            "abanico": [8 * k for k in range(8)], "vuelo": [10 * k for k in range(8)]}
# Si la primera foto dura mucho más que las otras (la apertura con el título): «antes» = la animación espera quieta y
# arranca a su paso justo antes de la segunda; «despues» = arranca ya y espera con la primera foto puesta.
# (11-dic, VISTO en Horizontal 1 y 2 —primer hueco de 2,4/3,0 s—: con «antes» Polaroids, Mosaico y Abanico abrían
# con ~2 s de mesa o fondo vacío y solo el título; Polaroids casi negro) ahora la primera foto entra ya
_ESPERA = {"polaroids": "despues", "mosaico": "despues", "abanico": "despues", "tira": "antes",
           "rafaga": "despues", "glitch": "despues", "giro": "despues", "vuelo": "despues", "muro": "despues"}
# (12-dic, MEDIDO en Horizontal 1 y 2: la polaroid pegaba en la mesa ~0,8 s después del golpe de la música) cuadros de
# la animación entre que una foto EMPIEZA a entrar (_INICIOS) y su golpe —el impacto que ya marcan sus SFX en
# _sonidos—: _nudos pone ese golpe en el borde del hueco. Las que no están pegan al empezar (Ráfaga, Tira, Glitch, Luz).
_LLEGA = {"polaroids": 4.0, "mosaico": 5.0, "abanico": 4.0, "giro": 1.8, "vuelo": 5.5}


def _nudos(clave, n, marcas=None):
    """(cuadros del clip, cuadros de la animación): por dónde pasa el tiempo de la animación en cada cuadro del clip.
    marcas: los 9 bordes de las 8 fotos en el clip (0 … n); sin ellas, la animación entera estirada pareja."""
    N = float(ESTILOS[clave]["cuadros"])
    if not marcas or len(marcas) != 9 or any(b - a < 1 for a, b in zip(marcas, marcas[1:])):
        return [0.0, float(n)], [0.0, N]
    sal = [float(m) for m in marcas]
    ani = [float(a) for a in _INICIOS[clave]] + [N]
    pasos = sorted(b - a for a, b in zip(sal[1:-1], sal[2:]))
    med = pasos[len(pasos) // 2] if pasos else 0.0
    ll = float(_LLEGA.get(clave) or 0)
    if ll > 0 and med > 0:
        # (12-dic) el GOLPE de cada foto (aterriza, se asienta, el giro a medias) cae en el borde de su hueco, que es
        # el golpe de la música; la entrada pasa al final del hueco anterior. La primera foto entra desde el cuadro 0 a
        # su paso, espera quieta y la segunda entra a su paso para pegar en el borde 1.
        paso_a = sorted(b - a for a, b in zip(ani[1:-2], ani[2:-1]))[3]
        r = med / paso_a                                 # cuadros del clip por cuadro de la animación
        golpe = [0.0] + [a + ll for a in ani[1:-1]] + [N]
        a1, b1 = sal[0] + ll * r, sal[1] - ll * r
        if b1 - a1 > 2:
            return [sal[0], a1, b1] + sal[1:], [0.0, ll, ani[1]] + golpe[1:]
        return sal, golpe
    espera = _ESPERA.get(clave)
    if espera and med > 0 and sal[1] - sal[0] > 1.5 * med:
        if espera == "antes":
            sal, ani = [sal[0], sal[1] - med] + sal[1:], [ani[0], ani[0]] + ani[1:]
        else:
            sal, ani = [sal[0], sal[0] + med] + sal[1:], [ani[0], ani[1] - 0.01] + ani[1:]
    return sal, ani


def _a_clip(c, sal, ani):
    """El cuadro del clip donde cae el cuadro `c` de la animación (para los sonidos)."""
    for k in range(len(ani) - 2, -1, -1):
        if ani[k + 1] > ani[k] and c >= ani[k]:
            return sal[k] + (min(c, ani[k + 1]) - ani[k]) * (sal[k + 1] - sal[k]) / (ani[k + 1] - ani[k])
    return sal[0]


def carpeta():
    d = os.path.join(rutas.DATOS, "intros_fotos" if W >= H else os.path.join("intros_fotos", "vertical"))
    os.makedirs(d, exist_ok=True)
    return d


# (18-dic, mejora 2365; la persona: «en las verticales puedes poner la opción de crear intros con fotos, así como las
# horizontales en forma vertical») las intros a 1080x1920 para las plantillas VERTICALES: el mismo código con W y H
# cambiados (vertical()). MEDIDO en una hoja con 8 fotos de la boda 27-nov: ráfaga, glitch, giro, luz y muro llenan
# el cuadro; tira, polaroids, mosaico, abanico y vuelo están pensadas para apaisado (tarjetas chicas en mucho vacío,
# la película cruzada debajo del texto): en vertical van como ráfaga. (18-dic, la persona: «que cualquiera que se escoja
# se adapte a las plantillas horizontales o verticales») cada una tiene ya su diseño 9:16 (W < H dentro de su función:
# la tira corre de arriba abajo, el mosaico es de 2×4, el abanico más cerrado y encima del título, las polaroids en
# tres filas y el vuelo con tarjetas verticales): van todas
VERTICALES_OK = ("rafaga", "glitch", "giro", "luz", "muro", "profundidad", "tira", "polaroids", "mosaico", "abanico",
                 "vuelo")
_VERTICAL = {}


def vertical():
    """Este módulo dibujando a 1080x1920 (otra copia, una vez); sus clips van a intros_fotos/vertical."""
    if W < H:
        return sys.modules[__name__]
    if "m" not in _VERTICAL:
        import types
        with open(__file__, encoding="utf-8") as f:
            src = f.read().replace("W, H, SR = 1920, 1080, 48000", "W, H, SR = 1080, 1920, 48000", 1)
        m = types.ModuleType(__name__ + "_vertical")
        m.__file__ = __file__
        exec(compile(src, __file__, "exec"), m.__dict__)
        _VERTICAL["m"] = m
    return _VERTICAL["m"]


_DOBLE = {}


def doble(clave):
    """(27-dic; la persona: «sigue puliendo») Este módulo dibujando a 3840x2160 (otra copia, una vez), para la intro o el cierre `clave` de un video en 4K: las letras
    del nombre y las fotos, tan nítidas como el video. Este mismo, si esa intro aún no sabe (EN_4K)."""
    if W < H or K > 1 or str(clave or "").lower() not in EN_4K:
        return sys.modules[__name__]
    if "m" not in _DOBLE:
        import types
        with open(__file__, encoding="utf-8") as f:
            src = f.read().replace("W, H, SR = 1920, 1080, 48000", "W, H, SR = 3840, 2160, 48000", 1)
        m = types.ModuleType(__name__ + "_4k")
        m.__file__ = __file__
        exec(compile(src, __file__, "exec"), m.__dict__)
        _DOBLE["m"] = m
    return _DOBLE["m"]


def clave_vertical(clave):
    """La intro que va en vertical para la elegida (las que no caben en 9:16 van como ráfaga)."""
    clave = str(clave or "").lower()
    return clave if clave in VERTICALES_OK or es_base(clave) else "rafaga"


def _audios():
    """Las carpetas de audio con licencia. (9-dic, la persona con la 1.9.103 instalada: «los ejemplos no están») En
    Windows instalado rutas.AUDIO es DATOS/audio y ahí solo llegan los archivos SUELTOS (rutas.guardar_protegidos):
    las subcarpetas INTROS y SFX se quedan en recursos/audio del programa, así que se mira en las dos."""
    out = []
    for d in (rutas.AUDIO, os.path.join(rutas.RECURSOS, "audio")):
        if os.path.isdir(d) and os.path.normcase(d) not in [os.path.normcase(x) for x in out]:
            out.append(d)
    return out


def muestra(clave):
    """(video de ejemplo o None, miniatura o None) para la ventana («Ver más»)."""
    # con SFX de la biblioteca: fuera de git. (9-dic) Si está en las dos carpetas, el más NUEVO: en esta PC quedó en
    # DATOS/audio/INTROS una copia vieja (sin caption) que le ganaba a la que trae el programa
    hay = [v for v in (os.path.join(d, "INTROS", clave + ".mp4") for d in _audios()) if os.path.isfile(v)]
    v = max(hay, key=os.path.getmtime) if hay else None
    m = os.path.join(rutas.RECURSOS, "intros_fotos", clave + ".jpg")
    return v, (m if os.path.isfile(m) else None)


# ------------------------------------------------------------------ curvas
def c01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else float(x))


def eo(x):
    return 1 - (1 - c01(x)) ** 3


def ei(x):
    return c01(x) ** 3


def eio(x):
    x = c01(x)
    return x * x * (3 - 2 * x)


def eio3(x):
    x = c01(x)
    return 4 * x ** 3 if x < 0.5 else 1 - 4 * (1 - x) ** 3


def eio5(x):
    x = c01(x)
    return 16 * x ** 5 if x < 0.5 else 1 - 16 * (1 - x) ** 5


# ------------------------------------------------------------------ imagen (numpy y cv2, al usarse)
class _Lienzo:
    """Lo que comparten las 10: leer y recortar fotos, mover capas, tarjetas con sombra, viñeta y grano."""

    def __init__(self):
        import cv2
        import numpy as np
        self.cv2, self.np = cv2, np
        self.rng = np.random.default_rng(9)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
        self.vin = np.clip((r - 0.35) / 0.65, 0, 1) ** 2
        # (mejora 2323) caras por id de la foto leída / del recorte, con una referencia débil a la imagen (no la retiene:
        # los recortes de paso, como los de Luz antes del velo, son de 36 MB)
        self._caras, self._focos = {}, {}
        self.focos = {}                             # (mejora 2543) ruta -> las caras que mandan en esa foto (el cierre)

    def leer(self, ruta, tope=2600):
        cv2, np = self.cv2, self.np
        im = cv2.imdecode(np.fromfile(ruta, np.uint8), cv2.IMREAD_COLOR)        # ya derecha (EXIF)
        if im is None:
            raise ValueError("no se pudo leer %s" % os.path.basename(ruta))
        h, w = im.shape[:2]
        if max(h, w) > tope:
            s = tope / float(max(h, w))
            im = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        out = im.astype(np.float32) / 255.0
        cs = _caras_de(im)
        foco = self.focos.get(os.path.normcase(str(ruta)))
        if foco:                                    # (mejora 2543) el cierre: el recorte va hacia la festejada, no
            cs = [tuple(c) for c in foco]           # hacia la cara más grande de la foto
        if cs:
            self._caras[id(out)] = (weakref.ref(out), cs)
        return out

    def cubrir(self, im, w, h, ax=0.5, ay=None, nitidez=0.6):
        cv2, np = self.cv2, self.np
        ih, iw = im.shape[:2]
        s = max(w / iw, h / ih)
        nw, nh = int(math.ceil(iw * s)), int(math.ceil(ih * s))
        if ay is None:
            # (16-dic, mejora 2320) una foto VERTICAL en un cuadro apaisado (las intros a pantalla completa de las
            # horizontales: se ve el 37 % de su alto) se recortaba por el medio y la cara quedaba en el borde de arriba
            # o fuera: MEDIDO en la boda 13-dic, la cara de las 72 verticales está a 0,28-0,42 de su alto (mediana
            # 0,34); con AY_VERTICAL se ven todas
            ay = AY_VERTICAL if ih > iw and nh > 1.5 * h and _mejora_2320() else 0.5
        g = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_LANCZOS4 if s > 1 else cv2.INTER_AREA)
        if nitidez and s > 1.4:                     # foto chica agrandada: un poco de nitidez
            g = np.clip(g + nitidez * (g - cv2.GaussianBlur(g, (0, 0), s * 0.5)), 0, 1)
        x, y = int(round((nw - w) * ax)), int(round((nh - h) * ay))
        par = self._caras.get(id(im))
        cs = par[1] if par is not None and par[0]() is im else None
        foco = None
        if cs:
            # (mejora 2323) el recorte deja dentro las caras (con su frente y pelo); ax/ay solo dicen hacia dónde
            # se prefiere cuando caben de varias maneras
            (x0, y0, _x1, _y1), foco = _ventana_caras(cs, w / float(nw), h / float(nh), ax, ay)
            x, y = int(round(x0 * nw)), int(round(y0 * nh))
        x, y = min(max(0, x), nw - w), min(max(0, y), nh - h)
        out = np.ascontiguousarray(g[y:y + h, x:x + w])
        if foco is not None:                        # las caras, en píxeles del recorte (para los zooms: hacia)
            self._focos[id(out)] = (weakref.ref(out), [(c[0] * nw - x, c[1] * nh - y, c[2] * nw, c[3] * nh) for c in cs])
        return out

    def hacia(self, im, s, tam=(W, H)):
        """(mejora 2323) Dónde poner el centro de im (afin) al agrandarla s veces: sin caras, el centro del cuadro
        (como antes: todo zoom iba al centro y la cabeza de la novia, en lo alto de la foto, se cortaba al empezar cada
        foto de Zoom); con caras, _centro_zoom."""
        par = self._focos.get(id(im))
        if par is None or par[0]() is not im:
            return tam[0] / 2.0, tam[1] / 2.0
        ih, iw = im.shape[:2]
        return _centro_zoom(par[1], iw, ih, s, tam)

    def con_caras(self, nueva, de):
        """(mejora 2323) nueva (hecha de «de», del mismo tamaño: un velo, en blanco y negro) con sus caras."""
        par = self._focos.get(id(de))
        if par is not None and par[0]() is de and nueva.shape[:2] == de.shape[:2]:
            self._focos[id(nueva)] = (weakref.ref(nueva), par[1])
        return nueva

    def afin(self, im, cx, cy, s=1.0, ang=0.0, tam=(W, H), reflejo=False):
        cv2 = self.cv2
        ih, iw = im.shape[:2]
        M = cv2.getRotationMatrix2D((iw / 2.0, ih / 2.0), ang, s)
        M[0, 2] += cx - iw / 2.0
        M[1, 2] += cy - ih / 2.0
        return cv2.warpAffine(im, M, tam, flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_REFLECT if reflejo else cv2.BORDER_CONSTANT)

    def capa(self, img, im, cx, cy, s=1.0, ang=0.0, a=1.0, luz=1.0):
        """Pone la capa RGBA `im` (premultiplicada) sobre `img` EN SU SITIO, centrada en (cx, cy), escalada y girada.
        Solo calcula el rectángulo que ocupa (una tarjeta chica no cuesta un cuadro entero: el abanico tardaba 8 min)."""
        cv2 = self.cv2
        ih, iw = im.shape[:2]
        r = math.radians(ang)
        co, si = abs(math.cos(r)), abs(math.sin(r))
        bw, bh = (iw * co + ih * si) * s / 2.0 + 2, (iw * si + ih * co) * s / 2.0 + 2
        x0, y0 = max(0, int(math.floor(cx - bw))), max(0, int(math.floor(cy - bh)))
        x1, y1 = min(img.shape[1], int(math.ceil(cx + bw))), min(img.shape[0], int(math.ceil(cy + bh)))
        if x1 <= x0 or y1 <= y0 or a <= 0:
            return img
        M = cv2.getRotationMatrix2D((iw / 2.0, ih / 2.0), ang, s)
        M[0, 2] += cx - iw / 2.0 - x0
        M[1, 2] += cy - ih / 2.0 - y0
        t = cv2.warpAffine(im, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        zona = img[y0:y1, x0:x1]
        zona *= 1 - t[..., 3:4] * a
        zona += t[..., :3] * (a * luz)
        return img

    @staticmethod
    def sobre(fondo, capa, a=1.0):
        al = capa[..., 3:4] * a                     # capa RGBA premultiplicada
        return fondo * (1 - al) + capa[..., :3] * a

    def tarjeta(self, foto, borde=12, abajo=0, papel=(0.96, 0.97, 0.97), margen=6):
        np = self.np
        h, w = foto.shape[:2]
        c = np.zeros((h + 2 * borde + abajo + 2 * margen, w + 2 * borde + 2 * margen, 4), np.float32)
        c[margen:-margen, margen:-margen, :3] = papel
        c[margen:-margen, margen:-margen, 3] = 1
        c[margen + borde:margen + borde + h, margen + borde:margen + borde + w, :3] = foto
        return c

    def sombra(self, card, sigma=18, fuerza=0.55, pad=50):
        cv2, np = self.cv2, self.np
        a = cv2.copyMakeBorder(card[..., 3], pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
        s = np.zeros(a.shape + (4,), np.float32)
        s[..., 3] = cv2.GaussianBlur(a, (0, 0), sigma) * fuerza
        return s

    @staticmethod
    def pegar(img, tile, x, y, brillo=1.0):
        x, y = int(round(x)), int(round(y))
        th, tw = tile.shape[:2]
        x0, y0, x1, y1 = max(0, x), max(0, y), min(img.shape[1], x + tw), min(img.shape[0], y + th)
        if x1 > x0 and y1 > y0:
            img[y0:y1, x0:x1] = tile[y0 - y:y1 - y, x0 - x:x1 - x] * brillo

    def acabado(self, img, grano=0.012, vin=0.22, rng=None):
        # (14-dic) la viñeta de cada fuerza se calcula una vez (antes, en cada cuadro: 1/3 de lo que tardaba esto)
        # (mejora 2325) rng: el azar del grano de ESE cuadro (render_video lo hace en hilos: cada cuadro con el suyo)
        np = self.np
        rng = rng if rng is not None else self.rng
        caja = self.__dict__.setdefault("_vinf", {})
        if vin not in caja:
            v1 = (1 - vin * self.vin)[..., None].astype(np.float32)
            caja[vin] = (v1, np.ascontiguousarray(np.repeat(v1, 3, 2)))
        v1, v3 = caja[vin]
        if img.dtype == np.float32 and img.shape == v3.shape:
            img = self.cv2.multiply(np.ascontiguousarray(img), v3)     # lo mismo que img * v1, en varios núcleos
        else:
            img = img * v1
        if grano:
            g = rng.standard_normal((H // K, W // K, 1), dtype=np.float32)
            g *= grano
            if K > 1:                                # el mismo grano, del mismo tamaño en la pantalla
                g = self.cv2.resize(g, (W, H), interpolation=self.cv2.INTER_CUBIC)[..., None]
            img += g
        return img


# Cada estilo: f(L, fotos) -> dict(N, cuadro(f), S, obt, [post]); sus sonidos, en _sonidos().
# cuadro(f) da la imagen (float, BGR) del cuadro f (0..N, con decimales: de ahí la estela). El final de todas se aclara
# hacia el blanco: el video entra con un destello (DESTELLO_F cuadros en la pista LUZ).
RAFAGA_FLASH = 0.55


def _rafaga(L, fotos):
    cv2, np = L.cv2, L.np
    cor = _CORTES["rafaga"]
    ini = np.cumsum([0] + cor)
    N = 40
    fs = [L.cubrir(f, int(W * 1.15), int(H * 1.15)) for f in fotos]

    rayas = {}

    def visor(img, e):
        # (14-dic, MEDIDO: 44 % de la intro —0,13 s por muestra— mezclando el cuadro 4K entero para unas rayas finas)
        # solo los píxeles de las rayas; el dibujo depende de r (60 tamaños), se hace una vez por tamaño. Mismo resultado.
        r = int(150 - 60 * e)
        if r not in rayas:
            m = np.zeros((H, W), np.uint8)
            a, lado = 90, 80
            for x, y, dx, dy in ((a, a, 1, 1), (W - a, a, -1, 1), (a, H - a, 1, -1), (W - a, H - a, -1, -1)):
                cv2.line(m, (x, y), (x + dx * lado, y), 255, 3, cv2.LINE_AA)
                cv2.line(m, (x, y), (x, y + dy * lado), 255, 3, cv2.LINE_AA)
            cv2.rectangle(m, (W // 2 - r, H // 2 - r), (W // 2 + r, H // 2 + r), 255, 2, cv2.LINE_AA)
            cv2.line(m, (W // 2 - 14, H // 2), (W // 2 + 14, H // 2), 255, 2, cv2.LINE_AA)
            cv2.line(m, (W // 2, H // 2 - 14), (W // 2, H // 2 + 14), 255, 2, cv2.LINE_AA)
            ys, xs = np.nonzero(m)
            rayas[r] = (ys, xs, (m[ys, xs].astype(np.float32) / 255 * 0.8)[:, None])
        ys, xs, k = rayas[r]
        col = np.array([0.55, 0.9, 1.0] if e >= 0.99 else [1, 1, 1], np.float32)
        img[ys, xs] = img[ys, xs] * (1 - k) + col * k     # img es nuevo (cuadro() se lo pasa sumado): se cambia ahí
        return img

    def cuadro(f):
        i = min(7, int(np.searchsorted(ini, f, side="right") - 1))
        g = f - ini[i]
        e = eo(g / 3.0)
        s = (1 / 1.15) * (1.15 - 0.10 * e - 0.004 * g)
        img = L.afin(fs[i], *L.hacia(fs[i], s), s=s, ang=(1.8 if i % 2 else -1.8) * (1 - e), reflejo=True)
        # (18-dic; VISTO cuadro a cuadro: el flash de cada foto dejaba 7 de los 40 cuadros casi blancos —y el título
        # borrado en ellos—) el clic de cámara, más corto y sin encandilar: 0,55 en vez de 0,8, y se apaga antes
        return visor(img + RAFAGA_FLASH * math.exp(-g / 0.9), e)

    return dict(N=N, cuadro=cuadro, S=4, obt=0.5)


def _mesa(L):
    cv2, np = L.cv2, L.np
    g = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    base = np.zeros((H, W, 3), np.float32)
    base[:] = np.array([0.075, 0.105, 0.16], np.float32)
    base *= (1.15 - 0.35 * g)[..., None]
    r = np.random.default_rng(5)
    v1 = cv2.resize(r.standard_normal((270, 6)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    v2 = cv2.resize(r.standard_normal((540, 24)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    base *= (1 + 0.10 * v1 + 0.05 * v2)[..., None]
    return np.clip(base * (1 - 0.45 * L.vin)[..., None], 0, 1)


def _polaroids(L, fotos):
    paso, lead, N = 9.0, 6, 80
    # (20-dic, VISTO en 9:16: con 440 las de los lados salían cortadas por el borde del cuadro y la fila de abajo rozaba
    # el título) 400: caben las dos columnas con margen
    lado = 380 if W >= H else 400                    # (18-dic) en 9:16, más grandes: llenan el alto
    GRANDE = 1.25 if W >= H else 1.3                 # la última, la que se acerca al final
    cards = []
    for k_, f in enumerate(fotos):
        # (20-dic) la grande del final se hacía con la foto de 380 px y se agrandaba 1,25: blanda justo la que más se
        # mira (y luego se le acerca la cámara). Ahora se recorta ya a su tamaño
        e_ = GRANDE if k_ == 7 else 1.0
        c = L.tarjeta(L.cubrir(f, int(lado * e_), int(lado * e_), ay=0.3), borde=int(20 * e_), abajo=int(80 * e_))
        cards.append((c, L.sombra(c, 18 * e_, 0.55, int(50 * e_))))
    # (18-dic; VISTO en la hoja: las de (730, 800) y (1180, 810) y la grande del final caían sobre el título —abajo al
    # centro— y «Valeria» se perdía sobre el borde blanco) abajo al centro no cae ninguna: las dos de allí suben al
    # medio y la grande del final, más arriba y algo menor (su borde de abajo queda encima del título)
    slots = [(310, 300, -9, 1.0), (1590, 770, 7, 1.0), (640, 470, -5, 1.0), (1250, 290, 6, 1.0),
             (300, 790, 8, 1.0), (1610, 300, -7, 1.0), (1320, 520, -4, 1.0), (960, 405, 3, 1.0)]
    if W < H:                                        # (18-dic) en 9:16: tres filas, todas encima del título (~0,7 del alto)
        slots = [(295, 335, -9, 1.0), (785, 350, 7, 1.0), (300, 700, -5, 1.0), (790, 665, 6, 1.0),
                 (285, 1015, 8, 1.0), (800, 1000, -7, 1.0), (560, 500, -4, 1.0), (540, 680, 3, 1.0)]
    px, py = slots[7][0], slots[7][1] - 40 * GRANDE  # el centro de la FOTO de la grande (sin la franja de papel)
    hechas = {0: _mesa(L)}

    def poner(img, k, e, a):
        x, y, ang, sc = slots[k]
        c, s = cards[k]
        d = 12 + 60 * (1 - e)
        esc = sc * (1 + 0.9 * (1 - e))
        giro = ang + (16 if k % 2 else -16) * (1 - e)
        img = img.copy()                             # (la base queda guardada: no se pinta encima de ella)
        L.capa(img, s, x + d, y + d * 1.3, esc, giro, a * (0.5 + 0.5 * e))
        return L.capa(img, c, x, y - 50 * (1 - e), esc, giro, a)

    def base(n):
        if n not in hechas:
            hechas[n] = poner(base(n - 1), n - 1, 1.0, 1.0)
        return hechas[n]

    def cuadro(f):
        k = sum(1 for j in range(8) if f >= lead + j * paso)
        img = base(k)
        if k < 8:
            g = (f - (lead + k * paso - 6)) / 6.0
            if g > 0:
                img = poner(img, k, eo(g), min(1.0, g * 3))
        f0 = lead + 7 * paso + 3
        u = c01((f - f0) / (N - f0))
        # (20-dic, VISTO: el acercamiento final iba al centro del cuadro y se quedaba en 1,6: el último cuadro era la
        # mesa con la grande arriba y medio fuera) ahora va HACIA la foto de la grande, que acaba centrada y llenando
        # el alto (el ancho en 9:16): «la última se acerca hasta llenar la pantalla»
        zs, zf, t = 1.04 - 0.04 * f / N, 1 + 1.0 * ei(u), eio(u)
        x1, y1 = W / 2 + (px - W / 2) * zs, H / 2 + (py - H / 2) * zs
        return L.afin(img, x1 + (W / 2 - x1) * (zf + t), y1 + (H / 2 - y1) * (zf + t), zs * zf, 0,
                      reflejo=True) + 0.6 * u ** 3

    # mas: en el acercamiento final, el doble de muestras (los bordes blancos corren y la estela se veía a saltos)
    return dict(N=N, cuadro=cuadro, S=6, obt=0.5, mas=lambda f: 2 if f > lead + 7 * paso + 5 else 1)


TIRA_CORRE = 0.6     # (18-dic; VISTO cuadro a cuadro: la película corría los 5 cuadros de cada foto y ~60 % de la intro
#                      era estela) la parte de cada paso en que la película avanza; el resto se queda quieta sobre la foto,
#                      como un proyector que corre a saltos


def _tira(L, fotos):
    cv2, np = L.cv2, L.np
    paso, N = 5.0, 40
    # (18-dic) en 9:16 la película se dibuja acostada en un lienzo apaisado (WL × HL) con cada foto recortada en
    # vertical y girada, y el cuadro se gira 90° al final: corre de arriba abajo con las fotos derechas
    vertical = W < H
    WL, HL = (H, W) if vertical else (W, H)

    def foto_tira(fo):
        if vertical:
            return cv2.rotate(np.ascontiguousarray(L.cubrir(fo, FH, FW)), cv2.ROTATE_90_COUNTERCLOCKWISE)
        return L.cubrir(fo, FW, FH)

    def girar(img):
        return np.ascontiguousarray(cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)) if vertical else img
    FW, FH, GAP, MAR = 1120, 630, 48, 70
    HS = FH + 2 * MAR
    ancho = GAP + 10 * (FW + GAP)
    tira = np.zeros((HS, ancho, 4), np.float32)
    tira[..., :3] = 0.035
    tira[..., 3] = 1
    for x in range(20, ancho - 60, 84):
        for y in (18, HS - 18 - 34):
            cv2.rectangle(tira, (x, y), (x + 46, y + 34), (0.80, 0.84, 0.86, 1), -1)
    xc = []
    # (mejora 2324) los cuadros de las puntas (0 y 9) iban vacíos: VISTO en la hoja de la boda 13-dic, al empezar y al
    # acabar (el zoom sobre la última) un hueco oscuro de un cuarto del ancho, como si faltara una foto. Ahora la
    # película sigue: en la punta de la izquierda la última foto y en la de la derecha la primera (en gris, a medias)
    puntas = {0: 7, 9: 0} if _mejora_2324() else {}
    for j in range(10):
        x0 = GAP + j * (FW + GAP)
        if 1 <= j <= 8 or j in puntas:
            gris = foto_tira(fotos[j - 1 if 1 <= j <= 8 else puntas[j]]) @ np.array([0.114, 0.587, 0.299], np.float32)
            gris = np.clip((gris - 0.5) * 1.18 + 0.52, 0, 1) * (0.55 if j in puntas else 1.0)
            tira[MAR:MAR + FH, x0:x0 + FW, :3] = gris[..., None] * np.array([0.80, 0.93, 1.0], np.float32)
            if 1 <= j <= 8:
                xc.append(x0 + FW / 2)
        else:
            tira[MAR:MAR + FH, x0:x0 + FW, :3] = 0.07
    g = np.linspace(0, 1, HL, dtype=np.float32)[:, None]
    fondo = (np.array([0.05, 0.07, 0.10], np.float32) * (1.2 - 0.5 * g)[..., None]) * np.ones((HL, WL, 3), np.float32)

    def cuadro(f):
        i = min(6, int(f / paso))
        u = (f - i * paso) / paso
        X = xc[i] + (xc[i + 1] - xc[i]) * eio5(c01(u / TIRA_CORRE)) if f < 7 * paso else xc[7]
        z = ei((f - 7 * paso) / (N - 7 * paso)) if f > 7 * paso else 0.0
        M = cv2.getRotationMatrix2D((X, HS / 2.0), -3.0 * (1 - z), 1.0 + (WL / FW - 1.0) * z)
        M[0, 2] += WL / 2 - X
        M[1, 2] += HL / 2 - HS / 2.0
        capa = cv2.warpAffine(tira, M, (WL, HL), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        return girar(L.sobre(fondo, capa) + 0.45 * z ** 3)

    def post(img, f, rng=None):
        rng = rng if rng is not None else L.rng
        img = img * (1 + 0.035 * math.sin(f * 2.4) + 0.02 * rng.standard_normal())
        for _ in range(2):                           # rayas de película
            x = int(rng.integers(0, W))
            img[:, x:x + 2] += 0.10
        return L.acabado(img, 0.02, 0.3, rng)

    def pos(f):
        if f >= 7 * paso:
            return xc[7]
        i = min(6, int(f / paso))
        return xc[i] + (xc[i + 1] - xc[i]) * eio5(c01((f - i * paso) / paso / TIRA_CORRE))

    def estela(f0, f1):
        """(17-dic, mejora 2327, la persona: «sigue puliendo») El cuadro con la película corriendo de f0 a f1 (lo que
        dura el obturador). VISTO en la hoja de la boda 27-nov: con la intro estirada a la canción quedaban 3 muestras
        por cuadro y en lo más rápido de cada paso (~160 px por cuadro) se veían 3 copias sueltas de la foto, a ~40 px,
        en vez de una estela. Mientras la película solo corre (sin el zoom del final) se mueve en línea recta a lo
        largo de sí misma: la estela es la película desenfocada a lo largo, con UNA muestra (además, más rápido)."""
        if f1 > 7 * paso:                            # el zoom del final gira y crece: con muestras, como siempre
            return None
        X = pos(0.5 * (f0 + f1))
        k = int(round(abs(pos(f1) - pos(f0))))
        x0 = max(0, int(X - WL / 2.0 - k - 160))     # solo lo que se ve (la película entera son 142 MB)
        x1 = min(tira.shape[1], int(X + WL / 2.0 + k + 160))
        src = tira[:, x0:x1]
        if k >= 3:
            src = cv2.blur(src, (k, 1), borderType=cv2.BORDER_CONSTANT)
        M = cv2.getRotationMatrix2D((X - x0, HS / 2.0), -3.0, 1.0)
        M[0, 2] += WL / 2 - (X - x0)
        M[1, 2] += HL / 2 - HS / 2.0
        capa = cv2.warpAffine(src, M, (WL, HL), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        return girar(L.sobre(fondo, capa))

    out = dict(N=N, cuadro=cuadro, S=16, obt=0.7, post=post)
    if _mejora_2325() and _mejora_2327():
        out["estela"] = estela
    return out


def _mosaico(L, fotos):
    cv2, np = L.cv2, L.np
    hb, lead, N = 7.5, 5, 80
    cols = 4 if W >= H else 2                        # (18-dic) en 9:16 la rejilla es de 2 x 4 (540 x 480)
    TW, TH = W // cols, H // (8 // cols)
    tiles = [L.cubrir(f, TW - 8, TH - 8, ay=0.3) for f in fotos]
    # (20-dic, VISTO en la hoja: el mural llena la pantalla y el título caía sobre la cara de la foto que tocara debajo
    # —la «V» de Valeria cruzando la cara de la celda de abajo al centro—) qué foto va en cada celda se elige: bajo
    # el título (su franja: del alto de las letras a la línea de abajo, el 60 % del ancho; en 9:16 el 84 %) van las
    # fotos cuya cara queda fuera de él; con todo igual, cada una en su sitio de siempre
    by0, by1 = H * 0.735 - 98, H * 0.735 + 162
    bx0, bx1 = (W * 0.20, W * 0.80) if W >= H else (W * 0.08, W * 0.92)

    def tapa(i, c):
        par = L._focos.get(id(tiles[i]))
        if par is None or par[0]() is not tiles[i]:
            return 0.0
        ox, oy, t = (c % cols) * TW + 4, (c // cols) * TH + 4, 0.0
        for (x, y, w, h) in par[1]:
            ix = max(0.0, min(ox + x + w, bx1) - max(ox + x, bx0))
            iy = max(0.0, min(oy + y + h, by1) - max(oy + y, by0))
            t += ix * iy / max(1.0, w * h)
        return t
    tapan = [[tapa(i, c) for c in range(8)] for i in range(8)]
    if any(tapan[k][k] > 0.02 for k in range(8)):
        import itertools
        mejor = min(itertools.permutations(range(8)),
                    key=lambda p_: sum(tapan[i][c] + (0.01 if i != c else 0.0) for c, i in enumerate(p_)))
        tiles = [tiles[i] for i in mejor]
    orden = [0, 5, 2, 7, 4, 1, 6, 3]
    dirs = [(0, -1), (0, 1), (-1, 0), (1, 0), (0, 1), (0, -1), (1, 0), (-1, 0)]
    mural = np.zeros((H, W, 3), np.float32)
    mural[:] = 0.02
    for k in range(8):
        L.pegar(mural, tiles[k], (k % cols) * TW + 4, (k // cols) * TH + 4)
    gris = cv2.GaussianBlur(mural, (0, 0), 14)
    fondo = (0.5 * gris + 0.5 * gris.mean(2, keepdims=True)) * 0.26 + 0.015
    f_ult = lead + 7 * hb

    def cuadro(f):
        img = fondo.copy()
        for j, k in enumerate(orden):
            g = f - (lead + j * hb - 5)
            if g <= 0:
                continue
            e = eo(g / 5.0)
            dx, dy = dirs[j]
            L.pegar(img, tiles[k], (k % cols) * TW + 4 + dx * (1 - e) * 760, (k // cols) * TH + 4 + dy * (1 - e) * 760,
                    # (20-dic, VISTO: al encajar, cada foto brillaba 1,9 veces —las claras, dos cuadros en blanco—) 1,5
                    1 + (0.5 * math.exp(-max(0.0, g - 5) / 1.5) if g >= 4 else 0.0))
        u = c01((f - f_ult - 4) / (N - f_ult - 4))
        return L.afin(img, W / 2, H / 2, 1.0 + 0.05 * u + 0.5 * ei(u), 0, reflejo=True) + 0.6 * u ** 4

    return dict(N=N, cuadro=cuadro, S=10, obt=0.6)


def _muro(L, fotos):
    np = L.np
    paso, N = 20.0, 80
    CW, PH, GAP = 420, 600, 20
    LOOP = 4 * (PH + GAP)
    fs = [L.cubrir(f, CW - GAP, PH, ay=0.3) for f in fotos]
    cols = []
    for sq in ([0, 4, 1, 5], [2, 6, 3, 7], [5, 0, 7, 2], [1, 3, 4, 6], [6, 2, 0, 5]):
        c = np.zeros((LOOP, CW, 3), np.float32)
        c[:] = 0.02
        for m_, k in enumerate(sq):
            c[GAP // 2 + m_ * (PH + GAP):GAP // 2 + m_ * (PH + GAP) + PH, GAP // 2:CW - GAP // 2] = fs[k]
        cols.append(c)
    AR = np.arange(1400)

    def cuadro(f):
        saltos = sum(eio3((f - k * paso) / 8.0) for k in range(4))
        muro = np.empty((1400, 5 * CW, 3), np.float32)
        for j in range(5):
            off = (1 if j % 2 == 0 else -1) * (5.0 * f + (PH + GAP) * saltos) + j * 170
            muro[:, j * CW:(j + 1) * CW] = cols[j][(int(off) + AR) % LOOP]
        u = c01((f - 3 * paso - 4) / (paso - 4))
        img = L.afin(muro, W / 2, H / 2, 1.13 * (1 + 0.9 * ei(u)), -7 + 7 * ei(u), reflejo=True)
        return img * (0.84 + 0.2 * math.exp(-(f % paso) / 2.5)) + 0.55 * u ** 4

    return dict(N=N, cuadro=cuadro, S=10, obt=0.7)


def _luces(L):
    cv2, np = L.cv2, L.np
    ruta = os.path.join(rutas.RECURSOS, "overlays", "LUZ_CALIDA_H.mp4")
    fr = []
    if os.path.isfile(ruta):
        cap = cv2.VideoCapture(ruta)
        while len(fr) < 240:
            ok, im = cap.read()
            if not ok:
                break
            fr.append(cv2.resize(im, (480, 270), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0)
        cap.release()
    return fr


def _luz(L, fotos):
    cv2, np = L.cv2, L.np
    paso, D, N = 10.0, 6.0, 80
    fs = []
    for f in fotos:
        im = L.cubrir(f, int(W * 1.2), int(H * 1.2), nitidez=0.35)
        fs.append(L.con_caras(1 - (1 - im) * (1 - 0.32 * cv2.GaussianBlur(im, (0, 0), 22)), im))   # un velo de luz
    luces = _luces(L)

    def foto(k, f):
        v = (f - (k * paso - D)) / (paso + 2 * D)
        s = (1.04 + 0.09 * v) if k % 2 == 0 else (1.13 - 0.09 * v)
        cx, cy = L.hacia(fs[k], s / 1.2)
        return L.afin(fs[k], cx + (40 - 80 * v) * (1 if k % 2 else -1), cy, s / 1.2, 0, reflejo=True)

    def cuadro(f):
        k = min(7, int(f / paso))
        img = foto(k, f)
        a = c01((f - ((k + 1) * paso - D / 2)) / D)
        if a > 0 and k < 7:
            img = img * (1 - eio(a)) + foto(k + 1, f) * eio(a)
        if luces:
            luz = cv2.resize(luces[int(f * 1.5) % len(luces)], (W, H), interpolation=cv2.INTER_LINEAR)
            img = 1 - (1 - np.clip(img, 0, 1)) * (1 - 0.85 * luz)
        return img * (1 + 0.05 * math.exp(-(f % paso) / 3.0)) + 0.6 * c01((f - (N - 7)) / 7.0) ** 3

    return dict(N=N, cuadro=cuadro, S=1, obt=0.0, grano=0.01, vin=0.3)


# (18-dic) «Fotos en 3D»: cuánto entra la cámara (lo cercano más que el fondo) y cuánto se corre de lado
P3D_MARGEN = 1.16                 # cada foto, así de más grande que el cuadro: aire para correrla sin bordes
P3D_ZOOM = (0.03, 0.11)           # cuánto se agranda en su tramo lo más lejano / lo más cercano
P3D_LADO = (0.020, 0.008)         # cuánto se corre lo más cercano (parte del ancho / del alto), de un lado al otro


def _disparidad_3d(L, fs):
    """(18-dic, «Fotos en 3D») [cercanía 0-1 por foto, del tamaño de la foto] con Depth Anything 3 (ia_local, solo esta PC); si no
    está o falla, una aproximación: las caras y lo de abajo, cerca; lo de arriba, lejos."""
    cv2, np = L.cv2, L.np
    prof = None
    try:
        import ia_local
        prof = ia_local.profundidad([(np.clip(f[:, :, ::-1], 0, 1) * 255).astype(np.uint8) for f in fs])
    except Exception:
        prof = None
    out = []
    for k, f in enumerate(fs):
        h, w = f.shape[:2]
        d = prof[k] if prof and k < len(prof) else None
        if d is not None and d.size:
            c = 1.0 / np.maximum(d.astype(np.float32), 1e-3)
            lo, hi = np.percentile(c, 2), np.percentile(c, 98)
            c = np.clip((c - lo) / max(1e-6, hi - lo), 0, 1)
            c = cv2.GaussianBlur(cv2.resize(c, (w, h), interpolation=cv2.INTER_CUBIC), (0, 0), max(2.0, w / 400.0))
        else:
            yy = np.linspace(0, 1, h, dtype=np.float32)[:, None] * np.ones((1, w), np.float32)
            c = 0.15 + 0.45 * yy
            par = L._focos.get(id(f))
            for (x0, y0, cw, ch) in (par[1] if par is not None and par[0]() is f else []):
                yy2, xx2 = np.ogrid[0:h, 0:w]
                c = np.maximum(c, 0.95 * np.exp(-(((xx2 - (x0 + cw / 2)) / (1.6 * cw)) ** 2
                                                  + ((yy2 - (y0 + ch)) / (2.6 * ch)) ** 2)).astype(np.float32))
        out.append(np.clip(c, 0, 1).astype(np.float32))
    return out


def _profundidad(L, fotos):
    """(18-dic) Fotos en 3D: cada foto con su profundidad (Depth Anything 3): la cámara entra hacia las
    caras y se corre un poco —de un lado en una foto, del otro en la siguiente— y lo cercano se agranda y se mueve más
    que el fondo; fundido corto entre fotos y la última se abre con un destello hacia el video."""
    cv2, np = L.cv2, L.np
    paso, D, N = 10.0, 3.0, 80
    FW, FH = int(W * P3D_MARGEN), int(H * P3D_MARGEN)
    fs = [L.cubrir(f, FW, FH, nitidez=0.35) for f in fotos]
    cerca = _disparidad_3d(L, fs)
    ox, oy = (FW - W) / 2.0, (FH - H) / 2.0
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    prep = []
    for k, f in enumerate(fs):
        cs = cerca[k][int(oy):int(oy) + H, int(ox):int(ox) + W]
        par = L._focos.get(id(f))
        caras = par[1] if par is not None and par[0]() is f else []
        if caras:                                # hacia las caras (su centro, en el cuadro)
            fx = sum(x0 + cw / 2.0 for x0, _y0, cw, _ch in caras) / len(caras) - ox
            fy = sum(y0 + ch / 2.0 for _x0, y0, _cw, ch in caras) / len(caras) - oy
            fx, fy = min(max(fx, 0.25 * W), 0.75 * W), min(max(fy, 0.25 * H), 0.75 * H)
        else:
            fx, fy = W / 2.0, H / 2.0
        prep.append((np.ascontiguousarray(cs), fx, fy, 1.0 if k % 2 == 0 else -1.0))

    def foto(k, f):
        cs, fx, fy, lado = prep[k]
        e = eio(c01((f - (k * paso - D)) / (paso + 2 * D)))
        z = 1.0 + e * (P3D_ZOOM[0] + (P3D_ZOOM[1] - P3D_ZOOM[0]) * cs)
        dx = lado * (2 * e - 1) * P3D_LADO[0] * W * cs
        dy = (1 - 2 * e) * P3D_LADO[1] * H * cs
        mx = fx + (xs - fx) / z + ox - dx
        my = fy + (ys - fy) / z + oy - dy
        return cv2.remap(fs[k], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    def cuadro(f):
        k = min(7, int(f / paso))
        img = foto(k, f)
        a = c01((f - ((k + 1) * paso - D / 2)) / D)
        if a > 0 and k < 7:
            img = img * (1 - eio(a)) + foto(k + 1, f) * eio(a)
        return img * (1 + 0.04 * math.exp(-(f % paso) / 3.0)) + 0.6 * c01((f - (N - 7)) / 7.0) ** 3

    return dict(N=N, cuadro=cuadro, S=2, obt=0.5, grano=0.01, vin=0.25)


def _glitch(L, fotos):
    np = L.np
    hb, N = 5.0, 40
    fs = [L.cubrir(f, int(W * 1.15), int(H * 1.15)) for f in fotos]

    def glitch(img, gl, semilla):
        if gl < 0.03:
            return img
        r = np.random.default_rng(semilla)
        d = int(46 * gl)
        out = img.copy()
        if d:
            out[..., 0] = np.roll(img[..., 0], -d, axis=1)
            out[..., 2] = np.roll(img[..., 2], d, axis=1)
        for _ in range(7):
            y, h = int(r.integers(0, H - 20)), int(r.integers(14, 150))
            out[y:y + h] = np.roll(out[y:y + h], int(r.integers(-200, 200) * gl), axis=1)
        out[::3] *= 1 - 0.25 * gl
        return out + 0.22 * gl

    def cuadro(f):
        i = min(7, int(f / hb))
        g = f - i * hb
        s = (1 / 1.15) * (1.16 - 0.10 * eo(g / 2.5) + 0.005 * g)
        cx, cy = L.hacia(fs[i], s)
        img = L.afin(fs[i], cx + 9 * math.sin(f * 2.1 + i), cy + 7 * math.cos(f * 1.7 + 2 * i), s, 0, reflejo=True)
        tinte = np.array([1.10, 0.95, 1.06] if i % 2 else [0.97, 1.02, 1.10], np.float32)
        return glitch(img * tinte, math.exp(-g / 1.0), int(f * 7919)) + 0.5 * c01((f - (N - 3)) / 3.0) ** 2

    return dict(N=N, cuadro=cuadro, S=2, obt=0.5, grano=0.016)


def _giro(L, fotos):
    # (18-dic, la persona: «mejora todas las intros de las fotos»; VISTO cuadro a cuadro: de los 5 cuadros de cada foto,
    # 3,6 eran el remolino —la foto quieta se veía 1,4 cuadros— y con el obturador a 0,9 todo quedaba embarrado) el
    # remolino dura 2,4 cuadros: cada foto se ve el doble de quieta; la estela, 0,65
    hb, T, N = 5.0, 2.4, 40
    fs = [L.cubrir(f, int(W * 1.25), int(H * 1.25)) for f in fotos]

    def toma(i, f):
        g = f - i * hb
        s = (1 / 1.25) * (1.05 + 0.004 * g)
        return L.afin(fs[i], *L.hacia(fs[i], s), s=s, ang=0.2 * g, reflejo=True)

    def cuadro(f):
        i = min(7, int(f / hb))
        g = f - i * hb
        fin = 0.6 * c01((f - (N - 3)) / 3.0) ** 2
        if i == 0 or g >= T:
            img = toma(i, f)
            if fin:                                  # el último giro saca la foto hacia el video
                e = eio((f - (N - 3)) / 3.0)
                img = L.afin(img, W / 2, H / 2, 1 + 0.5 * e, 30 * e, reflejo=True)
            return img + fin
        e = eio(g / T)
        sale = L.afin(toma(i - 1, f), W / 2, H / 2, 1 + 0.75 * e, 46 * e, reflejo=True)
        entra = L.afin(toma(i, f), W / 2, H / 2, 1 + 0.75 * (1 - e), -46 * (1 - e), reflejo=True)
        a = eio((g / T - 0.3) / 0.4)
        return sale * (1 - a) + entra * a + fin

    return dict(N=N, cuadro=cuadro, S=14, obt=0.65)


def _abanico(L, fotos):
    cv2, np = L.cv2, L.np
    hb, N = 8.0, 80
    # (20-dic, VISTO en la hoja: el abanico iba bajo —PY 1770, cartas de 400x600—, las cartas de los lados salían
    # cortadas por abajo, el título caía ENCIMA de las fotos y el tercio de arriba quedaba vacío) el arco sube y las
    # cartas bajan un 10 %: caben enteras y su borde de abajo (arco de radio R - 282) queda sobre el título (705)
    # (20-dic, 2.ª pasada, VISTO en el detalle: abierto del todo, las cartas de las puntas se salían del cuadro —74 px
    # por lado en apaisado y 113 en 9:16, con la esquina cortada—) el abanico se cierra un poco y CABE entero (42 px de
    # margen en apaisado; en 9:16, cartas un 5 % menores); como cada carta enseña solo su parte izquierda (la tapa la
    # siguiente), la cara se recorta hacia ahí (lado) y la última, que se ve entera, centrada
    PASO_A, PX, PY, R = 8.8, 960.0, 1535.0, 1190.0
    tam, fondo_tam = (360, 540), (480, 270)
    VIS, ZF = 0.27, 1.0                              # dónde cae la cara en la carta (parte de su ancho): lo que se ve
    if W < H:                                        # (18-dic) en 9:16: el arco más cerrado, en medio y encima del título
        PASO_A, PX, PY, R = 6.2, 540.0, 1400.0, 600.0
        tam, fondo_tam = (400, 600), (270, 480)
        VIS, ZF = 0.5, 1.7                           # (ahí cada carta enseña una tira: la cara, centrada)
    PX, PY, R, tam = PX * K, PY * K, R * K, (tam[0] * K, tam[1] * K)

    def lado(fo, k):
        par = L._caras.get(id(fo))
        if k == 7 or par is None or par[0]() is not fo:
            return 0.5
        ih, iw = fo.shape[:2]
        fw = tam[0] / (iw * max(tam[0] / float(iw), tam[1] / float(ih)))
        if fw >= 0.999:
            return 0.5
        c = max(par[1], key=lambda q: q[3])
        return c01((c[0] + c[2] / 2.0 - VIS * fw) / (1.0 - fw))
    cards, fondos = [], []
    for k_, f in enumerate(fotos):
        c = L.tarjeta(L.cubrir(f, tam[0], tam[1], ax=lado(f, k_), ay=0.3), borde=12 * K, margen=6 * K)
        # tarjeta y sombra en UNA capa (la sombra corrida abajo a la derecha): la mitad de trabajo por cuadro
        sm, q = L.sombra(c, 14 * K, 0.45, 40 * K), 40 * K
        sm = cv2.warpAffine(sm, np.float32([[1, 0, 10 * K], [0, 1, 16 * K]]), (sm.shape[1], sm.shape[0]))
        sm[q:-q, q:-q] = c + sm[q:-q, q:-q] * (1 - c[..., 3:4])
        cards.append(sm)
        b = cv2.GaussianBlur(L.cubrir(f, fondo_tam[0], fondo_tam[1], nitidez=0), (0, 0), 16)
        fondos.append(cv2.resize(b, (W // K, H // K), interpolation=cv2.INTER_CUBIC) * 0.42 + 0.02)
    f_cierre = 7 * hb + 9

    quietas = {}                                     # el abanico ya abierto y quieto (2 de cada 8 cuadros): se guarda

    def cuadro(f):
        n = min(8, int(f / hb) + 1)
        e = eo((f - (n - 1) * hb) / 6.0)
        quieta = e >= 1.0 and f <= f_cierre
        if quieta and n in quietas:
            return quietas[n]
        m = (n - 2) + e if n > 1 else 0.0
        img = fondos[n - 1].copy() if n == 1 else fondos[n - 2] * (1 - e) + fondos[n - 1] * e
        if K > 1:                                    # (el fondo va muy desenfocado: se guarda a 1920, que son 100 MB menos por foto)
            img = cv2.resize(img, (W, H), interpolation=cv2.INTER_LINEAR)
        c = eio((f - f_cierre) / (N - f_cierre))
        for k in range(n):
            A = (k - m / 2.0) * PASO_A
            a, esc = 1.0, 1.0
            if k == n - 1 and n > 1:
                A += 38 * (1 - e)
                a, esc = min(1.0, e * 2.5), 1 + 0.12 * (1 - e)
            elif n == 1:
                a, esc = min(1.0, e * 2.5), 1 + 0.25 * (1 - e)
            A *= (1 - c)
            x, y = PX + R * math.sin(math.radians(A)), PY - R * math.cos(math.radians(A))
            L.capa(img, cards[k], x, y, esc, -A, a)
        if quieta:
            quietas[n] = img
        if c > 0:
            # (20-dic) en 9:16 el mazo cerrado acababa como una carta de 840 px en medio del cuadro: ahí se acerca
            # hasta llenar el ancho (ZF 1,7); en apaisado ya llenaba el alto
            img = L.afin(img, W / 2, H / 2 + (H / 2 - (PY - R)) * (0.9 + ZF) * ei(c), 1 + ZF * ei(c), 0,
                         reflejo=True) + 0.6 * c ** 4
        return img

    return dict(N=N, cuadro=cuadro, S=8, obt=0.5)


def _bokeh(L):
    cv2, np = L.cv2, L.np
    g = np.linspace(0, 1, 1296, dtype=np.float32)[:, None]
    im = np.ones((1296, 2304, 3), np.float32) * np.array([0.16, 0.085, 0.07], np.float32)
    im *= (1.25 - 0.8 * g)[..., None]
    capa = np.zeros_like(im)
    r = np.random.default_rng(3)
    for _ in range(70):
        col = (0.35, 0.62, 1.0) if r.random() < 0.7 else (0.75, 0.55, 1.0)
        a = float(r.uniform(0.10, 0.34))
        cv2.circle(capa, (int(r.integers(0, 2304)), int(r.integers(0, 1296))), int(r.integers(10, 58)),
                   tuple(c * a for c in col), -1, cv2.LINE_8)
    return np.clip(im + cv2.GaussianBlur(capa, (0, 0), 5), 0, 1)


def _vuelo(L, fotos):
    paso, N, F = 10.0, 80, 1.0          # (18-dic) F 0,9 → 1,0: cada foto llega un 11 % más grande (casi la mitad del ancho)
    cards = [L.tarjeta(L.cubrir(f, 900, 600, ay=0.35), borde=8) for f in fotos]
    # (20-dic, VISTO en la hoja: la última foto se quedaba en el centro y su borde de abajo cruzaba el título mientras
    # se leía) el punto hacia el que vuelan sube: la última queda ENTERA sobre el título hasta que este se va
    # (20-dic, 2.ª pasada, VISTO en el detalle —hacer_intros_fotos.py --detalle—: la foto de cada parada, a 1,11 de su
    # tamaño, salía CORTADA por el borde del cuadro —70 px de lado y 94 por arriba—, y en 9:16 las que llegaban de
    # abajo se paraban ENCIMA del título) cada foto se para a su tamaño (camara: sin el 0,1 de más) y ENTERA: en
    # apaisado de 40 a 956 px (la que sigue asoma al otro lado, de 962 en adelante) y todas sobre el título; en 9:16
    # arriba o en medio, nunca más abajo del punto de fuga (la última ahí: es la que llena la pantalla)
    offs = [(-462, -14), (462, 12), (-462, 10), (462, -14), (-462, 6), (462, -10), (-462, 0), (0, 0)]
    cy = H / 2 - 190
    if W < H:                                       # (18-dic) en 9:16: tarjetas verticales
        cards = [L.tarjeta(L.cubrir(f, 640, 860, ay=0.35), borde=8) for f in fotos]
        offs = [(-150, -330), (150, -40), (150, -300), (-150, 0), (60, -330), (-150, -60), (-80, -250), (0, 0)]
        cy = H / 2 - 130
    fondo = _bokeh(L)

    def camara(f):
        b = min(7, int(f / paso))
        u = (f - b * paso) / paso
        if b < 7:
            return b + 0.4 * u + 0.6 * eio3(u)
        # (20-dic) el acercamiento final iba como 1/(0,9 - 0,5 u³): casi todo en los 2 últimos cuadros (el borde de la
        # tarjeta corría 260 px en un cuadro y la estela se veía como 10 marcos sueltos). Ahora la foto crece pareja
        # y acelerando, de 1 a 2,5 veces: la misma llegada, con estela continua
        return 8.0 - F / (1.0 + 1.5 * u * u)

    def cuadro(f):
        zc = camara(f)
        img = L.afin(fondo, W / 2, H / 2, (1 / 1.2) * (1.02 + 0.16 * f / N), 2.0 * f / N, reflejo=True)
        for k in range(7, -1, -1):
            d = (k + 1) - zc
            if d <= 0.12:
                continue
            s = F / d
            if s < 0.12 or s > 6:
                continue
            # (20-dic, VISTO: la que pasaba junto a la cámara seguía hasta 3,7 veces su tamaño —un velo gris a toda
            # pantalla, con la foto en cuadritos y el título debajo—) se va antes: ya no queda nada a 2,35
            a = eio((s - 0.13) / 0.2) * (1 - eio((s - 1.45) / 0.9) if k < 7 else 1.0)
            if a <= 0.01:
                continue
            ox, oy = offs[k]
            # (20-dic) la última, al acercarse, baja al centro del cuadro: el último cuadro es la foto centrada y a
            # toda pantalla (en 9:16 quedaba una franja del fondo abajo); el título ya se fue cuando lo cruza
            yk = cy + (H / 2 - cy) * eio((f - 7 * paso) / paso) if k == 7 else cy
            L.capa(img, cards[k], W / 2 + ox * s, yk + oy * s, s, (3 if k % 2 else -3) * (1 - min(1.0, s)), a,
                   luz=0.30 + 0.70 * eio((s - 0.2) / 0.7))
        return img + 0.55 * c01((f - 7 * paso) / paso) ** 4

    return dict(N=N, cuadro=cuadro, S=10, obt=0.6, vin=0.3)


def _de_siempre(clave):
    """(11-dic, la persona: «la intro que escoja reemplaza la intro de las plantillas horizontales») Las 7 intros de
    Ajustes (BASE: Zoom, Destello, B/N…) como clip, para las plantillas horizontales (Horizontal 1 y 2): en los
    videos del programa las hace build_trailers con Fusion (zoom_rapido, _intro_comp); aquí, lo mismo dibujado. Cada
    foto ocupa su hueco entero (sin _ESPERA): la primera, la larga del título, se mueve despacio todo su hueco."""
    cor = list(_CORTES[clave])
    ini = [sum(cor[:k]) for k in range(9)]

    def hacer(L, fotos):
        cv2, np = L.cv2, L.np
        fs = [L.cubrir(f, W, H, nitidez=0.45) for f in fotos]
        if clave == "byn":
            fs = [L.con_caras(np.repeat(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)[..., None], 3, axis=2) * 1.06 - 0.03, f)
                  for f in fs]
        if clave == "destello":
            yy, xx = np.mgrid[0:H // 6, 0:W // 6].astype(np.float32)
            diag = xx / (W // 6) + 0.35 * yy / (H // 6)         # la luz que cruza, en diagonal (en chico: es suave)
            oro = np.array([0.55, 0.82, 1.0], np.float32)       # BGR: dorado cálido
        N = float(sum(cor))

        def donde(f):
            i = min(7, max(0, int(np.searchsorted(ini, f, side="right") - 1)))
            g = f - ini[i]
            return i, g, c01(g / float(cor[i]))

        def cuadro(f):
            i, g, u = donde(f)
            if clave == "zoom":                                  # se aleja parejo hasta su tamaño (zoom_rapido)
                s = 1 + min(0.315, 0.045 * cor[i]) * (1 - u)
                img = L.afin(fs[i], *L.hacia(fs[i], s), s=s)
            elif clave == "destello":                            # se aleja suave de 1,09 y un destello en cada corte
                s = 1.0 + 0.09 * (1 - eo(u))
                img = L.afin(fs[i], *L.hacia(fs[i], s), s=s)
                img = img + oro * (0.55 * math.exp(-g / 1.6))
                p = -0.35 + 1.75 * f / N
                luz = cv2.resize(0.30 * np.exp(-((diag - p) ** 2) / 0.012), (W, H), interpolation=cv2.INTER_LINEAR)
                img = 1 - (1 - np.clip(img, 0, 1)) * (1 - luz[..., None] * oro)
            elif clave == "byn":                                 # blanco y negro con golpe de zoom
                s = 1.0 + 0.10 * (1 - eo(g / 2.5))
                img = L.afin(fs[i], *L.hacia(fs[i], s), s=s)
                img = img + 0.22 * math.exp(-g / 1.0)
            else:                                                # rampa, acelera, frena, latido: empuje y latido
                fuerza = {"acelera": 0.03 + 0.01 * i, "frena": 0.10 - 0.01 * i}.get(clave, 0.06)
                s = 1.0 + fuerza * eio(u)
                img = L.afin(fs[i], *L.hacia(fs[i], s), s=s)
                late = (0.26 if i % 2 == 0 else 0.10) if clave == "latido" else 0.16
                img = img * (1 + late * math.exp(-g / 1.2))
            return img + 0.45 * c01((f - (N - 4)) / 4.0) ** 2       # se aclara hacia el destello de entrada

        out = dict(N=N, cuadro=cuadro, S=4 if clave == "zoom" else 2, obt=0.5,
                   grano=0.03 if clave == "byn" else 0.008, vin=0.25)
        return out
    return hacer


# Las de Ajustes (build_trailers.INTROS: el ritmo natural de sus 8 fotos, en cuadros a 24 c/s). NO entran en ORDEN ni
# en es(): «Ver más» y build_trailers siguen solo con las de composición; es_base() las deja en las plantillas.
BASE = {"zoom": ("Zoom", [7, 6, 5, 5, 5, 4, 4, 4]), "destello": ("Destello", [7, 6, 5, 5, 5, 4, 4, 4]),
        "byn": ("B/N a color", [9, 7, 6, 5, 4, 4, 3, 2]), "rampa": ("Rampa", [5] * 8),
        "acelera": ("Acelera", [9, 7, 6, 5, 4, 4, 3, 2]), "frena": ("Frena", [2, 3, 4, 4, 5, 6, 7, 9]),
        "latido": ("Latido", [7, 3, 7, 3, 7, 3, 7, 3])}
for _c, (_n, _r) in BASE.items():
    _CORTES[_c] = list(_r)
    _INICIOS[_c] = [sum(_r[:k]) for k in range(8)]
    ESTILOS.setdefault(_c, {"nombre": _n, "cuadros": sum(_r), "corto": _n, "texto": "", "base": True})

_HACER = {"rafaga": _rafaga, "polaroids": _polaroids, "tira": _tira, "mosaico": _mosaico, "muro": _muro, "luz": _luz,
          "glitch": _glitch, "giro": _giro, "abanico": _abanico, "vuelo": _vuelo, "profundidad": _profundidad}
_HACER.update({c: _de_siempre(c) for c in BASE})


# ------------------------------------------------------------------ los sonidos de cada una
def _sonidos(clave):
    """[(sonido del banco, cuadro de la animación, dB, «pico»|«inicio» = qué parte cae en ese cuadro, tope en s)]."""
    N = ESTILOS[clave]["cuadros"]
    P, I = "pico", "inicio"
    if clave in BASE:
        # (11-dic) las de Ajustes en una plantilla: un toque en cada corte (que cae en el golpe de SU hueco) y el
        # impacto al entrar el video. La Zoom, con su riser de siempre (XV_RAMPA_ZOOM: el riser con licencia y el
        # impacto); las XV_RAMPA* no, porque traen los latidos de SU ritmo y en la plantilla manda el de la canción.
        # XV_PASO y XV_GOLPE son del programa (recursos/sfx): suenan aunque falte la biblioteca
        ini = _INICIOS[clave]
        hay = banco()
        if clave == "zoom":
            s = [("Pro Small whoosh 2", ini[k], -18, P, 0.5) for k in range(1, 8)]
            if "XV_RAMPA_ZOOM" in hay:
                return s + [("XV_RAMPA_ZOOM", N, -4, P, None)]
            return s + [("Pro Riser Short 02", N, -11, P, None), ("XV_GOLPE", N, -6, I, None)]
        if clave == "destello":
            s = [("XV_BRILLO", ini[k], -15, I, 0.8) for k in range(8)]
            return s + [("Light Up", N, -12, P, None), ("XV_GOLPE", N, -7, I, None)]
        if clave == "byn":
            s = [("Electronic Shutter", ini[k], -14, I, 0.5) for k in range(8)]
            s += [("XV_PASO", ini[k], -16, I, 0.5) for k in range(8)] if "Electronic Shutter" not in hay else []
            return s + [("Reverse Wind Riser", N, -10, P, None), ("XV_GOLPE", N, -6, I, None)]
        s = [("XV_PASO", ini[k], -13 if (clave != "latido" or k % 2 == 0) else -18, I, 0.5) for k in range(8)]
        return s + [("Pro Riser Short 02", N, -12, P, None), ("XV_GOLPE", N, -6, I, None)]
    if clave == "rafaga":
        ini, clics = [0, 9, 16, 22, 27, 31, 35, 38], ["CAMARA (16)", "CAMARA (17)", "CAMARA (13)", "CAMARA (20)"]
        s = [(clics[i % 4], ini[i], -9, P, None) for i in range(8)]
        return s + [("Pro Riser Short 02", N, -11, P, None), ("Rumble Shutter Flash", N, -5, P, None),
                    ("Bass Hit 1", N, -6, I, None)]
    if clave == "polaroids":
        s = []
        for k in range(8):
            # (12-dic) el golpe en la mesa a 4 (la caída va suavizada: a 4 ya está quieta; a 6, estirada en una
            # plantilla, sonaba ~0,25 s tarde)
            s.append(("Pro Cloth whoosh" if k % 2 == 0 else "Pro Cloth whoosh 2", 4 + k * 9.0 - 1, -12, P, None))
            s.append(("Pro Wooden Table Impact", 4 + k * 9.0, -15, I, None))
        return s + [("Pro Whoosh Slow 02", N, -12, P, None), ("XV_BRILLO", N, -9, I, None),
                    ("Pro Hit Drum Reverb 01", N, -9, I, None)]
    if clave == "tira":
        s = [("Machine Swipe", 0, -14, I, 1.2)]
        for k in range(8):
            s.append(("Pro Hits Pieces - Rejected Click", k * 5.0, -11, I, None))
            if k < 7:
                s.append(("Pro Small whoosh 2", (k + 0.5) * 5.0, -15, P, None))
        return s + [("Reverse Wind Riser", N, -10, P, None), ("Electronic Shutter", N, -9, P, None),
                    ("Pro Grand Hit A", N, -6, I, None)]
    if clave == "mosaico":
        s = []
        for j in range(8):
            s.append(("Pro Punch whoosh" if j % 2 == 0 else "Pro Small whoosh 2", 5 + j * 7.5 - 1, -11, P, None))
            s.append(("Pro Rock Impact Slam Medium", 5 + j * 7.5, -15, I, None))
        # (11-dic) el Bass Hit por su pico: alineado por el inicio pegaba 0,18 s después de entrar el video
        return s + [("Pro Riser 2", N, -11, P, None), ("Whoosh 5", N, -9, P, None), ("Bass Hit 9", N, -5, P, None)]
    if clave == "muro":
        s = [("Whoosh 8" if k % 2 == 0 else "Swipe", k * 20.0 + 2, -12, P, 0.9) for k in range(4)]
        return s + [("Riser 5", N, -9, P, None), ("Zoom", N, -9, P, None), ("Hit 3", N, -5, I, None)]
    if clave == "luz":
        s = [("XV_BRILLO", 0, -10, I, None), ("XV_BRILLO", 40, -11, I, None)]
        s += [("Pro Space whoosh", k * 10.0, -13, P, None) for k in (2, 4, 6)]
        return s + [("Light Up", N, -12, P, None), ("Pro Whoosh Slow 02", N, -15, P, None),
                    ("Pro Hit Drum Reverb 01", N, -11, I, None)]
    if clave == "glitch":
        s = []
        for i in range(8):
            s.append(("Pro Hits Pieces - Rejected Click", i * 5.0, -9, I, None))
            s.append(("Pro Hit whoosh", i * 5.0, -12, I, None))
        return s + [("Data Transmission Whoosh", N * 0.5, -14, P, None), ("Low End Digital Glitch", N, -9, P, None),
                    ("Bass Drop Transition", N, -5, P, None), ("Slam 7", N, -8, I, None)]
    if clave == "giro":
        ws = ["Whoosh 5", "Whoosh 7", "Pro Woosh Effect 24"]
        s = [(ws[i % 3], i * 5.0 + 1.8, -12, P, None) for i in range(1, 8)]
        return s + [("Pro Riser 2", N, -10, P, None), ("Spinning Blade Swoosh", N, -10, P, None),
                    ("Hit 10", N, -5, I, None)]
    if clave == "abanico":
        ws = ["Swipe", "Blade Swipe Low Whoosh", "Fast Swipe Right"]
        s = [(ws[k % 3], k * 8.0, -14, I, 0.6) for k in range(8)]
        return s + [("Pro Ramp Reverse 01", N, -10, P, None), ("XV_BRILLO", N, -9, I, None),
                    ("Pro Hit Impact Slam 01", N, -7, I, None)]
    if clave == "profundidad":                   # (18-dic, Fotos en 3D) un aire suave al pasar de una foto a otra
        ws = ["Pro Space whoosh", "Pro Whoosh Slow 02", "Whoosh 4"]
        s = [(ws[k % 3], k * 10.0 + 9.0, -15, P, 0.8) for k in range(7)]
        return s + [("Riser 8", N, -10, P, None), ("XV_BRILLO", N, -9, I, None), ("Hit 5", N, -6, I, None)]
    ws = ["Whoosh 4", "Pro Whoosh Flashback 04", "Pro SFX Whoosh Ghostly Growl 02", "Whoosh 7"]      # vuelo
    s = [(ws[k % 4], k * 10.0 + 5.5, -13, P, 0.8) for k in range(7)]
    return s + [("Riser 8", N, -10, P, None), ("Pro Woosh Effect 24", N, -9, P, None), ("Hit 5", N, -5, I, None)]


# ------------------------------------------------------------------ video
def _ffmpeg_video(salida, fps):
    """ffmpeg que recibe cuadros BGR por la tubería y escribe un MP4 H.264 en Rec.709 (lo que DaVinci espera).
    (11-dic, la persona: «las intros de las fotos no se están aplicando a las plantillas horizontales») stdout y stderr
    PROPIOS, nunca heredados: en el .exe, mediapipe (gestos.py) deja inservible el stderr del proceso del armado y el
    Popen fallaba con «[WinError 50] Solicitud no compatible» (VISTO 10-dic: la intro elegida no salía ni en los
    horizontales de build_trailers ni en las plantillas). Lo que diga ffmpeg queda en ff.errores para el aviso."""
    import tempfile
    errores = tempfile.TemporaryFile()
    # (17-dic, mejora 2325) «faster» en vez de «fast»: MEDIDO con los mismos cuadros (Zoom y Tira de 328 cuadros, CRF 13)
    # 10,6 -> 6,7 s y 14,5 -> 10,0 s, PSNR 47,8 -> 47,3 y 46,8 -> 46,1 dB (SSIM 0,992 -> 0,991): invisible, y el clip
    # aún pasa por el render de DaVinci. Con las intros ya hechas en hilos, ffmpeg era casi la mitad de lo que tardan.
    # «veryfast» perdía 1,5-2,3 dB (el grano de la Tira): no.
    preset = "faster" if _mejora_2325() else "fast"
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (W, H),
         "-r", str(fps), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
         "-c:v", "libx264", "-preset", preset, "-crf", "13", "-threads", "6", "-colorspace", "bt709",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", "-an", salida],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errores, creationflags=rutas.SIN_VENTANA)
    ff.errores = errores
    return ff


def _dijo_ffmpeg(ff):
    """Lo último que escribió ffmpeg en su stderr (una línea, para el aviso) y cierra el archivo."""
    try:
        ff.errores.seek(0)
        t = ff.errores.read().decode("utf-8", "replace").strip().splitlines()
        return t[-1][:200] if t else ""
    except Exception:
        return ""
    finally:
        try:
            ff.errores.close()
        except Exception:
            pass


def _fotos8(L, rutas_fotos):
    fs = []
    for r in rutas_fotos:
        try:
            fs.append(L.leer(r))
        except Exception:
            pass
    if not fs:
        raise ValueError("ninguna foto de la intro se pudo leer")
    return [fs[i % len(fs)] for i in range(8)]     # con menos de 8, se repiten en orden


# ------------------------------------------------------------------ el caption de apertura
# (9-dic, la persona: «te faltó los captions en las intros para abrir el video») El nombre (o «Mis XV años» / «Nuestra
# boda») y su línea de abajo van DENTRO del clip, en el tercio inferior (las caras quedan libres), con sombra pegada a
# las letras; entran cuando la intro ya arrancó y se van antes del destello. TRAILER_INTRO_TEXTO=0 lo quita.
TEXTO = os.environ.get("TRAILER_INTRO_TEXTO", "1") != "0"
TEXTO_VERSION = 4                      # al cambiar el diseño del caption, sube: rehace los clips con texto (4: el velo, 2372)
_LETRA_TEXTO = {"glitch": "LEMONMILK-Bold.otf", "rafaga": "LEMONMILK-Bold.otf"}   # las demás: la script de los títulos
_TINTA_TEXTO = {"tira": (0.80, 0.90, 0.97)}                                        # BGR: crema sobre el sepia
_ALTO_TEXTO = {"tira": 0.640}          # centro del título (fracción del alto): en la tira, dentro del fotograma
TEXTO_SALE = 0.93                      # parte del clip donde ya no queda letra (el acercamiento final va limpio)
# (18-dic, mejora 2372; la persona: «que los textos se lean bien»; VISTO en la hoja de las 10: la script blanca y fina
# casi no se leía sobre las fotos claras de Luz suave y Giro, el sepia borroso de Película y el mural de Mosaico) detrás
# del título, un VELO oscuro ancho y suave (el alfa de las letras desenfocado VELO_SIGMA px: no se ve como caja) que
# oscurece VELO_BASE y hasta VELO_BASE + VELO_CLARO cuanto más claro está el fondo detrás
VELO_SIGMA = 70.0
VELO_BASE = 0.20
VELO_CLARO = 0.32


def texto_apertura(nombre, sub="", frase_perfil="", anio=""):
    """(título, línea de abajo) del caption de la intro, o None si no hay título. La línea: la que venga, si no la
    frase del tipo de evento, si no el año; nunca la que repite el título («Mis XV años» + «MIS XV AÑOS»)."""
    def junto(s):
        return "".join(ch for ch in str(s or "").upper() if ch.isalnum())
    import letra_cabe as letra
    nombre = letra.como_se_escribe(" ".join(str(nombre or "").split()), "Great Vibes", nombre=True)
    if not nombre:
        return None
    for cand in (sub, frase_perfil, anio):
        cand = " ".join(str(cand or "").split())
        if cand and junto(cand) != junto(nombre):
            return (nombre, cand)
    return (nombre, "")


def tiempos_texto(n, fps):
    """(entra, dura la entrada, dura la salida, ya no queda) del caption, en cuadros de un clip de n: con la intro de
    40 cuadros se lee entero 0,75 s; sale antes del acercamiento final (TEXTO_SALE): el destello entra sin letras."""
    return 0.10 * n, min(max(0.24 * n, 7.0), 0.75 * fps), min(max(0.12 * n, 4.0), 0.4 * fps), TEXTO_SALE * n


class _Texto:
    """Las dos líneas ya dibujadas (alfa y sombra de cada una, solo la franja de abajo) y poner(img, j)."""

    def __init__(self, L, clave, texto, n, fps):
        from PIL import Image, ImageDraw, ImageFont
        cv2, np = L.cv2, L.np
        self.cv2, self.np = cv2, np
        titulo, sub = [" ".join(str(x or "").split()) for x in texto[:2]]
        dir_f = os.path.join(rutas.RECURSOS, "fuentes")
        self.bloque = clave in _LETRA_TEXTO
        self.parte = clave == "glitch"
        if self.bloque:
            titulo = titulo.upper()
            tam = 104 if len(titulo) <= 12 else 84 if len(titulo) <= 22 else 64
        else:
            tam = 176 if len(titulo) <= 12 else 140 if len(titulo) <= 22 else 108
        letra = rutas.archivo_de_letra(_LETRA_TEXTO.get(clave, "GreatVibes-Regular.ttf"))
        if os.path.basename(letra).startswith("Outfit"):     # (25-dic) la pareja de LEMON MILK es más baja: 0,709 cuerpos contra 0,787
            tam = round(tam * 1.11)
        tam *= K
        while True:                                  # que quepa en el 84 % del ancho
            f1 = ImageFont.truetype(letra, tam)
            x0, y0, x1, y1 = f1.getbbox(titulo)
            if x1 - x0 <= W * 0.84 or tam <= 40 * K:
                break
            tam = int(tam * 0.92)
        alto1 = y1 - y0
        hueco = (34 if self.bloque else 26) * K
        tam2, f2, anchos, aire = 38 * K, None, [], 0.0
        sub = sub.upper()
        if sub:
            while True:
                f2 = ImageFont.truetype(os.path.join(dir_f, "Montserrat-SemiBold.ttf"), tam2)
                aire = tam2 * 0.30
                anchos = [f2.getlength(ch) for ch in sub]
                if sum(anchos) + aire * (len(sub) - 1) <= W * 0.70 or tam2 <= 20 * K:
                    break
                tam2 -= 2 * K
        alto_b = alto1 + (hueco + tam2 if sub else 0)
        arriba = min(H * _ALTO_TEXTO.get(clave, 0.735) - alto1 / 2.0, H * 0.915 - alto_b)   # nada bajo el 91,5 %
        im1 = Image.new("L", (W, H), 0)
        ImageDraw.Draw(im1).text((W / 2.0 - (x0 + x1) / 2.0, arriba - y0), titulo, font=f1, fill=255)
        im2 = Image.new("L", (W, H), 0)
        cy2 = arriba + alto1 + hueco + tam2 / 2.0
        if sub:
            d2 = ImageDraw.Draw(im2)
            total = sum(anchos) + aire * (len(sub) - 1)
            x = W / 2.0 - total / 2.0
            for ch, an in zip(sub, anchos):
                d2.text((x, cy2), ch, font=f2, fill=255, anchor="lm")
                x += an + aire
            raya = 54 * K                            # una raya fina a cada lado de la línea de abajo
            for xa in (W / 2.0 - total / 2.0 - 26 * K - raya, W / 2.0 + total / 2.0 + 26 * K):
                d2.rectangle([xa, cy2 - 1.5 * K + 0.5, xa + raya, cy2 + 1.5 * K - 0.5], fill=215)
            self.medio2 = total / 2.0 + 26 * K + raya
        else:
            self.medio2 = 0.0
        self.izq1, self.ancho1 = W / 2.0 - (x1 - x0) / 2.0, float(x1 - x0)
        self.xs = np.arange(W, dtype=np.float32)
        a1 = np.asarray(im1, np.float32) / 255.0
        a2 = np.asarray(im2, np.float32) / 255.0
        filas = np.where((a1 + a2).max(axis=1) > 0)[0]
        velo_si = _mejora_2372()
        self.y0 = max(0, int(filas[0]) - (int(3.2 * VELO_SIGMA * K) if velo_si else 110 * K))   # solo esta franja se toca
        self.cx, self.cy1, self.cy2 = W / 2.0, arriba + alto1 / 2.0 - self.y0, cy2 - self.y0

        def sombra(al):
            s = cv2.GaussianBlur(al, (0, 0), 26 * K) * 1.7 * 0.55 + cv2.GaussianBlur(al, (0, 0), 6 * K) * 0.45
            return np.clip(s, 0, 0.82)
        self.a1, self.a2 = a1[self.y0:].copy(), a2[self.y0:].copy()
        self.s1, self.s2 = sombra(a1)[self.y0:].copy(), sombra(a2)[self.y0:].copy()
        if velo_si:                                  # (mejora 2372) el velo: las letras muy desenfocadas, hasta 1
            ve = cv2.GaussianBlur(np.clip(a1 + a2, 0, 1), (0, 0), VELO_SIGMA * K)[self.y0:]
            self.velo = np.clip(ve / max(1e-6, float(ve.max())), 0, 1) ** 0.8
            self.velo[self.velo < 0.01] = 0.0
        else:
            self.velo = np.zeros_like(self.s1)
        # (17-dic, mejora 2325) solo las columnas donde hay letras o sombra, con aire para lo que crecen (la de golpe
        # cae de 1,22 veces) y se corren (glitch, 16 px): MEDIDO, las letras eran 51 ms de cada cuadro sobre los
        # 1920 px de ancho aunque el nombre ocupe la mitad. Fuera de esas columnas no cambiaba nada.
        self.xa, self.xb = 0, W
        if _mejora_2325():
            cols = np.where((self.a1 + self.a2 + self.s1 + self.s2 + self.velo).max(axis=0) > 0)[0]
            if len(cols):
                lejos = max(self.cx - cols[0], cols[-1] + 1 - self.cx)
                aire = int(math.ceil(0.25 * lejos)) + 40 * K
                self.xa, self.xb = max(0, int(cols[0]) - aire), min(W, int(cols[-1]) + 1 + aire)
                self.a1, self.a2, self.s1, self.s2, self.velo = (np.ascontiguousarray(c[:, self.xa:self.xb])
                                                                 for c in (self.a1, self.a2, self.s1, self.s2, self.velo))
                self.xs = self.xs[self.xa:self.xb].copy()
        self.cxl = self.cx - self.xa                 # el centro, en las columnas que se tocan
        self.tinta = np.array(_TINTA_TEXTO.get(clave, (1.0, 1.0, 1.0)), np.float32)
        self.peso = np.clip(self.s1 + self.s2, 0, 1)          # dónde mirar lo claro que está el fondo
        self.peso_t = float(self.peso.sum()) or 1.0
        self.velo_t = float(self.velo.sum())
        self.n = int(n)
        self.j0, self.e, self.sale, self.fin = tiempos_texto(n, fps)
        self.fin_e = self.fin                        # hasta dónde dura su empuje lento
        if len(texto) > 2 and texto[2] == "cierre":  # (22-dic, mejora 2543) el clip de CIERRE de un tráiler: el nombre
            self.fin_e, self.fin = float(n), 1e9     # no sale: se queda hasta el último cuadro (se funde a negro con él)

    def _mover(self, capa, cy, escala, dy, dx=0.0):
        if abs(escala - 1) < 1e-4 and abs(dy) < 0.05 and abs(dx) < 0.05:
            return capa
        m = self.np.array([[escala, 0, (1 - escala) * self.cxl + dx], [0, escala, (1 - escala) * cy + dy]], self.np.float32)
        return self.cv2.warpAffine(capa, m, (capa.shape[1], capa.shape[0]), flags=self.cv2.INTER_LINEAR)

    def poner(self, img, j):
        np = self.np
        fuera = eio((self.fin - j) / self.sale)
        p1 = eo((j - self.j0) / self.e)
        p2 = eo((j - self.j0 - 0.45 * self.e) / self.e)
        if self.bloque:
            v1 = p1 * fuera
        else:                                        # la script se ESCRIBE: aparece pronto y la descubre un barrido
            v1 = eo((j - self.j0) / (0.45 * self.e)) * fuera
        v2 = p2 * fuera
        if v1 <= 0.003 and v2 <= 0.003:
            return img
        lento = 0.014 * c01((j - self.j0) / max(1.0, self.fin_e - self.j0))        # el empuje lento de los títulos
        sube = -7.0 * K * (1 - fuera)                # al irse, sube un poco
        if self.bloque:                              # las de golpe (ráfaga, glitch): cae de grande, sin subir
            e1, dy1 = 1 + 0.22 * (1 - p1) + lento, sube
        else:
            e1, dy1 = 1 + 0.03 * (1 - p1) + lento, 8.0 * K * (1 - p1) + sube
        a1 = self._mover(self.a1, self.cy1, e1, dy1)
        s1 = self._mover(self.s1, self.cy1, e1, dy1)
        a2 = self._mover(self.a2, self.cy2, 1 + lento, sube)
        s2 = self._mover(self.s2, self.cy2, 1 + lento, sube)
        if not self.bloque and p1 < 0.999:           # el barrido de la escritura, de izquierda a derecha
            filo = 150.0 * K
            hasta = self.izq1 - filo + (self.ancho1 + 2.5 * filo) * eio(c01((j - self.j0) / (1.1 * self.e)))
            cortina = np.clip((hasta - self.xs) / filo, 0, 1)[None, :]
            a1, s1 = a1 * cortina, s1 * cortina
        if self.medio2 and p2 < 0.999:               # la línea de abajo se abre desde el centro hasta sus rayas
            filo = 70.0 * K
            cortina = np.clip(((self.medio2 + filo) * p2 - np.abs(self.xs - self.cx)) / filo + 1, 0, 1)[None, :]
            a2, s2 = a2 * cortina, s2 * cortina
        zona = img[self.y0:, self.xa:self.xb]
        # sobre un fondo claro (un flash, una foto blanca, el papel de una polaroid) la sombra aprieta más
        claro = float((zona.mean(axis=2) * self.peso).sum()) / self.peso_t
        fuerza = 1.0 + 0.9 * c01((claro - 0.45) / 0.35)
        if self.velo_t > 0:                          # (mejora 2372) el velo ancho detrás del título
            claro_v = float((zona.mean(axis=2) * self.velo).sum()) / self.velo_t
            ve = (VELO_BASE + VELO_CLARO * c01((claro_v - 0.30) / 0.40)) * max(v1, v2)
            zona *= (1 - ve * self.velo)[..., None]
        zona *= (1 - np.clip((s1 * v1 + s2 * v2) * fuerza, 0, 0.92))[..., None]
        corre = int(round(16 * K * (1 - p1))) if self.parte else 0
        if corre:                                    # glitch: el azul y el rojo de las letras entran corridos
            for canal, dx in ((0, corre), (1, 0), (2, -corre)):
                al = np.clip((np.roll(a1, dx, axis=1) if dx else a1) * v1 + a2 * v2, 0, 1)
                zona[..., canal] = zona[..., canal] * (1 - al) + self.tinta[canal] * al
        else:
            al = np.clip(a1 * v1 + a2 * v2, 0, 1)[..., None]
            zona[:] = zona * (1 - al) + self.tinta * al
        return img


def render_video(clave, rutas_fotos, salida, fps=24, n=None, avance=None, marcas=None, cola=0, texto=None,
                 focos=None):
    """El clip de la intro `clave` con esas fotos (en su orden), de `n` cuadros a `fps` (sin n, su largo natural).
    marcas: los 9 bordes de las 8 fotos en el clip (_nudos). cola: cuadros de más al final (repiten el último).
    texto: (título, línea de abajo) del caption de apertura; si no se puede dibujar, la intro sale sin él.
    focos: {ruta: [(x, y, ancho, alto) de 0 a 1]} las caras que mandan en el recorte de esa foto (sin él, las más
    grandes)."""
    L = _Lienzo()
    L.focos = {os.path.normcase(str(k)): v for k, v in (focos or {}).items() if v}
    np = L.np
    p = _HACER[clave](L, _fotos8(L, rutas_fotos))
    N = float(p["N"])
    n = int(n or round(N * fps / 24.0))
    letras = None
    if texto and texto[0] and TEXTO:
        try:
            letras = _Texto(L, clave, texto, n, fps)
        except Exception:
            letras = None
    sal, ani = _nudos(clave, n, marcas)
    # estirada, cada cuadro se mueve menos: hacen falta menos muestras para la misma estela
    S = max(2, min(int(p.get("S", 4)), int(math.ceil(p.get("S", 4) * N * fps / 24.0 / n)))) if p.get("S", 4) > 1 else 1
    obt = float(p.get("obt", 0.5))
    tmp = _tmp(salida)
    if _mejora_2325():
        return _render_hilos(L, p, n, N, S, obt, sal, ani, letras, fps, tmp, salida, avance, int(cola))

    def muestras(j):
        acc = None
        for k in range(S):
            f = min(N - 1e-3, float(np.interp(min(j, n - 1) + obt * (k + 0.5) / S, sal, ani)))
            c = p["cuadro"](f)
            acc = c if acc is None else acc + c
        return acc / S
    # (14-dic, MEDIDO en la Ráfaga de 300 cuadros: 157 s -> ver mapa id=efectos) los cuadros de cada estilo no guardan
    # nada de uno a otro: los siguientes ADELANTE se calculan en hilos mientras este se termina; el acabado (con el
    # grano al azar), las letras y ffmpeg siguen aquí y en orden: el clip sale igual hasta el último píxel
    from concurrent.futures import ThreadPoolExecutor
    total = n + int(cola)
    ff = _ffmpeg_video(tmp, fps)
    hilos = ThreadPoolExecutor(ADELANTE) if ADELANTE > 0 else None
    pend = {}
    try:
        for j in range(total):
            if hilos is None:
                img = muestras(j)
            else:
                for jj in range(j, min(total, j + ADELANTE + 1)):
                    if jj not in pend:
                        pend[jj] = hilos.submit(muestras, jj)
                img = pend.pop(j).result()
            f0 = float(np.interp(min(j, n - 1), sal, ani))
            img = p["post"](img, f0) if "post" in p else L.acabado(img, p.get("grano", 0.012), p.get("vin", 0.22))
            if letras is not None and j < n:
                img = letras.poner(np.ascontiguousarray(img, np.float32), j)
            ff.stdin.write((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
            if avance and j % 10 == 0:
                avance(j, n)
        ff.stdin.close()
        if ff.wait() != 0:
            dijo = _dijo_ffmpeg(ff)
            raise RuntimeError("ffmpeg no pudo escribir el clip de la intro" + (": " + dijo if dijo else ""))
    except Exception:
        try:
            ff.kill()
        except Exception:
            pass
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    finally:
        if hilos is not None:
            for fu in pend.values():
                fu.cancel()
            hilos.shutdown(wait=True)
        _dijo_ffmpeg(ff)                          # cierra el archivo de sus errores
    rutas.reemplazar(tmp, salida)
    return n


def _adelante():
    """Cuántos cuadros se hacen a la vez. TRAILER_INTRO_ADELANTE manda; si no, (mejora 2325) según el procesador
    (rendimiento.a_la_vez: 3 en el modo liviano o con poca RAM, como antes)."""
    if os.environ.get("TRAILER_INTRO_ADELANTE"):
        return ADELANTE
    try:
        import rendimiento
        return int(rendimiento.a_la_vez(3, ADELANTE_MAX, ADELANTE_PARTE))
    except Exception:
        return ADELANTE


def _render_hilos(L, p, n, N, S, obt, sal, ani, letras, fps, tmp, salida, avance, cola):
    """(17-dic, mejora 2325, la persona: «mejora la optimización») render_video con TODO el cuadro en los hilos: antes
    solo las muestras iban en hilos y el acabado (viñeta y grano), las letras y el paso a 8 bits seguían de uno en uno
    en el hilo del armado. Ahora cada hilo entrega el cuadro ya listo para ffmpeg, con el grano de SU cuadro (al azar
    igual, con su propia semilla: el clip no cambia de aspecto), y los cuadros IGUALES (la espera quieta de la Tira con
    un primer hueco largo, la cola) se dibujan una vez. MEDIDO: ver mapa id=efectos."""
    import collections
    import threading
    from concurrent.futures import ThreadPoolExecutor
    np = L.np
    total = n + cola

    estela = p.get("estela")                      # (mejora 2327) el estilo hace él la estela de todo el obturador
    mas = p.get("mas")                            # (20-dic) mas(f) -> por cuánto van las muestras en ese cuadro

    def tiempos(j):
        Sj = S * max(1, int(mas(float(np.interp(min(j, n - 1), sal, ani))))) if mas is not None and S > 1 else S
        fs_ = tuple(min(N - 1e-3, float(np.interp(min(j, n - 1) + obt * (k + 0.5) / Sj, sal, ani))) for k in range(Sj))
        if estela is None:
            return fs_
        ab = tuple(min(N - 1e-3, float(np.interp(min(j, n - 1) + t, sal, ani))) for t in (0.0, obt))
        return ab + fs_

    claves = [tiempos(j) for j in range(total)]
    usos = collections.Counter(claves)
    memo, cerrojo = {}, threading.Lock()

    def muestras(fs_):
        if estela is not None:
            img = estela(fs_[0], fs_[1])
            if img is not None:
                return img
            fs_ = fs_[2:]
        acc = None
        for f in fs_:
            c = p["cuadro"](f)
            acc = c if acc is None else acc + c
        return acc / len(fs_)

    def base(j):
        k = claves[j]
        if usos[k] < 2:
            return muestras(k)
        with cerrojo:                             # el mismo cuadro en varios: se dibuja una vez y se suelta al usarse
            ent = memo.setdefault(k, [threading.Lock(), None, usos[k]])
        with ent[0]:
            if ent[1] is None:
                ent[1] = muestras(k)
            img, ent[2] = ent[1], ent[2] - 1
        if ent[2] <= 0:
            with cerrojo:
                memo.pop(k, None)
        return img                                # (nadie lo cambia: el acabado devuelve uno nuevo)

    def listo(j):
        img = base(j)
        rng = np.random.default_rng((9, j))
        f0 = float(np.interp(min(j, n - 1), sal, ani))
        img = p["post"](img, f0, rng) if "post" in p else L.acabado(img, p.get("grano", 0.012), p.get("vin", 0.22), rng)
        if letras is not None and j < n:
            img = letras.poner(np.ascontiguousarray(img, np.float32), j)
        np.clip(img, 0, 1, out=img)               # lo mismo que (clip(img) * 255 + 0.5) sin 3 copias de 25 MB
        img *= 255
        img += 0.5
        return img.astype(np.uint8).tobytes()

    adel = max(1, _adelante())
    ff = _ffmpeg_video(tmp, fps)
    hilos = ThreadPoolExecutor(adel)
    pend = {}
    try:
        for j in range(total):
            for jj in range(j, min(total, j + adel + 1)):
                if jj not in pend:
                    pend[jj] = hilos.submit(listo, jj)
            ff.stdin.write(pend.pop(j).result())
            if avance and j % 10 == 0:
                avance(j, n)
        ff.stdin.close()
        rc = ff.wait(timeout=ESPERA_FFMPEG_S if _mejora_2326() else None)
        if rc != 0:
            dijo = _dijo_ffmpeg(ff)
            raise RuntimeError("ffmpeg no pudo escribir el clip de la intro" + (": " + dijo if dijo else ""))
    except Exception:
        try:
            ff.kill()
        except Exception:
            pass
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    finally:
        for fu in pend.values():
            fu.cancel()
        hilos.shutdown(wait=True)
        _dijo_ffmpeg(ff)
    rutas.reemplazar(tmp, salida)
    return n


_HACE_DESTELLO = __import__("threading").Lock()


def render_destello(salida, fps=24):
    """El destello blanco con que entra el video (va en la pista LUZ, en «Pantalla»: negro = no cambia nada)."""
    import numpy as np
    tmp = _tmp(salida)
    ff = _ffmpeg_video(tmp, fps)
    try:
        for g in range(DESTELLO_F):
            v = 0.92 * math.exp(-g * (24.0 / fps) / 2.4) * (1.0 - g / float(DESTELLO_F)) ** 0.5
            ff.stdin.write(np.full((H, W, 3), int(round(255 * v)), np.uint8).tobytes())
        ff.stdin.close()
        rc = ff.wait(timeout=ESPERA_FFMPEG_S)
    except Exception:
        try:
            ff.kill()
        except Exception:
            pass
        _dijo_ffmpeg(ff)
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    dijo = _dijo_ffmpeg(ff)
    if rc != 0:
        raise RuntimeError("ffmpeg no pudo escribir el destello" + (": " + dijo if dijo else ""))
    rutas.reemplazar(tmp, salida)


# ------------------------------------------------------------------ sonido
_IDX = {}


def banco():
    """{nombre sin extensión: ruta} de los SFX del programa y de la biblioteca con licencia (rutas.AUDIO/SFX)."""
    if not _IDX:
        for pat in [os.path.join(rutas.RECURSOS, "sfx", "*")] + [os.path.join(d, "SFX", "*", "*") for d in _audios()] \
                + [os.path.join(d, "*") for d in _audios()]:
            for f in sorted(glob.glob(pat)):
                if f.lower().endswith((".wav", ".mp3")):
                    _IDX.setdefault(os.path.splitext(os.path.basename(f))[0], f)
    return _IDX


_AUDIO = {}


def _leer_audio(ruta):
    """El sonido en estéreo a SR. (mejora 2325) Lo leído queda en memoria para la siguiente intro del mismo armado
    (Horizontal 1 y 2, el de 1 y 3 min…: los mismos whoosh e impactos; cada uno era un ffmpeg nuevo)."""
    import numpy as np
    try:
        clave = (ruta, os.path.getsize(ruta), os.path.getmtime(ruta))
    except OSError:
        clave = None
    if clave is not None and clave in _AUDIO and _mejora_2325():
        return _AUDIO[clave].copy()
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                           capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA).stdout
    y = np.frombuffer(crudo[:len(crudo) // 8 * 8], np.float32).reshape(-1, 2).copy()
    if clave is not None and len(y) and _mejora_2325():
        if sum(len(v) for v in _AUDIO.values()) * 8 > 200 * 1024 * 1024:
            _AUDIO.clear()                        # tope: ~200 MB de sonidos en memoria
        _AUDIO[clave] = y.copy()
    return y


def mezclar_sfx(eventos, n_intro, fps, salida, a_clip=None):
    """Mezcla los SFX de una intro en un WAV que empieza con la intro y suena SFX_COLA_S después del impacto.
    eventos: [(sonido, cuadro, dB, «pico»|«inicio», max_s)] con el cuadro en la animación; a_clip(cuadro) da el cuadro
    del clip donde cae. Devuelve cuántos sonidos entraron (0 = no se escribió nada: falta la biblioteca)."""
    a_clip = a_clip or (lambda c: c)
    import numpy as np
    total = int(round((n_intro / float(fps) + SFX_COLA_S) * SR))
    b = np.zeros((total, 2), np.float32)
    cache, puestos = {}, 0
    for sonido, cuadro, db, ancla, max_s in eventos:
        ruta = banco().get(sonido)
        if not ruta:
            continue
        if sonido not in cache:
            try:
                y = _leer_audio(ruta)
            except Exception:
                y = np.zeros((0, 2), np.float32)
            if len(y) < 200:
                cache[sonido] = None
            else:
                y = y / (np.abs(y).max() + 1e-6) * 0.9
                env = np.convolve(np.abs(y).mean(1), np.ones(960, np.float32) / 960, "same")
                cache[sonido] = (y, env.argmax() / float(SR), int(np.argmax(env > env.max() * 0.1)) / float(SR))
        if cache[sonido] is None:
            continue
        y, pico, ini = cache[sonido]
        ref = pico if ancla == "pico" else ini
        if max_s and int((ref + max_s) * SR) < len(y):
            y = y[:int((ref + max_s) * SR)].copy()
            k = int(0.08 * SR)
            y[-k:] *= np.linspace(1, 0, k, dtype=np.float32)[:, None]
        i = int(round((a_clip(cuadro) / float(fps) - ref) * SR))
        if i < 0:
            y = y[-i:].copy()
            k = min(len(y), int(0.03 * SR))
            if k:
                y[:k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]
            i = 0
        y = y[:max(0, total - i)]
        if len(y):
            b[i:i + len(y)] += y * 10 ** (db / 20.0)
            puestos += 1
    if not puestos:
        return 0
    k = int(0.5 * SR)
    b[-k:] *= np.linspace(1, 0, k, dtype=np.float32)[:, None] ** 1.5
    b *= 0.6 / (np.abs(b).max() + 1e-6)             # como las rampas XV_RAMPA_*: pico a -4,5 dB
    tmp = _tmp(salida, ".tmp")
    with wave.open(tmp, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(b, -1, 1) * 32767).astype("<i2").tobytes())
    rutas.reemplazar(tmp, salida)
    return puestos


# ------------------------------------------------------------------ para el armado
def _huella(clave, rutas_fotos, fps, n, marcas=None, cola=0, texto=None, focos=None):
    h = hashlib.sha1(("%s|%s|%s|%s|%s|%s" % (VERSION, clave, fps, n, list(marcas or []), cola)).encode("utf-8"))
    if K > 1:
        h.update(b"|4k")
    if focos:                                        # (mejora 2543) otro recorte = otro clip
        h.update(("|focos %s" % sorted((os.path.basename(str(k)), [round(float(x), 2) for c in v for x in c])
                                       for k, v in focos.items() if v)).encode("utf-8", "replace"))
    if texto and texto[0] and TEXTO:                 # otro nombre u otra línea = otro clip
        h.update(("|texto %s|%s|%s" % (TEXTO_VERSION, texto[0], texto[1])).encode("utf-8", "replace"))
        if len(texto) > 2:                           # (mejora 2543) el de cierre: el nombre se queda
            h.update(("|%s" % texto[2]).encode("utf-8", "replace"))
    for r in rutas_fotos:
        h.update(_foto_id(r).encode("utf-8", "replace"))
    if _mejora_2320() and any(_es_vertical(r) for r in rutas_fotos):
        h.update(b"|caras arriba")                   # (mejora 2320) solo se rehacen los clips con fotos verticales
    if _mejora_2323():
        h.update(b"|caras dentro")                   # (mejora 2323) recortes y zooms hacia las caras
    if clave == "tira" and _mejora_2324():
        h.update(b"|tira sin puntas vacias")         # (mejora 2324)
    if clave == "tira" and _mejora_2325() and _mejora_2327():
        h.update(b"|tira estela continua")           # (mejora 2327)
    return h.hexdigest()[:12]


def _es_vertical(r):
    """¿La foto, derecha, es más alta que ancha? (solo lee la cabecera)"""
    try:
        from PIL import Image
        with Image.open(r) as im:
            w, h = im.size
            if (im.getexif() or {}).get(274) in (5, 6, 7, 8):     # EXIF: girada 90°
                w, h = h, w
        return h > w
    except Exception:
        return False


def _mejora_2320():
    try:
        import mejoras
        return mejoras.activa(2320)
    except Exception:
        return True


def _mejora_2323():
    try:
        import mejoras
        return mejoras.activa(2323)
    except Exception:
        return True


def _mejora_2324():
    try:
        import mejoras
        return mejoras.activa(2324)
    except Exception:
        return True


def _mejora_2325():
    try:
        import mejoras
        return mejoras.activa(2325)
    except Exception:
        return True


def _mejora_2372():
    try:
        import mejoras
        return mejoras.activa(2372)
    except Exception:
        return True


def _mejora_2326():
    try:
        import mejoras
        return mejoras.activa(2326)
    except Exception:
        return True


def _mejora_2327():
    try:
        import mejoras
        return mejoras.activa(2327)
    except Exception:
        return True


# (17-dic, mejora 2326, la persona: «previene fallos») lo que podía dejar la intro a medias o colgar el armado
ESPERA_FFMPEG_S = 180                  # ffmpeg ya recibió todos los cuadros: si no termina en esto, está colgado
RESTOS_HORAS = 6                       # los .tmp de un armado cortado (luz, cierre) se borran pasado esto
MB_POR_CUADRO = 0.35                   # lo que ocupa un cuadro de intro en el MP4 (MEDIDO: Ráfaga 325 cuadros, 100 MB)


def _tmp(salida, ext=".tmp.mp4"):
    """El archivo de paso de `salida`. (mejora 2326) Con el número de ESTE proceso: dos armados a la vez (o el ejemplo
    de la ventana) con la misma intro escribían el mismo .tmp y ffmpeg -y se lo pisaba a medias."""
    return "%s.%d%s" % (salida, os.getpid(), ext) if _mejora_2326() else salida + ext


def _sirve(ruta, minimo):
    """¿El archivo ya hecho está entero? (mejora 2326) Antes bastaba con que existiera: uno vacío o cortado (disco
    lleno, antivirus) quedaba para siempre en la caché y la intro salía negra o no entraba."""
    try:
        return os.path.getsize(ruta) >= (minimo if _mejora_2326() else 0)
    except OSError:
        return False


def _limpiar_restos(d):
    """(mejora 2326) Los .tmp de un armado cortado a media intro (hasta 100 MB cada uno) quedaban para siempre en
    intros_fotos. Solo los de este programa (*.tmp*) y viejos: uno de hace menos de RESTOS_HORAS puede ser de otro
    armado que está escribiendo ahora."""
    if not _mejora_2326():
        return
    import time
    lim = time.time() - RESTOS_HORAS * 3600
    for f in glob.glob(os.path.join(d, "*.tmp*")):
        try:
            if os.path.getmtime(f) < lim:
                os.remove(f)
        except OSError:
            pass


def _hay_espacio(d, cuadros):
    """(mejora 2326) Sin espacio, ffmpeg fallaba tras ~1 min de dibujar y dejaba el .tmp: se avisa antes, claro."""
    if not _mejora_2326():
        return
    import shutil
    try:
        libre = shutil.disk_usage(d).free
    except OSError:
        return
    falta = int((cuadros * MB_POR_CUADRO + 50) * 1024 * 1024)
    if libre < falta:
        raise RuntimeError("no hay espacio en el disco para la intro (quedan %d MB, hacen falta %d MB)" % (
            libre // (1024 * 1024), falta // (1024 * 1024)))


def _caras_de(im):
    """(mejora 2323) Las caras principales de una foto (BGR uint8), [(x, y, ancho, alto)] en 0-1: las de alto >= la
    mitad de la más grande (YuNet, caras.detectar: ~20 ms por foto; la intro se hace una vez y queda en su caché).
    [] sin caras, sin el modelo o con la mejora apagada."""
    if not _mejora_2323():
        return []
    try:
        import caras
        if not caras.disponible():
            return []
        h, w = im.shape[:2]
        cs = caras.detectar(im[:, :, ::-1].copy())
    except Exception:
        return []
    if not cs:
        return []
    mx = max(c[3] for c in cs)
    return [(c[0] / w, c[1] / h, c[2] / w, c[3] / h) for c in cs if c[3] >= 0.5 * mx]


IGUAL_CLIP = 0.92               # (mejora 2796) dos fotos con este parecido (CLIP) son la misma, sea de la hora que sea…
RATO_CLIP, RATO_S = 0.84, 720.0  # …y con este, si se hicieron a menos de 12 minutos
RANGO = {"MAQUILLAJE": 0, "IGLESIA": 1, "FIESTA": 2}


def _origen(f):
    """De qué video y qué segundo salió una captura (motor.capturas_intro), o {}."""
    import json
    d = os.path.dirname(str(f.get("ruta") or ""))
    if d not in _origen.leidos:
        try:
            with open(os.path.join(d, ".capturas_origen.json"), encoding="utf-8") as g:
                _origen.leidos[d] = json.load(g) or {}
        except (OSError, ValueError):
            _origen.leidos[d] = {}
    return _origen.leidos[d].get(os.path.basename(str(f.get("ruta") or ""))) or {}


_origen.leidos = {}


def _segundos(texto):
    import datetime
    try:
        return datetime.datetime.fromisoformat(str(texto)).replace(tzinfo=None).timestamp()
    except (TypeError, ValueError):
        return None


def su_hora(f, items=()):
    """(mejora 2796) (lugar de su momento en el día, segundos) para ordenar las fotos de la intro. La hora de una captura es
    la de su video: VISTO en la boda 62, la cámara iba con el reloj en 2018 y el baile de la noche salía el segundo."""
    o, t, m = _origen(f), None, f.get("momento")
    if o:
        suyo = next((v for v in items if v.get("tipo") == "video" and v.get("nombre_original") == o.get("nombre_original")
                     and abs(float(v.get("dur") or 0.0) - float(o.get("dur") or 0.0)) < 0.1), None)
        if suyo is not None:
            m, t = suyo.get("momento") or m, _segundos(suyo.get("hora"))
            t = None if t is None else t + float(o.get("t") or 0.0)
    return RANGO.get(m, 1), t if t is not None else _segundos(f.get("hora")) or 0.0


CAJAS_YA = {}                   # {foto|tamaño|quién: caras de los novios (la festejada)}; queda en analisis/caras_intro.json


def cajas_suyas(ruta, items, tipo):
    """(mejora 2797) [(x, y, ancho, alto)] las caras de los novios (la festejada) en una foto; None si no se sabe quiénes son.
    Se mira una vez por foto: lo mirado se guarda (LO ANALIZADO NO SE VUELVE A ANALIZAR)."""
    import json
    import caras
    import vertical as _v
    ps = _v.protas(list(items or ()), tipo)
    if ps is None or not len(ps) or not caras.disponible():
        return None
    donde = os.path.join(rutas.DATOS, "analisis", "caras_intro.json")
    if not CAJAS_YA:
        try:
            with open(donde, encoding="utf-8") as f:
                CAJAS_YA.update(json.load(f) or {})
        except (OSError, ValueError):
            pass
    quien = hashlib.sha1(",".join("%.1f" % x for p in ps for x in list(p)[:24]).encode("ascii")).hexdigest()[:8]
    k = "%s|%d|%s" % (os.path.basename(ruta), os.path.getsize(ruta), quien)
    if k not in CAJAS_YA:
        CAJAS_YA[k] = [[float(x) for x in c] for c in caras.cajas_de({"ruta": ruta, "tipo": "foto"}, ps)]
        _guardar_cajas(donde)
    return CAJAS_YA[k]


CAJAS_MAX = 2000                # fotos que se recuerdan (las más nuevas)


def _guardar_cajas(donde):
    """Junta lo de CAJAS_YA con lo que ya hay en el disco. El plan y la intro que se dibuja en su hilo llevan cada uno su copia de
    este módulo: escribían el mismo archivo de paso y el último borraba lo del otro (COMPROBADO: de 40 fotos quedaban 20)."""
    import json
    import threading
    tmp = "%s.%d-%d.tmp" % (donde, os.getpid(), threading.get_ident())
    for _vez in range(5):
        try:
            with open(donde, encoding="utf-8") as f:
                ya = json.load(f) or {}
        except (OSError, ValueError):
            ya = {}
        ya.update(CAJAS_YA)
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(dict(list(ya.items())[-CAJAS_MAX:]), f)
            rutas.reemplazar(tmp, donde)
            return
        except OSError:                                  # el otro hilo lo tiene abierto en este instante
            import time
            time.sleep(0.05)
    try:
        os.remove(tmp)
    except OSError:
        pass


def hacia_ella(focos):
    """(mejora 2797) {ruta: caras} (caras.cajas_de), para el recorte: van las dos si caben; si no, la de ella (la primera).
    VISTO en la boda 62: en la carta del abanico no cabían los dos ante el altar y salía la nuca del novio, la más grande."""
    out = {}
    for r, cs in (focos or {}).items():
        a = float(cs[0][3])
        out[r] = [tuple(cs[0])] + [(c[0], c[1], c[2], min(float(c[3]), 0.95 * a)) for c in cs[1:]]
    return out


def focos_de(rutas_fotos, items, tipo):
    """(mejora 2797) {ruta: caras de los novios (la festejada)} para `hacer`, o None si no se la reconoce en ninguna."""
    try:
        return hacia_ella({r: cs for r, cs in ((r, cajas_suyas(r, items, tipo)) for r in rutas_fotos) if cs}) or None
    except Exception:
        return None


def distintas(sel, pool, huella, items=(), usadas=(), favorita=None, suyas=None):
    """(23-dic, mejora 2796; VISTO en la boda 62, en las tres intros de 8 fotos: el novio de perfil ante el altar dos veces
    seguidas y el ramo en alto otras dos) Las len(sel) fotos de la intro: momentos distintos, con la cara de los novios (la
    festejada). Parte de `sel` y solo cambia lo que mejora el conjunto: nada de dos que se ven casi igual (CLIP) o del mismo
    rato, algo de cada momento del día, caras que se vean. Las que ya salieron en otra intro (`usadas`), solo si hace falta.
    huella(f) = su vector de CLIP o None; suyas(f) = [(x, y, ancho, alto)] las caras de los novios (la festejada) en ella."""
    n = len(sel)
    todas = list(sel) + [f for f in pool if all(f is not g and f.get("ruta") != g.get("ruta") for g in sel)]
    if n < 2 or len(todas) <= n:
        return sel
    hs, cu = [huella(f) for f in todas], [su_hora(f, items) for f in todas]
    pocas = len(todas) <= 60                         # las capturas: su cara se busca aquí (una foto ya la trae del análisis)

    def cara(f):
        if pocas and suyas is not None and _origen(f):
            try:
                cs = suyas(f)
                if cs is not None:
                    return min(1.0, max(c[3] for c in cs) / 0.15) + 0.4 * (len(cs) > 1) if cs else -0.6
            except Exception:
                pass
        alto = max([float(c[3]) for c in f.get("caras") or [] if isinstance(c, (list, tuple)) and len(c) > 3] or [0.0])
        return min(1.0, alto / 0.15) if alto <= 1.0 else 1.0

    def nota(k):
        f = todas[k]
        ia, it = f.get("ia") or {}, f.get("ia_tomas") or {}
        ella = next((x for x in it.get("festejada") or [] if x is not None), None)
        r = 0.6 * float(ia.get("belleza") or 5) / 10.0 + 0.8 * cara(f) + 1.4 * (float(ella) if ella is not None else 0.6)
        r += 3.0 if favorita is not None and favorita(f) else 0.0
        return r + (0.05 if k < n else 0.0) - (0.4 if f.get("ruta") in usadas else 0.0)
    vale = [nota(k) for k in range(len(todas))]
    pares = {}

    def choca(a, b):
        c = (min(a, b), max(a, b))
        if c not in pares:
            p = float(hs[a] @ hs[b]) if hs[a] is not None and hs[b] is not None else 0.0
            cerca = cu[a][0] == cu[b][0] and abs(cu[a][1] - cu[b][1]) < RATO_S
            pares[c] = 3.0 if p >= IGUAL_CLIP else 1.6 if cerca and p >= RATO_CLIP else max(0.0, p - 0.8)
        return pares[c]

    def total(ks):
        cuantas = {}
        for k in ks:
            cuantas[cu[k][0]] = cuantas.get(cu[k][0], 0) + 1
        return sum(vale[k] for k in ks) - sum(choca(a, b) for i, a in enumerate(ks) for b in ks[i + 1:]) \
            + sum(0.8 + 0.3 * (c > 1) for c in cuantas.values())
    ks = list(range(n))
    ya = total(ks)
    for _v in range(3 * n):                          # el cambio que más mejora el conjunto, uno a uno
        mejor = max(((total(ks[:i] + [k] + ks[i + 1:]), i, k) for i in range(n) for k in range(len(todas)) if k not in ks),
                    default=None)
        if mejor is None or mejor[0] <= ya + 1e-6:
            break
        ya, ks[mejor[1]] = mejor[0], mejor[2]
    return [todas[k] for k in ks]


def _ventana_caras(cs, fw, fh, ax=0.5, ay=0.5):
    """(mejora 2323) La parte de la foto que se ve (fw x fh, en 0-1) para que entren las caras cs con su frente y pelo
    (30 % de su alto arriba) y su barbilla: de las posiciones en que caben, la más cerca de ax/ay (como se recortaba
    antes); si no caben todas, la más grande; si ni esa, centrada en ella. -> ((x0, y0, x1, y1), (fx, fy) el centro
    de las caras, dentro de lo que se ve)."""
    grande = max(cs, key=lambda c: c[3])

    def eje(cajas, f, ancla, antes, despues):
        tope = max(0.0, 1.0 - f)
        for cc in (cajas, [grande]):
            p0 = max(0.0, min(c[0] - antes * c[1] for c in cc))
            p1 = min(1.0, max(c[0] + (1 + despues) * c[1] for c in cc))
            if p1 - p0 <= f:
                return min(max(ancla * tope, p1 - f, 0.0), min(p0, tope))
        return min(max(grande[0] + grande[1] / 2.0 - f / 2.0, 0.0), tope)

    x0 = eje([(c[0], c[2]) for c in cs], fw, ax, 0.15, 0.15)
    y0 = eje([(c[1], c[3]) for c in cs], fh, ay, 0.30, 0.15)
    fx = (min(c[0] for c in cs) + max(c[0] + c[2] for c in cs)) / 2.0
    fy = (min(c[1] for c in cs) + max(c[1] + c[3] for c in cs)) / 2.0
    fx, fy = min(max(fx, x0), x0 + fw), min(max(fy, y0), y0 + fh)
    return (x0, y0, x0 + fw, y0 + fh), (fx, fy)


def _centro_zoom(cs, iw, ih, s, tam=(W, H)):
    """(mejora 2323) Centro (cx, cy) para afin de una imagen iw x ih con caras cs [(x, y, ancho, alto) en sus
    píxeles] agrandada s veces en un cuadro tam: el centro de las caras queda donde se veía sin zoom (el zoom va hacia
    ellas), pero corrido lo justo para que entren todas con su frente y barbilla; si a esa escala no caben, centradas
    y sin salirse la más grande; y siempre sin dejar ver el borde de la imagen. Todo cambia de a poco con s (sin saltos
    entre cuadros de un mismo zoom). MEDIDO con las 499 fotos de la boda 13-dic: con Zoom (1,315 al empezar) hacia el
    centro, una cara principal salía cortada en el 60 % de las fotos."""
    grande = max(cs, key=lambda c: c[3])
    sc = max(tam[0] / float(iw), tam[1] / float(ih))               # la escala a la que la imagen cubre el cuadro
    out = []
    for k, i_, lado, antes, despues in ((0, iw, tam[0], 0.15, 0.15), (1, ih, tam[1], 0.30, 0.15)):
        def rango(cc):
            a = max(0.0, min(c[k] - antes * c[k + 2] for c in cc))
            b = min(float(i_), max(c[k] + (1 + despues) * c[k + 2] for c in cc))
            return -s * (a - i_ / 2.0), lado - s * (b - i_ / 2.0)    # cx con el que a y b quedan dentro del cuadro
        f = (min(c[k] for c in cs) + max(c[k] + c[k + 2] for c in cs)) / 2.0
        v = lado / 2.0 + (sc - s) * (f - i_ / 2.0)                  # el centro de las caras, quieto
        lo, hi = rango(cs)
        if lo <= hi:
            v = min(max(v, lo), hi)
        else:
            lo_g, hi_g = rango([grande])
            v = (lo + hi) / 2.0
            if lo_g <= hi_g:
                v = min(max(v, lo_g), hi_g)
        if s * i_ >= lado:                                          # sin que se vea el borde
            v = min(max(v, lado - s * i_ / 2.0), s * i_ / 2.0)
        out.append(v)
    return out[0], out[1]


def _foto_id(r):
    """(14-dic, VISTO: en el de 15 min el MISMO clip —igual hasta el byte— se hizo dos veces en un armado, 25-30 s cada
    vez: una vez llegaba la foto original y otra su copia derecha de fotos_derechas, «<nombre>_<tamaño>.jpg», con otra
    ruta y otra fecha) una foto = su nombre y su tamaño ORIGINALES, venga como venga; otra foto o una retocada = otro
    tamaño = otro clip."""
    base = os.path.splitext(os.path.basename(r))[0]
    try:
        import fotos_derechas
        if os.path.normcase(os.path.abspath(fotos_derechas.CARPETA)) == os.path.normcase(
                os.path.dirname(os.path.abspath(r))):
            b, _, tam = base.rpartition("_")
            if b and tam.isdigit():
                return "%s|%s" % (b.lower(), tam)
    except Exception:
        pass
    try:
        return "%s|%d" % (base.lower(), os.path.getsize(r))
    except OSError:
        return os.path.normcase(r)


class EnSuHilo(object):
    """(22-dic, mejora 2587) Un clip de fotos que se va haciendo en su hilo mientras el armado sigue con lo demás: el archivo
    es el mismo (cada cuadro lleva su propia semilla), solo cambia cuándo se hace. MEDIDO (28 hilos, 12 tomas y dos clips
    «Abanico» de 5 y 8 s a 30 c/s): medir el temblor, la intro y el final, 112 s uno tras otro y 64 s a la vez. `hacer(log)`
    es el trabajo; lo que dice sale al registro al recogerlo, en su sitio de siempre."""

    def __init__(self, hacer):
        import threading
        self.dicho, self.da, self.fallo = [], None, None

        def corre():
            try:
                self.da = hacer(self.dicho.append)
            except BaseException as ex:
                self.fallo = ex
        self.hilo = threading.Thread(target=corre, name="clip de fotos", daemon=True)
        self.hilo.start()

    def recoger(self, log=print):
        """Espera a que acabe y da lo que dio `hacer`, o lanza su mismo error. «Cancelar» corta la espera."""
        while self.hilo.is_alive():
            self.hilo.join(0.5)
            rutas.revisar_parada()
        for t in self.dicho:
            log(t)
        self.dicho = []
        if self.fallo is not None:
            raise self.fallo
        return self.da


def a_la_vez():
    """(mejora 2587) ¿Los clips de fotos se hacen mientras el armado sigue? No en el modo liviano (pocos núcleos)."""
    try:
        import mejoras
        import rendimiento
        return mejoras.activa(2587) and not rendimiento.liviano()
    except Exception:
        return False


def hacer(clave, rutas_fotos, fps=24, n=None, log=print, marcas=None, cola=0, texto=None, focos=None):
    """La intro `clave` con las fotos del evento, lista para la línea: {"video", "sfx" (o None), "destello",
    "cuadros", "clave"}. Lo hecho se guarda en DATOS/intros_fotos (misma intro + mismas fotos = no se rehace).
    marcas: los 9 bordes (en cuadros del clip, de 0 a n) de las 8 fotos en la línea: cada foto entra en el suyo.
    cola: cuadros de más al final del clip (no cuentan en «cuadros»), por si la línea pide uno de más.
    texto: (título, línea de abajo) del caption de apertura, dibujado dentro del clip (texto_apertura)."""
    clave = str(clave).lower()
    texto = tuple(texto) if texto and texto[0] and TEXTO else None
    fps = int(round(fps))
    natural = ESTILOS[clave]["cuadros"]
    if marcas:
        marcas = [int(round(m - marcas[0])) for m in marcas]
        n = marcas[-1]
    n = int(n or round(natural * fps / 24.0))
    sal, ani = _nudos(clave, n, marcas)
    base = os.path.join(carpeta(), "INTRO %s %s" % (clave.upper(), _huella(clave, rutas_fotos, fps, n, marcas, cola, texto, focos)))
    video, sfx, destello = base + ".mp4", base + ".wav", os.path.join(carpeta(), "DESTELLO ENTRADA %d.mp4" % fps)
    _limpiar_restos(carpeta())
    if not _sirve(video, 64 * 1024):
        import time
        _hay_espacio(carpeta(), n + int(cola))
        t0 = time.time()
        render_video(clave, rutas_fotos, video, fps, n, marcas=marcas, cola=cola, texto=texto, focos=focos)
        log("Intro «%s»: clip de %d cuadros hecho con las fotos del evento en %.0f s%s." % (
            nombre(clave), n, time.time() - t0, (", con «%s» de apertura" % texto[0]) if texto else ""))
    else:
        log("Intro «%s»: el clip ya estaba hecho con estas fotos." % nombre(clave))
    if not _sirve(sfx, 1024):
        try:
            eventos = _sonidos(clave)
            if not mezclar_sfx(eventos, n, fps, sfx, a_clip=lambda c: _a_clip(c, sal, ani)):
                log("Intro «%s»: sin la biblioteca de sonidos; suena la rampa de siempre." % nombre(clave))
        except Exception as ex:
            log("Intro «%s»: no se pudo mezclar su sonido (%s); suena la rampa de siempre." % (nombre(clave), ex))
    # (23-dic; COMPROBADO: la intro y el cierre se hacen a la vez, 2587, y la primera vez los dos escribían el mismo archivo
    # de paso del destello: WinError 32 y el video sin su destello, o uno a medias que se quedaba guardado) de uno en uno
    with _HACE_DESTELLO:
        if not _sirve(destello, 1024):
            try:
                render_destello(destello, fps)
            except Exception as ex:
                log("Intro: no se pudo hacer el destello de entrada (%s)." % ex)
    return {"clave": clave, "video": video, "sfx": sfx if os.path.isfile(sfx) else None,
            "destello": destello if os.path.isfile(destello) else None, "cuadros": n}


def _pista(tl):
    pista = next((t for t in range(1, tl.GetTrackCount("video") + 1)
                  if (tl.GetTrackName("video", t) or "").strip().upper() == PISTA), None)
    if pista is None:
        if not tl.AddTrack("video"):
            return None
        pista = tl.GetTrackCount("video")
        tl.SetTrackName("video", pista, PISTA)
    return pista


def _carpeta_intro(mp, carpeta_mp):
    """(21-dic, mejora 2505; la persona: «ordena mejor las carpetas») lo de la intro de fotos (su sonido y su destello)
    en EFECTOS › INTRO FOTOS, no suelto en la raíz de EFECTOS. Apagada (o si no se puede), la carpeta de siempre."""
    try:
        import mejoras
        if not mejoras.activa(2505):
            return carpeta_mp
        return next((f for f in carpeta_mp.GetSubFolderList() or [] if f.GetName() == "INTRO FOTOS"), None) \
            or mp.AddSubFolder(carpeta_mp, "INTRO FOTOS") or carpeta_mp
    except Exception:
        return carpeta_mp


def clip_sfx(mp, carpeta_mp, hecho):
    """El WAV de la intro en el media pool (o None)."""
    if not hecho or not hecho.get("sfx"):
        return None
    import overlays
    return overlays._clip(mp, _carpeta_intro(mp, carpeta_mp), hecho["sfx"])


def poner_destello(resolve, tl, mp, carpeta_mp, hecho, en_f):
    """El destello blanco de entrada en la pista LUZ, en «Pantalla», desde en_f (cuadros desde el inicio de la línea:
    donde arranca el video). True si quedó."""
    if not hecho or not hecho.get("destello"):
        return False
    import overlays
    c2 = overlays._clip(mp, _carpeta_intro(mp, carpeta_mp), hecho["destello"])
    luz = overlays._pista_luz(tl) if c2 is not None else None
    if luz is None:
        return False
    d = mp.AppendToTimeline([{"mediaPoolItem": c2, "startFrame": 0, "endFrame": DESTELLO_F, "mediaType": 1,
                              "trackIndex": luz, "recordFrame": tl.GetStartFrame() + int(en_f)}]) or []
    try:
        if d:
            d[0].SetProperty("CompositeMode", resolve.COMPOSITE_SCREEN)
    except Exception:
        pass
    return bool(d)


# (mejora 2322) el sonido de la intro, tanto bajo la canción de la plantilla en ese tramo (los SFX de mezcla.OBJETIVOS
# van 4,5 bajo la música; aquí el sonido es protagonista: MEDIDO con Horizontal 2, a 4,5 cada toque subía 1,0 dB sobre
# la canción —no se oye— y a 2, con el tope del pico, 1,6 dB y el golpe final 5,2)
SFX_BAJO_MUSICA_DB = 2.0
SFX_VOLUMEN = (0.0, 9.0)               # lo más que se baja / sube (nunca más bajo que antes: en Horizontal 1 ya se oía)
SFX_PICO_MAX = -1.0                    # dBFS: el pico del sonido de la intro, ya subido, si no se sabe el de la canción


def _lufs_pico(ruta, ini=0.0, dur=None):
    """(LUFS integrados, pico en dBFS) de un tramo de audio, o (None, None)."""
    import re
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-ss", "%.3f" % max(0.0, ini)]
    if dur:
        cmd += ["-t", "%.3f" % dur]
    try:
        r = subprocess.run(cmd + ["-i", ruta, "-vn", "-af", "ebur128=peak=sample", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                           creationflags=getattr(rutas, "SIN_VENTANA", 0))
    except Exception:
        return None, None
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    p = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r.stderr)
    lufs = float(i[-1]) if i else None
    pico = float(p[-1]) if p and p[-1] != "-inf" else None
    return (lufs if lufs is not None and lufs > -60 else None), pico


def volumen_sfx(hecho, musica, hasta_s):
    """(16-dic, mejora 2322) La ganancia (dB) del sonido de la intro en una PLANTILLA para que quede SFX_BAJO_MUSICA_DB
    bajo lo que suena la canción mientras dura la intro (0-hasta_s), sin que su pico pase del de la canción en ese
    tramo (el golpe final no suena más fuerte que ella; todo va en coma flotante hasta masterizar, que limita). Antes
    iba a 0 dB: MEDIDO con la boda 13-dic, el WAV a -21 LUFS y la canción de Horizontal 2 a -11,2 LUFS (pico +0,6) en
    sus primeros 10 s: los toques de cada foto no se oían; la de Horizontal 1, a -18,8 (pico -5,0), casi a la par.
    None si no se puede medir o con la mejora apagada (queda a 0 dB, como antes)."""
    try:
        import mejoras
        if not mejoras.activa(2322):
            return None
    except Exception:
        pass
    if not hecho or not hecho.get("sfx") or not os.path.isfile(str(musica)):
        return None
    m, pico_m = _lufs_pico(musica, 0.0, max(1.0, float(hasta_s)))
    s, pico = _lufs_pico(hecho["sfx"])
    if m is None or s is None:
        return None
    g = (m - SFX_BAJO_MUSICA_DB) - s
    if pico is not None:
        g = min(g, (pico_m if pico_m is not None else SFX_PICO_MAX) - pico)
    return round(max(SFX_VOLUMEN[0], min(SFX_VOLUMEN[1], g)), 1)


def poner_sfx(tl, mp, carpeta_mp, hecho, ini_f=0, fps=24, volumen=None):
    """El sonido de la intro en su pista de audio (PISTA_SFX: se crea si falta) desde ini_f. Para las líneas que no
    pasan por sfx.momentos (las plantillas: armar_ref). True si quedó."""
    clip = clip_sfx(mp, carpeta_mp, hecho)
    if clip is None:
        return False
    t = next((k for k in range(1, tl.GetTrackCount("audio") + 1)
              if (tl.GetTrackName("audio", k) or "").strip().upper() == PISTA_SFX), None)
    if t is None:
        if not (tl.AddTrack("audio", "stereo") or tl.AddTrack("audio")):
            return False
        t = tl.GetTrackCount("audio")
        tl.SetTrackName("audio", t, PISTA_SFX)
    viejos = tl.GetItemListInTrack("audio", t) or []
    if viejos:
        tl.DeleteClips(viejos, False)
    with wave.open(hecho["sfx"], "rb") as w:
        seg = w.getnframes() / float(w.getframerate())
    try:                                             # (9-dic, VISTO en DaVinci) el WAV entra a 24 c/s aunque la línea
        fps_c = float(clip.GetClipProperty("FPS") or fps)     # vaya a 30: endFrame va en cuadros DEL CLIP
    except Exception:
        fps_c = float(fps)
    r = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": max(2, int(seg * fps_c) - 1),
                              "mediaType": 2, "trackIndex": t, "recordFrame": tl.GetStartFrame() + int(ini_f)}]) or []
    try:
        if r and volumen is not None:
            r[0].SetProperty("AudioVolume", volumen)
    except Exception:
        pass
    return bool(r)


def poner(resolve, tl, mp, carpeta_mp, hecho, ini_f=0, log=print):
    """El clip de la intro en su pista (INTRO FOTOS, encima de las 8 fotos: se crea si falta) desde ini_f (cuadros
    desde el inicio de la línea) y el destello de entrada en la pista LUZ, en «Pantalla», donde arranca el video.
    Devuelve True si el clip quedó. (Las plantillas no usan esto: la intro va EN la pista de video: armar_ref.)"""
    import overlays
    clip = overlays._clip(mp, carpeta_mp, hecho["video"])
    pista = _pista(tl) if clip is not None else None
    if pista is None:
        return False
    n = int(hecho["cuadros"])
    ya = [x for x in tl.GetItemListInTrack("video", pista) or []]
    if ya:                                           # rearmar: la intro de antes se va
        tl.DeleteClips(ya, False)
    st = tl.GetStartFrame()
    nuevo = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": n, "mediaType": 1,
                                  "trackIndex": pista, "recordFrame": st + int(ini_f)}]) or []
    if not nuevo:
        return False
    try:                                             # que tape justo las fotos: ni un cuadro del video
        sobra = nuevo[0].GetDuration() - n
        if sobra > 0:
            nuevo[0].SetRightOffset((nuevo[0].GetRightOffset() or 0) + sobra)
    except Exception:
        pass
    if _credito_despues(tl, st + int(ini_f) + n):
        # (16-dic, mejora 2321) en los videos del programa la intro no pasa al video sino al crédito del molde («UN FILM
        # DE CINEMA PRODUCTIONS», que abre desde negro): el destello en «Pantalla» sobre ese negro se veía como 8
        # cuadros de gris lavado (MEDIDO en el de 15 min de la boda 13-dic: luma 217 → 143 → 95 → 65 → 46 → 34 → 28)
        log("Intro «%s»: puesta sobre las 8 fotos (%d cuadros); pasa al crédito por negro, sin destello." % (
            nombre(hecho["clave"]), n))
        return True
    poner_destello(resolve, tl, mp, carpeta_mp, hecho, int(ini_f) + n)
    log("Intro «%s»: puesta sobre las 8 fotos (%d cuadros)." % (nombre(hecho["clave"]), n))
    return True


CREDITO = ("MULTITEXT",)                # el crédito de la intro en los moldes (build_trailers.ACTIVAR_SIEMPRE)


def _credito_despues(tl, en):
    """¿El crédito del molde está en pantalla al acabar la intro (cuadro `en` de la línea) o entra en el medio segundo
    siguiente? (mejora 2321; en el de 15 min de la boda 13-dic se lee desde 1,96 s y la intro acaba a 1,67 s)"""
    try:
        import mejoras
        if not mejoras.activa(2321):
            return False
    except Exception:
        pass
    try:
        fps = float(tl.GetSetting("timelineFrameRate") or 24)
    except Exception:
        fps = 24.0
    for t in range(1, (tl.GetTrackCount("video") or 0) + 1):
        for it in tl.GetItemListInTrack("video", t) or []:
            try:
                if (it.GetName() or "").strip().upper() in CREDITO and it.GetStart() - 0.5 * fps <= en < it.GetEnd():
                    return True
            except Exception:
                continue
    return False

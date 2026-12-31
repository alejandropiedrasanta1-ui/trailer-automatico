# -*- coding: utf-8 -*-
"""
analizar_material.py - Analiza en local (sin internet) las fotos, videos y tomas de dron del evento y los ordena por
momento: MAQUILLAJE, IGLESIA o FIESTA (los mismos nombres que los marcadores de las plantillas).

  - Hora real de cada archivo: EXIF de las fotos, metadatos del iPhone, nombre DJI / Pixel / Samsung, hora de la camara.
  - RELOJES: agrupa el material por camara. Si una camara tiene la hora corrida (otra zona horaria, reloj mal puesto)
    la alinea con las demas; si su reloj marca otro dia o no sirve, la ordena por CONTENIDO (luz, negros, color, luces
    de fiesta) y por el orden de sus propios archivos, siempre MAQUILLAJE -> IGLESIA -> FIESTA.
  - VIDEOS, en UNA sola lectura del archivo: calidad cada 0,5 s (nitidez, luz, temblor), color, tramos negros y nivel
    del audio (aplausos, gritos, brindis). Los videos largos que pasan de un momento a otro se parten en tramos.
  - FOTOS: nitidez, luz y una huella (dHash) para no repetir fotos casi iguales de una rafaga.
  - CLASIFICACION_EVENTO.json: horas de inicio de cada momento (se crea solo; se puede corregir desde la ventana).
  - Cache en datos/analisis/material.json: solo vuelve a medir lo nuevo o cambiado.

Uso suelto:   python analizar_material.py
Desde codigo: analizar(base, log=print) -> {"fecha", "items", "huella", "clasificacion", "avisos", "camaras"}
              reclasificar(log)          -> lo mismo, sin volver a medir (tras mover los limites en la ventana)
"""
import os
import re
import json
import math
import bisect
import datetime
import tempfile
import threading
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

if __name__ == "__main__":                 # suelto: PROGRAMA/nucleo para encontrar rutas
    import sys as _sys
    _sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas

DEF_BASE = rutas.BASE
CARPETAS = rutas.CARPETAS             # {"foto": .../1 MATERIAL/FOTOS, "video": .../VIDEOS, "dron": .../DRON}
# (1.5.7, la persona: «solo imágenes JPG; las demás no las tomes en cuenta»): RAW, DNG, PNG, HEIC... ni se usan ni se tocan
EXT = {"foto": {".jpg", ".jpeg"},
       "video": {".mp4", ".mov", ".mkv", ".avi", ".mxf", ".m4v", ".mts", ".m2ts", ".wmv"}}
EXT["dron"] = EXT["video"]
CARPETAS_DRON = ("dron", "drone", "aereo", "aéreo", "aerea", "aérea", "mavic")
DJI_DE_MANO = r"osmo|pocket|action|ronin|mic"     # camaras de mano de DJI: se llaman DJI_ pero no vuelan
_DJI_MANO = {}                                    # {(ruta, tamano, fecha): True/False/None} lo leido del archivo


def _caja_mp4(f, ini, fin, buscar):
    """(inicio del contenido, fin) de la caja `buscar` entre ini y fin de un MP4/MOV; None si no esta."""
    import struct
    pos = ini
    while pos + 8 <= fin:
        f.seek(pos)
        cab = f.read(16)
        if len(cab) < 8:
            return None
        tam, tipo = struct.unpack(">I4s", cab[:8])
        h = 8
        if tam == 1 and len(cab) >= 16:
            tam, h = struct.unpack(">Q", cab[8:16])[0], 16
        elif tam == 0:
            tam = fin - pos
        if tam < h:
            return None
        if tipo == buscar:
            return pos + h, pos + tam
        pos += tam
    return None


def _dji_de_mano(ruta):
    """(16-dic) True si el archivo dice que lo grabo una camara de mano de DJI (Osmo Pocket, Action, Ronin), False si
    otra de DJI (dron), None si no se sabe. Lee solo el «©too» de moov/udta/meta/ilst (lo que ffprobe da como encoder):
    unos cientos de bytes, sin ffprobe, para poder contar el material al momento; se recuerda por archivo."""
    try:
        st = os.stat(ruta)
    except OSError:
        return None
    llave = (ruta, st.st_size, st.st_mtime)
    if llave in _DJI_MANO:
        return _DJI_MANO[llave]
    texto = ""
    try:
        with open(ruta, "rb") as f:
            c = _caja_mp4(f, 0, st.st_size, b"moov")
            for nombre in (b"udta", b"meta"):
                c = c and _caja_mp4(f, c[0], c[1], nombre)
            if c:
                f.seek(c[0] + 4)                  # «meta» de QuickTime (sin version) o de ISO (4 bytes de version)
                c = _caja_mp4(f, c[0] + (0 if f.read(4) == b"hdlr" else 4), c[1], b"ilst")
            for nombre in (b"\xa9too", b"data"):
                c = c and _caja_mp4(f, c[0], c[1], nombre)
            if c and c[1] - c[0] > 8:
                f.seek(c[0] + 8)
                texto = f.read(min(120, c[1] - c[0] - 8)).decode("utf-8", "ignore")
    except (OSError, ValueError):
        texto = ""
    r = bool(re.search(DJI_DE_MANO, texto, re.I)) if texto.upper().startswith("DJI") else None
    _DJI_MANO[llave] = r
    return r


def tipo_de_archivo(ruta):
    """'foto', 'video' o 'dron' segun la extension. Dron: archivos DJI_ o «DRON ...» (ya renombrados) o dentro de una
    carpeta llamada DRON, Drone, Aereo, Mavic... salvo que el archivo diga que es de una camara de mano de DJI (Osmo
    Pocket: tambien se llama DJI_). None si no sirve."""
    ext = os.path.splitext(ruta)[1].lower()
    if ext in EXT["foto"]:
        return "foto"
    if ext in EXT["video"]:
        carpeta = os.path.basename(os.path.dirname(ruta)).lower()
        if os.path.basename(ruta).upper().startswith(("DJI_", "DJI-", "DRON ")) or \
                any(p in carpeta for p in CARPETAS_DRON):
            # (16-dic, VISTO por la persona: 42 videos de la Osmo Pocket 4P en la carpeta VIDEO contaban como dron y
            # el Inicio decía «Falta material: 1 video») lo que dice el archivo manda sobre el nombre y la carpeta
            return "video" if _mejora(2317) and _dji_de_mano(ruta) else "dron"
        return "video"
    return None
MOMENTOS = ["MAQUILLAJE", "IGLESIA", "FIESTA"]
ARCHIVO_CLASIF = os.path.basename(rutas.CLASIFICACION)
SIN_VENTANA = rutas.SIN_VENTANA        # que ffmpeg no abra ventanas negras
VERSION = 5                            # sube cuando cambia lo que se mide: lo viejo se completa solo (3: temblor;
#                                        4: "vista" de cada medio segundo: enfoque real, luces quemadas, camara
#                                        torcida, barrido y huella de la imagen; 5: "capa" = el color por zonas,
#                                        para saber si dos planos son la misma escena)
PASO_CALIDAD = 0.5                     # segundos por muestra (calidad, color y audio)
CONFIANZA = {"iphone": 3, "dji": 3, "exif": 2, "nombre": 1, "camara": 1, "archivo": 0}

class _AlUsar:
    """Un modulo que se carga la primera vez que se usa. numpy y Pillow solo hacen falta al analizar, pero este
    archivo lo importa el motor al abrir el programa: cargarlos ahi costaba 80 ms antes de que saliera nada en
    pantalla (y bastante mas la primera vez tras encender la PC, que hay que leer sus DLL del disco)."""

    def __init__(self, nombre):
        self.__dict__["_nombre"], self.__dict__["_modulo"] = nombre, None

    def __getattr__(self, atributo):
        m = self.__dict__["_modulo"]
        if m is None:
            import importlib
            m = self.__dict__["_modulo"] = importlib.import_module(self.__dict__["_nombre"])
        return getattr(m, atributo)


def _hay(nombre):
    """True si el modulo esta instalado (sin cargarlo)."""
    try:
        import importlib.util
        return importlib.util.find_spec(nombre) is not None
    except Exception:
        return False


def _para_el_empaquetador():        # nunca se llama: PyInstaller sigue los import escritos, no los de importlib
    import numpy  # noqa: F401
    from PIL import Image, ImageOps  # noqa: F401


np = _AlUsar("numpy") if _hay("numpy") else None            # sin numpy: sin calidad ni color (se usa igual)
Image = _AlUsar("PIL.Image") if _hay("PIL") else None       # sin Pillow: las fotos se usan igual, sin brillo ni EXIF
ImageOps = _AlUsar("PIL.ImageOps") if Image is not None else None


def _run(cmd, timeout=900):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=SIN_VENTANA)


def _fecha(s):
    m = re.match(r"\s*(\d{4})[:-](\d{2})[:-](\d{2})[T ](\d{2}):(\d{2}):(\d{2})", str(s or ""))
    try:
        return datetime.datetime(*map(int, m.groups())) if m else None
    except ValueError:                   # 0000:00:00 00:00:00 de camaras sin reloj
        return None


def _hora_de_nombre(nombre, mas=False):
    """Hora escrita en el nombre: DJI_20261107153012, PXL_20261107_153012, 20261107_153012 (Samsung), IMG_20261107_...
    (15-dic, mejora 816 de las 1000) mas=True, solo al MEDIR material nuevo (no al reclasificar lo ya medido): también
    «2026-11-14 18.30.05» (Dropbox), «Screenrecorder-2026-11-14-18-30-05», «signal-2026-11-14-183005»."""
    m = re.search(r"(20\d{2})(\d{2})(\d{2})[_-]?(\d{2})(\d{2})(\d{2})", nombre)
    if not m and mas and _mejora(1816):
        m = re.search(r"(20\d{2})-(\d{2})-(\d{2})[ _-](\d{2})[.\-]?(\d{2})[.\-]?(\d{2})(?!\d)", nombre)
    if not m:
        return None
    try:
        return datetime.datetime(*map(int, m.groups()))
    except ValueError:
        return None


_ORIGINAL_RE = re.compile(r"nombre original (.+?)\s*(?:,\s|\||$)")


def _original_en_texto(texto):
    """(4-dic) El «nombre original X» que el programa deja DENTRO del archivo (metadatos.campos_de, en TÉCNICO). VISTO en
    la boda 14-nov: 56 videos ya renombrados («VIDEO HORIZONTAL 019 (MAQUILLAJE).mp4») se volvieron a analizar, sin
    el nombre del celular (VID_20261114_103204) su hora salió de creation_time (UTC) y la Canon, 11 h 39 min
    atrasada, decidió el día: 53 fotos pasaron a MAQUILLAJE (y al día siguiente volvieron)."""
    m = _ORIGINAL_RE.search(str(texto or ""))
    return _original_util(m.group(1).strip()) if m else None


# los nombres que pone el propio programa (motor.renombrar_material): no dicen la camara ni la hora
# (8-dic tarde) el nombre lleva además el papel, lo que se ve y los cortes: todo lo que siga al número es del programa
_NOMBRE_PROPIO = re.compile(r"^(FOTO|DRON|VIDEO HORIZONTAL|VIDEO VERTICAL) \d{3,}(?:[ .].*)?$", re.I)


def _original_util(nombre):
    return nombre if nombre and not _NOMBRE_PROPIO.match(nombre) else None


# (14-dic, mejora 291 de las 200) una carpeta «NO USAR» dentro del material: lo que haya ahí no entra nunca (ni se
# analiza); nada se borra ni se mueve. Sus otros nombres, por si se escribe de otra forma
CARPETAS_NO_USAR = frozenset(("no usar", "no_usar", "nousar", "no-usar", "descartes", "descartadas", "descartados"))


def _no_usar(d):
    try:
        import mejoras
        if not mejoras.activa(291):
            return False
    except Exception:
        pass
    return d.strip().lower() in CARPETAS_NO_USAR


def listar(base):
    """[(tipo, ruta)] de todo el material, en orden (sin archivos vacios ni ocultos ni lo de una carpeta «NO USAR»)."""
    out, en_360 = [], set()
    for tipo, raiz in CARPETAS.items():
        for r, dirs, fs in os.walk(raiz):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not _no_usar(d))
            for f in sorted(fs):
                if f.lower().endswith(EXT_360) and not f.startswith(("~", ".")):
                    en_360.add(os.path.normcase(os.path.join(r, f)))
                if f.startswith(("~", ".")) or os.path.splitext(f)[1].lower() not in EXT[tipo]:
                    continue
                ruta = os.path.join(r, f)
                try:
                    if os.path.getsize(ruta) > 0:
                        out.append((tipo, ruta))
                except OSError:
                    pass
    # (1.5.7) las carpetas del evento DONDE ESTAN (soltadas: no se copian) y las capturas de la intro
    vistos = {os.path.normcase(os.path.abspath(r)) for _, r in out}
    for raiz in rutas.fuentes():
        for r, dirs, fs in os.walk(raiz):
            dirs[:] = sorted(d for d in dirs if not d.startswith((".", "$")) and d.lower() != "anteriores"
                             and not _no_usar(d))
            for f in sorted(fs):
                if f.startswith(("~", ".")):
                    continue
                ruta = os.path.join(r, f)
                tipo = tipo_de_archivo(ruta)
                clave = os.path.normcase(os.path.abspath(ruta))
                if tipo is None and f.lower().endswith(EXT_360):
                    en_360.add(os.path.normcase(ruta))
                if tipo is None or clave in vistos:
                    continue
                try:
                    if os.path.getsize(ruta) > 0:
                        out.append((tipo, ruta))
                        vistos.add(clave)
                except OSError:
                    pass
    # (26-nov, ERROR GRAVE visto por la persona: «en las plantillas todavía salen tomas de las plantillas originales...
    # nunca debe pasar eso») Tres de los videos de plantilla que bajo (descarga.mp4...) quedaron tambien dentro de
    # 1 MATERIAL/VIDEOS: el programa los tomo como tomas del evento y salieron en los videos terminados. El video de una
    # plantilla (el mismo archivo que la «referencia» de cualquier plantilla, de la persona o de fabrica) NUNCA es
    # material: se saca aqui, donde nace la lista, este donde este y se llame como se llame. El archivo no se toca.
    fuera = [r for _, r in out if rutas.es_video_de_plantilla(r)]
    listar.de_plantilla = fuera
    if fuera:
        sacar = set(fuera)
        out = [(t, r) for t, r in out if r not in sacar]
    listar.en_360 = len(en_360)
    listar.en_nube = _en_la_nube(out)
    return out


listar.de_plantilla = []
listar.en_360 = 0
listar.en_nube = []
# (15-dic, mejora 838 de las 1000) tomas de 360 grados sin exportar: no se analizan (no están en EXT) pero se dicen
EXT_360 = (".insv", ".360")
# (15-dic, mejora 878) archivos «solo en línea» de OneDrive / Google Drive: leerlos dispara una descarga lenta o falla
NUBE_ATRIBUTOS = 0x400000 | 0x40000 | 0x1000      # RECALL_ON_DATA_ACCESS, RECALL_ON_OPEN, OFFLINE


def _en_la_nube(lista):
    """Nombres de los archivos que están en la nube sin bajar (solo Windows; se mira el atributo, no se abren)."""
    if os.name != "nt" or not _mejora(1878):
        return []
    out = []
    for _, r in lista:
        try:
            if getattr(os.stat(r), "st_file_attributes", 0) & NUBE_ATRIBUTOS:
                out.append(os.path.basename(r))
        except OSError:
            pass
    return out


def _avisos_listado():
    """(mejoras 838 y 878) Lo que el último listar() vio y no se usa: para los avisos del análisis."""
    avisos = []
    if listar.en_360 and _mejora(1838):
        avisos.append("%d toma%s de 360 grados (.insv/.360) sin exportar: no se usa%s; reencuádrala%s en su app y "
                      "suelta el video exportado." % (listar.en_360, "s" if listar.en_360 > 1 else "",
                                                     "n" if listar.en_360 > 1 else "", "s" if listar.en_360 > 1 else ""))
    if listar.en_nube:
        n = len(listar.en_nube)
        avisos.append("%d archivo%s está%s solo en la nube (OneDrive/Drive) y se baja%s al leerlo%s, lento: márcalo%s "
                      "«Mantener siempre en este dispositivo» (%s)." % (
                          n, "s" if n > 1 else "", "n" if n > 1 else "", "n" if n > 1 else "", "s" if n > 1 else "",
                          "s" if n > 1 else "", ", ".join(listar.en_nube[:3]) + ("…" if n > 3 else "")))
    return avisos


def no_compatibles(base=None):
    """Archivos en 1 MATERIAL que el programa no usa (formato no compatible o vacios): [(carpeta, nombre)]."""
    out = []
    for tipo, raiz in CARPETAS.items():
        for r, dirs, fs in os.walk(raiz):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in fs:
                if f.startswith(("~", ".")) or f.lower() in ("desktop.ini", "thumbs.db"):
                    continue
                ruta = os.path.join(r, f)
                try:
                    vacio = os.path.getsize(ruta) == 0
                except OSError:
                    continue
                if vacio or os.path.splitext(f)[1].lower() not in EXT[tipo]:
                    out.append((os.path.basename(raiz), f))
    return out


def huella(base):
    """Firma del material (nombre, tamano, fecha): cambia cuando se sube, borra o termina de copiar algo."""
    h = []
    for tipo, ruta in listar(base):
        try:
            st = os.stat(ruta)
            try:
                rel = os.path.relpath(ruta, base)
            except ValueError:                    # carpeta del evento en otro disco (D:\BODA...)
                rel = ruta
            h.append("%s|%d|%d" % (rel, st.st_size, int(st.st_mtime)))
        except OSError:
            pass
    return "\n".join(h)


# ------------------------------------------------------------------ medidas de imagen (numpy)
LUMA = (0.2126, 0.7152, 0.0722)


def _color_cuadros(f):
    """f: (n, h, w, 3) en 0-1 -> por cuadro [luz media, negro p2, saturacion, R, G, B de los grises, fraccion de grises]
    y la fraccion de pixeles negros (para los tramos negros)."""
    n = f.shape[0]
    px = f.reshape(n, -1, 3)
    luz = px @ np.array(LUMA, dtype=np.float32)
    mx, mn = px.max(axis=2), px.min(axis=2)
    sat = (mx - mn) / (mx + 1e-4)
    gris = (sat < 0.15) & (luz > 0.15) & (luz < 0.85)          # pixeles casi neutros (paredes, vestido, cielo)
    p2 = np.percentile(luz, 2, axis=1)
    negro = (luz < 0.10).mean(axis=1)
    res = []
    for k in range(n):
        g = gris[k]
        rgb = px[k][g].mean(axis=0) if g.sum() > 20 else np.zeros(3, dtype=np.float32)
        res.append([round(float(luz[k].mean()), 4), round(float(p2[k]), 4), round(float(sat[k].mean()), 4),
                    round(float(rgb[0]), 4), round(float(rgb[1]), 4), round(float(rgb[2]), 4),
                    round(float(g.mean()), 4)])
    return res, negro


def _quemado(f):
    """Fraccion de la imagen con las luces reventadas (los tres colores pegados al tope): f (..., h, w, 3) en 0-1."""
    return (f.min(axis=-1) >= 0.955).reshape(f.shape[:-3] + (-1,)).mean(axis=-1)


def _vista_cuadros(f, g, lap):
    """Lo que se VE en cada cuadro, en numeros absolutos (no comparado con su propio video: un video entero malo no
    puede puntuar como uno bueno). f: (n, h, w, 3) y g: (n, h, w) en 0-1; lap: laplaciano de g.
    Devuelve por cuadro: nit (enfoque: varianza del laplaciano x1000), con (contraste), quem (fraccion de luces
    reventadas), eje (0-1: cuanto de los bordes va derecho, vertical u horizontal), giro (grados que se aparta de
    derecho la direccion que mas se repite), pico (0-1: cuanto manda esa direccion), hash (huella de la imagen) y
    capa (el color medio de una rejilla de 4 x 3, en hexadecimal: dos planos con la capa parecida son la misma
    escena aunque la camara se haya movido un poco; la huella hash cambia demasiado con un paneo corto)."""
    n = g.shape[0]
    # (8-dic, mejora 31) «nitz»: el enfoque de la ZONA más nítida (rejilla 3 x 4 del laplaciano). En un retrato con el
    # fondo desenfocado el cuadro entero mide poco aunque la persona esté perfecta. MEDIDO en 14 tomas de la boda
    # 14-nov: nitz ≈ 2,1 × nit en tomas normales (1,65-2,6). El armado solo lo usa para RESCATAR (build_trailers.vista)
    # (15-dic, mejora 1885) de pie, la rejilla también de pie (4 x 3): la misma zona que en la toma acostada. MEDIDO con
    # el mismo video con y sin la marca de giro (e8/medir_forma.py): nitz 16,3 acostado; de pie 13,6 con la rejilla
    # 3 x 4 (-16 %) y 17,5 con la de 4 x 3 (+8 %: el borde de 1 px del laplaciano cae en el otro lado)
    filas, cols = (4, 3) if lap.shape[1] > lap.shape[2] and _mejora(1885) else (3, 4)
    lh, lw = lap.shape[1] // filas, lap.shape[2] // cols
    celdas = lap[:, :filas * lh, :cols * lw].reshape(n, filas, lh, cols, lw).transpose(0, 1, 3, 2, 4).reshape(n, 12, -1)
    res = {"nit": (lap.reshape(n, -1).var(axis=1) * 1000.0).round(3).tolist(),
           "nitz": (celdas.var(axis=2).max(axis=1) * 1000.0).round(3).tolist(),
           "con": g.reshape(n, -1).std(axis=1).round(3).tolist(),
           "quem": _quemado(f).round(3).tolist(), "eje": [], "giro": [], "pico": [], "hash": [], "capa": []}
    alto, ancho = g.shape[1], g.shape[2]         # (1.8.2) 108x192 horizontal o 192x108 vertical
    rh, rw = alto // 3, ancho // 4               # rejilla de 3 x 4 (en 108x192: 36 x 48, como siempre)
    rejilla = (f[:, :3 * rh, :4 * rw].reshape(n, 3, rh, 4, rw, 3).mean(axis=(2, 4)) * 255.0).round().astype(np.uint8)
    gx = g[:, 1:-1, 2:] - g[:, 1:-1, :-2]
    gy = g[:, 2:, 1:-1] - g[:, :-2, 1:-1]
    fuerza = gx * gx + gy * gy
    cajon = np.minimum(8, (np.degrees(np.arctan2(gy, gx)) % 90.0 // 10).astype(np.int64))    # 9 cajones de 10 grados
    bh, bw = alto // 8, ancho // 9               # huella 8 x 9 (en 108x192: bloques de 13 x 21, como siempre)
    chico = g[:, :8 * bh, :9 * bw].reshape(n, 8, bh, 9, bw).mean(axis=(2, 4))
    bits = chico[:, :, 1:] > chico[:, :, :-1]
    for k in range(n):
        h = np.bincount(cajon[k].ravel(), weights=fuerza[k].ravel(), minlength=9)
        tot = float(h.sum()) + 1e-12
        j = int(h.argmax())
        centro = 10 * j + 5
        res["eje"].append(round(float(h[0] + h[8]) / tot, 3))
        res["giro"].append(min(centro, 90 - centro))
        res["pico"].append(round(float(h[j]) / tot, 3))
        res["hash"].append("%016x" % int("".join("1" if b else "0" for b in bits[k].ravel()), 2))
        res["capa"].append(rejilla[k].tobytes().hex())
    return res


def _barrido_de(desp):
    """Cuanto se mueve la camara en cada medio segundo (dx, dy medios, en pixeles por cuadro de 192 de ancho a 10
    cuadros por segundo): el paneo o el barrido, no el temblor."""
    d = np.asarray(desp, dtype=np.float32).reshape(-1, 2)
    n = len(d) // SUB + (1 if len(d) % SUB else 0)
    return [[round(float(x), 2) for x in d[i * SUB:(i + 1) * SUB].mean(axis=0)] for i in range(n)]


def _tramos_negros(fraccion_negra):
    """Tramos (s) donde casi toda la imagen es negra al menos 1,5 s (tapa puesta, camara en el bolsillo)."""
    rangos, ini = [], None
    for k, x in enumerate(list(fraccion_negra) + [0.0]):
        if x >= 0.92 and ini is None:
            ini = k
        elif x < 0.92 and ini is not None:
            if (k - ini) * PASO_CALIDAD >= 1.5:
                a, b = round(ini * PASO_CALIDAD, 2), round(k * PASO_CALIDAD, 2)
                if rangos and a - rangos[-1][1] < 3.0:
                    rangos[-1][1] = b
                else:
                    rangos.append([a, b])
            ini = None
    return rangos


def _puntaje_calidad(nitidez, brillo, mov):
    nitidez, brillo, mov = (np.asarray(x, dtype=np.float32) for x in (nitidez, brillo, mov))
    s_nit = np.clip(nitidez / (np.median(nitidez) + 1e-9), 0, 1.6) / 1.6
    s_exp = np.clip((brillo - 0.04) / 0.10, 0, 1) * np.clip((0.97 - brillo) / 0.10, 0, 1)
    med = float(np.median(mov)) + 1e-6
    s_est = np.clip(1.0 - (mov - 2 * med) / (4 * med), 0.25, 1.0)
    return [round(float(x), 3) for x in (s_nit ** 0.7) * s_exp * s_est]


def _leer_exacto(f, n):
    partes, falta = [], n
    while falta > 0:
        b = f.read(falta)
        if not b:
            break
        partes.append(b)
        falta -= len(b)
    return b"".join(partes)


LADO_MUDO_DB = 30.0           # (mejora 883) un canal tantos dB por debajo del otro: mudo (un micrófono de un solo lado)
CONTRAFASE = -0.5             # correlación de los dos canales por debajo de esto: uno invertido (en mono se anula)
LADO_FUERTE_DB = -45.0        # medios segundos que cuentan: los que suenan (lo demás es silencio)


def _dos_canales(muestras):
    """(15-dic, mejora 883 de las 1000) Audio de 2 canales a 8 kHz, intercalado: (mono, {lo que se vio}). El mono es
    (L+R)/2, igual que el «-ac 1» de antes; salvo en contrafase, donde ese mono se anula y el nivel saldría «mudo»
    siendo una toma con sonido: ahí se mide (L-R)/2. Marca «audio_un_lado» (izquierdo/derecho: el que suena) y
    «audio_contrafase»."""
    st = muestras[:len(muestras) // 2 * 2].astype(np.float32).reshape(-1, 2)
    izq, der = st[:, 0], st[:, 1]
    mono = (izq + der) / 2.0
    out = {}
    paso = int(8000 * PASO_CALIDAD)
    n = len(st) // paso
    if n < 1:
        return mono, out
    bl = st[:n * paso].reshape(n, paso, 2) / 32768.0
    rms = np.sqrt((bl * bl).mean(axis=1)) + 1e-6                    # n x 2
    fuerte = 20 * np.log10(rms.max(axis=1)) > LADO_FUERTE_DB
    if fuerte.sum() < 4:
        return mono, out
    l, r = bl[fuerte, :, 0].ravel(), bl[fuerte, :, 1].ravel()
    el, er = float((l * l).mean()) + 1e-12, float((r * r).mean()) + 1e-12
    dif = 10 * np.log10(el / er)
    if abs(dif) >= LADO_MUDO_DB:
        out["audio_un_lado"] = "izquierdo" if dif > 0 else "derecho"
    else:
        corr = float((l * r).mean()) / float(np.sqrt(el * er))
        if corr < CONTRAFASE:
            out["audio_contrafase"] = round(corr, 2)
            mono = (izq - der) / 2.0
    return mono, out


def _db_audio(muestras):
    """Nivel (dBFS) de cada medio segundo de audio mono a 8 kHz."""
    paso = int(8000 * PASO_CALIDAD)
    n = len(muestras) // paso
    if n < 1:
        return []
    a = muestras[:n * paso].astype(np.float32).reshape(n, paso) / 32768.0
    rms = np.sqrt((a * a).mean(axis=1)) + 1e-6
    return [round(float(x), 1) for x in 20 * np.log10(rms)]


FPS_TEMBLOR = 10            # cuadros por segundo para medir el temblor (el pulso de la mano va de 2 a 10 Hz)
SUB = int(FPS_TEMBLOR * PASO_CALIDAD)     # 1 de cada 5 cuadros va a calidad y color (cada 0,5 s)


def _desplazamientos(previo, g):
    """Movimiento de camara (dx, dy en pixeles) entre cada par de cuadros seguidos, por correlacion de fase.
    previo: el ultimo cuadro del bloque anterior (o None). g: (n, h, w) en gris."""
    if previo is not None:
        g = np.concatenate([previo[None], g])
    if len(g) < 2:
        return np.zeros((0, 2), dtype=np.float32)
    n, h, w = g.shape
    ventana = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
    F = np.fft.rfft2((g - g.mean(axis=(1, 2), keepdims=True)) * ventana)
    R = F[1:] * np.conj(F[:-1])
    R /= np.abs(R) + 1e-9
    r = np.fft.irfft2(R, s=(h, w))
    m = r.reshape(n - 1, -1).argmax(axis=1)
    py, px = m // w, m % w
    k = np.arange(n - 1)

    def fino(c, a, b):                                # el pico entre pixeles (parabola por 3 puntos)
        den = a - 2 * c + b
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(np.abs(den) > 1e-9, 0.5 * (a - b) / np.where(den == 0, 1.0, den), 0.0)
    cx = r[k, py, px]
    dx = px + fino(cx, r[k, py, (px - 1) % w], r[k, py, (px + 1) % w])
    dy = py + fino(cx, r[k, (py - 1) % h, px], r[k, (py + 1) % h, px])
    dx = np.where(dx > w / 2, dx - w, dx)
    dy = np.where(dy > h / 2, dy - h, dy)
    return np.stack([dx, dy], axis=1).astype(np.float32)


def _temblor_de(desp):
    """Temblor de cada medio segundo: lo rapido y chico del movimiento (la mano), sin el paneo lento.
    En pixeles de un cuadro de 192 de ancho; mas de ~0,6 ya se nota."""
    d = np.asarray(desp, dtype=np.float32).reshape(-1, 2)
    if len(d) < 6:
        return []
    k = 9
    pad = np.pad(d, ((k // 2, k // 2), (0, 0)), mode="edge")
    suave = np.stack([np.convolve(pad[:, j], np.ones(k) / k, mode="valid") for j in range(2)], axis=1)
    rapido = np.linalg.norm(d - suave, axis=1)
    n = len(rapido) // SUB + (1 if len(rapido) % SUB else 0)
    return [round(float(np.sqrt((rapido[i * SUB:(i + 1) * SUB] ** 2).mean())), 2) for i in range(n)]


def _solo_temblor(ruta, dur, vertical=False, forma=None):
    """Temblor de un video ya medido con una version anterior (solo gris, sin color ni audio). (15-dic) La vertical a
    108x192, como en _medir_video: aplastada a 192x108 su temblor salía x1,85 (MEDIDO, e8/medir_v.py)."""
    W, H = forma or ((108, 192) if vertical else (192, 108))
    import rendimiento
    with rendimiento.decodificar(ruta) as acel:     # (7-dic) 4:2:2 / H.264 de 10 bits con NVDEC
        p = subprocess.Popen(["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "error"] + acel + ["-i", ruta,
                              "-map", "0:v:0", "-vf", "fps=%d,scale=%d:%d,format=gray" % (FPS_TEMBLOR, W, H),
                              "-f", "rawvideo", "pipe:1"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=SIN_VENTANA)
        reloj = threading.Timer(max(900.0, dur * 3.0), p.kill)
        reloj.start()
        desp, ultimo = [], None
        try:
            while True:
                buf = _leer_exacto(p.stdout, W * H * 100)
                n = len(buf) // (W * H)
                if n < 1:
                    break
                g = np.frombuffer(buf[:n * W * H], dtype=np.uint8).reshape(n, H, W).astype(np.float32) / 255.0
                desp.append(_desplazamientos(ultimo, g))
                ultimo = g[-1]
            p.wait(timeout=60)
        finally:
            reloj.cancel()
            if p.poll() is None:
                p.kill()
    return _temblor_de(np.concatenate(desp) if desp else [])


def _hdr():
    import hdr
    return hdr


def _hdr_lut():
    """(1-dic) True si se pueden convertir los videos HLG (esta el LUT de hdr.py)."""
    try:
        return _hdr().hay_lut()
    except Exception:
        return False


def _medir_video(ruta, dur, con_audio=True, vertical=False, hlg=False, canales=None, forma=None):
    """UNA sola lectura del video (a 10 cuadros por segundo, 192x108): temblor con todos los cuadros; calidad, color
    y tramos negros con uno de cada 5 (cada 0,5 s); y el audio. Lee por bloques: no se llena la memoria aunque el
    video dure una hora.
    (1.8.2, auditoria) vertical: 108x192. Antes un video de celular en vertical (1080x1920) se medía APLASTADO a
    192x108: los bordes salian inclinados (eje / giro: una toma derecha podia contar como torcida) y la nitidez mal."""
    W, H = forma or ((108, 192) if vertical else (192, 108))     # (mejora 1884) forma: _forma_medida
    tam = W * H * 3
    tmp = None
    # (1-dic) hlg: video HDR del iPhone, medido como entra a DaVinci (convertido a Rec.709 con el LUT de hdr.py)
    vf = "fps=%d,%s" % (FPS_TEMBLOR, _hdr().filtro(W, H, "bilinear")) if hlg else \
        "fps=%d,scale=%d:%d,format=rgb24" % (FPS_TEMBLOR, W, H)
    # (3-dic, la persona: «va muy trabado todo mi Windows»; MEDIDO: cada ffmpeg del análisis abría 77 hilos, 6 a la vez)
    # para 10 cuadros chicos por segundo bastan pocos hilos
    # (7-dic) los videos 4:2:2 / H.264 de 10 bits (FX30...) con NVDEC: con «auto» iban al procesador (rendimiento)
    import rendimiento
    deco = rendimiento.decodificar(ruta)
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "error", "-y", "-threads", "4", "-filter_threads", "1"] + \
        deco.__enter__() + ["-i", ruta, "-map", "0:v:0", "-vf", vf, "-f", "rawvideo", "pipe:1"]
    # (15-dic, mejora 883) con 2 canales se leen los dos (el nivel sale igual: ffmpeg -ac 1 es (L+R)/2, MEDIDO) para
    # ver un canal mudo o en contrafase; mono o más de 2 canales, como antes
    estereo = bool(con_audio and canales == 2 and _mejora(1883))
    if con_audio:
        fd, tmp = tempfile.mkstemp(suffix=".pcm")
        os.close(fd)
        cmd += ["-map", "0:a:0", "-ac", "2" if estereo else "1", "-ar", "8000", "-f", "s16le", tmp]
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=SIN_VENTANA,
                             cwd=_hdr().CARPETA if hlg else None)
    except BaseException:
        deco.__exit__(None, None, None)
        raise
    reloj = threading.Timer(max(900.0, dur * 3.0), p.kill)           # si ffmpeg se cuelga, no se cuelga el programa
    reloj.start()
    nit, bri, mov, color, negro = [], [], [], [], []
    desp, ultimo_g = [], None
    ultimo = None
    cuenta = 0
    vista = {}
    pesos = np.array((0.299, 0.587, 0.114), dtype=np.float32)
    entera = False
    try:
        while True:
            rutas.revisar_parada()                       # (23-dic) «Cancelar» corta también el video que se está leyendo
            buf = _leer_exacto(p.stdout, tam * 50)
            n = len(buf) // tam
            if n < 1:
                break
            todos = np.frombuffer(buf[:n * tam], dtype=np.uint8).reshape(n, H, W, 3).astype(np.float32) / 255.0
            gt = todos @ pesos
            desp.append(_desplazamientos(ultimo_g, gt))
            ultimo_g = gt[-1]
            sel = [i for i in range(n) if (cuenta + i) % SUB == 0]
            cuenta += n
            if not sel:
                continue
            f = todos[sel]
            n = len(sel)
            g = gt[sel]
            lap = g[:, 1:-1, 2:] + g[:, 1:-1, :-2] + g[:, 2:, 1:-1] + g[:, :-2, 1:-1] - 4 * g[:, 1:-1, 1:-1]
            nit += lap.reshape(n, -1).var(axis=1).tolist()
            for k, lista in _vista_cuadros(f, g, lap).items():
                vista.setdefault(k, []).extend(lista)
            bri += g.reshape(n, -1).mean(axis=1).tolist()
            previo = g[:1] if ultimo is None else ultimo[None]
            dif = np.abs(np.diff(np.concatenate([previo, g]), axis=0)).reshape(n, -1).mean(axis=1)
            mov += dif.tolist()
            ultimo = g[-1]
            chico = f.reshape(n, H // 2, 2, W // 2, 2, 3).mean(axis=(2, 4))
            c, ng = _color_cuadros(chico)
            color += c
            negro += ng.tolist()
        p.wait(timeout=60)
        entera = True
    finally:
        reloj.cancel()
        if p.poll() is None:
            p.kill()
        deco.__exit__(None, None, None)
        if tmp and not entera:                           # su sonido a medias no se queda en la carpeta temporal
            try:
                p.wait(5)
                os.remove(tmp)
            except (OSError, subprocess.TimeoutExpired):
                pass
    if not nit and con_audio:                            # la pista de audio no se pudo leer: solo la imagen
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass
        # (15-dic, auditoría de lo vertical) con su orientación y su HDR: antes este reintento medía una vertical
        # APLASTADA a 192x108 (y el HLG sin convertir) y la ficha decía «medida_vertical». MEDIDO con un video
        # vertical sin audio pedido con audio (e8/medir_v.py): nitidez x1,86 y temblor x1,85 de lo que es
        return _medir_video(ruta, dur, False, vertical, hlg, None, forma)
    todo_desp = np.concatenate(desp) if desp else []
    # (1.8.2) sin escalar: 1080x1920 a 108x192 tiene la MISMA densidad que 1920x1080 a 192x108 (10 px reales por px en
    # los dos ejes), asi que el temblor y el barrido quedan en las mismas unidades que los horizontales
    vista["pan"] = _barrido_de(todo_desp)
    res = {"calidad": [], "color": color, "oscuros": _tramos_negros(negro),
           "temblor": _temblor_de(todo_desp), "vista": vista}
    if nit:
        if len(mov) > 1:
            mov[0] = mov[1]
        res["calidad"] = _puntaje_calidad(nit, bri, mov)
    if tmp:
        try:
            muestras = np.fromfile(tmp, dtype=np.int16)
            if estereo:
                muestras, lados = _dos_canales(muestras)
                res.update(lados)
            res["audio"] = _db_audio(muestras)
        except Exception:
            res["audio"] = []
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
    else:
        res["audio"] = []
    return res


def _solo_audio(ruta, dur):
    """Nivel del audio (para videos medidos con la version anterior, sin volver a leer la imagen)."""
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "error", "-i", ruta, "-map", "0:a:0",
                          "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=SIN_VENTANA)
    reloj = threading.Timer(max(600.0, dur * 2.0), p.kill)
    reloj.start()
    try:
        datos = p.stdout.read()
        p.wait(timeout=60)
    finally:
        reloj.cancel()
        if p.poll() is None:
            p.kill()
    return _db_audio(np.frombuffer(datos[:len(datos) // 2 * 2], dtype=np.int16))


# ------------------------------------------------------------------ analisis de un archivo
# (15-dic, mejora 940 de las 1000) lo que la cámara ya deja en el EXIF y hoy no se guardaba (solo material nuevo:
# la foto ya está abierta, no cuesta nada). Las usarán el orden fino, el cuerpo de cada cámara, el plano y la ráfaga.
EXIF_EXTRA = {0x9291: "subseg", 0x9011: "zona_horaria", 0xA431: "serie", 0xA434: "lente", 0xA405: "focal35", 0x829D: "diafragma",
              0x829A: "exposicion", 0x8827: "iso", 0x9209: "flash", 0xA420: "id_imagen"}


def _exif_extra(ex, sub):
    out = {}
    for tag, k in EXIF_EXTRA.items():
        v = sub.get(tag)
        if v is None or v == "":
            continue
        try:
            if k == "flash":
                out[k] = bool(int(v) & 1)
            elif k in ("diafragma", "exposicion", "focal35"):
                out[k] = round(float(v), 5)
            elif k == "iso":
                out[k] = int(v[0] if isinstance(v, (tuple, list)) else v)
            else:
                s = str(v).strip("\x00 ").strip()
                if s:
                    out[k] = s[:60]
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            pass
    autor = str(ex.get(315) or "").strip("\x00 ").strip()
    if autor:
        out["autor"] = autor[:60]
    try:
        gps = ex.get_ifd(0x8825)
        if gps and gps.get(2):
            out["gps"] = True                        # solo si lo trae; la ubicación no se guarda
    except Exception:
        pass
    return out


# (15-dic, mejora 956) exportes «solo copyright» y apps que borran el EXIF: la hora de la toma sigue en el XMP
_XMP_FECHA = re.compile(rb'(?:xmp:CreateDate|photoshop:DateCreated|exif:DateTimeOriginal)(?:="|>)\s*'
                        rb'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?)')


def _hora_xmp(ruta):
    try:
        with open(ruta, "rb") as f:
            b = f.read(262144)
    except OSError:
        return None
    m = _XMP_FECHA.search(b)
    if not m:
        return None
    s = m.group(1).decode("ascii")
    dt = _fecha(s if len(s) > 16 else s + ":00")
    return dt if dt is not None and dt.year >= 2005 else None


def _parece_heic(ruta):
    """(15-dic, mejora 876) una foto HEIC con nombre .jpg (apps que pasan fotos del iPhone)."""
    try:
        with open(ruta, "rb") as f:
            b = f.read(12)
    except OSError:
        return False
    return b[4:8] == b"ftyp" and b[8:12] in (b"heic", b"heix", b"mif1", b"msf1", b"hevc", b"avif")


def _info_foto(ruta):
    d = {"hora": None, "origen_hora": "archivo", "horizontal": True, "brillo": 0.5}
    if Image is None:
        return d
    try:
        with Image.open(ruta) as im0:
            ex = im0.getexif()
            try:
                sub = ex.get_ifd(0x8769)
            except Exception:
                sub = {}
            dt = _fecha(sub.get(36867) or sub.get(36868) or ex.get(306))
            if dt:
                d["hora"], d["origen_hora"] = dt, "exif"
            modelo = " ".join(str(ex.get(t) or "").strip("\x00 ") for t in (271, 272)).strip()
            if modelo:
                d["camara"] = modelo[:40]
            if _mejora(1940):
                try:
                    d.update(_exif_extra(ex, sub))
                except Exception:
                    pass
            w0, h0 = im0.size                            # (15-dic) como se ve: con el giro del EXIF
            d["ancho_visto"], d["alto_visto"] = (h0, w0) if ex.get(274) in (5, 6, 7, 8) else (w0, h0)
            im0.draft("RGB", (320, 320))
            im = ImageOps.exif_transpose(im0).convert("RGB")
        im.thumbnail((256, 256))
        d["horizontal"] = im.width >= im.height
        if np is None:
            g = im.convert("L")
            d["brillo"] = round(sum(g.get_flattened_data()) / (255.0 * g.width * g.height), 3)
            return d
        a = np.asarray(im, dtype=np.float32) / 255.0
        g = a @ np.array((0.299, 0.587, 0.114), dtype=np.float32)
        d["brillo"] = round(float(g.mean()), 3)
        d["quemado"] = round(float(_quemado(a)), 3)
        lap = g[1:-1, 2:] + g[1:-1, :-2] + g[2:, 1:-1] + g[:-2, 1:-1] - 4 * g[1:-1, 1:-1]
        d["nitidez"] = round(float(lap.var()) * 1000, 4)
        p = np.asarray(im.convert("L").resize((9, 8), Image.BILINEAR), dtype=np.int16)
        d["dhash"] = "%016x" % int("".join("1" if b else "0" for b in (p[:, 1:] > p[:, :-1]).flatten()), 2)
        c, _ = _color_cuadros(a[None])
        d["color"] = c                                   # misma firma que los videos: sirve para clasificar por contenido
    except Exception as ex:                              # HEIC sin soporte, archivo raro: se usa igual, sin medidas
        d["aviso"] = str(ex)[:80]
        if "truncated" in str(ex) and _mejora(1877):     # (15-dic, mejora 877) media foto gris: la copia quedó a medias
            d["error"] = "foto cortada (la copia quedó a medias): vuelve a copiarla de la tarjeta"
        elif _parece_heic(ruta):                         # (mejora 876) el aviso dice qué es, no «cannot identify»
            d["aviso"] = "es una foto HEIC con nombre .jpg: expórtala como JPG"
        elif type(ex).__name__ == "UnidentifiedImageError" and _mejora(1877):    # (23-dic) la copia que quedó en puros
            d["error"] = "foto dañada (no se puede abrir): vuelve a copiarla de la tarjeta"     # ceros entraba como buena
    if d["hora"] is None and _mejora(1956):
        h = _hora_xmp(ruta)
        if h:
            d["hora"], d["origen_hora"], d["hora_de"] = h, "exif", "xmp"
    if d["hora"] is None:
        h = _hora_de_nombre(os.path.basename(ruta), mas=True)
        if h:
            d["hora"], d["origen_hora"] = h, "nombre"
    if d["hora"] is None or not d.get("camara"):
        # (4-dic) ya renombrada y sin EXIF: el nombre con que llegó va en su XMP (metadatos.campos_de)
        try:
            import metadatos
            original = _original_en_texto(metadatos.leer(ruta).get("comentario"))
        except Exception:
            original = None
        if original and original != os.path.basename(ruta):
            d["nombre_original"] = original
            h = _hora_de_nombre(original, mas=True) if d["hora"] is None else None
            if h:
                d["hora"], d["origen_hora"] = h, "nombre"
    return d


# (15-dic, mejora 1884 y la ficha «como se ve») «ancho» y «alto» son los del archivo, SIN girar (lo que ya leen los
# demás: tomando el mayor y el menor o solo en las horizontales); «ancho_visto» y «alto_visto» son los de la imagen como
# se ve —con su giro y sus píxeles no cuadrados—, para que nadie tenga que adivinar.
MEDIDA_CORTO = 108            # el lado corto del cuadro que se mide (un 1080 a 10 px por px; 16:9 -> 192 x 108)
MEDIDA_LARGO_MAX = 2.5        # la proporción más larga que se respeta al medir (una panorámica más larga, a esto)


def _sar(d):
    try:
        a, b = (float(x) for x in str(d.get("sar") or "1:1").split(":")[:2])
        return a / b if a > 0 and b > 0 else 1.0
    except (TypeError, ValueError):
        return 1.0


def _visto(d):
    """{"ancho_visto", "alto_visto"} de un video como se VE (girado y con sus píxeles no cuadrados), o {}."""
    try:
        w, h = float(d.get("ancho") or 0) * _sar(d), float(d.get("alto") or 0)
    except (TypeError, ValueError):
        return {}
    if w <= 0 or h <= 0:
        return {}
    if abs(int(float(d.get("rotacion") or 0))) % 180 == 90:
        w, h = h, w
    return {"ancho_visto": int(round(w)), "alto_visto": int(round(h))}


def _forma_medida(d):
    """(15-dic, mejora 1884; VISTO en la boda 14-nov: los celulares graban 2520x1080 y se medían aplastados a 192x108,
    cada píxel medido 13 de ancho y 10 de alto) (W, H) del cuadro que se mide, a la proporción de la toma como se ve:
    el lado corto a MEDIDA_CORTO (la misma densidad que un 16:9 a 192x108 y una vertical a 108x192, que no cambian).
    MEDIDO con una textura pareja de 2520x1080 y su recorte 16:9 (e8/medir_forma.py, T y Tc): nitidez 3,49 contra
    3,52 del recorte (aplastada daba 3,28, -7 %). Solo lo que se mida desde hoy. None = lo de siempre."""
    if not _mejora(1884):
        return None
    vis = _visto(d)
    if not vis:
        return None
    w, h = vis["ancho_visto"], vis["alto_visto"]
    prop = min(MEDIDA_LARGO_MAX, max(w, h) / float(min(w, h)))
    if abs(prop - 16.0 / 9.0) < 0.04 * 16.0 / 9.0:       # 16:9 (y 1920x1088): como siempre
        prop = 16.0 / 9.0
    largo = int(round(MEDIDA_CORTO * prop / 2.0)) * 2
    return (MEDIDA_CORTO, largo) if d.get("horizontal") is False else (largo, MEDIDA_CORTO)


def _info_video(ruta):
    r = _run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", ruta], 120)
    try:
        j = json.loads(r.stdout or "{}")
    except ValueError:
        j = {}
    fmt = j.get("format", {})
    streams = j.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")), None)
    if v is None:
        if "moov atom not found" in (r.stderr or ""):    # (15-dic, mejora 864) se cortó al grabar: el aviso lo dice
            raise ValueError("grabación cortada (batería o tarjeta llena): le falta el índice; la cámara suele "
                             "repararla al volver a meter la tarjeta")
        raise ValueError("no tiene imagen (¿archivo dañado o solo audio?)")
    tags = {k.lower(): val for k, val in (fmt.get("tags") or {}).items()}
    num, _, den = (v.get("avg_frame_rate") or v.get("r_frame_rate") or "24/1").partition("/")
    try:
        fps = float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    if not 1 <= fps <= 240:
        num, _, den = (v.get("r_frame_rate") or "24/1").partition("/")
        try:
            fps = float(num) / float(den or 1)
        except (ValueError, ZeroDivisionError):
            fps = 24.0
        fps = fps if 1 <= fps <= 240 else 24.0
    rot = 0
    for sd in v.get("side_data_list") or []:
        try:
            rot = int(float(sd.get("rotation", rot) or 0))
        except (TypeError, ValueError):
            pass
    try:
        rot = rot or int((v.get("tags") or {}).get("rotate", 0) or 0)
    except ValueError:
        pass
    # hora local: iPhone (trae zona horaria) > DJI / Pixel / Samsung (nombre) > hora de la camara > fecha del archivo
    hora, origen = None, "archivo"
    if tags.get("com.apple.quicktime.creationdate"):
        hora, origen = _fecha(tags["com.apple.quicktime.creationdate"]), "iphone"
    if hora is None:
        m = re.search(r"DJI_(\d{14})", os.path.basename(ruta))
        if m:
            try:
                hora, origen = datetime.datetime.strptime(m.group(1), "%Y%m%d%H%M%S"), "dji"
            except ValueError:
                hora = None
    if hora is None:
        h = _hora_de_nombre(os.path.basename(ruta), mas=True)
        if h:
            hora, origen = h, "nombre"
    # (4-dic) ya renombrado: la hora del celular está en el nombre con que llegó, que va en sus metadatos
    original = _original_en_texto(tags.get("comment") or tags.get("description"))
    if hora is None and original:
        h = _hora_de_nombre(original, mas=True)
        if h:
            hora, origen = h, "nombre"
    if hora is None and tags.get("creation_time"):
        hora, origen = _fecha(tags["creation_time"]), "camara"
        if hora is not None and hora.year < 2005:        # reloj de la camara sin poner
            hora, origen = None, "archivo"
    try:
        dur = float(fmt.get("duration") or v.get("duration") or 0)
    except ValueError:
        dur = 0.0
    modelo = (tags.get("com.apple.quicktime.model") or tags.get("model") or tags.get("com.android.model") or "").strip()
    d = {"hora": hora, "origen_hora": origen, "dur": dur, "fps": round(fps, 3),
         "ancho": v.get("width"), "alto": v.get("height"), "rotacion": rot,
         "audio_pista": any(s.get("codec_type") == "audio" for s in streams),
         "horizontal": (v.get("width") or 16) >= (v.get("height") or 9) if abs(rot) % 180 == 0
         else (v.get("height") or 9) >= (v.get("width") or 16)}
    d.update(_visto(dict(d, sar=v.get("sample_aspect_ratio"))))
    codificador = str(tags.get("encoder") or "").strip()
    if not modelo and codificador.upper().startswith("DJI"):
        modelo = codificador
    marca, comercial = _marca_de(tags)
    if marca and _mejora(2341):                      # (17-dic) el celular que grabó, aunque no diga el modelo
        d["marca"] = marca
        if comercial:
            d["modelo_nombre"] = comercial
        if not modelo:
            modelo = marca
    if modelo:
        d["camara"] = modelo[:40]
    # (1.9.3) video HDR (iPhone y celulares nuevos graban HLG / Dolby Vision de fabrica). (1-dic) El HLG entra convertido
    # a Rec.709 (hdr.py: Input LUT en DaVinci y medido convertido); el PQ todavia no: se avisa (_clasificar)
    hdr = {"arib-std-b67": "HLG", "smpte2084": "PQ"}.get(str(v.get("color_transfer") or "").lower())
    if hdr:
        d["hdr"] = hdr
    # dron aunque el archivo se haya renombrado o este en VIDEOS: DJI lo escribe en el archivo (no las camaras de mano
    # de DJI: Osmo, Pocket, Action, Ronin)
    if codificador.upper().startswith("DJI"):
        d["es_dron"] = not re.search(DJI_DE_MANO, codificador, re.I)
    # (4-dic) el nombre con que llego, del propio archivo (metadatos.campos_de lo escribe al renombrar): con el, la
    # camara (_camara) y la confianza en la hora del telefono (_conf) no dependen de la lista de renombres
    if original and original != os.path.basename(ruta):
        d["nombre_original"] = original
    if _mejora(1954):
        try:
            d.update(_ffprobe_extra(fmt, streams, v, tags))
        except Exception:
            pass
    return d


# (15-dic, mejoras 954 y 944 de las 1000) lo que ffprobe ya trae y no se guardaba (solo material nuevo: la misma llamada).
# Lo usarán el rango y los primarios de color, el entrelazado, los píxeles no cuadrados, el timecode, la cámara lenta
# grabada (fps_captura), el video reenviado (bitrate, codificador) y el audio corrido (audio_dur contra video_dur).
_FFPROBE_V = (("color_range", "rango"), ("color_primaries", "primarios"), ("color_transfer", "transferencia"),
              ("color_space", "matriz"), ("pix_fmt", "pix_fmt"), ("field_order", "orden_campos"),
              ("sample_aspect_ratio", "sar"), ("profile", "perfil_codec"),
              ("codec_name", "codec"))         # (17-dic, mejora 2335) el códec, para la ficha (tecnica)
_FFPROBE_TAGS = (("com.android.capture.fps", "fps_captura"), ("com.apple.quicktime.camera.lens_model", "lente"),
                 ("com.apple.quicktime.camera.focal_length.35mm_equivalent", "focal35"),
                 ("com.apple.quicktime.full-frame-rate-playback-intent", "velocidad_plena"))


# (17-dic, mejora 2341, la persona: «sigue puliendo… metadatos… todo más detallado») VISTO en la XV del 13-dic: 26 de los
# 36 videos quedaron SIN cámara (los Samsung no escriben el modelo, solo «com.samsung.android.utc_offset»: se juntaban con
# cualquier otra cámara sin nombre para corregir el reloj) y el Xiaomi salía «25080RABDG» aunque el archivo dice
# «REDMI Note 15 Pro 5G». Solo material nuevo (es la misma llamada a ffprobe: lo ya analizado no se vuelve a leer).
_MARCAS_TAG = (("com.android.manufacturer", None), ("com.apple.quicktime.make", None), ("make", None),
               ("com.samsung.android.", "Samsung"), ("com.xiaomi.", "Xiaomi"), ("com.huawei.", "Huawei"),
               ("com.motorola.", "Motorola"), ("com.oneplus.", "OnePlus"), ("com.oppo.", "OPPO"), ("com.vivo.", "vivo"))
_COMERCIAL_TAG = ("com.xiaomi.product.marketname", "com.android.product.marketname", "com.huawei.product.marketname",
                  "com.oplus.product.marketname")


def _marca_de(tags):
    """(marca, nombre comercial) del celular por las etiquetas del archivo: («Xiaomi», «REDMI Note 15 Pro 5G»),
    («Samsung», None) o (None, None)."""
    marca = None
    for k, fija in _MARCAS_TAG:
        if fija is None:
            val = str(tags.get(k) or "").strip()
            if val:
                marca = val[:24]
                break
        elif any(t.startswith(k) for t in tags):
            marca = fija
            break
    comercial = next((str(tags[k]).strip()[:40] for k in _COMERCIAL_TAG if str(tags.get(k) or "").strip()), None)
    if marca and marca.lower() in ("samsung", "xiaomi", "apple", "google", "motorola", "huawei", "oneplus", "oppo"):
        marca = marca.capitalize() if marca.lower() not in ("oneplus", "oppo") else {"oneplus": "OnePlus",
                                                                                       "oppo": "OPPO"}[marca.lower()]
    return marca, comercial


def nombre_camara(item):
    """(mejora 2341) La cámara para leer: «REDMI Note 15 Pro 5G», «Samsung», «DJI NEO2», «iPhone 15 Pro»; None sin
    ninguna."""
    cam, marca, com = item.get("camara"), item.get("marca"), item.get("modelo_nombre")
    if cam:                                      # el EXIF junta Make y Model: «Canon Canon EOS Rebel T7»
        cam = re.sub(r"^(\S+)\s+\1\b", r"\1", str(cam), flags=re.I)
    if com:
        return com if not marca or marca.lower() in com.lower() or com.upper().startswith("REDMI") else \
            "%s %s" % (marca, com)
    if cam and marca and marca.lower() not in str(cam).lower() and \
            not str(cam).lower().startswith(("iphone", "ipad", "pixel", "galaxy", "redmi", "poco", "moto")):
        return "%s %s" % (marca, cam)
    return cam or marca


def _ffprobe_extra(fmt, streams, v, tags):
    out = {}
    for k, campo in _FFPROBE_V:
        val = v.get(k)
        if val not in (None, "") and str(val) not in ("unknown", "N/A", "0:1"):
            out[campo] = str(val)[:24]
    try:
        out["bitrate"] = int(fmt.get("bit_rate") or v.get("bit_rate"))
    except (TypeError, ValueError):
        pass
    tc = next((str(s["tags"]["timecode"]) for s in [v] + streams if (s.get("tags") or {}).get("timecode")), None)
    if tc or tags.get("timecode"):
        out["tc"] = (tc or str(tags["timecode"]))[:16]
    vt = v.get("tags") or {}
    if tags.get("encoder"):
        out["codificador"] = str(tags["encoder"]).strip()[:40]
    if vt.get("handler_name"):
        out["handler"] = str(vt["handler_name"]).strip()[:40]
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    for s, campo in ((v, "video_dur"), (a, "audio_dur")):
        try:
            out[campo] = round(float(s.get("duration")), 3)
        except (AttributeError, TypeError, ValueError):
            pass
    if a is not None and a.get("channels"):
        out["audio_canales"] = int(a["channels"])
    for k, campo in _FFPROBE_TAGS:
        val = tags.get(k)
        if val in (None, ""):
            continue
        try:
            out[campo] = float(val) if campo in ("fps_captura", "focal35") else \
                int(val) if campo == "velocidad_plena" else str(val).strip()[:40]
        except (TypeError, ValueError):
            pass
    if tags.get("com.apple.quicktime.location.iso6709") or tags.get("location"):
        out["gps"] = True                               # solo si lo trae; la ubicación no se guarda
    return out


_CODECS = {"hevc": "H.265", "h264": "H.264", "prores": "ProRes", "av1": "AV1", "vp9": "VP9", "mpeg4": "MPEG-4",
           "dnxhd": "DNxHR"}


def tecnica(d):
    """(17-dic, mejora 2335, la persona: «mejora más detalles del análisis») Lo técnico REAL de un video, leído por
    ffprobe al analizarlo (solo lo que trae: el material de antes del 15-dic no tiene códec ni bits): «H.265 10 bits»,
    «100 Mbps», «HLG», «grabada a 120p» (Android: el archivo dice 30), «cámara lenta» (90p o más), «sin audio»."""
    out = []
    codec = _CODECS.get(str(d.get("codec") or "").lower(), "")
    m = re.search(r"(\d+)(?:le|be)$", str(d.get("pix_fmt") or ""))
    bits = int(m.group(1)) if m else (8 if str(d.get("pix_fmt") or "").startswith(("yuv420p", "yuvj420p", "nv12")) else 0)
    if codec or bits:
        out.append(" ".join(x for x in (codec, "%d bits" % bits if bits else "") if x))
    try:
        mbps = float(d.get("bitrate") or 0) / 1e6
    except (TypeError, ValueError):
        mbps = 0.0
    if mbps >= 0.5:
        out.append("%d Mbps" % max(1, round(mbps)))
    if d.get("hdr") in ("HLG", "PQ"):
        out.append(str(d["hdr"]))
    try:
        fps, fc = float(d.get("fps") or 0), float(d.get("fps_captura") or 0)
    except (TypeError, ValueError):
        fps, fc = 0.0, 0.0
    if fps > 0 and fc > fps * 1.5:
        out.append("grabada a %dp" % round(fc))
    elif fps >= 90:
        out.append("cámara lenta")
    if d.get("audio_pista") is False:
        out.append("sin audio")
    return out


def ficha(d, exif=False):
    """(3-dic) Lo medido de un archivo en una línea corta y real: «1920x1080 · 30p · 0:12 · iPhone 14 Plus · nítida 81 %
    · firme» (o «tiembla 3 s», «2 s oscuros», «no se pudo leer»). Para la pantalla de trabajo."""
    if d.get("error"):
        return "no se pudo leer"
    p = []
    if d.get("ancho") and d.get("alto"):
        p.append("%dx%d" % (int(d["ancho"]), int(d["alto"])))
    if d.get("tipo") != "foto":
        if d.get("fps"):
            p.append("%dp" % round(float(d["fps"])))
        dur = float(d.get("dur") or 0)
        if dur:
            p.append("%d:%02d" % (int(dur) // 60, int(dur) % 60))
        if d.get("dur_archivo"):                 # (mejora 2670)
            p.append("la imagen se acaba ahí: el archivo dice %d s" % float(d["dur_archivo"]))
    if d.get("camara"):
        p.append(" ".join(dict.fromkeys(str(d["camara"]).split()))[:24])   # «Canon Canon EOS» -> «Canon EOS»
    exacta = _mejora(2335)
    cal = [float(x) for x in (d.get("calidad") or []) if isinstance(x, (int, float))]
    if cal:
        # (17-dic, mejora 2335, la persona: «datos más precisos y reales en el análisis») en un video no es la nitidez:
        # es la CALIDAD de cada medio segundo (nitidez contra sus propios mejores momentos × luz × firmeza,
        # _puntaje_calidad); decía «nítida» y la pantalla «Nitidez»
        p.append(("calidad %d %%" if exacta and d.get("tipo") != "foto" else "nítida %d %%")
                 % round(100 * sum(cal) / len(cal)))
    tem = [float(x) for x in (d.get("temblor") or []) if isinstance(x, (int, float))]
    if tem:
        malos = sum(1 for x in tem if x > 2.6) * 0.5      # medios segundos con más temblor del que se arregla
        p.append("tiembla %.0f s" % malos if malos >= 1 else "firme")
    osc = d.get("oscuros") or []
    if osc:
        # (mejora 2335) «oscuros» son TRAMOS [desde, hasta] (_tramos_negros): se contaban los tramos x 0,5 s (un tramo
        # negro de 40 s decía «1 s oscuros»); ahora los segundos de verdad
        tramos = [x for x in osc if isinstance(x, (list, tuple)) and len(x) == 2]
        seg = sum(max(0.0, float(b) - float(a)) for a, b in tramos) if exacta and tramos else len(osc) * 0.5
        p.append("%d s oscuros" % max(1, round(seg)))
    if exacta and d.get("tipo") != "foto":
        p += tecnica(d)
    elif exacta and exif and d.get("tipo") == "foto":
        # (mejora 2335) la exposición de la foto (f/, 1/x, ISO, mm) también al analizarla, no solo en el repaso: se lee
        # la cabecera (una de cada 25 fotos se enseña: _analizar, «uno»)
        p += _exif_toma(d.get("ruta") or "")[2]
    luz = luz_pct(d)                                  # (7-dic) como en el ejemplo: la luz medida y la hora de la toma
    if luz is not None:
        p.append("luz %d %%" % luz)
    hora = str(d.get("hora") or "")
    if len(hora) >= 16 and hora[10] == "T":
        p.append("hora " + hora[11:16])
    return " · ".join(p) or d.get("tipo", "")


# (7-dic, la persona: «pule más las animaciones de analizar ya que no es igual al ejemplo») Con el material YA ANALIZADO
# no se medía nada y la pantalla de trabajo se quedaba con el muro quieto, sin microanálisis. Como en el ejemplo (la
# propuesta 4), unas fichas REALES pasan en grande: lo mejor de cada momento y, si las hay, fotos que quedan fuera por lo
# medido, con su tamaño, cámara, exposición, hora y momento, nitidez (con el mínimo) y luz. La nitidez de una foto se
# cuenta como build_trailers.veredicto_foto (60 = la mediana del evento) y sus reglas son las de _foto_mala.
MEDIDOS = {"n": 0}            # cuántos archivos midió el último analizar() (0 = todo venía ya analizado)
REPASO_N = 6
FOTO_BLANDA = 0.25            # = build_trailers.FOTO_BLANDA (menos de esta parte de la mediana: desenfocada o movida)
FOTO_OSCURA = 0.18            # = build_trailers.BRILLO_MIN_INTRO
FOTO_QUEMADA = 0.20           # = build_trailers.FOTO_QUEMADA


def luz_pct(d):
    """La luz media medida (0-100) o None."""
    c = [float(x[0]) for x in d.get("color") or [] if isinstance(x, (list, tuple)) and x]
    if c:
        return int(round(100 * sum(c) / len(c)))
    return int(round(100 * float(d["brillo"]))) if d.get("brillo") is not None else None


def mediana_fotos(items):
    """La nitidez mediana de las fotos (la de build_trailers._juzgar_fotos) o 0."""
    nit = sorted(float(d["nitidez"]) for d in items if d.get("tipo") == "foto" and d.get("nitidez") is not None)
    return nit[len(nit) // 2] if nit else 0.0


def nitidez_pct(d, mediana):
    """La nitidez 0-100: la de cada medio segundo de un video; la de una foto contra la mediana del evento (60)."""
    if d.get("tipo") == "foto":
        if mediana > 0 and d.get("nitidez") is not None:
            return min(100, int(round(60.0 * float(d["nitidez"]) / mediana)))
        return None
    cal = [float(x) for x in (d.get("calidad") or []) if isinstance(x, (int, float))]
    return int(round(100 * sum(cal) / len(cal))) if cal else None


def _foto_mala(d, mediana):
    """El motivo por el que una foto no entra (las reglas de build_trailers._foto_mala) o None."""
    return motivo_foto(d, mediana)


# (14-dic, la persona: «mejora el análisis de detección de descarte de fotos buenas y malas») MEDIDO en las 394 fotos de
# la boda 14-nov: de las 12 que quedaban fuera por un defecto, 11 eran buenas. Los ojos cerrados eran de una cara CHICA
# que no es la de la foto (un invitado al fondo en EL BESO del pasillo, el oficiante en los votos, los muñequitos del
# pastel: gestos.py juzga la más grande que ve, y los novios de perfil o de espaldas no los ve); «oscura» era el retrato
# del novio en clave baja con la cara bien iluminada; «luces reventadas», los novios con el vestido blanco (lo blanco es
# el vestido, la cara bien). De los 10 «ojos cerrados» de todo el evento, solo la novia en el maquillaje tenía la cara
# grande (0,187 del lado corto; los del fondo 0,05-0,10; el oficiante leyendo 0,138, ese sigue fuera).
CARA_MANDA = 0.12             # la cara que decide los ojos mide esto del lado corto de la foto: si no, no cuenta
CARA_VISTA = 0.04             # una cara desde este tamaño dice si la luz de la foto está bien (oscura / reventada)
LUZ_CARA_MIN = 0.35           # la cara con esta luz media (0-1) o más: la foto no es «oscura» (clave baja)
CARA_REVENTADA = 0.10         # parte de la cara blanca del todo desde la que la cara también está reventada
QUEMADO_TOPE = 0.60           # con esta parte de la foto reventada, fuera aunque la cara esté bien


def _cara_rel(d, m=None):
    """El tamaño (0-1 del lado corto de la foto) de la cara que decide su mirada, o None si no se guardó."""
    m = m if m is not None else (d.get("mirada") or {})
    caja = m.get("caja")
    try:
        return float(caja[3] if d.get("horizontal", True) else caja[2])
    except (TypeError, ValueError, IndexError):
        return None


def cara_manda(d, m=None):
    """(14-dic) Los ojos o el foco de esta cara deciden la foto: es grande (CARA_MANDA). Sin su caja, como antes: sí."""
    r = _cara_rel(d, m)
    return r is None or r >= CARA_MANDA


def ojos_cerrados(d):
    m = d.get("mirada") or {}
    return m.get("ojos") == "cerrados" and cara_manda(d, m)


def luz_cara(d):
    """(luz media 0-1, parte blanca del todo) de la cara que decide la mirada, o None. Se mide la primera vez que hace
    falta (solo las fotos oscuras o reventadas: unas pocas por evento) y queda en d["luz_cara"]."""
    if "luz_cara" in d:
        return d["luz_cara"]
    r = None
    caja = (d.get("mirada") or {}).get("caja")
    rel = _cara_rel(d)
    if caja and rel is not None and rel >= CARA_VISTA and Image is not None and np is not None:
        try:
            with Image.open(d["ruta"]) as im0:
                im0.draft("RGB", (640, 640))
                im = ImageOps.exif_transpose(im0).convert("L")
            w, h = im.size
            c = im.crop((int(caja[0] * w), int(caja[1] * h), int((caja[0] + caja[2]) * w) + 1,
                         int((caja[1] + caja[3]) * h) + 1))
            a = np.asarray(c, dtype=np.float32) / 255.0
            if a.size:
                r = [round(float(a.mean()), 3), round(float((a > 0.97).mean()), 3)]
        except Exception:
            r = None
    d["luz_cara"] = r
    return r


def motivo_foto(d, mediana, oscura=None, quemada=None, blanda=None):
    """(14-dic) El motivo por el que una foto no entra, o None: la regla de las fotos de analizar_material y de
    build_trailers (cada uno con sus umbrales)."""
    oscura = FOTO_OSCURA if oscura is None else oscura
    quemada = FOTO_QUEMADA if quemada is None else quemada
    blanda = FOTO_BLANDA if blanda is None else blanda
    m = d.get("mirada") or {}
    if ojos_cerrados(d):
        return "ojos cerrados"
    if m.get("borrosa") and cara_manda(d, m):
        return "cara fuera de foco"
    if mediana > 0 and d.get("nitidez") is not None and float(d["nitidez"]) < blanda * mediana:
        return "desenfocada o movida"
    if float(d.get("brillo", 0.5) if d.get("brillo") is not None else 0.5) < oscura:
        lc = luz_cara(d)
        if not (lc and lc[0] >= LUZ_CARA_MIN):
            return "oscura"
    q = float(d.get("quemado") or 0.0)
    if q >= quemada:
        lc = luz_cara(d) if q < QUEMADO_TOPE else None
        if not (lc and lc[1] < CARA_REVENTADA):
            return "luces reventadas"
    return None


def _exif_toma(ruta):
    """(ancho, alto, ["f/3.5", "1/200", "ISO 200", "18 mm"]) de una foto, leyendo solo su cabecera; (0, 0, []) si no."""
    try:
        from PIL import Image
        with Image.open(ruta) as im:
            w, h = im.size
            ex = im.getexif()
            sub = ex.get_ifd(0x8769) if hasattr(ex, "get_ifd") else {}
            if ex.get(274) in (5, 6, 7, 8):                # de lado: se ve al revés de como se guardó
                w, h = h, w
    except Exception:
        return 0, 0, []

    def num(v):
        try:
            return float(v[0]) / float(v[1]) if isinstance(v, tuple) else float(v)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            return 0.0
    out = []
    f = num(sub.get(33437))
    if f > 0:
        out.append(("f/%.1f" % f).replace(".0", ""))
    t = num(sub.get(33434))
    if t > 0:
        out.append("1/%d" % round(1.0 / t) if t < 0.5 else ("%.1f s" % t).replace(".0", "").replace(".", ","))
    iso = sub.get(34855)
    iso = iso[0] if isinstance(iso, (tuple, list)) and iso else iso
    if isinstance(iso, int) and iso > 0:
        out.append("ISO %d" % iso)
    mm = num(sub.get(37386))
    if mm > 0:
        out.append("%d mm" % round(mm))
    return w, h, out


def ficha_repaso(d, mediana, motivo=None):
    """La ficha del repaso: la de siempre con lo que el ejemplo enseña de más (tamaño y exposición de la foto, su
    nitidez con el mínimo, el momento y el veredicto de las reglas de las fotos)."""
    p = ficha(d).split(" · ")
    if d.get("tipo") == "foto":
        w, h, expo = _exif_toma(d.get("ruta") or "")
        if w and h and not re.match(r"^\d+x\d+$", p[0]):
            p.insert(0, "%dx%d" % (w, h))
        nit = nitidez_pct(d, mediana)
        en = next((i for i, x in enumerate(p) if x.startswith("luz ")), len(p))
        p[en:en] = expo + (["nítida %d %%" % nit, "mín %d %%" % round(60 * FOTO_BLANDA)] if nit is not None else [])
    if d.get("momento"):
        en = next((i for i, x in enumerate(p) if x.startswith("hora ")), -1)
        if en >= 0:
            p[en] += " → " + str(d["momento"]).capitalize()
    if motivo:
        p.append("fuera: " + motivo)
    elif d.get("tipo") == "foto":
        p.append("sirve: nítida y con luz")
    return " · ".join(x for x in p if x)


def repaso(analisis, log, n=REPASO_N):
    """Con el material ya analizado, unas fichas reales en grande (ver arriba): lo mejor de cada momento (fotos y
    videos alternados) y hasta 2 fotos que quedan fuera, como en el ejemplo (buena, fuera, buena, buena, fuera,
    buena). Las líneas son las del análisis («n/total  ARCHIVO | ficha»). Devuelve cuántas dijo."""
    items = [d for d in analisis.get("items") or [] if not d.get("descartar") and not d.get("error") and d.get("ruta")]
    if len(items) < 3:
        return 0
    orden = {id(d): k for k, d in enumerate(sorted(items, key=lambda d: str(d.get("hora") or "")))}
    med = mediana_fotos(items)

    def nota(d):
        v = [float(x) for x in ((d.get("ia_tomas") or {}).get("nota") or []) if isinstance(x, (int, float))]
        return max(v) if v else 0.0
    malas = [(d, _foto_mala(d, med)) for d in items if d.get("tipo") == "foto"]
    malas = [x for x in malas if x[1]]
    buenas_fotos = len([d for d in items if d.get("tipo") == "foto"]) - len(malas)
    if buenas_fotos < max(24, (buenas_fotos + len(malas)) // 2):    # como build_trailers: muy pocas, se usan todas
        malas = []
    # primero lo que se VE (desenfocada, ojos cerrados), una de cada motivo
    pref = ("desenfocada o movida", "ojos cerrados", "cara fuera de foco", "oscura", "luces reventadas")
    malas.sort(key=lambda x: (pref.index(x[1]) if x[1] in pref else 9, -nota(x[0])))
    fuera, vistos = [], set()
    for d, m in malas:
        if m not in vistos and len(fuera) < 2:
            vistos.add(m)
            fuera.append((d, m))
    mal = {id(d) for d, _ in malas}
    momentos = list(dict.fromkeys(str(d.get("momento") or "") for d in sorted(items, key=lambda d: orden[id(d)])))
    buenas = []
    for k in range(n * 2):                               # foto y video alternados, un momento tras otro
        mom = momentos[(k // 2) % max(1, len(momentos))]
        tipo_f = k % 2 == 0
        cand = [d for d in items if str(d.get("momento") or "") == mom and (d.get("tipo") == "foto") == tipo_f
                and id(d) not in mal and d not in buenas and nitidez_pct(d, med) is not None]
        if cand:
            buenas.append(max(cand, key=nota))
        if len(buenas) >= n - len(fuera):
            break
    seq = list(buenas)
    for pos, (d, m) in zip((1, 4), fuera):
        seq.insert(min(pos, len(seq)), d)
    motivo = {id(d): m for d, m in fuera}
    for d in seq[:n]:
        _pagina("anotar", d, log)
        log("  %d/%d  %s | %s" % (orden[id(d)] + 1, len(items), d["nombre"], ficha_repaso(d, med, motivo.get(id(d)))))
    return len(seq[:n])


def _dicho(texto):
    """(22-dic, mejora 2551) Lo que la IA dice de una toma, para la ventana: en una XV no hay novios (metadatos)."""
    try:
        import metadatos
        return metadatos.sin_novios(texto)
    except Exception:
        return str(texto)


def repaso_ia(analisis, log, n=3):
    """(7-dic) Con todo ya visto por la IA, lo que dijo de unas tomas (la más bella de cada momento, los videos primero)
    pasa por la pantalla de trabajo («IA y oído», modo «ia» de Trabajo.qml) con las MISMAS líneas que manda la IA al
    mirar. (22-dic) Y a las escenas de esa página, lo que la IA y el oído ya saben de TODOS los videos."""
    items = [d for d in analisis.get("items") or [] if (d.get("ia") or {}).get("escena") and not d.get("descartar")]
    if not items:
        return 0

    def belleza(d):
        try:
            return float((d.get("ia") or {}).get("belleza") or 0)
        except (TypeError, ValueError):
            return 0.0
    elegidos, momentos = [], set()
    for d in sorted(items, key=lambda d: (d.get("tipo") == "foto", -belleza(d))):     # los videos traen cuadros y sonido
        m = str(d.get("momento") or (d.get("ia") or {}).get("momento") or "")
        if m not in momentos:
            momentos.add(m)
            elegidos.append(d)
        if len(elegidos) >= n:
            break
    elegidos.sort(key=lambda d: str(d.get("hora") or ""))
    log("Viendo cada toma con la IA: ya vio %d; lo que dijo de %d" % (len(items), len(elegidos)))
    _pagina("anotar_repaso", analisis.get("items") or [], log)      # solo datos para la página: no van al registro
    for k, d in enumerate(elegidos, 1):
        log("  IA %d/%d  %s: %s" % (k, len(elegidos), d["nombre"], _dicho(d["ia"]["escena"])[:200]))
    return len(elegidos)


ABRE_FFMPEG = ("h264", "hevc", "mpeg4", "mpeg2video", "mjpeg", "prores", "dnxhd", "vp8", "vp9")


def _sale_cuadro(ruta, t):
    """¿Se abre algún cuadro del video desde el segundo t? Con el procesador: la tarjeta puede estar llena."""
    try:
        return bool(subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2", "-ss", "%.2f" % t, "-i", ruta, "-map",
             "0:v:0", "-frames:v", "1", "-vf", "scale=64:36,format=gray", "-f", "rawvideo", "pipe:1"], capture_output=True,
            timeout=120, creationflags=SIN_VENTANA).stdout)
    except subprocess.TimeoutExpired:
        return True                              # en la duda, como antes


def _hasta_donde_se_ve(d, ruta):
    """(23-dic, mejora 2670; VISTO con un video cuya copia quedó a medias: el índice y el largo están, y de ahí en
    adelante son ceros) Entraba como toma buena de 12 s aunque solo se vieran 4, o nada: planos negros, y cada análisis la
    volvía a mirar. Sin un cuadro que abrir, error: se dice y no se usa. Si la imagen se acaba 2 s o más antes, dura lo
    que se ve. MEDIDO en 155 videos de 3 eventos: la diferencia normal no llega a medio segundo. Solo con lo que ffmpeg
    sabe abrir (un RAW de cine sigue como antes) y solo si tampoco sale un cuadro pidiéndolo aparte."""
    dur, visto = d["dur"], len(d.get("calidad") or []) * PASO_CALIDAD
    if d.get("codec") not in ABRE_FFMPEG or (visto and dur - visto < 2.0) or not _mejora(2670):
        return
    if any(_sale_cuadro(ruta, x) for x in ([visto + (dur - visto) * k for k in (0.25, 0.5, 0.75)] if visto else
                                           (0.0, dur * 0.25, dur * 0.5))):
        return
    if not visto or not os.path.isfile(ruta):
        raise ValueError("no se ve nada (la copia quedó a medias): vuelve a copiarlo de la tarjeta" if os.path.isfile(ruta)
                         else "la memoria se soltó mientras se leía")
    d["dur_archivo"], d["dur"] = dur, max(PASO_CALIDAD, visto - PASO_CALIDAD)
    d["dur_fecha"] = int(os.path.getmtime(ruta))         # copiado otra vez (mismo nombre y tamaño): se mide de nuevo
    if d.get("video_dur"):
        d["video_dur"] = d["dur"]


def _copiado_otra_vez(d, ruta):
    """(mejora 2670) ¿Al video que estaba cortado le cambió la fecha? Lo volvieron a copiar: ya puede estar entero."""
    try:
        return bool(d.get("dur_archivo")) and d.get("dur_fecha") != int(os.path.getmtime(ruta))
    except OSError:
        return False


def _analizar_archivo(tipo, ruta, previo=None):
    """Mide un archivo. previo: lo medido por una version anterior (se completa sin repetir lo caro)."""
    st = os.stat(ruta)
    d = {"tipo": tipo, "ruta": ruta, "nombre": os.path.basename(ruta), "v": VERSION}
    if tipo == "foto":
        d.update(_info_foto(ruta))
    else:
        d.update(_info_video(ruta))
        dron = d.pop("es_dron", None)                    # lo que dice el archivo manda sobre el nombre y la carpeta
        if dron is True:
            d["tipo"] = "dron"
        elif dron is False and tipo == "dron":           # camara de mano de DJI (Osmo, Pocket): se llama DJI_ pero no vuela
            d["tipo"] = "video"
        if d["dur"] <= 0:
            raise ValueError("no se pudo leer la duración (¿archivo incompleto?)")
        if np is not None:
            vertical = d.get("horizontal") is False
            # (1.8.2) un vertical medido aplastado (antes) se mide otra vez; lo demas de antes se reusa. (1-dic) Y un
            # HDR medido sin convertir (plano): la imagen se mide otra vez, ya convertida a Rec.709 (hdr.py)
            hlg = d.get("hdr") == "HLG" and _hdr_lut()
            if previo and previo.get("calidad") is not None and previo.get("color") is not None \
                    and (previo.get("vista") or {}).get("capa") is not None \
                    and not (vertical and not previo.get("medida_vertical")) \
                    and not (hlg and not previo.get("en709")):
                d["vista"] = previo["vista"]
                for k in ("calidad", "color", "oscuros"):
                    d[k] = previo.get(k) or []
                d["audio"] = previo["audio"] if previo.get("audio") is not None else \
                    (_solo_audio(ruta, d["dur"]) if d["audio_pista"] else [])
                d["temblor"] = previo["temblor"] if previo.get("temblor") is not None else \
                    _solo_temblor(ruta, d["dur"], vertical, _forma_medida(d))
            else:
                forma = _forma_medida(d)
                d.update(_medir_video(ruta, d["dur"], d["audio_pista"], vertical, hlg, d.get("audio_canales"), forma))
                if forma and forma not in ((192, 108), (108, 192)):
                    d["medida_forma"] = list(forma)
            _hasta_donde_se_ve(d, ruta)
            if vertical:
                d["medida_vertical"] = True
            if hlg:
                d["en709"] = True
        else:
            d.update({"calidad": [], "color": [], "oscuros": [], "audio": [], "temblor": [], "vista": {}})
    if d["hora"] is None:
        d["hora"] = datetime.datetime.fromtimestamp(st.st_mtime)
    d["hora"] = d["hora"].isoformat(timespec="seconds")
    return d


# ------------------------------------------------------------------ relojes de las camaras
def _dt(it):
    return datetime.datetime.fromisoformat(it["hora"])


def _jornada(dt):
    """La fiesta pasa de medianoche: hasta las 6 de la manana cuenta como el dia anterior."""
    return (dt - datetime.timedelta(hours=6)).date()


def _camara(it):
    # (1.5.7) el prefijo del nombre ORIGINAL («C0001», «IMG_1246»): renombrados, todos empiezan con «VIDEO»
    pref = re.match(r"[A-Za-z]+", it.get("nombre_original") or it["nombre"])
    nombre = it.get("camara") or (pref.group(0).upper() if pref else "?")
    tipo = {"foto": "fotos", "video": "videos", "dron": "dron"}[it["tipo"]]
    return "%s · %s%s" % (nombre, tipo, " · sin hora" if it.get("origen_hora") == "archivo" else "")


def _numero(nombre):
    m = re.findall(r"\d+", nombre)
    return (int(m[-1]) if m else 0, nombre)


def _relojes_basicos(items, ajuste_manual):
    """Ajuste a mano (ajuste_horas), camaras sin hora real y archivos de otro dia. Marca en cada item
    'reloj': ok | manual | dudoso. Devuelve (dia_del_evento, avisos)."""
    avisos = []
    for it in items:
        it["hora_camara"] = it.get("hora_camara") or it["hora"]
        it["hora"] = it["hora_camara"]
        it["reloj"] = "ok"
        it.pop("otro_dia", None)
        it.pop("hora_es_fin", None)
        it.pop("lenta_grabada", None)
        if it.get("tipo") != "foto" and it.get("dur") and _dur_reloj(it) < float(it["dur"]) - 0.01:
            it["lenta_grabada"] = round(float(it["dur"]) / _dur_reloj(it), 2)   # (mejora 817) para el armado
        for pref, horas in (ajuste_manual or {}).items():
            if it["nombre"].upper().startswith(str(pref).upper()):
                try:
                    it["hora"] = (_dt(it) + datetime.timedelta(hours=float(horas))).isoformat(timespec="seconds")
                    it["reloj"] = "manual"
                except (TypeError, ValueError):
                    pass
    try:                                         # (15-dic, mejora 810) antes que todo lo que mira solapes
        avisos += _capitulos(items)
    except Exception:
        pass
    try:
        avisos += _hora_del_final(items)
    except Exception:
        pass
    grupos = _grupos(items)
    # 1) archivos sin hora propia que se copiaron todos juntos (fecha de copia): su hora no dice nada
    for k, g in grupos.items():
        if g[0].get("origen_hora") == "archivo" and len(g) >= 6:
            ts = sorted(_dt(i) for i in g)
            ventana = max(bisect.bisect_right(ts, a + datetime.timedelta(minutes=15)) - n for n, a in enumerate(ts))
            if ventana >= 0.8 * len(g):
                for i in g:
                    i["reloj"] = "dudoso"
                avisos.append("%s: sin hora real (fecha de copia): los ordené por contenido y por nombre." % k)
    # 2) dia del evento: lo deciden las camaras mas confiables (iPhone, DJI, EXIF)
    peso = {3: 4.0, 2: 2.0, 1: 1.0, 0: 0.3}
    votos = Counter()
    # (18-nov, boda Cindy & Dereck) 230 fotos de una Sony A7 III con el reloj en 2018 le ganaban por numero a los 44
    # videos de un iPhone 17 Pro Max con la fecha real, y el evento salio «BODA 2018-12-03». Un telefono (o un dron, que
    # toma la hora del telefono) se pone en hora solo por la red: si hay uno, el dia lo deciden solo esos.
    en_hora = {k for k, g in grupos.items() if _conf(g) >= 3 and any(i["reloj"] != "dudoso" for i in g)}
    # (1.9.3, boda de JUTIAPA, armado de prueba) solo votaba el dron: 4 aereas de OTRA fiesta (18-nov) contra 3 del
    # dia (14-nov) y el evento quedo el 18; las 596 fotos y 50 videos del 14 salieron «no es el día del evento». Los
    # relojes de red dicen QUE DIAS pueden ser; entre esos, votan todas las camaras (la Sony en 2018 sigue sin contar)
    posibles = {_jornada(_dt(i)) for k in en_hora for i in grupos[k] if i["reloj"] != "dudoso"}
    for k, g in grupos.items():
        c = _conf(g)
        for i in g:
            if i["reloj"] != "dudoso" and (not posibles or _jornada(_dt(i)) in posibles):
                votos[_jornada(_dt(i))] += peso[c]
    if not votos:
        for i in items:
            votos[_jornada(_dt(i))] += 1
    dia = votos.most_common(1)[0][0]
    # (15-dic, mejora 815 de las 1000) SOLO desempate: si los dos días con más votos quedan casi iguales (≤ 10 %) y la
    # carpeta del evento dice uno de los dos («14 NOV ZONA 11 BODA»), gana ese. Nunca elige un día sin votos.
    if len(votos) > 1 and _mejora(1815):
        (d1, v1), (d2, v2) = votos.most_common(2)
        if v2 >= 0.9 * v1:
            de_carpeta = _dia_de_carpetas(items)
            elegido = next((x for x in (d1, d2) if (x.month, x.day) in de_carpeta), None)
            if elegido is not None and len({x for x in (d1, d2) if (x.month, x.day) in de_carpeta}) == 1:
                dia = elegido
                avisos.append("El día del evento quedaba casi empatado entre el %s y el %s: lo desempató el nombre de "
                              "la carpeta (%s)." % (d1.isoformat(), d2.isoformat(), dia.isoformat()))
    # 3) archivos con el reloj en otro dia: si la HORA del dia cuadra con las demas camaras, solo estaba mal la
    #    fecha y se pasa al dia del evento; si no, no se adivina: se ordenan por contenido
    base = datetime.datetime.combine(dia, datetime.time())
    refmin = sorted((_dt(i) - base).total_seconds() / 60.0 for i in items
                    if i["reloj"] != "dudoso" and _jornada(_dt(i)) == dia)
    corridos = {}                                   # (mejora 814) cámara -> (corrimiento, horas de su reloj, archivos)
    orden = list(grupos.items())
    if _mejora_a_prueba(1814):                      # las cámaras grandes primero: las chicas pueden tomar su reloj
        orden.sort(key=lambda kv: -len(kv[1]))
    for k, g in orden:
        fuera = [i for i in g if i["reloj"] != "dudoso" and _jornada(_dt(i)) != dia]
        if not fuera:
            continue
        d = Counter(_jornada(_dt(i)) for i in fuera).most_common(1)[0][0]
        nuevas = []
        for i in fuera:
            t = _dt(i)
            dd = dia + datetime.timedelta(days=1) if t.hour < 6 else dia
            nuevas.append(datetime.datetime.combine(dd, t.time()))
        cubre = 0
        for t in nuevas:
            m = (t - base).total_seconds() / 60.0
            j = bisect.bisect_left(refmin, m - 20)
            cubre += j < len(refmin) and refmin[j] <= m + 20
        # (1.9.3) un telefono o un dron toman la fecha de la red: no «se les puso mal»; lo de otro dia es de otro dia
        if k not in en_hora and len(fuera) >= 3 and len(refmin) >= 8 and cubre >= 0.8 * len(fuera):
            for i, t in zip(fuera, nuevas):
                i["hora"] = t.isoformat(timespec="seconds")
                i["reloj"] = "corregido"
            avisos.append("%s: fecha mal puesta (%s) pero la hora cuadra con las demás cámaras: la pasé al %s."
                          % (k, d.isoformat(), dia.isoformat()))
            continue
        # 3b) reloj sin poner (otra fecha Y otra hora) pero que corre bien: sus tomas guardan las pausas reales del dia.
        #     Si hay UN corrimiento con el que caen donde trabajaron las demas camaras, se usa.
        corrido = None if k in en_hora else _reloj_corrido([_dt(i) for i in fuera], refmin, base)
        if corrido is not None:
            corridos[k] = (corrido, sorted(_dt(i) for i in fuera), fuera)
            for i in fuera:
                i["hora"] = (_dt(i) + corrido).isoformat(timespec="seconds")
                i["reloj"] = "corregido"
            avisos.append("%s: el reloj estaba sin poner (marcaba %s) pero corre bien: alineé sus %d archivos con las "
                          "demás cámaras." % (k, d.isoformat(), len(fuera)))
            continue
        # (mejora 814) las fotos y los videos de UN aparato comparten su reloj: si las fotos se alinearon (3b), sus
        # videos —pocos para alinearse solos— toman el mismo corrimiento
        gemela = None if k in en_hora or not _mejora_a_prueba(1814) else _misma_camara(fuera, corridos)
        if gemela is not None:
            k2, corrido = gemela
            for i in fuera:
                i["hora"] = (_dt(i) + corrido).isoformat(timespec="seconds")
                i["reloj"] = "corregido"
            avisos.append("%s: es el mismo aparato que «%s» (misma marca y sus horas caen entre las de esa cámara, con "
                          "el mismo reloj sin poner): les puse el mismo corrimiento a sus %d archivo%s."
                          % (k, k2, len(fuera), "s" if len(fuera) > 1 else ""))
            continue
        # (1.9.3, boda de JUTIAPA: 4 aereas del 18-nov, de OTRA fiesta, entraron al de 15 min) un telefono o un dron
        # toman la hora de la red: si dicen que se grabo DESPUES del dia del evento, es de otro evento -> fuera (lo de
        # antes, una sesion previa, se queda). En Material, «Úsala de todos modos» lo vuelve a meter.
        despues = [i for i in fuera if k in en_hora and _jornada(_dt(i)) > dia]
        for i in fuera:
            i["reloj"] = "dudoso"
        for i in despues:
            i["otro_dia"] = _jornada(_dt(i)).isoformat()
        if despues:
            avisos.append("%s: %d archivo%s grabado%s el %s, DESPUÉS del evento (es de otro evento): queda%s fuera."
                          % (k, len(despues), "s" if len(despues) > 1 else "", "s" if len(despues) > 1 else "",
                             max(_jornada(_dt(i)) for i in despues).isoformat(), "n" if len(despues) > 1 else ""))
        quedan = [i for i in fuera if i not in despues]
        if quedan:
            d = Counter(_jornada(_dt(i)) for i in quedan).most_common(1)[0][0]
            avisos.append("%s: %d archivo%s con fecha %s (no es el día del evento): los ordené por contenido."
                          % (k, len(quedan), "s" if len(quedan) > 1 else "", d.isoformat()))
    try:
        avisos += _solapes(items)
    except Exception:
        pass
    return dia, avisos


_MESES = {}
for _n, _ps in enumerate(("ENE ENERO JAN JANUARY", "FEB FEBRERO FEBRUARY", "MAR MARZO MARCH", "ABR ABRIL APR APRIL",
                          "MAY MAYO", "JUN JUNIO JUNE", "JUL JULIO JULY", "AGO AGOSTO AUG AUGUST",
                          "SEP SEPT SEPTIEMBRE SET SETIEMBRE SEPTEMBER", "OCT OCTUBRE OCTOBER",
                          "NOV NOVIEMBRE NOVEMBER", "DIC DICIEMBRE DEC DECEMBER"), 1):
    _MESES.update(dict.fromkeys(_ps.split(), _n))


def _dia_de_carpetas(items):
    """(mejora 815) {(mes, día)} que dicen los nombres de las carpetas del material (hasta 4 niveles arriba de cada
    archivo): «14 NOV …», «14-11-2026», «2026-11-14». Sin año: solo sirve para escoger entre días que ya votaron."""
    vistas, out = set(), set()
    for it in items:
        d = os.path.dirname(str(it.get("ruta") or ""))
        for _ in range(4):
            if not d or d in vistas:
                break
            vistas.add(d)
            n = os.path.basename(d).upper()
            for m in re.finditer(r"(?<!\d)(\d{1,2})[ _.\-]*([A-Z]+)", n):
                if m.group(2) in _MESES and 1 <= int(m.group(1)) <= 31:
                    out.add((_MESES[m.group(2)], int(m.group(1))))
            for m in re.finditer(r"(?<!\d)(\d{1,2})[-_.](\d{1,2})[-_.]20\d{2}(?!\d)", n):
                out.add((int(m.group(2)), int(m.group(1))))
            for m in re.finditer(r"(?<!\d)20\d{2}[-_.](\d{1,2})[-_.](\d{1,2})(?!\d)", n):
                out.add((int(m.group(1)), int(m.group(2))))
            d = os.path.dirname(d)
    return out


SOLAPE_S = 2.0                # (mejora 808) segundos que dos tomas de una cámara pueden pisarse sin que sea raro


def _solapes(items):
    """(15-dic, mejora 808 de las 1000) Una cámara no graba dos tomas a la vez: si dos videos del mismo grupo se pisan
    con SU reloj, o son dos aparatos iguales o la hora es la del final de la toma. Solo avisa (no mueve nada)."""
    if not _mejora(1808):
        return []
    avisos = []
    for k, g in _grupos(items).items():
        vids = []
        for i in g:
            if i.get("tipo") == "foto" or float(i.get("dur") or 0) <= 0 or i.get("origen_hora") == "archivo":
                continue
            try:
                t = _inicio_camara(i)                    # (mejora 807) la del final ya pasada al inicio
            except (KeyError, ValueError):
                continue
            vids.append((t, _dur_reloj(i), i.get("nombre_original") or i["nombre"]))
        vids.sort()
        pisan = [(a[2], b[2]) for a, b in zip(vids, vids[1:])
                 if (b[0] - a[0]).total_seconds() < a[1] - SOLAPE_S]
        if pisan:                                # UNA línea por grupo, sin listar las tomas
            avisos.append("%s: %d toma%s se pisa%s con su reloj — dos aparatos iguales (o sin modelo) o la hora del "
                          "final de la toma." % (k, len(pisan), "s" if len(pisan) > 1 else "",
                                                 "n" if len(pisan) > 1 else ""))
    return avisos


FIN_PISAN_MIN = 3             # (mejora 807) tomas que se pisan con la hora como inicio para probar que es la del final
FIN_VIDEOS_MIN = 6            # videos con duración que hacen falta en la cámara para decidirlo


def _inicio_camara(it):
    """(mejora 807) La hora de SU reloj del INICIO de la toma: la de la cámara, o esa menos la duración si esa cámara
    escribe la hora al parar de grabar (it["hora_es_fin"], lo decide _hora_del_final)."""
    t = datetime.datetime.fromisoformat(str(it.get("hora_camara") or it["hora"])[:19])
    if it.get("hora_es_fin"):
        t -= datetime.timedelta(seconds=_dur_reloj(it))
    return t


LENTA_GRABADA_MIN = 1.5       # (mejora 817) captura / cuadros del archivo desde la que el archivo ya va en cámara lenta


def _dur_reloj(it):
    """(15-dic, mejora 817 de las 1000) Lo que de verdad duró la grabación: en la cámara lenta que el celular Android
    deja hecha («com.android.capture.fps» 120 o 240 en un archivo de 30 c/s) el archivo dura 4 u 8 veces más que lo
    que pasó, y con esa duración las tomas siguientes «se pisaban» y la hora del final se corría. Solo material nuevo
    (fps_captura, mejora 954); sin el dato, la duración del archivo como antes."""
    dur = float(it.get("dur") or 0)
    try:
        fc, fps = float(it.get("fps_captura") or 0), float(it.get("fps") or 0)
    except (TypeError, ValueError):
        return dur
    if fps > 0 and fc >= fps * LENTA_GRABADA_MIN and _mejora(1817):
        return dur * fps / fc
    return dur


def _pisadas(vids):
    """Cuántas tomas seguidas se pisan: vids = [(inicio, duración en s)]."""
    vids = sorted(vids)
    return sum(1 for a, b in zip(vids, vids[1:]) if (b[0] - a[0]).total_seconds() < a[1] - SOLAPE_S)


# (15-dic, mejora 810 de las 1000) Una grabación larga de GoPro se parte en capítulos de ~4 GB (unos 8-12 min):
# GH010123, GH020123, GH030123 (HERO6 en adelante; GX en HEVC) o GOPR0123, GP010123, GP020123 (las de antes). Cada
# capítulo puede traer la MISMA hora de creación (la de cuando se apretó grabar): entonces el 2.º y el 3.º caían
# encima del 1.º (solapes, otro momento del día). Si sus horas coinciden (±CAPITULO_MISMA_S), cada capítulo empieza
# donde acaba el anterior; si ya traen su propia hora, no se tocan.
CAPITULO_GOPRO = re.compile(r"^(?:G([HXP])(\d{2})(\d{4})|GOPR(\d{4}))\.", re.I)
CAPITULO_MISMA_S = 2.0


def _capitulo(it):
    """(familia, número de la grabación, capítulo) de un video de GoPro por su nombre con que llegó, o None."""
    for n in (it.get("nombre_original"), it.get("nombre")):
        m = CAPITULO_GOPRO.match(os.path.basename(str(n or "")))
        if m:
            if m.group(4):
                return ("P", m.group(4), 0)                        # GOPR0123: el primero de las de antes
            fam = m.group(1).upper()
            return (fam, m.group(3), int(m.group(2)))
    return None


def _capitulos(items):
    if not _mejora(1810):
        return []
    juntos = {}
    for it in items:
        if it.get("tipo") == "foto" or not it.get("dur"):
            continue
        c = _capitulo(it)
        if c:
            juntos.setdefault((c[0], c[1]), []).append((c[2], it))     # (GOPR0123 y GP010123: otro prefijo, misma)
    puestos, grabaciones = 0, 0
    for g in juntos.values():
        if len(g) < 2:
            continue
        g.sort(key=lambda x: x[0])
        if len(set(n for n, _ in g)) < len(g):                 # la numeración se repite (otra tarjeta): no se toca
            continue
        cambio = False
        primero = datetime.datetime.fromisoformat(g[0][1]["hora_camara"])
        for (_, ant), (_, it) in zip(g, g[1:]):
            try:
                propia = datetime.datetime.fromisoformat(it["hora_camara"])
            except (KeyError, ValueError, TypeError):
                break
            if abs((propia - primero).total_seconds()) > CAPITULO_MISMA_S:
                continue                                       # trae su propia hora
            nueva = datetime.datetime.fromisoformat(ant["hora_camara"]) + datetime.timedelta(seconds=_dur_reloj(ant))
            delta = nueva - propia
            it["hora_camara"] = nueva.isoformat(timespec="seconds")
            it["hora"] = (_dt(it) + delta).isoformat(timespec="seconds")
            it["capitulo_de"] = g[0][1].get("nombre")
            puestos += 1
            cambio = True
        grabaciones += cambio
    if not puestos:
        return []
    return ["GoPro: %d capítulo%s de %d grabaci%s larga%s traían la hora del primero (la cámara parte cada 4 GB): "
            "cada uno empieza donde acaba el anterior." % (puestos, "" if puestos == 1 else "s", grabaciones,
                                                            "ón" if grabaciones == 1 else "ones",
                                                            "" if grabaciones == 1 else "s")]


def _hora_del_final(items):
    """(15-dic, mejora 807 de las 1000; MEDIDO en la boda 14-nov: los 83 «VID_20261114_101425» del Android —la hora del
    nombre— se pisaban 16 veces tomada como INICIO, hasta 95 s, y ninguna tomada como FINAL, con 2,6 s de hueco mínimo)
    Algunos celulares escriben la hora al PARAR de grabar (en el nombre o en creation_time). Si en una cámara, con la
    hora como inicio, al menos FIN_PISAN_MIN tomas se pisan y como final se pisan 4 veces menos, la hora es la del final:
    it["hora"] pasa al inicio (menos la duración) y queda it["hora_es_fin"]. Se recalcula con lo guardado (nada se mide)
    y se rehace cada vez desde hora_camara, que no se toca."""
    if not _mejora(1807):
        return []
    avisos = []
    for k, g in _grupos(items).items():
        vids = []
        for i in g:
            if i.get("tipo") == "foto" or float(i.get("dur") or 0) <= 0 or i.get("origen_hora") == "archivo":
                continue
            try:
                vids.append((i, datetime.datetime.fromisoformat(str(i["hora_camara"])[:19]), _dur_reloj(i)))
            except (KeyError, TypeError, ValueError):
                continue
        if len(vids) < FIN_VIDEOS_MIN:
            continue
        como_inicio = _pisadas([(t, d) for _, t, d in vids])
        como_final = _pisadas([(t - datetime.timedelta(seconds=d), d) for _, t, d in vids])
        if como_inicio < FIN_PISAN_MIN or como_final * 4 > como_inicio:
            continue
        for i, _, d in vids:
            i["hora_es_fin"] = True
            i["hora"] = (_dt(i) - datetime.timedelta(seconds=d)).isoformat(timespec="seconds")
        avisos.append("%s: la hora que escribe es la del FINAL de cada toma (%d tomas se pisaban; así, %d): la pasé al "
                      "inicio." % (k, como_inicio, como_final))
    return avisos


MISMA_CAMARA_MIN = 10.0       # (mejora 814) minutos de SU reloj entre una toma y un archivo de la otra mitad del aparato
MISMA_CAMARA_PARTE = 0.75     # parte de las tomas que deben caer así entre las de la otra
# el prefijo que pone cada marca a sus VIDEOS (las fotos traen la marca en el EXIF): Canon MVI_0034.MP4, Sony C0001.MP4
# y MAH00001.MP4, Fujifilm DSCF0001.MOV, Nikon DSC_0001.MOV, Panasonic/Olympus P1000001.MP4, GoPro GX010001.MP4
MARCA_PREFIJO = {"MVI": ("CANON",), "C": ("SONY",), "MAH": ("SONY",), "DSC": ("SONY", "NIKON"), "DSCF": ("FUJI",),
                 "P": ("PANASONIC", "OLYMPUS", "OM DIGITAL"), "GX": ("GOPRO",), "GH": ("GOPRO",), "GOPR": ("GOPRO",)}


def _prefijo(it):
    m = re.match(r"[A-Za-z]+", it.get("nombre_original") or it.get("nombre") or "")
    return m.group(0).upper() if m else ""


def _misma_camara(fuera, corridos):
    """(15-dic, mejora 814 de las 1000; MEDIDO en la boda 14-nov: la Canon T7i con el reloj sin poner —marcaba el 13—
    alineó sus 797 fotos, pero sus 4 videos «MVI_», pocos para alinearse solos, quedaban «dudosos» y el sonido les dio
    una hora falsa; sus horas caen ENTRE las de esas fotos, a menos de 2 min) Las fotos y los videos de un mismo aparato
    tienen el mismo reloj: (cámara, corrimiento) de la cámara del OTRO tipo ya alineada (3b) que es de la misma marca
    (MARCA_PREFIJO, el mismo prefijo o el modelo) y entre cuyos archivos caen, con su reloj, MISMA_CAMARA_PARTE de
    estas tomas a menos de MISMA_CAMARA_MIN; o None."""
    if not fuera or not corridos:
        return None
    tipo = fuera[0].get("tipo")
    pref = Counter(_prefijo(i) for i in fuera).most_common(1)[0][0]
    modelo = " ".join(str(i.get("camara") or "") for i in fuera).upper()
    margen = datetime.timedelta(minutes=MISMA_CAMARA_MIN)
    for k2, (corrido, horas, otros) in corridos.items():
        if not otros or (otros[0].get("tipo") == "foto") == (tipo == "foto"):
            continue                                 # fotos <-> videos (dos cámaras de video no comparten reloj)
        cam2 = " ".join(sorted({str(i.get("camara") or "").upper() for i in otros}))
        pref2 = Counter(_prefijo(i) for i in otros).most_common(1)[0][0]
        marcas = MARCA_PREFIJO.get(pref if tipo != "foto" else pref2, ())
        cam_foto = cam2 if tipo != "foto" else modelo
        marca = (pref and pref == pref2) or any(m in cam_foto for m in marcas) or \
            bool(modelo.strip() and cam2.strip() and (modelo.split()[0] in cam2 or cam2.split()[0] in modelo))
        if not marca:
            continue
        cerca = 0
        for i in fuera:
            t = _dt(i)                               # su reloj, como `horas` (aún sin corrimiento)
            j = bisect.bisect_left(horas, t - margen)
            cerca += j < len(horas) and horas[j] <= t + margen
        if cerca >= MISMA_CAMARA_PARTE * len(fuera):
            return k2, corrido
    return None


def _reloj_corrido(ts, refmin, base, ventana=15.0):
    """Corrimiento (timedelta) de una camara con el reloj sin poner pero que corre bien, o None si no hay un encaje claro.
    ts: horas de sus archivos segun su reloj. refmin: minutos (desde `base`, las 00:00 del dia del evento) de los archivos
    de las camaras fiables, ordenados. Se prueba cada corrimiento, minuto a minuto, con el que la camara cabe en el dia, y
    gana aquel con el que mas tomas suyas caen junto a las de las demas (y al reves). Solo se acepta si la camara cubre
    buena parte del dia (si no, encaja en cualquier lado) y si ningun otro corrimiento lejano encaja casi igual."""
    if len(ts) < 6 or len(refmin) < 30:
        return None
    t0 = min(ts)
    mg = sorted((t - t0).total_seconds() / 60.0 for t in ts)
    dur, ref_ini, ref_fin = mg[-1], refmin[0], refmin[-1]
    if dur < 120 or dur < 0.5 * (ref_fin - ref_ini) or dur > (ref_fin - ref_ini) + 90:
        return None

    def cubre(a, b, off, v):                       # parte de `a` que tiene algo de `b` a menos de v minutos
        n = 0
        for m in a:
            j = bisect.bisect_left(b, m + off - v)
            n += j < len(b) and b[j] <= m + off + v
        return n / float(len(a))
    notas = []
    off = ref_ini - 45.0
    while off <= ref_fin - dur + 45.0:
        propia = cubre(mg, refmin, off, ventana)
        notas.append((propia + 0.5 * cubre(refmin, mg, -off, 2 * ventana), propia, off))
        off += 1.0
    if not notas:
        return None
    nota, propia, off = max(notas)
    lejos = [n for n, _, o in notas if abs(o - off) >= 45]
    if propia < 0.75 or (lejos and max(lejos) > nota - 0.10):
        return None
    return (base + datetime.timedelta(minutes=off)) - t0


HORA_SUELTA_MIN = 60          # (mejora 212) minutos lejos de todo lo demás para que una hora sea «imposible»
HORA_SUELTA_REF = 20          # archivos con hora fiable que hacen falta para decidirlo
HORA_SUELTA_VECINOS = 3       # archivos a menos de HORA_SUELTA_MIN para que una hora esté acompañada


def _horas_sueltas(items, fecha):
    """(14-dic, mejora 212 de las 200; VISTO en la boda 14-nov: el niño con los anillos y la firma, con la hora UTC,
    18:39 y 19:28, más de una hora después del último archivo del día, caían en la FIESTA) Una toma de video cuya hora
    queda a más de HORA_SUELTA_MIN de cualquier otro archivo con hora fiable, mientras su cámara tiene al menos 3
    tomas dentro del día, no se cree: queda «dudosa» y se ubica por lo que se ve, en el orden de su cámara."""
    try:
        import mejoras
        if not mejoras.activa(212):
            return []
    except Exception:
        pass
    fiables = [i for i in items if i.get("reloj") in ("ok", "corregido", "manual") and i.get("hora")]
    if len(fiables) < HORA_SUELTA_REF:
        return []
    mins = sorted((_min(i["hora"], fecha), id(i)) for i in fiables)
    solo = [m for m, _ in mins]

    def de_su_nombre(i, m):
        # (22-dic, mejora 2592; VISTO en el XV 19-dic: la festejada con su ramo en la calle, a las 16:07, y la fachada de
        # la iglesia, a las 16:11 —dos celulares distintos, entre la misa y la fiesta—, quedaron «dudosas» y pasaron a
        # las 14:19 y las 14:50, en MITAD de la misa) la hora que el celular escribió en el nombre del archivo es la
        # suya, la de su reloj (nunca UTC, que era lo que esto caza), y si cae DENTRO del día —hay material antes y
        # después— es solo un rato en que casi no se grabó: se cree
        return i.get("origen_hora") == "nombre" and i.get("hora") == i.get("hora_camara") and solo[0] < m < solo[-1] \
            and _mejora(2592)

    def suelta(i):
        # casi nadie a menos de HORA_SUELTA_MIN (dos tomas sueltas juntas no se acompañan: VISTO, 18:39 y 19:28)
        m = _min(i["hora"], fecha)
        if de_su_nombre(i, m):
            return False
        cerca = bisect.bisect_right(solo, m + HORA_SUELTA_MIN) - bisect.bisect_left(solo, m - HORA_SUELTA_MIN) - 1
        return cerca < HORA_SUELTA_VECINOS

    avisos = []
    for camara, g in _grupos(fiables).items():
        malas = [i for i in g if i.get("tipo") != "foto" and suelta(i)]
        if malas and _mejora(1805):
            malas = _fuera_de_su_tc(malas, g)
        if malas and _mejora(1867):
            malas = _fuera_de_su_contador(malas, g)
        if not malas or len(g) - len(malas) < 3:
            continue
        for i in malas:
            i["reloj"] = "dudoso"
        avisos.append("%s: %d toma(s) con una hora lejos de todo lo demás (%s): las ubiqué por lo que se ve." % (
            camara, len(malas), ", ".join(str(i.get("hora"))[11:16] for i in malas[:4])))
    return avisos


CAPTURA_CAMARA = "CAPTURA DE VIDEO"          # lo que motor._sacar_capturas escribe en el EXIF (Make) de cada captura
CAPTURA_MOMENTO = {"MAQUILLAJE": "MAQUILLAJE", "CEREMONIA": "IGLESIA", "FIESTA": "FIESTA"}    # motor.MOMENTO_NOMBRE
CAPTURA_PARTE = 0.6           # parte de las capturas que tienen que caer dentro de su toma por el reloj de la cámara


def _capturas_a_su_toma(items, log=print):
    """(15-dic, mejora 976 de las 1000, «el origen dentro de cada copia», del lado del análisis. VISTO en la boda del
    5-dic: las 9 capturas de la intro se sacaron cuando los videos de la FX30 aún tenían la hora en UTC; después el
    análisis les quitó las 5 h, pero las capturas no se vuelven a sacar —lo analizado no se repite— y se quedaron con la
    hora vieja: 6 de 9 caían en otro momento, las 4 del maquillaje en la CEREMONIA y 2 de la ceremonia en la FIESTA, y el
    de 15 min usa 6 fotos) motor escribe en cada captura la hora de su toma + el segundo del cuadro. Si las capturas caen
    dentro de una toma por el RELOJ DE LA CÁMARA (hora_camara) y no por la hora de hoy, con el mismo momento que dice su
    nombre, toman la hora de hoy de esa toma (+ el mismo segundo). Nada se lee de nuevo."""
    if not _mejora(1976):
        return 0
    hechas = set()
    if _mejora(1176):            # (mejora 1176) primero lo que motor guardó al sacarla: de qué video y qué segundo
        try:
            import motor
            hechas = motor.capturas_por_origen(items, log)
        except Exception:
            hechas = set()
    caps = [i for i in items if i.get("tipo") == "foto" and str(i.get("camara") or "").upper() == CAPTURA_CAMARA
            and i.get("hora_camara") and id(i) not in hechas]
    vids = [v for v in items if v.get("tipo") != "foto" and v.get("hora") and v.get("hora_camara")
            and float(v.get("dur") or 0) > 0]
    if not caps or not vids:
        return 0
    seg = datetime.timedelta

    def fuentes(c, campo):
        h = datetime.datetime.fromisoformat(c["hora_camara"])
        m = re.search(r"\((\w+)\)", c.get("nombre") or "")
        mom = CAPTURA_MOMENTO.get(m.group(1).upper()) if m else None
        out = []
        for v in vids:
            ini = datetime.datetime.fromisoformat(v[campo])
            if ini <= h <= ini + seg(seconds=float(v["dur"])) and \
                    (mom is None or mom in ((v.get("ia") or {}).get("momento"), v.get("momento"))):
                out.append(v)
        return h, out
    hoy = sum(1 for c in caps if fuentes(c, "hora")[1])
    por_reloj = []
    for c in caps:
        h, fs = fuentes(c, "hora_camara")
        if len(fs) == 1 and fs[0]["hora"] != fs[0]["hora_camara"]:
            por_reloj.append((c, h, fs[0]))
    if len(por_reloj) <= hoy or len(por_reloj) < CAPTURA_PARTE * len(caps):
        return 0
    for c, h, v in por_reloj:
        t = datetime.datetime.fromisoformat(v["hora"]) + (h - datetime.datetime.fromisoformat(v["hora_camara"]))
        c["hora"], c["reloj"] = t.isoformat(timespec="seconds"), "corregido"
    log("Capturas de la intro: %d de %d tenían la hora de su video de ANTES de corregir su reloj; ahora la de hoy."
        % (len(por_reloj), len(caps)))
    return len(por_reloj)


TC_ORDEN_MIN = 0.9            # (mejora 805) parte de las tomas de la cámara cuyo orden por timecode = orden por hora


def _tc_s(i):
    """Segundos del timecode de una toma («HH:MM:SS:FF», o «;» en drop frame), en segundos de timecode; None sin él."""
    tc, fps = i.get("tc"), float(i.get("fps") or 0)
    if not tc or fps <= 0:
        return None
    try:
        h, m, s, f = (int(x) for x in re.split(r"[:;.]", str(tc))[:4])
    except ValueError:
        return None
    n = max(1, int(round(fps)))
    return (((h * 60 + m) * 60 + s) * n + f) / float(n)


def _fuera_de_su_tc(malas, g):
    """(15-dic, mejora 805 de las 1000: el timecode como orden. VISTO en la boda del 5-dic, Sony FX30 con TC «rec
    run»: FX30-2849 y 2850, del maquillaje, a las 13:00 y 13:02 —la toma de antes a las 12:55 y la siguiente a las
    14:15— quedaban «sueltas» (hay pocas tomas en el maquillaje), se ubicaban por lo que se ve y la 2849 caía a las 12:09,
    ANTES de las tomas 2847 y 2848 que se grabaron antes) Una toma de video cuya hora cae entre la de la toma anterior y la
    de la siguiente de su cámara, ordenadas por TIMECODE, está en su sitio: el timecode y el reloj dicen lo mismo y no se
    toca. Solo si la cámara tiene timecode que ordena (TC_ORDEN_MIN de sus tomas en el mismo orden que por hora)."""
    con = sorted(((_tc_s(i), _dt(i), i) for i in g if _tc_s(i) is not None and _dt(i) is not None),
                 key=lambda t: (t[0], t[1]))
    if len(con) < 6 or len({t[0] for t in con}) < 0.9 * len(con):
        return malas
    ids = {id(i) for i in malas}
    buenas = [t for t in con if id(t[2]) not in ids]
    pares = list(zip(buenas, buenas[1:]))
    if not pares or sum(a[1] <= b[1] for a, b in pares) < TC_ORDEN_MIN * len(pares):
        return malas
    quedan = []
    for i in malas:
        tc, h = _tc_s(i), _dt(i)
        if tc is None or h is None:
            quedan.append(i)
            continue
        antes = [t for t in buenas if t[0] < tc]
        despues = [t for t in buenas if t[0] > tc]
        if not (antes and despues and antes[-1][1] <= h <= despues[0][1]):
            quedan.append(i)
    return quedan


CONTADOR = re.compile(r"^(.*\D)(\d{3,5})$")      # FX30-2789, C0105, IMG_2325, DSC01234 (no VID_20261114_123951)
CONTADOR_BORDE_MIN = 180      # (mejora 1867) la primera o la última de su cámara: a lo sumo esto de su vecina


def _contador(i):
    """(prefijo, número) del contador de archivos de la cámara en el nombre original, o None."""
    m = CONTADOR.match(os.path.splitext(os.path.basename(i.get("nombre_original") or i.get("nombre") or ""))[0])
    return (m.group(1).upper(), int(m.group(2))) if m else None


def _fuera_de_su_contador(malas, g):
    """(15-dic, mejora 1867. VISTO en la BODA 27, una sola Sony FX30 sin timecode: FX30-2789, la ÚLTIMA toma de la
    noche —baile, 02:51—, quedaba «suelta» por estar 2 h después de la 2788 (00:46), se ubicaba por lo que se ve y caía a
    las 00:22, ENTRE la 2785 y la 2786, y salía el aviso «una hora lejos de todo lo demás») lo mismo que el timecode
    (_fuera_de_su_tc) con el contador de archivos de la cámara: si sus tomas en orden de número van en orden de hora
    (TC_ORDEN_MIN) y la suelta cae entre la de antes y la de después por número, está en su sitio; la primera o la
    última, si va después (o antes) de su vecina y a menos de CONTADOR_BORDE_MIN (una hora UTC queda a 5-6 h)."""
    con = sorted(((_contador(i), _dt(i), i) for i in g if _contador(i) and i.get("hora")), key=lambda t: (t[0], t[1]))
    if len(con) < 6 or len({t[0] for t in con}) < 0.9 * len(con) or len({t[0][0] for t in con}) > 1:
        return malas
    ids = {id(i) for i in malas}
    buenas = [t for t in con if id(t[2]) not in ids]
    pares = list(zip(buenas, buenas[1:]))
    if not pares or sum(a[1] <= b[1] for a, b in pares) < TC_ORDEN_MIN * len(pares):
        return malas
    borde = datetime.timedelta(minutes=CONTADOR_BORDE_MIN)
    quedan = []
    for i in malas:
        c, h = _contador(i), _dt(i)
        antes = [t for t in buenas if c and t[0] < c]
        despues = [t for t in buenas if c and t[0] > c]
        if c and antes and despues and antes[-1][1] <= h <= despues[0][1]:
            continue
        if c and antes and not despues and antes[-1][1] <= h <= antes[-1][1] + borde:
            continue
        if c and despues and not antes and despues[0][1] - borde <= h <= despues[0][1]:
            continue
        quedan.append(i)
    return quedan


def _grupos(items):
    g = defaultdict(list)
    for it in items:
        g[_camara(it)].append(it)
    return g


TELEFONOS = ("APPLE", "IPHONE", "SAMSUNG", "GOOGLE", "PIXEL", "XIAOMI", "REDMI", "HUAWEI", "MOTOROLA", "ONEPLUS", "OPPO",
             "VIVO", "HONOR")


# (30-nov, boda 14-nov ZONA 11) el nombre que pone la camara de un celular Android: VID_20261114_101425.mp4,
# IMG_20261114_101425.jpg, PXL_..., 20261114_101425.mp4 (Samsung). La hora la escribe el telefono con su reloj de red
NOMBRE_TELEFONO = re.compile(r"^(?:VID|IMG|PXL|MVIMG|VID_IMG)?_?(20\d{6})_(\d{6})", re.I)


def _conf(g):
    """Que tan confiable es el reloj de esa camara. (18-nov) Las fotos de un telefono (EXIF Apple, Samsung...) valen
    como sus videos: su reloj se pone en hora solo por la red.
    (30-nov, VISTO en la boda del 14-nov ZONA 11: 88 videos «VID_20261114_101425» de un Android sin marca en los
    metadatos valian 1 —«nombre», como cualquier camara— y la Canon, 12 h atrasada, decidio el dia: el evento salio el
    13-nov, el celular quedo «dudoso», sus horas se inventaron por lo que se ve y la ceremonia —al aire libre— quedo en
    la FIESTA) La hora en el nombre de un celular (NOMBRE_TELEFONO) es la de su reloj de red: vale como un iPhone."""
    def una(i):
        c = CONFIANZA.get(i.get("origen_hora"), 0)
        if c == CONFIANZA["exif"] and any(t in str(i.get("camara") or "").upper() for t in TELEFONOS):
            c = CONFIANZA["iphone"]
        if i.get("origen_hora") == "nombre" and NOMBRE_TELEFONO.match(str(i.get("nombre_original") or i.get("nombre") or "")):
            c = CONFIANZA["iphone"]
        return c
    return max(una(i) for i in g)


def _momento_por_hora(minuto, inicios):
    mom = inicios[0][1]
    for ini, nombre in inicios:
        if minuto >= ini:
            mom = nombre
    return mom


def _desfase_archivo(i):
    """Minutos entre la fecha del archivo y el fin de la toma segun sus metadatos (None si no se puede leer)."""
    try:
        mt = datetime.datetime.fromtimestamp(os.stat(i["ruta"]).st_mtime)
        return ((mt - _inicio_camara(i)).total_seconds() - _dur_reloj(i)) / 60.0     # (807, 817) su inicio real
    except (OSError, KeyError, ValueError, TypeError):
        return None


def _desfase_local():
    """Minutos entre la hora local de esta PC y UTC (p. ej. -360 en Centroamerica)."""
    import time
    return int(round(time.localtime().tm_gmtoff / 60.0))


def _alinear_horas(items, fecha, inicios, z):
    """Camaras con la hora corrida. Solo se corrige lo que tiene una explicacion clara:
      - videos con la hora del archivo (creation_time) que viene en UTC: se prueba pasarla a la hora local;
      - una camara que cae casi toda FUERA del horario de las demas: se prueba moverla de media en media hora.
    Gana el desfase con el que la camara cae junto a las demas (lo que se VE solo desempata)."""
    avisos = []
    grupos = _grupos(items)
    orden = sorted(grupos, key=lambda k: (_conf(grupos[k]), len(grupos[k])))
    utc = _desfase_local()
    for k in orden:
        g = [i for i in grupos[k] if i["reloj"] == "ok"]
        if len(g) < 4 or _conf(grupos[k]) >= 2:          # iPhone, DJI y EXIF son la referencia
            continue
        ref = [i for kk in grupos if kk != k for i in grupos[kk] if i["reloj"] in ("ok", "corregido", "manual")]
        if len(ref) < 8:
            continue
        # la prueba mas fiable: la camara escribe la fecha del ARCHIVO en su hora local; si los metadatos dicen
        # otra hora, desfasada siempre lo mismo (un multiplo de media hora), es que vienen en UTC
        difs = [d for d in (_desfase_archivo(i) for i in g if i.get("origen_hora") == "camara") if d is not None]
        if len(difs) >= 3:
            redondos = Counter(int(round(d / 30.0)) * 30 for d in difs if abs(d - round(d / 30.0) * 30) <= 3)
            if redondos:
                k_off, n_off = redondos.most_common(1)[0]
                if n_off >= 0.6 * len(difs):
                    if k_off and abs(k_off) <= 14 * 60:
                        for i in g:
                            i["hora"] = (_dt(i) + datetime.timedelta(minutes=k_off)).isoformat(timespec="seconds")
                            i["reloj"] = "corregido"
                        avisos.append("%s: la hora venía en UTC (%+g h); la pasé a la hora local." % (k, k_off / 60.0))
                    continue                             # k_off == 0: los metadatos ya estan en hora local
        refmin = sorted(_min(i["hora"], fecha) for i in ref)
        mg = [_min(i["hora"], fecha) for i in g]
        lo, hi = refmin[0] - 30, refmin[-1] + 30
        afuera = sum(1 for m in mg if m < lo or m > hi) / float(len(mg))
        candidatos = {0}
        if utc and any(i.get("origen_hora") == "camara" for i in g):
            candidatos.add(utc)
        if afuera >= 0.5:
            candidatos |= set(range(-720, 721, 30))
        if candidatos == {0}:
            continue

        def cubre(off):
            n = 0
            for m in mg:
                j = bisect.bisect_left(refmin, m + off - 20)
                n += j < len(refmin) and refmin[j] <= m + off + 20
            return n / float(len(mg))
        for i in ref:
            i["_m"] = _momento_por_hora(_min(i["hora"], fecha), inicios)
        probs = _probs_contenido(g, ref, z, "_m")

        def vista(off):                                  # cuanto cuadra lo que se ve con el momento (0-1)
            ps = [probs[id(i)][_momento_por_hora(m + off, inicios)] for i, m in zip(g, mg) if id(i) in probs]
            return sum(ps) / len(ps) if ps else 0.0
        c0 = cubre(0)
        cb, ob = max(((cubre(o) + 0.1 * vista(o) - (0.0 if o in (0, utc) else 0.05), o) for o in candidatos),
                     key=lambda t: (t[0], -abs(t[1])))
        cb = cubre(ob)
        necesita = 0.25 if ob == utc else 0.4
        if ob and cb >= 0.7 and cb - c0 >= necesita:
            for i in g:
                i["hora"] = (_dt(i) + datetime.timedelta(minutes=ob)).isoformat(timespec="seconds")
                i["reloj"] = "corregido"
            por = " (venía en hora UTC)" if ob == utc else ""
            avisos.append("%s: reloj corrido %+g h%s; lo alineé con las demás cámaras." % (k, ob / 60.0, por))
        elif afuera >= 0.8:
            for i in g:
                i["reloj"] = "dudoso"
            avisos.append("%s: su hora no cuadra con las demás cámaras: la ordené por contenido." % k)
    for i in items:
        i.pop("_m", None)
    return avisos


def _resumen_camaras(items):
    out = []
    for k, g in sorted(_grupos(items).items(), key=lambda kv: -len(kv[1])):
        out.append({"camara": k, "archivos": len(g),
                    "reloj": Counter(i["reloj"] for i in g).most_common(1)[0][0]})
    return out


# ------------------------------------------------------------------ clasificacion por contenido
def _rasgos(it):
    """[luz, negro, saturacion, calidez, grises] promedio de la toma (sin los cuadros negros)."""
    c = [x for x in (it.get("color") or []) if x[0] > 0.05]
    if not c:
        return None
    luz = sum(x[0] for x in c) / len(c)
    negro = sum(x[1] for x in c) / len(c)
    sat = sum(x[2] for x in c) / len(c)
    cg = [x for x in c if x[6] > 0.02 and sum(x[3:6]) > 0]
    cal = sum((x[3] - x[5]) / (x[3] + x[4] + x[5]) for x in cg) / len(cg) if cg else 0.0
    gris = sum(x[6] for x in c) / len(c)
    return [luz, negro, sat, cal, gris]


def _clase(it):
    return "foto" if it["tipo"] == "foto" else "video"


Z_POR_CAMARA = True       # cada camara en su propia escala (cada una tiene su "look")


def _normalizador(items):
    """Cada camara (o al menos cada clase: fotos / videos) en su propia escala: las fotos salen mas saturadas que
    los videos de la misma escena y cada camara tiene su look, asi que se mide cuanto se aparta cada toma de lo
    tipico de SU camara."""
    por = defaultdict(list)
    for i in items:
        r = _rasgos(i)
        if r:
            por[_clase(i)].append(r)
            if Z_POR_CAMARA:
                por[_camara(i)].append(r)
    est = {}
    for c, rs in por.items():
        if len(rs) < 6:
            continue
        dims = len(rs[0])
        med = [sum(r[d] for r in rs) / len(rs) for d in range(dims)]
        dev = [max(1e-3, (sum((r[d] - med[d]) ** 2 for r in rs) / len(rs)) ** 0.5) for d in range(dims)]
        est[c] = (med, dev)

    def z(it):
        r = _rasgos(it)
        clave = _camara(it) if Z_POR_CAMARA and _camara(it) in est else _clase(it)
        if r is None or clave not in est:
            return None
        med, dev = est[clave]
        return [(a - m) / s for a, m, s in zip(r, med, dev)]
    return z


def _prob_prototipo(zv):
    """Sin material de referencia: mas claro y con paredes neutras = maquillaje; mas oscuro, saturado y sin
    neutros = fiesta (en la escala de su clase)."""
    zl, zn, zs, zc, zg = zv
    s = {"MAQUILLAJE": 0.8 * zl + 1.0 * zg,
         "IGLESIA": 0.3 - 0.4 * abs(zl) + 0.3 * zc,
         "FIESTA": -1.2 * zl + 0.6 * zs - 0.6 * zg}
    e = {k: math.exp(max(-20.0, min(20.0, v))) for k, v in s.items()}
    t = sum(e.values())
    return {k: v / t for k, v in e.items()}


# Medido con un evento real estropeando relojes a proposito: los "vecinos" de OTRAS camaras confunden (cada camara
# tiene su look); lo que mejor ordena es la luz/color en la escala de la propia camara + el orden de sus archivos.
MEZCLA_VECINOS = 0.0      # peso de los vecinos ya clasificados frente al prototipo (luz / color)
POSICION = 2.0            # empujon por el lugar en la secuencia de la camara
CRUZAR_CLASE = False      # comparar fotos con videos (en escalas distintas) cuando falta referencia


def _probs_contenido(objetivos, refs, z, etiqueta="momento"):
    """{id(item): {momento: prob}}: mezcla de los 9 vecinos mas parecidos de la MISMA clase (si hay suficientes)
    con el prototipo de luz y color."""
    pools = defaultdict(list)
    for i in refs:
        zi = z(i)
        if zi is not None and i.get(etiqueta) in MOMENTOS:
            pools[_clase(i)].append((zi, i[etiqueta]))
    todos = [x for p in pools.values() for x in p]
    probs = {}
    for it in objetivos:
        zt = z(it)
        if zt is None:
            continue
        proto = _prob_prototipo(zt)
        pool = pools.get(_clase(it)) or []
        if (len(pool) < 12 or len({m for _, m in pool}) < 2) and CRUZAR_CLASE:
            pool = todos
        if len(pool) < 12 or len({m for _, m in pool}) < 2:
            probs[id(it)] = proto
            continue
        cerca = sorted((sum((a - b) ** 2 for a, b in zip(zt, zr)) ** 0.5, m) for zr, m in pool)[:9]
        p = {m: 0.3 for m in MOMENTOS}
        for dist, m in cerca:
            p[m] += 1.0 / (dist + 0.3)
        t = sum(p.values())
        mix = {m: (p[m] / t) ** MEZCLA_VECINOS * proto[m] ** (1 - MEZCLA_VECINOS) for m in MOMENTOS}
        t = sum(mix.values())
        probs[id(it)] = {m: v / t for m, v in mix.items()}
    return probs


def _cortes_en_orden(seq, probs, posicion=0.0):
    """Reparte una secuencia ordenada en MAQUILLAJE -> IGLESIA -> FIESTA (cada tramo puede quedar vacio)
    maximizando la probabilidad de cada archivo. posicion > 0 suma un empujon suave por el lugar en la
    secuencia (lo primero suele ser maquillaje y lo ultimo fiesta). Programacion dinamica O(n)."""
    n = len(seq)
    lp = {m: [0.0] for m in MOMENTOS}
    for k, it in enumerate(seq):
        p = probs.get(id(it)) or {m: 1.0 / 3 for m in MOMENTOS}
        x = (k + 0.5) / max(1, n)
        empuje = {"MAQUILLAJE": -x, "IGLESIA": -abs(x - 0.5), "FIESTA": -(1 - x)}
        for m in MOMENTOS:
            lp[m].append(lp[m][-1] + math.log(max(1e-6, p[m])) + posicion * empuje[m])
    M, I, F = (lp[m] for m in MOMENTOS)
    mejor = None
    mejor_a, mejor_a_val = 0, M[0] - I[0]
    for b in range(n + 1):
        if M[b] - I[b] > mejor_a_val:
            mejor_a, mejor_a_val = b, M[b] - I[b]
        val = mejor_a_val + I[b] + F[n] - F[b]
        if mejor is None or val > mejor[0]:
            mejor = (val, mejor_a, b)
    _, a, b = mejor
    return [MOMENTOS[0] if k < a else MOMENTOS[1] if k < b else MOMENTOS[2] for k in range(n)]


# ------------------------------------------------------------------ clasificacion por hora
def _min(hora_iso, fecha):
    dt = datetime.datetime.fromisoformat(hora_iso)
    return (dt - datetime.datetime.combine(fecha, datetime.time())).total_seconds() / 60.0


def _hhmm(minutos):
    minutos = int(max(0, minutos))
    return "%02d:%02d" % (minutos // 60, minutos % 60)


def _a_min(hhmm):
    h, m = str(hhmm).strip().split(":")
    return int(h) * 60 + int(m)


def _auto(items, fecha):
    """Propone la hora de inicio de IGLESIA y FIESTA: por lo que se VE (luz y color de cada toma, en orden) afinado con
    los huecos del dia; si no hay suficiente material medido, solo con los huecos."""
    try:
        por_ia = _auto_ia(items, fecha)
    except Exception:
        por_ia = None
    if por_ia:
        return por_ia
    try:                                                 # (1-dic) lo que ve CLIP en cada foto y toma
        por_clip = _auto_clip(items, fecha)
    except Exception:
        por_clip = None
    if por_clip:
        return por_clip
    try:
        por_contenido = _auto_contenido(items, fecha)
    except Exception:
        por_contenido = None
    return por_contenido or _auto_huecos(items, fecha)


IA_CORTES_MIN = 3             # videos de cada momento (con hora fiable y momento visto por la IA) para cortar por la IA
IA_VOTO_MAX_S = 120.0         # (7-dic) una toma vota con la raiz de su duracion, hasta esto (_auto_ia)


# (6-dic, la persona: «dame resultados buenos»; VISTO en la boda del 14-nov) Las mesas y el salon de la recepcion se graban
# ANTES de la ceremonia (a las 10:42, con el lugar vacio) y la IA las ve bien («Mesas decoradas para la recepcion»: FIESTA),
# pero el dia en orden (MAQUILLAJE -> IGLESIA -> FIESTA) o las obligaba a ser IGLESIA o adelantaba la FIESTA a las 10:41 y
# la ceremonia entera caia en FIESTA. Una toma de DETALLE SIN GENTE que la IA ve como FIESTA es decoracion de la fiesta
# la graben cuando la graben: no entra al orden del dia y se queda en FIESTA.
# «Sin gente»: ninguna etiqueta de algo que HACE la gente y, por CLIP (ia_tomas «gente», 0-1 cada 2 s), media bajo
# DECO_GENTE_MAX (medido: tomas con personas 0,95-1,0; mesas, arcos y letreros 0,3-0,85, tambien con FOTOS de los novios
# o de niños en la mesa, que la IA etiqueta «novia, novio, niños»). Sin la medida de CLIP, tampoco esas etiquetas.
ETIQUETAS_HACEN = frozenset(("maquillaje", "peinado", "sacerdote", "cortejo", "beso", "votos", "familia", "grupo", "baile",
                             "primer_baile", "brindis", "dj", "entrada", "risas", "lagrimas"))
ETIQUETAS_SON = frozenset(("novia", "novio", "festejada", "niños"))
DECO_GENTE_MAX = 0.9


def es_decoracion(it):
    """(6-dic) La toma es de DECORACION, sin gente: la IA la etiqueta «detalle» y nada que HAGA la gente, y CLIP ve
    gente en menos de DECO_GENTE_MAX (sin esa medida: tampoco «novia / novio / niños»). La usa tambien el armado
    (build_trailers: tope de decoracion en la ceremonia y la fiesta)."""
    # (6-dic, VISTO en la boda CC: «novia en el balcón» desde el dron —gente chica para CLIP— pasaba por decoración y se
    # iba a la ceremonia) las aéreas no: ven el lugar y a la gente desde lejos
    if it.get("tipo") in ("foto", "dron"):
        return False
    ia = it.get("ia") or {}
    et = set(ia.get("etiquetas") or ())
    if "detalle" not in et or et & ETIQUETAS_HACEN:
        return False
    gente = [float(x) for x in (it.get("ia_tomas") or {}).get("gente") or () if isinstance(x, (int, float))]
    if gente:
        return sum(gente) / len(gente) < DECO_GENTE_MAX
    return not (et & ETIQUETAS_SON)


# (8-dic tarde, la persona, con 038 —la mesa decorada—, 007 —el lugar de la ceremonia—, 009 —el jardín—, 010 —la novia
# junto al vestido— y 011 —el vestido colgado—: «todas estas son tomas video vertical B-roll (toma de apoyo)») el PAPEL
# de cada toma: B-ROLL = toma de apoyo (decoración, el lugar, detalles, el vestido, un retrato: nada del orden del día
# pasa en ella) y A-ROLL = toma principal (pasa algo: maquillan, la ceremonia, bailan, el pastel, brindan, salen)
ETIQUETAS_FUERTES = frozenset(("maquillaje", "peinado", "anillos", "altar", "sacerdote", "cortejo", "beso", "votos",
                               "baile", "primer_baile", "pastel", "brindis", "dj"))
BROLL_CLAVE = 0.7             # un momento clave de la IA de las tomas desde aquí: pasa algo (A-roll)
BROLL_FESTEJADA = 0.8         # una toma «detalle» con la festejada reconocida por debajo de esto: no es de ella


def papel(it):
    """"B" (B-roll: toma de apoyo), "A" (A-roll: toma principal) o "" (foto, o la IA no la vio)."""
    if it.get("tipo") == "foto":
        return ""
    if it.get("tipo") == "dron":
        return "B"                               # la aérea muestra el lugar: de apoyo
    ia = it.get("ia") or {}
    et = set(ia.get("etiquetas") or ())
    if not ia.get("escena") and not et:
        return ""
    if es_decoracion(it):
        return "B"
    visto = str((ia.get("detalle") or {}).get("papel") or "")
    if visto in ("A", "B"):                      # (8-dic tarde) la IA miró la toma de principio a fin y lo dijo
        return visto
    tm = it.get("ia_tomas") or {}
    try:
        fest = max([float(x) for x in tm.get("festejada") or () if isinstance(x, (int, float))] or [0.0])
        claves = [c for c in tm.get("clave") or () if len(c) == 3 and float(c[2]) >= BROLL_CLAVE]
    except (TypeError, ValueError):
        fest, claves = 0.0, []
    if "detalle" in et and fest < BROLL_FESTEJADA and not (et & ETIQUETAS_FUERTES):
        return "B"                               # el lugar o un detalle (aunque la IA nombre a los novios de paso)
    if et & (ETIQUETAS_HACEN | ETIQUETAS_FUERTES) or claves or {"novia", "novio"} <= et:
        return "A"
    return "B"


PAPEL_TEXTO = {"B": "B-ROLL (TOMA DE APOYO)", "A": "A-ROLL (TOMA PRINCIPAL)"}


# (7-dic, boda 27-nov: «Grupo familiar posando al finalizar la ceremonia», 43 tomas de 20:40 a 21:37) la sesión de fotos
# con la familia: la IA la llama «iglesia» y las caras sonríen a la cámara (emoción ~0,87 contra ~0,4 de los votos)
_POSADO = re.compile(r"\bpos(?:a|an|ando|ado|ados|ada|adas|e|en)\b|\bfotos? (?:familiar(?:es)?|de (?:grupo|familia))\b",
                     re.I)
# solo GRUPOS: la novia sola, los novios o los novios con el pastel posando son los planos lindos de un tráiler
# (8-dic noche, VISTO en Horizontal 1 y 2 de la misma boda: 24 s seguidos de fotos con invitados y el tope de lo
# posado no cambiaba NINGUNA: la escena dice «Novios posan con una invitada», «con un niño», «y una señora», en
# singular) también uno solo que posa con ellos; «mujer», «hombre» y «persona» en singular NO: así llama la IA a la novia
_GRUPO = re.compile(r"\b(?:familia|familiar(?:es)?|grupo|invitad[oa]s?|acompañantes?|mujeres|hombres|amig[oa]s?|damas|"
                    r"padrinos?|madrinas?|chambelan(?:es)?|personas|gente|niñ[oa]s?|señor(?:a|as|es)?|abuel[oa]s?|"
                    r"pap[aá]s?|mam[aá]s?|herman[oa]s?)\b", re.I)


def es_posado(it):
    """(7-dic) La toma es un GRUPO POSANDO para la foto (lo dice la escena que vio la IA): no cuenta para el orden del día
    (`_auto_ia`) y su sonrisa a la cámara no es emoción (armar_ref.emocionar, build_trailers.heroe)."""
    if (it or {}).get("tipo") in ("foto", "dron"):
        return False
    escena = str(((it or {}).get("ia") or {}).get("escena") or "")
    # (8-dic noche, mejora 20) si la IA grande ya lo dijo en su campo cerrado («accion»), no se adivina del texto: posan
    # y el sujeto es la familia o los invitados (o el texto nombra a un grupo). Los novios posando solos son la sesión.
    det = ((it or {}).get("ia") or {}).get("detalle") or {}
    if det.get("accion"):
        try:
            import mejoras
            usar = mejoras.activa(19)
        except Exception:
            usar = True
        if usar:
            if det["accion"] == "posan":
                import derivados_personas
                if derivados_personas.posado_falso(it):          # (2896) una bendición o un baile no es un posado
                    return False
            return det["accion"] == "posan" and (
                det.get("quien") in ("familia", "invitados")
                or bool(_GRUPO.search(escena + " " + str(det.get("que_pasa") or ""))))
    return bool(_POSADO.search(escena)) and bool(_GRUPO.search(escena))


def _decoracion(it):
    """El momento («IGLESIA» o «FIESTA») de una toma de decoracion que la IA ve de la ceremonia (el arco y las sillas ya
    puestos, la fachada) o de la fiesta (las mesas, el salon): va a ESE momento, se grabe cuando se grabe, y no cuenta
    para el orden del dia (se graba en la mañana, entre el maquillaje y el vestido). None si no lo es."""
    m = str((it.get("ia") or {}).get("momento") or "").upper()
    return m if m in ("IGLESIA", "FIESTA") and es_decoracion(it) else None


# (7-dic, boda 27-nov: el primer baile de 18:49-19:03, en el mismo jardín de la ceremonia, la IA lo veía «iglesia» y la
# FIESTA empezaba a las 19:06) lo que la IA vio PASAR en la toma corrige el momento que le puso a la toma entera: primer
# baile, pastel o brindis sin votos ni anillos = FIESTA; votos o anillos sin nada de eso = IGLESIA
VOTO_FIESTA = frozenset(("primer_baile", "pastel", "brindis"))
VOTO_IGLESIA = frozenset(("votos", "anillos"))


def _voto_ia(it):
    """El momento con que vota una toma en _auto_ia: el que vio la IA, corregido por lo que vio pasar en sus cuadros."""
    ia = it.get("ia") or {}
    m = str(ia.get("momento") or "").upper()
    ks = {k for ins in ia.get("instantes") or () if isinstance(ins, (list, tuple)) and len(ins) > 1
          for k in (ins[1] or ())}
    if m == "IGLESIA" and ks & VOTO_FIESTA and not ks & VOTO_IGLESIA:
        return "FIESTA"
    if m == "FIESTA" and ks & VOTO_IGLESIA and not ks & VOTO_FIESTA:
        return "IGLESIA"
    return m


def _auto_ia(items, fecha):
    """(1.9.3, boda de JUTIAPA, armado de prueba) Los cortes por luz y color dejaban IGLESIA a las 17:26 y FIESTA a las
    21:10 (el salon blanco y bien iluminado «parece iglesia») cuando la IA veia, en orden perfecto, MAQUILLAJE hasta
    las 15:14, la ceremonia de 15:53 a 16:39 y la fiesta desde las 17:32: el cortejo y los votos caian en MAQUILLAJE y
    el primer baile en IGLESIA. Con al menos IA_CORTES_MIN videos de cada momento (hora fiable), los dos cortes son los
    que dejan menos videos en el momento equivocado (el dia va MAQUILLAJE -> IGLESIA -> FIESTA); cada momento empieza
    un minuto antes de su primer video. Si no hay con que, None (lo de siempre)."""
    # (7-dic, VISTO en la boda 27-nov, ceremonia y fiesta en el mismo jardín: la ceremonia de 18:22 a 18:47 caía en la
    # FIESTA y la IGLESIA se rellenaba repitiendo diez veces a los invitados esperando) las 43 tomas de la familia
    # posando a las 20:40-21:37 la IA las ve «iglesia» y el día no llegaba al 80 % en orden (0,70): deciden CLIP, que
    # cortaba a las 18:24. Lo posado no dice qué momento es (se posa en cualquiera) y no vota; y cada toma vota según
    # cuánto se vio de ella (raíz de su duración, hasta IA_VOTO_MAX_S): los votos de 3 minutos pesan más que un vistazo
    # de 3 s. Medido: 0,83 en orden, IGLESIA 18:02 y FIESTA 19:06
    vs = sorted((_min(i["hora"], fecha), _voto_ia(i),
                 math.sqrt(max(1.0, min(float(i.get("dur") or 1.0), IA_VOTO_MAX_S)))) for i in items
                if i.get("tipo") != "foto" and i.get("reloj") in ("ok", "corregido", "manual")
                and not _decoracion(i) and not es_posado(i))
    vs = [(m, x, w) for m, x, w in vs if x in ("MAQUILLAJE", "IGLESIA", "FIESTA")]
    if any(sum(1 for _, x, _w in vs if x == mom) < IA_CORTES_MIN for mom in ("MAQUILLAJE", "IGLESIA", "FIESTA")):
        return _auto_ia_sin_fiesta(vs, items, fecha) or _auto_ia_sin_preparativos(vs, items, fecha)
    n = len(vs)
    total = sum(w for _, _, w in vs)
    # errores si [0, a) es MAQUILLAJE, [a, b) IGLESIA y [b, n) FIESTA (sumas acumuladas: O(n^2))
    acum = {mom: [0.0] for mom in ("MAQUILLAJE", "IGLESIA", "FIESTA")}
    for _, x, w in vs:
        for mom in acum:
            acum[mom].append(acum[mom][-1] + (w if x == mom else 0.0))
    mejor = None
    for a in range(1, n):
        for b in range(a + 1, n):
            buenos = acum["MAQUILLAJE"][a] + (acum["IGLESIA"][b] - acum["IGLESIA"][a]) + \
                (acum["FIESTA"][n] - acum["FIESTA"][b])
            if mejor is None or buenos > mejor[0]:
                mejor = (buenos, a, b)
    if mejor is None or mejor[0] < 0.8 * total:        # la IA no cuenta un dia en orden: que decidan los de siempre
        return _auto_ia_sin_fiesta(vs, items, fecha)
    _, a, b = mejor
    # (6-dic, VISTO en la boda civil CC: la ceremonia, en las mesas del jardin, la IA chica la vio casi toda como
    # «recepcion» y el mejor corte dejaba de IGLESIA un solo video —el dron de la novia en el balcon— y la firma ante el
    # notario en la FIESTA) la ceremonia, que la IA cierra por los dos lados, tiene que tener en SU tramo al menos
    # IA_CORTES_MIN videos que la IA vio de ceremonia; si no, la IA no cuenta ese dia y deciden CLIP o la luz y el color
    # (en la CC, 17:13-17:55: la ceremonia). El maquillaje y la fiesta no: van hasta el borde del dia y en la boda 14-nov
    # la fiesta, con el reloj de su camara dudoso, tenia un solo video con hora fiable
    if sum(1 for _, x, _w in vs[a:b] if x == "IGLESIA") < IA_CORTES_MIN:
        return None
    ini_i, ini_f = vs[a][0] - 1, vs[b][0] - 1
    # (14-dic, VISTO en la boda 14-nov: una sola toma de la novia bajo el arco a las 11:25, una hora antes de que
    # empezara la ceremonia —12:31—, adelantaba la IGLESIA y 75 fotos de la novia en bata entraban en ella) la
    # ceremonia empieza en su tramo de más peso; lo suelto de antes, si pesa poco, es de los preparativos
    tramo = _tramo_ceremonia(vs[a:b])
    if tramo and tramo[0][0] - 1 > ini_i:
        antes = sum(w for m, x, w in vs[a:b] if x == "IGLESIA" and m < tramo[0][0])
        if antes < IA_SUELTO_MAX * sum(w for _, w in tramo):
            ini_i = tramo[0][0] - 1
    mins = sorted(_min(i["hora"], fecha) for i in items if i.get("hora") and i.get("reloj") != "dudoso")
    if _mejora(1886):
        ini_i = _con_su_llegada(ini_i, vs, mins)
    if ini_f - ini_i < 10:
        return None
    return [["MAQUILLAJE", "00:00"], ["IGLESIA", _hhmm(ini_i)], ["FIESTA", _hhmm(ini_f)]]


LLEGADA_MIN = 10.0            # (mejora 1886) lo grabado hasta esto antes de la ceremonia...
LLEGADA_PAUSA = 20.0          # ...justo después de una pausa así de larga (el traslado) es la llegada


def _con_su_llegada(ini_i, vs, mins):
    """(15-dic, mejora 1886. VISTO en la boda 27-nov: después de 40 min sin grabar —el traslado—, la novia posando en el
    lugar y la llegada, de 18:01 a 18:04, quedaban en el MAQUILLAJE y la sesión partida en dos, porque la IGLESIA empezaba
    en su primer voto, a las 18:07; antes del arreglo del 14-dic cortaba a las 18:02, lo que la persona dio por bueno)
    lo grabado en los LLEGADA_MIN antes de la ceremonia, si viene tras una pausa de LLEGADA_PAUSA y nada de eso la IA lo
    ve de maquillaje, es la llegada: va con la ceremonia. En la 14-nov no cambia nada (las fotos de la novia en bata
    siguen hasta las 12:29, sin pausa, pegadas a la ceremonia)."""
    t = ini_i + 1
    cerca = [m for m in mins if t - LLEGADA_MIN <= m < t]
    if not cerca:
        return ini_i
    primero = cerca[0]
    antes = [m for m in mins if m < primero]
    if not antes or primero - antes[-1] < LLEGADA_PAUSA:
        return ini_i
    if any(x == "MAQUILLAJE" for m, x, _w in vs if primero <= m < t):
        return ini_i
    return min(ini_i, primero - 1)


# (14-dic, VISTO en la boda 14-nov: ceremonia en el jardín de 12:31 a 15:02 —la entrada con la niña de las flores, los
# votos, el beso, la salida— y de la fiesta casi no hay video: Gemma veía 3 tomas «fiesta», las tres EN la ceremonia, y
# _auto_ia no cortaba; CLIP cortaba IGLESIA 10:43 y FIESTA 11:32: la ceremonia entera caía en la FIESTA y la sesión de
# la novia con el vestido en la IGLESIA) si la IA cuenta el día en orden SIN fiesta en los videos, la ceremonia es su
# tramo más denso de tomas de ceremonia (seguidas, sin huecos de más de IA_CEREMONIA_HUECO) y la fiesta empieza al
# acabar ese tramo. Medido ahí: IGLESIA 12:30, FIESTA 15:03.
IA_CEREMONIA_HUECO = 60       # minutos sin tomas de ceremonia que cortan su tramo (en la 14-nov, misa con 47 y 51 min sin video)
IA_CEREMONIA_MIN = 6          # tomas de ceremonia en ese tramo, como poco
IA_FIESTA_PARTE = 0.10        # parte del material (con hora) que tiene que quedar después de la ceremonia


IA_SUELTO_MAX = 0.25          # lo de ceremonia suelto antes de su tramo, si pesa menos que esto de él, no la adelanta


def _auto_ia_sin_preparativos(vs, items, fecha):
    """(22-dic, mejora 2593; VISTO en los dos últimos eventos de la persona, que no traían preparativos: en el XV 19-dic la
    IA vio la misa de 14:02 a 15:06 y la fiesta desde las 18:14, y en la boda 19-dic la ceremonia de 16:04 a 17:30 y el
    salón desde las 17:43; como `_auto_ia` pide 3 videos de CADA momento, los cortes salían de la luz y el color: IGLESIA
    18:12 y FIESTA 20:05, IGLESIA 17:34 y FIESTA 19:31) Los cortes cuando la IA casi no ve preparativos: la hora que deja
    menos videos en el momento equivocado entre la ceremonia y la fiesta. Cada una empieza un minuto antes de su primer
    video; lo grabado antes de la ceremonia (las fotos que la IA no mira) sigue siendo de los preparativos. O None."""
    if not _mejora(2593) or sum(1 for _, x, _w in vs if x == "MAQUILLAJE") >= IA_CORTES_MIN:
        return None
    vs = [v for v in vs if v[1] != "MAQUILLAJE"]
    n, total = len(vs), sum(w for _, _x, w in vs)
    igl, fie = [0.0], [0.0]
    for _, x, w in vs:
        igl.append(igl[-1] + (w if x == "IGLESIA" else 0.0))
        fie.append(fie[-1] + (w if x == "FIESTA" else 0.0))
    mejor = max(((igl[b] + fie[n] - fie[b], b) for b in range(1, n)), default=None)
    if mejor is None or mejor[0] < 0.8 * total:
        return None
    cer = [m for m, x, _w in vs[:mejor[1]] if x == "IGLESIA"]
    fies = [m for m, x, _w in vs[mejor[1]:] if x == "FIESTA"]
    if len(cer) < IA_CORTES_MIN or len(fies) < IA_CORTES_MIN:
        return None
    mins = sorted(_min(i["hora"], fecha) for i in items if i.get("hora") and i.get("reloj") != "dudoso")
    ini_i, ini_f = _con_su_llegada(cer[0] - 1, vs, mins), fies[0] - 1
    antes = [m for m in mins if m < fies[0] and m > cer[-1]]      # lo de justo antes, tras una pausa, llega con la fiesta
    if antes and fies[0] - LLEGADA_MIN <= antes[-1]:
        juntos = [m for m in antes if m >= fies[0] - LLEGADA_MIN]
        if juntos[0] - max([m for m in mins if m < juntos[0]], default=cer[-1]) >= LLEGADA_PAUSA:
            ini_f = juntos[0] - 1
    if ini_f - ini_i < 10:
        return None
    return [["MAQUILLAJE", "00:00"], ["IGLESIA", _hhmm(max(0, ini_i))], ["FIESTA", _hhmm(ini_f)]]


FASE_MOMENTO = {"recepcion": "FIESTA", "fiesta": "FIESTA", "ceremonia": "IGLESIA"}


def _momento_por_la_fase(items):
    """(22-dic, mejora 2593) El momento que vio la IA en la primera mirada (3 cuadros de la toma, sin saber la hora),
    corregido por la «fase» que dijo al verla de principio a fin (12 cuadros, con su lugar en el orden del día). MEDIDO en
    131 tomas de tres eventos, vistas por la 12B: coinciden en 120; donde la primera dice IGLESIA y la fase recepción
    —los novios entre confeti y humo en el salón, el discurso con micrófono, la quinceañera entre las mesas del jardín—
    acierta la fase, 3 de 3; «sesión» (la festejada posando bajo el arco de flores de la fiesta) no dice qué momento es:
    lo dicen su hora y sus vecinas. Cambia it["ia"] por una copia: lo guardado queda como lo dijo la IA. -> cuántas."""
    if not _mejora(2593):
        return 0
    n = 0
    for it in items:
        ia = it.get("ia") or {}
        det = ia.get("detalle") or {}
        if it.get("tipo") == "foto" or det.get("ia") != "12B":
            continue
        m, fase = str(ia.get("momento") or "").upper(), det.get("fase")
        nuevo = m
        if m == "IGLESIA" and fase in ("recepcion", "fiesta"):
            nuevo = "FIESTA"
        elif m == "IGLESIA" and fase == "sesion":
            nuevo = "OTRO"
        elif m in ("", "OTRO") and fase in FASE_MOMENTO:
            nuevo = FASE_MOMENTO[fase]
        elif m == "FIESTA" and fase == "ceremonia" and _mejora(2915) and not (
                det.get("accion") in ("posan", "abrazan") and det.get("clave") in (None, "", "ninguno")):
            # (24-dic, mejora 2915; faltaba el otro sentido) la ceremonia en el salón, con las mesas puestas: la primera mirada
            # (3 cuadros) dice fiesta y, de principio a fin, ceremonia. MEDIDO en 12 eventos ya analizados: pasa en 6 de 547
            # tomas y acierta la fase en 5; la otra eran abrazos para la foto: lo posado y los abrazos sueltos no cambian
            nuevo = "IGLESIA"
        if nuevo != m:
            it["ia"] = dict(ia, momento=nuevo, momento_1=ia.get("momento"))
            n += 1
    return n + _salida_de_la_ceremonia(items)


SALIDA_TRAS_MIN = 10          # la salida de los novios llega, a lo más, estos minutos después de la última toma de la ceremonia


LUGAR_CEREMONIA_MIN = 3       # tomas de ceremonia (con su GPS) para decir «la ceremonia fue aquí»
LUGAR_ENTRE_MIN = 45.0        # una toma sin GPS entre dos del mismo sitio, a menos de esto una de otra, se grabó allí


SALON_VECES = 4               # en el sitio de la fiesta, tantas tomas de fiesta por cada una «de ceremonia»: allí no hubo ceremonia
SALON_FOTOS_MIN = 60.0        # una foto (sin GPS) entre dos videos del salón, a menos de esto uno de otro, se hizo allí


def _momento_por_el_lugar(items, fotos=False):
    """(25-dic, mejora 3084; VISTO en la boda 62: 4 videos y 25 fotos de las 15:32 a las 15:44 —los papás poniéndole el velo a la
    novia, la salida de la casa y el carro— eran «CEREMONIA»; la iglesia empieza a las 15:51) ANTES DE LLEGAR AL LUGAR DE LA
    CEREMONIA NO HAY CEREMONIA: si el GPS de una toma es el del sitio donde se arreglan, y la ceremonia fue en otro, esa toma es de los
    preparativos aunque la novia ya lleve el velo. Las fotos, sin GPS, siguen al video más cercano (_por_lo_visto). No se toca
    si allí hubo tanta ceremonia como preparativos (una boda civil en casa) ni una toma con anillos, votos o altar. -> cuántas.
    (31-dic, VISTO en la boda 82: los papás bendiciendo a los novios en el salón, 17:44 a 18:25, eran «CEREMONIA» y salían antes que los
    votos; el GPS ya decía el viaje de las 17:31 a las 17:43, pero la IA ve «altar» en la mesa adornada y ocho fotos sin GPS ganaban a los
    videos) en EL SALÓN —el sitio de después, casi todo fiesta y sin anillos, votos ni firma— ni el «altar» ni las fotos (fotos: con las
    cámaras ya en hora) son de la ceremonia."""
    if not _mejora(3084):
        return 0
    try:
        import derivados
        gps = derivados._gps_de(items)
        vs = sorted(((_dt(i), i) for i in items if id(i) in gps and i.get("tipo") != "foto" and i.get("reloj") != "dudoso"
                     and _dt(i) is not None and (gps[id(i)][2] is None or gps[id(i)][2] <= derivados.PRECISION_MAX_M)),
                    key=lambda x: x[0])
        de, _centros = derivados._agrupar([(gps[id(i)][0], gps[id(i)][1]) for _d, i in vs])
    except Exception:
        return 0
    # las que no traen GPS (el dron, la otra cámara) entre dos que sí del mismo sitio: estaban allí
    firmes = [(d, i, g) for (d, i), g in zip(vs, de) if g is not None]
    suyas, juntas = {id(i) for _d, i in vs}, list(firmes)
    for i in items:
        d = _dt(i) if i.get("tipo") != "foto" and id(i) not in suyas and i.get("reloj") != "dudoso" else None
        k = next((k for k, x in enumerate(firmes) if x[0] > d), 0) if d is not None else 0
        if k and firmes[k - 1][2] == firmes[k][2] and \
                (firmes[k][0] - firmes[k - 1][0]).total_seconds() <= 60.0 * LUGAR_ENTRE_MIN:
            juntas.append((d, i, firmes[k][2]))
    juntas.sort(key=lambda x: x[0])
    vs, de = [(d, i) for d, i, _g in juntas], [g for _d, _i, g in juntas]

    def momento(i):
        return str((i.get("ia") or {}).get("momento") or "").upper()
    cuenta = {}
    for (_d, i), g in zip(vs, de):
        if g is not None and momento(i) in MOMENTOS:
            cuenta.setdefault(g, dict.fromkeys(MOMENTOS, 0))[momento(i)] += 1
    if len(cuenta) < 2:
        return 0
    donde = max(sorted(cuenta), key=lambda g: cuenta[g]["IGLESIA"])
    de_ceremonia = [d for (d, i), g in zip(vs, de) if g == donde and momento(i) == "IGLESIA"]
    if len(de_ceremonia) < LUGAR_CEREMONIA_MIN or 2 * len(de_ceremonia) < sum(cuenta[donde].values()):
        return 0
    medio, n = de_ceremonia[len(de_ceremonia) // 2], 0
    if 4 * (cuenta[donde]["MAQUILLAJE"] + cuenta[donde]["FIESTA"]) <= cuenta[donde]["IGLESIA"]:
        # y al revés: en un sitio donde solo hubo ceremonia, lo que parecía otra cosa (los invitados esperando en la puerta, la
        # novia de espaldas camino a la entrada) también es de la ceremonia. Hasta la última: después, el GPS del teléfono tarda en
        # enterarse de que ya se fueron (VISTO: el callejón con humo, camino a la casa, 25 min después)
        for (d, i), g in zip(vs, de):
            if g == donde and d <= de_ceremonia[-1] and momento(i) != "IGLESIA":
                i["ia"] = dict(i.get("ia") or {}, momento="IGLESIA",
                               momento_1=(i.get("ia") or {}).get("momento_1") or (i.get("ia") or {}).get("momento"))
                n += 1
    rito = {g for (d, i), g in zip(vs, de) if d > de_ceremonia[-1]
            and ((i.get("ia") or {}).get("detalle") or {}).get("clave") in ("anillos", "votos", "firma")}
    salon = {g for g, c in cuenta.items() if g != donde and g not in rito and c["FIESTA"] >= SALON_VECES * max(1, c["IGLESIA"])}
    for i in items if fotos and salon else ():
        d = _dt(i) if i.get("tipo") == "foto" and i.get("reloj") != "dudoso" and momento(i) == "IGLESIA" else None
        k = next((k for k, x in enumerate(firmes) if x[0] > d), 0) if d is not None else 0
        if k and firmes[k][2] in salon and firmes[k - 1][2] == firmes[k][2] and firmes[k - 1][0] > de_ceremonia[-1] and \
                (firmes[k][0] - firmes[k - 1][0]).total_seconds() <= 60.0 * SALON_FOTOS_MIN:
            i["ia"] = dict(i["ia"], momento="FIESTA", momento_1=i["ia"].get("momento_1") or i["ia"].get("momento"))
            n += 1
    for (d, i), g in zip(vs, de):
        # antes, en el sitio donde se arreglan: preparativos; después, en el de la fiesta (o de vuelta en casa): fiesta
        otro = "MAQUILLAJE" if d < medio else "FIESTA" if d > de_ceremonia[-1] else None
        if g is None or g == donde or otro is None or momento(i) != "IGLESIA" or cuenta[g][otro] <= cuenta[g]["IGLESIA"]:
            continue
        ia = i["ia"]
        if not (g in salon and otro == "FIESTA") and (
                (ia.get("detalle") or {}).get("clave") in ("anillos", "votos", "beso", "firma") or
                {"altar", "bancas"} & set(ia.get("etiquetas") or ())):
            continue
        i["ia"] = dict(ia, momento=otro, momento_1=ia.get("momento_1") or ia.get("momento"), en_casa=otro == "MAQUILLAJE")
        n += 1
    return n


VIAJE_MIN, VIAJE_PRUEBAS = 8.0, 3        # minutos sin grabar que son el viaje; tomas que prueban la casa y la iglesia


def _antes_del_viaje(items):
    """(29-dic, mejora 3292; VISTO en la boda 72: la novia posando con la camioneta frente a su casa, 11 tomas, era «CEREMONIA» y las de
    un minuto antes «preparativos») Lo de `_momento_por_el_lugar` para una cámara SIN GPS. Entre la última toma arreglándose y la
    primera que enseña el altar o las bancas está el viaje: el rato más largo sin grabar. Lo de antes del viaje es de los preparativos,
    aunque la novia ya vaya vestida. No se toca lo que enseña la iglesia ni si no hay un viaje claro. -> cuántas."""
    if not _mejora(3292):
        return 0
    try:
        import otro
        if otro.activo():
            return 0
    except Exception:
        pass
    vs = sorted(((d, i) for d, i in ((_dt(i), i) for i in items if i.get("tipo") != "foto" and i.get("reloj") != "dudoso")
                 if d is not None), key=lambda x: x[0])

    def momento(i):
        return str((i.get("ia") or {}).get("momento") or "").upper()

    def en_la_iglesia(i):
        ia = i.get("ia") or {}
        return bool({"altar", "bancas"} & set(ia.get("etiquetas") or ())) or \
            (ia.get("detalle") or {}).get("clave") in ("anillos", "votos", "firma")
    dentro = [k for k, (_d, i) in enumerate(vs) if momento(i) == "IGLESIA" and en_la_iglesia(i)]
    if len(dentro) < VIAJE_PRUEBAS:
        return 0
    casa = [k for k in range(dentro[0]) if momento(vs[k][1]) == "MAQUILLAJE"]
    if len(casa) < VIAJE_PRUEBAS:
        return 0
    huecos = [((vs[k + 1][0] - vs[k][0]).total_seconds() / 60.0, k) for k in range(casa[-1], dentro[0])]
    viaje, ultima = max(huecos, key=lambda x: (x[0], -x[1]))
    if viaje < VIAJE_MIN:
        return 0
    n = 0
    for _d, i in vs[casa[-1] + 1:ultima + 1]:
        ia = i.get("ia") or {}
        if not ia or en_la_iglesia(i) or (ia.get("detalle") or {}).get("fase") in ("recepcion", "fiesta"):
            continue
        i["ia"] = dict(ia, momento="MAQUILLAJE", momento_1=ia.get("momento_1") or ia.get("momento"), en_casa=True)
        n += 1
    return n


def _salida_de_la_ceremonia(items):
    """(24-dic, mejora 2919; VISTO en una ceremonia civil hecha en el salón de la fiesta: el beso con chispas y la salida por el
    pasillo, un minuto después de los anillos, eran para la IA «bailando en la recepción») LA SALIDA ES DE LA CEREMONIA: si de
    una toma que a primera vista parece fiesta la IA grande dice «salida» y hace menos de SALIDA_TRAS_MIN de la última de la
    ceremonia, ella y las de en medio son de la ceremonia. La despedida al final de la noche no cambia. -> cuántas."""
    if not _mejora(2919):
        return 0
    vs = [(d, i) for d, i in ((_dt(i), i) for i in items if i.get("tipo") != "foto" and i.get("hora")) if d is not None]
    vs.sort(key=lambda x: x[0])

    def momento(i):
        return str((i.get("ia") or {}).get("momento") or "").upper()
    n = 0
    for k, (d, it) in enumerate(vs):
        if momento(it) != "FIESTA" or ((it["ia"].get("detalle") or {}).get("clave")) != "salida":
            continue
        j = next((j for j in range(k - 1, -1, -1) if momento(vs[j][1]) == "IGLESIA"), None)
        if j is None or (d - vs[j][0]).total_seconds() > 60.0 * SALIDA_TRAS_MIN:
            continue
        for _d, x in vs[j + 1:k + 1]:
            if momento(x) == "FIESTA":
                x["ia"] = dict(x["ia"], momento="IGLESIA", momento_1=x["ia"].get("momento_1") or x["ia"].get("momento"))
                n += 1
    return n


def _tramo_ceremonia(vs):
    """[(minuto, peso)] de las tomas de ceremonia seguidas (sin huecos de más de IA_CEREMONIA_HUECO) de más peso."""
    tramos, cur = [], []
    for m, x, w in vs:
        if x != "IGLESIA":
            continue
        if cur and m - cur[-1][0] > IA_CEREMONIA_HUECO:
            tramos.append(cur)
            cur = []
        cur.append((m, w))
    if cur:
        tramos.append(cur)
    return max(tramos, key=lambda t: sum(w for _, w in t), default=None)


def _auto_ia_sin_fiesta(vs, items, fecha):
    """Los cortes cuando la IA no ve la fiesta en los videos (ver arriba), o None."""
    if len(vs) < 2 * IA_CORTES_MIN:
        return None
    total = sum(w for _, _, w in vs)
    n = len(vs)
    acum_m, acum_i = [0.0], [0.0]
    for _, x, w in vs:
        acum_m.append(acum_m[-1] + (w if x == "MAQUILLAJE" else 0.0))
        acum_i.append(acum_i[-1] + (w if x == "IGLESIA" else 0.0))
    mejor = max(((acum_m[a] + acum_i[n] - acum_i[a], a) for a in range(1, n)), default=None)
    if mejor is None or mejor[0] < 0.8 * total or sum(1 for _, x, _w in vs[:mejor[1]] if x == "MAQUILLAJE") < IA_CORTES_MIN:
        return None
    tramo = _tramo_ceremonia(vs[mejor[1]:])
    if not tramo or len(tramo) < IA_CEREMONIA_MIN:
        return None
    ini_i, fin_i = tramo[0][0] - 1, tramo[-1][0] + 1
    # tiene que haber material DESPUÉS (fotos o videos, IA_FIESTA_PARTE de todo): si no, o el día acaba en la ceremonia o
    # la IA vio la fiesta entera como ceremonia (el baile en el mismo jardín) y aquí no se corta bien
    con_hora = [i for i in items if i.get("hora")]
    if sum(1 for i in con_hora if _min(i["hora"], fecha) > fin_i) < IA_FIESTA_PARTE * len(con_hora):
        return None
    if fin_i - ini_i < 10:
        return None
    return [["MAQUILLAJE", "00:00"], ["IGLESIA", _hhmm(ini_i)], ["FIESTA", _hhmm(fin_i)]]


# (1-dic, XV 21-nov, «mejora el análisis») Con 1 solo video que Gemma viera como ceremonia, _auto_ia no cortaba y la luz y
# el color dejaban IGLESIA a las 15:16 (la maquillaban hasta las 17:13) y FIESTA a las 17:57: la bendicion del sacerdote
# (18:39-19:25, en el jardin) caia en FIESTA y 50 fotos maquillandose en IGLESIA. CLIP (ia_tomas «mom» y los momentos
# clave) mira TODAS las fotos y tomas: con eso, el dia se reparte en orden por lo que se ve en cada archivo.
CLIP_CEREMONIA = ("bendicion", "anillos")       # momentos clave que solo pasan en la ceremonia
CLIP_MIN = 30                                   # archivos con hora fiable y lo que ve CLIP
CLIP_PISO = 0.08                                # CLIP dice 1,0 a menudo: nadie decide solo
CLIP_GEMMA = 3.0                                # lo que Gemma vio en un video pesa como 3
CLIP_LLEGADA = 0.7                              # lo festivo antes de la ceremonia, dentro de IGLESIA


def _prob_clip(it):
    """{momento: prob} de un archivo por lo que ve CLIP (la media de sus cuadros, ia_tomas «mom»), o None. Un momento
    clave de ceremonia (bendicion, anillos) lo deja en IGLESIA aunque sea en un jardin o un salon; lo que vio Gemma en
    un video suma."""
    t = it.get("ia_tomas") or {}
    mom = t.get("mom") or {}
    if not all(isinstance(mom.get(m), (int, float)) for m in MOMENTOS):
        return None
    p = {m: CLIP_PISO + (1 - 3 * CLIP_PISO) * float(mom[m]) for m in MOMENTOS}
    if any(len(x) > 1 and x[1] in CLIP_CEREMONIA for x in t.get("clave") or []):
        p = {m: (0.9 if m == "IGLESIA" else 0.05) for m in MOMENTOS}
    g = str((it.get("ia") or {}).get("momento") or "").upper()
    if g in p:
        p[g] *= CLIP_GEMMA
    s = sum(p.values())
    return {m: v / s for m, v in p.items()}


def _auto_clip(items, fecha):
    """Los dos cortes del dia por lo que ve CLIP en cada foto y toma con hora fiable (programacion dinamica en orden
    MAQUILLAJE -> IGLESIA -> FIESTA, _cortes_en_orden). Hace falta una ceremonia que se vea: al menos 2 archivos que
    CLIP o Gemma vean como IGLESIA dentro de ese tramo. Cada momento empieza en el minuto de su primer archivo.
    Medido en el XV 21-nov (370 archivos, la verdad mirada foto por foto): 275 de 350 en su momento -> 349 de 350.
    None si no hay con que (sin la IA de las tomas: lo de siempre)."""
    seq = sorted((i for i in items if i.get("reloj") in ("ok", "corregido", "manual", "audio")), key=lambda i: i["hora"])
    probs = {}
    for i in seq:
        p = _prob_clip(i)
        if p:
            probs[id(i)] = p
    seq = [i for i in seq if id(i) in probs]
    if len(seq) < CLIP_MIN:
        return None
    # la llegada de los invitados, los retratos con la familia y el cortejo en un jardin «parecen fiesta» y van ANTES de
    # la ceremonia: dentro del tramo de IGLESIA cuentan a CLIP_LLEGADA de lo que valdrian en FIESTA (sin eso, con la
    # ceremonia en el mismo lugar que la recepcion, la IGLESIA quedaba vacia). Lo que parece maquillaje, no.
    blando = {k: dict(p, IGLESIA=max(p["IGLESIA"], CLIP_LLEGADA * p["FIESTA"])) for k, p in probs.items()}
    moms = _cortes_en_orden(seq, blando, 0.0)
    if "IGLESIA" not in moms or "FIESTA" not in moms or moms[0] != "MAQUILLAJE":
        return None
    igl = [i for i, m in zip(seq, moms) if m == "IGLESIA"]
    vistos = sum(1 for i in igl if max(probs[id(i)], key=probs[id(i)].get) == "IGLESIA")
    if vistos < 2:
        return None
    mins = [_min(i["hora"], fecha) for i in seq]
    inicios = []
    for m in ("IGLESIA", "FIESTA"):
        k = moms.index(m)
        if k == 0:
            return None
        # el minuto del primero de este momento; si el ultimo del anterior cae en ese mismo minuto, el siguiente (la
        # hora se guarda en HH:MM: un corte «un minuto antes» se llevaba la bendicion de las 19:22 a FIESTA)
        c = math.floor(mins[k])
        inicios.append(c if c > mins[k - 1] else math.ceil(mins[k - 1] + 1e-6))
    if inicios[1] - inicios[0] < 10:
        return None
    return [["MAQUILLAJE", "00:00"], ["IGLESIA", _hhmm(inicios[0])], ["FIESTA", _hhmm(inicios[1])]]


# (1-dic, la persona: «aplica todo») MOMENTOS QUE PASAN UNA VEZ. CLIP marcaba «vals» en 39 archivos del XV 21-nov; mirados
# 18, solo los de 19:54-19:57 eran el vals: los demas, retratos, el baile sorpresa y la hora loca (y el armado les ponia
# el titulo «El vals»). Cada uno queda en su tramo mas denso (UNICOS: minutos); fuera de el, el vals y el primer baile
# pasan a «baile» (sigue siendo show de baile para el armado) y lo demas se quita. Lo quitado queda en «clave_fuera».
UNICOS = {"vals": (15, "baile"), "primer baile": (15, "baile"), "pastel": (20, None), "bendicion": (45, None),
          "anillos": (30, None),
          # (7-dic) los momentos de boda y XV que también pasan una vez (ia_tomas.FRASES); la coreografía puede ser
          # más de una y la hora loca dura: esas no
          "velas": (20, None), "zapatillas": (10, None), "corona": (10, None), "muneca": (10, None),
          "arras": (15, None), "lazo": (15, None), "firma": (20, None), "salida": (15, None), "ramo": (10, None),
          "liga": (10, None),
          # (VISTO en la boda del 28-nov: 74 «entrada» de 13:40 a 16:50; mirados los cuadros, la de verdad —la novia
          # con su papá hasta el novio— fue de 15:02 a 15:23, el tramo más denso; lo demás, la novia en casa o en el
          # salón). Su frase es la del altar: la entrada al salón de unos XV no la marca
          "entrada": (25, None)}


# (1-dic, «aplica todo» de las IAs locales) X-CLIP (acciones.py) mira 4 s seguidos de cada video. MEDIDO en los 27 del
# XV 21-nov: acierta el maquillaje, la bendicion (VIDEO 011) y el pastel (VIDEO 023), pero llama «vals» al dron y a la
# recepcion y «brindis» a la hora loca con los brazos arriba. Por eso solo QUITA un momento clave de CLIP cuando ve algo
# claramente distinto en esa ventana (NO_ES) y solo AGREGA los que distingue bien (SUMA, desde ACCION_MIN).
ACCION_NO_ES = ("maquillaje", "nada", "posar", "caminar")
ACCION_SUMA = {"pastel": "pastel", "bendicion": "bendicion"}
ACCION_MIN = 0.4
ACCION_VALIDA = ("vals", "primer baile", "pastel", "brindis", "beso", "abrazo", "bendicion")
# (22-dic, mejora 2568) y si en esa ventana la acción es «ninguna de estas» (mejora 2561; su tope real es 0,40), fuera las
# «velas» y el «baile» que CLIP marcó en un cuadro suelto. MEDIDO a ojo en dos XV y una boda: quita 15 marcas de 1.727 y
# solo 1 era verdad (las 9 «velas» eran luces o una fogata; el «baile», gente parada); en 463 cuadros, falsas 39 -> 31 y
# las mismas 227 bien. Probado y NO puesto: lo mismo en bendición, corona, firma o todos, o en el «baile» que nace de un
# «vals» de otra hora (_claves_unicas): se pierden ciertas
ACCION_NINGUNA = {"velas": 0.30, "baile": 0.30}


def _claves_con_acciones(items):
    """Los momentos clave de CLIP de cada VIDEO contra lo que vio X-CLIP en esa ventana de 4 s (d["acciones"]): fuera
    si ahi X-CLIP ve otra cosa clara (ACCION_NO_ES, con 0,5 o mas); y los de ACCION_SUMA que CLIP no marco, se suman.
    Cambia it["ia_tomas"] por una copia. Devuelve (quitados, sumados)."""
    quitados = sumados = 0
    for it in items:
        top = (it.get("acciones") or {}).get("top") or []
        if it.get("tipo") == "foto" or not top:
            continue
        paso = float((it.get("acciones") or {}).get("paso") or 4.0)

        def ventana(t):
            return next((x for x in top if x[0] <= t < x[0] + paso), None)
        t = it.get("ia_tomas") or {}
        nuevas, fuera = [], list(t.get("clave_fuera") or [])
        for x in t.get("clave") or []:
            w = ventana(float(x[0] or 0)) if len(x) > 1 and x[1] in ACCION_NINGUNA and _mejora(2568) else None
            if w and w[1] == "ninguna" and float(w[2]) >= ACCION_NINGUNA[x[1]]:
                fuera.append(list(x) + ["x-clip: ninguna"])
                quitados += 1
                continue
            w = ventana(float(x[0] or 0)) if len(x) > 1 and x[1] in ACCION_VALIDA else None
            if w and w[1] in ACCION_NO_ES and float(w[2]) >= 0.5:
                fuera.append(list(x) + ["x-clip: %s" % w[1]])
                quitados += 1
            else:
                nuevas.append(x)
        for w in top:
            clave = ACCION_SUMA.get(w[1])
            if clave and float(w[2]) >= ACCION_MIN and not any(
                    len(x) > 1 and x[1] == clave and abs(float(x[0] or 0) - w[0]) <= paso for x in nuevas):
                nuevas.append([w[0] + paso / 2, clave, float(w[2]), "x-clip"])
                sumados += 1
        if len(nuevas) != len(t.get("clave") or []) or fuera != list(t.get("clave_fuera") or []):
            it["ia_tomas"] = dict(t, clave=nuevas, clave_fuera=fuera)
    return quitados, sumados


def _claves_unicas(items):
    """Deja cada momento clave que pasa una vez en su tramo mas denso del dia (contando archivos, con su probabilidad).
    Cambia it["ia_tomas"] por una copia (el cache no se toca). Devuelve {clave: (desde, hasta)} en minutos del dia."""
    def minuto(it, t):
        try:
            dt = datetime.datetime.fromisoformat(it["hora"])
        except (KeyError, TypeError, ValueError):
            return None
        return dt.hour * 60 + dt.minute + dt.second / 60.0 + (dt.date().toordinal() * 1440) + float(t or 0) / 60.0
    tramos = {}
    for clave, (ancho, _otra) in UNICOS.items():
        golpes = []                                   # (minuto, prob, item)
        for it in items:
            if it.get("reloj") == "dudoso":
                continue
            mejor = {}
            for x in (it.get("ia_tomas") or {}).get("clave") or []:
                if len(x) > 2 and x[1] == clave:
                    m = minuto(it, x[0])
                    if m is not None and float(x[2] or 0) > mejor.get("p", -1):
                        mejor = {"m": m, "p": float(x[2] or 0)}
            if mejor:
                golpes.append((mejor["m"], mejor["p"], it))
        if len({id(g[2]) for g in golpes}) < 3:
            continue                                  # dos o menos: no hay de donde elegir
        golpes.sort(key=lambda g: g[0])
        mejor, j, suma = None, 0, 0.0
        for i in range(len(golpes)):                  # ventana deslizante de «ancho» minutos
            suma += golpes[i][1]
            while golpes[i][0] - golpes[j][0] > ancho:
                suma -= golpes[j][1]
                j += 1
            if mejor is None or suma > mejor[0] + 1e-9:
                mejor = (suma, golpes[j][0], golpes[i][0])
        _, desde, hasta = mejor
        tramos[clave] = (desde, hasta)
    if not tramos:
        return tramos
    for it in items:
        t = it.get("ia_tomas") or {}
        cl = t.get("clave") or []
        if not any(len(x) > 1 and x[1] in tramos for x in cl):
            continue
        nuevas, fuera = [], list(t.get("clave_fuera") or [])
        for x in cl:
            if len(x) > 1 and x[1] in tramos:
                m = minuto(it, x[0])
                desde, hasta = tramos[x[1]]
                if m is not None and not (desde - 2 <= m <= hasta + 2):
                    fuera.append(list(x))
                    otra = UNICOS[x[1]][1]
                    if otra:
                        nuevas.append([x[0], otra] + list(x[2:]))
                    continue
            nuevas.append(x)
        it["ia_tomas"] = dict(t, clave=nuevas, clave_fuera=fuera)
    return tramos


# (1-dic, la persona: «aplica todo») DETALLES QUE NO SON «GENTE SIN CABEZA». En el XV 21-nov quedaron fuera enteras dos
# tomas de los preparativos: el vestido colgado con ella de espaldas (CLIP: gente 0,01-0,13) y el peinado con la corona
# (Gemma: «detalle»). La regla de las caras es para la GENTE; un detalle (vestido, corona, zapatos, anillos) no la lleva.
DETALLE_GENTE = 0.3                         # CLIP «gente» por debajo de esto: el cuadro es un detalle, no una persona
DETALLE_MOTIVOS = ("sin_cabeza", "sin_cara")
# (14-dic, VISTO en la boda 14-nov: «VIDEO HORIZONTAL 073», las manos entrelazadas de los novios con los anillos, fuera
# ENTERA por «gente sin cabeza» —la E4B y la segunda mirada de la 12B lo dijeron en los 4 cuadros— aunque es el
# detalle de los anillos; CLIP lo vio así en todos: «anillos» 0,85-0,94) un cuadro que CLIP da con seguridad como un
# momento-detalle es un detalle. En esa boda solo esos 4 cuadros (de 27 sin cabeza) pasaron la marca.
DETALLE_CLAVES = ("anillos",)               # ia_tomas: «a close-up photo of hands exchanging wedding rings»
DETALLE_CLAVE_MIN = 0.85


def _detalles(items):
    """Los instantes que la IA dio por malos SOLO por la regla de las caras («sin cabeza», «sin cara») y que son un
    detalle pasan a buenos (motivo «detalle»): si CLIP no ve gente en ese cuadro, o si Gemma vio la toma como «detalle»
    de los PREPARATIVOS. Cambia it["ia"] por una copia (el cache no se toca). Devuelve cuantos instantes cambio."""
    n = 0
    for it in items:
        ia = it.get("ia") or {}
        inst = ia.get("instantes") or []
        if it.get("tipo") == "dron" or not inst:
            continue
        t = it.get("ia_tomas") or {}
        gente, paso = t.get("gente") or [], float(t.get("paso") or 0)
        prepara = "detalle" in (ia.get("etiquetas") or []) and it.get("momento") == "MAQUILLAJE"
        claves = []
        # también las que salieron de los momentos clave (clave_fuera: el cambio de anillos es UNO, en la ceremonia):
        # como momento no van, pero lo que CLIP vio en el cuadro —manos con anillos de cerca— sigue siendo un detalle
        for c in list(t.get("clave") or []) + list(t.get("clave_fuera") or []):
            try:
                if str(c[1]) in DETALLE_CLAVES and float(c[2]) >= DETALLE_CLAVE_MIN:
                    claves.append(float(c[0]))
            except (TypeError, ValueError, IndexError):
                pass
        nuevo, cambio = [], 0
        for x in inst:
            if len(x) > 3 and x[2] is False and x[3] in DETALLE_MOTIVOS:
                g = None
                if gente:
                    j = min(len(gente) - 1, int(round(float(x[0]) / paso))) if paso else 0
                    g = gente[j] if isinstance(gente[j], (int, float)) else None
                cerca = max(1.0, 0.6 * paso) if paso else 1.0
                de_clip = any(abs(float(x[0]) - tc) <= cerca for tc in claves)
                if prepara or de_clip or (g is not None and g < DETALLE_GENTE):
                    nuevo.append([x[0], x[1], True, "detalle"] + list(x[4:]))
                    cambio += 1
                    continue
            nuevo.append(x)
        if cambio:
            it["ia"] = dict(ia, instantes=nuevo)
            n += cambio
    return n


def _auto_contenido(items, fecha):
    """El dia en orden se reparte en MAQUILLAJE -> IGLESIA -> FIESTA segun la luz y el color de cada toma (lo mismo que
    ordena las camaras sin hora) y cada corte se lleva al hueco mas grande que tenga cerca: el traslado a la iglesia o
    al salon. Asi una pausa larga DENTRO de un momento (el almuerzo) no se confunde con el traslado.
    Medido: en la boda real da 15:32 y 18:16 (lo que la persona dio por bueno)."""
    seq = sorted(items, key=lambda i: i["hora"])
    z = _normalizador(items)
    probs = {}
    for i in seq:
        zi = z(i)
        if zi is not None:
            probs[id(i)] = _prob_prototipo(zi)
    n = len(seq)
    if len(probs) < 20 or len(probs) < 0.5 * n:
        return None
    moms = _cortes_en_orden(seq, probs, POSICION)
    mins = [_min(i["hora"], fecha) for i in seq]
    cerca = max(3, int(n * 0.06))
    inicios = []
    for m in ("IGLESIA", "FIESTA"):
        k = next((j for j, x in enumerate(moms) if x == m or (m == "IGLESIA" and x == "FIESTA")), None)
        if not k:                                        # no hay ese momento (o empieza en el primer archivo)
            return None
        huecos = [(mins[j + 1] - mins[j], mins[j + 1]) for j in range(max(0, k - 1 - cerca), min(n - 1, k + cerca))
                  if mins[j + 1] - mins[j] >= 8]
        inicios.append((max(huecos)[1] if huecos else mins[k]) - 1)
    # Una pausa larga de TODAS las camaras y, enseguida, video grabado casi sin parar: ahi empieza la ceremonia aunque
    # lo que se ve no se parezca a una iglesia (ceremonia en jardin o salon). Solo si el corte por contenido quedo lejos.
    ceremonia = _ceremonia_tras_pausa(seq, mins, fecha)
    if ceremonia is not None and abs(ceremonia - inicios[0]) > 60:
        k = next((j for j, m in enumerate(mins) if m >= ceremonia), None)
        resto = seq[k:] if k else []
        if len(resto) >= 6:
            moms2 = _cortes_en_orden(resto, probs, POSICION)
            f = next((j for j, x in enumerate(moms2) if x == "FIESTA"), None)
            if f:
                f += k
                huecos = [(mins[j + 1] - mins[j], mins[j + 1]) for j in range(max(k, f - 1 - cerca), min(n - 1, f + cerca))
                          if mins[j + 1] - mins[j] >= 8]
                inicios = [ceremonia - 1, (max(huecos)[1] if huecos else mins[f]) - 1]
    if inicios[1] - inicios[0] < 10:                     # sin un tramo claro de iglesia: que decidan los huecos
        return None
    return [["MAQUILLAJE", "00:00"], ["IGLESIA", _hhmm(inicios[0])], ["FIESTA", _hhmm(inicios[1])]]


BLOQUE_VENTANA, BLOQUE_MINIMO = 20.0, 0.35      # min; parte de la ventana con video grabado para decir "sin parar"
PAUSA_MINIMA, PAUSA_CERCA = 60.0, 30.0          # min de pausa; y cuanto antes del tramo puede acabar esa pausa


def _ceremonia_tras_pausa(seq, mins, fecha):
    """Minuto en que arranca la ceremonia segun el ritmo de las camaras, o None. Los preparativos se graban a ratos; una
    ceremonia, casi seguida. Se toma el primer tramo del dia con video grabado al menos el 35 % de 20 minutos y se mira si
    viene justo despues de una pausa larga de todas las camaras (el almuerzo o el traslado; un par de fotos sueltas no la
    rompen). Devuelve la hora del primer archivo despues de la pausa. Si antes del tramo siguieron trabajando (una pausa
    DENTRO de los preparativos, como en la boda de prueba), no dice nada y manda lo que se ve."""
    videos = sorted((m, m + (i.get("dur") or 0) / 60.0) for i, m in zip(seq, mins) if i.get("tipo") != "foto" and i.get("dur"))
    if len(videos) < 8:
        return None
    for t0, _ in videos:
        fin = t0 + BLOQUE_VENTANA
        grabado = sum(max(0.0, min(b, fin) - max(a, t0)) for a, b in videos if a < fin and b > t0)
        if grabado / BLOQUE_VENTANA < BLOQUE_MINIMO:
            continue
        cerca = [m for m in mins if t0 - PAUSA_CERCA <= m < t0]     # la llegada: ya es parte de la ceremonia
        inicio = min(cerca) if cerca else t0
        grupos = []                                      # antes de eso: archivos seguidos (menos de 10 min entre ellos)
        for m in (x for x in mins if x < inicio):
            if grupos and m - grupos[-1][-1] < 10:
                grupos[-1].append(m)
            else:
                grupos.append([m])
        firmes = [g for g in grupos if len(g) > 3 or g[-1] - g[0] >= 5]     # un par de fotos sueltas no cuenta
        if not firmes or inicio - firmes[-1][-1] < PAUSA_MINIMA:
            return None                                  # el primer tramo seguido no viene de una pausa: no se toca
        return inicio
    return None


def _auto_huecos(items, fecha):
    """Propone la hora de inicio de IGLESIA y FIESTA buscando los huecos mas grandes del dia."""
    mins = sorted(_min(i["hora"], fecha) for i in items)
    if not mins:
        return [["MAQUILLAJE", "00:00"], ["IGLESIA", "13:00"], ["FIESTA", "16:00"]]
    a, b = mins[0], mins[-1]
    span = max(1.0, b - a)

    def hueco(lo, hi):
        mejor = (0, None)
        for x, y in zip(mins, mins[1:]):
            if x >= lo and y <= hi and y - x > mejor[0]:
                mejor = (y - x, y)
        return mejor

    g, fiesta = hueco(a + 0.35 * span, b)              # traslado de la iglesia al salon
    if fiesta is None or g < 20:
        fiesta = a + 0.65 * span
    g, iglesia = hueco(a + 0.25 * (fiesta - a), a + 0.85 * (fiesta - a))   # de la casa a la iglesia
    if iglesia is None or g < 10:
        iglesia = a + 0.45 * (fiesta - a)
    return [["MAQUILLAJE", "00:00"], ["IGLESIA", _hhmm(iglesia - 1)], ["FIESTA", _hhmm(fiesta - 1)]]


def _guardar_json(ruta, datos, indent=2):
    """Escritura segura: si se corta la luz a la mitad, el archivo anterior queda entero."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    # (14-dic, MEDIDO con material.json de 7,8 MB: json.dump al archivo 0,27 s; el texto de una vez con json.dumps 0,06
    # + escribirlo 0,02; cada pasada del análisis guardaba 5 veces, 2,4 s) el texto de una vez, y si es IGUAL a lo que
    # este proceso ya dejó en ese archivo (y nadie lo tocó después), no se reescribe
    texto = json.dumps(datos, ensure_ascii=False, indent=indent)
    import hashlib
    firma = hashlib.blake2b(texto.encode("utf-8", "surrogatepass"), digest_size=16).digest()
    try:
        st = os.stat(ruta)
        if _ESCRITO.get(ruta) == (firma, st.st_size, st.st_mtime_ns):
            return
    except OSError:
        pass
    # (15-dic, el ayudante de montaje: dos corridas en paralelo chocaban aquí) el temporal era «<ruta>.tmp» para TODOS:
    # dos procesos escribían el mismo temporal a la vez y el que llegaba segundo a os.replace ya no lo encontraba
    # (FileNotFoundError) o lo encontraba abierto (PermissionError). MEDIDO (herramienta de choque, 3 procesos × 150
    # guardados del mismo archivo + uno leyendo): 15-54 fallos; ahora 0. Cada proceso e hilo, su temporal; si Windows
    # tiene el destino abierto (otro lo lee o lo reemplaza), se reintenta hasta GUARDAR_ESPERA_S, y el temporal nunca
    # queda tirado
    import threading
    import time
    tmp = "%s.%d-%d.tmp" % (ruta, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(texto)
        # (19-nov, prueba real: ▶ a los 4 s de abrir) si otro hilo lo esta leyendo justo, Windows no deja reemplazarlo
        # («[WinError 5] Acceso denegado») y el armado se caia: se reintenta un momento
        fin, espera = time.monotonic() + GUARDAR_ESPERA_S, 0.02
        while True:
            try:
                os.replace(tmp, ruta)
                break
            except PermissionError:
                if time.monotonic() >= fin:
                    # (25-dic, VISTO con el disco ahogado: otro proceso leyó material.json más de 8 s y el armado se cayó aquí) quien
                    # lo lee no deja reemplazarlo, pero sí escribir en él: mejor eso que perder el armado
                    with open(ruta, "w", encoding="utf-8") as f:
                        f.write(texto)
                    break
                time.sleep(espera)
                espera = min(espera * 1.5, 0.25)
        try:
            st = os.stat(ruta)
            _ESCRITO[ruta] = (firma, st.st_size, st.st_mtime_ns)
        except OSError:
            _ESCRITO.pop(ruta, None)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


GUARDAR_ESPERA_S = 30.0         # cuánto se reintenta reemplazar un JSON que Windows tiene abierto (antes 40 × 0,05 s)


def _leer_json(ruta):
    """json.load de un archivo que otro proceso puede estar reemplazando justo: en Windows abrirlo en ese instante da
    PermissionError (MEDIDO: 15 de 2138 lecturas con 3 procesos guardando). Se reintenta hasta 2 s; lo demás
    (no existe, JSON roto) sale como antes."""
    import time
    fin = time.monotonic() + 2.0
    while True:
        try:
            with open(ruta, encoding="utf-8") as f:
                return json.load(f)
        except PermissionError:
            if time.monotonic() >= fin:
                raise
            time.sleep(0.03)


_ESCRITO = {}                                    # ruta -> (firma del texto, tamaño, fecha) de lo último que se escribió


COMO_SE_CLASIFICO = {"hora": "por la hora", "contenido": "por lo que se ve (reloj dudoso)", "ia": "por la IA",
                     "manual": "a mano"}


def _resumen_clasificacion(cfg, items):
    """(17-dic, mejora 2339, la persona: «sigue puliendo los análisis y metadatos y clasificación, todo más detallado»)
    En CLASIFICACION_EVENTO.json, solo para leer (se rehace en cada análisis; lo que se corrige sigue siendo
    «momentos», «archivos», «descartar»…): por momento, de qué hora a qué hora, fotos, videos y minutos, cámaras,
    cómo se decidió cada archivo y los momentos clave que vio la 12B de principio a fin; y los archivos que vale la pena
    revisar (los que se pusieron por lo que se ve porque su reloj era dudoso)."""
    import re

    def corto(nombre):                              # «VIDEO HORIZONTAL 019», no el nombre entero con sus cortes
        n = str(nombre or "")
        mm = re.match(r"^((?:VIDEO \w+|DRON|FOTO|VIDEO)\s+\d+)", n)
        return mm.group(1) if mm else n[:40]

    def como(por):
        por = str(por or "hora")
        if por.startswith("ia (") or por.startswith("ia:"):
            return "por la IA " + por[2:].strip(" :")
        return COMO_SE_CLASIFICO.get(por, por)
    try:
        fecha = datetime.date.fromisoformat(str(cfg.get("fecha")))
        inicios = _inicios_validos(cfg)
    except (TypeError, ValueError):
        fecha, inicios = None, None
    por_m, fuera, otra_hora = {}, 0, []
    for it in items:
        if it.get("descartar"):
            fuera += 1
            continue
        m = str(it.get("momento") or "SIN MOMENTO")
        r = por_m.setdefault(m, {"horas": [], "fotos": 0, "videos": 0, "seg": 0.0, "como": Counter(),
                                 "camaras": Counter(), "claves": []})
        hora = str(it.get("hora") or "")
        if len(hora) >= 16:
            r["horas"].append(hora)
        if it.get("tipo") == "foto":
            r["fotos"] += 1
        else:
            r["videos"] += 1
            r["seg"] += float(it.get("dur") or 0)
        r["como"][como(it.get("por"))] += 1
        if fecha and inicios and len(hora) >= 16 and it.get("por") not in (None, "hora"):
            try:                                    # quedó en otro momento que el de su hora: a mirar
                m_hora = _momento_por_hora(_min(hora, fecha), inicios)
                if m_hora != m:
                    otra_hora.append((corto(it.get("nombre")), hora[11:16], "(hora de %s), puesto en %s %s" % (
                        m_hora, m, como(it.get("por")))))
            except Exception:
                pass
        r["camaras"][_marca_una_vez(str(nombre_camara(it) or "sin cámara"))] += 1
        det = (it.get("ia") or {}).get("detalle") or {}
        if det.get("clave") not in (None, "", "ninguno") and len(hora) >= 16:
            try:
                cuando = datetime.datetime.fromisoformat(hora[:19]) + datetime.timedelta(
                    seconds=float(det.get("mejor_s") or 0))
                r["claves"].append((cuando, "%s %s · %s (%s)" % (
                    str(det["clave"]).replace("_", " "), cuando.strftime("%H:%M"), corto(it.get("nombre")),
                    "%d:%02d" % divmod(int(float(det.get("mejor_s") or 0)), 60))))
            except (TypeError, ValueError):
                pass
    salida = {}
    for m in [x for x in MOMENTOS if x in por_m] + sorted(x for x in por_m if x not in MOMENTOS):
        r = por_m[m]
        hs = sorted(r["horas"])
        salida[m] = {"desde": hs[0][11:16] if hs else "", "hasta": hs[-1][11:16] if hs else "",
                     "fotos": r["fotos"], "videos": r["videos"], "minutos_de_video": round(r["seg"] / 60.0, 1),
                     "como_se_decidio": dict(r["como"].most_common()), "camaras": dict(r["camaras"].most_common()),
                     "momentos_clave": [t for _, t in sorted(r["claves"])][:12]}
    cfg["resumen"] = {"ayuda": "Solo para leer: se rehace en cada análisis. Para corregir, cambia «momentos», "
                               "«archivos» o «descartar» de arriba.",
                      "momentos": salida, "descartados": fuera,
                      "revisar": (sorted("%s: reloj dudoso, puesto en %s por lo que se ve" % (
                          corto(it.get("nombre")), it.get("momento")) for it in items
                          if it.get("por") == "contenido" and not it.get("descartar")) + _seguidos(otra_hora))[:60]}
    _guardar_json(rutas.CLASIFICACION, cfg)


def _seguidos(filas):
    """[(«FOTO 159», «17:08», por qué)] -> «FOTO 159 a 178 (20): de 17:08 a 17:29 (hora de IGLESIA), puesto en…»: los
    archivos seguidos con el mismo porqué, en una línea."""
    import re

    def num(n):
        mm = re.match(r"^(.*?)(\d+)$", n)
        return (mm.group(1), int(mm.group(2))) if mm else (n, None)
    out, grupo = [], []

    def cerrar():
        if not grupo:
            return
        (n0, h0, por), n1 = grupo[0], grupo[-1][0]
        if len(grupo) == 1:
            out.append("%s: a las %s %s" % (n0, h0, por))
        else:
            out.append("%s a %s (%d): de %s a %s %s" % (n0, num(n1)[1], len(grupo), min(g[1] for g in grupo),
                                                       max(g[1] for g in grupo), por))
    for f in sorted(filas, key=lambda f: (num(f[0])[0], num(f[0])[1] or 0)):
        if grupo:
            (pa, na), (pb, nb) = num(grupo[-1][0]), num(f[0])
            if not (pa == pb and na is not None and nb is not None and nb - na <= 2 and f[2] == grupo[-1][2]):
                cerrar()
                grupo = []
        grupo.append(f)
    cerrar()
    return out


def leer_clasificacion():
    try:
        with open(rutas.CLASIFICACION, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _inicios_validos(cfg):
    try:
        ini = sorted((_a_min(h), str(m).upper()) for m, h in cfg.get("momentos") or [])
    except (ValueError, TypeError):
        return None
    if not ini or any(m not in MOMENTOS for _, m in ini):
        return None
    return ini


def guardar_momentos(inicios):
    """La ventana movio los limites: {"IGLESIA": "15:32", "FIESTA": "18:16"} -> CLASIFICACION (revisado=true)."""
    cfg = leer_clasificacion()
    mom = [["MAQUILLAJE", "00:00"]] + [[m, inicios[m]] for m in ("IGLESIA", "FIESTA") if m in inicios]
    cfg["momentos"] = mom
    cfg["revisado"] = True
    _guardar_json(rutas.CLASIFICACION, cfg)


def guardar_excepcion(nombre, momento):
    """(1.6.0) En la Linea del dia se arrastro una toma a otro carril: queda como excepcion a mano
    (CLASIFICACION «archivos» = {archivo: MOMENTO}; el analisis la marca «por: manual»)."""
    cfg = leer_clasificacion()
    arch = dict(cfg.get("archivos") or {})
    arch[nombre] = momento
    cfg["archivos"] = arch
    cfg["revisado"] = True
    _guardar_json(rutas.CLASIFICACION, cfg)


# (15-dic, mejoras 932 y 959 de las 1000) Una Live Photo del iPhone llega como DOS archivos con el mismo número:
# IMG_1234.JPG (o .HEIC) y IMG_1234.MOV, los ~3 s que grabó alrededor de la foto (el celular subiendo o bajando). Un
# video normal del iPhone toma su propio número, así que un .MOV corto con el número de una foto es su Live Photo.
VIVA_MAX_S = 3.6
VIVA_FOTO_EXT = (".jpg", ".jpeg", ".heic", ".heif")


def _raiz_nombre(n):
    return os.path.splitext(os.path.basename(str(n or "")))[0].upper()


def _fotos_vivas(items, excep=()):
    if not _mejora(1932):
        return []
    fotos = {}
    for it in items:
        if it.get("tipo") == "foto":
            for n in {it.get("nombre_original"), it.get("nombre")}:
                if n:
                    fotos.setdefault(_raiz_nombre(n), n)
    junto = {}                                           # carpeta -> {raíz del nombre: foto} (las HEIC no entran)
    vivas = []
    for it in items:
        if it.get("tipo") != "video" or it.get("descartar") or not (0 < float(it.get("dur") or 0) <= VIVA_MAX_S):
            continue
        if str(it.get("nombre") or "").upper() in excep:
            continue
        orig = it.get("nombre_original") or it.get("nombre")
        if not str(orig).lower().endswith(".mov"):
            continue
        foto = fotos.get(_raiz_nombre(orig))
        if not foto and it.get("ruta"):
            d = os.path.dirname(it["ruta"])
            if d not in junto:
                try:
                    junto[d] = {_raiz_nombre(f): f for f in os.listdir(d) if f.lower().endswith(VIVA_FOTO_EXT)}
                except OSError:
                    junto[d] = {}
            foto = junto[d].get(_raiz_nombre(orig))
        if not foto:
            continue
        it["descartar"] = True
        it["foto_viva"] = foto
        it["por_descarte"] = "video de la Live Photo «%s» (los ~3 s que el iPhone graba junto a la foto)" % foto
        vivas.append(it)
    if not vivas:
        return []
    n = len(vivas)
    return ["Live Photos del iPhone: %d video%s de ~3 s grabado%s junto a su foto no entra%s como toma%s (la foto sí): "
            "%s%s" % (n, "" if n == 1 else "s", "" if n == 1 else "s", "" if n == 1 else "n", "" if n == 1 else "s",
                      ", ".join(str(i.get("nombre_original") or i.get("nombre")) for i in vivas[:5]),
                      "…" if n > 5 else "")]


REPE_DUR_S = 0.15            # (mejora 874) diferencia de duración entre dos copias de la misma toma
REPE_LUZ = 0.008             # diferencia media de la luz de cada medio segundo (0-1). MEDIDO: una copia reenviada a 720p
#                              0,003; dos tomas distintas de la misma duración en la boda 14-nov, 0,015 o más (22 pares)
REPE_AUDIO_DB = 1.0          # diferencia media del nivel del sonido, centrado (una copia en mono suena 3 dB más bajo)
REPE_CALIDAD = 0.03          # sin sonido que comparar: diferencia media de la nitidez (copia a 480p: 0,019)
REPE_MUESTRAS = 4            # medios segundos que hacen falta para comparar (10 si no hay sonido)


def _serie(it, k):
    s = it.get(k) or []
    if k == "color":
        return [float(c[0]) for c in s if isinstance(c, (list, tuple)) and c]
    if k == "audio":
        return [max(float(x), -60.0) for x in s if isinstance(x, (int, float))]
    return [float(x) for x in s if isinstance(x, (int, float))]


def _dif_media(a, b, centrar=False, minimo=REPE_MUESTRAS):
    n = min(len(a), len(b))
    if n < minimo or abs(len(a) - len(b)) > 1:
        return None
    a, b = a[:n], b[:n]
    ma, mb = (sum(a) / n, sum(b) / n) if centrar else (0.0, 0.0)
    return sum(abs((x - ma) - (y - mb)) for x, y in zip(a, b)) / n


def _misma_toma(a, b):
    """(mejora 874) ¿Son el mismo video (otra carpeta, recortado al cuadro o reenviado)? La misma duración, la misma luz
    medio segundo a medio segundo y el mismo sonido (o, sin sonido, la misma nitidez en más tiempo)."""
    if abs(float(a.get("dur") or 0) - float(b.get("dur") or 0)) > REPE_DUR_S:
        return False
    luz = _dif_media(_serie(a, "color"), _serie(b, "color"))
    if luz is None or luz > REPE_LUZ:
        return False
    sa, sb = _serie(a, "audio"), _serie(b, "audio")
    if len(sa) >= REPE_MUESTRAS and np is not None and float(np.std(sa)) >= 1.5 and float(np.std(sb)) >= 1.5:
        au = _dif_media(sa, sb, centrar=True)
        return au is not None and au <= REPE_AUDIO_DB
    cal = _dif_media(_serie(a, "calidad"), _serie(b, "calidad"), minimo=10)
    return cal is not None and cal <= REPE_CALIDAD and _dif_media(_serie(a, "color"), _serie(b, "color"), minimo=10) \
        is not None


def _videos_repetidos(items, excep=()):
    """(15-dic, mejora 874 de las 1000) El mismo video dos veces (copiado a otra carpeta, o el original y el reenviado
    por WhatsApp) sumaba dos tomas y podía salir dos veces en el video. Con lo ya medido (duración, luz, sonido; nada se
    vuelve a leer) queda la de más calidad (más píxeles, luego más bitrate) y la otra no se usa, con su porqué. No se
    tocan las que la persona movió a mano ni un par donde solo una ya estaba fuera."""
    if not _mejora(1874):
        return []
    vids = sorted([i for i in items if i.get("tipo") != "foto" and float(i.get("dur") or 0) > 0],
                  key=lambda i: float(i["dur"]))

    def calidad(i):
        return (int(i.get("ancho") or 0) * int(i.get("alto") or 0), int(i.get("bitrate") or 0), -len(i["nombre"]),
                i["nombre"])
    copias = []
    for x, a in enumerate(vids):
        for b in vids[x + 1:]:
            if float(b["dur"]) - float(a["dur"]) > REPE_DUR_S:
                break
            if a.get("copia_de") or b.get("copia_de") or a.get("descartar") or b.get("descartar") or \
                    a["nombre"].upper() in excep or b["nombre"].upper() in excep or not _misma_toma(a, b):
                continue
            buena, copia = (a, b) if calidad(a) >= calidad(b) else (b, a)
            copia["descartar"], copia["copia_de"] = True, buena["ruta"]
            copia["por_descarte"] = "copia de «%s» (la misma toma: queda la de más calidad)" % buena["nombre"]
            copias.append((copia, buena))
    if not copias:
        return []
    return ["%d video%s repetido%s (la misma toma en otra carpeta o reenviada): queda la de más calidad y la otra no "
            "se usa: %s" % (len(copias), "s" if len(copias) > 1 else "", "s" if len(copias) > 1 else "",
                            ", ".join("%s = %s" % (c["nombre"], b["nombre"]) for c, b in copias[:3])
                            + ("…" if len(copias) > 3 else ""))]


# (mejora 871) lo que dejan los editores y las apps al exportar (el original de la cámara no trae «encoder» o trae el
# suyo: DJI, GoPro, Apple...). «Lavf» = ffmpeg (HandBrake, Shutter Encoder, apps de celular)
EDITORES = re.compile(r"\b(lavf|handbrake|capcut|inshot|vn video|premiere|davinci|resolve|final cut|imovie|clipchamp|"
                      r"shotcut|kdenlive|filmora|vegas|powerdirector|youcut|kinemaster|splice)", re.I)
WHATSAPP = re.compile(r"(^|[-_ ])WA\d{4}", re.I)
REENVIADO_BPP = 0.06         # bits por píxel por cuadro por debajo de los cuales un exporte ya perdió calidad
#                              (MEDIDO: originales del Android de la boda 0,14; la copia a 720p de WhatsApp 0,027)


def _reenviado(it):
    """(mejora 871) Por qué este video no es el original de la cámara («WhatsApp», «exportado con X») o None. Solo con
    lo que ya dice el archivo (nombre, codificador, bitrate: datos de material nuevo); nada se mide."""
    nombres = (it.get("nombre_original") or "", it.get("nombre") or "")
    if any(WHATSAPP.search(os.path.splitext(n)[0]) for n in nombres):
        return "reenviado por WhatsApp"
    cod = str(it.get("codificador") or "")
    m = EDITORES.search(cod) if cod and not it.get("camara") else None
    if m is None:
        return None
    try:
        bpp = float(it["bitrate"]) / (float(it["ancho"]) * float(it["alto"]) * float(it.get("fps") or 30))
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None
    if bpp >= REENVIADO_BPP:
        return None
    quien = "una app" if m.group(1).lower() == "lavf" else m.group(1)
    return "comprimido por %s: %.2f bits por píxel" % (quien, bpp)


def _avisos_del_archivo(items):
    """(15-dic, mejora 871 de las 1000) Lo que dicen los propios archivos y conviene saber antes de armar: los videos
    que no son el original de la cámara (reenviados o exportados de un editor, con menos calidad). Marca
    it["reenviado"] (el motivo); no saca nada."""
    if not _mejora(1871):
        return []
    malos = []
    for it in items:
        if it.get("tipo") == "foto" or it.get("descartar"):
            continue
        r = _reenviado(it)
        if r:
            it["reenviado"] = r
            malos.append(it)
    if not malos:
        return []
    return ["%d video%s no %s el original de la cámara (reenviado%s o exportado%s de un editor, con menos calidad): si "
            "tienes el original, ponlo en su lugar: %s" % (
                len(malos), "s" if len(malos) > 1 else "", "son" if len(malos) > 1 else "es",
                "s" if len(malos) > 1 else "", "s" if len(malos) > 1 else "",
                ", ".join("%s (%s)" % (i["nombre"], i["reenviado"]) for i in malos[:3]) + ("…" if len(malos) > 3 else ""))]


_MARCA_DOBLE = re.compile(r"\b(Canon|Nikon|Sony|Fujifilm|Panasonic|Olympus|Apple|Samsung|GoPro|DJI|Google|Xiaomi|"
                          r"Motorola|Huawei|OnePlus|Leica|Ricoh|Pentax|Insta360) \1\b", re.I)


def _marca_una_vez(texto):
    """El EXIF trae la marca en «Make» y otra vez al inicio de «Model» («Canon» + «Canon EOS Rebel T7i»): en el texto
    de los avisos va una sola vez. Las claves de cámara (_camara) no cambian."""
    return _MARCA_DOBLE.sub(r"\1", texto)


SIN_SONIDO_DB = -90.0         # (mejora 2022) _db_audio da -120 dB con las muestras en cero: la pista está, pero vacía
SIN_SONIDO_PARTE = 0.9        # parte de los videos de una cámara sin sonido desde la que se avisa
SIN_SONIDO_MIN = 3            # videos de la cámara para avisar


def _sin_sonido(i):
    """(mejora 2022) El video no trae sonido: sin pista de audio, o con la pista en silencio digital todo el rato."""
    a = [x for x in (i.get("audio") or []) if isinstance(x, (int, float))]
    if a:
        return max(a) <= SIN_SONIDO_DB
    return i.get("audio_canales") in (0, None) and not i.get("audio_pista")


def _avisos_sin_sonido(items):
    """(mejora 2022, 16-dic; una pareja pidió los votos y su entrada «con el audio original» y las 97 tomas de la boda
    5-dic traían la pista vacía: -91 dB medido con ffmpeg) La cámara que grabó SIN sonido se dice al analizar, no al
    entregar: los votos, los discursos y lo en vivo necesitan el audio de otro aparato (grabadora, solapa, celular, DJ),
    y el video largo irá solo con música. Lo medido ya está en el análisis (audio por medio segundo): no se mide nada."""
    if not _mejora(2022):
        return []
    vids = [i for i in items if i.get("tipo") == "video" and not i.get("descartar") and float(i.get("dur") or 0) >= 2]
    if len(vids) < SIN_SONIDO_MIN:
        return []
    mudos = [i for i in vids if _sin_sonido(i)]
    if len(mudos) == len(vids):
        return ["NINGÚN video trae sonido (%d de %d con la pista vacía o sin pista): la cámara grabó sin audio. Los "
                "votos, los discursos y lo en vivo no se van a oír; el video largo irá solo con música. Si se grabó el "
                "sonido con otro aparato (grabadora, micrófono de solapa, celular o el DJ), agrégalo al material."
                % (len(mudos), len(vids))]
    avisos = []
    for k, g in _grupos(vids).items():
        m = [i for i in g if _sin_sonido(i)]
        if len(g) >= SIN_SONIDO_MIN and len(m) >= SIN_SONIDO_PARTE * len(g):
            avisos.append("%s: %d de %d videos sin sonido (la pista vacía o sin pista): esa cámara grabó sin audio; "
                          "lo que se habla en ellos no se va a oír." % (k, len(m), len(g)))
    return avisos


def _avisos_del_sonido(items):
    """(15-dic, mejora 883) Los videos con el sonido de un solo lado o en contrafase (lo midió _dos_canales: solo
    material nuevo): en DaVinci se oyen de un lado, o se anulan al pasarlos a mono."""
    try:
        sin = _avisos_sin_sonido(items)
    except Exception:
        sin = []
    if not _mejora(1883):
        return sin
    un_lado = [i for i in items if i.get("audio_un_lado") and not i.get("descartar")]
    contra = [i for i in items if i.get("audio_contrafase") and not i.get("descartar")]
    avisos = []
    if un_lado:
        avisos.append("%d video%s con el sonido de un solo lado (el otro canal mudo: un micrófono a un canal): en "
                      "DaVinci se oirá%s de ese lado: %s%s" % (
                          len(un_lado), "s" if len(un_lado) > 1 else "", "n" if len(un_lado) > 1 else "",
                          ", ".join("%s (%s)" % (i["nombre"], i["audio_un_lado"]) for i in un_lado[:4]),
                          "…" if len(un_lado) > 4 else ""))
    if contra:
        avisos.append("%d video%s con un canal en contrafase (al pasarlo a mono el sonido se anula): %s%s" % (
            len(contra), "s" if len(contra) > 1 else "", ", ".join(i["nombre"] for i in contra[:4]),
            "…" if len(contra) > 4 else ""))
    return sin + avisos


def clasificar(items, base, log=print):
    """Relojes -> dia del evento -> horas corridas -> momentos por hora -> los dudosos por contenido y en el orden
    de su camara -> tramos de los videos largos que cruzan de un momento a otro."""
    cfg = leer_clasificacion()
    if os.path.exists(rutas.CLASIFICACION) and not cfg:
        try:
            os.replace(rutas.CLASIFICACION, rutas.CLASIFICACION + ".dañado")
        except OSError:
            pass
        log("Aviso: %s estaba dañado; lo guardé aparte y hago uno nuevo." % ARCHIVO_CLASIF)
    if cfg.get("fecha"):                                 # ¿la clasificacion guardada es de OTRO evento?
        fecha0, _ = _relojes_basicos(items, None)
        try:
            otra = abs((fecha0 - datetime.date.fromisoformat(cfg["fecha"])).days) > 1
        except (ValueError, TypeError):
            otra = True
        if otra:                                         # sus excepciones y ajustes de reloj no valen para este
            try:
                os.replace(rutas.CLASIFICACION, rutas.CLASIFICACION + ".anterior")
            except OSError:
                pass
            log("La clasificación guardada era de otro evento (%s): empiezo una nueva." % cfg.get("fecha"))
            cfg = {}
    fecha, avisos = _relojes_basicos(items, cfg.get("ajuste_horas"))
    _momento_por_la_fase(items)                      # (22-dic, mejora 2593) la fase corrige el momento de la 1.ª mirada
    _momento_por_el_lugar(items)                     # (25-dic, mejora 3084) y el sitio: en su casa aún no hay ceremonia
    _claves_con_acciones(items)                      # (1-dic) X-CLIP confirma o quita lo de CLIP en los videos
    _claves_unicas(items)                            # (1-dic) el vals, el pastel, la bendicion: una vez
    z = _normalizador(items)
    inicios = _inicios_validos(cfg) if cfg.get("fecha") == fecha.isoformat() else None
    if cfg.get("fecha") == fecha.isoformat() and cfg.get("momentos") and inicios is None:
        log("Aviso: las horas de los momentos en %s no se entienden; las vuelvo a calcular." % ARCHIVO_CLASIF)
    # (1-dic) los cortes que nadie movio a mano se vuelven a calcular si ya hay lo que ve CLIP (_auto_clip): el XV 21-nov
    # seguia con la IGLESIA a las 15:16 guardada en el primer analisis. Sin CLIP, lo guardado no se toca.
    recalcular = False
    if inicios is not None and not cfg.get("revisado"):
        try:
            recalcular = _auto_clip([i for i in items if i["reloj"] != "dudoso"] or items, fecha) is not None
        except Exception:
            recalcular = False
        # (6-dic, boda civil CC: seguia la IGLESIA a las 16:38 de un corte de la IA que ya no vale) tambien si la IA ya
        # vio los videos: lo que nadie movio a mano sale otra vez con las reglas de hoy
        recalcular = recalcular or sum(1 for i in items if i.get("tipo") != "foto" and str(
            (i.get("ia") or {}).get("momento") or "").upper() in MOMENTOS) >= IA_CORTES_MIN
    nuevo = inicios is None or recalcular
    if nuevo:
        inicios = _inicios_validos({"momentos": _auto([i for i in items if i["reloj"] != "dudoso"] or items, fecha)})
    avisos += _alinear_horas(items, fecha, inicios, z)
    if _mejora(2785):                                # (23-dic) la cámara con el reloj sin poner pero que corre bien, a su
        try:                                         # hora de verdad: por lo que se ve y se oye a la vez en las otras
            import reloj_visto
            avisos += _con_reloj_puesto(reloj_visto.poner_en_hora(items, _grupos(items), _conf, _inicio_camara, _clave, log),
                                        avisos)
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("Aviso: no se pudo buscar la hora de la cámara sin reloj (%s)." % ex)
    avisos += _sincronizar_por_audio(items)          # (1.5.7) la hora real de una camara con el reloj mal, por el sonido
    _capturas_a_su_toma(items, log)                  # (mejora 976) la captura de la intro, en la hora de su video
    avisos += _horas_sueltas(items, fecha)           # (14-dic, mejora 212) una toma con hora imposible
    _claves_unicas(items)                            # (1-dic) con las camaras ya en hora
    confiables = [i for i in items if i["reloj"] != "dudoso"]
    if nuevo:                                            # con las camaras ya en hora, los huecos del dia salen mejor
        antes = cfg.get("momentos") if cfg.get("fecha") == fecha.isoformat() else None
        cfg = {"fecha": fecha.isoformat(), "revisado": False,
               "momentos": _auto(confiables or items, fecha),
               "archivos": cfg.get("archivos") or {}, "descartar": cfg.get("descartar") or [],
               "zonas_inutiles": cfg.get("zonas_inutiles") or {},
               "ajuste_horas": cfg.get("ajuste_horas") or {},
               "ayuda": "momentos = hora de inicio de cada momento (HH:MM, puede pasar de 24:00). "
                        "archivos = excepciones {archivo: MOMENTO}. descartar = archivos que no se usan. "
                        "zonas_inutiles = {archivo: [[seg_ini, seg_fin], ...]}. "
                        "ajuste_horas = {PREFIJO: horas} si el reloj de una camara estaba mal. "
                        "Pon revisado=true cuando lo corrijas a mano."}
        _guardar_json(rutas.CLASIFICACION, cfg)
        inicios = _inicios_validos(cfg)
        if antes != cfg["momentos"]:
            log("Clasificacion automatica %s en %s (revisala si algo cae en el momento equivocado): %s." % (
                "rehecha" if antes else "creada", ARCHIVO_CLASIF, ", ".join("%s %s" % (m, h) for m, h in cfg["momentos"][1:])))
    excep = {str(k).upper(): str(v).upper() for k, v in (cfg.get("archivos") or {}).items()
             if str(v).upper() in MOMENTOS}
    fuera = {str(x).upper() for x in cfg.get("descartar") or []}
    inutil = {str(k).upper(): v for k, v in (cfg.get("zonas_inutiles") or {}).items()}
    con_mom_hora = _mejora(2410)     # (21-dic, mejora 2410) lo que tocaba SOLO por la hora, para avisar si la IA lo
    for it in confiables:            # contradice en muchas tomas (derivados._ia_contra_hora lo pasa a it["der"])
        it["momento"] = _momento_por_hora(_min(it["hora"], fecha), inicios)
        it["por"] = "hora"
        if con_mom_hora:
            it["mom_hora"] = it["momento"]
    # los dudosos: por contenido (vecinos parecidos ya clasificados) y en el orden de su propia camara
    dudosos = [i for i in items if i["reloj"] == "dudoso"]
    if dudosos:
        probs = _probs_contenido(dudosos, confiables, z)
        sin_ref = len(confiables) < 12
        rango = {}
        for m in MOMENTOS:
            ms = sorted(_min(i["hora"], fecha) for i in confiables if i["momento"] == m)
            if ms:
                rango[m] = (ms[len(ms) // 10], ms[(len(ms) * 9) // 10])
        sinteticos = {"MAQUILLAJE": (10 * 60, 13 * 60), "IGLESIA": (13 * 60 + 30, 15 * 60), "FIESTA": (16 * 60, 23 * 60)}
        for k, g in _grupos(dudosos).items():
            sin_hora = g[0].get("origen_hora") == "archivo"
            seq = sorted(g, key=lambda i: _numero(i["nombre"]) if sin_hora else (i["hora_camara"], i["nombre"]))
            moms = _cortes_en_orden(seq, probs, 2.0 if sin_ref else POSICION)
            for m in MOMENTOS:
                sel = [it for it, mm in zip(seq, moms) if mm == m]
                lo, hi = rango.get(m) or sinteticos[m]
                for n, it in enumerate(sel):       # su hora se reparte dentro del momento, en su orden
                    x = lo + (hi - lo) * (n + 0.5) / len(sel)
                    it["hora"] = (datetime.datetime.combine(fecha, datetime.time()) +
                                  datetime.timedelta(minutes=x)).isoformat(timespec="seconds")
                    it["momento"] = m
                    it["por"] = "contenido"
    desmentidas = _sonido_desmentido(items)
    if desmentidas:                                      # (15-dic) sin el «la puse en hora por el SONIDO» de antes
        malas = {a.split(": la hora que saqué por el sonido", 1)[0] for a in desmentidas}
        avisos = [a for a in avisos if not any(a.startswith(c + ": el reloj estaba mal; la puse en hora por el SONIDO")
                                               for c in malas)]
    avisos += desmentidas
    _momento_por_el_lugar(items, fotos=True)             # (3084) otra vez: ya están en hora las cámaras que no lo estaban
    # (29-dic, mejora 3292) sin GPS, por el rato del viaje. SOLO aquí, con todas las cámaras ya en hora: antes, la fiesta de una cámara
    # atrasada tres horas caía entre su casa y la iglesia, y se quedaba en «preparativos»
    _antes_del_viaje(items)
    _segun_lo_que_ve(items, fecha)
    # excepciones a mano, descartes, zonas inutiles y videos largos que cruzan de un momento a otro
    for it in items:
        n = it["nombre"].upper()
        it.pop("tramos", None)
        if n in excep:
            it["momento"], it["por"] = excep[n], "manual"
        elif it["tipo"] != "foto" and it["reloj"] != "dudoso" and it.get("dur", 0) > 20 and it.get("por") != "ia":
            m0 = _min(it["hora"], fecha)
            m1 = m0 + it["dur"] / 60.0
            cortes = [(ini, nom) for ini, nom in inicios if m0 < ini < m1]
            if cortes:
                tramos, a, mom = [], 0.0, it["momento"]
                for ini, nom in cortes:
                    s = round((ini - m0) * 60.0, 2)
                    tramos.append([a, s, mom])
                    a, mom = s, nom
                tramos.append([a, round(it["dur"], 2), mom])
                it["tramos"] = [t for t in tramos if t[1] - t[0] >= 2.0]
        it["descartar"] = n in fuera
        # (8-dic noche, mejora 63) un video de medio segundo o menos (el botón apretado sin querer) no sirve de plano
        # y no gasta la IA: fuera con su porqué (el archivo no se toca)
        if it["tipo"] != "foto" and n not in excep and 0 < float(it.get("dur") or 0) <= TOMA_MINIMA_S and \
                _mejora(63):
            it["descartar"], it["por_descarte"] = True, "dura menos de un segundo (grabada sin querer)"
        if it.get("otro_dia") and n not in excep:        # (1.9.3) grabada despues del evento: de otro evento
            it["descartar"], it["por_descarte"] = True, "grabada otro día (%s), después del evento" % it["otro_dia"]
        if n in inutil:
            it["oscuros"] = (it.get("oscuros") or []) + inutil[n]
    # (1.5.7) lo que la IA local ve que no sirve (el piso, la pantalla de una camara, borrosa...) queda fuera del montaje
    # (el archivo no se toca). Si dijera que casi nada sirve, no se le hace caso.
    # (1.5.7, 16-nov) y si en la revision cuadro por cuadro la mayor parte de la toma no sirve (apunta al techo, de
    # cabeza, gente sin cabeza o sin ninguna cara), la toma entera; si sirve una parte, el armado usa solo esa parte
    def _razon(it):
        ia = it.get("ia") or {}
        # (26-nov) a la grabada con el celular acostado la IA la vio de lado y por eso dijo «no sirve» (el corte del
        # pastel, el baile): enderezada si sirve; la sigue pudiendo sacar la revision cuadro a cuadro por otros motivos
        # (26-nov, VISTO en un armado de la persona: «VIDEO VERTICAL 007 (Dron sobre paisaje al atardecer)» fuera por
        # «no sirve») una AEREA no lleva gente y la IA la daba por inutil («no se ve a nadie»): si la IA misma dice que
        # es de dron (su etiqueta «dron» o su descripcion), no se saca por eso, aunque el archivo no venga de un dron
        aerea = it.get("tipo") == "dron" or "dron" in (ia.get("etiquetas") or []) or \
            any(x in str(ia.get("escena") or "").lower() for x in ("dron", "aére", "aere", "desde el aire"))
        # (5-dic, VISTO: «VIDEO VERTICAL 027 (FIESTA)» fuera con la razón «Pareja baila en exterior durante la fiesta.»:
        # Gemma dijo «no sirve» pero le dio belleza 7 y ningún defecto en sus instantes) el «no sirve» sin ningún
        # defecto visto y con buena belleza no saca la toma
        inst = ia.get("instantes") or []
        sin_fallas = bool(inst) and all(len(x) > 1 and not x[1] for x in inst if isinstance(x, (list, tuple)))
        bonita = float(ia.get("belleza") or 0) >= 6
        # (15-dic, VISTO en la boda del 5-dic: FX30-2841, la novia en el maquillaje, fuera entera por el «no sirve» de la
        # primera mirada, mientras el detalle de la 12B —9 cuadros, todos «bien»— decía «buena» y «sirve»; en la hoja
        # de contacto se ve bien) el detalle, que mira la toma entera, manda sobre la primera mirada
        de = ia.get("detalle") or {}
        lo_vio_bien = de.get("sirve") is True and not de.get("mala") and de.get("veredicto") in ("buena", "recortar")
        if ia.get("util") is False and not aerea and not (sin_fallas and bonita) and not lo_vio_bien and \
                not (_vista_al_reves(it) if _mejora(2776) else it.get("ladeada")):
            return ia.get("escena", "")
        try:
            import vision_ia
            if it["tipo"] == "video" and _mejora(2595):        # (22-dic) lo que el armado ya no cree, aquí tampoco
                import derivados_personas
                quedan = derivados_personas.sin_falsos(it)
                if quedan is not None:
                    ia = dict(ia, instantes=quedan)
            parte, motivo = vision_ia.parte_mala(ia, dron=it["tipo"] == "dron")
            if it["tipo"] == "foto" and parte >= 1.0:          # foto o captura que no cumple la regla
                return vision_ia.MOTIVOS.get(motivo, motivo)
            limite = PARTE_MALA_TOMA if it.get("dur", 0) <= TOMA_CORTA_S else PARTE_MALA_LARGA
            # (30-nov, boda 14-nov ZONA 11: «VID_20261114_123951», el niño con los anillos, fuera entera por «de cabeza
            # o ladeada en el 60 %»: los primeros 9 s son perfectos —el editor de la referencia los uso— y luego el
            # celular se voltea) si queda un tramo BUENO seguido de TRAMO_BUENO_S, la toma se queda: lo malo ya queda
            # fuera tramo a tramo (receta.tramos_fuera / Planificador.ia_tramos)
            if parte >= limite and len(ia.get("instantes") or []) >= 2 and \
                    _tramo_bueno_s(ia, it["tipo"] == "dron", vision_ia, it.get("dur") or 0) < TRAMO_BUENO_S:
                if motivo in ("sin_cabeza", "sin_cara") and _sin_persona_y_bien(de) and _mejora(1887):
                    return None
                return "%s en el %.0f%%" % (vision_ia.MOTIVOS.get(motivo, motivo), 100 * parte)
        except Exception:
            pass
        return None
    # (1.8.7, la persona: «verifica que no haya tomas al revés, ya vi algunas, que la IA reconozca eso») MEDIDO en
    # NUESTRA BODA: el celular marca mal la rotacion. La orientacion de VERDAD de cada toma con rotacion la dice lo que
    # se ve (orientacion.py: caras en las 4 rotaciones + IA de vista): de cabeza -> build_trailers la gira 180 y sus
    # cuadros «de cabeza» del analisis valen; de lado -> fuera (con su motivo); derecha -> no se gira aunque el archivo
    # diga -180.
    try:
        import orientacion
        ladeadas = []
        for it in items:
            if it.get("tipo") != "video" or int(float(it.get("rotacion") or 0)) % 360 == 0:
                continue
            o = orientacion.medir(it["ruta"], it.get("dur"), de_cabeza=abs(int(float(it["rotacion"]))) % 360 == 180)
            it["girar"] = o.get("girar")
            vista_derecha = not _vista_al_reves(it)      # (2776) la IA ya la vio enderezada: su «de cabeza» es de verdad
            if it["girar"] == 180 and not vista_derecha:
                for x in (it.get("ia") or {}).get("instantes") or []:
                    if len(x) > 3 and x[2] is False and x[3] == "de_cabeza":
                        x[2] = True
            elif it["girar"] in (90, 270):
                # (26-nov, la persona: «veo tomas que pones en vertical y son horizontales») son tomas grabadas con el
                # celular ACOSTADO que el archivo marca como verticales: antes quedaban fuera; ahora se enderezan en la
                # linea horizontal (build_trailers.vestir_verticales: giro + llenar el cuadro) y solo quedan fuera del
                # 9:16 y de las plantillas. Sus cuadros «de cabeza» del analisis valen (la IA la vio acostada).
                it["ladeada"] = it["girar"]
                for x in () if vista_derecha else (it.get("ia") or {}).get("instantes") or []:
                    if len(x) > 3 and x[2] is False and x[3] == "de_cabeza":
                        x[2] = True
                ladeadas.append(it["nombre"])
        if ladeadas:
            avisos.append("%d tomas grabadas con el celular acostado (el archivo las marca verticales): se enderezan y "
                          "entran como horizontales: %s" % (
                              len(ladeadas), ", ".join(ladeadas[:4]) + ("…" if len(ladeadas) > 4 else "")))
    except Exception as ex:
        log("Aviso: no se pudo mirar la orientación de las tomas (%s)" % ex)
    # (1-dic) el HLG (iPhone) ya entra convertido a Rec.709 (hdr.py): solo se avisa lo que no se convierte (PQ / Dolby
    # Vision, o el HLG si faltara el LUT)
    hdr = [it for it in items if it.get("hdr") and not (it["hdr"] == "HLG" and _hdr_lut())]
    if hdr:
        avisos.append("%d video%s en HDR (%s): el programa arma en color normal (Rec.709) y todavía no los convierte, "
                      "pueden verse lavados. Para la mejor calidad, graba sin HDR (iPhone: Ajustes > Cámara > Grabar "
                      "video > Video HDR apagado)." % (len(hdr), "s" if len(hdr) > 1 else "",
                                                     ", ".join(sorted({it["hdr"] for it in hdr}))))
    _detalles(items)                                 # (1-dic) un detalle no es «gente sin cabeza»
    import otro                                      # (24-dic) tipo «Otro»: nadie de frente no es un defecto
    de_todo = otro.activo()
    inutiles = [(it, _razon(otro.limpia(it) if de_todo else it)) for it in items if it["nombre"].upper() not in excep]
    inutiles = [(it, r) for it, r in inutiles if r is not None]
    if len(inutiles) > PARTE_IA_MAX * len(items):      # si dijera que casi nada sirve: solo las peores
        try:
            import vision_ia
            inutiles.sort(key=lambda p: -(1.0 if (p[0].get("ia") or {}).get("util") is False
                                          else vision_ia.parte_mala(p[0].get("ia"), p[0]["tipo"] == "dron")[0]))
        except Exception:
            pass
        inutiles = inutiles[:int(PARTE_IA_MAX * len(items))]
    if inutiles:
        for it, r in inutiles:
            it["descartar"], it["por_descarte"] = True, "ia: %s" % r
        avisos.append("La IA local dejó fuera %d toma%s que no sirve%s: %s" % (
            len(inutiles), "s" if len(inutiles) > 1 else "", "n" if len(inutiles) > 1 else "", ", ".join("%s (%s)" % (i["nombre"], r) for i, r in inutiles[:4])
            + ("…" if len(inutiles) > 4 else "")))
    try:
        avisos += _videos_repetidos(items, excep)        # (mejora 874) la misma toma dos veces: una sola
    except Exception as ex:
        log("Aviso: no se pudieron buscar los videos repetidos (%s)" % ex)
    try:
        avisos += _avisos_del_archivo(items)             # (mejoras 863, 865, 871) cuadros rotos, audio corrido, reenviados
    except Exception:
        pass
    try:
        avisos += _avisos_del_sonido(items)              # (mejora 883) un canal mudo o en contrafase
    except Exception:
        pass
    try:
        avisos += _fotos_vivas(items, excep)             # (mejora 932) los 3 s de las Live Photos del iPhone
    except Exception as ex:
        log("Aviso: no se pudieron buscar las Live Photos (%s)" % ex)
    if de_todo:                                      # lo de otros días entra (un viaje) y no hay preparativos ni ceremonia
        otro.ordenar(items)
        avisos = otro.avisos(avisos)
    avisos = [_marca_una_vez(a) for a in avisos]           # (15-dic) «Canon Canon EOS» -> «Canon EOS» en los avisos
    # (mejora 2022) la cámara sin sonido va PRIMERO: la pantalla de Material enseña solo los 6 primeros avisos
    avisos = [a for a in avisos if "sin sonido" in a or a.startswith("NINGÚN video trae sonido")] + \
             [a for a in avisos if not ("sin sonido" in a or a.startswith("NINGÚN video trae sonido"))]
    if _mejora(2339):
        try:
            _resumen_clasificacion(cfg, items)
        except Exception as ex:
            log("Aviso: no se pudo escribir el resumen de la clasificación (%s)" % ex)
    cfg["_avisos"], cfg["_camaras"] = avisos, _resumen_camaras(items)
    for a in avisos:
        log("Aviso: " + a)
    return cfg


# ------------------------------------------------------------------ todo junto
_TAMANOS = {}                        # (2-dic) el último tamaño visto de cada ruta (si el archivo desaparece a medias)


def _clave(ruta):                    # nombre + tamano: sirve aunque se muevan las carpetas o se pase a Mac
    try:
        t = _TAMANOS[ruta] = os.stat(ruta).st_size
    except FileNotFoundError:
        # (2-dic, VISTO: un video que se movió mientras corría el preanálisis tumbaba todo el análisis) con su último
        # tamaño la entrada del cache sigue siendo la misma; quien lo abra después verá que no está
        if ruta not in _TAMANOS:
            raise
        t = _TAMANOS[ruta]
    return "%s|%d" % (os.path.basename(ruta), t)


def _cache_ruta():
    return os.path.join(rutas.ANALISIS, "material.json")


def _leer_cache():
    try:
        cache = dict(_leer_json(_cache_ruta()).get("cache") or {})     # (15-dic) sin perder la caché si otro la reemplaza
    except Exception:
        cache = {}
    viejo = {}                          # cache de versiones anteriores: "ruta completa|tamano|fecha"
    for k, v in cache.items():
        partes = k.split("|")
        nueva = "%s|%s" % (re.split(r"[\\/]", partes[0])[-1], partes[1]) if len(partes) == 3 else k
        viejo[nueva] = v
    try:                                # (17-nov) lo que se alcanzo a analizar antes de un corte (punto de guardado)
        if os.path.getmtime(_parcial_ruta()) > (os.path.getmtime(_cache_ruta()) if os.path.exists(_cache_ruta()) else 0):
            viejo.update(_leer_json(_parcial_ruta()).get("cache", {}))
    except Exception:
        pass
    return viejo


# ---- (17-nov, la persona: «por si se borra la caché del programa o se cierra inesperadamente y no tenga que analizar»)
# Antes el analisis se guardaba UNA vez, al final: si el programa se cerraba a los 50 minutos, se perdia todo.
#  - Punto de guardado: cada minuto, lo analizado hasta ahi (datos/analisis/material_parcial.json).
#  - Ficha junto al material: al terminar, cada carpeta del evento se lleva su analisis en «.trailer/analisis.json»
#    (carpeta oculta). Si se borra la cache del programa, se reinstala o se abre el evento en otra PC, se lee de ahi.
FICHA = os.path.join(".trailer", "analisis.json")
_ult_punto = [0.0]


def _parcial_ruta():
    return os.path.join(rutas.ANALISIS, "material_parcial.json")


def _punto_de_guardado(cache, ya=False):
    import time
    if not ya and time.time() - _ult_punto[0] < 60.0:
        return
    _ult_punto[0] = time.time()
    try:                                # otro hilo (el oido) puede estar escribiendo: si choca, se guarda en el siguiente
        _guardar_json(_parcial_ruta(), {"version": VERSION, "cache": dict(cache)}, indent=None)
    except Exception:
        pass


# ---- (17-nov, la persona: «cada video analizado, de una vez incrusta los metadatos») INCRUSTADO en el archivo, al
# momento: el analisis de cada toma va en un flujo aparte del MISMO archivo («video.mp4:trailer», flujo alterno de NTFS).
# No toca ni un byte del video ni de la foto (ni su tamaño ni su fecha, que se restaura): reescribir un MP4 para meterle
# metadatos por dentro pondria en riesgo el original. Viaja con el archivo al moverlo o renombrarlo en discos NTFS; al
# copiarlo a exFAT, a una Mac o a la nube se pierde, y ahi queda la ficha de la carpeta («.trailer/analisis.json»).
FLUJO = ":trailer"


def escribir_en_material():
    """(15-dic) False con TRAILER_NO_ESCRIBIR_MATERIAL=1: nada se escribe dentro de las carpetas del material (flujo
    «:trailer», «.trailer/» con su ficha y material.csv, etiquetas de metadatos.py): todo queda solo en DATOS y la
    lectura sigue igual. Lo ponen por defecto las pruebas en seco (herramientas/storyboard.py y probar_en_seco.py)."""
    return os.environ.get("TRAILER_NO_ESCRIBIR_MATERIAL", "").strip() != "1"


def _sin_viajeros():
    """(15-dic) Con TRAILER_NO_ESCRIBIR_MATERIAL=1, lo que escenas_ia deja junto al material («.trailer/voces.json»,
    «personas.json» y, por caras.guardar_personas, «caras.json») tampoco se escribe: MEDIDO con la foto de D: antes y
    después de probar_en_seco, era lo único que aún cambiaba. Puente hasta que escenas_ia._guardar_viajero mire la
    variable él mismo; leer sigue igual."""
    if escribir_en_material():
        return
    try:
        import escenas_ia
        if not getattr(escenas_ia._guardar_viajero, "en_seco", False):
            def _nada(*a, **k):
                return None
            _nada.en_seco = True
            escenas_ia._guardar_viajero = _nada
    except Exception:
        pass


def _incrustar(d):
    """Deja en el archivo lo que se sabe de el. Solo Windows/NTFS; si no se puede, no pasa nada."""
    ruta = (d or {}).get("ruta")
    if os.name != "nt" or not ruta or d.get("error") or not escribir_en_material():
        return False
    try:
        st = os.stat(ruta)
        with open(ruta + FLUJO, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.utime(ruta, ns=(st.st_atime_ns, st.st_mtime_ns))      # la fecha del archivo es la hora de la camara: intacta
        return True
    except Exception:
        return False


def _leer_incrustado(ruta):
    if os.name != "nt":
        return None
    try:
        with open(ruta + FLUJO, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and not d.get("error") else None
    except Exception:
        return None


def _leer_incrustados(cache, lista):
    """Completa la cache con lo incrustado en cada archivo. Devuelve cuantos recupero."""
    n = 0
    for _, r in lista:
        try:
            k = _clave(r)
        except OSError:
            continue
        tengo = cache.get(k)
        if tengo is not None and not tengo.get("error") and (tengo.get("ia") or {}).get("v"):
            continue
        d = _leer_incrustado(r)
        if d and (tengo is None or tengo.get("error") or tengo.get("v", 0) < d.get("v", 0)
                  or (not tengo.get("ia") and d.get("ia"))):
            d["ruta"] = r
            cache[k] = d
            n += 1
    return n


def _receta():
    """(modulo armado/receta.py, tipo de evento elegido): las cuentas del armado, sin DaVinci."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("receta", rutas.codigo("receta.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    tipo = "xv"
    try:
        import motor
        tipo = motor.leer_estado().get("tipo_evento", "xv")
    except Exception:
        pass
    return mod, tipo


# (1-dic, sesion principal: «analizar tarda 40 s cada armado aunque no haya nada nuevo») MEDIDO en el XV 21-nov con el
# material ya analizado: _metadatos_visibles 22 s porque la parte «PLANTILLAS» sale de un plan de prueba que cambia un
# poco en cada vuelta («VERTICAL 3 MIN en 0:00» <-> «0:00, 0:33»): el comentario cambiaba y se reescribian 56-364
# archivos (y la receta costaba 5,7 s). Ahora la receta se guarda con una LLAVE (lo que la decide, sin el tamaño de los
# archivos, que cambia al escribirles los metadatos) y cada archivo con su huella (tamaño, fecha, lo escrito): lo que
# no cambio ni se relee.
HUELLAS_META = "metadatos_huellas.json"
RECETA_ESTADO = ("tipo_evento", "ruido", "igualar", "usar_verticales", "plantillas_ref", "plantillas_trailer",
                 "plantilla_trailer", "intro_tipo", "voz", "musica_estilo")


def _llave_receta(items, fecha, tipo, mod=None, con_usos=True):
    """Lo que decide la receta. con_usos=False: sin lo que eligieron las plantillas (usos_plantillas.json, que cambia
    en cada armado): la llave de lo caro (receta.calcular.usos_planes)."""
    import hashlib
    try:
        import motor
        est = motor.leer_estado()
    except Exception:
        est = {}
    codigo = []
    for f in ("receta.py", "build_trailers.py", "metadatos.py", "armar_ref.py", "plantilla_ref.py"):
        try:
            st = os.stat(rutas.codigo(f))
            codigo.append([f, st.st_size, int(st.st_mtime)])
        except Exception:
            codigo.append([f, None, None])
    plantillas = []
    try:                                         # (1-dic) y como estan leidas las plantillas de referencia elegidas
        plantillas = [[n, info.get("detector"), info.get("tipos"), info.get("chico"), len(info.get("planos") or [])]
                      for n, info in mod.plantillas_elegidas()] if mod is not None else []
    except Exception:
        plantillas = []
    codigo.append(["armar_ref.py", plantillas])
    try:                                         # lo que el ultimo armado eligio en ellas (armar_ref.anotar_usos)
        if con_usos:
            with open(os.path.join(rutas.ANALISIS, "usos_plantillas.json"), "rb") as f:
                codigo.append(["usos_plantillas", hashlib.sha1(f.read()).hexdigest()])
    except OSError:
        pass
    datos = [fecha, tipo, codigo, {k: est.get(k) for k in RECETA_ESTADO},
             sorted([os.path.normcase(i.get("ruta") or ""), i.get("momento"), bool(i.get("descartar")),
                     i.get("hora"), round(float(i.get("dur") or 0), 2)] for i in items)]
    return hashlib.sha1(json.dumps(datos, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _huella_campos(campos):
    import hashlib
    return hashlib.sha1(json.dumps(campos, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:20]


SIN_METADATOS = {"si": False}      # (2-dic) motor lo enciende al continuar un armado


def _carpeta_de(ruta):
    """«27 NOV BODA / ORIGINAL VIDEO / HORIZONTAL»: las tres últimas carpetas de un archivo (sin la letra del disco)."""
    partes = [p for p in re.split(r"[\\/]", os.path.dirname(os.path.abspath(ruta))) if p and not p.endswith(":")]
    return " / ".join(partes[-3:])


class _Sugerencias:
    """(25-dic, mejora 3080; la persona: «lo analizado no se repite, por ley»; MEDIDO en la boda 62 ya analizada: 23 a 38 s de
    plan y 834 a 864 archivos escritos en CADA rearmado) Lo que se escribe de una toma y sale del PLAN de los videos
    (PLANTILLAS, color y ruido sugeridos), aparte de lo que es suyo. Primero se mira qué archivos hay que escribir por algo
    suyo; el plan se pide solo si hay alguno, y se guarda con el evento (boveda.guardar_plan): se vuelve a planear si entra
    un video que ese plan no conoce, no porque se elija otra plantilla ni porque el programa se actualice."""

    def __init__(self, items, fecha, log, huellas):
        self.items, self.fecha, self.log, self.huellas = items, fecha, log, huellas
        self.mod, self.tipo = _receta()
        self.todo, self.hecho = {}, ""

    def propias(self):
        """{ruta: papel y cortes}: de cada toma, sin planear nada."""
        try:
            return {k: {"papel": n.get("papel") or "", "cortes": n.get("texto") or ""}
                    for k, n in self.mod.cortes(self.items, self.tipo).items()}
        except Exception:
            return {}

    def _de_antes(self):
        """El plan que dejó una versión anterior (metadatos_huellas.json, por ruta): también vale."""
        usos = self.huellas.get("usos_planes")
        if not isinstance(usos, dict) or not usos:
            return {}
        import boveda
        tomas = {boveda.toma_id(it): {"m": it.get("momento"), "u": usos.get(os.path.normcase(it["ruta"])) or {}}
                 for it in self.items if it.get("ruta")}
        en_plan = sum(1 for t in tomas.values() if t["u"])
        return {"tipo": self.tipo, "tomas": tomas} if en_plan >= 0.5 * len(usos) else {}

    def preparar(self, pendientes):
        """`pendientes`: [(toma, ¿el archivo ya trae PLANTILLAS?)] de lo que se va a escribir."""
        import boveda
        import time as _tr
        try:
            plan = boveda.leer_plan(_raices()) or self._de_antes()
            tomas = plan.get("tomas") if plan.get("tipo") == self.tipo else None
            tomas = tomas if isinstance(tomas, dict) else {}
            nuevas = [it for it, trae in pendientes if not trae and not it.get("descartar")
                      and (it.get("tipo") != "foto" or not tomas) and boveda.toma_id(it) not in tomas]
            if nuevas and self.fecha:
                t_r = _tr.time()
                self.mod.calcular({"items": self.items, "fecha": self.fecha}, self.tipo, con_cortes=False)
                usos = getattr(self.mod.calcular, "usos_planes", None) or {}
                tomas = {boveda.toma_id(it): {"m": it.get("momento"), "u": usos.get(os.path.normcase(it["ruta"])) or {}}
                         for it in self.items if it.get("ruta")}
                plan = {"tipo": self.tipo, "tomas": tomas, "hecho": _tr.strftime("%Y-%m-%d")}
                if _tr.time() - t_r >= 5:
                    self.log("Dónde iría cada toma (para sus metadatos), calculado en %.0f s; queda guardado con el evento."
                             % (_tr.time() - t_r))
            if plan.get("tomas"):
                boveda.guardar_plan(_raices(), plan)
            usos, sin_plan = {}, set()
            for it in self.items:
                k = os.path.normcase(it.get("ruta") or "")
                t = tomas.get(boveda.toma_id(it))
                if t and t.get("m") == it.get("momento") and not it.get("descartar"):
                    usos[k] = t.get("u") or {}
                elif not it.get("descartar"):
                    sin_plan.add(k)                  # el plan no la conoce o era de otro momento: no se dice nada
            self.todo = self.mod.calcular({"items": self.items, "fecha": self.fecha}, self.tipo, usos_planes=usos,
                                          con_cortes=False, sin_plan=sin_plan)
            self.hecho = str(plan.get("hecho") or "")
        except Exception as ex:
            self.log("Aviso: no se pudo calcular la receta de las tomas para los metadatos (%s)" % ex)

    def de(self, k, propia, ya):
        """La receta entera de la toma `k`; lo que hoy no se sabe se queda como lo traía el archivo."""
        import metadatos
        r = dict(self.todo.get(k) or {}, **(propia or {}))
        if not r.get("usos"):
            r["usos"] = metadatos.grupo((ya or {}).get("comentario"), "PLANTILLAS")
        elif self.hecho and " (plan del " not in r["usos"] and not r["usos"].startswith("no entra"):
            a, m, d = self.hecho.split("-")
            r["usos"] += " (plan del %d-%s-%s)" % (int(d), metadatos.MESES[int(m) - 1], a)
        return r


def _nombre_para_metadatos(fecha):
    """(mejora 3081) El nombre que el armado le va a poner a este evento (motor._nombre_evento), antes de que lo anote."""
    try:
        import motor
        return motor.evento_de_ahora(fecha)
    except Exception:
        return ""


def _metadatos_visibles(cache, items, log, fecha=None):
    """(18-nov, la persona: «no hay metadatos en los videos y deberían estar») Lo que se entiende de cada VIDEO queda
    escrito dentro del archivo original como etiquetas normales (titulo y comentario que se ven en Propiedades >
    Detalles de Windows, en DaVinci, VLC...): metadatos.py, que solo toca la cabecera y guarda la original.
    El archivo crece unos cientos de bytes, y aqui todo lo que lo reconoce por nombre|tamaño se pasa al tamaño nuevo:
    la cache, los demas .json del analisis (personas, voz, ruido...) y su proxy. Devuelve cuantos escribio."""
    if not escribir_en_material():               # (15-dic) prueba en seco: el material no se toca
        return 0
    try:
        import motor
        if motor.leer_estado().get("metadatos_visibles", True) is False:
            return 0
    except Exception:
        pass
    try:
        import metadatos
    except Exception:
        return 0
    cambios, hechos, fallos = [], 0, 0
    voces, personas = {}, {}
    try:                                         # lo que DaVinci escucho y a quien reconocio (si ya hubo un armado)
        import escenas_ia
        voces, personas = escenas_ia.leer_cache() or {}, escenas_ia.leer_personas() or {}
    except Exception:
        pass
    ruta_h = os.path.join(rutas.ANALISIS, HUELLAS_META)
    try:
        with open(ruta_h, encoding="utf-8") as f:
            huellas = json.load(f)
    except Exception:
        huellas = {}
    archivos_h = dict(huellas.get("archivos") or {})
    recetas, sugiere = {}, None
    try:                                         # en que plantilla y minuto iria cada toma, su color y su ruido
        if _mejora(3080):
            sugiere = _Sugerencias(items, fecha, log, huellas)
            recetas, huellas = sugiere.propias(), {}
            raise StopIteration
        mod, tipo = _receta()
        llave = _llave_receta(items, fecha, tipo, mod)
        if huellas.get("llave") == llave and isinstance(huellas.get("receta"), dict):
            recetas = huellas["receta"]          # (1-dic) lo mismo que la vez pasada: ni se recalcula
        else:
            # (7-dic, MEDIDO en la boda 27-nov: 111-155 s callados en cada armado) la llave cambiaba SIEMPRE (lleva lo
            # que eligieron las plantillas, que cada armado reescribe) y se volvía a planear todo: lo caro (dónde iría
            # cada toma en las versiones) va con su propia llave, sin eso
            import time as _tr
            t_r = _tr.time()
            llave_p = _llave_receta(items, fecha, tipo, mod, con_usos=False)
            previo = huellas.get("usos_planes") if huellas.get("llave_planes") == llave_p else None
            recetas = mod.calcular({"items": items, "fecha": fecha}, tipo, usos_planes=previo) if fecha else {}
            huellas = {"llave": llave, "receta": recetas, "llave_planes": llave_p,
                       "usos_planes": getattr(mod.calcular, "usos_planes", None)}
            if _tr.time() - t_r >= 5:
                log("Dónde iría cada toma (para sus metadatos), calculado en %.0f s." % (_tr.time() - t_r))
    except StopIteration:
        pass
    except Exception as ex:
        log("Aviso: no se pudo calcular la receta de las tomas para los metadatos (%s)" % ex)
    ULTIMO.update(campos={}, recetas=recetas)
    # (24-nov) la nitidez tipica de cada camara (videos) y de las fotos del evento: contra eso se nombra el enfoque y
    # se dan las estrellas (una GoPro gran angular mide la mitad que una camara con tele y no por eso esta desenfocada)
    def mediana(xs):
        xs = sorted(x for x in xs if isinstance(x, (int, float)))
        return xs[len(xs) // 2] if xs else None
    por_camara = {}
    for it in items:
        if it.get("tipo") != "foto":
            por_camara.setdefault((it.get("camara") or "?", it.get("ancho"), it.get("tipo")), []).extend(
                (it.get("vista") or {}).get("nit") or [])
    refs = {k: mediana(v) for k, v in por_camara.items() if len(v) >= 20}
    ref_fotos = mediana([it.get("nitidez") for it in items if it.get("tipo") == "foto"])
    try:                                         # (1-dic) la belleza y la calidad de la IA de las tomas, contra el evento
        ref_ia = metadatos.ref_evento(items)
    except Exception:
        ref_ia = {}
    import time as _time
    t0 = _time.time()

    def uno(it, solo_mirar=False):
        """Una toma: -> None (nada que anotar), "fallo" o (normcase, [tamaño, mtime, huella], escrito, cambio|None).
        solo_mirar: si hay que escribirla, en vez de escribirla devuelve ("escribir", it, ¿trae PLANTILLAS?)."""
        ruta = it["ruta"]
        try:
            k = _clave(ruta)
            d_c = cache.get(k)                   # (20-dic, mejora 2380) la carpeta en la que llegó: una vez y no cambia
            if isinstance(d_c, dict):
                if not d_c.get("carpeta_original"):
                    d_c["carpeta_original"] = _carpeta_de(ruta)
                it.setdefault("carpeta_original", d_c["carpeta_original"])
            ref = {"nitidez": ref_fotos} if it.get("tipo") == "foto" else {
                "nit": refs.get((it.get("camara") or "?", it.get("ancho"), it.get("tipo")))}
            ref.update(ref_ia.get("foto" if it.get("tipo") == "foto" else "video") or {})
            campos = metadatos.campos_de(it, voces.get(k), personas.get(k), recetas.get(os.path.normcase(ruta)), ref)
            if ULTIMO["campos"] is not None:
                ULTIMO["campos"][os.path.normcase(ruta)] = campos
            hc = _huella_campos(campos if sugiere is None else metadatos.lo_propio(campos))
            st = os.stat(ruta)
            nc = os.path.normcase(ruta)
            if archivos_h.get(nc) == [st.st_size, st.st_mtime_ns, hc]:
                return None                      # (1-dic) ya lo lleva y el archivo no cambio: ni se abre
            ya = metadatos.leer(ruta)
            if metadatos.al_dia(ruta, campos, ya):   # (ya lo lleva: titulo, comentario, etiquetas y estrellas)
                return nc, [st.st_size, st.st_mtime_ns, hc], False, None
            if solo_mirar:
                return "escribir", it, bool(metadatos.grupo((ya or {}).get("comentario"), "PLANTILLAS"))
            if sugiere is not None:              # ahora sí, con lo que dice el plan
                campos = metadatos.campos_de(it, voces.get(k), personas.get(k), sugiere.de(nc, recetas.get(nc), ya), ref)
            antes = st.st_size
            if not metadatos.escribir(ruta, campos):
                # (25-dic, mejora 3080) no se deja (los datos van delante del video): se anota y no se intenta en cada armado
                return None if sugiere is None else (nc, [st.st_size, st.st_mtime_ns, hc], False, None)
            st = os.stat(ruta)
            return (nc, [st.st_size, st.st_mtime_ns, hc], True,
                    (ruta, antes, st.st_size) if st.st_size != antes else None)
        except Exception:
            return "fallo"                       # en uso por otro programa o disco de solo lectura: la proxima vez

    tomas = [it for it in items if (it.get("ia") or it.get("momento")) and it.get("ruta") and os.path.exists(it["ruta"])]
    # (7-dic, MEDIDO en la boda 27-nov: 795 archivos, 194 s callados antes de «Metadatos escritos») cada archivo es
    # disco + el antivirus mirando lo escrito: en un disco rapido van 4 a la vez (cada uno toca solo SU archivo y su
    # respaldo); en uno que gira o por USB, de a uno como antes. Las cuentas se juntan aqui, en un solo hilo.
    juntos = 1
    try:
        import rendimiento
        if tomas and not rendimiento.disco_lento(tomas[0]["ruta"])[0]:
            juntos = rendimiento.a_la_vez(1, 4, 0.25)
    except Exception:
        pass
    def correr(f, xs):
        if juntos > 1 and len(xs) > 8:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(juntos) as ex:
                return list(ex.map(f, xs))
        return [f(x) for x in xs]
    if sugiere is None:
        resultados = correr(uno, tomas)
    else:                                        # (mejora 3080) primero qué hay que escribir; el plan, solo si hay algo
        resultados = correr(lambda it: uno(it, True), tomas)
        faltan = [r[1:] for r in resultados if r and r[0] == "escribir"]
        resultados = [r for r in resultados if not (r and r[0] == "escribir")]
        if faltan:
            sugiere.preparar(faltan)
            t0 = _time.time()
            resultados += correr(uno, [it for it, _trae in faltan])
    for r in resultados:
        if r == "fallo":
            fallos += 1
        elif r:
            nc, entrada, escrito, cambio = r
            archivos_h[nc] = entrada
            hechos += 1 if escrito else 0
            if cambio:
                cambios.append(cambio)
    if cambios:
        for ruta, antes, ahora in cambios:
            n = os.path.basename(ruta)
            if "%s|%d" % (n, antes) in cache:
                cache["%s|%d" % (n, ahora)] = cache.pop("%s|%d" % (n, antes))
        # los demas .json que guardan algo por nombre|tamaño. (17-dic, auditoría) UNO POR UNO: con un solo try, el primer
        # «Acceso denegado» (otro hilo lo leía) dejaba sin pasar los que seguían —escenas, personas, orientación,
        # estabilizar— y como metadatos_huellas.json sí se guardaba, no se repetía: esas tomas se volvían a analizar.
        # Temporal de este proceso e hilo y reintentos, como _guardar_json
        try:
            por_tam = _tamanos_nuevos(cambios)
            nombres_json = [f for f in os.listdir(rutas.ANALISIS) if f.endswith(".json")
                            and f not in ("material.json", "material_parcial.json")]
        except Exception:
            por_tam, nombres_json = None, []
        for f in nombres_json:
            p = os.path.join(rutas.ANALISIS, f)
            for vez in range(5):
                try:
                    with open(p, encoding="utf-8") as h:
                        texto = h.read()
                    nuevo = _pasar_tamanos(texto, por_tam)
                    if nuevo != texto:
                        tmp = "%s.%d-%d.tmp" % (p, os.getpid(), threading.get_ident())
                        with open(tmp, "w", encoding="utf-8") as h:
                            h.write(nuevo)
                        try:
                            os.replace(tmp, p)
                        finally:
                            if os.path.exists(tmp):
                                os.remove(tmp)
                    break
                except PermissionError:
                    __import__("time").sleep(0.1 * (vez + 1))
                except Exception:
                    break
        rutas.olvidar_guardado()                 # (26-nov) y lo que ya estaba leido en memoria, con las claves viejas
        try:                                     # el proxy lleva en su nombre la huella de nombre + tamaño
            for ruta, antes, ahora in cambios:
                for viejo in (rutas.ruta_proxy(ruta, antes), rutas.ruta_proxy_vieja(ruta, antes)):
                    if os.path.exists(viejo) and not os.path.exists(rutas.ruta_proxy(ruta, ahora)):
                        os.rename(viejo, rutas.ruta_proxy(ruta, ahora))
                        break
        except Exception:
            pass
    try:
        huellas["archivos"] = archivos_h
        _guardar_json(ruta_h, huellas, indent=None)
    except Exception:
        pass
    if hechos or fallos:
        log("Metadatos escritos dentro de %d fotos y videos en %.0f s (título, comentarios y etiquetas: se ven en "
            "Propiedades > Detalles)%s." % (hechos, _time.time() - t0, "; %d no se pudieron abrir para escribir (se "
                                            "intenta la próxima vez)" % fallos if fallos else ""))
    return hechos


def _tamanos_nuevos(cambios):
    """{tamaño de antes: [(nombre tal como va en un .json, tamaño nuevo)]} de [(ruta, antes, ahora)]: el nombre con y sin
    escapar lo no ASCII, y en minusculas (ruido_tomas guarda la ruta en minusculas)."""
    por_tam = {}
    for ruta, antes, ahora in cambios:
        n = json.dumps(os.path.basename(ruta), ensure_ascii=False)[1:-1]
        n2 = json.dumps(os.path.basename(ruta))[1:-1]
        for nombre in {n, n2, n.lower(), n2.lower()}:
            por_tam.setdefault(antes, []).append((nombre, ahora))
    return por_tam


def _pasar_tamanos(texto, por_tam):
    """(7-dic, MEDIDO en la boda 27-nov) Cada «nombre|tamaño viejo» del texto de un .json pasa al tamaño nuevo, en UNA
    pasada: antes era un replace por archivo y por forma del nombre sobre el texto entero (795 archivos x 4 formas sobre
    caras.json de 113 MB: ~56 s; ahora 0,14 s, el mismo resultado). Solo cambia el numero que va justo despues de un
    nombre de la lista y que es exactamente su tamaño de antes."""
    if not por_tam or "|" not in texto:
        return texto

    def uno(m):
        lista = por_tam.get(int(m.group(1)))
        if lista:
            i = m.start()
            for nombre, ahora in lista:
                if i >= len(nombre) and texto.startswith(nombre, i - len(nombre)):
                    return "|%d" % ahora
        return m.group(0)
    return re.sub(r"\|(\d+)", uno, texto)


def _raices():
    try:
        return [r for r in rutas.fuentes() if os.path.isdir(r)]
    except Exception:
        return []


def _raices_y_arriba(niveles=3, raices=None):
    """Las carpetas del evento y las que las contienen (hasta `niveles` hacia arriba), sin repetir.

    (18-nov, la persona: «ya analizó los videos... metí los videos y me dice que va a tardar 80 minutos») La primera
    vez solto «Nueva carpeta» y la ficha quedo en «Nueva carpeta/.trailer»; la segunda solto sus subcarpetas (VIDEO,
    CAMARA B, DRON...) y la ficha solo se buscaba DENTRO de cada carpeta soltada: no la encontraba."""
    out, vistas = [], set()
    for raiz in _raices() if raices is None else raices:
        d = os.path.abspath(raiz)
        for _ in range(niveles + 1):
            k = os.path.normcase(d)
            if k not in vistas:
                vistas.add(k)
                out.append(d)
            arriba = os.path.dirname(d)
            if not arriba or arriba == d or len(arriba) <= 3:      # la raiz del disco no
                break
            d = arriba
    return out


def _ficha_aparte(raiz):
    """(15-dic, mejora 996 de las 1000) Dónde va la ficha de una carpeta que no admite escribir (tarjeta con candado,
    carpeta de red sin permiso): DATOS/fichas/<carpeta>-<llave de su ruta>.json."""
    import hashlib
    llave = os.path.normcase(os.path.abspath(raiz))
    h = hashlib.blake2b(llave.encode("utf-8", "surrogatepass"), digest_size=8).hexdigest()
    nombre = re.sub(r'[\\/:*?"<>|]+', " ", os.path.basename(llave.rstrip("\\/")) or "unidad").strip()[:40] or "unidad"
    return os.path.join(rutas.DATOS, "fichas", "%s-%s.json" % (nombre, h))


def _leer_fichas(cache, raices=None):
    """Completa la cache con las fichas que viajan con el material (raices: el de otras carpetas). Devuelve cuantas tomas recupero."""
    n = 0
    for raiz in _raices_y_arriba(raices=raices):
        ficha = None
        for donde in [os.path.join(raiz, FICHA)] + ([_ficha_aparte(raiz)] if _mejora(1996) else []):
            try:
                with open(donde, encoding="utf-8") as f:
                    ficha = json.load(f).get("cache", {})
                break
            except Exception:
                continue
        if not ficha:
            continue
        for k, v in ficha.items():
            tengo = cache.get(k)
            if not isinstance(v, dict) or v.get("error"):
                continue
            if tengo is None or tengo.get("error") or tengo.get("v", 0) < v.get("v", 0) or \
                    (not (tengo.get("ia") or {}).get("v") and (v.get("ia") or {}).get("v")):
                cache[k] = v
                n += 1
    return n


def _guardar_archivo(cache):
    """(17-nov) Tercera copia, y ARCHIVO de todos los eventos: datos/archivo/<evento>.json con lo que se sabe de cada
    toma en pocas palabras (donde esta, momento, que pasa, etiquetas, belleza, personas). No se borra al empezar otro
    evento: sirve para buscar en todo lo grabado (herramientas/buscar.py)."""
    try:
        import motor
        evento = str(motor.leer_estado().get("evento") or "evento")
    except Exception:
        evento = "evento"
    tomas = []
    for v in cache.values():
        if not isinstance(v, dict) or v.get("error") or not v.get("ruta"):
            continue
        ia = v.get("ia") or {}
        inst = ia.get("instantes") or []
        det = ia.get("detalle") if isinstance(ia.get("detalle"), dict) else {}
        tomas.append({"nombre": v.get("nombre"), "ruta": v.get("ruta"), "tipo": v.get("tipo"),
                      "momento": v.get("momento"), "dur": round(float(v.get("dur") or 0), 1), "fecha": v.get("fecha"),
                      # (16-dic, mejora 2301) también qué pasa (Gemma) y lo que vio SigLIP 2, para buscar.py
                      "que_pasa": str(det.get("que_pasa") or ""),
                      "vistas": [str(x[0]) for x in (v.get("ia_tomas") or {}).get("vistas") or []
                                 if isinstance(x, (list, tuple)) and x],
                      "escena": ia.get("escena", ""), "etiquetas": ia.get("etiquetas") or [],
                      "belleza": ia.get("belleza"), "sirve": ia.get("util", True),
                      "clave": sorted({e for x in inst for e in (x[1] or [])}),
                      "caras": v.get("caras"), "prota": v.get("prota"), "vertical": not v.get("horizontal", True)})
    if tomas:
        limpio = re.sub(r'[\\/:*?"<>|]+', " ", evento).strip() or "evento"
        _guardar_json(os.path.join(rutas.DATOS, "archivo", limpio + ".json"),
                      {"evento": evento, "tomas": sorted(tomas, key=lambda t: t["nombre"] or "")}, indent=None)


_AVISADAS_SOLO_LECTURA = set()


def _incrustar_lo_nuevo(cache):
    """(25-dic, mejora 3080) El análisis dentro de cada archivo (flujo «:trailer»), solo en los que cambió: cada armado volvía a
    grabar los 865 en cada una de sus tres pasadas. Lo ya grabado, en incrustados.json: [tamaño, fecha, huella] por ruta."""
    import hashlib
    ruta_i = os.path.join(rutas.ANALISIS, "incrustados.json")
    try:
        with open(ruta_i, encoding="utf-8") as f:
            hechos = json.load(f)
    except Exception:
        hechos = {}
    cambio = False
    for v in list(cache.values()):
        ruta = v.get("ruta") if isinstance(v, dict) else None
        if not ruta or v.get("error"):
            continue
        try:
            st, k = os.stat(ruta), os.path.normcase(ruta)
            marca = [st.st_size, st.st_mtime_ns, hashlib.sha1(json.dumps(v, ensure_ascii=False).encode("utf-8", "replace")).hexdigest()[:16]]
            if hechos.get(k) == marca and os.path.exists(ruta + FLUJO):
                continue
            if _incrustar(v):
                hechos[k], cambio = marca, True
        except Exception:
            continue
    if cambio:
        try:
            _guardar_json(ruta_i, hechos, indent=None)
        except Exception:
            pass


def _guardar_fichas(cache, log=None):
    """Cada carpeta del evento guarda el analisis de SUS archivos (nombre + tamaño: sirve aunque se mueva la carpeta).
    (mejora 996) Devuelve las carpetas que no admitieron la ficha (su ficha quedó en DATOS/fichas)."""
    aparte = []
    try:
        _guardar_archivo(cache)
    except Exception:
        pass
    if _mejora(3080) and os.name == "nt" and escribir_en_material():
        _incrustar_lo_nuevo(cache)
    for v in list(cache.values()) if not _mejora(3080) else ():     # al terminar, cada archivo se lleva su analisis completo
        if isinstance(v, dict) and v.get("ruta") and os.path.exists(v["ruta"]):
            _incrustar(v)
    if not escribir_en_material():               # (15-dic) prueba en seco: la ficha y el .csv solo en DATOS (la caché)
        _a_la_boveda(cache, False, log)
        return aparte
    items_g = _items_guardados() if _mejora(1981) else None
    for raiz in _raices():
        base = os.path.normcase(os.path.abspath(raiz)) + os.sep
        suyas = {k: v for k, v in cache.items() if isinstance(v, dict) and not v.get("error")
                 and os.path.normcase(os.path.abspath(v.get("ruta") or "")).startswith(base)}
        if not suyas:
            continue
        try:
            d = os.path.join(raiz, os.path.dirname(FICHA))
            os.makedirs(d, exist_ok=True)
            _guardar_json(os.path.join(raiz, FICHA), {"version": VERSION, "cache": suyas}, indent=None)
            if items_g is not None:
                try:
                    _csv_material(os.path.join(d, "material.csv"), suyas, items_g)
                except Exception:
                    pass
            if os.name == "nt":
                import ctypes
                ctypes.windll.kernel32.SetFileAttributesW(d, 2)      # oculta
        except Exception:
            # disco de solo lectura o lleno: el programa sigue con su cache. (mejora 996) Y la ficha va a DATOS, con la
            # ruta de la carpeta como llave: si se borra la cache, no se vuelve a analizar
            if _mejora(1996) and not os.path.exists(os.path.join(raiz, FICHA)):
                try:
                    _guardar_json(_ficha_aparte(raiz), {"version": VERSION, "carpeta": os.path.abspath(raiz),
                                                        "cache": suyas}, indent=None)
                    aparte.append(raiz)
                except Exception:
                    pass
    _a_la_boveda(cache, True, log)
    return aparte


ULTIMO = {"campos": None, "recetas": None}       # (3089) lo que _metadatos_visibles acaba de sacar de cada toma: no se saca otra vez


def _decir_evento(fecha):
    """(25-dic, mejoras 3081 y 3088) El nombre que va a llevar este evento, a quien escribe con él: los metadatos y su carpeta."""
    nombre = _nombre_para_metadatos(fecha)
    try:
        import carpeta_evento
        import metadatos
        metadatos.poner_evento(nombre if _mejora(3081) else "")
        carpeta_evento.poner_evento(nombre)
    except Exception:
        pass


def _para_leer(res, log=None):
    """(25-dic, mejora 3089) RESUMEN.txt y TOMAS.csv en la carpeta de metadatos del evento."""
    try:
        import carpeta_evento
        import motor
        recetas, tipo = ULTIMO["recetas"], motor.leer_estado().get("tipo_evento") or "xv"
        if recetas is None:
            recetas = _Sugerencias(res["items"], None, None, {}).propias()
        fecha = motor.fecha_evento() or str(res.get("fecha") or "")
        carpeta_evento.legible(_raices(), res["items"], ULTIMO["campos"], recetas, fecha, tipo)
        import carpeta_material                  # (26-dic, mejora 3092) y la carpeta METADATOS de cada carpeta de material
        carpeta_material.escribir(_raices(), res["items"], ULTIMO["campos"], recetas, fecha, tipo, log)
    except Exception:
        pass
    ULTIMO.update(campos=None, recetas=None)


def _a_la_boveda(cache, en_material, log=None):
    """(20-dic, mejora 2379) La bóveda de metadatos (boveda.py): el análisis del evento con copias fechadas en
    DATOS/metadatos/<EVENTO> y, junto al material, las huellas, cortes y giros de SUS archivos. No lanza nunca."""
    try:
        import boveda
        boveda.guardar(cache, _raices(), en_material, log)
    except Exception:
        pass


def _items_guardados():
    """{ruta normalizada: item} de la última clasificación guardada (momento, descartes, hora real)."""
    try:
        with open(_cache_ruta(), encoding="utf-8") as f:
            its = json.load(f).get("items") or []
        return {os.path.normcase(os.path.abspath(i.get("ruta") or "")): i for i in its if isinstance(i, dict)}
    except Exception:
        return {}


def _csv_material(destino, suyas, items_por_ruta):
    """(15-dic, mejora 981 de las 1000) «.trailer/material.csv» junto a la ficha: una fila por archivo (momento, si queda
    fuera y por qué, hora real y de la cámara, cámara y lo medido) para abrirlo en Excel sin el programa."""
    import csv
    filas = []
    for v in sorted(suyas.values(), key=lambda x: str(x.get("hora") or "")):
        it = items_por_ruta.get(os.path.normcase(os.path.abspath(v.get("ruta") or ""))) or {}
        filas.append([v.get("nombre", ""), it.get("tipo") or v.get("tipo", ""), it.get("momento", ""),
                      "sí" if it.get("descartar") else "", it.get("por_descarte", ""),
                      str(it.get("hora") or v.get("hora") or "")[:19].replace("T", " "),
                      str(it.get("hora_camara") or v.get("hora") or "")[:19].replace("T", " "),
                      v.get("origen_hora", ""), it.get("reloj", ""), v.get("camara", ""), ficha(v)])
    tmp = destino + ".escribiendo"
    try:
        with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")                   # Excel en español separa con «;»
            w.writerow(["archivo", "tipo", "momento", "fuera", "por qué fuera", "hora real", "hora de la cámara",
                        "de dónde sale la hora", "reloj", "cámara", "medidas"])
            w.writerows(filas)
        rutas.reemplazar(tmp, destino)
    finally:
        if os.path.exists(tmp):                                # la copia a medias es NUESTRA
            os.remove(tmp)
    return len(filas)


PASO_AUDIO = 0.5             # s por muestra del nivel de audio («audio» de cada video)
SOLAPE_MIN = 24              # muestras (12 s) que dos tomas deben sonar juntas para decir que son el mismo momento
CRUCE_MIN = 0.6              # parecido minimo del sonido (correlacion de los niveles, -1..1)


def _envolvente(it):
    """El nivel del audio de un video, normalizado (media 0, desvio 1); None si no tiene o es plano."""
    if np is None or it["tipo"] == "foto" or not it.get("audio_pista", True):
        return None
    a = np.asarray(it.get("audio") or [], dtype=np.float32)
    if len(a) < SOLAPE_MIN:
        return None
    a = np.maximum(a, -60.0)
    if float(a.std()) < 1.5:
        return None
    return (a - a.mean()) / a.std()


def _cruce(a, b):
    """(parecido, L, solape): el desfase L (en muestras) en que a[i] suena como b[i+L], o None."""
    n, m = len(a), len(b)
    c = np.correlate(b, a, mode="full")                       # c[k]: L = k - (n - 1)
    lags = np.arange(-(n - 1), m)
    solape = np.minimum(n, m - lags) - np.maximum(0, -lags)
    validos = solape >= SOLAPE_MIN
    if not validos.any():
        return None
    r = np.where(validos, c / np.maximum(solape, 1), -9.0)
    k = int(np.argmax(r))
    mejor = float(r[k])
    otro = np.concatenate([r[:max(0, k - 6)], r[k + 7:]])     # el pico debe destacar (no ser musica pareja)
    if mejor < CRUCE_MIN or (len(otro) and float(otro.max()) > mejor - 0.15):
        return None
    return mejor, int(lags[k]), int(solape[k])


def _con_reloj_puesto(nuevos, avisos):
    """(mejora 2785) La cámara ya puesta en hora: fuera su «no es el día del evento: los ordené por contenido»."""
    ya = {a.split(": el reloj estaba sin poner", 1)[0] for a in nuevos}
    avisos[:] = [a for a in avisos if not (a.endswith("los ordené por contenido.") and a.rsplit(": ", 2)[0] in ya)]
    return nuevos


def _quitar_ajenos(cache, lista, log, mios=None):
    """(23-dic, mejora 2786; VISTO en la boda 62: la novia recostada junto a su vestido llevaba el análisis de OTRO video,
    el 027 de la boda 19 —«intercambian anillos», 22:35— y salió en pleno baile) Los videos que recibieron de la bóveda
    el análisis de otro archivo (boveda.es_ajeno: el archivo dice otra hora de grabación) se analizan de verdad: solo esos,
    nunca se habían mirado. MEDIDO: 137 videos en 0,01 s. `mios`: lo que el programa ya tenía antes de leer lo que viaja con
    el material (VISTO: sin la IA grande el análisis bueno no trae «ia» y la ficha del material, con el ajeno, lo volvía a
    pisar: el 027 se analizaba otra vez en CADA armado): si el suyo ya se hizo, vuelve y no se analiza más."""
    try:
        import boveda
        import ia_tomas
    except Exception:
        return 0
    malos, vuelven = [], 0
    for t, r in lista:
        try:
            k = _clave(r)
        except OSError:
            continue
        if t != "foto" and isinstance(cache.get(k), dict) and boveda.es_ajeno(r, cache[k]):
            ajeno, mio = cache.pop(k), (mios or {}).get(k)
            ia_tomas.sin_heredar(k)
            if isinstance(mio, dict) and mio is not ajeno and not mio.get("error") and not boveda.es_ajeno(r, mio):
                cache[k] = mio
                vuelven += 1
                continue
            malos.append(os.path.basename(r))
    if malos:
        log("%d video%s llevaba%s el análisis de otro archivo (mismo número y casi el mismo tamaño, de otro evento): se "
            "analiza%s de verdad: %s" % (len(malos), "" if len(malos) == 1 else "s", "" if len(malos) == 1 else "n",
                                          "" if len(malos) == 1 else "n", ", ".join(n[:60] for n in malos[:4])))
    return len(malos) + vuelven


def _sincronizar_por_audio(items):
    """(1.5.7) Una camara con el reloj mal (otra fecha, «dudoso») se pone en hora comparando su SONIDO con el de las
    tomas que tienen la hora bien (el celular): si en una toma de la camara y una del celular el nivel del audio sube y
    baja igual, grabaron lo mismo, y eso da la hora real de la camara. Hacen falta 2 tomas que coincidan en el desfase
    (o 1 muy clara). Tambien anota las tomas SIMULTANEAS de distintas camaras («simultaneas»: para alternar angulos)."""
    if np is None:
        return []
    avisos = []
    buenos = [i for i in items if i["tipo"] != "foto" and i.get("reloj") != "dudoso" and _envolvente(i) is not None]
    env = {id(i): _envolvente(i) for i in items if i["tipo"] != "foto"}
    for camara, g in _grupos([i for i in items if i.get("reloj") == "dudoso" and i["tipo"] != "foto"]).items():
        desfases = []
        for d in g:
            ed = env.get(id(d))
            if ed is None or not d.get("hora_camara"):
                continue
            for b in buenos:
                if _camara(b) == camara:
                    continue
                r = _cruce(ed, env[id(b)])
                if r:
                    real = _dt(b) + datetime.timedelta(seconds=r[1] * PASO_AUDIO)
                    camara_dt = _inicio_camara(d)          # (mejora 807) el inicio aunque su hora sea la del final
                    desfases.append(((real - camara_dt).total_seconds(), r[0], r[2]))
        if not desfases:
            continue
        valores = sorted(x[0] for x in desfases)
        med = valores[len(valores) // 2]
        cerca = [x for x in desfases if abs(x[0] - med) <= 60]
        if len(cerca) >= 2 or (len(cerca) == 1 and cerca[0][1] >= 0.8 and cerca[0][2] >= 40):
            off = sorted(x[0] for x in cerca)[len(cerca) // 2]
            for i in g:
                if i.get("hora_camara"):
                    i["hora"] = (_inicio_camara(i) + datetime.timedelta(seconds=off)).isoformat(timespec="seconds")
                    i["reloj"] = "audio"
            avisos.append("%s: el reloj estaba mal; la puse en hora por el SONIDO (coincide con %d tomas de otras camaras)."
                          % (camara, len(cerca)))
    # tomas simultaneas de distintas camaras (con la hora ya buena): para alternar angulos en los momentos clave
    con_hora = [i for i in items if i["tipo"] != "foto" and i.get("reloj") != "dudoso" and i.get("dur")]
    for i in con_hora:
        i.pop("simultaneas", None)
    for x in range(len(con_hora)):
        a = con_hora[x]
        a0 = _dt(a)
        for y in range(x + 1, len(con_hora)):
            b = con_hora[y]
            if _camara(a) == _camara(b):
                continue
            desde = (_dt(b) - a0).total_seconds()             # b empieza «desde» s despues que a
            if desde >= a["dur"] or -desde >= b["dur"]:
                continue
            ea, eb = env.get(id(a)), env.get(id(b))
            oido = False
            if ea is not None and eb is not None:             # el sonido afina el desfase (medio segundo) y CONFIRMA
                r = _cruce(ea, eb)
                if r and abs(-r[1] * PASO_AUDIO - desde) <= 90:
                    desde, oido = -r[1] * PASO_AUDIO, True
            if min(a["dur"], desde + b["dur"]) - max(0.0, desde) < 2.0:
                continue
            a.setdefault("simultaneas", []).append({"ruta": b["ruta"], "desde": round(desde, 2), "audio": oido})
            b.setdefault("simultaneas", []).append({"ruta": a["ruta"], "desde": round(-desde, 2), "audio": oido})
    return avisos


def _hora_del_nombre_original(cache):
    """(14-dic, VISTO en la boda 14-nov: «VID_20261114_123951» —el niño con los anillos, en la ceremonia— y
    «VID_20261114_132820» —la firma— ya renombrados y sin el nombre original en sus metadatos: su hora salió de
    creation_time, que es UTC, 18:39 y 19:28, y caían en la FIESTA) si se sabe el nombre con que llegó (historial de
    nombres) y trae la hora del celular, esa hora manda sobre la de los metadatos o la del archivo, como en _info_video."""
    for d in cache.values():
        if d.get("origen_hora") not in ("camara", "archivo") or not d.get("nombre_original"):
            continue
        h = _hora_de_nombre(d["nombre_original"])
        if h is not None:
            d["hora"], d["origen_hora"] = h.isoformat(), "nombre"


def _nombres_originales(cache):
    """(1.5.7) El nombre con que llego cada archivo (antes de renombrarlo), por la lista datos/analisis/nombres.json: lo
    usa _camara para saber de que camara es. Lo nuevo ya lo anota renombrar_cache; esto completa lo de antes."""
    try:
        with open(os.path.join(rutas.ANALISIS, "nombres.json"), encoding="utf-8") as f:
            hist = json.load(f)
    except Exception:
        return
    # (4-dic) SOLO por RUTA completa: «FOTO 001 (MAQUILLAJE).jpg» se repite en cada evento (481 de 1288 nombres) y por
    # nombre se le daba a un archivo el nombre original de OTRO evento. MEDIDO en la boda 14-nov: por nombre, 384 de 482
    # salian mal («2.jpg» en vez de «_MG_9469…»; «FX30-2493.MP4», de Zacapa, a un video del celular), aun exigiendo
    # que el nombre fuera unico. Lo seguro es lo que el archivo lleva dentro (_info_foto / _info_video): esto es el
    # respaldo para lo renombrado antes de eso
    por_ruta = {}                                # ruta de hoy -> nombre con que llego
    for vez in hist:                             # cada vez, todos los cambios a la vez (dos archivos pueden intercambiar)
        nuevo, movidos = {}, set()
        for a, b in vez.get("cambios") or []:
            na, nb = os.path.normcase(os.path.abspath(a)), os.path.normcase(os.path.abspath(b))
            nuevo[nb] = por_ruta.get(na, os.path.basename(a))
            movidos.add(na)
        for k, v in por_ruta.items():
            if k not in movidos and k not in nuevo:
                nuevo[k] = v
        por_ruta = nuevo
    for d in cache.values():
        if "nombre_original" in d:
            continue
        r = d.get("ruta")
        o = _original_util(por_ruta.get(os.path.normcase(os.path.abspath(r)))) if r else None
        if o and o != d.get("nombre"):
            d["nombre_original"] = o


MAX_FOTOS_IA = 200         # con mas fotos que esto, las fotos se ordenan por su hora (EXIF) y la IA mira solo los videos
DETALLE_SIN_PERSONA = ("lugar", "objeto", "nadie")     # (mejora 1887) lo que la toma enseña, según la 12B


def _sin_persona_y_bien(de):
    """(15-dic, mejora 1887. VISTO en MAZATE y en la boda 27-nov: la fuente del jardín que abre la recepción y el pastel
    que llevan a la mesa, fuera enteras por «gente sin cabeza»: alguien que pasa con la cabeza fuera del cuadro) la
    cabeza cortada no es defecto si la toma NO es de personas: la 12B, que la miró entera, dice que enseña un lugar o un
    objeto, la da por buena y ve bien TODOS sus cuadros. La novia sin cabeza (FX30-2563, la 12B la vio bien) sigue
    fuera: es de personas. Lo malo de cada instante lo sigue quitando el armado tramo a tramo."""
    if not isinstance(de, dict) or de.get("ia") != "12B" or de.get("quien") not in DETALLE_SIN_PERSONA:
        return False
    if de.get("sirve") is not True or de.get("mala") or de.get("veredicto") not in ("buena", "recortar"):
        return False
    cs = [c for c in de.get("cuadros") or () if isinstance(c, (list, tuple)) and len(c) > 1]
    return len(cs) >= 4 and all(c[1] == "bien" for c in cs)


PARTE_MALA_TOMA = 0.5      # si en la revision cuadro por cuadro no sirve esta parte de la toma, fuera la toma entera
PARTE_MALA_LARGA = 0.8     # en las tomas largas (mas de TOMA_CORTA_S) solo si casi toda es mala: lo bueno de una
TOMA_CORTA_S = 30.0        # ceremonia de 7 min se usa aunque la mitad sea de espaldas (el armado usa solo los tramos buenos)
PARTE_IA_MAX = 0.6         # la IA no deja fuera mas de esta parte de los archivos (si no, solo los peores)
TRAMO_BUENO_S = 4.0        # (30-nov) una toma con un tramo bueno seguido de esto no se descarta entera


def _tramo_bueno_s(ia, dron, vision_ia, dur=0.0):
    """(30-nov) Segundos del tramo mas largo de la toma en que la IA no vio nada malo (instantes seguidos buenos)."""
    inst = sorted((x for x in (ia or {}).get("instantes") or [] if len(x) >= 3), key=lambda x: float(x[0]))
    if len(inst) < 2:
        return 0.0
    if dur and float(dur) > 0 and _mejora(1866):
        return _tramo_bueno_armado(inst, dron, vision_ia, float(dur))
    paso = min((float(b[0]) - float(a[0]) for a, b in zip(inst, inst[1:]) if float(b[0]) > float(a[0])), default=3.0)
    mejor, ini = 0.0, None
    for x in inst + [None]:
        malo = x is None or vision_ia.cuadro_malo(x, dron)
        if not malo and ini is None:
            ini = float(x[0])
        elif malo and ini is not None:
            fin = float(x[0]) if x is not None else float(inst[-1][0]) + paso
            mejor = max(mejor, fin - ini)
            ini = None
    return mejor


def _tramo_bueno_armado(inst, dron, vision_ia, dur):
    """(15-dic, VISTO en la boda 27-nov: «VIDEO HORIZONTAL 005», la novia de espaldas acercándose al vestido colgado, de
    7,6 s, fuera ENTERA —«no se ve ninguna cara en el 50 %»— con un solo cuadro malo a los 1,5 s y el detalle de la 12B
    diciendo «recortar, usar de 2,4 s al final»: el tramo bueno se contaba desde el cuadro bueno (4,5 s) hasta el
    siguiente paso (7,5 s), 3 s, y no llegaba a TRAMO_BUENO_S) el tramo bueno se mide como lo corta el armado
    (build_trailers.Planificador.vista): cada cuadro malo quita medio paso a cada lado —y el que la IA no miró pegado a
    uno malo también— y lo demás, hasta el final REAL de la toma, se usa. inst: los instantes ya ordenados."""
    ts = [float(x[0]) for x in inst]
    difs = sorted(b - a for a, b in zip(ts, ts[1:]))
    paso = difs[len(difs) // 2] if difs else 3.0          # la mediana, como el armado (_mediana)
    malos_t = [float(x[0]) for x in inst if vision_ia.cuadro_malo(x, dron)]
    fuera = []
    for x in inst:
        t = float(x[0])
        sin_mirar = x[2] is None and any(abs(t - m) <= paso * 1.1 for m in malos_t)
        if vision_ia.cuadro_malo(x, dron) or sin_mirar:
            fuera.append((max(0.0, t - paso / 2.0), min(dur, t + paso / 2.0)))
    mejor, desde = 0.0, 0.0
    for a, b in sorted(fuera) + [(dur, dur)]:
        mejor = max(mejor, a - desde)
        desde = max(desde, b)
    return mejor


class _Detalle:
    """(2-dic) La cuenta de las IAs del detalle (Florence-2, Qwen3, X-CLIP) en UNA sola: «La IA mira el detalle de cada
    toma: N archivos» al empezar, «  IA detalle k/N  ARCHIVO: lo que vio» por cada uno (a lo sumo cada AVISO_S, y el
    ultimo siempre) y «La IA miró el detalle de k archivos en X s» al final. Lo leen progreso.py (pista «detalle», paso
    «IA y oído») y trailer_xv._evento_trabajo (la escena de la IA con esa toma)."""
    AVISO_S = 0.8

    def __init__(self, log):
        self.log, self.total, self.n, self.t0, self.ultimo = log, 0, 0, 0.0, 0.0

    def empezar(self, total):
        import time
        self.total, self.t0 = int(total or 0), time.time()
        if self.total:
            self.log("La IA mira el detalle de cada toma: %d archivos (lo que se ve en cada foto y lo que pasa en cada "
                     "video)" % self.total)

    def uno(self, ruta, texto="", fin_lote=False):
        import time
        if not self.total:
            return
        self.n += 1
        if self.n > self.total:                  # se calculó de menos: la cuenta crece, nunca pasa del 100 %
            self.total = self.n
        ahora = time.time()
        if ahora - self.ultimo >= self.AVISO_S or self.n == self.total or fin_lote:
            self.ultimo = ahora
            self.log("  IA detalle %d/%d  %s: %s" % (self.n, self.total, os.path.basename(str(ruta)),
                                                     " ".join(str(texto or "").split())[:120]))

    def terminar(self):
        import time
        if self.total:
            self.log("La IA miró el detalle de %d archivos en %.0f s." % (self.n, time.time() - self.t0))


def _apuntar_giro(d, ruta):
    """(23-dic, mejora 2776) Una toma que el archivo marca girada: antes de que una IA la mire se comprueba si viene de cabeza o
    de lado, y todas la ven derecha (orientacion.filtro)."""
    try:
        if d and d.get("tipo") == "video" and int(float(d.get("rotacion") or 0)) % 360 and not d.get("error"):
            import orientacion
            orientacion.apuntar(ruta, d.get("rotacion"), d.get("dur"))
    except (TypeError, ValueError):
        pass


def _vista_al_reves(it):
    """(2776) La toma se endereza en el video, pero la IA la miró SIN enderezar (un análisis de antes): su «no sirve» no cuenta."""
    try:
        g = int(it.get("girar") or 0)
        return bool(g) and int((it.get("ia") or {}).get("giro") or 0) != g
    except (TypeError, ValueError):
        return False


def _anotar_vista(d, ia, vision_ia):
    """Deja en la toma lo que vio la IA (describir): ia False = no contestó (no gasta intento). Devuelve lo anotado."""
    if ia is False:
        pass                    # (1.8.0) Ollama no contesto: no gasta un intento (antes 2 caidas = «sin datos»)
    elif not ia and (d.get("ia") or {}).get("intentos", 0) >= 1:
        # (17-nov) una toma que la IA no logra describir (respuesta rota) se reintentaba en CADA armado: al
        # segundo fallo queda como «vista, sin datos» (sirve, momento por reloj) y ya no se repite
        ia = dict({"modelo": vision_ia.modelo(), "momento": "OTRO", "escena": "", "etiquetas": [],
                   "equipo": False, "belleza": None, "util": True}, **(d.get("ia") or {}))
        ia.update(v=vision_ia.VERSION, sin_datos=True)       # lo que ya se sabia de una version anterior, queda
    elif not ia:
        d["ia"] = dict(d.get("ia") or {}, intentos=(d.get("ia") or {}).get("intentos", 0) + 1)
    if ia:
        viejo = d.get("ia") or {}                # lo revisado cuadro por cuadro no se pierde al volver a ver la toma
        if viejo.get("instantes") is not None:
            ia["instantes"], ia["instantes_v"] = viejo["instantes"], viejo.get("instantes_v", 0)
            # (4-dic, revisión) lo revisado solo por la ligera: Gemma lo repasa. (22-dic) y con quién se miró: sin eso
            # parecía de otra IA y la toma entera se volvía a revisar cuadro por cuadro
            for k in ("instantes_por", "instantes_con", "instantes_dicho", "medidas_v", "segunda"):
                if viejo.get(k) and k not in ia:
                    ia[k] = viejo[k]
        d["ia"] = ia
        _incrustar(d)
    return ia


IA_LLEGA = threading.Event()  # (4-dic) la IA grande ya trabaja: motor.calentar_ia deja de mantenerla cargada


class _VistaTemprana:
    """(4-dic, la persona: «aprovecha la cpu y gpu»; MEDIDO en el análisis desde cero: medir los videos es trabajo del
    DECODIFICADOR de la tarjeta —99 %— con el cálculo de la tarjeta parado, y Gemma, ya cargada por motor.calentar_ia,
    esperaba a que se midiera el último video para empezar su primera vista —93 s para 134 tomas—) La primera vista de
    cada toma (vision_ia.describir: momento, escena, etiquetas) empieza EN CUANTO esa toma queda medida, mientras se
    miden las demás. Sus cuadros salen con el procesador (el decodificador está ocupado). Solo con Gemma ya en la
    tarjeta y fuera del modo liviano; si no, nada cambia: _ver_con_ia hace todo después, como antes. Las mismas
    preguntas y los mismos cuadros: el resultado es el mismo. _ver_con_ia solo mira lo que falte."""

    def __init__(self, cache, lista, log):
        import queue
        self.cache, self.log, self.hechos = cache, log, 0
        self.fotos_no = sum(1 for t, _ in lista if t == "foto") > MAX_FOTOS_IA
        self.cola = queue.Queue()
        self.hilo = threading.Thread(target=self._correr, daemon=True, name="vista_temprana")
        self.hilo.start()

    def poner(self, tipo, ruta):
        self.cola.put((tipo, ruta))

    def esperar(self):
        self.cola.put(None)
        if self.hilo.is_alive():
            self.hilo.join()

    def _sirve(self, vision_ia):
        import rendimiento
        if os.environ.get("TRAILER_VISTA_TEMPRANA") == "0" or rendimiento.liviano():
            return False
        if vision_ia.modo_vista() == "ligera":
            return False
        # (5-dic, MEDIDO: no corría nunca) mientras motor.calentar_ia arranca Gemma, modelo() contesta None durante
        # 60 s (lo acaba de probar otro hilo): se espera a que termine de arrancar, como mucho 2 min
        if not vision_ia.gemma_cinecaptions():       # (5-dic) sin Gemma en el equipo no hay nada que esperar: antes,
            return False                             # hasta 2 min parado (casi toda Mac y tarjetas de 10-12 GB)
        import time
        hasta = time.time() + 120
        while vision_ia.modelo() is None and time.time() < hasta and not rutas.PARAR.is_set():
            time.sleep(1.0)
        if vision_ia.modelo() != vision_ia.MODELO_GEMMA:
            return False
        return vision_ia.en_gpu()

    def _correr(self):
        import time
        import queue
        try:
            import vision_ia
            sirve = self._sirve(vision_ia)
        except Exception:
            sirve = False
        if not sirve:                           # lo de siempre: _ver_con_ia mira todo después
            while self.cola.get() is not None:
                pass
            return
        IA_LLEGA.set()
        t0 = time.time()

        def una(tipo, ruta, d):
            if rutas.PARAR.is_set() or not os.path.exists(ruta):
                return
            try:                                # sus cuadros, con el procesador
                ia = vision_ia.describir(tipo, ruta, d.get("dur", 0.0), self.log, sin_tarjeta=True)
            except Exception:
                return
            if not ia:                          # (revisión) lo que falle lo vuelve a intentar _ver_con_ia, como antes
                return
            _anotar_vista(d, ia, vision_ia)
            self.hechos += 1
        with ThreadPoolExecutor(vision_ia.a_la_vez() + 2, thread_name_prefix="vista_temprana") as ex:
            futuros = []
            while True:
                try:
                    par = self.cola.get(timeout=1.0)
                except queue.Empty:
                    if rutas.PARAR.is_set():
                        break
                    continue
                if par is None or rutas.PARAR.is_set():
                    break
                tipo, ruta = par
                if tipo == "foto" and self.fotos_no:
                    continue
                try:
                    d = self.cache.get(_clave(ruta))
                except OSError:
                    continue
                if not d or d.get("error") or (d.get("ia") or {}).get("v", 0) >= vision_ia.VERSION:
                    continue
                _apuntar_giro(d, ruta)
                futuros.append(ex.submit(una, tipo, ruta, d))
            for f in futuros:
                try:
                    f.result()
                except Exception:
                    pass
        if self.hechos:
            self.log("La IA local vio %d tomas mientras se medían los videos (%.0f s)." % (self.hechos, time.time() - t0))


def _de_nuevo_con_la_grande(cache, lista, log, vision_ia):
    """(8-dic noche, la persona: «analiza todo de nuevo… solo usa las IAs grandes más inteligentes») PEDIDO A MANO
    (TRAILER_IA_GRANDE_DE_NUEVO=1: lo analizado no se vuelve a analizar solo, «por ley»): lo que la IA chica vio de este
    evento —cada toma y su revisión cuadro por cuadro— se le pregunta otra vez a la GRANDE (Gemma 4 12B), si es ella
    la que está encendida. Lo viejo queda hasta que la grande contesta."""
    if os.environ.get("TRAILER_IA_GRANDE_DE_NUEVO", "").strip() != "1" or vision_ia.modo_vista() == "ligera":
        return 0
    if not vision_ia.modelo(log) or not vision_ia.grande():
        return 0
    tomas = cuadros = 0
    for _, r in lista:
        d = cache.get(_clave(r))
        ia = (d or {}).get("ia")
        if not ia or d.get("error"):
            continue
        if ia.get("v", 0) and ia.get("modelo") != vision_ia.NOMBRE_GRANDE:
            ia["v"] = 0
            tomas += 1
        if ia.get("instantes_v", 0) and ia.get("instantes_con") != vision_ia.NOMBRE_GRANDE:
            ia["instantes_v"] = 0
            ia.pop("segunda", None)              # la segunda mirada era de la grande sobre lo que tiró la chica
            cuadros += 1
    if tomas or cuadros:
        log("Pedido: la IA grande (Gemma 4 12B) vuelve a ver %d tomas y la revisión cuadro por cuadro de %d (antes las "
            "vio la chica)." % (tomas, cuadros))
    return tomas + cuadros


def _fotos_para_la_ia(cache, lista, faltan):
    """(21-dic, mejora 2402) De las fotos que la IA aún no miró (`faltan`), las representantes de su tramo
    (derivados.fotos_para_ia sobre TODAS las fotos del evento, para que el reparto no dependa de cuáles faltan). []
    si algo falla: queda como antes, sin fotos."""
    try:
        import derivados
        fotos = []
        for t, r in lista:
            d = cache.get(_clave(r)) if t == "foto" else None
            if d and not d.get("error"):
                fotos.append(dict(d, ruta=r))
        rep = {os.path.normcase(g["rep"]["ruta"]) for g in derivados.fotos_para_ia(fotos)}
        return [p for p in faltan if os.path.normcase(p[1]) in rep]
    except Exception:
        return []


def _ver_con_ia(cache, lista, log):
    """(1.5.7) Lo que VE la IA local en cada toma (vision_ia, Qwen3-VL en Ollama): momento, escena, etiquetas y si sirve.
    Una vez por archivo (queda en el cache, «ia»). Sin IA local no hace nada."""
    IA_LLEGA.set()
    try:
        import vision_ia
    except Exception:
        return
    # (25-dic, VISTO por un revisor: tras un evento «Otro», la boda siguiente se miraba con las preguntas de «Otro» si se soltaba antes de
    # elegir el tipo, y al elegir «Boda» ya no se le preguntaba nada: 0 tomas con novios) lo mirado como «Otro» no dice nada de una
    # fiesta: se mira otra vez, una sola. Lo mirado como fiesta no se toca
    import otro
    if not otro.activo():
        pend = [cache[_clave(r)] for _t, r in lista if otro.es(((cache.get(_clave(r)) or {}).get("ia") or {}).get("tema"))]
        # (solo si la IA puede contestar ahora: si no, la toma se quedaría también sin lo útil —piso, techo, «no sirve»—)
        if pend and vision_ia.modo_vista() != "ligera" and vision_ia.modelo(log) and vision_ia.en_gpu():
            for d in pend:
                d["ia"] = {}
    _de_nuevo_con_la_grande(cache, lista, log, vision_ia)
    falta = [(t, r) for t, r in lista if _clave(r) in cache and not cache[_clave(r)].get("error")
             and (cache[_clave(r)].get("ia") or {}).get("v", 0) < vision_ia.VERSION]
    fotos_rep = []
    if sum(1 for t, _ in lista if t == "foto") > MAX_FOTOS_IA:
        if _mejora(2402):
            fotos_rep = _fotos_para_la_ia(cache, lista, [p for p in falta if p[0] == "foto"])
        falta = [p for p in falta if p[0] != "foto"]
    pocas_fotos = sum(1 for t, _ in lista if t == "foto") <= MAX_FOTOS_IA       # (16-nov) las fotos tambien
    largos = [(t, r) for t, r in lista if (t != "foto" or pocas_fotos) and _clave(r) in cache
              and not cache[_clave(r)].get("error")
              and (t == "foto" or cache[_clave(r)].get("dur", 0) >= vision_ia.INSTANTES_DESDE_S)
              and (cache[_clave(r)].get("ia") or {}).get("instantes_v", 0) < vision_ia.INSTANTES_V]
    # (21-dic, mejora 2402; MEDIDO en la boda 19-dic: 486 fotos y la IA grande solo había mirado 7) con más fotos que
    # MAX_FOTOS_IA la IA mira UNA foto por tramo de fotos seguidas (derivados.fotos_para_ia: 60 como mucho) y las demás
    # toman el momento de la vista más cercana en la hora (_por_lo_visto). Solo cuando la IA igual se va a encender
    # por los videos: en un evento YA analizado no se enciende solo por las fotos («lo analizado no se vuelve a
    # analizar»). SIN PROBAR con la IA de verdad (21-dic): TRAILER_MEJORA_2402=0 lo deja como antes.
    if fotos_rep and (falta or largos):
        falta = falta + fotos_rep
    # (8-dic noche, VISTO 22:11: rearmar un evento YA analizado —nada que mirar— encendía igual el servidor de la IA
    # grande: hasta 30 s de arranque y 2,4 GB de memoria para no preguntarle nada) solo se enciende si hay algo que ver
    hay_que_ver = bool(falta or largos) or any(
        (cache.get(_clave(r)) or {}).get("ia", {}) and (
            (cache[_clave(r)].get("ia") or {}).get("por") == "vista ligera"
            or (cache[_clave(r)].get("ia") or {}).get("instantes_por") == "ligera") for _, r in lista)
    grande = vision_ia.modelo(log) if hay_que_ver and vision_ia.modo_vista() != "ligera" else None
    ligera = False
    try:                                         # (30-nov) la vista ligera (CLIP + caras aprendida de la IA grande)
        import vista_ligera
        ligera = vision_ia.modo_vista() != "grande" and vista_ligera.disponible()
    except Exception:
        pass
    # (30-nov, revision) liviano con un modelo de Ollama que no cabe en la tarjeta: no revisaba ni la grande ni la
    # ligera. (3-dic, «optimízalo al máximo») Y en CUALQUIER equipo: si la IA grande no cabe en la tarjeta (DaVinci la
    # ocupa) iría en el procesador 5-10 veces más lenta y trabando todo; mira la ligera y lo de la grande queda para
    # cuando la tarjeta esté libre (su primera vista se hace la próxima vez)
    if (falta or largos) and grande and ligera and not vision_ia.en_gpu():
        log("La IA grande no cabe en la tarjeta (%s): mira la vista ligera; la grande, la próxima vez." %
            vision_ia.quien_ocupa())
        grande = None
    if grande:
        # (30-nov, revision) lo que antes vio SOLO la vista ligera (sin IA grande) se vuelve a mirar ahora con la grande:
        # su revision cuadro por cuadro y el momento que puso
        vistos = {r for _, r in largos}
        for t, r in lista:
            d = cache.get(_clave(r))
            if not d or d.get("error"):
                continue
            ia = d.get("ia") or {}
            if ia.get("por") == "vista ligera":
                for k in ("momento", "por", "p_momento"):
                    ia.pop(k, None)
            if ia.get("instantes_por") == "ligera" and r not in vistos and (t != "foto" or pocas_fotos):
                largos.append((t, r))
                vistos.add(r)
    if not (falta or largos) or not (grande or ligera):
        return
    if not grande:
        # (30-nov) SIN la IA grande (modo liviano, tarjeta chica): antes no se revisaba NADA cuadro por cuadro (ni techo,
        # ni de cabeza, ni sin caras). Ahora lo hace la vista ligera; la primera vista (escena, momento) queda para cuando
        # haya IA grande (ia sin «v»), y el momento sale de lo aprendido (_momento_ligero, despues de la IA de las tomas)
        for _, r in largos:
            d = cache[_clave(r)]
            d["ia"] = dict(d.get("ia") or {}, modelo=(d.get("ia") or {}).get("modelo") or "vista ligera")
        return _instantes_con_ia(cache, largos, log, vision_ia, ligera_sola=True)
    if not falta:
        return _instantes_con_ia(cache, largos, log, vision_ia)
    import time
    vision_ia.en_gpu()                           # (17-nov) si el modelo quedo cargado en el procesador, lo recarga en la GPU
    log("Viendo cada toma con la IA local (%s): %d archivos..." % (vision_ia.nombre_modelo(vision_ia.modelo()), len(falta)))
    t0 = dicho = time.time()

    # (2-dic, VISTO en el preanálisis de la boda 21-nov: «FileNotFoundError … gT1abNBuBwaP7R9DQUPhvA.mp4» tumbaba TODO
    # el análisis) la clave de cada archivo se saca ANTES (el archivo puede moverse o borrarse mientras la IA mira las
    # demás); si ya no está, esa toma se salta (como si la IA no contestara: se mira la próxima vez)
    claves = {r: _clave(r) for _t, r in falta}

    def una(par):
        rutas.revisar_parada()                    # (1.6.0) «Cancelar»
        d = cache[claves[par[1]]]
        if not os.path.exists(par[1]):
            return d, False
        try:
            return d, vision_ia.describir(par[0], par[1], d.get("dur", 0.0), log)
        except OSError:
            return d, False
    # en paralelo (la persona: «que use el máximo rendimiento»): mientras la GPU mira unas tomas, las siguientes ya
    # sacan sus cuadros con ffmpeg (los 3 de cada una a la vez)
    with ThreadPoolExecutor(vision_ia.a_la_vez() + 2) as ex:
        for n, (d, ia) in enumerate(ex.map(una, falta), 1):
            ia = _anotar_vista(d, ia, vision_ia)
            _punto_de_guardado(cache)
            if n % 10 == 0 or n == len(falta) or time.time() - dicho >= AVISAR_CADA_S:
                dicho = time.time()
                log("  IA %d/%d  %s: %s" % (n, len(falta), d["nombre"], _dicho((ia or {}).get("escena", "?"))))
    # (29-dic, mejora 3290, VISTO: «vio 28 tomas en 16 s» sin haber visto ninguna) se dicen las que contestó
    vio = sum(1 for _t, r in falta if (cache[claves[r]].get("ia") or {}).get("v", 0) >= vision_ia.VERSION)
    log("La IA local vio %d tomas en %.0f s%s." % (vio, time.time() - t0, "" if vio >= len(falta) else
                                                 " (%d sin respuesta)" % (len(falta) - vio)))
    largos = [(t, r) for t, r in largos if (cache[_clave(r)].get("ia") or {}).get("instantes_v", 0) < vision_ia.INSTANTES_V
              or (cache[_clave(r)].get("ia") or {}).get("instantes_por") == "ligera"]
    _instantes_con_ia(cache, largos, log, vision_ia)


MIRADAS_MAX = 20                 # (1.6.0) fotos que la IA revisa por la mirada (las candidatas a la final y la intro)
# (1.9.28) y con gestos.py, que es rapido y no usa la GPU. (1-dic, «aplica todo») antes 150 candidatas: en el
# XV 21-nov quedaban 193 fotos sin revisar (y en las 150, 18 con los ojos cerrados). Ahora TODAS las fotos: las
# candidatas primero y luego el resto (sin cara, gestos.py no hace nada). MEDIDO: 193 mas en 19 s, una sola vez, y 8 mas
# con los ojos cerrados (26). El modo liviano lo deja en 150 (rendimiento.aplicar)
MIRADAS_MP_MAX = 2000


def _miradas_con_ia(cache, lista, log, hilos=3):
    """(1.6.0) «Foto final sin ojos cerrados»: la IA local mira las mejores candidatas a la imagen final y a la intro
    (nitidas, bien expuestas, con los novios o la festejada) y anota si alguien sale con los ojos cerrados, si sonrie y
    si mira a la camara (cache «mirada»). build_trailers deja fuera las de ojos cerrados. Sin IA local o con la GPU
    ocupada (DaVinci abierto) no hace nada: se hace la proxima vez."""
    try:
        import vision_ia
    except Exception:
        return
    fotos = [(cache[_clave(r)], r) for t, r in lista if t == "foto" and _clave(r) in cache
             and not cache[_clave(r)].get("error")]
    cand = [(d, r) for d, r in fotos if d.get("nitidez") is not None and d.get("quemado", 0.0) < 0.08
            and 0.22 <= d.get("brillo", 0.5) <= 0.62 and (d.get("ia") or {}).get("util") is not False]
    gente = [(d, r) for d, r in cand if set((d.get("ia") or {}).get("etiquetas") or []) & {"novia", "novio", "festejada"}]
    cand = sorted(gente or cand, key=lambda p: -p[0]["nitidez"])
    # (1.9.28) con gestos.py (CPU, 0,4 s por foto) se revisan muchas mas y sin la IA grande. MEDIDO en 20 fotos
    # de la boda 14-nov: coincide con la IA grande en 48 de 60 respuestas y en la FOTO 254 vio bien unos ojos cerrados
    # que la IA grande dio por abiertos
    try:
        import gestos
        con_mp = gestos.disponible()
    except Exception:
        con_mp = False
    if con_mp:
        # las candidatas primero (las de siempre), luego las demas fotos (las caras no viven en el cache: sin cara,
        # gestos.mirada_foto devuelve «no_se_ve» enseguida)
        vistos = {id(d) for d, _ in cand}
        resto = sorted(((d, r) for d, r in fotos if id(d) not in vistos), key=lambda p: -(p[0].get("nitidez") or 0))
        # (5-dic) y las leidas con la regla vieja (gestos.GESTOS_V) o que «fallaron»: en el programa instalado
        # faltaba una libreria y TODAS quedaban como «no se ve» para siempre
        gv = getattr(gestos, "GESTOS_V", 1)
        falta = [(d, r) for d, r in (cand + resto)[:MIRADAS_MP_MAX]
                 if (d.get("mirada") or {}).get("fuente") != gestos.FUENTE or (d["mirada"].get("g") or 1) < gv]
        if falta:
            import time
            t0 = time.time()

            def una_mp(par):
                rutas.revisar_parada()
                return par[0], gestos.mirada_foto(par[1])
            cerrados = fallos = borrosas = 0
            leidas = []
            with ThreadPoolExecutor(hilos) as ex:
                for d, m in ex.map(una_mp, falta):
                    leidas.append((d, m))
                    fallos += m is None
            if fallos > 8 and fallos * 2 > len(leidas):
                # (5-dic) casi ninguna se pudo leer: no es la foto, son las redes. No se guarda nada (se reintenta) y
                # se dice por que, en vez de dejar todas las fotos como «no se ve»
                log("Aviso: no se pudieron leer los ojos de %d de %d fotos (%s): quedan sin revisar."
                    % (fallos, len(leidas), getattr(gestos, "ULTIMO_ERROR", "") or "las redes no respondieron"))
                return
            for d, m in leidas:
                # (1-dic) si gestos.py no pudo con la foto tambien se guarda: antes quedaba sin «mirada» y se
                # volvia a intentar en cada armado (la sesion principal midio 16 s de gestos por armado)
                m = m or {"v": getattr(gestos, "MIRADA_V", 1), "g": gv, "ojos": "no_se_ve", "sonrie": False,
                          "mira": False, "fuente": gestos.FUENTE, "fallo": True}
                d["mirada"] = m
                cerrados += ojos_cerrados(d)                 # (14-dic) solo la cara grande: los del fondo no
                borrosas += bool(m.get("borrosa")) and cara_manda(d, m)
            log("Ojos, sonrisa y mirada en %d fotos (%.0f s): %d con los ojos cerrados y %d con la cara fuera "
                "de foco no entran al video." % (len(falta), time.time() - t0, cerrados, borrosas))
        return
    cand = cand[:MIRADAS_MAX]
    falta = [(d, r) for d, r in cand if (d.get("mirada") or {}).get("v", 0) < vision_ia.MIRADA_V]
    if not falta or not vision_ia.modelo(log):
        return
    if not vision_ia.en_gpu():
        log("La GPU está ocupada (DaVinci abierto): la mirada de las fotos se revisa la próxima vez.")
        return
    import time
    t0 = time.time()

    def una(par):
        rutas.revisar_parada()                    # «Cancelar»
        return par[0], vision_ia.mirada(par[1], log)
    cerrados = 0
    with ThreadPoolExecutor(vision_ia.PARALELO) as ex:
        for d, m in ex.map(una, falta):
            if m:
                d["mirada"] = m
                cerrados += m.get("ojos") == "cerrados"
    log("La IA local miró los ojos en %d fotos candidatas (%.0f s): %d con los ojos cerrados quedan fuera de la imagen "
        "final y la intro." % (len(falta), time.time() - t0, cerrados))


def _caras(cache, lista, log):
    """(18-nov, la persona: «si no lo analizara DaVinci fuera más rápido, o sea con otra IA») Las personas de cada
    foto y video con la IA propia (caras.py: YuNet + SFace, todos los nucleos) en un hilo, mientras la IA local mira y
    el oido escucha. En la XV del 8-nov: 448 archivos en 222 s (DaVinci, unos 20 min con un nucleo) y la misma
    festejada. Sin los modelos no hace nada y las reconoce DaVinci como antes. Devuelve {"hilo", "items", "personas"}."""
    try:
        import caras
        if not caras.disponible() or os.environ.get("TRAILER_CARAS") == "0":
            return None
    except Exception:
        return None
    items = [dict(cache[_clave(r)], ruta=r, tipo=t) for t, r in lista
             if _clave(r) in cache and not cache[_clave(r)].get("error")]
    if not items:
        return None
    res = {"items": items, "personas": None}

    def correr():
        try:
            res["personas"] = caras.reconocer(items, log)
        except rutas.Detenido:
            return
        except Exception as ex:
            log("Aviso: la IA propia no pudo reconocer a las personas (%s): las reconocerá DaVinci." % ex)
            return
        # (4-dic, revisión con agentes) se guardan EN CUANTO se reconocen (~12 s), no al final del análisis: la revisión
        # cuadro por cuadro de Gemma, que empieza después, ya las usa (build_trailers._enfoque_evento) y no se salta
        # cuadros que luego había que repasar con Gemma recargada (_repasar_saltados)
        if res["personas"] is not None:
            try:
                caras.guardar_personas(items, res["personas"])
                res["guardadas"] = True
            except Exception:
                pass
    res["hilo"] = threading.Thread(target=correr, daemon=True, name="caras")
    res["hilo"].start()
    return res


def _oir(cache, lista, log):
    """(1.5.9) El oido (oido.py, earshot; desde el 4-dic en la tarjeta si hay NVIDIA y 2 GB libres) escucha cada toma
    en un hilo mientras la IA local la mira: aplausos, vitores, risas, discursos, musica. Queda en el cache («oido»). Sin earshot no hace nada."""
    try:
        import oido
    except Exception:
        return None
    tomas = [cache[_clave(r)] for t, r in lista if t != "foto" and _clave(r) in cache and oido.falta(cache[_clave(r)])]
    if not tomas or not oido.python_earshot():
        return None
    hilo = threading.Thread(target=oido.escuchar, args=(tomas, log), daemon=True, name="oido")
    hilo.start()
    return hilo


def _ia_tomas(cache, lista, log):
    """(30-nov) Belleza (CLIP + LAION), momentos clave por texto y emocion en las caras (HSEmotion) de cada toma y
    foto, en un hilo (ia_tomas.py). Queda en el cache («ia_tomas»). Sin los modelos no hace nada."""
    try:
        import ia_tomas
        if not ia_tomas.disponible():
            return None
    except Exception:
        return None
    pares = [(cache[_clave(r)], dict(cache[_clave(r)], ruta=r, tipo=t)) for t, r in lista
             if _clave(r) in cache and ia_tomas.falta(cache[_clave(r)])]
    if not pares:
        return None

    def correr():
        try:
            ia_tomas.analizar([c for _, c in pares], log)
            for d, c in pares:
                if c.get("ia_tomas"):
                    d["ia_tomas"] = c["ia_tomas"]
        except rutas.Detenido:
            pass
        except Exception as ex:
            log("Aviso: la IA de las tomas no pudo mirar (%s): el armado sigue sin ella." % ex)
        finally:
            ia_tomas.soltar()                       # (30-nov) se apaga solo si la vista ligera ya no lo usa
    ia_tomas.usar()
    hilo = threading.Thread(target=correr, daemon=True, name="ia_tomas")
    hilo.start()
    return hilo


def _quienes_son(cache, items, log):
    """(26-dic, mejora 3097) Las tomas cuya frase nombra a los novios sin que nada lo sostenga, otra vez a la IA grande
    (quien_es). Una vez por toma. Con la persona esperando el armado, no: queda para la próxima vez que suelte la carpeta."""
    import florence
    if florence.SIN_TRADUCIR.get("si") or not items:       # (motor.armar lo enciende en todas sus pasadas)
        return 0
    import quien_es

    def guardar(it):
        d = cache.get(_clave(it["ruta"]))
        if d is not None:
            d["ia"] = dict(d.get("ia") or {}, quien_es=it["ia"]["quien_es"])
            _incrustar(d)
    n = quien_es.revisar(items, guardar, log)
    if n:
        _punto_de_guardado(cache, True)
    return n


def _despues_del_detalle(cache, lista, log):
    """(15-dic, del ayudante de IAs: mejoras 1541 y 1551) Tras el detalle de la 12B, ia_tomas.despues_del_detalle pone al
    día momentos clave y festejada con la huella guardada (sin volver a mirar), y se copia de vuelta como en _ia_tomas:
    así valen ya en el PRIMER armado y no en el siguiente. Devuelve cuántas tomas quedaron al día."""
    if not (_mejora(1541) or _mejora(1551)):
        return 0
    try:
        import ia_tomas
        if not ia_tomas.disponible():
            return 0
    except Exception:
        return 0
    pares = []
    for t, r in lista:
        try:
            d = cache.get(_clave(r))
        except OSError:
            continue
        if d and d.get("ia_tomas"):
            pares.append((d, dict(d, ruta=r, tipo=t)))
    if not pares:
        return 0
    n = ia_tomas.despues_del_detalle([c for _, c in pares], log) or 0
    for d, c in pares:
        if c.get("ia_tomas") is not d.get("ia_tomas"):
            d["ia_tomas"] = c["ia_tomas"]
    if n:
        log("  %d toma%s al día con lo que vio la IA grande (momentos clave y festejada)." % (n, "" if n == 1 else "s"))
    return n


def _miradas_aparte(cache, lista, log):
    """(4-dic, la persona: «aprovecha la cpu y gpu»; MEDIDO: los ojos con MediaPipe —procesador, 3 hilos, 13 s en 120
    fotos y hasta 60 s en una boda— esperaban a que Gemma terminara, con el procesador al 25 % mientras Gemma revisaba)
    Los ojos, la sonrisa y la mirada de las fotos en un hilo A LA VEZ que Gemma, con más núcleos (rendimiento.a_la_vez).
    Solo si entran TODAS las fotos (MIRADAS_MP_MAX): entonces el orden de las candidatas —que usa lo que ve Gemma— no
    cambia nada y el resultado es el mismo. Si no (o sin MediaPipe), None: se hace después de Gemma, como antes."""
    try:
        import gestos
        import rendimiento
        if not gestos.disponible() or sum(1 for t, _ in lista if t == "foto") > MIRADAS_MP_MAX:
            return None
        # (5-dic, VISTO: con caras —14 hilos—, el oído y esto a la vez el procesador iba al 100 % y Windows se trababa)
        # pocos hilos: va en segundo plano mientras Gemma revisa, no hay prisa
        hilos = rendimiento.a_la_vez(3, 4, 0.3)
    except Exception:
        return None

    def correr():
        try:
            _miradas_con_ia(cache, lista, log, hilos)
        except rutas.Detenido:
            pass
        except Exception as ex:
            log("Aviso: no se pudo revisar la mirada de las fotos (%s)" % ex)
    hilo = threading.Thread(target=correr, daemon=True, name="miradas")
    hilo.start()
    return hilo


def _tomas_tras_gemma(cache, lista, a_la_vez):
    """(20-dic, mejora 2378) ¿La IA de las tomas espera a que Gemma termine? Solo si las dos no caben a la vez en la
    tarjeta (menos de TARJETA_DETALLE_GB), la IA grande va a mirar algo (primera vista o cuadro a cuadro: lo mismo que
    decide `_ver_con_ia`) y hay tomas por mirar. Con todo ya analizado, modo liviano o tarjeta grande: como antes."""
    if a_la_vez:
        return False
    try:
        import mejoras
        import vision_ia
        if not mejoras.activa(2378) or vision_ia.modo_vista() == "ligera" or not vision_ia.memoria_video():
            return False
        import ia_tomas
        if not ia_tomas.disponible() or not any(
                _clave(r) in cache and ia_tomas.falta(cache[_clave(r)]) for _t, r in lista):
            return False
        pocas_fotos = sum(1 for t, _ in lista if t == "foto") <= MAX_FOTOS_IA
        for t, r in lista:
            d = cache.get(_clave(r))
            if not d or d.get("error"):
                continue
            ia = d.get("ia") or {}
            if ia.get("v", 0) < vision_ia.VERSION and (t != "foto" or pocas_fotos):
                return True
            if (t != "foto" or pocas_fotos) and (t == "foto" or d.get("dur", 0) >= vision_ia.INSTANTES_DESDE_S) \
                    and ia.get("instantes_v", 0) < vision_ia.INSTANTES_V:
                return True
    except Exception:
        pass
    return False


def _soltar_gemma_si_llena(cache, lista, log, fotos_f=(), videos_a=(), tomas=False):
    """(4-dic, MEDIDO en la RTX 5070 Ti de 16 GB: Florence-2 se cargaba con Gemma aún en la tarjeta —hasta 15,8 de 16,3
    GB; con 8 preguntas juntas Gemma reserva 1,2 GB más—) Antes de Florence-2 y X-CLIP en una tarjeta chica, Gemma
    se suelta si la memoria de video va llena y ya no hay cuadros que repasar con ella (las personas ya están guardadas).
    Si algo la pide después (el armado), se carga en ese momento.
    (17-dic, MEDIDO por proceso en un análisis aislado: antes del detalle la tarjeta iba al 78 % —Gemma 12B 9,6 GB— y no
    se soltaba; luego el motor subía a 7,9 GB con las IA grandes —~5 sin ellas— y Windows le sacaba a Gemma 3,3 GB a la
    memoria normal) también se suelta si lo que va a cargar el detalle (ia_tomas.vram_detalle_gb) no entra debajo de
    vision_ia.TARJETA_LLENA, siempre que haya detalle que mirar."""
    try:
        import vision_ia
        m = vision_ia.memoria_video()
        if not m or not m[1]:
            return
        falta = 0.0
        try:
            import florence
            import acciones
            import ia_tomas
            if tomas or (florence.disponible() and any(florence.falta(d) for d, _r in fotos_f)) or \
                    (acciones.disponible() and any(acciones.falta(d) for d, _r in videos_a)):
                falta = ia_tomas.vram_detalle_gb()
        except Exception:
            falta = 0.0
        if not falta and _mejora(2594):           # (22-dic) nada que mirar (rearmar lo ya analizado): no se le quita la
            return                                # tarjeta a la IA grande, que el juez del plan la pide enseguida
        if m[0] / m[1] <= 0.85 and (m[0] + falta) / m[1] <= vision_ia.TARJETA_LLENA:
            return
        if _saltados_por_mirar(cache, lista, vision_ia):
            return
        try:                                      # (22-dic, mejora 2594) que el giro de las tomas no la encienda otra vez
            import orientacion
            orientacion.terminar()
        except Exception:
            pass
        vision_ia.soltar_gpu()
        log("Memoria de video libre para Florence-2 y X-CLIP: la IA grande se descarga (%.1f de %.1f GB)." % (m[0], m[1]))
    except Exception:
        pass


TARJETA_DETALLE_GB = 20.0     # (4-dic) desde cuánta memoria de video Florence-2 y X-CLIP van a la vez que Gemma


def _detalle_a_la_vez():
    """(4-dic, MEDIDO en la RTX 5070 Ti de 16 GB: con Florence-2 y X-CLIP a la vez que Gemma la tarjeta se desbordaba
    —Gemma 11 GB, el motor de CLIP con Florence ~4, la grabación de NVIDIA 2,5— y Gemma dejó de contestar a los 170 s)
    ¿Van a la vez? Solo con una tarjeta de TARJETA_DETALLE_GB o más; si no, después de Gemma, como antes."""
    try:
        import vision_ia
        m = vision_ia.memoria_video()
        return bool(m) and m[1] >= TARJETA_DETALLE_GB
    except Exception:
        return False


def _detalle_aparte(fotos_f, videos_a, log, detalle, antes=None):
    """(4-dic, la persona: «saca el máximo rendimiento y rapidez»; MEDIDO en el análisis desde cero: Florence-2 49 s y
    X-CLIP 57 s esperaban a que Gemma terminara de mirar cuadro a cuadro —el camino más largo— aunque no usan nada de
    ella) Lo que se ve en cada foto (Florence-2) y lo que pasa en cada video (X-CLIP), en un hilo A LA VEZ que Gemma:
    los dos corren en el motor de CLIP (ia_tomas), así que empiezan cuando la IA de las tomas (`antes`) lo suelta.
    La traducción con Qwen3 sigue después de Gemma. Devuelve el hilo, o None si no hay nada que mirar."""
    try:
        import florence
        import acciones
        hay = (florence.disponible() and any(florence.falta(d) for d, _r in fotos_f)) or \
              (acciones.disponible() and any(acciones.falta(d) for d, _r in videos_a))
    except Exception:
        return None
    if not hay:
        return None

    def correr():
        try:
            if antes is not None:
                antes.join()
            try:                                # (1-dic) que se ve en cada foto (Florence-2): una vez, queda en el cache
                florence.describir(fotos_f, log, avisar=detalle.uno)
            except rutas.Detenido:
                return
            except Exception as ex:
                log("Aviso: Florence-2 no pudo describir las fotos (%s)." % ex)
            try:                                # (1-dic) que pasa en cada tramo de los videos (X-CLIP): una vez
                acciones.analizar(videos_a, log, avisar=detalle.uno)
            except rutas.Detenido:
                return
            except Exception as ex:
                log("Aviso: X-CLIP no pudo mirar las acciones de los videos (%s)." % ex)
        finally:
            ia_tomas.soltar()
    import ia_tomas
    ia_tomas.usar()                             # el motor de CLIP sigue cargado al terminar la IA de las tomas
    hilo = threading.Thread(target=correr, daemon=True, name="detalle_ia")
    hilo.start()
    return hilo


AVISAR_CADA_S = 6.0           # (23-nov) las cuentas largas (IA, revision) dicen por donde van al menos cada tanto
MEDIDAS_V = 5                 # (23-nov) version de las medidas que deciden que cuadros NO se le preguntan a la IA (4, 8-dic: lo bonito con los novios ya no cae por enfoque: la IA mira sus cuadros)


def _repasar_saltados(cache, lista, log):
    """(23-nov) Con las personas YA reconocidas (las medidas las usan: build_trailers._enfoque_evento): la IA mira los
    cuadros que se salto y que ya no quedan fuera. Va despues de guardar las personas; lo ya contestado no se repite."""
    import vision_ia
    pend = _saltados_por_mirar(cache, lista, vision_ia)
    if pend and vision_ia.modelo(log):
        _instantes_con_ia(cache, pend, log, vision_ia, repaso=True)
        _punto_de_guardado(cache, True)


NOCHE_V = 1                   # (30-dic, mejora 3303) versión del repaso de lo que se quedó sin mirar por la regla vieja del enfoque


def _falta_la_noche(d):
    """(30-dic, mejora 3303; VISTO en la boda 62: el primer baile, el vals, la entrada y el callejón con humo, enfocados y sin que
    la IA los mirara nunca) La regla que deja en manos de la IA el enfoque dudoso (2775) es del 24-dic y MEDIDAS_V siguió en 5, la
    del 11: lo analizado antes tenía su marca de «ya repasado» y nadie volvió: 113 cuadros de 21 tomas. Se miran UNA vez y solo en
    la sala de espera (la persona: «lo ya analizado no se vuelve a analizar»); con marca propia, para que nada diga «falta analizar»."""
    return (d.get("ia") or {}).get("noche_v", 0) < NOCHE_V and _sala_de_noche()


def _sala_de_noche():
    import florence
    return _mejora(3303) and not florence.SIN_TRADUCIR.get("si")             # (motor.armar lo enciende en todas sus pasadas)


def _borrosa_por_la_nota(d):
    """(30-dic, mejora 3303) ¿La IA dijo «borrosa» en la mitad de la toma, o más, con la nota vieja, la que ya llevaba escrito
    «desenfocada»? VISTO en la boda 62: 20 tomas con los 12 cuadros «borrosos» (el primer baile, la entrada, el altar, el ramo) y,
    cuadro por cuadro, sin nota, un 7, un 8 o un 9. Se vuelve a mirar entera UNA vez, también solo en la sala de espera."""
    det = (d.get("ia") or {}).get("detalle") or {}
    cs = [c for c in det.get("cuadros") or () if isinstance(c, (list, tuple)) and len(c) == 2]
    return bool(cs) and det.get("ia") == "12B" and det.get("noche_v", 0) < NOCHE_V and \
        2 * sum(1 for c in cs if c[1] == "borrosa") >= len(cs) and _sala_de_noche()


TOMA_MINIMA_S = 0.5


_mejora = rutas.mejora


def _pagina(que, *a):
    """(22-dic, mejoras 2610-2616) Lo medido, para las escenas de la página de trabajo (interfaz/datos_analisis.py). Sin
    una ventana que lo pida (TRAILER_PAGINA), nada; nunca frena ni hace caer el análisis."""
    if os.environ.get("TRAILER_PAGINA") == "1":
        try:
            import datos_analisis
            getattr(datos_analisis, que)(*a)
        except Exception:
            pass


def _mejora_a_prueba(n):
    """Como _mejora, pero APAGADA mientras no esté registrada en mejoras.py ni se encienda con TRAILER_MEJORA_<n>=1:
    para las que empeoraron la medida y quedan solo para probar (15-dic: 1814)."""
    try:
        import mejoras
        if os.environ.get("TRAILER_MEJORA_%d" % n) in ("0", "1") or n in mejoras.TABLA:
            return mejoras.activa(n)
    except Exception:
        pass
    return False


def _marcar_lenta(d, detalle):
    """(16-dic, mejora 2313) La toma que la 12B acaba de mirar de principio a fin queda pendiente de la revisión de lo
    que puede ir en cámara lenta (revision_lenta): solo el material NUEVO pasa por ella, no lo analizado antes."""
    if not isinstance(detalle, dict) or detalle.get("ia") != "12B" or not _mejora(2313):
        return
    try:
        import revision_lenta
        revision_lenta.marcar(d)
    except Exception:
        pass


def _lentos_con_ia(cache, lista, log):
    """(16-dic, mejora 2313) Lo que puede ir en cámara lenta, cada medio segundo con la 12B (revision_lenta): algo
    borroso que cruza delante, de espaldas o borroso. Solo las tomas marcadas por _marcar_lenta; sin la 12B, quedan
    pendientes."""
    if not _mejora(2313):
        return 0
    if _mejora(2553) and _mejora(2525) and os.environ.get("TRAILER_JUEZ_CUADROS") != "0":
        # (22-dic, mejora 2553; MEDIDO en la XV del 19-dic, 81 min: 8.279 cuadros, 60 min de los 90 del análisis) lo mira
        # el juez de cuadros al hacer el plan, solo en los planos que van en lento y en el final (juez_plan.OjoLento)
        return 0
    import revision_lenta
    pend = [cache[_clave(r)] for t, r in lista if t != "foto" and _clave(r) in cache
            and revision_lenta.pendiente(cache[_clave(r)])]
    if not pend:
        return 0
    n = revision_lenta.revisar(pend, log, al_toma=lambda d: _punto_de_guardado(cache))
    _punto_de_guardado(cache, True)
    return n


def _detalle_con_ia(cache, lista, log):
    """(8-dic tarde) La IA local mira cada toma de video de principio a fin (vision_ia.detalle: 2 cuadros del arranque,
    2 del medio y 2 del final): qué pasa exactamente, quién sale, si es toma principal (A-roll) o de apoyo (B-roll), el
    plano, qué hace la cámara, cómo está cada cuadro y si la toma entera sirve. Queda en ia["detalle"]; se pregunta UNA
    vez por toma (DETALLE_V). Primero con la IA GRANDE (Gemma 4 12B: MEDIDO en la boda del 27-nov, acierta la toma
    borrosa entre invitados y la sin sujeto, que la E4B daba por buenas; 7 s por toma); si no está o no cabe en la
    tarjeta, con la E4B. En modo liviano no hace nada: el papel sale de las reglas (papel) y los cortes, de las medidas."""
    import vision_ia
    if vision_ia.modo_vista() == "ligera":
        return 0
    try:
        import rendimiento
        if rendimiento.liviano():
            return 0
    except Exception:
        pass
    pend = [(cache[_clave(r)], r) for t, r in lista if t != "foto" and _clave(r) in cache
            and not cache[_clave(r)].get("error") and float(cache[_clave(r)].get("dur") or 0) >= 1.0
            and (cache[_clave(r)].get("ia") or {}).get("v", 0) >= vision_ia.VERSION
            and ((cache[_clave(r)]["ia"].get("detalle") or {}).get("v", 0) < vision_ia.DETALLE_V
                 or _borrosa_por_la_nota(cache[_clave(r)]))]
    # (8-dic noche, las «100 mejoras», 2 y 8: APAGADAS de fábrica —la persona pidió que la IA grande mire cada toma—;
    # se encienden con TRAILER_MEJORA_2=1 / TRAILER_MEJORA_8=1 o en DATOS/mejoras.json) lo que las medidas ya dan por
    # malo entero, y las tomas cortas y firmes que la primera vista ya dio por útiles, no pasan por el detalle
    try:
        import mejoras
        if mejoras.activa(2):
            antes_n = len(pend)
            pend = [(d, r) for d, r in pend if not d.get("descartar")]
            if antes_n != len(pend):
                log("  %d tomas que las medidas ya dan por malas no pasan por la IA grande (mejora 2)." % (antes_n - len(pend)))
        if mejoras.activa(8):
            antes_n = len(pend)
            pend = [(d, r) for d, r in pend
                    if not (float(d.get("dur") or 0) < 6.0 and max(d.get("temblor") or [1.0]) < 0.25
                            and (d.get("ia") or {}).get("util") and not d.get("descartar"))]
            if antes_n != len(pend):
                log("  %d tomas cortas y firmes ya vistas no pasan por el detalle (mejora 8)." % (antes_n - len(pend)))
    except Exception:
        pass
    if not pend:
        return 0
    # (mejora 11) primero las tomas que el video seguro va a querer (las que las medidas no descartan y las más
    # bonitas): si el análisis se corta, lo que falta por mirar es lo de relleno. No cambia el total.
    try:
        pend.sort(key=lambda x: (bool(x[0].get("descartar")), -float((x[0].get("ia") or {}).get("belleza") or 0)))
    except Exception:
        pass
    import time
    from concurrent.futures import ThreadPoolExecutor
    tipo = "xv"
    try:
        import motor
        tipo = motor.leer_estado().get("tipo_evento", "xv")
    except Exception:
        pass
    try:                                         # (22-dic, mejora 2523) con la tarjeta ocupada, la IA grande espera
        vision_ia.esperar_tarjeta(log)
    except rutas.Detenido:
        raise
    except Exception:
        pass
    t0 = time.time()
    log("La IA ve de principio a fin %d tomas: qué pasa exactamente, quién sale, si es toma principal o de apoyo "
        "(B-roll) y cómo están el arranque, el medio y el final…" % len(pend))
    vistas = [0]

    def avance(k, x):                            # desde los hilos que preguntan: lo visto se guarda sobre la marcha
        if isinstance(x, dict):
            x["noche_v"] = NOCHE_V                  # (mejora 3303) preguntada sin que la nota diga «desenfocada»
            pend[k][0]["ia"]["detalle"] = x
            _marcar_lenta(pend[k][0], x)
        vistas[0] += 1
        # (8-dic, la persona: «pule las animaciones del armado ahora que ya sabes cómo va a ser… el análisis más
        # complejo») lo que la IA vio de ESTA toma, para la página de armado (trailer_xv._evento_trabajo, Trabajo.qml):
        # «  IA fin k/N  ARCHIVO: qué pasa | {cuadros, de dónde a dónde sirve, emoción, veredicto, plano, cámara, fase}»
        if isinstance(x, dict):
            try:
                d_k = pend[k][0]
                log("  IA fin %d/%d  %s: %s | %s" % (
                    vistas[0], len(pend), os.path.basename(str(pend[k][1])),
                    _dicho(x.get("que_pasa") or "").replace(" | ", ", ")[:160],
                    json.dumps({"c": [[round(float(t_), 1), str(e_)] for t_, e_ in (x.get("cuadros") or [])][:14],
                                "d": round(float(d_k.get("dur") or 0.0), 1), "a": x.get("ini_s"), "b": x.get("fin_s"),
                                "e": x.get("emocion"), "v": x.get("veredicto"), "p": x.get("plano"),
                                "k": x.get("camara"), "f": x.get("fase")}, ensure_ascii=False)))
            except Exception:
                pass
        elif vistas[0] % 20 == 0:
            log("  IA fin %d/%d" % (vistas[0], len(pend)))
        _punto_de_guardado(cache)
    notas = {}                                   # lo que las medidas ven mal entre cuadro y cuadro, para la IA
    try:
        notas = _receta()[0].notas_tecnicas(
            [d for d in cache.values() if d.get("tipo") != "foto" and not d.get("error")], tipo)
    except Exception:
        notas = {}
    oyen = {}                                    # lo que se oye en cada toma (Whisper, escenas_ia): contexto para la IA
    try:
        import escenas_ia
        voces = escenas_ia.leer_cache() or {}
        for d, r in pend:
            v = voces.get(_clave(r)) or {}
            trozos = sorted(((float(x.get("ini") or 0), float(x.get("fin") or 0), str(x.get("texto") or "").strip(),
                              str(x.get("tipo") or "").lower())
                             for x in (v.get("pasajes") or []) + (v.get("cortos") or []) if x.get("texto")),
                            key=lambda x: x[0])
            if trozos:
                oyen[r] = " ".join("de %d a %d s%s: «%s»" % (a, b, " (%s)" % t if t else "", tx[:140])
                                   for a, b, tx, t in trozos[:4])
    except Exception:
        oyen = {}
    try:
        import motor as _motor
        momentos = _motor.MOMENTO_NOMBRE
    except Exception:
        momentos = {}

    vecinas = {}                                 # (mejora 28) qué eran la toma de antes y la de después, por la hora
    try:
        en_orden = sorted(((cache[_clave(r)], r) for t, r in lista if t != "foto" and _clave(r) in cache
                           and not cache[_clave(r)].get("error")),
                          key=lambda x: (str(x[0].get("hora") or ""), os.path.basename(str(x[1]))))

        def escena_de(i):
            return str((en_orden[i][0].get("ia") or {}).get("escena") or "") if 0 <= i < len(en_orden) else ""
        for k, (_d, r_k) in enumerate(en_orden):
            vecinas[r_k] = (escena_de(k - 1), escena_de(k + 1))
    except Exception:
        vecinas = {}

    def pedido(d, r):
        try:
            cambios = vision_ia.cambios_de(d)    # (mejora 9) las vistas distintas de la toma, por sus huellas
        except Exception:
            cambios = None
        return (r, d.get("dur", 0.0), notas.get(r, ""), oyen.get(r, ""),
                str(momentos.get(d.get("momento"), d.get("momento") or "")).lower(),
                vecinas.get(r, ("", ""))[0], vecinas.get(r, ("", ""))[1], cambios)
    res = None
    try:
        res = vision_ia.detalles([pedido(d, r) for d, r in pend], log, tipo, al_toma=avance)
    except rutas.Detenido:
        raise
    except Exception:
        res = None
    con = "Gemma 4 12B"
    if res is None:                              # sin la grande: la E4B, toma por toma
        if not vision_ia.modelo(log) or not vision_ia.en_gpu():
            return 0
        con = "Gemma 4 E4B"

        def una(k):
            rutas.revisar_parada()
            p = pedido(*pend[k])
            x = vision_ia.detalle(p[0], p[1], log, tipo, nota=p[2], oye=p[3], momento=p[4], antes=p[5],
                                  despues=p[6], cambios=p[7])
            avance(k, x)
            return x
        with ThreadPoolExecutor(max_workers=max(1, min(8, vision_ia.a_la_vez()))) as pozo:
            res = list(pozo.map(una, range(len(pend))))
    hechas = fallos = apoyo = puntas = malas = 0
    for (d, r), x in zip(pend, res):
        if isinstance(x, dict):
            d["ia"]["detalle"] = x
            _marcar_lenta(d, x)
            hechas += 1
            apoyo += x.get("papel") == "B"
            puntas += (x.get("inicio") is False) + (x.get("final") is False)
            malas += bool(x.get("mala"))
        else:
            fallos += 1
    _punto_de_guardado(cache, True)
    log("De principio a fin (%s): %d tomas vistas en %.0f s (%d de apoyo —B-roll—, %d arranques o finales que no "
        "sirven, %d malas enteras%s)." % (con, hechas, time.time() - t0, apoyo, puntas, malas,
                                          "; %d sin respuesta: la próxima vez" % fallos if fallos else ""))
    if getattr(vision_ia, "SEGUNDAS", [0])[0]:   # (mejora 27)
        log("  La IA dudó en %d tomas y las miró otra vez con otros cuadros: %d quedaron claras."
            % tuple(vision_ia.SEGUNDAS))
    return hechas


def _repasar_con_grande(cache, lista, log):
    """(7-dic, VISTO en la boda 28-nov, preanálisis de las 11:41) Con la tarjeta llena (la E4B, CLIP, las caras, el oído
    y la grabación de NVIDIA: 14,8 de 15,9 GB) la E4B iba lenta, el vigilante la reinició a las 11:47 y no pudo volver
    («solo 9,4 GB de video libres»: pide GRANDE_LIBRE_GB). Lo que esperaba cayó «para la próxima vez» (99 de 99 cuadros
    de IMG_2149.MOV) y lo que se revisó después lo juzgó SOLO la vista ligera: 256 cuadros, 0 momentos clave. A las 11:56,
    con las demás IAs ya terminadas, la E4B cargó sin problema (60 cuadros, 14 momentos clave), pero esas tomas ya no se
    repasaban hasta el armado siguiente. Ahora, al final del análisis, si la IA grande está, mira otra vez las tomas de
    video que vio solo la ligera (ia["instantes_por"] = "ligera", vision_ia.Instantes) o que se quedaron sin revisar
    porque no contestó. En modo liviano (o TRAILER_VISTA=ligera) no hace nada: ahí la ligera es la que manda."""
    import vision_ia
    if vision_ia.modo_vista() == "ligera":
        return
    try:
        import rendimiento
        if rendimiento.liviano():
            return
    except Exception:
        pass
    pend = [(t, r) for t, r in lista if t != "foto" and _clave(r) in cache and not cache[_clave(r)].get("error")
            and cache[_clave(r)].get("dur", 0) >= vision_ia.INSTANTES_DESDE_S
            and (cache[_clave(r)].get("ia") or {}).get("v", 0) >= vision_ia.VERSION
            and (cache[_clave(r)]["ia"].get("instantes_por") == "ligera"
                 or cache[_clave(r)]["ia"].get("instantes_v", 0) < vision_ia.INSTANTES_V)]
    if not pend or not vision_ia.modelo(log) or not vision_ia.en_gpu():
        return
    log("La IA grande repasa %d tomas que vio solo la vista ligera o que se quedaron sin revisar (%.0f min de video)."
        % (len(pend), sum(cache[_clave(r)].get("dur", 0.0) for _, r in pend) / 60.0))
    _instantes_con_ia(cache, pend, log, vision_ia, repaso=True)
    _punto_de_guardado(cache, True)


def _sin_mirar(cache, lista, vision_ia):
    """Los videos que la IA grande tenía que mirar y no miró: ni la primera vista ni la revisión cuadro por cuadro."""
    out = []
    for t, r in lista:
        try:
            d = cache.get(_clave(r)) if t != "foto" else None
        except OSError:
            d = None
        if not d or d.get("error"):
            continue
        ia = d.get("ia") or {}
        if ia.get("v", 0) < vision_ia.VERSION or (d.get("dur", 0) >= vision_ia.INSTANTES_DESDE_S
                                                  and ia.get("instantes_v", 0) < vision_ia.INSTANTES_V):
            out.append((t, r))
    return out


def _lo_que_quedo(cache, lista, log):
    """(29-dic, mejora 3290; VISTO en la boda 72: la IA grande se cayó un momento, 28 tomas quedaron sin ver y 105 sin revisar cuadro por
    cuadro, y el análisis se dio por completo: todo eso se volvía a analizar al armar) antes de acabar, con las demás IAs ya fuera de la
    tarjeta, se enciende otra vez y mira lo que falte: a lo sumo dos vueltas."""
    if not _mejora(3290):
        return
    import vision_ia
    if vision_ia.modo_vista() == "ligera":
        return
    for _vuelta in (1, 2):
        faltan = _sin_mirar(cache, lista, vision_ia)
        if not faltan or not vision_ia.que_vuelva(log):
            break
        log("La IA grande no pudo mirar antes %d tomas: las mira ahora, para que el análisis quede completo." % len(faltan))
        _ver_con_ia(cache, lista, log)
    quedan = len(_sin_mirar(cache, lista, vision_ia))
    if quedan and (vision_ia.solo_grande() or vision_ia.mediana()):
        log("Aviso: %d tomas quedaron sin que la IA grande las mire (la tarjeta no se liberó): las mirará al armar." % quedan)


def _saltados_por_mirar(cache, lista, vision_ia):
    """(23-nov, boda de JUTIAPA) Las tomas con cuadros que la IA se salto «por las medidas» (desenfocado, movido...) y
    que con las medidas de HOY ya no quedan fuera: 513 de 1.104 cuadros eran de la GoPro, que se media contra el
    enfoque de otra camara (build_trailers._enfoque_evento) y nunca llegaron a la IA. Se mira una vez por toma (queda
    «medidas_v»); las que siguen fuera no se tocan."""
    def saltado(x):
        return len(x) > 3 and x[2] is None and x[3] == vision_ia.SIN_MIRAR
    cand = [(t, r) for t, r in lista if t != "foto" and _clave(r) in cache and not cache[_clave(r)].get("error")
            and (cache[_clave(r)].get("ia") or {}).get("instantes_v", 0) >= vision_ia.INSTANTES_V
            and (cache[_clave(r)]["ia"].get("medidas_v", 0) < MEDIDAS_V or _falta_la_noche(cache[_clave(r)]))
            and any(saltado(x) for x in cache[_clave(r)]["ia"].get("instantes") or [])]
    if not cand:
        return []
    mod, tipo = _receta()
    fuera, _ = mod.tramos_fuera([d for d in cache.values() if d.get("tipo") != "foto" and not d.get("error")], tipo)
    out = []
    for t, r in cand:
        d = cache[_clave(r)]
        dur, inst = d.get("dur", 0.0), d["ia"]["instantes"]
        ts = sorted(x[0] for x in inst)
        margen = (sorted(b - a for a, b in zip(ts, ts[1:]))[(len(ts) - 1) // 2] if len(ts) > 1 else 3.0) / 2.0
        if any(saltado(x) and not any(a <= max(0.0, x[0] - margen) and min(dur, x[0] + margen) <= b
                                      for a, b in fuera.get(r) or ()) for x in inst):
            out.append((t, r))
        else:
            d["ia"]["medidas_v"] = MEDIDAS_V
            if _falta_la_noche(d):
                d["ia"]["noche_v"] = NOCHE_V
    return out


def _momento_ligero(cache, lista, log):
    """(30-nov) Las tomas que la IA grande NO vio (modo liviano) toman el momento (MAQUILLAJE/IGLESIA/FIESTA) de la vista
    ligera: el promedio de sus huellas CLIP con la cabeza aprendida de la IA grande, solo si esta segura (umbral 0,7;
    medido 88 % con p >= 0,6). Queda en ia["momento"] con ia["por"] = "vista ligera" y SIN «v»: con IA grande, se
    vuelve a mirar."""
    import vista_ligera
    import ia_tomas
    faltan = [(t, r) for t, r in lista if _clave(r) in cache and not cache[_clave(r)].get("error")
              and not (cache[_clave(r)].get("ia") or {}).get("v")
              and (cache[_clave(r)].get("ia") or {}).get("momento") is None]
    try:
        import vision_ia
        if vision_ia.solo_grande():             # (8-dic noche) con la grande en el equipo, ni el momento lo pone la ligera
            return
    except Exception:
        pass
    if not faltan or not vista_ligera.disponible() or any(
            (cache[_clave(r)].get("ia") or {}).get("v") for _, r in lista if _clave(r) in cache):
        return                                  # si la IA grande vio este evento, manda ella (y la hora)
    hu = ia_tomas.leer_huellas()
    n = 0
    for t, r in faltan:
        h = hu.get(ia_tomas._clave(r))
        if not h:
            continue
        m, p = vista_ligera.momento(h[1])
        if m:
            d = cache[_clave(r)]
            d["ia"] = dict(d.get("ia") or {}, momento=m, por="vista ligera", p_momento=round(p, 2))
            n += 1
    if n:
        log("Vista ligera: el momento de %d de %d archivos (los que la IA grande no vio) por lo aprendido de ella." % (
            n, len(faltan)))


# (22-dic, mejora 2599) UNO DE CADA DOS CUADROS en las tomas largas. MEDIDO con lo ya contestado en cinco eventos (4.400
# cuadros): cuando el cuadro de antes y el de después dicen lo mismo, el de en medio también en 91 de 100; y mirando a ojo
# 48 de los que no, en 41 la imagen era la misma y la IA solo había cambiado de opinión (alguien que baila y se da la
# vuelta). De las 9 veces que se «perdía» un beso o unos anillos, ninguno era de verdad. De punta a punta (cortes, tomas
# malas y capítulos de tres eventos) da lo mismo que mirándolos todos y se ahorra 1 de cada 4-5 preguntas a la IA grande,
# que es lo que más tarda del análisis. NO SIRVIÓ: saltarse los cuadros casi idénticos al anterior (en mano no hay: 6-9 %)
SALTEO_DESDE_S = 60.0       # en las más cortas se miran todos: son pocos y deciden si la toma entera vale
SALTEO_CORTOS = frozenset(("beso", "anillos", "pastel", "brindis", "lagrimas"))     # duran segundos: el de en medio se mira
SALTEO_LARGOS = frozenset(("votos", "primer_baile", "entrada"))     # los dos vecinos tienen que decir lo mismo


def _instantes_salteados(vision_ia, ruta, dur, log, fuera, limite, dron, previos, al_cuadro):
    """(mejora 2599) Lo mismo que vision_ia.instantes en dos vueltas: primero un cuadro sí y uno no; después, de los de en
    medio, solo los que tienen vecinos que no dicen lo mismo. Los demás quedan con lo que dijo el de antes."""
    paso, tiempos = vision_ia._tiempos(dur)
    m = paso / 2.0

    def medido(t):                                # ya fuera por las medidas: se queda sin mirar, como siempre
        return any(a <= max(0.0, t - m) and min(dur, t + m) <= b for a, b in fuera or ())
    medio = [t for t in tiempos[1:-1:2] if not medido(t)]
    r = vision_ia.instantes(ruta, dur, log, list(fuera or ()) + [(t - m - 0.01, t + m + 0.01) for t in medio], None, dron,
                            previos, al_cuadro)
    if not r or len(r) != len(tiempos):
        return r
    copiados = 0
    for k in range(1, len(r) - 1, 2):
        a, x, b = r[k - 1], r[k], r[k + 1]
        if x[2] is not None or a[2] is None or b[2] is None or medido(tiempos[k]):
            continue
        de_a, de_b = set(a[1]), set(b[1])
        if a[2:4] == b[2:4] and not (de_a | de_b) & SALTEO_CORTOS and de_a & SALTEO_LARGOS == de_b & SALTEO_LARGOS:
            r[k] = [x[0], list(a[1]), a[2], a[3]]
            copiados += 1
    fin = vision_ia.instantes(ruta, dur, log, fuera, limite, dron, [x for x in r if x[2] is not None])
    if fin is not None:
        fin.copiados = copiados                   # (los cuenta el registro: _instantes_en_pozo)
        fin.dicho = dict(getattr(r, "dicho", None) or {}, **(getattr(fin, "dicho", None) or {}))
        if getattr(r, "por", None) and not getattr(fin, "por", None):
            fin.por = r.por                       # la primera vuelta la contestó la vista ligera (se cayó la grande)
    return fin


def _instantes_con_ia(cache, largos, log, vision_ia, repaso=False, ligera_sola=False):
    """(1.5.7) La IA mira cada toma cuadro por cuadro (uno cada 3 s): hacia donde apunta la camara, si esta de cabeza,
    si se ve la cara de la gente (la regla de la persona) y en que segundo esta cada momento clave."""
    largos = [(t, r) for t, r in largos if cache[_clave(r)].get("ia")]
    if not largos:
        return
    if not ligera_sola and not vision_ia.en_gpu():  # con DaVinci llenando la GPU iria 5-10 veces mas lento: despues
        # (29-dic, mejora 3290) quién la ocupa de verdad: decía «DaVinci abierto» sin DaVinci
        quien = vision_ia.quien_ocupa() if vision_ia.modelo() else "la IA grande no contesta"
        log("La GPU está ocupada (%s): la revisión cuadro por cuadro de %d tomas espera a que la tarjeta esté libre." % (quien, len(largos)))
        return
    import time
    t0 = time.time()
    total = sum(cache[_clave(r)].get("dur", 0.0) for _, r in largos)
    # (18-nov) lo que las medidas ya dejan fuera (desenfocado, quemado, movido, a oscuras) no se le pregunta a la IA
    fuera, accidentales = {}, set()
    try:
        mod, tipo = _receta()
        fuera, accidentales = mod.tramos_fuera(
            [d for d in cache.values() if d.get("tipo") != "foto" and not d.get("error")], tipo)
    except Exception as ex:
        log("Aviso: no se pudieron calcular los tramos ya descartados (%s): la IA revisa todos los cuadros." % ex)
    ya = sum(min(cache[_clave(r)].get("dur", 0.0), sum(b - max(a, 0.0) for a, b in fuera.get(r) or []))
             for t, r in largos if t != "foto")
    log("La IA local revisa cada toma cuadro por cuadro (uno cada %.0f s, %.0f min de video%s): hacia dónde apunta, "
        "si se ven las caras..." % (vision_ia.INSTANTES_CADA_S, total / 60.0,
                                    "; %.0f min ya quedan fuera por desenfocados, quemados o movidos y no se revisan"
                                    % (ya / 60.0) if ya >= 30 else ""))
    vision_ia.aviso_memoria(log)                  # (18-nov) memoria de video llena = 4 veces mas lento: que se sepa

    # (23-nov, la persona: «que no se quede parado»; MEDIDO: la cuenta iba por TOMA y en orden, con las largas primero:
    # 409 s sin decir nada en la boda de JUTIAPA, 258 s la noche anterior) La cuenta va por CUADRO resuelto, que avanza
    # parejo (~1 por segundo), y se dice al menos cada AVISAR_CADA_S
    import threading
    n_cuadros = sum(1 if t == "foto" else vision_ia.cuantos_instantes(cache[_clave(r)].get("dur", 0.0)) for t, r in largos)
    hechos, dicho, candado = [0], [t0], threading.Lock()

    def cuadro():
        with candado:
            hechos[0] += 1
            if time.time() - dicho[0] < AVISAR_CADA_S or hechos[0] >= n_cuadros:
                return
            dicho[0], van = time.time(), hechos[0]
        log("  IA revisión %d/%d  cuadros" % (van, n_cuadros))

    def una(par):
        rutas.revisar_parada()                    # (1.6.0) «Cancelar»
        d = cache[_clave(par[1])]
        if par[0] == "foto":                    # la foto entera es un solo cuadro (la misma regla de la cara)
            try:
                return d, vision_ia.revisar_foto(par[1], log)
            finally:
                cuadro()
        # el limite de «la toma entera fuera» (_organizar): si los cuadros saltados pueden cambiarlo, se miran tambien
        limite = None if par[1] in accidentales else (
            PARTE_MALA_TOMA if d.get("dur", 0.0) <= TOMA_CORTA_S else PARTE_MALA_LARGA)
        previos = d["ia"].get("instantes") if d["ia"].get("instantes_v", 0) >= vision_ia.INSTANTES_V else None
        if not ligera_sola and d["ia"].get("instantes_por") == "ligera":
            previos = None                        # (30-nov) lo de la vista ligera no vale como «ya visto» por la grande
        if d.get("dur", 0.0) >= SALTEO_DESDE_S and not (repaso or ligera_sola or previos) and _mejora(2599):
            return d, _instantes_salteados(vision_ia, par[1], d.get("dur", 0.0), log, fuera.get(par[1]), limite,
                                           par[0] == "dron", previos, cuadro)
        return d, vision_ia.instantes(par[1], d.get("dur", 0.0), log, fuera.get(par[1]), limite, par[0] == "dron",
                                      previos, cuadro)
    # las largas primero: asi no queda una sola al final mientras las demas ya terminaron
    largos = sorted(largos, key=lambda p: -cache[_clave(p[1])].get("dur", 0.0))
    usa_clip = False
    try:                                          # (30-nov, revision) el motor CLIP es de la IA de las tomas Y de la
        import ia_tomas                           # vista ligera: no se apaga mientras alguna lo use
        ia_tomas.usar()
        usa_clip = True
    except Exception:
        pass
    try:
        _instantes_en_pozo(cache, largos, una, log, vision_ia, repaso, ligera_sola, n_cuadros, t0)
    finally:
        if usa_clip:
            ia_tomas.soltar()


def _segunda_mirada(cache, lista, log):
    """(6-dic) Los cuadros que la E4B tiro por dudosos (gente sin cabeza, estorbo, sin cara, tapado) se le preguntan otra
    vez a Gemma 4 12B, si esta (vision_ia.segunda_mirada: medido y por que, ahi). Lo que la 12B ya contesto de un cuadro
    no se vuelve a preguntar mientras el cuadro siga igual («segunda»: {"v", "t": {segundo: motivo de la 12B}}).
    (8-dic noche) Lo que ya vio la grande de primera mano (instantes_con) no lleva segunda mirada: es la misma IA."""
    import vision_ia
    pedidos = []
    for t, r in lista:
        d = cache.get(_clave(r))
        if t != "video" or not d or d.get("error"):        # (al dron no se le piden caras; las fotos, aparte)
            continue
        ia = d.get("ia") or {}
        if ia.get("instantes_con") == vision_ia.NOMBRE_GRANDE:
            continue
        seg = ia.get("segunda") or {}
        hecho = (seg.get("t") or {}) if seg.get("v") == vision_ia.SEGUNDA_V else {}
        for k, x in enumerate(ia.get("instantes") or []):
            if len(x) > 3 and x[2] is False and x[3] in vision_ia.SEGUNDA_MOTIVOS and hecho.get("%.1f" % x[0]) != x[3]:
                pedidos.append((d, k, r, x[0]))
    if not pedidos or not vision_ia.gemma_12b():
        return
    import time
    t0 = time.time()
    log("Segunda mirada: %d cuadros dudosos (gente sin cabeza, estorbo, sin cara) los vuelve a ver Gemma 4 12B..."
        % len(pedidos))
    van, dicho, candado = [0], [t0], __import__("threading").Lock()

    def cuadro():
        with candado:
            van[0] += 1
            if time.time() - dicho[0] < 15 or van[0] == len(pedidos):
                return
            dicho[0] = time.time()
        log("  Segunda mirada %d/%d  cuadros" % (van[0], len(pedidos)))
    res = vision_ia.segunda_mirada([(r, t) for _d, _k, r, t in pedidos], log, cuadro)
    if res is None:
        return
    sirven, claves, tocados = 0, {}, {}
    for (d, k, r, t), v in zip(pedidos, res):
        if v is None:
            continue
        et, motivo = v
        x = d["ia"]["instantes"][k]
        d["ia"]["instantes"][k] = [x[0], et, not motivo, motivo]
        seg = d["ia"].get("segunda")
        if not seg or seg.get("v") != vision_ia.SEGUNDA_V:
            seg = d["ia"]["segunda"] = {"v": vision_ia.SEGUNDA_V, "t": {}}
        seg["t"]["%.1f" % x[0]] = motivo
        tocados[id(d)] = d
        if not motivo:
            sirven += 1
            for e in et:
                claves[e] = claves.get(e, 0) + 1
    for d in tocados.values():
        _incrustar(d)
    _punto_de_guardado(cache)
    log("Segunda mirada (Gemma 4 12B) en %.0f s: de %d cuadros dudosos sirven %d%s; %d sin contestar." % (
        time.time() - t0, len(pedidos), sirven,
        " (" + ", ".join("%s %d" % kv for kv in sorted(claves.items(), key=lambda kv: -kv[1])) + ")" if claves else "",
        sum(1 for v in res if v is None)))


def _segun_acaban(ex, hace, lista):
    """Lo que devuelve cada uno, en cuanto acaba. (31-dic, VISTO en la boda 82) en el orden de la lista, con las largas primero, las cortas ya vistas
    esperaban dos minutos a la más larga: la página no tenía nada que enseñar, y al cancelar se perdían."""
    from concurrent.futures import as_completed
    van = [ex.submit(hace, x) for x in lista]
    try:
        for f in as_completed(van):
            yield f.result()
    finally:                                      # («Cancelar» o un fallo: las que no han empezado, no empiezan)
        for f in van:
            f.cancel()


def _instantes_en_pozo(cache, largos, una, log, vision_ia, repaso, ligera_sola, n_cuadros, t0):
    import time
    copiados = 0
    with ThreadPoolExecutor(max(vision_ia.TOMAS_A_LA_VEZ, vision_ia.a_la_vez() * 2)) as ex:
        for d, inst in _segun_acaban(ex, una, largos):
            if inst is not None:
                copiados += getattr(inst, "copiados", 0)     # (mejora 2599) los de en medio que no se preguntaron
                # (7-dic) también si la IA grande se cayó y no volvió: esta toma la vio solo la ligera (vision_ia.Instantes)
                if ligera_sola or getattr(inst, "por", None) == "ligera":
                    d["ia"]["instantes_por"] = "ligera"
                else:
                    d["ia"].pop("instantes_por", None)
                d["ia"]["instantes"] = inst
                d["ia"]["instantes_v"] = vision_ia.INSTANTES_V
                if getattr(inst, "dicho", None):     # (22-dic, mejora 2555) la nota y qué se ve en cada cuadro
                    d["ia"]["instantes_dicho"] = dict(d["ia"].get("instantes_dicho") or {}, **inst.dicho)
                d["ia"]["instantes_con"] = ("ligera" if d["ia"].get("instantes_por") == "ligera"
                                            else vision_ia.nombre_modelo())
                if repaso:                           # (las personas ya se sabian: no hace falta volver)
                    d["ia"]["medidas_v"] = MEDIDAS_V
                    if _falta_la_noche(d):
                        d["ia"]["noche_v"] = NOCHE_V
                _incrustar(d)
                _pagina("anotar_mirada", d, log)
            _punto_de_guardado(cache)
    log("  IA revisión %d/%d  cuadros" % (n_cuadros, n_cuadros))
    cuadros = [x for _, r in largos for x in (cache[_clave(r)]["ia"].get("instantes") or [])]
    saltados = sum(1 for x in cuadros if len(x) > 3 and x[2] is None and x[3] == vision_ia.SIN_MIRAR)
    cuadros = [x for x in cuadros if len(x) < 3 or x[2] is not None]
    claves = sum(1 for x in cuadros if set(x[1]) & {"beso", "anillos", "votos", "primer_baile", "pastel", "brindis",
                                                       "entrada"})
    malos = {}
    for x in cuadros:
        if x[2] is False and len(x) > 3:                  # (en el dron, la falta de caras no cuenta en el armado)
            malos[x[3]] = malos.get(x[3], 0) + 1
    if copiados:
        log("Revisión cuadro por cuadro: %d de en medio no hizo falta preguntarlos (el de antes y el de después decían lo "
            "mismo)." % copiados)
    log("La IA local revisó %d cuadros en %.0f s%s: %d momentos clave; no sirven %d (%s)." % (
        len(cuadros), time.time() - t0,
        " (otros %d ya estaban fuera por las medidas y no hizo falta)" % saltados if saltados else "",
        claves, sum(malos.values()),
        ", ".join("%s %d" % (vision_ia.MOTIVOS.get(k, k), v) for k, v in sorted(malos.items(), key=lambda kv: -kv[1]))
        or "ninguno"))
    if cuadros and not ligera_sola:
        vision_ia.aviso_memoria(log, (time.time() - t0) / max(1, len(cuadros) - copiados))
    r = vision_ia.resumen_vista()
    if r:
        log(r)


def _en_orden(seq, prohibidos=()):
    """Momentos de una secuencia en el orden del dia (MAQUILLAJE -> IGLESIA -> FIESTA, sin volver atras) que menos
    contradicen a la IA: contradecir lo que la IA vio cuesta 1; cambiar el momento por hora/color de una toma que la IA no
    vio (o no supo), 0,3. Asi una toma suelta mal vista («hombre de traje» en plena fiesta = preparativos) o que la IA no
    sabe (el dron sobre la iglesia, una foto) toma el momento de las de alrededor."""
    n, K = len(seq), len(MOMENTOS)
    if not n:
        return []
    costo = []
    for it in seq:
        ia = (it.get("ia") or {}).get("momento")
        if ia in MOMENTOS:
            # (6-dic, VISTO: la mesa del pastel a las 16:16 —FIESTA por la hora y para la IA— se quedaba en IGLESIA
            # porque la toma siguiente, una suelta mal vista, empataba la cuenta) el empate lo decide la hora: 0,1
            fila = [(0.0 if ia == m else 1.0) + (0.0 if it.get("momento") == m else 0.1) for m in MOMENTOS]
        else:
            fila = [0.0 if it.get("momento") == m else 0.3 for m in MOMENTOS]
        costo.append([c + (5.0 if m in prohibidos else 0.0) for c, m in zip(fila, MOMENTOS)])
    dp = [costo[0][:]]
    atras = [[0] * K]
    for i in range(1, n):
        fila, desde = [], []
        for k in range(K):
            j = min(range(k + 1), key=lambda j: (dp[i - 1][j], j != k))       # empate: seguir en el mismo momento
            fila.append(dp[i - 1][j] + costo[i][k])
            desde.append(j)
        dp.append(fila)
        atras.append(desde)
    k = min(range(K), key=lambda k: dp[-1][k])
    out = [0] * n
    for i in range(n - 1, -1, -1):
        out[i] = k
        k = atras[i][k]
    return [MOMENTOS[k] for k in out]


SONIDO_CONTRA = 3           # tomas que la IA vio en otro momento para dudar de una hora sacada por el sonido


def _sin_simultaneas(g, items):
    """(15-dic) Las «simultaneas» de una cámara cuya hora por el sonido resultó falsa salieron de ESA hora: no valen.
    VISTO en la boda del 14-nov: MVI_0570 (la fiesta, 16:26) quedaba «simultánea, confirmada por el sonido» con
    VID_20261114_111559 (el maquillaje, 11:15), y el armado parte un plano en dos ángulos con esas. Se quitan de los dos
    lados."""
    rutas_g = {i.get("ruta") for i in g}
    for i in g:
        i.pop("simultaneas", None)
    for i in items:
        s = i.get("simultaneas")
        if s:
            s = [x for x in s if x.get("ruta") not in rutas_g]
            if s:
                i["simultaneas"] = s
            else:
                i.pop("simultaneas", None)


def _sonido_desmentido(items):
    """(26-nov, VISTO en la boda del 14-nov) Una camara puesta en hora por el SONIDO (_sincronizar_por_audio) con un
    desfase falso: 2 coincidencias casuales la dejaron 2 h 17 min tarde, y 4 tomas en las que la IA ve maquillaje y el
    vestido cayeron en plena misa; el orden del dia las paso a IGLESIA y entraron al capitulo de la ceremonia. (La
    prueba: «el novio entrega el ramo» en esa camara a las 14:57 y en el iPhone a las 12:39.)
    Si con esa hora el orden del dia contradice a la IA en SONIDO_CONTRA tomas o mas de la camara, y en su propio orden
    (el de su reloj, que corre bien aunque marque otra fecha) contradice al menos SONIDO_CONTRA menos, la hora del
    sonido no vale: la camara vuelve a «dudoso» y _segun_lo_que_ve la reparte por lo que se ve, en su orden."""
    avisos = []
    por_sonido = [i for i in items if i.get("reloj") == "audio" and i["tipo"] != "foto"]
    for camara, g in _grupos(por_sonido).items():
        if sum(1 for i in g if (i.get("ia") or {}).get("momento") in MOMENTOS) < SONIDO_CONTRA:
            continue
        suyas = {id(i) for i in g}

        def contra(seq):
            return sum(1 for it, m in zip(seq, _en_orden(seq)) if id(it) in suyas
                       and (it.get("ia") or {}).get("momento") in MOMENTOS and it["ia"]["momento"] != m)
        juntas = contra(sorted([i for i in items if i.get("reloj") != "dudoso"], key=lambda i: i["hora"]))
        sola = contra(sorted(g, key=lambda i: (i.get("hora_camara") or i["hora"], i["nombre"])))
        # (6-dic, VISTO otra vez en esa boda: con 4 tomas de la camara, la hora del sonido contradecia 3 y su propio
        # orden 1 —3 menos 1 no llega a SONIDO_CONTRA— y el primer baile quedo a las 10:06, en MAQUILLAJE) vale tambien
        # si su propio orden contradice la mitad o menos que la hora del sonido
        if juntas >= SONIDO_CONTRA and (juntas - sola >= SONIDO_CONTRA or sola * 2 <= juntas):
            for i in g:
                i["reloj"] = "dudoso"
            _sin_simultaneas(g, items)
            avisos.append("%s: la hora que saqué por el sonido no cuadra con lo que se ve (%d tomas quedaban en otro "
                          "momento): la ordené por lo que se ve." % (camara, juntas))
    return avisos


VISTO_MIN = 6                # (mejora 2386) con menos tomas vistas por la IA no hay con qué fijar el orden del día
VISTO_ANTES_S = 1800.0       # lo de más de media hora antes de lo primero que la IA vio sigue con su momento por la hora


def _por_lo_visto(seq, prohibidos=(), por_hora=True):
    """(21-dic, mejora 2386) Los momentos de una secuencia cuando lo que la IA NO vio (fotos, con más de MAX_FOTOS_IA)
    es más que lo que vio: el orden del día (_en_orden) se saca SOLO de lo visto, y cada archivo sin ver toma el momento
    del visto más cercano en la hora (por_hora; en una secuencia de reloj dudoso, el más cercano en su orden). Lo de más
    de VISTO_ANTES_S antes de lo primero que la IA vio conserva su momento por la hora si es anterior en el día (los
    preparativos que solo retrató el fotógrafo). None si no aplica (pocas vistas, o las vistas son mayoría): _en_orden."""
    vistos = [k for k, it in enumerate(seq) if (it.get("ia") or {}).get("momento") in MOMENTOS]
    if len(vistos) < VISTO_MIN or len(seq) - len(vistos) <= len(vistos):
        return None
    ms_v = _en_orden([seq[k] for k in vistos], prohibidos)

    def t(k):
        if not por_hora:
            return float(k)
        try:
            return datetime.datetime.fromisoformat(str(seq[k]["hora"])).replace(tzinfo=None).timestamp()
        except (KeyError, TypeError, ValueError, OSError):
            return None
    out = [None] * len(seq)
    for k, m in zip(vistos, ms_v):
        out[k] = m
    for i in range(len(seq)):
        if out[i] is not None:
            continue
        antes = [k for k in vistos if k < i]
        despues = [k for k in vistos if k > i]
        if antes and despues:
            a, b = antes[-1], despues[0]
            ti, ta, tb = t(i), t(a), t(b)
            cerca_a = (ti - ta <= tb - ti) if None not in (ti, ta, tb) else (i - a <= b - i)
            out[i] = out[a] if cerca_a else out[b]
        elif antes:
            out[i] = out[antes[-1]]
        else:
            m, suyo = out[despues[0]], seq[i].get("momento")
            ti, tb = t(i), t(despues[0])
            if por_hora and None not in (ti, tb) and tb - ti > VISTO_ANTES_S and suyo in MOMENTOS \
                    and MOMENTOS.index(suyo) < MOMENTOS.index(m):
                m = suyo
            out[i] = m
    return out


def _segun_lo_que_ve(items, fecha):
    """(1.5.7) Lo que ve la IA local manda sobre la hora y el color (que siempre repartian tres momentos, aunque el evento
    no tuviera maquillaje). Las tomas que la IA no sabe (OTRO) y tienen el reloj dudoso toman el momento de sus vecinas.
    Las de reloj dudoso que cambian de momento se reparten de nuevo dentro de su momento, en el mismo orden."""
    if not any((i.get("ia") or {}).get("momento") in MOMENTOS for i in items):
        return
    # (6-dic) la decoracion sin gente (de la ceremonia o de la fiesta) no entra al orden del dia: a SU momento
    deco = [(i, _decoracion(i)) for i in items]
    items = [i for i, m in deco if not m]
    for i, m in deco:
        if m:
            i["momento"], i["por"] = m, "ia (decoración)"
    # en orden: las de reloj bueno por su hora (todas las camaras juntas); las de reloj dudoso, en el orden de su camara
    confiables = sorted([i for i in items if i.get("reloj") != "dudoso"], key=lambda i: i["hora"])
    dud = [i for i in items if i.get("reloj") == "dudoso"]
    secuencias = [confiables] if confiables else []
    for g in _grupos(dud).values():
        sin_hora = g[0].get("origen_hora") == "archivo"
        secuencias.append(sorted(g, key=lambda i: _numero(i["nombre"]) if sin_hora else (i.get("hora_camara") or i["hora"],
                                                                                        i["nombre"])))
    # si la IA vio casi todo y NO vio preparativos (maquillaje, vestido, traje), el evento no los tiene: no se fuerzan
    # (antes siempre habia tres momentos y la ceremonia acababa como MAQUILLAJE)
    # (cuentan los preparativos que el orden del dia CONFIRMA: una toma suelta de la fiesta que la IA creyo «traje» no)
    # (21-dic, mejora 2386; VISTO en la boda 19-dic, SIN preparativos: 486 fotos que la IA no mira —más de MAX_FOTOS_IA—
    # repartidas en tres momentos solo por la hora, contra 50 videos que la IA sí vio —iglesia 16:04-17:30, salón desde
    # las 17:45—: cambiarle el momento a cada foto costaba 0,3 y contradecir a la IA 1, así que 175 fotos le ganaban a 18
    # videos y la ceremonia entera quedó «MAQUILLAJE» y la primera hora del salón «IGLESIA»; el tráiler alternaba iglesia
    # y salón) donde lo que la IA NO vio es más que lo que vio, el orden del día sale SOLO de lo visto y lo demás toma el
    # momento de lo visto más cercano en la hora (_por_lo_visto); y «la IA vio casi todo» se cuenta sobre lo que ella mira
    por_visto = _mejora(2386)

    def ordenar(seq, prohibidos=(), por_hora=True):
        return (_por_lo_visto(seq, prohibidos, por_hora) if por_visto else None) or _en_orden(seq, prohibidos)
    resultado = [ordenar(seq, (), k == 0 and bool(confiables)) for k, seq in enumerate(secuencias)]
    confirmados = any(m == "MAQUILLAJE" and (it.get("ia") or {}).get("momento") == "MAQUILLAJE"
                      for seq, ms in zip(secuencias, resultado) for it, m in zip(seq, ms))
    mirables = [i for i in items if i.get("tipo") != "foto" or (i.get("ia") or {}).get("v")] if por_visto else items
    if not confirmados and sum(1 for i in mirables if (i.get("ia") or {}).get("v")) >= 0.6 * len(mirables):
        resultado = [ordenar(seq, ("MAQUILLAJE",), k == 0 and bool(confiables)) for k, seq in enumerate(secuencias)]
    for seq, ms in zip(secuencias, resultado):
        for it, m in zip(seq, ms):
            ia = (it.get("ia") or {}).get("momento")
            it["por"] = "ia" if ia == m else ("ia (orden del dia)" if ia in MOMENTOS or it["momento"] != m else it.get("por"))
            it["momento"] = m
    dud.sort(key=lambda i: i["hora"])
    rango = {}
    for m in MOMENTOS:
        ms = sorted(_min(i["hora"], fecha) for i in items if i.get("reloj") != "dudoso" and i["momento"] == m)
        if ms:
            rango[m] = (ms[len(ms) // 10], ms[(len(ms) * 9) // 10])
    sinteticos = {"MAQUILLAJE": (10 * 60, 13 * 60), "IGLESIA": (13 * 60 + 30, 15 * 60), "FIESTA": (16 * 60, 23 * 60)}
    for m in MOMENTOS:
        sel = [i for i in dud if i["momento"] == m]
        lo, hi = rango.get(m) or sinteticos[m]
        for n, it in enumerate(sel):
            x = lo + (hi - lo) * (n + 0.5) / len(sel)
            it["hora"] = (datetime.datetime.combine(fecha, datetime.time()) +
                          datetime.timedelta(minutes=x)).isoformat(timespec="seconds")


def renombrar_cache(cambios):
    """(1.5.7) Los archivos se renombraron en su sitio [(ruta_vieja, ruta_nueva)]: lo ya medido sigue valiendo (la clave
    es nombre|tamaño), asi no se vuelve a leer ningun video. Devuelve cuantos paso."""
    try:
        with open(_cache_ruta(), encoding="utf-8") as f:
            todo = json.load(f)
    except Exception:
        return 0
    cache = todo.get("cache", {})
    n = 0
    for viejo, nuevo in cambios:
        try:
            tam = os.path.getsize(nuevo)
        except OSError:
            continue
        kv, kn = "%s|%d" % (os.path.basename(viejo), tam), "%s|%d" % (os.path.basename(nuevo), tam)
        if kv in cache and kv != kn:
            d = cache.pop(kv)
            if _original_util(os.path.basename(viejo)):
                d.setdefault("nombre_original", os.path.basename(viejo))
            d["ruta"], d["nombre"] = nuevo, os.path.basename(nuevo)
            cache[kn] = d
            n += 1
    todo["cache"] = cache
    _guardar_json(_cache_ruta(), todo, indent=_sangria())
    return n


FALTAN_MISMO_EVENTO = 0.5    # (mejora 995) parte de lo analizado antes que sigue: menos, es otro evento (no se avisa)


def _faltan_desde_el_analisis(cache, vivos):
    """(15-dic, mejora 995 de las 1000) Lo que estaba en el último análisis de ESTE evento y ya no está en su sitio (se
    movió, se borró, o el disco no está conectado) salía del video sin decir nada. Un aviso con cuántos y cuáles. Solo
    si al menos FALTAN_MISMO_EVENTO de lo analizado antes sigue (si no, es otro evento) y solo lo que ya no existe en su
    ruta (lo que existe pero no se soltó esta vez no falta). Nada se mide ni se borra; al guardar, deja de avisarse."""
    if not _mejora(1995):
        return []
    previas = {k: v for k, v in cache.items() if isinstance(v, dict) and v.get("ruta")}
    if not previas or sum(1 for k in previas if k in vivos) < FALTAN_MISMO_EVENTO * len(previas):
        return []
    faltan = sorted((v for k, v in previas.items() if k not in vivos and not os.path.exists(v["ruta"])),
                    key=lambda v: v.get("nombre") or "")
    if not faltan:
        return []
    vids = sum(1 for v in faltan if v.get("tipo") != "foto")
    partes = [p for p in ("%d video%s" % (vids, "s" if vids > 1 else "") if vids else "",
                          "%d foto%s" % (len(faltan) - vids, "s" if len(faltan) - vids > 1 else "")
                          if len(faltan) > vids else "") if p]
    return ["Faltan %s desde el último análisis (¿se movieron, se borraron o el disco no está conectado?): %s" % (
        " y ".join(partes), ", ".join(v.get("nombre") or "?" for v in faltan[:4]) + ("…" if len(faltan) > 4 else ""))]


def _momentos_del_evento(items, log):
    """(mejora 2337) Quita de la LISTA (no de lo guardado en cache) los momentos clave del cuadro por cuadro que no
    existen en este tipo de evento: «votos» o «anillos» en una XV (vision_ia.instantes_del_evento). (2910) Y los «beso»
    que ninguna otra IA sostiene (vision_ia.besos_con_testigo)."""
    if _mejora(2910):
        try:
            import vision_ia
            solos = 0
            for d in items:
                ia = d.get("ia")
                if isinstance(ia, dict) and ia.get("instantes"):
                    inst, q = vision_ia.besos_con_testigo(ia["instantes"], d)
                    if q:
                        d["ia"] = dict(ia, instantes=inst)
                        solos += q
            if solos:
                log("«Beso» que solo vio la IA en un cuadro suelto y nadie más sostiene, fuera: %d." % solos)
        except Exception as ex:
            log("Aviso: no se pudieron repasar los besos (%s)." % str(ex)[:80])
    try:
        import motor
        import vision_ia
        tipo = motor.leer_estado().get("tipo_evento")
    except Exception:
        return 0
    quitados, cuales = 0, Counter()
    for d in items:
        ia = d.get("ia")
        if isinstance(ia, dict) and ia.get("instantes"):
            inst, q = vision_ia.instantes_del_evento(ia["instantes"], tipo)
            if q:
                cuales.update(e for x in ia["instantes"] if isinstance(x, (list, tuple)) and len(x) > 1
                              for e in x[1] or [] if not vision_ia.instante_vale(e, tipo))
                d["ia"] = dict(ia, instantes=inst)      # copia: el ia de la cache sigue con todo
                quitados += q
    if quitados:
        log("Momentos clave que la IA vio y no existen en un evento «%s», fuera de las etiquetas y del armado: %s." % (
            tipo, ", ".join("%s %d" % (k.replace("_", " "), n) for k, n in cuales.most_common())))
    return quitados


def _con_personas(items):
    """(25-dic, mejora 3082; MEDIDO en la boda 62: «sale la persona festejada» iba y venía entre pasadas y 422 archivos se
    escribían otra vez) Quién sale en cada toma, siempre lo que dice personas.json: hasta ahora lo llevaba la caché solo si un
    armado de antes lo había dejado puesto, y los datos derivados y los metadatos salían distintos según el camino."""
    try:
        import escenas_ia
        import motor
        escenas_ia.aplicar_personas(items, None, motor.leer_estado().get("tipo_evento") or "xv")
    except Exception:
        pass


def _organizar(cache, lista, base, log):
    """Del material medido (cache) a la lista ordenada y clasificada que usan las plantillas."""
    vivos = {_clave(r) for _, r in lista}
    try:
        se_fueron = _faltan_desde_el_analisis(cache, vivos)     # (mejora 995) antes de olvidarlos
    except Exception:
        se_fueron = []
    cache = {k: v for k, v in cache.items() if k in vivos}
    items, malos = [], []
    for k in sorted(cache):
        d = dict(cache[k])
        if d.get("tipo") != "foto" and "ancho_visto" not in d:   # (15-dic) lo de antes: en la lista, sin tocar la ficha
            d.update(_visto(d))                                  # (ni lo guardado en el material) ni leer nada
        if d.get("error") or not d.get("hora"):
            malos.append("%s (%s)" % (d["nombre"], d.get("error", "sin hora")))
            continue
        if d["tipo"] != "foto" and d.get("dur", 0) <= 0:
            malos.append("%s (sin duración)" % d["nombre"])
            continue
        items.append(d)
    if _mejora(3082):
        _con_personas(items)
    if _mejora(2337):
        _momentos_del_evento(items, log)
    for m in malos:
        log("No se pudo leer %s: no se usa." % m)
    if not items:
        return cache, {"fecha": None, "items": [], "huella": huella(base), "clasificacion": {},
                       "avisos": ["No se pudo leer ningún archivo: %s" % "; ".join(malos[:5])] if malos else [],
                       "camaras": []}
    cfg = clasificar(items, base, log)
    avisos = cfg.pop("_avisos", [])
    camaras = cfg.pop("_camaras", [])
    try:
        avisos += _avisos_listado()
    except Exception:
        pass
    avisos += se_fueron
    if malos:
        avisos.append("%d archivo%s dañado%s o incompleto%s (no se usan): %s" % (
            len(malos), "s" if len(malos) > 1 else "", "s" if len(malos) > 1 else "", "s" if len(malos) > 1 else "",
            ", ".join(malos[:4]) + ("…" if len(malos) > 4 else "")))
    items.sort(key=lambda i: i["hora"])
    # (21-dic, mejoras 2401-2412 y las de los módulos hermanos) datos NUEVOS sacados de lo ya analizado, sin tarjeta y
    # sin leer el material: lugar por GPS, traslado, luz del día, subcapítulo y confianza del momento, en it["der"]
    # (se guarda con el item en material.json; la caché de cada archivo no se toca). No cambia ningún momento.
    try:
        import derivados
        derivados.aplicar(items, log)
        avisos += derivados.avisos()
    except Exception as ex:
        log("Aviso: no se pudieron sacar los datos derivados del análisis (%s)." % ex)
    res = {"fecha": cfg["fecha"], "items": items, "huella": huella(base), "clasificacion": cfg,
           "avisos": avisos, "camaras": camaras}
    return cache, res


def _sangria():
    """(15-dic, mejora 987 de las 1000) material.json SIN sangría. MEDIDO con el de la boda del 14-nov (885 archivos):
    con indent=1, 8,2 MB, guardar 234 ms y leer 184 ms; sin sangría, 5,5 MB, 201 ms y 172 ms (y tras renombrar, que
    lo guardaba con indent=2: 10,3 MB y 203 ms cada lectura). Lo leen el motor, la ventana, el armado, la revisión y
    nota_plan: varias lecturas por armado. Ningún lector depende de los saltos de línea (todos usan json.load)."""
    return None if _mejora(1987) else 1


def _guardar(cache, res):
    _guardar_json(_cache_ruta(), {"version": VERSION, "cache": cache, "fecha": res["fecha"], "items": res["items"],
                                  "huella": res.get("huella", ""),
                                  "avisos": res.get("avisos", []), "camaras": res.get("camaras", []),
                                  "momentos": (res.get("clasificacion") or {}).get("momentos")}, indent=_sangria())


def _resumen_log(items, log):
    _pagina("anotar_dia", items, log)
    for mom in MOMENTOS:
        sel = [i for i in items if i["momento"] == mom and not i["descartar"]]
        vids = [i for i in sel if i["tipo"] != "foto"]
        # (17-dic, mejora 2343) con sus horas («· 13:36 a 13:44»): la página del armado dibuja «Tu día»
        horas = sorted(str(i.get("hora"))[11:16] for i in sel if i.get("hora") and i.get("reloj") != "dudoso")
        log("%-10s %3d fotos | %2d videos (%2d dron) | %5.1f min de video%s" % (
            mom, sum(1 for i in sel if i["tipo"] == "foto" and str(i.get("camara") or "").upper() != CAPTURA_CAMARA), len(vids),
            sum(1 for i in vids if i["tipo"] == "dron"), sum(i["dur"] for i in vids) / 60.0,
            " · %s a %s" % (horas[0], horas[-1]) if horas and _mejora(2343) else ""))


VIDEOS_A_LA_VEZ = None        # (30-nov) el modo liviano lo baja a 2 (rendimiento.aplicar); None = segun los nucleos
EN_USB_A_LA_VEZ = 2           # (3-dic) material en una memoria USB (unidad extraíble): 2 a la vez


def _medir_todo(cache, fotos, videos, uno, hilos, vista):
    """Mide las fotos y luego los videos (uno = la medida de un archivo); cada uno que queda medido pasa a la vista
    temprana de la IA (vista, o None)."""
    medidos = []

    def medir(par):
        x = uno(par)
        medidos.append(x)
        return x
    # los videos pesan: 3 a la vez, o mas si la PC tiene nucleos de sobra (hasta 6: el disco y el decodificador de
    # la GPU tambien tienen limite)
    tipos = dict((r, t) for t, r in videos)
    try:
        with ThreadPoolExecutor(hilos) as ex:
            for r, d in ex.map(medir, fotos):
                cache[_clave(r)] = d
                _incrustar(d)
                if vista is not None:
                    vista.poner("foto", r)
        with ThreadPoolExecutor(VIDEOS_A_LA_VEZ or _videos_a_la_vez(videos)) as ex:
            for r, d in ex.map(medir, videos):
                cache[_clave(r)] = d
                _incrustar(d)                # cada video, en cuanto se analiza
                if vista is not None:
                    vista.poner(tipos.get(r, "video"), r)
                _punto_de_guardado(cache)
    except rutas.Detenido:
        # (23-dic, MEDIDO cancelando en el XV 19-dic: 21 videos medidos y 10 guardados) «ex.map» entrega en orden: lo que
        # acabó detrás de un video largo aún no estaba en el caché, y tras «Cancelar» se volvía a medir
        for r, d in medidos:
            try:
                cache[_clave(r)] = d
            except OSError:
                pass
        _punto_de_guardado(cache, True)
        for _r, d in medidos:
            _incrustar(d)
        raise
    _punto_de_guardado(cache, True)


def _videos_a_la_vez(videos):
    """Cuántos videos se miden a la vez: 3-6 según los núcleos; (3-dic, la persona: «va muy trabado todo mi Windows…
    no puedo abrir Google»; VISTO: el material en una memoria USB —F:, Kingston DataTraveler— leído 6 a la vez, el
    antivirus revisando cada uno y el sistema esperando a la USB) si alguno está en una unidad extraíble, EN_USB_A_LA_VEZ."""
    n = max(3, min(6, (os.cpu_count() or 4) // 2))
    if os.name == "nt":
        try:
            import ctypes
            unidades = {os.path.splitdrive(os.path.abspath(p[1]))[0].upper() for p in videos}
            if any(u and ctypes.windll.kernel32.GetDriveTypeW(u + "\\") == 2 for u in unidades):   # DRIVE_REMOVABLE
                return min(n, EN_USB_A_LA_VEZ)
            # (5-dic, mejora 17) un HDD, un disco externo por USB que Windows ve «fijo» o una unidad de red: leer 6
            # a la vez hace saltar el cabezal / llena el cable y TODO espera al disco
            import rendimiento
            for u in unidades:
                lento, motivo = rendimiento.disco_lento(u + "\\")
                if lento:
                    _disco_aviso.setdefault(u, motivo)
                    return min(n, rendimiento.DISCO_LENTO_A_LA_VEZ)
        except Exception:
            pass
    return n


_disco_aviso = {}


def analizar(base=DEF_BASE, log=print, hilos=None):
    _sin_viajeros()                             # (15-dic) en seco, nada en las carpetas del material
    try:                                        # (30-nov) equipo chico: sin Gemma, menos cuadros y nucleos libres
        import rendimiento
        rendimiento.aplicar(log)
        if hilos is None:                       # (4-dic) las fotos, con los nucleos del procesador (antes 4 siempre)
            hilos = rendimiento.a_la_vez(4, 16)
        if rendimiento.liviano():
            rendimiento.bajar_hilo()            # este hilo de trabajo tambien, por debajo de la ventana
            hilos = min(hilos, 2)
    except Exception:
        pass
    hilos = hilos or 4
    lista = listar(base)
    if listar.de_plantilla:
        log("AVISO: %d video%s de PLANTILLA entre el material (%s): no se usa%s como toma%s del evento. Un video de "
            "plantilla se sube en Plantillas o en Tráilers, no en el material." % (
                len(listar.de_plantilla), "" if len(listar.de_plantilla) == 1 else "s",
                ", ".join(os.path.basename(r) for r in listar.de_plantilla[:4]),
                "" if len(listar.de_plantilla) == 1 else "n", "" if len(listar.de_plantilla) == 1 else "s"))
    if not lista:
        log("No hay material: suelta la carpeta del evento (fotos JPG y videos).")
        return {"fecha": None, "items": [], "huella": "", "clasificacion": {}, "avisos": [], "camaras": []}
    os.makedirs(rutas.ANALISIS, exist_ok=True)
    cache = _leer_cache()
    recuperadas, mios = 0, dict(cache)
    if not os.environ.get("TRAILER_SIN_RECUPERAR"):          # (1.8.2) las pruebas «desde cero» no lo recuperan
        try:                                # (26-dic, mejora 3093) sin «.trailer» (lo oculto no se copió): de METADATOS
            import carpeta_material
            carpeta_material.devolver(cache, _raices(), log)
            carpeta_material.decisiones(_raices(), log)
        except Exception:
            pass
        recuperadas = _leer_fichas(cache)   # (17-nov) el analisis que viaja con el material («.trailer» en su carpeta)
        recuperadas += _leer_incrustados(cache, lista)      # y el incrustado en cada archivo
        try:                                # (20-dic, mejora 2379) y lo que falte, de la bóveda de metadatos
            import boveda
            claves_b = []
            for _t, r in lista:
                try:
                    claves_b.append(_clave(r))
                except OSError:
                    pass
            boveda.recuperar(cache, claves_b, _raices_y_arriba(), log)
        except Exception:
            pass
    if _mejora(2786):
        recuperadas = max(0, recuperadas - _quitar_ajenos(cache, lista, log, mios))
    if recuperadas:
        log("Recuperé el análisis de %d archivos (va guardado junto al material): no se vuelven a analizar."
            % recuperadas)
    # (17-dic, auditoría) un archivo que desaparece entre listar() y aquí (memoria USB que se suelta, algo movido o
    # renombrado a mano) hacía caer TODO el análisis con FileNotFoundError en _clave: se salta y se avisa
    sigue = [(t, r) for t, r in lista if os.path.isfile(r)]
    if len(sigue) < len(lista):
        log("Aviso: %d archivo(s) ya no están donde estaban (se movieron, se borraron o la memoria se soltó): no se "
            "analizan ahora: %s" % (len(lista) - len(sigue), ", ".join(
                os.path.basename(r) for _t, r in lista if not os.path.isfile(r))[:300]))
        lista = sigue
        if not lista:
            return {"fecha": None, "items": [], "huella": "", "clasificacion": {}, "avisos": [], "camaras": []}
    for _, r in lista:                  # la ruta guardada sigue al archivo
        if _clave(r) in cache:
            cache[_clave(r)]["ruta"] = r
    if Image is None:
        log("Aviso: falta Pillow (python -m pip install pillow): las fotos se ordenan por fecha de archivo.")
    faltan = [(t, r) for t, r in lista if cache.get(_clave(r), {}).get("v", 1) < VERSION or cache[_clave(r)].get("error")
              or _copiado_otra_vez(cache[_clave(r)], r)
              # (1.8.2) los verticales medidos aplastados (192x108): solo se vuelve a medir la imagen
              or (t != "foto" and cache[_clave(r)].get("horizontal") is False
                  and not cache[_clave(r)].get("medida_vertical"))
              # (1-dic) los HDR medidos sin convertir: se mide otra vez la imagen, ya convertida a Rec.709 (hdr.py)
              or (t != "foto" and cache[_clave(r)].get("hdr") == "HLG" and not cache[_clave(r)].get("en709")
                  and _hdr_lut())]
    MEDIDOS["n"] = len(faltan)                    # (7-dic) 0: la pantalla de trabajo recibe el repaso (motor.armar)
    caps = os.path.normcase(os.path.abspath(rutas.CAPTURAS))

    def suya(r):              # (22-dic) las capturas de la intro las sacó el programa: no se cuentan como fotos de la persona
        return os.path.normcase(os.path.dirname(os.path.abspath(r))) != caps
    if not faltan:
        # (18-nov, la persona: «si ya están analizados, que diga videos ya analizados y ya va a ser más rápido para
        # aplicar las plantillas») se dice claro, y el armado pasa directo a las plantillas
        n_v, n_f = sum(1 for t, _ in lista if t != "foto"), sum(1 for t, r in lista if t == "foto" and suya(r))
        # (29-dic, mejora 3290, VISTO: decía «directo a las plantillas» y la IA se ponía a mirar 133 tomas que habían quedado a medias)
        n_ia = 0
        try:
            import vision_ia
            if _mejora(3290) and vision_ia.solo_grande() and vision_ia.modo_vista() != "ligera":
                n_ia = len(_sin_mirar(cache, lista, vision_ia))
        except Exception:
            pass
        log("Material YA ANALIZADO: %d videos y %d fotos (no se vuelven a analizar): %s." % (n_v, n_f, "directo a las plantillas" if not n_ia else
            "solo falta que la IA grande mire %d que quedaron a medias" % n_ia))
    if faltan:
        nuevos = sum(1 for _, r in faltan if _clave(r) not in cache)
        if 0 < nuevos < len(lista):
            # (17-dic, la persona: «material nuevo: que diga que hay material nuevo y que va a analizar solo el material
            # nuevo») el evento ya estaba analizado y entró algo: se dice cuánto y que lo demás no se toca. (22-dic, VISTO en
            # el XV 19-dic: lo decía de las 9 capturas que él mismo acababa de sacar) lo del programa se dice aparte
            entro = [t for t, r in faltan if suya(r) and _clave(r) not in cache]
            n, n_v = len(entro), sum(1 for t in entro if t != "foto")
            if n:
                log("Material NUEVO: %d archivo%s (%d video%s y %d foto%s): solo se analiza%s %s; los otros %d ya estaban "
                    "analizados." % (n, "" if n == 1 else "s", n_v, "" if n_v == 1 else "s", n - n_v,
                                     "" if n - n_v == 1 else "s", "" if n == 1 else "n",
                                     "ese" if n == 1 else "esos", len(lista) - nuevos))
            else:
                log("Capturas de la intro: %d por mirar; los otros %d archivos ya estaban analizados." % (
                    nuevos, len(lista) - nuevos))
        log("Analizando %d archivos%s (de %d)..." % (
            len(faltan), " nuevos" if nuevos == len(faltan) else " (%d nuevos, el resto se completa)" % nuevos, len(lista)))
        hechos = [0]
        candado = threading.Lock()

        def uno(par):
            rutas.revisar_parada()                # (1.6.0) «Cancelar»: lo que falta ni empieza
            previo = cache.get(_clave(par[1]))
            try:
                d = _analizar_archivo(par[0], par[1], previo if previo and not previo.get("error")
                                      and not previo.get("dur_archivo") else None)
            except Exception as ex:
                d = {"tipo": par[0], "ruta": par[1], "nombre": os.path.basename(par[1]), "v": VERSION,
                     "error": str(ex)[:120] or ex.__class__.__name__}
            _pagina("anotar", d, log)
            with candado:
                hechos[0] += 1
                if hechos[0] % 25 == 0 or par[0] != "foto":
                    # (3-dic, la persona: «animaciones reales: lo que de verdad analiza y los metadatos de las tomas»)
                    # tras « | », la ficha MEDIDA de ese archivo (la pantalla de trabajo la muestra con su miniatura)
                    log("  %d/%d  %s | %s" % (hechos[0], len(faltan), d["nombre"], ficha(d, exif=True)))
            return par[1], d
        videos = [p for p in faltan if p[0] != "foto"]
        fotos = [p for p in faltan if p[0] == "foto"]
        # (23-dic, VISTO) un video roto se vuelve a leer en cada análisis, por si se repara, y con todo lo demás ya visto la IA
        # grande se encendía para nada (8 GB de la tarjeta; si no cabía, 2 min parado). Si hoy se deja leer, lo ve _ver_con_ia
        vista = _VistaTemprana(cache, lista, log) if any(
            not (cache.get(_clave(r)) or {}).get("error") for _t, r in videos) else None
        try:
            _medir_todo(cache, fotos, videos, uno, hilos, vista)
            for u, motivo in list(_disco_aviso.items()):
                log("El material de %s está en un %s: se leen menos videos a la vez para no trabar la PC." % (u, motivo))
                _disco_aviso.pop(u, None)
        finally:
            if vista is not None:
                vista.cola.put(None)            # termina de mirar lo que tiene; se espera antes de la IA
    else:
        vista = None
    _nombres_originales(cache)
    _hora_del_nombre_original(cache)
    for t, r in lista:                          # (23-dic, mejora 2776) antes de las caras, la vista y las acciones
        if t != "foto":
            _apuntar_giro(cache.get(_clave(r)), r)
    try:                                        # (1.8.2) el ruido de cada video, en el procesador mientras la IA usa la GPU
        import ruido_tomas
        # (17-dic, mejora 2354) con el nombre de la cámara: lo medido se reconoce aunque se haya movido la carpeta
        n_r = ruido_tomas.adelantar([(r, (cache.get(_clave(r)) or {}).get("dur"),
                                      (cache.get(_clave(r)) or {}).get("nombre_original")) for t, r in lista if t != "foto"
                                     and not (cache.get(_clave(r)) or {}).get("error")
                                     # (8-dic) uno de 0,1 s no se puede medir y «faltaba» en cada armado
                                     and float((cache.get(_clave(r)) or {}).get("dur") or 4.0) > 0.5])
        if n_r:
            log("Midiendo el ruido de %d videos en segundo plano (para limpiar y elegir las tomas limpias)." % n_r)
    except Exception as ex:
        log("Aviso: no se pudo medir el ruido en el análisis (%s)" % ex)
    try:                                        # (8-dic) los cuadros de las tomas que el archivo marca giradas, de
        import orientacion                      # fondo: al clasificar ya están (eran 78 s callados en BODA-19)
        import rendimiento
        n_o = orientacion.adelantar([(r, d.get("dur")) for t, r in lista if t != "foto"
                                     for d in [cache.get(_clave(r)) or {}]
                                     if d.get("tipo") == "video" and not d.get("error")
                                     and int(float(d.get("rotacion") or 0)) % 360],
                                    decidir=_mejora(2594) and not rendimiento.liviano())     # con la IA encendida
        if n_o:
            log("Revisando de fondo si %d tomas vienen de cabeza o de lado." % n_o)
    except Exception:
        pass
    ver_caras = _caras(cache, lista, log)       # (18-nov) las personas, con la IA propia, a la vez que lo demas
    oir = _oir(cache, lista, log)               # (1.5.9) el oido (CPU) escucha mientras la IA local (GPU) mira
    a_la_vez = _detalle_a_la_vez()
    # (20-dic, mejora 2378; MEDIDO en el registro del análisis desde cero del 18-dic, RTX 5070 Ti de 16 GB: mientras la IA
    # de las tomas corría a la vez que Gemma —21:45 a 21:53— la revisión cuadro a cuadro bajó de ~120 a ~15 cuadros por
    # minuto y la ventana se trabó 43 veces; al terminar ella, ni un trabón y otra vez ~120) en una tarjeta donde no caben
    # las dos, la IA de las tomas mira DESPUÉS de Gemma, justo antes del detalle (el mismo motor de CLIP)
    tomas_despues = _tomas_tras_gemma(cache, lista, a_la_vez)
    ver_tomas = None if tomas_despues else _ia_tomas(cache, lista, log)   # (30-nov) belleza, momentos clave y emocion
    # (2-dic, la persona: «no sé qué está haciendo ni tiene animación de análisis… incoherencia con los tiempos»; VISTO:
    # Florence-2 131 s + Qwen3 171 s + X-CLIP sin decir nada hasta terminar, la pantalla en «Analizar · Revisando»,
    # «este paso: menos de 1 min» y el armado callado 3 min) estas IAs avisan al empezar cuántos archivos van a mirar y
    # cada uno que miran («  IA detalle 12/490  FOTO 003.JPG: Florence-2 · novia, vestido»): la pantalla muestra esa
    # toma con lo que vio, el paso «IA y oído» lleva la cuenta y el tiempo sale de su ritmo real
    fotos_f = [(cache[_clave(r)], r) for t, r in lista if t == "foto" and _clave(r) in cache]
    videos_a = [(cache[_clave(r)], r) for t, r in lista if t != "foto" and _clave(r) in cache]
    detalle = _Detalle(log)

    def empezar_detalle():
        try:
            import florence
            import acciones
            n_f = len([1 for d, _r in fotos_f if florence.falta(d)]) if florence.disponible() else 0
            n_t = florence.por_traducir(fotos_f, n_f)
            n_a = len([1 for d, _r in videos_a if acciones.falta(d)]) if acciones.disponible() else 0
            detalle.empezar(n_f + n_t + n_a)
        except Exception:
            pass
    ver_detalle = None
    if a_la_vez:                                # (4-dic) tarjeta grande: Florence-2 y X-CLIP a la vez que Gemma
        empezar_detalle()
        ver_detalle = _detalle_aparte(fotos_f, videos_a, log, detalle, ver_tomas)
    miradas = _miradas_aparte(cache, lista, log)  # (4-dic) MediaPipe en el procesador A LA VEZ que Gemma en la tarjeta
    medir_antes = _medir_antes(cache, lista, (oir, (ver_caras or {}).get("hilo"), miradas))     # (22-dic, mejora 2594)
    if vista is not None:
        vista.esperar()                         # (4-dic) lo que la IA miró mientras se medía ya no se repite
    _ver_con_ia(cache, lista, log)
    if _mejora(2594):                           # (22-dic) cargar Florence-2 (39 s) solo para las 9 capturas de la intro no
        fotos_f = [(d, r) for d, r in fotos_f   # añade nada: la IA grande ya dijo qué se ve en cada una
                   if not (str(d.get("camara") or "").upper() == CAPTURA_CAMARA and (d.get("ia") or {}).get("escena"))]
    if miradas is None:
        try:                                    # (1.6.0) ojos abiertos en las candidatas a la foto final y la intro
            _miradas_con_ia(cache, lista, log)
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("Aviso: no se pudo revisar la mirada de las fotos (%s)" % ex)
    if oir:
        if oir.is_alive():
            log("El oído termina de escuchar...")
        oir.join()
    if ver_tomas:
        if ver_tomas.is_alive():
            log("La IA de las tomas termina de mirar...")
        ver_tomas.join()
    if not a_la_vez:                            # tarjeta chica: después de Gemma, como antes
        if ver_caras is None or (not ver_caras["hilo"].is_alive() and ver_caras.get("guardadas")):
            _soltar_gemma_si_llena(cache, lista, log, fotos_f, videos_a, tomas_despues)   # (personas ya guardadas)
        if tomas_despues:                       # (mejora 2378) ya sin Gemma trabajando en la tarjeta
            rutas.revisar_parada()
            ver_tomas = _ia_tomas(cache, lista, log)
            if ver_tomas:
                log("La IA de las tomas mira ahora (a la vez que la IA grande no caben en esta tarjeta)...")
                ver_tomas.join()
        empezar_detalle()
        ver_detalle = _detalle_aparte(fotos_f, videos_a, log, detalle)
    if ver_detalle:
        if ver_detalle.is_alive():
            log("La IA termina de mirar el detalle de cada toma...")
        ver_detalle.join()
    rutas.revisar_parada()
    try:                                        # (1-dic) al español con Qwen3, si estan las IAs de esta PC (despues de la
        import florence                         # IA de vista: con las dos cargadas Qwen3 no contestaba bien)
        florence.traducir(fotos_f, log, avisar=detalle.uno)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: Qwen3 no pudo traducir lo que vio Florence-2 (%s)." % ex)
    detalle.terminar()
    try:                                        # (30-nov) sin la IA grande, el momento de cada toma por lo aprendido
        _momento_ligero(cache, lista, log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudo estimar el momento con la vista ligera (%s)." % ex)
    if ver_caras is not None:
        if ver_caras["hilo"].is_alive():
            log("Terminando de reconocer a las personas...")
        ver_caras["hilo"].join()
        try:
            if ver_caras.get("personas") is not None and not ver_caras.get("guardadas"):
                import caras
                caras.guardar_personas(ver_caras["items"], ver_caras["personas"])
        except Exception as ex:
            log("Aviso: no se pudieron guardar las personas reconocidas (%s): las reconocerá DaVinci." % ex)
    if miradas is not None:
        if miradas.is_alive():
            log("Terminando de mirar los ojos en las fotos...")
        miradas.join()
    try:                                        # (29-dic, mejora 3290) lo que la grande no llegó a mirar porque se cayó
        _lo_que_quedo(cache, lista, log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudo mirar otra vez lo que quedó sin ver (%s)." % ex)
    try:                                        # (7-dic) lo que vio solo la ligera porque la grande se cayó, otra vez con
        _repasar_con_grande(cache, lista, log)  # ella: la tarjeta ya está libre (las demás IAs terminaron)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudieron repasar con la IA grande las tomas que vio la vista ligera (%s)." % ex)
    try:                                        # (8-dic tarde) cada toma de principio a fin: qué pasa, A-roll o B-roll,
        _detalle_con_ia(cache, lista, log)      # y si el arranque y el final sirven
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: la IA no pudo mirar las tomas de principio a fin (%s)." % ex)
    try:                                        # (16-dic, mejora 2313) lo que puede ir en lento, cada medio segundo
        _lentos_con_ia(cache, lista, log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: la IA no pudo revisar lo que puede ir en cámara lenta (%s)." % ex)
    try:                                        # (15-dic, mejoras 1541/1551) lo que dijo la 12B, ya en este armado
        _despues_del_detalle(cache, lista, log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: los momentos clave no se pusieron al día con lo que vio la IA grande (%s)." % ex)
    try:                                        # (23-nov) con las personas ya sabidas: lo que la IA se salto y ya cuenta
        _repasar_saltados(cache, lista, log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudieron repasar los cuadros que la IA se saltó (%s)." % ex)
    try:                                        # (6-dic) lo dudoso otra vez con Gemma 4 12B (si esta), ya con la tarjeta
        _segunda_mirada(cache, lista, log)      # libre: las demas IAs terminaron
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudo hacer la segunda mirada con Gemma 4 12B (%s)." % ex)
    if medir_antes is not None:                 # (mejora 2594) antes de ordenar: lo medido entra en los datos derivados
        medir_antes.esperar(log)
    import time as _time
    _t0 = _time.time()
    _punto_de_guardado(cache, True)             # por si lo que sigue falla: lo analizado ya esta a salvo
    cache, res = _organizar(cache, lista, base, log)
    _decir_evento(res.get("fecha"))
    try:                                        # (26-dic, mejora 3097) ¿de verdad son los novios?, solo en la sala de espera
        _quienes_son(cache, res.get("items") or [], log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudo volver a preguntar quién sale en las tomas dudosas (%s)." % ex)
    try:                                        # (29-dic, mejora 3298) y quién es cada persona que se repite, también solo en la sala de espera
        import florence
        import personajes
        if not florence.SIN_TRADUCIR.get("si") and personajes.preguntar(res.get("items") or [], log):
            personajes.aplicar(res.get("items") or [], log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudo mirar quién es cada persona del evento (%s)." % ex)
    if _time.time() - _t0 >= 5:                 # (7-dic) lo que pasaba aqui era callado (194 s sin decir nada)
        log("Lo analizado guardado y ordenado en %.0f s." % (_time.time() - _t0))
    try:                                        # (21-dic) lo que las mejoras 2413-2452 miden del archivo (ffmpeg)
        _medir_derivados(res.get("items") or [], log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se midió la calidad por tramos, las fotos ni el sonido de las tomas (%s)." % ex)
    try:                                        # (18-nov) lo entendido de cada video, escrito dentro del archivo
        # (2-dic, la persona: «si ya abrió, que rápido lo arme… tarda bastante en pensar qué hacer»; MEDIDO: cada
        # reintento reescribía 158 archivos, 8 s, y DaVinci volvía a poner sus metadatos, 15 s) al CONTINUAR un armado
        # no se reescriben: quedan para el próximo armado nuevo
        if SIN_METADATOS.get("si"):
            raise StopIteration
        if _metadatos_visibles(cache, res.get("items") or [], log, res.get("fecha")):
            res["huella"] = huella(base)        # cambio el tamaño de esos archivos
    except StopIteration:
        pass
    except Exception as ex:
        log("Aviso: no se pudieron escribir los metadatos en los videos (%s)" % ex)
    _guardar(cache, res)
    aparte = _guardar_fichas(cache, log)
    if not SIN_METADATOS.get("si") and res.get("items"):
        _para_leer(res, log)
    if aparte and os.path.normcase(str(aparte)) not in _AVISADAS_SOLO_LECTURA:     # (mejora 996) una vez
        _AVISADAS_SOLO_LECTURA.add(os.path.normcase(str(aparte)))
        log("Aviso: %s no deja escribir (¿tarjeta con candado o carpeta de red?): el análisis quedó guardado en el "
            "programa y no viaja con el material." % ", ".join(os.path.basename(os.path.abspath(r)) or r for r in aparte))
    try:
        os.remove(_parcial_ruta())
    except OSError:
        pass
    if res["items"]:
        _resumen_log(res["items"], log)
    return res


MEDIR_TOPE_S = 150.0          # (21-dic) por módulo y análisis; lo que falte se mide en el próximo (lo medido se guarda)
MEDIR_TANDA = 4               # (mejora 2594) tomas por tanda: entre una y otra se mira si hay que parar


class _MedirAntes:
    """(22-dic, mejora 2594; MEDIDO en el XV del 19-dic, 50 videos: 127 s al final del análisis midiendo calidad y sonido en
    el procesador, con la tarjeta parada; y antes, 12 min con el procesador parado mientras la IA grande miraba) Lo que
    _medir_derivados lee de cada video, de fondo: empieza cuando el oído, las caras y los ojos (`antes`, sus hilos)
    sueltan el procesador, y va de a pocas tomas, las largas primero. Las que el archivo marca giradas, al final y solo si
    ya se decidió su giro de verdad (orientacion.adelantar). Lo que no alcance se mide después, como antes."""

    def __init__(self, tomas, antes):
        self.tomas, self.antes = tomas, [h for h in antes if h is not None]
        self.medidas, self.seg, self.basta = 0, 0.0, threading.Event()
        self.hilo = threading.Thread(target=self._correr, daemon=True, name="medir_antes")
        self.hilo.start()

    def _giradas(self):
        """Las tomas que el archivo marca giradas con su giro ya decidido: `girar`, como lo deja clasificar()."""
        import orientacion
        de = [(it, orientacion.ya_decidido(it["ruta"])) for it in self.tomas if int(float(it.get("rotacion") or 0)) % 360]
        return [dict(it, girar=o.get("girar")) for it, o in de if o is not None]

    def _correr(self):
        import time
        try:
            import rendimiento
            rendimiento.bajar_hilo()
            for h in self.antes:
                h.join()
            t0 = time.time()
            derechas = [it for it in self.tomas if not int(float(it.get("rotacion") or 0)) % 360]
            for nombre, tomas, n in (("derivados_calidad", derechas, MEDIR_TANDA), ("derivados_voz", self.tomas, 1),
                                     ("derivados_calidad", None, MEDIR_TANDA)):
                mod = __import__(nombre)
                tomas = self._giradas() if tomas is None else tomas
                for i in range(0, len(tomas), n):
                    if self.basta.is_set():
                        return
                    rutas.revisar_parada()               # «Cancelar»
                    r = mod.medir(tomas[i:i + n], log=None, tope_s=MEDIR_TOPE_S) or {}
                    self.medidas += int(r.get("medidas") or r.get("medidos") or 0)
                    self.seg = time.time() - t0
        except BaseException:                            # (Detenido también) lo que falte, al final: nunca tumba el análisis
            pass

    def esperar(self, log):
        """Antes de ordenar: termina la tanda en curso (lo que falte lo mide _medir_derivados) y dice lo adelantado."""
        self.basta.set()
        self.hilo.join()
        if self.medidas:
            log("Calidad y sonido: %d medidas adelantadas mientras la IA miraba (%.0f s que ya no se esperan al final)."
                % (self.medidas, self.seg))


def _medir_antes(cache, lista, antes):
    """(mejora 2594) El _MedirAntes de este análisis, o None: en un equipo liviano la IA usa el procesador, y en un disco que
    gira o por USB dos lecturas a la vez se estorban."""
    try:
        import rendimiento
        if not _mejora(2594) or rendimiento.liviano():
            return None
        tomas = []
        for t, r in lista:
            d = cache.get(_clave(r)) or {}
            if t != "foto" and not d.get("error") and d.get("hora") and float(d.get("dur") or 0.0) > 0:
                tomas.append(dict(d, ruta=r, hora_camara=d.get("hora_camara") or d["hora"]))
        if not tomas or rendimiento.disco_lento(tomas[0]["ruta"])[0]:
            return None
        return _MedirAntes(sorted(tomas, key=lambda d: -float(d["dur"])), antes)
    except Exception:
        return None


def _medir_derivados(items, log):
    """(21-dic, «100 mejoras de análisis y metadatos») Lo que derivados_calidad (13-26: ruido, quemados, parpadeo,
    bandas… tramo por tramo), derivados_fotos (luz de la cara, ojos, color) y derivados_voz (nota de la voz, viento,
    saturado, canal) necesitan LEER del archivo: en el procesador, sin tarjeta, una vez por archivo (su caché por
    «nombre|tamaño») y con tope de tiempo. Estaban hechos pero sin enganchar: sin esto esos datos no salían nunca.
    MEDIDO (boda 19-dic, 47 videos y 486 fotos): ~1 s por toma, ~0,24 s por foto, el sonido 17 s. Luego se vuelven a
    sacar los datos derivados con lo medido."""
    if not items:
        return
    tope = MEDIR_TOPE_S
    try:
        import rendimiento
        if rendimiento.liviano():
            tope = MEDIR_TOPE_S / 3.0
    except Exception:
        pass
    import time as _time
    t0, algo = _time.time(), False
    for nombre in ("derivados_calidad", "derivados_fotos", "derivados_voz"):
        rutas.revisar_parada()
        try:
            r = __import__(nombre).medir(items, log=log, tope_s=tope) or {}
            algo = algo or bool(r if isinstance(r, int) else (r.get("medidas") or r.get("medidos")))
        except Exception as ex:
            log("Aviso: %s no pudo medir (%s)." % (nombre, str(ex)[:120]))
    if algo:
        try:
            import derivados
            derivados.aplicar(items, None)
        except Exception:
            pass
        log("Medido del archivo para los datos derivados en %.0f s." % (_time.time() - t0))


def reclasificar(base=DEF_BASE, log=print):
    """Vuelve a ordenar por momento lo ya medido (rapido: no lee los videos). Lo nuevo sin medir queda fuera."""
    _sin_viajeros()
    lista = [(t, r) for t, r in listar(base)]
    cache = _leer_cache()
    lista = [(t, r) for t, r in lista if _clave(r) in cache]
    cache, res = _organizar(cache, lista, base, log)
    if res["items"]:
        _guardar(cache, res)
    return res


def fotos_descritas(base, items, log=print):
    """(29-dic, mejora 3240) Lo que la IA grande acaba de decir de las fotos, puesto en sus metadatos y en TOMAS.csv sin volver a
    analizar nada. Solo si las fotos ya los llevan (evento armado antes): en uno nuevo los escribe el armado, con los nombres
    definitivos. Devuelve cuántos archivos escribió."""
    if not escribir_en_material() or SIN_METADATOS.get("si"):
        return 0
    import metadatos
    fotos = [i["ruta"] for i in items if i.get("tipo") == "foto" and os.path.exists(str(i.get("ruta") or ""))][:12]
    if not any(metadatos.MARCA in str((metadatos.leer(r) or {}).get("comentario") or "") for r in fotos):
        return 0
    rutas.revisar_parada()
    cache = _leer_cache()
    cache, res = _organizar(cache, [(t, r) for t, r in listar(base) if _clave(r) in cache], base, lambda *_a: None)
    if not res.get("items"):
        return 0
    _decir_evento(res.get("fecha"))
    n = _metadatos_visibles(cache, res["items"], log, res.get("fecha"))
    if n:
        res["huella"] = huella(base)
    _guardar(cache, res)
    _guardar_fichas(cache, log)
    _para_leer(res, log)
    return n


CAMPOS_VENTANA = ("nombre", "tipo", "hora", "dur", "momento", "por", "tramos", "descartar", "horizontal")


def que_le_falta(d):
    """De la ficha de un video: "" si ya está analizado, "falta" si no, "roto" si no se pudo leer."""
    ia = d.get("ia") or {}
    if d.get("error") and d.get("v", 0) >= VERSION:
        return "roto"
    return "" if not d.get("error") and d.get("v", 0) >= VERSION and ia.get("escena") is not None and ia.get("instantes_v") else "falta"


def fichas_de(carpetas):
    """{clave: ficha} de lo ya analizado en esas carpetas, aunque sean de otro evento (la cola)."""
    cache = _leer_cache()
    _leer_fichas(cache, carpetas)
    return cache


_FALTAN = {"t": 0.0, "r": None}


def cuantos_faltan(base=DEF_BASE):
    """(videos sin analizar todavia, videos en total) de lo que hay ahora, contando tambien el analisis que viaja con
    el material (la ficha «.trailer» de cada carpeta). Rapido (no abre los videos); se recuerda 20 s.

    (18-nov, la persona: «metí la carpeta de mis tomas y me dice que va a tardar 80 minutos, pero si ya lo analizó
    debería salirme videos ya analizados») La cuenta de «estará listo en» suponia que TODO estaba sin analizar."""
    import time
    # se recuerda 20 s, pero solo para LAS MISMAS carpetas: al soltar unas nuevas la ventana pregunto un instante
    # antes de que quedaran añadidas (0 videos), se guardo ese «nada» y el tiempo salio otra vez con todo por analizar
    try:
        llave = tuple(sorted(os.path.normcase(r) for r in rutas.fuentes()))
    except Exception:
        llave = ()
    if _FALTAN["r"] is not None and _FALTAN.get("llave") == llave and _FALTAN["r"][1] \
            and time.time() - _FALTAN["t"] < 20:
        return _FALTAN["r"]
    _FALTAN["llave"] = llave
    cache = _leer_cache()
    try:
        _leer_fichas(cache)
    except Exception:
        pass
    total = faltan = rotos = 0
    for tipo, ruta in listar(base):
        if tipo == "foto":
            continue
        total += 1
        try:
            que = que_le_falta(cache.get(_clave(ruta)) or {})
        except OSError:
            que = "falta"
        rotos += que == "roto"
        faltan += que == "falta"
    # (23-dic, VISTO) con un solo video roto el evento nunca salía como «ya analizado» y cada armado cargaba la IA grande
    # antes de tiempo (motor.calentar_ia): el roto se vuelve a leer al armar, y eso es un instante. Si son muchos (más de
    # la cuarta parte) es otra cosa —la memoria se soltó mientras se leía— y siguen pendientes
    if rotos * 4 > total:
        faltan += rotos
    _FALTAN["t"], _FALTAN["r"] = time.time(), (faltan, total)
    return faltan, total


def _item_ventana(i):
    """Lo que la ventana pinta de un archivo. (18-nov) Faltaban la ruta, lo que vio la IA y el oido: Material decia
    «IA 0/129», las miniaturas salian negras y la Linea del dia no marcaba los momentos clave."""
    d = {c: i[c] for c in CAMPOS_VENTANA + ("ruta", "audio_pista") if c in i}
    ia = i.get("ia") or {}
    if ia:
        d["ia"] = {"escena": ia.get("escena", ""),
                   "instantes": [[x[0], x[1], x[2]] for x in ia.get("instantes") or [] if len(x) > 2]}
    o = i.get("oido") or {}
    if o.get("paso"):
        d["oido"] = {"paso": o["paso"], "ventana": o.get("ventana", o["paso"]), "aplausos": o.get("aplausos") or []}
    return d


def _ventana_ruta():
    return os.path.join(rutas.ANALISIS, "material_ventana2.json")


def leer_ultimo():
    """El ultimo analisis guardado (para la ventana), sin medir nada. {} si no hay.
    El analisis completo pesa varios MB (la «vista» de cada medio segundo de cada video) y leerlo frena la ventana
    unas decimas (medido: 50 ms con el candado de Python tomado). La ventana solo pinta unos pocos datos de cada
    archivo: se guardan aparte, en un resumen de pocos KB que se rehace solo cuando el analisis es mas nuevo."""
    completo, ligero = _cache_ruta(), _ventana_ruta()
    try:
        if os.path.getmtime(ligero) >= os.path.getmtime(completo):
            with open(ligero, encoding="utf-8") as f:
                return json.load(f)
    except (OSError, ValueError):
        pass
    try:
        with open(completo, encoding="utf-8") as f:
            j = json.load(f)
    except Exception:
        return {}
    res = {k: j.get(k) for k in ("fecha", "avisos", "camaras", "momentos", "huella")}
    res["items"] = [_item_ventana(i) for i in j.get("items") or []]
    try:
        tmp = ligero + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False)
        rutas.reemplazar(tmp, ligero)
    except OSError:
        pass
    return res


if __name__ == "__main__":
    import sys
    analizar(sys.argv[1] if len(sys.argv) > 1 else DEF_BASE)

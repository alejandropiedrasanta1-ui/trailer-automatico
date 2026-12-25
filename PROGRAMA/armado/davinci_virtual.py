# -*- coding: utf-8 -*-
"""
davinci_virtual.py - (25-dic, la persona: «debe funcionar con DaVinci Free y Studio y Premiere Pro, y sin ellos también»)
Un DaVinci DE MENTIRA, en memoria: las mismas clases y funciones de la API que usa el armado (Resolve, ProjectManager,
Project, MediaPool, Folder, MediaPoolItem, Timeline, TimelineItem y los comps de Fusion con sus herramientas), que se
comportan como las de verdad en lo que el código comprueba. Con TRAILER_EDITOR=propio, build_trailers, armar_ref, vertical,
video_dron, renderizar y motor corren TAL CUAL: no saben que DaVinci no está.

    instalar()              pone este DaVinci en el lugar del de verdad (motor, vigia_davinci y rutas); lo llama motor.py
    scriptapp("Resolve")    como DaVinciResolveScript.scriptapp
    linea_de(tl, evento)    la línea neutra (docs/LINEA.md); vale también para una Timeline del DaVinci de verdad
    guardar_linea(tl, ev)   la deja en DATOS/lineas/<evento>/<etiqueta>.json

El molde de cada evento (las líneas «TRAILER XV - *») sale del .drp con que nace el proyecto en DaVinci
(rutas.PLANTILLAS_DRP): pistas, clips, textos con sus comps de Fusion y marcadores (plantillas_marcadores.json).
«Renderizar» (Project.StartRendering) lo hace entrega/motor_propio.py.
Lo que el código pida y aquí no exista no rompe nada: devuelve None y queda anotado en FALTAN.

CÓMO SE COMPORTA (lo que el armado mide de DaVinci y aquí es igual):
- r = cuadros de la toma por cuadro de la línea = fps_toma x velocidad / fps_línea. El inicio de un clip de VIDEO se guarda en
  cuadros ENTEROS de la línea (izq = piso(inicio / r)); el de audio, exacto.
- AppendToTimeline: en video endFrame entra (inclusive) y en audio no; una pista que no existe = la 1; lo que cae encima de
  otro clip lo recorta; pedir más allá del final de la toma da un clip más corto.
- SetSpeed conserva el largo en la línea y usa más o menos toma desde su inicio.
- Las transiciones salen en GetItemListInTrack como un clip más, sin MediaPoolItem.
- El comp de Fusion de un clip va en cuadros de la TOMA (a su velocidad), con el 0 en su primer cuadro.
"""
import copy
import html
import json
import math
import os
import pickle
import re
import struct
import subprocess
import sys
import threading
import time
import uuid
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

import rutas

FALTAN = {}                    # función de la API que alguien pidió y aquí no está -> cuántas veces
VERSION = [21, 2, 1, 0, ""]
FOTO_EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".heic", ".webp", ".dng")
AUDIO_EXT = (".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".aif", ".aiff", ".wma")
TITULO_CUADROS = 125           # lo que da de sí un título de Fusion en DaVinci (5,2 s: medido en las plantillas)
SIN_FIN = 10 ** 7              # una foto o un generador duran lo que se les pida
_EPS = 1e-4


def activo():
    """¿El armado va con el editor propio? TRAILER_EDITOR=propio (la ventana lo pone según lo elegido en Ajustes)."""
    return os.environ.get("TRAILER_EDITOR", "").strip().lower() == "propio"


def _uid():
    return str(uuid.uuid4())


def _limpio(v):
    """Un número de numpy, como número de Python (lo que se guarda en el proyecto lo lee _Suyo, que no admite otra cosa)."""
    if hasattr(v, "item") and not isinstance(v, (str, bytes)):
        try:
            return v.item()
        except (ValueError, AttributeError, TypeError):
            return v
    if isinstance(v, dict):
        return {_limpio(k): _limpio(x) for k, x in v.items()}
    return v


class _Base:
    """Lo común: identificador, y una función desconocida de la API no rompe (None y anotada)."""

    def __init__(self):
        self._id = _uid()

    def GetUniqueId(self):
        return self._id

    def __getattr__(self, nombre):
        if nombre.startswith("_") or not nombre[:1].isupper() or nombre.isupper():
            raise AttributeError(nombre)
        clave = "%s.%s" % (type(self).__name__, nombre)

        def no_esta(*_a, **_k):
            FALTAN[clave] = FALTAN.get(clave, 0) + 1
            return None
        return no_esta


# ------------------------------------------------------------------ lo que se sabe de cada archivo (ffprobe, una vez)
_SONDA = {"leida": False, "d": {}, "sucia": 0}
_CANDADO = threading.RLock()


def _ruta_sonda():
    return os.path.join(rutas.ANALISIS, "sonda_propia_2.json")     # (2: los videos de velocidad variable, como DaVinci)


def _leer_sonda():
    if not _SONDA["leida"]:
        _SONDA["leida"] = True
        try:
            with open(_ruta_sonda(), encoding="utf-8") as f:
                _SONDA["d"] = json.load(f)
        except (OSError, ValueError):
            _SONDA["d"] = {}
    return _SONDA["d"]


def _guardar_sonda():
    with _CANDADO:
        if not _SONDA["sucia"]:
            return
        _SONDA["sucia"] = 0
        try:
            tmp = _ruta_sonda() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(_SONDA["d"], f)
            os.replace(tmp, _ruta_sonda())
        except OSError:
            pass


def _num(x, d=0.0):
    try:
        if isinstance(x, str) and "/" in x:
            a, b = x.split("/")
            return float(a) / float(b) if float(b) else d
        return float(x)
    except (TypeError, ValueError):
        return d


FPS_ESTANDAR = (23.976, 24.0, 25.0, 29.97, 30.0, 47.952, 48.0, 50.0, 59.94, 60.0, 100.0, 119.88, 120.0, 240.0)


def _cadencias(ruta):
    """{cuadros por segundo: cuántos cuadros van a eso} del video ENTERO, leído de la tabla de tiempos del .mov o .mp4 («stts»: no hay que
    recorrer el archivo); de otro formato, de sus primeros 12 s. {} si no se puede."""
    def cajas(f, a, b):
        while a + 8 <= b:
            f.seek(a)
            n, que = struct.unpack(">I4s", f.read(8))
            cab = 8
            if n == 1:
                n, cab = struct.unpack(">Q", f.read(8))[0], 16
            n = n or b - a
            if n < cab:
                return
            yield que, a + cab, min(b, a + n)
            a += n

    def una(f, a, b, *camino):
        for que, x, y in cajas(f, a, b):
            if que == camino[0]:
                return (x, y) if len(camino) == 1 else una(f, x, y, *camino[1:])
        return None
    cuenta = {}
    try:
        with open(ruta, "rb") as f:
            moov = una(f, 0, os.path.getsize(ruta), b"moov")
            for que, a, b in cajas(f, *moov) if moov else ():
                h = una(f, a, b, b"mdia", b"hdlr") if que == b"trak" else None
                if h is None:
                    continue
                f.seek(h[0] + 8)
                if f.read(4) != b"vide":
                    continue
                f.seek(una(f, a, b, b"mdia", b"mdhd")[0])
                m = f.read(24)
                base = struct.unpack(">I", m[20:24] if m[0] else m[12:16])[0]
                x, _y = una(f, a, b, b"mdia", b"minf", b"stbl", b"stts")
                f.seek(x + 4)
                n = struct.unpack(">I", f.read(4))[0]
                for k, d in struct.iter_unpack(">II", f.read(8 * min(n, 4000000))):
                    if d:
                        v = round(base / float(d), 3)
                        cuenta[v] = cuenta.get(v, 0) + k
                return cuenta
    except Exception:
        cuenta = {}
    try:
        j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=time_base:packet=duration",
                                       "-read_intervals", "%+12", "-of", "json", ruta], capture_output=True, timeout=240,
                                      creationflags=rutas.SIN_VENTANA).stdout.decode("utf-8", "replace") or "{}")
        for p in j.get("packets") or []:
            if _num(p.get("duration")) > 0:
                v = round(1.0 / (_num(p["duration"]) * _num(j["streams"][0]["time_base"])), 3)
                cuenta[v] = cuenta.get(v, 0) + 1
    except Exception:
        pass
    return cuenta


def _fps_limpio(r, media, ruta):
    """El fps con que DaVinci cuenta los cuadros del clip. Cadencia pareja: el del archivo. Cadencia variable (un celular): a lo que va la
    mayoría de sus cuadros (30 aunque la media sea 29,72); si la media queda más de un 2 % abajo, su variante de televisión (29,97); y si
    casi un tercio o más va a otra cadencia, la mitad entre las dos (24 y 30: 27). COMPROBADO en DaVinci 21.2.2 con la boda 62: 66 tomas en
    sus .drp y, del video entero, las 6 que salían mal (25-dic: se miraban solo los primeros 12 s)."""
    r, media = r or media or 24.0, media or r or 24.0
    if abs(r - media) / media < 1e-4:
        cerca = min(FPS_ESTANDAR, key=lambda s: abs(s - r))
        return cerca if abs(cerca - r) / cerca < 0.0006 else round(r, 3)
    cuenta = _cadencias(ruta)
    v = max(cuenta, key=cuenta.get) if cuenta else media
    cerca = min(FPS_ESTANDAR, key=lambda s: abs(s - v))
    if abs(cerca - v) / cerca > 0.02:
        return round(media, 3)
    if (cerca - media) / cerca > 0.02:
        otras = {k: n for k, n in cuenta.items() if abs(k - v) / v > 0.02}
        if sum(otras.values()) > 0.30 * sum(cuenta.values()):
            return round((cerca + max(otras, key=otras.get)) / 2.0, 3)
        return {24.0: 23.976, 30.0: 29.97, 48.0: 47.952, 60.0: 59.94, 120.0: 119.88}.get(cerca, cerca)
    return cerca


def sondear(ruta):
    """{"tipo": foto|video|audio, "ancho", "alto" (ya girada según el archivo), "fps", "cuadros", "dur", "audio", "canales",
    "giro" (0, 90, 180, 270: la marca del archivo), "tc", "pix", "matriz", "curva", "fecha"} de un archivo; {} si no se puede."""
    try:
        s = os.stat(ruta)
    except OSError:
        return {}
    clave = "%s|%d|%d" % (os.path.normcase(ruta), s.st_size, int(s.st_mtime))
    with _CANDADO:
        d = _leer_sonda().get(clave)
    if d:
        return d
    ext = os.path.splitext(ruta)[1].lower()
    d = {}
    if ext in FOTO_EXT:
        try:
            from PIL import Image
            with Image.open(ruta) as im:
                w, h = im.size
                try:
                    ex = im.getexif()
                    fecha = (ex.get_ifd(0x8769) or {}).get(36867) or ex.get(306) or ""
                except Exception:
                    fecha = ""
            d = {"tipo": "foto", "ancho": w, "alto": h, "fps": 0.0, "cuadros": 1, "dur": 0.0, "audio": False, "giro": 0,
                 "fecha": str(fecha).strip()}
        except Exception:
            d = {}
    if not d:
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", ruta],
                               capture_output=True, timeout=240, creationflags=rutas.SIN_VENTANA)
            j = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
        except Exception:
            j = {}
        v = next((x for x in j.get("streams") or [] if x.get("codec_type") == "video"
                  and not (x.get("disposition") or {}).get("attached_pic")), None)
        auds = [x for x in j.get("streams") or [] if x.get("codec_type") == "audio"]
        dur_f = _num((j.get("format") or {}).get("duration"))
        tc = ""
        for x in j.get("streams") or []:
            tc = tc or (x.get("tags") or {}).get("timecode") or ""
        tc = tc or ((j.get("format") or {}).get("tags") or {}).get("timecode") or ""
        if v is not None and ext not in AUDIO_EXT:
            giro = 0
            for sd in v.get("side_data_list") or []:
                if "rotation" in sd:
                    giro = int(round(_num(sd["rotation"]))) % 360
            if not giro and (v.get("tags") or {}).get("rotate"):
                giro = (-int(_num(v["tags"]["rotate"]))) % 360
            w, h = int(v.get("width") or 0), int(v.get("height") or 0)
            if giro in (90, 270):
                w, h = h, w
            media = _num(v.get("avg_frame_rate"))
            fps = _fps_limpio(_num(v.get("r_frame_rate")), media, ruta)
            dur = _num(v.get("duration")) or dur_f
            n = int(_num(v.get("nb_frames"))) or int(round(dur * fps))
            if dur and abs(n / dur - fps) / fps > 0.002:     # cadencia variable: DaVinci la pone pareja, y cuenta los cuadros que salen
                n = int(round(dur * fps))
            d = {"tipo": "video", "ancho": w, "alto": h, "fps": fps, "media": round(media or fps, 5), "cuadros": max(1, n), "dur": dur,
                 "audio": bool(auds),
                 "canales": int(_num((auds[0] if auds else {}).get("channels"), 2)), "giro": giro, "tc": tc,
                 "pix": v.get("pix_fmt") or "", "matriz": v.get("color_space") or "", "curva": v.get("color_transfer") or "",
                 "rango": v.get("color_range") or "", "codec": v.get("codec_name") or "",
                 "fecha": str((v.get("tags") or {}).get("creation_time") or "")}
        elif auds:
            d = {"tipo": "audio", "ancho": 0, "alto": 0, "fps": 0.0, "cuadros": 0, "dur": _num(auds[0].get("duration")) or dur_f,
                 "audio": True, "canales": int(_num(auds[0].get("channels"), 2)), "giro": 0, "tc": tc}
    if d:
        with _CANDADO:
            _leer_sonda()[clave] = d
            _SONDA["sucia"] += 1
    return d


# ------------------------------------------------------------------ media pool
class MediaPoolItem(_Base):
    def __init__(self, ruta, proyecto=None, nombre=None, tipo=None):
        super().__init__()
        self._ruta, self._proy = ruta, proyecto
        self._nombre = nombre or (os.path.basename(ruta) if ruta else "")
        self._forzado = tipo                         # "linea" para el clip de una Timeline
        self._props, self._meta, self._marcas, self._color = {}, {}, {}, ""
        self._d = None

    def _datos(self):
        if self._d is None:
            self._d = sondear(self._ruta) if self._ruta else {}
        return self._d

    def _fps(self):
        if self._props.get("FPS"):
            return _num(self._props["FPS"], 24.0)
        d = self._datos()
        if d.get("tipo") == "video":
            return d.get("fps") or 24.0
        return _num(self._proy._ajustes.get("timelineFrameRate") if self._proy else 24.0, 24.0) or 24.0

    def _cuadros(self):
        """Los cuadros que tiene el clip; None = una foto (dura lo que se le pida)."""
        d = self._datos()
        if d.get("tipo") == "video":
            return int(d.get("cuadros") or 1)
        if d.get("tipo") == "audio":
            return int(math.floor((d.get("dur") or 0.0) * self._fps() + 1e-6))
        return None

    def _es(self, que):
        return self._datos().get("tipo") == que

    def GetName(self):
        return self._nombre

    def SetName(self, n):
        self._nombre = str(n)
        return True

    def GetMediaId(self):
        return self._id

    def GetClipProperty(self, clave=None):
        d = self._datos() if self._ruta else {}
        t = d.get("tipo")
        if clave == "File Path":                     # lo que más se pide, sin armar todo
            return self._ruta or ""
        seg = d.get("dur") or 0.0
        n = self._cuadros() if self._ruta else 0
        todo = {"File Path": self._ruta or "", "File Name": os.path.basename(self._ruta or ""), "Clip Name": self._nombre,
                "FPS": ("%g" % self._fps()) if self._ruta else "", "Frames": "" if n is None else str(n or 0),
                "Resolution": "%dx%d" % (d.get("ancho") or 0, d.get("alto") or 0) if d.get("ancho") else "",
                "Duration": "%02d:%02d:%02d:00" % (seg // 3600, seg % 3600 // 60, seg % 60),
                "Start TC": d.get("tc") or "00:00:00:00", "Date Recorded": d.get("fecha") or "",
                "Type": {"foto": "Still", "video": "Video + Audio" if d.get("audio") else "Video", "audio": "Audio"}.get(
                    t, "Timeline" if self._forzado == "linea" else ""),
                "Audio Ch": str(d.get("canales") or 0) if d.get("audio") else "0", "Input LUT": "", "Super Scale": 1,
                "Proxy": "None", "Proxy Media Path": "", "Offline Reference": "", "Date Modified": ""}
        todo.update(self._props)
        return todo if clave is None else todo.get(clave, "")

    def SetClipProperty(self, clave, valor=None, *mas):
        for k, v in (clave.items() if isinstance(clave, dict) else [(clave, valor)]):
            self._props[k] = _limpio(v)
        if clave == "Super Scale":                   # (valor, nitidez, ruido): el «2x Enhanced»
            for k, v in zip(("SuperScale Sharpness", "SuperScale Noise Reduction"), mas or (None, None)):
                self._props[k] = _limpio(v)
        return True

    def GetMetadata(self, clave=None):
        return dict(self._meta) if clave is None else self._meta.get(clave, "")

    def SetMetadata(self, clave, valor=None):
        self._meta.update(_limpio(clave) if isinstance(clave, dict) else {clave: _limpio(valor)})
        return True

    GetThirdPartyMetadata, SetThirdPartyMetadata = GetMetadata, SetMetadata

    def GetClipColor(self):
        return self._color

    def SetClipColor(self, c):
        self._color = c
        return True

    def ClearClipColor(self):
        self._color = ""
        return True

    def ReplaceClip(self, ruta):
        if not os.path.exists(ruta):
            return False
        self._ruta, self._d = ruta, None
        return True

    def LinkProxyMedia(self, ruta):
        self._props["Proxy Media Path"] = ruta
        return True

    def UnlinkProxyMedia(self):
        self._props.pop("Proxy Media Path", None)
        return True

    def GetAudioMapping(self):
        return "{}"

    def GetMarkers(self):
        return dict(self._marcas)

    def DeleteMarkerAtFrame(self, f):
        return self._marcas.pop(f, None) is not None

    def AddMarker(self, f, color="Blue", nombre="", nota="", dura=1, dato=""):
        if f in self._marcas:
            return False
        self._marcas[f] = {"color": color, "name": nombre, "note": nota, "duration": dura, "customData": dato or ""}
        return True

    def RemoveMotionBlur(self, *_a, **_k):           # el rescate con IA de Studio: aquí no hay
        return None

    def TranscribeAudio(self, *_a, **_k):
        return False


class Folder(_Base):
    def __init__(self, nombre, padre=None):
        super().__init__()
        self._nombre, self._padre, self._clips, self._sub = nombre, padre, [], []

    def GetName(self):
        return self._nombre

    def GetClipList(self):
        return list(self._clips)

    def GetSubFolderList(self):
        return list(self._sub)

    def GetIsFolderStale(self):
        return False

    def TranscribeAudio(self, *_a, **_k):
        return False

    def _todos(self):
        yield from self._clips
        for s in self._sub:
            yield from s._todos()

    def _carpetas(self):
        yield self
        for s in self._sub:
            yield from s._carpetas()


class MediaPool(_Base):
    def __init__(self, proyecto):
        super().__init__()
        self._proy = proyecto
        self._raiz = Folder("Master")
        self._actual = self._raiz

    def GetRootFolder(self):
        return self._raiz

    def GetCurrentFolder(self):
        return self._actual

    def SetCurrentFolder(self, f):
        if not isinstance(f, Folder):
            return False
        self._actual = f
        return True

    def AddSubFolder(self, padre, nombre):
        if not isinstance(padre, Folder):
            return None
        ya = next((s for s in padre._sub if s._nombre == nombre), None)
        if ya is not None:
            return None                              # DaVinci tampoco hace dos carpetas con el mismo nombre
        f = Folder(nombre, padre)
        padre._sub.append(f)
        self._actual = f
        return f

    def ImportMedia(self, lista):
        rutas_i = []
        for x in lista or []:
            r = x.get("FilePath") if isinstance(x, dict) else x
            if r and os.path.isfile(r):
                rutas_i.append(os.path.normpath(r))
        if not rutas_i:
            return []
        with ThreadPoolExecutor(8) as ex:            # las medidas, varias a la vez y una sola vez por archivo
            datos = list(ex.map(sondear, rutas_i))
        _guardar_sonda()
        out, hay = [], {os.path.normcase(c._ruta or ""): c for c in self._actual._clips}
        for r, d in zip(rutas_i, datos):
            if not d:
                continue
            c = hay.get(os.path.normcase(r))
            if c is None:
                c = MediaPoolItem(r, self._proy)
                c._d = d
                self._actual._clips.append(c)
            out.append(c)
        return out

    def _carpeta_de(self, clip):
        for f in self._raiz._carpetas():
            if clip in f._clips:
                return f
        return None

    def MoveClips(self, clips, destino):
        for c in clips or []:
            f = self._carpeta_de(c)
            if f is not None and f is not destino:
                f._clips.remove(c)
                destino._clips.append(c)
        return True

    def MoveFolders(self, carpetas, destino):
        for f in carpetas or []:
            if f._padre is not None:
                f._padre._sub.remove(f)
            f._padre = destino
            destino._sub.append(f)
        return True

    def DeleteClips(self, clips):
        for c in clips or []:
            f = self._carpeta_de(c)
            if f is not None:
                f._clips.remove(c)
        return True

    def DeleteFolders(self, carpetas):
        for f in carpetas or []:
            if f._padre is not None and f in f._padre._sub:
                f._padre._sub.remove(f)
                if self._actual is f:
                    self._actual = f._padre
        return True

    def RelinkClips(self, clips, carpeta):
        n = 0
        for c in clips or []:
            r = os.path.join(carpeta, os.path.basename(c._ruta or ""))
            if os.path.isfile(r):
                c._ruta, c._d = r, None
                n += 1
        return n > 0

    def UnlinkClips(self, _clips):
        return True

    def RefreshFolders(self):
        return True

    def CreateEmptyTimeline(self, nombre):
        if any(t._nombre == nombre for t in self._proy._lineas):
            return None
        tl = Timeline(nombre, self._proy)
        tl._pistas["video"].append(Pista("Video 1"))
        tl._pistas["audio"].append(Pista("Audio 1"))
        self._proy._lineas.append(tl)
        self._actual._clips.append(tl._mpi)
        self._proy._abierta = tl
        return tl

    def DeleteTimelines(self, lineas):
        ok = False
        for tl in lineas or []:
            if tl in self._proy._lineas and tl is not self._proy._abierta:
                self._proy._lineas.remove(tl)
                self.DeleteClips([tl._mpi])
                ok = True
        return ok

    def AppendToTimeline(self, clips, *_resto):
        tl = self._proy.GetCurrentTimeline()
        if tl is None:
            return []
        if isinstance(clips, MediaPoolItem):
            clips = [clips] + list(_resto)
        return [tl._agregar(i if isinstance(i, dict) else {"mediaPoolItem": i}) for i in clips or []]


# ------------------------------------------------------------------ la línea de tiempo
class Pista:
    def __init__(self, nombre, sub="stereo"):
        self.nombre, self.sub, self.activa, self.bloqueada = nombre, sub, True, False
        self.items = []

    def ordenar(self):
        self.items.sort(key=lambda x: (x._ini, x._tipo == "transition"))


PROPS_VIDEO = {"Pan": 0.0, "Tilt": 0.0, "ZoomX": 1.0, "ZoomY": 1.0, "ZoomGang": True, "RotationAngle": 0.0,
               "AnchorPointX": 0.0, "AnchorPointY": 0.0, "Pitch": 0.0, "Yaw": 0.0, "FlipX": False, "FlipY": False,
               "CropLeft": 0.0, "CropRight": 0.0, "CropTop": 0.0, "CropBottom": 0.0, "CropSoftness": 0.0, "CropRetain": False,
               "DynamicZoomEnabled": False, "DynamicZoomEase": 0, "CompositeMode": 0, "Opacity": 100.0, "Distortion": 0.0,
               "RetimeProcess": 0, "MotionEstimation": 0, "Scaling": 0, "ResizeFilter": 0}
PROPS_AUDIO = {"AudioVolume": 0.0, "AudioPan": 0.0, "AudioPitchSemiTones": 0.0, "AudioPitchCents": 0.0,
               "AudioVoiceIsolationEnabled": False, "AudioVoiceIsolationAmount": 100, "AudioDialogueLevelerEnabled": False,
               "AudioDialogueLevelerMode": 0, "AudioDialogueLevelerReduceLoudDialogue": False,
               "AudioDialogueLevelerLiftSoftDialogue": False, "AudioDialogueLevelerBackgroundReduction": False,
               "AudioDialogueLevelerOutputGain": 0.0}


class TimelineItem(_Base):
    """Un clip, un título, un generador o una transición. _ini/_dura en cuadros de la línea (con su inicio, 86400…);
    _s0 = cuadro de la toma donde empieza (con decimales); _vel = velocidad."""

    def __init__(self, tl, pista, medio, ini, dura, mpi=None, s0=0.0, nombre="", tipo=None, largo=None):
        super().__init__()
        self._tl, self._pista, self._medio = tl, pista, medio        # medio: "video" | "audio"
        self._ini, self._dura, self._mpi, self._s0, self._vel = int(ini), int(dura), mpi, float(s0), 1.0
        self._nombre = nombre or (mpi.GetName() if mpi else "")
        self._tipo = tipo or medio                                   # video | audio | generator | transition
        self._largo = largo                                          # generadores y títulos: hasta dónde dan de sí
        self._props, self._fundidos = {}, {"FadeIn": 0, "FadeOut": 0}
        self._claves = None                          # (mejora 2959) el encuadre con claves que le pone foto_cabe
        self._comps, self._efectos, self._marcas = [], [], {}
        self._habil, self._color, self._grupo, self._enlazados = True, "", None, []
        self._grafo = None
        self._antes = self._despues = None                           # solo en una transición: los dos clips que une
        self._tr = {}

    # --- cuentas
    def _r(self):
        """Cuadros de la toma por cuadro de la línea."""
        if self._mpi is None:
            return 1.0
        if self._mpi._es("foto") or self._mpi._forzado == "linea":
            return 1.0
        return self._mpi._fps() * self._vel / self._tl._fps()

    def _izq(self):
        r = self._r()
        return int(math.floor(self._s0 / r + _EPS)) if r > 0 else 0

    def _visto(self):
        """El cuadro de la toma que se ve en el primero del clip: el video va en cuadros enteros de la línea; el audio, exacto."""
        return self._izq() * self._r() if self._medio == "video" and self._r() > 0 else self._s0

    def _total(self):
        """Lo que da de sí la toma, en cuadros de la línea a esta velocidad."""
        if self._mpi is None:
            return self._largo or SIN_FIN
        n = self._mpi._cuadros()
        r = self._r()
        return SIN_FIN if n is None or r <= 0 else int(math.floor(n / r + _EPS))

    # --- lo que se pregunta
    def GetType(self):
        return self._tipo

    def GetName(self):
        return self._nombre

    def SetName(self, n):
        self._nombre = str(n)
        return True

    def GetStart(self, *_a):
        return self._ini

    def GetEnd(self, *_a):
        return self._ini + self._dura

    def GetDuration(self, *_a):
        return self._dura

    def GetMediaPoolItem(self):
        return self._mpi

    def GetLeftOffset(self, *_a):
        return None if self._tipo == "transition" else self._izq()

    def GetRightOffset(self, *_a):
        return None if self._tipo == "transition" else self._total() - self._izq() - self._dura

    def GetSourceStartFrame(self):
        return int(round(self._s0))

    def GetSourceEndFrame(self):
        return int(round(self._s0 + self._dura * self._r()))

    def GetSourceStartTime(self):
        return self._s0 / (self._mpi._fps() if self._mpi else self._tl._fps())

    def GetSourceEndTime(self):
        return self.GetSourceEndFrame() / (self._mpi._fps() if self._mpi else self._tl._fps())

    def GetTrackTypeAndIndex(self):
        ps = self._tl._pistas[self._medio]
        return [self._medio, ps.index(self._pista) + 1 if self._pista in ps else 0]

    def GetPosition(self, *_a):
        t, k = self.GetTrackTypeAndIndex()
        return {"trackType": t, "trackIndex": k, "startFrame": self._ini}

    def GetLinkedItems(self):
        return [x for x in self._enlazados if x._pista is not None]

    # --- largo y sitio
    def SetRightOffset(self, v, *_a):
        if self._tipo == "transition":
            return False
        d = self._total() - self._izq() - max(0, int(round(float(v))))
        if d < 1:
            return False
        self._dura = d
        return True

    def SetLeftOffset(self, v, *_a):
        if self._tipo == "transition":
            return False
        d = int(round(float(v))) - self._izq()
        if self._dura - d < 1:
            return False
        self._s0 = max(0.0, (self._izq() + d) * self._r())
        self._ini, self._dura = self._ini + d, self._dura - d
        self._pista.ordenar()
        return True

    def SetEnd(self, f, *_a):
        return self.SetRightOffset(self._total() - self._izq() - (int(f) - self._ini))

    def SetStart(self, f, *_a):
        return self.SetLeftOffset(self._izq() + int(f) - self._ini)

    def SetPosition(self, pos, *_a):
        if "startFrame" in pos:
            self._ini = int(pos["startFrame"])
            self._pista.ordenar()
        return True

    def SetSpeed(self, op):
        p = _num((op or {}).get("Percentage"), 100.0)
        if self._mpi is None or p < 0:
            return False
        self._vel = p / 100.0
        r = self._r()
        tope = self._total() - self._izq()
        if r > 0 and self._dura > tope:
            self._dura = max(1, tope)
        return True

    def GetSpeed(self):
        return {"Percentage": round(self._vel * 100.0, 4), "PitchCorrection": False}

    # --- propiedades
    def GetProperty(self, clave=None):
        base = PROPS_AUDIO if self._medio == "audio" else PROPS_VIDEO
        if clave is None:
            return dict(base, **self._props)
        if clave == "Volume":
            clave = "AudioVolume"
        return self._props.get(clave, base.get(clave))

    def GetProperties(self):
        return self.GetProperty()

    def SetProperty(self, clave, valor=None):
        if isinstance(clave, dict):
            return self.SetProperties(clave)
        if clave == "Volume":
            clave = "AudioVolume"
        base = PROPS_AUDIO if self._medio == "audio" else PROPS_VIDEO
        if clave not in base:
            return False
        self._props[clave] = _limpio(valor)
        return True

    def SetProperties(self, d):
        return all([self.SetProperty(k, v) for k, v in (d or {}).items()])

    def PonerClaves(self, d):
        """(mejora 2959; no existe en DaVinci) El encuadre de una foto con su movimiento, ya en la forma de la línea neutra."""
        self._claves = d

    def GetFades(self):
        return dict(self._fundidos)

    def SetFades(self, d):
        self._fundidos.update({k: max(0, int(v)) for k, v in (d or {}).items() if k in ("FadeIn", "FadeOut")})
        return True

    def GetClipEnabled(self):
        return self._habil

    def SetClipEnabled(self, si):
        self._habil = bool(si)
        return True

    def GetClipColor(self):
        return self._color

    def SetClipColor(self, c):
        self._color = c
        return True

    def ClearClipColor(self):
        self._color = ""
        return True

    def GetVoiceIsolationState(self):
        return {"isEnabled": bool(self._props.get("AudioVoiceIsolationEnabled")),
                "amount": int(_num(self._props.get("AudioVoiceIsolationAmount"), 100))}

    def SetVoiceIsolationState(self, e):
        self._props["AudioVoiceIsolationEnabled"] = bool((e or {}).get("isEnabled"))
        self._props["AudioVoiceIsolationAmount"] = int((e or {}).get("amount") or 0)
        return True

    def GetSourceAudioChannelMapping(self):
        return self._props.get("_canales", "{}")

    def SetSourceAudioChannelMapping(self, texto):
        self._props["_canales"] = texto
        return True

    # --- marcadores
    GetMarkers = MediaPoolItem.GetMarkers
    AddMarker = MediaPoolItem.AddMarker

    # --- transiciones
    def AddTransition(self, op):
        """Al empezar ("start") o al terminar ("end") el clip; centrada pide cuadros de más a los dos (DaVinci igual)."""
        if self._medio != "video" and str((op or {}).get("category")) != "audio":
            return None
        if self._tipo == "transition" or self._pista is None:
            return None
        pos, al = str(op.get("position") or "start"), str(op.get("alignment") or "center")
        d = max(1, int(op.get("duration") or self._tl._fps()))
        corte = self._ini if pos == "start" else self.GetEnd()
        otros = [x for x in self._pista.items if x._tipo != "transition" and x is not self]
        vecino = next((x for x in otros if (x.GetEnd() if pos == "start" else x._ini) == corte), None)
        sale, entra = (vecino, self) if pos == "start" else (self, vecino)
        a = {"center": corte - (d + 1) // 2, "left": corte - d}.get(al, corte)
        b = a + d
        if vecino is None:                           # sola (desde o hacia lo de abajo, o negro): solo cabe dentro del clip
            if (pos == "start" and a < corte) or (pos == "end" and b > corte):
                if al != "center":
                    return None
                a, b = (corte, corte + d) if pos == "start" else (corte - d, corte)
        else:                                        # los cuadros que cada toma sigue más allá del corte
            if entra is not None and corte - a > entra._izq() and entra._mpi is not None and not entra._mpi._es("foto"):
                return None
            if sale is not None and sale._mpi is not None and b - corte > sale.GetRightOffset():
                return None
        self._pista.items = [x for x in self._pista.items if not (x._tipo == "transition" and x._ini < b and x.GetEnd() > a)]
        t = TimelineItem(self._tl, self._pista, self._medio, a, b - a, nombre=str(op.get("type") or "Cross Dissolve"),
                         tipo="transition")
        t._antes, t._despues = sale, entra
        t._tr = {"TransitionType": t._nombre, "TransitionCategory": op.get("category") or "simple",
                 "TransitionDuration": d, "TransitionAlignment": al, "corte": corte}
        self._pista.items.append(t)
        self._pista.ordenar()
        return t

    # --- efectos y Fusion
    def AddEffect(self, categoria, ide):
        e = Effect(categoria, ide)
        self._efectos.append(e)
        return e

    def GetEffects(self, categoria=None):
        return [e for e in self._efectos if categoria in (None, e._cat)]

    def DeleteEffects(self, lista):
        self._efectos = [e for e in self._efectos if e not in (lista or [])]
        return True

    def GetFusionCompCount(self):
        return len(self._comps)

    def GetFusionCompNameList(self):
        return [c._nombre for c in self._comps]

    def GetFusionCompByIndex(self, k):
        return self._comps[int(k) - 1] if 1 <= int(k or 0) <= len(self._comps) else None

    def GetFusionCompByName(self, n):
        return next((c for c in self._comps if c._nombre == n), None)

    LoadFusionCompByName = GetFusionCompByName

    def _cuadros_comp(self):
        """Los cuadros de su comp: van en cuadros de la TOMA."""
        r = self._r() if self._mpi is not None and not self._mpi._es("foto") else 1.0
        return max(1, int(round(self._dura * r)))

    def AddFusionComp(self):
        c = Comp("Composition %d" % (len(self._comps) + 1), self)
        mi, mo = c.AddTool("MediaIn"), c.AddTool("MediaOut")
        mo.ConnectInput("Input", mi)
        self._comps.append(c)
        return c

    def ExportFusionComp(self, ruta, k=1):
        c = self.GetFusionCompByIndex(k)
        if c is None:
            return False
        with open(ruta, "wb") as f:
            f.write(b"TAVIRT1" + pickle.dumps(c._plano()))
        return True

    def ImportFusionComp(self, ruta):
        """Lo exportado de aquí vuelve en el sitio del comp 1 (en DaVinci queda como el activo: es lo mismo). Uno de verdad
        (.comp o .setting de un pack) no: esos diseños son solo de DaVinci."""
        try:
            with open(ruta, "rb") as f:
                b = f.read()
            if not b.startswith(b"TAVIRT1"):
                return None
            c = Comp._de_plano(_Suyo(b[7:]).load(), self)
        except Exception as ex:
            decir("Aviso: un comp no volvió (%s)" % ex)
            return None
        self._comps[:1] = [c]
        return c

    def DeleteFusionCompByName(self, n):
        self._comps = [c for c in self._comps if c._nombre != n]
        return True

    # --- color: aquí no se corrige nada (hoy el programa va sin color); los nodos existen para que el armado siga igual
    def GetNodeGraph(self, *_a):
        if self._grafo is None:
            self._grafo = Graph()
        return self._grafo

    def GetNumNodes(self):
        return self.GetNodeGraph().GetNumNodes()

    def SetCDL(self, d):
        self.GetNodeGraph()._cdls[int(_num((d or {}).get("NodeIndex"), 1))] = dict(d or {})
        return True

    def GetColorGroup(self):
        return self._grupo

    def AssignToColorGroup(self, g):
        self._grupo = g
        return True

    def RemoveFromColorGroup(self):
        self._grupo = None
        return True

    def GetVersionNameList(self, *_a):
        return ["Version 1"]

    def GetCurrentVersion(self):
        return {"versionName": "Version 1", "versionType": 0}

    def CopyGrades(self, _lista):
        return True

    def SmartReframe(self):
        return False

    def Stabilize(self):
        return False

    def CreateMagicMask(self, *_a):
        return False

    def GetTakesCount(self):
        return 0


class Effect(_Base):
    def __init__(self, cat, ide):
        super().__init__()
        self._cat, self._ide = cat, ide

    def GetInfo(self):
        return {"category": self._cat, "id": self._ide, "name": str(self._ide).split("/")[-1]}


class Graph(_Base):
    def __init__(self):
        super().__init__()
        self._n = {1: {"lut": "", "nombre": "", "si": True}}
        self._cdls = {}                              # {nodo: su corrección de luz (Slope, Offset, Power, Saturation)}

    def _nodo(self, k):
        return self._n.setdefault(int(k), {"lut": "", "nombre": "", "si": True})

    def GetNumNodes(self):
        return len(self._n)

    def SetLUT(self, k, ruta):
        self._nodo(k)["lut"] = ruta
        return True

    def GetLUT(self, k):
        return self._nodo(k)["lut"]

    def SetNodeLabel(self, k, t):
        self._nodo(k)["nombre"] = t
        return True

    def GetNodeLabel(self, k):
        return self._nodo(k)["nombre"]

    def SetNodeEnabled(self, k, si):
        self._nodo(k)["si"] = bool(si)
        return True

    def GetNodeEnabled(self, k):
        return self._nodo(k)["si"]

    def GetToolsInNode(self, _k):
        return []

    def ApplyGradeFromDRX(self, _ruta, _modo=0):     # un grado guardado en DaVinci: aquí no significa nada, pero «entra»
        self._n, self._cdls = {k: {"lut": "", "nombre": "", "si": True} for k in (1, 2, 3)}, {}
        return True

    def ResetAllGrades(self):
        self.__init__()
        return True


class ColorGroup(_Base):
    def __init__(self, nombre):
        super().__init__()
        self._nombre, self._pre, self._post = nombre, Graph(), Graph()

    def GetName(self):
        return self._nombre

    def SetName(self, n):
        self._nombre = n
        return True

    def GetPreClipNodeGraph(self):
        return self._pre

    def GetPostClipNodeGraph(self):
        return self._post

    def GetClipsInTimeline(self, tl=None):
        return [x for p in (tl._pistas["video"] if tl else []) for x in p.items if x._grupo is self]


class Timeline(_Base):
    def __init__(self, nombre, proyecto):
        super().__init__()
        self._nombre, self._proy = nombre, proyecto
        self._pistas = {"video": [], "audio": [], "subtitle": []}
        self._ajustes, self._marcas, self._inout = {}, {}, None
        self._mpi = MediaPoolItem("", proyecto, nombre, "linea")
        self._tc = None
        self._franjas = {}

    def _fps(self):
        return _num(self.GetSetting("timelineFrameRate"), 24.0) or 24.0

    def _tam(self):
        return int(_num(self.GetSetting("timelineResolutionWidth"), 1920)), int(_num(self.GetSetting("timelineResolutionHeight"), 1080))

    def GetName(self):
        return self._nombre

    def SetName(self, n):
        if any(t is not self and t._nombre == n for t in self._proy._lineas):
            return False
        self._nombre = self._mpi._nombre = n
        return True

    def GetMediaPoolItem(self):
        return self._mpi

    def GetSetting(self, clave=None):
        d = dict(self._proy._ajustes, **self._ajustes)
        if clave is None:
            return d
        v = d.get(clave, "")
        return _num(v, 24.0) if clave == "timelineFrameRate" else v

    def SetSetting(self, clave, valor):
        if clave == "timelineFrameRate" and any(p.items for ps in self._pistas.values() for p in ps):
            return False                             # con clips puestos DaVinci no deja cambiar los cuadros por segundo
        eje = {"timelineResolutionWidth": 0, "timelineResolutionHeight": 1}.get(clave)
        antes = self._tam()[eje] if eje is not None else 0
        self._ajustes[clave] = valor
        if antes and self._tam()[eje] != antes:      # MEDIDO: el Tilt -92 de un título del molde pasa a -163,6 en 1080x1920
            k, que = self._tam()[eje] / float(antes), ("Pan", "Tilt")[eje]
            for p in self._pistas["video"]:
                for x in p.items:
                    if _num(x.GetProperty(que)):
                        x.SetProperty(que, _num(x.GetProperty(que)) * k)
        return True

    def GetStartFrame(self):
        return int(round(self._fps())) * 3600

    def GetEndFrame(self):
        fin = [x.GetEnd() for ps in self._pistas.values() for p in ps for x in p.items]
        return max(fin) if fin else self.GetStartFrame()

    def GetStartTimecode(self):
        return "01:00:00:00"

    def GetCurrentTimecode(self):
        return self._tc or "01:00:00:00"

    def SetCurrentTimecode(self, tc):
        self._tc = tc
        return True

    # --- pistas
    def GetTrackCount(self, tipo):
        return len(self._pistas.get(tipo) or ())

    def _la(self, tipo, k):
        ps = self._pistas.get(tipo) or []
        return ps[int(k) - 1] if 1 <= int(k) <= len(ps) else None

    def AddTrack(self, tipo, op=None):
        ps = self._pistas.get(tipo)
        if ps is None:
            return False
        p = Pista("%s %d" % (tipo.capitalize(), len(ps) + 1), op if isinstance(op, str) else "stereo")
        k = op.get("index") if isinstance(op, dict) else None
        ps.insert(int(k) - 1, p) if k else ps.append(p)
        return True

    def DeleteTrack(self, tipo, k):
        p = self._la(tipo, k)
        if p is None:
            return False
        self._pistas[tipo].remove(p)
        for x in p.items:
            x._pista = None
        return True

    def GetTrackName(self, tipo, k):
        p = self._la(tipo, k)
        return p.nombre if p else ""

    def SetTrackName(self, tipo, k, n):
        p = self._la(tipo, k)
        if p is None:
            return False
        p.nombre = str(n)
        return True

    def GetTrackSubType(self, tipo, k):
        p = self._la(tipo, k)
        return p.sub if p and tipo == "audio" else ""

    def SetTrackEnable(self, tipo, k, si):
        p = self._la(tipo, k)
        if p is not None:
            p.activa = bool(si)
        return p is not None

    def GetIsTrackEnabled(self, tipo, k):
        p = self._la(tipo, k)
        return p.activa if p else False

    def SetTrackLock(self, tipo, k, si):
        p = self._la(tipo, k)
        if p is not None:
            p.bloqueada = bool(si)
        return p is not None

    def GetIsTrackLocked(self, tipo, k):
        p = self._la(tipo, k)
        return p.bloqueada if p else False

    def GetItemListInTrack(self, tipo, k):
        p = self._la(tipo, k)
        return list(p.items) if p else []

    GetItemsInTrack = GetItemListInTrack

    # --- poner y quitar
    def _hacer_sitio(self, pista, a, b, nuevo=None):
        """Lo que había en [a, b) de esa pista se recorta (y se parte o se va): el clip nuevo manda."""
        quedan = []
        for x in pista.items:
            if x is nuevo or x._tipo == "transition" or x.GetEnd() <= a or x._ini >= b:
                quedan.append(x)
                continue
            if x._ini < a and x.GetEnd() > b:        # el nuevo cae en medio: quedan sus dos puntas
                y = copy.copy(x)
                y._id, d = _uid(), b - x._ini
                y._s0, y._ini, y._dura = x._s0 + d * x._r(), b, x._dura - d
                x._dura = a - x._ini
                quedan += [x, y]
            elif x._ini < a:
                x._dura = a - x._ini
                quedan.append(x)
            elif x.GetEnd() > b:
                d = b - x._ini
                x._s0, x._ini, x._dura = x._s0 + d * x._r(), b, x._dura - d
                quedan.append(x)
            else:
                x._pista = None
        pista.items = [x for x in quedan if x._tipo != "transition" or (
            (x._antes is None or x._antes._pista is not None) and (x._despues is None or x._despues._pista is not None))]

    def _agregar(self, i):
        c = i.get("mediaPoolItem")
        if not isinstance(c, MediaPoolItem):
            return None
        if c._forzado == "linea" or not c._datos():
            return None
        que = i.get("mediaType")
        medios = ["video"] if que == 1 else ["audio"] if que == 2 else (
            (["video"] if not c._es("audio") else []) + (["audio"] if c._datos().get("audio") else []))
        puestos = []
        for medio in medios:
            if medio == "video" and c._es("audio") or medio == "audio" and not c._datos().get("audio"):
                continue
            x = self._agregar_uno(c, medio, i)
            if x is None:
                continue
            puestos.append(x)
        for x in puestos:
            x._enlazados = [y for y in puestos if y is not x]
        return puestos[0] if puestos else None

    def _agregar_uno(self, c, medio, i):
        ps = self._pistas[medio]
        if not ps:
            self.AddTrack(medio)
        k = int(i.get("trackIndex") or 1)
        pista = ps[k - 1] if 1 <= k <= len(ps) else ps[0]            # (MEDIDO) una pista que no existe: la 1
        fps_l = self._fps()
        n = c._cuadros()
        r = 1.0 if n is None else c._fps() / fps_l
        s = max(0.0, _num(i.get("startFrame"), 0.0))
        fin = i.get("endFrame")
        if n is None:                                                # una foto: dura lo pedido
            dura = int(_num(fin, fps_l * 5 - 1) - s) + 1 if fin is not None else int(round(fps_l * 5))
            s = 0.0
        else:
            fin = _num(fin, n - (1 if medio == "video" else 0))
            largo = fin - s + (1 if medio == "video" else 0)
            if largo <= 0:
                return None                                          # (MEDIDO) un rango al revés no entra
            s = min(s, max(0.0, n - 1))
            dura = int(math.floor(largo / r + _EPS)) if medio == "video" else int(round(largo / r))
            dura = min(dura, int(math.floor((n - s) / r + _EPS)))
        if dura < 1:
            return None
        ini = i.get("recordFrame")
        ini = int(round(float(ini))) if ini is not None else max([x.GetEnd() for x in pista.items] or [self.GetStartFrame()])
        x = TimelineItem(self, pista, medio, ini, dura, c, s)
        self._hacer_sitio(pista, ini, ini + dura)
        pista.items.append(x)
        pista.ordenar()
        return x

    def DeleteClips(self, items, _ripple=False):
        ok = False
        for x in items or []:
            p = getattr(x, "_pista", None)
            if p is None or x not in p.items:
                continue
            p.items.remove(x)
            x._pista = None
            if x._tipo != "transition":
                p.items = [t for t in p.items if t._tipo != "transition" or (t._antes is not x and t._despues is not x)]
            ok = True
        return ok

    def SetClipsLinked(self, items, si):
        items = [x for x in items or [] if isinstance(x, TimelineItem)]
        for x in items:
            x._enlazados = [y for y in items if y is not x] if si else []
        return bool(items)

    # --- marcadores y demás
    GetMarkers = MediaPoolItem.GetMarkers
    AddMarker = MediaPoolItem.AddMarker

    def DeleteMarkersByColor(self, color):
        antes = len(self._marcas)
        self._marcas = {f: m for f, m in self._marcas.items() if color != "All" and m.get("color") != color}
        return len(self._marcas) < antes

    def DeleteMarkerAtFrame(self, f):
        return self._marcas.pop(f, None) is not None

    def GetMarkInOut(self):
        return self._inout or {}

    def SetMarkInOut(self, a, b, tipo="all"):
        self._inout = {"video": {"in": a, "out": b}, "audio": {"in": a, "out": b}}
        return True

    def SetOutputBlanking(self, d):
        self._franjas = dict(d or {})
        return True

    def GetOutputBlanking(self):
        return dict(self._franjas)

    def SetVoiceIsolationState(self, k, e):
        p = self._la("audio", k)
        if p is None:
            return False
        p.aislar = int((e or {}).get("amount") or 0) if (e or {}).get("isEnabled") else 0
        return True

    def GetVoiceIsolationState(self, k):
        a = getattr(self._la("audio", k), "aislar", 0)
        return {"isEnabled": bool(a), "amount": a}

    def GetNormalizeAudioModes(self):
        return []                                    # sin la medida de DaVinci: el volumen queda como lo mide mezcla.nivelar

    def GetNodeGraph(self):
        return Graph()

    def GetCurrentVideoItem(self):
        m = re.match(r"(\d+):(\d+):(\d+)[:;](\d+)", self.GetCurrentTimecode())
        f = int(round(sum(int(v) * k for v, k in zip(m.groups()[:3], (3600, 60, 1))) * round(self._fps()))) + int(m.group(4))
        for p in reversed(self._pistas["video"]):
            x = next((x for x in p.items if x._tipo != "transition" and x._ini <= f < x.GetEnd()), None)
            if x is not None:
                return x
        return None

    def ExportFrame(self, f, op=None):
        """Un cuadro de la línea (0 = el primero), pintado por el motor propio: lo pide la revisión de antes de entregar."""
        try:
            import motor_propio
            return _imagen_fuera(motor_propio.cuadro(linea_de(self), int(f)), op or {})
        except Exception as ex:
            return {"success": False, "error": str(ex)[:200]}

    def ExportThumbnails(self, cuadros, op=None):
        """Varios cuadros en una sola hoja, cada uno con su letrero."""
        try:
            import cv2
            import motor_propio
            import numpy as np
            l, ims = linea_de(self), []
            for c in cuadros or []:
                f, letrero = (c.get("frameOffset"), c.get("label") or "") if isinstance(c, dict) else (c, "")
                im = motor_propio.cuadro(l, int(f or 0))
                e = 420.0 / max(im.shape[:2])
                im = cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
                ims.append(cv2.copyMakeBorder(im, 0, 26, 0, 6, cv2.BORDER_CONSTANT))
                _escribir_en(ims[-1], letrero, 4, im.shape[0] + 4)
            col = max(1, int(math.ceil(math.sqrt(len(ims) * ims[0].shape[0] / float(ims[0].shape[1])))))
            while len(ims) % col:
                ims.append(np.zeros_like(ims[0]))
            r = _imagen_fuera(np.vstack([np.hstack(ims[i:i + col]) for i in range(0, len(ims), col)]), op or {})
            r.update(columns=col, rows=len(ims) // col, cellWidth=ims[0].shape[1], cellHeight=ims[0].shape[0])
            return r
        except Exception as ex:
            return {"success": False, "error": str(ex)[:200]}

    def DuplicateTimeline(self, nombre):
        if any(t._nombre == nombre for t in self._proy._lineas):
            return None
        fijos = {id(self._proy): self._proy}         # el proyecto y el media pool no se copian: son los mismos
        for c in self._proy._pool._raiz._todos():
            fijos[id(c)] = c
        for g in self._proy._grupos:
            fijos[id(g)] = g
        fijos.pop(id(self._mpi), None)
        tl = copy.deepcopy(self, fijos)
        tl._id = _uid()
        tl._nombre = tl._mpi._nombre = nombre
        tl._mpi._id = _uid()
        self._proy._lineas.append(tl)
        self._proy._pool._actual._clips.append(tl._mpi)
        return tl

    def Export(self, ruta, *_a):
        """La línea neutra en vez del .drt (nadie de fuera lo lee: lo editable en otro programa lo exporta otro módulo)."""
        try:
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(linea_de(self), f, ensure_ascii=False)
            return True
        except OSError:
            return False


def _escribir_en(im, texto, x, y):
    """Un letrero pequeño (con acentos) sobre una imagen BGR."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        import numpy as np
        import textos_propios
        p = Image.fromarray(im[..., ::-1])
        ImageDraw.Draw(p).text((x, y), str(texto)[:60], font=ImageFont.truetype(textos_propios.archivo_fuente("Montserrat"), 14),
                               fill=(255, 220, 90))
        im[:] = np.asarray(p)[..., ::-1]
    except Exception:
        pass


def _imagen_fuera(im, op):
    """Una imagen BGR como la da la API: en base64 o en un archivo, con su lado mayor a lo sumo en maxDimension."""
    import base64
    import cv2
    lado = int(op.get("maxDimension") or 0)
    if lado and max(im.shape[:2]) > lado:
        e = lado / float(max(im.shape[:2]))
        im = cv2.resize(im, (max(1, int(im.shape[1] * e)), max(1, int(im.shape[0] * e))), interpolation=cv2.INTER_AREA)
    ruta = op.get("filePath") if op.get("outputType") == "file" else None
    ext = (os.path.splitext(ruta)[1] if ruta else "." + str(op.get("encodedImageFormat") or "jpg")).lower()
    ok, b = cv2.imencode(ext, im, [cv2.IMWRITE_JPEG_QUALITY, int(op.get("quality") or 95)] if ext in (".jpg", ".jpeg") else [])
    if not ok:
        return {"success": False}
    r = {"success": True, "width": im.shape[1], "height": im.shape[0]}
    if ruta:
        b.tofile(ruta)
    else:
        r["data"] = base64.b64encode(b.tobytes()).decode("ascii")
    return r


# ------------------------------------------------------------------ Fusion: comps, herramientas y curvas
class Curva:
    """Una curva (BezierSpline): cuadro -> valor. Entre dos claves, recta."""

    def __init__(self):
        self.claves = {}

    def poner(self, t, v):
        self.claves[float(t)] = _limpio(v)

    def en(self, t):
        ks = sorted(self.claves)
        if not ks:
            return None
        if t <= ks[0]:
            return self.claves[ks[0]]
        if t >= ks[-1]:
            return self.claves[ks[-1]]
        for a, b in zip(ks, ks[1:]):
            if a <= t <= b:
                u = (t - a) / (b - a) if b > a else 0.0
                va, vb = self.claves[a], self.claves[b]
                try:
                    return va + (vb - va) * u
                except TypeError:
                    return va
        return None


class Salida:
    def __init__(self, h):
        self._h = h

    def GetTool(self):
        return self._h

    def GetAttrs(self, *_a):
        return {"OUTS_ID": "Output"}


class Entrada:
    def __init__(self, h, ide):
        self._h, self.ID = h, ide

    def GetConnectedOutput(self):
        c = self._h._conex.get(self.ID)
        return Salida(c) if c is not None else None

    def GetAttrs(self, *_a):
        return {"INPS_ID": self.ID, "INPS_Name": self.ID}

    def ConnectTo(self, x=None):
        self._h.ConnectInput(self.ID, x)
        return True


_PROPIOS = ("_comp", "_tipo", "_nombre", "_val", "_conex", "_curva", "_expr", "_dentro")


class Herramienta:
    """Una herramienta (Transform, TextPlus, Merge…) o un modificador (BezierSpline, XYPath, StyledTextFollower)."""

    def __init__(self, comp, tipo, nombre):
        for k, v in (("_comp", comp), ("_tipo", tipo), ("_nombre", nombre), ("_val", {}), ("_conex", {}), ("_expr", {}),
                     ("_dentro", False), ("_curva", Curva() if tipo in ("BezierSpline", "LUTBezier") else None)):
            object.__setattr__(self, k, v)

    @property
    def Name(self):
        return self._nombre

    @property
    def ID(self):
        return self._tipo

    def __getattr__(self, nombre):
        if nombre.startswith("_"):
            raise AttributeError(nombre)
        return Entrada(self, nombre)

    def __setattr__(self, nombre, valor):
        if nombre in _PROPIOS:
            object.__setattr__(self, nombre, valor)
        elif isinstance(valor, Herramienta):
            self._conex[nombre] = valor
        else:
            self.SetInput(nombre, valor)

    def __deepcopy__(self, memo):
        h = Herramienta.__new__(Herramienta)
        memo[id(self)] = h
        for k in _PROPIOS:
            object.__setattr__(h, k, copy.deepcopy(getattr(self, k), memo))
        return h

    def __reduce_ex__(self, _p):
        return (_rehacer_herramienta, (), {k: getattr(self, k) for k in _PROPIOS}, None, None, _poner_estado)

    def GetAttrs(self, clave=None):
        d = {"TOOLS_Name": self._nombre, "TOOLS_RegID": self._tipo, "TOOLB_PassThrough": False}
        return d if clave is None else d.get(clave)

    def SetAttrs(self, d):
        if (d or {}).get("TOOLS_Name"):
            object.__setattr__(self, "_nombre", str(d["TOOLS_Name"]))
        return True

    def SetInput(self, ide, valor, t=None):
        c = self._conex.get(ide)
        if c is not None and c._curva is not None:
            c._curva.poner(0 if t is None else t, valor)
        elif c is not None and c._tipo == "StyledTextFollower" and ide == "StyledText":
            c._val["Text"] = valor                   # el texto de un título de pack vive en su «Follower»
        else:
            self._conex.pop(ide, None)
            self._expr.pop(ide, None)
            self._val[ide] = _limpio(valor)
        return True

    def GetInput(self, ide, t=None):
        c = self._conex.get(ide)
        if c is not None:
            if c._curva is not None:
                return c._curva.en(0 if t is None else t)
            if c._tipo in ("XYPath", "PolyPath"):
                return c._punto(0 if t is None else t)
            if c._tipo == "StyledTextFollower":
                return c._val.get("Text")
            return None
        v = self._val.get(ide)
        return dict(v) if isinstance(v, dict) else v

    def _punto(self, t):
        x, y = self.GetInput("X", t), self.GetInput("Y", t)
        return {1: 0.5 if x is None else x, 2: 0.5 if y is None else y, 3: 0.0}

    def GetInputList(self, _tipo=None):
        ids = list(dict.fromkeys(list(self._val) + list(self._conex)))
        return {i: Entrada(self, k) for i, k in enumerate(ids, 1)}

    def GetOutputList(self, _tipo=None):
        return {1: Salida(self)}

    def ConnectInput(self, ide, otra):
        if otra is None:
            self._conex.pop(ide, None)
        else:
            self._conex[ide] = otra.GetTool() if isinstance(otra, Salida) else otra
        return True

    def AddModifier(self, ide, tipo):
        m = Herramienta(self._comp, tipo, "%s%s" % (self._nombre, ide))
        viejo = self._val.pop(ide, None)
        self._conex[ide] = m
        if m._curva is None and viejo is not None:
            m._val["Text"] = viejo
        return True

    def SetKeyFrames(self, claves, reemplazar=False):
        if self._curva is None:
            return False
        if reemplazar:
            self._curva.claves = {}
        for t, v in (claves or {}).items():
            self._curva.poner(t, v.get(1, v.get(1.0)) if isinstance(v, dict) else v)
        return True

    def GetKeyFrames(self):
        return {t: {1: v} for t, v in (self._curva.claves if self._curva else {}).items()}

    def Delete(self):
        self._comp._quitar(self)
        return True


def _rehacer_herramienta():
    return Herramienta.__new__(Herramienta)


def _poner_estado(h, d):
    for k, v in d.items():
        object.__setattr__(h, k, v)


class Comp:
    def __init__(self, nombre, item=None):
        self._nombre, self._item, self._her, self._plantilla = nombre, item, [], ""

    def _plano(self):
        c = copy.copy(self)
        c._item = None
        return c

    @staticmethod
    def _de_plano(c, item):
        c._item = item
        for h in c._her:
            object.__setattr__(h, "_comp", c)
        return c

    def Lock(self):
        return True

    Unlock = StartUndo = EndUndo = Save = Render = lambda self, *a, **k: True

    def GetAttrs(self, clave=None):
        n = self._item._cuadros_comp() if self._item is not None else 1
        d = {"COMPN_RenderStart": 0, "COMPN_RenderEnd": n - 1, "COMPN_GlobalStart": 0, "COMPN_GlobalEnd": n - 1,
             "COMPN_CurrentTime": 0, "COMPS_Name": self._nombre, "COMPB_Modified": True}
        return d if clave is None else d.get(clave)

    def SetAttrs(self, _d):
        return True

    def FindTool(self, nombre):
        return next((h for h in self._her if h._nombre == nombre), None)

    def _libre(self, tipo):
        usados = {h._nombre for h in self._her}
        return next("%s%d" % (tipo, k) for k in range(1, 9999) if "%s%d" % (tipo, k) not in usados)

    def AddTool(self, tipo, _x=0, _y=0, *_a):
        h = Herramienta(self, tipo, self._libre({"TextPlus": "Text"}.get(tipo, tipo)))
        self._her.append(h)
        return h

    def GetToolList(self, _elegidas=False, tipo=None):
        return {i: h for i, h in enumerate([h for h in self._her if tipo in (None, h._tipo)], 1)}

    def _quitar(self, h):
        if h in self._her:
            self._her.remove(h)
        for x in self._her:
            for k in [k for k, v in x._conex.items() if v is h]:
                x._conex.pop(k)

    def BezierSpline(self, _d=None):
        return Herramienta(self, "BezierSpline", "Curva")

    def XYPath(self, _d=None):
        return Herramienta(self, "XYPath", "Camino")

    def __getattr__(self, nombre):
        if nombre.startswith("_"):
            raise AttributeError(nombre)
        h = self.FindTool(nombre)
        if h is not None:
            return h

        def no_esta(*_a, **_k):
            FALTAN["Comp.%s" % nombre] = FALTAN.get("Comp.%s" % nombre, 0) + 1
            return None
        return no_esta


class _Suyo(pickle.Unpickler):
    """Lee lo que guardó este módulo y nada más (los proyectos quedan en DATOS)."""

    def __init__(self, b):
        import io
        super().__init__(io.BytesIO(b))

    def find_class(self, modulo, nombre):
        if modulo.split(".")[-1] == "davinci_virtual" or (modulo, nombre) in (("builtins", "set"), ("copyreg", "_reconstructor"),
                                                                              ("builtins", "object")):
            return globals().get(nombre) or getattr(__import__(modulo), nombre)
        if modulo.split(".")[0] == "numpy" and nombre in ("scalar", "dtype", "ndarray", "_reconstruct"):
            import importlib
            return getattr(importlib.import_module(modulo), nombre)
        raise pickle.UnpicklingError("%s.%s no es de aquí" % (modulo, nombre))


# --- leer un comp escrito por Fusion (tabla de Lua) para los títulos que trae el molde
_TOKEN = re.compile(r'\s*(?:("(?:[^"\\]|\\.)*")|(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)|([A-Za-z_][\w.]*)|([{}\[\]=,()]))', re.S)


class _Tabla:
    def __init__(self, tipo=""):
        self.tipo, self.campos, self.lista = tipo, {}, []

    def get(self, k, d=None):
        return self.campos.get(k, d)


def _leer_lua(texto):
    toks, i = [], 0
    while True:
        m = _TOKEN.match(texto, i)
        if not m:
            break
        toks.append(m.groups())
        i = m.end()
    pos = [0]

    def ver(k=0):
        return toks[pos[0] + k] if pos[0] + k < len(toks) else (None, None, None, None)

    def cadena(s):
        s = s[1:-1]
        return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s, flags=re.S)

    def valor():
        s, n, ide, p = ver()
        if s is not None:
            pos[0] += 1
            return cadena(s)
        if n is not None:
            pos[0] += 1
            return float(n) if any(c in n for c in ".eE") else int(n)
        if p == "{":
            return tabla("")
        if ide is not None:
            pos[0] += 1
            if ide in ("true", "false", "nil"):
                return {"true": True, "false": False, "nil": None}[ide]
            if ver()[3] == "(":                      # ordered() { … }
                while ver()[3] != ")":
                    pos[0] += 1
                pos[0] += 1
            if ver()[3] == "{":
                return tabla(ide)
            return ide
        raise ValueError("comp raro en %d" % pos[0])

    def tabla(tipo):
        t = _Tabla(tipo)
        pos[0] += 1
        while ver()[3] != "}":
            if ver()[3] == ",":
                pos[0] += 1
                continue
            if ver()[3] == "[":
                pos[0] += 1
                k = valor()
                pos[0] += 2                          # ] =
                t.campos[k] = valor()
            elif ver()[2] is not None and ver(1)[3] == "=":
                k = ver()[2]
                pos[0] += 2
                t.campos[k] = valor()
            else:
                t.lista.append(valor())
            if ver() == (None, None, None, None):
                break
        pos[0] += 1
        return t
    return valor()


def _comp_de_texto(texto, nombre, item, plantilla=""):
    c = Comp(nombre, item)
    c._plantilla = plantilla
    raiz = _leer_lua(texto)
    fuentes = []

    def sacar(t, dentro=False):
        for n, h in t.campos.items():
            if not isinstance(h, _Tabla) or not h.tipo:
                continue
            obj = Herramienta(c, h.tipo, str(n))
            object.__setattr__(obj, "_dentro", dentro)
            c._her.append(obj)
            if isinstance(h.get("KeyFrames"), _Tabla) and obj._curva is not None:
                for f, v in h.get("KeyFrames").campos.items():
                    if isinstance(v, _Tabla) and v.lista:
                        obj._curva.poner(_num(f), v.lista[0])
            for k, v in (h.get("Inputs").campos if isinstance(h.get("Inputs"), _Tabla) else {}).items():
                if not isinstance(v, _Tabla) or v.tipo != "Input":
                    continue
                if v.get("SourceOp"):
                    fuentes.append((obj, k, v.get("SourceOp")))
                if v.get("Expression"):
                    obj._expr[k] = v.get("Expression")
                x = v.get("Value")
                if isinstance(x, _Tabla):
                    if x.tipo in ("", "FuID") and x.lista:
                        x = x.lista[0] if x.tipo == "FuID" else {i: y for i, y in enumerate(x.lista, 1)}
                    elif x.tipo == "Number":
                        x = x.get("Value")
                    else:
                        x = None
                if x is not None:
                    obj._val[k] = x
            if isinstance(h.get("Tools"), _Tabla):   # una macro: sus herramientas de dentro también cuentan
                sacar(h.get("Tools"), True)
    if isinstance(raiz, _Tabla):
        sacar(raiz)
    por_nombre = {h._nombre: h for h in c._her}
    for obj, k, n in fuentes:
        if n in por_nombre:
            obj._conex[k] = por_nombre[n]
    # las curvas y los modificadores no son herramientas sueltas para quien recorre la composición
    c._her = [h for h in c._her if h._tipo not in ("BezierSpline", "LUTBezier", "XYPath", "PolyPath", "StyledTextFollower",
                                                  "AnimCurves", "AnimCurvesModifier", "Calculation", "Expression")]
    return c


# ------------------------------------------------------------------ el molde: las líneas «TRAILER XV - *» del .drp
_MOLDE = {"clave": None, "lineas": None}


def _campo(x, etiqueta):
    m = re.search(r"<%s>(.*?)</%s>" % (etiqueta, etiqueta), x, re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def _entero(x):
    try:
        return int(float((x or "0").split("|")[0]))
    except ValueError:
        return 0


def _varint(b, i):
    v = s = 0
    while True:
        c = b[i]
        i += 1
        v |= (c & 127) << s
        s += 7
        if c < 128:
            return v, i


def _proto(b):
    """[(campo, valor)] de un mensaje de Protocol Buffers, sin su esquema (lo de dentro, igual si se deja leer)."""
    import struct
    out, i = [], 0
    while i < len(b):
        k, i = _varint(b, i)
        f, t = k >> 3, k & 7
        if t == 0:
            v, i = _varint(b, i)
        elif t == 1:
            v, i = struct.unpack("<d", b[i:i + 8])[0], i + 8
        elif t == 5:
            v, i = struct.unpack("<f", b[i:i + 4])[0], i + 4
        elif t == 2:
            n, i = _varint(b, i)
            v, i = b[i:i + n], i + n
            if len(v) < n:
                raise ValueError("cortado")
            try:
                v = _proto(v)
            except Exception:
                pass
        else:
            raise ValueError("tipo %d" % t)
        out.append((f, v))
    return out


# lo que DaVinci guarda de cada clip en EffectFiltersBA: número -> propiedad (sacado comparando .drp con lo que dice la API;
# Pan y Tilt van en anchos y altos de la línea)
_AJUSTES_DRP = {1: "Opacity", 40: "Pan", 41: "Tilt", 42: "ZoomX", 43: "ZoomY", 47: "RotationAngle", 95: "AudioVolume", 97: "FadeIn", 98: "FadeOut",
                137: "FadeIn", 138: "FadeOut"}


def _ajustes_xml(c):
    """{propiedad: valor} de un clip del .drp (zoom, sitio, volumen, fundidos y el nombre que le puso la persona)."""
    h = _campo(c, "EffectFiltersBA")
    out = {}
    if not h:
        return out
    try:
        b = bytes.fromhex(h)[8:]
        if b[:1] == b"\x81":
            from compression import zstd
            b = zstd.decompress(b[1:])
        else:
            b = b[1:]
        for _f, grupo in _proto(b):
            for f, x in grupo if isinstance(grupo, list) else ():
                if f != 9 or not isinstance(x, list):
                    continue
                d = {}
                for k, v in x:
                    d.setdefault(k, v)
                v = d.get(3)
                while isinstance(v, list) and v:
                    v = v[0][1]
                if d.get(1) == 5 and isinstance(v, bytes):
                    out["nombre"] = v.decode("utf-8", "replace")
                elif d.get(1) in _AJUSTES_DRP and isinstance(v, float):
                    out[_AJUSTES_DRP[d[1]]] = v
    except Exception:
        pass
    return out


def _comps_xml(c):
    """[(texto de las herramientas, id de la plantilla de Fusion)] de un clip del .drp (dos capas comprimidas)."""
    out = []
    for b in re.findall(r"<CompositionBA>([0-9a-fA-F]+)</CompositionBA>", c):
        try:
            t = zlib.decompress(bytes.fromhex(b)[4:])
            i = t.find(b"Compressed = true, }")
            j = next(k for k in range(i + 20, i + 80) if t[k:k + 1] == b"\x78" and _abre(t[k:]))
            cab = t[t.find(b"Composition {"):i].decode("utf-8", "replace")
            m = re.search(r'TEMPLATE_ID = "([^"]*)"', cab)
            out.append((_abre(t[j:]).decode("utf-8", "replace"), m.group(1) if m else ""))
        except Exception:
            continue
    return out


def _abre(b):
    try:
        return zlib.decompressobj().decompress(b)
    except zlib.error:
        return None


def _leer_molde(drp):
    """{línea: {"pistas": [(tipo, nombre, [clips])]}} del .drp (un zip con un XML por línea)."""
    import pistas_molde
    out, hay = {}, {}
    with zipfile.ZipFile(drp) as z:
        nombres, carpetas = {}, []
        for n in z.namelist():
            if n.endswith("MpFolder.xml"):
                x = z.read(n).decode("utf-8", "replace")
                p = [re.sub(r"^\d+_", "", q) for q in n.split("/")[2:-1]]
                carpetas.append((p, [_campo(b, "Name") for b in re.findall(r"<Sm2MpFolder DbId.*?</Sm2MpFolder>", x, re.S)][:1]))
                for b in re.findall(r"<Sm2MpTimelineClip DbId.*?</Sm2MpTimelineClip>", x, re.S):
                    for s in re.findall(r"<Sm2Sequence DbId=\"([0-9a-f-]+)\"", b):
                        nombres[s] = _campo(b, "Name")
        for n in z.namelist():
            if not n.startswith("SeqContainer/"):
                continue
            x = z.read(n).decode("utf-8", "replace")
            nombre = next((nombres[s] for s in re.findall(r"<Sequence>([0-9a-f-]+)</Sequence>", x) if s in nombres), None)
            if not nombre:
                continue
            pistas = []
            for p in re.findall(r"<Sm2TiTrack DbId.*?</Sm2TiTrack>", x, re.S):
                tipo = _campo(re.sub(r"<Items>.*</Items>", "", p, flags=re.S), "Type")
                suyo = re.findall(r"<UserDefinedName>(.*?)</UserDefinedName>", p)
                clips = []
                for c in re.findall(r"<Sm2Ti\w*Clip DbId.*?</Sm2Ti\w*Clip>", p, re.S):
                    d = {"nombre": _campo(c, "Name"), "ini": _entero(_campo(c, "Start")), "dura": _entero(_campo(c, "Duration")),
                         "desde": _entero(_campo(c, "In")), "ruta": pistas_molde._en_disco(_campo(c, "MediaFilePath"), hay),
                         "que": _campo(c, "PrettyType"), "comps": _comps_xml(c), "ajustes": _ajustes_xml(c),
                         "apagado": bool(_entero(_campo(c, "Flags")) & 2)}         # (COMPROBADO en DaVinci: el segundo «MIS XV»)
                    clips.append(d)
                if tipo in ("0", "1"):
                    pistas.append(("audio" if tipo == "1" else "video", html.unescape(suyo[-1]) if suyo else "", clips))
            out[nombre] = {"pistas": pistas}
        out["_carpetas"] = [p for p, _ in carpetas]
    return out


def _molde():
    clave = (rutas.PLANTILLAS_DRP, os.path.getmtime(rutas.PLANTILLAS_DRP))
    if _MOLDE["clave"] != clave:
        _MOLDE.update(clave=clave, lineas=_leer_molde(rutas.PLANTILLAS_DRP))
    return _MOLDE["lineas"]


def _poner_molde(proy):
    """Las carpetas, la música, los efectos y las 4 líneas de molde en un proyecto nuevo."""
    m = _molde()
    pool = proy._pool

    def carpeta(partes):
        f = pool._raiz
        for p in partes:
            f = next((s for s in f._sub if s._nombre == p), None) or pool.AddSubFolder(f, p)
        return f
    for partes in sorted(m.get("_carpetas") or []):
        carpeta(partes)
    try:
        with open(os.path.join(rutas.RECURSOS, "plantillas_marcadores.json"), encoding="utf-8") as f:
            marcas = json.load(f)
    except (OSError, ValueError):
        marcas = {}
    clips = {}

    def de_pool(ruta, musica):
        k = os.path.normcase(ruta)
        if k not in clips:
            c = MediaPoolItem(ruta, proy)
            clips[k] = c
            carpeta(["05 MUSICA"] if musica else ["06 EFECTOS"])._clips.append(c)
        return clips[k]
    destino = carpeta(["01 PLANTILLAS"])
    for nombre, d in m.items():
        if nombre.startswith("_"):
            continue
        tl = Timeline(nombre, proy)
        for tipo, npista, lista in d["pistas"]:
            p = Pista(npista or "%s %d" % (tipo.capitalize(), len(tl._pistas[tipo]) + 1))
            tl._pistas[tipo].append(p)
            for c in lista:
                if tipo == "audio":
                    if not c["ruta"] or not os.path.isfile(c["ruta"]):
                        continue
                    x = TimelineItem(tl, p, "audio", c["ini"], c["dura"], de_pool(c["ruta"], npista.upper().startswith("MUSICA")),
                                     c["desde"], c["nombre"])
                else:
                    plant = c["comps"][0][1] if c["comps"] else ""
                    corto = plant.split("/")[-1] if plant else ""
                    n = corto if corto and c["nombre"] in ("Fusion Title", "Fusion Generator", "") else c["nombre"]
                    x = TimelineItem(tl, p, "video", c["ini"], c["dura"], None, 0.0, n, "generator",
                                     max(TITULO_CUADROS, c["dura"] + c["desde"]) if c["desde"] < 10000 else SIN_FIN)
                    x._s0 = float(c["desde"]) if c["desde"] < 10000 else 0.0
                    x._que = c["que"]
                    for texto, ide in c["comps"]:
                        try:
                            x._comps.append(_comp_de_texto(texto, "Composition %d" % (len(x._comps) + 1), x, ide))
                        except Exception:
                            continue
                w, a = tl._tam()
                for k, v in (c.get("ajustes") or {}).items():
                    if k == "nombre":
                        x._nombre = v if x._nombre in ("Adjustment Clip", "") else x._nombre
                    elif k in ("FadeIn", "FadeOut"):
                        x._fundidos[k] = int(round(v))
                    else:
                        x.SetProperty(k, v * w if k == "Pan" else v * a if k == "Tilt" else v)
                if c.get("apagado"):
                    x.SetClipEnabled(False)
                p.items.append(x)
            p.ordenar()
        for f, mk in ((marcas.get(nombre) or {}).get("marcadores") or {}).items():
            tl._marcas[int(f)] = {"color": mk.get("color"), "name": mk.get("name"), "note": mk.get("note") or "",
                                  "duration": mk.get("duration") or 1, "customData": ""}
        proy._lineas.append(tl)
        destino._clips.append(tl._mpi)
    proy._abierta = next((t for t in proy._lineas), None)
    pool._actual = pool._raiz
    _guardar_sonda()


# ------------------------------------------------------------------ proyecto, administrador y el programa
class Project(_Base):
    def __init__(self, nombre):
        super().__init__()
        self._nombre = nombre
        self._ajustes = {"timelineFrameRate": 24.0, "timelineResolutionWidth": "1920", "timelineResolutionHeight": "1080",
                         "timelineInputResMismatchBehavior": "scaleToFit"}
        self._pool = MediaPool(self)
        self._lineas, self._abierta, self._grupos = [], None, []
        self._cola, self._render, self._preajuste = [], {}, "H.265 Master"

    def __getstate__(self):
        d = dict(self.__dict__)
        d["_corre"] = d["_parar"] = None             # el render en marcha no se guarda
        return d

    def GetName(self):
        return self._nombre

    def SetName(self, n):
        self._nombre = n
        return True

    def GetMediaPool(self):
        return self._pool

    def GetTimelineCount(self):
        return len(self._lineas)

    def GetTimelineByIndex(self, k):
        return self._lineas[int(k) - 1] if 1 <= int(k) <= len(self._lineas) else None

    def GetCurrentTimeline(self):
        return self._abierta

    def SetCurrentTimeline(self, tl):
        if tl not in self._lineas:
            return False
        self._abierta = tl
        return True

    def GetSetting(self, clave=None):
        return dict(self._ajustes) if clave is None else self._ajustes.get(clave, "")

    def SetSetting(self, clave, valor):
        self._ajustes[clave] = valor
        return True

    def GetColorGroupsList(self):
        return list(self._grupos)

    def AddColorGroup(self, n):
        g = ColorGroup(n)
        self._grupos.append(g)
        return g

    def DeleteColorGroup(self, g):
        if g in self._grupos:
            self._grupos.remove(g)
        return True

    def RefreshLUTList(self):
        return True

    def GetGallery(self):
        return None

    def GetSmartReframeStatus(self):
        return {}

    # --- entrega
    def GetRenderPresetList(self):
        return ["H.265 Master", "TRAILER AUTOMATICO 1080p", "TRAILER AUTOMATICO 4K"]

    def LoadRenderPreset(self, n):
        self._preajuste = n
        return True

    def GetCurrentRenderFormatAndCodec(self):
        return {"format": "mov", "codec": "H265"}

    def SetCurrentRenderFormatAndCodec(self, *_a):
        return True

    def GetRenderFormats(self):
        return {"QuickTime": "mov", "MP4": "mp4"}

    def GetRenderCodecs(self, _f):
        return {"H.265": "H265"}

    def SetRenderSettings(self, d):
        self._render.update(d or {})
        return True

    def AddRenderJob(self):
        tl = self._abierta
        if tl is None:
            return ""
        w, h = tl._tam()
        r = self._render
        st = tl.GetStartFrame()
        nombre = str(r.get("CustomName") or tl._nombre)
        j = {"JobId": _uid(), "RenderJobName": "Job %d" % (len(self._cola) + 1), "TimelineName": tl._nombre,
             "TargetDir": r.get("TargetDir") or rutas.SALIDA, "OutputFilename": nombre + ".mov", "IsExportVideo": True,
             "IsExportAudio": True, "FormatWidth": int(r.get("FormatWidth") or w), "FormatHeight": int(r.get("FormatHeight") or h),
             "FrameRate": "%g" % tl._fps(), "MarkIn": int(r.get("MarkIn", st)), "MarkOut": int(r.get("MarkOut", tl.GetEndFrame() - 1)),
             "PresetName": self._preajuste, "VideoFormat": "mov", "VideoCodec": "H265"}
        if (j["FormatWidth"] > j["FormatHeight"]) != (w > h):     # (la cola guarda lo de la línea, no lo del preajuste)
            j["FormatWidth"], j["FormatHeight"] = w, h
        self._cola.append(j)
        self._estados()[j["JobId"]] = {"JobStatus": "Ready", "CompletionPercentage": 0}
        try:
            guardar_linea(tl, trabajo=j)
        except Exception as ex:
            decir("Aviso: no se guardó la línea neutra de %s (%s)" % (tl._nombre, ex))
        return j["JobId"]

    def _estados(self):
        if not isinstance(self.__dict__.get("_estado"), dict):
            self._estado = {}
        return self._estado

    def GetRenderJobList(self):
        return [dict(j) for j in self._cola]

    def DeleteRenderJob(self, ide):
        antes = len(self._cola)
        self._cola = [j for j in self._cola if j["JobId"] != ide]
        return len(self._cola) < antes

    def DeleteAllRenderJobs(self):
        self._cola = []
        return True

    def GetRenderJobStatus(self, ide):
        return dict(self._estados().get(ide) or {})

    def StartRendering(self, *ids, **_k):
        lista = ids[0] if ids and isinstance(ids[0], (list, tuple)) else [x for x in ids if isinstance(x, str)]
        trabajos = [j for j in self._cola if not lista or j["JobId"] in lista]
        if not trabajos or self.IsRenderingInProgress():
            return False
        for j in trabajos:
            self._estados()[j["JobId"]] = {"JobStatus": "Ready", "CompletionPercentage": 0}
        self._parar = threading.Event()
        self._corre = threading.Thread(target=self._renderizar, args=(trabajos,), daemon=True, name="motor propio")
        self._corre.start()
        return True

    def _renderizar(self, trabajos):
        import motor_propio
        for n, j in enumerate(trabajos, 1):
            e = self._estados()[j["JobId"]]
            if self._parar.is_set():
                e.update(JobStatus="Cancelled")
                continue
            e.update(JobStatus="Rendering", CompletionPercentage=0)
            t0 = time.time()
            try:
                tl = next(t for t in self._lineas if t._nombre == j["TimelineName"])
                linea = guardar_linea(tl, trabajo=j)
                salida = os.path.join(j["TargetDir"], j["OutputFilename"])
                motor_propio.hacer(linea, salida, lambda p, e=e: e.update(CompletionPercentage=int(p)), self._parar.is_set, decir,
                                   (n, len(trabajos)))
                e.update(JobStatus="Complete", CompletionPercentage=100, TimeTakenToRenderInMs=int((time.time() - t0) * 1000))
            except Exception as ex:
                if self._parar.is_set():
                    e.update(JobStatus="Cancelled")
                else:
                    import traceback
                    traceback.print_exc()
                    e.update(JobStatus="Failed", Error=str(ex)[:300])

    def StopRendering(self):
        if self.__dict__.get("_parar") is not None:
            self._parar.set()
        return True

    def IsRenderingInProgress(self):
        h = self.__dict__.get("_corre")
        return bool(h is not None and h.is_alive())


def _carpeta_proyectos():
    c = os.path.join(rutas.DATOS, "editor_propio")
    os.makedirs(c, exist_ok=True)
    return c


class ProjectManager(_Base):
    """Los proyectos viven en DATOS/editor_propio/<carpeta>/<nombre>.trailer (uno por evento, como en DaVinci)."""

    def __init__(self):
        super().__init__()
        self._abierto, self._donde = None, ""

    def _dir(self):
        d = os.path.join(_carpeta_proyectos(), self._donde) if self._donde else _carpeta_proyectos()
        return d

    def _ruta(self, nombre):
        return os.path.join(self._dir(), rutas.limpiar_nombre(nombre) + ".trailer")

    def GetCurrentProject(self):
        return self._abierto

    def GetProjectListInCurrentFolder(self):
        try:
            hay = [os.path.splitext(f)[0] for f in sorted(os.listdir(self._dir())) if f.endswith(".trailer")]
        except OSError:
            hay = []
        if not self._donde:
            hay.append("EVENTOS CINEMA")             # el molde de siempre: existe aunque nunca se haya guardado
        return hay

    GetProjectsInCurrentFolder = GetProjectListInCurrentFolder

    def GetFolderListInCurrentFolder(self):
        try:
            return [f for f in sorted(os.listdir(self._dir())) if os.path.isdir(os.path.join(self._dir(), f))]
        except OSError:
            return []

    def GotoRootFolder(self):
        self._donde = ""
        return True

    GotoParentFolder = GotoRootFolder

    def OpenFolder(self, n):
        if not os.path.isdir(os.path.join(_carpeta_proyectos(), n)):
            return False
        self._donde = n
        return True

    def CreateFolder(self, n):
        os.makedirs(os.path.join(_carpeta_proyectos(), n), exist_ok=True)
        return True

    def CreateProject(self, nombre, *_a):
        if os.path.exists(self._ruta(nombre)):
            return None
        self._abierto = Project(nombre)
        self.SaveProject()
        return self._abierto

    def ImportProject(self, ruta, nombre=None):
        nombre = nombre or os.path.splitext(os.path.basename(ruta))[0]
        if os.path.exists(self._ruta(nombre)):
            return False
        p = Project(nombre)
        if os.path.normcase(ruta) == os.path.normcase(rutas.PLANTILLAS_DRP):
            _poner_molde(p)
        else:
            try:
                p = self._leer(ruta)
                p._nombre = nombre
            except Exception:
                return False
        self._escribir(p, self._ruta(nombre))
        return True

    @staticmethod
    def _escribir(p, ruta):
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        tope = sys.getrecursionlimit()
        sys.setrecursionlimit(max(tope, 20000))
        try:
            b = zlib.compress(pickle.dumps(p, protocol=4), 1)
        finally:
            sys.setrecursionlimit(tope)
        with open(ruta + ".tmp", "wb") as f:
            f.write(b)
        os.replace(ruta + ".tmp", ruta)

    @staticmethod
    def _leer(ruta):
        with open(ruta, "rb") as f:
            return _Suyo(zlib.decompress(f.read())).load()

    def LoadProject(self, nombre):
        if self._abierto is not None and self._abierto._nombre == nombre:
            return self._abierto
        r = self._ruta(nombre)
        if os.path.exists(r):
            try:
                self._abierto = self._leer(r)
                return self._abierto
            except Exception as ex:
                decir("Aviso: el proyecto %s no se pudo abrir (%s)" % (nombre, ex))
                return None
        if nombre == "EVENTOS CINEMA":
            self._abierto = Project(nombre)
            _poner_molde(self._abierto)
            return self._abierto
        return None

    def SaveProject(self):
        p = self._abierto
        if p is None:
            return False
        if p._nombre != "EVENTOS CINEMA":
            self._escribir(p, self._ruta(p._nombre))
        return True

    def CloseProject(self, p):
        if self._abierto is p:
            self._abierto = None
        return True

    def DeleteProject(self, nombre):
        r = self._ruta(nombre)
        if not os.path.exists(r) or (self._abierto is not None and self._abierto._nombre == nombre):
            return False
        os.remove(r)                                 # (es nuestro: la línea armada de antes, que se rehace)
        return True

    def ExportProject(self, nombre, ruta, *_a):
        p = self._abierto if self._abierto is not None and self._abierto._nombre == nombre else None
        if p is None:
            return False
        try:
            self._escribir(p, ruta)
            return True
        except OSError:
            return False

    def GetCurrentDatabase(self):
        return {"DbType": "Disk", "DbName": "EVENTOS"}

    def GetDatabaseList(self):
        return [self.GetCurrentDatabase()]

    def SetCurrentDatabase(self, _d):
        return True


class Resolve(_Base):
    def __init__(self):
        super().__init__()
        self._pm, self._pagina = ProjectManager(), "edit"

    def GetProjectManager(self):
        return self._pm

    def GetMediaStorage(self):
        return None

    def OpenPage(self, p):
        self._pagina = p
        return True

    def GetCurrentPage(self):
        return self._pagina

    def GetProductName(self):
        return "Tráiler automático (editor propio)"

    def GetVersion(self):
        return list(VERSION)

    def GetVersionString(self):
        return "21.2.1.propio"

    def GetEffectsList(self, *_a):
        return [{"category": "ofx", "name": "Relleno", "id": "propio/Relleno"}]

    def ImportRenderPreset(self, _r):
        return True

    def Fusion(self):
        return None

    def Quit(self):
        return True


def _constantes():
    grupos = (("RETIME_", "USE_PROJECT NEAREST FRAME_BLEND OPTICAL_FLOW"),
              ("MOTION_EST_", "USE_PROJECT STANDARD_FASTER STANDARD_BETTER ENHANCED_FASTER ENHANCED_BETTER SPEED_WARP_FASTER "
                              "SPEED_WARP_BETTER METAL"),
              ("SCALE_", "USE_PROJECT CROP FIT FILL STRETCH"),
              ("DYNAMIC_ZOOM_EASE_", "LINEAR IN OUT IN_AND_OUT"),
              ("COMPOSITE_", "NORMAL ADD SUBTRACT DIFF MULTIPLY SCREEN OVERLAY HARDLIGHT SOFTLIGHT DARKEN LIGHTEN COLOR_DODGE "
                             "COLOR_BURN EXCLUSION HUE SATURATE COLORIZE LUMA_MASK DIVIDE LINEAR_DODGE LINEAR_BURN LINEAR_LIGHT "
                             "VIVID_LIGHT PIN_LIGHT HARD_MIX LIGHTER_COLOR DARKER_COLOR FOREGROUND ALPHA INVERTED_ALPHA LUM "
                             "INVERTED_LUM"),
              ("DIALOGUE_LEVELER_MODE_", "ALLOW_WIDER_DYNAMICS OPTIMIZE_MODERATE_LEVELS MORE_LIFT_FOR_LOW_LEVELS "
                                         "LIFT_SOFT_WHISPERY_SOURCES"),
              ("EXPORT_", "AAF DRT EDL FCP_7_XML FCPXML_1_8 FCPXML_1_9 FCPXML_1_10 HDR_10_PROFILE_A HDR_10_PROFILE_B TEXT_CSV "
                          "TEXT_TAB DOLBY_VISION_VER_2_9 DOLBY_VISION_VER_4_0 DOLBY_VISION_VER_5_1 OTIO ALE ALE_CDL NONE"))
    for pre, nombres in grupos:
        for k, n in enumerate(nombres.split()):
            setattr(Resolve, pre + n, k)


_constantes()
_RESOLVE = {"r": None}


def scriptapp(_nombre="Resolve"):
    if _RESOLVE["r"] is None:
        _RESOLVE["r"] = Resolve()
    return _RESOLVE["r"]


# ------------------------------------------------------------------ la línea neutra (docs/LINEA.md)
MODOS = {5: "pantalla", 1: "suma", 4: "multiplica"}
DE_PISTA = (("VOZ", "voz"), ("MUSICA", "musica"), ("AMBIENTE", "ambiente"), ("SFX", "sfx"))


def _pares(d):
    """Las claves de una curva sin las que sobran: las que caen en la recta de sus vecinas (a menos de una milésima)."""
    ks = sorted(d.items())
    if len(ks) < 3:
        return ks
    out = [ks[0]]
    for (a, b, c) in zip(ks, ks[1:], ks[2:]):
        p = out[-1]
        rec = p[1] + (c[1] - p[1]) * (b[0] - p[0]) / float(c[0] - p[0])
        if abs(rec - b[1]) > 1e-3 * max(1.0, abs(b[1]) * 0.02):
            out.append(b)
    return out + [ks[-1]]


def _cadena(comp):
    """Las herramientas que recorre la imagen de MediaIn a MediaOut (en ese orden), o [] si no hay una cadena simple."""
    mo = next((h for h in comp._her if h._tipo == "MediaOut"), None)
    out, h = [], mo._conex.get("Input") if mo is not None else None
    while h is not None and h._tipo != "MediaIn" and len(out) < 40:
        out.append(h)
        h = h._conex.get("Input") or h._conex.get("Background")
    return out[::-1]


def _de_transform(h, t, w, a):
    """(zoom, x, y, giro) de un Transform de Fusion en el cuadro t, en píxeles de una imagen w x a."""
    c = h.GetInput("Center", t) or {1: 0.5, 2: 0.5}
    z = h.GetInput("Size", t)
    g = h.GetInput("Angle", t)
    return (1.0 if z is None else float(z), (float(c.get(1, 0.5)) - 0.5) * w, (float(c.get(2, 0.5)) - 0.5) * a,
            0.0 if g is None else float(g))


def _juntar(a, b):
    """Primero a y luego b, los dos (zoom, x, y, giro contra el reloj, y hacia arriba)."""
    ang = math.radians(b[3])
    x = a[1] * math.cos(ang) - a[2] * math.sin(ang)
    y = a[1] * math.sin(ang) + a[2] * math.cos(ang)
    return a[0] * b[0], b[1] + b[0] * x, b[2] + b[0] * y, a[3] + b[3]


def _textos_de(comp):
    """[(texto, entradas)] de las líneas de texto que enseña un comp (TextPlus, MultiText o un título de pack)."""
    out = []
    for h in comp._her:
        if h._tipo == "TextPlus":
            t = h.GetInput("StyledText")
            if isinstance(t, str) and t.strip():
                out.append(("texto", h, t))
        elif h._tipo == "MultiText":
            for k in range(1, 9):
                t = h.GetInput("Text%d.StyledText" % k)
                if isinstance(t, str) and t.strip():
                    out.append(("multi%d" % k, h, t))
    return out


# Los títulos de pack que trae el molde, como se ven en los videos de DaVinci (25-dic, MEDIDO cuadro a cuadro en la boda 62, en 16:9 y 9:16):
# las letras entran entre esos cuadros, en ese orden, y se quedan enteras hasta el corte
DEL_MOLDE = {"title 01": {"aparece": [12, 26], "letras": "centro"},            # «NUESTRA BODA»
             "title 04": {"aparece": [4, 27], "letras": "izquierda"}}          # las frases


def _por_el_titulo(comp, h, x, y):
    """(cuánto se agranda, x, y) de un texto al pasar por lo que un título de pack tiene entre él y la salida: mezclas y transformaciones."""
    s = 1.0
    for _ in range(60):
        q, por = next(((q, k) for q in comp._her for k, v in q._conex.items() if v is h and k in (
            "Foreground", "Background", "Input", "Source", "Keyframes")), (None, None))
        if q is None or q._tipo == "MediaOut":
            break
        if (q._tipo == "Merge" and por == "Foreground") or (q._tipo == "Transform" and por == "Input"):
            z, c = _num(q.GetInput("Size"), 1.0) or 1.0, q.GetInput("Center") or {}
            p = (q.GetInput("Pivot") if q._tipo == "Transform" else None) or {}
            x = _num(c.get(1), 0.5) + (x - _num(p.get(1), 0.5)) * z
            y = _num(c.get(2), 0.5) + (y - _num(p.get(2), 0.5)) * z
            s *= z
        h = q
    return s, x, y


def _texto_neutro(que, h, texto, x, st, comp, w, a, z, tx, ty):
    """Un texto de la línea a partir de su herramienta de Fusion. En Text+ el tamaño va contra el ANCHO del cuadro."""
    import letra_cabe as letra
    import textos_propios
    pre = "Text%s." % que[5:] if que.startswith("multi") else ""

    def en(k, d=None, t=None):
        v = h.GetInput(pre + k, t)
        return d if v is None else v
    c = en("Center") or {1: 0.5, 2: 0.5}
    fin = max(1, x._dura)
    tam = float(en("Size", 0.08)) * float(en("LayoutSize", 1.0) if pre else 1.0)
    estilo = textos_propios.estilo_de(h, que, comp, x, fin)
    # la distancia a la cámara de un MultiText agranda la letra y la separa del centro; los espacios y renglones vacíos que la
    # persona dejó en el texto lo corren (COMPROBADO contra el crédito del de 30 min de DaVinci: mismo ancho y mismo sitio)
    cerca = float((estilo.get("detalle") or {}).pop("cerca", None) or 1.0)
    pack = str(comp._plantilla or "").lower() if not pre else ""
    suyo = next((dict(v) for k, v in DEL_MOLDE.items() if k in pack), None)
    crece, cx, cy, lienzo = 1.0, _num(c.get(1), 0.5), _num(c.get(2), 0.5), a
    if pack:
        crece, cx, cy = _por_el_titulo(comp, h, cx, cy)
        caja = next((q for q in comp._her if q._tipo == "Letterbox"), None)
        if caja is not None and a > w:               # su diseño es 16:9: en un vertical cabe a lo ancho o, en modo llenar, a lo alto
            lienzo = w * 9.0 / 16.0
            if int(_num(caja.GetInput("Mode"))) == 1:
                crece, lienzo = crece * a / lienzo, float(a)
    fuente, peso = str(en("Font", "Open Sans")), str(en("Style", "Regular"))
    cuerpo = tam * w * z * crece * (textos_propios.CUERPO * cerca if pre else letra.cuerpo_de(fuente, peso))
    corre_x = 0.13 * cuerpo * ((len(texto) - len(texto.lstrip(" "))) - (len(texto) - len(texto.rstrip(" ")))) if pre else 0.0
    corre_y = 0.664 * cuerpo * (len(texto) - len(texto.rstrip("\n"))) if pre else 0.0
    d = {"id": h._id if hasattr(h, "_id") else "%s-%s" % (x._id[:8], que + h._nombre), "clip": x._id, "desde": x._ini - st,
         "dura": x._dura, "texto": texto.strip("\n") if not pre else texto.strip(),
         "fuente": fuente, "peso": peso, "tam": round(cuerpo, 2),
         "color": "#%02X%02X%02X" % tuple(int(round(255 * min(1.0, max(0.0, float(en(k, 1.0)))))) for k in ("Red1", "Green1", "Blue1")),
         "x": round(0.5 + (cx - 0.5) * z * cerca + (tx + corre_x) / w, 5),
         "y": round(0.5 - (cy - 0.5) * z * cerca * lienzo / a - (ty + corre_y) / a + (0.0 if pre else letra.cae(fuente, peso) * cuerpo / a), 5),
         "entra": x._fundidos["FadeIn"], "sale": x._fundidos["FadeOut"]}
    (estilo.get("detalle") or {}).pop("agranda", None)       # (lo que esa letra salía de más ya va en su cuerpo: letra_cabe.cuerpo_de)
    d.update(estilo)
    if suyo:
        d.update(estilo="titulo", entra=d["entra"] or 1, sale=d["sale"] or 1,
                 detalle=dict(d.get("detalle") or {}, aparece=suyo["aparece"], letras=suyo["letras"]))
        return d
    menor = textos_propios.MINIMO.get(d["estilo"], (0, 0))[1 if a > w else 0] * w
    if d["tam"] < menor:                             # más grande para que se lea, pero sin pasarse del ancho (25-dic, un lugar largo: 116 %)
        det = d.get("detalle") or {}
        lleno = letra.cuerpos(d["texto"], fuente, peso, max(det.get("espacio") or [1.0])) * menor / w
        d["tam"] = round(max(d["tam"], menor * min(1.0, letra.TOPE / max(1e-6, lleno * float(det.get("crece") or 1.0)))), 2)
    return d


def linea_de(tl, evento=None, trabajo=None):
    """La línea neutra de una Timeline de este DaVinci (docs/LINEA.md)."""
    st, fps = tl.GetStartFrame(), tl._fps()
    w, a = tl._tam()
    if evento is None:
        evento = tl._nombre.split(" - ")[0]
    out = {"v": 1, "nombre": tl._nombre, "evento": evento, "fps": fps, "ancho": w, "alto": a, "cuadros": tl.GetEndFrame() - st,
           "clips": [], "transiciones": [], "textos": [], "audio": [], "marcas": [],
           "pistas": {t: [p.nombre for p in tl._pistas[t]] for t in ("video", "audio")}}
    if trabajo:
        out["cuadros"] = min(out["cuadros"], int(trabajo["MarkOut"]) + 1 - st) if out["cuadros"] else 0
        out["entrega"] = {"nombre": trabajo["OutputFilename"], "carpeta": trabajo["TargetDir"], "desde": int(trabajo["MarkIn"]) - st,
                          "hasta": int(trabajo["MarkOut"]) + 1 - st, "ancho": trabajo["FormatWidth"], "alto": trabajo["FormatHeight"]}
    if any(tl._franjas.get(k) for k in ("Top", "Bottom")):
        out["franjas"] = [float(tl._franjas.get("Top") or 0) / a, float(tl._franjas.get("Bottom") or 0) / a]
    for np, p in enumerate(tl._pistas["video"], 1):
        if not p.activa:
            continue
        for x in p.items:
            if x._tipo == "transition":
                out["transiciones"].append(_transicion_neutra(x, np, st))
            elif x._habil:
                _clip_neutro(out, x, np, st, w, a, fps)
    for np, p in enumerate(tl._pistas["audio"], 1):
        if not p.activa:
            continue
        nombre = p.nombre.upper()
        de = next((v for k, v in DE_PISTA if k in nombre), "sfx")
        for x in p.items:
            if x._tipo == "transition" or not x._habil or x._mpi is None:
                continue
            f = x._mpi._fps()
            d = {"id": x._id, "pista": np, "desde": x._ini - st, "dura": x._dura, "ruta": x._mpi._ruta,
                 "en_s": round(x._s0 / f, 5), "velocidad": round(x._vel, 5), "db": round(_num(x.GetProperty("AudioVolume")), 2),
                 "entra": x._fundidos["FadeIn"], "sale": x._fundidos["FadeOut"], "de": de}
            lim = x.GetVoiceIsolationState()
            d["limpia"] = lim["amount"] if lim["isEnabled"] else int(getattr(p, "aislar", 0) or 0)
            if x._props.get("AudioDialogueLevelerEnabled"):
                d["pareja"] = True
            if x._props.get("_canales"):
                d["canales"] = x._props["_canales"]
            out["audio"].append({k: v for k, v in d.items() if v not in (0, "", None) or k in ("pista", "desde", "en_s", "db")})
    # el destello del programa (sin los packs) en un cambio de capítulo lavaba la imagen entera: MEDIDO, la luz subía un 80 % y con el del
    # pack, en DaVinci, un 10 %. Más suave, se nota el cambio y se sigue viendo la toma
    for c in out["clips"]:
        if os.path.basename(c.get("ruta") or "").upper().startswith("BODA_DESTELLO"):
            c["opacidad"] = round(float(c.get("opacidad", 1.0)) * 0.5, 4)
    # los brillos van con un título: si ese título se apagó (lo dijo ya la intro) o se quitó, no quedan solos sobre la toma
    out["clips"] = [c for c in out["clips"] if "_BRILLOS_" not in os.path.basename(c.get("ruta") or "").upper() or any(
        t["desde"] < c["desde"] + c["dura"] * 0.5 and t["desde"] + t["dura"] > c["desde"] for t in out["textos"])]
    for f, m in sorted(tl._marcas.items()):
        out["marcas"].append({"cuadro": int(f), "dura": m.get("duration") or 1, "nombre": m.get("name") or "",
                              "color": m.get("color") or "", "nota": m.get("note") or ""})
    return out


TIPO_TR = (("dip to color", "negro"), ("dip", "negro"), ("cross dissolve", "disolver"), ("additive", "blanco"), ("push", "empuje"),
           ("slide", "empuje"), ("wipe", "barrido"), ("zoom", "zoom"), ("blur", "disolver"))


def _transicion_neutra(x, np, st):
    n = x._nombre.lower()
    d = {"pista": np, "en": x._ini - st, "dura": x._dura, "corte": x._tr["corte"] - st,
         "tipo": next((v for k, v in TIPO_TR if k in n), "otra"), "nombre": x._nombre}
    for lado, y in (("sale", x._antes), ("entra", x._despues)):
        if y is not None:
            d[lado] = y._id
    return d


def _tono_de(g):
    """(la corrección de color, en pasos y en orden; la nitidez de 0 a 1) que el armado dejó en los nodos de una toma: su CDL
    («Igualar luz y color»), la receta del nodo 3 (dctl/XV_COLOR_NODO3*.dctl) y su nodo «NITIDEZ», si están encendidos."""
    pasos, nitida = [], 0.0
    for k in sorted(set(g._n) | set(getattr(g, "_cdls", {}))):
        n = g._n.get(k) or {"lut": "", "nombre": "", "si": True}
        if not n["si"]:
            continue
        c = getattr(g, "_cdls", {}).get(k)
        if c:
            v = [[float(q) for q in str(c.get(p) or de).split()] for p, de in (("Slope", "1 1 1"), ("Offset", "0 0 0"), ("Power", "1 1 1"))]
            v = [q if len(q) == 3 else [q[0]] * 3 for q in v] + [_num(c.get("Saturation"), 1.0)]
            if v != [[1.0] * 3, [0.0] * 3, [1.0] * 3, 1.0]:
                pasos.append({"pendiente": v[0], "desplazo": v[1], "potencia": v[2], "satura": v[3]})
        lut = os.path.basename(str(n["lut"]).replace("\\", "/")).upper()
        if "COLOR_NODO3" in lut:
            pasos.append({"receta": "fuerte" if "FUERTE" in lut else "suave"})
        if "NITIDEZ" in str(n["nombre"]).upper() and k > 1 or "XV_NITIDEZ" in lut:
            nitida = max(nitida, 1.0 if "FUERTE" in lut or k > 1 else 0.7)
    return pasos, nitida


def _clip_neutro(out, x, np, st, w, a, fps):
    import textos_propios
    d = {"id": x._id, "pista": np, "desde": x._ini - st, "dura": x._dura, "nombre": x._nombre}
    if x._fundidos["FadeIn"]:
        d["entra"] = x._fundidos["FadeIn"]
    if x._fundidos["FadeOut"]:
        d["sale"] = x._fundidos["FadeOut"]
    op = _num(x.GetProperty("Opacity"), 100.0) / 100.0
    if op < 1.0:
        d["opacidad"] = round(op, 4)
    modo = MODOS.get(int(_num(x.GetProperty("CompositeMode"))))
    if modo:
        d["modo"] = modo
    comp = x._comps[0] if x._comps else None
    textos = _textos_de(comp) if comp is not None else []
    zx = _num(x.GetProperty("ZoomX"), 1.0) or 1.0
    pan, tilt = _num(x.GetProperty("Pan")), _num(x.GetProperty("Tilt"))
    transparente = x._mpi is not None and os.path.basename(x._mpi._ruta or "").upper().startswith("TEXTO_")
    if x._mpi is None or transparente:
        if textos:                                   # un título: su clip y sus líneas
            d.update(tipo="titulo", ruta="")
            out["clips"].append(d)
            suyos = [_texto_neutro(que, h, t, x, st, comp, w, a, zx, pan, tilt) for que, h, t in textos]
            cre = [q for q in suyos if q["estilo"] == "credito"]
            if len(cre) == 2 and abs(cre[0]["y"] - cre[1]["y"]) * a < 0.5 * cre[0]["tam"]:
                pie = [q["y"] * a + 0.419 * q["tam"] for q in cre]             # en la misma línea: sobre el mismo pie
                for q, b in zip(cre, pie):
                    q["y"] = round(q["y"] + (sum(pie) / 2.0 - b) / a, 5)
                i, d_ = sorted(cre, key=lambda q: q["x"])                     # y con un espacio entre las dos, sin tocarse
                li, ld = textos_propios.largo(i), textos_propios.largo(d_)
                falta = 0.42 * i["tam"] - ((d_["x"] * w - ld / 2.0) - (i["x"] * w + li / 2.0))
                if falta > 0:
                    i["x"], d_["x"] = round(i["x"] - falta / 2.0 / w, 5), round(d_["x"] + falta / 2.0 / w, 5)
            tit, sub = ([q for q in suyos if q["estilo"] == e] for e in ("escritura", "subtitulo"))
            if tit and sub:                          # el subtítulo, a su distancia de la letra (en 9:16 quedaba suelto, muy abajo)
                sub[0]["y"] = round(min(sub[0]["y"], tit[0]["y"] + (0.86 * tit[0]["tam"] * (1 + tit[0]["texto"].count("\n") * 0.75)
                                                                   + 0.62 * sub[0]["tam"] * sub[0]["texto"].count("\n")) / a), 5)
            out["textos"] += suyos
            velo = _velo_de(comp)
            if velo:
                f = velo.get("forma")
                if f:                                # (25-dic, MEDIDO en el dron de la boda 62) va dentro del clip: se corre y se agranda con él
                    f.update(ancho=f["ancho"] * zx, alto=f["alto"] * zx, suave=f["suave"] * zx, x=round(0.5 + (f["x"] - 0.5) * zx + pan / w, 5),
                             y=round(0.5 + (f["y"] - 0.5) * zx - tilt / a, 5))
                d["efectos"] = [velo]
            return
        velo = _velo_de(comp) if comp is not None else None
        if velo and x._nombre.strip().upper() == "VELO PLANTILLA" and not VELO_PLANTILLA_SE_VE:
            return
        if velo:                                     # solo un velo oscuro bajo los textos de la plantilla
            d.update(tipo="color", color=velo["color"], ruta="", opacidad=round(op * velo["fuerza"], 4))
            if velo.get("forma"):
                d["efectos"] = [dict(velo, tipo="mascara")]
            out["clips"].append(d)
        elif x._nombre.strip().upper() == "CINE BARS":
            d.update(tipo="color", color="#000000", ruta="", efectos=[{"tipo": "barras", "alto": BARRAS_CINE}])
            out["clips"].append(d)
        return
    m = x._mpi._datos()
    foto = m.get("tipo") == "foto"
    d.update(ruta=x._mpi._ruta, tipo="foto" if foto else "video")
    fw, fh = float(m.get("ancho") or w), float(m.get("alto") or a)
    entera = int(_num(x.GetProperty("Scaling"))) == Resolve.SCALE_FIT or (
        int(_num(x.GetProperty("Scaling"))) == 0 and str(x._tl.GetSetting("timelineInputResMismatchBehavior")) == "scaleToFit")
    if entera:
        d["ajuste"] = "entera"
    if not foto:
        d.update(en_s=round(x._visto() / x._mpi._fps(), 5), fps_fuente=x._mpi._fps(), velocidad=round(x._vel, 6))
        if m.get("giro"):
            d["giro_archivo"] = m["giro"]
        proceso = int(_num(x.GetProperty("RetimeProcess")))
        if not proceso and x._tl._proy is not None:  # lo del proyecto: la mejora «flujo óptico» de Ajustes (calidad.py)
            proceso = {"frameBlend": 2, "opticalFlow": 3}.get(str(x._tl._proy.GetSetting("imageRetimeInterpolation")), 0)
        if int(_num(x._mpi._props.get("Super Scale"), 1)) > 1:       # la mejora «Super Scale» de Ajustes
            d["agranda"] = int(_num(x._mpi._props["Super Scale"]))
        if proceso:
            d["entre_cuadros"] = {1: "repite", 2: "mezcla", 3: "inventa"}.get(proceso, "repite")
    if x._grafo is not None:                         # cuánto ruido midió el armado en esta toma (el filtro que le puso en su nodo 1)
        n1 = x._grafo._nodo(1)
        etq = str(n1["nombre"]).upper()              # («1 RUIDO», sin nivel: las más ruidosas, que en DaVinci llevan su UltraNR)
        r = re.search(r"RUIDO_N(\d)", str(n1["lut"])) or re.search(r"RUIDO(?: Y NITIDEZ)? N(\d)", etq)
        nivel = int(r.group(1)) if r else 5 if etq.startswith("1 RUIDO") and n1["si"] else 0
        if nivel and not foto:
            d["ruido"] = nivel
        tono, nitida = _tono_de(x._grafo)
        if tono and not foto:
            d["tono"] = tono
        if nitida and not foto:
            d["nitidez"] = nitida
    lut = str(x._mpi._props.get("Input LUT") or "")
    if lut and "IDENTIDAD" not in lut.upper():
        d["lut"] = lut
    if x.GetProperty("FlipX") or x.GetProperty("FlipY"):
        d["voltea"] = ("h" if x.GetProperty("FlipX") else "") + ("v" if x.GetProperty("FlipY") else "")
    # el Pan de DaVinci va en la unidad de la toma ENTERA en el cuadro; al llenar, se multiplica por lo que se agranda
    cabe, llena = min(w / fw, a / fh), max(w / fw, a / fh)
    u = 1.0 if entera else llena / cabe
    # (el giro va tal cual: DaVinci y ffmpeg aplican los dos la marca del archivo, también la de 180. COMPROBADO con la HORIZONTAL 045
    # de la boda 62: el celular la marcó mal, el armado la gira 180 y en el render de DaVinci sale derecha)
    edita = (zx, pan * u, tilt * u, _num(x.GetProperty("RotationAngle")))
    rec = [_num(x.GetProperty(k)) for k in ("CropLeft", "CropRight", "CropTop", "CropBottom")]
    if any(rec):
        d["recorte"] = [round(rec[0] / fw, 5), round(rec[1] / fw, 5), round(rec[2] / fh, 5), round(rec[3] / fh, 5)]
    # lo que hace su comp de Fusion: movimientos (Transform) y efectos conocidos
    esc = cabe if entera else llena
    iw, ih = fw * esc, fh * esc                      # la imagen ya en la línea, antes del zoom del clip
    ps, efectos = [], []
    if comp is not None:
        for h in _cadena(comp):
            if h._tipo == "Transform":
                ps.append(h)
                if h.GetInput("MotionBlur"):
                    efectos.append({"tipo": "estela", "obturador": _num(h.GetInput("ShutterAngle"), 180.0)})
            elif h._tipo == "BrightnessContrast":
                e = {"tipo": "luz", "gana": _num(h.GetInput("Gain"), 1.0), "contraste": _num(h.GetInput("Contrast")),
                     "satura": _num(h.GetInput("Saturation"), 1.0)}
                mk = h._conex.get("EffectMask")
                if mk is not None:
                    e.update(tipo="bordes", ancho=_num(mk.GetInput("Width"), 1.0), alto=_num(mk.GetInput("Height"), 1.0),
                             suave=_num(mk.GetInput("SoftEdge")), invierte=bool(mk.GetInput("Invert")))
                efectos.append(e)
            elif h._tipo == "FilmGrain":
                efectos.append({"tipo": "grano", "fuerza": _num(h.GetInput("Strength"), 0.1)})
            elif h._tipo == "Merge" and h._nombre == "PAREJA_UNIR":     # el final abierto para los dos (vertical.aplicar_pareja)
                f = h._conex.get("Foreground")
                z_, x_, y_, g_ = _de_transform(f, 0, iw, ih)
                efectos.append({"tipo": "fondo_borroso", "zoom": z_, "x": round(x_, 2), "y": round(y_, 2), "luz": 0.7})
                ps = [q for q in ps if not q._nombre.startswith("PAREJA")]
                efectos = [e for e in efectos if e["tipo"] != "luz"]
    for e in x._efectos:
        if "relleno" in str(e._ide).lower():
            efectos.append({"tipo": "relleno_lados"})
    if x.GetProperty("DynamicZoomEnabled"):
        efectos.append({"tipo": "zoom_lento"})
    suyas = getattr(x, "_claves", None)              # (2959) ya vienen en la forma de la línea: zoom, x, y con sus claves (un proyecto
    if suyas:                                        # guardado de antes no trae este dato)
        d.update(ajuste=suyas["ajuste"])
        edita = tuple(suyas[q] for q in ("zoom", "x", "y")) + edita[3:]
        if suyas["claves"]:
            d["claves"] = list(suyas["claves"])
    elif ps:
        k_comp = 1.0 if foto else x._mpi._fps() * x._vel / fps       # cuadros del comp por cuadro de la línea
        serie = []
        for f in range(x._dura):
            v = (1.0, 0.0, 0.0, 0.0)
            for h in ps:
                v = _juntar(v, _de_transform(h, f * k_comp, iw, ih))
            serie.append(_juntar(v, edita))
        claves = []
        for i, prop in enumerate(("zoom", "x", "y", "giro")):
            col = {f: round(v[i], 5) for f, v in enumerate(serie)}
            if max(col.values()) - min(col.values()) > (1e-4 if i in (0, 3) else 0.02):
                claves += [{"prop": prop, "cuadro": f, "valor": v, "curva": "lineal"} for f, v in _pares(col)]
            edita = edita[:i] + (col[0],) + edita[i + 1:]
        if claves:
            d["claves"] = claves
    for k, v, nada in zip(("zoom", "x", "y", "giro"), edita, (1.0, 0.0, 0.0, 0.0)):
        if abs(v - nada) > 1e-4:
            d[k] = round(v, 4)
    if efectos:
        d["efectos"] = efectos
    out["clips"].append(d)


BARRAS_CINE = 0.128            # cada franja negra del «Cine Bars» del molde (2,39:1 dentro de 16:9), del alto
# (25-dic, MEDIDO en la boda 62, horizontal y vertical) el velo del 30 % bajo los títulos de la plantilla (build_trailers.velos_plantilla) está
# puesto en DaVinci pero allí no oscurece nada: 0 %. Sin DaVinci tampoco, hasta que la persona diga si lo quiere
VELO_PLANTILLA_SE_VE = False


def _velo_de(comp):
    """El Background oscuro que un título lleva detrás: {"tipo": "velo", "color", "fuerza", "forma": elipse o None}."""
    for h in comp._her:
        if h._tipo == "Background" and "VELO" in h._nombre.upper():
            f = _num(h.GetInput("TopLeftAlpha"))
            if f <= 0:
                return None
            d = {"tipo": "velo", "color": "#%02X%02X%02X" % tuple(
                int(255 * _num(h.GetInput(k))) for k in ("TopLeftRed", "TopLeftGreen", "TopLeftBlue")), "fuerza": round(f, 3)}
            m = h._conex.get("EffectMask")
            if m is not None:
                c = m.GetInput("Center") or {1: 0.5, 2: 0.5}
                d["forma"] = {"ancho": _num(m.GetInput("Width"), 1.0), "alto": _num(m.GetInput("Height"), 1.0),
                              "suave": _num(m.GetInput("SoftEdge")), "x": _num(c.get(1), 0.5), "y": 1.0 - _num(c.get(2), 0.5)}
            return d
    return None


def ruta_linea(evento, nombre):
    return os.path.join(rutas.DATOS, "lineas", rutas.limpiar_nombre(evento), rutas.limpiar_nombre(rutas.etiqueta_de(nombre)) + ".json")


def guardar_linea(tl, evento=None, trabajo=None):
    """La línea neutra en su archivo; devuelve la línea."""
    if trabajo is None:
        trabajo = next((j for j in reversed(tl._proy._cola) if j["TimelineName"] == tl._nombre), None)
    l = linea_de(tl, evento, trabajo)
    r = ruta_linea(l["evento"], tl._nombre)
    os.makedirs(os.path.dirname(r), exist_ok=True)
    with open(r + ".tmp", "w", encoding="utf-8") as f:
        json.dump(l, f, ensure_ascii=False)
    os.replace(r + ".tmp", r)
    return l


# ------------------------------------------------------------------ ponerlo en el lugar de DaVinci
_REGISTRO = {"log": print}     # el registro del armado en curso (el que cada paso le da a conectar_resolve)


def decir(texto):
    try:
        _REGISTRO["log"](texto)
    except Exception:
        print(texto)


class _Nada:
    def __init__(self, log=None, *_a, **_k):
        if callable(log):
            _REGISTRO["log"] = log

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False


_CAMBIOS = []                  # (módulo, nombre, lo que había): lo que quitar() devuelve a su sitio


def _cambia(modulo, **nuevos):
    for n, v in nuevos.items():
        _CAMBIOS.append((modulo, n, getattr(modulo, n, None)))
        setattr(modulo, n, v)


def instalar(m=None):
    """El programa entero pasa a usar este DaVinci (en ESTE proceso). m: el módulo motor (lo pasa él mismo al cargarse)."""
    import contextlib
    if m is None:
        import motor as m
    if _CAMBIOS:
        return
    _CAMBIOS.append((os.environ, "TRAILER_PACKS", os.environ.get("TRAILER_PACKS")))
    os.environ["TRAILER_PACKS"] = "0"                # los packs comprados son composiciones de Fusion: solo en DaVinci
    aqui = sys.modules[__name__]
    _CAMBIOS.append((sys.modules, "DaVinciResolveScript", sys.modules.get("DaVinciResolveScript")))
    sys.modules["DaVinciResolveScript"] = aqui

    def nada(*_a, **_k):
        return None
    _cambia(m, _dvr=lambda: aqui, _Vigilante=_Nada, _DaVinciAparte=_Nada, _bloqueos=lambda *_a, **_k: [],
            _titulos_resolve=lambda *_a, **_k: [], _revisar_bibliotecas=nada, adelantar_resolve=nada, _esperar_adelantado=nada,
            resolve_abierto=lambda: True, davinci_sin_ventana_abierto=lambda: False, davinci_con_ventana=nada,
            abrir_davinci_escondido=nada, traer_davinci_al_frente=nada, cerrar_davinci=lambda *_a, **_k: True,
            render_directo=lambda *_a, **_k: False, instalar_fuentes=lambda *_a, **_k: 0, rescatar_movidas=lambda *_a, **_k: 0,
            preparar_edicion=nada, abrir_al_terminar=nada, guardar_editable=nada, dejar_editable=nada, ASENTAR_S=0.0,
            # el turno, uno por carpeta de datos: ni espera al DaVinci de verdad ni a otro programa que arme lo suyo
            _ruta_turno=lambda: os.path.join(_carpeta_proyectos(), "turno.candado"))
    m._CONEXION["r"] = None
    lut = os.path.join(_carpeta_proyectos(), "lut")  # los filtros que el armado escribe para DaVinci: aquí, no en su carpeta
    _cambia(rutas, abrir_resolve=lambda *_a, **_k: False, DIR_LUT=lut, DIR_LUT_MCP=os.path.join(lut, "MCP"))
    import vigia_davinci as v

    @contextlib.contextmanager
    def sin_vigia(*_a, **_k):
        yield
    _cambia(v, abierto=lambda: True, _pids=lambda: [], vigilar=sin_vigia, paciencia=sin_vigia)


def quitar(m=None):
    """Vuelve al DaVinci de verdad en este proceso (la ventana, al cambiar de editor en Ajustes)."""
    if m is None:
        import motor as m
    while _CAMBIOS:
        donde, n, v = _CAMBIOS.pop()
        if isinstance(donde, type(sys)):
            setattr(donde, n, v)
        elif v is None:
            donde.pop(n, None)
        else:
            donde[n] = v
    m._CONEXION["r"] = None

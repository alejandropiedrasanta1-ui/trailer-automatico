# -*- coding: utf-8 -*-
"""
pistas_molde.py - (23-dic, mejora 2642) La MÚSICA de las plantillas del programa («TRAILER XV - 1min/3min/15min/30min»)
sin abrir DaVinci: sus pistas de audio, leídas del .drp con que nace el proyecto de cada evento (rutas.PLANTILLAS_DRP).

VISTO en el armado real del XV 19-dic: el plan que se hace ANTES de armar (motor.plan_previo, el del juez en la sala de
espera) no sabía qué canción iba debajo —«sin la canción (en seco no se mide el ritmo)»— y el armado, ya con ella, ponía
otros cortes: el juez había mirado 480 cuadros antes de armar y aun así 1 de 32 planos del de 1 min y 11 de 32 del
vertical llegaron a la línea sin que los hubiera mirado nadie (3 s del techo de la iglesia). Con las pistas, el plan de
antes corta al mismo compás que el armado y es EL MISMO.

pistas(nombre) -> {"ini", "fin": cuadros de la línea, "audio": [(pista, [(nombre, inicio, largo, desde, ruta)])]} o None.
Los cuadros, como en la API (la línea empieza en 86400); la ruta, la del archivo en esta computadora ("" si no está).
"""
import html
import os
import re
import zipfile

import rutas

_LEIDO = {}


def _campo(x, etiqueta):
    m = re.search(r"<%s>(.*?)</%s>" % (etiqueta, etiqueta), x, re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def _entero(x):
    try:
        return int(float((x or "0").split("|")[0]))      # «551|000000000000703d»: los cuadros y su fracción
    except ValueError:
        return 0


def _en_disco(ruta, hay):
    """Donde está de verdad: su sitio o, si no, el archivo con ese nombre en lo que trae el programa (motor.reenlazar)."""
    if not ruta or os.path.exists(ruta):
        return ruta
    if not hay:
        for raiz in (rutas.RECURSOS, rutas.AUDIO):
            for d, _s, fs in os.walk(raiz):
                for x in fs:
                    hay.setdefault(x.lower(), os.path.join(d, x))
        hay.setdefault("", "")
    return hay.get(re.split(r"[\\/]", ruta)[-1].lower(), "")


def _leer(drp):
    """{plantilla: {"ini", "fin", "audio"}} del .drp (un zip con un XML por línea; a mano y no con ElementTree: traen
    bytes que no son XML)."""
    out, hay = {}, {}
    with zipfile.ZipFile(drp) as z:
        nombres = {}                                     # la secuencia de cada línea del media pool
        for n in z.namelist():
            if n.endswith("MpFolder.xml"):
                x = z.read(n).decode("utf-8", "replace")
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
            audio, ini, fin = [], None, 0
            for p in re.findall(r"<Sm2TiTrack DbId.*?</Sm2TiTrack>", x, re.S):
                clips = []
                for c in re.findall(r"<Sm2Ti\w*Clip DbId.*?</Sm2Ti\w*Clip>", p, re.S):
                    a, largo = _entero(_campo(c, "Start")), _entero(_campo(c, "Duration"))
                    ini, fin = a if ini is None else min(ini, a), max(fin, a + largo)
                    clips.append((_campo(c, "Name"), a, largo, _entero(_campo(c, "In")), _campo(c, "MediaFilePath")))
                if _campo(re.sub(r"<Items>.*</Items>", "", p, flags=re.S), "Type") == "1":
                    suyo = re.findall(r"<UserDefinedName>(.*?)</UserDefinedName>", p)
                    pista = html.unescape(suyo[-1]) if suyo else ""
                    musica = pista.upper().startswith("MUSICA")      # solo la música se busca en el disco
                    audio.append((pista, [c[:4] + (_en_disco(c[4], hay) if musica else c[4],) for c in clips]))
            if ini is not None:
                out[nombre] = {"ini": ini, "fin": fin, "audio": audio}
    return out


def pistas(nombre):
    try:
        clave = (rutas.PLANTILLAS_DRP, os.path.getmtime(rutas.PLANTILLAS_DRP))
        if _LEIDO.get("clave") != clave:
            _LEIDO.update(clave=clave, lineas=_leer(rutas.PLANTILLAS_DRP))
        return _LEIDO["lineas"].get(nombre)
    except Exception:
        return None


class _Archivo:
    def __init__(self, ruta):
        self.ruta = ruta

    def GetClipProperty(self, clave=None):
        return self.ruta if clave == "File Path" else ""


class Clip:
    """Un clip de audio de la plantilla, con lo que ritmo.py y musica_propia.py le preguntan a DaVinci."""
    def __init__(self, datos):
        self.nombre, self.ini, self.largo, self.desde, self.ruta = datos

    def GetName(self):
        return self.nombre

    def GetStart(self):
        return self.ini

    def GetEnd(self):
        return self.ini + self.largo

    def GetDuration(self):
        return self.largo

    def GetLeftOffset(self):
        return self.desde

    def GetMediaPoolItem(self):
        return _Archivo(self.ruta)

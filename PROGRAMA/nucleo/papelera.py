# -*- coding: utf-8 -*-
"""
papelera.py - (18-dic) ¿Ese archivo está en la Papelera de reciclaje?

VISTO el 18-dic (XV, 1.9.128): el armado terminó «4 de 5 videos» con «FALLO» en el vertical de 1 min, pero DaVinci lo
había renderizado bien (71 MB, 12:53:22) y a las 12:54:06 lo mandaron a la papelera desde el Explorador (el programa
no borra videos: no tiene nada que use la papelera). El «FALLO» a secas parecía un error del render. Ahora, si DaVinci
da un video por terminado y ya no está en su carpeta, se busca aquí para decir qué pasó (renderizar.MOTIVO_FALLO).

Sin consola ni COM (el antivirus: nada de consolas para leer el equipo): en Windows se leen los «$I» de la papelera de
la unidad (cada uno guarda la ruta de donde salió y cuándo se borró; su «$R» es el archivo); en Mac, ~/.Trash.
"""
import datetime
import os
import struct

_EPOCA = datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc)


def _cuando(filetime):
    try:
        return (_EPOCA + datetime.timedelta(microseconds=int(filetime) // 10)).astimezone()
    except (OverflowError, ValueError, OSError):
        return None


def _origen(datos):
    """La ruta de donde salió y el FILETIME de cuándo, de un «$I» (versión 1: Vista a 8.1; 2: Windows 10 y 11)."""
    version, _tam, ft = struct.unpack_from("<qqq", datos, 0)
    if version == 2:
        n = struct.unpack_from("<i", datos, 24)[0]
        ruta = datos[28:28 + 2 * max(0, n)].decode("utf-16-le", "ignore")
    else:
        ruta = datos[24:24 + 520].decode("utf-16-le", "ignore")
    return ruta.split("\x00")[0], ft


def buscar(ruta):
    """(cuándo se borró —hora local, o None—, dónde está en la papelera) si `ruta` está en la papelera; si no, None.
    Si se borró varias veces, la más reciente."""
    if not ruta:
        return None
    buscada = os.path.normcase(os.path.abspath(ruta))
    if os.name != "nt":
        t = os.path.join(os.path.expanduser("~"), ".Trash", os.path.basename(ruta))
        if not os.path.exists(t):
            return None
        try:
            return datetime.datetime.fromtimestamp(os.stat(t).st_ctime), t
        except OSError:
            return None, t
    raiz = os.path.join(os.path.splitdrive(buscada)[0] + os.sep, "$Recycle.Bin")
    mejor = None
    try:
        carpetas = [e.path for e in os.scandir(raiz) if e.is_dir()]
    except OSError:
        return None
    for carpeta in carpetas:                       # la de cada usuario: solo la propia se deja leer
        try:
            fichas = [e for e in os.scandir(carpeta) if e.name.upper().startswith("$I")]
        except OSError:
            continue
        for e in fichas:
            try:
                with open(e.path, "rb") as f:
                    origen, ft = _origen(f.read(4096))
            except (OSError, struct.error):
                continue
            if os.path.normcase(origen) != buscada:
                continue
            archivo = os.path.join(carpeta, "$R" + e.name[2:])
            cuando = _cuando(ft)
            if os.path.exists(archivo) and (mejor is None or (cuando and (mejor[0] is None or cuando > mejor[0]))):
                mejor = (cuando, archivo)
    return mejor

# -*- coding: utf-8 -*-
"""
papelera.py - (18-dic) ¿Ese archivo está en la Papelera de reciclaje? (25-dic) Y mandar algo a ella: admite, enviar.

VISTO el 18-dic (XV, 1.9.128): el armado terminó «4 de 5 videos» con «FALLO» en el vertical de 1 min, pero DaVinci lo
había renderizado bien (71 MB, 12:53:22) y a las 12:54:06 lo mandaron a la papelera desde el Explorador (el programa
no borra videos: no tiene nada que use la papelera). El «FALLO» a secas parecía un error del render. Ahora, si DaVinci
da un video por terminado y ya no está en su carpeta, se busca aquí para decir qué pasó (renderizar.MOTIVO_FALLO).

Sin consola ni COM (el antivirus: nada de consolas para leer el equipo): en Windows se leen los «$I» de la papelera de
la unidad (cada uno guarda la ruta de donde salió y cuándo se borró; su «$R» es el archivo); en Mac, ~/.Trash.

(25-dic, la regla de la persona: nunca se borra un archivo suyo, ni aunque diga que sí a una pregunta que pudo leer deprisa) enviar() la usa la mudanza
(«Quitarlo»). OJO: Windows borra PARA SIEMPRE, sin decirlo, lo que se le manda a la Papelera de una memoria USB o de un disco de red, a una que está apagada en
sus propiedades, lo que no cabe en ella y lo que tiene una ruta demasiado larga; y si cabe justo, tira lo más viejo que haya. Todo eso lo mira antes admite().
"""
import datetime
import os
import re
import shutil
import struct

_EPOCA = datetime.datetime(1601, 1, 1, tzinfo=datetime.UTC)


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


def _capacidad(raiz):
    """Los bytes que caben en la Papelera de ese disco; 0 si no tiene o está apagada."""
    import ctypes
    import winreg
    nucleo = ctypes.windll.kernel32
    if nucleo.GetDriveTypeW(raiz) != 3:                  # (3: fijo; también un disco duro externo. Una memoria USB, uno de red o un CD no tienen)
        return 0
    for clave in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(clave, r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer") as k:
                if winreg.QueryValueEx(k, "NoRecycleFiles")[0]:
                    return 0
        except OSError:
            pass
    nombre = ctypes.create_unicode_buffer(64)
    volumen = re.search(r"\{.*\}", nombre.value) if nucleo.GetVolumeNameForVolumeMountPointW(raiz, nombre, 64) else None
    if not volumen:
        return 0
    fabrica = shutil.disk_usage(raiz).total // 20 >> 20      # (sin haber tocado sus propiedades: un 5 % del disco)
    ajustes = {"NukeOnDelete": 0, "MaxCapacity": fabrica}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\BitBucket\Volume\%s" % volumen.group(0)) as k:
            for x in ajustes:
                try:
                    ajustes[x] = int(winreg.QueryValueEx(k, x)[0])
                except (OSError, TypeError, ValueError):
                    pass
    except OSError:
        pass
    return 0 if ajustes["NukeOnDelete"] else ajustes["MaxCapacity"] << 20


def _ocupada(raiz):
    """Los bytes que hay ya en esa Papelera, o None si no se deja saber."""
    import ctypes

    class Info(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("bytes", ctypes.c_longlong), ("cuantos", ctypes.c_longlong)]
    i = Info(ctypes.sizeof(Info))
    return i.bytes if ctypes.windll.shell32.SHQueryRecycleBinW(raiz, ctypes.byref(i)) == 0 else None


def admite(ruta, pesa=0, larga=0):
    """¿`ruta`, que pesa eso, iría de verdad a la Papelera de su disco, sin borrarse para siempre y sin echar a nada de lo que ya hay? larga: las letras de la
    ruta más larga que lleva dentro."""
    if os.environ.get("TRAILER_PAPELERA"):               # (las pruebas: una carpeta hace de Papelera)
        return True
    if os.name != "nt":
        return False
    ruta = os.path.abspath(ruta)
    raiz = os.path.splitdrive(ruta)[0] + os.sep
    # dentro de la Papelera se llama «D:\\$Recycle.Bin\\S-1-5-21-…-1001\\$RXXXXXX\\…»: unas 75 letras
    if max(len(ruta), 80) + 1 + larga >= 258:
        return False
    try:
        cabe, hay = _capacidad(raiz), _ocupada(raiz)
    except (OSError, AttributeError, ValueError):
        return False
    return bool(cabe) and hay is not None and hay + pesa <= cabe * 0.95


def enviar(ruta):
    """Manda un archivo o una carpeta a la Papelera de su disco. True si está en ella, comprobado. Antes, admite()."""
    prueba = os.environ.get("TRAILER_PAPELERA")
    if prueba:
        try:
            os.makedirs(prueba, exist_ok=True)
            shutil.move(ruta, os.path.join(prueba, "%d %s" % (len(os.listdir(prueba)), os.path.basename(ruta))))
        except OSError:
            return False
        return True
    if os.name != "nt" or not os.path.lexists(ruta):
        return False
    import ctypes
    from ctypes import wintypes

    class Orden(ctypes.Structure):                       # SHFILEOPSTRUCTW
        _fields_ = [("hwnd", wintypes.HWND), ("que", wintypes.UINT), ("de", ctypes.c_void_p), ("a", ctypes.c_void_p), ("como", ctypes.c_ushort),
                    ("anulado", wintypes.BOOL), ("nombres", ctypes.c_void_p), ("titulo", ctypes.c_void_p)]
    ruta = os.path.abspath(ruta)
    de = ctypes.create_unicode_buffer(ruta + "\0")       # (acaba en dos ceros)
    # FO_DELETE · a la Papelera, callado y sin preguntar; pero si fuera a borrarlo para siempre, Windows pregunta (WANTNUKEWARNING): nunca lo hace por su cuenta
    o = Orden(None, 3, ctypes.addressof(de), None, 0x40 | 0x10 | 0x4 | 0x400 | 0x4000, False, None, None)
    com = ctypes.windll.ole32.CoInitializeEx(None, 2)
    try:
        ctypes.windll.shell32.SHFileOperationW.argtypes = [ctypes.c_void_p]
        malo = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(o))
    finally:
        if com in (0, 1):
            ctypes.windll.ole32.CoUninitialize()
    return not malo and not o.anulado and not os.path.lexists(ruta) and buscar(ruta) is not None

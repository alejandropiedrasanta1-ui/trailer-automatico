"""volumen.py - (2-dic) El volumen general de Windows: quitar el silencio y subirlo al máximo para los avisos sonoros.

La persona: «que suene un error que hace dun dun… sube al máximo el volumen; no importa si tengo silenciada la
computadora, la activas y fuerzas a que siempre esté al máximo». Core Audio (IAudioEndpointVolume del altavoz por
defecto) con ctypes: sin PowerShell ni consolas (los antivirus) y sin módulos de más. En Mac, osascript.
Nunca falla hacia afuera: si no se puede, el aviso suena igual con el volumen que haya."""
import ctypes
import os
import sys
from ctypes import POINTER, byref, c_float, c_int, c_uint, c_void_p

_CLSID_ENUMERADOR = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"
_IID_ENUMERADOR = "{A95664D2-9614-4F35-A746-DE8DB63617E6}"
_IID_VOLUMEN = "{5CDF2C82-841E-4546-9722-0CF74078229A}"
_CLSCTX_ALL = 23
_E_RENDER, _E_MULTIMEDIA = 0, 1


class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


def _guid(texto):
    g = _GUID()
    ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(texto), byref(g))
    return g


def _metodo(obj, indice, *tipos):
    """El método número «indice» de la tabla de una interfaz COM (obj = puntero a la interfaz)."""
    tabla = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *tipos)(tabla[indice])


def _soltar(obj):
    if obj:
        try:
            _metodo(obj, 2)(obj)
        except Exception:
            pass


def _con_volumen(hacer):
    """Abre el control de volumen del altavoz por defecto, llama hacer(vol) y lo cierra."""
    ole = ctypes.oledll.ole32
    iniciado = False
    try:
        ole.CoInitializeEx(None, 0)              # COINIT_MULTITHREADED en este hilo
        iniciado = True
    except OSError:
        pass                                     # ya iniciado en este hilo con otro modo: sirve igual
    enum = c_void_p()
    disp = c_void_p()
    vol = c_void_p()
    try:
        ole.CoCreateInstance(byref(_guid(_CLSID_ENUMERADOR)), None, _CLSCTX_ALL, byref(_guid(_IID_ENUMERADOR)),
                             byref(enum))
        _metodo(enum, 4, c_int, c_int, POINTER(c_void_p))(enum, _E_RENDER, _E_MULTIMEDIA, byref(disp))
        _metodo(disp, 3, POINTER(_GUID), c_uint, c_void_p, POINTER(c_void_p))(
            disp, byref(_guid(_IID_VOLUMEN)), _CLSCTX_ALL, None, byref(vol))
        return hacer(vol)
    finally:
        for o in (vol, disp, enum):
            _soltar(o)
        if iniciado:
            try:
                ole.CoUninitialize()
            except OSError:
                pass


def estado():
    """(nivel 0-1, silenciado) del altavoz por defecto, o None."""
    if os.name != "nt":
        return None
    try:
        def leer(vol):
            nivel, mudo = c_float(), c_int()
            _metodo(vol, 9, POINTER(c_float))(vol, byref(nivel))
            _metodo(vol, 15, POINTER(c_int))(vol, byref(mudo))
            return round(float(nivel.value), 3), bool(mudo.value)
        return _con_volumen(leer)
    except Exception:
        return None


def al_maximo(nivel=1.0):
    """Quita el silencio y pone el volumen general en «nivel» (1.0 = 100 %). True si se pudo."""
    try:
        if os.name == "nt":
            def poner(vol):
                _metodo(vol, 14, c_int, c_void_p)(vol, 0, None)                       # SetMute(False)
                _metodo(vol, 7, c_float, c_void_p)(vol, float(nivel), None)          # SetMasterVolumeLevelScalar
                return True
            return bool(_con_volumen(poner))
        if sys.platform == "darwin":
            import subprocess
            subprocess.run(["osascript", "-e", "set volume output volume %d without output muted" % int(nivel * 100)],
                           capture_output=True, timeout=10)
            return True
    except Exception:
        pass
    return False

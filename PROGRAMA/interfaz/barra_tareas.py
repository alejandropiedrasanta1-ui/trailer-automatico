# -*- coding: utf-8 -*-
"""
barra_tareas.py - (8-dic, mejora 51) El avance del trabajo en el icono del programa en la barra de tareas de Windows
(ITaskbarList3): verde mientras avanza, rojo si falla, nada cuando no hay trabajo. Sin comtypes: la interfaz COM se
llama por su tabla con ctypes. En Mac y Linux no hace nada.

Solo desde el hilo de la ventana (COM ya iniciado por Qt en ese hilo). Cada llamada es de microsegundos; aun así
solo se llama al cambiar el % entero o el estado.
"""
import sys

NADA, INDEFINIDO, NORMAL, ERROR, PAUSA = 0, 1, 2, 4, 8

_lista = None
_falla = False
_ultimo = {}


def _iniciar():
    global _lista, _falla
    if _lista is not None or _falla or sys.platform != "win32":
        return _lista
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16),
                        ("d", ctypes.c_ubyte * 8)]

        def guid(txt):
            g = GUID()
            ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(txt), ctypes.byref(g))
            return g

        clsid = guid("{56FDF344-FD6D-11d0-958A-006097C9A090}")
        # (8-dic, VISTO en Windows 11 26300) ITaskbarList3 da «Interfaz no compatible» y ITaskbarList4 (que la
        # hereda: misma tabla hasta SetProgressState) sí contesta: se pide la 4 y, si no hay, la 3
        p = ctypes.c_void_p()
        for txt in ("{c43dc798-95d1-4bea-9030-bb99e2983a1a}", "{ea1afb91-9e28-4b86-90e9-9e9f8a5eee84}"):
            iid = guid(txt)
            if ctypes.windll.ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid),
                                                    ctypes.byref(p)) == 0 and p.value:
                break
        else:
            raise OSError("sin ITaskbarList3/4")
        tabla = ctypes.cast(ctypes.cast(p, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        HR = ctypes.HRESULT
        hr_init = ctypes.WINFUNCTYPE(HR, ctypes.c_void_p)(tabla[3])
        valor = ctypes.WINFUNCTYPE(HR, ctypes.c_void_p, wintypes.HWND, ctypes.c_ulonglong, ctypes.c_ulonglong)(tabla[9])
        estado = ctypes.WINFUNCTYPE(HR, ctypes.c_void_p, wintypes.HWND, ctypes.c_int)(tabla[10])
        hr_init(p)
        _lista = (p, valor, estado)
    except Exception:
        _falla = True
        _lista = None
    return _lista


def poner(ventana, fraccion=None, estado=NORMAL):
    """fraccion 0..1 (None = sin cambiar el valor). estado: NADA, INDEFINIDO, NORMAL, ERROR o PAUSA."""
    li = _iniciar()
    if li is None:
        return
    try:
        hwnd = int(ventana.winId())
        p, valor, poner_estado = li
        if _ultimo.get(hwnd, (None, None))[1] != estado:
            poner_estado(p, hwnd, estado)
        pct = None
        if fraccion is not None and estado not in (NADA, INDEFINIDO):
            pct = max(0, min(1000, int(round(float(fraccion) * 1000))))
            if _ultimo.get(hwnd, (None, None))[0] != pct:
                valor(p, hwnd, pct, 1000)
        _ultimo[hwnd] = (pct if pct is not None else _ultimo.get(hwnd, (None, None))[0], estado)
    except Exception:
        pass


def quitar(ventana):
    poner(ventana, None, NADA)
    _ultimo.pop(int(ventana.winId()) if _lista else 0, None)

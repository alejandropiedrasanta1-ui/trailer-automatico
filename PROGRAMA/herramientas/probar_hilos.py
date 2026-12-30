# -*- coding: utf-8 -*-
"""probar_hilos.py - (29-dic, mejora 3296) La ventana no se para al lanzar un trabajo de fondo aunque Windows no deje nacer hilos. Se provoca de verdad:
otro hilo toma el candado con el que Windows carga las librerías (LdrLockLoaderLock) y lo guarda un segundo. Sin ventana, 3 s; sale con 1 si algo falla.

    python PROGRAMA/herramientas/probar_hilos.py
"""
import ctypes
import os
import sys
import tempfile
import threading
import time

PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(PROG, "nucleo"), os.path.join(PROG, "interfaz")]
os.environ.setdefault("TRAILER_DATOS", tempfile.mkdtemp(prefix="hilos_"))
from PySide6.QtCore import QCoreApplication, QTimer                     # noqa: E402
import qt_kit                                                          # noqa: E402

MAL = []


def ver(que, bien):
    print("  %s %s" % ("bien" if bien else "MAL ", que))
    if not bien:
        MAL.append(que)


def atasco(segundos):
    """Otro hilo guarda el candado de las librerías ese rato: mientras, ningún hilo puede nacer."""
    puesto = threading.Event()

    def guarda():
        n = ctypes.windll.ntdll
        como, llave = ctypes.c_ulong(), ctypes.c_void_p()
        n.LdrLockLoaderLock(0, ctypes.byref(como), ctypes.byref(llave))
        puesto.set()
        time.sleep(segundos)
        n.LdrUnlockLoaderLock(0, llave)
    threading.Thread(target=guarda, daemon=True).start()
    puesto.wait(5)


def tanda(app, encendida, cuantos=5):
    os.environ["TRAILER_MEJORA_3296"] = "1" if encendida else "0"
    qt_kit.correr_en_hilo(None, lambda: None, None)                     # (como en la ventana: ya se ha usado antes)
    time.sleep(0.2)
    llegan, hilo = [], threading.get_ident()
    if os.name == "nt":
        atasco(1.0)
    t0 = time.perf_counter()
    for k in range(cuantos):
        qt_kit.correr_en_hilo(None, lambda k=k: (k, threading.get_ident()), lambda r, e: (llegan.append((r, e, threading.get_ident())),
                                                                                            len(llegan) == cuantos and app.quit()))
    tarda = time.perf_counter() - t0
    QTimer.singleShot(6000, app.quit)
    app.exec()
    return tarda, llegan, hilo


app = QCoreApplication([])
antes, _l, _h = tanda(app, False)
hoy, llegan, hilo = tanda(app, True)
print("con Windows sin dejar nacer hilos 1 s, pedir 5 trabajos para la ventana %.0f ms (antes) y %.1f ms (hoy)" % (antes * 1000, hoy * 1000))
ver("la ventana no espera", hoy < 0.05)
if os.name == "nt":
    ver("y el atasco era de verdad", antes > 0.5)
ver("llegan los cinco, cada uno con lo suyo", sorted(r[0] for r, e, _q in llegan) == list(range(5)) and not any(e for _r, e, _q in llegan))
ver("se entregan en el hilo de la ventana y se hacen fuera de él", all(q == hilo and r[1] != hilo for r, _e, q in llegan))
errores = []
qt_kit.correr_en_hilo(None, lambda: 1 / 0, lambda r, e: (errores.append(e), app.quit()))
QTimer.singleShot(3000, app.quit)
app.exec()
ver("un error en el trabajo llega a quien lo pidió", len(errores) == 1 and isinstance(errores[0], ZeroDivisionError))
nace = threading.Thread.start


def no_nace(self):
    raise RuntimeError("can't start new thread")


threading.Thread.start = no_nace
qt_kit.correr_en_hilo(None, lambda: 1, lambda r, e: (errores.append(e), app.quit()))
QTimer.singleShot(3000, app.quit)
app.exec()
threading.Thread.start = nace
ver("si no puede nacer un hilo, también", len(errores) == 2 and isinstance(errores[1], RuntimeError))
print("TODO BIEN" if not MAL else "MAL: %d" % len(MAL))
sys.exit(1 if MAL else 0)

"""Una ventana de prueba muere con quien la abrió. (25-dic: al cortar una captura con `timeout`, su ventana escondida se quedaba
viva horas, con cientos de MB y la tarjeta) Uso, en el proceso hijo: import vigila_padre; vigila_padre.con_mi_padre()"""
import os
import sys
import threading
import time


def _espera_windows(pid):
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    h = k.OpenProcess(0x00100000, False, pid)               # SYNCHRONIZE
    if not h:
        return False                                        # no se puede mirar: se queda como estaba
    k.WaitForSingleObject(h, 0xFFFFFFFF)                    # suelta el GIL: no gasta nada
    return True


def con_mi_padre(margen=1.5):
    """Si el padre se va sin recoger, este proceso se cierra solo a los `margen` segundos."""
    padre = os.getppid()

    def mira():
        if sys.platform == "win32":
            if not _espera_windows(padre):
                return
        else:
            while os.getppid() == padre:
                time.sleep(1)
        time.sleep(margen)
        os._exit(3)
    threading.Thread(target=mira, name="con_mi_padre", daemon=True).start()


if __name__ == "__main__":                                  # prueba: un abuelo que muere y un hijo que tiene que irse detrás
    import subprocess
    if "hijo" in sys.argv:
        con_mi_padre(0.3)
        time.sleep(60)
    elif "padre" in sys.argv:
        p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "hijo"])
        print(p.pid, flush=True)
        time.sleep(60)
    else:
        a = subprocess.Popen([sys.executable, os.path.abspath(__file__), "padre"], stdout=subprocess.PIPE, text=True)
        hijo = int(a.stdout.readline())
        time.sleep(1.5)
        a.kill()
        t0, vivo = time.time(), True
        while vivo and time.time() - t0 < 15:
            time.sleep(0.2)
            r = subprocess.run(["tasklist", "/FI", "PID eq %d" % hijo], capture_output=True, text=True, errors="replace").stdout
            vivo = str(hijo) in r
        print("BIEN: el hijo se fue a los %.1f s" % (time.time() - t0) if not vivo else "MAL: el hijo sigue vivo (%d)" % hijo)
        sys.exit(1 if vivo else 0)

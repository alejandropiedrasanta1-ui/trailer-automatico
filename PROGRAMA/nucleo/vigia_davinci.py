# -*- coding: utf-8 -*-
"""
vigia_davinci.py - (18-nov) Que DaVinci nunca se quede trabado sin que nadie haga nada.

La persona (18-nov): «pon vigilantes; si se congela y no responde entre 10-15 segundos, reintentarlo... si pasa un
minuto, obviamente se trabó». Ese dia DaVinci se colgo 10 minutos haciendo los .drp por video (ventana «no responde»,
casi sin procesador) y el programa esperaba para siempre: una llamada de la API bloqueada no tiene tiempo limite.

UN PROCESO APARTE (probado congelando DaVinci a proposito): una llamada de la API bloqueada NO suelta el GIL, asi que
un hilo vigia dentro del programa se congela con ella y no hace nada. El vigia es otro proceso (el mismo .py, o el .exe
con --vigia) que sigue vivo aunque el programa este parado:
  - El programa anota en DATOS/vigia/secciones.json lo que esta haciendo con DaVinci (`with vigilar("que", tope=s):`).
  - El vigia lo lee cada segundo y mira DaVinci:
      CONGELADO: la ventana principal no contesta un mensaje vacio en 2 s (como Windows dice «no responde») Y casi
                 no usa procesador, durante CONGELADO_S seguidos. Los primeros ARRANQUE_S del proceso no cuentan (al
                 abrir, la ventana tampoco contesta ~20 s: daba falso positivo).
      TRABADO:   la seccion lleva mas de su tope (None = sin tope: render, IntelliSearch, que tardan de verdad).
  - Si pasa: lo escribe en el registro, CIERRA DaVinci (la llamada bloqueada se suelta) y anota la seccion en
    matadas.json. Al soltarse, vigilar() lanza Trabado y `reintentar(fn, ...)` vuelve a conectar y repite.
  - Ocupado de verdad (ventana lenta pero procesador trabajando) NO se toca.
  - Se cierra solo cuando el programa ya no esta.
Mac: no hay forma de preguntar a la ventana; solo cuenta el tope.
"""
import contextlib
import json
import os
import subprocess
import sys
import threading
import time

import rutas

# (1.9.28: 15 -> 40 s; MEDIDO: al cargar o guardar un proyecto grande —las plantillas .drp, abrir el del primer video—
# la ventana no contesta mas de 15 s con poco procesador (disco) y el vigia cerraba DaVinci sin estar trabado. El cuelgue
# de verdad del 18-nov duro 10 min: a los 40 s se corta igual)
CONGELADO_S = float(os.environ.get("TRAILER_CONGELADO_S", 40))
TOPE_S = 60.0
CPU_QUIETO = 0.25        # menos de un cuarto de nucleo de media = no esta haciendo nada (el cuelgue del 18-nov: 0,16)
ARRANQUE_S = 60.0        # DaVinci contesta a los 15-37 s de abrir (medido 4 veces el 18-nov)
MIRAR_S = 1.0
# (2-dic, MEDIDO dos veces ese día: la ventana de DaVinci «no responde» 20 min armando la línea de 30 min y 10 min armando
# la Plantilla 2, con procesador y tarjeta trabajando —ese «ocupado» no acababa nunca— y la persona: «se queda pensando
# y no hace nada») aunque use procesador, OCUPADO_MAX_S seguidos sin contestar = trabado: se cierra y el armado continúa
# donde iba (lo ya armado queda). Lo de verdad largo (guardar, cargar un proyecto) no pasa de 1-2 min.
OCUPADO_MAX_S = float(os.environ.get("TRAILER_OCUPADO_MAX_S", 360))

CARPETA = os.path.join(rutas.DATOS, "vigia")
SECCIONES = os.path.join(CARPETA, "secciones.json")
MATADAS = os.path.join(CARPETA, "matadas.json")


class Trabado(RuntimeError):
    """DaVinci se congelo o una llamada paso su tope: el vigia cerro DaVinci y hay que reintentar."""


_vivo = {"secciones": {}, "proc": None, "n": 0}
_candado = threading.Lock()


# --- archivos compartidos -----------------------------------------------------------------------------------------
def _leer(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return defecto


def _escribir(ruta, datos):
    os.makedirs(CARPETA, exist_ok=True)
    tmp = ruta + ".%d.tmp" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f)
    for _ in range(5):
        try:
            os.replace(tmp, ruta)
            return
        except OSError:
            time.sleep(0.05)


def _registrar(msg):
    """Al registro del programa, directo (el programa puede estar parado en la llamada que se trabo)."""
    try:
        ruta = os.path.join(rutas.DATOS, "registro", "registro.log")
        with open(ruta, "a", encoding="utf-8") as f:
            f.write("%s  INFO    %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


# --- DaVinci: proceso, ventana, procesador -------------------------------------------------------------------------
def _pids():
    """PIDs de Resolve.exe (Windows) / DaVinci Resolve (Mac)."""
    try:
        if os.name == "nt":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe", "/FO", "CSV", "/NH"],
                               capture_output=True, text=True, timeout=10, creationflags=rutas.SIN_VENTANA)
            out = []
            for l in r.stdout.splitlines():
                p = l.strip().strip('"').split('","')
                if len(p) > 1 and p[0].lower() == "resolve.exe" and p[1].isdigit():
                    out.append(int(p[1]))
            return out
        r = subprocess.run(["pgrep", "-f", "DaVinci Resolve.app/Contents/MacOS/Resolve"], capture_output=True,
                           text=True, timeout=10)
        return [int(x) for x in r.stdout.split() if x.isdigit()]
    except Exception:
        return []


def abierto():
    return bool(_pids())


def _ventana_colgada(pid):
    """True si la ventana principal no contesta (Windows); None si no se puede saber. IsHungAppWindow da False si
    nadie le manda mensajes (probado): se le manda WM_NULL y se esperan 2 s, como hace Windows."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    hallada = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cada(hwnd, _):
        p = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and u32.IsWindowVisible(hwnd) and not u32.GetWindow(hwnd, 4):   # 4 = GW_OWNER: la principal
            hallada.append(hwnd)
        return True
    try:
        u32.EnumWindows(cada, 0)
    except Exception:
        return None
    if not hallada:
        return None
    res = ctypes.c_size_t()
    return any(not u32.SendMessageTimeoutW(h, 0, 0, 0, 0x0002, 2000, ctypes.byref(res)) for h in hallada)


def _tiempos(pid):
    """(segundos de procesador, segundos de vida) del proceso (Windows), o (None, None)."""
    if os.name != "nt":
        return None, None
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, pid)
    if not h:
        return None, None
    try:
        c, e, k, u = (wintypes.FILETIME() for _ in range(4))
        if not k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
            return None, None
        f = lambda x: x.dwHighDateTime << 32 | x.dwLowDateTime
        return (f(k) + f(u)) / 1e7, time.time() - (f(c) / 1e7 - 11644473600.0)
    finally:
        k32.CloseHandle(h)


def _vive(pid):
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        try:
            codigo = ctypes.c_ulong()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value == 259     # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def cerrar(motivo="", callado=False):
    """Cierra DaVinci a la fuerza (la llamada bloqueada de la API se suelta). True si quedo cerrado."""
    if not callado:
        _registrar("VIGIA: %s: cierro DaVinci para que no se quede trabado." % (motivo or "DaVinci no responde"))
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/IM", "Resolve.exe", "/F"], capture_output=True, timeout=30,
                           creationflags=rutas.SIN_VENTANA)
        else:
            subprocess.run(["pkill", "-9", "-f", "DaVinci Resolve.app/Contents/MacOS/Resolve"], capture_output=True,
                           timeout=30)
    except Exception:
        pass
    for _ in range(20):
        if not abierto():
            return True
        time.sleep(0.5)
    return not abierto()


# --- el proceso vigia ---------------------------------------------------------------------------------------------
def principal(padre):
    """El bucle del proceso vigia (python vigia_davinci.py --vigia <pid> o TrailerAutomatico.exe --vigia <pid>)."""
    colgada_desde = cpu_antes = t_antes = None
    sin_contestar = None                                  # (2-dic) desde cuándo no contesta, aunque trabaje
    avisado = 0.0
    cerrando = {}                                         # culpable -> desde cuando se intenta cerrar
    while _vive(padre):
        time.sleep(MIRAR_S)
        secs = (_leer(SECCIONES, {}) or {}).get("secciones") or {}
        if not secs:
            colgada_desde = None
            continue
        ahora = time.time()
        nombres = " / ".join(s[0] for s in secs.values())
        motivo = None
        # (1.8.0, auditoria) la seccion CULPABLE: la que paso su tope o, si DaVinci se congelo, la mas reciente (la de
        # dentro). Antes se marcaban TODAS las abiertas («armado» › «plantillas» › «plantilla de X») y, aunque la de
        # dentro se reintentara bien, al cerrar «armado» salia Trabado y se rearmaba y renderizaba todo otra vez
        culpable = max(secs, key=lambda k: secs[k][1]) if secs else None
        for sid_, (nombre, t0, tope) in secs.items():
            if tope and ahora - t0 > tope:
                motivo = "«%s» lleva %.0f s sin terminar (tope %.0f s)" % (nombre, ahora - t0, tope)
                culpable = sid_
                break
        pids = _pids()
        cpu, edad = _tiempos(pids[0]) if pids else (None, None)
        if not motivo and pids and not (edad is not None and edad < ARRANQUE_S):
            if _ventana_colgada(pids[0]):
                if sin_contestar is None:
                    sin_contestar = ahora
                if colgada_desde is None:
                    colgada_desde, cpu_antes, t_antes = ahora, cpu, ahora
                elif ahora - sin_contestar >= OCUPADO_MAX_S:
                    motivo = ("DaVinci lleva %.0f min sin responder aunque usa el procesador (%s): se da por trabado"
                              % ((ahora - sin_contestar) / 60.0, nombres))
                elif ahora - colgada_desde >= CONGELADO_S:
                    quieto = cpu is None or cpu_antes is None or \
                        (cpu - cpu_antes) / max(0.1, ahora - t_antes) < CPU_QUIETO
                    if quieto:
                        motivo = "DaVinci no responde hace %.0f s y no está haciendo nada (%s)" % (
                            ahora - colgada_desde, nombres)
                    else:                                 # ocupado de verdad: se vuelve a medir desde aqui
                        if ahora - avisado > 60:
                            _registrar("VIGIA: DaVinci tarda en responder pero está trabajando (%s): espero." % nombres)
                            avisado = ahora
                        colgada_desde, cpu_antes, t_antes = ahora, cpu, ahora
            else:
                colgada_desde = sin_contestar = None
        else:
            colgada_desde = sin_contestar = None
        if motivo:
            sin_contestar = None
            matadas = _leer(MATADAS, {}) or {}
            if culpable is not None:
                matadas[culpable] = motivo
            _escribir(MATADAS, matadas)
            # (2-dic, MEDIDO el 1-dic: DaVinci tardo 3 min en irse y el registro dijo «cierro DaVinci» 16 veces, una
            # cada 13 s) se anota una vez; si no se va, se sigue intentando en silencio y se dice cuanto tardo
            primera = culpable not in cerrando
            cerrando.setdefault(culpable, ahora)
            if cerrar(motivo, callado=not primera) and not primera:
                _registrar("VIGIA: DaVinci por fin se cerró (tardó %.0f s en soltarse)." % (time.time() - cerrando[culpable]))
            colgada_desde = None


def _arrancar():
    """Enciende el proceso vigia si no esta (uno por programa)."""
    with _candado:
        p = _vivo["proc"]
        if p is not None and p.poll() is None:
            return
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--vigia", str(os.getpid())]
        else:
            cmd = [sys.executable, os.path.abspath(__file__), "--vigia", str(os.getpid())]
        try:
            _vivo["proc"] = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL, creationflags=rutas.SIN_VENTANA,
                                             env=dict(os.environ, TRAILER_DATOS=rutas.DATOS))
            try:
                __import__("apagar").anotar(_vivo["proc"].pid, "vigía de DaVinci")
            except Exception:
                pass
        except OSError:
            _vivo["proc"] = None


def _guardar_secciones():
    _escribir(SECCIONES, {"padre": os.getpid(), "secciones": {str(k): v for k, v in _vivo["secciones"].items()}})


@contextlib.contextmanager
def vigilar(nombre, tope=TOPE_S, log=None):
    """Mientras dura el bloque, DaVinci se vigila desde fuera. Si se congelo o paso el tope, el vigia lo cierra y aqui
    sale Trabado (aunque la llamada bloqueada haya devuelto None o lanzado otro error al cerrarse DaVinci)."""
    _arrancar()
    al_entrar = set(_pids())
    with _candado:
        _vivo["n"] += 1
        sid = "%d.%d" % (os.getpid(), _vivo["n"])
        _vivo["secciones"][sid] = [nombre, time.time(), tope]
        _guardar_secciones()
    error = None
    try:
        yield
    except Exception as ex:                    # al cerrar DaVinci la llamada suele fallar: lo que cuenta es el vigia
        error = ex
    finally:
        with _candado:
            _vivo["secciones"].pop(sid, None)
            _guardar_secciones()
            matadas = _leer(MATADAS, {}) or {}
            motivo = matadas.pop(sid, None)
            if motivo:
                _escribir(MATADAS, matadas)
    if motivo:
        if log:
            log("VIGIA: %s: cerré DaVinci." % motivo)
        raise Trabado("DaVinci se trabó en «%s»" % nombre)
    if error is not None:
        # (18-nov, probado) DaVinci tambien se CAE solo (ntdll 0xc0000374 haciendo una plantilla): la API devuelve None y
        # sale «'NoneType' object is not callable». Si el DaVinci de antes ya no esta, es lo mismo: se reintenta
        if al_entrar and not (al_entrar & set(_pids())):
            if log:
                log("VIGIA: DaVinci se cerró solo durante «%s» (%s)." % (nombre, error))
            raise Trabado("DaVinci se cerró solo en «%s»" % nombre)
        raise error


def reintentar(fn, nombre, veces=3, log=print, tope=TOPE_S):
    """fn() dentro de vigilar(nombre); si DaVinci se traba, lo intenta otra vez (fn debe volver a conectar:
    motor.conectar_resolve abre DaVinci de nuevo). Devuelve lo que devuelva fn."""
    for k in range(1, veces + 1):
        hecho = {}
        try:
            with vigilar(nombre, tope, log):
                hecho["r"] = fn()
            return hecho["r"]
        except Trabado as ex:
            # (1.9.28, MEDIDO en la boda 14-nov: «Terminado: 7 de 7 videos» y en el MISMO segundo el vigia cerro DaVinci
            # —abria el proyecto para editar— y se rearmaba TODO otra vez) si lo pedido ya habia terminado, no se repite
            if "r" in hecho:
                log("VIGIA: %s al terminar; lo hecho queda (no se repite)." % ex)
                return hecho["r"]
            if k == veces:
                raise
            log("VIGIA: %s. Intento %d de %d..." % (ex, k + 1, veces))
            time.sleep(8)                          # (2-dic) que el DaVinci cerrado termine de irse del todo
        except (TypeError, AttributeError) as ex:
            # (1.9.43, VISTO el 2-dic: DaVinci se cerró de golpe al pasar del armado al render —sin aviso del vigia— y
            # el armado acabo en «'NoneType' object is not callable») con la conexion caida los metodos de DaVinci son
            # None: se abre otra vez y se sigue; lo ya hecho no se repite (motor: armado_en_curso.json)
            if "NoneType" not in str(ex) or k == veces:
                raise
            log("DaVinci se cerró o dejó de responder (%s): lo abro otra vez y sigo donde iba. Intento %d de %d..."
                % (ex, k + 1, veces))
            time.sleep(8)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--vigia":
        principal(int(sys.argv[2]))
        sys.exit(0)
    for p in _pids():                          # python vigia_davinci.py: como esta DaVinci ahora mismo
        a, edad = _tiempos(p)
        time.sleep(2)
        b, _ = _tiempos(p)
        print("Resolve %d: ventana colgada=%s, procesador %.2f nucleos, abierto hace %.0f s" % (
            p, _ventana_colgada(p), ((b or 0) - (a or 0)) / 2.0, edad or 0))
    if not _pids():
        print("DaVinci cerrado")

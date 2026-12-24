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
      CONGELADO: la ventana principal no contesta un mensaje vacio en 2 s (como Windows dice «no responde») durante
                 NO_RESPONDE_S seguidos (20 s), trabaje o no; si mientras tanto lee o escribe disco (abrir o guardar un
                 proyecto), hasta DISCO_S. Los primeros ARRANQUE_S del proceso no cuentan (al abrir, la ventana tampoco
                 contesta ~20 s: daba falso positivo).
      TRABADO:   la seccion lleva mas de su tope (None = sin tope: render, IntelliSearch, que tardan de verdad).
  - Si pasa: lo escribe en el registro, CIERRA DaVinci (la llamada bloqueada se suelta) y anota la seccion en
    matadas.json. Al soltarse, vigilar() lanza Trabado y `reintentar(fn, ...)` vuelve a conectar y repite.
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
OCUPADO_MAX_S = float(os.environ.get("TRAILER_OCUPADO_MAX_S", 180))   # (2-dic, «forzar el reinicio»: 6 -> 3 min)
# (2-dic, la persona: «si pasa 20 segundos y no responde lo corta y lo hace, no hay que esperar un minuto») sin contestar
# NO_RESPONDE_S seguidos = trabado, use o no el procesador (lo de arriba ya no manda). Lo que congela la ventana de verdad
# es abrir o guardar un proyecto grande (disco: MEDIDO en 1.9.28 > 15 s con poco procesador): mientras DaVinci lea o
# escriba más de DISCO_MB_S, hasta DISCO_S. Si se cortó hace poco (RECIENTE_S), el siguiente corte espera más (x3, x9):
# un paso lento de verdad no gasta los 4 intentos. Cada «no contesta» que se arregla solo deja su medida en el registro
NO_RESPONDE_S = float(os.environ.get("TRAILER_NO_RESPONDE_S", 20))
DISCO_S = 90.0
DISCO_MB_S = 4.0
ESCALA = (1, 3, 9)
RECIENTE_S = 1200.0

CARPETA = os.path.join(rutas.DATOS, "vigia")
SECCIONES = os.path.join(CARPETA, "secciones.json")
MATADAS = os.path.join(CARPETA, "matadas.json")
CORTES = os.path.join(CARPETA, "cortes.json")          # (2-dic) cuándo cortó: la escala sigue aunque el armado se reabra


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
                               capture_output=True, text=True, errors="replace", timeout=10, creationflags=rutas.SIN_VENTANA)
            out = []
            for l in r.stdout.splitlines():
                p = l.strip().strip('"').split('","')
                if len(p) > 1 and p[0].lower() == "resolve.exe" and p[1].isdigit():
                    out.append(int(p[1]))
            return out
        r = subprocess.run(["pgrep", "-f", "DaVinci Resolve.app/Contents/MacOS/Resolve"], capture_output=True,
                           text=True, errors="replace", timeout=10)
        return [int(x) for x in r.stdout.split() if x.isdigit()]
    except Exception:
        return []


def abierto():
    return bool(_pids())


def _ventana_colgada(pid):
    """True si la ventana principal no contesta (Windows); None si no se puede saber. IsHungAppWindow da False si
    nadie le manda mensajes (probado): se le manda WM_NULL y se esperan 2 s, como hace Windows.
    (8-dic) DaVinci SIN VENTANA (-nogui) no tiene ninguna visible y aquí salía None: el vigía no veía que se congelara
    (solo cortaban los topes). Su hilo principal sigue con ~20 ventanas Qt OCULTAS («Resolve», Qt5152QWindowIcon) que
    atienden los mensajes igual que la visible (MEDIDO con -nogui: el ping a una espera lo que dura cada llamada de la
    API, 0,2 s exportando y 0,8 s cargando un proyecto): sin visible se le pregunta a UNA de ellas."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    hallada, oculta = [], []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cada(hwnd, _):
        p = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value != pid:
            return True
        if u32.IsWindowVisible(hwnd):
            if not u32.GetWindow(hwnd, 4):                # 4 = GW_OWNER: la principal
                hallada.append(hwnd)
        elif not oculta:
            b = ctypes.create_unicode_buffer(64)
            u32.GetClassNameW(hwnd, b, 64)
            if b.value.startswith("Qt") and "QWindow" in b.value:   # las de Qt son todas del hilo principal
                oculta.append(hwnd)
        return True
    try:
        u32.EnumWindows(cada, 0)
    except Exception:
        return None
    hallada = hallada or oculta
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


def _disco(pid):
    """Bytes leidos + escritos por el proceso hasta ahora (Windows), o None."""
    if os.name != "nt":
        return None
    import ctypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, pid)
    if not h:
        return None
    try:
        io = (ctypes.c_ulonglong * 6)()        # IO_COUNTERS: lecturas, escrituras, otras (operaciones y luego bytes)
        if not k32.GetProcessIoCounters(h, ctypes.byref(io)):
            return None
        return io[3] + io[4]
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
    colgada_desde = disco_antes = None
    cortes = [t for t in (_leer(CORTES, []) or []) if isinstance(t, (int, float))]   # (2-dic) el siguiente espera más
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
        for sid_, (nombre, t0, tope) in ((k, v[:3]) for k, v in secs.items()):
            if tope and ahora - t0 > tope:
                motivo = "«%s» lleva %.0f s sin terminar (tope %.0f s)" % (nombre, ahora - t0, tope)
                culpable = sid_
                break
        pids = _pids()
        _, edad = _tiempos(pids[0]) if pids else (None, None)
        if not motivo and pids and not (edad is not None and edad < ARRANQUE_S):
            if _ventana_colgada(pids[0]):
                disco = _disco(pids[0])
                if colgada_desde is None:
                    colgada_desde, disco_antes = ahora, disco
                else:
                    seg = ahora - colgada_desde
                    mb_s = ((disco - disco_antes) / 1e6 / max(1.0, seg)) if None not in (disco, disco_antes) else 0.0
                    n = len([t for t in cortes if ahora - t < RECIENTE_S])
                    limite = (DISCO_S if mb_s >= DISCO_MB_S else NO_RESPONDE_S) * ESCALA[min(n, len(ESCALA) - 1)]
                    # (14-dic) un bloque que se sabe pesado (vigilar(..., espera=s)) da más tiempo sin contestar
                    esperas = [float(s[3]) for s in secs.values() if len(s) > 3 and s[3]]
                    if esperas:
                        limite = max(limite, max(esperas))
                    if seg >= limite:
                        motivo = "DaVinci no responde hace %.0f s (%s%s)" % (
                            seg, nombres, ", leyendo o guardando" if mb_s >= DISCO_MB_S else "")
            else:
                if colgada_desde is not None and ahora - colgada_desde >= 6:
                    _registrar("VIGIA: DaVinci no contestó %.0f s (%s) y volvió solo." % (ahora - colgada_desde, nombres))
                colgada_desde = None
        else:
            colgada_desde = None
        if motivo:
            cortes = [t for t in cortes if ahora - t < RECIENTE_S] + [ahora]
            _escribir(CORTES, cortes)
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


# (8-dic noche, mejora 70, la persona: «aplica el 70») DÓNDE estaba el programa cuando DaVinci se trabó. Tres caídas
# haciendo las plantillas por video (20:23) y en el registro solo quedó «'NoneType' object is not callable
# (editable.py:1103)», la línea del `finally`, no la llamada que se quedó. Mientras hay una sección vigilada, un hilo
# de Python mira cada PILA_S dónde está el hilo que la abrió (sys._current_frames, solo lo del programa) y guarda los
# TRAMOS: en qué pila estuvo y cuánto. Si el vigía cierra DaVinci, el registro dice el tramo más largo («el programa
# estaba en …, N s»). Una llamada que no suelta el candado de Python deja al hilo sin mirar: ese hueco se le cuenta a
# la última pila vista (≤ PILA_S antes de quedarse). TRAILER_PILA_VIGIA=0 lo apaga.
# OJO (8-dic 23:31, VISTO): la primera versión usaba faulthandler.dump_traceback_later, que escribe desde un hilo de
# C SIN el candado; con 8 hilos abriendo y cerrando ffmpeg (estabilizar) leyó un hilo que ya no estaba y TUMBÓ el
# armado («access violation», la pila cortada a media línea). Nunca faulthandler periódico en el armado.
PILA_S = 1.0
PILA_TRAMOS = 400
_pila = {"n": 0, "hilos": {}, "tramos": {}, "alto": None}


def _propios(marco, cuantos=6):
    """(función, archivo, línea) de los marcos del programa (sin este módulo ni la librería de Python)."""
    salen = []
    while marco is not None and len(salen) < cuantos:
        ruta = marco.f_code.co_filename
        nombre = os.path.basename(ruta)
        if nombre not in ("vigia_davinci.py", "contextlib.py", "threading.py") and "\\Lib\\" not in ruta \
                and "/lib/python" not in ruta.lower() and not ruta.startswith("<"):
            salen.append((marco.f_code.co_name, nombre, marco.f_lineno))
        marco = marco.f_back
    return tuple(salen)


def _pila_mirar(alto):
    while not alto.wait(PILA_S):
        try:
            ahora, marcos = time.time(), sys._current_frames()
            for ident in list(_pila["hilos"]):
                marco = marcos.get(ident)
                if marco is None:
                    continue
                firma = _propios(marco)
                tramos = _pila["tramos"].setdefault(ident, [])
                if tramos and tramos[-1][0] == firma:
                    tramos[-1][2] = ahora
                else:
                    if tramos:
                        tramos[-1][2] = ahora            # el hueco sin mirar es de la pila anterior
                    tramos.append([firma, ahora, ahora])
                    del tramos[:-PILA_TRAMOS]
            del marcos
        except Exception:
            pass


def _pila_empezar():
    if os.environ.get("TRAILER_PILA_VIGIA", "").strip() == "0":
        return
    with _candado:
        ident = threading.get_ident()
        _pila["hilos"][ident] = _pila["hilos"].get(ident, 0) + 1
        _pila["n"] += 1
        if _pila["n"] != 1:
            return
        _pila["tramos"] = {}
        _pila["alto"] = threading.Event()
        threading.Thread(target=_pila_mirar, args=(_pila["alto"],), name="pila_vigia", daemon=True).start()


def _pila_terminar():
    if os.environ.get("TRAILER_PILA_VIGIA", "").strip() == "0":
        return
    with _candado:
        if _pila["n"] <= 0:
            return
        ident = threading.get_ident()
        if _pila["hilos"].get(ident, 0) <= 1:
            _pila["hilos"].pop(ident, None)
        else:
            _pila["hilos"][ident] -= 1
        _pila["n"] -= 1
        if _pila["n"]:
            return
        if _pila["alto"] is not None:
            _pila["alto"].set()
        _pila["alto"] = None


def donde_estaba(hilo=None, cuantos=5, desde=0.0):
    """«función (archivo:línea) ← …, N s» del tramo MÁS LARGO del hilo `hilo` (el que llama, si no se dice) desde
    `desde` (hora de time.time(); 0 = toda la sección): solo lo del programa. "" si no hay nada mirado."""
    tramos = list(_pila["tramos"].get(hilo or threading.get_ident()) or [])
    mejor, cuanto = None, -1.0
    for firma, ini, fin in tramos:
        dur = fin - max(ini, desde)
        if fin >= desde and firma and dur > cuanto:
            mejor, cuanto = firma, dur
    if not mejor:
        return ""
    return "%s, %.0f s" % (" ← ".join("%s (%s:%s)" % x for x in mejor[:cuantos]), max(0.0, cuanto))


@contextlib.contextmanager
def vigilar(nombre, tope=TOPE_S, log=None, espera=None):
    """Mientras dura el bloque, DaVinci se vigila desde fuera. Si se congelo o paso el tope, el vigia lo cierra y aqui
    sale Trabado (aunque la llamada bloqueada haya devuelto None o lanzado otro error al cerrarse DaVinci).
    espera: (14-dic) los segundos SIN CONTESTAR que se le dan a DaVinci en este bloque en vez de NO_RESPONDE_S (un paso
    que se sabe pesado, como cambiar de página con 160 planos con reducción de ruido); None = lo de siempre."""
    _arrancar()
    al_entrar = set(_pids())
    with _candado:
        _vivo["n"] += 1
        sid = "%d.%d" % (os.getpid(), _vivo["n"])
        _vivo["secciones"][sid] = [nombre, time.time(), tope, espera]
        _guardar_secciones()
    error, t_ini = None, time.time()
    _pila_empezar()
    try:
        yield
    except Exception as ex:                    # al cerrar DaVinci la llamada suele fallar: lo que cuenta es el vigia
        error = ex
    finally:
        _pila_terminar()
        with _candado:
            _vivo["secciones"].pop(sid, None)
            _guardar_secciones()
            matadas = _leer(MATADAS, {}) or {}
            motivo = matadas.pop(sid, None)
            if motivo:
                _escribir(MATADAS, matadas)
    if motivo or (error is not None and al_entrar and not (al_entrar & set(_pids()))):
        estaba = donde_estaba(desde=t_ini)
        if estaba:                                 # (mejora 70) la llamada que se quedó, no la del `finally`
            (log or _registrar)("VIGIA: cuando DaVinci se trabó en «%s», el programa estaba en: %s" % (nombre, estaba))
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


@contextlib.contextmanager
def paciencia(nombre, espera):
    """(22-dic, mejora 2635) Un bloque en el que DaVinci puede pasar un rato sin contestar porque trabaja (renderiza él
    mismo): el vigía le da `espera` segundos en vez de NO_RESPONDE_S. Como vigilar(), pero al salir NO lanza Trabado: el
    render ya sabe seguir con lo que faltaba si DaVinci se cierra (mejora 2106) y, sin esta sección, el corte quedaba
    apuntado a «armado» y al final se repetía todo."""
    _arrancar()
    with _candado:
        _vivo["n"] += 1
        sid = "%d.%d" % (os.getpid(), _vivo["n"])
        _vivo["secciones"][sid] = [nombre, time.time(), None, espera]
        _guardar_secciones()
    try:
        yield
    finally:
        with _candado:
            _vivo["secciones"].pop(sid, None)
            _guardar_secciones()
            matadas = _leer(MATADAS, {}) or {}
            if matadas.pop(sid, None):
                _escribir(MATADAS, matadas)


_RUIDO_DAVINCI = ("IO.Audio", "DEL_DBG", "| IO ", "BtCommon", "Keyboard identifiers", "device handle",
                  "s_PreCheckWin", "No reply received from file system")


def _registro_propio():
    if os.name == "nt":
        return os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Support", "logs",
                            "ResolveDebug.txt")
    return os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/logs/ResolveDebug.txt")


def ultimo_de_davinci(desde=0.0, cuantas=3, ruta=None):
    """(9-dic, VISTO: DaVinci recién abierto se CAYÓ al cargar el proyecto nuevo —«'NoneType' object is not callable»,
    sin aviso de Windows— y en el registro del programa no quedó ni qué hacía DaVinci) Lo último que DaVinci escribió
    en SU registro (ResolveDebug.txt; al reabrirse lo archiva: se lee ANTES de abrirlo otra vez), sin el ruido de
    siempre (audio de las plantillas, teclados, borrado de carpetas). Solo si lo escribió después de `desde`.
    "" si no hay nada o no se puede leer. Nunca falla."""
    try:
        ruta = ruta or _registro_propio()
        if desde and os.path.getmtime(ruta) < desde - 2:
            return ""
        with open(ruta, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 200_000))
            cola = f.read().decode("utf-8", "replace").splitlines()
        dicho = []
        for ln in reversed(cola):
            p = ln.split(" | ")
            if len(p) < 5 or any(r in ln for r in _RUIDO_DAVINCI):
                continue                               # las líneas de DaVinci: [hilo] | quién | nivel | hora | qué
            dicho.append("%s %s: %s" % (p[3].strip()[11:19], p[1].strip(), " | ".join(p[4:]).strip()[:110]))
            if len(dicho) >= cuantas:
                break
        return " ← ".join(dicho)
    except Exception:
        return ""


def _linea_del_programa(ex):
    """«archivo.py:línea función» de las dos últimas llamadas del programa en la pila de `ex` (dónde se cayó)."""
    try:
        import traceback
        aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        pila = [f for f in traceback.extract_tb(ex.__traceback__) if os.path.abspath(f.filename).startswith(aqui)]
        return " ← ".join("%s:%d %s" % (os.path.basename(f.filename), f.lineno, f.name) for f in reversed(pila[-2:]))
    except Exception:
        return ""


def _anotar_caida(log, ex, desde):
    """Deja en el registro dónde iba el programa y lo último que dijo DaVinci (una línea cada uno, si hay)."""
    try:
        donde = _linea_del_programa(ex)
        if donde:
            log("VIGIA: el programa iba en %s." % donde)
        dijo = ultimo_de_davinci(desde)
        if dijo:
            log("VIGIA: lo último que anotó DaVinci: %s" % dijo)
    except Exception:
        pass


def reintentar(fn, nombre, veces=3, log=print, tope=TOPE_S):
    """fn() dentro de vigilar(nombre); si DaVinci se traba, lo intenta otra vez (fn debe volver a conectar:
    motor.conectar_resolve abre DaVinci de nuevo). Devuelve lo que devuelva fn."""
    for k in range(1, veces + 1):
        hecho = {}
        t_vez = time.time()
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
            dijo = ultimo_de_davinci(t_vez)        # (9-dic) qué hacía DaVinci cuando se trabó o se cerró
            if dijo:
                log("VIGIA: lo último que anotó DaVinci: %s" % dijo)
            if k == veces:
                raise
            log("VIGIA: %s. Intento %d de %d..." % (ex, k + 1, veces))
            time.sleep(3)                          # (2-dic) que el DaVinci cerrado termine de irse
        except (TypeError, AttributeError) as ex:
            # (1.9.43, VISTO el 2-dic: DaVinci se cerró de golpe al pasar del armado al render —sin aviso del vigia— y
            # el armado acabo en «'NoneType' object is not callable») con la conexion caida los metodos de DaVinci son
            # None: se abre otra vez y se sigue; lo ya hecho no se repite (motor: armado_en_curso.json)
            if "NoneType" not in str(ex):
                raise
            _anotar_caida(log, ex, t_vez)          # (9-dic) dónde iba el programa y qué hacía DaVinci al caerse
            if k == veces:
                raise
            log("DaVinci se cerró o dejó de responder (%s): lo abro otra vez y sigo donde iba. Intento %d de %d..."
                % (ex, k + 1, veces))
            time.sleep(3)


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

# -*- coding: utf-8 -*-
"""
trabajo_aparte.py - El armado (y «Renderizar lo editado») en SU PROPIO PROCESO, no en un hilo de la ventana.

La persona (29-nov): «haz pruebas y mejora la respuesta con DaVinci Resolve para todo y para el armado, sin lag ni
trabones». MEDIDO (scratchpad gil_davinci.py, solo lectura): la API de DaVinci no suelta el candado de Python (GIL)
mientras contesta; con un hilo haciendo llamadas, otro que late cada 2 ms pasaba de responder en 2,5 ms a 15,8 ms de
media, con 127 esperas de más de 20 ms en 12 s y picos de 106 ms. El armado hace ~36.000 llamadas: la ventana temblaba
todo el armado. En otro proceso, DaVinci ya no puede frenar a la ventana (y si DaVinci tumba al Python del armado, la
ventana sigue viva y lo cuenta).

    Padre (lo usa trailer_xv.Trabajo): lanzar(funcion, op) y luego recibir() en un bucle; parar(); matar().
    Hijo: TrailerAutomatico.exe --trabajo <dirección>  (o python trailer_xv.py --trabajo <dirección>) -> hijo().

Mensajes (tuplas por multiprocessing.connection, con clave): el hijo manda ("linea", texto), ("avance", pct, texto),
("reg", nivel, texto) —todo lo que el armado anota en el registro: lo escribe la ventana, un solo escritor y el
punto rojo cuenta—, ("fin", resultado), ("fallo", texto, traza) o ("cancelado",). La ventana manda ("parar",).
TRAILER_TRABAJO_APARTE=0: como antes, en un hilo.
"""
import os
import sys
import time
import json
import pickle
import secrets
import threading
import subprocess
import logging

import rutas

# lo único que se puede pedir al hijo. (30-nov) «analizar_aparte»: el análisis que arranca al soltar la carpeta y el botón
# «Analizar» de Material iban en un hilo de la ventana: MEDIDO (scratch liviano/gil_analisis.py, muestra de 43 archivos,
# 130 s) el hilo de la ventana tuvo 31 huecos de más de 50 ms, 5 de más de 250 ms y uno de 764 ms (el análisis no suelta
# el candado de Python mientras guarda, ordena o mide). En su proceso, la ventana ya no lo nota.
FUNCIONES = ("armar_todo", "renderizar_editado", "analizar_aparte", "preparar_plantilla", "plantillas_al_dia",
             "plan_ventana", "cerrar_escondido_aparte",   # (8-dic) cerrar el DaVinci escondido sin trabar la ventana
             "plan_adelantado",                           # (8-dic) el plan de cada plantilla antes de «Empezar»
             "automaticas_preparar",                      # (17-dic, mejora 2346) AUTOMATICO 1-3 al abrir
             "preparar_editor", "editar_en")              # (25-dic) el evento, para editarlo en DaVinci o en Premiere
DE_FONDO = ("analizar_aparte", "plantillas_al_dia", "plan_ventana", "plan_adelantado",   # por debajo de lo normal
            "automaticas_preparar", "preparar_editor")
# (20-dic, VISTO en «Pruebas en varios equipos» de la 1.9.131: «el instalador con ventana no se cerró» en los 3 Windows)
# lo que el programa hace SOLO al abrir o al tener el material (nadie lo pidió y cortarlo no pierde nada: se rehace la
# próxima vez) lleva «--preparacion» en su línea: el instalador (Instalador.cs, ArmadoCorriendo) contaba todo «--trabajo»
# como un armado y se negaba a instalar («Hay un armado corriendo») mientras se preparaban AUTOMATICO 1-3 al abrir
PREPARACIONES = ("plantillas_al_dia", "plan_ventana", "plan_adelantado", "automaticas_preparar", "preparar_editor")
MARCA_PREPARACION = "--preparacion"

# (20-dic, auditoría del registro) El 19-dic a las 04:20:41, en pleno render de 8 videos: «el proceso del armado se cerró
# de golpe (código 1073807364; lo más probable, DaVinci se cerró en medio de una llamada)». El registro de Windows dice
# otra cosa: a las 04:20:40 shutdown.exe apagó la PC (un apagado programado). 1073807364 = 0x40010004
# (DBG_TERMINATE_PROCESS) es el código con que Windows cierra los procesos al apagar, reiniciar o cerrar la sesión.
APAGADO_WINDOWS = (0x40010004,)


def motivo_cierre(codigo, que="armado"):
    """Por qué se cerró el proceso aparte, dicho como es: Windows apagándose no es DaVinci cayéndose."""
    try:
        n = int(codigo) & 0xFFFFFFFF
    except (TypeError, ValueError):
        n = None
    if n in APAGADO_WINDOWS:
        return ("Windows se apagó, se reinició o cerró la sesión a mitad del %s (código %s): no fue un fallo del "
                "programa ni de DaVinci. %s" % (que, codigo, "Al abrir el programa se ofrece continuar donde quedó."
                                                if que == "armado" else "Lo ya analizado quedó guardado."))
    if que == "armado":
        return ("el proceso del armado se cerró de golpe (código %s; lo más probable, DaVinci se cerró en medio de "
                "una llamada)" % (codigo,))
    return "el proceso del %s se cerró de golpe (código %s)" % (que, codigo)
ESPERA_CONECTAR_S = 90.0                           # el hijo carga numpy, motor... (en un disco lento, la 1a vez)
# (2-dic) el hijo manda ("latido",) cada LATIDO_S desde un hilo suyo: si una llamada a DaVinci se queda sin volver,
# tiene el candado de Python y el latido se calla. La ventana (trailer_xv._revisar_senal) lo corta y sigue donde iba
LATIDO_S = 15.0
# (7-dic, VISTO en fallo_nativo_trabajo.log de la persona: 11 procesos «trabajo» de 11:18 a 11:50 sin «fin normal», y
# parecían caídos) la ventana mataba al hijo EN CUANTO llegaba su «fin», mientras él aún dormía sus 0,2 s antes de cerrar:
# nunca llegaba a su atexit (fin_normal, apagar Gemma). Ahora se le dan SALIDA_S para salir solo (Padre.esperar_salida)
# y solo lo que quede se mata; así un trabajo sin «fin normal» sí es una caída
SALIDA_S = 6.0
# (8-dic) la caja negra del hijo: tras este silencio anota dónde está cada hilo (hijo.caja_negra)
SILENCIO_PILA_S = 240.0


def _pilas(max_marcos=7):
    """Dónde está cada hilo de este proceso, corto: los últimos marcos de cada pila (archivo:línea función)."""
    import traceback
    nombres = {t.ident: t.name for t in threading.enumerate()}
    yo, partes = threading.get_ident(), []
    for ident, marco in sys._current_frames().items():
        if ident == yo:
            continue
        pila = traceback.extract_stack(marco)[-max_marcos:]
        if not any(os.path.basename(m.filename) in _PROPIOS for m in pila):
            continue                                 # hilos de librerías esperando su turno: no dicen nada
        partes.append("  [%s] " % nombres.get(ident, ident) + " > ".join(
            "%s:%d %s" % (os.path.basename(m.filename), m.lineno, m.name) for m in pila))
    return "\n".join(partes) or "  (ningún hilo del programa)"


def _propios():
    res = set()
    for g in getattr(rutas, "GRUPOS", ()):
        d = os.path.join(rutas.PROGRAMA, g)
        if os.path.isdir(d):
            res.update(f for f in os.listdir(d) if f.endswith(".py"))
    if not res:                                      # instalado: todo junto en _MEIPASS
        res.update(f for f in os.listdir(rutas.PROGRAMA) if f.endswith(".py"))
    return res


try:
    _PROPIOS = _propios()
except Exception:
    _PROPIOS = set()


def disponible(funcion):
    nombre = getattr(funcion, "__name__", funcion) if funcion is not None else "armar_todo"
    return os.environ.get("TRAILER_TRABAJO_APARTE", "1") != "0" and nombre in FUNCIONES


def _direccion():
    nombre = "trailer-trabajo-%d-%s" % (os.getpid(), secrets.token_hex(4))
    if rutas.ES_WIN:
        return r"\\.\pipe\%s" % nombre
    import tempfile
    return os.path.join(tempfile.gettempdir(), nombre + ".sock")


# ==================================================================================================== la ventana
class Padre:
    def __init__(self):
        self.proc = None
        self.conn = None
        self._parado = False

    def lanzar(self, funcion, op):
        """Lanza el hijo y se conecta con él. Devuelve None si todo bien, o el motivo si no se pudo."""
        from multiprocessing.connection import Client
        nombre = getattr(funcion, "__name__", funcion) if funcion is not None else "armar_todo"
        try:
            pickle.dumps(op)
        except Exception as ex:
            return "las opciones no se pueden pasar al proceso del armado (%s)" % ex
        direccion, clave = _direccion(), secrets.token_hex(16)
        cmd = self._cmd(direccion, nombre)
        import apagar
        env = dict(os.environ, TRAILER_TRABAJO_CLAVE=clave, TRAILER_DATOS=rutas.DATOS, PYTHONIOENCODING="utf-8",
                   TRAILER_DUENO=str(apagar.dueno()))     # lo que arranque el armado se va con la ventana
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, creationflags=rutas.SIN_VENTANA, env=env)
        except OSError as ex:
            return "no se pudo lanzar el proceso del armado (%s)" % ex
        apagar.anotar(self.proc.pid, "armado aparte")
        t0 = time.time()
        while True:                                  # el hijo abre su puerta al arrancar: se llama hasta que conteste
            try:
                self.conn = Client(direccion, authkey=clave.encode("ascii"))
                break
            except (FileNotFoundError, ConnectionRefusedError, OSError):
                if self.proc.poll() is not None:
                    return "el proceso del armado se cerró al arrancar (código %s)" % self.proc.returncode
                if time.time() - t0 > ESPERA_CONECTAR_S:
                    self.matar()
                    return "el proceso del armado no contestó en %d s" % ESPERA_CONECTAR_S
                time.sleep(0.1)
        self.conn.send(("hacer", nombre, op))
        return None

    @staticmethod
    def _cmd(direccion, nombre=None):
        marca = [MARCA_PREPARACION] if nombre in PREPARACIONES else []      # va DESPUÉS de la dirección (hijo la lee ahí)
        if getattr(sys, "frozen", False):
            return [sys.executable, "--trabajo", direccion] + marca
        return [sys.executable, os.path.join(rutas.PROGRAMA, "interfaz", "trailer_xv.py"), "--trabajo", direccion] + marca

    def recibir(self, espera=0.25):
        """Un mensaje del hijo, None si no llegó nada en `espera`, o ("cerrado", código) si el hijo ya no está."""
        try:
            if self.conn.poll(espera):
                return self.conn.recv()
        except (EOFError, OSError, BrokenPipeError):
            pass
        else:
            if self.proc.poll() is None:
                return None
        try:
            codigo = self.proc.wait(5)
        except subprocess.TimeoutExpired:
            codigo = None
        return ("cerrado", codigo)

    def parar(self):
        if self._parado or self.conn is None:
            return
        self._parado = True
        try:
            self.conn.send(("parar",))
        except (OSError, BrokenPipeError, EOFError):
            pass

    def esperar_salida(self, segundos=SALIDA_S):
        """(7-dic) Tras «fin», «cancelado» o «fallo» el hijo cierra solo (apaga sus IA y anota «fin normal»): se le dan
        unos segundos antes de matar() lo que quede. True si salió solo."""
        p = self.proc
        if p is None:
            return True
        try:
            p.wait(segundos)
            return True
        except subprocess.TimeoutExpired:
            return False
        except Exception:
            return False

    def matar(self):
        """El armado y lo que él arrancó (vigía, oído, IA, ffmpeg)."""
        p = self.proc
        if p is not None and p.poll() is None:
            try:
                import apagar
                apagar.matar_arbol(p.pid)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass

    def cerrar(self):
        try:
            if self.conn is not None:
                self.conn.close()
        except Exception:
            pass


def correr_y_esperar(nombre, op, log, avance=None, seguir=None):
    """Para un HILO de trabajo de la ventana (nunca el suyo): hace `nombre` en el proceso aparte, pasa sus líneas a
    log() y devuelve (True, resultado). (False, motivo) si el proceso no se pudo lanzar: quien llama lo hace entonces
    en su hilo, como antes. Cancelado (rutas.PARAR) lanza rutas.Detenido; si falla, RuntimeError con el motivo.
    seguir: (2-dic) si devuelve False, se le pide parar al proceso (sin tocar rutas.PARAR, que es del armado)."""
    if not disponible(nombre):
        return False, "apagado (TRAILER_TRABAJO_APARTE=0)"
    padre = Padre()
    motivo = padre.lanzar(nombre, op)
    if motivo is not None:
        return False, motivo
    import registro
    try:
        while True:
            if rutas.PARAR.is_set() or (seguir is not None and not seguir()):
                padre.parar()
            m = padre.recibir()
            if m is None:
                continue
            que = m[0]
            if que == "linea":
                log(m[1])
            elif que == "avance":
                if avance is not None:
                    avance(m[1], m[2])
            elif que == "reg":
                registro._log.log(m[1], m[2])
            elif que == "fin":
                return True, m[1]
            elif que == "cancelado":
                raise rutas.Detenido()
            elif que == "fallo":
                registro.error("Análisis aparte: %s" % m[2])
                raise RuntimeError(m[1])
            elif que == "cerrado":
                if rutas.PARAR.is_set() or padre._parado:
                    raise rutas.Detenido()
                raise RuntimeError(motivo_cierre(m[1], "análisis"))
    finally:
        padre.cerrar()
        padre.esperar_salida()                       # (7-dic) que cierre solo: sus IA y su «fin normal»
        padre.matar()


# ==================================================================================================== el hijo
class _AlCanal(logging.Handler):
    """Lo que el armado anota en el registro va a la ventana (ella lo escribe)."""

    def __init__(self, enviar):
        super().__init__()
        self.enviar = enviar

    def emit(self, record):
        try:
            self.enviar(("reg", record.levelno, record.getMessage()))
        except Exception:
            pass


def hijo(direccion):
    """El proceso del armado: espera a la ventana, hace lo pedido y le cuenta todo. Devuelve el código de salida."""
    from multiprocessing.connection import Listener
    clave = os.environ.get("TRAILER_TRABAJO_CLAVE", "").encode("ascii")
    if not clave:
        return 3
    try:
        import faulthandler                          # si DaVinci tumba este Python, queda la pila (fallo_nativo.log)
        os.makedirs(os.path.dirname(rutas.REGISTRO), exist_ok=True)
        import registro                              # (4-dic) con su cabecera: fecha, versión, «trabajo», pid
        faulthandler.enable(registro.abrir_fallo_nativo("trabajo"), all_threads=True)
    except Exception:
        pass
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    listener = Listener(direccion, authkey=clave)
    vigia = threading.Timer(ESPERA_CONECTAR_S, lambda: os._exit(4))     # la ventana no vino: nadie espera esto
    vigia.daemon = True
    vigia.start()
    conn = listener.accept()
    vigia.cancel()
    candado = threading.Lock()
    silencio = {"t": time.time(), "pila": False}

    def enviar(m):
        with candado:
            try:
                conn.send(m)
            except (pickle.PicklingError, TypeError, AttributeError):
                if m and m[0] == "fin":              # un resultado raro: como texto
                    conn.send(("fin", json.loads(json.dumps(m[1], default=str))))
                else:
                    raise
        if m and m[0] != "latido":                   # (8-dic, VISTO: saltaba en el render y en las plantillas,
            silencio["t"], silencio["pila"] = time.time(), False      # que escriben por «linea» y «avance»)

    import registro
    registro._log.handlers[:] = [_AlCanal(enviar)]
    registro._log.setLevel(logging.INFO)

    def caja_negra():
        """(8-dic, VISTO: 20 min parado en «Escuchando 35 videos» a 0 % y sin saber dónde) si el armado pasa
        SILENCIO_PILA_S sin escribir, anota UNA vez en el registro dónde está cada hilo (lo de este programa)."""
        while True:
            time.sleep(30)
            if silencio["pila"] or time.time() - silencio["t"] < SILENCIO_PILA_S:
                continue
            try:
                enviar(("reg", logging.INFO, "Caja negra: el armado lleva %.0f min sin escribir; está en:\n%s" %
                        ((time.time() - silencio["t"]) / 60.0, _pilas())))
            except Exception:
                return                               # la ventana ya no está
            silencio["pila"] = True
    threading.Thread(target=caja_negra, daemon=True, name="caja_negra").start()

    def gancho(tipo, valor, tb):
        import traceback
        registro.error("Error no atrapado (armado):\n%s" % "".join(traceback.format_exception(tipo, valor, tb)))
    sys.excepthook = gancho
    threading.excepthook = lambda a: None if a.exc_type is SystemExit else gancho(a.exc_type, a.exc_value,
                                                                                   a.exc_traceback)
    _, nombre, op = conn.recv()
    # (2-dic) la puesta al día de las plantillas al abrir, igual: es de fondo y no debe frenar a la persona ni al render
    if nombre in ("plan_ventana", "plan_adelantado"):   # (5-dic) «Qué entra al video» es una vista: sin la IA grande
        os.environ["TRAILER_PLAN_VISTA"] = "1"
    # (5-dic, la persona: «consume el 100 de cpu y no avanza y va todo trabado») «Qué entra al video», también abajo
    if nombre in DE_FONDO and os.name == "nt":
        # (30-nov) el análisis corre mientras la persona usa la ventana (escribe el nombre, elige versiones): TODO este
        # proceso y lo que lance (ffmpeg, la IA) por debajo de lo normal. Con el equipo libre tarda lo mismo; con la
        # persona trabajando, ella pasa primero. (El armado sigue con su prioridad: liberar.prioridad.)
        try:
            import ctypes
            k32 = ctypes.WinDLL("kernel32")
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            k32.SetPriorityClass(k32.GetCurrentProcess(), 0x4000)      # BELOW_NORMAL_PRIORITY_CLASS
            import rendimiento                   # y sus ffmpeg / IA tambien (rutas.SIN_VENTANA los subia sobre lo normal)
            rendimiento._hijos_abajo()
        except Exception:
            pass
    elif nombre in DE_FONDO:
        try:
            os.nice(5)                           # (4-dic) en Mac igual: este proceso y sus hijos (lo heredan) por debajo
        except (AttributeError, OSError):
            pass
    # (7-dic, la persona: «no me gusta que ponga al 100 el cpu… que vaya al 85 o 90 pero no tan al tope y se siente
    # trabado») en CUALQUIER trabajo aparte (también el armado): tope duro de procesador para él y lo que lance, y sus
    # ffmpeg / IA por debajo de lo normal (antes el armado los subía a ALTA: liberar.prioridad)
    try:
        import rendimiento
        rendimiento.tope_cpu(registro.info)
        if os.name == "nt":
            rendimiento._hijos_abajo()
    except Exception:
        pass
    # (5-dic, mejoras 10-12) en cualquier trabajo aparte: si la persona usa la PC, lo pesado del programa le deja
    # núcleos rápidos libres y lee el disco en prioridad baja (rendimiento.cortesia). Lo de fondo, disco bajo siempre
    try:
        import rendimiento
        rendimiento.cortesia(disco_siempre_bajo=nombre in DE_FONDO,
                             log=registro.info)
    except Exception:
        pass

    def oir():                                       # «Cancelar» o la ventana cerrada: se para en el siguiente aviso
        while True:
            try:
                m = conn.recv()
            except (EOFError, OSError):
                rutas.PARAR.set()
                if nombre in DE_FONDO:
                    # (25-dic, VISTO: 6 preparaciones 24 min gastando procesador, con su ventana ya muerta) lo de fondo sin ventana no
                    # le sirve a nadie, y sin escribir en el registro no se enteraba
                    fin = threading.Timer(15.0, lambda: os._exit(5))
                    fin.daemon = True
                    fin.start()
                return
            if m and m[0] == "parar":
                rutas.PARAR.set()
    threading.Thread(target=oir, name="oir_ventana", daemon=True).start()

    def latir():
        while True:
            time.sleep(LATIDO_S)
            try:
                enviar(("latido",))
            except Exception:
                return
    threading.Thread(target=latir, name="latido", daemon=True).start()

    principal = threading.current_thread()

    def log(m):
        if rutas.PARAR.is_set() and threading.current_thread() is principal:
            raise rutas.Detenido()
        enviar(("linea", str(m)))

    def avance(p, t):
        enviar(("avance", int(p), str(t)))

    def despedirse(m):
        """(25-dic, VISTO en Windows 2025: «Unhandled exception in script… The pipe is being closed») La ventana puede no estar ya."""
        try:
            enviar(m)
        except (OSError, EOFError, ValueError):
            pass

    import traceback
    import motor
    try:
        if nombre not in FUNCIONES:
            raise RuntimeError("trabajo desconocido: %s" % nombre)
        if nombre == "automaticas_preparar":      # (17-dic, mejora 2346) no es de motor: las plantillas automáticas
            import automaticas
            res = automaticas.preparar(log)
        else:
            res = getattr(motor, nombre)(log, avance, **op)
        enviar(("fin", res))
    except rutas.Detenido:
        despedirse(("cancelado",))
    except BaseException as ex:                      # (un SystemExit dentro de build_trailers tambien se cuenta)
        texto = str(ex) if isinstance(ex, Exception) else "el armado se detuvo (%s)" % ex.__class__.__name__
        despedirse(("fallo", texto, traceback.format_exc()))
    try:
        time.sleep(0.2)                              # que el último mensaje salga antes de cerrar
        conn.close()
    except Exception:
        pass
    return 0

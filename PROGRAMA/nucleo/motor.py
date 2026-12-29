# -*- coding: utf-8 -*-
"""
motor.py - Motor del programa "Trailer XV automatico" (sin interfaz).

  armar(log, ...)        analiza el material y lo arma en las plantillas de DaVinci Resolve
  estado_davinci()       (conectado, proyecto) sin cambiar nada en Resolve
  resumen_carpetas()     cuantos archivos hay en cada carpeta
  huella()               firma del material (cambia al subir o terminar de copiar archivos)

Habla con DaVinci por su API de scripting (la misma que usa el MCP de Resolve), todo en local.
"""
import math
import datetime
import os
import re
import sys
import json
import time
import threading
import subprocess

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # PROGRAMA (motor esta en nucleo/)
if os.path.join(SKILL_DIR, "nucleo") not in sys.path:
    sys.path.insert(0, os.path.join(SKILL_DIR, "nucleo"))
import rutas  # noqa: E402
import analizar_material as am  # noqa: E402

BASE = rutas.BASE
BASE_DATOS = "EVENTOS"          # base de datos de Resolve donde vive el proyecto (si existe en esta compu)
PROYECTO = "EVENTOS CINEMA"     # proyecto con las plantillas universales
PROYECTOS_ANTERIORES = ["TRAILER DE XV"]   # nombre viejo: se sigue encontrando si no se ha renombrado
# (1.9.39, 1-dic, la persona: «en EVENTOS CINEMA hay demasiadas carpetas y eventos y es relajo; por cada proyecto nuevo
# ármalo desde 0 con su línea de tiempo y su material, se verá más ordenado y limpio») UN PROYECTO POR EVENTO: al armar,
# DaVinci trabaja en un proyecto con el nombre del evento, dentro de la carpeta del evento del Administrador de proyectos
# (la misma de los proyectos por video), hecho DESDE CERO con el molde de fabrica (rutas.PLANTILLAS_DRP: las 4 plantillas
# y las carpetas 01-06, el mismo con que nace EVENTOS CINEMA) una vez por armado: solo sus lineas y su material.
# EVENTOS CINEMA queda de molde y ya no se arma en el. TRAILER_PROYECTO_UNICO=1 vuelve a lo de antes.
_PROYECTO_EVENTO = {"nombre": None, "carpeta": None, "armado": None, "hecho": None, "rehacer": False}


def usar_proyecto_evento(evento, desde_cero=False):
    """Desde ahora DaVinci trabaja en el proyecto de ese evento (conectar_resolve lo abre; si no existe, lo hace).
    desde_cero: lo pide el ARMADO (una vez por armado, rutas._armado_id): el proyecto que hubiera de antes se borra de
    DaVinci y se hace de nuevo. Nada mas lo rehace (Renderizar lo editado, abrir un video: usan el que hay)."""
    if not evento or os.environ.get("TRAILER_PROYECTO_UNICO") == "1":
        return
    armado = getattr(rutas, "_armado_id", None) or _PROYECTO_EVENTO.get("armado") or time.time()
    otro = _PROYECTO_EVENTO["nombre"] != evento
    _PROYECTO_EVENTO.update(nombre=evento, carpeta=rutas.limpiar_nombre(evento), armado=armado)
    if desde_cero and _CONTINUA["activo"]:   # (1.9.40) se continua un armado cortado: lo armado se queda
        _PROYECTO_EVENTO["hecho"] = armado
    elif desde_cero and (otro or _PROYECTO_EVENTO["hecho"] != armado):
        _PROYECTO_EVENTO["rehacer"] = True
    try:
        est = leer_estado()
        if est.get("proyecto_evento") != {"nombre": evento, "carpeta": _PROYECTO_EVENTO["carpeta"]}:
            est["proyecto_evento"] = {"nombre": evento, "carpeta": _PROYECTO_EVENTO["carpeta"]}
            guardar_estado(est)
    except Exception:
        pass


def proyecto_evento():
    """(nombre, carpeta) del proyecto del evento en curso, o (None, None)."""
    if _PROYECTO_EVENTO["nombre"]:
        return _PROYECTO_EVENTO["nombre"], _PROYECTO_EVENTO["carpeta"]
    return None, None


def es_proyecto_de_trabajo(nombre):
    """True si en ese proyecto se arma: el del evento en curso, el de un evento (el de la persona) o EVENTOS CINEMA."""
    if not nombre:
        return False
    if nombre in [PROYECTO] + PROYECTOS_ANTERIORES or nombre == _PROYECTO_EVENTO["nombre"]:
        return True
    try:
        return nombre == (leer_estado().get("proyecto_evento") or {}).get("nombre")
    except Exception:
        return False


def cargar_proyecto(pm, nombre, carpeta=None):
    """LoadProject buscando primero en la carpeta del evento y luego en la raiz (LoadProject solo ve la carpeta
    abierta del Administrador de proyectos)."""
    pm.GotoRootFolder()
    if carpeta and carpeta in (pm.GetFolderListInCurrentFolder() or []):
        pm.OpenFolder(carpeta)
        p = pm.LoadProject(nombre)
        if p:
            return p
        pm.GotoRootFolder()
    return pm.LoadProject(nombre)


def proyecto_con_lineas(resolve, evento, log=print):
    """El proyecto de DaVinci donde estan las lineas armadas de ese evento: el suyo (1.9.39) o, en un evento armado
    antes, EVENTOS CINEMA. Lo deja abierto y lo devuelve (None si no esta en ninguno)."""
    pm = resolve.GetProjectManager()
    actual = pm.GetCurrentProject()
    if actual is not None and not _sin_titulo(actual.GetName()):
        rutas.guardar_proyecto(pm)
    carpeta = rutas.limpiar_nombre(evento)
    p = cargar_proyecto(pm, evento, carpeta)
    if p is not None and lineas_del_evento(p, evento):
        usar_proyecto_evento(evento)         # sin rehacerlo: lo que siga (render, reconectar) va a este
        _PROYECTO_EVENTO.update(hecho=_PROYECTO_EVENTO["armado"], rehacer=False)
        return p
    for n in [PROYECTO] + PROYECTOS_ANTERIORES:
        p = cargar_proyecto(pm, n)
        if p is not None and lineas_del_evento(p, evento):
            return p
    return None


def _abrir_proyecto_evento(pm, log):
    """Abre el proyecto del evento en curso; la primera vez de cada armado lo hace DESDE CERO (si ya existia de un
    armado anterior, se borra ese proyecto de DaVinci: nunca un archivo). Devuelve el proyecto o None."""
    nombre, carpeta = proyecto_evento()
    if not nombre:
        return None
    nuevo = bool(_PROYECTO_EVENTO["rehacer"])
    # (1.9.45, VISTO el 2-dic: DaVinci recien abierto contesto a los 20 s pero su Administrador de proyectos aun no
    # habia cargado: no abrio la carpeta del evento —que si existia— y ImportProject fallo en la raiz: «DaVinci no
    # pudo crear el proyecto») se espera a que liste sus carpetas y proyectos, y la carpeta se reintenta
    abierta = False
    t0 = time.time()
    while True:
        pm.GotoRootFolder()
        carpetas = pm.GetFolderListInCurrentFolder() or []
        proyectos = pm.GetProjectListInCurrentFolder() or []
        if carpeta not in carpetas and (carpetas or proyectos or time.time() - t0 > 20):
            pm.CreateFolder(carpeta)
        if pm.OpenFolder(carpeta):
            abierta = True
            break
        if time.time() - t0 > 30:
            break
        time.sleep(2)
    if not abierta:
        log("AVISO: DaVinci no abrió la carpeta «%s»; el proyecto del evento va en la raíz." % carpeta)
        pm.GotoRootFolder()
    existe = nombre in (pm.GetProjectListInCurrentFolder() or [])
    if existe and nuevo:
        actual = pm.GetCurrentProject()
        if actual is not None and actual.GetName() == nombre:
            pm.CloseProject(actual)          # DaVinci no borra el proyecto abierto
        if pm.DeleteProject(nombre):
            existe = False
            log("El proyecto de DaVinci de %s se hace otra vez desde cero." % nombre)
        else:
            log("AVISO: DaVinci no dejó rehacer el proyecto de %s: se arma en el que ya estaba." % nombre)
    if not existe:
        if not os.path.exists(rutas.PLANTILLAS_DRP):
            raise RuntimeError("Faltan las plantillas del programa (%s)." % rutas.PLANTILLAS_DRP)
        log("Proyecto nuevo de DaVinci para %s: desde cero, solo con las plantillas y el material de este evento."
            % nombre)
        for intento in range(4):                 # (1.9.45) recien abierto, la primera puede fallar
            if pm.ImportProject(rutas.PLANTILLAS_DRP, nombre):
                break
            if nombre in (pm.GetProjectListInCurrentFolder() or []):
                break                            # entro aunque dijo que no
            if intento == 3:
                raise RuntimeError("DaVinci no pudo crear el proyecto de %s." % nombre)
            log("DaVinci aún no deja crear el proyecto de %s: lo intento otra vez en unos segundos…" % nombre)
            time.sleep(4)
    p = pm.LoadProject(nombre)
    if p is None:                            # recien importado, a veces tarda en aparecer
        for _ in range(5):
            time.sleep(2)
            p = cargar_proyecto(pm, nombre, carpeta)
            if p is not None:
                break
    if p is not None:
        _PROYECTO_EVENTO.update(hecho=_PROYECTO_EVENTO["armado"], rehacer=False)
        try:                                     # (8-dic) abierto el del evento, DaVinci soltó la música que tenía
            import automaticas                   # abierta el proyecto de antes (el del evento o el de un video):
            automaticas.aplicar_pendientes(log, espera=10.0)    # las automáticas hechas al lado se ponen ahora
        except Exception:
            pass
        try:                                     # (2-dic) sin caché de render inteligente ni automática
            import editable
            editable.sin_cache_render(p, log)
        except Exception:
            pass
    return p
VERSIONES = ["1min", "3min", "15min", "30min"]
RENOMBRAR_ESPERAS_S = (1.0, 3.0)   # (mejora 2330) reintentos de un archivo del material que otro programa tiene abierto
SEGUNDOS = {"1min": 60, "3min": 180, "15min": 900, "30min": 1800}      # lo que dura cada version
# (15-dic, mejora 2001) la PELÍCULA (Horizontal 5, automaticas.LARGAS «TRAILER PLANTILLA 8»): otra versión del video
# largo (build_trailers «pelicula»: dura lo que dé el material, 10-20 min; aquí, lo más). Solo sale si su plantilla
# está marcada en Tráilers › 15-30 min; no va en VERSIONES (la ventana no la ofrece como duración suelta)
PELICULA = "pelicula"
SEGUNDOS[PELICULA] = 1200
# (21-dic, mejora 2390; la persona: «crea una plantilla horizontal 6 de 45 minutos») el de 45 MIN (Horizontal 6,
# automaticas.LARGAS «TRAILER PLANTILLA 10»): como la película, solo sale si su plantilla está marcada
LARGO_45 = "45min"
SEGUNDOS[LARGO_45] = 2700


def versiones_largas():
    """Las versiones que piden las plantillas LARGAS además de VERSIONES: la película, con la mejora 2001."""
    try:
        import mejoras
        return ([PELICULA] if mejoras.activa(2001) else []) + ([LARGO_45] if mejoras.activa(2390) else [])
    except Exception:
        return [PELICULA, LARGO_45]
ETIQUETA_VERTICAL = "VERTICAL"      # las lineas del formato vertical: «XV 2026-11-08 - VERTICAL 1min»
# (1.9.1) el formato vertical usa tambien lo horizontal, recortado a lo importante (build_trailers.HORIZONTAL_EN_VERTICAL)
SIN_VERTICALES = ("El formato vertical no tiene video suficiente en el material para esa duración. Suelta más "
                  "videos o arma una duración más corta.")
# Voz original (pastor, brindis, discursos) sobre la musica: como viene cada version en Ajustes. En la de 30 min va
# siempre y no se pregunta (igual que VOZ_DEFECTO / VOZ_SIEMPRE de build_trailers.py).
VOZ_DEFECTO = {"1min": False, "3min": False, "15min": True, "30min": True, "pelicula": True, "45min": True}    # (18-nov) la de 30 tambien se puede apagar
CARPETAS = am.CARPETAS          # {"foto": .../1 MATERIAL/FOTOS, "video": .../VIDEOS, "dron": .../DRON}
ESTADO = rutas.ESTADO
CANDADO = threading.Lock()      # una sola conversacion con Resolve a la vez


def linea_de_evento_abierta(r):
    """(17-dic, auditoría) La línea abierta en DaVinci SOLO si es de un evento, o None. Ruido, Nitidez e Igualar desde
    Ajustes tocaban la línea abierta sin mirar cuál era: con EVENTOS CINEMA y «TRAILER XV - 1min» a la vista, cambiaban
    los nodos de cada toma de la PLANTILLA (las plantillas no se tocan). Quien llama toma CANDADO."""
    try:
        p = r.GetProjectManager().GetCurrentProject() if r else None
        if p is None or str(p.GetName() or "").strip().upper() == PROYECTO.upper():
            return None
        tl = p.GetCurrentTimeline()
        if tl is None or str(tl.GetName() or "").strip().upper().startswith("TRAILER XV -"):
            return None
        return tl
    except Exception:
        return None

# (5-dic, VISTO: dos armados a la vez en el MISMO DaVinci —el motor corriendo desde dos sitios— se pisaron: cada uno
# rehacía su proyecto «desde cero» y al otro se le iba el media pool («'NoneType' object has no attribute
# 'GetSubFolderList'», 4 intentos y error los dos). El CANDADO de arriba es solo de ESTE proceso.) Un turno por equipo:
# un archivo con candado del sistema (se suelta solo si el proceso muere); el segundo armado ESPERA al primero.
_TURNO = {"n": 0, "f": None}
TURNO_AVISO_S = 30.0


def _ruta_turno():
    """El mismo archivo para todos (el instalado, el código, la API, un script): con casa (24-dic), en la del instalado."""
    import tempfile
    casa = rutas.casa_instalada()
    d = os.path.join(casa, "Datos", "temporal") if casa else tempfile.gettempdir()
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        d = tempfile.gettempdir()
    return os.path.join(d, "TrailerAutomatico_davinci.candado")


def _tomar_turno(f):
    """El candado del sistema sobre el archivo abierto; OSError si lo tiene otro proceso."""
    if os.name == "nt":
        import msvcrt
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


class _TurnoDaVinci:
    """with _TurnoDaVinci(log, "armado de X"): un solo trabajo del programa en DaVinci a la vez en todo el equipo
    (el instalado, el código, la API o un script). Si otro lo tiene, espera diciéndolo cada TURNO_AVISO_S (Cancelar
    corta la espera). En el mismo proceso se puede anidar."""

    def __init__(self, log, que=""):
        self.log, self.que = log, que

    def __enter__(self):
        if _TURNO["n"]:
            _TURNO["n"] += 1
            return self
        ruta, t0, dicho = _ruta_turno(), time.time(), None
        while True:
            f = None
            try:
                f = open(ruta, "a+")
                _tomar_turno(f)
                break
            except OSError:
                if f is not None:
                    f.close()
                rutas.revisar_parada()
                if dicho is None or time.time() - dicho >= TURNO_AVISO_S:
                    dicho = time.time()
                    quien = ""
                    try:
                        with open(ruta + ".txt", encoding="utf-8") as g:
                            quien = g.read().strip()[:80]
                    except OSError:
                        pass
                    self.log("Otro trabajo del programa está usando DaVinci%s: espero a que termine (%d s)…" % (
                        " (%s)" % quien if quien else "", time.time() - t0))
                time.sleep(2)
        _TURNO.update(n=1, f=f)
        try:
            with open(ruta + ".txt", "w", encoding="utf-8") as g:
                g.write("%s, desde las %s" % (self.que or "un armado", time.strftime("%H:%M")))
        except OSError:
            pass
        if dicho is not None:
            self.log("El otro trabajo terminó (esperé %.0f s): sigo." % (time.time() - t0))
        return self

    def __exit__(self, *_):
        _TURNO["n"] -= 1
        if _TURNO["n"] > 0:
            return False
        f, _TURNO["f"], _TURNO["n"] = _TURNO["f"], None, 0
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            f.close()                          # (en Mac, cerrar suelta el flock)
        except Exception:
            pass
        return False


class _DaVinciAparte:
    """(5-dic, la persona: «bajar los tiempos de entrega»; MEDIDO armando el 1 min de la boda 14-nov, 482 archivos) Con
    la ventana de DaVinci A LA VISTA, cada clip que entra al media pool y cada metadato redibuja su panel: preparar el
    media pool tarda 37 + 40 s y la línea queda en 124 s (y DaVinci se quedó sin contestar 20 s armando una plantilla);
    con la ventana MINIMIZADA, 9 + 2 s y la línea en 49 s. Mientras el programa trabaja en DaVinci su ventana se
    minimiza sin quitarle el sitio a nadie (una vez por ventana: si la persona la vuelve a abrir para mirar, se le
    respeta) y al terminar vuelve a como estaba, sin ponerse delante. Solo Windows.
    APAGADO DE FÁBRICA (solo con `TRAILER_DAVINCI_APARTE=1`): la única vez que se probó dentro del programa (19:06, 1 min
    + BODA 1-3) el media pool sí fue rápido (10 + 2 s), pero el estabilizador propio tardó 72 s en 3 planos, DaVinci dejó
    de contestar 21 s, el vigilante lo cerró y el armado ya no se recuperó (DaVinci quedó SIN ventana y sin terminar; tres
    reintentos de 3 min). Minimizado a mano ANTES de armar (19:01) fue todo bien. No se sabe aún si fue minimizarlo en
    marcha, minimizar el DaVinci recién reabierto o casualidad: no se enciende hasta probarlo más."""

    def __init__(self, log):
        self.log, self.vistas, self.hechas = log, [], []      # hechas: las que minimizó el programa (esas vuelven)
        self._fin = threading.Event()
        self._hilo = None

    @staticmethod
    def _ventanas(u):
        import ctypes
        from ctypes import wintypes
        halladas = []

        def ver(h, _):
            if u.IsWindowVisible(h):
                t = ctypes.create_unicode_buffer(200)
                u.GetWindowTextW(h, t, 200)
                if t.value.startswith("DaVinci Resolve") and " - " in t.value:      # la principal, con su proyecto
                    halladas.append(h)
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(ver), 0)
        return halladas

    def _mirar(self, u):
        while True:                                   # también la que se abra después (o tras reiniciar DaVinci)
            try:
                for h in self._ventanas(u):
                    if h not in self.vistas:
                        self.vistas.append(h)
                        if not u.IsIconic(h):
                            u.ShowWindow(h, 7)        # SW_SHOWMINNOACTIVE: minimizada, sin quitar el foco
                            self.hechas.append(h)
                            if len(self.hechas) == 1:
                                self.log("DaVinci queda minimizado mientras se trabaja (a la vista redibuja cada clip "
                                         "y tarda el doble); al terminar vuelve a su sitio.")
            except Exception:
                pass
            if self._fin.wait(2.0):
                return

    def __enter__(self):
        if os.name == "nt" and os.environ.get("TRAILER_DAVINCI_APARTE") == "1":
            try:
                import ctypes
                self._u = ctypes.windll.user32
                self._hilo = threading.Thread(target=self._mirar, args=(self._u,), daemon=True, name="davinci-aparte")
                self._hilo.start()
            except Exception:
                self._hilo = None
        return self

    def __exit__(self, *_):
        if self._hilo is None:
            return False
        self._fin.set()
        self._hilo.join(3)
        for h in self.hechas:
            try:
                if self._u.IsWindow(h) and self._u.IsIconic(h):
                    self._u.ShowWindow(h, 4)          # SW_SHOWNOACTIVATE: como estaba (también maximizada), sin activarla
            except Exception:
                pass
        return False


def _con_turno(que):
    """Decorador: la función entera (log, ...) corre con el turno de DaVinci."""
    def deco(fn):
        import functools

        @functools.wraps(fn)
        def envuelta(log, *a, **k):
            with _TurnoDaVinci(log, "%s%s" % (que, " de %s" % k["evento"] if k.get("evento") else "")), \
                    _DaVinciAparte(log):
                return fn(log, *a, **k)
        return envuelta
    return deco


_ESTADO_LEIDO = (None, "")     # (mejora 2633) (la firma del archivo, su texto) de la última vez que se abrió


def _texto_estado():
    """(22-dic, mejora 2633; VISTO en el registro de ese día: la ventana trabada 2,5 s dentro del open() del estado, al
    terminar un armado y al cerrar, con el antivirus revisando lo recién escrito) El texto del estado sin abrir otra vez
    el archivo mientras no cambie: mirar su hora y su tamaño son 0,01 ms. La firma se toma ANTES de leer: si otro lo
    cambia en medio, la próxima vez no coincide y se lee de nuevo."""
    global _ESTADO_LEIDO
    import mejoras
    s = os.stat(ESTADO)
    firma, leido = (ESTADO, s.st_mtime_ns, s.st_size, s.st_ino), _ESTADO_LEIDO
    if leido[0] == firma and mejoras.activa(2633):
        return leido[1]
    with open(ESTADO, encoding="utf-8") as f:
        texto = f.read()
    _ESTADO_LEIDO = (firma, texto)
    return texto


def estado_a_mano(cada=0.3):
    """(mejora 2633) Para la ventana: un hilo que lee el estado en cuanto otro proceso lo cambia, así cuando ella lo
    pide ya está en la memoria."""
    import mejoras
    if not mejoras.activa(2633):
        return

    def bucle():
        while True:
            try:
                _texto_estado()
            except Exception:
                pass
            time.sleep(cada)
    threading.Thread(target=bucle, name="estado", daemon=True).start()


def leer_estado():
    # (22-dic, mejora 2633; MEDIDO con otro proceso guardándolo sin parar: 1 de cada 75 lecturas caía justo en el cambio
    # del archivo, daba PermissionError y el estado salía VACÍO; quien guardara encima en ese instante borraba lo puesto)
    # se insiste hasta 0,2 s y, si sigue ocupado, vale lo último leído
    for _vez in range(40):
        try:
            return json.loads(_texto_estado())
        except PermissionError:
            time.sleep(0.005)
        except Exception:
            return {}
    try:
        return json.loads(_ESTADO_LEIDO[1])
    except Exception:
        return {}


# (2-dic, la persona: «coloco el nombre del festejado y cuando salgo y meto el material se borra, o viceversa») los
# datos que ESCRIBE la persona; cada vez que los escribe se anota la hora («_datos_t», poner_datos_evento). Quien guarde
# el estado con una copia más vieja (el análisis en otro proceso, un hilo que lo leyó antes) no los pisa.
DATOS_EVENTO = ("nombre_xv", "frase", "fecha_lugar", "tipo_evento", "fecha_evento")


def fecha_evento(est=None):
    """(3-dic, la persona: «un espacio para colocar la fecha del evento, que en los videos pones fechas equivocadas»)
    La fecha que la persona escribió junto al nombre («fecha_evento», AAAA-MM-DD) o None: manda sobre la del material
    (el reloj de las cámaras miente)."""
    f = str((est if est is not None else leer_estado()).get("fecha_evento") or "").strip()
    try:
        return datetime.date.fromisoformat(f).isoformat() if f else None
    except ValueError:
        return None


def con_fecha(analisis):
    """El análisis con la fecha que puso la persona (si la puso): la de los títulos, la tarjeta y el nombre del evento."""
    f = fecha_evento()
    if f and analisis is not None and analisis.get("fecha") != f:
        analisis = dict(analisis, fecha=f, fecha_material=analisis.get("fecha"))
    return analisis


_CANDADO_ESTADO = threading.RLock()


def poner_datos_evento(cambios):
    """Guarda lo que la persona escribió (nombre, frase, tarjeta final, tipo) y la hora en que lo escribió."""
    with _CANDADO_ESTADO:                  # (3-dic) leer y escribir juntos: nada se cuela en medio
        est = leer_estado()
        est.update(cambios)
        est["_datos_t"] = time.time()
        guardar_estado(est)
    return est


def guardar_estado(d):
    with _CANDADO_ESTADO:                  # (24-dic) comparar con lo del disco y escribir, sin que otro hilo se cuele
        _guardar_estado(d)


def _guardar_estado(d):
    try:
        actual = leer_estado()
        if float(actual.get("_datos_t") or 0) > float(d.get("_datos_t") or 0):
            for k in DATOS_EVENTO:               # lo escrito después de que se leyó esta copia se queda
                if k in actual:
                    d[k] = actual[k]
                else:
                    d.pop(k, None)
            d["_datos_t"] = actual["_datos_t"]
        # (3-dic, la persona: «suelto el material y luego cambio el nombre y desaparece el material; debe estar ahí
        # hasta que le dé Empezar») las carpetas soltadas llevan su propia hora: una copia del estado leída ANTES de
        # soltarlas (el nombre que se guarda en un hilo mientras se copia) ya no las borra al escribirse encima
        if float(actual.get("_carpetas_t") or 0) > float(d.get("_carpetas_t") or 0):
            for k in ("carpetas", "_carpetas_t"):
                if k in actual:
                    d[k] = actual[k]
                else:
                    d.pop(k, None)
        # (7-dic) la cola de eventos igual: el armado (otro proceso) guarda una copia leída antes de que la persona
        # pusiera otro evento en la cola; esa copia no la borra
        if float(actual.get("_cola_t") or 0) > float(d.get("_cola_t") or 0):
            for k in ("cola_eventos", "_cola_t"):
                if k in actual:
                    d[k] = actual[k]
                else:
                    d.pop(k, None)
    except Exception:
        pass
    am._guardar_json(ESTADO, d)            # escritura segura: si se corta la luz, el estado anterior queda entero


# ------------------------------------------------------------------ cola de eventos
# (7-dic, la persona eligió «cola de eventos: sueltas 2 o 3 eventos y los arma uno tras otro, de noche») Cada evento de
# la cola = sus carpetas (se usan donde están, como al soltar), sus nombres y su tipo. Queda en el estado («cola_eventos»,
# con su hora «_cola_t»): sobrevive a cerrar el programa. La ventana saca el siguiente al terminar bien un armado
# (trailer_xv._seguir_cola) y lo suelta como si fuera nuevo; si algo falla, la cola espera.
def leer_cola(est=None):
    """Los eventos que esperan turno, en orden: [{carpetas, nombre_xv, tipo_evento, t}]."""
    cola = (est if est is not None else leer_estado()).get("cola_eventos") or []
    return [e for e in cola if isinstance(e, dict) and e.get("carpetas")]


def _poner_cola(cola):
    with _CANDADO_ESTADO:
        est = leer_estado()
        est["cola_eventos"] = list(cola)
        est["_cola_t"] = time.time()
        guardar_estado(est)


def encolar_evento(carpetas, nombre="", tipo=""):
    """Agrega un evento al final de la cola. Devuelve la cola."""
    carpetas = [os.path.abspath(c) for c in carpetas if c]
    with _CANDADO_ESTADO:
        cola = leer_cola()
        cola.append({"carpetas": carpetas, "nombre_xv": str(nombre or "").strip(), "tipo_evento": tipo or "",
                     "t": time.time()})
        _poner_cola(cola)
    return cola


def sacar_de_cola():
    """Quita y devuelve el primero de la cola (o None)."""
    with _CANDADO_ESTADO:
        cola = leer_cola()
        if not cola:
            return None
        primero = cola.pop(0)
        _poner_cola(cola)
    return primero


def vaciar_cola():
    _poner_cola([])


def adelantar_en_cola(i):
    """(8-dic, mejora 65) El evento i de la cola pasa a ser el primero. Devuelve la cola."""
    with _CANDADO_ESTADO:
        cola = leer_cola()
        if 0 < i < len(cola):
            cola.insert(0, cola.pop(i))
            _poner_cola(cola)
    return cola


# (15-dic, mejoras 838 y 839 de las 1000) sin .lrv (la copia chica que hace la GoPro de cada toma: contaba doble) ni
# .insv (360 sin exportar: no se analiza; analizar_material lo avisa). Solo cuenta lo que de verdad se analiza.
def _mejora_839():
    try:
        import mejoras
        return mejoras.activa(1839)
    except Exception:
        return True


VIDEO_EXT = (".mp4", ".mov", ".mts", ".m2ts", ".avi", ".mkv", ".mxf", ".m4v", ".wmv") if _mejora_839() else \
    (".mp4", ".mov", ".mts", ".m2ts", ".avi", ".mkv", ".insv", ".lrv")


def medir_evento_cola(e):
    """(8-dic, mejora 65) (videos, GB, los que aún no están analizados) de las carpetas de un evento de la cola (solo se cuentan, no se
    abren). (25-dic) Uno ya analizado salía en la cola con el tiempo de analizarlo entero."""
    n, b, faltan = 0, 0, 0
    try:
        fichas = am.fichas_de(e.get("carpetas") or [])
    except Exception:
        fichas = {}
    for c in e.get("carpetas") or []:
        for raiz, _dirs, archivos in os.walk(c):
            for a in archivos:
                if a.lower().endswith(VIDEO_EXT):
                    n += 1
                    ruta = os.path.join(raiz, a)
                    try:
                        b += os.path.getsize(ruta)
                        faltan += am.que_le_falta(fichas.get(am._clave(ruta)) or {}) == "falta"
                    except OSError:
                        faltan += 1
    return n, b / 1e9, faltan


def nombre_en_cola(e):
    """Cómo se llama un evento de la cola: sus nombres o, si no los tiene, su carpeta."""
    return str(e.get("nombre_xv") or "").strip() or os.path.basename(
        os.path.normpath((e.get("carpetas") or ["evento"])[0]))


# (1.9.40, la persona: «que detecte dónde se quedó y que continúe si cierro el programa, si cierro DaVinci o si apago
# la máquina») El armado anota lo que ya terminó (pases armados, plantillas, videos renderizados) en
# armado_en_curso.json, junto al estado (escritura segura). Si se corta, al abrir se ofrece continuar
# (armar_todo(continuar=True)): el proyecto del evento NO se rehace, lo armado y lo renderizado se saltan y solo se hace
# lo que falta. Al terminar bien queda vacío. El vigía de DaVinci (reintentar) también continúa en vez de empezar de 0.
PENDIENTE = os.path.join(os.path.dirname(ESTADO), "armado_en_curso.json")
_CANDADO_PEND = threading.Lock()
_CONTINUA = {"activo": False}


def _con_que():
    """«propio» si aquí se arma sin DaVinci. (25-dic) Un armado a medias solo sigue con lo mismo con que empezó: lo ya armado
    está en los proyectos de DaVinci o en los del motor propio, no en los dos. Si se cambia en Ajustes, espera a que se vuelva."""
    return "propio" if os.environ.get("TRAILER_EDITOR", "").strip().lower() == "propio" else ""


def leer_pendiente():
    """Lo anotado del armado que quedó a medias, o None."""
    try:
        with open(PENDIENTE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    return d if isinstance(d, dict) and isinstance(d.get("op"), dict) and (d.get("editor") or "") == _con_que() else None


def _anotar(**cambios):
    with _CANDADO_PEND:
        d = leer_pendiente() if "op" not in cambios else {}
        if d is None:
            return
        d.update(cambios)
        d["cuando"] = time.strftime("%Y-%m-%d %H:%M")
        if "op" in cambios and _con_que():
            d["editor"] = _con_que()
        try:
            am._guardar_json(PENDIENTE, d)
        except Exception:
            pass


def _anotar_en(clave, valor, sub=None):
    """Agrega valor a la lista d[clave] (o d[clave][sub] = valor) del armado en curso."""
    with _CANDADO_PEND:
        d = leer_pendiente()
        if d is None:
            return
        if sub is not None:
            d.setdefault(clave, {})[sub] = valor
        elif valor not in d.setdefault(clave, []):
            d[clave].append(valor)
        try:
            am._guardar_json(PENDIENTE, d)
        except Exception:
            pass


def olvidar_pendiente():
    """El armado terminó (o la persona no quiere continuarlo): ya no hay nada a medias."""
    with _CANDADO_PEND:
        try:
            if os.path.exists(PENDIENTE):
                am._guardar_json(PENDIENTE, {})
        except Exception:
            pass


def marcar_renderizado(timeline, ruta):
    """renderizar.terminar: ese video ya salió del render y quedó terminado en su carpeta."""
    _anotar_en("renderizadas", [timeline, ruta])


def _ya_renderizados(pend):
    """[(timeline, True, ruta)] de lo renderizado antes del corte que sigue en el disco (.mov o ya en .mp4)."""
    out = []
    for t, r in (pend or {}).get("renderizadas") or []:
        for x in (r, os.path.splitext(r)[0] + ".mp4"):
            if x and os.path.exists(x) and os.path.getsize(x) > 0:
                out.append((t, True, x))
                break
    return out


def _vertical_solo_elegido():
    """(18-dic, mejora 2375, la persona: «no lo activé y no tuvo que salir ninguno», tras un armado que sacó el VERTICAL
    1 min sin elegir ningún vertical) ¿El vertical de 1 min sale solo si se elige en «Vertical»? (apagada: siempre)"""
    try:
        import mejoras
        return mejoras.activa(2375)
    except Exception:
        return False


def _vertical_1min(pedidas):
    """(7-dic, la persona: «el video de 1 minuto tiene que también funcionar en horizontal y en vertical, así con la
    misma música»; 18-dic: solo con la mejora 2375 apagada, ver _vertical_solo_elegido)
    Con el de 1 min horizontal armado sale SIEMPRE su VERTICAL 1 min, haya o no videos verticales (antes,
    1.5.7, solo con verticales): lo vertical entero y lo horizontal recortado a lo importante (vertical.py). La música es
    la misma: la de la plantilla de 1 min o la canción de la persona (musica_propia._plan_1min y zonas_1min no miran el
    formato). None si no va; si va, de qué se arma (para el registro)."""
    if "1min" not in (pedidas or []):
        return None
    vids = [i for i in (am.leer_ultimo().get("items") or []) if i.get("tipo") in ("video", "dron")
            and not i.get("descartar")]
    if not vids:
        return None
    nv = sum(1 for i in vids if i.get("tipo") == "video" and not i.get("horizontal", True))
    return ("%d videos verticales y lo horizontal recortado a lo importante" % nv) if nv else         "lo horizontal recortado a lo importante"


def _entrega_vertical(version):
    """(1.9.41) El VERTICAL que se suma solo tambien cuenta para el nombre de los archivos (rutas.nombre_entrega)."""
    est = leer_estado()
    ve = est.setdefault("versiones_entrega", {})
    if version not in (ve.get("vertical") or []):
        ve["vertical"] = list(ve.get("vertical") or []) + [version]
        guardar_estado(est)


HOJA_DESDE_S = 600.0         # (1.9.34) solo los videos de 10 min o mas (15 y 30)
HILOS_HOJAS = 2               # (4-dic) hojas a la vez (la tarjeta lee los cuadros clave)
HOJA_CUADROS = 240           # como mucho estos cuadros por hoja (8 por fila)
# la fuente de los tiempos (sin ella drawtext busca fontconfig y ffmpeg se cae en Windows)
HOJA_FUENTE = "C\\:/Windows/Fonts/arial.ttf" if os.name == "nt" else "/System/Library/Fonts/Supplemental/Arial.ttf"


def puntaje_hoja(hoja, ancho_celda=320, arriba=22):
    """(8-dic, mejora 48) Puntaje 0-100 de un video por su hoja de contacto (o los bytes JPG de una): cada celda es un
    cuadro clave; cuenta las NEGRAS (luz media < 8), las OSCURAS (< 28) y las BORROSAS (enfoque < 1/4 de la mediana
    del mismo video: lo de ese video es la vara, no un numero fijo). Sin la franja de arriba (la hora escrita).
    Devuelve {"puntaje", "celdas", "negras", "oscuras", "borrosas"} o None."""
    try:
        import io
        import numpy as np
        from PIL import Image
        im = Image.open(io.BytesIO(hoja) if isinstance(hoja, (bytes, bytearray)) else hoja).convert("L")
        g = np.asarray(im, np.float32)
        cw = int(ancho_celda)
        ch = next((h for h in (int(round(cw * 9 / 16.0 / 2.0)) * 2, int(round(cw * 16 / 9.0 / 2.0)) * 2)
                   if g.shape[0] % h == 0), None)          # 16:9 o 9:16
        if not ch:
            return None
        filas, cols = g.shape[0] // ch, g.shape[1] // cw
        luz, nit = [], []
        for f in range(filas):
            for c in range(cols):
                cel = g[f * ch + arriba:(f + 1) * ch, c * cw:(c + 1) * cw]
                lap = cel[1:-1, 1:-1] * 4 - cel[:-2, 1:-1] - cel[2:, 1:-1] - cel[1:-1, :-2] - cel[1:-1, 2:]
                luz.append(float(cel.mean()))
                nit.append(float(lap.var()))
        while luz and luz[-1] < 1 and nit[-1] < 1:                  # el relleno negro del ultimo renglon
            luz.pop()
            nit.pop()
        if not luz:
            return None
        n = len(luz)
        med = float(np.median(nit)) or 1.0
        negras = sum(1 for l in luz if l < 8)
        oscuras = sum(1 for l in luz if 8 <= l < 28)
        borrosas = sum(1 for l, v in zip(luz, nit) if l >= 28 and v < med / 4.0)
        p = 100.0 - 100.0 * negras / n - 50.0 * oscuras / n - 40.0 * borrosas / n
        return {"puntaje": int(max(0, min(100, round(p)))), "celdas": n, "negras": negras, "oscuras": oscuras,
                "borrosas": borrosas}
    except Exception:
        return None


def _decir_puntaje(ruta, r, log):
    if not r:
        return
    extra = ", ".join("%d %s" % (r[k], k) for k in ("negras", "oscuras", "borrosas") if r[k])
    log("Calidad de %s: %d/100 (%d cuadros mirados%s)" % (
        os.path.splitext(os.path.basename(ruta))[0], r["puntaje"], r["celdas"], "; " + extra if extra else ""))


def _puntaje_corto(ruta, dur, log):
    """(8-dic, mejora 48) Los de menos de 10 min no guardan hoja: el mosaico va a memoria solo para el puntaje."""
    import subprocess
    if dur <= 0:
        return
    paso = max(1.0, dur / 48.0)
    filas = int(math.ceil(dur / paso / 8.0))
    for acel in (["-hwaccel", "auto"], []):
        try:
            r = subprocess.run(["ffmpeg", "-v", "error"] + acel + ["-skip_frame", "nokey", "-i", ruta, "-vf",
                                "fps=1/%.3f,scale=320:180,tile=8x%d" % (paso, filas), "-frames:v", "1",
                                "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"],
                               capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA)
            if r.stdout:
                _decir_puntaje(ruta, puntaje_hoja(r.stdout, 320, 0), log)
                return
        except Exception:
            pass


def _mejora_hoja_gpu():
    try:
        import mejoras
        return mejoras.activa(1329)
    except Exception:
        return True


def hojas_de_contacto(evento, videos, log=print):
    """(1.9.34, propuesta 10 elegida: «hoja de contacto automática») Al terminar, de cada video largo una hoja con un
    cuadro cada pocos segundos (EVENTO TERMINADO - <evento>/HOJAS DE CONTACTO/<video>.jpg): se revisa en un minuto sin ver
    los 30. Solo los cuadros clave (rapido: no decodifica todo el video). Nunca frena la entrega."""
    import subprocess
    try:
        carpeta = rutas.por_dentro(evento, "HOJAS DE CONTACTO")     # (7-dic) por dentro: fuera solo los videos
    except Exception:
        return 0

    def una(ruta):
        try:
            sw = None
            if _mejora_hoja_gpu():
                d = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=pix_fmt:format=duration", "-of", "json", ruta], capture_output=True, text=True,
                                   errors="replace", timeout=60, creationflags=rutas.SIN_VENTANA)
                j = json.loads(d.stdout or "{}")
                dur = float((j.get("format") or {}).get("duration") or 0)
                fmt = ((j.get("streams") or [{}])[0] or {}).get("pix_fmt") or ""
                sw = {"yuv420p10le": "p010le", "yuv420p": "nv12", "yuvj420p": "nv12"}.get(fmt) if os.name == "nt" else None
            else:
                d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta],
                                   capture_output=True, text=True, errors="replace", timeout=60, creationflags=rutas.SIN_VENTANA)
                dur = float((d.stdout or "0").strip() or 0)
            if dur < HOJA_DESDE_S:
                _puntaje_corto(ruta, dur, log)
                return False
            paso = max(5.0, dur / HOJA_CUADROS)
            filas = int(math.ceil(dur / paso / 8.0))
            os.makedirs(carpeta, exist_ok=True)
            salida = os.path.join(carpeta, os.path.splitext(os.path.basename(ruta))[0] + ".jpg")
            filtro = ("fps=1/%.3f,scale=320:-2,drawtext=fontfile='%s':text='%%{pts\\:hms}':x=4:y=4:fontsize=14:"
                      "fontcolor=white:box=1:boxcolor=black@0.5,tile=8x%d" % (paso, HOJA_FUENTE, filas))
            # (4-dic, MEDIDO con los dos videos largos de una boda: con el procesador 56 s; por la tarjeta 10 s y dos a
            # la vez 6 s, la hoja idéntica píxel a píxel) los cuadros clave por la tarjeta (-hwaccel auto) y, si no
            # puede, con el procesador como antes
            lecturas = [(["-hwaccel", "auto"], filtro), ([], filtro)]
            if sw:
                # (15-dic, mejora 1329) los cuadros clave quedan en la tarjeta y fps elige ANTES de bajarlos: bajan solo
                # los de la hoja. MEDIDO: 13 min 3,6-4,3 s -> 2,8-2,9; 26 min 6,7-7,2 -> 4,9-5,3; la hoja idéntica
                # byte a byte (mismo md5). Sin NVIDIA falla al momento y sigue como antes
                lecturas.insert(0, (["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"],
                                    filtro.replace(",scale=320:-2,", ",hwdownload,format=%s,scale=320:-2," % sw, 1)))
            for acel, vf in lecturas:
                try:
                    os.remove(salida)
                except OSError:
                    pass
                r = subprocess.run(["ffmpeg", "-v", "error", "-y"] + acel + ["-skip_frame", "nokey", "-i", ruta, "-vf",
                                    vf, "-frames:v", "1", "-q:v", "4", salida],
                                   capture_output=True, timeout=900, creationflags=rutas.SIN_VENTANA)
                if r.returncode == 0 and os.path.isfile(salida) and os.path.getsize(salida) > 0:
                    _decir_puntaje(ruta, puntaje_hoja(salida, 320), log)
                    return True
            return os.path.isfile(salida)
        except Exception as ex:
            log("Aviso: no se pudo hacer la hoja de contacto de %s (%s)" % (os.path.basename(ruta), ex))
            return False
    lista = [v[2] for v in videos or [] if len(v) > 2 and v[1] and v[2] and os.path.isfile(v[2])]
    n = 0
    if lista:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(min(HILOS_HOJAS, len(lista))) as ex:
            n = sum(1 for ok in ex.map(una, lista) if ok)
    if n:
        log("Hojas de contacto de los videos largos: %s" % carpeta)
    return n


def marcar_terminado(evento, videos):
    """El evento ya tiene su EVENTO TERMINADO con al menos un video bueno: lo siguiente que se suelte empieza un evento
    nuevo (la persona, 2026-11-16: «al terminar el anterior»). videos = [(linea, ok, ruta)] de renderizar."""
    if evento and any(ok for _, ok, _ in videos or []):
        est = leer_estado()
        est["terminado"] = evento
        est["terminado_t"] = time.time()       # (2-dic) lo escrito después ya es del evento que viene
        guardar_estado(est)


def evento_terminado():
    """El nombre del evento que hay en 1 MATERIAL si ya quedo terminado (con sus videos), o ''."""
    est = leer_estado()
    terminado = est.get("terminado") or ""
    return terminado if terminado == est.get("evento") else ""


# ------------------------------------------------------------------ prevenir errores
class SinDormir:
    """Mientras arma y renderiza, que la PC no se suspenda NI se apague la pantalla: con la pantalla apagada DaVinci
    entra en su «modo de suspension» y un analisis de IntelliSearch se quedo atascado para siempre (2026-11-14).
    Va en el hilo que trabaja: en Windows el pedido vale mientras ese hilo lo mantenga; en Mac lo sostiene
    `caffeinate`."""
    def __enter__(self):
        self.proc = None
        try:
            if rutas.ES_WIN:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002)   # CONTINUOUS | SYSTEM | DISPLAY
            elif sys.platform == "darwin":
                self.proc = subprocess.Popen(["caffeinate", "-d", "-i", "-w", str(os.getpid())])
        except Exception:
            pass
        return self

    def __exit__(self, *_):
        try:
            if rutas.ES_WIN:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
            elif self.proc is not None:
                self.proc.terminate()
        except Exception:
            pass


# (1-dic, la persona: «que lo muestre el programa a la hora de armar… ya que sabes que siempre va a sacar ese
# resultado») lo que pesa cada video al salir con el preajuste de entrega (entrega/preajuste.py: H.265 1080p a
# 25 000 kb/s VBR + AAC 320). MEDIDO en la boda 14-nov zona 11: 1 min 181 MB, 3 min 338 MB (2:55, armado como la
# referencia: el VBR baja a 16 Mb/s), 15 min 2,77 GB y 30 min 5,53 GB (25,3-25,8 Mb/s). El 3 min de la plantilla de
# DaVinci (sin la referencia) va como los demas, ~185 MB/min. Vertical 9:16: los mismos pixeles, lo mismo. En 4K
# (80 000 kb/s) MEDIDO x3,16 (16 s de dron 4K y la 069: 26,7 -> 84,4 Mb/s). Antes: 0,1/0,25/1,1/2,2 GB (~71 MB/min,
# de cuando DaVinci sacaba ~9,6 Mb/s) y x2,5 en 4K: el chequeo de espacio se quedaba corto.
GB_POR_VERSION = {"1min": 0.181, "3min": 0.338, "15min": 2.77, "30min": 5.53, "pelicula": 3.7, "45min": 8.3}   # la película: 20 min
GB_3MIN_PLANTILLA = 0.555
FACTOR_4K = 5.0 if rutas.mejora(3211) else 2.0      # (28-dic, 3211: a 50 Mbps, dos veces y media lo de antes) (27-dic, MEDIDO: los mismos siete trozos, 19,6 MB en 1080p y 39,3 en 4K de verdad con «H.265 Master»)


def _en_4k():
    try:
        import preajuste
        return preajuste.en_4k()
    except Exception:
        return False


def gb_video(version, cuatro_k=False, tres_referencia=True):
    """GB que pesa un video terminado de esa duracion (sin leer el disco: el estado lo pasa quien llama)."""
    gb = GB_3MIN_PLANTILLA if version == "3min" and not tres_referencia else GB_POR_VERSION.get(version, 5.53)
    return gb * (FACTOR_4K if cuatro_k else 1.0)


def texto_peso(gb):
    """0,181 -> «180 MB»; 2,77 -> «2,8 GB»."""
    return ("%d MB" % max(10, int(round(gb * 1000.0, -1)))) if gb < 0.995 else ("%.1f GB" % gb).replace(".", ",")


def espacio_para_render(versiones):
    """(libre_gb, necesita_gb) en el disco donde quedan los EVENTO TERMINADO (con margen para el masterizado)."""
    import shutil
    d = rutas.TERMINADOS
    while d and not os.path.isdir(d):
        d = os.path.dirname(d)
    libre = shutil.disk_usage(d or rutas.BASE).free / 1e9
    est = leer_estado()
    return libre, sum(gb_video(v, bool(est.get("entrega_4k")) or _en_4k(), est.get("tres_min_referencia") is True)
                      for v in versiones or VERSIONES) * 2 + 1.0


def esperar_copias(log, max_s=180):
    """Si algo de 1 MATERIAL se esta copiando todavia (el Explorador / Finder), espera a que termine: un video a medio
    copiar se leeria cortado."""
    limite = time.time() + max_s
    avisado = False
    while time.time() < limite:
        rutas.revisar_parada()                    # (1.8.0) «Cancelar» corta tambien esta espera (hasta 3 min)
        ahora = time.time()
        recientes = []
        for _, ruta in am.listar(BASE):
            try:
                if ahora - os.path.getmtime(ruta) < 15:
                    recientes.append(ruta)
            except OSError:
                pass
        if not recientes:
            return True
        tam = {r: os.path.getsize(r) for r in recientes if os.path.exists(r)}
        time.sleep(3)
        if all(os.path.exists(r) and os.path.getsize(r) == t for r, t in tam.items()) and \
                all(time.time() - os.path.getmtime(r) >= 6 for r in tam if os.path.exists(r)):
            return True
        if not avisado:
            log("Esperando a que termine de copiarse el material (%s…)." % os.path.basename(recientes[0]))
            avisado = True
    log("Aviso: hay archivos que siguen cambiando; sigo con lo que hay.")
    return False


def huella():
    return am.huella(BASE)


def resumen_carpetas():
    cuenta = dict.fromkeys(CARPETAS, 0)
    for tipo, _ in am.listar(BASE):
        cuenta[tipo] += 1
    return cuenta


# Lo minimo para armar: al menos un video. Las 8 fotos de la intro (y la del final) salen de capturas del video si no hay
# fotos JPG (1.5.7, la persona: «si no hay fotos para la intro tomas capturas del video»). El dron es opcional.
MINIMOS = {"foto": 0, "video": 1, "dron": 0}
FOTOS_INTRO = 9                                   # 8 en la intro y 1 al final
FOTOS_CIERRE = 8                                  # (mejora 2641) y las del final con el nombre (armar_ref.FINAL_FOTOS_N)
FOTOS_DE_SOBRA = 12                               # (2706) con estas del evento, la intro sale entera aunque unas no valgan
NOMBRE_CARPETA = {"foto": "FOTOS", "video": "VIDEOS", "dron": "DRON"}


def revisar_material():
    """{"cuenta": {tipo: n}, "faltan": [(tipo, cuantos_faltan)], "ok": bool}"""
    cuenta = resumen_carpetas()
    faltan = [(t, m - cuenta[t]) for t, m in MINIMOS.items() if cuenta[t] < m]
    return {"cuenta": cuenta, "faltan": faltan, "ok": not faltan}


RAW = {".cr2", ".cr3", ".nef", ".arw", ".dng", ".raf", ".orf", ".rw2", ".srw"}
CARPETAS_DRON = am.CARPETAS_DRON
tipo_de_archivo = am.tipo_de_archivo        # solo JPG como foto (1.5.7); dron por nombre o carpeta


class Cancelado(Exception):
    pass


def _fecha_rapida(ruta, tipo):
    """El dia de un archivo sin analizarlo entero: EXIF de la foto, nombre (DJI, Pixel, Samsung) o fecha del archivo."""
    import datetime
    try:
        if tipo == "foto" and am.Image is not None:
            with am.Image.open(ruta) as im:
                ex = im.getexif()
                try:
                    sub = ex.get_ifd(0x8769)
                except Exception:
                    sub = {}
                d = am._fecha(sub.get(36867) or sub.get(36868) or ex.get(306))
                if d:
                    return am._jornada(d)
        d = am._hora_de_nombre(os.path.basename(ruta))
        if d:
            return am._jornada(d)
        return am._jornada(datetime.datetime.fromtimestamp(os.path.getmtime(ruta)))
    except Exception:
        return None


def examinar_origen(rutas_origen, forzar_tipo=None):
    """Mira lo que se quiere agregar SIN copiar nada: {"pares": [(ruta, tipo)], "cuenta": {tipo: n}, "bytes": total,
    "otros": {".ext": n} (lo que no se usa: RAW, documentos...), "fecha": "AAAA-MM-DD" | None, "nombre": carpeta soltada}."""
    from collections import Counter
    archivos = []
    for r in rutas_origen:
        if os.path.isdir(r):
            for d, dirs, fs in os.walk(r):
                dirs[:] = sorted(x for x in dirs if not x.startswith((".", "$")) and x.lower() != "anteriores")
                archivos += [os.path.join(d, f) for f in sorted(fs)]
        elif os.path.isfile(r):
            archivos.append(r)
    pares, otros, total = [], Counter(), 0
    for a in archivos:
        nombre = os.path.basename(a)
        if nombre.startswith((".", "~")) or nombre.lower() in ("thumbs.db", "desktop.ini"):
            continue                          # "._DSC0001.JPG" de la Mac en discos externos, temporales
        t = tipo_de_archivo(a)
        if t is not None:
            try:
                tam = os.path.getsize(a)
            except OSError:
                continue
            if tam == 0:
                otros["vacíos"] += 1
                continue
        if t is None:
            otros[os.path.splitext(a)[1].lower() or "sin extensión"] += 1
            continue
        if forzar_tipo:                       # "Agregar" de una carpeta concreta: fotos con fotos, videos con videos
            if (forzar_tipo == "foto") != (t == "foto"):
                continue
            t = forzar_tipo
        pares.append((a, t))
        total += tam
    cuenta = {t: sum(1 for _, x in pares if x == t) for t in CARPETAS}
    votos = Counter()
    for tipo, cuantos in (("foto", 16), ("video", 8), ("dron", 4)):
        grupo = [a for a, t in pares if t == tipo]
        paso = max(1, len(grupo) // cuantos)
        for a in grupo[::paso][:cuantos]:
            d = _fecha_rapida(a, tipo)
            if d:
                votos[d] += 2 if tipo == "foto" else 1
    fecha = votos.most_common(1)[0][0].isoformat() if votos else None
    primero = rutas_origen[0] if rutas_origen else ""
    nombre = os.path.basename(primero.rstrip("\\/")) if os.path.isdir(primero) else ""
    return {"pares": pares, "cuenta": cuenta, "bytes": total, "otros": dict(otros), "fecha": fecha, "nombre": nombre}


def texto_otros(otros):
    """'12 RAW (.nef) · 3 .txt' para avisar de lo que no se uso."""
    if not otros:
        return ""
    raw = sum(n for e, n in otros.items() if e in RAW)
    partes = []
    if raw:
        partes.append("%d RAW (%s): usa los JPG" % (raw, ", ".join(sorted(e for e in otros if e in RAW))))
    resto = sorted(((n, e) for e, n in otros.items() if e not in RAW), reverse=True)
    partes += [("%d vacío%s" % (n, "s" if n > 1 else "")) if e == "vacíos" else "%d %s" % (n, e) for n, e in resto[:4]]
    return " · ".join(partes)


def evento_actual():
    """(nombre, fecha) del material que hay ahora en 1 MATERIAL, segun el ultimo analisis; (None, None) si esta vacio."""
    if not any(resumen_carpetas().values()):
        return None, None
    fecha = None
    try:
        with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
            fecha = json.load(f).get("fecha")
    except Exception:
        pass
    if not fecha:                             # sin analizar todavia: una mirada rapida a lo que hay
        from collections import Counter
        votos = Counter()
        lista = am.listar(BASE)
        for tipo, ruta in lista[::max(1, len(lista) // 20)][:20]:
            d = _fecha_rapida(ruta, tipo)
            if d:
                votos[d] += 1
        fecha = votos.most_common(1)[0][0].isoformat() if votos else None
    return leer_estado().get("evento") or fecha or "evento anterior", fecha


def es_evento_nuevo():
    """(1.5.7) Lo que se suelta se une al evento que hay; solo si ese ya quedo terminado (con su EVENTO TERMINADO y sus
    videos) lo soltado empieza un evento nuevo. Devuelve el nombre del terminado o ''."""
    if not any(resumen_carpetas().values()):
        return ""
    return evento_terminado()


def archivar_material(nombre):
    """Evento nuevo: lo que hay en FOTOS / VIDEOS / DRON pasa a 1 MATERIAL/ANTERIORES/<nombre>/ (no se borra nada) y los
    textos del evento (nombres, frase, fecha) quedan en blanco. Devuelve (carpeta, cuantos)."""
    import re
    import shutil
    limpio = re.sub(r'[\\/:*?"<>|]+', " ", str(nombre or "evento anterior")).strip() or "evento anterior"
    destino = os.path.join(rutas.MATERIAL, "ANTERIORES", limpio)
    k = 2
    while os.path.exists(destino) and os.listdir(destino):
        destino = os.path.join(rutas.MATERIAL, "ANTERIORES", "%s (%d)" % (limpio, k))
        k += 1
    n = 0
    for t, carpeta in CARPETAS.items():
        if not os.path.isdir(carpeta):
            continue
        for f in os.listdir(carpeta):
            sub = os.path.join(destino, NOMBRE_CARPETA[t])
            os.makedirs(sub, exist_ok=True)
            shutil.move(os.path.join(carpeta, f), os.path.join(sub, f))
            n += 1
    if os.path.exists(rutas.CLASIFICACION):               # las correcciones a mano eran de ESE evento
        os.makedirs(destino, exist_ok=True)
        shutil.move(rutas.CLASIFICACION, os.path.join(destino, os.path.basename(rutas.CLASIFICACION)))
    if os.path.isdir(rutas.CAPTURAS):                     # las capturas de la intro eran de ESE evento
        os.makedirs(destino, exist_ok=True)
        shutil.move(rutas.CAPTURAS, os.path.join(destino, "CAPTURAS"))
    est = leer_estado()
    # (2-dic) el nombre (y la frase, la tarjeta) que la persona escribió DESPUÉS de terminar el evento anterior es del
    # nuevo: no se borra
    # (un evento terminado con una versión anterior no tiene «terminado_t»: lo escrito con hora es de ahora)
    nuevos = float(est.get("_datos_t") or 0) > float(est.get("terminado_t") or 0) and bool(est.get("_datos_t"))
    for clave in ("nombre_xv", "frase", "fecha_lugar", "fecha_evento", "evento_manual", "evento", "huella", "timelines", "resumen_versiones",
                  "terminado", "carpetas", "sin_renombrar"):
        if nuevos and clave in DATOS_EVENTO:
            continue
        est.pop(clave, None)
    import otro
    if not nuevos and otro.es(est.get("tipo_evento")):   # (25-dic) un «Otro» no se hereda: vuelve la fiesta de antes de él
        est["tipo_evento"] = str(est.get("tipo_fiesta") or "boda")
    est["_datos_t"] = est["_carpetas_t"] = time.time()   # lo borrado (o lo que queda) manda sobre copias viejas
    guardar_estado(est)
    return destino, n


def usar_carpeta(carpeta, anterior=None):
    """(1.5.7, la persona: «si te arrastran la carpeta, es la ruta donde está») La carpeta soltada se usa DONDE ESTA: no
    se copia nada. Se une a las del evento; si el anterior ya estaba terminado (anterior = su nombre) empieza un evento
    nuevo (sus textos quedan en blanco y lo suyo se guarda en ANTERIORES). Nada se borra. Devuelve las carpetas."""
    if anterior:
        archivar_material(anterior)
    with _CANDADO_ESTADO:
        return _unir_carpeta(carpeta)


def quitar_carpeta(carpeta):
    """(8-dic, mejora 64) La ficha de la sala con su «×»: la carpeta deja de ser parte del evento (sale de la lista
    «carpetas»). NO se borra ni se mueve nada: sus archivos siguen donde están y su análisis guardado sigue valiendo
    si se vuelve a soltar. Devuelve las carpetas que quedan."""
    with _CANDADO_ESTADO:
        est = leer_estado()
        quitar = os.path.normcase(os.path.abspath(carpeta))
        lista = [c for c in est.get("carpetas") or [] if isinstance(c, str)
                 and os.path.normcase(os.path.abspath(c)) != quitar]
        est["carpetas"] = lista
        est["_carpetas_t"] = time.time()
        guardar_estado(est)
        return lista


def _unir_carpeta(carpeta):
    est = leer_estado()
    # (3-dic) una carpeta que no se ve ahora (memoria USB desconectada) NO se quita: al armar se avisa que falta
    lista = [c for c in est.get("carpetas") or [] if isinstance(c, str)]
    nueva = os.path.abspath(carpeta)
    if os.path.normcase(nueva) not in [os.path.normcase(os.path.abspath(c)) for c in lista]:
        lista.append(nueva)
    est["carpetas"] = lista
    est["_carpetas_t"] = time.time()
    guardar_estado(est)
    return lista


MOMENTO_NOMBRE = {"MAQUILLAJE": "MAQUILLAJE", "IGLESIA": "CEREMONIA", "FIESTA": "FIESTA"}


def _de_carpetas_evento(ruta):
    r = os.path.normcase(os.path.abspath(ruta))
    caps = os.path.normcase(os.path.abspath(rutas.CAPTURAS))
    return any(r.startswith(c + os.sep) for c in (os.path.normcase(os.path.abspath(x)) for x in rutas.fuentes())
               if c != caps)


# (8-dic tarde, la persona: «mejora más el análisis y los metadatos de los archivos originales», «no importa que sea
# largo el nombre pero que contenga todo lo necesario para saber que el análisis es profesional», «si hay tomas malas
# que hay que recortar anótalo») el nombre dice TODO lo que el análisis sabe de la toma:
#   VIDEO VERTICAL 007 B-ROLL (TOMA DE APOYO) (MAQUILLAJE) - LUGAR DE CEREMONIA PREPARADO CON SILLAS Y ARCO - SIN LOS
#   NOVIOS - BELLEZA 8 DE 10 - USAR 0-3 S - RECORTAR 3-6,5 S (MOVIDA).MOV
# tipo y número (el número es SUYO para siempre) · papel (A-roll / B-roll) · momento · lo que ve la IA · momentos
# clave con su segundo · quién sale · belleza · qué tramo se usa y cuál se recorta, con su motivo.
NOMBRE_RUTA_MAX = 235         # largo de la ruta entera (Windows corta en 260; los proxies y DaVinci la repiten)
NOMBRE_ESCENA_MAX = 70
NOMBRE_PROXY_COLA = 24        # lo que el proxy le añade al nombre («_1920x1080_proxy.mov»)
NOMBRE_QUE_PASA_MAX = 110     # lo que la IA vio de principio a fin (ia["detalle"]["que_pasa"])
NOMBRE_CLAVE_MIN = 0.8        # un momento clave entra al nombre desde esta seguridad
# (22-dic, mejora 2596; MEDIDO en tres eventos: 72 de 139 videos con un nombre que no decía QUÉ se ve —los valses, el
# brindis, la misa—: los tramos de USAR y RECORTAR se comían el sitio, y esos van enteros dentro del archivo)
NOMBRE_VE_MIN = 60            # letras que lo que se ve tiene aseguradas: los cortes se acortan antes, con su «(+N)»
_NO_VALE_EN_NOMBRE = re.compile(r'[<>:"/\\|?*\x00-\x1f.]+')


def _para_nombre(texto, tope=None):
    """Texto listo para un nombre de archivo: mayúsculas, sin tildes ni signos que Windows no acepta, sin puntos."""
    import unicodedata
    t = unicodedata.normalize("NFD", str(texto or "").replace("ñ", "\x01").replace("Ñ", "\x01"))
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn").replace("\x01", "Ñ")
    t = re.sub(r"\s+", " ", _NO_VALE_EN_NOMBRE.sub(" ", t)).strip(" -").upper()
    if tope and len(t) > tope:
        t = _sin_cola_suelta(t[:tope].rsplit(" ", 1)[0])
    return t


_COLA_SUELTA = {"DE", "DEL", "LA", "EL", "LOS", "LAS", "UN", "UNA", "UNOS", "UNAS", "CON", "EN", "Y", "O", "A", "AL",
                "POR", "PARA", "QUE", "SU", "SUS", "MIENTRAS", "SE", "ES", "ESTA", "ESTAN", "SIN", "SOBRE", "ENTRE",
                "DURANTE", "BAJO", "HACIA", "FRENTE", "JUNTO"}


def _sin_cola_suelta(t):
    """Un texto recortado no termina en «DE LA»: sin las palabras sueltas del final."""
    p = str(t or "").strip(" -,").split(" ")
    while len(p) > 1 and p[-1] in _COLA_SUELTA:
        p.pop()
    return " ".join(p).strip(" -,")


def _dice(texto, tipo_evento):
    """(22-dic, mejora 2551) Lo que la IA dijo de la toma, con las palabras de ESTE evento: en una XV no hay novia, novio
    ni boda (metadatos.sin_novios). Lo ya nombrado no se renombra por esto (_nombre_vigente)."""
    try:
        import metadatos
        return metadatos.sin_novios(texto, tipo_evento)
    except Exception:
        return texto


def _que_se_ve(i):
    """(22-dic, mejora 2596) Lo que se ve en la toma con su capítulo delante («vals, la festejada baila…»), o ""."""
    try:
        import metadatos
        return metadatos.que_se_ve(i) if _mejora_nombre(2596) else ""
    except Exception:
        return ""


def _de_todo(tipo_evento):
    """(24-dic) ¿El evento es de tipo «Otro» (deporte, viajes, un negocio)? nucleo/otro.py"""
    import otro
    return otro.es(tipo_evento)


def _partes_nombre(i, nota, tipo_evento):
    """(fijas, opcionales): lo que va siempre tras el número (papel, momento) y al final (los cortes), y lo que entra
    si cabe, en orden: lo que ve la IA, momentos clave, quién sale, belleza."""
    mom = MOMENTO_NOMBRE.get(i.get("momento"))
    papel = am.PAPEL_TEXTO.get((nota or {}).get("papel") or "", "") if i.get("tipo") != "foto" else ""
    cabeza = (" " + papel if papel else "") + (" (%s)" % mom if mom else "")
    ia = i.get("ia") or {}
    tm = i.get("ia_tomas") or {}
    opc = []
    det = ia.get("detalle") or {}
    escena = _para_nombre(_dice(_que_se_ve(i) or det.get("que_pasa"), tipo_evento), NOMBRE_QUE_PASA_MAX) or \
        _para_nombre(_dice(ia.get("escena"), tipo_evento), NOMBRE_ESCENA_MAX)
    if escena:
        opc.append(escena)
    plano = {"gran_general": "GRAN PLANO GENERAL", "general": "PLANO GENERAL", "medio": "PLANO MEDIO",
             "primer_plano": "PRIMER PLANO", "detalle": "PLANO DETALLE"}.get(det.get("plano") or "")
    camara = {"fija": "CAMARA FIJA", "paneo": "PANEO", "siguiendo": "CAMARA SIGUIENDO", "suave": "CAMARA SUAVE",
              "caminando": "CAMARA EN MANO CAMINANDO", "desordenada": "CAMARA DESORDENADA"}.get(det.get("camara") or "")
    fase = {"preparativos": "PREPARATIVOS", "sesion": "SESION DE RETRATOS",
            "recepcion": "RECEPCION"}.get(det.get("fase") or "")      # ceremonia y fiesta ya van en el momento
    emocion = ("EMOCION %d DE 5" % det["emocion"]) if isinstance(det.get("emocion"), int) else ""
    if plano or camara or fase or emocion:
        opc.append(", ".join(x for x in (fase, plano, camara, emocion) if x))
    claves = {}
    for c in tm.get("clave") or ():
        try:
            if len(c) == 3 and float(c[2]) >= NOMBRE_CLAVE_MIN:
                claves.setdefault(str(c[1]), []).append(float(c[0]))
        except (TypeError, ValueError):
            pass
    if claves:
        def rango(ts):
            a, b = int(min(ts)), int(max(ts))
            return "%d S" % a if a == b else "%d-%d S" % (a, b)
        orden = sorted(claves, key=lambda k: min(claves[k]))[:3]
        if i.get("tipo") == "foto" and _mejora_nombre(3096, False):     # una foto no tiene segundos: «FOTO 200 (CEREMONIA) - ENTRADA»
            opc.append(", ".join(_para_nombre(_dice(k.replace("_", " "), tipo_evento)) for k in orden))
        else:
            opc.append("MOMENTO CLAVE " + ", ".join("%s %s" % (
                _para_nombre(_dice(k.replace("_", " "), tipo_evento)), rango(claves[k])) for k in orden))
    if i.get("tipo") != "foto" and tm.get("festejada"):
        try:
            fest = max(float(x) for x in tm["festejada"] if isinstance(x, (int, float)))
        except ValueError:
            fest = None
        if fest is not None:
            boda = str(tipo_evento or "").lower() == "boda"
            et = set(ia.get("etiquetas") or ())
            if fest >= 0.9:
                opc.append(("SALEN LOS NOVIOS" if "novio" in et else "SALE LA NOVIA") if boda else "SALE LA FESTEJADA")
            elif fest < 0.5:
                opc.append("SIN LOS NOVIOS" if boda else "SIN LA FESTEJADA")
    if ia.get("belleza"):
        opc.append("BELLEZA %s DE 10" % ia["belleza"])
    if _de_todo(tipo_evento):                        # (24-dic) un «Otro»: ni (FIESTA), ni el vals, ni «sin la festejada»
        cabeza = " " + papel if papel else ""
        opc = [x for x in (escena, ", ".join(y for y in (plano, camara) if y)) if x]
    texto = (nota or {}).get("texto") or ""
    cola = [_para_nombre(p.replace(" s", " S")) for p in texto.split(" · ") if p.strip()] if texto else []
    return cabeza, opc, cola


def _mejora_nombre(n, sin=True):
    """El interruptor de una mejora de los nombres (mejoras.py); si no se puede leer, `sin`."""
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return sin


# (21-dic, mejora 2464; MEDIDO en la boda 19-dic: 20 de 47 videos con el nombre cortado a media palabra o con un
# paréntesis abierto —«… Y 192-210 S (AL.MOV», «… (GRABADA S.MOV»—) los cortes no se cortan por letras: si no caben, se
# quita su ÚLTIMA parte ENTERA (un tramo «Y 192-210 S (AL PISO O SIN GENTE)» de RECORTAR, un «, 87-96 S» de USAR) y el
# «(+N)» del final dice cuántos tramos más hay (enteros, en los metadatos de dentro: grupo CORTES).
_MAS_NOMBRE = re.compile(r" \(\+(\d+)\)$")
NOMBRE_FRASE_PALABRAS = 6     # (mejora 2463) palabras de la frase del nombre corto


def _fuera_de_parentesis(texto, sep):
    """texto partido por `sep`, solo donde no está dentro de un paréntesis («(MOVIDA Y LADEADA)» no se parte)."""
    out, nivel, ini, k = [], 0, 0, 0
    while k < len(texto):
        c = texto[k]
        if c == "(":
            nivel += 1
        elif c == ")":
            nivel = max(0, nivel - 1)
        elif nivel == 0 and texto.startswith(sep, k):
            out.append(texto[ini:k])
            k += len(sep)
            ini = k
            continue
        k += 1
    out.append(texto[ini:])
    return out


def _una_parte_menos(parte, que):
    """Una parte de los cortes con su último trozo ENTERO de menos, o None si no hay qué quitarle.
    que = "tramos": «RECORTAR a (m) Y b (m) Y c (m) (+2)» -> «RECORTAR a (m) Y b (m) (+3)»; «USAR a S, b S (+1)» ->
    «USAR a S (+2)» (siempre queda un tramo). que = "motivos": el motivo del final, «(M Y N)» -> «(M)» -> sin motivo."""
    m = _MAS_NOMBRE.search(parte)
    mas = int(m.group(1)) if m else 0
    cuerpo = parte[:m.start()] if m else parte
    if que == "tramos":
        sep = " Y " if cuerpo.startswith("RECORTAR ") else ", " if cuerpo.startswith("USAR ") else None
        trozos = _fuera_de_parentesis(cuerpo, sep) if sep else []
        return sep.join(trozos[:-1]) + " (+%d)" % (mas + 1) if len(trozos) > 1 else None
    if cuerpo.endswith(")") and "(" in cuerpo:
        a = cuerpo.rindex("(")
        dentro = cuerpo[a + 1:-1]
        if " Y " in dentro:
            return "%s(%s)%s" % (cuerpo[:a], dentro.rsplit(" Y ", 1)[0], m.group(0) if m else "")
        return cuerpo[:a].rstrip() + (m.group(0) if m else "")
    return None


def _cortes_que_caben(cola, cabe):
    """(mejora 2464) Los cortes acortados por partes ENTERAS hasta que `cabe(cola)`: primero tramos (del final de
    RECORTAR hacia USAR, dejando uno en cada parte), después motivos y, si ni así, partes enteras desde la última (la
    primera —«USAR…», «TOMA MALA, NO USAR»— se queda)."""
    cola = list(cola)
    for que in ("tramos", "motivos"):
        for k in range(len(cola) - 1, -1, -1):
            while not cabe(cola):
                nueva = _una_parte_menos(cola[k], que)
                if nueva is None:
                    break
                cola[k] = nueva
            if cabe(cola):
                return cola
    while len(cola) > 1 and not cabe(cola):
        cola.pop()
    return cola


def _corte_limpio(nombre, tope):
    """El último recurso (un tope mínimo): hasta la última palabra ENTERA que cabe, sin palabra suelta al final y sin
    dejar un paréntesis abierto."""
    if len(nombre) <= tope:
        return nombre
    t = nombre[:tope + 1].rsplit(" ", 1)[0] if " " in nombre[:tope + 1] else nombre[:tope]
    while t.count("(") > t.count(")"):
        t = t[:t.rindex("(")]
    return _sin_cola_suelta(t.rstrip(" -,(")) or nombre[:tope]


def nombre_corto(base, i, tipo_evento, ext):
    """(21-dic, mejora 2463, APAGADA de fábrica: la persona pidió el 8-dic que el nombre lo diga todo) El nombre corto:
    tipo y número, momento y una frase de NOMBRE_FRASE_PALABRAS palabras con lo que se ve —«VIDEO HORIZONTAL 015
    (CEREMONIA) - EL SACERDOTE BENDICE A LOS NOVIOS»—; el papel, los cortes y sus motivos van DENTRO del archivo
    (metadatos.py: TIPO DE TOMA, CORTES, RESUMEN)."""
    mom = None if _de_todo(tipo_evento) else MOMENTO_NOMBRE.get(i.get("momento"))
    ia = i.get("ia") or {}
    det = ia.get("detalle") or {}
    frase = _para_nombre(_dice(det.get("que_pasa"), tipo_evento)) or _para_nombre(_dice(ia.get("escena"), tipo_evento)) or \
        _para_nombre((i.get("florence") or {}).get("es"))
    if not frase:                                    # sin lo que ve la IA: su momento clave más seguro, si lo hay
        try:
            claves = [c for c in (i.get("ia_tomas") or {}).get("clave") or () if len(c) == 3
                      and float(c[2]) >= NOMBRE_CLAVE_MIN]
            frase = _para_nombre(max(claves, key=lambda c: float(c[2]))[1]) if claves else ""
        except (TypeError, ValueError):
            frase = ""
    frase = _sin_cola_suelta(" ".join(frase.split(" ")[:NOMBRE_FRASE_PALABRAS]))
    return base + (" (%s)" % mom if mom else "") + (" - " + frase if frase else "") + ext


def nombre_detallado(base, i, nota, tipo_evento, ext, carpeta):
    """El nombre nuevo de un archivo del evento (base = «VIDEO VERTICAL 007»): entero si cabe; si no, se acortan las
    partes opcionales desde la última (nunca el papel ni el momento) y, si aún no cabe, los cortes por partes ENTERAS
    (mejora 2464: nunca a media palabra ni con un paréntesis abierto)."""
    if _mejora_nombre(2463, False):
        return nombre_corto(base, i, tipo_evento, ext)
    cabeza, opc, cola = _partes_nombre(i, nota, tipo_evento)
    tope = max(60, NOMBRE_RUTA_MAX - len(carpeta) - 1 - len(ext))
    try:                                             # y que su proxy («nombre_tamaño_proxy.mov») quepa en su carpeta
        tope = min(tope, max(60, 259 - len(rutas.carpeta_proxies()) - 1 - NOMBRE_PROXY_COLA))
    except Exception:
        pass
    if opc and cola and _mejora_nombre(2596):        # lo que se ve tiene su sitio: los cortes se acortan antes que ello
        ve = opc[0] if len(opc[0]) <= NOMBRE_VE_MIN else _sin_cola_suelta(opc[0][:NOMBRE_VE_MIN + 1].rsplit(" ", 1)[0])
        cola = _cortes_que_caben(cola, lambda c: len(base + cabeza + "".join(" - " + p for p in [ve] + c)) <= tope)
    while True:
        nombre = base + cabeza + "".join(" - " + p for p in opc + cola)
        if len(nombre) <= tope or not opc:
            break
        if len(opc) == 1 and len(opc[0]) > 28:       # lo que ve la IA: se acorta antes de quitarlo (va la primera)
            opc[0] = _sin_cola_suelta(opc[0][:max(24, len(opc[0]) - (len(nombre) - tope))].rsplit(" ", 1)[0])
            if len(base + cabeza + "".join(" - " + p for p in opc + cola)) > tope:
                opc.pop()
        else:
            opc.pop()
    if len(nombre) > tope:                           # ni así: los cortes, hasta donde quepan
        if _mejora_nombre(2464):                     # por partes ENTERAS (un tramo, un motivo), nunca por letras
            try:
                cola = _cortes_que_caben(cola, lambda c: len(base + cabeza + "".join(" - " + p for p in opc + c)) <= tope)
                nombre = _corte_limpio(base + cabeza + "".join(" - " + p for p in opc + cola), tope)
            except Exception:
                nombre = nombre[:tope].rstrip(" -,(")
        else:
            nombre = nombre[:tope].rstrip(" -,(")
    return nombre + ext


def _cabeza_nombre(nombre):
    """«VIDEO HORIZONTAL 007 B-ROLL (TOMA DE APOYO) (FIESTA) - LO QUE VE…» -> «VIDEO HORIZONTAL 007 B-ROLL (TOMA DE
    APOYO) (FIESTA)»: el tipo, el número, el papel y el momento (lo de antes del primer « - »)."""
    return os.path.splitext(os.path.basename(nombre))[0].split(" - ", 1)[0].strip().upper()


def _nombre_desmentido(viejo, item, tipo_evento):
    """(25-dic, mejora 3086) ¿El nombre dice algo que hoy se sabe que no es? Una palabra de otro tipo de evento («LA FESTEJADA»
    en una boda) o lo contrario del capítulo seguro de la toma («PASTEL, UNA MUJER SIRVE COMIDA A LOS NOVIOS» y es la familia
    bendiciéndolos). Solo eso cambia un nombre ya puesto: lo que se afina va en los metadatos (_nombre_vigente)."""
    if not item or not _mejora_nombre(3086, False):
        return False
    try:
        import metadatos
        frase = viejo.split(" - ")[1].lower()
        if metadatos.sin_novios(frase, tipo_evento) != frase:
            return True
        d = item.get("der") if isinstance(item.get("der"), dict) else {}
        otro = metadatos.CLAVE_DE.get(frase.split(",")[0].strip().replace(" ", "_")) if "," in frase else None
        return bool(d.get("sub_firme")) and (metadatos._frase_cierta(item, frase) != frase or bool(otro and otro != d.get("sub")))
    except Exception:
        return False


def _nombre_vigente(ruta, nombre, item=None, tipo_evento=None):
    """(17-dic, mejora 2352, la persona: «lo que ya está analizado, que no lo vuelva a analizar») ¿El nombre que ya
    tiene sirve? Sí si ya es un nombre COMPLETO del programa (con « - » y lo que vio el análisis) con el mismo tipo,
    número, papel y momento que el nuevo, y la misma extensión: lo que la IA afina después (una palabra más de lo que
    ve, un tramo de corte) va en los metadatos de dentro, no en un renombrado. VISTO el 17-dic: 19-25 videos
    renombrados en cada armado por eso, y cada renombrado hacía pasar el análisis otra vez."""
    viejo = os.path.splitext(os.path.basename(ruta))[0]
    if " - " not in viejo or " - " not in os.path.splitext(nombre)[0]:
        return False                         # el nombre corto de antes, o el nuevo no trae nada más: se decide normal
    if os.path.splitext(ruta)[1].lower() != os.path.splitext(nombre)[1].lower():
        return False
    # (18-dic, VISTO en la XV 13-dic: la 019 —la festejada y una dama bailando— se llamaba «… - TOMA MALA, NO USAR
    # (DESENFOCADA Y GRABADA SIN QUERER)» y el de 30 min la usaba: desde la mejora 2373 una coreografía que la IA ve bien
    # ya no es accidental, pero su nombre de antes seguía) el veredicto «toma mala, no usar» sí cambia el nombre, en los
    # dos sentidos: que el archivo diga «no usar» y salga en el video (o al revés) confunde
    if ("TOMA MALA" in viejo.upper()) != ("TOMA MALA" in os.path.splitext(nombre)[0].upper()):
        return False
    if _nombre_desmentido(viejo, item, tipo_evento) and \
            not _nombre_desmentido(os.path.splitext(nombre)[0], item, tipo_evento):
        return False
    return _cabeza_nombre(viejo) == _cabeza_nombre(nombre)


def _mover_sin_pisar(a, b):
    """(17-dic, auditoría) os.rename que NUNCA pisa: en Mac y Linux os.rename sobrescribe el destino sin avisar (en
    Windows falla). Con el material de la persona eso perdía un video: si el paso 1 de un archivo fallaba y su nombre
    era el destino de otro, el paso 2 lo pisaba; y un «~renombrando N» que quedó de un corte se pisaba la vez siguiente."""
    if os.path.lexists(b) and os.path.normcase(os.path.abspath(a)) != os.path.normcase(os.path.abspath(b)):
        raise FileExistsError(17, "ya existe", b)
    os.rename(a, b)


def _paso_libre(a, n, prefijo="~renombrando"):
    """El nombre de paso «~renombrando N.ext» junto a `a` que no exista (otro de un corte anterior no se toca)."""
    carpeta, ext = os.path.dirname(a), os.path.splitext(a)[1]
    tmp, k = os.path.join(carpeta, "%s %d%s" % (prefijo, n, ext)), 1
    while os.path.lexists(tmp):
        tmp = os.path.join(carpeta, "%s %d-%d%s" % (prefijo, n, k, ext))
        k += 1
    return tmp


def renombrar_material(analisis, log=print):
    """(1.5.7, la persona: «simplemente renombras todos los archivos: si son dron, dron; si es video vertical, video
    vertical; si es horizontal también; y entre paréntesis si es maquillaje, ceremonia o fiesta; nunca borres ningún
    archivo») Cada archivo del evento se renombra EN SU SITIO (misma carpeta: nada se mueve ni se borra), numerado por hora
    dentro de su tipo: «VIDEO HORIZONTAL 001 (CEREMONIA).MP4», «VIDEO VERTICAL 004 (FIESTA).MOV», «DRON 001 (FIESTA).MP4»,
    «FOTO 003 (MAQUILLAJE).JPG». Lo ya medido sigue valiendo (am.renombrar_cache) y los nombres de antes quedan en
    datos/analisis/nombres.json, para poder deshacerlo. Devuelve [(ruta_vieja, ruta_nueva)]."""
    if os.environ.get("TRAILER_NO_ESCRIBIR_MATERIAL") == "1":   # (15-dic) las pruebas no tocan el material
        return []
    if leer_estado().get("sin_renombrar"):     # la persona restauro los nombres originales: no se vuelve a renombrar
        return []
    items = [i for i in analisis.get("items") or [] if _de_carpetas_evento(i["ruta"]) and os.path.exists(i["ruta"])]
    grupos = {}
    for i in items:
        if i["tipo"] == "foto":
            t = "FOTO"
        elif i["tipo"] == "dron":
            t = "DRON"
        else:
            t = "VIDEO HORIZONTAL" if i.get("horizontal", True) else "VIDEO VERTICAL"
        grupos.setdefault(t, []).append(i)
    plan = []
    # (1.8.2, MEDIDO en la XV del 8-nov) antes se numeraba de nuevo por hora en CADA armado: al entrar material o
    # cambiar una hora, dos archivos INTERCAMBIABAN su numero. DaVinci sigue cada clip por su ruta, asi que una linea ya
    # armada mostraba OTRO video sin avisar (la «061» paso de una toma de 205 MB a una de 1,1 GB y salio oscura: el
    # color era el de la otra). Ahora un archivo que ya tiene su nombre CONSERVA su numero (solo se le corrige el
    # momento) y los nuevos siguen despues del ultimo numero de su tipo.
    patron = re.compile(r"^(FOTO|DRON|VIDEO HORIZONTAL|VIDEO VERTICAL) (\d{3,})(?: .*)?$", re.I)
    tipo_evento = leer_estado().get("tipo_evento", "xv")
    try:
        import mejoras
        estable = mejoras.activa(2352)
    except Exception:
        estable = True
    notas = {}
    try:                                      # (8-dic tarde) el papel y los cortes de cada toma (receta.cortes)
        mod_r, _tipo_r = am._receta()
        notas = mod_r.cortes([i for i in items if i["tipo"] != "foto"], tipo_evento)
    except Exception as ex:
        log("Aviso: los nombres van sin los cortes de cada toma (%s)." % ex)
    for t, lista in grupos.items():
        lista.sort(key=lambda i: (str(i.get("hora") or ""), i["nombre"]))
        usados, numero = set(), {}
        for i in lista:                       # los que ya tienen nombre del programa: su numero es suyo
            m = patron.match(os.path.splitext(os.path.basename(i["ruta"]))[0])
            if m and m.group(1).upper() == t and int(m.group(2)) not in usados:
                numero[id(i)] = int(m.group(2))
                usados.add(int(m.group(2)))
        siguiente = max(usados) + 1 if usados else 1
        for i in lista:                       # los nuevos, por hora, despues del ultimo
            if id(i) not in numero:
                while siguiente in usados:
                    siguiente += 1
                numero[id(i)] = siguiente
                usados.add(siguiente)
        for i in lista:
            k = numero[id(i)]
            ext = os.path.splitext(i["ruta"])[1]
            nombre = nombre_detallado("%s %03d" % (t, k), i, notas.get(os.path.normcase(i["ruta"])), tipo_evento, ext,
                                      os.path.dirname(i["ruta"]))
            nuevo = os.path.join(os.path.dirname(i["ruta"]), nombre)
            if estable and _nombre_vigente(i["ruta"], nombre, i, tipo_evento):
                continue
            if os.path.normcase(nuevo) != os.path.normcase(i["ruta"]):
                plan.append((i["ruta"], nuevo))
    if not plan:
        return []
    origenes = {os.path.normcase(a) for a, _ in plan}
    final = []
    for a, b in plan:                         # un archivo ajeno que ya se llame asi no se pisa: «... (2)»
        base, ext = os.path.splitext(b)
        k = 2
        while os.path.exists(b) and os.path.normcase(b) not in origenes:
            b = "%s (%d)%s" % (base, k, ext)
            k += 1
        final.append((a, b))
    registro = os.path.join(rutas.ANALISIS, "nombres.json")       # primero la lista: si algo se corta, se sabe que era
    try:
        with open(registro, encoding="utf-8") as f:
            hist = json.load(f)
    except Exception:
        hist = []
    hist.append({"fecha": time.strftime("%Y-%m-%d %H:%M:%S"), "cambios": final})
    am._guardar_json(registro, hist)
    # en dos pasos (a un nombre de paso y luego al final): asi dos archivos pueden intercambiar su numero sin pisarse
    pasos, hechos, ocupados = [], [], []
    try:
        import mejoras
        reintentar = mejoras.activa(2330)
    except Exception:
        reintentar = False
    for n, (a, b) in enumerate(final):
        tmp = _paso_libre(a, n)
        try:
            _mover_sin_pisar(a, tmp)
            pasos.append((a, tmp, b))
        except OSError as ex:
            if reintentar and getattr(ex, "winerror", None) in (32, 33):
                ocupados.append((n, a, b, ex))
            else:
                log("Aviso: no pude renombrar %s (%s)" % (os.path.basename(a), ex))
    # (17-dic, mejora 2330; VISTO: 8 de 97 videos el 15-dic y 6 el 16-dic con «WinError 32 … está siendo utilizado por
    # otro proceso» justo al acabar el análisis: lo que aún los leía —el ruido, el antivirus, las miniaturas de Windows—
    # los suelta en segundos) los ocupados se reintentan un par de veces antes de darse por perdidos
    for espera in (RENOMBRAR_ESPERAS_S if ocupados else ()):
        time.sleep(espera)
        quedan = []
        for n, a, b, ex in ocupados:
            tmp = _paso_libre(a, n)
            try:
                _mover_sin_pisar(a, tmp)
                pasos.append((a, tmp, b))
            except OSError as ex2:
                quedan.append((n, a, b, ex2))
        ocupados = quedan
        if not ocupados:
            break
    if ocupados:                              # una línea, no una por archivo
        log("Aviso: %d archivo(s) siguen ocupados por otro programa y quedan con su nombre (se renombran la próxima "
            "vez): %s" % (len(ocupados), ", ".join(os.path.basename(a) for _n, a, _b, _e in ocupados[:6])
                          + ("…" if len(ocupados) > 6 else "")))
    for a, tmp, b in pasos:
        try:
            _mover_sin_pisar(tmp, b)
            hechos.append((a, b))
        except OSError as ex:
            try:
                _mover_sin_pisar(tmp, a)
            except OSError:
                pass
            log("Aviso: no pude renombrar %s (%s)" % (os.path.basename(a), ex))
    am.renombrar_cache(hechos)
    try:
        import editable
        editable.seguir_renombrado(hechos)       # los proxies ya hechos siguen a su video
    except Exception:
        pass
    try:
        n = migrar_claves(hechos)
        if n:
            log("Lo que DaVinci ya había reconocido (personas, voces) sigue a los archivos renombrados: %d datos." % n)
    except Exception as ex:
        log("Aviso: no pude pasar los datos guardados a los nombres nuevos (%s)" % ex)
    log("Renombrados en su carpeta: %d archivos (nombres de antes en %s)" % (len(hechos), registro))
    return hechos


def migrar_claves(hechos):
    """(18-nov) Al renombrar, lo guardado por «nombre|tamaño» FUERA del cache del analisis se quedaba con el nombre
    viejo: personas y voces de DaVinci, ruido, volumen, estabilizador... y DaVinci volvia a reconocer todo (20 min con
    un solo nucleo; la persona: «debería usar el 100 % de CPU o GPU y no lo está haciendo»). Pasa cada clave vieja a
    la nueva en los .json de datos/analisis y en los que viajan con el material (.trailer). Devuelve cuantas paso."""
    mapa = {}
    for a, b in hechos:
        try:
            t = os.path.getsize(b)
        except OSError:
            continue
        mapa["%s|%d" % (os.path.basename(a), t)] = "%s|%d" % (os.path.basename(b), t)
    if not mapa:
        return 0
    total = [0]

    def pasar(x):
        if isinstance(x, dict):
            nuevo = {}
            for k, v in x.items():
                k2 = k
                if isinstance(k, str) and "|" in k:
                    partes = k.split("|")
                    base = "|".join(partes[:2])
                    if base in mapa:              # «nombre|tamaño» o «nombre|tamaño|mas cosas» (estabilizador)
                        k2 = "|".join([mapa[base]] + partes[2:])
                        total[0] += 1
                nuevo[k2] = pasar(v)
            return nuevo
        if isinstance(x, list):
            return [pasar(v) for v in x]
        return x
    archivos = []
    try:
        archivos += [os.path.join(rutas.ANALISIS, f) for f in os.listdir(rutas.ANALISIS)
                     if f.endswith(".json") and f not in ("nombres.json", "material.json", "material_parcial.json",
                                                          "material_ventana.json", "material_ventana2.json",
                                                          "estado_programa.json", "plan_previo.json")]
    except OSError:
        pass
    vistas = set()
    for raiz in rutas.fuentes():
        d = os.path.abspath(raiz)
        for _ in range(4):
            if os.path.normcase(d) not in vistas:
                vistas.add(os.path.normcase(d))
                for f in ("personas.json", "voces.json"):
                    archivos.append(os.path.join(d, ".trailer", f))
            arriba = os.path.dirname(d)
            if not arriba or arriba == d or len(arriba) <= 3:
                break
            d = arriba
    for ruta in archivos:
        try:
            with open(ruta, encoding="utf-8") as f:
                j = json.load(f)
        except Exception:
            continue
        antes = total[0]
        j2 = pasar(j)
        if total[0] != antes:
            try:
                am._guardar_json(ruta, j2)
            except Exception:
                pass
    rutas.olvidar_guardado()                    # (26-nov) lo que los modulos tenian en memoria quedo con las claves viejas
    return total[0]


def _historial_nombres():
    try:
        with open(os.path.join(rutas.ANALISIS, "nombres.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def nombres_de_hoy():
    """{ruta de cualquier nombre de antes (normcase): ruta de hoy}, siguiendo todos los renombrados (nombres.json) en orden.
    Lo usa reenlazar: un archivo importado en DaVinci y renombrado despues se vuelve a encontrar."""
    hoy = {}
    for vez in _historial_nombres():
        cambios = {os.path.normcase(os.path.abspath(a)): b for a, b in vez.get("cambios") or []}
        for k, v in list(hoy.items()):
            nuevo = cambios.get(os.path.normcase(os.path.abspath(v)))
            if nuevo:
                hoy[k] = nuevo
        hoy.update(cambios)
    return hoy


def restaurar_nombres(log=print):
    """(1.5.7) Deshace el renombrado: cada archivo vuelve a su nombre ORIGINAL (el que traia antes del primer renombrado),
    en su misma carpeta; si ese nombre ya lo usa otro archivo, se queda como esta. Lo deja anotado (asi DaVinci lo vuelve
    a encontrar) y el evento ya no se renombra solo (estado.sin_renombrar). Devuelve cuantos restauro."""
    hoy = nombres_de_hoy()
    originales = {}                             # ruta de hoy (normcase) -> nombre original
    vistos = set()
    for vez in _historial_nombres():
        for a, _ in vez.get("cambios") or []:
            k = os.path.normcase(os.path.abspath(a))
            if k in vistos:
                continue
            vistos.add(k)
            if k in hoy and not any(k == os.path.normcase(os.path.abspath(b)) for b in hoy.values() if b):
                originales.setdefault(os.path.normcase(os.path.abspath(hoy[k])), a)
    plan = [(hoy_r, orig) for hoy_r, orig in originales.items() if os.path.exists(hoy_r)
            and os.path.normcase(hoy_r) != os.path.normcase(orig)]
    pasos, hechos = [], []
    for n, (a, b) in enumerate(plan):
        tmp = _paso_libre(a, n, "~restaurando")
        try:
            _mover_sin_pisar(a, tmp)
            pasos.append((a, tmp, b))
        except OSError:
            pass
    for a, tmp, b in pasos:
        destino = b if not os.path.exists(b) else a
        try:
            _mover_sin_pisar(tmp, destino)
            if destino == b:
                hechos.append((a, b))
        except OSError:
            try:
                _mover_sin_pisar(tmp, a)
            except OSError:
                pass
    if hechos:
        hist = _historial_nombres()
        hist.append({"fecha": time.strftime("%Y-%m-%d %H:%M:%S"), "cambios": hechos, "restaurado": True})
        am._guardar_json(os.path.join(rutas.ANALISIS, "nombres.json"), hist)
        am.renombrar_cache(hechos)
    est = leer_estado()
    est["sin_renombrar"] = True
    guardar_estado(est)
    log("Nombres originales restaurados: %d archivos" % len(hechos))
    return len(hechos)


CAPTURAS_MEMORIA = ".capturas.json"   # en rutas.CAPTURAS: se va con el evento al cambiar de evento


def _clave_video(i):
    """tamaño|duración de una toma: sigue igual aunque el archivo se renombre al armar."""
    try:
        return "%d|%.1f" % (os.path.getsize(i["ruta"]), float(i.get("dur") or 0))
    except (OSError, KeyError, TypeError, ValueError):
        return None


def _capturas_memoria(guardar=None):
    ruta = os.path.join(rutas.CAPTURAS, CAPTURAS_MEMORIA)
    if guardar is None:
        try:
            with open(ruta, encoding="utf-8") as f:
                return json.load(f) or {}
        except (OSError, ValueError):
            return {}
    try:
        os.makedirs(rutas.CAPTURAS, exist_ok=True)
        with open(ruta + ".tmp", "w", encoding="utf-8") as f:
            json.dump(guardar, f, ensure_ascii=False)
        os.replace(ruta + ".tmp", ruta)
    except OSError:
        pass


def _fotos_que_quiero():
    """Cuántas fotos hacen falta entre las del evento y las capturas del video: las de la intro y (22-dic, mejora 2641; la
    persona: «un final con fotos y el nombre de la quinceañera») las del final, que en un evento sin fotos no salía."""
    try:
        import mejoras
        return FOTOS_INTRO + (FOTOS_CIERRE if mejoras.activa(2641) and mejoras.activa(2543) else 0)
    except Exception:
        return FOTOS_INTRO


def capturas_intro(analisis, cuantas, log=print):
    """(8-dic, VISTO en BODA-19: cada armado del mismo evento volvía a sacar capturas y a despertar la IA para elegirlas,
    ~35 s, porque las buenas no llegaban a FOTOS_INTRO; y salían repetidas de las mismas tomas) LO ANALIZADO NO SE
    VUELVE A ANALIZAR: con el mismo material las capturas ya se sacaron; con videos nuevos, solo de los que nunca
    dieron captura. Devuelve cuántas hizo."""
    firma = sorted(k for k in (_clave_video(i) for i in analisis.get("items") or [] if i.get("tipo") == "video") if k)
    # (21-dic, mejora 2478, lista de 100 n.º 78; VISTO en la boda del 27-nov: al armar otro evento las capturas se van
    # con el anterior y al volver quedaba «Faltan fotos» hasta sacarlas y mirarlas otra vez) si aquí no hay capturas,
    # vuelven de la bóveda (junto a los videos o DATOS/metadatos/<EVENTO>/capturas) con su memoria, sin tocar la IA
    bov, recuperadas = _boveda_capturas(), 0
    if bov:
        try:
            recuperadas = bov.capturas_recuperar(rutas.CAPTURAS, am._raices_y_arriba(), firma, log)
        except Exception:
            recuperadas = 0
    mem = _capturas_memoria()
    if not mem and os.path.isdir(rutas.CAPTURAS) and any(
            f.upper().startswith("CAPTURA") and f.lower().endswith(".jpg") for f in os.listdir(rutas.CAPTURAS)):
        mem = {"material": firma}            # capturas de antes de esta memoria: son de este evento (se van con él)
        _capturas_memoria(mem)
    if bov and firma and mem.get("material") and mem.get("material") != firma:
        # (mejora 2478) la memoria es «tamaño|duración» de cada video, y al escribirle los metadatos su tamaño cambia
        # unos bytes: los MISMOS videos (uno a uno, con esa tolerancia) son el mismo material
        try:
            if bov.misma_firma(mem["material"], firma):
                mem = dict(mem, material=firma)
                _capturas_memoria(mem)
        except Exception:
            pass
    if recuperadas or (firma and mem.get("material") == firma):
        if not recuperadas:
            log("Capturas para la intro: ya sacadas de este material (no se repiten).")
        _capturas_a_la_boveda(bov, analisis)
        # las recuperadas cuentan como nuevas (el análisis las mide en su pasada) y con ellas no se sacan más ahora: si
        # el material trae videos de más y aún faltan fotos, el armado siguiente saca solo de los que no dieron captura
        return recuperadas
    ya = set(mem.get("videos") or [])
    if bov:
        try:
            ya |= bov.claves_de_hoy(ya, firma)   # la toma que ya dio captura, también con su tamaño de hoy
        except Exception:
            pass
    usados = []
    n = _sacar_capturas(analisis, cuantas, log, ya, usados)
    _capturas_memoria({"material": firma, "videos": sorted(ya | {k for k in usados if k})})
    _capturas_a_la_boveda(bov, analisis)
    return n


def _boveda_capturas():
    """(21-dic, mejora 2478) boveda.py si las capturas de la intro van a la bóveda; None con la mejora apagada."""
    try:
        import mejoras
        if not mejoras.activa(2478):
            return None
        import boveda
        return boveda
    except Exception:
        return None


def _capturas_a_la_boveda(bov, analisis):
    """(mejora 2478) Las capturas de hoy y su memoria, a la bóveda del evento y junto a los videos. Solo copia lo que
    cambió (con todo al día, unos milisegundos). No lanza nunca."""
    if not bov:
        return
    try:
        bov.capturas_guardar(rutas.CAPTURAS, am._raices(),
                             [i.get("ruta") for i in analisis.get("items") or [] if i.get("tipo") == "video"])
    except Exception:
        pass


# (15-dic, mejora 1176) De qué video y qué segundo sale cada captura, junto a ellas (y en su EXIF, ImageDescription):
# el análisis les pone la hora de HOY de su video + ese segundo (analizar_material._capturas_a_su_toma) en vez de
# deducirlo por el reloj. El video se reconoce por lo que no cambia al renombrarlo: su nombre original y la hora de su
# cámara, con su duración.
CAPTURAS_ORIGEN = ".capturas_origen.json"     # {nombre de la captura: origen}; se va con el evento, como la memoria


def _origen_de(v, t):
    try:
        tam = os.path.getsize(v["ruta"])
    except (OSError, KeyError, TypeError):
        tam = None
    try:
        return {"ruta": v["ruta"], "nombre_original": v.get("nombre_original") or v.get("nombre"),
                "hora_camara": v.get("hora_camara"), "dur": round(float(v.get("dur") or 0), 2), "tam": tam,
                "t": round(float(t), 2)}
    except (KeyError, TypeError, ValueError):
        return None


def _origenes(carpeta, guardar=None):
    ruta = os.path.join(carpeta, CAPTURAS_ORIGEN)
    if guardar is None:
        try:
            with open(ruta, encoding="utf-8") as f:
                return json.load(f) or {}
        except (OSError, ValueError):
            return {}
    try:
        with open(ruta + ".tmp", "w", encoding="utf-8") as f:
            json.dump(guardar, f, ensure_ascii=False)
        os.replace(ruta + ".tmp", ruta)
    except OSError:
        pass


def _video_de_origen(o, vids):
    """La toma de la que salió la captura, o None si no hay UNA sola que encaje."""
    def dur_igual(v):
        try:
            return abs(float(v.get("dur") or 0) - float(o.get("dur") or 0)) < 0.2
        except (TypeError, ValueError):
            return False

    def tam(v):
        try:
            return os.path.getsize(v["ruta"])
        except (OSError, KeyError, TypeError):
            return None
    pruebas = (
        lambda v: o.get("nombre_original") and (v.get("nombre_original") or v.get("nombre")) == o["nombre_original"] and dur_igual(v),
        lambda v: o.get("hora_camara") and v.get("hora_camara") == o["hora_camara"] and dur_igual(v),
        lambda v: o.get("ruta") and os.path.normcase(str(v.get("ruta") or "")) == os.path.normcase(o["ruta"]),
        lambda v: o.get("tam") and dur_igual(v) and tam(v) == o["tam"],
    )
    for prueba in pruebas:
        cuales = [v for v in vids if prueba(v)]
        if len(cuales) == 1:
            return cuales[0]
    return None


def capturas_por_origen(items, log=print):
    """(mejora 1176) A cada captura con su origen guardado: la hora de hoy de su video + el segundo del cuadro. Devuelve
    los id() de las capturas resueltas así (las demás, el análisis las deduce por el reloj como antes)."""
    import datetime
    caps = [i for i in items if i.get("tipo") == "foto" and str(i.get("camara") or "").upper() == "CAPTURA DE VIDEO"
            and i.get("ruta")]
    vids = [v for v in items if v.get("tipo") != "foto" and v.get("hora")]
    if not caps or not vids:
        return set()
    por_carpeta, hechas, cambiadas = {}, set(), 0
    for c in caps:
        carpeta = os.path.dirname(c["ruta"])
        if carpeta not in por_carpeta:
            por_carpeta[carpeta] = _origenes(carpeta)
        o = por_carpeta[carpeta].get(os.path.basename(c["ruta"]))
        v = _video_de_origen(o, vids) if o else None
        if v is None:
            continue
        try:
            hora = (datetime.datetime.fromisoformat(str(v["hora"])) +
                    datetime.timedelta(seconds=float(o["t"]))).isoformat(timespec="seconds")
        except (TypeError, ValueError, KeyError):
            continue
        if hora != c.get("hora"):
            c["hora"], c["reloj"] = hora, "corregido"
            cambiadas += 1
        hechas.add(id(c))
    if cambiadas:
        log("Capturas de la intro: %d de %d puestas en la hora de hoy de su video (guardado al sacarlas)."
            % (cambiadas, len(caps)))
    return hechas


def _mejora_1888():
    try:
        import mejoras
        return mejoras.activa(1888)
    except Exception:
        return True


DETALLE_CAPTURA_S = 1.0          # = build_trailers.DETALLE_CUADRO_S: alrededor de un cuadro que la 12B vio malo


def _malo_12b(v):
    """(15-dic, mejora 1888. VISTO en las bodas guardadas: tomas que la 12B, mirándolas enteras, da por malas de principio
    a fin —desenfocadas, al piso, sin nadie; 14-nov 6, 27-nov 18— el armado ya no las usa, pero podían dar captura para
    la intro: aquí solo se miraba la primera mirada, que las daba por útiles) (toda mala, [(a, b)] tramos malos) según
    el detalle de la 12B, como build_trailers.Planificador.vista: la toma entera si la da por mala; si no, las puntas
    que vio mal y DETALLE_CAPTURA_S alrededor de cada cuadro de en medio que no vio «bien» (desenfocado, barrido...)."""
    de = (v.get("ia") or {}).get("detalle") or {}
    if de.get("ia") != "12B" or v.get("forzada"):
        return False, []
    try:                                         # (21-dic, mejora 2520) un lugar con gente no es «sin sujeto»
        cs_vistos, mala, _n = __import__("derivados_personas").lugar_con_gente(v)
    except Exception:
        cs_vistos, mala = None, bool(de.get("mala"))
    if mala:
        return True, []
    dur, tramos = float(v.get("dur") or 0.0), []
    tope = 0.25 * dur
    try:
        if de.get("inicio") is False:
            tramos.append((0.0, min(float(de.get("ini_s") or 1.0), tope)))
        if de.get("final") is False:
            tramos.append((dur - min(float(de.get("fin_s") or 1.5), tope), dur))
        cs = cs_vistos if cs_vistos is not None else [
            c for c in de.get("cuadros") or () if isinstance(c, (list, tuple)) and len(c) == 2]
        if len(cs) >= 6:
            tramos += [(float(c[0]) - DETALLE_CAPTURA_S, float(c[0]) + DETALLE_CAPTURA_S) for c in cs[1:-1]
                       if c[1] != "bien"]
    except (TypeError, ValueError):
        pass
    return False, tramos


# (22-dic, mejora 2639; VISTO en el XV 19-dic, que no trae fotos: de las 9 capturas que abren el tráiler una era el pasillo
# vacío de la iglesia y dos, una espalda tapando a la festejada; entre las apartadas estaba ella riendo bajo el arco de
# flores. Se elegía lo más NÍTIDO de cada toma y, de ahí, lo que llevara su etiqueta) La nota que la IA grande le puso a
# cada cuadro al analizar (2555, ia["instantes_dicho"]) y lo que se la ve DE CARA eligen el segundo; después el juez le
# pone nota a la captura ya hecha, y dos de la misma escena se restan.
CAPTURA_NOTA_S = 1.0                    # la nota de un cuadro vale para lo que está a esta distancia, como mucho
CAPTURA_NOTA = {6: 0.45, 7: 0.8, 8: 1.2, 9: 1.7, 10: 2.1}      # con 5 o menos no es una foto
CAPTURA_POR_TOMA_S = 120.0              # una toma larga da otra captura por cada tanto...
CAPTURA_POR_TOMA = (3, 40.0)            # ...hasta tantas, separadas al menos esto
CAPTURA_ESCENA_S = 600.0                # a menos de esto (o del mismo capítulo: vals, pastel…) son de la misma escena
CAPTURA_ESCENA = 0.72                   # lo que queda de su valor por cada una que ya hay de su escena


def _notas_de_cuadros(v):
    """[(segundo, nota)] de lo que la IA grande dijo de cada cuadro (2555); [] si se analizó antes o está apagada."""
    try:
        import mejoras
        if not mejoras.activa(2639):
            return []
        return sorted((float(t), int(x[0])) for t, x in ((v.get("ia") or {}).get("instantes_dicho") or {}).items())
    except Exception:
        return []


def _captura_vale(v, t, notas):
    """(mejora 2639) Cuánto vale como FOTO el segundo t: la nota del cuadro de al lado (0 si nadie lo miró o sacó 5 o
    menos) por lo que se ve de cara a la persona festejada (ia_tomas, como Planificador.ella_en)."""
    t_n, nota = min(notas, key=lambda x: abs(x[0] - t))
    peso = CAPTURA_NOTA.get(min(10, nota), 0.0) if abs(t_n - t) <= CAPTURA_NOTA_S else 0.0
    it = v.get("ia_tomas") or {}
    fe, em, paso = it.get("festejada") or [], it.get("emo") or [], float(it.get("paso") or 0.0)
    if not peso or not fe or paso <= 0:
        return peso
    ella = max(float(fe[i] or 0.0) * (0.35 + 0.65 * float((em[i] if i < len(em) else 0.0) or 0.0))      # la muestra de
               for i in {min(len(fe) - 1, int(t / paso)), min(len(fe) - 1, int(t / paso) + 1)})            # antes o la de después
    return peso * (0.6 + 0.9 * ella)


def _sacar_capturas(analisis, cuantas, log, ya, usados):
    """(1.5.7, la persona: «si no hay fotos para la intro tomas capturas del video») Cuadros nitidos de los videos (sin
    quemar, sin barrido, camara firme), uno por video, repartidos entre maquillaje, ceremonia y fiesta. Se guardan POR
    DENTRO (rutas.CAPTURAS) como «CAPTURA 001 (CEREMONIA).jpg», con la hora del momento en EXIF (asi caen en su momento
    al analizarlas). Devuelve cuantas hizo."""
    import math
    import subprocess
    import datetime
    from collections import defaultdict
    vids = [i for i in analisis.get("items") or [] if i["tipo"] == "video" and not i.get("descartar")
            and (i.get("ia") or {}).get("util") is not False
            and (i.get("vista") or {}).get("nit") and i.get("hora") and i.get("dur", 0) > 3
            and _clave_video(i) not in ya]                # (8-dic) la toma que ya dio captura, no otra vez
    malo_12b = {id(i): _malo_12b(i) for i in vids} if _mejora_1888() else {}
    vids = [i for i in vids if not (malo_12b.get(id(i)) or (False,))[0]]
    horizontales = [i for i in vids if i.get("horizontal", True)]
    vids = horizontales if len(horizontales) >= min(cuantas, FOTOS_INTRO) else vids
    if not vids:
        return 0
    refs = defaultdict(list)
    for v in vids:
        refs[(v.get("camara"), v.get("ancho"))] += v["vista"]["nit"]
    refs = {k: sorted(x)[len(x) // 2] for k, x in refs.items() if x}
    cand = []
    for v in vids:
        vi = v["vista"]
        nit, quem, pan = vi.get("nit") or [], vi.get("quem") or [], vi.get("pan") or []
        tem, col = v.get("temblor") or [], v.get("color") or []
        ref = refs.get((v.get("camara"), v.get("ancho"))) or 1.0
        oscuros = v.get("oscuros") or []
        # lo que vio la IA local: los novios / la festejada y los momentos clave dan las mejores fotos de intro
        et = set((v.get("ia") or {}).get("etiquetas") or [])
        ia_peso = (1.5 if et & {"beso", "anillos", "primer_baile", "pastel", "brindis"} else 1.0) * \
            (1.3 if et & {"novia", "novio", "festejada"} else 1.0)
        mejor, varias, notas = None, [], _notas_de_cuadros(v)
        # (16-nov) donde la IA vio que no sirve (techo, de cabeza, gente sin cara o sin cabeza...), ninguna captura
        malos_ia = [x[0] for x in (v.get("ia") or {}).get("instantes") or [] if len(x) > 2 and x[2] is False]
        malos_12b = (malo_12b.get(id(v)) or (False, []))[1]
        for k in range(1, len(nit) - 1):
            t = k * 0.5 + 0.25
            if t < 1.0 or t > v["dur"] - 1.0 or any(a - 1 <= t <= b + 1 for a, b in oscuros) \
                    or any(abs(t - m) <= 1.6 for m in malos_ia) or any(a <= t <= b for a, b in malos_12b):
                continue
            q = quem[k] if k < len(quem) else 0.0
            p = max((math.hypot(*pan[j]) if j < len(pan) else 0.0) for j in (k - 1, k, k + 1))
            tb = tem[k] if k < len(tem) else 0.0
            luz = col[k][0] if k < len(col) else 0.3
            if q > 0.06 or p > 2.5 or tb > 3.0 or not 0.18 <= luz <= 0.85:
                continue
            puntos = min(nit[k] / ref, 2.0) * (1 - 4 * q) * (1 - 0.15 * p) * ia_peso
            if notas:                          # (mejora 2639) la nitidez desempata; manda lo que se ve
                puntos *= _captura_vale(v, t, notas) * min(max(nit[k] / ref, 0.6), 1.3) / max(1e-6, min(nit[k] / ref, 2.0)) \
                    / ia_peso ** 0.5
                if puntos > 0:
                    varias.append((puntos, t))
            elif mejor is None or puntos > mejor[0]:
                mejor = (puntos, t)
        if mejor:
            cand.append((mejor[0], v, mejor[1]))
        deja = []
        for puntos, t in sorted(varias, reverse=True):       # (mejora 2639) una toma larga da más de una, separadas
            if len(deja) >= min(CAPTURA_POR_TOMA[0], 1 + int(v["dur"] // CAPTURA_POR_TOMA_S)):
                break
            if all(abs(t - o) >= CAPTURA_POR_TOMA[1] for o in deja):
                cand.append((puntos * 0.75 ** len(deja), v, t))
                deja.append(t)
    if not cand:
        return 0
    por_momento = defaultdict(list)
    for c in sorted(cand, key=lambda c: -c[0]):
        por_momento[c[1].get("momento") or "FIESTA"].append(c)
    elegidas = []
    objetivo = min(cuantas * 2, cuantas + 9)   # de más: luego la IA local mira cada una y se quedan las mejores
    if any(_notas_de_cuadros(c[1]) for c in cand):
        objetivo = cuantas + 9                 # (mejora 2639) ya vienen con la nota de la IA: basta con unas cuantas más
    while len(elegidas) < objetivo and any(por_momento.values()):   # por turnos: maquillaje, ceremonia, fiesta...
        for m in ("MAQUILLAJE", "IGLESIA", "FIESTA") + tuple(k for k in por_momento if k not in MOMENTO_NOMBRE):
            if por_momento.get(m) and len(elegidas) < objetivo:
                elegidas.append(por_momento[m].pop(0))
    hechas_rutas = []
    os.makedirs(rutas.CAPTURAS, exist_ok=True)
    origenes = _origenes(rutas.CAPTURAS)
    hechas = 0
    previas = len([f for f in os.listdir(rutas.CAPTURAS) if f.lower().endswith(".jpg")])
    for n, (vale, v, t) in enumerate(sorted(elegidas, key=lambda c: (str(c[1]["hora"]), c[2])), previas + 1):
        mom = MOMENTO_NOMBRE.get(v.get("momento"), "FIESTA")
        salida = os.path.join(rutas.CAPTURAS, "CAPTURA %03d (%s).jpg" % (n, mom))
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.2f" % t, "-i", v["ruta"],
                            "-frames:v", "1", "-q:v", "2", salida], capture_output=True, creationflags=rutas.SIN_VENTANA)
        if r.returncode != 0 or not os.path.exists(salida):
            log("Aviso: no pude sacar la captura de %s" % v["nombre"])
            continue
        origen = _origen_de(v, t)
        if origen:
            origenes[os.path.basename(salida)] = origen
        try:                                   # la hora del cuadro en EXIF: cae en su momento al analizarla
            from PIL import Image
            hora = datetime.datetime.fromisoformat(str(v["hora"])) + datetime.timedelta(seconds=t)
            with Image.open(salida) as im:
                im.load()
                ex = Image.Exif()
                ex[306] = hora.strftime("%Y:%m:%d %H:%M:%S")
                ex[271] = "CAPTURA DE VIDEO"
                if origen:                     # (mejora 1176) de qué video y qué segundo, también dentro de la captura
                    ex[270] = "ORIGEN " + json.dumps(origen, ensure_ascii=True)
                im.save(salida, quality=95, exif=ex)
            os.utime(salida, (hora.timestamp(), hora.timestamp()))
        except Exception as ex:
            log("Aviso: captura sin hora (%s)" % ex)
        hechas += 1
        hechas_rutas.append((salida, v, t, vale))
        usados.append(_clave_video(v))
    if origenes:
        _origenes(rutas.CAPTURAS, origenes)
    hechas -= _quedarse_con_las_mejores(hechas_rutas, cuantas, log)
    log("Sin fotos JPG suficientes para la intro: %d capturas de los videos (por dentro, en %s)" % (hechas, rutas.CAPTURAS))
    return hechas


def _quedarse_con_las_mejores(capturas, cuantas, log=print):
    """La IA local mira cada captura y se quedan las `cuantas` mejores: los novios / la festejada y los momentos clave
    (beso, anillos, votos, primer baile, pastel, brindis), al menos 2 de cada momento si hay; las demas pasan a
    CAPTURAS/.descartadas (no se borran; la carpeta con punto no se usa). Sin IA local, se quedan todas. Devuelve cuantas
    aparto."""
    if len(capturas) <= cuantas:
        return 0
    try:
        import vision_ia
        if not vision_ia.modelo(log):
            return 0
    except Exception:
        return 0
    if any(_notas_de_cuadros(v) for _s, v, _t, _p in capturas):
        quedan = _capturas_con_nota(capturas, cuantas, log)
        if quedan is not None:
            return _apartar_capturas([c[0] for c in capturas if c[0] not in quedan])
    puntos = []
    for salida, v, _t, _p in capturas:
        ia = vision_ia.describir("foto", salida, 0.0, log) or {}
        et = set(ia.get("etiquetas") or [])
        p = 0.0 if ia.get("util") is False else 1.0 + 1.0 * bool(et & {"novia", "novio", "festejada"}) + \
            0.8 * bool(et & {"beso", "anillos", "votos", "primer_baile", "pastel", "brindis"}) + \
            0.2 * bool(et & {"familia", "grupo"})
        puntos.append((p, salida, v.get("momento")))
    puntos.sort(key=lambda x: -x[0])
    quedan = []
    for m in ("MAQUILLAJE", "IGLESIA", "FIESTA"):                # primero las 2 mejores de cada momento
        quedan += [x for x in puntos if x[2] == m][:2]
    quedan = quedan[:cuantas]
    for x in puntos:
        if len(quedan) >= cuantas:
            break
        if x not in quedan:
            quedan.append(x)
    n = _apartar_capturas([x[1] for x in puntos if x not in quedan])
    log("La IA local eligio las %d mejores capturas para la intro (de %d)." % (len(quedan), len(puntos)))
    return n


def _apartar_capturas(sobran):
    """Las capturas que no se quedan, a CAPTURAS/.descartadas (no se borran). Devuelve cuántas apartó."""
    aparte, n = os.path.join(rutas.CAPTURAS, ".descartadas"), 0
    for salida in sobran:
        os.makedirs(aparte, exist_ok=True)
        try:
            os.replace(salida, os.path.join(aparte, os.path.basename(salida)))
            n += 1
        except OSError:
            pass
    return n


def _capturas_con_nota(capturas, cuantas, log=print):
    """(22-dic, mejora 2639) El JUEZ (la misma pregunta que mira el plan, vision_ia.juez_cuadro) mira cada captura ya hecha:
    fuera las de 4 o menos y las de alguien tapando o de espaldas. De las demás, las que más valen (_captura_vale) sin
    amontonarse en la misma escena y con al menos 2 de cada momento si las hay. {rutas que se quedan}, o None si el juez
    no contestó (se eligen como antes)."""
    import datetime
    import vision_ia
    nombre = vision_ia.modelo(log)
    vistas, sin = [], 0
    for salida, v, t, puntos in capturas:
        img = vision_ia._foto(salida, vision_ia.JUEZ_LADO) if nombre else None
        d = vision_ia.juez_cuadro(nombre, img, crudo=True) if img else {}
        nota, _por = vision_ia.leer_juez(d)
        if nota is None:
            sin += 1
            continue
        mala = nota <= vision_ia.JUEZ_NOTA_MALA or str(d.get("primer_plano")) == "mucho" or d.get("intruso") is True or \
            (d.get("de_espaldas") is True and d.get("cara_visible") is False)
        hora = datetime.datetime.fromisoformat(str(v["hora"])) + datetime.timedelta(seconds=float(t))
        vistas.append({"ruta": salida, "vale": 0.0 if mala else puntos * nota / 9.0, "momento": v.get("momento"),
                       "hora": hora, "de": v.get("ruta"), "sub": (v.get("der") or {}).get("sub")})
    if not vistas or sin > len(capturas) // 2:
        return None
    libres, quedan = [x for x in vistas if x["vale"] > 0], []

    def misma(a, b):
        return a["de"] == b["de"] or bool(a["sub"] and a["sub"] == b["sub"]) or \
            abs((a["hora"] - b["hora"]).total_seconds()) < CAPTURA_ESCENA_S

    def ahora(x):
        return x["vale"] * CAPTURA_ESCENA ** sum(1 for q in quedan if misma(q, x)) * \
            (1.4 if sum(1 for q in quedan if q["momento"] == x["momento"]) < 2 else 1.0)
    while libres and len(quedan) < cuantas:
        x = max(libres, key=ahora)
        libres.remove(x)
        quedan.append(x)
    log("El juez miró las %d capturas de los videos: %d no sirven; se quedan las %d que más valen para la intro."
        % (len(vistas), sum(1 for x in vistas if x["vale"] <= 0), len(quedan)))
    return {x["ruta"] for x in quedan}


def _huella_rapida(ruta, tam):
    """Huella de un archivo sin leerlo entero (tamano + primer y ultimo trozo): para no copiar dos veces lo mismo."""
    import hashlib
    h = hashlib.sha1(str(tam).encode())
    with open(ruta, "rb") as f:
        h.update(f.read(262144))
        if tam > 524288:
            f.seek(-262144, 2)
            h.update(f.read(262144))
    return h.hexdigest()


def copiar_material(rutas_origen, avance=None, forzar_tipo=None, cancelado=None, examen=None):
    """Copia archivos (o carpetas completas, con subcarpetas) a 1 MATERIAL/FOTOS|VIDEOS|DRON segun su tipo.
    avance(bytes_hechos, bytes_total, nombre, i, n). No pisa nada: el mismo archivo (aunque tenga otro nombre) se omite, y
    otro distinto con el mismo nombre (dos camaras con DSC_0001.JPG) queda como «DSC_0001 (2).JPG».
    Devuelve {"copiados": {tipo: n}, "ya_estaban": n, "otros": {".ext": n}, "bytes": copiados}."""
    import shutil
    examen = examen or examinar_origen(rutas_origen, forzar_tipo)
    pares, total = examen["pares"], max(1, examen["bytes"])
    libre = shutil.disk_usage(rutas.MATERIAL if os.path.isdir(rutas.MATERIAL) else BASE).free
    if examen["bytes"] > libre - 500e6:
        raise RuntimeError("No hay espacio en el disco para el material: hacen falta %.1f GB y quedan %.1f GB."
                           % (examen["bytes"] / 1e9, libre / 1e9))
    hechos = dict.fromkeys(CARPETAS, 0)
    ya, hecho_b, copiado_b = 0, 0, 0
    indice = {}                                # tipo -> {tamano: [rutas ya en la carpeta]}

    def tamanos(t):
        if t not in indice:
            d = {}
            os.makedirs(CARPETAS[t], exist_ok=True)
            for e in os.scandir(CARPETAS[t]):
                if e.is_file():
                    d.setdefault(e.stat().st_size, []).append(e.path)
            indice[t] = d
        return indice[t]

    for i, (a, t) in enumerate(pares, 1):
        if cancelado and cancelado():
            raise Cancelado()
        tam = os.path.getsize(a)
        nombre = os.path.basename(a)
        if avance:
            avance(hecho_b, total, nombre, i, len(pares))
        iguales = tamanos(t).get(tam) or []
        if iguales:                            # mismo tamano: ¿es el mismo archivo con otro nombre?
            h = _huella_rapida(a, tam)
            if any(os.path.exists(x) and (os.path.samefile(x, a) or _huella_rapida(x, tam) == h) for x in iguales):
                ya += 1
                hecho_b += tam
                continue
        base, ext = os.path.splitext(nombre)
        destino, k = os.path.join(CARPETAS[t], nombre), 2
        while os.path.exists(destino):
            destino = os.path.join(CARPETAS[t], "%s (%d)%s" % (base, k, ext))
            k += 1
        parcial = destino + ".copiando"        # si se corta (disco lleno, se desconecta), no queda un video a medias
        try:
            with open(a, "rb") as fo, open(parcial, "wb") as fd:
                while True:
                    if cancelado and cancelado():
                        raise Cancelado()
                    buf = fo.read(8 << 20)
                    if not buf:
                        break
                    fd.write(buf)
                    hecho_b += len(buf)
                    if avance:
                        avance(hecho_b, total, nombre, i, len(pares))
            shutil.copystat(a, parcial)        # la fecha del archivo se conserva: el analizador la usa
            rutas.reemplazar(parcial, destino)
        except BaseException:
            try:
                os.remove(parcial)
            except OSError:
                pass
            raise
        tamanos(t).setdefault(tam, []).append(destino)
        hechos[t] += 1
        copiado_b += tam
    if avance:
        avance(total, total, "", len(pares), len(pares))
    return {"copiados": hechos, "ya_estaban": ya, "otros": examen["otros"], "bytes": copiado_b}


# ------------------------------------------------------------------ plan sin DaVinci
class _PlantillaFalsa:
    """(23-dic, mejora 2642) con su música, leída del .drp con que nace el proyecto (pistas_molde): el plan de antes de
    armar corta al mismo compás que el armado. Sin ella (apagada, o sin el .drp), como siempre: solo sus marcadores."""
    def __init__(self, nombre, d):
        self.nombre, self.d, self.p = nombre, d, None

    def _pistas(self):
        if self.p is None:
            self.p = {}
            try:
                import mejoras
                import pistas_molde
                if mejoras.activa(2642):
                    self.p = pistas_molde.pistas(self.nombre) or {}
            except Exception:
                pass
        return self.p

    def GetName(self):
        return self.nombre

    def GetSetting(self, clave):
        return {"timelineFrameRate": self.d.get("fps", 24.0), "timelineResolutionWidth": 1920,
                "timelineResolutionHeight": 1080}.get(clave)

    def GetMarkers(self):
        return {int(f): m for f, m in (self.d.get("marcadores") or {}).items()}

    def GetStartFrame(self):
        return self._pistas().get("ini", 0)

    def GetEndFrame(self):
        return self._pistas().get("fin", 0)

    def GetTrackCount(self, tipo):
        return len(self._pistas().get("audio") or ()) if tipo == "audio" else 0

    def GetTrackName(self, _tipo, i):
        return self._pistas()["audio"][i - 1][0]

    def GetItemListInTrack(self, _tipo, i):
        import pistas_molde
        return [pistas_molde.Clip(c) for c in self._pistas()["audio"][i - 1][1]]


class _ResolveFalso:
    """Lo minimo de la API para PLANIFICAR sin DaVinci abierto: las 4 plantillas con sus marcadores (los que trae el
    programa en recursos/plantillas_marcadores.json)."""
    def __init__(self, plantillas):
        self.tls = [_PlantillaFalsa(n, d) for n, d in plantillas.items()]

    def GetProjectManager(self):
        return self

    def GetCurrentProject(self):
        return self

    def GetTimelineCount(self):
        return len(self.tls)

    def GetTimelineByIndex(self, i):
        return self.tls[i - 1]


def guardar_plan(rep):
    """El ultimo plan previo queda en datos/analisis/plan_previo.json (lo lee la ventana y las pruebas)."""
    if rep:
        am._guardar_json(os.path.join(rutas.ANALISIS, "plan_previo.json"),
                         {"evento": rep.get("evento"), "versiones": rep.get("versiones", [])})
        try:                                     # (mejora 2391) y en la bóveda del evento, con las de las plantillas
            import boveda
            boveda.guardar_estructura("VIDEOS DEL PROGRAMA", {"evento": rep.get("evento"),
                                                              "versiones": rep.get("versiones", [])}, am._raices())
        except Exception:
            pass


def boveda_tras_armar(log=print):
    """(21-dic, mejora 2391) Lo que se midió ARMANDO (voces, encuadre, cortes) queda también junto al material: otro
    armado, otra PC o un «Borrar caché» ya no lo vuelven a medir. No lanza nunca."""
    try:
        import boveda
        boveda.poner_al_dia(am._raices(), log)
        import carpeta_material                  # (26-dic, mejora 3094) las imágenes del catálogo, si aún terminan
        carpeta_material.esperar(5.0)
    except Exception:
        pass


def _sin_capturas_de_mas(analisis):
    """(23-dic, mejora 2706; VISTO en seco con 12 fotos del evento y 5 capturas: 3 de las 8 de la intro de 1, 3, 15 y 30
    min eran cuadros del video) Con menos de 17 fotos se sacan capturas (_fotos_que_quiero) para que las plantillas cierren
    con fotos, y ellas las usan solo si faltan (armar_ref._fotos_buenas). Los videos del programa no las distinguen: con
    fotos del evento para su intro se arman sin ellas, o con las justas para llegar a FOTOS_DE_SOBRA (unas fotos se caen
    por oscuras, repetidas o con los ojos cerrados: de 9 quedaban 7 y la intro salía con un hueco)."""
    try:
        import mejoras
        items = analisis.get("items") or []
        fotos = [i for i in items if i.get("tipo") == "foto" and not i.get("descartar")]
        captura = [i for i in fotos if str(i.get("camara") or "").upper() == "CAPTURA DE VIDEO"
                   or os.path.basename(str(i.get("ruta") or "")).upper().startswith("CAPTURA ")]
        fuera = {id(i) for i in captura}
        suyas = sum(1 for i in fotos if id(i) not in fuera and (i.get("ia") or {}).get("util") is not False)
        if not captura or suyas < FOTOS_INTRO or not mejoras.activa(2706):
            return analisis
        captura.sort(key=lambda i: str(i.get("hora") or ""))
        n = min(len(captura), max(0, FOTOS_DE_SOBRA - suyas))
        fuera -= {id(captura[int((k + 0.5) * len(captura) / n)]) for k in range(n)}      # repartidas por el día
        return dict(analisis, items=[i for i in items if id(i) not in fuera])
    except Exception:
        return analisis


def _con_fotos_de_ensayo(analisis):
    """(23-dic, mejora 2707; COMPROBADO en seco con el XV 19-dic) Un evento SIN fotos no tiene nada para la intro hasta
    que el armado saca sus capturas: en la sala de espera el plan de los videos del programa salía vacío («Faltan fotos o
    videos») y el juez no miraba ni una toma de ellos, sin decirlo: toda su revisión caía con la persona ya esperando
    (5,5 min en su armado). Para planear basta con que las haya: con estas, los videos que salen son los mismos que con
    las capturas de verdad (1 min 30 de 30, su vertical 32 de 32, 3 min 54 de 54, 15 min 71 de 71). Solo para el juez."""
    try:
        import glob
        import mejoras
        items = analisis.get("items") or []
        videos = sorted((i for i in items if i.get("tipo") == "video" and not i.get("descartar")),
                        key=lambda i: str(i.get("hora") or ""))
        if not videos or not mejoras.activa(2707) or any(
                i.get("tipo") == "foto" and not i.get("descartar") for i in items):
            return analisis
        jpg = sorted(glob.glob(os.path.join(rutas.RECURSOS, "inicio_fotos", "*.jpg")))
        ensayo, n = [], min(len(jpg), _fotos_que_quiero())
        for k in range(n):
            v = videos[int((k + 0.5) * len(videos) / n)]
            ensayo.append({"tipo": "foto", "ruta": jpg[k], "nombre": "CAPTURA %03d.jpg" % (k + 1), "hora": v.get("hora"),
                           "momento": v.get("momento"), "camara": "CAPTURA DE VIDEO", "horizontal": True, "brillo": 0.5,
                           "ancho_visto": 1920, "alto_visto": 1080, "nitidez": 20.0, "descartar": False,
                           "dhash": "%016x" % ((k + 1) * 0x9E3779B97F4A7C15 % 2 ** 64)})
        return dict(analisis, items=items + ensayo)
    except Exception:
        return analisis


def plan_previo(analisis, log=print, solo=None, tipo_evento="xv", evento="", verticales=True,
                formato="horizontal", **_):
    """El plan de cada version (cuantos planos por zona, camara lenta, estabilizar) SIN conectar con DaVinci: usa los
    marcadores de las plantillas que trae el programa. Devuelve el reporte de build_trailers o None."""
    try:
        with open(os.path.join(rutas.RECURSOS, "plantillas_marcadores.json"), encoding="utf-8") as f:
            plantillas = json.load(f)
    except Exception:
        return None
    import re
    repiten = {}                                # version -> planos que repiten video (un solo aviso al final, no uno por zona)

    def decir(*a, **k):
        t = " ".join(str(x) for x in a)
        m = re.match(r"AVISO: (\S+) .*?: (\d+) planos repiten video", t)
        if m:
            repiten[m.group(1)] = repiten.get(m.group(1), 0) + int(m.group(2))
        else:
            log(t.replace(" | 0 cortes al ritmo", ""))      # el ritmo se mide despues, ya con la musica en DaVinci

    ruta = rutas.codigo("build_trailers.py")
    g = {"__name__": "build_trailers", "resolve": _ResolveFalso(plantillas), "BASE": BASE,
         "ANALISIS": _sin_capturas_de_mas(analisis),
         "EVENTO": evento or None, "SOLO": solo or None, "REHACER": True, "DRY_RUN": True, "SIN_RESOLVE": True,
         "TIPO_EVENTO": tipo_evento, "VERTICALES": bool(verticales), "FORMATO": formato, "print": decir}
    exec(rutas.compilado(ruta), g)                # (mejora 2544) compilado una vez, no en cada plan
    if repiten:
        claves = sorted(repiten, key=lambda v: int(re.sub(r"\D", "", v) or 0))
        vs = [re.sub(r"(\d+)", r"\1 ", v) for v in claves]              # «15min» -> «15 min»
        lista = vs[0] if len(vs) == 1 else ", ".join(vs[:-1]) + " y " + vs[-1]
        if len(vs) == 1:
            log("Con el video que hay, la versión de %s repite %d tomas: con más video queda mejor." % (lista, repiten[claves[0]]))
        else:
            log("Con el video que hay, las versiones de %s repiten tomas (%s): con más video quedan mejor."
                % (lista, " · ".join("%s: %d" % (v, repiten[k]) for v, k in zip(vs, claves))))
    res = g.get("result")
    if isinstance(res, dict):
        res["repiten"] = repiten
    return res


def chequeo():
    """Chequeo de arranque: [(nombre, ok, detalle)]. No toca DaVinci."""
    import shutil
    res = []
    rutas.crear_carpetas()
    m = revisar_material()
    c = m["cuenta"]
    res.append(("Fotos de la intro", c["foto"] >= MINIMOS["foto"],
                "%d fotos" % c["foto"] if c["foto"] >= MINIMOS["foto"] else
                "faltan %d fotos" % (MINIMOS["foto"] - c["foto"])))
    res.append(("Videos", c["video"] >= MINIMOS["video"],
                "%d videos" % c["video"] if c["video"] else "no hay videos"))
    res.append(("Dron", True, "%d tomas" % c["dron"] if c["dron"] else "sin tomas de dron (opcional)"))
    ff = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    res.append(("ffmpeg", ff, "listo" if ff else "falta ffmpeg"))
    propio = os.environ.get("TRAILER_EDITOR") == "propio"      # (25-dic) sin DaVinci Studio: arma el motor del programa
    dv = propio or os.path.exists(rutas.SCRIPT_LIB) or bool(rutas.buscar_davinci())   # (1.9.27) tambien en otra carpeta
    res.append(("Editor" if propio else "DaVinci Resolve", dv, "el del programa (sin DaVinci)" if propio else
                "instalado" if dv else "no encuentro DaVinci Resolve Studio"))
    pl = os.path.exists(rutas.PLANTILLAS_DRP)
    res.append(("Plantillas", pl, "listas" if pl else "falta %s" % os.path.basename(rutas.PLANTILLAS_DRP)))
    if not propio:                                # (sin DaVinci, sus carpetas no se tocan)
        try:
            os.makedirs(rutas.DIR_LUT_MCP, exist_ok=True)
            lut = os.access(rutas.DIR_LUT_MCP, os.W_OK)
        except Exception:
            lut = False
        res.append(("Color y ruido", lut, "carpeta de LUT lista" if lut else "sin permiso en la carpeta de LUT"))
    try:                                     # (1.9.45, MEDIDO: importar numpy aqui, al abrir, tenia el candado de
        import importlib.util                # Python casi 1 s y la ventana se trababa) solo se mira que este
        lib = importlib.util.find_spec("numpy") is not None
    except Exception:
        lib = False
    res.append(("Ritmo de la musica", lib, "listo" if lib else "falta numpy"))
    return res


def _resumen(items):
    res = {}
    for it in items:
        if it.get("descartar") or not it.get("momento"):
            continue
        r = res.setdefault(it["momento"], {"fotos": 0, "videos": 0, "dron": 0, "min": 0.0})
        r["fotos" if it["tipo"] == "foto" else "videos"] += 1
        r["dron"] += it["tipo"] == "dron"
        r["min"] += it.get("dur", 0) / 60.0 if it["tipo"] != "foto" else 0
    return res


def _carpetas_davinci():
    return rutas.carpetas_davinci()


def _dvr():
    api = os.environ.get("RESOLVE_SCRIPT_API") or rutas.SCRIPT_API
    lib = os.environ.get("RESOLVE_SCRIPT_LIB") or rutas.SCRIPT_LIB
    if not os.path.exists(lib):
        # (1.9.27) la ruta de siempre, la recordada, la del DaVinci abierto, la de los .drp y todos los discos; deja
        # tambien rutas.RESOLVE_APP ahi para poder ABRIRLO (antes se encontraba pero se abria el de C:)
        lib = rutas.buscar_davinci() or lib
    if os.path.exists(lib):
        os.environ["RESOLVE_SCRIPT_LIB"] = lib
    os.environ["RESOLVE_SCRIPT_API"] = api
    if rutas.CONGELADO:
        # Desde el .exe: fusionscript busca python3.dll en PYTHON3HOME y sus DLL en la carpeta de Resolve
        os.environ.setdefault("PYTHON3HOME", rutas.PROGRAMA)
        if rutas.ES_WIN and os.path.isdir(os.path.dirname(lib)):
            try:
                os.add_dll_directory(os.path.dirname(lib))
            except Exception:
                pass
    mods = os.path.join(api, "Modules")
    if not os.path.exists(lib):
        donde = ", ".join(_carpetas_davinci()) or "ninguna carpeta de DaVinci"
        try:
            import registro
            registro.info("DaVinci: no esta fusionscript en %s ni en %s." % (lib, donde))
        except Exception:
            pass
        # (1.9.27) el detalle va en el mensaje: el REPORTE solo trae el error, no la linea de antes
        raise RuntimeError("No encuentro DaVinci Resolve Studio en esta computadora. Ábrelo y vuelve a pulsar ▶ (debe "
                           "ser la versión Studio: la gratuita no deja que otros programas la controlen).\n"
                           "[busqué fusionscript.dll en: %s; %s]" % (os.path.dirname(lib), donde))
    if os.path.isdir(mods) and mods not in sys.path:
        sys.path.append(mods)
    try:
        import DaVinciResolveScript
    except ImportError as ex:
        # (30-nov) sin la carpeta Modules (otra instalacion o una version que no la trae), lo mismo que hace
        # DaVinciResolveScript.py: cargar fusionscript directamente
        try:
            import importlib.machinery
            import importlib.util
            cargador = importlib.machinery.ExtensionFileLoader("fusionscript", lib)
            spec = importlib.util.spec_from_file_location("fusionscript", lib, loader=cargador)
            DaVinciResolveScript = importlib.util.module_from_spec(spec)
            cargador.exec_module(DaVinciResolveScript)
            sys.modules["DaVinciResolveScript"] = DaVinciResolveScript
        except Exception as ex2:
            raise RuntimeError("DaVinci Resolve está instalado pero no se pudo cargar su conexión (%s / %s). Reinstala "
                               "DaVinci Resolve Studio o actualízalo." % (ex, ex2))
    if os.environ.get("TRAILER_PERFIL_DV") == "1":     # (23-nov) medir cada llamada a DaVinci: herramientas/perfil_davinci.py
        try:
            import perfil_davinci
            perfil_davinci.instalar(DaVinciResolveScript)
        except Exception:
            pass
    return DaVinciResolveScript


def _sin_titulo(nombre):
    n = (nombre or "").strip().lower()
    return not n or n.startswith(("untitled project", "proyecto sin t", "sin titulo", "sin título"))


def parar_render(log=print):
    """(2-dic, la persona: «al cancelar el trabajo no lo cancela de inmediato») «Cancelar» corta el proceso del armado a
    los pocos segundos (trailer_xv._cortar_trabajo): si DaVinci seguía renderizando, el render se detiene aquí. Sin
    abrir DaVinci ni cambiar de proyecto. True si había un render y se detuvo."""
    if not resolve_abierto():
        return False
    try:
        r = _dvr().scriptapp("Resolve")
        pm = r.GetProjectManager() if r is not None else None
        p = pm.GetCurrentProject() if pm is not None else None
        if p is None or not p.IsRenderingInProgress():
            return False
        for _ in range(4):                       # con la tarjeta llena la primera orden no siempre llega
            p.StopRendering()
            time.sleep(1.0)
            if not p.IsRenderingInProgress():
                break
        log("Render detenido en DaVinci (Cancelar).")
        return True
    except Exception:
        return False


def resolve_abierto():
    """True si el proceso de DaVinci Resolve esta corriendo (sin tocar su API: nunca se cuelga)."""
    try:
        if rutas.ES_WIN:
            # (17-nov) en bytes: tasklist responde en la pagina de codigos de la consola (Windows en espanol: acentos
            # en cp850) y leerlo como texto UTF-8 rompia la lectura («DaVinci cerrado» aunque estuviera abierto)
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe", "/NH"], capture_output=True,
                               timeout=5, creationflags=rutas.SIN_VENTANA)
            return b"resolve.exe" in (r.stdout or b"").lower()
        r = subprocess.run(["pgrep", "-x", "Resolve"], capture_output=True, text=True, errors="replace", timeout=5)
        return r.returncode == 0
    except Exception:
        return False


def cerrar_davinci(log=print, espera_s=90):
    """(26-nov, la persona: «cuando borre caché debe... cerrar DaVinci automáticamente y borrar toda la caché») Guarda el
    proyecto abierto (nunca «Untitled Project»: saca un cuadro y la API se cuelga) y cierra DaVinci; si se queda
    preguntando por sus tareas, a los 45 s se termina (ya está guardado). Nunca mientras renderiza. Va en un hilo, no
    en el de la ventana. True si DaVinci quedó cerrado (o ya lo estaba)."""
    if not resolve_abierto():
        return True
    try:
        import renderizar
        with CANDADO:
            r = conectar_resolve(log, quedarse=True)
            p = r.GetProjectManager().GetCurrentProject()
            if p is not None and p.IsRenderingInProgress():
                log("DaVinci está renderizando: no lo cierro.")
                return False
            log("Cierro DaVinci para borrar su caché (el proyecto queda guardado).")
            renderizar._reiniciar_davinci(r, p, log, espera_s)
    except Exception as ex:
        log("Aviso: no pude cerrar DaVinci (%s)" % ex)
    return not resolve_abierto()


def estado_davinci():
    """(abierto, proyecto). Sin usar la API de Resolve ni el candado, para no frenar nunca al boton Play:
    el nombre del proyecto se lee del titulo de la ventana en Windows."""
    if not resolve_abierto():
        return False, ""
    proyecto = ""
    for t in _titulos_resolve(todos=True):
        if t.startswith("DaVinci Resolve") and " - " in t:
            proyecto = t.split(" - ", 1)[1].strip()
    return True, proyecto


def dialogos_resolve(exe="resolve.exe"):
    """Titulos de ventanas de Resolve que no son la principal (p. ej. 'Crear proyecto', 'Organizador de
    proyectos'). Con un cuadro asi abierto, la API se bloquea o no responde."""
    return _titulos_resolve(False, exe)


def _titulos_resolve(todos=False, exe="resolve.exe"):
    """Titulos de las ventanas visibles de Resolve (Windows). todos=False: sin la ventana principal."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    titulos = []

    def es_resolve(pid):
        h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            buf = ctypes.create_unicode_buffer(520)
            n = wintypes.DWORD(520)
            return bool(k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))) and \
                buf.value.lower().endswith("\\" + exe)
        finally:
            k32.CloseHandle(h)

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cada(hwnd, _):
        if u32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            buf = ctypes.create_unicode_buffer(256)
            u32.GetWindowTextW(hwnd, buf, 256)
            if buf.value and es_resolve(pid.value):
                titulos.append(buf.value)
        return True
    try:
        u32.EnumWindows(cada, 0)
    except Exception:
        return []
    return titulos if todos else [t for t in titulos if not t.startswith("DaVinci Resolve")]


ORGANIZADOR = ("organizador de proyectos", "project manager")   # se cierra solo al abrir el proyecto


def _bloqueos(incluir_organizador):
    return [t for t in dialogos_resolve()
            if incluir_organizador or not t.lower().startswith(ORGANIZADOR)]


CUADROS_NUESTROS = ("crear proyecto", "create project", "guardar proyecto", "save project")


def _cerrar_cuadros(titulos):
    """Cierra (= Cancelar) ventanas de Resolve con esos titulos. Solo Windows."""
    if os.name != "nt":
        return 0
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    hechas = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cada(h, _):
        buf = ctypes.create_unicode_buffer(256)
        u32.GetWindowTextW(h, buf, 256)
        if u32.IsWindowVisible(h) and buf.value.lower().startswith(titulos):
            u32.PostMessageW(h, 0x0010, 0, 0)          # WM_CLOSE
            hechas.append(buf.value)
        return True
    u32.EnumWindows(cada, 0)
    return len(hechas)


# --- bibliotecas de proyectos de DaVinci (dblist.conf) -------------------------------------------------------------
# (23-nov, VISTO) La persona movio «E:\VFX-EDICION VIDEOS\DAVINCI RESOLVE\RECURSOS PREMIUN» a «E:\RECURSOS PREMIUN» y
# con ella la biblioteca de DaVinci (GANCHOS PACK, donde vive EVENTOS CINEMA). DaVinci arranco SIN NINGUNA biblioteca
# (davinci_resolve.log: «Cannot connect to ... database: path not found»), contesto a la API y se CAYO (volcado .dmp)
# al pedirle el proyecto; el vigia lo cerro, se reintento, paso igual y salio «DaVinci se trabó en armado». Antes de
# hablarle se mira su lista: la biblioteca que ya no esta donde dice y aparece movida se apunta ahi (con DaVinci
# cerrado; copia de la lista en dblist.conf.antes-<fecha>); si no queda ninguna, se dice que pasa en vez de tumbarlo.
_BIBLIOTECAS = {"listo": False, "avisado": False}
_NO_MIRAR = {"windows", "program files", "program files (x86)", "programdata", "system volume information",
             "recovery", "perflogs", "users", "applications", "library", "system"}


def _dblist():
    """La lista de bibliotecas de proyectos de DaVinci (dblist.conf), o None."""
    if rutas.ES_WIN:
        dirs = [os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Preferences")]
    else:
        dirs = [os.path.expanduser("~/Library/Preferences/Blackmagic Design/DaVinci Resolve"),
                os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Preferences")]
    for d in dirs:
        p = os.path.join(d, "dblist.conf")
        if os.path.isfile(p):
            return p
    return None


def _ruta_de_dblist(s):
    """dblist.conf guarda «E\\carpeta» (sin los dos puntos: son su separador)."""
    if rutas.ES_WIN and len(s) >= 2 and s[0].isalpha() and s[1] == "\\":
        return s[0] + ":" + s[1:]
    return s


def _clave_ruta(p):
    return os.path.normcase(os.path.normpath(p))


def _raices_discos():
    if rutas.ES_WIN:
        import ctypes
        k32 = ctypes.windll.kernel32
        return [c + ":\\" for c in "CDEFGHIJKLMNOPQRSTUVWXYZ" if k32.GetDriveTypeW(c + ":\\") in (2, 3)]  # sin red
    try:
        vols = [os.path.join("/Volumes", v) for v in sorted(os.listdir("/Volumes"))]
    except OSError:
        vols = []
    return vols + [os.path.expanduser("~")]


def _buscar_biblioteca(vieja, usadas):
    """Donde quedo una biblioteca que ya no esta en su carpeta: el final de su ruta («RECURSOS PREMIUN\\GANCHOS
    PACK», «GANCHOS PACK»...) en la raiz de cada disco o una carpeta mas adentro, con su «Resolve Projects»."""
    partes = [p for p in re.split(r"[\\/]+", vieja) if p]
    disco = ""
    if rutas.ES_WIN:
        disco, partes = (partes[0].upper() + "\\") if partes else "", partes[1:]
    elif partes[:1] in (["Volumes"], ["Users"]):
        disco = "/" + "/".join(partes[:2])
        partes = partes[2:]
    if not partes:
        return None
    raices = sorted(_raices_discos(), key=lambda r: r.upper() != disco.upper())     # su mismo disco primero
    bases = []
    for r in raices:
        bases.append(r)
        try:
            bases += [os.path.join(r, d) for d in sorted(os.listdir(r))
                      if not d.startswith(("$", ".")) and d.lower() not in _NO_MIRAR]
        except OSError:
            pass
    for k in range(len(partes)):                    # de la ruta entera (otro disco) a solo su carpeta
        for b in bases:
            cand = os.path.join(b, *partes[k:])
            if _clave_ruta(cand) not in usadas and os.path.isdir(os.path.join(cand, "Resolve Projects")):
                return cand
    return None


def _escribir_dblist(ruta, texto, cambios):
    """cambios: {n de linea: carpeta nueva}. Lo de antes queda copiado al lado (no se borra nada)."""
    import shutil
    lineas = texto.splitlines(True)
    for i, nueva in cambios.items():
        cuerpo = lineas[i].rstrip("\r\n")
        partes = cuerpo.split(":")
        partes[1] = nueva[0] + nueva[2:] if rutas.ES_WIN and nueva[1:2] == ":" else nueva
        lineas[i] = ":".join(partes) + lineas[i][len(cuerpo):]
    copia, n = "%s.antes-%s" % (ruta, time.strftime("%Y%m%d-%H%M%S")), 1
    while os.path.exists(copia if n == 1 else "%s-%d" % (copia, n)):
        n += 1
    shutil.copy2(ruta, copia if n == 1 else "%s-%d" % (copia, n))
    tmp = ruta + ".tmp"
    with open(tmp, "wb") as f:
        f.write("".join(lineas).encode("utf-8", "surrogateescape"))
    os.replace(tmp, ruta)


def _revisar_bibliotecas(log):
    """Antes de hablarle a DaVinci (ver arriba). Una vez por sesion si todo esta bien; sin ninguna biblioteca que
    DaVinci encuentre: error claro (RuntimeError)."""
    if _BIBLIOTECAS["listo"]:
        return
    ruta = _dblist()
    try:
        with open(ruta, "rb") as f:
            texto = f.read().decode("utf-8", "surrogateescape")
    except (OSError, TypeError):            # sin lista (DaVinci nunca abierto): nada que mirar
        _BIBLIOTECAS["listo"] = True
        return
    libs = []
    for i, linea in enumerate(texto.splitlines()):
        partes = linea.split(":")
        if len(partes) >= 3 and partes[-1].strip().upper() == "DISK" and partes[1].strip():
            libs.append((i, partes[0], _ruta_de_dblist(partes[1])))
    faltan = [b for b in libs if not os.path.isdir(b[2])]
    if not faltan:
        _BIBLIOTECAS["listo"] = True
        return
    sirve = len(faltan) < len(libs)          # alguna si esta donde dice (la de siempre desde el 20-nov: REDES SOCIALES)
    usadas = {_clave_ruta(p) for _, _, p in libs}
    halladas = {}
    for i, nombre, vieja in faltan:
        nueva = _buscar_biblioteca(vieja, usadas)
        if nueva:
            halladas[i] = (nombre, vieja, nueva)
            usadas.add(_clave_ruta(nueva))
    if halladas:
        import vigia_davinci
        if vigia_davinci.abierto():
            if sirve:                        # trabaja con otra que si encuentra: no se le cierra a la persona
                if not _BIBLIOTECAS["avisado"]:
                    _BIBLIOTECAS["avisado"] = True
                    for nombre, vieja, nueva in halladas.values():
                        log("AVISO: DaVinci no encuentra su biblioteca «%s» (estaba en %s; ahora está en %s). "
                            "Ciérralo y vuelve a intentar: la apunto yo." % (nombre, vieja, nueva))
                return
            # sin ninguna biblioteca no hay proyecto abierto que perder, y pedirle el proyecto lo tumba (23-nov)
            vigia_davinci.cerrar("DaVinci está abierto sin su biblioteca de proyectos")
        try:
            _escribir_dblist(ruta, texto, {i: h[2] for i, h in halladas.items()})
        except OSError as ex:
            log("AVISO: no pude corregir la lista de bibliotecas de DaVinci (%s)." % ex)
            halladas = {}
        for nombre, vieja, nueva in halladas.values():
            log("DaVinci no encontraba su biblioteca de proyectos «%s» (estaba en %s): la apunté a %s, donde está "
                "ahora." % (nombre, vieja, nueva))
        sirve = sirve or bool(halladas)
    if not sirve:
        raise RuntimeError(
            "DaVinci no encuentra su biblioteca de proyectos «%s» (estaba en %s): ¿moviste o renombraste esa carpeta? "
            "Abre DaVinci y, en el Organizador de proyectos › Bibliotecas de proyectos, agrégala desde donde está "
            "ahora; luego vuelve a intentar." % (faltan[0][1], faltan[0][2]))
    _BIBLIOTECAS["listo"] = True


class _Vigilante:
    """Mientras se abre el proyecto: si Resolve saca un cuadro que bloquea la API ("Crear proyecto"...),
    lo cancela para que la llamada no se quede esperando para siempre."""
    def __init__(self, log):
        self.log, self.fin = log, threading.Event()

    def __enter__(self):
        def vigilar():
            while not self.fin.wait(2.0):
                if _cerrar_cuadros(CUADROS_NUESTROS):
                    self.log("AVISO: DaVinci abrio un cuadro que bloqueaba la conexion; se cancelo solo.")
        threading.Thread(target=vigilar, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.fin.set()


def conectar_resolve(log, quedarse=False):
    """quedarse: (19-nov) lo que corre en segundo plano (IntelliSearch, leer el ruido) acepta el proyecto de un video
    que la persona tenga abierto: antes la sacaba de ahi y le cargaba EVENTOS CINEMA mientras editaba."""
    with _Vigilante(log):
        return _conectar_resolve(log, quedarse)


_CONEXION = {"r": None}
ASENTAR_S = 3.0               # (2-dic) tras abrir DaVinci, antes del trabajo pesado (10 s: «tarda en pensar»)


def _conexion_viva():
    """(1.8.2, la persona: «pule la rapidez de respuesta con DaVinci») La conexion de la vez anterior, si DaVinci
    sigue contestando por ella (una llamada barata); si DaVinci se cerro o se reinicio, None y se conecta de nuevo.
    Antes cada accion (Editar, Renderizar lo editado, el ruido, IntelliSearch) volvia a llamar a scriptapp."""
    r = _CONEXION.get("r")
    if r is None:
        return None
    try:
        if r.GetProjectManager() is not None:
            return r
    except Exception:
        pass
    _CONEXION["r"] = None
    return None


_ADELANTO = {"t": 0.0}
# (5-dic, MEDIDO armando 1 min: DaVinci abrió de fondo, se quedó en su «Organizador de proyectos» SIN contestar y se
# esperaron 90 + 75 s antes de cerrarlo y abrirlo otra vez —entonces contestó en 31 s—: 221 s de 864. Igual el 5-dic a las
# 02:33) Parado ahí ORGANIZADOR_MUDO_S y con MUDO_DESDE_S desde que se abrió (contesta en 11-49 s) = atascado: se reabre ya.
ORGANIZADOR_MUDO_S = 20.0
MUDO_DESDE_S = 50.0
_MUDO = {"t": 0.0, "atascado": False}


def _organizador_mudo(abrio):
    """True si DaVinci (abierto en `abrio`) sigue sin contestar y lleva ORGANIZADOR_MUDO_S solo con su Organizador de
    proyectos a la vista: sin proyecto abierto (su ventana se llamaría «DaVinci Resolve - …») no se pierde nada por
    cerrarlo. Se llama solo mientras NO contesta. Solo Windows."""
    if os.name != "nt":
        return False
    tit = _titulos_resolve(True)
    if not any(t.lower().startswith(ORGANIZADOR) for t in tit) or any(t.startswith("DaVinci Resolve") for t in tit):
        _MUDO["t"] = 0.0
        return False
    _MUDO["t"] = _MUDO["t"] or time.time()
    return time.time() - _MUDO["t"] >= ORGANIZADOR_MUDO_S and time.time() - abrio >= MUDO_DESDE_S


def adelantar_resolve(log):
    """(4-dic, la persona: «optimiza todos los pasos para que no pierdan el tiempo»; MEDIDO en la boda de hoy: DaVinci
    se abría recién después del análisis y tardaba 29 s en contestar + 25 s en asentarse) Con el análisis YA hecho (la IA
    ya no necesita la tarjeta) se abre DaVinci de fondo mientras se renombra, se ordena y se piensa el plan; al
    conectar solo se espera lo que falte. Nunca con DaVinci ya abierto. TRAILER_ADELANTAR_DAVINCI=0 lo apaga."""
    if os.environ.get("TRAILER_ADELANTAR_DAVINCI") == "0":
        return
    try:
        import vigia_davinci
        if vigia_davinci.abierto():
            return
        _revisar_bibliotecas(log)                 # su biblioteca de proyectos apuntada ANTES de abrirlo
        if rutas.abrir_resolve():
            _ADELANTO["t"] = time.time()
            log("DaVinci se abre de fondo mientras se ordena el material.")
    except Exception as ex:
        log("Aviso: no pude abrir DaVinci de fondo (%s): se abre al conectar." % ex)


def _minutos_de(variable, defecto):
    try:
        return max(0.1, float(os.environ.get(variable) or defecto))
    except ValueError:
        return float(defecto)


# (8-dic) el DaVinci abierto escondido esperando «Empezar»: si en estos minutos no se arma, se cierra (la variable, para
# probarlo: TRAILER_ESCONDIDO_MIN=0.5)
ESCONDIDO_MIN = _minutos_de("TRAILER_ESCONDIDO_MIN", 10)


def abrir_davinci_escondido(log=print):
    """(8-dic, la persona: «la opción más rápida») Con el material YA analizado y la ventana esperando «Empezar»,
    DaVinci se abre ya, ESCONDIDO (-nogui): el armado lo encuentra listo y no espera su arranque (20-28 s MEDIDO en
    BODA-19 con DaVinci cerrado). Nunca con DaVinci ya abierto ni con un armado en marcha; TRAILER_ADELANTAR_DAVINCI=0
    o TRAILER_DAVINCI_SIN_VENTANA=0 lo apagan. Devuelve la hora de su marca (para cerrarlo solo si sigue siendo ESE)
    o None. Va en un hilo, nunca en el de la ventana."""
    if os.environ.get("TRAILER_ADELANTAR_DAVINCI") == "0" or os.environ.get("TRAILER_DAVINCI_SIN_VENTANA", "1") == "0":
        return None
    try:
        import vigia_davinci
        if vigia_davinci.abierto() or rutas.armando_en_otro_proceso():
            return None
        _revisar_bibliotecas(log)                 # su biblioteca de proyectos apuntada ANTES de abrirlo
        if not rutas.abrir_resolve(True):
            return None
        log("DaVinci se abre escondido mientras esperas «Empezar»: al armar ya estará listo.")
        return rutas.davinci_sin_ventana_desde() or time.time()
    except Exception as ex:
        log("Aviso: no pude abrir DaVinci de fondo (%s)." % ex)
        return None


def cerrar_davinci_escondido(desde, log=print, esperar=True):
    """(8-dic) Cierra el DaVinci de abrir_davinci_escondido solo si sigue ESCONDIDO y es ESE (misma marca) y nadie arma:
    al terminar un armado DaVinci se reabre con ventana y la marca se va, así que uno a la vista nunca se cierra. Como
    davinci_con_ventana: guarda (nunca «Untitled Project») y su Quit, nunca a la fuerza. True si se cerró."""
    try:
        import vigia_davinci

        def sigue():
            return bool(desde) and not rutas.armando_en_otro_proceso() and davinci_sin_ventana_abierto() \
                and abs(rutas.davinci_sin_ventana_desde() - float(desde)) <= 1.0
        if not sigue():
            return False
        dvr = _dvr()
        r, t0 = dvr.scriptapp("Resolve"), time.time()
        while r is None and esperar and time.time() - t0 < 90:   # recién abierto aún no contesta (quedó de antes)
            time.sleep(2)
            if not sigue():
                return False
            r = dvr.scriptapp("Resolve")
        if r is None or not sigue():           # (otra vez: pudo empezar un armado mientras tanto)
            return False
        pm = r.GetProjectManager()
        p = pm.GetCurrentProject() if pm is not None else None
        if p is not None:
            if p.IsRenderingInProgress():
                return False
            if not _sin_titulo(p.GetName()):
                rutas.guardar_proyecto(pm)
        r.Quit()
        _CONEXION["r"] = None
        if not esperar:
            return True
        t0 = time.time()
        while vigia_davinci.abierto() and time.time() - t0 < 60:
            time.sleep(1)
        if vigia_davinci.abierto():
            return False
        log("DaVinci escondido cerrado: nadie armaba con él (se abre otra vez al pulsar Empezar).")
        return True
    except Exception as ex:
        log("Aviso: no pude cerrar el DaVinci escondido (%s)." % ex)
        return False


def cerrar_escondido_aparte(log=print, avance=None, desde=0.0, esperar=True):
    """(8-dic) cerrar_davinci_escondido en el proceso aparte (trabajo_aparte): las llamadas a DaVinci no sueltan el
    candado de Python y, desde un hilo de la ventana, la trababan (VISTO: 3 s al abrir el programa). desde=0: el que
    haya escondido (uno que quedó de antes)."""
    return cerrar_davinci_escondido(desde or rutas.davinci_sin_ventana_desde(), log, esperar)


# (25-dic) armado sin DaVinci: dejar el evento listo para editarlo en el DaVinci o el Premiere de este equipo (editores.py), en el
# proceso aparte: dibuja los textos (~25 s por video la primera vez) y la API de DaVinci Studio no suelta el candado de Python
def preparar_editor(log=print, avance=None, evento="", editor=""):
    import editores
    r = editores.preparar(evento, editor, log=log)
    return {"videos": len(r["videos"]), "carpeta": r["carpeta"]}


def editar_en(log=print, avance=None, evento="", editor=""):
    import editores
    return editores.abrir(evento, editor, log=log, lanza=False)


def _esperar_adelantado(log):
    """Si DaVinci se abrió de fondo (adelantar_resolve), espera a que conteste (hasta 90 s) antes de mirar sus
    cuadros: su portada al cargar no es un cuadro que bloquee. Si se cerró solo, sigue el camino de siempre."""
    t = _ADELANTO.get("t") or 0.0
    _ADELANTO["t"] = 0.0
    _MUDO.update({"t": 0.0, "atascado": False})
    marca = rutas.davinci_sin_ventana_desde()
    if marca and marca != _ADELANTO.get("visto"):
        # (8-dic) lo abrió la ventana ESCONDIDO mientras se esperaba «Empezar» (abrir_davinci_escondido): se espera a
        # que conteste como al de este proceso; sin esto, recién abierto y mudo, se lanzaba OTRO DaVinci. UNA vez por
        # DaVinci (VISTO en la prueba: en cada conexión del armado decía «contestó» y esperaba ASENTAR_S otra vez)
        _ADELANTO["visto"] = marca
        if not t and davinci_sin_ventana_abierto():
            t = marca
    if not t or time.time() - t > 600:
        return
    import vigia_davinci
    dvr, t0, dicho, vueltas = _dvr(), time.time(), 0, 0
    while time.time() - t0 < 90:
        if not vigia_davinci.abierto():
            return
        if vueltas and _organizador_mudo(t):
            _MUDO["atascado"] = True          # _conectar_resolve lo cierra y lo abre otra vez sin esperar 75 s más
            log("DaVinci lleva %.0f s abierto y parado en su Organizador de proyectos sin contestar." % (time.time() - t))
            return
        try:
            r = dvr.scriptapp("Resolve")
            if r is not None and r.GetProjectManager() is not None:
                log("DaVinci contestó (abierto de fondo hace %.0f s)." % (time.time() - t))
                if vueltas or time.time() - t < 60:
                    time.sleep(ASENTAR_S)    # recién abierto aún carga lo suyo (tarjeta, sus IA)
                return
        except Exception:
            pass
        vueltas += 1
        rutas.revisar_parada()
        if time.time() - t0 >= dicho + 15:
            dicho += 15
            log("Esperando a DaVinci… %d s (suele contestar en 15-40 s)" % (time.time() - t))
        time.sleep(1)


def _conectar_resolve(log, quedarse=False):
    # (8-dic, mejora 1) fuera de un armado nada trabaja con el DaVinci SIN ventana: la persona lo quiere ver
    if not rutas.DAVINCI_SIN_VENTANA["si"] and not quedarse and not rutas.armando_en_otro_proceso() and \
            davinci_sin_ventana_abierto():
        davinci_con_ventana(log, cargar=False)
    _esperar_adelantado(log)
    abiertos = _bloqueos(False)
    t0 = time.time()
    while abiertos and time.time() - t0 < 15:     # (18-nov) una ventana «Resolve» de paso (progreso) no es un cuadro:
        time.sleep(1.0)                            # se espera a que se vaya antes de rendirse
        abiertos = _bloqueos(False)
    if abiertos:
        raise RuntimeError("DaVinci tiene abierto: %s. Cierralo y vuelve a intentar."
                           % ", ".join("«%s»" % t for t in abiertos))
    _revisar_bibliotecas(log)
    dvr = _dvr()
    r = _conexion_viva()
    if r is None:
        r = dvr.scriptapp("Resolve")
    if r is None and any(" - " in t for t in _titulos_resolve(True)):
        # (1.8.2, MEDIDO el 20-nov) DaVinci YA abierto con un proyecto (ya cargo) y aun asi no contesta: antes se
        # esperaban 75 s mas. Dos intentos mas (~8 s) y se dice que hacer.
        for _ in range(2):
            rutas.revisar_parada()
            r = dvr.scriptapp("Resolve")
            if r is not None:
                break
        if r is None:
            raise RuntimeError("DaVinci está abierto pero no deja que el programa lo controle. Ciérralo y ábrelo otra "
                               "vez; si sigue igual, en DaVinci: Preferencias > Sistema > General > Scripting externo "
                               "= Local.")
    if r is None and rutas.abrir_resolve():
        log("Abriendo DaVinci Resolve...")

        import vigia_davinci

        def esperar(segundos, mudo=True):
            # (18-nov, medido) contesta a los 15-37 s; tras una caida se quedo 273 s sin contestar (la espera era de 40
            # VUELTAS y cada scriptapp sin respuesta tarda ~4 s) y al reabrirlo contesto en 15 s: se cuenta en segundos
            r, t0, sin_proceso, dicho = None, time.time(), 0, 0
            while time.time() - t0 < segundos:
                time.sleep(1)                # (23-nov) eran 3: cada scriptapp sin respuesta ya tarda ~4 s por su cuenta
                # (1.8.0, auditoria) «Cancelar» cortaba recien al terminar la espera (hasta 3-4 min) y la ventana decia
                # lo mismo todo el rato: ahora corta enseguida y cada 15 s dice cuanto lleva
                rutas.revisar_parada()
                if time.time() - t0 >= dicho + 15:
                    dicho += 15
                    log("Esperando a DaVinci… %d s (suele contestar en 15-40 s)" % dicho)
                r = dvr.scriptapp("Resolve")
                if r is not None and r.GetProjectManager() is not None:
                    log("DaVinci contestó en %.0f s." % (time.time() - t0))
                    # (2-dic, VISTO: tras reabrirlo el vigía, el armado siguió enseguida y DaVinci se cayó a los 40 s
                    # poniendo los 134 planos de la línea de 30 min) recién abierto, DaVinci aún carga lo suyo (la
                    # tarjeta, sus IA): unos segundos antes de pedirle trabajo pesado
                    time.sleep(ASENTAR_S)
                    break
                # (18-nov) se caia a los 10 s (Python de Fusion sin arrancar) y aqui se esperaban 2 + 3 min a ciegas:
                # sin proceso dos veces seguidas = se cerro solo; se abre otra vez enseguida (hasta 2 veces)
                if mudo and r is None and _organizador_mudo(t0):
                    break                    # parado en su Organizador sin contestar: no se esperan los 75 s
                sin_proceso = 0 if vigia_davinci.abierto() else sin_proceso + 1
                if sin_proceso >= 2:
                    if _relanzados["n"] >= 2:
                        log("DaVinci se cerró solo al abrir, tres veces: no sigo.")
                        break
                    _relanzados["n"] += 1
                    log("DaVinci se cerró solo al abrir (a los %.0f s): lo abro otra vez..." % (time.time() - t0))
                    rutas.abrir_resolve()
                    sin_proceso = 0
            return r
        _relanzados = {"n": 0}
        t_esp = time.time()
        atascado, _MUDO["atascado"] = _MUDO["atascado"], False
        if not atascado:                      # (5-dic) ya visto atascado al esperarlo abierto de fondo: directo a reabrir
            _MUDO["t"] = 0.0
            r = esperar(75)
        if r is None or r.GetProjectManager() is None:
            log("DaVinci no contestó%s; ventanas abiertas: %s" % (
                "" if atascado else " en %.0f s" % (time.time() - t_esp),
                ", ".join("«%s»" % t for t in _titulos_resolve(True)) or "ninguna"))
        if (r is None or r.GetProjectManager() is None) and os.name == "nt" and \
                not any(t.startswith("DaVinci Resolve") for t in _titulos_resolve(True)):
            # (17-nov, dos veces en un dia) DaVinci abrio pero se quedo sin contestar: colgado en la portada «Cargando
            # proyectos» o parado en el Organizador de proyectos. No hay ningun proyecto abierto (su ventana se llamaria
            # «DaVinci Resolve - ...»), asi que no se pierde nada: se cierra y se abre otra vez, una sola vez.
            log("DaVinci no contesta (portada u Organizador de proyectos): lo cierro y lo abro otra vez...")
            try:
                import subprocess
                subprocess.run(["taskkill", "/IM", "Resolve.exe", "/F"], capture_output=True, timeout=30,
                               creationflags=rutas.SIN_VENTANA)
                time.sleep(4)
                if rutas.abrir_resolve():
                    r = esperar(120, mudo=False)          # la segunda vez, con toda la paciencia
            except Exception as ex:
                log("  no se pudo reabrir DaVinci (%s)" % ex)
        time.sleep(5)                     # que termine de arrancar antes de pedirle el proyecto
    if r is None or r.GetProjectManager() is None:       # a veces scriptapp devuelve un objeto "hueco"
        raise RuntimeError("No pude conectar con DaVinci Resolve. Abrelo y revisa Preferencias > Sistema > "
                           "General > Scripting externo = Local.")
    pm = r.GetProjectManager()
    actual = pm.GetCurrentProject()
    nombres = [PROYECTO] + PROYECTOS_ANTERIORES + ([_PROYECTO_VIDEO["nombre"]] if _PROYECTO_VIDEO["nombre"] else [])
    if quedarse and leer_estado().get("proyecto_video"):
        nombres.append(leer_estado()["proyecto_video"])
    try:
        base_actual = (pm.GetCurrentDatabase() or {}).get("DbName")
    except Exception:
        base_actual = None
    bases = [d.get("DbName") for d in (pm.GetDatabaseList() or [])]
    # (18-nov) DaVinci abrio en la base «REDES SOCIALES», que TAMBIEN tiene un «EVENTOS CINEMA»: como el nombre
    # coincidia no se cambiaba de base, se armo todo ahi y al hacer los .drp por video DaVinci perdio esa base
    # («Driver not loaded») y se colgo. Ahora la base tiene que ser EVENTOS aunque el proyecto se llame igual.
    otra_base = BASE_DATOS in bases and base_actual not in (None, BASE_DATOS)
    if otra_base:
        log("DaVinci estaba en la base «%s»: paso a «%s»." % (base_actual, BASE_DATOS))
    # (1.9.39) un proyecto por evento: armando un evento, DaVinci trabaja en SU proyecto (hecho desde cero la primera
    # vez de cada armado); lo de segundo plano (quedarse) acepta tambien ese proyecto
    ev_nombre, _ev_carpeta = proyecto_evento()
    if ev_nombre:
        nombres.insert(0, ev_nombre)
    if ev_nombre and not quedarse:
        rehacer = bool(_PROYECTO_EVENTO["rehacer"])
        if actual is None or actual.GetName() != ev_nombre or rehacer or otra_base:
            log("Abriendo el proyecto %s..." % ev_nombre)
            if actual is not None and not _sin_titulo(actual.GetName()):
                rutas.guardar_proyecto(pm)
            if BASE_DATOS in bases and otra_base:
                pm.SetCurrentDatabase({"DbType": "Disk", "DbName": BASE_DATOS})
            if _abrir_proyecto_evento(pm, log) is None:
                raise RuntimeError("DaVinci no quiso abrir el proyecto de %s. Ciérralo, ábrelo otra vez y vuelve a "
                                   "intentar." % ev_nombre)
            time.sleep(2)
        actual = pm.GetCurrentProject()
        otra_base = False
    if actual is None or actual.GetName() not in nombres or otra_base:
        log("Abriendo el proyecto %s..." % PROYECTO)
        # Solo se guarda un proyecto con nombre de verdad. Guardar el "Untitled Project" que Resolve abre al
        # arrancar hace salir el cuadro "Crear proyecto" y la API se queda esperando para siempre.
        if actual is not None and not _sin_titulo(actual.GetName()):
            rutas.guardar_proyecto(pm)
        if BASE_DATOS in bases:
            if not pm.SetCurrentDatabase({"DbType": "Disk", "DbName": BASE_DATOS}):
                log("AVISO: DaVinci no quiso pasar a la base «%s» (sigue en «%s»)." % (
                    BASE_DATOS, (pm.GetCurrentDatabase() or {}).get("DbName")))
        cargado = None
        if _PROYECTO_VIDEO["nombre"] and _PROYECTO_VIDEO.get("carpeta"):
            # (19-nov) DaVinci se reinicio a mitad del render de un video: se vuelve a SU proyecto (en la carpeta
            # del evento), no a EVENTOS CINEMA (si no, se exportaba EVENTOS CINEMA entero como el .drp del video)
            pm.GotoRootFolder()
            pm.OpenFolder(_PROYECTO_VIDEO["carpeta"])
            cargado = pm.LoadProject(_PROYECTO_VIDEO["nombre"])
        pm.GotoRootFolder()
        if not cargado:
            cargado = any(pm.LoadProject(n) for n in nombres)
        if not cargado:
            # (20-nov, MEDIDO) DaVinci recien abierto seguia cargando su ultimo proyecto (el de un video, 11 s): el
            # LoadProject de EVENTOS CINEMA devolvio None aunque estaba en la raiz, y se intento instalar las plantillas
            # otra vez (falla: ese nombre ya existe). Si el proyecto esta ahi, se espera y se pide otra vez.
            hay = [n for n in nombres if n in (pm.GetProjectListInCurrentFolder() or [])]
            for vuelta in range(8 if hay else 0):
                log("DaVinci todavia esta cargando; pido el proyecto otra vez (%d)..." % (vuelta + 1))
                time.sleep(6)
                pm.GotoRootFolder()
                if any(pm.LoadProject(n) for n in hay):
                    cargado = True
                    break
            if hay and not cargado:
                raise RuntimeError("DaVinci no quiso abrir el proyecto %s. Cierralo, abrelo otra vez y vuelve a "
                                   "intentar." % hay[0])
        if not cargado:
            if not os.path.exists(rutas.PLANTILLAS_DRP):
                raise RuntimeError("No encontre el proyecto '%s' en DaVinci ni las plantillas en %s."
                                   % (PROYECTO, rutas.PLANTILLAS_DRP))
            log("Primera vez en esta computadora: instalando las plantillas en DaVinci...")
            if not (pm.ImportProject(rutas.PLANTILLAS_DRP, PROYECTO) and pm.LoadProject(PROYECTO)):
                raise RuntimeError("DaVinci no pudo importar las plantillas (%s)." % rutas.PLANTILLAS_DRP)
        time.sleep(2)
    abiertos = _bloqueos(True)
    if abiertos:
        raise RuntimeError("DaVinci sigue con %s abierto. Cierralo y vuelve a intentar."
                           % ", ".join("«%s»" % t for t in abiertos))
    if _CONEXION.get("r") is not r:
        # (23-nov, VISTO midiendo: DaVinci seguia en prioridad Normal) la prioridad alta se daba al empezar a armar,
        # cuando DaVinci aun no estaba abierto: se le da al conectar (y a lo que haya abierto mientras)
        try:
            import liberar
            liberar.prioridad(log)
        except Exception:
            pass
    _CONEXION["r"] = r
    return r


MUDADA_NIVELES = 3        # (2630) carpetas hacia adentro que se miran en cada disco
MUDADA_S = 15.0           # lo más que se busca
MUDADA_PARTE = 0.6        # parte de los archivos conocidos que tiene que haber en una carpeta para que sea la mudada
_MUDADAS = set()          # las carpetas ya buscadas en este proceso (la ventana mira el material a cada rato)


def _archivos_sabidos(raices):
    """(mejora 2630) {carpeta: {nombre en minúsculas: tamaño}} de lo que el último análisis tenía en esas carpetas o
    dentro de ellas (la clave de cada archivo analizado es «nombre|tamaño»)."""
    out = {}
    try:
        with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
            cache = json.load(f).get("cache") or {}
    except Exception:
        return out
    raices = [os.path.normcase(os.path.abspath(r)).rstrip(os.sep) + os.sep for r in raices]
    for k, v in cache.items():
        partes, ruta = str(k).split("|"), (v or {}).get("ruta")
        if len(partes) < 2 or not ruta or not partes[1].isdigit():
            continue
        d = os.path.dirname(os.path.abspath(ruta))
        if any((os.path.normcase(d) + os.sep).startswith(r) for r in raices):
            out.setdefault(d, {})[partes[0].lower()] = int(partes[1])
    return out


def _raices_de_busqueda():
    """(mejora 2630) Dónde pudo dejar la persona una carpeta: [(0 en la PC | 1 en la red, carpeta)]. Del disco del
    sistema, solo sus carpetas de siempre."""
    casa = os.path.expanduser("~")
    out = [(0, rutas._escritorio())] + [(0, os.path.join(casa, x)) for x in (
        "Downloads", "Videos", "Movies", "Documents", "Pictures")]
    if rutas.ES_WIN:
        import ctypes
        import string
        sistema = os.path.splitdrive(os.environ.get("SystemRoot") or "C:\\")[0].upper()
        for u in (x + ":" for x in string.ascii_uppercase):
            if u != sistema and os.path.isdir(u + "\\"):
                out.append((1 if ctypes.windll.kernel32.GetDriveTypeW(u + "\\") == 4 else 0, u + "\\"))
    elif os.path.isdir("/Volumes"):
        out += [(0, os.path.join("/Volumes", v)) for v in os.listdir("/Volumes")]
    return [(x, r) for x, r in out if r and os.path.isdir(r)]


def _por_sus_archivos(sabidos, plazo=MUDADA_S):
    """(mejora 2630; VISTO el 22-dic: la persona pasó los videos del XV 19-dic a otro disco y a una carpeta con OTRO
    nombre, y el programa preguntaba si se había desconectado la memoria USB) {carpeta que ya no está: la de hoy} por
    el nombre Y el tamaño de sus archivos (sabidos: _archivos_sabidos). Solo lista carpetas: MUDADA_NIVELES hacia
    adentro, lo de más afuera primero, los discos de la PC antes que los de red y `plazo` segundos como mucho."""
    import collections
    mejor, fin = {}, time.time() + plazo
    todos = {n for s in sabidos.values() for n in s}
    hay = lambda v, parte: mejor.get(v, (0,))[0] >= max(1, math.ceil(parte * len(sabidos[v])))
    raices = _raices_de_busqueda() if todos else []
    for red in (0, 1):
        if all(hay(v, MUDADA_PARTE) for v in sabidos):
            break
        cola, vistas = collections.deque((0, r) for x, r in raices if x == red), set()
        while cola and time.time() < fin and not all(hay(v, 0.9) for v in sabidos):
            nivel, d = cola.popleft()
            if os.path.normcase(d) in vistas:
                continue
            vistas.add(os.path.normcase(d))
            aqui = {}
            try:
                with os.scandir(d) as entradas:
                    for e in entradas:
                        n = e.name.lower()
                        if n in todos:
                            aqui[n] = e.stat().st_size
                        elif nivel < MUDADA_NIVELES and not n.startswith((".", "$")) and n not in (
                                "system volume information", "windows", "node_modules", "appdata") and e.is_dir(
                                follow_symlinks=False):
                            cola.append((nivel + 1, e.path))
            except OSError:
                continue
            for v, s in sabidos.items() if aqui else ():
                n = sum(1 for k, tam in s.items() if aqui.get(k) == tam)
                if n > mejor.get(v, (0,))[0] and os.path.normcase(d) != os.path.normcase(v):
                    mejor[v] = (n, d)
    return {v: mejor[v][1] for v in sabidos if v in mejor and hay(v, MUDADA_PARTE)}


def seguir_mudadas(log=print):
    """(mejora 2630) Una carpeta soltada que ya no está, o que se quedó sin sus archivos, se busca por ellos y el evento
    sigue desde su sitio nuevo: lo analizado vale igual (su clave es nombre y tamaño). Una vez por carpeta en cada
    apertura. Con el DISCO desconectado no se busca: eso lo sigue diciendo el armado. No mueve ni toca nada. Devuelve
    {carpeta de antes: carpeta de hoy}."""
    import mejoras
    if not mejoras.activa(2630):
        return {}

    def con_material(c):
        for _d, dirs, fs in os.walk(c):
            dirs[:] = [x for x in dirs if not x.startswith((".", "$"))]
            if any(tipo_de_archivo(os.path.join(_d, f)) for f in fs if not f.startswith((".", "~"))):
                return True
        return False
    faltan = []
    for c in leer_estado().get("carpetas") or []:
        if not isinstance(c, str) or os.path.normcase(c) in _MUDADAS or con_material(c):
            continue
        a = os.path.abspath(c)
        disco = "/".join(a.split("/")[:3]) if a.startswith("/Volumes/") else os.path.splitdrive(a)[0] + os.sep
        if os.path.isdir(disco):
            faltan.append(c)
    if not faltan:
        return {}
    _MUDADAS.update(os.path.normcase(c) for c in faltan)
    t0 = time.time()
    movidas = _por_sus_archivos(_archivos_sabidos(faltan))
    if not movidas:
        return {}
    hechas = {}
    with _CANDADO_ESTADO:
        est, nuevas = leer_estado(), []
        for c in est.get("carpetas") or []:
            sitios, base = [], os.path.abspath(c).rstrip("\\/") if isinstance(c, str) else ""
            for vieja, hoy in movidas.items() if c in faltan else ():
                if not (os.path.normcase(vieja) + os.sep).startswith(os.path.normcase(base) + os.sep):
                    continue
                cola = vieja[len(base):]             # «\\Videos» si se soltó la carpeta de arriba
                arriba = hoy[:len(hoy) - len(cola)] if cola and os.path.normcase(hoy).endswith(os.path.normcase(cola)) else ""
                sitios.append(arriba if len(arriba) > 3 else hoy)
            sitios = [x for i, x in enumerate(sitios) if x not in sitios[:i]]
            if sitios:
                hechas[c] = sitios[0]
                log("La carpeta del evento se movió: %s -> %s (encontrada por sus archivos en %.1f s)." % (
                    c, " y ".join(sitios), time.time() - t0))
            nuevas += [x for x in sitios or [c] if x not in nuevas]
        if hechas:
            est["carpetas"], est["_carpetas_t"] = nuevas, time.time()
            guardar_estado(est)
    return hechas


def carpetas_movidas(perdidas):
    """{carpeta que ya no esta: donde esta hoy}. (19-nov, XV 8-nov) La persona mueve el evento terminado
    (D:\\XV 8 NOV -> D:\\TERMIANDO\\XV 8 NOV) y su proyecto de DaVinci queda todo en rojo: se busca la misma ruta uno o
    dos niveles mas adentro en su disco, o en otro disco (C: no). Solo se listan carpetas, nunca se recorre el disco."""
    import string
    perdidas = [d for d in perdidas if d and not os.path.isdir(d)]
    if not perdidas:
        return {}
    niveles = {}

    def bajo(r):                                # r y sus carpetas a uno y dos niveles
        if r not in niveles:
            out = [r]
            try:
                hijos = [os.path.join(r, x) for x in os.listdir(r)
                         if not x.startswith(("$", ".")) and x != "System Volume Information"]
            except OSError:
                hijos = []
            for h in hijos:
                if os.path.isdir(h):
                    out.append(h)
                    try:
                        out += [os.path.join(h, y) for y in os.listdir(h) if os.path.isdir(os.path.join(h, y))]
                    except OSError:
                        pass
            niveles[r] = out
        return niveles[r]
    if os.name == "nt":
        discos = [l + ":\\" for l in string.ascii_uppercase if l != "C" and os.path.isdir(l + ":\\")]
    else:
        discos = [os.path.join("/Volumes", v) for v in (os.listdir("/Volumes") if os.path.isdir("/Volumes") else [])]
    out = {}
    for d in perdidas:
        unidad, resto = os.path.splitdrive(d)
        if unidad:
            raiz = unidad + "\\"
        elif d.startswith("/Volumes/") and d.count("/") > 3:
            raiz = "/".join(d.split("/")[:3])
            resto = d[len(raiz):]
        else:
            continue
        resto = resto.strip("\\/")
        if not resto:
            continue
        for r in [raiz] + [x for x in discos if os.path.normcase(x) != os.path.normcase(raiz)]:
            b = next((b for b in bajo(r) if os.path.isdir(os.path.join(b, resto))), None)
            if b:
                out[d] = os.path.join(b, resto)
                break
    # (2630) movida Y con otro nombre: por sus archivos, si son los del último análisis
    import mejoras
    if len(out) < len(perdidas) and mejoras.activa(2630):
        out.update(_por_sus_archivos(_archivos_sabidos([d for d in perdidas if d not in out])))
    return out


def _carpetas_al_dia(movidas, log=print):
    """Las carpetas soltadas del estado que se movieron quedan apuntando a su sitio nuevo (rutas.fuentes)."""
    est = leer_estado()
    cambio = False
    nuevas = []
    for c in est.get("carpetas") or []:
        if isinstance(c, str) and not os.path.isdir(c):
            for viejo, nuevo in movidas.items():
                if os.path.normcase(viejo + os.sep).startswith(os.path.normcase(c.rstrip("\\/") + os.sep)):
                    cola = viejo[len(c.rstrip("\\/")):]
                    if nuevo.endswith(cola):
                        log("La carpeta del evento se movió: %s -> %s" % (c, nuevo[:len(nuevo) - len(cola)] or nuevo))
                        c, cambio = nuevo[:len(nuevo) - len(cola)] or nuevo, True
                        break
        nuevas.append(c)
    if cambio:
        est["carpetas"] = nuevas
        est["_carpetas_t"] = time.time()
        guardar_estado(est)


def reenlazar(project, log=print):
    """Vuelve a enlazar los clips del media pool cuyo archivo ya no esta en esa ruta (carpetas movidas o
    proyecto abierto en otra computadora / Mac). Los busca por nombre en 1 MATERIAL y PROGRAMA/recursos."""
    import re
    mp = project.GetMediaPool()
    perdidos = []

    # (17-nov, XV 8-nov) El material de OTRO evento no se reenlaza por nombre: los archivos se llaman igual en todos
    # («VIDEO VERTICAL 029 (FIESTA).MOV»), y los clips de la boda del 7-nov (su carpeta ya no estaba) quedaron
    # enlazados a los videos del XV: lineas de la boda con imagenes del XV, clips con el largo cambiado (huecos en
    # negro) y DaVinci colgado invalidando la cache. Solo se reenlaza lo del evento de ahora y lo que no es de ningun
    # evento (plantillas, musica, efectos).
    evento = str(leer_estado().get("evento") or "").strip().upper()
    de_eventos = ("VIDEO", "FOTOS", "DRON", "EVENTOS", "SECUENCIAS")
    # (22-dic, mejora 2632; VISTO con el XV 19-dic, que la persona pasó a otro disco) el proyecto de UN video no lleva la
    # carpeta del evento (editable._carpetas_del_pool la salta): su «02 IGLESIA» parecía otro evento, no se buscaba nada
    # y el video terminado se abría todo en rojo. Si es de otro evento que el de ahora, sus tomas se buscan solo por su
    # carpeta movida, nunca por el nombre en el material de ahora
    raiz, suyo, por_carpeta_solo = mp.GetRootFolder(), True, set()
    es_top = lambda n: re.sub(r"^\d+\s+", "", n or "").upper() in de_eventos
    segundos = [s.GetName() or "" for f in raiz.GetSubFolderList() or [] if es_top(f.GetName())
                for s in f.GetSubFolderList() or []]
    de_un_video = bool(evento and segundos) and all(re.match(r"\d\d ", x) for x in segundos)
    if de_un_video:
        import mejoras
        de_un_video = mejoras.activa(2632)
        suyo = any((project.GetTimelineByIndex(i).GetName() or "").upper().startswith(evento + " - ")
                   for i in range(1, int(project.GetTimelineCount() or 0) + 1))

    def recorrer(f, camino=()):
        de_evento = len(camino) >= 2 and es_top(camino[0]) and bool(evento)
        ajeno = de_evento and not de_un_video and camino[1].strip().upper() != evento
        if not ajeno:
            for c in f.GetClipList() or []:
                r = c.GetClipProperty("File Path") or ""
                if r and not os.path.exists(r):
                    perdidos.append((c, re.split(r"[\\/]", r)[-1]))
                    if de_evento and not suyo:
                        por_carpeta_solo.add(id(c))
        for s in f.GetSubFolderList() or []:
            recorrer(s, camino + (s.GetName() or "",))
    recorrer(raiz)
    if not perdidos:
        return 0
    n, total, t0 = 0, len(perdidos), time.time()
    # (1.5.7) archivos que se renombraron en su carpeta despues de importarlos: su nombre de hoy, por la lista de nombres
    renombres = nombres_de_hoy()
    quedan = []
    for c, nombre in perdidos:
        hoy = renombres.get(os.path.normcase(os.path.abspath(c.GetClipProperty("File Path") or "")))
        if hoy and os.path.exists(hoy):
            try:
                if c.ReplaceClip(hoy):
                    n += 1
                    continue
            except Exception:
                pass
        quedan.append((c, nombre))
    perdidos = quedan
    movidas = carpetas_movidas({os.path.dirname(c.GetClipProperty("File Path") or "") for c, _ in perdidos})
    if movidas:                                 # (19-nov) el evento se movio de carpeta: cada clip en su sitio nuevo
        quedan, por_carpeta = [], {}
        for c, nombre in perdidos:
            vieja = c.GetClipProperty("File Path") or ""
            nueva = movidas.get(os.path.dirname(vieja))
            # (23-nov) movido Y renombrado despues de importarlo: en la carpeta nueva esta con su nombre de hoy
            hoy = os.path.basename(renombres.get(os.path.normcase(os.path.abspath(vieja))) or "")
            if nueva and os.path.exists(os.path.join(nueva, nombre)):
                por_carpeta.setdefault(nueva, []).append((c, nombre))
            elif nueva and hoy and os.path.exists(os.path.join(nueva, hoy)):
                por_carpeta.setdefault(nueva, []).append((c, hoy))
            else:
                quedan.append((c, nombre))
        for d, grupo in por_carpeta.items():
            n += _reenlazar_lote(mp, grupo, d)
        perdidos = quedan
        _carpetas_al_dia(movidas, log)
    hay = {}
    for raiz in [rutas.MATERIAL, rutas.RECURSOS, rutas.AUDIO] + rutas.fuentes():
        for d, _, fs in os.walk(raiz):
            for x in fs:
                hay.setdefault(x.lower(), d)
    por_carpeta = {}
    try:                                        # (27-dic, 3120) una toma firme cuyo archivo ya no está: se hace otra vez en su sitio; si no
        import tomas_firmes                     # se puede, va su toma original (PROBADO: en el mismo instante, salvo las que van en cámara lenta)
        firmes = {nombre for _c, nombre in perdidos if " - FIRME " in nombre}
        vuelven = set(tomas_firmes.rehacer(sorted(firmes), log)) if firmes else set()
        if vuelven:
            n += _reenlazar_lote(mp, [x for x in perdidos if x[1] in vuelven], tomas_firmes.carpeta_archivos())
            perdidos = [x for x in perdidos if x[1] not in vuelven]
        quedan = []
        for c, nombre in perdidos:
            suya = tomas_firmes.original_de(nombre, None if id(c) in por_carpeta_solo else hay) if " - FIRME " in nombre else None
            if suya and c.ReplaceClip(suya):
                n += 1
                continue
            quedan.append((c, nombre))
        perdidos = quedan
    except Exception as ex:
        log("Aviso: las tomas firmes que faltan no volvieron a su original (%s)" % ex)
    for c, nombre in perdidos:
        if nombre.lower() in hay and id(c) not in por_carpeta_solo:
            por_carpeta.setdefault(hay[nombre.lower()], []).append((c, nombre))
    for d, grupo in por_carpeta.items():
        n += _reenlazar_lote(mp, grupo, d)
    log("Archivos reenlazados en DaVinci: %d en %.0f s%s" % (
        n, time.time() - t0, (" (faltan %d que no estan en las carpetas)" % (total - n)) if n < total else ""))
    return n


def _reenlazar_lote(mp, grupo, carpeta):
    """(23-nov, VISTO en el registro del 22-nov: 908 clips reenlazados uno por uno = 117 s, 0,13-0,28 s cada
    ReplaceClip; por lote, 230 en 5 s) Toda la carpeta de un golpe con RelinkClips (busca cada clip por su nombre) y
    solo lo que DaVinci no haya enlazado ahi (o cambio de nombre), uno por uno. Devuelve cuantos quedaron enlazados."""
    try:
        mp.RelinkClips([c for c, _ in grupo], carpeta)
    except Exception:
        pass
    n = 0
    for c, nombre in grupo:
        destino = os.path.join(carpeta, nombre)
        try:
            ahora = c.GetClipProperty("File Path") or ""
            if ahora and os.path.normcase(os.path.abspath(ahora)) == os.path.normcase(os.path.abspath(destino)):
                n += 1                                   # ya quedo con el lote (0,1 ms mirarlo)
                continue
            n += bool(c.ReplaceClip(destino))
        except Exception:
            pass
    return n


def instalar_fuentes(log=print):
    """Instala para el usuario (sin administrador) las fuentes de los titulos que falten:
    Windows: %LOCALAPPDATA%\\Microsoft\\Windows\\Fonts + registro HKCU. Mac: ~/Library/Fonts."""
    import shutil
    origen = {}                                  # nombre -> carpeta (las del programa y la con licencia guardada aparte)
    for d in rutas.carpetas_fuentes():
        for f in os.listdir(d):
            if f.lower().endswith((".ttf", ".otf")) and f not in rutas.EN_LUGAR_DE:      # (25-dic) LEMON MILK no se reparte
                origen.setdefault(f, d)
    if not origen:
        return 0
    archivos = sorted(origen)
    n = 0
    if rutas.ES_MAC:
        destino = os.path.expanduser("~/Library/Fonts")
        os.makedirs(destino, exist_ok=True)
        for f in archivos:
            if not os.path.exists(os.path.join(destino, f)):
                shutil.copy2(os.path.join(origen[f], f), os.path.join(destino, f))
                n += 1
    elif rutas.ES_WIN:
        import winreg
        sistema = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
        usuario = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")
        # (24-dic) con casa, la fuente vive en ella y Windows solo guarda dónde está (el registro admite cualquier carpeta)
        destino = os.path.join(rutas.DATOS, "fuentes_windows") if rutas.CASA else usuario
        os.makedirs(destino, exist_ok=True)
        clave = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts")
        try:
            puestas = {str(winreg.EnumValue(clave, i)[1]).lower() for i in range(winreg.QueryInfoKey(clave)[1])}
            for f in archivos:
                en = os.path.join(destino, f)
                # (24-dic) estar en la carpeta no basta: con casa, Windows la busca donde diga el registro (tras cambiar de casa, o
                # de letra el disco, el archivo está y Windows no la ve)
                if os.path.exists(os.path.join(sistema, f)) or os.path.exists(os.path.join(usuario, f)) or \
                        (os.path.exists(en) and (not rutas.CASA or en.lower() in puestas)):
                    continue
                if not os.path.exists(en):
                    shutil.copy2(os.path.join(origen[f], f), en)
                nombre = os.path.splitext(f)[0].replace("-", " ")
                winreg.SetValueEx(clave, "%s (%s)" % (nombre, "OpenType" if f.lower().endswith(".otf") else "TrueType"),
                                  0, winreg.REG_SZ, os.path.join(destino, f))
                n += 1
        finally:
            winreg.CloseKey(clave)
        if n:
            try:
                import ctypes
                ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 0x0002, 1000, None)   # WM_FONTCHANGE
            except Exception:
                pass
    if n:
        log("Instale %d fuentes de los titulos. Si DaVinci estaba abierto, cierralo y vuelve a pulsar Play." % n)
    return n


def davinci_sin_ventana_abierto():
    """(8-dic, mejora 1) ¿Está abierto el DaVinci que el programa abrió SIN ventana (rutas.abrir_resolve con -nogui)?"""
    try:
        import vigia_davinci
        return rutas.davinci_sin_ventana_marcado() and vigia_davinci.abierto()
    except Exception:
        return False


_DIRECTO = set()                                 # (mejora 2635) los DaVinci (su PID) que ya renderizan ellos mismos


def render_directo(r, log=None):
    """(22-dic, mejora 2635) DaVinci 21 renderiza en OTRO proceso (`Resolve.exe -bgr`) para que se pueda seguir editando:
    tarda 10-30 s en arrancar, vuelve a cargar el proyecto (3 GB de RAM y más de 1 GB de tarjeta) y avanza más lento. Con
    el DaVinci ESCONDIDO del armado nadie edita: se le pide que renderice él mismo, solo en esa sesión (al terminar se
    cierra y se abre a la vista, con lo suyo de siempre). MEDIDO en los tres videos del XV 19-dic: 22 + 11 + 54 s directo
    contra 53 + 17 + 84 s del armado de ese día en segundo plano; tarjeta libre como mínimo 0,9 -> 2,4 GB. True si
    renderiza directo. Así el porcentaje solo cambia cada ~10 s (la API contesta siempre y «Cancelar» lo para en 0,7 s) y
    su ventana se queda callada a ratos, hasta 6 s: el vigía le tiene paciencia (vigia_davinci.paciencia)."""
    try:
        import mejoras
        if not mejoras.activa(2635) or not davinci_sin_ventana_abierto():
            return False                         # a la vista: la persona puede querer seguir editando mientras tanto
        import vigia_davinci
        pids = set(vigia_davinci._pids() or [])
        if pids & _DIRECTO:
            return True
        quitar = getattr(r, "DisableBackgroundTasksForCurrentResolveSession", None)      # existe desde DaVinci 21
        if not callable(quitar):
            return False
        quitar()
        _DIRECTO.clear()
        _DIRECTO.update(pids)
        if log:
            log("DaVinci renderiza él mismo (escondido no hace falta su segundo proceso): empieza al momento.")
        return True
    except Exception:
        return False


def davinci_con_ventana(log, cargar=True):
    """(8-dic, mejora 1) El DaVinci sin ventana del armado se guarda, se cierra (con su Quit, nunca a la fuerza) y se
    abre con ventana; cargar=True deja abierto el mismo proyecto y la misma línea en Edición (como siempre al terminar).
    False si no hacía falta o no se pudo (DaVinci sigue como estaba). Nunca guarda «Untitled Project»."""
    import vigia_davinci
    if not davinci_sin_ventana_abierto():
        return False
    dvr = _dvr()
    r = _conexion_viva() or dvr.scriptapp("Resolve")
    proyecto = carpeta = linea = None
    if r is not None:
        try:
            pm = r.GetProjectManager()
            p = pm.GetCurrentProject()
            if p is not None and not _sin_titulo(p.GetName()):
                proyecto = p.GetName()
                tl = p.GetCurrentTimeline()
                linea = tl.GetName() if tl else None
                try:
                    carpeta = pm.GetCurrentFolder() or None
                except Exception:
                    carpeta = None
                rutas.guardar_proyecto(pm)
        except Exception as ex:
            log("Aviso: no pude guardar el proyecto antes de abrir DaVinci con ventana (%s)." % ex)
        try:
            r.Quit()
        except Exception:
            pass
    _CONEXION["r"] = None
    t0 = time.time()
    while vigia_davinci.abierto() and time.time() - t0 < 90:
        time.sleep(1)
    if vigia_davinci.abierto():
        log("Aviso: DaVinci (sin ventana) no se cerró en 90 s; queda abierto así. «Editar en DaVinci» lo vuelve a "
            "intentar.")
        return False
    log("DaVinci se abre con su ventana%s..." % (" en «%s»" % linea if linea else ""))
    if not rutas.abrir_resolve(False):
        return False
    _ADELANTO["t"] = time.time()              # _esperar_adelantado / esta espera: aún carga
    if not (cargar and proyecto):
        return True
    t0, r = time.time(), None
    while time.time() - t0 < 120:
        time.sleep(1)
        try:
            r = dvr.scriptapp("Resolve")
            if r is not None and r.GetProjectManager() is not None:
                break
        except Exception:
            r = None
    if r is None:
        log("Aviso: DaVinci se abrió con ventana pero aún no contesta: abre el proyecto «%s» desde él." % proyecto)
        return True
    _ADELANTO["t"] = 0.0
    time.sleep(ASENTAR_S)
    try:
        pm = r.GetProjectManager()
        p = cargar_proyecto(pm, proyecto, carpeta)
        if p is not None and linea:
            for i in range(1, p.GetTimelineCount() + 1):
                t = p.GetTimelineByIndex(i)
                if t and t.GetName() == linea:
                    p.SetCurrentTimeline(t)
                    break
        r.OpenPage("edit")
        _CONEXION["r"] = r
        log("DaVinci a la vista con «%s»%s." % (proyecto, " · %s" % linea if linea else ""))
    except Exception as ex:
        log("Aviso: DaVinci abrió con ventana pero no cargó «%s» (%s)." % (proyecto, ex))
    return True


def cargar_perfiles():
    """{clave: perfil} de perfiles_evento.json (boda, xv, bautizo, graduacion, cumpleanos)."""
    try:
        with open(rutas.perfiles(), encoding="utf-8") as f:
            import otro                              # (24-dic) el tipo «Otro», también con unos perfiles editados de antes
            return dict({otro.TIPO: otro.perfil(otro.TIPO)},
                        **{k: v for k, v in json.load(f).items() if not k.startswith("_")})
    except Exception:
        return {"xv": {"nombre": "XV años", "momentos": {"MAQUILLAJE": "Maquillaje", "IGLESIA": "Iglesia",
                                                        "FIESTA": "Fiesta"}}}


def estado_ruido_davinci():
    """El ajuste de ruido de DaVinci guardado: {"hay", "fecha", "clip", "linea", "herramientas", "de_ruido"}."""
    import ruido
    return ruido.estado_davinci()


def capturar_ruido_davinci(log):
    """Guarda el grado del clip que DaVinci tiene bajo el cursor: ahi dejo la persona el ruido a su gusto (pagina
    Color). Al armar se aplica a todas las tomas. Devuelve lo mismo que estado_ruido_davinci()."""
    import ruido
    with CANDADO:
        if not resolve_abierto():
            raise RuntimeError("Abre DaVinci Resolve en el clip donde dejaste el ruido a tu gusto.")
        r = conectar_resolve(log, quedarse=True)     # (19-nov) el clip que la persona ajusto, en el proyecto donde esta
        p = r.GetProjectManager().GetCurrentProject()
        if p is not None and p.IsRenderingInProgress():
            raise RuntimeError("Hay un render en curso: guarda el ajuste cuando termine.")
        return ruido.capturar_de_resolve(r, log)


def quitar_ruido_davinci():
    import ruido
    ruido.quitar_davinci()
    return ruido.estado_davinci()


LEEME_EDITABLE = """PLANTILLAS DE LOS VIDEOS - %(evento)s

Cada archivo de esta carpeta es la plantilla de DaVinci de UN video, con el mismo nombre que el video
(VIDEO FINAL 1 MIN.drp es la de VIDEO FINAL 1 MIN.mov), tal como la armo el programa (cortes, color, textos,
musica, efectos de sonido y voz). Sirve para corregir lo que no te guste.
Doble clic en el .drp (o en DaVinci: Archivo > Importar proyecto): se abre un proyecto con SOLO esa linea de
tiempo y sus clips, ya con proxies (reproduce fluido) y la cache de render automatica.
Los videos estan al lado, en la carpeta VIDEO TERMINADO.

LO MAS RAPIDO: en el programa, boton "Editar en DaVinci" y elige el video.
  DaVinci cierra lo que tenga abierto y abre SOLO el proyecto de ese video, con su unica linea en Edicion.
  Cambia lo que quieras y pulsa "Renderizar lo editado" en el programa: saca el video de nuevo, con el
  audio a -14 LUFS, SIN volver a armarlo (tus cambios se conservan).
  Sale con la duracion de siempre (1, 3, 15 o 30 min). Si lo alargas o quieres otro tramo, pon marcas de
  entrada y salida (teclas I y O) en la linea: se renderiza lo que quede entre ellas.
  Ojo: el boton grande de play vuelve a armar desde cero y reemplaza lo que hayas cambiado a mano.

TAMBIEN EN DAVINCI: en el Administrador de proyectos, carpeta %(evento)s, hay un proyecto por video
  («%(evento)s - VIDEO FINAL 1 MIN»...), el mismo que el .drp de aqui.

EN OTRA COMPUTADORA: importa el .drp. Necesita el mismo material y los recursos del programa; si salen
  sin conexion, clic derecho > Volver a enlazar.
"""


def _etiqueta(nombre_linea):
    """«XV 2026-11-08 - VERTICAL 1min» o «... - VIDEO FINAL VERTICAL 1 MIN» (1.5.7) -> «VERTICAL 1min»."""
    return rutas.etiqueta_de(nombre_linea)


def lineas_del_evento(project, evento):
    """Las lineas armadas de un evento que siguen en DaVinci, en el orden 1, 3, 15, 30 min (primero las horizontales
    y luego las verticales). Solo las que arma el programa: una copia hecha a mano («... copia») no entra."""
    orden = {v: k for k, v in enumerate(VERSIONES)}
    orden.update({"%s %s" % (ETIQUETA_VERTICAL, v): k + len(VERSIONES) for k, v in enumerate(VERSIONES)})
    res = []
    for i in range(1, project.GetTimelineCount() + 1):
        t = project.GetTimelineByIndex(i)
        n = t.GetName() or ""
        if evento and n.startswith(evento + " - ") and _etiqueta(n) in orden:
            res.append((orden[_etiqueta(n)], t))
        elif evento and n.startswith(evento + " - ") and rutas.es_plantilla(n):   # las de plantilla, al final
            res.append((100 + len(res), t))
    return [t for _, t in sorted(res, key=lambda x: x[0])]


def leeme_editable(evento):
    """El LEEME de la carpeta de plantillas del evento (EVENTO TERMINADO - <EVENTO>/PLANTILLAS DE LOS VIDEOS), si ya existe."""
    try:
        carpeta = rutas.plantillas_evento(evento)
        leeme = os.path.join(carpeta, "LEEME.txt")
        if os.path.isdir(carpeta):                       # (1.5.7) siempre el texto de hoy (.drp por video)
            with open(leeme, "w", encoding="utf-8") as f:
                f.write(LEEME_EDITABLE % {"evento": evento})
    except OSError:
        pass


def guardar_editable(resolve, tl, evento, log=None):
    """Deja la linea de ese video junto a el: EVENTO TERMINADO - <EVENTO>/PLANTILLAS DE LOS VIDEOS/VIDEO FINAL 1 MIN.drt,
    con un LEEME de como usarla. Devuelve la ruta o None."""
    try:
        carpeta = rutas.plantillas_evento(evento)
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, rutas.nombre_video(tl.GetName()) + ".drt")
        if not tl.Export(ruta, resolve.EXPORT_DRT):
            return None
        leeme_editable(evento)
        return ruta
    except Exception as ex:
        if log:
            log("Aviso: no se pudo guardar la plantilla editable de %s (%s)" % (tl.GetName(), ex))
        return None


def dejar_editable(resolve, project, evento, etiquetas=None):
    """Al terminar, DaVinci queda en la pagina Edicion con la linea del evento abierta (la mas corta de las que se
    acaban de hacer): lista para retocar. Devuelve su nombre o None."""
    try:
        lineas = lineas_del_evento(project, evento)
        if etiquetas:
            lineas = [t for t in lineas if _etiqueta(t.GetName()) in etiquetas] or lineas
        if not lineas or project.IsRenderingInProgress():
            return None
        project.SetCurrentTimeline(lineas[0])
        resolve.OpenPage("edit")
        return lineas[0].GetName()
    except Exception:
        return None


VISTA_VERTICAL, VISTA_HORIZONTAL = "TRAILER VERTICAL", "TRAILER HORIZONTAL"


def vista_davinci(resolve, tl, log=print):
    """(26-nov, la persona: «si son plantillas verticales activar la vista en vertical, así se ve mejor para cuando
    haya que retocar algo en la plantilla editable») Al abrir el proyecto de un video para retocarlo, DaVinci queda con
    la vista que le va: la línea 9:16 con la disposición vertical (visor alto) y la 16:9 con la de siempre. La API no
    tiene un interruptor de «vista vertical»: solo carga disposiciones GUARDADAS (Resolve.LoadLayoutPreset). La vertical
    («TRAILER VERTICAL») se guardó de la vista vertical de la persona y viaja con el programa (recursos/davinci/
    TRAILER VERTICAL.preset: se importa si falta); la de siempre («TRAILER HORIZONTAL») se guarda sola, de como esté
    DaVinci, la primera vez que se va a cambiar a la vertical. Nunca rompe nada: si algo falla, DaVinci queda igual."""
    try:
        if tl is None:
            return False
        vertical = int(tl.GetSetting("timelineResolutionHeight") or 0) > int(tl.GetSetting("timelineResolutionWidth") or 0)
        hay = resolve.GetLayoutPresetList() or []
        _VISTA["puesta"] = leer_estado().get("vista_davinci")    # se recuerda entre una apertura del programa y otra
        if vertical:
            if VISTA_VERTICAL not in hay:
                archivo = os.path.join(rutas.RECURSOS, "davinci", VISTA_VERTICAL + ".preset")
                if not (os.path.exists(archivo) and resolve.ImportLayoutPreset(archivo, VISTA_VERTICAL)):
                    return False
            if _VISTA.get("puesta") != VISTA_VERTICAL and VISTA_HORIZONTAL not in hay:
                resolve.SaveLayoutPreset(VISTA_HORIZONTAL)       # como está ahora = la de siempre, para volver
            ok = bool(resolve.LoadLayoutPreset(VISTA_VERTICAL))
        else:
            if VISTA_HORIZONTAL not in hay or _VISTA.get("puesta") != VISTA_VERTICAL:
                return False                                     # nunca se cambió a vertical: ya está en la de siempre
            ok = bool(resolve.LoadLayoutPreset(VISTA_HORIZONTAL))
        if ok:
            _VISTA["puesta"] = VISTA_VERTICAL if vertical else VISTA_HORIZONTAL
            est_v = leer_estado()
            est_v["vista_davinci"] = _VISTA["puesta"]
            guardar_estado(est_v)
            log("DaVinci con la vista %s." % ("vertical (9:16)" if vertical else "de siempre"))
        return ok
    except Exception:
        return False


_VISTA = {}


def traer_davinci_al_frente():
    """La ventana de DaVinci, delante (cuando la persona pide «Editar en DaVinci»)."""
    try:
        if rutas.ES_MAC:
            rutas.abrir_resolve()
            return
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        hallada = []

        def ver(h, _):
            if u.IsWindowVisible(h):
                t = ctypes.create_unicode_buffer(200)
                u.GetWindowTextW(h, t, 200)
                if t.value.startswith("DaVinci Resolve"):
                    hallada.append(h)
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(ver), 0)
        if hallada:
            if u.IsIconic(hallada[0]):
                u.ShowWindow(hallada[0], 9)            # SW_RESTORE
            u.SetForegroundWindow(hallada[0])
    except Exception:
        pass


def abrir_editable(log, evento=None):
    """«Editar en DaVinci»: abre DaVinci (si hace falta) en la pagina Edicion con la linea del evento. Devuelve el
    nombre de la linea."""
    with CANDADO:
        evento = evento or leer_estado().get("evento")
        if not evento:
            raise RuntimeError("Todavía no hay ningún evento armado: pulsa ▶ primero.")
        resolve = conectar_resolve(log)
        project = resolve.GetProjectManager().GetCurrentProject()
        if project.IsRenderingInProgress():
            raise RuntimeError("DaVinci está renderizando: espera a que termine.")
        nombre = dejar_editable(resolve, project, evento)
        if not nombre:
            raise RuntimeError("No encuentro las líneas de %s en DaVinci: pulsa ▶ para armarlo." % evento)
    traer_davinci_al_frente()
    return nombre


def encolar_render(project, tl, evento):
    """Pone en la cola de render la linea TAL COMO ESTA ahora, quitando antes su trabajo anterior. Tramo: el que la
    persona haya marcado con entrada y salida (I / O) en la linea; sin marcas (lo normal: tras un render DaVinci no
    las conserva), la duracion de siempre de esa version (1, 3, 15 o 30 min) o hasta donde llegue la linea si la
    acorto. Las verticales salen del tamano de la linea. Devuelve True/False."""
    nombre = tl.GetName()
    salida = rutas.videos_terminados(evento)
    os.makedirs(salida, exist_ok=True)
    for job in project.GetRenderJobList() or []:
        if job.get("TimelineName") == nombre:
            project.DeleteRenderJob(job.get("JobId"))
    project.SetCurrentTimeline(tl)
    time.sleep(0.5)
    ajustes = {"SelectAllFrames": True, "TargetDir": salida, "CustomName": rutas.nombre_entrega(nombre)}
    try:
        marcas = (tl.GetMarkInOut() or {}).get("video") or {}
        ini, fin = tl.GetStartFrame(), tl.GetEndFrame() - 1
        if marcas.get("out") is not None and marcas["out"] > (marcas.get("in") or 0):
            marcas = dict(marcas, **{"in": marcas.get("in") or 0})     # (2-dic) solo la salida: la entrada, el inicio
            # (2-dic, PROBADO en DaVinci 21.2.1: Timeline.GetMarkInOut da los cuadros desde el INICIO de la línea —in 0—
            # y el render los pide de la línea —desde 90000, como armar_ref—: se sumaba nada y salía otro tramo)
            base = ini if int(marcas["out"]) < ini else 0
            ajustes.update({"SelectAllFrames": False, "MarkIn": base + int(marcas["in"]),
                            "MarkOut": base + int(marcas["out"])})
        else:
            seg = SEGUNDOS.get(_etiqueta(nombre).split(" ")[-1])
            if seg:
                fps = int(round(float(tl.GetSetting("timelineFrameRate") or 24)))
                ajustes.update({"SelectAllFrames": False, "MarkIn": ini, "MarkOut": min(fin, ini + seg * fps - 1)})
    except Exception:
        pass
    try:
        w, h = int(tl.GetSetting("timelineResolutionWidth")), int(tl.GetSetting("timelineResolutionHeight"))
    except Exception:
        w, h = 1920, 1080
    if h > w:
        ajustes.update({"FormatWidth": w, "FormatHeight": h})
    try:                                         # (1.9.28) el preajuste de entrega (entrega/preajuste.py)
        import preajuste
        r = _conexion_viva() or _dvr().scriptapp("Resolve")
        k4 = w > h and preajuste.en_4k() and preajuste.linea_en_4k(tl)      # (3151) lo editado, igual que lo armado
        preajuste.poner(r, project, k4 or bool(leer_estado().get("entrega_4k")))
    except Exception:
        pass
    project.SetRenderSettings(ajustes)
    ok = bool(project.AddRenderJob())
    if h > w:                                    # la pagina Entrega vuelve al tamano horizontal de siempre
        project.SetRenderSettings({"FormatWidth": h, "FormatHeight": w})
    return ok


# (19-nov, la persona: «no me des tantas líneas de tiempo abiertas porque estresa... si yo abro una plantilla, tienes
# que cerrarme DaVinci y abrirme solo la plantilla con la que estoy trabajando para editar ese mismo video») Cada video
# tiene su PROPIO proyecto en DaVinci (carpeta <evento>, «<evento> - VIDEO FINAL 1 MIN», solo esa linea y sus clips: el
# mismo del .drp). «Editar en DaVinci» abre ese y nada mas; «Renderizar lo editado» saca el video desde ahi.
_PROYECTO_VIDEO = {"nombre": None}        # mientras se trabaja en el proyecto de un video, conectar_resolve lo acepta


def eventos_con_plantillas():
    """(19-nov, la persona: «debe de tirarme las plantillas que ya hay») [(evento, [videos])] de TODOS los eventos con
    plantillas (.drp en EVENTO TERMINADO - <evento>/PLANTILLAS DE LOS VIDEOS), aunque el de ahora no este terminado:
    primero el evento actual y luego los demas, del mas nuevo al mas viejo."""
    salida = []
    vistos = set()
    actual = leer_estado().get("evento")
    carpetas = []
    try:
        import permisos                               # (25-dic) el Escritorio de una Mac no se lee hasta que haga falta
        for f in (os.listdir(rutas.SALIDA) if permisos.salida_vista() else ()):
            p = os.path.join(rutas.SALIDA, f)
            if f.startswith(rutas.PREFIJO_TERMINADO) and os.path.isdir(os.path.join(p, rutas.PLANTILLAS_EVENTO)):
                carpetas.append((os.path.getmtime(p), f[len(rutas.PREFIJO_TERMINADO):]))
    except OSError:
        pass
    carpetas += rutas.eventos_plantillas_dentro()     # (7-dic) las de hoy van por dentro del programa
    eventos = ([actual] if actual else []) + [e for _, e in sorted(carpetas, reverse=True)]
    for ev in eventos:
        clave = rutas.limpiar_nombre(ev).upper()
        if clave in vistos:
            continue
        vistos.add(clave)
        try:
            vids = videos_editables(ev)
        except Exception:
            vids = []
        if vids:
            salida.append((ev, vids))
    return salida


def videos_editables(evento):
    """Los videos del evento con su proyecto editable (.drp en PLANTILLAS DE LOS VIDEOS), en orden: horizontales por
    duracion, verticales y luego las plantillas."""
    import re
    carpeta = rutas.plantillas_evento(evento) if evento else ""
    por_video = {}
    try:
        # (19-nov) el mismo video con el nombre de antes («VIDEO FINAL 1 MIN») y el de hoy («... HORIZONTAL 1 MIN»):
        # queda solo el .drp mas nuevo (si no, el popup ponia dos «1 min» y uno era viejo)
        for f in os.listdir(carpeta):
            if f.lower().endswith(".drp") and not f.lower().endswith((" (nuevo).drp", ".nuevo.drp")):   # temporales
                n = os.path.splitext(f)[0]
                # (19-nov) solo los tráileres «VIDEO FINAL ...» se juntan por nombre viejo/nuevo; las plantillas
                # («PLANTILLA 1 VERTICAL - 2026-11-08») llevan « - » adentro y salian todas como una sola
                clave = rutas.nombre_video("%s - %s" % (evento, n)) if n.upper().startswith("VIDEO FINAL") else n
                t = os.path.getmtime(os.path.join(carpeta, f))
                if clave not in por_video or t > por_video[clave][0]:
                    por_video[clave] = (t, n)
    except OSError:
        pass
    nombres = [n for _, n in por_video.values()]
    est = leer_estado()                # (19-nov) + las lineas armadas del evento que aun no tienen .drp (se hace al abrir)
    if evento and est.get("evento") == evento:
        for t in est.get("timelines") or []:
            if t.startswith(evento + " - ") and rutas.nombre_video(t) not in por_video:
                por_video[rutas.nombre_video(t)] = (0, rutas.nombre_video(t))
                nombres.append(rutas.nombre_video(t))

    def orden(n):
        m = re.search(r"(\d+)", n)
        k = int(m.group(1)) if m else 0
        return (2 if n.upper().startswith("PLANTILLA") or rutas.es_video_plantilla(n) else 1 if "VERTICAL" in n.upper() else 0, k, n)
    return sorted(nombres, key=orden)


def videos_que_se_pisan(evento, salen):
    """(28-dic, la persona: «si armé una plantilla y luego quiero armar otra, no me gusta que salga esto») De los videos que va a sacar «Empezar»
    (salen: sus etiquetas), los que ese evento YA tiene armados: solo el proyecto de esos se hace otra vez (preparar_edicion, `solo`) y ahí se perdería
    lo retocado a mano. El del dron se arma solo con cualquier plantilla: cuenta si se abrió para editarlo."""
    import re

    def corta(n):
        n = rutas.etiqueta_de(re.sub(r" - \d{4}-\d{2}-\d{2}$", "", str(n).strip())).upper()
        return re.sub(r" (HORIZONTAL|VERTICAL)$", "", n)
    van, est = {corta(x) for x in salen or []}, leer_estado()
    abiertos = est.get("editando") or [] if est.get("editando_evento") in (None, evento) else []
    return [v for v in videos_editables(evento) if corta(v) in van and (corta(v) != "VIDEO DRON" or v in abiertos)]


def _exportar_drp(pm, nombre, drp):
    """Exporta el proyecto encima de su .drp sin dejarlo a medias: primero a un temporal y luego lo cambia.
    (19-nov) DaVinci agrega «.drp» si el nombre no termina asi: «x.drp.nuevo» quedaba «x.drp.nuevo.drp» y el .drp
    nunca se actualizaba. Devuelve True/False."""
    tmp = os.path.splitext(drp)[0] + " (nuevo).drp"
    try:
        if os.path.exists(tmp):
            os.remove(tmp)
        if pm.ExportProject(nombre, tmp, True) and os.path.exists(tmp):
            rutas.reemplazar(tmp, drp)
            return True
    except OSError:
        pass
    return False


def _proyecto_de_video(pm, evento, video):
    """Nombre del proyecto del video en la carpeta del evento (el ultimo, si quedo uno con la hora detras)."""
    nombre = "%s - %s" % (rutas.limpiar_nombre(evento), video)
    lista = pm.GetProjectListInCurrentFolder() or []
    # (19-nov) el de la hora detras se hizo PORQUE el de siempre no se pudo borrar: ese es el nuevo
    otros = sorted(n for n in lista if n.startswith(nombre + " ("))
    return otros[-1] if otros else nombre


def abrir_proyecto_video(resolve, evento, video, log=print, marcar=True):
    """Guarda y cierra lo que haya abierto en DaVinci y abre SOLO el proyecto de ese video (si no esta en la base, se
    importa su .drp), con su linea en Edicion. marcar: queda apuntado para «Renderizar lo editado».
    Devuelve (proyecto, linea)."""
    pm = resolve.GetProjectManager()
    actual = pm.GetCurrentProject()
    if actual is not None and actual.IsRenderingInProgress():
        raise RuntimeError("DaVinci está renderizando: espera a que termine.")
    carpeta = rutas.limpiar_nombre(evento)
    if actual is not None and not _sin_titulo(actual.GetName()):
        rutas.guardar_proyecto(pm)
    pm.GotoRootFolder()
    if carpeta not in (pm.GetFolderListInCurrentFolder() or []):
        pm.CreateFolder(carpeta)
    pm.OpenFolder(carpeta)
    nombre = _proyecto_de_video(pm, evento, video)
    p = actual if actual is not None and actual.GetName() == nombre else pm.LoadProject(nombre)
    vacio = p is not None and not p.GetTimelineCount()
    if vacio:                                # (19-nov, XV 8-nov) quedo a medias (DaVinci colgado): sin linea, se rehace
        log("El proyecto de %s quedó sin su línea: lo vuelvo a hacer." % video)
        p = None
    if p is None:
        drp = os.path.join(rutas.plantillas_evento(evento), video + ".drp")
        if vacio or not os.path.exists(drp):  # (19-nov) se hace ahora desde la linea de EVENTOS CINEMA
            # (1.9.39) las lineas estan en el proyecto del evento (o, si se armo antes, en EVENTOS CINEMA)
            todo = proyecto_con_lineas(resolve, evento, log)
            if not todo:
                raise RuntimeError("No encuentro la línea de «%s» en DaVinci: pulsa ▶ para armarlo." % video)
            import editable
            linea = next((t.GetName() for t in lineas_del_evento(todo, evento)
                          if rutas.nombre_video(t.GetName()) == video), None)
            log("Haciendo el proyecto propio de %s..." % video)
            if not linea or not editable.proyecto_por_video(resolve, evento, [linea], log):
                raise RuntimeError("No encuentro la línea de «%s» en DaVinci: pulsa ▶ para armarlo." % video)
            pm.GotoRootFolder()
            pm.OpenFolder(carpeta)
            nombre = _proyecto_de_video(pm, evento, video)
        else:
            log("Importando el proyecto de %s en DaVinci..." % video)
            if not pm.ImportProject(drp, nombre):
                raise RuntimeError("DaVinci no pudo abrir el proyecto de «%s»." % video)
        p = pm.LoadProject(nombre)
        if p is None:
            raise RuntimeError("DaVinci no pudo abrir el proyecto de «%s»." % video)
    _PROYECTO_VIDEO.update({"nombre": p.GetName(), "carpeta": carpeta})
    try:                                        # (2-dic) sin caché de render inteligente ni automática
        import editable
        editable.sin_cache_render(p, log)
    except Exception:
        pass
    try:                                        # (19-nov) material movido o renombrado: que no se abra en rojo
        cambio = reenlazar(p, log)
        try:                                    # (19-nov) y sus proxies, desde Videos/PROXIES TRAILER AUTOMATICO
            import editable
            cambio = editable.enlazar_proxies(p, log) or cambio
        except Exception as ex:
            log("Aviso: no se pudieron enlazar los proxies de %s (%s)" % (video, ex))
        if cambio:
            rutas.guardar_proyecto(pm)
            drp = os.path.join(rutas.plantillas_evento(evento), video + ".drp")
            if os.path.exists(drp):
                _exportar_drp(pm, p.GetName(), drp)
    except Exception as ex:
        log("Aviso: no se pudieron volver a enlazar los archivos de %s (%s)" % (video, ex))
    lineas = [p.GetTimelineByIndex(i) for i in range(1, p.GetTimelineCount() + 1)]
    tl = next((t for t in lineas if rutas.nombre_video(t.GetName()) == video), lineas[0] if lineas else None)
    if tl is not None:
        if not (tl.GetName() or "").startswith(evento + " - "):   # (19-nov) los hechos antes del arreglo: «00»
            tl.SetName("%s - %s" % (evento, video))           # sin el nombre, el render no la encuentra
        p.SetCurrentTimeline(tl)
    resolve.OpenPage("edit")
    vista_davinci(resolve, tl, log)
    est = leer_estado()
    marcas = (est.get("marcas_ia") or {}).pop(tl.GetName(), None) if tl is not None else None
    if marcas:                                # (19-nov) los rojos «REVISAR (IA)» llegaron despues de hacer el proyecto
        try:
            import revision_ia
            n = revision_ia.marcar(tl, marcas[1], marcas[0])
            rutas.guardar_proyecto(pm)
            drp = os.path.join(rutas.plantillas_evento(evento), video + ".drp")
            if os.path.exists(drp):
                _exportar_drp(pm, p.GetName(), drp)    # el .drp tambien los lleva
            log("%s: %d marcadores rojos «REVISAR (IA)»." % (video, n))
        except Exception as ex:
            log("Aviso: no se pudieron poner los marcadores de IA en %s (%s)" % (video, ex))
    est["proyecto_video"] = p.GetName()       # lo de segundo plano no la saca de aqui (conectar_resolve quedarse)
    if marcar:
        previos = est.get("editando") or [] if est.get("editando_evento") == evento else []
        est["editando"] = [v for v in previos if v != video] + [video]
        est["editando_evento"] = evento
    guardar_estado(est)
    return p, tl


def abrir_al_terminar(evento, log=print, solo=None):
    """(19-nov) Al entregar, DaVinci NO queda en EVENTOS CINEMA con las lineas de todos los eventos: queda en el
    proyecto propio del primer video (el mas corto), con su unica linea en Edicion. Nunca rompe la entrega.
    (1.9.41, VISTO el 1-dic: se armo solo «HORIZONTAL 3» y DaVinci quedo en el «VIDEO FINAL HORIZONTAL 3 MIN» del 27-nov,
    con los nodos viejos: la persona creyo que no se habia quitado el ruido) solo = las lineas de ESTE armado."""
    videos = videos_editables(evento)
    if solo:
        de_ahora = {rutas.nombre_video(t) for t in solo}
        videos = [v for v in videos if v in de_ahora] or []
    if not videos or not os.path.exists(os.path.join(rutas.plantillas_evento(evento), videos[0] + ".drp")):
        return None                           # sin su .drp (fallo hacerlo): no se rehace aqui, se queda como esta
    try:
        with CANDADO:
            abrir_proyecto_video(conectar_resolve(log, quedarse=True), evento, videos[0], log)
        log("DaVinci quedó en el proyecto de %s (solo esa línea)." % videos[0])
        return videos[0]
    except Exception as ex:
        log("Aviso: no pude dejar abierto el proyecto de %s (%s)" % (videos[0], ex))
        return None
    finally:
        _PROYECTO_VIDEO["nombre"] = None      # el proximo ▶ vuelve a EVENTOS CINEMA


def abrir_video_editable(log, video, evento=None):
    """«Editar en DaVinci» con un video elegido: solo su proyecto, nada mas abierto. Devuelve el nombre del video."""
    with CANDADO:
        evento = evento or leer_estado().get("evento")
        if not evento:
            raise RuntimeError("Todavía no hay ningún evento armado: pulsa ▶ primero.")
        try:
            abrir_proyecto_video(conectar_resolve(log, quedarse=True), evento, video, log)
        finally:
            _PROYECTO_VIDEO["nombre"] = None  # si no, el proximo ▶ armaria dentro del proyecto del video
    traer_davinci_al_frente()
    return video


def _calidad_editado(project, lineas, log):
    """(5-dic) «Renderizar lo editado» sale con lo que Ajustes diga HOY de Optical Flow y Super Scale (calidad.py)."""
    try:
        import calidad
        if lineas:
            calidad.poner(project, lineas, log)
    except Exception as ex:
        log("Aviso: no se pudo poner la calidad de DaVinci (%s)" % ex)


def renderizar_videos_editados(log, evento, videos, paso=lambda pct, texto: None):
    """Saca cada video desde SU proyecto (lo retocado ahi) a VIDEO TERMINADO, lo termina como siempre (audio a -14
    LUFS, revision, MP4 las plantillas) y actualiza su .drp. Devuelve [(linea, ok, ruta)]."""
    import renderizar
    hechos = []
    try:
        for k, video in enumerate(videos):
            rutas.revisar_parada()
            with CANDADO:
                resolve = conectar_resolve(log, quedarse=True)
                p, tl = abrir_proyecto_video(resolve, evento, video, log)
                _calidad_editado(p, [tl] if tl is not None else [], log)
                if tl is None or not encolar_render(p, tl, evento):
                    log("AVISO: %s no se pudo poner en la cola de render." % video)
                    continue
                etiqueta = _etiqueta(tl.GetName())
                rutas.guardar_proyecto(resolve.GetProjectManager())
            base = 45 + int(50.0 * k / max(1, len(videos)))
            res = renderizar.renderizar(log, evento, lambda pct, texto: paso(base + int(pct * 0.5 / len(videos)), texto),
                                        [etiqueta])
            res = plantillas_a_mp4(res, log)
            hechos += res
            renderizar.poner_revision_ia(log)    # (19-nov) los rojos de ESTE video, en su linea (antes se pisaban)
            quitar_mov_sobrantes(log)            # (9-dic) ya nadie lee el .mov: queda solo el MP4
            with CANDADO:
                resolve = conectar_resolve(log)
                pm = resolve.GetProjectManager()
                drp = os.path.join(rutas.plantillas_evento(evento), video + ".drp")
                if pm.GetCurrentProject().GetName() != _PROYECTO_VIDEO["nombre"]:   # nunca EVENTOS CINEMA entero
                    log("Aviso: DaVinci no quedó en el proyecto de %s: su .drp no se actualiza." % video)
                    continue
                rutas.guardar_proyecto(pm)
                if _exportar_drp(pm, pm.GetCurrentProject().GetName(), drp):
                    log("Proyecto editable de %s actualizado." % video)
    finally:
        _PROYECTO_VIDEO["nombre"] = None
    return hechos


@_con_turno("render de lo editado")
def renderizar_editado(log, avance=None, evento=None, videos=None):
    """«Renderizar lo editado»: saca de nuevo los videos del evento con las lineas TAL COMO ESTAN en DaVinci (lo que
    la persona haya retocado a mano), SIN volver a armar; masteriza el audio y actualiza la plantilla editable.
    videos: (19-nov) los que la persona eligio en la ventana, cada uno desde su proyecto (None = los apuntados).
    Devuelve lo mismo que armar_todo."""
    import licencia                         # (1.9.19) sin licencia activa en esta computadora no se renderiza
    licencia.exigir()

    def paso(pct, texto):
        if avance:
            avance(pct, texto)
    with SinDormir():
        paso(5, "Abriendo DaVinci Resolve")
        log("== Conectando con DaVinci Resolve ==")
        with CANDADO:
            evento = evento or leer_estado().get("evento")
            if not evento:
                raise RuntimeError("Todavía no hay ningún evento armado: pulsa ▶ primero.")
            resolve = conectar_resolve(log, quedarse=True)     # (19-nov) sin cargar EVENTOS CINEMA para nada
            project = resolve.GetProjectManager().GetCurrentProject()
            if project.IsRenderingInProgress():
                raise RuntimeError("DaVinci ya está renderizando: espera a que termine.")
            est = leer_estado()
            hay = videos_editables(evento)
            if videos is not None:
                editando = [v for v in videos if v in hay]
            else:
                editando = [v for v in est.get("editando") or [] if v in hay
                            and est.get("editando_evento") in (None, evento)]
            lineas = []
            if not editando:
                if not lineas_del_evento(project, evento):
                    project = proyecto_con_lineas(resolve, evento, log) or project
                lineas = lineas_del_evento(project, evento)
            if not lineas and not editando:
                raise RuntimeError("No encuentro las líneas de %s en DaVinci: pulsa ▶ para armarlo." % evento)
        if editando:                         # (19-nov) cada video desde su propio proyecto, el que la persona retoco
            libre, necesita = espacio_para_render([_etiqueta("%s - %s" % (evento, v)).split(" ")[-1] for v in editando])
            if libre < necesita:
                raise RuntimeError("No hay espacio para renderizar: quedan %.1f GB libres y hacen falta unos %.1f GB."
                                   % (libre, necesita))
            log("== Renderizando lo editado en su proyecto: %s ==" % ", ".join(editando))
            paso(45, "Renderizando")
            videos = renderizar_videos_editados(log, evento, editando, paso)
            videos = rutas.ordenar_videos(evento, videos, log)     # (mejora 2506) cada uno en su carpeta
            paso(100, "Listo")
            marcar_terminado(evento, videos)
            return {"evento": evento, "videos": videos, "carpeta": rutas.carpeta_terminado(evento), "avisos": [],
                    "editado": True}
        with CANDADO:
            resolve = conectar_resolve(log)
            project = resolve.GetProjectManager().GetCurrentProject()
            libre, necesita = espacio_para_render([_etiqueta(t.GetName()).split(" ")[-1] for t in lineas])
            if libre < necesita:
                raise RuntimeError("No hay espacio para renderizar: quedan %.1f GB libres y hacen falta unos %.1f GB."
                                   % (libre, necesita))
            log("== Renderizando lo editado (sin volver a armar) ==")
            _calidad_editado(project, lineas, log)
            etiquetas = []
            for tl in lineas:
                if encolar_render(project, tl, evento):
                    etiquetas.append(_etiqueta(tl.GetName()))
                    guardar_editable(resolve, tl, evento, log)
                else:
                    log("AVISO: %s no se pudo poner en la cola de render." % tl.GetName())
            if "untitled" not in (project.GetName() or "").lower():      # guardar «Untitled Project» cuelga la API
                rutas.guardar_proyecto(resolve.GetProjectManager())
        if not etiquetas:
            raise RuntimeError("DaVinci no aceptó ningún trabajo de render.")
        rutas.revisar_parada()               # (1.6.0) «Cancelar»
        paso(45, "Renderizando")
        import renderizar
        videos = renderizar.renderizar(log, evento, lambda pct, texto: paso(45 + int(pct * 0.5), texto), etiquetas)
        paso(100, "Listo")
        marcar_terminado(evento, videos)
        preparar_edicion(evento, log)
        renderizar.poner_revision_ia(log)             # (18-nov) la IA reviso mientras se hacian las plantillas
        videos = rutas.ordenar_videos(evento, videos, log)     # (mejora 2506) cada uno en su carpeta
        abrir_al_terminar(evento, log)
        return {"evento": evento, "videos": videos, "carpeta": rutas.carpeta_terminado(evento), "avisos": [],
                "editado": True}


def estimar_partes(n_videos, gb, versiones=None, verticales=None, render=True, nuevos=None, plantillas=0,
                   aprendido=True, est=None, salen=None):
    """(1.5.7, la persona: «que me diga en cuánto tiempo va a estar listo») Cuanto tarda cada paso de la fila de la
    pantalla de trabajo (analizar, ia, armar, render, master, revisar), aproximado, medido en la boda del 7-nov (73
    videos, 29 GB, las 4 versiones y el vertical de 1 min: analisis 7 min, IA 5, armado 9, render 25, masterizado y
    revision 6, proxies y plantillas 6): ~60 min. nuevos = videos sin analizar todavia. (23-nov) Por paso: la ventana
    (interfaz/progreso.py) pesa cada paso por su tiempo y calcula lo que falta con el que corre.
    plantillas = cuantas plantillas de referencia se arman. aprendido: corrige cada paso con lo que de verdad tardaron
    los ultimos trabajos en ESTA computadora (factores_tiempo); False = la cuenta sola (la que se guarda para aprender).
    salen = {etiqueta: segundos} de TODOS los videos que van a salir, con las plantillas y el del dron (25-dic, mejora 3073; VISTO: dos
    armados seguidos que sacaron lo mismo, el tráiler y el dron, 79 y 84 s de render, se calculaban a 96 y a 240: contaba un
    vertical que no salía y no contaba la plantilla ni el dron)."""
    versiones = list(VERSIONES) if versiones is None else list(versiones)
    verticales = ["1min"] if verticales is None else list(verticales)
    salen = dict(salen) if salen and _mejora_de(3073) else None
    if salen is not None:
        plantillas = len(salen) - len(versiones) - len(verticales)
    nuevos = n_videos if nuevos is None else nuevos
    parte_nueva = nuevos / float(max(1, n_videos))
    p = {"analizar": 30.0 + nuevos * 3.0 + gb * 8.0 * parte_nueva}        # analisis (lo ya medido no se repite)
    # la IA local mira cada toma (18-nov, XV 8-nov: 129 tomas en 258 s) y la revisa cuadro por cuadro, uno cada 3 s
    # (18-nov, XV 8-nov, 45 GB: 14 min con 4 preguntas a la vez y sin lo ya descartado; antes 29)
    p["ia"] = nuevos * 2.5 + gb * 20.0 * parte_nueva
    # (18-nov) medido con el estabilizador en la GPU: 1 min + 15 min = 186 s la primera vez (antes 328)
    # (23-nov, MEDIDO: boda de JUTIAPA, 57 videos de GoPro 5,3K, DaVinci ya abierto) el primer video que se arma carga
    # con el media pool y la escucha de DaVinci (ARMADO_PRIMERO). 1 + 3 min = 265 s (185 + 74); 15 + 30 min = 425 s
    # (231 + 167). Con estas cuentas: 277 y 422
    armado = {"1min": 80, "3min": 75, "15min": 130, "30min": 170, "pelicula": 150, "45min": 230}
    p["armar"] = (ARMADO_PRIMERO if versiones or verticales else 0) + sum(armado.get(v, 60) for v in versiones) \
        + 35 * len(verticales) + n_videos * 0.3 + 26 * max(0, int(plantillas or 0))
    try:                                         # (26-dic, mejora 3113) la primera vez hay que limpiar las voces: 5 min en el de 15
        import voz_limpia
        p["armar"] += voz_limpia.segundos(salen, est)
    except Exception:
        pass
    try:                                         # (27-dic, mejora 3120) y la primera vez, dejar firmes las tomas
        import tomas_firmes
        p["armar"] += tomas_firmes.segundos(salen, est)
    except Exception:
        pass
    p["render"] = p["master"] = p["revisar"] = 0.0
    if render:
        dur = sum(SEGUNDOS.get(v, 60) for v in versiones) + sum(SEGUNDOS.get(v, 60) for v in verticales)
        n = len(versiones) + len(verticales)
        dur_v = sum(SEGUNDOS.get(v, 60) for v in verticales)
        proxies = n_videos * 1.5 + gb * 8.0 * parte_nueva
        if salen is not None:
            n, dur = len(salen), float(sum(salen.values()))
            dur_v = sum(s for e, s in salen.items() if not re.search(r"^\d+min$|HORIZONTAL$|DRON", str(e), re.I))
            if not rutas.proxies_activos():      # (VISTO: 205 s de proxies en un equipo que los tiene apagados)
                proxies = 0.0
        p["render"] = (dur * RENDER_POR_S + n * RENDER_POR_VIDEO) * _factor_calidad(est, dur_v / dur if dur else 0.0)
        # (2-dic) «Masterizar» lleva tambien lo de despues del render: revision con IA, proxies y plantillas de DaVinci
        # (.drp): 216 s con 2 videos y 57 tomas. «Revisar» es la revision ANTES del render: ~10 s por linea (MEDIDO)
        p["master"] = n * 10 + dur * 0.05 + n * 45 + proxies
        p["revisar"] = 5.0 + n * 10.0
    if aprendido:                                # lo que de verdad tardaron los ultimos trabajos en esta computadora
        f = factores_tiempo(parecido=p)
        if "ia" not in f and _perfil() == "normal" and _mejora_de(2820):
            # (23-dic, mejora 2820) sin trabajos anteriores: la cuenta es de noviembre, antes de que la IA grande mirara cada
            # toma de principio a fin, la cámara lenta y el juez (MEDIDO: 4 y 10 veces más en la boda y el XV de diciembre)
            f["ia"] = 4.0
        p = {k: v * f.get(k, 1.0) for k, v in p.items()}
    return p


ARMADO_PRIMERO = 105          # s: abrir el proyecto, ordenar el media pool y la escucha de DaVinci (una vez por trabajo)
RENDER_POR_S = 0.6            # s de render y master por segundo de video (23-nov, 5,3K HEVC con reduccion de ruido:
#                               15 + 30 min = 45 min de video en 1.752 s; el de 15 se quedo 4,6 min en 98-99 %)
RENDER_POR_VIDEO = 60         # s fijos por video (la intro en Fusion y arrancar la cola). 1 + 3 min tardaron 543 s con
#                               42 proxies haciendose a la vez: eso lo corrige lo aprendido (factores_tiempo)


def segundos_en_total(partes):
    """(25-dic, mejora 3073) Lo que tarda todo el trabajo: cada paso (estimar_partes) y la IA por sus tramos, que en un evento ya
    analizado también corre un poco. Es lo mismo que dice la página al empezar: la sala de espera decía 20 min y la página, 41."""
    if not partes:
        return 0.0
    if not _mejora_de(3073):
        return sum(partes.values())
    return sum(v for k, v in partes.items() if k != "ia") + sum(tramos_analisis(partes).values())


DURACION_PLANTILLA = 180       # s que dura, mas o menos, el video de una plantilla (no lleva la duracion en su nombre)
DURACION_DRON = 22             # s del VIDEO DRON (video_dron: de 15 a 30)


def duracion_version(etiqueta):
    """(2-dic) Segundos que dura el video de una version: «3min» / «VERTICAL 1min» por su nombre; una plantilla, lo de
    su referencia si se sabe (DURACION_PLANTILLA si no)."""
    m = re.search(r"(\d+)\s*min$", str(etiqueta), re.I)
    if m:
        return int(m.group(1)) * 60
    return DURACION_DRON if "DRON" in str(etiqueta).upper() else DURACION_PLANTILLA


def _factor_calidad(est=None, parte_vertical=0.0):
    """(5-dic) Optical Flow y Super Scale x2 (Ajustes) alargan el render: lo estimado lo cuenta (calidad.factor_render).
    El Super Scale solo trabaja donde la toma sale agrandada: lo 9:16 (parte_vertical) y la entrega en 4K."""
    try:
        import calidad
        return calidad.factor_render(est, parte_vertical)
    except Exception:
        return 1.0


def estimar_render(etiquetas, aprendido=True):
    """(2-dic, la persona: «baja los tiempos»; VISTO: «Renderizar lo editado» de 3 videos se estimaba con las versiones
    marcadas en la ventana, no con los videos que salian) {render, master} de ESOS videos, por lo que dura cada uno,
    corregido con lo que de verdad tardo esta computadora (factores_tiempo)."""
    etiquetas = list(etiquetas or [])
    dur = sum(duracion_version(e) for e in etiquetas)
    n = len(etiquetas)
    dur_v = sum(duracion_version(e) for e in etiquetas if str(e).upper().startswith("VERTICAL"))
    p = {"render": (dur * RENDER_POR_S + n * RENDER_POR_VIDEO) * _factor_calidad(None, dur_v / dur if dur else 0.0),
         "master": n * 55 + dur * 0.05}
    if aprendido:
        f = factores_tiempo(parecido=p if _mejora_de(3073) else None)
        p = {k: v * f.get(k, 1.0) for k, v in p.items()}
    return p


# ---------------------------------------------------------------- (23-nov) el tiempo REAL de esta computadora
# La persona (23-nov): «que dé el tiempo real de cuánto va a tardar». VISTO ese dia (boda de JUTIAPA, GoPro 5,3K): el
# estimado decia 7 min y fueron 17 (armado 97 s -> 265; render 160 s -> 543). Las cuentas de estimar_partes salen de
# OTRAS bodas y otra camara: cada trabajo que termina bien deja lo que se estimo y lo que tardo de verdad cada paso
# (tiempos.json, junto al estado; las ultimas TIEMPOS_MAX) y el siguiente estimado se corrige con la mediana de
# real/estimado de cada paso. Asi sigue a la computadora, a la camara y a lo que la persona suele armar.
TIEMPOS_MAX = 30              # (25-dic, eran 10: rearmando un evento varias veces se olvidaba lo que tarda uno nuevo)
FACTOR_TIEMPO = (0.4, 6.0)    # lo aprendido no corrige mas alla de esto (una corrida rara no descompone el estimado)
CUENTA_TIEMPOS = 2            # (mejora 3073) cómo se calculó lo estimado de un trabajo: 2 = por los videos que de verdad salen
PESO_OTRA_CUENTA = 0.15       # lo que pesan los trabajos calculados como antes: valen solo hasta que haya de los nuevos


def _archivo_tiempos():
    return os.path.join(os.path.dirname(ESTADO), "tiempos.json")


def leer_tiempos():
    try:
        with open(_archivo_tiempos(), encoding="utf-8") as f:
            j = json.load(f)
        return j if isinstance(j, list) else []
    except Exception:
        return []


def guardar_tiempos(estimado, real):
    """Un trabajo que termino bien: estimado = {paso: s} SIN corregir (estimar_partes(..., aprendido=False)); real =
    {paso: s} lo que tardo de verdad (progreso.Progreso.tiempos). Nunca falla."""
    try:
        e = {k: round(float(v), 1) for k, v in (estimado or {}).items() if v}
        r = {k: round(float(v), 1) for k, v in (real or {}).items() if v}
        if not e or not r:
            return False
        antes = leer_tiempos()
        cuenta = CUENTA_TIEMPOS if _mejora_de(3073) else 1
        _etapas_lentas(e, r, [t for t in antes if (t.get("cuenta") or 1) == cuenta])      # (solo contra los contados igual)
        lista = antes + [{"cuando": time.strftime("%Y-%m-%d %H:%M"), "estimado": e, "real": r,
                          "perfil": _perfil(), "cuenta": cuenta}]
        am._guardar_json(_archivo_tiempos(), lista[-TIEMPOS_MAX:])
        _historial_tiempos(lista[-1])
        return True
    except Exception:
        return False


HISTORIAL_TIEMPOS_MAX = 300


def _historial_tiempos(corrida):
    """(8-dic noche, mejora 96) Cada corrida que termina bien queda también en tiempos_historial.json con la versión
    del programa y el equipo (procesador, tarjeta, memoria): así se ve si una VERSIÓN se volvió lenta, y no solo los
    últimos 10 trabajos que usa el estimado. `herramientas/avance.py historial` lo enseña. Nunca falla."""
    try:
        ruta = os.path.join(os.path.dirname(ESTADO), "tiempos_historial.json")
        try:
            with open(ruta, encoding="utf-8") as f:
                hist = json.load(f)
        except Exception:
            hist = []
        d = dict(corrida)
        try:
            with open(os.path.join(rutas.CONFIG_PROG, "version.txt"), encoding="utf-8") as f:
                d["version"] = f.read().strip()
        except Exception:
            pass
        try:
            import equipo
            e = equipo.datos() or {}
            d["equipo"] = {k: e.get(k) for k in ("cpu", "gpus", "ram", "sistema") if e.get(k)}
        except Exception:
            pass
        try:
            import mejoras
            if mejoras.apagadas():
                d["mejoras_cambiadas"] = mejoras.apagadas()
        except Exception:
            pass
        am._guardar_json(ruta, (hist if isinstance(hist, list) else [])[-(HISTORIAL_TIEMPOS_MAX - 1):] + [d])
    except Exception:
        pass


def _ocupaba_la_tarjeta():
    """(mejora 94) Quién más usaba la tarjeta al empezar el último render (lo anota renderizar._solo_render), si fue
    hace menos de 12 h; '' si nadie."""
    try:
        ruta = os.path.join(os.path.dirname(rutas.REGISTRO), "ocupaba_tarjeta.json")
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        return str(d.get("quien") or "") if time.time() - float(d.get("t") or 0) < 12 * 3600 else ""
    except Exception:
        return ""


ETAPA_LENTA = 1.3          # (5-dic, mejora 50) una etapa que tarda 30 % más que su costumbre queda en el registro
ETAPA_LENTA_MIN_S = 60.0   # y solo si pasó del minuto (lo corto varía mucho y no dice nada)


def _etapas_lentas(estimado, real, anteriores):
    """(5-dic) Compara cada etapa de este trabajo con la mediana de los anteriores del mismo perfil (factores_tiempo) y
    anota en el registro las que fueron ETAPA_LENTA veces más lentas: así un arreglo que frena algo se ve en el
    siguiente armado y no semanas después. Devuelve [(etapa, real, de costumbre)]."""
    try:
        if len(anteriores) < 3:
            return []
        parecidos = _mejora_parecidos()
        f = factores_tiempo(anteriores, cerca=estimado if parecidos else None)
        lentas = []
        for k, rs in real.items():
            es = estimado.get(k)
            if not es or k not in f or rs < ETAPA_LENTA_MIN_S:
                continue
            costumbre = es * f[k]
            if rs > ETAPA_LENTA * costumbre:
                lentas.append((k, rs, costumbre))
        if lentas:
            import registro
            # (mejora 94) la causa probable, no solo el dato. (mejora 2103) lo que usaba la tarjeta AL EMPEZAR EL RENDER
            # solo explica el render y lo de después: un armado lento no se le achaca (15-dic: «armar» lo culpaba)
            quien = _ocupaba_la_tarjeta() if not parecidos or any(k in ("render", "master") for k, _, _ in lentas) \
                else ""
            causa = ("al empezar el render también usaba la tarjeta: %s" % quien) if quien else \
                "¿otro programa usaba la tarjeta o el disco?"
            registro.info("Aviso: etapas más lentas que de costumbre: %s (mirar `avance.py tiempos`; %s)." % (", ".join(
                "%s %d:%02d en vez de ~%d:%02d (+%d %%)" % (
                    k, rs // 60, rs % 60, c // 60, c % 60, round(100 * (rs / c - 1)))
                for k, rs, c in lentas), causa))
        return lentas
    except Exception:
        return []


def _perfil():
    try:
        import rendimiento
        return rendimiento.perfil()
    except Exception:
        return "normal"


FACTOR_PARECIDOS = (0.5, 2.0)  # (mejora 2103) trabajo «del mismo tamaño»: el estimado de ese paso entre la mitad y el doble


def _mejora_parecidos():
    try:
        import mejoras
        return mejoras.activa(2103)
    except Exception:
        return True


PARECIDO = (2.5, 0.85)         # (mejora 2852) cuánto pesa menos un trabajo de otro tamaño, y cada uno más viejo
NORMAL_VOTOS = 1.5             # (mejora 3073) lo normal de un evento ya analizado cuenta como un trabajo y medio de los de antes


def _de_costumbre(valores, sin):
    """(25-dic, mejora 3073) Lo que suele tardar algo: la mediana de las últimas veces (del más viejo al más nuevo; cada una pesa
    menos cuanto más vieja) con lo normal (`sin`) dentro, para que un solo día raro no mande. VISTO: el juez tardó 20 min el
    23-dic y los dos armados siguientes, de 7 min, decían 36 y 41."""
    n = len(valores)
    v = sorted([(float(x), PARECIDO[1] ** (n - 1 - i)) for i, x in enumerate(valores)] + [(float(sin), NORMAL_VOTOS)])
    mitad, va = sum(w for _x, w in v) / 2.0, 0.0
    for x, w in v:
        va += w
        if va >= mitad:
            return x
    return float(sin)


def _factor_parecido(pares, c, piso=0.2):
    """(23-dic, mejora 2852; MEDIDO con los 35 trabajos de tiempos_historial, cada uno calculado con los de antes: «armar»
    fallaba por 1,95 veces y ahora por 1,6; «analizar», de 2,2 a 1,8; el render, igual) el factor de un paso que se estima en c
    segundos: todos cuentan, más los de su tamaño y los más nuevos. La boda del 23-dic, armar: 10:20; la mediana decía 4 min
    (todo tráileres cortos) y esto, 11. pares = [(real/estimado, estimado, lo que pesa)], del más viejo al más nuevo."""
    w = [math.exp(-PARECIDO[0] * abs(math.log(e / float(c)))) * PARECIDO[1] ** (len(pares) - 1 - i) * peso
         for i, (_x, e, peso) in enumerate(pares)]
    return math.exp(sum(k * math.log(max(piso, min(12.0, x))) for k, (x, _e, _p) in zip(w, pares)) / sum(w))


def factores_tiempo(lista=None, cerca=None, parecido=None):
    """{paso: factor}: la mediana de real/estimado de cada paso en los ultimos trabajos (solo donde el paso corrio de
    verdad: estimado >= 20 s y real >= 10 s), dentro de FACTOR_TIEMPO. Sin trabajos anteriores: {}.
    cerca = {paso: estimado de ESTE trabajo} (mejora 2103, la usa _etapas_lentas): el factor de cada paso sale de los
    trabajos de tamaño parecido (FACTOR_PARECIDOS) si hay al menos 2. VISTO 15-dic (boda 5-dic, 15 + 30 min y una
    plantilla): «armar 14:22 en vez de ~5:32 (+159 %)» era la mediana de 11 trabajos, 7 de ellos cortos (1-3 min, real
    ~0,7 del estimado); los que llevaban 15/30 min tardaron 2,4-3,3 veces su estimado y este 1,8: iba MAS rapido."""
    por = {}
    lista = leer_tiempos() if lista is None else lista
    # (30-nov) el modo liviano (sin la IA grande, 2 videos a la vez) y el normal tardan muy distinto: se aprende de los
    # trabajos del MISMO perfil si hay al menos 2 (los viejos, sin perfil, cuentan como «normal»)
    mio = _perfil()
    mismos = [t for t in lista if (t.get("perfil") or "normal") == mio]
    if len(mismos) >= 2:
        lista = mismos
    if parecido:                                 # (mejora 2852) {paso: estimado de ESTE trabajo}, al calcular lo que tardará
        try:
            import mejoras
            if not mejoras.activa(2852):
                parecido = None
        except Exception:
            parecido = None
    # (25-dic, mejora 3073) lo que de verdad tardó aunque sea poco: con el tope de 0,4, «Masterizar» nunca bajaba de 2 min y son 34 s
    piso, corrio = (0.1, 1.0) if parecido and _mejora_de(3073) else (FACTOR_TIEMPO[0], 10.0)
    for t in lista:
        otra = corrio < 10.0 and (t.get("cuenta") or 1) != CUENTA_TIEMPOS
        for k, e in (t.get("estimado") or {}).items():
            r = (t.get("real") or {}).get(k)
            if e and r and e >= 20 and r >= corrio:
                por.setdefault(k, []).append((r / float(e), float(e), PESO_OTRA_CUENTA
                                              if otra and k in ("armar", "render", "master", "revisar") else 1.0))
    out = {}
    for k, pares in por.items():
        if parecido and (parecido.get(k) or 0.0) >= 20:
            out[k] = max(piso, min(FACTOR_TIEMPO[1], _factor_parecido(pares, parecido[k], min(piso, 0.2))))
            continue
        c = (cerca or {}).get(k)
        if c:
            mios = [p for p in pares if FACTOR_PARECIDOS[0] <= p[1] / float(c) <= FACTOR_PARECIDOS[1]]
            if len(mios) >= 2:
                pares = mios
        xs = sorted(p[0] for p in pares)
        m = xs[len(xs) // 2] if len(xs) % 2 else (xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2.0
        out[k] = max(FACTOR_TIEMPO[0], min(FACTOR_TIEMPO[1], m))
    return out


def tramos_analisis(partes, lista=None):
    """(23-dic, mejora 2820) Lo estimado de la IA y el oído, por tramos: {"ia": lo que mira, "oido": lo que se dice (Whisper),
    "juez": las tomas elegidas}. Sale de lo que tardó cada uno en los trabajos de antes (real: ia_mira, ia_voces, ia_juez,
    que guarda progreso.Progreso.tiempos); sin ninguno, de la boda del 23-dic (de 100 min: 27, 5 y 68)."""
    ia = float((partes or {}).get("ia") or 0.0)
    nuevo = ia >= 60.0                           # hay material que mirar; si no, solo se repasa y el juez mira lo que falte
    suyos = [r for t in (leer_tiempos() if lista is None else lista)
             for r, e in [(t.get("real") or {}, float((t.get("estimado") or {}).get("ia") or 0.0))]
             if r.get("ia_mira") or r.get("ia_juez") if (e >= 60.0) == nuevo]

    def medio(v):
        v = sorted(v)
        return v[len(v) // 2] if v else None
    if nuevo:
        def parte(k, sin):
            return medio([(r.get(k) or 0.0) / max(1.0, sum(r.get(x) or 0.0 for x in ("ia_mira", "ia_voces", "ia_juez")))
                          for r in suyos]) if suyos else sin
        p = {"ia": parte("ia_mira", 0.40), "oido": parte("ia_voces", 0.06), "juez": parte("ia_juez", 0.54)}
        if not (_juez_de_cuadros() and _mejora_de(2558)):      # sin el juez antes de armar, nada de eso
            p["juez"] = 0.0
        total = sum(p.values()) or 1.0
        return {k: ia * v / total for k, v in p.items()}
    normal = (("ia", "ia_mira", 15.0), ("oido", "ia_voces", 5.0), ("juez", "ia_juez", 30.0))
    if _mejora_de(3073):
        return {k: _de_costumbre([r.get(j) or 0.0 for r in suyos], sin) for k, j, sin in normal}
    return {k: medio([r.get(j) or 0.0 for r in suyos]) if suyos else sin for k, j, sin in normal}


_mejora_de = rutas.mejora


def texto_tiempo(segundos):
    """«unos 45 min (listo a las 17:40)»."""
    m = max(1, int(round(segundos / 60.0)))
    hora = time.strftime("%H:%M", time.localtime(time.time() + segundos))
    return ("unos %d min" % m if m < 90 else "unas %.1f h" % (m / 60.0)) + " (listo a las %s)" % hora


def preparar_edicion(evento, log=print, solo=None):
    """(1.5.7) Con los videos ya entregados: proxies de todo el material y cache de render (editar con fluidez) y una
    plantilla por video (.drp con SOLO esa linea) en EVENTO TERMINADO/PLANTILLAS DE LOS VIDEOS, en lugar del .drt. Al
    final DaVinci queda otra vez en EVENTOS CINEMA, en Edicion, con la linea del evento abierta. Nunca rompe la entrega.
    solo: (19-nov) las lineas que se acaban de renderizar: el proyecto de las demas NO se rehace (ahi puede haber
    retoques de la persona, que ahora viven solo en el proyecto de cada video)."""
    if not evento:
        return
    import editable
    import vigia_davinci
    desde = time.time()

    def hacer():
        with CANDADO:
            resolve = conectar_resolve(log)
            project = resolve.GetProjectManager().GetCurrentProject()
            editable.proxies_y_cache(project, log)
            lineas = [t.GetName() for t in lineas_del_evento(project, evento)
                      if solo is None or t.GetName() in solo]
            for drp in editable.proyecto_por_video(resolve, evento, lineas, log, desde=desde):
                drt = os.path.splitext(drp)[0] + ".drt"          # la plantilla es el .drp: no quedan dos
                if os.path.exists(drt):
                    os.remove(drt)
            est = leer_estado()                  # proyectos por video recien hechos: nada retocado todavia
            est.update({"editando": [], "editando_evento": evento})
            guardar_estado(est)
            project = resolve.GetProjectManager().GetCurrentProject()
            dejar_editable(resolve, project, evento)
    try:                    # (18-nov) aqui DaVinci se colgo 10 min: el vigia lo cierra y se intenta otra vez
        vigia_davinci.reintentar(hacer, "plantillas por video", veces=3, log=log, tope=None)
    except Exception as ex:
        log("Aviso: no se pudieron preparar los proxies y las plantillas por video (%s)" % ex)
    # (8-dic noche, VISTO al rearmar el 15 min de la boda del 27-nov: la plantilla no se pudo hacer —DaVinci dejó de
    # responder tres veces— y al final se importó el .drp del armado ANTERIOR: DaVinci enseñaba el montaje viejo junto
    # al video nuevo) el .drp de una línea recién renderizada que no se rehízo es de otro armado: se aparta (no se
    # borra) y «Editar en DaVinci» hace el nuevo desde la línea
    try:
        destino = rutas.plantillas_evento(evento)
        for linea in solo or []:
            video = rutas.nombre_video(linea)
            drp = os.path.join(destino, video + ".drp")
            if os.path.exists(drp) and os.path.getmtime(drp) < desde - 1.0:
                os.replace(drp, os.path.join(destino, video + " (ANTERIOR).drp"))
                log("La plantilla de %s que había es de un armado anterior: queda como «%s (ANTERIOR).drp»; la de este "
                    "video se hace al pulsar «Editar en DaVinci»." % (video, video))
    except Exception as ex:
        log("Aviso: no se pudo apartar la plantilla anterior (%s)" % ex)


def calentar_ia():
    """(1.8.2) Carga ya el modelo de la IA local en la tarjeta (y el servidor rapido de Ollama) en otro hilo, mientras
    se miden los videos: cuando el analisis llega a la IA, no espera a que el modelo se cargue."""
    def correr():
        try:
            # (26-nov, la persona: «si pesa 10 GB que ocupa la GPU y no es necesario, optimiza») MEDIDO: el modelo son
            # 9 GB de memoria de video (Gemma 4: 7,35 GB sus capas + 1,25 la tabla de palabras + 0,3 la vista; no se
            # puede achicar sin cuantizar) y se cargaba en CADA armado, aunque todo el material ya estuviera analizado:
            # con DaVinci abierto la tarjeta de 16 GB quedaba llena (15,7) para nada. Solo se adelanta si hay videos
            # por analizar; si despues algo pregunta (un encuadre nuevo, la revision final), se carga en ese momento.
            faltan, total = am.cuantos_faltan(BASE)
            if total and not faltan:
                return
        except Exception:
            pass
        try:
            import vision_ia
            if not vision_ia.en_gpu():
                return
        except Exception:
            return
        # (4-dic, revisión con agentes: el servidor de Gemma la suelta tras 90 s sin preguntas —REPOSO_S— y medir los
        # videos de un evento real tarda más: se cargaba aquí para nada y se volvía a cargar al llegar a la IA, 15-38 s)
        # mientras el análisis no llega a la IA se le avisa cada 45 s que siga cargada (hasta 20 min o «Cancelar»)
        hasta = time.time() + 1200
        while time.time() < hasta and not am.IA_LLEGA.wait(45.0) and not rutas.PARAR.is_set():
            try:
                if not vision_ia._pedir("/api/ps", timeout=3.0).get("models"):
                    return                       # alguien la soltó a propósito (el render): no se vuelve a cargar
                vision_ia._pedir("/api/generate", {"model": vision_ia.modelo(), "prompt": "", "keep_alive": "10m"},
                                 timeout=30.0)
            except Exception:
                return
    am.IA_LLEGA.clear()                          # (antes del hilo: el análisis puede llegar a la IA enseguida)
    threading.Thread(target=correr, name="calentar_ia", daemon=True).start()


def preparar_plantilla(log, avance=None, archivos=(), seccion=None):
    """(30-nov) Para el proceso aparte (trabajo_aparte): convierte los videos en plantillas LISTAS para armar
    (plantilla_ref.preparar: tambien la IA, los textos, las velocidades y las huellas de CLIP). Devuelve los nombres."""
    import plantilla_ref
    out = []
    for k, a in enumerate(archivos):
        def av(p, t, k=k):
            if avance:
                avance(p, ("%s (%d de %d)" % (t, k + 1, len(archivos))) if len(archivos) > 1 else t)
        out.append(plantilla_ref.preparar(a, seccion=seccion, avance=av, log=log)["nombre"])
    return out


def analizar_aparte(log, avance=None, pre=False):
    """(30-nov) El análisis para el PROCESO APARTE (trabajo_aparte): el que arranca al soltar la carpeta (pre=True) y el
    botón «Analizar» de Material. La ventana se queda el CANDADO mientras dura (aquí no se toma: es otro proceso).
    Devuelve solo un resumen: todo queda guardado en disco y la ventana lo lee de ahí."""
    if pre:
        calentar_ia()
        esperar_copias(log)
    traer_de_usb(log)                          # (3-dic) de la memoria USB a la PC, una vez
    res = am.analizar(BASE, log=log) or {}
    return {"items": len(res.get("items") or []), "fecha": str(res.get("fecha") or "")}


NOMBRE_COPIAS_USB = "MATERIAL TRAILER AUTOMATICO"
USB_MARGEN_GB = 10.0          # lo que debe quedar libre en el disco despues de copiar


def _en_usb(carpeta):
    """¿La carpeta esta en una memoria USB (unidad extraible de Windows)? Los discos USB grandes se ven como fijos."""
    if not rutas.ES_WIN:
        return False
    try:
        import ctypes
        unidad = os.path.splitdrive(os.path.abspath(carpeta))[0]
        return bool(unidad) and ctypes.windll.kernel32.GetDriveTypeW(unidad + "\\") == 2
    except Exception:
        return False


def _destino_usb(carpeta, bytes_):
    """Donde va la copia: Videos/MATERIAL TRAILER AUTOMATICO/<carpeta> o, si ahi no cabe, la raiz del disco fijo
    con mas espacio. None si no cabe en ninguno."""
    import shutil
    nombre = os.path.basename(os.path.normpath(carpeta)) or "MATERIAL"
    if rutas.CASA:                                # (24-dic, la persona: «que no salga nada de esa carpeta») solo en la casa
        opciones = [os.path.join(rutas.CASA, "Material copiado")]
    else:
        opciones = [os.path.join(rutas.carpeta_videos(), NOMBRE_COPIAS_USB)]
        try:
            opciones += [os.path.join("%s:\\" % x, NOMBRE_COPIAS_USB) for x in rutas._discos()]
        except Exception:
            pass
    for base in opciones:
        try:
            raiz = os.path.splitdrive(base)[0] + "\\"
            if shutil.disk_usage(raiz).free - bytes_ > USB_MARGEN_GB * 1024 ** 3:
                return os.path.join(base, nombre)
        except OSError:
            continue
    return None


def traer_de_usb(log=print):
    """(3-dic, la persona: «aplica todo» de la lista; MEDIDO: el análisis leyendo de una memoria USB tardó 13 min y la
    memoria se desconectó a mitad del armado) Lo que el evento tiene en una MEMORIA USB se COPIA una vez a un disco de
    la PC (Videos/MATERIAL TRAILER AUTOMATICO/<carpeta>) y el evento sigue con la copia. Leer de corrido es lo más
    rápido para una memoria; después todo (análisis, DaVinci, render) va del disco. La memoria NO se toca: nada se
    mueve ni se borra. Solo fotos JPG y videos (lo que el programa usa), con su fecha (copy2: la hora del celular sale
    de ahí). Lo ya copiado (mismo tamaño) no se repite; un corte deja el evento en la memoria y sigue la próxima vez."""
    import shutil
    exts = set()
    for v in am.EXT.values():
        exts |= set(v)
    for carpeta in [c for c in (leer_estado().get("carpetas") or []) if isinstance(c, str)]:
        if not os.path.isdir(carpeta) or NOMBRE_COPIAS_USB in carpeta or not _en_usb(carpeta):
            continue
        archivos = []
        for raiz, dirs, nombres in os.walk(carpeta):
            dirs[:] = [d for d in dirs if not d.startswith((".", "$")) and d != "System Volume Information"]
            for n in nombres:
                if os.path.splitext(n)[1].lower() in exts and not n.startswith("._"):
                    r = os.path.join(raiz, n)
                    try:
                        archivos.append((r, os.path.getsize(r)))
                    except OSError:
                        pass
        if not archivos:
            continue
        total = sum(t for _, t in archivos)
        destino = _destino_usb(carpeta, total)
        if not destino:
            log("Aviso: el material de la memoria USB (%.1f GB) no cabe en ningún disco de la PC: se lee de la memoria."
                % (total / 1024 ** 3))
            continue
        log("Copiando el material de la memoria USB a la PC (%d archivos, %.1f GB): %s" % (
            len(archivos), total / 1024 ** 3, destino))
        hecho, t0, dicho = 0, time.time(), time.time()
        try:
            for k, (r, tam) in enumerate(archivos, 1):
                rutas.revisar_parada()
                dst = os.path.join(destino, os.path.relpath(r, carpeta))
                if not (os.path.isfile(dst) and os.path.getsize(dst) == tam):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    tmp = dst + ".copiando"
                    shutil.copy2(r, tmp)              # con su fecha: la hora de los celulares sale de ahi
                    rutas.reemplazar(tmp, dst)
                hecho += tam
                if time.time() - dicho >= 6.0 or k == len(archivos):
                    dicho = time.time()
                    vel = hecho / max(0.1, time.time() - t0) / 1024 ** 2
                    log("  copia %d/%d  %.1f de %.1f GB  (%.0f MB/s)" % (k, len(archivos), hecho / 1024 ** 3,
                                                                         total / 1024 ** 3, vel))
        except rutas.Detenido:
            raise
        except OSError as ex:
            log("Aviso: no se pudo terminar la copia de la memoria USB (%s): se sigue leyendo de la memoria; lo copiado "
                "queda y la próxima vez sigue donde se quedó." % ex)
            continue
        with _CANDADO_ESTADO:
            est = leer_estado()
            lista = [destino if isinstance(c, str) and os.path.normcase(os.path.abspath(c)) ==
                     os.path.normcase(os.path.abspath(carpeta)) else c for c in est.get("carpetas") or []]
            est["carpetas"] = lista
            est["_carpetas_t"] = time.time()
            est.setdefault("copias_usb", {})[destino] = carpeta
            guardar_estado(est)
        log("Material copiado a la PC en %.0f s: el evento sigue desde %s (la memoria USB queda igual)." % (
            time.time() - t0, destino))


def preanalizar(log=print):
    """(1.8.2, la persona: «aplica todo»: analizar mientras se espera) El analisis entero (medidas, IA local, oido,
    personas) en cuanto se suelta la carpeta, mientras la persona escribe el nombre y elige las versiones. Toma el
    mismo CANDADO que el armado: si pulsa «Empezar» antes de que termine, el armado espera y despues no repite nada
    (todo queda guardado). Devuelve el analisis, o None si el motor estaba ocupado o no hay material."""
    if os.environ.get("TRAILER_PREANALISIS") == "0":
        return None
    if not CANDADO.acquire(timeout=1):
        return None
    try:
        calentar_ia()
        esperar_copias(log)
        seguir_mudadas(log)                      # (2630)
        traer_de_usb(log)
        # (4-dic) sin los metadatos dentro de los archivos: el armado renombra y los escribe una vez con lo definitivo
        # (MEDIDO en la boda: aquí se escribían 469 archivos que el armado reescribía; si «Empezar» llegaba antes, esperaba)
        sin_meta = am.SIN_METADATOS.get("si")
        am.SIN_METADATOS["si"] = True
        try:
            return am.analizar(BASE, log=log)
        finally:
            am.SIN_METADATOS["si"] = sin_meta
    finally:
        CANDADO.release()


_REPASO = {"id": None}                       # (7-dic) el armado que ya enseñó su repaso del material (am.repaso)


def _repaso_caras(analisis, log, tipo_evento="xv"):
    """(7-dic) Unas fotos de la festejada con todas sus caras en la pantalla de trabajo (caras.repaso), en un hilo:
    leer las caras de 3 fotos tarda ~2 s y el armado no las espera."""
    def correr():
        try:
            import caras
            quien = {"boda": "los novios", "xv": "la festejada", "otro": "quien más sale"}.get(tipo_evento, "la persona festejada")
            caras.repaso(analisis.get("items") or [], log, quien=quien, protas=2 if tipo_evento == "boda" else 1)
        except Exception:
            pass
    threading.Thread(target=correr, daemon=True, name="repaso_caras").start()


def armar(log, evento="", solo=None, seco=False, nombre_xv="", fecha_lugar="", frase="", tipo_evento="xv",
          ruido=None, igualar=True, voz=None, verticales=True, formato="horizontal", solo_analisis=False):
    """Analiza el material y lo arma en las plantillas. Devuelve el reporte.
    voz: {"1min": bool, "3min": bool, "15min": bool} = en que versiones va la voz original (None = lo de siempre:
    activada en la de 15 min; en la de 30 min va siempre).
    formato: "horizontal" (16:9; entran los videos horizontales y, con verticales=True, tambien los verticales) o
    "vertical" (9:16 para celular, con las mismas duraciones: lo grabado en vertical y, 1.9.1, lo horizontal
    recortado a lo importante)."""
    vertical = str(formato or "").lower().startswith("v")
    with CANDADO:
        t0 = time.time()
        log("== Analizando material ==")
        if not seco:
            calentar_ia()                     # (1.8.2) el modelo se carga mientras se mide
        esperar_copias(log)
        if not seco:
            seguir_mudadas(log)               # (2630) una carpeta que la persona movió, antes de buscar el material
            traer_de_usb(log)
        # (4-dic, la persona: «optimiza todos los pasos para que no pierdan el tiempo»; MEDIDO en la boda de hoy con
        # todo ya analizado: el análisis pasó 3 veces —antes de renombrar, después y con las capturas— y en CADA una
        # escribió los metadatos dentro de 316-469 archivos: 61 s de «analizar» para nada nuevo) los metadatos van UNA
        # vez, en la última pasada, con los nombres y los momentos ya definitivos
        sin_meta = am.SIN_METADATOS.get("si")
        am.SIN_METADATOS["si"] = True
        # (7-dic) si la última pasada va seguro, Qwen3 traduce solo en ella (antes, 120 frases en cada pasada: +100 s)
        # (14-dic, MEDIDO en la boda 14-nov: 669 de 797 frases por traducir; en cada armado 77-251 s si Qwen3 contesta y
        # 14 s para 0 si no —DaVinci con la tarjeta—, y lo traducido solo va en los metadatos, no decide nada del montaje)
        # con la persona esperando el armado NO se traduce en ninguna pasada: lo hace el análisis de la sala de espera
        # (motor.preanalizar, sin prisa)
        sin_trad = None
        try:
            import florence
            sin_trad = florence.SIN_TRADUCIR.get("si")
            florence.SIN_TRADUCIR["si"] = True
        except Exception:
            florence = None
        try:
            analisis = am.analizar(BASE, log=log)
            if not analisis.get("items"):
                log("No hay material para armar.")
                if florence is not None:
                    florence.SIN_TRADUCIR["si"] = bool(sin_trad)
                return None
            if not seco:                          # (8-dic) también en «solo plantillas»: detrás se abre DaVinci igual
                adelantar_resolve(log)            # el análisis ya está: DaVinci abre mientras se ordena y se planea
            if not (seco or solo_analisis):
                # (7-dic, la persona: «pule más las animaciones de analizar ya que no es igual al ejemplo») todo venía
                # ya analizado: unas fichas reales pasan en grande por la pantalla (una vez por armado, no en el vertical)
                if _REPASO.get("id") != getattr(rutas, "_armado_id", None):
                    _REPASO["id"] = getattr(rutas, "_armado_id", None)
                    try:
                        if not am.MEDIDOS.get("n"):
                            am.repaso(analisis, log)
                            am.repaso_ia(analisis, log)    # lo que la IA ya dijo de unas tomas («IA y oído»)
                        _repaso_caras(analisis, log, tipo_evento)
                    except Exception as ex:
                        log("Aviso: no se pudo repasar el material en pantalla (%s)" % ex)
            otra = False
            if not seco:                      # (1.5.7) nombres con tipo y momento, en su carpeta; capturas si no hay fotos
                otra = bool(renombrar_material(analisis, log))   # ya medido: la pasada de abajo ordena con los nombres nuevos
                fotos = sum(1 for i in analisis["items"] if i["tipo"] == "foto" and not i.get("descartar"))
                # (8-dic) solo plantillas verticales: ninguna lleva fotos (armar_ref.solo_vertical), las capturas
                # sobran (eran ~35 s por armado: sacarlas y que la IA las mire)
                quiero = _fotos_que_quiero()
                if fotos < quiero and not (solo_analisis and _sin_fotos_en_lo_pedido()):
                    if otra:                  # las capturas se sacan de los videos con su nombre nuevo
                        analisis = am.analizar(BASE, log=log)
                    if capturas_intro(analisis, quiero - fotos, log):
                        otra = True           # solo se miden las capturas nuevas (en la pasada de abajo)
        except BaseException:
            if florence is not None:                       # (cortado o sin material: la sala de espera vuelve a traducir)
                florence.SIN_TRADUCIR["si"] = bool(sin_trad)
            raise
        finally:
            am.SIN_METADATOS["si"] = sin_meta
        try:
            if otra or not (seco or sin_meta):
                analisis = am.analizar(BASE, log=log)      # la última: todo guardado, solo ordena y escribe metadatos
        finally:
            if florence is not None:
                florence.SIN_TRADUCIR["si"] = bool(sin_trad)
        analisis = con_fecha(analisis)        # (3-dic) la fecha que escribió la persona manda
        if analisis.get("fecha_material"):
            log("Fecha del evento: %s (la que pusiste; el material decía %s)." % (analisis["fecha"],
                                                                                 analisis["fecha_material"]))
        usables = [i for i in analisis["items"] if i["tipo"] != "foto" and not i.get("descartar")
                   and i.get("dur", 0) - sum(b - a for a, b in i.get("oscuros") or []) > 3]
        if not usables:                       # todos dañados, en negro o de menos de 3 s: el trailer saldria en negro
            # (3-dic, VISTO: la memoria USB F: con los videos se desconectó a media corrida y salía «no hay videos que se
            # puedan usar») si una carpeta soltada ya no está, se dice eso
            idas = [c for c in (leer_estado().get("carpetas") or []) if c and not os.path.isdir(c)]
            if idas:
                raise RuntimeError("No encuentro %s: %s. ¿Se desconectó la memoria USB o el disco? Conéctalo de nuevo (o "
                                   "copia el material a un disco de la PC y suéltalo otra vez) y vuelve a empezar." % (
                                       "la carpeta" if len(idas) == 1 else "las carpetas", ", ".join(idas)))
            # (4-dic, VISTO en el registro de la persona: el aviso acababa en «Revisa los videos que soltaste: » sin
            # decir nada) cuántos videos había y por qué no sirve ninguno
            vids = [i for i in analisis["items"] if i["tipo"] != "foto"]
            avisos = [a for a in analisis.get("avisos", []) if a][:2]
            if not vids:
                raise RuntimeError("No hay ningún video en el material: hace falta al menos uno, además de las fotos. "
                                   "Suelta también la carpeta con los videos del evento.")
            quitados = sum(1 for i in vids if i.get("descartar"))          # los que la persona quitó (cfg «descartar»)
            partes = (["%d que quitaste tú" % quitados] if quitados else []) + (
                ["%d en negro, dañados o de menos de 3 s" % (len(vids) - quitados)] if len(vids) > quitados else [])
            raise RuntimeError("Ninguno de los %d videos se puede usar (%s).%s" % (
                len(vids), " y ".join(partes), (" " + "; ".join(avisos)) if avisos else ""))
        if sum(1 for i in analisis["items"] if i["tipo"] == "foto" and not i.get("descartar")) < MINIMOS["foto"]:
            log("Aviso: hay menos de %d fotos que se puedan leer: la intro repetira fotos." % MINIMOS["foto"])
        resumen = _resumen(analisis["items"])
        if not seco and (ruido is None or int(ruido) > 0):
            try:                              # (1.8.1) el ruido de cada video se mide en segundo plano desde ya
                import ruido_tomas
                # primero las que el armado prefiere (las de la festejada y las mas bonitas segun la IA)
                orden = sorted(usables, key=lambda i: (not i.get("prota"),
                                                       -float(((i.get("ia") or {}).get("belleza")) or 0)))
                n_r = ruido_tomas.adelantar([(i["ruta"], i.get("dur")) for i in orden])   # (1.9.1) 9:16 usa todo
                if n_r:
                    log("Midiendo en segundo plano el ruido de %d videos (para la reducción de ruido)." % n_r)
            except Exception as ex:
                log("Aviso: no se pudo adelantar la medida del ruido (%s)" % ex)
        _tanda_musica(_nombre_evento(evento, None, analisis, tipo_evento), tipo_evento)
        if not seco:
            _juez_de_corrido(log)             # (mejora 2558) lo que el juez tenga que mirar, antes de conectar con DaVinci
        previo = None
        try:                                  # el plan se ve ya, antes de abrir DaVinci (y aunque DaVinci falle)
            log("== Plan previo ==")
            # (5-dic, la persona: «dice plan de 30 min y solo escogí videos verticales») solo plantillas: el plan
            # solo sirve para el nombre del evento; no se planean (ni se anuncian) los de 3, 15 y 30 min
            previo = plan_previo(analisis, log, solo=["1min"] if solo_analisis else solo, tipo_evento=tipo_evento, evento=evento,
                                 verticales=verticales, formato=formato)
            if not vertical:
                guardar_plan(previo)
            elif previo is not None and not previo.get("versiones"):   # no alcanza el video vertical: ni se abre DaVinci
                return None
        except Exception as ex:
            log("Aviso: no pude calcular el plan previo (%s)" % ex)
        if solo_analisis:
            # (1.8.2, la persona: «solo plantillas 1, 2, 3, 4») sin versiones del programa: el analisis, los nombres y
            # el evento quedan listos; las plantillas de referencia se arman despues (armar_plantillas_ref)
            ev = _nombre_evento(evento, previo, analisis, tipo_evento)
            usar_proyecto_evento(ev, desde_cero=True)     # (1.9.39) las plantillas, en el proyecto del evento
            est = leer_estado()
            est.update({"huella": analisis["huella"], "evento": ev, "armado": time.strftime("%Y-%m-%d %H:%M"),
                        "timelines": [], "resumen_versiones": []})
            guardar_estado(est)
            log("Material analizado y ordenado para las plantillas (%.0f s)." % (time.time() - t0))
            return {"evento": ev, "versiones": [], "material": resumen, "seco": False}
        log("== Conectando con DaVinci Resolve ==")
        # (26-nov, la persona, viendo la tarjeta en 15,7 de 16,3 GB mientras armaba: «las IAs locales ocupan demasiado...
        # va trabado... solo ocupa el espacio por ocuparlo») El analisis termino: la IA local (9 GB) sale de la tarjeta
        # ANTES de que DaVinci arme. Si el armado le pregunta algo (un encuadre nuevo), se carga en ese momento (17 s) y
        # se vuelve a ir sola al minuto y medio sin preguntas (servidor_gemma.REPOSO_S).
        if not seco:
            try:
                import vision_ia
                vision_ia.soltar_gpu(log)
            except Exception:
                pass
        instalar_fuentes(log)
        if not seco:                          # (1.9.39) un proyecto de DaVinci por evento, hecho desde cero
            usar_proyecto_evento(_nombre_evento(evento, previo, analisis, tipo_evento), desde_cero=True)
        resolve = conectar_resolve(log)
        reenlazar(resolve.GetProjectManager().GetCurrentProject(), log)
        if not seco:
            try:                              # (1.9.46) los momentos clave movidos, con Motion Deblur (21.2.1)
                # (5-dic) sin las tomas que el plan deja fuera enteras; armando solo 1 o 3 min, un rescate (2 min)
                rescatar_movidas(resolve, analisis, log, fuera=(previo or {}).get("accidentales") or (),
                                 tope=1 if solo and set(solo) <= {"1min", "3min"} else None)
            except Exception as ex:
                log("Aviso: no se pudieron rescatar tomas movidas (%s)" % ex)
        log("== %s ==" % ("Plan (prueba en seco)" if seco else "Armando timelines"))
        ruta = rutas.codigo("build_trailers.py")
        g = {"__name__": "build_trailers", "resolve": resolve, "BASE": BASE, "ANALISIS": _sin_capturas_de_mas(analisis),
             "EVENTO": evento or None, "SOLO": solo or None, "REHACER": True, "DRY_RUN": seco,
             "NOMBRE_XV": nombre_xv, "FECHA_LUGAR": fecha_lugar, "FRASE": frase, "TIPO_EVENTO": tipo_evento,
             "RUIDO": ruido, "IGUALAR": bool(igualar), "VOZ": voz if isinstance(voz, dict) else None,
             "VERTICALES": bool(verticales), "FORMATO": "vertical" if vertical else "horizontal",
             "print": lambda *a, **k: log(" ".join(str(x) for x in a))}
        exec(rutas.compilado(ruta), g)            # (mejora 2544) compilado una vez, no en cada plan
        rep = g.get("result") or {}
        rep["material"] = resumen
        rep["seco"] = seco
        if not seco:
            est = leer_estado()
            lineas = [v["timeline"] for v in rep.get("versiones", [])]
            if vertical:                      # se suman a las horizontales de este mismo evento
                otras = [t for t in est.get("timelines") or [] if est.get("evento") == rep.get("evento")
                         and not _etiqueta(t).startswith(ETIQUETA_VERTICAL)]
                est.update({"huella": analisis["huella"], "evento": rep.get("evento"),
                            "armado": time.strftime("%Y-%m-%d %H:%M"), "timelines": otras + lineas,
                            "resumen_versiones_vertical": rep.get("versiones", [])})
            else:
                est.update({"huella": analisis["huella"], "evento": rep.get("evento"),
                            "armado": time.strftime("%Y-%m-%d %H:%M"), "timelines": lineas,
                            "resumen_versiones": rep.get("versiones", [])})
            guardar_estado(est)
            leeme_editable(rep.get("evento") or "")
            if rep.get("versiones"):          # DaVinci queda en Edicion con el evento abierto: listo para retocar
                dejar_editable(resolve, resolve.GetProjectManager().GetCurrentProject(), rep.get("evento"),
                               [_etiqueta(v["timeline"]) for v in rep["versiones"]])
        log("Listo en %.0f s." % (time.time() - t0))
        return rep


# (1.9.46, la persona: «aplica todo» de lo nuevo de DaVinci 21.2.1) Rescatar tomas movidas: el momento clave (vals,
# pastel, brindis, beso, anillos…) que salió movido o fuera de foco y que el armado dejaría fuera se pasa por Motion
# Deblur de DaVinci (MediaPoolItem.RemoveMotionBlur) SOLO en sus segundos clave. MEDIDO el 2-dic: +11 % de nitidez de
# media (+20 % en el cuadro más movido) y LENTO: 5 min 12 s para 11 s de 1080p. Por eso: como mucho RESCATES_MAX
# tramos de RESCATE_S, cada uno una vez (rescates.json), y solo si de verdad queda más nítido. Ajustes: «rescatar_movidas».
RESCATES_MAX = 2
RESCATE_S = 5.0
RESCATE_MEJORA = 0.05            # si no queda al menos un 5 % más nítido, no se usa
CLAVES_RESCATE = {"vals", "primer baile", "baile", "pastel", "brindis", "beso", "anillos", "bendicion", "abrazo", "llanto"}


def _nitidez_cuadro(ruta, t):
    """Varianza del laplaciano de un cuadro (960 px de ancho), o None."""
    try:
        import io
        import numpy as np
        from PIL import Image
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.2f" % max(0.0, t), "-i", ruta, "-frames:v", "1", "-vf",
                            "scale=960:-2", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, timeout=60,
                           creationflags=rutas.SIN_VENTANA)
        a = np.asarray(Image.open(io.BytesIO(r.stdout)).convert("L"), np.float32)
        lap = a[1:-1, 1:-1] * 4 - a[:-2, 1:-1] - a[2:, 1:-1] - a[1:-1, :-2] - a[1:-1, 2:]
        return float(lap.var())
    except Exception:
        return None


def _candidatos_rescate(items, fuera=()):
    """[(puntos, item, segundo clave, clave)] momentos clave que se ven movidos (nitidez local < 60 % de la de esa
    toma), de mas a menos importantes. (5-dic, MEDIDO armando 1 min: 130 s rescatando «anillos» de una toma que el plan
    dejaba fuera ENTERA por accidental) Sin las tomas de `fuera` (los nombres que el plan previo no usa) y sin los
    momentos que el evento ya tiene NÍTIDOS en otra parte (hay otro beso, otro vals: el armado usa ese)."""
    out, nitidos = [], {}
    fuera = set(fuera or ())
    for v in items:
        if v.get("tipo") != "video" or v.get("descartar") or v.get("rescate") or v.get("nombre") in fuera:
            continue
        nit = (v.get("vista") or {}).get("nit") or []
        if len(nit) < 8:
            continue
        orden = sorted(nit)
        med = orden[len(orden) // 2]
        for x in (v.get("ia_tomas") or {}).get("clave") or []:
            try:
                t, clave, p = float(x[0]), str(x[1]).lower(), float(x[2])
            except (TypeError, ValueError, IndexError):
                continue
            if clave not in CLAVES_RESCATE or p < 0.65:
                continue
            i = int(t / 0.5)
            cerca = nit[max(0, i - 2):i + 3]
            if cerca and med > 0 and sum(cerca) / len(cerca) < 0.6 * med:
                out.append((p, v, t, clave))
            elif cerca:
                nitidos[clave] = nitidos.get(clave, 0) + 1
    out = [z for z in out if not nitidos.get(z[3])]
    out.sort(key=lambda z: -z[0])
    elegidos, usadas = [], set()
    for z in out:
        if z[1]["ruta"] not in usadas:
            usadas.add(z[1]["ruta"])
            elegidos.append(z)
    return elegidos


def rescatar_movidas(resolve, analisis, log=print, fuera=(), tope=None):
    """Rescata con Motion Deblur hasta `tope` (RESCATES_MAX) momentos clave movidos y deja en cada toma
    item["rescate"] = {a, b, ruta}: build_trailers usa esa copia nítida en esos segundos (y la vista ya no los deja
    fuera por desenfoque). Nunca toca el archivo original. Devuelve cuántos rescató. `fuera`: nombres de las tomas que
    el plan deja fuera enteras (accidentales)."""
    if leer_estado().get("rescatar_movidas", True) is False or os.environ.get("TRAILER_RESCATE") == "0":
        return 0
    items = (analisis or {}).get("items") or []
    cand = _candidatos_rescate(items, fuera)
    if not cand:
        return 0
    tope = RESCATES_MAX if tope is None else int(tope)
    cache_ruta = os.path.join(rutas.ANALISIS, "rescates.json")
    try:
        with open(cache_ruta, encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        cache = {}
    p = resolve.GetProjectManager().GetCurrentProject()
    mp = p.GetMediaPool()
    hechos = 0

    def guardar():                            # (5-dic) tras CADA rescate: 2 min de trabajo no se pierden si el otro falla
        try:
            with open(cache_ruta, "w", encoding="utf-8") as f:
                json.dump(cache, f)
        except OSError:
            pass
    for puntos, v, t, clave in cand[:tope]:
        dur = float(v.get("dur") or 0)
        a = max(0.0, t - RESCATE_S / 2.0)
        b = min(dur, a + RESCATE_S)
        llave = "%s|%.1f|%.1f" % (v["ruta"], a, b)
        ruta_n = (cache.get(llave) or {}).get("ruta")
        if not (ruta_n and os.path.isfile(ruta_n)):
            if cache.get(llave, {}).get("sin_mejora"):
                continue
            t0 = time.time()
            log("Rescatando %s (%s, %d:%02d): Motion Deblur de DaVinci, unos %d min…" % (
                os.path.basename(v["ruta"]), clave, int(t) // 60, int(t) % 60, max(1, round(RESCATE_S * 28 / 60.0))))
            try:
                imp = mp.ImportMedia([v["ruta"]]) or []
                mpi = imp[0] if imp else None
                fps_v = float(mpi.GetClipProperty("FPS") or v.get("fps") or 30) if mpi else 30.0
                if mpi is None or not mpi.SetMarkInOut(int(a * fps_v), int(b * fps_v)):
                    continue
                nuevo = mpi.RemoveMotionBlur({"Format": "mov", "Codec": "H265", "UseMarkInMarkOut": True,
                                              "UseExtremeMode": False})
                try:
                    mpi.ClearMarkInOut()
                except Exception:
                    pass
                ruta_n = nuevo.GetClipProperty("File Path") if nuevo is not None else ""
                try:                          # del media pool fuera (los archivos se quedan): el armado los ordena
                    mp.DeleteClips([x for x in (mpi, nuevo) if x is not None])
                except Exception:
                    pass
            except Exception as ex:
                log("Aviso: Motion Deblur no se pudo usar (%s)" % ex)
                return hechos
            if not (ruta_n and os.path.isfile(ruta_n)):
                continue
            n0, n1 = _nitidez_cuadro(v["ruta"], t), _nitidez_cuadro(ruta_n, t - a)
            mejora = (n1 / n0 - 1.0) if (n0 and n1) else 0.0
            if mejora < RESCATE_MEJORA:
                log("  sin mejora clara (%+.0f %%, %.0f s): queda la toma de siempre." % (mejora * 100, time.time() - t0))
                cache[llave] = {"sin_mejora": True}
                guardar()
                continue
            cache[llave] = {"ruta": ruta_n, "mejora": round(mejora, 3)}
            guardar()
            log("  rescatada en %.0f s: %+.0f %% más nítida." % (time.time() - t0, mejora * 100))
        v["rescate"] = {"a": round(a, 2), "b": round(b, 2), "ruta": ruta_n}
        nit = (v.get("vista") or {}).get("nit") or []
        if nit:
            med = sorted(nit)[len(nit) // 2]
            for i in range(int(a / 0.5), min(len(nit), int(b / 0.5) + 1)):
                nit[i] = max(nit[i], med)               # ya no se deja fuera por movido en esos segundos
        hechos += 1
    if hechos:
        log("Tomas movidas rescatadas con Motion Deblur: %d." % hechos)
    return hechos


def _nombre_evento(evento, previo, analisis, tipo_evento):
    """El nombre del evento antes de abrir DaVinci: el pedido, el del plan previo o el mismo que le pondria
    build_trailers (prefijo del tipo de evento + fecha del material)."""
    ev = evento or (previo or {}).get("evento")
    if not ev:
        pf = (cargar_perfiles() or {}).get(tipo_evento) or {}
        ev = "%s %s" % (pf.get("prefijo") or str(tipo_evento).upper(),
                        (analisis or {}).get("fecha") or time.strftime("%Y-%m-%d"))
    return ev


def evento_de_ahora(fecha=None):
    """(25-dic, mejora 3081) El nombre que el armado le va a poner al evento de hoy, ANTES de armarlo: el que la persona puso a
    mano, o el tipo con la fecha que ella puso (o la del material). El del estado («evento») se anota recién al terminar:
    mientras tanto está vacío o es el del evento de antes. Sin ninguna fecha, el del estado."""
    est = leer_estado()
    a_mano = str(est.get("evento_manual") or "").strip()
    f = fecha_evento(est) or fecha
    if not a_mano and not f:
        return str(est.get("evento") or "").strip()
    return _nombre_evento(a_mano, None, {"fecha": f}, est.get("tipo_evento") or "xv")


def _mejora_mp4_paralelo():
    try:
        import mejoras
        return mejoras.activa(1325)
    except Exception:
        return True


def plantillas_a_mp4(videos, log=print):
    """(19-nov, la persona: «entrégame las 4 plantillas en MP4») Los videos de plantilla («PLANTILLA 1 VERTICAL - ...») pasan
    de .mov a .mp4 SIN volver a comprimir (solo video y audio: la pista de codigo de tiempo de DaVinci no entra en MP4 y
    con ella salia un archivo vacio). Devuelve la lista con las rutas nuevas."""
    import subprocess
    out = []

    def _a_mp4(r):
        return subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", r, "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy",
                               "-tag:v", "hvc1", "-movflags", "+faststart", os.path.splitext(r)[0] + ".nuevo.mp4"],
                              capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA)

    def _es(n, ok, r):
        return ok and r and r.lower().endswith(".mov") and (rutas.es_plantilla(n) or rutas.es_video_plantilla(r))  # 1.9.41
    previas = {}
    cuales = list(dict.fromkeys(r for n, ok, r in videos if _es(n, ok, r)))
    if len(cuales) > 1 and _mejora_mp4_paralelo():
        # (15-dic, mejora 1325) las copias a MP4 de todas las plantillas a la vez (3 como mucho), antes de una en una;
        # lo demás (cambiar el nombre, avisar) sigue en orden. MEDIDO con 4 plantillas de 3 min (539 MB): 4,8-5,0 s ->
        # 2,4 s, los mismos MP4 (md5)
        from concurrent.futures import ThreadPoolExecutor

        def _una(r):
            try:
                return _a_mp4(r)
            except Exception:
                return None                      # se repite abajo como antes (y falla como antes)
        with ThreadPoolExecutor(min(3, len(cuales))) as ex:
            previas = dict(zip(cuales, ex.map(_una, cuales)))
    for n, ok, r in videos:
        if _es(n, ok, r):
            mp4 = os.path.splitext(r)[0] + ".mp4"
            # (19-nov, visto) al rearmar, el MP4 de antes podia estar abierto (reproductor, revision): se escribe
            # aparte y se cambia al final, con reintentos
            tmp = os.path.splitext(r)[0] + ".nuevo.mp4"
            # (17-dic, auditoría) sin try, un ffmpeg que pasaba de 10 min (TimeoutExpired) tumbaba la ENTREGA con los
            # videos ya renderizados: ahora queda el .mov y se avisa
            try:
                p = previas.pop(r, None) or _a_mp4(r)
            except Exception as ex:
                p, error_mp4 = None, str(ex)
            else:
                error_mp4 = ""
            listo = p is not None and p.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1024 * 1024
            if listo:
                try:
                    rutas.reemplazar(tmp, mp4)
                except OSError:
                    listo = False
            if listo:
                # (9-dic, la persona: «me sacó 2 veces los videos terminados») el .mov lo hizo el programa y queda
                # solo el MP4, pero la revisión con IA y la nota de calidad lo leen en segundo plano: borrarlo aquí
                # fallaba callado (quedaban los dos) o les quitaba el archivo. Se quita cuando terminan
                # (`quitar_mov_sobrantes`)
                _MOV_SOBRANTES.append((r, mp4))
                log("En MP4: %s" % mp4)
                r = mp4
            else:
                log("Aviso: no se pudo pasar a MP4 %s (queda el .mov; %s)" % (
                    os.path.basename(r), error_mp4[-200:] or (getattr(p, "stderr", None) or b"").decode(
                        "utf-8", "replace").strip()[-200:] or "el MP4 de antes está abierto"))
        out.append((n, ok, r))
    return out


_MOV_SOBRANTES = []        # [(.mov, .mp4)] que no se pudieron quitar porque algo los leía


def quitar_mov_sobrantes(log=print, espera=20.0):
    """(9-dic) Quita los .mov de plantilla que ya tienen su .mp4 y quedaron porque la revisión en segundo plano los
    tenía abiertos: en la carpeta del evento queda UN archivo por video. Se llama cuando esa revisión ya terminó;
    insiste hasta `espera` segundos. Solo borra un .mov que hizo el programa y cuyo .mp4 existe y pesa."""
    pendientes, _MOV_SOBRANTES[:] = list(_MOV_SOBRANTES), []
    limite = time.time() + espera
    while pendientes:
        quedan = []
        for mov, mp4 in pendientes:
            if not os.path.isfile(mov):
                continue
            if not (os.path.isfile(mp4) and os.path.getsize(mp4) > 1024 * 1024):
                continue                         # sin su MP4 bueno, el .mov es el video: se queda
            try:
                os.remove(mov)
            except OSError:
                quedan.append((mov, mp4))
        pendientes = quedan
        if not pendientes or time.time() > limite:
            break
        time.sleep(1.0)
    for mov, _mp4 in pendientes:
        log("Aviso: %s quedó junto a su MP4 (otro programa lo tiene abierto): es el mismo video, puedes borrarlo." %
            os.path.basename(mov))
    return len(pendientes)


PLANTILLA_TRAILER_2 = "TRAILER PLANTILLA 2"   # (1.9.6) la plantilla del tráiler hecha de «denis y iris» (plantillas_ref)


def solo_plantillas_h():
    """(8-dic noche, la persona: «elimina la 1, la 2 y la 3 de horizontal») ¿En horizontal solo salen las plantillas
    automáticas del programa? (plantilla_ref.SOLO_AUTOMATICAS_H): ni las duraciones de siempre, ni «Denis e Iris»."""
    try:
        import plantilla_ref
        return bool(getattr(plantilla_ref, "SOLO_AUTOMATICAS_H", False))
    except Exception:
        return False


def titulo_plantilla(nombre):
    """Cómo se llama una plantilla en la ventana y en los avisos (automaticas.titulo: «Horizontal 1»…)."""
    try:
        import automaticas
        t = automaticas.titulo(nombre)
    except Exception:
        t = str(nombre or "").title()
    # (23-dic, mejora 2854) «Automático 1», con su tilde, en la tarjeta, la barra, el plan y el juez (ya la llevaba en su página);
    # aquí y no en automaticas.titulo, que da nombre al archivo del video
    if t.startswith("Automatico"):
        import mejoras
        t = t.replace("Automatico", "Automático", 1) if mejoras.activa(2854) else t
    return t


def etiqueta_plantilla(nombre):
    """«Para XV años» / «Para bodas» de una horizontal automática (automaticas.etiqueta); '' si no lleva."""
    try:
        import automaticas
        return automaticas.etiqueta(nombre)
    except Exception:
        return ""


def ordenar_horizontal(est_):
    """(8-dic noche) Con solo_plantillas_h: el estado queda sin la base (la de siempre), sin la Horizontal 2 y sin
    las plantillas horizontales que ya no salen (plantilla_ref.escondida: las que subió la persona; sus carpetas no se
    tocan). Cambia est_ y devuelve si cambió algo (quien llama lo guarda)."""
    if not solo_plantillas_h():
        return False
    claves = ("plantilla_base", "plantilla_trailer", "plantilla2_extra", "plantillas_trailer", "plantillas_largas")
    antes = json.dumps([est_.get(k) for k in claves], default=str)
    try:
        import plantilla_ref
        infos = {p["nombre"]: p for p in plantilla_ref.lista(todas=True)}
        for k in ("plantillas_trailer", "plantillas_largas"):
            est_[k] = [n for n in est_.get(k) or [] if n in infos and not plantilla_ref.escondida(infos[n])]
    except Exception:
        pass
    est_["plantilla_base"], est_["plantilla_trailer"], est_["plantilla2_extra"] = False, 1, False
    return antes != json.dumps([est_.get(k) for k in claves], default=str)


def plantilla_trailer():
    """(1.9.6, la persona: «Plantilla 1 la que haces actualmente y Plantilla 2» = como «denis y iris») 1 = el tráiler
    de siempre (1, 3, 15 y 30 min con las plantillas de DaVinci); 2 = UN tráiler de 2:55 con la música, los cortes,
    los fundidos y las franjas de cine de esa referencia (armar_ref). Solo 2 si la plantilla esta importada."""
    if solo_plantillas_h() or leer_estado().get("plantilla_trailer") != 2:
        return 1
    try:
        import plantilla_ref
        return 2 if any(p["nombre"] == PLANTILLA_TRAILER_2 for p in plantilla_ref.lista(todas=True)) else 1
    except Exception:
        return 1


def plantillas_de_motor(est_=None):
    """(8-dic, la persona: «una plantilla 6 para armar un video de 15 minutos… y la plantilla 7 de 30 minutos; estos
    videos largos llevan voz original de las tomas importantes») {plantilla: versión} de las LARGAS del programa que
    están marcadas en Tráilers › 15-30 min (automaticas.LARGAS: TRAILER PLANTILLA 6 = «15min», 7 = «30min»). No se
    arman como plantilla de huecos (armar_ref): piden esa versión del video largo del programa."""
    est_ = est_ if est_ is not None else leer_estado()
    out = {}
    try:
        import automaticas
        # (18-dic) y la de 1 min (Horizontal 0, automaticas.MOTOR_H), que va con los tráilers
        for n in list(est_.get("plantillas_trailer") or []) + list(est_.get("plantillas_largas") or []):
            v = automaticas.version_larga(n)
            if v in VERSIONES or v in versiones_largas():
                out[n] = v
    except Exception:
        pass
    return out


def versiones_de_plantilla(est_=None):
    """Las versiones del video largo que piden las plantillas LARGAS marcadas, en su orden («15min», «30min»)."""
    pedidas = set(plantillas_de_motor(est_).values())
    return [v for v in VERSIONES + versiones_largas() if v in pedidas]


def plantilla2_extra(est=None):
    """(2-dic, la persona: «no puedo seleccionar ambas cosas, plantilla y el armado») En Horizontal, «Automático» y
    «Con plantilla» marcados a la vez con la Plantilla 2 elegida: salen las duraciones del programa Y ADEMÁS la
    Plantilla 2 como un video más (con su propio nombre, sin ocupar el lugar del de 3 min)."""
    est = est if est is not None else leer_estado()
    if solo_plantillas_h():
        return False
    return est.get("plantilla2_extra") is True and plantilla_trailer() != 2 and est.get("plantilla_base", True) is not False


def base_apagada():
    """(1.9.33, la persona: «no puedo desactivar la plantilla 1») Tráilers: la Plantilla 1 / 2 (los tráilers de
    siempre) se apaga con estado «plantilla_base» = False, pero SOLO cuenta si hay otra plantilla marcada (de tráiler,
    larga o de referencia): sin ninguna, se arma la de siempre."""
    est = leer_estado()
    if solo_plantillas_h():                  # (8-dic noche) sin «la de siempre»: solo las plantillas marcadas
        return True
    if est.get("plantilla_base", True) is not False:
        return False
    return bool(est.get("plantillas_trailer") or est.get("plantillas_largas") or est.get("plantillas_ref"))


def tres_como_referencia():
    """(30-nov, la persona, con «denis y iris»: «te paso la referencia para el armado profesional, necesito esto para
    los armados de 3 minutos») El tráiler de 3 min se arma COMO la referencia (armar_ref con la Plantilla 2: su música,
    sus 77 cortes, fundidos, destellos y franjas de cine; las tomas por lo que muestra y se ve cada plano) en vez de la
    plantilla «TRAILER XV - 3min» de DaVinci. Solo si la Plantilla 2 está.
    (2-dic, la persona: «seleccioné el armado automático y me está dando el de la plantilla») ya NO de fábrica: con
    «Automático» el de 3 min lo edita el programa; la Plantilla 2 sale si se elige en «Con plantilla» (sola o, con las
    dos marcadas, además de las duraciones: plantilla2_extra). Estado «tres_min_referencia» = True lo vuelve a poner."""
    if solo_plantillas_h() or leer_estado().get("tres_min_referencia") is not True:
        return False
    try:
        import plantilla_ref
        return any(p["nombre"] == PLANTILLA_TRAILER_2 for p in plantilla_ref.lista(todas=True))
    except Exception:
        return False


def categoria_plantillas(est=None):
    """(1-dic, 1.9.29) La categoria de plantillas verticales elegida en su pagina («boda» o «xv»); sin elegir, la del
    tipo de evento (XV años -> «xv»; lo demas, «boda»)."""
    est = est if est is not None else leer_estado()
    c = str(est.get("plantillas_categoria") or "").lower()
    if c in ("boda", "xv"):
        return c
    return "xv" if est.get("tipo_evento") == "xv" else "boda"


def preparar_plantillas(log=print, tres_min=False):
    """(1.9.33, la persona: «tarda mucho… ya armó el video y dice que está analizando»; MEDIDO: tras armar el de 15 min,
    la «TRAILER PLANTILLA 2» se releyó 34 min con los detectores nuevos —textos con la IA grande y DaVinci abierto—,
    DaVinci se quedó esperando y luego no respondía: «'NoneType' object is not callable») Las plantillas que van a
    salir se ponen al día (plantilla_ref.al_dia) ANTES de conectar con DaVinci, como paso propio que se ve; al armar
    ya estan al dia (al_dia no hace nada). Lo leido se guarda en su info.json: solo la primera vez tarda."""
    try:                                     # (7-dic) AUTOMATICO 1-3 y PLANTILLA 4 (automaticas.py): una vez
        import automaticas
        automaticas.preparar(log)
        est = leer_estado()                  # (7-dic) y marcadas por defecto, también armando por la API
        if automaticas.marcar_por_defecto(est):
            guardar_estado(est)
            log("Plantillas automáticas (AUTOMATICO 1-3 y TRAILER PLANTILLA 4) marcadas por defecto.")
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudieron preparar las plantillas automáticas (%s)" % ex)
    try:
        elegidas, infos, _fuera = _plantillas_a_armar(leer_estado(), tres_min)
    except Exception as ex:
        log("Aviso: no se pudieron preparar las plantillas (%s)" % ex)
        return
    import plantilla_ref
    pendientes = [n for n in elegidas if n in infos and not plantilla_ref.esta_al_dia(infos[n])]
    if not pendientes:
        return
    log("== Preparando las plantillas ==")
    for k, n in enumerate(pendientes, 1):
        rutas.revisar_parada()
        log("Preparando la plantilla «%s» (%d de %d): sus cortes, textos y color con los detectores nuevos…"
            % (n, k, len(pendientes)))
        t0 = time.time()
        try:
            plantilla_ref.al_dia(infos[n], log)
        except Exception as ex:
            log("Aviso: plantilla «%s» sin poner al día (%s)" % (n, ex))
        log("  plantilla «%s» lista para armar en %d s." % (n, time.time() - t0))


def plan_ventana(log=print, avance=None):
    """(3-dic, la persona: «no debe estar trabado, todo concurrente»; MEDIDO en la boda 14-nov, 885 archivos:
    receta.plan_ventana tarda 21,5 s de Python puro y corría en un hilo DE LA VENTANA: el candado de Python (GIL)
    trababa las animaciones 1-2 s mientras el preanálisis terminaba — los «La ventana se trabó» con la pila en
    qapp.exec). «Qué entra al video» se calcula en el proceso aparte (trabajo_aparte) y solo vuelve el resultado."""
    import importlib.util
    try:
        with open(am._cache_ruta(), encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        return None
    if not j.get("items"):
        return None
    spec = importlib.util.spec_from_file_location("receta", rutas.codigo("receta.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.plan_ventana({"items": j.get("items") or [], "fecha": j.get("fecha")},
                            leer_estado().get("tipo_evento", "xv"))


# (9-dic, mejora 102, la persona: «mejora las plantillas para que se arme en segundos». MEDIDO en la boda 27-nov:
# de los 3,2 min de armar AUTOMATICO 1 + Horizontal 1 y 2, 117 s eran medir el temblor de las tomas elegidas —33 y
# 84 s—, y poner cada plantilla en DaVinci, 5-15 s) El plan de las plantillas (plan_adelantado: sus tomas, el temblor,
# los lentos y el encuadre) corre en SU proceso desde que el armado empieza, A LA VEZ que DaVinci abre, carga el media
# pool y arma los videos largos; lo que mide queda guardado (estabilizar.json, que ahora se junta entre procesos) y al
# llegar a las plantillas el armado lo encuentra hecho y solo pone. Si aún no acabó, se le espera (es trabajo que
# igual había que hacer); si falla, el armado mide como antes. Si el plan ya se hizo esperando «Empezar», tarda
# segundos. Interruptor 102.
_PLAN_A_LA_VEZ = {"hilo": None, "t0": 0.0}


def _plan_a_la_vez(log, el_juez=False):
    """el_juez: queda por armar algo que pasa antes por _juez_de_corrido (no solo lo que faltaba de un armado cortado)."""
    try:
        import mejoras
        import trabajo_aparte
        if not mejoras.activa(102) or os.environ.get("TRAILER_PLAN_VISTA") == "1" \
                or not trabajo_aparte.disponible("plan_adelantado"):
            return
        nombres, _infos, _fuera = _plantillas_a_armar(leer_estado(), tres_como_referencia())
        if not nombres:
            return
    except Exception:
        return

    if not os.environ.get("TRAILER_PLAN_FICHA"):   # (9-dic, mejora 103) la ficha de ESTE armado: el plan previo que
        os.environ["TRAILER_PLAN_FICHA"] = "%d-%d" % (os.getpid(), int(time.time()))   # hace el ayudante vale aquí
    # (23-dic, mejora 2702; MEDIDO en el armado real del XV 19-dic: el plan de la Horizontal 1 corrió aquí, 24 s, otra vez
    # al llegar el juez, 36 s, y otra en su primera vuelta) si el juez va a mirar las tomas antes de armar, el plan lo hace
    # él, una vez y ya con el análisis completo; aquí, solo cuando no va a correr
    try:
        if el_juez and mejoras.activa(2702) and _juez_al_empezar():
            return
    except Exception:
        pass

    def hacer():
        try:
            trabajo_aparte.correr_y_esperar("plan_adelantado", {}, log)
        except BaseException:                    # cancelado (rutas.Detenido) o no se pudo: el armado mide como antes
            pass
    hilo = threading.Thread(target=hacer, name="plan_a_la_vez", daemon=True)
    _PLAN_A_LA_VEZ.update(hilo=hilo, t0=time.time())
    hilo.start()
    log("El plan de %d plantilla%s (sus tomas y el temblor) se hace a la vez que DaVinci abre y arma lo demás." % (
        len(nombres), "" if len(nombres) == 1 else "s"))


def _esperar_plan(log):
    hilo, _PLAN_A_LA_VEZ["hilo"] = _PLAN_A_LA_VEZ.get("hilo"), None
    if hilo is None:
        return
    t = time.time()
    while hilo.is_alive() and not rutas.PARAR.is_set():
        hilo.join(1.0)
    if time.time() - t >= 1.0:
        log("Plan de las plantillas: faltaban %.0f s (iba a la vez desde hace %.0f s)." % (
            time.time() - t, time.time() - _PLAN_A_LA_VEZ["t0"]))


def plan_adelantado(log=print, avance=None, juez=False, a_la_vista=False, todas=False):
    """(8-dic, la persona: «planifica los espacios para que el armado solo se ponga y listo, por eso es una plantilla
    solo de poner y renderizar» y «igual aplica el plan para las verticales, así es más fácil de armar») EL PLAN HECHO
    ANTES: con el material ya analizado y esperando «Empezar», el plan de CADA plantilla marcada (verticales y
    horizontales) se hace ya, sin DaVinci y en el proceso aparte: sus tomas, el temblor de cada una, las de cámara
    lenta y el encuadre. Todo lo que eso mide queda guardado (MEDIDO en la boda del 27-nov: el temblor, 3-7 s por
    vertical y 30 s por horizontal la primera vez, 0 s la segunda), así que el armado lo encuentra hecho y solo pone.
    Las LARGAS del programa (Horizontal 3 y 4) se planean en 0,8 s al armar: no hace falta. No analiza nada (lee lo
    analizado), no renombra ni saca capturas (eso es del armado). Devuelve {plantilla: {planos, tomas, s}} o None.
    juez: (22-dic, mejora 2547) en la sala de espera, además, el juez mira las tomas elegidas (_juez_adelantado).
    a_la_vista: (mejora 2621) la página del armado está delante: cada cuadro que mira el juez se le dice también.
    todas: (28-dic, mejora 3200) y después, las tomas de TODAS las demás plantillas y videos del programa (_juez_de_todas)."""
    import copy
    try:
        with open(am._cache_ruta(), encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        return None
    if not j.get("items"):
        return None
    import armar_ref
    import mejoras
    import plantilla_ref
    analisis = {"items": j.get("items") or [], "fecha": j.get("fecha")}
    est_ = leer_estado()
    tipo = est_.get("tipo_evento", "xv")
    nombres, infos, _fuera = _plantillas_a_armar(est_, tres_como_referencia())
    _tanda_musica(_nombre_evento(est_.get("evento_manual") or "", None, con_fecha(analisis), tipo), tipo)
    try:
        armar_ref.reiniciar_variedad()           # como el armado: cada plantilla con tomas distintas a las otras
    except Exception:
        pass

    def callado(*_a, **_k):
        return None
    out = {}

    def planear(info):
        """El plan de una plantilla como lo hace el armado, con lo que mide: (info con sus cortes, tomas elegidas)."""
        info = copy.deepcopy(info)
        if mejoras.activa(2642):
            # (23-dic; VISTO en el armado real del XV 19-dic, con Música cristiana: aquí se planeaba con la canción de la
            # plantilla —43 planos— y el armado, con la que de verdad suena —47, otros cortes—: 14 de sus 38 planos
            # llegaron a la línea sin que el juez los hubiera mirado) lo mismo, tal cual, que hace armar_ref.armar
            info, _falta, elegidas, _final, _g = armar_ref.musica_y_tomas(info, analisis, tipo,
                                                                          float(info.get("fps") or 30.0), callado)
        else:
            try:
                falta = armar_ref._musica_que_falta(info, tipo, callado)
                if falta and not falta.get("completa"):
                    info = armar_ref._cortes_al_golpe(info, falta, float(info.get("fps") or 30.0), callado)
            except Exception:
                pass
            elegidas, _final = armar_ref.elegir_tomas(analisis, info, tipo, callado)
        _est, medidas = armar_ref._medir_temblor(elegidas, info, callado)
        lentos = armar_ref._elegir_lentos(elegidas, info, medidas)
        try:
            armar_ref._medir_vertical(elegidas, info, lentos, analisis, tipo, callado)
        except Exception:
            pass
        return info, elegidas

    def contar(n, info, elegidas, t0, como):
        """Lo que salió del plan de una plantilla: para quien lo pidió y, la primera vez, al registro."""
        nueva = n not in out
        out[n] = {"planos": len(info.get("planos") or []),
                  "tomas": len({(e[0] or {}).get("ruta") for e in elegidas}), "s": round(time.time() - t0, 1)}
        if nueva:
            log("Plan adelantado de «%s»: %d planos con %d tomas, %s en %.0f s (el armado ya solo pone)." % (
                titulo_plantilla(n), out[n]["planos"], out[n]["tomas"], como, out[n]["s"]))

    def planear_con_el_juez(info):
        t0 = time.time()
        r = planear(info)
        if del_juez:
            contar(info.get("nombre"), r[0], r[1], t0, "vistas por el juez")
        return r
    # (23-dic, mejora 2702) con la persona esperando el armado, el plan se hace solo en la vuelta del juez, que es el que
    # vale; en la sala de espera, donde nadie espera, antes también: si pulsa «Empezar» a media revisión, ya está medido
    del_juez = bool(juez and a_la_vista and mejoras.activa(2702) and _juez_de_cuadros())

    if juez:                                     # (22-dic, mejora 2576) las voces, antes que el plan y el juez: al armar
        try:                                     # ya no se esperan ni cambian el plan que el juez miró
            import escenas_ia
            escenas_ia.escuchar_antes(analisis["items"], log, avance, a_la_vista)
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("Las voces no se pudieron escuchar antes de armar (%s): se escuchan al armar." % ex)
    listas = []
    for k, n in enumerate(nombres):
        info = infos.get(n)
        try:
            if not info or not plantilla_ref.esta_al_dia(info):
                continue                         # sin preparar todavía: el armado la prepara y la planea
        except Exception:
            continue
        listas.append(n)
        if del_juez:
            continue
        if avance:
            avance(int(100 * k / max(1, len(nombres))), "Plan de %s" % titulo_plantilla(n))
        t0 = time.time()
        try:
            info, elegidas = planear(info)
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("Plan adelantado de «%s»: no se pudo (%s); lo hace el armado." % (titulo_plantilla(n), ex))
            continue
        contar(n, info, elegidas, t0, "medido")
    if juez:
        try:
            hechos = _juez_adelantado(analisis, est_, tipo, [(n, infos[n]) for n in listas], planear_con_el_juez, log,
                                      avance, a_la_vista)
            if hechos is not None:
                out["juez"] = hechos
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("El juez no pudo adelantar su revisión (%s): la hace el armado." % ex)
    try:
        if not (juez and a_la_vista and mejoras.activa(2887)):       # (24-dic) con la persona esperando el armado, no: en la espera
            estructuras_del_resto(analisis, tipo, set(nombres), log,
                                  ESTRUCTURAS_ARMANDO_S if a_la_vista and mejoras.activa(2702) else ESTRUCTURAS_TOPE_S)
    except rutas.Detenido:
        raise
    except Exception:
        pass
    if juez and not a_la_vista:
        if avance:
            avance(100, "las demas")                 # (lo marcado ya está: la sala de espera deja de contar; lo que sigue, callado)
        n = _describir_fotos(analisis["items"], log)
        if n:
            out["fotos"] = n
    if todas and juez and not a_la_vista and mejoras.activa(3200):
        try:
            out["todas"] = _juez_de_todas(analisis, est_, tipo, planear, log)
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("Las demás plantillas no se pudieron dejar miradas (%s): las mira cada armado." % ex)
    return out or None


def _describir_fotos(items, log=print):
    """(29-dic, mejora 3240; la persona: «que cada foto diga qué está pasando y por qué sirve») La IA grande mira las fotos que nadie ha
    mirado (fotos_ia.mirar), callado: en la sala de espera o con el evento ya terminado. Si los archivos ya llevaban sus metadatos (el
    evento se armó antes), se ponen al día ahora; si no, los escribe el armado, una sola vez. Devuelve cuántas miró."""
    try:
        import fotos_ia
        import miradas_ia
        n = fotos_ia.mirar(items, log)
        try:
            n += miradas_ia.mirar(items, log)
        except rutas.Detenido:
            raise
        except Exception as ex:
            log("No se pudo ver quién mira a quién en las fotos (%s)." % ex)
        if n:
            am.fotos_descritas(BASE, items, log)
        return n
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Las fotos no se pudieron describir ahora (%s): sigue la frase de antes." % ex)
        return 0


JUEZ_TODAS = "juez_todas.json"
JUEZ_TODAS_VUELTAS = 4             # MEDIDO en la boda 62: con una sola, la de 15 y la de 30 min aún pedían 21 y 42 cuadros
JUEZ_TODAS_POCO = 15               # si desde que se planeó una el juez ha aprendido menos que esto, su plan sigue valiendo


def _lo_que_se_puede_armar(analisis, est_):
    """(mejora 3200) [(clave, videos del programa, verticales, [(plantilla, info)])] de todo lo que se le puede pedir a este evento, cada cosa
    ella sola (como lo pide la persona: una plantilla hoy y otra mañana): los videos del programa primero, luego las horizontales y al final
    las verticales, que solo cuentan si hay tomas de pie."""
    import armar_ref
    import plantilla_ref
    hay_v = any(armar_ref.solo_vertical(i) for i in analisis.get("items") or [])
    prog, hor, ver = [], [], []
    for info in plantilla_ref.lista(todas=True):
        n = info.get("nombre")
        if not n or plantilla_ref.escondida(info):
            continue
        if info.get("motor"):
            if info["motor"] in VERSIONES + versiones_largas():
                prog.append((info["motor"], [info["motor"]], [], []))
            continue
        es_v = bool(info.get("vertical", True))
        if es_v and not hay_v:
            continue
        try:
            if not plantilla_ref.esta_al_dia(info):
                continue
        except Exception:
            continue
        (ver if es_v else hor).append((n, [], [], [(n, info)]))
    if hay_v and est_.get("versiones_vertical") is not None:
        ver.insert(0, ("VERTICAL 1min", [], ["1min"], []))
    return prog + hor + ver


def _juez_de_todas(analisis, est_, tipo, planear, log=print):
    """(28-dic, mejora 3200; la persona: «si hay metadatos y armo la 1, y luego quiero armar la 3 horizontal, listo, no debe volver a
    analizar») El juez mira de una vez las tomas de cada plantilla que se le puede pedir a este evento, no solo de las marcadas. Lo que mira
    queda en su memoria y viaja con el material (bóveda), así que ninguna espera después. Lo que ve en una cambia el plan de las de antes, así que
    se repasan hasta que ninguna pide nada. En JUEZ_TODAS queda la firma de cada una (el material, la versión y la plantilla) y cuánto sabía
    el juez entonces: lo que no ha cambiado no se repite. Si la persona empieza un armado, para, y lo mirado se queda. Devuelve {clave: cuadros nuevos}."""
    import hashlib
    import juez_plan
    import musica_propia
    base, evento = _firma_base_estructura(analisis, tipo), _nombre_evento(est_.get("evento_manual") or "", None, con_fecha(analisis), tipo)
    ruta = os.path.join(rutas.ANALISIS, JUEZ_TODAS)
    try:
        with open(ruta, encoding="utf-8") as f:
            hechas = json.load(f)
    except (OSError, ValueError):
        hechas = {}
    previo = os.path.join(rutas.ANALISIS, "plan_previo.json")         # (es el de lo marcado: lo enseña «Qué entra al video»)
    try:
        with open(previo, "rb") as f:
            guardado = f.read()
    except OSError:
        guardado = None
    out, t0, al_empezar = {}, time.time(), juez_plan.mirados()
    try:
        todo = _lo_que_se_puede_armar(analisis, est_)
        for _vuelta in range(JUEZ_TODAS_VUELTAS):
            corrio = False
            for clave, hor, ver, plantillas in todo:
                firma = hashlib.sha1((base + clave + json.dumps([i.get("planos") for _n, i in plantillas], default=str)).encode("utf-8")).hexdigest()
                era = hechas.get(clave)
                if isinstance(era, list) and era[0] == firma and juez_plan.sabe() - era[1] < JUEZ_TODAS_POCO:
                    continue
                rutas.revisar_parada()
                musica_propia.tanda(hor + ver + [n for n, _i in plantillas], evento)
                antes = juez_plan.mirados()
                if _juez_adelantado(analisis, est_, tipo, plantillas, planear, lambda *_a, **_k: None, None, False, (hor, ver)) is None:
                    return out                       # el juez está apagado, o no pudo mirar: otra vez será
                corrio = True
                out[clave] = out.get(clave, 0) + juez_plan.mirados() - antes
                hechas[clave] = [firma, juez_plan.sabe()]
                with open(ruta + ".parte", "w", encoding="utf-8") as f:
                    json.dump(hechas, f, ensure_ascii=False)
                os.replace(ruta + ".parte", ruta)
            if not corrio:
                break
    finally:
        if guardado is not None:
            with open(previo, "wb") as f:
                f.write(guardado)
        if out:
            log("Las demás plantillas ya están miradas: %d, con %d cuadros nuevos en %.0f s. Ninguna espera al armarla." % (
                len(out), juez_plan.mirados() - al_empezar, time.time() - t0))
    if out:
        boveda_tras_armar(log)                       # y viaja con el material: ni otra PC ni un «Borrar caché» lo vuelven a mirar
    return out


JUEZ_VUELTAS = 4               # (2547) las veces que el juez repite el plan en la espera, como mucho
JUEZ_VUELTAS_MAX = 12          # (2707) …y hasta estas mientras el plan siga eligiendo tomas que no ha mirado
JUEZ_MIRADAS = 5               # (2813) las veces que solo mira lo elegido y el plan se rehace, antes de buscar recambios…
JUEZ_MIRADAS_MIN = (25, 12)    # …o hasta que el plan nuevo pide menos cuadros que estos (un video del programa, las plantillas)
JUEZ_ENTERAS = 3               # (2813) después, las vueltas enteras (con recambios), como mucho: MEDIDO en la boda 62, con 5 se
#                                miraban 171 cuadros más contando el armado y quedaban los mismos planos malos
JUEZ_BASTA = 40                # (2813) y una que pide menos que esto es la última: lo que falte lo mira el armado
JUEZ_DE_MAS_S = 150.0          # (2707) con la persona esperando el armado, lo más que dura lo que pase de JUEZ_VUELTAS


def _juez_de_cuadros():
    """¿Está encendido el juez que mira el plan antes de armar (_juez_adelantado)?"""
    import mejoras
    return mejoras.activa(2547) and mejoras.activa(2525) and os.environ.get("TRAILER_JUEZ_CUADROS") != "0"


JUEZ_AVIVA_S = 40.0            # (2814) cada cuánto se le dice a la IA grande que no salga de la tarjeta durante la revisión


def _aviva_la_grande(seguir):
    """(23-dic, mejora 2814) Mientras dura la revisión, cada JUEZ_AVIVA_S una pregunta vacía al servidor de la IA grande: cuenta
    como uso y no gasta tarjeta. Solo si ya está puesta (no la enciende). seguir: threading.Event que la acaba."""
    import vision_ia
    while not seguir.wait(JUEZ_AVIVA_S):
        try:
            if vision_ia._ya_cargada():
                vision_ia._pedir_uno("/api/generate", {"model": vision_ia.MODELO_GEMMA, "prompt": ""}, timeout=10.0,
                                     base=vision_ia.url_gemma())
        except Exception:
            pass


def _del_programa(version, vertical):
    """«30min» -> «30 min» (y «1 min vertical»): el video del programa como lo dice la página."""
    n = re.sub(r"^(\d+)min$", r"\1 min", str(version)).replace("pelicula", "Película")
    return n + (" vertical" if vertical else "")


def _juez_adelantado(analisis, est_, tipo, plantillas, planear, log=print, avance=None, a_la_vista=False, videos=None):
    """(22-dic, mejora 2547; la persona: «sigue mejorando… su rendimiento de análisis y juez». MEDIDO en el XV 13-dic: con
    un evento nuevo el juez de cuadros mira 250-400 cuadros por video, 4-6 min de cada armado) EL JUEZ EN LA SALA DE
    ESPERA: con el plan ya hecho, repite el plan de lo que se va a armar —los videos del programa pedidos y cada
    plantilla— con los motores del juez encendidos (TRAILER_JUEZ_CUADROS=1), que si no encuentra nada nuevo que mirar ni
    se encienden. Todo queda en su memoria (juez_cuadros.json) y el armado lo encuentra mirado. En su proceso aparte
    (trabajo_aparte, plan_adelantado); si la persona empieza, para y lo mirado queda guardado. Devuelve los cuadros
    nuevos que miró, o None si está apagado."""
    if not _juez_de_cuadros():
        return None
    import armar_ref
    import juez_plan
    import mejoras
    pedidas, verticales = videos if videos is not None else _versiones_pedidas(est_)      # (3200) videos: otros que los pedidos
    t0, cuenta = time.time(), {"hechos": 0, "dicho": 0.0}
    ensayo = _con_fotos_de_ensayo(analisis)      # (2707) sin fotos ni capturas todavía
    hasta_el_final = mejoras.activa(2707)
    quietos = {}                                 # (2707) lo que ya no pide nada: {qué: la memoria con que se planeó}

    def callado(*_a, **_k):
        return None

    def mirados(n, de):
        # `de` crece con cada tanda (los recambios de lo que rechaza): se dice lo hecho, no un porcentaje que retrocede
        cuenta["hechos"] += 1
        if avance and time.time() - cuenta["dicho"] >= 1.0:
            cuenta["dicho"] = time.time()
            avance(int(100 * n / max(1, de)), "juez %d" % cuenta["hechos"])

    def toca(que):
        """(2707) ¿Puede haber cambiado su plan? No, si no pidió nada y desde entonces nadie ha mirado nada más."""
        quietos[que + "|va"] = juez_plan.sabe()
        return not hasta_el_final or quietos.get(que) != quietos[que + "|va"]

    def hecho(que):
        antes_ = quietos.pop(que + "|va")
        quietos[que] = antes_ if juez_plan.sabe() == antes_ else None

    # (23-dic, mejora 2825; VISTO en la boda 62: 68 minutos y nadie sabía de qué video) qué video se planea y en qué vuelta,
    # a la página del armado: el orden es este mismo
    dichos = [_del_programa(v, False) for v in pedidas] + [_del_programa(v, True) for v in verticales] + [
        titulo_plantilla(n) for n, _i in plantillas]
    va = {"vuelta": 0}

    def a_la_pagina(k):
        if a_la_vista and mejoras.activa(2825):
            log("  @juez videos | " + json.dumps({"todos": dichos, "k": k, "v": va["vuelta"]}, ensure_ascii=False))

    def una_vuelta(partes=("horizontal", "vertical", "plantillas")):
        va["vuelta"] += 1
        for formato, versiones in (("horizontal", pedidas), ("vertical", verticales)):
            if versiones and formato in partes and toca(formato):
                a_la_pagina(0 if formato == "horizontal" else len(pedidas))
                rutas.revisar_parada()
                try:
                    plan_previo(ensayo, callado, solo=versiones, tipo_evento=tipo, evento=est_.get("evento_manual") or "",
                                verticales=bool(est_.get("usar_verticales", True)), formato=formato)
                except Exception as ex:
                    log("El juez, antes de armar: %s no se pudo planear (%s)." % (" y ".join(versiones), ex))
                hecho(formato)
        if not plantillas or "plantillas" not in partes or not toca("plantillas"):
            return
        armar_ref.reiniciar_variedad()           # como el armado
        for j, (n, info) in enumerate(plantillas):
            a_la_pagina(len(pedidas) + len(verticales) + j)
            rutas.revisar_parada()
            try:
                planear(info)
            except Exception as ex:
                log("El juez, antes de armar: %s no se pudo planear (%s)." % (titulo_plantilla(n), ex))
        hecho("plantillas")

    def mirar_lo_elegido():
        """(23-dic, mejora 2813; MEDIDO en la boda 62 con un juez que ya sabe la respuesta: de los 1.120 cuadros de la primera
        vuelta del de 30 min, 497 eran de planos elegidos; los demás, de recambios para un plan que en la vuelta siguiente ya
        era otro) Primero solo se miran los planos elegidos y el plan se rehace sin lo que salió malo, hasta que casi no pide
        nada nuevo; los recambios se buscan después, en las vueltas de siempre. De uno en uno —el largo, el vertical, las
        plantillas—: así el que sigue ya sabe lo que vio el de antes y no cambia con él."""
        juez_plan.SOLO_MIRA[0] = True
        try:
            for parte, hay in (("horizontal", pedidas), ("vertical", verticales), ("plantillas", plantillas)):
                for vez in range(JUEZ_MIRADAS if hay else 0):
                    n0 = juez_plan.mirados()
                    una_vuelta((parte,))
                    nuevos = juez_plan.mirados() - n0
                    if not nuevos and not vez:
                        return                       # todo visto ya (un evento que se rearma): directo a las de siempre
                    if nuevos < JUEZ_MIRADAS_MIN[parte == "plantillas"]:
                        break
        finally:
            juez_plan.SOLO_MIRA[0] = False
            quietos.clear()

    sabidos_de_cuadros = juez_plan.mirados       # (en su memoria van también lo que se movió y la vista ligera)
    al_empezar = sabidos_de_cuadros()
    juez_plan.FALTAN.clear()                         # lo que diga al final es de esta revisión
    juez_plan.SIN_MIRAR.clear()
    antes = os.environ.get("TRAILER_JUEZ_CUADROS")
    os.environ["TRAILER_JUEZ_CUADROS"] = "1"
    juez_plan.AVANCE[0], juez_plan.EN_ESPERA[0] = mirados, True
    import threading
    acaba = threading.Event()
    if mejoras.activa(2814):
        threading.Thread(target=_aviva_la_grande, args=(acaba,), daemon=True).start()
    dice = getattr(juez_plan, "DICE", None)          # (22-dic, mejora 2621) «juez cuadro | {…}»: lo que mira, a la
    if dice is not None and a_la_vista:              # página; en la sala de espera no (solo llenaría el registro)
        dice[0] = log
    try:
        # con lo mirado en una vuelta el plan elige otros trozos: otra vuelta, hasta que no pida nada nuevo
        # (23-dic, mejora 2707; MEDIDO en seco con la parte de cuadros malos del XV 19-dic, 21 %) con 4 vueltas aún no
        # había acabado: 9 de los 31 planos del 1 min se armaban sin que nadie los hubiera mirado (en su armado de
        # verdad salieron 3 s de techo). A la séptima, ninguno: tres vueltas y 12 cuadros más
        t_mas = None
        if mejoras.activa(2813):
            mirar_lo_elegido()
        for vuelta in range(JUEZ_ENTERAS if mejoras.activa(2813) else JUEZ_VUELTAS_MAX if hasta_el_final else JUEZ_VUELTAS):
            if vuelta >= JUEZ_VUELTAS and a_la_vista:
                t_mas = t_mas or time.time()
                if time.time() - t_mas > JUEZ_DE_MAS_S:
                    break
            sabidos, n0 = juez_plan.sabe(), juez_plan.mirados()
            una_vuelta()
            if juez_plan.sabe() == sabidos or (mejoras.activa(2813) and juez_plan.mirados() - n0 < JUEZ_BASTA):
                break
        try:                                         # (24-dic, mejora 2893) y las tomas del dron, con su propia pregunta
            import video_dron
            video_dron.mirar_antes(analisis, tipo, log)
        except Exception as ex:
            log("El juez, antes de armar: las tomas de dron, sin mirar (%s)." % ex)
    finally:
        acaba.set()
        juez_plan.AVANCE[0], juez_plan.EN_ESPERA[0] = None, False
        if dice is not None:
            dice[0] = None
        if antes is None:
            os.environ.pop("TRAILER_JUEZ_CUADROS", None)
        else:
            os.environ["TRAILER_JUEZ_CUADROS"] = antes
        juez_plan._guardar_memoria()
    # (22-dic, VISTO en una prueba: la persona había movido la carpeta de los videos y el juez dijo «revisó 1084 cuadros
    # nuevos» sin haber visto ninguno) se cuenta lo que contestó, no lo que se le pidió; y si faltan archivos, se dice
    vistos = max(0, sabidos_de_cuadros() - al_empezar)
    if vistos:
        log("El juez revisó antes de armar %d cuadros nuevos en %.0f s: el armado ya los encuentra mirados." % (
            vistos, time.time() - t0))
    # (2601) el avance ya solo cuenta lo que miró de verdad; lo que pidió y no pudo mirar, y por qué, lo sabe el juez
    falta = juez_plan.no_miro(vistos)
    if falta:
        log("Aviso: al juez le quedaron cuadros sin mirar antes de armar: %s." % falta)
    return vistos if vistos or not falta else None


_JUEZ_ANTES = {"id": None}


def _juez_al_empezar():
    """¿Le toca al juez mirar las tomas de este armado antes de conectar con DaVinci (_juez_de_corrido)? Una vez por
    armado, con la IA grande instalada y el proceso aparte disponible."""
    import mejoras
    import trabajo_aparte
    import vision_ia
    este = getattr(rutas, "_armado_id", None)
    return bool(este is not None and _JUEZ_ANTES["id"] != este and mejoras.activa(2558) and _juez_de_cuadros()
                and os.environ.get("TRAILER_PLAN_VISTA") != "1" and trabajo_aparte.disponible("plan_adelantado")
                and vision_ia.gemma_instalada())


def _juez_de_corrido(log):
    """(22-dic, mejora 2558; VISTO en el armado del XV 19-dic, analizado y armado de una vez: sin sala de espera, el juez
    miró cada video con su línea ya abierta en DaVinci: 1,3 s por cuadro en el de 1 min, 1,6 en el vertical y 7,6 en la
    plantilla, media hora) Lo mismo que hace la sala de espera (plan_adelantado con el juez, en su proceso aparte), al
    empezar a armar: las tomas de TODO lo que se va a armar, de una vez, mientras DaVinci abre y antes de conectar con
    él. MEDIDO en seco con el XV 13-dic (el de 1 min y la Horizontal 1): 290 cuadros aquí y 0 al armar, en vez de 208 al
    armar; si la espera ya lo había hecho, 9 s, que DaVinci tarda igual en abrir. Una vez por armado (el vertical y las
    plantillas ya lo encuentran). Devuelve los cuadros nuevos que miró, o None."""
    try:
        import juez_plan
        import trabajo_aparte
        if not _juez_al_empezar():
            return None
        _JUEZ_ANTES["id"] = rutas._armado_id
    except Exception:
        return None
    t0 = time.time()
    _esperar_plan(log)                           # el de las plantillas, que iba a la vez: lo que midió ya está guardado
    log("El juez mira las tomas elegidas mientras DaVinci abre (lo ya mirado no se repite).")
    juez_plan.cerrar_clip()                      # el CLIP de este proceso deja su sitio; la grande, si sigue puesta del
    #                                              análisis, la usa el ayudante tal cual (vision_ia._ya_cargada)
    dicho, res = [time.time()], None

    def cuenta(_p, texto):
        if str(texto).startswith("juez ") and time.time() - dicho[0] >= 20.0:
            dicho[0] = time.time()
            log("  el juez lleva %s cuadros." % str(texto)[5:])
    try:
        hecho, res = trabajo_aparte.correr_y_esperar("plan_adelantado", {"juez": True, "a_la_vista": True}, log,
                                                    avance=cuenta)
        res = res if hecho else None
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: el juez no pudo mirar antes de armar (%s): mira mientras arma, como antes." % ex)
    if not juez_plan._MEM["nueva"]:              # lo que miró el ayudante está en el disco: aquí se vuelve a leer
        juez_plan._MEM.update(cuadros=None, pesos=None)
    if not juez_plan._FOTOS["nueva"]:
        juez_plan._FOTOS["d"] = None
    nuevos = (res or {}).get("juez")
    if nuevos == 0:
        log("El juez ya había revisado las tomas de este armado (%.0f s en comprobarlo)." % (time.time() - t0))
    return nuevos


ESTRUCTURAS_TOPE_S = 120.0         # como mucho, de fondo, en las plantillas que no están marcadas
ESTRUCTURAS_ARMANDO_S = 15.0       # (2702) y con la persona esperando el armado; las que falten, la próxima vez


def estructuras_del_resto(analisis, tipo, ya=(), log=print, tope=ESTRUCTURAS_TOPE_S):
    """(21-dic, mejora 2391; la persona: «dentro de los metadatos puedes hacer la estructura de todas las plantillas
    horizontales y verticales para que ya solo lo lea el programa… ya deben de estar listas») Tras el plan de las
    marcadas, el de las DEMÁS plantillas que le sirven a este evento (las verticales solo si hay tomas verticales; las del
    programa —Horizontal 0, 3, 4, 5 y 6— van en «VIDEOS DEL PROGRAMA»): solo elegir las tomas (MEDIDO: 1,5 s cada una con
    el plan previo ya hecho), cada una por su cuenta, y su estructura queda en la bóveda (armar_ref.SOLO_ESTRUCTURA: no
    toca usos_plantillas.json ni mide temblor). Devuelve cuántas dejó."""
    import copy
    try:
        import mejoras
        if not mejoras.activa(2391):
            return 0
    except Exception:
        return 0
    import armar_ref
    import plantilla_ref
    items = analisis.get("items") or []
    hay_vertical = any(armar_ref.solo_vertical(i) for i in items)

    def callado(*_a, **_k):
        return None
    t0, hechas, iguales = time.time(), 0, 0
    guardadas, base = {}, None
    try:
        if mejoras.activa(2486):        # (mejora 2486) lo ya guardado con la misma firma no se vuelve a planear
            import boveda
            guardadas = boveda.estructuras([r for r in rutas.fuentes() if os.path.isdir(r)])
            base = _firma_base_estructura(analisis, tipo)
    except Exception:
        guardadas, base = {}, None
    armar_ref.SOLO_ESTRUCTURA = True
    import juez_plan
    juez_plan.SIN_MOTORES[0] = mejoras.activa(2887)      # (24-dic, MEDIDO: 25 s con la persona esperando el armado, por UNA)
    try:
        for info in plantilla_ref.lista(todas=True):
            n = info.get("nombre")
            if not n or n in ya or info.get("motor") or plantilla_ref.escondida(info):
                continue
            if info.get("vertical", True) and not hay_vertical:
                continue
            if time.time() - t0 > tope:
                break
            try:
                if not plantilla_ref.esta_al_dia(info):
                    continue
                firma = _firma_estructura(base, info) if base else None
                if firma and (guardadas.get(n) or {}).get("firma") == firma:
                    iguales += 1                 # (mejora 2486) nada cambió: se queda la guardada
                    continue
                armar_ref.reiniciar_variedad()
                armar_ref.FIRMA_ESTRUCTURA = firma
                try:
                    armar_ref.elegir_tomas(analisis, copy.deepcopy(info), tipo, callado)
                finally:
                    armar_ref.FIRMA_ESTRUCTURA = None
                hechas += 1
            except rutas.Detenido:
                raise
            except Exception:
                continue
    finally:
        armar_ref.SOLO_ESTRUCTURA = juez_plan.SIN_MOTORES[0] = False
        try:
            armar_ref.reiniciar_variedad()
        except Exception:
            pass
    if hechas:
        log("Estructura de %d plantilla%s más, lista en los metadatos del evento (%.0f s)." % (
            hechas, "" if hechas == 1 else "s", time.time() - t0))
    if iguales:
        log("Estructura de %d plantilla%s sin cambios: se usa la guardada (mismo material, plantilla y opciones)."
            % (iguales, "" if iguales == 1 else "s"))
    return hechas


def _firma_base_estructura(analisis, tipo):
    """(21-dic, mejora 2486; «100 mejoras de análisis y metadatos», n.º 86) Lo que, si cambia, cambia el plan de una
    plantilla: el material (cada archivo con su momento, si está fuera y sus cortes), el tipo de evento, la versión del
    programa y las mejoras apagadas. Antes la estructura de las plantillas no marcadas se guardaba pero se volvía a
    planear en cada armado (1,5 s cada una)."""
    import hashlib
    h = hashlib.sha1()
    for it in sorted(analisis.get("items") or [], key=lambda i: str(i.get("nombre") or "")):
        h.update(json.dumps([it.get("nombre"), it.get("tipo"), it.get("momento"), bool(it.get("descartar")),
                             it.get("usar"), it.get("dur")], ensure_ascii=False, default=str).encode("utf-8"))
    try:
        import mejoras
        apagadas = mejoras.apagadas()             # «9 (…), 84 (…)»: las que no van como de fábrica
    except Exception:
        apagadas = ""
    h.update(json.dumps([tipo, _version_programa(), apagadas], default=str).encode("utf-8"))
    return h.hexdigest()


def _version_programa():
    try:
        with open(os.path.join(rutas.CONFIG_PROG, "version.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return "?"


def _firma_estructura(base, info):
    """La firma de una plantilla en este evento: la del material y las opciones más la de la plantilla misma."""
    import hashlib
    try:
        return hashlib.sha1((base + json.dumps(info, sort_keys=True, ensure_ascii=False, default=str))
                            .encode("utf-8")).hexdigest()
    except Exception:
        return None


def plantillas_al_dia(log=print, avance=None):
    """(1.9.33, la persona: «no entiendo qué piensas 40 minutos si ya lo armaste») En segundo plano, al abrir el
    programa (proceso aparte: trabajo_aparte): las plantillas que saldrían se ponen al día con los detectores de hoy,
    para que ningun armado tenga que esperarlo. Devuelve cuantas faltaban."""
    try:
        import plantilla_ref
        elegidas, infos, _ = _plantillas_a_armar(leer_estado(), tres_como_referencia())
        faltan = [n for n in elegidas if n in infos and not plantilla_ref.esta_al_dia(infos[n])]
    except Exception as ex:
        log("Aviso: plantillas al día: %s" % ex)
        return 0
    if faltan:
        preparar_plantillas(log, tres_min=tres_como_referencia())
    return len(faltan)


def _verticales_marcadas(est_):
    """(8-dic) Las plantillas verticales marcadas que SÍ salen: sin las escondidas (plantilla_ref.escondida: hoy todas
    menos AUTOMATICO 1-3), aunque sigan marcadas de antes."""
    marcadas = list(est_.get("plantillas_ref") or [])
    if not marcadas:
        return marcadas
    try:
        import plantilla_ref
        infos = {p["nombre"]: p for p in plantilla_ref.lista(todas=True)}
        return [n for n in marcadas if not plantilla_ref.escondida(infos.get(n))]
    except Exception:
        return marcadas


def _de_otra_categoria(elegidas, verticales, infos, cat):
    """(5-dic, la persona: «pulsé todas las plantillas verticales, no armó ninguna»: eran BODA y la categoría guardada,
    «xv») Las verticales marcadas de la otra categoría quedan fuera SOLO si hay marcadas de la categoría elegida: lo
    marcado a mano nunca se quita entero."""
    import plantilla_ref
    # (7-dic) AUTOMATICO 1-3 (automaticas.py) son de los dos tipos: nunca quedan fuera
    # (24-dic) ni las referencias que sube la persona: valen para cualquier tema
    vert = [n for n in elegidas if n in verticales and n in infos and not plantilla_ref.de_las_dos(infos[n])]
    fuera = [n for n in vert if plantilla_ref.categoria(infos[n]) != cat]
    return fuera if len(fuera) < len(vert) else []


def lleva_captions(est, nombre):
    """(27-dic, mejora 3102; la persona: «agrega motion graphics a las plantillas») ¿Esa plantilla lleva los textos en movimiento? Todas, menos la que la
    persona apague («captions_sin»). Sin la mejora, solo las encendidas a mano («captions_plantillas»)."""
    est = est or {}
    if rutas.mejora(3102):
        return nombre not in (est.get("captions_sin") or [])
    return nombre in (est.get("captions_plantillas") or [])


def _plantillas_a_armar(est_, tres_min=False):
    """Las plantillas que salen en este armado: ([nombres], {nombre: info}, [las de la otra categoria])."""
    import plantilla_ref
    elegidas = _verticales_marcadas(est_)
    if plantilla_trailer() == 2 or tres_min or plantilla2_extra(est_):
        if PLANTILLA_TRAILER_2 in elegidas:
            elegidas.remove(PLANTILLA_TRAILER_2)
        elegidas.insert(0, PLANTILLA_TRAILER_2)
    for n in (est_.get("plantillas_trailer") or []) + (est_.get("plantillas_largas") or []):
        if n not in elegidas:
            elegidas.append(n)
    de_motor = plantillas_de_motor(est_)        # (8-dic) las LARGAS del programa salen por las versiones, no por aquí
    elegidas = [n for n in elegidas if n not in de_motor]
    infos = {p["nombre"]: p for p in plantilla_ref.lista(todas=True)}
    cat = categoria_plantillas(est_)
    verticales = set(est_.get("plantillas_ref") or [])
    fuera = _de_otra_categoria(elegidas, verticales, infos, cat)
    return [n for n in elegidas if n not in fuera], infos, fuera


def _versiones_pedidas(est_):
    """Los videos del programa que salen en este armado: ([horizontales], [verticales])."""
    de_motor = set(plantillas_de_motor(est_).values())
    return ([v for v in VERSIONES + versiones_largas()
             if v in (de_motor if base_apagada() else de_motor | set(est_.get("versiones") or []))],
            [v for v in VERSIONES if v in (est_.get("versiones_vertical") or [])])


def _tanda_musica(evento, tipo="xv", adelanto=True):
    """(23-dic, mejora 2494) Qué videos salen en este armado y en qué orden, para que cada uno estrene canciones igual al
    planear en la sala de espera que al armar (musica_propia.tanda). adelanto: con las de los videos del programa ya
    calculadas (sin planearlos: son las de su plantilla), que las plantillas se planean antes y tienen que contarlas."""
    try:
        import musica_propia
        est_ = leer_estado()
        pedidas, verticales = _versiones_pedidas(est_)
        musica_propia.tanda(pedidas + verticales + _plantillas_a_armar(est_, tres_como_referencia())[0], evento)
        if adelanto:
            with open(os.path.join(rutas.RECURSOS, "plantillas_marcadores.json"), encoding="utf-8") as f:
                tls = {t.GetName(): t for t in _ResolveFalso(json.load(f)).tls}
            for v in dict.fromkeys(pedidas + verticales):
                tl = tls.get("TRAILER XV - %s" % v.replace("45min", "30min"))
                if tl is not None and tl.GetTrackCount("audio"):          # (la película elige las suyas por capítulo)
                    musica_propia.tramos_ritmo(tl, float(tl.GetSetting("timelineFrameRate") or 24.0), tipo, [], video=v)
    except Exception:
        pass


def _sin_fotos_en_lo_pedido():
    """(8-dic) ¿Solo salen plantillas VERTICALES? Ninguna lleva fotos (la persona, 7-dic: «tampoco acepta fotos»):
    las capturas para la intro sobran. Solo para el armado de solo plantillas (sin versiones del programa)."""
    try:
        nombres, infos, _ = _plantillas_a_armar(leer_estado())
        return bool(nombres) and all((infos.get(n) or {}).get("vertical") for n in nombres)
    except Exception:
        return False


def armar_plantillas_ref(evento, tipo_evento, log=print, tres_min=False, hechas=None):
    """(18-nov) Las plantillas de referencia elegidas en Material (estado plantillas_ref): una linea por cada una
    (armar_ref.armar), con su render en cola. Devuelve sus etiquetas («PLANTILLA 1»...) para renderizar.
    (30-nov) tres_min: el tráiler de 3 min con la Plantilla 2 (tres_como_referencia), como «VIDEO FINAL 3 MIN»."""
    est_ = leer_estado()
    elegidas = _verticales_marcadas(est_)
    # (1.9.6) Tráilers > Plantilla 2: el tráiler como «denis y iris»; (2-dic) o además de las duraciones
    p2_extra = plantilla2_extra(est_) and not tres_min
    if plantilla_trailer() == 2 or tres_min or p2_extra:
        if PLANTILLA_TRAILER_2 in elegidas:
            elegidas.remove(PLANTILLA_TRAILER_2)
        elegidas.insert(0, PLANTILLA_TRAILER_2)
    # (26-nov) Tráilers > «Tus plantillas de tráiler»: las que la persona subio y dejo marcadas (plantillas_trailer)
    for n in (est_.get("plantillas_trailer") or []) + (est_.get("plantillas_largas") or []):   # (30-nov) y las de 15-30 min
        if n not in elegidas:
            elegidas.append(n)
    de_motor = plantillas_de_motor(est_)        # (8-dic) TRAILER PLANTILLA 6 / 7: ya salieron como 15 / 30 min
    elegidas = [n for n in elegidas if n not in de_motor]
    if not elegidas or not evento:
        return []
    import plantilla_ref
    import armar_ref
    _esperar_plan(log)                       # (9-dic, mejora 102) el plan que iba a la vez: lo medido ya está guardado
    try:                                     # (1.8.7) cada plantilla con tomas distintas a las otras
        armar_ref.reiniciar_variedad()
    except Exception:
        pass
    infos = {p["nombre"]: p for p in plantilla_ref.lista(todas=True)}
    # (1-dic, 1.9.29) de las verticales marcadas, solo las de la categoria elegida en su pagina (XV o Boda)
    cat = categoria_plantillas(est_)
    verticales = set(est_.get("plantillas_ref") or [])
    fuera = _de_otra_categoria(elegidas, verticales, infos, cat)
    if fuera:
        log("Plantillas de %s: no salen las de la otra categoría (%s)." % ("XV años" if cat == "xv" else "boda",
                                                                        ", ".join(fuera)))
        elegidas = [n for n in elegidas if n not in fuera]
        if not elegidas:
            return []
    # (19-nov, visto en la Plantilla 1: un plano de suelo y sillas) am.leer_ultimo() es el RESUMEN de la ventana: sin la
    # «vista» de cada medio segundo el planificador no aplicaba NINGUN filtro por tramo (enfoque, temblor, lo que vio
    # la IA): las 45 tomas de la boda salian sin medidas. El analisis completo, como el resto del armado.
    try:
        with open(am._cache_ruta(), encoding="utf-8") as f:
            j = json.load(f)
        analisis = {"items": j.get("items") or [], "fecha": j.get("fecha")}
    except (OSError, ValueError):
        analisis = am.leer_ultimo()
    analisis = con_fecha(analisis)           # (3-dic) la fecha que escribió la persona manda
    log("== Plantillas: %s ==" % ", ".join(elegidas))
    try:                                     # (1.9.41) para el nombre de cada archivo (rutas.nombre_entrega)
        est_e = leer_estado()
        ve = est_e.setdefault("versiones_entrega", {})
        largas = set(est_.get("plantillas_largas") or [])
        ve["plantillas"] = [{"n": n, "vertical": bool((infos.get(n) or {}).get("vertical", True)),
                             "largo": n in largas or float((infos.get(n) or {}).get("dur") or 0) >= 60 * rutas.LARGO_DESDE_MIN}
                            for n in elegidas if n in infos
                            and not (n == PLANTILLA_TRAILER_2 and (tres_min or plantilla_trailer() == 2))]
        guardar_estado(est_e)
    except Exception as ex:
        log("Aviso: nombres de las plantillas sin contar (%s)" % ex)
    etiquetas = []
    # (12-dic, VISTO con probar_en_seco en la boda del 27-nov: 87 videos, ninguno vertical) una plantilla vertical solo
    # se arma con tomas verticales (armar_ref.solo_vertical): sin ninguna, se salta con su porqué en vez de reventar en
    # armar_ref y, si eran todas, acabar en «DaVinci se cerró armando las plantillas»
    try:                                     # (24-dic) en un «Otro» lo acostado entra recortado a lo importante
        import otro
        sin_verticales = not otro.es(tipo_evento) and not any(
            armar_ref.solo_vertical(i) for i in (analisis or {}).get("items") or [])
    except Exception:
        sin_verticales = False
    saltadas = set()
    usar_proyecto_evento(evento)             # (1.9.39) en el proyecto del evento, con las versiones
    with CANDADO:
        r = conectar_resolve(log)
        p = r.GetProjectManager().GetCurrentProject()
        for n in elegidas:
            if n not in infos:
                log("AVISO: la plantilla «%s» ya no está; se salta." % n)
                continue
            if sin_verticales and (infos.get(n) or {}).get("vertical", True):
                log("AVISO: «%s» es vertical y este evento no tiene ningún video vertical (las verticales solo usan "
                    "tomas verticales): se salta." % n)
                saltadas.add(n)
                continue
            if (hechas or {}).get(n):            # (1.9.40) armada antes del corte: ya esta en el proyecto
                log("La plantilla «%s» ya estaba armada antes del corte." % n)
                etiquetas.append(hechas[n])
                continue
            for intento in (1, 2, 3):
              try:
                # (19-nov, la persona: «todas las plantillas tienen que estar en esa misma carpeta para no perder el
                # orden... plantilla 1, plantilla 2... con las fechas»): junto a los demas videos del evento,
                # EVENTO TERMINADO - <evento>/VIDEO TERMINADO/PLANTILLA 1 VERTICAL - 2026-11-15.mp4 (y su .drp en
                # PLANTILLAS DE LOS VIDEOS, como los demas: preparar_edicion)
                destino = rutas.videos_terminados(evento)
                infos[n] = plantilla_ref.al_dia(infos[n], log)      # (1.9.10) leída con el detector de hoy
                # (1.9.33) DaVinci pudo cerrarse o dejar de responder mientras tanto: se vuelve a conectar
                if intento > 1 or not _resolve_vivo(r, p):
                    if intento > 1:              # (2-dic) tras un fallo, conexión NUEVA (la de antes era del DaVinci caído)
                        _CONEXION["r"] = None
                    r = conectar_resolve(log)
                    p = r.GetProjectManager().GetCurrentProject()
                etiquetas.append(rutas.etiqueta_de(armar_ref.armar(
                    r, p, infos[n], evento, analisis, destino, tipo_evento, log,
                    nombre_archivo=rutas.nombre_entrega("%s - 3min" % evento)    # (1.9.41) «TRAILER FINAL ANA»
                    if n == PLANTILLA_TRAILER_2 and not p2_extra else None,   # (1.9.6; 30-nov: el de 3 min;
                    # 2-dic: como video de más, con su nombre de plantilla, para no pisar el de 3 min del programa)
                    nombre_xv=est_.get("nombre_xv") or "", frase=est_.get("frase") or "",
                    con_texto=est_.get("plantillas_texto", True) is not False,
                    con_destellos=est_.get("plantillas_destellos", True) is not False,
                    con_fundidos=est_.get("plantillas_fundidos", True) is not False,
                    # (2-dic) «Poner captions» en la tarjeta de la plantilla (si no trae los suyos)
                    con_captions=lleva_captions(est_, n))))
                try:                             # (1.9.40) guardada en DaVinci y anotada: un corte ya no la pierde
                    rutas.guardar_proyecto(r.GetProjectManager())
                    _anotar_en("plantillas", etiquetas[-1], sub=n)
                except Exception:
                    pass
                break
              except Exception as ex:
                # (1.9.33) «'NoneType' object is not callable» = DaVinci ya no contestaba: otra vez, conectando de nuevo
                # (1.9.46, VISTO el 2-dic con DaVinci 21.2.1 recien actualizado: se cerro DOS veces seguidas y la
                # plantilla quedo sin armar) hasta 3 veces, dandole unos segundos para levantarse
                if intento < 3 and ("NoneType" in str(ex) or "no puso los planos" in str(ex)):
                    log("DaVinci dejó de responder armando «%s»: me conecto de nuevo y lo intento otra vez (%d de 3)."
                        % (n, intento + 1))
                    time.sleep(6)
                    continue
                log("AVISO: no se pudo armar la plantilla «%s» (%s)" % (n, ex))
                break
    if not etiquetas and any(n in infos and n not in saltadas for n in elegidas):
        # (1.9.46) antes salia «Terminado: 0 de 0 videos» como si nada: que se vea que fallo (y se puede continuar)
        raise RuntimeError("DaVinci se cerró armando las plantillas y no salió ninguna. Vuelve a pulsar ▶: sigue "
                           "donde se quedó.")
    return etiquetas


def armar_video_dron(evento, tipo_evento, log=print, hecha=None):
    """(17-dic, mejora 2350; la persona: «si hay tomas con dron, después de armar los videos haz un video de las tomas
    con dron de 30 segundos o 1 minuto con las mejores tomas y ponle música») Con los videos ya armados, el VIDEO DRON
    (armado/video_dron.py): una línea más del evento con lo mejor del dron sobre una épica del estilo, de 15 a 30 s: los
    momentos más bonitos y distintos, al compás y con zoom animado, y su render en cola. Sin dron (o con muy poco), nada.
    Devuelve [su etiqueta] o []. hecha: la etiqueta si ya se armó antes de un corte (no se rehace)."""
    if not evento:
        return []
    import video_dron
    if not video_dron.activo():
        return []
    if hecha:
        log("%s - %s ya estaba armada antes del corte." % (evento, video_dron.NOMBRE))
        return [hecha]
    try:                                     # el análisis completo (con la «vista» de cada medio segundo), como las plantillas
        with open(am._cache_ruta(), encoding="utf-8") as f:
            j = json.load(f)
        analisis = {"items": j.get("items") or [], "fecha": j.get("fecha")}
    except (OSError, ValueError):
        analisis = am.leer_ultimo()
    if not video_dron.tomas((analisis or {}).get("items")):
        return []
    analisis = con_fecha(analisis)
    import armar_ref
    _esperar_plan(log)
    plan = armar_ref.planificador(analisis, tipo_evento)
    # (la persona: «el video de dron es solo si hay videos con dron; si no, no se hace») y que sigan en su carpeta: con
    # las tomas movidas la línea salía vacía (VISTO en la prueba del 17-dic)
    drones = [v for v in plan.vids if v.get("tipo") == "dron" and os.path.isfile(v.get("ruta") or "")]
    if not drones:
        log("Video de dron: las tomas de dron ya no están en su carpeta: no sale.")
        return []
    # (la persona, al ver las pruebas: «de 15 a 30 segundos», «no tomas cortadas de la misma toma», «más tomas bonitas
    # y que siga el ritmo de la música») los momentos más bonitos y distintos, al compás (video_dron.repartir)
    dur, reparto = video_dron.repartir(plan, drones, log, video_dron.aperturas(drones))
    if not dur:
        log("Video de dron: %s: no sale." % reparto)
        return []
    info = video_dron.preparar(tipo_evento, dur, log)
    if not info:
        return []
    video_dron.cortes(info, reparto, log)
    # la ventana agrega su fila al leer «se arma tambien el VIDEO DRON» (trailer_xv._versiones_vista)
    n_t = len({p["ruta"] for p in info.get("dron_tomas") or []})
    log("Hay %d toma%s de dron que se ve%s bien: se arma tambien el VIDEO DRON de %.0f s, %d momentos al compás con "
        "zoom, con «%s»." % (n_t, "" if n_t == 1 else "s", "" if n_t == 1 else "n", float(info.get("dur") or 0),
                             sum(1 for p in info.get("dron_tomas") or [] if not p.get("rampa")),
                             os.path.splitext(info.get("cancion") or "")[0]))
    usar_proyecto_evento(evento)
    with CANDADO:
        r = conectar_resolve(log)
        p = r.GetProjectManager().GetCurrentProject()
        for intento in (1, 2, 3):
            try:
                if intento > 1 or not _resolve_vivo(r, p):
                    if intento > 1:
                        _CONEXION["r"] = None
                    r = conectar_resolve(log)
                    p = r.GetProjectManager().GetCurrentProject()
                est_d = leer_estado()           # (mejora 2501) el nombre y la fecha de su apertura y su tarjeta final
                linea = armar_ref.armar(r, p, info, evento, analisis, rutas.videos_terminados(evento), tipo_evento, log,
                                        nombre_archivo=rutas.nombre_entrega("%s - %s" % (evento, video_dron.NOMBRE)),
                                        con_texto=False, con_destellos=False, con_fundidos=True, con_captions=False,
                                        nombre_xv=est_d.get("nombre_xv") or "", frase=est_d.get("frase") or "",
                                        fecha_lugar=est_d.get("fecha_lugar") or "")
                et = rutas.etiqueta_de(linea)
                try:
                    rutas.guardar_proyecto(r.GetProjectManager())
                    _anotar_en("plantillas", et, sub=video_dron.NOMBRE)
                except Exception:
                    pass
                return [et]
            except Exception as ex:
                if intento < 3 and ("NoneType" in str(ex) or "no puso los planos" in str(ex)):
                    log("DaVinci dejó de responder armando el video de dron: me conecto de nuevo (%d de 3)." % (intento + 1))
                    time.sleep(6)
                    continue
                log("AVISO: no se pudo armar el video de dron (%s)" % ex)
                return []
    return []


def _resolve_vivo(r, p):
    """(1.9.33) ¿DaVinci sigue contestando? (con la conexion caida sus metodos son None)."""
    try:
        return p is not None and callable(getattr(p, "GetName", None)) and p.GetName() is not None
    except Exception:
        return False


@_con_turno("armado")
def armar_todo(log, avance=None, render=True, vertical=None, horizontal=True, continuar=False, **op):
    """(18-nov) _armar_todo con el vigia de DaVinci: si DaVinci se congela (no responde y no hace nada 15 s) el vigia
    lo cierra y se arma otra vez desde el principio (el analisis ya esta guardado: solo se repite lo de DaVinci).
    (1.9.40) continuar=True: sigue el armado que quedo a medias (armado_en_curso.json), saltando lo ya hecho."""
    import licencia                         # (1.9.19) sin licencia activa en esta computadora no se arma nada
    licencia.exigir()
    pend = leer_pendiente() if continuar else None
    if pend:
        log("== Continúa el armado de %s donde se quedó (%s) ==" % (pend.get("evento") or "este evento",
                                                                    pend.get("etapa") or "al empezar"))
    else:
        try:
            guardar = json.loads(json.dumps(dict(op, render=render, vertical=vertical, horizontal=horizontal),
                                            default=str))
        except Exception:
            guardar = {"render": render, "vertical": vertical, "horizontal": horizontal}
        _anotar(op=guardar, etapa="analizando el material", evento=op.get("evento") or None,
                inicio=time.strftime("%Y-%m-%d %H:%M"))
    import vigia_davinci
    # (8-dic, mejora 1) si el programa abre DaVinci para este armado, lo abre SIN ventana (media pool hasta 6 veces más
    # rápido); si ya estaba abierto (la persona trabajando en él) se queda como está
    rutas.DAVINCI_SIN_VENTANA["si"] = not vigia_davinci.abierto() or davinci_sin_ventana_abierto()
    rutas.marcar_armando(True)
    if rutas.DAVINCI_SIN_VENTANA["si"] and os.environ.get("TRAILER_DAVINCI_SIN_VENTANA", "1") != "0":
        log("DaVinci trabaja sin ventana mientras arma (más rápido); al terminar se abre a la vista.")
    try:                                    # (8-dic) la fuga de memoria de video del escritorio de Windows: avisar ya
        import vision_ia
        vision_ia.aviso_dwm(log)
        vision_ia.aviso_memoria(log)        # (mejora 65) y si la tarjeta ya va llena, ANTES de empezar y no a medias
    except Exception:
        pass
    try:                                    # (18-nov) programas pesados fuera (con la X, nunca a la fuerza): la IA y el
        import liberar                      # render iban hasta 4 veces mas lentos con la memoria de video llena
        liberar.cerrar(log)
        liberar.ARMANDO["si"] = True        # (3-dic) solo ahora DaVinci y lo pesado suben a ALTA
        liberar.al_abrir(log)               # (23-nov) Google y Claude fuera del todo + prioridad alta a los motores
        liberar.seguir_prioridad()          # (2-dic) y lo que se abra despues (ffmpeg, IA, DaVinci), cada 20 s
    except Exception as ex:
        log("Aviso: no se pudieron cerrar los programas pesados (%s)" % ex)
    try:
        res = vigia_davinci.reintentar(
            # (2-dic, VISTO: la línea de 30 min colgó y luego tumbó a DaVinci; con 2 intentos el armado acabó en error
        # aunque la 1 y la 15 min ya estaban hechas) 4 intentos: cada uno sigue donde se quedó (versión por versión)
        lambda: _armar_todo(log, avance, render, vertical, horizontal, **dict(op)), "armado", veces=4, log=log,
            tope=None)
    finally:
        _CONTINUA["activo"] = False
        try:
            import liberar
            liberar.ARMANDO["si"] = False
            liberar.parar_prioridad()
        except Exception:
            pass
        rutas.DAVINCI_SIN_VENTANA["si"] = False
        rutas.marcar_armando(False)
        if not rutas.PARAR.is_set():         # (8-dic, mejora 1) DaVinci a la vista, en la línea, como siempre
            try:
                davinci_con_ventana(log)
            except Exception as ex:
                log("Aviso: no pude abrir DaVinci con ventana al terminar (%s)." % ex)
    olvidar_pendiente()                      # (1.9.40) termino bien: nada queda a medias
    return res


def _armar_todo(log, avance=None, render=True, vertical=None, horizontal=True, **op):
    """El boton Play: analiza, arma las versiones en DaVinci, renderiza, masteriza el audio y mide la imagen.
    op["solo"] = versiones del formato horizontal (None = todas); horizontal=False = ninguna.
    vertical = ["1min", ...] versiones del formato vertical (9:16; lo horizontal, recortado); None o [] = ninguna.
    avance(pct, texto). Devuelve {"evento", "videos": [(nombre, ok, ruta)], "carpeta", "avisos": [lo que el formato
    vertical no pudo armar]}. Las lineas quedan en DaVinci, editables (ver renderizar_editado y guardar_editable)."""
    def paso(pct, texto):
        if avance:
            avance(pct, texto)
    # (1.8.2, la persona: «solo plantillas 1, 2, 3, 4») ni versiones horizontales ni verticales y si plantillas de
    # referencia elegidas: solo se arman esas (antes salian tambien las 4 versiones del programa)
    rutas._armado_id = time.time()           # (23-nov) un solo respaldo del proyecto por armado (build_trailers)
    pend = leer_pendiente() or {}            # (1.9.40) lo que ya quedo hecho antes de un corte (o del vigia)
    pases_hechos = list(pend.get("pases") or [])
    # (2-dic) también con solo versiones sueltas ya armadas (build_trailers anota cada una): el proyecto del evento
    # no se rehace y esas versiones se saltan
    _CONTINUA["activo"] = bool(pases_hechos or pend.get("plantillas") or pend.get("renderizadas")
                               or pend.get("versiones"))
    am.SIN_METADATOS["si"] = _CONTINUA["activo"]      # (2-dic) al continuar no se reescriben los metadatos
    try:                                     # (8-dic noche) horizontal: solo las automáticas que quedan marcadas
        est_h = leer_estado()
        if ordenar_horizontal(est_h):
            guardar_estado(est_h)
    except Exception as ex:
        log("Aviso: no pude poner en orden las plantillas horizontales (%s)" % ex)
    trailer_2 = plantilla_trailer() == 2    # (1.9.6) Tráilers > Plantilla 2: ese tráiler EN LUGAR de 1/3/15/30 min
    tres_min = False
    if base_apagada():
        # (1.9.33, la persona: «no puedo desactivar la plantilla 1») la Plantilla 1 (o 2) apagada en Tráilers: solo
        # salen sus plantillas propias marcadas (y lo vertical)
        trailer_2 = horizontal = False
        log("Sin la Plantilla 1 ni la 2: solo tus plantillas marcadas.")
    elif trailer_2:
        horizontal = False
        log("Tráiler con la Plantilla 2 (como «denis y iris»: su música, cortes, fundidos y franjas de cine).")
    elif horizontal and tres_como_referencia():
        # (30-nov) el de 3 min sale como la referencia profesional; las demas versiones, con sus plantillas de DaVinci
        quiero = list(op.get("solo") or VERSIONES)
        if "3min" in quiero:
            tres_min = True
            quiero.remove("3min")
            op["solo"] = quiero
            if not quiero:
                horizontal = False
            log("El tráiler de 3 min se arma como la referencia profesional («denis y iris»: su música, cortes, "
                "fundidos y franjas de cine).")
    # (8-dic, la persona: «una plantilla 6 para armar un video de 15 minutos… y la plantilla 7 de 30 minutos; estos
    # videos largos llevan voz original de las tomas importantes») marcadas en Tráilers › 15-30 min, piden esa versión
    # del video largo del programa (aunque «Automático» esté apagado o no lleve esa duración) y SIEMPRE con la voz
    de_motor = plantillas_de_motor()
    if de_motor:
        todas_v = VERSIONES + versiones_largas()
        largas_v = [v for v in todas_v if v in set(de_motor.values())]
        if not horizontal:
            horizontal, op["solo"] = True, list(largas_v)
        elif op.get("solo"):
            op["solo"] = [v for v in todas_v if v in set(op["solo"]) | set(largas_v)]
        elif [v for v in largas_v if v not in VERSIONES]:   # (mejoras 2001 y 2390) «todas» (solo = None) no lleva la
            op["solo"] = list(VERSIONES) + [v for v in largas_v if v not in VERSIONES]   # película ni el de 45: se piden
        if isinstance(op.get("voz"), dict):
            op["voz"] = dict(op["voz"], **dict.fromkeys(largas_v, True))
        for n in sorted(de_motor):
            if de_motor[n] == PELICULA:
                log("«%s» = la película del programa: dura lo que dé el material (10-20 min), una canción por "
                    "capítulo, los momentos en vivo con su voz y ninguna foto después de la intro." % titulo_plantilla(n))
                continue
            if de_motor[n] == "1min":               # (18-dic) la Horizontal 0
                log("«%s» = el video de 1 min del programa: intro de fotos, su canción y la fiesta al final%s."
                    % (titulo_plantilla(n), "" if _vertical_solo_elegido() else
                       " (y su vertical 9:16 con la misma música)"))
                continue
            log("«%s» = el video de %s min del programa: momentos en vivo completos con su voz original, piano y "
                "luego la música de fiesta." % (titulo_plantilla(n), de_motor[n].replace("min", "")))
    if horizontal and not trailer_2 and not tres_min and plantilla2_extra():
        log("Además de las duraciones, sale la Plantilla 2 («Denis e Iris») como un video más.")
    solo_ref =not horizontal and not vertical and (bool(leer_estado().get("plantillas_ref")) or trailer_2 or tres_min
                                                   or bool(leer_estado().get("plantillas_trailer")) or bool(leer_estado().get("plantillas_largas")))
    pases = [] if solo_ref else ([("horizontal", op.get("solo"))] if horizontal or not vertical else [])
    if vertical:
        pases.append(("vertical", [v for v in VERSIONES if v in vertical]))
    # (18-dic, mejora 2375) el VERTICAL 1 min ya no se suma solo al de 1 min horizontal: solo los verticales elegidos
    auto_vertical = op.pop("auto_vertical", True) and not _vertical_solo_elegido()
    est = leer_estado()                      # (19-nov) se rearma: las lineas cambian y los proyectos por video viejos
    est.update({"editando": [], "editando_evento": None, "proyecto_video": None,      # ya no valen hasta el render
                "marcas_ia": {}})
    # (1.9.41) que versiones salen en este armado: si hay dos del mismo tipo (1 y 3 min), su archivo lleva la duracion
    # (rutas.nombre_entrega: «TRAILER FINAL ANA (1 MIN)»); si hay una sola, solo «TRAILER FINAL ANA»
    hz = [] if not any(f == "horizontal" for f, _ in pases) else list(op.get("solo") or VERSIONES)
    est["versiones_entrega"] = {"horizontal": hz + (["3min"] if (tres_min or trailer_2) and "3min" not in hz else []),
                                "vertical": [v for v in VERSIONES if v in (vertical or [])]}
    if est.get("terminado") and est.get("terminado") == est.get("evento"):
        est["terminado"] = ""                # «Editar» / «Renderizar lo editado» vuelven cuando salgan los videos
    guardar_estado(est)
    with SinDormir():                        # una suspension a media render deja el trabajo colgado
        paso(2, "Preparando las plantillas")
        preparar_plantillas(log, tres_min=tres_min)          # (1.9.33) antes de DaVinci, no en pleno armado
        _plan_a_la_vez(log, el_juez=solo_ref or any(         # (9-dic, mejora 102) su plan, mientras DaVinci abre
            "%s %s" % (f, ",".join(s or []) or "todas") not in pases_hechos for f, s in pases))
        paso(3, "Revisando el material")
        evento, etiquetas, pedidas, avisos = None, [], [], []
        if pases_hechos:                         # (1.9.40) lo armado antes del corte ya esta en el proyecto del evento
            evento = pend.get("evento")
            # (25-dic, VISTO probando «Continuar») sin plantillas ni dron por armar, nadie abría el proyecto del evento: se quedaba
            # en el general, sin nada en la cola, y daba «Terminado: 0 de 0 videos»
            usar_proyecto_evento(evento)
            _tanda_musica(evento, adelanto=False)        # las canciones de lo ya armado están anotadas (musica_usos)
            etiquetas, pedidas = list(pend.get("etiquetas") or []), list(pend.get("pedidas") or [])
            avisos = list(pend.get("avisos") or [])
        for n, (formato, solo) in enumerate(pases):
            rutas.revisar_parada()               # (1.6.0) «Cancelar»
            clave_pase = "%s %s" % (formato, ",".join(solo or []) or "todas")
            if clave_pase in pases_hechos:
                log("== %s: ya estaba armado antes del corte; sigue lo que falta ==" % clave_pase)
                if formato == "horizontal" and auto_vertical and not any(f == "vertical" and "1min" in (s or [])
                                                                         for f, s in pases):
                    if _vertical_1min(pedidas):           # (7-dic) el de 1 min, siempre también en vertical
                        pases.append(("vertical", ["1min"]))
                        _entrega_vertical("1min")
                continue
            if formato == "vertical":
                log("== Formato vertical (9:16): lo vertical y lo horizontal recortado a lo importante ==")
                if n:
                    paso(30, "Armando el formato vertical")
            try:
                rep = armar(log, **dict(op, solo=solo, formato=formato))
            except RuntimeError as ex:
                if formato == "vertical" and etiquetas:      # lo horizontal ya quedo armado: no se pierde
                    log("AVISO: %s" % ex)
                    avisos.append(str(ex))
                    continue
                raise
            if not rep or not rep.get("versiones"):
                if formato == "vertical":
                    if etiquetas:
                        log("AVISO: el formato vertical no se armo: falta video.")
                        avisos.append(SIN_VERTICALES)
                        continue
                    raise RuntimeError(SIN_VERTICALES)
                raise RuntimeError("No se armo ninguna version (revisa que haya fotos y videos en el material).")
            evento = evento or rep.get("evento")
            etiquetas += [_etiqueta(v["timeline"]) for v in rep["versiones"]]
            pedidas += [_etiqueta(v["timeline"]).split(" ")[-1] for v in rep["versiones"]]
            if formato == "vertical":            # versiones que se quedaron sin armar por falta de video vertical
                avisos += [a for a in rep.get("avisos") or [] if "no se arma" in a]
            # (29-nov) «Voz original» encendida y nadie habla en el material: se dice al terminar, no solo en el registro
            avisos += [a for a in rep.get("avisos") or [] if "sin voz original" in a and a not in avisos]
            pases_hechos.append(clave_pase)      # (1.9.40) build_trailers ya guardo el proyecto: queda anotado
            _anotar(pases=pases_hechos, evento=evento, etiquetas=etiquetas, pedidas=pedidas, avisos=avisos,
                    etapa="armando en DaVinci (%s)" % formato)
            # (1.5.7, la persona: «si hay videos verticales, automáticamente activas las plantillas verticales de un
            # minuto») aunque no se haya pedido el formato vertical; (7-dic) el de 1 min sale SIEMPRE tambien en vertical
            if formato == "horizontal" and auto_vertical and not any(f == "vertical" and "1min" in (s or [])
                                                                     for f, s in pases):
                de_que = _vertical_1min(pedidas)
                if de_que:
                    log("El de 1 min va en los dos formatos: se arma tambien el VERTICAL 1 min (9:16), con la misma musica: %s."
                        % de_que)               # la ventana agrega su fila al leer «se arma tambien el VERTICAL 1 min»
                    pases.append(("vertical", ["1min"]))
                    _entrega_vertical("1min")
        if solo_ref:                             # (1.8.2) solo plantillas: el analisis y el evento, sin versiones
            rep = armar(log, **dict(op, solo=None, formato="horizontal", solo_analisis=True))
            if not rep:
                raise RuntimeError("No hay material para armar las plantillas.")
            evento = rep.get("evento")
            paso(20, "Armando las plantillas")
        _anotar(etapa="armando las plantillas", evento=evento)
        etiquetas += armar_plantillas_ref(evento, op.get("tipo_evento", "xv"), log, tres_min=tres_min,
                                          hechas=pend.get("plantillas") or {})  # (18-nov; 1.9.40 las ya armadas)
        try:                                     # (mejora 2350) y el VIDEO DRON, si hay dron que se ve bien
            _anotar(etapa="armando el video de dron", evento=evento)
            etiquetas += armar_video_dron(evento, op.get("tipo_evento", "xv"), log,
                                          hecha=(pend.get("plantillas") or {}).get("VIDEO DRON"))
        except Exception as ex:
            log("Aviso: el video de dron no se armó (%s)" % ex)
        if not etiquetas:                        # (5-dic) nada armado: que se diga, no «Terminado: 0 de 0»
            raise RuntimeError("No se armó ningún video: ninguna plantilla ni duración elegida pudo salir.")
        # (8-dic noche, VISTO en la boda del 27-nov con la línea de 15 min: DaVinci 23 s sin contestar al pasar de línea,
        # el vigía lo cerró y la revisión se quedó sin hacer en las 6 líneas —«'NoneType' object is not callable»—; el
        # render salió sin mirar) si DaVinci se cae a media revisión se repite UNA vez con el DaVinci nuevo (el vigía
        # ya espera el triple antes de cortar otra vez)
        for intento_rev in (1, 2):
            try:                                 # (1.9.46) cada linea mirada en DaVinci ANTES de gastar el render
                import revision_previa
                paso(44, "Revisando antes del render")
                revision_previa.revisar(evento, etiquetas, log)
                break
            except Exception as ex:
                if intento_rev == 1 and ("NoneType" in str(ex) or type(ex).__name__ == "Trabado"):
                    log("La revisión antes del render se cortó porque DaVinci se cerró: se abre de nuevo y se repite.")
                    time.sleep(3.0)
                    continue
                log("Aviso: la revisión antes del render no se hizo (%s)" % ex)
                break
        try:                                     # (5-dic) Ajustes > «Optical Flow» y «Super Scale x2» (armado/calidad.py),
            import calidad                       # DESPUÉS de la revisión: con Super Scale cada cuadro tarda el triple
            calidad.aplicar(evento, etiquetas, log)
        except Exception as ex:
            log("Aviso: no se pudo poner la calidad de DaVinci (Optical Flow / Super Scale): %s" % ex)
        _anotar(etapa="renderizando" if render else "terminando", armado_listo=True)
        salida = {"evento": evento, "videos": [], "carpeta": rutas.carpeta_terminado(evento) if evento else rutas.SALIDA,
                  "avisos": avisos}
        if not render:
            boveda_tras_armar(log)
            paso(100, "Armado en DaVinci")
            log("== Terminado: armado en DaVinci, sin renderizar ==")     # (18-nov) el fin de verdad, para avance.py
            return salida
        libre, necesita = espacio_para_render(pedidas)
        if libre < necesita:
            raise RuntimeError("No hay espacio para renderizar: quedan %.1f GB libres y hacen falta unos %.1f GB. "
                               "Las timelines ya quedaron armadas en DaVinci." % (libre, necesita))
        rutas.revisar_parada()               # (1.6.0) «Cancelar»
        paso(45, "Renderizando")
        import renderizar
        ya = _ya_renderizados(leer_pendiente())          # (1.9.40) los que ya salieron antes del corte no se repiten
        hechos_r = {rutas.etiqueta_de(t) for t, _, _ in ya}
        faltan = [e for e in etiquetas if e not in hechos_r]
        if ya:
            log("Ya estaban renderizados antes del corte: %s. Falta%s: %s." % (
                ", ".join(sorted(hechos_r)), "" if len(faltan) == 1 else "n", ", ".join(faltan) or "ninguno"))
        nuevos = renderizar.renderizar(
            log, evento, lambda pct, texto: paso(45 + int(pct * 0.5), texto), faltan) if faltan or not ya else []
        salida["videos"] = ya + list(nuevos or [])
        if etiquetas and not salida["videos"]:           # (25-dic) armados y ninguno salió: que se diga (y se pueda continuar)
            raise RuntimeError("Los videos quedaron armados, pero no salió ninguno. Pulsa «Continuar» para sacarlos.")
        _anotar(etapa="terminando (audio, revisión y plantillas para editar)")
        salida["videos"] = plantillas_a_mp4(salida["videos"], log)      # (19-nov) las de plantilla, en MP4
        marcar_terminado(evento, salida["videos"])
        hojas_de_contacto(evento, salida["videos"], log)                # (1.9.34) los largos, para revisarlos de un vistazo
        paso(97, "Proxies y plantillas para editar")
        preparar_edicion(evento, log, solo=[v[0] for v in salida["videos"] or []])
        renderizar.poner_revision_ia(log, paso)      # (18-nov) la IA reviso mientras se hacian las plantillas
        quitar_mov_sobrantes(log)                    # (9-dic) ya nadie lee el .mov: queda solo el MP4
        salida["videos"] = rutas.ordenar_videos(evento, salida["videos"], log)   # (mejora 2506) en sus carpetas
        abrir_al_terminar(evento, log, solo=[v[0] for v in salida["videos"] or []])   # (1.9.41) de ESTE armado
        boveda_tras_armar(log)
        paso(100, "Listo")
        ok = [v for v in salida["videos"] if v[1]]
        log("== Terminado: %d de %d videos ==" % (len(ok), len(salida["videos"])))
        for v in salida["videos"]:
            motivo = "" if v[1] else (getattr(renderizar, "MOTIVO_FALLO", {}) or {}).get(v[2] if len(v) > 2 else "")
            log("  %s %s%s" % ("OK   " if v[1] else "FALLO", v[2] if len(v) > 2 and v[2] else v[0],
                               (" (%s)" % motivo) if motivo else ""))     # (18-dic) por qué, si se sabe
        return salida


# (25-dic, la persona: «debe funcionar con DaVinci Free y Studio y Premiere Pro, y sin ellos también») Sin DaVinci Studio, todo
# lo de arriba corre igual contra uno de mentira y el video lo hace entrega/motor_propio (editores.poner_modo lo decide)
if os.environ.get("TRAILER_EDITOR", "").strip().lower() == "propio":
    import davinci_virtual
    davinci_virtual.instalar(sys.modules[__name__])

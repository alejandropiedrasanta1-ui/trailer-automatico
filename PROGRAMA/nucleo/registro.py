# -*- coding: utf-8 -*-
"""
registro.py - Registro del programa en archivo (para encontrar bugs despues) y ganchos de errores.

  datos/registro/registro.log todo lo que hace el programa (rota a 1 MB, guarda 3)
  datos/registro/fallo_nativo.log si Python o Qt se caen del todo (faulthandler)
Cualquier excepcion no atrapada (en la ventana o en un hilo) queda en el registro con su traza.
"""
import os
import re
import sys
import time
import logging
import threading
import traceback
import queue
from logging.handlers import RotatingFileHandler, QueueHandler, QueueListener

import rutas

_log = logging.getLogger("trailer")
_fallo = None
# (4-dic, MEDIDO con medir_fluidez: «_linea > logging … flush» paró la ventana 555-690 ms con el disco ocupado) el
# archivo se escribe en el hilo «registro»: quien anota solo deja la línea en una cola. Un error se espera hasta que
# esté en el disco (por si el proceso cae justo después) y al salir (también con os._exit: fin_normal) se vacía la cola
_ESCRITOR = {"cola": None, "hilo": None, "archivo": None}


class _ALaCola(QueueHandler):
    def emit(self, record):
        if _ESCRITOR["hilo"] is None:                   # ya sin el hilo (lo último al salir): directo al archivo
            if _ESCRITOR["archivo"] is not None:
                _ESCRITOR["archivo"].handle(record)
            return
        super().emit(record)
        if record.levelno >= logging.ERROR:
            vaciar(1.0)


def vaciar(espera=2.0):
    """Lo que está en la cola, ya en el archivo (como mucho `espera` segundos)."""
    cola = _ESCRITOR["cola"]
    if cola is None or threading.current_thread().name == "registro":
        return
    fin = time.monotonic() + espera
    while cola.unfinished_tasks and time.monotonic() < fin:
        time.sleep(0.002)


def _parar_escritor():
    hilo = _ESCRITOR["hilo"]
    if hilo is not None:
        vaciar(2.0)                                      # lo de la cola primero (en orden); lo de después, directo
        _ESCRITOR["hilo"] = None
        try:
            hilo.stop()                                  # escribe lo que quedara y termina
        except Exception:
            pass


FALLO_NATIVO_MAX = 512 * 1024
# (4-dic, VISTO en el fallo_nativo.log de la persona: 62 KB de «Windows fatal exception: code 0x8001010d») faulthandler
# anota en Windows TODA excepción del sistema, también las que Windows o Qt atrapan y siguen (COM ocupado, RPC): no son
# caídas. Al reportar se saltan.
NO_FATALES = ("0x8001010d", "0x80010108", "0x80010012", "0x8001010e", "0x40010006", "0x406d1388", "0xe06d7363",
              "0x40080201", "0x80000003")


FIN_NORMAL = "--- fin normal"
_FALLO_F = {"f": None}


def ruta_fallo_nativo(quien="ventana"):
    """Un archivo por proceso (la ventana, el armado, las tareas, el puente MCP): si dos escribieran en el mismo, la pila
    de uno caería bajo la cabecera del otro."""
    nombre = "fallo_nativo.log" if quien == "ventana" else "fallo_nativo_%s.log" % quien
    return os.path.join(os.path.dirname(rutas.REGISTRO), nombre)


def abrir_fallo_nativo(quien):
    """(4-dic) El archivo de caídas para faulthandler, con una cabecera por proceso («=== fecha · versión · quién ·
    pid»): así se sabe CUÁNDO cayó cada pila (faulthandler no pone hora). Si pasa de FALLO_NATIVO_MAX se guarda como .1
    y empieza de nuevo. Al salir por las buenas el proceso anota FIN_NORMAL (fin_normal)."""
    ruta = ruta_fallo_nativo(quien)
    try:
        if os.path.getsize(ruta) > FALLO_NATIVO_MAX:
            os.replace(ruta, ruta + ".1")
    except OSError:
        pass
    f = open(ruta, "a", encoding="utf-8")
    try:
        f.write("\n=== %s · %s · %s · pid %d · %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), rutas.version(), quien,
                                                     os.getpid(), sys.platform))
        f.flush()
    except Exception:
        pass
    if _FALLO_F["f"] is None:
        import atexit
        atexit.register(fin_normal)
    _FALLO_F["f"] = f
    return f


def fin_normal():
    """(4-dic) El proceso termina por las buenas: lo anota en su archivo de caídas. Lo que faulthandler escribió ANTES no
    lo tumbó (VISTO en el de la persona: un «access violation» dentro de otra pila, y el programa siguió): no es caída."""
    vaciar(2.0)                                          # lo último del registro, en el disco antes de salir
    f = _FALLO_F["f"]
    if f is None:
        return
    try:
        f.write("%s · pid %d · %s\n" % (FIN_NORMAL, os.getpid(), time.strftime("%Y-%m-%d %H:%M:%S")))
        f.flush()
    except Exception:
        pass


def fallos_nativos(horas=72, maximo=3):
    """(4-dic, la persona: «mejora el log… que con pasarte el reporte se solucione») Las caídas DE VERDAD del programa
    (Python o Qt muertos: segfault, abort, acceso inválido) de las últimas `horas`, de lo más nuevo a lo más viejo:
    [{"cuando", "quien", "texto"}]. Una por proceso: la ÚLTIMA pila que no sea de las que el sistema atrapa
    (NO_FATALES), y nada de lo anterior a su FIN_NORMAL (siguió vivo); tampoco el proceso que pregunta."""
    import glob
    limite = time.time() - horas * 3600
    out = []
    for ruta in glob.glob(os.path.join(os.path.dirname(rutas.REGISTRO), "fallo_nativo*.log")):
        try:
            with open(ruta, encoding="utf-8", errors="replace") as f:
                lineas = f.read().splitlines()
        except OSError:
            continue
        cab, bloque = None, []

        def cerrar(cab, bloque):
            if not cab or not bloque or cab[2] == os.getpid():
                return
            try:
                t = time.mktime(time.strptime(cab[0], "%Y-%m-%d %H:%M:%S"))
            except ValueError:
                t = 0
            if t < limite:
                return
            fines = [i for i, l in enumerate(bloque) if l.startswith(FIN_NORMAL)]
            al_cerrar = bool(fines)
            if fines:
                bloque = bloque[fines[-1] + 1:]        # lo de antes no lo tumbó: siguió y cerró bien
            # cada pila empieza con «Fatal Python error» o «Windows fatal exception: code 0x…»; solo las de verdad
            pilas, actual = [], []
            for l in bloque:
                if l.startswith(("Fatal Python error", "Windows fatal exception")):
                    if actual:
                        pilas.append(actual)
                    actual = [l]
                elif actual:
                    actual.append(l)
            if actual:
                pilas.append(actual)
            reales = [p for p in pilas if not any(c in p[0].lower() for c in NO_FATALES)]
            if reales:
                out.append({"cuando": cab[0], "quien": cab[1] + (" al cerrar" if al_cerrar else ""),
                            "texto": "\n".join(reales[-1][:60]).strip()})

        for l in lineas:
            if l.startswith("=== "):
                cerrar(cab, bloque)
                partes = [x.strip() for x in l[4:].split("·")]
                try:
                    pid = int(partes[3].split()[-1])
                except (IndexError, ValueError):
                    pid = -1
                cab, bloque = (partes[0], partes[2] if len(partes) > 2 else "?", pid), []
            elif cab:
                bloque.append(l)
        cerrar(cab, bloque)
    out.sort(key=lambda c: c["cuando"], reverse=True)
    return out[:maximo]


def informe_mac(horas=72):
    """(4-dic) En Mac, el último informe de fallo que macOS guardó del programa (~/Library/Logs/DiagnosticReports,
    .ips o .crash) de las últimas `horas`: lo importante (tipo de excepción, señal, el hilo que cayó con sus llamadas).
    '' si no hay o no es Mac."""
    if not getattr(rutas, "ES_MAC", False):
        return ""
    import glob
    import json
    cands = []
    for d in (os.path.expanduser("~/Library/Logs/DiagnosticReports"), "/Library/Logs/DiagnosticReports"):
        for pat in ("TrailerAutomatico*.ips", "TrailerAutomatico*.crash", "Trailer*automatico*.ips", "Python*.ips"):
            cands += glob.glob(os.path.join(d, pat))
    cands = [c for c in set(cands) if os.path.getmtime(c) >= time.time() - horas * 3600]
    if not cands:
        return ""
    ruta = max(cands, key=os.path.getmtime)
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            crudo = f.read()
    except OSError:
        return ""
    cab = "%s (%s)" % (os.path.basename(ruta), time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(ruta))))
    if ruta.endswith(".ips"):
        try:
            primera, _, resto = crudo.partition("\n")
            h, c = json.loads(primera), json.loads(resto)
            exc = c.get("exception") or {}
            lineas = [cab, "Programa: %s %s · %s · %s" % (h.get("app_name") or c.get("procName"), h.get("app_version")
                                                                or "", h.get("os_version") or "", c.get("cpuType") or ""),
                      "Excepción: %s %s %s" % (exc.get("type") or "", exc.get("signal") or "", exc.get("subtype") or ""),
                      "Motivo: %s" % json.dumps(c.get("termination") or {}, ensure_ascii=False)[:300]]
            imgs = c.get("usedImages") or []
            for k, hilo in enumerate(c.get("threads") or []):
                if not hilo.get("triggered"):
                    continue
                lineas.append("Hilo que cayó (%s):" % (hilo.get("name") or hilo.get("queue") or k))
                for fr in (hilo.get("frames") or [])[:25]:
                    i = fr.get("imageIndex")
                    img = imgs[i].get("name", "?") if isinstance(i, int) and i < len(imgs) else "?"
                    lineas.append("  %s  %s" % (img, fr.get("symbol") or hex(fr.get("imageOffset") or 0)))
            return "\n".join(lineas)
        except Exception:
            pass
    return cab + "\n" + "\n".join(crudo.splitlines()[:80])


def preparar():
    """Llamar una sola vez al arrancar."""
    global _fallo
    os.makedirs(os.path.dirname(rutas.REGISTRO), exist_ok=True)
    if sys.stdout is None:                 # .exe sin consola: print() no debe romper nada
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    if not _log.handlers:
        h = RotatingFileHandler(rutas.REGISTRO, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S"))
        cola = queue.Queue()
        hilo = QueueListener(cola, h)
        hilo.start()
        try:
            hilo._thread.name = "registro"
        except Exception:
            pass
        _ESCRITOR.update(cola=cola, hilo=hilo, archivo=h)
        import atexit
        atexit.register(_parar_escritor)
        _log.addHandler(_ALaCola(cola))
        _log.addHandler(_Contador(logging.ERROR))
        _log.setLevel(logging.INFO)
    try:
        import faulthandler
        quien = next((a.lstrip("-") for a in sys.argv[1:3] if a in ("--trabajo", "--tarea", "--mcp")), "ventana")
        _fallo = abrir_fallo_nativo(quien)
        # (22-dic, mejora 2636; VISTO: el programa se cerraba solo al abrir —26-nov 15:24 y 2-dic 09:47 instalado, hoy en una
        # prueba—) al salir la ventana Windows lanza un aviso inofensivo (COM 0x8001010d, uno por apertura) y faulthandler
        # apuntaba la pila de TODOS los hilos mientras corrían: si leía una a medio cambiar, tumbaba el programa. En la
        # ventana, solo la del hilo que avisa (está parado: no cambia). El armado sigue con todas: ahí no salta ese aviso
        todos = True
        if quien == "ventana" and os.name == "nt":
            try:
                import mejoras
                todos = not mejoras.activa(2636)
            except Exception:
                todos = False
        faulthandler.enable(_fallo, all_threads=todos)
    except Exception:
        pass

    def gancho(tipo, valor, tb):
        _log.error("Error no atrapado:\n%s", "".join(traceback.format_exception(tipo, valor, tb)))
    sys.excepthook = gancho

    def gancho_hilo(args):
        if args.exc_type is SystemExit:
            return
        _log.error("Error en el hilo %s:\n%s", getattr(args.thread, "name", "?"),
                   "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))
    threading.excepthook = gancho_hilo
    _log.info("=== Trailer automatico %s · %s · Python %s · %s", rutas.version(),
              "instalado" if rutas.CONGELADO else "codigo", sys.version.split()[0], sys.platform)
    _log.info("Carpeta de trabajo: %s | datos: %s", rutas.BASE, rutas.DATOS)

    def equipo_al_registro():                # (30-nov) el equipo en cada sesion (en un hilo: no frena el arranque)
        try:
            import equipo
            _log.info("Equipo:\n%s", equipo.texto(False))
        except Exception as ex:
            _log.info("Equipo: no se pudo leer (%s)", ex)
        try:
            anotar_caidas_nuevas()
        except Exception as ex:
            _log.info("Caídas: no se pudo revisar fallo_nativo.log (%s)", ex)
    threading.Thread(target=equipo_al_registro, daemon=True, name="equipo").start()
    vigilar_recolector()
    vigilar_memoria()


# (21-dic, mejora 2519) Cuando la RAM se acaba, el registro dice QUIÉN la ocupa. El 15-dic llegó a 0,1 GB durante «La IA
# ve de principio a fin», la ventana se trabó ~40 veces y no se supo quién la llenó. Un hilo por proceso con registro
# mira la RAM libre cada RAM_REVISAR_S (una llamada al sistema) y SOLO cuando baja de `rendimiento.RAM_BAJA_GB` cuenta
# los programas (`rendimiento.quien_ocupa_ram`, sin consolas), como mucho una vez cada RAM_REPETIR_S; al recuperarse
# dice cuánto duró y lo más bajo que llegó.
RAM_REVISAR_S = 20.0
RAM_REPETIR_S = 120.0
_RAM = {"puesto": False}


def vigilar_memoria():
    try:
        import mejoras
        if not mejoras.activa(2519):
            return
    except Exception:
        pass
    if _RAM["puesto"] or sys.platform != "win32":
        return
    _RAM["puesto"] = True

    def bucle():
        desde, dicho, minimo = None, 0.0, None
        while True:
            time.sleep(RAM_REVISAR_S)
            import rendimiento                   # aquí y no arriba: nada pesado antes de la ventana
            libre = rendimiento.ram_libre_gb()
            if libre is None:
                return
            ahora = time.time()
            if libre < rendimiento.RAM_BAJA_GB:
                desde = desde or ahora
                minimo = libre if minimo is None else min(minimo, libre)
                if ahora - dicho >= RAM_REPETIR_S:
                    dicho = ahora
                    quien = ", ".join("%s%s %.1f GB" % (exe, " ×%d" % c if c > 1 else "", gb)
                                      for exe, gb, c in rendimiento.quien_ocupa_ram())
                    _log.info("AVISO: memoria RAM casi llena: %.1f GB libres. Los que más tienen pedida: %s.",
                              libre, quien or "no se pudo leer")
            elif desde is not None and libre >= rendimiento.RAM_BAJA_GB + 1.0:
                _log.info("Memoria RAM recuperada: %.1f GB libres (estuvo casi llena %d s; lo más bajo, %.1f GB).",
                          libre, ahora - desde, minimo)
                desde, minimo = None, None
    threading.Thread(target=bucle, daemon=True, name="memoria").start()


# (15-dic, mejora 1400) Las pausas del recolector de Python de GC_PAUSA_MS o más quedan en el registro con su generación
# (en la ventana salen junto a «La ventana se trabó»). El aviso de gc no escribe nada: solo apunta (anotar dentro del
# recolector podría pedir el candado de la cola que ya tiene ese hilo); el hilo «recolector» lo pasa al registro cada
# GC_REVISAR_S. Como mucho GC_AVISOS_MAX por proceso.
GC_PAUSA_MS = 20.0
GC_REVISAR_S = 10.0
GC_AVISOS_MAX = 30
_GC = {"t": 0.0, "pausas": [], "dichos": 0, "puesto": False}


def vigilar_recolector():
    import gc
    try:
        import mejoras
        if not mejoras.activa(1400):
            return
    except Exception:
        pass
    if _GC["puesto"]:
        return
    _GC["puesto"] = True
    reloj = time.perf_counter

    def aviso_gc(fase, info):
        if fase == "start":
            _GC["t"] = reloj()
        elif _GC["t"]:
            ms = (reloj() - _GC["t"]) * 1000.0
            _GC["t"] = 0.0
            if ms >= GC_PAUSA_MS and len(_GC["pausas"]) < GC_AVISOS_MAX:
                _GC["pausas"].append((ms, info.get("generation"), info.get("collected"), threading.get_ident()))

    def pasar():
        nombres = {}
        while _GC["dichos"] < GC_AVISOS_MAX:
            time.sleep(GC_REVISAR_S)
            if not _GC["pausas"]:
                continue
            nombres = {t.ident: t.name for t in threading.enumerate()}
            while _GC["pausas"] and _GC["dichos"] < GC_AVISOS_MAX:
                ms, gen, libres, hilo = _GC["pausas"].pop(0)
                _GC["dichos"] += 1
                _log.info("Recolector de Python: pausa de %.0f ms (generación %s, %s objetos liberados, hilo %s)",
                          ms, gen, libres, nombres.get(hilo, hilo))
    gc.callbacks.append(aviso_gc)
    threading.Thread(target=pasar, daemon=True, name="recolector").start()


def anotar_caidas_nuevas():
    """(4-dic) Al abrir: si el programa (o su armado) se cayó de golpe desde la última vez, lo anota como ERROR con su
    pila y, en Mac, el informe de macOS. Así sale en el icono del registro y en «Copiar este armado» (antes quedaba
    solo en fallo_nativo.log, que nadie mandaba). Cada caída se anota una vez (registro/caidas_vistas.txt)."""
    vistas = os.path.join(os.path.dirname(rutas.REGISTRO), "caidas_vistas.txt")
    try:
        with open(vistas, encoding="utf-8") as f:
            ya = set(f.read().splitlines())
    except OSError:
        ya = set()
    nuevas = [c for c in fallos_nativos(horas=24 * 7, maximo=5) if "%s|%s" % (c["cuando"], c["quien"]) not in ya]
    if not nuevas:
        return 0
    mac = informe_mac(horas=24 * 7)
    for c in nuevas:
        extra = ("\n=== Informe de macOS ===\n" + mac) if mac else ""
        if c["quien"].endswith(" al cerrar"):        # ya se estaba cerrando y había guardado todo: aviso, no error
            _log.warning("El programa se cayó al terminar de cerrarse (%s, %s; no se perdió nada):\n%s%s", c["cuando"],
                         c["quien"], c["texto"], extra)
        else:
            _log.error("El programa se cerró de golpe (%s, %s). Lo que hacía:\n%s%s", c["cuando"], c["quien"],
                       c["texto"], extra)
    with open(vistas, "a", encoding="utf-8") as f:
        f.write("".join("%s|%s\n" % (c["cuando"], c["quien"]) for c in nuevas))
    return len(nuevas)


# ------------------------------------------------------------- (30-nov) «va trabado»: cuando la ventana se congela
# Un usuario reporto que el programa «va trabado» y el registro no decia nada. La ventana llama latido() cada medio
# segundo (QTimer); un hilo vigila y, si pasan VENTANA_TRABADA_S sin latido, anota EN QUE estaba la ventana (su pila),
# la RAM libre y los antivirus que corren; al volver, cuanto duro. Sin consolas ni procesos nuevos.
VENTANA_TRABADA_S = 1.0      # (3-dic, la persona: «cuando termina el render todo trabado»; nada pasaba de 3 s) desde 1 s, con su pila
_LATIDO = {"t": None, "desde": None, "vigia": None, "salto": 0.0, "gasto": None, "cuenta": None}


def latido():
    """La ventana late (cada medio segundo). «salto»: lo más que de verdad estuvo sin latir desde el último aviso, con lo
    que gastó mientras tanto."""
    ahora, t, gasto = time.monotonic(), _LATIDO["t"], _gasto()
    if t is not None and ahora - t > _LATIDO["salto"]:
        _LATIDO["salto"], _LATIDO["gasto"] = ahora - t, (_LATIDO["cuenta"], gasto)
    _LATIDO["t"], _LATIDO["cuenta"] = ahora, gasto


def _gasto():
    """(23-dic; VISTO: la ventana trabada 18 y 48 s mientras otro programa copiaba 60 GB al disco C:, y la pila no decía
    si esperaba al disco, a otro hilo o si calculaba) (segundos de procesador del hilo de la ventana, operaciones de
    disco y fallos de página del programa) hasta ahora; None si no se puede saber. Tres llamadas: 5 millonésimas."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        k = _LATIDO.get("k32")
        if k is None:
            k = _LATIDO["k32"] = ctypes.WinDLL("kernel32")
            k.GetCurrentThread.restype = k.GetCurrentProcess.restype = ctypes.c_void_p
        c = (ctypes.c_uint64 * 4)()
        k.GetThreadTimes(ctypes.c_void_p(k.GetCurrentThread()), *[ctypes.byref(c, 8 * i) for i in range(4)])
        io = (ctypes.c_uint64 * 6)()
        k.GetProcessIoCounters(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(io))
        m = (ctypes.c_size_t * 10)()
        k.K32GetProcessMemoryInfo(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(m), ctypes.sizeof(m))
        return (c[2] + c[3]) / 1e7, io[0] + io[1] + io[2], (m[0] >> 32) if ctypes.sizeof(ctypes.c_size_t) == 8 else m[1]
    except Exception:
        return None


def _en_que(gasto):
    """«; su hilo usó 0.0 s de procesador, …» de un tirón, o «»."""
    a, b = gasto or (None, None)
    if not a or not b:
        return ""
    return " Su hilo usó %.1f s de procesador; el programa, %d operaciones de disco y %d fallos de página." % (
        b[0] - a[0], b[1] - a[1], (b[2] - a[2]) & 0xFFFFFFFF)


def pilas():
    """{hilo: [(archivo, línea, función), …]}, de la más vieja a donde está ahora, sin quedarse con NADA de esos hilos.
    (24-dic, VISTO: «access violation» del programa en el propio vigía, al segundo congelón) sys._current_frames() da los
    marcos VIVOS: mientras el vigía los tenía (hasta el congelón siguiente), el QPainter de un paintEvent sobrevivía a su
    función y se destruía aquí, en otro hilo, y Qt se caía. faulthandler lo escribe desde C con el candado de Python puesto y
    sin crear marcos. OJO: dump_traceback_later no (escribe SIN el candado: tumbó un armado, vigia_davinci.py)."""
    import faulthandler
    import tempfile
    with tempfile.TemporaryFile("w+b") as f:
        faulthandler.dump_traceback(f, all_threads=True)
        f.seek(0)
        texto = f.read().decode("utf-8", "replace")
    salen, pila = {}, None
    for linea in texto.splitlines():
        m = re.match(r"(?:Current t|T)hread 0x([0-9a-fA-F]+)", linea)
        if m:
            pila = salen.setdefault(int(m.group(1), 16), [])
            continue
        m = re.match(r'\s+File "(.*)", line (\d+) in (.*)$', linea)
        if m and pila is not None:
            pila.insert(0, (m.group(1), int(m.group(2)), m.group(3)))
    return salen


def _escrita(pila, cuantos):
    """Los últimos `cuantos` de una pila de pilas(), como los escribe traceback.format_stack."""
    import linecache
    salen = []
    for ruta, n, funcion in pila[-cuantos:]:
        codigo = linecache.getline(ruta, n).strip()
        salen.append('  File "%s", line %d, in %s\n%s' % (ruta, n, funcion, "    %s\n" % codigo if codigo else ""))
    return salen


def dejar_de_vigilar():
    """(4-dic, VISTO en el registro de la persona: los 3 «La ventana se trabó» del día eran al CERRAR, con la ventana ya
    escondida, mientras apagar.soltar_ia esperaba a la IA) al cerrar el vigía deja de mirar: no hay ventana que trabar."""
    _LATIDO["t"] = None
    _LATIDO["desde"] = None


def vigilar_ventana(umbral=VENTANA_TRABADA_S):
    """Arranca (una vez) el vigia de la ventana. Llamar desde la ventana, despues de empezar a latir."""
    if _LATIDO["vigia"] is not None:
        return
    principal = threading.main_thread().ident

    def bucle():
        visto = tarde = 0.0
        while True:
            time.sleep(0.5)
            t = _LATIDO["t"]
            if t is None:
                continue
            lleva = time.monotonic() - t
            if lleva >= umbral and _LATIDO["desde"] is None:
                _LATIDO["desde"], _LATIDO["salto"], visto = t, 0.0, time.monotonic()
                try:
                    marcos = pilas()                 # (24-dic) copias, nunca los marcos vivos
                    marco = marcos.get(principal)
                    pila = "".join(_escrita(marco, 14)) if marco else "(sin pila)"
                    # (3-dic, MEDIDO en el registro de la persona: 9 trabones de 1.5-2.2 s con la ventana «en
                    # qapp.exec()», o sea sin código suyo: otro hilo tenía el candado de Python) lo que hacía cada
                    # hilo de trabajo en ese momento; los que solo esperan (sleep, wait, recibir) no se anotan
                    nombres = {h.ident: h.name for h in threading.enumerate()}
                    yo = threading.get_ident()
                    for ident, m in marcos.items():
                        if ident in (principal, yo):
                            continue
                        cola = _escrita(m, 5)
                        ultimo = cola[-1] if cola else ""
                        if any(x in ultimo for x in ("wait(", "sleep(", ".get(", "select(", "recv", "poll(", "accept(",
                                                      "_wait_for_tstate_lock", "readline(", "acquire(")):
                            continue
                        pila += "\n  [hilo %s]\n%s" % (nombres.get(ident, ident), "".join(cola))
                except Exception:
                    pila = "(sin pila)"
                extra = ""
                try:
                    import equipo
                    d = equipo.datos(True)
                    extra = " RAM libre %s GB; antivirus: %s." % (d.get("ram_libre_gb"),
                                                                 ", ".join(d.get("antivirus") or []) or "ninguno")
                except Exception:
                    pass
                _log.warning("La ventana se trabó (más de %.0f s sin responder).%s Estaba en:\n%s", lleva, extra, pila)
                tarde = time.monotonic() - visto
            elif lleva < umbral and _LATIDO["desde"] is not None:
                # (23-dic, VISTO en el registro de la persona: «18,0 s trabada» y el aviso de que se trabó salió en ese
                # mismo segundo: era el vigía quien había tardado —la pila y los datos del equipo leen el disco—) lo que
                # cuenta es el salto entre dos latidos; lo que tardó el vigía se dice aparte (toda la PC iba lenta)
                salto = _LATIDO["salto"] or max(0.0, t - _LATIDO["desde"])
                _log.warning("La ventana volvió a responder tras %.1f s trabada.%s%s", salto, _en_que(_LATIDO["gasto"]),
                             "" if tarde < 2.0 else " El vigía tardó %.0f s en anotarlo: la PC entera iba lenta." % tarde)
                _LATIDO["desde"] = None
    _LATIDO["vigia"] = threading.Thread(target=bucle, daemon=True, name="vigia_ventana")
    _LATIDO["vigia"].start()


def info(msg):
    _log.info(str(msg))


def error(msg):
    _log.error(str(msg))


def aviso(msg, origen=""):
    """Compatibilidad con los modulos de la escena de Inicio (vienen de CineCaptions)."""
    _log.warning("%s%s" % (("[%s] " % origen) if origen else "", msg))


# ---------------------------------------------------------------- (23-nov) el icono del registro en la ventana
# La persona (23-nov): «necesito un icono de registro a la par del icono minimizar que cuando le dé clic pueda ver el
# registro de errores». La ventana pone un punto rojo en el icono cuando hay un error nuevo (errores(), sin leer el
# disco) y su popup (interfaz/vista_registro.py) lee el archivo en un hilo con entradas() y errores_y_avisos().
_ERRORES = {"n": 0}
_CABEZA = re.compile(r"^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2})  (\w+)\s?(.*)$")


class _Contador(logging.Handler):
    def emit(self, record):
        _ERRORES["n"] += 1


def errores():
    """Cuantos errores se anotaron desde que abrio el programa."""
    return _ERRORES["n"]


def archivos():
    """El registro y sus copias (rota a 1 MB), del mas nuevo al mas viejo."""
    base = rutas.REGISTRO
    return [p for p in [base] + ["%s.%d" % (base, i) for i in (1, 2, 3)] if os.path.isfile(p)]


def _marca_limpio():
    return os.path.join(os.path.dirname(rutas.REGISTRO), "limpio.txt")


def limpio_desde():
    """«AAAA-MM-DD HH:MM:SS» de la ultima vez que la persona limpio el registro, o ""."""
    try:
        with open(_marca_limpio(), encoding="utf-8") as f:
            return f.read().strip()[:19]
    except OSError:
        return ""


def limpiar():
    """(29-nov, la persona: «agrega un botón para limpiar registro, dejarlo limpio») Deja el registro limpio A LA
    VISTA: guarda la hora en registro/limpio.txt y entradas() ya no da nada de antes (ni el popup ni el punto rojo). El
    archivo registro.log NO se toca: lo de antes sigue ahi («Abrir carpeta») para averiguar un fallo viejo; el archivo
    no crece sin fin (rota a 1 MB, 3 copias). Devuelve la marca."""
    _log.info("Registro limpiado desde la ventana (lo anterior sigue en registro.log)")
    marca = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(_marca_limpio(), "w", encoding="utf-8") as f:
        f.write(marca)
    return marca


def entradas(max_bytes=2_500_000, todo=False):
    """Las anotaciones del registro, de la mas vieja a la mas nueva: {fecha, hora, nivel, texto, resto}. Las lineas
    sueltas (una traza) van en «resto» de la de arriba. Lee de lo mas nuevo hacia atras hasta max_bytes. Solo lo de
    DESPUES de la ultima limpieza (limpiar); todo=True = tambien lo anterior."""
    trozos, leido = [], 0
    marca = "" if todo else limpio_desde()
    for p in archivos():
        try:
            with open(p, "rb") as f:
                f.seek(0, os.SEEK_END)
                tam = f.tell()
                desde = max(0, tam - (max_bytes - leido))
                f.seek(desde)
                datos = f.read()
        except OSError:
            continue
        if desde:                                   # la primera linea quedo cortada
            datos = datos.split(b"\n", 1)[-1]
        trozos.insert(0, datos.decode("utf-8", "replace"))
        leido += len(datos)
        if leido >= max_bytes:
            break
    out, fuera, sesion = [], False, None
    for linea in "\n".join(trozos).splitlines():
        a = _CABEZA.match(linea)
        if a:
            fuera = bool(marca) and "%s %s" % (a.group(1), a.group(2)) <= marca
            e = {"fecha": a.group(1), "hora": a.group(2), "nivel": a.group(3), "texto": a.group(4), "resto": []}
            if fuera:
                if e["texto"].startswith("=== Trailer automatico"):
                    sesion = e                   # la cabecera de la sesion en curso: su version va en cada tarjeta
            else:
                if sesion is not None and not out:
                    out.append(sesion)
                out.append(e)
        elif out and linea.strip() and not fuera:
            out[-1]["resto"].append(linea)
    return out


# lo que suele salir y que quiere decir, en palabras de la persona
_EXPLICA = (("El programa se cerró de golpe", "El programa se cayó la vez anterior. Copia este reporte y mándalo: lleva lo "
             "que hacía en ese momento (y en Mac, el informe de macOS)."),
            ("La ventana se trabó", "La ventana dejó de responder unos segundos; en el detalle está en qué estaba."),
            ("se trabó", "DaVinci dejó de responder y el programa lo cerró para no quedarse esperando."),
            ("se cerró solo", "DaVinci se cerró de golpe mientras trabajaba."),
            ("biblioteca de proyectos", "DaVinci no encontró la carpeta donde guarda sus proyectos."),
            ("No pude conectar con DaVinci", "Revisa que DaVinci esté abierto y con «Scripting externo = Local»."),
            ("'NoneType' object is not callable", "DaVinci se cerró o no respondía cuando el programa le habló."),
            # (30-nov, un usuario con Kaspersky: «Permission denied: TrailerAutomatico.exe») el antivirus bloquea al
            # propio programa: lo mas comun cuando sale sobre el .exe
            ("TrailerAutomatico.exe", "El antivirus o Windows bloqueó al propio programa. Agrega una excepción para "
             "la carpeta del programa en tu antivirus (por ejemplo Kaspersky) y vuelve a abrirlo."),
            ("WinError 32", "Otro programa tenía abierto un archivo."),
            ("WinError 5", "Windows no dejó escribir un archivo: otro programa (o el antivirus) lo tenía tomado."),
            ("PermissionError", "Windows no dejó tocar un archivo: otro programa lo tenía tomado."),
            ("FileNotFoundError", "Faltaba un archivo que el programa esperaba encontrar."),
            ("timed out", "Algo tardó demasiado en responder."),
            ("No space left", "Falta espacio en el disco."), ("Errno 28", "Falta espacio en el disco."),
            ("MemoryError", "Se acabó la memoria del equipo."))


def _causa(lineas):
    """La ultima linea de una traza («modulo.Error: texto») -> «texto» (o el nombre del error si no trae texto)."""
    for l in reversed(lineas):
        s = l.strip()
        if not s or l[:1].isspace() or s.startswith(("Traceback", "During handling", "The above exception")):
            continue
        tipo, _, msg = s.partition(": ")
        return msg.strip() or tipo.rsplit(".", 1)[-1]
    return ""


_RUTA = re.compile(r"""(['"«])(?:[A-Za-z]:|/)[^'"»]*?[\\/]+([^\\/'"»]+)(['"»])""")


def corto(texto, largo=240):
    """Un titulo que se lee: «\\\\» -> «\\», las rutas entre comillas quedan en «…\\archivo» y, si aun asi es largo,
    se corta con «…» (lo entero sigue en el detalle)."""
    t = _RUTA.sub(lambda m: "%s…\\%s%s" % (m.group(1), m.group(2), m.group(3)), texto.replace("\\\\", "\\"))
    return t if len(t) <= largo else t[:largo].rstrip() + "…"


def juntar(lista):
    """Los seguidos iguales (mismo dia, tipo y titulo: el vigia repite su aviso cada rato) quedan en UNO con «veces»
    y «desde» (la hora del primero). lista = lo de errores_y_avisos (de lo mas nuevo a lo mas viejo)."""
    out = []
    for x in lista:
        p = out[-1] if out else None
        if p and (p["tipo"], p["fecha"], p["titulo"]) == (x["tipo"], x["fecha"], x["titulo"]):
            p["veces"] += 1
            p["desde"] = x["hora"]
            if not p["detalle"]:
                p["detalle"] = x["detalle"]
            continue
        out.append(dict(x, veces=1, desde=x["hora"]))
    return out


_EVENTO_RE = (re.compile(r"EVENTO TERMINADO - ([^\\/]+?)[\\/]"),
              re.compile(r"^Renderizando \d+ timelines?: (.+?) - "),
              re.compile(r"^(.+?) - [^:]*? lista: "),
              re.compile(r"Proyecto nuevo de DaVinci para (.+?):"))
_HITOS = ("== ", "LISTO:", "Renderizando ", "Fin del render", "En MP4:", "Audio masterizado:", "Revision con IA de ",
          "Imagen ", "Hay ", "Cancelado por la persona", "Personas reconocidas",
          "DaVinci quedó", "En DaVinci queda", "Proyecto nuevo de DaVinci")


def _segundos(e):
    try:
        return time.mktime(time.strptime("%s %s" % (e["fecha"], e["hora"]), "%Y-%m-%d %H:%M:%S"))
    except (ValueError, KeyError):
        return 0.0


def armados(lista=None):
    """(1.9.42, la persona eligio la propuesta 5 del registro, «Por armado») Las anotaciones separadas por armado, de
    lo mas nuevo a lo mas viejo: [{tipo: armado|otro, ini, fin (fecha y hora), evento, resultado: ok|parcial|fallo|
    cancelado|cortado|en curso|"", videos: (bien, total) o None, etapas: {analizar, armar, render} en segundos,
    entradas: [las suyas], hitos: [lo importante, como tarjetas], errores: [...], avisos: [...]}]. Un armado empieza
    con «▶ pulsado» (o «== Analizando material ==» / «== Continúa…») y acaba en «== Terminado», «No se pudo terminar»
    o «Cancelado por la persona»; si el programa se vuelve a abrir antes, quedo «cortado». Lo de fuera de un armado va
    en grupos «otro» (solo si tienen errores o avisos, o es lo ultimo)."""
    lista = entradas() if lista is None else lista
    grupos, g = [], None

    def nuevo(tipo, e):
        return {"tipo": tipo, "e": [e], "fin_tipo": None}
    for e in lista:
        t = e["texto"].strip()
        empieza = (t.startswith("▶ pulsado") or t.startswith("== Continúa el armado")
                   or (t.startswith("== Analizando material") and (g is None or g["tipo"] != "armado" or g["fin_tipo"])))
        if g is not None and g["tipo"] == "armado" and not g["fin_tipo"] and (
                t.startswith("=== Trailer automatico") or _segundos(e) - _segundos(g["e"][-1]) > 1800):
            g["fin_tipo"] = "cortado"                # se volvio a abrir el programa, o media hora sin nada: se corto
        if empieza and not (g is not None and g["tipo"] == "armado" and not g["fin_tipo"]
                            and _segundos(e) - _segundos(g["e"][0]) < 120 and not any(
                                x["texto"].strip().startswith("== Conectando") for x in g["e"])):
            g = nuevo("armado", e)
            grupos.append(g)
            continue
        if g is None or (g["tipo"] == "armado" and g["fin_tipo"]):
            g = nuevo("otro", e)
            grupos.append(g)
            continue
        g["e"].append(e)
        if g["tipo"] == "armado":
            if t.startswith("== Terminado"):
                g["fin_tipo"] = "terminado"
            elif t.startswith("No se pudo terminar"):
                g["fin_tipo"] = "fallo"
            elif t.startswith("Cancelado por la persona"):
                g["fin_tipo"] = "cancelado"
    out = []
    for k, g in enumerate(grupos):
        es = g["e"]
        ea = errores_y_avisos(es)
        d = {"tipo": g["tipo"], "ini": "%s %s" % (es[0]["fecha"], es[0]["hora"]),
             "fin": "%s %s" % (es[-1]["fecha"], es[-1]["hora"]), "entradas": es, "evento": "", "videos": None,
             "errores": juntar([x for x in ea if x["tipo"] == "error"]),
             "avisos": juntar([x for x in ea if x["tipo"] == "aviso"]), "etapas": {}, "resultado": ""}
        # (1.9.46, la persona: «se limpia todo de una vez») un rato fuera de un armado sin errores ni avisos no se
        # lista (tampoco el ultimo): tras «Limpiar registro» queda vacio de verdad
        if g["tipo"] == "otro" and not (d["errores"] or d["avisos"]):
            continue
        hitos, marcas = [], {}
        for e in es:
            t = e["texto"].strip()
            if not d["evento"]:
                for r in _EVENTO_RE:
                    m = r.search(t)
                    if m and len(m.group(1)) < 60:
                        d["evento"] = m.group(1).strip()
                        break
            m = re.match(r"== Terminado: (\d+) de (\d+) videos", t)
            if m:
                d["videos"] = (int(m.group(1)), int(m.group(2)))
            for clave, pre in (("armar", ("== Conectando con DaVinci", "== Plantillas:", "== Armando")),
                               ("render", ("Renderizando ",)), ("fin_render", ("Fin del render",))):
                if t.startswith(pre) and clave not in marcas:
                    marcas[clave] = _segundos(e)
            if e["nivel"] == "INFO" and (t.startswith(_HITOS) or " lista: " in t) and not t.startswith(("Renderizando 1 timelines", "Imagen ")) \
                    and not re.match(r"^\s*\d+ s ", t):
                hitos.append({"fecha": e["fecha"], "hora": e["hora"], "titulo": corto(t.strip("= ").strip()),
                              "tipo": "listo" if t.startswith(("LISTO:", "== Terminado", "En MP4:")) else "hito"})
        if g["tipo"] == "armado":
            t0, t1 = _segundos(es[0]), _segundos(es[-1])
            a, r = marcas.get("armar"), marcas.get("render")
            d["etapas"] = {"analizar": max(0.0, (a or r or t1) - t0), "armar": max(0.0, (r or t1) - (a or r or t1)),
                           "render": max(0.0, t1 - r) if r else 0.0}
            fin = g["fin_tipo"]
            if fin == "terminado":
                bien, total = d["videos"] or (0, 0)
                d["resultado"] = "ok" if total and bien == total else ("parcial" if bien else "fallo")
            else:
                d["resultado"] = fin or ("en curso" if k == len(grupos) - 1 else "cortado")
        d["hitos"] = hitos if g["tipo"] == "armado" else []     # fuera de un armado: solo sus avisos y errores
        out.append(d)
    out.reverse()
    return out


def errores_y_avisos(lista=None):
    """[{tipo: error|aviso, fecha, hora, titulo, explica, detalle, sesion}] de lo mas nuevo a lo mas viejo. Error =
    ERROR (con su traza en «detalle») o «No se pudo terminar» (que se junta con la traza de ese mismo momento);
    aviso = WARNING o lo que empieza por AVISO / Aviso / VIGIA. sesion = «23 nov 20:07 · 1.9.3» (cuando se abrio)."""
    lista = entradas() if lista is None else lista
    out, sesion = [], ""
    for e in lista:
        texto = e["texto"].strip()
        if texto.startswith("=== Trailer automatico"):
            version = texto.split("·")[0].replace("=== Trailer automatico", "").strip()
            sesion = "%s %s · %s" % (e["fecha"], e["hora"][:5], version)
            continue
        tipo = None
        if e["nivel"] == "ERROR" or texto.startswith("No se pudo terminar"):
            tipo = "error"
        elif e["nivel"] == "WARNING" or texto.startswith(("AVISO", "Aviso", "VIGIA")):
            tipo = "aviso"
        if tipo is None:
            continue
        detalle = "\n".join(e["resto"])
        titulo = texto
        if e["resto"] and ("Traceback" in texto or texto.endswith(":")):     # «Armado: Traceback (most recent...»
            contexto = re.sub(r":?\s*Traceback.*$", "", texto).rstrip(": ")
            causa = _causa(e["resto"])
            titulo = ("%s: %s" % (contexto, causa)) if contexto and causa else (causa or texto)
        previo = out[-1] if out else None
        if texto.startswith("No se pudo terminar") and previo and previo["tipo"] == "error" and \
                previo["fecha"] == e["fecha"] and previo["hora"][:5] == e["hora"][:5] and previo["detalle"]:
            previo["titulo"] = corto(texto)            # lo que vio la persona, con la traza de ese mismo error
            previo["explica"] = next((x for k, x in _EXPLICA if k in texto or k in previo["detalle"]), "")
            continue
        if corto(titulo) != titulo and not detalle:    # lo que se acorto no se pierde: entero, en el detalle
            detalle = titulo
        titulo = corto(titulo)
        out.append({"tipo": tipo, "fecha": e["fecha"], "hora": e["hora"], "titulo": titulo, "detalle": detalle,
                    "explica": next((x for k, x in _EXPLICA if k in texto or k in detalle), ""),
                    "sesion": sesion})
    out.reverse()
    return out

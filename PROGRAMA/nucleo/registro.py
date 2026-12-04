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
from logging.handlers import RotatingFileHandler

import rutas

_log = logging.getLogger("trailer")
_fallo = None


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
        _log.addHandler(h)
        _log.addHandler(_Contador(logging.ERROR))
        _log.setLevel(logging.INFO)
    try:
        import faulthandler
        _fallo = open(os.path.join(os.path.dirname(rutas.REGISTRO), "fallo_nativo.log"), "a", encoding="utf-8")
        faulthandler.enable(_fallo, all_threads=True)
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
    threading.Thread(target=equipo_al_registro, daemon=True, name="equipo").start()


# ------------------------------------------------------------- (30-nov) «va trabado»: cuando la ventana se congela
# Un usuario reporto que el programa «va trabado» y el registro no decia nada. La ventana llama latido() cada medio
# segundo (QTimer); un hilo vigila y, si pasan VENTANA_TRABADA_S sin latido, anota EN QUE estaba la ventana (su pila),
# la RAM libre y los antivirus que corren; al volver, cuanto duro. Sin consolas ni procesos nuevos.
VENTANA_TRABADA_S = 1.0      # (3-dic, la persona: «cuando termina el render todo trabado»; nada pasaba de 3 s) desde 1 s, con su pila
_LATIDO = {"t": None, "desde": None, "vigia": None}


def latido():
    _LATIDO["t"] = time.monotonic()


def vigilar_ventana(umbral=VENTANA_TRABADA_S):
    """Arranca (una vez) el vigia de la ventana. Llamar desde la ventana, despues de empezar a latir."""
    if _LATIDO["vigia"] is not None:
        return
    principal = threading.main_thread().ident

    def bucle():
        while True:
            time.sleep(0.5)
            t = _LATIDO["t"]
            if t is None:
                continue
            lleva = time.monotonic() - t
            if lleva >= umbral and _LATIDO["desde"] is None:
                _LATIDO["desde"] = t
                try:
                    marcos = sys._current_frames()
                    marco = marcos.get(principal)
                    pila = "".join(traceback.format_stack(marco)[-14:]) if marco is not None else "(sin pila)"
                    # (3-dic, MEDIDO en el registro de la persona: 9 trabones de 1.5-2.2 s con la ventana «en
                    # qapp.exec()», o sea sin código suyo: otro hilo tenía el candado de Python) lo que hacía cada
                    # hilo de trabajo en ese momento; los que solo esperan (sleep, wait, recibir) no se anotan
                    nombres = {h.ident: h.name for h in threading.enumerate()}
                    yo = threading.get_ident()
                    for ident, m in marcos.items():
                        if ident in (principal, yo):
                            continue
                        cola = traceback.format_stack(m)[-5:]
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
            elif lleva < umbral and _LATIDO["desde"] is not None:
                _log.warning("La ventana volvió a responder tras %.1f s trabada.", max(0.0, t - _LATIDO["desde"]))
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
_EXPLICA = (("La ventana se trabó", "La ventana dejó de responder unos segundos; en el detalle está en qué estaba."),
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

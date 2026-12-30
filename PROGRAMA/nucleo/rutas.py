# -*- coding: utf-8 -*-
"""
rutas.py - Todas las carpetas del programa y las rutas de DaVinci Resolve, en Windows y en Mac.

Desde el codigo (carpeta del proyecto; la persona, 2026-11-16: «en la carpeta solo dejame 2 carpetas, una del programa y
otra del instalador»):
  TRAILER XV AUTOMATICO/
    PROGRAMA/                                      <- codigo, recursos y datos; el trabajo POR DENTRO, como instalado:
      datos/trabajo/1 MATERIAL/  FOTOS · VIDEOS · DRON · ANTERIORES
    INSTALADORES/                                <- Windows (.exe + .dat) y Mac (.dmg)
  Lo terminado sale en el Escritorio, igual que instalado: «EVENTO TERMINADO - <evento>».

Instalado (.exe / .app), desde la 1.5.7 (la persona, 2026-11-16: «el usuario no debe tener nada a la vista, solo la carpeta
que se crea cuando termina el video»): el programa vive en su carpeta de instalacion (recursos de solo lectura en
sys._MEIPASS); los datos Y el trabajo (1 MATERIAL) van POR DENTRO, en %LOCALAPPDATA%\\TrailerAutomatico (Mac:
~/Library/Application Support/TrailerAutomatico), en «trabajo/». A la vista solo queda, en el Escritorio, una carpeta por
evento terminado: «EVENTO TERMINADO - <evento>» con «VIDEO TERMINADO» (VIDEO FINAL 1 MIN.mov...) y «PLANTILLAS DE LOS
VIDEOS» (un proyecto de DaVinci por video, .drp, por si hay que corregir algo). pasar_adentro() mueve lo de antes.

LA CASA (24-dic, la persona: «necesito que el instalador seleccione dónde se va a instalar todo, sin excepción, que no salga
nada de esa carpeta que escoja o disco diferente»): en Windows el instalador deja elegir una carpeta y TODO vive ahí:
  <casa>/
    TrailerAutomatico.casa                         <- la marca (la pone el instalador)
    Programa/                                      <- el .exe y lo suyo
    Datos/                                         <- DATOS: ajustes, análisis, IA, trabajo, licencia, temporales y cachés
    Proxies/ · Material copiado/                   <- los proxies y lo que se copia de una memoria USB
    EVENTOS TERMINADOS/                            <- los videos (si no se eligió otra carpeta en Ajustes)
Sin la marca (instalado antes de esto, Mac o desde el código) todo sigue donde estaba.
"""
import os
import sys
import json
import subprocess
import time

ES_MAC = sys.platform == "darwin"
ES_WIN = os.name == "nt"

import threading  # noqa: E402
PARAR = threading.Event()          # (1.6.0) «Cancelar» en la ventana: el trabajo se detiene en el paso que va


class Detenido(BaseException):
    """Se lanza al cancelar. BaseException: ningun «except Exception» del armado lo traga."""


def revisar_parada():
    if PARAR.is_set():
        raise Detenido()
CONGELADO = bool(getattr(sys, "frozen", False))
NOMBRE_APP = "TrailerAutomatico"
MARCA_CASA = NOMBRE_APP + ".casa"


def _casa():
    """La carpeta elegida al instalar, o None. Se reconoce por dónde está el propio programa (<casa>/Programa/….exe con la
    marca arriba), no por una ruta escrita: si el disco cambia de letra, sigue sirviendo. TRAILER_CASA: las pruebas."""
    if CONGELADO and ES_MAC:                         # (30-dic) <casa>/Programa/TrailerAutomatico.app/Contents/MacOS/TrailerAutomatico
        d = os.path.realpath(sys.executable)
        for _vez in range(5):
            d = os.path.dirname(d)
        # ANTES que la variable (VISTO en una Mac de GitHub, en «Mis programas ñandú»): al abrir la app, macOS le pasa las variables del instalador
        # con las tildes estropeadas, y el programa hacía otra carpeta, «Mis programas Ã±andÃº», y guardaba ahí
        if os.path.isfile(os.path.join(d, MARCA_CASA)):
            return d
    if os.environ.get("TRAILER_CASA"):
        return os.path.abspath(os.environ["TRAILER_CASA"])
    if CONGELADO and ES_WIN:
        # (realpath: abierto por el enlace que queda donde estaba antes —mudanza.quitar_programa— también es esta casa)
        d = os.path.dirname(os.path.dirname(os.path.realpath(sys.executable)))
        if os.path.isfile(os.path.join(d, MARCA_CASA)):
            return d
    return None


CASA = _casa()

if CONGELADO:
    PROGRAMA = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    if CASA:
        DATOS = os.path.join(CASA, "Datos")
    elif ES_WIN:
        DATOS = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), NOMBRE_APP)
    elif ES_MAC:
        DATOS = os.path.expanduser("~/Library/Application Support/" + NOMBRE_APP)
    else:
        DATOS = os.path.expanduser("~/." + NOMBRE_APP.lower())
else:
    PROGRAMA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # PROGRAMA/nucleo/rutas.py
    DATOS = os.path.join(CASA, "Datos") if CASA else os.path.join(PROGRAMA, "datos")
# Pruebas (arrastrar una carpeta de mentira sin tocar el material ni los datos de verdad): TRAILER_DATOS y TRAILER_BASE
if os.environ.get("TRAILER_DATOS"):
    DATOS = os.path.abspath(os.environ["TRAILER_DATOS"])
CONFIG = os.path.join(DATOS, "config.json")

# Lo que cada librería guarda por su cuenta fuera del programa, y dónde queda con casa (la variable que lo manda ahí y la heredan
# todos los procesos que abre el programa). HF_HOME no: ahí solo se LEE lo que otra app ya haya bajado (ia_propia._snapshot_hf).
CACHES_EN_CASA = (("QML_DISK_CACHE_PATH", "qml"), ("PIP_CACHE_DIR", "pip"), ("TORCH_HOME", "torch"),
                  ("HF_MODULES_CACHE", "hf_modulos"), ("HF_XET_CACHE", "hf_xet"), ("HF_ASSETS_CACHE", "hf_assets"),
                  ("MPLCONFIGDIR", "matplotlib"), ("NUMBA_CACHE_DIR", "numba"), ("YOLO_CONFIG_DIR", "yolo"),
                  ("XDG_CACHE_HOME", "xdg"), ("UV_CACHE_DIR", "uv"))
_DEL_EQUIPO = {}                                    # lo que valían antes: con eso se abre DaVinci (entorno_limpio)


def _todo_en_casa():
    """Con casa, los temporales y las cachés también se quedan en ella (<casa>/Datos/temporal y /cache)."""
    import tempfile
    temporal = os.path.join(DATOS, "temporal")
    try:
        os.makedirs(temporal, exist_ok=True)
    except OSError:                                 # el disco no está o es de solo lectura: los del equipo
        return
    try:                                            # un proceso hijo (el armado) ya hereda lo nuestro: lo de antes va aquí
        _DEL_EQUIPO.update(json.loads(os.environ.get("TRAILER_ENTORNO_DE_ANTES") or "{}"))
    except ValueError:
        pass
    valores = dict.fromkeys(("TEMP", "TMP", "TMPDIR"), temporal)
    valores.update({k: os.path.join(DATOS, "cache", sub) for k, sub in CACHES_EN_CASA
                    if k in _DEL_EQUIPO or not os.environ.get(k)})
    oido = os.path.join(DATOS, "ia", "earshot")     # (el oído viejo: si el equipo ya lo tiene bajado y aquí no, se usa el suyo)
    if ("EARSHOT_HOME" in _DEL_EQUIPO or not os.environ.get("EARSHOT_HOME")) and (os.path.isdir(oido) or not os.path.isdir(
            os.path.join(os.path.expanduser("~"), ".cache", "earshot"))):
        valores["EARSHOT_HOME"] = oido
    for k, v in valores.items():
        _DEL_EQUIPO.setdefault(k, os.environ.get(k))
        os.environ[k] = v
    os.environ["TRAILER_ENTORNO_DE_ANTES"] = json.dumps(_DEL_EQUIPO)
    tempfile.tempdir = temporal


if CASA:
    _todo_en_casa()


def casa_antes():
    """(24-dic) La casa que quedó apuntada la última vez que se abrió el programa (Datos/casa.txt), si ya no es esta: el disco cambió de
    letra o la persona movió la carpeta, y lo guardado aún apunta a la otra (mudanza.casa_movida). None si no hay nada que hacer."""
    if not CASA:
        return None
    try:
        with open(os.path.join(DATOS, "casa.txt"), encoding="utf-8") as f:
            d = f.read().strip()
    except (OSError, UnicodeDecodeError):
        return None
    return d if d and os.path.normcase(d) != os.path.normcase(CASA) else None


def apuntar_casa():
    if CASA:
        try:
            with open(os.path.join(DATOS, "casa.txt"), "w", encoding="utf-8") as f:
                f.write(CASA)
        except OSError:
            pass


def casa_instalada():
    """La casa del programa INSTALADO en este equipo (también desde el código), o None: el registro dice dónde está."""
    if CASA or not ES_WIN:
        return CASA
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + NOMBRE_APP) as k:
            d = os.path.dirname(str(winreg.QueryValueEx(k, "InstallLocation")[0]).rstrip("\\/"))
        if d and os.path.isfile(os.path.join(d, MARCA_CASA)):
            return d
    except OSError:
        pass
    if not CONGELADO:           # (29-dic, VISTO: desde la app de Claude el registro es una copia vieja, de antes de tener casa) la que sugiere el instalador
        import string
        for x in string.ascii_uppercase[2:]:
            d = os.path.join(x + ":\\", NOMBRE_APP)
            if os.path.isfile(os.path.join(d, MARCA_CASA)):
                return d
    return None


def datos_instalado():
    """La carpeta de datos del programa INSTALADO, para las herramientas que miran lo suyo desde el código (29-dic, VISTO: cinco la buscaban solo
    donde estaba antes de tener casa; probar_en_seco no hallaba ningún evento y se compilaba sin probar ninguna plantilla)."""
    casa = casa_instalada()
    if casa:
        return os.path.join(casa, "Datos")
    if ES_MAC:
        return os.path.expanduser("~/Library/Application Support/" + NOMBRE_APP)
    return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), NOMBRE_APP)


def mejora(n):
    """El interruptor de una mejora (mejoras.py; TRAILER_MEJORA_<n>=0 la apaga). Si no se puede leer, va encendida."""
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def ajustes_ventana():
    """Los ajustes de la ventana (tamaño, idioma, menos movimiento). Con casa, en su archivo (Datos/ventana.ini) y no en el
    registro de Windows; la primera vez trae los que hubiera."""
    from PySide6.QtCore import QSettings
    if not CASA:
        return QSettings(NOMBRE_APP, "ventana")
    s = QSettings(os.path.join(DATOS, "ventana.ini"), QSettings.Format.IniFormat)
    if not s.contains("traido"):
        if not os.environ.get("TRAILER_CASA"):      # (en una prueba no se leen los de la persona)
            viejos = QSettings(NOMBRE_APP, "ventana")
            for k in viejos.allKeys():
                if not s.contains(k):
                    s.setValue(k, viejos.value(k))
        s.setValue("traido", "1")
    return s

# El codigo va ordenado en carpetas (en el .exe / .app todo queda junto en _MEIPASS). Importar rutas pone las carpetas en
# sys.path, asi los modulos se importan igual que siempre: `import motor`, `import analizar_material`...
GRUPOS = ("nucleo", "analisis", "armado", "entrega", "interfaz", "herramientas")
CONFIG_PROG = PROGRAMA if CONGELADO else os.path.join(PROGRAMA, "config")       # version, perfiles, requisitos, LEEME
if not CONGELADO:
    for _g in GRUPOS:
        _d = os.path.join(PROGRAMA, _g)
        if os.path.isdir(_d) and _d not in sys.path:
            sys.path.append(_d)


_PLANTILLAS_HUELLA = {"t": 0.0, "por_tam": {}}


def _huella_inicio(ruta, n=262144):
    import hashlib
    with open(ruta, "rb") as f:
        return hashlib.sha1(f.read(n)).hexdigest()


def es_video_de_plantilla(ruta):
    """(26-nov) ¿Ese archivo es el video de una PLANTILLA (el mismo que la «referencia» guardada de alguna, en
    DATOS/plantillas_ref o en recursos/plantillas_ref)? Por tamaño y, si coincide, por sus primeros 256 KB: no importa
    donde este ni como se llame. Las referencias se leen una vez cada 30 s (solo su tamaño). Ver analizar_material.listar."""
    import time as _t
    try:
        tam = os.path.getsize(ruta)
    except OSError:
        return False
    m = _PLANTILLAS_HUELLA
    if _t.time() - m["t"] > 30.0:
        por_tam, sabidas = {}, {}
        for base in (os.path.join(DATOS, "plantillas_ref"), os.path.join(RECURSOS, "plantillas_ref"),
                     os.path.join(PROTEGIDOS, "plantillas_ref")):    # (2-dic) Mac: las de fabrica guardadas aparte
            try:
                nombres = os.listdir(base)
            except OSError:
                continue
            for n in nombres:
                try:
                    for f in os.listdir(os.path.join(base, n)):
                        if f.lower().startswith("referencia."):
                            p = os.path.join(base, n, f)
                            por_tam.setdefault(os.path.getsize(p), []).append(p)
                        elif f.lower() == "origen.json":
                            # (27-nov) la referencia de fabrica de «TRAILER PLANTILLA 2» es una copia LIGERA del video
                            # (122 MB en vez de 316): el ORIGINAL ya no coincidia por tamaño y, soltado como material,
                            # habria entrado como toma. origen.json = {"tam", "huella"} del video original
                            import json
                            with open(os.path.join(base, n, f), encoding="utf-8") as fo:
                                o = json.load(fo)
                            clave = "origen:" + os.path.join(base, n)
                            por_tam.setdefault(int(o["tam"]), []).append(clave)
                            sabidas[clave] = str(o["huella"])
                except (OSError, ValueError, KeyError, TypeError):
                    pass
        m["t"], m["por_tam"], m["huellas"] = _t.time(), por_tam, sabidas
    refs = m["por_tam"].get(tam)
    if not refs:
        return False
    try:
        if os.path.normcase(os.path.abspath(ruta)) in {os.path.normcase(os.path.abspath(r)) for r in refs
                                                       if not r.startswith("origen:")}:
            return False                          # la referencia misma, en su carpeta de plantilla
        h = _huella_inicio(ruta)
        for r in refs:
            if r not in m["huellas"]:
                m["huellas"][r] = _huella_inicio(r)
            if m["huellas"][r] == h:
                return True
    except OSError:
        pass
    return False


_MESES_DV = {m: k for k, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                          "dec"), 1)}


def clip_al_dia(c, ruta):
    """(26-nov, VISTO y REPRODUCIDO: tomas BOCA ABAJO en el video terminado) DaVinci guarda de cada clip del media pool
    el giro, el largo y los metadatos del archivo que LEYÓ; si en esa ruta hoy hay OTRO video (otro evento con los
    mismos nombres, «VIDEO VERTICAL 023 (FIESTA).MOV», o un renumerado), sigue aplicando el giro del viejo: el visor lo
    enseña bien (usa el proxy) y el render, con el original, lo saca de cabeza. Se nota en «Date Modified» del clip
    («Sat Nov 14 18:09:00 2026»), que no es la del archivo. Entonces DaVinci lo RELEE (ReplaceClip a la misma ruta,
    0,1-0,3 s; probado: el render sale derecho). Devuelve True si lo tuvo que releer."""
    import time
    try:
        t = (c.GetClipProperty("Date Modified") or "").split()
        if len(t) != 5 or t[1].lower()[:3] not in _MESES_DV:
            return False
        h, mi, s = (int(v) for v in t[3].split(":"))
        del_clip = time.mktime((int(t[4]), _MESES_DV[t[1].lower()[:3]], int(t[2]), h, mi, s, 0, 0, -1))
        if abs(del_clip - os.path.getmtime(ruta)) <= 3.0:
            return False
        return bool(c.ReplaceClip(ruta))
    except Exception:
        return False


def toma_original(ruta):
    """(26-dic, mejora 3120) (la toma, segundo de ella en que empieza) si `ruta` es una toma ya firme (armado/tomas_firmes.py): lo que se
    sabe de ella está a nombre de la original. Si no, (ruta, 0.0)."""
    if " - FIRME " not in os.path.basename(ruta or ""):
        return ruta, 0.0
    try:
        import tomas_firmes
        return tomas_firmes.original(ruta)
    except Exception:
        return ruta, 0.0


def olvidar_guardado():
    """(26-nov, MEDIDO en un armado con los metadatos encendidos: 1062 s; dos pasadas del analisis de 238 y 177 s con
    todo «ya analizado») Al renombrar los archivos o escribirles metadatos cambia su clave «nombre|tamaño» y los .json
    de datos/analisis se pasan a la clave nueva EN EL DISCO; pero los modulos que ya los habian leido (orientacion,
    vertical, encuadre: «_cache») seguian con las claves viejas en memoria: no encontraban nada, volvian a medir cada
    toma girada (cuadros + caras en 4 giros + preguntas a la IA de vista) y al guardar pisaban el archivo ya pasado
    (en orientacion.json quedaban 3 entradas por toma, una por cada tamaño). Aqui se suelta esa memoria: la proxima
    lectura sale del disco, ya con las claves nuevas. Devuelve cuantos modulos solto."""
    n = 0
    raiz = os.path.normcase(PROGRAMA)
    for m in list(sys.modules.values()):
        try:
            c = getattr(m, "_cache", None)
            if isinstance(c, dict) and c and os.path.normcase(getattr(m, "__file__", "") or "").startswith(raiz):
                c.clear()
                n += 1
        except Exception:
            pass
    return n


def codigo(nombre):
    """Ruta de un .py del programa: en su carpeta (codigo) o junto a todo lo demas (instalado)."""
    if not CONGELADO:
        for g in GRUPOS:
            p = os.path.join(PROGRAMA, g, nombre)
            if os.path.exists(p):
                return p
    return os.path.join(PROGRAMA, nombre)


_COMPILADO = {}


def compilado(ruta):
    """(22-dic, mejora 2544; MEDIDO: compilar build_trailers.py —16.800 líneas— son 0,16 s y se hacía en CADA plan: 3
    para los metadatos, el plan previo y uno por plantilla) El código ya compilado de un .py que se corre con exec: se
    compila UNA vez por proceso y otra vez solo si el archivo cambia (fecha y tamaño)."""
    st = os.stat(ruta)
    sello = (st.st_mtime_ns, st.st_size)
    c = _COMPILADO.get(ruta)
    if c is None or c[0] != sello:
        with open(ruta, encoding="utf-8") as f:
            c = _COMPILADO[ruta] = (sello, compile(f.read(), ruta, "exec"))
    return c[1]


def _escritorio():
    for d in (os.path.join(os.path.expanduser("~"), "Desktop"), os.path.join(os.path.expanduser("~"), "Escritorio"),
              os.path.join(os.environ.get("OneDrive", ""), "Desktop") if os.environ.get("OneDrive") else ""):
        if d and os.path.isdir(d):
            return d
    return os.path.expanduser("~")


def guardar_proyecto(pm):
    """(17-dic, auditoría; regla: nunca pm.SaveProject() sobre «Untitled Project» —sale «Crear proyecto» y la API de
    DaVinci se cuelga—) pm.SaveProject() solo si el proyecto abierto tiene nombre de verdad; si no, False sin tocarlo.
    Todas las llamadas del programa pasan por aquí."""
    try:
        p = pm.GetCurrentProject()
        n = str(p.GetName() if p is not None else "").strip().lower()
    except Exception:
        return False
    if not n or n.startswith(("untitled project", "proyecto sin t", "sin titulo", "sin título")):
        return False
    return pm.SaveProject()


def leer_config():
    """(17-dic, auditoría) Los ajustes. La ventana y el proceso del armado leen, cambian un ajuste y guardan: si la
    lectura fallaba un instante (el otro lo estaba reemplazando) devolvía {} y lo que se guardaba después dejaba
    config.json sin la carpeta de terminados, la caché de DaVinci… Ahora reintenta y, si sigue ilegible, usa la copia
    del último guardado bueno (config.json.bak)."""
    import time
    for vez in range(4):
        try:
            with open(CONFIG, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            break
        except Exception:
            time.sleep(0.05 * (vez + 1))
    if os.path.exists(CONFIG):
        try:
            with open(CONFIG + ".bak", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def guardar_config(d):
    """(17-dic, auditoría) Con un temporal de ESTE proceso e hilo (el «config.json.tmp» de todos chocaba entre la ventana
    y el armado, como el que se arregló en analizar_material._guardar_json el 15-dic) y reintentando si Windows tiene
    el archivo abierto; deja también la copia config.json.bak."""
    import threading
    import time
    os.makedirs(DATOS, exist_ok=True)
    texto = json.dumps(d, ensure_ascii=False, indent=2)
    tmp = "%s.%d-%d.tmp" % (CONFIG, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(texto)
        fin = time.monotonic() + 3.0
        while True:
            try:
                os.replace(tmp, CONFIG)
                break
            except PermissionError:
                if time.monotonic() > fin:
                    raise
                time.sleep(0.05)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    try:
        with open(CONFIG + ".bak", "w", encoding="utf-8") as f:
            f.write(texto)
    except OSError:
        pass


def _base():
    """La carpeta de trabajo (1 MATERIAL): POR DENTRO (datos/trabajo), nada a la vista. Desde el codigo tambien (16-nov:
    la carpeta del proyecto solo tiene PROGRAMA y INSTALADORES): PROGRAMA/datos/trabajo."""
    if os.environ.get("TRAILER_BASE"):
        return os.path.abspath(os.environ["TRAILER_BASE"])
    return os.path.join(DATOS, "trabajo")


def _salida():
    """Donde quedan los eventos terminados (lo unico a la vista): el Escritorio, o la carpeta elegida en Ajustes. Igual
    desde el codigo (antes salian en la carpeta del proyecto)."""
    if os.environ.get("TRAILER_SALIDA"):
        return os.path.abspath(os.environ["TRAILER_SALIDA"])
    if os.environ.get("TRAILER_BASE"):
        return BASE
    elegida = leer_config().get("carpeta_terminados")
    if elegida and os.path.isdir(elegida):
        return elegida
    return os.path.join(CASA, "EVENTOS TERMINADOS") if CASA else _escritorio()


BASE = _base()
MATERIAL = os.path.join(BASE, "1 MATERIAL")
CARPETAS = {"foto": os.path.join(MATERIAL, "FOTOS"),
            "video": os.path.join(MATERIAL, "VIDEOS"),
            "dron": os.path.join(MATERIAL, "DRON")}
SALIDA = _salida()

# (19-nov, la persona: «deja en Ajustes si activo o no los proxies; si los activo, la ruta es en Videos: crea la carpeta y
# pon ahi todos los proxies de cualquier evento, plantilla o lo que sea») una sola carpeta para todos, a la vista
NOMBRE_PROXIES = "PROXIES TRAILER AUTOMATICO"
PROXIES_VIEJOS = os.path.join(BASE, "PROXIES")      # donde iban antes (por dentro): se mudan a la de Videos


_VIDEOS = []


def carpeta_videos():
    """La carpeta Videos del usuario (Windows: la de verdad, aunque este en otro disco u OneDrive; Mac: Peliculas).
    (1.9.32, MEDIDO: la primera llamada a SHGetKnownFolderPath frenaba la ventana ~0,2 s al armar Ajustes) se busca una vez."""
    if not _VIDEOS:
        _VIDEOS.append(_buscar_videos())
    return _VIDEOS[0]


def _buscar_videos():
    if ES_MAC:
        return os.path.join(os.path.expanduser("~"), "Movies")
    if ES_WIN:
        try:
            import ctypes
            from ctypes import wintypes
            import uuid
            guid = uuid.UUID("{18989B1D-99B5-455B-841C-AB7C74E4DDFC}")          # FOLDERID_Videos

            class GUID(ctypes.Structure):
                _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD),
                            ("d4", ctypes.c_ubyte * 8)]
            g = GUID(guid.fields[0], guid.fields[1], guid.fields[2],
                     (ctypes.c_ubyte * 8).from_buffer_copy(guid.bytes[8:]))
            p = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0:
                ruta = p.value
                ctypes.windll.ole32.CoTaskMemFree(p)
                if ruta and os.path.isdir(ruta):
                    return ruta
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Videos")


def proxies_activos():
    """Ajustes > Video > «Proxies para editar» (encendido de fabrica)."""
    return leer_config().get("proxies_activos", True) is not False


def cache_activa():
    """(1.9.28, la persona: «agrega la opción de activar o desactivar el caché de los videos») Ajustes > Video > «Caché de
    render para editar» (encendido de fabrica): DaVinci guarda en disco lo ya calculado (ruido, color, Fusion) y la
    edicion va fluida, pero ocupa GB. Apagado, el proyecto queda sin cache de render. (2-dic, la persona: «deja
    desactivado el render cache automático o inteligente ya que nunca lo usaré») APAGADO de fábrica: solo con el
    interruptor encendido a propósito (cache_render True)."""
    return leer_config().get("cache_render", False) is True


def carpeta_proxies():
    """Videos/PROXIES TRAILER AUTOMATICO: los proxies de todos los eventos y plantillas (con casa: <casa>/Proxies)."""
    return os.path.join(CASA, "Proxies") if CASA else os.path.join(carpeta_videos(), NOMBRE_PROXIES)


def _tam(ruta, tam):
    if tam is not None:
        return int(tam)
    try:
        return os.path.getsize(ruta)
    except OSError:
        return 0


def ruta_proxy(original, tam=None):
    """El proxy de un video: <nombre>_<huella>_proxy.mov en carpeta_proxies(). (19-nov) La huella es el NOMBRE del
    archivo y su tamaño, no su carpeta: si la persona mueve el evento (D:\\XV -> D:\\TERMIANDO\\XV) su proxy sigue sirviendo."""
    import hashlib
    nombre = os.path.basename(original)
    h = hashlib.sha1(("%s|%d" % (nombre.lower(), _tam(original, tam))).encode("utf-8")).hexdigest()[:12]
    return os.path.join(carpeta_proxies(), "%s_%s_proxy.mov" % (os.path.splitext(nombre)[0][:60], h))


def ruta_proxy_vieja(original, tam=None):
    """El nombre de antes del 19-nov (la huella llevaba la ruta entera): para pasarlos al de ahora."""
    import hashlib
    h = hashlib.sha1(("%s|%d" % (os.path.normcase(os.path.abspath(original)), _tam(original, tam))).encode("utf-8")
                     ).hexdigest()[:12]
    return os.path.join(carpeta_proxies(), "%s_%s_proxy.mov" % (os.path.splitext(os.path.basename(original))[0][:60], h))
TERMINADOS = SALIDA                                # el disco donde salen los videos (espacio para el render)
PREFIJO_TERMINADO = "EVENTO TERMINADO - "
VIDEOS_EVENTO = "VIDEO TERMINADO"
PLANTILLAS_EVENTO = "PLANTILLAS DE LOS VIDEOS"


def limpiar_nombre(texto, otro="evento"):
    """Un nombre que sirve de carpeta en Windows y en Mac."""
    import re
    return re.sub(r'[\\/:*?"<>|]+', " ", str(texto or "")).strip(" .") or otro


def carpeta_terminado(evento):
    """Escritorio/EVENTO TERMINADO - <evento>: lo unico que ve la persona."""
    return os.path.join(SALIDA, PREFIJO_TERMINADO + limpiar_nombre(evento))


def videos_terminados(evento):
    return os.path.join(carpeta_terminado(evento), VIDEOS_EVENTO)


# (21-dic, mejora 2506; la persona: «ordena mejor las carpetas del evento») VIDEO TERMINADO por dentro, en grupos: los
# videos se renderizan en VIDEO TERMINADO como siempre y, al terminar el armado (o «Renderizar lo editado»), cada uno
# pasa a su carpeta (ordenar_videos). Quien busca los videos mira también dentro (videos_del_evento, evento_de_video).
SUB_VIDEOS = ("1 TRAILERS", "2 VERTICALES", "3 VIDEOS LARGOS", "4 DRON")
EXT_VIDEO = (".mp4", ".mov")


def videos_en_grupos():
    try:
        import mejoras
        return mejoras.activa(2506)
    except Exception:
        return False


def subcarpeta_video(nombre):
    """La carpeta de VIDEO TERMINADO donde va un video, por su nombre (rutas.nombre_entrega o nombre_video)."""
    import re
    n = os.path.splitext(os.path.basename(str(nombre or "")))[0].upper()
    if n.startswith("VIDEO DRON"):
        return SUB_VIDEOS[3]
    if "VERTICAL" in n.replace("HORIZONTAL", ""):
        return SUB_VIDEOS[1]
    m = re.search(r"(\d+)\s*MIN", n)
    if n.startswith("VIDEO LARGO") or "PELICULA" in n or (m and int(m.group(1)) >= LARGO_DESDE_MIN):
        return SUB_VIDEOS[2]
    return SUB_VIDEOS[0]


def videos_del_evento(evento):
    """Todos los videos de VIDEO TERMINADO del evento: los sueltos y los de sus carpetas (SUB_VIDEOS)."""
    base = videos_terminados(evento)
    out = []
    for d in [base] + [os.path.join(base, s) for s in SUB_VIDEOS]:
        try:
            out += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith(EXT_VIDEO)
                    and os.path.isfile(os.path.join(d, f))]
        except OSError:
            pass
    return out


def _guarda_el_de_antes(nuevo, sitio, log=print):
    """(28-dic, PASÓ en la boda 62: el de 15 min, armado otro día, salió «VIDEO LARGO MI BODA» como el de 30 y lo reemplazó; el archivo se perdió) El
    nombre solo dice cuál es cuando los dos salen en el MISMO armado. Antes de ocupar ese sitio: si lo que hay ahí es OTRO video (dura distinto), se
    queda con su nombre y lo que dura, «VIDEO LARGO MI BODA (30 MIN)». El mismo video rearmado sí se reemplaza, como siempre."""
    base = os.path.splitext(sitio)[0]
    hay = [base + e for e in EXT_VIDEO if os.path.isfile(base + e)]
    if not hay:
        return
    dura = duracion(nuevo)
    otro = lambda a, b: not a or not b or abs(a - b) > max(1.5, 0.01 * max(a, b))      # noqa: E731  (si no se puede leer, se guarda: nunca se pierde)
    for v in hay:
        d = duracion(v)
        if not otro(d, dura):
            continue
        cuanto = "ANTERIOR" if not d else "%d MIN" % round(d / 60.0) if d >= 50 else "%d S" % round(d)
        k, e = 1, os.path.splitext(v)[1]
        while True:
            a = "%s (%s%s)%s" % (base, cuanto, "" if k == 1 else " %d" % k, e)
            if not os.path.isfile(a) or not otro(duracion(a), d):
                break
            k += 1
        os.replace(v, a)
        log("«%s» es otro video del evento: se queda como «%s»." % (os.path.basename(v), os.path.basename(a)))


def ordenar_videos(evento, videos=None, log=print):
    """Pasa cada video suelto de VIDEO TERMINADO a su carpeta (SUB_VIDEOS); el de este armado reemplaza al de antes con
    el mismo nombre (como al rearmar). Nunca toca otra carpeta (p. ej. «VIDEO TERMINADO (ANTES …)»). videos: la lista
    [(linea, ok, ruta)] del armado, que vuelve con las rutas nuevas. Apagada la mejora 2506, todo queda como está."""
    if not evento or not videos_en_grupos():
        return videos
    base = videos_terminados(evento)
    nuevas, movidos = {}, 0
    try:
        sueltos = [f for f in os.listdir(base) if f.lower().endswith(EXT_VIDEO) and os.path.isfile(os.path.join(base, f))]
    except OSError:
        sueltos = []
    for f in sueltos:
        o = os.path.join(base, f)
        d = os.path.join(base, subcarpeta_video(f), f)
        try:
            os.makedirs(os.path.dirname(d), exist_ok=True)
            _guarda_el_de_antes(o, d, log)
            os.replace(o, d)
            nuevas[os.path.normcase(o)] = d
            movidos += 1
        except OSError as ex:
            log("Aviso: %s quedó suelto en VIDEO TERMINADO (%s)." % (f, ex))
    if movidos:
        log("VIDEO TERMINADO en carpetas: %d video%s a %s." % (
            movidos, "" if movidos == 1 else "s", ", ".join(sorted({os.path.basename(os.path.dirname(x))
                                                                    for x in nuevas.values()}))))
    if videos is None:
        return None
    out = []
    for v in videos:
        v = list(v)
        if len(v) > 2 and v[2]:
            r = str(v[2])
            v[2] = nuevas.get(os.path.normcase(r)) or nuevas.get(os.path.normcase(os.path.splitext(r)[0] + ".mp4")) or r
        out.append(tuple(v))
    return out


PLANTILLAS_DENTRO = "plantillas_eventos"           # (7-dic) DATOS/plantillas_eventos/<evento>: los .drp de cada video


def plantillas_evento(evento):
    """Un proyecto de DaVinci por video (.drp, solo esa linea), por si hay que corregir algo. (7-dic, la persona: «al
    terminar un proyecto solo los videos terminados dame») van POR DENTRO del programa (DATOS/plantillas_eventos/
    <evento>), no en EVENTO TERMINADO. Las de un evento de antes (hasta la 1.9.91, en su carpeta de fuera) se pasan
    adentro la primera vez que se piden, y la carpeta de fuera se quita si queda vacía."""
    dentro = os.path.join(DATOS, PLANTILLAS_DENTRO, limpiar_nombre(evento))
    fuera = plantillas_evento_fuera(evento)
    if os.path.isdir(fuera):
        import shutil
        try:
            os.makedirs(dentro, exist_ok=True)
            for f in os.listdir(fuera):
                o, d = os.path.join(fuera, f), os.path.join(dentro, f)
                if os.path.exists(d):            # ya hay una más nueva adentro: la de fuera sobra
                    if os.path.getmtime(o) <= os.path.getmtime(d):
                        os.remove(o) if os.path.isfile(o) else None
                        continue
                    os.remove(d) if os.path.isfile(d) else None
                shutil.move(o, d)
            os.rmdir(fuera)
        except OSError:
            pass                                 # un .drp abierto en DaVinci: se intenta la próxima vez
    return dentro


def plantillas_evento_fuera(evento):
    """Donde iban hasta la 1.9.91: EVENTO TERMINADO - <evento>/PLANTILLAS DE LOS VIDEOS."""
    return os.path.join(carpeta_terminado(evento), PLANTILLAS_EVENTO)


def por_dentro(evento, que):
    """(7-dic, la persona: «al terminar un proyecto solo los videos terminados dame») lo que el programa hace para revisar
    (HOJAS DE CONTACTO, REVISAR): DATOS/eventos_extras/<evento>/<que>, no en EVENTO TERMINADO."""
    return os.path.join(DATOS, "eventos_extras", limpiar_nombre(evento), que)


def evento_de_video(ruta):
    """El evento de un video terminado (…/EVENTO TERMINADO - <evento>/VIDEO TERMINADO[/<carpeta>]/<video>)."""
    d = os.path.dirname(os.path.abspath(ruta))
    for _ in range(3):                           # (mejora 2506) también desde 1 TRAILERS, 2 VERTICALES…
        d = os.path.dirname(d)
        n = os.path.basename(d)
        if n.startswith(PREFIJO_TERMINADO):
            return n[len(PREFIJO_TERMINADO):]
    return os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(ruta))))


def eventos_plantillas_dentro():
    """[(fecha, evento)] de las carpetas de DATOS/plantillas_eventos (el nombre limpio del evento)."""
    base = os.path.join(DATOS, PLANTILLAS_DENTRO)
    out = []
    try:
        for f in os.listdir(base):
            if os.path.isdir(os.path.join(base, f)):
                out.append((os.path.getmtime(os.path.join(base, f)), f))
    except OSError:
        pass
    return out


def etiqueta_de(nombre_linea):
    """La version de una linea de DaVinci, en corto: «1min» o «VERTICAL 1min». Entiende los dos nombres: el de antes
    («BODA - 1min», «BODA - VERTICAL 1min») y el de la 1.5.7, igual al del video («BODA - VIDEO FINAL 1 MIN»)."""
    import re
    e = str(nombre_linea).split(" - ")[-1].strip()
    m = re.match(r"VIDEO FINAL (VERTICAL |HORIZONTAL )?(\d+) MIN$", e, re.I)
    if m:
        return ("VERTICAL " if (m.group(1) or "").upper().startswith("V") else "") + "%smin" % m.group(2)
    # (21-dic, VISTO en la prueba de todas las plantillas: la línea «… - VIDEO FINAL HORIZONTAL PELICULA» daba su nombre
    # entero —su .drt salió «VIDEO FINAL HORIZONTAL VIDEO FINAL HORIZONTAL PELICULA» y no casaba con la versión
    # «pelicula» de la ventana—) la película es «pelicula», como su versión
    if re.match(r"VIDEO FINAL (HORIZONTAL )?PEL[IÍ]CULA$", e, re.I):
        return "pelicula"
    return e


def nombre_linea(evento, etiqueta):
    """(1.5.7) La linea en DaVinci se llama como su video: «BODA 7 NOVIEMBRE - VIDEO FINAL 1 MIN»."""
    return "%s - %s" % (evento, nombre_video(etiqueta))


def es_plantilla(nombre_linea):
    """True si esa línea (o etiqueta) es de una plantilla de referencia, se llame «PLANTILLA 3» o «DESCARGA 5» (las que
    sube la persona llevan el nombre de su archivo): tiene su carpeta en plantillas_ref. UN solo sitio lo decide
    (26-nov, VISTO: lineas_del_evento y plantillas_a_mp4 solo conocían «PLANTILLA …» y las «DESCARGA» de la persona se
    quedaron sin su .drp editable y sin pasar a MP4)."""
    import re
    e = etiqueta_de(nombre_linea).upper()
    if e.startswith("PLANTILLA"):
        return True
    if e.startswith("VIDEO DRON"):           # (mejora 2350) el video de dron: su .drp y su MP4, como una plantilla
        return True
    if re.match(r"(VERTICAL )?\d+\s*MIN$", e):
        return False
    base_e = e.removesuffix(" HORIZONTAL")
    try:
        return any(os.path.isdir(os.path.join(d, "plantillas_ref", base_e)) for d in (DATOS, RECURSOS))
    except Exception:
        return False


def es_video_plantilla(nombre_archivo):
    """True si ese video terminado es de plantilla: «PLANTILLA 1 VERTICAL - 2026-11-15», «DESCARGA 5 VERTICAL - …»."""
    import re
    n = os.path.splitext(os.path.basename(str(nombre_archivo)))[0].upper()
    if n.startswith(("TRAILER FINAL ", "VIDEO LARGO ")):    # (1.9.41) los de las versiones del programa
        return False
    # (26-nov) y los de hoy: «MI BODA 3», «ANA Y LUIS 3» (titulo_videos + el número de la plantilla)
    return not n.startswith("VIDEO FINAL") and bool(
        re.search(r" (VERTICAL|HORIZONTAL) - \d{4}-\d{2}-\d{2}$", n) or re.search(r"\S \d+$", n))


TITULO_TIPO = {"xv": "MIS XV", "boda": "MI BODA", "bautizo": "MI BAUTIZO", "graduacion": "MI GRADUACION",
               "cumpleanos": "MI CUMPLEAÑOS", "otro": "MI VIDEO"}
_TITULO = {"mt": None, "v": "MI EVENTO"}


def titulo_videos():
    """(26-nov, la persona: «los videos terminados deben decir MI BODA o el nombre de los novios, se lo pongo al
    principio, o MIS XV o el nombre de la quinceañera, y un número 1, 2, 3, 4 por cada plantilla») El nombre que la
    persona puso al empezar (estado «nombre_xv») o, si no puso, «MI BODA» / «MIS XV»... según el tipo de evento.
    Se lee del estado solo cuando el archivo cambió."""
    try:
        mt = os.path.getmtime(ESTADO)
        if mt != _TITULO["mt"]:
            import json
            with open(ESTADO, encoding="utf-8") as f:
                est = json.load(f)
            nombre = " ".join(str(est.get("nombre_xv") or "").split()).upper()
            _TITULO["v"] = limpiar_nombre(nombre, "") or TITULO_TIPO.get(str(est.get("tipo_evento") or "xv").lower(),
                                                                          "MI EVENTO")
            _TITULO["mt"] = mt
    except (OSError, ValueError):
        pass
    return _TITULO["v"]


LARGO_DESDE_MIN = 10      # (1.9.41) de 10 min en adelante es «VIDEO LARGO»; menos, «TRAILER FINAL»
_ENTREGA = {"mt": None, "v": {}}


def _versiones_entrega():
    try:
        mt = os.path.getmtime(ESTADO)
        if mt != _ENTREGA["mt"]:
            import json
            with open(ESTADO, encoding="utf-8") as f:
                _ENTREGA["v"] = json.load(f).get("versiones_entrega") or {}
            _ENTREGA["mt"] = mt
    except (OSError, ValueError):
        pass
    return _ENTREGA["v"]


def nombre_entrega(nombre_linea, minutos=None):
    """(1.9.41, la persona: «al guardar el video debería decir TRAILER FINAL con el nombre de la festejada y si no le
    pongo nombre dirá TRAILER FINAL MI BODA o MIS XV, sin importar si es de 1, 3 o 5 minutos; de 10 a 40 minutos, VIDEO
    LARGO con el nombre o con MI BODA / MIS XV») El nombre del ARCHIVO del video (las lineas de DaVinci y los .drp
    siguen con nombre_video). «… - 3min» -> «TRAILER FINAL ANA»; «… - 15min» -> «VIDEO LARGO ANA»; «… - VERTICAL 1min»
    -> «TRAILER FINAL ANA VERTICAL»; una plantilla (minutos = lo que dura) igual. Si en el mismo armado salen dos del
    mismo tipo (1 y 3 min, o una version y una plantilla), cada uno lleva lo suyo para no pisarse:
    «TRAILER FINAL ANA (1 MIN)», «TRAILER FINAL ANA (PLANTILLA 1)»."""
    import re
    e = etiqueta_de(nombre_linea).upper()
    if e.startswith("VIDEO DRON"):           # (mejora 2350, la persona: «un video de las tomas con dron») uno por evento
        return limpiar_nombre("VIDEO DRON %s" % titulo_videos(), "VIDEO DRON")
    plantilla = es_plantilla(nombre_linea)
    ve = _versiones_entrega()
    pls = [x for x in ve.get("plantillas") or [] if isinstance(x, dict)]
    if plantilla:
        base_p = e.removesuffix(" HORIZONTAL")
        vertical = not e.endswith(" HORIZONTAL")
        mio = next((x for x in pls if str(x.get("n", "")).upper() == base_p), None)
        if minutos is None:
            minutos = 30 if (mio or {}).get("largo") else 3
        sufijo = base_p
        try:                                 # (8-dic noche) como la llama la ventana: «HORIZONTAL 1», no «TRAILER
            import automaticas               # PLANTILLA 4»
            if base_p in automaticas.ORDEN_H:
                sufijo = automaticas.titulo(base_p).upper()
        except Exception:
            pass
    elif "PELICULA" in e.split():                # (mejora 2001) la película: un VIDEO LARGO; con otro largo, «(PELICULA)»
        minutos, vertical, sufijo = 20, e.startswith("VERTICAL"), "PELICULA"
    else:
        m = re.search(r"(\d+)\s*MIN", e)
        if not m:
            return nombre_video(nombre_linea)
        minutos = int(m.group(1))
        vertical = e.startswith("VERTICAL")
        sufijo = "%d MIN" % minutos
    largo = float(minutos) >= LARGO_DESDE_MIN
    nombre = "%s %s%s" % ("VIDEO LARGO" if largo else "TRAILER FINAL", titulo_videos(), " VERTICAL" if vertical else "")

    def mins(v):
        if "pelicula" in str(v).lower():
            return 20
        x = re.search(r"(\d+)", str(v))
        return int(x.group(1)) if x else 0
    iguales = len({v for v in ve.get("vertical" if vertical else "horizontal") or [] if (mins(v) >= LARGO_DESDE_MIN) == largo})
    iguales += sum(1 for x in pls if bool(x.get("vertical")) == vertical and bool(x.get("largo")) == largo)
    if iguales > 1:
        nombre += " (%s)" % sufijo
    return limpiar_nombre(nombre, "TRAILER FINAL")


def nombre_video(nombre_linea):
    """Como se llama el video (y su plantilla .drp), para reconocerlo rapido (la persona, 2026-11-16):
    «XV ANA 2026-11-08 - 15min» -> «VIDEO FINAL 15 MIN»; «... - VERTICAL 1min» -> «VIDEO FINAL VERTICAL 1 MIN».
    (19-nov, la persona: «tienes que explicarme si utilicé una plantilla o la edición, vertical u horizontal... solo
    renómbrala con la plantilla 1 y la fecha») «... - 1min» -> «VIDEO FINAL HORIZONTAL 1 MIN»; una de plantilla de
    Material, «BODA 2026-11-15 - PLANTILLA 1» -> «PLANTILLA 1 VERTICAL - 2026-11-15» (todas en la misma carpeta)."""
    import re
    import time as _t
    etiqueta = etiqueta_de(nombre_linea)
    e = etiqueta.upper()
    # (26-nov, VISTO en un armado de la persona: sus plantillas se llamaban «DESCARGA 5»... y sus videos VERTICALES de
    # 1080 x 1920 salieron como «VIDEO FINAL HORIZONTAL DESCARGA 5.mov») Una plantilla es la que tiene su carpeta en
    # plantillas_ref (la de la persona o la de fabrica), se llame como se llame; la linea de una horizontal acaba en
    # « HORIZONTAL» (armar_ref.armar) y la de una vertical no.
    if es_plantilla(nombre_linea):
        f = re.search(r"\d{4}-\d{2}-\d{2}", str(nombre_linea))
        n = re.match(r"PLANTILLA\s*(\d+)", e)
        if n:                                        # (26-nov) «MI BODA 3», «ANA Y LUIS 3»: titulo_videos + su número
            return "%s %s" % (titulo_videos(), n.group(1))
        if e.startswith("VIDEO DRON"):           # (mejora 2350) «VIDEO DRON - 2026-12-13»
            return "VIDEO DRON - %s" % (f.group(0) if f else _t.strftime("%Y-%m-%d"))
        base = limpiar_nombre(e.replace(" HORIZONTAL", ""), "PLANTILLA")
        return "%s %s - %s" % (base, "HORIZONTAL" if "HORIZONTAL" in e else "VERTICAL",
                               f.group(0) if f else _t.strftime("%Y-%m-%d"))
    vertical = e.startswith("VERTICAL")
    m = re.search(r"(\d+)\s*min", etiqueta, re.I)
    tiempo = ("%s MIN" % m.group(1)) if m else limpiar_nombre(e, "VIDEO")
    return "VIDEO FINAL %s%s" % ("VERTICAL " if vertical else "HORIZONTAL ", tiempo)

CAPTURAS = os.path.join(BASE, "CAPTURAS")          # fotos de la intro sacadas del video cuando no hay JPG (por dentro)
ANALISIS = os.path.join(DATOS, "analisis")
RESPALDOS = os.path.join(DATOS, "respaldos")
CLASIFICACION = os.path.join(DATOS, "CLASIFICACION_EVENTO.json")
ESTADO = os.path.join(ANALISIS, "estado_programa.json")
REGISTRO = os.path.join(DATOS, "registro", "registro.log")

RECURSOS = os.path.join(PROGRAMA, "recursos")
PLANTILLAS_DRP = os.path.join(RECURSOS, "plantillas", "EVENTOS CINEMA - PLANTILLAS.drp")
FUENTES = os.path.join(RECURSOS, "fuentes")

# Musica, SFX y la fuente con licencia: los trae el instalador COMPLETO (el que se comparte a mano) y al instalar se guardan FUERA
# del programa, asi las actualizaciones publicas (que no los traen) no los borran. Windows: %LOCALAPPDATA%\TrailerAutomatico.
# Mac: /Users/Shared/TrailerAutomatico (la app de /Applications la reemplaza cada .pkg). En el codigo: recursos/ como siempre.
if CONGELADO and ES_MAC and not CASA:                # (30-dic: con casa, dentro de ella, como en Windows)
    PROTEGIDOS = "/Users/Shared/TrailerAutomatico"
elif CONGELADO:
    PROTEGIDOS = DATOS
else:
    PROTEGIDOS = RECURSOS
# (26-nov, VISTO en un equipo recien instalado) el credito de la intro («UN FILM DE» / «CINEMA PRODUCTIONS», macro
# MultiText de las plantillas) usa LEMON MILK Light y Bold; el programa no las traia y, sin ellas, Fusion no puede
# procesar esa composicion: el render falla al 4 % en las dos lineas («No fue posible procesar la composición Fusion»).
# (25-dic) LEMON MILK no se puede repartir en un programa que se vende (© MARSNEV, «All rights reserved»): ya no va en él. Donde esté
# instalada se sigue usando (esos videos no cambian) y en los demás equipos va su pareja, Outfit (OFL), la más parecida de 33 familias
# medidas letra a letra. En DaVinci se cambia en la COPIA de cada evento (packs.parejas_de_letra), nunca en la plantilla
EN_LUGAR_DE = {"LEMONMILK-Light.otf": "Outfit-Light.ttf", "LEMONMILK-Bold.otf": "Outfit-ExtraBold.ttf"}


def _con_archivos(d):
    try:
        return any(not f.startswith(".") for f in os.listdir(d))
    except OSError:
        return False


AUDIO = os.path.join(PROTEGIDOS, "audio") if _con_archivos(os.path.join(PROTEGIDOS, "audio")) \
    else os.path.join(RECURSOS, "audio")          # musica y SFX de las plantillas (para reenlazar en otra compu)


def carpetas_fuentes():
    """Donde buscar las fuentes de los titulos: las del programa y las que una version vieja guardo aparte."""
    return [d for d in (FUENTES, os.path.join(PROTEGIDOS, "fuentes")) if os.path.isdir(d)]


def carpetas_fuentes_equipo():
    """Las carpetas de las letras INSTALADAS en este equipo: las del sistema, las de la persona, las de Fusion y, con casa, la del programa."""
    if ES_WIN:
        ap, pd = os.environ.get("APPDATA", ""), os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
        r = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
             os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
             os.path.join(ap, "Blackmagic Design", "DaVinci Resolve", "Support", "Fusion", "Fonts"),
             os.path.join(pd, "Blackmagic Design", "DaVinci Resolve", "Fusion", "Fonts")]
        return r + ([os.path.join(DATOS, "fuentes_windows")] if CASA else [])       # ahí las pone motor.instalar_fuentes
    return ["/Library/Fonts", "/System/Library/Fonts", "/System/Library/Fonts/Supplemental", os.path.join(os.path.expanduser("~"), "Library", "Fonts")]


def archivo_de_letra(nombre):
    """(25-dic) La ruta de una letra por el nombre de su archivo: la del programa; si es de las que no se reparten, la instalada en el
    equipo y, si no está, la de su pareja (EN_LUGAR_DE)."""
    pareja = EN_LUGAR_DE.get(nombre)
    for d in (carpetas_fuentes_equipo() if pareja else carpetas_fuentes()):
        ruta = os.path.join(d, nombre)
        if os.path.isfile(ruta):
            return ruta
    return archivo_de_letra(pareja) if pareja else os.path.join(FUENTES, nombre)


def guardar_protegidos(log=print):
    """Instalado: copia (Mac) o mueve (Windows) la musica que trae el instalador completo a PROTEGIDOS.
    No pisa lo que ya hay. Devuelve cuantos archivos guardo."""
    if not CONGELADO:
        return 0
    import shutil
    n = 0
    for sub in ("audio",):
        origen = os.path.join(RECURSOS, sub)
        if not os.path.isdir(origen):
            continue
        destino = os.path.join(PROTEGIDOS, sub)
        os.makedirs(destino, exist_ok=True)
        for f in os.listdir(origen):
            o, d = os.path.join(origen, f), os.path.join(destino, f)
            if os.path.isfile(o) and not (os.path.exists(d) and os.path.getsize(d) == os.path.getsize(o)):
                try:
                    shutil.copy2(o, d)
                    n += 1
                except OSError as ex:
                    log("No pude guardar %s: %s" % (f, ex))
    # (2-dic) Mac: las plantillas de fabrica que trae el .dmg completo tambien van aparte: la actualizacion publica
    # cambia la app entera (ditto) y no las trae (su musica tiene dueño). En Windows el instalador ya pasa de la version
    # vieja a la nueva lo que esta no trae (Instalador.cs), asi que no se copian (serian 186 MB repetidos)
    origen = os.path.join(RECURSOS, "plantillas_ref")
    if ES_MAC and os.path.isdir(origen):
        destino = os.path.join(PROTEGIDOS, "plantillas_ref")
        for raiz, _c, fs in os.walk(origen):
            for f in fs:
                if f.startswith(".") or f.lower() == "desktop.ini":
                    continue
                o = os.path.join(raiz, f)
                d = os.path.join(destino, os.path.relpath(o, origen))
                if os.path.exists(d) and os.path.getsize(d) == os.path.getsize(o):
                    continue
                try:
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    shutil.copy2(o, d)
                    n += 1
                except OSError as ex:
                    log("No pude guardar la plantilla %s: %s" % (f, ex))
    if n:
        log("Música, SFX y plantillas guardadas aparte (%d archivos): las actualizaciones no las tocan." % n)
    return n
DCTL = os.path.join(PROGRAMA, "dctl")


def perfiles():
    """perfiles_evento.json: el de la persona (en datos) si lo edito, si no el que trae el programa."""
    propio = os.path.join(DATOS, "perfiles_evento.json")
    return propio if os.path.exists(propio) else os.path.join(CONFIG_PROG, "perfiles_evento.json")


def version():
    try:
        with open(os.path.join(CONFIG_PROG, "version.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return "dev"


# ---------------------------------------------------------------- DaVinci Resolve segun el sistema
if ES_MAC:
    SCRIPT_API = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting"
    SCRIPT_LIB = "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so"
    DIR_LUT = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"
    RESOLVE_APP = "/Applications/DaVinci Resolve/DaVinci Resolve.app"
    for _d in ("/opt/homebrew/bin", "/usr/local/bin"):          # Finder no pasa el PATH de Homebrew
        if os.path.isdir(_d) and _d not in os.environ.get("PATH", "").split(os.pathsep):
            os.environ["PATH"] = _d + os.pathsep + os.environ.get("PATH", "")
elif ES_WIN:
    SCRIPT_API = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"
    SCRIPT_LIB = r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll"
    DIR_LUT = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\LUT"
    RESOLVE_APP = r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe"
else:
    SCRIPT_API = "/opt/resolve/Developer/Scripting"
    SCRIPT_LIB = "/opt/resolve/libs/Fusion/fusionscript.so"
    DIR_LUT = "/opt/resolve/LUT"
    RESOLVE_APP = "/opt/resolve/bin/resolve"
def carpetas_davinci():
    """(30-nov, REPORTE de un cliente con DaVinci 21.2 instalado: «No encuentro DaVinci Resolve Studio en esta
    computadora») Donde puede estar DaVinci en Windows ademas de la ruta de siempre: la carpeta que Windows guarda al
    instalarlo (InstallLocation en «Programas») y Program Files de otros discos."""
    out = []
    if not ES_WIN:
        return out
    try:
        import winreg
        for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for base in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                         r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
                try:
                    k = winreg.OpenKey(raiz, base)
                except OSError:
                    continue
                with k:
                    i = 0
                    while True:
                        try:
                            sub = winreg.EnumKey(k, i)
                        except OSError:
                            break
                        i += 1
                        try:
                            with winreg.OpenKey(k, sub) as s:
                                nombre = str(winreg.QueryValueEx(s, "DisplayName")[0] or "").lower()
                                if "davinci resolve" not in nombre or any(
                                        x in nombre for x in ("renderer", "panels", "project server", "keyboard")):
                                    continue
                                loc = str(winreg.QueryValueEx(s, "InstallLocation")[0] or "").rstrip("\\/")
                        except OSError:
                            continue
                        if loc and loc not in out:
                            out.append(loc)
    except Exception:
        pass
    # (1.9.27, el mismo cliente con 1.9.26 instalado en Z:) el instalador de DaVinci (MSI) deja InstallLocation VACIO:
    # la carpeta de verdad la dicen el Resolve abierto, el «abrir con» de los .drp y la de cualquier disco
    for d in _davinci_abierto() + _davinci_por_drp():
        if d and d not in out:
            out.append(d)
    for letra in _discos():
        for sub in (r"Program Files\Blackmagic Design\DaVinci Resolve",
                    r"Program Files (x86)\Blackmagic Design\DaVinci Resolve",
                    r"Blackmagic Design\DaVinci Resolve", r"DaVinci Resolve", r"DaVinci Resolve Studio",
                    r"Programas\Blackmagic Design\DaVinci Resolve", r"Program Files\DaVinci Resolve"):
            d = r"%s:\%s" % (letra, sub)
            if d not in out and os.path.isdir(d):
                out.append(d)
    return out


def _discos():
    """Las letras de los discos fijos (C primero)."""
    try:
        import ctypes
        mapa = ctypes.windll.kernel32.GetLogicalDrives()
        letras = [chr(65 + i) for i in range(26) if mapa >> i & 1]
        fijos = [x for x in letras if ctypes.windll.kernel32.GetDriveTypeW("%s:\\" % x) == 3]       # solo fijos (uno de red caido congela)
        return sorted(fijos, key=lambda x: (x != "C", x))
    except Exception:
        return list("CDEFGH")


def _davinci_por_drp():
    """La carpeta de Resolve.exe segun Windows abre los .drp / .drt (HKCR\\ResolveDrpFile\\shell\\open\\command)."""
    out = []
    try:
        import winreg
        for clave in (r"ResolveDrpFile\shell\open\command", r"ResolveTimelineFile\shell\open\command",
                      r"ResolveDrpFile\DefaultIcon", r"Applications\Resolve.exe\shell\open\command"):
            try:
                v = str(winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, clave) or "")
            except OSError:
                continue
            m = __import__("re").search(r'"?([^"]*?resolve\.exe)', v, __import__("re").I)
            if m:
                d = os.path.dirname(m.group(1).strip())
                if d and d not in out:
                    out.append(d)
    except Exception:
        pass
    return out


def _davinci_abierto():
    """La carpeta del Resolve.exe abierto (Toolhelp + QueryFullProcessImageNameW: sin lanzar nada)."""
    try:
        import ctypes
        from ctypes import wintypes

        class Entrada(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                        ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                        ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", wintypes.WCHAR * 260)]
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entrada)]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                   ctypes.POINTER(wintypes.DWORD)]
        foto = k32.CreateToolhelp32Snapshot(0x2, 0)
        if not foto or foto == wintypes.HANDLE(-1).value:
            return []
        pids, e = [], Entrada()
        e.dwSize = ctypes.sizeof(Entrada)
        try:
            sigue = k32.Process32FirstW(foto, ctypes.byref(e))
            while sigue:
                if e.szExeFile.lower() == "resolve.exe":
                    pids.append(int(e.th32ProcessID))
                sigue = k32.Process32NextW(foto, ctypes.byref(e))
        finally:
            k32.CloseHandle(foto)
        out = []
        for pid in pids:
            h = k32.OpenProcess(0x1000, False, pid)             # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                continue
            try:
                buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
                if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                    d = os.path.dirname(buf.value)
                    if d not in out:
                        out.append(d)
            finally:
                k32.CloseHandle(h)
        return out
    except Exception:
        return []


_DAVINCI_RECORDADO = os.path.join(DATOS, "davinci_carpeta.txt")


def buscar_davinci():
    """(1.9.27) La fusionscript.dll que sirve, en este orden: RESOLVE_SCRIPT_LIB (si existe), la ruta de siempre, la
    carpeta que se recordo la vez anterior y carpetas_davinci(). Deja SCRIPT_LIB y RESOLVE_APP apuntando ahi (para
    conectar Y para abrir DaVinci) y recuerda la carpeta si no es la de siempre. '' si no hay."""
    global SCRIPT_LIB, RESOLVE_APP
    if not ES_WIN:
        return SCRIPT_LIB if os.path.exists(SCRIPT_LIB) else ""
    cand = []
    env = os.environ.get("RESOLVE_SCRIPT_LIB", "")
    if env:
        cand.append(os.path.dirname(env))
    cand.append(os.path.dirname(SCRIPT_LIB))
    try:
        with open(_DAVINCI_RECORDADO, encoding="utf-8") as f:
            cand.append(f.read().strip())
    except Exception:
        pass
    vistos = set()

    def probar(d):
        k = os.path.normcase(d or "")
        if not d or k in vistos:
            return ""
        vistos.add(k)
        return os.path.join(d, "fusionscript.dll") if os.path.isfile(os.path.join(d, "fusionscript.dll")) else ""

    lib = next((x for x in map(probar, cand) if x), "")
    if not lib:
        lib = next((x for x in map(probar, carpetas_davinci()) if x), "")
    if lib:
        d = os.path.dirname(lib)
        SCRIPT_LIB = lib
        if os.path.isfile(os.path.join(d, "Resolve.exe")):
            RESOLVE_APP = os.path.join(d, "Resolve.exe")
        if os.path.normcase(d) != os.path.normcase(r"C:\Program Files\Blackmagic Design\DaVinci Resolve"):
            try:
                os.makedirs(DATOS, exist_ok=True)
                with open(_DAVINCI_RECORDADO, "w", encoding="utf-8") as f:
                    f.write(d)
            except Exception:
                pass
    return lib


if os.environ.get("TRAILER_SIN_DAVINCI") == "1":
    # (21-dic, VISTO probando: probar_arrastre «sin DaVinci» le daba una RESOLVE_SCRIPT_LIB que no existe, pero desde la
    # 1.9.27 buscar_davinci encontraba el de siempre y el evento de mentira se armaba Y renderizaba en el DaVinci de la
    # persona —un proyecto «XV 2026-10-17» de más—) las pruebas lo piden así: como si DaVinci no estuviera instalado
    # (ni se conecta ni se abre)
    SCRIPT_LIB = os.path.join(DATOS, "sin_davinci", "fusionscript.dll")
    RESOLVE_APP = os.path.join(DATOS, "sin_davinci", "Resolve.exe")

    def carpetas_davinci():
        return []

    def buscar_davinci():
        return ""

if ES_WIN and os.environ.get("TRAILER_PROBAR_DAVINCI_EN"):
    # prueba: DaVinci instalado SOLO en esa carpeta (p. ej. un enlace a la de verdad), como el cliente de Z:
    _PRUEBA_DV = os.environ["TRAILER_PROBAR_DAVINCI_EN"]
    SCRIPT_LIB = os.path.join(_PRUEBA_DV, "no_esta", "fusionscript.dll")
    RESOLVE_APP = os.path.join(_PRUEBA_DV, "no_esta", "Resolve.exe")
    _carpetas_reales = carpetas_davinci

    def carpetas_davinci():
        sistema = os.path.normcase(r"C:\Program Files\Blackmagic Design\DaVinci Resolve")
        return [_PRUEBA_DV] + [d for d in _carpetas_reales() if os.path.normcase(d) != sistema]
if ES_WIN and not os.path.exists(SCRIPT_LIB):
    try:
        buscar_davinci()
    except Exception:
        pass
DIR_LUT_MCP = os.path.join(DIR_LUT, "MCP")

# ffmpeg que trae el programa instalado (si no, el del sistema)
_ff = os.path.join(PROGRAMA, "ffmpeg")
if os.path.isfile(os.path.join(_ff, "ffmpeg.exe" if ES_WIN else "ffmpeg")):
    os.environ["PATH"] = _ff + os.pathsep + os.environ.get("PATH", "")

def contexto_ssl():
    """(4-dic) El contexto HTTPS de las descargas (actualizaciones, IA): con certifi si viene en el programa; si no, el del
    sistema y, en Mac, /etc/ssl/cert.pem (el Python de python.org compilado no trae certificados: sin esto las
    actualizaciones y las IA salian con CERTIFICATE_VERIFY_FAILED; la licencia ya lo hacia, licencia._ssl)."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    ctx = ssl.create_default_context()
    if ES_MAC:
        for ca in ("/etc/ssl/cert.pem", "/private/etc/ssl/cert.pem"):
            if os.path.isfile(ca):
                try:
                    ctx.load_verify_locations(ca)
                    break
                except Exception:
                    pass
    return ctx


def a_json(o):
    """default= de json.dump: los numeros y arreglos de numpy (float32, int64, ndarray) como los de Python. (23-nov) un
    float32 de las caras tumbaba el guardado del 9:16 y, con el, las plantillas enteras."""
    try:
        return o.tolist()
    except AttributeError:
        return str(o)


SIN_VENTANA = 0x08000000 if ES_WIN else 0          # que ffmpeg no abra ventanas negras en Windows
if ES_WIN and os.environ.get("TRAILER_PRIORIDAD") != "0":
    SIN_VENTANA |= 0x00008000                      # (23-nov) y con prioridad por encima de lo normal (ffmpeg, Ollama):
#                                                    un hijo NO hereda la prioridad alta del programa (liberar.prioridad)


def fuentes():
    """(1.5.7) Donde esta el material del evento: las carpetas soltadas, DONDE ESTAN (no se copian; sus archivos se
    renombran en su sitio) y las capturas de la intro. Las carpetas viven en el estado («carpetas»)."""
    try:
        with open(ESTADO, encoding="utf-8") as f:
            carpetas = json.load(f).get("carpetas") or []
    except Exception:
        carpetas = []
    out = [c for c in carpetas if isinstance(c, str) and os.path.isdir(c)]
    if os.path.isdir(CAPTURAS):
        out.append(CAPTURAS)
    return out


def crear_carpetas():
    for d in list(CARPETAS.values()) + [ANALISIS, RESPALDOS] + ([SALIDA] if CASA else []):
        os.makedirs(d, exist_ok=True)


def _bases_viejas():
    """Las carpetas de trabajo A LA VISTA de antes de la 1.5.7: la elegida en Ajustes y la del Escritorio."""
    out = []
    for d in [leer_config().get("carpeta_trabajo")] + [os.path.join(_escritorio(), n)
                                                        for n in ("TRAILER XV AUTOMATICO", "Trailer automatico")]:
        if d and os.path.isdir(d) and os.path.abspath(d) != os.path.abspath(BASE) and d not in out:
            out.append(d)
    return out


def _quitar_vacias(d):
    """Borra las carpetas que quedaron vacias (de abajo arriba); la basura del sistema no cuenta."""
    if not os.path.isdir(d):
        return
    for raiz, carpetas, archivos in os.walk(d, topdown=False):
        for f in archivos:
            if f in (".DS_Store", "desktop.ini", "Thumbs.db") or f.startswith("._"):
                try:
                    os.remove(os.path.join(raiz, f))
                except OSError:
                    pass
        try:
            os.rmdir(raiz)
        except OSError:
            pass


def _mover_dentro(origen, destino):
    """Mueve el contenido de origen a destino sin pisar nada (mismo nombre -> «x (2).ext»). Devuelve cuantos movio."""
    if not os.path.isdir(origen):
        return 0
    import shutil
    n = 0
    os.makedirs(destino, exist_ok=True)
    for nombre in os.listdir(origen):
        if nombre in (".DS_Store", "desktop.ini", "Thumbs.db"):
            continue
        o, d = os.path.join(origen, nombre), os.path.join(destino, nombre)
        if os.path.exists(d):
            if os.path.isdir(o) and os.path.isdir(d):
                n += _mover_dentro(o, d)
                continue
            base, ext = os.path.splitext(nombre)
            k = 2
            while os.path.exists(d):
                d = os.path.join(destino, "%s (%d)%s" % (base, k, ext))
                k += 1
        try:
            shutil.move(o, d)
            n += 1
        except OSError:
            pass
    _quitar_vacias(origen)
    return n


def pasar_adentro(log=print):
    """(1.5.7) Instalado: lo que habia A LA VISTA en la carpeta de trabajo de antes pasa a su sitio: el material
    (1 MATERIAL) adentro del programa; los videos (2 VIDEOS TERMINADOS/<evento>) y las plantillas (3 PLANTILLAS
    EDITABLES/<evento>) a «EVENTO TERMINADO - <evento>» en el Escritorio. La carpeta vieja se quita si queda vacia. La del
    proyecto (la que tiene PROGRAMA/, para programar) nunca se toca. Lo llama tareas.instalar. Devuelve cuantos movio."""
    if not CONGELADO or os.environ.get("TRAILER_BASE"):
        return 0
    n = 0
    for vieja in _bases_viejas():
        if os.path.isdir(os.path.join(vieja, "PROGRAMA")):
            log("No toco %s: es la carpeta del proyecto." % vieja)
            continue
        n += _mover_dentro(os.path.join(vieja, "1 MATERIAL"), MATERIAL)
        for sub, destino in (("2 VIDEOS TERMINADOS", videos_terminados), ("3 PLANTILLAS EDITABLES", plantillas_evento)):
            d = os.path.join(vieja, sub)
            if not os.path.isdir(d):
                continue
            for ev in os.listdir(d):
                o = os.path.join(d, ev)
                if os.path.isdir(o):
                    n += _mover_dentro(o, destino(ev))
            sueltos = [f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f)) and f not in ("LEEME.txt", "desktop.ini")
                       and not f.startswith(".")]
            if sueltos:                          # videos sueltos, sin carpeta de evento
                tmp = os.path.join(d, "_sueltos")
                os.makedirs(tmp, exist_ok=True)
                for f in sueltos:
                    os.replace(os.path.join(d, f), os.path.join(tmp, f))
                n += _mover_dentro(tmp, destino("anteriores"))
            try:
                os.remove(os.path.join(d, "LEEME.txt"))
            except OSError:
                pass
        try:
            os.remove(os.path.join(vieja, "LEEME.txt"))
        except OSError:
            pass
        _quitar_vacias(vieja)
        log("%s: %s" % (vieja, "quitada (todo quedo en su sitio)" if not os.path.isdir(vieja) else "quedan cosas que no son del programa"))
    c = leer_config()
    if c.pop("carpeta_trabajo", None) is not None:
        guardar_config(c)
    return n


def migrar_datos():
    """Primera vez instalado: trae los analisis ya hechos desde <carpeta del proyecto>/PROGRAMA/datos (version de codigo),
    asi no vuelve a analizar todo el material."""
    viejo = next((os.path.join(b, "PROGRAMA", "datos") for b in [BASE] + (_bases_viejas() if CONGELADO else [])
                  if os.path.isdir(os.path.join(b, "PROGRAMA", "datos"))), "")
    if not CONGELADO or not viejo or os.path.exists(os.path.join(ANALISIS, "material.json")):
        return 0
    import shutil
    n = 0
    for sub in ("analisis",):
        o = os.path.join(viejo, sub)
        if os.path.isdir(o):
            os.makedirs(os.path.join(DATOS, sub), exist_ok=True)
            for f in os.listdir(o):
                if f.endswith(".json"):
                    shutil.copy2(os.path.join(o, f), os.path.join(DATOS, sub, f))
                    n += 1
    if os.path.exists(os.path.join(viejo, "CLASIFICACION_EVENTO.json")) and not os.path.exists(CLASIFICACION):
        shutil.copy2(os.path.join(viejo, "CLASIFICACION_EVENTO.json"), CLASIFICACION)
        n += 1
    return n


def duracion(ruta, intentos=3):
    """Segundos de un audio o un video (ffprobe); 0.0 si no se puede leer. (25-dic, armado real con el equipo ahogado: ffprobe no
    contestó una vez, la canción «duraba 0 s» y esa plantilla se quedaba sin hacer) Si el fallo es de ffprobe, se vuelve a probar."""
    import subprocess
    import time
    for k in range(max(1, intentos)):
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta],
                               capture_output=True, text=True, timeout=60, creationflags=SIN_VENTANA)
            if r.returncode == 0:
                try:
                    return max(0.0, float(r.stdout.strip() or 0))
                except ValueError:
                    return 0.0                                # «N/A»: una foto, por ejemplo
        except (OSError, subprocess.SubprocessError):
            pass
        if not os.path.isfile(ruta):
            return 0.0
        if k + 1 < intentos:
            time.sleep(0.5 * (k + 1))
    return 0.0


def reemplazar(tmp, destino, hasta=12.0):
    """os.replace que insiste: para lo que costó minutos hacer (una intro, una canción alargada, un máster, un proxy). (25-dic, VISTO en un
    armado real: la intro «abanico», 4 min 36 s haciéndola, se tiró porque el antivirus tenía abierto el .mp4 recién escrito —WinError 32— y
    salió la de zoom) En Windows, un archivo ocupado se reintenta hasta `hasta` segundos; cualquier otro fallo, o pasado ese tiempo, sale."""
    import time
    fin, espera = time.monotonic() + (hasta if ES_WIN else 0.0), 0.05
    while True:
        try:
            return os.replace(tmp, destino)
        except PermissionError:
            if time.monotonic() >= fin or not os.path.exists(tmp):
                raise
            time.sleep(espera)
            espera = min(1.0, espera * 1.6)


def abrir(ruta):
    """Abre una carpeta o archivo con el programa del sistema (Explorador / Finder)."""
    if not os.path.splitext(ruta)[1]:
        os.makedirs(ruta, exist_ok=True)
    if ES_WIN:
        os.startfile(ruta)
    elif ES_MAC:
        subprocess.Popen(["open", ruta])
    else:
        subprocess.Popen(["xdg-open", ruta])


def entorno_limpio():
    """El entorno sin lo nuestro: DaVinci abierto con PYTHON3HOME/PYTHONHOME del .exe hace que su Python de Fusion
    no arranque ('No module named encodings') y se cae a los 10 s (18-nov, 3 veces seguidas)."""
    env = {k: v for k, v in os.environ.items()
           if not (k.upper().startswith("PYTHON") or k.upper().startswith("_PYI") or k.upper().startswith("_MEIPASS")
                   or k.upper() in ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "TCL_LIBRARY", "TK_LIBRARY", "SSL_CERT_FILE",
                                    # (30-nov) el modo liviano limita los hilos de NUESTRA IA; DaVinci (MKL/OpenMP) no
                                    "OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"))}
    env.pop("TRAILER_ENTORNO_DE_ANTES", None)
    for k, v in _DEL_EQUIPO.items():         # (24-dic) los temporales y cachés de la casa son del programa, no de DaVinci
        env.pop(k, None)
        if v is not None:
            env[k] = v
    # (22-dic, VISTO) un proceso nuestro que va sin tarjeta (CUDA_VISIBLE_DEVICES=-1) le pasaba eso a DaVinci: sin CUDA,
    # se cerraba solo al abrir el primer proyecto
    if env.get("CUDA_VISIBLE_DEVICES", "x").strip() in ("", "-1"):
        env.pop("CUDA_VISIBLE_DEVICES")
    base = getattr(sys, "_MEIPASS", None)
    if base and "PATH" in env:
        env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep)
                                      if p and not os.path.normcase(p).startswith(os.path.normcase(base)))
    return env


# (8-dic, mejora 1; la persona eligió «sí, siempre») DaVinci SIN VENTANA mientras arma: con la ventana a la vista el
# media pool va hasta 6 veces más lento (MEDIDO 5-dic: redibuja cada clip y cada metadato). Solo cuando el programa
# abre DaVinci para un armado (motor.armar_todo pone DAVINCI_SIN_VENTANA); si la persona ya lo tenía abierto, no se
# toca. La API sigue igual con `-nogui` (README de Resolve 21). Al terminar, motor.davinci_con_ventana lo reabre con
# ventana en la línea. La marca (archivo) dice que el DaVinci abierto es el sin ventana, para que «Editar en DaVinci»
# y lo demás lo reabran con ventana. TRAILER_DAVINCI_SIN_VENTANA=0 lo apaga.
DAVINCI_SIN_VENTANA = {"si": False}


def _marca_sin_ventana():
    return os.path.join(DATOS, "davinci_sin_ventana.json")


def davinci_sin_ventana_marcado():
    """¿El DaVinci que se abrió por última vez fue sin ventana? (hay que mirar además que siga abierto)."""
    return os.path.isfile(_marca_sin_ventana())


def davinci_sin_ventana_desde():
    """(8-dic) Cuándo se abrió el DaVinci sin ventana (lo dice su marca), o 0: el armado sabe así desde cuándo carga
    el que abrió la ventana escondido mientras se esperaba «Empezar» (motor.abrir_davinci_escondido)."""
    try:
        with open(_marca_sin_ventana(), encoding="utf-8") as f:
            return float((json.load(f) or {}).get("desde") or 0.0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0.0


def _marca_armando():
    return os.path.join(DATOS, "davinci_armando.pid")


def _pid_vivo(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if ES_WIN:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            codigo = ctypes.c_ulong()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value == 259     # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def proceso_acabado(pid):
    """(25-dic, VISTO: 60 procesos ya terminados que un controlador no soltaba seguían en la lista de Windows hasta reiniciar, y el
    instalador decía «Hay un armado corriendo») True si ese proceso YA terminó aunque la lista lo siga nombrando. Con la duda, False."""
    if not ES_WIN:
        return False
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = ctypes.c_void_p
        k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k.OpenProcess(0x1000, False, int(pid))         # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.get_last_error() == 87           # 87: ya no hay tal proceso; 5: lo hay, y no deja mirarlo
        try:
            codigo = ctypes.c_ulong()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(codigo))) and codigo.value != 259     # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    except Exception:
        return False


def marcar_armando(si):
    """(8-dic, mejora 1) Mientras un armado usa DaVinci (sin ventana), ningún otro proceso del programa lo reabre."""
    try:
        if si:
            os.makedirs(DATOS, exist_ok=True)
            with open(_marca_armando(), "w", encoding="utf-8") as f:
                f.write(str(os.getpid()))
        elif os.path.isfile(_marca_armando()):
            os.remove(_marca_armando())
    except OSError:
        pass


def armando_en_otro_proceso():
    try:
        with open(_marca_armando(), encoding="utf-8") as f:
            pid = f.read().strip()
    except OSError:
        return False
    return str(os.getpid()) != pid and _pid_vivo(pid)


def abrir_resolve(sin_ventana=None):
    sv = DAVINCI_SIN_VENTANA["si"] if sin_ventana is None else bool(sin_ventana)
    sv = sv and os.environ.get("TRAILER_DAVINCI_SIN_VENTANA", "1") != "0"
    extra = ["-nogui"] if sv else []
    if ES_MAC:
        subprocess.Popen(["open", "-a", RESOLVE_APP if os.path.exists(RESOLVE_APP) else "DaVinci Resolve"] +
                         (["--args"] + extra if extra else []), env=entorno_limpio())
    elif os.path.exists(RESOLVE_APP):
        # (7-dic) fuera del tope de procesador del trabajo que lo abre (rendimiento.tope_cpu): DaVinci sigue abierto
        # después y la persona trabaja en él; si Windows no lo deja salir (otro job sin permiso), se abre igual
        try:
            subprocess.Popen([RESOLVE_APP] + extra, cwd=os.path.dirname(RESOLVE_APP), env=entorno_limpio(),
                             creationflags=0x01000000 if ES_WIN else 0)
        except OSError:
            subprocess.Popen([RESOLVE_APP] + extra, cwd=os.path.dirname(RESOLVE_APP), env=entorno_limpio())
    else:
        return False
    try:
        if sv:
            os.makedirs(DATOS, exist_ok=True)
            with open(_marca_sin_ventana(), "w", encoding="utf-8") as f:
                f.write('{"desde": %.0f}' % time.time())
        elif os.path.isfile(_marca_sin_ventana()):
            os.remove(_marca_sin_ventana())
    except OSError:
        pass
    return True

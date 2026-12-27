"""api_local.py - (2-dic) Controlar Tráiler automático desde otro programa o una IA (Claude Code, MCP).

La persona: «en Ajustes una que diga API para que se pueda controlar desde Claude Code u otra IA u otro programa, para
que le dé órdenes y ya empiece el armado… créale su API o MCP para que otros programas también puedan conectarse y hacer
procesos reales desde el programa».

Ajustes > «API» (estado «api_activa», apagada de fábrica) enciende un servidor HTTP SOLO en esta computadora
(127.0.0.1, puerto «api_puerto», 8765 de fábrica) con una clave propia («api_clave»). Dos formas de hablarle:

  MCP (Claude Code y otras IAs), en http://127.0.0.1:8765/mcp (JSON-RPC por HTTP, «Streamable HTTP» sin SSE):
      claude mcp add --transport http trailer-automatico http://127.0.0.1:8765/mcp --header "Authorization: Bearer <clave>"
  JSON simple (cualquier programa), con la cabecera «Authorization: Bearer <clave>»:
      GET  /api/estado          qué hace el programa: trabajando, paso, evento, material, último error, videos
      POST /api/armar           {"versiones": ["1min","15min"], "vertical": ["1min"], "render": true} -> como ▶
      POST /api/continuar       sigue el armado que quedó a medias
      POST /api/cancelar        corta el trabajo (lo ya armado queda en DaVinci)
      POST /api/material        {"carpetas": ["D:/Eventos/Ana"]} -> como soltar la carpeta en la ventana
      GET  /api/registro?lineas=80   las últimas líneas del registro
      GET  /api/videos          los videos terminados del evento
      GET  /api/davinci         DaVinci visto desde fuera (abierto, proyecto, cuadros) y lo que el programa arma en él
      GET  /api/esperar?segundos=50  espera a que el trabajo termine, falle o pida algo a la persona
      (todas, en RUTAS_GET y RUTAS_POST; cada una es una herramienta de HERRAMIENTAS y se revisa igual: _revisar)
Lo hace la MISMA ventana (como si la persona pulsara): todo pasa al hilo de la ventana por una señal; el servidor nunca
toca la ventana desde su hilo. Sin la clave, 401; con un «Origin» de una página web, 403 (nadie desde el navegador).
DATOS/api.json lleva la dirección y la clave para quien la necesite en esta computadora."""
import json
import os
import threading
import time

import rutas

# (20-dic, auditoría de la API: «respuestas más rápidas») http.server, secrets y urllib se cargan al ENCENDER (o al
# usarlos), no al importar: el puente MCP (mcp_puente) importa este módulo solo por la lista de herramientas y esos
# módulos le costaban ~55 ms cada vez que un cliente lo lanzaba.
PUERTO = 8765
# Las versiones de MCP que este servidor habla (solo herramientas: no cambia nada entre ellas). Al saludar se contesta
# la que pide el cliente si es una de estas; si no, la más nueva (así lo manda MCP: antes se repetía cualquier cosa).
VERSIONES_MCP = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
VERSION_MCP = VERSIONES_MCP[0]
_SERVIDOR = {"http": None, "hilo": None, "puente": None, "ventana": None, "puerto": None, "clave": None}


# ------------------------------------------------------------------------------------------- clave y configuración
def clave(est=None, crear=True):
    """La clave de la API (se crea una vez y queda en el estado)."""
    import motor
    est = est if est is not None else motor.leer_estado()
    c = est.get("api_clave")
    if not c and crear:
        import secrets
        c = secrets.token_urlsafe(24)
        with motor._CANDADO_ESTADO:
            d = motor.leer_estado()
            d["api_clave"] = c
            motor.guardar_estado(d)
    return c


def direccion():
    p = _SERVIDOR.get("puerto") or PUERTO
    return "http://127.0.0.1:%d" % p


def comando_claude_http():
    """El comando que conecta Claude Code con el programa abierto (MCP por HTTP)."""
    return ('claude mcp add --transport http --scope user trailer-automatico %s/mcp --header "Authorization: Bearer %s"'
            % (direccion(), _SERVIDOR.get("clave") or clave()))


def comando_claude():
    """(2-dic, «mejora su conexión») El comando que conecta Claude Code con el PUENTE (mcp_puente: stdio): conecta al
    instante y, si el programa está cerrado, lo abre. Desde el código, con este Python y trailer_xv.py."""
    import sys
    if rutas.CONGELADO:
        exe = '"%s" --mcp' % sys.executable
    else:
        exe = '"%s" "%s" --mcp' % (sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                               "trailer_xv.py"))
    return "claude mcp add --scope user trailer-automatico -- %s" % exe


NOMBRE_MCP = "trailer-automatico"


def _exe_puente():
    """(comando, [argumentos]) del puente stdio de ESTE programa (el .exe instalado, o Python y trailer_xv.py)."""
    import sys
    if rutas.CONGELADO:
        return sys.executable, ["--mcp"]
    return sys.executable, [os.path.join(os.path.dirname(os.path.abspath(__file__)), "trailer_xv.py"), "--mcp"]


def _escribir_json(ruta, cambiar):
    """Lee el JSON (o {}), lo cambia y lo escribe con escritura segura, sin tocar lo demás."""
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    cambiar(d)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, ruta)


def _configs_escritorio():
    """Los claude_desktop_config.json de la app de Claude de esta computadora (normal, de la Tienda o Mac)."""
    import glob
    import sys
    rutas_c = []
    if sys.platform == "darwin":
        rutas_c.append(os.path.expanduser("~/Library/Application Support/Claude/claude_desktop_config.json"))
    else:
        rutas_c.append(os.path.join(os.environ.get("APPDATA", ""), "Claude", "claude_desktop_config.json"))
        rutas_c += glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Claude-Data", "anthropicpbc.claude_*",
                                          "claude_desktop_config.json"))
    return [r for r in rutas_c if os.path.isdir(os.path.dirname(r))]


def _claude_cli():
    """El claude.exe de Claude Code (en el PATH o el que trae la app de Claude), o None."""
    import glob
    import shutil
    c = shutil.which("claude")
    if c:
        return c
    cand = glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Claude-Data", "anthropicpbc.claude_*",
                                  "claude-code", "*", "*", "claude.exe"))
    cand += glob.glob(os.path.join(os.path.expanduser("~"), ".local", "bin", "claude.exe"))
    if not rutas.ES_WIN:                     # (4-dic) Mac: abierta desde el Finder la app no tiene el PATH de la terminal
        cand += [p for p in (os.path.expanduser("~/.local/bin/claude"), os.path.expanduser("~/.claude/local/claude"),
                             "/opt/homebrew/bin/claude", "/usr/local/bin/claude") if os.path.isfile(p)]
    return max(cand, key=os.path.getmtime) if cand else None


def _en_claude_code(cmd, args):
    """[(«Claude Code», bien, detalle)]: el puente, en su configuración de usuario (con su comando, si está; si no, a mano)."""
    import subprocess
    hechos = []
    cli = _claude_cli()
    if cli:
        try:
            kw = {"capture_output": True, "timeout": 60, "creationflags": getattr(rutas, "SIN_VENTANA", 0)}
            subprocess.run([cli, "mcp", "remove", NOMBRE_MCP, "-s", "user"], **kw)
            r = subprocess.run([cli, "mcp", "add", "--scope", "user", NOMBRE_MCP, "--", cmd] + args, **kw)
            hechos.append(("Claude Code", r.returncode == 0, "" if r.returncode == 0 else
                           (r.stderr or r.stdout or b"").decode(errors="replace")[-160:]))
        except Exception as ex:
            hechos.append(("Claude Code", False, str(ex)))
    else:
        try:                                            # sin el comando: su configuración de usuario, a mano
            def poner(d):
                d.setdefault("mcpServers", {})[NOMBRE_MCP] = {"type": "stdio", "command": cmd, "args": args, "env": {}}
            _escribir_json(os.path.join(os.path.expanduser("~"), ".claude.json"), poner)
            hechos.append(("Claude Code", True, ""))
        except Exception as ex:
            hechos.append(("Claude Code", False, str(ex)))
    return hechos


def reapuntar_claude():
    """(27-dic) El programa cambió de carpeta (el instalador lo junta todo en una) y Claude seguía buscándolo donde estaba: se le dice dónde está ahora. Solo
    donde la persona ya lo había conectado y ese programa ya no existe; lo demás ni se toca. Devuelve [dónde se corrigió]."""
    if not rutas.CONGELADO:
        return []
    cmd, args = _exe_puente()

    def perdido(cfg):
        try:
            with open(cfg, encoding="utf-8") as f:
                c = ((json.load(f).get("mcpServers") or {}).get(NOMBRE_MCP) or {}).get("command") or ""
        except (OSError, ValueError, AttributeError):
            return False
        return bool(c) and not os.path.isfile(c) and os.path.basename(c).lower() == os.path.basename(cmd).lower()
    hechos = []
    if perdido(os.path.join(os.path.expanduser("~"), ".claude.json")):
        hechos += [d for d, bien, _q in _en_claude_code(cmd, args) if bien]
    for cfg in _configs_escritorio():
        if perdido(cfg):
            _escribir_json(cfg, lambda d: d["mcpServers"][NOMBRE_MCP].update(command=cmd, args=args))
            hechos.append("la app de Claude")
    return hechos


def conectar_claude():
    """(2-dic, la persona: «mejora el pop up para solo poner aquí y ya te conectas») Un clic: el puente del programa
    queda en Claude Code (configuración de usuario: todas sus sesiones) y en la app de Claude (sus servidores MCP
    locales). El diálogo «conector personalizado» de Claude NO sirve: lo abre Anthropic desde internet y pide una
    dirección pública. Devuelve [(dónde, bien, detalle)]."""
    cmd, args = _exe_puente()
    hechos = _en_claude_code(cmd, args)
    for cfg in _configs_escritorio():
        try:
            _escribir_json(cfg, lambda d: d.setdefault("mcpServers", {}).__setitem__(NOMBRE_MCP, {"command": cmd,
                                                                                                "args": args}))
            hechos.append(("la app de Claude", True, ""))
        except Exception as ex:
            hechos.append(("la app de Claude", False, str(ex)))
    return hechos


def _anotar_archivo():
    try:
        os.makedirs(rutas.DATOS, exist_ok=True)
        with open(os.path.join(rutas.DATOS, "api.json"), "w", encoding="utf-8") as f:
            json.dump({"url": direccion(), "mcp": direccion() + "/mcp", "clave": _SERVIDOR.get("clave"),
                       "claude": comando_claude(), "claude_http": comando_claude_http()}, f, ensure_ascii=False,
                      indent=1)
    except OSError:
        pass


# ---------------------------------------------------------------------------------- lo que se hace en la ventana
VENTANA_ESPERA_S = 15.0


def _en_ventana(fn, espera=VENTANA_ESPERA_S):
    """Corre fn() en el hilo de la ventana y devuelve su resultado (o lanza su error). (20-dic, auditoría) Si la ventana
    no la atiende a tiempo, la orden se ANULA (`_atender`): antes seguía en su cola y se hacía después, cuando a quien
    la pidió ya se le había dicho que no (y la repetía: dos armados)."""
    puente = _SERVIDOR.get("puente")
    if puente is None or not encendida():
        raise RuntimeError("la API no está encendida: enciéndela en Ajustes > API · MCP")
    caja = {"fn": fn, "res": None, "err": None, "listo": threading.Event(), "candado": threading.Lock(),
            "fase": "espera"}
    puente.pedir.emit(caja)
    if not caja["listo"].wait(espera):
        with caja["candado"]:
            if caja["fase"] == "espera":
                caja["fase"] = "tarde"                  # la ventana ya no la hará cuando se desocupe
        if caja["fase"] == "tarde":
            raise RuntimeError("la ventana no contestó en %d s (ocupada, o con un aviso abierto que espera a la "
                               "persona): la orden NO se hizo; mira «estado» y repítela después" % espera)
        if not caja["listo"].wait(espera):              # ya la estaba haciendo: se le da otro tanto
            raise RuntimeError("la ventana empezó la orden y sigue ocupada tras %d s: mira «estado» antes de "
                               "repetirla" % (2 * espera))
    if caja["err"] is not None:
        raise caja["err"]
    return caja["res"]


def _atender(caja):
    """(en el hilo de la ventana) Hace lo pedido por `_en_ventana`, salvo que quien lo pidió ya se haya ido."""
    with caja["candado"]:
        if caja["fase"] != "espera":
            return
        caja["fase"] = "haciendo"
    try:
        caja["res"] = caja["fn"]()
    except Exception as ex:
        caja["err"] = ex
    finally:
        caja["listo"].set()


def _y_foto(fn):
    """Una orden en la ventana y, enseguida, la foto del estado al día (si no, «esperar» veía la de antes)."""
    def hacer():
        try:
            return fn()
        finally:
            tomar_foto()
    return _en_ventana(hacer)


REGISTRO_LOG = os.path.join(rutas.DATOS, "registro", "registro.log")


def _ultimas_lineas(n=80, octetos=None):
    """Las últimas n líneas del registro (lee solo el final del archivo: 400 octetos por línea, u «octetos»)."""
    try:
        with open(REGISTRO_LOG, "rb") as f:
            f.seek(0, 2)
            tam = f.tell()
            desde = max(0, tam - (octetos or 400 * max(1, n)))
            f.seek(desde)
            lineas = f.read().decode("utf-8", "replace").splitlines()
        if desde > 0 and len(lineas) > 1:
            del lineas[0]                                # empezó a media línea: ese trozo no es una línea
        return lineas[-n:]
    except OSError:
        return []


# (20-dic, auditoría: «lecturas de disco en cada llamada que se pueden guardar un momento») «estado» leía en CADA
# llamada el estado del programa (0,45 ms), el armado a medias, 12 KB del registro y version.txt. Ahora cada archivo se
# lee una vez por cada vez que cambia: se le mira la fecha y el tamaño (os.stat, 0,03 ms) y, si son los de antes, vale lo
# ya leído. Por si un disco apunta la fecha en grueso (FAT: 2 s), lo guardado caduca a los 2 s.
_LEIDO = {}
LEIDO_VALE_S = 2.0


def _guardado(ruta, leer):
    """leer(ruta) una vez por cada cambio del archivo; None si no existe o no se pudo leer (y no había nada antes)."""
    try:
        s = os.stat(ruta)
    except OSError:
        _LEIDO.pop(ruta, None)
        return None
    ahora = time.time()
    c = _LEIDO.get(ruta)
    if c is not None and c[0] == (s.st_mtime_ns, s.st_size) and ahora - c[1] < LEIDO_VALE_S:
        return c[2]
    try:
        d = leer(ruta)
    except (OSError, ValueError):
        return c[2] if c is not None else None           # a medio escribir: lo de antes, y la próxima se lee de nuevo
    _LEIDO[ruta] = ((s.st_mtime_ns, s.st_size), ahora, d)
    return d


def _leer_json(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def _est():
    """El estado guardado del programa (como motor.leer_estado, sin leer el disco si no cambió). SOLO para leer."""
    d = _guardado(rutas.ESTADO, _leer_json)
    return d if isinstance(d, dict) else {}


def _pendiente():
    """El armado que quedó a medias (como motor.leer_pendiente), o None."""
    d = _guardado(os.path.join(os.path.dirname(rutas.ESTADO), "armado_en_curso.json"), _leer_json)
    return d if isinstance(d, dict) and isinstance(d.get("op"), dict) else None


def _ultima_linea():
    """Lo último que el programa anotó en su registro (sin fecha ni nivel)."""
    def leer(_ruta):
        lineas = [l for l in _ultimas_lineas(30) if l[:4].isdigit()]
        return lineas[-1][20:].split(None, 1)[-1].strip() if lineas and len(lineas[-1]) > 20 else ""
    return _guardado(REGISTRO_LOG, leer) or ""


_VERSION = []


def _version():
    if not _VERSION:                                     # no cambia con el programa abierto: se lee una vez
        try:
            with open(os.path.join(rutas.CONFIG_PROG, "version.txt"), encoding="utf-8") as f:
                _VERSION.append(f.read().strip())
        except OSError:
            return ""
    return _VERSION[0]


# --------------------------------------------------------------------------- DaVinci, visto desde fuera (sin su API)
# (20-dic, la persona: «mejora el MCP con DaVinci Resolve») La API NUNCA le habla a DaVinci por su API de scripting: en
# el hilo de la ventana está prohibido y en otro hilo se pisaría con el armado (un solo trabajo en DaVinci por equipo).
# Lo que una IA necesita saber sale de lo que el programa ya sabe: si el proceso corre (la lista de procesos de
# Windows, sin abrir consola: `tasklist` tardaba 170 ms), el proyecto (el título de su ventana, como
# motor.estado_davinci), los cuadros que lo bloquean (motor.dialogos_resolve) y, armando, lo que lleva la pantalla de
# avance (progreso.Progreso: qué versión arma y la cola de render video por video). Siempre en el hilo del servidor.
_DV = {"t": 0.0, "d": None}
DV_VALE_S = 3.0


def _procesos(nombres):
    """Cuáles de esos programas están corriendo ({«resolve.exe», …} en minúsculas), con la lista de procesos de Windows
    (Toolhelp: ~3 ms, sin abrir ningún proceso). None = no se pudo (otro sistema)."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class Entrada(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
        k.Process32FirstW.argtypes = k.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(Entrada))
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        foto = k.CreateToolhelp32Snapshot(0x00000002, 0)            # TH32CS_SNAPPROCESS
        if not foto or foto == wintypes.HANDLE(-1).value:
            return None
        quiero, vivos = {n.lower() for n in nombres}, set()
        try:
            e = Entrada()
            e.dwSize = ctypes.sizeof(Entrada)
            sigue = k.Process32FirstW(foto, ctypes.byref(e))
            while sigue:
                n = e.szExeFile.lower()
                if n in quiero and not rutas.proceso_acabado(e.th32ProcessID):
                    vivos.add(n)
                sigue = k.Process32NextW(foto, ctypes.byref(e))
        finally:
            k.CloseHandle(foto)
        return vivos
    except Exception:
        return None


def _davinci_ahora():
    """{"abierto", "proyecto", "ventana", "cuadros_abiertos"} de DaVinci ahora mismo, sin su API."""
    import motor
    if os.environ.get("TRAILER_EDITOR") == "propio":       # (25-dic) aquí se arma sin él: no se mira ni hace falta
        return {"abierto": False, "proyecto": "", "ventana": None, "cuadros_abiertos": [], "hace_falta": False}
    vivos = _procesos(("resolve.exe",))
    try:
        abierto = ("resolve.exe" in vivos) if vivos is not None else bool(motor.resolve_abierto())
    except Exception:
        abierto = False
    proyecto, cuadros, visible = "", [], False
    if abierto and os.name == "nt":
        try:
            titulos = motor._titulos_resolve(todos=True)
        except Exception:
            titulos = []
        for t in titulos:
            if t.startswith("DaVinci Resolve"):
                visible = True
                if " - " in t:
                    proyecto = t.split(" - ", 1)[1].strip()
            else:
                cuadros.append(t)                        # «Crear proyecto», «Organizador de proyectos»…: lo bloquean
    return {"abierto": abierto, "proyecto": proyecto,
            "ventana": (("a la vista" if visible else "escondida o sin ventana") if os.name == "nt" else None)
            if abierto else None,
            "cuadros_abiertos": cuadros}


def _davinci_visto():
    """Lo de `_davinci_ahora`, de hace menos de 3 s (varias llamadas seguidas no vuelven a mirar)."""
    if _DV["d"] is None or time.time() - _DV["t"] >= DV_VALE_S:
        try:
            _DV.update(d=_davinci_ahora(), t=time.time())
        except Exception:
            _DV.update(d={"abierto": False, "proyecto": "", "ventana": None, "cuadros_abiertos": []}, t=time.time())
    return dict(_DV["d"])


def davinci():
    """La herramienta «davinci»: DaVinci por fuera + lo que el programa sabe de su evento y de su trabajo en él."""
    import motor
    d = _davinci_visto()
    foto = _foto()
    est = _est()
    ev = est.get("evento")
    d["lo_usa_el_programa"] = bool(foto.get("trabajando") and (foto.get("en_davinci") or {}).get("conectado"))
    try:
        d["lo_usa_otra_copia_del_programa"] = bool(rutas.armando_en_otro_proceso())
    except Exception:
        d["lo_usa_otra_copia_del_programa"] = False
    d["evento"] = ev
    d["proyecto_del_evento"] = ev                          # cada evento se arma en SU proyecto, que se llama como él
    d["abierto_el_del_evento"] = bool(ev and d.get("proyecto") == ev)
    d["lineas_del_evento"] = [t for t in est.get("timelines") or [] if isinstance(t, str)]
    try:
        d["editables"] = motor.videos_editables(ev) if ev else []
    except Exception:
        d["editables"] = []
    if foto.get("trabajando"):
        d["trabajo"] = dict({k: foto.get(k) for k in ("paso", "ahora", "progreso", "falta_min", "listo_a_las")},
                            **(foto.get("en_davinci") or {}))
    if d.get("cuadros_abiertos"):
        d["ojo"] = "DaVinci tiene un cuadro abierto (%s): con eso no contesta; la persona debe cerrarlo." % \
            ", ".join(d["cuadros_abiertos"])
    if d.get("hace_falta") is False:
        d["ojo"] = "este equipo arma con el motor del programa, sin DaVinci: no hay que abrirlo"
        return d
    d["no_se_sabe"] = "la línea y la página activas en DaVinci: desde aquí no se le pregunta por su API (trabaría " \
                      "el armado); «abrir_en_davinci» deja abierto el video que quieras"
    return d


# ------------------------------------------------------------------------------------- la foto de la ventana
_FOTO = {"t": 0.0, "d": None}
FOTO_VALE_S = 3.0               # (2-dic, «mejora su rapidez») «estado» contesta con la foto de la ventana de hace < 3 s


def _sin_etiquetas(t):
    """El texto de un rótulo sin su HTML (<b>, <span…>; <br> y </p> son un espacio)."""
    import re
    t = re.sub(r"(?i)<br\s*/?>|</p>|</div>", " ", str(t or ""))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", t)).strip()


def _aviso_abierto(pop):
    """(20-dic) Lo que pregunta el aviso abierto en la ventana (título, texto y botones), para que la IA se lo diga a la
    persona: antes solo sabía que «algo» esperaba. Sirve con el popup en QML (barra_qml.PopupQML: su raíz lleva
    «titulo», «texto» y «botones») y con el de piezas (piezas.Popup: sus rótulos y sus botones)."""
    try:
        raiz = getattr(pop, "raiz", None)
        if raiz is not None and hasattr(raiz, "property"):
            botones = raiz.property("botones")
            botones = botones.toVariant() if hasattr(botones, "toVariant") else botones
            return {"titulo": _sin_etiquetas(raiz.property("titulo")), "texto": _sin_etiquetas(raiz.property("texto"))[:500],
                    "botones": [_sin_etiquetas(b) for b in (botones or []) if isinstance(b, str)]}
        from PySide6.QtWidgets import QAbstractButton, QLabel
        textos = [t for t in (_sin_etiquetas(l.text()) for l in pop.findChildren(QLabel)) if t]
        botones = [t for t in (_sin_etiquetas(b.text()) for b in pop.findChildren(QAbstractButton)) if t]
        return {"titulo": textos[0] if textos else "", "texto": " ".join(textos[1:])[:500], "botones": botones}
    except Exception:
        return {}


def _leer_trabajo(pg):
    """Lo que la pantalla de avance ya lleva del trabajo (progreso.Progreso), solo LEYENDO sus cuentas (su estado() no
    se llama: mueve la hora de fin): en qué va cada paso y, en DaVinci, qué versión arma y la cola de render."""
    try:
        d = {"pasos": {pg.nombres.get(c, c): pg.estado_paso.get(c) for c in pg.pasos}}
        dv = {"conectado": bool(pg.davinci or pg.listas or pg.partes or pg.salidos),
              "armando": (pg._armando() or None) if pg.estado_paso.get("armar") == "activo" else None,
              "armadas": sorted(pg.listas)}
        if getattr(pg, "unido", False) and pg.estado_paso.get("analizar") == "activo":      # (23-dic, mejora 2820)
            import progreso
            d["analizar_en"] = {n: {"avance": round(pg.tr[k]["f"], 3), "listo": pg.tr[k]["t1"] is not None}
                                for k, n in progreso.TRAMOS}
        if pg.estado_paso.get("render") in ("activo", "hecho"):
            dv["render"] = {"avance": round(float(pg.render), 3), "salieron": sorted(pg.salidos),
                            "total": pg.total_render(),
                            "videos": {e: round(float(f), 2) for e, f in pg.partes.items()}}
        d["en_davinci"] = dv
        return d
    except Exception:
        return {}


def _leer_ventana():
    """Lo que dice la ventana ahora (en SU hilo)."""
    v = _SERVIDOR["ventana"]
    res = getattr(v, "resultado", None) or {}
    trabajando = v.trabajo is not None
    # (2-dic, VISTO por Claude Code: «Trabajando…» y 6,6 % sin decir en qué paso iba) el paso de la fila, lo que hace
    # ahora y la hora de fin, como en la ventana (progreso.Progreso, ya calculado por _refrescar_avance: aquí solo se
    # lee). El progreso va por tiempo estimado de cada paso: el render pesa mucho, por eso armando aún va bajo.
    pg = getattr(v, "_progreso", None) if trabajando else None
    activo = pg.activo() if pg is not None else None
    resto = getattr(v, "_resto", None) if pg is not None else None
    pop = getattr(v, "popup_abierto", None)
    from i18n import sin_davinci                     # (25-dic) armando sin DaVinci, tampoco por aquí se nombra
    d = {"trabajando": trabajando,
         "progreso": round(float(getattr(v, "_prog", 0.0) or 0.0), 3) if trabajando else None,
         "paso": sin_davinci((getattr(pg, "nombres", None) or {}).get(activo, activo)) if activo else None,
         "ahora": sin_davinci(getattr(pg, "ahora", "") or "") if pg is not None else "",
         "falta_min": int(round(resto / 60.0)) if resto is not None else None,
         "listo_a_las": time.strftime("%H:%M", time.localtime(time.time() + resto)) if resto is not None else None,
         "titulo": v.titulo.text() if hasattr(v, "titulo") else "",
         "esperando_a_la_persona": pop is not None,
         "material_listo": bool((getattr(v, "material", None) or {}).get("ok")),
         "versiones": v._versiones(), "versiones_verticales": v._versiones_v(),
         "ultimo_error": getattr(v, "_ultimo_fallo", None),
         # (21-dic, mejora 2509) si la PC se apaga cuando este armado termine bien (y la cola quede vacía)
         "apagar_al_terminar": bool(getattr(v, "_apagar_al_final", False)),
         "videos_ultimo_armado": [{"linea": n, "ok": bool(si), "archivo": r}
                                  for n, si, r in (res.get("videos") or [])]}
    if pop is not None:
        d["aviso"] = _aviso_abierto(pop)
    if pg is not None:
        d.update(_leer_trabajo(pg))
    return d


def tomar_foto():
    """(en el hilo de la ventana, cada segundo mientras la API está encendida) la foto que «estado» devuelve al instante:
    nadie espera a que la ventana se desocupe para saber qué hace."""
    try:
        _FOTO.update(d=_leer_ventana(), t=time.time())
    except Exception:
        pass


def _foto():
    """La foto de la ventana de hace < 3 s, o una nueva. (20-dic) Si la ventana no contesta en 2 s se da la última que
    haya, diciendo de cuándo es («ventana_ocupada»): antes eran 15 s de espera y un error sin nada."""
    if _FOTO["d"] is not None and time.time() - _FOTO["t"] < FOTO_VALE_S:
        return dict(_FOTO["d"])
    try:
        return dict(_en_ventana(_leer_ventana, 2.0))
    except RuntimeError:
        if _FOTO["d"] is None:
            raise
        return dict(_FOTO["d"], ventana_ocupada=True, foto_de_hace_s=round(time.time() - _FOTO["t"], 1))


def _que_sigue(d):
    """(20-dic, «todo más inteligente») El siguiente paso que tiene sentido, dicho a quien controla el programa."""
    if d.get("ventana_ocupada"):
        return "La ventana no contesta ahora mismo: vuelve a mirar «estado» en unos segundos."
    if d.get("esperando_a_la_persona"):
        t = (d.get("aviso") or {}).get("titulo")
        return "Hay un aviso abierto en la ventana%s: solo la persona puede contestarlo; díselo." % (
            " («%s»)" % t if t else "")
    if d.get("trabajando"):
        return "Está trabajando: «esperar» avisa cuando termine o falle; «cancelar» lo corta."
    if d.get("a_medias"):
        return "Quedó un armado a medias (%s): «continuar» lo sigue sin repetir lo ya hecho." % (
            d["a_medias"].get("etapa") or "sin etapa anotada")
    if not d.get("material_listo"):
        return "Falta material: «agregar_material» con la carpeta del evento (fotos JPG y al menos un video)."
    if d.get("ultimo_error"):
        return "Lo último falló: «registro» con solo_avisos dice por qué; después, «armar» o «continuar»."
    return "Listo para «armar» (antes, «ajustes» y «plantillas» si hay algo que cambiar)."


def estado():
    d = _foto()
    est = _est()
    pend = _pendiente() or {}
    # (2-dic) «a_medias» = lo que «continuar» puede seguir; con un armado corriendo, lo anotado es ESE armado (su
    # etapa se anota al terminar cada pase: decía «analizando el material» con DaVinci ya armando) y no se ofrece
    d.update({"programa": "Tráiler automático", "version": _version(), "evento": est.get("evento"),
              "a_medias": ({"etapa": pend.get("etapa"), "evento": pend.get("evento"), "cuando": pend.get("cuando")}
                           if pend.get("op") and not d.get("trabajando") else None),
              "ultima_linea": _ultima_linea()})
    dv = _davinci_visto()                                  # (20-dic) DaVinci por fuera: abierto y qué proyecto
    d["davinci"] = dict({"abierto": dv.get("abierto"), "proyecto": dv.get("proyecto")},
                        **({"cuadros_abiertos": dv["cuadros_abiertos"]} if dv.get("cuadros_abiertos") else {}))
    d["que_sigue"] = _que_sigue(d)
    return d


def _marcar(grupos):
    """Deja marcadas en la ventana justo las versiones pedidas: [(pastillas, lista o None)]. (5-dic, VISTO: se pidió
    solo «3min» y armó 1 + 3) Primero se MARCAN las pedidas de los dos formatos y después se quitan las demás: al
    quitar antes la que estaba, la ventana («siempre al menos una») la volvía a marcar."""
    for marcar in (True, False):
        for pills, quiero in grupos:
            if quiero is None:
                continue
            for k, b in pills.items():
                if (k in quiero) == marcar:
                    b.setChecked(marcar)


def armar(versiones=None, vertical=None, render=None, apagar=None):
    v = _SERVIDOR["ventana"]
    validas = None
    try:
        import motor
        validas = set(motor.VERSIONES)
    except Exception:
        pass

    def hacer():
        if v.trabajo is not None:
            return {"ok": False, "motivo": "ya está trabajando: «esperar» avisa cuando termine y «cancelar» lo corta"}
        # (15-dic, VISTO probando el instalado por la API: «armar» a los 2 s de abrir, con las pastillas de las versiones
        # aún sin hacer: _marcar no marcó nada y salieron las 4 duraciones y el vertical en vez del 1 min pedido)
        if (versiones and not v.pills) or (vertical and not v.pills_v):
            return {"ok": False, "motivo": "la ventana aún está cargando: pídelo otra vez en unos segundos"}
        for pills, quiero in ((v.pills, versiones), (v.pills_v, vertical)):
            if quiero is None:
                continue
            malas = [x for x in quiero if validas and x not in validas]
            if malas:
                return {"ok": False, "motivo": "duraciones no válidas: %s (valen %s)" % (malas, sorted(validas or []))}
        if versiones is not None and vertical is not None and not versiones and not vertical:
            # (8-dic) SOLO las plantillas elegidas, como en el popup «¿Qué videos salen?» con plantillas (vacio_ok):
            # con _marcar la ventana («siempre al menos una») volvía a marcar una duración
            # (11-dic) también las HORIZONTALES elegidas (Horizontal 1-4): antes solo miraba las verticales
            h = v._datos_modo_horizontal() if hasattr(v, "_datos_modo_horizontal") else {}
            if not (getattr(v.plantillas, "marcadas", None) or []) and not (h.get("modo") in ("plantilla", "ambos")
                                                                         and h.get("pl")):
                return {"ok": False, "motivo": "sin duraciones hay que elegir plantillas antes (elegir_plantillas)"}
            for pills in (v.pills, v.pills_v):
                for b in pills.values():
                    b.blockSignals(True)
                    b.setChecked(False)
                    b.blockSignals(False)
            v._cambio_plantillas(vacio_ok=True)
        else:
            _marcar(((v.pills, versiones), (v.pills_v, vertical)))
        v._render_pedido = None if render is None else bool(render)   # (9-dic) solo para este armado: lo lee _play
        v._play(auto=True)
        v._render_pedido = None
        if v.trabajo is None:
            # (4-dic, revision) el motivo lo deja _play en la ventana: el registro se escribe en su propio hilo y leerlo
            # justo despues podia dar el de un intento anterior
            motivo = getattr(v, "_no_arranco", None) or "no arrancó: «registro» dice por qué"
            return {"ok": False, "motivo": motivo}
        # (21-dic, mejora 2509) como el menú del logo > «Apagar la PC al terminar»: solo este armado, solo si sale bien
        if apagar is not None and hasattr(v, "_poner_apagar"):
            if apagar and rutas.ES_MAC and __import__("permisos").para_apagar() is not True:
                v._avisar("Para apagar la Mac al terminar, dale el permiso: menú del logo > «Apagar la PC al terminar».", "warn")
            else:                                    # (25-dic) sin ese permiso saldría el cuadro de macOS con nadie delante
                v._poner_apagar(bool(apagar))
        # (25-dic, VISTO: se pidieron 1 y 15 min con una plantilla elegida en «Horizontal», que pone sus propias duraciones, y la
        # de 15 no salía sin que nada lo dijera) lo pedido que no va a salir se dice
        fuera = [x for x in (versiones or []) if x not in v._versiones()] + ["%s vertical" % x for x in (vertical or []) if x not in v._versiones_v()]
        r = {"ok": True, "mensaje": "armado empezado: %s%s%s" % (
            v._texto_versiones(), "; la PC se apaga al terminar bien" if getattr(v, "_apagar_al_final", False) else "",
            "; NO sale %s: con plantillas elegidas en «Horizontal», las duraciones las ponen ellas (elegir_plantillas lo cambia)" % ", ".join(fuera)
            if fuera else "")}
        if fuera:
            r["no_salen"] = fuera
        return r
    return _y_foto(hacer)


def continuar():
    import motor
    v = _SERVIDOR["ventana"]
    pend = motor.leer_pendiente()

    def hacer():
        if v.trabajo is not None:
            return {"ok": False, "motivo": "ya está trabajando: «esperar» avisa cuando termine y «cancelar» lo corta"}
        if not pend:
            return {"ok": False, "motivo": "no hay ningún armado a medias: para empezar uno, «armar»"}
        op = dict(pend.get("op") or {}, continuar=True)
        v._arrancar(op, bool(op.get("render", True)), "Continuando el armado de %s…" % (pend.get("evento") or "tu evento"))
        return {"ok": v.trabajo is not None, "mensaje": "continúa donde se quedó (%s)" % (pend.get("etapa") or "")}
    return _y_foto(hacer)


def cancelar():
    v = _SERVIDOR["ventana"]

    def hacer():
        if v.trabajo is None:
            return {"ok": False, "motivo": "no hay ningún trabajo en marcha"}
        v._cancelar_sin_preguntar()
        return {"ok": True, "mensaje": "cancelando (lo ya armado queda en DaVinci)"}
    return _y_foto(hacer)


def material(carpetas):
    v = _SERVIDOR["ventana"]
    carpetas = [os.path.abspath(c) for c in carpetas or [] if isinstance(c, str)]
    faltan = [c for c in carpetas if not os.path.exists(c)]
    if not carpetas or faltan:
        return {"ok": False, "motivo": "no existe en esta computadora: %s (rutas completas, p. ej. D:/Eventos/Ana)"
                % (faltan or "(ninguna carpeta)")}

    def hacer():
        if v.trabajo is not None:
            return {"ok": False, "motivo": "está trabajando: suelta el material al terminar"}
        v._recibir(carpetas)
        return {"ok": True, "mensaje": "mirando el material (puede pedir datos en la ventana)"}
    return _y_foto(hacer)


# ------------------------------------------------------------------- (2-dic) más control: ajustes, plantillas, DaVinci
# La persona: «sigue mejorando para que tenga más control a todo el programa». Lo mismo que se hace en la ventana:
# Ajustes, los datos del evento, las plantillas, abrir en DaVinci y renderizar lo editado. Con un armado en marcha no
# se cambia nada (lo leería a medias); la API no se puede apagar a sí misma.
NO_TOCAR = {"api"}


def _ocupado(v):
    return {"ok": False, "motivo": "hay un trabajo en marcha: espera a que termine (herramienta «esperar»)"} \
        if v.trabajo is not None else None


def ajustes():
    v = _SERVIDOR["ventana"]

    def leer():
        import motor
        d = v._datos_ajustes()
        modo = v._datos_modo_horizontal() if hasattr(v, "_datos_modo_horizontal") else {}
        return {"interruptores": {x["clave"]: {"texto": x["texto"], "si": x["si"]}
                                  for x in (d.get("interruptores") or []) + (d.get("rendimiento") or [])},
                "ruido": d.get("ruido"),
                "voz_original": {x["clave"]: x["si"] for x in d.get("voz") or []},
                "versiones": v._versiones(), "versiones_verticales": v._versiones_v(),
                "evento": {"nombre": v.e_nombre.text(), "tipo": v.c_tipo.currentData(),
                           "tipos": [v.c_tipo.itemData(i) for i in range(v.c_tipo.count())],
                           "frase": v.e_frase.text(), "tarjeta_final": v.e_fecha.text(),
                           "fecha": motor.fecha_evento() or ""},
                "horizontal": {"modo": modo.get("modo"), "elegidas": modo.get("pl") or []},
                # (20-dic) lo que Ajustes dice de la IA local y del oído (listos, bajando, sin instalar)
                "ia_local": _sin_etiquetas((d.get("ia") or {}).get("texto")),
                "oido": _sin_etiquetas((d.get("oido") or {}).get("texto"))}
    return _en_ventana(leer)


def cambiar_ajustes(interruptores=None, ruido=None, voz=None, versiones=None, vertical=None):
    v = _SERVIDOR["ventana"]
    validas = set()
    try:
        import motor
        validas = set(motor.VERSIONES)
    except Exception:
        pass

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        hechos, malos = [], []
        acc = v._acciones_ajustes()
        for k, si in (interruptores or {}).items():
            if k in NO_TOCAR:
                malos.append("%s (la API no se apaga a sí misma)" % k)
                continue
            try:
                acc["interruptor"]({"clave": k, "si": bool(si)})
                hechos.append("%s=%s" % (k, "sí" if si else "no"))
            except KeyError:
                malos.append("%s (no existe)" % k)
        if ruido is not None:
            v.s_ruido.setValue(max(0, min(100, int(ruido))))
            hechos.append("ruido=%d" % v.s_ruido.value())
        for k, si in (voz or {}).items():
            if k in v.ch_voz:
                v.ch_voz[k].setChecked(bool(si))
                hechos.append("voz %s=%s" % (k, "sí" if si else "no"))
            else:
                malos.append("voz %s (no existe)" % k)
        for pills, quiero, nombre in ((v.pills, versiones, "versiones"), (v.pills_v, vertical, "verticales")):
            if quiero is None:
                continue
            fuera = [x for x in quiero if validas and x not in validas]
            if fuera:
                malos.append("%s no válidas: %s" % (nombre, fuera))
                continue
            _marcar(((pills, quiero),))
            hechos.append("%s=%s" % (nombre, quiero))
        if hechos:
            v._guardar()                               # queda en el estado, como al pulsar ▶
        return {"ok": not malos, "hecho": hechos, "no": malos}
    return _y_foto(hacer)


def datos_evento(nombre=None, tipo=None, frase=None, tarjeta_final=None, fecha=None):
    v = _SERVIDOR["ventana"]
    import motor

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        if tipo is not None:
            claves = [v.c_tipo.itemData(i) for i in range(v.c_tipo.count())]
            if tipo not in claves:
                return {"ok": False, "motivo": "tipo no válido: %s (valen %s)" % (tipo, claves)}
            i = claves.index(tipo)
            v.c_tipo.setCurrentIndex(i)
            try:
                v.seg_tipo.poner(i)
            except Exception:
                pass
        if fecha is not None:                    # (3-dic) la fecha del evento: AAAA-MM-DD o DD/MM/AAAA; «» la quita
            import datetime
            import re
            t = str(fecha).strip()
            m = re.match(r"^(\d{1,2})\D(\d{1,2})\D(\d{4})$", t)
            try:
                iso = (datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m
                       else datetime.date.fromisoformat(t)).isoformat() if t else ""
            except ValueError:
                return {"ok": False, "motivo": "fecha no válida: %s (AAAA-MM-DD o DD/MM/AAAA)" % t}
            motor.poner_datos_evento({"fecha_evento": iso})
        for campo, valor in ((v.e_nombre, nombre), (v.e_frase, frase), (v.e_fecha, tarjeta_final)):
            if valor is not None:
                campo.setText(str(valor).strip())
        v._guardar()
        return {"ok": True, "evento": {"nombre": v.e_nombre.text(), "tipo": v.c_tipo.currentData(),
                                       "frase": v.e_frase.text(), "tarjeta_final": v.e_fecha.text(),
                                       "fecha": motor.fecha_evento() or ""}}
    return _y_foto(hacer)


def plantillas():
    v = _SERVIDOR["ventana"]

    def leer():
        h = v._datos_modo_horizontal() if hasattr(v, "_datos_modo_horizontal") else {}
        pl = getattr(v, "plantillas", None)
        import motor
        return {"horizontal": {"modo": h.get("modo"), "elegidas": h.get("pl") or [],
                               "disponibles": [{"clave": f[0], "nombre": f[1], "dura_y_pesa": f[2]}
                                               for f in h.get("plantillas") or []]},
                "vertical": {"categoria": motor.categoria_plantillas(v.est),
                             "marcadas": sorted(getattr(pl, "marcadas", None) or []),
                             "disponibles": [i.get("nombre") for i in getattr(pl, "infos", None) or []],
                             # (21-dic, mejora 2518) el VIDEO VERTICAL de 1 min del programa (interruptor de la página)
                             "video_1min": "1min" in (v._versiones_v() if hasattr(v, "_versiones_v") else [])}}
    return _en_ventana(leer)


def elegir_plantillas(modo=None, horizontal=None, verticales=None, categoria=None):
    v = _SERVIDOR["ventana"]

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        hechos = []
        if categoria is not None:
            if categoria not in ("xv", "boda"):
                return {"ok": False, "motivo": "categoría: xv o boda"}
            v._categoria_plantillas(categoria)
            hechos.append("categoria=%s" % categoria)
        if modo is not None or horizontal is not None:
            actual = v._datos_modo_horizontal()
            m = modo or actual.get("modo") or "auto"
            if m not in ("auto", "plantilla", "ambos"):
                return {"ok": False, "motivo": "modo: auto, plantilla o ambos"}
            claves = {f[0] for f in actual.get("plantillas") or []}
            pl = list(horizontal if horizontal is not None else actual.get("pl") or [])
            fuera = [c for c in pl if c not in claves]
            if fuera:
                return {"ok": False, "motivo": "plantillas horizontales que no existen: %s (hay %s)" % (fuera, sorted(claves))}
            if m != "auto" and not pl:
                return {"ok": False, "motivo": "con «%s» elige al menos una plantilla horizontal" % m}
            v._poner_modo_horizontal(m, pl)
            hechos.append("horizontal=%s %s" % (m, pl))
        if verticales is not None:
            disp = {i.get("nombre") for i in getattr(v.plantillas, "infos", None) or []}
            fuera = [n for n in verticales if n not in disp]
            if fuera:
                return {"ok": False, "motivo": "verticales que no existen en la categoría: %s" % fuera}
            v.plantillas.elegidas(sorted(verticales))
            v._plantillas_elegidas(sorted(verticales))
            hechos.append("verticales=%s" % sorted(verticales))
        return {"ok": True, "hecho": hechos}
    return _y_foto(hacer)


def abrir_en_davinci(video):
    import motor
    v = _SERVIDOR["ventana"]
    ev = motor.leer_estado().get("evento")
    editables = motor.videos_editables(ev) if ev else []

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        if os.environ.get("TRAILER_EDITOR") == "propio":       # (25-dic) armado sin DaVinci: el evento entero, a su editor
            donde = v._editar_donde(ev)
            if not donde:
                return {"ok": False, "motivo": "aquí se arma sin DaVinci y no hay un editor (o un evento armado) para abrirlo"}
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, lambda: v._editar_en(donde[0][0], ev))      # (enseña un aviso: no se espera a que lo cierren)
            return {"ok": True, "mensaje": "%s: los pasos salen en la ventana" % donde[0][1]}
        if editables and video not in editables:
            return {"ok": False, "motivo": "ese video no está entre los editables: %s" % editables}
        v._editar_en_davinci(video=video or None)
        return {"ok": True, "mensaje": "abriendo en DaVinci %s" % (video or "la línea del evento")}
    return _y_foto(hacer)


def renderizar_editado(videos=None):
    import motor
    v = _SERVIDOR["ventana"]
    ev = motor.leer_estado().get("evento")
    editables = motor.videos_editables(ev) if ev else []
    elegidos = list(videos or editables)

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        if not ev:
            return {"ok": False, "motivo": "todavía no hay ningún evento armado"}
        if os.environ.get("TRAILER_EDITOR") == "propio":
            return {"ok": False, "motivo": "aquí se arma sin DaVinci: lo editado se exporta desde su editor"}
        fuera = [x for x in elegidos if editables and x not in editables]
        if fuera or not elegidos:
            return {"ok": False, "motivo": "videos que se pueden renderizar: %s" % editables}
        v._renderizar_editado(elegidos=elegidos)
        return {"ok": v.trabajo is not None, "mensaje": "renderizando lo editado: %s" % elegidos}
    return _y_foto(hacer)


def abrir_carpeta():
    import motor
    ev = motor.leer_estado().get("evento")
    if not ev:
        return {"ok": False, "motivo": "todavía no hay ningún evento"}
    d = rutas.carpeta_terminado(ev)
    if not os.path.isdir(d):
        return {"ok": False, "motivo": "aún no existe: %s" % d}
    rutas.abrir(d)
    return {"ok": True, "carpeta": d}


ESPERAR_MAX_S = 600
# (20-dic, auditoría: «que esperar no deje colgado al cliente») de fábrica, menos de un minuto: hay clientes MCP que
# cortan cualquier llamada a los 60 s (y con 120 de fábrica la primera «esperar» ya se les caía). Quien puede esperar
# más lo pide; por el puente stdio (mcp_puente) la espera va en trozos, con avisos de avance y se puede cancelar.
ESPERAR_S = 50


def esperar(segundos=ESPERAR_S):
    """(2-dic, «mejora su rapidez») Espera, sin preguntar a cada rato, a que el trabajo en curso termine o se detenga
    (como mucho «segundos», hasta 10 min); si no trabaja, contesta ya. Devuelve el estado, «termino» y el «motivo»:
    termino · fallo · aviso (algo espera a la persona) · tiempo (sigue trabajando: se llama otra vez) · sin_trabajo."""
    try:
        segundos = max(1.0, min(float(segundos or ESPERAR_S), ESPERAR_MAX_S))
    except (TypeError, ValueError):
        segundos = float(ESPERAR_S)
    t0 = time.time()
    e = estado()
    if not e.get("trabajando"):
        return dict(e, termino=True, motivo="sin_trabajo", espero_s=0.0)
    while time.time() - t0 < segundos and encendida():
        time.sleep(0.25)
        d = _FOTO["d"] if _FOTO["d"] is not None and time.time() - _FOTO["t"] < FOTO_VALE_S else None
        if d is not None and not d.get("trabajando"):
            break
        if d is not None and d.get("esperando_a_la_persona"):
            break                                      # un aviso espera a la persona: que lo sepa quien pregunta
    e = estado()
    if not e.get("trabajando"):
        motivo = "fallo" if e.get("ultimo_error") else "termino"
    else:
        motivo = "aviso" if e.get("esperando_a_la_persona") else "tiempo"
    return dict(e, termino=not e.get("trabajando"), motivo=motivo, espero_s=round(time.time() - t0, 1))


def videos(corto=False):
    """Los videos terminados del evento y los editables. corto (lo que recibe una IA): la carpeta UNA vez y de cada
    video su nombre, MB y cuándo se hizo; si no (JSON de /api/videos, como siempre), la ruta entera de cada uno."""
    import motor
    ev = _est().get("evento")
    if not ev:
        return {"evento": None, "videos": [], "editables": []}
    d = rutas.videos_terminados(ev)
    out = []
    for p in rutas.videos_del_evento(ev):        # (mejora 2506) también los de 1 TRAILERS, 2 VERTICALES…
        f = os.path.basename(p)
        if f.lower().endswith((".mp4", ".mov")):
            try:
                s = os.stat(p)
            except OSError:
                continue
            mb = round(s.st_size / 1e6, 1)
            out.append({"nombre": f, "mb": mb, "hecho": time.strftime("%Y-%m-%d %H:%M", time.localtime(s.st_mtime))}
                       if corto else {"archivo": p, "mb": mb})
    try:
        editables = motor.videos_editables(ev)
    except Exception:
        editables = []
    return {"evento": ev, "carpeta": d, "videos": out, "editables": editables}


REGISTRO_LINEAS = 40
REGISTRO_ANCHO = 500
_AVISO_REG = None


def registro(lineas=None, buscar=None, solo_avisos=False, enteras=False):
    """(20-dic) El registro para una IA: las últimas «lineas» (40) sin la fecha repetida (solo la hora; el día, una vez)
    ni el nivel INFO, cortadas a 500 letras (había líneas de 35 000: 80 líneas eran 34 KB). «buscar» deja las que
    llevan ese texto y «solo_avisos» las de aviso o error (con su traza): se mira el archivo entero (1 MB)."""
    global _AVISO_REG
    import re
    try:
        n = max(1, min(1000, int(lineas or REGISTRO_LINEAS)))
    except (TypeError, ValueError):
        n = REGISTRO_LINEAS
    filtra = bool(buscar) or bool(solo_avisos)
    crudas = _ultimas_lineas(100000 if filtra else n, (1 << 20) if filtra else None)
    if _AVISO_REG is None:
        _AVISO_REG = re.compile(r"\b(error|aviso|fall[oó]|fallid[oa]|failed|traceback|no se pudo|no arranc[oó])\b", re.I)
    aguja = str(buscar).casefold() if buscar else None
    elegidas, tomar = [], not filtra
    for l in crudas:
        fechada = l[:4].isdigit() and l[4:5] == "-"
        if filtra and fechada:                             # las que siguen sin fecha (la traza) van con la suya
            nivel = l[21:28].strip()
            tomar = (aguja is None or aguja in l.casefold()) and \
                (not solo_avisos or nivel not in ("INFO", "DEBUG") or bool(_AVISO_REG.search(l)))
        elif filtra and aguja is not None and not tomar and aguja in l.casefold():
            elegidas.append(l)
            continue
        if tomar:
            elegidas.append(l)
    salida, dia = [], None
    for l in elegidas[-n:]:
        if l[:4].isdigit() and l[4:5] == "-" and len(l) > 21:
            if l[:10] != dia:
                dia = l[:10]
                salida.append("— %s —" % dia)
            nivel, _, texto = l[21:].partition(" ")
            l = "%s %s%s" % (l[11:19], "" if nivel == "INFO" else nivel + " ", texto.strip())
        if not enteras and len(l) > REGISTRO_ANCHO:
            l = "%s… (+%d letras: «enteras» la da completa)" % (l[:REGISTRO_ANCHO], len(l) - REGISTRO_ANCHO)
        salida.append(l)
    return {"lineas": salida}


# --------------------------------------------------------------------------------------------------- MCP (tools)
INSTRUCCIONES = (
    "Controla Tráiler automático: arma tráilers de eventos (XV, bodas…) en DaVinci Resolve y los renderiza. Orden: "
    "«estado» (instantáneo; su «que_sigue» dice el paso que toca) → «agregar_material» si falta → «armar» → «esperar» "
    "hasta que termine (si motivo = tiempo, otra vez) → «videos». «davinci» dice cómo está DaVinci y «registro» qué "
    "hizo. Con un trabajo en marcha no se cambia nada. Si un aviso espera a la persona, solo ella lo contesta: díselo. "
    "Por el puente (stdio), si el programa está cerrado se abre solo al llamar a una herramienta.")
_DURACIONES = ["1min", "3min", "15min", "30min"]         # las de motor.VERSIONES (aquí no se carga el motor: el puente)
_LISTA_DUR = {"type": "array", "items": {"type": "string", "enum": _DURACIONES}}
_LISTA = {"type": "array", "items": {"type": "string"}}
_SI_NO = {"type": "object", "additionalProperties": {"type": "boolean"}}


def _h(nombre, titulo, descripcion, props=None, pide=(), lee=False, destruye=False, repetible=False):
    """Una herramienta MCP con sus «annotations». lee = no cambia nada (readOnlyHint); en las que sí cambian algo:
    destruye = puede pisar o cortar algo ya hecho (destructiveHint) y repetible = llamarla dos veces igual deja lo
    mismo que una (idempotentHint). Ninguna sale de esta computadora (openWorldHint falso). El nombre a la vista va
    una vez (annotations.title): la lista entera va al contexto de la IA en cada sesión."""
    esquema = {"type": "object", "properties": props or {}}
    if pide:
        esquema["required"] = list(pide)
    notas = {"title": titulo, "readOnlyHint": bool(lee), "openWorldHint": False}
    if not lee:
        notas.update(destructiveHint=bool(destruye), idempotentHint=bool(repetible))
    return {"name": nombre, "description": descripcion, "inputSchema": esquema, "annotations": notas}


def _d(esquema, descripcion, **mas):
    return dict(esquema, description=descripcion, **mas)


HERRAMIENTAS = [
    _h("estado", "Estado del programa",
       "Qué hace el programa ahora, al instante: si trabaja, paso, avance (0-1), hora de fin, evento, DaVinci, aviso "
       "que espera a la persona, armado a medias, último error y «que_sigue» (el paso que toca). Mírala antes de dar "
       "una orden.", lee=True),
    _h("armar", "Armar y renderizar",
       "Empieza el armado (como ▶) con el material ya cargado: analiza, arma en DaVinci Resolve y renderiza; tarda de "
       "minutos a horas: sigue con «esperar». Sin argumentos, lo elegido en la ventana. Un evento ya armado se REHACE "
       "y se reemplazan sus videos. Con las dos listas vacías, solo las plantillas elegidas.",
       {"versiones": _d(_LISTA_DUR, "Duraciones horizontales que se arman; [] = ninguna"),
        "vertical": _d(_LISTA_DUR, "Duraciones verticales 9:16 que se arman; [] = ninguna"),
        "render": _d({"type": "boolean"}, "false = solo armar en DaVinci, sin renderizar (de fábrica, true)"),
        "apagar": _d({"type": "boolean"}, "true = apagar la PC cuando este armado termine BIEN y la cola de eventos "
                                          "quede vacía (avisa 60 s antes con «No apagar»; de fábrica, no)")},
       destruye=True),
    _h("continuar", "Continuar el armado a medias",
       "Sigue el armado que quedó a medias (se cerró el programa, DaVinci o la PC) sin repetir lo ya armado ni "
       "renderizado. «estado» > a_medias dice si hay uno."),
    _h("cancelar", "Cancelar el trabajo",
       "Corta el trabajo en curso. Lo ya armado queda en DaVinci; el video que se estaba renderizando se pierde.",
       destruye=True, repetible=True),
    _h("agregar_material", "Agregar material",
       "Agrega carpetas de fotos y videos del evento (como soltarlas en la ventana): se usan donde están, nada se "
       "copia ni se borra. No arma. La ventana puede pedir datos a la persona.",
       {"carpetas": _d(_LISTA, "Rutas completas de carpetas (o archivos) en esta computadora")}, pide=("carpetas",)),
    _h("esperar", "Esperar al trabajo",
       "Espera a que el trabajo termine, falle o pida algo a la persona. Devuelve el estado con «termino» y «motivo»: "
       "termino, fallo, aviso (la persona debe contestar), tiempo (sigue trabajando: llámala otra vez) o sin_trabajo.",
       {"segundos": _d({"type": "integer", "minimum": 1, "maximum": ESPERAR_MAX_S, "default": ESPERAR_S},
                       "Cuánto esperar como mucho. Si tu cliente corta las llamadas largas, no pases de 50")},
       lee=True),
    _h("registro", "Registro del programa",
       "Las últimas líneas del registro: qué hizo y cuánto tardó cada paso. Para hallar un fallo sin leerlo todo: "
       "solo_avisos o buscar.",
       {"lineas": _d({"type": "integer", "minimum": 1, "maximum": 1000, "default": REGISTRO_LINEAS}, "Cuántas líneas"),
        "buscar": _d({"type": "string"}, "Solo las líneas que llevan este texto (da igual mayúsculas)"),
        "solo_avisos": _d({"type": "boolean"}, "true = solo avisos y errores, con su traza"),
        "enteras": _d({"type": "boolean"}, "true = sin cortar las líneas largas (se cortan a 500 letras)")},
       lee=True),
    _h("videos", "Videos terminados",
       "Los videos terminados del evento (nombre, MB y cuándo se hizo) con su carpeta, y los «editables»: los que se "
       "pueden abrir en DaVinci o renderizar de nuevo.", lee=True),
    _h("davinci", "Estado de DaVinci Resolve",
       "Cómo está DaVinci Resolve visto desde fuera (no lo frena): abierto, proyecto, si un cuadro lo bloquea, las "
       "líneas del evento y, armando, qué versión arma y la cola de render video por video.", lee=True),
    _h("ajustes", "Ver los ajustes",
       "Lee los ajustes: interruptores (clave, texto, encendido), ruido, voz original por versión, duraciones, datos "
       "del evento, modo horizontal y si la IA local y el oído están listos.", lee=True),
    _h("cambiar_ajustes", "Cambiar ajustes",
       "Cambia ajustes como en la ventana (no con un trabajo en marcha). Solo cambia lo que mandes.",
       {"interruptores": _d(_SI_NO, "{clave: true|false} con las claves de «ajustes», p. ej. {\"nitidez\": false}. "
                                    "«api» no se toca desde aquí"),
        "ruido": _d({"type": "integer", "minimum": 0, "maximum": 100}, "Fuerza del quita-ruido"),
        "voz": _d(_SI_NO, "{versión: true|false}: dejar la voz original en esa versión, p. ej. {\"15min\": true}"),
        "versiones": _d(_LISTA_DUR, "Duraciones horizontales elegidas"),
        "vertical": _d(_LISTA_DUR, "Duraciones verticales 9:16 elegidas")}, repetible=True),
    _h("datos_evento", "Datos del evento",
       "Pone los datos del evento que salen en los títulos (no con un trabajo en marcha). Solo cambia lo que mandes.",
       {"nombre": _d({"type": "string"}, "Nombre(s) de la festejada o de los novios"),
        "tipo": _d({"type": "string"}, "Tipo de evento: una clave de «ajustes» > evento > tipos (xv, boda…)"),
        "frase": _d({"type": "string"}, "Frase bajo el nombre"),
        "tarjeta_final": _d({"type": "string"}, "Texto de la tarjeta final"),
        "fecha": _d({"type": "string"}, "Fecha del evento, AAAA-MM-DD o DD/MM/AAAA; «» vuelve a la del material")},
       repetible=True),
    _h("plantillas", "Ver las plantillas",
       "Las plantillas que hay y las elegidas: horizontales (modo auto, plantilla o ambos; clave, nombre y duración) y "
       "verticales (categoría xv o boda, marcadas y disponibles).", lee=True),
    _h("elegir_plantillas", "Elegir plantillas",
       "Elige plantillas (no con un trabajo en marcha). Solo cambia lo que mandes.",
       {"modo": _d({"type": "string", "enum": ["auto", "plantilla", "ambos"]},
                   "auto = el programa edita a las duraciones; plantilla = solo las plantillas elegidas; ambos"),
        "horizontal": _d(_LISTA, "Claves de «plantillas» > horizontal > disponibles (p2, t:<nombre>, l:<nombre>)"),
        "verticales": _d(_LISTA, "Nombres de «plantillas» > vertical > disponibles; [] = ninguna"),
        "categoria": _d({"type": "string", "enum": ["xv", "boda"]}, "Categoría de las verticales")}, repetible=True),
    _h("abrir_en_davinci", "Abrir un video en DaVinci",
       "Abre en DaVinci, en Edición, el proyecto de UN video ya armado para retocarlo a mano (cambia el proyecto "
       "abierto en DaVinci).",
       {"video": _d({"type": "string"}, "Su nombre tal cual sale en «videos» > editables")}, pide=("video",),
       repetible=True),
    _h("renderizar_editado", "Renderizar lo editado",
       "Renderiza de nuevo los videos con lo retocado a mano en DaVinci, sin volver a armar: reemplaza los archivos de "
       "esos videos. Sigue con «esperar».",
       {"videos": _d(_LISTA, "Nombres de «videos» > editables; sin esto, todos")}, destruye=True),
    _h("abrir_carpeta", "Abrir la carpeta de videos",
       "Abre en el Explorador (Finder en Mac), en la pantalla de la persona, la carpeta de los videos terminados.",
       repetible=True),
]
_ESQUEMAS = {h["name"]: h["inputSchema"] for h in HERRAMIENTAS}
_HACER = {
    "estado": lambda a: estado(),
    "armar": lambda a: armar(a.get("versiones"), a.get("vertical"), a.get("render"), a.get("apagar")),
    "continuar": lambda a: continuar(),
    "cancelar": lambda a: cancelar(),
    "agregar_material": lambda a: material(a.get("carpetas")),
    "esperar": lambda a: esperar(a.get("segundos") or ESPERAR_S),
    "registro": lambda a: registro(a.get("lineas"), a.get("buscar"), a.get("solo_avisos"), a.get("enteras")),
    "videos": lambda a: videos(corto=True),
    "davinci": lambda a: davinci(),
    "ajustes": lambda a: ajustes(),
    "cambiar_ajustes": lambda a: cambiar_ajustes(a.get("interruptores"), a.get("ruido"), a.get("voz"),
                                                 a.get("versiones"), a.get("vertical")),
    "datos_evento": lambda a: datos_evento(a.get("nombre"), a.get("tipo"), a.get("frase"), a.get("tarjeta_final"),
                                           a.get("fecha")),
    "plantillas": lambda a: plantillas(),
    "elegir_plantillas": lambda a: elegir_plantillas(a.get("modo"), a.get("horizontal"), a.get("verticales"),
                                                     a.get("categoria")),
    "abrir_en_davinci": lambda a: abrir_en_davinci(a.get("video")),
    "renderizar_editado": lambda a: renderizar_editado(a.get("videos")),
    "abrir_carpeta": lambda a: abrir_carpeta(),
}
_VERDAD = {"true": True, "si": True, "sí": True, "1": True, "false": False, "no": False, "0": False}


def _revisar(nombre, args):
    """(20-dic, «errores que digan QUÉ hacer») Los argumentos contra el esquema de la herramienta: (argumentos, None) o
    (None, qué está mal y cómo va). Arregla lo obvio (una duración suelta -> lista, «60» -> 60, «true» -> True) y NO
    deja pasar un parámetro que no existe: callado se ignoraba, como el «render: false» que renderizó 5 videos."""
    props = _ESQUEMAS[nombre].get("properties") or {}
    if args is None:
        args = {}
    if not isinstance(args, dict):
        return None, "los argumentos de «%s» van en un objeto JSON ({\"parámetro\": valor})" % nombre
    limpio = {}
    for k, val in args.items():
        if k not in props:
            return None, "«%s» no es un parámetro de «%s»; tiene: %s" % (
                k, nombre, ", ".join(props) or "ninguno (va sin argumentos)")
        if val is None:
            continue
        p = props[k]
        tipo = p.get("type")
        mal = None
        if tipo == "array":
            val = [val] if isinstance(val, str) else val
            if not isinstance(val, list) or any(not isinstance(x, str) for x in val):
                mal = "es una lista de textos, p. ej. [\"%s\"]" % ((p.get("items") or {}).get("enum") or ["…"])[0]
            else:
                valen = (p.get("items") or {}).get("enum")
                fuera = [x for x in val if valen and x not in valen]
                if fuera:
                    mal = "no vale %s; valen: %s" % (", ".join(fuera), ", ".join(valen))
        elif tipo == "integer":
            if isinstance(val, str):
                try:
                    val = float(val.strip().replace(",", "."))
                except ValueError:
                    pass
            if isinstance(val, float) and val == val and abs(val) != float("inf"):
                val = int(round(val))
            if isinstance(val, bool) or not isinstance(val, int):
                mal = "es un número entero"
            elif p.get("minimum") is not None and val < p["minimum"] or p.get("maximum") is not None and \
                    val > p["maximum"]:
                val = max(p.get("minimum", val), min(p.get("maximum", val), val))      # al borde que le toca
        elif tipo == "boolean":
            val = _VERDAD.get(val.strip().lower(), val) if isinstance(val, str) else val
            if not isinstance(val, bool):
                mal = "es true o false"
        elif tipo == "string":
            val = str(val) if isinstance(val, (int, float)) and not isinstance(val, bool) else val
            if not isinstance(val, str):
                mal = "es un texto"
            elif p.get("enum") and val not in p["enum"]:
                mal = "vale %s" % ", ".join(p["enum"])
        elif tipo == "object":
            if not isinstance(val, dict):
                mal = "es un objeto {clave: true|false}"
            else:
                val = {str(a): (_VERDAD.get(b.strip().lower(), b) if isinstance(b, str) else b) for a, b in val.items()}
                if any(not isinstance(b, bool) for b in val.values()):
                    mal = "lleva true o false en cada clave"
        if mal:
            return None, "«%s» %s (%s)" % (k, mal, p.get("description") or nombre)
        limpio[k] = val
    for k in _ESQUEMAS[nombre].get("required") or ():
        if k not in limpio:
            return None, "falta «%s»: %s" % (k, props[k].get("description") or "")
    return limpio, None


def _llamar(nombre, args, para_ia=True):
    """Hace la herramienta. para_ia: lo que recibe una IA por MCP (corto); si no, el JSON de /api/… de siempre."""
    if nombre not in _HACER:
        raise KeyError(nombre)
    args, mal = _revisar(nombre, args)
    if mal:
        return {"ok": False, "motivo": mal, "argumentos_mal": True}
    if not para_ia and nombre == "videos":
        return videos()
    if not para_ia and nombre == "registro" and not (args.get("buscar") or args.get("solo_avisos")):
        return {"lineas": _ultimas_lineas(args.get("lineas") or 80)}
    return _HACER[nombre](args)


def _texto(nombre, res):
    """El resultado como lo lee la IA: JSON en una línea (con sangría eran un 20-40 % más letras) y el registro, sus
    líneas tal cual (dentro de JSON cada ruta de Windows lleva las barras dobles)."""
    if nombre == "registro" and isinstance(res, dict) and isinstance(res.get("lineas"), list):
        return "\n".join(res["lineas"]) or "(nada: el registro está vacío o ninguna línea coincide)"
    return json.dumps(res, ensure_ascii=False)


LLAMADA = "llamada"


def saludo_mcp(params=None):
    """El resultado de «initialize»: el MISMO en el programa (/mcp) y en el puente stdio (mcp_puente)."""
    pedida = params.get("protocolVersion") if isinstance(params, dict) else None
    return {"protocolVersion": pedida if pedida in VERSIONES_MCP else VERSION_MCP,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": NOMBRE_MCP, "title": "Tráiler automático", "version": _version()},
            "instructions": INSTRUCCIONES}


def error_mcp(ident, codigo, texto):
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": codigo, "message": texto}}


def mcp_local(msg):
    """(20-dic) Lo de MCP que se contesta sin tocar la ventana, en UN sitio para que el programa (/mcp) y el puente
    stdio digan exactamente lo mismo: el saludo, el ping, la lista de herramientas y el «no existe» de todo lo demás.
    Devuelve la respuesta, None si no hay nada que decir (una notificación o una respuesta del cliente) o LLAMADA si
    es «tools/call» (eso sí va a la ventana)."""
    if not isinstance(msg, dict):
        return error_mcp(None, -32600, "mensaje JSON-RPC no válido: va un objeto con «method»")
    metodo, ident = msg.get("method"), msg.get("id")
    if metodo is None or ident is None:
        return None                                    # notificaciones (initialized, cancelled…) y respuestas
    if isinstance(ident, bool) or not isinstance(ident, (str, int, float)):
        return error_mcp(None, -32600, "mensaje JSON-RPC no válido: «id» es un texto o un número")
    if metodo == "initialize":
        return {"jsonrpc": "2.0", "id": ident, "result": saludo_mcp(msg.get("params"))}
    if metodo == "ping":
        return {"jsonrpc": "2.0", "id": ident, "result": {}}
    if metodo == "tools/list":
        return {"jsonrpc": "2.0", "id": ident, "result": {"tools": HERRAMIENTAS}}
    if metodo == "tools/call":
        return LLAMADA
    return error_mcp(ident, -32601, "método no soportado: %s (este servidor solo tiene herramientas: tools/list y "
                                    "tools/call)" % metodo)


def resultado_mcp(ident, texto, mal=False):
    return {"jsonrpc": "2.0", "id": ident, "result": {"content": [{"type": "text", "text": texto}], "isError": mal}}


def previo_mcp(msg):
    """Lo que de una «tools/call» se contesta SIN la ventana (y, en el puente, sin abrir el programa): la herramienta
    que no existe y los argumentos mal puestos. None = está bien pedida: hay que hacerla."""
    p = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    nombre = p.get("name")
    if nombre not in _HACER:
        return error_mcp(msg.get("id"), -32602, "herramienta desconocida: %s (hay: %s)" % (nombre, ", ".join(_HACER)))
    _args, mal = _revisar(nombre, p.get("arguments"))
    if mal:
        return resultado_mcp(msg.get("id"), _texto(nombre, {"ok": False, "motivo": mal, "argumentos_mal": True}), True)
    return None


def _mcp(msg):
    """Un mensaje JSON-RPC de MCP -> respuesta (o None si es una notificación)."""
    r = mcp_local(msg)
    if r != LLAMADA:
        return r
    r = previo_mcp(msg)
    if r is not None:
        return r
    nombre = msg["params"]["name"]
    try:
        res = _llamar(nombre, msg["params"].get("arguments"))
        return resultado_mcp(msg.get("id"), _texto(nombre, res), isinstance(res, dict) and res.get("ok") is False)
    except Exception as ex:                                # (antes, un KeyError de dentro salía «herramienta desconocida»)
        return resultado_mcp(msg.get("id"), "Error en «%s»: %s" % (nombre, ex), True)


# ------------------------------------------------------------------------------------------------ servidor HTTP
RUTAS_GET = {"/api/estado": "estado", "/api/esperar": "esperar", "/api/registro": "registro", "/api/videos": "videos",
             "/api/ajustes": "ajustes", "/api/plantillas": "plantillas", "/api/davinci": "davinci"}
RUTAS_POST = {"/api/armar": "armar", "/api/continuar": "continuar", "/api/cancelar": "cancelar",
              "/api/material": "agregar_material", "/api/ajustes": "cambiar_ajustes",
              "/api/plantillas": "elegir_plantillas", "/api/datos_evento": "datos_evento",
              "/api/abrir_en_davinci": "abrir_en_davinci", "/api/renderizar_editado": "renderizar_editado",
              "/api/abrir_carpeta": "abrir_carpeta"}
CUERPO_MAX = 1 << 20
_CLASES = {}


def _clases_http():
    """(el manejador, el servidor). Se definen al encender: http.server no se carga solo por importar este módulo."""
    if _CLASES:
        return _CLASES["manejador"], _CLASES["servidor"]
    from hmac import compare_digest
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs, urlsplit

    class _Manejador(BaseHTTPRequestHandler):
        server_version = "TrailerAutomatico"
        protocol_version = "HTTP/1.1"  # (2-dic, «mejora su conexión») la conexión se reutiliza: sin abrir una por llamada
        disable_nagle_algorithm = True  # (20-dic) cabeceras y cuerpo salen ya: sin la espera de Nagle entre los dos

        def log_message(self, *_a):                     # sin ruido en la consola
            pass

        def _responder(self, codigo, cuerpo=None, tipo="application/json", cerrar=False):
            datos = b"" if cuerpo is None else json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", tipo + "; charset=utf-8")
            self.send_header("Content-Length", str(len(datos)))
            self.send_header("Cache-Control", "no-store")
            if cerrar or self.close_connection:
                self.send_header("Connection", "close")
            self.end_headers()
            if datos:
                self.wfile.write(datos)

        def _tirar_cuerpo(self):
            """Lee y tira el cuerpo de una petición que no se va a atender (hasta 1 MB)."""
            try:
                resto = min(int(self.headers.get("Content-Length") or 0), CUERPO_MAX)
                while resto > 0:
                    trozo = self.rfile.read(min(65536, resto))
                    if not trozo:
                        break
                    resto -= len(trozo)
            except (OSError, ValueError):
                pass

        def _permitido(self):
            # (20-dic, VISTO en el arnés) a quien no pasa se le lee el cuerpo y se le CIERRA la conexión: se le
            # contestaba sin leerlo y, con la conexión abierta, ese cuerpo se tomaba como la petición siguiente
            # («400 Bad Request» en la primera llamada buena después de una clave mala)
            if self.server is not _SERVIDOR.get("http"):    # una conexión de antes de apagar la API: ya no manda
                self._tirar_cuerpo()
                self._responder(503, {"error": "la API se apagó: enciéndela en Ajustes > API · MCP"}, cerrar=True)
                return False
            origen = self.headers.get("Origin")
            # (17-dic, auditoría) con startswith pasaba «http://localhost.otro-sitio.com»: el ANFITRIÓN exacto (la
            # clave sigue protegiendo igual)
            anfitrion = ""
            if origen:
                try:
                    u = urlsplit(origen)
                    anfitrion = (u.hostname or "") if u.scheme in ("http", "https") else ""
                except ValueError:
                    anfitrion = ""
            if origen and anfitrion not in ("127.0.0.1", "localhost", "::1"):
                self._tirar_cuerpo()
                self._responder(403, {"error": "desde una página web, no"}, cerrar=True)
                return False
            dada = (self.headers.get("Authorization") or "").replace("Bearer ", "", 1).strip() or \
                (self.headers.get("X-Clave") or "").strip()
            # (20-dic) en octetos: comparar textos con una letra que no sea ASCII lanzaba TypeError (conexión cortada)
            if not dada or not compare_digest(dada.encode("utf-8", "replace"),
                                              (_SERVIDOR.get("clave") or "").encode("utf-8")):
                self._tirar_cuerpo()
                self._responder(401, {"error": "falta la clave o no es la de ahora: cabecera «Authorization: Bearer "
                                               "<clave>»; la clave está en Ajustes > API · MCP y en DATOS/api.json"},
                                cerrar=True)
                return False
            return True

        def _json(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0:
                return {}
            if n > CUERPO_MAX:                           # (20-dic) lo que sobraba se leía como la SIGUIENTE petición
                resto = n
                while 0 < resto and n - resto < 16 * CUERPO_MAX:
                    trozo = self.rfile.read(min(65536, resto))
                    if not trozo:
                        break
                    resto -= len(trozo)
                self.close_connection = resto > 0        # no se leyó entero: esta conexión ya no sirve
                raise OverflowError("el cuerpo pasa de 1 MB")
            return json.loads(self.rfile.read(n).decode("utf-8") or "{}")

        def _api(self, nombre, args):
            res = _llamar(nombre, args, para_ia=False)
            malos = isinstance(res, dict) and res.pop("argumentos_mal", False)
            return self._responder(400 if malos else 200, res)

        def do_GET(self):
            if not self._permitido():
                return
            u = urlsplit(self.path)
            try:
                if u.path in RUTAS_GET:
                    return self._api(RUTAS_GET[u.path], {k: val[0] for k, val in parse_qs(u.query).items()})
                if u.path == "/mcp":
                    return self._responder(405, {"error": "este servidor MCP no abre un flujo SSE: usa POST"})
                return self._responder(404, {"error": "no existe", "GET": sorted(RUTAS_GET),
                                             "POST": sorted(RUTAS_POST) + ["/mcp"]})
            except Exception as ex:
                return self._responder(500, {"error": str(ex)})

        def do_POST(self):
            if not self._permitido():
                return
            u = urlsplit(self.path)
            try:
                cuerpo = self._json()
            except OverflowError as ex:
                return self._responder(413, {"error": str(ex)})
            except ValueError:
                return self._responder(400, {"error": "el cuerpo no es JSON válido"})
            try:
                if u.path == "/mcp":
                    if isinstance(cuerpo, list):
                        res = [r for r in (_mcp(m) for m in cuerpo) if r is not None]
                        return self._responder(200, res) if res else self._responder(202)
                    res = _mcp(cuerpo)
                    return self._responder(200, res) if res is not None else self._responder(202)
                if u.path in RUTAS_POST:
                    return self._api(RUTAS_POST[u.path], cuerpo)
                return self._responder(404, {"error": "no existe", "GET": sorted(RUTAS_GET),
                                             "POST": sorted(RUTAS_POST) + ["/mcp"]})
            except Exception as ex:
                return self._responder(500, {"error": str(ex)})

        def do_DELETE(self):                              # fin de sesión MCP: no hay nada que cerrar
            if self._permitido():
                self._responder(200, {})

    class _Servidor(ThreadingHTTPServer):
        """(2-dic, VISTO en una prueba: con el programa instalado ya escuchando en 8765, otro servidor se abrió en el
        MISMO puerto —Windows lo deja con SO_REUSEADDR— y las llamadas se repartían entre los dos: unas «sin clave»)
        el puerto es EXCLUSIVO: si está ocupado, encender() prueba el siguiente."""
        allow_reuse_address = False
        daemon_threads = True

        def server_bind(self):
            import socket
            if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            self.abiertas = set()
            super().server_bind()

        # (20-dic, auditoría, VISTO en el arnés) al APAGAR la API solo se cerraba la escucha: una conexión ya abierta
        # (HTTP/1.1 las deja abiertas: el puente MCP) seguía dando órdenes con la API «apagada», y tenía ocupado el
        # puerto (al encender otra vez salía en el siguiente). Ahora se cortan todas (cortar_todo).
        def get_request(self):
            s, quien = super().get_request()
            self.abiertas.add(s)
            return s, quien

        def shutdown_request(self, request):
            self.abiertas.discard(request)
            super().shutdown_request(request)

        def cortar_todo(self):
            import socket
            for s in list(self.abiertas):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        def handle_error(self, request, client_address):   # el cliente cortó (o se apagó la API): sin traza a la
            pass                                           # salida de errores; lo demás ya contesta 500 con su texto

    _CLASES.update(manejador=_Manejador, servidor=_Servidor)
    return _Manejador, _Servidor


# ------------------------------------------------------------------------------------------- encender y apagar
def encendida():
    return _SERVIDOR.get("http") is not None


def encender(ventana):
    """Enciende la API (desde el hilo de la ventana). Devuelve la dirección o lanza el motivo."""
    if encendida():
        return direccion()
    from PySide6.QtCore import QObject, Signal
    manejador, servidor = _clases_http()

    class Puente(QObject):
        pedir = Signal(object)

        def __init__(self):
            super().__init__()
            self.pedir.connect(self._hacer)

        def _hacer(self, caja):                         # en el hilo de la ventana (este objeto vive en él)
            _atender(caja)
    import motor
    est = motor.leer_estado()
    base = int(est.get("api_puerto") or PUERTO)
    http, ultimo = None, None
    for p in range(base, base + 10):                    # si el puerto está ocupado, el siguiente
        try:
            http = servidor(("127.0.0.1", p), manejador)
            break
        except OSError as ex:
            ultimo = ex
    if http is None:
        raise RuntimeError("no hay un puerto libre entre %d y %d (%s)" % (base, base + 9, ultimo))
    http.daemon_threads = True
    _SERVIDOR.update(http=http, puente=Puente(), ventana=ventana, puerto=http.server_address[1], clave=clave(est))
    from PySide6.QtCore import QTimer
    tomar_foto()
    reloj = QTimer(_SERVIDOR["puente"])                 # (2-dic) la foto del estado, cada segundo (hilo de la ventana)
    reloj.timeout.connect(tomar_foto)
    reloj.start(1000)
    _SERVIDOR["reloj"] = reloj
    _SERVIDOR["hilo"] = threading.Thread(target=http.serve_forever, daemon=True, name="api")
    _SERVIDOR["hilo"].start()
    _anotar_archivo()
    return direccion()


def apagar():
    http = _SERVIDOR.get("http")
    reloj = _SERVIDOR.get("reloj")
    if reloj is not None:
        reloj.stop()
    _FOTO.update(d=None, t=0.0)
    _DV.update(d=None, t=0.0)
    _SERVIDOR.update(http=None, hilo=None, reloj=None)
    if http is not None:
        threading.Thread(target=lambda: (http.shutdown(), http.cortar_todo(), http.server_close()),
                         daemon=True).start()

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
Lo hace la MISMA ventana (como si la persona pulsara): todo pasa al hilo de la ventana por una señal; el servidor nunca
toca la ventana desde su hilo. Sin la clave, 401; con un «Origin» de una página web, 403 (nadie desde el navegador).
DATOS/api.json lleva la dirección y la clave para quien la necesite en esta computadora."""
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import rutas

PUERTO = 8765
VERSION_MCP = "2025-03-26"
_SERVIDOR = {"http": None, "hilo": None, "puente": None, "ventana": None, "puerto": None, "clave": None}


# ------------------------------------------------------------------------------------------- clave y configuración
def clave(est=None, crear=True):
    """La clave de la API (se crea una vez y queda en el estado)."""
    import motor
    est = est if est is not None else motor.leer_estado()
    c = est.get("api_clave")
    if not c and crear:
        c = secrets.token_urlsafe(24)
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
    return max(cand, key=os.path.getmtime) if cand else None


def conectar_claude():
    """(2-dic, la persona: «mejora el pop up para solo poner aquí y ya te conectas») Un clic: el puente del programa
    queda en Claude Code (configuración de usuario: todas sus sesiones) y en la app de Claude (sus servidores MCP
    locales). El diálogo «conector personalizado» de Claude NO sirve: lo abre Anthropic desde internet y pide una
    dirección pública. Devuelve [(dónde, bien, detalle)]."""
    import subprocess
    cmd, args = _exe_puente()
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
def _en_ventana(fn, espera=15.0):
    """Corre fn() en el hilo de la ventana y devuelve su resultado (o lanza su error)."""
    puente = _SERVIDOR.get("puente")
    if puente is None:
        raise RuntimeError("la API no está encendida")
    caja = {"fn": fn, "res": None, "err": None, "listo": threading.Event()}
    puente.pedir.emit(caja)
    if not caja["listo"].wait(espera):
        raise RuntimeError("la ventana está ocupada (quizá hay un aviso abierto esperando a la persona)")
    if caja["err"] is not None:
        raise caja["err"]
    return caja["res"]


def _y_foto(fn):
    """Una orden en la ventana y, enseguida, la foto del estado al día (si no, «esperar» veía la de antes)."""
    def hacer():
        try:
            return fn()
        finally:
            tomar_foto()
    return _en_ventana(hacer)


def _ultimas_lineas(n=80):
    ruta = os.path.join(rutas.DATOS, "registro", "registro.log")
    try:
        with open(ruta, "rb") as f:
            f.seek(0, 2)
            tam = f.tell()
            f.seek(max(0, tam - 400 * max(1, n)))
            lineas = f.read().decode("utf-8", "replace").splitlines()
        return lineas[-n:]
    except OSError:
        return []


_FOTO = {"t": 0.0, "d": None}
FOTO_VALE_S = 3.0               # (2-dic, «mejora su rapidez») «estado» contesta con la foto de la ventana de hace < 3 s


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
    return {"trabajando": trabajando,
            "progreso": round(float(getattr(v, "_prog", 0.0) or 0.0), 3) if trabajando else None,
            "paso": (getattr(pg, "nombres", None) or {}).get(activo, activo) if activo else None,
            "ahora": (getattr(pg, "ahora", "") or "") if pg is not None else "",
            "falta_min": int(round(resto / 60.0)) if resto is not None else None,
            "listo_a_las": time.strftime("%H:%M", time.localtime(time.time() + resto)) if resto is not None else None,
            "titulo": v.titulo.text() if hasattr(v, "titulo") else "",
            "esperando_a_la_persona": getattr(v, "popup_abierto", None) is not None,
            "material_listo": bool((getattr(v, "material", None) or {}).get("ok")),
            "versiones": v._versiones(), "versiones_verticales": v._versiones_v(),
            "ultimo_error": getattr(v, "_ultimo_fallo", None),
            "videos_ultimo_armado": [{"linea": n, "ok": bool(si), "archivo": r}
                                     for n, si, r in (res.get("videos") or [])]}


def tomar_foto():
    """(en el hilo de la ventana, cada segundo mientras la API está encendida) la foto que «estado» devuelve al instante:
    nadie espera a que la ventana se desocupe para saber qué hace."""
    try:
        _FOTO.update(d=_leer_ventana(), t=time.time())
    except Exception:
        pass


def estado():
    import motor
    if _FOTO["d"] is not None and time.time() - _FOTO["t"] < FOTO_VALE_S:
        d = dict(_FOTO["d"])
    else:
        d = _en_ventana(_leer_ventana)
    est = motor.leer_estado()
    pend = motor.leer_pendiente() or {}
    lineas = [l for l in _ultimas_lineas(30) if l[:4].isdigit()]
    # (2-dic) «a_medias» = lo que «continuar» puede seguir; con un armado corriendo, lo anotado es ESE armado (su
    # etapa se anota al terminar cada pase: decía «analizando el material» con DaVinci ya armando) y no se ofrece
    d.update({"programa": "Tráiler automático", "version": _version(), "evento": est.get("evento"),
              "a_medias": ({"etapa": pend.get("etapa"), "evento": pend.get("evento"), "cuando": pend.get("cuando")}
                           if pend.get("op") and not d.get("trabajando") else None),
              "ultima_linea": lineas[-1][20:].strip() if lineas else ""})
    return d


def _version():
    try:
        with open(os.path.join(rutas.CONFIG_PROG, "version.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def armar(versiones=None, vertical=None, render=None):
    v = _SERVIDOR["ventana"]
    validas = None
    try:
        import motor
        validas = set(motor.VERSIONES)
    except Exception:
        pass

    def hacer():
        if v.trabajo is not None:
            return {"ok": False, "motivo": "ya está trabajando"}
        for pills, quiero in ((v.pills, versiones), (v.pills_v, vertical)):
            if quiero is None:
                continue
            malas = [x for x in quiero if validas and x not in validas]
            if malas:
                return {"ok": False, "motivo": "duraciones no válidas: %s (valen %s)" % (malas, sorted(validas or []))}
            for k, b in pills.items():
                b.setChecked(k in quiero)
        if render is not None and hasattr(v, "ch_render"):
            v.ch_render.setChecked(bool(render))
        v._play(auto=True)
        if v.trabajo is None:
            motivo = next((l.split("▶ no arranca:", 1)[1].strip() for l in reversed(_ultimas_lineas(15))
                           if "▶ no arranca:" in l), "no arrancó (mira /api/registro)")
            return {"ok": False, "motivo": motivo}
        return {"ok": True, "mensaje": "armado empezado: %s" % v._texto_versiones()}
    return _y_foto(hacer)


def continuar():
    import motor
    v = _SERVIDOR["ventana"]
    pend = motor.leer_pendiente()

    def hacer():
        if v.trabajo is not None:
            return {"ok": False, "motivo": "ya está trabajando"}
        if not pend:
            return {"ok": False, "motivo": "no hay ningún armado a medias"}
        op = dict(pend.get("op") or {}, continuar=True)
        v._arrancar(op, bool(op.get("render", True)), "Continuando el armado de %s…" % (pend.get("evento") or "tu evento"))
        return {"ok": v.trabajo is not None, "mensaje": "continúa donde se quedó (%s)" % (pend.get("etapa") or "")}
    return _y_foto(hacer)


def cancelar():
    v = _SERVIDOR["ventana"]

    def hacer():
        if v.trabajo is None:
            return {"ok": False, "motivo": "no hay ningún trabajo"}
        v._cancelar_sin_preguntar()
        return {"ok": True, "mensaje": "cancelando (lo ya armado queda en DaVinci)"}
    return _y_foto(hacer)


def material(carpetas):
    v = _SERVIDOR["ventana"]
    carpetas = [os.path.abspath(c) for c in carpetas or [] if isinstance(c, str)]
    faltan = [c for c in carpetas if not os.path.exists(c)]
    if not carpetas or faltan:
        return {"ok": False, "motivo": "no existe: %s" % (faltan or "(ninguna carpeta)")}

    def hacer():
        if v.trabajo is not None:
            return {"ok": False, "motivo": "está trabajando: suelta el material al terminar"}
        v._recibir(carpetas)
        return {"ok": True, "mensaje": "mirando el material (puede pedir datos en la ventana)"}
    return _y_foto(hacer)


ESPERAR_MAX_S = 600


def esperar(segundos=120):
    """(2-dic, «mejora su rapidez») Espera, sin preguntar a cada rato, a que el trabajo en curso termine o se detenga
    (como mucho «segundos», hasta 10 min); si no trabaja, contesta ya. Devuelve el estado y si terminó."""
    segundos = max(1.0, min(float(segundos or 120), ESPERAR_MAX_S))
    t0 = time.time()
    e = estado()
    if not e.get("trabajando"):
        return dict(e, termino=True, espero_s=0.0)
    while time.time() - t0 < segundos:
        time.sleep(0.5)
        d = _FOTO["d"] if _FOTO["d"] is not None and time.time() - _FOTO["t"] < FOTO_VALE_S else None
        if d is not None and not d.get("trabajando"):
            break
        if d is not None and d.get("esperando_a_la_persona"):
            break                                      # un aviso espera a la persona: que lo sepa quien pregunta
    e = estado()
    return dict(e, termino=not e.get("trabajando"), espero_s=round(time.time() - t0, 1))


def videos():
    import motor
    ev = motor.leer_estado().get("evento")
    if not ev:
        return {"evento": None, "videos": []}
    d = rutas.videos_terminados(ev)
    out = []
    try:
        for f in sorted(os.listdir(d)):
            if f.lower().endswith((".mp4", ".mov")):
                p = os.path.join(d, f)
                out.append({"archivo": p, "mb": round(os.path.getsize(p) / 1e6, 1)})
    except OSError:
        pass
    return {"evento": ev, "carpeta": d, "videos": out}


# --------------------------------------------------------------------------------------------------- MCP (tools)
HERRAMIENTAS = [
    {"name": "estado", "description": "Qué está haciendo Tráiler automático: si trabaja, el paso (Analizar, IA y oído, "
     "Armar, Revisar, Renderizar, Masterizar), lo que hace ahora, el progreso (0-1, por el tiempo estimado de cada "
     "paso: el render pesa mucho), la hora de fin, el evento, si hay un armado a medias para continuar, el último "
     "error y los videos del último armado.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "armar", "description": "Empieza el armado (como pulsar ▶) con el material ya cargado: analiza, arma en "
     "DaVinci Resolve y renderiza. Sin argumentos usa lo elegido en la ventana.",
     "inputSchema": {"type": "object", "properties": {
         "versiones": {"type": "array", "items": {"type": "string"},
                       "description": "duraciones horizontales: 1min, 3min, 15min, 30min"},
         "vertical": {"type": "array", "items": {"type": "string"}, "description": "duraciones verticales 9:16"},
         "render": {"type": "boolean", "description": "renderizar al terminar (de fábrica sí)"}}}},
    {"name": "continuar", "description": "Sigue el armado que quedó a medias (programa, DaVinci o PC cerrados): lo ya "
     "armado y renderizado no se repite.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "cancelar", "description": "Corta el trabajo en curso; lo ya armado queda en DaVinci.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "agregar_material", "description": "Agrega carpetas de fotos y videos del evento (como soltarlas en la "
     "ventana). La ventana puede pedir datos a la persona.",
     "inputSchema": {"type": "object", "properties": {"carpetas": {"type": "array", "items": {"type": "string"}}},
                     "required": ["carpetas"]}},
    {"name": "esperar", "description": "Espera (sin preguntar a cada rato) a que el trabajo en curso termine, falle o "
     "pida algo a la persona; como mucho «segundos» (de fábrica 120, hasta 600). Devuelve el estado y si terminó.",
     "inputSchema": {"type": "object", "properties": {"segundos": {"type": "integer", "default": 120}}}},
    {"name": "registro", "description": "Las últimas líneas del registro del programa (qué hizo y cuánto tardó cada paso).",
     "inputSchema": {"type": "object", "properties": {"lineas": {"type": "integer", "default": 80}}}},
    {"name": "videos", "description": "Los videos terminados del evento actual (ruta y tamaño).",
     "inputSchema": {"type": "object", "properties": {}}},
]


def _llamar(nombre, args):
    args = args or {}
    if nombre == "estado":
        return estado()
    if nombre == "armar":
        return armar(args.get("versiones"), args.get("vertical"), args.get("render"))
    if nombre == "continuar":
        return continuar()
    if nombre == "cancelar":
        return cancelar()
    if nombre == "agregar_material":
        return material(args.get("carpetas"))
    if nombre == "esperar":
        return esperar(args.get("segundos") or 120)
    if nombre == "registro":
        return {"lineas": _ultimas_lineas(max(1, min(1000, int(args.get("lineas") or 80))))}
    if nombre == "videos":
        return videos()
    raise KeyError(nombre)


def _mcp(msg):
    """Un mensaje JSON-RPC de MCP -> respuesta (o None si es una notificación)."""
    metodo, ident = msg.get("method"), msg.get("id")
    if ident is None:
        return None                                    # notificaciones (initialized, cancelled...): nada que decir

    def ok(res):
        return {"jsonrpc": "2.0", "id": ident, "result": res}
    if metodo == "initialize":
        return ok({"protocolVersion": (msg.get("params") or {}).get("protocolVersion") or VERSION_MCP,
                   "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "trailer-automatico", "version": _version()},
                   "instructions": "Controla Tráiler automático (arma tráilers de eventos en DaVinci Resolve). Mira "
                                   "«estado» antes de «armar»; «registro» dice qué hace y cuánto tarda cada paso."})
    if metodo == "ping":
        return ok({})
    if metodo == "tools/list":
        return ok({"tools": HERRAMIENTAS})
    if metodo == "tools/call":
        p = msg.get("params") or {}
        try:
            res = _llamar(p.get("name"), p.get("arguments"))
            return ok({"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=1)}],
                       "isError": isinstance(res, dict) and res.get("ok") is False})
        except KeyError:
            return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32602, "message": "herramienta desconocida"}}
        except Exception as ex:
            return ok({"content": [{"type": "text", "text": "Error: %s" % ex}], "isError": True})
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": "método no soportado: %s" % metodo}}


# ------------------------------------------------------------------------------------------------ servidor HTTP
class _Manejador(BaseHTTPRequestHandler):
    server_version = "TrailerAutomatico"
    protocol_version = "HTTP/1.1"      # (2-dic, «mejora su conexión») la conexión se reutiliza: sin abrir una por llamada

    def log_message(self, *_a):                         # sin ruido en la consola
        pass

    def _responder(self, codigo, cuerpo=None, tipo="application/json"):
        datos = b"" if cuerpo is None else json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if datos:
            self.wfile.write(datos)

    def _permitido(self):
        origen = self.headers.get("Origin")
        if origen and not origen.startswith(("http://127.0.0.1", "http://localhost")):
            self._responder(403, {"error": "desde una página web, no"})
            return False
        dada = (self.headers.get("Authorization") or "").replace("Bearer ", "", 1).strip() or \
            (self.headers.get("X-Clave") or "").strip()
        if not dada or not secrets.compare_digest(dada, _SERVIDOR.get("clave") or ""):
            self._responder(401, {"error": "falta la clave (Ajustes > API)"})
            return False
        return True

    def _json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        return json.loads(self.rfile.read(min(n, 1 << 20)).decode("utf-8") or "{}")

    def do_GET(self):
        if not self._permitido():
            return
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/api/estado":
                return self._responder(200, estado())
            if u.path == "/api/esperar":
                return self._responder(200, esperar(float((q.get("segundos") or ["120"])[0])))
            if u.path == "/api/registro":
                return self._responder(200, {"lineas": _ultimas_lineas(int((q.get("lineas") or ["80"])[0]))})
            if u.path == "/api/videos":
                return self._responder(200, videos())
            if u.path == "/mcp":
                return self._responder(405, {"error": "este servidor MCP no abre un flujo SSE: usa POST"})
            return self._responder(404, {"error": "no existe", "rutas": ["/api/estado", "/api/armar", "/api/continuar",
                                                                          "/api/cancelar", "/api/material",
                                                                          "/api/registro", "/api/videos", "/mcp"]})
        except Exception as ex:
            return self._responder(500, {"error": str(ex)})

    def do_POST(self):
        if not self._permitido():
            return
        u = urlparse(self.path)
        try:
            cuerpo = self._json()
        except ValueError:
            return self._responder(400, {"error": "JSON no válido"})
        try:
            if u.path == "/mcp":
                if isinstance(cuerpo, list):
                    res = [r for r in (_mcp(m) for m in cuerpo) if r is not None]
                    return self._responder(200, res) if res else self._responder(202)
                res = _mcp(cuerpo)
                return self._responder(200, res) if res is not None else self._responder(202)
            if u.path == "/api/armar":
                return self._responder(200, armar(cuerpo.get("versiones"), cuerpo.get("vertical"), cuerpo.get("render")))
            if u.path == "/api/continuar":
                return self._responder(200, continuar())
            if u.path == "/api/cancelar":
                return self._responder(200, cancelar())
            if u.path == "/api/material":
                return self._responder(200, material(cuerpo.get("carpetas")))
            return self._responder(404, {"error": "no existe"})
        except Exception as ex:
            return self._responder(500, {"error": str(ex)})

    def do_DELETE(self):                                  # fin de sesión MCP: no hay nada que cerrar
        if self._permitido():
            self._responder(200, {})


# ------------------------------------------------------------------------------------------- encender y apagar
class _Servidor(ThreadingHTTPServer):
    """(2-dic, VISTO en una prueba: con el programa instalado ya escuchando en 8765, otro servidor se abrió en el MISMO
    puerto —Windows lo deja con SO_REUSEADDR— y las llamadas se repartían entre los dos: unas «sin clave») el puerto es
    EXCLUSIVO: si está ocupado, encender() prueba el siguiente."""
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        import socket
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def encendida():
    return _SERVIDOR.get("http") is not None


def encender(ventana):
    """Enciende la API (desde el hilo de la ventana). Devuelve la dirección o lanza el motivo."""
    if encendida():
        return direccion()
    from PySide6.QtCore import QObject, Signal

    class Puente(QObject):
        pedir = Signal(object)

        def __init__(self):
            super().__init__()
            self.pedir.connect(self._hacer)

        def _hacer(self, caja):
            try:
                caja["res"] = caja["fn"]()
            except Exception as ex:
                caja["err"] = ex
            finally:
                caja["listo"].set()
    import motor
    est = motor.leer_estado()
    base = int(est.get("api_puerto") or PUERTO)
    http, ultimo = None, None
    for p in range(base, base + 10):                    # si el puerto está ocupado, el siguiente
        try:
            http = _Servidor(("127.0.0.1", p), _Manejador)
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
    _SERVIDOR.update(http=None, hilo=None, reloj=None)
    if http is not None:
        threading.Thread(target=lambda: (http.shutdown(), http.server_close()), daemon=True).start()

"""mcp_puente.py - (2-dic) MCP por la entrada y salida estándar (stdio) para los clientes que lanzan el servidor ellos
mismos (Claude Code, Claude Desktop, otras IAs): `TrailerAutomatico.exe --mcp`.

La persona: «mejora su conexión y rapidez». Con la API por HTTP sola, si el programa estaba cerrado Claude Code lo veía
«caído» y había que abrirlo a mano. El puente:
  - contesta YA, sin el programa, lo que no lo necesita (initialize, tools/list, ping): conecta al instante;
  - pasa cada llamada a la API del programa (api.json: dirección y clave) por UNA conexión HTTP que se reutiliza;
  - si el programa está cerrado y la API encendida en Ajustes, lo ABRE y espera a que conteste (hasta 60 s);
  - si la API está apagada, lo dice («enciéndela en Ajustes > API · MCP»), nunca la enciende por su cuenta.
Nada más que JSON-RPC sale por la salida estándar (una línea por mensaje)."""
import http.client
import json
import os
import subprocess
import sys
import time

import rutas

ABRIR_ESPERA_S = 60.0


def _std():
    """(entrada, salida) binarias. En el .exe sin consola sys.stdin puede faltar: se toman los de Windows."""
    if sys.stdin is not None and sys.stdout is not None and hasattr(sys.stdin, "buffer"):
        return sys.stdin.buffer, sys.stdout.buffer
    import ctypes
    import io
    import msvcrt
    k = ctypes.windll.kernel32
    k.GetStdHandle.restype = ctypes.c_void_p
    hin, hout = k.GetStdHandle(-10), k.GetStdHandle(-11)
    fin = io.BufferedReader(io.FileIO(msvcrt.open_osfhandle(hin, os.O_RDONLY | os.O_BINARY), "rb"))
    fout = io.FileIO(msvcrt.open_osfhandle(hout, os.O_WRONLY | os.O_BINARY), "wb")
    return fin, fout


def _config():
    try:
        with open(os.path.join(rutas.DATOS, "api.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _api_encendida():
    try:
        import motor
        return bool(motor.leer_estado().get("api_activa"))
    except Exception:
        return False


class _Conexion:
    """Una conexión HTTP con el programa que se reutiliza (HTTP/1.1): cada llamada ya no abre un socket nuevo."""

    def __init__(self):
        self.c = None
        self.de = None

    def enviar(self, msg):
        cfg = _config()
        url = (cfg.get("url") or "http://127.0.0.1:8765").replace("http://", "")
        host, _, puerto = url.partition(":")
        if self.c is None or self.de != (host, puerto):
            self.cerrar()
            self.c, self.de = http.client.HTTPConnection(host, int(puerto or 8765), timeout=600), (host, puerto)
        cuerpo = json.dumps(msg).encode("utf-8")
        cab = {"Content-Type": "application/json", "Accept": "application/json",
               "Authorization": "Bearer %s" % (cfg.get("clave") or "")}
        try:
            self.c.request("POST", "/mcp", cuerpo, cab)
            r = self.c.getresponse()
        except (OSError, http.client.HTTPException):
            self.cerrar()                                 # la de antes se cayó (programa cerrado): una nueva
            self.c = http.client.HTTPConnection(host, int(puerto or 8765), timeout=600)
            self.c.request("POST", "/mcp", cuerpo, cab)
            r = self.c.getresponse()
        datos = r.read()
        if r.status == 401:
            raise PermissionError("la clave no coincide: apaga y enciende Ajustes > API · MCP")
        if r.status == 202 or not datos:
            return None
        return json.loads(datos.decode("utf-8"))

    def cerrar(self):
        if self.c is not None:
            try:
                self.c.close()
            except Exception:
                pass
        self.c = None


def _abrir_programa():
    """Abre Tráiler automático (sin heredar esta entrada/salida) y espera a que su API conteste."""
    if rutas.CONGELADO:
        cmd = [sys.executable]
    else:
        cmd = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "trailer_xv.py")]
    banderas = 0x00000008 | 0x00000200 if os.name == "nt" else 0     # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(cmd, close_fds=True, creationflags=banderas, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=os.name != "nt")      # (4-dic) Mac: que no se cierre con el puente
    t0 = time.time()
    while time.time() - t0 < ABRIR_ESPERA_S:
        time.sleep(1.0)
        try:
            c = _Conexion()
            c.enviar({"jsonrpc": "2.0", "id": 0, "method": "ping"})
            c.cerrar()
            return True
        except Exception:
            continue
    return False


def _local(msg):
    """Lo que se contesta sin el programa: el saludo, la lista de herramientas y el ping."""
    import api_local
    m, i = msg.get("method"), msg.get("id")
    if i is None:
        return "nada"                                     # notificaciones: no se contestan
    if m == "initialize":
        return {"jsonrpc": "2.0", "id": i, "result": {
            "protocolVersion": (msg.get("params") or {}).get("protocolVersion") or api_local.VERSION_MCP,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "trailer-automatico", "version": api_local._version()},
            "instructions": "Controla Tráiler automático (arma tráilers de eventos en DaVinci Resolve). Mira «estado» "
                            "antes de «armar»; «esperar» avisa cuando el trabajo termina o falla; «registro» dice qué "
                            "hace y cuánto tarda cada paso. Si el programa está cerrado, se abre solo."}}
    if m == "ping":
        return {"jsonrpc": "2.0", "id": i, "result": {}}
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": i, "result": {"tools": api_local.HERRAMIENTAS}}
    if m != "tools/call":
        # (20-dic, auditoría del registro: al abrir una sesión de Claude Code el programa se abría solo y se cerraba a
        # los 11 s) los clientes preguntan al conectar por lo que este servidor no tiene (resources/list, prompts/list,
        # resources/templates/list…); eso pasaba al programa y, cerrado, lo ABRÍA. Lo único que justifica abrirlo es
        # llamar a una herramienta: lo demás se contesta aquí con lo mismo que diría el programa (api_local._mcp)
        return {"jsonrpc": "2.0", "id": i, "error": {"code": -32601, "message": "método no soportado: %s" % m}}
    return None


def _error(i, texto):
    return {"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": texto}], "isError": True}}


def principal():
    entrada, salida = _std()
    con = _Conexion()

    def escribir(obj):
        salida.write(json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n")
        salida.flush()
    for linea in entrada:
        linea = linea.strip()
        if not linea:
            continue
        try:
            msg = json.loads(linea.decode("utf-8"))
        except ValueError:
            escribir({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON no válido"}})
            continue
        lote = msg if isinstance(msg, list) else [msg]
        for m in lote:
            r = _local(m)
            if r == "nada":
                continue
            if r is not None:
                escribir(r)
                continue
            try:
                try:
                    res = con.enviar(m)
                except (OSError, http.client.HTTPException):
                    if not _api_encendida():
                        escribir(_error(m.get("id"), "Tráiler automático está cerrado o su API apagada: ábrelo y "
                                                      "enciende Ajustes > API · MCP."))
                        continue
                    if not _abrir_programa():
                        escribir(_error(m.get("id"), "Abrí Tráiler automático pero su API no contestó en %d s."
                                        % ABRIR_ESPERA_S))
                        continue
                    res = con.enviar(m)
                if res is not None:
                    escribir(res)
            except Exception as ex:
                escribir(_error(m.get("id"), "Error: %s" % ex))
    con.cerrar()
    return 0

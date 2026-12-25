"""mcp_puente.py - (2-dic) MCP por la entrada y salida estándar (stdio) para los clientes que lanzan el servidor ellos
mismos (Claude Code, Claude Desktop, otras IAs): `TrailerAutomatico.exe --mcp`.

La persona: «mejora su conexión y rapidez». Con la API por HTTP sola, si el programa estaba cerrado Claude Code lo veía
«caído» y había que abrirlo a mano. El puente:
  - contesta YA, sin el programa, lo que no lo necesita (initialize, tools/list, ping, lo que no existe y una llamada
    mal pedida): conecta al instante y dice LO MISMO que el programa (api_local.mcp_local / previo_mcp);
  - pasa cada llamada a la API del programa (api.json: puerto y clave) por UNA conexión HTTP que se reutiliza;
  - si el programa está cerrado y la API encendida en Ajustes, lo ABRE y espera a que conteste (hasta 60 s);
  - si la API está apagada, dice cuál es el caso y qué hacer; nunca la enciende por su cuenta.
(20-dic, auditoría: «respuestas más rápidas… que esperar no deje colgado al cliente») Las órdenes van de una en una y
en su orden por un hilo; «esperar» va aparte y en trozos de 10 s, con avisos de avance (notifications/progress) y se
puede cancelar (notifications/cancelled): mientras espera, el puente sigue contestando «estado» o «cancelar». Cada
llamada tiene su tope (antes 600 s para todo) y una orden que no contestó a tiempo NUNCA se reenvía sola.
Nada más que JSON-RPC sale por la salida estándar (una línea por mensaje)."""
import json
import os
import subprocess
import sys
import threading
import time

import rutas

# http.client se carga al llamar a la primera herramienta (70 ms menos para contestar el saludo y la lista)
ABRIR_ESPERA_S = 60.0
ARRANCANDO_S = 20.0     # el programa ya abierto (su candado) y la API encendida en Ajustes, pero aún sin contestar
# El programa está en ESTA computadora: si no abre el puerto en 1,5 s, no está (Windows tarda ~2 s en decir que nadie
# escucha en un puerto de la propia máquina, y antes se probaba dos veces: 4 s para saber que la API estaba apagada)
CONECTAR_S = 1.5
ESPERA_S = 40.0         # una orden: la ventana contesta en 30 s como mucho (api_local._en_ventana: 15 + 15)
TROZO_S = 10            # «esperar» va en trozos: entre uno y otro se avisa del avance y se mira si la cancelaron


class Tardo(Exception):
    """El programa recibió la petición y no contestó a tiempo. No se reenvía: la orden pudo llegar."""


class Rechazo(Exception):
    """El programa contestó que no (clave que no coincide, error suyo): el texto dice qué hacer."""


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


_CFG = {"llave": None, "d": {}}


def _config(de_nuevo=False):
    """api.json (puerto y clave), leído una vez por cada vez que cambia (antes, en cada llamada)."""
    ruta = os.path.join(rutas.DATOS, "api.json")
    try:
        s = os.stat(ruta)
    except OSError:
        _CFG.update(llave=None, d={})
        return {}
    llave = (s.st_mtime_ns, s.st_size)
    if de_nuevo or llave != _CFG["llave"]:
        try:
            with open(ruta, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return {}                                     # a medio escribir: la próxima vez
        _CFG.update(llave=llave, d=d if isinstance(d, dict) else {})
    return _CFG["d"]


def _puerto(cfg):
    """El puerto de api.json. El anfitrión es SIEMPRE 127.0.0.1: la clave no sale de esta computadora, diga lo que
    diga el archivo."""
    try:
        return int(str(cfg.get("url") or "").rsplit(":", 1)[1].strip("/"))
    except (IndexError, ValueError):
        return 8765


def _api_encendida():
    """Si la API está encendida en Ajustes (el estado guardado del programa; sin cargar el motor)."""
    try:
        with open(rutas.ESTADO, encoding="utf-8") as f:
            return bool(json.load(f).get("api_activa"))
    except Exception:
        return False


def _programa_abierto():
    """True si la ventana del programa está abierta: su candado (DATOS/programa.lock, de QLockFile) lleva en la primera
    línea el proceso que lo tiene, y ese proceso vive."""
    try:
        with open(os.path.join(rutas.DATOS, "programa.lock"), encoding="utf-8", errors="replace") as f:
            return bool(rutas._pid_vivo(f.readline().strip()))
    except Exception:
        return False


class _Conexion:
    """Una conexión HTTP con el programa que se reutiliza (HTTP/1.1): cada llamada ya no abre un socket nuevo."""

    def __init__(self):
        self.c = None
        self.de = None

    def enviar(self, msg, espera=ESPERA_S):
        """La respuesta del programa (o None si no hay nada que decir). Lanza OSError/HTTPException si el programa no
        está, Tardo si no contestó en «espera» segundos y Rechazo si dijo que no."""
        import http.client
        cfg = _config()
        if not cfg.get("clave"):                          # sin api.json la API no se ha encendido: como «no está»
            raise ConnectionError("no hay api.json")
        puerto = _puerto(cfg)
        cuerpo = json.dumps(msg).encode("utf-8")
        cab = {"Content-Type": "application/json", "Accept": "application/json",
               "Authorization": "Bearer %s" % cfg["clave"]}
        for intento in (1, 2):
            nueva = self.c is None or self.c.sock is None or self.de != puerto
            if nueva:
                self.cerrar()
                c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=CONECTAR_S)
                c.connect()                               # (OSError: el programa no está)
                self.c, self.de = c, puerto
            try:
                self.c.sock.settimeout(espera)
                self.c.request("POST", "/mcp", cuerpo, cab)
                r = self.c.getresponse()
                datos = r.read()
                break
            except TimeoutError:
                # (20-dic) antes se REENVIABA tras cualquier fallo, también al pasarse de tiempo: una orden lenta
                # («armar» con la ventana ocupada) llegaba dos veces
                self.cerrar()
                raise Tardo(espera)
            except (OSError, http.client.HTTPException):
                self.cerrar()
                if nueva or intento == 2:
                    raise
                # la conexión de antes ya no valía (el programa se cerró o se abrió de nuevo): UNA nueva
        if r.status == 401:
            _config(de_nuevo=True)
            raise Rechazo("La clave no coincide con la del programa abierto: apaga y enciende Ajustes > API · MCP "
                          "(vuelve a escribir api.json) y repite la llamada.")
        if r.status == 202 or not datos:
            return None
        try:
            res = json.loads(datos.decode("utf-8"))
        except ValueError:
            res = None
        if r.status != 200 or not isinstance(res, (dict, list)):
            raise Rechazo("El programa contestó %d: %s" % (r.status, (res or {}).get("error") if isinstance(res, dict)
                                                         else datos[:200].decode("utf-8", "replace")))
        return res

    def cerrar(self):
        if self.c is not None:
            try:
                self.c.close()
            except Exception:
                pass
        self.c = None


def _contesta(espera_s, cada=0.5):
    """Espera hasta «espera_s» a que la API del programa conteste un ping."""
    t0 = time.time()
    while time.time() - t0 < espera_s:
        c = _Conexion()
        try:
            c.enviar({"jsonrpc": "2.0", "id": 0, "method": "ping"}, 5.0)
            return True
        except Rechazo:
            return True                                   # contesta (aunque sea que no): ya está
        except Exception:
            time.sleep(cada)
        finally:
            c.cerrar()
    return False


_ABRIENDO = threading.Lock()


def _abrir_programa():
    """Abre Tráiler automático (sin heredar esta entrada/salida) y espera a que su API conteste."""
    with _ABRIENDO:                                       # dos llamadas a la vez: se abre UNA vez
        if _contesta(0.6, 0.2):
            return True
        if rutas.CONGELADO:
            cmd = [sys.executable]
        else:
            cmd = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "trailer_xv.py")]
        banderas = 0x00000008 | 0x00000200 if os.name == "nt" else 0     # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen(cmd, close_fds=True, creationflags=banderas, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=os.name != "nt")      # (4-dic) Mac: que no se cierre con el puente
        return _contesta(ABRIR_ESPERA_S, 1.0)


def _calentar():
    """Carga http.client aparte, después del saludo: la primera herramienta no lo paga (25-40 ms) ni el saludo
    tampoco."""
    try:
        __import__("http.client")
    except Exception:
        pass


def _local(msg):
    """Lo que se contesta sin el programa: el saludo, la lista de herramientas, el ping y el «no existe» de todo lo
    demás (resources/list, prompts/list…). «nada» = no se contesta (notificaciones); None = es una llamada a una
    herramienta: lo ÚNICO que pasa al programa y que, cerrado, lo abre (20-dic, auditoría del registro: al abrir una
    sesión de Claude Code el programa se abría solo y se cerraba a los 11 s). Lo dice api_local.mcp_local, el mismo que
    contesta en el programa: los dos dicen exactamente lo mismo."""
    import api_local
    r = api_local.mcp_local(msg)
    if r is None:
        return "nada"
    return None if r == api_local.LLAMADA else r


def _error(i, texto):
    return {"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": texto}], "isError": True}}


def _por_que_no():
    """Por qué la API no contesta, con lo que hay que hacer; None = ya contesta, o está cerrado con la API encendida
    (entonces se abre solo)."""
    abierto, encendida = _programa_abierto(), _api_encendida()
    if abierto and not encendida:
        return "Tráiler automático está abierto pero su API está apagada: enciéndela en Ajustes > API · MCP (queda " \
               "encendida para las próximas veces)."
    if abierto:
        if _contesta(ARRANCANDO_S):                       # recién abierto: su API tarda unos segundos en encender
            return None
        return "Tráiler automático está abierto pero su API no contesta en el puerto %d: apaga y enciende Ajustes > " \
               "API · MCP." % _puerto(_config(de_nuevo=True))
    if not encendida:
        return "Tráiler automático está cerrado y su API apagada: ábrelo y enciende Ajustes > API · MCP; desde " \
               "entonces se abre solo cuando haga falta."
    return None


def _pedir(con, m, espera=ESPERA_S):
    """La llamada, al programa (abriéndolo si hace falta). Devuelve su respuesta o un resultado de error que dice qué
    pasa y qué hacer; nunca lanza."""
    i = m.get("id") if isinstance(m, dict) else None
    try:
        import http.client
        try:
            return con.enviar(m, espera)
        except (OSError, http.client.HTTPException):
            _config(de_nuevo=True)
            motivo = _por_que_no()
            if motivo:
                return _error(i, motivo)
            if not _abrir_programa():
                return _error(i, "Abrí Tráiler automático pero su API no contestó en %d s: míralo en pantalla (puede "
                                 "estar pidiendo algo) y repite la llamada." % ABRIR_ESPERA_S)
            return con.enviar(m, espera)
    except Tardo:
        return _error(i, "Tráiler automático no contestó en %d s (la ventana está ocupada o tiene un aviso abierto). "
                         "La orden pudo llegar: mira «estado» antes de repetirla." % espera)
    except Rechazo as ex:
        return _error(i, str(ex))
    except Exception as ex:
        return _error(i, "No se pudo hablar con Tráiler automático: %s" % ex)


def _dato(res):
    """El JSON que trae el resultado de una herramienta (o None si es un error o no es JSON)."""
    try:
        r = res["result"]
        return None if r.get("isError") else json.loads(r["content"][0]["text"])
    except Exception:
        return None


def _resumen(d):
    """«Renderizar · 43 % · faltan 6 min» para el aviso de avance."""
    partes = [d.get("paso") or "Trabajando"]
    if d.get("progreso") is not None:
        partes.append("%d %%" % round(float(d["progreso"]) * 100))
    if d.get("falta_min") is not None:
        partes.append("faltan %d min" % d["falta_min"] if d["falta_min"] >= 1 else "falta menos de 1 min")
    return " · ".join(partes)


def _esperar(con, m, escribir, cancelada):
    """«esperar» en trozos de TROZO_S: el cliente recibe avisos de avance (si dio un progressToken) y, si cancela, se
    deja de esperar al acabar el trozo, sin contestar. Devuelve la respuesta final (None si se canceló)."""
    import api_local
    p = m.get("params") or {}
    args = p.get("arguments") if isinstance(p.get("arguments"), dict) else {}
    meta = p.get("_meta") if isinstance(p.get("_meta"), dict) else {}
    ficha = meta.get("progressToken")
    try:
        total = max(1.0, min(float(args.get("segundos") or api_local.ESPERAR_S), api_local.ESPERAR_MAX_S))
    except (TypeError, ValueError):
        return _pedir(con, m)                             # el programa dice qué está mal
    t0 = time.time()
    while True:
        trozo = max(1, int(round(min(TROZO_S, total - (time.time() - t0)))))
        res = _pedir(con, dict(m, params=dict(p, arguments=dict(args, segundos=trozo))), trozo + ESPERA_S)
        d = _dato(res)
        if cancelada.is_set():
            return None
        pasado = time.time() - t0
        if not isinstance(d, dict) or d.get("motivo") != "tiempo" or pasado >= total - 0.5:
            break                                         # terminó, falló, pide algo, no se pudo o se acabó el tiempo
        if ficha is not None:
            escribir({"jsonrpc": "2.0", "method": "notifications/progress",
                      "params": {"progressToken": ficha, "progress": round(pasado, 1), "total": total,
                                 "message": _resumen(d)}})
    if isinstance(d, dict):
        d["espero_s"] = round(time.time() - t0, 1)        # lo esperado de verdad, no el último trozo
        res["result"]["content"][0]["text"] = json.dumps(d, ensure_ascii=False)
    return res


def principal():
    import queue
    entrada, salida = _std()
    al_escribir = threading.Lock()
    cola = queue.Queue()            # las órdenes: de una en una y en el orden en que llegaron
    canceladas = set()              # las que el cliente canceló antes de empezarlas
    esperas = {}                    # id de cada «esperar» en curso -> su aviso de cancelación
    hilos = []

    def escribir(obj):
        with al_escribir:
            salida.write(json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n")
            salida.flush()

    def obrero():
        con = _Conexion()
        while True:
            m = cola.get()
            if m is None:
                break
            if m.get("id") in canceladas:
                canceladas.discard(m.get("id"))
                continue
            try:
                r = _pedir(con, m)
                if r is not None:
                    escribir(r)
            except Exception:
                pass                                      # (la salida se cerró: el cliente ya no está)
        con.cerrar()

    def esperar_aparte(m, cancelada):
        con = _Conexion()
        try:
            r = _esperar(con, m, escribir, cancelada)
            if r is not None and not cancelada.is_set():
                escribir(r)
        except Exception:
            pass
        finally:
            esperas.pop(m.get("id"), None)
            con.cerrar()

    def lanzar(fn, *a):
        hilos[:] = [x for x in hilos if x.is_alive()]
        h = threading.Thread(target=fn, args=a, daemon=True)
        h.start()
        hilos.append(h)
        return h
    el_obrero = None
    frio = True
    for linea in entrada:
        linea = linea.strip()
        if not linea:
            continue
        try:
            msg = json.loads(linea.decode("utf-8"))
        except ValueError:
            escribir({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON no válido"}})
            continue
        for m in (msg if isinstance(msg, list) else [msg]):
            r = _local(m)
            if r == "nada":
                if isinstance(m, dict) and m.get("method") == "notifications/cancelled":
                    i = (m.get("params") or {}).get("requestId") if isinstance(m.get("params"), dict) else None
                    if isinstance(i, (str, int)) and i in esperas:
                        esperas[i].set()                  # deja de esperar al terminar su trozo, sin contestar
                    elif isinstance(i, (str, int)):
                        if len(canceladas) > 500:         # (de llamadas que ya habían terminado: no se guardan)
                            canceladas.clear()
                        canceladas.add(i)
                continue
            if r is None:                                 # tools/call
                import api_local
                r = api_local.previo_mcp(m)               # mal pedida: se dice ya, sin abrir el programa
            if r is not None:
                escribir(r)
                continue
            if (m.get("params") or {}).get("name") == "esperar":
                esperas[m.get("id")] = threading.Event()   # (aquí, no en su hilo: una cancelación puede llegar ya)
                lanzar(esperar_aparte, m, esperas[m.get("id")])
                continue
            if el_obrero is None:
                el_obrero = lanzar(obrero)
            cola.put(m)
        if frio:                                          # con el saludo ya contestado: lo de la primera llamada
            frio = False
            lanzar(_calentar)
    # el cliente cerró la entrada: lo ya pedido se contesta (como cuando iba todo en fila) y se sale
    cola.put(None)
    for h in hilos:
        h.join()
    return 0

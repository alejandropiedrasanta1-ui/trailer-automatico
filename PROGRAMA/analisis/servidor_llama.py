# -*- coding: utf-8 -*-
"""
servidor_llama.py - (8-dic noche, mejora 6, la persona: «aplica el 6») La IA grande (Gemma 4 12B) en GGUF con llama.cpp,
hablando IGUAL que servidor_gemma.py (/api/version, /api/chat, /api/generate, /api/ps, /api/tags): vision_ia no cambia.

Por qué: con bitsandbytes (4 bits) cada palabra escrita cuesta 145-172 ms y no baja juntando preguntas; llama.cpp con el
mismo modelo en GGUF (QAT de 4 bits) escribe varias veces más rápido y atiende varias preguntas a la vez de verdad.

Este archivo es un puente liviano (solo la librería estándar): enciende `llama-server` cuando llega la primera pregunta
(carga el modelo en la tarjeta en ~10 s), le pasa cada pregunta por su API (/v1/chat/completions) y lo APAGA tras
REPOSO_S sin preguntas (la tarjeta queda libre). Con CIERRE_S sin preguntas y el motor apagado, este puente también se
cierra (vision_ia lo vuelve a abrir cuando haga falta). Si quien lo abrió (--padre) ya no existe, se cierra con su motor.

    python servidor_llama.py --puerto 11440 --motor <llama-server.exe> --modelo <modelo.gguf> --mmproj <mmproj.gguf>
                             [--padre PID]

TRAILER_LLAMA_PARALELO (4): preguntas a la vez · TRAILER_LLAMA_CTX (8192): casillas por pregunta ·
TRAILER_LLAMA_IMAGEN (280): casillas por imagen · TRAILER_GEMMA_REPOSO (90) · TRAILER_GEMMA_CIERRE (600).
"""
import argparse
import atexit
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import servidor_gemma as sg  # noqa: E402  (solo sus ayudas de texto: _pista, _json_de, _cajas_xy; no carga torch)

VERSION = "gemma-1-llama"                    # empieza por «gemma»: así lo reconoce vision_ia
NOMBRE = sg.NOMBRE
PARALELO = max(1, int(os.environ.get("TRAILER_LLAMA_PARALELO", "4") or 4))
CTX = max(2048, int(os.environ.get("TRAILER_LLAMA_CTX", "8192") or 8192))
IMAGEN = int(os.environ.get("TRAILER_LLAMA_IMAGEN", "280") or 280)
REPOSO_S = float(os.environ.get("TRAILER_GEMMA_REPOSO", "90"))
CIERRE_S = float(os.environ.get("TRAILER_GEMMA_CIERRE", "600"))
GRAMATICA = os.environ.get("TRAILER_LLAMA_GRAMATICA", "1").strip() != "0"   # obligar el JSON con la gramática
# (9-dic, MEDIDO en llama.log: la pregunta de un cuadro son 1088 casillas, 280 de la imagen y ~800 de un texto que es
# SIEMPRE el mismo; leerlas costaba 2-4 s por cuadro) Con el texto ANTES de la imagen, llama.cpp reconoce ese principio
# repetido en cada casilla (cache_prompt) y solo lee la imagen. 1 = texto primero; 0 = imagen primero (como siempre).
# (9-dic, MEDIDO con banco_ia.py, las mismas 84 preguntas una tras otra) La pregunta de un cuadro es SIEMPRE el mismo
# texto (~800 de sus 1081 casillas): con el texto ANTES de la imagen, llama.cpp lo recuerda en cada casilla de trabajo
# y relee 517 en vez de 1081 → 1,29 a 1,09-1,12 s por cuadro, sirve/no sirve igual que la referencia en 68-69 de 80
# (67 con la imagen delante). En la toma entera NO ayuda (97 → 100 s) y mueve respuestas: por eso lo pide cada
# pregunta («texto_primero» en el cuerpo, vision_ia._cuerpo_instante). "1" = siempre · "0" = nunca · vacío = quien pide.
TEXTO_PRIMERO = os.environ.get("TRAILER_LLAMA_TEXTO_PRIMERO", "").strip()
# (9-dic, MEDIDO) llama-server guarda en la memoria del equipo el estado de cada casilla al cambiar de pregunta («making
# room for prompt cache entry», 840 MB y ~0,2 s cada vez) por si la misma conversación vuelve: aquí nunca vuelve. Sin
# eso la toma entera baja de 97 a 84 s (20 tomas) con las MISMAS respuestas (19 de 20 idénticas en todo).
CACHE_RAM = os.environ.get("TRAILER_LLAMA_CACHE_RAM", "0").strip()
# --swa-full (para releer solo la imagen, 342 casillas): DESCARTADO, 5 veces más lento (5,51 s por cuadro).
LOTE = int(os.environ.get("TRAILER_LLAMA_LOTE", "0") or 0)          # -b de llama-server (0 = el suyo, 2048)
EXTRA = os.environ.get("TRAILER_LLAMA_EXTRA", "").split()            # más opciones de llama-server, para medir
ARRANQUE_S = 180.0                           # carga medida: ~10 s; con el disco frío, más

_h = {"proc": None, "ultimo": time.time(), "en_vuelo": 0, "args": None, "url": None, "log": None, "job": None}
_candado = threading.Lock()                  # encender / apagar el motor
_cuenta_lock = threading.Lock()
_cuenta = {"preguntas": 0, "errores": 0, "t_leer": 0.0, "t_escribir": 0.0, "pasos": 0, "casillas": 0, "cargas": 0,
           "t_carga": 0.0}


def _atar_al_puente(proc):
    """Windows: el motor muere si este puente muere (aunque lo maten a la fuerza): nunca queda un llama-server suelto
    con 10 GB de la tarjeta. Un «job» que mata a sus procesos al cerrarse; si Windows no deja, no pasa nada."""
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes

        class BASICA(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class IO(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in ("ReadOperationCount", "WriteOperationCount",
                                                       "OtherOperationCount", "ReadTransferCount",
                                                       "WriteTransferCount", "OtherTransferCount")]

        class EXTENDIDA(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASICA), ("IoInfo", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.OpenProcess.restype = wintypes.HANDLE
        if _h["job"] is None:
            job = k.CreateJobObjectW(None, None)
            if not job:
                return
            info = EXTENDIDA()
            info.BasicLimitInformation.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            k.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
            _h["job"] = job
        h = k.OpenProcess(0x0101, False, int(proc.pid))             # PROCESS_TERMINATE | PROCESS_SET_QUOTA
        if h:
            k.AssignProcessToJobObject(wintypes.HANDLE(_h["job"]), wintypes.HANDLE(h))
            k.CloseHandle(wintypes.HANDLE(h))
    except Exception:
        pass


def _pedir(camino, cuerpo=None, plazo=600.0):
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    req = urllib.request.Request(_h["url"] + camino, data=datos, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=plazo) as r:
        return json.loads(r.read().decode("utf-8", "replace") or "{}")


def _vivo():
    p = _h["proc"]
    return p is not None and p.poll() is None


def _listo():
    try:
        return _vivo() and _pedir("/health", plazo=2.0).get("status") == "ok"
    except Exception:
        return False


SIN_MOTOR = 86          # (9-dic) código de salida del puente cuando llama-server no logra cargar el modelo


class MotorNoCarga(RuntimeError):
    """llama-server se cerró al arrancar o no contestó: el puente se despide con SIN_MOTOR y el programa sigue con la
    IA de 4 bits (vision_ia._gguf_fallo) en vez de dejar cada pregunta sin respuesta."""


def _cola_del_motor(cuantas=3):
    """Las últimas líneas con error de llama.log (por qué no cargó), en una sola línea corta."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(_h["args"].modelo)), "llama.log"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 6000))
            ls = [x.strip() for x in f.read().decode("utf-8", "replace").splitlines() if x.strip()]
        malas = [x for x in ls if any(p in x.lower() for p in ("error", "fail", "unable", "out of memory", "cannot"))]
        return " / ".join(x[:140] for x in (malas or ls)[-cuantas:])
    except Exception:
        return ""


def _cargar():
    """Enciende el motor (carga el modelo en la tarjeta) si no lo está. Con _candado tomado."""
    if _listo():
        return
    _soltar()
    a = _h["args"]
    t0 = time.time()
    orden = [a.motor, "-m", a.modelo, "-ngl", "999", "-c", str(CTX * PARALELO), "-np", str(PARALELO),
             "--host", "127.0.0.1", "--port", str(a.puerto + 20), "--reasoning-budget", "0"]
    if LOTE > 0:
        orden += ["-b", str(LOTE)]
    if CACHE_RAM:
        orden += ["--cache-ram", CACHE_RAM]
    orden += EXTRA
    if a.mmproj:
        orden += ["--mmproj", a.mmproj, "--image-min-tokens", str(IMAGEN), "--image-max-tokens", str(IMAGEN)]
    _h["proc"] = subprocess.Popen(orden, stdout=_h["log"], stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                  cwd=os.path.dirname(a.motor),
                                  creationflags=0x08000000 if os.name == "nt" else 0)      # sin ventana negra
    _atar_al_puente(_h["proc"])
    while time.time() - t0 < ARRANQUE_S:
        if not _vivo():
            raise MotorNoCarga("llama-server se cerró al arrancar (código %s): %s" % (
                _h["proc"].poll(), _cola_del_motor() or "mira llama.log"))
        if _listo():
            with _cuenta_lock:
                _cuenta["cargas"] += 1
                _cuenta["t_carga"] += time.time() - t0
            print("Llama: modelo cargado en %.0f s (%d preguntas a la vez, %d casillas cada una, %d por imagen)." % (
                time.time() - t0, PARALELO, CTX, IMAGEN), file=sys.stderr, flush=True)
            return
        time.sleep(0.5)
    _soltar()
    raise MotorNoCarga("llama-server no contestó en %.0f s" % ARRANQUE_S)


def _soltar():
    """Apaga el motor: la tarjeta queda libre. Con _candado tomado (o al salir)."""
    p, _h["proc"] = _h["proc"], None
    if p is None:
        return
    try:
        p.terminate()
        p.wait(timeout=10)
    except Exception:
        try:
            p.kill()
        except Exception:
            pass


def _formato(formato):
    """La respuesta obligada a ser JSON (gramática de llama.cpp): con el esquema si viene, o un objeto cualquiera."""
    if not GRAMATICA:
        return None
    if isinstance(formato, dict):
        return {"type": "json_schema", "json_schema": {"name": "respuesta", "schema": formato}}
    return {"type": "json_object"} if formato else None


def _preguntar(mensajes, opciones, formato):
    cuerpo = {"messages": mensajes, "max_tokens": int(opciones.get("num_predict") or 200),
              "temperature": float(opciones.get("temperature") or 0), "cache_prompt": True, "stream": False}
    if opciones.get("seed") is not None:
        cuerpo["seed"] = int(opciones["seed"])
    rf = _formato(formato)
    with _candado:
        _cargar()
        _h["en_vuelo"] += 1
    try:
        try:
            r = _pedir("/v1/chat/completions", dict(cuerpo, response_format=rf) if rf else cuerpo)
        except urllib.error.HTTPError as ex:
            if not rf or ex.code not in (400, 422, 500):
                raise
            r = _pedir("/v1/chat/completions", cuerpo)       # ese esquema no lo entiende la gramática: sin obligar
        t = r.get("timings") or {}
        with _cuenta_lock:
            _cuenta["preguntas"] += 1
            _cuenta["t_leer"] += float(t.get("prompt_ms") or 0.0) / 1000.0
            _cuenta["t_escribir"] += float(t.get("predicted_ms") or 0.0) / 1000.0
            _cuenta["pasos"] += int(t.get("predicted_n") or 0)
            _cuenta["casillas"] += int(t.get("prompt_n") or 0)
        return ((r.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    except Exception:
        with _cuenta_lock:
            _cuenta["errores"] += 1
        raise
    finally:
        with _candado:
            _h["en_vuelo"] -= 1
            _h["ultimo"] = time.time()


def _chat(cuerpo):
    mensajes, todos = [], cuerpo.get("messages") or []
    for n, msg in enumerate(todos):
        contenido = [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}
                     for b64 in msg.get("images") or []]
        texto = msg.get("content") or ""
        if n == len(todos) - 1:
            texto += sg._pista(cuerpo.get("format"))
        if contenido and (TEXTO_PRIMERO == "1" or (TEXTO_PRIMERO != "0" and cuerpo.get("texto_primero"))):
            contenido.insert(0, {"type": "text", "text": texto})
        else:
            contenido.append({"type": "text", "text": texto})
        mensajes.append({"role": "assistant" if msg.get("role") == "assistant" else
                         "system" if msg.get("role") == "system" else "user", "content": contenido})
    texto = _preguntar(mensajes, cuerpo.get("options") or {}, cuerpo.get("format"))
    if cuerpo.get("format"):
        texto = sg._cajas_xy(sg._json_de(texto))
    return {"model": NOMBRE, "message": {"role": "assistant", "content": texto}, "done": True}


def _generate(cuerpo):
    """Como en Ollama: sin pregunta, solo carga (o suelta con keep_alive 0); con pregunta, la contesta."""
    if not (cuerpo.get("prompt") or "").strip():
        with _candado:
            if cuerpo.get("keep_alive") == 0:
                if not _h["en_vuelo"]:
                    _soltar()
            else:
                _cargar()
                _h["ultimo"] = time.time()
        return {"model": NOMBRE, "response": "", "done": True}
    r = _chat({"messages": [{"role": "user", "content": cuerpo.get("prompt") or "", "images": cuerpo.get("images")}],
               "options": cuerpo.get("options"), "format": cuerpo.get("format")})
    return {"model": NOMBRE, "response": r["message"]["content"], "done": True}


def _tamano():
    a = _h["args"]
    try:
        return os.path.getsize(a.modelo) + (os.path.getsize(a.mmproj) if a.mmproj else 0)
    except OSError:
        return 1


class Pedido(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _responder(self, d, codigo=200):
        datos = json.dumps(d).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        if self.path == "/api/version":
            with _cuenta_lock:
                c = dict(_cuenta)
            self._responder(dict(c, version=VERSION, motor="llama.cpp", grande=True, chica=False, cargado=_vivo(),
                                 lote=PARALELO, solas=c["preguntas"], juntas=0, ctx=CTX, imagen=IMAGEN,
                                 texto_primero=TEXTO_PRIMERO,
                                 modelo=os.path.basename(_h["args"].modelo)))
        elif self.path == "/api/tags":
            self._responder({"models": [{"name": NOMBRE, "model": NOMBRE}]})
        elif self.path == "/api/ps":
            m = _tamano()
            self._responder({"models": [{"name": NOMBRE, "model": NOMBRE, "size": m, "size_vram": m}]
                             if _vivo() else []})
        else:
            self._responder({"error": "no existe"}, 404)

    def do_POST(self):
        try:
            cuerpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            if self.path == "/api/chat":
                self._responder(_chat(cuerpo))
            elif self.path == "/api/generate":
                self._responder(_generate(cuerpo))
            elif self.path == "/api/show":
                self._responder({"capabilities": ["completion", "vision"]})
            else:
                self._responder({"error": "no existe"}, 404)
        except Exception as ex:                       # la pregunta falla; el servidor sigue
            try:
                self._responder({"error": "%s: %s" % (type(ex).__name__, ex)}, 500)
            except OSError:
                pass
            if isinstance(ex, MotorNoCarga):          # (9-dic) sin motor no hay nada que atender: el puente se va
                print("Llama: SIN MOTOR: %s" % ex, file=sys.stderr, flush=True)     # y el programa pasa a la de 4 bits
                threading.Timer(0.3, _salir, args=(SIN_MOTOR,)).start()


def _salir(codigo=0):
    try:
        _soltar()
    finally:
        os._exit(codigo)


def _vigia(padre):
    while True:
        time.sleep(5.0)
        if padre and not sg._vive(padre):
            _salir()
        quieto = time.time() - _h["ultimo"]
        if _h["proc"] is not None and not _h["en_vuelo"] and quieto > REPOSO_S and _candado.acquire(blocking=False):
            try:
                if not _h["en_vuelo"]:
                    _soltar()
                    print("Llama: %.0f s sin preguntas: el modelo sale de la tarjeta." % quieto, file=sys.stderr,
                          flush=True)
            finally:
                _candado.release()
        elif CIERRE_S > 0 and _h["proc"] is None and not _h["en_vuelo"] and quieto > CIERRE_S:
            print("Llama: %d min sin preguntas y sin modelo cargado: el servidor se cierra (se abre solo cuando haga "
                  "falta)." % (CIERRE_S // 60), file=sys.stderr, flush=True)
            _salir()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=11440)
    ap.add_argument("--motor", required=True)
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--mmproj", default="")
    ap.add_argument("--padre", type=int, default=0)
    ap.add_argument("--libs", default="")            # (se acepta y no se usa: misma orden que servidor_gemma)
    a = ap.parse_args()
    for ruta in (a.motor, a.modelo) + ((a.mmproj,) if a.mmproj else ()):
        if not os.path.isfile(ruta):
            raise SystemExit("no está: %s" % ruta)
    _h["args"], _h["url"] = a, "http://127.0.0.1:%d" % (a.puerto + 20)
    try:                                             # lo que dice el motor (carga, errores), aparte: llama.log
        _h["log"] = open(os.path.join(os.path.dirname(os.path.abspath(a.modelo)), "llama.log"), "ab")
    except OSError:
        _h["log"] = subprocess.DEVNULL
    atexit.register(_soltar)
    threading.Thread(target=_vigia, args=(a.padre,), daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", a.puerto), Pedido).serve_forever()


if __name__ == "__main__":
    main()

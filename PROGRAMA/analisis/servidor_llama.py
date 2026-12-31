# -*- coding: utf-8 -*-
"""
servidor_llama.py - (8-dic noche, mejora 6, la persona: «aplica el 6») La IA grande (Gemma 4 12B) en GGUF con llama.cpp,
hablando IGUAL que servidor_gemma.py (/api/version, /api/chat, /api/generate, /api/ps, /api/tags): vision_ia no cambia.

Por qué: con bitsandbytes (4 bits) cada palabra escrita cuesta 145-172 ms y no baja juntando preguntas; llama.cpp con el
mismo modelo en GGUF (QAT de 4 bits) escribe varias veces más rápido y atiende varias preguntas a la vez de verdad.

Este archivo es un puente liviano (solo la librería estándar): enciende `llama-server` cuando llega la primera pregunta
(carga el modelo en la tarjeta en ~10 s), le pasa cada pregunta por su API (/v1/chat/completions) y lo APAGA tras
REPOSO_S sin preguntas (la tarjeta queda libre). Con CIERRE_S sin preguntas y el motor apagado, este puente también se
cierra (vision_ia lo vuelve a abrir cuando haga falta). Si quien lo abrió (--padre) ya no existe, se cierra con su motor,
salvo que otro programa lo esté usando (31-dic: lo dice con /api/adoptar) y siga abierto.

    python servidor_llama.py --puerto 11440 --motor <llama-server.exe> --modelo <modelo.gguf> --mmproj <mmproj.gguf>
                             [--padre PID]

TRAILER_LLAMA_PARALELO (4): preguntas a la vez · TRAILER_LLAMA_CTX (8192): casillas por pregunta ·
TRAILER_LLAMA_MEMORIA (q8_0): cómo guarda su memoria de trabajo · TRAILER_LLAMA_UB: casillas que lee de golpe ·
TRAILER_LLAMA_ACELERA (3): palabras que adelanta el acelerador (0 = sin él) ·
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
# (22-dic, mejora 2557; MEDIDO en el armado real del XV 19-dic: con DaVinci abierto la tarjeta se pasó de sus 16 GB,
# Windows sacaba trozos del modelo a la memoria normal en cada palabra y el juez iba a 30 s por pregunta en vez de 2)
# De los 9,4 GB del motor, 2,5 son la memoria de trabajo de las PARALELO preguntas, y 2,0 de esos no bajan reservando
# menos casillas (la ventana corta de Gemma: 1.536 por pregunta siempre; con CTX 2048, solo 0,36 GB menos). Guardada en
# 8 bits ocupa la mitad: 8,4 GB, y contesta lo mismo (64 cuadros del juez: la decisión cambia en 1; entre dos corridas
# IGUALES cambia en 2, por el orden en que se juntan). «f16» = como antes.
MEMORIA = os.environ.get("TRAILER_LLAMA_MEMORIA", "q8_0").strip() or "f16"
# Las casillas que lee de golpe (-ub; el suyo, 512): NUNCA menos que IMAGEN, una imagen se lee entera o se cae. Justo por
# encima, el motor vuelve más cerca de la imagen al repetir el texto de la pregunta: relee ~292 casillas por cuadro en
# vez de 517 (deja su marca -ub + 4 casillas antes del final). 0 = el suyo.
LEE = int(os.environ.get("TRAILER_LLAMA_UB", "") or (IMAGEN + 8 + 31) // 32 * 32)
# (22-dic, mejora 2559; la persona: «Sí, bájalo y pruébalo») EL ACELERADOR: un modelo chico hecho para la 12B (su
# «assistant» QAT de 242 MB, en <carpeta del modelo>/acelerador/mtp-*.gguf) adelanta ACELERA palabras y la grande las
# confirma de una pasada: lo que no confirma se tira y manda la suya. Usa la misma memoria de trabajo y vale con
# imágenes y con varias preguntas a la vez. MEDIDO: juez, 0,71 -> 0,55 s por cuadro
# (con 2 o 3 no gana); toma entera, 2,78 -> 2,55 s; contesta como entre dos corridas iguales sin él
ACELERA = int(os.environ.get("TRAILER_LLAMA_ACELERA", "") or 4)
# con menos sitio libre que esto, sin él: lo primero es que quepa la grande
ACELERA_LIBRE_GB = float(os.environ.get("TRAILER_LLAMA_ACELERA_LIBRE", "") or 9.7)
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
ARRANQUE_S = 180.0                           # carga medida: ~10 s; con el disco frío, más. Este rato, SIN dar señales de vida
# (24-dic, VISTO con el procesador al 100 %: tardó 110 s solo en arrancar, iba cargando el modelo y a los 180 se lo mataba;
# el puente se iba con «SIN MOTOR» y ninguna de 52 tomas se vio) mientras lea, trabaje o escriba en llama.log, se le espera
# hasta aquí. Menos que los 600 s que espera la pregunta más larga de vision_ia
ARRANQUE_TOPE_S = 480.0

_h = {"proc": None, "ultimo": time.time(), "en_vuelo": 0, "args": None, "url": None, "log": None, "job": None,
      "duenos": set(), "se_va": False}
_candado = threading.Lock()                  # encender / apagar el motor
_cuenta_lock = threading.Lock()
_cuenta = {"preguntas": 0, "errores": 0, "t_leer": 0.0, "t_escribir": 0.0, "pasos": 0, "casillas": 0, "cargas": 0,
           "adelantadas": 0, "aceptadas": 0,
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


def _libre_gb():
    """Memoria de video libre ahora (GB) de la NVIDIA con más libre, por NVML (sin abrir procesos); None si no se sabe.
    (La misma cuenta que rendimiento.vram_libre_gb: este puente corre suelto en otro Python.)"""
    if os.name != "nt":
        return None
    try:
        import ctypes

        class _Mem(ctypes.Structure):
            _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]
        nv = ctypes.WinDLL(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvml.dll"))
        if nv.nvmlInit_v2() != 0:
            return None
        try:
            n, libre = ctypes.c_uint(0), []
            if nv.nvmlDeviceGetCount_v2(ctypes.byref(n)) != 0:
                return None
            for i in range(n.value):
                h, m = ctypes.c_void_p(), _Mem()
                if nv.nvmlDeviceGetHandleByIndex_v2(i, ctypes.byref(h)) == 0 and \
                        nv.nvmlDeviceGetMemoryInfo(h, ctypes.byref(m)) == 0:
                    libre.append(m.free / 1024.0 ** 3)
            return max(libre) if libre else None
        finally:
            nv.nvmlShutdown()
    except Exception:
        return None


def _entrar():
    """El motor encendido y la pregunta contada en vuelo (mientras haya una, nadie lo apaga)."""
    with _candado:
        _cargar()
        _h["en_vuelo"] += 1


def _acelerador(a, libre):
    """(mejora 2559) El modelo chico que adelanta palabras, o None: apagado, no está, ya falló con este motor (uno viejo no
    lo conoce y se cierra al arrancar) o no cabe junto a la grande."""
    if ACELERA <= 0 or _h.get("sin_acelerador") or (libre is not None and libre < ACELERA_LIBRE_GB):
        return None
    try:
        d = os.path.join(os.path.dirname(a.modelo), "acelerador")
        return next((os.path.join(d, x) for x in sorted(os.listdir(d))
                     if x.lower().startswith("mtp") and x.lower().endswith(".gguf")), None)
    except OSError:
        return None


def _pulso(proc):
    """Lo que lleva hecho el motor (letras de llama.log, bytes leídos, tiempo de procesador): si cambia, sigue vivo."""
    hecho = []
    try:
        hecho.append(os.fstat(_h["log"].fileno()).st_size)
    except (AttributeError, OSError, ValueError):
        pass
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.WinDLL("kernel32")
            asa = ctypes.c_void_p(int(proc._handle))
            io, t = (ctypes.c_uint64 * 6)(), (ctypes.c_uint64 * 4)()
            if k.GetProcessIoCounters(asa, ctypes.byref(io)):
                hecho.append(io[3])                                   # ReadTransferCount
            if k.GetProcessTimes(asa, *(ctypes.byref(t, 8 * i) for i in range(4))):
                hecho.append(t[2] + t[3])                             # núcleo + usuario
        except Exception:
            pass
    return tuple(hecho)


def _cargar():
    """Enciende el motor (carga el modelo en la tarjeta) si no lo está. Con _candado tomado."""
    if _listo():
        return
    _soltar()
    a = _h["args"]
    t0, libre = time.time(), _libre_gb()
    orden = [a.motor, "-m", a.modelo, "-ngl", "999", "-c", str(CTX * PARALELO), "-np", str(PARALELO),
             "--host", "127.0.0.1", "--port", str(a.puerto + 20), "--reasoning-budget", "0"]
    if MEMORIA != "f16":
        orden += ["-ctk", MEMORIA, "-ctv", MEMORIA]
    if LEE >= IMAGEN:
        orden += ["-ub", str(LEE)]
    if LOTE > 0:
        orden += ["-b", str(LOTE)]
    if CACHE_RAM:
        orden += ["--cache-ram", CACHE_RAM]
    acel = _acelerador(a, libre)
    _h["acelerando"] = bool(acel)
    if acel:
        orden += ["--model-draft", acel, "--spec-type", "draft-mtp", "--spec-draft-n-max", str(ACELERA)]
    orden += EXTRA
    if a.mmproj:
        orden += ["--mmproj", a.mmproj, "--image-min-tokens", str(IMAGEN), "--image-max-tokens", str(IMAGEN)]
    _h["proc"] = subprocess.Popen(orden, stdout=_h["log"], stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                  cwd=os.path.dirname(a.motor),
                                  creationflags=0x08000000 if os.name == "nt" else 0)      # sin ventana negra
    _atar_al_puente(_h["proc"])
    pulso, visto = None, time.time()
    while time.time() - visto < ARRANQUE_S and time.time() - t0 < ARRANQUE_TOPE_S:
        ahora = _pulso(_h["proc"])
        if ahora != pulso:
            pulso, visto = ahora, time.time()
        if not _vivo():
            if acel:                             # con él no arrancó (un motor viejo, o no cupo): sin él, como antes
                print("Llama: el motor no arrancó con el acelerador (%s): va sin él." % (_cola_del_motor() or "sin decir por qué"),
                      file=sys.stderr, flush=True)
                _h["sin_acelerador"] = True
                _soltar()
                return _cargar()
            raise MotorNoCarga("llama-server se cerró al arrancar (código %s): %s" % (
                _h["proc"].poll(), _cola_del_motor() or "mira llama.log"))
        if _listo():
            with _cuenta_lock:
                _cuenta["cargas"] += 1
                _cuenta["t_carga"] += time.time() - t0
            print("Llama: modelo cargado en %.0f s (%d preguntas a la vez, %d casillas cada una, %d por imagen%s%s)." % (
                time.time() - t0, PARALELO, CTX, IMAGEN, ", con acelerador" if acel else "",
                "; había %.1f GB libres" % libre if libre is not None else ""),
                file=sys.stderr, flush=True)
            return
        time.sleep(0.5)
    _soltar()
    raise MotorNoCarga("llama-server no contestó en %.0f s" % (time.time() - t0))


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


def _preguntar(mensajes, opciones, formato, gramatica=None):
    """gramatica: (22-dic, mejora 2548) otro esquema con el que obligar la respuesta (la pista de las claves, que es
    parte de la pregunta, sigue siendo la de `formato`); si el motor no la entiende, con `formato`; si tampoco, sin
    obligar."""
    cuerpo = {"messages": mensajes, "max_tokens": int(opciones.get("num_predict") or 200),
              "temperature": float(opciones.get("temperature") or 0), "cache_prompt": True, "stream": False}
    if opciones.get("seed") is not None:
        cuerpo["seed"] = int(opciones["seed"])
    formas = [f for f in (_formato(gramatica) if gramatica else None, _formato(formato)) if f] + [None]
    _entrar()
    try:
        for rf in formas:
            try:
                r = _pedir("/v1/chat/completions", dict(cuerpo, response_format=rf) if rf else cuerpo)
                break
            except urllib.error.HTTPError as ex:             # ese esquema no lo entiende la gramática: el que sigue
                if not rf or ex.code not in (400, 422, 500):
                    raise
        t = r.get("timings") or {}
        with _cuenta_lock:
            _cuenta["preguntas"] += 1
            _cuenta["t_leer"] += float(t.get("prompt_ms") or 0.0) / 1000.0
            _cuenta["t_escribir"] += float(t.get("predicted_ms") or 0.0) / 1000.0
            _cuenta["pasos"] += int(t.get("predicted_n") or 0)
            _cuenta["casillas"] += int(t.get("prompt_n") or 0)
            _cuenta["adelantadas"] += int(t.get("draft_n") or 0)
            _cuenta["aceptadas"] += int(t.get("draft_n_accepted") or 0)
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
        # rotulos: (22-dic, mejora 2554) una línea delante de cada imagen («Imagen 3 (segundo 4,5):»), para que en una
        # toma de 12 cuadros la IA sepa de cuál habla
        contenido, rotulos = [], msg.get("rotulos") or []
        for i, b64 in enumerate(msg.get("images") or []):
            if i < len(rotulos):
                contenido.append({"type": "text", "text": str(rotulos[i])})
            contenido.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}})
        texto = msg.get("content") or ""
        pista = sg._pista(cuerpo.get("format")) if n == len(todos) - 1 else ""
        if msg.get("antes"):
            # (24-dic, mejora 2916) lo que es igual en todas las preguntas, en un mensaje APARTE y delante: el motor deja una
            # marca donde empieza cada mensaje y en la siguiente vuelve a ella sin releerlo. PROBADO en su registro: con ese mismo
            # texto dentro del mensaje de las imágenes no deja marca (la ventana corta de Gemma) y lo lee entero otra vez. La lista
            # de claves y opciones se queda al FINAL, pegada a la respuesta: sin ella ahí acierta menos (banco del XV 19-dic)
            mensajes.append({"role": "system", "content": str(msg["antes"])})
        texto += pista
        if contenido and (TEXTO_PRIMERO == "1" or (TEXTO_PRIMERO != "0" and cuerpo.get("texto_primero"))):
            contenido.insert(0, {"type": "text", "text": texto})
        else:
            contenido.append({"type": "text", "text": texto})

        mensajes.append({"role": "assistant" if msg.get("role") == "assistant" else
                         "system" if msg.get("role") == "system" else "user", "content": contenido})
    texto = _preguntar(mensajes, cuerpo.get("options") or {}, cuerpo.get("format"), cuerpo.get("gramatica"))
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
        if _h["se_va"]:                               # sin respuesta: quien pregunta lo toma por caído y enciende el suyo
            self.close_connection = True
            return
        if self.path == "/api/version":
            with _cuenta_lock:
                c = dict(_cuenta)
            self._responder(dict(c, version=VERSION, motor="llama.cpp", grande=True, chica=False, cargado=_vivo(),
                                 lote=PARALELO, solas=c["preguntas"], juntas=0,
                                 ctx=CTX, imagen=IMAGEN, memoria=MEMORIA, lee=LEE,
                                 acelera=ACELERA if _h.get("acelerando") else 0,
                                 texto_primero=TEXTO_PRIMERO, antes=1,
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
            if self.path == "/api/adoptar":
                self._responder({"ok": _adoptar(int(cuerpo.get("padre") or 0))})
            elif self.path == "/api/chat":
                self._responder(_chat(cuerpo))
            elif self.path == "/api/generate":
                self._responder(_generate(cuerpo))
            elif self.path == "/api/show":
                self._responder({"capabilities": ["completion", "vision"]})
            else:
                self._responder({"error": "no existe"}, 404)
        except Exception as ex:                       # la pregunta falla; el servidor sigue
            if _h["se_va"]:                           # (31-dic) cayó porque el puente se despide: un «error 500» no se tomaba
                self.close_connection = True          # por caída y la pregunta se perdía; cortada, se vuelve a hacer
                return
            try:
                self._responder({"error": "%s: %s" % (type(ex).__name__, ex)}, 500)
            except OSError:
                pass
            if isinstance(ex, MotorNoCarga):          # (9-dic) sin motor no hay nada que atender: el puente se va
                print("Llama: SIN MOTOR: %s" % ex, file=sys.stderr, flush=True)     # y el programa pasa a la de 4 bits
                threading.Timer(0.3, _salir, args=(SIN_MOTOR,)).start()


def _adoptar(pid):
    """(31-dic) Otro programa usa este puente: no se cierra mientras él siga abierto, aunque se vaya quien lo encendió."""
    if pid <= 0 or _h["se_va"]:
        return False
    _h["duenos"] = _h["duenos"] | {pid}               # (otro conjunto: _vigia puede estar recorriendo el de antes)
    return True


def _solo():
    """True si alguien lo encendió y ya no queda abierto ninguno de los que lo usan."""
    return bool(_h["duenos"]) and not any(sg._vive(p) for p in _h["duenos"])


def _salir(codigo=0):
    _h["se_va"] = True
    try:
        _soltar()
    finally:
        os._exit(codigo)


def _vigia():
    while True:
        time.sleep(5.0)
        if _solo():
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
    if a.padre:
        _h["duenos"] = {a.padre}
    threading.Thread(target=_vigia, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", a.puerto), Pedido).serve_forever()


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
decide.py - La IA que DECIDE viendo MOVIMIENTO (25-dic, mejora 3062; la persona: «agrega más IAs locales para obtener mejores
resultados»).

d3 (vLLM Semantic Router, octubre de 2026, Apache-2.0) mira varios cuadros SEGUIDOS de un tramo —no una foto suelta— y contesta de
una vez a todas las preguntas que se le hagan, cada una con su probabilidad: no escribe nada, así que ni inventa ni tarda en
escribir. Va en el mismo motor llama.cpp que la IA grande (llama-server, `/v1/systemone`) y su archivo vive en DATOS/ia/gguf/d3_flash
(9.000 M, 7,2 GB) o, donde no quepa, d3_mini (4.500 M, 4,1 GB): cabe en una tarjeta de 8 GB, donde la grande no entra.

    disponible()                       están el motor y el modelo, y la tarjeta puede con él
    with Decide(log) as d:             lo enciende (~10 s) y lo apaga al salir: nunca se queda la tarjeta ocupada
        d.preguntar(cuadros, contexto, {"tapa": si("¿…?"), "nota": nota("…", [peor, …, mejor]), "que": elige("…", {op: qué es})})
                                       -> {"tapa": 0.93, "nota": 0.71, "que": {op: probabilidad}} o None si no contestó
        d.varios([(cuadros, contexto, preguntas), …])      lo mismo, varias a la vez, en su orden

Los cuadros son arrays RGB, imágenes de Pillow o rutas. Las preguntas, en inglés: es como mejor las entiende.
"""
import base64
import io
import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request

import rutas

CARPETAS = ("d3_flash", "d3_mini")   # de la mejor a la que cabe en más equipos
LIBRE_GB = {"d3_flash": 8.6, "d3_mini": 5.2}     # memoria de video que hay que tener libre para encenderla
TARJETA_MIN_GB = 6.0
A_LA_VEZ = 4                         # preguntas a la vez
CASILLAS = 4096                      # todo lo que se le enseña de una vez (cuadros + texto) tiene que caber aquí
LADO = 512                           # lado de cada cuadro de un tramo: ocho ocupan ~1.150 casillas
PUERTO = 11490
ARRANQUE_S = 180.0
PLAZO_S = 90.0


def si(pregunta):
    """Una pregunta de sí o no: contesta la probabilidad del sí."""
    return {"type": "noul", "instructions": pregunta}


def nota(pregunta, niveles):
    """Una nota: `niveles`, de lo peor a lo mejor. Contesta de 0 (lo peor) a 1 (lo mejor)."""
    return {"type": "score", "instructions": pregunta, "criteria": list(niveles)}


def elige(pregunta, opciones):
    """Una de varias: {opción: qué es}. Contesta {opción: probabilidad}."""
    return {"type": "choice", "instructions": pregunta, "criteria": dict(opciones)}


def _motor():
    """El llama-server más nuevo de DATOS/ia/llama_cpp, o None."""
    base = os.path.join(rutas.DATOS, "ia", "llama_cpp")
    exe = "llama-server.exe" if os.name == "nt" else "llama-server"
    try:
        return next((os.path.join(base, v, exe) for v in sorted(os.listdir(base), reverse=True)
                     if os.path.isfile(os.path.join(base, v, exe))), None)
    except OSError:
        return None


def _modelo(nombre):
    """(modelo.gguf, mmproj.gguf) de esa carpeta de DATOS/ia/gguf, o None."""
    d = os.path.join(rutas.DATOS, "ia", "gguf", nombre)
    try:
        fs = sorted(f for f in os.listdir(d) if f.lower().endswith(".gguf"))
    except OSError:
        return None
    m = next((f for f in fs if "mmproj" not in f.lower()), None)
    p = next((f for f in fs if "mmproj" in f.lower()), None)
    return (os.path.join(d, m), os.path.join(d, p)) if m and p else None


def _elegida():
    """(nombre, modelo, mmproj) de la mejor que hay y cabe ahora en la tarjeta, o None."""
    import rendimiento
    libre = rendimiento.vram_libre_gb()
    fija = os.environ.get("TRAILER_DECIDE", "").strip()
    for n in ((fija,) if fija else CARPETAS):
        m = _modelo(n)
        if m and (libre is None or libre >= LIBRE_GB.get(n, 8.6)):
            return (n,) + m
    return None


def disponible():
    """¿Hay motor y modelo, y cabe ahora? Sin tarjeta NVIDIA (o Mac) no se enciende: en el procesador son minutos."""
    import mejoras
    import rendimiento
    return mejoras.activa(3062) and _motor() is not None and (rutas.ES_MAC or rendimiento.vram_cuda_gb() >= TARJETA_MIN_GB) \
        and _elegida() is not None


def _jpg(cuadro, lado):
    if isinstance(cuadro, str) and cuadro.startswith("data:"):
        return cuadro                                # ya viene hecho
    from PIL import Image
    im = cuadro if hasattr(cuadro, "save") else Image.open(cuadro) if isinstance(cuadro, str) else Image.fromarray(cuadro)
    im = im.convert("RGB")
    im.thumbnail((lado, lado))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode("ascii")


class Decide:
    """El motor encendido, para un rato: `with Decide(log) as d`. Si no arranca, d.listo es False y todo contesta None."""

    def __init__(self, log=None):
        self.log, self.p, self.listo, self.nombre, self.url = log, None, False, "", ""
        self.n, self.fallos = 0, 0
        self._candado = threading.Lock()

    def __enter__(self):
        motor, cual = _motor(), _elegida()
        if not motor or not cual:
            return self
        self.nombre, modelo, vista = cual
        puerto = PUERTO + os.getpid() % 400
        self.url = "http://127.0.0.1:%d" % puerto
        orden = [motor, "-m", modelo, "--mmproj", vista, "-ngl", "999", "-c", str(CASILLAS * A_LA_VEZ), "-np", str(A_LA_VEZ),
                 "-b", str(CASILLAS), "-ub", str(CASILLAS), "--host", "127.0.0.1", "--port", str(puerto), "--no-webui"]
        t0 = time.time()
        try:
            self.p = subprocess.Popen(orden, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                      cwd=os.path.dirname(motor), creationflags=rutas.SIN_VENTANA)
            _atar(self.p)
        except OSError:
            return self
        while time.time() - t0 < ARRANQUE_S and self.p.poll() is None:
            rutas.revisar_parada()
            try:
                with urllib.request.urlopen(self.url + "/health", timeout=2) as r:
                    if json.loads(r.read()).get("status") == "ok":
                        self.listo = True
                        break
            except (OSError, ValueError):
                time.sleep(0.4)
        if not self.listo:
            self.cerrar()
            if self.log:
                self.log("Aviso: la IA que mira el movimiento (d3) no arrancó; se sigue sin ella.")
        return self

    def __exit__(self, *a):
        self.cerrar()

    def cerrar(self):
        p, self.p, self.listo = self.p, None, False
        if p is None:
            return
        try:
            p.terminate()
            p.wait(10)
        except Exception:
            try:
                p.kill()
            except OSError:
                pass

    def preguntar(self, cuadros, contexto, preguntas, lado=LADO):
        """{pregunta: respuesta} (ver arriba) o None."""
        if not self.listo or not cuadros:
            return None
        cuerpo = {"state": contexto, "images": [_jpg(c, lado) for c in cuadros[:8]], "questions": preguntas}
        req = urllib.request.Request(self.url + "/v1/systemone", data=json.dumps(cuerpo).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=PLAZO_S) as r:
                resp = json.loads(r.read().decode("utf-8")).get("answers") or {}
        except (OSError, ValueError):
            with self._candado:
                self.fallos += 1
                if self.fallos >= 5 or self.p is None or self.p.poll() is not None:      # se cayó: no se espera más
                    self.listo = False
            return None
        out = {}
        for k, q in preguntas.items():
            a = resp.get(k) or {}
            if q["type"] == "noul":
                out[k] = a.get("noul")
            elif q["type"] == "score":
                out[k] = None if a.get("score") is None else float(a["score"]) / max(1, len(q["criteria"]) - 1)
            else:
                out[k] = a.get("probabilities")
        with self._candado:
            self.n += 1
            self.fallos = 0
        return out

    def varios(self, trabajos, lado=LADO):
        from concurrent.futures import ThreadPoolExecutor

        def uno(t):
            rutas.revisar_parada()
            return self.preguntar(*t, lado=lado)
        with ThreadPoolExecutor(max_workers=A_LA_VEZ) as ex:
            return list(ex.map(uno, trabajos))


def _atar(proc):
    """El motor muere con este proceso aunque lo maten a la fuerza (el mismo «job» de Windows que usa la IA grande)."""
    try:
        import servidor_llama
        servidor_llama._atar_al_puente(proc)
    except Exception:
        pass


# ------------------------------------------------------------------------------------------ EL JUEZ DE CUADROS, sin la IA grande
# (25-dic, mejora 3062) La IA grande (Gemma 4 12B) pide 9,2 GB libres: en una tarjeta de 8 GB no entra nunca, y en una de 16 con
# DaVinci abierto, a veces tampoco; entonces los planos iban al video sin que nadie los mirara. d3 contesta SEIS preguntas de cada
# cuadro y de sus probabilidades sale la misma nota del 1 al 10 (4 o menos, fuera). Los pesos, de 211 cuadros con verdad a ojo del
# XV 19-dic (133 malos, 78 buenos). MEDIDO ahí, en cinco partes (se ajusta con cuatro y se juzga la otra): caza el 81-85 % de los malos
# y tira el 6 % de los buenos; la grande, el 68 % y el 6 %. EN OTRO EVENTO NO AGUANTA: en los planos ya terminados de la boda 62 (los
# malos que a la grande se le pasaron) solo caza 4 de 17 y tira 2 de 93; ahí la única pregunta que separa bien es «cortado» (10 de 17
# con 3 de 93). Por eso sigue apagada.
NOMBRE = "d3"
CONTEXTO = "One frame of a wedding or quinceanera video."
JUEZ = {"cara": si("Is the face of an important person clearly visible?"),
        "cortado": si("Is the main person's head missing or cut off by the edge of the frame?"),
        "espaldas": si("Is the main person seen from behind, with the face not visible?"),
        "nota": nota("How good is this picture for a professional wedding film?",
                     ["Unusable, an editor would delete it", "Poor", "Acceptable as filler", "Good",
                      "Beautiful, an editor would choose it first"]),
        "quitar": si("Would a professional film editor cut this frame out of a wedding trailer because it looks bad?"),
        "tapa": si("Is somebody's back, head or shoulder, or an object close to the camera, blocking the view of the main subject?")}
PORQUE = {"borroso": si("Is the main subject out of focus or smeared by motion blur?"),
          "oscuro": si("Is the picture so dark that you cannot tell who is in it or what is happening?"),
          "vacio": si("Does the picture show only floor, ceiling, wall, ground or an empty place, with nothing worth showing?")}
PESOS = {"cara": -0.373, "cortado": 0.454, "espaldas": 0.398, "nota": -0.668, "quitar": 0.668, "tapa": 0.716}
SESGO, RAYA = 0.827, 0.428           # desde la raya, el cuadro es malo
JUEZ_LADO = 896


def _logito(p):
    import math
    p = min(max(float(p), 1e-3), 1.0 - 1e-3)
    return math.log(p / (1.0 - p))


def nota_de(r):
    """La nota del 1 al 10 de las respuestas a JUEZ (4 o menos: malo), o None si falta alguna."""
    if not r or any(r.get(k) is None for k in PESOS):
        return None
    z = sum(w * _logito(r[k]) for k, w in PESOS.items()) + SESGO - RAYA
    return int(min(10, max(1, round(4.5 - z * (0.9 if z > 0 else 0.75)))))


def juez(jpg):
    """Un cuadro (JPEG en base64), con las mismas claves que contesta la IA grande a su pregunta de juez (vision_ia.leer_juez), o
    {} si no contestó."""
    d = _encendida()
    if d is None:
        return {}
    im = "data:image/jpeg;base64," + jpg if not jpg.startswith("data:") else jpg
    r = d.preguntar([im], CONTEXTO, JUEZ, JUEZ_LADO)
    n = nota_de(r)
    if n is None:
        return {}
    q = (d.preguntar([im], CONTEXTO, PORQUE, JUEZ_LADO) or {}) if n <= 4 else {}      # solo a lo malo se le pone nombre
    return {"que_se_ve": "", "sujeto": "", "apunta": "nada" if (q.get("vacio") or 0) >= 0.6 else "escena",
            "cara_visible": r["cara"] >= 0.5, "de_espaldas": r["espaldas"] >= 0.5, "cortado": r["cortado"] >= 0.5,
            "primer_plano": "mucho" if r["tapa"] >= 0.6 else "poco" if r["tapa"] >= 0.35 else "nada", "intruso": False,
            "oscuro": (q.get("oscuro") or 0) >= 0.5, "borroso": (q.get("borroso") or 0) >= 0.5, "nota": n}


# encendida entre pregunta y pregunta, y sola se apaga: REPOSO_S sin que nadie le pregunte
REPOSO_S = 60.0
_viva = {"d": None, "ultimo": 0.0, "fallo": 0.0, "hilo": None}
_candado_viva = threading.Lock()


def _encendida(log=None):
    with _candado_viva:
        d = _viva["d"]
        if d is not None and d.listo and d.p is not None and d.p.poll() is None:
            _viva["ultimo"] = time.time()
            return d
        _viva["d"] = None
        if time.time() - _viva["fallo"] < 120 or not disponible():
            return None
        d = Decide(log).__enter__()
        if not d.listo:
            _viva["fallo"] = time.time()
            return None
        _viva.update(d=d, ultimo=time.time())
        if _viva["hilo"] is None:
            import atexit
            atexit.register(apagar)
            _viva["hilo"] = threading.Thread(target=_vigilar, daemon=True, name="decide_reposo")
            _viva["hilo"].start()
        return d


def _vigilar():
    while True:
        time.sleep(5)
        if _viva["d"] is not None and time.time() - _viva["ultimo"] > REPOSO_S:
            apagar()


def apagar():
    """Suelta la tarjeta ahora (antes de abrir DaVinci o de renderizar)."""
    with _candado_viva:
        d, _viva["d"] = _viva["d"], None
    if d is not None:
        d.cerrar()


def lista(log=None):
    """NOMBRE si puede hacer de juez ahora (la deja encendida), o None."""
    return NOMBRE if _encendida(log) is not None else None

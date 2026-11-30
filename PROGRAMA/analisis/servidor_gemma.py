# -*- coding: utf-8 -*-
"""
servidor_gemma.py - Gemma 4 E4B (la IA que CineCaptions ya instalo) VIENDO las tomas, con la voz de Ollama (26-nov).

La persona: «usa los modelos que tengo instalado de cinecaptions». CineCaptions trae Gemma 4 E4B (texto e imagen) en la
cache de Hugging Face y un Python con torch + CUDA (motor_qwen). Este archivo NO corre dentro del programa: lo arranca
vision_ia con ESE Python (aqui no hay torch) y contesta en 127.0.0.1 lo mismo que pregunta vision_ia a Ollama
(/api/tags, /api/show, /api/ps, /api/generate, /api/chat), asi que el resto del programa no cambia.

- Gemma se carga como en CineCaptions (motor_texto._cargar_gemma): los «per-layer embeddings» (5 GB, solo se consultan)
  se quedan en la RAM; aqui sube ademas la torre de vision. Medido en la RTX 5070 Ti: 9,0 GB de memoria de video.
- Al motor de CineCaptions le faltan Pillow (leer el JPEG) y torchvision. Pillow llega por --libs (una carpeta del
  programa, vision_ia la prepara con pip); torchvision no hace falta: el procesador se arma a mano sin el de video.
- Ollama obliga el JSON con una gramatica; aqui el esquema se le dice a Gemma en la pregunta y de la respuesta se saca
  el primer objeto JSON.
- Se apaga solo si el programa que lo arranco ya no existe (--padre) y suelta la GPU tras REPOSO_S sin preguntas.

    python servidor_gemma.py --puerto 11440 --modelo <carpeta del snapshot> --libs <carpeta con PIL> --padre <pid>
"""
import argparse
import base64
import io
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NOMBRE = "gemma-4-e4b-it:cinecaptions"
# (26-nov) eran 600 s (el keep_alive de 10 min de Ollama): el modelo se quedaba 9 GB en la tarjeta 10 minutos despues de
# la ultima pregunta, justo mientras DaVinci armaba. Durante el analisis las preguntas llegan seguidas (nunca pasan 90 s
# sin una); en el armado son sueltas: a los 90 s sin preguntas suelta la tarjeta y volver a cargar cuesta 17 s.
REPOSO_S = float(os.environ.get("TRAILER_GEMMA_REPOSO", "90"))
VERSION = "gemma-1"
BITS = int(os.environ.get("TRAILER_GEMMA_BITS", "0"))        # 4 = capas en 4 bits (menos tarjeta); 0 = enteras
HILOS = int(os.environ.get("TRAILER_GEMMA_HILOS", "2"))      # nucleos del procesador para torch (0 = los que quiera)

_m = {"modelo": None, "proc": None, "torch": None, "disp": None, "ultimo": time.time(), "ruta": None}
_candado = threading.Lock()          # una pregunta a la vez (y nadie carga o suelta a medias)


def _cargar():
    """Deja el modelo listo (lo caro, una vez). Se llama con el candado puesto."""
    if _m["modelo"] is not None:
        return
    import torch
    from transformers import AutoFeatureExtractor, AutoImageProcessor, AutoModelForImageTextToText, AutoTokenizer
    from transformers.models.gemma4 import Gemma4Processor
    ruta = _m["ruta"]
    tok = AutoTokenizer.from_pretrained(ruta)
    plantilla = tok.chat_template
    jinja = os.path.join(ruta, "chat_template.jinja")
    if not plantilla and os.path.exists(jinja):
        with open(jinja, encoding="utf-8") as f:
            plantilla = f.read()
    largo = 280
    try:
        with open(os.path.join(ruta, "processor_config.json"), encoding="utf-8") as f:
            largo = int(json.load(f).get("image_seq_length") or 280)
    except (OSError, ValueError):
        pass
    # sin procesador de video (pide torchvision, que el motor de CineCaptions no trae): solo se mandan imagenes
    piezas = dict(feature_extractor=AutoFeatureExtractor.from_pretrained(ruta),
                  image_processor=AutoImageProcessor.from_pretrained(ruta), tokenizer=tok, video_processor=None,
                  chat_template=plantilla, image_seq_length=largo)
    try:
        proc = Gemma4Processor(**piezas)
    except Exception:
        # transformers comprueba la clase de cada pieza y con video_processor=None tropieza en su tabla de
        # procesadores de video (que sin torchvision no existe): esa comprobacion se salta
        Gemma4Processor.check_argument_for_proper_class = lambda self, nombre, pieza: None
        proc = Gemma4Processor(**piezas)
    if torch.cuda.is_available():
        disp = "cuda:0"
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    elif getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        disp, dtype = "mps", torch.bfloat16          # (Mac: sin probar)
    else:
        raise RuntimeError("sin GPU: Gemma 4 en el procesador es demasiado lenta para ver las tomas")
    if BITS == 4 and disp != "mps":
        # (26-nov, la persona: «las IAs locales ocupan demasiado... un modelo más pequeño») las 42 capas en 4 bits
        # (bitsandbytes, que llega por --libs): de 7,35 GB a ~2. La tabla «per-layer» y el audio, en la RAM como antes.
        from transformers import BitsAndBytesConfig
        q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                               bnb_4bit_compute_dtype=dtype, llm_int8_enable_fp32_cpu_offload=True)
        reparto = {"": 0, "model.language_model.embed_tokens_per_layer": "cpu", "model.audio_tower": "cpu",
                   "model.embed_audio": "cpu"}
        modelo = AutoModelForImageTextToText.from_pretrained(ruta, dtype=dtype, quantization_config=q,
                                                             device_map=reparto).eval()
        if HILOS:
            torch.set_num_threads(HILOS)
        _m.update(modelo=modelo, proc=proc, torch=torch, disp=disp, dtype=dtype)
        return
    modelo = AutoModelForImageTextToText.from_pretrained(ruta, dtype=dtype, device_map="cpu").eval()
    if disp == "mps":
        modelo.to(disp)
    else:
        lm = modelo.model.language_model
        tabla = lm.embed_tokens_per_layer

        class EnRam(torch.nn.Module):
            def __init__(self, t):
                super().__init__()
                self.t = t

            def forward(self, ids, *a, **k):
                return self.t(ids.to("cpu"), *a, **k).to(disp)
        for nombre, hijo in list(lm.named_children()):
            if nombre != "embed_tokens_per_layer":
                hijo.to(disp)
        lm.embed_tokens_per_layer = EnRam(tabla)
        modelo.lm_head.to(disp)
        for nombre, hijo in list(modelo.model.named_children()):
            if nombre != "language_model" and "audio" not in nombre:      # la torre de audio no se usa: en la RAM
                hijo.to(disp)
        type(modelo).device = property(lambda s: torch.device(disp))
    if HILOS:
        torch.set_num_threads(HILOS)             # lo pesado va en la GPU: sin esto torch ocupaba ~4 nucleos esperando
    _m.update(modelo=modelo, proc=proc, torch=torch, disp=disp, dtype=dtype)


def _soltar():
    if _m["modelo"] is None:
        return
    torch = _m["torch"]
    _m.update(modelo=None, proc=None)
    import gc
    gc.collect()
    try:
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def _memoria():
    torch = _m["torch"]
    try:
        if _m["modelo"] is not None and torch.cuda.is_available():
            return int(torch.cuda.memory_allocated())
    except Exception:
        pass
    return 0


def _pista(formato):
    """El esquema JSON que Ollama impondria, dicho en palabras para Gemma."""
    if not isinstance(formato, dict):
        return "\n\nResponde SOLO con un objeto JSON válido, sin texto antes ni después." if formato else ""
    partes = []
    for clave, p in (formato.get("properties") or {}).items():
        p = p or {}
        if p.get("enum"):
            tipo = "uno de " + ", ".join(json.dumps(x, ensure_ascii=False) for x in p["enum"])
        elif p.get("type") == "array":
            it = p.get("items") or {}
            tipo = "lista de " + ("opciones entre " + ", ".join(map(str, it["enum"])) if it.get("enum")
                                  else {"integer": "números enteros", "number": "números"}.get(it.get("type"), "textos"))
            if p.get("minItems") and p.get("minItems") == p.get("maxItems"):
                tipo += " (exactamente %d)" % p["minItems"]
        else:
            tipo = {"boolean": "true o false", "integer": "número entero", "number": "número",
                    "string": "texto"}.get(p.get("type"), "valor")
        partes.append('"%s": %s' % (clave, tipo))
    return ("\n\nResponde SOLO con un objeto JSON válido, sin texto antes ni después y sin ```, con estas claves: "
            + "; ".join(partes) + ".")


def _json_de(texto):
    """El primer objeto JSON entero que haya en la respuesta (Gemma lo envuelve en ```json), o el texto tal cual."""
    ini = texto.find("{")
    while ini >= 0:
        hondo, cadena, escape = 0, False, False
        for i in range(ini, len(texto)):
            c = texto[i]
            if cadena:
                if escape:
                    escape = False
                elif c == "\\":
                    escape = True
                elif c == '"':
                    cadena = False
            elif c == '"':
                cadena = True
            elif c == "{":
                hondo += 1
            elif c == "}":
                hondo -= 1
                if hondo == 0:
                    trozo = texto[ini:i + 1]
                    try:
                        json.loads(trozo)
                        return trozo
                    except ValueError:
                        break
        ini = texto.find("{", ini + 1)
    return texto.strip()


def _chat(cuerpo):
    from PIL import Image
    opciones = cuerpo.get("options") or {}
    mensajes = []
    todos = cuerpo.get("messages") or []
    for n, msg in enumerate(todos):
        contenido = []
        for b64 in msg.get("images") or []:
            contenido.append({"type": "image", "image": Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")})
        texto = msg.get("content") or ""
        if n == len(todos) - 1:
            texto += _pista(cuerpo.get("format"))
        contenido.append({"type": "text", "text": texto})
        mensajes.append({"role": "assistant" if msg.get("role") == "assistant" else
                         "system" if msg.get("role") == "system" else "user", "content": contenido})
    temperatura = float(opciones.get("temperature") or 0)
    trabajo = {"mensajes": mensajes, "tokens": int(opciones.get("num_predict") or 200), "temperatura": temperatura,
               "semilla": opciones.get("seed"), "listo": threading.Event(), "texto": None, "error": None}
    _cola.put(trabajo)
    trabajo["listo"].wait()
    if trabajo["error"] is not None:
        raise trabajo["error"]
    texto = trabajo["texto"]
    if cuerpo.get("format"):
        texto = _cajas_xy(_json_de(texto))
    return {"model": NOMBRE, "message": {"role": "assistant", "content": texto}, "done": True}


def _cajas_xy(texto):
    """MEDIDO (26-nov, 4 fotos con la caja dibujada): aunque se le pida [x1, y1, x2, y2], Gemma contesta las cajas a
    SU manera, [y1, x1, y2, x2] de 0 a 1000. El programa espera la de Qwen3-VL: «bbox_2d» sale ya como x1, y1, x2, y2."""
    try:
        d = json.loads(texto)
    except ValueError:
        return texto
    if isinstance(d, dict):
        b = d.get("bbox_2d")
        if isinstance(b, list) and len(b) == 4 and all(isinstance(x, (int, float)) for x in b):
            d["bbox_2d"] = [b[1], b[0], b[3], b[2]]
            return json.dumps(d, ensure_ascii=False)
    return texto


# Varias preguntas JUNTAS (vision_ia manda PARALELO = 4 a la vez): una sola pasada del modelo para todas rinde mucho
# mas que una por una. Las que piden azar (temperatura > 0, el reintento de describir) van solas.
import queue
_cola = queue.Queue()
_cuenta = {"juntas": 0, "solas": 0, "lote_fallido": 0}     # para medir (sale en /api/version)
LOTE = 4


def _generar(trabajos):
    torch, proc, modelo, disp = _m["torch"], _m["proc"], _m["modelo"], _m["disp"]
    uno = len(trabajos) == 1
    proc.tokenizer.padding_side = "left"
    ent = proc.apply_chat_template(trabajos[0]["mensajes"] if uno else [t["mensajes"] for t in trabajos],
                                   add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt",
                                   **({} if uno else {"padding": True}))
    ent = {k: (v.to(disp) if hasattr(v, "to") else v) for k, v in ent.items()}
    if "pixel_values" in ent:
        ent["pixel_values"] = ent["pixel_values"].to(_m["dtype"])
    extra = {"do_sample": False}
    if uno and trabajos[0]["temperatura"] > 0:
        if trabajos[0]["semilla"] is not None:
            torch.manual_seed(int(trabajos[0]["semilla"]))
        extra = {"do_sample": True, "temperature": trabajos[0]["temperatura"]}
    with torch.inference_mode():
        sal = modelo.generate(**ent, max_new_tokens=max(t["tokens"] for t in trabajos), **extra)
    n = ent["input_ids"].shape[1]
    for t, s in zip(trabajos, sal):
        t["texto"] = proc.decode(s[n:], skip_special_tokens=True)


def _obrero():
    while True:
        lote = [_cola.get()]
        if lote[0]["temperatura"] <= 0:
            limite = time.time() + 0.03
            while len(lote) < LOTE:
                try:
                    t = _cola.get(timeout=max(0.0, limite - time.time()))
                except queue.Empty:
                    break
                if t["temperatura"] > 0:
                    _cola.put(t)
                    break
                lote.append(t)
        with _candado:
            try:
                _cargar()
                try:
                    _generar(lote)
                    _cuenta["juntas" if len(lote) > 1 else "solas"] += len(lote)
                except Exception:
                    if len(lote) == 1:
                        raise
                    _cuenta["lote_fallido"] += len(lote)
                    for t in lote:                       # el lote no entro (imagenes muy distintas, memoria): una por una
                        try:
                            _generar([t])
                        except Exception as ex:
                            t["error"] = ex
            except Exception as ex:
                for t in lote:
                    if t["texto"] is None and t["error"] is None:
                        t["error"] = ex
            _m["ultimo"] = time.time()
        for t in lote:
            t["listo"].set()


def _generate(cuerpo):
    """Como en Ollama: sin pregunta, solo carga (o suelta con keep_alive 0)."""
    with _candado:
        if cuerpo.get("keep_alive") == 0:
            _soltar()
        else:
            _cargar()
            _m["ultimo"] = time.time()
    return {"model": NOMBRE, "response": "", "done": True}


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
            self._responder(dict(_cuenta, version=VERSION))
        elif self.path == "/api/tags":
            self._responder({"models": [{"name": NOMBRE, "model": NOMBRE}]})
        elif self.path == "/api/ps":
            m = _memoria()
            self._responder({"models": [{"name": NOMBRE, "model": NOMBRE, "size": m or 1, "size_vram": m or 1}]
                             if _m["modelo"] is not None else []})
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


def _vive(pid):
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x00100000, False, int(pid))          # SYNCHRONIZE
        if not h:
            return False
        try:
            return k.WaitForSingleObject(h, 0) == 0x102          # WAIT_TIMEOUT = sigue corriendo
        finally:
            k.CloseHandle(h)
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def _vigia(padre):
    while True:
        time.sleep(5.0)
        if padre and not _vive(padre):
            os._exit(0)
        if _m["modelo"] is not None and time.time() - _m["ultimo"] > REPOSO_S and _candado.acquire(blocking=False):
            try:
                _soltar()
            finally:
                _candado.release()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=11440)
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--libs", default="")
    ap.add_argument("--padre", type=int, default=0)
    a = ap.parse_args()
    if a.libs:
        sys.path.append(a.libs)                  # al final: lo del motor de CineCaptions manda; de aqui solo sale Pillow
    import PIL.Image                             # noqa: F401  (si falta, que falle ya: vision_ia la instala y reintenta)
    _m["ruta"] = a.modelo
    threading.Thread(target=_vigia, args=(a.padre,), daemon=True).start()
    threading.Thread(target=_obrero, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", a.puerto), Pedido).serve_forever()


if __name__ == "__main__":
    main()

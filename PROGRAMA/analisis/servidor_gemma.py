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
- (6-dic) Con la carpeta de Gemma 4 12B (vision_ia.segunda_mirada, otro puerto) carga ESA en 4 bits (_cargar_unificada):
  bitsandbytes y torchvision llegan por --libs (varias carpetas separadas por os.pathsep).

    python servidor_gemma.py --puerto 11440 --modelo <carpeta del snapshot> --libs <carpeta con PIL> --padre <pid>
"""
import argparse
import traceback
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
# (8-dic noche, VISTO: el servidor que abrió la ventana del programa instalado seguía vivo 1 h 40 después con 2,4 GB de
# memoria, sin modelo y sin preguntas) con el modelo ya suelto y CIERRE_S sin preguntas, el servidor SE CIERRA; el
# programa lo abre otra vez cuando haga falta (vision_ia._servidor_se_fue). 0 = nunca.
CIERRE_S = float(os.environ.get("TRAILER_GEMMA_CIERRE", "600"))
VERSION = "gemma-1"
BITS = int(os.environ.get("TRAILER_GEMMA_BITS", "0"))        # 4 = capas en 4 bits (menos tarjeta); 0 = enteras
HILOS = int(os.environ.get("TRAILER_GEMMA_HILOS", "2"))      # nucleos del procesador para torch (0 = los que quiera)

_m = {"modelo": None, "proc": None, "torch": None, "disp": None, "ultimo": time.time(), "ruta": None}
_candado = threading.Lock()          # una pregunta a la vez (y nadie carga o suelta a medias)


def _gpu_abajo():
    """(1.9.96, la persona: «va muy trabado»; MEDIDO: la tarjeta al 97 % con la IA y la ventana del programa, que se
    dibuja con ella, esperando su turno) Este proceso, en la tarjeta de video, POR DEBAJO de lo normal (la prioridad de
    Windows por proceso: cada uno fija la suya; la ventana va en alta, rendimiento.gpu_prioridad). Sin efecto en Mac.
    TRAILER_GPU_PRIORIDAD=0 lo apaga."""
    if os.name != "nt" or os.environ.get("TRAILER_GPU_PRIORIDAD") == "0":
        return
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        f = ctypes.WinDLL("gdi32").D3DKMTSetProcessSchedulingPriorityClass
        f.argtypes = [ctypes.c_void_p, ctypes.c_int]
        f(k.GetCurrentProcess(), 1)
    except Exception:
        pass


def _cargar():
    """Deja el modelo listo (lo caro, una vez). Se llama con el candado puesto."""
    if _m["modelo"] is not None:
        return
    import torch
    from transformers import AutoFeatureExtractor, AutoImageProcessor, AutoModelForImageTextToText, AutoTokenizer
    from transformers.models.gemma4 import Gemma4Processor
    ruta = _m["ruta"]
    if _unificada(ruta):
        return _cargar_unificada(ruta)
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
    _elegir_lote(torch, disp)


def _unificada(ruta):
    """(6-dic) La carpeta es de Gemma 4 12B «unified» (sin torre de vision aparte ni tabla «per-layer»)."""
    try:
        with open(os.path.join(ruta, "config.json"), encoding="utf-8") as f:
            return json.load(f).get("model_type") == "gemma4_unified"
    except (OSError, ValueError):
        return False


def _cargar_unificada(ruta):
    """(6-dic, la SEGUNDA MIRADA de vision_ia) Gemma 4 12B en 4 bits (bitsandbytes nf4) ENTERA en la tarjeta: 7,7 GB,
    carga en 16 s (MEDIDO en la RTX 5070 Ti). La carpeta puede ser la original (23,9 GB, se cuantiza al cargar) o la ya
    guardada en 4 bits (7,7 GB en disco, carga y contesta en 14 s; trae su quantization_config). Su procesador de imagen pide torchvision: llega por --libs con
    bitsandbytes. Sin grafo (esta hecho para las capas de la E4B): generate(), ~2,7 s por cuadro de a 4."""
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig
    if not torch.cuda.is_available():
        raise RuntimeError("la 12B va en 4 bits con bitsandbytes: pide una tarjeta NVIDIA")
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                           bnb_4bit_compute_dtype=dtype)
    proc = AutoProcessor.from_pretrained(ruta)
    modelo = AutoModelForImageTextToText.from_pretrained(ruta, dtype=dtype, quantization_config=q,
                                                         device_map={"": 0}).eval()
    if HILOS:
        torch.set_num_threads(HILOS)
    _g["ok"] = False
    _m.update(modelo=modelo, proc=proc, torch=torch, disp="cuda:0", dtype=dtype)
    _elegir_lote(torch, "cuda:0")


def _soltar():
    if _m["modelo"] is None:
        return
    torch = _m["torch"]
    _m.update(modelo=None, proc=None)
    _soltar_grafos()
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


def _chica():
    """(6-dic) True si la carpeta es Gemma 4 E2B (capas de 1536; la E4B, 2560). vision_ia le pregunta distinto."""
    if "chica" not in _m:
        try:
            with open(os.path.join(_m["ruta"], "config.json"), encoding="utf-8") as f:
                _m["chica"] = int((json.load(f).get("text_config") or {}).get("hidden_size") or 0) < 2000
        except (OSError, ValueError, TypeError, KeyError):
            _m["chica"] = False
    return _m["chica"]


def _memoria_gb():
    """(6-dic) Lo que Gemma ocupa de verdad en la tarjeta, en GB: en uso ahora, apartada por torch (lo que ve Windows) y
    el pico en uso. Va en /api/version para medir sin consolas."""
    torch = _m.get("torch")
    try:
        if torch is not None and torch.cuda.is_available():
            g = 2.0 ** 30
            return {"mem_en_uso": round(torch.cuda.memory_allocated() / g, 2),
                    "mem_apartada": round(torch.cuda.memory_reserved() / g, 2),
                    "mem_pico": round(torch.cuda.max_memory_allocated() / g, 2)}
    except Exception:
        pass
    return {}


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
                                  else "objetos {%s}" % ", ".join('"%s"' % c for c in it["properties"])
                                  if it.get("properties")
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
    # (8-dic noche, mejora 5) lo que la pregunta pesa en la memoria, a ojo: casillas de sus imágenes + su texto + lo
    # que puede escribir. El lote se arma por ESE peso (_obrero), no por un número fijo de preguntas
    # (mejora 3) options.image_tokens: casillas por imagen de ESTA pregunta (70, 140, 280, 560 o 1120; el modelo las
    # admite todas: Gemma4UnifiedImageProcessor.max_soft_tokens). Menos casillas = la pregunta pesa menos y caben más
    try:
        ci = int(opciones.get("image_tokens") or 0)
    except (TypeError, ValueError):
        ci = 0
    trabajo["casillas_img"] = ci if ci in CASILLAS_VALIDAS else 0
    trabajo["peso"] = sum((trabajo["casillas_img"] or CASILLAS_IMAGEN) * len(m.get("images") or []) +
                          len(m.get("content") or "") // 3 for m in todos) + trabajo["tokens"]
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
# (8-dic noche, mejora 5; MEDIDO con el banco de pruebas, herramientas/banco_ia.py) Con la IA GRANDE (12B en 4 bits,
# sin grafo) escribir una palabra cuesta casi lo mismo para 4 preguntas que para 12: lo que limita es la MEMORIA, y esa
# depende del largo de la pregunta. Un cuadro suelto (la revisión cuadro por cuadro) pesa ~1 000 casillas; una toma de
# principio a fin con 12 cuadros, ~5 000. Por eso el lote va por PESO: hasta FILAS_MAX preguntas mientras
# filas × la más larga quepa en PRESUPUESTO casillas. TRAILER_GEMMA_FILAS / TRAILER_GEMMA_PRESUPUESTO lo fijan;
# TRAILER_GEMMA_FILAS=0 = como antes (LOTE fijo).
# MEDIDO (8-dic 21:25, RTX de 16 GB, 42 cuadros sueltos de la boda del 27-nov, lote 4, sin desbordar): 172 ms por
# palabra escrita (cada paso descomprime el modelo entero de 4 bits: cuesta lo mismo para 1 fila que para 12), 79 pasos
# por lote, 1 050 casillas por pregunta de un cuadro y 0,445 MB de memoria por casilla y fila. Y con 4 tomas largas a la
# vez (12 cuadros cada una, ~5 000 casillas): 15,9 GB apartados de 16 y UN lote tardó 288 s solo en leer la pregunta.
CASILLAS_IMAGEN = 280            # casillas de una imagen (processor_config: max_soft_tokens)
CASILLAS_VALIDAS = (70, 140, 280, 560, 1120)
FILAS_MAX = 0                    # 0 = lote fijo (la E4B con su grafo); la grande lo pone al cargar (_elegir_lote)
PRESUPUESTO = 0                  # > 0: fijo (TRAILER_GEMMA_PRESUPUESTO); 0 con FILAS_MAX: según la memoria libre AHORA
MB_CASILLA = 0.48                # memoria por casilla y fila (medido 0,445 a 0,464: casi todo es lo que el modelo recuerda de cada casilla)
MARGEN_GB = 1.0                  # lo que se deja sin tocar de la tarjeta


def _presupuesto():
    """Casillas (filas × la pregunta más larga) que caben AHORA en la tarjeta sin desbordarla: lo libre de verdad (lo
    que dice el controlador, con lo de los demás programas e IAs ya descontado) más lo que torch tiene apartado sin
    usar. Con el modelo sin cargar aún, 4 preguntas de un cuadro."""
    if PRESUPUESTO:
        return PRESUPUESTO
    torch = _m.get("torch")
    try:
        if torch is not None and _m.get("modelo") is not None and str(_m.get("disp")).startswith("cuda"):
            libre = torch.cuda.mem_get_info()[0] + torch.cuda.memory_reserved() - torch.cuda.memory_allocated()
            return max(1200, int((libre / 2.0 ** 30 - MARGEN_GB) * 1024.0 / MB_CASILLA))
    except Exception:
        pass
    return 4 * 1400
# (4-dic, la persona: «aprovecha la cpu y gpu»; MEDIDO en la RTX 5070 Ti con los 44 pedidos reales del análisis, grafo
# de CUDA: lote 4 = 0,52 s por pedido, lote 8 = 0,36 s —30 % menos—, las mismas respuestas —0 de 44 campos distintos—
# y 1,2 GB más de memoria de video —pico 12,2 GB en vez de 11,0—) 8 a la vez si al cargar quedan LIBRE_LOTE_GRANDE_GB
# libres: el lote grande + el motor de CLIP (~2 GB, mira a la vez) + el oído (~1,7) + margen. (5-dic, MEDIDO en el
# análisis desde cero con 5,8: en la de 16 GB quedaba en 15,2-15,8 GB —al límite— y la revisión no fue más rápida:
# 0,73 s por cuadro) en la de 16 GB sigue en 4; las de 20 GB o más, 8. TRAILER_GEMMA_LOTE lo fija.
LOTE_GRANDE = 8
LIBRE_LOTE_GRANDE_GB = 8.0
# (6-dic, MEDIDO con la chica, E2B, en la de 16 GB, análisis desde cero: al cargar le quedan 9,9 GB libres y con 8 a la
# vez va más rápido —551 s en vez de 644— pero ocupa 10,2 GB y la tarjeta vuelve a 15,5 de 16; con 4 se queda en 7,8 y
# la tarjeta en 13 como mucho, casi siempre bajo 10) la chica está para NO llenar la tarjeta: 8 solo con 14 GB libres
LIBRE_LOTE_GRANDE_CHICA_GB = 14.0


def _elegir_lote(torch, disp):
    global LOTE
    fijo = os.environ.get("TRAILER_GEMMA_LOTE", "").strip()
    if fijo.isdigit() and int(fijo) > 0:
        LOTE = int(fijo)
        return
    libre = 0.0
    try:
        if str(disp).startswith("cuda"):
            libre = torch.cuda.mem_get_info()[0] / 2.0 ** 30
    except Exception:
        pass
    LOTE = LOTE_GRANDE if libre >= (LIBRE_LOTE_GRANDE_CHICA_GB if _chica() else LIBRE_LOTE_GRANDE_GB) else 4
    global FILAS_MAX, PRESUPUESTO
    filas = os.environ.get("TRAILER_GEMMA_FILAS", "").strip()
    if _unificada(_m.get("ruta") or "") and filas != "0" and os.environ.get("TRAILER_MEJORA_5", "1") != "0":
        presupuesto = os.environ.get("TRAILER_GEMMA_PRESUPUESTO", "").strip()
        PRESUPUESTO = int(presupuesto) if presupuesto.isdigit() else 0
        FILAS_MAX = int(filas) if filas.isdigit() else 12
        LOTE = FILAS_MAX                         # lo que el programa pregunta a la vez (vision_ia.a_la_vez)
    print("Gemma: %d preguntas juntas (%.1f GB libres al cargar)%s" % (
        LOTE, libre, "; por peso, lo que quepa en la memoria libre de cada momento" if FILAS_MAX else ""),
        file=sys.stderr, flush=True)


# (4-dic, la persona: «saca el máximo rendimiento y rapidez»; MEDIDO con torch.profiler en la RTX 5070 Ti, un cuadro, 52
# palabras: 5,5 s de PROCESADOR lanzando 208 916 tareas chiquitas a la tarjeta contra 1,1 s de trabajo de la tarjeta; 73 ms
# por palabra con la tarjeta al 25 %) ESCRIBIR va con un GRAFO DE CUDA: el paso de una palabra (las 42 capas, la cabeza y
# elegir la palabra) se graba UNA vez y luego se repite de un golpe. La lectura de la pregunta (imagen incluida, con su
# atención de ida y vuelta) sigue siendo la de transformers; lo que recuerda de ella pasa a una memoria fija (_CacheFija).
# Sin azar (temperatura 0) da la misma palabra que transformers; con azar, o si algo falla, va el generate() de siempre.
# TRAILER_GEMMA_GRAFOS=0 lo apaga. Sin triton: torch.compile no sirve aquí (recompila en cada palabra: probado).
GRAFOS = os.environ.get("TRAILER_GEMMA_GRAFOS", "1") != "0"
L_MAX, PASO_L = 2048, 256            # casillas de memoria (pregunta + respuesta), en tramos de 256 (un grafo por tramo)
_g = {"ok": GRAFOS, "fallos": 0, "error": "", "pasos": 0, "K": None, "V": None, "mf": None, "ms": None, "pool": None,
      "grafos": {}}


class _CacheFija:
    """Lo que Gemma recuerda (K/V de cada capa con memoria propia), en búferes FIJOS: update() escribe la palabra nueva
    en la casilla `slot` y devuelve la memoria entera (lo que no toca lo tapa la máscara)."""
    is_compileable = False

    def __init__(self, ks, vs, slot):
        self.ks, self.vs, self.slot = ks, vs, slot

    def update(self, k, v, layer_idx, *a, **kw):
        K, V = self.ks[layer_idx], self.vs[layer_idx]
        K.index_copy_(2, self.slot, k)
        V.index_copy_(2, self.slot, v)
        return K, V

    def get_seq_length(self, *a, **kw):
        return 0


class _Grafo:
    """El paso de UNA palabra para LOTE filas y L casillas, grabado como grafo de CUDA."""

    def __init__(self, L):
        torch, modelo = _m["torch"], _m["modelo"]
        lm = modelo.model.language_model
        cfg = lm.config
        self.L, self.lm, self.modelo, self.torch = L, lm, modelo, torch
        self.W = int(cfg.sliding_window or 0) or L
        disp = _m["disp"]
        self.ids = torch.zeros((LOTE, 1), dtype=torch.long, device=disp)
        self.ple = torch.zeros((LOTE, 1, cfg.num_hidden_layers, cfg.hidden_size_per_layer_input), dtype=_m["dtype"],
                               device=disp)
        self.slot = torch.zeros(1, dtype=torch.long, device=disp)
        self.nxt = torch.zeros(LOTE, dtype=torch.long, device=disp)
        self.ks = {i: K[:, :, :L] for i, K in _g["K"].items()}
        self.vs = {i: V[:, :, :L] for i, V in _g["V"].items()}
        self.mf, self.ms = _g["mf"][..., :L], _g["ms"][..., :L]
        self.cache = _CacheFija(self.ks, self.vs, self.slot)
        # grabar: una vuelta de calentamiento (en otra cola, como pide CUDA) y la grabacion, las dos en la ultima casilla
        self.slot.fill_(L - 1)
        s = torch.cuda.Stream()
        s.wait_stream(torch.cuda.current_stream())
        with torch.cuda.stream(s):
            self._paso()
        torch.cuda.current_stream().wait_stream(s)
        self.slot.fill_(L - 1)
        if _g["pool"] is None:
            _g["pool"] = torch.cuda.graph_pool_handle()
        g = torch.cuda.CUDAGraph()
        with torch.cuda.graph(g, pool=_g["pool"]):
            self._paso()
        self.grafo = g

    def _paso(self):
        torch, s = self.torch, self.slot
        self.mf.index_fill_(3, s, True)
        self.ms.index_fill_(3, s, True)
        self.ms.index_fill_(3, torch.where(s >= self.W, s - self.W, torch.full_like(s, self.L - 1)), False)
        emb = self.lm.embed_tokens(self.ids)
        sal = self.lm(inputs_embeds=emb, per_layer_inputs=self.ple, position_ids=s.view(1, 1).expand(LOTE, 1),
                      attention_mask={"full_attention": self.mf, "sliding_attention": self.ms}, cache=self.cache,
                      use_cache=True)
        logits = self.modelo.lm_head(sal.last_hidden_state[:, -1])
        self.nxt.copy_(logits.argmax(-1))
        self.ids.copy_(self.nxt.view(LOTE, 1))
        s.add_(1)

    def cargar(self, cache, mascara, n, primero):
        """Deja en la memoria fija lo que transformers recordó de la pregunta (n casillas) y la primera palabra."""
        torch = self.torch
        B = primero.shape[0]
        for i in self.ks:
            capa = cache.layers[i]
            k, v = capa.keys, capa.values
            kn = k.shape[2]
            self.ks[i][:B, :, n - kn:n].copy_(k)
            self.vs[i][:B, :, n - kn:n].copy_(v)
        val = (mascara.bool() if mascara is not None
               else torch.ones((B, n), dtype=torch.bool, device=primero.device))
        self.mf.zero_()
        self.ms.zero_()
        self.mf[:B, 0, 0, :n] = val
        d = max(0, n - self.W + 1)
        self.ms[:B, 0, 0, d:n] = val[:, d:]
        self.slot.fill_(n)
        self.ids[:B, 0] = primero

    def palabra(self, ids_cpu):
        """Un paso: la tabla por capa de las palabras actuales (en la RAM) y el grafo. Devuelve la palabra nueva."""
        B = ids_cpu.shape[0]
        self.ple[:B].copy_(self.lm.get_per_layer_inputs(ids_cpu.view(B, 1), None))
        self.grafo.replay()
        return self.nxt[:B]


def _grafo_para(L, cache):
    torch, lm = _m["torch"], _m["modelo"].model.language_model
    if _g["K"] is None:                          # la memoria fija, una vez, del tamaño de lo que recordó transformers
        hasta = int(lm.first_kv_shared_layer_idx)
        _g["K"], _g["V"] = {}, {}
        for i in range(hasta):
            k = cache.layers[i].keys
            _g["K"][i] = torch.zeros((LOTE, k.shape[1], L_MAX, k.shape[3]), dtype=k.dtype, device=k.device)
            _g["V"][i] = torch.zeros((LOTE, k.shape[1], L_MAX, k.shape[3]), dtype=k.dtype, device=k.device)
        _g["mf"] = torch.zeros((LOTE, 1, 1, L_MAX), dtype=torch.bool, device=k.device)
        _g["ms"] = torch.zeros((LOTE, 1, 1, L_MAX), dtype=torch.bool, device=k.device)
    if L not in _g["grafos"]:
        _g["grafos"][L] = _Grafo(L)
        print("Gemma: grafo grabado para %d casillas" % L, file=sys.stderr, flush=True)
    return _g["grafos"][L]


def _soltar_grafos():
    _g.update(K=None, V=None, mf=None, ms=None, pool=None, grafos={})


def _generar_grafo(trabajos, ent):
    """El lote con el grafo. False si no se puede (y va generate())."""
    torch, proc, modelo = _m["torch"], _m["proc"], _m["modelo"]
    if not (_g["ok"] and _m["disp"] == "cuda:0" and BITS != 4 and len(trabajos) <= LOTE):
        return False
    n = int(ent["input_ids"].shape[1])
    nuevos = max(t["tokens"] for t in trabajos)
    L = -(-(n + nuevos + 1) // PASO_L) * PASO_L
    if L > L_MAX:
        return False
    fin = modelo.generation_config.eos_token_id
    fin = set(fin if isinstance(fin, (list, tuple)) else [fin])
    with torch.inference_mode():
        sal = modelo(**ent, use_cache=True, logits_to_keep=1)
        cache = getattr(sal, "cache", None) or getattr(sal, "past_key_values", None)
        primero = sal.logits[:, -1].argmax(-1)
        G = _grafo_para(L, cache)
        G.cargar(cache, ent.get("attention_mask"), n, primero)
        del sal, cache
        B = len(trabajos)
        palabras, vivos = [[] for _ in range(B)], [True] * B
        ids = primero.to("cpu")
        for paso in range(nuevos):
            for b in range(B):
                if vivos[b]:
                    p = int(ids[b])
                    if p in fin:
                        vivos[b] = False
                    else:
                        palabras[b].append(p)
            if not any(vivos) or paso == nuevos - 1:
                break
            ids = G.palabra(ids).to("cpu")
            _g["pasos"] += 1
    for t, p in zip(trabajos, palabras):
        t["texto"] = proc.decode(p, skip_special_tokens=True)
        if not t["texto"].lstrip().startswith("{"):      # (4-dic) para averiguar respuestas rotas (va a gemma.log)
            print("Gemma grafo: respuesta rara (n=%d B=%d L=%d pasos=%d): %r" % (n, B, L, len(p), t["texto"][:200]),
                  file=sys.stderr, flush=True)
    return True


def _generar(trabajos):
    torch, proc, modelo, disp = _m["torch"], _m["proc"], _m["modelo"], _m["disp"]
    uno = len(trabajos) == 1
    proc.tokenizer.padding_side = "left"
    ip, ci = getattr(proc, "image_processor", None), trabajos[0].get("casillas_img") or 0
    de_fabrica = getattr(ip, "max_soft_tokens", None)
    if ci and de_fabrica:
        ip.max_soft_tokens = ci
    try:
        ent = proc.apply_chat_template(trabajos[0]["mensajes"] if uno else [t["mensajes"] for t in trabajos],
                                       add_generation_prompt=True, tokenize=True, return_dict=True,
                                       return_tensors="pt", **({} if uno else {"padding": True}))
    finally:
        if ci and de_fabrica:
            ip.max_soft_tokens = de_fabrica
    ent = {k: (v.to(disp) if hasattr(v, "to") else v) for k, v in ent.items()}
    if "pixel_values" in ent:
        ent["pixel_values"] = ent["pixel_values"].to(_m["dtype"])
    extra = {"do_sample": False}
    if uno and trabajos[0]["temperatura"] > 0:
        if trabajos[0]["semilla"] is not None:
            torch.manual_seed(int(trabajos[0]["semilla"]))
        extra = {"do_sample": True, "temperature": trabajos[0]["temperatura"]}
    elif _g["ok"]:
        try:
            if _generar_grafo(trabajos, ent):
                return
        except Exception as ex:                  # sigue con generate(); dos fallos y el grafo se apaga
            _g["fallos"] += 1
            _g["error"] = ("%s: %s" % (type(ex).__name__, ex))[:300]
            if _g["fallos"] >= 2:
                _g["ok"] = False
                _soltar_grafos()
            print("Gemma: el grafo falló (%s); va generate()." % _g["error"], file=sys.stderr, flush=True)
    # (8-dic noche, mejora 95: medir antes de tocar) cuánto se va en LEER la pregunta (imágenes incluidas) y cuánto en
    # ESCRIBIR la respuesta, palabra a palabra: sale en /api/version (t_leer, t_escribir, pasos, casillas)
    t_a, marca = time.time(), {"t1": None, "pasos": 0}
    base_mem = 0
    try:                                         # lo que ESTE lote pide de memoria, para calibrar el presupuesto
        if str(disp).startswith("cuda"):
            base_mem = torch.cuda.memory_allocated()
            torch.cuda.reset_peak_memory_stats()
    except Exception:
        pass

    def _marca(ids, puntos):
        if marca["t1"] is None:
            marca["t1"] = time.time()
        marca["pasos"] += 1
        return puntos
    try:
        from transformers import LogitsProcessorList
        extra = dict(extra, logits_processor=LogitsProcessorList([_marca]))
    except Exception:
        pass
    with torch.inference_mode():
        sal = modelo.generate(**ent, max_new_tokens=max(t["tokens"] for t in trabajos), **extra)
    n = ent["input_ids"].shape[1]
    t_b = time.time()
    _cuenta["t_leer"] = round(_cuenta.get("t_leer", 0.0) + (marca["t1"] or t_b) - t_a, 3)
    _cuenta["t_escribir"] = round(_cuenta.get("t_escribir", 0.0) + t_b - (marca["t1"] or t_b), 3)
    _cuenta["pasos"] = _cuenta.get("pasos", 0) + marca["pasos"]
    _cuenta["casillas"] = _cuenta.get("casillas", 0) + int(n) * len(trabajos)
    _cuenta["lotes"] = _cuenta.get("lotes", 0) + 1
    _cuenta["filas_mayor"] = max(_cuenta.get("filas_mayor", 0), len(trabajos))
    try:
        if str(disp).startswith("cuda"):
            pico = torch.cuda.max_memory_allocated()
            cas = len(trabajos) * (int(n) + marca["pasos"])
            _cuenta["mb_casilla"] = round(max(_cuenta.get("mb_casilla", 0.0), (pico - base_mem) / 2.0 ** 20 / max(1, cas)), 3)
            _cuenta["pico_gb"] = round(max(_cuenta.get("pico_gb", 0.0), pico / 2.0 ** 30), 2)
            _cuenta["lote_mayor"] = max(_cuenta.get("lote_mayor", 0), cas)
    except Exception:
        pass
    for t, s in zip(trabajos, sal):
        t["texto"] = proc.decode(s[n:], skip_special_tokens=True)


_apartado = []                   # la pregunta que no cupo en el lote anterior: abre el siguiente


def _devolver():
    """(8-dic noche, VISTO con la 12B: 15,9 GB apartados de 16 con 12,3 en uso, y la tarjeta desbordada va varias
    veces más lenta) lo que torch apartó para un lote y ya no usa se devuelve a la tarjeta al terminar el lote. Solo
    con la grande (la E4B escribe con búferes fijos)."""
    torch = _m.get("torch")
    try:
        if torch is not None and FILAS_MAX and str(_m.get("disp")).startswith("cuda") and                 torch.cuda.memory_reserved() - torch.cuda.memory_allocated() > 2 ** 30:
            torch.cuda.empty_cache()
            _cuenta["devueltas"] = _cuenta.get("devueltas", 0) + 1
    except Exception:
        pass


def _obrero():
    while True:
        lote = [_apartado.pop() if _apartado else _cola.get()]
        if lote[0]["temperatura"] <= 0:
            limite = time.time() + (0.08 if FILAS_MAX else 0.03)
            largo = lote[0].get("peso") or 0
            cabe = _presupuesto() if FILAS_MAX else 0
            while len(lote) < (FILAS_MAX or LOTE):
                try:
                    t = _cola.get(timeout=max(0.0, limite - time.time()))
                except queue.Empty:
                    break
                if t["temperatura"] > 0:
                    _cola.put(t)
                    break
                # por peso: todas las filas se rellenan hasta la más larga; y un lote, un solo tamaño de imagen
                if FILAS_MAX and ((len(lote) + 1) * max(largo, t.get("peso") or 0) > cabe or
                                  (t.get("casillas_img") or 0) != (lote[0].get("casillas_img") or 0)):
                    _apartado.append(t)
                    break
                largo = max(largo, t.get("peso") or 0)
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
                    traceback.print_exc()
                    for t in lote:                       # el lote no entro (imagenes muy distintas, memoria): una por una
                        try:
                            _generar([t])
                        except Exception as ex:
                            t["error"] = ex
            except Exception as ex:
                for t in lote:
                    if t["texto"] is None and t["error"] is None:
                        t["error"] = ex
            _devolver()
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


def _atencion():
    """Con qué hace la atención el modelo cargado (sdpa, eager, flash…): para medir (mejora 15)."""
    try:
        c = _m["modelo"].config
        return str(getattr(c, "_attn_implementation", None) or getattr(getattr(c, "text_config", None),
                                                                      "_attn_implementation", None) or "")
    except Exception:
        return ""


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
            self._responder(dict(_cuenta, version=VERSION, grafo=_g["ok"], grafo_pasos=_g["pasos"],
                                 grafo_error=_g["error"], lote=LOTE, cargado=_m["modelo"] is not None, chica=_chica(),
                                 filas_max=FILAS_MAX, presupuesto=_presupuesto() if FILAS_MAX else 0,
                                 atencion=_atencion(),
                                 grande=_unificada(_m.get("ruta") or ""),
                                 **_memoria_gb()))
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
        elif CIERRE_S > 0 and _m["modelo"] is None and time.time() - _m["ultimo"] > CIERRE_S and _cola.empty() \
                and not _apartado and _candado.acquire(blocking=False):
            print("Gemma: %d min sin preguntas y sin modelo cargado: el servidor se cierra (se abre solo cuando haga "
                  "falta)." % (CIERRE_S // 60), file=sys.stderr, flush=True)
            os._exit(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=11440)
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--libs", default="")
    ap.add_argument("--padre", type=int, default=0)
    a = ap.parse_args()
    _gpu_abajo()
    try:
        import faulthandler                      # (4-dic) si se cae en C (CUDA), la pila queda en gemma.log
        faulthandler.enable()
    except Exception:
        pass
    if a.libs:
        sys.path.extend(x for x in a.libs.split(os.pathsep) if x)  # al final: manda el motor; de aqui Pillow (y bitsandbytes, torchvision)
    import PIL.Image                             # noqa: F401  (si falta, que falle ya: vision_ia la instala y reintenta)
    _m["ruta"] = a.modelo
    threading.Thread(target=_vigia, args=(a.padre,), daemon=True).start()
    threading.Thread(target=_obrero, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", a.puerto), Pedido).serve_forever()


if __name__ == "__main__":
    main()

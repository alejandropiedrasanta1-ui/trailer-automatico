# -*- coding: utf-8 -*-
"""
motor_clip.py - CLIP ViT-L/14 en la GPU para ia_tomas.py (30-nov). NO corre dentro del programa: lo arranca ia_tomas con
el Python de CineCaptions (motor_qwen: torch + CUDA; aqui no hay torch), como servidor_gemma.

Habla por lineas JSON (stdin -> stdout):
    {"imgs": ["<jpeg en base64>", ...]}  ->  {"emb": ["<768 float16 en base64>", ...], "nota": [1-10, ...]}
                                             (huella de cada imagen, largo 1, y su belleza segun LAION)
    {"textos": ["a bride ...", ...]}      ->  {"emb": [...]}                               (huella de cada texto, largo 1)
    {"xclip": [[8 jpg en base64], ...], "textos": [...], "lote": 1, "sin_sig": 1} -> {"probs": [[...]], "n": cuántas IA}
                                             (acciones.py; lote: todas las ventanas en una pasada, mejora 2562)
    {"textos2": ["a bride ...", ...]}     ->  {"emb": [...], "escala", "sesgo"}  (1.9.28) con SigLIP 2 (--siglip)
    {"voces": ["<audio 16 kHz float32 en base64>", ...]} -> {"emb": [...]}  (1.9.28) huella de voz de cada trozo con
                                             WavLM x-vector (--wavlm; se carga la primera vez que se pide)
    {"fin": 1}                            ->  se apaga (y suelta la GPU)
(1.9.28) Con --siglip <snapshot> carga tambien SigLIP 2 (google/siglip2-base-patch16-224, Apache 2.0) y cada pedido de
«imgs» devuelve ademas "emb2" (su huella de cada imagen): los momentos clave y la calidad salen de SigLIP 2, que entiende
mejor el texto (probabilidad propia por frase: sigmoide(escala x coseno + sesgo)).
(31-dic, mejora 3306) Con --gigante y --bigg, un pedido de «imgs» con "juntas": 1 devuelve ademas "emb5": SigLIP 2 gigante y CLIP bigG
juntas en una huella de 2816 (peso_juntas: el coseno por ESCALA_JUNTAS es la media de lo que dice cada una). Solo se cargan sus partes
que MIRAN, la primera vez que se piden; sus frases van ya calculadas (recursos/modelos/frases_juntas.npz). {"suelta_juntas": 1} las saca
de la tarjeta.
Se apaga solo si el programa que lo arranco ya no existe (--padre).

    python motor_clip.py --modelo <carpeta del snapshot> --libs <carpeta con PIL> --padre <pid>
"""
import argparse
import base64
import io
import json
import os
import sys
import threading
import time

# (24-dic, VISTO: CineCaptions actualizó a transformers 5.27 el Python que comparten los dos programas y desde entonces NINGÚN
# from_pretrained cargaba: «Kernels are not available. Please install…» —ni CLIP, ni SigLIP, ni las acciones, ni Florence, ni
# DINO; el análisis seguía «sin la IA de las tomas» y no decía por qué—) esa versión quiere traer sus núcleos de internet: sin
# ellos. Se lee al importar transformers, así que va antes que nada; con las versiones de antes no hace nada
os.environ.setdefault("USE_HUB_KERNELS", "0")
# (25-dic) el motor que viene con el instalador trae torchvision (lo piden las personas enteras), y con él transformers prepara las imágenes de
# otra manera: la misma foto daba una huella un poco distinta (parecido 0,9991) de la ya guardada. Sin verlo, la prepara como siempre (1,0000)
sys.modules.setdefault("torchvision", None)


def _vigilar_padre(pid):
    import ctypes
    while True:
        time.sleep(5)
        try:
            if os.name == "nt":
                h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
                vivo = False
                if h:
                    codigo = ctypes.c_ulong()
                    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(codigo))
                    ctypes.windll.kernel32.CloseHandle(h)
                    vivo = codigo.value == 259           # STILL_ACTIVE
            else:
                os.kill(pid, 0)
                vivo = True
        except Exception:
            vivo = False
        if not vivo:
            os._exit(0)


def _tensor(f):
    """transformers nuevos devuelven una salida con pooler_output en vez del tensor."""
    import torch
    if f is None or torch.is_tensor(f):
        return f
    for campo in ("image_embeds", "text_embeds", "pooler_output"):
        if getattr(f, campo, None) is not None:
            return getattr(f, campo)
    return f


ESCALAS_JUNTAS = (108.1875, 100.0)        # la escala (logit_scale) de SigLIP 2 gigante y la de CLIP bigG


def peso_juntas(k):
    """Lo que pesa cada una (0 la gigante, 1 bigG) en la huella junta, de largo 1."""
    return (ESCALAS_JUNTAS[k] / sum(ESCALAS_JUNTAS)) ** 0.5


def textos_de(m, p, frases, clip):
    """La huella de texto de unas frases, como la pide este motor (CLIP o SigLIP)."""
    e = p(text=list(frases), return_tensors="pt", padding=True, truncation=True) if clip else \
        p(text=[t.lower() for t in frases], return_tensors="pt", padding="max_length", max_length=64, truncation=True)
    return _tensor(m.get_text_features(**e))


def _vista(m, clip=True):
    """La parte de imagen de CLIP (o de SigLIP) como un solo modulo, pixeles -> huella, para pasarla a ONNX."""
    import torch

    class Vista(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.m = m

        def forward(self, px):
            if clip:
                return self.m.visual_projection(self.m.vision_model(pixel_values=px).pooler_output)
            return _tensor(self.m.get_image_features(pixel_values=px))
    return Vista().eval()


def _onnx(nombre, modulo, ejemplo, carpeta, hilos=0, otra=True):
    """(3-dic, la persona: «optimizaciones para computadoras de bajos recursos») sin NVIDIA, la huella de imagen va por
    ONNX Runtime: con DirectML usa la tarjeta que haya (Intel, AMD, NVIDIA sin CUDA) y si no, el procesador.
    MEDIDO CLIP L/14 en esta PC (cuadros de 336 px): torch en el procesador 0,56 s por cuadro, ONNX en el procesador
    0,38, ONNX con DirectML 0,027; la huella sale igual (coseno 1,0000). El .onnx se exporta UNA vez a carpeta.
    -> (funcion(pixeles) -> huella, proveedor) o None si no hay onnxruntime o algo falla (sigue torch)."""
    import torch
    try:
        import onnxruntime as ort
        ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema
    except ImportError:
        return None
    ruta = os.path.join(carpeta, nombre + ".onnx")
    recien = False
    try:
        os.makedirs(carpeta, exist_ok=True)
        if not os.path.isfile(ruta):
            tmp = os.path.join(carpeta, nombre + ".parte.onnx")
            with torch.inference_mode():
                torch.onnx.export(modulo, (ejemplo,), tmp, input_names=["px"], output_names=["emb"],
                                  dynamic_axes={"px": {0: "n"}, "emb": {0: "n"}}, opset_version=17, dynamo=False)
            os.replace(tmp, ruta)
            recien = True
        provs = ["CPUExecutionProvider"]
        # (22-dic, MEDIDO: 16 de 16 veces, con la tarjeta libre) con CUDA_VISIBLE_DEVICES=-1 el controlador de NVIDIA
        # (nvcuda64.dll) se cae al crear una sesión de DirectML y se lleva el proceso: entonces, el procesador
        if os.name == "nt" and os.environ.get("TRAILER_DML") != "0" and \
                os.environ.get("CUDA_VISIBLE_DEVICES", "").strip() != "-1" and \
                "DmlExecutionProvider" in ort.get_available_providers():
            provs.insert(0, "DmlExecutionProvider")
        so = ort.SessionOptions()
        so.enable_mem_pattern = False                   # DirectML lo pide
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        if hilos:
            so.intra_op_num_threads = hilos
        s = ort.InferenceSession(ruta, so, providers=provs)

        def correr(px):
            return torch.from_numpy(s.run(None, {"px": px.float().cpu().numpy()})[0])
        # lo que salga tiene que ser lo MISMO que con torch (si no, la huella no se compara con las guardadas)
        with torch.inference_mode():
            ref = modulo(ejemplo).float()
        cos = torch.nn.functional.cosine_similarity(correr(ejemplo), ref, dim=-1).min()
        if float(cos) < 0.999:
            raise RuntimeError("ONNX no da lo mismo (coseno %.4f)" % float(cos))
        return correr, s.get_providers()[0]
    except Exception:
        # (4-dic) el .onnx guardado no sirvio (otro modelo en la misma carpeta, o roto): se hace de nuevo UNA vez
        if otra and not recien and os.path.isfile(ruta):
            try:
                os.remove(ruta)
            except OSError:
                return None
            return _onnx(nombre, modulo, ejemplo, carpeta, hilos, otra=False)
        return None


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--libs", default="")
    ap.add_argument("--estetica", default="")
    ap.add_argument("--padre", type=int, default=0)
    ap.add_argument("--siglip", default="")
    ap.add_argument("--wavlm", default="")
    ap.add_argument("--xclip2", default="")           # (16-dic, mejora 2303) X-CLIP grande, junto con la base
    ap.add_argument("--dino3", default="")            # (17-dic, mejora 2355) DINOv3 grande (DINOv2 ya no se pasa)
    ap.add_argument("--dino", default="")             # (16-dic, mejora 2304) DINOv2: mismo sitio y ángulo
    ap.add_argument("--xclip_sin_base", action="store_true")   # (17-dic, mejora 2331) sin la base, la grande sola
    # (17-dic, mejora 2356) las acciones con la MEZCLA de X-CLIP grande, VideoPrism LvT grande y SigLIP 2 grande
    ap.add_argument("--videoprism", default="")
    ap.add_argument("--mezcla_acciones", action="store_true")
    ap.add_argument("--solo_acciones", action="store_true")    # (22-dic, mejora 2567) CLIP y SigLIP 2, solo si los piden
    ap.add_argument("--gigante", default="")          # (31-dic, mejora 3306) SigLIP 2 gigante y CLIP bigG, juntas
    ap.add_argument("--bigg", default="")
    ap.add_argument("--florence", default="")         # (17-dic, mejora 2329) Florence-2 de DATOS/ia (ia_propia)
    ap.add_argument("--cpu", action="store_true")     # (30-nov) tarjetas de menos de 2,5 GB: CLIP en el procesador
    ap.add_argument("--onnx", default="")              # (3-dic) carpeta de los .onnx (sin NVIDIA: ONNX Runtime)
    a = ap.parse_args()
    _gpu_abajo()
    if a.libs:
        sys.path.insert(0, a.libs)
    if a.padre:
        threading.Thread(target=_vigilar_padre, args=(a.padre,), daemon=True).start()
    import numpy as np
    import torch
    from PIL import Image
    disp = "cuda" if torch.cuda.is_available() and not a.cpu else "cpu"
    tipo = torch.float16 if disp == "cuda" else torch.float32
    if disp == "cpu" and os.environ.get("TRAILER_HILOS_IA", "").isdigit():
        torch.set_num_threads(int(os.environ["TRAILER_HILOS_IA"]))   # (3-dic) liviano: la mitad de los nucleos
    modelo = proc = capas = sig = sig_proc = None

    def cargar_vista():
        """CLIP (con la belleza de LAION) y SigLIP 2, una vez: al encender o, con --solo_acciones (mejora 2567), la
        primera vez que alguien los pide."""
        nonlocal modelo, proc, capas, sig, sig_proc
        if modelo is not None:
            return
        from transformers import CLIPModel, CLIPProcessor
        mod = CLIPModel.from_pretrained(a.modelo, dtype=tipo).to(disp).eval()
        proc = CLIPProcessor.from_pretrained(a.modelo)
        if a.estetica and os.path.isfile(a.estetica):
            # predictor de estetica de LAION (improved-aesthetic-predictor, sac+logos+ava1-l14-linearMSE): 5 lineales
            # seguidas SIN activaciones (los Dropout no cuentan al predecir) sobre la huella de CLIP L/14 de largo 1
            sd = torch.load(a.estetica, map_location="cpu")
            capas = [(sd["layers.%d.weight" % k].float().to(disp), sd["layers.%d.bias" % k].float().to(disp))
                     for k in (0, 2, 4, 6, 7)]
        if a.siglip and os.path.isdir(a.siglip):
            try:
                from transformers import AutoModel, AutoProcessor
                sig = AutoModel.from_pretrained(a.siglip, dtype=tipo).to(disp).eval()
                sig_proc = AutoProcessor.from_pretrained(a.siglip)
            except Exception:
                sig = sig_proc = None
        modelo = mod
    perezoso = a.solo_acciones and disp == "cuda"
    if not perezoso:
        cargar_vista()
    voz = {"m": None, "fe": None}
    flo = {"m": None, "p": None}
    xc = {"m": None, "p": None, "textos": None, "emb": None}
    xg = {"m": None, "ent": None, "textos": None, "falla": False}
    dn = {"m": None, "falla": False}
    dn3 = {"m": None, "falla": False}         # (mejora 2355)
    vp = {"m": None, "tok": None, "textos": None, "t": None, "falla": False}     # (mejora 2356) VideoPrism
    sa = {"textos": None, "t": None, "falla": False}                            # (mejora 2356) SigLIP en las acciones
    ju = {"g": None, "b": None, "pg": None, "falla": False}                    # (mejora 3306) las dos gigantes juntas
    # (mejoras 2562 y 2564) los hilos que abren los JPG; falla / falla_imgs: por qué dejó de ir por tandas (como antes)
    pozo = {"p": None, "falla": False, "falla_imgs": False}
    # (6-dic, la persona: «optimiza los modelos para que no gasten tanto… para laptops»; MEDIDO en el modo liviano: este
    # motor llegaba a 4,1 GB de video en el «detalle» con Florence-2 y X-CLIP cargados a la vez más lo que torch aparta y
    # no devuelve: no cabe en una tarjeta de 4 GB) TRAILER_VRAM_AHORRO=1 (lo pone rendimiento.aplicar con menos de 8 GB
    # de video): Florence-2 y X-CLIP nunca a la vez (el que no se usa se suelta) y tras cada pedido se devuelve a la
    # tarjeta lo apartado que ya no se usa
    ahorro = os.environ.get("TRAILER_VRAM_AHORRO") == "1" and disp == "cuda"

    def vaciar():
        if disp == "cuda":
            import gc
            gc.collect()
            torch.cuda.empty_cache()

    def cargar_xclip():
        """X-CLIP en xc (la base, o la grande sola): se carga la 1.a vez."""
        if ahorro and flo["m"] is not None:
            flo["m"] = flo["p"] = None
            vaciar()
        if xc["m"] is None:
            import glob
            from transformers import XCLIPModel, XCLIPProcessor
            hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
                os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
            snaps = sorted(glob.glob(os.path.join(hub, "models--microsoft--xclip-base-patch32", "snapshots", "*")),
                           key=os.path.getmtime, reverse=True)
            # (17-dic, mejora 2331) la base solo existe si quedó en la caché de Hugging Face (el programa no la baja):
            # en una PC nueva, la grande —que sí baja, con su preprocesador— mira sola (acierta lo mismo, 28/60)
            if not snaps and a.xclip_sin_base and a.xclip2 and \
                    os.path.isfile(os.path.join(a.xclip2, "preprocessor_config.json")):
                snaps, xc["grande"] = [a.xclip2], True
            # (17-dic, mejora 2356; la persona: «usa los mejores modelos y grandes») con la mezcla, la grande SIEMPRE (la
            # base fuera aunque esté en la caché)
            if a.mezcla_acciones and a.xclip2 and os.path.isfile(os.path.join(a.xclip2, "preprocessor_config.json")):
                snaps, xc["grande"] = [a.xclip2], True
            if not snaps:
                raise RuntimeError("sin X-CLIP")
            xc["m"] = XCLIPModel.from_pretrained(snaps[0], dtype=tipo).to(disp).eval()
            xc["p"] = XCLIPProcessor.from_pretrained(snaps[0])

    def acciones(ventanas, textos, con_sig=True):
        """(1-dic) X-CLIP (acciones.py): ([[prob por texto]] de cada ventana de 8 cuadros (jpg b64), cuántas IA miraron).
        con_sig=False (mejora 2561): sin SigLIP 2, que ya vio esos segundos (su voz la suma acciones.py)."""
        cargar_xclip()
        n = 1
        if xc["textos"] != textos:
            ent = xc["p"](text=textos, return_tensors="pt", padding=True)
            xc["textos"], xc["ent"] = textos, {k: v.to(disp) for k, v in ent.items()}
        out = []
        for v in ventanas:
            cuadros = [np.asarray(Image.open(io.BytesIO(base64.b64decode(x))).convert("RGB")) for x in v]
            pv = xc["p"](videos=[cuadros], return_tensors="pt")["pixel_values"].to(disp, tipo)
            r = xc["m"](pixel_values=pv, **xc["ent"])
            pr = r.logits_per_video.softmax(dim=-1)[0].float()
            g = None if xc.get("grande") else grande(pv, textos)     # (la grande ya es la que mira)
            if g is not None:
                pr = (pr + g) / 2
            if a.mezcla_acciones:                # (mejora 2356) + VideoPrism y SigLIP 2, la media de los que haya
                ims = [Image.fromarray(c) for c in cuadros]
                otras = [x for x in (prisma(ims, textos), siglip_acc(ims, textos) if con_sig else None) if x is not None]
                if otras:
                    pr = (pr + sum(x.to(pr.device) for x in otras)) / (1 + len(otras))
                n = 1 + len(otras)
            out.append([round(float(x), 4) for x in pr.cpu()])
        return out, n

    def xclip_lote(st, px, n, textos):
        """(mejora 2562) XCLIPModel.forward por partes, con el texto ya hecho: st = xc o xg, px = (n x cuadros) x 3 x 224 x
        224 normalizado -> [n x textos] probabilidades."""
        m = st["m"]
        if st.get("lote_t") is None or st.get("lote_de") != textos:
            st["lote_t"], st["lote_de"] = m.text_projection(m.text_model(**st["ent"])[1]), textos
        vo = m.vision_model(pixel_values=px)
        ve = m.mit(m.visual_projection(vo[1]).view(n, len(px) // n, -1))[1]
        im = (m.prompts_visual_layernorm(vo[0][:, 1:, :]) @ m.prompts_visual_projection).view(
            n, len(px) // n, -1, ve.shape[-1]).mean(dim=1)
        t = st["lote_t"].unsqueeze(0).expand(n, -1, -1)
        t = t + m.prompts_generator(t, im)
        ve = ve / ve.norm(p=2, dim=-1, keepdim=True)
        t = t / t.norm(p=2, dim=-1, keepdim=True)
        return torch.einsum("bd,bkd->bk", ve, m.logit_scale.exp() * t).softmax(dim=-1).float()

    def acciones_lote(ventanas, textos, con_sig=True):
        """(22-dic, mejora 2562) Lo mismo que acciones(), con TODAS las ventanas del pedido en una pasada: los JPG se abren
        en varios hilos, suben UNA vez a la tarjeta y ahí se achican y normalizan para cada IA (antes, tres veces en el
        procesador), y el texto de X-CLIP se calcula una sola vez (antes, en cada ventana)."""
        cargar_xclip()
        if xc["textos"] != textos:
            ent = xc["p"](text=textos, return_tensors="pt", padding=True)
            xc["textos"], xc["ent"] = textos, {k: v.to(disp) for k, v in ent.items()}
        n, c = len(ventanas), len(ventanas[0])
        if pozo["p"] is None:
            from concurrent.futures import ThreadPoolExecutor
            pozo["p"] = ThreadPoolExecutor(4, thread_name_prefix="jpg")
        cu = list(pozo["p"].map(lambda x: np.asarray(Image.open(io.BytesIO(base64.b64decode(x))).convert("RGB")),
                                [x for v in ventanas for x in v]))
        px = torch.from_numpy(np.stack(cu)).to(disp).permute(0, 3, 1, 2).float()

        def a_lado(lado, modo="bilinear"):          # como PIL: con suavizado y a enteros de 0 a 255
            if px.shape[-2:] == (lado, lado):
                return px / 255.0
            return torch.nn.functional.interpolate(px, size=(lado, lado), mode=modo, antialias=True,
                                                   align_corners=False).round().clamp(0, 255) / 255.0
        media = torch.tensor([0.485, 0.456, 0.406], device=disp).view(1, 3, 1, 1)
        desv = torch.tensor([0.229, 0.224, 0.225], device=disp).view(1, 3, 1, 1)
        x224 = ((a_lado(224) - media) / desv).to(tipo)
        pr = xclip_lote(xc, x224, n, textos)
        if not xc.get("grande") and cargar_grande(textos):          # la base y la grande, la media de las dos
            pr = (pr + xclip_lote(xg, x224, n, textos)) / 2
        cuantas = 1
        if a.mezcla_acciones:
            otras = []
            if cargar_prisma(textos):
                v = vp["m"].get_video_features(pixel_values_videos=a_lado(288, "bicubic").view(n, c, 3, 288, 288).to(
                    torch.bfloat16 if disp == "cuda" else torch.float32))
                v = torch.nn.functional.normalize(v.pooler_output.float().reshape(n, -1), dim=-1)
                otras.append((v @ vp["t"].T / 0.01).softmax(dim=-1))
            if con_sig:
                sg = [siglip_acc([Image.fromarray(x) for x in cu[k * c:k * c + c]], textos) for k in range(n)]
                if all(x is not None for x in sg):
                    otras.append(torch.stack(sg))
            if otras:
                pr = (pr + sum(x.to(pr.device) for x in otras)) / (1 + len(otras))
            cuantas += len(otras)
        return [[round(float(x), 4) for x in f] for f in pr.cpu()], cuantas

    def prisma(ims, textos):
        """(17-dic, mejora 2356) Probabilidades de VideoPrism LvT grande (google/videoprism-lvt-large-f8r288, Apache 2.0,
        2,3 GB; en bfloat16 1,9 GB) para la ventana de 8 cuadros, o None. MEDIDO en 27 ventanas de 4 s del XV 13-dic
        etiquetadas a ojo (las 14 ACCIONES): X-CLIP grande sola 15/27 (seguras >= 0,45: 13 de 21 bien), VideoPrism 15/27,
        SigLIP 2 grande cuadro a cuadro 18/27, PE-Core L 17/27, X-CLIP grande de 16 cuadros y la de Kinetics-600 11/27;
        la MEDIA de X-CLIP grande + VideoPrism + SigLIP 2: 20/27 y seguras 16 de 21 bien. Entrada 8 x 288 sin
        normalizar (0..1), como su processor_config; el texto tal cual (con «a video of» no mejora)."""
        try:
            if not cargar_prisma(textos):
                return None
            px = np.stack([np.asarray(im.resize((288, 288), Image.BICUBIC), np.float32) / 255.0 for im in ims])
            v = vp["m"].get_video_features(pixel_values_videos=torch.from_numpy(px.transpose(0, 3, 1, 2)[None]).to(
                disp, torch.bfloat16 if disp == "cuda" else torch.float32))
            v = torch.nn.functional.normalize(v.pooler_output.float().reshape(1, -1), dim=-1)
            return (v @ vp["t"].T / 0.01).softmax(dim=-1)[0]
        except Exception:
            vp["falla"] = True                  # sin memoria de video o el modelo dañado: sin él, como antes
            vp["m"] = None
            vaciar()
            return None

    def cargar_prisma(textos):
        """VideoPrism y sus textos en vp (la 1.a vez). False si no hay o ya falló."""
        if not a.videoprism or vp["falla"] or not os.path.isdir(a.videoprism):
            return False
        try:
            tp = torch.bfloat16 if disp == "cuda" else torch.float32
            if vp["m"] is None:
                from transformers import AutoTokenizer, VideoPrismClipModel
                vp["m"] = VideoPrismClipModel.from_pretrained(a.videoprism, dtype=tp).to(disp).eval()
                vp["tok"] = AutoTokenizer.from_pretrained(a.videoprism)
            if vp["textos"] != textos:
                e = vp["tok"](list(textos), padding="max_length", max_length=64, truncation=True, return_tensors="pt")
                t = vp["m"].get_text_features(input_ids=e["input_ids"].to(disp), attention_mask=e["attention_mask"].to(disp))
                vp["t"] = torch.nn.functional.normalize(t.pooler_output.float().reshape(len(textos), -1), dim=-1)
                vp["textos"] = textos
            return True
        except Exception:
            vp["falla"] = True                  # sin memoria de video o el modelo dañado: sin él, como antes
            vp["m"] = None
            vaciar()
            return False

    def siglip_acc(ims, textos):
        """(17-dic, mejora 2356) Probabilidades de SigLIP 2 grande (el que ya está cargado para la calidad) con la media
        de las huellas de los 8 cuadros de la ventana (x 100, como CLIP), o None (sin SigLIP o con ONNX)."""
        if sa["falla"]:
            return None
        try:
            cargar_vista()
            if sig is None:
                return None
            if sa["textos"] != textos:
                e = sig_proc(text=[t.lower() for t in textos], return_tensors="pt", padding="max_length", max_length=64,
                             truncation=True)
                t = sig.get_text_features(**{k: v.to(disp) for k, v in e.items()})
                t = t.pooler_output if hasattr(t, "pooler_output") else t
                sa["t"], sa["textos"] = torch.nn.functional.normalize(t.float(), dim=-1), textos
            e = sig_proc(images=ims, return_tensors="pt")
            f = sig.get_image_features(**{k: (v.to(disp, tipo) if v.is_floating_point() else v.to(disp))
                                          for k, v in e.items()})
            f = torch.nn.functional.normalize((f.pooler_output if hasattr(f, "pooler_output") else f).float(), dim=-1)
            v = torch.nn.functional.normalize(f.mean(0, keepdim=True), dim=-1)
            return (v @ sa["t"].T * 100.0).softmax(dim=-1)[0]
        except Exception:
            sa["falla"] = True
            return None

    def grande(pv, textos):
        """(16-dic, mejora 2303) las probabilidades de X-CLIP grande (microsoft/xclip-large-patch14) para la MISMA
        ventana, o None. MEDIDO en 60 ventanas de 4 s de la boda 2025-12-17 revisadas a ojo: sola acierta lo mismo que
        la base (28/60) pero se equivoca en otras; la media de las dos acierta 30/60 y, en lo que dice seguro (>= 0,45),
        77 % bien contra 62 % de la base (12 «vals» falsos de la base bajan a 4). Misma entrada (8 x 224, ImageNet)."""
        try:
            if not cargar_grande(textos):
                return None
            r = xg["m"](pixel_values=pv, **xg["ent"])
            return r.logits_per_video.softmax(dim=-1)[0].float()
        except Exception:
            xg["falla"] = True                  # sin memoria de video o el modelo dañado: sigue la base sola
            xg["m"] = None
            vaciar()
            return None

    def cargar_grande(textos):
        """X-CLIP grande y sus textos en xg (la 1.a vez). False si no hay o ya falló."""
        if not a.xclip2 or xg["falla"] or not os.path.isdir(a.xclip2):
            return False
        try:
            if xg["m"] is None:
                from transformers import XCLIPModel, AutoTokenizer
                xg["m"] = XCLIPModel.from_pretrained(a.xclip2, dtype=tipo).to(disp).eval()
                xg["tok"] = AutoTokenizer.from_pretrained(a.xclip2)
            if xg["textos"] != textos:
                ent = xg["tok"](textos, return_tensors="pt", padding=True)
                xg["textos"], xg["ent"] = textos, {k: v.to(disp) for k, v in ent.items()}
            return True
        except Exception:
            xg["falla"] = True                  # sin memoria de video o el modelo dañado: sigue la base sola
            xg["m"] = None
            vaciar()
            return False

    def subir(ims):
        """(22-dic, mejora 2564) [(índices, N x 3 x alto x ancho en la tarjeta, de 0 a 255)] de las imágenes, por tamaño."""
        grupos = {}
        for i, im in enumerate(ims):
            grupos.setdefault(im.size, []).append(i)
        return [(idx, torch.from_numpy(np.stack([np.asarray(ims[i]) for i in idx])).to(disp).permute(0, 3, 1, 2).float())
                for idx in grupos.values()]

    def achicar(x, alto, ancho, modo):
        """Como PIL (con suavizado y a enteros), en la tarjeta; de 0 a 1."""
        if x.shape[-2:] != (alto, ancho):
            x = torch.nn.functional.interpolate(x, size=(alto, ancho), mode=modo, antialias=True,
                                                align_corners=False).round().clamp(0, 255)
        return x / 255.0

    def norma(x, media, desv):
        return (x - torch.tensor(media, device=disp).view(1, 3, 1, 1)) / torch.tensor(desv, device=disp).view(1, 3, 1, 1)

    def por_grupos(sub, prep, mirar):
        """Prepara cada grupo de `subir` con prep, mira juntos los que quedan del mismo tamaño y devuelve en su orden."""
        listos = {}
        for idx, x in sub:
            y = prep(x)
            listos.setdefault(tuple(y.shape[-2:]), []).append((idx, y))
        out = [None] * sum(len(idx) for idx, _x in sub)
        for l in listos.values():
            f = _tensor(mirar(torch.cat([y for _i, y in l])))
            for i, v in zip([i for idx, _y in l for i in idx], f):
                out[i] = v
        return torch.stack(out)

    def para_clip(x):
        h, w = x.shape[-2:]
        alto, ancho = (224, int(224 * w / h)) if h <= w else (int(224 * h / w), 224)
        y = achicar(x, alto, ancho, "bicubic")
        a0, b0 = (alto - 224) // 2, (ancho - 224) // 2
        return norma(y[:, :, a0:a0 + 224, b0:b0 + 224], (0.48145466, 0.4578275, 0.40821073),
                     (0.26862954, 0.26130258, 0.27577711)).to(tipo)

    def soltar_juntas():
        if ju["g"] is not None or ju["b"] is not None:
            ju["g"] = ju["b"] = None
            vaciar()

    def juntas(ims):
        """(31-dic, mejora 3306) La huella de las dos gigantes juntas (N x 2816), o None: sin NVIDIA, sin sus carpetas o si no
        entraron en la tarjeta (entonces ese archivo se queda con SigLIP 2 grande)."""
        if disp != "cuda" or ju["falla"] or not (os.path.isdir(a.gigante) and os.path.isdir(a.bigg)):
            return None
        try:
            if ju["g"] is None or ju["b"] is None:
                from transformers import CLIPVisionModelWithProjection, SiglipVisionModel
                with open(os.path.join(a.gigante, "preprocessor_config.json"), encoding="utf-8") as f:
                    ju["pg"] = json.load(f)
                ju["g"] = SiglipVisionModel.from_pretrained(a.gigante, dtype=tipo).to(disp).eval()
                ju["b"] = CLIPVisionModelWithProjection.from_pretrained(a.bigg, dtype=tipo).to(disp).eval()
            pg, sub = ju["pg"], subir(ims)
            lado, modo = int(pg["size"]["height"]), {2: "bilinear", 3: "bicubic"}[int(pg["resample"])]
            g = por_grupos(sub, lambda x: norma(achicar(x, lado, lado, modo), tuple(pg["image_mean"]),
                                                tuple(pg["image_std"])).to(tipo), lambda y: ju["g"](pixel_values=y))
            b = por_grupos(sub, para_clip, lambda y: ju["b"](pixel_values=y))
            partes = [torch.nn.functional.normalize(x.float(), dim=-1) * peso_juntas(k) for k, x in enumerate((g, b))]
            r = torch.cat(partes, dim=1)
            return r if bool(torch.isfinite(r).all()) else None
        except Exception as ex:
            ju["falla"] = str(ex)[:200] or "?"      # sin memoria de video o el modelo dañado: sigue SigLIP 2 grande
            soltar_juntas()
            vaciar()
            return None

    def huellas_lote(ims, con_dino):
        """(22-dic, mejora 2564) (CLIP, SigLIP 2, DINOv2, DINOv3) de las imágenes, como siempre pero preparadas en la
        tarjeta: abrirlas, achicarlas y normalizarlas para cada IA en el procesador costaba 14 ms por cuadro con la
        tarjeta esperando (MEDIDO: 447 ms por pedido de 32). La misma cuenta que PIL salvo el último decimal."""
        sub = subir(ims)
        f = por_grupos(sub, para_clip, lambda y: modelo.get_image_features(pixel_values=y))
        f2 = None
        if sig is not None:
            pr = getattr(sig_proc, "image_processor", sig_proc)
            lado, modo = int(pr.size["height"]), {2: "bilinear", 3: "bicubic"}[int(pr.resample)]
            f2 = por_grupos(sub, lambda x: norma(achicar(x, lado, lado, modo), tuple(pr.image_mean),
                                                 tuple(pr.image_std)).to(tipo),
                            lambda y: sig.get_image_features(pixel_values=y))
        return f, f2, dino(ims, sub=sub) if con_dino else None, dino(ims, True, sub=sub) if con_dino else None

    def dino(ims, v3=False, sub=None):
        """(16-dic, mejora 2304) La huella de DINOv2 base (CLS tras la última normalización) de cada imagen, o None.
        CLIP dice «qué hay»; DINOv2, «cómo está puesto»: MEDIDO en 42 pares de planos seguidos de la boda 5-dic
        revisados a ojo, con >= 0,76 encuentra 14 de 19 «mismo sitio y ángulo» (el peinado desde otra toma, el vestido,
        la mesa de las tarjetas) sin ningún falso; CLIP con su >= 0,88 solo 8 y entre 0,79 y 0,87 no los separa de un
        corte bueno (plano abierto -> detalle). La imagen entera, sin recortar: el lado corto a 224 y el largo al múltiplo
        de 14 (16:9 -> 392 x 224), ImageNet."""
        # (17-dic, mejora 2355; la persona: «usa siempre los modelos grandes») v3: DINOv3 grande (ViT-L/16), igual pero
        # con parches de 16 y en bfloat16 (MEDIDO: en float16 da nan)
        st, carpeta, paso = (dn3, a.dino3, 16) if v3 else (dn, a.dino, 14)
        tp = torch.bfloat16 if v3 and disp == "cuda" else tipo
        if not carpeta or st["falla"] or not os.path.isdir(carpeta):
            return None
        try:
            if st["m"] is None:
                from transformers import AutoModel, Dinov2Model
                st["m"] = (AutoModel if v3 else Dinov2Model).from_pretrained(carpeta, dtype=tp).to(disp).eval()
            if sub is not None:                       # (mejora 2564) ya están en la tarjeta: ahí se achican

                def para_dino(x):
                    h, w = x.shape[-2:]
                    largo = max(224, min(518, int(round(224.0 * max(w, h) / max(1, min(w, h)) / paso)) * paso))
                    return norma(achicar(x, *((224, largo) if w >= h else (largo, 224)), "bicubic"),
                                 (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)).to(tp)
                return por_grupos(sub, para_dino, lambda y: st["m"](pixel_values=y).pooler_output.float())
            media = np.array([0.485, 0.456, 0.406], np.float32)
            desv = np.array([0.229, 0.224, 0.225], np.float32)
            out = [None] * len(ims)
            grupos = {}
            for i, im in enumerate(ims):
                w, h = im.size
                largo = max(224, min(518, int(round(224.0 * max(w, h) / max(1, min(w, h)) / paso)) * paso))
                grupos.setdefault((largo, 224) if w >= h else (224, largo), []).append(i)
            for (w, h), idx in grupos.items():
                px = np.stack([((np.asarray(ims[i].resize((w, h), Image.BICUBIC), np.float32) / 255.0 - media) / desv)
                               .transpose(2, 0, 1) for i in idx])
                f = st["m"](pixel_values=torch.from_numpy(px).to(disp, tp)).pooler_output.float()
                for i, x in zip(idx, f):
                    out[i] = x
            return torch.stack(out)
        except Exception:
            st["falla"] = True                  # sin memoria de video o el modelo dañado: sin esta huella, como antes
            st["m"] = None
            vaciar()
            return None

    def florence(imgs):
        """(1-dic) Florence-2 (florence.py): que se ve en cada foto, en ingles. Se carga la primera vez (1,4 s)."""
        if ahorro and xc["m"] is not None:
            xc.update(m=None, p=None, textos=None, ent=None)
            vaciar()
        if flo["m"] is None:
            import glob
            from transformers import AutoProcessor as _AP, Florence2ForConditionalGeneration
            hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
                os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
            snaps = sorted(glob.glob(os.path.join(hub, "models--florence-community--Florence-2-base", "snapshots", "*")),
                           key=os.path.getmtime, reverse=True)
            # (17-dic, mejora 2329; VISTO: desde el 15-dic TODOS los análisis decían «Florence-2 no respondió (?)» y las
            # fotos quedaban sin descripción: el programa la baja a DATOS/ia/modelos/florence —ia_propia— y aquí solo se
            # buscaba en la caché de Hugging Face) primero la carpeta que manda ia_tomas
            if a.florence and os.path.isfile(os.path.join(a.florence, "config.json")):
                snaps = [a.florence] + snaps
            if not snaps:
                raise RuntimeError("sin Florence-2")
            flo["m"] = Florence2ForConditionalGeneration.from_pretrained(snaps[0], dtype=tipo).to(disp).eval()
            flo["p"] = _AP.from_pretrained(snaps[0])
        ims = [Image.open(io.BytesIO(base64.b64decode(x))).convert("RGB") for x in imgs]
        ent = flo["p"](text=["<DETAILED_CAPTION>"] * len(ims), images=ims, return_tensors="pt")
        ent = {k: (v.to(disp, tipo) if v.is_floating_point() else v.to(disp)) for k, v in ent.items()}
        g = flo["m"].generate(**ent, max_new_tokens=100, num_beams=3)
        return [s.strip() for s in flo["p"].batch_decode(g, skip_special_tokens=True)]
    ox = ox2 = None
    if disp == "cpu" and a.onnx:
        import hashlib
        hil = int(os.environ["TRAILER_HILOS_IA"]) if os.environ.get("TRAILER_HILOS_IA", "").isdigit() else 0

        def lado(pr):
            t = getattr(getattr(pr, "image_processor", None), "crop_size", None) or \
                getattr(getattr(pr, "image_processor", None), "size", None) or {}
            return int(t.get("height") or 224) if isinstance(t, dict) else 224

        def llave(ruta):
            return hashlib.md5(os.path.abspath(ruta).lower().encode()).hexdigest()[:10]
        ox = _onnx("clip-" + llave(a.modelo), _vista(modelo), torch.rand(1, 3, lado(proc), lado(proc)), a.onnx, hil)
        if sig is not None:
            ox2 = _onnx("siglip-" + llave(a.siglip), _vista(sig, clip=False),
                        torch.rand(1, 3, lado(sig_proc), lado(sig_proc)), a.onnx, hil)
    sal = sys.stdout
    sal.write(json.dumps({"listo": 1, "disp": disp, "siglip": os.path.isdir(a.siglip) if perezoso else sig is not None,
                          "onnx": ox[1] if ox else None}) + "\n")
    sal.flush()

    def a64(t):
        t = t / t.norm(dim=-1, keepdim=True).clamp(min=1e-6)
        return [base64.b64encode(np.asarray(x, np.float16).tobytes()).decode("ascii") for x in t.float().cpu().numpy()]

    for linea in sys.stdin:
        try:
            p = json.loads(linea)
        except ValueError:
            continue
        if p.get("fin"):
            break
        if p.get("suelta_juntas"):
            soltar_juntas()
            sal.write('{"ok": 1}\n')
            sal.flush()
            continue
        if p.get("xclip") is not None:
            try:
                with torch.inference_mode():
                    r = None
                    if p.get("lote") and not pozo["falla"]:
                        try:
                            r = acciones_lote(p["xclip"], p.get("textos") or [], not p.get("sin_sig"))
                        except Exception as ex:
                            pozo["falla"] = str(ex)[:200] or "?"     # (mejora 2562) sin memoria…: de una en una, como antes
                            vaciar()
                    if r is None:
                        r = acciones(p["xclip"], p.get("textos") or [], not p.get("sin_sig"))
                    res = {"probs": r[0], "n": r[1]}
                    if pozo["falla"]:
                        res["lote_falla"] = pozo["falla"]
                    if xg["m"] is not None:
                        res["grande"] = 1
            except Exception as ex:
                res = {"error": str(ex)[:300]}
            if ahorro:
                vaciar()
            sal.write(json.dumps(res) + "\n")
            sal.flush()
            continue
        if p.get("florence") is not None:
            try:
                with torch.inference_mode():
                    res = {"textos": florence(p["florence"])}
            except Exception as ex:
                res = {"error": str(ex)[:300]}
            if ahorro:
                vaciar()
            sal.write(json.dumps(res) + "\n")
            sal.flush()
            continue
        try:
            with torch.inference_mode():
                f2 = f3 = f4 = f5 = None
                if p.get("voces") is None:
                    cargar_vista()                  # (mejora 2567: con --solo_acciones aún no están)
                if p.get("voces") is not None:
                    if voz["m"] is None:
                        from transformers import AutoFeatureExtractor, WavLMForXVector
                        voz["fe"] = AutoFeatureExtractor.from_pretrained(a.wavlm)
                        voz["m"] = WavLMForXVector.from_pretrained(a.wavlm).to(disp).eval()
                    embs = []
                    for x in p["voces"]:
                        au = np.frombuffer(base64.b64decode(x), np.float32)
                        ent = voz["fe"](au, sampling_rate=16000, return_tensors="pt")
                        embs.append(voz["m"](**{k: v.to(disp) for k, v in ent.items()}).embeddings[0])
                    f = torch.stack(embs)
                elif p.get("textos2") is not None:
                    if sig is None:
                        raise RuntimeError("sin SigLIP")
                    ent = sig_proc(text=[t.lower() for t in p["textos2"]], return_tensors="pt",
                                   padding="max_length", max_length=64, truncation=True)
                    f = sig.get_text_features(**{k: v.to(disp) for k, v in ent.items()})
                elif p.get("imgs"):
                    ims = [Image.open(io.BytesIO(base64.b64decode(x))).convert("RGB") for x in p["imgs"]]
                    rapido = None
                    if p.get("lote") and disp == "cuda" and not pozo["falla_imgs"]:
                        try:
                            rapido = huellas_lote(ims, p.get("dino", True))
                        except Exception as ex:
                            pozo["falla_imgs"] = str(ex)[:200] or "?"       # (mejora 2564) sin memoria…: como antes
                            vaciar()
                    if rapido is not None:
                        f, f2, f3, f4 = rapido
                    else:
                        ent = proc(images=ims, return_tensors="pt")
                        f = ox[0](ent["pixel_values"]) if ox else \
                            modelo.get_image_features(pixel_values=ent["pixel_values"].to(disp, tipo))
                    if sig is not None and rapido is None:
                        e2 = sig_proc(images=ims, return_tensors="pt")
                        f2 = ox2[0](e2["pixel_values"]) if ox2 and set(e2.keys()) == {"pixel_values"} else \
                            sig.get_image_features(**{k: (v.to(disp, tipo) if v.is_floating_point() else v.to(disp))
                                                       for k, v in e2.items()})
                    if p.get("dino", True) and rapido is None:   # (17-dic) el armado no pide la de DINO: no se carga
                        f3 = dino(ims)
                        f4 = dino(ims, True)
                    if p.get("juntas"):
                        f5 = juntas(ims)
                else:
                    ent = proc(text=p.get("textos") or [""], return_tensors="pt", padding=True, truncation=True)
                    f = modelo.get_text_features(input_ids=ent["input_ids"].to(disp),
                                                 attention_mask=ent["attention_mask"].to(disp))
                f, f2 = _tensor(f), _tensor(f2)
            res = {"emb": a64(f)}
            if f2 is not None:
                res["emb2"] = a64(f2)
            if f3 is not None:
                res["emb3"] = a64(f3)
            if f4 is not None:
                res["emb4"] = a64(f4)
            if f5 is not None:
                res["emb5"] = a64(f5)
            elif p.get("juntas"):
                res["juntas_falla"] = ju["falla"] or "?"
            if p.get("textos2") is not None:
                res["escala"] = float(sig.logit_scale.exp().float().cpu())
                res["sesgo"] = float(sig.logit_bias.float().cpu())
            if p.get("imgs") and capas:
                x = f.float()
                x = x / x.norm(dim=-1, keepdim=True).clamp(min=1e-6)
                for w, b in capas:
                    x = x @ w.T + b
                res["nota"] = [round(float(v), 3) for v in x[:, 0].cpu()]
        except Exception as ex:
            res = {"error": str(ex)[:300]}
        sal.write(json.dumps(res) + "\n")
        sal.flush()


if __name__ == "__main__":
    main()

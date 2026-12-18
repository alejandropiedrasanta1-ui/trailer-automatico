# -*- coding: utf-8 -*-
"""
motor_clip.py - CLIP ViT-L/14 en la GPU para ia_tomas.py (30-nov). NO corre dentro del programa: lo arranca ia_tomas con
el Python de CineCaptions (motor_qwen: torch + CUDA; aqui no hay torch), como servidor_gemma.

Habla por lineas JSON (stdin -> stdout):
    {"imgs": ["<jpeg en base64>", ...]}  ->  {"emb": ["<768 float16 en base64>", ...], "nota": [1-10, ...]}
                                             (huella de cada imagen, largo 1, y su belleza segun LAION)
    {"textos": ["a bride ...", ...]}      ->  {"emb": [...]}                               (huella de cada texto, largo 1)
    {"textos2": ["a bride ...", ...]}     ->  {"emb": [...], "escala", "sesgo"}  (1.9.28) con SigLIP 2 (--siglip)
    {"voces": ["<audio 16 kHz float32 en base64>", ...]} -> {"emb": [...]}  (1.9.28) huella de voz de cada trozo con
                                             WavLM x-vector (--wavlm; se carga la primera vez que se pide)
    {"fin": 1}                            ->  se apaga (y suelta la GPU)
(1.9.28) Con --siglip <snapshot> carga tambien SigLIP 2 (google/siglip2-base-patch16-224, Apache 2.0) y cada pedido de
«imgs» devuelve ademas "emb2" (su huella de cada imagen): los momentos clave y la calidad salen de SigLIP 2, que entiende
mejor el texto (probabilidad propia por frase: sigmoide(escala x coseno + sesgo)).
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
        if os.name == "nt" and os.environ.get("TRAILER_DML") != "0" and \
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
    from transformers import CLIPModel, CLIPProcessor
    disp = "cuda" if torch.cuda.is_available() and not a.cpu else "cpu"
    tipo = torch.float16 if disp == "cuda" else torch.float32
    if disp == "cpu" and os.environ.get("TRAILER_HILOS_IA", "").isdigit():
        torch.set_num_threads(int(os.environ["TRAILER_HILOS_IA"]))   # (3-dic) liviano: la mitad de los nucleos
    modelo = CLIPModel.from_pretrained(a.modelo, torch_dtype=tipo).to(disp).eval()
    proc = CLIPProcessor.from_pretrained(a.modelo)
    capas = None
    if a.estetica and os.path.isfile(a.estetica):
        # predictor de estetica de LAION (improved-aesthetic-predictor, sac+logos+ava1-l14-linearMSE): 5 lineales
        # seguidas SIN activaciones (los Dropout no cuentan al predecir) sobre la huella de CLIP L/14 de largo 1
        sd = torch.load(a.estetica, map_location="cpu")
        capas = [(sd["layers.%d.weight" % k].float().to(disp), sd["layers.%d.bias" % k].float().to(disp))
                 for k in (0, 2, 4, 6, 7)]
    voz = {"m": None, "fe": None}
    flo = {"m": None, "p": None}
    xc = {"m": None, "p": None, "textos": None, "emb": None}
    xg = {"m": None, "ent": None, "textos": None, "falla": False}
    dn = {"m": None, "falla": False}
    dn3 = {"m": None, "falla": False}         # (mejora 2355)
    vp = {"m": None, "tok": None, "textos": None, "t": None, "falla": False}     # (mejora 2356) VideoPrism
    sa = {"textos": None, "t": None, "falla": False}                            # (mejora 2356) SigLIP en las acciones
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

    def acciones(ventanas, textos):
        """(1-dic) X-CLIP (acciones.py): [[prob por texto]] de cada ventana de 8 cuadros (jpg b64). Se carga la 1.a vez."""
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
                otras = [x for x in (prisma(ims, textos), siglip_acc(ims, textos)) if x is not None]
                if otras:
                    pr = (pr + sum(x.to(pr.device) for x in otras)) / (1 + len(otras))
            out.append([round(float(x), 4) for x in pr.cpu()])
        return out

    def prisma(ims, textos):
        """(17-dic, mejora 2356) Probabilidades de VideoPrism LvT grande (google/videoprism-lvt-large-f8r288, Apache 2.0,
        2,3 GB; en bfloat16 1,9 GB) para la ventana de 8 cuadros, o None. MEDIDO en 27 ventanas de 4 s del XV 13-dic
        etiquetadas a ojo (las 14 ACCIONES): X-CLIP grande sola 15/27 (seguras >= 0,45: 13 de 21 bien), VideoPrism 15/27,
        SigLIP 2 grande cuadro a cuadro 18/27, PE-Core L 17/27, X-CLIP grande de 16 cuadros y la de Kinetics-600 11/27;
        la MEDIA de X-CLIP grande + VideoPrism + SigLIP 2: 20/27 y seguras 16 de 21 bien. Entrada 8 x 288 sin
        normalizar (0..1), como su processor_config; el texto tal cual (con «a video of» no mejora)."""
        if not a.videoprism or vp["falla"] or not os.path.isdir(a.videoprism):
            return None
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
            px = np.stack([np.asarray(im.resize((288, 288), Image.BICUBIC), np.float32) / 255.0 for im in ims])
            v = vp["m"].get_video_features(pixel_values_videos=torch.from_numpy(px.transpose(0, 3, 1, 2)[None]).to(disp, tp))
            v = torch.nn.functional.normalize(v.pooler_output.float().reshape(1, -1), dim=-1)
            return (v @ vp["t"].T / 0.01).softmax(dim=-1)[0]
        except Exception:
            vp["falla"] = True                  # sin memoria de video o el modelo dañado: sin él, como antes
            vp["m"] = None
            vaciar()
            return None

    def siglip_acc(ims, textos):
        """(17-dic, mejora 2356) Probabilidades de SigLIP 2 grande (el que ya está cargado para la calidad) con la media
        de las huellas de los 8 cuadros de la ventana (x 100, como CLIP), o None (sin SigLIP o con ONNX)."""
        if sig is None or sa["falla"]:
            return None
        try:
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
        if not a.xclip2 or xg["falla"] or not os.path.isdir(a.xclip2):
            return None
        try:
            if xg["m"] is None:
                from transformers import XCLIPModel, AutoTokenizer
                xg["m"] = XCLIPModel.from_pretrained(a.xclip2, dtype=tipo).to(disp).eval()
                xg["tok"] = AutoTokenizer.from_pretrained(a.xclip2)
            if xg["textos"] != textos:
                ent = xg["tok"](textos, return_tensors="pt", padding=True)
                xg["textos"], xg["ent"] = textos, {k: v.to(disp) for k, v in ent.items()}
            r = xg["m"](pixel_values=pv, **xg["ent"])
            return r.logits_per_video.softmax(dim=-1)[0].float()
        except Exception:
            xg["falla"] = True                  # sin memoria de video o el modelo dañado: sigue la base sola
            xg["m"] = None
            vaciar()
            return None

    def dino(ims, v3=False):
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
    sig = sig_proc = None
    if a.siglip and os.path.isdir(a.siglip):
        try:
            from transformers import AutoModel, AutoProcessor
            sig = AutoModel.from_pretrained(a.siglip, torch_dtype=tipo).to(disp).eval()
            sig_proc = AutoProcessor.from_pretrained(a.siglip)
        except Exception:
            sig = sig_proc = None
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
    sal.write(json.dumps({"listo": 1, "disp": disp, "siglip": sig is not None,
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
        if p.get("xclip") is not None:
            try:
                with torch.inference_mode():
                    res = {"probs": acciones(p["xclip"], p.get("textos") or [])}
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
                f2 = f3 = f4 = None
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
                    ent = proc(images=ims, return_tensors="pt")
                    f = ox[0](ent["pixel_values"]) if ox else \
                        modelo.get_image_features(pixel_values=ent["pixel_values"].to(disp, tipo))
                    if sig is not None:
                        e2 = sig_proc(images=ims, return_tensors="pt")
                        f2 = ox2[0](e2["pixel_values"]) if ox2 and set(e2.keys()) == {"pixel_values"} else \
                            sig.get_image_features(**{k: (v.to(disp, tipo) if v.is_floating_point() else v.to(disp))
                                                       for k, v in e2.items()})
                    if p.get("dino", True):          # (17-dic) el armado no pide la huella de DINO: no se carga
                        f3 = dino(ims)
                        f4 = dino(ims, True)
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

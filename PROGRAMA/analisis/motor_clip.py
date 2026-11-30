# -*- coding: utf-8 -*-
"""
motor_clip.py - CLIP ViT-L/14 en la GPU para ia_tomas.py (30-nov). NO corre dentro del programa: lo arranca ia_tomas con
el Python de CineCaptions (motor_qwen: torch + CUDA; aqui no hay torch), como servidor_gemma.

Habla por lineas JSON (stdin -> stdout):
    {"imgs": ["<jpeg en base64>", ...]}  ->  {"emb": ["<768 float16 en base64>", ...], "nota": [1-10, ...]}
                                             (huella de cada imagen, largo 1, y su belleza segun LAION)
    {"textos": ["a bride ...", ...]}      ->  {"emb": [...]}                               (huella de cada texto, largo 1)
    {"fin": 1}                            ->  se apaga (y suelta la GPU)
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--libs", default="")
    ap.add_argument("--estetica", default="")
    ap.add_argument("--padre", type=int, default=0)
    ap.add_argument("--cpu", action="store_true")     # (30-nov) tarjetas de menos de 2,5 GB: CLIP en el procesador
    a = ap.parse_args()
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
    modelo = CLIPModel.from_pretrained(a.modelo, torch_dtype=tipo).to(disp).eval()
    proc = CLIPProcessor.from_pretrained(a.modelo)
    capas = None
    if a.estetica and os.path.isfile(a.estetica):
        # predictor de estetica de LAION (improved-aesthetic-predictor, sac+logos+ava1-l14-linearMSE): 5 lineales
        # seguidas SIN activaciones (los Dropout no cuentan al predecir) sobre la huella de CLIP L/14 de largo 1
        sd = torch.load(a.estetica, map_location="cpu")
        capas = [(sd["layers.%d.weight" % k].float().to(disp), sd["layers.%d.bias" % k].float().to(disp))
                 for k in (0, 2, 4, 6, 7)]
    sal = sys.stdout
    sal.write(json.dumps({"listo": 1, "disp": disp}) + "\n")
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
        try:
            with torch.inference_mode():
                if p.get("imgs"):
                    ims = [Image.open(io.BytesIO(base64.b64decode(x))).convert("RGB") for x in p["imgs"]]
                    ent = proc(images=ims, return_tensors="pt")
                    f = modelo.get_image_features(pixel_values=ent["pixel_values"].to(disp, tipo))
                else:
                    ent = proc(text=p.get("textos") or [""], return_tensors="pt", padding=True, truncation=True)
                    f = modelo.get_text_features(input_ids=ent["input_ids"].to(disp),
                                                 attention_mask=ent["attention_mask"].to(disp))
                if not torch.is_tensor(f):                       # transformers nuevos: una salida con pooler_output
                    for campo in ("image_embeds", "text_embeds", "pooler_output"):
                        if getattr(f, campo, None) is not None:
                            f = getattr(f, campo)
                            break
            res = {"emb": a64(f)}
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

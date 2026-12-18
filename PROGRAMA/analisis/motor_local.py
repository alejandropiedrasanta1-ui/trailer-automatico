# -*- coding: utf-8 -*-
"""
motor_local.py - El motor de las IAs SOLO DE ESTA PC (DATOS/ia_local/venv: PyTorch + torchvision + ultralytics...).

(1-dic, la persona: «usa las IAs, no será comercial, el programa va a correr en local solo en esta PC; será solo para
este, ya no lo pones en el instalador») Lo que necesita torchvision (que no existe para el PyTorch de CineCaptions) o
lleva licencias de uso no comercial / AGPL: corre aqui, en un Python propio que vive en los datos de ESTA PC y nunca va
al instalador, a la actualizacion ni al repositorio (ia_local.py lo arranca solo si existe).

Lineas JSON por stdin / stdout (como motor_clip.py). Cada modelo se carga la primera vez que se le pide:
  {"personas": [jpg b64]}                 -> {"personas": [[[x0, y0, x1, y1, conf, cabeza 0-1], ...] por imagen]} (0-1)
        YOLO26 pose (Ultralytics, AGPL-3.0): cuerpos enteros, tambien de espaldas; «cabeza» = nariz u ojos u orejas
  {"seguir": {"cuadros": [jpg b64], "caja": [x0, y0, x1, y1], "desde": i}} -> {"cajas": [[x0, y0, x1, y1] | None]}
        SAM 2.1 tiny (Meta, Apache-2.0): la persona de esa caja, cuadro a cuadro hacia los dos lados
  {"texto": {"mensajes": [{"role", "content"}], "max": n}} -> {"texto": "..."}
        Qwen3 1,7B (Alibaba, Apache-2.0), sin «pensar»: traducciones y frases cortas
  {"diarizar": {"npy": ruta, "sr": 16000}}  -> {"turnos": [[ini, fin, hablante]]}
        pyannote speaker-diarization-community-1 (CC-BY-4.0; condiciones aceptadas en Hugging Face por la persona)
  {"profundidad": {"imgs": [jpg b64], "salidas": [ruta .npy], "ia": DATOS/ia}} -> {"profundidad": [ruta | None]}
        Depth Anything 3 Mono-Large (ByteDance, Apache-2.0; DATOS/ia/modelos/da3_mono_large, su código en
        DATOS/ia/libs_da3 sin sus dependencias pesadas): la profundidad de cada foto a 504 px (18-dic, intro «Fotos en 3D»)
  {"fin": 1}
"""
import argparse
import base64
import glob
import io
import json
import os
import sys
import threading
import time


def _vigilar_padre(pid):
    """Si el programa se cierra (o se cae), este proceso se va solo: no queda la GPU ocupada."""
    import ctypes
    k = ctypes.windll.kernel32 if os.name == "nt" else None
    while True:
        time.sleep(3)
        try:
            if k is not None:
                h = k.OpenProcess(0x1000, False, pid)
                if not h:
                    os._exit(0)
                codigo = ctypes.c_ulong()
                k.GetExitCodeProcess(h, ctypes.byref(codigo))
                k.CloseHandle(h)
                if codigo.value != 259:
                    os._exit(0)
            else:
                os.kill(pid, 0)
        except Exception:
            os._exit(0)


def _hf(repo):
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    snaps = sorted(glob.glob(os.path.join(hub, "models--" + repo.replace("/", "--"), "snapshots", "*")),
                   key=os.path.getmtime, reverse=True)
    if not snaps:
        raise RuntimeError("falta el modelo %s" % repo)
    return snaps[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--padre", type=int, default=0)
    ap.add_argument("--yolo", default="")             # yolo26s-pose.pt (o yolo11s-pose.pt; en DATOS/ia_local/modelos)
    a = ap.parse_args()
    if a.padre:
        threading.Thread(target=_vigilar_padre, args=(a.padre,), daemon=True).start()
    import numpy as np
    import torch
    from PIL import Image
    disp = "cuda" if torch.cuda.is_available() else "cpu"
    m = {}

    def img(b):
        return Image.open(io.BytesIO(base64.b64decode(b))).convert("RGB")

    def personas(imgs):
        if "yolo" not in m:
            from ultralytics import YOLO
            m["yolo"] = YOLO(a.yolo or "yolo26s-pose.pt")
        out = []
        for b in imgs:
            im = img(b)
            w, h = im.size
            r = m["yolo"].predict(im, verbose=False, device=0 if disp == "cuda" else "cpu", conf=0.3, classes=[0])[0]
            fila = []
            if r.boxes is not None:
                cajas = r.boxes.xyxy.cpu().numpy()
                confs = r.boxes.conf.cpu().numpy()
                kps = r.keypoints.conf.cpu().numpy() if r.keypoints is not None and r.keypoints.conf is not None \
                    else None
                for k, (c, p) in enumerate(zip(cajas, confs)):
                    cabeza = float(max(kps[k][:5])) if kps is not None else 0.0   # nariz, ojos, orejas
                    fila.append([round(float(c[0]) / w, 4), round(float(c[1]) / h, 4), round(float(c[2]) / w, 4),
                                 round(float(c[3]) / h, 4), round(float(p), 3), round(cabeza, 3)])
            out.append(fila)
        return out

    def seguir(d):
        if "sam" not in m:
            from transformers import Sam2VideoModel, Sam2VideoProcessor
            ruta = _hf("facebook/sam2.1-hiera-tiny")
            tipo = torch.bfloat16 if disp == "cuda" else torch.float32
            m["sam"] = (Sam2VideoModel.from_pretrained(ruta).to(disp, dtype=tipo).eval(),
                        Sam2VideoProcessor.from_pretrained(ruta), tipo)
        modelo, proc, tipo = m["sam"]
        cuadros = [img(b) for b in d["cuadros"]]
        w, h = cuadros[0].size
        x0, y0, x1, y1 = d["caja"]
        desde = int(d.get("desde") or 0)
        cajas = [None] * len(cuadros)
        for orden in ((list(range(desde, len(cuadros)))), list(range(desde, -1, -1))):
            if len(orden) < 1:
                continue
            ses = proc.init_video_session(video=[cuadros[i] for i in orden], inference_device=disp, dtype=tipo)
            proc.add_inputs_to_inference_session(inference_session=ses, frame_idx=0, obj_ids=1,
                                                 input_boxes=[[[x0 * w, y0 * h, x1 * w, y1 * h]]])
            modelo(inference_session=ses, frame_idx=0)
            for o in modelo.propagate_in_video_iterator(ses):
                mk = proc.post_process_masks([o.pred_masks], original_sizes=[[ses.video_height, ses.video_width]],
                                             binarize=True)[0][0, 0].cpu().numpy()
                ys, xs = np.nonzero(mk)
                if len(xs) >= 50:
                    cajas[orden[o.frame_idx]] = [round(xs.min() / w, 4), round(ys.min() / h, 4),
                                                 round(xs.max() / w, 4), round(ys.max() / h, 4)]
        return cajas

    def profundidad(d):
        """(18-dic) Depth Anything 3 Mono-Large: la profundidad (más = más lejos) de cada imagen, a 504 px el lado largo
        (múltiplo de 14, como su API), guardada en float16 en la ruta pedida. Solo la red y sus pesos: su paquete
        pide numpy<2, xformers, open3d… y no se instala."""
        if "da3" not in m:
            base = d["ia"]
            sys.path.insert(0, os.path.join(base, "libs_da3"))
            from depth_anything_3.cfg import create_object
            from safetensors.torch import load_file
            mod = os.path.join(base, "modelos", "da3_mono_large")
            with open(os.path.join(mod, "config.json"), encoding="utf-8") as f:
                net = create_object(json.load(f)["config"]).eval()
            sd = load_file(os.path.join(mod, "model.safetensors"))
            net.load_state_dict({(k[6:] if k.startswith("model.") else k): v for k, v in sd.items()}, strict=True)
            m["da3"] = net.to(disp)
        media, desv = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)
        out = []
        for b, ruta in zip(d["imgs"], d["salidas"]):
            im = img(b)
            w, h = im.size
            s = 504.0 / max(w, h)
            nw, nh = max(14, int(round(w * s / 14)) * 14), max(14, int(round(h * s / 14)) * 14)
            x = (np.asarray(im.resize((nw, nh), Image.BICUBIC), np.float32) / 255.0 - media) / desv
            x = torch.from_numpy(x.transpose(2, 0, 1)[None, None].copy()).to(disp)
            if disp == "cuda":
                with torch.autocast("cuda", dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16):
                    r = m["da3"](x, None, None, [], False, False, "saddle_balanced")
            else:
                r = m["da3"](x, None, None, [], False, False, "saddle_balanced")
            prof = r["depth"].float().squeeze().cpu().numpy().astype(np.float16)
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            np.save(ruta, prof)
            out.append(ruta)
        return out

    def diarizar(d):
        """pyannote speaker-diarization-community-1 (CC-BY-4.0, con condiciones aceptadas en Hugging Face):
        [[ini, fin, hablante]] del audio (float32 16 kHz en un .npy)."""
        if "pya" not in m:
            os.environ.setdefault("PYANNOTE_METRICS_ENABLED", "0")    # sin telemetria
            from pyannote.audio import Pipeline
            m["pya"] = Pipeline.from_pretrained(_hf("pyannote/speaker-diarization-community-1"))
            m["pya"].to(torch.device(disp))
        au = np.load(d["npy"]).astype(np.float32)
        out = m["pya"]({"waveform": torch.from_numpy(au)[None], "sample_rate": int(d.get("sr") or 16000)})
        dia = getattr(out, "speaker_diarization", out)
        return [[round(t.start, 2), round(t.end, 2), str(h)] for t, _, h in dia.itertracks(yield_label=True)]

    def texto(d):
        if "qwen" not in m:
            from transformers import AutoModelForCausalLM, AutoTokenizer
            ruta = _hf("Qwen/Qwen3-1.7B")
            m["qwen"] = (AutoModelForCausalLM.from_pretrained(ruta, dtype=torch.bfloat16 if disp == "cuda"
                                                              else torch.float32).to(disp).eval(),
                         AutoTokenizer.from_pretrained(ruta))
        modelo, tok = m["qwen"]
        ent = tok.apply_chat_template(d["mensajes"], add_generation_prompt=True, enable_thinking=False,
                                      return_tensors="pt", return_dict=True).to(disp)
        sale = modelo.generate(**ent, max_new_tokens=int(d.get("max") or 200), do_sample=False)
        return tok.decode(sale[0][ent["input_ids"].shape[1]:], skip_special_tokens=True).strip()

    sal = sys.stdout
    # (18-dic, VISTO con Depth Anything 3: su registro escribe «[INFO] using MLP layer as FFN» por stdout y ia_local lo
    # leía como la respuesta: el pedido salía vacío) lo que impriman las librerías va a stderr (DEVNULL); las
    # respuestas, solo por `sal`
    sys.stdout = sys.stderr
    sal.write(json.dumps({"listo": 1, "disp": disp}) + "\n")
    sal.flush()
    for linea in sys.stdin:
        try:
            p = json.loads(linea)
        except ValueError:
            continue
        if p.get("fin"):
            break
        try:
            with torch.inference_mode():
                if p.get("personas") is not None:
                    res = {"personas": personas(p["personas"])}
                elif p.get("seguir") is not None:
                    res = {"cajas": seguir(p["seguir"])}
                elif p.get("diarizar") is not None:
                    res = {"turnos": diarizar(p["diarizar"])}
                elif p.get("profundidad") is not None:
                    res = {"profundidad": profundidad(p["profundidad"])}
                elif p.get("texto") is not None:
                    res = {"texto": texto(p["texto"])}
                else:
                    res = {"error": "pedido desconocido"}
        except Exception as ex:
            res = {"error": str(ex)[:300]}
        sal.write(json.dumps(res) + "\n")
        sal.flush()


if __name__ == "__main__":
    main()

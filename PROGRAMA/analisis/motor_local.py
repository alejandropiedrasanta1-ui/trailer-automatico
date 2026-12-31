# -*- coding: utf-8 -*-
"""
motor_local.py - El motor de las IAs que piden torchvision: corre en el Python de las IA (DATOS/ia/motor o, en la PC de la
persona, DATOS/ia_local/venv), aparte del programa; ia_local.py lo arranca solo si ese Python existe.

(25-dic) Va en el instalador: todo lo de aqui se puede repartir. Del 1 al 24-dic fue solo de la PC de la persona, por YOLO26 de
Ultralytics (AGPL), que ya no esta.

Lineas JSON por stdin / stdout (como motor_clip.py). Cada modelo se carga la primera vez que se le pide:
  {"personas": [jpg b64]}    -> {"personas": [[[x0, y0, x1, y1, conf, cabeza 0-1, x e y de la cabeza o None], ...] por imagen]} (0-1)
        D-FINE X (USTC) encuentra los cuerpos enteros, tambien de espaldas, y ViTPose++ (Universidad de Sídney) les pone los
        17 puntos; «cabeza» = lo seguro que se ve nariz, ojos u orejas. Las dos, Apache-2.0 (25-dic, mejora 3061: antes, YOLO26
        de Ultralytics, AGPL-3.0, que no se puede repartir)
  {"puntos": [jpg b64]}      -> {"puntos": [[[caja, seguridad, [[x, y, seguridad] x 17]], ...] por imagen]} (0-1): lo mismo, con los
        puntos de cada una (cabezas.py: a quién le falta la cabeza)
  {"seguir": {"cuadros": [jpg b64], "caja": [x0, y0, x1, y1], "desde": i}} -> {"cajas": [[x0, y0, x1, y1] | None]}
        SAM 2.1 tiny (Meta, Apache-2.0): la persona de esa caja, cuadro a cuadro hacia los dos lados
  {"texto": {"mensajes": [{"role", "content"}], "max": n}} -> {"texto": "..."}
        Qwen3 1,7B (Alibaba, Apache-2.0), sin «pensar»: traducciones y frases cortas
  {"diarizar": {"npy": ruta, "sr": 16000}}  -> {"turnos": [[ini, fin, hablante]]}
        pyannote speaker-diarization-community-1 (CC-BY-4.0; condiciones aceptadas en Hugging Face por la persona)
  {"profundidad": {"imgs": [jpg b64], "salidas": [ruta .npy], "ia": DATOS/ia}} -> {"profundidad": [ruta | None]}
        Depth Anything 3 Mono-Large (ByteDance, Apache-2.0; DATOS/ia/modelos/da3_mono_large, su código en
        DATOS/ia/libs_da3 sin sus dependencias pesadas): la profundidad de cada foto a 504 px (18-dic, intro «Fotos en 3D»)
  {"quien_habla": {"video", "t0", "dur", "yunet", "lr_asd", "libs"}} -> {"caras": [[cx, cy, alto, puntaje, parte]]}
        LR-ASD (MIT, IJCV 2025; DATOS/ia/modelos/lr_asd): cada cara del tramo, seguida, con su puntaje de «habla»
        (> 0 = habla; la boca y el sonido a la vez) y la parte del tiempo que habla (18-dic, encuadre.quien_habla)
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


# (25-dic) las que vienen con el instalador, en DATOS/ia/modelos/<nombre> (paquete_ia.py); si no, la caché de Hugging Face de esta PC
PROPIAS = {"facebook/sam2.1-hiera-large": "sam21_grande", "facebook/sam2.1-hiera-tiny": "sam21_tiny", "Qwen/Qwen3-1.7B": "qwen3_17b"}
# (31-dic, la persona: «usa los modelos más grandes») SAM 2.1, de la mejor a la que siempre está. MEDIDO en 44 tomas de dos bodas (704
# cuadros): la grande pierde a la persona en 20 cuadros y la chica en 29; 71 ms por cuadro contra 41
SAM = ("facebook/sam2.1-hiera-large", "facebook/sam2.1-hiera-tiny")


def _sam():
    for repo in SAM[:-1]:
        try:
            return _hf(repo)
        except RuntimeError:
            pass
    return _hf(SAM[-1])


def _hf(repo):
    propia = os.path.join(os.environ.get("TRAILER_IA_MODELOS") or "", PROPIAS.get(repo) or "-")
    if os.path.isfile(os.path.join(propia, "model.safetensors")):
        return propia
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    snaps = sorted(glob.glob(os.path.join(hub, "models--" + repo.replace("/", "--"), "snapshots", "*")),
                   key=os.path.getmtime, reverse=True)
    if not snaps:
        raise RuntimeError("falta el modelo %s" % repo)
    return snaps[0]


PERSONA_MIN, PERSONAS_MAX = 0.4, 24      # lo seguro que tiene que estar de que es una persona; a cuántas les pone puntos


def _solapan(a, b):
    """Lo que comparten dos cajas (x0, y0, x1, y1), de 0 a 1 (1 = la misma)."""
    i = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return i / max(1e-6, (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--padre", type=int, default=0)
    ap.add_argument("--gente", default="")            # la carpeta de D-FINE X (ia_propia.modelo("dfine_x"))
    ap.add_argument("--puntos", default="")           # la de ViTPose++ (ia_propia.modelo("vitpose_large"))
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

    def puntos(im, minimo=PERSONA_MIN):
        """(25-dic, mejora 3061) [(caja, seguridad, 17 puntos [x, y, seguridad])] de 0 a 1 de cada persona de la imagen, de la más
        segura a la menos. D-FINE X encuentra los cuerpos y ViTPose++ les pone los puntos; recortar, enderezar y leer los mapas
        se hace en la tarjeta (con el procesador ocupado, los preparadores de transformers tardaban 2 s por imagen; así, 0,2)."""
        import torch.nn.functional as F
        if "gente" not in m:
            from transformers import DFineForObjectDetection, VitPoseForPoseEstimation
            tipo = torch.float16 if disp == "cuda" else torch.float32
            pose = VitPoseForPoseEstimation.from_pretrained(a.puntos, dtype=tipo).to(disp).eval()
            m["gente"] = (DFineForObjectDetection.from_pretrained(a.gente, dtype=torch.float32).to(disp).eval(), pose, tipo,
                          int(getattr(pose.config.backbone_config, "num_experts", 1)),
                          torch.tensor([0.485, 0.456, 0.406], device=disp).view(1, 3, 1, 1),
                          torch.tensor([0.229, 0.224, 0.225], device=disp).view(1, 3, 1, 1))
        red, pose, tipo, expertos, media, desv = m["gente"]
        x = torch.from_numpy(np.array(im)).to(disp).permute(2, 0, 1)[None].float() / 255.0
        h, w = x.shape[2:]
        r = red(pixel_values=F.interpolate(x, (640, 640), mode="bilinear", antialias=True, align_corners=False))
        conf, caja = r.logits[0, :, 0].float().sigmoid(), r.pred_boxes[0].float()        # la clase 0 es «persona»
        orden = conf.argsort(descending=True)[:PERSONAS_MAX * 3]
        orden = orden[conf[orden] >= minimo]
        conf, caja = conf[orden], caja[orden]
        caja = torch.cat([caja[:, :2] - caja[:, 2:] / 2, caja[:, :2] + caja[:, 2:] / 2], 1).clamp(0, 1)
        cajas, queda = caja.cpu().numpy(), []
        for k in range(len(cajas)):                        # dos cajas casi iguales son la misma persona
            if len(queda) < PERSONAS_MAX and all(_solapan(cajas[k], cajas[j]) < 0.8 for j in queda):
                queda.append(k)
        if not queda:
            return []
        n, c = len(queda), caja[queda]
        cx, cy = (c[:, 0] + c[:, 2]) / 2 * w, (c[:, 1] + c[:, 3]) / 2 * h
        ancho = torch.maximum((c[:, 2] - c[:, 0]) * w, (c[:, 3] - c[:, 1]) * h * 0.75).clamp(min=2) * 1.25
        alto = ancho / 0.75                                # el recorte de cada una: 3 x 4 y un cuarto más de sitio
        gx = (cx[:, None] + (torch.arange(192, device=disp) / 191.0 - 0.5)[None] * ancho[:, None]) / (w - 1) * 2 - 1
        gy = (cy[:, None] + (torch.arange(256, device=disp) / 255.0 - 0.5)[None] * alto[:, None]) / (h - 1) * 2 - 1
        rejilla = torch.stack([gx[:, None, :].expand(n, 256, 192), gy[:, :, None].expand(n, 256, 192)], -1)
        rec = F.grid_sample(x.expand(n, -1, -1, -1), rejilla, mode="bilinear", align_corners=True)
        extra = {"dataset_index": torch.zeros(n, dtype=torch.long, device=disp)} if expertos > 1 else {}
        mapas = pose(pixel_values=((rec - media) / desv).to(tipo), **extra).heatmaps.float()
        mh, mw = mapas.shape[2:]
        plano = mapas.flatten(2)
        q, donde = plano.max(-1)
        py, px = donde // mw, donde % mw

        def vecino(dy, dx):
            return plano.gather(2, ((py + dy).clamp(0, mh - 1) * mw + (px + dx).clamp(0, mw - 1))[..., None])[..., 0]
        fx = px + 0.25 * torch.sign(vecino(0, 1) - vecino(0, -1))
        fy = py + 0.25 * torch.sign(vecino(1, 0) - vecino(-1, 0))
        kx = ((fx / (mw - 1) - 0.5) * ancho[:, None] + cx[:, None]) / w
        ky = ((fy / (mh - 1) - 0.5) * alto[:, None] + cy[:, None]) / h
        pts = torch.stack([kx, ky, q], -1).cpu().numpy()
        conf = conf.cpu().numpy()
        return [([float(v) for v in cajas[k]], float(conf[k]), pts[j]) for j, k in enumerate(queda)]

    def personas(imgs):
        """Los cuerpos enteros de cada imagen, también de espaldas o de lejos, con lo que el vertical necesita de cada uno."""
        out = []
        for b in imgs:
            fila = []
            for c, conf, p in puntos(img(b)):
                x = y = None                               # (22-dic, mejora 2588) dónde está su cabeza: nariz, ojos y orejas; de
                for js in (range(5), (5, 6)):              # espaldas, los hombros; None si no se ven (la caja sola lleva la cola
                    v = [p[j] for j in js if p[j][2] >= 0.3]                                                # del vestido)
                    if v:
                        t = sum(float(z[2]) for z in v)
                        x, y = (round(sum(float(z[2]) * float(z[e]) for z in v) / t, 4) for e in (0, 1))
                        break
                fila.append([round(z, 4) for z in c] + [round(conf, 3), round(float(p[:5, 2].max()), 3), x, y])
            out.append(fila)
        return out

    def seguir(d):
        if "sam" not in m:
            from transformers import Sam2VideoModel, Sam2VideoProcessor
            ruta = _sam()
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
            libs = os.path.join(base, "modelos", "da3_mono_large", "libs")
            sys.path.insert(0, libs if os.path.isdir(libs) else os.path.join(base, "libs_da3"))
            if not hasattr(torch.jit, "script"):         # torch 2.16 lo quitó y su código lo usa de adorno: sin él, las mismas cuentas
                torch.jit.script = lambda f=None, *_a, **_k: f if callable(f) else (lambda g: g)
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

    def quien_habla(d):
        """(18-dic) LR-ASD: las caras de [t0, t0 + dur] del video (YuNet, seguidas por solapamiento), recortadas como su
        Columbia_test (cropScale 0,40; 224 en gris, el centro de 112) a 25 c/s, con el MFCC de 13 a 100 c/s del audio.
        [[cx, cy, alto (0-1, mediana), puntaje medio, parte del tiempo con puntaje > 0]] por cara de al menos 1 s."""
        import math
        import subprocess
        import cv2
        if "asd" not in m:
            sys.path.insert(0, d["libs"])
            sys.path.insert(0, d["lr_asd"])
            from model.Model import ASD_Model
            from loss import lossAV, lossV

            class Red(torch.nn.Module):
                def __init__(self):
                    super().__init__()
                    self.model, self.lossAV, self.lossV = ASD_Model(), lossAV(), lossV()
            red = Red().eval()
            sd = torch.load(os.path.join(d["lr_asd"], "weight", "pretrain_AVA.model"), map_location="cpu")
            mio = red.state_dict()
            for k, v in sd.items():
                k2 = k if k in mio else k.replace("module.", "")
                if k2 in mio and mio[k2].shape == v.shape:
                    mio[k2].copy_(v)
            m["asd"] = red
        import python_speech_features as psf
        red, t0, dur, alto = m["asd"], float(d["t0"]), float(d["dur"]), 720
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t0, "-t", "%.3f" % dur, "-i", d["video"], "-vf",
                            "fps=25,scale=-2:%d" % alto, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
        a = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t0, "-t", "%.3f" % dur, "-i", d["video"], "-ac", "1",
                            "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
        n_px = len(r.stdout) // 3
        if not n_px or not a:
            return []
        ancho = None
        for w_ in range(2, 8000, 2):                  # el ancho que da cuadros enteros de 720 de alto
            if n_px % (w_ * alto) == 0 and abs(n_px // (w_ * alto) - dur * 25) <= 3:
                ancho = w_
                break
        if ancho is None:
            return []
        fr = np.frombuffer(r.stdout, np.uint8).reshape(-1, alto, ancho, 3)
        audio = np.frombuffer(a, np.int16)
        det = cv2.FaceDetectorYN.create(d["yunet"], "", (ancho, alto), 0.7)
        pistas = []

        def solapa(p_, q_):
            ix = max(0, min(p_[0] + p_[2], q_[0] + q_[2]) - max(p_[0], q_[0]))
            iy = max(0, min(p_[1] + p_[3], q_[1] + q_[3]) - max(p_[1], q_[1]))
            i = ix * iy
            return i / (p_[2] * p_[3] + q_[2] * q_[3] - i + 1e-6)
        for i, f in enumerate(fr):
            _, cs = det.detect(f)
            for c in ([] if cs is None else [tuple(map(float, x[:4])) for x in cs if x[2] * x[3] >= (alto * 0.035) ** 2]):
                mejor = max(((solapa(pt["b"][-1], c), pt) for pt in pistas if i - pt["f"][-1] <= 5),
                            key=lambda x: x[0], default=(0, None))
                if mejor[0] > 0.3 and mejor[1]["f"][-1] != i:
                    pt = mejor[1]
                    for g in range(pt["f"][-1] + 1, i):       # un hueco corto se rellena
                        u = (g - pt["f"][-1]) / float(i - pt["f"][-1])
                        pt["f"].append(g)
                        pt["b"].append(tuple(pt["b"][-1][j] * (1 - u) + c[j] * u for j in range(4)))
                    pt["f"].append(i)
                    pt["b"].append(c)
                else:
                    pistas.append({"f": [i], "b": [c]})
        out = []
        for pt in [p_ for p_ in pistas if len(p_["f"]) >= 25]:
            b = np.array(pt["b"])
            s, cx, cy = np.maximum(b[:, 2], b[:, 3]) / 2, b[:, 0] + b[:, 2] / 2, b[:, 1] + b[:, 3] / 2
            caras, cs_ = [], 0.40
            for j, fi in enumerate(pt["f"]):
                bs = s[j]
                bsi = int(bs * (1 + 2 * cs_))
                im = np.pad(fr[fi], ((bsi, bsi), (bsi, bsi), (0, 0)), "constant", constant_values=110)
                my, mx = cy[j] + bsi, cx[j] + bsi
                cara = im[int(my - bs):int(my + bs * (1 + 2 * cs_)), int(mx - bs * (1 + cs_)):int(mx + bs * (1 + cs_))]
                if cara.size == 0:
                    cara = np.full((224, 224, 3), 110, np.uint8)
                g = cv2.cvtColor(cv2.resize(cara, (224, 224)), cv2.COLOR_BGR2GRAY)
                caras.append(g[56:168, 56:168])
            caras = np.array(caras)
            a0, a1 = pt["f"][0] / 25.0, (pt["f"][-1] + 1) / 25.0
            mf = psf.mfcc(audio[int(a0 * 16000):int(a1 * 16000)], 16000, numcep=13, winlen=0.025, winstep=0.010)
            largo = min((mf.shape[0] - mf.shape[0] % 4) / 100.0, caras.shape[0] / 25.0)
            mf, caras = mf[:int(round(largo * 100))], caras[:int(round(largo * 25))]
            todos = []
            for dd in (1, 1, 1, 2, 2, 2, 3, 3, 4, 5, 6):
                sc = []
                for i in range(int(math.ceil(largo / dd))):
                    ia = torch.FloatTensor(mf[i * dd * 100:(i + 1) * dd * 100]).unsqueeze(0)
                    iv = torch.FloatTensor(caras[i * dd * 25:(i + 1) * dd * 25]).unsqueeze(0)
                    if ia.shape[1] < 4 or iv.shape[1] < 1:
                        continue
                    o = red.model.forward_audio_visual_backend(red.model.forward_audio_frontend(ia),
                                                               red.model.forward_visual_frontend(iv))
                    sc.extend(red.lossAV.forward(o, labels=None))
                if sc:
                    todos.append(sc[:caras.shape[0]])
            if not todos:
                continue
            k_ = min(len(x) for x in todos)
            sc = np.mean([x[:k_] for x in todos], axis=0)
            out.append([round(float(np.median(cx)) / ancho, 4), round(float(np.median(cy)) / alto, 4),
                        round(float(np.median(2 * s)) / alto, 4), round(float(np.mean(sc)), 3),
                        round(float(np.mean(sc > 0)), 3)])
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
                elif p.get("puntos") is not None:
                    res = {"puntos": [[[[round(z, 4) for z in c], round(s, 3), [[round(float(z), 4) for z in q] for q in k]]
                                       for c, s, k in puntos(img(b))] for b in p["puntos"]]}
                elif p.get("seguir") is not None:
                    res = {"cajas": seguir(p["seguir"])}
                elif p.get("diarizar") is not None:
                    res = {"turnos": diarizar(p["diarizar"])}
                elif p.get("profundidad") is not None:
                    res = {"profundidad": profundidad(p["profundidad"])}
                elif p.get("quien_habla") is not None:
                    res = {"caras": quien_habla(p["quien_habla"])}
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

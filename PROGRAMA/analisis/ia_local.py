# -*- coding: utf-8 -*-
"""
ia_local.py - Las IAs SOLO DE ESTA PC (motor_local.py en DATOS/ia_local/venv): YOLO11 pose, SAM 2.1, Qwen3 1,7B.

(1-dic, la persona: «será solo para este, ya no lo pones en el instalador») El Python con PyTorch, torchvision y
ultralytics vive en DATOS/ia_local (lo armó Claude en esta PC: venv + pip). En otro equipo no existe y todo esto no hace
nada: el programa sigue igual. TRAILER_IA_LOCAL=0 lo apaga aquí.

    disponible() · personas([img RGB]) · seguir([img RGB], caja, desde) · texto(mensajes, max) · traducir([frases])
    usar() / soltar() (el ultimo lo apaga y suelta la GPU)
"""
import base64
import io
import json
import os
import subprocess
import threading
import time

import rutas

CARPETA = os.path.join(rutas.DATOS, "ia_local")
PYTHON = os.path.join(CARPETA, "venv", "Scripts", "python.exe") if os.name == "nt" else \
    os.path.join(CARPETA, "venv", "bin", "python")
YOLO = os.path.join(CARPETA, "modelos", "yolo11s-pose.pt")

_m = {"proc": None, "probado": 0.0}
_candado = threading.Lock()
_candado_arranque = threading.Lock()
_usos = {"n": 0}


def _script():
    """motor_local.py: junto al código o, en el programa INSTALADO, en DATOS/ia_local. (2-dic, MEDIDO en el registro:
    desde la 1.9.39 cada armado decía «el motor de las IAs locales no arrancó»: motor_local.py no va en el instalador
    —solo de esta PC, 1-dic— y el instalado lo buscaba junto al .exe. construir.ps1 deja la copia al día en DATOS.)"""
    p = rutas.codigo("motor_local.py")
    if os.path.isfile(p):
        return p
    p = os.path.join(CARPETA, "motor_local.py")
    return p if os.path.isfile(p) else None


def disponible():
    return os.environ.get("TRAILER_IA_LOCAL") != "0" and os.path.isfile(PYTHON) and _script() is not None


def usar():
    with _candado:
        _usos["n"] += 1


def soltar():
    with _candado:
        _usos["n"] = max(0, _usos["n"] - 1)
        ultimo = _usos["n"] == 0
    if ultimo:
        apagar(esperar=False)


def _arrancar(log=None):
    with _candado_arranque:
        p = _m["proc"]
        if p is not None and p.poll() is None:
            return True
        if not disponible() or time.time() - _m["probado"] < 120:
            return False
        _m["probado"] = time.time()
        env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONIOENCODING="utf-8",
                   PYANNOTE_METRICS_ENABLED="0",
                   YOLO_OFFLINE="1", YOLO_CONFIG_DIR=os.path.join(CARPETA, "ultralytics"))
        try:
            p = subprocess.Popen([PYTHON, _script(), "--padre", str(os.getpid()),
                                  "--yolo", YOLO], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, env=env, text=True, encoding="utf-8", bufsize=1,
                                 cwd=CARPETA, creationflags=rutas.SIN_VENTANA)
        except OSError:
            return False
        r = {}

        def leer():
            try:
                r["linea"] = p.stdout.readline()
            except Exception:
                pass
        h = threading.Thread(target=leer, daemon=True)
        h.start()
        h.join(120)
        try:
            ok = json.loads(r.get("linea") or "{}").get("listo")
        except ValueError:
            ok = False
        if not ok:
            try:
                p.kill()
            except OSError:
                pass
            if log:
                log("Aviso: el motor de las IAs locales no arrancó.")
            return False
        _m["proc"], _m["probado"] = p, 0.0
        import atexit
        atexit.register(apagar)
        return True


def apagar(esperar=True):
    p, _m["proc"] = _m["proc"], None
    if p is None:
        return

    def fin():
        try:
            p.wait(5)
        except Exception:
            try:
                p.kill()
            except OSError:
                pass
    try:
        p.stdin.write('{"fin": 1}\n')
        p.stdin.flush()
    except Exception:
        try:
            p.kill()
        except OSError:
            pass
        return
    if esperar:
        fin()
    else:
        threading.Thread(target=fin, daemon=True, name="ia_local_apagar").start()


def _pedir(carga, log=None):
    if not _arrancar(log):
        return None
    with _candado:
        p = _m["proc"]
        if p is None or p.poll() is not None:
            return None
        try:
            p.stdin.write(json.dumps(carga) + "\n")
            p.stdin.flush()
            r = json.loads(p.stdout.readline() or "{}")
        except Exception:
            return None
    return None if r.get("error") else r


def _b64(img, lado=960):
    from PIL import Image
    im = Image.fromarray(img) if not hasattr(img, "save") else img
    im = im.convert("RGB")
    im.thumbnail((lado, lado))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=90)
    return base64.b64encode(b.getvalue()).decode("ascii")


def personas(imgs, log=None):
    """[[[x0, y0, x1, y1, conf, cabeza], ...] por imagen] (0-1) con YOLO11 pose, o None."""
    r = _pedir({"personas": [_b64(i) for i in imgs]}, log)
    return (r or {}).get("personas")


def seguir(imgs, caja, desde=0, log=None):
    """[caja (0-1) o None por cuadro] de la persona de `caja` en el cuadro `desde`, con SAM 2.1; o None."""
    r = _pedir({"seguir": {"cuadros": [_b64(i, 640) for i in imgs], "caja": list(caja), "desde": int(desde)}}, log)
    return (r or {}).get("cajas")


def diarizar(audio, sr=16000, log=None):
    """[[ini, fin, hablante]] de un audio (float32) con pyannote, o None."""
    import numpy as np
    os.makedirs(os.path.join(CARPETA, "tmp"), exist_ok=True)
    npy = os.path.join(CARPETA, "tmp", "audio_%d.npy" % os.getpid())
    try:
        np.save(npy, np.asarray(audio, np.float32))
        r = _pedir({"diarizar": {"npy": npy, "sr": sr}}, log)
    finally:
        try:
            os.remove(npy)
        except OSError:
            pass
    return (r or {}).get("turnos")


def texto(mensajes, maximo=200, log=None):
    r = _pedir({"texto": {"mensajes": mensajes, "max": maximo}}, log)
    return (r or {}).get("texto")


def traducir(frases, log=None):
    """Las frases (inglés) en español, con Qwen3: [str o None]. De a 8 por pedido, una por línea."""
    out = []
    for a in range(0, len(frases), 8):
        lote = frases[a:a + 8]
        # (1-dic, MEDIDO) sin glosario: «crown» = «rey», «posing» = «poseyendo», «arch» = «arquitectura»
        pedido = ("Traduce al español de Latinoamérica cada línea (descripciones de fotos de una boda o una fiesta de "
                  "XV años). Responde SOLO las traducciones, una por línea, en el mismo orden, sin numerar. Frases "
                  "cortas y naturales.\nGlosario: crown/tiara = corona; posing = posando; arch/archway = arco; "
                  "sneakers = tenis; bouquet = ramo; ball gown = vestido de XV; dance floor = pista de baile; "
                  "string lights = luces; wedding cake = pastel; groom = novio; bride = novia; priest = sacerdote; "
                  "shirt = camisa; purse/clutch = bolso; next to each other = juntas.\nEjemplo: «The image shows a "
                  "woman in a red dress dancing on a dance floor.» -> «Una mujer con vestido rojo baila en la pista "
                  "de baile.»\n\n" + "\n".join(" ".join(str(f).split()) for f in lote))
        t = texto([{"role": "user", "content": pedido}], 70 * len(lote), log)
        lineas = [x.strip() for x in (t or "").splitlines() if x.strip()]
        out.extend(lineas if len(lineas) == len(lote) else [None] * len(lote))
    return out

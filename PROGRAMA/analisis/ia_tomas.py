# -*- coding: utf-8 -*-
"""
ia_tomas.py - Mas IA mirando cada toma, sin preguntarle a Gemma (30-nov, la persona: «APLICA TODO» a las mejoras
propuestas para analizar las tomas). En un hilo del analisis, como caras y el oido; cada 2 s de cada video y cada foto:

    1. BELLEZA   CLIP ViT-L/14 (openai, MIT) + el predictor de estetica de LAION (sac+logos+ava1-l14-linearMSE, en
                 recursos/modelos): nota 1-10 de composicion y luz -> «la mejor de las buenas» (build_trailers._serie,
                 intro y foto final).
    2. HUELLA    la misma huella de CLIP (768 numeros): tomas casi iguales de camaras distintas (el limite de escenas
                 las cuenta juntas: build_trailers.escena_llena) y momentos clave por texto (beso, anillos, pastel,
                 vals, brindis...) sin IntelliSearch -> suben la emocion.
    3. EMOCION   HSEmotion (enet_b0_8_best_vgaf.onnx, Apache 2.0) sobre las caras de YuNet (caras.detectar): alegria,
                 llanto, sorpresa -> los «mas emotivos» de la camara lenta.

CLIP corre en la GPU con el Python de CineCaptions (motor_clip.py, como servidor_gemma); HSEmotion en la CPU
(onnxruntime). Sin CLIP hace solo la emocion; sin nada, nada (el armado no cambia).

Queda en el cache de cada archivo: d["ia_tomas"] = {"v", "paso", "nota": [...], "emo": [...], "clave": [[t, que, p]],
"mom": {MAQUILLAJE, IGLESIA, FIESTA}} (fotos: un solo valor en cada lista) y las huellas en datos/analisis/huellas_tomas.json.

    analizar(tomas, log)  -> mira las que faltan (falta(d)); apagar() suelta la GPU
    TRAILER_IA_TOMAS=0 lo apaga
"""
import base64
import io
import json
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import rutas

VERSION = 2                     # 2: frases y umbral de los momentos clave afinados en la XV del 21-nov
PASO = 2.0                      # un cuadro cada 2 s
MAX_CUADROS = 240               # tomas muy largas: el paso crece (8 min a 2 s; una de 30 min, cada 7,5 s)
LADO = 960                      # los cuadros se leen asi (las caras chicas siguen viendose)
LADO_CLIP = 336                 # lo que viaja a CLIP (el lo deja en 224)
HILOS = 3                       # videos a la vez (caras y el oido tambien usan la CPU)
LOTE = 32                       # imagenes por pedido a CLIP
CLIP_CPU = False                # (30-nov) modo liviano con tarjeta de menos de 2,5 GB: CLIP en el procesador
EMO_MODELO = "enet_b0_8_best_vgaf.onnx"
ESTETICA = "sac+logos+ava1-l14-linearMSE.pth"
# HSEmotion (8 clases, AffectNet): Anger, Contempt, Disgust, Fear, Happiness, Neutral, Sadness, Surprise
EMO_PESO = (0.15, 0.0, 0.0, 0.2, 1.0, 0.0, 0.85, 0.6)
# probabilidad (entre todas las frases) desde la que se marca un momento clave. (30-nov, XV 21-nov) con 0,55 marco
# «pastel» en gente de pie junto a una mesa alta (0,56); el vals de la festejada dio 0,71 y 0,98. Con las frases de
# ahora, en las 370 tomas y fotos: unas tortugas como «primer baile» 0,65 y un señor bailando solo 0,68; lo bueno (vals
# con el papa, bendicion, abrazos, brindis, pastel) de 0,71 a 0,99
CLAVE_MIN = 0.70
# (etiqueta, frase para CLIP). Las de etiqueta None compiten pero no marcan (lo de todos los dias de un evento)
FRASES = (
    ("beso", "a photo of a bride and groom kissing"),
    ("anillos", "a close-up photo of hands exchanging wedding rings"),
    ("pastel", "a photo of people cutting a cake at a party"),
    ("primer baile", "a photo of a couple slow dancing together on the dance floor"),
    # (30-nov, XV 21-nov) «a girl in a ball gown dancing a waltz» dio 186 de 228 claves: cualquier vestido de XV (hasta
    # colgado, en el maquillaje, o visto desde el dron). Ahora pide bailar CON alguien y compite con el vestido quieto
    ("vals", "a photo of a girl in a ball gown dancing hand in hand with a man on the dance floor"),
    ("brindis", "a photo of people raising their glasses for a toast"),
    ("aplausos", "a photo of guests clapping and cheering"),
    ("llanto", "a photo of a person crying with emotion"),
    ("abrazo", "a photo of two people hugging emotionally"),
    ("bendicion", "a photo of a priest blessing a couple at the altar"),
    (None, "a photo of a ball gown dress hanging"),
    (None, "a photo of a girl in a ball gown posing for the camera"),
    (None, "a photo of a girl in a ball gown walking or standing"),
    (None, "an aerial photo taken by a drone"),
    (None, "a photo of animals, plants or nature"),
    (None, "a photo of people sitting in church pews"),
    (None, "a photo of people sitting at tables"),
    (None, "a photo of people standing and talking at a party"),
    (None, "a photo of a table with drinks or a photo booth"),
    (None, "a photo of people walking"),
    (None, "a photo of an empty room"),
    (None, "a photo of the floor"),
    (None, "a photo of decorations"),
    (None, "a photo of a woman getting her makeup done"),
    (None, "a photo of the inside of a church"),
    (None, "a photo of a party with colored lights"),
    (None, "a photo of a person talking"),
    (None, "a photo of a photographer holding a camera"),
)
MOMENTOS = (("MAQUILLAJE", "a photo of a woman getting ready, makeup and hair styling"),
            ("IGLESIA", "a photo of a religious ceremony inside a church"),
            ("FIESTA", "a photo of a reception party with guests, music and dancing"))

_m = {"proc": None, "probado": 0.0, "textos": None, "momentos": None}
_candado = threading.Lock()
_candado_huellas = threading.Lock()
_emo_ses = {}


def _modelo(nombre):
    return os.path.join(rutas.RECURSOS, "modelos", nombre)


def _python():
    if rutas.ES_MAC:
        py = os.path.expanduser("~/Library/Application Support/CineCaptions/motor_qwen/python/bin/python3.14")
    else:
        py = os.path.join(os.environ.get("LOCALAPPDATA", ""), "CineCaptions", "motor_qwen", "python", "python.exe")
    return py if os.path.exists(py) else None


def _clip_snapshot():
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    snaps = os.path.join(hub, "models--openai--clip-vit-large-patch14", "snapshots")
    try:
        carpetas = sorted((os.path.join(snaps, d) for d in os.listdir(snaps)), key=os.path.getmtime, reverse=True)
    except OSError:
        return None
    for c in carpetas:
        if all(os.path.exists(os.path.join(c, f)) for f in ("model.safetensors", "config.json", "tokenizer.json")):
            return c
    return None


def con_clip():
    return bool(_python() and _clip_snapshot())


def con_emocion():
    try:
        import onnxruntime  # noqa: F401
        import caras
    except Exception:
        return False
    return os.path.isfile(_modelo(EMO_MODELO)) and caras.disponible()


def disponible():
    return os.environ.get("TRAILER_IA_TOMAS") != "0" and (con_clip() or con_emocion())


def falta(d):
    x = d.get("ia_tomas") or {}
    return not d.get("error") and x.get("v") != VERSION


# --------------------------------------------------------------------------------------------------- CLIP (GPU)
_candado_arranque = threading.Lock()
_candado_usos = threading.Lock()
_usos = {"n": 0}


def usar():
    """(30-nov, revision) Alguien va a usar el motor CLIP (la IA de las tomas, la vista ligera): no se apaga hasta que
    todos lo suelten. Antes la IA de las tomas lo apagaba al terminar mientras la vista ligera seguia revisando."""
    with _candado_usos:
        _usos["n"] += 1


def soltar():
    """Lo deja de usar quien llamo usar(); el ultimo lo apaga (suelta la GPU)."""
    with _candado_usos:
        _usos["n"] = max(0, _usos["n"] - 1)
        ultimo = _usos["n"] == 0
    if ultimo:
        apagar()


def _arrancar(log=None):
    """El motor de CLIP vivo (True) o None si no se puede (se reintenta a los 2 min)."""
    p = _m["proc"]
    if p is not None and p.poll() is None:
        return True
    # (30-nov) la vista ligera y la IA de las tomas lo piden a la vez: el segundo ESPERA a que el primero lo cargue
    # (~10 s); antes salia «no se puede» y la toma quedaba sin revisar
    with _candado_arranque:
        return _arrancar_ya(log)


def _arrancar_ya(log=None):
    p = _m["proc"]
    if p is not None and p.poll() is None:
        return True
    if time.time() - _m["probado"] < 120:
        return False
    _m["probado"] = time.time()
    py, snap = _python(), _clip_snapshot()
    if not py or not snap:
        return False
    try:
        import vision_ia
        libs = vision_ia._libs_gemma(py, log)               # la misma carpeta con Pillow que usa Gemma
    except Exception:
        libs = None
    if not libs:
        return False
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONIOENCODING="utf-8")
    try:
        p = subprocess.Popen([py, rutas.codigo("motor_clip.py"), "--modelo", snap, "--libs", libs,
                              "--estetica", _modelo(ESTETICA), "--padre", str(os.getpid())]
                             + (["--cpu"] if CLIP_CPU else []),
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             env=env, text=True, encoding="utf-8", bufsize=1, creationflags=rutas.SIN_VENTANA)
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
    h.join(180)                                             # cargar CLIP L/14: ~10 s (la primera vez del disco, mas)
    try:
        ok = json.loads(r.get("linea") or "{}").get("listo")
    except ValueError:
        ok = False
    if not ok:
        try:
            p.kill()
        except OSError:
            pass
        return False
    _m["proc"] = p
    _m["probado"] = 0.0          # (30-nov, revision) los 2 min de espera son tras un FALLO; apagado a proposito, se
    #                              puede volver a encender ya (antes la vista ligera quedaba sin CLIP hasta 2 min)
    import atexit
    atexit.register(apagar)
    return True


def apagar():
    """Suelta la GPU (antes de que DaVinci arme y renderice)."""
    p, _m["proc"] = _m["proc"], None
    if p is None:
        return
    try:
        p.stdin.write('{"fin": 1}\n')
        p.stdin.flush()
        p.wait(5)
    except Exception:
        try:
            p.kill()
        except OSError:
            pass


def _pedir(carga):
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


def _vectores(lista64):
    import numpy as np
    return np.stack([np.frombuffer(base64.b64decode(x), np.float16).astype(np.float32) for x in lista64])


def _textos():
    if _m["textos"] is None:
        r = _pedir({"textos": [f for _, f in FRASES]})
        r2 = _pedir({"textos": [f for _, f in MOMENTOS]})
        if not r or not r2:
            return None, None
        _m["textos"], _m["momentos"] = _vectores(r["emb"]), _vectores(r2["emb"])
    return _m["textos"], _m["momentos"]


def _clip(imgs):
    """(huellas N x 768, notas N) de imagenes RGB (arrays) o (None, None)."""
    import numpy as np
    from PIL import Image
    hs, ns = [], []
    for k in range(0, len(imgs), LOTE):
        rutas.revisar_parada()
        lote = []
        for img in imgs[k:k + LOTE]:
            im = Image.fromarray(img)
            im.thumbnail((LADO_CLIP, LADO_CLIP))
            b = io.BytesIO()
            im.save(b, "JPEG", quality=90)
            lote.append(base64.b64encode(b.getvalue()).decode("ascii"))
        r = _pedir({"imgs": lote})
        if not r:
            return None, None
        hs.append(_vectores(r["emb"]))
        ns.extend(r.get("nota") or [None] * len(lote))
    return (np.concatenate(hs) if hs else None), ns


def _suave(p, logit=100.0):
    import numpy as np
    x = p * logit
    x = x - x.max(axis=1, keepdims=True)
    e = np.exp(x)
    return e / e.sum(axis=1, keepdims=True)


# --------------------------------------------------------------------------------------------- EMOCION (CPU)
def _emo_sesion():
    with _candado:
        if "s" not in _emo_ses:
            import onnxruntime as ort
            op = ort.SessionOptions()
            op.log_severity_level = 3
            op.intra_op_num_threads = 1
            _emo_ses["s"] = ort.InferenceSession(_modelo(EMO_MODELO), op, providers=["CPUExecutionProvider"])
        return _emo_ses["s"]


def emocion_de(img):
    """0-1: cuanta emocion (alegria, llanto, sorpresa) muestran las caras de la imagen RGB; None si no hay caras."""
    import numpy as np
    from PIL import Image
    import caras
    cajas = caras.detectar(img)
    if not cajas:
        return None
    h, w = img.shape[:2]
    recortes, pesos = [], []
    for x, y, cw, ch, _, _ in cajas[:6]:
        m = 0.12 * max(cw, ch)
        x0, y0 = max(0, int(x - m)), max(0, int(y - m))
        x1, y1 = min(w, int(x + cw + m)), min(h, int(y + ch + m))
        if x1 - x0 < 24 or y1 - y0 < 24:
            continue
        c = np.asarray(Image.fromarray(img[y0:y1, x0:x1]).resize((224, 224), Image.BILINEAR), np.float32) / 255.0
        c = (c - (0.485, 0.456, 0.406)) / (0.229, 0.224, 0.225)
        recortes.append(c.transpose(2, 0, 1))
        pesos.append(ch / float(h))
    if not recortes:
        return None
    s = _emo_sesion()
    sal = s.run(None, {s.get_inputs()[0].name: np.asarray(recortes, np.float32)})[0]
    sal = sal - sal.max(axis=1, keepdims=True)
    pr = np.exp(sal) / np.exp(sal).sum(axis=1, keepdims=True)
    por_cara = pr @ np.asarray(EMO_PESO, np.float32)
    # la cara mas grande pesa mas (la de primer plano es la que se ve), pero una emocion fuerte de fondo tambien cuenta
    pesos = np.asarray(pesos) / max(pesos)
    return round(float(max(por_cara * (0.6 + 0.4 * pesos))), 3)


# ------------------------------------------------------------------------------------------------- cuadros
def _cuadros(item):
    """[(t, RGB)] de un video, un cuadro cada `paso` s (solo los cuadros clave: rapido aun en 5,3K HEVC); o la foto."""
    import numpy as np
    from PIL import Image
    if item.get("tipo") == "foto":
        import caras
        return [(0.0, im) for im in caras._imagenes(item)[:1]], 0.0
    dur = float(item.get("dur") or 0.0)
    if dur <= 0.5:
        return [], PASO
    paso = max(PASO, dur / MAX_CUADROS)
    for antes in (["-hwaccel", "auto", "-skip_frame", "nokey"], []):
        try:
            r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error"] + antes + [
                "-i", item["ruta"], "-an", "-vf", "fps=1/%.3f:start_time=0,scale=%d:%d:force_original_aspect_ratio=decrease"
                % (paso, LADO, LADO), "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"],
                capture_output=True, timeout=max(120, dur * 2), creationflags=rutas.SIN_VENTANA)
        except (OSError, subprocess.SubprocessError):
            continue
        datos, out, i = r.stdout or b"", [], 0
        while True:
            a = datos.find(b"\xff\xd8", i)
            if a < 0:
                break
            b = datos.find(b"\xff\xd9\xff\xd8", a)
            b = len(datos) if b < 0 else b + 2
            try:
                out.append((round(len(out) * paso, 2), np.asarray(Image.open(io.BytesIO(datos[a:b])).convert("RGB"))))
            except Exception:
                pass
            i = b
        if len(out) >= max(1, int(dur / paso) // 2):
            return out, paso
    return [], paso


def cuadros_tramo(ruta, a, b, fps=4.0, lado=LADO_CLIP):
    """(30-nov, para calcar una referencia al cuadro) [(t, RGB)] del tramo [a, b] de un video, fps cuadros por segundo."""
    import numpy as np
    from PIL import Image
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.3f" % max(0.0, a), "-t",
                            "%.3f" % max(0.1, b - a), "-i", ruta, "-an", "-vf",
                            "fps=%g,scale=%d:%d:force_original_aspect_ratio=decrease" % (fps, lado, lado),
                            "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"],
                           capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
    except (OSError, subprocess.SubprocessError):
        return []
    datos, out, i = r.stdout or b"", [], 0
    while True:
        s = datos.find(b"\xff\xd8", i)
        if s < 0:
            break
        e = datos.find(b"\xff\xd9\xff\xd8", s)
        e = len(datos) if e < 0 else e + 2
        try:
            out.append((round(max(0.0, a) + len(out) / float(fps), 3),
                        np.asarray(Image.open(io.BytesIO(datos[s:e])).convert("RGB"))))
        except Exception:
            pass
        i = e
    return out


# --------------------------------------------------------------------------------------------------- huellas
def _huellas_ruta():
    return os.path.join(rutas.ANALISIS, "huellas_tomas.json")


def leer_huellas():
    """{clave nombre|tamaño: (tiempos, matriz N x 768 float32 de largo 1)} de lo ya mirado."""
    import numpy as np
    try:
        with open(_huellas_ruta(), encoding="utf-8") as f:
            j = json.load(f)
    except Exception:
        return {}
    out = {}
    for k, v in (j.get("h") or {}).items():
        try:
            m = np.frombuffer(base64.b64decode(v["q"]), np.int8).astype(np.float32).reshape(-1, 768)
            m /= np.maximum(1e-6, np.linalg.norm(m, axis=1, keepdims=True))
            out[k] = (v["t"], m)
        except Exception:
            pass
    return out


def _guardar_huellas(nuevas):
    import numpy as np
    with _candado_huellas:
        try:
            with open(_huellas_ruta(), encoding="utf-8") as f:
                j = json.load(f)
        except Exception:
            j = {}
        h = j.get("h") or {}
        for k, (t, m) in nuevas.items():
            q = np.clip(np.round(m * 127.0 / np.maximum(1e-6, np.abs(m).max(axis=1, keepdims=True))), -127, 127)
            h[k] = {"t": t, "q": base64.b64encode(q.astype(np.int8).tobytes()).decode("ascii")}
        try:
            os.makedirs(rutas.ANALISIS, exist_ok=True)
            with open(_huellas_ruta() + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"v": VERSION, "h": h}, f)
            os.replace(_huellas_ruta() + ".tmp", _huellas_ruta())
        except OSError:
            pass


def _clave(ruta):
    return "%s|%d" % (os.path.basename(ruta), os.path.getsize(ruta))


# ----------------------------------------------------------------------------------------------- el analisis
def mirar(d, clip=True, emo=True):
    """Lo de un archivo (d: item del cache con ruta, tipo, dur): (resultado para d["ia_tomas"], huellas o None)."""
    import numpy as np
    cuadros, paso = _cuadros(d)
    if not cuadros:
        raise RuntimeError("sin cuadros de %s" % os.path.basename(d["ruta"]))
    res = {"v": VERSION, "paso": paso, "nota": [], "emo": [], "clave": [], "mom": {}}
    emos = []
    if emo:
        for t, img in cuadros:
            rutas.revisar_parada()
            try:
                emos.append(emocion_de(img))
            except Exception:
                emos.append(None)
    res["emo"] = [round(e, 3) if e is not None else 0.0 for e in emos]
    hs = None
    if clip:
        hs, notas = _clip([img for _, img in cuadros])
        if hs is not None:
            res["nota"] = [round(n, 2) if n is not None else None for n in notas]
            txt, mom = _textos()
            if txt is not None:
                pr = _suave(hs @ txt.T)
                for j, (t, _) in enumerate(cuadros):
                    k = int(np.argmax(pr[j]))
                    if FRASES[k][0] and pr[j, k] >= CLAVE_MIN:
                        res["clave"].append([t, FRASES[k][0], round(float(pr[j, k]), 2)])
                pm = _suave(hs @ mom.T).mean(axis=0)
                res["mom"] = {MOMENTOS[k][0]: round(float(pm[k]), 3) for k in range(len(MOMENTOS))}
    return res, (None if hs is None else ([t for t, _ in cuadros], hs))


def analizar(tomas, log=print):
    """tomas: items del cache (con ruta, tipo, dur). Mira las que faltan y deja d["ia_tomas"] en cada una."""
    if not disponible():
        return 0
    faltan = [d for d in tomas if falta(d)]
    if not faltan:
        return 0
    clip = con_clip() and _arrancar(log)
    emo = con_emocion()
    if not clip and not emo:
        return 0
    t0 = dicho = time.time()
    nv = sum(1 for d in faltan if d.get("tipo") != "foto")
    log("IA de las tomas: %s en %d videos y %d fotos…" % (
        " y ".join(x for x, s in (("belleza y momentos clave (CLIP)", clip), ("emoción en las caras", emo)) if s),
        nv, len(faltan) - nv))
    huellas, hechos = {}, 0

    def uno(d):
        rutas.revisar_parada()
        try:
            return d, mirar(d, clip, emo)
        except rutas.Detenido:
            raise
        except Exception:
            return d, None

    with ThreadPoolExecutor(HILOS) as ex:
        for n, (d, r) in enumerate(ex.map(uno, faltan), 1):
            if r is not None:
                d["ia_tomas"] = r[0]
                hechos += 1
                if r[1] is not None:
                    try:
                        huellas[_clave(d["ruta"])] = r[1]
                    except OSError:
                        pass
            if len(huellas) >= 40:
                _guardar_huellas(huellas)
                huellas = {}
            if n == len(faltan) or time.time() - dicho >= 6.0:
                dicho = time.time()
                log("  IA de las tomas %d/%d" % (n, len(faltan)))
    if huellas:
        _guardar_huellas(huellas)
    claves = sum(len((d.get("ia_tomas") or {}).get("clave") or []) for d in faltan)
    log("IA de las tomas lista en %.0f s: %d archivos, %d momentos clave vistos." % (time.time() - t0, hechos, claves))
    return hechos

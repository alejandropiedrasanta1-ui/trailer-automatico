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
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import rutas

VERSION = 4                     # 2: frases y umbral de los momentos clave afinados en la XV del 21-nov
#                                 3 (7-dic): los momentos de una boda y unos XV (velas, zapatillas, corona, arras...)
#                                 4 (7-dic): umbral propio de la «entrada» (CLAVE_MIN_POR)
VERSION_SOLO_FRASES = (2, 3)    # de estas a VERSION solo cambian las frases: se recalcula con la huella guardada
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
# (7-dic, MEDIDO en la boda del 28-nov) «entrada» con 0,70 marcaba 74 archivos (cualquier foto de la novia caminando);
# desde 0,85 quedan 30 y el tramo más denso es la entrada de verdad (analizar_material.UNICOS deja solo ese)
CLAVE_MIN_POR = {"entrada": 0.85}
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
    # (7-dic, la persona: «en el análisis de las tomas debes saber qué es cada momento para armar la historia») lo que
    # pasa en una boda y unos XV en Guatemala, en el orden del día (build_trailers.EN_VIVO_CLAVE_ORDEN)
    ("entrada", "a photo of a bride walking down the church aisle on her father's arm"),
    ("arras", "a close-up photo of a groom pouring gold coins into the bride's hands"),
    ("lazo", "a photo of a bride and groom kneeling at the altar with a rosary lasso over their shoulders"),
    ("firma", "a photo of a couple signing a marriage certificate at a table"),
    ("salida", "a photo of newlyweds walking out while guests throw petals, rice or confetti at them"),
    ("zapatillas", "a photo of a father kneeling and changing the shoes of a girl in a ball gown"),
    ("corona", "a photo of a girl in a ball gown receiving a tiara crown on her head"),
    ("muneca", "a photo of a girl in a ball gown holding a doll"),
    ("velas", "a photo of a girl in a ball gown with family members holding lit candles"),
    ("sorpresa", "a photo of a group of young people performing a choreographed dance on the dance floor"),
    ("ramo", "a photo of a bride tossing her bouquet to a group of single women"),
    ("liga", "a photo of a groom removing the garter from the bride's leg"),
    ("hora loca", "a photo of a crazy party with people in funny hats, masks, wigs and glow sticks"),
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
# (1.9.28) GENTE: cuanto de cada cuadro es de PERSONAS (CLIP, suave contra cosas sin nadie). MEDIDO en el de 1 min de la
# boda 14-nov: 43-48 de 60 s eran sillas vacias, el arco, letreros, el vestido colgado (lo quieto y nitido gana al
# puntaje); un video de evento cuenta lo que hace la GENTE
GENTE_SI = ("a photo of people at a wedding or party", "a photo of a bride", "a close-up photo of a person's face",
            "a photo of a couple", "a photo of guests dancing or celebrating", "a photo of a person getting ready")
GENTE_NO = ("a photo of empty chairs", "a photo of decorations without people", "a photo of a dress hanging",
            "a photo of a sign or a picture frame", "a photo of a cake or a table without people",
            "a photo of plants, flowers or a garden without people", "a photo of an empty room or venue")
# (7-dic, la persona viendo las vistas previas de las plantillas automáticas: «hay tomas incoherentes, debes analizarlo
# bien») FESTEJADA: cuánto de cada cuadro es de la festejada / los novios (CLIP, suave contra lo que no lo es). MEDIDO
# en 29 tramos de la boda del 28-nov vistos a ojo: los 15 de los novios (firmando, en el altar, el beso, la bendición,
# cortando el pastel, la novia arreglándose) 0,55-0,99; los 14 sin ellos (el paje, la planta del árbol, la señora al
# teléfono, la mesa de regalos, testigos firmando, invitadas de espaldas) 0,00-0,48. Con «los novios firmando» en las de
# sí, los testigos firmando salían de ella (0,8-1,0): por eso la firma va como «el novio firmando junto a la novia de
# velo». El «prota» del archivo (por caras) fallaba: el beso con velo no era de ella. En res["festejada"], 0-1 por
# cuadro; FESTEJADA_V sube si cambian las frases (se recalcula con la huella guardada)
FESTEJADA_SI = ("a photo of a bride in a white wedding dress", "a photo of the bride and groom together",
                "a photo of a groom next to his bride", "a photo of a quinceanera girl in a ball gown",
                "a photo of a bride and groom cutting their wedding cake", "a photo of a bride with a veil",
                "a photo of a groom signing next to his bride in a white veil")
FESTEJADA_NO = ("a photo of wedding guests sitting at tables", "a photo of a woman talking on a telephone",
                "a photo of guests standing and chatting", "a photo of a table with objects and decorations",
                "a photo of trees and a path outdoors", "a photo of a little boy in a suit",
                "a photo of an older woman", "a photo of a wedding guest in an elegant dress",
                "a photo of a plant in a pot", "a photo of a building from above",
                "a photo of a guest signing a document", "a photo of a woman in a black dress seen from behind")
FESTEJADA_V = 1
# (15-dic, mejora 1444 de las 1000) fotos impresas, cuadros y pantallas no son la festejada. MEDIDO con las huellas
# guardadas de la boda 14-nov (2.052 cuadros; hoja de los 41 que cruzan 0,5, armar_ref.FESTEJADA_MIN): 40 dejan de
# contar y 39 eran anillos en su caja, letreros, las letras LOVE, la mesa con la foto de los novios y sillas; 1 de los
# novios bajó 0,50 -> 0,49. Con ella encendida la versión es FESTEJADA_V + 1 (_refestejada lo recalcula con la huella)
FESTEJADA_NO_1444 = ("a framed photograph on a table", "a printed photo held in hands", "a picture on a screen")


def _con_1444():
    try:
        import mejoras
        return mejoras.activa(1444)
    except Exception:
        return True


def festejada_v():
    """La versión de «festejada» de hoy (FESTEJADA_V, +1 con las negativas de la mejora 1444)."""
    return FESTEJADA_V + (1 if _con_1444() else 0)


def _festejada_no():
    return tuple(FESTEJADA_NO) + (FESTEJADA_NO_1444 if _con_1444() else ())


# (1.9.28) CALIDAD con SigLIP 2 (como CLIP-IQA: cada cuadro contra pares de frases buena / mala; DOVER, que lo hace con
# una red propia, tiene licencia solo para uso no comercial): 0-1 por cuadro en res["cal"]
CALIDAD = (("a sharp, in focus, high quality photo", "a blurry, out of focus, low quality photo"),
           ("a well exposed photo with nice light", "a dark, underexposed or overexposed photo"),
           ("a clean, clear photo", "a grainy, noisy photo"),
           ("a well framed, beautiful photo", "a badly framed photo of nothing in particular"))
MOMENTOS = (("MAQUILLAJE", "a photo of a woman getting ready, makeup and hair styling"),
            ("IGLESIA", "a photo of a religious ceremony inside a church"),
            ("FIESTA", "a photo of a reception party with guests, music and dancing"))

_m = {"proc": None, "probado": 0.0, "textos": None, "momentos": None}
_candado = threading.Lock()
_candado_huellas = threading.Lock()
_emo_ses = {}


def _modelo(nombre):
    return os.path.join(rutas.RECURSOS, "modelos", nombre)


# (1-dic) Primero lo PROPIO (DATOS/ia: el motor y los modelos que el programa baja solo, ia_propia) y despues lo de
# CineCaptions (motor_qwen y la cache de Hugging Face)
def _python():
    return __import__("ia_propia").python_torch()


def _clip_snapshot():
    return __import__("ia_propia").modelo("clip")


def _siglip_snapshot():
    """(1.9.28) SigLIP 2 (google/siglip2-base-patch16-224, 1,5 GB) o None."""
    return __import__("ia_propia").modelo("siglip")


def _wavlm_snapshot():
    return __import__("ia_propia").modelo("wavlm")


def con_voces():
    """(1.9.28) Huella de voz (WavLM x-vector, hablantes.py) disponible."""
    return bool(_python() and _clip_snapshot() and _wavlm_snapshot())


def huellas_voz(audios):
    """(1.9.28) Huella de voz (largo 1) de cada trozo de audio (float32 16 kHz) o None."""
    import numpy as np
    if not audios or not _arrancar(None):
        return None
    r = _pedir({"voces": [base64.b64encode(np.asarray(a, np.float32).tobytes()).decode("ascii") for a in audios]})
    return _vectores(r["emb"]) if r else None


_CON_CLIP = [None, 0.0]


def con_clip():
    # (14-dic, MEDIDO: falta() lo pregunta por cada archivo —885 en la boda— y cada vez miraba el disco: 1,6 s por pasada
    # del análisis) la respuesta vale 30 s
    import time
    if _CON_CLIP[0] is None or time.time() - _CON_CLIP[1] > 30.0:
        _CON_CLIP[:] = [bool(_python() and _clip_snapshot()), time.time()]
    return _CON_CLIP[0]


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
    if d.get("error"):
        return False
    # (8-dic, VISTO en la boda del 27-nov: un video de 0,1 s «faltaba» en CADA armado, y por él se cargaba CLIP ~9 s y
    # se llenaba la tarjeta justo antes de DaVinci) un video sin cuadros que mirar (_cuadros: dur <= 0,5 s) no falta
    if d.get("tipo") != "foto" and float(d.get("dur") or 0.0) <= 0.5:
        return False
    if x.get("v") != VERSION:
        return True
    # (1.9.28) sin «gente» (de CLIP) o mirado sin SigLIP 2 y ahora esta: se vuelve a mirar
    if "gente" not in x and con_clip():
        return True
    if x.get("festejada_v") != festejada_v() and con_clip():   # (7-dic) con su huella (_refestejada) o mirándola
        return True
    # (2-dic, VISTO al rearmar la boda 14-nov: sus huellas ya no estaban en huellas_tomas.json y variar_por_imagen no
    # podía ver que el vestido colgado salía 9 veces) mirado, pero sin su huella guardada: se vuelve a mirar
    if con_clip() and d.get("ruta") and not _tiene_huella(d["ruta"]):
        return True
    return not x.get("sig") and os.environ.get("TRAILER_SIGLIP") != "0" and _siglip_snapshot() is not None         and con_clip()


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
        apagar(esperar=False)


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
    if libs is None:
        return False
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONIOENCODING="utf-8")
    try:
        sig = _siglip_snapshot() if os.environ.get("TRAILER_SIGLIP") != "0" else None
        wav = _wavlm_snapshot()
        p = subprocess.Popen([py, rutas.codigo("motor_clip.py"), "--modelo", snap, "--libs", libs,
                              "--estetica", _modelo(ESTETICA), "--padre", str(os.getpid())]
                             + (["--cpu"] if CLIP_CPU else []) + (["--siglip", sig] if sig else [])
                             # (3-dic) sin NVIDIA: la huella por ONNX Runtime (DirectML o el procesador), aqui el .onnx
                             + ["--onnx", os.path.join(__import__("ia_propia").CARPETA, "onnx")]
                             + (["--wavlm", wav] if wav else []),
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
        listo = json.loads(r.get("linea") or "{}")
        ok = listo.get("listo")
        _m["siglip"] = bool(listo.get("siglip"))
        _m["onnx"] = listo.get("onnx")                      # (3-dic) DmlExecutionProvider / CPUExecutionProvider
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


def apagar(esperar=True):
    """Suelta la GPU (antes de que DaVinci arme y renderice). (1-dic, sesion principal: «ia_tomas.soltar 13,9 s
    esperando que la IA se apague» en cada armado) esperar=False: se le pide que termine y la espera (hasta 5 s, luego
    se cierra a la fuerza: es un proceso NUESTRO) va en otro hilo; el armado sigue. Lo que suelta la memoria de video
    tarda menos que planear y abrir DaVinci."""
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
        threading.Thread(target=fin, daemon=True, name="ia_tomas_apagar").start()


def _pedir(carga, limite_s=300.0):
    # (8-dic) con tope, como ia_local._pedir: un motor que no contesta ya no deja el armado parado para siempre
    if not _candado.acquire(timeout=limite_s):
        return None
    try:
        p = _m["proc"]
        if p is None or p.poll() is not None:
            return None
        try:
            p.stdin.write(json.dumps(carga) + "\n")
            p.stdin.flush()
            res = {}
            h = threading.Thread(target=lambda: res.update(linea=p.stdout.readline()), daemon=True)
            h.start()
            h.join(limite_s)
            if h.is_alive():                      # colgado: se apaga; dos veces = sin él el resto del armado
                try:
                    p.kill()
                except OSError:
                    pass
                _m["proc"] = None
                _m["colgados"] = _m.get("colgados", 0) + 1
                _m["probado"] = time.time() if _m["colgados"] < 2 else float("inf")
                return None
            r = json.loads(res.get("linea") or "{}")
        except Exception:
            return None
    finally:
        _candado.release()
    return None if r.get("error") else r


def _vectores(lista64):
    import numpy as np
    return np.stack([np.frombuffer(base64.b64decode(x), np.float16).astype(np.float32) for x in lista64])


def _textos_gente():
    if _m.get("gente") is None:
        r = _pedir({"textos": list(GENTE_SI) + list(GENTE_NO)})
        if not r:
            return None
        _m["gente"] = _vectores(r["emb"])
    return _m["gente"]


def _textos_festejada():
    v = festejada_v()
    if _m.get("festejada") is None or _m.get("festejada_tv") != v:
        r = _pedir({"textos": list(FESTEJADA_SI) + list(_festejada_no())})
        if not r:
            return None
        _m["festejada"], _m["festejada_tv"] = _vectores(r["emb"]), v
    return _m["festejada"]


def festejada_de(hs):
    """0-1 por huella de CLIP: cuánto es de la festejada / los novios (contra invitados, cosas, plantas, el lugar)."""
    t = _textos_festejada()
    if t is None or hs is None:
        return None
    pr = _suave(hs @ t.T)
    return pr[:, :len(FESTEJADA_SI)].sum(axis=1)


def gente_de(hs):
    """0-1 por huella de CLIP: cuanto es de personas (contra lo mismo sin nadie)."""
    import numpy as np
    t = _textos_gente()
    if t is None or hs is None:
        return None
    pr = _suave(hs @ t.T)
    return pr[:, :len(GENTE_SI)].sum(axis=1)


def _textos():
    if _m["textos"] is None:
        r = _pedir({"textos": [f for _, f in FRASES]})
        r2 = _pedir({"textos": [f for _, f in MOMENTOS]})
        if not r or not r2:
            return None, None
        _m["textos"], _m["momentos"] = _vectores(r["emb"]), _vectores(r2["emb"])
    return _m["textos"], _m["momentos"]


def _textos_siglip():
    """(1.9.28) {"frases", "momentos", "calidad": [(buena, mala)], "escala", "sesgo"} de SigLIP 2 o None."""
    if _m.get("sig_textos") is None and _m.get("siglip"):
        r = _pedir({"textos2": [f for _, f in FRASES] + [f for _, f in MOMENTOS] +
                    [x for par in CALIDAD for x in par]})
        if r:
            v = _vectores(r["emb"])
            a, b = len(FRASES), len(FRASES) + len(MOMENTOS)
            _m["sig_textos"] = {"frases": v[:a], "momentos": v[a:b], "calidad": v[b:], "escala": r["escala"],
                                "sesgo": r["sesgo"]}
    return _m.get("sig_textos")


def _clip(imgs, con_sig=None):
    """(huellas N x 768, notas N) de imagenes RGB (arrays) o (None, None). con_sig: una lista donde quedan las huellas
    de SigLIP 2 (si esta cargado)."""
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
        if con_sig is not None and r.get("emb2"):
            con_sig.append(_vectores(r["emb2"]))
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
            import rendimiento
            _emo_ses["s"] = rendimiento.sesion_onnx(_modelo(EMO_MODELO), 1, HILOS)     # (4-dic) DirectML si rinde
        return _emo_ses["s"]


EMO_CARA_MIN = 0.04             # (3-dic) alto mínimo de la cara (parte del cuadro) para medir su emoción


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
        # (3-dic, MEDIDO en la boda 14-nov: emoción 0,98-1,00 en tomas de invitados lejos y en una foto impresa sobre
        # la mesa) caras de menos del EMO_CARA_MIN del alto no dicen nada: fuera
        if x1 - x0 < 24 or y1 - y0 < 24 or ch < EMO_CARA_MIN * h:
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


# (14-dic, VISTO en la boda 14-nov: 51 de sus 88 videos sin huella para el armado —las letras LOVE de la 043 y la 044
# salían seguidas porque apartar_iguales no tenía con qué compararlas—) al escribir los metadatos dentro del archivo
# su tamaño cambia unos bytes (76-230) y la clave «nombre|tamaño» se pasa en los .json; huellas_tomas.json quedó con
# los tamaños de antes (la IA de las tomas guarda las claves que calculó al mirar). Una clave que no está se busca
# con el MISMO nombre y un tamaño a no más de HUELLA_TOLERA bytes (la más cercana). Y un video o dron renombrado
# otra vez mientras la IA lo miraba (8 de esa boda: «VIDEO HORIZONTAL 058 (CEREMONIA).mp4» -> «... 058 B-ROLL ...
# (FIESTA) - USAR ...»), con el mismo número de toma y ese tamaño (en videos de decenas de MB no se confunde; las
# fotos, de pocos MB y con números que se repiten en cada evento, no).
HUELLA_TOLERA = 4096
_TOMA_PROPIA = re.compile(r"^((?:VIDEO HORIZONTAL|VIDEO VERTICAL|DRON) \d{3,})\b", re.I)


def clave_parecida(clave, claves):
    """La clave guardada de ese archivo aunque su tamaño haya cambiado unos bytes (ver arriba), o None. `claves`: un
    índice de indice_claves() o cualquier colección de claves (se indexa al vuelo)."""
    if not clave or "|" not in clave:
        return None
    nombre, _, tam = clave.rpartition("|")
    try:
        tam = int(tam)
    except ValueError:
        return None
    idx = claves if isinstance(claves, _IndiceClaves) else indice_claves(claves)
    for lista in (idx.get(nombre, ()), idx.get(_toma_propia(nombre), ())):
        mejor = None
        for t, k in lista:
            d = abs(t - tam)
            if d <= HUELLA_TOLERA and (mejor is None or d < mejor[0]):
                mejor = (d, k)
        if mejor:
            return mejor[1]
    return None


def _toma_propia(nombre):
    m = _TOMA_PROPIA.match(nombre or "")
    return ("#toma", m.group(1).upper()) if m else None


class _IndiceClaves(dict):
    pass


def indice_claves(claves):
    """{nombre: [(tamaño, clave)]} de unas claves «nombre|tamaño»."""
    idx = _IndiceClaves()
    for k in claves:
        nombre, _, tam = str(k).rpartition("|")
        try:
            t = int(tam)
        except ValueError:
            continue
        idx.setdefault(nombre, []).append((t, k))
        toma = _toma_propia(nombre)
        if toma:
            idx.setdefault(toma, []).append((t, k))
    return idx


class Huellas(dict):
    """Las huellas guardadas: .get(clave) encuentra también la de un archivo que cambió unos bytes (clave_parecida)."""
    _idx = None

    def _guardada(self, clave):
        if dict.__contains__(self, clave):
            return clave
        if self._idx is None:
            self._idx = indice_claves(self.keys())
        return clave_parecida(clave, self._idx) if isinstance(clave, str) else None

    def get(self, clave, defecto=None):
        k = self._guardada(clave)
        return dict.get(self, k, defecto) if k else defecto

    def __contains__(self, clave):                    # armar_ref: «k in hs and hs[k]»
        return self._guardada(clave) is not None

    def __missing__(self, clave):
        k = self._guardada(clave)
        if k is None:
            raise KeyError(clave)
        return dict.__getitem__(self, k)


def leer_huellas():
    """{clave nombre|tamaño: (tiempos, matriz N x 768 float32 de largo 1)} de lo ya mirado (Huellas: .get tolera que
    el archivo haya cambiado unos bytes)."""
    import numpy as np
    try:
        with open(_huellas_ruta(), encoding="utf-8") as f:
            j = json.load(f)
    except Exception:
        return Huellas()
    out = Huellas()
    for k, v in (j.get("h") or {}).items():
        try:
            m = np.frombuffer(base64.b64decode(v["q"]), np.int8).astype(np.float32).reshape(-1, 768)
            m /= np.maximum(1e-6, np.linalg.norm(m, axis=1, keepdims=True))
            out[k] = (v["t"], m)
        except Exception:
            pass
    return out


class _CandadoArchivo:
    """(3-dic) Candado ENTRE PROCESOS para huellas_tomas.json. VISTO en la boda 14-nov: el preanálisis (ventana) y el
    armado (otro proceso) guardaban a la vez: cada uno leía, agregaba lo suyo y escribía, y el último borraba lo del otro
    (64 de 87 tomas sin huella: sin ellas no hay variedad por imagen ni se ve el piso). Un archivo .lock creado en
    exclusiva; uno de más de 60 s es de un proceso que murió."""
    def __init__(self, ruta, espera=20.0):
        self.ruta, self.espera, self.fd = ruta + ".lock", espera, None

    def __enter__(self):
        fin = time.time() + self.espera
        while True:
            try:
                self.fd = os.open(self.ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.ruta) > 60:
                        os.remove(self.ruta)
                        continue
                except OSError:
                    pass
                if time.time() > fin:
                    return self                  # no se espera para siempre: se guarda igual
                time.sleep(0.1)
            except OSError:
                return self

    def __exit__(self, *a):
        if self.fd is not None:
            try:
                os.close(self.fd)
                os.remove(self.ruta)
            except OSError:
                pass


def _guardar_huellas(nuevas):
    import numpy as np
    with _candado_huellas, _CandadoArchivo(_huellas_ruta()):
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


_CLAVES_HUELLAS = {"mtime": None, "claves": frozenset()}


def _tiene_huella(ruta):
    """(2-dic) ¿Está la huella de CLIP de este archivo en huellas_tomas.json? (las claves se leen una vez por cambio)."""
    try:
        mt = os.path.getmtime(_huellas_ruta())
    except OSError:
        return False
    if _CLAVES_HUELLAS["mtime"] != mt:
        try:
            with open(_huellas_ruta(), encoding="utf-8") as f:
                _CLAVES_HUELLAS["claves"] = frozenset((json.load(f).get("h") or {}).keys())
        except Exception:
            _CLAVES_HUELLAS["claves"] = frozenset()
        _CLAVES_HUELLAS["mtime"] = mt
        _CLAVES_HUELLAS["idx"] = None
    try:
        k = _clave(ruta)
    except OSError:
        return True                              # no se puede leer el archivo: no se pide otra vez
    if k in _CLAVES_HUELLAS["claves"]:
        return True
    # (14-dic) con unos bytes de más o de menos (los metadatos escritos dentro): ya la tiene, no se vuelve a mirar
    if _CLAVES_HUELLAS.get("idx") is None:
        _CLAVES_HUELLAS["idx"] = indice_claves(_CLAVES_HUELLAS["claves"])
    return clave_parecida(k, _CLAVES_HUELLAS["idx"]) is not None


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
        sigs = []
        hs, notas = _clip([img for _, img in cuadros], sigs)
        st = _textos_siglip() if sigs else None
        if hs is not None and st is not None and sum(len(x) for x in sigs) == len(cuadros):
            # (1.9.28) SigLIP 2, solo la CALIDAD (pares buena / mala). MEDIDO en 256 cuadros de la boda 14-nov: lo peor
            # fue piso, barridos y desenfoque; lo mejor, detalles nitidos (correlacion con LAION 0,16: mide otra cosa).
            # Los momentos clave siguen con CLIP: con SigLIP, en 6 cuadros revisados a ojo, CLIP acerto 3 y SigLIP 1
            sg = np.concatenate(sigs)
            cal = sg @ st["calidad"].T * st["escala"]
            dif = cal[:, 0::2] - cal[:, 1::2]
            res["cal"] = [round(float(x), 3) for x in (1.0 / (1.0 + np.exp(-dif))).mean(axis=1)]
            res["sig"] = 1
        if hs is not None:
            res["nota"] = [round(n, 2) if n is not None else None for n in notas]
            g = gente_de(hs)
            if g is not None:
                res["gente"] = [round(float(x), 3) for x in g]
            f = festejada_de(hs)
            if f is not None:
                res["festejada"] = [round(float(x), 3) for x in f]
                res["festejada_v"] = festejada_v()
            txt, mom = _textos()
            if txt is not None:
                pr = _suave(hs @ txt.T)
                for j, (t, _) in enumerate(cuadros):
                    k = int(np.argmax(pr[j]))
                    if FRASES[k][0] and pr[j, k] >= max(CLAVE_MIN, CLAVE_MIN_POR.get(FRASES[k][0], 0.0)):
                        res["clave"].append([t, FRASES[k][0], round(float(pr[j, k]), 2)])
                pm = _suave(hs @ mom.T).mean(axis=0)
                res["mom"] = {MOMENTOS[k][0]: round(float(pm[k]), 3) for k in range(len(MOMENTOS))}
    return res, (None if hs is None else ([t for t, _ in cuadros], hs))


def claves_de(ts, hs):
    """[[t, clave, prob]] de los momentos clave de unas huellas de CLIP (las frases de hoy)."""
    import numpy as np
    txt, _mom = _textos()
    if txt is None:
        return None
    pr = _suave(hs @ txt.T)
    out = []
    for j, t in enumerate(ts):
        k = int(np.argmax(pr[j]))
        if FRASES[k][0] and pr[j, k] >= max(CLAVE_MIN, CLAVE_MIN_POR.get(FRASES[k][0], 0.0)):
            out.append([t, FRASES[k][0], round(float(pr[j, k]), 2)])
    return out


def _reclaves(tomas, log=print):
    """(7-dic) Las tomas miradas con una VERSION que solo difiere en las frases (VERSION_SOLO_FRASES) y con su huella
    guardada: los momentos clave se recalculan con esa huella (segundos) en vez de volver a mirar cada video (minutos).
    Devuelve cuántas quedaron al día."""
    viejas = [d for d in tomas if (d.get("ia_tomas") or {}).get("v") in VERSION_SOLO_FRASES and d.get("ruta")]
    if not viejas or not con_clip():
        return 0
    hs_todas = leer_huellas()
    con_h = []
    for d in viejas:
        try:
            h = hs_todas.get(_clave(d["ruta"]))
        except OSError:
            h = None
        if h is not None and len(h[0]) == len(h[1]):
            con_h.append((d, h))
    if not con_h or not _arrancar(log):
        return 0
    n = 0
    for d, (ts, hs) in con_h:
        rutas.revisar_parada()
        cl = claves_de(ts, hs)
        if cl is None:
            break
        d["ia_tomas"] = dict(d["ia_tomas"], v=VERSION, clave=cl)
        d["ia_tomas"].pop("clave_fuera", None)
        n += 1
    if n:
        log("IA de las tomas: momentos de boda y XV puestos al día en %d archivos (con su huella, sin volver a mirar)." % n)
    return n


def _refestejada(tomas, log=print):
    """(7-dic) Las tomas ya miradas (VERSION de hoy) sin «festejada» y con su huella guardada: se calcula con esa huella
    (segundos) en vez de volver a mirar cada video. Devuelve cuántas quedaron al día."""
    import numpy as np
    fv = festejada_v()
    sin = [d for d in tomas if (d.get("ia_tomas") or {}).get("v") == VERSION
           and d["ia_tomas"].get("festejada_v") != fv and d.get("ruta")]
    if not sin or not con_clip():
        return 0
    hs_todas = leer_huellas()
    con_h = []
    for d in sin:
        try:
            h = hs_todas.get(_clave(d["ruta"]))
        except OSError:
            h = None
        if h is not None and len(h[0]) == len(h[1]) and len(h[0]):
            con_h.append((d, h))
    if not con_h or not _arrancar(log):
        return 0
    n = 0
    for d, (_ts, hs) in con_h:
        rutas.revisar_parada()
        f = festejada_de(np.asarray(hs, dtype=np.float32))
        if f is None:
            break
        d["ia_tomas"] = dict(d["ia_tomas"], festejada=[round(float(x), 3) for x in f], festejada_v=fv)
        n += 1
    if n:
        log("IA de las tomas: dónde salen la festejada / los novios, en %d archivos (con su huella, sin volver a mirar)."
            % n)
    return n


def analizar(tomas, log=print):
    """tomas: items del cache (con ruta, tipo, dur). Mira las que faltan y deja d["ia_tomas"] en cada una."""
    if not disponible():
        return 0
    try:                                     # (7-dic) solo cambiaron las frases: con la huella guardada, sin volver a mirar
        _reclaves([d for d in tomas if falta(d)], log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: los momentos nuevos se miran de nuevo toma por toma (%s)" % ex)
    try:                                     # (7-dic) dónde sale la festejada: también con la huella guardada
        _refestejada([d for d in tomas if falta(d)], log)
    except rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: la festejada se mira de nuevo toma por toma (%s)" % ex)
    faltan = [d for d in tomas if falta(d)]
    if not faltan:
        return 0
    clip = con_clip() and _arrancar(log)
    emo = con_emocion()
    if not clip and not emo:
        return 0
    global PASO, MAX_CUADROS
    if clip and CLIP_CPU and _m.get("onnx") == "DmlExecutionProvider":
        # (4-dic) el liviano miraba un cuadro cada 8 s porque CLIP iba en el procesador (~0,7 s por cuadro); con DirectML
        # va en la tarjeta (0,04 s): lo mismo que el liviano con NVIDIA
        PASO, MAX_CUADROS = min(PASO, 4.0), max(MAX_CUADROS, 120)
    t0 = dicho = time.time()
    nv = sum(1 for d in faltan if d.get("tipo") != "foto")
    donde = {"DmlExecutionProvider": " con la tarjeta (DirectML)", "CPUExecutionProvider": " en el procesador (ONNX)"}
    log("IA de las tomas: %s en %d videos y %d fotos%s…" % (
        " y ".join(x for x, s in (("belleza y momentos clave (CLIP)", clip), ("emoción en las caras", emo)) if s),
        nv, len(faltan) - nv, donde.get(_m.get("onnx"), "") if clip else ""))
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

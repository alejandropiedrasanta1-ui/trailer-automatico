# -*- coding: utf-8 -*-
"""
ia_local.py - Las IAs que corren en el Python de torchvision (motor_local.py en DATOS/ia_local/venv): las personas enteras
(D-FINE + ViTPose++), SAM 2.1, Depth Anything 3, LR-ASD, Qwen3 1,7B.

(25-dic) Van en el instalador, con el Python de todas las IA (DATOS/ia/motor). Del 1 al 24-dic fueron solo de la PC de la
persona, en DATOS/ia_local/venv, por YOLO (AGPL), que ya no está. Sin ese Python todo esto no hace nada: el programa sigue
igual. TRAILER_IA_LOCAL=0 lo apaga.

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


def _python():
    """El Python de estas IA. (25-dic) El de todas, DATOS/ia/motor, que viene con el instalador (paquete_ia.py), si ya trae lo que piden; si
    no, el que tuvo esta PC para ellas solas (DATOS/ia_local/venv)."""
    base = os.path.join(rutas.DATOS, "ia", "motor", "python")
    propio, sitio = (os.path.join(base, "python.exe"), os.path.join(base, "Lib", "site-packages")) if os.name == "nt" else \
        (os.path.join(base, "bin", "python3.14"), os.path.join(base, "lib", "python3.14", "site-packages"))
    if os.path.isfile(propio) and all(os.path.isdir(os.path.join(sitio, x)) for x in ("torchvision", "cv2", "scipy")):
        return propio
    return os.path.join(CARPETA, "venv", *(("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")))


PYTHON = _python()

_m = {"proc": None, "probado": 0.0}
_candado = threading.Lock()
_candado_arranque = threading.Lock()
# (8-dic, VISTO en la prueba BODA-19: 20 min parado en «Escuchando 35 videos», todo a 0 % de procesador) usar()/soltar()
# tomaban el MISMO candado que _pedir, y _pedir esperaba la respuesta SIN límite: el hilo de las voces de fondo quedó
# esperando a un motor que ya no estaba y el armado, en usar(), detrás de él para siempre. Ahora el contador va con su
# candado y cada pedido tiene tope (PEDIDO_MAX_S): si no contesta, se apaga el motor y sigue sin esa IA.
_candado_usos = threading.Lock()
PEDIDO_MAX_S = 300.0
_usos = {"n": 0}


def _script():
    """motor_local.py: junto al código, también en el programa instalado (25-dic: antes no iba en el instalador y se buscaba en
    DATOS/ia_local, que queda de respaldo)."""
    p = rutas.codigo("motor_local.py")
    if os.path.isfile(p):
        return p
    p = os.path.join(CARPETA, "motor_local.py")
    return p if os.path.isfile(p) else None


def disponible():
    return os.environ.get("TRAILER_IA_LOCAL") != "0" and os.path.isfile(PYTHON) and _script() is not None


def encendido():
    p = _m["proc"]
    return p is not None and p.poll() is None


def usar():
    with _candado_usos:
        _usos["n"] += 1


_RETENER = {"hasta": 0.0}


def soltar(retener_s=0.0):
    """Deja de usar el motor; el último que lo suelta lo apaga. (17-dic, MEDIDO: «quién habla» con pyannote soltaba el
    motor en CADA toma y la siguiente lo volvía a arrancar y cargar: 15 s por toma de 30 s; con el motor vivo, 3 tomas en
    1,3 s) retener_s: queda vivo esos segundos por si llega otra (se apaga solo después si nadie lo pidió)."""
    import time
    with _candado_usos:
        _usos["n"] = max(0, _usos["n"] - 1)
        ultimo = _usos["n"] == 0
        if retener_s:
            _RETENER["hasta"] = max(_RETENER["hasta"], time.time() + float(retener_s))
        espera = _RETENER["hasta"] - time.time()
    if not ultimo:
        return
    if espera > 0:
        t = threading.Timer(espera + 0.5, _apagar_si_quieto)
        t.daemon = True
        t.start()
    else:
        apagar(esperar=False)


def _apagar_si_quieto():
    import time
    with _candado_usos:
        quieto = _usos["n"] == 0 and time.time() >= _RETENER["hasta"]
    if quieto:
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
                   PYANNOTE_METRICS_ENABLED="0", TRAILER_IA_MODELOS=os.path.join(rutas.DATOS, "ia", "modelos"))
        os.makedirs(CARPETA, exist_ok=True)
        gente, puntos = _las_de_personas() or ("", "")
        try:
            p = subprocess.Popen([PYTHON, _script(), "--padre", str(os.getpid()),
                                  "--gente", gente, "--puntos", puntos], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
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


def _pedir(carga, log=None, limite_s=None):
    tope = limite_s or PEDIDO_MAX_S
    if not _arrancar(log):
        return None
    if not _candado.acquire(timeout=tope):        # otro pedido sigue sin respuesta: no se espera para siempre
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
            h.join(tope)
            if h.is_alive():                      # colgado (o su salida la tiene otro proceso): se apaga y sigue
                if log:
                    log("Aviso: el motor de las IAs locales no contestó en %.0f s; sigue sin él." % tope)
                try:
                    p.kill()
                except OSError:
                    pass
                _m["proc"] = None
                _m["colgados"] = _m.get("colgados", 0) + 1     # dos veces = sin él el resto del armado
                _m["probado"] = time.time() if _m["colgados"] < 2 else float("inf")
                return None
            r = json.loads(res.get("linea") or "{}")
        except Exception:
            return None
    finally:
        _candado.release()
    return None if r.get("error") else r


def _b64(img, lado=960):
    from PIL import Image
    im = Image.fromarray(img) if not hasattr(img, "save") else img
    im = im.convert("RGB")
    im.thumbnail((lado, lado))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=90)
    return base64.b64encode(b.getvalue()).decode("ascii")


def _las_de_personas():
    """(25-dic, mejora 3061; la persona: todas las IA van dentro del instalador, y YOLO26 —Ultralytics, AGPL-3.0— no se puede
    repartir) (carpeta de D-FINE X, carpeta de ViTPose++ grande), las dos Apache-2.0, o None si falta alguna."""
    import ia_propia
    try:
        import mejoras
        if not mejoras.activa(3061):
            return None
    except ImportError:
        pass
    dos = ia_propia.modelo("dfine_x"), ia_propia.modelo("vitpose_large")
    return dos if all(dos) else None


def personas(imgs, log=None):
    """[[[x0, y0, x1, y1, conf, cabeza, x, y], ...] por imagen] (0-1): cada persona entera, también de espaldas, lo segura que
    está su cara o sus orejas y dónde está su cabeza (sin verla, los hombros; None si tampoco). None si no están esas IA."""
    if not _las_de_personas():
        return None
    r = _pedir({"personas": [_b64(i) for i in imgs]}, log)
    return (r or {}).get("personas")


def puntos(imgs, log=None):
    """(25-dic, mejora 3063) [[(caja, seguridad, 17 puntos [x, y, seguridad]), ...] por imagen] (0-1), o None (cabezas.py)."""
    if not _las_de_personas():
        return None
    return (_pedir({"puntos": [_b64(i) for i in imgs]}, log) or {}).get("puntos")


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


PROFUNDIDAD = os.path.join(rutas.DATOS, "ia", "profundidad")      # (18-dic) caché: una vez por foto (huella del jpg)


def profundidad_disponible():
    """(18-dic) ¿Está Depth Anything 3 Mono-Large (DATOS/ia/modelos/da3_mono_large)? Su código, dentro, en libs (así viene con el
    instalador), o en DATOS/ia/libs_da3."""
    base = os.path.join(rutas.DATOS, "ia")
    m = os.path.join(base, "modelos", "da3_mono_large")
    return disponible() and os.path.isfile(os.path.join(m, "model.safetensors")) \
        and any(os.path.isdir(os.path.join(x, "depth_anything_3")) for x in (os.path.join(m, "libs"), os.path.join(base, "libs_da3")))


def profundidad(imgs, log=None):
    """(18-dic, intro «Fotos en 3D») [profundidad float32 (más = más lejos, 504 px el lado largo) | None por imagen RGB]
    con Depth Anything 3 Mono-Large; cada foto se calcula una vez (caché por la huella de su jpg en DATOS/ia/profundidad).
    None si no está."""
    import hashlib
    import numpy as np
    if not profundidad_disponible():
        return None
    bs = [_b64(i, 1008) for i in imgs]
    rutas_p = [os.path.join(PROFUNDIDAD, hashlib.sha1(b.encode("ascii")).hexdigest()[:20] + ".npy") for b in bs]
    faltan = [k for k, r in enumerate(rutas_p) if not os.path.isfile(r)]
    if faltan:
        r = _pedir({"profundidad": {"imgs": [bs[k] for k in faltan], "salidas": [rutas_p[k] for k in faltan],
                                    "ia": os.path.join(rutas.DATOS, "ia")}}, log)
        if not r:
            return None
    out = []
    for r in rutas_p:
        try:
            out.append(np.load(r).astype(np.float32))
        except (OSError, ValueError):
            out.append(None)
    return out


LR_ASD = os.path.join(rutas.DATOS, "ia", "modelos", "lr_asd", "LR-ASD-main")
LIBS_ASD = next((x for x in (os.path.join(rutas.DATOS, "ia", "modelos", "lr_asd", "libs"),) if os.path.isdir(x)),
                os.path.join(rutas.DATOS, "ia", "libs_asd"))        # (25-dic) dentro de su carpeta: así viene con el instalador


def asd_disponible():
    """(18-dic) ¿Está LR-ASD (quién habla en pantalla: DATOS/ia/modelos/lr_asd y python_speech_features en libs_asd)?"""
    return disponible() and os.path.isfile(os.path.join(LR_ASD, "weight", "pretrain_AVA.model")) \
        and os.path.isdir(os.path.join(LIBS_ASD, "python_speech_features"))


def quien_habla(video, t0, dur, log=None):
    """(18-dic) [[cx, cy, alto, puntaje, parte]] de cada cara de [t0, t0 + dur] con LR-ASD (puntaje > 0 = habla: la boca
    y el sonido a la vez), o None si no está o no se pudo."""
    if not asd_disponible():
        return None
    r = _pedir({"quien_habla": {"video": video, "t0": float(t0), "dur": float(dur), "lr_asd": LR_ASD, "libs": LIBS_ASD,
                                "yunet": os.path.join(rutas.RECURSOS, "modelos", "face_detection_yunet_2023mar.onnx")}},
               log, limite_s=120.0)
    return None if r is None else r.get("caras")


def texto(mensajes, maximo=200, log=None):
    r = _pedir({"texto": {"mensajes": mensajes, "max": maximo}}, log)
    return (r or {}).get("texto")


# (1-dic, MEDIDO) sin glosario: «crown» = «rey», «posing» = «poseyendo», «arch» = «arquitectura».
# (7-dic, VISTO en la boda 28-nov y MEDIDO en el procesador con 16 frases de esa boda, scratch traduccion/probar.py) con
# el pedido de antes Qwen3 1,7B decía «Una pareja de tenis de seda con tacón puntiato» («a pair of … satin pointed toe
# stiletto heel wedding shoes»: «sneakers = tenis» del glosario lo arrastraba a cualquier zapato), «cloth» = «suelo»,
# «standing» = «sentadas», y MEZCLABA las frases del lote (la peineta y el celular de una foto aparecían en otras dos):
# 16 de 16 con algún error. Ahora: las reglas aparte (system), un ejemplo de varias frases que no comparte objetos con
# las fotos, el glosario de zapatos, telas y gente, y frases NUMERADAS (una línea que falta ya no tira el lote entero).
# Medido igual: «Un par de zapatos de novia celeste de punta con tacón de stiletto situados sobre un mantel blanco,
# rodeados por un ramo de flores, una peineta y un teléfono móvil»; ninguna frase mezclada, «de pie» bien en 6 de 6,
# las repetidas se piden una vez (76 s contra 84 s). Queda algún «una grupo»: menor.
TRADUCIR_SISTEMA = (
    "Traduces al español de Latinoamérica descripciones cortas de fotos de bodas y fiestas de XV años.\n"
    "Reglas:\n"
    "- Traduce cada frase sola: no agregues, quites ni mezcles cosas de otras frases ni del ejemplo.\n"
    "- Quita «The image shows» y empieza por lo que se ve.\n"
    "- «a pair of» es «un par de» (pareja = dos personas, «a couple»).\n"
    "- Usa palabras comunes. Si no conoces una palabra, usa una más general (zapatos, adorno, tela); nunca inventes "
    "palabras.\n"
    "- Responde solo las traducciones, con el mismo número de cada frase: «1. ...».\n"
    "Glosario: shoes/heels/high heels/stiletto heels/pumps = zapatos de tacón; wedding shoes = zapatos de novia; "
    "sneakers = tenis; pointed toe = de punta; satin = satén; lace = encaje; cloth = tela; tablecloth = mantel; "
    "comb = peineta; veil = velo; mobile phone/cell phone = celular; light blue = celeste; aisle = pasillo; "
    "standing (on the floor) = de pie; people sitting = personas sentadas; objects sitting on = sobre; "
    "group of people/crowd = grupo de personas; next to each other = uno junto al otro; "
    "crown/tiara = corona; posing = posando; arch/archway = arco; bouquet = ramo; ball gown = vestido de XV; "
    "wedding dress = vestido de novia; dance floor = pista de baile; string lights = luces; wedding cake = pastel; "
    "groom = novio; bride = novia; priest = sacerdote; shirt = camisa; purse/clutch/handbag = bolso; "
    "living room = sala; couch = sillón.")
TRADUCIR_EJEMPLO = ("1. The image shows a bride being helped by her mother to put on her veil.\n"
                    "2. The image shows a group of people sitting at a table in a church.\n"
                    "3. The image shows a white ring box sitting on a wooden table.",
                    "1. Una novia a la que su mamá ayuda a ponerse el velo.\n"
                    "2. Un grupo de personas sentadas a una mesa en una iglesia.\n"
                    "3. Un estuche de anillos blanco sobre una mesa de madera.")
TRADUCIR_LOTE = 8
# (15-dic, mejora 1564 de las 1000) lo que más sale en las descripciones de Florence-2 de la boda 14-nov (797 fotos) y no
# estaba en el glosario: la ropa, el peinado y el lugar. Solo para lo que se traduzca desde hoy (TRADUCIR_V no sube)
TRADUCIR_GLOSARIO_1564 = (
    "\nMás glosario: suit = traje; tie = corbata; tuxedo = esmoquin; blazer = saco; hanger = gancho; "
    "mannequin = maniquí; hairdresser = estilista; hair dryer/dryer = secadora de pelo; getting her hair done = la "
    "peinan; getting her makeup done = la maquillan; embracing = abrazados; passionately = con pasión; "
    "exchanging rings = intercambian los anillos; signing a document = firman un documento; ring box = estuche de "
    "anillos; potted plant = planta en maceta; lush = frondoso; greenery = follaje; gazebo = kiosco; "
    "brick wall = pared de ladrillo; gate = portón; path = camino; backdrop = fondo decorado; draped = cubierto; "
    "adorned with = adornado con; sign/board = letrero; mirror = espejo; petals = pétalos.")


def _sistema_traducir():
    try:
        import mejoras
        extra = mejoras.activa(1564)
    except Exception:
        extra = True
    return TRADUCIR_SISTEMA + (TRADUCIR_GLOSARIO_1564 if extra else "")


def traducir(frases, log=None):
    """Las frases (inglés) en español, con Qwen3: [str o None], en el mismo orden. Las repetidas se piden una vez; de a
    TRADUCIR_LOTE por pedido, numeradas (la que no vuelva con su número queda None)."""
    import re
    limpias = [" ".join(str(f).split()) for f in frases]
    unicas = list(dict.fromkeys(f for f in limpias if f))
    hechas = {}
    sistema = _sistema_traducir()
    for a in range(0, len(unicas), TRADUCIR_LOTE):
        lote = unicas[a:a + TRADUCIR_LOTE]
        mensajes = [{"role": "system", "content": sistema},
                    {"role": "user", "content": TRADUCIR_EJEMPLO[0]},
                    {"role": "assistant", "content": TRADUCIR_EJEMPLO[1]},
                    {"role": "user", "content": "\n".join("%d. %s" % (k, f) for k, f in enumerate(lote, 1))}]
        t = texto(mensajes, 70 * len(lote), log)
        for x in (t or "").splitlines():
            m = re.match(r"\s*(\d+)\s*[.)\-:]\s*(\S.*)", x)
            if m and 1 <= int(m.group(1)) <= len(lote):
                hechas.setdefault(lote[int(m.group(1)) - 1], m.group(2).strip().strip("«»\""))
    return [hechas.get(f) for f in limpias]

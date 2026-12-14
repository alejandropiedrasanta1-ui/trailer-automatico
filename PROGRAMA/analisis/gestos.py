# -*- coding: utf-8 -*-
"""
gestos.py - (1.9.28, la persona: «aplica todo» de la lista de IAs) Ojos cerrados, sonrisa y mirada de las caras con
MediaPipe Face Landmarker (Google, Apache 2.0; recursos/modelos/face_landmarker.task, 3,7 MB, CPU): 478 puntos de la
cara y 52 «blendshapes» (parpadeo de cada ojo, sonrisa...) y la matriz de la cabeza (hacia donde mira).

Su detector solo ve caras GRANDES (en una foto abierta de 6000 px no encontraba ninguna): las caras las busca YuNet
(caras.detectar) y MediaPipe mira cada una recortada.

mirada_foto(ruta) -> {"v": MIRADA_V, "g": GESTOS_V, "ojos": abiertos|cerrados|no_se_ve, "sonrie", "mira", "rie", "abajo",
"borrosa", "caja", "caras", "foco", "fuente": "mediapipe"} de las caras principales Y NITIDAS (la mas grande y las de su
tamaño que estan en foco), con el mismo formato que vision_ia.mirada (la IA grande): asi build_trailers._gesto sirve
igual. gestos_img(img) -> [{"alto", "cierre", "sonrisa", "giro", "cabeceo", "guinada", "foco", "ojo", "caja"}] por cara.

(5-dic, la persona: «mejora el análisis de caras y descarte») MEDIDO en las 410 fotos de la boda 21-nov (1.261 caras):
con la regla vieja (parpadeo >= 0,45 de cualquier cara «principal») 55 fotos quedaban como «ojos cerrados» y casi todas
eran gente que MIRA HACIA ABAJO (el ramo, el anillo, rezando), que RIE con ganas o caras BORROSAS del fondo. Ahora cada
cara se lee asi: fuera de foco no se juzga; de perfil tampoco; cabeza agachada = «mira abajo»; riendo = «rie»; y solo lo
demas con los ojos cerrados de verdad cuenta (13 fotos). Ademas guarda DONDE esta la cara que decide (la pantalla de
trabajo la enseña) y si la cara principal esta fuera de foco.
"""
import math
import os
import sys
import threading
import types

import rutas

MODELO = "face_landmarker.task"
MIRADA_V = 1                      # = vision_ia.MIRADA_V (el formato de la cache «mirada» es el mismo)
GESTOS_V = 2                      # (5-dic) la regla de aqui: al subirla, las fotos se vuelven a leer UNA vez
CIERRE = 0.50                     # parpadeo (0-1) de los DOS ojos desde el que la cara cuenta con los ojos cerrados
CIERRE_DUDA = 0.45                # entre este y CIERRE solo si ademas el ojo se ve cerrado por sus puntos (OJO_CERRADO)
OJO_CERRADO = 0.10                # alto / ancho del ojo (por los puntos de la malla) bajo el que esta cerrado
CABEZA_ABAJO = 8.0                # grados de cabeceo desde los que «mira hacia abajo» (no son ojos cerrados)
RISA = 0.50                       # sonrisa desde la que unos ojos apretados son de RISA
PERFIL = 35.0                     # grados de giro desde los que la cara esta de perfil (el ojo no se lee bien)
FOCO_JUZGA = 0.6                  # foco de la cara (varianza del laplaciano a 96 px, x1000) bajo el que no se juzga
FOCO_BORROSA = 0.4                # y bajo este, con la cara grande, la foto tiene la cara principal FUERA DE FOCO
CARA_GRANDE = 0.10                # parte del alto de la foto desde la que una cara es «grande»
SONRISA = 0.35                    # sonrisa (0-1, media de las dos comisuras) desde la que sonrie
GIRO_MIRA = 22.0                  # grados de giro o inclinacion de la cabeza hasta los que «mira a la camara»
PRINCIPAL = 0.6                   # caras principales: las de al menos esta parte del alto de la mas grande
LADO_FOTO = 2000                  # la foto se lee a este lado (las caras chicas siguen teniendo detalle)

_det = {}
_candado = threading.Lock()
_listo = []                       # [True | False]: si MediaPipe de verdad arranca aqui (disponible)
ULTIMO_ERROR = ""                 # por que no pudo la ultima vez (queda en el registro)


def _ruta_modelo():
    return os.path.join(rutas.RECURSOS, "modelos", MODELO)


def disponible():
    """(5-dic) De VERDAD: arma el detector una vez. Antes bastaba con poder importar mediapipe, y en el programa
    INSTALADO se importaba pero no traia su libreria (libmediapipe): las 410 fotos de cada evento «fallaban» calladas y
    quedaban como «no se ve» para siempre (en el registro, siempre «0 con los ojos cerrados»)."""
    global ULTIMO_ERROR
    if os.environ.get("TRAILER_GESTOS") == "0" or not os.path.isfile(_ruta_modelo()):
        return False
    if _listo:
        return _listo[0]
    try:
        import caras
        ok = bool(caras.disponible() and _mp() is not None)
        if ok:
            _detector()
    except Exception as ex:
        ok, ULTIMO_ERROR = False, "%s: %s" % (type(ex).__name__, str(ex)[:160])
    _listo.append(ok)
    return ok


def _mp():
    """mediapipe sin matplotlib (solo lo usan sus dibujos, y en el programa no va: se le da un modulo vacio)."""
    for n in ("matplotlib", "matplotlib.pyplot"):
        sys.modules.setdefault(n, types.ModuleType(n))
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import vision, BaseOptions  # noqa: F401
        return mp
    except Exception:
        return None
    finally:
        _curar_salidas()                      # aunque la carga falle a medias: ya rompió el stderr


def _curar_salidas():
    """(11-dic) Cargar mediapipe en el .exe deja inservible el stderr del proceso y todo ffmpeg que lo herede falla con
    «[WinError 50] Solicitud no compatible» (la intro de fotos no salía en los horizontales): rutas.curar_salidas."""
    try:
        rutas.curar_salidas()
    except Exception:
        pass


def _detector():
    hilo = threading.get_ident()            # un detector por hilo (MediaPipe no es seguro entre hilos)
    with _candado:
        if hilo not in _det:
            mp = _mp()
            from mediapipe.tasks.python import vision, BaseOptions
            with open(_ruta_modelo(), "rb") as f:
                datos = f.read()            # por bytes: una ruta con acentos o en el .exe a veces no la abre
            op = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=datos), num_faces=1,
                                              output_face_blendshapes=True,
                                              output_facial_transformation_matrixes=True)
            _det[hilo] = (mp, vision.FaceLandmarker.create_from_options(op))
            _curar_salidas()                  # (11-dic) por si crearlo también toca el stderr
        return _det[hilo]


def _angulos(m):
    """(guiñada, cabeceo) en grados de la cabeza por su matriz 4x4; el cabeceo es positivo con la cabeza AGACHADA."""
    r = [[float(m[i][j]) for j in range(3)] for i in range(3)]
    return (math.degrees(math.atan2(-r[2][0], math.hypot(r[2][1], r[2][2]))),
            math.degrees(math.atan2(r[2][1], r[2][2])))


def _giro(m):
    """Grados de giro (izquierda-derecha) e inclinacion (arriba-abajo) de la cabeza por su matriz 4x4."""
    try:
        g, c = _angulos(m)
        return max(abs(g), abs(c))
    except Exception:
        return None


def _foco(gris):
    """Foco de un recorte en gris (array 0-255): varianza del laplaciano x1000 (como la nitidez de las fotos)."""
    import numpy as np
    g = gris.astype(np.float32) / 255.0
    lap = g[1:-1, 2:] + g[1:-1, :-2] + g[2:, 1:-1] + g[:-2, 1:-1] - 4 * g[1:-1, 1:-1]
    return float(lap.var()) * 1000.0


def _ojo(lm, a, b, arriba, abajo):
    """Alto / ancho de un ojo por 4 puntos de la malla (esquinas y parpados): cerca de 0 = cerrado."""
    ancho = math.hypot(lm[a].x - lm[b].x, lm[a].y - lm[b].y)
    return math.hypot(lm[arriba].x - lm[abajo].x, lm[arriba].y - lm[abajo].y) / ancho if ancho > 0 else 0.0


def gestos_img(img):
    """[{alto (parte del alto de la imagen), cierre 0-1, sonrisa 0-1, giro, cabeceo y guinada en grados, foco, ojo
    (alto/ancho), caja [x, y, ancho, alto] en partes de la imagen}] de cada cara (de mayor a menor)."""
    import numpy as np
    from PIL import Image
    import caras
    h, w = img.shape[:2]
    mp, det = _detector()
    out = []
    for x, y, cw, ch, _, _ in caras.detectar(img)[:8]:
        x, y, cw, ch = float(x), float(y), float(cw), float(ch)
        lado = 2.0 * max(cw, ch)                      # recorte cuadrado: la cara ocupa la mitad (como en una selfie)
        cx, cy = x + cw / 2.0, y + ch / 2.0
        x0, y0 = int(max(0, cx - lado / 2)), int(max(0, cy - lado / 2))
        x1, y1 = int(min(w, cx + lado / 2)), int(min(h, cy + lado / 2))
        if x1 - x0 < 48 or y1 - y0 < 48:
            continue
        rec = np.ascontiguousarray(img[y0:y1, x0:x1])
        try:
            r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rec))
        except Exception:
            continue
        if not r.face_blendshapes:
            continue
        b = {c.category_name: c.score for c in r.face_blendshapes[0]}
        c = {"alto": round(ch / float(h), 3),
             "cierre": round(float(min(b.get("eyeBlinkLeft", 0.0), b.get("eyeBlinkRight", 0.0))), 3),
             "sonrisa": round(float(b.get("mouthSmileLeft", 0.0) + b.get("mouthSmileRight", 0.0)) / 2.0, 3),
             "giro": None, "cabeceo": 0.0, "guinada": 0.0, "foco": None, "ojo": None,
             "caja": [round(max(0.0, x) / w, 4), round(max(0.0, y) / h, 4), round(cw / w, 4), round(ch / h, 4)]}
        if r.facial_transformation_matrixes:
            try:
                g, cab = _angulos(r.facial_transformation_matrixes[0])
                c["giro"], c["guinada"], c["cabeceo"] = max(abs(g), abs(cab)), round(g, 1), round(cab, 1)
            except Exception:
                pass
        try:                                          # el foco de la CARA (no el de la foto: el fondo puede estar nitido)
            cara = img[int(max(0, y)):int(min(h, y + ch)), int(max(0, x)):int(min(w, x + cw))]
            c["foco"] = round(_foco(np.asarray(Image.fromarray(cara).convert("L").resize((96, 96), Image.BILINEAR))), 3)
        except Exception:
            pass
        try:
            lm = r.face_landmarks[0]
            c["ojo"] = round((_ojo(lm, 33, 133, 159, 145) + _ojo(lm, 362, 263, 386, 374)) / 2.0, 3)
        except Exception:
            pass
        out.append(c)
    out.sort(key=lambda c: -c["alto"])
    return out


def _leer(ruta):
    import numpy as np
    from PIL import Image, ImageOps
    with Image.open(ruta) as im:
        im.draft("RGB", (LADO_FOTO, LADO_FOTO))     # JPG: lo decodifica ya chico (rapido)
        im = ImageOps.exif_transpose(im).convert("RGB")
        if max(im.size) > LADO_FOTO:
            im.thumbnail((LADO_FOTO, LADO_FOTO))
        return np.asarray(im)


def estado(c):
    """Como salen los ojos de UNA cara: «abiertos», «cerrados», «rie» (apretados de risa), «abajo» (mira hacia
    abajo), «perfil» (no se lee) o «borrosa» (fuera de foco: no se juzga)."""
    if c.get("foco") is not None and c["foco"] < FOCO_JUZGA:
        return "borrosa"
    cierre = c.get("cierre") or 0.0
    if cierre < CIERRE_DUDA:
        return "abiertos"
    if abs(c.get("guinada") or 0.0) >= PERFIL:
        return "perfil"
    if (c.get("cabeceo") or 0.0) >= CABEZA_ABAJO:
        return "abajo"
    if (c.get("sonrisa") or 0.0) >= RISA:
        return "rie"
    if cierre >= CIERRE or (c.get("ojo") is not None and c["ojo"] < OJO_CERRADO):
        return "cerrados"
    return "abiertos"


def resumen(cs):
    """De las caras de una imagen, el formato de la cache «mirada» (las principales y nitidas mandan)."""
    base = {"v": MIRADA_V, "g": GESTOS_V, "ojos": "no_se_ve", "sonrie": False, "mira": False, "fuente": "mediapipe",
            "caras": len(cs or [])}
    if not cs:
        return base
    grande = cs[0]["alto"]
    princ = [c for c in cs if c["alto"] >= PRINCIPAL * grande]
    est = [(estado(c), c) for c in princ]
    nitidas = [(e, c) for e, c in est if e != "borrosa"]
    focos = [c["foco"] for c in princ if c.get("foco") is not None]
    base["foco"] = round(max(focos), 2) if focos else None
    # la cara principal fuera de foco: es grande y ni ella ni las de su tamaño estan nitidas
    base["borrosa"] = bool(grande >= CARA_GRANDE and focos and max(focos) < FOCO_BORROSA)
    if not nitidas:
        base["caja"] = cs[0].get("caja")
        return base
    cerradas = [c for e, c in nitidas if e == "cerrados"]
    leidas = [c for e, c in nitidas if e != "perfil"]
    decide = max(cerradas, key=lambda c: c["cierre"]) if cerradas else nitidas[0][1]
    base.update(ojos="cerrados" if cerradas else "abiertos",
                sonrie=any(c["sonrisa"] >= SONRISA for _, c in nitidas),
                mira=bool(leidas) and all(c["giro"] is not None and c["giro"] <= GIRO_MIRA for c in leidas),
                rie=any(e == "rie" for e, _ in nitidas), abajo=any(e == "abajo" for e, _ in nitidas),
                cierre=round(max(c["cierre"] for _, c in nitidas), 2), caja=decide.get("caja"))
    return base


def mirada_foto(ruta):
    global ULTIMO_ERROR
    try:
        return resumen(gestos_img(_leer(ruta)))
    except Exception as ex:
        ULTIMO_ERROR = "%s: %s" % (type(ex).__name__, str(ex)[:160])
        return None

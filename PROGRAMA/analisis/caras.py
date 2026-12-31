# -*- coding: utf-8 -*-
"""
caras.py - Las PERSONAS de cada foto y video con una IA propia (18-nov), sin esperar a DaVinci.

La persona (18-nov): «debería usar el 100 % de CPU o GPU para terminar luego y no lo está haciendo»; «si no lo
analizara DaVinci fuera más rápido, o sea con otra IA». El reconocimiento de personas de DaVinci (IntelliSearch) tarda
~20 min en un evento, trabaja con un solo nucleo y no se puede apurar. Esto hace lo mismo durante el analisis, con
todos los nucleos y sobre unos pocos cuadros de cada toma:

    1. detectar las caras de cada cuadro     YuNet  (recursos/modelos/face_detection_yunet_2023mar.onnx, licencia MIT)
    2. la «huella» de cada cara (128 numeros) SFace (recursos/modelos/face_recognition_sface_2021dec.onnx, Apache 2.0); con la mejora
       3071, con los ojos, la nariz y la boca AFINADOS (_afinar)
    3. agrupar las huellas parecidas          -> «Persona 1», «Persona 2»... (la 1 es la que sale en mas archivos)

Queda en el MISMO sitio y formato que lo de DaVinci (escenas_ia: personas.json, {nombre|tamaño: [personas]}), asi el
armado no nota la diferencia (aplicar_personas -> it["caras"], it["prota"]) y DaVinci ya no tiene nada que reconocer.
Solo onnxruntime + numpy + Pillow (lo que ya trae el instalador): sin OpenCV.

    reconocer(items, log)   -> {clave: [personas]} de todo el evento (lo ya visto no se repite: datos/analisis/caras.json)
    disponible()            -> estan los dos modelos y onnxruntime

CUANDO CAMBIA LA HUELLA (25-dic, mejora 3071) un evento ya analizado NO se vuelve a mirar: sus números de antes no se comparan con los de
ahora, pero ya dijeron quién es quién en cada archivo, y eso sigue valiendo (_siguen_valiendo). Cada huella tiene su archivo (caras.json,
caras_v3.json): el de antes ni se toca, y apagar la mejora lo deja todo como estaba.
"""
import os
import io
import json
import math
import time
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

import rutas

# (1-dic, la persona: «usa las IAs [de uso no comercial], el programa va a correr solo en esta PC») ArcFace de InsightFace
# (w600k_r50, buffalo_l: licencia NO comercial) en DATOS/ia_local/modelos, solo en ESTA PC: huellas de 512 en vez de las
# 128 de SFace (MIT), que es lo que va en el instalador. Las huellas de un modelo y otro no se mezclan (VERSION, DIM).
# (25-dic, mejora 3071) UNA SOLA HUELLA PARA TODOS: el programa se vende y ArcFace es solo para uso NO comercial. Encendida, la huella es la de
# SFace (OpenCV Zoo: Apache 2.0 en código y pesos; la que ya va en el instalador) con los puntos de la cara afinados, y ArcFace no se usa
# aunque siga en el disco. AuraFace-v1 (Apache 2.0, 130 MB, diez veces más lenta), PROBADA con cuatro eventos y 8.141 caras, no la mejora:
# ni sola ni las dos juntas.
try:
    import mejoras as _mejoras
    AFINADA = _mejoras.activa(3071)
except Exception:
    AFINADA = False
YUNET = "face_detection_yunet_2023mar.onnx"
SFACE = "face_recognition_sface_2021dec.onnx"
ARCFACE = os.path.join(rutas.DATOS, "ia_local", "modelos", "w600k_r50.onnx")
CON_ARCFACE = not AFINADA and os.environ.get("TRAILER_ARCFACE") != "0" and os.path.isfile(ARCFACE)
VERSION = 3 if AFINADA else 2 if CON_ARCFACE else 1
LADO = 640                       # YuNet mira la imagen en 640 x 640 (se rellena con negro lo que falte)
PUNTAJE_MIN = 0.80               # confianza minima de que es una cara
DE_CERCA = 1280                  # (3305, mas_de_cerca) y otra vez con el lado largo a esto, por trozos de LADO x LADO
ALTO_MIN = 0.045                 # la cara debe medir al menos esto del alto de la imagen (las del fondo no dicen nada)
# Desde qué parecido (coseno) dos huellas son la misma persona. Cada huella tiene los suyos, MEDIDOS con ella: no se copian de una a otra.
#   MISMA    dos caras, o una cara con la media de una persona, al agrupar    UNIR   un grupo partido con un protagonista (_unir_partidos)
#   EN_FOTO  una cara de una foto con la media del protagonista (cajas_de, repaso)
#   PROTA    una cara de un cuadro de video con esa media (vertical.PARECIDO_PROTA, y con ella el juez)
UMBRALES = {1: (0.42, 0.60, 0.42, 0.36),         # SFace sin afinar (el suyo de fábrica: 0,363)
            2: (0.40, 0.50, 0.40, 0.36),         # ArcFace (MEDIDO en el XV 21-nov, ver la nota del mapa: tema analisis)
            3: (0.44, 0.48, 0.47, 0.47)}         # SFace afinada (25-dic, cuatro eventos con los protagonistas mirados uno por uno)
MISMA, UNIR, EN_FOTO, PROTA = UMBRALES[VERSION]
CUADROS_VIDEO = 6                # cuadros que se miran de cada video (repartidos)
HILOS = max(2, min(8, (os.cpu_count() or 4) - 2))
try:                                 # (4-dic) un procesador grande, mas a la vez (i5-12400 sigue en 8)
    # (5-dic) i7-14700F: 9, no 14: corre a la vez que el oído (8) y la IA de las tomas; con 14 el procesador iba al
    # 100 % y Windows se trababa
    import rendimiento as _rend
    HILOS = max(HILOS, _rend.a_la_vez(2, 10, 0.65))
except Exception:
    pass
PLANTILLA = ((38.2946, 51.6963), (73.5318, 51.5014), (56.0252, 71.7366), (41.5493, 92.3655), (70.7299, 92.2041))

_ses = {}
_candado = threading.Lock()


def _ruta(nombre):
    return os.path.join(rutas.RECURSOS, "modelos", nombre)


def disponible():
    try:
        import onnxruntime  # noqa: F401
        import numpy  # noqa: F401
    except Exception:
        return False
    return all(os.path.isfile(_ruta(f)) for f in (YUNET, SFACE))


def _sesion(nombre):
    with _candado:
        if nombre not in _ses:
            import rendimiento
            # un hilo por sesion: el paralelo va por archivos (HILOS). (4-dic) con DirectML, la tarjeta (en fila)
            _ses[nombre] = rendimiento.sesion_onnx(nombre if os.path.isabs(nombre) else _ruta(nombre), 1, HILOS)
        return _ses[nombre]


def detectar(img, alto_min=None):
    """Caras de una imagen RGB (array alto x ancho x 3, uint8): [(x, y, ancho, alto, [5 puntos (x, y)], puntaje)].
    (1.9.1) alto_min: desde que alto (parte de la imagen) cuentan; de fabrica ALTO_MIN (vertical.py mira tambien las
    mas chicas: para no cortarlas por la mitad)."""
    import numpy as np
    from PIL import Image
    h, w = img.shape[:2]
    esc = LADO / float(max(h, w))
    nw, nh = max(1, int(round(w * esc))), max(1, int(round(h * esc)))
    chica = np.asarray(Image.fromarray(img).resize((nw, nh), Image.BILINEAR))
    lienzo = np.zeros((LADO, LADO, 3), np.float32)
    lienzo[:nh, :nw] = chica
    cajas = [((cx - ww / 2) / esc, (cy - hh / 2) / esc, ww / esc, hh / esc, [(x / esc, y / esc) for x, y in pts], p)
             for cx, cy, ww, hh, pts, p in _yunet(_sesion(YUNET), lienzo, PUNTAJE_MIN)]      # (datos_analisis usa ESTE código con su sesión)
    cajas.sort(key=lambda b: -b[5])
    out = []
    for b in cajas:                                              # una sola caja por cara (se quita la que se encima)
        if all(_encima(b, o) < 0.3 for o in out):
            out.append(b)
    # (15-dic, mejora 1469 de las 1000) el mínimo se mide contra el lado CORTO: en un video vertical (9:16) el alto es el
    # lado largo y una cara útil debía medir 1,8 veces más píxeles que en uno horizontal. MEDIDO en las 43 tomas
    # verticales de la boda 21-nov (129 cuadros): 111 -> 165 caras, las 54 nuevas todas caras de verdad y nítidas (la
    # novia con su corona en ~20, invitados de frente); en lo horizontal no cambia nada (el alto ya es el lado corto)
    base = min(h, img.shape[1]) if _con_1469() else h
    return [b for b in out if b[3] >= (ALTO_MIN if alto_min is None else alto_min) * base]


def mas_de_cerca(img, vistas, alto_min=None):
    """(31-dic, mejora 3305) Las caras que `detectar` no vio (vistas: lo que dio, con el mismo alto_min) y que salen llevando la imagen a DE_CERCA
    de lado largo y mirándola por trozos: a 640 se van las de perfil, las de velo y las pequeñas. MEDIDO en 472 cuadros de las bodas 62 y
    72: 970 caras de una vez y 246 más, casi todas de verdad (bajar el puntaje trae nucas, manos y violines). Estirar un cuadro de 768 o
    de 960 vale casi como leerlo más grande (98 y 99 %). Cada trozo, 1 ms en la tarjeta. NO sirven para agrupar personas: de perfil las
    huellas se parecen todas y se hace un grupo de gente distinta (probado: a la novia le entraban su mamá y su abuela)."""
    if not _activa(3305):
        return []
    base = min(img.shape[:2]) if _con_1469() else img.shape[0]
    out = []
    for b in sorted(_por_trozos(img), key=lambda b: -b[5]):
        if b[3] >= (ALTO_MIN if alto_min is None else alto_min) * base and all(_encima(b, o) < 0.3 for o in list(vistas) + out):
            out.append(b)
    return out


def _por_trozos(img):
    """Las caras de la imagen llevada a DE_CERCA de lado largo, trozo a trozo. Una cara partida por el borde de un trozo no vale: sale entera
    en el de al lado."""
    import numpy as np
    from PIL import Image
    h, w = img.shape[:2]
    esc = DE_CERCA / float(max(h, w))
    nw, nh = max(1, int(round(w * esc))), max(1, int(round(h * esc)))
    grande = np.asarray(Image.fromarray(img).resize((nw, nh), Image.BICUBIC)) if (nw, nh) != (w, h) else img

    def cortes(n):
        return [0] if n <= LADO else [0, n - LADO] if n <= 1.7 * LADO else [0, (n - LADO) // 2, n - LADO]
    out = []
    for y0 in cortes(nh):
        for x0 in cortes(nw):
            trozo = grande[y0:y0 + LADO, x0:x0 + LADO]
            lienzo = np.zeros((LADO, LADO, 3), np.float32)
            lienzo[:trozo.shape[0], :trozo.shape[1]] = trozo
            for cx, cy, ww, hh, pts, p in _yunet(_sesion(YUNET), lienzo, PUNTAJE_MIN):
                x, y = cx - ww / 2, cy - hh / 2
                if (x < 3 and x0) or (y < 3 and y0) or (x + ww > LADO - 3 and x0 + LADO < nw) or (y + hh > LADO - 3 and y0 + LADO < nh):
                    continue
                out.append(((x + x0) / esc, (y + y0) / esc, ww / esc, hh / esc, [((a + x0) / esc, (b + y0) / esc) for a, b in pts], p))
    return out


def _yunet(s, lienzo, minimo):
    """Lo que YuNet (su sesión, s) ve en un lienzo RGB (0-255) de LADO x LADO, sin quitar las repetidas: [(centro x, centro y, ancho,
    alto, 5 puntos (x, y), puntaje)] desde ese puntaje, en puntos del lienzo."""
    import numpy as np
    x = np.asarray(lienzo, np.float32)[:, :, ::-1].transpose(2, 0, 1)[None]            # BGR, 0-255 (como lo pide el modelo)
    sal = dict(zip([o.name for o in s.get_outputs()], s.run(None, {"input": np.ascontiguousarray(x)})))
    out = []
    for paso in (8, 16, 32):
        cols = LADO // paso
        cls = sal["cls_%d" % paso][0, :, 0]
        obj = sal["obj_%d" % paso][0, :, 0]
        p = np.sqrt(np.clip(cls, 0, 1) * np.clip(obj, 0, 1))
        cuales = np.nonzero(p >= minimo)[0]
        if not len(cuales):
            continue
        bb, kp = sal["bbox_%d" % paso][0][cuales], sal["kps_%d" % paso][0][cuales]
        c, r = (cuales % cols).astype(np.float32), (cuales // cols).astype(np.float32)
        cx, cy = (c + bb[:, 0]) * paso, (r + bb[:, 1]) * paso
        ww, hh = np.exp(bb[:, 2]) * paso, np.exp(bb[:, 3]) * paso
        for i in range(len(cuales)):
            pts = [((kp[i, 2 * n] + c[i]) * paso, (kp[i, 2 * n + 1] + r[i]) * paso) for n in range(5)]
            out.append((cx[i], cy[i], ww[i], hh[i], pts, float(p[cuales[i]])))
    return out


def _encima(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    return inter / max(1e-6, a[2] * a[3] + b[2] * b[3] - inter)


def _semejanza(origen, destino):
    """La transformacion (escala + giro + traslado) que lleva los puntos de origen a los de destino (Umeyama): 2 x 3."""
    import numpy as np
    a, b = np.asarray(origen, np.float64), np.asarray(destino, np.float64)
    ma, mb = a.mean(0), b.mean(0)
    da, db = a - ma, b - mb
    cov = db.T @ da / len(a)
    u, s, vt = np.linalg.svd(cov)
    d = np.ones(2)
    if np.linalg.det(cov) < 0:
        d[-1] = -1
    rot = u @ np.diag(d) @ vt
    escala = (s * d).sum() / max(1e-9, da.var(0).sum())
    m = np.zeros((2, 3))
    m[:, :2] = escala * rot
    m[:, 2] = mb - escala * rot @ ma
    return m


# (25-dic, mejora 3071) LOS PUNTOS DE LA CARA, AFINADOS. YuNet mira la foto entera en 640 px: ahí una cara mide 30-60 px y sus ojos, nariz y
# boca bailan un 10 % de la distancia entre los ojos; la cara sale algo girada o corrida y la huella empeora. Aquí la vuelve a mirar ELLA SOLA,
# derecha y grande, en nueve copias (tres tamaños por tres sitios) de un mismo lienzo, y se queda con la media. MEDIDO con las 2.563 caras de
# las fotos de la boda 62: a igual tasa de juntar a dos personas (0,3 %), SFace reconoce a la misma 55 -> 68 de cada 100 veces.
COPIA = 213                      # px de cada copia: caben 3 x 3 en el lienzo de 640
COPIA_TAMANOS, COPIA_SITIOS, COPIA_BORDE = (0.82, 0.95, 1.1), ((0, 0), (5, -4), (-5, 4)), 5   # (corrida, en px enteros: es un recorte)
CARA_EN_MOLDE = (56.0, 65.0, 107.0)      # centro y lado mayor de la caja de YuNet en el molde de 112 (la media de esas caras)


def _afinar(fuente, m):
    """Los 5 puntos de la cara, afinados, en la imagen PIL `fuente`; m: la de _semejanza con los de antes (imagen -> molde de 112).
    None si no se la vuelve a encontrar en al menos tres copias."""
    import numpy as np
    from PIL import Image
    mx, my, lado = CARA_EN_MOLDE
    lienzo, geo = np.zeros((LADO, LADO, 3), np.uint8), []
    ancho, medio = COPIA + 2 * COPIA_BORDE, COPIA / 2.0
    for f, k in enumerate(COPIA_TAMANOS):
        a = np.array([[k, 0, medio - k * mx], [0, k, medio - k * my], [0, 0, 1]]) @ np.vstack([m, [0, 0, 1]])        # imagen -> copia
        inv = np.linalg.inv(a)[:2]
        con_borde = inv.copy()
        con_borde[:, 2] -= inv[:, :2] @ (COPIA_BORDE, COPIA_BORDE)
        cara = np.asarray(fuente.transform((ancho, ancho), Image.AFFINE, tuple(con_borde.reshape(-1)), Image.BICUBIC))
        for c, (dx, dy) in enumerate(COPIA_SITIOS):
            x0, y0, u, v = f * COPIA, c * COPIA, COPIA_BORDE - dx, COPIA_BORDE - dy
            lienzo[y0:y0 + COPIA, x0:x0 + COPIA] = cara[v:v + COPIA, u:u + COPIA]
            geo.append((x0 + dx, y0 + dy, k * lado, inv))
    vistas, hallados = _yunet(_sesion(YUNET), lienzo, 0.3), []
    for x0, y0, mide, inv in geo:
        # YuNet da varias respuestas por cara: la media de las de ESTA (en su sitio y de su tamaño), pesada por su puntaje
        suyas = [v for v in vistas if math.hypot(v[0] - x0 - medio, v[1] - y0 - medio) < 0.25 * mide and 0.65 < max(v[2], v[3]) / mide < 1.5]
        if suyas:
            w = np.array([v[5] ** 4 for v in suyas])
            p = np.tensordot(w / w.sum(), np.array([v[4] for v in suyas], np.float64), 1) - [x0, y0]
            hallados.append(p @ inv[:, :2].T + inv[:, 2])
    return np.mean(hallados, axis=0) if len(hallados) >= 3 else None


def huella(img, puntos):
    """La huella (128 numeros, de largo 1) de la cara cuyos 5 puntos (ojos, nariz, boca) se dan, en la imagen RGB."""
    import numpy as np
    from PIL import Image
    pts = np.asarray(puntos, np.float64)
    m = _semejanza(pts, PLANTILLA)                               # imagen -> cara derecha de 112 x 112
    fuente = Image.fromarray(img)
    escala = math.hypot(m[0, 0], m[0, 1])
    if escala < 0.6:                 # cara grande: se achica antes con buen filtro (reducir 3-5 veces de golpe da ruido)
        f = escala / 0.9
        fuente = fuente.resize((max(1, int(round(fuente.width * f))), max(1, int(round(fuente.height * f)))), Image.LANCZOS)
        pts = pts * [fuente.width / float(img.shape[1]), fuente.height / float(img.shape[0])]
        m = _semejanza(pts, PLANTILLA)
    if AFINADA:
        pts = _afinar(fuente, m)
        m = m if pts is None else _semejanza(pts, PLANTILLA)
    inv = np.linalg.inv(np.vstack([m, [0, 0, 1]]))[:2]           # PIL pide la inversa (de la cara a la imagen)
    cara = fuente.transform((112, 112), Image.AFFINE, tuple(inv.reshape(-1)), Image.BICUBIC)
    x = np.asarray(cara, np.float32).transpose(2, 0, 1)[None]    # RGB, 0-255
    if CON_ARCFACE:                                              # ArcFace: RGB de -1 a 1
        ses = _sesion(ARCFACE)
        v = ses.run(None, {ses.get_inputs()[0].name: (x - 127.5) / 127.5})[0][0]
    else:
        v = _sesion(SFACE).run(None, {"data": x})[0][0]
    return v / max(1e-9, float(np.linalg.norm(v)))


def _imagenes(item):
    """Los cuadros a mirar de un archivo, en RGB (arrays): la foto, o CUADROS_VIDEO repartidos del video."""
    import numpy as np
    from PIL import Image, ImageOps
    ruta = item["ruta"]
    if item.get("tipo") == "foto":
        try:
            with Image.open(ruta) as im0:
                # (17-dic, «mejora la rapidez»; MEDIDO con 24 fotos de 6000x4000 de la boda 27-nov) el JPEG se decodifica
                # ya achicado a lo justo para el lado largo de 1280 (con su proporción: 1/4 en vez de 1/2): 0,117 ->
                # 0,065 s por foto, el mismo tamaño final y 0,5 de 255 de diferencia media
                ancho, alto = im0.size
                k = 1280.0 / max(1, ancho, alto)
                im0.draft("RGB", (max(1, int(ancho * k)), max(1, int(alto * k))) if k < 1 else (1600, 1600))
                im = ImageOps.exif_transpose(im0).convert("RGB")
            im.thumbnail((1280, 1280))
            return [np.asarray(im)]
        except Exception:
            return []
    dur = float(item.get("dur") or 0.0)
    n = 2 if dur < 4 else (4 if dur < 12 else CUADROS_VIDEO)
    out = []
    # (23-nov, MEDIDO en la boda de JUTIAPA, GoPro 5,3K HEVC: 6 cuadros de una toma = 16,9 s; decodificando con la
    # tarjeta y solo el cuadro clave de antes de cada punto = 2,9 s. Las personas de 57 videos eran lo que mas tardaba
    # de los 224 s. Para saber QUIEN sale no importa el cuadro exacto) En tomas de menos de 4 s, el cuadro exacto: su
    # unico cuadro clave puede ser el primero. Si asi no sale nada, como antes.
    rapido = ["-hwaccel", "auto", "-skip_frame", "nokey"] if dur >= 4 else []
    # (22-dic, mejora 2565) hasta 1080p, ese único cuadro lo abre el procesador con un hilo: arrancar el decodificador de
    # la tarjeta (hasta 6 veces por toma, con las otras IA en ella) costaba más que el cuadro
    if rapido and _activa(2565) and 0 < float(item.get("ancho") or 0) * float(item.get("alto") or 0) <= 2.5e6:
        rapido = ["-threads", "1", "-skip_frame", "nokey"]
    try:                                         # (23-dic, mejora 2776) de cabeza o de lado no se reconoce a nadie: derecha
        import orientacion
        derecha = orientacion.filtro(ruta)
    except Exception:
        derecha = ""
    for k in range(n):
        t = dur * (k + 0.5) / n if dur > 0 else 0.0
        for antes in ([rapido, []] if rapido else [[]]):
            try:
                r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error"] + antes + [
                                    "-ss", "%.2f" % t, "-i", ruta,
                                    "-frames:v", "1", "-vf", "scale=960:960:force_original_aspect_ratio=decrease" + derecha,
                                    "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "3", "-"],
                                   capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
                if r.stdout:
                    out.append(np.asarray(Image.open(io.BytesIO(r.stdout)).convert("RGB")))
                    break
            except Exception:
                pass
    if n and not out:
        # (1.8.0, auditoria) ningun cuadro (ffmpeg fallo o paso el plazo, disco dormido): antes quedaba guardado como
        # «nadie sale» y la festejada podia perder sus tomas para siempre; asi no se guarda y se mira otra vez
        raise RuntimeError("sin cuadros de %s" % os.path.basename(ruta))
    return out


def huellas_de(item):
    """Las huellas de las personas DISTINTAS que salen en el archivo: [[128 numeros], ...] ([] = nadie de frente)."""
    return _mirar(item)[0]


def _juntar(juntas, v, aparte):
    """A qué persona del archivo se le suma la huella v (se promedian); si a ninguna (MISMA), una nueva. Devuelve su lugar en juntas. aparte:
    las que ya salieron en ese mismo cuadro. (25-dic, mejora 3071) La que más se le parece, y nunca dos caras del mismo cuadro en una: VISTO
    en la boda 62, en 8 fotos el novio y su hermano, juntos, quedaban en UNA huella media y las del hermano contaban como del novio."""
    import numpy as np
    mejor, cual = MISMA, None
    for n, g in enumerate(juntas):
        s = float(np.dot(g / np.linalg.norm(g), v))
        if s >= mejor and not (AFINADA and n in aparte):
            mejor, cual = s, n
            if not AFINADA:                                      # (la de antes: la primera que pase)
                break
    if cual is None:
        juntas.append(v.copy())
        return len(juntas) - 1
    juntas[cual] = juntas[cual] + v
    return cual


def _mirar(item, recortes=None):
    """(8-dic, mejora 37) (huellas, alto): las huellas de huellas_de y el alto de la cara MAS GRANDE (parte del alto
    de la imagen), la mediana de los cuadros mirados (un cuadro sin cara cuenta 0): >= CERRADO_ALTO es un primer plano.
    recortes (mejora 2612): {} donde la escena de las caras guarda la de cada persona, por su lugar en las huellas."""
    import numpy as np
    juntas, altos = [], []
    for img in _imagenes(item):
        vistas, ya = detectar(img), set()
        altos.append(max((c[3] for c in vistas), default=0.0) / float(max(1, img.shape[0])))
        for cara in vistas:
            try:
                v = huella(img, cara[4])
            except Exception:
                continue
            n = _juntar(juntas, v, ya)
            ya.add(n)
            if recortes is not None:
                _pagina("recorte", recortes, n, img, cara)
    return ([[round(float(x), 4) for x in (g / np.linalg.norm(g))] for g in juntas],
            round(float(np.median(altos)), 3) if altos else 0.0)


def agrupar(por_archivo, log=None):
    """{clave: [huellas]} -> {clave: ["Persona 1", ...]}: las huellas parecidas son la misma persona en todo el evento.
    «Persona 1» es la que sale en mas archivos. Siempre da lo mismo con los mismos datos (orden fijo).
    log: con él, los grupos van también a la escena de las caras (mejora 2612)."""
    todas, de, _centros, nombre = _grupos(por_archivo)
    if log is not None:
        _pagina("anotar_personas", por_archivo, todas, de, nombre, log)
    out = {k: [] for k in por_archivo}
    for (k, _v), j in zip(todas, de):
        if j >= 0 and nombre[j] not in out[k]:
            out[k].append(nombre[j])
    return out


def centros(por_archivo):
    """(1.9.1) {"Persona 1": (huella media de largo 1, en cuantos archivos sale), ...}: las mismas personas que
    agrupar(). vertical.py reconoce con ellas a la festejada en cada cuadro (para que el 9:16 la siga a ella)."""
    import numpy as np
    todas, de, cs, nombre = _grupos(por_archivo)
    archivos = {}
    for (k, _v), j in zip(todas, de):
        if j >= 0:
            archivos.setdefault(j, set()).add(k)
    return {nombre[j]: (cs[j] / max(1e-9, float(np.linalg.norm(cs[j]))), len(archivos[j])) for j in archivos}


DENSIDAD_FOTOS = 200             # (mejora 2566) hasta tantas fotos con cara; con más, el orden ya no cambia nada


def _por_densidad(todas, misma):
    """(22-dic, mejora 2566) Las caras en otro orden: primero las que más caras parecidas tienen en el evento (la suma de
    sus parecidos desde MISMA). _grupos abre cada persona con la primera cara que le llega, y le llegaban por el NOMBRE del
    archivo. MEDIDO con las huellas guardadas y mirando los recortes: en un evento casi sin fotos el protagonista dependía
    de cómo se llamaran las tomas. XV del 19-dic (50 videos): la festejada en 10 de los 21 videos donde se la ve y 3 de
    otra gente -> 14 y ninguno ajeno; barajando los nombres, en 16 de 60 veces la protagonista era la mamá o la hermana, y
    en la boda sin sus fotos los novios fallaban en 30 de 60 -> siempre ellos. Con 160 fotos ya da lo mismo, y con las 417
    de la boda dejaba fuera 9 perfiles de la novia: por eso solo hasta DENSIDAD_FOTOS."""
    import numpy as np
    if len(todas) < 3 or len({k for k, _x in todas if k.rsplit("|", 1)[0].lower().endswith(FOTO_EXT)}) > DENSIDAD_FOTOS:
        return todas
    v = np.stack([x for _k, x in todas])
    v = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
    peso = np.zeros(len(v), np.float32)
    for a in range(0, len(v), 1024):                             # (por trozos: 5.000 caras son 25 millones de parecidos)
        s = v[a:a + 1024] @ v.T
        peso[a:a + 1024] = np.where(s >= misma, s, 0).sum(axis=1)
    return [todas[i] for i in np.argsort(-peso, kind="stable")]


def _grupos(por_archivo, version=None):
    """(todas las huellas [(clave, huella)], grupo de cada una (-1 = ninguno), suma de cada grupo, nombre de cada
    grupo): la cuenta que comparten agrupar() y centros(). version: de qué huella son, si no son de la de ahora."""
    import numpy as np
    version = version or VERSION
    misma, unir = UMBRALES[version][:2]
    todas = [(k, np.asarray(v, np.float32)) for k in sorted(por_archivo) for v in por_archivo[k] if not isinstance(v, _DeAntes)]
    if _activa(2566):
        todas = _por_densidad(todas, misma)
    sabidas, de_quien, centros = _ya_sabidas(por_archivo)        # (las de un evento analizado con otra huella: su grupo no se discute)
    fijos, de = len(centros), []
    # (25-dic, mejora 3071) dos caras de la misma FOTO son dos personas: en un grupo entra la que más se le parece y la otra busca el suyo.
    # VISTO en la boda 62: el hermano del novio, siempre a su lado, contaba como él y corría su media
    fotos = [version == 3 and k.rsplit("|", 1)[0].lower().endswith(FOTO_EXT) for k, _v in todas]
    # (23-nov, MEDIDO: 30,6 s con 5.323 caras, 5,7 millones de np.linalg.norm, en CADA pasada del analisis) los centros
    # de largo 1 se guardan en una tabla y solo se rehace la fila del centro que cambia (antes, todos por cada cara).
    # Misma cuenta, mismo resultado (comparado cara a cara con la de antes).
    largos = np.zeros((64, len((centros or [x for _k, x in todas[:1]] or [(0,)])[0])), np.float32)

    def al_dia(j):
        nonlocal largos
        while j >= len(largos):
            largos = np.concatenate([largos, np.zeros_like(largos)])
        largos[j] = centros[j] / max(1e-9, np.linalg.norm(centros[j]))
    for j in range(fijos):
        al_dia(j)
    for vuelta in range(2):                                      # la segunda vuelta, con los centros ya asentados
        de, ya = [-1] * len(todas), {}                           # ya: {foto: {grupo: (parecido, qué cara)}}
        for n in range(len(todas)):
            cola = [n]
            while cola:
                i = cola.pop()
                k, v = todas[i]
                suyos = ya.setdefault(k, {}) if fotos[i] else {}
                par = largos[:len(centros)] @ v
                for j, (s, _i) in suyos.items():
                    if s >= par[j]:
                        par[j] = -1.0
                j = int(par.argmax()) if len(par) else -1
                if j >= 0 and par[j] >= misma:
                    s = float(par[j])
                    if j in suyos:                               # la que estaba se le parece menos: a buscar el suyo
                        otra = suyos[j][1]
                        de[otra] = -1
                        cola.append(otra)
                        if not vuelta:
                            centros[j] = centros[j] - todas[otra][1]
                elif vuelta:
                    continue                                     # de nadie
                else:
                    centros.append(np.zeros_like(v))
                    j, s = len(centros) - 1, 1.0
                if not vuelta:
                    centros[j] = centros[j] + v
                    al_dia(j)
                de[i], suyos[j] = j, (s, i)
    todas, de = sabidas + todas, de_quien + de
    if _con_1459():
        de = _unir_partidos(todas, de, centros, unir, fijos)
        if version == 3:
            de = _a_su_dueno(todas, de, centros, misma, len(sabidas))
    archivos = {}
    for (k, _v), j in zip(todas, de):
        if j >= 0:
            archivos.setdefault(j, set()).add(k)
    orden = sorted(archivos, key=lambda j: (-len(archivos[j]), j))
    nombre = {j: "Persona %d" % (n + 1) for n, j in enumerate(orden)}
    return todas, de, centros, nombre


# (15-dic, mejora 1459 de las 1000: «agrupar caras con el umbral del evento») la festejada o el novio partidos en dos
# personas: de perfil, con velo o besando, su cara queda lejos de la de frente (MISMA) y sale «Persona 4» o «Persona 6»
# con 15-80 archivos que no cuentan como protagonista. MEDIDO con las huellas guardadas (centro contra centro):
#  · ArcFace, 5 eventos: los partidos verdaderos a 0,62 (el novio de la boda 14-nov, visto en sus recortes) y 0,65 (la
#    festejada del XV 21-nov); lo más alto entre personas distintas que llega a las dos primeras, 0,34.
#  · SFace (lo que va en el instalador), boda 14-nov: novia 1+4 a 0,73 y novio 2+3 a 0,63 (vistos en sus recortes:
#    de perfil, con velo, besando); dos señoras distintas a 0,57 (por eso solo se une a las DOS primeras: 0,42 lo más
#    alto que les llega). Un grupo que sale con la grande en la misma foto (otra cara a la vez) es otra persona.
#  · Prota (escenas_ia.aplicar_personas) contra el «quien» de la 12B, SFace: tomas de la novia 5/12 -> 10/12, de los
#    novios 9/11 -> 10/11; objeto, lugar e invitados igual (1/35, 0/17, 0/5); fotos con la festejada de CLIP 475 -> 549,
#    sin ella 62 -> 62. Con 3 archivos se unía la cara de unas fotos impresas de niños de una mesa (UNIR_MIN).
#  · SFace afinada (25-dic, mejora 3071), cuatro eventos: los suyos, de 0,50 a 0,66; de otra persona, 0,47 lo más alto. (El parecido de
#    cada huella, en UMBRALES.)
UNIR_EN = 2                      # solo se une a los grupos que salen en más archivos (los protagonistas)
UNIR_JUNTOS = 0.10               # parte de sus fotos en que salen las dos a la vez: más, y son dos personas
UNIR_MIN = 5                     # archivos del grupo partido: uno de 3 (caras de las fotos impresas de una mesa) no
FOTO_EXT = (".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff", ".webp")


_activa = rutas.mejora


def _pagina(que, *a):
    """(22-dic, mejora 2612) Los recortes y las personas, para la escena de las caras (interfaz/datos_analisis.py). Sin una
    ventana que lo pida (TRAILER_PAGINA), nada; nunca frena ni hace caer el análisis."""
    if os.environ.get("TRAILER_PAGINA") == "1":
        try:
            import datos_analisis
            getattr(datos_analisis, que)(*a)
        except Exception:
            pass


def _con_1469():
    try:
        import mejoras
        return mejoras.activa(1469)
    except Exception:
        return True


def _con_1459():
    try:
        import mejoras
        return mejoras.activa(1459)
    except Exception:
        return True


def _unir_partidos(todas, de, centros, umbral, fijos=0):
    """de (grupo de cada huella) con los grupos partidos unidos al protagonista del que son parte. Suma el centro del
    partido al del protagonista (centros() da entonces la huella media de los dos). Mismo resultado con lo mismo.
    fijos: los primeros grupos, que no se unen a nadie (_ya_sabidas)."""
    import numpy as np
    archivos, fotos = {}, {}
    for (k, _v), j in zip(todas, de):
        if j >= 0:
            archivos.setdefault(j, set()).add(k)
            if k.rsplit("|", 1)[0].lower().endswith(FOTO_EXT):
                fotos.setdefault(j, set()).add(k)
    orden = sorted(archivos, key=lambda j: (-len(archivos[j]), j))
    grandes = orden[:UNIR_EN]

    def largo1(j):
        return centros[j] / max(1e-9, float(np.linalg.norm(centros[j])))
    a = {}
    for j in orden[UNIR_EN:]:
        if len(archivos[j]) < UNIR_MIN:
            break                                                # (en orden: los que siguen son más chicos)
        if j < fijos:
            continue
        mejor, cual = umbral, None
        for g in grandes:
            s = float(np.dot(largo1(g), largo1(j)))
            if s >= mejor:
                mejor, cual = s, g
        if cual is None:
            continue
        mias = fotos.get(j, set())
        if len(mias & fotos.get(cual, set())) > UNIR_JUNTOS * max(1, len(mias)):
            continue
        a[j] = cual
    if not a:
        return de
    for j, g in sorted(a.items()):
        centros[g] = centros[g] + centros[j]
    return [a.get(j, j) for j in de]


DE_OTRO = 0.10                   # cuánto más se tiene que parecer a otra persona una cara de un protagonista para ser de ella


def _a_su_dueno(todas, de, centros, misma, fijas):
    """(25-dic, mejora 3071) Con cada grupo partido que se une a un protagonista entran las pocas caras ajenas que tuviera: la que se parece
    bastante más (DE_OTRO) a otra persona del evento es de esa persona. fijas: las primeras caras, que no se mueven (_ya_sabidas)."""
    import numpy as np
    archivos = {}
    for (k, _v), j in zip(todas, de):
        if j >= 0:
            archivos.setdefault(j, set()).add(k)
    grandes = sorted(archivos, key=lambda j: (-len(archivos[j]), j))[:UNIR_EN]
    largos = np.zeros((len(centros), len(centros[0]) if centros else 1), np.float32)
    for j in archivos:
        largos[j] = centros[j] / max(1e-9, float(np.linalg.norm(centros[j])))
    de = list(de)
    for i in range(fijas, len(todas)):
        g, v = de[i], todas[i][1]
        if g in grandes:
            s = largos @ v
            suyo, s[g] = float(s[g]), -1.0
            j = int(s.argmax())
            if s[j] >= misma and s[j] - suyo >= DE_OTRO:
                de[i], centros[g], centros[j] = j, centros[g] - v, centros[j] + v
    return de


def _archivo():
    """Donde se guarda lo ya visto. (25-dic, mejora 3071) Cada huella, en su archivo: el de antes ni se toca."""
    return os.path.join(rutas.ANALISIS, "caras_v3.json" if AFINADA else "caras.json")


def _de_los_altos():
    """De dónde salen los altos: los mide el detector y valen con cualquier huella. De lo de ahora; si aún no hay nada, de lo de antes."""
    return os.path.join(rutas.ANALISIS, "caras.json") if AFINADA and not os.path.isfile(_archivo()) else _archivo()


def _clave(ruta):
    return "%s|%d" % (os.path.basename(ruta), os.path.getsize(ruta))


_ALTOS = {"de": None, "altos": {}}               # (mejora 2544) lo leído, con la fecha y el tamaño de caras.json


def _archivo_altos():
    return os.path.join(rutas.ANALISIS, "caras_altos.json")


def _sello():
    try:
        st = os.stat(_de_los_altos())
        return [st.st_mtime_ns, st.st_size]
    except OSError:
        return None


def _altos_aparte():
    try:
        import mejoras
        return mejoras.activa(2544)
    except Exception:
        return True


def _guardar_altos(altos, sello):
    """(mejora 2544) Los altos, aparte y en chico (caras_altos.json), con el sello del caras.json del que salieron."""
    if sello is None:
        return
    _ALTOS["de"], _ALTOS["altos"] = sello, dict(altos)
    tmp = "%s.%d.tmp" % (_archivo_altos(), os.getpid())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": VERSION, "de": sello, "altos": altos}, f)
        os.replace(tmp, _archivo_altos())
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass


def leer_altos():
    """(8-dic, mejora 37) {clave: alto de la cara mas grande} de lo ya mirado (caras.json); {} si no hay.

    (22-dic, mejora 2544; MEDIDO en el XV 13-dic: caras.json pesa 51 MB —las huellas— y se leía ENTERO para sacar este
    diccionario chico, una vez por plan: 0,6 s cada vez, 1,9 de los 8,9 s de «dónde iría cada toma», y más con el
    equipo cargado) Los altos se recuerdan en el proceso y en un archivo chico aparte (caras_altos.json), que vale
    mientras caras.json no cambie (fecha y tamaño); si cambia, se lee el grande una vez y se rehace el chico. Devuelve
    siempre una copia (reconocer() le agrega)."""
    sello = _sello()
    if sello is None:
        return {}
    aparte = _altos_aparte()
    if aparte:
        if _ALTOS["de"] == sello:
            return dict(_ALTOS["altos"])
        try:
            with open(_archivo_altos(), encoding="utf-8") as f:
                j = json.load(f)
            if j.get("version") == VERSION and j.get("de") == sello and isinstance(j.get("altos"), dict):
                _ALTOS["de"], _ALTOS["altos"] = sello, j["altos"]
                return dict(j["altos"])
        except Exception:
            pass
    try:
        with open(_de_los_altos(), encoding="utf-8") as f:
            j = json.load(f)
        altos = j.get("altos", {}) if j.get("version") == VERSION or AFINADA else {}
    except Exception:
        return {}
    if aparte:
        _guardar_altos(altos, sello)
    return dict(altos)


def leer(viaje=None):
    """{clave: [huellas]} de la huella de ahora: lo de este equipo y lo que viaja con el material."""
    out = {k: h for k, (version, h, _alto) in (_viaje() if viaje is None else viaje).items()
           if version == VERSION or not h and not AFINADA}
    try:
        with open(_archivo(), encoding="utf-8") as f:
            j = json.load(f)
        if j.get("version") == VERSION:
            medias = j.get("personas") or {}
            out.update((k, [_DeAntes(c, medias) if isinstance(c, dict) else c for c in h]) for k, h in j["huellas"].items())
    except Exception:
        pass
    return out


def _viaje():
    """{clave: (versión, huellas, alto o None)} de lo que viaja con el material (.trailer). En caras.json solo van las huellas: de 128
    números son de SFace; de 512, de ArcFace. En caras_v3.json, cada una con el alto de su cara."""
    out = {}
    try:
        import escenas_ia
        for k, v in escenas_ia._leer_viajero("caras.json").items():
            if isinstance(v, list) and (not v or isinstance(v[0], list)):
                out[k] = ({0: 1, 128: 1, 512: 2}.get(len(v[0]) if v else 0), v, None)
        for k, v in escenas_ia._leer_viajero("caras_v3.json").items() if AFINADA else ():
            if isinstance(v, dict) and isinstance(v.get("h"), list):
                out[k] = (3, v["h"], v.get("alto"))
    except Exception:
        pass
    return out


CERCA = 65536                    # al escribirle los metadatos, un archivo cambia unos KB (como datos_analisis._Cuadros.CERCA)


def _con_su_tamano(viaje, claves):
    """Lo que viaja con el material se guarda antes de escribirle los metadatos, que le cambian el tamaño (VISTO en la boda 72: 703 bytes
    más, y ninguna de sus 87 tomas con caras valía en otro equipo): el mismo nombre con casi el mismo tamaño es el mismo archivo."""
    nombres = {}
    for k in viaje:
        nombre, _s, tam = k.rpartition("|")
        nombres.setdefault(nombre, []).append((int(tam), k))
    for k in claves:
        nombre, _s, tam = k.rpartition("|")
        suyas = [v for t, v in nombres.get(nombre, ()) if abs(t - int(tam)) <= CERCA]
        if k not in viaje and len(suyas) == 1:
            viaje[k] = viaje[suyas[0]]


def _guardar(huellas, altos):
    p = _archivo()
    try:
        os.makedirs(rutas.ANALISIS, exist_ok=True)
        j = {"version": VERSION, "huellas": huellas, "altos": altos}
        if AFINADA:
            j["personas"] = {c.de: c.media for h in huellas.values() for c in h if isinstance(c, _DeAntes) and c.media}
            j["huellas"] = {k: [{"de": c.de, "n": c} if isinstance(c, _DeAntes) else c for c in h] for k, h in huellas.items()}
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(j, f)
        os.replace(p + ".tmp", p)
        if _altos_aparte():                      # (mejora 2544) el chico, al día con el grande recién guardado
            _guardar_altos(altos, _sello())
    except OSError:
        pass


# ---- (25-dic, mejora 3071) UN EVENTO YA ANALIZADO CON OTRA HUELLA SIGUE VALIENDO (la persona: lo analizado no se vuelve a analizar)
NUMEROS_RECORTE = 48             # los que dan nombre al recorte de una cara (datos_analisis._nombre_recorte)
OTRA_VEZ = 12                    # fotos de cada protagonista que se vuelven a mirar si su huella era de otra IA (no el evento)


class _DeAntes(list):
    """Una cara de un evento analizado con otra huella. Sus números no se comparan con los de ahora, pero ya dijeron DE QUIÉN es: .de, su
    persona («» = de nadie). .media: la huella de ahora de esa persona, o None si no hace falta o no se sabe. La lista son sus primeros
    números de entonces: con ellos se encuentra su recorte."""

    def __init__(self, cara, medias=None):
        super().__init__(cara["n"])
        self.de = cara["de"]
        self.media = (medias or {}).get(self.de)


def _ya_sabidas(por_archivo):
    """Las _DeAntes de un evento, para _grupos: ([(clave, números)], grupo de cada una (-1 = de nadie), centro de cada grupo). Los grupos van en
    el orden de entonces: cada persona conserva su número."""
    import numpy as np
    caras = [(k, v) for k in sorted(por_archivo) for v in por_archivo[k] if isinstance(v, _DeAntes)]
    archivos, medias = {}, {}
    for k, v in caras:
        if v.de:
            archivos.setdefault(v.de, set()).add(k)
            medias[v.de] = v.media
    lugar = {d: j for j, d in enumerate(sorted(archivos))}
    return ([(k, np.asarray(v, np.float32)) for k, v in caras], [lugar.get(v.de, -1) for _k, v in caras],
            [len(archivos[d]) * np.asarray(medias[d] or [0.0] * 128, np.float32) for d in lugar])


def _de_antes(claves, viaje):
    """{clave: (versión, huellas, alto o None)} de los archivos ya mirados con otra huella: en este equipo (caras.json) o de lo que viaja."""
    out = {k: viaje[k] for k in claves if k in viaje and viaje[k][0] in (1, 2)}
    try:
        with open(os.path.join(rutas.ANALISIS, "caras.json"), encoding="utf-8") as f:
            j = json.load(f)
        if j.get("version") in (1, 2):
            h, a = j["huellas"], j.get("altos") or {}
            out.update((k, (j["version"], h[k], a.get(k))) for k in claves if k in h)
    except Exception:
        pass
    return out


def _media_de_ahora(quien, otros, por, claves):
    """La huella de ahora de una persona de la que solo hay números de otra IA: se miran otra vez unas pocas fotos suyas, no el evento. Mejor
    fotos que videos, sin los otros protagonistas y con poca gente, repartidas por el día; la cara que más se repite en ellas es la suya."""
    import numpy as np
    suyos = sorted((k for k in por if any(c.de == quien for c in por[k])), key=lambda k: (
        any(c.de in otros for c in por[k]), claves[k].get("tipo") != "foto", len(por[k]), k))

    def lo_mira(k):
        rutas.revisar_parada()
        try:
            return _mirar(claves[k])[0]
        except rutas.Detenido:
            raise
        except Exception:
            return []
    for cuantas in (OTRA_VEZ, 3 * OTRA_VEZ):
        donde = sorted(suyos[:4 * cuantas], key=lambda k: (str(claves[k].get("hora") or ""), k))
        donde = [donde[i * len(donde) // cuantas] for i in range(cuantas)] if len(donde) > cuantas else donde
        with ThreadPoolExecutor(HILOS) as ex:
            vistos = [h for h in ex.map(lo_mira, donde) if h]
        juntas, veces = [], []
        for h in vistos:
            ya = set()
            for v in h:
                n = _juntar(juntas, np.asarray(v, np.float32), ya)
                ya.add(n)
                if n == len(veces):
                    veces.append(0)
                veces[n] += 1
        if veces and max(veces) >= max(3, 0.5 * len(vistos)):
            g = juntas[veces.index(max(veces))]
            return [round(float(x), 4) for x in g / np.linalg.norm(g)]
    return None


def _siguen_valiendo(claves, guardado, altos, viaje):
    """Los archivos analizados con otra huella siguen valiendo: cada uno queda con las MISMAS personas y los mismos nombres (la cuenta de
    entonces, con sus números y sus umbrales: no se abre nada). Lo único que hace falta en la huella de ahora es la media de los
    protagonistas, para reconocerlos en un cuadro: si era de SFace, vale la de entonces; si era de ArcFace, sale de unas pocas fotos suyas
    (_media_de_ahora). Rellena guardado y altos. Devuelve ([(media de entonces, media de ahora)] de los protagonistas, cuántos archivos),
    o None si no había nada de antes."""
    import hashlib
    import numpy as np
    faltan = [k for k in claves if k not in guardado]
    puestos = [k for k in claves if any(isinstance(c, _DeAntes) for c in guardado.get(k, ()))]
    tandas = {c.de.split(".")[0] for k in puestos for c in guardado[k] if c.de}
    antes = _de_antes(faltan + puestos, viaje) if faltan or len(tandas) > 1 else {}
    # (la cuenta se hace con todo el evento a la vez: dos carpetas analizadas por separado y ahora juntas llevan la misma novia)
    if not any(k in antes for k in faltan) and (len(tandas) < 2 or any(k not in antes for k in puestos)):
        return None
    version = max((1, 2), key=lambda x: sum(1 for v, h, _a in antes.values() if v == x and h))
    por = {k: h for k, (v, h, _a) in antes.items() if v == version or not h}
    todas, de, cs, nombre = _grupos(por, version)
    tanda = hashlib.sha1("\n".join(sorted(por)).encode("utf-8")).hexdigest()[:8]
    quien = {j: "%s.%05d" % (tanda, int(x.split()[-1])) for j, x in nombre.items()}
    como, salen = {k: [] for k in por}, {}
    for (k, v), j in zip(todas, de):
        como[k].append(_DeAntes({"de": quien.get(j, ""), "n": [round(float(x), 4) for x in v[:NUMEROS_RECORTE]]}))
        salen.setdefault(j, set()).add(k)
    media = {j: cs[j] / max(1e-9, float(np.linalg.norm(cs[j]))) for j in quien}
    primeros = [j for j in sorted(quien, key=quien.get)[:2] if len(salen[j]) >= max(3, 0.08 * len(por))]     # (como vertical.protas)
    if version == 1:
        ahora = {j: [round(float(x), 4) for x in media[j]] for j in media}
    else:
        ahora = {j: _media_de_ahora(quien[j], [quien[o] for o in primeros if o != j], como, claves) for j in primeros}
    medias = {quien[j]: v for j, v in ahora.items()}
    for k, h in como.items():
        for c in h:
            c.media = medias.get(c.de)
        guardado[k] = h
        altos.setdefault(k, antes[k][2])                         # (None: no se sabe, y no se vuelve a mirar por eso)
    return [(media[j], ahora.get(j)) for j in primeros], len(por)


def _firmas_al_dia(eran, por):
    """Lo ya medido con la media de los protagonistas (las franjas 9:16, vertical.json; sus caras en las fotos de la intro, caras_intro.json)
    lleva en la clave la firma de esa media: con la de ahora no se encontraría y el armado lo mediría otra vez. Pasa también a la firma de
    ahora. eran: [(media de entonces, media de ahora)] de _siguen_valiendo."""
    import hashlib
    import numpy as np
    import vertical
    cs = centros(por)
    son = [cs[n][0] for n in sorted(cs, key=lambda n: -cs[n][1])[:2] if cs[n][1] >= max(3, 0.08 * len(por))]         # (como vertical.protas)
    firmas, intro = {}, {}
    for n in range(1, min(len(eran), len(son)) + 1):             # la festejada, o los dos novios
        if all(a and float(np.dot(p, a)) > 0.9 for p, (_e, a) in zip(son[:n], eran)):
            ps = [e for e, _a in eran[:n]], son[:n]
            firmas.update([[vertical._firma_protas(x) for x in ps]])
            intro.update([[hashlib.sha1(",".join("%.1f" % y for p in x for y in list(p)[:24]).encode("ascii")).hexdigest()[:8]
                           for x in ps]])                        # (la de intro_fotos.cajas_suyas)
    with vertical._candado:
        d, cambia = vertical._leer(), {}
        for k in d:
            p = k.rsplit("|", 3)
            if len(p) == 4 and p[1] in firmas:
                cambia["|".join((p[0], firmas[p[1]], p[2], p[3]))] = d[k]
        for k in cambia:
            d.setdefault(k, cambia[k])
    if cambia:
        vertical.guardar()
    p = os.path.join(rutas.ANALISIS, "caras_intro.json")
    try:
        with open(p, encoding="utf-8") as f:
            j = json.load(f)
        mas = {"%s|%s" % (k.rsplit("|", 1)[0], intro[k.rsplit("|", 1)[1]]): v for k, v in j.items() if k.rsplit("|", 1)[-1] in intro}
        if mas:
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                json.dump(dict(mas, **j), f)
            os.replace(p + ".tmp", p)
    except (OSError, ValueError):
        pass


LOS_DOS_PRIMEROS = ("Persona 1", "Persona 2")     # los que salen en más archivos: su número es ese lugar, no cambia de dueño


def _mismo_numero(personas, antes):
    """(25-dic, mejora 3091; MEDIDO en la boda 62: al entrar 5 archivos, «Persona 21» pasaba a ser «Persona 24» y se reescribían los
    metadatos de 113 fotos) CADA QUIEN CONSERVA SU NÚMERO: se numeran por en cuántos archivos salen, y con una foto más el orden
    corría. Quien comparte al menos la mitad de sus archivos con alguien de `antes` es él; los nuevos, los números libres."""
    nuevos, viejos = {}, {}
    for k, ns in personas.items():
        for n in ns or ():
            nuevos.setdefault(n, set()).add(k)
        for v in antes.get(k) or ():
            viejos.setdefault(v, set()).add(k)
    pares = []
    for n, ks in nuevos.items():
        if n not in LOS_DOS_PRIMEROS:
            for v in {v for k in ks for v in antes.get(k) or ()} - set(LOS_DOS_PRIMEROS):
                p = len(ks & viejos[v]) / float(len(ks | viejos[v]))
                if p >= 0.5:
                    pares.append((-p, n, v))
    es, usados = {n: n for n in nuevos if n in LOS_DOS_PRIMEROS}, set(LOS_DOS_PRIMEROS)
    for _p, n, v in sorted(pares):
        if n not in es and v not in usados:
            es[n] = v
            usados.add(v)
    numero = lambda n: int(n.rsplit(" ", 1)[1]) if n.rsplit(" ", 1)[-1].isdigit() else 0
    libre = 3
    for n in sorted((n for n in nuevos if n not in es), key=numero):
        while "Persona %d" % libre in usados:
            libre += 1
        es[n] = "Persona %d" % libre
        usados.add(es[n])
    return {k: [es[n] for n in ns] if ns else ns for k, ns in personas.items()}


def guardar_personas(items, personas):
    """Deja las personas de la IA propia donde el armado las lee (escenas_ia: personas.json y la copia que viaja con el
    material). Reemplaza lo que hubiera de DaVinci en esos archivos: los nombres deben ser de una sola fuente."""
    import escenas_ia
    cache = escenas_ia.leer_personas()
    if rutas.mejora(3091):
        try:
            nuevas = _mismo_numero(personas, cache)
            personas.update(nuevas)                  # (el mismo diccionario: quien lo pidió ve los mismos números)
        except Exception:
            pass
    n = 0
    for it in items:
        try:
            k = _clave(it["ruta"])
        except OSError:
            continue
        if k in personas:
            cache[k] = personas[k]
            n += 1
    escenas_ia._guardar_personas(cache)
    try:
        if AFINADA:                              # (lo de antes ya va en el suyo, caras.json)
            altos = leer_altos()
            escenas_ia._guardar_viajero("caras_v3.json", {k: {"h": h, "alto": altos.get(k)} for k, h in leer().items()
                                                          if not any(isinstance(c, _DeAntes) for c in h)})
        else:
            escenas_ia._guardar_viajero("caras.json", leer())
    except Exception:
        pass
    return n


def reconocer(items, log=print):
    """Las personas de cada archivo del evento: {clave: [personas]}. Lo ya visto (caras.json) no se vuelve a mirar."""
    if not disponible():
        return None

    def se_mira(it):
        return not it.get("error") and (it.get("tipo") == "foto" or float(it.get("dur") or 1.0) > 0.5)
    t0, viaje, claves, valen = time.time(), _viaje(), {}, None
    for it in items:
        try:
            claves[_clave(it["ruta"])] = it
        except OSError:
            continue
    if AFINADA:
        _con_su_tamano(viaje, claves)
    guardado, altos = leer(viaje), leer_altos()
    if AFINADA:
        altos.update((k, alto) for k, (_v, _h, alto) in viaje.items() if alto is not None and k not in altos)
        valen = _siguen_valiendo({k: it for k, it in claves.items() if se_mira(it)}, guardado, altos, viaje)
        if valen:
            log("Reconociendo a las personas: las de %d archivos ya analizados siguen valiendo, no se vuelven a mirar…" % valen[1])
    faltan = []
    for k, it in claves.items():
        # (8-dic, mejora 37) un video ya mirado antes de guardar el alto de la cara se mira otra vez (una sola vez)
        # (23-dic) uno de un solo cuadro no da ninguno y «faltaba» en cada análisis: como en ia_tomas.falta
        if (k not in guardado or (it.get("tipo") != "foto" and k not in altos)) and se_mira(it):
            faltan.append((k, it))
    if faltan:
        log("Reconociendo a las personas con la IA propia: %d fotos y %d videos (%d a la vez)…" % (
            sum(1 for _, i in faltan if i.get("tipo") == "foto"), sum(1 for _, i in faltan if i.get("tipo") != "foto"), HILOS))

        def uno(par):
            rutas.revisar_parada()
            try:
                recortes = {}
                r = _mirar(par[1], recortes)
                _pagina("anotar_caras", r[0], par[1], recortes, log)
                return par[0], r
            except rutas.Detenido:
                raise
            except Exception:
                return par[0], (None, None)
        dicho = t0
        try:
            with ThreadPoolExecutor(HILOS) as ex:
                for n, (k, (h, alto)) in enumerate(ex.map(uno, faltan), 1):
                    if h is not None:
                        guardado[k] = h
                        altos[k] = alto
                    # (23-nov, «que no se quede parado») de 100 en 100 eran ~35 s sin decir nada: tambien cada 6 s
                    if n % 100 == 0 or n == len(faltan) or time.time() - dicho >= 6.0:
                        dicho = time.time()
                        log("  personas %d/%d" % (n, len(faltan)))
        finally:                                 # (25-dic) también si se cancela a medias: lo ya mirado no se repite
            _guardar(guardado, altos)
    elif valen:
        _guardar(guardado, altos)
    por = {k: guardado[k] for k in claves if k in guardado}
    if valen:
        try:
            _firmas_al_dia(valen[0], por)
        except Exception:                        # (solo ahorra volver a medirlo)
            pass
    personas = agrupar(por, log)
    if faltan or valen:
        con = sum(1 for v in personas.values() if v)
        log("Personas reconocidas en %d archivos en %.0f s: %d personas distintas; sale alguien de frente en %d." % (
            len(faltan) + (valen[1] if valen else 0), time.time() - t0, len({p for v in personas.values() for p in v}), con))
    return personas


def cajas_de(item, protas):
    """(22-dic, mejora 2543) Las caras de la persona festejada (en una boda, de los novios) en UNA foto: [(x, y, ancho,
    alto)] de 0 a 1 sobre la foto derecha; [] si no sale de frente o no hay IA de caras. protas: sus huellas medias
    (vertical.protas). El cierre con fotos recorta cada foto hacia ELLA: VISTO en el XV 13-dic, la carta del abanico
    enseñaba a la mamá (la cara más grande de la foto) y la festejada quedaba tapada. ~0,2 s por foto."""
    import numpy as np
    if protas is None or not len(protas) or not disponible():
        return []
    try:
        img = _imagenes(item)[0]
        cajas = sorted(detectar(img), key=lambda b: -b[3])[:12]
    except Exception:
        return []
    h, w = img.shape[:2]
    huellas = {}
    out, usadas = [], set()
    for p in protas:                                               # la cara que más se le parece a cada protagonista
        mejor, cual = EN_FOTO, -1
        for i, b in enumerate(cajas):
            if i in usadas:
                continue
            if i not in huellas:
                try:
                    huellas[i] = huella(img, b[4])
                except Exception:
                    huellas[i] = None
            if huellas[i] is None:
                continue
            s = float(np.dot(p, huellas[i]))
            if s >= mejor:
                mejor, cual = s, i
        if cual >= 0:
            usadas.add(cual)
            b = cajas[cual]
            out.append((round(min(1.0, max(0.0, float(b[0]) / w)), 4), round(min(1.0, max(0.0, float(b[1]) / h)), 4),
                        round(min(1.0, float(b[2]) / w), 4), round(min(1.0, float(b[3]) / h), 4)))
    return out


def repaso(items, log=print, quien="la festejada", protas=1, n=3):
    """(7-dic, la persona: «pule más las animaciones… no es igual al ejemplo») Unas fotos de la festejada con TODAS sus
    caras pasan por la pantalla de trabajo (modo «caras» de Trabajo.qml, como en la propuesta 4). Por foto, una línea
    «caras ARCHIVO | {"c": [[x, y, ancho, alto], ...], "p": [i, ...], "en": N, "de": M, "q": quien}»: las cajas de YuNet
    de 0 a 1 sobre la foto derecha, cuáles son la festejada (o los novios: protas) por su huella, y en cuántas fotos sale
    de cuántas. Solo con lo que ya guardó reconocer() (caras.json); sin huellas no manda nada. ~0,3 s por foto."""
    import numpy as np
    if not disponible():
        return 0
    guardado = leer()
    por, de_k = {}, {}
    for it in items:
        if it.get("error") or it.get("descartar") or not it.get("ruta"):
            continue
        try:
            k = _clave(it["ruta"])
        except OSError:
            continue
        if k in guardado:
            por[k], de_k[k] = guardado[k], it
    if not por:
        return 0
    quienes, cs = agrupar(por), centros(por)
    nombres = [x for x in ("Persona %d" % (i + 1) for i in range(max(1, protas))) if x in cs]
    fotos = [k for k in por if de_k[k].get("tipo") == "foto"]
    con = [k for k in fotos if any(x in quienes.get(k, []) for x in nombres)]
    if not con:
        return 0
    # las que más cuentan: con gente junto a ella, nítidas, y de momentos distintos
    con.sort(key=lambda k: (-min(4, len(quienes.get(k, []))), -float(de_k[k].get("nitidez") or 0)))
    # candidatas de momentos distintos primero; se enseñan solo las que tienen a la festejada reconocida en su caja
    cand, momentos = [], set()
    for vuelta in (0, 1):
        for k in con:
            m = str(de_k[k].get("momento") or "")
            if k not in cand and (vuelta == 1 or m not in momentos):
                momentos.add(m)
                cand.append(k)
    hechas = []
    for k in cand[:n * 4]:
        it = de_k[k]
        try:
            img = _imagenes(it)[0]
            cajas = detectar(img)
        except Exception:
            continue
        if not cajas:
            continue
        h, w = img.shape[:2]
        cajas = sorted(cajas, key=lambda b: -b[3])[:12]            # las más grandes primero (las del fondo sobran)
        prota = []
        for nm in nombres:                                         # la cara que más se le parece a cada protagonista
            mejor, cual = EN_FOTO, -1
            for i, b in enumerate(cajas):
                if i in prota:
                    continue
                try:
                    v = huella(img, b[4])
                except Exception:
                    continue
                s = float(np.dot(cs[nm][0], v))
                if s >= mejor:
                    mejor, cual = s, i
            if cual >= 0:
                prota.append(cual)
        if not prota:
            continue
        hechas.append((str(it.get("hora") or ""), os.path.basename(it["ruta"]), {
            "c": [[round(min(1.0, max(0.0, float(b[0]) / w)), 4), round(min(1.0, max(0.0, float(b[1]) / h)), 4),
                   round(min(1.0, float(b[2]) / w), 4), round(min(1.0, float(b[3]) / h), 4)] for b in cajas],
            "p": prota, "en": len(con), "de": len(fotos), "q": quien}))
        if len(hechas) >= n:
            break
    for _hora, nombre, dato in sorted(hechas):
        log("caras %s | %s" % (nombre, json.dumps(dato, ensure_ascii=False, separators=(",", ":"))))
    return len(hechas)

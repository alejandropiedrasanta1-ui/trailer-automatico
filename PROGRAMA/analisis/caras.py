# -*- coding: utf-8 -*-
"""
caras.py - Las PERSONAS de cada foto y video con una IA propia (18-nov), sin esperar a DaVinci.

La persona (18-nov): «debería usar el 100 % de CPU o GPU para terminar luego y no lo está haciendo»; «si no lo
analizara DaVinci fuera más rápido, o sea con otra IA». El reconocimiento de personas de DaVinci (IntelliSearch) tarda
~20 min en un evento, trabaja con un solo nucleo y no se puede apurar. Esto hace lo mismo durante el analisis, con
todos los nucleos y sobre unos pocos cuadros de cada toma:

    1. detectar las caras de cada cuadro     YuNet  (recursos/modelos/face_detection_yunet_2023mar.onnx, licencia MIT)
    2. la «huella» de cada cara (128 numeros) SFace (recursos/modelos/face_recognition_sface_2021dec.onnx, Apache 2.0)
    3. agrupar las huellas parecidas          -> «Persona 1», «Persona 2»... (la 1 es la que sale en mas archivos)

Queda en el MISMO sitio y formato que lo de DaVinci (escenas_ia: personas.json, {nombre|tamaño: [personas]}), asi el
armado no nota la diferencia (aplicar_personas -> it["caras"], it["prota"]) y DaVinci ya no tiene nada que reconocer.
Solo onnxruntime + numpy + Pillow (lo que ya trae el instalador): sin OpenCV.

    reconocer(items, log)   -> {clave: [personas]} de todo el evento (lo ya visto no se repite: datos/analisis/caras.json)
    disponible()            -> estan los dos modelos y onnxruntime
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
ARCFACE = os.path.join(rutas.DATOS, "ia_local", "modelos", "w600k_r50.onnx")
CON_ARCFACE = os.environ.get("TRAILER_ARCFACE") != "0" and os.path.isfile(ARCFACE)
VERSION = 2 if CON_ARCFACE else 1
DIM = 512 if CON_ARCFACE else 128
LADO = 640                       # YuNet mira la imagen en 640 x 640 (se rellena con negro lo que falte)
PUNTAJE_MIN = 0.80               # confianza minima de que es una cara
ALTO_MIN = 0.045                 # la cara debe medir al menos esto del alto de la imagen (las del fondo no dicen nada)
MISMA = 0.42                     # parecido (coseno) desde el que dos huellas son la misma persona (SFace: 0,363)
if CON_ARCFACE:
    MISMA = MISMA_ARCFACE = 0.40     # ArcFace (MEDIDO en el XV 21-nov, ver la nota del mapa: tema analisis)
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
    return all(os.path.isfile(_ruta(f)) for f in ("face_detection_yunet_2023mar.onnx", "face_recognition_sface_2021dec.onnx"))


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
    lienzo[:nh, :nw] = chica[:, :, ::-1]                         # BGR, 0-255 (como lo pide el modelo)
    s = _sesion("face_detection_yunet_2023mar.onnx")
    sal = dict(zip([o.name for o in s.get_outputs()], s.run(None, {"input": lienzo.transpose(2, 0, 1)[None]})))
    cajas = []
    for paso in (8, 16, 32):
        cols = LADO // paso
        cls = sal["cls_%d" % paso][0, :, 0]
        obj = sal["obj_%d" % paso][0, :, 0]
        p = np.sqrt(np.clip(cls, 0, 1) * np.clip(obj, 0, 1))
        cuales = np.nonzero(p >= PUNTAJE_MIN)[0]
        if not len(cuales):
            continue
        bb, kp = sal["bbox_%d" % paso][0][cuales], sal["kps_%d" % paso][0][cuales]
        c, r = (cuales % cols).astype(np.float32), (cuales // cols).astype(np.float32)
        cx, cy = (c + bb[:, 0]) * paso, (r + bb[:, 1]) * paso
        ww, hh = np.exp(bb[:, 2]) * paso, np.exp(bb[:, 3]) * paso
        for i in range(len(cuales)):
            pts = [((kp[i, 2 * n] + c[i]) * paso / esc, (kp[i, 2 * n + 1] + r[i]) * paso / esc) for n in range(5)]
            cajas.append(((cx[i] - ww[i] / 2) / esc, (cy[i] - hh[i] / 2) / esc, ww[i] / esc, hh[i] / esc, pts, float(p[cuales[i]])))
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
    inv = np.linalg.inv(np.vstack([m, [0, 0, 1]]))[:2]           # PIL pide la inversa (de la cara a la imagen)
    cara = fuente.transform((112, 112), Image.AFFINE, tuple(inv.reshape(-1)), Image.BICUBIC)
    x = np.asarray(cara, np.float32).transpose(2, 0, 1)[None]    # RGB, 0-255
    if CON_ARCFACE:                                              # ArcFace: RGB de -1 a 1
        ses = _sesion(ARCFACE)
        v = ses.run(None, {ses.get_inputs()[0].name: (x - 127.5) / 127.5})[0][0]
    else:
        v = _sesion("face_recognition_sface_2021dec.onnx").run(None, {"data": x})[0][0]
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


def _mirar(item, recortes=None):
    """(8-dic, mejora 37) (huellas, alto): las huellas de huellas_de y el alto de la cara MAS GRANDE (parte del alto
    de la imagen), la mediana de los cuadros mirados (un cuadro sin cara cuenta 0): >= CERRADO_ALTO es un primer plano.
    recortes (mejora 2612): {} donde la escena de las caras guarda la de cada persona, por su lugar en las huellas."""
    import numpy as np
    juntas, altos = [], []
    for img in _imagenes(item):
        vistas = detectar(img)
        altos.append(max((c[3] for c in vistas), default=0.0) / float(max(1, img.shape[0])))
        for cara in vistas:
            try:
                v = huella(img, cara[4])
            except Exception:
                continue
            for n, g in enumerate(juntas):                       # la misma persona en otro cuadro: se promedia
                if float(np.dot(g[0] / np.linalg.norm(g[0]), v)) >= MISMA:
                    g[0] += v
                    break
            else:
                n = len(juntas)
                juntas.append([v.copy()])
            if recortes is not None:
                _pagina("recorte", recortes, n, img, cara)
    return ([[round(float(x), 4) for x in (g[0] / np.linalg.norm(g[0]))] for g in juntas],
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


def _por_densidad(todas):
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
        peso[a:a + 1024] = np.where(s >= MISMA, s, 0).sum(axis=1)
    return [todas[i] for i in np.argsort(-peso, kind="stable")]


def _grupos(por_archivo):
    """(todas las huellas [(clave, huella)], grupo de cada una (-1 = ninguno), suma de cada grupo, nombre de cada
    grupo): la cuenta que comparten agrupar() y centros()."""
    import numpy as np
    todas = [(k, np.asarray(v, np.float32)) for k in sorted(por_archivo) for v in por_archivo[k]]
    if _activa(2566):
        todas = _por_densidad(todas)
    centros, cuenta, de = [], [], []
    # (23-nov, MEDIDO: 30,6 s con 5.323 caras, 5,7 millones de np.linalg.norm, en CADA pasada del analisis) los centros
    # de largo 1 se guardan en una tabla y solo se rehace la fila del centro que cambia (antes, todos por cada cara).
    # Misma cuenta, mismo resultado (comparado cara a cara con la de antes).
    largos = np.zeros((64, len(todas[0][1]) if todas else 1), np.float32)

    def al_dia(j):
        nonlocal largos
        if j >= len(largos):
            largos = np.concatenate([largos, np.zeros_like(largos)])
        largos[j] = centros[j] / max(1e-9, np.linalg.norm(centros[j]))
    for _vuelta in range(2):                                     # la segunda vuelta, con los centros ya asentados
        de = []
        for k, v in todas:
            if centros:
                par = largos[:len(centros)] @ v
                j = int(par.argmax())
                if par[j] >= MISMA:
                    if _vuelta == 0:
                        centros[j] += v
                        cuenta[j] += 1
                        al_dia(j)
                    de.append(j)
                    continue
            if _vuelta == 0:
                centros.append(v.copy())
                cuenta.append(1)
                de.append(len(centros) - 1)
                al_dia(len(centros) - 1)
            else:
                de.append(-1)
    if _con_1459():
        de = _unir_partidos(todas, de, centros)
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
UNIR_ARCFACE = 0.50
UNIR_SFACE = 0.60
UNIR_EN = 2                      # solo se une a los grupos que salen en más archivos (los protagonistas)
UNIR_JUNTOS = 0.10               # parte de sus fotos en que salen las dos a la vez: más, y son dos personas
UNIR_MIN = 5                     # archivos del grupo partido: uno de 3 (caras de las fotos impresas de una mesa) no
FOTO_EXT = (".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff", ".webp")


def _activa(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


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


def _unir_partidos(todas, de, centros):
    """de (grupo de cada huella) con los grupos partidos unidos al protagonista del que son parte. Suma el centro del
    partido al del protagonista (centros() da entonces la huella media de los dos). Mismo resultado con lo mismo."""
    import numpy as np
    archivos, fotos = {}, {}
    for (k, _v), j in zip(todas, de):
        if j >= 0:
            archivos.setdefault(j, set()).add(k)
            if k.rsplit("|", 1)[0].lower().endswith(FOTO_EXT):
                fotos.setdefault(j, set()).add(k)
    orden = sorted(archivos, key=lambda j: (-len(archivos[j]), j))
    grandes = orden[:UNIR_EN]
    umbral = UNIR_ARCFACE if CON_ARCFACE else UNIR_SFACE

    def largo1(j):
        return centros[j] / max(1e-9, float(np.linalg.norm(centros[j])))
    a = {}
    for j in orden[UNIR_EN:]:
        if len(archivos[j]) < UNIR_MIN:
            break                                                # (en orden: los que siguen son más chicos)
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


def _archivo():
    return os.path.join(rutas.ANALISIS, "caras.json")


def _clave(ruta):
    return "%s|%d" % (os.path.basename(ruta), os.path.getsize(ruta))


_ALTOS = {"de": None, "altos": {}}               # (mejora 2544) lo leído, con la fecha y el tamaño de caras.json


def _archivo_altos():
    return os.path.join(rutas.ANALISIS, "caras_altos.json")


def _sello():
    try:
        st = os.stat(_archivo())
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
        with open(_archivo(), encoding="utf-8") as f:
            j = json.load(f)
        altos = j.get("altos", {}) if j.get("version") == VERSION else {}
    except Exception:
        return {}
    if aparte:
        _guardar_altos(altos, sello)
    return dict(altos)


def leer():
    viajero = {}
    try:                                         # lo que viaja con el material (.trailer/caras.json)
        import escenas_ia
        viajero = escenas_ia._leer_viajero("caras.json")
    except Exception:
        pass
    try:
        with open(_archivo(), encoding="utf-8") as f:
            j = json.load(f)
        return dict(_del_modelo(viajero), **(j.get("huellas", {}) if j.get("version") == VERSION else {}))
    except Exception:
        return _del_modelo(viajero)


def _del_modelo(huellas):
    """Solo las huellas del modelo de ahora (SFace 128 / ArcFace 512): la copia que viaja con el material no dice cual."""
    return {k: v for k, v in (huellas or {}).items()
            if isinstance(v, list) and (not v or (isinstance(v[0], list) and len(v[0]) == DIM))}


def guardar_personas(items, personas):
    """Deja las personas de la IA propia donde el armado las lee (escenas_ia: personas.json y la copia que viaja con el
    material). Reemplaza lo que hubiera de DaVinci en esos archivos: los nombres deben ser de una sola fuente."""
    import escenas_ia
    cache = escenas_ia.leer_personas()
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
        escenas_ia._guardar_viajero("caras.json", leer())
    except Exception:
        pass
    return n


def reconocer(items, log=print):
    """Las personas de cada archivo del evento: {clave: [personas]}. Lo ya visto (caras.json) no se vuelve a mirar."""
    if not disponible():
        return None
    guardado, altos = leer(), leer_altos()
    faltan, claves = [], {}
    for it in items:
        try:
            k = _clave(it["ruta"])
        except OSError:
            continue
        claves[k] = it
        # (8-dic, mejora 37) un video ya mirado antes de guardar el alto de la cara se mira otra vez (una sola vez)
        # (23-dic) uno de un solo cuadro no da ninguno y «faltaba» en cada análisis: como en ia_tomas.falta
        if (k not in guardado or (it.get("tipo") != "foto" and k not in altos)) and not it.get("error") and (
                it.get("tipo") == "foto" or float(it.get("dur") or 1.0) > 0.5):
            faltan.append((k, it))
    t0 = time.time()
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
        with ThreadPoolExecutor(HILOS) as ex:
            for n, (k, (h, alto)) in enumerate(ex.map(uno, faltan), 1):
                if h is not None:
                    guardado[k] = h
                    altos[k] = alto
                # (23-nov, «que no se quede parado») de 100 en 100 eran ~35 s sin decir nada: tambien cada 6 s
                if n % 100 == 0 or n == len(faltan) or time.time() - dicho >= 6.0:
                    dicho = time.time()
                    log("  personas %d/%d" % (n, len(faltan)))
        try:
            os.makedirs(rutas.ANALISIS, exist_ok=True)
            with open(_archivo() + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"version": VERSION, "huellas": guardado, "altos": altos}, f)
            os.replace(_archivo() + ".tmp", _archivo())
            if _altos_aparte():                  # (mejora 2544) el chico, al día con el grande recién guardado
                _guardar_altos(altos, _sello())
        except OSError:
            pass
    personas = agrupar({k: guardado[k] for k in claves if k in guardado}, log)
    if faltan:
        con = sum(1 for v in personas.values() if v)
        log("Personas reconocidas en %d archivos en %.0f s: %d personas distintas; sale alguien de frente en %d." % (
            len(faltan), time.time() - t0, len({p for v in personas.values() for p in v}), con))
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
        mejor, cual = MISMA, -1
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
            mejor, cual = MISMA, -1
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

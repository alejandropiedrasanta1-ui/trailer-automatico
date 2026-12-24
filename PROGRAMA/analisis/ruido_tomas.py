# -*- coding: utf-8 -*-
"""
ruido_tomas.py - Mide el ruido de cada video. Es el MISMO proceso para cualquier toma que entre a una plantilla:
camara, celular o dron, de dia o de noche.

Como se mide: 3 cuadros del video llevados al tamano de la linea de tiempo (1920x1080, que es donde se ve el ruido), en
bloques de 16x16. En cada bloque se mira lo que queda al quitar la imagen (un pasa-altos, metodo de Immerkaer) y se toma
el de los bloques mas LISOS (percentil 10) que no esten quemados ni en negro: la textura y el movimiento no cuentan.
Devuelve {"luz", "sombra", "color"} en la escala 0-1 de la imagen; ruido.py lo convierte en un nivel de 1 a 5.

Calibrado con ruido puesto a proposito sobre tomas limpias (x1000): 0.8/255 -> 1.8 · 1.5/255 -> 3.0 · 3.1/255 -> 5.4 ·
5.6/255 -> 9.5 · 8.9/255 -> 14.9. Una toma limpia de camara o celular con buena luz da entre 0.7 y 1.6.

El resultado se guarda en datos/analisis/ruido_tomas.json (por ruta, tamano y fecha del archivo): cada video se mide
una sola vez.
"""
import os
import json
import threading
import subprocess
from concurrent.futures import ThreadPoolExecutor

import rutas

ANCHO, ALTO, LADO = 1920, 1080, 16
PUNTOS = (0.25, 0.5, 0.75)                      # en que parte del video se toman los cuadros
REF_SOMBRA, PISO_SOMBRA = 0.25, 0.07            # el ruido de una sombra cuenta como si la zona tuviera luz 0.25
VERSION = 2                                     # sube al cambiar la forma de medir: lo medido antes se vuelve a medir
CACHE = os.path.join(rutas.ANALISIS, "ruido_tomas.json")
_candado = rutas.__dict__.setdefault("_RUIDO_CANDADO", threading.Lock())      # (1.8.1) el mismo en todas las cargas


# (15-dic, mejora 1869, la auditoría de lo vertical) Un video VERTICAL se llevaba también a 1920x1080 «llenando»: un
# 4K vertical (2160x3840 visto) quedaba a 0,89 de su tamaño y recortado a la franja del medio, y un 4K horizontal a 0,5.
# MEDIDO con el MISMO video, con y sin la marca de giro (e8/medir_ab.py): con grano, luz 5,6 contra 8,8 y sombra 5,5
# contra 28,2 (nivel 2 contra 5); muy comprimido, como un celular, 0,45 contra 0,02: la vertical salía con OTRO ruido
# por estar de pie (en la boda 27-nov, las verticales del iPhone 2,9 y su horizontal 13,1), y eso cambia su peso en el
# plan (build_trailers._peso_ruido) y su reducción de ruido. Ahora cada toma se mide al tamaño de SU línea: la vertical
# a 1080x1920 (la línea 9:16), entera, a la misma escala que la horizontal: el mismo video da lo mismo (5,6 y 5,6;
# 0,45 y 0,46). Lo ya medido no se vuelve a medir (la clave no cambia).
VERTICAL_LINEA = "scale='if(gt(ih,iw),%d,%d)':'if(gt(ih,iw),%d,%d)':force_original_aspect_ratio=increase:flags=bicubic," \
    "crop='if(gt(ih,iw),%d,%d)':'if(gt(ih,iw),%d,%d)'" % ((ALTO, ANCHO, ANCHO, ALTO) * 2)


def _de_pie():
    try:
        import mejoras
        return mejoras.activa(1869)
    except Exception:
        return True


def _ppm(b):
    """La imagen de un PPM (P6, 8 bits) en RGB float, o None."""
    import re
    import numpy as np
    # (23-dic, VISTO en el XV 19-dic: una vertical oscura «faltaba» en cada análisis) tras el 255 va UN separador y luego
    # la imagen: con split() se perdían los primeros píxeles si valían 9-13 o 32, y con ellos el cuadro entero
    m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", b or b"")
    if m is None:
        return None
    w, h = int(m.group(1)), int(m.group(2))
    if len(b) - m.end() < w * h * 3:
        return None
    return np.frombuffer(b, np.uint8, w * h * 3, m.end()).reshape(h, w, 3).astype(np.float32) / 255.0


def _cuadro(ruta, t):
    import numpy as np
    if _de_pie():
        cmd = ["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "error", "-ss", "%.2f" % t, "-i", ruta,
               "-frames:v", "1", "-vf", VERTICAL_LINEA, "-f", "image2pipe", "-c:v", "ppm", "-pix_fmt", "rgb24", "-"]
        try:
            b = subprocess.run(cmd, capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA).stdout
        except Exception:
            return None
        x = _ppm(b)
        return x if x is not None and x.shape[0] * x.shape[1] == ANCHO * ALTO else None
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "error", "-ss", "%.2f" % t, "-i", ruta, "-frames:v", "1",
           "-vf", "scale=%d:%d:force_original_aspect_ratio=increase:flags=bicubic,crop=%d:%d" % (ANCHO, ALTO, ANCHO, ALTO),
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    try:
        b = subprocess.run(cmd, capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA).stdout
    except Exception:
        return None
    if len(b) != ANCHO * ALTO * 3:
        return None
    return np.frombuffer(b, np.uint8).reshape(ALTO, ANCHO, 3).astype(np.float32) / 255.0


def _alta(c):
    return (c[:-2, :-2] - 2 * c[:-2, 1:-1] + c[:-2, 2:] - 2 * c[1:-1, :-2] + 4 * c[1:-1, 1:-1] - 2 * c[1:-1, 2:]
            + c[2:, :-2] - 2 * c[2:, 1:-1] + c[2:, 2:])


def _bloques(d):
    n, m = (d.shape[0] // LADO) * LADO, (d.shape[1] // LADO) * LADO
    return d[:n, :m].reshape(n // LADO, LADO, m // LADO, LADO)


def _mitad(c):
    """La imagen a la mitad (promedio de 2x2): ahi se ve el ruido grueso, el de manchas, que deja la compresion."""
    n, m = (c.shape[0] // 2) * 2, (c.shape[1] // 2) * 2
    return c[:n, :m].reshape(n // 2, 2, m // 2, 2).mean((1, 3))


def _sigma_bloques(c):
    """Ruido por bloque de un canal, en fino y en grueso (2x y 4x). El grueso se multiplica por su escala: con ruido
    de grano fino las tres escalas dan lo mismo; con ruido de manchas (video de noche comprimido) gana la gruesa."""
    import numpy as np
    k = (np.pi / 2) ** 0.5 / 6.0
    fino = np.abs(_bloques(_alta(c))).mean((1, 3)) * k
    res, escala, lado = fino, 1, LADO
    for _ in (2, 4):
        c = _mitad(c)
        escala, lado = escala * 2, lado // 2
        a = np.abs(_alta(c))
        n, m = (a.shape[0] // lado) * lado, (a.shape[1] // lado) * lado
        g = a[:n, :m].reshape(n // lado, lado, m // lado, lado).mean((1, 3)) * k * escala
        f = min(res.shape[0], g.shape[0]), min(res.shape[1], g.shape[1])
        res = np.maximum(res[:f[0], :f[1]], g[:f[0], :f[1]])
    return res


def ruido_de_cuadro(x):
    """Ruido de una imagen RGB float (alto, ancho, 3) en 0-1: {"luz", "sombra", "color"}.
    "sombra" es el ruido de las zonas oscuras en proporcion a su luz (lo que se nota al mirar una toma de noche)."""
    import numpy as np
    y = 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]
    sy = _sigma_bloques(y)
    sc = (_sigma_bloques(x[..., 2] - y) + _sigma_bloques(x[..., 0] - y)) / 2
    my = _bloques(y[1:-1, 1:-1]).mean((1, 3))[:sy.shape[0], :sy.shape[1]]
    ok = (my > 0.02) & (my < 0.90)                 # ni negro puro ni quemado: ahi el ruido esta recortado
    if ok.sum() < 50:
        ok = np.ones_like(my, bool)
    som = ok & (my < 0.30)
    r = {"luz": float(np.percentile(sy[ok], 10)), "color": float(np.percentile(sc[ok], 10))}
    if som.sum() >= 50:
        rel = REF_SOMBRA / np.maximum(PISO_SOMBRA, my[som])
        r["sombra"] = float(np.percentile(sy[som] * rel, 10))
        r["color"] = max(r["color"], float(np.percentile(sc[som] * rel, 10)))
    else:
        r["sombra"] = r["luz"]
    return r


def medir(ruta, dur=None):
    """Ruido de un video (mediana de 3 cuadros) o None si no se pudo leer."""
    dur = float(dur or 0) or 4.0
    ms = []
    for f in PUNTOS:
        x = _cuadro(ruta, max(0.1, dur * f))
        if x is not None:
            ms.append(ruido_de_cuadro(x))
    if not ms:
        return None
    return {k: round(sorted(m[k] for m in ms)[len(ms) // 2], 6) for k in ms[0]}


def _clave(ruta):
    try:
        st = os.stat(ruta)
        return "v%d|%s|%d|%d" % (VERSION, os.path.normcase(os.path.abspath(ruta)), st.st_size, int(st.st_mtime))
    except OSError:
        return None


def leer_cache():
    try:
        with open(CACHE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _guardar(cache):
    """(15-dic) Como analizar_material._guardar_json: un temporal por proceso e hilo (el motor y el armado guardan este
    archivo a la vez: con un solo «.tmp» chocaban) y os.replace con reintento si Windows lo tiene abierto."""
    import time
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = "%s.%d-%d.tmp" % (CACHE, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f)
        for vez in range(80):
            try:
                os.replace(tmp, CACHE)
                return
            except PermissionError:
                if vez == 79:
                    raise
                time.sleep(0.05)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


# clave -> threading.Event de los videos que se estan midiendo ahora. En rutas (un solo modulo para todos): build_trailers
# carga este archivo como modulo NUEVO en cada armado (_modulo) y con un dict propio no veria lo que mide el motor
_en_curso = rutas.__dict__.setdefault("_RUIDO_EN_CURSO", {})


def _uno(t):
    """Mide un video y lo guarda en el cache (o espera si otro hilo ya lo esta midiendo). Devuelve la medida o None."""
    ruta, dur, k = t
    with _candado:
        ya = leer_cache().get(k)               # otro hilo lo termino justo antes: no se mide otra vez
        if isinstance(ya, dict):
            return ya
        ev = _en_curso.get(k)
        propio = ev is None
        if propio:
            ev = _en_curso[k] = threading.Event()
    if not propio:
        ev.wait(180)
        return leer_cache().get(k)
    try:
        m = None if rutas.PARAR.is_set() else medir(ruta, dur)
        if m:
            with _candado:
                try:
                    c = leer_cache()
                    c[k] = m
                    _guardar(c)
                except Exception:
                    pass
        return m
    finally:
        with _candado:
            _en_curso.pop(k, None)
        ev.set()


ALIAS_BYTES = 65536    # lo que cambia el tamaño al escribir los metadatos visibles (MEDIDO: 31 a 535 bytes)


def _partes(k):
    """(versión, carpeta, tamaño, fecha) de una clave «v2|ruta|tamaño|fecha»: lo que queda al renombrar en su sitio."""
    try:
        v, resto = k.split("|", 1)
        ruta, tam, mt = resto.rsplit("|", 2)
        return v, os.path.dirname(ruta), int(tam), int(mt)
    except ValueError:
        return None


def _con_alias():
    """Mejora 983 de las 1000 (una segunda llave), para el ruido."""
    try:
        import mejoras
        return mejoras.activa(1983)
    except Exception:
        return True


def _por_historia():
    """Mejora 2354: el ruido ya medido se reconoce por la historia de nombres del archivo."""
    try:
        import mejoras
        return mejoras.activa(2354)
    except Exception:
        return True


def _de_antes(k, indice, repetidas):
    """La medida guardada del MISMO archivo con otro nombre y metadatos: misma carpeta y fecha, tamaño a menos de
    ALIAS_BYTES. Si dos archivos de la carpeta tienen hoy la misma fecha, solo con el tamaño exacto. None si hay dudas."""
    x = _partes(k)
    if not x:
        return None
    v, carpeta, tam, mt = x
    cand = indice.get((v, carpeta, mt)) or []
    exactas = [m for t, m in cand if t == tam]
    if exactas:
        cand = exactas
    elif repetidas.get((carpeta, mt), 0) > 1:
        return None
    else:
        cand = [m for t, m in cand if abs(t - tam) <= ALIAS_BYTES]
    if cand and all(m == cand[0] for m in cand):
        return cand[0]
    return None


def _nombres_de_antes():
    """{ruta nueva (normcase): ruta vieja (normcase)} de los renombrados del programa (datos/analisis/nombres.json)."""
    try:
        with open(os.path.join(rutas.ANALISIS, "nombres.json"), encoding="utf-8") as f:
            hist = json.load(f)
    except Exception:
        return {}
    atras = {}
    for e in hist if isinstance(hist, list) else ():
        for par in (e or {}).get("cambios") or ():
            try:
                atras[os.path.normcase(os.path.abspath(par[1]))] = os.path.normcase(os.path.abspath(par[0]))
            except (TypeError, IndexError):
                pass
    return atras


def _por_su_historia(k, por_nombre, atras, otros=()):
    """(17-dic, mejora 2354) La medida del MISMO archivo por sus NOMBRES, en cualquier carpeta: el de hoy, los que tuvo
    antes de que el programa lo renombrara (nombres.json) y el de la cámara (nombre_original del análisis), con la
    misma fecha y el tamaño a menos de ALIAS_BYTES (los metadatos visibles). Como la caché del análisis («nombre|tamaño»,
    sin carpeta): aguanta que la persona mueva o renombre la carpeta del evento. VISTO en la XV del 13-dic: sus videos,
    copiados del celular en el mismo par de segundos, comparten fecha (_de_antes no sabía cuál era cuál) y la carpeta
    pasó de «D:\\13 XV\\VIDEO\\drive-download…\\Videos» a «D:\\13 DIC\\Videos»: al volver a ese evento se midió otra
    vez el ruido de los 36. Medido con lo guardado: sin esto 4 de 34 reconocidos; con esto, ver mapa id=tiempos."""
    x = _partes(k)
    if not x:
        return None
    v, _carpeta, tam, mt = x
    ruta = os.path.normcase(os.path.abspath(k.split("|", 1)[1].rsplit("|", 2)[0]))
    nombres, vistas = [os.path.basename(ruta)], set()
    for _ in range(40):                              # hacia atrás, los nombres que tuvo
        if ruta in vistas:
            break
        vistas.add(ruta)
        ruta = atras.get(ruta)
        if not ruta:
            break
        nombres.append(os.path.basename(ruta))
    nombres += [os.path.normcase(str(o)) for o in otros if o]
    cand = []
    for n in dict.fromkeys(nombres):
        cand += [m for t, m in por_nombre.get((v, n, mt)) or () if abs(t - tam) <= ALIAS_BYTES]
    if cand and all(m == cand[0] for m in cand):
        return cand[0]
    return None


def _faltan(videos):
    """(15-dic) Lo ya medido también se reconoce RENOMBRADO y con los metadatos escritos: la clave lleva ruta, tamaño y
    fecha; al armar, los videos se renombran en su carpeta (motor.migrar_claves pasa las claves «nombre|tamaño», no
    estas) y los metadatos visibles cambian el tamaño en unos bytes (la fecha la conservan). VISTO en la boda del 5-dic
    (datos del instalado): 89 de sus 97 videos 4K medidos DOS veces, con el nombre de la cámara y con el nuevo, y las
    89 medidas idénticas (~4,5 s de ffmpeg por video). Ahora se reusa la medida y queda guardada con la clave nueva."""
    cache = leer_cache()
    res, faltan, nuevos, indice, repetidas = {}, [], {}, None, None
    por_nombre, atras = None, {}
    for video in videos:
        ruta, dur, otros = video[0], video[1], tuple(video[2:])  # (ruta, dur[, nombre de la cámara])
        k = _clave(ruta)
        if k is None:
            continue
        if isinstance(cache.get(k), dict):
            res[os.path.normcase(ruta)] = cache[k]
            continue
        if indice is None:
            indice, repetidas = {}, {}
            for kc, m in (cache.items() if _con_alias() else ()):
                x = _partes(kc) if isinstance(m, dict) else None
                if x:
                    indice.setdefault((x[0], x[1], x[3]), []).append((x[2], m))
            for carpeta in {os.path.dirname(os.path.abspath(v2[0])) for v2 in videos}:
                try:                                 # TODA la carpeta, no solo lo que se pide ahora
                    for e in os.scandir(carpeta):
                        if e.is_file():
                            x = (os.path.normcase(carpeta), int(e.stat().st_mtime))
                            repetidas[x] = repetidas.get(x, 0) + 1
                except OSError:
                    pass
        m = _de_antes(k, indice, repetidas)
        if m is None and _por_historia():
            if por_nombre is None:
                por_nombre, atras = {}, _nombres_de_antes()
                for kc, mc in cache.items():
                    x = _partes(kc) if isinstance(mc, dict) else None
                    if x:
                        nc = os.path.basename(kc.split("|", 1)[1].rsplit("|", 2)[0])
                        por_nombre.setdefault((x[0], nc, x[3]), []).append((x[2], mc))
            m = _por_su_historia(k, por_nombre, atras, otros)
        if m is not None:
            res[os.path.normcase(ruta)] = nuevos[k] = m
        elif all(k != x[2] for x in faltan):
            faltan.append((ruta, dur, k))
    if nuevos:
        with _candado:
            try:
                c = leer_cache()
                c.update(nuevos)
                _guardar(c)
            except Exception:
                pass
    return res, faltan


def _a_la_vez(minimo, tope, parte):
    """(4-dic) segun el procesador (rendimiento.a_la_vez); el i5-12400 queda en los de antes (2 y 4)."""
    try:
        import rendimiento
        return rendimiento.a_la_vez(minimo, tope, parte)
    except Exception:
        return minimo


def adelantar(videos, hilos=None):
    """(1.8.1, MEDIDO en DaVinci: en el armado del XV, 1 + 15 min, «Midiendo el ruido» paraba 160 de 404 s) Mide en
    segundo plano, desde que empieza el armado, el ruido de los videos que se pueden usar: mientras DaVinci abre, ordena
    el media pool y escucha las voces, ya queda medido. medir_varios no repite lo que se esta midiendo: lo espera.
    Devuelve cuantos videos quedaron midiendose."""
    _, faltan = _faltan(videos)
    if not faltan:
        return 0
    hilos = hilos or _a_la_vez(2, 4, 1 / 3.0)          # i7-14700F: 4 (va de fondo: lo pesado del armado sigue)

    def correr():
        try:
            with ThreadPoolExecutor(max_workers=max(1, int(hilos))) as ex:
                list(ex.map(_uno, faltan))
        except Exception:
            pass
    threading.Thread(target=correr, name="ruido_adelantado", daemon=True).start()
    return len(faltan)


def medir_varios(videos, log=None, hilos=None):
    """videos: [(ruta, duracion)]. Devuelve {ruta normalizada: medida}; mide solo los que no estan en el cache (los que
    ya se estan midiendo en segundo plano, los espera)."""
    res, faltan = _faltan(videos)
    if faltan:
        hilos = hilos or _a_la_vez(4, 8, 0.5)          # (4-dic, MEDIDO 12 videos: 4 a la vez 4,5 s, 8 3,5 s)
        if log:
            log("Midiendo el ruido de %d videos..." % len(faltan))
        with ThreadPoolExecutor(max_workers=max(1, int(hilos))) as ex:
            for (ruta, _, k), m in zip(faltan, ex.map(_uno, faltan)):
                if isinstance(m, dict):
                    res[os.path.normcase(ruta)] = m
    return res


def de_ruta(ruta, dur=None):
    """Medida de un solo video (del cache, o midiendolo ahora)."""
    return medir_varios([(ruta, dur)]).get(os.path.normcase(ruta))

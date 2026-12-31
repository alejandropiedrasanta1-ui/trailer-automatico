# -*- coding: utf-8 -*-
"""
orientacion.py - (1.8.7) Cuanto hay que girar una toma para que se vea DERECHA, mirando lo que se ve, no lo que dice el
archivo.

La persona (22-nov): «verifica que no haya tomas al revés, ya vi algunas, que la IA reconozca eso».
MEDIDO en NUESTRA BODA: el celular marca mal la rotacion cuando arranca a grabar casi plano. Con la rotacion del archivo
aplicada (como la muestra DaVinci):
  - HORIZONTAL 024/045/056/060/088 (marcan -180) salen DE CABEZA (el archivo crudo esta derecho);
  - VERTICAL 018/019/024/025 (marcan +90) salen DE LADO (son tomas horizontales derechas); la IA del analisis las vio
    «de cabeza» y las descarto: tomas buenas de la ceremonia perdidas.
Antes se giraba 180 todo lo que marcaba -180 (bien aqui, pero un archivo bien marcado habria quedado de cabeza).

medir(ruta, dur) mira 5 cuadros tal como se ven (ffmpeg aplica la rotacion del archivo, igual que DaVinci) y busca
caras (YuNet, la IA local de caras.py) en las 4 rotaciones: gana la que muestra caras derechas de verdad. Sin caras
(aereas, detalles), la IA de vista (Qwen3-VL) dice si se ve derecha, de cabeza o de lado.
Devuelve {"girar": 0 | 90 | 180 | 270 | None, "como": "caras" | "ia", "fuerza": [4 numeros]}: los grados que hay que
girar la imagen EN SENTIDO ANTIHORARIO (numpy.rot90) para verla derecha. None = no se sabe (se deja como esta).
(23-dic, mejora 2776) Y ANTES de mirarla: las que el archivo marca giradas (apuntar) se comprueban por las caras y TODAS las
IAs las ven ya derechas (filtro: vision_ia, ia_tomas, caras, acciones y el juez del plan).
Queda en datos/analisis/orientacion.json (clave archivo|tamaño).
"""
import io
import json
import os
import subprocess
import threading
import time

import rutas

CACHE = os.path.join(rutas.ANALISIS, "orientacion.json")
VERSION = 2
CUADROS = 5
LADO = 640
CARA_MIN = 0.7                   # puntaje de YuNet para contar una cara
VENTAJA = 2.5                    # la rotacion ganadora tiene que tener esto mas caras que la que sigue
FUERZA_CUADRO = 3.0              # minimo de evidencia en un cuadro (suma de alto x puntaje de sus caras, en %)
GIRO_VOTOS = 3                   # cuadros (de CUADROS) que tienen que ver la toma girada para girarla
_candado = threading.Lock()
_cache = {}

FORMATO = {"type": "object", "properties": {"orientation": {"type": "string",
                                                             "enum": ["upright", "upside_down", "rotated_left",
                                                                      "rotated_right"]}},
           "required": ["orientation"]}
PROMPT = ('This is a frame from a wedding or quinceañera video. Is the image shown upright, upside down, or rotated '
          'sideways? "rotated_left" means the top of the scene points to the left edge; "rotated_right" means it '
          'points to the right edge. Look at people, the floor, the ceiling, lamps and text. Answer JSON: '
          '{"orientation": "upright" | "upside_down" | "rotated_left" | "rotated_right"}')
# grados antihorarios que hay que girar la imagen para verla derecha
GIRO_IA = {"upright": 0, "upside_down": 180, "rotated_left": 270, "rotated_right": 90}


def _leer():
    if not _cache:
        try:
            with open(CACHE, encoding="utf-8") as f:
                d = json.load(f)
            if d.get("v") == VERSION:
                _cache.update(d.get("datos") or {})
        except (OSError, ValueError, TypeError, AttributeError):     # (23-dic) un archivo roto con otra forma: se mira otra vez
            pass
        _cache.setdefault("_", 1)
    return _cache


def _guardar():
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        tmp = CACHE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"v": VERSION, "datos": _cache}, f, ensure_ascii=False)
        os.replace(tmp, CACHE)
    except OSError:
        pass


def _clave(ruta):
    try:
        return "%s|%d" % (os.path.basename(ruta), os.path.getsize(ruta))
    except OSError:
        return None


def _jpeg(ruta, t, lado=None, crudo=False):
    """El cuadro del segundo t COMO SE VE (ffmpeg aplica la rotacion del archivo, como DaVinci), en JPEG; o None. Si ya se
    sabe que la toma viene de cabeza o de lado, DERECHO, como sale en el video (2776); crudo: sin enderezar.
    lado: el lado largo en pixeles (LADO si no se dice)."""
    lado = int(lado or LADO)
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.2f" % max(0.0, t), "-i", ruta,
                            "-frames:v", "1", "-vf", "scale=%d:%d:force_original_aspect_ratio=decrease" % (lado, lado)
                            + ("" if crudo else filtro(ruta)),
                            "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "3", "-"],
                           capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
        return r.stdout or None
    except Exception:
        return None


def _imagen(jpeg):
    """JPEG -> RGB numpy (o None)."""
    if not jpeg:
        return None
    try:
        import numpy as np
        from PIL import Image
        return np.asarray(Image.open(io.BytesIO(jpeg)).convert("RGB"))
    except Exception:
        return None


def _cuadro(ruta, t, lado=None):
    """El cuadro del segundo t COMO SE VE, en RGB numpy (lado: ver _jpeg)."""
    return _imagen(_jpeg(ruta, t, lado))


def _tiempos(dur):
    dur = float(dur or 0.0)
    return [dur * (i + 0.5) / CUADROS for i in range(CUADROS)] if dur > 1.0 else [0.0]


def _jpegs(ruta, dur, ts=None):
    """(8-dic, MEDIDO en BODA-19: 42 tomas giradas, 202 cuadros de uno en uno = 78 s de los 143 s de «guardado y
    ordenado»; los 5 a la vez, 0,38 -> 0,13 s por cuadro) los CUADROS cuadros de la toma, cada uno su ffmpeg, a la vez."""
    ts = _tiempos(dur) if ts is None else ts
    if len(ts) == 1:
        return [_jpeg(ruta, ts[0], crudo=True)]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(min(CUADROS, len(ts))) as ex:
        return list(ex.map(lambda t: _jpeg(ruta, t, crudo=True), ts))


# ---------------------------------------------------------------------- que las IAs vean la toma DERECHA (mejora 2776)
# (23-dic, VISTO en la boda 62: 10 tomas grabadas con el celular de cabeza o acostado —8 minutos: el cortejo, los novios de
# cerca, los novios bailando—. En el video salen derechas, pero la IA grande las miraba de cabeza: «vestidos y trajes
# colgados», «mala de principio a fin». Y el juez del plan, igual) lo que se sabe del giro va ANTES de mirarlas
GIRO_FF = {90: ",transpose=2", 180: ",hflip,vflip", 270: ",transpose=1"}     # grados antihorarios -> filtro de ffmpeg
_rotadas = {}                    # ruta -> duración: las que el archivo marca giradas (apuntar)
_derechas = {}                   # ruta -> los grados con que se mira
_mirando = {}                    # ruta -> candado: un solo hilo decide cada toma


def apuntar(ruta, rotacion, dur, girar=None):
    """El archivo marca esta toma girada (solo esas se comprueban). girar: ya se sabe cuánto (al armar): se usa ese."""
    try:
        if int(float(rotacion or 0)) % 360:
            _rotadas[ruta] = float(dur or 0.0)
            if girar is not None:
                _derechas[ruta] = int(girar)
    except (TypeError, ValueError):
        pass


def _ia_puesta():
    """La IA grande ya está encendida en este proceso: se le puede preguntar (para esto no se enciende)."""
    try:
        import vision_ia
        return bool(vision_ia._estado["modelo"]) and vision_ia.grande()
    except Exception:
        return False


def para_mirar(ruta):
    """Los grados antihorarios que hay que girar los cuadros de esa toma para verla derecha: 0 si está bien o no se sabe. La
    primera vez busca caras en los 4 giros (~1 s de procesador); solo gira si todas dicen lo mismo o, con pocas o ninguna, si
    la IA grande, ya encendida, ve lo mismo en 2 cuadros (medir)."""
    if ruta not in _rotadas or not _mejora(2776):
        return 0
    with _candado:
        uno = _mirando.setdefault(ruta, threading.Lock())
    with uno:
        if ruta not in _derechas:
            try:
                g = medir(ruta, _rotadas[ruta], usar_ia=_ia_puesta(), de_fondo=True).get("girar")
            except Exception:
                g = 0
            _derechas[ruta] = int(g or 0)
        return _derechas[ruta]


def filtro(ruta):
    """Lo que se añade al «-vf» de ffmpeg para sacar los cuadros de esa toma ya derechos («» si no hay que girarla)."""
    return GIRO_FF.get(para_mirar(ruta), "")


_previo = {}                     # clave -> [jpeg] sacados de antemano (adelantar); un Event mientras se sacan
PREVIO_ESPERA_S = 120.0
_decidiendo = {}                 # (mejora 2594) clave -> Event: el hilo de adelantar() decide su giro
_basta = threading.Event()       # (mejora 2594) la IA grande se va de la tarjeta: ese hilo ya no le pregunta nada


def adelantar(tomas, decidir=False):
    """(8-dic) Saca en segundo plano, desde el análisis, los cuadros de las tomas que el archivo marca giradas
    (tomas: [(ruta, dur)]): el procesador está libre mientras la IA mira en la tarjeta, y al clasificar medir() ya los
    tiene (o espera los que se están sacando). Como el ruido (ruido_tomas.adelantar). Devuelve cuántas tomas.
    (22-dic, mejora 2594) decidir: el mismo hilo decide además el giro (medir): sin caras claras se le pregunta a la IA
    grande, que AHORA está encendida. Al final, con todo lo demás hecho, esa pregunta costaba (una toma girada y sin caras,
    dos análisis reales) 1 s si la IA seguía puesta y 56 s si había que encenderla otra vez."""
    faltan = []
    _basta.clear()
    with _candado:
        c = _leer()
        for ruta, dur in tomas:
            k = _clave(ruta)
            if k and k not in c and k not in _previo:
                _previo[k] = threading.Event()
                if decidir:
                    _decidiendo[k] = threading.Event()
                faltan.append((k, ruta, dur))
    if not faltan:
        return 0

    def correr():
        for k, ruta, dur in faltan:           # una toma a la vez (sus 5 cuadros juntos): va de fondo
            try:
                j = _jpegs(ruta, dur)
            except Exception:
                j = None
            with _candado:
                ev = _previo.get(k)
                if isinstance(ev, threading.Event):
                    if j:
                        _previo[k] = j
                    else:
                        _previo.pop(k, None)
            if isinstance(ev, threading.Event):
                ev.set()
        for k, ruta, dur in faltan if decidir else ():
            try:
                rutas.revisar_parada()
                if not _basta.is_set():
                    medir(ruta, dur, de_fondo=True)
            except BaseException:                 # («Cancelar» también) lo que falte lo decide medir() al clasificar
                pass
            finally:
                _decidiendo.pop(k).set()
    threading.Thread(target=correr, name="orientacion_adelantada", daemon=True).start()
    return len(faltan)


def terminar(espera=PREVIO_ESPERA_S):
    """(mejora 2594) Antes de sacar la IA grande de la tarjeta: espera a que el hilo de adelantar() acabe de decidir los giros
    y, si en `espera` segundos no acabó, le dice que lo deje (preguntar la encendería otra vez, encima de Florence-2 y
    X-CLIP). Lo que falte lo decide medir() al clasificar, como siempre. Devuelve los segundos esperados."""
    t0 = time.time()
    while _decidiendo and time.time() - t0 < espera:
        rutas.revisar_parada()
        time.sleep(0.2)
    _basta.set()
    return time.time() - t0


def ya_decidido(ruta):
    """(mejora 2594) Lo que ya se decidió de esa toma (como medir()), o None si aún no: no mide ni pregunta nada."""
    k = _clave(ruta)
    with _candado:
        return _leer().get(k) if k else None


def _imagenes(k, ruta, dur):
    """Los cuadros de la toma en RGB: los que sacó adelantar() (esperándolos si se están sacando) o sacados ahora."""
    with _candado:
        pre = _previo.get(k)
    if isinstance(pre, threading.Event):
        pre.wait(PREVIO_ESPERA_S)
    with _candado:
        pre = _previo.pop(k, None)
    jpegs = pre if isinstance(pre, list) else _jpegs(ruta, dur)
    return [x for x in map(_imagen, jpegs) if x is not None]


def _derechas_en(img):
    """(evidencia, cuántas): las caras seguras que se ven DERECHAS; la evidencia es la suma de alto (% del cuadro) x puntaje."""
    import caras
    h = float(img.shape[0])
    vistas = [100.0 * float(b[3]) / h * float(b[5]) for b in caras.detectar(img) or [] if b[5] >= CARA_MIN]
    return float(sum(vistas)), len(vistas)


def _fuerza(img):
    """Evidencia de caras DERECHAS en la imagen (_derechas_en)."""
    return _derechas_en(img)[0]


def _en_los_giros(img, todos=False):
    """La evidencia en los 4 giros (0, 90, 180, 270 antihorarios). Con DOS o más caras derechas y muy claras no se mira de lado, pero
    boca abajo SIEMPRE. todos: los cuatro, sin atajo.
    (31-dic, VISTO en la boda 82: la toma 015, entera de cabeza, pasó al video de 1 min) antes bastaba UNA cara «derecha» para no mirar
    más, y en una imagen de cabeza el detector ve alguna falsa (la del padre, de perfil, 17,7 % del alto) al lado de cinco de verdad.
    MEDIDO en 656 cuadros derechos girados a propósito: de cabeza y dados por derechos, 40 -> 1; de lado, 15 -> 2; ni una falsa alarma más."""
    import numpy as np
    f0, n = _derechas_en(np.ascontiguousarray(img))
    clara = not todos and n >= 2 and f0 >= FUERZA_CUADRO * VENTAJA * 2
    return [f0] + [0.0 if clara and q != 2 else _fuerza(np.ascontiguousarray(np.rot90(img, q))) for q in (1, 2, 3)]


def _por_ia(img):
    """La IA de vista: grados antihorarios para verla derecha, o None."""
    try:
        import base64
        import vision_ia
        from PIL import Image
        modelo = vision_ia.modelo()
        if not modelo:
            return None
        buf = io.BytesIO()
        Image.fromarray(img).save(buf, "JPEG", quality=85)
        cuerpo = {"model": modelo, "stream": False, "format": FORMATO, "keep_alive": "10m",
                  "options": {"temperature": 0, "num_predict": 30, "num_ctx": 4096},
                  "messages": [{"role": "user", "content": PROMPT,
                                "images": [base64.b64encode(buf.getvalue()).decode("ascii")]}]}
        d = json.loads(vision_ia._pedir("/api/chat", cuerpo, timeout=120.0)["message"]["content"])
        return GIRO_IA.get(str(d.get("orientation") or ""))
    except Exception:
        return None


REVISAR_CUADROS_MAX = 420        # cuadros que se miran de un video terminado, como mucho (el de 30 min: uno cada 4,3 s)
REVISAR_FUERTE = 3.0             # veces FUERZA_CUADRO para que UN solo cuadro girado ya cuente (videos largos)
REVISAR_HILOS = 3                # (mejora 2102) cuadros que se miran a la vez (2 en el liviano)


_mejora = rutas.mejora


def _voto(img):
    """(giro | None, fuerza del ganador) de un cuadro del video terminado."""
    # (1.9.34) con caras DERECHAS muy claras no se miran todos los giros: eran 3/4 del tiempo de esta revision
    f = _en_los_giros(img)
    orden = sorted(range(4), key=lambda q: -f[q])
    if f[orden[0]] >= FUERZA_CUADRO and f[orden[0]] >= VENTAJA * max(f[orden[1]], 0.5):
        return (orden[0] * 90, f[orden[0]])
    return (None, 0.0)


def _leer_en_vivo(orden, tam, al_cuadro, limite_s=1800):
    """(mejora 2102) ffmpeg con los cuadros crudos por la tubería: cada cuadro completo va a al_cuadro(bytes) en cuanto
    llega (las caras se miran mientras ffmpeg sigue leyendo). Devuelve (código de salida, cuadros)."""
    p = subprocess.Popen(orden, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=rutas.SIN_VENTANA)
    reloj = threading.Timer(limite_s, p.kill)        # como el timeout de antes: colgado, se corta
    reloj.daemon = True
    reloj.start()
    n = 0
    try:
        while True:
            b = p.stdout.read(tam)
            if len(b) < tam:
                break
            al_cuadro(b)
            n += 1
    finally:
        try:
            p.stdout.close()
        except Exception:
            pass
        rc = p.wait()
        reloj.cancel()
    return rc, n


def revisar_video(ruta, log=None, lado=None):
    """(26-nov, ERROR GRAVE visto por la persona: «hay tomas verticales que se ponen al revés, boca abajo... que nunca
    pase») En su plantilla «DESCARGA 2» una toma (VIDEO VERTICAL 023, derecha en el archivo y con la orientacion medida
    en 0) salio GIRADA 180 en el video, y la revision final no miro ni un cuadro («0 cuadros de 9 videos»: se fia de
    lo analizado). Aqui se mira el VIDEO YA HECHO, que es lo que ve el cliente: un cuadro por segundo (o hasta
    REVISAR_CUADROS_MAX), las caras en los 4 giros con la IA propia (YuNet, sin tarjeta), y se devuelven los tramos
    [(desde_s, hasta_s, giro)] donde las caras se ven giradas (180 = boca abajo; 90 / 270 = de lado). Un tramo vale
    con 2 cuadros seguidos que digan lo mismo, o con uno solo si la evidencia es fuerte. [] si todo esta derecho."""
    import numpy as np
    try:
        j = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height,pix_fmt:format=duration", "-of", "json", ruta],
            capture_output=True, text=True, errors="replace", timeout=60, creationflags=rutas.SIN_VENTANA).stdout)
        w0, h0 = int(j["streams"][0]["width"]), int(j["streams"][0]["height"])
        dur = float(j["format"]["duration"])
        fmt = j["streams"][0].get("pix_fmt") or ""
    except Exception:
        return []
    if dur <= 0 or not w0 or not h0:
        return []
    paso = max(1.0, dur / float(REVISAR_CUADROS_MAX))
    k = 480.0 / max(w0, h0)
    w, h = max(2, int(w0 * k) // 2 * 2), max(2, int(h0 * k) // 2 * 2)
    # (1.9.34, la persona: «sigue puliendo los tiempos»; MEDIDO en el 15 min del XV 21-nov, 1080p H.265: decodificar
    # TODO para quedarse con 1 cuadro por segundo tardaba 111 s; con la tarjeta (-hwaccel auto: CUDA, D3D11 o
    # VideoToolbox) y solo los cuadros clave (DaVinci pone uno por segundo), 2,8 s y los mismos 420 cuadros). Si no se
    # puede, como antes.
    r = None
    vf = "fps=1/%.4f,scale=%d:%d" % (paso, w, h)
    # solo los cuadros clave cuando se mira uno cada 2 s o mas (los largos): con uno por segundo perdian cuadros
    # (PROBADO con un tramo girado a proposito de 10 s: con claves no salia, decodificando todo si)
    claves = [(["-hwaccel", "auto", "-skip_frame", "nokey"], vf), (["-skip_frame", "nokey"], vf)] if paso >= 2.0 else []
    lecturas = claves + [(["-hwaccel", "auto"], vf), ([], vf)]
    # (15-dic, mejora 2101) con -hwaccel auto la tarjeta decodifica pero CADA cuadro (24 por segundo, 6 MB en 10 bits)
    # baja a la memoria para que fps se quede con uno cada 1-4 s. Con los cuadros en la tarjeta, fps elige ANTES de
    # bajarlos y solo bajan los que se miran: los mismos píxeles (HEVC decodifica igual en todos lados y la escala es
    # la misma, en el procesador). MEDIDO en un video de prueba de 13 min (HEVC Main 10, 25 Mbps): 61-67 s -> 31-38 s con
    # la PC ocupada, el mismo md5 de los 420 cuadros. Sin NVIDIA falla al momento y sigue como antes.
    sw = {"yuv420p10le": "p010le", "yuv420p": "nv12", "yuvj420p": "nv12"}.get(fmt)
    if sw and _mejora(2101) and os.name == "nt":
        vf_gpu = "fps=1/%.4f,hwdownload,format=%s,scale=%d:%d" % (paso, sw, w, h)
        cuda = ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"]
        lecturas.insert(len(claves), (cuda, vf_gpu))
        if claves:
            lecturas.insert(0, (cuda + ["-skip_frame", "nokey"], vf_gpu))
    minimo = max(1, int(0.8 * min(dur / paso, REVISAR_CUADROS_MAX)))
    if _mejora(2102):
        # (15-dic, mejora 2102) las caras de cada cuadro se miran en REVISAR_HILOS hilos y mientras ffmpeg sigue leyendo
        # (antes: todo el video leído y después cuadro por cuadro, en uno). MEDIDO con los 420 cuadros del video de
        # prueba: 27-28 s en un hilo, 10-12 s con 2-6, los mismos votos; y la lectura ya no se suma
        from concurrent.futures import ThreadPoolExecutor
        try:
            import rendimiento
            hilos = 2 if rendimiento.liviano() else REVISAR_HILOS
        except Exception:
            hilos = REVISAR_HILOS
        tam = w * h * 3
        votos = None
        with ThreadPoolExecutor(hilos, thread_name_prefix="revisar_giros") as ex:
            for k_, (acel, filtro) in enumerate(lecturas):
                futs = []
                try:
                    rc, n = _leer_en_vivo(["ffmpeg", "-hide_banner", "-loglevel", "error"] + acel + ["-i", ruta, "-vf",
                                          filtro, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], tam,
                                          lambda b: futs.append(ex.submit(_voto, np.frombuffer(b, np.uint8).reshape(h, w, 3))))
                except Exception:
                    for f_ in futs:
                        f_.cancel()
                    votos = None
                    continue
                votos = futs
                if (rc == 0 and n >= minimo) or k_ == len(lecturas) - 1:
                    break                            # la última forma vale con lo que dio (como antes)
                for f_ in futs:                      # se prueba la siguiente forma: lo de esta no se mira
                    f_.cancel()
            if not votos:
                return []
            votos = [f_.result() for f_ in votos]
        n = len(votos)
    else:
        for acel, filtro in lecturas:
            try:
                r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error"] + acel + ["-i", ruta, "-vf",
                                    filtro, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                   capture_output=True, timeout=1800, creationflags=rutas.SIN_VENTANA)
            except Exception:
                r = None
                continue
            if r.returncode == 0 and len(r.stdout) >= w * h * 3 * minimo:
                break
        if r is None:
            return []
        n = len(r.stdout) // (w * h * 3)
        if n < 1:
            return []
        cuadros = np.frombuffer(r.stdout[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)
        votos = [_voto(img) for img in cuadros]   # (giro | None, fuerza del ganador)
    tramos, i = [], 0
    while i < n:
        g = votos[i][0]
        if not g:
            i += 1
            continue
        j2 = i
        while j2 + 1 < n and votos[j2 + 1][0] == g:
            j2 += 1
        fuerte = max(v[1] for v in votos[i:j2 + 1]) >= REVISAR_FUERTE * FUERZA_CUADRO
        vale = j2 > i
        if not vale and fuerte:
            # (probado con los 9 videos de la persona) un solo cuadro «girado» puede ser una cara falsa en un destello o
            # un fundido: se confirma con otros dos cuadros a 0,4 s; tienen que decir lo mismo los dos
            otros = 0
            for dt in (-0.4, 0.4):
                img2 = _cuadro(ruta, max(0.0, i * paso + dt))
                if img2 is None:
                    continue
                f2 = [_fuerza(np.ascontiguousarray(np.rot90(img2, q))) for q in range(4)]
                o2 = sorted(range(4), key=lambda q: -f2[q])
                if f2[o2[0]] >= FUERZA_CUADRO and f2[o2[0]] >= VENTAJA * max(f2[o2[1]], 0.5) and o2[0] * 90 == g:
                    otros += 1
            # boca abajo: una toma de 1 s entre fundidos solo deja un cuadro limpio más (DESCARGA 1, 0:45, real);
            # de lado: caras chicas y suaves bajo un texto dieron un «90» falso (VERTICAL 1 MIN, 0:16): piden los dos
            vale = otros >= (1 if g == 180 else 2)
        if vale:
            tramos.append((round(i * paso, 1), round((j2 + 1) * paso, 1), g))
        i = j2 + 1
    if lado is not None:
        lado += tramos                               # (30-dic) también lo de boca abajo: se avisa cuando se sepa que lo está
    else:
        avisar(ruta, tramos, log)
    return tramos


def avisar(ruta, tramos, log):
    if tramos and log:
        log("AVISO: TOMA AL REVÉS en %s: %s. Quedan marcadas en la línea para girarlas." % (
            os.path.basename(ruta), "; ".join("%s del %d:%02d al %d:%02d" % (
                "boca abajo" if g == 180 else "de lado", int(a // 60), int(a % 60), int(b // 60), int(b % 60))
                for a, b, g in tramos[:6])))


GIRO_UNANIME = 4                 # cuadros con caras, TODOS girados igual: vale sin que la IA lo confirme


def _ia_chica():
    try:
        import vision_ia
        return vision_ia.gemma_chica()
    except Exception:
        return False


def _unanime(res):
    """(26-nov, VISTO en la boda del 14-nov) Tomas del celular grabadas de lado (VERTICAL 018, 019 y 024: 4 y 5 cuadros
    de 5 con las caras a 270, ninguno derecho) quedaban sin giro porque la IA de vista no lo confirmo; con Qwen3-VL las
    sacaba despues la revision cuadro a cuadro («de cabeza»), pero Gemma 4 no ve lo de lado (44 cuadros de una toma:
    «estorbo») y habrian entrado. Si GIRO_UNANIME cuadros o mas votan el MISMO giro y ninguno vota otra cosa, las caras
    bastan. (Los falsos de antes —ramo, zapatos, maquillaje— tenian 1 o 2 votos.) True si cambio la medida."""
    votos = res.get("votos") or []
    if res.get("girar") is None and len(votos) >= GIRO_UNANIME and votos[0] and len(set(votos)) == 1:
        res.update(girar=votos[0], como="caras (todas)")
        return True
    return False


GIRO_MAS = 15                    # (mejora 2776) cuadros que se miran si en los CUADROS primeros 1-3 caras la ven girada
GIRO_POCOS = 2                   # con estos votos (todos iguales) en GIRO_MAS cuadros, y la IA viendo lo mismo, se gira


def _en_duda(votos):
    """Alguna cara la ve girada y ninguna dice otra cosa, pero no bastan (GIRO_UNANIME)."""
    return bool(votos) and bool(votos[0]) and len(set(votos)) == 1 and len(votos) < GIRO_UNANIME


def _votar(imgs):
    """(votos, fuerza, imágenes que votaron): cada cuadro con caras claras vota el giro en que se ven derechas."""
    fuerza, votos, con = [0.0] * 4, [], []
    pronto = _mejora(2776)
    for img in imgs:
        if pronto and votos == [0, 0]:                # (2776) dos cuadros derechos y ninguno girado: no hace falta mirar más
            break
        f = _en_los_giros(img, todos=True)            # (q x 90 grados antihorarios; son pocas tomas: sin atajos)
        fuerza = [a + b for a, b in zip(fuerza, f)]
        orden = sorted(range(4), key=lambda q: -f[q])
        if f[orden[0]] >= FUERZA_CUADRO and f[orden[0]] >= VENTAJA * max(f[orden[1]], 0.5):
            votos.append(orden[0] * 90)
            con.append(img)
    return votos, fuerza, con


def _ia_hasta_dos(imgs, de_fondo=False):
    """La IA de vista en los 3 primeros cuadros, parando en cuanto 2 dicen lo mismo: con 2 iguales el tercero ya no
    cambia nada (ni lo que gana ni si llega a 2). (8-dic, BODA-19: 22 de 42 tomas sin caras = 66 preguntas, casi todas
    «derecha, derecha, derecha»: un tercio menos)"""
    ia = []
    for img in imgs[:3]:
        if de_fondo and _basta.is_set():
            return []                             # (mejora 2594) a medias no vale: se decide al clasificar
        g = _por_ia(img)
        if g is not None:
            ia.append(g)
            if ia.count(g) >= 2:
                break
    return ia


def _a_medias(ia, imgs):
    """(mejora 2594) La IA dejó alguna pregunta sin contestar y no hay dos respuestas iguales: aún no se sabe."""
    return len(ia) < min(3, len(imgs)) and not any(ia.count(g) >= 2 for g in ia)


def _por_el_atajo(c, de_cabeza):
    """(31-dic) Lo medido antes de mirar siempre los cuatro giros (_en_los_giros) que pudo salir mal: dada por derecha aunque alguna cara
    dijo otra cosa, o la que el archivo marca de cabeza. Se mira una vez más, ~1 s de procesador (son una o dos por evento)."""
    return c.get("como") == "caras" and c.get("girar") == 0 and "todos" not in c and (de_cabeza or any(c.get("votos") or ()))


def medir(ruta, dur, usar_ia=True, de_fondo=False, de_cabeza=False):
    """{"girar", "como", "fuerza"} de la toma (ver arriba). Lo medido queda guardado. de_fondo (mejora 2594): la llama el
    hilo de adelantar(); si la IA no contesta no se guarda nada y se vuelve a decidir al clasificar. Sin usar_ia (2776), por
    las caras solas: tienen que decirlo todas. de_cabeza: el archivo la marca a 180 (_por_el_atajo)."""
    k = _clave(ruta)
    ev = None if de_fondo else _decidiendo.get(k)
    if ev is not None:
        ev.wait(PREVIO_ESPERA_S)                  # la está decidiendo el hilo de fondo
    otra_vez = None                               # lo que ya se había decidido, si se mira otra vez (_por_el_atajo)
    with _candado:
        c = _leer()
        if k and k in c:
            if _unanime(c[k]):                        # medida de antes que la IA no confirmo: las caras bastan
                _guardar()
            # (23-dic, mejora 2776) la que quedó en duda con 1-3 caras (la boda 62: los novios bailando, de cabeza) se mira
            # una vez en más cuadros: ~1 s, sin encender ninguna IA
            if not _por_el_atajo(c[k], de_cabeza) and (
                    c[k].get("girar") is not None or not _en_duda(c[k].get("votos")) or "mas" in c[k] or not _mejora(2776)):
                return c[k]
            usar_ia = False
            if _por_el_atajo(c[k], de_cabeza):
                otra_vez = dict(c[k], todos=1)
    imgs = _imagenes(k, ruta, dur)
    if otra_vez and not imgs:
        return otra_vez                           # (el disco no está: no se guarda, se mira la próxima vez)
    res = {"girar": None, "como": "", "fuerza": [0.0] * 4, "votos": [], "todos": 1}
    muda = False                                  # se le preguntó a la IA y no contestó lo bastante
    if imgs:
        # (MEDIDO) sumando las caras de los 5 cuadros, YuNet veia «caras» en flores y adornos girados (ramo y zapatos
        # del 009, maquillaje del 001 / 002: derechos): ahora cada cuadro vota y un giro necesita 3 votos de 5 y que la
        # IA de vista lo confirme; «derecha» (0) basta con la mayoria de los que tienen caras
        votos, fuerza, con = _votar(imgs)
        if _en_duda(votos) and dur and float(dur) > 1.0 and _mejora(2776):
            # (23-dic, mejora 2776; MEDIDO en las 36 que el archivo marca giradas en la boda 62: las derechas nunca juntan 2
            # caras giradas sin otra que lo desmienta; las giradas de verdad, 5 y 6) otros 10 cuadros, entre esos 5
            otros = [float(dur) * (i + 0.5) / GIRO_MAS for i in range(GIRO_MAS) if i % 3 != 1]
            v2, f2, c2 = _votar([x for x in map(_imagen, _jpegs(ruta, dur, otros)) if x is not None])
            votos, fuerza, con = votos + v2, [a + b for a, b in zip(fuerza, f2)], con + c2
            res["mas"] = GIRO_MAS
        res["fuerza"] = [round(float(f), 1) for f in fuerza]          # (numpy no va a JSON)
        res["votos"] = votos
        gana = max(set(votos), key=votos.count) if votos else None
        if gana == 0 and votos.count(0) > len(votos) / 2.0:
            res.update(girar=0, como="caras")
        elif gana and votos.count(gana) >= GIRO_VOTOS and votos.count(gana) > len(votos) / 2.0:
            if not _unanime(res) and usar_ia:         # (26-nov) todas las caras igual: ni se le pregunta a la IA
                # la IA de vista tiene que ver lo mismo en los cuadros con caras
                miran = con if "mas" in res else imgs
                ia = _ia_hasta_dos(miran, de_fondo)
                muda = _a_medias(ia, miran)
                if ia.count(gana) >= 2:
                    res.update(girar=gana, como="caras+ia")
        elif usar_ia and "mas" in res and len(set(votos)) == 1 and len(votos) >= GIRO_POCOS and not _ia_chica():
            ia = _ia_hasta_dos(con, de_fondo)         # (2776) pocas caras, todas iguales: la IA grande mira esos cuadros
            muda = _a_medias(ia, con)
            if ia.count(gana) >= 2:
                res.update(girar=gana, como="caras+ia")
        elif usar_ia and not votos:
            # sin caras claras (aereas, detalles): la IA de vista en 3 cuadros; vale si al menos 2 coinciden
            ia = _ia_hasta_dos(imgs, de_fondo)
            muda = _a_medias(ia, imgs)
            gana = max(set(ia), key=ia.count) if ia else None
            # (6-dic, MEDIDO en la boda del 14-nov: Gemma 4 E2B, la chica, vio «de lado» una toma borrosa de 2 s que la
            # E4B ve derecha, y cuadro a cuadro nunca acierta lo girado) la chica sola NO gira una toma: un giro de
            # más es el error grave; lo girado de verdad lo dicen las caras (arriba) y la revisión del video hecho
            if gana and _ia_chica():
                gana = None
            if gana is not None and ia.count(gana) >= 2:
                res.update(girar=gana, como="ia")
    if otra_vez and res["girar"] is None:         # las caras no dicen nada nuevo: lo que ya estaba decidido
        res = otra_vez
    if de_fondo and (muda or not imgs or (not usar_ia and res["girar"] is None)):
        return res
    with _candado:
        if k:
            _leer()[k] = res
            _guardar()
    return res

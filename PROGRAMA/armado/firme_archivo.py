# -*- coding: utf-8 -*-
"""firme_archivo.py - (26-dic) El trozo de una toma ya corregido (firme.py), como archivo de video para la línea.

Lleva TODO lo de la toma para que en DaVinci sea ella misma: su tamaño y su giro (ya girada como dice el archivo, tambien la que marca
180: DaVinci lo aplica, y el armado cuenta con verla asi; 27-dic, VISTO: sin eso, una toma salio de cabeza), su ritmo exacto, su color
(los mismos valores: se mueve cada plano Y, U y V por su cuenta, sin pasar por RGB), sus etiquetas de color, su audio y su código de tiempo.
En 10 bits, con la tarjeta si se puede. Un cuadro de la toma = un cuadro del archivo: lo que la línea pide en el cuadro a de la
toma está en el a - `desde` del archivo.
"""
import os
import queue
import subprocess
import tempfile
import threading

import cv2
import numpy as np

import ffmpeg_vivo
import firme
import rutas

# de cada codificador, como se le pide sin perdida a la vista (el master sale de aqui): el primero que de verdad codifica en este equipo.
# (27-dic, MEDIDO en 4 camaras con VMAF de 4K contra casi sin perdida) con 19 da 99,6 a 100 y pesa 42 % menos que con 15: ~40 MB por plano
_MANERAS = {
    "hevc_nvenc": [["-preset", "p4", "-tune", "hq", "-rc", "vbr", "-cq", "19", "-b:v", "0", "-maxrate", "220M", "-bufsize", "440M"],
                   ["-rc", "vbr", "-cq", "19", "-b:v", "0"]],
    "hevc_videotoolbox": [["-q:v", "78", "-allow_sw", "1"], ["-b:v", "130M", "-allow_sw", "1"]],
    "hevc_qsv": [["-preset", "medium", "-global_quality", "18"], ["-b:v", "130M"]],
    "hevc_amf": [["-quality", "quality", "-rc", "cqp", "-qp_i", "18", "-qp_p", "19"], ["-b:v", "130M"]],
}
_COD = {"n": None, "a": None}
PROCESADOR = {"n": "libx265", "a": ["-preset", "veryfast", "-crf", "16", "-x265-params", "log-level=error:bframes=0"]}
ALAVEZ = 3                                         # cuadros que se corrigen a la vez en cada archivo
_GIRA = {90: cv2.ROTATE_90_COUNTERCLOCKWISE, 270: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180}      # como se ve al reproducirla
_COD_LLAVE = threading.Lock()


def girada(im, giro):
    return cv2.rotate(im, _GIRA[giro]) if giro in _GIRA else im


def codificador():
    """(nombre, argumentos) del primero que codifica de verdad 10 bits en este equipo; si ninguno, el procesador."""
    with _COD_LLAVE:
        if _COD["n"]:
            return _COD["n"], _COD["a"]
        import sys
        pide = os.environ.get("TRAILER_CODIFICADOR", "").strip()
        orden = [pide] if pide else ["hevc_videotoolbox"] if sys.platform == "darwin" else ["hevc_nvenc", "hevc_qsv", "hevc_amf"]
        for n in orden:
            for a in _MANERAS.get(n, ()):
                try:
                    r = ffmpeg_vivo.correr(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=1280x720:r=30", "-frames:v", "3",
                                            "-pix_fmt", "p010le", "-c:v", n, "-profile:v", "main10"] + a + ["-f", "null", "-"], 90)
                    if r.returncode == 0:
                        _COD.update(n=n, a=a)
                        return n, a
                except Exception:
                    continue
        _COD.update(PROCESADOR)
        return _COD["n"], _COD["a"]


def _tc_mas(tc, cuadros, fps):
    """El codigo de tiempo `cuadros` despues. A 29,97 y 59,94 se cuenta con saltos (drop frame), como lo lee DaVinci."""
    try:
        h, m, s, f = [int(x) for x in tc.replace(";", ":").split(":")]
    except (ValueError, AttributeError):
        return ""
    base = int(round(fps))
    salta = {30: 2, 60: 4}.get(base, 0) if abs(fps - base) > 0.01 else 0
    n = ((h * 60 + m) * 60 + s) * base + f
    if salta:
        tm = h * 60 + m
        n -= salta * (tm - tm // 10)
    n += cuadros
    if salta:
        d, r = divmod(n, base * 600 - salta * 9)
        n += salta * 9 * d + (salta * max(0, (r - salta) // (base * 60 - salta)) if r >= salta else 0)
    return "%02d:%02d:%02d%s%02d" % (n // (base * 3600) % 24, n // (base * 60) % 60, n // base % 60, ";" if salta else ":", n % base)


def entero(archivo, cuadros, tarjeta=()):
    """Si el archivo se lee de principio a fin sin un error y con todos sus cuadros: DaVinci no saca el video si uno esta roto."""
    try:
        en = ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"] if tarjeta and _COD["n"] == "hevc_nvenc" else list(tarjeta)      # (sin bajarlos de ella)
        r = ffmpeg_vivo.correr(["ffmpeg", "-v", "error", "-xerror"] + en + ["-i", archivo, "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "null",
                                "-"], 600)
        n = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of",
                            "csv=p=0", archivo], capture_output=True, text=True, timeout=120, creationflags=rutas.SIN_VENTANA).stdout
        if tarjeta and (r.returncode or r.stderr.strip()):       # ¿el archivo, o la tarjeta ocupada? lo dice el procesador
            return entero(archivo, cuadros)
        return r.returncode == 0 and not r.stderr.strip() and int(n.strip().strip(",") or 0) == int(cuadros)
    except Exception:
        return False


def hacer(ruta, salida, T, curva, lectura, S, z, alto, repite=None, ritmo=None, desde=0, tarjeta=(), hilos=0, probar=None,
          plan=None):
    """Escribe `salida` con los cuadros de la toma en los segundos T (los de verdad, uno por fila de S), corregidos. repite: cuantas
    veces va cada cuadro (las tomas del telefono, que no van parejas). ritmo: «30000/1001». desde: el cuadro de la toma en que
    empieza (para su codigo de tiempo). plan: el relleno del borde (firme.plan_relleno), con los cuadros contados desde el primero de
    T. True si quedo entero. probar: sin codificar (medir el tiempo)."""
    s = firme.sonda(ruta)
    w, h = s["w"], s["h"]
    n = len(T)
    paso = float(np.median(np.diff(T)))
    ritmo = ritmo or s["r_txt"]
    a_, _, b_ = ritmo.partition("/")
    fps = float(a_) / float(b_ or 1)
    ow, oh = (h, w) if s["giro"] in (90, 270) else (w, h)
    ini = float(T[0]) - paso * 0.4
    # las etiquetas de color van en lo que ENTRA y puestas en cada cuadro: dichas solo a la salida, ffmpeg convertia los valores (el rojo
    # bajaba 3 niveles en las del telefono) y perdia la curva y los primarios
    sabe = [(k, v) for k, v in (("primaries", s["primarios"]), ("trc", s["curva"]), ("space", s["matriz"]), ("range", s["rango"]))
            if v and v not in ("unknown", "reserved")]
    color = sum((["-color" + ("" if k == "space" else "_") + k, v] for k, v in sabe), [])
    pinta = "setparams=" + ":".join("%s=%s" % ({"primaries": "color_primaries", "trc": "color_trc", "space": "colorspace"}.get(k, k), v)
                                    for k, v in sabe) if sabe else "null"
    cod, ca = codificador()
    # (27-dic, PROBADO en DaVinci) sin codigo de tiempo (telefono, dron) se cuenta desde cero, como DaVinci: si un dia falta este archivo, al
    # volver a la toma original cae en el mismo instante; sin el, volvia al principio de la toma
    tc = _tc_mas(s["tc"] or "00:00:00:00", desde, fps)
    # (27-dic, VISTO: dos procesos a la vez en el mismo archivo lo dejaron roto y el video no salio) cada uno escribe en el suyo
    tmp = "%s.%d-%d.haciendo.mov" % (os.path.splitext(salida)[0], os.getpid(), threading.get_ident())
    ent = ["ffmpeg", "-v", "error"] + list(tarjeta) + (["-threads", str(hilos)] if hilos else []) + [
        "-noautorotate", "-ss", "%.4f" % max(0.0, ini + s["ini"]), "-i", ruta, "-map", "0:v:0", "-frames:v", str(n), "-fps_mode",
        "passthrough", "-enc_time_base", "1:90000", "-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-"]
    dur = float(sum(repite) if repite is not None else n) / fps
    sal = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-s", "%dx%d" % (ow, oh), "-r", ritmo] + color + [
           "-i", "-", "-ss", "%.4f" % max(0.0, float(T[0]) + s["ini"]), "-t", "%.4f" % dur, "-i", ruta, "-map", "0:v:0", "-map", "1:a:0?",
           "-vf", pinta, "-c:v", cod, "-profile:v", "main10", "-pix_fmt", "p010le" if cod != "libx265" else "yuv420p10le"] + list(ca) + [
           "-bf", "0", "-g", str(max(8, int(round(fps / 2)))), "-tag:v", "hvc1"] + color + ["-c:a", "pcm_s16le"] + (
               ["-timecode", tc] if tc else []) + ["-movflags", "+faststart", "-video_track_timescale", a_ if len(a_) > 3 else "30000",
                                                   tmp]
    if probar:
        sal = ["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-s", "%dx%d" % (ow, oh), "-r", ritmo, "-i", "-",
               "-f", "null", "-"]
    tam = w * h * 3
    queja = tempfile.TemporaryFile()                 # (a un archivo: el tubo de uno que se quedó «saliendo» no se acaba nunca)
    lee = subprocess.Popen(ent, stdout=subprocess.PIPE, bufsize=0, creationflags=rutas.SIN_VENTANA)
    pon = subprocess.Popen(sal, stdin=subprocess.PIPE, stderr=queja, bufsize=0, creationflags=rutas.SIN_VENTANA)
    cola, listos, puestos = queue.Queue(3), queue.Queue(3), [0]

    def leer():
        try:
            for k in range(n):
                q = bytearray(tam)
                v, o = memoryview(q), 0
                while o < tam:
                    r = ffmpeg_vivo.leerle(lee, v[o:])
                    if not r:
                        break
                    o += r
                if o < tam:
                    break
                cola.put((k, q))
        finally:
            cola.put(None)

    plan = plan or {}
    # hasta que cuadro hace falta tener cada uno (los que rellenan a otro se guardan un rato), y cual es el ultimo que necesita cada k
    vive = list(range(n))
    espera = list(range(n))
    for k, ps in plan.items():
        for x in ps:
            vive[x[0]] = max(vive[x[0]], k)
            espera[k] = max(espera[k], x[0])

    def separa(q):
        p = np.frombuffer(q, np.uint16)
        return (p[:w * h].reshape(h, w), p[w * h:w * h * 5 // 4].reshape(h // 2, w // 2), p[w * h * 5 // 4:].reshape(h // 2, w // 2))

    def uno(k, hay):
        uv = firme.mapa(curva, T[k], lectura, alto, S[k], z, w // 2, h // 2, junto=True)          # el mismo para los dos planos de color
        planos = [firme.cuadro(lambda j, c=c: hay[j][c], k, T, curva, lectura, alto, S[k], z, plan.get(k, ()), cv2.INTER_LINEAR if c else
                               cv2.INTER_CUBIC, cero=(64.0, 512.0, 512.0)[c], tope=None if c else 1023, mapas=uv if c else None)
                  for c in range(3)]
        return [np.ascontiguousarray(girada(c, s["giro"])) for c in planos]

    def corregir():
        """Varios cuadros a la vez (cada uno, en su hilo), y salen en orden."""
        from collections import deque
        from concurrent.futures import ThreadPoolExecutor
        hay, sig, fin, van = {}, 0, False, deque()
        try:
            with ThreadPoolExecutor(ALAVEZ) as ex:
                while sig < n or van:
                    while sig < n and len(van) < ALAVEZ + 1:
                        while not fin and espera[sig] not in hay:
                            x = cola.get()
                            if x is None:
                                fin = True
                            else:
                                hay[x[0]] = separa(x[1])
                        if espera[sig] not in hay or sig not in hay:
                            return
                        van.append((sig, ex.submit(uno, sig, dict(hay))))
                        sig += 1
                        for j in [j for j in hay if vive[j] < sig and j < sig]:
                            del hay[j]
                    k, f = van.popleft()
                    listos.put((k, f.result()))
        finally:
            listos.put(None)
            while not fin:                       # si se corto a medias, que el que lee no se quede esperando
                fin = cola.get() is None
    hs = [threading.Thread(target=f, daemon=True) for f in (leer, corregir)]
    for t in hs:
        t.start()
    bien = True
    try:
        while True:
            x = listos.get()
            if x is None:
                break
            k, planos = x
            for _ in range(int(repite[k]) if repite is not None else 1):
                for c in planos:
                    ffmpeg_vivo.escribirle(pon, c)
            puestos[0] += 1
    except (OSError, ValueError):
        bien = False
        while listos.get() is not None:          # que los hilos acaben
            pass
    try:
        pon.stdin.close()
    except OSError:
        pass
    fue = ffmpeg_vivo.se_fue(pon)
    lee.kill()
    leida = ffmpeg_vivo.se_fue(lee, 20)
    queja.seek(0)
    err = queja.read()
    queja.close()
    if probar:
        return puestos[0] == n
    if not bien or pon.returncode or puestos[0] != n or not entero(tmp, int(sum(repite)) if repite is not None else n, tarjeta):
        try:
            os.remove(tmp)
        except OSError:
            pass
        if err:
            print("firme_archivo: %s" % err.decode("utf-8", "replace").strip()[-300:], flush=True)
        cae = not fue and cod != PROCESADOR["n"]
        if cae or not leida and tarjeta:             # (31-dic, Mac) la tarjeta lo dejó «saliendo»: esta se hace con el procesador, y las demás también
            print("firme_archivo: la tarjeta dejó un ffmpeg a medias; sigue el procesador.", flush=True)
            if cae:
                _COD.update(PROCESADOR)
            return hacer(ruta, salida, T, curva, lectura, S, z, alto, repite, ritmo, desde, (), hilos, probar, plan)
        return False
    try:
        os.replace(tmp, salida)
    except OSError:                              # ya estaba y alguien lo tiene abierto: si es el mismo trozo, sirve
        os.remove(tmp)
        return os.path.isfile(salida) and entero(salida, int(sum(repite)) if repite is not None else n)
    return True

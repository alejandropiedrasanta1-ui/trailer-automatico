# -*- coding: utf-8 -*-
"""vuelo_fluido.py - (28-dic, mejora 3210; la persona: «los primeros segundos del dron están con cortes y no está fluido») La entrada volando del
video de dron, de UNA pieza. Antes eran tres trozos de la misma toma, cada uno a su velocidad (x6, x3,7, x2) y luego el plano normal: a esa
velocidad se veía 1 de cada 6 cuadros, sin mezclar, y cada trozo se dejaba firme por su cuenta: en cada unión el encuadre brincaba (MEDIDO en la
boda 62, a los 2,27 s). Ahora es un archivo: arranca rápido y frena en una curva hasta la velocidad de siempre, y cada cuadro es la suma de lo que
la cámara vio en ese rato (flujo óptico entre cuadros), como si se hubiera grabado así. Desde que llega, los cuadros son los de la toma, tal cual."""
import hashlib
import math
import os
import subprocess
import threading
import time

import cv2
import numpy as np

import ffmpeg_vivo
import firme
import firme_archivo
import rutas

VERSION = 1
VEL_MAX = 4.5                    # lo más rápido (al arrancar): más no se entiende
OBTURA = 0.6                     # la parte de lo que corre de más que se mezcla en cada cuadro
MUESTRAS = 4.0                   # por cada cuadro de la toma que entra en la mezcla
ASAS_S = 0.6                     # de más al final, para el fundido con el siguiente


def recorre(segundos, hay):
    """Lo que recorre de la toma (s) un vuelo de esos segundos, con `hay` segundos disponibles antes de llegar."""
    return min(float(hay), segundos * (1.0 + (VEL_MAX - 1.0) / 2.0))


def ritmo(nv, n, avanza):
    """(posición de cada cuadro contada desde donde llega, su velocidad), en cuadros de la toma: nv de vuelo, que recorren `avanza`, y el resto a 1."""
    x = np.arange(nv) / float(max(1, nv))
    baja = 1.0 - x * x * (3.0 - 2.0 * x)                          # de 1 a 0, sin quiebres
    v = 1.0 + baja * (avanza - nv) / max(1e-6, float(baja.sum()))
    pos = np.concatenate([-np.cumsum(v[::-1])[::-1], np.arange(n - nv, dtype=float)])
    return pos, np.concatenate([v, np.ones(n - nv)])


def _mezcla(hay, flujo, centro, v, h, w):
    """Los tres planos de un cuadro: el promedio de la toma en ese rato, con lo que hay ENTRE sus cuadros sacado con el flujo."""
    ancho = OBTURA * (v - 1.0)
    m = max(1, int(math.ceil(ancho * MUESTRAS)))
    ts = [centro] if m == 1 else [centro + ancho * ((j + 0.5) / m - 0.5) for j in range(m)]
    suma, mapas = [np.zeros((h, w), np.float32), np.zeros((h // 2, w // 2), np.float32), np.zeros((h // 2, w // 2), np.float32)], {}
    for t in ts:
        i = int(math.floor(t + 1e-6))
        f = t - i
        if f < 0.02 or i + 1 not in hay:
            for c in range(3):
                suma[c] += hay[i][c]
            continue
        for c in range(3):
            H, W = (h, w) if c == 0 else (h // 2, w // 2)
            if (i, H) not in mapas:
                fl = flujo[i]
                e = W / float(fl.shape[1])
                mapas[(i, H)] = (cv2.resize(fl, (W, H), interpolation=cv2.INTER_LINEAR) * e,) + tuple(
                    q.astype(np.float32) for q in np.meshgrid(np.arange(W), np.arange(H)))
            fl, gx, gy = mapas[(i, H)]
            a = cv2.remap(hay[i][c], gx - f * fl[..., 0], gy - f * fl[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            b = cv2.remap(hay[i + 1][c], gx + (1 - f) * fl[..., 0], gy + (1 - f) * fl[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            suma[c] += (1 - f) * a + f * b
    return [np.clip(q / len(ts) + 0.5, 0, 1023).astype(np.uint16) for q in suma]


def hacer(ruta, llega, segundos, fuente, dura, salida, tarjeta=()):
    """Escribe `salida`: el vuelo (segundos de video, que recorren `fuente` s de la toma) hasta `llega` y lo que sigue, `dura` s en total.
    Devuelve los cuadros que tiene, o 0 si no se pudo."""
    s = firme.sonda(ruta)
    w, h, r = s["w"], s["h"], s["r"]
    if not w or s["giro"] or not r:
        return 0
    n, nv, L = int(round(dura * r)), int(round(segundos * r)), int(round(llega * r))
    if s["n"]:
        n = min(n, s["n"] - L + nv - 1)
    if n <= nv or L < 2:
        return 0
    pos, v = ritmo(nv, n, min(fuente * r, L - 2.0))
    pos = pos + L
    medio = OBTURA * (v - 1.0) / 2.0
    de, hasta = np.floor(pos - medio).astype(int), np.ceil(pos + medio).astype(int) + 1
    i0, i1 = int(de.min()), int(hasta.max())
    sabe = [(k, q) for k, q in (("primaries", s["primarios"]), ("trc", s["curva"]), ("space", s["matriz"]), ("range", s["rango"]))
            if q and q not in ("unknown", "reserved")]
    color = sum((["-color" + ("" if k == "space" else "_") + k, q] for k, q in sabe), [])
    pinta = "setparams=" + ":".join("%s=%s" % ({"primaries": "color_primaries", "trc": "color_trc", "space": "colorspace"}.get(k, k), q)
                                    for k, q in sabe) if sabe else "null"
    cod, ca = firme_archivo.codificador()
    tmp = "%s.%d-%d.haciendo.mov" % (os.path.splitext(salida)[0], os.getpid(), threading.get_ident())
    ent = ["ffmpeg", "-v", "error"] + list(tarjeta) + ["-ss", "%.5f" % max(0.0, (i0 - 0.4) / r + s["ini"]), "-i", ruta, "-map", "0:v:0", "-frames:v",
           str(i1 - i0 + 1), "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-"]
    sal = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-s", "%dx%d" % (w, h), "-r", s["r_txt"]] + color + [
           "-i", "-", "-vf", pinta, "-c:v", cod, "-profile:v", "main10", "-pix_fmt", "p010le" if cod != "libx265" else "yuv420p10le"] + list(ca) + [
           "-bf", "0", "-g", str(max(8, int(round(r / 2)))), "-tag:v", "hvc1"] + color + [
           "-timecode", firme_archivo._tc_mas(s["tc"] or "00:00:00:00", max(0, L - nv), r), "-movflags", "+faststart", tmp]
    lee = subprocess.Popen(ent, stdout=subprocess.PIPE, creationflags=rutas.SIN_VENTANA)
    pon = subprocess.Popen(sal, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0, creationflags=rutas.SIN_VENTANA)
    from concurrent.futures import ThreadPoolExecutor
    hay, chico, flujo, sig, tam, puestos = {}, {}, {}, i0, w * h * 3, 0
    W = 960
    H = 2 * int(round(h * W / float(w) / 2.0))

    def va(i):
        d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        return d.calc(chico[i], chico[i + 1], None)
    try:
        with ThreadPoolExecutor(4) as ex:
            van = []
            for k in range(n + 1):
                rutas.revisar_parada()
                if k < n:
                    while sig <= hasta[k]:
                        q = ffmpeg_vivo.leer_entero(lee, tam)
                        if q is None:
                            break
                        p = np.frombuffer(q, np.uint16)
                        hay[sig] = (p[:w * h].reshape(h, w), p[w * h:w * h * 5 // 4].reshape(h // 2, w // 2), p[w * h * 5 // 4:].reshape(h // 2, w // 2))
                        if sig <= L + 1:                          # (después de llegar no se mezcla nada)
                            chico[sig] = cv2.resize((hay[sig][0] >> 2).astype(np.uint8), (W, H), interpolation=cv2.INTER_AREA)
                            if sig - 1 in chico:
                                flujo[sig - 1] = va(sig - 1)
                        sig += 1
                    if int(math.floor(pos[k])) not in hay:
                        break
                    van.append(ex.submit(_mezcla, {i: hay[i] for i in range(de[k], hasta[k] + 1) if i in hay}, dict(flujo), float(pos[k]), float(v[k]), h, w))
                while van and (len(van) > 5 or k == n):
                    for c in van.pop(0).result():
                        ffmpeg_vivo.escribirle(pon, c.tobytes())
                    puestos += 1
                for i in [i for i in hay if k + 1 < n and i < de[k + 1]]:
                    hay.pop(i, None), chico.pop(i - 1, None), flujo.pop(i - 1, None)
            while van:
                for c in van.pop(0).result():
                    ffmpeg_vivo.escribirle(pon, c.tobytes())
                puestos += 1
        pon.stdin.close()
        bien = ffmpeg_vivo.que_acabe(pon, 120) == 0 and puestos > nv and firme_archivo.entero(tmp, puestos)
    except BaseException:
        pon.kill()
        lee.kill()
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    finally:
        lee.kill()
    if not bien:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return 0
    os.replace(tmp, salida)
    return puestos


def apunte(ruta, vuelo, dura, log=print):
    """El archivo de ese vuelo como lo usa la línea (tomas_firmes.usar): se hace una vez. None si no se pudo (va la toma, a su velocidad)."""
    import rendimiento
    import tomas_firmes
    t0, idt = time.time(), tomas_firmes._toma_id(ruta)
    llega, seg, fuente = float(vuelo["llega"]), float(vuelo["t"]), float(vuelo["fuente"])
    s = firme.sonda(ruta)
    clave = hashlib.md5(("%s|%.3f|%.3f|%.2f|%.1f|%d" % (idt, llega, seg, fuente, dura, VERSION)).encode()).hexdigest()[:8]
    d = tomas_firmes.carpeta_archivos()
    os.makedirs(d, exist_ok=True)
    sal = os.path.join(d, "%s - VUELO %s.mov" % (os.path.splitext(os.path.basename(ruta))[0][:64].strip(), clave))
    n = firme.sonda(sal)["n"] if os.path.isfile(sal) else 0
    if not n or not firme_archivo.entero(sal, n):
        with rendimiento.decodificar(ruta) as gpu:
            n = hacer(ruta, llega, seg, fuente, dura + ASAS_S, sal, gpu)
        if not n:
            log("  video de dron: el vuelo de entrada no se pudo hacer de una pieza; va la toma a su velocidad.")
            return None
        log("  video de dron: el vuelo de entrada, de una pieza y sin saltos (%.1f s que recorren %.1f) en %.0f s." % (seg, fuente, time.time() - t0))
    g = {"modo": "VUELO", "zoom": 1.0, "archivo": sal, "fps": s["r"], "n": n, "desde": int(round((llega - seg) * s["r"])), "a": llega - seg,
         "b": llega - seg + n / s["r"], "ini": llega - seg, "dur": dura, "ruta": ruta}
    tomas_firmes._indice(g, ruta)
    return g

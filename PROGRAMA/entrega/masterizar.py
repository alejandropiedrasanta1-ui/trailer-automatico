# -*- coding: utf-8 -*-
"""
masterizar.py - Deja el audio de los renders listo para entregar: volumen parejo y sin saturar.

  - Normaliza a -14 LUFS (redes, celular, YouTube) con picos maximos de -1 dBTP (sin saturacion).
  - Dos pasadas de ffmpeg loudnorm (medir y aplicar). El video se copia tal cual (no se recomprime).
  - Todas las versiones quedan al mismo volumen.

Uso:  python masterizar.py "2 VIDEOS TERMINADOS\\BODA 2026-11-07"     (todos los .mov/.mp4 de la carpeta)
"""
import os
import re
import sys
import json
import subprocess

OBJETIVO_LUFS = -14.0
PICO_MAX = -1.5          # se apunta a -1.5 para quedar con margen bajo -1 dBTP
RANGO = 11.0
PICO_RECORTA_DB = 5.0    # (mejora 3112) lo más que puede recortar el limitador en los golpes sin que se note
if __name__ == "__main__":                 # suelto: PROGRAMA/nucleo para encontrar rutas
    import sys as _sys
    _sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
try:
    import rutas
    SIN_VENTANA = rutas.SIN_VENTANA
except ImportError:
    SIN_VENTANA = 0x08000000 if os.name == "nt" else 0


def _ff(args, timeout=3600, que="ffmpeg (masterizar)"):
    """(2-dic) vigilado: si ffmpeg pasa 20 s sin procesador ni disco se reinicia solo (vigilante.py)."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats"] + args
    try:
        import vigilante
    except ImportError:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                              creationflags=SIN_VENTANA)
    return vigilante.correr(cmd, que, timeout=timeout, text=True, encoding="utf-8", errors="replace",
                            creationflags=SIN_VENTANA)


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _leer_ebur128(texto):
    """(LUFS integrado, pico verdadero dBTP) del resumen que deja ebur128 al final de una pasada de ffmpeg."""
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", texto or "")
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", texto or "")
    return (float(i[-1]) if i else None, float(tp[-1]) if tp else None)


def _curva(texto, puntos=240):
    """(22-dic, mejora 2626) el volumen de cada momento (LUFS momentáneos: ebur128 dice uno cada 100 ms al leer), en
    `puntos` valores como mucho: con esto la página de armado dibuja la curva real. [] si no hay."""
    m = [max(-60.0, float(x)) for x in re.findall(r"\bM:\s*(-?[\d.]+)", texto or "")]
    n = min(puntos, len(m))
    return [round(max(m[i * len(m) // n:(i + 1) * len(m) // n]), 1) for i in range(n)] if n >= 8 else []


def _decir_curva(ruta, j, antes, despues, i, tp, log):
    """(mejora 2626) una línea para la ventana: «volumen <archivo> | {a, b: curva antes y después; pa, pb: pico; ia, ib:
    LUFS de todo el video}». Si algo falta, no se dice nada: es solo para el dibujo."""
    try:
        d = lambda x: max(-99.0, round(float(x), 1))
        if antes and despues:
            log("volumen %s | %s" % (os.path.basename(ruta), json.dumps(
                {"a": antes, "b": despues, "pa": d(j["input_tp"]), "pb": d(tp), "ia": d(j["input_i"]), "ib": d(i)})))
    except Exception:
        pass


def medir(ruta):
    """(LUFS integrado, pico verdadero dBTP) del audio."""
    r = _ff(["-i", ruta, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    return _leer_ebur128(r.stderr)


def _medir_rapido(ruta):
    """(24-dic, mejora 2889; MEDIDO en el de 30 min de la boda 62: 37 s -> 6,6) Lo que loudnorm necesita saber del audio, medido por
    ebur128 —la misma norma— sin pasar por el normalizador, que trabaja a 192 kHz solo para tirar el resultado. COMPARADO
    muestra a muestra: el audio final es el mismo con 0,08 dB de ganancia de diferencia. (medidas, texto de ffmpeg) o (None, «»)."""
    r = _ff(["-i", ruta, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    m = re.search(r"Summary:.*?I:\s+(-?[\d.]+) LUFS\s+Threshold:\s+(-?[\d.]+) LUFS.*?LRA:\s+([\d.]+) LU\b.*?Peak:\s+(-?[\d.]+) dBFS",
                  r.stderr or "", re.S)
    if not m or float(m.group(1)) <= -69.0:      # mudo o sin resumen: como siempre
        return None, ""
    return {"input_i": m.group(1), "input_thresh": m.group(2), "input_lra": m.group(3), "input_tp": m.group(4),
            "target_offset": "0"}, r.stderr


def _en_dos_pasos(ruta, tmp, filtro):
    """(24-dic, mejora 2889; VISTO en el armado de prueba de la boda 62: con la medida rápida sola los videos quedaban entre -13,4 y
    -14,3 LUFS, porque loudnorm, cuando el pico no cabe, corrige con lo que él mismo midió) El audio normalizado sale suelto y se
    mide al salir; al codificarlo se le pone justo lo que le falta para OBJETIVO_LUFS. El resultado de ffmpeg, o None si no se
    pudo (y entonces, como siempre)."""
    suelto = ruta + ".master.wav"
    limite = "alimiter=limit=0.79:attack=5:release=60:level=false"
    try:
        r = _ff(["-y", "-i", ruta, "-vn", "-af", filtro + "," + limite + ",aresample=48000,ebur128", "-c:a", "pcm_f32le", suelto])
        i, _tp = _leer_ebur128(r.stderr)
        if r.returncode != 0 or i is None or abs(OBJETIVO_LUFS - i) > 3.0:
            return None
        cadena = "volume=%.2fdB,%s,aresample=48000,ebur128=peak=true" % (OBJETIVO_LUFS - i, limite)
        r = _ff(["-y", "-i", ruta, "-i", suelto, "-map", "0:v", "-map", "1:a", "-map", "0:d?", "-map_metadata", "0",
                 "-map_metadata:s:a:0", "0:s:a:0", "-c", "copy", "-af", cadena, "-c:a", "aac", "-b:a", "320k", "-shortest", tmp])
        return r if r.returncode == 0 else None
    except Exception:
        return None
    finally:
        try:
            os.remove(suelto)
        except OSError:
            pass


def masterizar(ruta, log=print, antes_de_reemplazar=None):
    """antes_de_reemplazar: (8-dic) se llama justo antes de poner el audio nuevo en su sitio. renderizar revisa la
    imagen del mismo archivo A LA VEZ que esto (el video se copia tal cual) y aquí espera a que termine de leerlo:
    Windows no deja reemplazar un archivo que otro programa tiene abierto."""
    base ="loudnorm=I=%g:TP=%g:LRA=%g" % (OBJETIVO_LUFS, PICO_MAX, RANGO)
    # (22-dic, mejora 2626) ebur128 delante deja pasar el audio igual y dice el volumen de cada momento: MEDIDO, loudnorm
    # mide lo mismo a la centésima y la pasada tarda 0,4 s más en un video de 3 min
    con_curva = _mejora(2626)
    j, dicho = _medir_rapido(ruta) if _mejora(2889) else (None, "")
    dicho_rapido = j is not None
    if j is None:
        r = _ff(["-i", ruta, "-vn", "-af", ("ebur128," if con_curva else "") + base + ":print_format=json", "-f", "null", "-"])
        m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
        if not m:
            log("AVISO: no se pudo medir el audio de %s" % os.path.basename(ruta))
            return False
        j, dicho = json.loads(m.group(0)), r.stderr
    curva = _curva(dicho) if con_curva else []
    filtro = (base + ":measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true"
              % (j["input_i"], j["input_tp"], j["input_lra"], j["input_thresh"], j["target_offset"]))
    # (26-dic, mejora 3112; MEDIDO en el de 15 min de una boda: la misma música, 3 dB más arriba al principio y 3 más abajo al final) cuando el pico no
    # cabe, loudnorm va moviendo el volumen según lo que lleva oído. Si lo que sobra es poco, se sube o se baja todo por igual y lo recorta el limitador
    try:
        sube = OBJETIVO_LUFS - float(j["input_i"])
        if _mejora(3112) and abs(sube) <= 12.0 and float(j["input_tp"]) + sube - PICO_MAX <= PICO_RECORTA_DB:
            filtro = "volume=%.2fdB" % sube
    except (KeyError, TypeError, ValueError):
        pass
    tmp = ruta + ".master" + os.path.splitext(ruta)[1]
    # limitador de seguridad a -2 dBFS: en modo lineal loudnorm no limita y el AAC puede pasar de -1 dBTP
    cadena = filtro + ",alimiter=limit=0.79:attack=5:release=60:level=false,aresample=48000"
    # (15-dic, mejora 1324) lo que quedó se mide en ESTA pasada (ebur128 deja pasar el audio igual, justo antes del AAC):
    # antes se leía el video entero una tercera vez solo para decirlo en el registro
    medir_aqui = _mejora(1324)
    if medir_aqui:
        cadena += ",ebur128=peak=true"
    comun = ["-af", cadena, "-c:a", "aac", "-b:a", "320k", "-shortest"]
    r = _en_dos_pasos(ruta, tmp, filtro) if dicho_rapido and medir_aqui else None
    if r is None:
        r = _ff(["-y", "-i", ruta, "-map", "0", "-c", "copy"] + comun + [tmp])
    if r.returncode != 0:                         # sin la pista de timecode si el contenedor no la acepta
        r = _ff(["-y", "-i", ruta, "-map", "0:v", "-map", "0:a", "-c:v", "copy"] + comun + [tmp])
    if antes_de_reemplazar is not None:
        try:
            antes_de_reemplazar()
        except Exception:
            pass
    if r.returncode != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) < 1000:
        log("AVISO: no se pudo masterizar %s" % os.path.basename(ruta))
        if os.path.exists(tmp):
            os.remove(tmp)
        return False
    # (17-nov) si la persona ya esta VIENDO el video (reproductor abierto), Windows no deja reemplazarlo: se reintenta
    # 20 s y, si sigue abierto, el masterizado queda al lado con otro nombre y el armado sigue (antes se caia aqui).
    try:
        rutas.reemplazar(tmp, ruta, hasta=20.0)
    except PermissionError:
        base, ext = os.path.splitext(ruta)
        aparte = base + " (AUDIO FINAL)" + ext
        try:
            rutas.reemplazar(tmp, aparte)
        except OSError:
            aparte = tmp
        log("AVISO: %s está abierto en un reproductor y no se pudo reemplazar: el audio masterizado quedó en %s. "
            "Cierra el reproductor y usa ese." % (os.path.basename(ruta), os.path.basename(aparte)))
        return False
    i, tp = _leer_ebur128(r.stderr) if medir_aqui else (None, None)
    nota = " antes del AAC, que suele subir el pico unas décimas" if i is not None else ""
    if i is None:
        i, tp = medir(ruta)
    elif curva:
        _decir_curva(ruta, j, curva, _curva(r.stderr), i, tp, log)
    log("Audio masterizado: %s  (antes %s LUFS / %s dBTP -> ahora %.1f LUFS / %.1f dBTP%s)" % (
        os.path.basename(ruta), j["input_i"], j["input_tp"], i if i is not None else 0, tp if tp is not None else 0,
        nota))
    return True


_LECTURAS = {}


def _leer_imagen(ruta):
    """UNA pasada de ffmpeg por el video final para verificar_imagen (stdout) y revisar_cortes (stderr).
    (19-nov, medido en el 30 min: 113 s + 124 s, cada una decodificando el video entero con el procesador, y los
    videos siguientes esperando en fila) Ahora un solo decodificado, por la tarjeta si se puede."""
    try:
        clave = (os.path.abspath(ruta), os.path.getsize(ruta), os.path.getmtime(ruta))
    except OSError:
        clave = None
    if clave and clave in _LECTURAS:
        return _LECTURAS[clave]
    # (1.9.28) format=yuv420p: la entrega ahora es de 10 bits (entrega/preajuste.py) y signalstats mide en la escala
    # del video (0-1023): sin esto la saturacion y la luz salian 4 veces mas altas y avisaba «ALTA» sin motivo
    filtro = ("[0:v]split=2[a][b];[a]fps=1,scale=480:-2,format=yuv420p,signalstats,metadata=mode=print:file=-[s];"
              "[b]scale=320:-2,blackdetect=d=%.2f:pic_th=0.98:pix_th=0.06,freezedetect=n=0.003:d=%.2f[c]"
              % (0.01 if _mejora(2705) else NEGRO_MIN_S, CONGELADO_MIN_S))
    r = None
    for acel in (["-hwaccel", "auto"], []):
        r = _ff(acel + ["-i", ruta, "-an", "-filter_complex", filtro,
                        "-map", "[s]", "-f", "null", "-", "-map", "[c]", "-f", "null", "-"], que="ffmpeg (revisar imagen)")
        if r.returncode == 0 and "SATAVG" in r.stdout:
            break
    if clave and r is not None and r.returncode == 0:
        if len(_LECTURAS) > 16:                  # (4-dic) varios videos se terminan a la vez: que no se pisen
            _LECTURAS.clear()
        _LECTURAS[clave] = r
    return r


def verificar_imagen(ruta, log=print):
    """Mide el video final (1 cuadro por segundo): saturacion media, % de cuadros muy saturados,
    luz media y % de cuadros con altas luces quemadas. Valores en escala de 8 bits."""
    r = _leer_imagen(ruta)
    def serie(clave):
        return [float(x) for x in re.findall(r"lavfi\.signalstats\.%s=([\d.]+)" % clave, r.stdout)]
    sat, sat_alta, luz, luz_alta = serie("SATAVG"), serie("SATHIGH"), serie("YAVG"), serie("YHIGH")
    if not sat:
        log("AVISO: no se pudo medir la imagen de %s" % os.path.basename(ruta))
        return None
    res = {"saturacion": round(sum(sat) / len(sat), 1),
           "muy_saturados_pct": round(100.0 * sum(1 for x in sat_alta if x > 115) / len(sat_alta), 1),
           "luz": round(sum(luz) / len(luz), 1),
           "quemados_pct": round(100.0 * sum(1 for x in luz_alta if x >= 240) / len(luz_alta), 1)}
    ok_sat = res["saturacion"] <= 60 and res["muy_saturados_pct"] <= 10
    ok_luz = 60 <= res["luz"] <= 150 and res["quemados_pct"] <= 10
    log("Imagen %s: saturacion media %.0f, muy saturados %.0f%% (%s) | luz media %.0f, quemados %.0f%% (%s)" % (
        os.path.basename(ruta), res["saturacion"], res["muy_saturados_pct"], "ok" if ok_sat else "ALTA",
        res["luz"], res["quemados_pct"], "ok" if ok_luz else "REVISAR"))
    res["ok"] = ok_sat and ok_luz
    return res


# (1.6.0) Control de cuadros NEGROS y CONGELADOS en el video final (la persona eligio esta mejora). Umbrales para no
# confundir lo que es a proposito: los fundidos entre momentos pasan por negro menos de 1 s y las fotos llevan zoom.
NEGRO_MIN_S = 1.0
CONGELADO_MIN_S = 2.0
SIN_REVISAR_INICIO_S, SIN_REVISAR_FINAL_S = 3.0, 12.0     # el fundido de la plantilla; la foto final con su tarjeta
# (23-dic, mejora 2705; PROBADO con un video de 40 s y 3 cuadros negros en el 0:10 y 1 en el 0:15: «sin cuadros negros ni
# congelados») el hueco de 1 a 3 cuadros es el que de verdad pasa y dura mucho menos de NEGRO_MIN_S. Se distingue del
# fundido por cómo entra y sale: de golpe, con el cuadro de antes y el de después tan claros como los suyos de al lado
NEGRO_CORTOS_MAX = 40            # los que se miran de cerca (cada uno, una lectura de medio segundo de video)
NEGRO_GOLPE = 0.6                # parte de la luz de sus 4 cuadros de al lado que ya tiene el cuadro pegado al negro
NEGRO_SE_NOTA = 10.0             # y lo que sube la luz (0-255): en una escena casi a oscuras no se nota


def _negro_de_golpe(ruta, a, b):
    """¿El negro [a, b] (segundos) es un hueco —entra y sale de golpe— y no el fundido entre dos momentos?"""
    try:
        w, h = 64, 36
        r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", "%.3f" % max(0.0, a - 0.3), "-i", ruta, "-t",
                            "%.3f" % (b - a + 0.6), "-an", "-vf", "scale=%d:%d,format=gray" % (w, h), "-f", "rawvideo", "-"],
                           capture_output=True, timeout=120, creationflags=SIN_VENTANA)
        luz = [sum(r.stdout[k:k + w * h]) / float(w * h) for k in range(0, len(r.stdout) - w * h + 1, w * h)]
        fondo = min(luz)
        k0 = k1 = luz.index(fondo)
        while k0 > 0 and luz[k0 - 1] <= fondo + 4:
            k0 -= 1
        while k1 + 1 < len(luz) and luz[k1 + 1] <= fondo + 4:
            k1 += 1
        for lado in (luz[max(0, k0 - 4):k0][::-1], luz[k1 + 1:k1 + 5]):      # el primero de cada lado, el pegado al negro
            if not lado or lado[0] - fondo < max(NEGRO_SE_NOTA, NEGRO_GOLPE * (max(lado) - fondo)):
                return False
        return True
    except Exception:
        return False


CONGELADO_IGUAL = 0.06           # (mejora 2773) lo que cambia de media (0-255) entre dos cuadros que son el mismo
CONGELADO_MIRA_S = 4.0           # se miran los primeros segundos de cada uno
CONGELADOS_MAX = 40


def _congelado_de_verdad(ruta, a, b):
    """(23-dic, mejora 2773; VISTO en el 30 min del XV 19-dic: 3 «congelado» de 2 s y ni un cuadro igual a otro: ella
    sentada, quieta, ante el altar y la cámara en su trípode) ¿Se repite el MISMO cuadro en [a, b]? Un video trabado da
    cuadros iguales; la gente quieta siempre cambia algo (0,5-0,9 de media). True si no se pudo mirar."""
    try:
        w, h = 480, 270
        r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-threads", "4", "-ss", "%.3f" % (a + 0.1), "-i", ruta, "-t",
                            "%.3f" % max(0.3, min(CONGELADO_MIRA_S, b - a - 0.2)), "-an", "-vf",
                            "scale=%d:%d,format=gray" % (w, h), "-f", "rawvideo", "-"],
                           capture_output=True, timeout=120, creationflags=SIN_VENTANA)
        import numpy as np
        n = len(r.stdout) // (w * h)
        if n < 4:
            return True
        x = np.frombuffer(r.stdout[:n * w * h], np.uint8).reshape(n, h, w).astype(np.int16)
        d = np.abs(np.diff(x, axis=0)).mean((1, 2))
        return float((d <= CONGELADO_IGUAL).mean()) >= 0.7
    except Exception:
        return True


def revisar_cortes(ruta, log=print):
    """Cuadros negros o congelados en el video final (un hueco en la linea, un clip sin su medio, un render trabado).
    Devuelve [(segundo, "negro"|"congelado", duracion)] fuera del principio y del final; renderizar.py pone un marcador
    morado «REVISAR (IMAGEN)» en cada uno."""
    r = _leer_imagen(ruta)
    d = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr)
    total = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0.0
    oscuros = [(float(a), "negro", float(b) - float(a))
               for a, b in re.findall(r"black_start:\s*([\d.]+)\s+black_end:\s*([\d.]+)", r.stderr)]
    malos = [m for m in oscuros if m[2] >= NEGRO_MIN_S - 0.001]
    cortos = [m for m in oscuros if m[2] < NEGRO_MIN_S - 0.001 and m[0] >= SIN_REVISAR_INICIO_S][:NEGRO_CORTOS_MAX]
    ini = [float(x) for x in re.findall(r"freeze_start:\s*([\d.]+)", r.stderr)]
    fin = [float(x) for x in re.findall(r"freeze_end:\s*([\d.]+)", r.stderr)]
    negros = list(malos)
    for k, a in enumerate(ini):
        b = fin[k] if k < len(fin) else total
        if not any(n0 - 0.2 <= a and a + (b - a) <= n0 + dn + 0.2 for n0, _, dn in negros):   # el negro ya esta
            malos.append((a, "congelado", b - a))
    malos = sorted(m for m in malos if m[0] >= SIN_REVISAR_INICIO_S
                   and (not total or m[0] + m[2] <= total - SIN_REVISAR_FINAL_S))
    if _mejora(2773):
        quietos = [m for m in malos if m[1] == "congelado"][:CONGELADOS_MAX]
        quietos = [m for m in quietos if not _congelado_de_verdad(ruta, m[0], m[0] + m[2])]
        malos = [m for m in malos if m not in quietos]
    if _mejora(2705):
        malos = sorted(malos + [m for m in cortos if _negro_de_golpe(ruta, m[0], m[0] + m[2])])
    if malos:
        log("Imagen %s: %s. Quedan marcadores morados «REVISAR (IMAGEN)» en la línea." % (
            os.path.basename(ruta), ", ".join("%s %s s en %d:%02d" % (t, ("%.2f" if dur < 0.1 else "%.1f") % dur,
                                                                      int(s) // 60, int(s) % 60)
                                              for s, t, dur in malos[:6])))
    else:
        log("Imagen %s: sin cuadros negros ni congelados." % os.path.basename(ruta))
    return malos


DURACION_TOLERA_S = 0.5


def duracion_y_fps(ruta):
    """(segundos, cuadros por segundo) del video, de su cabecera (sin leerlo entero); (None, None) si no se sabe."""
    r = _ff(["-i", ruta], timeout=60, que="ffmpeg (duración)")
    d = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr or "")
    f = re.search(r"([\d.]+) fps", r.stderr or "")
    if not d or not f:
        return None, None
    return int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)), float(f.group(1))


def revisar_duracion(ruta, cuadros, log=print):
    """(15-dic, mejora 394 de las 200) El video que salió del render dura lo que su línea en DaVinci (cuadros = MarkOut -
    MarkIn del trabajo). Si no (un render cortado a la mitad, la línea más larga de lo que se pidió), lo dice. Devuelve
    los segundos que faltan (negativo: que sobran) o None si no se pudo medir."""
    if not cuadros:
        return None
    dur, fps = duracion_y_fps(ruta)
    if not dur or not fps:
        return None
    falta = cuadros / fps - dur
    if abs(falta) > DURACION_TOLERA_S:
        f = lambda s: "%d:%04.1f" % (int(s) // 60, s % 60)
        log("AVISO: %s dura %s y su línea en DaVinci %s: el render salió %s." % (
            os.path.basename(ruta), f(dur), f(cuadros / fps), "cortado" if falta > 0 else "más largo"))
    return falta


# (15-dic, mejora 2104) VISTO en el 15 min de prueba de la boda 5-dic: el vals (8:23-11:06) era un momento en vivo de la
# 071, una toma que NO grabó sonido (silencio digital entero), y la música bajaba debajo de «su voz»: 2:43 a -48 dB.
# El oído (oido.revisar_audio) solo avisa del silencio DIGITAL (-70 dBFS) y esto pasaba como «sin huecos».
CALLADO_BAJO_DB = 26.0     # dB por debajo del nivel de siempre del video (la mediana de sus medios segundos)
CALLADO_MIN_S = 4.0        # tramo seguido así de bajo que ya se nota (una pausa de 2 s entre canciones no cuenta)
CALLADO_BORDES_S = (2.0, 6.0)   # la entrada y el fundido final no cuentan


def tramos_callados(ruta, log=print):
    """Tramos de CALLADO_MIN_S o más en que el video terminado casi no suena (CALLADO_BAJO_DB por debajo de lo normal):
    [(inicio, dur)]. Lo dice en el registro; [] si suena parejo o no se pudo leer."""
    if not _mejora(2104):
        return []
    try:
        import numpy as np
        r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", ruta, "-map", "0:a:0", "-vn", "-ac", "1",
                            "-ar", "8000", "-f", "f32le", "-"], capture_output=True, timeout=900,
                           creationflags=SIN_VENTANA)
        x = np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], np.float32).astype(np.float64)
    except Exception:
        return []
    n = len(x) // 4000                                   # medios segundos
    if n < 20:
        return []
    db = 20 * np.log10(np.sqrt((x[:n * 4000].reshape(n, 4000) ** 2).mean(1)) + 1e-9)
    sonando = db[db > -60]
    if not len(sonando):
        return []
    bajo = db < float(np.median(sonando)) - CALLADO_BAJO_DB
    a0, a1 = int(CALLADO_BORDES_S[0] * 2), n - int(CALLADO_BORDES_S[1] * 2)
    tramos, i = [], a0
    while i < a1:
        if bajo[i]:
            j = i
            while j < a1 and bajo[j]:
                j += 1
            if tramos and i - tramos[-1][1] <= 4:       # un golpe o un whoosh de 2 s no parte el tramo callado
                tramos[-1][1] = j
            else:
                tramos.append([i, j])
            i = j
        else:
            i += 1
    out = [(i / 2.0, (j - i) / 2.0, float(np.mean(db[i:j]))) for i, j in tramos if (j - i) / 2.0 >= CALLADO_MIN_S]
    if out:
        f = lambda s: "%d:%02d" % (int(s) // 60, int(s) % 60)
        log("AVISO: %s casi no suena en %s: %s. Escúchalo antes de entregar (¿un momento en vivo de una toma que no "
            "grabó sonido, o la música bajada debajo de una voz que no está?)." % (
                os.path.basename(ruta), "un tramo" if len(out) == 1 else "%d tramos" % len(out),
                ", ".join("%s (%s a %.0f dB)" % (f(a), f(d), m) for a, d, m in out[:4])))
    return [(round(a, 1), d) for a, d, _ in out]


def masterizar_carpeta(carpeta, log=print):
    hechos = 0
    for f in sorted(os.listdir(carpeta)):
        if f.lower().endswith((".mov", ".mp4")) and ".master." not in f:
            hechos += masterizar(os.path.join(carpeta, f), log)
    return hechos


if __name__ == "__main__":
    masterizar_carpeta(sys.argv[1])

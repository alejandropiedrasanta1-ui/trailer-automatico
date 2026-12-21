# -*- coding: utf-8 -*-
"""
musica_ficha.py - (21-dic, mejoras 2487-2493; la persona: «mejora los SFX y la música») La FICHA de cada canción:
lo que hay que saber de ella para ponerla bien, medido UNA vez y guardado.

MEDIDO antes (scratch audit_musica.py, las 40 canciones de recursos/musica/<estilo>): de -17,1 a -9,5 LUFS y 12 con el
pico sobre 0 dBTP; el armado medía el volumen del tramo usado en cada video (mezcla.nivelar, volumen.json) y de la
canción solo se sabía dónde empieza y dónde acaba (musica_propia.medidas). Aquí, por canción:

    dur, lufs, pico, rango   sonoridad integrada (LUFS), pico real (dBTP) y rango (LU): ffmpeg ebur128           (87, 88)
    compas_s, partes         [[segundo, nombre]]: entrada, verso, subida, coro, final; por cambios de volumen y de
                             timbre en ventanas de un compás (novedad de Foote)                                    (89)
    tono, tono_conf          nota (0 = Do) y modo («mayor»/«menor») por croma y perfiles de Krumhansl               (90)
    energia, e_db            la curva de energía cada 0,5 s (0-99) y los dB a los que corresponden 0 y 99          (91)
    voz, letra               lo que se puede medir de la voz sin modelos y «no» / «dudoso» (nunca «si»: no es fiable) (92)
    finales                  segundos donde la canción puede terminar (caídas de energía que se sostienen)          (93)

Todo en el procesador (ffmpeg + numpy), sin modelos: ~1 s por canción. Se guarda por «carpeta/nombre|tamaño|fecha» en
rutas.ANALISIS/musica_ficha.json y no se repite («lo analizado no se vuelve a analizar»). Nada de aquí lanza: si una
canción no se puede leer, su ficha es {} y quien pregunta recibe None.
"""
import os
import re
import json
import subprocess
import threading

import rutas

V = 2
CACHE = os.path.join(rutas.ANALISIS, "musica_ficha.json")
SR = 11025
PASO_S = 0.5                      # la curva de energía
OBJ_LUFS = -18.0                  # a lo que mezcla.nivelar deja la música (mezcla.OBJETIVOS)
TOPE_PICO = -1.0                  # dBTP: de ahí no debe pasar el pico de una canción ya puesta
NOTAS = ("Do", "Do#", "Re", "Mib", "Mi", "Fa", "Fa#", "Sol", "Lab", "La", "Sib", "Si")
# perfiles de Krumhansl y Kessler (cuánto «pesa» cada nota en un tono mayor y en uno menor)
_MAYOR = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
_MENOR = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)
PARTE_MIN_COMPASES = 4            # una parte dura al menos esto
NUCLEO_COMPASES = 4               # medio núcleo de la novedad: 4 compases antes contra 4 después
FINAL_CAIDA_DB = 8.0              # un final natural: la energía cae esto…
FINAL_SOSTIENE_S = 1.5            # …y se queda abajo al menos esto
FINAL_DESDE_S = 20.0              # nunca antes de este segundo
# (92) la nota más fuerte casi nunca «resbala»: suena a piano solo, sin nadie cantando (ver _letra)
LETRA_NO_DESLIZA = 0.012
# y lo que el NOMBRE del archivo dice claro (la regla de la casa: «TITULO (PIANO)», «… INSTRUMENTAL», «KARAOKE»)
LETRA_NOMBRE_NO = re.compile(r"instrumental|karaoke|\(piano|\(violin|piano (wedding|cover|version)|violin (cover|&)|"
                             r"sax(o)? |sax cover|saxo instrumental|orquesta|orchestra", re.I)

_fichas = None
_cerrojo = threading.Lock()


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _clave(ruta):
    return "v%d|%s/%s|%d|%d" % (V, os.path.basename(os.path.dirname(ruta)), os.path.basename(ruta),
                                os.path.getsize(ruta), int(os.path.getmtime(ruta)))


def _cargar():
    global _fichas
    if _fichas is None:
        try:
            with open(CACHE, encoding="utf-8") as f:
                _fichas = json.load(f)
        except Exception:
            _fichas = {}
    return _fichas


def _guardar():
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        tmp = CACHE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in _fichas.items() if k.startswith("v%d|" % V)}, f, ensure_ascii=False)
        os.replace(tmp, CACHE)
    except Exception:
        pass


# ------------------------------------------------------------------------------------------------ medir
def _ebur(ruta):
    """(lufs, pico dBTP, rango LU) de la canción entera con ebur128 de ffmpeg; None en lo que no se pudo."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", ruta, "-vn", "-af", "ebur128=peak=true",
                            "-f", "null", "-"], capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA)
        t = r.stderr[-2500:].decode("utf-8", "replace")
    except Exception:
        return None, None, None
    t = t[t.rfind("Summary:"):] if "Summary:" in t else t

    def num(patron):
        m = re.search(patron, t)
        try:
            return round(float(m.group(1)), 1) if m else None
        except ValueError:
            return None
    return num(r"I:\s+(-?[\d.]+) LUFS"), num(r"Peak:\s+(-?[\d.]+) dBFS"), num(r"LRA:\s+([\d.]+) LU")


def _leer(ruta):
    """El audio en estéreo a SR (numpy n×2, float32); None si no se puede."""
    import numpy as np
    try:
        p = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                           capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA)
    except Exception:
        return None
    x = np.frombuffer(p.stdout[:len(p.stdout) // 8 * 8], np.float32)
    return x.reshape(-1, 2) if x.size > SR * 4 else None


def _stft(x, n, paso):
    """|STFT| (cuadros × bins) de una señal mono, ventana de Hann, por trozos (no llena la memoria)."""
    import numpy as np
    if x.size < n:
        return np.zeros((0, n // 2 + 1), np.float32)
    v = np.hanning(n).astype(np.float32)
    marcos = np.lib.stride_tricks.sliding_window_view(x, n)[::paso]
    out = np.empty((marcos.shape[0], n // 2 + 1), np.float32)
    for a in range(0, marcos.shape[0], 512):
        out[a:a + 512] = np.abs(np.fft.rfft(marcos[a:a + 512] * v, axis=1))
    return out


def _curva(mono):
    """dB RMS cada PASO_S."""
    import numpy as np
    h = int(SR * PASO_S)
    n = mono.size // h
    return 10 * np.log10((mono[:n * h].reshape(n, h) ** 2).mean(1) + 1e-10)


def _tono(mag, f):
    """(nota 0-11, modo, confianza): croma de 65 a 2000 Hz contra los 24 perfiles de Krumhansl."""
    import numpy as np
    sel = (f >= 65.0) & (f <= 2000.0)
    pc = np.round(12 * np.log2(f[sel] / 261.626)).astype(int) % 12        # 0 = Do
    fuerza = mag[:, sel].sum(1)
    vivos = fuerza > 0.1 * (np.percentile(fuerza, 90) + 1e-9)             # sin los silencios
    # (MEDIDO el 21-dic contra 10 canciones de tono conocido, scratch ag7/exp_tono.py: con la POTENCIA 8 iguales, 1 su
    # relativo y 1 a una quinta; comprimido con log, 6 iguales y 1 lejos; con los perfiles de Temperley, 6)
    esp = (mag[vivos][:, sel] ** 2).sum(0)
    croma = np.zeros(12)
    np.add.at(croma, pc, esp)
    if croma.sum() <= 0:
        return None
    notas = []
    for modo, perfil in (("mayor", _MAYOR), ("menor", _MENOR)):
        for k in range(12):
            notas.append((float(np.corrcoef(croma, np.roll(perfil, k))[0, 1]), k, modo))
    notas.sort(reverse=True)
    mejor = notas[0]
    # la segunda que NO es su relativo (La menor y Do mayor comparten notas: no es una duda de verdad)
    otra = next((c for c, k, m in notas[1:] if not _relativos((mejor[1], mejor[2]), (k, m))), notas[1][0])
    return mejor[1], mejor[2], round(mejor[0] - otra, 3)


def _periodo(flujo, cps):
    """Segundos entre golpes: el pico de la autocorrelación del flujo espectral entre 0,33 y 1 s (60-180 por minuto),
    con preferencia suave por 0,5 s."""
    import numpy as np
    x = flujo - flujo.mean()
    if x.size < cps * 8 or not np.any(x):
        return 0.5
    n = 1 << int(np.ceil(np.log2(x.size * 2)))
    ac = np.fft.irfft(np.abs(np.fft.rfft(x, n)) ** 2)[:int(cps * 1.2)]
    a, b = int(cps * 0.33), int(cps * 1.0)
    lag = np.arange(a, b)
    peso = np.exp(-0.5 * (np.log2(lag / (cps * 0.5)) / 0.9) ** 2)
    k = int(lag[np.argmax(ac[a:b] * peso)])
    if 1 <= k < ac.size - 1:                                              # entre dos cuadros: parábola
        y0, y1, y2 = ac[k - 1], ac[k], ac[k + 1]
        d = (y0 - 2 * y1 + y2)
        k = k + (0.5 * (y0 - y2) / d if d else 0.0)
    return float(k) / cps


def _partes(bandas_db, cps, compas_s, ini_s, fin_s, energia, dur):
    """[[segundo, nombre]]: los cambios de parte (novedad de Foote sobre el timbre y el volumen de cada compás) y el
    nombre de cada una por su energía."""
    import numpy as np
    n = int((fin_s - ini_s) / compas_s)
    if n < 2 * PARTE_MIN_COMPASES:
        return [[round(ini_s, 2), "entrada"]]
    F = np.empty((n, bandas_db.shape[1] + 1))
    for k in range(n):
        a = int((ini_s + k * compas_s) * cps)
        b = max(a + 1, int((ini_s + (k + 1) * compas_s) * cps))
        v = bandas_db[a:b].mean(0)
        F[k, 0] = v.mean()                                                # el volumen del compás
        F[k, 1:] = v - v.mean()                                           # y su timbre (la forma del espectro)
    nivel = F[:, 0].copy()
    F = (F - F.mean(0)) / (F.std(0) + 1e-6)
    F[:, 0] *= 2.0                                                        # el volumen pesa como dos bandas
    F /= (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)
    S = F @ F.T
    L = NUCLEO_COMPASES
    g = np.exp(-0.5 * ((np.arange(-L, L) + 0.5) / (0.6 * L)) ** 2)
    signo = np.sign(np.arange(-L, L) + 0.5)
    nucleo = np.outer(g * signo, g * signo)
    Sp = np.pad(S, L, mode="edge")
    nov = np.array([(Sp[k:k + 2 * L, k:k + 2 * L] * nucleo).sum() for k in range(n)])
    nov[:PARTE_MIN_COMPASES] = nov[n - PARTE_MIN_COMPASES + 1:] = 0
    umbral = nov.mean() + 0.5 * nov.std()
    cand = sorted((k for k in range(1, n - 1) if nov[k] >= umbral and nov[k] == nov[max(0, k - 3):k + 4].max()),
                  key=lambda k: -nov[k])
    cortes = []
    for k in cand:                                                        # los más claros primero, sin amontonar
        if all(abs(k - c) >= PARTE_MIN_COMPASES for c in cortes):
            cortes.append(k)
    cortes = [0] + sorted(cortes) + [n]
    tramos = [(a, b) for a, b in zip(cortes, cortes[1:])]

    def e_de(a, b):                                                       # energía 0-1 de esos compases
        i = int((ini_s + a * compas_s) / PASO_S)
        j = max(i + 1, int((ini_s + b * compas_s) / PASO_S))
        return float(np.mean(energia[i:j])) / 99.0 if len(energia[i:j]) else 0.0
    es = [e_de(a, b) for a, b in tramos]
    alto = max(es)
    medio = float(np.median(es))
    nombres = []
    for k, (a, b) in enumerate(tramos):
        e = es[k]
        if k == 0 and len(tramos) > 1 and (e < alto - 0.12 or b - a <= 8):
            nombre = "entrada"
        elif k == len(tramos) - 1 and len(tramos) > 2 and (e < es[k - 1] - 0.05 or b - a <= 8) and e < alto - 0.05:
            nombre = "final"
        elif e >= alto - 0.08 and e >= medio:
            nombre = "coro"
        else:
            nombre = "verso"
        nombres.append(nombre)
    for k in range(len(tramos) - 1):                                      # lo que crece hasta un coro: la subida
        a, b = tramos[k]
        if nombres[k] == "verso" and nombres[k + 1] == "coro" and b - a >= 2:
            m = (a + b) // 2
            if nivel[m:b].mean() - nivel[a:m].mean() >= 1.5:
                nombres[k] = "subida"
    out = []
    for (a, _b), nombre in zip(tramos, nombres):
        if out and out[-1][1] == nombre:
            continue
        out.append([round(ini_s + a * compas_s, 2), nombre])
    return out


def _banda_voz(mag_m, f_m):
    """Parte de la energía que cae donde está la voz (300-3400 Hz). No dice si alguien canta: un piano también vive
    ahí (MEDIDO: 0,68-0,91 en los pianos y violines de boda, 0,12-0,58 en las cantadas)."""
    import numpy as np
    pot = mag_m ** 2
    e_t = pot.sum(1) + 1e-12
    vivos = e_t > 0.02 * np.percentile(e_t, 95)
    if not vivos.any():
        return None
    return round(float(pot[vivos][:, (f_m >= 300) & (f_m <= 3400)].sum() / e_t[vivos].sum()), 3)


def _desliza(mag, f, cps):
    """Parte del tiempo en que la nota más fuerte (200-1200 Hz) se mueve menos de un semitono sin quedarse quieta: una
    voz (o un violín, o un saxo) resbala y tiembla; un piano salta de nota en nota."""
    import numpy as np
    sel = np.where((f >= 200) & (f <= 1200))[0]
    if sel.size < 8 or mag.shape[0] < 20:
        return None
    m = mag[:, sel]
    k = m.argmax(1)
    k = np.clip(k, 1, sel.size - 2)
    filas = np.arange(m.shape[0])
    y0, y1, y2 = m[filas, k - 1], m[filas, k], m[filas, k + 1]
    d = y0 - 2 * y1 + y2
    corr = np.where(np.abs(d) > 1e-12, 0.5 * (y0 - y2) / np.where(d == 0, 1, d), 0.0)
    hz = f[sel[0]] + (k + np.clip(corr, -0.5, 0.5)) * (f[1] - f[0])
    claro = y1 > 0.25 * np.percentile(y1, 90)
    cents = 1200 * np.abs(np.log2(hz[1:] / hz[:-1]))
    ok = claro[1:] & claro[:-1]
    if ok.sum() < 20:
        return None
    return round(float(((cents > 12) & (cents < 90) & ok).sum() / float(ok.sum())), 3)


def _letra(voz):
    """«no» / «dudoso» por la medida. MEDIDO (21-dic, 10 canciones cantadas y 26 sin letra que se conocen por el
    nombre): ninguna medida sin modelos separa una voz de un violín, un saxo o un sintetizador (el ritmo de las
    sílabas mide el ritmo de la batería: 0,39-0,65 en las cantadas y 0,40-0,88 en las pistas del programa, que no
    llevan voz; el «centro» de la mezcla tampoco). Lo único que separa algo es `desliza`: en los pianos solos
    es ≤ 0,011 y en las 10 cantadas ≥ 0,021. Así que la medida solo dice «no» cuando suena a piano solo; lo demás queda
    «dudoso», y NUNCA dice «si»."""
    d = (voz or {}).get("desliza")
    return "no" if d is not None and d <= LETRA_NO_DESLIZA else "dudoso"


def _finales(db, ini_s, fin_s):
    """Segundos donde la canción puede terminar: la energía cae FINAL_CAIDA_DB bajo lo de los 6 s de antes y se queda
    abajo FINAL_SOSTIENE_S (una pausa, el final de una parte); el último es su final de verdad."""
    import numpy as np
    out = []
    antes, sost = int(6.0 / PASO_S), max(1, int(FINAL_SOSTIENE_S / PASO_S))
    k = max(antes, int(max(FINAL_DESDE_S, ini_s) / PASO_S))
    tope = min(db.size - sost, int(fin_s / PASO_S) - 2)
    while k < tope:
        ref = float(np.mean(db[k - antes:k - 1]))
        if db[k:k + sost].max() <= ref - FINAL_CAIDA_DB:
            out.append(round(k * PASO_S, 1))
            k += int(8.0 / PASO_S)                                        # el mismo bajón no cuenta dos veces
        else:
            k += 1
    out.append(round(fin_s, 1))
    return out


def medir(ruta):
    """La ficha de una canción, medida ahora (sin caché). {} si no se puede leer."""
    import numpy as np
    x = _leer(ruta)
    if x is None:
        return {}
    mono = x.mean(1)
    dur = mono.size / float(SR)
    lufs, pico, rango = _ebur(ruta)
    out = {"dur": round(dur, 2), "lufs": lufs, "pico": pico, "rango": rango}
    # --- la energía en el tiempo (91)
    db = _curva(mono)
    suena = np.where(db > db.max() - 40.0)[0]
    ini_s = float(suena[0] * PASO_S) if suena.size else 0.0
    fin_s = float(min(dur, (suena[-1] + 1) * PASO_S)) if suena.size else dur
    vivos = db[suena[0]:suena[-1] + 1] if suena.size else db
    bajo, alto = float(np.percentile(vivos, 10)), float(np.percentile(vivos, 97))
    if alto - bajo < 3.0:
        bajo = alto - 3.0
    energia = np.clip((db - bajo) / (alto - bajo), 0.0, 1.0)
    out["energia"] = [int(round(v * 99)) for v in energia]
    out["e_db"] = [round(bajo, 1), round(alto, 1)]
    out["suena"] = [round(ini_s, 2), round(fin_s, 2)]
    # --- el tono (90) y el timbre por bandas (89): un espectro largo
    n, paso = 4096, 1024
    mag = _stft(mono, n, paso)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    cps = SR / float(paso)
    try:
        t = _tono(mag, f)
        if t:
            out["tono"] = [int(t[0]), t[1]]
            out["tono_conf"] = t[2]
    except Exception:
        pass
    # --- el compás (sin modelo: el periodo del flujo espectral × 4) y las partes (89)
    n_m, paso_m = 1024, 256
    mag_m = _stft(mono, n_m, paso_m)
    f_m = np.fft.rfftfreq(n_m, 1.0 / SR)
    cps_m = SR / float(paso_m)
    try:
        lm = np.log1p(100.0 * mag_m / (mag_m.max() + 1e-9))
        flujo = np.maximum(0.0, np.diff(lm, axis=0)).sum(1)
        golpe_s = _periodo(flujo, cps_m)
        out["golpe_s"] = round(golpe_s, 4)
        out["compas_s"] = round(4.0 * golpe_s, 3)
        bordes = (60, 120, 250, 500, 1000, 2000, 3500, 5512)
        pot = mag ** 2
        bandas = np.stack([pot[:, (f >= a) & (f < b)].sum(1) for a, b in zip(bordes, bordes[1:])], axis=1)
        bandas_db = 10 * np.log10(bandas + 1e-9 * bandas.max() + 1e-12)
        out["partes"] = _partes(bandas_db, cps, out["compas_s"], ini_s, fin_s, out["energia"], dur)
    except Exception:
        pass
    # --- la voz (92)
    try:
        voz = {"banda": _banda_voz(mag_m, f_m), "desliza": _desliza(mag, f, cps)}
        out["voz"] = voz
        out["letra"] = _letra(voz)
    except Exception:
        out["letra"] = "dudoso"
    # --- dónde puede terminar (93)
    try:
        out["finales"] = _finales(db, ini_s, fin_s)
    except Exception:
        pass
    return out


# ------------------------------------------------------------------------------------------------ la ficha guardada
def ficha(ruta, medir_si_falta=True):
    """La ficha de la canción (dict; {} si no se puede leer o si no está y medir_si_falta es False). Se mide una vez."""
    try:
        k = _clave(ruta)
    except OSError:
        return {}
    with _cerrojo:
        fs = _cargar()
        if k in fs:
            return fs[k]
    if not medir_si_falta:
        return {}
    try:
        m = medir(ruta)
    except Exception:
        m = {}
    if not m:
        return {}
    with _cerrojo:
        _cargar()[k] = m
        _guardar()
    return m


def fichas(lista, log=None):
    """Mide de una vez las que falten de `lista` (para hacerlo fuera del armado). Devuelve cuántas midió."""
    n = 0
    for r in lista or []:
        try:
            if not ficha(r, medir_si_falta=False) and ficha(r):
                n += 1
        except Exception:
            pass
    if n and log:
        log("Música: %d canciones medidas por primera vez (volumen, tono, partes, finales)." % n)
    return n


# ------------------------------------------------------------------------------------------------ 87 y 88: volumen y pico
def lufs(ruta):
    """La sonoridad integrada de la canción (LUFS) o None."""
    return ficha(ruta).get("lufs") if _mejora(2487) else None


def pico(ruta):
    """El pico real de la canción (dBTP) o None."""
    return ficha(ruta).get("pico") if _mejora(2488) else None


def ganancia_nivelada(ruta, objetivo=OBJ_LUFS):
    """Los dB que mezcla.nivelar le pondrá más o menos a la canción (objetivo − su LUFS entero) o None."""
    v = ficha(ruta).get("lufs")
    return None if v is None else round(objetivo - v, 1)


def baja_pico(ruta, ganancia_db=None, tope=TOPE_PICO):
    """(88) Cuántos dB hay que BAJAR la canción (≥ 0) para que su pico no pase de `tope` dBTP una vez puesta con
    `ganancia_db` (None: la que le dará mezcla.nivelar al llevarla a OBJ_LUFS). 0.0 si ya cabe o si no hay medida."""
    if not _mejora(2488):
        return 0.0
    f = ficha(ruta)
    if f.get("pico") is None:
        return 0.0
    if ganancia_db is None:
        ganancia_db = ganancia_nivelada(ruta)
        if ganancia_db is None:
            return 0.0
    return round(max(0.0, float(f["pico"]) + float(ganancia_db) - tope), 1)


# ------------------------------------------------------------------------------------------------ 89: partes
def partes(ruta):
    """[[segundo, nombre]] (entrada, verso, subida, coro, final) o []."""
    return list(ficha(ruta).get("partes") or []) if _mejora(2489) else []


def parte_en(ruta, t_s):
    """El nombre de la parte que suena en el segundo t_s de la canción, o None."""
    nombre = None
    for t, n in partes(ruta):
        if t <= t_s + 1e-6:
            nombre = n
    return nombre


def cambio_cerca(ruta, t_s, margen_s=4.0):
    """El segundo del cambio de parte más cercano a t_s (a menos de margen_s) o None: ahí cae bien un cambio de
    capítulo."""
    cerca = [t for t, _n in partes(ruta)[1:] if abs(t - t_s) <= margen_s]
    return min(cerca, key=lambda t: abs(t - t_s)) if cerca else None


# ------------------------------------------------------------------------------------------------ 90: tono
def _relativos(a, b):
    """¿Son un mayor y su relativo menor (Do mayor y La menor: las mismas notas)?"""
    (ka, ma), (kb, mb) = a, b
    if ma == mb:
        return False
    mayor, menor = (ka, kb) if ma == "mayor" else (kb, ka)
    return (mayor - menor) % 12 == 3


def tono(ruta):
    """(nota 0-11 con 0 = Do, «mayor» | «menor») o None."""
    if not _mejora(2490):
        return None
    t = ficha(ruta).get("tono")
    return (int(t[0]), t[1]) if t else None


def nombre_tono(t):
    return "%s %s" % (NOTAS[t[0] % 12], t[1]) if t else ""


def _rueda(t):
    """El sitio del tono en el círculo de quintas (0-11), con cada menor en el sitio de su relativo mayor."""
    k = t[0] if t[1] == "mayor" else (t[0] + 3) % 12
    return (k * 7) % 12


def choque(a, b):
    """Qué tan lejos están dos tonos en el círculo de quintas: 0 = el mismo o su relativo, 1 = vecinos (una quinta),
    … 6 = lo más lejos. None si falta alguno."""
    if not a or not b:
        return None
    d = abs(_rueda(a) - _rueda(b)) % 12
    return min(d, 12 - d)


def combinan(a, b):
    """¿Dos tonos se cruzan bien? El mismo, su relativo o uno vecino en el círculo de quintas. Acepta rutas o tonos;
    None si de alguno no se sabe."""
    a = tono(a) if isinstance(a, str) else a
    b = tono(b) if isinstance(b, str) else b
    c = choque(a, b)
    return None if c is None else c <= 1


# ------------------------------------------------------------------------------------------------ 91: energía
def energia(ruta):
    """La curva de energía (0-99, una cada PASO_S) o []."""
    return list(ficha(ruta).get("energia") or []) if _mejora(2491) else []


def energia_en(ruta, desde_s, largo_s):
    """La energía media (0-1) de ese tramo de la canción o None."""
    e = energia(ruta)
    a, b = int(max(0.0, desde_s) / PASO_S), int(max(0.0, desde_s + largo_s) / PASO_S)
    tramo = e[a:max(a + 1, b)]
    return round(sum(tramo) / (99.0 * len(tramo)), 3) if tramo else None


def _tramo(ruta, largo_s, fuerte):
    f = ficha(ruta) if _mejora(2491) else {}
    e = f.get("energia") or []
    a, b = [int(v / PASO_S) for v in (f.get("suena") or [0.0, len(e) * PASO_S])]
    n = max(1, int(largo_s / PASO_S))
    if not e or b - a < n:
        return None
    suma = sum(e[a:a + n])
    mejor, donde = suma, a
    for k in range(a + 1, b - n + 1):
        suma += e[k + n - 1] - e[k - 1]
        if (suma > mejor) if fuerte else (suma < mejor):
            mejor, donde = suma, k
    return round(donde * PASO_S, 1), round(mejor / (99.0 * n), 3)


def tramo_suave(ruta, largo_s):
    """(desde_s, energía media 0-1) del tramo de `largo_s` más SUAVE de la canción (para lo emotivo) o None."""
    return _tramo(ruta, largo_s, False)


def tramo_fuerte(ruta, largo_s):
    """(desde_s, energía media 0-1) del tramo de `largo_s` más FUERTE (para la fiesta) o None."""
    return _tramo(ruta, largo_s, True)


# ------------------------------------------------------------------------------------------------ 92: letra
def letra(ruta):
    """¿Lleva letra? «no» (instrumental: lo dice su nombre —«(PIANO)», «INSTRUMENTAL», «KARAOKE»…— o suena a piano
    solo) o «dudoso» (no se sabe: sin modelos no se distingue una voz de un violín o un sintetizador; quien necesite
    estar seguro, que la trate como cantada). None con la mejora apagada."""
    if not _mejora(2492):
        return None
    if LETRA_NOMBRE_NO.search(os.path.splitext(os.path.basename(ruta or ""))[0]):
        return "no"
    return ficha(ruta).get("letra") or "dudoso"


def instrumental(ruta):
    """True solo si se sabe que no hay letra (bajo una voz original, lo seguro)."""
    return letra(ruta) == "no"


# ------------------------------------------------------------------------------------------------ 93: finales
def finales(ruta):
    """Segundos de la canción donde puede terminar (el último, su final de verdad) o []."""
    return list(ficha(ruta).get("finales") or []) if _mejora(2493) else []


def final_cerca(ruta, t_s, antes_s=6.0, despues_s=2.0):
    """El final natural más cercano a t_s entre t_s − antes_s y t_s + despues_s, o None."""
    cerca = [t for t in finales(ruta) if t_s - antes_s <= t <= t_s + despues_s]
    return min(cerca, key=lambda t: abs(t - t_s)) if cerca else None


# ------------------------------------------------------------------------------------------------ para leer
def texto(ruta):
    """Una línea en español llano con lo que dice la ficha (para los metadatos legibles y los informes)."""
    f = ficha(ruta, medir_si_falta=False)
    if not f:
        return ""
    trozos = []
    if f.get("lufs") is not None:
        trozos.append("%.1f LUFS" % f["lufs"])
    if f.get("pico") is not None:
        trozos.append("pico %+.1f dBTP" % f["pico"])
    if f.get("tono"):
        trozos.append(nombre_tono(f["tono"]))
    lt = letra(ruta)
    if lt:
        trozos.append("sin letra" if lt == "no" else "letra: no se sabe")
    if f.get("partes"):
        trozos.append("%d partes" % len(f["partes"]))
    if f.get("finales"):
        trozos.append("%d finales" % len(f["finales"]))
    return " · ".join(trozos)


if __name__ == "__main__":
    import sys
    for r_ in sys.argv[1:]:
        f_ = ficha(r_)
        print(os.path.basename(r_), "|", texto(r_))
        print("   partes:", f_.get("partes"), "| finales:", f_.get("finales"), "| voz:", f_.get("voz"))

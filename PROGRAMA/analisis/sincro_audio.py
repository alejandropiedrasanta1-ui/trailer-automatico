# -*- coding: utf-8 -*-
"""
sincro_audio.py - (1.9.46, la persona eligio «Sincronizar cámaras por el audio») En un discurso o un baile, la OTRA
cámara del mismo instante (build_trailers._otra_camara) se buscaba por la hora de cada archivo; los relojes de las
cámaras no coinciden al segundo y la boca no iba con la voz. Aquí se compara la forma de onda del sonido de las dos
tomas (la misma sala, el mismo micro o el mismo aplauso) y se corrige el instante: lo que hace «Auto Align Clips por
forma de onda» de DaVinci, pero antes de armar, sin mover nada en la línea.

ajustar(ruta_a, t_a, ruta_b, t_b, largo) -> el segundo de ruta_b que suena igual que t_a en ruta_a (o None si no hay
un parecido claro). Cache en DATOS/analisis/sincro.json (cada par se mide una vez).
"""
import json
import os
import subprocess
import threading

import rutas

HZ = 4000                    # basta para voz y aplausos; rapido de leer
MARGEN_S = 5.0               # cuanto puede estar corrido el reloj de una camara respecto de la otra
VENTANA_S = 8.0              # cuanto sonido se compara
PARECIDO_MIN = 0.35          # correlacion normalizada minima para fiarse
_CACHE = {"d": None}
_CANDADO = threading.Lock()


def _ruta_cache():
    return os.path.join(rutas.ANALISIS, "sincro.json")


def _cache():
    if _CACHE["d"] is None:
        try:
            with open(_ruta_cache(), encoding="utf-8") as f:
                _CACHE["d"] = json.load(f)
        except Exception:
            _CACHE["d"] = {}
    return _CACHE["d"]


def _guardar():
    # (17-dic, auditoría) con un temporal: escrito directo, un corte a la mitad dejaba el archivo roto y la lectura se
    # quedaba con {} (se volvía a medir todo y se pisaba lo de antes)
    tmp = "%s.%d.tmp" % (_ruta_cache(), os.getpid())
    try:
        os.makedirs(os.path.dirname(_ruta_cache()), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_CACHE["d"] or {}, f)
        os.replace(tmp, _ruta_cache())
    except OSError:
        pass
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _audio(ruta, ini, dur):
    """Muestras mono a HZ (numpy float32) de [ini, ini + dur], o None."""
    import numpy as np
    # (22-dic) aresample: en muchos videos de celular el sonido empieza 0,08-0,17 s después que la imagen (MEDIDO: 22 de
    # 50 tomas) y lo leído desde el principio de la toma salía corrido: la otra cámara, hasta 5 cuadros fuera de la boca
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % max(0.0, ini), "-t", "%.3f" % dur, "-i", ruta, "-vn",
                        "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", str(HZ), "-f", "f32le", "-"],
                       capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA)
    a = np.frombuffer(r.stdout, np.float32).copy()
    mudo = int(np.argmax(np.abs(a) > 1e-5)) if len(a) else 0
    if 0 < mudo < HZ // 2 and len(a) > 2 * mudo:
        a[:mudo] = a[mudo:2 * mudo]      # ese rato mudo, al nivel de lo que sigue: un silencio así estropea el parecido
    return a if len(a) > HZ else None


def _envolvente(a):
    """La envolvente del sonido (cada 10 ms): compara voz, aplausos y musica aunque cada micro suene distinto."""
    import numpy as np
    paso = HZ // 100
    n = len(a) // paso
    e = np.sqrt((a[:n * paso].reshape(n, paso) ** 2).mean(axis=1) + 1e-12)
    e = np.log(e)
    return (e - e.mean()) / (e.std() + 1e-9)


def ajustar(ruta_a, t_a, ruta_b, t_b, largo=VENTANA_S):
    """El instante de ruta_b que corresponde a t_a de ruta_a, buscando ±MARGEN_S alrededor de t_b (la hora del
    archivo). None si no se parecen lo bastante (cada camara oye otra cosa) o falta audio."""
    largo = max(2.0, min(VENTANA_S, float(largo)))
    clave = "%s|%.2f|%s|%.2f|%.1f" % (ruta_a, t_a, ruta_b, t_b, largo)
    with _CANDADO:
        c = _cache()
        if clave in c:
            return c[clave]
    resultado = None
    try:
        import numpy as np
        a = _audio(ruta_a, t_a, largo)
        ini_b = max(0.0, t_b - MARGEN_S)
        b = _audio(ruta_b, ini_b, largo + (t_b - ini_b) + MARGEN_S)
        if a is not None and b is not None:
            ea, eb = _envolvente(a), _envolvente(b)
            if len(eb) > len(ea) >= 100:
                n = len(ea)
                # correlacion normalizada de ea contra cada ventana de eb (paso de 10 ms)
                acum = np.concatenate([[0.0], np.cumsum(eb)])
                acum2 = np.concatenate([[0.0], np.cumsum(eb * eb)])
                suma = acum[n:] - acum[:-n]
                suma2 = acum2[n:] - acum2[:-n]
                var = np.maximum(suma2 / n - (suma / n) ** 2, 1e-9)
                prod = np.correlate(eb, ea, mode="valid") / n
                corr = (prod - (suma / n) * ea.mean()) / (np.sqrt(var) * (ea.std() + 1e-9))
                k = int(np.argmax(corr))
                if float(corr[k]) >= PARECIDO_MIN:
                    resultado = round(ini_b + k / 100.0, 2)
    except Exception:
        resultado = None
    with _CANDADO:
        _cache()[clave] = resultado
        _guardar()
    return resultado

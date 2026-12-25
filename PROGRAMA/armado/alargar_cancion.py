"""alargar_cancion.py - (2-dic) La canción de una plantilla que viene CORTADA (TikTok deja ~1 min) se alarga con ELLA
MISMA hasta que acaba el video: se repite una frase entera de sus propios compases, empalmada en un compás que suena
igual, y acaba con su final y un fundido.

La persona (2-dic): «el error de la música de la plantilla 3, corrígelo para siempre… abarca la canción hasta que el
proyecto termine; no pongas otra canción: si la plantilla tiene esa canción, simplemente la rellenas con esa canción».
Antes (1.9.47) seguían canciones del programa. Si la persona deja la canción original completa en la carpeta de la
plantilla, esa manda (plantilla_ref.cancion_completa); si no, esta.

    alargar(musica, hasta, objetivo, salida, log) -> ruta del WAV o None

Cómo: los compases los da musica_ia (Beat This!); cada compás se describe por su espectro mel (16 trozos por compás) y
se busca el par (i, j) de compases que más se parecen con j - i = una frase (4, 8, 12 o 16 compases) lo más tarde posible
en lo que suena; se toca [0, j), luego [i, j) las veces que hagan falta y al final [j, fin): el cambio cae justo antes de
un golpe de compás, con un cruce de 40 ms (sin clic). WAV de 48 kHz estéreo."""
import os
import subprocess
import wave

import rutas

SR = 48000
CRUCE_S = 0.04                    # cruce de cada empalme (sin clic)
ANTES_DEL_GOLPE_S = 0.02          # el empalme, justo antes del golpe del compás
FUNDIDO_S = 2.5                   # el final: la canción se apaga así al acabar el video
FRASES = (16, 12, 8, 4)           # largo de lo que se repite, en compases (de más a menos musical)
PARECIDO_MIN = 0.80


def _audio(ruta, hasta):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-t", "%.3f" % hasta, "-i", ruta, "-ac", "2", "-ar", str(SR), "-f",
                        "s16le", "-"], capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA)
    y = np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768.0
    return y.reshape(-1, 2)


def _rasgos(ruta, compases, hasta):
    """Un vector por compás: el mel (de musica_ia) de ese compás en 16 trozos, normalizado."""
    import numpy as np
    import musica_ia
    esp = musica_ia.espectro(musica_ia._audio(ruta, 0.0, hasta))       # (cuadros, 128) a musica_ia.FPS
    fps = float(musica_ia.FPS)
    out = []
    for a, b in zip(compases[:-1], compases[1:]):
        ia, ib = int(a * fps), max(int(a * fps) + 2, int(b * fps))
        trozo = esp[ia:ib]
        if len(trozo) < 2:
            out.append(None)
            continue
        idx = np.linspace(0, len(trozo) - 1, 16).astype(int)
        v = trozo[idx].reshape(-1)
        v = v - v.mean()
        out.append(v / (np.linalg.norm(v) + 1e-9))
    return out


VENTANA_GOLPES = 8                # se comparan 8 golpes desde cada punto
CRUCE_GOLPES = 2                  # el cruce de cada vuelta: 2 golpes, a tempo
BUCLE_MIN_GOLPES = 24             # lo que se repite: al menos 24 golpes (~10 s)
PESO_LARGO = 0.35                 # cuánto se prefiere un bucle largo (menos repetitivo) frente a un empalme más igual


def _golpes_rasgos(ruta, golpes, hasta):
    """Un vector por golpe: el mel medio (musica_ia) de ese golpe, centrado y normalizado."""
    import numpy as np
    import musica_ia
    esp = musica_ia.espectro(musica_ia._audio(ruta, 0.0, hasta))
    fps = float(musica_ia.FPS)
    b = []
    for a, z in zip(golpes[:-1], golpes[1:]):
        ia = int(a * fps)
        b.append(esp[ia:max(ia + 1, int(z * fps))].mean(0))
    b = np.array(b)
    b = b - b.mean(1, keepdims=True)
    return b / (np.linalg.norm(b, axis=1, keepdims=True) + 1e-9)


def _empalme_por_golpes(rasgos, golpes, partes):
    """(i, j, parecido): al llegar al golpe j se vuelve al golpe i. i, al empezar una parte de la canción (o cualquier
    golpe de sus primeros 2/3); j, en el último sexto de lo que suena. Gana parecido + PESO_LARGO x largo relativo."""
    import numpy as np
    n = len(rasgos)
    w = VENTANA_GOLPES
    if n < BUCLE_MIN_GOLPES + 2 * w:
        return None
    inicios = {int(np.argmin(np.abs(np.array(golpes) - p[0]))) for p in partes or []}
    candidatos_i = sorted(inicios | set(range(0, 2 * n // 3)))
    mejor = None
    for j in range(n - w, n - max(w, n // 6) - 1, -1):
        for i in candidatos_i:
            if j - i < BUCLE_MIN_GOLPES or i + w > n:
                continue
            p = float(np.mean([rasgos[i + k] @ rasgos[j + k] for k in range(w)]))
            puntos = p + PESO_LARGO * (j - i) / float(n) + (0.03 if i in inicios else 0.0)
            if mejor is None or puntos > mejor[3]:
                mejor = (i, j, p, puntos)
    return mejor[:3] if mejor else None


def _mejor_empalme(rasgos, ultimo):
    """(i, j, parecido): repetir los compases [i, j) y volver de j a i. j lo más tarde posible (hasta «ultimo»)."""
    mejor = None
    for frase in FRASES:
        for j in range(ultimo, frase, -1):
            i = j - frase
            if j + 1 >= len(rasgos) or rasgos[i] is None or rasgos[j] is None:
                continue
            # lo que suena desde j (lo que se deja) contra lo que suena desde i (por donde se vuelve): 2 compases
            p = float(rasgos[i] @ rasgos[j])
            if rasgos[i + 1] is not None and rasgos[j + 1] is not None:
                p = 0.5 * (p + float(rasgos[i + 1] @ rasgos[j + 1]))
            puntos = p + 0.002 * j                    # a igual parecido, el más tardío (más canción antes del bucle)
            if mejor is None or puntos > mejor[3]:
                mejor = (i, j, p, puntos)
        if mejor and mejor[2] >= PARECIDO_MIN:
            break                                     # la frase más larga que empalma bien
    return mejor[:3] if mejor else None


def alargar(musica, hasta, objetivo, salida, log=print):
    """La canción de «musica» (suena hasta el segundo «hasta») alargada a «objetivo» segundos en «salida» (WAV)."""
    import numpy as np
    import musica_ia
    if not musica_ia.disponible():
        return None
    r = musica_ia.analizar(musica, 0.0, hasta)
    # (2-dic, MEDIDO en la HORIZONTAL 3: los compases de la IA salían a 1,14 y a 2,28 s mezclados) se empalma por
    # GOLPES, que sí son parejos (0,38 s ± 0,04)
    golpes = [g for g in (r or {}).get("golpes") or [] if g < hasta - 0.3]
    if len(golpes) < 40:
        log("Aviso: la música de la plantilla tiene muy pocos golpes para alargarla (%d)." % len(golpes))
        return None
    y = _audio(musica, hasta)
    rasgos = _golpes_rasgos(musica, golpes, hasta)
    emp = _empalme_por_golpes(rasgos, golpes, (r or {}).get("partes"))
    if not emp:
        return None
    i, j, parecido = emp
    corte = lambda t: max(0, int((t - ANTES_DEL_GOLPE_S) * SR))
    a_i, a_j = corte(golpes[i]), corte(golpes[j])
    bucle = y[a_i:a_j]
    final = y[a_j:]
    n_obj = int(objetivo * SR)
    cruce = max(int(CRUCE_S * SR), int((golpes[min(j + CRUCE_GOLPES, len(golpes) - 1)] - golpes[j]) * SR))
    sube = np.sqrt(np.linspace(0.0, 1.0, cruce))[:, None]
    baja = np.sqrt(np.linspace(1.0, 0.0, cruce))[:, None]

    def pegar(a, b):
        if len(a) < cruce or len(b) < cruce:
            return np.concatenate([a, b])
        medio = a[-cruce:] * baja + b[:cruce] * sube
        return np.concatenate([a[:-cruce], medio, b[cruce:]])

    out = y[:a_j]
    vueltas = 0
    while len(out) + len(final) < n_obj and vueltas < 200:
        out = pegar(out, bucle)
        vueltas += 1
    out = pegar(out, final)
    out = out[:n_obj] if len(out) >= n_obj else np.concatenate([out, np.zeros((n_obj - len(out), 2), np.float32)])
    f = min(int(FUNDIDO_S * SR), len(out))
    out[-f:] *= np.linspace(1.0, 0.0, f)[:, None] ** 2
    os.makedirs(os.path.dirname(salida) or ".", exist_ok=True)
    tmp = salida + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(out, -1.0, 1.0) * 32767).astype(np.int16).tobytes())
    rutas.reemplazar(tmp, salida)
    log("Música de la plantilla alargada con ella misma: de %.0f s a %.0f s (vuelve del segundo %.1f al %.1f: repite "
        "%.1f s, %d veces; cruce de %.2f s a tempo; parecido %.2f)." % (
            hasta, objetivo, golpes[j], golpes[i], (a_j - a_i) / SR, vueltas, cruce / float(SR), parecido))
    return salida

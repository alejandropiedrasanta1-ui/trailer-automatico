# -*- coding: utf-8 -*-
"""brillo_afinado.py - (30-dic, mejora 3302; la persona: «mejor los SFX») El destello de campanitas (XV_BRILLO), en el tono de la canción que suena.

MEDIDO en el video de 30 min de la boda 62: el mismo archivo seis veces, siempre con las notas La-Do-Mi-Sol, encima de canciones que están en otro tono:
sonaba igual cada vez y desafinaba. Aquí cada destello se hace al momento (0,05 s, sin grabaciones de nadie) con las notas de la canción —la
fundamental, la tercera, la quinta y la sexta o la séptima— y con otro reparto que el de antes. Mismo largo y misma fuerza que el de siempre."""
import os
import wave

import rutas

FS, DURA_S, NIVEL = 48000, 3.2, 10 ** (-9.0 / 20.0)
MAYOR, MENOR = (0, 4, 7, 9), (0, 3, 7, 10)          # con la sexta o con la séptima: nunca chocan con el acorde
GRAVE, AGUDO = 1650.0, 6400.0
VARIAS = 5                                           # repartos distintos por tono


def notas(tono):
    """Las frecuencias del destello en ese tono (nota 0-11 con 0 = Do, «mayor» | «menor»), entre GRAVE y AGUDO."""
    n, modo = tono
    out = []
    for octava in range(4, 9):
        for i in (MENOR if modo == "menor" else MAYOR):
            f = 440.0 * 2 ** ((12 * (octava - 4) + (int(n) % 12) - 9 + i) / 12.0)
            if GRAVE <= f <= AGUDO:
                out.append(f)
    return sorted(out)


def hacer(tono, cual):
    """El sonido, [2 x muestras] de -1 a 1."""
    import numpy as np
    rng = np.random.default_rng(1000 * (int(tono[0]) % 12) + 100 * (tono[1] == "menor") + cual)
    t = np.arange(int(DURA_S * FS)) / float(FS)
    fs, izq, der = notas(tono), np.zeros(len(t)), np.zeros(len(t))
    for _k in range(34):
        ini = rng.uniform(0.0, 1.9) ** 1.25
        f = fs[rng.integers(0, len(fs))]
        i = int(ini * FS)
        d = t[:len(t) - i]
        amp = rng.uniform(0.25, 1.0) * np.exp(-ini / 1.6)
        nota = np.sin(2 * np.pi * f * d) * np.exp(-d / rng.uniform(0.18, 0.5)) * amp
        pan = rng.uniform(0.15, 0.85)
        izq[i:] += nota * (1.0 - pan)
        der[i:] += nota * pan
    x = np.stack([izq, der]) * np.minimum(1.0, (t[-1] - t) / 0.4)
    return x * NIVEL / max(1e-9, float(np.abs(x).max()))


def archivo(tono, cual):
    """La ruta del destello ya hecho (se hace una vez), o None."""
    import numpy as np
    d = os.path.join(rutas.DATOS, "sfx_afinados")
    r = os.path.join(d, "XV_BRILLO %d%s %d.wav" % (int(tono[0]) % 12, "m" if tono[1] == "menor" else "M", cual % VARIAS))
    if not os.path.isfile(r):
        os.makedirs(d, exist_ok=True)
        x = (np.clip(hacer(tono, cual % VARIAS), -1, 1).T * 32767).astype("<i2")
        with wave.open(r + ".tmp", "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(FS)
            w.writeframes(x.tobytes())
        os.replace(r + ".tmp", r)
    return r


def _cancion_en(canciones, a, b):
    """La canción que suena bajo el destello; si no hay, la que entra justo después (el del título)."""
    toca = [(min(b, y) - max(a, x), r) for x, y, r in canciones if x < b and y > a]
    if toca:
        return max(toca)[1]
    luego = [(x - b, r) for x, _y, r in canciones if x >= b]
    return min(luego)[1] if luego else None


def afinar(tl, mp, fps, tono_de=None, log=print):
    """Cambia cada XV_BRILLO de la línea por el suyo: mismo sitio, largo, volumen y fundidos. -> cuántos. Los de una canción sin tono sabido se quedan."""
    if not rutas.mejora(3302):
        return 0
    if tono_de is None:
        import musica_ficha
        tono_de = musica_ficha.tono
    canciones, brillos = [], []
    for t in range(1, int(tl.GetTrackCount("audio") or 0) + 1):
        de_musica = (tl.GetTrackName("audio", t) or "").upper().startswith("MUSICA")
        for x in tl.GetItemListInTrack("audio", t) or []:
            if de_musica and x.GetMediaPoolItem() is not None:
                canciones.append((x.GetStart(), x.GetEnd(), x.GetMediaPoolItem().GetClipProperty("File Path") or ""))
            elif (x.GetName() or "").upper().startswith("XV_BRILLO"):
                brillos.append((x.GetStart(), t, x))
    n, hechos, medios = 0, {}, {}
    for ini, t, x in sorted(brillos, key=lambda b: b[0]):
        try:
            cancion = _cancion_en(canciones, ini, x.GetEnd())
            tono = tono_de(cancion) if cancion and os.path.isfile(cancion) else None
            if not tono:
                continue
            k = hechos[tono] = hechos.get(tono, -1) + 1
            r = archivo(tono, k)
            if r not in medios:
                medios[r] = (mp.ImportMedia([r]) or [None])[0]
            if medios[r] is None:
                continue
            largo, vol, fades = x.GetEnd() - ini, x.GetProperty("AudioVolume"), x.GetFades() or {}
            tl.SetTrackLock("audio", t, False)
            if not tl.DeleteClips([x], False):
                continue
            tope = int(DURA_S * fps)
            y = (mp.AppendToTimeline([{"mediaPoolItem": medios[r], "startFrame": 0, "endFrame": max(2, min(largo, tope)) - 1, "mediaType": 2,
                                       "trackIndex": t, "recordFrame": ini}]) or [None])[0]
            if y is None:
                continue
            if vol is not None:
                y.SetProperty("AudioVolume", vol)
            y.SetFades({"FadeIn": int(fades.get("FadeIn", 0)), "FadeOut": int(fades.get("FadeOut", 0))})
            n += 1
        except Exception:
            continue                                  # (se queda el de siempre)
    if n and log:
        log("Destellos: %d afinados con su canción y ninguno igual al de antes." % n)
    return n

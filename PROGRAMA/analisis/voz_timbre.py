# -*- coding: utf-8 -*-
"""
voz_timbre.py - (27-dic, mejoras 3140 y 3141; la persona: «mejora la calidad de audio de las voces») El timbre de la voz ya limpia. Voice
Isolator quita la música y RE-USE el eco, pero quien se grabó apagado, retumbón o nasal se queda así. Aquí, sin IA (solo numpy y ffmpeg) y
siempre igual:

  1. el clic de la cámara de fotos (clics, 3141): suena junto a la de video, más fuerte que quien bendice, y su pico no dejaba subir la voz;
  2. quién habla (personas): en una misma toma, el novio lejos y el sacerdote en su micrófono no necesitan lo mismo (MEDIDO en la boda 62:
     8 dB de diferencia en lo grave y 7 en lo claro). Los ratos que suenan parecido, juntos, y de una persona a otra se pasa en la pausa;
  3. a cada una, lo que le falta o le sobra frente al habla natural (curva), por tercios de octava: 7 dB como mucho y nada si ya está bien;
  4. las sílabas y los finales de frase que se pierden, más cerca de lo fuerte (parejo, unos 2 a 1), sin subir lo que suena entre palabras;
  5. las eses, solo las que pinchan (eses);
  6. sale al MISMO volumen (LUFS) y sin picos más altos que al entrar: mezcla.py cuenta con eso. Donde la gente aplaude no se toca nada.
MEDIDO en 17 voces reales, a igual volumen: lo que se apartan del habla natural baja de 3,8 a 2,5 dB; lo que sube y baja dentro de una frase, de
11,4 a 9; en un celular y con la canción debajo se entiende más (índice SII, de 43 a 54 sobre 100); las eses, el eco del final de cada frase y lo
de entre palabras quedan como estaban; y la huella de la voz (WavLM) es la misma (0,99). De 1 a 2 s por minuto de voz.

    hacer(ffmpeg, wav limpio, wav que sale, dejan)      dejan: [[a, b]] segundos del wav donde se dejaron los aplausos
"""
import subprocess

import numpy as np

from voz_archivo import PICO_DB, PISO_DB, SIN_VENTANA, VOZ_DB, guardar, habla_db

SR, PASO, VENTANA = 48000, 960, 4096             # se decide cada 20 ms, mirando 85
TAPS, FFT = 8192, 32768
HZ = 1000.0 * 2.0 ** (np.arange(-12, 13) / 3.0)  # de 63 Hz a 16 kHz, por tercios de octava
# el habla natural: Byrne y otros, 1994 (12 idiomas), en dB; hombres y mujeres
HOMBRE = np.array([38.6, 43.5, 54.4, 57.7, 56.8, 58.2, 59.7, 60.0, 62.4, 62.6, 60.6, 55.7, 53.1, 53.7, 52.3, 48.7, 48.9, 47.2, 46.0, 44.3,
                   43.6, 42.4, 41.7, 38.7, 39.2])
MUJER = np.array([37.0, 36.0, 37.5, 40.1, 53.4, 62.2, 60.9, 58.1, 61.7, 61.7, 60.4, 58.0, 54.3, 52.3, 51.7, 48.8, 47.3, 46.7, 45.3, 44.6,
                  45.2, 44.9, 45.0, 42.8, 41.5])
# y para que se entienda sobre una canción y en un celular: algo menos de barro (200-400 Hz) y algo más de presencia (1,6-5 kHz)
SOBRE = np.interp(np.log2(HZ), np.log2([160, 250, 400, 800, 1600, 2500, 4000, 6300]), [0.0, -1.0, -1.0, 0.0, 1.0, 2.0, 2.0, 0.0])
ZONA = (HZ > 90) & (HZ < 9000)                   # donde se reconoce a quien habla

CALLA_DB, CALLA_MAX_DB, RUIDO_DB = 22.0, 30.0, 8.0   # tan por debajo de lo fuerte ya no es voz; más, si el fondo queda aún más abajo
PAUSA_S, RATO_S = 0.3, 6.0
DISTINTAS, CAMBIO = 100.0, 50.0                  # s·dB²: lo que se tienen que diferenciar dos personas, y lo que cuesta pasar de una a otra
LIBRE_DB, LIBRE_GRAVE_DB = 2.0, 3.5              # cada voz es como es: solo se corrige lo que se sale de esto
VECINOS = (0.15, 0.7, 0.15)
SUBE_DB, BAJA_DB, SUBE_AGUDO_DB = 6.0, 7.0, 2.0  # lo de más de 9 kHz sube menos: ahí hay más siseo que voz
POCO_S = 3.0                                     # con menos voz que esto, su curva se fía más de la de toda la toma
PAREJO, PAREJO_TOPE_DB, PAREJO_LIBRE_DB = 0.55, 7.0, 1.0
COLA_DB = (-16.0, -10.0)                         # tan por debajo de lo dicho ya es el eco o el lugar: se queda como estaba (de la segunda a la primera)
ESE_DB, ESE_FUERZA, ESE_BAJA_DB = -12.0, 0.8, 8.0    # una ese, como mucho a esto de lo que se dice (como en una voz bien grabada)
CLIC_DB, CLIC_MS = 12.0, 6.0                     # un clic: esto más fuerte que lo de 20 ms alrededor, y así de corto a cada lado


def _db(p):
    return 10.0 * np.log10(np.asarray(p, np.float64) + 1e-12)


def _suave(v, n):
    """v, con un promedio en forma de campana de n pasos, centrado (nada se adelanta ni se atrasa)."""
    w = np.hanning(n + 2)[1:-1]
    return np.convolve(np.pad(v, (n // 2, n - 1 - n // 2), mode="edge"), w / w.sum(), mode="valid")


def _por(x, v, paso=PASO):
    """x por v, que trae un valor cada «paso» muestras: de uno al siguiente, sin saltos."""
    v = np.pad(np.asarray(v, np.float32), (1, 2), mode="edge")
    g = v[:-1, None] + np.diff(v)[:, None] * ((np.arange(paso, dtype=np.float32) + 0.5) / paso)
    return x * g.ravel()[paso // 2:paso // 2 + x.shape[1]]


def _energia(x, paso=PASO):
    """La energía media de cada 20 ms, los dos lados juntos."""
    n = x.shape[1] // paso
    q = x[:, :n * paso].reshape(len(x), n, paso)
    return np.einsum("ijk,ijk->j", q, q, dtype=np.float64) / (len(x) * paso)


_BINES = np.fft.rfftfreq(TAPS, 1.0 / SR)


def _pasa(x, g):
    """x con la ganancia g de cada frecuencia (_BINES), sin mover nada en el tiempo."""
    n, lado, paso = x.shape[1], TAPS // 2, FFT - TAPS
    h = np.fft.rfft(np.roll(np.fft.irfft(g, TAPS), lado) * np.hanning(TAPS + 1)[:-1], FFT).astype(np.complex64)
    y = np.zeros((len(x), n + FFT), np.float32)
    for i in range(0, n, paso):
        y[:, i:i + FFT] += np.fft.irfft(np.fft.rfft(x[:, i:i + paso], FFT) * h, FFT)
    return y[:, lado:lado + n]


def _peso_k():
    """Cuánto pesa cada frecuencia en los LUFS (ITU-R BS.1770: sus dos filtros, a 48 kHz)."""
    z = np.exp(-2j * np.pi * _BINES / SR)
    a = np.polyval([1.19839281085285, -2.69169618940638, 1.53512485958697], z) / np.polyval([0.73248077421585, -1.69065929318241, 1.0], z)
    return np.abs(a * np.polyval([1.0, -2.0, 1.0], z) / np.polyval([0.99007225036621, -1.99004745483398, 1.0], z))


def _lufs(e):
    """LUFS integrados, de la energía ya pesada de cada 20 ms (los dos lados juntos)."""
    c = np.concatenate([[0.0], np.cumsum(e * 2.0)])
    z = (c[20:] - c[:-20])[::5] / 20.0
    z = z[z > 10 ** (-69.309 / 10)]
    z = z[z > z.mean() * 0.1] if len(z) else z
    return -0.691 + float(_db(z.mean())) if len(z) else -120.0


def _espectro(m):
    """Cada 20 ms: la energía de cada tercio de octava y el tono de la voz (Hz; 0 si no lo hay). m: un solo canal."""
    hz = np.fft.rfftfreq(VENTANA, 1.0 / SR)
    peso = np.clip(np.minimum(hz + hz[1] / 2, HZ[:, None] * 2 ** (1 / 6)) - np.maximum(hz - hz[1] / 2, HZ[:, None] * 2 ** (-1 / 6)), 0, None) / hz[1]
    n, w = len(m) // PASO, np.hanning(VENTANA).astype(np.float32)
    f = np.lib.stride_tricks.sliding_window_view(np.pad(m, (VENTANA // 2 - PASO // 2, VENTANA)), VENTANA)[::PASO][:n]
    t, tono = np.zeros((n, len(HZ))), np.zeros(n)
    solo = np.fft.irfft(np.abs(np.fft.rfft(w, VENTANA)[:257]) ** 2, 512)
    a, b = 6000 // 350, 6000 // 70
    for i in range(0, n, 512):
        p = np.abs(np.fft.rfft(f[i:i + 512] * w, axis=1)) ** 2
        t[i:i + 512] = p @ peso.T
        c = np.fft.irfft(p[:, :257], 512, axis=1)[:, :b + 1]                        # hasta 3 kHz: el tono, por cómo se repite
        c = c / (c[:, :1] + 1e-12) / (np.abs(solo[:b + 1]) / solo[0] + 1e-3)
        k = c[:, a:b].argmax(1) + a
        tono[i:i + 512] = np.where(c[np.arange(len(k)), k] > 0.55, 6000.0 / k, 0.0)
    return t, tono


def _donde_habla(db, libre):
    """Los cuadros con voz: lo que no baja de lo fuerte más de 22 dB, o de 30 si el fondo queda más abajo (una frase dicha bajito)."""
    alto, bajo = np.percentile(db[libre], [95, 10])
    return libre & (db > max(-85.0, alto - CALLA_MAX_DB, min(alto - CALLA_DB, bajo + RUIDO_DB)))


def _ratos(voz, db):
    """[(a, b)] en cuadros: lo que se dice entre pausas; lo muy seguido, partido por donde menos suena."""
    idx = np.flatnonzero(voz)
    corte = np.flatnonzero(np.diff(idx) > PAUSA_S * 50)
    pend, out = [(int(idx[i]), int(idx[j]) + 1) for i, j in zip(np.r_[0, corte + 1], np.r_[corte, len(idx) - 1])], []
    while pend:
        a, b = pend.pop()
        if b - a <= RATO_S * 50:
            out.append((a, b))
            continue
        q = (b - a) // 4
        c = a + q + int(_suave(db[a + q:b - q], 5).argmin())
        pend += [(a, c), (c, b)]
    return sorted(out)


def personas(t, tono, voz, db):
    """([(a, b)] en cuadros, de quién es cada uno: 0, 1...): los ratos que suenan parecido, por su timbre y su tono, son de la misma."""
    ratos = _ratos(voz, db)
    dura = np.array([voz[a:b].sum() * 0.02 for a, b in ratos])
    hz = np.array([np.median(q) if len(q) > 5 else 150.0 for q in (tono[a:b][(tono[a:b] > 0) & voz[a:b]] for a, b in ratos)])
    d = _db(np.array([t[a:b][voz[a:b]].sum(0) for a, b in ratos]))[:, ZONA]
    d = np.maximum(d, d.max(1, keepdims=True) - 32.0)        # (donde esa voz no llega solo hay ruido, y cambia de un rato a otro)
    cada = np.concatenate([d - d.mean(1, keepdims=True), 36 * np.log2(hz / 150.0)[:, None]], 1)
    rasgo, peso = cada.copy(), dura.copy()
    while len(rasgo) > 1:                                    # cada vez se juntan los dos que menos se diferencian para lo que duran
        d = ((rasgo[:, None] - rasgo[None]) ** 2).sum(-1) / ZONA.sum() * peso[:, None] * peso[None] / (peso[:, None] + peso[None])
        d[np.tril_indices(len(d))] = np.inf
        i, j = np.unravel_index(d.argmin(), d.shape)
        if d[i, j] > DISTINTAS:
            break
        rasgo[i] = (rasgo[i] * peso[i] + rasgo[j] * peso[j]) / (peso[i] + peso[j])
        peso[i] += peso[j]
        rasgo, peso = np.delete(rasgo, j, 0), np.delete(peso, j)
    # y sigue hablando la misma mientras no se note otra cosa: sin esto, dos segundos sueltos cambiaban de timbre a media frase
    cuesta = ((cada[:, None] - rasgo[None]) ** 2).sum(-1) / ZONA.sum() * dura[:, None]
    lleva, viene = cuesta[0], []
    for q in cuesta[1:]:
        otra = lleva.min() + CAMBIO
        viene.append(np.where(lleva <= otra, np.arange(len(lleva)), lleva.argmin()))
        lleva = np.minimum(lleva, otra) + q
    de = [int(lleva.argmin())]
    for v in viene[::-1]:
        de.append(int(v[de[-1]]))
    return ratos, [sorted(set(de)).index(q) for q in de[::-1]]


def curva(p, fondo, hz):
    """Lo que hay que subir o bajar cada tercio de octava (dB) para que suene como el habla natural de una voz en ese tono (hombre hasta
    130 Hz, mujer desde 190). p: la energía de lo dicho; fondo: la de lo que suena entre palabras, que no se sube donde solo está él."""
    m = float(np.clip((hz - 130.0) / 60.0, 0.0, 1.0)) if hz else 0.5

    def junta(q):                                            # en lo grave, entre un armónico y otro no hay nada: no es que falte
        return np.where(HZ < 4.0 * (hz or 150.0), np.convolve(np.pad(q, 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid"), q)
    d = _db(junta(p)) - _db(junta(10 ** ((HOMBRE * (1 - m) + MUJER * m + SOBRE) / 10.0)))
    d -= np.median(d[(HZ > 150) & (HZ < 6000)])
    g = -np.sign(d) * np.maximum(0.0, np.abs(d) - np.where(HZ < 280, LIBRE_GRAVE_DB, LIBRE_DB))
    g = np.convolve(np.pad(g, 1, mode="edge"), VECINOS, mode="valid")
    tope = np.where(HZ > 9000, SUBE_AGUDO_DB, np.where(HZ < max(90.0, 0.8 * hz), 0.0, SUBE_DB))
    return np.clip(g, -BAJA_DB, np.minimum(tope, np.clip((_db(p) - _db(fondo) - 6.0) / 2.0, 0.0, None)))


def _respuesta(g, hz):
    """La curva a cada frecuencia, con un paso alto suave (de 70 a 100 Hz, según el tono de quien habla)."""
    f = np.maximum(_BINES, 1.0)
    corta = float(np.clip(0.55 * hz, 70.0, 100.0)) if hz else 80.0
    return 10 ** (np.interp(np.log2(f), np.log2(HZ), g) / 20.0) / np.sqrt(1.0 + (corta / f) ** 4)


def _sube_de(a, b):
    """De 0 a 1 entre dos frecuencias, sin esquinas."""
    return 0.5 - 0.5 * np.cos(np.pi * np.clip((_BINES - a) / (b - a), 0.0, 1.0))


def clics(x, libre, suena):
    """(x sin los golpes secos, cuántos eran): el disparo de la cámara de fotos y los chasquidos. Dura menos de 12 ms, está 12 dB sobre lo que tiene
    al lado y suena más fuerte que la voz (suena: sus LUFS); una T o una P, pegadas a su vocal, no llegan. Se baja hasta lo de su alrededor:
    lo que se decía en ese instante sigue."""
    paso, lado, corte = SR // 2000, int(CLIC_MS * 2), _sube_de(2000.0, 3000.0)           # cada medio milisegundo

    def celdas(h):
        n = h.shape[1] // paso
        return np.abs(h[:, :n * paso]).reshape(len(h), n, paso).max((0, 2)).astype(np.float64)

    def al_lado(e, i):                                       # lo fuerte de los 20 ms de cada lado, sin contar otros tres picos
        q = np.r_[e[max(0, i - 40):max(0, i - 3)], e[i + 4:i + 41]]
        return float(np.partition(q, -4)[-4]) if len(q) > 40 else np.inf
    agudo = _pasa(x, corte)                                  # se buscan en lo agudo, donde la voz no los tapa
    e = celdas(agudo)
    si = np.append(np.repeat(libre, PASO // paso), np.zeros(PASO // paso, bool))[:len(e)]
    son = [i for i in np.flatnonzero((e > 10 ** (suena / 20.0)) & si)
           if e[i] >= e[max(0, i - 3):i + 4].max() and e[i] > al_lado(e, i) * 10 ** (CLIC_DB / 20.0)]
    if not son:
        return x, 0
    for h in (agudo, _pasa(x, _sube_de(300.0, 700.0) * (1.0 - corte))):                  # lo agudo y lo medio, cada uno hasta lo suyo
        e = celdas(h)
        g = np.ones(len(e))
        for i in son:
            a, b = max(0, i - lado), i + lado + 1
            g[a:b] = np.minimum(g[a:b], al_lado(e, i) / np.maximum(e[a:b], 1e-9))
        g = np.minimum(g, np.minimum(np.append(g[1:], 1.0), np.append(1.0, g[:-1])))
        x = x + _por(h, _suave(g, 3) - 1.0, paso)
    return x, len(son)


def parejo(e, voz, libre):
    """(cuánto subir o bajar cada 20 ms, en dB: lo que se dice, 2 a 1 hacia su volumen; cuánto de cada momento es voz, 0-1). El final de una frase
    sube; el eco que le sigue, no. e: la energía tal como la pesa el oído (una ese ya suena fuerte: que no se tome por algo que se pierde)."""
    d = _db(_suave(e, 7)) - float(_db(e[voz].mean()))
    es = _suave(voz.astype(float), 5) * np.clip((d - COLA_DB[0]) / (COLA_DB[1] - COLA_DB[0]), 0.0, 1.0)
    d = np.sign(d) * np.maximum(0.0, np.abs(d) - PAREJO_LIBRE_DB)
    g = np.clip(-d * PAREJO, -PAREJO_TOPE_DB, PAREJO_TOPE_DB)
    return _suave(np.where(libre, np.where(g > 0, g * es, g), 0.0), 7), es


def eses(y, dice, libre):
    """(y con las eses que pinchan más bajas, cuántos dB baja la que más). dice: a cuánto suena lo que se dice (dB)"""
    paso = PASO // 4                                         # cada 5 ms: una ese dura de 50 a 150
    s = _pasa(y, _sube_de(4000.0, 5000.0) * (1.0 - _sube_de(11000.0, 13000.0)))
    es, ey = (_suave(_energia(q, paso), 5) for q in (s, y))
    pasa = (_db(es) - dice - ESE_DB) * (es > ey * 0.35)
    si = np.append(np.repeat(libre, 4), np.zeros(4, bool))[:len(es)]
    baja = _suave(np.where(si, np.clip(pasa * ESE_FUERZA, 0.0, ESE_BAJA_DB), 0.0), 5)
    return (y + _por(s, 10 ** (-baja / 20.0) - 1.0, paso), float(baja.max())) if baja.max() > 0.5 else (y, 0.0)


def _a_su_volumen(y, era, tope, es, suelta, k):
    """y a los mismos LUFS que antes (era: su energía de cada 20 ms, pesada) y sin picos más altos que «tope». Lo que no es voz -el eco del final de
    una frase, el lugar entre palabras- se queda tan fuerte como estaba. Los aplausos, que no se tocan, no cuentan."""
    si, quiero = suelta > 0.0, _lufs(era[suelta > 0.0])
    e, gana, es = _energia(_pasa(y, k)), 0.0, _suave(es, 5)
    igual = np.maximum(-12.0, _db(_suave(era, 7)) - _db(_suave(e, 7)))                   # lo que dejaría cada momento como estaba
    for _ in range(5):
        g = _suave(gana * es + np.minimum(igual, max(gana, 0.0)) * (1.0 - es), 5) * suelta
        gana = float(np.clip(gana + quiero - _lufs((e * 10 ** (g / 10.0))[si]), -12.0, 12.0))
    y = _por(y, 10 ** (g / 20.0))
    n = y.shape[1] // 48                                     # el pico que se pasa baja solo, con unos milisegundos de aviso
    alto = np.abs(y[:, :n * 48]).reshape(len(y), n, 48).max((0, 2)).astype(np.float64)
    if alto.max() > tope:
        q = np.lib.stride_tricks.sliding_window_view(np.pad(np.minimum(1.0, tope / np.maximum(alto, 1e-9)), 6, mode="edge"), 13).min(1)
        y = _por(y, _suave(q, 9), 48)
    return np.clip(y, -tope, tope), gana


def arreglar(x, dejan=(), clic=True):
    """x: (2, muestras) a 48 kHz, la voz ya limpia -> (la misma con su timbre arreglado, lo que se hizo). (x, {}) si ahí nadie habla."""
    n, k = x.shape[1] // PASO, _peso_k()
    libre = np.ones(n, bool)                                 # donde la gente aplaude no se mira ni se toca
    for a, b in dejan:
        libre[max(0, int((a - 0.4) * 50)):max(0, int((b + 0.4) * 50) + 1)] = False
    if libre.sum() < 50:
        return x, {}
    era, pico = _energia(_pasa(x, k)), float(np.abs(x).max())
    x, son = clics(x, libre, _lufs(era[libre])) if clic else (x, 0)
    db = _db(_energia(x))
    voz = _donde_habla(db, libre)
    if voz.sum() < 50:
        return x, {}
    t, tono = _espectro(x.mean(0))
    ratos, de = personas(t, tono, voz, db)
    calla = libre & (_suave(voz.astype(float), 9) < 1e-6)
    fondo = np.median(t[calla], 0) if calla.sum() > 15 else np.zeros(len(HZ))
    # (3141) voz_archivo.limpio deja a quien habla a VOZ_DB o más, salvo si un pico no deja subir. Si ese pico era un clic, ahora sí se puede
    sube, queda = 0.0, 20 * float(np.log10(np.abs(x).max() + 1e-9))
    if son and calla.any() and pico > 10 ** ((PICO_DB - 0.5) / 20.0) and queda < PICO_DB - 1.0:
        sube = max(0.0, min(VOZ_DB - habla_db(x), PISO_DB - float(np.median(db[calla])), PICO_DB - queda))
        x, era, pico = x * np.float32(10 ** (sube / 20.0)), era * 10 ** (sube / 10.0), 10 ** ((queda + sube) / 20.0)
    toda, habla = t[voz].mean(0), voz.sum() * 0.02
    w = np.zeros((max(de) + 1, n))                           # cuánto suena la curva de cada una en cada momento
    for i, (a, b) in enumerate(ratos):
        w[de[i], (ratos[i - 1][1] + a) // 2 if i else 0:(b + ratos[i + 1][0]) // 2 if i + 1 < len(ratos) else n] = 1.0
    suyo, quienes, suelta = w > 0.5, [], _suave(libre.astype(float), 21)
    w = np.stack([_suave(q, 13) for q in w]) * suelta
    y = _por(x, 1.0 - w.sum(0))
    for q in range(len(w)):
        si = suyo[q] & voz
        s, afina = si.sum() * 0.02, tono[si & (tono > 0)]
        hz = float(np.median(afina)) if len(afina) > 5 else 0.0
        g = (s * curva(t[si].mean(0), fondo, hz) + POCO_S * curva(toda, fondo, hz)) / (s + POCO_S)
        g *= habla / (habla + 2.0)                           # en dos palabras manda lo que dicen, no cómo es su voz
        g *= np.clip((len(afina) / max(1.0, si.sum()) - 0.1) / 0.2, 0.0, 1.0)            # sin tono no es alguien que habla: es ruido
        a, b = max(0, int(np.flatnonzero(w[q])[0]) - 5), int(np.flatnonzero(w[q])[-1]) + 6      # solo por donde habla, con su aire
        a, b = a * PASO, x.shape[1] if b >= n else b * PASO
        y[:, a:b] += _por(_pasa(x[:, a:b], _respuesta(g, hz)), w[q, a // PASO:])
        quienes.append({"s": round(float(s), 1), "hz": round(hz), "curva": [round(float(v), 1) for v in g]})
    e = _energia(_pasa(y, k))
    g, es = parejo(e, voz, libre)
    e = e * 10 ** (g / 10.0)
    y, pincha = eses(_por(y, 10 ** (g / 20.0)), float(_db(e[voz].mean())), libre)
    if clic:                                                 # y los que no se oían y ahora sí
        y, mas = clics(y, libre, _lufs(e[libre]))
        son += mas
    y, gana = _a_su_volumen(y, era, pico, es, suelta, k)
    return y, {"personas": quienes, "clics": son, "eses_db": round(pincha, 1), "ajuste_db": round(gana, 1), "sube_db": round(sube, 1),
               "parejo_db": [round(float(v), 1) for v in np.percentile(g[voz], [5, 95])]}


def hacer(ffmpeg, entra, sale, dejan=(), clic=True):
    """Lee el wav limpio, le arregla el timbre y lo guarda en «sale». Devuelve lo que se hizo."""
    r = subprocess.run([ffmpeg, "-v", "error", "-nostdin", "-i", entra, "-map", "0:a:0", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, creationflags=SIN_VENTANA)
    x = np.frombuffer(r.stdout[:len(r.stdout) // 8 * 8], np.float32).reshape(-1, 2).T.copy()
    if x.shape[1] < SR:
        raise RuntimeError("no se pudo leer la voz limpia")
    y, que = arreglar(x, dejan, clic)
    guardar(ffmpeg, sale, y, SR)
    return que

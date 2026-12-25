# -*- coding: utf-8 -*-
"""
musica_ia.py - (1.9.28, la persona: «aplica todo» de la lista de IAs) Los golpes, los compases y las partes de una
canción con IA, en la CPU y sin PyTorch.

1. GOLPES Y COMPASES  Beat This! (CPJKU, ISMIR 2024, licencia MIT; recursos/modelos/beat_this.onnx, exportado de
   final0.ckpt con el mismo resultado: diferencia 1e-5). Entra el espectrograma mel de 128 bandas a 50 cuadros/s (como
   torchaudio en beat_this.preprocessing, aqui en numpy) por trozos de 30 s; sale la probabilidad de golpe y de inicio de
   compas en cada cuadro; postproceso «minimal» del original (picos > 0,5, el compas al golpe mas cercano).
2. PARTES  sobre los compases: el mel medio de cada compas, la matriz de parecido y la novedad de Foote (nucleo de 8
   compases) -> los cambios de parte (estrofa, coro, puente...); la energia de cada parte dice cual es FUERTE y donde
   esta la SUBIDA (el salto de energia mas grande, el «drop»).

analizar(ruta, src=0, dur=None) -> {"golpes": [s], "compases": [s], "partes": [[ini, fin, energia 0-1]], "subida": s}
o None si no hay modelo. Lo guarda ritmo.py en su cache (datos/analisis/ritmo.json).
"""
import json
import os
import sys
import subprocess

import numpy as np

import rutas

MODELO = "beat_this.onnx"
SR, N_FFT, HOP, N_MELS, F_MIN, F_MAX = 22050, 1024, 441, 128, 30.0, 11000.0     # = beat_this.preprocessing.LogMelSpect
FPS = SR / float(HOP)                     # 50 cuadros por segundo
TROZO, BORDE = 1500, 6                    # = beat_this.inference (chunk_size, border_size, «keep_first»)
NUCLEO_COMPASES = 8                       # partes: nucleo de Foote (compases a cada lado = la mitad)
PARTE_MIN_COMPASES = 4                    # una parte dura al menos esto

HILOS_MAX = 8                             # más hilos no la hacen más rápida (MEDIDO) y se estorban con lo demás

_ses = {}


def _ruta_modelo():
    return os.path.join(rutas.RECURSOS, "modelos", MODELO)


def disponible():
    if os.environ.get("TRAILER_MUSICA_IA") == "0" or not os.path.isfile(_ruta_modelo()):
        return False
    try:
        import onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


def _sesion():
    if "s" not in _ses:
        import onnxruntime as ort
        ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema
        op = ort.SessionOptions()
        op.log_severity_level = 3
        try:
            import rendimiento
            hilos = max(1, int(rendimiento.nucleos_usables()))                       # modo liviano: menos nucleos
            # (9-dic, MEDIDO: dentro de la ventana —el ritmo de una canción nueva se mide de fondo— con todos los núcleos
            # dejaba a la ventana 0,3-1,7 s sin atender) en el proceso de la ventana: la mitad de los núcleos
            qw = sys.modules.get("PySide6.QtWidgets")
            if qw is not None and qw.QApplication.instance() is not None:
                hilos = max(1, hilos // 2)
            # (23-dic, VISTO en el registro de la persona: una canción larga y nueva dejó la preparación 4 min parada
            # aquí; MEDIDO con 58 s de música: 28 hilos girando en vacío 5,2 s; con la cortesía —4 núcleos menos y
            # prioridad baja— 13,8 s y 154 s de procesador; con 8 hilos y sin girar, 1,4-1,8 s) nunca más de
            # HILOS_MAX y sin hilos girando en vacío, tampoco en el trabajo aparte
            op.add_session_config_entry("session.intra_op.allow_spinning", "0")
            op.intra_op_num_threads = min(HILOS_MAX, hilos)
        except Exception:
            pass
        _ses["s"] = ort.InferenceSession(_ruta_modelo(), op, providers=["CPUExecutionProvider"])
    return _ses["s"]


# ------------------------------------------------------------------------------------------- espectrograma mel
def _hz_a_mel(f):
    f = np.asarray(f, np.float64)
    m = f / (200.0 / 3)
    paso = np.log(6.4) / 27.0
    return np.where(f >= 1000.0, 15.0 + np.log(np.maximum(f, 1e-9) / 1000.0) / paso, m)


def _mel_a_hz(m):
    m = np.asarray(m, np.float64)
    paso = np.log(6.4) / 27.0
    return np.where(m >= 15.0, 1000.0 * np.exp(paso * (m - 15.0)), m * (200.0 / 3))


def _banco_mel():
    """= torchaudio.functional.melscale_fbanks(513, 30, 11000, 128, 22050, norm=None, mel_scale="slaney")."""
    todas = np.linspace(0, SR // 2, N_FFT // 2 + 1)
    f_pts = _mel_a_hz(np.linspace(_hz_a_mel(F_MIN), _hz_a_mel(F_MAX), N_MELS + 2))
    f_dif = f_pts[1:] - f_pts[:-1]
    pend = f_pts[None, :] - todas[:, None]
    baja = -pend[:, :-2] / f_dif[:-1]
    sube = pend[:, 2:] / f_dif[1:]
    return np.maximum(0.0, np.minimum(baja, sube)).astype(np.float32)          # 513 x 128


def _audio(ruta, src=0.0, dur=None):
    cmd = ["ffmpeg", "-v", "error"]
    if src:
        cmd += ["-ss", "%.3f" % src]
    cmd += ["-i", ruta]
    if dur:
        cmd += ["-t", "%.3f" % dur]
    cmd += ["-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=900, creationflags=getattr(rutas, "SIN_VENTANA", 0))
    return np.frombuffer(r.stdout, np.float32).copy()


def espectro(y):
    """log(1 + 1000 x mel) como beat_this: STFT centrada (relleno reflejado), ventana Hann periodica, magnitud
    normalizada por la ventana («frame_length»), 128 bandas slaney. -> (cuadros, 128)."""
    if len(y) < N_FFT:
        y = np.pad(y, (0, N_FFT - len(y)))
    y = np.pad(y, (N_FFT // 2, N_FFT // 2), mode="reflect")
    n = 1 + (len(y) - N_FFT) // HOP
    ven = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)).astype(np.float32)
    banco = _banco_mel()
    out = np.empty((n, N_MELS), np.float32)
    marcos = np.lib.stride_tricks.as_strided(y, (n, N_FFT), (y.strides[0] * HOP, y.strides[0]))
    norma = float(np.sqrt((ven ** 2).sum()))
    for a in range(0, n, 4096):                       # por bloques: una cancion de 4 min son 12 000 cuadros
        mag = np.abs(np.fft.rfft(marcos[a:a + 4096] * ven, axis=1)).astype(np.float32) / norma
        out[a:a + 4096] = mag @ banco
    return np.log1p(1000.0 * out)


# --------------------------------------------------------------------------------------------- golpes (IA)
def _predecir(esp):
    """Probabilidad (logits) de golpe y de compas en cada cuadro, por trozos como beat_this.split_predict_aggregate."""
    s = _sesion()
    n = len(esp)
    if n <= TROZO:
        b, d = s.run(None, {"spect": esp[None].astype(np.float32)})
        return b[0], d[0]
    inicios = list(range(-BORDE, n - BORDE, TROZO - 2 * BORDE))
    if n > TROZO - 2 * BORDE:
        inicios[-1] = n - (TROZO - BORDE)
    golpe = np.full(n, -1000.0, np.float32)
    compas = np.full(n, -1000.0, np.float32)
    for ini in reversed(inicios):                     # «keep_first»: lo de los trozos de antes pisa a lo de despues
        trozo = esp[max(ini, 0):min(ini + TROZO, n)]
        izq, der = max(0, -ini), max(0, min(BORDE, ini + TROZO - n))
        if izq or der:
            trozo = np.pad(trozo, ((izq, der), (0, 0)))
        b, d = s.run(None, {"spect": trozo[None].astype(np.float32)})
        b, d = b[0][BORDE:-BORDE], d[0][BORDE:-BORDE]
        a = ini + BORDE
        golpe[a:a + len(b)] = b[:max(0, n - a)]
        compas[a:a + len(d)] = d[:max(0, n - a)]
    return golpe, compas


def _picos(x):
    """Cuadros que son maximo en ±3 y pasan de 0,5 de probabilidad; los pegados se juntan (deduplicate_peaks)."""
    from numpy.lib.stride_tricks import sliding_window_view
    pad = np.pad(x, 3, constant_values=-np.inf)
    maximo = sliding_window_view(pad, 7).max(axis=1)
    cand = np.nonzero((x == maximo) & (x > 0))[0]
    out, p, c = [], None, 0
    for q in cand:
        if p is not None and q - p <= 1:
            c += 1
            p += (q - p) / c
        else:
            if p is not None:
                out.append(p)
            p, c = float(q), 1
    if p is not None:
        out.append(p)
    return np.asarray(out, np.float64)


def _partes(esp, compases, dur):
    """[(ini, fin, energia 0-1)] y el segundo de la subida (o None)."""
    if len(compases) < 2 * PARTE_MIN_COMPASES:
        return [], None
    bordes = [int(round(c * FPS)) for c in compases] + [len(esp)]
    feats, ener = [], []
    for a, b in zip(bordes[:-1], bordes[1:]):
        b = max(b, a + 1)
        m = esp[a:b]
        feats.append(m.mean(axis=0))
        ener.append(float(m.mean()))
    f = np.asarray(feats)
    f = (f - f.mean(axis=0)) / (f.std(axis=0) + 1e-6)
    f /= np.linalg.norm(f, axis=1, keepdims=True) + 1e-9
    sim = f @ f.T
    k = NUCLEO_COMPASES // 2
    g = np.outer(np.r_[-np.ones(k), np.ones(k)], np.r_[-np.ones(k), np.ones(k)])
    g *= np.exp(-0.5 * (np.linspace(-1.5, 1.5, 2 * k)[:, None] ** 2 + np.linspace(-1.5, 1.5, 2 * k)[None, :] ** 2))
    n = len(f)
    simp = np.pad(sim, k, mode="edge")
    nov = np.array([(simp[i:i + 2 * k, i:i + 2 * k] * g).sum() for i in range(n)])
    nov = np.maximum(0, nov)
    cortes = [0]
    for i in np.argsort(-nov):
        if nov[i] <= 0.15 * nov.max() or i < PARTE_MIN_COMPASES or n - i < PARTE_MIN_COMPASES:
            continue
        if all(abs(i - c) >= PARTE_MIN_COMPASES for c in cortes):
            cortes.append(int(i))
    cortes = sorted(cortes) + [n]
    e = np.asarray(ener)
    e = (e - e.min()) / max(1e-6, e.max() - e.min())
    partes = []
    for a, b in zip(cortes[:-1], cortes[1:]):
        fin = compases[b] if b < len(compases) else dur
        partes.append([round(float(compases[a]), 2), round(float(fin), 2), round(float(e[a:b].mean()), 2)])
    subida, salto = None, 0.12
    for p0, p1 in zip(partes[:-1], partes[1:]):
        if p1[2] - p0[2] > salto:
            subida, salto = p1[0], p1[2] - p0[2]
    return partes, subida


ENTERA_MAX_S = 900.0     # s: una canción hasta 15 min se analiza entera una vez; un mix más largo, por tramos


def entera(ruta):
    """(4-dic, la persona: «optimiza todos los pasos»; MEDIDO: la red tarda 4,8 s por canción de 2:30 y en la boda de
    hoy se pasó 10 veces por tramos de las mismas canciones, ~30 s) Golpes y compases de la canción ENTERA (segundos),
    para guardarlos una vez y recortar cada tramo de ahí (tramo). {"larga": True} si dura más de ENTERA_MAX_S."""
    if not disponible():
        return None
    y = _audio(ruta)
    if len(y) < SR:
        return None
    if len(y) / float(SR) > ENTERA_MAX_S:
        return {"larga": True}
    golpe, compas = _predecir(espectro(y))
    tg = _picos(golpe) / FPS
    tc = _picos(compas) / FPS
    if len(tg):
        tc = np.unique([tg[int(np.argmin(np.abs(tg - c)))] for c in tc])
    return {"golpes": [round(float(t), 3) for t in tg], "compases": [round(float(t), 3) for t in tc],
            "dur": round(len(y) / float(SR), 3)}


def tramo(ruta, src, dur, ent):
    """Lo mismo que analizar(ruta, src, dur) pero con los golpes de la canción entera (entera): solo se lee el audio
    del tramo para sus partes (sin la red)."""
    y = _audio(ruta, src, dur)
    if len(y) < SR:
        return None
    d = len(y) / float(SR)
    src = float(src or 0.0)
    tg = [round(t - src, 3) for t in ent.get("golpes") or [] if src <= t < src + d]
    tc = [round(t - src, 3) for t in ent.get("compases") or [] if src <= t < src + d]
    partes, subida = _partes(espectro(y), tc, d)
    return {"golpes": tg, "compases": tc, "partes": partes, "subida": subida}


_HECHOS = {}           # (5-dic, MEDIDO: «Qué entra al video» analizaba la misma canción 17 veces, 24 s) ruta+fecha
# (8-dic, la persona: «lo analizado no se vuelve a analizar, por ley»; VISTO en BODA-19: cada armado volvía a pasar la
# canción de 1 min por la IA en el plan previo, 2-6 s) lo medido también queda en disco, por ruta+tamaño+fecha
GUARDADO = "musica_ia.json"
GUARDADO_V = 1         # al cambiar el modelo o el cálculo se sube: todo se mide otra vez
GUARDADO_MAX = 300
_DISCO = {}


def _disco():
    if "d" not in _DISCO:
        try:
            with open(os.path.join(rutas.ANALISIS, GUARDADO), encoding="utf-8") as f:
                _DISCO["d"] = json.load(f) or {}
        except (OSError, ValueError):
            _DISCO["d"] = {}
    return _DISCO["d"]


def _guardar(clave, r):
    d = _disco()
    d[clave] = r
    for k in list(d)[:max(0, len(d) - GUARDADO_MAX)]:      # lo más viejo, fuera
        d.pop(k, None)
    ruta = os.path.join(rutas.ANALISIS, GUARDADO)
    tmp = "%s.%d.tmp" % (ruta, os.getpid())
    try:
        os.makedirs(rutas.ANALISIS, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, ruta)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass


def analizar(ruta, src=0.0, dur=None):
    try:
        st = os.stat(ruta)
        k = (ruta, st.st_mtime, src, dur)
        kd = "%d|%s|%d|%.0f|%s|%s" % (GUARDADO_V, os.path.normcase(os.path.abspath(ruta)), st.st_size, st.st_mtime,
                                      src, dur)
    except OSError:
        k = kd = None
    if k is not None and k in _HECHOS:
        r = _HECHOS[k]
        return None if r is None else dict(r)
    if kd is not None:
        g = _disco().get(kd)
        if isinstance(g, dict):
            _HECHOS[k] = g
            return dict(g)
    r = _analizar(ruta, src, dur)
    if k is not None:
        if len(_HECHOS) > 64:
            _HECHOS.clear()
        _HECHOS[k] = r
        if r is not None:                  # sin modelo (None) no se guarda: puede llegar después
            _guardar(kd, r)
    return None if r is None else dict(r)


def _analizar(ruta, src=0.0, dur=None):
    if not disponible():
        return None
    y = _audio(ruta, src, dur)
    if len(y) < SR:
        return None
    esp = espectro(y)
    golpe, compas = _predecir(esp)
    tg = _picos(golpe) / FPS
    tc = _picos(compas) / FPS
    if len(tg):
        tc = np.unique([tg[int(np.argmin(np.abs(tg - c)))] for c in tc])
    d = len(y) / float(SR)
    partes, subida = _partes(esp, list(tc), d)
    return {"golpes": [round(float(t), 3) for t in tg], "compases": [round(float(t), 3) for t in tc],
            "partes": partes, "subida": subida}

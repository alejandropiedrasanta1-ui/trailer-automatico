# -*- coding: utf-8 -*-
"""
voz_ligera.py - (25-dic, mejora 3056, EN PRUEBA: apagada y sin su modelo dentro) La voz sola EN EL PROCESADOR, para voz_limpia.py:
donde no hay tarjeta NVIDIA ni DaVinci Studio, nadie más le quita la música y la gente a una voz. Corre dentro del programa (solo
numpy y onnxruntime). Lo que falta: a una voz lejana en una iglesia que retumba (los votos de la boda 62) le quita palabras.

DPDFNet-8 a 48 kHz (Ceva, licencia Apache-2.0; 15 MB, recursos/modelos/voz_ligera). MEDIDO con las 10 voces de texto sabido
puestas sobre el sonido REAL de la boda 62: con la música igual de fuerte la voz queda 10,1 dB por encima de lo demás (sin
limpiar, 2,1 por debajo; Voice Isolator en la tarjeta, 12,9), entre la gente 9,7 y con viento 8,1. Un segundo de voz cuesta
algo más de un segundo de UN núcleo; se reparte entre varios.

    limpiar(tramos, resto_db, ffmpeg, log) -> cuántos salieron (tramos: los de motor_isolator)
"""
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import rutas
import voz_archivo

SR, N, H = 48000, 960, 480              # ventana de 20 ms, paso de 10
RETRASO = 4                             # la red entrega cada cuadro cuatro pasos después
TROZO, PREVIA = 2000, 300               # se parte cada 20 s; cada trozo oye antes 3 s, para llegar con el oído hecho
MODELO = os.path.join(rutas.RECURSOS, "modelos", "voz_ligera", "dpdfnet8_48khz_hr.onnx")
_m, _candado = {}, threading.Lock()


def disponible():
    return os.path.isfile(MODELO)


def _red():
    """(sesión, estado con que empieza)"""
    with _candado:
        if "s" not in _m:
            import numpy as np
            import onnxruntime as ort
            op = ort.SessionOptions()
            op.intra_op_num_threads = op.inter_op_num_threads = 1       # un trozo por núcleo: con dos hilos gasta el doble y
            op.log_severity_level = 3                                    # apenas corre más (MEDIDO)
            s = ort.InferenceSession(MODELO, op, providers=["CPUExecutionProvider"])
            d = s.get_modelmeta().custom_metadata_map
            e = np.zeros(int(d["state_size"]), np.float32)
            a, b = (np.array(d[k].split(","), np.float32) for k in ("erb_norm_init", "spec_norm_init"))
            e[:len(a)], e[len(a):len(a) + len(b)] = a, b
            _m["s"], _m["e"] = s, e
        return _m["s"], _m["e"]


def _ventana():
    import numpy as np
    return np.sin(0.5 * np.pi * np.sin(0.5 * np.pi * (np.arange(N) + 0.5) / H) ** 2).astype(np.float32)


def _trozo(c, i, j):
    """Los cuadros [i, j) de la voz (c: los de la mezcla, con parte real e imaginaria)."""
    import numpy as np
    s, e = _red()
    x, estado = (q.name for q in s.get_inputs())
    sale = [q.name for q in s.get_outputs()]
    out = np.empty((j - i,) + c.shape[1:], np.float32)
    for t in range(max(0, i - PREVIA), j):
        if t % 100 == 0 and rutas.PARAR.is_set():
            raise RuntimeError("cancelado")
        y, e = s.run(sale, {x: c[t][None, None], estado: e})
        if t >= i:
            out[t - i] = y[0, 0]
    return out


def separar(a, reparte=map):
    """a: (muestras,) float32 a 48 kHz -> la voz sola, igual de larga y en su muestra. reparte: el map de un pool."""
    import numpy as np
    n, w = len(a), _ventana()
    y = np.pad(np.concatenate([a, np.zeros(N, np.float32)]), H, mode="reflect")
    t = 1 + (len(y) - N) // H
    f = np.fft.rfft(np.lib.stride_tricks.sliding_window_view(y, N)[::H][:t] * w, axis=1)
    c = np.stack([f.real, f.imag], -1).astype(np.float32)
    partes = [(i, min(t, i + TROZO)) for i in range(0, t, TROZO)]
    v = np.concatenate(list(reparte(lambda p: _trozo(c, *p), partes)))
    z = np.fft.irfft(v[..., 0] + 1j * v[..., 1], N, axis=1) * w          # w² suma 1 con la mitad pisada: no hay que dividir
    s = np.zeros(N + (t - 1) * H)
    for k in (0, 1):
        q = z[k::2].reshape(-1)
        s[k * H:k * H + len(q)] += q
    s = s[H + RETRASO * H:][:n]
    return np.pad(s, (0, n - len(s))).astype(np.float32)


def limpiar(tramos, resto_db, ffmpeg, log=print):
    import rendimiento
    n = max(1, min(8, rendimiento.nucleos_usables() // 2))
    with ThreadPoolExecutor(n) as nucleos, ThreadPoolExecutor(min(n, 4)) as filas:
        def uno(t):
            x = voz_archivo.leer(ffmpeg, t["ruta"], t["ini"], t["fin"], SR)
            if x.shape[1] < SR // 2:
                raise RuntimeError("sin audio")
            v = separar(x.mean(0), nucleos.map)
            voz_archivo.guardar(ffmpeg, t["sale"], voz_archivo.limpio(t, x, v, resto_db, SR), SR)
        hechos = 0
        for f in [filas.submit(uno, t) for t in tramos]:
            try:
                f.result()
                hechos += 1
            except Exception as ex:
                if not rutas.PARAR.is_set():
                    log("  voz limpia: un tramo se quedó como estaba (%s)" % str(ex)[:120])
    return hechos

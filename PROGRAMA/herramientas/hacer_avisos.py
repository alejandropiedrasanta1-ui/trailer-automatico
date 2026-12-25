"""Los dos avisos sonoros del programa (sonidos hechos por código + una voz en español):
AVISO_ERROR.wav = «dun dun» grave + «Atención: hubo un error. Revisa el programa, por favor.»; AVISO_TERMINADO.wav =
campanitas que suben + «¡Listo! Tu proyecto está terminado.». 48 kHz estéreo, los dos a la MISMA sonoridad (-18 LUFS,
pico -1,5 dBTP) para que al 30 % del volumen (avisos_sonoros.VOLUMEN_AVISO) se oigan igual.

(17-dic, la persona: «mejora los anuncios con voz de hubo un error y proyecto terminado») antes, la voz de Windows
(Sabina, robótica) y el pico a -1 dBFS (el error se oía más fuerte que el terminado). Ahora la voz es de Piper (red
neuronal, local): es_MX-claude-high (dataset Apache-2.0) o es_MX-ald-medium (Unlicense), hecha con
`piper_tts` en un entorno aparte (no va en el programa: solo los .wav), con algo de cuerpo y presencia (ffmpeg), las
campanas debajo de la voz y una cola corta de sala.

Uso: python hacer_avisos.py <carpeta_voces> <carpeta_salida> [voz]
     en <carpeta_voces>: voz_error_<voz>.wav y voz_ok_<voz>.wav (voz = claude, ald o sabina, la de antes)"""
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

SR = 48000
VOCES, SALIDA = sys.argv[1], sys.argv[2]
VOZ = sys.argv[3] if len(sys.argv) > 3 else "sabina"
LUFS, TP = -18.0, -1.5


def leer_voz(ruta):
    """La voz a 48 kHz, sin silencios en los bordes, con cuerpo y presencia: sin graves de más (paso alto 85 Hz),
    +2 dB de presencia a 3 kHz, aire suave a 9 kHz, sin «s» filosas y una compresión ligera (se entiende a volumen
    bajo)."""
    tmp = ruta + ".48k.wav"
    filtros = ("highpass=f=85,equalizer=f=220:t=q:w=1:g=1.5,equalizer=f=3000:t=q:w=1.2:g=2,"
               "equalizer=f=6500:t=q:w=2:g=-1.5,highshelf=f=9000:g=1.5,"
               "acompressor=threshold=-22dB:ratio=2.5:attack=6:release=90:makeup=2")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", ruta, "-af", filtros, "-ac", "1", "-ar", str(SR),
                    "-c:a", "pcm_s16le", tmp], check=True)
    with wave.open(tmp) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768.0
    os.remove(tmp)
    i = np.flatnonzero(np.abs(x) > 0.01)           # sin silencio al principio ni al final
    x = x[max(0, i[0] - 240):i[-1] + 2400] if len(i) else x
    return x / (np.max(np.abs(x)) + 1e-9)


def env(n, ataque, caida):
    t = np.arange(n) / SR
    return np.minimum(1.0, t / ataque) * np.exp(-t / caida)


def nota_grave(f, dur):
    """Un golpe grave y redondo: fundamental + armónicos que se apagan antes (como un timbal suave)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k, a in ((1, 1.0), (2, 0.38), (3, 0.14), (4, 0.05), (0.5, 0.30)):
        s += a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / (0.6 / max(k, 1) ** 0.7))
    s *= env(n, 0.012, 1.0)
    return s


def campana(f, dur):
    """Una campanita: parciales de campana (1, 2,76, 5,4, 8,9) con caída exponencial."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k, a, c in ((1.0, 1.0, 0.7), (2.76, 0.35, 0.28), (5.40, 0.14, 0.12), (8.93, 0.05, 0.06)):
        s += a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / c)
    return s * env(n, 0.002, 2.4)


def sala(x, mezcla=0.16):
    """Cola corta de sala: ecos densos que se apagan (no se oye como eco, solo como «aire»)."""
    rng = np.random.default_rng(7)
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t / 0.22)
    ir[:int(0.012 * SR)] = 0
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    m = len(x) + n
    h = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)
    y = np.concatenate([x, np.zeros(n)])
    return y + mezcla * h * (np.max(np.abs(x)) / (np.max(np.abs(h)) + 1e-9))


def poner(base, x, desde_s, ganancia=1.0):
    i = int(desde_s * SR)
    if i + len(x) > len(base):
        base = np.concatenate([base, np.zeros(i + len(x) - len(base))])
    base[i:i + len(x)] += x * ganancia
    return base


def guardar(x, nombre):
    """A -18 LUFS y pico -1,5 dBTP con loudnorm de ffmpeg en dos pasos (los dos avisos suenan igual de fuerte)."""
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.7
    est = np.stack([x, x], 1)
    os.makedirs(SALIDA, exist_ok=True)
    tmp = os.path.join(tempfile.gettempdir(), "aviso_%d.wav" % os.getpid())
    with wave.open(tmp, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((est * 32767).astype(np.int16).tobytes())
    import json
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", tmp, "-af",
                        "loudnorm=I=%g:TP=%g:LRA=11:print_format=json" % (LUFS, TP), "-f", "null", "-"],
                       capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    af = ("loudnorm=I=%g:TP=%g:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:"
          "offset=%s:linear=true" % (LUFS, TP, m["input_i"], m["input_tp"], m["input_lra"], m["input_thresh"],
                                     m["target_offset"]))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", af, "-ar", str(SR), "-c:a", "pcm_s16le",
                    os.path.join(SALIDA, nombre)], check=True)
    os.remove(tmp)
    print(nombre, "%.2f s" % (len(x) / SR), "(medido antes: %s LUFS)" % m["input_i"])


# --- error: «dun dun» (re grave y luego la, más grave) y la voz cuando el segundo golpe ya se apaga
dun = np.zeros(int(1.6 * SR))
dun = poner(dun, nota_grave(146.83, 0.5), 0.0)
dun = poner(dun, nota_grave(110.0, 1.2), 0.42)
voz_e = leer_voz(os.path.join(VOCES, "voz_error_%s.wav" % VOZ))
error = poner(dun * 0.55, voz_e, 1.05)
guardar(sala(error, 0.12), "AVISO_ERROR.wav")

# --- terminado: tres campanitas que suben (mi, sol#, si: mi mayor, «se logró») y una cuarta arriba; la voz entra
# con la tercera y las campanas siguen debajo, más bajas
camp = np.zeros(int(2.4 * SR))
for k, (f, t0, g) in enumerate(((1318.5, 0.0, 0.8), (1661.2, 0.11, 0.75), (1975.5, 0.22, 0.75), (2637.0, 0.36, 0.45))):
    camp = poner(camp, campana(f, 2.0), t0, g)
voz_ok = leer_voz(os.path.join(VOCES, "voz_ok_%s.wav" % VOZ))
fin = poner(camp * 0.32, voz_ok, 0.5)
guardar(sala(fin, 0.14), "AVISO_TERMINADO.wav")

# -*- coding: utf-8 -*-
"""
motor_whisper.py - faster-whisper large-v3-turbo (el que CineCaptions ya descargo) transcribiendo las tomas para
voz_local.py (30-nov). NO corre dentro del programa: lo arranca voz_local con el Python de CineCaptions (motor_compat:
faster-whisper + ctranslate2 con CUDA).

Lineas JSON (stdin -> stdout):
    {"ruta": "<video>"} -> {"segmentos": [{"ini", "fin", "texto", "palabras": [[ini, fin, texto], ...]}]}
        y si se quiere: "detectar" (el idioma), "lote" (trozos a la vez), "habla" ([[ini, fin]] donde el oído oye voz)
    {"fin": 1}          -> se apaga
Se apaga solo si el programa que lo arranco ya no existe (--padre).

    python motor_whisper.py --modelo <carpeta del snapshot> --padre <pid>
"""
import argparse
import json
import os
import sys
import threading
import time

IDIOMA_SEGURO = 0.85     # (mejora 2451) con menos seguridad, la toma se transcribe en español como siempre
# (22-dic, mejora 2572) por lotes: los trozos de 30 s de una toma se escriben varios a la vez en la tarjeta
HUECO_S = 3.0            # voz (Silero) sin ninguna palabra desde aquí: el lote se calló antes de tiempo, se vuelve a oír
REPITE_CR = 2.4          # un trozo que se comprime más que esto es la misma frase en bucle (lo mismo que mira Whisper)
DUDA_LP = -1.0           # o con menos confianza que esta: también se vuelve a oír de uno en uno
AIRE_S = 0.6             # aire alrededor de las palabras al buscar huecos
# (22-dic, mejora 2577) donde la iglesia retumba, Silero no oye voz y no se escribía nada. MEDIDO en el XV del 19-dic
# (45 tomas, 79 min): de 1.116 a 1.807 palabras con 17 s más, y 4 tomas vacías ya tienen texto (el prefacio, la paz, la
# bendición final). Sin filtro a ciegas inventa letra donde solo hay música: por eso solo en los tramos donde el oído del
# programa oye hablar, y solo se cree lo seguro (en el ruido escribe «Música», «Gracias», «Amén» sueltos)
ECO_HUECO_S = 6.0        # un tramo hablado (oído) sin ninguna palabra desde aquí se vuelve a oír
ECO_JUNTA_S = 3.0        # las frases a menos de esto se juzgan juntas
ECO_LP, ECO_P = -0.6, 0.6       # confianza media, de la frase y de sus palabras, para creerlas
ECO_PALABRAS = 4         # con menos palabras seguidas, no


def _segmentos(segs, mas=0.0):
    return [{"ini": round(s.start + mas, 2), "fin": round(s.end + mas, 2), "texto": s.text.strip(),
             "palabras": [[round(w.start + mas, 2), round(w.end + mas, 2), w.word.strip()] for w in (s.words or [])]}
            for s in segs]


def _vacios(tramos, segs, minimo):
    """[(ini, fin)]: lo de «tramos» (segundos) que pasa «minimo» sin ninguna palabra en «segs»."""
    con = sorted((w[0] - AIRE_S, w[1] + AIRE_S) for s in segs for w in s["palabras"])
    out = []
    for t, fin in tramos:
        for a, b in con:
            if b <= t:
                continue
            if a >= fin:
                break
            if a - t >= minimo:
                out.append((t, a))
            t = max(t, b)
        if fin - t >= minimo:
            out.append((t, fin))
    return out


def _huecos(audio, segs, sr=16000):
    """[(ini, fin)] en segundos: lo que Silero dice que es voz y no tiene palabras en «segs»."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    voz = [(v["start"] / sr, v["end"] / sr) for v in get_speech_timestamps(audio, VadOptions())]
    return _vacios(voz, segs, HUECO_S)


def rescatar(modelo, audio, idioma, segs, habla):
    """(mejora 2577) «segs» más lo fiable que Whisper oye SIN su filtro de voz en los tramos «habla» [(ini, fin)], en
    segundos, que se quedaron sin palabras (con «eco»: 1)."""
    mas = []
    for a, b in _vacios([(float(x), float(y)) for x, y in habla], segs, ECO_HUECO_S):
        i0 = max(0, int((a - 0.5) * 16000))
        otra, _ = modelo.transcribe(audio[i0:int((b + 0.5) * 16000)], language=idioma, word_timestamps=True,
                                    beam_size=5, condition_on_previous_text=False, vad_filter=False)
        islas = []
        for s in otra:
            if s.words and s.compression_ratio <= REPITE_CR:
                if islas and s.start - islas[-1][-1].end <= ECO_JUNTA_S:
                    islas[-1].append(s)
                else:
                    islas.append([s])
        for q in islas:
            n = float(sum(len(s.words) for s in q))
            if n >= ECO_PALABRAS and sum(s.avg_logprob * len(s.words) for s in q) / n >= ECO_LP \
                    and sum(w.probability for s in q for w in s.words) / n >= ECO_P:
                mas += [dict(s, eco=1) for s in _segmentos(q, i0 / 16000.0)]
    return sorted(segs + mas, key=lambda s: s["ini"]) if mas else segs


def escribir(modelo, audio, idioma, lote=1, tubo=None):
    """Lo que se dice en la toma: [{"ini", "fin", "texto", "palabras"}]. Con lote > 1, los trozos van juntos a la
    tarjeta y lo que el lote deja sin escribir (o repite en bucle) se oye otra vez de uno en uno, como siempre."""
    k = dict(language=idioma, word_timestamps=True, vad_filter=True, beam_size=5)
    if lote <= 1 or len(audio) < 16000 * 30:            # un solo trozo: por lotes no gana nada
        segs, _ = modelo.transcribe(audio, condition_on_previous_text=False, **k)
        return _segmentos(segs)
    from faster_whisper import BatchedInferencePipeline
    segs, _ = (tubo or BatchedInferencePipeline(model=modelo)).transcribe(audio, batch_size=lote,
                                                                          without_timestamps=False, **k)
    out = _segmentos(s for s in segs if s.compression_ratio <= REPITE_CR and s.avg_logprob >= DUDA_LP and s.words)
    if out:                                             # sin ninguna palabra: es música o ruido, no un lote cortado
        for a, b in _huecos(audio, out):
            i0 = max(0, int((a - 0.2) * 16000))
            otra, _ = modelo.transcribe(audio[i0:int((b + 0.2) * 16000)], condition_on_previous_text=False, **k)
            out += [s for s in _segmentos(otra, i0 / 16000.0) if s["palabras"]]
        out.sort(key=lambda s: s["ini"])
    return out


def _vigilar_padre(pid):
    import ctypes
    while True:
        time.sleep(5)
        try:
            if os.name == "nt":
                h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
                vivo = False
                if h:
                    codigo = ctypes.c_ulong()
                    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(codigo))
                    ctypes.windll.kernel32.CloseHandle(h)
                    vivo = codigo.value == 259
            else:
                os.kill(pid, 0)
                vivo = True
        except Exception:
            vivo = False
        if not vivo:
            os._exit(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--padre", type=int, default=0)
    # (30-nov, la persona: «modelos más optimizados para tarjetas gráficas de menos de 5 GB») int8_float16 = la mitad de
    # memoria de video (~1 GB en vez de ~2) casi sin perder; --solo-cpu para tarjetas de menos de 3,5 GB
    ap.add_argument("--gpu-tipo", default="float16")
    ap.add_argument("--solo-cpu", action="store_true")
    ap.add_argument("--prioridad", action="store_true")
    a = ap.parse_args()
    if a.prioridad and os.name == "nt":          # (23-dic, mejora 2838) ver voz_local._prioridad
        try:
            import ctypes
            k = ctypes.WinDLL("kernel32")
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            k.SetPriorityClass(k.GetCurrentProcess(), 0x8000)
        except Exception:
            pass
    if a.padre:
        threading.Thread(target=_vigilar_padre, args=(a.padre,), daemon=True).start()
    # (30-nov) ctranslate2 pide cuBLAS 12 y CineCaptions no lo trae («cublas64_12.dll is not found»): DaVinci Resolve
    # si (cublas64_12 + cublasLt64_12). Se busca ahi; si no, CPU
    if os.name == "nt":
        for d in (os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Blackmagic Design", "DaVinci Resolve"),):
            if os.path.isfile(os.path.join(d, "cublas64_12.dll")):
                try:
                    os.add_dll_directory(d)
                    os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
                except OSError:
                    pass
    from faster_whisper import WhisperModel
    modelo, disp = None, "cpu"

    # (3-dic) liviano: en el procesador con la mitad de los nucleos (rendimiento.hilos_ia); 0 = lo de ctranslate2
    hilos = int(os.environ["TRAILER_HILOS_IA"]) if os.environ.get("TRAILER_HILOS_IA", "").isdigit() else 0

    def cargar(lista):
        for d, tipo in lista:
            try:
                return WhisperModel(a.modelo, device=d, compute_type=tipo, cpu_threads=hilos if d == "cpu" else 0), d
            except Exception:
                continue
        return None, "cpu"
    modelo, disp = cargar((("cpu", "int8"),) if a.solo_cpu else (("cuda", a.gpu_tipo), ("cuda", "float16"), ("cpu", "int8")))
    sal = sys.stdout
    NL_ = chr(10)
    sal.write(json.dumps({"listo": 1 if modelo else 0, "disp": disp}) + "\n")
    sal.flush()
    if modelo is None:
        return
    for linea in sys.stdin:
        try:
            p = json.loads(linea)
        except ValueError:
            continue
        if p.get("fin"):
            break
        try:
            # (30-nov) el audio lo saca ffmpeg: el PyAV 19 de CineCaptions no se entiende con faster-whisper 1.2.1
            # («open() got an unexpected keyword argument 'metadata_errors'»)
            import subprocess
            import numpy as np
            if p.get("audio") and os.path.isfile(p["audio"]):       # (23-dic, mejora 2838) ya sacado, igual que aquí
                r, audio = None, np.fromfile(p["audio"], np.float32)
            else:
                r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", p["ruta"], "-vn", "-ac", "1",
                                    "-ar", "16000", "-f", "f32le", "-"], capture_output=True, timeout=600,
                                   creationflags=0x08000000 if os.name == "nt" else 0)
                audio = np.frombuffer(r.stdout, np.float32)
            if not len(audio):
                # (8-dic) una toma sin pista de audio no es un fallo: no hay nada que escribir (antes volvia «error» y
                # la toma pasaba a la transcripcion de DaVinci, que sin ventana se cuelga)
                if r.returncode == 0 or "does not contain any stream" in (r.stderr or b"").decode("utf-8", "replace")                         or "matches no streams" in (r.stderr or b"").decode("utf-8", "replace"):
                    sal.write(json.dumps({"segmentos": [], "sin_audio": 1}) + NL_)
                    sal.flush()
                    continue
                raise RuntimeError("sin audio")
            # (21-dic, mejora 2451; «100 mejoras de análisis y metadatos», n.º 51) el idioma de la toma: con «detectar»,
            # Whisper oye primero qué se habla (en lo que es voz) y si es OTRO idioma con seguridad (IDIOMA_SEGURO)
            # transcribe en ese, no a la fuerza en español; lo dudoso (kaqchikel no lo conoce: da un idioma al azar con
            # poca seguridad) sigue en español
            idioma, idioma_p = p.get("idioma") or "es", None
            if p.get("detectar") and not p.get("idioma") and len(audio) > 16000 * 2:
                try:
                    lg, idioma_p, _todos = modelo.detect_language(audio, vad_filter=True)
                    if lg and lg != "es" and float(idioma_p or 0) >= IDIOMA_SEGURO:
                        idioma = lg
                except Exception:
                    idioma_p = None

            def correr(lote=1):
                return escribir(modelo, audio, idioma, lote)
            try:
                lote = int(p.get("lote") or 1) if disp == "cuda" else 1
                try:
                    out = correr(lote)
                except Exception:
                    if lote <= 1:
                        raise
                    out = correr()                      # sin sitio en la tarjeta para el lote: de uno en uno
            except Exception as ex:
                if disp != "cuda" or "dll" not in str(ex).lower() and "cuda" not in str(ex).lower():
                    raise
                modelo, disp = cargar((("cpu", "int8"),))          # la GPU no sirvio: en la CPU desde ahora
                out = correr()
            if p.get("habla") and disp == "cuda":       # (mejora 2577) en el procesador, no: tardaría demasiado
                try:
                    out = rescatar(modelo, audio, idioma, out, p["habla"])
                except Exception:
                    pass                                # lo ya escrito vale igual
            res = {"segmentos": out}
            if p.get("detectar"):
                res["idioma"] = idioma
                if idioma_p is not None:
                    res["idioma_p"] = round(float(idioma_p), 2)
        except Exception as ex:
            res = {"error": str(ex)[:300]}
        sal.write(json.dumps(res, ensure_ascii=False) + "\n")
        sal.flush()


if __name__ == "__main__":
    main()

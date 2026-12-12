# -*- coding: utf-8 -*-
"""
motor_whisper.py - faster-whisper large-v3-turbo (el que CineCaptions ya descargo) transcribiendo las tomas para
voz_local.py (30-nov). NO corre dentro del programa: lo arranca voz_local con el Python de CineCaptions (motor_compat:
faster-whisper + ctranslate2 con CUDA).

Lineas JSON (stdin -> stdout):
    {"ruta": "<video>"} -> {"segmentos": [{"ini", "fin", "texto", "palabras": [[ini, fin, texto], ...]}]}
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
    a = ap.parse_args()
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
            def correr():
                segs, _ = modelo.transcribe(audio, language=p.get("idioma") or "es", word_timestamps=True,
                                            vad_filter=True, condition_on_previous_text=False, beam_size=5)
                return [{"ini": round(s.start, 2), "fin": round(s.end, 2), "texto": s.text.strip(),
                         "palabras": [[round(w.start, 2), round(w.end, 2), w.word.strip()] for w in (s.words or [])]}
                        for s in segs]
            try:
                out = correr()
            except Exception as ex:
                if disp != "cuda" or "dll" not in str(ex).lower() and "cuda" not in str(ex).lower():
                    raise
                modelo, disp = cargar((("cpu", "int8"),))          # la GPU no sirvio: en la CPU desde ahora
                out = correr()
            res = {"segmentos": out}
        except Exception as ex:
            res = {"error": str(ex)[:300]}
        sal.write(json.dumps(res, ensure_ascii=False) + "\n")
        sal.flush()


if __name__ == "__main__":
    main()

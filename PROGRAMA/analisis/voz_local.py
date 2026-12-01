# -*- coding: utf-8 -*-
"""
voz_local.py - Transcribir las tomas con faster-whisper large-v3-turbo en la GPU, sin la transcripcion de DaVinci
(30-nov, la persona: «APLICA TODO»). CineCaptions ya trae el modelo (cache de Hugging Face) y un Python con
faster-whisper (motor_compat); el programa no lleva nada de eso. Devuelve lo mismo que clip.GetTranscription() de
Resolve (segmentos y palabras con codigo de tiempo desde 0), asi frases_de / pasajes_de / cortos_de no cambian
(escenas_ia.entender lo usa primero; si falta algo, transcribe DaVinci como antes).

    transcripcion(ruta, fps) -> {"segments": [...]} o None;  apagar() suelta la GPU
    TRAILER_VOZ_LOCAL=0 lo apaga
"""
import json
import os
import subprocess
import threading
import time

import rutas

_m = {"proc": None, "probado": 0.0}
GPU_TIPO = "float16"     # (30-nov) el modo liviano: "int8_float16" (la mitad de memoria de video) y SOLO_CPU con < 3,5 GB
SOLO_CPU = False
_candado = threading.Lock()


def _python():
    if rutas.ES_MAC:
        py = os.path.expanduser("~/Library/Application Support/CineCaptions/motor_compat/python/bin/python3.14")
    else:
        py = os.path.join(os.environ.get("LOCALAPPDATA", ""), "CineCaptions", "motor_compat", "python", "python.exe")
    return py if os.path.exists(py) else None


def _snapshot():
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    snaps = os.path.join(hub, "models--mobiuslabsgmbh--faster-whisper-large-v3-turbo", "snapshots")
    try:
        carpetas = sorted((os.path.join(snaps, d) for d in os.listdir(snaps)), key=os.path.getmtime, reverse=True)
    except OSError:
        return None
    for c in carpetas:
        if all(os.path.exists(os.path.join(c, f)) for f in ("model.bin", "config.json", "tokenizer.json")):
            return c
    return None


def disponible():
    return os.environ.get("TRAILER_VOZ_LOCAL") != "0" and bool(_python() and _snapshot())


def _arrancar(log=None):
    p = _m["proc"]
    if p is not None and p.poll() is None:
        return True
    if time.time() - _m["probado"] < 120 or not disponible():
        return False
    _m["probado"] = time.time()
    env = dict(os.environ, HF_HUB_OFFLINE="1", PYTHONIOENCODING="utf-8")
    try:
        p = subprocess.Popen([_python(), rutas.codigo("motor_whisper.py"), "--modelo", _snapshot(),
                              "--padre", str(os.getpid()), "--gpu-tipo", GPU_TIPO] + (["--solo-cpu"] if SOLO_CPU else []),
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                             text=True, encoding="utf-8", bufsize=1, creationflags=rutas.SIN_VENTANA)
    except OSError:
        return False
    r = {}
    h = threading.Thread(target=lambda: r.update(linea=p.stdout.readline()), daemon=True)
    h.start()
    h.join(180)
    try:
        ok = json.loads(r.get("linea") or "{}").get("listo")
    except ValueError:
        ok = False
    if not ok:
        try:
            p.kill()
        except OSError:
            pass
        return False
    if log:
        log("Voz: transcribiendo con Whisper (el de CineCaptions) en vez de DaVinci.")
    _m["proc"] = p
    import atexit
    atexit.register(apagar)
    return True


def apagar():
    p, _m["proc"] = _m["proc"], None
    if p is None:
        return
    try:
        p.stdin.write('{"fin": 1}\n')
        p.stdin.flush()
        p.wait(5)
    except Exception:
        try:
            p.kill()
        except OSError:
            pass


def _tc(seg, fps):
    base = int(round(fps)) or 24
    cuadros = int(round(max(0.0, seg) * base))
    s, f = divmod(cuadros, base)
    return "%02d:%02d:%02d:%02d" % (s // 3600, (s // 60) % 60, s % 60, f)


def transcripcion(ruta, fps, log=None, limite_s=None):
    """La transcripcion de la toma como la da Resolve (con tiempos desde 0) o None si no se pudo."""
    with _candado:
        if not _arrancar(log):
            return None
        p = _m["proc"]
        try:
            p.stdin.write(json.dumps({"ruta": ruta}) + "\n")
            p.stdin.flush()
            r = {}
            h = threading.Thread(target=lambda: r.update(linea=p.stdout.readline()), daemon=True)
            h.start()
            h.join(limite_s or 600)
            if h.is_alive():                    # colgado: se apaga (lo que falte, DaVinci)
                apagar()
                return None
            j = json.loads(r.get("linea") or "{}")
        except Exception:
            return None
    if "segmentos" not in j:
        return None
    # (1.9.28) quien habla en cada frase (hablantes.py, huella de voz WavLM): pasajes_de se queda con UNA voz
    voces = None
    if os.environ.get("TRAILER_HABLANTES") != "0":
        try:
            import hablantes
            voces = hablantes.etiquetar(ruta, j["segmentos"])
        except Exception as ex:
            if log:
                log("Aviso: no se pudo separar quién habla en %s (%s)" % (os.path.basename(ruta), str(ex)[:80]))
    out = []
    for n, s in enumerate(j["segmentos"]):
        seg = {"start": _tc(s["ini"], fps), "end": _tc(s["fin"], fps), "text": s["texto"],
               "words": [{"start": _tc(a, fps), "end": _tc(b, fps), "text": w} for a, b, w in s["palabras"]]}
        if voces:
            seg["speaker"] = voces[n]
        out.append(seg)
    return {"segments": out}

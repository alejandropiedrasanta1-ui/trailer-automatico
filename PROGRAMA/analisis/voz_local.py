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


# (1-dic) Primero lo PROPIO (DATOS/ia/motor_voz y modelos/whisper, que el programa baja solo: ia_propia) y despues lo
# de CineCaptions (motor_compat y la cache de Hugging Face)
def _python():
    return __import__("ia_propia").python_voz()


def _snapshot():
    # (17-dic, mejora 2358; la persona: «usa los mejores modelos y grandes») Whisper large-v3 COMPLETO si está
    # (Systran/faster-whisper-large-v3, MIT, 3 GB; DATOS/ia/modelos/whisper_grande) en lugar del turbo. MEDIDO en 4
    # tramos de 30 s (sermón y padre del XV 13-dic al aire libre, el animador de la fiesta, uno de la boda 27-nov SIN voz):
    # en el que no tiene voz el turbo inventa «Gracias por ver el video» y el completo no dice nada; entiende «Y ese
    # consejo» (el turbo: «Y hace consejo») y su confianza sube (animador -0,21 -> -0,16, oficiante -0,25 -> -0,17).
    # Tarda 1,8 veces lo del turbo en el procesador. No en el modo liviano (no cabe en tarjetas chicas)
    try:
        import mejoras
        import rendimiento
        if mejoras.activa(2358) and not rendimiento.liviano():
            g = __import__("ia_propia").modelo("whisper_grande")
            if g:
                return g
    except Exception:
        pass
    return __import__("ia_propia").modelo("whisper")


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
        log("Voz: transcribiendo con Whisper (%s) en vez de DaVinci." % __import__("ia_propia").origen(_python()))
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
    return a_resolve(crudo(ruta, log, limite_s), fps)


def crudo(ruta, log=None, limite_s=None):
    """(4-dic) Lo que oyó Whisper, en segundos ({"segmentos", "voces"}) o None: sin los cuadros del clip, para poder
    escuchar ANTES de que DaVinci cargue el material (escenas_ia.adelantar_voces)."""
    with _candado:
        if not _arrancar(log):
            return None
        p = _m["proc"]
        try:
            p.stdin.write(json.dumps({"ruta": ruta, "detectar": _detectar()}) + "\n")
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
    out = {"segmentos": j["segmentos"], "voces": voces}
    if j.get("idioma"):                     # (mejora 2451) el idioma en que se transcribió («es», «en»…)
        out["idioma"] = j["idioma"]
    return out


def _detectar():
    """(21-dic, mejora 2451) ¿Whisper oye primero en qué idioma se habla? (n.º 51 de las «100 mejoras de análisis»)"""
    try:
        import mejoras
        return bool(mejoras.activa(2451))
    except Exception:
        return False


def a_resolve(c, fps):
    """{"segments": [...]} como la transcripcion de Resolve (tiempos en timecode del clip desde 0) o None."""
    if not c:
        return None
    voces = c.get("voces")
    out = []
    for n, s in enumerate(c["segmentos"]):
        seg = {"start": _tc(s["ini"], fps), "end": _tc(s["fin"], fps), "text": s["texto"],
               "words": [{"start": _tc(a, fps), "end": _tc(b, fps), "text": w} for a, b, w in s["palabras"]]}
        if voces:
            seg["speaker"] = voces[n]
        out.append(seg)
    r = {"segments": out}
    if c.get("idioma"):
        r["idioma"] = c["idioma"]
    return r

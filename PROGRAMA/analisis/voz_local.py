# -*- coding: utf-8 -*-
"""
voz_local.py - Transcribir las tomas con faster-whisper large-v3-turbo en la GPU, sin la transcripcion de DaVinci
(30-nov, la persona: «APLICA TODO»). CineCaptions ya trae el modelo (cache de Hugging Face) y un Python con
faster-whisper (motor_compat); el programa no lleva nada de eso. Devuelve lo mismo que clip.GetTranscription() de
Resolve (segmentos y palabras con codigo de tiempo desde 0), asi frases_de / pasajes_de / cortos_de no cambian
(escenas_ia.entender lo usa primero; si falta algo, transcribe DaVinci como antes).
(25-dic, mejora 3053) Si está Cohere Transcribe 2.0 y cabe en la tarjeta, escribe ella (motor_oye.py, las mismas líneas
JSON); si no está, no cabe o no carga, Whisper como siempre.

    transcripcion(ruta, fps) -> {"segments": [...]} o None;  apagar() suelta la GPU
    TRAILER_VOZ_LOCAL=0 lo apaga
"""
import json
import os
import subprocess
import sys
import threading
import time

import rutas

_m = {"proc": None, "probado": 0.0}
GPU_TIPO = "float16"     # (30-nov) el modo liviano: "int8_float16" (la mitad de memoria de video) y SOLO_CPU con < 3,5 GB
SOLO_CPU = False
# (22-dic, mejora 2572) trozos de 30 s que Whisper escribe a la vez en la tarjeta (motor_whisper.escribir)
LOTE = 8
LOTE_LIBRE_GB = 4.0      # memoria de video libre, con Whisper ya cargado, para ir por lotes; con menos, de uno en uno
SITIO_GB = 5.0           # (22-dic, mejora 2579) Whisper grande (3,2 GB) y quién habla (~1 GB), con margen
COHERE_GB = 6.5          # (25-dic, mejora 3053) Cohere Transcribe 2.0, con margen; con menos libres escribe Whisper
_candado = threading.Lock()


def _prioridad():
    """(23-dic, mejora 2838) ["--prioridad"] para que Whisper se ponga ÉL por encima de lo normal: todo Python que lanza el
    programa nace por debajo (rendimiento._hijos_abajo) y él apenas usa un núcleo, espera a la tarjeta; con otros programas
    llenando el procesador cada paso esperaba turno (tarjeta al 4 %). La ventana sigue por delante. No en el modo liviano."""
    try:
        import mejoras
        import rendimiento
        return ["--prioridad"] if os.name == "nt" and mejoras.activa(2838) and not rendimiento.liviano() else []
    except Exception:
        return []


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


def _cohere():
    """(25-dic, mejora 3053) [python, motor_oye.py, …] para escribir con Cohere Transcribe 2.0, o None: apagada, equipo liviano,
    sin tarjeta, sin el modelo, con un motor de IA que aún no la conoce (transformers < 5.27) o sin el oído del programa, que
    es quien sabe qué está cantado (sin_cantar): escribe la letra de las canciones."""
    try:
        import ia_propia
        import mejoras
        import rendimiento
        if SOLO_CPU or not mejoras.activa(3053) or rendimiento.liviano() or ia_propia.variante() not in ("win-cuda", "mac-arm64"):
            return None
        py, m = ia_propia.python_torch(), ia_propia.modelo("cohere_transcribe_2")
        if not py or not m or not ia_propia.conoce(py, "cohere_asr_v2") or not __import__("oido").python_earshot():
            return None
        limpia = __import__("voz_limpia").modelo() if mejoras.activa(3055) else None     # leer otra vez lo dudoso, ya limpio
        return [py, rutas.codigo("motor_oye.py"), "--cohere", m] + (["--isolator", limpia] if limpia else [])
    except Exception:
        return None


def disponible():
    return os.environ.get("TRAILER_VOZ_LOCAL") != "0" and bool(_cohere() or _python() and _snapshot())


def _sitio_gb():
    """GB de video que pide quien va a escribir: Whisper, o Cohere (4,3 de pesos y lo que ocupa al escribir)."""
    return COHERE_GB if _cohere() else SITIO_GB


def _hacer_sitio(log=None):
    """(22-dic, mejora 2579) La IA grande que acaba de usar el juez (8,4 GB) se queda 90 s en la tarjeta por si le
    preguntan más. Con DaVinci abierto Whisper ya no cabía a su lado y Windows pasaba memoria de un sitio a otro: VISTO
    en tres armados reales, cargó en 5 s una vez y en 40 y 46 s con la tarjeta llena (el disco lo lee en 0,7 s). Si no
    cabe, la grande sale ya (Whisper escucha más de 90 s: iba a salir igual); si está contestando, su servidor se la
    queda y todo va como antes."""
    if SOLO_CPU:
        return
    try:
        import mejoras
        import vision_ia
        if not mejoras.activa(2579):
            return
        m = vision_ia.memoria_video()
        if m is None or m[1] - m[0] >= _sitio_gb():
            return
        if vision_ia._pedir_uno("/api/version", timeout=1.0, base=vision_ia.url_gemma()).get("cargado") \
                and vision_ia.soltar_gpu() and log:
            log("Voz: la IA grande sale de la tarjeta para que Whisper quepa.")
    except Exception:
        pass


def _arrancar(log=None):
    p = _m["proc"]
    if p is not None and p.poll() is None:
        return True
    if time.time() - _m["probado"] < 120 or not disponible():
        return False
    _m["probado"] = time.time()
    _hacer_sitio(log)
    c = _cohere()
    if c and _cabe(COHERE_GB) and _abrir(c + ["--padre", str(os.getpid())] + _prioridad()):
        if log:
            log("Voz: transcribiendo con Cohere Transcribe 2.0 en vez de DaVinci.")
        return True
    if not (_python() and _snapshot()):
        return False
    if not _abrir([_python(), rutas.codigo("motor_whisper.py"), "--modelo", _snapshot(), "--padre", str(os.getpid()),
                   "--gpu-tipo", GPU_TIPO] + (["--solo-cpu"] if SOLO_CPU else []) + _prioridad()):
        return False
    if log:
        log("Voz: transcribiendo con Whisper (%s) en vez de DaVinci." % __import__("ia_propia").origen(_python()))
    return True


def _cabe(gb):
    """¿Quedan `gb` libres en la tarjeta? (sin NVIDIA —Mac— no se sabe: se intenta)"""
    try:
        import vision_ia
        m = vision_ia.memoria_video()
        return m is None or m[1] - m[0] >= gb
    except Exception:
        return True


def _abrir(orden):
    """Arranca al que escribe y espera a que diga que está listo. True si quedó en _m["proc"]."""
    env = dict(os.environ, HF_HUB_OFFLINE="1", PYTHONIOENCODING="utf-8")
    try:
        p = subprocess.Popen(orden, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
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
    if _m["proc"] is None:
        import atexit
        atexit.register(apagar)
    _m["proc"] = p
    return True


def apagar(ya=False):
    """Suelta la tarjeta. ya (mejora 2576): a media toma, sin esperar a que termine (quien la pidió recibe None)."""
    h = sys.modules.get("hablantes")
    if h is not None and not ya:                 # (3054) y quién habla también suelta lo suyo, si ya no le preguntan
        h.apagar_si_quieto()
    p, _m["proc"] = _m["proc"], None
    if p is None:
        return
    if ya:
        try:
            p.kill()
        except OSError:
            pass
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


def transcripcion(ruta, fps, log=None, limite_s=None, habla=None, oido=None):
    """La transcripcion de la toma como la da Resolve (con tiempos desde 0) o None si no se pudo."""
    return a_resolve(crudo(ruta, log, limite_s, habla, oido=oido), fps)


def sacar_audio(ruta, destino):
    """(23-dic, mejora 2838) El sonido de la toma en «destino» (mono, 16 kHz, float32: lo mismo que sacan motor_whisper y
    hablantes cada uno por su cuenta). True si salió; sin pista, vacío o con fallo, False y lo mira Whisper como siempre."""
    # (3055) los segundos, los de la imagen: en el celular el sonido empieza hasta 0,17 s tarde, y la voz limpia que se lee
    # después ya los cuenta así (voz_archivo.leer)
    af = ["-af", "aresample=async=1:first_pts=0"] if __import__("mejoras").activa(3055) else []
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "1", "-i", ruta, "-vn"] + af +
                           ["-ac", "1", "-ar", "16000", "-f", "f32le", destino],
                           capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA)
        return r.returncode == 0 and os.path.getsize(destino) > 0
    except (OSError, subprocess.SubprocessError):
        return False


def quien_habla(ruta, segmentos, log=None, audio=None):
    """Quién dice cada segmento (hablantes.etiquetar) o None. audio (2838): su sonido ya sacado."""
    if os.environ.get("TRAILER_HABLANTES") == "0":
        return None
    try:
        import hablantes
        return hablantes.etiquetar(ruta, segmentos, audio) if audio else hablantes.etiquetar(ruta, segmentos)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo separar quién habla en %s (%s)" % (os.path.basename(ruta), str(ex)[:80]))
    return None


# (25-dic, mejora 3053) lo que el oído del programa dice de una frase CANTADA: casi no oye hablar, o la música le gana de largo
CANTA_HABLA, CANTA_SOBRA = 0.30, 0.30


def sin_cantar(segs, oido):
    """Sin la letra de las canciones. Whisper se la salta casi siempre (su filtro de voz); Cohere la escribe, y bien: «Y cuando
    el mundo te aplauda de pie, yo estaré llorando de felicidad» era la canción del baile y entraba como un discurso precioso.
    Se mira lo que oyó el oído en esos segundos (oido: item["oido"]). MEDIDO en la boda 62: en sus 29 tomas de pura música no
    queda ningún pasaje, y se quedan la misa, los votos y el animador que habla encima de la canción."""
    o = oido or {}
    h, m, paso, ven = o.get("habla") or [], o.get("musica") or [], float(o.get("paso") or 0), float(o.get("ventana") or 0)
    if not h or paso <= 0 or ven <= 0:
        return segs
    out = []
    for s in segs:
        w = [(min(s["fin"], k * paso + ven) - max(s["ini"], k * paso), k) for k in range(len(h))]
        w = [(x, k) for x, k in w if x > 0]
        t = sum(x for x, _k in w)
        habla = sum(x * h[k] for x, k in w) / t if t else 1.0
        musica = sum(x * m[k] for x, k in w if k < len(m)) / t if t else 0.0
        if habla >= CANTA_HABLA and musica - habla <= CANTA_SOBRA:
            out.append(s)
    return out


REPASO = [0, 0, 0.0]      # (mejora 3055) trozos leídos otra vez, los que se entendieron mejor, y sus segundos


def repaso(log):
    """Dice cuánto se leyó otra vez desde la última vez que se preguntó."""
    n, m, s = REPASO
    REPASO[:] = [0, 0, 0.0]
    if n:
        log("Voz: %d trozos con eco o dudosos, leídos otra vez con la voz limpia (%d se entienden mejor) en %d s." % (n, m, s))


def crudo(ruta, log=None, limite_s=None, habla=None, audio=None, voces=True, oido=None):
    """(4-dic) Lo que oyó Whisper, en segundos ({"segmentos", "voces"}) o None: sin los cuadros del clip, para poder
    escuchar ANTES de que DaVinci cargue el material (escenas_ia.adelantar_voces). habla (mejora 2577): los tramos
    [[ini, fin]] donde el oído oye hablar; lo que Whisper deje ahí sin escribir, lo vuelve a oír. (mejora 2838) audio: su
    sonido ya sacado; voces=False: sin mirar quién habla (lo pide aparte escenas_ia, mientras Whisper sigue). (3053) oido: lo
    que el oído oyó en la toma, para no escribir la letra de las canciones."""
    with _candado:
        if not _arrancar(log):
            return None
        p = _m["proc"]
        try:
            p.stdin.write(json.dumps(dict({"ruta": ruta, "detectar": _detectar(), "lote": _lote(), "sin": _apagadas(),
                                           "habla": habla or []}, **({"audio": audio} if audio else {}))) + "\n")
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
    if j.get("motor") == "cohere":
        j["segmentos"] = sin_cantar(j["segmentos"], oido)
    for k, v in enumerate((j.get("repaso") or [])[:3]):         # (3055) lo leído otra vez con la voz limpia: para contarlo
        REPASO[k] += v
    # (1.9.28) quien habla en cada frase (hablantes.py, huella de voz WavLM): pasajes_de se queda con UNA voz
    out = {"segmentos": j["segmentos"], "voces": quien_habla(ruta, j["segmentos"], log, audio) if voces else None}
    if j.get("idioma"):                     # (mejora 2451) el idioma en que se transcribió («es», «en»…)
        out["idioma"] = j["idioma"]
    return out


def _lote():
    """(22-dic, mejora 2572) Cuántos trozos a la vez: LOTE si en la tarjeta hay sitio de sobra; 1 (como siempre) en el
    procesador, sin NVIDIA o con la memoria de video casi llena (Gemma, DaVinci u otro programa)."""
    try:
        import mejoras
        if SOLO_CPU or not mejoras.activa(2572):
            return 1
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=5, creationflags=rutas.SIN_VENTANA)
        return LOTE if float(r.stdout.split()[0]) / 1024.0 >= LOTE_LIBRE_GB else 1
    except Exception:
        return 1


def _detectar():
    """(21-dic, mejora 2451) ¿Whisper oye primero en qué idioma se habla? (n.º 51 de las «100 mejoras de análisis»)"""
    try:
        import mejoras
        return bool(mejoras.activa(2451))
    except Exception:
        return False


def _apagadas():
    """Las mejoras de motor_whisper que están apagadas en este equipo (él corre con otro Python y no las puede mirar): 2941,
    el idioma solo si de verdad se oye; 2945, sin frases en bucle."""
    try:
        import mejoras
        return [n for n in (2941, 2945) if not mejoras.activa(n)]
    except Exception:
        return []


# (mejora 2942) un hueco así entre dos palabras de la misma frase: son dos. MEDIDO en 520 frases: los de canción van de 9 a
# 51 s; hasta 7 son pausas de quien habla emocionado («Tú… supiste cuánto sufrí por tener este tesoro»), y ésas se quedan
HUECO_FRASE_S = 8.0


def _sin_huecos(s):
    """(24-dic, mejora 2942) La frase de Whisper, partida donde hay un hueco: su filtro quita la música de en medio y junta en
    una sola lo de antes y lo de después. VISTO en el XV del 19-dic: «Esta noche» … 52 s de canción … «tan especial»."""
    pal = s.get("palabras") or []
    cortes = [k for k in range(1, len(pal)) if pal[k][0] - pal[k - 1][1] > HUECO_FRASE_S]
    try:
        import mejoras
        if not cortes or not mejoras.activa(2942):
            return [s]
    except Exception:
        return [s]
    return [{"ini": p[0][0], "fin": p[-1][1], "texto": " ".join(w for _a, _b, w in p), "palabras": p}
            for p in (pal[a:b] for a, b in zip([0] + cortes, cortes + [len(pal)]))]


def a_resolve(c, fps):
    """{"segments": [...]} como la transcripcion de Resolve (tiempos en timecode del clip desde 0) o None."""
    if not c:
        return None
    voces = c.get("voces")
    out = []
    for n, s in enumerate(c["segmentos"]):
        for p in _sin_huecos(s):
            seg = {"start": _tc(p["ini"], fps), "end": _tc(p["fin"], fps), "text": p["texto"],
                   "words": [{"start": _tc(a, fps), "end": _tc(b, fps), "text": w} for a, b, w in p["palabras"]]}
            if voces:
                seg["speaker"] = voces[n]
            if s.get("eco"):                # (mejora 2577) voz lejana o con eco: el filtro de voz no la oía
                seg["eco"] = 1
            out.append(seg)
    r = {"segments": out}
    if c.get("idioma"):
        r["idioma"] = c["idioma"]
    return r

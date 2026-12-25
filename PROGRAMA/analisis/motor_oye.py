# -*- coding: utf-8 -*-
"""
motor_oye.py - (25-dic, mejoras 3053, 3054 y 3055; la persona: «agrega más IAs locales para obtener mejores resultados») Las
IA nuevas que oyen hablar. NO corre dentro del programa: lo arranca voz_local (o hablantes) con el Python del motor de IA.

  ESCRIBE lo que se dice   Cohere Transcribe 2.0 (CohereLabs, 4-dic-2026, Apache-2.0, 4,3 GB): cada palabra con su tiempo.
  QUIÉN habla y cuándo     Nemotron 3 Diarization (NVIDIA, OpenMDW-1.1, 0,4 GB): hasta ocho personas.
  LEE OTRA VEZ             lo que se dijo con eco, desde lejos o sin seguridad, con la voz ya limpia (motor_isolator; repasar).

Líneas JSON (stdin -> stdout), las mismas de motor_whisper.py:
    {"ruta": "<video>", "audio": "<f32 ya sacado>", "detectar": 1} -> {"segmentos": [{"ini", "fin", "texto", "lp", "palabras":
        [[ini, fin, texto], ...], "eco": 1}], "idioma": "es", "motor": "cohere", "repaso": [leídos otra vez, mejorados, s]}
    {"voces": "<f32>"}  -> {"turnos": [[ini, fin, quien]]}
    {"fin": 1}          -> se apaga
Se apaga solo si el programa que lo arrancó ya no existe (--padre). Cada IA se carga la primera vez que hace falta.

    python motor_oye.py [--cohere <carpeta>] [--isolator <pesos>] [--nemotron <carpeta>] --padre <pid>
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time

os.environ.setdefault("USE_HUB_KERNELS", "0")            # ver ia_propia: sin esto transformers 5.27 no carga nada
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
SR = 16000
FILAS = 6                # trozos de 35 s que se escriben a la vez
PAUSA_S = 2.5            # un silencio así dentro de una frase la parte en dos
FRASE_S = 28.0           # y una frase más larga que esto, por su pausa más larga
OTRO_IDIOMA_LP = -0.45   # con menos confianza que esta en español se prueba dejando que él diga el idioma
OTRO_IDIOMA_MAS = 0.15   # y solo se cambia si se entiende tanto mejor
BUCLE_PALABRAS, BUCLE_DISTINTAS = 12, 0.35
BUCLE_FRASES, HABLA_MAX = 5, 8.0      # (HABLA_MAX: palabras por segundo; de verdad, casi todo va de 2 a 6)
DUDA_LP = -0.60          # lo que ni ella entiende no se escribe: en la música inventa frases así (MEDIDO en la boda 62: de -0,6 a
                         # -1,5, «E tu és a princesa de Deus»); de 90 frases habladas, ninguna baja de -0,47
# voz con eco (una iglesia) o lejana (el animador debajo de la canción): MEDIDO en los 44 discursos de la boda 62. La de una
# nave baja despacio (2-3 dB en 0,16 s; la cercana, 3,5-7) y casi no late sílaba a sílaba (10-15 %; la cercana, 15-40); la
# lejana apenas sobresale de lo que suena debajo (0,17-0,22 de vaivén; las demás, 0,5-1,8)
ECO_CAE_DB, ECO_LATE, LEJOS_VAIVEN = 3.2, 0.17, 0.30
# (mejora 3055) qué se lee otra vez con la voz limpia y cuándo se cree lo nuevo (repasar)
REPASA_LP, REPASA_PALABRAS = -0.25, 8           # menos seguridad que esta (o con eco), y al menos esas palabras juntas
REPASA_JUNTA_S, REPASA_LARGO_S, REPASA_AIRE_S = 3.0, 60.0, 2.0
REPASA_BAJA, REPASA_PIERDE = 0.01, 0.85         # seguridad que se perdona, y palabras que tiene que conservar
REPASA_GB = 3.6                                 # lo que ocupa la que limpia; si no cabe, se queda lo primero que se leyó


# ------------------------------------------------------------------------------------ cada palabra, en su sitio
def alinear(logp, etiquetas, hueco):
    """El camino más probable de las etiquetas por los cuadros (CTC, Viterbi): lo de torchaudio.forced_align, que el motor
    no trae. logp: (cuadros, clases). [(etiqueta, cuadro donde empieza, donde acaba)]"""
    import numpy as np
    y, T = list(etiquetas), len(logp)
    L = len(y)
    S = 2 * L + 1
    est = np.full(S, hueco)
    est[1::2] = y
    salta = np.zeros(S, bool)
    salta[3::2] = [y[i] != y[i - 1] for i in range(1, L)]
    e, atras = logp[:, est], np.zeros((T, S), np.int8)
    dp = np.full(S, -np.inf)
    dp[:2] = e[0, :2]
    nada = np.array([-np.inf])
    for t in range(1, T):
        m = np.stack((dp, np.concatenate((nada, dp[:-1])),
                      np.where(salta, np.concatenate((nada, nada, dp[:-2])), -np.inf)))
        atras[t] = m.argmax(0)
        dp = m[atras[t], np.arange(S)] + e[t]
    s = S - 1 if dp[S - 1] >= dp[S - 2] else S - 2
    cam = np.empty(T, int)
    for t in range(T - 1, -1, -1):
        cam[t] = s
        s -= int(atras[t, s])                    # (int8 menos un entero sigue siendo int8: con 128 estados se desborda)
    out = []
    for t, s in enumerate(cam):
        if s % 2:
            if out and out[-1][3] == s:
                out[-1][2] = t + 1
            else:
                out.append([y[s // 2], t, t + 1, s])
    return [(a, b, c) for a, b, c, _s in out]


class _Tramo:
    def __init__(self, a, b, c):
        self.token, self.start, self.end, self.score = a, b, c, 0.0


def _sin_torchaudio():
    """transformers alinea con dos funciones de torchaudio: aquí, las propias."""
    import torch
    import transformers.models.cohere_asr_v2.processing_cohere_asr_v2 as P
    tramos = {}

    def forced_align(logp, targets, blank=0):
        tramos["ya"] = alinear(logp[0].float().cpu().numpy(), targets[0].tolist(), blank)
        return torch.zeros(1, 1), torch.zeros(1, 1)
    P.forced_align = forced_align
    P.merge_tokens = lambda *a, **k: [_Tramo(*t) for t in tramos.pop("ya")]


# ------------------------------------------------------------------------------------ lo que se dice
class Escribe:
    def __init__(self, carpeta, disp):
        import torch
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
        from transformers.utils import logging
        logging.disable_progress_bar()
        _sin_torchaudio()
        self.torch, self.disp = torch, disp
        self.p = AutoProcessor.from_pretrained(carpeta)
        self.m = AutoModelForSpeechSeq2Seq.from_pretrained(
            carpeta, dtype=torch.float32 if disp == "cpu" else torch.bfloat16).to(disp).eval()

    def oir(self, x, idioma):
        """[{"ini", "fin", "texto", "lp", "palabras"}] de cada trozo (hasta 35 s) del sonido. idioma: «es»… o None."""
        import numpy as np
        torch, out, mas = self.torch, [], 0.0
        e = self.p.apply_transcription_request(x, language=idioma).to(self.disp, dtype=self.m.dtype)
        n = len(e["attention_mask"])
        for k in range(0, n, FILAS):
            q = {c: v[k:k + FILAS] for c, v in e.items() if c != "audio_chunk_index"}
            with torch.inference_mode():
                o = self.m.generate(**q, max_length=512, return_alignment_logits=True, output_scores=True)
                lp = self.m.compute_transition_scores(o.sequences, o.scores, normalize_logits=True).float().cpu().numpy()
            nuevos = o.sequences[:, -lp.shape[1]:].cpu().numpy()
            for f, texto in enumerate(self.p.decode(o.sequences, skip_special_tokens=True)):
                pal, _sin, _mal = self.p._align_row(texto, idioma or "es", f, o.alignment_logits, q["attention_mask"])
                vale = np.isfinite(lp[f]) & (nuevos[f] != self.p.tokenizer.pad_token_id)
                out.append({"lp": self._por_palabra(nuevos[f][vale], lp[f][vale], len(pal)), "texto": texto,
                            "palabras": [[round(a + mas, 2), round(b + mas, 2), w.strip()] for w, a, b in pal]})
                mas += float(q["attention_mask"][f].sum()) * 0.01
        return out

    def _por_palabra(self, ids, lp, cuantas):
        """La confianza de cada palabra (la media de sus trozos: una palabra empieza en «▁»)."""
        grupos = []
        for t, v in zip(self.p.tokenizer.convert_ids_to_tokens([int(i) for i in ids]), lp):
            if t.startswith("<|"):
                continue
            if t.startswith("▁") or not grupos:
                grupos.append([])
            grupos[-1].append(float(v))
        m = [sum(g) / len(g) for g in grupos]
        if len(m) == cuantas:
            return m
        media = sum(m) / len(m) if m else -9.0
        return [media] * cuantas

    def escribir(self, x, detectar):
        trozos, idioma = self.oir(x, "es"), "es"
        if detectar and _media(trozos) < OTRO_IDIOMA_LP and len(x) > 4 * SR:
            otra = self.oir(x, None)
            if _media(otra) > _media(trozos) + OTRO_IDIOMA_MAS:
                lengua = _lengua(" ".join(t["texto"] for t in otra))
                if lengua:
                    trozos, idioma = otra, lengua
        dicho = frases(trozos)
        if detectar and idioma == "es":          # a quien habla en inglés lo escribe en inglés aunque se le diga «es»
            idioma = _lengua(" ".join(f["texto"] for f in dicho)) or "es"
        return dicho, idioma


def _media(trozos):
    v = [p for t in trozos for p in t["lp"]]
    return sum(v) / len(v) if v else 0.0


def _lengua(texto):
    """«en», «es»… por sus palabras más corrientes (el modelo no dice cuál oyó), o None si no está claro."""
    corrientes = {"en": "the and you to of a in is that for it with my your we are this love be on have",
                  "es": "que de la el y a en los se por con un una para las no es mi su te lo",
                  "pt": "que de o e a do da em um para com não uma os você meu mais por se na",
                  "fr": "de la le et les des que je est un une pour dans vous pas en on qui mon ce"}
    p = re.findall(r"\w+", texto.lower())
    if len(p) < 6:
        return None
    n = sorted(((sum(w in c.split() for w in p) / len(p), k) for k, c in corrientes.items()), reverse=True)
    return n[0][1] if n[0][0] >= 0.18 and n[0][0] > n[1][0] + 0.05 else None


def frases(trozos):
    """Las palabras de los trozos, en frases: hasta el punto, o donde calla de verdad (el corte de los 35 s no parte nada)."""
    pal = [(p[0], p[1], p[2], lp) for t in trozos for p, lp in zip(t["palabras"], t["lp"])]
    out, hoy = [], []

    def cierra():
        if hoy:
            out.append({"ini": hoy[0][0], "fin": hoy[-1][1], "texto": " ".join(w[2] for w in hoy),
                        "lp": round(sum(w[3] for w in hoy) / len(hoy), 2), "palabras": [[w[0], w[1], w[2]] for w in hoy]})
            hoy.clear()
    for w in pal:
        if hoy and w[0] - hoy[-1][1] >= PAUSA_S:
            cierra()
        elif hoy and w[1] - hoy[0][0] > FRASE_S:
            k = max(range(1, len(hoy)), key=lambda i: hoy[i][0] - hoy[i - 1][1]) if len(hoy) > 1 else 0
            resto = hoy[k:]
            del hoy[k:]
            cierra()
            hoy.extend(resto)
        hoy.append(w)
        if re.search(r"[.!?…]$", w[2]):
            cierra()
    cierra()
    return _sin_eco_de_frases([s for s in out if s["lp"] >= DUDA_LP and not _bucle(s)])


def _sin_eco_de_frases(segs):
    """La misma frase cinco veces seguidas o más: si va más rápido de lo que nadie habla, se la inventó (VISTO: «¡No me gusta!»
    57 veces en 10 s) y se va entera; si es un coro de verdad («¡beso, beso!»), bastan las dos primeras."""
    out, i = [], 0
    while i < len(segs):
        que, j = re.findall(r"\w+", segs[i]["texto"].lower())[-3:], i
        while j < len(segs) and re.findall(r"\w+", segs[j]["texto"].lower())[-3:] == que:
            j += 1
        if j - i >= BUCLE_FRASES:
            n, t = sum(len(s["palabras"]) for s in segs[i:j]), sum(s["fin"] - s["ini"] for s in segs[i:j])
            out += [] if n > HABLA_MAX * t else segs[i:i + 2]
        else:
            out += segs[i:j]
        i = j
    return out


def _bucle(s):
    p = re.findall(r"\w+", s["texto"].lower())
    return len(p) >= BUCLE_PALABRAS and len(set(p)) < BUCLE_DISTINTAS * len(p) and s["lp"] < -0.35


def con_eco(x, segs):
    """Marca «eco» en lo dicho desde lejos o en un sitio que retumba, mirando el sonido de alrededor (6 s o más)."""
    import numpy as np
    for s in segs:
        m, a = (s["ini"] + s["fin"]) / 2.0, max(6.0, s["fin"] - s["ini"])
        y = x[int(max(0.0, m - a / 2) * SR):int((m + a / 2) * SR)]
        if len(y) < 3 * SR:
            continue
        n = SR // 50
        e = 10 * np.log10((y[:len(y) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-10)
        alto = np.flatnonzero(e[:-8] > np.percentile(e, 80))
        cae = float(np.median(e[alto] - e[alto + 8])) if len(alto) else 9.0
        w = np.lib.stride_tricks.sliding_window_view(y, 1024)[::256] * np.hanning(1024)
        v = np.sqrt((np.abs(np.fft.rfft(w, axis=1))[:, 16:256] ** 2).sum(1))
        v = v / (v.mean() + 1e-9)
        q, f = np.abs(np.fft.rfft(v - v.mean())) ** 2, np.fft.rfftfreq(len(v), 256.0 / SR)
        late = float(q[(f >= 3) & (f <= 8)].sum() / (q[(f > 0.3) & (f <= 20)].sum() + 1e-9))
        if (cae < ECO_CAE_DB and late < ECO_LATE) or float(v.std()) < LEJOS_VAIVEN:
            s["eco"] = 1
    return segs


# ------------------------------------------------------------------------------------ otra lectura, con la voz ya limpia
class Limpia:
    """La voz sin lo que la rodea (Voice Isolator 1.5), a 16 kHz, de un tramo del video."""
    def __init__(self, pesos, disp):
        import motor_isolator
        self.i, self.disp = motor_isolator, disp
        self.m = motor_isolator.cargar(pesos, disp)
        self.m.quien = motor_isolator.VOCES["todas"]

    def voz(self, ruta, a, b):
        x = self.i.leer("ffmpeg", ruta, a, b, self.i.SR)
        return a_16k(self.i.separar(self.m, x.mean(0), self.disp)) if x.shape[1] >= self.i.SR else x[0, :0]


def a_16k(x):
    """De 48 a 16 kHz (el motor no trae scipy ni torchaudio): por su espectro, con un respiro en las puntas."""
    import numpy as np
    n, aire = len(x) // 3, 4800
    y = np.pad(x[:n * 3], (aire, aire + (-(n * 3 + 2 * aire)) % 6))
    f = np.fft.rfft(y)[:len(y) // 6 + 1]
    f[-160:] *= np.linspace(1.0, 0.0, 160)
    return (np.fft.irfft(f, len(y) // 3) / 3.0)[aire // 3:aire // 3 + n].astype(np.float32)


def dudosos(segs):
    """[(primera, última)] frases seguidas que piden otra lectura: con eco o de lejos, o leídas con poca seguridad."""
    out = []
    for k, s in enumerate(segs):
        if not (s.get("eco") or s["lp"] < REPASA_LP):
            continue
        if out and out[-1][1] == k - 1 and s["ini"] - segs[k - 1]["fin"] < REPASA_JUNTA_S \
                and s["fin"] - segs[out[-1][0]]["ini"] <= REPASA_LARGO_S:
            out[-1][1] = k
        else:
            out.append([k, k])
    return [(i, j) for i, j in out if sum(len(s["palabras"]) for s in segs[i:j + 1]) >= REPASA_PALABRAS]


def _seguridad(segs):
    n = sum(len(s["palabras"]) for s in segs)
    return (sum(s["lp"] * len(s["palabras"]) for s in segs) / n if n else -9.0), n


def repasar(x, segs, voz, oir, tope_s):
    """(mejora 3055) Lo que el cura dice en una nave que retumba, o el animador debajo de la canción, se entiende mejor con la
    voz ya separada: MEDIDO en el rito de la boda 62 (236 palabras de texto sabido), de 5,1 a 2,1 % de errores. Pero en la fiesta
    a veces quita palabras, y toda ella cuesta su tiempo: solo se repasa lo dudoso (dudosos), y lo nuevo se queda si se leyó
    con la misma seguridad o más y sin perder palabras. voz(a, b): la voz limpia de esos segundos; oir(voz): sus trozos.
    Devuelve (frases, repasados, mejorados)."""
    t0, out, hecho, vistos, mejor = time.time(), [], 0, 0, 0
    for i, j in dudosos(segs):
        if time.time() - t0 > tope_s:
            break
        antes = segs[i - 1]["fin"] if i else -9e9
        sigue = segs[j + 1]["ini"] if j + 1 < len(segs) else 9e9
        ini, fin = segs[i]["ini"], segs[j]["fin"]
        a, b = max(0.0, ini - REPASA_AIRE_S), min(len(x) / SR, fin + REPASA_AIRE_S)
        lo, hi = max(a, (antes + ini) / 2.0), min(b, (fin + sigue) / 2.0)      # lo de la frase de al lado no es suyo
        v = voz(a, b)
        vistos += 1
        trozos = []
        for t in oir(v) if len(v) >= SR // 2 else []:
            suyas = [([round(p[0] + a, 2), round(p[1] + a, 2), p[2]], lp) for p, lp in zip(t["palabras"], t["lp"])
                     if lo <= a + (p[0] + p[1]) / 2.0 <= hi]
            trozos.append({"palabras": [p for p, _lp in suyas], "lp": [lp for _p, lp in suyas]})
        nuevas = frases(trozos)
        (lp0, n0), (lp1, n1) = _seguridad(segs[i:j + 1]), _seguridad(nuevas)
        if n1 >= REPASA_PIERDE * n0 and lp1 >= lp0 - REPASA_BAJA:
            out += segs[hecho:i] + con_eco(x, nuevas)
            hecho = j + 1
            mejor += 1
    return out + segs[hecho:], vistos, mejor


# ------------------------------------------------------------------------------------ quién habla
class Quien:
    def __init__(self, carpeta, disp):
        import torch
        from transformers import AutoModelForAudioFrameClassification, AutoProcessor
        from transformers.utils import logging
        logging.disable_progress_bar()
        self.torch, self.disp = torch, disp
        self.p = AutoProcessor.from_pretrained(carpeta)
        self.m = AutoModelForAudioFrameClassification.from_pretrained(carpeta, dtype=torch.float32).to(disp).eval()

    def turnos(self, x):
        with self.torch.inference_mode():
            e = self.p(x, sampling_rate=SR).to(self.disp, dtype=self.m.dtype)
            r = self.p.extract_speaker_dict(self.m(**e).logits, e["attention_mask"])[0]
        return [[s["Start"], s["End"], str(s["Speaker"])] for s in r if s["End"] - s["Start"] >= 0.2]


# ------------------------------------------------------------------------------------ el proceso
def _vigilar_padre(pid):
    from motor_whisper import _vigilar_padre as vigila
    vigila(pid)


def leer(p):
    import numpy as np
    if p.get("audio") and os.path.isfile(p["audio"]):
        return np.fromfile(p["audio"], np.float32)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", p["ruta"], "-vn", "-af",
                        "aresample=async=1:first_pts=0", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, timeout=600,                      # (first_pts: ver voz_local.sacar_audio)
                       creationflags=0x08000000 if os.name == "nt" else 0)
    x = np.frombuffer(r.stdout, np.float32)
    if not len(x) and r.returncode and not re.search("does not contain any stream|matches no streams",
                                                     (r.stderr or b"").decode("utf-8", "replace")):
        raise RuntimeError("sin audio")
    return x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cohere")
    ap.add_argument("--isolator")
    ap.add_argument("--nemotron")
    ap.add_argument("--padre", type=int, default=0)
    ap.add_argument("--disp", default="")
    ap.add_argument("--prioridad", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    if a.prioridad and os.name == "nt":                          # ver voz_local._prioridad
        import ctypes
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype, k.SetPriorityClass.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_uint32]
        k.SetPriorityClass(k.GetCurrentProcess(), 0x8000)
    if a.padre:
        threading.Thread(target=_vigilar_padre, args=(a.padre,), daemon=True).start()
    ia = {}

    def cabe_limpia():
        if disp != "cuda":
            return disp == "mps"
        suya = torch.cuda.memory_reserved() - torch.cuda.memory_allocated()
        return "limpia" in ia or (torch.cuda.mem_get_info()[0] + suya) / 2.0 ** 30 >= REPASA_GB

    def decir(d):
        sys.stdout.write(json.dumps(d, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    try:
        import torch
        disp = a.disp or ("cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "")
        if not disp and a.cohere:
            raise RuntimeError("sin tarjeta")
        disp = disp or "cpu"                                     # quién habla va también en el procesador (chica y rápida)
        if disp == "cpu":
            torch.set_num_threads(max(2, min(8, (os.cpu_count() or 4) // 3)))
        if a.cohere:
            ia["escribe"] = Escribe(a.cohere, disp)
        decir({"listo": 1, "disp": disp})
    except Exception as ex:
        decir({"listo": 0, "error": ("%s: %s" % (ex.__class__.__name__, ex))[:300]})
        return
    for linea in sys.stdin:
        try:
            p = json.loads(linea)
        except ValueError:
            continue
        if p.get("fin"):
            break
        try:
            if p.get("voces"):
                if "quien" not in ia:
                    ia["quien"] = Quien(a.nemotron, disp)
                res = {"turnos": ia["quien"].turnos(leer({"audio": p["voces"]}))}
            else:
                x = leer(p)
                if len(x) < SR // 2:
                    res = {"segmentos": [], "sin_audio": 1}
                else:
                    segs, idioma = ia["escribe"].escribir(x, bool(p.get("detectar")))
                    segs = con_eco(x, segs)
                    res = {"segmentos": segs, "idioma": idioma, "motor": "cohere"}
                    if a.isolator and p.get("ruta") and dudosos(segs) and cabe_limpia():
                        t0 = time.time()
                        try:
                            if "limpia" not in ia:
                                ia["limpia"] = Limpia(a.isolator, disp)
                            res["segmentos"], n, m = repasar(
                                x, segs, lambda i, j: ia["limpia"].voz(p["ruta"], i, j),
                                lambda v: ia["escribe"].oir(v, idioma), max(40.0, 0.6 * len(x) / SR))
                            res["repaso"] = [n, m, round(time.time() - t0, 1)]
                        except Exception as ex:              # lo ya leído vale igual
                            res["repaso"] = [0, 0, round(time.time() - t0, 1), str(ex)[:120]]
                        if disp == "cuda":
                            torch.cuda.empty_cache()
        except Exception as ex:
            res = {"error": ("%s: %s" % (ex.__class__.__name__, ex))[:300]}
            if "out of memory" in res["error"].lower():
                torch.cuda.empty_cache()
        decir(res)


if __name__ == "__main__":
    main()

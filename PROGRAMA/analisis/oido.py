# -*- coding: utf-8 -*-
"""
oido.py - (1.5.9) El oido del programa: earshot (github.com/Leonxlnx/earshot) escucha el audio sin internet (en la
  tarjeta si hay NVIDIA, desde el 4-dic; si no, en la CPU).

  - Analisis: cada toma en ventanas de 8 s cada 4 s con el clasificador de AudioSet (AST, 527 sonidos): aplausos,
    vitores, risas, llanto, habla, musica y campanas (0-1). Queda en el cache del analisis («oido») y el armado lo usa
    para encontrar los momentos emotivos (build_trailers.emocion). Nunca para descartar una toma.
  - Entrega: clics sueltos, saturacion digital y huecos de silencio en el audio de cada video final (el detector de
    clics de earshot, aqui con numpy: no necesita earshot), para marcarlos en la linea de DaVinci.

earshot vive en su propio Python (uv tool install): aqui solo se busca ese Python y se le da un script (AYUDANTE) que
carga el modelo una vez. El audio lo decodifica ffmpeg por tuberia, sin la cache de audio de earshot (guardaria GB).
Sin earshot no pasa nada: el programa sigue como antes. Calibrado con la boda del 7-nov: el aplauso real da 0,68;
«Crowd» da 0,3 en cualquier toma de la pista de baile (por eso no cuenta como vitores).
"""
import os
import json
import time
import shutil
import threading
import subprocess

import rutas

VERSION = 1                     # sube si cambia lo que se escucha: las tomas se vuelven a escuchar solas
VENTANA_S = 8.0
PASO_S = 4.0
PISO_AFINAR = 0.05              # (los umbrales de «se oye» van de 0,2 a 0,3)
MIN_DUR_S = 2.0
SIN_RESPUESTA_S = 900           # earshot callado 15 min (la 1a vez baja su modelo, 1 GB): se sigue sin el
HILOS = max(2, min(8, (os.cpu_count() or 4) * 2 // 3))      # 12 hilos -> 8 (medido: 0,61 s por ventana; con 16, 0,80)
# (27-nov) con [listen]: la instalacion base de earshot NO trae torch y sin el no escucha nada (lo dice su propio error)
INSTALAR = 'uv tool install --force "earshot[listen] @ git+https://github.com/Leonxlnx/earshot"'
PAGINA = "https://github.com/Leonxlnx/earshot"

# grupos de sonidos de AudioSet: vale el maximo de sus etiquetas
GRUPOS = {
    "aplausos": ["Applause", "Clapping"],
    "vitores": ["Cheering", "Whoop", "Yell", "Shout", "Children shouting"],
    "risas": ["Laughter", "Giggle", "Chuckle, chortle", "Belly laugh", "Snicker"],
    "llanto": ["Crying, sobbing", "Whimper"],
    "habla": ["Speech", "Male speech, man speaking", "Female speech, woman speaking", "Conversation",
              "Narration, monologue"],
    "musica": ["Music", "Singing", "Wedding music", "Choir"],
    "campanas": ["Church bell", "Change ringing (campanology)"],
}
UMBRAL = {"aplausos": 0.3, "vitores": 0.25, "risas": 0.2, "llanto": 0.2, "campanas": 0.3}     # «se oye» desde aqui
NOMBRE = {"aplausos": "aplausos", "vitores": "vítores", "risas": "risas", "llanto": "llanto", "campanas": "campanas"}

AYUDANTE = r'''# -*- coding: utf-8 -*-
# Lo escribe y lo corre «Trailer automatico» (analisis/oido.py) con el Python de earshot. No se edita a mano.
import os, sys, json, threading, subprocess
import numpy as np

SIN_VENTANA = 0x08000000 if os.name == "nt" else 0


def espectro_rapido(disp="cpu"):
    """(4-dic) El espectrograma de transformers (audio_utils.spectrogram, el que usan AST y CLAP sin torchaudio) va cuadro
    a cuadro en Python; este hace lo mismo de una vez con torch (mismo float64, mismo redondeo a complex64). MEDIDO en
    2 min de una toma real: CLAP 0,5-1,3 -> 0,11-0,16 s y AST 1,2-1,5 -> 0,05-0,08 s; diferencia 4e-6. Lo que no cubre (otro power, dither...) va al original.
    (22-dic, mejora 2571; MEDIDO: en las 50 tomas de un XV, 81 min, el procesador gastaba 19 de los 54 s en esto)
    disp="cuda": el mismo calculo, en la tarjeta."""
    import math
    import importlib
    import torch
    from transformers import audio_utils
    original = getattr(audio_utils.spectrogram, "_original", audio_utils.spectrogram)
    donde = [disp]

    def spectrogram(*a, **k):
        try:
            return en(donde[0], *a, **k)
        except Exception:
            if donde[0] == "cpu":
                raise
            donde[0] = "cpu"                             # sin memoria de video: sigue en el procesador
            return en("cpu", *a, **k)

    def en(d, waveform, window, frame_length, hop_length, fft_length=None, power=1.0, center=True, pad_mode="reflect",
           onesided=True, dither=0.0, preemphasis=None, mel_filters=None, mel_floor=1e-10, log_mel=None, reference=1.0,
           min_value=1e-10, db_range=None, remove_dc_offset=False, dtype=np.float32):
        x = np.asarray(waveform)
        if (dither or not onesided or power != 2.0 or mel_filters is None or log_mel not in ("log", "dB")
                or db_range is not None or x.ndim != 1 or len(window) != frame_length):
            return original(waveform, window, frame_length, hop_length, fft_length=fft_length, power=power,
                            center=center, pad_mode=pad_mode, onesided=onesided, dither=dither,
                            preemphasis=preemphasis, mel_filters=mel_filters, mel_floor=mel_floor, log_mel=log_mel,
                            reference=reference, min_value=min_value, db_range=db_range,
                            remove_dc_offset=remove_dc_offset, dtype=dtype)
        fft_length = fft_length or frame_length
        x = x.astype(np.float64)
        if center:
            x = np.pad(x, [(frame_length // 2, frame_length // 2)], mode=pad_mode)
        n = int(1 + math.floor((x.size - frame_length) / hop_length))
        if n < 1:
            return original(waveform, window, frame_length, hop_length, fft_length=fft_length, power=power,
                            center=False, onesided=onesided, preemphasis=preemphasis, mel_filters=mel_filters,
                            mel_floor=mel_floor, log_mel=log_mel, reference=reference, min_value=min_value,
                            remove_dc_offset=remove_dc_offset, dtype=dtype)
        fr = torch.from_numpy(x).to(d).unfold(0, frame_length, hop_length)[:n]
        if remove_dc_offset:
            fr = fr - fr.mean(1, keepdim=True)
        if preemphasis is not None:
            fr = torch.cat([fr[:, :1] * (1 - preemphasis), fr[:, 1:] - preemphasis * fr[:, :-1]], 1)
        fr = fr * torch.from_numpy(np.asarray(window, np.float64)).to(d)
        s = torch.fft.rfft(fr, n=fft_length).to(torch.complex64)
        p = s.abs().double() ** 2
        m = torch.clamp(torch.from_numpy(np.asarray(mel_filters, np.float64)).to(d).T @ p.T, min=mel_floor)
        if log_mel == "log":
            m = torch.log(m)
        else:
            m = 10.0 * torch.log10(torch.clamp(m, min=min_value)) - 10.0 * math.log10(max(reference, min_value))
        return m.cpu().numpy().astype(dtype)
    spectrogram._original = original
    audio_utils.spectrogram = spectrogram
    for nombre in ("transformers.models.clap.feature_extraction_clap",
                   "transformers.models.audio_spectrogram_transformer.feature_extraction_audio_spectrogram_transformer"):
        try:
            importlib.import_module(nombre).spectrogram = spectrogram
        except Exception:
            pass
    return donde


def traer_earshot(pkg):
    # (4-dic) con el Python del motor de IA (torch con CUDA): de la instalacion de earshot solo su paquete; torch,
    # transformers y numpy salen del motor (mezclar los dos site-packages rompe las extensiones compiladas)
    import importlib.util
    spec = importlib.util.spec_from_file_location("earshot", os.path.join(pkg, "__init__.py"),
                                                  submodule_search_locations=[pkg])
    mod = importlib.util.module_from_spec(spec)
    sys.modules["earshot"] = mod
    spec.loader.exec_module(mod)


class EnTarjeta:
    """El modelo de earshot en la tarjeta: entra lo de la CPU y sale a la CPU (earshot hace .numpy() al final).
    Medido (4-dic, RTX 5070 Ti): AST de una toma de 130 s, 34 s en el procesador y 2,7 s aqui. Sin memoria de video
    (Gemma la llena) vuelve al procesador y sigue."""
    def __init__(self, m):
        import torch
        self.torch, self.m, self.gpu = torch, m.to("cuda"), True

    def _correr(self, fn, kw):
        torch = self.torch
        if self.gpu:
            try:
                o = getattr(self.m, fn)(**{k: (v.to("cuda") if hasattr(v, "to") else v) for k, v in kw.items()})
                if torch.is_tensor(o):
                    return o.cpu()
                for k in ("logits", "pooler_output"):
                    if getattr(o, k, None) is not None:
                        setattr(o, k, getattr(o, k).cpu())
                return o
            except torch.OutOfMemoryError:
                self.gpu = False
                self.m.to("cpu", torch.float32)          # en el procesador, siempre con toda la precision
                torch.cuda.empty_cache()
        return getattr(self.m, fn)(**{k: (v.float() if hasattr(v, "is_floating_point") and v.is_floating_point() else v)
                                      for k, v in kw.items()})

    def __call__(self, **kw):
        return self._correr("__call__", kw)

    def get_audio_features(self, **kw):
        return self._correr("get_audio_features", kw)

    def get_text_features(self, **kw):
        return self._correr("get_text_features", kw)

    def __getattr__(self, n):
        return getattr(self.m, n)


def a_tarjeta(t, modelo):
    if t.get("tarjeta") and not isinstance(modelo.model, EnTarjeta):
        try:
            import torch
            # con menos de 2 GB libres (Gemma u otro programa ya la llenan) Windows pasa lo que no cabe a la RAM y todo
            # lo de la tarjeta se arrastra, Gemma tambien: entonces se queda en el procesador
            if torch.cuda.is_available() and torch.cuda.mem_get_info()[0] >= float(t.get("libre_gb") or 2) * 2 ** 30:
                modelo.model = EnTarjeta(modelo.model)
            else:
                t["tarjeta"] = False
                sys.stderr.write("sin tarjeta: poca memoria de video libre" + chr(10))
        except Exception as ex:
            sys.stderr.write("sin tarjeta: %s" % ex + chr(10))


def libre_gb():
    # GB de video libres, sin abrir sesion en la tarjeta (solo abrirla ya ocupa medio GB)
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True,
                           text=True, timeout=10, stdin=subprocess.DEVNULL, creationflags=SIN_VENTANA)
        return float(r.stdout.split()[0]) / 1024.0
    except Exception:
        import torch
        return torch.cuda.mem_get_info()[0] / 2.0 ** 30


class Sitio:
    """(24-dic, mejora 2940) Los dos modelos entran a la tarjeta YA en media precision y sin lo que no se usa (la parte de
    CLAP que lee texto, la mitad de su peso: las frases se leen una vez, antes, en el procesador), con un TOPE del que no
    pueden pasar. Entran cuando de verdad caben: si no hay sitio (la IA grande a media tanda) se espera un poco, esa toma va
    en el procesador y antes de la siguiente se vuelve a mirar, en vez de quedarse alli todo el evento."""
    def __init__(self, t, donde, *modelos):
        self.t, self.modelos, self.dentro, self.lote, self.veces = t, [x for x in modelos if x is not None], False, 8, 0
        self.donde, self.cabe = donde or ["cpu"], int(t.get("lote") or 16)
        self.pide, self.paciencia = float(t.get("libre_gb") or 2.0), float(t.get("espera_s") or 0.0)

    def hay(self, espera):
        # en el procesador un minuto de sonido son uno o dos de reloj, y con el equipo lleno mas: vale la pena esperar un
        # poco (como mucho `espera_s` en todo el evento; las tomas van de la mas larga a la mas corta)
        import time
        t0 = time.time()
        while True:
            hay, paso = libre_gb(), time.time() - t0
            if hay >= self.pide or paso >= min(espera, self.paciencia):
                self.paciencia = max(0.0, self.paciencia - paso)
                return hay
            decir(vivo=1)
            time.sleep(1.0)

    def entrar(self, dur=0.0):
        t = self.t
        if self.dentro and all(x.model.gpu for x in self.modelos):
            return True
        if not t.get("tarjeta"):
            return False
        try:
            import torch
            if self.dentro:                              # uno se quedo sin memoria a media toma: fuera los dos, y otra vez
                self.salir()                             # con la mitad de ventanas a la vez
                self.cabe = max(4, self.cabe // 2)
            if self.veces and not t.get("vuelve"):
                return False
            hay = self.hay(min(30.0, dur))
            if hay < self.pide or not torch.cuda.is_available():
                t["tarjeta"] = bool(t.get("vuelve")) and hay < self.pide      # («vuelve»: se mira otra vez en cada toma)
                return False
            if t.get("tope_gb"):
                torch.cuda.set_per_process_memory_fraction(
                    min(1.0, float(t["tope_gb"]) * 2 ** 30 / torch.cuda.get_device_properties(0).total_memory))
            media = t.get("media", True) and torch.cuda.is_bf16_supported(including_emulation=False)
            self.donde[0] = "cuda" if t.get("media", True) else "cpu"      # y el espectrograma, donde esten ellos
            for x in self.modelos:
                m = x.model.m if isinstance(x.model, EnTarjeta) else x.model
                x.model = EnTarjeta(m.to(torch.bfloat16) if media else m)
                x.dtype = torch.bfloat16 if media else torch.float32
            self.dentro, self.lote = True, self.cabe if hay >= self.pide + 1.0 else min(8, self.cabe)
            self.veces += 1
            return True
        except Exception as ex:
            sys.stderr.write("sin tarjeta: %s" % ex + chr(10))
            self.salir()
            t["tarjeta"] = False
            return False

    def salir(self):
        import torch
        for x in self.modelos:
            if isinstance(x.model, EnTarjeta):
                x.model.m.to("cpu", torch.float32)
                x.model = x.model.m
            x.dtype = torch.float32
        if self.dentro or self.veces:
            torch.cuda.empty_cache()
        self.donde[0], self.dentro, self.lote = "cpu", False, 8


def sin_texto(c):
    # la parte de CLAP que lee frases (medio GB) no hace falta para oir: ya se leyeron
    import torch
    for n in ("text_model", "text_projection"):
        if hasattr(c.model, n):
            setattr(c.model, n, torch.nn.Identity())



def decir(**k):
    sys.stdout.write(json.dumps(k) + "\n")
    sys.stdout.flush()


def vivo(pid):
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x00100000, False, pid)            # SYNCHRONIZE
        if not h:
            return False
        try:
            return k.WaitForSingleObject(h, 0) != 0          # 0 = ya termino
        finally:
            k.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True


def vigilar_padre(pid):
    # si el programa se cierra, aqui se termina tambien: no queda un proceso suelto. (No se lee la tuberia de entrada:
    # en Windows, con un hilo leyendola, cualquier subprocess que la herede se traba)
    import time
    while True:
        time.sleep(5)
        if not vivo(pid):
            os._exit(0)


def ffmpeg(t, ruta, sr, formato):
    return [t["ffmpeg"], "-hide_banner", "-nostats", "-loglevel", "error", "-nostdin", "-i", ruta, "-map", "0:a:0",
            "-vn", "-ac", "1", "-ar", str(sr), "-f", formato, "-"]


def escuchar(t):
    from earshot import audio
    from earshot.models import ast
    m = ast.get()
    a_tarjeta(t, m)
    try:
        espectro_rapido()
    except Exception as ex:
        sys.stderr.write("espectrograma de siempre: %s" % ex + chr(10))
    grupos = {g: [m.index[l] for l in labs if l in m.index] for g, labs in t["grupos"].items()}
    decir(listo=True, faltan=[l for labs in t["grupos"].values() for l in labs if l not in m.index])
    sr, ven, paso = 16000, float(t["ventana"]), float(t["paso"])
    solo_clap = set(t.get("solo_clap") or [])
    for ruta in t["tomas"]:
        if ruta in solo_clap:                        # lo de AudioSet ya estaba: solo el oido nuevo
            oir_clap(t, ruta)
            continue
        try:
            r = subprocess.run(ffmpeg(t, ruta, sr, "s16le"), capture_output=True, stdin=subprocess.DEVNULL,
                               creationflags=SIN_VENTANA)
            x = np.frombuffer(r.stdout[:len(r.stdout) // 2 * 2], dtype=np.int16)
            dur = len(x) / float(sr)
            if dur < 0.5:
                decir(ruta=ruta, error="sin audio")
                continue
            inicios = np.arange(0.0, max(0.01, dur - ven / 2.0), paso)
            n = len(inicios)

            def medir(cuales):
                out = []
                for k in range(0, len(cuales), 32):
                    trozos = [audio.resample(x[int(a * sr):int((a + ven) * sr)].astype(np.float32) / 32768.0, sr,
                                             audio.SR) for a in inicios[cuales[k:k + 32]]]
                    out.append(np.asarray(m.probs(trozos, batch=8)))
                    decir(vivo=1)
                return np.concatenate(out)
            # primero una ventana si y otra no (sin solape: se oye todo el audio una vez); las de en medio solo donde
            # una vecina oyo algo de lo que interesa. Lo demas, el promedio de sus vecinas (su audio ya se escucho)
            pares, nones = list(range(0, n, 2)), list(range(1, n, 2))
            Pp = medir(pares)
            P = np.zeros((n, Pp.shape[1]), dtype=np.float32)
            P[pares] = Pp
            interes = sorted({i for g in t.get("afinar") or [] for i in grupos.get(g, [])})
            piso = float(t.get("piso") or 0.0)
            if interes and piso > 0:
                algo = P[:, interes].max(1) >= piso
                oir = [k for k in nones if algo[k - 1] or (k + 1 < n and algo[k + 1])]
            else:
                oir = nones
            if oir:
                P[oir] = medir(oir)
            for k in set(nones) - set(oir):
                P[k] = (P[k - 1] + P[k + 1]) / 2.0 if k + 1 < n else P[k - 1]
            decir(ruta=ruta, dur=round(dur, 2), series={
                g: [round(float(v), 2) for v in (P[:, idx].max(1) if idx else np.zeros(len(P)))]
                for g, idx in grupos.items()})
        except Exception as ex:
            decir(ruta=ruta, error=("%s: %s" % (ex.__class__.__name__, ex))[:200])
            continue
        oir_clap(t, ruta)


CLAP = {"malo": None}


def con_latido(fn):
    # lo largo (la 1a vez CLAP baja su modelo, ~600 MB) en un hilo, diciendo «vivo» cada 5 s: el vigia no lo corta
    r = {}

    def corre():
        try:
            r["v"] = fn()
        except Exception as ex:
            r["e"] = ex
    h = threading.Thread(target=corre, daemon=True)
    h.start()
    while h.is_alive():
        h.join(5)
        if h.is_alive():
            decir(vivo=1)
    if "e" in r:
        raise r["e"]
    return r.get("v")


def _limpiar_decodificado(antes):
    # earshot guarda el audio de cada toma decodificado (cientos de MB por toma): se borra lo que dejo esta toma
    d = os.path.join(os.environ.get("EARSHOT_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "earshot"),
                     "decoded")
    try:
        for f in os.listdir(d):
            if f not in antes:
                try:
                    os.remove(os.path.join(d, f))
                except OSError:
                    pass
    except OSError:
        pass


def _decodificados():
    d = os.path.join(os.environ.get("EARSHOT_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "earshot"),
                     "decoded")
    try:
        return set(os.listdir(d))
    except OSError:
        return set()


def oir_clap(t, ruta):
    # (2-dic) el oido nuevo de earshot 1.0 (CLAP): busca cada sonido por su descripcion en toda la toma y dice si de
    # verdad esta («strong», «plausible»): oye bajo la musica lo que el clasificador de AudioSet no
    if not t.get("clap"):
        return
    if CLAP["malo"]:
        decir(ruta=ruta, clap_error=CLAP["malo"])
        return
    antes = _decodificados()
    try:
        from earshot import api
        if t.get("tarjeta"):
            from earshot.models import clap
            con_latido(lambda: a_tarjeta(t, clap.get()))
        out = {}
        for g, q in t["clap"].items():
            res = con_latido(lambda: api.find(ruta, q, top=int(t.get("clap_top") or 3)))
            out[g] = [[round(float(s["start"]), 2), round(float(s["end"]), 2), round(float(s.get("z") or 0), 2),
                       s.get("verdict")] for s in (res or {}).get("segments") or []
                      if s.get("verdict") in ("strong", "plausible")]
        decir(ruta=ruta, clap=out)
    except Exception as ex:
        msg = ("%s: %s" % (ex.__class__.__name__, ex))[:200]
        if "cache" in msg or "download" in msg.lower() or "offline" in msg.lower() or "Missing" in msg:
            CLAP["malo"] = msg                       # sin su modelo no se insiste con cada toma
        decir(ruta=ruta, clap_error=msg)
    finally:
        _limpiar_decodificado(antes)


def tramos_finos(S, f):
    # ventanas seguidas que pasan el umbral -> [[ini, fin, z, veredicto]]; z >= 3 = «strong», >= 2.5 = «plausible»
    ven, paso, alto, bajo = f["ventana"], f["paso"], f["alto"], f["bajo"]
    out, k, n = [], 0, len(S)
    while k < n:
        if S[k] < bajo:
            k += 1
            continue
        j = k
        while j + 1 < n and S[j + 1] >= bajo:
            j += 1
        s = float(S[k:j + 1].max())
        z = 3.0 + (s - alto) * 0.5 if s >= alto else 2.5 + 0.49 * (s - bajo) / max(1e-6, alto - bajo)
        orilla = (ven - paso) / 2.0                      # la ventana de la punta casi siempre lo oye a medias
        out.append([round(k * paso + (orilla if k else 0.0), 2), round(j * paso + ven - orilla, 2), round(z, 2),
                    "strong" if s >= alto else "plausible"])
        k = j + 1
    return sorted(sorted(out, key=lambda x: -x[2])[:int(f.get("top") or 12)])


def escuchar_fino(t):
    """(22-dic, mejoras 2570 y 2571) Las dos IA oyen lo mismo de una sola lectura del audio: el clasificador (AST) hace sus
    series de 8 s de siempre y, en ventanas de 5 s cada 2,5 s, se suma lo que dice (media del logit de sus etiquetas) con
    lo que dice CLAP por CONTRASTE (cuanto se parece a «gente riendo» MENOS lo que se parece a alguien hablando, musica o
    ruido). earshot.api.find comparaba con efectos de cine, no con voz ni musica: una silaba o una cancion salian «risas»."""
    import queue, time
    t0 = time.time()
    from earshot.models import ast, clap
    fino = t["fino"]
    m = ast.get()
    c, malo = None, None
    try:
        c = con_latido(clap.get)
    except Exception as ex:                              # sin su modelo quedan las series de siempre
        malo = ("%s: %s" % (ex.__class__.__name__, ex))[:200]
    donde = None
    try:
        donde = espectro_rapido()
    except Exception as ex:
        sys.stderr.write("espectrograma de siempre: %s" % ex + chr(10))
    grupos = {g: [m.index[l] for l in labs if l in m.index] for g, labs in t["grupos"].items()}
    decir(listo=True, faltan=[l for labs in t["grupos"].values() for l in labs if l not in m.index])
    if not malo:
        try:
            dice = {g: c.embed_text(q).T for g, q in fino["dice"].items()}
            contra = c.embed_text(fino["contra"]).T
            suyo = {g: c.embed_text(f["contra"]).T for g, f in fino["suma"].items() if f.get("contra")}
        except Exception as ex:                          # (23-dic) y si no puede leer sus frases, tambien quedan
            malo = ("%s: %s" % (ex.__class__.__name__, ex))[:200]
    if c is not None:
        sin_texto(c)
    sitio = Sitio(t, donde, m, c)
    reloj = {"leer": 0.0, "sonidos": 0.0, "clap": 0.0, "sitio": 0.0, "arranque": time.time() - t0, "en_tarjeta": 0, "tomas": 0}
    sr, ven, paso, solo = 48000, float(t["ventana"]), float(t["paso"]), set(t.get("solo_clap") or [])
    fv, fp = float(fino["ventana"]), float(fino["paso"])
    cola = queue.Queue(1)                                # mientras se escucha una toma, ffmpeg ya lee la siguiente

    def leer():
        for ruta in t["tomas"]:
            try:
                r = subprocess.run(ffmpeg(t, ruta, sr, "s16le"), capture_output=True, stdin=subprocess.DEVNULL,
                                   creationflags=SIN_VENTANA)
                x = np.frombuffer(r.stdout[:len(r.stdout) // 2 * 2], dtype=np.int16)
            except Exception as ex:
                x = ex
            cola.put((ruta, x))
        cola.put(None)
    threading.Thread(target=leer, daemon=True).start()

    def trozos(x, inicios, largo):
        return [np.pad(s, (0, max(0, 4800 - len(s)))) for s in
                (x[int(a * sr):int((a + largo) * sr)].astype(np.float32) / 32768.0 for a in inicios)]

    def por_partes(fn, x, inicios, largo):
        out, h = [], time.time()
        for k in range(0, len(inicios), 64):             # de 64 en 64: una toma de una hora no llena la RAM
            out.append(np.asarray(fn(trozos(x, inicios[k:k + 64], largo), batch=sitio.lote)))
            decir(vivo=1)
        reloj["sonidos" if fn == m.probs else "clap"] += time.time() - h
        return np.concatenate(out)

    def contrastes(E):
        # cuanto se parece cada ventana a cada sonido MENOS cuanto se parece a lo contrario (lo de todos y lo suyo) y, si se
        # parece mas a otra cosa con la que se confunde («menos»), menos esa diferencia
        K, M, D = (E @ contra).max(1), {g: (E @ q).mean(1) for g, q in dice.items()}, {}
        for g, f in fino["suma"].items():
            k = np.maximum(K, (E @ suyo[g]).max(1)) if g in suyo else K
            D[g] = M[g] - k - sum(p * np.maximum(0.0, M[o] - M[g]) for o, p in (f.get("menos") or {}).items())
        return D

    def en_bruto(P):
        P = np.clip(P, 1e-6, 1 - 1e-6)
        return np.log(P / (1 - P))

    def de_cerca(x, dur, ini, S, g, f):
        # (24-dic, mejora 2943) lo que dura un segundo se pierde en una ventana de 5: donde podria haber algo se oye otra vez
        # de 2 en 2 s, y manda eso
        q = f["cerca"]
        v, paso = float(q["ventana"]), float(q["paso"])
        ks = sorted({k for a in ini[S >= q["desde"]] for k in range(int(np.ceil(a / paso)), int((a + fv - v) / paso + 1e-6) + 1)
                     if k * paso + v / 2.0 <= dur})
        if ks and q.get("callado"):
            # una risa sobresale: lo mas callado de la toma no cuenta (VISTO: el silencio de una iglesia salia «risas»)
            y = x[::4]
            h = sr // 80                                 # 50 ms
            e = y[:max(h, len(y) // h * h)].astype(np.float32)
            e = 10.0 * np.log10((np.pad(e, (0, -len(e) % h)).reshape(-1, h) ** 2).mean(1) + 1e-3)
            suena = np.array([np.percentile(e[int(k * paso * 20):int((k * paso + v) * 20) + 1], 90)
                              for k in range(max(ks[-1] + 1, int((dur - v / 2.0) / paso)))])
            ks = [k for k in ks if suena[k] >= np.median(suena) + float(q["callado"])]
        if not ks:
            return []
        ini2 = np.array(ks) * paso
        S2 = np.full(ks[-1] + 1, -99.0)
        S2[ks] = (en_bruto(por_partes(m.probs, x, ini2, v))[:, grupos[g]].mean(1)
                  + f["peso"] * contrastes(por_partes(c.embed_audio, x, ini2, v))[g])
        return tramos_finos(S2, dict(f, **dict(q, top=fino.get("top"))))
    while True:
        h = time.time()
        r = cola.get()
        reloj["leer"] += time.time() - h                 # lo que se espera al audio (se lee mientras se escucha)
        if r is None:
            break
        ruta, x = r
        reloj["tomas"] += 1
        h = time.time()
        reloj["en_tarjeta"] += int(sitio.entrar(0.0 if isinstance(x, Exception) else len(x) / float(sr)))
        reloj["sitio"] += time.time() - h
        # (23-dic) la que ya tiene sus series y solo esperaba a CLAP no las pierde porque hoy no se pueda leer
        Pp, fallo = None, "clap_error" if ruta in solo else "error"
        try:
            if isinstance(x, Exception):
                raise x
            dur = len(x) / float(sr)
            if dur < 0.5:
                decir(ruta=ruta, **{fallo: "sin audio"})
                continue
            if ruta not in solo:
                inicios = np.arange(0.0, max(0.01, dur - ven / 2.0), paso)
                n = len(inicios)
                pares, nones = list(range(0, n, 2)), list(range(1, n, 2))
                Pp = por_partes(m.probs, x, inicios[pares], ven)
                P = np.zeros((n, Pp.shape[1]), dtype=np.float32)
                P[pares] = Pp
                interes = sorted({i for g in t.get("afinar") or [] for i in grupos.get(g, [])})
                piso = float(t.get("piso") or 0.0)
                oir = nones
                if interes and piso > 0:
                    algo = P[:, interes].max(1) >= piso
                    oir = [k for k in nones if algo[k - 1] or (k + 1 < n and algo[k + 1])]
                if oir:
                    P[oir] = por_partes(m.probs, x, inicios[oir], ven)
                for k in set(nones) - set(oir):
                    P[k] = (P[k - 1] + P[k + 1]) / 2.0 if k + 1 < n else P[k - 1]
                decir(ruta=ruta, dur=round(dur, 2), series={
                    g: [round(float(v), 2) for v in (P[:, idx].max(1) if idx else np.zeros(len(P)))]
                    for g, idx in grupos.items()})
        except Exception as ex:
            decir(ruta=ruta, **{fallo: ("%s: %s" % (ex.__class__.__name__, ex))[:200]})
            continue
        if malo:
            decir(ruta=ruta, clap_error=malo)
            continue
        try:
            ini = np.arange(max(1, int(np.ceil((dur - fv / 2.0) / fp)))) * fp
            D = contrastes(por_partes(c.embed_audio, x, ini, fv))
            # el clasificador solo repasa donde puede salir algo: segun lo que ya dijo de las ventanas de 8 s que tocan esta
            # (con `margen` de sobra; MEDIDO: 1 de cada 6 y no se pierde ninguna de las que cuentan) o, si esas no se
            # oyeron en esta vuelta o no la cubren, segun lo mas que podria llegar a decir (`techo`)
            ver = np.zeros(len(ini), bool)
            cubre = 0.0 if Pp is None else len(Pp) * 2.0 * paso
            for g, d in D.items():
                p8 = np.full(len(ini), float(fino["techo"]))
                f = fino["suma"][g]
                if cubre:
                    l8 = en_bruto(Pp[:, grupos[g]]).mean(1)
                    for k in np.where(ini + fv / 2.0 <= cubre)[0]:
                        p8[k] = l8[int(ini[k] // (2 * paso)):int((ini[k] + fv - 0.01) // (2 * paso)) + 1].max() + fino["margen"]
                ver |= d * f["peso"] + p8 >= (f["cerca"]["desde"] if f.get("cerca") else f["bajo"])
            L = np.full((len(ini), len(m.labels)), 1e-6, np.float32)
            if ver.any():
                L[ver] = por_partes(m.probs, x, ini[ver], fv)
            L, out = en_bruto(L), {}
            for g, d in D.items():
                f = fino["suma"][g]
                S = L[:, grupos[g]].mean(1) + f["peso"] * d
                out[g] = de_cerca(x, dur, ini, S, g, f) if f.get("cerca") else \
                    tramos_finos(S, dict(f, ventana=fv, paso=fp, top=fino.get("top")))
            decir(ruta=ruta, clap=out)
        except Exception as ex:
            decir(ruta=ruta, clap_error=("%s: %s" % (ex.__class__.__name__, ex))[:200])
    reloj = dict({k: round(v, 1) for k, v in reloj.items()}, lote=sitio.lote)
    if sitio.veces:
        try:
            import torch
            reloj["memoria_gb"] = round(torch.cuda.max_memory_reserved() / 2.0 ** 30, 2)
        except Exception:
            pass
    sys.stderr.write("tiempos: %s" % json.dumps(reloj) + chr(10))
    decir(tiempos=reloj)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        tarea = json.load(f)
    if tarea.get("earshot_pkg"):
        traer_earshot(tarea["earshot_pkg"])
    if tarea.get("padre"):
        threading.Thread(target=vigilar_padre, args=(int(tarea["padre"]),), daemon=True).start()
    if tarea.get("fino") and tarea.get("clap"):
        escuchar_fino(tarea)
    else:
        escuchar(tarea)
    decir(fin=True)
'''


def python_earshot():
    """El Python de earshot (el de «uv tool install»), o None si no esta instalado."""
    propio = os.environ.get("TRAILER_EARSHOT_PY")
    if propio:
        return propio if os.path.isfile(propio) else None
    dirs = [os.environ.get("UV_TOOL_DIR")]
    if rutas.ES_WIN:
        dirs.append(os.path.join(os.environ.get("APPDATA", ""), "uv", "tools"))
    else:
        dirs.append(os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "uv", "tools"))
    for d in dirs:
        if d:
            py = os.path.join(d, "earshot", "Scripts", "python.exe") if rutas.ES_WIN else \
                os.path.join(d, "earshot", "bin", "python")
            if os.path.isfile(py):
                return py
    # (25-dic) el que viene con el instalador, dentro del motor de las IA (paquete_ia.py): antes, un cliente se quedaba sin oído
    try:
        py = __import__("ia_propia").python_torch()
        return py if py and _paquete_earshot(py) else None
    except Exception:
        return None


def carpeta_cache():
    """Donde guarda earshot sus modelos (hf) y, si alguien lo usa a mano, audio decodificado (decoded): la del equipo, si ya los tiene,
    o la que viene con el instalador (DATOS/ia/earshot)."""
    suya, propia = os.path.join(os.path.expanduser("~"), ".cache", "earshot"), os.path.join(rutas.DATOS, "ia", "earshot")
    return os.environ.get("EARSHOT_HOME") or (propia if os.path.isdir(os.path.join(propia, "hf")) and
                                              not os.path.isdir(os.path.join(suya, "hf")) else suya)


def _sitios(py):
    """Las carpetas de librerías de ese Python: la de un entorno (Scripts/python.exe) o la de un motor (python/python.exe)."""
    import glob
    raiz = os.path.dirname(os.path.dirname(py))
    return [os.path.join(raiz, "Lib", "site-packages"), os.path.join(os.path.dirname(py), "Lib", "site-packages")] + \
        glob.glob(os.path.join(raiz, "lib", "python*", "site-packages"))


def _puede_escuchar(py):
    """¿El Python de earshot trae torch? (sin el se cae al cargar el modelo de sonidos)"""
    return any(os.path.isdir(os.path.join(x, "torch")) for x in _sitios(py))


def estado():
    """(texto, listo) para Ajustes."""
    py = python_earshot()
    if not py:
        return ("No está instalado (es opcional): con él, el programa escucha aplausos, vítores y risas en cada toma "
                "para elegir mejor los momentos.", False)
    if not os.environ.get("TRAILER_EARSHOT_PY") and not _puede_escuchar(py):
        return ("Está instalado a medias (le falta su parte de escuchar): así no oye nada y el ambiente real del evento "
                "no entra. Instálalo otra vez con el comando de «Cómo instalarlo».", False)
    hf = os.path.join(carpeta_cache(), "hf")
    bajado = os.path.isdir(hf) and any("ast-finetuned-audioset" in n for n in os.listdir(hf))
    if not bajado:
        return ("Instalado. La primera vez baja su modelo de sonidos (1 GB); luego todo es local.", True)
    if clap_activo() and not any("clap" in n.lower() for n in os.listdir(hf)):
        return ("Listo con el oído de siempre. Al analizar baja también el oído nuevo (CLAP, 600 MB, una vez): oye los "
                "aplausos, gritos y risas aunque suene la música.", True)
    return ("Listo: escucha aplausos, vítores, risas y discursos en cada toma (también bajo la música, con el oído "
            "nuevo) y revisa clics y huecos en el audio final.", True)


def _paquete_earshot(py):
    """La carpeta del paquete earshot junto a ese Python (Lib/site-packages/earshot), o None."""
    return next((os.path.join(x, "earshot") for x in _sitios(py) if os.path.isfile(os.path.join(x, "earshot", "__init__.py"))), None)


def _python_tarjeta(py):
    """(4-dic) El Python del motor de IA si hay NVIDIA: earshot trae torch solo para el procesador y escuchar 12 min de
    audio tardaba 9 min (AST: 34 s por toma de 130 s; en la tarjeta 2,7 s). TRAILER_OIDO_TARJETA=0 lo apaga."""
    if os.environ.get("TRAILER_OIDO_TARJETA") == "0" or os.environ.get("TRAILER_EARSHOT_PY"):
        return None, None
    try:
        import ia_propia
        if ia_propia.variante() != "win-cuda":
            return None, None
        motor, pkg = ia_propia.python_torch(), _paquete_earshot(py)
        return (motor, pkg) if motor and pkg else (None, None)
    except Exception:
        return None, None


LIBRE_GB = 2.0                # lo libre que pide el oído para entrar en la tarjeta (su proceso ocupa 1,45)
CRECE_GB = 2.5                # y lo que aún puede crecer la IA que ve las tomas, si no se ajusta sola (la E4B)
TOPE_GB = 1.5                 # el oído no puede apartar más que esto: torch le da error antes, y sigue en el procesador
ESPERA_S = 90.0               # lo que espera sitio en la tarjeta, en total, antes de hacer una toma en el procesador


def _tarjeta_a_ratos():
    """(24-dic, mejora 2940) ¿El oído entra en la tarjeta cuando cabe, aunque la IA grande esté cargada?"""
    try:
        import mejoras
        return bool(mejoras.activa(2940))
    except Exception:
        return True


def _libre_necesario():
    """GB de video libres que pide el oído para ir en la tarjeta. (5-dic, VISTO: la PC se trabó hasta reiniciarla con la
    tarjeta de 16 GB a 15,8 —Gemma E4B, que crece de 9,4 a 12,2 GB al revisar, + CLIP + el oído, que gastaba 1,9—; con la
    memoria de video desbordada Windows arrastra TODO, también la pantalla: por eso eran 4,5 con cualquier Gemma
    cargada.) (24-dic, mejora 2940) La grande (12B) ya no crece así: con llama.cpp aparta lo suyo de una vez al cargar, y
    con bitsandbytes mira lo libre antes de cada tanda y deja 1 GB sin tocar (servidor_gemma._presupuesto, «filas_max»):
    con ella basta lo del oído. La E4B no se ajusta: con ella, lo de antes."""
    try:
        import vision_ia
        v = vision_ia._pedir_uno("/api/version", timeout=1.0, base=vision_ia.url_gemma())
        quieta = v.get("motor") == "llama.cpp" or v.get("filas_max")
        if v.get("cargado") and not (quieta and _tarjeta_a_ratos()):
            m = vision_ia.memoria_video()
            if m and m[1] < 20.0:
                return LIBRE_GB + CRECE_GB
    except Exception:
        pass
    return LIBRE_GB


def _correr(trabajo, recibir, log, nombre):
    """Corre el AYUDANTE (en la tarjeta si se puede; si alli no arranca, con el Python de earshot); recibir(dict) por
    cada linea. True si llego al final."""
    py = python_earshot()
    if not py:
        return False
    motor, pkg = _python_tarjeta(py)
    if motor:
        oyo = [False]

        def recibir_t(m):
            oyo[0] = True
            recibir(m)
        fin = _correr_con(motor, dict(trabajo, tarjeta=True, earshot_pkg=pkg, libre_gb=_libre_necesario(), tope_gb=TOPE_GB,
                                      vuelve=_tarjeta_a_ratos(), espera_s=ESPERA_S if _tarjeta_a_ratos() else 0.0),
                          recibir_t, log, nombre)
        if fin or oyo[0] or rutas.PARAR.is_set():
            return fin
        log("  oído: en la tarjeta no arrancó%s; sigue en el procesador." % _motivo_fallo(nombre))
    return _correr_con(py, trabajo, recibir, log, nombre)


def _correr_con(py, trabajo, recibir, log, nombre):
    carpeta = os.path.join(rutas.DATOS, "oido")
    os.makedirs(carpeta, exist_ok=True)
    script = os.path.join(carpeta, "ayudante_earshot.py")
    try:
        with open(script, encoding="utf-8") as f:
            igual = f.read() == AYUDANTE
    except OSError:
        igual = False
    if not igual:
        with open(script, "w", encoding="utf-8", newline="\n") as f:
            f.write(AYUDANTE)
    trabajo = dict(trabajo, ffmpeg=shutil.which("ffmpeg") or "ffmpeg", padre=os.getpid())
    tarea = os.path.join(carpeta, "tarea_%s_%d.json" % (nombre, os.getpid()))
    with open(tarea, "w", encoding="utf-8") as f:
        json.dump(trabajo, f)
    ultimo, fin = [time.time()], [False]
    try:
        with open(os.path.join(carpeta, "earshot_%s.log" % nombre), "w", encoding="utf-8", errors="replace") as err:
            # -I: el Python de earshot no carga nada de la carpeta del script ni del entorno del programa
            p = subprocess.Popen([py, "-I", script, tarea], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err,
                                 text=True, encoding="utf-8", errors="replace", creationflags=rutas.SIN_VENTANA,
                                 env=dict(os.environ, EARSHOT_THREADS=str(HILOS), EARSHOT_HOME=carpeta_cache()))
            try:
                __import__("apagar").anotar(p.pid, "oído (earshot)")
            except Exception:
                pass
            parar = threading.Event()

            def vigia():
                while not parar.wait(10):
                    if time.time() - ultimo[0] > SIN_RESPUESTA_S:
                        log("El oído (earshot) no responde: se sigue sin él.")
                        p.kill()
                        return
            threading.Thread(target=vigia, daemon=True).start()
            for linea in p.stdout:
                ultimo[0] = time.time()
                if rutas.PARAR.is_set():              # (1.6.0) «Cancelar»: el oido se corta tambien
                    p.kill()
                    break
                try:
                    m = json.loads(linea)
                except ValueError:
                    continue
                if m.get("fin"):
                    fin[0] = True
                elif not m.get("vivo"):
                    recibir(m)
            parar.set()
            try:
                p.wait(30)
            except Exception:
                p.kill()
    except Exception as ex:
        log("Aviso: el oído (earshot) no pudo escuchar (%s)." % ex)
    finally:
        try:
            os.remove(tarea)
        except OSError:
            pass
    return fin[0]


def _motivo_fallo(nombre):
    """« (motivo)» leido de lo ultimo que escribio el ayudante en earshot_<nombre>.log, o «»."""
    try:
        with open(os.path.join(rutas.DATOS, "oido", "earshot_%s.log" % nombre), encoding="utf-8", errors="replace") as f:
            lineas = [x.strip() for x in f.read().splitlines() if x.strip()]
    except OSError:
        return ""
    if not lineas:
        return ""
    if "needs torch" in lineas[-1] or "MissingExtra" in lineas[-1]:
        return " (le falta su parte de escuchar: en una terminal, %s)" % INSTALAR
    return " (%s)" % lineas[-1][:160]


# (2-dic, la persona: «usa earshot para los videos y armados, porque cada proyecto es diferente») el oido nuevo de
# earshot 1.0 (CLAP, ~600 MB que baja solo la 1a vez): busca cada sonido POR SU DESCRIPCION en toda la toma y dice si de
# verdad esta. MEDIDO: en la boda del 14-nov el clasificador de AudioSet no oyo nada en 88 tomas (aplausos 0,07 como
# mucho; cuenta desde 0,3) y en el XV del 21-nov tampoco (0,09); CLAP, en el XV, oyo los gritos al partir el pastel, los
# aplausos de la bendicion y la risa en el maquillaje (vistos en sus cuadros), y en el maquillaje de la boda dijo «no
# match» a los aplausos. Lo que dice «strong» o «plausible» se suma a las series de 8 s (CLAP_VALOR): la emocion del
# armado y el ambiente real ya lo usan tal cual. En el modo liviano no se usa (es CPU). TRAILER_CLAP=0 lo apaga.
CLAP_V = 1
CLAP_BUSCAR = {"aplausos": "people applauding", "vitores": "crowd cheering and shouting", "risas": "people laughing"}
CLAP_VALOR = {"strong": 0.6, "plausible": 0.3}      # «se oye» en una ventana: el ambiente real (AMBIENTE_MIN 0,4) solo pone lo «strong»; lo «plausible» pesa poco en la emocion
CLAP_TOP = 3                                         # los mejores momentos de cada sonido en cada toma


# (22-dic, mejora 2570) el oído de las dos IA JUNTAS. MEDIDO en el XV del 19-dic (50 tomas, 81 min; la verdad, mirando
# los cuadros y el espectrograma de cada tramo): lo de antes (2-dic, earshot.api.find) se inventaba 30 de sus 42 risas
# (y de las otras 12 ninguna segura), 23 de 38 vítores y 2 de 15 aplausos, porque compara cada trozo con 322 efectos de
# cine y ahí no hay ni voz ni música: una sílaba salía «risas» y la pista de baile, «vítores». Ahora CLAP dice cuánto
# se parece al sonido MENOS cuánto se parece a hablar, a música o a ruido, y se suma lo que dice el clasificador (AST)
# en la misma ventana de 5 s. Oye lo mismo o más (aplausos 12 de 14, antes 11; vítores 14 de 17: 13 seguros, antes 5) y se
# inventa 1 vítor, ningún aplauso y ninguna risa. Con vítores puestos a propósito encima de voz, iglesia, música y
# baile (48, de -10 a 0 dB) oye 44, antes 25. (Las risas, el 24-dic: ver abajo.) Los aplausos, desde -6,4: con -5,4 se callaba los
# que suenan debajo del animador que los pide (dos de verdad: el fondo de 3-8 kHz entre sílabas sube 6-16 dB); la
# primera falsa (servir bebidas) está en -6,9. Puestos a propósito bajo voz, música, baile e iglesia oye 9 de 16 si
# suenan igual de fuerte (antes 8) y 6 de 32 si suenan 5-10 dB más bajo (antes 11). Lo ya escuchado no se vuelve a
# escuchar (VERSION y CLAP_V siguen igual).
# (24-dic, mejora 2943; la persona: «mejora todas las IAs») UNA RISA NO ES UN LLANTO. MEDIDO en dos eventos (la boda 62 y el
# XV del 19-dic, 153 min; la verdad, con cuadros y espectrograma): de las 3 risas «seguras» de la boda, una era la madre
# hablando entre sollozos y otra, un carraspeo. Ahora la risa se busca en dos pasos: donde la ventana de 5 s deja alguna
# duda («desde») se oye otra vez de 2 en 2 s (una risa dura un segundo), se le resta lo que se parezca mas a un llanto que a
# una risa y, entre lo contrario, van tambien los rezos, las toses y los carraspeos. En los dos eventos quedan 2 y las dos
# lo son. Con risas de verdad puestas encima de voz, iglesia, charla, baile y musica (36 por volumen) oye 29 si suenan
# 5 dB mas que el fondo, 28 a la par, 20 a -5 y 13 a -10; antes 21, 21, 16 y 13; en 61 trozos sin risa, ninguna. No hay
# risas «dudosas»: las que quedaban entre -5,5 y -5,0 eran un rezo en voz baja y unos novios callados
FINO = {"ventana": 5.0, "paso": 2.5, "top": 12, "techo": -1.0, "margen": 2.3,
        "suma": {"aplausos": {"peso": 20.0, "alto": -4.6, "bajo": -6.4}, "vitores": {"peso": 10.0, "alto": -6.5, "bajo": -7.6},
                 "risas": {"peso": 20.0, "alto": -5.0, "bajo": -5.0, "menos": {"llanto": 1.0},
                           "cerca": {"ventana": 2.0, "paso": 1.0, "desde": -9.5, "callado": -6.0},
                           "contra": ["an old woman praying with a trembling voice", "a woman praying out loud", "a baby crying",
                                      "a person coughing", "a person breathing heavily", "a person blowing their nose",
                                      "mouth clicks and breathing", "a chair scraping the floor",
                                      "wind blowing on the microphone", "a person clearing their throat", "a squeaky door",
                                      "a sheep bleating"]}},
        "dice": {"aplausos": ["people applauding", "an audience clapping their hands", "a round of applause",
                              "the sound of many people clapping"],
                 "vitores": ["crowd cheering and shouting", "a crowd cheering and whistling at a party",
                             "people screaming with excitement", "party guests cheering woo",
                             "an audience cheering loudly", "people whistling and cheering"],
                 "risas": ["people laughing", "a crowd of people laughing out loud",
                           "a group of people laughing hard at a joke", "the sound of laughter", "a woman laughing",
                           "a man laughing", "children laughing and giggling"],
                 # (no se busca: es con lo que se compara la risa)
                 "llanto": ["a person crying", "a woman sobbing", "a woman crying while she speaks", "a man crying",
                            "sniffling and weeping", "someone sobbing quietly",
                            "an emotional speech with a voice breaking into tears",
                            "a mother crying with emotion while talking"]},
        "contra": ["a man speaking", "a woman speaking", "a priest speaking in a church with echo",
                   "a man speaking into a microphone", "a person giving a speech", "people talking and chatting",
                   "a crowd of people talking in a room", "children talking", "a conversation", "music playing",
                   "loud dance music at a party", "a song with singing", "a choir singing", "a band playing live",
                   "latin music with trumpets", "a man singing", "a woman singing", "saxophone playing",
                   "party music with crowd noise in the background", "a DJ talking over music", "wind noise",
                   "traffic noise", "silence", "footsteps", "dishes and cutlery in a restaurant",
                   "camera handling noise", "birds chirping outdoors", "room tone in a church"]}


def fino():
    """La tarea del oído de las dos IA juntas (mejora 2570), o None para escuchar como antes."""
    try:
        import mejoras
        if not mejoras.activa(2570):
            return None
        if not mejoras.activa(2943):                 # la risa, como el 22-dic: en un paso y sin mirar si es un llanto
            return dict(FINO, suma=dict(FINO["suma"], risas={"peso": 20.0, "alto": -5.5, "bajo": -7.0}))
        return FINO
    except Exception:
        return FINO


def _rapido():
    """(mejora 2571) En la tarjeta, ventanas por lotes grandes y en media precisión; apagada, de 8 en 8 y en entera."""
    try:
        import mejoras
        return {} if mejoras.activa(2571) else {"lote": 8, "media": False}
    except Exception:
        return {}


def clap_activo():
    if os.environ.get("TRAILER_CLAP", "") == "0":
        return False
    try:
        import rendimiento
        return not rendimiento.liviano() and not rendimiento.cuda_vieja()     # (en el procesador, minutos por toma)
    except Exception:
        return True


def _falta_clap(o):
    return bool(o.get("v")) and not o.get("error") and o.get("clap_v", 0) < CLAP_V


CALLADA_DB = -50.0            # (3-dic) el 90 % de la toma por debajo de esto: no hay nada que oir (dron, sin microfono)


def callada(d):
    """¿La toma no suena? (su nivel medido al analizar, cada medio segundo). MEDIDO en 114 tomas de 2 eventos: las
    reales van de -30 a -10 dBFS y solo el dron daba -120; el oido gastaba ~8 s en cada una para no oir nada."""
    a = sorted(x for x in (d.get("audio") or []) if isinstance(x, (int, float)))
    return bool(a) and a[int(len(a) * 0.9)] < CALLADA_DB


def falta(d):
    """¿La toma (entrada del cache del analisis) esta por escuchar? (o le falta el oido nuevo, CLAP)"""
    if not (d.get("tipo") != "foto" and d.get("audio_pista", True) is not False and not d.get("error")
            and d.get("dur", 0) >= MIN_DUR_S and not callada(d)):
        return False
    o = d.get("oido") or {}
    return o.get("v", 0) < VERSION or (clap_activo() and _falta_clap(o))


def mezclar_clap(o):
    """Lo que oyo CLAP («clap»: {grupo: [[ini, fin, z, veredicto]]}) dentro de las series de 8 s cada 4 s: cada ventana
    que lo toca vale al menos CLAP_VALOR. Lo de AudioSet solo queda en «sin_clap»."""
    paso, ven = float(o.get("paso") or PASO_S), float(o.get("ventana") or VENTANA_S)
    crudo = o.setdefault("sin_clap", {})
    for g, segs in (o.get("clap") or {}).items():
        serie = o.get(g)
        if not isinstance(serie, list) or not serie:
            continue
        if g not in crudo:
            crudo[g] = list(serie)
        serie = list(crudo[g])
        for a, b, _z, ver in segs:
            val = CLAP_VALOR.get(ver, 0.0)
            for k in range(len(serie)):
                if k * paso < b and k * paso + ven > a and serie[k] < val:
                    serie[k] = val
        o[g] = serie
    return o


def _pagina(que, *a):
    """(22-dic, mejora 2614) Lo que se oyó, para la escena del oído (interfaz/datos_analisis.py). Sin una ventana que lo
    pida (TRAILER_PAGINA), nada; nunca frena ni hace caer el análisis."""
    if os.environ.get("TRAILER_PAGINA") == "1":
        try:
            import datos_analisis
            getattr(datos_analisis, que)(*a)
        except Exception:
            pass


def _oyo(d):
    """Lo que se oye en la toma: [grupo...] (los que pasan su umbral en alguna ventana)."""
    o = d.get("oido") or {}
    return [g for g in UMBRAL if max(o.get(g) or [0.0]) >= UMBRAL[g]]


def escuchar(tomas, log=print):
    """Escucha cada toma (entradas del cache del analisis, con «ruta» y «dur») y deja en cada una «oido»:
    {"v", "paso", "ventana", "aplausos": [0-1 por ventana], "vitores": [...], ...}. Devuelve cuantas escucho."""
    tomas = [d for d in tomas if falta(d)]
    if not tomas or not python_earshot():
        return 0
    por_ruta = {d["ruta"]: d for d in tomas}
    con_clap = clap_activo()
    solo_clap = [d["ruta"] for d in tomas if (d.get("oido") or {}).get("v", 0) >= VERSION]
    log("El oído (earshot) escucha %d tomas (%.0f min de audio): aplausos, vítores, risas, discursos, música...%s" % (
        len(tomas), sum(d.get("dur", 0.0) for d in tomas) / 60.0,
        " Con el oído nuevo (CLAP) busca cada sonido aunque suene la música." if con_clap else ""))
    t0, hechas, dicho, reloj = time.time(), [0], [time.time()], {}

    def recibir(m):
        if m.get("listo"):
            if m.get("faltan"):
                log("  oído: el modelo no trae %s" % ", ".join(m["faltan"]))
            return
        if m.get("tiempos"):
            reloj.update(m["tiempos"])
            return
        d = por_ruta.get(m.get("ruta"))
        if d is None:
            return
        if "clap" in m or "clap_error" in m:
            o = d.get("oido") or {}
            if "clap" in m:
                o["clap"] = m["clap"]
                o["clap_v"] = CLAP_V
                mezclar_clap(o)
            else:                                    # sin su modelo o un fallo: 2 veces y ya no se insiste
                o["clap_intentos"] = o.get("clap_intentos", 0) + 1
                if o["clap_intentos"] >= 2:
                    o["clap_v"] = CLAP_V
            d["oido"] = o
        elif m.get("error"):
            # (1.8.0, auditoria) solo «sin audio» es para siempre; otro fallo (disco dormido, plazo) se vuelve a
            # escuchar la proxima vez y, si falla 2 veces, ya no se repite
            n_int = (d.get("oido") or {}).get("intentos", 0) + 1
            fijo = m["error"] == "sin audio" or n_int >= 2
            d["oido"] = dict({"error": m["error"], "intentos": n_int}, **({"v": VERSION} if fijo else {}))
        else:
            d["oido"] = dict({"v": VERSION, "paso": PASO_S, "ventana": VENTANA_S}, **m.get("series", {}))
            if con_clap:
                return                               # se cuenta cuando llegue lo del oido nuevo
        _pagina("anotar_oido", d, log)
        hechas[0] += 1
        # (23-nov, «que no se quede parado») cada 10 tomas eran ~2,5 min sin decir nada: tambien cada 6 s
        if hechas[0] % 10 == 0 or hechas[0] == len(tomas) or time.time() - dicho[0] >= 6.0:
            dicho[0] = time.time()
            log("  oído %d/%d  %s: %s" % (hechas[0], len(tomas), d.get("nombre", ""),
                                          ", ".join(NOMBRE[g] for g in _oyo(d)) or m.get("error") or "nada especial"))
    # (18-nov) «afinar»: las ventanas solapadas solo se escuchan donde una vecina oyo algo (PISO o mas) de lo que cuenta
    # en el armado. Simulado con lo ya escuchado (XV 8-nov, 922 ventanas): 39 % menos y ninguna deteccion perdida
    tarea = {"grupos": GRUPOS, "ventana": VENTANA_S, "paso": PASO_S, "afinar": list(UMBRAL), "piso": PISO_AFINAR,
             "tomas": [d["ruta"] for d in sorted(tomas, key=lambda d: -d.get("dur", 0.0))]}
    if con_clap:
        tarea.update(clap=CLAP_BUSCAR, clap_top=CLAP_TOP, solo_clap=solo_clap, fino=fino(), **_rapido())
    _correr(tarea, recibir, log, "escuchar")
    if not hechas[0]:
        # (27-nov, MEDIDO en el XV 21-nov) earshot instalado sin torch se caia al cargar el modelo y aqui salia
        # «escuchó 0 de 26 tomas: nada especial»: parecia que no habia aplausos y el ambiente real quedaba en cero
        log("AVISO: el oído (earshot) no pudo escuchar ninguna de las %d tomas%s. Sin él no entra el ambiente real "
            "(aplausos, gritos y risas del evento) bajo la música." % (len(tomas), _motivo_fallo("escuchar")))
        return 0
    cuenta = {g: sum(1 for d in tomas if g in _oyo(d)) for g in UMBRAL}
    if reloj:
        # (24-dic) dónde escuchó: en la tarjeta son segundos; en el procesador, minutos (y el registro no lo decía)
        log("  oído: %d de %d tomas en la tarjeta%s, arrancar %.0f s" % (
            reloj.get("en_tarjeta", 0), reloj.get("tomas", 0),
            " (%.1f GB)" % reloj["memoria_gb"] if reloj.get("memoria_gb") else "; el resto, en el procesador",
            reloj.get("arranque", 0)))
    log("El oído escuchó %d de %d tomas en %.0f s: %s." % (
        hechas[0], len(tomas), time.time() - t0,
        ", ".join("%s en %d" % (NOMBRE[g], n) for g, n in cuenta.items() if n) or "nada especial"))
    return hechas[0]


def _mmss(s):
    s = int(round(s))
    return "%d:%02d" % (s // 60, s % 60)


def _clics(m, np):
    """Saltos en la forma de onda: el detector de clics de earshot (forge/polish.clicks, MIT) con todos los tiempos.
    Un cuadro de 1 ms cuya segunda derivada sube 18 dB sobre lo de alrededor, con la energia en 2 muestras."""
    def fdb(v, n):
        k = len(v) // n
        return 10 * np.log10((v[:k * n].reshape(k, n) ** 2).mean(1) + 1e-24)
    d2 = np.diff(m, 2)
    e, lvl = fdb(d2, 48), fdb(m, 48)
    k = min(len(e), len(lvl))
    if k < 24:
        return []
    e, lvl = e[:k], lvl[:k]
    W = np.lib.stride_tricks.sliding_window_view(np.pad(e, 12, mode="edge"), 25)
    pre, post = np.median(W[:, 2:10], 1), np.median(W[:, 15:23], 1)
    q = np.sort(d2[:k * 48].reshape(k, 48) ** 2, axis=1)
    imp = q[:, -2:].sum(1) / (q.sum(1) + 1e-30)
    hit = (e - np.maximum(pre, post) > 18) & (np.abs(post - pre) < 8) & (lvl > lvl.max() - 70) & (imp > 0.6)
    return [i / 1000.0 for i in np.nonzero(hit)[0]]


def _sueltos(tiempos, aire=0.25):
    """Solo los clics sueltos (como el de un corte sin fundido). Varios seguidos son la forma de onda de un sonido
    (boda 7-nov, 27:35 del de 30 min: un sintetizador en La 440 Hz daba 70 «clics» cada ~9 ms)."""
    t = sorted(tiempos)
    return [x for i, x in enumerate(t)
            if (i == 0 or x - t[i - 1] > aire) and (i == len(t) - 1 or t[i + 1] - x > aire)]


HUECO_FINAL_S = 6.0            # (2-dic) un silencio hasta el final más largo que esto es que la música se acabó antes


def revisar_audio(ruta, log=print):
    """(1.5.9) Clics sueltos, saturacion digital y huecos de silencio en el audio del video final. Se hace aqui con numpy
    (no necesita earshot). Devuelve los segundos a revisar (marcadores en la linea), [] si esta limpio, None si no se
    pudo."""
    try:
        import numpy as np
    except ImportError:
        return None
    nombre, sr, trozo = os.path.basename(ruta), 48000, 30
    try:
        p = subprocess.Popen([shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-nostats", "-loglevel", "error",
                              "-nostdin", "-i", ruta, "-map", "0:a:0", "-vn", "-ac", "2", "-ar", str(sr), "-f", "f32le",
                              "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=rutas.SIN_VENTANA)
    except OSError as ex:
        log("Aviso: no se pudo revisar el audio de %s (%s)" % (nombre, ex))
        return None
    clics, huecos, saturados = [], [], 0
    t0, cola = 0.0, b""
    with p.stdout:
        while True:
            b = cola + p.stdout.read(sr * trozo * 8)
            if len(b) < 8:
                break
            cola = b[len(b) // 8 * 8:]
            par = np.frombuffer(b[:len(b) // 8 * 8], dtype=np.float32).reshape(-1, 2).astype(np.float64)
            # promedio de los canales (el «-ac 1» de ffmpeg suma cada uno x0,707: con la musica al tope pasa de 1)
            x = par.mean(1)
            if len(x) > sr // 10:
                clics += [t0 + t for t in _clics(x, np)]
                lleno = np.abs(par) >= 0.999                # saturacion digital: 3 muestras seguidas al tope
                saturados += int((lleno[:-2] & lleno[1:-1] & lleno[2:]).any(1).sum())
            k = len(x) // 480                               # silencio digital: cuadros de 10 ms bajo -70 dBFS
            if k:
                mudo = np.abs(x[:k * 480]).reshape(k, 480).max(1) < 3.2e-4
                cambios = np.nonzero(np.diff(np.r_[False, mudo, False].astype(np.int8)))[0]
                for a, z in zip(cambios[::2], cambios[1::2]):
                    ini, fin = t0 + a * 0.01, t0 + z * 0.01
                    if huecos and abs(huecos[-1][1] - ini) < 0.011:      # sigue del trozo anterior
                        huecos[-1][1] = fin
                    else:
                        huecos.append([ini, fin])
            t0 += len(x) / float(sr)
    p.wait()
    if t0 < 1.0:
        log("Aviso: no se pudo leer el audio de %s" % nombre)
        return None
    # los huecos al principio (antes de la musica) y en la cola del final no cuentan. (2-dic, MEDIDO en la Plantilla 3
    # de la persona: 153 s de silencio desde el minuto hasta el final —la música de TikTok se corta— y aquí salía «sin
    # huecos» porque llegaba al final) una cola de más de HUECO_FINAL_S sí es un hueco: la música se acabó antes
    huecos = [(a, z - a) for a, z in huecos if z - a >= 0.5 and a > 1.5 and (z < t0 - 3.0 or z - a >= HUECO_FINAL_S)]
    clics = _sueltos(clics)
    partes = []
    if clics:
        partes.append("%d clic%s (%s)" % (len(clics), "s" if len(clics) > 1 else "",
                                         ", ".join(_mmss(t) for t in clics[:6])))
    if huecos:
        partes.append("%d hueco%s de silencio (%s)" % (len(huecos), "s" if len(huecos) > 1 else "",
                                                       ", ".join("%s, %.1f s" % (_mmss(a), d) for a, d in huecos[:4])))
    if saturados:
        partes.append("saturación digital en %d muestras" % saturados)
    log("Audio de %s: %s" % (nombre, "; ".join(partes) if partes else "sin clics, huecos ni saturación"))
    return sorted(set([round(float(t), 1) for t in clics] + [round(float(a), 1) for a, _ in huecos]))

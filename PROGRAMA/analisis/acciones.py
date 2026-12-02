# -*- coding: utf-8 -*-
"""
acciones.py - QUE PASA en cada tramo de un video, con X-CLIP (Microsoft, MIT; microsoft/xclip-base-patch32, cache de
Hugging Face): mira 8 cuadros seguidos (4 s) y no uno solo como CLIP.

(1-dic, la persona: «aplica todo» de la lista de IAs locales) CLIP, cuadro a cuadro, marcaba «vals» en retratos quietos
y en la hora loca (XV 21-nov: 39 archivos, 24 falsos). X-CLIP ve el MOVIMIENTO: bailar, abrazar, brindar, partir el
pastel, entrar por el pasillo, hablar al micrófono. Corre dentro del motor de CLIP (motor_clip.py, {"xclip": [...]}).
Queda en el cache: d["acciones"] = {"v", "paso", "top": [[t, accion, prob]]} (la accion mas probable de cada ventana).

analizar_material._claves_con_acciones lo usa para confirmar o quitar los momentos clave de CLIP en los videos, y para
sumar los que CLIP no vio (la entrada, un discurso). Sin el modelo o en el modo liviano no hace nada.
TRAILER_ACCIONES=0 lo apaga.
"""
import base64
import io
import os
import subprocess

import rutas

VERSION = 1
REPO = "models--microsoft--xclip-base-patch32"
CUADROS = 8                     # X-CLIP base mira 8 cuadros por video
VENTANA_S = 4.0                 # 8 cuadros en 4 s (2 por segundo)
MAX_VENTANAS = 90               # tomas muy largas: las ventanas se reparten (6 min a 4 s)
LADO = 224
ACCIONES = (
    ("vals", "a girl in a ball gown dancing a waltz with a man"),
    ("baile", "people dancing at a party"),
    ("beso", "a couple kissing"),
    ("abrazo", "two people hugging"),
    ("pastel", "people cutting a cake"),
    ("brindis", "people raising their glasses for a toast"),
    ("bendicion", "a priest blessing people at a ceremony"),
    ("entrada", "a person walking down the aisle"),
    ("discurso", "a person giving a speech with a microphone"),
    ("aplausos", "people clapping their hands"),
    ("maquillaje", "a woman getting her makeup and hair done"),
    ("caminar", "people walking"),
    ("posar", "people posing for a photo"),
    ("nada", "an empty room with decorations"),
)


def _snapshot():
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    snaps = os.path.join(hub, REPO, "snapshots")
    try:
        carpetas = sorted((os.path.join(snaps, d) for d in os.listdir(snaps)), key=os.path.getmtime, reverse=True)
    except OSError:
        return None
    return next((c for c in carpetas if all(os.path.exists(os.path.join(c, f))
                                            for f in ("model.safetensors", "config.json", "tokenizer.json"))), None)


def disponible():
    if os.environ.get("TRAILER_ACCIONES") == "0":
        return False
    try:
        import ia_tomas
        if ia_tomas.CLIP_CPU or not ia_tomas.con_clip():
            return False
    except Exception:
        return False
    return _snapshot() is not None


def falta(d):
    return d.get("tipo") in ("video", "dron") and not d.get("error") and float(d.get("dur") or 0) >= VENTANA_S \
        and (d.get("acciones") or {}).get("v") != VERSION


def _ventanas(ruta, dur):
    """[(t inicio, [8 jpg b64])] de un video: ventanas de VENTANA_S seguidas (o repartidas si es muy largo)."""
    n = max(1, int(dur // VENTANA_S))
    inicios = [k * VENTANA_S for k in range(n)]
    if n > MAX_VENTANAS:
        inicios = [round(k * (dur - VENTANA_S) / (MAX_VENTANAS - 1), 2) for k in range(MAX_VENTANAS)]
    out = []
    for t0 in inicios:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.2f" % t0, "-t", "%.2f" % VENTANA_S,
                            "-i", ruta, "-vf", "fps=%g,scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d"
                            % (CUADROS / VENTANA_S, LADO, LADO, LADO, LADO), "-frames:v", str(CUADROS),
                            "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"],
                           capture_output=True, creationflags=rutas.SIN_VENTANA)
        datos, cuadros, a = r.stdout, [], 0
        while True:                                  # los JPG uno tras otro (FFD8 ... FFD9)
            i = datos.find(b"\xff\xd8", a)
            j = datos.find(b"\xff\xd9", i + 2) if i >= 0 else -1
            if i < 0 or j < 0:
                break
            cuadros.append(base64.b64encode(datos[i:j + 2]).decode("ascii"))
            a = j + 2
        if len(cuadros) >= CUADROS // 2:
            while len(cuadros) < CUADROS:            # el final de la toma: se repite el ultimo
                cuadros.append(cuadros[-1])
            out.append((t0, cuadros[:CUADROS]))
    return out


def analizar(pares, log=print, avisar=None):
    """pares: [(entrada del cache, ruta)] de videos. Pone d["acciones"]. Devuelve cuantos miro."""
    import time
    import ia_tomas
    pares = [(d, r) for d, r in pares if falta(d)]
    if not pares or not disponible():
        return 0
    textos = [f for _, f in ACCIONES]
    hechos, t0 = 0, time.time()
    ia_tomas.usar()
    try:
        if not ia_tomas._arrancar(log):
            return 0
        for d, r in pares:
            rutas.revisar_parada()
            vs = _ventanas(r, float(d.get("dur") or 0))
            if not vs:
                continue
            top = []
            for a in range(0, len(vs), 4):
                res = ia_tomas._pedir({"xclip": [c for _, c in vs[a:a + 4]], "textos": textos}) or {}
                probs = res.get("probs")
                if not isinstance(probs, list):
                    if hechos == 0 and a == 0:
                        log("Aviso: X-CLIP no respondió (%s): las acciones quedan sin mirar." % res.get("error", "?"))
                        return 0
                    break
                for (t, _), pr in zip(vs[a:a + 4], probs):
                    k = max(range(len(pr)), key=lambda i: pr[i])
                    top.append([round(t, 2), ACCIONES[k][0], round(float(pr[k]), 3)])
            d["acciones"] = {"v": VERSION, "paso": VENTANA_S, "top": top}
            hechos += 1
            if avisar:                               # (2-dic) la pantalla de trabajo: este video y lo que más pasa
                cuenta = {}
                for _t, que, _p in top:
                    cuenta[que] = cuenta.get(que, 0) + 1
                avisar(r, "Pasa: " + ", ".join(k for k, _v in sorted(cuenta.items(), key=lambda x: -x[1])[:3]),
                       True)
    finally:
        ia_tomas.soltar()
    if hechos:
        log("X-CLIP miró las acciones de %d videos en %.0f s." % (hechos, time.time() - t0))
    return hechos

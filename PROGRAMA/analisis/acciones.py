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
LADO_MEZCLA = 288               # (17-dic, mejora 2356) VideoPrism mira a 288 (X-CLIP la achica a 224; SigLIP 2 la agranda)
ADELANTO = 2                    # (4-dic) videos cuyos cuadros se leen por adelantado mientras la tarjeta mira otro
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


# (3-dic, la persona: «colocas maquillando a la novia y simplemente está parada») X-CLIP elige SIEMPRE la acción más
# parecida de la lista, aunque no pase nada: con 14 acciones, una novia quieta salía «maquillaje» con 0,2. Lo que se DICE
# (pantalla de trabajo) solo con SEGURO_MIN o más; si no, «sin acción clara». Así lo dice la pantalla, en español.
SEGURO_MIN = 0.45
DICHO = {"vals": "bailan el vals", "baile": "bailan", "beso": "se besan", "abrazo": "se abrazan", "pastel": "parten el pastel",
         "brindis": "brindan", "bendicion": "bendición", "entrada": "entrada por el pasillo", "discurso": "alguien habla",
         "aplausos": "aplauden", "maquillaje": "la maquillan o peinan", "caminar": "caminan", "posar": "posan",
         "nada": "el lugar, sin gente"}


def _mezcla():
    """(17-dic, mejora 2356) ¿Mira la mezcla X-CLIP grande + VideoPrism + SigLIP 2 (ia_tomas le pasa VideoPrism al motor)?"""
    try:
        import ia_tomas
        return bool(ia_tomas._activa(2356) and ia_tomas._xclip_grande() and ia_tomas.tarjeta_para_grandes() and
                    __import__("ia_propia").modelo("videoprism_lvt"))
    except Exception:
        return False


def resumen(top):
    """Lo que X-CLIP está SEGURO que pasa en el video, para la pantalla («Pasa: bailan, brindan»)."""
    cuenta = {}
    for _t, que, p, *_ in top or []:
        if float(p or 0) >= SEGURO_MIN:
            cuenta[que] = cuenta.get(que, 0) + 1
    if not cuenta:
        return "Sin una acción clara (quietos o posando)"
    return "Pasa: " + ", ".join(DICHO.get(k, k) for k, _v in sorted(cuenta.items(), key=lambda x: -x[1])[:3])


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
        # (17-dic, mejora 2331) la base no la baja el programa: sin ella, mira la grande (DATOS/ia/modelos/xclip_grande)
        if _snapshot() is None and ia_tomas._activa(2331):
            return ia_tomas._xclip_grande() is not None
    except Exception:
        return False
    return _snapshot() is not None


def falta(d):
    return d.get("tipo") in ("video", "dron") and not d.get("error") and float(d.get("dur") or 0) >= VENTANA_S \
        and (d.get("acciones") or {}).get("v") != VERSION


def _jpgs(datos):
    """Los JPG uno tras otro (FFD8 ... FFD9) de la salida de ffmpeg, en base64."""
    cuadros, a = [], 0
    while True:
        i = datos.find(b"\xff\xd8", a)
        j = datos.find(b"\xff\xd9", i + 2) if i >= 0 else -1
        if i < 0 or j < 0:
            return cuadros
        cuadros.append(base64.b64encode(datos[i:j + 2]).decode("ascii"))
        a = j + 2


def _ffmpeg(ruta, antes, vf, cuantos=None):
    """Cuadros JPG de ffmpeg; con la tarjeta y, si falla, sin ella. (7-dic, MEDIDO con la FX30: «-hwaccel auto» no
    decodifica 4:2:2 y X-CLIP iba 4,7 s por video con el procesador; rendimiento.decodificar le da NVDEC)"""
    import rendimiento
    with rendimiento.decodificar(ruta) as tarjeta:
        for acel in (tarjeta, []):
            r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error"] + acel + antes + ["-i", ruta, "-map",
                                "0:v:0", "-vf", vf] + (["-frames:v", str(cuantos)] if cuantos else [])
                               + ["-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"],
                               capture_output=True, creationflags=rutas.SIN_VENTANA)
            cuadros = _jpgs(r.stdout)
            if cuadros:
                return cuadros
    return []


def _ventanas(ruta, dur):
    """[(t inicio, [8 jpg b64])] de un video: ventanas de VENTANA_S seguidas (o repartidas si es muy largo).
    (3-dic) Antes abría un ffmpeg por ventana (hasta 90 por video, ~15 s solo en arrancar y buscar); ahora las tomas de
    hasta 6 min se leen de UNA pasada, con la tarjeta, y se cortan de 8 en 8. Las más largas siguen saltando."""
    n = max(1, int(dur // VENTANA_S))
    lado = LADO_MEZCLA if _mezcla() else LADO
    vf = "fps=%g,scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (CUADROS / VENTANA_S, lado, lado,
                                                                                lado, lado)
    out = []
    if n <= MAX_VENTANAS:
        todos = _ffmpeg(ruta, [], vf)
        for k in range(0, len(todos), CUADROS):
            cuadros = todos[k:k + CUADROS]
            if len(cuadros) >= CUADROS // 2:
                while len(cuadros) < CUADROS:        # el final de la toma: se repite el ultimo
                    cuadros.append(cuadros[-1])
                out.append((k // CUADROS * VENTANA_S, cuadros))
        return out
    for t0 in [round(k * (dur - VENTANA_S) / (MAX_VENTANAS - 1), 2) for k in range(MAX_VENTANAS)]:
        cuadros = _ffmpeg(ruta, ["-ss", "%.2f" % t0, "-t", "%.2f" % VENTANA_S], vf, CUADROS)
        if len(cuadros) >= CUADROS // 2:
            while len(cuadros) < CUADROS:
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
        # (4-dic, MEDIDO: la tarjeta al 10 % y el decodificador al 42-69 % mientras miraba: cada video se leia entero
        # ANTES de mirarlo y el siguiente esperaba) los cuadros de los videos que siguen se leen mientras la tarjeta mira
        # este: ADELANTO a la vez (los leidos y sin mirar son pocos MB). El resultado es el mismo
        from concurrent.futures import ThreadPoolExecutor
        ex = ThreadPoolExecutor(ADELANTO, thread_name_prefix="xclip_leer")
        cola = []

        def adelantar(k):
            while k < len(pares) and len(cola) < ADELANTO + 1:
                cola.append(ex.submit(_ventanas, pares[k][1], float(pares[k][0].get("dur") or 0)))
                k += 1
            return k
        sig = adelantar(0)
        for d, r in pares:
            try:
                rutas.revisar_parada()
                vs = cola.pop(0).result()
            except BaseException:
                ex.shutdown(wait=False, cancel_futures=True)
                raise
            sig = adelantar(sig)
            if not vs:
                continue
            top, grande = [], False
            for a in range(0, len(vs), 4):
                res = ia_tomas._pedir({"xclip": [c for _, c in vs[a:a + 4]], "textos": textos}) or {}
                probs = res.get("probs")
                grande = grande or bool(res.get("grande"))
                if not isinstance(probs, list):
                    if hechos == 0 and a == 0:
                        log("Aviso: X-CLIP no respondió (%s): las acciones quedan sin mirar." % res.get("error", "?"))
                        return 0
                    break
                for (t, _), pr in zip(vs[a:a + 4], probs):
                    k = max(range(len(pr)), key=lambda i: pr[i])
                    top.append([round(t, 2), ACCIONES[k][0], round(float(pr[k]), 3)])
            d["acciones"] = {"v": VERSION, "paso": VENTANA_S, "top": top}
            if _mezcla():
                d["acciones"]["m"] = "mezcla"                # (mejora 2356) X-CLIP grande + VideoPrism + SigLIP 2
            elif grande:
                d["acciones"]["m"] = "base+grande"           # (16-dic, mejora 2303) la media de X-CLIP base y grande
            hechos += 1
            if avisar:                               # (2-dic) la pantalla de trabajo: este video y lo que más pasa
                avisar(r, resumen(top), True)
    finally:
        try:
            ex.shutdown(wait=False, cancel_futures=True)
        except NameError:
            pass
        ia_tomas.soltar()
    if hechos:
        log("X-CLIP miró las acciones de %d videos en %.0f s." % (hechos, time.time() - t0))
    return hechos

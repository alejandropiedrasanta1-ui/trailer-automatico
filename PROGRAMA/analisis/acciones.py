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
ADELANTO_VENTANAS = 600         # (22-dic, mejora 2563) leyendo solo los cuadros clave, hasta estas ventanas (~110 MB)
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
# (22-dic, mejora 2561) «NINGUNA DE ESTAS». Las tres IA de la mezcla eligen SIEMPRE una de las 14 aunque no pase ninguna:
# en el XV del 19-dic, «bailan el vals» era la quinceañera posando, sentada en misa o parada, y «entrada por el pasillo»,
# la misa. Estas frases solo las oye la SEGUNDA VOZ (_con_voz): las huellas de SigLIP 2 grande del cuadro ENTERO que
# ia_tomas ya guardó de esos segundos (no cuesta nada: ni leer ni mirar). MEDIDO a ojo en 290 ventanas de 4 s de tres
# eventos: bien 129 -> 229; de lo que el armado usaría como seguro, 95 de 172 (55 %) -> 86 de 109 (79 %) y sin perder lo
# que de verdad pasaba (74 de 121 vistas, las mismas). Con ella, SigLIP 2 sobre el recorte (el más lento de los tres) ya
# no hace falta. Probado y NO puesto: estas frases también para X-CLIP y VideoPrism (dejan de ver lo que pasa: 74 -> 35-61),
# más frases por acción (el vals baja 19-27 puntos), el cuadro entero en vez del recorte (igual), la voz de 4 o 12 s
NINGUNA = (
    "a girl in a ball gown kneeling at the altar", "people standing in a church during a ceremony",
    "a girl in a ball gown standing still", "people sitting at tables eating", "a musician playing the saxophone",
    "someone arranging a girl's dress", "a bride and groom standing at the altar during a ceremony",
    "guests sitting on chairs at an outdoor ceremony", "people around a campfire at night",
    "a live band playing on a stage", "a bride tossing her bouquet", "people standing in a row at a party",
    "a priest giving mass at the altar")
LUGAR = (                       # estas suman a «nada» (el lugar, sin gente)
    "trees and the sky", "string lights at night", "empty white chairs in a garden", "an empty church",
    "a decorated party hall without people", "an empty dance floor with lights")
VOZ_ANTES_S, VOZ_DESPUES_S = 2.01, 6.0     # los cuadros que cuentan: desde 2 s antes de la ventana hasta 2 s después
VOZ_PESO = 2.0                  # cada IA de video cuenta 1; la voz, 1 con las 14 y VOZ_PESO con «ninguna»
TANDA = 8                       # (22-dic, mejora 2562) ventanas por pasada (antes, de una en una)
CLAVE_S = (0.45, 2.0, 2.6)      # (22-dic, mejora 2563) cuadros clave: cada cuánto (lo normal, de - a) y el hueco máximo (s)
CLAVE_MP = 2.5                  # hasta estos megapíxeles los abre el procesador; más grandes, la tarjeta
MAX_VENTANAS_CLAVE = 300        # leyendo solo los clave, una toma de hasta 20 min se mira ENTERA (antes, 90 repartidas)


# (3-dic, la persona: «colocas maquillando a la novia y simplemente está parada») X-CLIP elige SIEMPRE la acción más
# parecida de la lista, aunque no pase nada: con 14 acciones, una novia quieta salía «maquillaje» con 0,2. Lo que se DICE
# (pantalla de trabajo) solo con SEGURO_MIN o más; si no, «sin acción clara». Así lo dice la pantalla, en español.
SEGURO_MIN = 0.45
DICHO = {"vals": "bailan el vals", "baile": "bailan", "beso": "se besan", "abrazo": "se abrazan", "pastel": "parten el pastel",
         "brindis": "brindan", "bendicion": "bendición", "entrada": "entrada por el pasillo", "discurso": "alguien habla",
         "aplausos": "aplauden", "maquillaje": "la maquillan o peinan", "caminar": "caminan", "posar": "posan",
         "nada": "el lugar, sin gente"}


def _activa(n):
    try:
        import ia_tomas
        return ia_tomas._activa(n)
    except Exception:
        return False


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
        if float(p or 0) >= SEGURO_MIN and que != "ninguna":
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


def _cada_clave(ruta):
    """(mejora 2563) (lo normal, el hueco más largo, megapíxeles) de los cuadros clave de los primeros 20 s, o None."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-read_intervals", "%+20", "-show_entries",
                        "stream=width,height:packet=pts_time,flags", "-of", "csv=p=0", ruta], capture_output=True,
                       creationflags=rutas.SIN_VENTANA)
    ts, mp = [], 0.0
    for x in r.stdout.decode("ascii", "replace").split():
        a, _, b = x.partition(",")
        try:
            if b.isdigit():
                mp = int(a) * int(b) / 1e6
            elif b.startswith("K"):
                ts.append(float(a))
        except ValueError:
            pass
    huecos = sorted(b - a for a, b in zip(sorted(ts), sorted(ts)[1:]))
    return (huecos[len(huecos) // 2], huecos[-1], mp) if len(huecos) >= 2 else None


def _solo_clave(ruta, dur, vf):
    """(22-dic, mejora 2563) Los cuadros de una toma a 2 por segundo, sacados SOLO de sus cuadros clave (los que se abren
    sin los demás: hay uno cada 1-1,8 s en los videos de celular y cada medio segundo en los de cámara), o None si el
    video no los tiene bien repartidos (entonces, como antes). MEDIDO en el XV del 19-dic (1080p a 60 c/s): abrir todos
    los cuadros para usar 2 de cada 60 era lo que más tardaba: 12 tomas (17 min de video), 31 -> 12 s, y sin la tarjeta.
    Contra la verdad a ojo de 140 ventanas acierta igual: 107 bien (con todos los cuadros, 108), de lo que se usa 40 de
    49 (40 de 48) y las mismas 38 cosas vistas."""
    import re
    import rendimiento
    q = _cada_clave(ruta)
    if q is None or not CLAVE_S[0] <= q[0] <= CLAVE_S[1] or q[1] > CLAVE_S[2]:
        return None
    vf = vf.split(",", 1)[1] + ",showinfo,tpad=stop_mode=clone:stop_duration=2,fps=%g:start_time=0" % (CUADROS / VENTANA_S)

    def leer(acel):
        return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "info"] + acel +
                              ["-discard", "nokey", "-skip_frame", "nokey", "-i", ruta, "-map", "0:v:0", "-vf", vf,
                               "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"],
                              capture_output=True, creationflags=rutas.SIN_VENTANA)
    if q[2] <= CLAVE_MP:
        r = leer(["-threads", "2"])
    else:
        with rendimiento.decodificar(ruta) as tarjeta:
            r = leer(tarjeta)
    ts = sorted(float(x) for x in re.findall(rb"pts_time:\s*(-?[0-9.]+)", r.stderr))
    if not ts or max(b - a for a, b in zip([0.0] + ts, ts + [dur])) > CLAVE_S[2] + 0.5:
        return None                                  # algún tramo sin cuadros clave: se lee entero, como antes
    return _jpgs(r.stdout)[:max(CUADROS, int(round(dur * CUADROS / VENTANA_S)))]


def _ventanas(ruta, dur):
    """[(t inicio, [8 jpg b64])] de un video: ventanas de VENTANA_S seguidas (o repartidas si es muy largo).
    (3-dic) Antes abría un ffmpeg por ventana (hasta 90 por video, ~15 s solo en arrancar y buscar); ahora las tomas de
    hasta 6 min se leen de UNA pasada, con la tarjeta, y se cortan de 8 en 8. Las más largas siguen saltando."""
    n = max(1, int(dur // VENTANA_S))
    lado = LADO_MEZCLA if _mezcla() else LADO
    vf = "fps=%g,scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (CUADROS / VENTANA_S, lado, lado,
                                                                                lado, lado)
    try:                                             # (23-dic, mejora 2776) la grabada de cabeza o de lado, derecha
        import orientacion
        vf += orientacion.filtro(ruta)
    except Exception:
        pass
    out, todos = [], None
    if n <= MAX_VENTANAS_CLAVE and _activa(2563):
        try:
            todos = _solo_clave(ruta, dur, vf)
        except Exception:
            todos = None
    if todos or n <= MAX_VENTANAS:
        todos = todos or _ffmpeg(ruta, [], vf)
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


def textos_voz():
    """(mejora 2561) Las huellas de texto de SigLIP 2 grande de las 14 acciones, NINGUNA y LUGAR (N x D), o None.
    (22-dic, mejora 2567) Se guardan en analisis/textos_sig.json (solo cambian si cambian las frases o el modelo): las
    deja la pasada de los momentos, y el motor de las acciones ya no carga CLIP ni SigLIP 2 solo para leerlas."""
    import hashlib
    import json
    import ia_propia
    import ia_tomas
    frases = [f for _, f in ACCIONES] + list(NINGUNA) + list(LUGAR)
    ruta, firma, guarda = os.path.join(rutas.ANALISIS, "textos_sig.json"), "", ia_tomas._activa(2567)
    if guarda:
        try:
            m = ia_propia.modelo("siglip_grande") or ""
            firma = hashlib.md5(json.dumps([frases, os.path.basename(m), os.path.getsize(
                os.path.join(m, "model.safetensors"))]).encode("utf-8")).hexdigest()
            with open(ruta, encoding="utf-8") as f:
                d = json.load(f)
            if d.get("firma") == firma and len(d["emb"]) == len(frases):
                return ia_tomas._vectores(d["emb"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    if not ia_tomas._m.get("sig_grande"):        # (23-dic) el motor lleva la SigLIP chica (2302 apagada o la grande
        return None                              # borrada): sus textos no se comparan con las huellas de la grande
    r = ia_tomas._pedir({"textos2": frases})
    if not r or not r.get("emb"):
        return None
    if firma:
        try:
            with open(ruta + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"firma": firma, "emb": r["emb"]}, f)
            os.replace(ruta + ".tmp", ruta)
        except OSError:
            pass
    return ia_tomas._vectores(r["emb"])


def _con_voz(t, pr, n, huella, T):
    """(mejora 2561) Probabilidades de las 14 acciones y «ninguna» (la última) de la ventana que empieza en t: las de las
    `n` IA de video (pr, su media) con la segunda voz (huella = (tiempos, N x D) de ia_tomas; T = textos_voz)."""
    import numpy as np
    ts, hs = np.asarray(huella[0], np.float32), huella[1]
    j = np.flatnonzero((ts >= t - VOZ_ANTES_S) & (ts < t + VOZ_DESPUES_S))
    if not len(j):
        j = [int(np.argmin(np.abs(ts - (t + VENTANA_S / 2))))]
    v = np.asarray(hs, np.float32)[j].mean(axis=0)
    c = 100.0 * (T @ (v / max(float(np.linalg.norm(v)), 1e-6)))

    def suave(x):
        x = np.exp(x - x.max())
        return x / x.sum()
    k, m = len(ACCIONES), len(ACCIONES) + len(NINGUNA)
    todas = suave(c)
    p = np.zeros(k + 1, np.float32)
    p[:k] = n * np.asarray(pr, np.float32) + suave(c[:k]) + VOZ_PESO * todas[:k]
    p[k] = VOZ_PESO * todas[k:m].sum()
    p[[a for a, _ in ACCIONES].index("nada")] += VOZ_PESO * todas[m:].sum()
    return p / (n + 1 + VOZ_PESO)


def analizar(pares, log=print, avisar=None):
    """pares: [(entrada del cache, ruta)] de videos. Pone d["acciones"]. Devuelve cuantos miro."""
    import time
    import ia_tomas
    pares = [(d, r) for d, r in pares if falta(d)]
    if not pares or not disponible():
        return 0
    textos = [f for _, f in ACCIONES]
    nombres = [q for q, _ in ACCIONES] + ["ninguna"]
    hechos, t0 = 0, time.time()
    # (mejora 2561) la segunda voz: solo con la mezcla y lo que SigLIP 2 grande ya vio; (2562) varias ventanas por pasada
    huellas = ia_tomas.leer_huellas_sig() if _mezcla() and ia_tomas._activa(2561) else {}
    voz, tanda = None, TANDA if ia_tomas._activa(2562) else 4
    # (4-dic, MEDIDO: la tarjeta al 10 % y el decodificador al 42-69 % mientras miraba: cada video se leia entero
    # ANTES de mirarlo y el siguiente esperaba) los cuadros de los videos que siguen se leen mientras la tarjeta mira
    # este: ADELANTO a la vez (los leidos y sin mirar son pocos MB). El resultado es el mismo
    from concurrent.futures import ThreadPoolExecutor
    ligera = ia_tomas._activa(2563)
    ex = ThreadPoolExecutor(ADELANTO + (1 if ligera else 0), thread_name_prefix="xclip_leer")
    cola = []                                        # [(lo que se lee, sus ventanas)]

    def adelantar(k):
        while k < len(pares) and (len(cola) < ADELANTO + 1 or ligera and sum(n for _, n in cola) < ADELANTO_VENTANAS):
            dur = float(pares[k][0].get("dur") or 0)
            cola.append((ex.submit(_ventanas, pares[k][1], dur), dur / VENTANA_S))
            k += 1
        return k
    ia_tomas.usar()
    try:
        # (22-dic, mejora 2563) leer solo los cuadros clave casi no pide tarjeta: se empieza MIENTRAS los modelos cargan
        # (~20 s) y se lee más por adelantado
        sig = adelantar(0) if ligera else 0
        # (mejora 2567) con la segunda voz ya vista, el motor enciende solo con X-CLIP y VideoPrism (10 s y 3 GB menos)
        if not ia_tomas._arrancar(log, solo_acciones=bool(huellas)):
            return 0
        sig = sig or adelantar(0)
        for d, r in pares:
            try:
                rutas.revisar_parada()
                vs = cola.pop(0)[0].result()
            except BaseException:
                ex.shutdown(wait=False, cancel_futures=True)
                raise
            sig = adelantar(sig)
            if not vs:
                continue
            top, grande = [], False
            try:                                         # (los metadatos escritos cambian el tamaño: la parecida)
                h = huellas.get(ia_tomas.clave_parecida(ia_tomas._clave(r), huellas)) if huellas else None
            except OSError:
                h = None
            if h is not None and len(h[0]) and len(h[0]) == len(h[1]):
                voz = textos_voz() if voz is None else voz
                h = h if voz is not None else None
                huellas = huellas if voz is not None else {}         # sin sus textos: sin voz, como antes
            else:
                h = None
            pide = dict({"textos": textos}, **({"lote": 1} if tanda > 4 else {}), **({"sin_sig": 1} if h else {}))
            for a in range(0, len(vs), tanda):
                res = ia_tomas._pedir(dict(pide, xclip=[c for _, c in vs[a:a + tanda]])) or {}
                probs = res.get("probs")
                grande = grande or bool(res.get("grande"))
                if not isinstance(probs, list):
                    if hechos == 0 and a == 0:
                        log("Aviso: X-CLIP no respondió (%s): las acciones quedan sin mirar." % res.get("error", "?"))
                        return 0
                    top = None
                    break
                for (t, _), pr in zip(vs[a:a + tanda], probs):
                    if h:
                        pr = _con_voz(t, pr, int(res.get("n") or 1), h, voz)
                    k = max(range(len(pr)), key=lambda i: pr[i])
                    top.append([round(t, 2), nombres[k], round(float(pr[k]), 3)])
            if top is None:                      # (23-dic) vista a medias no es vista: quedaba «ya mirada» y sin acciones
                p = ia_tomas._m.get("proc")      # para siempre, ella y todas las que iban detrás del motor caído
                if p is None or p.poll() is not None:
                    log("Aviso: X-CLIP se cortó: las acciones de %d videos quedan para el próximo análisis." % len(
                        [1 for x, _r in pares if falta(x)]))
                    break
                continue
            d["acciones"] = {"v": VERSION, "paso": VENTANA_S, "top": top}
            if h:
                d["acciones"]["m"] = "mezcla+voz"            # (mejora 2561) X-CLIP grande + VideoPrism + la segunda voz
            elif _mezcla():
                d["acciones"]["m"] = "mezcla"                # (mejora 2356) X-CLIP grande + VideoPrism + SigLIP 2
            elif grande:
                d["acciones"]["m"] = "base+grande"           # (16-dic, mejora 2303) la media de X-CLIP base y grande
            hechos += 1
            if avisar:                               # (2-dic) la pantalla de trabajo: este video y lo que más pasa
                avisar(r, resumen(top), True)
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
        ia_tomas.soltar()
    if hechos:
        log("X-CLIP miró las acciones de %d videos en %.0f s." % (hechos, time.time() - t0))
    return hechos

# -*- coding: utf-8 -*-
"""
florence.py - QUE SE VE en cada foto, con Florence-2 (Microsoft, MIT; florence-community/Florence-2-base, 468 MB en la
cache de Hugging Face).

(1-dic, la persona: «aplica todo») Con mas de MAX_FOTOS_IA fotos, Gemma no las mira y su comentario no decia que se ve.
Florence-2 corre DENTRO del motor de CLIP (motor_clip.py, {"florence": [...]}, se carga la primera vez que se le pide):
0,27 s por foto en lotes de 8 y 2,1 GB de video como mucho (MEDIDO en el XV 21-nov). Describe en ingles («The image
shows a pair of white sneakers with a crown on top of them...»); la descripcion va tal cual al comentario y de ella
salen etiquetas en español (VOCABULARIO). Queda en el cache: d["florence"] = {"v", "en"}.

Sin el modelo, sin el motor de CLIP o en el modo liviano (ia_tomas.CLIP_CPU) no hace nada. TRAILER_FLORENCE=0 lo apaga.
"""
import base64
import io
import os
import re

import rutas

VERSION = 1
REPO = "models--florence-community--Florence-2-base"
LOTE = 8                        # 8 fotos por pedido: 0,27 s por foto (de a una, 1 s)
LADO = 768                      # lo que viaja al motor (Florence las deja en 768)

# (palabra inglesa como regex, etiqueta). En orden: lo concreto primero (el titulo toma las dos primeras)
VOCABULARIO = (
    (r"cake", "pastel"), (r"crown|tiara", "corona"), (r"rings?\b", "anillos"), (r"bouquet", "ramo"),
    (r"shoes|sneakers|heels", "zapatos"), (r"(?:dress|gown)", "vestido"), (r"veil", "velo"),
    (r"priest|white robe|clergy", "sacerdote"), (r"altar|church", "iglesia"), (r"makeup|make-up|lipstick", "maquillaje"),
    (r"mirror", "espejo"), (r"hair(?:style|do)?\b|braid", "peinado"), (r"kiss", "beso"), (r"hug|embrac", "abrazo"),
    (r"toast|raising (?:their )?glass", "brindis"), (r"dance floor|dancing|dance", "baile"),
    (r"microphone|singing|guitar|band\b", "música en vivo"), (r"candles?", "velas"), (r"arch(?:way)?\b", "arco"),
    (r"flowers?|roses?|peonies", "flores"), (r"tables?\b", "mesas"), (r"chairs?", "sillas"),
    (r"decorat", "decoración"), (r"string lights|lights\b|chandelier", "luces"), (r"sign\b|signboard", "letrero"),
    (r"garden|palm trees?|trees", "jardín"), (r"night", "de noche"), (r"car\b", "auto"),
    (r"aerial|drone|bird'?s.eye", "aérea"), (r"turtles?|dogs?|cats?|birds?|animals?", "animales"),
    (r"photographer|camera", "fotógrafo"), (r"group of people|group", "grupo"), (r"couple", "pareja"),
    (r"child|children|kids?\b|boys?\b", "niños"), (r"smil", "sonrisa"),
)
NOVIA = r"\bbride\b|newlywed"


def _snapshot():
    try:                                # (1-dic) primero lo propio (DATOS/ia, lo baja el programa: ia_propia)
        import ia_propia
        return ia_propia.modelo("florence")
    except ImportError:
        pass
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
    if os.environ.get("TRAILER_FLORENCE") == "0":
        return False
    try:
        import ia_tomas
        if ia_tomas.CLIP_CPU or not ia_tomas.con_clip():
            return False
    except Exception:
        return False
    return _snapshot() is not None


def falta(d):
    return d.get("tipo") == "foto" and not d.get("error") and (d.get("florence") or {}).get("v") != VERSION


def _jpg(ruta):
    from PIL import Image, ImageOps
    with Image.open(ruta) as im:
        im.draft("RGB", (LADO * 2, LADO * 2))
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((LADO, LADO))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=90)
    return base64.b64encode(b.getvalue()).decode("ascii")


def describir(pares, log=print, avisar=None):
    """pares: [(entrada del cache, ruta)] de fotos. Pone d["florence"] en cada una. Devuelve cuantas describio.
    (2-dic) avisar(ruta, texto): cada foto descrita, para la pantalla de trabajo (analizar_material._Detalle)."""
    import time
    import ia_tomas
    pares = [(d, r) for d, r in pares if falta(d)]
    if not pares or not disponible():
        return 0
    ia_tomas.usar()
    hechas, t0 = 0, time.time()
    try:
        if not ia_tomas._arrancar(log):
            return 0
        # (4-dic, MEDIDO en el i7-14700F + RTX 5070 Ti: la tarjeta al 20 % mientras describia, esperando a que UN nucleo
        # abriera y achicara las 8 fotos de cada lote) las fotos se preparan en varios nucleos y el lote SIGUIENTE se
        # prepara mientras la tarjeta mira este. El resultado es el mismo
        from concurrent.futures import ThreadPoolExecutor
        import rendimiento
        with ThreadPoolExecutor(rendimiento.a_la_vez(2, 8, 0.5), thread_name_prefix="florence_jpg") as ex:
            def preparar(k):
                return [ex.submit(_jpg, r) for _d, r in pares[k:k + LOTE]]
            listo = preparar(0)
            for i in range(0, len(pares), LOTE):
                rutas.revisar_parada()
                lote = pares[i:i + LOTE]
                futuros, listo = listo, preparar(i + LOTE)
                imgs, ok, rs = [], [], []
                for (d, r), f in zip(lote, futuros):
                    try:
                        imgs.append(f.result())
                        ok.append(d)
                        rs.append(r)
                    except Exception:
                        continue
                if not imgs:
                    continue
                res = ia_tomas._pedir({"florence": imgs}) or {}
                textos = res.get("textos")
                if not isinstance(textos, list) or len(textos) != len(ok):
                    if i == 0:                   # el motor no sabe de Florence (o no cargo): no se insiste
                        log("Aviso: Florence-2 no respondió (%s): las fotos quedan sin descripción."
                            % res.get("error", "?"))
                        return hechas
                    continue
                for d, t, r in zip(ok, textos, rs):
                    d["florence"] = {"v": VERSION, "en": " ".join(str(t or "").split())}
                    hechas += 1
                    if avisar:                   # (el ultimo del lote siempre se cuenta en pantalla)
                        et = etiquetas(d["florence"]["en"])
                        avisar(r, "Ve: " + (", ".join(et[:4]) if et else primera_oracion(d["florence"]["en"])),
                               r is rs[-1])
    finally:
        ia_tomas.soltar()
    if hechas:
        log("Florence-2 describió %d fotos en %.0f s." % (hechas, time.time() - t0))
    return hechas


TRADUCIR_MAX = 120
TRADUCIR_INTENTOS = 2
# (7-dic, VISTO en la boda 28-nov: «a pair of light blue satin pointed toe stiletto heel wedding shoes» salió «Una pareja
# de tenis de seda con tacón puntiato») versión del pedido de ia_local.traducir: lo traducido con uno anterior se vuelve
# a traducir una vez (como mucho TRADUCIR_MAX por análisis); los fallos cuentan de nuevo con cada versión
TRADUCIR_V = 2
# (7-dic, MEDIDO en la boda 27-nov: el armado pasó el análisis dos veces —antes y después de renombrar— y en CADA una Qwen3
# tradujo 120 frases, 108 + 101 s con la persona esperando; la segunda pasada no hacía nada más) motor.armar lo enciende en
# las pasadas que van antes de la última: se traduce una vez por armado, en la última (y sin límite de tiempo en el
# análisis de la sala de espera)
SIN_TRADUCIR = {"si": False}


def _falta_traducir(fl):
    """¿Esta descripción de Florence-2 se pide traducir? Sin traducción o traducida con un pedido viejo, y sin
    TRADUCIR_INTENTOS fallos con el pedido de hoy."""
    if not (fl or {}).get("en"):
        return False
    if fl.get("es") and int(fl.get("es_v") or 1) >= TRADUCIR_V:
        return False
    return int(fl.get("es_fallo_v") or 1) < TRADUCIR_V or int(fl.get("es_intentos") or 0) < TRADUCIR_INTENTOS


def primera_oracion(texto):
    """«The image shows a cake on a table. In the background...» -> «The image shows a cake on a table.»"""
    t = " ".join(str(texto or "").split())
    i = t.find(". ")
    return t[:i + 1] if i > 0 else t


def por_traducir(pares, nuevas=0):
    """(2-dic) Cuantas frases pediria traducir() ahora (con `nuevas` fotos que se van a describir antes): para la cuenta
    de la pantalla de trabajo. 0 sin las IAs de esta PC."""
    if SIN_TRADUCIR.get("si"):
        return 0
    try:
        import ia_local
        if not ia_local.disponible():
            return 0
    except Exception:
        return 0
    ya = len([1 for d, _r in pares if _falta_traducir(d.get("florence"))])
    return min(TRADUCIR_MAX, ya + int(nuevas or 0))


def traducir(pares, log=print, avisar=None):
    """(1-dic) La descripcion en español (d["florence"]["es"]) con Qwen3 1,7B de las IAs de ESTA PC (ia_local), para las
    que aun no la tienen. Sin ellas, nada (queda la frase en ingles). Devuelve cuantas tradujo."""
    import time
    if SIN_TRADUCIR.get("si"):
        return 0
    try:
        import ia_local
    except Exception:
        return 0
    # (2-dic, MEDIDO con el material ya analizado: 23 s de CADA armado en 16 frases que nunca quedaban traducidas —con la
    # IA de vista cargada a la vez, Qwen3 no contestaba bien— y se volvían a pedir la vez siguiente) una frase que falló 2
    # veces ya no se pide en cada armado (queda en inglés), y un lote que falla entero corta los demás de esta vez
    # (7-dic) primero las que no tienen ninguna; luego las traducidas con un pedido viejo (TRADUCIR_V)
    pend = sorted([(d, _r) for d, _r in pares if _falta_traducir(d.get("florence"))],
                  key=lambda p: bool(p[0]["florence"].get("es")))
    if not pend or not ia_local.disponible():
        return 0
    # (1-dic, MEDIDO: 47 s cada 8 frases enteras, 34 min para 343 fotos) solo la PRIMERA oración (lo que se ve; el resto
    # es el fondo) y como mucho TRADUCIR_MAX por análisis: lo que falta sigue en el próximo
    pend = pend[:TRADUCIR_MAX]
    t0, n = time.time(), 0
    ia_local.usar()
    try:
        for a in range(0, len(pend), 32):
            rutas.revisar_parada()
            lote = pend[a:a + 32]
            bien = 0
            for (d, r), t in zip(lote, ia_local.traducir([primera_oracion(d["florence"]["en"]) for d, _r in lote], log)):
                fl = d["florence"]
                if t:
                    d["florence"] = dict(fl, es=t, es_v=TRADUCIR_V)
                    n += 1
                    bien += 1
                    if avisar:
                        avisar(r, str(t), r is lote[-1][1])
                else:                                # (los fallos con un pedido viejo no cuentan para el de hoy)
                    antes = int(fl.get("es_intentos") or 0) if int(fl.get("es_fallo_v") or 1) >= TRADUCIR_V else 0
                    d["florence"] = dict(fl, es_intentos=antes + 1, es_fallo_v=TRADUCIR_V)
            if not bien:
                break
    finally:
        ia_local.soltar()
    if n and log:
        log("Qwen3 tradujo al español %d descripciones de fotos en %.0f s." % (n, time.time() - t0))
    return n


def etiquetas(texto, tipo=None):
    """Las etiquetas en español de una descripcion de Florence-2 (sin repetir, en el orden de VOCABULARIO)."""
    t = str(texto or "").lower()
    out = []
    if re.search(NOVIA, t):
        out.append("novia" if tipo == "boda" else "festejada")
    for patron, et in VOCABULARIO:
        if et not in out and re.search(r"\b(?:%s)" % patron, t):
            out.append(et)
    return out

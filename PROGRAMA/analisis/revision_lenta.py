# -*- coding: utf-8 -*-
"""Lo que puede ir en CÁMARA LENTA, revisado por la IA grande cada medio segundo (16-dic, mejora 2313).

La persona: «no quiero tomas malas… que sea profesional el análisis, aunque tarde» y «sí, hazlo» (revisar cada medio
segundo, al analizar, los tramos que pueden ir en cámara lenta o al final). VISTO en la boda 14-nov: el plano final del
1 y del 3 min (la 086, los novios, en lento) llevaba a los 8 s el celular de un invitado cruzando delante, borroso. Ni las
medidas (nitidez igual, luz +0,05) ni Gemma lo veían: la revisión cuadro por cuadro mira uno cada ~3 s (miró 7,75 s,
«bien») y su «estorbo» exige que tape un tercio de la imagen. MEDIDO con la pregunta de aquí (PROMPT): estorbo en 8 y
8,25 s de la 086 y ninguno en 10 cuadros limpios de control; 0,6 s por cuadro con 8 a la vez (Gemma 4 12B en GGUF).
(VISTO en la 075, los novios sentados vistos entre plantas del jardín: sin decirlo, el marco de hojas salía «estorbo» en
casi todos los cuadros: la pregunta lo excluye salvo que tape la cara.)

Qué se mira: cada medio segundo FIRME de cada video que no sea aéreo ni de decoración (temblor <= TEMBLOR_PICO y barrido
<= BARRIDO_PICO, los mismos topes que la cámara lenta del armado: build_trailers.LENTO_*_PICO) en tramos de al menos
SEGUIDOS_MIN medios segundos: lo demás nunca va en lento. Se le pregunta a la 12B si algo borroso delante tapa o cruza
cualquier parte del cuadro, si la persona principal está de espaldas y si está nítida.

Queda en ia["limpio"] = {"v", "paso", "ia", "vistos": [[a, b]] (tramos revisados, segundos), "malos": [[t, motivo,
qué, desde, hasta]], "limpios": [t afinados], "afinado"} con motivo «estorbo», «espaldas» o «borrosa»; (desde, hasta)
es lo sucio, entre los cuadros revisados limpios de cada lado (poner_tramos; lo que cruza, afinado a 1/8 de paso). Solo material NUEVO («lo analizado no se vuelve a analizar»):
analizar_material deja la marca {"v": 0} a cada toma cuando la 12B la mira de principio a fin y aquí se revisan las
marcadas; un evento ya analizado no pasa por aquí al rearmar. Para uno ya analizado: herramientas/revisar_lentos.py.
El armado (build_trailers.Planificador.sucio_en) no pone en lento ni de plano final un tramo con algo de esto.
"""
import os
import json
import math
import threading

import rutas

LIMPIO_V = 1
PASO = 0.5                     # medio segundo, como las medidas de la vista (build_trailers.PASO_CALIDAD)
TEMBLOR_PICO, BARRIDO_PICO = 2.0, 3.0     # = build_trailers.LENTO_TEMBLOR_PICO / LENTO_BARRIDO_PICO
SEGUIDOS_MIN = 2               # tramos firmes de al menos 1 s (un lento de 1,5 s en pantalla gasta 0,75 s de toma)
A_LA_VEZ = 8                   # cuadros preguntados a la vez (como vision_ia.segunda_mirada)
MOTIVOS = ("estorbo", "espaldas", "borrosa", "sin_ver")    # sin_ver: la IA no contestó ni a la segunda (mejora 2336)
# (17-dic, mejora 2336, la persona: «sigue mejorando las inteligencias locales») DE LEJOS Y LUEGO DE CERCA: en la XV del
# 13-dic esta revisión fue 30 de los 42 min de IA (3184 cuadros) y la ceremonia entera en trípode (8 min, 957 cuadros)
# se llevó 9,5 min con 857 cuadros de espaldas o con cabezas delante. En un tramo firme de LARGO_MIN medios segundos o
# más se mira primero uno de cada SALTO; entre dos vistos MALOS (ninguno «borrosa», que dura poco) lo de en medio queda
# malo sin preguntar; entre uno limpio o sin respuesta y cualquiera, se pregunta cada medio segundo como siempre. Nunca da
# por limpio algo sin verlo. SIMULADO con las respuestas reales de ese evento (scratchpad sim_lento.py): 782 cuadros
# menos (7 min) y solo 36 limpios (2,3 %) quedan fuera, 3 trocitos de 1 s o más dentro de tramos malos.
SALTO = 3
LARGO_MIN = 16
AFINAR = ("estorbo",)          # lo que entra de golpe: su borde se busca a 1/8 de paso (afinar)
PROMPT = (
    "Cuadro de un video de boda o quinceañera que va a ir en CÁMARA LENTA en un tráiler profesional: tiene que estar "
    "limpio. Mira primero los BORDES y las esquinas del cuadro y luego el centro. Responde SOLO un JSON con:\n"
    "\"que_hay_delante\": en pocas palabras, qué hay más cerca de la cámara, delante de las personas principales "
    "(\"nada\" si nada);\n"
    "\"estorbo\": true si algo en PRIMER PLANO, BORROSO o fuera de foco, tapa o cruza CUALQUIER parte del cuadro, aunque "
    "sea solo un costado o una esquina: un celular o su pantalla, una cámara, una mano, un brazo, una cabeza, un hombro, "
    "una espalda o una persona pasando pegada al lente. false si delante no hay nada así (la gente nítida del fondo, "
    "los invitados de pie o las luces del lugar NO son estorbo). Tampoco son estorbo: las MANOS o brazos de quien hace "
    "la acción (peinar, maquillar, poner la corona, el velo, el anillo o el ramo, sostener el micrófono), las burbujas, "
    "el confeti o los pétalos, ni las flores, plantas, hojas, velas o adornos del lugar delante como MARCO del cuadro "
    "aunque estén borrosos, salvo que tapen la CARA de la persona principal;\n"
    "\"espaldas\": true si la persona principal está de espaldas a la cámara y no se le ve la cara;\n"
    "\"nitido\": true si las personas principales se ven nítidas; false si están borrosas o movidas.")
FORMATO = {"type": "object", "properties": {"que_hay_delante": {"type": "string"}, "estorbo": {"type": "boolean"},
                                            "espaldas": {"type": "boolean"}, "nitido": {"type": "boolean"}},
           "required": ["que_hay_delante", "estorbo", "espaldas", "nitido"]}


S_CUADRO = 0.55                # s por cuadro con A_LA_VEZ (MEDIDO 16-dic: 3979 cuadros en 37 min, Gemma 4 12B)


def _activa():
    try:
        import mejoras
        return mejoras.activa(2313)
    except Exception:
        return True


def _mejora_2319():
    try:
        import mejoras
        return mejoras.activa(2319)
    except Exception:
        return True


def _mejora_2343():
    try:
        import mejoras
        return mejoras.activa(2343)
    except Exception:
        return True


# (17-dic, mejora 2343, la persona: «agrega más micro animaciones por procesos y análisis») la página del armado no
# enseñaba NADA propio de esta revisión (37 min en la boda 13-dic: solo una línea en «Lo que hace ahora»). Cada toma
# revisada manda lo que la página dibuja con la tira de «de principio a fin» (Trabajo.qml, finV): los cuadros sucios
# con su motivo, unos limpios, lo que dura, el tramo limpio más largo y los segundos limpios
_ESTADO_PANTALLA = {"estorbo": "delante", "espaldas": "espaldas", "borrosa": "borrosa", "sin_ver": "sin_ver"}


def para_pantalla(d, lim):
    """{"c": [[segundo, estado]] (≤ 14), "d": dura, "a"-"b": el tramo limpio más largo, "l": segundos limpios,
    "m": cuadros sucios, "lento": 1} para la línea «IA lenta» (trailer_xv._evento_trabajo)."""
    malos = sorted(lim.get("malos") or [], key=lambda m: float(m[0]))
    limpios = _limpios(lim)
    tramos, ini, ant = [], None, None
    for t in limpios:                                    # los limpios seguidos (medio segundo entre uno y otro)
        if ini is None or t - ant > PASO * 1.01:
            if ini is not None:
                tramos.append((ini, ant))
            ini = t
        ant = t
    if ini is not None:
        tramos.append((ini, ant))
    tramos = [(max(0.0, a - PASO / 2), b + PASO / 2) for a, b in tramos]
    largo = max(tramos, key=lambda x: x[1] - x[0]) if tramos else (0.0, 0.0)
    paso = max(1, int(math.ceil(len(malos) / 10.0)))
    c = [[round(float(m[0]), 2), _ESTADO_PANTALLA.get(str(m[1]), "tapada")] for m in malos[::paso]][:10]
    for a, b in sorted(tramos, key=lambda x: x[0] - x[1])[:14 - len(c)][:4]:
        c.append([round((a + b) / 2, 2), "bien"])
    dur = float(d.get("dur") or 0) or (max([x[1] for x in tramos] + [float(m[0]) for m in malos] + [0.0]) + PASO)
    return {"c": sorted(c), "d": round(dur, 2), "a": round(largo[0], 2), "b": round(largo[1], 2),
            "l": round(len(limpios) * PASO, 1), "m": len(malos), "lento": 1}


def tramos_firmes(d):
    """[(i0, i1)] medios segundos (i1 incluido) firmes de una toma, de al menos SEGUIDOS_MIN seguidos."""
    vi = d.get("vista") or {}
    pan = vi.get("pan") or []
    tem = d.get("temblor") or []
    n = min(len(pan), len(tem))
    firme = [float(tem[i]) <= TEMBLOR_PICO and math.hypot(float(pan[i][0]), float(pan[i][1])) <= BARRIDO_PICO
             for i in range(n)]
    out, i = [], 0
    while i < n:
        if not firme[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and firme[j + 1]:
            j += 1
        if j - i + 1 >= SEGUIDOS_MIN:
            out.append((i, j))
        i = j + 1
    return out


def se_mira(d):
    """La toma puede ir en lento: video (no aéreo ni foto), sin error ni descartada y que no es de decoración."""
    if d.get("tipo") != "video" or d.get("error") or d.get("descartar") or float(d.get("dur") or 0) < 1.0:
        return False
    try:
        import analizar_material
        if analizar_material.es_decoracion(d):
            return False
    except Exception:
        pass
    return True


def marcar(d):
    """Deja la toma pendiente de revisar (la llama analizar_material al mirarla de principio a fin con la 12B)."""
    ia = d.get("ia")
    if isinstance(ia, dict) and not isinstance(ia.get("limpio"), dict):
        ia["limpio"] = {"v": 0}


def pendiente(d):
    lim = (d.get("ia") or {}).get("limpio")
    return isinstance(lim, dict) and int(lim.get("v") or 0) < LIMPIO_V


def _preguntar(ruta, t):
    """{"estorbo", "espaldas", "nitido", "que_hay_delante"} del cuadro de ese segundo, o None si no se pudo."""
    import vision_ia
    rutas.revisar_parada()                        # «Cancelar»
    # (22-dic, MEDIDO en 110 cuadros del XV 13-dic, mirados a ojo los 17 en que no coinciden) SIEMPRE a 448 px y con la
    # imagen delante: a 1072 (2550) se le pasan las sillas pegadas al lente y quien sale movido, y con la pregunta
    # delante («texto_primero») casi no ve estorbos (coincide en 76 de 110 en vez de 103)
    img = vision_ia._cuadro_de(ruta, t, vision_ia.LADO_CHICO)
    if not img:
        return None
    cuerpo = {"model": vision_ia.MODELO_GEMMA, "stream": False, "format": FORMATO, "keep_alive": "10m",
              "options": {"temperature": 0, "num_predict": 120, "num_ctx": vision_ia.NUM_CTX},
              "messages": [{"role": "user", "content": PROMPT, "images": [img]}]}
    try:
        r = vision_ia._pedir("/api/chat", cuerpo, timeout=120.0)
        return json.loads(r["message"]["content"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    except Exception as ex:                       # la IA se cayó (vision_ia.IACaida) o se canceló: sin este cuadro
        if isinstance(ex, rutas.Detenido):
            raise
        return None


def _solo_lugar(que):
    """¿Lo que la IA dice que hay delante son solo plantas, flores o adornos del lugar (un marco), sin nadie ni nada de
    las personas? MEDIDO en la boda 14-nov con la pregunta ya afinada: de 157 «estorbos», 98 eran hojas de palma o de
    plantas y flores delante, el encuadre a propósito del jardín (062, 063, 072: los invitados vistos entre palmas)."""
    q = " %s " % " ".join(str(que or "").lower().split())
    if any(p in q for p in PERSONAS):
        return False
    return any(p in q for p in LUGAR)


LUGAR = ("hoja", "planta", "palma", "flor", "follaje", "orquíde", "orquide", "rama", "bambú", "bambu", "maceta",
         "burbuja", "confeti", "pétalo", "petalo", "vela", "adorno", "arreglo", "columna", "cortina", "mesa", "copa",
         "botella", "bebida")
PERSONAS = ("persona", "hombre", "mujer", "niñ", "invitad", "gente", "mano", "brazo", "cabeza", "hombro", "espalda",
            "celular", "teléfono", "telefono", "cámara", "camara", "pantalla", "vestido", "velo", "cabello", "pelo",
            "fotógraf", "fotograf", "micrófono", "microfono")


def _motivo(r):
    if not isinstance(r, dict):
        return ""
    si = __import__("vision_ia")._si
    if si(r.get("estorbo")) and not _solo_lugar(r.get("que_hay_delante")):
        return "estorbo"
    if si(r.get("espaldas")):
        return "espaldas"
    if r.get("nitido") is not None and not si(r.get("nitido")):
        return "borrosa"
    return ""


def _mejora_2336():
    try:
        import mejoras
        return mejoras.activa(2336)
    except Exception:
        return True


def _mejora_2382():
    try:
        import mejoras
        return mejoras.activa(2382)
    except Exception:
        return True


def ya_malos(d, ts):
    """(20-dic, mejora 2382; MEDIDO con el análisis de la boda 27-nov: 705 de los 7873 medios segundos firmes, 9 %, unos
    6 min de IA) {segundo: por qué} de los medios segundos que el análisis YA sabe que no sirven y por eso no se le
    preguntan a la IA: toda la toma si la 12B la dio por mala de principio a fin o dijo que no sirve, y el arranque y
    el final que la 12B dijo que sobran (detalle: ini_s / fin_s). Quedan como «sin_ver», lo mismo que un cuadro que la
    IA no contestó: NUNCA van en cámara lenta ni de plano final (no se da nada por limpio sin verlo)."""
    ia = d.get("ia") if isinstance(d.get("ia"), dict) else {}
    det = ia.get("detalle") if isinstance(ia.get("detalle"), dict) else {}
    if det.get("mala") or ia.get("util") is False:
        return {t: "toma mala" for t in ts}
    try:
        dur = float(d.get("dur") or 0.0)
        ini = float(det.get("ini_s") or 0.0) if det.get("inicio") is False else 0.0
        fin = float(det.get("fin_s") or 0.0) if det.get("final") is False else 0.0
    except (TypeError, ValueError):
        return {}
    out = {}
    for t in ts:
        if ini > 0 and t < ini:
            out[t] = "arranque que no sirve"
        elif fin > 0 and dur > 0 and t > dur - fin:
            out[t] = "final que no sirve"
    return out


def _mirar(ruta, ts):
    """[respuesta o None] de cada segundo de ts, A_LA_VEZ a la vez."""
    from concurrent.futures import ThreadPoolExecutor
    if not ts:
        return []
    with ThreadPoolExecutor(A_LA_VEZ) as ex:
        return list(ex.map(lambda t: _preguntar(ruta, t), ts))


def _grupos(ts):
    """Los segundos de ts partidos en sus tramos firmes (seguidos de PASO en PASO)."""
    out = []
    for t in ts:
        if out and t - out[-1][-1] <= PASO * 1.5:
            out[-1].append(t)
        else:
            out.append([t])
    return out


def _de_lejos(ruta, ts):
    """(mejora 2336) ({segundo: respuesta o None}, {segundo: motivo deducido}): de lejos y luego de cerca (SALTO)."""
    grupos = _grupos(ts)
    marcas = [sorted(set(range(0, len(g), SALTO)) | {len(g) - 1}) if len(g) >= LARGO_MIN else list(range(len(g)))
              for g in grupos]
    lejos = [g[i] for g, idx in zip(grupos, marcas) for i in idx]
    res = dict(zip(lejos, _mirar(ruta, lejos)))
    deducidos, cerca = {}, []
    for g, idx in zip(grupos, marcas):
        for i, j in zip(idx, idx[1:]):
            if j - i < 2:
                continue
            a, b = _motivo(res.get(g[i])), _motivo(res.get(g[j]))
            if a and b and "borrosa" not in (a, b):
                deducidos.update((g[k], a) for k in range(i + 1, j))
            else:
                cerca += g[i + 1:j]
    res.update(zip(cerca, _mirar(ruta, cerca)))
    return res, deducidos


def _rejilla(lim):
    """Los segundos revisados (el centro de cada medio segundo de los tramos «vistos»)."""
    out = []
    for a, b in lim.get("vistos") or []:
        n = int(round((float(b) - float(a)) / PASO))
        out += [round(float(a) + (k + 0.5) * PASO, 3) for k in range(n)]
    return out


def _limpios(lim):
    malos = {round(float(m[0]), 3) for m in lim.get("malos") or []}
    return sorted({t for t in _rejilla(lim) if t not in malos} | {round(float(t), 3) for t in lim.get("limpios") or []})


def poner_tramos(lim):
    """Cada malo queda [t, motivo, qué, desde, hasta]: lo sucio llega hasta el cuadro revisado LIMPIO más cercano de
    cada lado (a lo sumo PASO; sin vecino limpio, PASO entero). Lo que se usa en lento termina en un cuadro visto limpio."""
    limpios = _limpios(lim)
    out = []
    for m in lim.get("malos") or []:
        t = float(m[0])
        a = max([c for c in limpios if t - PASO - 1e-6 <= c < t] or [t - PASO])
        b = min([c for c in limpios if t < c <= t + PASO + 1e-6] or [t + PASO])
        out.append([round(t, 3), str(m[1]), str(m[2]) if len(m) > 2 else "", round(a, 3), round(b, 3)])
    lim["malos"] = sorted(out)
    return lim


def afinar(ruta, lim):
    """Dónde entra y sale de verdad lo que CRUZA delante (AFINAR): en cada borde con un cuadro limpio al lado se mira
    a 1/4 de paso y luego a 1/8 (2 cuadros por borde). VISTO en la 086 de la boda 14-nov: 7,75 s limpio, 8,25 s el
    celular, y el celular entra a los 7,95 s: con el borde a la mitad (8,0) el final enseñaba su orilla."""
    from concurrent.futures import ThreadPoolExecutor
    limpios = set(_limpios(lim))
    bordes = [(round(float(m[0]), 3), lado) for m in lim.get("malos") or [] if m[1] in AFINAR
              for lado in (-1.0, 1.0) if round(float(m[0]) + lado * PASO, 3) in limpios]

    def mirar(ts):
        with ThreadPoolExecutor(A_LA_VEZ) as ex:
            res = list(ex.map(lambda x: _preguntar(ruta, x), ts))
        return [None if r is None else (_motivo(r), " ".join(str(r.get("que_hay_delante") or "").split())[:40])
                for r in res]

    def anotar(t, r):
        if r[0]:
            lim["malos"].append([t, r[0], r[1]])
        else:
            lim.setdefault("limpios", []).append(t)
    if bordes:
        medio = [round(t + lado * PASO / 2, 3) for t, lado in bordes]
        r1 = mirar(medio)
        ts2 = []
        for (t, lado), tm, r in zip(bordes, medio, r1):
            if r is None:                             # sin respuesta: ese borde queda entero (PASO)
                continue
            anotar(tm, r)
            ts2.append(round(t + lado * PASO / 4, 3) if not r[0] else round(t + lado * 3 * PASO / 4, 3))
        for tm, r in zip(ts2, mirar(ts2)):
            if r is not None:
                anotar(tm, r)
    lim["afinado"] = True
    return poner_tramos(lim)


def revisar(tomas, log=print, al_toma=None):
    """tomas: [dict de la toma del análisis] -> cuántas quedaron revisadas. Cada una recibe ia["limpio"]. Solo con la
    IA GRANDE encendida (vision_ia.grande); sin ella no hace nada (quedan pendientes). al_toma(d): al terminar cada una
    (para guardar sobre la marcha)."""
    import vision_ia
    if not tomas:
        return 0
    if not vision_ia.modelo(log) or not vision_ia.grande():
        log("La revisión de lo que puede ir en cámara lenta necesita la IA grande (Gemma 4 12B): queda para después.")
        return 0
    plan = []                                     # (toma, [segundos], [tramos en segundos], {segundo ya sabido malo})
    sin_sabidos = _mejora_2382()
    for d in tomas:
        tramos = tramos_firmes(d) if se_mira(d) else []
        ts = [round((i + 0.5) * PASO, 2) for a, b in tramos for i in range(a, b + 1)]
        plan.append((d, ts, [[round(a * PASO, 2), round((b + 1) * PASO, 2)] for a, b in tramos],
                     ya_malos(d, ts) if sin_sabidos else {}))
    total = sum(len(p[1]) - len(p[3]) for p in plan)
    # (16-dic, la persona: «creo que se trabó el análisis») 3979 cuadros de 39 tomas tardaron 37 min (0,55 s por
    # cuadro) y la página del armado se quedaba en «Analizar 0 %»: se dice cuánto tarda y cada toma avisa al terminar
    # (interfaz/progreso.py la cuenta: pista «IA lenta»)
    cuenta = _mejora_2319()
    log("La IA revisa cada medio segundo lo que puede ir en cámara lenta (%d cuadros de %d tomas%s): algo borroso que "
        "cruza delante, de espaldas o borroso…" % (total, sum(1 for p in plan if p[1]),
                                                   ", unos %d min" % max(1, round(total * S_CUADRO * (
                                                       0.8 if _mejora_2336() else 1.0) / 60.0))
                                                   if cuenta and total else ""))
    candado = threading.Lock()
    hechas, vistos_n, deducidos_n, sabidos_n = [0], [0], [0], [0]
    nuevo = _mejora_2336()

    def una(p):
        d, ts, tramos, sabidos = p
        malos = []
        deducidos = {}
        if ts:
            ts_ia = [t for t in ts if t not in sabidos]   # (mejora 2382) lo que ya se sabe malo no se pregunta
            if nuevo:
                res, deducidos = _de_lejos(d["ruta"], ts_ia)
                # (mejora 2336) sin respuesta = otra oportunidad; antes contaba como LIMPIO y podía ir en lento
                otra = [t for t in ts_ia if t not in deducidos and res.get(t) is None]
                res.update((t, r) for t, r in zip(otra, _mirar(d["ruta"], otra)) if r is not None)
            else:
                res = dict(zip(ts_ia, _mirar(d["ruta"], ts_ia)))
            preguntados = [t for t in ts_ia if t not in deducidos]
            sin_respuesta = sum(1 for t in preguntados if res.get(t) is None)
            if sin_respuesta > len(preguntados) // 2:     # la IA no contestó: queda pendiente para otra vez
                return None
            for t in ts:
                if t in sabidos:
                    malos.append([t, "sin_ver", sabidos[t]])
                    continue
                if t in deducidos:
                    malos.append([t, deducidos[t], ""])
                    continue
                r = res.get(t)
                m = _motivo(r) or ("sin_ver" if nuevo and r is None else "")
                if m:
                    malos.append([t, m, " ".join(str((r or {}).get("que_hay_delante") or "").split())[:40]])
        lim = afinar(d["ruta"], {"v": LIMPIO_V, "paso": PASO, "ia": "12B", "vistos": tramos, "malos": malos})
        malos = lim["malos"]
        with candado:
            d.setdefault("ia", {})["limpio"] = lim
            hechas[0] += 1
            vistos_n[0] += len(ts)
            deducidos_n[0] += len(deducidos)
            sabidos_n[0] += len(sabidos)
            if ts and _mejora_2343():
                try:                             # (mejora 2343) cada toma, con lo que la página dibuja
                    pant = " | " + json.dumps(para_pantalla(d, lim), separators=(",", ":"))
                except Exception:
                    pant = ""
                log("  IA lenta %d/%d  %s: %s%s" % (
                    hechas[0], len(plan), os.path.basename(str(d.get("ruta"))),
                    ", ".join("%s %.2f s" % (m[1], m[0]) for m in malos[:6]) if malos else "limpia", pant))
            elif malos:
                log("  IA lenta %d/%d  %s: %s" % (hechas[0], len(plan), os.path.basename(str(d.get("ruta"))),
                                                  ", ".join("%s %.2f s%s" % (m[1], m[0], " (%s)" % m[2] if m[2] and
                                                                             m[2] != "nada" else "") for m in malos[:6])))
            elif cuenta or hechas[0] % 20 == 0:
                log("  IA lenta %d/%d  %s: %s" % (hechas[0], len(plan), os.path.basename(str(d.get("ruta"))),
                                                  "limpia" if ts else "sin tramos firmes"))
        if al_toma is not None:
            al_toma(d)
        return lim

    # de a una toma (sus cuadros, 8 a la vez): lo revisado se guarda toma a toma y un corte no lo pierde
    for p in plan:
        una(p)
    malos = sum(len((p[0].get("ia") or {}).get("limpio", {}).get("malos") or []) for p in plan)
    log("Cámara lenta revisada: %d cuadros, %d con algo delante, de espaldas o borrosos%s." % (
        vistos_n[0], malos, " (%d preguntados; %d entre dos malos%s, sin preguntar)" % (
            vistos_n[0] - deducidos_n[0] - sabidos_n[0], deducidos_n[0],
            " y %d que el análisis ya sabía malos" % sabidos_n[0] if sabidos_n[0] else "")
        if deducidos_n[0] or sabidos_n[0] else ""))
    return hechas[0]

# -*- coding: utf-8 -*-
"""
vertical.py - (1.9.1) Lo grabado en HORIZONTAL dentro de una linea 9:16 (las plantillas verticales y el formato
VERTICAL): se ve la franja de lo importante, no la del centro.

La persona (22-nov): «si escojo plantillas, igual armas con lo de video en horizontal adaptado a vertical para llenar
las plantillas; pule más eso y en los videos largos hazlo mejor». Su XV 2026-11-15 no tenia ni un video vertical y en
9:16 solo entraban los verticales y el dron: las 4 plantillas salieron con 2-3 tomas de dron (20 huecos, 3 tomas).

Un 16:9 que llena el alto de un 9:16 deja ver una franja de 9/16 : 16/9 = 31,6 % de su ancho (de un 5,3K son 1681 px:
sobra para los 1080 de la linea; de un HD, 607 px: se ve blando, por eso pesa menos en el plan). Esa franja se corre:

  medir(item, ini, dur, ps, tipo)  las caras de unos cuadros del tramo (YuNet, como caras.py; del proxy si lo hay: se
                                   lee 10 veces mas rapido), cuales son de la festejada (SFace contra la huella media de
                                   su persona) y, si asi no se supo, DONDE esta ella segun la IA de vista (Qwen3-VL, una
                                   caja). MEDIDO con el XV 2026-11-15: en los planos abiertos de la fiesta su cara mide
                                   3-5 % del alto y SFace no la distingue: la franja se iba a la persona mas cercana a la
                                   camara (6 de 12 planos peor que el centro); la IA la ubico por el vestido en 7 de 7 y
                                   dijo «nadie» en el que no estaba (0,85 s por cuadro). Queda en datos/analisis/vertical.json.
  camino(medida, franja, dur)      donde va la franja: la festejada al centro; si no sale, lo principal (la IA) o las
                                   caras grandes; una cara cortada por el borde cuenta EN CONTRA (mejor fuera que a
                                   medias). Fija si todo cabe; en los planos largos (MOVER_MIN_S) que lo necesitan,
                                   sigue a la persona con un movimiento suave, como un camarografo («en los videos
                                   largos hazlo mejor»).
  pan_para(c, ...)                 el Pan de DaVinci (pixeles de la linea) para una franja fija.
  aplicar_camino(x, ...)           la franja que se mueve: un Transform de Fusion «REENCUADRE» despues del
                                   estabilizador (Fusion junta los dos Transform: se remuestrea una sola vez).
"""
import hashlib
import io
import json
import math
import os
import subprocess
import threading
import time

import rutas

CACHE = os.path.join(rutas.ANALISIS, "vertical.json")
VERSION = 1
ANCHO_LEER = 960                  # px de ancho de los cuadros que se miran (el proxy ya viene asi)
CADA_S = 0.4                      # un cuadro cada tanto del tramo...
CUADROS_MIN, CUADROS_MAX = 3, 14  # ...entre tantos
CARA_MIN = 0.03                   # caras desde este alto (las de 3-4,5 % no las cuenta caras.py, pero cortarlas se ve)
HUELLA_MIN = 0.07                 # alto desde el que se mira QUIEN es (mas chica, SFace no la distingue)
try:                              # parecido con la huella media de la festejada desde el que es ella: va con la huella (caras.UMBRALES)
    from caras import PROTA as PARECIDO_PROTA
except Exception:
    PARECIDO_PROTA = 0.36
PARECIDO_DE_CERCA = 0.10          # y este más si la cara solo se ve de cerca (caras.mas_de_cerca)
PROTAS_POR_TIPO = {"boda": 2}     # como escenas_ia: en una boda, los dos novios
SFACE_BASTA = 0.5                 # si SFace la reconocio en al menos esta parte de los cuadros, no se pregunta a la IA
# (MEDIDO, VERTICAL 15 min del XV: 2,1 s por plano con dos preguntas por plano largo = 8 min para 267 planos) una sola
# pregunta por plano (a la mitad) y a ella se la sigue de cuadro en cuadro por su cara (_seguir_prota); y no se pregunta
# en las tomas donde ella no puede estar: ni SFace la vio en el archivo ni la IA del analisis la nombro
PUEDE_ESTAR = ("festejada", "novia", "novio", "vestido", "baile", "primer_baile", "beso", "votos")
IA_LENTA_S = 3.0                  # si la IA tarda mas que esto por cuadro (DaVinci lleno la tarjeta y quedo en el
#                                   procesador: 5-10 veces mas lenta), se deja y sigue con las caras
IA_PRESUPUESTO_S = 180.0          # segundos de IA por armado como mucho (lo demas, con las caras)
# (25-dic, mejora 2956; la misma idea que la 2952) dos respuestas de mas de 3 s —la PC ocupada un momento— apagaban la IA para el
# resto del video, y los 180 s se acababan antes en un equipo mas lento: el mismo evento salia con otras franjas y, como el juez
# mira la franja, con otras tomas. Se cuenta lo que se le pregunta, igual en cualquier equipo. El reloj queda para cuando se atasca
# —seguidas y muy lentas: esta en el procesador— y para que el armado no se alargue por ella mas de esta parte de lo que suele durar
IA_PREGUNTAS_MAX = 240            # por video: lo que esta PC contesta en esos 180 s (MEDIDO en la boda 62: 290 entre TODOS sus videos)
IA_ATASCADA = (6, 10.0)           # tantas respuestas seguidas de mas de estos segundos
IA_ALARGA = 0.15
ARMADO_CORTO_S = 300.0            # lo que se cuenta que dura un armado si aun no hay ninguno medido
PESO_PROTA = 3.0                  # la festejada pesa como tres caras de su tamaño
PESO_CAJA_PROTA = 0.6             # la caja de la festejada que dio la IA (como una cara grande de ella)
PESO_CAJA_OTRO = 0.25             # la caja de lo principal cuando ella no esta
PESO_FOCO = 0.6                   # quien habla / lo que vio la IA en un dron (lo pone quien llama)
CORTE = 1.5                       # una cara a medias: suma lo que se ve de ella MENOS esto (x su peso)
# (24-dic, mejora 2891; VISTO en el vertical de 1 min de la boda 62, 0:23: los novios a 0,29 y 0,58 del ancho cabían justos y la
# cara de ella quedó partida por el borde) la cara de los novios o la festejada va con este aire a cada lado (x su ancho): si
# los dos no caben así, se ve a uno entero y al otro no, en vez de a los dos a medias
CARA_AIRE = 0.25
CENTRADO = 0.5                    # cuanto pesa que lo principal quede al centro (contra que entre: 1)
# (1.9.1) la franja que SIGUE a la persona va en un Transform de Fusion (aplicar_camino) y no se ha visto todavia en un
# render de una linea 9:16: si DaVinci le diera al comp la imagen ya recortada al 9:16 (y no la toma entera), correrla
# descubriria bordes negros. Apagado hasta verlo en DaVinci (TRAILER_SEGUIR=1 lo prende para probar); mientras, cada
# plano va con la mejor franja FIJA para todo el plano (en la prueba con el XV, 35 de 40 planos largos igual quedaban
# fijos)
SEGUIR = os.environ.get("TRAILER_SEGUIR") == "1"
MOVER_MIN_S = 2.0                 # solo los planos de al menos esto (en la linea) pueden mover la franja
MOVER_MIN = 0.04                  # si el camino recorre menos que esto (del ancho de la toma), queda fija
MOVER_GANA = 0.12                 # y solo se mueve si asi se ve al menos un 12 % mejor que fija
VEL_MAX = 0.30                    # lo mas rapido que se corre la franja (anchos de la toma por segundo)
QUEDARSE = 2.0                    # costo de correrse (x lo corrido x el peso tipico): no salta de una cara a otra
SUAVE_S = 0.5                     # suavizado del camino (s)
PASO = 0.01                       # rejilla de posiciones de la franja (parte del ancho de la toma)

# quien es lo principal de cada tipo de evento (la pregunta va en ingles: Qwen3-VL ubica mejor asi, ver encuadre.py)
QUIEN = {"xv": "the quinceañera (the birthday girl wearing the big ball gown, sometimes with a crown)",
         "boda": "the bride and the groom (one box around both; if only one of them is in the frame, that one)",
         "bautizo": "the baby being baptized (with whoever is holding the baby)",
         "graduacion": "the graduate (wearing the cap and gown)",
         "cumpleanos": "the birthday person (the one being celebrated)",
         "otro": "what the shot is about (the athlete or person doing something, the animal, the vehicle, the product, the food)"}
PROMPT = ('This frame of a {evento} video will be cropped to a vertical 9:16 video. Is {quien} in the frame? If so, set '
          '"found" to true and locate them. If not, set "found" to false and locate the main subject instead (a '
          'person speaking, people dancing, the cake, a decoration). Output JSON: {{"found": true or false, "label": '
          '"...", "bbox_2d": [x1, y1, x2, y2]}} with coordinates from 0 to 1000.')
EVENTO = {"xv": "quinceañera party", "boda": "wedding", "bautizo": "baptism", "graduacion": "graduation",
          "cumpleanos": "birthday party", "otro": "sports, travel or commercial"}
FORMATO = {"type": "object", "properties": {
    "found": {"type": "boolean"}, "label": {"type": "string"},
    "bbox_2d": {"type": "array", "items": {"type": "integer"}, "minItems": 4, "maxItems": 4}},
    "required": ["found", "label", "bbox_2d"]}
# (23-dic, mejora 2644; VISTO en el armado real del XV 19-dic: el plano final, el del pastel, enseñaba a las invitadas y a
# ella no) DÓNDE ESTÁ SU CABEZA. MEDIDO a ojo en las 88 franjas de ese evento donde CLIP la ve: 13 la dejaban fuera o
# partida y 5 en la orilla. Tres causas: SFace tomaba por ella a la madrina, a un invitado o al papá (cara chica, poca
# luz) y entonces ya no se preguntaba a nadie; la caja de la IA grande, con el vuelo del vestido, ocupaba medio cuadro y
# «la cara más grande de arriba» era de otra; y sin la IA, el cuerpo elegido era a veces el de un invitado. Preguntando
# SOLO POR SU CABEZA, la IA grande acertó las 88, también de espaldas, de perfil y a oscuras: donde se le pregunta, manda
# ella. MEDIDO también: sin la etiqueta («label») no va más rápido y falla 6 de 88; con el cuadro a 640 px, 10 de 88.
# Las bodas siguen como estaban (una caja para los dos novios y vertical.pareja): falta medirlo con una.
CABEZA = {"xv": ("HER HEAD ONLY (hair and crown included, not the dress)", "If she is not"),
          "bautizo": ("THE BABY'S HEAD ONLY", "If the baby is not"),
          "graduacion": ("THE GRADUATE'S HEAD ONLY (cap included, not the gown)", "If the graduate is not"),
          "cumpleanos": ("THAT PERSON'S HEAD ONLY (hair included, not the body)", "If that person is not")}
PROMPT_CABEZA = ('This frame of a {evento} video will be cropped to a vertical 9:16 video centered on one person. Is '
                 '{quien} in the frame, even from behind, in profile or partly covered? If so, set "found" to true and '
                 'give the box of {cabeza}. {si_no} in the frame, set "found" to false and give the box of the main '
                 'subject instead. Output JSON: {{"found": true or false, "label": "...", "bbox_2d": [x1, y1, x2, y2]}} '
                 'with coordinates from 0 to 1000.')
# (24-dic, mejora 2914; «Las bodas siguen como estaban: falta medirlo con una») EN UNA BODA, LAS DOS CABEZAS: una sola pregunta
# por la de ella y la de él. La franja lleva a los dos si caben; si no, a ella entera y hacia él lo que quepa; si sale uno, a
# ése. Lo que se guarda es una caja como las demás ([1, x0, x1, y0, y1]: lo que la franja tiene que enseñar) y las dos cabezas
# aparte, para marcar sus caras (`pareja`, que abre el plano del final, las necesita a las dos). MEDIDO a ojo en 52 franjas de la
# boda 62: bien, de 38 a 50; mal, de 9 a 1 (sin la IA grande, 34 y 13). Las cajas, SIEMPRE con el alto primero (box_2d): leídas al
# revés la franja se iba a la pared
PROMPT_NOVIOS = (
    'This frame of a wedding video will be cropped to a vertical 9:16 video. Look for the BRIDE (white wedding dress, veil or '
    'bridal crown) and the GROOM (the man marrying her), even from behind, in profile or partly covered. In "bride" give the '
    'box_2d of HER HEAD ONLY (hair and the veil on her head included, not the dress), or [] if she is not in the frame. In '
    '"groom" give the box_2d of HIS HEAD ONLY, or [] if he is not in the frame; do not take a guest, a father or a priest for '
    'him. If neither of them is in the frame, give in "main" the box_2d of the main subject; otherwise []. Output JSON: '
    '{"bride": [y1, x1, y2, x2], "groom": [y1, x1, y2, x2], "main": [y1, x1, y2, x2]} with coordinates from 0 to 1000.')
_CAJA_O_NADA = {"type": "array", "items": {"type": "integer"}, "minItems": 0, "maxItems": 4}
FORMATO_NOVIOS = {"type": "object", "properties": {"bride": _CAJA_O_NADA, "groom": _CAJA_O_NADA, "main": _CAJA_O_NADA},
                  "required": ["bride", "groom", "main"]}
NOVIOS_AIRE = 0.35                # a cada lado de una cabeza, esta parte de su ancho (el pelo, el velo)
NOVIOS_LLENA = 0.92               # los dos «caben» si ocupan hasta esta parte de la franja
CABEZA_LADO = 960                 # px del lado largo del cuadro que se le manda
CABEZA_ANCHO_MAX = 0.45           # más ancha que esto no es una cabeza
CABEZA_CADA = (2.0, 4.0)          # hasta 2 s de plano, una pregunta (a la mitad); hasta 4 s, dos; más, tres
CABEZA_SALTO = 0.2                # dos respuestas del mismo plano más lejos que esto (parte del ancho): una se equivoca
CABEZA_CERCA_S = 3.0              # y con lo que se sabe de esa toma a esta distancia se compara la de un plano corto
CABEZA_IGUAL_S = 0.25             # lo ya preguntado de esa toma a esta distancia o menos vale para otro trozo que lo pise
CENTRADO_ELLA = 0.9               # lo que pesa que ella quede al centro: a un cuarto de la franja, como una cara grande

_candado = threading.Lock()
_encendiendo = threading.Lock()
_cache = {}
_protas = {}
_gasto = {"s": 0.0, "lentas": 0, "apagada": False, "preguntas": 0, "vuelo": 0, "desde": 0.0}
_alargado = {"s": 0.0, "dura": None}      # (2956) lo que la IA ya alargo este armado, y lo que suele durar uno


def _dura_un_armado():
    """(mejora 2956) Los segundos que suele durar un armado en ESTE equipo (la mediana de los ultimos medidos, motor.guardar_tiempos)."""
    if _alargado["dura"] is None:
        try:
            with open(os.path.join(rutas.ANALISIS, "tiempos.json"), encoding="utf-8") as f:
                ds = sorted(sum(float(x) for x in (j.get("real") or {}).values()) for j in json.load(f)[-9:])
            _alargado["dura"] = max(ARMADO_CORTO_S, ds[len(ds) // 2])
        except Exception:
            _alargado["dura"] = ARMADO_CORTO_S
    return _alargado["dura"]


def _de_mas():
    """(mejora 2956) Los segundos que la IA lleva en este video por encima de donde antes se paraba (dos respuestas lentas, o su
    presupuesto)."""
    return max(0.0, _gastado() - _gasto["paraba"]) if _gasto.get("paraba") is not None else 0.0


def puede_alargar(s):
    """(mejora 2956) ¿Cabe alargar este armado s segundos mas por esperar a la IA? Si cabe, los apunta. Entre todo —lo de aqui y lo que
    espera el juez—, como mucho IA_ALARGA de lo que suele durar un armado en este equipo."""
    if _alargado["s"] + _de_mas() + s > IA_ALARGA * _dura_un_armado():
        return False
    _alargado["s"] += s
    return True


def preparar(presupuesto=IA_PRESUPUESTO_S, log=None):
    """Antes de medir un armado: la IA de vista en la GPU y con varias preguntas a la vez si se puede
    (vision_ia.en_gpu enciende el servidor propio), y el presupuesto de tiempo de IA de nuevo."""
    # (26-nov) la IA ya NO se carga aqui: en un rearmado todas las franjas estan guardadas y cargar 9 GB en la tarjeta
    # (17 s) no servia de nada. Se comprueba (y se carga) en la PRIMERA pregunta de verdad: _ia_lista().
    _alargado["s"] += _de_mas()
    _gasto.update({"s": 0.0, "lentas": 0, "apagada": False, "preguntas": 0, "tope": float(presupuesto),
                   "por_ver": True, "paraba": None, "seguidas": 0, "espero": False, "log": log})


def _ia_lista():
    """La IA de vista en la GPU, comprobado una vez por armado y solo cuando hace falta preguntarle."""
    # (23-dic, 2644) con el candado: los demás hilos preguntaban mientras se encendía, esos 7-15 s contaban como IA lenta,
    # a la segunda se apagaba y el resto del vertical salía sin ella
    with _encendiendo:
        if not _gasto.pop("por_ver", False):
            return
        try:
            import vision_ia
            if not vision_ia.modelo():
                _gasto["apagada"] = True          # no hay IA grande a quien preguntar
            elif not vision_ia.en_gpu():
                _gasto["apagada"] = True          # en el procesador: 5-10 veces mas lenta; con las caras alcanza
                if _gasto.get("log"):
                    _gasto["log"]("  9:16: la IA de vista no cabe en la tarjeta (%s): se encuadra con las caras." %
                                   vision_ia.quien_ocupa())
        except Exception:
            pass


def _sin_la_grande():
    """(mejora 2886) ¿Este armado va sin la IA grande (no cabe en la tarjeta) o ya gastó su tiempo?"""
    _ia_lista()
    return _ya_no_mas()


def _ya_no_mas():
    """¿A la IA grande ya no se le pregunta mas en este video? Apagada, con su tiempo gastado o, con la mejora 2956, con sus preguntas
    hechas o el armado ya alargado lo que se puede."""
    pasada = _gastado() > _gasto.get("tope", IA_PRESUPUESTO_S)
    if not _activa(2956):
        return bool(_gasto["apagada"] or pasada)
    if pasada and _gasto.get("paraba") is None:
        _gasto["paraba"] = _gasto.get("tope", IA_PRESUPUESTO_S)
    return bool(_gasto["apagada"] or _gasto["preguntas"] >= IA_PREGUNTAS_MAX or (_gasto.get("paraba") is not None
                                                                              and not puede_alargar(0.0)))


def _gastado():
    """Los segundos de reloj que la IA lleva contestando en este armado (varias preguntas a la vez cuentan una vez)."""
    return _gasto["s"] + (time.time() - _gasto["desde"] if _gasto["vuelo"] else 0.0)


# (22-dic, mejora 2588; VISTO en el VERTICAL de 1 min entregado del XV 19-dic, plano por plano contra su toma: en 9 de 28 la
# franja enseñaba a la mamá, a unas invitadas o media festejada) CLIP ya sabe en qué segundos sale ella
# (ia_tomas.festejada), aunque esté de perfil o de espaldas y no se le reconozca la cara
ELLA_CLIP = 0.8                   # desde aqui, ella esta en ese cuadro...
ELLA_PARTE = 0.5                  # ...y en al menos esta parte del tramo, hay que saber DONDE
CUERPO_ANCHO = 0.2                # parte del ancho de la toma que se cuenta como su cuerpo (hombros y brazos)


_activa = rutas.mejora


def ella_ahi(item, ini, dur):
    """(mejora 2588) ¿Vio CLIP a la festejada en ese tramo de la toma? (False sin analizar y en el dron)"""
    it = item.get("ia_tomas") or {}
    f, paso = it.get("festejada") or [], float(it.get("paso") or 0.0)
    if not f or paso <= 0 or item.get("tipo") == "dron" or not _activa(2588):
        return False
    v = [float(x or 0.0) for i, x in enumerate(f) if ini - paso / 2.0 <= i * paso <= ini + dur + paso / 2.0]
    return bool(v) and sum(1 for x in v if x >= ELLA_CLIP) >= ELLA_PARTE * len(v)


def ella_clip(item, ini, dur):
    """(mejora 2806) Cuánto ve CLIP a la festejada (en una boda, a la novia) en ese tramo, de 0 a 1; None sin analizar."""
    it = item.get("ia_tomas") or {}
    f, paso = it.get("festejada") or [], float(it.get("paso") or 0.0)
    if not f or paso <= 0:
        return None
    v = [float(x or 0.0) for i, x in enumerate(f) if ini - paso / 2.0 <= i * paso <= ini + dur + paso / 2.0]
    return sum(v) / len(v) if v else None


def _sin_buscar(res):
    """(mejora 2588) ¿Una medida guardada donde nadie la encontró a ella ni se preguntó a la IA?"""
    return bool(res) and not res.get("ia") and not res.get("buscada") and \
        not any(c[5] for f in res.get("caras") or [] for c in f)


def puede_estar(item):
    """¿Puede salir la festejada en esta toma? (SFace la vio en el archivo o la IA del analisis la nombro)."""
    if item.get("prota") is not False:
        return True
    etiquetas = set((item.get("ia") or {}).get("etiquetas") or [])
    return not (item.get("ia") or {}).get("etiquetas") or bool(etiquetas & set(PUEDE_ESTAR))


# --------------------------------------------------------------------------------------------- lo guardado

def _leer():
    if not _cache:
        try:
            with open(CACHE, encoding="utf-8") as f:
                d = json.load(f)
            if d.get("v") == VERSION:
                _cache.update(d.get("datos") or {})
        except (OSError, ValueError):
            pass
        _cache.setdefault("_", 1)
    return _cache


SABIDA_LADO_S = 0.15              # (2805) un cuadro medido a menos de esto del tramo también vale...
SABIDA_PUNTA_S = 0.45             # ...el primero y el último, a menos de esto de las puntas...
SABIDA_HUECO_S = 1.0              # ...y sin huecos de más de esto en medio
_sabidas = {"de": None, "n": 0, "por": {}}


def _por_toma():
    """{nombre del archivo: [(desde, largo, tamaño, firma, tipo, ia, medida)]} de lo guardado."""
    d = _leer()
    if _sabidas["de"] is not d or _sabidas["n"] != len(d):
        por = {}
        for k, m in list(d.items()):
            p = k.rsplit("|", 7)
            if len(p) == 8 and isinstance(m, dict):
                por.setdefault(p[0], []).append((float(p[2]), float(p[3]), p[1], p[5], p[6], p[7] == "1", m))
        _sabidas.update({"de": d, "n": len(d), "por": por})
    return _sabidas["por"]


_PESOS = {}
PESO_VALE_S = 20.0


def peso(ruta):
    """El tamaño del archivo, preguntado al disco como mucho cada PESO_VALE_S. (24-dic, MEDIDO en la boda 62: 76.000 preguntas por
    plan vertical; con otros hilos trabajando, cada una cedía el turno y eran 75 de los 264 s del juez) OSError si no está."""
    ahora = time.monotonic()
    v = _PESOS.get(ruta)
    if v is None or ahora - v[1] > PESO_VALE_S:
        v = _PESOS[ruta] = (os.path.getsize(ruta), ahora)
    return v[0]


def _de_su_toma(item):
    """Lo guardado de ese archivo (_por_toma); si el video ya no está en su sitio, por su nombre."""
    with _candado:
        los = _por_toma().get(os.path.basename(item.get("ruta") or "")) or []
    if los:
        try:
            tam = str(peso(item["ruta"]))
            los = [x for x in los if x[2] == tam]
        except OSError:
            pass
    return los


def sabida(item, ini, dur, firma=None, tipo=None):
    """(23-dic, mejora 2805; VISTO en el vertical de 1 min de la boda del 14-nov: el plano de los novios bailando se midió y
    lo miró el juez con la franja en 0,49; al poner la línea el tramo empezaba 0,13 s antes, se midió otra vez —ya sin la IA
    grande, con DaVinci en la tarjeta— y quedó en 0,61: una señora de perfil; igual la 046, de los dos novios a la novia
    cortada) Lo medido para un tramo casi igual, o que lo contiene, o entre varios que se pisan, vale para este: la franja
    que se pone es la que vio el juez, y no se vuelve a leer el video. None si no se sabe. firma y tipo: solo lo medido con
    la IA y con esas huellas (vertical.medir)."""
    if dur <= 0 or not item.get("ruta") or not _activa(2805):
        return None
    los = [x for x in _de_su_toma(item) if x[0] < ini + dur and x[0] + x[1] > ini
           and (firma is None or (x[3] == firma and x[4] == tipo and x[5]))]
    if not los:
        return None
    igual = min(los, key=lambda x: (abs(x[0] - ini) + abs(x[1] - dur), not x[5]))
    if abs(igual[0] - ini) <= 0.02 and abs(igual[1] - dur) <= 0.02:
        return igual[6]
    # una sola medida que lo cubra (con la IA grande antes; la que más pise) y, si no, varias; lo que dijo de su cabeza la IA
    # grande no se mezcla con lo demás
    los.sort(key=lambda x: (not x[6].get("cabeza"), not x[5], -min(x[0] + x[1], ini + dur) + max(x[0], ini)))
    for de_cabeza, ms in [(bool(x[6].get("cabeza")), [x[6]]) for x in los] + [
            (h, [x[6] for x in los if bool(x[6].get("cabeza")) == h]) for h in (True, False)]:
        filas, cajas = {}, {}
        for m in ms:
            filas.update({round(t, 2): (t, f) for t, f in zip(m.get("t") or [], m.get("caras") or [])
                          if ini - SABIDA_LADO_S <= t <= ini + dur + SABIDA_LADO_S})
            cajas.update({round(t, 2): [t, c] for t, c in m.get("ia") or [] if ini - 1.0 <= t <= ini + dur + 1.0})
        ts = sorted(filas)
        if len(ts) < 2 or ts[0] > ini + SABIDA_PUNTA_S or ts[-1] < ini + dur - SABIDA_PUNTA_S \
                or max(b - a for a, b in zip(ts, ts[1:])) > SABIDA_HUECO_S:
            continue
        out = {"t": [filas[t][0] for t in ts], "caras": [filas[t][1] for t in ts], "ia": [cajas[t] for t in sorted(cajas)]}
        if de_cabeza:
            out["cabeza"] = 1
        if any(m.get("buscada") for m in ms):
            out["buscada"] = 1
        if any(m.get("novios") for m in ms):
            out["novios"] = 1
        return out
    return None


# (23-dic, mejora 2806; VISTO plano por plano en el vertical de 1 min de la boda del 14-nov, 29 planos: la franja enseñaba a
# otra pareja bailando a oscuras, a los papás, a los familiares con la novia asomando abajo; el juez de cuadros les ponía un
# 6 o un 8, «una pareja bailando», porque no sabe quiénes son los novios) MEDIDO a ojo en las 71 franjas ya medidas de esa
# boda: con estas tres reglas caen 21 —17 malas o cortadas abajo, dos del novio solo, una de ella de espaldas y el cantante—
# y pasan las otras 50, donde solo quedan 5 flojas (de espaldas o muy lejos, que ya mide el juez)
NADIE_CLIP = 0.4                 # CLIP no la ve en ese tramo...
NADIE_CARA = 0.9                  # ...y su cara (o la de él) no se reconoce entera en casi todos los cuadros
CARA_ABAJO = 0.82                 # la barbilla más abajo que esto del cuadro: asoma por abajo y arriba van los de atrás
SE_CONTRADICE_S = 1.5             # dos medidas de la misma toma a menos de esto...
SE_CONTRADICE = 0.2               # ...que ponen la franja más lejos que esto una de otra: una se equivoca


def quien_falta(item, ini, dur, medida, fr, c):
    """(mejora 2806) Por qué esa franja (centro c, ancho fr) no enseña a quien importa: "no salen", "abajo", "sin saber
    dónde"; "" si sale o si no se sabe."""
    filas = list((medida or {}).get("caras") or [])
    if not filas or c is None:
        return ""
    a, b = c - fr / 2.0, c + fr / 2.0
    dentro = [[f for f in fila if len(f) > 5 and f[5] and f[1] >= a - 0.05 * (f[2] - f[1]) and f[2] <= b + 0.05 * (f[2] - f[1])]
              for fila in filas]
    parte = sum(1 for d in dentro if d) / float(len(filas))
    if medida.get("cabeza"):                         # la IA grande dijo dónde está su cabeza
        h = _cabeza_en(medida, ini + dur / 2.0)
        if h is not None:
            return "" if a <= (h[0] + h[1]) / 2.0 <= b else "no salen"
    clip = ella_clip(item, ini, dur)
    if clip is not None and clip < NADIE_CLIP and parte < NADIE_CARA:
        return "no salen"
    if parte >= 0.5:
        bajas = sorted(min(f[3] + f[4] / 2.0 for f in d) for d in dentro if d)
        return "abajo" if bajas[len(bajas) // 2] > CARA_ABAJO else ""
    if clip is None:
        return ""
    if not any(x[1] and x[1][0] == 1 for x in medida.get("ia") or [] if len(x) > 1):
        # (VISTO: la 074, ella sale en la toma, nadie la encontró y la franja se fue a unas invitadas)
        return "sin saber dónde" if parte < 1 / 3.0 else ""
    if parte == 0:
        for x in _de_su_toma(item):                  # solo la IA la encontró: ¿dice lo mismo medio segundo antes?
            if x[6] is not medida and abs(x[0] + x[1] / 2.0 - ini - dur / 2.0) <= SE_CONTRADICE_S:
                cam = camino(x[6], fr, x[1], mover=False)
                if cam and abs(centro_medio(cam) - c) > SE_CONTRADICE:
                    return "sin saber dónde"
    return ""


def guardar():
    """Deja en el disco lo medido (lo llama quien midio, al terminar: una escritura por armado)."""
    with _candado:
        try:
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            tmp = CACHE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": VERSION, "datos": _leer()}, f, ensure_ascii=False, default=rutas.a_json)
            os.replace(tmp, CACHE)
        except (OSError, TypeError, ValueError):   # (23-nov) guardar lo medido NUNCA tumba el armado
            pass


# --------------------------------------------------------------------------------------------- quien es la festejada

def protas(items, tipo="xv"):
    """Las huellas medias (largo 1) de la festejada de ESTE evento (en una boda, los dos novios): las personas que salen
    en mas archivos, como escenas_ia.aplicar_personas. [] si no hay IA de caras o nadie sale lo bastante."""
    claves = []
    for it in items or []:
        try:
            if it.get("ruta"):
                claves.append("%s|%d" % (os.path.basename(it["ruta"]), os.path.getsize(it["ruta"])))
        except OSError:
            continue
    firma = (tipo, hashlib.sha1("\n".join(sorted(claves)).encode("utf-8")).hexdigest())
    if firma in _protas:
        return _protas[firma]
    res = []
    try:
        import caras
        if caras.disponible():
            guardado = caras.leer()
            por = {k: guardado[k] for k in claves if k in guardado}
            cs = caras.centros(por)
            orden = sorted(cs, key=lambda n: -cs[n][1])
            minimo = max(3, 0.08 * len(por))          # escenas_ia.PROTA_MINIMO
            res = [cs[n][0] for n in orden[:PROTAS_POR_TIPO.get(tipo, 1)] if cs[n][1] >= minimo]
    except Exception:
        res = []
    _protas[firma] = res
    return res


def _firma_protas(ps):
    if ps is None or not len(ps):
        return "-"
    return hashlib.sha1(b"".join(bytes(str([round(float(x), 2) for x in p[:16]]), "ascii") for p in ps)).hexdigest()[:8]


# --------------------------------------------------------------------------------------------- medir

def _fuente(item):
    """El proxy (960 x 540) si lo hay y la toma no lleva giro; si no, el original."""
    ruta = item["ruta"]
    try:
        if abs(int(float(item.get("rotacion") or 0))) % 360 == 0 and item.get("girar") in (None, 0):
            px = rutas.ruta_proxy(ruta)
            if os.path.isfile(px) and os.path.getsize(px) > 100000:
                return px
    except (OSError, ValueError, TypeError):
        pass
    return ruta


def _cuadros(ruta, ini, dur, n):
    """n cuadros RGB repartidos en [ini, ini + dur]: [(segundo, array alto x ancho x 3)]."""
    import numpy as np
    import estabilizar
    _fps, w, h = estabilizar._info(ruta)
    if not (w and h):
        return []
    alto = max(2, int(round(ANCHO_LEER * h / float(w) / 2.0)) * 2)
    tam = ANCHO_LEER * alto * 3
    datos = b""
    grande = w > 2 * ANCHO_LEER
    import rendimiento
    with rendimiento.decodificar(ruta) as tarjeta:   # (7-dic) la FX30 (4:2:2) con NVDEC: con «auto», el procesador
        for gpu in ((tarjeta,) if grande and estabilizar._GPU["sirve"] else ()) + ([],):
            try:
                r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error"] + gpu + [
                    "-ss", "%.3f" % max(0.0, ini), "-t", "%.3f" % max(0.1, dur), "-i", ruta, "-an",
                    "-vf", "fps=%.5f,scale=%d:%d" % (n / max(0.1, dur), ANCHO_LEER, alto),
                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                    capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA)
                datos = r.stdout
            except Exception:
                datos = b""
            if datos and len(datos) % tam == 0:
                break
            datos = b""
    k = len(datos) // tam if datos else 0
    if not k:
        return []
    arr = np.frombuffer(datos, np.uint8).reshape(k, alto, ANCHO_LEER, 3)
    # el filtro fps da el cuadro mas cercano a ini + i x dur / n (copias: PIL no quiere memoria de solo lectura)
    return [(ini + i * dur / float(n), arr[i].copy()) for i in range(min(k, n))]


def _por_cabeza(tipo):
    """¿A la IA grande se le pregunta por la cabeza de quien se celebra? (2644; en una boda, por las dos: 2914)"""
    return _activa(2914) and _activa(2644) if tipo == "boda" else tipo in CABEZA and _activa(2644)


def _caja_novios(ella, el, fr=None):
    """[x0, x1, y0, y1]: lo que la franja (parte `fr` del ancho; None: la de una toma 16:9) tiene que enseñar de los novios
    ([x0, x1, y0, y1] de cada cabeza, o None)."""
    cs = [c for c in (ella, el) if c]
    if not cs:
        return None
    aire = [(c[0] - NOVIOS_AIRE * (c[1] - c[0]), c[1] + NOVIOS_AIRE * (c[1] - c[0])) for c in cs]
    tope = NOVIOS_LLENA * (fr or franja(16.0, 9.0))
    a, b = min(x[0] for x in aire), max(x[1] for x in aire)
    if b - a > tope:                               # no caben: ella (o el que esté) entera y hacia el otro lo que quepa
        a, b = aire[0]
        if len(cs) > 1 and b - a < tope:
            a, b = (a, a + tope) if cs[1][0] + cs[1][1] > cs[0][0] + cs[0][1] else (b - tope, b)
    return [round(max(0.0, a), 4), round(min(1.0, b), 4), min(c[2] for c in cs), max(c[3] for c in cs)]


def _ia_novios(img):
    """(caja de _ia, cabeza de ella, cabeza de él) en un cuadro de una boda; None si no hay IA."""
    d = _preguntar(img, PROMPT_NOVIOS, FORMATO_NOVIOS, CABEZA_LADO, 120)
    if d is None:
        return None

    def caja(x, tope):
        try:                                       # el alto primero: con varias cajas, Gemma las da así aunque se pidan al revés
            y0, x0, y1, x1 = [max(0.0, min(1.0, float(v) / 1000.0)) for v in x]
        except (TypeError, ValueError):
            return None
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        return [round(x0, 4), round(x1, 4), round(y0, 4), round(y1, 4)] if 0.005 < x1 - x0 <= tope else None
    ella, el = caja(d.get("bride"), CABEZA_ANCHO_MAX), caja(d.get("groom"), CABEZA_ANCHO_MAX)
    suya = _caja_novios(ella, el)
    if suya:
        return [1] + suya, ella, el
    otro = caja(d.get("main"), 0.9)
    return ([0] + otro if otro else [0]), None, None


def _marcar_novios(res, dos):
    """(mejora 2914) Las caras de los novios son las que caen en las cabezas que dijo la IA grande, y ninguna otra."""
    if not dos:
        return
    for t, fila in zip(res["t"], res["caras"]):
        tc, ella, el = min(dos, key=lambda x: abs(x[0] - t))
        lejos = 0.1 * abs(t - tc)
        for f in fila:
            f[5] = 0
        for c in (ella, el):
            if not c:
                continue
            cerca = [f for f in fila if abs(f[0] - (c[0] + c[1]) / 2.0) <= (c[1] - c[0]) / 2.0 + 0.02 + lejos
                     and abs(f[3] - (c[2] + c[3]) / 2.0) <= (c[3] - c[2]) / 2.0 + 0.04 + lejos
                     and 0.35 <= f[4] / max(1e-4, c[3] - c[2]) <= 1.7]
            if cerca:
                min(cerca, key=lambda f: abs(f[0] - (c[0] + c[1]) / 2.0) + abs(f[3] - (c[2] + c[3]) / 2.0))[5] = 1


def _espera_la_pausa():
    """(25-dic, mejora 2957) La IA falló varias veces y está en pausa (vision_ia.CORTE_S): lo que se le pregunte ahora se pierde, y
    cuánto depende de lo rápido que sea el equipo. Se espera a que acabe, una vez por video y si cabe en IA_ALARGA. True si se esperó."""
    import vision_ia
    if vision_ia.en_pausa() <= 0:
        return False
    with _encendiendo:                             # espera uno; los demás hilos, detrás de él
        p = vision_ia.en_pausa()
        if p <= 0:
            return True
        if _gasto.get("espero") or not puede_alargar(p):
            return False
        _gasto["espero"] = True
        fin = time.time() + p + 0.5
        while time.time() < fin and not rutas.PARAR.is_set():
            time.sleep(0.25)
    return not rutas.PARAR.is_set()


def _preguntar(img, texto, formato, lado, escribe):
    """La respuesta (dict) de la IA de vista a esa pregunta sobre el cuadro, o None si no hay IA, no contestó o ya no se le
    pregunta más en este video. Lo que cae en una pausa de la IA se pregunta otra vez cuando acaba (2957)."""
    import vision_ia
    d = _una_pregunta(img, texto, formato, lado, escribe)
    for _vez in range(vision_ia.CORTE_FALLOS):
        if d is not _CAYO or not _activa(2957) or (vision_ia.en_pausa() > 0 and not _espera_la_pausa()):
            break
        d = _una_pregunta(img, texto, formato, lado, escribe)
    return None if d is _CAYO else d


_CAYO = {}                                     # (2957) lo que devuelve una pregunta que la IA no llegó a contestar


def _una_pregunta(img, texto, formato, lado, escribe):
    """Una vez: la respuesta, _CAYO si la IA falló o está en pausa, None en lo demás. Lleva la cuenta de lo gastado."""
    _ia_lista()
    if _ya_no_mas():
        return None
    with _candado:
        _gasto["vuelo"] += 1
        a_la_vez = _gasto["vuelo"]
        if a_la_vez == 1:
            _gasto["desde"] = time.time()
    t0 = time.time()
    try:
        import base64
        import vision_ia
        from PIL import Image
        modelo = vision_ia.modelo()
        if not modelo:
            return None
        im = Image.fromarray(img)
        im.thumbnail((lado, lado))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        d = json.loads(vision_ia._pedir("/api/chat", {
            "model": modelo, "stream": False, "format": formato, "keep_alive": "10m",
            "options": {"temperature": 0, "num_predict": escribe, "num_ctx": 4096},
            "messages": [{"role": "user", "content": texto, "images": [base64.b64encode(buf.getvalue()).decode("ascii")]}]},
            timeout=120.0)["message"]["content"])
        return d if isinstance(d, dict) else None
    except (OSError, TimeoutError):
        return _CAYO
    except Exception:
        return None
    finally:
        dt = time.time() - t0
        with _candado:
            # (23-dic, 2644) con varias a la vez cada una espera a las otras: seis de 0,7 s tardan 4 y no es que vaya lenta
            a_la_vez = max(a_la_vez, _gasto["vuelo"])
            _gasto["vuelo"] -= 1
            if not _gasto["vuelo"]:
                _gasto["s"] += time.time() - _gasto["desde"]
            _gasto["preguntas"] += 1
            _gasto["seguidas"] = _gasto.get("seguidas", 0) + 1 if dt > IA_ATASCADA[1] * a_la_vez else 0
            if dt > IA_LENTA_S * a_la_vez and _gasto["preguntas"] > 1:     # (la 1.a carga el modelo: 7 s)
                _gasto["lentas"] += 1
                if _gasto["lentas"] >= 2 and not _activa(2956):
                    _gasto["apagada"] = True
                elif _gasto["lentas"] >= 2 and _gasto.get("paraba") is None:     # (2956) antes se apagaba aqui; desde aqui, el 15 %
                    _gasto["paraba"] = _gasto["s"]
            if _gasto["seguidas"] >= IA_ATASCADA[0] and _activa(2956):
                _gasto["apagada"] = True         # una lenta suelta no dice nada; tantas seguidas, si: esta en el procesador


def _ia(img, tipo, cabeza=False):
    """Donde esta la festejada (o lo principal, si ella no sale) segun la IA de vista: [encontrada 0/1, x0, x1, y0, y1]
    (de 0 a 1), [0] si no hay nada que ubicar, o None si no hay IA (no se guarda: se mira la proxima vez).
    cabeza=True (mejora 2644): la caja es la de su CABEZA y no la de su cuerpo con el vestido."""
    como, si_no = CABEZA.get(tipo) or ("", "")
    d = _preguntar(img, (PROMPT_CABEZA if cabeza else PROMPT).format(
        evento=EVENTO.get(tipo, "celebration"), quien=QUIEN.get(tipo, "the person being celebrated"), cabeza=como,
        si_no=si_no), FORMATO, CABEZA_LADO if cabeza else 640, 90)
    if d is None:
        return None
    caja = [float(x) / 1000.0 for x in (d.get("bbox_2d") or [])][:4]
    if len(caja) != 4:
        return [0]
    x0, y0, x1, y1 = caja
    x0, x1 = sorted((max(0.0, min(1.0, x0)), max(0.0, min(1.0, x1))))
    y0, y1 = sorted((max(0.0, min(1.0, y0)), max(0.0, min(1.0, y1))))
    if x1 - x0 < 0.01 or x1 - x0 >= 0.9:           # nada, o todo el cuadro: no hay que correr la franja
        return [0]
    if cabeza and d.get("found") and x1 - x0 > CABEZA_ANCHO_MAX:
        return [0]                                 # la caja del cuerpo entero no dice dónde está su cabeza
    return [int(bool(d.get("found"))), round(x0, 4), round(x1, 4), round(y0, 4), round(y1, 4)]


def _cabezas(item, cuadros, dur, tipo):
    """(mejora 2644) [[segundo, caja de _ia()], …]: dónde ve la IA grande la cabeza de la festejada en el tramo (o lo
    principal, si no sale). Una pregunta a la mitad; en los planos largos, dos o tres repartidas (se mueve). Lo ya
    preguntado de esa toma casi en el mismo segundo no se repite. None si no hay IA."""
    n = len(cuadros)
    k = "cab|%s|%d|%s" % (os.path.basename(item["ruta"]), os.path.getsize(item["ruta"]), tipo)
    with _candado:
        sabidas = list(_leer().get(k) or [])
    dos = tipo == "boda"                           # (2914) [segundo, caja, cabeza de ella, cabeza de él]

    def pregunta(i):
        t, img = cuadros[min(n - 1, i)]
        ya = min((x for x in sabidas if abs(x[0] - t) <= CABEZA_IGUAL_S), key=lambda x: abs(x[0] - t), default=None)
        r = list(ya[1:]) if ya else _ia_novios(img) if dos else _ia(img, tipo, cabeza=True)
        if r is None:                              # sin IA (o sin tiempo): lo que se sepa de los otros cuadros
            return []
        r = list(r) if dos or ya else [r]
        if not ya:
            with _candado:
                _leer().setdefault(k, []).append([round(float(t), 3)] + r)
        return [[round(float(t), 3)] + r]

    def medio(x):
        return (x[1][1] + x[1][2]) / 2.0
    cuantas = 1 + sum(1 for s in CABEZA_CADA if dur >= s)
    out = [x for j in range(cuantas) for x in pregunta(int((j + 0.5) * n / cuantas))]
    suyas = sorted((x for x in out if len(x[1]) == 5 and x[1][0] == 1), key=medio)
    if len(suyas) > 1 and medio(suyas[-1]) - medio(suyas[0]) > CABEZA_SALTO:
        # (VISTO en la bendición: en un cuadro señaló la esquina de abajo y en el otro a ella) decide el cuadro de en
        # medio —si ella cruzó de verdad, cae entre las dos y se quedan todas—
        juez = pregunta(n // 2) if cuantas == 2 else [suyas[len(suyas) // 2]]
        if juez and len(juez[0][1]) == 5 and juez[0][1][0] == 1:
            suyas = [x for x in suyas if abs(medio(x) - medio(juez[0])) <= CABEZA_SALTO and x[0] != juez[0][0]] + juez
            out = sorted(suyas, key=lambda x: x[0])
    elif len(suyas) == 1 and cuantas == 1:
        # (VISTO en el pastel: una de cada cien señala a otra) una sola respuesta que no casa con lo que se sabe de esa
        # toma ahí al lado se pregunta otra vez, en el primer cuadro; si tampoco coinciden, la que case con lo sabido
        cerca = [medio(x) for x in sabidas if len(x[1]) == 5 and x[1][0] == 1
                 and CABEZA_IGUAL_S < abs(x[0] - suyas[0][0]) <= CABEZA_CERCA_S]

        def rara(x):
            return min(abs(c - medio(x)) for c in cerca)
        if cerca and rara(suyas[0]) > CABEZA_SALTO:
            otra = [x for x in pregunta(0) if len(x[1]) == 5 and x[1][0] == 1 and x[0] != suyas[0][0]]
            if otra and abs(medio(otra[0]) - medio(suyas[0])) <= CABEZA_SALTO:
                out = sorted(suyas + otra, key=lambda x: x[0])
            elif otra:
                out = [min(suyas + otra, key=rara)]
    return out or None


def _cabeza_en(medida, t):
    """(mejora 2644) (x0, x1, y0, y1) de su cabeza en el segundo t: entre dos preguntas, la mitad del camino; None si la
    IA no la vio en el tramo o no se le preguntó por ella."""
    if not (medida or {}).get("cabeza"):
        return None
    cs = sorted([tc, c[1:5]] for tc, c in medida.get("ia") or [] if c and len(c) == 5 and c[0] == 1)
    if not cs:
        return None
    if t <= cs[0][0] or len(cs) == 1:
        return tuple(cs[0][1])
    for (t0, a), (t1, b) in zip(cs, cs[1:]):
        if t <= t1:
            f = (t - t0) / max(1e-6, t1 - t0)
            return tuple(x + (y - x) * f for x, y in zip(a, b))
    return tuple(cs[-1][1])


def _marcar_por_cabeza(res):
    """(mejora 2644) Con su cabeza dicha por la IA grande, «ella» es la cara que cae ahí y ninguna otra: las que SFace
    había tomado por ella se desmarcan (era la madrina, o el papá)."""
    if _cabeza_en(res, res["t"][0]) is None:
        return
    dichas = [tc for tc, c in res["ia"] if len(c) == 5 and c[0] == 1]
    for t, fila in zip(res["t"], res["caras"]):
        x0, x1, y0, y1 = _cabeza_en(res, t)
        lejos = 0.1 * min(abs(t - tc) for tc in dichas)          # lo que pudo moverse desde que se la vio
        suya = None
        for f in fila:
            f[5] = 0
            dx, dy = abs(f[0] - (x0 + x1) / 2.0), abs(f[3] - (y0 + y1) / 2.0)
            if dx <= (x1 - x0) / 2.0 + 0.02 + lejos and dy <= (y1 - y0) / 2.0 + 0.04 + lejos and \
                    0.35 <= f[4] / max(1e-4, y1 - y0) <= 1.7 and (suya is None or dx + dy < suya[0]):
                suya = (dx + dy, f)
        if suya:
            suya[1][5] = 1


# (1-dic, la persona: «aplica todo» de las IAs locales) Sin la IA grande (lo normal con DaVinci abierto) la franja 9:16
# solo veia CARAS: la festejada de espaldas, lejos o con la cara tapada se perdia. Con las IAs de esta PC (ia_local, solo
# aqui): YOLO11 encuentra los CUERPOS, CLIP elige cual es ella (QUIEN_CLIP) y SAM 2.1 la sigue cuadro a cuadro; cada
# cuadro queda como una caja de la IA ([1, x0, x1, y0, y1]) y lo demas sigue igual (_caja_en, camino).
QUIEN_CLIP = {"xv": "a photo of a girl wearing a big ball gown", "boda": "a photo of a bride in a white wedding dress",
              "bautizo": "a photo of a baby in white clothes", "graduacion": "a photo of a graduate in a cap and gown",
              "cumpleanos": "a photo of the person being celebrated", "otro": "a photo of the main subject"}
QUIEN_OTRO = "a photo of a guest at a party"
QUIEN_ORILLA = 0.9               # (mejora 2588) lo mismo para quien sale cortada por la orilla del cuadro
QUIEN_MIN = 0.6                  # CLIP: la persona elegida tiene que parecerse a QUIEN_CLIP al menos esto (contra un invitado)


def _quien(gente, pr):
    """Cuál de las personas ([x0, y0, x1, y1, …], de 0 a 1) es ella, con lo que CLIP dice de cada una; None si ninguna.
    (22-dic, mejora 2588; MEDIDO a ojo en 28 planos del VERTICAL de 1 min del XV 19-dic: una invitada de vestido, pequeña y
    al fondo, ganaba por menos de una milésima —0,998 las dos— y se llevaba la franja a la orilla, con ella bailando en medio)
    De las que se parecen a ella, la que se ve más grande; y quien sale cortada por la orilla solo vale si no hay duda."""
    if not len(gente):
        return None
    if not _activa(2588):
        k = max(range(len(gente)), key=lambda j: float(pr[j]))
        return k if float(pr[k]) >= QUIEN_MIN else None

    def vale(j):
        g, p = gente[j], float(pr[j])
        if p < QUIEN_MIN or (p < QUIEN_ORILLA and (g[0] <= 0.005 or g[2] >= 0.995)):
            return 0.0
        return p * ((g[2] - g[0]) * (g[3] - g[1])) ** 0.5
    k = max(range(len(gente)), key=vale)
    return k if vale(k) > 0 else None


def _ia_local(cuadros, i, tipo, res):
    """[[segundo, [1, x0, x1, y0, y1]] por cuadro] de la festejada seguida con SAM 2.1, o None si no hay IAs locales o
    no se pudo mirar; [] si miraron y no está. La elegida: la persona que tiene la cara reconocida por SFace en ese cuadro; si no, la que CLIP
    vea mas como ella (QUIEN_CLIP contra QUIEN_OTRO)."""
    try:
        import ia_local
        if not ia_local.disponible():
            return None
        ia_local.usar()
        try:
            gente = (ia_local.personas([cuadros[i][1]]) or [None])[0]
            if not gente:
                return None if gente is None else []
            gente = [g for g in gente if (g[2] - g[0]) * (g[3] - g[1]) >= 0.01]
            prota = [c for c in (res.get("caras") or [[]] * (i + 1))[i] if c[5]]
            elegida = None
            if prota:                                  # la cara de ella cae dentro de su cuerpo
                cx, cy = prota[0][0], prota[0][3]
                dentro = [g for g in gente if g[0] <= cx <= g[2] and g[1] <= cy <= g[3]]
                elegida = min(dentro, key=lambda g: (g[2] - g[0]) * (g[3] - g[1])) if dentro else None
            if elegida is None and gente:
                import ia_tomas
                if not ia_tomas._arrancar(None):
                    return None
                h, w = cuadros[i][1].shape[:2]
                recortes = [cuadros[i][1][int(g[1] * h):max(int(g[1] * h) + 2, int(g[3] * h)),
                                          int(g[0] * w):max(int(g[0] * w) + 2, int(g[2] * w))] for g in gente]
                hs, _n = ia_tomas._clip(recortes)
                r = ia_tomas._pedir({"textos": [QUIEN_CLIP.get(tipo, QUIEN_CLIP["xv"]), QUIEN_OTRO]})
                if hs is None or not r:
                    return None
                tx = ia_tomas._vectores(r["emb"])
                pr = ia_tomas._suave(hs @ tx.T)[:, 0]
                k = _quien(gente, pr)
                if k is None:
                    return []
                elegida = gente[k]
            if elegida is None:
                return []
            cajas = _su_cuerpo(ia_local.seguir([img for _, img in cuadros], elegida[:4], i), elegida, i)
        finally:
            ia_local.soltar()
        if not cajas:
            return None
        return [[round(float(t), 3), [1, c[0], c[2], c[1], c[3]]] for (t, _), c in zip(cuadros, cajas) if c]
    except Exception:
        return None


def _su_cuerpo(cajas, elegida, i):
    """(mejora 2588; VISTO en el XV 19-dic: con la cola del vestido la caja de SAM ocupa medio cuadro y la franja se
    quedaba en la tela, con ella cortada en el borde) La caja de cada cuadro, estrecha y centrada en su CUERPO: la persona
    que dio YOLO en el cuadro i (su cabeza, si la dice), que se mueve con la de SAM."""
    if not cajas or not cajas[i] or not _activa(2588):
        return cajas
    x0, _y0, x1, _y1 = cajas[i]
    ancho = max(1e-3, x1 - x0)
    cabeza = elegida[6] if len(elegida) > 6 and elegida[6] is not None else (elegida[0] + elegida[2]) / 2.0
    rel = max(0.0, min(1.0, (float(cabeza) - x0) / ancho))
    parte = min(1.0, (elegida[2] - elegida[0]) / ancho)
    if len(elegida) > 6 and elegida[6] is not None:
        parte = min(parte, CUERPO_ANCHO / ancho)     # los hombros, no el vuelo de la falda
    out = []
    for c in cajas:
        if c:
            w = c[2] - c[0]
            m, medio = c[0] + rel * w, parte * w / 2.0
            c = [round(max(0.0, m - medio), 4), c[1], round(min(1.0, m + medio), 4), c[3]]
        out.append(c)
    return out


CARA_FUERA = 0.06                 # (mejora 2588) su cara no puede salir más de esto (parte del ancho) de su cuerpo


def _en_su_cuerpo(res, t, cara):
    """(mejora 2588; VISTO en el atrio del XV 19-dic: ella de espaldas y la cuenta de «su» cara saltaba a la de una
    invitada de atrás, que se llevaba la franja) ¿Cae esa cara en el cuerpo que se siguió en ese mismo cuadro? True si
    en ese cuadro no hay cuerpo con qué comparar."""
    c = next((c for tc, c in res.get("ia") or [] if c and len(c) == 5 and c[0] == 1 and abs(tc - t) <= 0.05), None)
    return c is None or not _activa(2588) or c[1] - CARA_FUERA <= cara[0] <= c[2] + CARA_FUERA


def _seguir_prota(res):
    """Marca como de la festejada su cara en cada cuadro: en el cuadro que miro la IA, la cara que cae en la mitad de
    arriba de su caja (no la de quien esta delante del vestido); de ahi, cuadro a cuadro hacia los dos lados, la cara
    mas cercana a donde estaba y de tamaño parecido (asi una sola pregunta sirve para todo el plano)."""
    cajas = [(t, c) for t, c in res.get("ia") or [] if c and c[0] == 1 and len(c) == 5]
    if not cajas:
        return
    ts, filas = res["t"], res["caras"]
    for tc, c in cajas:
        i = min(range(len(ts)), key=lambda k: abs(ts[k] - tc))
        x0, x1, y0, y1 = c[1], c[2], c[3], c[4]
        dentro = [f for f in filas[i] if x0 - 0.03 <= f[0] <= x1 + 0.03 and y0 - 0.05 <= f[3] <= y0 + (y1 - y0) * 0.55]
        if not dentro:
            continue
        ancla = max(dentro, key=lambda f: f[4])
        ancla[5] = 1
        for paso in (1, -1):                         # hacia adelante y hacia atras
            prev, t_prev, k = ancla, ts[i], i + paso
            while 0 <= k < len(ts):
                dt = abs(ts[k] - t_prev)
                if dt > 1.6:                         # perdida mas de 1,6 s (se giro, alguien delante): hasta ahi
                    break
                cerca = [f for f in filas[k] if abs(f[0] - prev[0]) <= 0.06 + 0.15 * dt
                         and 0.6 <= f[4] / max(1e-4, prev[4]) <= 1.6 and _en_su_cuerpo(res, ts[k], f)]
                if cerca:
                    f = min(cerca, key=lambda g: abs(g[0] - prev[0]))
                    f[5] = 1
                    prev, t_prev = f, ts[k]
                k += paso


def medir(item, ini, dur, ps=(), tipo="xv", ia=True):
    """Lo que hay en el tramo [ini, ini + dur] de la toma: {"t": [segundos], "caras": [[[cx, x0, x1, cy, alto, prota],
    ...] por cuadro] (de 0 a 1 de la imagen; prota 1 si es la festejada), "ia": [[segundo, caja de _ia()], ...]}, o
    None si no se pudo leer."""
    if not item.get("ruta"):
        return None
    n = max(CUADROS_MIN, min(CUADROS_MAX, int(round(dur / CADA_S)) + 1))
    try:
        k = "%s|%d|%.2f|%.2f|%d|%s|%s|%d" % (os.path.basename(item["ruta"]), os.path.getsize(item["ruta"]), ini, dur,
                                             n, _firma_protas(ps), tipo, int(bool(ia)))
    except OSError:
        return None
    # (24-dic, mejora 2886; MEDIDO en la boda 62: 480 de los 633 s del juez y casi un minuto de cada plan vertical) si la IA grande
    # no está y las de esta PC ya buscaron en este tramo sin dar con ella, no se vuelve a leer la toma para acabar igual
    if ia and _activa(2886):
        with _candado:
            sin_ella, igual = _leer().get("loc|" + k), _leer().get(k)
        if sin_ella is not None and _sin_la_grande():
            return igual or sabida(item, ini, dur, str(_firma_protas(ps)), tipo) or sin_ella
    ahi = bool(ia) and ella_ahi(item, ini, dur)      # (mejora 2588)
    por_cabeza = bool(ia) and _por_cabeza(tipo)
    with _candado:
        vieja = _leer().get(k)
    if vieja is None and ia:                         # (mejora 2805) lo medido para un tramo casi igual
        vieja = sabida(item, ini, dur, str(_firma_protas(ps)), tipo)
    if vieja is not None and not (ahi and (_sin_buscar(vieja) or (por_cabeza and not vieja.get("cabeza")))):
        return vieja
    if vieja is not None and not _sin_buscar(vieja) and _sin_la_grande():
        return vieja
    try:
        import numpy as np
        import caras
        cuadros = _cuadros(_fuente(item), ini, dur, n)
        if not cuadros:
            return vieja                              # (23-dic) no se pudo leer otra vez: vale lo ya medido (None: al centro)
        con_caras = caras.disponible()
        res = {"t": [], "caras": [], "ia": []}
        for t, img in cuadros:
            h, w = img.shape[:2]
            fila = []
            vistas = caras.detectar(img, CARA_MIN) if con_caras else []
            for x, y, cw, ch, pts, _p in vistas:
                prota = 0
                if ps is not None and len(ps) and ch >= HUELLA_MIN * h:
                    try:
                        v = caras.huella(img, pts)
                        prota = int(max(float(np.dot(v, p)) for p in ps) >= PARECIDO_PROTA)
                    except Exception:
                        prota = 0
                # (23-nov, VISTO en el registro: «Object of type float32 is not JSON serializable» tumbo el 9:16 y las 4
                # plantillas) caras.detectar da numeros de numpy y round() los deja de numpy: float() antes de guardar
                x, y, cw, ch = float(x), float(y), float(cw), float(ch)
                fila.append([round((x + cw / 2.0) / w, 4), round(max(0.0, x) / w, 4), round(min(w, x + cw) / w, 4),
                             round((y + ch / 2.0) / h, 4), round(ch / float(h), 4), prota])
            # (31-dic, mejora 3305) de perfil o con velo no se la veía: mirando de cerca sale. Solo entra ELLA, y con más parecido que de
            # costumbre (MEDIDO en 183 tomas de las bodas 62 y 72, mirando cada cara: con 0,03 más, 26 cuadros nuevos y dos de una dama por la
            # novia; con 0,10, esas dos fuera). Los demás no mueven la franja
            if con_caras and ps is not None and len(ps) and not any(c[5] for c in fila):
                for x, y, cw, ch, pts, _p in caras.mas_de_cerca(img, vistas, max(CARA_MIN, HUELLA_MIN)):
                    try:
                        v = caras.huella(img, pts)
                        ella = max(float(np.dot(v, p)) for p in ps) >= PARECIDO_PROTA + PARECIDO_DE_CERCA
                    except Exception:
                        ella = False
                    if ella:
                        x, y, cw, ch = float(x), float(y), float(cw), float(ch)
                        fila.append([round((x + cw / 2.0) / w, 4), round(max(0.0, x) / w, 4), round(min(w, x + cw) / w, 4),
                                     round((y + ch / 2.0) / h, 4), round(ch / float(h), 4), 1])
            res["t"].append(round(float(t), 3))
            res["caras"].append(fila)
        reconocida = sum(1 for f in res["caras"] if any(c[5] for c in f))
        todas = [c for f in res["caras"] for c in f]
        # (mejora 2588; VISTO en el vals: las únicas caras eran las de dos invitadas del fondo, «cabían» en la franja, no se
        # preguntaba a nadie y se la llevaban ellas) que quepan las que hay no basta si ella está ahí y no es ninguna
        caben = not ahi and bool(todas) and \
            max(c[2] for c in todas) - min(c[1] for c in todas) <= ventana_tipica(item)
        sin_ia = False
        # la IA solo si hace falta: ni SFace supo quien es ella ni las caras caben todas en la franja (hay que
        # elegir), o no hay caras (puede que ella este de espaldas, lejos); y solo si ella puede estar en esa toma
        duda = ia and reconocida < SFACE_BASTA * len(cuadros) and not caben and puede_estar(item)
        cabezas = _cabezas(item, cuadros, dur, tipo) if por_cabeza and (ahi or duda) else None
        if cabezas:                                   # (mejora 2644) lo que dice la IA grande de su cabeza manda
            res["ia"], res["cabeza"], res["buscada"] = [x[:2] for x in cabezas], 1, 1
            if tipo == "boda":
                res["novios"] = 1                 # (2914) la caja es lo que hay que enseñar de los dos, no una cara
                _marcar_novios(res, [[x[0], x[2], x[3]] for x in cabezas if len(x) > 3 and (x[2] or x[3])])
            else:
                _marcar_por_cabeza(res)
        # (23-dic; COMPROBADO: en una boda ya medida nunca se llegaba a preguntar por los novios, y se volvía a leer la toma
        # en cada armado) en una boda, donde nadie los encontró, se sigue y se pregunta
        elif vieja is not None and (por_cabeza or not _sin_buscar(vieja)):    # sin la IA grande no se cambia por algo peor
            return vieja
        elif duda:
            i = len(cuadros) // 2                     # una pregunta, a la mitad; _seguir_prota hace el resto
            caja = _ia(cuadros[i][1], tipo)
            if caja is None:
                # (1-dic) sin la IA grande: las IAs de esta PC (ia_local) la buscan y la siguen todo el tramo
                seguidas = _ia_local(cuadros, i, tipo, res)
                if seguidas:
                    res["ia"].extend(seguidas)
                    _seguir_prota(res)
                else:
                    sin_ia = True                     # sin IA (o sin tiempo): lo de las caras y no se guarda
                    if seguidas is not None and _activa(2886):      # …salvo que aquí ya se buscó y no está
                        with _candado:
                            _leer()["loc|" + k] = res
            else:
                res["ia"].append([round(cuadros[i][0], 3), caja])
                _seguir_prota(res)
            if ahi and not sin_ia:
                res["buscada"] = 1                    # (mejora 2588) ya se preguntó: esta medida vale para siempre
    except Exception:
        return vieja
    if sin_ia and vieja is not None:
        return vieja
    if not sin_ia:
        with _candado:
            _leer()[k] = res
            _sabidas["n"] = -1
    return res


# --------------------------------------------------------------------------------------------- donde va la franja

def franja(w, h, ancho=1080, alto=1920, zoom=1.0):
    """Que parte del ancho de una toma w x h se ve en una linea ancho x alto que llena (y acercada `zoom`)."""
    if not (w and h) or w / float(h) <= ancho / float(alto):
        return 1.0
    return (ancho / float(alto)) / (w / float(h)) / max(1.0, zoom)


def ventana_tipica(item):
    """La franja de esa toma en un 9:16, con un poco de margen (para decidir si hace falta preguntar a la IA)."""
    try:
        w, h = float(item.get("ancho") or 16), float(item.get("alto") or 9)
    except (TypeError, ValueError):
        w, h = 16.0, 9.0
    return franja(max(w, h), min(w, h)) * 0.9


def _rejilla(fr):
    import numpy as np
    lo, hi = fr / 2.0, 1.0 - fr / 2.0
    if hi - lo < PASO:
        return np.array([0.5])
    return np.linspace(lo, hi, int(math.ceil((hi - lo) / PASO)) + 1)


def _caja_en(medida, t):
    """La caja de la IA mas cercana en el tiempo (a menos de 1,5 s) o None."""
    cajas = [(tc, c) for tc, c in (medida or {}).get("ia") or [] if c and len(c) == 5]
    if not cajas:
        return None
    tc, c = min(cajas, key=lambda x: abs(x[0] - t))
    return c if abs(tc - t) <= 1.5 else None


def _puntaje(caras_c, cs, fr, caja=None, foco=None):
    """Lo bien que se ve este cuadro con la franja en cada posicion cs: cada cara entera suma su peso (alto; x3 la
    festejada), una a medias resta; la caja de la IA (ella o lo principal) suma lo que entra de ella; y lo principal
    (su cara > su caja > el foco de quien llama > la cara mas grande > la caja) quiere estar al centro."""
    import numpy as np
    s = np.zeros(len(cs))
    a, b = cs - fr / 2.0, cs + fr / 2.0

    def entra(x0, x1, base):
        return np.clip((np.minimum(b, x1) - np.maximum(a, x0)) / max(1e-4, base), 0.0, 1.0)
    principal = None
    aire = CARA_AIRE if _activa(2891) else 0.0
    for cx, x0, x1, _cy, alto, prota in caras_c:
        w = alto * (PESO_PROTA if prota else 1.0)
        if prota and aire:                           # su cara con el pelo y la oreja: pegada al borde también está cortada
            x0, x1 = max(0.0, x0 - aire * (x1 - x0)), min(1.0, x1 + aire * (x1 - x0))
        o = entra(x0, x1, x1 - x0)
        s += w * np.where(o >= 0.97, 1.0, np.where(o <= 0.03, 0.0, o - CORTE))
        rango = 3 if prota else 1
        if principal is None or (rango, w) > (principal[2], principal[1]):
            principal = (cx, w, rango)
    otros = []
    if caja is not None:
        x0, x1 = caja[1], caja[2]
        w = PESO_CAJA_PROTA if caja[0] == 1 else PESO_CAJA_OTRO
        s += w * entra(x0, x1, min(x1 - x0, fr))
        otros.append(((x0 + x1) / 2.0, w, 2 if caja[0] == 1 else 1.5))    # lo principal de la IA > una cara suelta
    if foco is not None:
        fx = float(foco[0])
        fw = max(0.03, float(foco[2]) * 0.6) if len(foco) > 2 and foco[2] else 0.05
        s += PESO_FOCO * entra(fx - fw / 2.0, fx + fw / 2.0, fw)
        otros.append((fx, PESO_FOCO, 2.5))
    for o in otros:
        if principal is None or (o[2], o[1]) > (principal[2], principal[1]):
            principal = o
    if principal is not None:
        s -= CENTRADO * principal[1] * np.minimum(1.0, np.abs(cs - principal[0]) / (fr / 2.0)) ** 2
    return s


def _puntaje_ella(caras_c, cs, fr, cabeza, novios=False):
    """(mejora 2644) Lo bien que se ve este cuadro con la franja en cada posición cs cuando se sabe dónde está ella: su
    cabeza entera y siempre dentro, y ella cerca del centro; las demás caras solo deciden hacia qué lado se corre (la de
    quien baila con ella entra; la que quedaría a medias, no). novios (2914): la caja, que es de los dos, manda."""
    import numpy as np
    a, b = cs - fr / 2.0, cs + fr / 2.0

    def entra(x0, x1):
        return np.clip((np.minimum(b, x1) - np.maximum(a, x0)) / max(1e-4, x1 - x0), 0.0, 1.0)
    s = np.zeros(len(cs))
    suya = None if novios else next((f for f in caras_c if f[5]), None)
    for f in caras_c:
        if f is not suya:
            o = entra(f[1], f[2])
            s += f[4] * np.where(o >= 0.97, 1.0, np.where(o <= 0.03, 0.0, o - CORTE))
    x0, x1 = (suya[1], suya[2]) if suya else cabeza[:2]
    s -= 5.0 * (1.0 - entra(x0, x1))
    return s - CENTRADO_ELLA * (np.abs(cs - (x0 + x1) / 2.0) / (fr / 2.0)) ** 2


def camino(medida, fr, dur_linea, foco=None, mover=True):
    """Donde va la franja (centro, de 0 a 1 del ancho de la toma): {"fija": c} o {"t": [s], "c": [centros]} (se
    mueve), o None si no hay nada que mirar (sin caras, caja ni foco: queda al centro). fr = franja(); dur_linea = lo
    que dura el plano en la linea (los cortos nunca se mueven: un plano de 1 s que se corre se ve nervioso)."""
    import numpy as np
    if fr >= 0.999:
        return None
    ts = list((medida or {}).get("t") or [])
    filas = list((medida or {}).get("caras") or [])
    if not ts:
        ts, filas = [0.0], [[]]
    cajas = [_caja_en(medida, t) for t in ts]
    if not any(filas) and not any(cajas) and foco is None:
        return None
    cs = _rejilla(fr)
    if _cabeza_en(medida, ts[0]) is not None and foco is None and _activa(2644):
        S = np.stack([_puntaje_ella(f, cs, fr, _cabeza_en(medida, t), bool(medida.get("novios"))) for f, t in zip(filas, ts)])
    else:
        S = np.stack([_puntaje(f, cs, fr, c, foco) for f, c in zip(filas, cajas)])  # cuadros x posiciones
    total = S.sum(0)
    fija = float(cs[int(total.argmax())])
    if not (mover and SEGUIR and dur_linea >= MOVER_MIN_S and len(ts) >= 3):
        return {"fija": round(fija, 4)}
    # el camino que mejor se ve, con un costo por correrse y una velocidad maxima (programacion dinamica)
    escala = max(1e-3, float(np.mean(S.max(1))))
    d = np.abs(cs[:, None] - cs[None, :])
    mejor, atras = S[0].copy(), []
    for k in range(1, len(ts)):
        dt = max(0.05, ts[k] - ts[k - 1])
        paso = np.where(d <= VEL_MAX * dt + 1e-9, -QUEDARSE * escala * d, -np.inf)
        cand = mejor[None, :] + paso
        j = cand.argmax(1)
        mejor = cand[np.arange(len(cs)), j] + S[k]
        atras.append(j)
    i = int(mejor.argmax())
    idx = [i]
    for j in reversed(atras):
        i = int(j[i])
        idx.append(i)
    idx.reverse()
    cam = np.array([cs[i] for i in idx])
    valor_mov = float(sum(S[k, idx[k]] for k in range(len(ts))))
    valor_fijo = float(total.max())
    if cam.max() - cam.min() < MOVER_MIN or valor_mov < valor_fijo + MOVER_GANA * max(abs(valor_fijo), escala):
        return {"fija": round(fija, 4)}
    # suave: gaussiana sobre los cuadros medidos (con los bordes repetidos), sin pasar de los limites
    sig = max(0.5, SUAVE_S / max(0.05, (ts[-1] - ts[0]) / max(1, len(ts) - 1)))
    r = int(math.ceil(3 * sig))
    pad = np.concatenate([[cam[0]] * r, cam, [cam[-1]] * r])
    ker = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2)
    suave = np.clip(np.convolve(pad, ker / ker.sum(), mode="valid"), cs[0], cs[-1])
    return {"t": [round(float(t), 3) for t in ts], "c": [round(float(c), 4) for c in suave]}


# (mejora 2316, 16-dic, VISTO en el VERTICAL 1 min de la boda 14-nov: el final —los novios en la 086, sus caras a 0,29 y
# 0,64 del ancho— dejaba solo al novio: la franja ve el 31,6 % del ancho) en el final, si la pareja no cabe en la franja,
# el plano se abre lo justo para los dos y lo de arriba y abajo se llena con su imagen desenfocada (Blanking Fill)
PAREJA_MARGEN = 0.6               # a cada lado, tanto como el ancho medio de sus caras (los hombros)
PAREJA_ANCHO_MAX = 0.6            # lo mas que se abre: el 60 % del ancho (la imagen ocupa ~53 % del alto)
PAREJA_CUADROS = 0.5              # los dos tienen que salir en al menos esta parte de los cuadros medidos


def pareja(medida, fr):
    """Si en el tramo salen DOS de los protagonistas (los novios) y no caben juntos en la franja fr: {"centro": c,
    "ancho": a} con la parte del ancho de la toma que los deja enteros (con sus hombros); si no, None."""
    filas = [[c for c in f if len(c) >= 6 and c[5]] for f in (medida or {}).get("caras") or []]
    dos = [f for f in filas if len(f) >= 2]
    if not filas or len(dos) < PAREJA_CUADROS * len(filas):
        return None
    x0s = sorted(min(c[1] for c in f) for f in dos)
    x1s = sorted(max(c[2] for c in f) for f in dos)
    anchos = sorted(c[2] - c[1] for f in dos for c in f)
    a = x0s[int(0.2 * (len(x0s) - 1))]               # casi lo mas a la izquierda y a la derecha que llegan
    b = x1s[int(round(0.8 * (len(x1s) - 1)))]
    m = PAREJA_MARGEN * anchos[len(anchos) // 2]
    a, b = max(0.0, a - m), min(1.0, b + m)
    if b - a <= fr or b - a > PAREJA_ANCHO_MAX:
        return None
    return {"centro": round((a + b) / 2.0, 4), "ancho": round(b - a, 4)}


def centro_medio(cam):
    """El centro de la franja (fija, o el promedio si se mueve), o 0,5."""
    if not cam:
        return 0.5
    if "fija" in cam:
        return float(cam["fija"])
    c = cam.get("c") or [0.5]
    return sum(c) / float(len(c))


def en(cam, t):
    """El centro de la franja en el segundo t de la toma (interpolado)."""
    if not cam:
        return 0.5
    if "fija" in cam:
        return float(cam["fija"])
    ts, cs = cam["t"], cam["c"]
    if t <= ts[0]:
        return cs[0]
    if t >= ts[-1]:
        return cs[-1]
    for k in range(1, len(ts)):
        if t <= ts[k]:
            f = (t - ts[k - 1]) / max(1e-6, ts[k] - ts[k - 1])
            return cs[k - 1] * (1 - f) + cs[k] * f
    return cs[-1]


def resumen(cams):
    """«12 planos: 7 en la festejada...» para el registro: cuantos fijos, cuantos se mueven y cuantos al centro."""
    fijos = sum(1 for c in cams if c and "fija" in c and abs(c["fija"] - 0.5) >= 0.01)
    mueven = sum(1 for c in cams if c and "fija" not in c)
    return "%d corridos a lo importante, %d siguiendo a la persona, %d al centro" % (fijos, mueven,
                                                                                     len(cams) - fijos - mueven)


# --------------------------------------------------------------------------------------------- en DaVinci

def pan_para(c, w, h, ancho=1080, alto=1920, zoom=1.0, zs=1.0):
    """El Pan (pixeles de la linea; derecha +) para que se vea la franja con centro c (de 0 a 1 de la toma) de una
    toma w x h que llena la linea (acercada `zoom` en DaVinci y `zs` por el estabilizador), sin descubrir bordes."""
    img_w = alto * (w / float(h)) * max(1.0, zoom)
    pan = (0.5 - c) * zs * img_w
    tope = max(0.0, (img_w - ancho) / 2.0)
    return round(max(-tope, min(tope, pan)) / unidad_pan(w, h, ancho, alto), 1)


def unidad_pan(w, h, ancho=1080, alto=1920):
    """Pixeles de la linea que mueve UNA unidad del «Pan» de DaVinci en una toma w x h que LLENA una linea ancho x alto.
    (26-nov, MEDIDO en DaVinci 21.2 moviendo un plano y mirando el cuadro con get_image: un 16:9 en una linea 1080x1920
    con Pan 300 sigue llenando, con 500 deja 411 px en negro y con 727 desaparece.) El Pan NO va en pixeles de la linea:
    va en los de la toma «ajustada» (la que cabria entera, 1080 de ancho) y DaVinci lo multiplica por lo que la agranda
    para llenar: (1920 / 1080) x (16 / 9) = 3,16. El programa lo ponia en pixeles y, con lo importante a un lado, el
    plano salia del cuadro: el VERTICAL de 1 min de prueba quedo con 5 tramos en negro y franjas angostas. En una linea
    horizontal con tomas horizontales da 1 (no cambia nada). Si otra version de DaVinci lo tomara en pixeles, el plano
    se correria de menos (lo importante menos al centro), nunca descubriria el borde."""
    w, h = max(float(w), float(h)), min(float(w), float(h))
    if not (w and h and ancho and alto):
        return 1.0
    return max(1.0, (float(alto) * w / h) / float(ancho)) if float(alto) > float(ancho) else 1.0


PAREJA_FONDO_ZOOM = 1.15         # el fondo, un poco mas grande (sin bordes del desenfoque)
PAREJA_DESENFOQUE = 40.0          # desenfoque del fondo en una toma de 960 de ancho (crece con la toma)
PAREJA_FONDO_LUZ = 0.7            # el fondo algo mas oscuro: la pareja manda


def aplicar_pareja(x, pj, w, h, log=None):
    """(mejora 2316) El final abierto para los dos novios, en un comp de Fusion del clip: detras, la toma algo mas grande,
    desenfocada y oscura; delante, la toma achicada para que la parte pj["ancho"] quepa en la franja del 9:16, con su
    centro pj["centro"] al medio. La linea 9:16 sigue recortando el centro del comp (Scaling de siempre, zoom 1, Pan 0).
    MEDIDO en DaVinci 21.2 (16-dic, PRUEBA PAREJA 916, la 086 de la boda 14-nov): el efecto «Relleno» (Blanking Fill)
    deshacia el zoom del Inspector (la pareja salia chica y el fondo embarrado) y un comp armado por script no llega al
    render si no se exporta y se vuelve a importar (estabilizar._hacer_suyo). True si quedo."""
    if not pj:
        return False
    w, h = float(max(w, h)), float(min(w, h))
    fr = franja(w, h)
    s = fr / max(fr, float(pj["ancho"]))
    c = float(pj["centro"])
    cx = max(0.5 + fr / 2.0 - s / 2.0, min(0.5 - fr / 2.0 + s / 2.0, 0.5 - (c - 0.5) * s))
    try:
        comp = x.GetFusionCompByIndex(1) if x.GetFusionCompCount() else None
        comp = comp or x.AddFusionComp()
    except Exception:
        comp = None
    if comp is None:
        return False
    comp.Lock()
    try:
        mi, mo = comp.FindTool("MediaIn1"), comp.FindTool("MediaOut1")
        if mi is None or mo is None:
            return False
        antes = mo.Input.GetConnectedOutput()
        src = antes.GetTool() if antes is not None else mi
        fondo = comp.AddTool("Transform", -32768, -32768)
        fondo.SetAttrs({"TOOLS_Name": "PAREJA_FONDO"})
        fondo.ConnectInput("Input", src)
        fondo.SetInput("Size", PAREJA_FONDO_ZOOM)
        fondo.SetInput("Center", {1: 0.5 - (c - 0.5) * PAREJA_FONDO_ZOOM, 2: 0.5, 3: 0.0})
        borroso = comp.AddTool("Blur", -32768, -32768)
        borroso.SetAttrs({"TOOLS_Name": "PAREJA_DESENFOQUE"})
        borroso.ConnectInput("Input", fondo)
        borroso.SetInput("XBlurSize", PAREJA_DESENFOQUE * w / 960.0)
        oscuro = comp.AddTool("BrightnessContrast", -32768, -32768)
        oscuro.SetAttrs({"TOOLS_Name": "PAREJA_OSCURO"})
        oscuro.ConnectInput("Input", borroso)
        oscuro.SetInput("Gain", PAREJA_FONDO_LUZ)
        frente = comp.AddTool("Transform", -32768, -32768)
        frente.SetAttrs({"TOOLS_Name": "PAREJA"})
        frente.ConnectInput("Input", src)
        frente.SetInput("Size", s)
        frente.SetInput("Center", {1: cx, 2: 0.5, 3: 0.0})
        unir = comp.AddTool("Merge", -32768, -32768)
        unir.SetAttrs({"TOOLS_Name": "PAREJA_UNIR"})
        unir.ConnectInput("Background", oscuro)
        unir.ConnectInput("Foreground", frente)
        mo.ConnectInput("Input", unir)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo abrir el final para los dos (%s)" % ex)
        return False
    finally:
        comp.Unlock()
    import tempfile
    ruta = os.path.join(tempfile.gettempdir(), "trailer_pareja_%d_%d.comp" % (os.getpid(), id(x) % 100000))
    try:                                          # exportarlo y volverlo a importar lo hace llegar al render
        if not x.ExportFusionComp(ruta, 1) or x.ImportFusionComp(ruta) is None:
            if log:
                log("Aviso: DaVinci no tomó el final abierto para los dos: queda el recorte de siempre.")
            return False
        try:                                      # el importado es el que vale (como packs.py)
            x.LoadFusionCompByName(x.GetFusionCompNameList()[-1])
        except Exception:
            pass
        return True
    finally:
        try:
            os.remove(ruta)                       # (el .comp temporal es nuestro)
        except OSError:
            pass


def aplicar_camino(x, cam, fps_linea, ini, vel=1.0, zs=1.0, zoom=1.0, fr=None, log=None):
    """La franja que se mueve: un Transform de Fusion «REENCUADRE» (Center X con un keyframe por cuadro) detras de lo
    que ya llegue a MediaOut (el estabilizador). Cada cuadro del comp avanza vel / fps_linea segundos de la toma (como
    estabilizar.aplicar). Va ANTES del primer render del clip. True si quedo."""
    try:
        comp = x.GetFusionCompByIndex(1) if x.GetFusionCompCount() else None
        comp = comp or x.AddFusionComp()
    except Exception:
        comp = None
    if comp is None:
        return False
    tope = 0.5 - (fr or 0.0) / 2.0 / max(1.0, zoom) - 0.01        # sin descubrir los bordes de la toma
    comp.Lock()
    try:
        mi, mo = comp.FindTool("MediaIn1"), comp.FindTool("MediaOut1")
        if mi is None or mo is None:
            return False
        tr = comp.FindTool("REENCUADRE")
        if tr is None:
            tr = comp.AddTool("Transform", -32768, -32768)
            tr.SetAttrs({"TOOLS_Name": "REENCUADRE"})
            antes = mo.Input.GetConnectedOutput()
            tr.ConnectInput("Input", antes.GetTool() if antes is not None else mi)
            mo.ConnectInput("Input", tr)
        at = comp.GetAttrs() or {}
        f0 = int(at.get("COMPN_RenderStart", 0) or 0)
        import estabilizar                        # (1499) el comp va en cuadros de la toma, no de la linea
        paso, n_comp = estabilizar.paso_comp(x, fps_linea, vel)
        base = estabilizar.base_comp(f0)          # (1499) el cuadro 0 es el primero del clip, haya margen o no
        f0 = min(f0, base)
        f1 = base + n_comp + 1
        tr.Center = comp.XYPath()
        camino_xy = tr.Center.GetConnectedOutput().GetTool()
        camino_xy.X = comp.BezierSpline()
        camino_xy.Y = comp.BezierSpline()
        kx, ky = {}, {}
        for f in range(f0 - 2, f1 + 1):
            c = en(cam, ini + (f - base) * paso)
            dx = max(-tope, min(tope, (0.5 - c) * zs))
            kx[f] = {1: 0.5 + dx}                 # Fusion: x hacia la derecha
            ky[f] = {1: 0.5}
        for entrada, keys in ((camino_xy.X, kx), (camino_xy.Y, ky)):
            entrada.GetConnectedOutput().GetTool().SetKeyFrames(keys, True)
        return True
    except Exception as ex:
        if log:
            log("Aviso: no se pudo mover el encuadre vertical (%s)" % ex)
        return False
    finally:
        comp.Unlock()

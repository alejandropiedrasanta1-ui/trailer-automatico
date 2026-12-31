# -*- coding: utf-8 -*-
"""
vision_ia.py - Lo que VE una IA local en cada toma (1.5.7), para clasificar bien el evento y armar mejor.

La persona (2026-11-16): «mejora el análisis: si es iglesia, identifícalo; maquillaje es una mujer maquillándola o tomas del
vestido o traje del novio; después de eso ya sería iglesia con familia o en grupos»; «mejora las IAs locales para que
reconozca todo eso»; «busca en internet el mejor modelo y úsalo». El análisis de antes repartía los momentos por hora y
color y SIEMPRE ponía tres: en la boda del 7 de noviembre (sin tomas de maquillaje y con el reloj de la cámara mal) puso
la ceremonia como MAQUILLAJE y el primer baile como IGLESIA.

Modelo: el mejor modelo de vision que haya en Ollama (local, sin internet). Preferido Qwen3-VL 8B (2026: el más
recomendado para correr en la PC; ~4 s por toma en una RTX 5070 Ti, 3 cuadros por video); si no, otro con vision
(Ollama dice cuales «ven»: capabilities = vision). Sin Ollama o sin modelo de vision, no hace nada: el análisis sigue por
hora y color como siempre. Se puede forzar con TRAILER_VISION_MODELO.

describir(tipo, ruta, dur) -> {"v", "modelo", "momento": MAQUILLAJE|IGLESIA|FIESTA|OTRO, "escena", "etiquetas", "util"}
Lo guarda analizar_material en el cache de cada archivo («ia»): no se vuelve a mirar (tampoco al renombrarlo).
"""
import os
import re
import json
import time
import base64
import shutil
import subprocess
import sys
import threading
import http.client
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import rutas
import mejoras
import otro
import vision_otro

VERSION = 5                 # 5 (6-dic): la ceremonia donde sea (jardín, playa, salón: antes solo «iglesia o capilla» y la boda al
#                             aire libre caía en FIESTA) y un cuadro «sin cabeza» con una cara grande a la vista sirve (_cara_clara).
#                             4 (17-nov): «belleza» 1-10 de cada toma. 2: pregunta aparte por equipo de filmacion en primer plano (se colaba la camara)
#                             3: tiraba tomas buenas por una camara al fondo o en manos de un invitado: solo cuenta
#                                el equipo pegado al lente que TAPA la imagen (boda: de 20 fuera a solo las de la camara)
PARALELO = 4               # preguntas a la IA a la vez (las atiende juntas el servidor propio: servidor_rapido)
# (18-nov, la persona: «mejora los analizadores, que hagan más rápido y en paralelo las tomas») Sacar el cuadro con
# ffmpeg (0,55 s) se hacia EN FILA con la pregunta dentro de cada toma. Ahora los cuadros salen aparte (EXTRAER a la
# vez: 0,20 s por cuadro; medido, ffmpeg no frena a la IA) y la IA siempre tiene PARALELO preguntas esperando.
EXTRAER = max(3, min(8, (os.cpu_count() or 4) // 2))
TOMAS_A_LA_VEZ = PARALELO * 2      # tomas con sus cuadros ya pedidos (las cortas, de 1 cuadro, no dejan la GPU esperando)
_pozos, _candado_pozos = {}, threading.Lock()


def a_la_vez():
    """(4-dic) Preguntas a la IA a la vez: las que el servidor de Gemma junta en una pasada (servidor_gemma.LOTE: 8 si
    al cargar quedaba memoria de video, si no 4); con otro modelo o en el modo liviano, PARALELO."""
    if PARALELO < 4:
        return PARALELO
    ahora = time.time()
    if ahora - _lote["t"] > 20.0:
        _lote["t"] = ahora
        try:
            v = _pedir_uno("/api/version", timeout=1.0, base=url_gemma())
            _lote["n"] = int(v.get("lote") or 0) if str(v.get("version") or "").startswith("gemma") else 0
        except Exception:
            _lote["n"] = 0
    return max(PARALELO, _lote["n"])


_lote = {"t": 0.0, "n": 0}


def _pozo(nombre, n):
    with _candado_pozos:
        p = _pozos.get(nombre)
        if p is None:
            p = _pozos[nombre] = ThreadPoolExecutor(n, thread_name_prefix="ia_" + nombre)
        return p


# (22-dic, mejora 2550; la persona: «mejora el juez, mejora el análisis», «entrénate bastante») LO QUE LA IA GRANDE VE DE
# VERDAD: Gemma 4 gasta 280 casillas por imagen, que son una imagen de ~1070x600, y el programa le mandaba los cuadros
# a 448 px (el juez, a 640): los estiraba y miraba borroso. Mandárselos a su tamaño no cuesta nada: tarda lo mismo.
# MEDIDO con 118 cuadros del XV 13-dic etiquetados a ojo (22 malos, 48 buenos): el juez caza 16 malos en vez de 15 y
# tira 3 buenos en vez de 6; cuadro por cuadro (PROMPT_INSTANTE), los mismos 6 malos y tira 2 buenos en vez de 5. La
# imagen DELANTE de la pregunta no mejora a ninguno de los dos y tarda 0,1 s más por cuadro (se queda la mejora 104).
# SOLO en esas dos: en lo demás, más grande no es mejor y sigue a LADO_CHICO. MEDIDO el mismo día: la cámara lenta a
# 1072 deja de ver las sillas pegadas al lente y a quien sale movido (acierta 448 en 11 de 17); la mirada de las fotos
# le pone «ojos cerrados» a quien está de espaldas (448 acierta 5 de 9, 1072 una); la toma entera empata (14 de 20 del
# banco, dos pasadas) y tarda más; la primera vista dice lo mismo (84 de 87) y sube la belleza 0,25, que está calibrada.
LADO_CHICO = 448             # como siempre: lo que se guarda en disco (_guardar_cuadro) y lo que ven las IA de antes
LADO_FINO = 1072


def lado_ia(fino=False):
    """El lado de los cuadros que mira la IA de las tomas: LADO_CHICO; en la revisión cuadro por cuadro (fino) con la IA
    grande, LADO_FINO (con las de antes, más píxeles son más casillas). TRAILER_LADO_IA lo fuerza (para medir)."""
    try:
        x = int(os.environ.get("TRAILER_LADO_IA") or 0)
    except ValueError:
        x = 0
    return x or (LADO_FINO if fino and mejoras.activa(2550) and grande() else LADO_CHICO)


def cuadros(ruta, tiempos, lado=None, sin_tarjeta=False):
    """Los cuadros de esos segundos, saliendo ya (ffmpeg, EXTRAER a la vez): [futuro -> imagen en base64 o None].
    sin_tarjeta: con el procesador (4-dic: la vista temprana, mientras el decodificador de la tarjeta mide)."""
    return [_pozo("ffmpeg", EXTRAER).submit(_cuadro, ruta, t, lado, sin_tarjeta) for t in tiempos]


# contexto chico: 3 cuadros + la pregunta caben en ~5 mil tokens. Ollama cargaba el modelo con 64 mil (10 GB); con DaVinci
# usando la GPU no entraba y cada consulta tardaba mas de 2 min (16-nov). Con 8 mil: ~6 GB y unos segundos.
NUM_CTX = 8192
URL = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
if not URL.startswith("http"):
    URL = "http://" + URL
PREFERIDOS = ("qwen3-vl", "qwen2.5vl", "qwen2.5-vl", "gemma3", "llama3.2-vision", "minicpm-v", "llava")
ETIQUETAS = ("maquillaje", "peinado", "vestido", "traje", "zapatos", "anillos", "altar", "sacerdote", "bancas", "cortejo",
             "beso", "votos", "familia", "grupo", "baile", "primer_baile", "pastel", "brindis", "comida", "mesa", "dj",
             "exterior", "dron", "novia", "novio", "festejada", "niños", "detalle", "entrada", "risas", "lagrimas")
MOMENTO = {"PREPARATIVOS": "MAQUILLAJE", "MAQUILLAJE": "MAQUILLAJE", "IGLESIA": "IGLESIA", "CEREMONIA": "IGLESIA",
           "FIESTA": "FIESTA", "RECEPCION": "FIESTA", "OTRO": "OTRO"}
PROMPT = """Eres editor de videos de bodas, quinceañeras y bautizos. Las imágenes son cuadros de UNA misma toma del evento.
Responde SOLO un JSON con estas claves:
"momento": uno de
  "PREPARATIVOS" = antes de salir: maquillaje o peinado de la novia o la festejada, el vestido o el traje del novio (colgado o
                   poniéndoselo), zapatos, perfume, anillos o detalles en casa o en el hotel;
  "IGLESIA" = la CEREMONIA, sea en una iglesia, una capilla, un jardín, la playa o un salón: los novios o la festejada
              frente al sacerdote, pastor u oficiante, altar o arco con sillas o bancas en filas, invitados SENTADOS en
              filas mirando al frente, cortejo o entrada por el pasillo, anillos, votos, beso, firma, y la salida o las
              fotos con la familia o en grupos al terminar; también la fachada de la iglesia o el lugar de la ceremonia
              ya preparado (arco, sillas en filas);
  "FIESTA" = la recepción DESPUÉS de la ceremonia: baile, mesas servidas, comida, bebidas, pastel, brindis, DJ, luces de
             colores, juegos, y la decoración de las mesas o del salón;
  "OTRO" = no se puede saber.
"escena": qué pasa, en 8 palabras o menos, en español.
"etiquetas": las palabras de esta lista que SE VEAN: %s.
"equipo": true SOLO si en la mayoría de los cuadros un equipo de filmación (cámara, flash, tripié, celular o
          micrófono) está pegado al lente y TAPA una buena parte de la imagen, o la imagen es la pantalla o el visor de
          una cámara. Cámaras, celulares o fotógrafos al fondo, en manos de los invitados o pequeños en la imagen NO
          cuentan: false.
"util": false SOLO si la toma no sirve para el video final: se ve sobre todo el piso o el techo, está muy borrosa o
        a oscuras, algo tapa casi toda la imagen, o no se ve a nadie ni nada del evento; si no, true. Ante la duda, true.
"belleza": un número del 1 al 10: qué tan BONITA es la toma para un video profesional (encuadre, luz, se ve bien a la
           persona, emoción, fondo limpio). 1-3 fea o descuidada; 4-6 normal; 7-8 bonita; 9-10 espectacular, de portada.
           Sé exigente: la mayoría de las tomas son 4-6.""" % \
    ", ".join(ETIQUETAS)

# (6-dic, MEDIDO con 87 tomas reales) Gemma 4 E2B entiende al revés el «false SOLO si…»: contestaba "util": false en
# TODAS (E4B, en 2). Dicho en positivo coincide con E4B en 85 de 87 y las otras 2 las deja pasar (la revisión cuadro
# por cuadro, que coincide en el 90 % de 837 cuadros, es la que las saca). A E4B se le sigue preguntando igual: sus
# respuestas no cambian. La pregunta de cada cuadro (PROMPT_INSTANTE) NO se cambia para la chica: probadas dos
# redacciones con 210 cuadros, las mismas respuestas (83-84 % igual que E4B; ve 6 de cada 10 sonrisas y nunca «estorbo»).
_UTIL = """"util": false SOLO si la toma no sirve para el video final: se ve sobre todo el piso o el techo, está muy borrosa o
        a oscuras, algo tapa casi toda la imagen, o no se ve a nadie ni nada del evento; si no, true. Ante la duda, true."""
_UTIL_CHICA = """"util": true si la toma se puede usar en el video final (se ve a alguien o algo del evento: personas, detalles,
        el lugar). false SOLO si no sirve: se ve sobre todo el piso o el techo, está muy borrosa o a oscuras, algo tapa
        casi toda la imagen, o no se ve a nadie ni nada del evento. Casi todas las tomas son true; ante la duda, true."""
PROMPT_CHICA = PROMPT.replace(_UTIL, _UTIL_CHICA)
assert PROMPT_CHICA != PROMPT

# (24-dic, mejora 2911; quedaba pendiente «la ceremonia civil, que la vista toma por recepción») LA CEREMONIA QUE NO PARECE
# IGLESIA: ante un abogado o un pastor, en el salón donde luego se cena o en la sala de una casa. La pregunta de arriba
# nombra el altar y las sillas en filas, y con las mesas puestas alrededor la IA contestaba «recepción» en el cortejo de los
# niños, la firma de los testigos o la entrada de la novia. Solo la oye la grande (la 12B); lo ya visto no se vuelve a mirar.
_CEREMONIA_ANTES = PROMPT[PROMPT.index('  "IGLESIA" = '):PROMPT.index('  "OTRO" = ')]
_CEREMONIA_NUEVA = """  "IGLESIA" = la CEREMONIA, religiosa o CIVIL, sea en una iglesia, una capilla, un jardín, la playa, una casa o un
              salón (aunque alrededor haya mesas puestas para la cena): los novios o la festejada frente al sacerdote,
              pastor, abogado, notario u oficiante; altar, arco o mesa con papeles, sillas o bancas en filas, invitados
              SENTADOS mirando al frente; la ENTRADA o el cortejo por el pasillo (el novio, la novia con su papá, los
              padrinos, los niños con pétalos, anillos o biblia); lecturas, votos, anillos, lazo, beso; la FIRMA del acta
              (los novios o los testigos firmando papeles en una mesa); la salida o las fotos con la familia o en grupos al
              terminar; también la fachada de la iglesia o el lugar de la ceremonia ya preparado (arco, sillas en filas);
  "FIESTA" = la recepción DESPUÉS de la ceremonia: baile, gente comiendo o brindando, pastel, DJ, luces de colores,
             juegos, la decoración de las mesas o del salón, los novios posando con invitados ya de noche o en el baile, y
             la FAMILIA bendiciendo a los novios EN CASA, sin sacerdote ni oficiante (sentados a la mesa o de pie, les ponen
             pétalos, agua, humo o las manos en la cabeza mientras los demás miran);
"""
PROMPT_CEREMONIA = PROMPT.replace(_CEREMONIA_ANTES, _CEREMONIA_NUEVA)
assert PROMPT_CEREMONIA != PROMPT

_estado = {"modelo": None, "probado": 0.0}
MODELO_RECOMENDADO = "qwen3-vl:8b-instruct"
DESCARGA_OLLAMA = "https://ollama.com/download"


# (1.8.0, auditoria) «cortacircuitos»: si Ollama no contesta CORTE_FALLOS veces seguidas (colgado, sin memoria de video),
# las preguntas de los proximos CORTE_S fallan al instante en vez de esperar 120 s cada una (con 448 tomas eran horas).
# Esos cuadros quedan como no mirados (instantes) y la toma se revisa otra vez la proxima vez.
CORTE_FALLOS, CORTE_S = 4, 90.0
_corte = {"seguidos": 0, "hasta": 0.0}
_corte_lock = threading.Lock()


class IACaida(OSError):
    pass


def en_pausa():
    """(25-dic, mejora 2957) Los segundos que le quedan a la pausa de la IA (CORTE_S); 0 si ya se le puede preguntar."""
    return max(0.0, _corte["hasta"] - time.time())


# (2-dic, la persona: «si se traba y no responde en 10 o 20 segundos reinicia») VIGILANTE de la IA local: con el modelo
# ya caliente (contestó hace menos de CALIENTE_S) un cuadro tarda ~1-4 s; si una pregunta pasa IA_TRABADA_S sin
# respuesta, el servidor está trabado: se apaga (Gemma propio u Ollama propio; nunca el Ollama del usuario), se anota
# «VIGILANTE:» en el registro y se vuelve a encender (_volver_ia). En frío (cargando 9 GB) vale el plazo de siempre.
IA_TRABADA_S = float(os.environ.get("TRAILER_IA_TRABADA_S", 20))
IA_TRABADA_GRANDE = 2.0        # (8-dic) la 12B va ~2 veces más lenta que la E4B: el doble de plazo antes de reiniciarla
SOLTAR_ESPERA_S = 25.0         # lo que se espera a que la tarjeta suelte la memoria del servidor recién apagado
CALIENTE_S = 90.0
_ultimo_ok = {"t": 0.0, "en_vuelo": 0}       # en_vuelo: preguntas esperando a la vez (Gemma las contesta en fila)
# (6-dic, VISTO en el XV 21-nov con la tarjeta llena: E4B, oído, IA de las tomas y la grabación de NVIDIA) Al
# reiniciarse la IA, las preguntas que esperaban en fila caían con ella, llegaban a CORTE_FALLOS y el corte dejaba 90 s
# sin preguntar aunque la IA volvía en ~40 s: 829 cuadros de 8 tomas (casi toda la fiesta) quedaron «para la próxima
# vez» y el primer tráiler salía sin ellos. Ahora lo que cae porque la IA se reinició o su servidor se cayó (cambió
# `caidas` mientras esperaba, o sigue apagada) espera a que vuelva (_volver_ia: la enciende UN hilo, los demás esperan
# en modelo()) y se pregunta UNA vez más, sin contar para el corte. Si no vuelve, en VOLVER_S nadie más espera.
VOLVER_S = 120.0
_volver = {"caidas": 0, "fallo": 0.0}
_modelo_lock = threading.RLock()


def _anotar_vigilante(texto):
    try:
        import vigilante
        vigilante.anotar(texto)
    except Exception:
        pass


def _reiniciar_ia(motivo):
    # (6-dic) todo con modelo() cerrado: si otro hilo la elegía o la daba por viva en medio, la pregunta que se repetía
    # volvía al servidor que se estaba apagando
    with _modelo_lock:
        with _corte_lock:                        # las otras preguntas en fila caen con ella: un solo reinicio
            if time.time() - _ultimo_ok.get("reinicio", 0.0) < 30:
                return
            _ultimo_ok["reinicio"] = time.time()
            _volver["caidas"] += 1               # lo que esperaba en fila se pregunta otra vez cuando vuelva (_pedir)
            _corte["seguidos"], _corte["hasta"] = 0, 0.0
        _estado["modelo"] = None
        try:
            import vigilante
            vigilante.REINICIOS.append((time.time(), "IA local", motivo))
        except Exception:
            pass
        _anotar_vigilante("VIGILANTE: la IA local no contestó en %s: la reinicio y sigue (lo que esperaba se pregunta "
                          "otra vez cuando vuelva)." % motivo)
        _apagar_servidor()
        _estado["modelo"], _estado["probado"] = None, 0.0
        _ultimo_ok["t"] = 0.0


def _apagar_servidor():
    """Apaga el servidor PROPIO de la IA (Gemma o el Ollama propio; nunca el Ollama del usuario)."""
    with _candado_propio:
        if (_gemma["url"] and _propio["url"] == _gemma["url"]) or (_gemma["proc"] is not None and not _propio["url"]):
            _apagar_gemma()
            _gemma["probado"] = 0.0
        elif _propio["proc"] is not None:
            _apagar_propio()
            _propio["probado"] = 0.0


def _cayo_con_ia(caidas):
    """La pregunta cayó porque la IA se reinició o su servidor se cayó mientras esperaba (o sigue apagada)."""
    return _volver["caidas"] != caidas or not _estado["modelo"]


def _se_corto(ex):
    """La conexion con el servidor se corto o no la tomo (el proceso se cayo): no es una respuesta lenta ni mala."""
    return isinstance(ex, (ConnectionError, http.client.IncompleteRead)) or isinstance(
        getattr(ex, "reason", None), ConnectionError)


def _viva():
    try:
        _pedir_uno("/api/version", timeout=3.0)     # (el servidor de Gemma la contesta aparte, aunque este ocupado)
        return True
    except Exception:
        return False


def _espera_tarjeta():
    """(29-dic, mejora 3290; VISTO en la boda 72) Recién caída la IA, la tarjeta tarda unos segundos en soltar lo suyo. Se preguntaba al
    momento, «no cabía», y en 16 s las 28 tomas que faltaban se daban por no contestadas. Se espera a que suelte (tope SOLTAR_ESPERA_S)."""
    if not mejoras.activa(3290) or os.environ.get("CUDA_VISIBLE_DEVICES", "").strip() == "-1":
        return
    hasta = time.time() + SOLTAR_ESPERA_S
    while time.time() < hasta:
        try:
            import rendimiento
            ok, motivo = rendimiento.ia_grande()
        except Exception:
            return
        if ok or "libres" not in str(motivo):
            return
        rutas.revisar_parada()                    # (con «Cancelar» no se espera)
        time.sleep(2.0)


def que_vuelva(log=None):
    """(mejora 3290) Enciende la IA grande aunque hace poco no se pudiera (sin las pausas de «no volvió»). True si está y cabe."""
    if not (solo_grande() or mediana()) or os.environ.get("CUDA_VISIBLE_DEVICES", "").strip() == "-1":
        return False
    if not (_estado["modelo"] and _viva()):
        with _modelo_lock:
            if _estado["modelo"]:                 # elegida, pero ya no contesta
                _apagar_servidor()
            _volver["fallo"] = 0.0
            with _corte_lock:
                _corte["seguidos"], _corte["hasta"] = 0, 0.0
            _estado["modelo"], _estado["probado"], _gemma["probado"] = None, 0.0, 0.0
        _espera_tarjeta()
    return bool(modelo(log)) and en_gpu()


def _volver_ia():
    """(6-dic) Enciende otra vez la IA que se reinició o se cayó (un solo hilo; los demás esperan en modelo()) y dice si
    ya está. Si no vuelve, en VOLVER_S nadie más espera: manda el corte de siempre."""
    if time.time() - _volver["fallo"] < VOLVER_S:
        return False
    with _modelo_lock:
        if _estado["modelo"] and _viva():
            return True
        if time.time() - _volver["fallo"] < VOLVER_S:
            return False
        t0 = time.time()
        if _estado["modelo"]:                     # elegida pero no contesta: su servidor se cayó (o quedó colgado)
            _apagar_servidor()
        _estado["modelo"] = None
        _estado["probado"] = _gemma["probado"] = 0.0
        _espera_tarjeta()
        ok = bool(modelo()) and _viva()
        if not ok:
            _volver["fallo"] = time.time()
    _anotar_vigilante("VIGILANTE: la IA local %s" % (
        "volvió en %.0f s: lo que cayó con ella se pregunta otra vez." % (time.time() - t0) if ok
        else "no volvió: lo que cayó con ella se mira la próxima vez."))
    return ok


def _fallo_seguido():
    with _corte_lock:
        _corte["seguidos"] += 1
        if _corte["seguidos"] >= CORTE_FALLOS:
            _corte["seguidos"], _corte["hasta"] = 0, time.time() + CORTE_S


def _para_la_que_volvio(cuerpo):
    """(24-dic, mejora 2916) La misma pregunta para la IA que volvió: si es otra (la de 4 bits, porque el motor GGUF no cargó) no
    sabe recibir aparte lo que no cambia y contestaría sin la pregunta: se le manda entera."""
    m = ((cuerpo or {}).get("messages") or [{}])[0]
    if not m.get("antes") or _partida(_propio["url"]):
        return cuerpo
    entera = dict(m, content=m["antes"] + (m.get("content") or ""))
    del entera["antes"]
    return dict(cuerpo, messages=[entera] + cuerpo["messages"][1:])


def _pedir(camino, cuerpo=None, timeout=5.0, base=None):
    if camino != "/api/chat":
        return _pedir_uno(camino, cuerpo, timeout, base)
    caidas, propio = _volver["caidas"], _propio["url"]
    try:
        return _pedir_chat(camino, cuerpo, timeout, base)
    except IACaida:
        raise
    except (OSError, TimeoutError, ValueError, http.client.HTTPException) as ex:
        if not (base is None and (_cayo_con_ia(caidas) or (propio and _se_corto(ex))) and _volver_ia()):
            if isinstance(ex, (OSError, TimeoutError)):
                _fallo_seguido()
            raise
    try:                                          # (6-dic) la IA volvió: la misma pregunta UNA vez más
        return _pedir_chat(camino, _para_la_que_volvio(cuerpo), timeout, base)
    except (OSError, TimeoutError) as ex:
        if not isinstance(ex, IACaida):
            _fallo_seguido()
        raise


def _pedir_chat(camino, cuerpo, timeout, base):
    if time.time() < _corte["hasta"]:
        raise IACaida("la IA local no responde (pausa de %.0f s)" % CORTE_S)
    caliente = time.time() - _ultimo_ok["t"] < CALIENTE_S
    with _corte_lock:
        _ultimo_ok["en_vuelo"] += 1
        fila = _ultimo_ok["en_vuelo"]
    # en fila detrás de otras (PARALELO, Gemma de a una): 20 s por cada una delante, nunca más que el plazo de siempre
    trabada = IA_TRABADA_S * (IA_TRABADA_GRANDE if _gemma.get("grande") else 1.0)
    plazo = min(timeout, trabada * fila) if caliente else timeout
    t0 = time.time()
    try:
        r = _pedir_uno(camino, cuerpo, plazo, base)
    except (OSError, TimeoutError) as ex:     # URLError, conexion rechazada, plazo vencido
        if caliente and time.time() - t0 >= plazo - 0.5 and "timed out" in str(ex).lower() + str(
                getattr(ex, "reason", "")).lower():
            _reiniciar_ia("%.0f s" % plazo)
        raise                                     # (el corte lo cuenta _pedir: lo que cayó con la IA no cuenta)
    finally:
        with _corte_lock:
            _ultimo_ok["en_vuelo"] -= 1
    with _corte_lock:
        _corte["seguidos"] = 0
    _ultimo_ok["t"] = time.time()
    return r


def _pedir_uno(camino, cuerpo=None, timeout=5.0, base=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    propio = _propio["url"] if base is None else None
    req = urllib.request.Request((base or propio or URL) + camino, data=datos, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.URLError as ex:
        # el servidor propio se cayo (conexion rechazada): se sigue con el de siempre
        if propio and isinstance(getattr(ex, "reason", None), ConnectionError) and _propio["url"] == propio:
            _propio["url"] = None
            if propio == _gemma["url"]:              # se cayo el de Gemma: se elige modelo otra vez (Ollama no la tiene)
                _gemma["url"] = None
                _estado["modelo"], _estado["probado"] = None, 0.0
                with _corte_lock:
                    _volver["caidas"] += 1           # (6-dic) lo que esperaba se pregunta otra vez cuando vuelva (_pedir)
                raise
            return _pedir_uno(camino, cuerpo, timeout)
        raise


def _exe_ollama():
    exe = shutil.which("ollama")
    for c in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"),
              "/Applications/Ollama.app/Contents/Resources/ollama", "/usr/local/bin/ollama", "/opt/homebrew/bin/ollama"):
        if not exe and c and os.path.exists(c):
            exe = c
    return exe


# (18-nov, «mejora los analizadores, que hagan más rápido y en paralelo») MEDIDO con cuadros nuevos (Ollama guarda las
# imagenes repetidas y engaña): el Ollama de siempre atiende UNA pregunta a la vez (1,07 s por cuadro, mande 1 o 3 a la
# vez). Con OLLAMA_NUM_PARALLEL=4, 0,77 s (3 a la vez 0,92; 6 igual que 4) y 1,8 GB mas de memoria de video. Esa opcion
# solo se lee al encender el servidor, asi que el programa enciende el SUYO en otro puerto (mismos modelos; el del
# usuario no se toca ni se reinicia) y lo apaga al salir. Si no enciende o el modelo no cabe en la GPU, el de siempre.
PUERTO_PROPIO = int(os.environ.get("TRAILER_OLLAMA_PUERTO", "11439"))
_propio = {"url": None, "proc": None, "no": os.environ.get("TRAILER_OLLAMA_PROPIO") == "0", "probado": 0.0}


def _apagar_propio():
    p, _propio["proc"], _propio["url"] = _propio["proc"], None, None
    if p is not None:
        try:
            __import__("apagar").matar_arbol(p.pid)   # (29-nov) con su hijo, el que tiene el modelo en la tarjeta
        except Exception:
            try:
                p.kill()
            except OSError:
                pass


_candado_propio = threading.Lock()


OPCIONES_SERVIDOR = {"OLLAMA_FLASH_ATTENTION": os.environ.get("TRAILER_OLLAMA_FA", "1"),
                     "OLLAMA_KV_CACHE_TYPE": os.environ.get("TRAILER_OLLAMA_KV", "q8_0")}


def servidor_rapido(nombre=None):
    """Deja las preguntas yendo al servidor propio (PARALELO a la vez de verdad). True si quedo; False: el de siempre.
    nombre: el modelo de vision (se descarga del servidor de siempre para que quepa en la GPU)."""
    if _propio["no"]:
        return False
    url = "http://127.0.0.1:%d" % PUERTO_PROPIO
    with _candado_propio:
        if _propio["url"]:
            return True
        if time.time() - _propio["probado"] < 120:
            return False
        _propio["probado"] = time.time()

        def vivo():
            try:
                _pedir("/api/version", timeout=1.0, base=url)
                return True
            except Exception:
                return False
        if not vivo():                           # (si quedo uno de una vez anterior, se aprovecha)
            exe = _exe_ollama()
            if not exe:
                return False
            try:
                _propio["proc"] = _popen_ajeno(
                    [exe, "serve"],
                    env=dict(os.environ, OLLAMA_HOST="127.0.0.1:%d" % PUERTO_PROPIO, OLLAMA_NUM_PARALLEL=str(PARALELO),
                             OLLAMA_MAX_LOADED_MODELS="1", **OPCIONES_SERVIDOR))
            except OSError:
                return False
            import atexit
            atexit.register(_apagar_propio)
            for _ in range(30):
                time.sleep(0.5)
                if vivo():
                    break
            else:
                _apagar_propio()
                return False
        try:                                     # el modelo, fuera del servidor de siempre: no caben los dos en la GPU
            for m in _pedir("/api/ps", timeout=3.0, base=URL).get("models") or []:
                if nombre and (m.get("name") or m.get("model")) == nombre:
                    _pedir("/api/generate", {"model": nombre, "prompt": "", "keep_alive": 0}, timeout=60.0, base=URL)
        except Exception:
            pass
        _propio["url"] = url

        def _subir():                            # (23-nov) el que corre el modelo nace con la 1a pregunta y con
            for espera in (0, 15, 45, 120):      # prioridad normal: se le sube cuando ya existe (liberar.prioridad)
                time.sleep(espera)
                try:
                    __import__("liberar").prioridad()
                except Exception:
                    return
        threading.Thread(target=_subir, daemon=True, name="prioridad-ia").start()
        return True


def _popen_ajeno(args, env=None, errores=None):
    """(1.8.5) Arranca un programa AJENO (Ollama) sin que herede las DLL del programa: en el .exe, PyInstaller pone
    _MEIPASS con SetDllDirectory y en el PATH, y el llama-server de Ollama cargaba de ahi msvcp140/vcruntime140 y
    las dejaba tomadas: el instalador de la siguiente version no podia borrar _internal y fallaba."""
    env = dict(os.environ if env is None else env)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        base = os.path.normcase(os.path.abspath(meipass))
        env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep)
                                      if p and not os.path.normcase(os.path.abspath(p)).startswith(base))
    kernel = None
    if meipass and os.name == "nt":
        try:
            import ctypes
            kernel = ctypes.windll.kernel32
            kernel.SetDllDirectoryW(None)            # el hijo hereda la busqueda de DLL: sin la nuestra
        except Exception:
            kernel = None
    try:
        err = subprocess.DEVNULL
        if errores:                              # (4-dic) lo que el servidor dice al fallar (o al caerse) queda escrito
            try:
                os.makedirs(os.path.dirname(errores), exist_ok=True)
                err = open(errores, "w", encoding="utf-8")
            except OSError:
                err = subprocess.DEVNULL
        # (1.9.96, la persona: «va muy trabado»; VISTO: el servidor de Gemma —8 GB— nacía de la VENTANA «por encima de
        # lo normal», como trae rutas.SIN_VENTANA, y fuera del tope de procesador) la IA ajena, por DEBAJO de lo normal
        fl = rutas.SIN_VENTANA
        if os.name == "nt" and os.environ.get("TRAILER_PRIORIDAD") != "0":
            fl = (fl & ~0x8000) | 0x4000
        p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=err, stdin=subprocess.DEVNULL,
                             creationflags=fl, env=env)
        if err is not subprocess.DEVNULL:
            err.close()
        try:                                     # (29-nov) se va con el programa al cerrarlo (apagar.todo)
            __import__("apagar").anotar(p.pid, "IA: " + os.path.basename(str(args[0])))
        except Exception:
            pass
        return p
    finally:
        if kernel is not None:
            try:
                kernel.SetDllDirectoryW(meipass)     # la nuestra de vuelta (la necesitan nuestras extensiones)
            except Exception:
                pass


def _arrancar_ollama():
    """Si Ollama esta instalado pero apagado, lo enciende (sin ventana) y espera un poco."""
    exe = _exe_ollama()
    if not exe:
        return False
    try:
        _popen_ajeno([exe, "serve"])
    except OSError:
        return False
    for _ in range(20):
        time.sleep(0.5)
        try:
            _pedir("/api/tags", timeout=1.0)
            return True
        except Exception:
            pass
    return False


# (26-nov, la persona: «usa los modelos que tengo instalado de cinecaptions») CineCaptions ya trae una IA que ve:
# Gemma 4 E4B (15 GB en la cache de Hugging Face) y un Python con torch + CUDA (motor_qwen). Si estan, el programa NO
# pide Ollama ni baja otro modelo: arranca servidor_gemma.py con ESE Python (aqui no hay torch) y le pregunta igual que
# a Ollama (misma API), asi que describir / instante / encuadre / vertical / orientacion no cambian. Va primero que
# Ollama; TRAILER_GEMMA=0 lo apaga y TRAILER_VISION_MODELO=<modelo de Ollama> fuerza el otro.
# MEDIDO (RTX 5070 Ti): carga 17 s, 9,0 GB de memoria de video, y atiende UNA pregunta a la vez (ver mapa id=analisis).
PUERTO_GEMMA = int(os.environ.get("TRAILER_GEMMA_PUERTO", "11440"))
MODELO_GEMMA = "gemma-4-e4b-it:cinecaptions"
_gemma = {"url": None, "proc": None, "probado": 0.0, "no": os.environ.get("TRAILER_GEMMA") == "0"}
# (8-dic noche, la persona: «solo usa las IAs grandes más inteligentes») La GRANDE, Gemma 4 12B, ve TODO (cada toma,
# cada cuadro y la toma de principio a fin) si está bajada y cabe en la tarjeta; si no, la E4B como antes. MEDIDO en la
# boda del 27-nov con la toma de principio a fin (6 cuadros): la E4B dio por «bien» los 48 cuadros de 8 tomas (la 033,
# borrosa entre espaldas, y la 005, sin sujeto, incluidas); la 12B marcó esas dos como malas y las otras 6 buenas.
# Va unas 2 veces más lenta (4 bits, sin grafo). TRAILER_GEMMA_GRANDE=0 vuelve a la E4B.
GRANDE_PARA_TODO = os.environ.get("TRAILER_GEMMA_GRANDE", "").strip() != "0"
NOMBRE_GRANDE = "gemma-4-12b"                    # lo que queda escrito en ia["modelo"] / ia["instantes_con"]
NOMBRE_MEDIANA = "gemma-4-e4b"                   # (25-dic, mejora 3065) y donde la grande no cabe nunca: rendimiento.ia_mediana


def _env_mejoras():
    """El servidor de la IA corre con otro Python y no lee DATOS/mejoras.json: lo que le toca le llega por variable."""
    for n in (5,):
        if os.environ.get("TRAILER_MEJORA_%d" % n) not in ("0", "1"):
            os.environ["TRAILER_MEJORA_%d" % n] = "1" if mejoras.activa(n) else "0"
    if not mejoras.activa(2557):                     # sin ella, servidor_llama guarda su memoria de trabajo como antes
        os.environ.update(TRAILER_LLAMA_MEMORIA="f16", TRAILER_LLAMA_UB="0")
    if not mejoras.activa(2559):                     # sin ella, la IA grande escribe sin acelerador
        os.environ["TRAILER_LLAMA_ACELERA"] = "0"
    if mediana():                                    # (3065) la E4B y su acelerador (60 MB) caben con menos sitio
        os.environ.setdefault("TRAILER_LLAMA_ACELERA_LIBRE", "%.1f" % (GEMMA_MEDIANA_GB + 0.3))


def url_gemma():
    """La dirección del servidor de Gemma de ESTE programa (el puerto de al lado si en el suyo hay uno ajeno)."""
    return _gemma.get("url") or "http://127.0.0.1:%d" % PUERTO_GEMMA


def solo_grande():
    """(8-dic noche, la persona: «elimina las IA pequeñas para garantizar que no las use») True si este equipo tiene
    la GRANDE (Gemma 4 12B bajada, tarjeta NVIDIA, no es un equipo liviano): entonces SOLO ella ve la imagen. Ni la
    E4B / E2B de repuesto, ni un modelo de Ollama, ni la vista ligera (la cascada). Si en ese momento no cabe en la
    tarjeta, lo suyo queda PENDIENTE y se dice; no lo mira una chica. TRAILER_GEMMA_GRANDE=0 lo apaga.
    (25-dic, mejora 3066) Si no cabe NUNCA (10 u 11 GB) no la tiene, aunque esté en el disco: se esperaba a una IA que no iba a
    llegar y no miraba nadie, ni la vista ligera."""
    if "solo" not in _gemma:
        import rendimiento
        _gemma["solo"] = bool(GRANDE_PARA_TODO and (rendimiento.tarjeta_de_grande() or mediana()) and (gemma_12b() or gemma_gguf()))
    return _gemma["solo"]


GGUF_CARPETA = "gemma_12b_qat"                # DATOS/ia/gguf/<esta>: el .gguf del modelo y su mmproj-*.gguf (la vista)
# (18-dic) para PROBAR otra IA en GGUF con el mismo motor y las mismas preguntas (banco_ia.py correr qwen9
# TRAILER_GGUF_CARPETA=qwen35_9b): otra carpeta de DATOS/ia/gguf. Sin la variable, la de siempre
GGUF_CARPETA = os.environ.get("TRAILER_GGUF_CARPETA", "").strip() or GGUF_CARPETA


def mediana():
    """(25-dic, mejora 3065) True si en este equipo, donde la grande no cabe nunca, la que ve es la E4B en GGUF. Hace el trabajo de la
    grande con sus mismas preguntas (`grande()` también es True), pero lo que dice queda firmado con su nombre."""
    if "mediana" not in _gemma:
        try:
            import rendimiento
            _gemma["mediana"] = rendimiento.ia_mediana() and bool(gemma_gguf())
        except Exception:
            _gemma["mediana"] = False
    return _gemma["mediana"]


def gemma_gguf():
    """(8-dic noche, mejora 6, la persona: «aplica el 6») (Python, llama-server, modelo.gguf, mmproj.gguf) si la IA
    grande está en GGUF con su motor llama.cpp en DATOS/ia (gguf/gemma_12b_qat y llama_cpp/<versión>), la mejora 6
    está encendida y el equipo puede con ella; si no, None. La atiende analisis/servidor_llama.py, que habla igual que
    servidor_gemma. TRAILER_GEMMA_GGUF=0 la apaga (vuelve la de 4 bits con bitsandbytes). Solo Windows con NVIDIA."""
    if "gguf" in _gemma:
        return _gemma["gguf"]
    _gemma["gguf"] = None
    try:
        import mejoras
        import rendimiento
        chica = rendimiento.ia_mediana()
        if os.environ.get("TRAILER_GEMMA_GGUF", "").strip() == "0" or not mejoras.activa(6) or os.name != "nt" \
                or not GRANDE_PARA_TODO or (rendimiento.liviano() and not chica):
            return None
        base = os.path.join(rutas.DATOS, "ia")
        carpeta = os.path.join(base, "gguf", rendimiento.MEDIANA if chica else GGUF_CARPETA)
        ggufs = sorted(x for x in os.listdir(carpeta) if x.lower().endswith(".gguf"))
        modelo = next((x for x in ggufs if not x.lower().startswith("mmproj")), None)
        vista = next((x for x in ggufs if x.lower().startswith("mmproj")), None)
        motores = os.path.join(base, "llama_cpp")
        motor = next((os.path.join(motores, v, "llama-server.exe") for v in sorted(os.listdir(motores), reverse=True)
                      if os.path.isfile(os.path.join(motores, v, "llama-server.exe"))), None)
        py = sys.executable
        if getattr(sys, "frozen", False):            # en el .exe: el Python de las IAs (el puente es solo stdlib)
            import ia_propia
            py = ia_propia.python_torch()
        if modelo and vista and motor and py:
            _gemma["gguf"] = (py, motor, os.path.join(carpeta, modelo), os.path.join(carpeta, vista))
    except Exception:
        _gemma["gguf"] = None
    return _gemma["gguf"]


def modo_vista():
    """cascada | grande | ligera (TRAILER_VISTA lo fuerza). Con la grande en el equipo, «grande»: la vista ligera no
    decide ningún cuadro."""
    if "modo" not in _gemma:
        m = os.environ.get("TRAILER_VISTA", "").strip().lower()
        _gemma["modo"] = m if m in ("cascada", "grande", "ligera") else ("grande" if solo_grande() else "cascada")
    return _gemma["modo"]


def grande():
    """True si la IA encendida que ve las tomas es la GRANDE (Gemma 4 12B). Se pregunta una vez por servidor."""
    if _gemma.get("grande") is None and _gemma["url"]:
        try:
            _gemma["grande"] = bool(_pedir_uno("/api/version", timeout=2.0, base=_gemma["url"]).get("grande"))
        except Exception:
            return False
    return bool(_gemma["url"]) and bool(_gemma.get("grande"))


def nombre_modelo(nombre=None):
    """El nombre que se guarda con lo que vio la IA: el de la grande si es ella la que está encendida."""
    return (NOMBRE_MEDIANA if mediana() else NOMBRE_GRANDE) if grande() else (nombre or _estado["modelo"] or "")


def _grande_para_todo(log=None):
    """(Python con torch, carpeta de la 12B, carpeta de sus librerías) si la IA grande puede ver todo ahora; si no, None."""
    if not GRANDE_PARA_TODO:
        return None
    hay = gemma_12b()
    if not hay:
        return None
    py, carpeta = hay
    extra = _libs_12b(py, log)
    if extra is None:
        return None
    # (8-dic, VISTO 14:31: el vigilante reinició la 12B y «no volvió» en 0 s porque su memoria aún no se había soltado
    # —sin IA chica de repuesto, 6 tomas quedaron para la próxima vez—) recién apagado nuestro servidor, se espera
    libre = None
    while True:
        m = memoria_video()
        libre = (m[1] - m[0]) if m else None
        if libre is None or libre >= SEGUNDA_LIBRE_GB or time.time() - _gemma.get("apagado", 0.0) > SOLTAR_ESPERA_S:
            break
        time.sleep(2.0)
    if libre is not None and libre < SEGUNDA_LIBRE_GB:
        if log and _gemma.get("dicho_no_cabe") != round(libre):
            _gemma["dicho_no_cabe"] = round(libre)
            log("La IA grande (Gemma 4 12B) no cabe ahora: %.1f GB de video libres, pide %.0f (%s). Lo que le toca "
                "mirar queda PENDIENTE hasta que la tarjeta esté libre: no lo mira una IA chica."
                % (libre, SEGUNDA_LIBRE_GB, quien_ocupa()))
        return None
    return py, carpeta, extra


def gemma_cinecaptions():
    """(el Python con torch, la carpeta de Gemma 4 E4B) o None si falta algo. (1-dic) Primero lo PROPIO (DATOS/ia, lo
    que el programa baja solo: ia_propia) y despues lo de CineCaptions (motor_qwen y la cache de Hugging Face)."""
    import ia_propia
    # (6-dic, la persona: «optimiza los modelos para que sean más pequeños y no gasten tanto») Gemma 4 E2B, la CHICA,
    # en las tarjetas de menos de 20 GB si está bajada, o si es la única que hay (ia_propia.gemma_elegida,
    # rendimiento.gemma_chica; medidas en `mapa id=tiempos`). TRAILER_GEMMA_CHICA=1|0 lo fuerza;
    # TRAILER_GEMMA_MODELO=<carpeta> prueba cualquier otra
    py, snap = ia_propia.python_torch(), ia_propia.gemma_elegida()[1]
    otra = os.environ.get("TRAILER_GEMMA_MODELO", "").strip()
    if otra and os.path.isfile(os.path.join(otra, "model.safetensors")):
        snap = otra
    return (py, snap) if py and snap else None


def gemma_chica():
    """True si el servidor de Gemma encendido tiene la chica (E2B). Se pregunta una vez por servidor."""
    if _gemma.get("chica") is None and _gemma["url"]:
        try:
            _gemma["chica"] = bool(_pedir_uno("/api/version", timeout=2.0, base=_gemma["url"]).get("chica"))
        except Exception:
            return False
    return bool(_gemma.get("chica"))


def _libs_gemma(py, log=None):
    """La carpeta con Pillow para el servidor de Gemma (al motor de CineCaptions le falta, y CineCaptions no se toca):
    se instala UNA vez, con el pip de ese Python, en los datos del programa. None si no se pudo. El motor propio (DATOS/ia)
    ya trae Pillow: "" (sin carpeta extra)."""
    if __import__("ia_propia").es_propio(py):
        return ""
    libs = os.path.join(rutas.DATOS, "ia_gemma", "libs")
    if os.path.isdir(os.path.join(libs, "PIL")):
        return libs
    if log:
        log("IA local: preparando Gemma 4 de CineCaptions (una sola vez)…")
    try:
        os.makedirs(libs, exist_ok=True)
        subprocess.run([py, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-deps",
                        "--target", libs, "Pillow"], capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA)
    except (OSError, subprocess.SubprocessError):
        return None
    return libs if os.path.isdir(os.path.join(libs, "PIL")) else None


def _apagar_gemma():
    p, _gemma["proc"] = _gemma["proc"], None
    _gemma["chica"] = _gemma["grande"] = None
    if _propio["url"] == _gemma["url"]:
        _propio["url"] = None
    _gemma["url"] = None
    if p is not None:
        _gemma["apagado"] = time.time()          # (8-dic) la tarjeta tarda unos segundos en soltar: _grande_para_todo
        try:
            __import__("apagar").matar_arbol(p.pid)   # (29-nov) con su hijo, el que tiene el modelo en la tarjeta
        except Exception:
            try:
                p.kill()
            except OSError:
                pass


def _adoptar_gemma(url):
    """(31-dic) El servidor que se va a usar lo encendió OTRO programa y se apagaba con él, hasta 5 s después: lo preguntado en
    ese rato se perdía con un «error 500». Se le dice que este también lo usa. El de 4 bits no lo entiende y sigue como antes."""
    if _gemma["proc"] is None:
        try:
            _pedir_uno("/api/adoptar", {"padre": os.getpid()}, timeout=2.0, base=url)
        except Exception:
            pass


def _ya_cargada():
    """(22-dic, mejora 2557) True si el servidor de Gemma del programa ya tiene la GRANDE puesta en la tarjeta: la abrió otro
    proceso (el análisis, y la usa el juez de motor._juez_de_corrido)."""
    try:
        v = _pedir_uno("/api/version", timeout=1.0, base="http://127.0.0.1:%d" % PUERTO_GEMMA)
        return bool(str(v.get("version") or "").startswith("gemma") and v.get("grande") and v.get("cargado"))
    except Exception:
        return False


def _arrancar_gemma(log=None):
    """Enciende el servidor de Gemma 4 (si CineCaptions la tiene) y deja las preguntas yendo ahi. True si quedo."""
    if _gemma["no"]:
        return False
    # (23-dic, VISTO con varios planes en seco a la vez: con CUDA_VISIBLE_DEVICES=-1 cada uno encendía la 12B en el procesador:
    # la PC se ahogaba y cada plan esperaba 11 minutos para nada) sin ninguna tarjeta a la vista, la IA grande no se enciende
    if os.environ.get("CUDA_VISIBLE_DEVICES", "").strip() == "-1":
        return False
    try:                        # (30-nov, revision) motor.calentar_ia() podia cargar Gemma (~9 GB) en un equipo liviano
        import rendimiento      # antes de que el analisis la apagara
        if rendimiento.liviano() and not rendimiento.ia_mediana():
            _gemma["no"] = True
            return False
        ok, motivo = rendimiento.ia_grande()     # (1.9.28) IAs chicas por defecto: Gemma solo con tarjeta grande y libre
        if not ok and "libres" in motivo and mejoras.activa(2557) and _ya_cargada():
            ok = True                            # los GB que faltan son los de ella misma, que ya está puesta
        if not ok:
            antes, _gemma["motivo"] = _gemma.get("motivo"), motivo
            if log and antes != motivo:
                log("Sin IA grande (%s): ven las tomas las IAs chicas (vista ligera, caras, CLIP)." % motivo)
            return False
    except Exception:
        pass
    puerto = PUERTO_GEMMA
    url = "http://127.0.0.1:%d" % puerto
    with _candado_propio:
        if _gemma["url"]:
            return True
        if time.time() - _gemma["probado"] < 120:
            return False
        _gemma["probado"] = time.time()

        def vivo():
            try:
                return str(_pedir_uno("/api/version", timeout=1.0, base=url).get("version") or "").startswith("gemma")
            except Exception:
                return False
        # (8-dic noche, VISTO 20:43: el programa INSTALADO, abierto a la vez, tenía su Gemma 4 E4B en este puerto y el
        # armado desde el código —con la 12B bajada— la usó: «IA local para ver las tomas: Gemma 4 E4B») donde solo
        # mira la grande, un servidor ajeno con una IA chica no se usa: el propio va en el puerto de al lado
        if solo_grande() and vivo():
            try:
                chica = not _pedir_uno("/api/version", timeout=2.0, base=url).get("grande")
            except Exception:
                chica = False
            if chica:
                puerto = PUERTO_GEMMA + 7
                url = "http://127.0.0.1:%d" % puerto
                if log:
                    log("Otro programa tiene una IA chica encendida en el puerto %d: la IA grande va en el %d (aquí "
                        "solo mira la grande)." % (PUERTO_GEMMA, puerto))
        if not vivo():
            gg = gemma_gguf()
            if gg:                                   # (mejora 6) la grande en GGUF con llama.cpp: servidor_llama.py
                orden = [gg[0], rutas.codigo("servidor_llama.py"), "--puerto", str(puerto), "--motor", gg[1],
                         "--modelo", gg[2], "--mmproj", gg[3], "--padre", str(os.getpid())]
            else:
                hay = _grande_para_todo(log)
                if not hay and not solo_grande():    # sin la grande en el equipo: la E4B / E2B, como antes
                    hay = gemma_cinecaptions()
                if not hay:
                    return False
                py, snap = hay[0], hay[1]
                libs = _libs_gemma(py, log)
                if libs is None:
                    return False
                if len(hay) > 2:
                    libs = os.pathsep.join(x for x in (libs, hay[2]) if x)
                orden = [py, rutas.codigo("servidor_gemma.py"), "--puerto", str(puerto),
                         "--modelo", snap, "--libs", libs, "--padre", str(os.getpid())]
            _env_mejoras()
            try:
                _gemma["proc"] = _popen_ajeno(orden,
                                              errores=os.path.join(os.path.dirname(rutas.REGISTRO), "gemma.log"))
            except OSError:
                return False
            import atexit
            atexit.register(_apagar_gemma)
            for _ in range(60):
                time.sleep(0.5)
                if vivo() or _gemma["proc"].poll() is not None:
                    break
            if not vivo():
                _apagar_gemma()
                return False
        _adoptar_gemma(url)
        _gemma["url"] = _propio["url"] = url
        _gemma["grande"] = None                      # se le pregunta al servidor (puede venir encendido de antes)
        _sabe_partida["base"] = None                 # (2916) y si sabe recibir la pregunta partida
        return True


def _servidor_se_fue():
    """(8-dic noche) El servidor de Gemma que abrió ESTE proceso ya no existe (se cierra solo tras CIERRE_S sin
    preguntas: servidor_gemma._vigia): se olvida, para que la próxima pregunta lo abra de nuevo como la primera vez."""
    p = _gemma.get("proc")
    if p is None or p.poll() is None:
        return False
    if p.poll() == SIN_MOTOR_GGUF and _gemma.get("gguf"):
        # (9-dic) el puente de llama.cpp se despidió porque su motor no cargó el modelo (archivo dañado, tarjeta
        # llena, falta una librería): en este proceso ya no se intenta; la próxima pregunta abre la de 4 bits
        _gemma["gguf"] = None
        _gemma["gguf_fallo"] = _motivo_sin_motor()
    with _candado_propio:
        _gemma["proc"] = None
        if _propio["url"] == _gemma["url"]:
            _propio["url"] = None
        _gemma["url"] = None
        _gemma["chica"] = _gemma["grande"] = None
        _gemma["probado"] = 0.0
    _estado["modelo"], _estado["probado"] = None, 0.0
    return True


SIN_MOTOR_GGUF = 86         # = servidor_llama.SIN_MOTOR (el puente es solo stdlib y corre en otro Python: no se importa)


def _motivo_sin_motor():
    """Lo que el puente de llama.cpp dejó dicho en gemma.log al despedirse («Llama: SIN MOTOR: …»), corto."""
    try:
        with open(os.path.join(os.path.dirname(rutas.REGISTRO), "gemma.log"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4000))
            ls = [x for x in f.read().decode("utf-8", "replace").splitlines() if "SIN MOTOR" in x]
        return ls[-1].split("SIN MOTOR:", 1)[1].strip()[:300] if ls else "su motor no cargó el modelo"
    except Exception:
        return "su motor no cargó el modelo"


def modelo(log=None):
    """El modelo que ve las tomas: Gemma 4 de CineCaptions si esta; si no, el mejor de vision instalado en Ollama; o
    None (sin ninguno de los dos)."""
    _servidor_se_fue()
    if _gemma.get("gguf_fallo") and log:
        log("AVISO: la IA grande en GGUF no arrancó (%s): sigue la de 4 bits, más lenta, con las mismas preguntas."
            % _gemma.pop("gguf_fallo"))
    if _estado["modelo"]:
        return _estado["modelo"]
    with _modelo_lock:          # (6-dic) un solo hilo la elige y la enciende; los demás esperan su respuesta (antes salían
        return _modelo(log)     # con None mientras se encendía y esa toma quedaba «para la próxima vez»


def _modelo(log):
    if _estado["modelo"] or time.time() - _estado["probado"] < 60:
        return _estado["modelo"]
    _estado["probado"] = time.time()
    if os.environ.get("TRAILER_VISION_MODELO") in (None, "", MODELO_GEMMA) and _arrancar_gemma(log):
        _estado["modelo"] = MODELO_GEMMA
        if log:
            if grande() and mediana():
                log("IA local para ver las tomas: Gemma 4 E4B (la 12B no cabe en esta tarjeta; ve cada toma, cada cuadro y la toma de "
                    "principio a fin)")
            elif grande():
                log("IA local para ver las tomas: Gemma 4 12B, la GRANDE (ve cada toma, cada cuadro y la toma de "
                    "principio a fin; más lenta y más precisa que la E4B)%s" % (
                        " · en GGUF con llama.cpp" if _gemma.get("gguf") else ""))
            else:
                log("IA local para ver las tomas: Gemma 4 %s (%s)" % (
                    "E2B, la chica: la mitad de memoria de video" if gemma_chica() else "E4B",
                    __import__("ia_propia").origen((gemma_cinecaptions() or ("",))[0])))
        return _estado["modelo"]
    if solo_grande():                            # con la grande en el equipo no se cae a un modelo de Ollama
        return None
    try:
        tags = _pedir("/api/tags", timeout=1.5)
    except Exception:
        if not _arrancar_ollama():
            return None
        try:
            tags = _pedir("/api/tags", timeout=3.0)
        except Exception:
            return None
    nombres = [m.get("name") or m.get("model") for m in tags.get("models") or []]
    forzado = os.environ.get("TRAILER_VISION_MODELO")
    if forzado:
        _estado["modelo"] = forzado if forzado in nombres else None
        return _estado["modelo"]
    ven = []
    for n in nombres:
        try:
            caps = _pedir("/api/show", {"model": n}, timeout=5.0).get("capabilities") or []
        except Exception:
            caps = []
        if "vision" in caps or any(p in n.lower() for p in PREFERIDOS):
            ven.append(n)

    import re

    def orden(n):
        bajo = n.lower()
        # (18-nov) con qwen3-vl:4b y :8b instalados ganaba el 4b por orden alfabetico, y el 4b deja pasar 15 de 40
        # cuadros malos (medido): a igual familia, el de MAS parametros primero
        tam = re.search(r":(\d+(?:\.\d+)?)b", bajo)
        return (next((k for k, p in enumerate(PREFERIDOS) if p in bajo), len(PREFERIDOS)), "instruct" not in bajo,
                -float(tam.group(1)) if tam else 0.0, n)
    ven.sort(key=orden)
    try:                        # (1.9.28) sin sitio para la IA grande, de Ollama solo los chicos (4b o menos)
        import rendimiento
        if not rendimiento.ia_grande()[0]:
            def chico(n):
                t = re.search(r":(\d+(?:\.\d+)?)b", n.lower())
                return bool(t) and float(t.group(1)) <= 4.0
            ven = [n for n in ven if chico(n)]
    except Exception:
        pass
    _estado["modelo"] = ven[0] if ven else None
    if log and _estado["modelo"]:
        log("IA local para ver las tomas: %s (Ollama)" % _estado["modelo"])
    return _estado["modelo"]


def _foto(ruta, lado=None):
    """La foto, derecha (EXIF) y chica (lado_ia), en JPEG base64. (Con ffmpeg y -ss, una foto sale vacia.)"""
    lado = lado or lado_ia()
    try:
        import io
        from PIL import Image, ImageOps
        with Image.open(ruta) as im0:
            im0.draft("RGB", (lado * 2, lado * 2))
            im = ImageOps.exif_transpose(im0).convert("RGB")
        im.thumbnail((lado, lado))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=85)
        return base64.b64encode(b.getvalue()).decode()
    except Exception:
        return None


PESADOS_GPU = (("Resolve.exe", "DaVinci Resolve"), ("PureRAW", "DxO PureRAW"), ("Photoshop.exe", "Photoshop"),
               ("Adobe Premiere Pro.exe", "Premiere"), ("AfterFX.exe", "After Effects"), ("Lightroom.exe", "Lightroom"),
               ("Topaz", "Topaz"), ("CineCaptions", "CineCaptions"), ("NVIDIA Overlay", "la grabación de NVIDIA"),
               ("RawFlow", "RawFlow"), ("CineSlide", "CineSlide"), ("obs64", "OBS"), ("chrome", "Chrome"),
               ("msedge", "Edge"))
AJENO_GB = 0.4                # (4-dic) desde cuánto un programa ajeno cuenta como «la ocupa»
# (8-dic, MEDIDO en la prueba BODA-19: «la memoria de video va llena (14,4 de 15,9 GB) con DaVinci Resolve (0,9 GB)»,
# la IA a 10 s por cuadro en vez de 0,8; el contador de Windows daba 12,6 GB a dwm.exe —el escritorio— con la PC 18 h
# encendida: la fuga conocida de dwm. dwm, explorer y csrss NO contaban como ajenos (lo normal es < 1 GB) y el aviso
# culpaba a DaVinci) dwm desde DWM_FUGA_GB sí se nombra, con lo que lo arregla
DWM_FUGA_GB = 3.0
# (17-dic, mejora 2328) programas que dibujan sobre el escritorio: su contador se queda con lo compartido, como el de dwm
SOBRE_ESCRITORIO = ("la grabación de NVIDIA",)
VICIADO_MIN_GB = 1.0          # un contador viciado se nombra solo si lo que queda sin explicar llega a esto
DWM_NOMBRE = "Windows (el escritorio, dwm.exe)"
DWM_ARREGLO = ("reinicia el controlador de video con Win + Ctrl + Mayús + B (la pantalla parpadea un segundo; mejor sin "
               "nada renderizando) o reinicia la PC")


def _procesos_windows():
    """{pid: (pid del padre, nombre del .exe)} con la API de Windows (sin abrir consolas), o {}."""
    import ctypes
    from ctypes import wintypes

    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    h = k.CreateToolhelp32Snapshot(0x2, 0)
    if not h or h == wintypes.HANDLE(-1).value:
        return {}
    out = {}
    try:
        e = PE()
        e.dwSize = ctypes.sizeof(PE)
        ok = k.Process32FirstW(h, ctypes.byref(e))
        while ok:
            out[int(e.th32ProcessID)] = (int(e.th32ParentProcessID), e.szExeFile)
            ok = k.Process32NextW(h, ctypes.byref(e))
    finally:
        k.CloseHandle(h)
    return out


def _vram_por_programa(usado=None):
    """(4-dic, VISTO: el aviso decía «la memoria de video va llena… cierra los programas que usen la tarjeta» cuando 13 de
    los 14,6 GB eran de la IA del PROPIO programa, y no nombraba a NVIDIA Overlay —la grabación de NVIDIA— con 2,5 GB)
    [(nombre, GB)] de los programas AJENOS que de verdad tienen memoria de la tarjeta (contador de Windows «GPU Process
    Memory», como el Administrador de tareas), de más a menos; los procesos de este programa y sus hijos (la IA) no
    cuentan. None si Windows no lo dice."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    try:
        pdh = ctypes.WinDLL("pdh")
        q, c = wintypes.HANDLE(), wintypes.HANDLE()
        if pdh.PdhOpenQueryW(None, 0, ctypes.byref(q)):
            return None
        try:
            if pdh.PdhAddEnglishCounterW(q, r"\GPU Process Memory(*)\Dedicated Usage", 0, ctypes.byref(c)) or \
                    pdh.PdhCollectQueryData(q):
                return None

            class Item(ctypes.Structure):
                _fields_ = [("nombre", ctypes.c_wchar_p), ("estado", wintypes.DWORD), ("valor", ctypes.c_longlong)]
            tam, n = wintypes.DWORD(0), wintypes.DWORD(0)
            pdh.PdhGetFormattedCounterArrayW(c, 0x400, ctypes.byref(tam), ctypes.byref(n), None)
            if not tam.value:
                return None
            buf = (ctypes.c_byte * tam.value)()
            if pdh.PdhGetFormattedCounterArrayW(c, 0x400, ctypes.byref(tam), ctypes.byref(n), buf):
                return None
            items = ctypes.cast(buf, ctypes.POINTER(Item))
            por_pid = {}
            for k in range(n.value):
                m = re.match(r"pid_(\d+)_", items[k].nombre or "")
                if m and items[k].estado in (0, 1):
                    por_pid[int(m.group(1))] = por_pid.get(int(m.group(1)), 0) + int(items[k].valor)
        finally:
            pdh.PdhCloseQuery(q)
    except Exception:
        return None
    procs = _procesos_windows()
    # la raíz de este programa: se sube mientras el padre es el mismo .exe (la ventana que lanzó el trabajo aparte);
    # de ahí, todos sus descendientes (el servidor de Gemma, el motor de CLIP, el oído), aunque los arrancara la ventana
    raiz, yo = os.getpid(), os.path.basename(sys.executable).lower()
    for _ in range(4):
        padre = procs.get(raiz, (0, ""))[0]
        if padre in procs and procs[padre][1].lower() == yo:
            raiz = padre
        else:
            break
    propios = {raiz, os.getpid()}
    # (17-dic, mejora 2328) DaVinci lo abre este programa (rutas.abrir_resolve) y quedaba de «hijo»: sus 12 GB contaban
    # como nuestros y el aviso culpaba a otro («la grabación de NVIDIA la ocupa» con DaVinci recién renderizado)
    davinci_ajeno = mejoras.activa(2328)
    for _ in range(5):                           # hijos, nietos...
        propios |= {pid for pid, (padre, _n) in procs.items()
                    if padre in propios and not (davinci_ajeno and _n.lower() == "resolve.exe")}
    sumas = {}
    escritorio = 0.0                             # (mejora 2328) lo de dwm, explorer y csrss: también ocupa la tarjeta
    propio = sum(b for pid, b in por_pid.items() if pid in propios) / 2.0 ** 30
    for pid, b in por_pid.items():
        if pid in propios or pid not in procs:
            continue
        exe = procs[pid][1]
        if exe.lower() == "dwm.exe" and b / 2.0 ** 30 >= DWM_FUGA_GB:
            sumas[DWM_NOMBRE] = sumas.get(DWM_NOMBRE, 0) + b / 2.0 ** 30
            continue
        if exe.lower() in ("dwm.exe", "explorer.exe", "csrss.exe"):
            escritorio += b / 2.0 ** 30
            continue
        nombre = next((amable for clave, amable in PESADOS_GPU if clave.lower() in exe.lower()),
                      re.sub(r"\.exe$", "", exe, flags=re.I))
        sumas[nombre] = sumas.get(nombre, 0) + b / 2.0 ** 30
    if usado is not None and mejoras.activa(2328):
        # (17-dic, MEDIDO: Windows daba a «NVIDIA Overlay» 13,2 GB dedicados —y a dwm 32— con la tarjeta ENTERA en 1,6 de
        # 15,9 GB según nvidia-smi; en TODOS los armados del 16-dic el aviso del render decía «cierra la grabación de NVIDIA
        # (13,2 GB)» y la revisión con IA «la grabación de NVIDIA la ocupa» aunque la tenía DaVinci) el contador de un
        # programa que dibuja sobre el escritorio se queda con lo que alguna vez compartió, como el de dwm. El que dice más
        # de lo que hay ocupado (sin lo nuestro) no es creíble: se le deja, a lo sumo, lo que no explican los demás
        cabe = max(0.0, float(usado) - propio)
        esc = escritorio if escritorio <= cabe + 0.5 else 0.0
        viciados = [k for k, v in sumas.items() if k != DWM_NOMBRE and v > cabe + 0.5]
        if sum(v for k, v in sumas.items() if k != DWM_NOMBRE) + esc > cabe + 0.5:
            # entre todos dicen más de lo que hay: el sospechoso es el que dibuja sobre el escritorio (con DaVinci
            # renderizado, 12 GB de verdad + 13,2 del contador viciado de la grabación de NVIDIA)
            viciados += [k for k in sumas if k in SOBRE_ESCRITORIO and k not in viciados]
        if viciados:
            creible = sum(v for k, v in sumas.items() if k != DWM_NOMBRE and k not in viciados)
            resto = max(0.0, cabe - creible - esc) / len(viciados)
            for k in viciados:
                if resto < VICIADO_MIN_GB:       # lo que queda sin explicar es poco: no se culpa a nadie
                    del sumas[k]
                else:
                    sumas[k] = min(sumas[k], resto)
    if usado is not None and DWM_NOMBRE in sumas:
        # (8-dic noche, MEDIDO: Windows daba a dwm.exe 14,0 GB «dedicados» con la tarjeta en 1,2 de 15,9 GB según
        # nvidia-smi y la IA grande cargada y contestando a su ritmo: el programa creyó que «no cabía», dejó la revisión
        # cuadro por cuadro «para la próxima vez» DOS veces y la tercera se fue a la vista ligera) el contador de dwm se
        # queda con lo que alguna vez tuvo: no puede tener más que lo ocupado de verdad sin lo nuestro ni lo de los demás
        cabe = max(0.0, float(usado) - propio - sum(v for k, v in sumas.items() if k != DWM_NOMBRE))
        if sumas[DWM_NOMBRE] > cabe + 0.5:
            sumas[DWM_NOMBRE] = cabe
        if sumas[DWM_NOMBRE] < DWM_FUGA_GB:
            del sumas[DWM_NOMBRE]
    return sorted(((k, v) for k, v in sumas.items() if v >= AJENO_GB), key=lambda kv: -kv[1])


def memoria_video():
    """(usados_GB, total_GB, [programas pesados abiertos]) o None si no hay nvidia-smi. (18-nov, medido) con la memoria
    de video llena (15,7 de 16,3 GB: DaVinci + DxO PureRAW + el modelo) la revision cuadro por cuadro iba a 3,1 s por
    cuadro con la GPU al 12 %, y en_gpu() decia que si (el modelo figura entero pero Windows lo intercambia)."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, errors="replace", timeout=10, creationflags=rutas.SIN_VENTANA)
        usado, total = [float(x) / 1024.0 for x in r.stdout.strip().splitlines()[0].split(",")]
    except Exception:
        return None
    abiertos = []
    ajenos = _vram_por_programa(usado)           # (4-dic) quién la tiene DE VERDAD, sin contar la IA de este programa
    _vram["ajenos"] = ajenos
    if ajenos is not None:
        return usado, total, ["%s (%s GB)" % (n, ("%.1f" % gb).replace(".", ",")) for n, gb in ajenos]
    try:
        t = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace", timeout=10,
                           creationflags=rutas.SIN_VENTANA).stdout.lower() if os.name == "nt" else ""
        abiertos = [nombre for clave, nombre in PESADOS_GPU[:8] if clave.lower() in t]
    except Exception:
        pass
    return usado, total, abiertos


_vram = {"ajenos": None}         # lo último que dijo Windows: [(programa ajeno, GB)] o None


def quien_ocupa():
    """«DxO PureRAW la ocupa» / «DaVinci Resolve y DxO PureRAW la ocupan» / «otro programa la ocupa». (4-dic, VISTO en
    una prueba: decia «DaVinci la ocupa» con DaVinci cerrado y DxO PureRAW llenando la tarjeta)"""
    m = memoria_video()
    abiertos = m[2] if m else []
    if not abiertos:
        return "otro programa la ocupa"
    return "%s la %s" % (" y ".join(abiertos), "ocupan" if len(abiertos) > 1 else "ocupa")


ESPERA_TARJETA_S = 600           # (mejora 2523) lo más que la IA grande espera a que la tarjeta tenga sitio
ESPERA_TARJETA_PASO_S = 10       # cada cuánto vuelve a mirar


def esperar_tarjeta(log=None, tope_s=None):
    """(22-dic, mejora 2523; VISTO en el registro del 21-dic, XV 13-dic: 18:03 «Sin IA grande (solo 9.2 GB de video
    libres…)» —le faltaban 0,8 GB con Retouch4me trabajando—, los videos de 30 y 45 min se planearon con las IA chicas y
    la IA grande vio las 39 tomas 20 min después, ya armados: el minuto 28 salió con la fogata desenfocada y la cámara al
    piso) Antes de que la IA grande mire las tomas: si la tarjeta no tiene sitio, ESPERA (mira cada 10 s, hasta
    ESPERA_TARJETA_S o TRAILER_ESPERA_TARJETA_S) diciendo quién la ocupa; si no se libera, lo avisa bien claro y siguen
    las IA chicas. True si hay sitio. Nunca en el hilo de la ventana (duerme)."""
    try:
        import rendimiento
        ok, motivo = rendimiento.ia_grande()
        if ok or _gemma["no"] or "libres" not in motivo or not mejoras.activa(2523):
            return ok
        if _gemma.get("url"):
            return True                          # ya está encendida: buena parte de lo ocupado es ella
        tope = float(os.environ.get("TRAILER_ESPERA_TARJETA_S") or ESPERA_TARJETA_S) if tope_s is None else float(tope_s)
    except Exception:
        return True
    t0, dicho = time.time(), 0.0
    while time.time() - t0 < tope:
        if log and time.time() - dicho >= 120:
            dicho = time.time()
            log("La IA grande espera a la tarjeta de video (%s; %s): hasta %d min más. Para que mire las tomas ya, "
                "cierra ese programa." % (motivo, quien_ocupa(), max(1, int(round((tope - (dicho - t0)) / 60.0)))))
        rutas.revisar_parada()
        time.sleep(max(0.2, min(ESPERA_TARJETA_PASO_S, tope - (time.time() - t0))))
        ok, motivo = rendimiento.ia_grande()
        if ok:
            _gemma["motivo"] = None
            if log:
                log("La tarjeta de video ya tiene sitio (esperó %d s): la IA grande mira las tomas." % (time.time() - t0))
            return True
    if log:
        log("Aviso: la tarjeta de video no se liberó en %d min (%s; %s): las tomas las ven solo las IA chicas y es más "
            "fácil que se cuele una toma mala. Para la revisión completa, cierra ese programa y vuelve a armar." % (
                max(1, int(round(tope / 60.0))), motivo, quien_ocupa()))
    return False


def aviso_memoria(log, s_por_cuadro=None):
    """Si la memoria de video va llena (o la IA fue lenta), lo dice claro con los programas que la ocupan."""
    m = memoria_video()
    if not m:
        return
    usado, total, abiertos = m
    lento = s_por_cuadro is not None and s_por_cuadro > 1.5
    if _vram["ajenos"] is not None and not abiertos:
        return                                   # (4-dic) la llena la IA de este programa: cerrar algo no ayuda
    if usado / max(0.1, total) > 0.85 or lento:
        dwm = [x for x in abiertos if x.startswith(DWM_NOMBRE)]
        cerrar = [x for x in abiertos if not x.startswith(DWM_NOMBRE)]
        if dwm:                                  # (8-dic) la fuga de dwm no se arregla cerrando programas
            log("AVISO: la memoria de video va %s (%.1f de %.1f GB): %s la retiene%s. Para ir rápido, %s%s." % (
                "llena" if usado / max(0.1, total) > 0.85 else "justa", usado, total, dwm[0],
                " y la IA local va varias veces más lenta (%.1f s por cuadro; con la GPU libre, 0,8)" % s_por_cuadro
                if lento else "", DWM_ARREGLO, (" y cierra " + " y ".join(cerrar)) if cerrar else ""))
            return
        log("AVISO: la memoria de video va %s (%.1f de %.1f GB)%s: la IA local va varias veces más lenta%s. Para ir "
            "rápido, cierra %s antes de pulsar ▶." % (
                "llena" if usado / max(0.1, total) > 0.85 else "justa", usado, total,
                " con %s %s" % (" y ".join(abiertos), "abiertos" if len(abiertos) > 1 else "abierto") if abiertos else "",
                " (%.1f s por cuadro; con la GPU libre, 0,8)" % s_por_cuadro if lento else "",
                " y ".join(abiertos) if abiertos else "los programas que usen la tarjeta"))


def aviso_dwm(log):
    """(8-dic) Al empezar a armar: si el escritorio de Windows (dwm) retiene la tarjeta (fuga tras horas encendida), que
    se sepa ANTES de que la IA vaya 10 veces más lenta. True si avisó."""
    memoria_video()                              # (con lo ocupado de verdad: el contador de dwm solo, exagera)
    ajenos = _vram.get("ajenos") or []
    dwm = next((gb for n, gb in ajenos if n == DWM_NOMBRE), None)
    if dwm is None:
        return False
    log("AVISO: %s retiene %s GB de la memoria de video (pasa tras muchas horas encendida): la IA y el render van "
        "varias veces más lentos. Para ir rápido, %s." % (DWM_NOMBRE, ("%.1f" % dwm).replace(".", ","), DWM_ARREGLO))
    return True


TARJETA_LLENA = 0.92             # parte de la memoria de video ocupada desde la que Gemma ya no «cabe»
GEMMA_GB = 11.0                  # (4-dic, MEDIDO) Gemma trabajando: 9,4 GB al cargar, 11 revisando (12,2 con 8 juntas)
# (24-dic, mejora 2917; VISTO en el registro de la persona, 21, 22 y 23-dic: «9:16: la IA de vista no cabe en la tarjeta (DaVinci
# Resolve (5,2 GB) la ocupa): se encuadra con las caras», y su vertical salía sin que nadie buscara la cabeza de la festejada)
# los 11 GB son de la de antes (bitsandbytes). La de hoy, por llama.cpp con su memoria en 8 bits, reserva TODO al cargar y no
# crece: 8,51 GB con el acelerador (contador de Windows, contestando de a 4). Con DaVinci en 5,2 GB caben los dos
GEMMA_GGUF_GB = 8.6
GEMMA_MEDIANA_GB = 6.5            # (25-dic, mejora 3065) la E4B, igual: todo al cargar


def _gemma_gb():
    """Lo que ocupa trabajando la IA grande que está encendida."""
    try:
        import rendimiento
        if mediana():
            return GEMMA_MEDIANA_GB
        if mejoras.activa(2917) and rendimiento._grande_en_8bits() and grande():
            return GEMMA_GGUF_GB
    except Exception:
        pass
    return GEMMA_GB


def en_gpu(minimo=0.8):
    """¿El modelo cabe en la GPU? (cargado, con al menos `minimo` de su tamaño en la memoria de video). Con DaVinci
    abierto la GPU puede estar casi llena: el modelo queda en el procesador y cada consulta tarda 5-10 veces mas."""
    nombre = modelo()
    if not nombre:
        return False
    def parte():
        _pedir("/api/generate", {"model": nombre, "prompt": "", "keep_alive": "10m",    # que este cargado (sin imagen)
                                 "options": {"num_ctx": NUM_CTX}}, timeout=180.0)
        for m in _pedir("/api/ps", timeout=5.0).get("models") or []:
            if (m.get("name") or m.get("model")) == nombre and m.get("size"):
                return float(m.get("size_vram") or 0) / float(m["size"])
        return 0.0
    try:
        servidor_rapido(nombre)                  # (18-nov) varias preguntas a la vez de verdad, si se puede
        p = parte()
        if p < minimo:
            # (17-nov) el modelo se QUEDA como se cargo: si entro con DaVinci abierto (80 % en el procesador) sigue asi
            # aunque DaVinci ya este cerrado y la GPU libre (18 s por toma en vez de 3). Se descarga y se carga otra vez.
            _pedir("/api/generate", {"model": nombre, "prompt": "", "keep_alive": 0}, timeout=60.0)
            time.sleep(2.0)
            p = parte()
        if p < minimo and _propio["url"]:
            # con varias preguntas a la vez el modelo ocupa mas memoria de video: si asi no cabe, con el de siempre
            _pedir("/api/generate", {"model": nombre, "prompt": "", "keep_alive": 0}, timeout=60.0)
            _apagar_propio()
            _propio["no"] = True
            time.sleep(2.0)
            p = parte()
        if p >= minimo and nombre == MODELO_GEMMA:
            # (26-nov) el servidor de Gemma no sabe si Windows le esta intercambiando la memoria de video (siempre dice
            # que cabe): con la tarjeta por encima de TARJETA_LLENA (DaVinci + Gemma) va varias veces mas lenta
            # (VISTO: el 9:16 paso de 16 a 125 s). Se dice que NO cabe y cada cual hace lo suyo sin IA (caras, despues).
            # (4-dic, MEDIDO en el análisis desde cero: «La IA grande no cabe en la tarjeta (otro programa la ocupa)» con
            # 15,0 GB que eran TODOS de este programa —Gemma, el motor de CLIP y el oído, que sueltan lo suyo al
            # terminar—: la primera vista de 134 tomas se saltaba y quedaba para el armado siguiente) cuenta solo lo de
            # los programas AJENOS (Windows lo dice por proceso): no cabe si lo ajeno + Gemma pasan de TARJETA_LLENA
            m = memoria_video()
            if m and m[1]:
                ajenos = _vram.get("ajenos")
                if ajenos is not None:
                    lleno = sum(gb for _n, gb in ajenos) + _gemma_gb() > m[1] * TARJETA_LLENA
                else:
                    lleno = m[0] / m[1] > TARJETA_LLENA
                if lleno:
                    return False
        return p >= minimo
    except Exception:
        pass
    return False


def soltar_gpu(log=None):
    """(1.8.7, NUESTRA BODA: el modelo de la IA local (7,9 GB) seguia en la tarjeta mientras DaVinci renderizaba; la
    memoria de video se lleno, el de 15 min tardo el doble y el de 30 min se pego en 6 % dos veces) Descarga de la
    memoria de video los modelos cargados en Ollama (el servidor propio y el de siempre) antes de renderizar."""
    n = 0
    for base in {URL, "http://127.0.0.1:%d" % PUERTO_PROPIO, url_gemma()}:
        try:
            for m in _pedir_uno("/api/ps", timeout=3.0, base=base).get("models") or []:
                nombre = m.get("name") or m.get("model")
                if nombre:
                    _pedir_uno("/api/generate", {"model": nombre, "prompt": "", "keep_alive": 0}, timeout=60.0,
                               base=base)
                    n += 1
        except Exception:
            pass
    if n and log:
        log("Memoria de video libre para el render: %d modelo(s) de la IA local descargados." % n)
    return n


def _hay_ollama():
    if shutil.which("ollama"):
        return True
    return any(c and os.path.exists(c) for c in (
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"),
        "/Applications/Ollama.app", "/usr/local/bin/ollama", "/opt/homebrew/bin/ollama"))


def gemma_instalada():
    """(8-dic noche) Qué Gemma 4 puede ver las tomas en este equipo, SIN encender nada: «12B», «E4B», «E2B» o None.
    Mira solo lo que está en el disco y el equipo (lo mismo que decide `_arrancar_gemma`, sin abrir su servidor)."""
    if _gemma["no"] or os.environ.get("TRAILER_VISION_MODELO") not in (None, "", MODELO_GEMMA):
        return None
    try:                        # el equipo, no el momento: que la tarjeta esté ocupada AHORA (DaVinci renderizando)
        import rendimiento      # no quiere decir que la IA falte (antes Ajustes decía «falta instalarla»)
        forzado = os.environ.get("TRAILER_IA_GRANDE", "").strip()
        if forzado == "0" or (forzado != "1" and not rendimiento.ia_mediana() and (rendimiento.liviano() or (
                os.name == "nt" and rendimiento.vram_cuda_gb() < rendimiento.GRANDE_MIN_GB))):
            return None
    except Exception:
        pass
    try:
        if GRANDE_PARA_TODO and (gemma_12b() or gemma_gguf()):
            return "E4B" if mediana() else "12B"
        if gemma_cinecaptions():
            return "E2B" if gemma_chica() else "E4B"
    except Exception:
        pass
    return None


def estado():
    """(texto para Ajustes, accion: None | "modelo" | "ollama"). Para la ventana (en un hilo).
    (8-dic noche, VISTO 20:37: el programa instalado abría el servidor de Gemma 3 s después de abrirse, solo para
    pintar «Vista · Lista» en Ajustes, y ese proceso quedaba vivo mientras el programa estuviera abierto —2,4 GB de
    memoria— aunque no hubiera nada que analizar; a las 20:43 otro armado lo usó y cargó 9,5 GB en la tarjeta) la
    ventana ya NO enciende la IA para saber si está: lo mira en el disco. La IA se enciende cuando hay algo que ver."""
    cual = gemma_instalada()
    if cual:
        return ("Lista: Gemma 4 %s. Ve cada toma: iglesia, fiesta, preparativos, los momentos clave y lo que no "
                "sirve. Se enciende sola al analizar y se apaga al terminar." % {
                    "12B": "12B (la grande)", "E2B": "E2B (la chica: gasta la mitad de memoria de video)"}.get(
                        cual, cual), None)
    _estado["probado"] = 0.0
    _estado["modelo"] = None
    m = modelo()
    if m == MODELO_GEMMA:
        return ("Lista: Gemma 4 %s. Ve cada toma: iglesia, fiesta, preparativos, los momentos "
                "clave y lo que no sirve." % ("E2B (la chica: gasta la mitad de memoria de video)" if gemma_chica()
                                              else "E4B"), None)
    if m:
        return ("Lista: %s (Ollama). Ve cada toma: iglesia, fiesta, preparativos, los momentos clave y lo que no sirve."
                % m, None)
    if _hay_ollama():
        return ("Ollama está instalado pero falta el modelo que ve las tomas (%s, unos 6 GB)." % MODELO_RECOMENDADO,
                "modelo")
    return ("No instalada: sin ella se clasifica por hora y color. Con Ollama y %s el programa ve cada toma y arma mejor."
            % MODELO_RECOMENDADO, "ollama")


def instalar_modelo(log=print):
    """Baja el modelo recomendado con Ollama (una sola vez). Devuelve True si quedo."""
    try:
        _pedir("/api/tags", timeout=2.0)
    except Exception:
        if not _arrancar_ollama():
            log("No pude encender Ollama para bajar el modelo.")
            return False
    req = urllib.request.Request(URL + "/api/pull", data=json.dumps({"model": MODELO_RECOMENDADO}).encode(),
                                 headers={"Content-Type": "application/json"})
    ultimo = ""
    try:
        with urllib.request.urlopen(req, timeout=7200) as r:
            for linea in r:
                try:
                    d = json.loads(linea)
                except ValueError:
                    continue
                st = d.get("status") or ""
                if d.get("total") and d.get("completed"):
                    st += " %d%%" % (100 * d["completed"] // d["total"])
                if st and st != ultimo and (not st[-1:] == "%" or st.endswith("0%")):
                    log("Modelo de IA local: %s" % st)
                    ultimo = st
                if d.get("error"):
                    log("Modelo de IA local: %s" % d["error"])
                    return False
    except Exception as ex:
        log("No se pudo bajar el modelo de IA local: %s" % ex)
        return False
    _estado["probado"] = 0.0
    _estado["modelo"] = None
    return bool(modelo())


# (18-nov, MEDIDO con la boda: iPhone 4K HEVC, 66 cuadros, 6 a la vez) leer con la tarjeta: 0,24 -> 0,15 s por cuadro y
# deja el procesador al oido, que corre a la vez. Los cuadros salen derechos (252x448 en vertical, igual que antes: el
# cuadro baja a la memoria y ffmpeg lo gira). Si la tarjeta falla 3 veces seguidas, se vuelve al procesador.
_hw = {"fallos": 0}


# (4-dic) mientras se miden los videos el decodificador de la tarjeta va al 99 %: la primera vista que mira a la vez
# (analizar_material._VistaTemprana) saca sus cuadros con el procesador (MEDIDO: 0,112 s por cuadro, «auto» 0,118):
# describir(..., sin_tarjeta=True)
def _giro(ruta):
    """(23-dic, mejora 2776) Los grados que hay que girar esa toma para verla derecha (orientacion.para_mirar); 0 = ninguno."""
    try:
        import orientacion
        return orientacion.para_mirar(ruta)
    except Exception:
        return 0


def _cuadro(ruta, t, lado=None, sin_tarjeta=False, _antes=True):
    lado = lado or lado_ia()
    g = _giro(ruta)                              # (2776) la grabada con el celular de cabeza o acostado, derecha
    base = ["-ss", "%.2f" % max(0.0, t), "-i", ruta, "-frames:v", "1",
            "-vf", "scale=%d:%d:force_original_aspect_ratio=decrease" % (lado, lado)
            + (sys.modules["orientacion"].GIRO_FF[g] if g else ""),
            "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"]
    if _hw["fallos"] < 3 and not sin_tarjeta:
        # (4-dic, MEDIDO con 6 a la vez como en el análisis: «cuda» reserva 337 MB de la tarjeta POR ffmpeg —2,6 GB con
        # varios a la vez, justo mientras Gemma revisa: la tarjeta se desbordaba y Gemma dejaba de contestar— y no es
        # más rápido (0,118 s por cuadro; «auto» 63 MB, el procesador 0,112 s): «auto», como el resto del programa
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-hwaccel", "auto"] + base,
                           capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
        if r.returncode == 0 and r.stdout:
            _hw["fallos"] = 0
            _guardar_cuadro(ruta, t, r.stdout, lado)
            return base64.b64encode(r.stdout).decode()
        if _sin_cuadro(r) and _antes and t >= 0.6:
            # (14-dic, VISTO en la boda 14-nov: el archivo dice 73,11 s y su video acaba a los 72,67) sin cuadro que
            # codificar = se pidió después del final del video: no es culpa de la tarjeta (contaba para apagarla tras
            # 3) y el cuadro sale medio segundo antes
            return _cuadro(ruta, t - 0.6, lado, sin_tarjeta, _antes=False)
        if not _sin_cuadro(r):
            _hw["fallos"] += 1
    # (5-dic) con el procesador, 2 hilos por ffmpeg: varios a la vez decodificando 4K con TODOS los núcleos cada uno
    # dejaban el procesador al 100 % y Windows trabado
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "2"] + base,
                       capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
    if r.returncode == 0 and r.stdout:
        _guardar_cuadro(ruta, t, r.stdout, lado)
        return base64.b64encode(r.stdout).decode()
    if _sin_cuadro(r) and _antes and t >= 0.6:
        return _cuadro(ruta, t - 0.6, lado, True, _antes=False)
    return None


def _sin_cuadro(r):
    """ffmpeg terminó sin un solo cuadro (pedido después del final del video): sale bien sin nada, o el codificador no
    llega a abrirse («Error while opening encoder»)."""
    err = (r.stderr or b"").decode("utf-8", "replace")
    return not r.stdout and (r.returncode == 0 or "opening encoder" in err)


# (1.8.2, la persona: «aplica todo») los cuadros que ya se sacaron para la IA (cada 3 s de cada toma, 448 px) quedan
# guardados: al armar, la revision del color de cada plano (color_guardia) los usa en vez de volver a abrir el video
# (en 4K, 0,4-1,7 s por cuadro). Uno por segundo y decimo; ~30 KB cada uno.
CARPETA_CUADROS = os.path.join(rutas.ANALISIS, "cuadros")
_listas = {}


def _dir_cuadros(ruta):
    try:
        tam = os.path.getsize(ruta)
    except OSError:
        return None
    nombre = re.sub(r"[^\w\- ()]", "_", os.path.basename(ruta))
    g = _giro(ruta)                              # (2776) los cuadros enderezados, aparte: no se mezclan con los de antes
    return os.path.join(CARPETA_CUADROS, "%s_%d%s" % (nombre, tam, "g%d" % g if g else ""))


def _guardar_cuadro(ruta, t, jpg, lado=LADO_CHICO):
    d = _dir_cuadros(ruta)
    if not d:
        return
    try:
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "%07.1f.jpg" % max(0.0, t))
        if not os.path.exists(p):
            if lado > LADO_CHICO:                 # (2550) al disco sigue yendo el chico (~30 KB): son miles por evento
                jpg = _achicar(jpg)
            with open(p + ".tmp", "wb") as f:
                f.write(jpg)
            os.replace(p + ".tmp", p)
            _listas.pop(d, None)
    except OSError:
        pass


def _achicar(jpg):
    """El JPEG a LADO_CHICO."""
    try:
        import io
        from PIL import Image
        with Image.open(io.BytesIO(jpg)) as im0:
            im0.draft("RGB", (LADO_CHICO, LADO_CHICO))
            im = im0.convert("RGB")
        im.thumbnail((LADO_CHICO, LADO_CHICO))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=88)
        return b.getvalue()
    except Exception:
        return jpg


def cuadro_guardado(ruta, t, tolerancia=1.6, derecho=False):
    """La ruta del cuadro guardado mas cercano a ese segundo (a menos de `tolerancia`), o None. derecho (2776): solo si está
    guardado como se ve en el video; sin él (para el color da igual) vale el que haya."""
    d = _dir_cuadros(ruta)
    if not d:
        return None
    if not os.path.isdir(d):
        crudo = re.sub(r"g(90|180|270)$", "", d)
        d = None if derecho else next((x for x in (crudo, crudo + "g180", crudo + "g270", crudo + "g90")
                                       if os.path.isdir(x)), None)
        if not d:
            return None
    if d not in _listas:
        try:
            _listas[d] = sorted(float(f[:-4]) for f in os.listdir(d) if f.endswith(".jpg"))
        except (OSError, ValueError):
            return None
    tiempos = _listas[d]
    if not tiempos:
        return None
    mejor = min(tiempos, key=lambda x: abs(x - t))
    return os.path.join(d, "%07.1f.jpg" % mejor) if abs(mejor - t) <= tolerancia else None


INSTANTES_V = 6               # 6 (17-nov): «sonrisa» y estorbo mas estricto (marcaba 328 de 1368; la mitad eran buenas). 2: equipo de filmacion; 3: solo el equipo que TAPA la imagen; 4: ver abajo; 5: tambien
#                               el «estorbo» (un hombro o una espalda pegados al lente, desenfocados, tapando un costado:
#                               la cara de la señora del microfono se veia y pasaba) y las etiquetas solo de momentos clave
# (4) La persona (16-nov), viendo el de 1 min: «hay tomas que no se ve nada, apuntan al techo... hay tomas que no apuntan a
# nada»; «la regla es simple: si sale un humano debe verse la cara, y si sale sin cabeza o algo raro, descartar». Con 3
# cuadros por toma no alcanzaba (una toma de 104 s grabada de cabeza contra el techo salio como «decoracion floral»): ahora
# TODAS las tomas, un cuadro cada 3 s, y a cada uno se le pregunta hacia donde apunta la camara, si esta de cabeza, si se
# ve la cara de alguien y si la persona sale sin cabeza (solo cuerpo, torso, ropa o de espaldas). Lo que falla queda fuera
# del montaje en ese tramo (build_trailers.vista) y, si falla la mayor parte de la toma, la toma entera.
INSTANTES_CADA_S = 3.0        # un cuadro cada tanto (un plano del armado dura 1-3 s)
INSTANTES_DESDE_S = 0.0       # todas las tomas (las cortas, al menos un cuadro)
INSTANTES_MAX = 200           # cuadros como mucho por toma (mas de 10 min: el paso crece)
APUNTA = ("personas", "detalle", "techo", "piso", "pared", "tapado", "equipo", "nada")
APUNTA_BIEN = ("personas", "detalle")
MOTIVOS = {"techo": "apunta al techo", "piso": "apunta al piso", "pared": "apunta a una pared", "tapado": "algo tapa",
           "equipo": "la camara tapa", "nada": "no se ve nada", "de_cabeza": "de cabeza o ladeada", "al_reves": "TOMA AL REVÉS (girada en el video)",
           "estorbo": "algo pegado al lente tapa un costado",
           "sin_cabeza": "gente de espaldas o sin cabeza",         # (22-dic) desde la 2555 casi todos son de espaldas
           "sin_cara": "no se ve ninguna cara",
           "texto_encima": "marca de agua, logo o pantalla"}       # (8-dic, mejora 44)
# en cada cuadro solo interesan los momentos clave (para saber EN QUE SEGUNDO estan): la lista entera de etiquetas hacia
# la respuesta larga y lenta («vestido, traje, zapatos» en casi todos)
MOMENTOS_CLAVE = ("beso", "anillos", "votos", "primer_baile", "pastel", "brindis", "entrada", "lagrimas", "risas", "baile")
# (17-dic, mejora 2337, la persona: «sigue puliendo los análisis y metadatos y clasificación») La lista de arriba es la
# misma para TODOS los eventos y la 12B elige de ella aunque no pase: en la XV del 13-dic marcó «votos» en 245 cuadros
# (invitados sentados en la ceremonia del jardín; VISTO en la hoja de cuadros) y «primer_baile» a la festejada
# caminando por el pasillo; luego salían «votos» en las etiquetas, en DaVinci y hasta un SFX «(votos)» en el de 15 min.
# Los momentos que solo existen en ciertos eventos (primer_baile = el vals de la XV; los anillos, también de los
# padrinos de anillo de la XV):
INSTANTE_SOLO = {"votos": ("boda",), "anillos": ("boda", "xv"), "primer_baile": ("boda", "xv")}


def instante_vale(clave, tipo):
    """¿Ese momento clave del cuadro por cuadro puede pasar en ese tipo de evento? Sin tipo conocido: sí."""
    solo = INSTANTE_SOLO.get(str(clave))
    t = str(tipo or "").lower()
    return not solo or not t or t in solo


def instantes_del_evento(inst, tipo):
    """(mejora 2337) (copia de ia["instantes"] sin los momentos que no existen en ese evento, cuántos quitó). Lo
    guardado no se toca: si el tipo de evento cambia, vuelven."""
    if not tipo or str(tipo).lower() == "boda":
        return inst, 0
    out, quitados = [], 0
    for x in inst or []:
        if isinstance(x, (list, tuple)) and len(x) > 1 and x[1]:
            et = [e for e in x[1] if instante_vale(e, tipo)]
            if len(et) != len(x[1]):
                quitados += len(x[1]) - len(et)
                x = [x[0], et] + list(x[2:])
        out.append(x)
    return out, quitados


# (24-dic, mejora 2910; quedaba pendiente «el beso de un cuadro suelto en una boda») La 12B llama «beso» a casi cualquier
# abrazo. MEDIDO a ojo: de los 126 cuadros con «beso» de 12 eventos, 10 lo eran, 6 casi, y 110 no (el baile pegado de la
# mamá, los abuelos bendiciendo, la familia posando junta), y con él el armado los tomaba por el momento más tierno. Solo
# cuenta si otro lo sostiene: el momento clave de la toma o lo que se dijo de ella, CLIP / SigLIP o X-CLIP a esa hora.
# Quedan 14: 7 de los 10 de verdad, 2 casi y 5 falsos. «lagrimas» NO se toca: medida igual, acierta la mitad de las veces
# (26 cuadros) y ninguna otra IA las ve: con testigo se perderían las de verdad.
BESO_DICHO = re.compile(r"\bbes(o|a|á|e|ó)", re.I)
BESO_CERCA_S = 4.0            # el testigo, a lo más a estos segundos del cuadro
BESO_SEGURO = 0.5


def beso_con_testigo(it, seg):
    """¿Alguien más que la 12B vio un beso en esa toma, cerca de ese segundo?"""
    ia, t, acc = it.get("ia") or {}, it.get("ia_tomas") or {}, it.get("acciones")
    det = ia.get("detalle") if isinstance(ia.get("detalle"), dict) else {}
    if det.get("clave") == "beso" or BESO_DICHO.search("%s %s" % (det.get("que_pasa") or "", ia.get("escena") or "")):
        return True
    for c in list(t.get("clave") or ()) + list((acc if isinstance(acc, dict) else {}).get("top") or ()):
        try:                                     # (len 4 = lo marcó la 12B con este mismo cuadro: no es otro testigo)
            if len(c) == 3 and str(c[1]) == "beso" and float(c[2]) >= BESO_SEGURO \
                    and abs(float(c[0]) - float(seg)) <= BESO_CERCA_S:
                return True
        except (TypeError, ValueError):
            pass
    return False


def besos_con_testigo(inst, it):
    """(copia de ia["instantes"] sin los «beso» que nadie más sostiene, cuántos quitó). Lo guardado no se toca."""
    out, quitados = [], 0
    for x in inst or []:
        if isinstance(x, (list, tuple)) and len(x) > 1 and x[1] and "beso" in x[1] and not beso_con_testigo(it, x[0]):
            x = [x[0], [e for e in x[1] if e != "beso"]] + list(x[2:])
            quitados += 1
        out.append(x)
    return out, quitados


PROMPT_INSTANTE = (
    "Cuadro de un video de un evento (boda, quinceañera o bautizo). Mira hacia DÓNDE apunta la cámara y a la gente. "
    "Responde SOLO un JSON con:\n"
    "\"apunta\": \"personas\" si se ve a gente del evento, \"detalle\" si es un detalle bonito y claro SIN personas "
    "(anillos, flores, pastel, vestido colgado, mesa decorada, fachada, paisaje), \"techo\" si apunta al techo, lámparas, "
    "vigas o al cielo, \"piso\" si apunta al suelo, \"pared\" si es una pared o una esquina sin nada, \"tapado\" si un "
    "brazo, una espalda, una cabeza o un objeto pegado al lente tapa buena parte de la imagen, \"equipo\" si una cámara, "
    "flash o celular pegado al lente tapa la imagen o se ve la pantalla de una cámara, \"nada\" si no se entiende qué es;\n"
    "\"de_cabeza\": true si la imagen está de cabeza o muy ladeada (más de 30 grados);\n"
    "\"cara\": true si se ve con claridad la CARA de al menos una persona (de frente o de perfil, con la cabeza entera "
    "dentro del cuadro); false si no hay caras o solo se ven nucas, espaldas o caras tapadas o borrosas;\n"
    "\"sin_cabeza\": true si la persona principal sale SIN CABEZA (el cuadro le corta la cabeza) o solo se ve su "
    "cuerpo, torso, brazos, piernas o ropa de cerca, o se ve de espaldas; si no, false;\n"
    "\"estorbo\": true SOLO si algo PEGADO a la cámara (un hombro, una espalda, una cabeza, un brazo, ropa, una silla, "
    "un arreglo) sale BORROSO, desenfocado, y tapa una tercera parte o más de la imagen o a la persona principal; "
    "false si la imagen está limpia. Gente nítida que forma parte de la escena (invitados de pie, alguien que pasa, "
    "la maquillista trabajando, personas en primer plano bien enfocadas) NO es estorbo: false. Ante la duda, false;\n"
    "\"sonrie\": true si la persona principal se ve con claridad SONRIENDO o riendo; si no, false;\n"
    # (8-dic, mejora 44) marcas de agua, logos y pantallas: no son del evento a la vista
    "\"texto_encima\": true SOLO si la imagen trae letras o logos SOBREPUESTOS que no son parte del lugar (marca de "
    "agua de una app como TikTok o CapCut, fecha u hora impresa, subtítulos, logo de un canal) o si casi toda la "
    "imagen es una PANTALLA (celular, televisor, proyector). Letreros, nombres o adornos con letras del propio lugar "
    "NO cuentan: false. Ante la duda, false;\n"
    "\"etiquetas\": SOLO los momentos de esta lista que estén pasando en el cuadro (si ninguno, []): %s."
    % ", ".join(MOMENTOS_CLAVE))
# respuesta cerrada (Ollama: «structured outputs»): sin palabras inventadas y sin texto de mas (va mas rapido)
FORMATO_INSTANTE = {"type": "object", "properties": {
    "apunta": {"type": "string", "enum": list(APUNTA)}, "de_cabeza": {"type": "boolean"},
    "cara": {"type": "boolean"}, "sin_cabeza": {"type": "boolean"}, "estorbo": {"type": "boolean"},
    "sonrie": {"type": "boolean"}, "texto_encima": {"type": "boolean"},
    "etiquetas": {"type": "array", "items": {"type": "string", "enum": list(MOMENTOS_CLAVE)}}},
    "required": ["apunta", "de_cabeza", "cara", "sin_cabeza", "estorbo", "sonrie", "texto_encima", "etiquetas"]}


# (22-dic, mejora 2555; la persona: «mejora las IA de análisis más profundo para que no se les pase») LA PREGUNTA DE
# EDITOR, cuadro por cuadro: primero escribe qué VE y le pone NOTA; con 4 o menos dice qué lo echa a perder y con 5 o más,
# los momentos y la sonrisa (la gramática se cierra ahí: tarda lo mismo). MEDIDO en 211 cuadros de la XV 19-dic mirados a
# ojo (78 buenos y 133 malos), a 1072 px: la de siempre tira 7 buenos y se le pasan 57 malos; esta, 6 y 33. Y acierta más
# en los momentos: ya no ve «beso» en un abrazo ni «primer_baile» en quien posa bajo un arco. Con la raya en 6 tiraría 11 y
# se le pasarían 18: esos 5 buenos cuestan más que lo que caza, porque al armar el juez vuelve a mirar cada plano. No
# compensó leer la nota con decimales (las probabilidades de cada cifra): el doble de lento por 3 puntos.
# Solo la contesta la grande en GGUF (es con quien se midió) y solo los cuadros de video: ni el dron ni las fotos, que
# siguen con la de siempre. Lo YA analizado no se vuelve a mirar: INSTANTES_V no cambia y las dos respuestas se guardan igual.
# No tocar la pregunta sin volver a medirla.
INSTANTE_NOTA_MALA = 4
INSTANTE_DEFECTO = {"espaldas": "sin_cabeza", "sin_cabeza": "sin_cabeza", "tapado": "tapado", "oscuro": "nada",
                    "borroso": "nada", "de_cabeza": "de_cabeza", "texto_encima": "texto_encima", "vacio": "nada"}
PROMPT_INSTANTE_EDITOR = (
    "Eres el editor de un video PROFESIONAL de boda o de XV años. Esta imagen es un cuadro del material grabado. Contesta "
    "lo que VES, sin suponer. Responde SOLO un JSON con estos campos, en este orden:\n"
    "\"ve\": qué se ve, en 4 a 10 palabras: quién o qué es lo principal y si se le ve la cara, está de espaldas o algo lo "
    "tapa;\n" + PROMPT_INSTANTE[PROMPT_INSTANTE.index('"apunta":'):PROMPT_INSTANTE.index('"de_cabeza":')] +
    "\"cara\": true si a la persona principal (o a alguien importante) se le ve la CARA, de frente o de perfil, con la "
    "cabeza entera dentro del cuadro; false si no hay caras o solo se ven nucas, espaldas o caras tapadas o borrosas;\n"
    "\"nota\": del 1 al 10, qué tan bueno es el cuadro para el video: 10 = hermoso, se ve la emoción y la cara; 7 = bueno; "
    "5 = pasa; 4 o menos = un editor lo quitaría. Un lugar, un adorno o un detalle bonito y bien encuadrado, sin gente, "
    "también es bueno;\n"
    "Si la nota es 4 o menos, \"defecto\": lo que lo echa a perder: \"espaldas\" (la persona principal da la espalda), "
    "\"sin_cabeza\" (el cuadro le corta la cabeza o solo se ve su cuerpo o su ropa), \"tapado\" (algo o alguien pegado a la "
    "cámara tapa), \"oscuro\", \"borroso\" (desenfocado o barrido), \"de_cabeza\" (la imagen está de cabeza o muy ladeada), "
    "\"texto_encima\" (marca de agua, logo de una app o la pantalla de un aparato) o \"vacio\" (no hay nada que mirar).\n"
    "Si la nota es 5 o más: \"sonrie\": true si la persona principal se ve con claridad SONRIENDO o riendo; \"etiquetas\": "
    "SOLO los momentos de esta lista que estén pasando en el cuadro (si ninguno, []): %s." % ", ".join(MOMENTOS_CLAVE))
_EDITOR_ANTES = {"ve": {"type": "string", "maxLength": 80}, "apunta": {"type": "string", "enum": list(APUNTA)},
                 "cara": {"type": "boolean"}}
_EDITOR_PIDE = ["ve", "apunta", "cara", "nota"]
_EDITOR_ETIQUETAS = {"type": "array", "items": {"type": "string", "enum": list(MOMENTOS_CLAVE)}}
FORMATO_INSTANTE_EDITOR = {"type": "object", "properties": dict(
    _EDITOR_ANTES, nota={"type": "integer"}, defecto={"type": "string", "enum": list(INSTANTE_DEFECTO)},
    sonrie={"type": "boolean"}, etiquetas=_EDITOR_ETIQUETAS), "required": _EDITOR_PIDE}
FORMATO_INSTANTE_EDITOR_CORTO = {"anyOf": [
    {"type": "object", "properties": dict(_EDITOR_ANTES, nota={"enum": list(range(INSTANTE_NOTA_MALA + 1, 11))},
                                          sonrie={"type": "boolean"}, etiquetas=dict(_EDITOR_ETIQUETAS, maxItems=4)),
     "required": _EDITOR_PIDE + ["sonrie", "etiquetas"]},
    {"type": "object", "properties": dict(_EDITOR_ANTES, nota={"enum": list(range(1, INSTANTE_NOTA_MALA + 1))},
                                          defecto={"type": "string", "enum": list(INSTANTE_DEFECTO)}),
     "required": _EDITOR_PIDE + ["defecto"]}]}


def _pregunta_editor():
    return mejoras.activa(2555) and not mejoras.activa(17) and grande() and bool(gemma_gguf())


def motivo_cuadro(d):
    """'' si el cuadro sirve; si no, la razon (una clave de MOTIVOS). La regla de la persona: si sale gente, se le tiene
    que ver la cara; sin cabeza, solo cuerpo, de espaldas o algo raro, fuera."""
    apunta = str(d.get("apunta") or "nada").strip().lower()
    if apunta not in APUNTA_BIEN:
        return apunta if apunta in APUNTA else "nada"
    if "nota" in d:                          # (22-dic, mejora 2555) contestó la pregunta de editor: manda la nota
        return "" if int(d["nota"]) > INSTANTE_NOTA_MALA else INSTANTE_DEFECTO.get(str(d.get("defecto")), "nada")
    if _si(d.get("de_cabeza")):
        return "de_cabeza"
    if _si(d.get("texto_encima")):           # (8-dic, mejora 44) marca de agua, logo o pantalla: fuera
        return "texto_encima"
    if _si(d.get("estorbo")):
        return "estorbo"
    if apunta == "personas":
        if _si(d.get("sin_cabeza")):
            return "sin_cabeza"
        if not _si(d.get("cara")):
            return "sin_cara"
    return ""


# (6-dic, VISTO en el primer baile de la boda 14-nov: el novio de espaldas y la novia de frente, riendo, cerca de la
# cámara = «sin cabeza» para la IA, y el baile entero quedaba fuera) Un «sin cabeza» no vale si el detector de caras
# encuentra una cara GRANDE y segura. MEDIDO en los 24 «sin cabeza» de esa boda: los 2 buenos tienen una cara de 0,28 y
# 0,48 del alto del cuadro; los 22 malos, ninguna o de 0,05-0,12 (el DJ al fondo). Lo que la IA contesta ahí en «cara» y
# «sonrie» NO sirve para esto (dijo cara y sonrisa en 8 cuadros de piernas y letreros).
CARA_CLARA_ALTO, CARA_CLARA_CONF = 0.18, 0.8


def _cara_clara(img):
    """El cuadro (jpg en base64) tiene una cara grande y segura (caras.detectar). False si no se puede mirar."""
    try:
        import io as _io
        import base64 as _b64
        import numpy as np
        from PIL import Image
        import caras
        a = np.asarray(Image.open(_io.BytesIO(_b64.b64decode(img))).convert("RGB"))
        alto = float(a.shape[0])
        return any(c[3] / alto >= CARA_CLARA_ALTO and c[5] >= CARA_CLARA_CONF for c in caras.detectar(a, alto_min=0.02))
    except Exception:
        return False


# (8-dic noche, mejora 17; MEDIDO con el banco: la IA grande tarda 172 ms por palabra escrita y el JSON de un cuadro
# son ~79 pasos —13 s por lote—) la MISMA pregunta, pero la respuesta en UNA línea de 8 valores separados por comas en
# vez del JSON con los nombres de cada campo: ~20 pasos. Solo con la grande (la E4B escribe con su grafo y su formato).
# MEDIDO (8-dic 21:50, 60 cuadros de la boda del 27-nov contra el JSON): 3 veces más rápida (125 → 41 s) y «sirve /
# no sirve» igual en 59 de 60, PERO las etiquetas de momentos solo coinciden en 50 de 60 (pierde «entrada» y «votos»)
# y «sonríe» en 56; con otra redacción (sin ejemplo que copiar) fue peor: 54 de 60 en el motivo. Sin escribir el nombre
# de cada campo la IA piensa menos cada respuesta. Queda APAGADA de fábrica (TRAILER_MEJORA_17=1 la enciende).
PROMPT_INSTANTE_CORTO = (
    "\nFORMATO DE LA RESPUESTA (obligatorio): NADA de JSON, llaves ni nombres de campo. Escribe SOLO UNA línea con "
    "los 8 valores en ese mismo orden, separados por comas: el valor de apunta; luego 1 (true) o 0 (false) para "
    "de_cabeza, cara, sin_cabeza, estorbo, sonrie y texto_encima; y al final las etiquetas separadas por | (o un "
    "guion - si ninguna).\nEjemplo 1: personas,0,1,0,0,1,0,baile|risas\nEjemplo 2: techo,0,0,0,0,0,0,-\nTu línea:")
# (VISTO 21:40: con «Responde SOLO un JSON con:» arriba y el formato corto abajo, 3 de 9 cuadros salieron en JSON y se
# cortaron) en la versión corta la pregunta no nombra el JSON
_INSTANTE_PIDE_JSON = "Responde SOLO un JSON con:\n"
_INSTANTE_PIDE_DATOS = "Decide estos 8 datos del cuadro (true = sí, false = no):\n"
_CAMPOS_CORTO = ("de_cabeza", "cara", "sin_cabeza", "estorbo", "sonrie", "texto_encima")


def _respuesta_corta():
    return mejoras.activa(17) and grande()


def _cuerpo_instante(nombre, img, editor=False):
    # (9-dic, mejora 104) «texto_primero»: la pregunta es siempre la misma; con el texto antes de la imagen el motor
    # GGUF (servidor_llama) la recuerda y solo lee la imagen. El de 4 bits (servidor_gemma) no mira esa clave.
    primero = mejoras.activa(104)
    de_editor, de_siempre = PROMPT_INSTANTE_EDITOR, PROMPT_INSTANTE
    if otro.activo():                            # (24-dic) lo mismo, sin una fiesta (vision_otro)
        de_editor, de_siempre = vision_otro.PROMPT_INSTANTE_EDITOR, vision_otro.PROMPT_INSTANTE
    elif _respuesta_corta():
        return {"model": nombre, "stream": False, "keep_alive": "10m", "texto_primero": primero,
                "options": {"temperature": 0, "num_predict": 40, "num_ctx": NUM_CTX},
                "messages": [{"role": "user", "images": [img], "content": PROMPT_INSTANTE.replace(
                    _INSTANTE_PIDE_JSON, _INSTANTE_PIDE_DATOS) + PROMPT_INSTANTE_CORTO}]}
    if editor and _pregunta_editor():
        return {"model": nombre, "stream": False, "format": FORMATO_INSTANTE_EDITOR, "keep_alive": "10m",
                "gramatica": FORMATO_INSTANTE_EDITOR_CORTO, "texto_primero": primero,
                "options": {"temperature": 0, "num_predict": 160, "num_ctx": NUM_CTX},
                "messages": [{"role": "user", "content": de_editor, "images": [img]}]}
    return {"model": nombre, "stream": False, "format": FORMATO_INSTANTE, "keep_alive": "10m", "texto_primero": primero,
            "options": {"temperature": 0, "num_predict": 160, "num_ctx": NUM_CTX},
            "messages": [{"role": "user", "content": de_siempre, "images": [img]}]}


def _json_instante(texto):
    """La respuesta a un cuadro como dict, venga en JSON o en la línea corta («personas,0,1,0,0,1,0,baile|risas»).
    ValueError si no se entiende (el cuadro queda como no contestado, igual que un JSON roto)."""
    t = str(texto or "").strip()
    if t.startswith("{") or "{" in t[:12]:
        return json.loads(t[t.index("{"):])
    linea = next((x for x in (y.strip().strip("`'\" .") for y in t.splitlines()) if "," in x), "")
    p = [x.strip().strip("'\" ").lower() for x in linea.split(",")]
    if len(p) < 7 or p[0] not in APUNTA:
        raise ValueError("respuesta corta que no se entiende: %r" % t[:80])
    d = {"apunta": p[0]}
    for k, c in enumerate(_CAMPOS_CORTO):
        d[c] = p[k + 1] in ("1", "true", "si", "sí", "yes")
    d["etiquetas"] = [e.strip() for e in ",".join(p[7:]).replace(",", "|").split("|") if e.strip() in MOMENTOS_CLAVE]
    return d


def _ver_cuadro(nombre, img, editor=False):
    """(etiquetas, motivo) de un cuadro. editor: con la pregunta de editor (mejora 2555), si la IA encendida la sabe."""
    d = _json_instante(_pedir("/api/chat", _cuerpo_instante(nombre, img, editor), timeout=120.0)["message"]["content"])
    return _leer_instante(d, img)


class Visto(tuple):
    """(etiquetas, motivo) de un cuadro, con lo que además dijo la pregunta de editor: .nota (1-10) y .ve (qué se ve)."""
    nota, ve = None, ""


# (22-dic, mejora 2525; la persona: «mejora el juez para que ya no pasen esos errores que apuntan al piso») EL JUEZ DE
# CUADROS: otra pregunta a la misma IA grande, de EDITOR, sobre un cuadro FRESCO de un plano ya puesto en el video.
# MEDIDO en 21 planos del XV 13-dic etiquetados a mano (cuadro a 896 px, 1,9 s por cuadro): la pregunta de siempre
# (PROMPT_INSTANTE) solo decía «sin_cabeza»; una primera pregunta de editor con seis defectos de sí o no acertaba el
# fotógrafo y nada más; con ESTA, la NOTA de 4 o menos en uno de dos cuadros caza los 9 malos (la espalda que tapa, el
# fotógrafo, la fogata a oscuras, el barrido, la cámara yéndose al techo). Los sí o no sueltos NO sirven de juez
# («de_espaldas» sale también en planos buenos): manda la nota y el motivo solo le pone nombre. No tocar la pregunta
# sin volver a medirla (cambia JUEZ_VERSION: lo guardado con otra versión no vale).
PROMPT_JUEZ = """Eres el editor que revisa un tráiler PROFESIONAL de boda o de XV años antes de entregarlo. Esta imagen es un cuadro de un plano que ya está en el video. Contesta lo que VES, sin suponer:
- "que_se_ve": una frase corta.
- "apunta": "escena" si la cámara apunta a la escena; "piso", "techo", "pared" o "nada" si apunta ahí y no a la gente ni a algo bonito.
- "sujeto": quién o qué es lo principal: "festejada", "pareja", "familia", "invitados", "lugar", "detalle" o "nadie".
- "cara_visible": true si a la persona principal (o a alguien importante) se le ve la cara, de frente o de perfil.
- "primer_plano": cuánto del cuadro ocupa alguien o algo PEGADO a la cámara que no es el sujeto y lo tapa (una espalda, una nuca, un hombro, una cabeza desenfocada, un mueble): "nada", "poco" o "mucho".
- "de_espaldas": true si la persona más grande del cuadro da la espalda a la cámara.
- "intruso": true si un fotógrafo, camarógrafo o alguien con cámara, celular en alto, luz o equipo sale en el cuadro y estorba.
- "oscuro": true si está tan oscuro que no se distingue quién es ni qué pasa.
- "borroso": true si lo principal está desenfocado o barrido.
- "cortado": true si a la persona principal le falta la cabeza o el borde del cuadro la parte.
- "nota": del 1 al 10, qué tan bueno es este cuadro para un tráiler profesional (10 = hermoso, se ve la emoción y la cara; 5 = pasa; 3 o menos = un editor lo quitaría).
Responde solo con JSON: {"que_se_ve": "", "apunta": "escena", "sujeto": "festejada", "cara_visible": true, "primer_plano": "nada", "de_espaldas": false, "intruso": false, "oscuro": false, "borroso": false, "cortado": false, "nota": 7}"""
_JUEZ_SI_NO = ("cara_visible", "de_espaldas", "intruso", "oscuro", "borroso", "cortado")
FORMATO_JUEZ = {"type": "object", "properties": dict(
    [("que_se_ve", {"type": "string"}),
     ("apunta", {"type": "string", "enum": ["escena", "piso", "techo", "pared", "nada"]}),
     ("sujeto", {"type": "string", "enum": ["festejada", "pareja", "familia", "invitados", "lugar", "detalle",
                                            "nadie"]}),
     ("primer_plano", {"type": "string", "enum": ["nada", "poco", "mucho"]}), ("nota", {"type": "integer"})]
    + [(k_, {"type": "boolean"}) for k_ in _JUEZ_SI_NO]),
    "required": ["que_se_ve", "apunta", "sujeto", "primer_plano", "nota"] + list(_JUEZ_SI_NO)}
JUEZ_VERSION = 2            # de la pregunta: lo guardado (analisis/juez_cuadros.json) con otra no vale
JUEZ_LADO = 896             # lado del cuadro que mira el juez (a 448 no distingue una espalda de la escena)
JUEZ_NOTA_MALA = 4          # del 1 al 10: con esta nota o menos en un cuadro, el plano se cambia
# (22-dic, mejora 2548; la persona: «sigue mejorando… su rendimiento de análisis y juez». MEDIDO en llama.log, 1.592
# preguntas del juez: de los 2,2 s de cada cuadro, 1,5 se van en ESCRIBIR ~100 casillas y casi la mitad son los seis sí o
# no del final, que solo le ponen nombre a lo malo) La MISMA pregunta con otra gramática: con una nota buena la respuesta
# se cierra ahí; con una mala sigue con sus sí o no, como siempre. La nota va ANTES que ellos y hasta ella se escribe lo
# mismo casilla por casilla: no cambia. La pista de las claves sigue saliendo de FORMATO_JUEZ («format»)
_JUEZ_ANTES = {k_: v_ for k_, v_ in FORMATO_JUEZ["properties"].items() if k_ != "nota" and k_ not in _JUEZ_SI_NO}
# (22-dic, mejora 2606; MEDIDO en 351 cuadros con verdad: la nota sola caza 90 de los 133 malos —68 %—; con «de espaldas
# y sin cara», 114 —86 %— y tira 7 buenos de 70 en vez de 5. En 60 cuadros, 0,78 s cada uno contra 0,81: no cuesta) con
# una nota buena también dice si se ve la cara y si está de espaldas: juez_plan._Fresco.flojo cambia ese plano si hay otro
_JUEZ_CARA = {k_: {"type": "boolean"} for k_ in ("cara_visible", "de_espaldas")} if mejoras.activa(2606) else {}
FORMATO_JUEZ_CORTO = {"anyOf": [
    {"type": "object", "properties": dict(_JUEZ_ANTES, nota={"enum": list(range(JUEZ_NOTA_MALA + 1, 11))}, **_JUEZ_CARA),
     "required": list(_JUEZ_ANTES) + ["nota"] + list(_JUEZ_CARA)},
    {"type": "object", "properties": dict(_JUEZ_ANTES, nota={"enum": list(range(0, JUEZ_NOTA_MALA + 1))},
                                          **{k_: {"type": "boolean"} for k_ in _JUEZ_SI_NO}),
     "required": list(_JUEZ_ANTES) + ["nota"] + list(_JUEZ_SI_NO)}]}


def leer_juez(d):
    """(nota 1-10, motivo en palabras) de la respuesta del juez; (None, «») si no dio nota. El motivo dice lo peor
    que le ve aunque la nota sea buena: quien decide si el plano es malo es la nota (juez_plan._Fresco.juez)."""
    try:
        nota = max(1, min(10, int((d or {}).get("nota"))))
    except Exception:
        return None, ""
    if d.get("intruso") is True or str(d.get("primer_plano")) == "mucho":
        return nota, "algo delante"
    if str(d.get("apunta") or "escena") != "escena" or str(d.get("sujeto")) == "nadie":
        return nota, "al piso o sin gente"
    if d.get("oscuro") is True:
        return nota, "a oscuras"
    if d.get("borroso") is True:
        return nota, "borrosa"
    if d.get("cortado") is True or (d.get("de_espaldas") is True and d.get("cara_visible") is False):
        return nota, "cortada o de espaldas"
    return nota, "floja"


def juez_cuadro(nombre, img, crudo=False):
    """(mejora 2525) El JUEZ mira un cuadro (JPEG en base64, lado JUEZ_LADO) con la IA grande ya encendida (`nombre`
    = modelo(log)) → leer_juez; crudo=True: el JSON tal cual (para calibrar). (None, «») o {} si no contestó."""
    cuerpo = {"model": nombre, "stream": False, "format": FORMATO_JUEZ, "keep_alive": "10m",
              "texto_primero": mejoras.activa(104),
              "options": {"temperature": 0, "num_predict": 200, "num_ctx": NUM_CTX},
              "messages": [{"role": "user", "content": vision_otro.PROMPT_JUEZ if otro.activo() else PROMPT_JUEZ, "images": [img]}]}
    if mejoras.activa(2548):
        cuerpo["gramatica"] = FORMATO_JUEZ_CORTO     # solo la entiende servidor_llama; los demás, con «format»
    try:
        t = str(_pedir("/api/chat", cuerpo, timeout=120.0)["message"]["content"] or "").strip()
        d = json.loads(t[t.index("{"):t.rindex("}") + 1])
    except Exception:
        return {} if crudo else (None, "")
    d = _sin_su_cabeza(d, img)
    return d if crudo else leer_juez(d)


def _sin_su_cabeza(d, img):
    """(25-dic, mejora 3063; VISTO en los videos terminados de la boda 62: 8 de sus 18 planos malos eran gente sin cabeza —los
    novios abrazados de los hombros para abajo, la novia cortada por los ojos—) La IA grande describe lo que hay y no echa de menos
    lo que falta. A lo que le gusta se le MIDE la cabeza a quien manda en el cuadro (cabezas.corte): si se queda fuera, la nota no
    pasa de JUEZ_NOTA_MALA. No en un lugar ni en un detalle: detrás de un pastel no hacen falta."""
    try:
        import cabezas
        nota = int(d.get("nota"))
        if nota <= JUEZ_NOTA_MALA or str(d.get("sujeto")) in ("lugar", "detalle") or not cabezas.disponible():
            return d
        import io
        from PIL import Image
        c = cabezas.corte(Image.open(io.BytesIO(base64.b64decode(img))).convert("RGB"))
        if c is not None:
            d["corte"] = c
            if c >= cabezas.CORTE_MALO:
                d.update(nota=JUEZ_NOTA_MALA, nota_ia=nota, cortado=True)
    except Exception:
        pass
    return d


def _leer_instante(d, img):
    """(etiquetas, motivo) de la respuesta de la IA a PROMPT_INSTANTE."""
    et = [e for e in (str(x).strip().lower().replace(" ", "_") for x in d.get("etiquetas") or []) if e in MOMENTOS_CLAVE]
    motivo = motivo_cuadro(d)
    if motivo == "sin_cabeza" and _cara_clara(img):
        motivo = ""
    if not motivo and _si(d.get("sonrie")) and _si(d.get("cara")):
        et.append("sonrisa")                     # (v6) el armado prefiere cortar donde la persona sonrie
    r = Visto((et, motivo))
    if "nota" in d:
        r.nota, r.ve = int(d["nota"]), str(d.get("ve") or "").strip()[:80]
    return r


# (30-nov, la persona: «que incluso con un modelo pequeño haga lo de un grande», «no necesitas un modelo que ocupe toda
# la GPU y vaya lento») CASCADA: la vista ligera (vista_ligera.py: CLIP + caras, ~140 ms por cuadro) decide lo que
# acierta tambien en eventos que no vio (de cabeza, techo, piso y los «sirve» seguros) y solo lo dudoso se le pregunta a
# la IA grande (~0,8 s por cuadro; 10 s con la tarjeta ocupada). Sin la IA grande (modo liviano) decide ella sola: antes
# no se revisaba nada. TRAILER_VISTA = cascada (de fabrica) | grande (solo Gemma, como antes) | ligera (solo la chica).
MODO_VISTA = os.environ.get("TRAILER_VISTA", "cascada").strip().lower()
CUENTA_VISTA = {"ligera": 0, "grande": 0}


def _vista(log=None):
    """(nombre de la IA grande o None, True si la vista ligera esta) segun MODO_VISTA."""
    ligera = False
    if modo_vista() != "grande":
        try:
            import vista_ligera
            ligera = vista_ligera.disponible()
        except Exception:
            ligera = False
    nombre = None if (modo_vista() == "ligera" and ligera) else modelo(log)
    return nombre, ligera


_cuenta_lock = threading.Lock()


def _contar(quien):
    with _cuenta_lock:
        CUENTA_VISTA[quien] += 1


def _ver_en_cascada(nombre, ligera, img, editor=False):
    """(etiquetas, motivo) de un cuadro. Con la IA grande, la ligera solo decide lo MALO que ve con seguridad (de
    cabeza, techo, piso: no se usa, asi que sus etiquetas no importan); todo lo que puede servir lo mira la grande
    (30-nov, revision: si la ligera daba los «sirve», esos cuadros perdian beso, anillos o sonrisa, que usa el armado).
    Sin IA grande (modo liviano) decide la ligera todo."""
    if ligera:
        import vista_ligera
        v = vista_ligera.juzgar(img)
        if v and ((v["seguro"] and v["motivo"]) or not nombre):
            _contar("ligera")
            return v["etiquetas"], v["motivo"]
    if nombre:
        r = _ver_cuadro(nombre, img, editor)
        _contar("grande")
        return r
    return None


def resumen_vista():
    """«N cuadros con la vista ligera y M con la IA grande» (y pone la cuenta en cero) o ''."""
    with _cuenta_lock:
        l, g = CUENTA_VISTA["ligera"], CUENTA_VISTA["grande"]
        CUENTA_VISTA["ligera"] = CUENTA_VISTA["grande"] = 0
    if not l:
        return ""
    if not g:
        return "Revisión cuadro por cuadro con la vista ligera (CLIP + caras; sin IA grande en este equipo): %d cuadros." % l
    return "Revisión cuadro por cuadro: %d cuadros malos a la vista (de cabeza, techo, piso) los resolvió la vista " \
           "ligera sin preguntar; %d los miró la IA grande." % (l, g)


SIN_MIRAR = "medidas"         # motivo de un cuadro que la IA no miro (sirve = None: ni bueno ni malo)
FALLO = "fallo"               # (1.8.0) la IA no contesto ese cuadro (sirve = None, igual que no mirado)
FALLOS_TOPE = 0.10            # mas de 1 de cada 10 cuadros sin respuesta: la toma no se guarda como revisada


def _tiempos(dur):
    """(paso, [segundos]) de los cuadros que se miran de una toma: uno cada INSTANTES_CADA_S, a lo sumo INSTANTES_MAX."""
    paso = max(INSTANTES_CADA_S, dur / float(INSTANTES_MAX))
    tiempos, t = [], paso / 2.0
    while t < dur - 0.3:
        tiempos.append(t)
        t += paso
    return paso, (tiempos or [dur / 2.0])


def cuantos_instantes(dur):
    """Cuantos cuadros mira instantes() de una toma de ese largo (0 si es muy corta): para decir «cuadro N de M»."""
    return len(_tiempos(dur)[1]) if dur > 0 and dur >= INSTANTES_DESDE_S else 0


def instantes(ruta, dur, log=None, fuera=None, limite=None, dron=False, previos=None, al_cuadro=None):
    """(1.5.7) Lo que pasa a lo largo de la toma: [[segundo, [etiquetas], sirve, motivo], ...] cada INSTANTES_CADA_S s
    (motivo: '' si sirve, si no una clave de MOTIVOS). Asi el armado sabe EN QUE SEGUNDO esta el beso, los anillos o el
    pastel, y en que tramos la camara apunta al techo, sale gente sin cabeza o no se ve ninguna cara.

    (18-nov) fuera = [(a, b)] tramos que las MEDIDAS ya dejan fuera del montaje (desenfocado, quemado, barrido, temblor,
    a oscuras: receta.tramos_fuera, las mismas cuentas del armado). Esos cuadros no se le preguntan a la IA (1 de cada
    5 en la XV del 8-nov): quedan como [segundo, [], None, "medidas"] para que el paso entre cuadros siga igual.
    limite: la parte mala desde la que la toma entera queda fuera (None: la toma ya esta fuera por las medidas, no importa).
    Los cuadros salen con ffmpeg aparte y la IA mira PARALELO a la vez, tambien dentro de una misma toma."""
    nombre, ligera = _vista(log)
    if not (nombre or ligera) or dur <= 0 or dur < INSTANTES_DESDE_S:
        return None
    paso, tiempos = _tiempos(dur)

    def ver(cuadro):
        rutas.revisar_parada()                    # «Cancelar»: lo que quedaba en fila no se pregunta
        img = cuadro.result()
        return _ver_en_cascada(nombre, ligera, img, editor=not dron) if img else None
    def pedir(t):
        n = a_la_vez()                            # (4-dic) un pozo por tamaño: si el servidor pasa a 8, crece
        return _pozo("modelo%d" % n, n).submit(ver, cuadros(ruta, [t], lado_ia(True))[0])

    pedidos, fallos, dicho = [0], [0], {}

    def recoger(t, tarea):
        pedidos[0] += 1
        try:
            r = tarea.result()
        except rutas.Detenido:
            raise
        except Exception:
            r = None
        if not r:
            # (1.8.0, auditoria) antes el cuadro fallido DESAPARECIA y, si fallaban todos (Ollama caido), la toma
            # quedaba guardada como «revisada, nada malo» para siempre. Ahora queda como no mirado (sirve = None) y,
            # si fallan muchos, la toma no se guarda: se vuelve a mirar la proxima vez
            fallos[0] += 1
            return [round(t, 1), [], None, FALLO]
        if getattr(r, "nota", None):
            dicho["%.1f" % t] = [r.nota, r.ve]
        return [round(t, 1), r[0], not r[1], r[1]]
    # un cuadro «vale» por medio paso a cada lado: se salta solo si TODO ese tramo ya esta fuera (con medio segundo de
    # margen se colaban 2 planos en 750 pegados a un cuadro que la IA habia marcado malo; asi, ninguno, y cuesta 40 s)
    margen = paso / 2.0
    # (23-nov) previos: lo que la IA YA contesto de esta toma (misma version) no se pregunta otra vez: al volver por
    # los cuadros que antes se salto «por las medidas» solo se miran esos
    sabido = {round(x[0], 1): list(x) for x in previos or () if len(x) >= 3 and x[2] is not None}

    def tarea_de(t):
        if round(t, 1) in sabido:
            return sabido[round(t, 1)]
        if any(a <= max(0.0, t - margen) and min(dur, t + margen) <= b for a, b in fuera or ()):
            return None
        return pedir(t)
    tareas = [tarea_de(t) for t in tiempos]
    out = []
    for t, tarea in zip(tiempos, tareas):
        out.append([round(t, 1), [], None, SIN_MIRAR] if tarea is None else tarea if isinstance(tarea, list)
                   else recoger(t, tarea))
        if al_cuadro is not None:                 # (23-nov) un cuadro mas resuelto: el avance cuenta cuadros, no tomas
            al_cuadro()
    # «si la mayor parte de la toma no sirve, la toma entera fuera» (parte_mala contra `limite`): si los cuadros saltados
    # pueden cambiar esa cuenta, tambien se miran (asi la regla da lo mismo que mirandolos todos)
    saltados = [k for k, x in enumerate(out) if x is not None and x[2] is None]
    n = sum(1 for x in out if x is not None)
    if limite and saltados and n >= 2:
        malos = sum(1 for x in out if x is not None and cuadro_malo(x, dron))
        if malos / float(n) < limite <= (malos + len(saltados)) / float(n):
            for k, tarea in [(k, pedir(tiempos[k])) for k in saltados]:
                out[k] = recoger(tiempos[k], tarea)
    if fallos[0] and fallos[0] > max(1, FALLOS_TOPE * pedidos[0]):
        if log:
            log("Aviso: la IA local no contestó en %d de %d cuadros de %s: la vuelvo a revisar la próxima vez." % (
                fallos[0], pedidos[0], os.path.basename(ruta)))
        return None
    out = Instantes(x for x in out if x is not None)
    out.dicho = dicho
    if not nombre and pedidos[0] and modo_vista() != "ligera":
        out.por = "ligera"
    return out


class Instantes(list):
    """(7-dic, VISTO en la boda 28-nov: la E4B se reinició a las 11:47 con la tarjeta llena y no volvió —«solo 9,4 GB de
    video libres»—; las tomas que se revisaron DESPUÉS las juzgó solo la vista ligera, se guardaron como vistas por la
    grande y dieron «0 momentos clave» en 256 cuadros) La lista de instantes; por = "ligera" si la IA grande no estaba
    al mirarla: así queda marcada (ia["instantes_por"]) y se repasa con la grande (analizar_material._repasar_con_grande).
    dicho = (22-dic, mejora 2555) {segundo: [nota, qué se ve]} de los cuadros que contestaron la pregunta de editor
    (queda en ia["instantes_dicho"])."""
    por = None
    dicho = None


# (6-dic, la persona: «Mejora la IA grande para aprovecharla mejor… ¿Gemma es la mejor opción?»; «sí, haz pruebas» de la
# mezcla) SEGUNDA MIRADA con Gemma 4 12B, si está bajada (DATOS/ia/modelos/gemma_12b) y hay tarjeta NVIDIA: los cuadros
# que la E4B tiró por gente sin cabeza, estorbo, sin cara o tapado se le preguntan otra vez a la 12B, y manda ella.
# MEDIDO en la boda 14-nov (24 «sin cabeza»): la E4B decía sin_cabeza con cara=true en 14; en los 12 donde no coinciden,
# con la regla de la persona («si sale gente, se le ve la cara») la 12B acertó 9 (los VOTOS 078, el anillo en el primer
# baile, el vestido colgado, el letrero) y la E4B 3 (la hora loca, los novios de espaldas). En el momento del día empatan
# y la 12B va 2 veces más lenta (4 bits): por eso solo lo dudoso, y con la E4B ya apagada (no caben las dos: 10,7 + 7,7 GB).
SEGUNDA_V = 1
SEGUNDA_MOTIVOS = ("sin_cabeza", "estorbo", "sin_cara", "tapado")
PUERTO_12B = int(os.environ.get("TRAILER_GEMMA12_PUERTO", "11441"))
SEGUNDA_LIBRE_GB = 9.0          # la 12B ocupa 7,7 GB y preguntando de a 4 llega a ~9,5


def gemma_12b():
    """(Python con torch, carpeta de Gemma 4 12B) o None. TRAILER_GEMMA12=0 la apaga. (Mac: sin probar, no va.)"""
    if os.environ.get("TRAILER_GEMMA12", "").strip() == "0" or sys.platform == "darwin":
        return None
    try:
        import ia_propia
        import rendimiento
        if rendimiento.liviano() or rendimiento.ia_mediana():       # (3065) donde no cabe nunca, ni se intenta
            return None
        carpeta, py = ia_propia.modelo("gemma_12b"), ia_propia.python_torch()
    except Exception:
        return None
    return (py, carpeta) if py and carpeta else None


def _libs_12b(py, log=None):
    """La carpeta con bitsandbytes (los 4 bits) y torchvision (la pide el procesador de imagen de la 12B): se instalan
    UNA vez con el pip de ese Python, sin tocar su motor; torchvision, la del índice de PyTorch para la CUDA de ese torch.
    None si no se pudo."""
    libs = os.path.join(rutas.DATOS, "ia_gemma", "libs_12b")

    def listo():
        return all(os.path.isdir(os.path.join(libs, m)) for m in ("bitsandbytes", "torchvision"))
    if listo():
        return libs
    if log:
        log("IA local: preparando la segunda mirada (Gemma 4 12B, una sola vez)…")
    try:
        os.makedirs(libs, exist_ok=True)
        cuda = subprocess.run([py, "-c", "import torch; print(torch.version.cuda or '')"], capture_output=True,
                              text=True, timeout=180, creationflags=rutas.SIN_VENTANA).stdout.strip()
        pip = [py, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-deps", "--target", libs]
        if not os.path.isdir(os.path.join(libs, "bitsandbytes")):
            subprocess.run(pip + ["bitsandbytes"], capture_output=True, timeout=900, creationflags=rutas.SIN_VENTANA)
        if cuda and not os.path.isdir(os.path.join(libs, "torchvision")):
            subprocess.run(pip + ["--index-url", "https://download.pytorch.org/whl/cu" + cuda.replace(".", ""),
                                  "torchvision"], capture_output=True, timeout=900, creationflags=rutas.SIN_VENTANA)
    except (OSError, subprocess.SubprocessError):
        return None
    return libs if listo() else None


def _cuadro_de(ruta, t, lado=None):
    """El cuadro de ese segundo: el que ya se guardó en la revisión cuadro por cuadro o, si no está (o si la IA mira más
    grande que lo guardado: 2550), con ffmpeg."""
    lado = lado or lado_ia()
    g = cuadro_guardado(ruta, t, tolerancia=0.2, derecho=True) if lado <= LADO_CHICO else None
    if g:
        try:
            with open(g, "rb") as f:
                return base64.b64encode(f.read()).decode()
        except OSError:
            pass
    return _cuadro(ruta, t, lado)


class _Servidor12b(object):
    """with _Servidor12b(log) as url: el servidor de Gemma 4 12B encendido (url) o None si no hay 12B, no cabe en la
    tarjeta o no arranca. Apaga antes la E4B (no caben las dos) y la 12B al salir; la E4B vuelve sola si se le
    pregunta otra cosa."""

    def __init__(self, log=None):
        self.log, self.proc = log, None

    def __enter__(self):
        log = self.log
        if grande():                                 # la grande ya es la que ve todo: se le pregunta a ella
            return _gemma["url"]
        hay = gemma_12b()
        if not hay:
            return None
        py, carpeta = hay
        libs, extra = _libs_gemma(py, log), _libs_12b(py, log)
        if libs is None or extra is None:
            if log:
                log("Aviso: no se pudo preparar Gemma 4 12B (bitsandbytes y torchvision): sin la IA grande.")
            return None
        _apagar_gemma()
        _estado["modelo"], _estado["probado"], _gemma["probado"] = None, 0.0, 0.0
        libre = 0.0
        for _ in range(20):                           # la E4B tarda un momento en soltar la tarjeta
            m = memoria_video()
            libre = (m[1] - m[0]) if m else 0.0
            if libre >= SEGUNDA_LIBRE_GB:
                break
            time.sleep(0.5)
        if libre < SEGUNDA_LIBRE_GB:
            if log:
                log("Sin la IA grande: solo %.1f GB de video libres (Gemma 4 12B pide %.0f; %s)." % (
                    libre, SEGUNDA_LIBRE_GB, quien_ocupa()))
            return None
        url = "http://127.0.0.1:%d" % PUERTO_12B
        _env_mejoras()
        try:
            self.proc = _popen_ajeno(
                [py, rutas.codigo("servidor_gemma.py"), "--puerto", str(PUERTO_12B), "--modelo", carpeta,
                 "--libs", os.pathsep.join(x for x in (libs, extra) if x), "--padre", str(os.getpid())],
                errores=os.path.join(os.path.dirname(rutas.REGISTRO), "gemma12.log"))
        except OSError:
            return None
        for _ in range(60):
            time.sleep(0.5)
            try:
                if str(_pedir_uno("/api/version", timeout=1.0, base=url).get("version") or "").startswith("gemma"):
                    return url
            except Exception:
                if self.proc.poll() is not None:
                    break
        self._apagar()
        return None

    def _apagar(self):
        proc, self.proc = self.proc, None
        if proc is None:
            return
        try:
            __import__("apagar").matar_arbol(proc.pid)
        except Exception:
            try:
                proc.kill()
            except OSError:
                pass

    def __exit__(self, *a):
        self._apagar()
        return False


def segunda_mirada(pedidos, log=None, al_cuadro=None):
    """[(ruta, segundo)] -> [(etiquetas, motivo) o None por cuadro] con Gemma 4 12B, o None si no hay 12B o no cabe."""
    if not pedidos:
        return None
    with _Servidor12b(log) as url:
        if not url:
            return None

        def ver(par):
            rutas.revisar_parada()                # «Cancelar»
            try:
                img = _cuadro_de(*par)
                if not img:
                    return None
                # la primera pregunta espera la carga (16 s con el disco en caché; más con el disco frío)
                r = _pedir_uno("/api/chat", _cuerpo_instante(MODELO_GEMMA, img), timeout=300.0, base=url)
                return _leer_instante(_json_instante(r["message"]["content"]), img)
            except (OSError, ValueError, KeyError, TypeError):
                return None
            finally:
                if al_cuadro is not None:
                    al_cuadro()
        with ThreadPoolExecutor(8) as ex:
            return list(ex.map(ver, pedidos))


def revisar_foto(ruta, log=None):
    """(16-nov) La misma revision para una foto (o una captura de video): [[0, etiquetas, sirve, motivo]] o None."""
    nombre, ligera = _vista(log)
    if not (nombre or ligera):
        return None
    img = _foto(ruta, lado_ia(True))
    if not img:
        return None
    try:
        r = _ver_en_cascada(nombre, ligera, img)
    except Exception:
        return None
    if not r:
        return None
    et, motivo = r
    return [[0.0, et, not motivo, motivo]]


SOLO_CARAS = ("sin_cara", "sin_cabeza", "piso")   # el dron ve desde arriba: ni caras ni «apunta al piso» (la iglesia
#                                                   y el pueblo vistos desde el aire salian como «piso»)


# (16-nov) el «estorbo» es BLANDO: en la boda marco 339 de 1068 cuadros y, mirados al azar, la mitad eran tomas con
# algo de gente delante que si sirven (la salida de la iglesia entre invitados). No tira tomas ni tramos: el armado
# prefiere lo limpio (build_trailers.ia_tramos) y lo usa solo si no hay nada mejor de ese momento.
BLANDOS = ("estorbo",)


def cuadro_malo(x, dron=False):
    """El instante [t, etiquetas, sirve, motivo] no sirve (al dron no se le piden caras; el estorbo es blando)."""
    if len(x) < 3 or x[2] is not False:
        return False
    motivo = x[3] if len(x) > 3 else ""
    return not (motivo in BLANDOS or (dron and motivo in SOLO_CARAS))


def parte_mala(ia, dron=False):
    """(parte 0-1 de la toma que la IA vio que no sirve, motivo mas comun) segun sus instantes; (0, '') sin instantes."""
    # (18-nov) los cuadros saltados por las medidas (sirve = None) cuentan en el total y no como malos: si podian
    # cambiar el resultado contra el limite, instantes() ya los miro
    inst = [x for x in (ia or {}).get("instantes") or [] if len(x) >= 3]
    if not inst:
        return 0.0, ""
    malos = [x[3] if len(x) > 3 else "" for x in inst if cuadro_malo(x, dron)]
    if not malos:
        return 0.0, ""
    # (1-dic) con un empate, el orden de un set cambia en cada ejecucion: el motivo saltaba («gente sin cabeza» <->
    # «algo pegado al lente») y los metadatos de esa toma se reescribian en cada armado. Primero el que sale antes.
    comun = max(sorted(set(malos), key=malos.index), key=malos.count)
    return len(malos) / float(len(inst)), comun


# (1.8.2, auditoria) la respuesta de la primera vista, cerrada como la de los instantes (Ollama «structured outputs»):
# antes era "json" libre y una respuesta cortada o con otra forma dejaba la toma «sin datos» al segundo intento
FORMATO_TOMA = {"type": "object", "properties": {
    "momento": {"type": "string", "enum": ["PREPARATIVOS", "IGLESIA", "FIESTA", "OTRO"]},
    "escena": {"type": "string"},
    "etiquetas": {"type": "array", "items": {"type": "string", "enum": list(ETIQUETAS)}},
    "equipo": {"type": "boolean"}, "util": {"type": "boolean"},
    "belleza": {"type": "integer", "minimum": 1, "maximum": 10}},
    "required": ["momento", "escena", "etiquetas", "equipo", "util", "belleza"]}


# (24-dic, mejora 2918; MEDIDO: con la pregunta aparte daba medio punto más de belleza —las de 8 o más, de 1 a 7 en 50 tomas—, y
# con esa nota se afloja lo que se le pide de nitidez a una toma) la escala, repetida junto a las imágenes
BELLEZA_OJO = "Recuerda: en \"belleza\" la mayoría de las tomas son 4-6."


def describir(tipo, ruta, dur=0.0, log=None, sin_tarjeta=False):
    """Lo que la IA ve en esa toma (3 cuadros de un video, o la foto), o None si no se pudo (False: la IA no está)."""
    nombre = modelo(log)
    if not nombre:
        # (17-dic, auditoría) sin IA (Gemma caída y sin poder arrancar con la tarjeta llena) es «no contestó» (False: no
        # gasta intento, analizar_material._anotar_vista); con None, al segundo tropiezo la toma quedaba PARA SIEMPRE
        # «vista, sin datos» (momento OTRO, sin escena ni etiquetas)
        return False
    if tipo == "foto":
        imgs = [_foto(ruta)]
    else:
        imgs = []
        # los 3 a la vez; (23-dic) de un solo cuadro, ese: pedía después de él, no salía nada y Gemma se encendía otra vez
        for f in cuadros(ruta, [dur * (k + 1) / 4.0 for k in range(3)] if dur > 0.1 else [0.0],
                         sin_tarjeta=sin_tarjeta):
            try:
                imgs.append(f.result())
            except Exception:
                pass
    imgs = [x for x in imgs if x]
    if not imgs:
        return None
    cuerpo = {"model": nombre, "stream": False, "format": FORMATO_TOMA, "keep_alive": "10m",
              "options": {"temperature": 0, "num_predict": 200, "num_ctx": NUM_CTX},
              "messages": [{"role": "user", "content": PROMPT_CHICA if nombre == MODELO_GEMMA and gemma_chica() else
                            PROMPT_CEREMONIA if mejoras.activa(2911) and grande() else PROMPT, "images": imgs}]}
    de_todo = otro.activo()                      # (24-dic) un «Otro» (deporte, viajes, un negocio): sin buscar novios
    if de_todo:
        cuerpo["messages"][0]["content"] = vision_otro.PROMPT_TOMA
    if mejoras.activa(2918) and _partida(_propio["url"]):    # la pregunta es siempre la misma: aparte, y el motor no la relee
        m = cuerpo["messages"][0]
        m["antes"], m["content"] = m["content"], BELLEZA_OJO
    try:
        try:
            resp = _pedir("/api/chat", cuerpo, timeout=300.0)
            d = json.loads(resp["message"]["content"])
        except (ValueError, KeyError, TypeError):
            # (1.8.2, auditoria) respuesta rota (JSON cortado): UN reintento con otra semilla antes de rendirse
            cuerpo["options"] = dict(cuerpo["options"], seed=7, temperature=0.2)
            resp = _pedir("/api/chat", cuerpo, timeout=300.0)
            d = json.loads(resp["message"]["content"])
    except Exception as ex:
        if log and not isinstance(ex, IACaida):          # (en pausa no se repite el aviso por cada toma)
            log("Aviso: la IA local no pudo ver %s (%s)" % (os.path.basename(ruta), str(ex)[:80]))
        # (1.8.0) False = no contesto (caida, plazo): no cuenta como intento; None = contesto algo roto
        return False if isinstance(ex, (OSError, TimeoutError)) else None
    mom = MOMENTO.get(str(d.get("momento") or "").strip().upper(), "OTRO")
    etiquetas = [e for e in (str(x).strip().lower().replace(" ", "_") for x in d.get("etiquetas") or []) if e in ETIQUETAS]
    util = d.get("util")
    # (v3) solo cuenta el equipo que TAPA la imagen (la camara del camarografo en primer plano): esa toma no sirve
    equipo = _si(d.get("equipo"))
    try:                                         # (v4, 17-nov) que tan bonita es la toma: ordena lo bueno (lo_que_ve)
        belleza = max(1, min(10, int(round(float(d.get("belleza"))))))
    except (TypeError, ValueError):
        belleza = None
    visto = {"v": VERSION, "modelo": nombre_modelo(nombre), "momento": mom, "escena": str(d.get("escena") or "")[:80],
             "etiquetas": etiquetas, "equipo": equipo, "belleza": belleza,
             "util": not equipo and util is not False and str(util).lower() != "false"}
    if de_todo:                                  # preguntada sin fiesta: vale tal cual (otro.limpia)
        visto.update(tema=otro.TIPO, momento="OTRO")
    g = _giro(ruta) if tipo != "foto" else 0
    if g:                                        # (2776) la IA ya la vio derecha: lo que dijo vale tal cual
        visto["giro"] = g
    return visto


# (8-dic tarde, la persona: «casi siempre de los videos me muevo, enfoco al piso o hago paneos malos que no sirven, igual
# al final de los videos: por eso debes analizar cada toma y ver qué está pasando exactamente», «mejora las IAs locales
# para que lo hagan preciso», «todas estas son tomas B-roll (toma de apoyo)») EL DETALLE de cada toma de video: la IA
# mira 4 cuadros EN ORDEN (el arranque, dos del medio y el final) y dice qué pasa exactamente, si es toma principal
# (A-roll) o de apoyo (B-roll), el plano, qué hace la cámara y si el ARRANQUE y el FINAL sirven. Es un dato NUEVO
# (ia["detalle"], con su versión): lo que ya estaba analizado no se vuelve a analizar; esto se pregunta una vez por toma.
DETALLE_V = 2                 # 2 (8-dic noche): primero observar y al final concluir, cuadros según la duración,
#                               plano y movimiento aparte, fase del evento, emoción 1-5 y veredicto con su regla
DETALLE_BORDE_S = 0.4         # el primer cuadro y el último, a esta distancia de cada punta
DETALLE_SEGUNDO_S = 1.5       # el segundo cuadro de cada punta (o al 18 % de una toma corta)
DETALLE_CADA_S = (2.0, 3.5)   # un cuadro cada tanto: tomas de 8 a 25 s / más largas (las de menos de 8 s, 6 cuadros)
DETALLE_CUADROS = (6, 12)     # cuadros por toma, como poco y como mucho (la revisión cuadro por cuadro va aparte, cada 3 s)
DETALLE_ESTADOS = ("bien", "borrosa", "barrida", "tapada", "piso", "techo", "espaldas", "sin_sujeto", "oscura")
DETALLE_QUIEN = ("novios", "novia", "novio", "festejada", "familia", "invitados", "objeto", "lugar", "nadie")
DETALLE_PLANO = ("gran_general", "general", "medio", "primer_plano", "detalle")
DETALLE_CAMARA = ("fija", "paneo", "siguiendo", "suave", "caminando", "desordenada")
DETALLE_FASE = ("preparativos", "ceremonia", "sesion", "recepcion", "fiesta", "otro")
DETALLE_VEREDICTO = ("buena", "recortar", "mala")
# (8-dic noche, las «100 mejoras»: 19, 20, 23, 29 y 31) campos CERRADOS que el armado necesitaba y sacaba de adivinar
# por el texto («posan», «bailan»): lo que HACEN, el momento clave del evento y cuál imagen es el mejor instante. Van
# solo en lo que se analice desde hoy (DETALLE_V no sube: lo ya analizado no se vuelve a analizar) y quien los usa
# mira primero si están. TRAILER_MEJORA_19=0 los quita de la pregunta.
DETALLE_ACCION = ("bailan", "posan", "hablan", "comen", "caminan", "ritual", "se_arreglan", "abrazan", "nada")
DETALLE_CLAVES = {
    "boda": ("entrada", "votos", "anillos", "beso", "firma", "salida", "primer_baile", "brindis", "pastel", "ramo",
             "bengalas"),
    "xv": ("entrada", "vals", "brindis", "pastel", "ultima_muneca", "zapatilla", "coronacion", "baile_sorpresa"),
    "bautizo": ("entrada", "agua", "vela", "bendicion", "pastel", "brindis"),
    "graduacion": ("entrada", "diploma", "birrete", "brindis", "pastel"),
    "cumpleanos": ("entrada", "velas", "pastel", "brindis", "pinata")}
DETALLE_CLAVE_OTRA = ("entrada", "brindis", "pastel")
DETALLE_V2 = 1                # los campos nuevos (accion, clave, mejor_s) están en este detalle
DETALLE_MALA_PARTE = 0.66     # con esta parte de los cuadros mala y veredicto «mala», la IA da la toma entera por mala
DETALLE_EVENTO = {
    "boda": "una BODA: los protagonistas son LOS NOVIOS (la novia y el novio)",
    "xv": "unos QUINCE AÑOS: la protagonista es LA QUINCEAÑERA (la festejada)",
    "bautizo": "un BAUTIZO: los protagonistas son el bebé o el niño bautizado, sus papás y padrinos",
    "graduacion": "una GRADUACIÓN: el protagonista es quien se gradúa",
    "cumpleanos": "un CUMPLEAÑOS: el protagonista es quien cumple años"}
# el orden de los campos ES el orden en que la IA escribe: primero lo que observa (cada cuadro, qué pasa, quién, el
# plano, el movimiento) y al final lo que concluye (fase, papel, emoción, veredicto), con la evidencia ya escrita
PROMPT_DETALLE = (
    "Eres editor profesional de videos de eventos y revisas el material de %(evento)s. Las %(n)d imágenes son cuadros "
    "de UNA misma toma grabada a mano, EN ORDEN de tiempo, en los segundos %(seg)s (la toma dura %(dur)s s): las 2 "
    "primeras son del ARRANQUE, las 2 últimas del FINAL y las demás del medio. Quien graba suele mover la cámara, "
    "apuntar al piso o hacer paneos malos, sobre todo al arrancar y al terminar: sé EXIGENTE, una toma mala no entra "
    "al video. Responde SOLO un JSON con estos campos, EN ESTE ORDEN (primero observa, al final concluye):\n"
    "\"cuadros\": una lista de %(n)d palabras, una por imagen y en el mismo orden: \"bien\" si se ve claro, nítido y "
    "bien encuadrado lo que importa (los protagonistas o gente del evento de frente o de perfil, o un detalle "
    "bonito); \"borrosa\" si está desenfocada; \"barrida\" si está movida o barrida por un giro rápido; \"tapada\" si "
    "algo pegado a la cámara (una espalda, una cabeza, un brazo, un objeto) tapa buena parte; \"piso\" si apunta al "
    "suelo; \"techo\" si apunta al techo o al cielo; \"espaldas\" si de la gente solo se ven espaldas o nucas; "
    "\"sin_sujeto\" si no hay nada que mirar (gente cualquiera que pasa, una esquina, un encuadre sin intención); "
    "\"oscura\" si casi no se distingue nada.\n"
    "\"que_pasa\": una frase en español de 10 a 18 palabras que diga exactamente qué se ve y qué pasa: quién sale, "
    "qué hace y dónde. Si la toma es mala, dilo (por ejemplo: «cámara movida entre invitados de espaldas, no se ve "
    "a los novios»). No inventes lo que no se ve.\n"
    "\"quien\": el sujeto principal: \"novios\", \"novia\", \"novio\", \"festejada\", \"familia\", \"invitados\", "
    "\"objeto\" (un detalle: anillos, flores, pastel, vestido, mesa), \"lugar\" (decoración, salón, jardín, fachada, "
    "paisaje) o \"nadie\" si no se distingue un sujeto.\n"
    "\"plano\": \"gran_general\" (el lugar entero, la gente se ve pequeña), \"general\" (se ve el lugar y gente de "
    "cuerpo entero), \"medio\" (una o pocas personas de la cintura para arriba), \"primer_plano\" (una cara o un gesto "
    "de cerca) o \"detalle\" (un objeto o una parte).\n"
    "\"camara\": el MOVIMIENTO, comparando los cuadros: \"fija\" (casi no cambia el encuadre), \"paneo\" (gira o "
    "barre hacia un lado, o sube o baja), \"siguiendo\" (sigue a alguien que se mueve), \"suave\" (avanza o rodea "
    "despacio y estable, como con estabilizador), \"caminando\" (el que graba camina, cámara en mano) o "
    "\"desordenada\" (inestable, se mueve sin intención, cambia de un lado a otro).\n"
    "\"fase\": la parte del evento: \"preparativos\" (maquillaje, peinado, vestirse, el vestido, el traje), "
    "\"ceremonia\" (altar, votos, anillos, firma, bendición, salida de la ceremonia), \"sesion\" (retratos o poses de "
    "los protagonistas solos, antes o después de la ceremonia), \"recepcion\" (entrada al salón, primer baile o vals, "
    "brindis, discursos, pastel, mesas, cena) , \"fiesta\" (pista de baile, hora loca, bengalas, despedida) u \"otro\".\n"
    "\"papel\": \"A\" si es una TOMA PRINCIPAL: pasa algo del evento con sus protagonistas (los maquillan o peinan, se "
    "visten, la ceremonia, votos, anillos, firma, beso, entrada o salida, baile, pastel, brindis, alguien habla, "
    "abrazos, juegos); \"B\" si es una TOMA DE APOYO (B-roll): decoración, el lugar, flores, mesas, sillas vacías, el "
    "vestido, zapatos, anillos u objetos solos, paisaje, un detalle, invitados sueltos, o gente que solo posa.\n"
    "\"emocion\": un número del 1 al 5 por lo que se VE: 5 = un pico del video (lágrimas, un abrazo fuerte, la "
    "reacción al verse, el beso, euforia en la pista, risas a carcajadas); 4 = emoción clara (sonrisas grandes, "
    "miradas, aplausos); 3 = agradable pero tranquila; 2 = bonita pero fría (poses, objetos); 1 = sin emoción.\n"
    "\"veredicto\": \"buena\" si casi todos los cuadros están bien: foco bueno, movimiento con intención y una acción "
    "o emoción clara durante más de 2,5 segundos seguidos; \"recortar\" si tiene al menos 2 segundos útiles pero "
    "arranca o termina con la cámara acomodándose, alguien que cruza enfrente o desenfoque (los cuadros malos están "
    "en las puntas o son pocos); \"mala\" si no pasa nada que valga, está fuera de foco, quemada o con la cámara "
    "desordenada casi toda la toma (la mayoría de los cuadros con problemas).")
DETALLE_ORDEN = ("cuadros", "que_pasa", "quien", "plano", "camara", "fase", "papel", "emocion", "veredicto")
# los campos nuevos van ANTES del veredicto (primero observa, al final concluye)
DETALLE_ORDEN_2 = ("cuadros", "que_pasa", "quien", "accion", "plano", "camara", "fase", "clave", "papel", "emocion",
                   "mejor", "veredicto")
PROMPT_DETALLE_2 = (
    "\nAdemás, estos tres campos (\"accion\" va después de \"quien\"; \"clave\" después de \"fase\"; \"mejor\" antes "
    "de \"veredicto\"):\n"
    "\"accion\": lo que HACE la gente la mayor parte de la toma: \"bailan\" (se mueven al ritmo: vals, primer baile, "
    "pista, hora loca; estar de pie en la pista posando o platicando NO es bailar), \"posan\" (quietos y mirando a la "
    "cámara para la foto, solos o con invitados), \"hablan\" (alguien habla al micrófono, lee, da un discurso o le "
    "habla a la cámara), \"comen\" (sentados a la mesa: comen, beben o platican), \"caminan\" (entran, salen, "
    "desfilan o van de un lado a otro), \"ritual\" (el acto mismo: votos, anillos, firma, bendición, partir el "
    "pastel, lanzar el ramo, brindar), \"se_arreglan\" (maquillaje, peinado, vestirse), \"abrazan\" (abrazos, besos, "
    "saludos, felicitaciones) o \"nada\" (no hay gente o no hacen nada definido).\n"
    "\"clave\": si en la toma pasa uno de estos momentos del evento, cuál: %(claves)s; si ninguno, \"ninguno\".\n"
    "\"mejor\": el NÚMERO de la imagen (de 1 a %(n)d) con el mejor instante de la toma: el gesto, la risa, la mirada, "
    "el beso o el movimiento más bonito, bien enfocado.")
# (24-dic, mejora 2895, la persona: «mejora todas las IAs»; VISTO en la boda 62 con hojas de contacto: de 23 tomas
# «posan», 18 no posaban: la bendición de la familia, los novios de pie escuchando el brindis, un baile abrazados) a la
# lista le faltaba «están ahí, sin posar» y la IA caía en «posan», que para el armado es «la familia junta una vez» y
# una sonrisa que no cuenta. «observan» es eso; «posan» pide mirar a la cámara; «ritual» nombra también lo de familia.
ACCION_OBSERVAN = "observan"
_ACCION_ANTES = PROMPT_DETALLE_2[PROMPT_DETALLE_2.index("\"accion\": lo que HACE"):PROMPT_DETALLE_2.index("\"clave\": si en")]
_ACCION_NUEVA = (
    "\"accion\": lo que HACE la gente la mayor parte de la toma, por lo que se VE y no por el lugar: \"bailan\" (se "
    "mueven al ritmo, sueltos o abrazados: vals, primer baile, pista, hora loca), \"posan\" (SOLO si están quietos y "
    "MIRANDO A LA CÁMARA para la foto, solos, con la familia o con invitados, también en el altar o bajo un arco; si miran "
    "a otro lado NO posan), \"hablan\" (alguien "
    "habla o canta al micrófono, lee, da un discurso o le habla a la cámara), \"comen\" (sentados a la mesa: comen, "
    "beben o platican), \"caminan\" (entran, salen, desfilan o van de un lado a otro), \"ritual\" (un acto del evento, "
    "de iglesia o de familia, que está pasando: votos, anillos, firma, rezar, la misa o estar ante quien la oficia, una "
    "bendición —alguien les pone las manos, agua, pétalos o algo en la cabeza—, partir el pastel, lanzar el ramo o la "
    "liga, brindar), "
    "\"se_arreglan\" (maquillaje, peinado, vestirse), \"abrazan\" (abrazos, besos, saludos, felicitaciones, entregar "
    "un regalo), \"observan\" (de pie o sentados SIN posar y sin hacer nada de lo anterior: esperan, escuchan o miran "
    "lo que pasa) o \"nada\" (no hay gente).\n")


# (24-dic, mejora 2912) lo mismo en la «fase» de la toma vista de principio a fin
_FASE_ANTES = ("\"ceremonia\" (altar, votos, anillos, firma, bendición, salida de la ceremonia)",
               "\"recepcion\" (entrada al salón, primer baile o vals, brindis, discursos, pastel, mesas, cena)")
_FASE_NUEVA = ("\"ceremonia\" (religiosa o CIVIL, en iglesia, jardín, casa o salón, aunque se vean mesas puestas: entrada o "
               "cortejo por el pasillo, altar o mesa con el oficiante o el abogado, lecturas, votos, anillos, firma del acta, "
               "bendición del oficiante, beso, salida de la ceremonia)",
               "\"recepcion\" (ya DESPUÉS de la ceremonia: la familia bendiciendo a los novios en casa, entrada al salón a "
               "festejar, primer baile o vals, brindis, discursos, pastel, mesas, cena)")
assert all(x in PROMPT_DETALLE for x in _FASE_ANTES)
# (MEDIDO en 110 tomas de cuatro bodas: con solo lo de arriba seguía diciendo «en la recepción» del cortejo entre las mesas ya
# servidas —lo escribe en «que_pasa» y la fase la sigue—) si la hora dice que es la ceremonia, las mesas no la desmienten
FASE_MESAS = (
    "\nOJO: la ceremonia (religiosa o civil) a veces se hace en el MISMO salón o jardín de la cena, con las mesas ya puestas. "
    "Ver mesas, copas o manteles NO quiere decir que sea la recepción: sigue siendo la ceremonia si entran el novio, la novia, "
    "los padrinos o los niños por el pasillo, si alguien oficia, lee, bendice o firma, o si los novios escuchan ante una mesa. "
    "Es la recepción cuando ya comen, brindan, bailan o parten el pastel. No escribas «recepción» en \"que_pasa\" si no lo es.")
FASE_DE_CLAVE = ("votos", "anillos", "firma")  # con uno de estos momentos en la toma, la fase es la ceremonia
# (VISTO en la boda 62: la familia bendiciendo a los novios en casa, de noche, ya casados —13 tomas con «ceremonia»— corría el
# comienzo de la fiesta de las 17:49 a las 18:08) la bendición se da antes de salir de casa, en la ceremonia o al volver: no dice
# qué parte es, así que la fase es la de su hora
FASE_DE_LA_HORA = {"fiesta": "recepcion", "recepcion": "recepcion", "maquillaje": "preparativos", "preparativos": "preparativos"}



# (24-dic, mejora 2916) LA PREGUNTA PARTIDA: lo que es igual en todas las tomas del evento (~2.000 casillas de texto) va en un
# mensaje APARTE, delante, y el motor GGUF lo recuerda de una pregunta a la otra (servidor_llama._chat, «antes») y ya no lo lee;
# con las imágenes, solo lo de esta toma: cuántas son, sus segundos, la hora, las vecinas, lo que se oye y la nota técnica. (Poner
# TODO el texto delante no servía —9-dic, mejora 104: 97 → 100 s—: cambia en cada toma y no había nada que recordar)
_PARTIDA = (
    ("Las %(n)d imágenes son cuadros de UNA misma toma grabada a mano, EN ORDEN de tiempo, en los segundos %(seg)s (la toma "
     "dura %(dur)s s): las 2 primeras",
     "Las imágenes son cuadros de UNA misma toma grabada a mano, EN ORDEN de tiempo (cuántas son y en qué segundos se dice al "
     "final): las 2 primeras"),
    ("una lista de %(n)d palabras", "una lista de palabras"), ("una lista de %(n)d objetos", "una lista de objetos"),
    ("(de 1 a %(n)d)", "(1 = la primera)"))
PROMPT_ESTA_TOMA = ("\nESTA TOMA: son %(n)d imágenes, en los segundos %(seg)s; la toma dura %(dur)s s. \"cuadros\" lleva %(n)d "
                    "valores, uno por imagen y en su orden.")
_sabe_partida = {"base": None, "hasta": 0.0, "si": False}


def _partida(base):
    """¿El servidor que va a contestar sabe recibir aparte lo que no cambia de la pregunta? (solo servidor_llama desde el 24-dic:
    uno de una versión anterior, abierto por otro programa, lo ignoraría y contestaría sin la pregunta)."""
    if not base:
        return False
    if _sabe_partida["base"] != base or time.time() > _sabe_partida["hasta"]:
        try:
            si = bool(_pedir_uno("/api/version", timeout=3.0, base=base).get("antes"))
        except Exception:
            si = False
        _sabe_partida.update(base=base, hasta=time.time() + 60.0, si=si)
    return _sabe_partida["si"]


def acciones_validas():
    """Lo que la IA puede contestar en «accion»: con la 2895, también «observan»."""
    return DETALLE_ACCION + ((ACCION_OBSERVAN,) if mejoras.activa(2895) else ())


# (22-dic, mejora 2554) CADA imagen, mirada por sí sola: lo que se ve en ella y, después, su estado
_CUADROS_ANTES = "\"cuadros\": una lista de %(n)d palabras, una por imagen y en el mismo orden: \"bien\" si se ve"
_CUADROS_VE = (
    "\"cuadros\": una lista de %(n)d objetos, uno por imagen y en el mismo orden. Mira CADA imagen por sí sola: en una "
    "misma toma suele haber cuadros buenos y malos, no repitas el estado de la anterior sin mirarla. \"ve\": qué se ve en "
    "ESA imagen, en 3 a 7 palabras (quién sale y si se le ve la cara o está de espaldas, o qué hay); \"estado\": "
    "\"bien\" si se ve")
_EXIGE_ANTES = "sé EXIGENTE, una toma mala no entra al video."
_EXIGE_JUSTO = "un cuadro malo no entra al video, pero uno bueno tampoco se tira."
assert _CUADROS_ANTES in PROMPT_DETALLE and _EXIGE_ANTES in PROMPT_DETALLE


def forma_detalle():
    """(para medir la 2554) letras: r = cada imagen con su rótulo, v = «qué se ve» en cada una, j = sin «sé EXIGENTE»."""
    return os.environ.get("TRAILER_DETALLE_FORMA", "")


# (24-dic, mejora 2913; VISTO en los bancos «xv19» y «boda62») MOMENTOS QUE LE FALTABAN A LA LISTA: la 12B tiene que elegir una
# palabra de ella, y a la hora loca le ponía «ninguno», a la liga «brindis» y a los abuelos bendiciendo en casa, «pastel» o
# «votos». Quien lee «clave» ya las conocía (derivados.CLAVE_SUB, escenas_dia, escena_texto).
DETALLE_CLAVES_MAS = {"boda": ("bendicion", "liga", "hora_loca"), "xv": ("hora_loca",), "graduacion": ("hora_loca",),
                      "cumpleanos": ("hora_loca",)}
CLAVE_QUE_ES = {"bendicion": "la familia o el oficiante les ponen las manos, agua, pétalos o algo en la cabeza",
                "liga": "el novio le quita la liga a la novia o la lanza a los solteros",
                "hora_loca": "la pista llena con sombreros, antifaces, globos, espuma o animadores"}


def claves_de(tipo):
    t = str(tipo or "").lower()
    return tuple(DETALLE_CLAVES.get(t, DETALLE_CLAVE_OTRA)) + (
        DETALLE_CLAVES_MAS.get(t, ()) if mejoras.activa(2913) else ()) + ("ninguno",)


def _claves_dichas(tipo):
    """La lista de claves como va en la pregunta; las de la 2913, con lo que son."""
    mas = DETALLE_CLAVES_MAS.get(str(tipo or "").lower(), ()) if mejoras.activa(2913) else ()
    return ", ".join('"%s"%s' % (c, " (%s)" % CLAVE_QUE_ES[c] if c in mas else "") for c in claves_de(tipo)[:-1])


# (24-dic, mejora 2907; VISTO en el banco del XV 13-dic: en 3 a 5 de 20 tomas la quinceañera, de blanco y con corona, era «novia» o
# «novios») CADA EVENTO, CON SUS PROTAGONISTAS: en lo que no es una boda no hay novios, y en una boda no hay «festejada»
_QUIEN_ANTES = "\"quien\": el sujeto principal: \"novios\", \"novia\", \"novio\", \"festejada\", "
assert _QUIEN_ANTES in PROMPT_DETALLE
NO_ES_BODA = " (aunque vaya de blanco, con velo o corona, no es una novia: esto no es una boda)"


def quien_de(tipo):
    """Los protagonistas que la IA puede elegir en ese tipo de evento (sin tipo conocido, todos)."""
    t = str(tipo or "").lower()
    if t not in DETALLE_EVENTO or not mejoras.activa(2907):
        return DETALLE_QUIEN
    return tuple(q for q in DETALLE_QUIEN if q not in (("festejada",) if t == "boda" else ("novios", "novia", "novio")))


def _formato_detalle(n, tipo=None):
    if tipo is not None:                          # con los campos nuevos (mejora 19)
        f = _formato_detalle(n)
        f["properties"].update({
            "quien": {"type": "string", "enum": list(quien_de(tipo))},
            "accion": {"type": "string", "enum": list(acciones_validas())},
            "clave": {"type": "string", "enum": list(claves_de(tipo))},
            "mejor": {"type": "integer", "minimum": 1, "maximum": n}})
        f["properties"] = {k: f["properties"][k] for k in DETALLE_ORDEN_2}
        f["required"] = list(DETALLE_ORDEN_2)
        return f
    estado = {"type": "string", "enum": list(DETALLE_ESTADOS)}
    if "v" in forma_detalle():
        estado = {"type": "object", "properties": {"ve": {"type": "string", "maxLength": DETALLE_VE_LETRAS},
                                                   "estado": estado}, "required": ["ve", "estado"]}
    return {"type": "object", "properties": {
        "cuadros": {"type": "array", "items": estado, "minItems": n, "maxItems": n},
        "que_pasa": {"type": "string"},
        "quien": {"type": "string", "enum": list(DETALLE_QUIEN)},
        "plano": {"type": "string", "enum": list(DETALLE_PLANO)},
        "camara": {"type": "string", "enum": list(DETALLE_CAMARA)},
        "fase": {"type": "string", "enum": list(DETALLE_FASE)},
        "papel": {"type": "string", "enum": ["A", "B"]},
        "emocion": {"type": "integer", "minimum": 1, "maximum": 5},
        "veredicto": {"type": "string", "enum": list(DETALLE_VEREDICTO)}},
        "required": list(DETALLE_ORDEN)}


# (8-dic noche, mejora 3) casillas por imagen en la pasada «de principio a fin» (0 = las 280 de fábrica del modelo).
# Una toma de 12 cuadros pesa 4 400 casillas y solo caben 2 a la vez en 16 GB; con 140 caben 4.
try:
    DETALLE_CASILLAS = int(os.environ.get("TRAILER_DETALLE_CASILLAS", "0") or 0)
except ValueError:
    DETALLE_CASILLAS = 0
DETALLE_VE_LETRAS = 60         # (mejora 2554) lo más que escribe de lo que ve en cada imagen
DETALLE_CORTA_S = (3.0, 5.0)  # (mejora 1) menos de 3 s: 4 cuadros (2 del arranque y 2 del final); menos de 5 s: 5
CAMBIO_BITS = 12              # (mejora 9) dos muestras de la toma son «la misma vista» si su huella difiere en menos


def cambios_de(it):
    """(mejora 9) Los segundos del CENTRO de cada vista distinta de la toma, en orden, por la huella de cada medio
    segundo que ya midió el análisis (vista.hash): una toma fija de 40 s tiene UNA vista; un paneo, varias. Con eso el
    pase de detalle no mira cinco cuadros iguales del medio. None si la toma no trae huellas."""
    h = (it.get("vista") or {}).get("hash") or []
    dur = float(it.get("dur") or 0.0)
    if len(h) < 2 or dur <= 0:
        return None
    paso = dur / float(len(h))
    try:
        v = [int(x, 16) for x in h]
    except (TypeError, ValueError):
        return None
    tramos, a, ancla = [], 0, v[0]
    for k in range(1, len(v)):
        if bin(v[k] ^ ancla).count("1") > CAMBIO_BITS:
            tramos.append((a, k))
            a, ancla = k, v[k]
    tramos.append((a, len(v)))
    return [round((x + y) / 2.0 * paso, 2) for x, y in tramos]


def _corridos(tiempos, dur):
    """(mejora 27) Los mismos segundos con los del MEDIO corridos medio paso: la segunda mirada ve otros cuadros de la
    toma (los del arranque y el final quedan igual: son los que dicen dónde cortar)."""
    if len(tiempos) <= 4:
        return list(tiempos)
    medio = tiempos[2:-2]
    paso = (tiempos[-2] - tiempos[1]) / float(len(medio) + 1)
    tope = tiempos[-2] - 0.3
    return tiempos[:2] + [min(tope, t + paso / 2.0) for t in medio] + tiempos[-2:]


_VAGO = re.compile(r"^(una?s? |las? |los? )?(mujer|hombre|persona|personas|gente|ni[ñn]a|ni[ñn]o|invitad[oa]s?|"
                   r"escena|imagen|toma|lugar|evento)( .{0,14})?$", re.I)


def duda(x):
    """(mejora 27, «una segunda pregunta solo cuando duda») Lo que en un detalle dice que la IA no está segura, o ''.
    La respuesta se contradice (veredicto «buena» con la mitad de los cuadros mal, o «mala» con casi todos bien), deja
    sin contestar el veredicto, el papel o quién sale, o «qué pasa» es vago («Una mujer»)."""
    if not isinstance(x, dict):
        return ""
    est = [e for _t, e in (x.get("cuadros") or [])]
    n = len(est) or 1
    malos = sum(1 for e in est if e != "bien")
    v = x.get("veredicto") or ""
    if v == "buena" and malos * 2 >= n:
        return "dice buena con %d de %d cuadros mal" % (malos, n)
    if v == "mala" and malos * 3 <= n:
        return "dice mala con %d de %d cuadros bien" % (n - malos, n)
    falta = [k for k in ("veredicto", "papel", "quien") if not x.get(k)]
    if falta:
        return "sin " + ", ".join(falta)
    q = " ".join(str(x.get("que_pasa") or "").split()).strip(" .")
    if len(q.split()) < 4 or _VAGO.match(q):
        return "«qué pasa» vago (%s)" % (q or "vacío")
    return ""


def _mejor_de_dos(a, b):
    """(mejora 27) De la primera y la segunda mirada, la que no duda; si las dos dudan, la primera, con lo que dijo la
    segunda al lado. Si no coinciden en el veredicto y ninguna convence, «recortar» (ni entera ni fuera)."""
    if not isinstance(b, dict):
        return dict(a, duda=duda(a), segunda="sin respuesta")
    da, db = duda(a), duda(b)
    if not db:
        return dict(b, duda="", segunda="resolvió: %s" % da)
    r = dict(a, duda=da, segunda="también duda: %s" % db)
    if a.get("veredicto") and b.get("veredicto") and a["veredicto"] != b["veredicto"]:
        r["veredicto"] = "recortar"
        r["sirve"] = True
        r["mala"] = False
    for k in ("veredicto", "papel", "quien", "plano", "camara", "fase"):
        if not r.get(k) and b.get(k):
            r[k] = b[k]
    return r


def tiempos_detalle(dur, cambios=None):
    """Los segundos que se miran de una toma, según lo que dura: siempre 2 del arranque y 2 del final; del medio, los
    que toquen (menos de 8 s: 6 cuadros en total; de 8 a 25 s: uno cada 2 s; más larga: uno cada 3,5 s; a lo sumo 12).
    (mejoras 1 y 9) Las muy cortas, 4 o 5; y con `cambios` (cambios_de), del medio solo un cuadro por vista distinta."""
    dur = float(dur)
    borde = min(DETALLE_BORDE_S, dur * 0.1)
    seg = min(DETALLE_SEGUNDO_S, dur * 0.18)
    n = DETALLE_CUADROS[0] if dur < 8.0 else int(round(dur / (DETALLE_CADA_S[0] if dur <= 25.0 else DETALLE_CADA_S[1])))
    n = max(DETALLE_CUADROS[0], min(DETALLE_CUADROS[1], n))
    if mejoras.activa(1):
        n = 4 if dur < DETALLE_CORTA_S[0] else 5 if dur < DETALLE_CORTA_S[1] else n
    medio = n - 4
    ini, fin = seg, dur - seg
    parejos = [ini + (fin - ini) * (k + 1) / float(medio + 1) for k in range(medio)]
    if medio > 1 and cambios and mejoras.activa(9):
        vistas = [t for t in cambios if ini + 0.5 < t < fin - 0.5]
        if len(vistas) < medio:                  # menos vistas que cuadros: uno por vista (al menos el del centro)
            parejos = vistas or [dur / 2.0]
    return [borde, seg] + parejos + [dur - seg, dur - borde]


def _seg_es(x):
    return ("%.1f" % float(x)).rstrip("0").rstrip(".").replace(".", ",")


PROMPT_NOTA = (
    "\nNOTA TÉCNICA (medido por el programa en cada medio segundo de la toma ENTERA, también entre un cuadro y otro; "
    "de noche o con luces fuertes el enfoque medido puede equivocarse): %s. Tenlo en cuenta junto con lo que ves: si "
    "un cuadro cae en uno de esos tramos y se ve mal, márcalo; y cuenta esos tramos en el veredicto.")


# (24-dic, mejora 2908) EL ENFOQUE MEDIDO NO ES DE FIAR, EL MOVIMIENTO SÍ: el programa mide «desenfocada» de noche, con luces o contra
# un fondo claro, y la IA a veces lo COPIABA: VISTO en el banco del XV 13-dic, el brindis de la festejada con sus papás y el paneo
# al pastel, nítidos, «borrosa» en sus 12 cuadros y la toma, mala entera (fuera del armado). Ya probado: decirle que TODA la nota
# es solo una pista la vuelve blanda (deja pasar 9 de 25 tomas con basura en vez de 4)
PROMPT_NOTA_FOCO = (
    "\nNOTA TÉCNICA (medido por el programa en cada medio segundo de la toma ENTERA, también entre un cuadro y otro): %s. Lo "
    "«movida», «acomodando la cámara» y «grabada sin querer» es de fiar: cuéntalo en el veredicto aunque el cuadro se vea bien. Lo "
    "«desenfocada» se equivoca de noche, con luces o con un fondo claro: marca \"borrosa\" solo el cuadro que TÚ ves borroso.")
NOTA_FOCO_PARTE = 0.5         # si lo «desenfocada» tapa al menos esta parte de la toma, no se le dice: o es la medida la que se
#                               equivoca (la carpa de noche, un vestido blanco), o la IA lo ve ella misma en cada cuadro


def _nota_sin_foco(nota, dur):
    """(mejora 2908) La nota técnica sin lo «desenfocada» cuando tapa media toma o más; lo movido se queda."""
    partes, seg = [], 0.0
    for p in str(nota or "").split(";"):
        m = re.match(r"\s*(.+?) en ([\d.,]+)-([\d.,]+) s", p)
        if m and "desenfocada" in m.group(1):
            seg += float(m.group(3).replace(",", ".")) - float(m.group(2).replace(",", "."))
        partes.append(p.strip())
    if not dur or seg < NOTA_FOCO_PARTE * float(dur):
        return nota
    out = []
    for p in partes:
        que, en, resto = p.partition(" en ")
        que = " y ".join(x for x in que.split(" y ") if x != "desenfocada")
        if que:
            out.append(que + en + resto)
    return "; ".join(out)


PROMPT_OYE = (
    "\nLO QUE SE OYE en la toma (transcrito por el programa; sirve para saber qué pasa, la fase y la emoción, pero "
    "los cuadros y el veredicto se juzgan por la IMAGEN): %s.")
PROMPT_MOMENTO = (
    "\nPor la hora del archivo, la toma sería de: %s (la hora puede fallar: si la imagen muestra otra cosa, manda la "
    "imagen).")
# (mejora 28) lo que eran la toma de antes y la de después, por el orden de grabación: orienta la fase
PROMPT_VECINAS = (
    "\nPor el orden de grabación, la toma ANTERIOR era: «%s»; la SIGUIENTE: «%s» (solo orienta la parte del evento; "
    "lo que ves en ESTA toma manda).")


def detalle(ruta, dur, log=None, tipo="xv", base=None, nota="", oye="", momento="", antes="", despues="",
            cambios=None, corrido=False):
    """La toma vista de principio a fin: {"v", "cuadros": [[segundo, estado], ...], "que_pasa", "quien", "plano",
    "camara" (el movimiento), "fase", "papel": "A" | "B", "emocion": 1-5, "veredicto": buena | recortar | mala,
    "sirve", "inicio": bool, "final": bool, "ini_s", "fin_s" (segundos que sobran al arrancar y al terminar), "mala":
    bool, "ia": con qué IA}; None si la IA contestó algo roto, False si no contestó (se pregunta la próxima vez).
    base: el servidor de la IA grande (Gemma 4 12B) ya encendido (detalles). nota: lo que las medidas de cada medio
    segundo ven mal en la toma entera (receta.notas_tecnicas), para lo que pasa entre cuadro y cuadro."""
    nombre = MODELO_GEMMA if base else modelo(log)
    dur = float(dur or 0.0)
    if not nombre or dur <= 0:
        return False
    tiempos = tiempos_detalle(dur, cambios)
    if corrido:                                  # (mejora 27) la segunda mirada: otros cuadros del medio
        tiempos = _corridos(tiempos, dur)
    n = len(tiempos)
    nuevos = mejoras.activa(19)                  # accion, clave y mejor
    imgs = []
    for f in cuadros(ruta, tiempos):
        try:
            imgs.append(f.result())
        except Exception:
            imgs.append(None)
    falta = [i for i, x in enumerate(imgs) if not x]
    if falta and len(falta) <= 2 and len(imgs) == n:
        # (14-dic, VISTO en la boda 14-nov: VIDEO HORIZONTAL 087, el archivo dice 73,11 s y su video acaba a los 72,67:
        # el último cuadro, pedido a los 72,7, no existe y la toma quedaba «sin respuesta» en CADA armado) el cuadro
        # que falta, medio segundo antes (y el segundo que se le dice a la IA, el de ese cuadro)
        tiempos = list(tiempos)
        otra_vez = [max(0.0, tiempos[i] - 0.6, (tiempos[i - 1] + 0.05) if i else 0.0) for i in falta]
        for i, t2, f in zip(falta, otra_vez, cuadros(ruta, otra_vez)):
            try:
                imgs[i] = f.result()
            except Exception:
                imgs[i] = None
            if imgs[i]:
                tiempos[i] = t2
    if len(imgs) != n or not all(imgs):          # sin todos no se sabe cuál es el arranque y cuál el final
        return False
    evento = DETALLE_EVENTO.get(str(tipo or "").lower()) or "un evento (boda, quinceañera, bautizo o fiesta)"
    forma, pregunta = forma_detalle(), PROMPT_DETALLE
    de_todo = otro.es(tipo)                      # (24-dic) un «Otro»: la misma mirada, sin una fiesta (vision_otro)
    if de_todo:
        evento, pregunta, momento = vision_otro.EVENTO, vision_otro.PROMPT_DETALLE, ""
    if nuevos and quien_de(tipo) != DETALLE_QUIEN:
        pregunta = pregunta.replace(_QUIEN_ANTES, "\"quien\": el sujeto principal: " + "".join(
            "\"%s\", " % q for q in quien_de(tipo) if q in ("novios", "novia", "novio", "festejada")))
        if str(tipo or "").lower() == "xv":
            evento += NO_ES_BODA
    if mejoras.activa(2912):
        for viejo, nuevo in zip(_FASE_ANTES, _FASE_NUEVA):
            pregunta = pregunta.replace(viejo, nuevo)

    if "v" in forma:
        pregunta = pregunta.replace(_CUADROS_ANTES, _CUADROS_VE)
    if "j" in forma:
        pregunta = pregunta.replace(_EXIGE_ANTES, _EXIGE_JUSTO)
    de_esta = {"evento": evento, "n": n, "dur": _seg_es(dur), "seg": ", ".join(_seg_es(t) for t in tiempos)}
    # (2916) lo fijo, aparte y delante; con las imágenes, lo de esta toma
    partida = mejoras.activa(2916) and _partida(base or _propio["url"])
    if partida:
        for viejo, nuevo in _PARTIDA:
            pregunta = pregunta.replace(viejo, nuevo)
    texto = pregunta % de_esta
    if mejoras.activa(4):                        # respuesta más corta: escribir es lo que más tarda (medido)
        texto = texto.replace("una frase en español de 10 a 18 palabras", "una frase en español de 8 a 13 palabras")
    if nuevos:
        mas_campos = PROMPT_DETALLE_2.replace(_ACCION_ANTES, _ACCION_NUEVA) if mejoras.activa(2895) else PROMPT_DETALLE_2
        if de_todo:
            mas_campos = vision_otro.PROMPT_DETALLE_2
        if partida:
            for viejo, nuevo in _PARTIDA:
                mas_campos = mas_campos.replace(viejo, nuevo)
        texto += mas_campos % {"n": n, "claves": _claves_dichas(tipo)}
    fijo = ""
    if partida:
        fijo, texto = texto, PROMPT_ESTA_TOMA % de_esta
    if momento:
        texto += PROMPT_MOMENTO % str(momento)[:40]
        if mejoras.activa(2912) and str(momento).strip().lower() in ("ceremonia", "iglesia"):
            texto += FASE_MESAS
    if (antes or despues) and mejoras.activa(28):
        texto += PROMPT_VECINAS % (str(antes or "no se sabe")[:70], str(despues or "no se sabe")[:70])
    if oye:
        texto += PROMPT_OYE % str(oye)[:500]
    if nota and mejoras.activa(2908):
        nota = _nota_sin_foco(nota, dur)
    if nota:
        texto += (PROMPT_NOTA_FOCO if mejoras.activa(2908) else PROMPT_NOTA) % str(nota)[:400]
    cuerpo = {"model": nombre, "stream": False, "format": _formato_detalle(n, tipo if nuevos else None),
              "keep_alive": "10m",
              "options": {"temperature": 0, "num_predict": 240 + (36 if "v" in forma else 8) * n + (40 if nuevos else 0),
                          "num_ctx": NUM_CTX},
              "messages": [{"role": "user", "content": texto, "images": imgs}]}
    if fijo:
        cuerpo["messages"][0]["antes"] = fijo
    if "r" in forma:
        cuerpo["messages"][0]["rotulos"] = ["Imagen %d (segundo %s):" % (k + 1, _seg_es(t)) for k, t in enumerate(tiempos)]
    casillas = DETALLE_CASILLAS or (140 if mejoras.activa(3) else 0)
    if casillas and grande():                    # (mejora 3) solo lo entiende nuestro servidor de la grande
        cuerpo["options"]["image_tokens"] = casillas
    pedir = (lambda c: _pedir_uno("/api/chat", c, timeout=600.0, base=base)) if base else \
        (lambda c: _pedir("/api/chat", c, timeout=300.0))
    try:
        try:
            d = json.loads(pedir(cuerpo)["message"]["content"])
        except (ValueError, KeyError, TypeError):
            cuerpo["options"] = dict(cuerpo["options"], seed=7, temperature=0.2)
            d = json.loads(pedir(cuerpo)["message"]["content"])
    except Exception as ex:
        return False if isinstance(ex, (OSError, TimeoutError)) else None
    if not isinstance(d, dict):
        return None
    ve = [str(x.get("ve") or "") for x in d.get("cuadros") or [] if isinstance(x, dict)]
    est = [str(x.get("estado") if isinstance(x, dict) else x).strip().lower() for x in (d.get("cuadros") or [])][:n]
    if len(est) != n or any(x not in DETALLE_ESTADOS for x in est):
        return None

    def de(clave, validos):
        x = str(d.get(clave) or "").strip().lower()
        return x if x in validos else ""
    malo = [x != "bien" for x in est]
    ini_s = fin_s = 0.0
    if malo[0]:                                  # el arranque: hasta medio camino del primer cuadro bueno
        ini_s = (tiempos[1] + 1.0) if malo[1] else (tiempos[0] + tiempos[1]) / 2.0
    if malo[-1]:
        fin_s = (dur - tiempos[-2] + 1.0) if malo[-2] else dur - (tiempos[-2] + tiempos[-1]) / 2.0
    veredicto = de("veredicto", DETALLE_VEREDICTO)
    try:
        emocion = max(1, min(5, int(round(float(d.get("emocion"))))))
    except (TypeError, ValueError):
        emocion = None
    papel = str(d.get("papel") or "").strip().upper()[:1]
    mas = {}
    if len(ve) == n and os.environ.get("TRAILER_DETALLE_VE"):
        mas["ve"] = ve
    if nuevos:
        mas = {**mas, "v2": DETALLE_V2, "accion": de("accion", acciones_validas()), "clave": de("clave", claves_de(tipo))}
        if mejoras.activa(2912) and mas["clave"] in FASE_DE_CLAVE and de("fase", DETALLE_FASE) in ("recepcion", "fiesta"):
            d["fase"] = "ceremonia"              # se contradice: nadie firma el acta ni se pone los anillos en la cena
        elif mas["clave"] == "bendicion" and "bendicion" in DETALLE_CLAVES_MAS.get(str(tipo or "").lower(), ()) and \
                de("fase", DETALLE_FASE) == "ceremonia":
            d["fase"] = FASE_DE_LA_HORA.get(str(momento or "").strip().lower(), "ceremonia")
        try:
            k_m = int(d.get("mejor"))
            # (VISTO en el banco, 8-dic: en 5 de 20 tomas dijo «la imagen 1», casi todas largas: es su respuesta por
            # no elegir) la primera imagen de una toma de 6 cuadros o más no cuenta como «el mejor instante»
            if 1 <= k_m <= n and not (k_m == 1 and n >= 6):
                mas["mejor_s"] = round(tiempos[k_m - 1], 2)
        except (TypeError, ValueError):
            pass
    return dict(mas, **_detalle_leido(tiempos, est, d, de, dur, malo, ini_s, fin_s, veredicto, emocion, papel, n,
                                      base))


def _detalle_leido(tiempos, est, d, de, dur, malo, ini_s, fin_s, veredicto, emocion, papel, n, base):
    return {"v": DETALLE_V, "cuadros": [[round(t, 2), e] for t, e in zip(tiempos, est)],
            "que_pasa": " ".join(str(d.get("que_pasa") or "").split())[:180],
            "quien": de("quien", DETALLE_QUIEN), "plano": de("plano", DETALLE_PLANO),
            "camara": de("camara", DETALLE_CAMARA), "fase": de("fase", DETALLE_FASE),
            "papel": papel if papel in ("A", "B") else "", "emocion": emocion, "veredicto": veredicto,
            "sirve": veredicto != "mala", "inicio": not malo[0], "final": not malo[-1],
            "ini_s": round(ini_s, 2), "fin_s": round(fin_s, 2),
            "mala": bool(veredicto == "mala" and sum(malo) >= DETALLE_MALA_PARTE * n),
            "ia": "12B" if (base or grande()) and not mediana() else "E4B"}


SEGUNDAS = [0, 0]             # (mejora 27) tomas preguntadas dos veces por duda, y cuántas quedaron resueltas
DETALLE_A_LA_VEZ_12B = max(1, int(os.environ.get("TRAILER_DETALLE_A_LA_VEZ", "4") or 4))   # tomas a la vez con la 12B


def detalles(pedidos, log=None, tipo="xv", al_toma=None):
    """[(ruta, dur, nota técnica, lo que se oye, momento por la hora)] -> [detalle por toma] con la IA GRANDE (Gemma 4 12B: juzga mejor que la E4B si un cuadro sirve),
    o None si no hay 12B o no cabe en la tarjeta (entonces se pregunta toma por toma con detalle()).
    al_toma(k, detalle): al contestar cada toma (para guardar sobre la marcha: si se corta, lo visto no se pierde)."""
    if not pedidos:
        return None
    SEGUNDAS[:] = [0, 0]
    with _Servidor12b(log) as url:
        if not url:
            return None

        def ver(k):
            rutas.revisar_parada()                # «Cancelar»
            p = tuple(pedidos[k]) + ("", "", "", "", "", None)
            r = detalle(p[0], p[1], log, tipo, base=url, nota=p[2], oye=p[3], momento=p[4], antes=p[5],
                        despues=p[6], cambios=p[7])
            if isinstance(r, dict) and mejoras.activa(27) and duda(r):
                # (mejora 27) duda: se le pregunta otra vez con otros cuadros del medio y se queda la que convence
                r2 = detalle(p[0], p[1], log, tipo, base=url, nota=p[2], oye=p[3], momento=p[4], antes=p[5],
                             despues=p[6], cambios=p[7], corrido=True)
                r = _mejor_de_dos(r, r2 if isinstance(r2, dict) else None)
                SEGUNDAS[0] += 1
                SEGUNDAS[1] += not r.get("duda")
            if al_toma is not None:
                al_toma(k, r)
            return r
        with ThreadPoolExecutor(DETALLE_A_LA_VEZ_12B) as ex:
            return list(ex.map(ver, range(len(pedidos))))


# (1.6.0) LA MIRADA: que la imagen final y las fotos de la intro no salgan con los ojos cerrados (la persona eligio esta
# mejora: «foto final sin ojos cerrados»). Solo para unas pocas fotos (las mejores candidatas, analizar_material.
# _miradas_con_ia), con la GPU libre, y queda en el cache («mirada»).
MIRADA_V = 1
PROMPT_MIRADA = (
    "Foto de un evento (boda, quinceañera o bautizo). Mira a la persona principal (la más grande o la del centro; si es "
    "una pareja, a los dos). Responde SOLO un JSON con:\n"
    "\"ojos\": \"abiertos\" si tiene los ojos abiertos, \"cerrados\" si los tiene cerrados o a medio cerrar (parpadeando o "
    "con los ojos entrecerrados), \"no_se_ve\" si no se le ve bien la cara;\n"
    "\"sonrie\": true si sonríe o se ve feliz; false si no;\n"
    "\"mira\": true si mira a la cámara; false si no.")
FORMATO_MIRADA = {"type": "object", "properties": {
    "ojos": {"type": "string", "enum": ["abiertos", "cerrados", "no_se_ve"]}, "sonrie": {"type": "boolean"},
    "mira": {"type": "boolean"}}, "required": ["ojos", "sonrie", "mira"]}


def mirada(ruta, log=None):
    """{"v", "ojos": abiertos|cerrados|no_se_ve, "sonrie", "mira"} de una foto, o None (sin IA local o si falla)."""
    nombre = modelo()
    img = _foto(ruta) if nombre else None
    if not img:
        return None
    cuerpo = {"model": nombre, "stream": False, "format": FORMATO_MIRADA, "keep_alive": "10m",
              "options": {"temperature": 0, "num_predict": 60, "num_ctx": NUM_CTX},
              "messages": [{"role": "user", "content": PROMPT_MIRADA, "images": [img]}]}
    try:
        d = json.loads(_pedir("/api/chat", cuerpo, timeout=120.0)["message"]["content"])
    except Exception as ex:
        if log:
            log("Aviso: la IA local no pudo ver la mirada en %s (%s)" % (os.path.basename(ruta), str(ex)[:80]))
        return None
    ojos = str(d.get("ojos") or "").strip().lower()
    return {"v": MIRADA_V, "ojos": ojos if ojos in ("abiertos", "cerrados", "no_se_ve") else "no_se_ve",
            "sonrie": _si(d.get("sonrie")), "mira": _si(d.get("mira"))}


def _si(x):
    return x is True or str(x).strip().lower() in ("true", "si", "sí", "yes", "1")

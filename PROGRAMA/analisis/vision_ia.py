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
            v = _pedir_uno("/api/version", timeout=1.0, base="http://127.0.0.1:%d" % PUERTO_GEMMA)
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


def cuadros(ruta, tiempos, lado=448, sin_tarjeta=False):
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


# (2-dic, la persona: «si se traba y no responde en 10 o 20 segundos reinicia») VIGILANTE de la IA local: con el modelo
# ya caliente (contestó hace menos de CALIENTE_S) un cuadro tarda ~1-4 s; si una pregunta pasa IA_TRABADA_S sin
# respuesta, el servidor está trabado: se apaga (Gemma propio u Ollama propio; nunca el Ollama del usuario), se anota
# «VIGILANTE:» en el registro y se vuelve a encender (_volver_ia). En frío (cargando 9 GB) vale el plazo de siempre.
IA_TRABADA_S = float(os.environ.get("TRAILER_IA_TRABADA_S", 20))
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
        return _pedir_chat(camino, cuerpo, timeout, base)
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
    plazo = min(timeout, IA_TRABADA_S * fila) if caliente else timeout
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
    _gemma["chica"] = None
    if _propio["url"] == _gemma["url"]:
        _propio["url"] = None
    _gemma["url"] = None
    if p is not None:
        try:
            __import__("apagar").matar_arbol(p.pid)   # (29-nov) con su hijo, el que tiene el modelo en la tarjeta
        except Exception:
            try:
                p.kill()
            except OSError:
                pass


def _arrancar_gemma(log=None):
    """Enciende el servidor de Gemma 4 (si CineCaptions la tiene) y deja las preguntas yendo ahi. True si quedo."""
    if _gemma["no"]:
        return False
    try:                        # (30-nov, revision) motor.calentar_ia() podia cargar Gemma (~9 GB) en un equipo liviano
        import rendimiento      # antes de que el analisis la apagara
        if rendimiento.liviano():
            _gemma["no"] = True
            return False
        ok, motivo = rendimiento.ia_grande()     # (1.9.28) IAs chicas por defecto: Gemma solo con tarjeta grande y libre
        if not ok:
            antes, _gemma["motivo"] = _gemma.get("motivo"), motivo
            if log and antes != motivo:
                log("Sin IA grande (%s): ven las tomas las IAs chicas (vista ligera, caras, CLIP)." % motivo)
            return False
    except Exception:
        pass
    url = "http://127.0.0.1:%d" % PUERTO_GEMMA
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
        if not vivo():
            hay = gemma_cinecaptions()
            if not hay:
                return False
            py, snap = hay
            libs = _libs_gemma(py, log)
            if libs is None:
                return False
            try:
                _gemma["proc"] = _popen_ajeno([py, rutas.codigo("servidor_gemma.py"), "--puerto", str(PUERTO_GEMMA),
                                               "--modelo", snap, "--libs", libs, "--padre", str(os.getpid())],
                                              errores=os.path.join(os.path.dirname(rutas.REGISTRO), "gemma.log"))
            except OSError:
                return False
            import atexit
            atexit.register(_apagar_gemma)
            for _ in range(40):
                time.sleep(0.5)
                if vivo() or _gemma["proc"].poll() is not None:
                    break
            if not vivo():
                _apagar_gemma()
                return False
        _gemma["url"] = _propio["url"] = url
        return True


def modelo(log=None):
    """El modelo que ve las tomas: Gemma 4 de CineCaptions si esta; si no, el mejor de vision instalado en Ollama; o
    None (sin ninguno de los dos)."""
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
            log("IA local para ver las tomas: Gemma 4 %s (%s)" % (
                "E2B, la chica: la mitad de memoria de video" if gemma_chica() else "E4B",
                __import__("ia_propia").origen((gemma_cinecaptions() or ("",))[0])))
        return _estado["modelo"]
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


def _foto(ruta, lado=448):
    """La foto, derecha (EXIF) y chica, en JPEG base64. (Con ffmpeg y -ss, una foto sale vacia.)"""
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


def _vram_por_programa():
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
    for _ in range(5):                           # hijos, nietos...
        propios |= {pid for pid, (padre, _n) in procs.items() if padre in propios}
    sumas = {}
    for pid, b in por_pid.items():
        if pid in propios or pid not in procs:
            continue
        exe = procs[pid][1]
        if exe.lower() == "dwm.exe" and b / 2.0 ** 30 >= DWM_FUGA_GB:
            sumas[DWM_NOMBRE] = sumas.get(DWM_NOMBRE, 0) + b / 2.0 ** 30
            continue
        if exe.lower() in ("dwm.exe", "explorer.exe", "csrss.exe"):
            continue
        nombre = next((amable for clave, amable in PESADOS_GPU if clave.lower() in exe.lower()),
                      re.sub(r"\.exe$", "", exe, flags=re.I))
        sumas[nombre] = sumas.get(nombre, 0) + b / 2.0 ** 30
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
    ajenos = _vram_por_programa()                # (4-dic) quién la tiene DE VERDAD, sin contar la IA de este programa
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
    ajenos = _vram_por_programa() or []
    dwm = next((gb for n, gb in ajenos if n == DWM_NOMBRE), None)
    if dwm is None:
        return False
    log("AVISO: %s retiene %s GB de la memoria de video (pasa tras muchas horas encendida): la IA y el render van "
        "varias veces más lentos. Para ir rápido, %s." % (DWM_NOMBRE, ("%.1f" % dwm).replace(".", ","), DWM_ARREGLO))
    return True


TARJETA_LLENA = 0.92             # parte de la memoria de video ocupada desde la que Gemma ya no «cabe»
GEMMA_GB = 11.0                  # (4-dic, MEDIDO) Gemma trabajando: 9,4 GB al cargar, 11 revisando (12,2 con 8 juntas)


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
                    lleno = sum(gb for _n, gb in ajenos) + GEMMA_GB > m[1] * TARJETA_LLENA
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
    for base in {URL, "http://127.0.0.1:%d" % PUERTO_PROPIO, "http://127.0.0.1:%d" % PUERTO_GEMMA}:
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


def estado():
    """(texto para Ajustes, accion: None | "modelo" | "ollama"). Para la ventana (en un hilo)."""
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
def _cuadro(ruta, t, lado=448, sin_tarjeta=False):
    base = ["-ss", "%.2f" % max(0.0, t), "-i", ruta, "-frames:v", "1",
            "-vf", "scale=%d:%d:force_original_aspect_ratio=decrease" % (lado, lado),
            "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"]
    if _hw["fallos"] < 3 and not sin_tarjeta:
        # (4-dic, MEDIDO con 6 a la vez como en el análisis: «cuda» reserva 337 MB de la tarjeta POR ffmpeg —2,6 GB con
        # varios a la vez, justo mientras Gemma revisa: la tarjeta se desbordaba y Gemma dejaba de contestar— y no es
        # más rápido (0,118 s por cuadro; «auto» 63 MB, el procesador 0,112 s): «auto», como el resto del programa
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-hwaccel", "auto"] + base,
                           capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
        if r.returncode == 0 and r.stdout:
            _hw["fallos"] = 0
            _guardar_cuadro(ruta, t, r.stdout)
            return base64.b64encode(r.stdout).decode()
        _hw["fallos"] += 1
    # (5-dic) con el procesador, 2 hilos por ffmpeg: varios a la vez decodificando 4K con TODOS los núcleos cada uno
    # dejaban el procesador al 100 % y Windows trabado
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "2"] + base,
                       capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
    if r.returncode == 0 and r.stdout:
        _guardar_cuadro(ruta, t, r.stdout)
    return base64.b64encode(r.stdout).decode() if r.returncode == 0 and r.stdout else None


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
    return os.path.join(CARPETA_CUADROS, "%s_%d" % (nombre, tam))


def _guardar_cuadro(ruta, t, jpg):
    d = _dir_cuadros(ruta)
    if not d:
        return
    try:
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "%07.1f.jpg" % max(0.0, t))
        if not os.path.exists(p):
            with open(p + ".tmp", "wb") as f:
                f.write(jpg)
            os.replace(p + ".tmp", p)
            _listas.pop(d, None)
    except OSError:
        pass


def cuadro_guardado(ruta, t, tolerancia=1.6):
    """La ruta del cuadro guardado mas cercano a ese segundo (a menos de `tolerancia`), o None."""
    d = _dir_cuadros(ruta)
    if not d or not os.path.isdir(d):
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
           "estorbo": "algo pegado al lente tapa un costado", "sin_cabeza": "gente sin cabeza",
           "sin_cara": "no se ve ninguna cara",
           "texto_encima": "marca de agua, logo o pantalla"}       # (8-dic, mejora 44)
# en cada cuadro solo interesan los momentos clave (para saber EN QUE SEGUNDO estan): la lista entera de etiquetas hacia
# la respuesta larga y lenta («vestido, traje, zapatos» en casi todos)
MOMENTOS_CLAVE = ("beso", "anillos", "votos", "primer_baile", "pastel", "brindis", "entrada", "lagrimas", "risas", "baile")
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


def motivo_cuadro(d):
    """'' si el cuadro sirve; si no, la razon (una clave de MOTIVOS). La regla de la persona: si sale gente, se le tiene
    que ver la cara; sin cabeza, solo cuerpo, de espaldas o algo raro, fuera."""
    apunta = str(d.get("apunta") or "nada").strip().lower()
    if apunta not in APUNTA_BIEN:
        return apunta if apunta in APUNTA else "nada"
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


def _cuerpo_instante(nombre, img):
    return {"model": nombre, "stream": False, "format": FORMATO_INSTANTE, "keep_alive": "10m",
            "options": {"temperature": 0, "num_predict": 160, "num_ctx": NUM_CTX},
            "messages": [{"role": "user", "content": PROMPT_INSTANTE, "images": [img]}]}


def _ver_cuadro(nombre, img):
    d = json.loads(_pedir("/api/chat", _cuerpo_instante(nombre, img), timeout=120.0)["message"]["content"])
    return _leer_instante(d, img)


def _leer_instante(d, img):
    """(etiquetas, motivo) de la respuesta de la IA a PROMPT_INSTANTE."""
    et = [e for e in (str(x).strip().lower().replace(" ", "_") for x in d.get("etiquetas") or []) if e in MOMENTOS_CLAVE]
    motivo = motivo_cuadro(d)
    if motivo == "sin_cabeza" and _cara_clara(img):
        motivo = ""
    if not motivo and _si(d.get("sonrie")) and _si(d.get("cara")):
        et.append("sonrisa")                     # (v6) el armado prefiere cortar donde la persona sonrie
    return et, motivo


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
    if MODO_VISTA != "grande":
        try:
            import vista_ligera
            ligera = vista_ligera.disponible()
        except Exception:
            ligera = False
    nombre = None if (MODO_VISTA == "ligera" and ligera) else modelo(log)
    return nombre, ligera


_cuenta_lock = threading.Lock()


def _contar(quien):
    with _cuenta_lock:
        CUENTA_VISTA[quien] += 1


def _ver_en_cascada(nombre, ligera, img):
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
        r = _ver_cuadro(nombre, img)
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
        return _ver_en_cascada(nombre, ligera, img) if img else None
    def pedir(t):
        n = a_la_vez()                            # (4-dic) un pozo por tamaño: si el servidor pasa a 8, crece
        return _pozo("modelo%d" % n, n).submit(ver, cuadros(ruta, [t])[0])

    pedidos, fallos = [0], [0]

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
    if not nombre and pedidos[0] and MODO_VISTA != "ligera":
        out.por = "ligera"
    return out


class Instantes(list):
    """(7-dic, VISTO en la boda 28-nov: la E4B se reinició a las 11:47 con la tarjeta llena y no volvió —«solo 9,4 GB de
    video libres»—; las tomas que se revisaron DESPUÉS las juzgó solo la vista ligera, se guardaron como vistas por la
    grande y dieron «0 momentos clave» en 256 cuadros) La lista de instantes; por = "ligera" si la IA grande no estaba
    al mirarla: así queda marcada (ia["instantes_por"]) y se repasa con la grande (analizar_material._repasar_con_grande)."""
    por = None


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
        if rendimiento.liviano():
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


def _cuadro_de(ruta, t):
    """El cuadro de ese segundo: el que ya se guardó en la revisión cuadro por cuadro o, si no está, con ffmpeg."""
    g = cuadro_guardado(ruta, t, tolerancia=0.2)
    if g:
        try:
            with open(g, "rb") as f:
                return base64.b64encode(f.read()).decode()
        except OSError:
            pass
    return _cuadro(ruta, t)


def segunda_mirada(pedidos, log=None, al_cuadro=None):
    """[(ruta, segundo)] -> [(etiquetas, motivo) o None por cuadro] con Gemma 4 12B, o None si no hay 12B o no cabe.
    Apaga antes la E4B (no caben las dos) y la 12B al terminar; la E4B vuelve sola si se le pregunta otra cosa."""
    hay = gemma_12b() if pedidos else None
    if not hay:
        return None
    py, carpeta = hay
    libs, extra = _libs_gemma(py, log), _libs_12b(py, log)
    if libs is None or extra is None:
        if log:
            log("Aviso: no se pudo preparar Gemma 4 12B (bitsandbytes y torchvision): sin segunda mirada.")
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
            log("Sin segunda mirada: solo %.1f GB de video libres (Gemma 4 12B pide %.0f; %s)." % (
                libre, SEGUNDA_LIBRE_GB, quien_ocupa()))
        return None
    url = "http://127.0.0.1:%d" % PUERTO_12B
    try:
        proc = _popen_ajeno([py, rutas.codigo("servidor_gemma.py"), "--puerto", str(PUERTO_12B), "--modelo", carpeta,
                             "--libs", os.pathsep.join(x for x in (libs, extra) if x), "--padre", str(os.getpid())],
                            errores=os.path.join(os.path.dirname(rutas.REGISTRO), "gemma12.log"))
    except OSError:
        return None
    try:
        for _ in range(60):
            time.sleep(0.5)
            try:
                if str(_pedir_uno("/api/version", timeout=1.0, base=url).get("version") or "").startswith("gemma"):
                    break
            except Exception:
                if proc.poll() is not None:
                    return None
        else:
            return None

        def ver(par):
            rutas.revisar_parada()                # «Cancelar»
            try:
                img = _cuadro_de(*par)
                if not img:
                    return None
                # la primera pregunta espera la carga (16 s con el disco en caché; más con el disco frío)
                r = _pedir_uno("/api/chat", _cuerpo_instante(MODELO_GEMMA, img), timeout=300.0, base=url)
                return _leer_instante(json.loads(r["message"]["content"]), img)
            except (OSError, ValueError, KeyError, TypeError):
                return None
            finally:
                if al_cuadro is not None:
                    al_cuadro()
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as ex:
            return list(ex.map(ver, pedidos))
    finally:
        try:
            __import__("apagar").matar_arbol(proc.pid)
        except Exception:
            try:
                proc.kill()
            except OSError:
                pass


def revisar_foto(ruta, log=None):
    """(16-nov) La misma revision para una foto (o una captura de video): [[0, etiquetas, sirve, motivo]] o None."""
    nombre, ligera = _vista(log)
    if not (nombre or ligera):
        return None
    img = _foto(ruta)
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


def describir(tipo, ruta, dur=0.0, log=None, sin_tarjeta=False):
    """Lo que la IA ve en esa toma (3 cuadros de un video, o la foto), o None si no se pudo."""
    nombre = modelo(log)
    if not nombre:
        return None
    if tipo == "foto":
        imgs = [_foto(ruta)]
    else:
        imgs = []
        for f in cuadros(ruta, [dur * (k + 1) / 4.0 for k in range(3)] if dur > 0 else [0.0],    # los 3 a la vez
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
              "messages": [{"role": "user", "content": PROMPT_CHICA if nombre == MODELO_GEMMA and gemma_chica() else PROMPT,
                            "images": imgs}]}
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
    return {"v": VERSION, "modelo": nombre, "momento": mom, "escena": str(d.get("escena") or "")[:80],
            "etiquetas": etiquetas, "equipo": equipo, "belleza": belleza,
            "util": not equipo and util is not False and str(util).lower() != "false"}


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

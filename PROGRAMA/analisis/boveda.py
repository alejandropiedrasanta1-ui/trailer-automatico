# -*- coding: utf-8 -*-
"""boveda.py - (20-dic, mejora 2379; la persona: «mejora los metadatos, deja carpetas en los metadatos para que no se
pierdan nunca») La BÓVEDA de metadatos: una carpeta por evento donde el análisis queda guardado con copias fechadas, y
junto al material TODO lo que cuesta volver a sacar.

Antes: el análisis de cada toma viajaba con el material («.trailer/analisis.json», el flujo «:trailer» y las etiquetas
dentro del archivo), pero era UN archivo que cada pasada reemplazaba (sin copia de antes), y lo demás que cuesta minutos
de tarjeta o de DaVinci vivía SOLO en DATOS/analisis: las huellas de CLIP, SigLIP y DINO de cada toma, los cortes de
escena, los giros y el encuadre vertical. Si se perdía DATOS (otra PC, Windows reinstalado) se volvía a mirar todo.

Ahora, al terminar cada análisis (`guardar`):
  1. DATOS/metadatos/<EVENTO>/analisis.json.gz: el análisis completo de los archivos del evento, y en «copias/» una
     copia por día (las últimas COPIAS). La copia del día nunca se cambia por una con MENOS tomas vistas por la IA.
  2. En cada carpeta del material, «.trailer/boveda/<caché>.gz»: la parte de cada caché de CACHES que es de SUS archivos
     (por nombre + tamaño, con la tolerancia de los bytes que añaden los metadatos), y «.trailer/copias/» con la ficha
     de cada día (las últimas COPIAS_MATERIAL). Solo se reescribe lo que cambió (tamaño y fecha del caché de origen).
Y al empezar un análisis (`recuperar`): lo que falte en DATOS se trae de la bóveda (del evento que sea, o de la carpeta
del material), sin pisar nada de lo que DATOS ya tiene.

Con TRAILER_NO_ESCRIBIR_MATERIAL=1 (pruebas en seco) nada se escribe junto al material; lo de DATOS sí.

(21-dic, lista «100 mejoras de análisis y metadatos», 77-85; cada una con su interruptor)
  2477  ruido, volumen y sincronía (clave por RUTA) también junto al material, y vuelven con la ruta de hoy (CACHES_RUTA)
  2478  las capturas de la intro, en la bóveda y junto a los videos (capturas_guardar / capturas_recuperar)
  2479  una sola entrada por archivo en lo que la bóveda escribe (_una_por_archivo)
  2480  lo que ya se miró sin nada que traer no se abre otra vez en el mismo proceso (_NADA_QUE_TRAER)
  2481  (apagada) archivar_viejos: lo de eventos sin material, listado; archivado solo si se pide
  2482  copiar_a: la segunda copia en otro disco (destino_copia: «boveda_copia» del estado), y de ahí se recupera
  2483  comprobar: ¿está completo el análisis de este evento?
  2484  huella_contenido: reconocer un archivo aunque cambie de nombre y de carpeta (_recuperar_por_huella)
  2485  que_falta: qué campo de qué IA quedó viejo en cada toma
(25-dic) 3088 y 3089: UNA carpeta por evento, la de sus tomas y no la de su nombre, y lo de aquí en «PARA EL PROGRAMA» (`_suya`;
carpeta_evento.py). 3090: lo que la IA miró del dron y el juez de cuadros, también junto al material (CACHES_IDENT)
"""
import bisect
import gzip
import hashlib
import json
import os
import re
import shutil
import threading
import time

import rutas

VERSION = 1
CARPETA = "metadatos"                                  # DATOS/metadatos/<EVENTO>/
EN_MATERIAL = os.path.join(".trailer", "boveda")       # <carpeta del material>/.trailer/boveda/
COPIAS_MATERIAL_DIR = os.path.join(".trailer", "copias")
COPIAS = 5                                             # copias fechadas del análisis por evento (una por día)
COPIAS_MATERIAL = 3                                    # y junto al material
TOLERA = 4096                                          # bytes que puede cambiar un archivo al llevar sus metadatos
#                                                        (lo mismo que ia_tomas.HUELLA_TOLERA)
# Cachés de DATOS/analisis con una entrada por archivo del evento («nombre|tamaño[|…]») que cuestan tarjeta o DaVinci:
# (archivo, clave del diccionario de dentro; None = el diccionario es la raíz)
CACHES = (("huellas_tomas.json", "h"), ("huellas_sig.json", "h"), ("huellas_dino.json", "h"),
          ("huellas_dino3.json", "h"), ("huellas_juntas.json", "h"), ("escenas.json", "clips"), ("orientacion.json", "datos"),
          ("vertical.json", "datos"))
# (21-dic, mejora 2391; la persona: «deja en la carpeta de videos los metadatos necesarios para que ya no vuelvas a
# analizarlos y solo armes y renderices») lo que la IA contesta MIENTRAS se arma: dónde está lo importante de cada aérea y
# la cara de quien habla (encuadre.json, claves «tipo|nombre|tamaño|segundo»)
CACHES_ARMADO = (("encuadre.json", "datos"),)
# (21-dic, mejora 2477, lista de 100 n.º 77) las tres que quedaban SOLO en el programa porque su clave es la RUTA del
# archivo: el ruido de cada toma («v2|ruta|tamaño|fecha»), el volumen de cada tramo («ruta|inicio|duración») y la
# sincronía entre dos cámaras («rutaA|t|rutaB|t|largo»). En la bóveda van por «nombre|tamaño» (_ruta_a_boveda) y al
# recuperar vuelven con la ruta que cada archivo tiene HOY (_ruta_de_boveda).
CACHES_RUTA = ("ruido_tomas.json", "volumen.json", "sincro.json")
# (25-dic, mejora 3090; MEDIDO: 80 s de la IA para 103 cuadros de 3 tomas de dron, y quedaban SOLO en el programa) los dos que
# reconocen la toma por su nombre de cámara y su duración («@dji_….mp4~761», «@c0002.mp4~100|3.5»: juez_plan._ident)
CACHES_IDENT = (("vuelo_dron.json", "tomas"), ("juez_cuadros.json", "cuadros"))
# (26-dic, mejora 3092; PROBADO: material copiado a otro sitio sin nada del programa: la IA no volvía a mirar, pero la calidad por
# tramos, la luz de las fotos, la voz, el sitio y la estabilización se medían otra vez, minutos de procesador) también viajan
CACHES_MEDIDAS = (("derivados_calidad.json", "datos"), ("derivados_fotos.json", "fotos"), ("derivados_voz.json", "clips"),
                  ("gps.json", None), ("estabilizar.json", "planos"),
                  # (29-dic, mejoras 3240 y 3242) lo que la IA grande dijo de cada foto, y quién mira a quién
                  ("fotos_ia.json", "fotos"), ("miradas_fotos.json", "fotos"))
ESTRUCTURAS = "plantillas"                             # <bóveda>/plantillas/<PLANTILLA>.json: su plan, plano a plano
ESTRUCTURA_V = 1
CAPTURAS_DIR = "capturas"                              # (mejora 2478) <bóveda>/capturas: las capturas de la intro
CAPTURAS_MEMORIAS = (".capturas.json", ".capturas_origen.json")
HUELLAS = "huellas_contenido.json.gz"                  # (mejora 2484) la huella corta del contenido de cada archivo
HUELLA_V = 1
BLOQUE = 65536                                         # bytes de cada trozo de la huella
HUELLA_SALTOS = (1 << 20, 16 << 20, 256 << 20)         # además de cada punta: a 1, 16 y 256 MB de ella
HUELLA_TOLERA = 65536                                  # lo más que cambia el tamaño con metadatos (ruido: ALIAS_BYTES)
HUELLA_SEGUNDOS = 8.0                                  # tope por pasada: lo que falte, en la siguiente
HUELLA_INTENTOS = 12                                   # archivos sin pareja seguidos: el material es nuevo, no se sigue
COPIA_CARPETA = "METADATOS TRAILER AUTOMATICO"         # (mejora 2482) <otro disco>/<esta carpeta>/<EVENTO>
COPIA_MATERIAL = "JUNTO AL MATERIAL"                   # y dentro, lo de «.trailer/boveda» de cada carpeta
ESTADO_COPIA = "boveda_copia"                          # la clave del estado del programa que dice ese disco
ARCHIVO = "archivo"                                    # (mejora 2481) <bóveda>/archivo: lo de un evento sin material
ARCHIVABLES = (("personas.json", None),)               # además de CACHES, CACHES_ARMADO y CACHES_RUTA
EXT_FOTO = (".jpg", ".jpeg")
EXT_VIDEO = (".mp4", ".mov", ".mkv", ".avi", ".mxf", ".m4v", ".mts", ".m2ts", ".wmv")
LEEME = ("Tráiler automático guarda aquí el análisis de este evento (lo que vio la IA en cada foto y video).\r\n"
         "Mientras esta carpeta exista, el evento no se vuelve a analizar aunque se borre lo demás.\r\n"
         "«copias» lleva una copia por día. No hace falta abrir nada: el programa lo usa solo.\r\n")


def activa():
    try:
        import mejoras
        return mejoras.activa(2379)
    except Exception:
        return True


_mejora = rutas.mejora


def _limpio(nombre):
    return re.sub(r'[\\/:*?"<>|]+', " ", str(nombre or "")).strip().rstrip(". ")[:80]


def nombre_evento(raices=()):
    """El nombre de la carpeta del evento en la bóveda: el evento del programa; sin él, la carpeta que contiene el
    material (para que dos eventos sin nombre no caigan en la misma)."""
    try:                                             # (25-dic, mejora 3088) el que va a llevar, si ya se sabe
        import carpeta_evento
        if carpeta_evento.activa() and carpeta_evento._DICHO["evento"]:
            return carpeta_evento._DICHO["evento"]
    except Exception:
        pass
    try:
        import motor
        ev = _limpio(motor.leer_estado().get("evento"))
    except Exception:
        ev = ""
    if ev and ev.lower() != "evento":
        return ev
    datos = os.path.normcase(os.path.abspath(rutas.DATOS)) + os.sep
    fuera = [os.path.abspath(r) for r in raices
             if not (os.path.normcase(os.path.abspath(r)) + os.sep).startswith(datos)]
    try:
        if fuera:
            comun = os.path.commonpath(fuera) if len(fuera) > 1 else os.path.dirname(fuera[0].rstrip("\\/"))
            # «…/27 NOV BODA/ORIGINAL VIDEO»: dos niveles dicen más que «ORIGINAL VIDEO» solo
            partes = [p for p in re.split(r"[\\/]", comun) if p and not p.endswith(":")]
            if partes:
                return _limpio(" - ".join(partes[-2:])) or "evento"
    except Exception:
        pass
    return "evento"


def carpeta_evento(evento):
    return os.path.join(rutas.DATOS, CARPETA, _limpio(evento) or "evento")


def dentro(carpeta):
    """Donde están los datos de esa carpeta de evento («PARA EL PROGRAMA» o, en las de antes, ella misma)."""
    import carpeta_evento as ce
    return ce.dentro(carpeta)


def _suya(raices):
    """La carpeta con los datos del evento de ese material: la encuentra por sus tomas (mejora 3088), se llame como se llame."""
    import carpeta_evento as ce
    return ce.dentro((ce.de(raices) if ce.activa() else None) or carpeta_evento(nombre_evento(raices)))


def _fuera_de_lo_nuestro(carpetas):
    """Las del material (sin las capturas, que viven en DATOS), existan o no hoy."""
    datos = os.path.normcase(os.path.abspath(rutas.DATOS)) + os.sep
    return [c for c in carpetas if isinstance(c, str) and not (os.path.normcase(os.path.abspath(c)) + os.sep).startswith(datos)]


_IDENT_DE = re.compile(r"(@.*~\d+)(?:~g\d+|~\d{10})*$")


def _ident(d):
    """«@c0002.mp4~100»: como juez_plan._ident, de una toma ya analizada; "" sin su nombre de cámara."""
    nom = str(d.get("nombre_original") or "").strip().lower().replace("|", "_")
    return "@%s~%d" % (nom, int(round(float(d.get("dur") or 0.0) * 10))) if nom else ""


def _de_idents(dic, idents):
    """Lo de `dic` (claves «@nombre~dur[|…]») que es de esas tomas."""
    out = {}
    for k, v in dic.items():
        m = _IDENT_DE.match(str(k).split("|")[0]) if str(k).startswith("@") else None
        if m and m.group(1) in idents:
            out[k] = v
    return out


# ------------------------------------------------------------------------------------------------- leer y guardar
def _leer_gz(ruta):
    with gzip.open(ruta, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def _guardar_gz(ruta, obj=None, texto=None):
    """Escritura segura (temporal de este proceso e hilo + reemplazo): si se corta, lo de antes queda entero."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    if texto is None:
        texto = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    tmp = "%s.%d-%d.tmp" % (ruta, os.getpid(), threading.get_ident())
    try:
        with gzip.open(tmp, "wb", compresslevel=3) as f:
            f.write(texto.encode("utf-8", "surrogatepass"))
        _reemplazar(tmp, ruta)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _reemplazar(tmp, ruta):
    fin, espera = time.monotonic() + 8.0, 0.02
    while True:
        try:
            os.replace(tmp, ruta)
            return
        except PermissionError:                      # otro lo está leyendo justo: se reintenta un momento
            if time.monotonic() >= fin:
                raise
            time.sleep(espera)
            espera = min(espera * 1.5, 0.25)


def _leer_json(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def _guardar_json(ruta, obj):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = "%s.%d-%d.tmp" % (ruta, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        _reemplazar(tmp, ruta)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _firma(texto):
    return hashlib.blake2b(texto.encode("utf-8", "surrogatepass"), digest_size=16).hexdigest()


def _podar(carpeta, cuantas):
    """Deja las `cuantas` copias más nuevas («analisis AAAA-MM-DD.json.gz» se ordena solo por nombre)."""
    try:
        copias = sorted(f for f in os.listdir(carpeta) if f.startswith("analisis ") and f.endswith(".json.gz"))
    except OSError:
        return
    for f in copias[:-cuantas]:
        try:
            os.remove(os.path.join(carpeta, f))
        except OSError:
            pass


# ------------------------------------------------------------------------------------------- de quién es cada clave
def _partes(clave):
    """«nombre|tamaño[|…]» -> (nombre en minúsculas, tamaño, resto) o None. El nombre puede traer carpeta.
    (mejora 2391) También «tipo|nombre|tamaño[|…]» (encuadre.json): el tipo queda en _prefijo."""
    p = str(clave).split("|")
    for i in (1, 2):
        if len(p) <= i:
            return None
        try:
            tam = int(p[i])
        except ValueError:
            continue
        return re.split(r"[\\/]", p[i - 1])[-1].lower(), tam, p[i + 1:]
    return None


def _prefijo(clave):
    """[] en «nombre|tamaño|…»; [tipo] en «tipo|nombre|tamaño|…»."""
    p = str(clave).split("|")
    try:
        int(p[1])
        return []
    except (ValueError, IndexError):
        return p[:1]


def _caches():
    try:
        import mejoras
        return CACHES + (CACHES_ARMADO if mejoras.activa(2391) else ()) + (CACHES_MEDIDAS if mejoras.activa(3092) else ())
    except Exception:
        return CACHES + CACHES_ARMADO


def _escribe_material():
    return os.environ.get("TRAILER_NO_ESCRIBIR_MATERIAL", "").strip() != "1"


# (como ia_tomas.clave_parecida: MEDIDO en la boda 27-nov, las huellas de CLIP llevan el nombre que el video tenía cuando
# la IA lo miró —«VIDEO HORIZONTAL 058 (CEREMONIA).mp4»— y el programa lo renombró después —«… 058 B-ROLL (FIESTA) - USAR
# …»—) un video o dron es el mismo con el mismo número de toma y ese tamaño; las fotos, solo con su nombre entero
_TOMA_PROPIA = re.compile(r"^((?:video horizontal|video vertical|dron) \d{3,})\b")


def _toma(nombre):
    m = _TOMA_PROPIA.match(nombre)
    return ("#toma", m.group(1)) if m else None


def _indice(claves):
    """{nombre en minúsculas | ("#toma", «video horizontal 058»): [(tamaño, clave)]} de claves «nombre|tamaño[|…]»."""
    idx = {}
    for k in claves:
        p = _partes(k)
        if p:
            idx.setdefault(p[0], []).append((p[1], k))
            toma = _toma(p[0])
            if toma:
                idx.setdefault(toma, []).append((p[1], k))
    return idx


def _es_de(clave, idx, con_distancia=False):
    """La clave de `idx` que es el archivo de `clave` (mismo nombre, o mismo número de toma, y tamaño a no más de
    TOLERA bytes; la más cercana), o None. con_distancia: -> (clave, bytes de diferencia) o None."""
    p = _partes(clave)
    if not p:
        return None
    for lista in (idx.get(p[0], ()), idx.get(_toma(p[0]), ())):
        mejor = None
        for tam, k in lista:
            d = abs(tam - p[1])
            if d <= TOLERA and (mejor is None or d < mejor[0]):
                mejor = (d, k)
        if mejor:
            return (mejor[1], mejor[0]) if con_distancia else mejor[1]
    return None


def _hora_del_archivo(ruta):
    """La hora de grabación que el propio video lleva dentro (mvhd, lo que ffprobe da como creation_time), leyendo unos
    cientos de bytes; None si no la trae o no es MP4/MOV."""
    try:
        import datetime
        import analizar_material as am
        with open(ruta, "rb") as f:
            c = am._caja_mp4(f, 0, os.path.getsize(ruta), b"moov")
            c = c and am._caja_mp4(f, c[0], c[1], b"mvhd")
            if not c:
                return None
            f.seek(c[0])
            b = f.read(12)
        s = int.from_bytes(b[4:12], "big") if b[0] == 1 else int.from_bytes(b[4:8], "big")
        return datetime.datetime(1904, 1, 1) + datetime.timedelta(seconds=s) if s else None
    except (OSError, ValueError, IndexError, OverflowError, ImportError, AttributeError):
        return None


def es_ajeno(ruta, d):
    """(23-dic, mejora 2786) True si el análisis `d` es de OTRO video. Una Sony graba a caudal fijo: dos tomas de 10,01 s
    pesan lo mismo (VISTO: 125.839.644 y 125.840.264 bytes, de dos bodas) y, ya renombradas las dos «VIDEO HORIZONTAL
    027», _es_de las tomaba por la misma. Solo donde la hora salió del propio archivo (origen «camara»): si la que lleva
    dentro es otra, no es él. Sin hora dentro no se dice nada."""
    if d.get("origen_hora") != "camara" or not d.get("hora"):
        return False
    h = _hora_del_archivo(ruta)
    if h is None:
        return False
    try:
        import datetime
        dif = abs((h - datetime.datetime.fromisoformat(str(d["hora"])[:19])).total_seconds())
    except ValueError:
        return False
    return dif > 2.0 and dif % 900 > 2.0 and dif % 900 < 898.0      # (un cambio de zona horaria no es otro video)


def _sin_ajenos(cache, claves, raices, antes):
    """(mejora 2786) Lo recién recuperado que es de otro video se suelta. Devuelve las claves de lo soltado."""
    nuevos = [k for k in claves if k not in antes and isinstance(cache.get(k), dict)
              and cache[k].get("origen_hora") == "camara"]
    if not nuevos:
        return set()
    ruta_de = _rutas_de_hoy(None, raices)
    malos = {k for k in nuevos if ruta_de.get(k) and es_ajeno(ruta_de[k], cache[k])}
    for k in malos:
        cache.pop(k, None)
    return malos


def _con_ia(entradas):
    return sum(1 for v in entradas.values() if isinstance(v, dict) and (v.get("ia") or {}).get("v"))


# ----------------------------------------------------------------------------------------------------- guardar
def guardar(cache, raices, en_material=True, log=None, copia=None):
    """Deja en la bóveda el análisis de los archivos de `raices` (las carpetas del evento). No lanza nunca.
    Devuelve {"evento", "central": escrito o no, "material": cachés escritos junto al material, "s": segundos}.
    (21-dic) Además, cada una con su interruptor: la huella corta del contenido de cada archivo (2484, «huellas») y la
    segunda copia en otro disco (2482, «copia»; `copia` = esa carpeta, o la del estado del programa: destino_copia)."""
    res = {"evento": "", "central": False, "material": 0, "s": 0.0}
    if not activa():
        return res
    t0 = time.time()
    try:
        raices = [os.path.abspath(r) for r in raices if r and os.path.isdir(r)]
        por_raiz = {r: {} for r in raices}
        bases = [(os.path.normcase(r) + os.sep, r) for r in raices]
        for k, v in list(cache.items()):
            if not isinstance(v, dict) or v.get("error") or not v.get("ruta"):
                continue
            nc = os.path.normcase(os.path.abspath(v["ruta"]))
            for base, r in bases:
                if nc.startswith(base):
                    por_raiz[r][k] = v
                    break
        suyas = {}
        for d in por_raiz.values():
            suyas.update(d)
        if not suyas:
            return res
        evento, carpeta = nombre_evento(raices), None
        if _mejora(3088):                            # (25-dic) la de sus tomas, con su nombre de hoy y sin repetidas
            try:
                import carpeta_evento as ce
                carpeta = ce.al_dia(raices, suyas, log)
                evento = os.path.basename(carpeta)
            except Exception as ex:
                if log:
                    log("Aviso: no se pudo buscar la carpeta de metadatos de este evento (%s)." % ex)
        res["evento"] = evento
        dia = time.strftime("%Y-%m-%d")
        try:
            res["central"] = _guardar_central(evento, suyas, raices, dia, carpeta)
        except Exception as ex:
            if log:
                log("Aviso: la copia del análisis en la bóveda no se pudo guardar (%s)." % ex)
        if en_material:
            datos = os.path.normcase(os.path.abspath(rutas.DATOS)) + os.sep
            fuentes = {}
            for r in raices:
                if (os.path.normcase(r) + os.sep).startswith(datos) or not por_raiz[r]:
                    continue                         # (las capturas de la intro viven en DATOS: ya están en lo central)
                try:
                    res["material"] += _guardar_en_material(r, por_raiz[r], fuentes, dia)
                    _a_la_vista(r, por_raiz[r], fuentes, dia)
                except Exception:
                    pass                             # disco de solo lectura o lleno: lo central ya quedó
        if _mejora(2484):                            # (21-dic) la huella corta del contenido de cada archivo
            try:
                res["huellas"] = _huellas_al_dia(evento, suyas, por_raiz, en_material)
            except Exception:
                pass
        if carpeta:                                  # y lo de los demás eventos, en orden (una sola vez)
            ce.ordenar(log)
        if _mejora(2482):                            # (21-dic) la segunda copia, en el disco que diga el estado
            try:
                destino = copia if copia is not None else destino_copia()
                if destino:
                    res["copia"] = copiar_a(destino, evento, raices, log).get("copiados", 0)
            except Exception:
                pass
    except Exception as ex:
        if log:
            log("Aviso: la bóveda de metadatos no se pudo poner al día (%s)." % ex)
    res["s"] = time.time() - t0
    if log and res["s"] >= 3:
        log("Bóveda de metadatos al día en %.0f s." % res["s"])
    return res


def _con_lo_de_antes(carpeta, suyas):
    """(mejora 3088) Lo de hoy y las tomas del evento que hoy no están (se soltó solo una parte): lo guardado nunca se achica."""
    import carpeta_evento as ce
    faltan = ce.identidad(carpeta)[0] - ce.tomas_de(suyas)
    if not faltan:
        return suyas
    previo = _leer_gz(os.path.join(ce.dentro(carpeta), "analisis.json.gz")).get("cache") or {}
    return dict({k: v for k, v in previo.items() if isinstance(v, dict) and not v.get("error") and k not in suyas
                 and ce.huella(v) in faltan}, **suyas)


def _guardar_central(evento, suyas, raices, dia, de_sus_tomas=None):
    carpeta = dentro(de_sus_tomas or carpeta_evento(evento))
    if de_sus_tomas:
        try:
            suyas = _con_lo_de_antes(de_sus_tomas, suyas)
        except Exception:
            pass
    texto = json.dumps({"v": VERSION, "evento": evento, "carpetas": raices, "cache": suyas},
                       ensure_ascii=False, separators=(",", ":"))
    firma = _firma(texto)
    ruta_e = os.path.join(carpeta, "estado.json")
    try:
        estado = _leer_json(ruta_e)
    except Exception:
        estado = {}
    actual = os.path.join(carpeta, "analisis.json.gz")
    copia = os.path.join(carpeta, "copias", "analisis %s.json.gz" % dia)
    if estado.get("firma") == firma and os.path.exists(actual) and os.path.exists(copia):
        return False
    n_ia = _con_ia(suyas)
    _guardar_gz(actual, texto=texto)
    # la copia del día: no se cambia por una con menos tomas vistas por la IA (un rearmado en modo liviano, una prueba)
    if not (estado.get("dia") == dia and os.path.exists(copia) and n_ia < int(estado.get("con_ia_dia") or 0)):
        _guardar_gz(copia, texto=texto)
        estado["dia"], estado["con_ia_dia"] = dia, n_ia
        _podar(os.path.dirname(copia), COPIAS)
    estado.update({"v": VERSION, "firma": firma, "archivos": len(suyas), "con_ia": n_ia, "carpetas": raices,
                   "guardado": time.strftime("%Y-%m-%d %H:%M:%S")})
    _guardar_json(ruta_e, estado)
    leeme = os.path.join(carpeta, "LEEME.txt")
    if not os.path.exists(leeme) and not (de_sus_tomas and _mejora(3089)):       # (3089: RESUMEN.txt lo cuenta mejor)
        try:
            with open(leeme, "w", encoding="utf-8-sig") as f:
                f.write(LEEME)
        except OSError:
            pass
    return True


def _a_la_vista(raiz, suyas, fuentes, dia):
    """(26-dic, mejora 3092) Lo mismo, en la carpeta METADATOS de cada carpeta de material: la oculta se queda atrás al copiar."""
    try:
        import carpeta_material
        carpeta_material.guardar_analisis(raiz, suyas, fuentes, dia)
    except Exception:
        pass


def _guardar_en_material(raiz, suyas, fuentes, dia, en=None):
    """La parte de cada caché de CACHES que es de los archivos de `raiz`, y la copia fechada de su ficha.
    `fuentes`: memoria de los cachés ya leídos en esta pasada. Devuelve cuántos cachés escribió."""
    d = en or os.path.join(raiz, EN_MATERIAL)        # `en`: METADATOS/PARA EL PROGRAMA/boveda (carpeta_material, mejora 3092)
    ruta_i = os.path.join(d, "indice.json")
    try:
        indice = _leer_json(ruta_i)
    except Exception:
        indice = {}
    idx = _indice(suyas)
    firma_ev = _firma("\n".join(sorted(suyas)))
    escritos, cambio = 0, False
    por_ident = dict(CACHES_IDENT) if _mejora(3090) else {}
    idents = {_ident(v) for v in suyas.values()} - {""} if por_ident else set()
    lista = [(a, ll, False) for a, ll in _caches()]
    if _mejora(2477):                                # (21-dic) ruido, volumen y sincronía: los de clave por RUTA
        lista += [(a, None, True) for a in CACHES_RUTA]
    lista += [(a, ll, False) for a, ll in por_ident.items()]
    una, por_ruta = _mejora(2479), None
    for archivo, llave, por_camino in lista:
        origen = os.path.join(rutas.ANALISIS, archivo)
        try:
            st = os.stat(origen)
        except OSError:
            continue
        destino = os.path.join(d, archivo + ".gz")
        # (mejora 2479) con «una sola entrada por archivo» la marca lleva un dato más: lo guardado con repetidas se
        # reescribe una vez; apagada, la marca es la de siempre
        marca = [st.st_size, st.st_mtime_ns, firma_ev] + ([1] if una else [])
        if (indice.get(archivo) or {}).get("fuente") == marca and (
                os.path.exists(destino) or not (indice.get(archivo) or {}).get("n")):
            continue                                 # ni el caché ni los archivos del evento cambiaron: ni se abre
        if archivo not in fuentes:
            try:
                fuentes[archivo] = _leer_json(origen)
            except Exception:
                fuentes[archivo] = None
        datos = fuentes[archivo]
        dic = (datos.get(llave) if llave else datos) if isinstance(datos, dict) else None
        if not isinstance(dic, dict):
            continue
        if por_camino:
            if por_ruta is None:
                por_ruta = _por_ruta(suyas)
            sub = {}
            for k, v in dic.items():
                nk = _ruta_a_boveda(archivo, k, por_ruta, idx)
                if nk:
                    sub[nk] = v
        elif archivo in por_ident:
            sub = _de_idents(dic, idents)
        else:
            sub = {k: v for k, v in dic.items() if _es_de(k, idx)}
        if una and archivo not in por_ident:                                      # (mejora 2479) antes de comparar con lo que había guardado
            sub = _una_por_archivo(sub, idx, archivo)
        n_antes = int((indice.get(archivo) or {}).get("n") or 0)
        if len(sub) < n_antes and os.path.exists(destino):
            # DATOS perdió algo que la bóveda aún tiene: lo guardado no se achica, se le suma lo nuevo
            try:
                viejo = _leer_gz(destino).get("d") or {}
                if archivo in por_ident:
                    sub = dict(_de_idents(viejo, idents), **sub)
                    viejo = {}
                idx_sub = _indice(sub)
                for k, v in viejo.items():
                    if _es_de(k, idx) and not _es_de(k, idx_sub):
                        sub[k] = v
                if una and archivo not in por_ident:
                    sub = _una_por_archivo(sub, idx, archivo)
            except Exception:
                pass
        if sub:
            resto = {k: v for k, v in datos.items() if k != llave and not isinstance(v, (dict, list))} if llave else {}
            guardado = {"v": VERSION, "de": archivo, "llave": llave, "resto": resto, "d": sub}
            if por_camino:
                guardado["forma"] = "ruta"
            _guardar_gz(destino, guardado)
            escritos += 1
        indice[archivo] = {"fuente": marca, "n": len(sub)}
        cambio = True
    if cambio:
        _guardar_json(ruta_i, indice)
    if en:
        return escritos
    # la ficha de cada día («.trailer/analisis.json» se reemplaza en cada pasada: aquí queda la de antes)
    texto = json.dumps({"v": VERSION, "cache": suyas}, ensure_ascii=False, separators=(",", ":"))
    firma = _firma(texto)
    if indice.get("ficha") != firma:
        carpeta_c = os.path.join(raiz, COPIAS_MATERIAL_DIR)
        copia = os.path.join(carpeta_c, "analisis %s.json.gz" % dia)
        n_ia = _con_ia(suyas)
        if not (indice.get("ficha_dia") == dia and os.path.exists(copia) and n_ia < int(indice.get("ficha_con_ia") or 0)):
            _guardar_gz(copia, texto=texto)
            indice["ficha_dia"], indice["ficha_con_ia"] = dia, n_ia
            _podar(carpeta_c, COPIAS_MATERIAL)
        indice["ficha"] = firma
        _guardar_json(ruta_i, indice)
    return escritos


# ---------------------------------------------------------------------------------------------------- recuperar
def recuperar(cache, claves, raices, log=None):
    """Trae de la bóveda lo que le falte a DATOS para estos archivos (`claves`: «nombre|tamaño» de cada uno; `raices`:
    las carpetas del evento y las de arriba). No pisa nada. Devuelve (análisis recuperados, datos de cachés)."""
    if not activa():
        return 0, 0
    n_a = n_c = 0
    alias = {}
    antes = {k for k in claves if isinstance(cache.get(k), dict) and not cache[k].get("error")}
    try:
        n_a = _recuperar_analisis(cache, claves)
    except Exception:
        pass
    if n_a and _mejora(2786):                        # (23-dic) mismo número y casi el mismo tamaño no es el mismo video
        try:
            malos = _sin_ajenos(cache, claves, raices, antes)
            if malos:
                import ia_tomas
                n_a -= len(malos)
                for k in malos:
                    ia_tomas.sin_heredar(k)
                claves = [k for k in claves if k not in malos]        # ni sus huellas, ni sus cortes, ni sus giros
        except Exception:
            pass
    if _mejora(2484):                                # (21-dic) lo que no casa por nombre y tamaño, por su contenido
        try:
            alias, n_h = _recuperar_por_huella(cache, claves, raices)
            n_a += n_h
            if log and n_h:
                log("Bóveda de metadatos: %d archivo%s con otro nombre y en otra carpeta, reconocido%s por su "
                    "contenido." % (n_h, "" if n_h == 1 else "s", "" if n_h == 1 else "s"))
        except Exception:
            alias = {}
    try:
        n_c = _recuperar_caches(claves, raices, alias)
        if _mejora(3090):
            n_c += _recuperar_idents([cache.get(k) for k in claves], raices)
    except Exception:
        pass
    if log and (n_a or n_c):
        log("Bóveda de metadatos: recuperé el análisis de %d archivo%s y %d dato%s de sus cachés (huellas, cortes, "
            "giros): no se vuelven a sacar." % (n_a, "" if n_a == 1 else "s", n_c, "" if n_c == 1 else "s"))
    return n_a, n_c


def _recuperar_analisis(cache, claves):
    faltan = {k for k in claves if not isinstance(cache.get(k), dict) or cache[k].get("error")}
    if not faltan:
        return 0
    eventos = []
    for base in _bases():                            # DATOS/metadatos y (mejora 2482) la copia del otro disco
        try:
            nombres = os.listdir(base)
        except OSError:
            continue
        for ev in nombres:
            suya = dentro(os.path.join(base, ev))
            p = os.path.join(suya, "analisis.json.gz")
            try:
                eventos.append((os.path.getmtime(p), suya))
            except OSError:
                continue
    n = 0
    for _m, carpeta in sorted(eventos, reverse=True):          # el evento tocado más hace poco, primero
        if not faltan:
            break
        candidatas = [os.path.join(carpeta, "analisis.json.gz")]
        try:
            candidatas += [os.path.join(carpeta, "copias", f)
                           for f in sorted(os.listdir(os.path.join(carpeta, "copias")), reverse=True)]
        except OSError:
            pass
        for ruta in candidatas:                                # lo actual; si está roto o no los trae, sus copias
            try:
                guardado = _leer_gz(ruta).get("cache") or {}
            except Exception:
                continue
            idx = _indice(guardado)
            for k in list(faltan):
                viejo = k if k in guardado else _es_de(k, idx)
                v = guardado.get(viejo) if viejo else None
                if isinstance(v, dict) and not v.get("error"):
                    cache[k] = v
                    faltan.discard(k)
                    n += 1
            if not faltan:
                break
    return n


def _recuperar_idents(tomas, raices):
    """(mejora 3090) Lo que la IA ya miró del dron y el juez de cuadros, de «.trailer/boveda» a los cachés de DATOS. Solo suma."""
    n, idents = 0, {_ident(d) for d in tomas if isinstance(d, dict)} - {""}
    for archivo, llave in CACHES_IDENT if idents else ():
        origen = os.path.join(rutas.ANALISIS, archivo)
        try:
            st = os.stat(origen)
            marca = [st.st_size, st.st_mtime_ns]
        except OSError:
            marca = None
        datos = None
        for r in raices:
            ruta = os.path.join(r, EN_MATERIAL, archivo + ".gz")
            try:
                sg = os.stat(ruta)
                visto = (os.path.normcase(ruta), sg.st_size, sg.st_mtime_ns, tuple(marca or ()))
                if visto in _NADA_QUE_TRAER:
                    continue
                _NADA_QUE_TRAER.add(visto)
                if marca and ((_leer_json(os.path.join(r, EN_MATERIAL, "indice.json")).get(archivo) or {}).get("fuente")
                              or [])[:2] == marca:
                    continue                         # DATOS sigue como cuando se guardó
                g = _leer_gz(ruta)
                if datos is None:
                    datos = _leer_json(origen) if marca else dict(g.get("resto") or {}, **{llave: {}})
                resto = {k: v for k, v in datos.items() if k != llave and not isinstance(v, (dict, list))}
                if resto != (g.get("resto") or {}):
                    continue                         # otra versión: se vuelve a mirar
                nuevas = {k: v for k, v in _de_idents(g.get("d") or {}, idents).items() if k not in datos[llave]}
                if nuevas:
                    datos[llave].update(nuevas)
                    _guardar_json(origen, datos)
                    n += len(nuevas)
            except Exception:
                continue
    return n


_NADA_QUE_TRAER = set()      # (mejora 2480) lo ya mirado en este proceso sin nada que traer: no se abre otra vez


def _recuperar_caches(claves, raices, alias=None):
    idx_ev = _indice(claves)
    if not idx_ev:
        return 0
    # (mejora 2484) lo reconocido por su contenido: su nombre y tamaño de ANTES también llevan al archivo de hoy
    for k, viejas in (alias or {}).items():
        for o in viejas:
            p = _partes(o)
            if p:
                idx_ev.setdefault(p[0], []).append((p[1], k))
    total = 0
    leidos = {}
    lista = [(a, ll, False) for a, ll in _caches()]
    if _mejora(2477):
        lista += [(a, None, True) for a in CACHES_RUTA]
    # (21-dic, mejora 2480; MEDIDO con las cachés de la boda 19-dic: abrir huellas_tomas.json, 40 MB de todos los
    # eventos, 0,15-0,5 s, y analizar() pasa por aquí 3 veces por armado) si la bóveda, el caché de DATOS y los archivos
    # del evento siguen como la última vez que no hubo nada que traer, ni se abren
    memoria = _mejora(2480)
    firma_ev = _firma("\n".join(sorted(str(k) for k in claves)) + "\n%d" % len(alias or {})) if memoria else ""
    rutas_hoy = {}                                   # raíz -> {«nombre|tamaño»: ruta de hoy} (solo si hace falta)
    for d, raiz in _fuentes_de_caches(raices, claves):
        if not os.path.isdir(d):
            continue
        try:
            indice = _leer_json(os.path.join(d, "indice.json"))
        except Exception:
            indice = {}
        # (mejora 2481) lo archivado de un evento trae además los cachés de ARCHIVABLES (personas)
        de_archivo = [(a, ll, False) for a, ll in ARCHIVABLES] if os.path.basename(d) == ARCHIVO else []
        for archivo, llave, por_camino in lista + de_archivo:
            guardado = os.path.join(d, archivo + ".gz")
            try:
                sg = os.stat(guardado)
            except OSError:
                continue
            origen = os.path.join(rutas.ANALISIS, archivo)
            marca_o = None
            try:
                st = os.stat(origen)
                marca_o = (st.st_size, st.st_mtime_ns)
                if ((indice.get(archivo) or {}).get("fuente") or [])[:2] == [st.st_size, st.st_mtime_ns]:
                    continue                         # DATOS sigue como cuando se guardó: no le falta nada de aquí
            except OSError:
                pass                                 # DATOS no lo tiene: se rehace con lo de la bóveda
            visto = (os.path.normcase(guardado), sg.st_size, sg.st_mtime_ns, marca_o, firma_ev)
            if memoria and visto in _NADA_QUE_TRAER:
                continue
            try:
                g = _leer_gz(guardado)
            except Exception:
                continue
            sub = g.get("d") or {}
            if archivo not in leidos:
                try:
                    leidos[archivo] = _leer_json(origen)
                except FileNotFoundError:
                    leidos[archivo] = dict(g.get("resto") or {}, **({llave: {}} if llave else {}))
                except Exception:
                    leidos[archivo] = None           # no se pudo leer (¿otro lo escribe?): no se toca
            datos = leidos[archivo]
            if not isinstance(datos, dict):
                continue
            if llave:
                resto = {k: v for k, v in datos.items() if k != llave and not isinstance(v, (dict, list))}
                if resto != (g.get("resto") or {}):
                    if memoria:
                        _NADA_QUE_TRAER.add(visto)
                    continue                         # otra versión del caché: lo guardado ya no le sirve
                dic = datos.setdefault(llave, {})
            else:
                dic = datos
            if not isinstance(dic, dict):
                continue
            puestos = {}                             # clave nueva -> bytes de diferencia de la que se puso
            if por_camino:
                # (mejora 2477) ruido, volumen y sincronía: la clave de DATOS lleva la RUTA de hoy de cada archivo
                if raiz not in rutas_hoy:
                    rutas_hoy[raiz] = _rutas_de_hoy(raiz, raices)
                for k, v in sub.items():
                    r = _ruta_de_boveda(archivo, k, idx_ev, rutas_hoy[raiz])
                    if not r or (r[0] in dic and r[0] not in puestos):
                        continue                     # no es de un archivo de hoy, o DATOS ya lo tiene
                    if r[0] not in puestos or r[1] < puestos[r[0]]:
                        dic[r[0]] = v
                        puestos[r[0]] = r[1]
            else:
                idx_datos = _indice(dic)
                for k, v in sub.items():
                    if _es_de(k, idx_datos):
                        continue                     # DATOS ya tiene ese archivo
                    actual = _es_de(k, idx_ev, True)     # con el nombre y el tamaño que el archivo tiene HOY
                    if not actual:
                        continue
                    nueva = "|".join(_prefijo(k) + [actual[0]] + _partes(k)[2])
                    # (MEDIDO: escenas.json guarda el mismo video con 2 tamaños, el de antes y el de después de
                    # escribirle los metadatos) de las repetidas queda la del tamaño más cercano al de hoy
                    if nueva not in puestos or actual[1] < puestos[nueva]:
                        dic[nueva] = v
                        puestos[nueva] = actual[1]
            n = len(puestos)
            if n:
                _escribir_cache(origen, datos)
                if por_camino:
                    _avisar_al_modulo(archivo, {k: dic[k] for k in puestos})
                total += n
                if memoria:                          # ya traído: con DATOS como quedó, no hay más que traer de aquí
                    try:
                        st = os.stat(origen)
                        _NADA_QUE_TRAER.add(visto[:3] + ((st.st_size, st.st_mtime_ns), firma_ev))
                    except OSError:
                        pass
            elif memoria:
                _NADA_QUE_TRAER.add(visto)
    return total


def _fuentes_de_caches(raices, claves):
    """[(carpeta con cachés guardados, raíz del material o None)]: «.trailer/boveda» de cada carpeta del evento; lo de
    la copia del otro disco (mejora 2482) y lo archivado de un evento cuyo material volvió (mejora 2481)."""
    out = [(os.path.join(r, EN_MATERIAL), r) for r in raices]
    try:                                             # (26-dic, mejora 3093) y, si la oculta no está, las de METADATOS
        import carpeta_material
        out += [(d, r) for r in _hojas(raices) for d in carpeta_material.fuentes_de_caches(r)]
    except Exception:
        pass
    try:
        if _mejora(2482) and len(_bases()) > 1:
            d = os.path.join(_bases()[1], _nombre_en_copia(raices), COPIA_MATERIAL)
            out += [(os.path.join(d, f), None) for f in sorted(os.listdir(d))]
    except OSError:
        pass
    try:
        base = os.path.join(rutas.DATOS, CARPETA)
        nombres = None
        for ev in os.listdir(base):
            d = os.path.join(dentro(os.path.join(base, ev)), ARCHIVO)
            if not os.path.isdir(d):
                continue
            if nombres is None:
                nombres = {p[0] for p in (_partes(k) for k in claves) if p}
            try:                                     # solo si lo archivado es de archivos de HOY (por su nombre)
                if nombres & set(_leer_json(os.path.join(d, "nombres.json"))):
                    out.append((d, None))
            except Exception:
                pass
    except OSError:
        pass
    return out


def _hojas(raices):
    """Las carpetas de `raices` que no contienen a otra de la lista: las del evento, sin «las de arriba» que
    analizar_material._raices_y_arriba añade para buscar fichas."""
    limpias = []
    for r in raices or ():
        if r and os.path.isdir(r):
            limpias.append(os.path.abspath(r))
    nc = [os.path.normcase(r) + os.sep for r in limpias]
    return [r for i, r in enumerate(limpias)
            if not any(j != i and o.startswith(nc[i]) and o != nc[i] for j, o in enumerate(nc))]


def _archivos_de(raiz, tope=60000, segundos=4.0):
    """{«nombre|tamaño»: ruta} de los archivos de `raiz` y sus subcarpetas (sin las que empiezan por punto). Con tope:
    una raíz enorme (un disco entero) no se recorre toda."""
    out, pila, fin = {}, [raiz], time.time() + segundos
    while pila and len(out) < tope and time.time() < fin:
        carpeta = pila.pop()
        try:
            with os.scandir(carpeta) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if not e.name.startswith(".") and e.name != "METADATOS":
                                pila.append(e.path)
                        elif e.is_file():
                            out.setdefault("%s|%d" % (e.name, e.stat().st_size), e.path)
                    except OSError:
                        pass
        except OSError:
            pass
    return out


def _rutas_de_hoy(raiz, raices):
    if raiz:
        return _archivos_de(raiz)
    out = {}
    for r in _hojas(raices):
        for k, v in _archivos_de(r).items():
            out.setdefault(k, v)
    return out


# ------------------------------------------------------------------ (mejora 2477) los cachés con la RUTA en la clave
def _por_ruta(suyas):
    """{ruta normalizada: «nombre|tamaño»} de los archivos del evento."""
    out = {}
    for k, v in suyas.items():
        try:
            out[os.path.normcase(os.path.abspath(v["ruta"]))] = k
        except Exception:
            pass
    return out


def _ruta_a_boveda(archivo, clave, por_ruta, idx):
    """La clave de un caché de CACHES_RUTA como va en la bóveda (por «nombre|tamaño», sin carpeta), o None si no es de
    un archivo del evento:
      ruido_tomas «v2|ruta|tamaño|fecha»      -> «nombre|tamaño|v2|fecha»   (por su ruta o por nombre y tamaño)
      volumen     «ruta|inicio|duración»      -> «nombre|tamaño|inicio|duración»   (solo por su ruta: no trae tamaño)
      sincro      «rutaA|t|rutaB|t|largo»     -> «nombreA|tamañoA|t|nombreB|tamañoB|t|largo»   (las dos del evento)"""
    try:
        if archivo == "ruido_tomas.json":
            v, resto = str(clave).split("|", 1)
            ruta, tam, mt = resto.rsplit("|", 2)
            suya = por_ruta.get(os.path.normcase(os.path.abspath(ruta)))
            nombre = suya.rsplit("|", 1)[0] if suya else os.path.basename(ruta)
            nueva = "%s|%d|%s|%d" % (nombre, int(tam), v, int(mt))
            return nueva if _es_de(nueva, idx) else None
        if archivo == "volumen.json":
            ruta, ini, dur = str(clave).rsplit("|", 2)
            suya = por_ruta.get(os.path.normcase(os.path.abspath(ruta)))
            return "%s|%s|%s" % (suya, ini, dur) if suya else None
        if archivo == "sincro.json":
            a, ta, b, tb, largo = str(clave).split("|")
            sa = por_ruta.get(os.path.normcase(os.path.abspath(a)))
            sb = por_ruta.get(os.path.normcase(os.path.abspath(b)))
            return "|".join((sa, ta, sb, tb, largo)) if sa and sb else None
    except (ValueError, TypeError, AttributeError):
        pass
    return None


def _ruta_de_boveda(archivo, clave, idx_ev, ruta_de):
    """Al revés: de la clave guardada a la del caché de DATOS, con la ruta que el archivo tiene HOY (`ruta_de`:
    {«nombre|tamaño» de hoy: ruta}). -> (clave, bytes de diferencia de tamaño) o None si el archivo no está hoy.
    El ruido va con el tamaño y la fecha que el archivo tiene hoy (lo que arma ruido_tomas._clave): el archivo se
    reconoce como en todo el análisis, por nombre (o número de toma) y tamaño; la fecha de la clave solo dice cuándo
    volver a medir, y un archivo copiado a otro disco es el mismo aunque la copia no la conserve."""
    p = str(clave).split("|")

    def hoy(nombre, tam):
        e = _es_de("%s|%s" % (nombre, tam), idx_ev, True)
        r = ruta_de.get(e[0]) if e else None
        return (r, e[1]) if r else None
    try:
        if archivo == "ruido_tomas.json" and len(p) == 4:
            h = hoy(p[0], p[1])
            if h:
                st = os.stat(h[0])
                return "%s|%s|%d|%d" % (p[2], os.path.normcase(os.path.abspath(h[0])), st.st_size,
                                        int(st.st_mtime)), h[1]
        elif archivo == "volumen.json" and len(p) == 4:
            h = hoy(p[0], p[1])
            if h:
                return "%s|%s|%s" % (h[0], p[2], p[3]), h[1]
        elif archivo == "sincro.json" and len(p) == 7:
            a, b = hoy(p[0], p[1]), hoy(p[3], p[4])
            if a and b:
                return "|".join((a[0], p[2], b[0], p[5], p[6])), a[1] + b[1]
    except (OSError, ValueError, TypeError):
        pass
    return None


def _avisar_al_modulo(archivo, nuevas):
    """sincro_audio lee su caché UNA vez por proceso: si ya está cargado, lo recuperado se le suma (no pisa nada)."""
    try:
        import sys
        if archivo == "sincro.json":
            m = sys.modules.get("sincro_audio")
            d = m._CACHE.get("d") if m else None
            if isinstance(d, dict):
                for k, v in nuevas.items():
                    d.setdefault(k, v)
    except Exception:
        pass


# ------------------------------------------------------------------------- (mejora 2479) una sola entrada por archivo
def _una_por_archivo(sub, idx, archivo=""):
    """De las entradas de `sub` que son del MISMO archivo de hoy y dicen lo mismo de él (mismo tipo y mismo resto de la
    clave: MEDIDO en la boda 19-dic, el mismo video con el tamaño de antes y el de después de escribirle los metadatos)
    queda una: la del tamaño más cercano al de hoy y, a igual distancia, la que lleva el nombre de hoy.
    En el ruido («nombre|tamaño|v2|fecha») la fecha no cuenta: MEDIDO en esa boda, un video medido dos veces con dos
    fechas de archivo (y 396 bytes de diferencia) es una sola medida."""
    grupos = {}
    for k in sub:
        e, p = _es_de(k, idx, True), _partes(k)
        if not e or not p:
            grupos[(k,)] = [(0, False, k)]
            continue
        hoy = _partes(e[0])
        resto = p[2][:1] if archivo == "ruido_tomas.json" else p[2]
        grupos.setdefault((tuple(_prefijo(k)), e[0], tuple(resto)), []).append(
            (e[1], bool(hoy) and hoy[0] != p[0], k))
    if len(grupos) == len(sub):
        return sub
    quedan = {min(g)[2] for g in grupos.values()}
    return {k: v for k, v in sub.items() if k in quedan}


def _escribir_cache(origen, datos):
    """Deja el caché de DATOS con lo recuperado; las huellas, con el candado entre procesos de ia_tomas."""
    if os.path.basename(origen).startswith("huellas_"):
        try:
            import ia_tomas
            with ia_tomas._candado_huellas, ia_tomas._CandadoArchivo(origen):
                _guardar_json(origen, datos)
            return
        except ImportError:
            pass
    _guardar_json(origen, datos)


# ------------------------------------------------------------------------------- tras armar y la estructura
def _fuera_de_datos(raices):
    datos = os.path.normcase(os.path.abspath(rutas.DATOS)) + os.sep
    out = []
    for r in raices or ():
        r = os.path.abspath(r) if r else ""
        if r and os.path.isdir(r) and not (os.path.normcase(r) + os.sep).startswith(datos):
            out.append(r)
    return out


def poner_al_dia(raices, log=None):
    """(mejora 2391) TRAS ARMAR: lo que el armado midió (las voces y los cortes de cada toma, el encuadre que contestó la
    IA, el 9:16, los giros) se copia junto al material. Antes la bóveda solo se ponía al día al terminar el ANÁLISIS, y
    lo medido armando quedaba solo en DATOS (MEDIDO en la boda 19-dic: «.trailer/boveda/escenas.json.gz» casi vacío con
    las voces ya sacadas). Solo abre los cachés que cambiaron. No lanza nunca. Devuelve cuántos cachés escribió."""
    n = 0
    try:
        import mejoras
        if not (activa() and mejoras.activa(2391) and _escribe_material()):
            return 0
        raices = _fuera_de_datos(raices)
        if not raices:
            return 0
        t0 = time.time()
        guardado = _leer_gz(os.path.join(_suya(raices), "analisis.json.gz")).get("cache") or {}
        bases = [(os.path.normcase(r) + os.sep, r) for r in raices]
        por_raiz = {r: {} for r in raices}
        for k, v in guardado.items():
            if not isinstance(v, dict) or not v.get("ruta"):
                continue
            nc = os.path.normcase(os.path.abspath(v["ruta"]))
            for base, r in bases:
                if nc.startswith(base):
                    por_raiz[r][k] = v
                    break
        fuentes, dia = {}, time.strftime("%Y-%m-%d")
        for r in raices:
            if por_raiz[r]:
                try:
                    n += _guardar_en_material(r, por_raiz[r], fuentes, dia)
                    _a_la_vista(r, por_raiz[r], fuentes, dia)
                except Exception:
                    pass
        if log and n:
            log("Bóveda de metadatos: lo medido al armar (voces, encuadre, cortes) ya viaja con el material "
                "(%d caché%s, %.1f s)." % (n, "" if n == 1 else "s", time.time() - t0))
    except Exception:
        pass
    return n


def guardar_estructura(nombre, datos, raices, en_material=True):
    """(mejora 2391; la persona: «dentro de los metadatos puedes hacer la estructura de todas las plantillas horizontales
    y verticales») El plan de una plantilla, plano a plano, en la bóveda del evento (DATOS/metadatos/<EVENTO>/plantillas)
    y junto al material («.trailer/boveda/plantillas»). Las tomas van por nombre y tamaño: sirve aunque la carpeta se
    mueva. No lanza nunca. Devuelve en cuántos sitios quedó."""
    n = 0
    try:
        import mejoras
        if not (activa() and mejoras.activa(2391)) or not nombre or not isinstance(datos, dict):
            return 0
        raices = [os.path.abspath(r) for r in raices or () if r and os.path.isdir(r)]
        archivo = _limpio(nombre) + ".json"
        datos = dict(datos, v=ESTRUCTURA_V, plantilla=str(nombre), guardada=time.strftime("%Y-%m-%d %H:%M:%S"))
        destinos = [os.path.join(_suya(raices), ESTRUCTURAS, archivo)]
        if en_material and _escribe_material():
            destinos += [os.path.join(r, EN_MATERIAL, ESTRUCTURAS, archivo) for r in _fuera_de_datos(raices)]
        for d in destinos:
            try:
                _guardar_json(d, datos)
                n += 1
            except Exception:
                pass
    except Exception:
        pass
    return n


# (25-dic, mejora 3080) dónde iría cada toma en los videos del programa: el plan que cuesta 23 a 38 s, una vez por evento
PLAN = "plan_de_tomas.json"
PLAN_V = 1


def toma_id(d):
    """Cómo se reconoce una toma para siempre: su nombre de cámara, la hora que le puso la cámara y lo que dura. Ni el nombre
    que le pone el programa, ni su peso, ni su carpeta, ni la hora corregida aguantan. Sin nombre de cámara, por lo demás."""
    nom = d.get("nombre_original")
    if not nom:
        try:
            import analizar_material
            nom = analizar_material._original_util(d.get("nombre") or os.path.basename(d.get("ruta") or ""))
        except Exception:
            nom = None
    return "%s|%s|%d" % (str(nom or "").strip().lower().replace("|", "_"), str(d.get("hora_camara") or d.get("hora") or "")[:19],
                         round(float(d.get("dur") or 0.0) * 10))


def leer_plan(raices):
    """{"tipo", "hecho": AAAA-MM-DD, "tomas": {toma_id: {"m": momento, "u": {video: [[segundo, desde]]}}}} o {}."""
    try:
        d = _leer_json(os.path.join(_suya(raices), PLAN))
    except Exception:
        try:                                         # (26-dic, mejora 3093) el que viaja con el material
            import carpeta_material
            d = carpeta_material.leer_evento(raices).get("plan") or {} if _mejora(3093) else {}
        except Exception:
            d = {}
    return d if d.get("v") == PLAN_V and isinstance(d.get("tomas"), dict) else {}


def guardar_plan(raices, plan):
    try:
        if activa() and leer_plan(raices).get("tomas") != plan.get("tomas"):
            _guardar_json(os.path.join(_suya(raices), PLAN), dict(plan, v=PLAN_V))
    except Exception:
        pass


def estructuras(raices):
    """{plantilla: su estructura guardada} de este evento: lo de junto al material y, si falta, lo de DATOS."""
    out = {}
    try:
        raices = [os.path.abspath(r) for r in raices or () if r and os.path.isdir(r)]
        carpetas = [os.path.join(r, EN_MATERIAL, ESTRUCTURAS) for r in raices]
        carpetas.append(os.path.join(_suya(raices), ESTRUCTURAS))
        for c in carpetas:
            try:
                nombres = os.listdir(c)
            except OSError:
                continue
            for f in nombres:
                if not f.endswith(".json"):
                    continue
                try:
                    d = _leer_json(os.path.join(c, f))
                except Exception:
                    continue
                n = d.get("plantilla") if isinstance(d, dict) else None
                if n and d.get("v") == ESTRUCTURA_V and (
                        n not in out or str(d.get("guardada") or "") > str(out[n].get("guardada") or "")):
                    out[n] = d
    except Exception:
        pass
    return out


# ====================================================================================================================
# (21-dic, lista «100 mejoras de análisis y metadatos», sección G: que no se pierda y que no se repita; 2478-2485)
# ====================================================================================================================
def _copiar_si_cambio(origen, destino):
    """Copia `origen` a `destino` si allí no está igual (mismo tamaño y misma fecha), con un temporal y reemplazo: si
    se corta, lo de antes queda entero. Conserva la fecha. True si copió. La fecha tiene que ser LA MISMA (el análisis
    se guarda dos veces en un segundo y comprimido puede pesar igual: VISTO en la prueba); solo si el disco de destino
    la redondea (FAT a 2 s, exFAT a 10 ms: su fecha cae en una centésima justa) valen hasta 2 s de diferencia."""
    so = os.stat(origen)
    try:
        sd = os.stat(destino)
        if sd.st_size == so.st_size and (sd.st_mtime_ns == so.st_mtime_ns or (
                sd.st_mtime_ns % 10000000 == 0 and abs(sd.st_mtime - so.st_mtime) <= 2.0)):
            return False
    except OSError:
        pass
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    tmp = "%s.%d-%d.tmp" % (destino, os.getpid(), threading.get_ident())
    try:
        shutil.copy2(origen, tmp)
        _reemplazar(tmp, destino)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    return True


# ----------------------------------------------------------------- (mejora 2478) las capturas de la intro, a salvo
# Las capturas que el programa saca del video cuando no hay fotos (motor.capturas_intro) viven en DATOS/trabajo/CAPTURAS
# y se van a ANTERIORES al empezar otro evento (motor.archivar_material): al volver a ese evento se sacaban otra vez y
# la IA las miraba de nuevo (VISTO en la boda del 27-nov: «Faltan fotos»). Ahora queda una copia en la bóveda del evento
# y junto a los videos, con su memoria («.capturas.json»: de qué material salieron), y de ahí vuelven.
def _es_captura(f):
    return f.upper().startswith("CAPTURA") and f.lower().endswith(".jpg") and os.path.basename(f) == f


def _partes_firma(firma):
    """[(duración tal cual, tamaño)] de una lista de «tamaño|duración» (motor._clave_video)."""
    out = []
    for x in firma or ():
        try:
            tam, dur = str(x).split("|")
            out.append((dur, int(tam)))
        except ValueError:
            pass
    return out


def claves_de_hoy(viejas, hoy):
    """Las claves «tamaño|duración» de `hoy` que son una toma de `viejas`: misma duración y el tamaño a no más de
    TOLERA bytes (al escribirle los metadatos a un video su tamaño cambia unos bytes y la clave exacta ya no casa).
    Cada toma de hoy, para una sola de las viejas. Devuelve un conjunto."""
    por_dur = {}
    for dur, tam in _partes_firma(hoy):
        por_dur.setdefault(dur, []).append(tam)
    out, usados = set(), set()
    for dur, tam in _partes_firma(viejas):
        mejor = None
        for t in por_dur.get(dur, ()):
            d = abs(t - tam)
            if d <= TOLERA and (dur, t) not in usados and (mejor is None or d < mejor[0]):
                mejor = (d, t)
        if mejor:
            usados.add((dur, mejor[1]))
            out.add("%d|%s" % (mejor[1], dur))
    return out


def misma_firma(guardada, hoy, parte=1.0):
    """¿El material de `hoy` es el de `guardada`? (listas de «tamaño|duración» de los videos). Con parte=1.0, los
    mismos videos uno a uno (con la tolerancia de claves_de_hoy); con menos, que al menos esa parte de los guardados
    siga hoy (el mismo evento con videos de más o de menos)."""
    try:
        a, b = _partes_firma(guardada), _partes_firma(hoy)
        if not a or not b:
            return False
        n = len(claves_de_hoy(guardada, hoy))
        if parte >= 1.0:
            return len(a) == len(b) == n
        return n >= parte * len(a)
    except Exception:
        return False


def _raiz_de_videos(raices, videos=None):
    """La carpeta del evento (fuera de DATOS) con más videos; sin lista de videos, la primera."""
    fuera = _fuera_de_datos(_hojas(raices))
    if not fuera:
        return None
    cuenta = dict.fromkeys(fuera, 0)
    for v in videos or ():
        try:
            nc = os.path.normcase(os.path.abspath(v))
        except Exception:
            continue
        for r in fuera:
            if nc.startswith(os.path.normcase(r) + os.sep):
                cuenta[r] += 1
                break
    return max(fuera, key=lambda r: cuenta[r])


def capturas_guardar(origen, raices, videos=None):
    """Deja en la bóveda las capturas de la intro que hay en `origen` (rutas.CAPTURAS) con sus memorias: en
    DATOS/metadatos/<EVENTO>/capturas y, si se puede escribir junto al material, en «.trailer/boveda/capturas» de la
    carpeta con más videos (`videos`: sus rutas). Solo copia lo que cambió. No lanza nunca. Devuelve cuántos copió."""
    n = 0
    try:
        if not (activa() and _mejora(2478)) or not os.path.isdir(origen):
            return 0
        nombres = sorted(f for f in os.listdir(origen) if _es_captura(f))
        if not nombres:
            return 0
        raices = [os.path.abspath(r) for r in raices or () if r and os.path.isdir(r)]
        destinos = [os.path.join(_suya(raices), CAPTURAS_DIR)]
        if _escribe_material():
            r = _raiz_de_videos(raices, videos)
            if r:
                destinos.append(os.path.join(r, EN_MATERIAL, CAPTURAS_DIR))
        memorias = [m for m in CAPTURAS_MEMORIAS if os.path.isfile(os.path.join(origen, m))]
        for d in destinos:
            try:
                cambio = 0
                for f in nombres + memorias:
                    cambio += _copiar_si_cambio(os.path.join(origen, f), os.path.join(d, f))
                ruta_i = os.path.join(d, "indice.json")
                try:
                    antes = _leer_json(ruta_i).get("archivos")
                except Exception:
                    antes = None
                if cambio or antes != nombres:       # el índice dice cuáles valen HOY (nada se borra de la copia)
                    _guardar_json(ruta_i, {"v": VERSION, "archivos": nombres,
                                           "guardado": time.strftime("%Y-%m-%d %H:%M:%S")})
                n += cambio
            except Exception:
                pass                                 # disco de solo lectura o lleno: queda la otra copia
    except Exception:
        pass
    return n


def capturas_recuperar(destino, raices, firma, log=None):
    """Si en `destino` (rutas.CAPTURAS) no hay capturas, trae las de la bóveda: las de junto al material, las de la
    bóveda del evento o las de la copia del otro disco, siempre que salieran de ESTE material (`firma`:
    «tamaño|duración» de los videos de hoy; al menos la mitad de los de entonces siguen). Vuelven con su fecha y sus
    memorias. No lanza nunca. Devuelve cuántas trajo."""
    try:
        if not (activa() and _mejora(2478)) or not firma:
            return 0
        try:
            if any(_es_captura(f) for f in os.listdir(destino)):
                return 0                             # ya hay: no se mezclan
        except OSError:
            pass
        raices = [os.path.abspath(r) for r in raices or () if r and os.path.isdir(r)]
        fuentes = [os.path.join(r, EN_MATERIAL, CAPTURAS_DIR) for r in _fuera_de_datos(raices)]
        fuentes += [os.path.join(_suya(_hojas(raices)), CAPTURAS_DIR)]
        fuentes += [os.path.join(dentro(os.path.join(b, _nombre_en_copia(raices))), CAPTURAS_DIR) for b in _bases()[1:]]
        for d in fuentes:
            try:
                nombres = [f for f in _leer_json(os.path.join(d, "indice.json")).get("archivos") or []
                           if _es_captura(str(f)) and os.path.isfile(os.path.join(d, f))]
                mem = _leer_json(os.path.join(d, CAPTURAS_MEMORIAS[0]))
            except Exception:
                continue
            if not nombres or not isinstance(mem, dict) or not misma_firma(mem.get("material"), firma, 0.5):
                continue
            os.makedirs(destino, exist_ok=True)
            n = 0
            for f in nombres:
                _copiar_si_cambio(os.path.join(d, f), os.path.join(destino, f))
                n += 1
            for m in CAPTURAS_MEMORIAS:
                if os.path.isfile(os.path.join(d, m)):
                    _copiar_si_cambio(os.path.join(d, m), os.path.join(destino, m))
            if log:
                log("Capturas para la intro: %d recuperadas de la bóveda de metadatos (no se sacan otra vez del video "
                    "ni las vuelve a mirar la IA)." % n)
            return n
    except Exception:
        pass
    return 0


# ------------------------------------------------------------------- (mejora 2484) la huella corta del contenido
# Para reconocer un archivo aunque cambie de nombre Y de carpeta. Qué trozos no cambian: a un VIDEO el programa le
# reescribe solo la cola (metadatos.escribir: desde «moov», que va al final; con «moov» delante no lo toca) y a una
# FOTO le mete el paquete XMP en la cabecera, antes de la imagen (metadatos._escribir_jpg): todo lo demás queda igual
# pero corrido. Por eso la huella son DOS listas de trozos de 64 KB, todos en su mitad del archivo: los contados desde
# el principio (0, 1 MB, 16 MB, 256 MB: iguales en un video con metadatos nuevos) y los contados desde el final
# (iguales en una foto con metadatos nuevos). Dos archivos son el mismo si una de las dos listas casa y el tamaño no
# se aleja más de HUELLA_TOLERA. MEDIDO (21-dic, boda 19-dic: 536 archivos, 20,8 GB, en D:): 0,27 s las 536 (0,5 ms por
# archivo), 536 principios y 536 finales distintos y ninguna pareja de archivos distintos que se confunda; y con el
# escritor real (metadatos.escribir sobre copias): 3 MOV con el principio igual y 3 JPG con el final igual.
def _trozo(b):
    return hashlib.blake2b(b, digest_size=6).hexdigest()


def huella_contenido(ruta):
    """[tamaño, trozos desde el principio, trozos desde el final] (cada trozo, 12 letras) o None si no se puede leer
    o mide menos de 128 KB. Lee como mucho 8 trozos de 64 KB: no depende de lo que pese el archivo."""
    try:
        tam = os.path.getsize(ruta)
        if tam < 2 * BLOQUE:
            return None
        mitad = tam // 2
        saltos = [s for s in (0,) + HUELLA_SALTOS if s + BLOQUE <= mitad]
        a, z = [], []
        with open(ruta, "rb", buffering=0) as f:
            for s in saltos:
                f.seek(s)
                a.append(_trozo(f.read(BLOQUE)))
            for s in saltos:
                f.seek(tam - s - BLOQUE)
                z.append(_trozo(f.read(BLOQUE)))
        return [tam, "".join(a), "".join(z)]
    except (OSError, ValueError):
        return None


def _segundos_de_huella(ruta):
    """El tope de una pasada sacando huellas: en un disco que gira o por USB (rendimiento.disco_lento) cada trozo es un
    salto del cabezal, y ahí va de a poco (lo que falte, en la pasada siguiente)."""
    try:
        import rendimiento
        if ruta and rendimiento.disco_lento(ruta)[0]:
            return HUELLA_SEGUNDOS / 4.0
    except Exception:
        pass
    return HUELLA_SEGUNDOS


def _mismo_tramo(x, y):
    """Dos listas de trozos casan si son iguales en lo que comparten (un archivo que cruza 2, 32 o 512 MB al cambiarle
    los metadatos gana o pierde un trozo: como mucho uno de diferencia)."""
    n = min(len(x), len(y))
    return n >= 12 and abs(len(x) - len(y)) <= 12 and x[:n] == y[:n]


def _misma_huella(a, b):
    try:
        return abs(int(a[0]) - int(b[0])) <= HUELLA_TOLERA and (_mismo_tramo(a[1], b[1]) or _mismo_tramo(a[2], b[2]))
    except (TypeError, ValueError, IndexError):
        return False


def _leer_huellas(ruta):
    try:
        g = _leer_gz(ruta)
        h = g.get("h") if g.get("v") == HUELLA_V else None
        return h if isinstance(h, dict) else {}
    except Exception:
        return {}


def _huellas_al_dia(evento, suyas, por_raiz, en_material=True):
    """La huella del contenido de cada archivo del evento, en DATOS/metadatos/<EVENTO>/huellas_contenido.json.gz y junto
    al material. Lo ya sacado no se repite: por «nombre|tamaño» y, si el archivo cambió de nombre o ganó sus metadatos
    (_es_de), se queda con la que tenía. Con tope de tiempo por pasada. Devuelve cuántos archivos la llevan."""
    ruta_c = os.path.join(dentro(carpeta_evento(evento)), HUELLAS)
    antes = _leer_huellas(ruta_c)
    idx = _indice(antes)
    nuevo, fin = {}, None
    for k, v in suyas.items():
        if k in antes:
            nuevo[k] = antes[k]
            continue
        vieja = _es_de(k, idx)
        if vieja:
            nuevo[k] = antes[vieja]
            continue
        if fin is None:
            fin = time.time() + _segundos_de_huella(v.get("ruta"))
        if time.time() < fin:
            h = huella_contenido(v.get("ruta") or "")
            if h:
                nuevo[k] = h
    if nuevo != antes:
        _guardar_gz(ruta_c, {"v": HUELLA_V, "h": nuevo})
    if en_material and _escribe_material():
        datos = os.path.normcase(os.path.abspath(rutas.DATOS)) + os.sep
        for r, d in por_raiz.items():
            if not d or (os.path.normcase(r) + os.sep).startswith(datos):
                continue
            try:
                sub = {k: nuevo[k] for k in d if k in nuevo}
                destino = os.path.join(r, EN_MATERIAL, HUELLAS)
                if sub and sub != _leer_huellas(destino):
                    _guardar_gz(destino, {"v": HUELLA_V, "h": sub})
            except Exception:
                pass                                 # disco de solo lectura: queda lo central
    return len(nuevo)


def _huellas_guardadas(raices):
    """[(tamaño, principio, final, fuente, clave de entonces)] de todas las huellas guardadas: las de cada evento de la
    bóveda (y de la copia del otro disco) y las de junto al material. fuente = ("central"|"material", carpeta)."""
    out = []
    fuentes = []
    for base in _bases():
        try:
            fuentes += [(("central", os.path.join(base, ev)), os.path.join(dentro(os.path.join(base, ev)), HUELLAS))
                        for ev in os.listdir(base)]
        except OSError:
            pass
    fuentes += [(("material", r), os.path.join(r, EN_MATERIAL, HUELLAS)) for r in raices]
    for fuente, ruta in fuentes:
        if not os.path.isfile(ruta):
            continue
        for k, h in _leer_huellas(ruta).items():
            try:
                out.append((int(h[0]), str(h[1]), str(h[2]), fuente, k))
            except (TypeError, ValueError, IndexError):
                pass
    return out


def _analisis_de(fuente):
    """Los análisis guardados de una fuente, del más nuevo al más viejo: {clave: lo analizado}."""
    tipo, carpeta = fuente
    if tipo == "central":
        carpeta = dentro(carpeta)
        candidatas, copias = [os.path.join(carpeta, "analisis.json.gz")], os.path.join(carpeta, "copias")
    else:
        candidatas, copias = [], os.path.join(carpeta, COPIAS_MATERIAL_DIR)
    try:
        candidatas += [os.path.join(copias, f) for f in sorted(os.listdir(copias), reverse=True)
                       if f.endswith(".json.gz")]
    except OSError:
        pass
    if tipo != "central":
        candidatas.append(os.path.join(carpeta, ".trailer", "analisis.json"))    # la ficha de analizar_material
    for ruta in candidatas:
        try:
            g = (_leer_gz(ruta) if ruta.endswith(".gz") else _leer_json(ruta)).get("cache")
        except Exception:
            continue
        if isinstance(g, dict):
            yield g


_YA_PROBADAS = set()         # claves de hoy ya buscadas por su huella en este proceso (analizar() pasa 3 veces)


def _recuperar_por_huella(cache, claves, raices):
    """Lo que sigue sin análisis tras buscarlo por nombre y tamaño se busca por su CONTENIDO (el archivo cambió de
    nombre y de carpeta: renombrado a mano, o devuelto a su nombre de cámara). Solo se lee un archivo si hay una huella
    guardada con su tamaño (± HUELLA_TOLERA); y si los primeros HUELLA_INTENTOS no encuentran pareja, el material es
    nuevo y no se sigue. Devuelve ({clave de hoy: [claves de entonces]}, análisis recuperados)."""
    faltan = [k for k in claves if k not in _YA_PROBADAS
              and (not isinstance(cache.get(k), dict) or cache[k].get("error"))]
    if not faltan:
        return {}, 0
    guardadas = sorted(_huellas_guardadas(raices), key=lambda g: g[0])
    tams = [g[0] for g in guardadas]

    def cerca(tam):
        return guardadas[bisect.bisect_left(tams, tam - HUELLA_TOLERA):bisect.bisect_right(tams, tam + HUELLA_TOLERA)]
    cand = []
    for k in faltan:
        p = _partes(k)
        if p and p[1] >= 2 * BLOQUE and cerca(p[1]):
            cand.append(k)
        else:
            _YA_PROBADAS.add(k)
    if not cand:
        return {}, 0
    ruta_de = _rutas_de_hoy(None, raices)
    pares, sin, fin = {}, 0, time.time() + _segundos_de_huella(ruta_de.get(cand[0]))
    for k in cand:
        if time.time() > fin:
            break                                    # lo que falte, en la pasada siguiente
        _YA_PROBADAS.add(k)
        ruta = ruta_de.get(k)
        h = huella_contenido(ruta) if ruta else None
        hallado = {}
        for g in (cerca(h[0]) if h else ()):
            if _misma_huella(h, g):
                hallado.setdefault(g[3], set()).add(g[4])
        # dos archivos distintos de la MISMA fuente con esa huella: no distingue (cabeceras iguales), no se usa
        hallado = {f: next(iter(v)) for f, v in hallado.items() if len(v) == 1}
        if hallado:
            pares[k] = hallado
        else:
            sin += 1
            if not pares and sin >= HUELLA_INTENTOS:
                _YA_PROBADAS.update(cand)
                break
    if not pares:
        return {}, 0
    por_fuente = {}
    for k, h in pares.items():
        for f, vieja in h.items():
            por_fuente.setdefault(f, {})[k] = vieja
    n, puestos = 0, set()
    for f in sorted(por_fuente):                     # lo central antes que lo de junto al material
        pend = {k: v for k, v in por_fuente[f].items() if k not in puestos}
        for guardado in _analisis_de(f):
            if not pend:
                break
            idx = None
            for k, vieja in list(pend.items()):
                v = guardado.get(vieja)
                if v is None:
                    idx = idx if idx is not None else _indice(guardado)
                    v = guardado.get(_es_de(vieja, idx) or "")
                if isinstance(v, dict) and not v.get("error"):
                    cache[k] = v
                    puestos.add(k)
                    del pend[k]
                    n += 1
    return {k: sorted(set(h.values())) for k, h in pares.items()}, n


# ------------------------------------------------------------------- (mejora 2482) la copia en otro disco
def destino_copia():
    """La carpeta (de otro disco) donde va la segunda copia de la bóveda: TRAILER_BOVEDA_COPIA o «boveda_copia» del
    estado del programa (lo pone poner_destino_copia). '' = sin copia."""
    d = os.environ.get("TRAILER_BOVEDA_COPIA", "").strip()
    if not d:
        try:
            with open(rutas.ESTADO, encoding="utf-8") as f:
                d = str(json.load(f).get(ESTADO_COPIA) or "").strip()
        except Exception:
            d = ""
    return d


def poner_destino_copia(destino):
    """Guarda en el estado del programa dónde va la segunda copia ('' o None la quita). Devuelve lo que quedó."""
    import motor
    destino = os.path.abspath(destino) if destino else ""
    with motor._CANDADO_ESTADO:
        est = motor.leer_estado()
        if destino:
            est[ESTADO_COPIA] = destino
        else:
            est.pop(ESTADO_COPIA, None)
        motor.guardar_estado(est)
    return destino


def _bases():
    """Dónde hay bóvedas de eventos: DATOS/metadatos y (mejora 2482) la copia del otro disco, si está a la vista."""
    out = [os.path.join(rutas.DATOS, CARPETA)]
    try:
        if _mejora(2482):
            d = destino_copia()
            b = os.path.join(d, COPIA_CARPETA) if d else ""
            if b and os.path.isdir(b) and os.path.normcase(os.path.abspath(b)) != os.path.normcase(
                    os.path.abspath(out[0])):
                out.append(b)
    except Exception:
        pass
    return out


def _nombre_en_copia(raices):
    """Cómo se llama la carpeta de este evento (en la copia del otro disco se llama igual)."""
    import carpeta_evento as ce
    c = ce.de(_hojas(raices)) if ce.activa() else None
    return os.path.basename(c) if c else _limpio(nombre_evento(_hojas(raices))) or "evento"


def _copiar_arbol(origen, destino, res):
    for carpeta, _subs, fs in os.walk(origen):
        rel = os.path.relpath(carpeta, origen)
        for f in fs:
            if f.endswith(".tmp"):
                continue
            try:
                o = os.path.join(carpeta, f)
                if _copiar_si_cambio(o, os.path.normpath(os.path.join(destino, rel, f))):
                    res["copiados"] += 1
                    res["bytes"] += os.path.getsize(o)
                else:
                    res["iguales"] += 1
            except OSError as ex:
                res["error"] = str(ex)               # disco lleno o quitado a medias: lo demás sigue


def copiar_a(destino, evento=None, raices=None, log=None):
    """La segunda copia de la bóveda en `destino` (una carpeta de OTRO disco, que ya exista: un disco quitado no se
    crea): <destino>/METADATOS TRAILER AUTOMATICO/<EVENTO>/… igual que DATOS/metadatos; solo copia lo que cambió
    (tamaño o fecha) y nunca borra salvo las copias fechadas que pasan de COPIAS. Con `evento`, solo ese; con `raices`,
    además lo de «.trailer/boveda» de cada carpeta del material (en «JUNTO AL MATERIAL»). De ahí lo lee `recuperar` si
    falta en DATOS. No lanza nunca. Devuelve {"destino", "copiados", "iguales", "bytes", "s", "error"}."""
    res = {"destino": "", "copiados": 0, "iguales": 0, "bytes": 0, "s": 0.0, "error": ""}
    t0 = time.time()
    try:
        if not (activa() and _mejora(2482)) or not destino:
            return res
        destino = os.path.abspath(destino)
        if not os.path.isdir(destino):
            res["error"] = "no está"
            return res
        origen = os.path.join(rutas.DATOS, CARPETA)
        base = res["destino"] = os.path.join(destino, COPIA_CARPETA)
        nb, no = os.path.normcase(base) + os.sep, os.path.normcase(os.path.abspath(origen)) + os.sep
        if nb.startswith(no) or no.startswith(nb):
            res["error"] = "es la misma carpeta"
            return res
        try:
            eventos = [_limpio(evento) or "evento"] if evento else sorted(os.listdir(origen))
        except OSError:
            eventos = []
        for ev in eventos:
            if os.path.isdir(os.path.join(origen, ev)):
                _copiar_arbol(os.path.join(origen, ev), os.path.join(base, ev), res)
                _podar(os.path.join(dentro(os.path.join(base, ev)), "copias"), COPIAS)
        if evento:
            for r in _fuera_de_datos(raices):
                junto = os.path.join(r, EN_MATERIAL)
                if os.path.isdir(junto):
                    nombre = "%s %s" % (_limpio(os.path.basename(r.rstrip("\\/"))) or "carpeta",
                                        _firma(os.path.normcase(r))[:6])
                    _copiar_arbol(junto, os.path.join(base, _limpio(evento) or "evento", COPIA_MATERIAL, nombre), res)
    except Exception as ex:
        res["error"] = str(ex)
    res["s"] = time.time() - t0
    if log and res["copiados"] and res["s"] >= 3:
        log("Segunda copia de la bóveda de metadatos al día en %.0f s (%s)." % (res["s"], res["destino"]))
    return res


# ------------------------------------------------------------------- (mejora 2483) ¿está completo el análisis?
def _lista_de_caches(con_archivables=False):
    lista = [(a, ll, False) for a, ll in _caches() + (ARCHIVABLES if con_archivables else ())]
    if _mejora(2477):
        lista += [(a, None, True) for a in CACHES_RUTA]
    return lista


def _suyas_de(archivo, llave, por_camino, dic, idx, por_ruta):
    """{clave del caché de DATOS: clave como va en la bóveda} de las entradas de `dic` que son de los archivos de
    `idx` (por nombre y tamaño; las de clave por ruta, con _ruta_a_boveda)."""
    out = {}
    for k in dic:
        nk = _ruta_a_boveda(archivo, k, por_ruta, idx) if por_camino else (k if _es_de(k, idx) else None)
        if nk:
            out[k] = nk
    return out


def comprobar(raices, archivos=None):
    """«¿Está completo el análisis de este evento?» Mira, sin cambiar nada: que cada foto y video de las carpetas del
    evento (`archivos`: sus rutas; sin la lista, lo que hay hoy en `raices`) tenga su análisis en la bóveda, que cada
    video lleve lo que vio la IA, y que lo que el programa tiene en sus cachés (huellas, cortes, giros, encuadre, ruido,
    volumen, sincronía) esté también junto al material. Devuelve {"completo", "evento", "archivos", "con_analisis",
    "videos", "con_ia", "central", "copias", "carpetas", "junto_al_material", "caches": {caché: {"programa", "boveda"}},
    "capturas", "huellas", "plantillas", "sin_analisis": [nombres], "sin_ia": [nombres], "faltan": [frases]}."""
    res = {"completo": False, "evento": "", "archivos": 0, "con_analisis": 0, "videos": 0, "con_ia": 0,
           "central": False, "copias": 0, "carpetas": 0, "junto_al_material": 0, "caches": {}, "capturas": 0,
           "huellas": 0, "plantillas": 0, "sin_analisis": [], "sin_ia": [], "faltan": []}
    if not _mejora(2483):
        return res
    try:
        hojas = _hojas(raices)
        carpeta, evento = _suya(hojas), _nombre_en_copia(hojas)
        res["evento"] = evento
        hoy = {}                                     # «nombre|tamaño» -> ruta
        if archivos is None:
            for r in hojas:
                for k, ruta in _archivos_de(r).items():
                    if ruta.lower().endswith(EXT_FOTO + EXT_VIDEO):
                        hoy.setdefault(k, ruta)
        else:
            for ruta in archivos:
                try:
                    hoy.setdefault("%s|%d" % (os.path.basename(ruta), os.path.getsize(ruta)), ruta)
                except OSError:
                    pass
        res["archivos"] = len(hoy)
        try:
            guardado = _leer_gz(os.path.join(carpeta, "analisis.json.gz")).get("cache") or {}
            res["central"] = True
        except Exception:
            guardado = {}
        try:
            res["copias"] = len([f for f in os.listdir(os.path.join(carpeta, "copias")) if f.endswith(".json.gz")])
        except OSError:
            pass
        idx_g = _indice(guardado)
        for k, ruta in hoy.items():
            v = guardado.get(k) or guardado.get(_es_de(k, idx_g) or "")
            if not isinstance(v, dict) or v.get("error"):
                res["sin_analisis"].append(os.path.basename(ruta))
                continue
            res["con_analisis"] += 1
            if ruta.lower().endswith(EXT_VIDEO):
                res["videos"] += 1
                if (v.get("ia") or {}).get("v"):
                    res["con_ia"] += 1
                else:
                    res["sin_ia"].append(os.path.basename(ruta))
        # los cachés: lo que el programa tiene de estos archivos contra lo que hay junto al material
        idx = _indice(hoy)
        por_ruta = {os.path.normcase(os.path.abspath(r)): k for k, r in hoy.items()}
        fuera = _fuera_de_datos(hojas)
        res["carpetas"] = len(fuera)
        res["junto_al_material"] = sum(1 for r in fuera if os.path.isfile(os.path.join(r, EN_MATERIAL, "indice.json")))
        solo_programa = []
        for archivo, llave, por_camino in _lista_de_caches():
            en_datos = 0
            try:
                datos = _leer_json(os.path.join(rutas.ANALISIS, archivo))
                dic = datos.get(llave) if llave else datos
                sub = dict.fromkeys(_suyas_de(archivo, llave, por_camino, dic, idx, por_ruta).values())
                en_datos = len(_una_por_archivo(sub, idx, archivo))
            except Exception:
                pass
            juntos = {}
            for r in fuera:
                try:
                    g = _leer_gz(os.path.join(r, EN_MATERIAL, archivo + ".gz")).get("d") or {}
                    juntos.update((k, 1) for k in g if _es_de(k, idx))
                except Exception:
                    pass
            en_boveda = len(_una_por_archivo(juntos, idx, archivo))
            res["caches"][archivo] = {"programa": en_datos, "boveda": en_boveda}
            if en_datos > en_boveda:
                solo_programa.append("%s (%d)" % (archivo[:-5], en_datos - en_boveda))
        try:
            res["capturas"] = len(_leer_json(os.path.join(carpeta, CAPTURAS_DIR, "indice.json")).get("archivos") or [])
        except Exception:
            pass
        res["huellas"] = len(_leer_huellas(os.path.join(carpeta, HUELLAS)))
        res["plantillas"] = len(estructuras(hojas))
        f = res["faltan"]
        if not hoy:
            f.append("No hay fotos ni videos en las carpetas del evento.")
        if not res["central"]:
            f.append("El análisis de este evento no está en la bóveda (se guarda al terminar de analizar).")
        if res["sin_analisis"]:
            n = len(res["sin_analisis"])
            f.append("%d archivo%s sin analizar: %s%s." % (n, "" if n == 1 else "s", ", ".join(res["sin_analisis"][:5]),
                                                          "…" if n > 5 else ""))
        if res["sin_ia"]:
            n = len(res["sin_ia"])
            f.append("%d video%s sin lo que ve la IA: %s%s." % (n, "" if n == 1 else "s", ", ".join(res["sin_ia"][:5]),
                                                               "…" if n > 5 else ""))
        if _escribe_material() and fuera:
            if res["junto_al_material"] < len(fuera):
                f.append("%d carpeta%s del material sin su bóveda («.trailer/boveda»)." % (
                    len(fuera) - res["junto_al_material"], "" if len(fuera) - res["junto_al_material"] == 1 else "s"))
            if solo_programa:
                f.append("Datos que están en el programa y aún no junto al material: %s (se copian al terminar de "
                         "analizar o de armar)." % ", ".join(solo_programa))
        res["completo"] = not f
    except Exception as ex:
        res["faltan"].append("No se pudo comprobar (%s)." % ex)
    return res


# ------------------------------------------------------------------- (mejora 2481, APAGADA) eventos sin material
def archivar_viejos(simular=True, log=None):
    """Lo de los eventos cuyo material ya NO existe (ninguna de las carpetas que anotó su bóveda está): sus entradas
    en los cachés de DATOS/analisis (huellas, cortes, giros, encuadre, personas, ruido, volumen, sincronía) que no sean
    también de un evento con material. Con simular=True (de fábrica) SOLO lista qué archivaría y cuánto ocupa. Con
    simular=False y la mejora 2481 encendida, las pasa comprimidas a DATOS/metadatos/<EVENTO>/archivo (primero se
    escribe y se relee el archivo; después se quitan del caché) y, si el material vuelve, `recuperar` las devuelve.
    Nunca toca el material ni el análisis del evento, y no borra nada. Ojo: un disco externo desconectado también es
    «material que no existe»; por eso lo decide la persona. No lanza nunca.
    Devuelve {"simulado", "eventos": [{"evento", "carpetas", "archivos", "entradas": {caché: n}, "bytes"}],
    "entradas", "bytes", "archivado"}."""
    res = {"simulado": True, "eventos": [], "entradas": 0, "bytes": 0, "archivado": 0}
    try:
        if not activa():
            return res
        hacer = (not simular) and _mejora(2481)
        res["simulado"] = not hacer
        base = os.path.join(rutas.DATOS, CARPETA)
        try:
            with open(rutas.ESTADO, encoding="utf-8") as fe:
                est = json.load(fe)
        except Exception:
            est = {}
        actual = _limpio(est.get("evento"))
        en_uso = {os.path.normcase(os.path.abspath(c)) for c in est.get("carpetas") or [] if isinstance(c, str)}
        datos_nc = os.path.normcase(os.path.abspath(rutas.DATOS)) + os.sep
        viejos, vivos = [], {}
        for ev in sorted(os.listdir(base)):
            carpeta = dentro(os.path.join(base, ev))
            try:
                estado = _leer_json(os.path.join(carpeta, "estado.json"))
                guardado = _leer_gz(os.path.join(carpeta, "analisis.json.gz")).get("cache") or {}
            except Exception:
                continue                             # sin estado o sin análisis legible: no se toca
            fuera = [c for c in estado.get("carpetas") or [] if isinstance(c, str)
                     and not (os.path.normcase(os.path.abspath(c)) + os.sep).startswith(datos_nc)]
            if fuera and ev != actual and not any(os.path.isdir(c) for c in fuera) and not any(
                    os.path.normcase(os.path.abspath(c)) in en_uso for c in fuera):
                viejos.append((ev, carpeta, fuera, guardado))
            else:
                vivos.update(dict.fromkeys(guardado))
        if not viejos:
            return res
        try:                                         # lo que el programa tiene analizado ahora también está «vivo»
            vivos.update(dict.fromkeys(_leer_json(os.path.join(rutas.ANALISIS, "material.json")).get("cache") or {}))
        except Exception:
            pass
        idx_vivos = _indice(vivos)
        datos_de, tocados = {}, set()
        for ev, carpeta, fuera, guardado in viejos:
            idx_v, por_ruta = _indice(guardado), _por_ruta(guardado)
            info = {"evento": ev, "carpetas": fuera, "archivos": len(guardado), "entradas": {}, "bytes": 0}
            mover = {}
            for archivo, llave, por_camino in _lista_de_caches(True):
                if archivo not in datos_de:
                    try:
                        datos_de[archivo] = _leer_json(os.path.join(rutas.ANALISIS, archivo))
                    except Exception:
                        datos_de[archivo] = None
                datos = datos_de[archivo]
                dic = (datos.get(llave) if llave else datos) if isinstance(datos, dict) else None
                if not isinstance(dic, dict):
                    continue
                suyas = {k: nk for k, nk in _suyas_de(archivo, llave, por_camino, dic, idx_v, por_ruta).items()
                         if not _es_de(nk, idx_vivos)}
                if suyas:
                    info["entradas"][archivo] = len(suyas)
                    info["bytes"] += sum(len(k) + 4 + len(json.dumps(dic[k], separators=(",", ":"))) for k in suyas)
                    mover[archivo] = (llave, por_camino, suyas)
            res["eventos"].append(info)
            res["entradas"] += sum(info["entradas"].values())
            res["bytes"] += info["bytes"]
            if hacer and mover:
                res["archivado"] += _archivar(carpeta, guardado, mover, datos_de, tocados)
        for archivo in tocados:                      # los cachés de DATOS, ya sin lo archivado
            try:
                _escribir_cache(os.path.join(rutas.ANALISIS, archivo), datos_de[archivo])
            except Exception as ex:
                if log:
                    log("Aviso: no se pudo guardar %s sin lo archivado (%s); lo archivado queda en los dos sitios."
                        % (archivo, ex))
        if log and res["eventos"]:
            log("%s de %d evento%s sin material: %d datos, %.1f MB." % (
                "Archivado lo" if hacer else "Se podría archivar lo", len(res["eventos"]),
                "" if len(res["eventos"]) == 1 else "s", res["entradas"], res["bytes"] / 1e6))
    except Exception as ex:
        if log:
            log("Aviso: no se pudo revisar lo de eventos sin material (%s)." % ex)
    return res


def _archivar(carpeta, guardado, mover, datos_de, tocados):
    """Pasa las entradas de `mover` a <carpeta>/archivo/<caché>.gz (misma forma que «.trailer/boveda») y, solo tras
    releer lo escrito, las quita de los diccionarios de `datos_de`. Devuelve cuántas archivó."""
    d = os.path.join(carpeta, ARCHIVO)
    n = 0
    for archivo, (llave, por_camino, suyas) in mover.items():
        datos = datos_de[archivo]
        dic = datos.get(llave) if llave else datos
        destino = os.path.join(d, archivo + ".gz")
        try:
            sub = _leer_gz(destino).get("d") or {}
        except Exception:
            sub = {}
        for k, nk in suyas.items():
            sub[nk] = dic[k]
        resto = {k: v for k, v in datos.items() if k != llave and not isinstance(v, (dict, list))} if llave else {}
        obj = {"v": VERSION, "de": archivo, "llave": llave, "resto": resto, "d": sub}
        if por_camino:
            obj["forma"] = "ruta"
        try:
            _guardar_gz(destino, obj)
            if len(_leer_gz(destino).get("d") or {}) != len(sub):
                continue
        except Exception:
            continue                                 # no quedó escrito: el caché no se toca
        for k in suyas:
            dic.pop(k, None)
        tocados.add(archivo)
        n += len(suyas)
    try:                                             # los nombres de lo archivado: recuperar mira aquí antes de abrir
        ruta_n = os.path.join(d, "nombres.json")
        try:
            nombres = set(_leer_json(ruta_n))
        except Exception:
            nombres = set()
        nombres |= {p[0] for p in (_partes(k) for k in guardado) if p}
        _guardar_json(ruta_n, sorted(nombres))
    except Exception:
        pass
    return n


# ------------------------------------------------------------------- (mejora 2485) qué le falta a cada toma
def versiones_de_hoy():
    """La versión de HOY de cada cosa que una IA (o una medida) deja en el análisis de una toma. Cada módulo se importa
    aquí dentro y, si no está, su campo no se comprueba."""
    out = {}
    try:
        import vision_ia
        out.update(ia=vision_ia.VERSION, instantes=vision_ia.INSTANTES_V, detalle=vision_ia.DETALLE_V,
                   segunda=vision_ia.SEGUNDA_V, mirada=vision_ia.MIRADA_V,
                   instantes_desde_s=vision_ia.INSTANTES_DESDE_S, sin_mirar=vision_ia.SIN_MIRAR)
    except Exception:
        pass
    try:
        import analizar_material
        out.update(analisis=analizar_material.VERSION, medidas=analizar_material.MEDIDAS_V,
                   max_fotos_ia=analizar_material.MAX_FOTOS_IA)
    except Exception:
        pass
    for campo, modulo in (("ia_tomas", "ia_tomas"), ("florence", "florence"), ("oido", "oido")):
        try:
            out[campo] = __import__(modulo).VERSION
        except Exception:
            pass
    return out


def que_falta(cache, versiones=None):
    """{campo: [claves]}: a qué tomas del análisis (`cache`: {clave: lo analizado}, o la lista de items) les falta o
    se les quedó vieja cada cosa, con las MISMAS reglas con las que el análisis decide hoy qué rehacer. Así, al cambiar
    la pregunta de una IA (sube su versión) se ve qué campo hay que rehacer y en qué tomas, y nada más. No cambia nada.
    `versiones`: {campo: versión de hoy} (sin él, versiones_de_hoy()); un campo que no venga no se comprueba.
      analisis   las medidas de la toma (analizar_material.VERSION)                       d["v"]
      ia         la mirada de la IA: escena, etiquetas, sirve (vision_ia.VERSION)         d["ia"]["v"]
      instantes  cuadro a cuadro (vision_ia.INSTANTES_V; fotos, solo con pocas fotos)     d["ia"]["instantes_v"]
      medidas    cuadros que las medidas saltaron (analizar_material.MEDIDAS_V)           d["ia"]["medidas_v"]
      detalle    la IA grande, de principio a fin (vision_ia.DETALLE_V; videos ≥ 1 s)     d["ia"]["detalle"]["v"]
      segunda    la segunda mirada a lo descartado (vision_ia.SEGUNDA_V; si la tiene)     d["ia"]["segunda"]["v"]
      mirada     ojos, sonrisa y mirada de las fotos (vision_ia.MIRADA_V; si la tiene)    d["mirada"]["v"]
      florence   lo que se ve en cada foto (florence.VERSION)                             d["florence"]["v"]
      ia_tomas   belleza, momentos clave, gente (ia_tomas.VERSION; no videos ≤ 0,5 s)     d["ia_tomas"]["v"]
      oido       lo que se oye (oido.VERSION; videos ya escuchados con una versión vieja) d["oido"]["v"]"""
    out = {}
    if not _mejora(2485):
        return out
    try:
        V = versiones if versiones is not None else versiones_de_hoy()
        if isinstance(cache, dict):
            pares = list(cache.items())
        else:
            pares = [(str(d.get("nombre") or d.get("ruta") or i), d) for i, d in enumerate(cache or ())
                     if isinstance(d, dict)]
        pocas_fotos = sum(1 for _k, d in pares if isinstance(d, dict) and d.get("tipo") == "foto") <= V.get(
            "max_fotos_ia", float("inf"))
        desde = float(V.get("instantes_desde_s") or 0.0)

        def falta(campo, k):
            out.setdefault(campo, []).append(k)
        for k, d in pares:
            if not isinstance(d, dict) or d.get("error"):
                continue
            ia = d.get("ia") or {}
            foto = d.get("tipo") == "foto"
            dur = float(d.get("dur") or 0.0)
            if "analisis" in V and d.get("v", 0) < V["analisis"]:
                falta("analisis", k)
            if "ia" in V and ia.get("v", 0) < V["ia"] and (not foto or pocas_fotos):
                falta("ia", k)
            if "instantes" in V and (not foto or pocas_fotos) and (foto or dur >= desde) \
                    and ia.get("instantes_v", 0) < V["instantes"]:
                falta("instantes", k)
            if "medidas" in V and not foto and ia.get("instantes_v", 0) >= V.get("instantes", 0) \
                    and ia.get("medidas_v", 0) < V["medidas"] and any(
                        len(x) > 3 and x[2] is None and x[3] == V.get("sin_mirar", "medidas")
                        for x in ia.get("instantes") or []):
                falta("medidas", k)
            if "detalle" in V and not foto and dur >= 1.0 and ia.get("v", 0) >= V.get("ia", 0) \
                    and (ia.get("detalle") or {}).get("v", 0) < V["detalle"]:
                falta("detalle", k)
            if "segunda" in V and ia.get("segunda") and ia["segunda"].get("v") != V["segunda"]:
                falta("segunda", k)
            if "mirada" in V and foto and d.get("mirada") and d["mirada"].get("v", 0) < V["mirada"]:
                falta("mirada", k)
            if "florence" in V and foto and (d.get("florence") or {}).get("v") != V["florence"] and not (
                    str(d.get("camara") or "").upper() == "CAPTURA DE VIDEO" and ia.get("escena") and _mejora(2594)):
                falta("florence", k)
            if "ia_tomas" in V and (foto or dur > 0.5) and (d.get("ia_tomas") or {}).get("v") != V["ia_tomas"]:
                falta("ia_tomas", k)
            if "oido" in V and not foto and (d.get("oido") or {}).get("v") and d["oido"]["v"] < V["oido"]:
                falta("oido", k)
    except Exception:
        pass
    return out

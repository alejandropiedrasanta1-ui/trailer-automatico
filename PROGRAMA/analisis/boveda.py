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
"""
import gzip
import hashlib
import json
import os
import re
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
          ("huellas_dino3.json", "h"), ("escenas.json", "clips"), ("orientacion.json", "datos"),
          ("vertical.json", "datos"))
# (21-dic, mejora 2391; la persona: «deja en la carpeta de videos los metadatos necesarios para que ya no vuelvas a
# analizarlos y solo armes y renderices») lo que la IA contesta MIENTRAS se arma: dónde está lo importante de cada aérea y
# la cara de quien habla (encuadre.json, claves «tipo|nombre|tamaño|segundo»)
CACHES_ARMADO = (("encuadre.json", "datos"),)
ESTRUCTURAS = "plantillas"                             # <bóveda>/plantillas/<PLANTILLA>.json: su plan, plano a plano
ESTRUCTURA_V = 1
LEEME = ("Tráiler automático guarda aquí el análisis de este evento (lo que vio la IA en cada foto y video).\r\n"
         "Mientras esta carpeta exista, el evento no se vuelve a analizar aunque se borre lo demás.\r\n"
         "«copias» lleva una copia por día. No hace falta abrir nada: el programa lo usa solo.\r\n")


def activa():
    try:
        import mejoras
        return mejoras.activa(2379)
    except Exception:
        return True


def _limpio(nombre):
    return re.sub(r'[\\/:*?"<>|]+', " ", str(nombre or "")).strip().rstrip(". ")[:80]


def nombre_evento(raices=()):
    """El nombre de la carpeta del evento en la bóveda: el evento del programa; sin él, la carpeta que contiene el
    material (para que dos eventos sin nombre no caigan en la misma)."""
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
        return CACHES + (CACHES_ARMADO if mejoras.activa(2391) else ())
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


def _con_ia(entradas):
    return sum(1 for v in entradas.values() if isinstance(v, dict) and (v.get("ia") or {}).get("v"))


# ----------------------------------------------------------------------------------------------------- guardar
def guardar(cache, raices, en_material=True, log=None):
    """Deja en la bóveda el análisis de los archivos de `raices` (las carpetas del evento). No lanza nunca.
    Devuelve {"evento", "central": escrito o no, "material": cachés escritos junto al material, "s": segundos}."""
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
        evento = res["evento"] = nombre_evento(raices)
        dia = time.strftime("%Y-%m-%d")
        try:
            res["central"] = _guardar_central(evento, suyas, raices, dia)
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
                except Exception:
                    pass                             # disco de solo lectura o lleno: lo central ya quedó
    except Exception as ex:
        if log:
            log("Aviso: la bóveda de metadatos no se pudo poner al día (%s)." % ex)
    res["s"] = time.time() - t0
    if log and res["s"] >= 3:
        log("Bóveda de metadatos al día en %.0f s." % res["s"])
    return res


def _guardar_central(evento, suyas, raices, dia):
    carpeta = carpeta_evento(evento)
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
    if not os.path.exists(leeme):
        try:
            with open(leeme, "w", encoding="utf-8-sig") as f:
                f.write(LEEME)
        except OSError:
            pass
    return True


def _guardar_en_material(raiz, suyas, fuentes, dia):
    """La parte de cada caché de CACHES que es de los archivos de `raiz`, y la copia fechada de su ficha.
    `fuentes`: memoria de los cachés ya leídos en esta pasada. Devuelve cuántos cachés escribió."""
    d = os.path.join(raiz, EN_MATERIAL)
    ruta_i = os.path.join(d, "indice.json")
    try:
        indice = _leer_json(ruta_i)
    except Exception:
        indice = {}
    idx = _indice(suyas)
    firma_ev = _firma("\n".join(sorted(suyas)))
    escritos, cambio = 0, False
    for archivo, llave in _caches():
        origen = os.path.join(rutas.ANALISIS, archivo)
        try:
            st = os.stat(origen)
        except OSError:
            continue
        destino = os.path.join(d, archivo + ".gz")
        marca = [st.st_size, st.st_mtime_ns, firma_ev]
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
        sub = {k: v for k, v in dic.items() if _es_de(k, idx)}
        n_antes = int((indice.get(archivo) or {}).get("n") or 0)
        if len(sub) < n_antes and os.path.exists(destino):
            # DATOS perdió algo que la bóveda aún tiene: lo guardado no se achica, se le suma lo nuevo
            try:
                viejo = _leer_gz(destino).get("d") or {}
                idx_sub = _indice(sub)
                for k, v in viejo.items():
                    if _es_de(k, idx) and not _es_de(k, idx_sub):
                        sub[k] = v
            except Exception:
                pass
        if sub:
            resto = {k: v for k, v in datos.items() if k != llave and not isinstance(v, (dict, list))} if llave else {}
            _guardar_gz(destino, {"v": VERSION, "de": archivo, "llave": llave, "resto": resto, "d": sub})
            escritos += 1
        indice[archivo] = {"fuente": marca, "n": len(sub)}
        cambio = True
    if cambio:
        _guardar_json(ruta_i, indice)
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
    try:
        n_a = _recuperar_analisis(cache, claves)
    except Exception:
        pass
    try:
        n_c = _recuperar_caches(claves, raices)
    except Exception:
        pass
    if log and (n_a or n_c):
        log("Bóveda de metadatos: recuperé el análisis de %d archivo%s y %d dato%s de sus cachés (huellas, cortes, "
            "giros): no se vuelven a sacar." % (n_a, "" if n_a == 1 else "s", n_c, "" if n_c == 1 else "s"))
    return n_a, n_c


def _recuperar_analisis(cache, claves):
    faltan = {k for k in claves if not isinstance(cache.get(k), dict) or cache[k].get("error")}
    base = os.path.join(rutas.DATOS, CARPETA)
    if not faltan or not os.path.isdir(base):
        return 0
    eventos = []
    for ev in os.listdir(base):
        p = os.path.join(base, ev, "analisis.json.gz")
        try:
            eventos.append((os.path.getmtime(p), os.path.join(base, ev)))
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


def _recuperar_caches(claves, raices):
    idx_ev = _indice(claves)
    if not idx_ev:
        return 0
    total = 0
    leidos = {}
    for raiz in raices:
        d = os.path.join(raiz, EN_MATERIAL)
        if not os.path.isdir(d):
            continue
        try:
            indice = _leer_json(os.path.join(d, "indice.json"))
        except Exception:
            indice = {}
        for archivo, llave in _caches():
            guardado = os.path.join(d, archivo + ".gz")
            if not os.path.exists(guardado):
                continue
            origen = os.path.join(rutas.ANALISIS, archivo)
            try:
                st = os.stat(origen)
                if ((indice.get(archivo) or {}).get("fuente") or [])[:2] == [st.st_size, st.st_mtime_ns]:
                    continue                         # DATOS sigue como cuando se guardó: no le falta nada de aquí
            except OSError:
                pass                                 # DATOS no lo tiene: se rehace con lo de la bóveda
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
                    continue                         # otra versión del caché: lo guardado ya no le sirve
                dic = datos.setdefault(llave, {})
            else:
                dic = datos
            if not isinstance(dic, dict):
                continue
            idx_datos = _indice(dic)
            puestos = {}                             # clave nueva -> bytes de diferencia de la que se puso
            for k, v in sub.items():
                if _es_de(k, idx_datos):
                    continue                         # DATOS ya tiene ese archivo
                actual = _es_de(k, idx_ev, True)     # con el nombre y el tamaño que el archivo tiene HOY
                if not actual:
                    continue
                nueva = "|".join(_prefijo(k) + [actual[0]] + _partes(k)[2])
                # (MEDIDO: escenas.json guarda el mismo video con 2 tamaños, el de antes y el de después de escribirle
                # los metadatos) de las repetidas queda la del tamaño más cercano al de hoy
                if nueva not in puestos or actual[1] < puestos[nueva]:
                    dic[nueva] = v
                    puestos[nueva] = actual[1]
            n = len(puestos)
            if n:
                _escribir_cache(origen, datos)
                total += n
    return total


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
        guardado = _leer_gz(os.path.join(carpeta_evento(nombre_evento(raices)), "analisis.json.gz")).get("cache") or {}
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
        destinos = [os.path.join(carpeta_evento(nombre_evento(raices)), ESTRUCTURAS, archivo)]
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


def estructuras(raices):
    """{plantilla: su estructura guardada} de este evento: lo de junto al material y, si falta, lo de DATOS."""
    out = {}
    try:
        raices = [os.path.abspath(r) for r in raices or () if r and os.path.isdir(r)]
        carpetas = [os.path.join(r, EN_MATERIAL, ESTRUCTURAS) for r in raices]
        carpetas.append(os.path.join(carpeta_evento(nombre_evento(raices)), ESTRUCTURAS))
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


def que_hay():
    """Para la ventana y las pruebas: [{"evento", "archivos", "con_ia", "guardado", "copias", "bytes"}]."""
    base = os.path.join(rutas.DATOS, CARPETA)
    out = []
    try:
        eventos = sorted(os.listdir(base))
    except OSError:
        return out
    for ev in eventos:
        carpeta = os.path.join(base, ev)
        try:
            estado = _leer_json(os.path.join(carpeta, "estado.json"))
        except Exception:
            continue
        try:
            copias = [f for f in os.listdir(os.path.join(carpeta, "copias")) if f.endswith(".json.gz")]
        except OSError:
            copias = []
        b = 0
        for raiz, _d, fs in os.walk(carpeta):
            for f in fs:
                try:
                    b += os.path.getsize(os.path.join(raiz, f))
                except OSError:
                    pass
        out.append({"evento": ev, "archivos": estado.get("archivos"), "con_ia": estado.get("con_ia"),
                    "guardado": estado.get("guardado"), "copias": len(copias), "bytes": b})
    return out

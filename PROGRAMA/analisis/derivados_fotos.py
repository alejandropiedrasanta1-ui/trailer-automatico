"""derivados_fotos.py - (21-dic, mejoras 2453 a 2462: «Fotos» de las 100 de análisis y metadatos) Datos de las FOTOS
sacados de lo que cada item YA trae (`hora`, `dhash`, `nitidez`, `mirada`, `caras`, `color`, `focal35`, `florence`…):
aplicar() no abre ninguna foto, no usa la tarjeta y no toca `descartar`, `prota` ni el momento. Todo queda en it["der"].

    aplicar(items, log=None)  -> {"dato": cuántos items lo llevan}                 (486 fotos: centésimas de segundo)
    lineas(it)                -> [("FOTO", texto), ...] para los metadatos legibles
    medir(items, log=None, tope_s=120) -> cuántas fotos midió. Lo que SÍ hay que mirar en la foto (la luz de cada cara,
                                 los ojos de TODAS las caras, el color dominante, el programa de retoque del EXIF): una
                                 vez por foto, en el procesador, guardado en ANALISIS/derivados_fotos.json por
                                 «nombre|tamaño». No está enganchada: aplicar() usa ese caché si existe.

Qué deja en it["der"] (cada dato detrás de su interruptor):
    rafaga, rafaga_n, mejor_de_rafaga  2453  el número de su ráfaga (fotos a 2 s o menos y casi iguales), cuántas son y
                                             si es la que queda (como build_trailers._mejor_foto: ojos, foco, nitidez)
    luz_cara, luz_cara_v   2454  "bien" | "oscura" | "reventada" y la luz media (0-1) de la cara que decide
    ojos, ojos_n           2455  "cerrados" (la cara principal) | "cerrados de alguien" (otra cara; con medir())
    rec916, rec169 (+ _ok) 2456  [x, y, ancho, alto] en partes de la foto: el recorte 9:16 y 16:9 que guarda las caras
    vertical               2457  "entera" (foto vertical) | "recorte" (horizontal que cabe en 9:16 sin cortar a nadie)
    editada, editada_por   2458  1 si pasó por edición: por la carpeta, por el programa del EXIF o por venir recortada
    tono, tono_v, color_dom 2459 "cálido" | "neutro" | "frío" (los grises de la foto) y el color que domina (medir())
    objeto                 2460  "anillos" | "zapatos" | "ramo" | "pastel" | "mesas"…: foto de DETALLE (sin gente)
    grupo, grupo_final     2461  cuántas caras en una foto de grupo completa (todos miran) y su puesto (1 = la mejor)
    optica, dist_m         2462  "gran angular" | "abierta" | "normal" | "cerrada" | "tele" y la distancia estimada
                                 (no se llama «lente»: esa clave es de derivados_calidad, el lente del celular)
"""
import datetime
import json
import os
import re
import time

VERSION = 1
CLAVES = ("rafaga", "rafaga_n", "mejor_de_rafaga", "luz_cara", "luz_cara_v", "ojos", "ojos_n", "rec916", "rec916_ok",
          "rec169", "rec169_ok", "rec_por", "vertical", "editada", "editada_por", "tono", "tono_v", "color_dom",
          "objeto", "grupo", "grupo_final", "optica", "dist_m")

# ---- ráfagas. MEDIDO en la boda 19-dic (486 fotos, 172 pares seguidos a 2 s o menos; hojas de contacto miradas):
# con dHash a 21 bits o menos los 10 pares mirados eran la misma escena vuelta a tirar; de 22 a 28, la mitad (los que
# además comparten a las personas); desde 29, fotos distintas hechas seguidas.
RAFAGA_S = 2.0              # segundos entre una foto y la siguiente de su ráfaga
RAFAGA_DHASH = 21           # bits distintos de la huella dHash (de 64) hasta los que son «casi iguales»
RAFAGA_DHASH_GENTE = 28     # hasta aquí también, si salen las mismas personas
RAFAGA_GENTE = 0.5          # parte de las personas en común (las de las dos fotos)
RAFAGA_ATRAS = 4            # se compara con las últimas tantas de la ráfaga
# ---- la luz de la cara (= analizar_material.LUZ_CARA_MIN y CARA_REVENTADA)
LUZ_CARA_MIN = 0.35
CARA_REVENTADA = 0.10
# ---- el recorte
PRINCIPAL = 0.5             # caras que mandan en el recorte: las de al menos esta parte del alto de la más grande
AIRE_ARRIBA, AIRE_ABAJO, AIRE_LADO = 0.6, 1.2, 0.5      # cuánto se agranda la caja de la cara (en altos de cara)
VERTICAL_ALTO_MIN = 1920    # una horizontal recortada a 9:16 debe seguir llenando un video vertical
# VISTO en la hoja de la boda 19-dic: con solo dos caras del fondo (3 % del alto) el recorte se iba a las bancas y
# dejaba fuera a los novios arrodillados (FOTO 088); y una cara del 6 % en el borde mandaba sobre la banda (FOTO 381)
CARA_RECORTE_MIN = 0.04     # = analizar_material.CARA_VISTA: caras más chicas no guían el recorte
CARA_SUJETO = 0.08          # y para decir «sirve en vertical recortada» la cara debe ser el sujeto (así de alta)
# ---- edición
CARPETA_EDITADA = re.compile(r"final|edit|retoc|revel|export|selec|entrega|lightroom|\blr\b|album|álbum", re.I)
EDITORES_FOTO = ("lightroom", "photoshop", "capture one", "luminar", "dxo", "affinity", "darktable", "rawtherapee",
                 "on1", "snapseed", "vsco", "retouch4me", "evoto", "imagenomic", "aftershoot")   # = build_trailers
CELULAR = re.compile(r"iphone|ipad|samsung|galaxy|\bsm-|xiaomi|redmi|\bpoco\b|pixel|huawei|honor|motorola|\bmoto\b"
                     r"|oppo|vivo|realme|oneplus|tecno|infinix", re.I)
# ---- el tono (R - B de los píxeles grises, sobre su media)
CALIDO = 0.05
FRIO = -0.03
GRISES_MIN = 0.02           # con menos parte de grises que esto, el tono no se sabe
# ---- detalle y grupo
OBJETOS = ("anillos", "zapatos", "ramo", "pastel", "corona", "arco", "velas", "letrero", "mesas", "flores",
           "decoración", "vestido", "auto")
DE_FONDO = ("mesas", "flores", "decoración")      # solo si no hay otro objeto: «una mesa con pasteles» es el pastel
GENTE_DETALLE = 0.5         # CLIP «gente» bajo el que la foto no es de personas
GRUPO_MIN = 6               # caras desde las que es «foto de grupo»
GRUPO_PUESTOS = 3
# ---- lente
CARA_M = 0.20               # alto real de lo que mide el detector en una cara (frente a mentón), en metros

_cache = {"mt": None, "datos": {}}
ULTIMO = {}                 # de la última vez que corrió aplicar(): fotos, rafagas, en_rafaga, distintas


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


# ------------------------------------------------------------------------------------------------------- el caché
def _archivo():
    import rutas
    return os.path.join(rutas.ANALISIS, "derivados_fotos.json")


def _clave(it):
    try:
        return "%s|%d" % (os.path.basename(it["ruta"]), os.path.getsize(it["ruta"]))
    except (OSError, KeyError, TypeError):
        return None


def _leer_cache():
    """{«nombre|tamaño»: lo medido} de medir(); {} si aún no se midió nada. Se relee solo si el archivo cambió."""
    try:
        ruta = _archivo()
        mt = os.path.getmtime(ruta)
    except Exception:
        return {}
    # (22-dic, VISTO en el armado real del XV 13-dic: «los datos de las fotos no se pudieron sacar: 'mt'») tras
    # renombrar, rutas.olvidar_guardado VACÍA todo «_cache» del programa: sin sus dos claves aquí fallaba con KeyError
    # y las 322 fotos del evento se quedaban sin sus datos (ráfagas, luz, recorte) en ese armado
    if "datos" not in _cache or _cache.get("mt") != mt:
        try:
            with open(ruta, encoding="utf-8") as f:
                j = json.load(f)
            _cache["datos"] = j.get("fotos", {}) if isinstance(j, dict) and j.get("v") == VERSION else {}
        except Exception:
            _cache["datos"] = {}
        _cache["mt"] = mt
    return _cache.get("datos") or {}


def _guardar_cache(datos):
    ruta = _archivo()
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"v": VERSION, "fotos": datos}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, ruta)
    _cache["mt"], _cache["datos"] = None, datos


# ---------------------------------------------------------------------------------------------------- ráfagas (2453)
def _hora(it):
    try:
        t = datetime.datetime.fromisoformat(str(it.get("hora")))
        sub = str(it.get("subseg") or "")
        return t.timestamp() + (float("0." + sub) if sub.isdigit() else 0.0)
    except Exception:
        return None


def _bits(a, b):
    try:
        return bin(int(a, 16) ^ int(b, 16)).count("1")
    except (TypeError, ValueError):
        return 64


def _casi_iguales(a, b):
    d = _bits(a.get("dhash"), b.get("dhash"))
    if d <= RAFAGA_DHASH:
        return True
    if d > RAFAGA_DHASH_GENTE:
        return False
    ca, cb = set(a.get("caras") or []), set(b.get("caras") or [])
    return bool(ca and cb) and len(ca & cb) >= RAFAGA_GENTE * len(ca | cb)


def rafagas(fotos):
    """[[foto, ...], ...]: los grupos de DOS o más fotos tomadas seguidas (cada una a RAFAGA_S o menos de la anterior
    del grupo) y casi iguales (dHash; algo menos iguales si además salen las mismas personas). No usa CLIP: la regla del
    armado (build_trailers._sin_repetidas: dHash 10, 90 s y CLIP 0,92) sigue siendo la que decide qué entra a la intro;
    esto es el DATO que viaja con la foto."""
    con_hora = [(h, f) for h, f in ((_hora(f), f) for f in fotos) if h is not None and f.get("dhash")]
    con_hora.sort(key=lambda x: (x[0], str(x[1].get("nombre") or "")))
    grupos, actual, h_ultima = [], [], None
    for h, f in con_hora:
        if actual and h - h_ultima <= RAFAGA_S and any(_casi_iguales(f, g) for g in actual[-RAFAGA_ATRAS:]):
            actual.append(f)
        else:
            if len(actual) > 1:
                grupos.append(actual)
            actual = [f]
        h_ultima = h
    if len(actual) > 1:
        grupos.append(actual)
    return grupos


def _am():
    try:
        import analizar_material
        return analizar_material
    except Exception:
        return None


def _ojos_cerrados(f):
    """Los ojos cerrados que CUENTAN (analizar_material.ojos_cerrados: la cara que decide es grande)."""
    am = _am()
    try:
        if am is not None:
            return bool(am.ojos_cerrados(f))
    except Exception:
        pass
    return (f.get("mirada") or {}).get("ojos") == "cerrados"


def _cara_manda(f):
    am = _am()
    try:
        if am is not None:
            return bool(am.cara_manda(f, f.get("mirada") or {}))
    except Exception:
        pass
    return True


def _mejor(f):
    """Para quedarse con UNA de la ráfaga, lo mismo que build_trailers._mejor_foto (no se importa el armado): primero
    la que sigue en el evento, luego sin ojos cerrados ni la cara fuera de foco, y entre esas la más nítida con un
    poco más para la que sonríe y mira."""
    m = f.get("mirada") or {}
    mal = _ojos_cerrados(f) or bool(m.get("borrosa") and _cara_manda(f))
    gesto = 0.0 if _ojos_cerrados(f) else 1.0 + 0.15 * bool(m.get("sonrie") or m.get("rie")) + 0.05 * bool(m.get("mira"))
    return (0 if f.get("descartar") else 1, 0 if mal else 1, float(f.get("nitidez") or 0.0) * max(gesto, 0.5))


# ------------------------------------------------------------------------------------------- recorte (2456) y vertical
def _forma(it):
    try:
        w, h = float(it.get("ancho_visto") or 0), float(it.get("alto_visto") or 0)
        if w > 0 and h > 0:
            return w, h
    except (TypeError, ValueError):
        pass
    return (3.0, 2.0) if it.get("horizontal", True) else (2.0, 3.0)


def _cajas(it, medido):
    """(cajas [x, y, ancho, alto] de las caras que mandan, de dónde salen, cuántas caras hay en total)."""
    m = it.get("mirada") or {}
    try:
        total = max(len(it.get("caras") or []), int(m.get("caras") or 0))
    except (TypeError, ValueError):
        total = len(it.get("caras") or [])
    cs = [c[:4] for c in (medido or {}).get("caras") or [] if isinstance(c, (list, tuple)) and len(c) >= 4]
    if cs:
        grande = max(c[3] for c in cs)
        return [c for c in cs if c[3] >= PRINCIPAL * grande], "todas", max(total, len(cs))
    caja = m.get("caja")
    if isinstance(caja, (list, tuple)) and len(caja) == 4:
        return [list(caja)], "una cara", total
    return [], None, total


def _recorte(cajas, forma, aspecto):
    """([x, y, ancho, alto] en partes de la foto, cabe): la ventana más grande de ese aspecto (ancho / alto) centrada en
    lo importante (las caras con su aire: pelo arriba, hombros abajo). «cabe» = todas esas caras quedan dentro."""
    w, h = forma
    foto = w / h
    wf, hf = (aspecto / foto, 1.0) if aspecto < foto else (1.0, foto / aspecto)
    x0 = min(max(0.0, c[0] - AIRE_LADO * c[3] * h / w) for c in cajas)
    x1 = max(min(1.0, c[0] + c[2] + AIRE_LADO * c[3] * h / w) for c in cajas)
    y0 = min(max(0.0, c[1] - AIRE_ARRIBA * c[3]) for c in cajas)
    y1 = max(min(1.0, c[1] + c[3] + AIRE_ABAJO * c[3]) for c in cajas)
    x = min(max(0.0, (x0 + x1) / 2.0 - wf / 2.0), 1.0 - wf)
    y = min(max(0.0, (y0 + y1) / 2.0 - hf / 2.0), 1.0 - hf)
    # caben si las CARAS (sin el aire) quedan dentro de la ventana
    cabe = all(c[0] >= x - 1e-6 and c[0] + c[2] <= x + wf + 1e-6 and c[1] >= y - 1e-6 and c[1] + c[3] <= y + hf + 1e-6
               for c in cajas)
    return [round(x, 3), round(y, 3), round(wf, 3), round(hf, 3)], cabe


def ventana_169(it, aspecto=16.0 / 9.0):
    """(24-dic, mejora 2890) Cuánto se corre la foto dentro del 16:9 que llena, en partes de su alto (negativo: se ve más
    arriba), para no cortar la cabeza de quien manda en ella; None si al centro ya se ve entera, si es más ancha que el
    cuadro o si no se le ven caras. Se corre lo justo: una foto de cuerpo entero no pierde los pies por nada."""
    w, h = _forma(it)
    hf = (w / h) / aspecto
    if hf >= 0.995:
        return None
    cajas, _por, _total = _cajas(it, _leer_cache().get(_clave(it)))
    if not cajas or max(c[3] for c in cajas) < CARA_RECORTE_MIN:
        return None
    centro = y = (1.0 - hf) / 2.0
    arriba = min(max(0.0, c[1] - AIRE_ARRIBA * c[3]) for c in cajas)
    abajo = max(min(1.0, c[1] + 1.2 * c[3]) for c in cajas)
    if arriba < y:
        y = arriba
    elif abajo > y + hf:
        y = min(arriba, abajo - hf, 1.0 - hf)
    return round(y - centro, 4) if abs(y - centro) >= 0.004 else None


# ------------------------------------------------------------------------------------------------------ datos sueltos
def _luz(valor):
    try:
        media, blanca = float(valor[0]), float(valor[1])
    except (TypeError, ValueError, IndexError):
        return None, None
    return ("reventada" if blanca >= CARA_REVENTADA else "oscura" if media < LUZ_CARA_MIN else "bien"), round(media, 3)


def _tono(it):
    try:
        c = it["color"][0]
        r, g, b, grises = float(c[3]), float(c[4]), float(c[5]), float(c[6])
    except (KeyError, IndexError, TypeError, ValueError):
        return None, None
    media = (r + g + b) / 3.0
    if grises < GRISES_MIN or media <= 0:
        return None, None
    v = (r - b) / media
    return ("cálido" if v >= CALIDO else "frío" if v <= FRIO else "neutro"), round(v, 3)


def _etiquetas(it):
    flo = it.get("florence") or {}
    out = []
    try:
        import florence
        out = list(florence.etiquetas(flo.get("en")))
    except Exception:
        pass
    for e in (it.get("ia") or {}).get("etiquetas") or []:
        e = {"mesa": "mesas"}.get(str(e), str(e))
        if e not in out:
            out.append(e)
    return out


def _objeto(it):
    """La foto es de DETALLE (un objeto, sin gente): ni una cara, CLIP no ve gente y la IA nombra un objeto. De
    varios, el que Florence-2 nombra PRIMERO en su primera oración (es de lo que trata la foto: «a table topped with
    cakes… flower bouquets» es el pastel, no el ramo), con el vocabulario de florence.py."""
    m = it.get("mirada") or {}
    if it.get("caras") or m.get("caras"):
        return None
    g = (it.get("ia_tomas") or {}).get("gente") or []
    try:
        if g and float(g[0]) >= GENTE_DETALLE:
            return None
    except (TypeError, ValueError):
        pass
    ets = _etiquetas(it)
    if "grupo" in ets or "pareja" in ets:
        return None
    try:
        import florence
        frase = florence.primera_oracion((it.get("florence") or {}).get("en")).lower()
        primero = None                                   # (es de fondo, dónde empieza, etiqueta): gana el menor
        for patron, et in florence.VOCABULARIO:
            if et in OBJETOS:
                hallado = re.search(r"\b(?:%s)" % patron, frase)
                if hallado:
                    primero = min(primero or (9, 0, ""), (et in DE_FONDO, hallado.start(), et))
        if primero:
            return primero[2]
    except Exception:
        pass
    for o in OBJETOS:
        if o in ets:
            return o
    return None


def _lente(it):
    try:
        f = float(it.get("focal35") or 0)
    except (TypeError, ValueError):
        return None, None
    if f <= 0:
        return None, None
    clase = "gran angular" if f < 24 else "abierta" if f <= 35 else "normal" if f <= 60 else \
        "cerrada" if f <= 105 else "tele"
    # la distancia a la cara: focal equivalente x alto real / alto de la cara en el «negativo» de 36 x 24 mm
    dist = None
    try:
        caja = (it.get("mirada") or {}).get("caja")
        alto = float(caja[3]) if caja else float(it.get("cara_alto") or 0)
        if alto > 0.02:
            mm = 24.0 if it.get("horizontal", True) else 36.0
            dist = round(f * CARA_M / (alto * mm), 1)
    except (TypeError, ValueError, IndexError):
        dist = None
    return clase, dist


def _editada(it, medido, recortadas):
    carpeta = str(it.get("carpeta_original") or "")
    hoja = re.split(r"\s*/\s*|[\\/]", carpeta)[-1] if carpeta else ""
    soft = str((medido or {}).get("soft") or it.get("software") or "")
    if soft and any(e in soft.lower() for e in EDITORES_FOTO):
        return "programa: %s" % soft[:40]
    if hoja and CARPETA_EDITADA.search(hoja):
        return "carpeta «%s»" % hoja[:40]
    if id(it) in recortadas:
        return "recortada (%s x %s, su cámara da más)" % (it.get("ancho_visto"), it.get("alto_visto"))
    return None


def _recortadas(fotos):
    """Las fotos más chicas que lo que su cámara da: una cámara entrega siempre el mismo tamaño; si de la misma (y con
    el mismo lente) hay fotos menores, se recortaron al editar. Los celulares no cuentan: cada lente y cada modo
    (12, 24, 48 MP, retrato, zoom) da su tamaño (VISTO boda 19-dic: el gran angular del iPhone, 3024 x 4032)."""
    def de(f):
        cam = str(f.get("camara") or "")
        if not cam or CELULAR.search(cam):
            return None, 0
        try:
            return (cam, str(f.get("lente") or "")), int(f.get("ancho_visto") or 0) * int(f.get("alto_visto") or 0)
        except (TypeError, ValueError):
            return None, 0
    mayor = {}
    for f in fotos:
        k, px = de(f)
        if k and px:
            mayor[k] = max(mayor.get(k, 0), px)
    out = set()
    for f in fotos:
        k, px = de(f)
        if k and px and px < 0.97 * mayor.get(k, 0):
            out.add(id(f))
    return out


# ------------------------------------------------------------------------------------------------------------ aplicar
def aplicar(items, log=None):
    """Añade a cada FOTO sus datos en it["der"] (ver arriba). No lanza nunca. Devuelve {"dato": cuántas lo llevan}."""
    cuenta = {}
    try:
        fotos = [it for it in (items or []) if isinstance(it, dict) and it.get("tipo") == "foto"]
        ULTIMO.clear()
        if not fotos:
            return cuenta
        con = {n: _mejora(n) for n in range(2453, 2463)}
        medidos = _leer_cache() if any(con[n] for n in (2454, 2455, 2456, 2458, 2459)) else {}
        recortadas = _recortadas(fotos) if con[2458] else set()

        def pon(der, k, v):
            der[k] = v
            cuenta[k] = cuenta.get(k, 0) + 1
        nuevos = []                                      # a quién se le puso «der» aquí: vacío no se queda
        for it in fotos:
            der = it.get("der")
            if not isinstance(der, dict):
                der = it["der"] = {}
                nuevos.append(it)
            for k in CLAVES:
                der.pop(k, None)
            try:
                _una(it, der, con, medidos.get(_clave(it)) if medidos else None, recortadas, pon)
            except Exception:
                continue
        if con[2453]:
            try:
                grupos = rafagas(fotos)
                for n, g in enumerate(grupos, 1):
                    mejor = max(g, key=_mejor)
                    for f in g:
                        pon(f["der"], "rafaga", n)
                        f["der"]["rafaga_n"] = len(g)
                        f["der"]["mejor_de_rafaga"] = f is mejor
                        if f is mejor:
                            cuenta["mejor_de_rafaga"] = cuenta.get("mejor_de_rafaga", 0) + 1
                en_rafaga = sum(len(g) for g in grupos)
                ULTIMO.update(fotos=len(fotos), rafagas=len(grupos), en_rafaga=en_rafaga,
                              distintas=len(fotos) - en_rafaga + len(grupos))
                if log and grupos:
                    log("  fotos: %d ráfagas con %d fotos; quedan %d distintas de %d." % (
                        len(grupos), en_rafaga, ULTIMO["distintas"], len(fotos)))
            except Exception:
                pass
        if con[2461]:
            try:
                cand = sorted((f for f in fotos if f["der"].get("grupo") and not f.get("descartar")
                               and f["der"].get("mejor_de_rafaga", True)),
                              key=lambda f: (-f["der"]["grupo"], -float(f.get("nitidez") or 0.0)))
                for n, f in enumerate(cand[:GRUPO_PUESTOS], 1):
                    pon(f["der"], "grupo_final", n)
            except Exception:
                pass
        for it in nuevos:
            if not it.get("der"):
                it.pop("der", None)
    except Exception as ex:
        if log:
            try:
                log("  (los datos de las fotos no se pudieron sacar: %s)" % ex)
            except Exception:
                pass
    return cuenta


def _una(it, der, con, medido, recortadas, pon):
    m = it.get("mirada") or {}
    if con[2454]:
        nivel, media = _luz(it.get("luz_cara") or (medido or {}).get("luz"))
        if nivel:
            pon(der, "luz_cara", nivel)
            der["luz_cara_v"] = media
    if con[2455]:
        otras = sum(1 for c in (medido or {}).get("caras") or []
                    if isinstance(c, (list, tuple)) and len(c) >= 7 and c[6] == "cerrados")
        if m.get("ojos") == "cerrados":
            pon(der, "ojos", "cerrados")
            der["ojos_n"] = max(1, otras)
        elif otras:
            pon(der, "ojos", "cerrados de alguien")
            der["ojos_n"] = otras
    cajas, por, total = _cajas(it, medido)
    forma = _forma(it)
    cabe916 = None
    grande = max((c[3] for c in cajas), default=0.0)
    if grande < CARA_RECORTE_MIN:                        # caras del fondo: no dicen dónde está lo importante
        cajas = []
    if cajas and (con[2456] or con[2457]):
        r916, cabe916 = _recorte(cajas, forma, 9.0 / 16.0)
        r169, cabe169 = _recorte(cajas, forma, 16.0 / 9.0)
        # con una sola caja guardada y más caras en la foto, no se sabe si las demás caben
        seguro = por == "todas" or total <= 1
        if con[2456]:
            pon(der, "rec916", r916)
            der["rec916_ok"] = bool(cabe916) if seguro else None
            pon(der, "rec169", r169)
            der["rec169_ok"] = bool(cabe169) if seguro else None
            der["rec_por"] = por
        cabe916 = cabe916 if seguro else None
    if con[2457]:
        if not it.get("horizontal", True):
            pon(der, "vertical", "entera")
        elif cabe916 and grande >= CARA_SUJETO and forma[1] >= VERTICAL_ALTO_MIN:
            pon(der, "vertical", "recorte")
    if con[2458]:
        por_e = _editada(it, medido, recortadas)
        if por_e:
            pon(der, "editada", 1)
            der["editada_por"] = por_e
    if con[2459]:
        tono, v = _tono(it)
        if tono:
            pon(der, "tono", tono)
            der["tono_v"] = v
        dom = (medido or {}).get("dom")
        if dom:
            pon(der, "color_dom", dom[0] if isinstance(dom, (list, tuple)) else dom)
    if con[2460]:
        o = _objeto(it)
        if o:
            pon(der, "objeto", o)
    if con[2461]:
        try:
            n = max(len(it.get("caras") or []), int(m.get("caras") or 0))
        except (TypeError, ValueError):
            n = 0
        if n >= GRUPO_MIN and m.get("mira") and m.get("ojos") == "abiertos" and not m.get("borrosa") \
                and not der.get("ojos"):
            pon(der, "grupo", n)
    if con[2462]:
        clase, dist = _lente(it)
        if clase:
            pon(der, "optica", clase)
            if dist:
                der["dist_m"] = dist


# -------------------------------------------------------------------------------------------------------------- medir
COLORES = ("rojo", "naranja", "amarillo", "verde lima", "verde", "verde agua", "cian", "azul claro", "azul", "morado",
           "magenta", "rosa")
DOM_PARTE = 0.30            # el color domina si lleva esta parte del peso de los píxeles con color
DOM_CON_COLOR = 0.15        # y al menos esta parte de la foto tiene color (si no, «neutro»)
LADO_CARAS = 2000           # = gestos.LADO_FOTO: las caras chicas siguen teniendo detalle
LADO_SIN_CARAS = 640
GUARDAR_CADA = 40
YUNET = "face_detection_yunet_2023mar.onnx"


def _dominante(a):
    """(nombre del color que domina o «neutro», parte del peso) de una imagen RGB 0-255 (array)."""
    import numpy as np
    px = a[::max(1, a.shape[0] // 64), ::max(1, a.shape[1] // 64)].reshape(-1, 3).astype(np.float32) / 255.0
    mx, mn = px.max(axis=1), px.min(axis=1)
    sat = (mx - mn) / (mx + 1e-4)
    con = (sat >= 0.25) & (mx >= 0.2)
    if con.mean() < DOM_CON_COLOR:
        return ["neutro", round(float(1.0 - con.mean()), 2)]
    p = px[con]
    r, g, b = p[:, 0], p[:, 1], p[:, 2]
    d = p.max(axis=1) - p.min(axis=1) + 1e-6
    mxp = p.max(axis=1)
    h = np.where(mxp == r, ((g - b) / d) % 6.0, np.where(mxp == g, (b - r) / d + 2.0, (r - g) / d + 4.0)) * 60.0
    peso = sat[con] * mx[con]
    hist = np.bincount(((h + 15.0) % 360.0 // 30.0).astype(int), weights=peso, minlength=12)[:12]
    k = int(hist.argmax())
    parte = float(hist[k] / max(1e-6, hist.sum()))
    return [COLORES[k] if parte >= DOM_PARTE else "varios", round(parte, 2)]


def _luz_caja(gris, caja):
    """[luz media 0-1, parte blanca del todo] de una caja [x, y, ancho, alto] (como analizar_material.luz_cara)."""
    h, w = gris.shape[:2]
    rec = gris[int(caja[1] * h):int((caja[1] + caja[3]) * h) + 1, int(caja[0] * w):int((caja[0] + caja[2]) * w) + 1]
    if not rec.size:
        return None
    return [round(float(rec.mean()), 3), round(float((rec > 0.97).mean()), 3)]


class _YunetEnProcesador:
    """Mientras dura, caras.detectar usa una sesión de YuNet en el PROCESADOR (la del programa puede ir con DirectML:
    rendimiento.sesion_onnx). Al salir vuelve la que hubiera. medir() no toca la tarjeta."""

    def __enter__(self):
        import caras
        import onnxruntime as ort
        ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema
        op = ort.SessionOptions()
        op.log_severity_level = 3
        op.intra_op_num_threads = 2
        nueva = ort.InferenceSession(caras._ruta(YUNET), op, providers=["CPUExecutionProvider"])
        with caras._candado:
            self._antes = caras._ses.get(YUNET)
            caras._ses[YUNET] = nueva
        return self

    def __exit__(self, *_a):
        try:
            import caras
            with caras._candado:
                if self._antes is None:
                    caras._ses.pop(YUNET, None)
                else:
                    caras._ses[YUNET] = self._antes
        except Exception:
            pass
        return False


def _medir_una(it, gestos):
    import numpy as np
    from PIL import Image, ImageOps
    lado = LADO_CARAS if gestos is not None else LADO_SIN_CARAS
    out = {}
    with Image.open(it["ruta"]) as im0:
        try:
            out["soft"] = str(im0.getexif().get(0x0131) or "").strip("\x00 ")[:60]
        except Exception:
            out["soft"] = ""
        im0.draft("RGB", (lado, lado))
        im = ImageOps.exif_transpose(im0).convert("RGB")
    if max(im.size) > lado:
        im.thumbnail((lado, lado))
    a = np.asarray(im)
    out["dom"] = _dominante(a)
    gris = np.asarray(im.convert("L"), dtype=np.float32) / 255.0
    caja = (it.get("mirada") or {}).get("caja")
    out["luz"] = _luz_caja(gris, caja) if isinstance(caja, (list, tuple)) and len(caja) == 4 else None
    if gestos is not None:
        caras = []
        for c in gestos.gestos_img(a):
            luz = _luz_caja(gris, c["caja"]) or [None, None]
            caras.append([c["caja"][0], c["caja"][1], c["caja"][2], c["caja"][3], luz[0], luz[1], gestos.estado(c),
                          c.get("guinada")])
        out["caras"] = caras
    return out


def medir(items, log=None, tope_s=120.0, con_caras=True):
    """(21-dic, mejoras 2454, 2455, 2456, 2458 y 2459) Mira cada foto UNA vez y guarda en ANALISIS/derivados_fotos.json:
        soft   el programa del EXIF («Adobe Photoshop Lightroom…»): editada o cruda
        dom    [color que domina, parte]
        luz    [luz media, parte blanca] de la cara que decide (la caja de `mirada`): la luz de la cara en TODAS
        caras  [[x, y, ancho, alto, luz, blanca, ojos, giro], ...] de TODAS las caras (hasta 8), con MediaPipe y YuNet
               en el procesador: los ojos cerrados de cualquiera y el recorte que no corta a nadie
    Lo ya medido no se repite (clave «nombre|tamaño»); a los tope_s segundos guarda y sigue otro día. Va en el
    procesador (ni DirectML): no llamarla desde el hilo de la ventana. Devuelve cuántas fotos midió."""
    if not any(_mejora(n) for n in (2454, 2455, 2456, 2458, 2459)):
        return 0
    hechas = 0
    try:
        gestos = None
        if con_caras and (_mejora(2455) or _mejora(2456)):
            try:
                import gestos as _g
                if _g.disponible():
                    gestos = _g
            except Exception:
                gestos = None
        datos = dict(_leer_cache())
        pendientes = []
        for it in items or []:
            if not isinstance(it, dict) or it.get("tipo") != "foto":
                continue
            k = _clave(it)
            if k and (k not in datos or (gestos is not None and "caras" not in datos[k])):
                pendientes.append((k, it))
        if not pendientes:
            return 0
        if log:
            log("Midiendo %d fotos (luz de las caras, ojos de todos, color; solo la primera vez)…" % len(pendientes))
        t0 = time.time()

        def pasada():
            nonlocal hechas
            for k, it in pendientes:
                if tope_s and time.time() - t0 > tope_s:
                    break
                try:
                    datos[k] = _medir_una(it, gestos)
                    hechas += 1
                except Exception:
                    datos.setdefault(k, {"error": 1})        # una foto que no abre no se reintenta cada vez
                if hechas and hechas % GUARDAR_CADA == 0:
                    _guardar_cache(datos)
        if gestos is not None:
            with _YunetEnProcesador():
                pasada()
        else:
            pasada()
        _guardar_cache(datos)
        if log:
            log("  %d de %d fotos medidas en %.0f s%s." % (hechas, len(pendientes), time.time() - t0,
                                                         "" if hechas >= len(pendientes) else " (el resto, la próxima vez)"))
    except Exception as ex:
        if log:
            try:
                log("  (las fotos no se pudieron medir: %s)" % ex)
            except Exception:
                pass
    return hechas


# ------------------------------------------------------------------------------------------------------------ para leer
def _pct(r):
    return "x %d %%, y %d %%, ancho %d %%, alto %d %%" % tuple(round(100 * v) for v in r)


def lineas(it):
    """[("FOTO", texto)] de lo que este módulo dejó en it["der"] ([] si nada)."""
    try:
        if (it or {}).get("tipo") != "foto":
            return []
        d = it.get("der") or {}
        out = []
        if d.get("rafaga"):
            out.append("Ráfaga %d de %d fotos: %s" % (d["rafaga"], d.get("rafaga_n") or 0,
                                                     "es la mejor" if d.get("mejor_de_rafaga") else "hay otra mejor"))
        if d.get("luz_cara"):
            out.append("Luz de la cara: %s (%d %%)" % (d["luz_cara"], round(100 * float(d.get("luz_cara_v") or 0))))
        if d.get("ojos"):
            out.append("Ojos cerrados" if d["ojos"] == "cerrados" else
                       "Alguien sale con los ojos cerrados (%d)" % (d.get("ojos_n") or 1))
        if d.get("vertical"):
            out.append("Sirve entera en vertical" if d["vertical"] == "entera" else
                       "Sirve en vertical recortada (las caras de frente caben)")
        if d.get("rec916"):
            duda = "" if d.get("rec916_ok") is not None else "; hay más caras sin medir"
            out.append("Recorte 9:16: %s (%s%s)" % (_pct(d["rec916"]), "caben todas las caras" if d.get("rec916_ok")
                                                    else "se guía por la cara principal" if d.get("rec916_ok") is None
                                                    else "no caben todas las caras", duda))
        if d.get("rec169"):
            out.append("Recorte 16:9: %s" % _pct(d["rec169"]))
        if d.get("editada"):
            out.append("Editada (%s)" % d.get("editada_por"))
        if d.get("tono") or d.get("color_dom"):
            out.append(" · ".join(x for x in ("Tono %s" % d["tono"] if d.get("tono") else "",
                                              "domina el %s" % d["color_dom"]
                                              if d.get("color_dom") not in (None, "neutro", "varios") else "") if x))
        if d.get("objeto"):
            out.append("Foto de detalle: %s" % d["objeto"])
        if d.get("grupo"):
            out.append("Foto de grupo: %d caras, todos miran%s" % (
                d["grupo"], " (candidata %d a tarjeta final)" % d["grupo_final"] if d.get("grupo_final") else ""))
        if d.get("optica"):
            out.append("Lente %s (%s mm)%s" % (d["optica"], ("%g" % float(it.get("focal35") or 0)),
                                               ", a unos %s m" % str(d["dist_m"]).replace(".", ",")
                                               if d.get("dist_m") else ""))
        return [("FOTO", t) for t in out if t]
    except Exception:
        return []

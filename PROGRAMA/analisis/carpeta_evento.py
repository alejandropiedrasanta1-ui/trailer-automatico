# -*- coding: utf-8 -*-
"""carpeta_evento.py - (25-dic, mejoras 3088 y 3089; la persona: «mejora… su carpeta de metadatos») UNA carpeta por evento en
DATOS/metadatos, que lo sigue aunque cambie de nombre, de fecha o de carpeta soltada, y que se entiende al abrirla.

Antes la carpeta se llamaba como el evento del programa en ese momento (o como la carpeta soltada, si aún no tenía nombre) y
no se volvía a mirar: VISTO en el equipo de la persona, 11 carpetas para 4 eventos (la boda 62, cuatro veces: al soltarla, con
la fecha de las cámaras, con la que ella puso y al soltar solo los videos).

UN EVENTO SON SUS TOMAS: cada una se reconoce por la hora que le puso la cámara y lo que dura (`huella`), que no cambian al
renombrarla, moverla o escribirle los metadatos. MEDIDO con esas 11 carpetas: el mismo evento comparte del 99 al 100 % de sus
tomas (de la carpeta más chica) y dos eventos distintos, el 1 % o menos.

    <EVENTO>/RESUMEN.txt            qué evento es, su día por momentos, lo mejor y lo que no sirve
    <EVENTO>/TOMAS.csv              cada foto y video en una fila (Excel): la hora, qué se ve, qué usar y qué recortar
    <EVENTO>/PARA EL PROGRAMA/      lo que lee boveda.py (análisis, copias fechadas, plantillas…): no hace falta abrirlo
    ANTERIORES/                     las carpetas repetidas, enteras: lo suyo ya está unido; nunca se borra nada
    LEEME.txt                       la lista de los eventos

  de(raices, suyas)        la carpeta de ese material (la encuentra por sus tomas; None si es un evento nuevo)
  al_dia(raices, suyas)    la de guardar: con el nombre de hoy y las repetidas unidas (la llama boveda.guardar)
  ordenar()                une y pone en orden todo lo que ya había (una vez)
  legible(...)             RESUMEN.txt, TOMAS.csv y la lista
"""
import csv
import io
import json
import os
import re
import time

import rutas

DENTRO, ANTERIORES = "PARA EL PROGRAMA", "ANTERIORES"
IDENTIDAD, IDENTIDAD_V = "identidad.json", 1
RESUMEN, TOMAS, INDICE = "RESUMEN.txt", "TOMAS.csv", "LEEME.txt"
PARTE = 0.5                   # tomas en común (de la carpeta más chica) para que sean el mismo evento
DEL_PROGRAMA = ("analisis.json.gz", "estado.json", "huellas_contenido.json.gz", "plan_de_tomas.json", IDENTIDAD, "LEEME.txt",
                "copias", "plantillas", "capturas", "archivo")
NOMBRE_CON_FECHA = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
MOMENTO = {"MAQUILLAJE": "Maquillaje", "IGLESIA": "Ceremonia", "FIESTA": "Fiesta"}
TIPO = {"xv": "XV años", "boda": "Boda", "bautizo": "Bautizo", "graduacion": "Graduación", "cumple": "Cumpleaños"}
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
         "diciembre")

_mejora = rutas.mejora
_DICHO = {"evento": ""}       # el nombre que va a llevar el evento de hoy (lo dice analizar_material al saber la fecha)
_MIA = {}                     # {carpetas del material: su carpeta} de este proceso
_IDENT = {}                   # {carpeta: ([tamaño, fecha] de su análisis, tomas, nombres)}


def _b():
    import boveda
    return boveda


def activa():
    return _mejora(3088)


def base():
    return os.path.join(rutas.DATOS, _b().CARPETA)


def poner_evento(nombre):
    _DICHO["evento"] = _b()._limpio(nombre)


# ----------------------------------------------------------------------------------------------- dónde está cada cosa
def dentro(carpeta):
    """Donde están los datos de una carpeta de evento: «PARA EL PROGRAMA» o, en una de antes, ella misma."""
    d = os.path.join(carpeta, DENTRO)
    return d if os.path.isfile(os.path.join(d, "analisis.json.gz")) or (
        os.path.isdir(d) and not os.path.isfile(os.path.join(carpeta, "analisis.json.gz"))) else carpeta


def _pasar_adentro(carpeta):
    """Lo del programa, a «PARA EL PROGRAMA» (mover, nunca copiar ni borrar). Devuelve la carpeta de los datos."""
    if not _mejora(3089):
        return dentro(carpeta)
    d = os.path.join(carpeta, DENTRO)
    try:
        os.makedirs(d, exist_ok=True)
        for n in DEL_PROGRAMA:
            a, b = os.path.join(carpeta, n), os.path.join(d, n)
            if os.path.exists(a) and not os.path.exists(b):
                os.rename(a, b)
    except OSError:
        pass                                         # algo abierto por otro: lo que falte, la próxima vez
    return dentro(carpeta)


def carpetas():
    """Las carpetas de evento que hay (sin ANTERIORES ni lo que no sea nuestro)."""
    try:
        return [os.path.join(base(), n) for n in sorted(os.listdir(base())) if n != ANTERIORES and os.path.isfile(
            os.path.join(dentro(os.path.join(base(), n)), "analisis.json.gz"))]
    except OSError:
        return []


# ------------------------------------------------------------------------------------------------- la identidad
def huella(d):
    """La toma para siempre: la hora que le puso la cámara y lo que dura (en décimas). None si no tiene hora."""
    h = str(d.get("hora_camara") or d.get("hora") or "")[:19]
    return "%s|%d" % (h, round(float(d.get("dur") or 0.0) * 10)) if h else None


def _nombre(d):
    return os.path.basename(str(d.get("ruta") or d.get("nombre") or "")).lower()


def tomas_de(cache):
    """El conjunto de huellas de un análisis ({clave: lo analizado}), sin las capturas que saca el programa."""
    es_captura = _b()._es_captura
    return {h for h in (huella(v) for v in cache.values() if isinstance(v, dict) and not v.get("error")
                        and not es_captura(os.path.basename(str(v.get("ruta") or "")))) if h}


def identidad(carpeta):
    """(tomas, nombres) de una carpeta de evento. Se guarda al lado del análisis para no abrirlo cada vez."""
    b, d = _b(), dentro(carpeta)
    try:
        st = os.stat(os.path.join(d, "analisis.json.gz"))
    except OSError:
        return set(), set()
    marca, k = [st.st_size, st.st_mtime_ns], os.path.normcase(carpeta)
    if _IDENT.get(k, (None,))[0] == marca:
        return _IDENT[k][1:]
    try:
        j = b._leer_json(os.path.join(d, IDENTIDAD))
        tomas, nombres = (set(j["tomas"]), set(j["nombres"])) if j.get("v") == IDENTIDAD_V and j.get("de") == marca else (None,) * 2
    except Exception:
        tomas = None
    if tomas is None:
        try:
            cache = b._leer_gz(os.path.join(d, "analisis.json.gz")).get("cache") or {}
        except Exception:
            return set(), set()
        tomas, nombres = tomas_de(cache), {_nombre(v) for v in cache.values() if isinstance(v, dict)}
        try:
            b._guardar_json(os.path.join(d, IDENTIDAD), {"v": IDENTIDAD_V, "de": marca, "tomas": sorted(tomas),
                                                         "nombres": sorted(nombres)})
        except Exception:
            pass
    _IDENT[k] = (marca, tomas, nombres)
    return tomas, nombres


def parecido(a, b):
    """0 si son eventos distintos; si son el mismo, cuánto coinciden (0-1: en común entre todas)."""
    comun = len(a & b)
    return comun / float(len(a | b)) if comun and comun >= PARTE * min(len(a), len(b)) else 0.0


def _estado(carpeta):
    try:
        return _b()._leer_json(os.path.join(dentro(carpeta), "estado.json"))
    except Exception:
        return {}


def _iguales(tomas, entre=None):
    """Las carpetas de ESE evento, la que más coincide primero (y, a igual parecido, la guardada más hace poco)."""
    cand = [(parecido(tomas, identidad(c)[0]), str(_estado(c).get("guardado") or ""), c)
            for c in (carpetas() if entre is None else entre)]
    return [c for p, _g, c in sorted((x for x in cand if x[0]), reverse=True)]


def _tomas_de_hoy(raices):
    """Lo que el programa ya sabe de esas carpetas (material.json), sin analizar nada."""
    bases = tuple(os.path.normcase(os.path.abspath(r)) + os.sep for r in raices)
    try:
        cache = _b()._leer_json(os.path.join(rutas.ANALISIS, "material.json")).get("cache") or {}
    except Exception:
        return set()
    return tomas_de({k: v for k, v in cache.items() if isinstance(v, dict) and v.get("ruta")
                     and os.path.normcase(os.path.abspath(v["ruta"])).startswith(bases)})


def _por_la_ruta(raices):
    """Sin nada analizado aún: la carpeta que se guardó de ESAS carpetas y cuyos archivos siguen ahí (una misma «Nueva
    carpeta» puede haber sido de otro evento)."""
    hoy = {os.path.normcase(os.path.abspath(r)) for r in raices}
    for c in carpetas():
        if hoy & {os.path.normcase(os.path.abspath(x)) for x in _estado(c).get("carpetas") or [] if isinstance(x, str)}:
            nombres = identidad(c)[1]
            hay = {k.rsplit("|", 1)[0].lower() for r in raices for k in _b()._archivos_de(r)}
            if nombres and len(nombres & hay) >= PARTE * min(len(nombres), len(hay) or 1):
                return c
    return None


def de(raices, suyas=None):
    """La carpeta del evento de ese material, o None si todavía no tiene. `suyas`: su análisis ({clave: lo analizado})."""
    hojas = _b()._fuera_de_datos(raices)
    llave = tuple(sorted(os.path.normcase(r) for r in hojas))
    if suyas is None and _MIA.get(llave) and os.path.isdir(_MIA[llave]):
        return _MIA[llave]
    tomas = tomas_de(suyas) if suyas else _tomas_de_hoy(hojas)
    c = next(iter(_iguales(tomas)), None) if tomas else _por_la_ruta(hojas) if hojas else None
    if c:
        _MIA[llave] = c
    return c


# ----------------------------------------------------------------------------------------- el nombre, unir y apartar
def _libre(nombre, donde=None):
    """`nombre`, o «nombre (2)»… si ya hay otra carpeta que se llama así."""
    donde, n, k = donde or base(), nombre, 2
    while os.path.exists(os.path.join(donde, n)):
        n, k = "%s (%d)" % (nombre, k), k + 1
    return os.path.join(donde, n)


def _mover(a, b):
    """os.rename con unos reintentos (el antivirus o el Explorador la tienen abierta un momento). True si quedó."""
    for espera in (0.0, 0.2, 0.6, 1.2):
        time.sleep(espera)
        try:
            os.makedirs(os.path.dirname(b), exist_ok=True)
            os.rename(a, b)
            return True
        except OSError:
            pass
    return False


def _llamar(carpeta, nombre):
    """La carpeta, con el nombre que el evento tiene HOY. Si no se puede mover ahora, sigue con el de antes."""
    actual = os.path.basename(carpeta)
    if not nombre or actual == nombre or re.fullmatch(re.escape(nombre) + r" \(\d+\)", actual):
        return carpeta
    nueva = _libre(nombre)
    if not _mover(carpeta, nueva):
        return carpeta
    _IDENT.pop(os.path.normcase(carpeta), None)
    for k, c in list(_MIA.items()):
        if c == carpeta:
            _MIA[k] = nueva
    _anotar(nueva, [actual])
    return nueva


def _anotar(carpeta, nombres):
    """Los nombres que el evento tuvo antes, en su estado."""
    e = _estado(carpeta)
    antes = [n for n in dict.fromkeys((e.get("nombres") or []) + list(nombres)) if n != os.path.basename(carpeta)]
    if antes != (e.get("nombres") or []):
        e["nombres"] = antes
        try:
            _b()._guardar_json(os.path.join(dentro(carpeta), "estado.json"), e)
        except Exception:
            pass


def _unir(carpeta, otra, log=None):
    """Lo de `otra` (el mismo evento) que a `carpeta` le falte pasa a ella y `otra` queda entera en ANTERIORES: las tomas que
    solo ella tenía, las plantillas (la más nueva de cada una), las capturas y el plan. No se borra nada."""
    b, a, z = _b(), dentro(carpeta), dentro(otra)
    try:
        mia, suya = b._leer_gz(os.path.join(a, "analisis.json.gz")), b._leer_gz(os.path.join(z, "analisis.json.gz"))
        tengo = {huella(v) for v in mia["cache"].values() if isinstance(v, dict)}
        faltan = {k: v for k, v in (suya.get("cache") or {}).items() if isinstance(v, dict) and not v.get("error")
                  and k not in mia["cache"] and huella(v) not in tengo}
        if faltan:
            mia["cache"].update(faltan)
            b._guardar_gz(os.path.join(a, "analisis.json.gz"), mia)
        h, hz = (b._leer_huellas(os.path.join(x, b.HUELLAS)) for x in (a, z))
        if any(k in mia["cache"] and k not in h for k in hz):
            b._guardar_gz(os.path.join(a, b.HUELLAS), {"v": b.HUELLA_V, "h": dict(
                {k: v for k, v in hz.items() if k in mia["cache"]}, **h)})
        for n in ("capturas", b.PLAN):
            if os.path.exists(os.path.join(z, n)) and not os.path.exists(os.path.join(a, n)):
                import shutil
                (shutil.copytree if os.path.isdir(os.path.join(z, n)) else shutil.copy2)(os.path.join(z, n), os.path.join(a, n))
        dp = os.path.join(z, b.ESTRUCTURAS)
        for f in os.listdir(dp) if os.path.isdir(dp) else ():
            b_, c_ = os.path.join(dp, f), os.path.join(a, b.ESTRUCTURAS, f)
            if f.endswith(".json") and (not os.path.exists(c_) or str(b._leer_json(b_).get("guardada") or "")
                                        > str(b._leer_json(c_).get("guardada") or "")):
                b._copiar_si_cambio(b_, c_)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo unir «%s» con «%s» (%s): las dos siguen como estaban." % (
                os.path.basename(otra), os.path.basename(carpeta), ex))
        return False
    e, eo = _estado(carpeta), _estado(otra)
    if str(eo.get("guardado") or "") > str(e.get("guardado") or ""):        # dónde está el material: lo último que se supo
        e.update({k: eo[k] for k in ("guardado", "carpetas") if eo.get(k)})
        try:
            b._guardar_json(os.path.join(a, "estado.json"), e)
        except Exception:
            pass
    _anotar(carpeta, [os.path.basename(otra)] + list(eo.get("nombres") or []))
    if not _mover(otra, _libre(os.path.basename(otra), os.path.join(base(), ANTERIORES))):
        return False                                 # abierta por otro: lo suyo ya está unido; se aparta la próxima vez
    _IDENT.pop(os.path.normcase(otra), None)
    for k, c in list(_MIA.items()):
        if c == otra:
            _MIA[k] = carpeta
    return True


def _nombre_bueno(iguales):
    """El nombre de un evento que no es el de hoy: el de la carpeta guardada más hace poco que lleve tipo y fecha."""
    con_fecha = [c for c in sorted(iguales, key=lambda c: str(_estado(c).get("guardado") or ""), reverse=True)
                 if NOMBRE_CON_FECHA.search(os.path.basename(c))]
    return re.sub(r" \(\d+\)$", "", os.path.basename(con_fecha[0])) if con_fecha else None


def _juntar(iguales, nombre, log):
    """Varias carpetas del mismo evento -> una. Queda la que más tomas vistas por la IA tiene (y, a igual, la más nueva)."""
    e = {c: _estado(c) for c in iguales}
    queda = max(iguales, key=lambda c: (len(identidad(c)[0]), int(e[c].get("con_ia") or 0), str(e[c].get("guardado") or "")))
    _pasar_adentro(queda)
    unidas = [os.path.basename(o) for o in iguales if o != queda and _unir(queda, o, log)]
    queda = _llamar(queda, nombre)
    if unidas and log:
        log("Carpeta de metadatos: %s estaba repetido en %d carpetas; ahora es una (las otras, enteras, en «%s»)." % (
            os.path.basename(queda), len(unidas) + 1, ANTERIORES))
    return queda, unidas


def al_dia(raices, suyas, log=None):
    """La carpeta donde se guarda el evento de hoy: la suya (por sus tomas), con su nombre de hoy y sin repetidas; si es un
    evento nuevo, una nueva."""
    b = _b()
    iguales = _iguales(tomas_de(suyas))
    if iguales:
        c = _juntar(iguales, _DICHO["evento"], log)[0]
    else:
        c = os.path.join(base(), _DICHO["evento"] or b._limpio(b.nombre_evento(raices)) or "evento")
        if os.path.isfile(os.path.join(dentro(c), "analisis.json.gz")):       # otro evento que se llama igual
            c = _libre(os.path.basename(c))
        os.makedirs(os.path.join(c, DENTRO) if _mejora(3089) else c, exist_ok=True)
    _MIA[tuple(sorted(os.path.normcase(r) for r in b._fuera_de_datos(raices)))] = c
    return c


def ordenar(log=None):
    """Lo que ya había de TODOS los eventos: una carpeta por evento, con nombre de evento y por dentro en orden. Una vez (deja su
    marca en ANTERIORES/orden.json). Devuelve {evento: [carpetas que se le unieron]}."""
    hecho, marca = {}, os.path.join(base(), ANTERIORES, "orden.json")
    if not activa() or os.path.isfile(marca):
        return hecho
    try:
        quedan = carpetas()
        while quedan:
            iguales = _iguales(identidad(quedan[0])[0], quedan) or quedan[:1]
            quedan = [c for c in quedan if c not in iguales]
            suyo = _DICHO["evento"] if any(c in iguales for c in _MIA.values()) else None
            c, unidas = _juntar(iguales, suyo or _nombre_bueno(iguales), log)
            hecho[os.path.basename(c)] = unidas
            if _mejora(3089) and not os.path.exists(os.path.join(c, RESUMEN)):
                _escribir(os.path.join(c, RESUMEN), _resumen_corto(c))
        _b()._guardar_json(marca, {"v": 1, "hecho": time.strftime("%Y-%m-%d %H:%M:%S"), "unidas": hecho})
    except Exception as ex:
        if log:
            log("Aviso: no se pudo ordenar la carpeta de metadatos (%s)." % ex)
    return hecho


# ------------------------------------------------------------------------------------------------- para leer
def _escribir(ruta, texto):
    """Escribe `texto` si cambió (con marca de UTF-8: el Bloc de notas y Excel leen bien los acentos)."""
    datos = texto.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8-sig")
    try:
        with open(ruta, "rb") as f:
            if f.read() == datos:
                return False
    except OSError:
        pass
    tmp = "%s.%d.tmp" % (ruta, os.getpid())
    try:
        with open(tmp, "wb") as f:
            f.write(datos)
        _b()._reemplazar(tmp, ruta)
        return True
    except OSError:
        return False                                 # abierta en Excel: se pone al día la próxima vez
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _dia(iso):
    try:
        a, m, d = str(iso)[:10].split("-")
        return "%d de %s de %s" % (int(d), MESES[int(m) - 1], a)
    except (ValueError, IndexError):
        return ""


def _reloj(s):
    s = int(round(float(s or 0)))
    return "%d:%02d" % (s // 60, s % 60) if s < 3600 else "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)


def _largo(s):
    m = int(round(float(s or 0) / 60.0))
    return "%d min" % m if m < 60 else "%d h %02d min" % (m // 60, m % 60)


def _donde(raices):
    """Las carpetas del material en pocas líneas: la que las contiene y, entre paréntesis, cuáles."""
    raices = list(raices)
    try:
        comun = os.path.commonpath(raices) if len(raices) > 1 else ""
    except ValueError:
        comun = ""
    if not comun or os.path.dirname(comun) == comun:
        return raices
    return ["%s (%s)" % (comun, ", ".join(sorted(os.path.relpath(r, comun) for r in raices)))]


def _n(n, uno, varios):
    return "%d %s" % (n, uno if n == 1 else varios)


def _que_hacer(it, cortes, sirve):
    """(¿sirve?, usar, recortar) de una toma, de lo que dicen sus cortes."""
    if not sirve:
        ia, limpio = it.get("ia") or {}, lambda t: str(t or "").strip(" .").lower()
        por = str(it.get("por_descarte") or "").replace("ia: ", "").strip(" .")
        if not por or limpio(por) == limpio(ia.get("escena")):       # la descripción no es un motivo: el de sus cortes
            por = " y ".join(dict.fromkeys(re.findall(r"\(([^()+]+)\)", cortes))) or "la IA no ve nada que sirva"
        return "no: %s" % por, "", ""
    if cortes.startswith("toma mala"):
        m = re.search(r"\((.*)\)", cortes)
        return "no: %s" % (m.group(1) if m else "toma mala"), "", ""
    if cortes.startswith("buena completa"):
        return "sí", "completa", ""
    partes = dict((p.split(" ", 1) + [""])[:2] for p in cortes.split(" · ") if p)
    return "sí", partes.get("usar", ""), partes.get("recortar", "")


def filas_de(items, campos=None, recetas=None):
    """Una fila por foto y video: [archivo, hora, momento, qué se ve, ¿sirve?, usar, recortar, estrellas, quién sale, dura,
    cámara, nombre original, carpeta] y, en las fotos, lo que vio la IA grande (fotos_ia.COLUMNAS)."""
    import fotos_ia
    import metadatos
    es_captura, out = _b()._es_captura, []
    for it in sorted(items, key=lambda i: str(i.get("hora") or "")):
        ruta = str(it.get("ruta") or "")
        if es_captura(os.path.basename(ruta)):
            continue
        k = os.path.normcase(ruta)
        r = (recetas or {}).get(k) or {}
        c = (campos or {}).get(k) or metadatos.campos_de(it, None, it.get("caras"), r, {})
        ia = it.get("ia") or {}
        sirve, usar, recortar = _que_hacer(it, str(r.get("cortes") or ""), not (ia.get("util") is False or it.get("descartar")))
        out.append([os.path.basename(ruta), str(it.get("hora") or "")[11:16], MOMENTO.get(it.get("momento"), ""),
                    c.get("titulo") or "", sirve, usar, recortar, c.get("estrellas") or "", c.get("personas") or "",
                    _reloj(it["dur"]) if it.get("dur") else "", it.get("camara") or it.get("marca") or "",
                    it.get("nombre_original") or "", os.path.dirname(ruta)] + fotos_ia.columnas(it))
    return out


COLUMNAS = ("archivo", "hora", "momento", "qué se ve", "¿sirve?", "usar", "recortar", "estrellas", "quién sale", "dura", "cámara",
            "nombre original", "carpeta") + ("quiénes (IA)", "objetos (IA)", "plano (IA)", "gesto (IA)", "por qué (IA)", "quién mira a quién")   # (fotos_ia.columnas)


QUE_HAY = ["", "QUÉ HAY AQUÍ", "  %-18s cada foto y video: la hora, qué se ve, qué usar y qué recortar (se abre con Excel)" % TOMAS,
           "  %-18s lo que el programa guarda para no volver a analizar este evento; no hace falta abrirlo" % DENTRO]


def _resumen_corto(carpeta):
    """El de un evento de antes: lo que se sabe sin volver a ordenarlo. Se completa al armarlo otra vez."""
    e = _estado(carpeta)
    antes = e.get("nombres") or []
    lineas = [os.path.basename(carpeta), "%s, guardado el %s" % (
        _n(int(e.get("archivos") or 0), "foto o video analizado", "fotos y videos analizados"), str(e.get("guardado") or "")[:16])]
    lineas += ["Material: " + r for r in _donde(_b()._fuera_de_lo_nuestro(e.get("carpetas") or []))]
    if antes:
        lineas.append("También se llamó: " + ", ".join(antes))
    return "\n".join(lineas + ["", "El día por momentos, lo mejor y %s salen aquí la próxima vez que se arme." % TOMAS]
                     + QUE_HAY[:2] + QUE_HAY[3:]) + "\n"


def escena_de(items):
    """{id(item): (número, nombre)} de las escenas del día (derivados, mejora 2787: «entrada a la iglesia», «votos y anillos»,
    «ramo»…). Lo que quedó suelto va con la escena que se grababa a su hora, y si no, con la de antes. {} si no hay escenas."""
    orden, suyas = sorted((i for i in items if i.get("hora")), key=lambda i: str(i["hora"])), {}
    for i in orden:
        e = (i.get("der") or {}).get("escena") if isinstance(i.get("der"), dict) else None
        if isinstance(e, dict) and e.get("nombre"):
            suyas[id(i)] = (e.get("n") or 0, str(e["nombre"]), str(e.get("ini") or ""), str(e.get("fin") or ""))
    if len(suyas) < 0.5 * len(orden) or not suyas:
        return {}
    todas, ultima = sorted(set(suyas.values()), key=lambda e: e[2]), None
    for i in orden:
        if id(i) not in suyas:
            h = str(i["hora"])
            suyas[id(i)] = next((e for e in todas if e[2][:19] <= h[:19] <= e[3][:19]), None) or ultima or todas[0]
        ultima = suyas[id(i)]
    return {k: (e[0], e[1][:1].upper() + e[1][1:]) for k, e in suyas.items()}


def _escenas_del_dia(items):
    """[{"ini", "nombre", "items"}] en orden; dos seguidas que se llaman igual son una."""
    de, out = escena_de(items), []
    for i in sorted((i for i in items if id(i) in de), key=lambda i: (de[id(i)][0], str(i["hora"]))):
        if not out or out[-1]["nombre"] != de[id(i)][1]:
            out.append({"ini": str(i["hora"])[11:16], "nombre": de[id(i)][1], "items": []})
        out[-1]["items"].append(i)
    return out


def _cuantos(items):
    """«52 fotos y 7 videos», sin decir los que no hay."""
    nv = sum(1 for i in items if i.get("tipo") != "foto")
    return " y ".join(x for x in (_n(len(items) - nv, "foto", "fotos") if len(items) > nv else "", _n(nv, "video", "videos") if nv else "") if x)


def _resumen(nombre, items, filas, raices, fecha, tipo, antes):
    """El texto de RESUMEN.txt, del evento entero o de una de sus carpetas (carpeta_material)."""
    videos = [i for i in items if i.get("tipo") != "foto"]
    fotos = [i for i in items if i.get("tipo") == "foto" and not _b()._es_captura(os.path.basename(i.get("ruta") or ""))]
    material = sorted({str(i.get("hora") or "")[:10] for i in items if i.get("hora")})
    lineas = [nombre, "%s · %s" % (TIPO.get(tipo, "Evento"), _dia(fecha) or "sin fecha")]
    if fecha and material and fecha[:10] not in material:
        lineas[-1] += " (las cámaras dicen %s)" % _dia(max(material, key=lambda d: sum(str(i.get("hora"))[:10] == d for i in items)))
    dron = sum(1 for v in videos if v.get("tipo") == "dron")
    lineas += ["%s y %s%s, %s de video" % (_n(len(fotos), "foto", "fotos"), _n(len(videos), "video", "videos"),
                                          " (%s)" % _n(dron, "de dron", "de dron") if dron else "",
                                          _largo(sum(float(v.get("dur") or 0) for v in videos)))]
    if _mejora(3099) and not (fotos and videos):       # una carpeta solo de fotos no tiene «0 videos, 0 min de video»
        lineas[-1] = _n(len(fotos), "foto", "fotos") if fotos else "%s%s, %s" % (
            _n(len(videos), "video", "videos"), " de dron" if dron and dron == len(videos) else "",
            _largo(sum(float(v.get("dur") or 0) for v in videos)))
    lineas += ["Material: " + r for r in _donde(raices)]
    if antes:
        lineas.append("También se llamó: " + ", ".join(antes))
    lineas += ["", "EL DÍA"]
    escenas = _escenas_del_dia(items) if _mejora(3099) else []
    for e in escenas:
        lineas.append("  %s  %-26s %s" % (e["ini"], e["nombre"], _cuantos(e["items"])))
    for m, dice in MOMENTO.items():
        de_m = [i for i in items if i.get("momento") == m] if not escenas else []
        if de_m:
            horas = sorted(str(i.get("hora") or "")[11:16] for i in de_m if i.get("hora")) or [""]
            nv = sum(1 for i in de_m if i.get("tipo") != "foto")
            lineas.append("  %-11s %s a %s   %s, %s" % (dice, horas[0], horas[-1], _n(len(de_m) - nv, "foto", "fotos"),
                                                        _n(nv, "video", "videos")))
    es_video = {os.path.basename(str(v.get("ruta") or "")): float((v.get("ia") or {}).get("belleza") or 0) for v in videos}
    de_video = [f for f in filas if f[0] in es_video]
    corto = lambda f: re.match(r"(?:(?:VIDEO )?(?:HORIZONTAL|VERTICAL)|DRON) \d+|.*", f[0]).group(0)
    buenos = []                                      # cuatro de cada momento: así cuenta el día entero
    for m in MOMENTO.values():
        buenos += sorted((f for f in de_video if f[2] == m and f[4] == "sí" and f[7].isdigit()),
                         key=lambda f: (-int(f[7]), -es_video[f[0]], f[1]))[:4]
    malos = [f for f in de_video if f[4].startswith("no")]
    if buenos:
        lineas += ["", "LO MEJOR EN VIDEO"] + ["  %s  %s  %s (%s)" % (f[1], "★" * int(f[7]), f[3], corto(f))
                                              for f in sorted(buenos, key=lambda f: f[1])]
    if malos:
        lineas += ["", "VIDEOS QUE NO SIRVEN (%d)" % len(malos)] + ["  %s  %s (%s)" % (f[1], f[4][4:], corto(f)) for f in malos]
    return "\n".join(lineas + QUE_HAY) + "\n"


def legible(raices, items, campos=None, recetas=None, fecha=None, tipo=None):
    """RESUMEN.txt y TOMAS.csv del evento de hoy, y la lista de eventos. Solo escribe lo que cambió. No lanza nunca."""
    if not (activa() and _mejora(3089) and items):
        return 0
    try:
        c = de(raices)
        if not c:
            return 0
        filas, f = filas_de(items, campos, recetas), io.StringIO()
        w = csv.writer(f, delimiter=";", lineterminator="\n")        # Excel en español separa con «;»
        w.writerow(COLUMNAS)
        w.writerows(filas)
        n = _escribir(os.path.join(c, TOMAS), f.getvalue())
        texto = _resumen(os.path.basename(c), items, filas, _b()._fuera_de_datos(raices), fecha or "", str(tipo or "").lower(),
                         _estado(c).get("nombres") or [])
        if _mejora(3092):                            # (26-dic) con los lugares, lo que pasa, quién sale y las cámaras
            import carpeta_material
            corte = texto.find("\n\nLO MEJOR")
            corte = corte if corte >= 0 else texto.find("\n\nQUÉ HAY AQUÍ")
            texto = texto[:corte] + "\n" + "\n".join(carpeta_material.contexto(items)) + texto[corte:]
        n += _escribir(os.path.join(c, RESUMEN), texto)
        try:                                         # (29-dic, 3298) las caras de los personajes, con quién es cada una
            import personajes
            if personajes.activo():
                personajes.hoja(items, os.path.join(c, "PERSONAS.jpg"))
        except Exception:
            pass
        return n + indice()
    except Exception:
        return 0


def indice():
    """metadatos/LEEME.txt: los eventos que hay, del guardado más hace poco al más viejo."""
    lineas = ["Una carpeta por evento, con lo que el programa sabe de él. Dentro, RESUMEN.txt cuenta el evento y TOMAS.csv dice lo que se",
              "ve en cada foto y video. Mientras su carpeta exista, el evento no se vuelve a analizar.", ""]
    for c in sorted(carpetas(), key=lambda c: str(_estado(c).get("guardado") or ""), reverse=True):
        e = _estado(c)
        lineas.append("%s\n    %s, guardado el %s\n    %s" % (
            os.path.basename(c), _n(int(e.get("archivos") or 0), "archivo", "archivos"), str(e.get("guardado") or "")[:16],
            "\n    ".join(_donde(_b()._fuera_de_lo_nuestro(e.get("carpetas") or [])))))
    if os.path.isdir(os.path.join(base(), ANTERIORES)):
        lineas += ["", "%s: carpetas repetidas de los eventos de arriba, enteras. Lo suyo ya está unido; el programa no las usa."
                   % ANTERIORES]
    return _escribir(os.path.join(base(), INDICE), "\n".join(lineas) + "\n")

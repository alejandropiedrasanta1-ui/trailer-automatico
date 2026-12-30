# -*- coding: utf-8 -*-
"""carpeta_material.py - (26-dic, mejoras 3092 a 3094; la persona: «para que los metadatos no se pierdan, deja una carpeta de metadatos
por carpeta de material con todo lo que se necesita para identificar el material y tenga más contexto y más datos de análisis»)

Cada carpeta que tiene fotos o videos lleva dentro, A LA VISTA, su carpeta METADATOS:

    VER EL MATERIAL.html      cada foto y video con su imagen, la hora, qué se ve, qué usar y todo lo que se sabe de él (sin internet)
    RESUMEN.txt               de qué evento es, el día, los lugares, lo que pasa y a qué hora, las cámaras, y las otras carpetas del evento
    TOMAS.csv                 lo de siempre, una fila por archivo
    ANÁLISIS COMPLETO.csv     cómo reconocer cada archivo (nombre de cámara, hora de la cámara, duración, tamaño, huella de su contenido)
                              y una columna por cada cosa que el análisis sabe
    LO QUE SE DICE.txt        las palabras de cada toma, si alguien habla
    PARA EL PROGRAMA/         el análisis entero de esos archivos y sus cachés: con esto no se vuelve a analizar

Hasta ahora eso iba solo en «.trailer», OCULTA: al copiar la carpeta a otro disco, a una nube o desde una Mac, lo oculto se queda
atrás. Si «.trailer» falta, `devolver` la rehace desde aquí. Una copia de lo que se lee queda también en
DATOS/metadatos/<EVENTO>/CARPETAS/<carpeta>, por si lo que se pierde es el disco del material.

Las imágenes se sacan una vez por archivo, de fondo mientras se arma (empezar_miniaturas); sin cambios no se escribe nada.
"""
import base64
import csv
import gzip
import hashlib
import html
import io
import json
import os
import re
import subprocess
import threading
import time

import rutas

CARPETA, PROGRAMA = "METADATOS", "PARA EL PROGRAMA"
CATALOGO, COMPLETO, DICHO, FICHA = "VER EL MATERIAL.html", "ANÁLISIS COMPLETO.csv", "LO QUE SE DICE.txt", "analisis.json.gz"
MINIATURAS, IDENTIDAD, DEL_EVENTO = "miniaturas.json.gz", "identidad.json", "evento.json.gz"
A_MANO = ("archivos", "descartar", "zonas_inutiles", "ajuste_horas")      # lo que la persona corrige (CLASIFICACION_EVENTO.json)
VIAJEROS = ("personas.json", "caras_v3.json", "caras.json", "voces.json")     # lo que viaja suelto en «.trailer»
EN_EVENTO = "CARPETAS"                       # DATOS/metadatos/<EVENTO>/CARPETAS/<carpeta del material>
LADO, CALIDAD = 220, 55                      # la imagen de cada archivo: ~5 KB
HILOS = 2                                    # de fondo, con el armado en marcha
DEL_ITEM = ("momento", "por", "hora", "hora_camara", "reloj", "descartar", "por_descarte", "prota", "caras", "cercano", "der", "girar",
            "horizontal")
_mejora = rutas.mejora
_HILO = {"h": None}


def activa():
    return _mejora(3092)


def _ce():
    import carpeta_evento
    return carpeta_evento


def _b():
    import boveda
    return boveda


def _gz(ruta, obj):
    """Escribe el JSON comprimido si cambió (sin la hora dentro del .gz: iguales, mismos bytes)."""
    datos = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "surrogatepass"), 5, mtime=0)
    return _bytes(ruta, datos)


def _bytes(ruta, datos):
    try:
        with open(ruta, "rb") as f:
            if f.read() == datos:
                return 0
    except OSError:
        pass
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = "%s.%d-%d.tmp" % (ruta, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "wb") as f:
            f.write(datos)
        _b()._reemplazar(tmp, ruta)
        return 1
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


# ------------------------------------------------------------------------------------------------- qué va en cada una
def por_carpeta(items):
    """{carpeta con archivos: [sus tomas]}, sin lo que saca el programa (las capturas viven en DATOS)."""
    datos, out = os.path.normcase(os.path.abspath(rutas.DATOS)) + os.sep, {}
    for it in items:
        d = os.path.dirname(os.path.abspath(str(it.get("ruta") or "")))
        if it.get("ruta") and not (os.path.normcase(d) + os.sep).startswith(datos):
            out.setdefault(d, []).append(it)
    return out


def _nombre_de(carpeta, todas):
    """«03 VIDEO ORIGINAL - DRON»: la carpeta, vista desde la que las contiene a todas."""
    try:
        comun = os.path.commonpath(list(todas)) if len(todas) > 1 else os.path.dirname(carpeta)
        rel = os.path.relpath(carpeta, comun)
    except ValueError:
        rel = os.path.basename(carpeta)
    rel = os.path.basename(carpeta) if rel == "." else rel
    return _b()._limpio(" - ".join(p for p in re.split(r"[\\/]", rel) if p and p != "..")) or "carpeta"


def _id(it):
    """La llave de su imagen: no cambia al renombrarlo; sin nombre de cámara (dos fotos del mismo segundo), con el de hoy."""
    t = _b().toma_id(it)
    return t if not t.startswith("|") else "%s|%s" % (t, os.path.basename(str(it.get("ruta") or "")).lower())


def _grupos(comentario):
    """El comentario de los metadatos, por partes: {GRUPO: texto}."""
    out = {}
    for g in str(comentario or "").split(" | "):
        n, sep, t = g.partition(": ")
        if sep and n.isupper() or n.startswith("DE PRINCIPIO"):
            out[n] = t.strip()
    return out


def _tramos(items, que):
    """[(desde, hasta, qué, cuántos)] de lo que se repite seguido a lo largo del día."""
    out = []
    for it in sorted((i for i in items if i.get("hora")), key=lambda i: str(i["hora"])):
        q, h = que(it), str(it["hora"])[11:16]
        if not q:
            continue
        if out and out[-1][2] == q:
            out[-1][1] = h
            out[-1][3] += 1
        else:
            out.append([h, h, q, 1])
    return out


DENTRO_DE_ESCENA = ("baile con la mamá", "baile con el papá", "lazo", "beso", "baile sorpresa", "última muñeca", "zapatilla",
                    "coronación", "velas", "piñata")


def contexto(items):
    """Las líneas de más del RESUMEN: los lugares, lo que pasa y a qué hora, quién sale y las cámaras con su reloj."""
    import metadatos
    lineas, cuando = [], lambda a, b: a if a == b else "%s a %s" % (a, b)
    lugares = {}
    for a, b, q, n in _tramos(items, metadatos._lugar):
        if n >= 3:
            lugares.setdefault(q, []).append(cuando(a, b))
    if lugares:
        lineas += ["", "DÓNDE"] + ["  %-14s %s" % (q, ", ".join(h[:4])) for q, h in lugares.items()]
    try:                                               # (29-dic, 3298) quién es cada uno y los momentos con su hora, sus personas y su mejor toma
        import personajes
        suyo = personajes.lineas(items)
    except Exception:
        suyo = []
    lineas += suyo
    pasa, vistos = [], {}
    for a, b, q, n in _tramos([i for i in items if i.get("tipo") != "foto"], lambda i: (i.get("der") or {}).get("sub") or ""):
        if q not in ("baile libre", "comida", "lectura"):
            vistos.setdefault(q, [a, b, 0])
            vistos[q][1:] = [max(vistos[q][1], b), vistos[q][2] + n]
    pasa = sorted((v[0], v[1], q, v[2]) for q, v in vistos.items())
    if _mejora(3099) and _ce().escena_de(items):       # las escenas ya van en EL DÍA: aquí, solo lo que pasa dentro de una
        pasa = [x for x in pasa if x[2] in DENTRO_DE_ESCENA]
    if pasa and "MOMENTOS CLAVE" not in suyo:
        lineas += ["", "LO QUE PASA"] + ["  %-14s %s (%s)" % (cuando(a, b), q[:1].upper() + q[1:], _ce()._n(n, "toma", "tomas"))
                                         for a, b, q, n in pasa]
    gente = {}
    for it in items:
        for p in metadatos._personas_campo(it, it.get("caras")):
            gente[p] = gente.get(p, 0) + 1
    claros = sorted((x for x in gente.items() if not x[0].startswith("Persona ") or "(" in x[0]), key=lambda x: -x[1])[:8]
    if claros and "PERSONAJES PRINCIPALES" not in suyo:
        lineas += ["", "QUIÉN SALE"] + ["  %-32s en %s" % (p, _ce()._n(n, "archivo", "archivos")) for p, n in claros]
    camaras = {}
    for it in items:
        camaras.setdefault(str(it.get("camara") or it.get("marca") or "sin nombre de cámara"), []).append(it)
    lineas += ["", "CÁMARAS"]
    for c, its in sorted(camaras.items(), key=lambda x: -len(x[1])):
        horas = sorted(str(i["hora"])[11:16] for i in its if i.get("hora")) or [""]
        mal = next((i for i in its if str(i.get("hora_camara") or "")[:16] != str(i.get("hora") or "")[:16] and i.get("hora_camara")), None)
        reloj = "su reloj marcaba %s: hora corregida" % str(mal["hora_camara"])[:16].replace("T", " ") if mal else "reloj en hora"
        lineas.append("  %-24s %s, %s · %s" % (c, _ce()._n(len(its), "archivo", "archivos"), cuando(horas[0], horas[-1]), reloj))
    return lineas


def _filas_completas(items, campos, huellas):
    """[{columna: valor}] de cada archivo: cómo reconocerlo y, después, una columna por cada cosa que se sabe de él."""
    import metadatos
    b, idx, out = _b(), _b()._indice(huellas), []
    for it in sorted(items, key=lambda i: str(i.get("hora") or "")):
        ruta = str(it.get("ruta") or "")
        c = (campos or {}).get(os.path.normcase(ruta)) or metadatos.campos_de(it, None, it.get("caras"), {}, {})
        try:
            tam = os.path.getsize(ruta)
        except OSError:
            tam = 0
        h = huellas.get("%s|%d" % (os.path.basename(ruta), tam)) or huellas.get(b._es_de("%s|%d" % (os.path.basename(ruta), tam), idx) or "")
        out.append(dict({
            "archivo": os.path.basename(ruta), "nombre de cámara": it.get("nombre_original") or "",
            "tipo": {"foto": "foto", "dron": "dron"}.get(it.get("tipo"), "video"),
            "hora": str(it.get("hora") or "")[:19].replace("T", " "),
            "hora de la cámara": str(it.get("hora_camara") or it.get("hora") or "")[:19].replace("T", " "),
            "dura (s)": ("%.1f" % float(it["dur"])).replace(".", ",") if it.get("dur") else "", "tamaño (bytes)": tam or "",
            "huella del principio": h[1][:24] if h else "", "huella del final": h[2][:24] if h else "",
            "qué se ve": c.get("titulo") or "", "estrellas": c.get("estrellas") or "", "quién sale": c.get("personas") or "",
            "palabras clave": c.get("etiquetas") or ""}, **_grupos(c.get("comentario"))))
    return out


def _csv(columnas, filas):
    f = io.StringIO()
    w = csv.writer(f, delimiter=";", lineterminator="\n")
    w.writerow(columnas)
    w.writerows(filas)
    return f.getvalue()


# ------------------------------------------------------------------------------------------------- escribir
def escribir(raices, items, campos=None, recetas=None, fecha=None, tipo=None, log=None):
    """La carpeta METADATOS de cada carpeta de material, y su copia en la del evento. Solo escribe lo que cambió; un disco que no se
    deja escribir se queda con la copia del programa. No lanza nunca. Devuelve cuántos archivos escribió."""
    n = 0
    if not activa():
        return 0
    try:
        ce, b = _ce(), _b()
        todas = por_carpeta(items)
        evento = ce.de(raices)
        del_todo = _lo_del_evento(raices)
        if evento and del_todo:
            _gz(os.path.join(ce.dentro(evento), DEL_EVENTO), del_todo)
        huellas = b._leer_huellas(os.path.join(ce.dentro(evento), b.HUELLAS)) if evento else {}
        for carpeta, suyos in todas.items():
            nombre = _nombre_de(carpeta, todas)
            corta = ce.filas_de(suyos, campos, recetas)
            larga = _filas_completas(suyos, campos, huellas)
            columnas = list(dict.fromkeys(k for f in larga for k in f))
            resumen = ce._resumen(nombre, suyos, corta, [carpeta], fecha or "", str(tipo or "").lower(), [])
            cab, _, resto = resumen.partition("\n")
            del_evento = os.path.basename(evento) if evento else ""
            otras = ["  %s: %s" % (_nombre_de(o, todas), ce._n(len(x), "archivo", "archivos")) for o, x in sorted(todas.items()) if o != carpeta]
            corte = resto.find("\n\nLO MEJOR")
            corte = corte if corte >= 0 else resto.find("\n\nQUÉ HAY AQUÍ")
            texto = "%s\nEvento: %s\n%s\n%s%s%s" % (cab, del_evento, resto[:corte], "\n".join(contexto(suyos)),
                                                    "\n\nLAS OTRAS CARPETAS DE ESTE EVENTO\n" + "\n".join(otras) if otras else "",
                                                    resto[corte:].split("\n\nQUÉ HAY AQUÍ")[0])
            texto += "\n\nQUÉ HAY AQUÍ\n" + "\n".join("  %-24s %s" % x for x in (
                (CATALOGO, "cada archivo con su imagen y todo lo que se sabe de él (se abre con el navegador, sin internet)"),
                (ce.TOMAS, "una fila por archivo: la hora, qué se ve, qué usar y qué recortar (Excel)"),
                (COMPLETO, "cómo reconocer cada archivo aunque cambie de nombre, y todo el análisis en columnas (Excel)"),
                (PROGRAMA, "lo que el programa guarda para no volver a analizar esta carpeta; no hace falta abrirlo"))) + "\n"
            escritos = {ce.RESUMEN: texto, ce.TOMAS: _csv(ce.COLUMNAS, corta),
                        COMPLETO: _csv(columnas, [[f.get(k, "") for k in columnas] for f in larga])}
            try:
                import derivados_voz
                dicho = derivados_voz.texto_del_evento(suyos)
                if dicho:
                    escritos[DICHO] = dicho
            except Exception:
                pass
            destinos = [os.path.join(evento, EN_EVENTO, nombre)] if evento else []
            if b._escribe_material():
                destinos.append(os.path.join(carpeta, CARPETA))
            for d in destinos:
                try:
                    os.makedirs(d, exist_ok=True)
                    n += sum(ce._escribir(os.path.join(d, a), t) for a, t in escritos.items())
                except OSError:
                    pass
            escenas = ce.escena_de(suyos) if _mejora(3099) else {}
            fichas = [dict(zip(("archivo", "hora", "momento", "que", "sirve", "usar", "recortar", "estrellas", "quien", "dura"), c),
                           id=_id(it), escena=escenas.get(id(it)), vertical=not it.get("horizontal", True), todo={k: v for k, v in f.items() if v not in ("", None) and k not in (
                               "archivo", "qué se ve", "estrellas", "quién sale", "tipo")})
                      for it, c, f in zip(sorted(suyos, key=lambda i: str(i.get("hora") or "")), corta, larga)]
            _PENDIENTE[carpeta] = {"destinos": destinos, "nombre": nombre, "evento": del_evento, "fichas": fichas, "items": suyos}
            if b._escribe_material():
                try:
                    p = os.path.join(carpeta, CARPETA, PROGRAMA)
                    n += _gz(os.path.join(p, DEL_EVENTO), del_todo) if del_todo else 0
                    n += _gz(os.path.join(p, IDENTIDAD + ".gz"), [{"id": x["id"], "archivo": x["archivo"], **{
                        k: x["todo"][k] for k in ("nombre de cámara", "hora de la cámara", "dura (s)", "tamaño (bytes)",
                                                  "huella del principio", "huella del final") if k in x["todo"]}} for x in fichas])
                except OSError:
                    pass
        empezar_miniaturas(log)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo poner al día la carpeta METADATOS del material (%s)." % ex)
    return n


def _lo_del_evento(raices):
    """Lo que no es de un archivo sino del evento entero: su nombre, su tipo y su fecha, lo que la persona decidió a mano, la hora
    corregida de cada cámara y en qué video iría cada toma. Con esto, en otra PC o al volver a él, no se decide ni se mide otra vez."""
    out = {"v": 1}
    try:
        import motor
        est = motor.leer_estado()
        out["evento"] = _ce()._DICHO["evento"] or str(est.get("evento") or "")
        out["estado"] = {k: est[k] for k in tuple(motor.DATOS_EVENTO) + ("lugares", "evento_manual") if est.get(k)}
    except Exception:
        pass
    for llave, ruta in (("clasificacion", rutas.CLASIFICACION), ("relojes", os.path.join(rutas.ANALISIS, "relojes.json"))):
        try:
            d = _b()._leer_json(ruta)
            out[llave] = {k: v for k, v in d.items() if k not in ("resumen", "ayuda")}
        except Exception:
            pass
    plan = _b().leer_plan(raices)
    if plan:
        out["plan"] = plan
    return out


def leer_evento(raices):
    """Lo del evento que viaja en METADATOS de esas carpetas (la primera que lo tenga), o {}."""
    for raiz in _b()._fuera_de_datos(raices):
        for d in _visibles(raiz):
            try:
                g = _b()._leer_gz(os.path.join(d, CARPETA, PROGRAMA, DEL_EVENTO))
                if g.get("v") == 1:
                    return g
            except Exception:
                continue
    return {}


def decisiones(raices, log=None):
    """(mejora 3093) Lo decidido a mano en ESTE evento vuelve con él: el programa guarda la clasificación de uno solo, y al armar otro en
    medio las tomas quitadas y los momentos cambiados se perdían. Solo si la que hay es de otra fecha y la suya tiene algo de la persona;
    la que había queda en «.anterior». Y las horas de las cámaras que el programa ya no recuerde."""
    if not (activa() and _mejora(3093)):
        return False
    try:
        b, g = _b(), leer_evento(raices)
        rel, ruta_r = (g.get("relojes") or {}).get("r"), os.path.join(rutas.ANALISIS, "relojes.json")
        if isinstance(rel, dict) and rel:
            try:
                hoy = b._leer_json(ruta_r)
            except Exception:
                hoy = {"v": g["relojes"].get("v"), "r": {}}
            faltan = {k: v for k, v in rel.items() if k not in hoy.get("r", {})}
            if faltan and hoy.get("v") == g["relojes"].get("v"):
                hoy["r"].update(faltan)
                b._guardar_json(ruta_r, hoy)
        suya = g.get("clasificacion") or {}
        if not suya.get("fecha") or not (suya.get("revisado") or any(suya.get(k) for k in A_MANO)):
            return False
        try:
            hay = b._leer_json(rutas.CLASIFICACION)
        except Exception:
            hay = {}
        if hay.get("fecha") == suya["fecha"]:
            return False
        if hay:
            b._reemplazar(rutas.CLASIFICACION, rutas.CLASIFICACION + ".anterior")
        b._guardar_json(rutas.CLASIFICACION, suya)
        if log:
            log("Lo que decidiste a mano en este evento (tomas quitadas, momentos, horas) vuelve con él.")
        return True
    except Exception:
        return False


_PENDIENTE = {}              # {carpeta: lo que hace falta para su catálogo}: lo deja escribir(), lo gasta el hilo de las imágenes


_GUARDADO = {}               # {carpeta: (cuántas tomas, cuántas vio la IA)} ya guardado en este proceso


def guardar_analisis(raiz, suyas, fuentes, dia):
    """(la llama boveda.guardar y poner_al_dia, con las cachés ya leídas) El análisis entero de cada carpeta de `raiz` y su parte de
    las cachés, en METADATOS/PARA EL PROGRAMA; y lo que viaja suelto en «.trailer» (personas, caras, voces)."""
    if not activa():
        return 0
    n, b, por = 0, _b(), {}
    for k, v in suyas.items():
        por.setdefault(os.path.dirname(os.path.abspath(v["ruta"])), {})[k] = v
    # un armado pasa tres veces por el análisis: en las dos primeras (sin metadatos) solo si hay algo nuevo analizado
    try:
        import analizar_material
        previa = bool(analizar_material.SIN_METADATOS.get("si"))
    except Exception:
        previa = False
    for c in list(por):
        va, p = (len(por[c]), b._con_ia(por[c])), os.path.join(c, CARPETA, PROGRAMA, FICHA)
        if previa and _GUARDADO.get(c, va) == va and os.path.isfile(p) and _cuantas(p) == list(va):
            del por[c]
        else:
            _GUARDADO[c] = va
    if not por:
        return 0
    try:
        items = {os.path.normcase(os.path.abspath(i.get("ruta") or "")): i for i in b._leer_json(
            os.path.join(rutas.ANALISIS, "material.json")).get("items") or [] if isinstance(i, dict)}
    except Exception:
        items = {}
    for carpeta, cache in por.items():
        p = os.path.join(carpeta, CARPETA, PROGRAMA)
        try:
            ficha = {"v": 1, "carpeta": carpeta, "cache": cache, "items": {
                k: {q: it[q] for q in DEL_ITEM if q in it} for k, v in cache.items()
                for it in [items.get(os.path.normcase(os.path.abspath(v["ruta"])))] if it}}
            marca = list(_GUARDADO[carpeta]) + [b._firma(json.dumps(ficha, ensure_ascii=False, separators=(",", ":")))]
            if _marca(os.path.join(p, FICHA)) != marca:          # (comprimir es lo que cuesta: solo si cambió algo)
                n += _gz(os.path.join(p, FICHA), ficha)
                b._guardar_json(os.path.join(p, "cuantas.json"), marca)
            n += b._guardar_en_material(carpeta, cache, fuentes, dia, en=os.path.join(p, "boveda"))
            for a in VIAJEROS:
                o, d = os.path.join(raiz, ".trailer", a), os.path.join(p, a + ".gz")
                if os.path.isfile(o) and not (os.path.isfile(d) and os.path.getmtime(d) >= os.path.getmtime(o)):
                    with open(o, "rb") as f:
                        nuevo = _bytes(d, gzip.compress(f.read(), 5, mtime=0))
                    n += nuevo
                    if not nuevo and os.path.getsize(o) > 1 << 20:   # la grande y sin cambios: que no se lea cada vez
                        os.utime(d)
        except OSError:
            continue                                 # solo lectura o lleno: queda «.trailer» o lo del programa
    return n


def _marca(ficha):
    """[tomas, vistas por la IA, firma] de lo guardado en esa carpeta, sin abrir el análisis."""
    try:
        return _b()._leer_json(os.path.join(os.path.dirname(ficha), "cuantas.json")) if os.path.isfile(ficha) else None
    except Exception:
        return None


def _cuantas(ficha):
    return (_marca(ficha) or [])[:2]


# ------------------------------------------------------------------------------------------------- recuperar
def _visibles(raiz, niveles=4):
    """Las carpetas METADATOS que hay en `raiz` y por debajo."""
    out, pila = [], [(raiz, 0)]
    while pila:
        d, k = pila.pop()
        if os.path.isfile(os.path.join(d, CARPETA, PROGRAMA, FICHA)):
            out.append(d)
        try:
            if k < niveles:
                pila += [(e.path, k + 1) for e in os.scandir(d) if e.is_dir(follow_symlinks=False) and not e.name.startswith(".")
                         and e.name != CARPETA]
        except OSError:
            pass
    return out


def devolver(cache, raices, log=None):
    """(mejora 3093) Si a una carpeta de material le falta «.trailer» (lo oculto no se copió), vuelve desde METADATOS: el análisis de
    cada archivo a `cache` (sin pisar nada) y «.trailer» se rehace. Con «.trailer» en su sitio no se abre nada. Devuelve cuántos."""
    n = 0
    if not (activa() and _mejora(3093)):
        return 0
    b = _b()
    for raiz in raices:
        try:
            if os.path.isfile(os.path.join(raiz, ".trailer", "analisis.json")):
                continue
            todo = {}
            for d in _visibles(raiz):
                p = os.path.join(d, CARPETA, PROGRAMA)
                g = b._leer_gz(os.path.join(p, FICHA)).get("cache") or {}
                todo.update(g)
                if not b._escribe_material():
                    continue
                oculta = os.path.join(raiz, ".trailer")
                os.makedirs(oculta, exist_ok=True)
                for a in VIAJEROS:
                    o, z = os.path.join(p, a + ".gz"), os.path.join(oculta, a)
                    if os.path.isfile(o) and not os.path.exists(z):
                        with gzip.open(o, "rb") as f:
                            _bytes(z, f.read())
                if d == raiz and os.path.isdir(os.path.join(p, "boveda")) and not os.path.isdir(os.path.join(oculta, "boveda")):
                    import shutil
                    shutil.copytree(os.path.join(p, "boveda"), os.path.join(oculta, "boveda"))
            if not todo:
                continue
            idx = b._indice(todo)
            for k in ["%s|%d" % (os.path.basename(r), os.path.getsize(r)) for r in b._archivos_de(raiz).values()]:
                v = todo.get(k) or todo.get(b._es_de(k, idx) or "")
                if isinstance(v, dict) and not v.get("error") and not isinstance(cache.get(k), dict):
                    cache[k] = v
                    n += 1
            if b._escribe_material():
                import analizar_material as am
                am._guardar_json(os.path.join(raiz, am.FICHA), {"version": am.VERSION, "cache": todo}, indent=None)
                if os.name == "nt":
                    import ctypes
                    ctypes.windll.kernel32.SetFileAttributesW(os.path.join(raiz, ".trailer"), 2)
        except Exception:
            continue
    if n and log:
        log("Recuperé el análisis de %d archivo%s de la carpeta METADATOS del material: no se vuelven a analizar." % (
            n, "" if n == 1 else "s"))
    return n


def fuentes_de_caches(raiz):
    """Las cachés de METADATOS de `raiz`, si «.trailer/boveda» no está (boveda._fuentes_de_caches)."""
    if not (activa() and _mejora(3093)) or os.path.isdir(os.path.join(raiz, ".trailer", "boveda")):
        return []
    return [os.path.join(d, CARPETA, PROGRAMA, "boveda") for d in _visibles(raiz)]


# ------------------------------------------------------------------------------------------------- las imágenes y el catálogo
def _miniatura(it):
    """La imagen de un archivo, derecha y chica (WebP en base64), o "" si no se deja."""
    from PIL import Image, ImageOps
    ruta = it["ruta"]
    if it.get("tipo") == "foto":
        im = Image.open(ruta)
        im.draft("RGB", (LADO * 2, LADO * 2))
        im = ImageOps.exif_transpose(im)
    else:
        dur = float(it.get("dur") or 0.0)
        t = (it.get("der") or {}).get("mejor_s")
        t = min(max(0.0, float(t if isinstance(t, (int, float)) else dur / 2.0)), max(0.0, dur - 0.2))
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.2f" % t, "-i", ruta, "-frames:v", "1", "-vf",
                            "scale=%d:%d:force_original_aspect_ratio=decrease" % (LADO * 2, LADO * 2), "-f", "image2pipe", "-c:v", "mjpeg",
                            "-q:v", "4", "-"], capture_output=True, timeout=40,
                           creationflags=rutas.SIN_VENTANA | (0x4000 if os.name == "nt" else 0))
        im = Image.open(io.BytesIO(r.stdout))
        if int(it.get("girar") or 0) % 360:
            im = im.rotate(-int(it["girar"]), expand=True)
    im = im.convert("RGB")
    im.thumbnail((LADO, LADO))
    f = io.BytesIO()
    im.save(f, "WEBP", quality=CALIDAD, method=4)
    return base64.b64encode(f.getvalue()).decode("ascii")


def _leer_min(d):
    try:
        with gzip.open(os.path.join(d, PROGRAMA, MINIATURAS), "rb") as f:
            m = json.loads(f.read().decode("utf-8"))
        return m if isinstance(m, dict) else {}
    except Exception:
        return {}


def empezar_miniaturas(log=None):
    """Las imágenes que falten y los catálogos, en un hilo de fondo mientras el armado sigue."""
    if not (_mejora(3094) and _PENDIENTE) or (_HILO["h"] and _HILO["h"].is_alive()):
        return None
    _HILO["h"] = threading.Thread(target=_miniaturas, args=(log,), daemon=True, name="miniaturas_material")
    _HILO["h"].start()
    return _HILO["h"]


def esperar(segundos=5.0):
    if _HILO["h"]:
        _HILO["h"].join(segundos)


def _miniaturas(log):
    t0, hechas = time.time(), 0
    try:
        import rendimiento
        rendimiento.bajar_hilo()
        hilos = 1 if rendimiento.liviano() else HILOS
    except Exception:
        hilos = 1
    while _PENDIENTE:
        carpeta, p = _PENDIENTE.popitem()
        try:
            donde = next((d for d in reversed(p["destinos"]) if os.path.isdir(d)), None)
            if not donde:
                continue
            tengo = _leer_min(donde)
            ids = [_id(i) for i in p["items"]]
            faltan = [(k, i) for k, i in zip(ids, p["items"]) if k not in tengo]

            def una(x):
                rutas.revisar_parada()
                try:
                    return x[0], _miniatura(x[1])
                except rutas.Detenido:
                    raise
                except Exception:
                    return x[0], ""                  # roto o ilegible: su ficha va sin imagen
            from concurrent.futures import ThreadPoolExecutor
            for j in range(0, len(faltan), 100):     # de cien en cien: si el armado se corta, lo hecho queda
                with ThreadPoolExecutor(hilos) as ex:
                    tengo.update(ex.map(una, faltan[j:j + 100]))
                hechas += len(faltan[j:j + 100])
                _gz(os.path.join(donde, PROGRAMA, MINIATURAS), tengo)
            vivos = set(ids)
            pagina = catalogo(p, {k: v for k, v in tengo.items() if k in vivos}).encode("utf-8")
            for d in p["destinos"]:
                if os.path.isdir(d):
                    _bytes(os.path.join(d, CATALOGO), pagina)
        except rutas.Detenido:
            return
        except Exception:
            continue
    if log and hechas:
        log("Catálogo del material con %d imágenes nuevas, en %.0f s de fondo (%s, en «%s» de cada carpeta)." % (
            hechas, time.time() - t0, CATALOGO, CARPETA))


ESTILO = """:root{--f:#fff;--t:#1d1d1f;--g:#6e6e73;--l:#e6e6ea;--c:#f5f5f7;--a:#0b7a4b;--r:#b3261e}
@media(prefers-color-scheme:dark){:root{--f:#111113;--t:#f2f2f4;--g:#a1a1a8;--l:#2a2a2f;--c:#1b1b1f;--a:#5fd39b;--r:#ff8a80}}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:76px}
body{margin:0;background:var(--f);color:var(--t);font:15px/1.4 "Segoe UI",system-ui,-apple-system,sans-serif}
header{padding:36px 32px 18px}h1{margin:0;font-size:28px;font-weight:600}header p{margin:6px 0 0;color:var(--g)}
nav{position:sticky;top:0;background:var(--f);padding:12px 32px;border-bottom:1px solid var(--l);display:flex;gap:8px;flex-wrap:wrap;z-index:2}
nav button,nav input{font:inherit;color:inherit;background:var(--c);border:1px solid transparent;border-radius:8px;padding:7px 14px}
nav button{cursor:pointer}nav button[aria-pressed=true]{border-color:var(--t)}nav input{flex:1;min-width:180px}
.e{display:flex;gap:10px;overflow-x:auto;padding:4px 32px 18px}.e a{flex:none;width:132px;color:inherit;text-decoration:none;font-size:13px;line-height:1.3}
.e img{display:block;width:132px;height:88px;object-fit:cover;border-radius:8px;background:var(--c);margin-bottom:6px}.e span{color:var(--g)}
section{padding:26px 32px 6px}h2{font-size:20px;font-weight:600;margin:0 0 14px}h2 span{color:var(--g);font-weight:400;font-size:15px;margin-left:8px}
.r{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:20px 18px}
article{min-width:0}.i{position:relative;aspect-ratio:3/2;background:var(--c);border-radius:8px;overflow:hidden;display:flex;align-items:center;justify-content:center;color:var(--g)}
.i img{width:100%;height:100%;object-fit:cover}.v img{object-fit:contain}.i b{position:absolute;right:8px;bottom:8px;background:#000b;color:#fff;font-size:12px;font-weight:400;border-radius:5px;padding:1px 6px}
h3{font-size:15px;font-weight:600;margin:9px 0 2px;overflow-wrap:anywhere}.n .i img{opacity:.4}
.d{color:var(--g);font-size:13px;overflow-wrap:anywhere}.si{color:var(--a)}.no{color:var(--r)}details{margin-top:3px;font-size:13px}
summary{cursor:pointer;color:var(--g)}dl{margin:8px 0 0}dt{color:var(--g);margin-top:7px}dd{margin:0;overflow-wrap:anywhere}[hidden]{display:none}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""
GUION = """const q=document.querySelector('input'),b=[...document.querySelectorAll('nav button')],a=[...document.querySelectorAll('article')],s=[...document.querySelectorAll('section')];
document.querySelectorAll('.e img').forEach(i=>{const o=document.getElementById(i.dataset.de);if(o)i.src=o.querySelector('img').src});
let m='';const f=()=>{const t=q.value.toLowerCase();a.forEach(e=>e.hidden=!((!m||(m==='*'?e.dataset.b==='1':e.dataset.m===m))&&(!t||e.textContent.toLowerCase().includes(t))));
s.forEach(x=>x.hidden=!x.querySelector('article:not([hidden])'))};
q.oninput=f;b.forEach(x=>x.onclick=()=>{m=x.dataset.m;b.forEach(y=>y.setAttribute('aria-pressed',y===x));f()})"""


def _ficha(k, x, im):
    """Una ficha: la imagen (con lo que dura), la frase, la hora y sus estrellas. Lo que no sirve va apagado y dice por qué."""
    e = html.escape
    corto = re.match(r"(?:VIDEO (?:HORIZONTAL|VERTICAL)|DRON|FOTO) \d+|.*", x["archivo"]).group(0).replace("VIDEO ", "")
    si, estrellas = x["sirve"] == "sí", int(x["estrellas"]) if str(x["estrellas"]).isdigit() else 0
    linea = '<div class="d no">no sirve: %s</div>' % e(x["sirve"][4:]) if not si else \
        '<div class="d si">usar %s</div>' % e(x["usar"]) if x["usar"] else ""
    return '<article id="a%d" data-m="%s" data-b="%d"%s><div class="i%s">%s%s</div><h3>%s</h3><div class="d">%s%s · %s</div>%s' \
           '<details><summary>Más</summary><dl><dt>archivo</dt><dd>%s</dd>%s%s</dl></details></article>' % (
               k, e(x["momento"]), si and estrellas >= 4, "" if si else ' class="n"', " v" if x.get("vertical") else "",
               '<img alt="" loading="lazy" src="data:image/webp;base64,%s">' % im if im else "sin imagen",
               "<b>%s</b>" % e(x["dura"]) if x["dura"] else "", e(x["que"]), e(x["hora"]), " · " + "★" * estrellas if estrellas else "",
               e(corto.capitalize()), linea, e(x["archivo"]), "<dt>recortar</dt><dd>%s</dd>" % e(x["recortar"]) if x["recortar"] else "",
               "".join("<dt>%s</dt><dd>%s</dd>" % (e(str(c).lower()), e(str(v))) for c, v in x["todo"].items()))


def catalogo(p, imagenes):
    """La página de una carpeta: el día por escenas, con su portada para saltar a ella, y una ficha por archivo con su imagen; se
    filtra por momento o por lo mejor, y se busca por cualquier palabra."""
    e, partes, escenas = html.escape, [], []
    orden = sorted(range(len(p["fichas"])), key=lambda k: (p["fichas"][k].get("escena") or (0, ""))[0])       # dentro, por hora
    for k in orden:
        x = p["fichas"][k]
        nombre = (x.get("escena") or (0, x["momento"] or "Sin momento"))[1]
        if not escenas or escenas[-1]["nombre"] != nombre:
            escenas.append({"nombre": nombre, "hora": x["hora"], "k": []})
        escenas[-1]["k"].append(k)
    for n, s in enumerate(escenas):
        fichas = [_ficha(k, p["fichas"][k], imagenes.get(p["fichas"][k]["id"])) for k in s["k"]]
        partes.append('<section id="s%d"><h2>%s<span>%s · %d</span></h2><div class="r">%s</div></section>' % (
            n, e(s["nombre"]), e(s["hora"]), len(fichas), "\n".join(fichas)))
        con = [k for k in s["k"] if imagenes.get(p["fichas"][k]["id"])] or s["k"]
        s["portada"] = max(con, key=lambda k: (p["fichas"][k]["sirve"] == "sí", int(p["fichas"][k]["estrellas"] or 0)
                                               if str(p["fichas"][k]["estrellas"]).isdigit() else 0))
    momentos = [m for m in ("Maquillaje", "Ceremonia", "Fiesta") if any(x["momento"] == m for x in p["fichas"])]
    botones = "".join('<button data-m="%s" aria-pressed="%s">%s</button>' % (m, "false" if m else "true", t) for m, t in
                      [("", "Todo")] + [(m, m) for m in momentos] + [("*", "★ Lo mejor")])
    indice = '<div class="e">%s</div>' % "".join(
        '<a href="#s%d"><img alt="" data-de="a%d">%s<br><span>%s</span></a>' % (n, s["portada"], e(s["nombre"]), e(s["hora"]))
        for n, s in enumerate(escenas)) if len(escenas) > 2 else ""
    cuerpo = '<header><h1>%s</h1><p>%s · %s</p></header>%s<nav>%s<input type="search" placeholder="Buscar" aria-label="Buscar"></nav><main>%s</main>' % (
        e(p["nombre"]), e(p["evento"]), _ce()._n(len(p["fichas"]), "archivo", "archivos"), indice, botones, "\n".join(partes))
    return ('<!DOCTYPE html>\n<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>%s</title><style>%s</style></head><body>%s<script>%s</script></body></html>\n' % (e(p["nombre"]), ESTILO, cuerpo, GUION))

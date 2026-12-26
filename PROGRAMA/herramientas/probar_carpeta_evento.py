# -*- coding: utf-8 -*-
"""probar_carpeta_evento.py - (25-dic, mejoras 3088 a 3090) Una carpeta de metadatos por evento: con material de mentira y unos datos
aparte (nada del equipo se lee ni se escribe), que la carpeta siga al evento, que lo repetido se una y que no se pierda nada.

    python PROGRAMA/herramientas/probar_carpeta_evento.py        (~3 s; sale con 1 si algo falla)
"""
import json
import os
import shutil
import sys
import tempfile

ZONA = tempfile.mkdtemp(prefix="carpeta_evento_")
os.environ.update(TRAILER_DATOS=os.path.join(ZONA, "datos"), TRAILER_LIBERAR="0", TRAILER_AVISOS="0", TRAILER_BOVEDA_COPIA="")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402
import boveda  # noqa: E402
import carpeta_evento as ce  # noqa: E402

fallos = []


def ver(que, bien, detalle=""):
    print("  %s %s%s" % ("bien " if bien else "MAL  ", que, "" if bien else "  -> %s" % (detalle,)))
    if not bien:
        fallos.append(que)


def material(carpeta, dia, n, camara="C%04d.MP4", dur=10.0):
    """n videos de mentira en `carpeta`, con su análisis ya hecho: {«nombre|tamaño»: lo analizado}."""
    os.makedirs(carpeta, exist_ok=True)
    cache = {}
    for k in range(n):
        r = os.path.join(carpeta, camara % k)
        with open(r, "wb") as f:
            f.write(os.urandom(64) * (2100 + k))
        cache["%s|%d" % (os.path.basename(r), os.path.getsize(r))] = {
            "ruta": r, "nombre": os.path.basename(r), "nombre_original": camara % k, "tipo": "video", "v": 9, "dur": dur + k / 10.0,
            "hora": "%sT%02d:%02d:07" % (dia, 10 + k // 60, k % 60), "ia": {"v": 3, "escena": "toma %d" % k}}
    return cache


def guardar(cache, raices, nombre):
    """Un análisis en un proceso nuevo (nada recordado de antes)."""
    ce._MIA.clear()
    ce._IDENT.clear()
    ce.poner_evento(nombre)
    return boveda.guardar(cache, raices)


def eventos():
    return sorted(os.path.basename(c) for c in ce.carpetas())


def lee(evento):
    return boveda._leer_gz(os.path.join(ce.dentro(os.path.join(ce.base(), evento)), "analisis.json.gz"))["cache"]


def todo(donde):
    """{ruta relativa: contenido} para saber que no se borró nada."""
    return {f for _r, _d, fs in os.walk(donde) for f in fs}


try:
    os.makedirs(rutas.ANALISIS, exist_ok=True)
    print("Un evento y sus cambios")
    m1 = os.path.join(ZONA, "Nueva carpeta")
    a = material(os.path.join(m1, "VIDEO"), "2026-11-14", 40)
    guardar(a, [os.path.join(m1, "VIDEO")], "BODA 2026-11-14")
    ver("un evento nuevo, su carpeta", eventos() == ["BODA 2026-11-14"], eventos())
    guardar(a, [os.path.join(m1, "VIDEO")], "BODA 2026-12-14")
    ver("cambia la fecha: la misma carpeta, con el nombre de hoy", eventos() == ["BODA 2026-12-14"], eventos())
    m2 = os.path.join(ZONA, "BODA DE ANA")
    os.rename(m1, m2)
    b = {k: dict(v, ruta=v["ruta"].replace(m1, m2)) for k, v in a.items()}
    guardar(b, [os.path.join(m2, "VIDEO")], "BODA 2026-12-14")
    ver("se mueve la carpeta del material: la misma", eventos() == ["BODA 2026-12-14"], eventos())
    parte = dict(list(b.items())[:6])
    guardar(parte, [os.path.join(m2, "VIDEO")], "BODA 2026-12-14")
    ver("se suelta solo una parte: la misma y sin perder lo demás", eventos() == ["BODA 2026-12-14"] and len(
        lee("BODA 2026-12-14")) == 40, (eventos(), len(lee("BODA 2026-12-14"))))
    guardar(b, [os.path.join(m2, "VIDEO")], "")
    ver("aún sin nombre: conserva el suyo", eventos() == ["BODA 2026-12-14"], eventos())
    ver("los nombres de antes quedan anotados", ce._estado(ce.carpetas()[0]).get("nombres") == ["BODA 2026-11-14"],
        ce._estado(ce.carpetas()[0]))

    print("Otro evento")
    m3 = os.path.join(ZONA, "OTRA")
    c = material(m3, "2026-10-03", 25, "C%04d.MP4", 30.0)              # los mismos nombres de cámara
    guardar(c, [m3], "BODA 2026-12-14")
    ver("el mismo día y nombre no es el mismo evento", eventos() == ["BODA 2026-12-14", "BODA 2026-12-14 (2)"], eventos())
    guardar(c, [m3], "XV 2026-10-03")
    ver("y al ponerle el suyo, se queda con él", eventos() == ["BODA 2026-12-14", "XV 2026-10-03"], eventos())
    ce._MIA.clear()
    ver("la encuentra sin analizar, por la ruta y los archivos", os.path.basename(ce.de([m3]) or "") == "XV 2026-10-03", ce.de([m3]))
    shutil.rmtree(m3)
    material(m3, "2026-09-01", 8, "OTRO%03d.MP4")
    ce._MIA.clear()
    ver("la misma ruta con otro material no es ese evento", ce.de([m3]) is None, ce.de([m3]))

    print("Lo que ya había, repetido y con la forma de antes")
    shutil.rmtree(ce.base())
    os.environ["TRAILER_MEJORA_3088"] = os.environ["TRAILER_MEJORA_3089"] = "0"
    for nombre, cache, raiz in (("BODA DE ANA", b, m2), ("BODA 2026-11-14", b, m2), ("BODA DE ANA - VIDEO", dict(list(b.items())[:15]), m2)):
        boveda.nombre_evento = lambda raices=(), n=nombre: n
        boveda.guardar(cache, [os.path.join(raiz, "VIDEO")], en_material=False)
        boveda._guardar_json(os.path.join(ce.base(), nombre, "plantillas", nombre + ".json"), {"v": 1, "plantilla": nombre, "guardada": "1"})
    antes = todo(ce.base())
    del os.environ["TRAILER_MEJORA_3088"], os.environ["TRAILER_MEJORA_3089"]
    ver("(antes: una por nombre)", len(ce.carpetas()) == 3, eventos())
    guardar(b, [os.path.join(m2, "VIDEO")], "BODA 2026-12-14")
    ver("quedan en una", eventos() == ["BODA 2026-12-14"], eventos())
    d = os.path.join(ce.base(), ce.ANTERIORES)
    ver("las repetidas, enteras en ANTERIORES", len([x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x))]) == 2, os.listdir(d))
    ver("no se perdió ningún archivo", antes <= todo(ce.base()), antes - todo(ce.base()))
    ver("las plantillas de las tres, juntas", len(os.listdir(os.path.join(ce.dentro(ce.carpetas()[0]), "plantillas"))) == 3)
    ver("lo del programa, aparte", os.listdir(ce.carpetas()[0]) == [ce.DENTRO] or ce.RESUMEN in os.listdir(ce.carpetas()[0]))

    print("Recuperar")
    vacio = {}
    claves = list(b)
    n, _c = boveda.recuperar(vacio, claves, [os.path.join(m2, "VIDEO")])
    ver("el análisis vuelve de la carpeta nueva", n == 40, n)
    json.dump({"v": 1, "tomas": {boveda._ident(v): {"ve": {"0": [8]}} for v in list(b.values())[:3]}},
              open(os.path.join(rutas.ANALISIS, "vuelo_dron.json"), "w", encoding="utf-8"))
    guardar(b, [os.path.join(m2, "VIDEO")], "BODA 2026-12-14")
    os.remove(os.path.join(rutas.ANALISIS, "vuelo_dron.json"))
    boveda._NADA_QUE_TRAER.clear()
    boveda.recuperar(dict(b), claves, [os.path.join(m2, "VIDEO")])
    r = os.path.join(rutas.ANALISIS, "vuelo_dron.json")
    ver("lo que la IA miró del dron vuelve del material", os.path.isfile(r) and len(boveda._leer_json(r)["tomas"]) == 3)
finally:
    shutil.rmtree(ZONA, ignore_errors=True)
print("TODO BIEN" if not fallos else "FALLAN %d: %s" % (len(fallos), "; ".join(fallos)))
sys.exit(1 if fallos else 0)

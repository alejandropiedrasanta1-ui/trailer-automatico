# -*- coding: utf-8 -*-
"""Revisa con la IA grande, cada medio segundo, lo que puede ir en cámara lenta en un evento YA analizado (mejora 2313,
analisis/revision_lenta.py). El análisis lo hace solo con el material nuevo; esto es para el que se analizó antes.

    python PROGRAMA/herramientas/revisar_lentos.py            -> cuántos cuadros revisaría (no pregunta nada)
    python PROGRAMA/herramientas/revisar_lentos.py --hacer    -> los revisa y lo guarda en DATOS/analisis/material.json
        --solo 086,085   solo esas tomas (por el número del nombre)
        --otra-vez       también las ya revisadas
        --afinar         solo afinar los bordes de lo que cruza en las ya revisadas sin afinar

Necesita la tarjeta libre (Gemma 4 12B): no correrlo con un armado en marcha. ~0,6 s por cuadro."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402, F401  (pone el código en sys.path)


def main(argv):
    import analizar_material as am
    import revision_lenta as rl
    hacer, otra = "--hacer" in argv, "--otra-vez" in argv
    solo = []
    if "--solo" in argv:
        solo = [x.strip() for x in argv[argv.index("--solo") + 1].split(",") if x.strip()]
    ruta = am._cache_ruta()
    j = am._leer_json(ruta)
    cache, items = j.get("cache") or {}, j.get("items") or []
    por_ruta = {it.get("ruta"): it for it in items if isinstance(it, dict)}

    def elegida(d):
        nombre = os.path.basename(str(d.get("ruta") or ""))
        return not solo or any((" %s " % n) in nombre for n in solo)
    if "--afinar" in argv:                       # solo los bordes de lo ya revisado (versiones de prueba sin afinar)
        import vision_ia
        listas = [d for d in cache.values() if isinstance(d, dict) and elegida(d)
                  and int(((d.get("ia") or {}).get("limpio") or {}).get("v") or 0) >= rl.LIMPIO_V
                  and not d["ia"]["limpio"].get("afinado")]
        print("%d tomas por afinar." % len(listas))
        if not hacer or not listas or not vision_ia.modelo(print) or not vision_ia.grande():
            return 0
        for d in listas:
            d["ia"]["limpio"] = rl.afinar(d["ruta"], d["ia"]["limpio"])
            it = por_ruta.get(d.get("ruta"))
            if it is not None:
                it.setdefault("ia", {})["limpio"] = d["ia"]["limpio"]
        am._guardar_json(ruta, j, indent=am._sangria())
        print("Afinadas %d tomas." % len(listas))
        return 0
    tomas = [d for d in cache.values() if isinstance(d, dict) and rl.se_mira(d) and elegida(d)
             and (otra or not isinstance((d.get("ia") or {}).get("limpio"), dict)
                  or rl.pendiente(d))]
    cuadros = sum((b - a + 1) for d in tomas for a, b in rl.tramos_firmes(d))
    print("%d tomas, %d cuadros por revisar (~%.0f min a 0,6 s)." % (len(tomas), cuadros, cuadros * 0.6 / 60))
    if not hacer or not tomas:
        return 0
    for d in tomas:
        d.setdefault("ia", {})["limpio"] = {"v": 0}
    guardado = [time.time()]

    def guardar(forzar=False):
        if not forzar and time.time() - guardado[0] < 60:
            return
        guardado[0] = time.time()
        for d in tomas:                          # la lista organizada lleva su copia de cada toma
            it = por_ruta.get(d.get("ruta"))
            if it is not None and isinstance((d.get("ia") or {}).get("limpio"), dict):
                it.setdefault("ia", {})["limpio"] = d["ia"]["limpio"]
        am._guardar_json(ruta, j, indent=am._sangria())
    n = rl.revisar(tomas, print, al_toma=lambda d: guardar())
    guardar(True)
    print("Revisadas %d de %d tomas; guardado en %s." % (n, len(tomas), ruta))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

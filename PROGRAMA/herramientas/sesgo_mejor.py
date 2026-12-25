# -*- coding: utf-8 -*-
"""
sesgo_mejor.py - (15-dic, mejora 1585 de las 1000) ¿La IA grande elige el «mejor instante» de cada toma por lo que ve o
por el LUGAR de la imagen en la pregunta? Solo lee datos/analisis/material.json: en cada detalle de la 12B (ia «detalle»:
«cuadros» [[segundo, estado]...] y «mejor_s») busca qué imagen eligió y cuenta cuántas veces fue la 1.ª, la 2.ª, una del
medio, la penúltima o la última, contra lo que daría el azar (1/n cada una). Si la primera o la última salen mucho más
que su parte, hay sesgo de posición (corregirlo: barajar el orden o escribir el número en cada imagen).

    python PROGRAMA/herramientas/sesgo_mejor.py          (con TRAILER_DATOS=<carpeta>, el análisis de otros datos)
"""
import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402

LUGARES = ("1.ª", "2.ª", "medio", "penúltima", "última")


def lugar(k, n):
    """El lugar de la imagen k (0..n-1) de n: 1.ª, 2.ª, medio, penúltima o última."""
    if k == 0:
        return "1.ª"
    if k == n - 1:
        return "última"
    if k == 1:
        return "2.ª"
    if k == n - 2:
        return "penúltima"
    return "medio"


def main():
    with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
        items = json.load(f).get("items") or []
    real = dict.fromkeys(LUGARES, 0)
    azar = dict.fromkeys(LUGARES, 0.0)
    con_clave = dict.fromkeys(LUGARES, 0)
    total = 0
    for it in items:
        de = (it.get("ia") or {}).get("detalle") or {}
        cuadros, m = de.get("cuadros") or [], de.get("mejor_s")
        if m is None or len(cuadros) < 5:
            continue
        n = len(cuadros)
        k = min(range(n), key=lambda i: abs(float(cuadros[i][0]) - float(m)))
        total += 1
        real[lugar(k, n)] += 1
        if de.get("clave") not in (None, "", "ninguno"):
            con_clave[lugar(k, n)] += 1
        for i in range(n):
            azar[lugar(i, n)] += 1.0 / n
    if not total:
        print("Ningún detalle de la IA grande con «mejor» en este análisis.")
        return
    print("%d tomas con «mejor» de la 12B (detalles de 5 o más imágenes)" % total)
    print("%-10s %6s %8s %8s %12s" % ("imagen", "veces", "real %", "azar %", "con clave"))
    for g in LUGARES:
        print("%-10s %6d %7.0f%% %7.0f%% %12d" % (g, real[g], 100.0 * real[g] / total, 100.0 * azar[g] / total,
                                                  con_clave[g]))
    puntas = real["1.ª"] + real["última"]
    esperado = azar["1.ª"] + azar["última"]
    print("En las puntas (1.ª o última): %d contra %.0f por azar (%.1f veces)%s" % (
        puntas, esperado, puntas / max(esperado, 1e-9),
        ": HAY SESGO de posición" if puntas > 1.5 * esperado and puntas >= 5 else ": sin sesgo claro"))


if __name__ == "__main__":
    main()

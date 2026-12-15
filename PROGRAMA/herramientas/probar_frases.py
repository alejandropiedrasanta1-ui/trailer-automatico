# -*- coding: utf-8 -*-
"""
probar_frases.py - (15-dic, mejora 1582 de las 1000: «prueba de las frases de CLIP») Antes de cambiar ia_tomas.FRASES, qué
pasaría con los momentos clave de un evento YA analizado, con las huellas de CLIP guardadas (segundos, sin volver a mirar
ningún video). Es lo que se hizo a mano el 14-dic: «niños» marcaba 388 archivos, «velo» se comía al «lazo» (586 -> 355) y
«agua» le quitaba la bendición a la boda (167 -> 123); con softmax entre todas las frases, una frase nueva le roba a otra.

    python PROGRAMA/herramientas/probar_frases.py                       lo guardado contra las frases de hoy
    python PROGRAMA/herramientas/probar_frases.py --agregar "velo=a photo of a bride with a veil" [--agregar ...]
    python PROGRAMA/herramientas/probar_frases.py --quitar liga [--tope 10] [--minimo 3] [--hoja velo]
    python PROGRAMA/herramientas/probar_frases.py --modo uno [--umbral 0.9]      cada clave contra el fondo (mejora 27)
    --ia CARPETA   dónde están los modelos (DATOS/ia del programa instalado) si TRAILER_DATOS apunta a otros datos

«etiqueta=frase» con una etiqueta que ya está = otra manera de decir esa clave (se promedian sus huellas, mejora 28);
«=frase» = una frase más del fondo (no marca nada); «-etiqueta=frase» = una negativa solo de esa clave (en --modo uno).
Cuenta, por clave, los archivos y los cuadros que la marcan (mismo umbral que ia_tomas.claves_de) y en qué momento del día
caen (M/I/F). Si una clave que ya estaba cambia más del --tope % de sus archivos (y al menos --minimo), NO PASA (código 1).
--hoja ETIQUETA deja probar_frases_<etiqueta>.json con los cuadros nuevos de esa clave: hoja_claves.py lista lo dibuja.
"""
import os
import sys
import json
import argparse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402

MOMENTOS = ("MAQUILLAJE", "IGLESIA", "FIESTA")


def leer_frases(lista):
    """["etiqueta=frase", "=frase", "-etiqueta=frase"] -> [(etiqueta o None o "-etiqueta", frase)]."""
    out = []
    for s in lista:
        if "=" in s:
            et, f = s.split("=", 1)
            out.append((et.strip() or None, f.strip()))
    return out


def textos(frases, it_):
    """(etiquetas, huellas de texto): las frases con la MISMA etiqueta se promedian (mejora 28); las del fondo (None) y
    las negativas propias («-clave»), cada una sola."""
    import numpy as np
    r = it_._pedir({"textos": [f for _, f in frases]})
    if not r:
        sys.exit("CLIP no contestó")
    ets, filas, donde = [], [], {}
    for (et, _f), x in zip(frases, it_._vectores(r["emb"])):
        if et and not et.startswith("-") and et in donde:
            filas[donde[et]].append(x)
            continue
        if et and not et.startswith("-"):
            donde[et] = len(ets)
        ets.append(et)
        filas.append([x])
    m = [np.mean(f, axis=0) for f in filas]
    return ets, np.stack([x / np.linalg.norm(x) for x in m])


def contar(items, hs_todas, frases, it_, modo="softmax", umbral=None):
    """{clave: {ruta: [(t, p)]}} con estas frases. softmax = como ia_tomas.claves_de hoy (una clave por cuadro, la más
    probable entre TODAS las frases); uno = cada clave contra el fondo (las frases sin etiqueta y sus negativas propias),
    varias claves por cuadro."""
    import numpy as np
    ets, txt = textos(frases, it_)
    claves = [k for k, et in enumerate(ets) if et and not et.startswith("-")]
    fondo = [k for k, et in enumerate(ets) if et is None]
    propias = {k: [j for j, e in enumerate(ets) if e == "-" + ets[k]] for k in claves}
    out = {}
    for d in items:
        try:
            h = hs_todas.get(it_._clave(d["ruta"]))
        except OSError:
            h = None
        if h is None or not len(h[0]):
            continue
        s = np.asarray(h[1], np.float32) @ txt.T
        if modo == "softmax":
            pr = it_._suave(s)
            for j, t in enumerate(h[0]):
                k = int(np.argmax(pr[j]))
                et = ets[k]
                if et and not et.startswith("-") and pr[j, k] >= (umbral or max(it_.CLAVE_MIN,
                                                                                it_.CLAVE_MIN_POR.get(et, 0.0))):
                    out.setdefault(et, {}).setdefault(d["ruta"], []).append((float(t), round(float(pr[j, k]), 2)))
            continue
        for k in claves:
            p = it_._suave(s[:, [k] + fondo + propias[k]])[:, 0]
            u = umbral or max(it_.CLAVE_MIN, it_.CLAVE_MIN_POR.get(ets[k], 0.0))
            for j, t in enumerate(h[0]):
                if p[j] >= u:
                    out.setdefault(ets[k], {}).setdefault(d["ruta"], []).append((float(t), round(float(p[j]), 2)))
    return out


def guardado(items):
    out = {}
    for d in items:
        ia = d.get("ia_tomas") or {}
        for x in list(ia.get("clave") or []) + list(ia.get("clave_fuera") or []):
            if len(x) > 2 and (len(x) < 4 or x[3] != "x-clip"):
                out.setdefault(x[1], {}).setdefault(d["ruta"], []).append((float(x[0] or 0.0), float(x[2])))
    return out


def tabla(antes, despues, items, tope=10.0, minimo=3, viejas=True):
    """(líneas, claves que NO PASAN). viejas=False: no se juzga (lo guardado contra hoy)."""
    momento = {d["ruta"]: d.get("momento") for d in items}

    def por_momento(k, cual):
        return "/".join(str(sum(1 for r in cual.get(k, {}) if momento.get(r) == m)) for m in MOMENTOS)
    lineas = ["%-14s %9s %9s %8s %9s %9s  %-9s %-9s" % ("clave", "arch.antes", "arch.desp", "cambio", "cuad.antes",
                                                       "cuad.desp", "M/I/F ant", "M/I/F des")]
    falla = []
    for k in sorted(set(antes) | set(despues), key=lambda k: -len(antes.get(k, {}))):
        na, nd = len(antes.get(k, {})), len(despues.get(k, {}))
        ca = sum(len(v) for v in antes.get(k, {}).values())
        cd = sum(len(v) for v in despues.get(k, {}).values())
        pc = (100.0 * (nd - na) / na) if na else 0.0
        mal = viejas and na and abs(nd - na) >= minimo and abs(pc) > tope
        if mal:
            falla.append(k)
        lineas.append("%-14s %9d %9d %8s %9d %9d  %-9s %-9s%s" % (
            k, na, nd, "nueva" if not na and nd else "%+.0f %%" % pc, ca, cd, por_momento(k, antes),
            por_momento(k, despues), "  <- NO PASA" if mal else ""))
    return lineas, falla


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agregar", action="append", default=[], help='"etiqueta=frase en inglés"')
    ap.add_argument("--quitar", action="append", default=[])
    ap.add_argument("--modo", choices=("softmax", "uno"), default="softmax")
    ap.add_argument("--umbral", type=float, default=0.0)
    ap.add_argument("--tope", type=float, default=10.0)
    ap.add_argument("--minimo", type=int, default=3)
    ap.add_argument("--hoja", default="")
    ap.add_argument("--ia", default="")
    a = ap.parse_args()
    if a.ia:
        import ia_propia
        ia_propia.CARPETA = a.ia
    import ia_tomas as it_
    with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
        items = [d for d in json.load(f).get("items") or [] if d.get("ruta")]
    hoy = list(it_.FRASES)
    nuevas = [x for x in hoy if x[0] not in a.quitar] + leer_frases(a.agregar)
    cambia = nuevas != hoy or a.modo != "softmax" or a.umbral
    if not it_._arrancar(print):
        sys.exit("CLIP no arrancó (¿--ia?)")
    try:
        hs_todas = it_.leer_huellas()
        base = contar(items, hs_todas, hoy, it_)
        otra = contar(items, hs_todas, nuevas, it_, a.modo, a.umbral or None) if cambia else None
    finally:
        it_.apagar()
    antes = guardado(items) if otra is None else base
    despues = base if otra is None else otra
    print("%d archivos, %d con huella. %s" % (len(items), sum(1 for d in items if hs_todas.get(it_._clave(d["ruta"]))),
                                             "Lo guardado contra las frases de hoy:" if otra is None else
                                             "Hoy contra lo cambiado (%s%s):" % (a.modo, " %.2f" % a.umbral
                                                                                 if a.umbral else "")))
    lineas, falla = tabla(antes, despues, items, a.tope, a.minimo, otra is not None)
    print("\n".join(lineas))
    if a.hoja:
        viejos = {(r, round(t, 1)) for r, v in antes.get(a.hoja, {}).items() for t, _p in v}
        lista = [[r, t, "%s %.2f" % (a.hoja, p)] for r, v in despues.get(a.hoja, {}).items() for t, p in v
                 if (r, round(t, 1)) not in viejos]
        with open("probar_frases_%s.json" % a.hoja, "w", encoding="utf-8") as f:
            json.dump(lista, f, ensure_ascii=False)
        print("%d cuadros nuevos de «%s» en probar_frases_%s.json" % (len(lista), a.hoja, a.hoja))
    if falla:
        print("NO PASA: cambian más del %.0f %% %s" % (a.tope, ", ".join(falla)))
        sys.exit(1)
    if otra is not None:
        print("PASA: ninguna clave de antes cambia más del %.0f %%." % a.tope)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
comparar_tiempos.py - (15-dic, mejora 192 de las de rendimiento) ¿Una versión salió más lenta o más rápida que otra EN
ESTE EQUIPO? Lee tiempos_historial.json (motor._historial_tiempos: cada trabajo que termina bien, con su versión, su
equipo y las mejoras apagadas) y compara etapa por etapa.

Cada trabajo es distinto (1 min o 30 min, 40 o 800 archivos), así que no se comparan segundos sueltos: se compara
real / estimado (el estimado ya crece con el trabajo: motor.estimar_partes sin corregir), la mediana de cada versión.
Menos de 1 = más rápido de lo que se esperaba.

Uso:
  python PROGRAMA/herramientas/comparar_tiempos.py                  las dos últimas versiones del historial
  python PROGRAMA/herramientas/comparar_tiempos.py 1.9.105 1.9.108  esas dos
  python PROGRAMA/herramientas/comparar_tiempos.py --todas          una columna por versión
  --archivo <ruta>   otro tiempos_historial.json (el del programa instalado o el del código)
  --equipo <texto>   solo los trabajos de un equipo cuyo procesador o tarjeta contenga ese texto
"""
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))


def _clave_version(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def _equipo(c):
    e = c.get("equipo") or {}
    gpus = ", ".join(str(g[0]) for g in e.get("gpus") or [] if g)
    return "%s | %s" % (e.get("cpu") or "?", gpus or "sin tarjeta")


def leer(ruta=None):
    if not ruta:
        import rutas
        ruta = os.path.join(rutas.ANALISIS, "tiempos_historial.json")
    with open(ruta, encoding="utf-8") as f:
        h = json.load(f)
    return [c for c in h if isinstance(c, dict) and c.get("real") and c.get("estimado")], ruta


def por_version(corridas):
    """{versión: {etapa: [real/estimado, ...]}} y {versión: {etapa: [segundos reales]}}."""
    razon, segs = {}, {}
    for c in corridas:
        v = c.get("version") or "?"
        for etapa, real in (c.get("real") or {}).items():
            est = (c.get("estimado") or {}).get(etapa)
            segs.setdefault(v, {}).setdefault(etapa, []).append(float(real))
            if est:
                razon.setdefault(v, {}).setdefault(etapa, []).append(float(real) / float(est))
    return razon, segs


def tabla(corridas, versiones):
    razon, segs = por_version(corridas)
    etapas = []
    for v in versiones:
        for e in list(razon.get(v, {})) + list(segs.get(v, {})):
            if e not in etapas:
                etapas.append(e)
    n = {v: sum(1 for c in corridas if (c.get("version") or "?") == v) for v in versiones}
    filas = [["etapa"] + ["%s (%d)" % (v, n[v]) for v in versiones] + (["cambio"] if len(versiones) == 2 else [])]
    for e in etapas:
        fila, meds = [e], []
        for v in versiones:
            r = razon.get(v, {}).get(e)
            s = segs.get(v, {}).get(e)
            med = statistics.median(r) if r else None
            meds.append(med)
            fila.append(("x%.2f" % med if med is not None else "  -  ") +
                        (" (%s s)" % round(statistics.median(s)) if s else ""))
        if len(versiones) == 2:
            a, b = meds
            fila.append("%+.0f %%" % (100.0 * (b - a) / a) if a and b is not None else "")
        filas.append(fila)
    anchos = [max(len(str(f[i])) for f in filas) for i in range(len(filas[0]))]
    return "\n".join("  ".join(str(x).ljust(anchos[i]) for i, x in enumerate(f)) for f in filas)


def main(args):
    ruta, equipo, todas, versiones = None, None, False, []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--archivo" and i + 1 < len(args):
            ruta, i = args[i + 1], i + 1
        elif a == "--equipo" and i + 1 < len(args):
            equipo, i = args[i + 1].lower(), i + 1
        elif a == "--todas":
            todas = True
        else:
            versiones.append(a)
        i += 1
    corridas, ruta = leer(ruta)
    if equipo:
        corridas = [c for c in corridas if equipo in _equipo(c).lower()]
    hay = sorted({c.get("version") or "?" for c in corridas}, key=_clave_version)
    if not hay:
        print("No hay trabajos en %s" % ruta)
        return 1
    if todas:
        versiones = hay
    elif not versiones:
        versiones = hay[-2:]
    faltan = [v for v in versiones if v not in hay]
    if faltan:
        print("Sin trabajos de %s en el historial (hay: %s)" % (", ".join(faltan), ", ".join(hay)))
        return 1
    print("Historial: %s (%d trabajos)" % (ruta, len(corridas)))
    equipos = sorted({_equipo(c) for c in corridas if (c.get("version") or "?") in versiones})
    if len(equipos) > 1:
        print("OJO: hay trabajos de %d equipos; filtra con --equipo: %s" % (len(equipos), " · ".join(equipos)))
    else:
        print("Equipo: %s" % (equipos[0] if equipos else "?"))
    print("Mediana de real / estimado por etapa (menos de 1 = más rápido de lo esperado) y, entre paréntesis, la")
    print("mediana de segundos reales (depende del tamaño de cada trabajo):\n")
    print(tabla(corridas, versiones))
    for v in versiones:
        apagadas = sorted({str(m) for c in corridas if (c.get("version") or "?") == v
                           for m in (c.get("mejoras_cambiadas") or [])})
        if apagadas:
            print("\n%s corrió con mejoras cambiadas: %s" % (v, ", ".join(apagadas)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

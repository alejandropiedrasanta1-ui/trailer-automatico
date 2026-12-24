# -*- coding: utf-8 -*-
"""
dudas_ia.py - Dónde las IA se CONTRADICEN en un evento ya analizado, con lo guardado: sin tarjeta, sin DaVinci y sin
volver a analizar nada. Dice qué etiquetas sacan más material y qué tomas vale la pena mirar.

(21-dic, la persona: «sigue mejorando, haz un plan y una lista de mejoras y mete más análisis») Las mejoras 2520 y 2521
salieron de cruzar a mano lo que dice la Gemma 12B con lo que ya midieron las otras (CLIP, las caras, la nitidez): una
toma «mala» con gente en cada cuadro, un «sin cabeza» en medio de cuadros «bien». Esto hace ese cruce en un evento.

    python PROGRAMA/herramientas/dudas_ia.py <carpeta del material> [cuántas tomas listar, 12]

Lee las bóvedas `.trailer/analisis.json` que el programa deja junto al material y carga el planificador de verdad
(bt_suelto) para la nitidez medida. Lo que lista son DUDAS para mirar, no fallos seguros: mirando cuadros, el 21-dic
«sin_cabeza» acertaba 1 de cada 24 veces y «borrosa» 2 de cada 3.
"""
import collections
import contextlib
import io
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("TRAILER_LIBERAR", "0")
for _c in ("nucleo", "analisis", "armado"):
    sys.path.insert(0, os.path.join(os.path.dirname(AQUI), _c))
sys.path.insert(0, AQUI)

PROTAS = ("novios", "novia", "novio", "festejada")


def items_de(carpeta):
    """Los items de todas las bóvedas bajo la carpeta (cada archivo una vez)."""
    out, vistos = [], set()
    for raiz, _dirs, archivos in os.walk(carpeta):
        if os.path.basename(raiz) == ".trailer" and "analisis.json" in archivos:
            with open(os.path.join(raiz, "analisis.json"), encoding="utf-8") as f:
                for it in (json.load(f).get("cache") or {}).values():
                    if isinstance(it, dict) and it.get("ruta") and it["ruta"] not in vistos:
                        vistos.add(it["ruta"])
                        out.append(it)
    return out


def _corto(it):
    m = re.match(r"((?:VIDEO \w+|DRON|\w+) \d{3})", os.path.basename(it["ruta"]))
    return m.group(1) if m else os.path.basename(it["ruta"])[:22]


def dudas(carpeta):
    """(resumen, [(peso, toma, [motivos], que_pasa)]) del evento."""
    import bt_suelto
    import derivados_personas as dp
    items = items_de(carpeta)
    bt = bt_suelto.cargar()
    with contextlib.redirect_stdout(io.StringIO()):
        plan = bt["Planificador"]([dict(it) for it in items], 30.0)
    paso_c = bt["PASO_CALIDAD"]
    saca, cuenta, lista = collections.Counter(), collections.Counter(), []
    for it in items:
        ia = it.get("ia") or {}
        det = ia.get("detalle") or {}
        if it.get("tipo") != "video" or det.get("ia") != "12B":
            continue
        cuenta["tomas vistas por la 12B"] += 1
        dur = float(it.get("dur") or 0)
        cs, mala, _rescatados = dp.lugar_con_gente(it)
        cuenta["dadas por malas enteras"] += bool(det.get("mala"))
        cuenta["   …que la 2520 devuelve"] += bool(det.get("mala")) and not mala
        for c in cs:
            if c[1] != "bien":
                saca[c[1]] += dur if mala else min(2.0, dur / max(1, len(cs)))
        motivos = []
        tm = it.get("ia_tomas") or {}
        fest = [f for f in tm.get("festejada") or [] if isinstance(f, (int, float))]
        if mala and ia.get("util") is True and float(ia.get("belleza") or 0) >= 7:
            motivos.append("mala entera, y la primera mirada la dio por útil con belleza %s" % ia.get("belleza"))
        nit = (it.get("vista") or {}).get("nit") or []
        ref = plan._refs.get(plan._camara(it)) or 0.0
        ref_ev = plan._ref_camara.get(plan._camara(it)) or plan._ref_evento
        abs_min = bt["FOCO_ABS_MIN"] if it.get("horizontal", True) else bt["FOCO_ABS_VERTICAL"]
        borrosas = [c for c in cs if c[1] == "borrosa"]
        nitidas = 0
        for c in borrosas:
            if nit:
                n = nit[min(len(nit) - 1, int(float(c[0]) / paso_c))]
                nitidas += not ((n / ref if ref > 0 else 1.0) < bt["FOCO_MIN"] or (n / ref_ev if ref_ev > 0 else 1.0) < abs_min)
        cuenta["cuadros «borrosa»"] += len(borrosas)
        cuenta["   …con la nitidez medida buena"] += nitidas
        if borrosas and nitidas >= max(2, 0.5 * len(borrosas)):
            motivos.append("«borrosa» en %d cuadros y la nitidez medida es buena en %d" % (len(borrosas), nitidas))
        if det.get("quien") not in PROTAS and fest and max(fest) >= 0.9:
            motivos.append("la 12B ve «%s» y la huella de la protagonista llega a %.2f" % (det.get("quien"), max(fest)))
        if det.get("quien") in PROTAS and not it.get("caras") and fest and max(fest) < 0.3:
            motivos.append("la 12B ve «%s» y ni una cara ni la huella la reconocen" % det.get("quien"))
        if det.get("quien") in ("lugar", "objeto") and mala and float(ia.get("belleza") or 0) >= 6 and \
                sum(1 for c in cs if c[1] == "sin_sujeto") >= 0.5 * max(1, len(cs)):
            motivos.append("un lugar sin gente dado por «sin_sujeto» (belleza %s)" % ia.get("belleza"))
        malos_inst = [x for x in ia.get("instantes") or [] if len(x) >= 4 and x[2] is False]
        sc = [x for x in malos_inst if x[3] == "sin_cabeza"]
        cuenta["instantes «sin_cabeza»"] += len(sc)
        quedan = [x for x in sc if not dp.cabeza_falsa(it, x[0])]
        cuenta["   …que la 2521 devuelve"] += len(sc) - len(quedan)
        sin_cara = [x for x in malos_inst if x[3] == "sin_cara"]
        cuenta["instantes «sin_cara»"] += len(sin_cara)
        if (quedan or sin_cara) and cs and not mala and all(c[1] == "bien" for c in cs):
            motivos.append("%d instante(s) sin cabeza o sin cara, con todos sus cuadros «bien»" % (len(quedan) + len(sin_cara)))
        if motivos:
            lista.append((len(motivos) * 100 + dur, _corto(it), motivos, str(det.get("que_pasa") or "")[:70]))
    return {"cuenta": cuenta, "saca": saca}, sorted(lista, reverse=True)


def main(args):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not args or not os.path.isdir(args[0]):
        print(__doc__)
        return 1
    resumen, lista = dudas(args[0])
    if not resumen["cuenta"]:
        print("En %s no hay ninguna bóveda con tomas vistas por la IA grande." % args[0])
        return 1
    for k, v in resumen["cuenta"].items():
        print("%5d  %s" % (v, k))
    print("Segundos que saca cada etiqueta de la 12B (aprox.): " + " · ".join(
        "%s %.0f" % x for x in resumen["saca"].most_common()))
    n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 12
    print("\n%d tomas con dudas; las %d primeras para mirar:" % (len(lista), min(n, len(lista))))
    for _peso, toma, motivos, que in lista[:n]:
        print("  %-22s %s" % (toma, que))
        for m in motivos:
            print("      · " + m)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

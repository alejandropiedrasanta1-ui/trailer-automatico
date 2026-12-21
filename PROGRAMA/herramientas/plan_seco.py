# -*- coding: utf-8 -*-
"""
plan_seco.py - (21-dic) Mirar POR DENTRO el plan de una versión sin DaVinci (con storyboard.planear): las herramientas
que se escribieron sueltas el 21-dic para encontrar por qué un plano entra mal, ya fijas.

    python PROGRAMA/herramientas/plan_seco.py zonas 30min [--tipo boda]     cada capítulo: duración, planos, en vivo, tomas
    python PROGRAMA/herramientas/plan_seco.py toma 3min 026                  dónde sale una toma (capítulo, ini, largo, marcas)
    python PROGRAMA/herramientas/plan_seco.py malos 45min                    los planos con cuadros malos (la regla de la nota)
    python PROGRAMA/herramientas/plan_seco.py iguales pelicula               las parejas que se ven casi iguales a ≤ 4 planos
    python PROGRAMA/herramientas/plan_seco.py clave 3min sorpresa            dónde está ese paso del día en los videos y si
                                                                             se puede usar (segura, usos, parte libre)
    python PROGRAMA/herramientas/plan_seco.py pasos 45min malos|toma NNN     en qué repaso del armado entra (se mira tras la
                                                                             fiesta al ritmo y tras cada repaso de los largos)
    python PROGRAMA/herramientas/plan_seco.py elecciones                     (21-dic) lo que saldría en el próximo armado
                                                                             con lo marcado: duraciones horizontales y
                                                                             verticales y plantillas (las funciones del motor)
Con TRAILER_DATOS a una COPIA del análisis y TRAILER_NO_ESCRIBIR_MATERIAL=1 no toca nada de la persona (probar_en_seco
hace la copia sola; a mano: robocopy de DATOS/analisis, plantillas_ref, musica...). Los segundos salen con los cuadros
por segundo de la LÍNEA (plan.fps), no los del material.
"""
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
for _d in ("nucleo", "herramientas", "armado"):
    sys.path.insert(0, os.path.join(PROG, _d))
os.environ.setdefault("TRAILER_NO_ESCRIBIR_MATERIAL", "1")

_FUERA = {"item", "tipo", "ini", "dur_f", "orden", "momento", "hash"}


def _corto(it):
    """El número de la toma («023») o el nombre corto del archivo."""
    b = os.path.basename((it or {}).get("ruta") or "")
    m = re.search(r"(HORIZONTAL|VERTICAL|DRON|FOTO)\s+(\d+)", b)
    if not m:
        return b[:20]
    return {"DRON": "D", "FOTO": "F", "VERTICAL": "V"}.get(m.group(1), "") + m.group(2)   # la 001 horizontal ≠ el D001


def _planear(version, tipo, vertical=False):
    import storyboard
    import builtins
    real = builtins.print
    builtins.print = lambda *a, **k: None          # lo que el armado cuenta al planear, callado
    try:
        planes = storyboard.planear(version, "vertical" if vertical else "horizontal", "", tipo)
    finally:
        builtins.print = real
    g = getattr(storyboard.planear, "g", None) or {}
    return (planes[0][3] if planes else []), g


def _fps(g):
    return float(getattr(g.get("PLAN"), "fps", None) or 24.0)


def zonas(version, tipo):
    zs, g = _planear(version, tipo)
    fps = _fps(g)
    for nombre, _a, _b, ps in zs:
        tot = sum(p.get("dur_f", 0) for p in ps) / fps
        vivos = ["%s %.0fs" % (_corto(p.get("item")), p["dur_f"] / fps) for p in ps if p.get("en_vivo")]
        tomas = sorted({_corto(p.get("item")) for p in ps if p.get("tipo") == "video"})
        fotos = sum(1 for p in ps if p.get("tipo") == "foto")
        print("%-10s %5.0f s  %3d planos  %3d fotos  en vivo: %s" % (nombre, tot, len(ps), fotos, ", ".join(vivos) or "—"))
        print("           tomas: %s" % " ".join(tomas))


def toma(version, tipo, num):
    zs, g = _planear(version, tipo)
    fps = _fps(g)
    pos = 0
    for nombre, _a, _b, ps in zs:
        for i, p in enumerate(ps):
            if _corto(p.get("item")) == num:
                print("%-9s %3d  en %6.1f s  ini %6.1f  largo %5.1f s  %s" % (
                    nombre, i, pos / fps, float(p.get("ini") or 0), p["dur_f"] / fps, sorted(set(p) - _FUERA)))
            pos += p.get("dur_f", 0)


def malos(version, tipo):
    import nota_plan
    zs, g = _planear(version, tipo)
    fps = _fps(g)
    for nombre, _a, _b, ps in zs:
        for i, p in enumerate(ps):
            if p.get("tipo") == "foto" or not nota_plan._malo(p, fps):
                continue
            it = p.get("item") or {}
            a, l = nota_plan.ventana(p, fps)
            ins = [(round(float(x[0]), 1), x[3] if len(x) > 3 else "") for x in (it.get("ia") or {}).get("instantes") or []
                   if a - 0.5 <= x[0] <= a + l + 0.5 and nota_plan._malo_ia(it, x)]
            print("%-9s %3d  %s  ini %6.1f  largo %5.1f s  %s%s" % (nombre, i, _corto(it), a, l,
                                                                  "EN VIVO " if p.get("en_vivo") else "", ins[:6]))


def iguales(version, tipo):
    import nota_plan
    zs, g = _planear(version, tipo)
    fps = _fps(g)
    fl = [(z[0], i, p) for z in zs for i, p in enumerate(z[3])]
    for a in range(len(fl)):
        pa = fl[a][2]
        if pa.get("hash") is None or pa.get("tipo") == "foto":
            continue
        for b in range(a + 1, min(len(fl), a + 1 + nota_plan.VISTO_IGUAL_CERCA)):
            pb = fl[b][2]
            if pb.get("hash") is None or pb.get("tipo") == "foto":
                continue
            bits = (int(pa["hash"]) ^ int(pb["hash"])).bit_count()
            if bits <= nota_plan.VISTO_IGUAL_BITS:
                for z, i, p in (fl[a], fl[b]):
                    print("%-9s %3d  %s  ini %6.1f  largo %5.1f s  %s" % (z, i, _corto(p.get("item")), float(p.get("ini") or 0),
                                                                        p["dur_f"] / fps, sorted(set(p) - _FUERA)))
                print("   (%d bits de diferencia)" % bits)


def clave(version, tipo, k):
    zs, g = _planear(version, tipo)
    plan = g.get("PLAN")
    if plan is None:
        print("sin plan")
        return
    umbral = g.get("umbral_plano")
    for v in plan.vids:
        todas = [(round(float(c[0]), 1), round(float(c[2]), 2)) for c in (v.get("ia_tomas") or {}).get("clave") or []
                 if str(c[1]).lower() == k]
        if not todas:
            continue
        seguras = [t for t, kk in plan._claves_seguras(v) if kk == k]
        libres = [(round(a, 1), round(b, 1)) for a, b in plan.libres(v, None)]
        en_plan = [(z[0], round(float(p.get("ini") or 0), 1)) for z in zs for p in z[3] if p.get("item") is v]
        print("%s  seguras %s  todas %s" % (_corto(v), seguras, todas[:8]))
        print("     usos %d (puede: %s)  en el plan %s  umbral %.2f" % (
            plan.usos.get(v["ruta"], 0), plan.puede_usar(v), en_plan, umbral(v) if umbral else 0.0))
        print("     libres %s" % libres[:12])


_PASOS = [(r"(\n(\s+)n_hue = orden_de_huecos\(zonas, plan, fps\)\n)", "orden_de_huecos"),
          (r"(\n(\s+)n_ord = orden_en_toma\(zonas, plan, fps\)\n)", "orden_en_toma"),
          (r"(\n(\s+)n_sep = misma_toma_separada\(zonas\)\n)", "misma_toma_separada"),
          (r"(\n(\s+)n_sal = salir_a_tiempo\(zonas, plan, fps\)\n)", "salir_a_tiempo"),
          (r"(\n(\s+)n_mir = cierre_en_mirada\(zonas, plan, fps\)\n)", "cierre_en_mirada"),
          (r"(\n(\s+)n_rem = con_remate\(zonas, plan, fps\)\n)", "con_remate"),
          (r"(\n(\s+)n_rs, q_rs = sin_lo_reservado\(zonas, plan, fps\)\n)", "sin_lo_reservado")]


def pasos(version, tipo, que, num=None):
    """build_trailers con una mirada tras la fiesta al ritmo y tras cada repaso de la versión (texto inyectado en una
    COPIA en memoria: el archivo no se toca)."""
    import json
    import nota_plan
    import rutas
    import storyboard as sb

    def mirar(nombre, cosa):
        fps = float(getattr(g.get("PLAN"), "fps", None) or 24.0) if g.get("PLAN") is not None else 24.0
        ps = [p for z in cosa for p in z[3]] if cosa and isinstance(cosa[0], tuple) else list(cosa or [])
        if que == "malos":
            m = ["%s@%.1f" % (_corto(p.get("item")), float(p.get("ini") or 0)) for p in ps
                 if p.get("tipo") != "foto" and not p.get("en_vivo") and (p.get("item") or {}).get("tipo") != "dron"
                 and nota_plan._malo(p, fps)]
        else:
            m = ["%.1f%s" % (float(p.get("ini") or 0), "H" if p.get("heroe") else "") for p in ps
                 if _corto(p.get("item")) == num]
        sys.stdout.write("   tras %-20s %s\n" % (nombre, " ".join(m)))

    an = sb.am.analizar(rutas.BASE, log=lambda m: None)
    with open(os.path.join(rutas.RECURSOS, "plantillas_marcadores.json"), encoding="utf-8") as f:
        plantillas = json.load(f)
    ruta = rutas.codigo("build_trailers.py")
    with open(ruta, encoding="utf-8") as f:
        src = f.read()
    src = src.replace("        out = _fiesta_al_ritmo(out, z0, fiesta_f, fps, plan)\n",
                      "        _MIRAR('antes del ritmo', out)\n        out = _fiesta_al_ritmo(out, z0, fiesta_f, fps, plan)\n"
                      "        _MIRAR('fiesta al ritmo', out)\n")
    for pat, nom in _PASOS:
        src = re.sub(pat, lambda m, nom=nom: m.group(1) + m.group(2) + "_MIRAR(%r, zonas)\n" % nom, src, count=1)
    g = {"__name__": "build_trailers", "resolve": sb.motor._ResolveFalso(plantillas), "BASE": rutas.BASE, "ANALISIS": an,
         "EVENTO": None, "SOLO": [version], "REHACER": True, "DRY_RUN": True, "SIN_RESOLVE": True,
         "TIPO_EVENTO": tipo, "VERTICALES": True, "FORMATO": "horizontal", "_MIRAR": mirar,
         "print": lambda *a, **k: None}
    exec(compile(src, ruta, "exec"), g)


def elecciones():
    """(21-dic, la persona: «verifica que escoja las plantillas verticales u horizontales cuando las escoges») Lo que
    saldría con lo guardado en estado_programa.json, con las MISMAS funciones del motor que usa el armado."""
    import motor
    est = motor.leer_estado()
    h = motor.versiones_de_plantilla(est) if motor.solo_plantillas_h() else \
        [v for v in motor.VERSIONES if v in (est.get("versiones") or [])]
    v = [x for x in motor.VERSIONES if x in (est.get("versiones_vertical") or [])]
    if not motor._vertical_solo_elegido() and "1min" in h and "1min" not in v:
        v.append("1min (sale solo con el de 1 min: mejora 2375 apagada)")
    pl = motor._plantillas_a_armar(est)[0]
    print("horizontal (duraciones del programa): %s" % (", ".join(h) or "—"))
    print("vertical (duraciones del programa):   %s" % (", ".join(v) or "—"))
    print("plantillas:                           %s" % (", ".join(pl) or "—"))
    print("marcado: plantillas_ref=%s · plantillas_trailer=%s · plantillas_largas=%s" % (
        est.get("plantillas_ref"), est.get("plantillas_trailer"), est.get("plantillas_largas")))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = [a for a in sys.argv[1:]]
    tipo = "xv"
    if "--tipo" in args:
        i = args.index("--tipo")
        tipo = args[i + 1]
        del args[i:i + 2]
    if args[:1] == ["elecciones"]:
        elecciones()
        return 0
    if len(args) < 2:
        print(__doc__)
        return 1
    que, version, resto = args[0], args[1], args[2:]
    if que == "zonas":
        zonas(version, tipo)
    elif que == "toma" and resto:
        toma(version, tipo, resto[0])
    elif que == "malos":
        malos(version, tipo)
    elif que == "iguales":
        iguales(version, tipo)
    elif que == "clave" and resto:
        clave(version, tipo, resto[0].lower())
    elif que == "pasos" and resto and resto[0] in ("malos", "toma"):
        pasos(version, tipo, resto[0], resto[1] if len(resto) > 1 else None)
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

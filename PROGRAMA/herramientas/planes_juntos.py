# -*- coding: utf-8 -*-
"""planes_juntos.py <v1,v2…> [tipo] [datos]: planea en seco VARIAS versiones en el MISMO proceso, como el armado real
cuando se eligen dos videos (30min,45min), y dice de cada una: planos, momentos en vivo y sus segundos.

(22-dic, VISTO en el armado real del XV 13-dic: el de 45 min, planeado DESPUÉS del de 30 en la misma tanda, salió con 3
momentos en vivo en vez de 13: `Planificador.vivos_ya` no se reiniciaba entre videos. `plan_seco` y `storyboard`
planean UNA versión por proceso y no lo veían.) Todas las versiones comparten UN `Planificador`: lo que se guarda «por
video» se reinicia en `build_trailers.main().planificar()`.

Sin DaVinci. Con el programa armando o renderizando, solo por CPU: `$env:CUDA_VISIBLE_DEVICES='-1'`.
Ejemplo: python PROGRAMA/herramientas/planes_juntos.py 30min,45min xv
"""
import io
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)


def _nombre(it):
    m = re.search(r"(VIDEO HORIZONTAL|VIDEO VERTICAL|DRON|FOTO) (\d+)", os.path.basename((it or {}).get("ruta") or ""))
    return m.group(2) if m else "?"


def planear(versiones, tipo=None):
    """[(versión, planos, [(toma, segundos)] en vivo)] de cada versión, planeadas juntas, y lo que el armado contó."""
    from storyboard import am, rutas, motor
    an = am.analizar(rutas.BASE, log=lambda m: None)
    with open(os.path.join(rutas.RECURSOS, "plantillas_marcadores.json"), encoding="utf-8") as f:
        plantillas = json.load(f)
    ruta = rutas.codigo("build_trailers.py")
    sal = io.StringIO()
    g = {"__name__": "build_trailers", "resolve": motor._ResolveFalso(plantillas), "BASE": rutas.BASE, "ANALISIS": an,
         "EVENTO": None, "SOLO": list(versiones), "REHACER": True, "DRY_RUN": True, "SIN_RESOLVE": True,
         "TIPO_EVENTO": tipo, "VERTICALES": True, "FORMATO": "horizontal",
         "print": lambda *a, **k: print(*a, file=sal)}
    with open(ruta, encoding="utf-8") as f:
        exec(compile(f.read(), ruta, "exec"), g)
    fps = float(g["PLAN"].fps)
    out = []
    for pl in g.get("PLANES") or []:
        piezas = [p for _n, _a, _b, ps in pl[3] for p in ps]
        vivos = [(_nombre(p.get("item")), p["dur_f"] / fps) for p in piezas if p.get("en_vivo")]
        out.append(((pl[0] or {}).get("sufijo") or "?", len(piezas), vivos))
    return out, sal.getvalue()


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        print(__doc__)
        return 1
    versiones = [v for v in sys.argv[1].split(",") if v]
    tipo = sys.argv[2] if len(sys.argv) > 2 else None
    if len(sys.argv) > 3:
        os.environ["TRAILER_DATOS"] = sys.argv[3]
    os.environ.setdefault("TRAILER_NO_ESCRIBIR_MATERIAL", "1")
    os.environ.setdefault("TRAILER_LIBERAR", "0")
    for c in ("nucleo", "analisis", "armado", "herramientas"):
        sys.path.insert(0, os.path.join(RAIZ, c))
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    planes, dicho = planear(versiones, tipo)
    for linea in dicho.splitlines():
        if re.search(r"Nota del plan|APERTURA \d+, |CORTADO|troceaban|AVISO", linea):
            print(linea[:260])
    for suf, n, vivos in planes:
        print("== %s: %d planos, %d en vivo (%.0f s): %s" % (
            suf, n, len(vivos), sum(s for _t, s in vivos), " ".join("%s:%.0f" % v for v in vivos)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

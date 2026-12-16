# -*- coding: utf-8 -*-
"""
bt_suelto.py - (2-dic, la persona: «ahorra tokens y mejora todo para no gastar tokens o relectura») build_trailers.py
CARGADO SIN CORRER (SOLO_DEFINIR, sin DaVinci): sus funciones, la clase Planificador y las constantes, para probar una
pieza sin armar ni leer el archivo (8000+ líneas).

En un script:
    sys.path.insert(0, r"...\\PROGRAMA\\herramientas"); import bt_suelto
    bt = bt_suelto.cargar()            # dict con todo lo de build_trailers
    bt["_sin_querer"](nit, luz, pan, tem)
Desde la consola (evalúa una expresión con todo a mano):
    python PROGRAMA/herramientas/bt_suelto.py "RESPIRO_GRANDE_S, LO_QUE_SE_VE[0]"
Con otros datos: TRAILER_DATOS=<carpeta> antes (rutas los toma de ahí).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402

_CACHE = {}


def cargar(**extra):
    """Las definiciones de build_trailers (sin main). extra: globales que se quieran fijar antes (FORMATO, TIPO_EVENTO...)."""
    clave = tuple(sorted(extra.items()))
    if clave in _CACHE:
        return _CACHE[clave]
    ruta = rutas.codigo("build_trailers.py")
    g = {"__name__": "build_trailers", "__file__": ruta, "SOLO_DEFINIR": True, "resolve": None, "DRY_RUN": True,
         "SIN_RESOLVE": True}
    g.update(extra)
    with open(ruta, encoding="utf-8") as f:
        exec(compile(f.read(), ruta, "exec"), g)
    _CACHE[clave] = g
    return g


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    bt = cargar()
    if len(sys.argv) > 1:
        print(repr(eval(" ".join(sys.argv[1:]), bt)))
    else:
        print("build_trailers cargado: %d funciones, Planificador con %d métodos." % (
            sum(1 for v in bt.values() if callable(v) and getattr(v, "__module__", "") == "build_trailers"),
            sum(1 for k in vars(bt["Planificador"]) if not k.startswith("__"))))

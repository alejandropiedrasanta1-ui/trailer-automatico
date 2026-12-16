# -*- coding: utf-8 -*-
"""nota_plan.py - lanzador: la nota del plan y los planes dorados viven en PROGRAMA/armado/nota_plan.py (el armado
también la usa). Uso igual: python PROGRAMA/herramientas/nota_del_plan.py nota 1min [--tipo boda] | guardar | comparar"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402,F401
import nota_plan as _np  # noqa: E402  (armado/nota_plan.py, por rutas)

if __name__ == "__main__":
    sys.exit(_np.main())

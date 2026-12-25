# -*- coding: utf-8 -*-
"""
probar_personas.py - (25-dic, mejora 3061) Las IAs que encuentran a las personas ENTERAS para el vertical (D-FINE X + ViTPose++,
Apache-2.0, en lugar de YOLO26, que es AGPL): que sin ellas el vertical siga con las caras, que el motor no pida nada de
Ultralytics y que contesten lo que espera `vertical._ia_local`. Y lo que se apoya en ellas o va con ellas: a quién le falta la
cabeza (`cabezas.py`, 3063) y el juez de repuesto (`decide.py`, 3062), que sin sus modelos no hacen ni esperan nada.

    python PROGRAMA/herramientas/probar_personas.py                 en segundos, sin tarjeta ni modelos; sale con 1 si algo falla
    python PROGRAMA/herramientas/probar_personas.py <imagen> [...]  de verdad, con los modelos: quién ve, dónde tiene la cabeza y
                                                                    cuánto tarda (pide antes el turno de la tarjeta)
"""
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(PROG, "nucleo"))
os.environ.setdefault("TRAILER_LIBERAR", "0")
os.environ.setdefault("TRAILER_NO_ESCRIBIR_MATERIAL", "1")
os.environ.setdefault("TRAILER_MEJORA_3061", "1")
import rutas  # noqa: E402

FALLOS = []


def vale(que, bien, dato=""):
    print("  %s %s%s" % ("bien " if bien else "FALLA", que, "" if bien else "  -> %s" % (dato,)), flush=True)
    if not bien:
        FALLOS.append(que)


def sin_modelos():
    import ia_local
    import ia_propia
    import vertical
    print("Sin las IAs de personas, todo sigue:")
    de_verdad, pedir = ia_propia.modelo, ia_local._pedir
    pedidos = []
    ia_local._pedir = lambda carga, *a, **k: pedidos.append(carga) or {"personas": [[]]}
    try:
        ia_propia.modelo = lambda n: None
        vale("sin D-FINE ni ViTPose no se pide nada y contesta None", ia_local.personas([None]) is None and not pedidos, pedidos)
        ia_propia.modelo = lambda n: "x" if n == "dfine_x" else None
        vale("con una sola de las dos, tampoco", ia_local._las_de_personas() is None)
        ia_propia.modelo = lambda n: n
        vale("con las dos, el motor recibe sus carpetas", ia_local._las_de_personas() == ("dfine_x", "vitpose_large"),
             ia_local._las_de_personas())
        os.environ["TRAILER_MEJORA_3061"] = "0"
        vale("TRAILER_MEJORA_3061=0 las apaga", ia_local._las_de_personas() is None)
        os.environ["TRAILER_MEJORA_3061"] = "1"
    finally:
        ia_propia.modelo, ia_local._pedir = de_verdad, pedir
    motor = open(rutas.codigo("motor_local.py"), encoding="utf-8").read()
    vale("el motor no abre nada de Ultralytics", "import YOLO" not in motor and "ultralytics import" not in motor)
    import ast
    ast.parse(motor)
    # lo que usa el vertical de cada persona: su caja y dónde está su cabeza a lo ancho (7.º valor)
    yo = [0.40, 0.20, 0.70, 0.95, 0.9, 0.8, 0.45, 0.25]
    cajas = vertical._su_cuerpo([[0.30, 0.2, 0.90, 0.95], None], yo, 0)
    medio = (cajas[0][0] + cajas[0][2]) / 2.0
    vale("la franja va centrada en su cabeza, no en la cola del vestido", abs(medio - 0.45) < 0.06 and cajas[1] is None, cajas)
    vale("de espaldas y sin cabeza a la vista, el centro de su cuerpo",
         vertical._su_cuerpo([[0.40, 0.2, 0.70, 0.95]], yo[:6] + [None, None], 0) is not None)


def persona(y_ojos, y_hombros, caja=(0.3, 0.0, 0.7, 1.0), ojos=0.9, hombros=0.9):
    """Una persona de mentira: (caja, seguridad, 17 puntos), con los ojos y los hombros a esa altura."""
    p = [[0.5, 0.5, 0.0] for _ in range(17)]
    p[1], p[2] = [0.48, y_ojos, ojos], [0.52, y_ojos, ojos]
    p[5], p[6] = [0.40, y_hombros, hombros], [0.60, y_hombros, hombros]
    return [list(caja), 0.95, p]


def las_cabezas():
    import cabezas
    import ia_local
    print("A quién le falta la cabeza:")
    vale("con los ojos dentro y aire encima, a nadie", cabezas.nota([persona(0.15, 0.30)]) == 0.0)
    vale("con los ojos en el borde, sí", cabezas.nota([persona(0.0, 0.20)]) == 1.0)
    vale("de los hombros para abajo, sí", cabezas.nota([persona(0.0, 0.03, ojos=0.05)]) == 1.0)
    vale("si no toca el borde de arriba, aunque esté de espaldas, no",
         cabezas.nota([persona(0.1, 0.25, caja=(0.3, 0.08, 0.7, 1.0), ojos=0.05)]) == 0.0)
    vale("la cara grande de la novia salva el cuadro donde la peinan",
         cabezas.nota([persona(0.40, 0.90, caja=(0.0, 0.0, 0.5, 1.0)), persona(0.0, 0.1, caja=(0.4, 0.0, 1.0, 1.0))]) == 0.0)
    vale("quien asoma por una orilla no cuenta",
         cabezas.nota([persona(0.15, 0.30), persona(0.0, 0.1, caja=(0.95, 0.0, 1.0, 1.0))]) == 0.0)
    pedir, ia_local._pedir = ia_local._pedir, lambda *a, **k: 1 / 0
    try:
        os.environ["TRAILER_MEJORA_3063"] = "0"
        vale("apagada no pregunta nada y contesta None", cabezas.corte(None) is None and not cabezas.sin_cabeza(None))
    finally:
        ia_local._pedir = pedir
        os.environ.pop("TRAILER_MEJORA_3063", None)


def el_juez():
    import decide
    print("El juez de repuesto:")
    bien = {"cara": 0.95, "cortado": 0.05, "espaldas": 0.05, "nota": 0.8, "quitar": 0.1, "tapa": 0.05}
    mal = {"cara": 0.05, "cortado": 0.7, "espaldas": 0.9, "nota": 0.2, "quitar": 0.8, "tapa": 0.9}
    vale("a un cuadro bueno le pone 7 o más", decide.nota_de(bien) >= 7, decide.nota_de(bien))
    vale("a uno tapado y de espaldas, 4 o menos", decide.nota_de(mal) <= 4, decide.nota_de(mal))
    vale("si falta una respuesta no inventa la nota", decide.nota_de(dict(bien, tapa=None)) is None and decide.nota_de(None) is None)
    t = time.time()
    motor, abrir = decide._motor, decide.Decide.__enter__
    decide.Decide.__enter__ = lambda self: 1 / 0
    try:
        os.environ["TRAILER_MEJORA_3062"] = "0"
        vale("apagado no enciende nada", decide.lista() is None and decide.juez("x") == {})
        os.environ["TRAILER_MEJORA_3062"] = "1"
        decide._motor = lambda: None
        vale("sin su motor o sin su modelo, tampoco", decide.lista() is None and decide.juez("x") == {})
        vale("y sin esperas", time.time() - t < 3, "%.1f s" % (time.time() - t))
    finally:
        decide._motor, decide.Decide.__enter__ = motor, abrir
        os.environ.pop("TRAILER_MEJORA_3062", None)
    for n in ("juez_plan.py", "build_trailers.py", "vision_ia.py", "vertical.py", "analizar_material.py", "motor.py"):
        try:
            t = open(rutas.codigo(n), encoding="utf-8").read()
        except (OSError, TypeError):
            continue
        if "import decide" in t or "import cabezas" in t:
            print("  (ya lo usa %s)" % n)


def con_modelos(fotos):
    import numpy as np
    from PIL import Image
    import ia_local
    if not ia_local.disponible() or not ia_local._las_de_personas():
        print("Aquí no están: hace falta DATOS/ia_local/venv y DATOS/ia/modelos/dfine_x y vitpose_large.")
        return FALLOS.append("no están")
    ims = [np.asarray(Image.open(f).convert("RGB")) for f in fotos]
    ia_local.usar()
    try:
        t = time.time()
        ia_local.personas(ims[:1], print)
        print("  abrir y la primera: %.1f s" % (time.time() - t))
        t = time.time()
        r = ia_local.personas(ims, print)
        print("  %d imágenes en %.2f s" % (len(ims), time.time() - t))
        vale("contestan de cada imagen", r is not None and len(r) == len(ims))
        for f, ps in zip(fotos, r or []):
            print("  %s: %d personas" % (os.path.basename(f), len(ps)))
            for p in ps[:12]:
                print("      caja %.2f-%.2f x %.2f-%.2f  segura %.2f  cabeza %s" % (
                    p[0], p[2], p[1], p[3], p[4], "%.2f, %.2f" % (p[6], p[7]) if p[6] is not None else "no se ve"))
            vale("todas con sus 8 datos, de 0 a 1", all(len(p) == 8 and -0.2 <= min(p[:4]) and max(p[:4]) <= 1.2 for p in ps))
    finally:
        ia_local.soltar()
        ia_local.apagar()


if __name__ == "__main__":
    fotos = [a for a in sys.argv[1:] if not a.startswith("--")]
    if fotos:
        con_modelos(fotos)
    else:
        sin_modelos()
        las_cabezas()
        el_juez()
    print("FALLA: %s" % "; ".join(FALLOS) if FALLOS else "Todo bien.")
    sys.exit(1 if FALLOS else 0)

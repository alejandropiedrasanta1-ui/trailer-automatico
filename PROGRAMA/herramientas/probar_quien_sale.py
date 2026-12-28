# -*- coding: utf-8 -*-
"""probar_quien_sale.py - (26-dic) Dos cosas VISTAS en una boda ya armada, sin DaVinci ni material (2 s): que en plena ceremonia no entren tomas de
invitados (armar_ref.sin_los_novios, 3114) y que a quien habla no se le enseñe donde el juez ya lo vio mal (build_trailers, 3115)."""
import os
import sys
import tempfile
import types

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(RAIZ, "herramientas"), os.path.join(RAIZ, "nucleo")]
os.environ.update(TRAILER_LIBERAR="0", TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_DATOS=tempfile.mkdtemp(prefix="quien_sale_"))
import rutas  # noqa: E402,F401
FALLOS = []


def vale(que, bien, dato=""):
    print("  %s %s%s" % ("bien " if bien else "FALLA", que, "" if bien else "  -> %s" % (dato,)))
    if not bien:
        FALLOS.append(que)


def toma(n, hora, novia=1.0, pareja=(), sub=None, momento="IGLESIA"):
    return {"nombre": n, "ruta": n, "tipo": "video", "dur": 60.0, "momento": momento, "hora": "2026-11-14T%s:00" % hora, "prota": bool(pareja),
            "ia_tomas": {"paso": 2.0, "festejada": [1.0] * int(20 * novia) + [0.0] * (20 - int(20 * novia))}, "der": {"pareja": list(pareja), "sub": sub}}


def ceremonia_():
    import armar_ref
    print("En plena ceremonia, los novios:")
    dos = ("novia", "novio")
    misa = [toma("cortejo", "15:52", 0.05, sub="entrada"), toma("la novia entra", "15:57", 0.3, sub="entrada"), toma("votos", "16:22", 1.0, dos, "votos"),
            toma("anillos", "16:26", 1.0, dos, "anillos"), toma("ofrendas", "16:32", 0.09), toma("de espaldas", "16:34", 1.0),
            toma("de rodillas", "16:49", 1.0, dos), toma("salen", "16:58", 1.0, dos, "salida"), toma("gente fuera", "17:26", 0.0, sub="salida")]
    fuera = [i["nombre"] for i in armar_ref.sin_los_novios(misa)]
    vale("los invitados con las ofrendas, fuera; el cortejo, la entrada y la gente a la salida se quedan", fuera == ["ofrendas"], fuera)
    vale("si apenas hay tomas con ellos, no se quita nada", armar_ref.sin_los_novios(misa[2:6]) == [])
    sin = [dict(i, ia_tomas={}) for i in misa]
    vale("sin saber si la novia se ve, tampoco", armar_ref.sin_los_novios(sin) == [])
    vale("ni sin nadie reconocido", armar_ref.sin_los_novios([dict(i, der={}) for i in misa]) == [])


def quien_habla_():
    import bt_suelto
    import juez_plan
    print("Quien habla, solo donde se ve bien:")
    bt = bt_suelto.cargar()
    habla, otra, lejos = toma("la abuela", "18:10", momento="FIESTA"), toma("el baile", "18:20", 1.0, ("novia",), momento="FIESTA"), toma("la mesa", "20:00", momento="FIESTA")
    malos = {"la abuela": set(range(40, 60))}                # de los 20 a los 30 s, una cabeza delante
    juez_plan.malos_sabidos = lambda it, vertical=False: frozenset(malos.get(it["ruta"], ()))
    juez_plan.veredicto = lambda *a, **k: {"malo": False}
    plan = types.SimpleNamespace(vids=[habla, otra, lejos], puede_usar=lambda v: True, utiles=lambda v: [(5.0, 50.0)],
                                 _pieza=lambda v, ini, dur_f: {"tipo": "video", "item": v, "ini": ini, "dur_f": dur_f})
    mal = lambda a, d: bt["_quien_habla_se_ve_mal"](plan, habla, a, d)
    vale("tapada, no; en su parte buena, sí; ni si empieza tapada", mal(22.0, 4.0) and not mal(32.0, 6.0) and mal(29.0, 10.0))
    pieza = lambda it, ini: {"tipo": "video", "item": it, "ini": ini, "dur_f": 96}
    piezas = [pieza(lejos, 6.0), pieza(habla, 33.0), pieza(lejos, 20.0)]
    v = {"item": habla, "ini": 18.0, "fin": 40.0, "pos": 0}
    bt["_misma_toma_en_sincro"](v, piezas, 0, 24 * 22, 24, plan)
    vale("al ponerla a la par de su voz caía en lo tapado: entra otra de ese momento, con uno de los novios", piezas[1]["item"] is otra, piezas[1]["item"]["nombre"])
    v, piezas = dict(v, ini=30.0, fin=52.0), [pieza(lejos, 6.0), pieza(habla, 40.0), pieza(lejos, 20.0)]
    bt["_misma_toma_en_sincro"](v, piezas, 0, 24 * 22, 24, plan)
    vale("donde se ve bien, a la par de su voz como siempre", piezas[1]["item"] is habla and piezas[1].get("sincro") and abs(piezas[1]["ini"] - 34.0) < 0.1, piezas[1])
    habla["der"]["sub"] = lejos["der"]["sub"] = "bendición de la familia"
    v, piezas = dict(v, ini=18.0, fin=40.0), [pieza(otra, 6.0), pieza(habla, 33.0), pieza(otra, 20.0)]
    bt["_misma_toma_en_sincro"](v, piezas, 0, 24 * 22, 24, plan)
    vale("y antes las de su mismo capítulo: bajo una bendición, la bendición", piezas[1]["item"] is lejos, piezas[1]["item"]["nombre"])
    v, piezas = {"item": habla, "ini": 20.0, "fin": 30.0, "pos": 0, "tapada": True}, [pieza(otra, 6.0), pieza(otra, 20.0), dict(pieza(otra, 9.0), en_vivo=True)]
    n = bt["_vestir_voz"](v, piezas, 0, 24 * 10, plan, 24)
    vale("la voz de quien no se puede ver, sobre su mismo capítulo; lo que va en vivo no se toca", n == 1 and piezas[0]["item"] is lejos and
         piezas[2]["item"] is otra, [p["item"]["nombre"] for p in piezas])


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ceremonia_()
    quien_habla_()
    import shutil
    shutil.rmtree(os.environ["TRAILER_DATOS"], ignore_errors=True)
    print("TODO BIEN" if not FALLOS else "FALLAN %d: %s" % (len(FALLOS), "; ".join(FALLOS)))
    sys.exit(1 if FALLOS else 0)

# -*- coding: utf-8 -*-
"""
probar_orden.py - (29-dic, mejoras 3290 a 3295 y 3303) El orden del día en una cámara con la fecha mal puesta y sin GPS, y que el análisis no deje
tomas a medias si la IA grande se cae. Con tomas de mentira: sin IA, sin tarjeta y sin material. Sale con 1 si algo falla.

    python PROGRAMA/herramientas/probar_orden.py
"""
import datetime
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
os.environ["TRAILER_DATOS"] = tempfile.mkdtemp(prefix="orden_")
os.environ.update(TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_LIBERAR="0", CUDA_VISIBLE_DEVICES="-1")
import rutas                                                          # noqa: E402,F401
import analizar_material as am                                        # noqa: E402
import metadatos                                                      # noqa: E402
import reloj_visto                                                    # noqa: E402
import vision_ia                                                      # noqa: E402

MAL = []
metadatos._tipo_evento = lambda: "boda"


def ver(que, bien):
    print("  %s %s" % ("bien" if bien else "MAL ", que))
    if not bien:
        MAL.append(que)


def toma(hora, momento, etiquetas=(), clave="ninguno", frase="", reloj="corregido", **mas):
    return dict({"tipo": "video", "nombre": "V%s.MP4" % hora.replace(":", ""), "ruta": "C:/nada/%s.MP4" % hora.replace(":", ""), "dur": 10.0,
                 "hora": "2026-11-28T%s:00" % hora, "hora_camara": "2026-11-28T%s:00" % hora, "reloj": reloj, "der": {}, "momento": momento,
                 "ia": {"v": 9, "momento": momento, "etiquetas": list(etiquetas), "escena": frase, "detalle": {"clave": clave, "que_pasa": frase}}}, **mas)


print("== 3292: antes del viaje a la iglesia, preparativos")
dia = [toma("14:%02d" % m, "MAQUILLAJE") for m in (47, 49, 55)] + \
      [toma("15:03", "OTRO", ("novia", "exterior")), toma("15:08", "IGLESIA", ("novia",), "salida", "La novia sale del coche mientras un hombre la ayuda a bajar")] + \
      [toma("15:29", "OTRO", ("exterior",))] + [toma("15:%02d" % m, "IGLESIA", ("bancas",)) for m in (32, 40, 50)] + [toma("16:20", "IGLESIA", ("altar",), "anillos")]
n = am._antes_del_viaje(dia)
ver("la camioneta frente a su casa es de los preparativos", n == 2 and [i["ia"]["momento"] for i in dia[3:5]] == ["MAQUILLAJE"] * 2)
ver("lo que ya es de la iglesia no se toca", [i["ia"]["momento"] for i in dia[5:]] == ["OTRO"] + ["IGLESIA"] * 4)
ver("otra vez no cambia nada", am._antes_del_viaje(dia) == 0)
junto = [toma("14:%02d" % m, "MAQUILLAJE") for m in (47, 49, 55)] + [toma("14:58", "OTRO")] + [toma("15:0%d" % m, "IGLESIA", ("altar",)) for m in (1, 4, 7)]
ver("sin un viaje claro (todo en la misma casa) no se toca", am._antes_del_viaje(junto) == 0)
baile = [toma("14:%02d" % m, "MAQUILLAJE") for m in (47, 49, 55)] + [toma("15:10", "FIESTA")] + [toma("15:%02d" % m, "IGLESIA", ("altar",)) for m in (32, 40, 50)]
baile[3]["ia"]["detalle"]["fase"] = "fiesta"
ver("el baile de una cámara mal puesta no se vuelve «preparativos»", am._antes_del_viaje(baile) == 0)
sin_hora = [dict(i, reloj="dudoso") for i in dia]
ver("sin hora de fiar no se toca", am._antes_del_viaje(sin_hora) == 0)

print("== 3292: la frase del coche antes de la boda")
dia[4]["momento"] = "MAQUILLAJE"
f = metadatos._lo_que_se_repite(dia[4], "La novia sale del auto mientras el novio la ayuda a bajar")
ver("sube al auto, y el que maneja es un hombre: «%s»" % f, f == "La novia sube al auto mientras un hombre la ayuda a subir")
dia[4]["der"]["pareja"] = ["novio"]
f = metadatos._lo_que_se_repite(dia[4], "La novia y el novio viajan en un coche")
ver("si su cara dice que es él, se queda: «%s»" % f, "el novio" in f)
dia[-1]["ia"]["detalle"]["que_pasa"] = "Los novios salen del coche"
ver("en la ceremonia no cambia", metadatos._lo_que_se_repite(dia[-1], "La novia sale del coche") == "La novia sale del coche")

print("== 3291: una cámara con la fecha de otro año, en su orden")
P = datetime.datetime.fromisoformat
inicio = lambda i: P(i["hora_camara"])
FASE = lambda h: "MAQUILLAJE" if h < 15.2 else "IGLESIA" if h < 17.2 else "FIESTA"


def camara(corre_h, cada_min, desde=10.7, hasta=20.9):
    out, h = [], desde
    while h < hasta:
        t = P("2026-11-28T00:00:00") + datetime.timedelta(hours=h)
        out.append({"tipo": "video", "hora": t.isoformat(), "hora_camara": (t + datetime.timedelta(hours=corre_h)).isoformat(), "ia": {"momento": FASE(h)}})
        h += cada_min / 60.0
    return out


dron = [{"tipo": "dron", "hora": "2026-11-28T%s:00" % h, "ia": {"momento": FASE(int(h[:2]) + int(h[3:]) / 60.0)}} for h in
        ("13:25", "13:31", "13:32", "13:36", "15:50", "17:55", "17:56", "17:59", "20:22", "20:26", "20:30")]
r = reloj_visto.por_fases(camara(6 - 24 * 354, 8), dron, inicio)
error = abs((r or {}).get("off", 1e12) - (24 * 354 - 6) * 3600) / 60.0
ver("corrida 353 días y 18 h: la pone a %.0f min de su hora" % min(error, 9999), error <= 60)
t0 = time.time()
r = reloj_visto.por_fases(camara(6 - 24 * 354, 0.5), dron * 90, inicio)
error = abs((r or {}).get("off", 1e12) - (24 * 354 - 6) * 3600) / 60.0
ver("con 1.200 tomas, a %.0f min y en %.1f s" % (min(error, 9999), time.time() - t0), error <= 60 and time.time() - t0 < 5)
ver("con pocas tomas no se atreve", reloj_visto.por_fases(camara(5, 60), dron, inicio) is None)
una = [dict(i, ia={"momento": "FIESTA"}) for i in camara(5, 8)]
ver("si todo es fiesta no se atreve", reloj_visto.por_fases(una, dron, inicio) is None)

print("== 3294: los novios quietos en el altar")
import derivados                                                      # noqa: E402


def paso(hora, sub, escena, accion="ritual", quien="novios"):
    i = toma(hora, "IGLESIA")
    i["der"] = {"sub": sub, "sub_mom": "IGLESIA", "escena": {"nombre": escena}}
    i["ia"]["detalle"].update(accion=accion, quien=quien)
    return i


misa = [paso("15:46", "entrada", "entrada a la iglesia"), paso("15:54", "entrada", "entrada a la iglesia"), paso("15:56", "entrada", "ceremonia"),
        paso("16:09", "votos", "ceremonia"), paso("16:16", "anillos", "ceremonia"), paso("16:20", "votos", "ceremonia"),
        paso("16:36", "votos", "ceremonia"), paso("16:37", "votos", "ceremonia", "hablan"), paso("16:41", "salida", "salida de la iglesia")]
n = derivados._paso_y_escena(misa)
ver("se quitan la entrada a media ceremonia y los votos 20 min tras los anillos, y nada más", n == 2 and [i["der"].get("sub") for i in misa] ==
    ["entrada", "entrada", None, "votos", "anillos", "votos", None, "votos", "salida"])
corta = [paso("12:00", "entrada", "ceremonia"), paso("12:09", "votos", "ceremonia")]
ver("si nadie grabó antes la entrada, o no hay anillos, no se toca", derivados._paso_y_escena(corta) == 0)

print("== 3295: una foto derecha no es una toma al revés")
sys.path[:0] = [os.path.join(os.path.dirname(AQUI), c) for c in ("entrega", "armado")]
import renderizar                                                     # noqa: E402
import motor                                                          # noqa: E402


class _Clip:
    def __init__(self, a, b, ruta):
        self.a, self.b, self.ruta = a, b, ruta
    GetStart = lambda self: self.a
    GetEnd = lambda self: self.b
    GetProperty = lambda self, k: 0
    GetMediaPoolItem = lambda self: self
    GetClipProperty = lambda self, k: self.ruta


class _Linea:
    pistas = {1: [_Clip(0, 240, "C:/nada/v1.mp4"), _Clip(240, 480, "C:/nada/foto.jpg"), _Clip(480, 720, "C:/nada/v2.mov")], 2: [_Clip(200, 700, "C:/nada/TEXTO PLANTILLA.png")]}
    GetName = lambda self: "L"
    GetSetting = lambda self, k: "24"
    GetStartFrame = lambda self: 0
    GetTrackCount = lambda self, k: 2
    GetItemListInTrack = lambda self, k, p: self.pistas[p]


class _Resolve:
    GetProjectManager = GetCurrentProject = lambda self: self
    GetTimelineCount = lambda self: 1
    GetTimelineByIndex = lambda self, i: _Linea()


de_antes, dichos = motor.conectar_resolve, []
motor.conectar_resolve = lambda log=None, *a, **k: _Resolve()
marcas = {"L": [11.0, 21.0]}
renderizar._avisar_de_lado(dichos.append, [{"TimelineName": "L"}], {"L": "C:/nada/L.mov"}, {"L": [(11.0, 15.0, 90), (21.0, 25.0, 270)]}, marcas)
ver("la foto no se avisa ni se marca; la toma sí", len(dichos) == 2 and "es una foto" in dichos[0] and "AL REVÉS" in dichos[1] and "0:21" in dichos[1]
    and "0:11" not in dichos[1] and marcas == {"L": [21.0]})


dichos.clear()
renderizar._avisar_de_lado(dichos.append, [{"TimelineName": "L"}], {"L": "C:/nada/L.mov"}, {"L": [(21.0, 25.0, 180)]}, {})
ver("la que parecía boca abajo y se comprobó derecha, ni se menciona", not dichos)
renderizar._avisar_de_lado(dichos.append, [{"TimelineName": "L"}], {"L": "C:/nada/L.mov"}, {"L": [(21.0, 25.0, 180)]}, {"L": [21.0]})
ver("y la que sigue marcada, sí", len(dichos) == 1 and "boca abajo" in dichos[0])


def _sin(*_a, **_k):
    raise RuntimeError("sin DaVinci")


motor.conectar_resolve = _sin
dichos.clear()
renderizar._avisar_de_lado(dichos.append, [], {"L": "C:/nada/L.mov"}, {"L": [(11.0, 15.0, 90)]}, {"L": [11.0]})
ver("sin DaVinci a mano se avisa, como antes", len(dichos) == 1 and "AL REVÉS" in dichos[0])
motor.conectar_resolve = de_antes

print("== 3290: lo que la IA grande dejó sin mirar")
am._clave = os.path.basename
V, I, D = vision_ia.VERSION, vision_ia.INSTANTES_V, vision_ia.INSTANTES_DESDE_S
cache = {"a": {"tipo": "video", "dur": D + 9.0, "ia": {"v": V, "instantes_v": I}}, "b": {"tipo": "video", "dur": D + 9.0, "ia": {"v": V}},
         "c": {"tipo": "video", "dur": D + 9.0}, "d": {"tipo": "video", "dur": 1.0, "ia": {"v": V, "instantes_v": I}}, "e": {"tipo": "video", "dur": 9.0, "error": "x"}, "f": {"tipo": "foto"}}
lista = [("foto" if k == "f" else "video", k) for k in cache]
ver("la vista a medias y la no vista, y nada más", [r for _t, r in am._sin_mirar(cache, lista, vision_ia)] == ["b", "c"])
hechas, dichos = [], []


def _ver(c, _l, _log):
    hechas.append(1)
    for d in c.values():
        if d["tipo"] == "video" and not d.get("error") and len(hechas) > 1:
            d["ia"] = {"v": V, "instantes_v": I}


vision_ia.que_vuelva, vision_ia.modo_vista, vision_ia.solo_grande, am._ver_con_ia = (lambda log=None: True), (lambda: "grande"), (lambda: True), _ver
am._lo_que_quedo(cache, lista, dichos.append)
ver("se intenta otra vez, y si vuelve a fallar, una más", len(hechas) == 2 and not am._sin_mirar(cache, lista, vision_ia))
ver("y se dice cuántas eran", len(dichos) == 2 and "2 tomas" in dichos[0])
hechas.clear()
am._lo_que_quedo(cache, lista, dichos.append)
ver("con todo mirado no se enciende nada", not hechas and len(dichos) == 2)

print("== 3303: la fiesta de noche también se mira")
import florence                                                       # noqa: E402
import receta                                                         # noqa: E402


def noche(cuadros, instantes=(), **ia):
    return {"tipo": "video", "dur": 12.0, "ia": dict({"v": V, "instantes_v": I, "medidas_v": am.MEDIDAS_V, "instantes": [list(x) for x in instantes],
                                                     "detalle": {"ia": "12B", "v": vision_ia.DETALLE_V, "cuadros": [[float(i), c] for i, c in enumerate(cuadros)]}}, **ia)}


vieja, limpia = noche(["borrosa"] * 6), noche(["bien"] * 4 + ["borrosa"] * 2)
ver("la toma «borrosa» por la nota vieja se vuelve a mirar, y la que se veía bien no", am._borrosa_por_la_nota(vieja) and not am._borrosa_por_la_nota(limpia))
florence.SIN_TRADUCIR["si"] = True
ver("al armar, ninguna: lo ya analizado solo se arma", not am._borrosa_por_la_nota(vieja) and not am._falta_la_noche(vieja))
florence.SIN_TRADUCIR["si"] = False
vieja["ia"]["detalle"]["noche_v"] = am.NOCHE_V
ver("y una sola vez, aunque siga borrosa", not am._borrosa_por_la_nota(vieja))
S_ = vision_ia.SIN_MIRAR
cache = {"a": noche(["bien"], [(1.5, [], None, S_), (4.5, [], None, S_)]), "b": noche(["bien"], [(1.5, [], None, S_)]), "c": noche(["bien"], [(1.5, [], True, "")])}
receta_de_antes, am._receta = am._receta, lambda: (type("R", (), {"tramos_fuera": staticmethod(lambda vs, tipo: ({"b": [(0.0, 12.0)]}, set()))}), "boda")
lista = [("video", k) for k in cache]
ver("lo que se quedó sin mirar y hoy se miraría, sí; lo que sigue fuera, no", [r for _t, r in am._saltados_por_mirar(cache, lista, vision_ia)] == ["a"])
ver("y lo que sigue fuera no se pregunta cada vez", not am._falta_la_noche(cache["b"]))
florence.SIN_TRADUCIR["si"] = True
ver("al armar, tampoco", not am._saltados_por_mirar(cache, lista, vision_ia))
florence.SIN_TRADUCIR["si"] = False
am._receta = receta_de_antes


def filmada(nombre, camara, nit, **ia):
    n_ = 60
    return {"tipo": "video", "nombre": nombre, "ruta": "C:/nada/" + nombre, "dur": 30.0, "fps": 30.0, "ancho": 3840, "alto": 2160, "horizontal": True, "camara": camara,
            "hora": "2026-11-28T20:00:00", "momento": "FIESTA", "calidad": [0.7] * n_, "temblor": [0.1] * n_, "color": [[0.4, 0.1, 0.3, 0.4, 0.4, 0.4, 0.2]] * n_, "oscuros": [],
            "vista": {"nit": [nit] * n_, "nitz": [nit] * n_, "con": [0.2] * n_, "quem": [0.0] * n_, "eje": [0.3] * n_, "giro": [5] * n_, "pico": [0.15] * n_, "pan": [[0.0, 0.0]] * n_},
            "ia": dict({"v": V, "util": True, "momento": "FIESTA", "etiquetas": ["novia"], "belleza": 6}, **ia)}


ts = [1.5 + 3 * i for i in range(10)]
dia = filmada("DIA.MP4", "CINE", 40.0)
baile = filmada("BAILE.MP4", "CEL", 8.0, instantes=[[t_, [], True, ""] for t_ in ts], instantes_v=I, instantes_con="gemma-4-12b", instantes_dicho={"%.1f" % t_: [8, "los novios bailan"] for t_ in ts},
                detalle={"ia": "12B", "v": 2, "cuadros": [[2.5 * i, "borrosa"] for i in range(12)], "sirve": True, "mala": False, "inicio": True, "final": True})
r = receta.cortes([dia, baile], "boda")
bueno = sum(b - a for q, c in r.items() if "baile" in q for a, b in c["buenos"])
ver("el baile que la IA vio bien cuadro a cuadro no lo tira la nota vieja (%.0f s buenos de 30)" % bueno, bueno >= 25)

print("TODO BIEN" if not MAL else "MAL: %d" % len(MAL))
sys.exit(1 if MAL else 0)

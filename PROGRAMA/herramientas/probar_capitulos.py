# -*- coding: utf-8 -*-
"""
probar_capitulos.py - (25-dic, mejora 3064) Los capítulos del día que se escapaban, con tomas de mentira: sin IA, sin tarjeta y sin
material. Dice «bien» o «MAL» de cada regla de derivados._subs_con_testigos y _misma_escena, y sale con 1 si alguna falla.

    python PROGRAMA/herramientas/probar_capitulos.py
"""
import datetime
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
os.environ.setdefault("TRAILER_DATOS", tempfile.mkdtemp(prefix="capitulos_"))
os.environ.update(TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_LIBERAR="0")
import rutas                                                          # noqa: E402,F401
import numpy as np                                                    # noqa: E402
import analizar_material                                              # noqa: E402
import derivados                                                      # noqa: E402
import frases_capitulo                                                # noqa: E402
import ia_tomas                                                       # noqa: E402

FRASES, HUELLAS, MAL = {}, {}, []
derivados._tipo_evento = lambda: "boda"
analizar_material._clave = os.path.basename
ia_tomas.leer_huellas_dino3 = lambda: HUELLAS
frases_capitulo.partes = lambda items, *a: {id(it): FRASES[it["nombre"]] for it in items if it["nombre"] in FRASES}


def toma(nombre, hora, dur, momento, clave="ninguno", accion="nada", quien="novios", ve=(), clip=None, frases=None, sitio=None):
    """ve: lo que la 12B ve en cada cuadro suelto · clip: (momento clave, parte de la toma) · sitio: dónde está (DINOv3)."""
    fase = {"IGLESIA": "ceremonia", "FIESTA": "recepcion"}[momento]
    it = {"tipo": "video", "nombre": nombre, "ruta": "C:/nada/" + nombre, "dur": float(dur), "momento": momento, "der": {},
          "hora": "2026-01-10T" + hora, "origen_hora": "camara",
          "ia": {"v": 1, "etiquetas": [], "instantes": [[1.5 + 3 * k, [e] if e else [], True, ""] for k, e in enumerate(ve)],
                 "detalle": {"fase": fase, "clave": clave, "accion": accion, "quien": quien}},
          "ia_tomas": {"paso": 2.0, "clave": [[2.0 * k, clip[0], 0.9] for k in range(int(dur / 2 * clip[1]))] if clip else []}}
    if frases is not None:
        base = dict.fromkeys(frases_capitulo.GRUPOS, 0.0)
        base.update(frases)
        FRASES[nombre] = dict(base, _mama=-2.0, _grupo=0.0, _ts=[], _t={g: [] for g in base})
    if sitio is not None:
        v = np.zeros((3, 64), np.float32)
        v[:, sitio] = 1.0
        HUELLAS[nombre] = ([0.0, 2.0, 4.0], v)
    return it


def capitulos(items, encendida=True):
    os.environ["TRAILER_MEJORA_3064"] = "1" if encendida else "0"
    for it in items:
        it["der"] = {}
    derivados._subcapitulos(items)
    return {it["nombre"]: it["der"].get("sub") for it in items}


def ver(que, bien, dio=""):
    print("  %s  %s%s" % ("bien" if bien else "MAL ", que, "" if bien else "   -> %s" % (dio,)))
    if not bien:
        MAL.append(que)


def brindis(nombre, hora, dur, sitio):
    return toma(nombre, hora, dur, "FIESTA", "brindis", "ritual", ve=["brindis"] * 4, clip=("brindis", 0.6), sitio=sitio)


def baile(nombre, hora, dur=60, **k):
    return toma(nombre, hora, dur, "FIESTA", "primer_baile", "bailan", ve=["primer_baile"] * 5,
                frases={"primer": 0.7}, **k)


print("La misma escena (brindis, ramo, liga, pastel, hora loca):")
e = [toma("a", "19:10:00", 2, "FIESTA", sitio=1), toma("b", "19:10:10", 2, "FIESTA", sitio=1), brindis("c", "19:10:25", 30, 1),
     toma("otro sitio", "19:11:10", 5, "FIESTA", sitio=2), toma("tarde", "19:20:00", 5, "FIESTA", sitio=1),
     toma("sin mirar", "19:11:20", 5, "FIESTA")]
r = capitulos(e)
ver("la toma corta de al lado, igual a la vista, es del brindis", r["b"] == "brindis", r)
ver("y la de antes, por la de en medio", r["a"] == "brindis", r)
ver("en otro sitio, no", r["otro sitio"] is None, r)
ver("nueve minutos después, no", r["tarde"] is None, r)
ver("sin huella guardada no se inventa", r["sin mirar"] is None, r)
ver("apagada, como antes", capitulos(e, False)["b"] is None)
e = [toma("bailan", "19:10:00", 20, "FIESTA", accion="bailan", frases={"parejas": 0.8}, sitio=1), brindis("c", "19:10:25", 30, 1)]
ver("quien baila junto al brindis sigue bailando", capitulos(e)["bailan"] == "baile libre", capitulos(e))

print("El primer baile:")
e = [baile("vals", "20:00:00"), toma("solos", "20:02:00", 70, "FIESTA", "ninguno", "bailan", ve=["baile"] * 5, frases={"primer": 0.6}),
     toma("familia", "20:06:00", 90, "FIESTA", "ninguno", "posan", ve=["primer_baile"] * 5, frases={"parejas": 0.6, "primer": 0.06})]
r = capitulos(e)
ver("los novios bailando solos, aunque la 12B dijera solo «bailan»", r["solos"] == "primer baile", r)
ver("la familia de pie con las copas, no", r["familia"] is None, r)
ver("apagada, como antes: ahí decía «primer baile»", capitulos(e, False)["familia"] == "primer baile", capitulos(e, False))
e = [toma("regalos", "20:30:00", 16, "FIESTA", "ninguno", "bailan", frases={"regalos": 0.4, "parejas": 0.2}),
     toma("baile", "20:40:00", 16, "FIESTA", "ninguno", "bailan", frases={"parejas": 0.5, "baile": 0.3})]
r = capitulos(e)
ver("una fila con regalos no es un baile", r["regalos"] is None and r["baile"] == "baile libre", r)

print("La salida de la iglesia:")
e = [toma("rito %d" % k, "16:%02d:00" % (10 + 5 * k), 30, "IGLESIA", "votos", "ritual", ve=["votos"]) for k in range(4)] + [
    toma("pasillo", "16:30:00", 60, "IGLESIA", "salida", "caminan"), toma("puerta", "16:52:00", 20, "IGLESIA", "salida", "caminan"),
    toma("un invitado", "16:31:30", 10, "IGLESIA", "salida", "caminan", "invitados"),
    toma("jardin", "17:50:00", 40, "IGLESIA", "salida", "caminan")]
r = capitulos(e)
ver("los novios por el pasillo, con todo el rito detrás", r["pasillo"] == "salida", r)
ver("y por la puerta, tras las fotos en el altar", r["puerta"] == "salida", r)
ver("un invitado que se va, no", r["un invitado"] is None, r)
ver("la llegada al jardín, hora y media después, tampoco", r["jardin"] is None, r)
ver("y de pie ante el altar siguen sin ser los votos", not any(r["rito %d" % k] for k in range(4)), r)
civil = e[:4] + [toma("burbujas", "16:26:30", 30, "FIESTA", "entrada", "caminan", ve=["entrada"] * 5),
                 toma("al salon", "18:30:00", 30, "FIESTA", "entrada", "caminan", ve=["entrada"] * 5)]
r = capitulos(civil)
ver("en una boda civil, recién casados y ya caminando, salen aunque la 12B diga «entrada»", r["burbujas"] == "salida", r)
ver("y dos horas después sí es la entrada al salón", r["al salon"] == "entrada", r)
e.append(toma("rito tarde", "16:40:00", 30, "IGLESIA", "votos", "ritual", ve=["votos"]))
ver("caminando a media misa, no", capitulos(e)["pasillo"] is None, capitulos(e))

print("La firma:")
e = [toma("firman", "11:00:00", 8, "IGLESIA", "firma", "ritual"), toma("de pie", "11:01:00", 8, "IGLESIA", "votos", "ritual")]
r = capitulos(e)
ver("si la 12B dice que firman, firman", r["firman"] == "firma" and r["de pie"] is None, r)
ver("apagada, como antes: sin capítulo", capitulos(e, False)["firman"] is None, capitulos(e, False))

print("Todo bien." if not MAL else "%d MAL" % len(MAL))
sys.exit(1 if MAL else 0)

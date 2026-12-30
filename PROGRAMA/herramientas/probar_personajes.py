# -*- coding: utf-8 -*-
"""probar_personajes.py - (29-dic, mejora 3298) Quién es cada persona que se repite y los momentos clave, con tomas y respuestas de mentira: sin IA,
sin tarjeta y sin material. 1 s; sale con 1 si algo falla.

    python PROGRAMA/herramientas/probar_personajes.py
"""
import os
import sys
import tempfile

PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROG, "nucleo"))
os.environ["TRAILER_DATOS"] = tempfile.mkdtemp(prefix="personajes_")
os.environ.update(TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_LIBERAR="0", CUDA_VISIBLE_DEVICES="-1")
import rutas                                                          # noqa: E402
import carpeta_material                                               # noqa: E402
import derivados_personas                                             # noqa: E402
import metadatos                                                      # noqa: E402
import personajes as pj                                               # noqa: E402

MAL, TIPO = [], ["boda"]
metadatos._tipo_evento = lambda: TIPO[0]
os.makedirs(rutas.ANALISIS, exist_ok=True)


def ver(que, bien):
    print("  %s %s" % ("bien" if bien else "MAL ", que))
    if not bien:
        MAL.append(que)


def foto(n, hora, caras, momento="IGLESIA", sub=None, **mas):
    d = {"pareja": [p for p, q in (("novia", "Persona 1"), ("novio", "Persona 2")) if q in caras]}
    if sub:
        d["sub"] = sub
    return dict({"tipo": "foto", "nombre": "FOTO %03d.jpg" % n, "nombre_original": "%d.jpg" % n, "ruta": "C:/nada/%d.jpg" % n, "hora": "2026-11-14T%s:00" % hora,
                 "momento": momento, "caras": caras, "der": d, "ia": {}, "mirada": {"ojos": "abiertos", "sonrie": n % 2 == 0}}, **mas)


def video(n, hora, sub, momento="IGLESIA", caras=("Persona 1", "Persona 2"), **det):
    i = foto(n, hora, list(caras), momento, sub)
    i.update(tipo="video", nombre="VIDEO HORIZONTAL %03d A-ROLL (TOMA PRINCIPAL) - X.MP4" % n, dur=20.0, ia={"belleza": 7, "detalle": dict({"veredicto": "buena"}, **det)})
    i["der"]["mejor_s"] = 65.0
    return i


# el papá (3) y la mamá (4) del novio en las fotos de pocos; el hermano (5), joven, en todas; el sacerdote (6); una niña (7)
N, V, P, M, H, S, B = ("Persona %d" % k for k in range(1, 8))
items = [foto(k, "16:%02d" % k, [N, V, P, M]) for k in range(8)] + [foto(10 + k, "17:%02d" % k, [V, P, M, H]) for k in range(6)] + \
        [foto(20 + k, "15:%02d" % (20 + k), [V, H]) for k in range(10)] + [foto(30 + k, "16:%02d" % (30 + k), [N, V, S]) for k in range(9)] + \
        [foto(40 + k, "15:%02d" % (40 + k), [N, B]) for k in range(9)] + [foto(60 + k, "12:%02d" % k, [N], "MAQUILLAJE") for k in range(12)] + \
        [foto(80, "18:00", [N, V, "Persona 90"], "FIESTA")]
derivados_personas.evento = lambda its, tipo=None: {"pareja": [{"persona": N, "papel": "novia"}, {"persona": V, "papel": "novio"}], "familia": [],
                                                     "lados": {P: "de parte del novio", M: "de parte del novio", H: "de parte del novio"}}

print("== sin haber preguntado a la IA")
pj.aplicar(items)
ver("los novios salen una sola vez, no también como «Persona 1»", metadatos._personas_campo(items[0], items[0]["caras"])[:2] == ["Novia", "Novio"])
ver("la cara suelta de un invitado no se nombra", "Persona 90" not in metadatos._personas_campo(items[-1], items[-1]["caras"]))

print("== con lo que vio la IA")
DICE = {P: ("hombre", "mayor", "traje negro y corbata azul", "ninguno"), M: ("mujer", "mayor", "vestido turquesa", "ninguno"), H: ("hombre", "joven", "traje gris", "ninguno"),
        S: ("hombre", "adulto", "sotana blanca", "sacerdote o pastor"), B: ("mujer", "niño", "vestido blanco", "ninguno")}


def guarda(quienes):
    import json
    g = pj._gente(items)
    with open(pj._ruta(), "w", encoding="utf-8") as f:
        json.dump({"version": pj.V, "personas": [dict(zip(("sexo", "edad", "ropa", "oficio"), quienes[p]), archivos=[pj._id(i) for i in g[p]], foto=pj._id(g[p][0]), persona=p) for p in quienes]}, f)


guarda(DICE)
pj.aplicar(items)
es = {x["persona"]: x["es"] for x in pj.reparto(items)}
ver("el papá y la mamá, por las fotos de pocos, como probables", es[P] == "papá del novio (probable)" and es[M] == "mamá del novio (probable)")
ver("el hermano no: se le describe", es[H] == "hombre joven de traje gris")
ver("el sacerdote, por su ropa", es[S] == "sacerdote")
ver("la niña, descrita", es[B] == "niña de vestido blanco")
ver("van en los metadatos de la foto", metadatos._personas_campo(items[0], items[0]["caras"]) == ["Novia", "Novio", "Papá del novio (probable)", "Mamá del novio (probable)"])
otras = [dict(i, caras=[{P: "Persona 7", B: "Persona 3"}.get(c, c) for c in i["caras"]], nombre="OTRO " + i["nombre"]) for i in items]
ver("si las caras se numeran de otra forma y los archivos cambian de nombre, se las reconoce", {p: f["sexo"] + " " + f["edad"] for p, f in pj._fichas(
    pj._leer(), pj._gente(otras), ["Persona 7", "Persona 3", M]).items()} == {"Persona 7": "hombre mayor", "Persona 3": "mujer niño", M: "mujer mayor"})
guarda(dict(DICE, **{H: ("hombre", "adulto", "traje gris", "ninguno")}))
igual = [foto(100 + k, "19:%02d" % k, [V, H, M], "FIESTA") for k in range(9)]
ver("si hay dos hombres igual de probables, no se elige: se describe", "papá" not in " ".join(x["es"] for x in pj.reparto(items + igual)))
guarda(DICE)

print("== los momentos clave")
dia = items + [video(1, "15:50", "entrada"), foto(200, "15:51", [N], sub="entrada"), video(2, "16:20", "anillos"), video(3, "18:40", "entrada", "FIESTA"),
               video(4, "18:50", "baile con la mamá", "FIESTA", (V, M)), foto(201, "19:30", [N], "FIESTA", "beso"), video(5, "21:10", "ramo", "FIESTA", (N,))]
pj.aplicar(dia)
ms = pj.momentos(dia)
ver("en orden, y la entrada a la iglesia y a la fiesta aparte: %s" % [m["que"] for m in ms],
    [m["que"] for m in ms] == ["Entrada a la iglesia", "Anillos", "Entrada a la fiesta", "Baile con la mamá", "Ramo"])
ver("una foto suelta no hace un momento", not any(m["que"] == "Beso" for m in ms))
ver("dice quién sale: %s" % ms[3]["quienes"], "Novio" in ms[3]["quienes"] and "Mamá del novio (probable)" in ms[3]["quienes"])
t = "\n".join(pj.lineas(dia))
ver("se lee en el resumen, con su mejor segundo", "MOMENTOS CLAVE" in t and "VIDEO HORIZONTAL 001 en 1:05" in t and "PERSONAJES PRINCIPALES" in t and "Papá del novio (probable) · hombre mayor de traje negro" in t)
c = "\n".join(carpeta_material.contexto(dia))
ver("y en el RESUMEN no se repite lo de antes", "QUIÉN SALE" not in c and "MOMENTOS CLAVE" in c)

print("== y si no toca")
TIPO[0] = "boda"
f = metadatos.frase_de({"tipo": "video", "momento": "MAQUILLAJE", "ia": {"escena": "Una mujer maquilla a la festejada", "detalle": {"que_pasa": "Una mujer maquilla a la festejada"}}})
ver("en una boda no hay «festejada»: «%s»" % f, "novia" in f and "festejada" not in f)
os.environ["TRAILER_MEJORA_3298"] = "0"
pj.aplicar(dia)
ver("apagada, como antes", not any((i.get("der") or {}).get("personajes") for i in dia) and pj.lineas(dia) == [] and "QUIÉN SALE" in "\n".join(carpeta_material.contexto(dia)))
print("TODO BIEN" if not MAL else "MAL: %d" % len(MAL))
sys.exit(1 if MAL else 0)

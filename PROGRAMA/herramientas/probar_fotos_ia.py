# -*- coding: utf-8 -*-
"""probar_fotos_ia.py - (29-dic, mejoras 3240 y 3242) La IA grande mira cada foto una vez, y quién mira a quién. Con fotos y respuestas
inventadas (sin material de nadie, sin tarjeta, sin IA y sin DaVinci), en segundos:

    python PROGRAMA/herramientas/probar_fotos_ia.py

Mira: 1) de quién es la frase; 2) que cada foto se pregunta una vez, las de una ráfaga heredan y la segunda pasada pregunta 0; 3) que
cortarla a medias no pierde nada; 4) que un evento ya analizado conserva todo lo que tenía; 5) las miradas: solo lo seguro; 6) la frase
de los videos (mejora 3243)."""
import copy
import os
import sys
import tempfile

CASA = tempfile.mkdtemp(prefix="fotos_ia_")
os.environ.update(TRAILER_DATOS=CASA, TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_LIBERAR="0", TRAILER_AVISOS="0")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402
import boveda  # noqa: E402
import carpeta_evento  # noqa: E402
import derivados  # noqa: E402
import fotos_ia as F  # noqa: E402
import metadatos as M  # noqa: E402
import miradas_ia as G  # noqa: E402
import quien_es  # noqa: E402
import vision_ia  # noqa: E402

os.makedirs(rutas.ANALISIS, exist_ok=True)
M._TIPO.update(t=9e18, v="boda")
apagadas, fallas, preguntadas = set(), [], []
M._mejora = F._mejora = G._mejora = lambda n: n not in apagadas


def bien(que, es, debe=True):
    if es != debe:
        fallas.append(que)
    print("%s %s: %s%s" % ("bien " if es == debe else "MAL  ", que, str(es)[:160], "" if es == debe else "   (debía: %s)" % (debe,)))


def foto(n, seg=0, **der):
    ruta = os.path.join(CASA, "FOTO %03d.jpg" % n)
    with open(ruta, "wb") as f:
        f.write(b"x" * (100 + n))
    return {"tipo": "foto", "ruta": ruta, "nombre": os.path.basename(ruta), "nombre_original": "C%03d.JPG" % n, "momento": der.pop("momento", "FIESTA"),
            "hora": "2026-11-14T20:%02d:%02d" % (n, seg), "florence": {"en": "The image shows a man and woman dancing."},
            "mirada": der.pop("mirada", {}), "caras": der.pop("caras", []), "der": dict({"n_caras": 2}, **der)}


def contesta(it, ref, base=None, log=None):
    preguntadas.append(it["nombre"])
    return F.lo_dicho({"que_pasa": "la novia baila con %s." % it["nombre"][5:8], "quienes": "la novia de blanco | otra", "detalle": "",
                       "gesto": "alegría", "por_que": "caras alegres", "nota": 8, "plano": "medio", "objetos": ["ramo", "nave", "ramo"]})


F.preguntar, F._lista = contesta, lambda log: True
F.ropa_de = lambda it, items, log=None: {"novia": "vestido blanco", "novio": "traje azul"}
quien_es.referencias = lambda items: (items[0], None)
vision_ia._foto = lambda ruta, lado=None: "foto"

print("== 1) de quién es la frase")
dicho = {"q": "La novia da de beber a una invitada mirando a la cámara", "obj": ["copa"]}
bien("la de la IA", M.frase_de(foto(1, foto_ia=dicho)), "La novia da de beber a una invitada mirando a la cámara")
bien("la mirada manda sobre «a la cámara»", M.frase_de(foto(1, foto_ia=dicho, mirada={"mira": False})), "La novia da de beber a una invitada")
bendice = dict(foto(1, foto_ia=dicho, sub="bendición de la familia"), florence={"en": "The image shows a group of people standing in a room."})
bien("en la bendición manda el capítulo", M.frase_de(bendice) == M._frase_foto(bendice) and "invitada" not in M.frase_de(bendice))
sin = foto(1)
bien("sin la IA, la de reglas", M.frase_de(sin) == M._frase_foto(sin) and bool(M.frase_de(sin)))
vista = dict(foto(1, foto_ia=dicho), ia={"escena": "La novia sonríe con su ramo"})
bien("la que vio en el análisis se queda con su frase", M.frase_de(vista), "La novia sonríe con su ramo")
apagadas.add(3240)
bien("apagada, la de reglas", M.frase_de(foto(1, foto_ia=dicho)), M._frase_foto(sin))
apagadas.clear()
bien("de lo que contesta solo queda lo que vale", contesta(sin, None),
     {"v": F.V, "q": "La novia baila con 001", "quienes": "la novia de blanco / otra", "gesto": "alegría", "porque": "caras alegres", "plano": "medio",
      "obj": ["ramo"], "nota": 8})

bien("el que se reconoce tiene nombre", M._el_reconocido(foto(1, pareja=["novio"]), "Un hombre de traje azul y una mujer de vestido verde posan"),
     "El novio y una mujer de vestido verde posan")
bien("con dos hombres no se sabe cuál es", M._el_reconocido(foto(1, pareja=["novio"]), "Un hombre saluda a otro hombre"), "Un hombre saluda a otro hombre")
bien("ni si salen los dos novios", M._el_reconocido(foto(1, pareja=["novia", "novio"]), "Un hombre camina"), "Un hombre camina")
maq = lambda q: M._el_reconocido(foto(1, pareja=["novia"], momento="MAQUILLAJE"), q)        # noqa: E731
bien("a quien peinan es la novia", maq("Una mujer de negro peina el cabello de una mujer de vestido azul"), "Una mujer de negro peina el cabello de la novia")
bien("novia solo hay una", M._el_reconocido(foto(1), "Una niña abraza a una novia"), "Una niña abraza a la novia")
bien("la pregunta lleva su ropa y ninguna otra foto", all(x in F.PROMPT for x in ("%(novia)s", "%(novio)s")) and "imagen 1" not in F.PROMPT)

print("== 2) una vez por foto")
items = [foto(n) for n in range(1, 9)]
for i, mejor in ((3, False), (4, True), (5, False)):                 # la 4, la 5 y la 6: una ráfaga
    items[i]["der"].update(rafaga=1, rafaga_n=3, mejor_de_rafaga=mejor)
preguntadas.clear()
bien("ocho fotos, tres de una ráfaga: seis preguntas", F.mirar(items, None), 6)
bien("de la ráfaga, la mejor", [n for n in preguntadas if n[5:8] in ("004", "005", "006")], ["FOTO 005.jpg"])
bien("la segunda pasada", (F.mirar(items, None), len(preguntadas)), (0, 6))
F.aplicar(items)
bien("las demás de la ráfaga heredan", items[3]["der"]["foto_ia"]["q"], "La novia baila con 005")
items[4]["der"]["mejor_de_rafaga"], items[5]["der"]["mejor_de_rafaga"] = False, True
bien("si cambia la mejor, no se vuelve a preguntar", len(F.faltan(items)), 0)
items.append(foto(9))
bien("una foto nueva: solo ella", F.mirar(items, None), 1)
fila = carpeta_evento.filas_de([items[0]])[0]
bien("TOMAS.csv: una casilla por columna", len(fila), len(carpeta_evento.COLUMNAS))
bien("…y dice los objetos", fila[carpeta_evento.COLUMNAS.index("objetos (IA)")], "ramo")
bien("el velo puesto no es para buscar; el de un detalle, sí", [F.objetos(foto(1, foto_ia={"q": "x", "obj": ["velo", "copa"], "plano": p}), True)
                                                                 for p in ("medio", "detalle")], [["copa"], ["velo", "copa"]])
bien("los metadatos lo cuentan", "LO QUE VIO LA IA: sale: la novia de blanco" in M.campos_de(items[0], None, [], {}, {})["comentario"])
bien("viaja con el material", {("fotos_ia.json", "fotos"), ("miradas_fotos.json", "fotos")} <= set(boveda.CACHES_MEDIDAS))

print("== 3) cortada a medias")
otras, cuantas = [foto(n) for n in range(20, 40)], []


def para():
    cuantas.append(1)
    if len(cuantas) > 6:
        raise rutas.Detenido()


def lenta(*a, **k):
    __import__("time").sleep(0.05)
    return contesta(*a, **k)


de_verdad, F.preguntar, rutas.revisar_parada = rutas.revisar_parada, lenta, para
try:
    F.mirar(otras, None)
    bien("se corta", False)
except rutas.Detenido:
    bien("se corta", True)
rutas.revisar_parada, quedan = de_verdad, len(F.faltan(otras))
bien("lo hecho queda guardado", 0 < quedan < 20)
bien("y sigue donde iba", F.mirar(otras, None), quedan)
F.preguntar = lambda *a, **k: False
raras = [foto(n) for n in range(50, 60)]
bien("si la IA no contesta, para y quedan todas para otro día", (F.mirar(raras, None), len(F.faltan(raras))), (0, 10))
F.preguntar = lambda *a, **k: None
F.mirar(raras, None)
bien("una respuesta rota no se pregunta cada vez", len(F.faltan(raras)), 0)

print("== 4) lo ya analizado se queda igual")
antes = [foto(n) for n in range(1, 9)]
apagadas.update((3240, 3242))
derivados.aplicar(antes)
apagadas.clear()
ahora = [foto(n) for n in range(1, 9)]
derivados.aplicar(ahora)
sin_lo_nuevo = copy.deepcopy(ahora)
for i in sin_lo_nuevo:
    (i.get("der") or {}).pop("foto_ia", None)
    if not i.get("der"):
        i.pop("der", None)
bien("solo se suma lo nuevo", sin_lo_nuevo, antes)
bien("…y se suma en las seis que se miraron", sum(bool((i.get("der") or {}).get("foto_ia")) for i in ahora), 6)

print("== 5) quién mira a quién")
ella, el, otra = [.2, .3, .1, .15, "novia"], [.6, .3, .1, .15, "novio"], [.8, .1, .08, .1, "otra"]
a_el, a_ella = [.65, .37, .9, .99], [.25, .37, .9, .99]
f = lambda m: G.frase({"tipo": "foto", "der": {"miradas": m}})        # noqa: E731
bien("los dos se miran", f(G.quien_a_quien([ella, el, otra], [a_el, a_ella, [.5, .9, .9, .99]])), "la novia y el novio se miran")
bien("ella lo mira y otra persona a ella", f(G.quien_a_quien([ella, el, otra], [a_el, [.5, .9, .9, .99], a_ella])),
     "la novia mira al novio; una persona mira a la novia")
bien("lo dudoso se calla", G.quien_a_quien([ella, el], [[.65, .37, .3, .99], [.25, .37, .9, .5]]), [])
bien("a una invitada no se dice: puede ser él, de lado", G.quien_a_quien([ella, otra], [[.84, .15, .9, .99], [.5, .9, .9, .99]]), [])
bien("una sola persona y el novio sin aparecer, tampoco", G.quien_a_quien([ella, otra], [[.5, .9, .9, .99], a_ella]), [])
bien("entre invitados no se dice", G.quien_a_quien([otra, [.5, .1, .08, .1, "otra"]], [[.54, .15, .9, .99], [.84, .15, .9, .99]]), [])
bien("sin su IA, nada", G.mirar(items, None), 0)
print("== 6) la frase de los videos, con lo que se repite (3243)")


def toma(frase, dichos, momento="FIESTA", **der):
    return {"tipo": "video", "momento": momento, "dur": 20.0, "der": der, "ia": {"escena": frase, "instantes_dicho": {
        str(k): [7, t] for k, t in enumerate(dichos)}}}


mesa, corta, otro = "Los novios están frente a una mesa con el pastel", "novios cortando el pastel", "gente en una fiesta"
bien("lo de su capítulo", M.frase_de(toma(mesa, [corta, otro, corta], sub="pastel")), "Los novios cortan el pastel")
bien("un solo instante de muchos no basta", M.frase_de(toma(mesa, [corta] + [otro] * 9, sub="pastel")), mesa)
bien("fuera de su capítulo, tampoco", M.frase_de(toma("Los novios sonríen en la fiesta", ["novios brindando"] * 3, sub="baile libre")),
     "Los novios sonríen en la fiesta")
bien("si la frase habla de otros, no se toca", M.frase_de(toma("Una mujer sirve a los invitados", [corta] * 3, sub="pastel")),
     "Una mujer sirve a los invitados")
bien("canta, no habla", M.frase_de(toma("Un hombre habla por micrófono en un escenario", ["hombre cantando", otro])),
     "Un hombre canta por micrófono en un escenario")
bien("en su casa se sube", M.frase_de(toma("La novia sale de una camioneta con su familia", [otro], "MAQUILLAJE", lugar_es="Casa")),
     "La novia sube a una camioneta con su familia")
bien("en la iglesia se baja", M.frase_de(toma("La novia baja de una camioneta con su familia", [otro], "IGLESIA")),
     "La novia baja de una camioneta con su familia")
apagadas.add(3243)
bien("apagada, como antes", M.frase_de(toma(mesa, [corta] * 3, sub="pastel")), mesa)
apagadas.clear()
print("\n%s" % ("TODO BIEN" if not fallas else "FALLAN %d: %s" % (len(fallas), "; ".join(fallas))))
sys.exit(1 if fallas else 0)

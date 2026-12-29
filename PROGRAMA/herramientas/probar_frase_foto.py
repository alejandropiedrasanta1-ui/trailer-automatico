# -*- coding: utf-8 -*-
"""probar_frase_foto.py - (28-dic, mejoras 3230 y 3231) Las frases de las fotos no inventan y dicen por qué sirven. Con fotos inventadas (sin
material de nadie, sin tarjeta y sin DaVinci), en segundos:

    python PROGRAMA/herramientas/probar_frase_foto.py

Mira: 1) lo que dice cada foto en el baile, el brindis, el pastel y la iglesia; 2) el porqué de las estrellas, y que lo dudoso se calla; 3) que una foto ya
escrita no se vuelve a escribir solo porque cambió el resto del evento; 4) que con las mejoras apagadas todo queda como antes."""
import os
import sys
import tempfile

os.environ.update(TRAILER_DATOS=tempfile.mkdtemp(prefix="frase_foto_"), TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_LIBERAR="0", TRAILER_AVISOS="0")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: F401,E402
import metadatos as M  # noqa: E402
import frase_foto as F  # noqa: E402

M._TIPO.update(t=9e18, v="boda")
apagadas = set()
_activa = lambda n: n not in apagadas                 # noqa: E731
F._activa, M._mejora = _activa, _activa
REF = {"notas": [4.0 + k * 0.01 for k in range(100)], "cals": [0.3 + k * 0.005 for k in range(100)], "nitidez": 26.0}
fallas = []


def foto(en, sub="", momento="FIESTA", nota=4.5, **der):
    caras = der.pop("caras", [])
    it = {"tipo": "foto", "ruta": "x.jpg", "nombre": "x.jpg", "momento": momento, "florence": {"en": "The image shows " + en}, "caras": caras,
          "nitidez": der.pop("nitidez", 26.0), "quemado": der.pop("quemado", 0.0), "mirada": der.pop("mirada", {}),
          "ia_tomas": {"nota": [nota], "cal": [der.pop("cal", 0.6)], "emo": [der.pop("emo", 0.0)], "festejada": [der.pop("fest", 0.0)]}}
    it["der"] = dict({"sub": sub or None, "n_caras": len(caras)}, **der)
    return it


def bien(que, es, debe):
    if es != debe:
        fallas.append(que)
    print("%s %s: %s%s" % ("bien " if es == debe else "MAL  ", que, es, "" if es == debe else "   (debía: %s)" % debe))


PAR = "a man and woman standing next to each other at a wedding reception."
NOVIOS = "a bride and groom standing next to each other. The bride is wearing a white dress and veil."
brindis = foto(PAR, "brindis", miran="camara", caras=["Persona 4", "Persona 13"])
posando = foto("a man and woman posing for a picture on a dance floor.", "baile libre", miran="camara", caras=["Persona 4", "Persona 13"])
invitada = foto(NOVIOS, fest=0.9, miran="camara", pareja=["novia"], caras=["Persona 1", "Persona 62"])
altar = foto(NOVIOS, "votos", "IGLESIA", fest=0.9, pareja=["novia"], caras=["Persona 1", "Persona 40"])
vals = foto("a bride and groom dancing at their wedding reception. The bride is wearing a white dress.", "primer baile", fest=0.9, pareja=["novia"],
            caras=["Persona 1"])
de_lado = foto(NOVIOS, fest=0.9, pareja=["novia"], caras=["Persona 1"], n_caras=2)
pastel = foto("a man standing next to a table with two cakes on it. The table has flowers.", "pastel", plano="sin cara")
banda = foto("a man and woman dancing in front of people playing musical instruments.", "baile libre", caras=["Persona 9"])
print("== 1) no inventa")
bien("mirar a la cámara en el brindis no es posar", F.frase(brindis), "Una pareja en el brindis")
bien("si Florence dice que posan, posan", F.frase(posando).split(" en ")[0], "Una pareja posa")
bien("la novia con una invitada no son los novios", F.frase(invitada), "La novia posa")
bien("en el altar él está de espaldas: los novios", F.frase(altar).startswith("Los novios"), True)
bien("el primer baile es de los dos", F.frase(vals).startswith("Los novios"), True)
bien("si queda una cara sin reconocer, puede ser él", F.frase(de_lado).startswith("Los novios"), True)
bien("el pastel, sin nadie", "astel" in F.frase(pastel), True)
bien("los que tocan son los de atrás", F.frase(banda).startswith("Una pareja baila"), True)
print("== 2) el porqué")
porque = lambda it: M._porque_foto(it, M._estrellas(it, True, REF, M._clip(it, REF)[2]), REF)      # noqa: E731
bien("lo que la sube", porque(foto(NOVIOS, nota=4.95, cal=0.79, emo=0.95, sonrisa="sonrie", pareja=["novia", "novio"], caras=["a", "b"])),
     "salen los novios, sonríen y es de las más bonitas del evento")
bien("lo que la baja", porque(foto(PAR, nota=4.05, cal=0.35, quemado=0.2)), "tiene luces quemadas y es de las menos bonitas del evento")
bien("una sonrisa sin emoción se calla", "sonr" in porque(foto(PAR, nota=4.95, cal=0.79, emo=0.1, sonrisa="sonrie", caras=["a", "b"])), False)
bien("fondo desenfocado a propósito no es poco nítida", "nítida" in porque(foto(PAR, nota=4.05, cal=0.7, nitidez=11.0)), False)
bien("sin nada medido, nada", M._porque_foto({"tipo": "foto", "der": {}}, 3, {}), "")
print("== 3) no se vuelve a escribir")
a, b = "RESUMEN: Bailan. Sirve, 3 de 5 estrellas: sonríen | VERSIÓN: 1", "RESUMEN: Bailan. Sirve, 2 de 5 estrellas: es menos bonita que la mayoría | VERSIÓN: 1"
bien("otro porqué, la misma foto", M._estable(a) == M._estable(b), True)
bien("la que aún no lo tiene, sí se escribe", M._estable(a) == M._estable("RESUMEN: Bailan. Sirve, 3 de 5 estrellas | VERSIÓN: 1"), False)
bien("otra frase, sí se escribe", M._estable(a) == M._estable(a.replace("Bailan", "Brindan")), False)
print("== 4) apagadas")
apagadas.update((3230, 3231))
bien("la frase de antes", F.frase(brindis), "Una pareja posa")
bien("los novios de antes", F.frase(invitada), "Los novios posan")
bien("sin porqué", porque(brindis), "")
print("\n%s" % ("TODO BIEN" if not fallas else "FALLAN %d: %s" % (len(fallas), "; ".join(fallas))))
sys.exit(1 if fallas else 0)

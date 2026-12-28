# -*- coding: utf-8 -*-
"""probar_textos_movimiento.py - (26-dic) Los textos en movimiento (armado/textos_movimiento.py, mejora 3101), en segundos, sin DaVinci, sin tarjeta y sin
videos: dónde va cada frase, cuándo entra la palabra grande y que el clip salga con su transparencia.
    python PROGRAMA/herramientas/probar_textos_movimiento.py          sale con 1 si algo falla"""
import os, subprocess, sys, tempfile
os.environ["TRAILER_DATOS"] = tempfile.mkdtemp(prefix="textos_prueba_")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import numpy as np
import rutas  # noqa: F401
import textos_movimiento as T
MAL = []
def vale(que, si, mas=""):
    print("  %s  %s%s" % ("bien" if si else "MAL ", que, "" if si else "  -> %s" % (mas,))); si or MAL.append(que)
def vista(gris=0.3, claro=None, gente=None):
    g, a = np.full((270, 480), gris, np.float32), np.zeros((270, 480), np.float32)
    if claro: g[claro[1]:claro[3], claro[0]:claro[2]] = 0.95
    if gente: a[gente[1]:gente[3], gente[0]:gente[2]] = 1.0
    return [(g, a, True)] * 2
vale("una frase larga va en dos líneas, sin acabar en «la» ni «de»", T.en_lineas("Que la fiesta nunca termine") == ["Que la fiesta", "nunca termine"] and T.en_lineas("Hoy y para siempre") in (["Hoy y para siempre"], ["Hoy y para", "siempre"], ["Hoy", "y para siempre"]) and
     all(not a.lower().endswith((" la", " de", " y", " el")) for f in ("El comienzo de nuestro gran día", "El amor es paciente, el amor es bondadoso", "Rodeados de quienes más amamos") for a in T.en_lineas(f)[:1]), T.en_lineas("Hoy y para siempre"))
T.reiniciar(); q = T._a_mano("Que la fiesta nunca termine", vista(claro=(240, 0, 480, 270)), 1920, 1080)
vale("huye de lo claro", q["sitio"][0] < 0.5, q["sitio"])
T.reiniciar(); q = T._a_mano("Que la fiesta nunca termine", vista(gente=(0, 0, 250, 270)), 1920, 1080)
vale("y de la gente", q["sitio"][0] > 0.5, q["sitio"])
vale("más sombra si el fondo es claro", T._a_mano("Entre risas y nervios", vista(0.85), 1920, 1080)["fuerza"] > T._a_mano("Entre risas y nervios", vista(0.2), 1920, 1080)["fuerza"] + 0.2)
c = [T._a_mano(f, vista(), 1920, 1080)["capas"] for f in ("Momentos que se quedan en el corazón", "El amor es paciente, el amor es bondadoso")]
vale("ninguna se sale del cuadro", all(x[:, :20].max() < 0.02 and x[:, -20:].max() < 0.02 and x[:12].max() < 0.02 and x[-12:].max() < 0.02 for y in c for x in y))
P = T.FUERTES["recién casados"]
vale("la palabra grande entra con la gente a un lado y abajo, y no si la tapan", T._detras(P, vista(gente=(200, 150, 260, 270)), 1920, 1080) is not None and T._detras(P, vista(gente=(130, 20, 360, 270)), 1920, 1080) is None)
P2, V0 = T.FUERTES["que la fiesta nunca termine"], vista(); d0 = T._detras(P2, V0, 1920, 1080); yf = int((d0["cy"] + d0["alto"] / 2 + 60) / 4)
def cara(x0, x1, y): m = np.zeros((270, 480), np.float32); m[max(0, y - 9):y + 9, x0:x1] = 1; return m
d1 = T._detras(P2, V0, 1920, 1080, [cara(*{"izq": (60, 84), "der": (380, 404)}[d0["fino_lado"]], yf)] * len(V0))
vale("la línea fina se aparta de un invitado, y con caras en todas partes no hay frase", d1 is not None and (d1["fino_lado"] != d0["fino_lado"] or abs(d1["cy"] - d0["cy"]) > 40) and
     T._detras(P2, V0, 1920, 1080, [np.ones((270, 480), np.float32)] * len(V0)) is None, d1 and (d1["fino_lado"], d1["cy"]))
yc = d0["cy"] / 1080.0; d3 = T._detras(P2, V0, 1920, 1080, (), [[(0.2, yc - 0.03, 0.23, yc + 0.03)]] * len(V0)); V1 = vista(gente=(200, 150, 260, 270))
vale("la palabra grande no va sobre la cara de alguien del fondo, pero sí detrás de quien va delante", (d3 is None or abs(d3["cy"] - d0["cy"]) > 50) and
     T._detras(P2, V1, 1920, 1080, (), [[(0.45, 0.58, 0.51, 0.70)]] * len(V1)) is not None, d3 and d3["cy"])
d = T._detras(P, vista(), 640, 360); s = os.path.join(rutas.DATOS, "a.mov"); T.dibujar(d, 96, 30.0, 640, 360, s, lambda f: np.pad(np.ones((360, 100), np.float32), ((0, 0), (270, 270))))
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.6", "-i", s, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True).stdout, np.uint8).reshape(360, 640, 4)[..., 3]
vale("el clip sale con transparencia, y la gente queda delante", x.max() > 200 and x[int(d["cy"]) - 20:int(d["cy"]) + 20, 280:360].max() < 12 and x[-6:].max() < 6, (x.max(), x[int(d["cy"]) - 20:int(d["cy"]) + 20, 280:360].max()))
# (27-dic, mejora 3102) en todas las plantillas: el formato vertical, los planos sin gente, el zoom del clip y quién los lleva
def vista_v(gente=None):
    a = np.zeros((480, 270), np.float32)
    if gente: a[gente[1]:gente[3], gente[0]:gente[2]] = 1
    return [(np.full((480, 270), 0.3, np.float32), a, True)] * 3
T.reiniciar(True); q = T._a_mano("Un momento para siempre", vista_v(), 1080, 1920); y = np.max(q["capas"], 0); f, c_ = np.where(y.max(1) > 0.3)[0], np.where(y.max(0) > 0.3)[0]
vale("en vertical, la frase cabe y queda lejos de los botones de las redes", y.shape == (1920, 1080) and c_[0] > 40 and c_[-1] < 1040 and f[0] > 190 and f[-1] < 1620, (c_[0], c_[-1], f[0], f[-1]))
d_v = T._detras(P, vista_v(), 1080, 1920); vale("en vertical, la palabra grande también, y no sobre caras", d_v is not None and d_v["an"] * d_v["z"] <= 1000 and T._detras(P, vista_v(), 1080, 1920, [np.ones((480, 270), np.float32)] * 3) is None)
vale("un detalle sin gente se distingue de una toma con invitados sin reconocer", not T._hay_gente({"caras": [], "ia": {"escena": "Zapatos de novia y detalles en mesa"}}) and T._hay_gente({"caras": [], "ia": {"escena": "Novios bailando en la pista"}}) and
     T._hay_gente({"caras": [], "ia": {"escena": "Mesero sirviendo champán en copas."}}) and T._hay_gente({"caras": None}) and T._hay_gente({"caras": ["Persona 1"]}) and T._hay_gente({"caras": []}))
vale("el zoom del clip se repite al mirar lo de debajo", T._recorte((1.0, 0, 0), 1024, 576) == "" and T._recorte((1.25, 0, 0), 1024, 576).startswith(",crop=818:460:102:57"), T._recorte((1.25, 0, 0), 1024, 576))
import motor
vale("los llevan todas las plantillas, menos la que la persona apague", motor.lleva_captions({}, "BODA 2") and motor.lleva_captions(None, "TRAILER PLANTILLA 4") and not motor.lleva_captions({"captions_sin": ["BODA 2"]}, "BODA 2"))
print("TODO BIEN" if not MAL else "MAL: %d" % len(MAL)); sys.exit(1 if MAL else 0)

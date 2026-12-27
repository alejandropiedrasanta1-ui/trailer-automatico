# -*- coding: utf-8 -*-
"""probar_sonido_visto.py - (26-dic) El guion de sonidos de armado/sonido_visto.py (mejora 3100), en un segundo, sin DaVinci ni archivos: que
suene lo que se ve, que lo dudoso calle, que nada pise una voz ni a otro sonido, y que el volumen siga a la música.
    python PROGRAMA/herramientas/probar_sonido_visto.py          sale con 1 si algo falla"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import numpy as np
import rutas  # noqa: F401
import sonido_visto as V
MAL = []
def vale(que, si, mas=""):
    print("  %s  %s%s" % ("bien" if si else "MAL ", que, "" if si else "  -> %s" % (mas,))); si or MAL.append(que)
def toma(escena, *etq, **k):
    return dict({"tipo": "video", "momento": "FIESTA", "ia": {"escena": escena, "etiquetas": list(etq)}}, **k)
hay = {t[0]: ["x.wav"] for t in V.REGLAS}
tipos = lambda it: [x[1] for x in V.que_suena(it, 4.0)]
vale("suenan el ramo que vuela y la salida de la iglesia; el brindis, no (no hay una grabación limpia)", tipos(toma("La novia lanza el ramo a las invitadas.", "novia")) == ["RAMO VUELA"] and
     tipos(toma("Novio y novia brindan con invitados presentes", "brindis")) == [] and tipos(toma("Novios y niños salen de la iglesia.", "exterior")) == ["SALEN"])
vale("«cortando el pastel» sin pastel a la vista (una bendición) no suena", tipos(toma("Novios cortando el pastel con invitados presentes", "mesa", "familia")) == [])
vale("un abrazo no lleva nada", tipos(toma("Novios abrazándose en la pista de baile.", "baile", "primer_baile")) == [])
b = toma("Novio y novia brindan con invitados", "brindis"); r = toma("La novia lanza el ramo", "novia"); n = toma("Un salón", "mesa")
g = V.guion([(0, 4, b, 0), (4, 4, n, 0), (8, 6, r, 0), (14, 4, b, 0), (18, 10, n, 0)], 28, hay, [(9.0, 12.0)])
vale("nada encima de una voz", all(c["t"] >= 12.4 or c["t"] + c["dura"] <= 8.5 for c in g) and g, g)
vale("con aire entre uno y otro", all(y["t"] - x["t"] - x["dura"] >= V.SEPARA_S - 0.02 for x, y in zip(g, g[1:])), g)
vale("ni en la intro de fotos ni en el cierre", all(c["t"] >= 5 for c in V.guion([(0, 4, b, 0), (6, 4, b, 0), (10, 9, n, 0)], 19, hay, (), 5.0)) and
     not V.guion([(0, 4, n, 0), (4, 2, b, 0)], 6, hay))
rng = np.random.default_rng(1); s, m = rng.standard_normal(24000).astype("f4") * 0.1, rng.standard_normal(48000).astype("f4") * 0.1
vale("con la música 6 dB más fuerte, el sonido sube 6", abs(V.nivel(s, m * 2) - V.nivel(s, m) - 6.02) < 0.3 and V.nivel(s, m) <= 0.0, (V.nivel(s, m), V.nivel(s, m * 2)))
print("TODO BIEN" if not MAL else "MAL: %d" % len(MAL)); sys.exit(1 if MAL else 0)

# -*- coding: utf-8 -*-
"""probar_juntas.py - (31-dic, mejora 3306) SigLIP 2 gigante y CLIP bigG juntas: que sus frases estén todas, que cada huella se compare con
las de SU modelo y que, sin tarjeta, sin sus archivos o apagada, siga SigLIP 2 grande. Sin tarjeta y sin tocar nada (segundos):

    python PROGRAMA/herramientas/probar_juntas.py
"""
import os
import sys
import tempfile

PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(TRAILER_DATOS=tempfile.mkdtemp(prefix="juntas_"), TRAILER_LIBERAR="0", TRAILER_NO_ESCRIBIR_MATERIAL="1")
os.environ.pop("TRAILER_MEJORA_3306", None)
sys.path.insert(0, os.path.join(PROG, "nucleo"))
import rutas                                                          # noqa: E402,F401
import numpy as np                                                    # noqa: E402
import frases_capitulo as F                                           # noqa: E402
import ia_propia                                                      # noqa: E402
import ia_tomas as T                                                  # noqa: E402
import motor_clip                                                     # noqa: E402
import rendimiento                                                    # noqa: E402

malas = []


def ver(bien, que):
    print(("  bien  " if bien else "  MAL   ") + que)
    if not bien:
        malas.append(que)


frases, vistas = T.frases_de_las_juntas()
hay = F._juntas()
faltan = [f for f in frases + ["vista:" + v for v in vistas] if f not in hay]
ver(not faltan, "frases_juntas.npz trae las %d frases (si falta una: herramientas/frases_juntas.py) %s" % (len(frases) + len(vistas), faltan[:2]))
ver(abs(T.ESCALA_JUNTAS - sum(motor_clip.ESCALAS_JUNTAS) / 2) < 1e-3 and T.ESCALA_JUNTAS == F.ESCALA_JUNTAS and T.LARGO_JUNTAS == F.LARGO_JUNTAS,
    "la escala y el largo son los mismos en los tres archivos")
st = T._textos_juntas()
ver(bool(st) and abs(float(np.linalg.norm(st["frases"][0])) - 1.0) < 0.01, "cada frase, de largo 1")

# una «toma» hecha con la frase del pastel: las gigantes la ven pastel, con sus frases y no con las otras
pastel = hay["a photo of people cutting a cake at a party"][None]
T._tipo_evento = lambda *_a: "boda"
cl = T.claves_de([0.0], None, sig=(pastel, st))
ver([c[1] for c in cl] == ["pastel"], "un cuadro de pastel es «pastel»: %s" % cl)
entrada = hay["a photo of a bride walking down the church aisle on her father's arm"][None]
f = T.festejada_de(None, None, hay["a photo of a bride in a white wedding dress"][None])
ver(f is not None and f[0] > 0.9, "la novia es la festejada")
cal, nota = T._calidad_juntas(np.stack([hay[T.CALIDAD[0][0]], hay[T.CALIDAD[0][1]]]), st)
ver(cal[0] > cal[1] and nota[0] > nota[1] and 1 <= nota.min() and nota.max() <= 10, "lo nítido, mejor que lo borroso: %s" % np.round(nota, 2))
g = F.de_huella(hay["a photo of a bride and groom cutting a wedding cake"][None])
ver(g.get("_juntas") == 1 and g["pastel"] > 0.5, "los capítulos, con sus frases")
vieja = F._matriz(["a photo of a bride and groom cutting a wedding cake"])
g = F.de_huella(vieja)
ver("_juntas" not in g and g["pastel"] > 0.5, "una huella de 1152 sigue con las de SigLIP 2 grande")
ver(F.de_huella(np.ones((1, 768), np.float32)) == {}, "con otro largo no se dice nada")

import derivados                                                      # noqa: E402
ver(derivados._corte({}, "MAMA_MAS") == derivados.MAMA_MAS and derivados._corte({"_juntas": 1}, "MAMA_MAS") != derivados.MAMA_MAS,
    "los cortes de la grande no cambian; las gigantes llevan los suyos")

# guardar y leer: la misma huella
T._guardar_huellas({"A.MP4|1": ([0.0, 2.0], np.concatenate([pastel, entrada]))}, T._juntas_ruta())
v = T.leer_huellas_juntas().get("A.MP4|1")
ver(v is not None and v[1].shape == (2, T.LARGO_JUNTAS) and float((v[1][0] * pastel[0]).sum()) > 0.995, "guardada y leída, la misma")

# cuándo van y cuándo no
caben, vram, modelo = T.tarjeta_para_grandes, rendimiento.vram_cuda_gb, ia_propia.modelo
T.tarjeta_para_grandes, rendimiento.vram_cuda_gb, ia_propia.modelo = lambda: True, lambda: 15.9, lambda n: "C:/" + n
ver(T._juntas_carpetas() == ("C:/siglip_gigante", "C:/clip_bigg"), "con 16 GB y sus archivos, van")
rendimiento.vram_cuda_gb = lambda: 12.0
ver(T._juntas_carpetas() is None, "con 12 GB, SigLIP 2 grande")
rendimiento.vram_cuda_gb = lambda: 15.9
ia_propia.modelo = lambda n: None if n == "clip_bigg" else "C:/" + n
ver(T._juntas_carpetas() is None, "sin uno de los dos, SigLIP 2 grande")
ia_propia.modelo = lambda n: "C:/" + n
T.tarjeta_para_grandes = lambda: False
ver(T._juntas_carpetas() is None, "en modo liviano, SigLIP 2 grande")
T.tarjeta_para_grandes = lambda: True
os.environ["TRAILER_MEJORA_3306"] = "0"
ver(T._juntas_carpetas() is None, "apagada, SigLIP 2 grande")
os.environ.pop("TRAILER_MEJORA_3306")
os.environ["TRAILER_VRAM_LIBRE_GB"] = "4"
ver(not T._hay_sitio_juntas(0.1), "sin sitio en la tarjeta, SigLIP 2 grande")
T.tarjeta_para_grandes, rendimiento.vram_cuda_gb, ia_propia.modelo = caben, vram, modelo

print("MAL: %d" % len(malas) if malas else "TODO BIEN")
sys.exit(1 if malas else 0)

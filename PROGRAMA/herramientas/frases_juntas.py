# -*- coding: utf-8 -*-
"""frases_juntas.py - (31-dic, mejora 3306) Hace recursos/modelos/frases_juntas.npz: todas las frases que se
comparan con las dos IA gigantes juntas (ia_tomas.frases_de_las_juntas; SigLIP 2 gigante + CLIP bigG, 2816 números cada una). Se corre UNA vez, y otra si
cambia una frase, con el Python del motor de las IA (trae torch); va en el procesador, sin tocar la tarjeta:

    <DATOS>/ia/motor/python/python.exe PROGRAMA/herramientas/frases_juntas.py <carpeta siglip_gigante> <carpeta clip_bigg>
"""
import os
import sys

os.environ.setdefault("USE_HUB_KERNELS", "0")
sys.modules.setdefault("torchvision", None)
PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(PROG, "analisis"), os.path.join(PROG, "nucleo")]


def main(gigante, bigg):
    import numpy as np
    import torch
    import ia_tomas
    import motor_clip
    frases, vistas = ia_tomas.frases_de_las_juntas()
    from transformers import AutoModel, AutoProcessor, CLIPModel, CLIPProcessor
    partes = []
    with torch.inference_mode():
        for k, (ruta, M, P) in enumerate(((gigante, AutoModel, AutoProcessor), (bigg, CLIPModel, CLIPProcessor))):
            m, p = M.from_pretrained(ruta, dtype=torch.float32).eval(), P.from_pretrained(ruta)
            escala = float(m.logit_scale.float().exp())
            assert abs(escala - motor_clip.ESCALAS_JUNTAS[k]) < 0.6, escala
            f = torch.nn.functional.normalize(motor_clip.textos_de(m, p, frases, clip=k == 1).float(), dim=-1) * motor_clip.peso_juntas(k)
            # las de VISTAS, solo con la gigante: huella x frase x ESCALA_JUNTAS da lo que diría ella sola (y su propio sesgo)
            v = torch.nn.functional.normalize(motor_clip.textos_de(m, p, vistas, clip=False).float(), dim=-1) * (
                motor_clip.ESCALAS_JUNTAS[0] / (motor_clip.peso_juntas(0) * ia_tomas.ESCALA_JUNTAS)) if k == 0 else \
                torch.zeros(len(vistas), f.shape[1])
            partes.append(torch.cat([f, v]))
            del m
    frases += ["vista:" + x for x in vistas]
    v = torch.cat(partes, dim=1).numpy().astype(np.float16)
    sale = os.path.join(PROG, "recursos", "modelos", "frases_juntas.npz")
    np.savez_compressed(sale, frases=np.array(frases), emb=v)
    print(sale, v.shape, "%d KB" % (os.path.getsize(sale) // 1024))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

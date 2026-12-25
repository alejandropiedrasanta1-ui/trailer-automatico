# -*- coding: utf-8 -*-
"""
aligerar_ia.py - (25-dic; la persona: «el instalador debe traer todas las IAs») El mismo modelo en la mitad de sitio o menos, sin que
cambie lo que contesta, para que el paquete de las IAs pese menos.

    <Python con torch> PROGRAMA/herramientas/aligerar_ia.py <carpeta de origen> <carpeta de destino>

Qué hace, según el modelo:
  - los pesos de 32 bits quedan en 16: así se usan ya en la tarjeta (en el procesador se vuelven a abrir en 32);
  - ViTPose++ trae seis «expertos», uno por cada colección de fotos con que se entrenó (personas, animales…), y aquí solo se usa el
    de personas: se funde con la parte común de su capa, que es la misma cuenta. El modelo grande pasa de 1,74 a 0,62 GB.

La licencia, la ficha y lo demás se copian igual; en LEEME_ALIGERADO.txt queda qué se cambió (la Apache-2.0 pide decirlo).
Comprobar que contesta lo mismo: probar_personas.py <imagen> antes y después.
"""
import json
import os
import re
import shutil
import sys


def aligerar(origen, destino):
    import torch
    from safetensors import safe_open
    from safetensors.torch import save_file
    os.makedirs(destino, exist_ok=True)
    with open(os.path.join(origen, "config.json"), encoding="utf-8") as f:
        config = json.load(f)
    pesos = {}
    with safe_open(os.path.join(origen, "model.safetensors"), "pt") as f:
        for k in f.keys():
            pesos[k] = f.get_tensor(k)
    dicho = []
    fondo = config.get("backbone_config") or {}
    if int(fondo.get("num_experts") or 1) > 1:
        n = 0
        for k in [k for k in pesos if re.search(r"\.mlp\.experts\.0\.(weight|bias)$", k)]:
            comun = k.replace(".experts.0.", ".fc2.")
            pesos[comun] = torch.cat([pesos[comun], pesos[k]], dim=0)      # la salida: lo común y, detrás, lo del experto
            n += 1
        for k in [k for k in pesos if ".mlp.experts." in k]:
            del pesos[k]
        dicho.append("solo el experto 0 (personas, COCO) de %d, fundido con la capa común en %d matrices" % (fondo["num_experts"], n))
        fondo["num_experts"] = 1
        fondo.pop("part_features", None)
    cuantos = 0
    for k, v in pesos.items():
        if v.dtype in (torch.float32, torch.float64):
            pesos[k] = v.to(torch.float16).contiguous()
            cuantos += 1
    dicho.append("%d matrices de 32 a 16 bits" % cuantos)
    config["dtype"] = "float16"
    config.pop("torch_dtype", None)
    save_file(pesos, os.path.join(destino, "model.safetensors"), metadata={"format": "pt"})
    with open(os.path.join(destino, "config.json"), "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    for n in os.listdir(origen):
        if n not in ("model.safetensors", "config.json") and os.path.isfile(os.path.join(origen, n)) and not n.endswith(".parte"):
            shutil.copy2(os.path.join(origen, n), destino)
    with open(os.path.join(destino, "LEEME_ALIGERADO.txt"), "w", encoding="utf-8") as f:
        f.write("Copia aligerada por Tráiler automático del modelo de esta ficha (README.md), con su misma licencia.\n"
                "Cambios en los pesos: %s. Las cuentas son las mismas.\n" % "; ".join(dicho))
    antes, ahora = (os.path.getsize(os.path.join(d, "model.safetensors")) / 1e6 for d in (origen, destino))
    print("%s: %.0f -> %.0f MB (%s)" % (os.path.basename(origen), antes, ahora, "; ".join(dicho)))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    aligerar(*sys.argv[1:])

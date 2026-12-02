# -*- coding: utf-8 -*-
"""
hacer_mosaico.py - (1.9.32) Las columnas del mosaico del Inicio, ya armadas: cada columna es UNA imagen alta con sus fotos
apiladas (recursos/inicio_fotos, Unsplash con licencia libre) y ya oscurecida. Asi la nebulosa (qml/Nebulosa.qml) mueve 8
texturas en vez de 66 fotos sueltas y sin el velo negro encima de toda la ventana (MEDIDO: el arranque se congelaba y el
Inicio «va trabado», la persona).

  python PROGRAMA/herramientas/hacer_mosaico.py        escribe recursos/inicio_mosaico/columna_1..8.jpg
"""
import os
import sys
import random

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402

COLUMNAS = 8
ANCHO = 400              # px de cada columna (en la ventana se ve a ~300)
HUECO = 14               # entre foto y foto (va de color de fondo: el hueco tambien se mueve con la columna)
OSCURO = 0.44            # cuanto de la luz queda (antes, un velo del 56 % encima de toda la ventana)
FONDO = (5, 9, 10)


def main():
    from PIL import Image, ImageOps, ImageEnhance
    src = os.path.join(rutas.RECURSOS, "inicio_fotos")
    out = os.path.join(rutas.RECURSOS, "inicio_mosaico")
    os.makedirs(out, exist_ok=True)
    fotos = sorted(f for f in os.listdir(src) if f.lower().endswith(".jpg"))
    random.Random(7).shuffle(fotos)
    for c in range(COLUMNAS):
        mias = fotos[c::COLUMNAS]
        while len(mias) < 4:
            mias.append(fotos[(c * 5 + len(mias) * 3) % len(fotos)])
        piezas = []
        for f in mias:
            im = Image.open(os.path.join(src, f)).convert("RGB")
            alto = int(round(ANCHO * im.height / im.width))
            alto = max(int(ANCHO * 0.8), min(int(ANCHO * 1.5), alto))
            im = ImageOps.fit(im, (ANCHO, alto), Image.LANCZOS, centering=(0.5, 0.4))
            piezas.append(ImageEnhance.Brightness(im).enhance(OSCURO))
        total = sum(p.height for p in piezas) + HUECO * len(piezas)     # con el hueco del final: la vuelta empalma
        col = Image.new("RGB", (ANCHO, total), FONDO)
        y = 0
        for p in piezas:
            col.paste(p, (0, y))
            y += p.height + HUECO
        col.save(os.path.join(out, "columna_%d.jpg" % (c + 1)), quality=80, optimize=True, progressive=True)
        print("columna %d: %d fotos, %d px" % (c + 1, len(piezas), total))


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""
cabezas.py - (25-dic, mejora 3063; la persona: «mejores tomas elegidas y ninguna mala… cabezas cortadas») ¿A lo principal del cuadro
le falta la cabeza?

VISTO en los videos terminados de la boda 62, plano a plano: de sus 18 planos malos, 8 eran gente SIN CABEZA —los novios abrazados
de los hombros para abajo, la novia cortada por los ojos, unos músicos sin cara— y la IA grande les ponía de un 6 a un 9: describe
lo que ve («la pareja baila») y no echa de menos lo que no está. Aquí se MIDE: D-FINE X encuentra a las personas, ViTPose++ dice a
qué altura tienen los ojos, las orejas y los hombros (también cuando caen justo en el borde o fuera), y con eso se sabe cuánto de la
cabeza de quien manda en el cuadro se queda fuera por arriba. No hace falta la IA grande: sirve en cualquier equipo con esas dos.

    corte(imagen o [imágenes])   -> de 0 (nadie cortado) a 1 (todos los que mandan, sin ojos o sin cabeza); None si no se pudo mirar
    sin_cabeza(imagen)           -> True desde CORTE_MALO

La imagen tiene que ser la que se va a VER: ya recortada al 16:9 o a la franja del vertical.
"""
BORDE = 0.02                 # la caja de la persona toca el borde de arriba
POCO = 0.20                  # los ojos, a menos de esto (en distancias de ojos a hombros) del borde: se le corta la frente
MANDA, MINIMO = 0.35, 0.06   # mandan los que ocupan esta parte de lo que ocupa el mayor, y al menos esto del cuadro
SEGURA = 0.5                 # lo segura que tiene que estar la IA de que es una persona, y de sus hombros
OJOS = 0.35                  # …y de sus ojos u orejas
CARA_GRANDE = 0.28           # una cara así de grande y entera es de quien trata el cuadro: da igual quien la peina o la abraza
CORTE_MALO = 0.5


def _cabeza(caja, puntos):
    """(cuánto de su cabeza queda fuera por arriba —0 nada, 0,5 la frente, 1 los ojos o toda; None, no se sabe—, el alto que hay de
    sus ojos a sus hombros). puntos: los 17 de COCO [x, y, seguridad]: 1-2 ojos, 3-4 orejas, 5-6 hombros."""
    hombros = [puntos[j][1] for j in (5, 6) if puntos[j][2] >= SEGURA]
    ojos = [puntos[j][1] for j in (1, 2) if puntos[j][2] >= OJOS] or [puntos[j][1] for j in (3, 4) if puntos[j][2] >= OJOS]
    h, o = min(hombros, default=None), min(ojos, default=None)
    cara = h - o if h is not None and o is not None and h > o else 0.0
    if caja[1] > BORDE:
        return 0.0, cara
    if h is None:
        return (None if o is None else 1.0 if o <= 0.005 else 0.0), cara
    if o is None:                                    # no se le ve la cabeza: ¿cabría una entre el borde y sus hombros?
        return (1.0 if h < 0.25 * (caja[3] - caja[1]) + 0.02 else None), 0.0
    if o >= h - 0.02:                                # «sus» ojos por debajo de sus hombros: son de quien tiene delante
        return (1.0 if h < 0.15 else None), 0.0
    aire = o / (h - o)
    return (1.0 if o <= 0.005 or aire < 0.06 else 0.5 if aire < POCO else 0.0), cara


def nota(gente):
    """De las personas de un cuadro [(caja, seguridad, puntos)], el corte medio de las que mandan, por lo que ocupa cada una."""
    gente = [(c, p, (c[2] - c[0]) * (c[3] - c[1])) for c, s, p in gente if s >= SEGURA]
    mayor = max((a for _c, _p, a in gente), default=0.0)
    mandan = [(_cabeza(c, p), a) for c, p, a in gente if a >= max(MINIMO, MANDA * mayor)]
    if not mandan or max((cara for (corte_, cara), _a in mandan if corte_ == 0.0), default=0.0) >= CARA_GRANDE:
        return 0.0
    return round(sum((corte_ or 0.0) * a for (corte_, _cara), a in mandan) / sum(a for _c, a in mandan), 3)


def disponible():
    import ia_local
    import mejoras
    return mejoras.activa(3063) and ia_local.disponible() and bool(ia_local._las_de_personas())


def corte(imgs, log=None):
    """Ver arriba. Una imagen (Pillow o array RGB) -> un número o None; una lista -> una lista."""
    import ia_local
    varias = isinstance(imgs, (list, tuple))
    r = ia_local.puntos(list(imgs) if varias else [imgs], log) if disponible() else None
    out = [nota(g) for g in r] if r else [None] * (len(imgs) if varias else 1)
    return out if varias else out[0]


def sin_cabeza(img, log=None):
    c = corte(img, log)
    return c is not None and c >= CORTE_MALO

# Tráiler automático · CINEMA PRODUCTIONS
# herramientas/palabras_qml.py — cuántas PALABRAS se ven en una página QML (la persona, 24-dic: «menos texto es mejor»).
"""
Para medir y no opinar: recorre lo que se dibuja y suma las palabras (y los números) de cada Text que de verdad se ve (visible, con
opacidad, dentro de la ventana). Las pistas del ratón (Pista.qml) no cuentan: están escondidas.

Con ver_escena.py, en cada foto:
  python PROGRAMA/herramientas/ver_escena.py xv_19dic --tramos 14:20:21+7 --fotos 6 --salida <carpeta> `
         --python "import sys; sys.path.insert(0, 'PROGRAMA/herramientas'); import palabras_qml; palabras_qml.decir(raiz, reloj)"
Con una página abierta:  palabras_qml.contar(widget.rootObject()) -> (palabras, números, [textos])
"""
import re


def _textos(it, op, dentro, sale):
    if not it.isVisible():
        return
    op *= it.opacity()
    if op < 0.12:
        return
    if it.inherits("QQuickText"):
        t = re.sub(r"<[^>]+>|&nbsp;", " ", str(it.property("text") or "")).strip()
        if t:
            r = it.mapRectToScene(it.boundingRect())
            if r.width() * r.height() > 9 and r.intersects(dentro):
                sale.append(t)
    for h in it.childItems():
        _textos(h, op, dentro, sale)


def contar(raiz):
    from PySide6.QtCore import QRectF
    sale = []
    _textos(raiz, 1.0, QRectF(0, 0, raiz.width(), raiz.height()), sale)
    junto = " ".join(sale)
    return len(re.findall(r"[^\W\d_]{2,}", junto)), len(re.findall(r"\d[\d.,:]*", junto)), sale


def decir(raiz, reloj=None, todo=False):
    import time
    p, n, ts = contar(raiz)
    hora = time.strftime("%H:%M:%S", time.gmtime(reloj.s)) if reloj is not None else ""
    print("PALABRAS %s: %d y %d números%s" % (hora, p, n, "  |  " + " · ".join(ts) if todo else ""), flush=True)

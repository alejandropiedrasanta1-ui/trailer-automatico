# -*- coding: utf-8 -*-
"""cuenta.py - (25-dic, la persona: «menos texto y más motions») Las palabras que se VEN en la ventana de verdad, en los dos estilos: lo de
los QML (palabras_qml.contar) y lo de los widgets de siempre. Con un aviso delante, solo cuenta el aviso; con Isla puesta, solo Isla.
  cuenta.anota(w, salida, "ajustes")   -> (palabras, números) y lo apunta en <salida>/palabras.json: {sección: {"p", "n", "t": [textos]}}"""
import json
import os
import re
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import palabras_qml  # noqa: E402


def _de_widgets(raiz, sale):
    from PySide6.QtQuickWidgets import QQuickWidget
    from PySide6.QtWidgets import QAbstractButton, QLabel, QLineEdit
    for x in [raiz] + raiz.findChildren(object):
        try:
            if not getattr(x, "isVisible", bool)() or x.visibleRegion().isEmpty():
                continue
        except (AttributeError, RuntimeError, TypeError):
            continue
        if isinstance(x, QQuickWidget):
            if x.rootObject() is not None:
                sale += palabras_qml.contar(x.rootObject())[2]
        elif isinstance(x, (QLabel, QAbstractButton, QLineEdit)):
            t = re.sub(r"<[^>]+>|&nbsp;", " ", str((x.a_la_vista() if hasattr(x, "a_la_vista") else x.text()) or "")).strip()
            if t:
                sale.append(t)


def ve(w):
    """(palabras, números, [textos]) de lo que está a la vista ahora mismo."""
    sale, q, p, isla = [], getattr(w, "popup_qml", None), getattr(w, "popup_abierto", None), getattr(w, "isla", None)
    if q is not None and q.abierto():
        sale += palabras_qml.contar(q.raiz)[2]
    elif p is not None and hasattr(p, "findChildren"):
        _de_widgets(p, sale)
    elif isla is not None and isla.puesta():
        sale += palabras_qml.contar(isla.raiz)[2]
    else:
        _de_widgets(w, sale)
    junto = " ".join(sale)
    return len(re.findall(r"[^\W\d_]{2,}", junto)), len(re.findall(r"\d[\d.,:]*", junto)), sale


def anota(w, salida, nombre):
    a = os.path.join(salida, "palabras.json")
    try:
        with open(a, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    p, n, t = ve(w)
    d[nombre] = {"p": p, "n": n, "t": t}
    with open(a, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print("palabras %-22s %3d y %2d números" % (nombre, p, n), flush=True)
    return p, n

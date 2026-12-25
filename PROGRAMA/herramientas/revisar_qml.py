# -*- coding: utf-8 -*-
"""
revisar_qml.py - (15-dic, mejora 1190) Las reglas de fluidez del QML (mapa id=animaciones), revisadas solas:

  1. «infinita sin running»: una animación con `loops: Animation.Infinite` (la de fuera, no las de dentro de un grupo)
     tiene que llevar `running:` ligado a algo (activa, vivo, visible…): sin él, o con `running: true`, pinta siempre,
     también con la pieza escondida o la ventana minimizada.
  2. «to: parent.width» (vigente 11): las luces que recorren van con una fracción × ancho, nunca hasta parent.width
     o parent.height (cambia con la ventana a mitad de la animación).
  3. «Behavior de tamaño en un positioner» (vigente 17): un hijo de Row/Column/Flow/Grid (o *Layout) con
     `Behavior on width/height/implicitWidth/implicitHeight`: el positioner re-acomoda en cada cuadro y pide otro.

Una excepción a sabiendas: `// revisar_qml: ok` en la línea donde empieza la pieza (o la del `to:`).

  python PROGRAMA/herramientas/revisar_qml.py            todas las de interfaz/qml (sale 1 si hay alguna)
  python PROGRAMA/herramientas/revisar_qml.py X.qml ...  solo esas

Para que el compilado falle con ellas: llamar `revisar_qml.revisar()` desde herramientas/revisar_compilado.py (antes()).
"""
import os
import re
import sys

PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA = os.path.join(PROG, "interfaz", "qml")
OK = "revisar_qml: ok"
POSICIONADORES = {"Row", "Column", "Flow", "Grid", "RowLayout", "ColumnLayout", "GridLayout"}
_TIPO = re.compile(r"^\s*(?:component\s+\w+\s*:\s*|[\w.]+\s*:\s*)?([A-Z][\w.]*)(?:\s+on\s+([\w.]+))?\s*$")


class _Pieza:
    def __init__(self, tipo, on, linea, padre):
        self.tipo, self.on, self.linea, self.padre = tipo, on, linea, padre
        self.texto = []                     # lo escrito en SU nivel (sin lo de las piezas de dentro)
        self.hijos = []

    def props(self):
        """{nombre: valor} de su nivel (`a: b; c: d` o una por renglón)."""
        out = {}
        for trozo in re.split(r"[;\n]", "".join(self.texto)):
            m = re.match(r"\s*([\w.]+)\s*:\s*(.*?)\s*$", trozo)
            if m:
                out[m.group(1)] = m.group(2)
        return out

    def es_animacion(self):
        return self.tipo is not None and self.tipo.endswith("Animation")


def _sin_comentarios(texto):
    """El texto con comentarios y cadenas vaciados (mismo largo y mismos renglones: las líneas siguen valiendo)."""
    out, i, n = [], 0, len(texto)
    while i < n:
        c = texto[i]
        if texto.startswith("//", i):
            j = texto.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif texto.startswith("/*", i):
            j = texto.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in texto[i:j]))
            i = j
        elif c in "\"'`":
            j = i + 1
            while j < n and texto[j] != c:
                j += 2 if texto[j] == "\\" else 1
            j = min(n, j + 1)
            out.append(c + "".join(ch if ch == "\n" else "x" for ch in texto[i + 1:j - 1]) + (c if j <= n else ""))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _arbol(texto):
    """La raíz (pieza sin tipo) con todas las piezas QML; los bloques de JavaScript cuentan como texto de su pieza."""
    limpio = _sin_comentarios(texto)
    raiz = _Pieza(None, None, 0, None)
    pila = [raiz]               # piezas QML y marcas de bloque JS (None)
    cabeza, linea = [], 1
    for c in limpio:
        if c == "\n":
            linea += 1
        if c == "{":
            dueno = next(p for p in reversed(pila) if p is not None)
            m = _TIPO.match("".join(cabeza)) if pila[-1] is not None else None
            if m:
                p = _Pieza(m.group(1), m.group(2), linea, dueno)
                dueno.hijos.append(p)
                pila.append(p)
            else:
                pila.append(None)           # JS: `onX: {`, `function f() {`, `({ ... })`
                dueno.texto.append(c)
            cabeza = []
            continue
        if c == "}":
            if len(pila) > 1:
                fuera = pila.pop()
                if fuera is None:
                    next(p for p in reversed(pila) if p is not None).texto.append(c)
                else:
                    fuera.texto.append("\n")
            cabeza = []
            continue
        next(p for p in reversed(pila) if p is not None).texto.append(c)
        if c in ";\n":
            cabeza = []
        else:
            cabeza.append(c)
    return raiz


def _todas(p):
    for h in p.hijos:
        yield h
        yield from _todas(h)


def revisar_archivo(ruta):
    """[(archivo, línea, regla, detalle)] de un .qml."""
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    renglones = texto.split("\n")
    nombre = os.path.basename(ruta)

    def perdonada(n):
        return 0 < n <= len(renglones) and OK in renglones[n - 1]
    malas = []
    for p in _todas(_arbol(texto)):
        props = p.props()
        if p.es_animacion() and props.get("loops", "").replace(" ", "") == "Animation.Infinite" \
                and not (p.padre is not None and p.padre.es_animacion()):
            corre = props.get("running")
            if (corre is None or corre.strip() == "true") and not perdonada(p.linea):
                malas.append((nombre, p.linea, "infinita sin running",
                              "%s%s: loops infinitos y %s" % (p.tipo, " on " + p.on if p.on else "",
                                                             "running: true" if corre else "sin running")))
        if p.tipo == "Behavior" and p.on in ("width", "height", "implicitWidth", "implicitHeight"):
            dueno = p.padre
            if dueno is not None and dueno.padre is not None and dueno.padre.tipo in POSICIONADORES \
                    and not perdonada(p.linea):
                malas.append((nombre, p.linea, "Behavior de tamaño en un positioner",
                              "Behavior on %s en un %s dentro de %s (línea %d)" % (
                                  p.on, dueno.tipo, dueno.padre.tipo, dueno.padre.linea)))
    for n, r in enumerate(renglones, 1):
        sin = r.split("//")[0]
        if re.search(r"\bto\s*:\s*parent\.(width|height)\b", sin) and OK not in r:
            malas.append((nombre, n, "to: parent.width", sin.strip()[:120]))
    return sorted(malas, key=lambda x: (x[0], x[1]))


def revisar(archivos=None):
    """Todas las reglas en los .qml pedidos (por defecto, todos los de interfaz/qml)."""
    if not archivos:
        archivos = [os.path.join(CARPETA, f) for f in sorted(os.listdir(CARPETA)) if f.endswith(".qml")]
    malas = []
    for a in archivos:
        malas += revisar_archivo(a if os.path.isabs(a) or os.path.isfile(a) else os.path.join(CARPETA, a))
    return malas


def main():
    malas = revisar(sys.argv[1:])
    for archivo, linea, regla, detalle in malas:
        print("%s:%d  [%s]  %s" % (archivo, linea, regla, detalle))
    print("revisar_qml: %s" % ("%d por arreglar (o marcar con «// %s» si es a sabiendas)" % (len(malas), OK)
                               if malas else "todo en regla"))
    return 1 if malas else 0


if __name__ == "__main__":
    sys.exit(main())

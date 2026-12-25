# -*- coding: utf-8 -*-
"""
contraste.py - (15-dic, mejora 1162) ¿Se lee cada texto? Calcula el contraste (WCAG 2.1) de los colores de letra
contra su fondo y avisa de los que quedan por debajo de 4,5:1 (3:1 si la letra es grande: >= 24 px, o >= 18,7 px en
negrita). No cambia nada: solo lee.

  python PROGRAMA/herramientas/contraste.py            los textos flojos (QML y los colores de piezas.py)
  python PROGRAMA/herramientas/contraste.py --todo     también los que pasan
  python PROGRAMA/herramientas/contraste.py --fondo "#3B3B3C"   otro fondo para lo que no tiene uno propio

De dónde salen los colores:
- QML: cada `Text` con su `color` (literal, "white", Qt.rgba(...) o `raiz.x` / `x` de una `property color` del
  mismo archivo) y su `opacity` (y la de las piezas de encima, si es un número), sobre el primer `Rectangle` de
  encima con color propio (sus transparencias se mezclan sobre el fondo por defecto). Lo que no se puede leer sin
  correr el QML (colores calculados, ternarios) se cuenta aparte, no se adivina.
- piezas.py: TEXTO, TENUE, AZULADO, ORO... sobre el fondo por defecto.
El fondo por defecto es el peor caso del vidrio: (16, 17, 18) al 62 % sobre una foto gris media (128), = #3B3C3C;
las páginas van sobre fotos y no hay un fondo fijo. El tamaño de letra se pasa a píxeles con la escala de la ventana
(piezas.ESCALA, 0,605 en 1188 de ancho; --escala).
Sale 1 si hay textos flojos (para usarlo junto con revisar_compilado.py).
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import revisar_qml  # noqa: E402  (el lector de QML: piezas y sus propiedades)

PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIEZAS = os.path.join(PROG, "interfaz", "piezas.py")
NOMBRES = {"white": "#FFFFFF", "black": "#000000", "transparent": None, "red": "#FF0000", "gold": "#FFD700",
           "gray": "#808080", "grey": "#808080", "lightgray": "#D3D3D3", "darkgray": "#A9A9A9"}
FONDO = (59, 60, 60)            # (16, 17, 18) al 62 % sobre 128
ESCALA = 0.605


def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminancia(rgb):
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contraste(a, b):
    la, lb = luminancia(a), luminancia(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def mezclar(arriba, alfa, abajo):
    return tuple(round(arriba[i] * alfa + abajo[i] * (1 - alfa)) for i in range(3))


def _num(expr):
    """Un número de una expresión sencilla (0.62, 226/255, 1 - 0.3); None si tiene nombres."""
    expr = expr.strip()
    if not expr or re.search(r"[A-Za-z_]", expr):
        return None
    if not re.fullmatch(r"[\d.\s+\-*/()]+", expr):
        return None
    try:
        return float(eval(expr, {"__builtins__": {}}, {}))       # solo números y + - * / ( )
    except Exception:
        return None


def color(expr, props=None):
    """(rgb, alfa) de un color QML escrito, o None si no se puede saber sin correrlo."""
    props = props or {}
    e = expr.strip().rstrip("}").strip()
    m = re.fullmatch(r"(?:raiz|root|parent)?\.?(\w+)", e)
    if m and m.group(1) in props:
        e = props[m.group(1)]
    e = e.strip()
    if e.startswith(("'", '"')) and e.endswith(("'", '"')):
        e = e[1:-1].strip()
        if e.lower() in NOMBRES:
            if NOMBRES[e.lower()] is None:
                return (0, 0, 0), 0.0
            e = NOMBRES[e.lower()]
        h = e.lstrip("#")
        if re.fullmatch(r"[0-9A-Fa-f]{6}", h):
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)), 1.0
        if re.fullmatch(r"[0-9A-Fa-f]{8}", h):                     # #AARRGGBB
            return tuple(int(h[i:i + 2], 16) for i in (2, 4, 6)), int(h[:2], 16) / 255.0
        return None
    m = re.fullmatch(r"Qt\.rgba\((.*)\)", e)
    if m:
        partes = m.group(1).split(",")
        if len(partes) == 4:
            v = [_num(x) for x in partes]
            if None not in v:
                return tuple(max(0, min(255, round(x * 255))) for x in v[:3]), max(0.0, min(1.0, v[3]))
    return None


def _limpio(texto):
    """Como revisar_qml._sin_comentarios pero las cadenas se quedan (hacen falta los colores "#RRGGBB"): solo sus
    llaves y punto y coma se tapan, para que no cuenten como piezas ni partan propiedades."""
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
            out.append(c + "".join("x" if ch in "{};" else ch for ch in texto[i + 1:j - 1]) + (c if j <= n else ""))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _arbol(texto):
    viejo = revisar_qml._sin_comentarios
    revisar_qml._sin_comentarios = _limpio
    try:
        return revisar_qml._arbol(texto)
    finally:
        revisar_qml._sin_comentarios = viejo


def _props_color(raiz):
    """Las `property color x: ...` de todo el archivo (las de la raíz mandan)."""
    out = {}
    for p in [raiz] + list(revisar_qml._todas(raiz)):
        for m in re.finditer(r"property\s+color\s+(\w+)\s*:\s*([^;\n]+)", "".join(p.texto)):
            out.setdefault(m.group(1), m.group(2).strip())
    return out


def _tam(props):
    v = props.get("font.pixelSize")
    if v is None:
        return None
    m = re.search(r"\d+(?:\.\d+)?", v)
    if not m:
        return None
    n = float(m.group(0))
    return n * ESCALA if re.search(r"escala|px\(|\*", v) else n


def revisar_archivo(ruta, fondo=FONDO):
    texto = Path(ruta).read_text(encoding="utf-8")
    raiz = _arbol(texto)
    pc = _props_color(raiz)
    medidos, sin_saber = [], 0
    for p in revisar_qml._todas(raiz):
        if p.tipo != "Text":
            continue
        props = p.props()
        if "color" not in props:
            continue
        c = color(props["color"], pc)
        if c is None:
            sin_saber += 1
            continue
        alfa = c[1]
        op = _num(props.get("opacity", "1"))
        alfa *= op if op is not None else 1.0
        # el fondo: el primer Rectangle de encima con color propio; las opacidades de encima, si son números
        de, fondo_rgb, hubo = p.padre, fondo, None
        capas = []
        while de is not None and de.tipo is not None:
            dp = de.props()
            o = _num(dp.get("opacity", "1"))
            if o is not None:
                alfa *= o
            if hubo is None and de.tipo in ("Rectangle", "Vidrio", "Tarjeta") and "color" in dp:
                cf = color(dp["color"], pc)
                if cf is not None and cf[1] > 0:
                    capas.append(cf)
                    if cf[1] >= 0.999:
                        hubo = de
            de = de.padre
        for rgb, a in reversed(capas):          # de la de más abajo a la de más arriba
            fondo_rgb = mezclar(rgb, a, fondo_rgb)
        if alfa <= 0.02:
            continue                             # invisible (aparece con una animación: se mide su color final aparte)
        letra = mezclar(c[0], alfa, fondo_rgb)
        r = contraste(letra, fondo_rgb)
        tam = _tam(props)
        negrita = bool(re.search(r"Font\.(Bold|DemiBold|Black)|true", props.get("font.bold", "") +
                                 props.get("font.weight", "")))
        grande = tam is not None and (tam >= 24 or (negrita and tam >= 18.66))
        texto_txt = props.get("text", "")[:40]
        medidos.append((r, 3.0 if grande else 4.5, os.path.basename(ruta), p.linea, props["color"][:28], alfa,
                        fondo_rgb, tam, texto_txt))
    return medidos, sin_saber


def colores_piezas():
    out = {}
    try:
        texto = Path(PIEZAS).read_text(encoding="utf-8")
    except OSError:
        return out
    for m in re.finditer(r'^([A-Z_]+)\s*=\s*"#([0-9A-Fa-f]{6})"', texto, re.M):
        out[m.group(1)] = tuple(int(m.group(2)[i:i + 2], 16) for i in (0, 2, 4))
    return out


def main(argv):
    global ESCALA
    todo = "--todo" in argv
    fondo = FONDO
    if "--fondo" in argv:
        c = color('"%s"' % argv[argv.index("--fondo") + 1])
        if c:
            fondo = c[0]
    if "--escala" in argv:
        ESCALA = float(argv[argv.index("--escala") + 1])
    flojos, total, sin_saber = [], 0, 0
    for nombre in sorted(os.listdir(revisar_qml.CARPETA)):
        if not nombre.endswith(".qml"):
            continue
        medidos, n = revisar_archivo(os.path.join(revisar_qml.CARPETA, nombre), fondo)
        total += len(medidos)
        sin_saber += n
        for m in medidos:
            if todo or m[0] < m[1]:
                flojos.append(m)
    print("Contraste de la letra (WCAG 2.1; 4,5:1, o 3:1 si es grande). Fondo por defecto #%02X%02X%02X, escala %.3f"
          % (fondo + (ESCALA,)))
    print("QML: %d textos medidos, %d con color calculado (sin medir)." % (total, sin_saber))
    for r, meta, archivo, linea, col, alfa, f, tam, txt in sorted(flojos):
        print("  %5.2f:1 (meta %.1f)  %s:%d  color %s%s  sobre #%02X%02X%02X%s  %s" % (
            r, meta, archivo, linea, col, "" if alfa >= 0.999 else " al %d %%" % round(alfa * 100), f[0], f[1], f[2],
            "" if tam is None else "  %.0f px" % tam, txt))
    pz = colores_piezas()
    malos = []
    print("piezas.py sobre el fondo por defecto:")
    for nombre, rgb in sorted(pz.items(), key=lambda kv: contraste(kv[1], fondo)):
        r = contraste(rgb, fondo)
        if todo or r < 4.5:
            print("  %5.2f:1  %-10s #%02X%02X%02X" % ((r, nombre) + rgb))
        if r < 4.5 and nombre not in ("OSCURO",):     # OSCURO es fondo, no letra
            malos.append(nombre)
    flojos_reales = [m for m in flojos if m[0] < m[1]]
    print("Flojos: %d en QML, %d en piezas.py." % (len(flojos_reales), len(malos)))
    return 1 if flojos_reales or malos else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))

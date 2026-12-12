# -*- coding: utf-8 -*-
"""
variables.py - (5-dic, mejora 49) Todas las variables de entorno TRAILER_* que lee el programa, en un solo lugar, sacadas
del código (no se mantienen a mano): dónde se leen y el comentario de esa línea o de la de arriba.

Uso:
    python PROGRAMA/herramientas/variables.py            lista en la consola
    python PROGRAMA/herramientas/variables.py generar    reescribe PROGRAMA/docs/variables.md
    python PROGRAMA/herramientas/variables.py LIBERAR    solo las que dicen eso
"""
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
CARPETAS = ("analisis", "armado", "entrega", "interfaz", "nucleo", "herramientas", "compilar")
PATRON = re.compile(r"""["'](TRAILER_[A-Z0-9_]+)["']""")


def juntar():
    """{variable: [(archivo relativo, linea, comentario)]}"""
    out = {}
    for c in CARPETAS:
        for raiz, _, archivos in os.walk(os.path.join(PROG, c)):
            for a in archivos:
                if not a.endswith(".py") or a == "variables.py":
                    continue
                ruta = os.path.join(raiz, a)
                try:
                    with open(ruta, encoding="utf-8", errors="replace") as f:
                        lineas = f.read().splitlines()
                except OSError:
                    continue
                for i, l in enumerate(lineas):
                    for v in PATRON.findall(l):
                        com = l.split("#", 1)[1].strip() if "#" in l else ""
                        if not com and i and lineas[i - 1].strip().startswith("#"):
                            com = lineas[i - 1].strip().lstrip("#").strip()
                        rel = os.path.relpath(ruta, PROG).replace("\\", "/")
                        out.setdefault(v, []).append((rel, i + 1, com[:140]))
    return out


def texto(datos, filtro=""):
    filas = []
    for v in sorted(datos):
        if filtro and filtro.upper() not in v and not any(filtro.lower() in c.lower() for _, _, c in datos[v]):
            continue
        usos = datos[v]
        com = next((c for _, _, c in usos if c), "")
        donde = ", ".join("%s:%d" % (r, n) for r, n, _ in usos[:4]) + (" (+%d)" % (len(usos) - 4) if len(usos) > 4 else "")
        filas.append("- `%s` — %s  \n  %s" % (v, com or "(sin comentario)", donde))
    return filas


def main():
    datos = juntar()
    args = sys.argv[1:]
    if args and args[0] == "generar":
        md = ["# Variables TRAILER_* (generado por herramientas/variables.py: no editar a mano)", "",
              "%d variables. Para probar: SIEMPRE `TRAILER_LIBERAR=0` (CLAUDE.md)." % len(datos), ""] + texto(datos)
        destino = os.path.join(PROG, "docs", "variables.md")
        with open(destino, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(md) + "\n")
        print("%d variables -> %s" % (len(datos), destino))
        return
    filas = texto(datos, args[0] if args else "")
    print("\n".join(filas))
    print("\n%d variables" % len(filas))


if __name__ == "__main__":
    main()

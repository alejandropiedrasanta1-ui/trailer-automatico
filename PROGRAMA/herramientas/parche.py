# -*- coding: utf-8 -*-
"""
parche.py - (2-dic, la persona: «ahorra tokens y mejora todo para no gastar tokens o relectura») Cambios exactos en un
archivo SIN releerlo entero: cada bloque viejo debe aparecer UNA vez (o los que diga «<<<<*»: todas); da igual si el
archivo es CRLF o LF; si un .py queda con error de sintaxis o un bloque no está, NO se escribe nada.

    python PROGRAMA/herramientas/parche.py <archivo> <cambios.txt>      (o los cambios por la entrada: «-»)
    python PROGRAMA/herramientas/parche.py <archivo> <cambios.txt> --ver   (solo dice qué haría)

cambios.txt (uno o más bloques):
    <<<<
    texto viejo (exacto, con su sangría)
    ====
    texto nuevo
    >>>>
«<<<<*» en vez de «<<<<» reemplaza TODAS las veces que aparece. Dice cuántos cambió y en qué línea.
"""
import ast
import os
import sys
from pathlib import Path


def bloques(texto):
    out, i, ls = [], 0, texto.replace("\r\n", "\n").split("\n")
    while i < len(ls):
        if ls[i].rstrip() in ("<<<<", "<<<<*"):
            todas = ls[i].rstrip() == "<<<<*"
            j = next(k for k in range(i + 1, len(ls)) if ls[k].rstrip() == "====")
            k = next(m for m in range(j + 1, len(ls)) if ls[m].rstrip() == ">>>>")
            out.append(("\n".join(ls[i + 1:j]), "\n".join(ls[j + 1:k]), todas))
            i = k + 1
        else:
            i += 1
    return out


def aplicar(ruta, cambios, ver=False):
    with open(ruta, encoding="utf-8", newline="") as f:
        s = f.read()
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    informe = []
    for viejo, nuevo, todas in cambios:
        n = s.count(viejo)
        if n == 0 or (n > 1 and not todas):
            raise SystemExit("NO SE ESCRIBIÓ NADA: el bloque %s (%d veces):\n%s" % (
                "no está" if n == 0 else "se repite", n, viejo[:300]))
        linea = s[:s.find(viejo)].count("\n") + 1
        s = s.replace(viejo, nuevo) if todas else s.replace(viejo, nuevo, 1)
        informe.append("línea %d: %d cambio(s), %+d líneas" % (linea, n, (nuevo.count("\n") - viejo.count("\n")) * n))
    if ruta.lower().endswith(".py"):
        try:
            ast.parse(s)
        except SyntaxError as ex:
            raise SystemExit("NO SE ESCRIBIÓ NADA: error de sintaxis en la línea %s: %s" % (ex.lineno, ex.msg))
    if not ver:
        tmp = ruta + ".parche_tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(s.replace("\n", "\r\n") if crlf else s)
        os.replace(tmp, ruta)
    return informe


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")      # los cambios por la entrada, con acentos
    args = [a for a in sys.argv[1:] if a != "--ver"]
    if len(args) < 2:
        print(__doc__)
        sys.exit(1)
    texto = sys.stdin.read() if args[1] == "-" else Path(args[1]).read_text(encoding="utf-8")
    cs = bloques(texto)
    if not cs:
        raise SystemExit("No hay bloques <<<< ==== >>>> en los cambios.")
    for x in aplicar(args[0], cs, "--ver" in sys.argv):
        print(x)
    print("(solo mirado)" if "--ver" in sys.argv else "ok: %s" % os.path.basename(args[0]))

# -*- coding: utf-8 -*-
"""
ordenar_raiz.py - (7-dic, REGLA de la persona: «ordena tu carpeta: uno de instaladores y otro del programa; es regla
que nunca vuelva a pasar») En la carpeta del proyecto, A LA VISTA solo quedan PROGRAMA y 3 INSTALADORES.

  - lo que va oculto (.git*, .github, .claude, CLAUDE.md, .cf, desktop.ini y cualquier nombre que empiece con punto)
    se oculta si quedó a la vista
  - cualquier otra cosa suelta en la raíz se MUEVE (nunca se borra) a PROGRAMA/datos/SUELTOS DE LA RAIZ/<nombre>
    (si ya hay uno igual, con « (2)»); si no se puede mover (en uso), solo se avisa

Uso:  python PROGRAMA/herramientas/ordenar_raiz.py            dice qué está fuera de sitio (no cambia nada)
      python PROGRAMA/herramientas/ordenar_raiz.py --hacer     lo arregla
      ... --hacer --gancho   como lo corre Claude Code al terminar cada turno (gancho Stop de .claude/settings.json):
                             callado si todo está en orden; si movió algo o no pudo, un JSON con «systemMessage»
"""
import json
import os
import shutil
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
A_LA_VISTA = {"PROGRAMA", "3 INSTALADORES", "INSTALADORES"}      # (25-dic) apareció con el nombre corto: que no se vaya a SUELTOS
OCULTOS = {"CLAUDE.md", "desktop.ini", "Icon\r"}          # además, todo lo que empieza con «.»
DESTINO_REL = "PROGRAMA/datos/SUELTOS DE LA RAIZ"
DESTINO = os.path.join(RAIZ, *DESTINO_REL.split("/"))
_OCULTO = 0x2                                           # FILE_ATTRIBUTE_HIDDEN


def _atributos(ruta):
    if os.name != "nt":
        return None
    import ctypes
    a = ctypes.windll.kernel32.GetFileAttributesW(ruta)
    return None if a == 0xFFFFFFFF else a


def _ocultar(ruta):
    import ctypes
    a = _atributos(ruta)
    return a is not None and bool(ctypes.windll.kernel32.SetFileAttributesW(ruta, a | _OCULTO))


def revisar():
    """[(nombre, 'ocultar' | 'mover')] de lo que está fuera de sitio en la raíz."""
    fuera = []
    for n in sorted(os.listdir(RAIZ)):
        if n in A_LA_VISTA:
            continue
        if n.startswith(".") or n in OCULTOS:
            a = _atributos(os.path.join(RAIZ, n))       # en Mac/Linux lo que empieza con «.» ya va oculto
            if a is not None and not a & _OCULTO:
                fuera.append((n, "ocultar"))
            continue
        fuera.append((n, "mover"))
    return fuera


def _libre(n, es_archivo):
    base, ext = os.path.splitext(n) if es_archivo else (n, "")
    d, k = os.path.join(DESTINO, n), 2
    while os.path.exists(d):
        d, k = os.path.join(DESTINO, "%s (%d)%s" % (base, k, ext)), k + 1
    return d


def ordenar():
    """Arregla lo de revisar(). Devuelve (movidos, problemas): textos para avisar."""
    movidos, problemas = [], []
    for n, que in revisar():
        r = os.path.join(RAIZ, n)
        if que == "ocultar":
            if not _ocultar(r):
                problemas.append("%s: no se pudo ocultar" % n)
            continue
        try:
            os.makedirs(DESTINO, exist_ok=True)
            d = _libre(n, os.path.isfile(r))
            shutil.move(r, d)
            movidos.append("%s -> %s/%s" % (n, DESTINO_REL, os.path.basename(d)))
        except OSError as ex:
            problemas.append("%s: suelto en la raíz y no se pudo mover (%s)" % (n, ex))
    return movidos, problemas


def main(args):
    if "--hacer" not in args:
        fuera = revisar()
        for n, que in fuera:
            print("%s: %s" % (n, "a la vista: se ocultaría" if que == "ocultar"
                              else "suelto en la raíz: iría a " + DESTINO_REL))
        if not fuera:
            print("Raíz en orden: a la vista solo PROGRAMA y 3 INSTALADORES.")
        return 0
    movidos, problemas = ordenar()
    if "--gancho" in args:
        if movidos or problemas:
            print(json.dumps({"systemMessage": "Raíz del proyecto: a la vista solo PROGRAMA y 3 INSTALADORES. "
                              + " · ".join(["movido (no borrado) " + m for m in movidos] + problemas)},
                             ensure_ascii=True))         # ASCII: la consola de Windows no lo estropea
        return 0
    for m in movidos:
        print("movido (no borrado): " + m)
    for p in problemas:
        print(p)
    if not movidos and not problemas:
        print("Raíz en orden: a la vista solo PROGRAMA y 3 INSTALADORES.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as ex:                             # como gancho nunca debe trabar a Claude Code
        print(json.dumps({"systemMessage": "ordenar_raiz.py falló: %s" % ex}, ensure_ascii=True))
        sys.exit(0)

# -*- coding: utf-8 -*-
"""
piezas_mac.py - (25-dic) Que a la .app no le falte ninguna libreria: cada binario dice cuales carga y cada una tiene que estar dentro de la app
o ser de macOS. Lee los archivos (como «otool -L»), sin las herramientas de Xcode.

    python3 piezas_mac.py <x.app>          sale con 1 si a alguno le falta algo, y dice a quien y que

Por que: desde que la receta deja fuera lo que Qt trae y no se usa (herramientas/licencias.sobra: el navegador, el 3D y los modulos que son solo
GPL), quitar uno de mas no se nota al compilar ni en la autoprueba: se nota en la Mac de la persona, cuando toca esa pieza. Tampoco puede
quedar ninguna que busque una libreria en la Mac donde se compilo (/opt/homebrew, /usr/local).
"""
import os
import struct
import sys

ARM64 = 0x0100000C
CARGA = {0xC: "", 0x8000001F: "", 0x80000023: "", 0x20: "", 0x80000018: "floja"}      # LOAD, REEXPORT, UPWARD, LAZY y WEAK (floja: puede faltar)
RPATH = 0x8000001C


def lee(ruta):
    """([(libreria, floja)], [rpath]) de un Mach-O de 64 bits (su parte arm64), o None si no es uno."""
    with open(ruta, "rb") as f:
        cab = f.read(4096)
        base = 0
        if cab[:4] == b"\xca\xfe\xba\xbe":
            n = struct.unpack(">I", cab[4:8])[0]
            if n > 8:                                               # (una clase de Java empieza igual)
                return None
            trozos = [struct.unpack(">5I", cab[8 + 20 * i:28 + 20 * i]) for i in range(n)]
            base = next((donde for cpu, _s, donde, _t, _a in trozos if cpu == ARM64), None)
            if base is None:
                return None
            f.seek(base)
            cab = f.read(4096)
        if cab[:4] != b"\xcf\xfa\xed\xfe":
            return None
        cuantas, tam = struct.unpack("<2I", cab[16:24])
        f.seek(base + 32)
        mandos = f.read(tam)
    libs, rpaths, p = [], [], 0
    for _ in range(cuantas):
        que, largo = struct.unpack("<2I", mandos[p:p + 8])
        if que in CARGA or que == RPATH:
            donde = struct.unpack("<I", mandos[p + 8:p + 12])[0]
            texto = mandos[p + donde:p + largo].split(b"\0", 1)[0].decode("utf-8", "replace")
            if que == RPATH:
                rpaths.append(texto)
            else:
                libs.append((texto, bool(CARGA[que])))
        p += largo
    return libs, rpaths


def faltan(app):
    """([(binario, libreria que no encuentra)], [las flojas que faltan], cuantos miro). Rutas dentro de la app."""
    app = os.path.abspath(app)
    macos = os.path.join(app, "Contents", "MacOS")
    todos = {}
    for c, _, fs in os.walk(app):
        for n in fs:
            r = os.path.join(c, n)
            if not os.path.islink(r):
                d = lee(r)
                if d is not None:
                    todos[r] = d
    del_programa = [x for r, d in todos.items() if os.path.dirname(r) == macos for x in d[1]]
    mal, flojas = [], []
    for r, (libs, rpaths) in sorted(todos.items()):
        aqui = os.path.dirname(r)

        def suelta(x):
            return os.path.normpath(x.replace("@loader_path", aqui).replace("@executable_path", macos))
        for lib, floja in libs:
            if lib.startswith(("/usr/lib/", "/System/")):
                continue                                             # de macOS (no estan en el disco: van en su cache)
            if lib.startswith("@rpath/"):
                sitios = [os.path.join(suelta(rp), lib[7:]) for rp in rpaths + [x for x in del_programa if not x.startswith("@loader_path")]]
            elif lib.startswith("@"):
                sitios = [suelta(lib)]
            else:
                sitios = []                                          # una ruta de la Mac que compilo: en otra no esta
            if os.path.basename(lib) == os.path.basename(r) and not sitios:
                continue                                             # (su propio nombre)
            if not any(os.path.exists(s) for s in sitios):
                (flojas if floja else mal).append((os.path.relpath(r, app), lib))
    return mal, flojas, len(todos)


def main(args):
    mal, flojas, n = faltan(args[0])
    print("%d binarios: %s" % (n, "ninguno busca una libreria que no este" if not mal else "a %d les falta algo" % len({b for b, _ in mal})))
    for b, lib in mal[:25]:
        print("    %s  no encuentra  %s" % (b, lib))
    for b, lib in flojas[:5]:
        print("    (puede faltar) %s  →  %s" % (b, lib))
    return 1 if mal or not n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

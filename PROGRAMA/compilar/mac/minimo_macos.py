# -*- coding: utf-8 -*-
"""
minimo_macos.py - (25-dic) Desde que macOS sirve DE VERDAD el programa: el «minos» de cada binario del .app (lo mismo que dice
«vtool -show-build»), leido del archivo, sin las herramientas de Xcode.

    python3 minimo_macos.py <x.app | carpeta>                     el mayor, de quien es y cuantos binarios piden cada version
    python3 minimo_macos.py <x.app> --poner [--tope 14.4]         lo escribe en su Info.plist (LSMinimumSystemVersion); despues hay que firmar

Por que: Qt mira al abrirse si el macOS es mas viejo que el suyo y, si lo es, se cierra; la persona hace doble clic y no pasa nada. Con el
minimo verdadero en el Info.plist lo explica macOS, en su idioma y antes de abrir nada. Con --tope, sale con 1 si una libreria nueva pide mas
que eso (paso con OpenCV 5.1, hecha para macOS 15): se fija su version anterior en construir_mac.sh en vez de dejar gente fuera sin querer.
"""
import os
import plistlib
import re
import struct
import sys

ARM64 = 0x0100000C
# declaran mas de lo que piden y NO impiden abrir (macOS no mira el minos de una libreria al cargarla; probado: PySide6 6.12.1 anda en las
# Mac de GitHub con macOS 15): los modulos de Python de PySide6 y shiboken6 (26.0) y MediaPipe (15.0 desde la 1.3; si no cargara, solo
# faltan ojos y sonrisa). El que manda es Qt (14.4): QtCore trae su propio aviso («Qt requires macOS … or later») y se cierra
NO_IMPIDEN = re.compile(r"(^|/)(PySide6/([^/]+\.abi3\.so|Qt/plugins/designer/[^/]+)|shiboken6/[^/]+|lib(pyside|shiboken)6[^/]*\.dylib|"
                        r"mediapipe/.+\.dylib)$")


def minos(ruta):
    """(mayor, menor) del macOS que pide un Mach-O de 64 bits (su parte arm64 si es universal), o None si no es uno."""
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
    p, peor = 0, (0, 0)
    for _ in range(cuantas):
        que, largo = struct.unpack("<2I", mandos[p:p + 8])
        v = mandos[p + 12:p + 16] if que == 0x32 else (mandos[p + 8:p + 12] if que == 0x24 else b"")      # BUILD_VERSION · VERSION_MIN_MACOSX
        if v:
            v = struct.unpack("<I", v)[0]
            peor = max(peor, (v >> 16, v >> 8 & 255))
        p += largo
    return peor


def mirar(carpeta):
    """[((mayor, menor), ruta dentro de la carpeta)] de todos sus binarios, los que mas piden primero."""
    out = []
    for c, _, fs in os.walk(carpeta):
        for n in fs:
            ruta = os.path.join(c, n)
            if not os.path.islink(ruta):
                v = minos(ruta)
                if v is not None:
                    out.append((v, os.path.relpath(ruta, carpeta)))
    return sorted(out, reverse=True)


def en_texto(v):
    return "%d.%d" % v


def main(args):
    tope = args[args.index("--tope") + 1] if "--tope" in args else None
    carpeta = args[0]
    todos = mirar(carpeta)
    if not todos:
        print("Sin binarios de Mac en %s" % carpeta)
        return 1
    cuentan = [x for x in todos if not NO_IMPIDEN.search(x[1].replace(os.sep, "/"))]
    mayor = cuentan[0][0]
    cuenta = {}
    for v, _ in todos:
        cuenta[v] = cuenta.get(v, 0) + 1
    print("macOS %s o mas nuevo · %d binarios: %s" % (en_texto(mayor), len(todos),
                                                    " · ".join("%s %d" % (en_texto(v), n) for v, n in sorted(cuenta.items(), reverse=True))))
    for v, ruta in [x for x in cuentan if x[0] == mayor][:6]:
        print("    %s  %s" % (en_texto(v), ruta))
    if tope and mayor > tuple(int(x) for x in tope.split(".")[:2]):
        print("Piden mas que macOS %s: fija una version anterior de esas librerias (construir_mac.sh)." % tope)
        return 1
    if "--poner" in args:
        ruta = os.path.join(carpeta, "Contents", "Info.plist")
        with open(ruta, "rb") as f:
            d = plistlib.load(f)
        d["LSMinimumSystemVersion"] = en_texto(mayor)
        with open(ruta, "wb") as f:
            plistlib.dump(d, f)
        print("Info.plist: LSMinimumSystemVersion %s" % en_texto(mayor))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

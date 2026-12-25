"""Hace el .qsb de un sombreador (.frag o .vert) con su versión de Windows YA compilada: python PROGRAMA/herramientas/sombreador.py <x.frag> [salida.qsb]

(22-dic, MEDIDO) `pyside6-qsb --hlsl 50` guarda el sombreador como TEXTO y Windows lo compila la primera vez que se pinta: 13-25 ms
de ventana parada en ese cuadro. Aquí se compila antes (con d3dcompiler_47.dll, que trae Windows) y va dentro del .qsb (DXBC).
Si alguien lo rehace con la orden de siempre no se rompe nada: solo vuelve ese tirón."""
import ctypes
import os
import re
import subprocess
import sys
import tempfile


def dxbc(hlsl, perfil=b"ps_5_0"):
    """El HLSL (bytes) compilado para ps_5_0 (vs_5_0 si es de vértices); con un error, el texto de Windows."""
    f = ctypes.WinDLL("d3dcompiler_47.dll").D3DCompile
    P = ctypes.c_void_p
    f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, P, P, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint,
                  ctypes.c_uint, ctypes.POINTER(P), ctypes.POINTER(P)]
    f.restype = ctypes.c_long

    def leer(b):                                  # ID3DBlob: GetBufferPointer (3) y GetBufferSize (4)
        tabla = ctypes.cast(b, ctypes.POINTER(ctypes.POINTER(P)))[0]
        return ctypes.string_at(ctypes.WINFUNCTYPE(P, P)(tabla[3])(b), ctypes.WINFUNCTYPE(ctypes.c_size_t, P)(tabla[4])(b))
    codigo, error = P(), P()
    if f(hlsl, len(hlsl), None, None, None, b"main", perfil, 0, 0, ctypes.byref(codigo), ctypes.byref(error)):
        raise RuntimeError(leer(error).decode(errors="replace"))
    return leer(codigo)


def hacer(frag, salida=None):
    salida = salida or frag + ".qsb"
    with open(frag, encoding="utf-8") as f:
        sitios = {n: int(b) for b, n in re.findall(r"binding\s*=\s*(\d+)\s*\)\s*uniform\s+sampler2D\s+(\w+)", f.read())}
    with tempfile.TemporaryDirectory() as t:
        def qsb(*a):
            subprocess.run(["pyside6-qsb", *a], check=True, capture_output=True, stdin=subprocess.DEVNULL)
        x = os.path.join(t, "x.qsb")
        qsb("--glsl", "100es,120,150", "--hlsl", "50", "--msl", "12", "-o", x, frag)
        qsb("-x", "hlsl,50", "-o", os.path.join(t, "x.hlsl"), x)
        with open(os.path.join(t, "x.hlsl"), encoding="utf-8") as f:
            h = f.read()
        # el DXBC metido aparte no lleva la tabla de enlaces y Qt le da a cada imagen el registro de su «binding»
        for n, b in sitios.items():
            h, k = re.subn(r"(\b(?:%s|_%s_sampler)\s*:\s*register\([ts])\d+\)" % (n, n), r"\g<1>%d)" % b, h)
            if k != 2:
                raise RuntimeError("no encuentro los registros de «%s» en el HLSL" % n)
        with open(os.path.join(t, "x.dxbc"), "wb") as f:
            f.write(dxbc(h.encode(), b"vs_5_0" if frag.endswith(".vert") else b"ps_5_0"))
        qsb("-r", "dxbc,50,x.dxbc" if os.getcwd() == t else "dxbc,50,%s" % os.path.join(t, "x.dxbc"), x)
        with open(x, "rb") as f:
            hecho = f.read()
    with open(salida, "wb") as f:
        f.write(hecho)
    return salida, len(hecho)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    print("%s · %d bytes" % hacer(*sys.argv[1:3]))

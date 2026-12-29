# -*- coding: utf-8 -*-
"""probar_nombres.py - (28-dic) Un video terminado nunca se pierde porque otro del mismo evento se llame igual (rutas._guarda_el_de_antes): el de 30 min
de la boda 62 desapareció al armar el de 15. Con videos inventados de unos segundos y una carpeta aparte. ~5 s.

    python PROGRAMA/herramientas/probar_nombres.py
"""
import os
import subprocess
import sys
import tempfile

T = tempfile.mkdtemp(prefix="nombres_")
os.environ.update(TRAILER_DATOS=T, TRAILER_SALIDA=os.path.join(T, "salida"), TRAILER_LIBERAR="0")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402


def sale(nombre, seg):
    """Un video recién renderizado, suelto en VIDEO TERMINADO, y se ordena como tras un armado."""
    b = rutas.videos_terminados("BODA X")
    assert os.path.normcase(b).startswith(os.path.normcase(T)), b
    os.makedirs(b, exist_ok=True)
    f = os.path.join(b, nombre)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=64x36:r=24:d=%s" % seg, "-c:v", "libx264", f], check=True)
    r = rutas.ordenar_videos("BODA X", [("linea", True, f)], lambda *_a: None)[0][2]
    return r


def hay():
    return {os.path.basename(v): round(rutas.duracion(v)) for v in rutas.videos_del_evento("BODA X")}


sale("VIDEO LARGO MI BODA.mov", 180)
r = sale("VIDEO LARGO MI BODA.mov", 90)
assert hay() == {"VIDEO LARGO MI BODA (3 MIN).mov": 180, "VIDEO LARGO MI BODA.mov": 90} and r.endswith("VIDEO LARGO MI BODA.mov"), hay()
sale("VIDEO LARGO MI BODA.mov", 90)                              # el mismo, rearmado: se reemplaza
assert len(hay()) == 2, hay()
sale("VIDEO LARGO MI BODA.mov", 180)                             # vuelve el largo: su copia de antes es la misma, y el otro se guarda
assert hay() == {"VIDEO LARGO MI BODA (3 MIN).mov": 180, "VIDEO LARGO MI BODA (2 MIN).mov": 90, "VIDEO LARGO MI BODA.mov": 180}, hay()
sale("TRAILER FINAL MI BODA.mp4", 30)
sale("TRAILER FINAL MI BODA.mov", 60)                            # otra extensión, mismo nombre: también dice cuál es
assert {"TRAILER FINAL MI BODA (30 S).mp4", "TRAILER FINAL MI BODA.mov"} <= set(hay()), hay()
print("TODO BIEN: ningún video terminado se pierde", hay())

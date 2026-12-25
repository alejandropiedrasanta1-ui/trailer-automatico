# -*- coding: utf-8 -*-
"""probar_dias_gratis.py - (25-dic) Los 3 días de prueba gratis EN UNA MAC (nucleo/prueba_gratis.py). La prueba larga, con reloj y servidor
de mentira, es herramientas/probar_prueba_gratis.py, pero usa el registro de Windows; aquí, lo que en la Mac es distinto: las dos copias
son archivos (~/.trailer_automatico/prueba.dat y ~/Library/Preferences/shop.cinemaproductions.trailer) y el equipo se reconoce con ioreg.

  python3 PROGRAMA/compilar/mac/probar_dias_gratis.py       (1 s, sin internet; con un usuario inventado: no toca tu licencia ni tu prueba)"""
import os
import shutil
import sys
import tempfile

if sys.platform == "win32":                          # ahí la segunda copia es el registro y HOME no manda: tocaría la prueba de verdad
    sys.exit("Esto es solo para la Mac: en Windows, herramientas/probar_prueba_gratis.py")
PROG = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
YO = tempfile.mkdtemp(prefix="trailer_dias_")
os.environ.update(HOME=YO, TRAILER_DATOS=os.path.join(YO, "datos"), TRAILER_CON_LICENCIA="1", TRAILER_LIBERAR="0")
sys.path.insert(0, os.path.join(PROG, "nucleo"))
import licencia  # noqa: E402
import prueba_gratis as pg  # noqa: E402

mal = 0


def ver(bien, que):
    global mal
    mal += not bien
    print("%-6s %s" % ("OK" if bien else "FALLA", que), flush=True)


def ahora():
    pg._CACHE["t"] = None                            # (lo recuerda 5 s)
    return pg.estado()["codigo"]


def main():
    dos = pg._archivos()
    ver(sys.platform != "darwin" or dos == [os.path.join(YO, ".trailer_automatico", "prueba.dat"),
                                             os.path.join(YO, "Library", "Preferences", "shop.cinemaproductions.trailer")], "las dos copias, en su sitio")
    yo = licencia.id_equipo()
    ver(len(yo) == 19 and yo == licencia.id_equipo(), "el equipo tiene su número y no cambia (…%s)" % yo[-4:])
    ver(ahora() == "nunca" and pg.disponible() and not licencia.vigente(), "sin empezar, no se puede armar y se ofrece la prueba")
    ver(pg.empezar() and ahora() == "prueba" and licencia.vigente(), "al empezarla, se puede armar")
    ver(all(os.path.isfile(x) for x in dos), "quedó guardada en las dos")
    for x in dos:
        os.remove(x)
        ver(ahora() == "prueba" and os.path.isfile(x), "borrar %s no la quita ni la reinicia" % os.path.basename(x))
    with open(dos[0], encoding="utf-8") as f:
        texto = f.read()
    for x in dos:
        with open(x, "w", encoding="utf-8") as f:
            f.write(texto.replace('"usado": 0.0', '"usado": -99999.0'))
    ver(ahora() == "terminada" and not licencia.vigente(), "editada a mano, cuenta como gastada")
    for x in dos:
        with open(x, "w", encoding="utf-8") as f:
            f.write(texto)
    ver(ahora() == "prueba", "con la buena, sigue")
    pg.gastar()
    ver(ahora() == "terminada" and not pg.disponible() and not licencia.vigente(), "con una licencia de por medio ya no hay prueba")
    v = pg.para_ver()
    ver(v["codigo"] == "terminada" and v["dias"] == 3, "la ventana lo dibuja como terminada")
    print("TODO BIEN" if not mal else "%d FALLAS" % mal)
    return 1 if mal else 0


if __name__ == "__main__":
    try:
        cod = main()
    finally:
        shutil.rmtree(YO, ignore_errors=True)
    sys.exit(cod)

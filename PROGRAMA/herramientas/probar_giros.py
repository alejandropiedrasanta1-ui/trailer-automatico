# -*- coding: utf-8 -*-
"""probar_giros.py - (31-dic) Que una toma de cabeza no llegue al video: cómo se decide que lo está (orientacion), cómo se giran sus planos
en la línea (renderizar._corregir_al_reves, con un DaVinci de mentira) y que lo del salón no sea de la ceremonia (analizar_material). Sin
DaVinci, sin tarjeta y sin material: segundos."""
import os
import sys

os.environ["TRAILER_LIBERAR"], os.environ["TRAILER_NO_ESCRIBIR_MATERIAL"] = "0", "1"
if not os.environ.get("TRAILER_DATOS"):
    import tempfile
    os.environ["TRAILER_DATOS"] = tempfile.mkdtemp(prefix="probar_giros_")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas                                                                      # noqa: E402,F401
import numpy as np                                                                # noqa: E402

FALLOS = []


def ver(que, bien):
    print("%s  %s" % ("bien " if bien else "FALLA", que))
    if not bien:
        FALLOS.append(que)


def giros():
    """Las caras de cada giro se inventan: la imagen lleva en su primer punto el giro con que se la mira."""
    import caras
    import orientacion as o
    img = np.zeros((90, 160, 3), np.uint8)
    for q, (y, x) in enumerate(((0, 0), (0, 159), (89, 159), (89, 0))):           # la esquina que queda arriba a la izquierda tras q giros
        img[y, x] = q + 1
    miradas = []

    def pone(por_giro):
        def detectar(im, alto_min=None):
            q = int(im[0, 0, 0]) - 1
            miradas.append(q)
            return [(0, 0, 0, im.shape[0] * alto / 100.0, [], p) for alto, p in por_giro[q]]
        caras.detectar = detectar
        miradas.clear()
    antes = caras.detectar
    try:
        # la 015 de la boda 82 a los 10,3 s: UNA cara falsa «derecha» y cinco de verdad boca abajo
        pone([[(17.7, .87)], [], [(16.2, .92), (16, .91), (7.8, .91), (19.5, .88), (8.5, .86)], []])
        ver("una cara falsa derecha no tapa a cinco boca abajo", o._voto(img)[0] == 180)
        ver("y en el análisis, igual", o._votar([img] * 5)[0] == [180] * 5)
        pone([[(20, .9), (18, .9)], [], [], []])
        ver("dos caras derechas: no se mira de lado, pero boca abajo sí", not o._voto(img)[0] and sorted(miradas) == [0, 2])
        pone([[(20, .9)], [], [], []])
        ver("una sola cara derecha: se miran los cuatro giros", not o._voto(img)[0] and sorted(miradas) == [0, 1, 2, 3])
        # lo ya medido con el atajo: se mira otra vez, una sola, y sin encender ninguna IA
        guardado = o._clave, o._imagenes, o._por_ia, o._guardar
        o._clave, o._guardar = (lambda r: r), (lambda: None)
        o._por_ia = lambda _i: ver("no se le pregunta a la IA", False)
        try:
            o._leer().update({"v": {"girar": 0, "como": "caras", "votos": [180, 180, 0, 0, 0]}, "d": {"girar": 0, "como": "caras", "votos": [0, 0]},
                              "s": {"girar": 0, "como": "caras", "votos": [0, 0]}, "m": {"girar": 0, "como": "caras", "votos": [0, 0]}})
            o._imagenes = lambda *_a: [img] * 5
            pone([[(17.7, .87)], [], [(16.2, .92), (16, .91), (7.8, .91), (19.5, .88), (8.5, .86)], []])
            ver("la ya medida con votos de los dos lados se corrige", o.medir("v", 0)["girar"] == 180)
            ver("y la que el archivo marca de cabeza", o.medir("d", 0, de_cabeza=True)["girar"] == 180)
            miradas.clear()
            ver("las demás, y las ya corregidas, no se miran otra vez", o.medir("m", 0)["girar"] == 0 and o.medir("v", 0)["girar"] == 180
                and o.medir("d", 0, de_cabeza=True)["girar"] == 180 and not miradas)
            pone([[], [], [], []])
            ver("si ahora no se ve ninguna cara, vale lo de antes", o.medir("s", 0, de_cabeza=True)["girar"] == 0)
        finally:
            o._clave, o._imagenes, o._por_ia, o._guardar = guardado
            o._cache.clear()
        pone([[], [], [], [(20, .9), (15, .9)]])
        ver("de lado", o._voto(img)[0] == 270)
    finally:
        caras.detectar = antes


class _Clip:
    def __init__(self, nombre, ini, fin, ruta, giro=0.0):
        self.d, self.p = (nombre, ini, fin, ruta), {"RotationAngle": giro, "CompositeMode": 0}

    def GetName(self):
        return self.d[0]

    def GetStart(self):
        return self.d[1]

    def GetEnd(self):
        return self.d[2]

    def GetMediaPoolItem(self):
        return self

    def GetClipProperty(self, _c):
        return self.d[3]

    def GetProperty(self, c):
        return self.p.get(c)

    def SetProperty(self, c, v):
        self.p[c] = v
        return True


class _Linea:
    def __init__(self, clips):
        self.clips = clips

    def GetName(self):
        return "L"

    def GetSetting(self, _c):
        return "30"

    def GetStartFrame(self):
        return 0

    def GetTrackCount(self, _t):
        return 1

    def GetItemListInTrack(self, _t, _p):
        return self.clips


class _Resolve:
    def __init__(self, tl):
        self.tl = tl
    GetProjectManager = GetCurrentProject = lambda self: self

    def GetTimelineCount(self):
        return 1

    def GetTimelineByIndex(self, _i):
        return self.tl

    def SetCurrentTimeline(self, _t):
        return True

    def OpenPage(self, _p):
        return True


def _corrige(siguen):
    """Una toma de cabeza en dos planos, otro suyo ya girado y uno de otra toma. siguen: lo que la revisión ve después de girar."""
    import renderizar as r
    a, b = r"X:\V 015.MOV", r"X:\V 016.MOV"
    cl = [_Clip("V 015.MOV", 0, 30, a), _Clip("V 016.MOV", 30, 60, b), _Clip("V 015.MOV", 60, 90, a), _Clip("V 015.MOV", 90, 120, a, 180.0)]
    tl, hechos, dicho = _Linea(cl), [], []
    al_reves = {"L": [(0.0, 1.0, 180)]}

    def terminar(nombre, _ruta):
        hechos.append(nombre)
        if len(hechos) == 1 and siguen:
            al_reves[nombre] = siguen
    guardado = r.motor.conectar_resolve, r.motor.dejar_editable, r._puede_venir_al_reves
    r.motor.conectar_resolve, r.motor.dejar_editable, r._puede_venir_al_reves = lambda _l: _Resolve(tl), lambda *_a: None, lambda _i: True
    try:
        r._corregir_al_reves(dicho.append, [{"TimelineName": "L", "JobId": "1"}], {"L": "v.mp4"}, al_reves, {}, lambda _j: True, terminar, "E")
    finally:
        r.motor.conectar_resolve, r.motor.dejar_editable, r._puede_venir_al_reves = guardado
    return [abs(c.GetProperty("RotationAngle")) for c in cl], len(hechos)


def planos():
    ver("se giran los dos planos de esa toma y nada más", _corrige([]) == ([180.0, 0.0, 180.0, 180.0], 1))
    ver("si girada sigue al revés, vuelven los dos a como estaban", _corrige([(0.0, 1.0, 180)]) == ([0.0, 0.0, 0.0, 180.0], 2))


def salon(civil=False):
    """La iglesia hasta las 17:00 en un sitio; desde las 18:00, el salón en otro: un video y dos fotos que la IA cree «de ceremonia»."""
    import analizar_material as am
    import derivados

    def toma(n, hora, ia, tipo="video", sitio=None, **mas):
        return dict(tipo=tipo, nombre=n, hora="2026-12-19T%s:00" % hora, reloj="ok", momento="IGLESIA", sitio=sitio,
                    ia=dict(momento=ia, v=1, etiquetas=["altar"] if ia == "IGLESIA" else [], detalle=dict(mas)))
    its = [toma("I%d" % k, "16:%02d" % (k * 9), "IGLESIA", sitio=0) for k in range(6)] + \
          [toma("S1", "17:44", "FIESTA", sitio=1), toma("S2", "17:48", "IGLESIA", sitio=1, clave="anillos" if civil else "ninguno"),
           toma("F1", "17:52", "IGLESIA", "foto"), toma("F2", "18:20", "IGLESIA", "foto")] + \
          [toma("S%d" % (3 + k), "18:%02d" % (28 + 3 * k), "FIESTA", sitio=1) for k in range(8)]
    antes = derivados._gps_de
    derivados._gps_de = lambda items: {id(i): (14.6 + i["sitio"] * 0.004, -90.67, 5.0) for i in items if i.get("sitio") is not None}
    try:
        am._momento_por_el_lugar(its, fotos=True)
    finally:
        derivados._gps_de = antes
    return {i["nombre"]: i["ia"]["momento"] for i in its}


def lugar():
    m = salon()
    ver("lo que se bendice en el salón es de la fiesta (video y fotos)", [m[k] for k in ("S2", "F1", "F2")] == ["FIESTA"] * 3)
    ver("la iglesia sigue siendo la iglesia", all(m["I%d" % k] == "IGLESIA" for k in range(6)))
    m = salon(civil=True)
    ver("con anillos en el salón (allí también se casaron), no se toca", [m[k] for k in ("S2", "F1", "F2")] == ["IGLESIA"] * 3)


if __name__ == "__main__":
    giros()
    planos()
    lugar()
    print("TODO BIEN" if not FALLOS else "FALLAN %d" % len(FALLOS))
    sys.exit(1 if FALLOS else 0)

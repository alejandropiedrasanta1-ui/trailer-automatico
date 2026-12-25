# -*- coding: utf-8 -*-
"""ver_isla.py - (25-dic) El estilo «Isla» (interfaz/qml/Isla.qml) solo, con datos de muestra: sin abrir el programa, sin DaVinci y sin robar
el foco ni el ratón (la ventana va transparente). Para mirar cada pantalla y cada cambio cuadro a cuadro mientras se toca.

  python PROGRAMA/herramientas/ver_isla.py hoja [--tam 1600x900] [--solo sala,amplio]      cada pantalla, ya quieta, en una hoja
  python PROGRAMA/herramientas/ver_isla.py mueve "sala>fino" [--dura 1200] [--cuadros 12]   un cambio, cuadro a cuadro
Sale en %TEMP%/ver_isla (o --salida). Las fotos, libres (Unsplash): datos/pruebas/redisenos/comun o recursos/inicio_fotos."""
import argparse
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
sys.path[:0] = [os.path.join(PROG, "nucleo"), os.path.join(PROG, "interfaz")]
import rutas  # noqa: F401,E402
from PySide6.QtCore import QCoreApplication, QPointF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtQml import QQmlComponent, QQmlEngine  # noqa: E402
from PySide6.QtQuick import QQuickView  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

LIBRES = os.path.join(PROG, "datos", "pruebas", "redisenos", "comun", "fotos")
if not os.path.isdir(LIBRES):
    LIBRES = os.path.join(PROG, "recursos", "inicio_fotos")
F = lambda k: QUrl.fromLocalFile(os.path.join(LIBRES, k + ".jpg")).toString()
B = ["boda_10", "boda_17", "boda_11", "boda_14", "boda_05", "boda_09", "boda_13", "boda_01", "boda_18", "boda_07", "boda_03", "boda_12"]


def cortes(n, s):
    import random
    r = random.Random(s)
    p = [r.uniform(.5, 1.6) for _ in range(n)]
    t, q = sum(p), []
    for x in p[:-1]:
        q.append((q[-1] if q else 0) + x / t)
    return q


SALA = {"pagina": 0, "nombre": "Ana & José", "carpetas": [{"nombre": "Boda Ana y José", "ruta": "x"}], "foto": 260, "video": 96, "dron": 9, "fotos": [F(k) for k in B[:5]],
        "salidas": [{"clave": "a", "txt": "1", "si": True}, {"clave": "b", "txt": "3", "si": False}, {"clave": "c", "txt": "2:55", "si": False}, {"clave": "d", "txt": "15", "si": False}, {"clave": "e", "txt": "30", "si": True}], "verticales": 2,
        "hecho": [["videos", "Videos", "play"], ["editar", "Editar en DaVinci", "corte"], ["renderizar", "Renderizar lo editado", "video"]],
        "logo": QUrl.fromLocalFile(os.path.join(PROG, "recursos", "icono_fuente.png")).toString()}
HOR = {"propias": [{"nombre": n, "titulo": n, "dur": d, "marcada": m, "portada": F(p), "cortes": cortes(c, c), "ejemplo": e, "captions_ok": True, "trae_captions": False} for n, d, m, p, c, e in
                   (("H0", 60, True, "boda_14", 22, False), ("H1", 180, False, "boda_05", 58, True), ("H2", 175, False, "boda_17", 46, False))],
       "largas": [{"nombre": n, "titulo": n, "dur": d, "marcada": m, "portada": F(p), "cortes": cortes(c, c), "ejemplo": False, "captions_ok": False, "trae_captions": False} for n, d, m, p, c in (("L1", 900, False, "boda_03", 74), ("L2", 1800, True, "boda_07", 96))],
       "captions": ["H0"], "cristiana": False, "intros": ["Zoom", "Muro"], "intro": 0, "final_nombre": "Igual"}
VER = {"lista": [{"nombre": n, "dur": d, "portada": F(p), "cortes": cortes(12, 3), "trae_captions": False} for n, d, p in (("V1", 62, "boda_10"), ("V2", 24, "boda_15"), ("V3", 30, "boda_18"), ("V4", 41, "boda_09"))], "marcadas": ["V1", "V3"], "captions": ["V1"],
       "opciones": [{"clave": "titulo", "texto": "Título", "si": True}, {"clave": "destellos", "texto": "Destellos", "si": True}, {"clave": "trans", "texto": "Transiciones", "si": False}], "categoria": "boda", "categorias": [{"clave": "boda", "texto": "Boda", "n": 4}, {"clave": "xv", "texto": "XV años", "n": 3}], "vertical1min": True}
AJ = {"interruptores": [{"clave": k, "texto": k, "si": s} for k, s in (("igualar", 1), ("ruido", 1), ("nitidez", 1), ("vert", 1), ("datos", 1), ("rescate", 1), ("flujo", 0), ("super", 0), ("proxies", 1), ("cache", 0), ("api", 0), ("celular", 0), ("quieto", 0), ("ingles", 0))],
      "rendimiento": [{"clave": "liberar", "texto": "Cerrar lo pesado", "si": True}], "version": "Versión 1.9.145", "licencia": "3 días", "cache": {"texto": "7.5 GB de caché"}, "estilo_ventana": "isla"}
CAR = os.path.join(PROG, "datos", "pruebas", "redisenos", "comun", "caras")
PASOS = lambda c: [{"clave": k, "nombre": n, "estado": "hecho" if i < c else "activo" if i == c else "pendiente", "pct": .5, "fase": k} for i, (k, n) in enumerate((("analizar", "Analizar"), ("armar", "Armar"), ("revisar", "Revisar"), ("render", "Renderizar"), ("master", "Plantilla DaVinci")))]
TRAB = {"analizar": dict(pasos=PASOS(0), progreso=.21, eta='Listo a las <b>15:50</b> · <span>falta 1 h 12 min</span>', eventos={"analiza": {"archivo": "a1"}, "insignias": [{"k": "a", "icono": "aplauso", "n": 10, "id": 1}, {"k": "p", "icono": "personas", "n": 148, "id": 2}]},
                         datosAnalisis={"caras": {"n": 14, "c": [[QUrl.fromLocalFile(os.path.join(CAR, "c%02d.jpg" % (i + 1))).toString(), 0] for i in range(14)]}, "personas": {"p": [[9, [4]], [9, [5]], [4, [3]], [4, [2]], [3, [9]], [3, [11]]]}}, datosArmado={}),
        "armar": dict(pasos=PASOS(1), progreso=.46, eta='Listo a las <b>15:50</b> · <span>falta 38 min</span>', eventos={"insignias": [{"k": "p", "icono": "personas", "n": 148, "id": 2}, {"k": "m", "icono": "estrella", "n": 352, "id": 3}]}, datosAnalisis={},
                      datosArmado={"fase": "linea", "actual": "30min", "puestos": 14, "fotos": {"30min": [F(B[(i * 5) % 12]) for i in range(30)]}, "lineas": {"30min": {"clips": [{"a": i * 3, "b": i * 3 + 1.5 + (i * 7 % 5)} for i in range(30)]}}}),
        "final": dict(pasos=PASOS(5), progreso=1, eta="", eventos={}, datosAnalisis={}, final="ok", finalTexto="Tus 4 videos están listos", versiones=[{"etq": "30min", "corto": "30 min", "estado": "listo"}, {"etq": "1min", "corto": "1 min", "estado": "listo"}, {"etq": "VERTICAL 1min", "corto": "Vertical", "estado": "listo"}, {"etq": "DRON", "corto": "Dron", "estado": "listo"}],
                      datosArmado={"final": [{"e": "30min", "vertical": False, "cuadros": [F("boda_11"), F("boda_17")]}, {"e": "1min", "vertical": False, "cuadros": [F("boda_07")]}, {"e": "VERTICAL 1min", "vertical": True, "cuadros": [F("boda_10")]}, {"e": "DRON", "vertical": False, "cuadros": [F("boda_08")]}]}),
        "error": dict(pasos=PASOS(3), progreso=.7, eta="", eventos={}, datosAnalisis={}, datosArmado={}, final="error", finalTexto="DaVinci se cerró mientras renderizaba. Lo armado está guardado: vuelve a pulsar Empezar y sigue donde iba.")}
VACIO = dict(SALA, nombre="", carpetas=[], fotos=[])
MODOS = {"vacio": (VACIO, None, {}), "cerca": (VACIO, None, {"arrastra": True, "tira": QPointF(.6, .4)}), "mirando": (dict(VACIO, mirando="Mirando"), None, {}), "sala": (SALA, None, {}),
         "sala2": (dict(SALA, nombre="María Fernanda y José Luis", carpetas=[{"nombre": "Boda Ana y José", "ruta": "x"}, {"nombre": "Celular", "ruta": "y"}, {"nombre": "Dron tarde", "ruta": "z"}], contando=True), None, {}),
         "fino": (dict(SALA, trabajo=True), "analizar", {"fino": True}), "analizar": (dict(SALA, trabajo=True), "analizar", {"fino": False}), "armar": (dict(SALA, trabajo=True), "armar", {"fino": False}), "final": (dict(SALA, trabajo=True), "final", {}), "error": (dict(SALA, trabajo=True), "error", {}),
         "horizontal": (dict(SALA, pagina=4), None, {}), "vertical": (dict(SALA, pagina=5), None, {}), "ajustes": (dict(SALA, pagina=3), None, {}), "trabaja_ajustes": (dict(SALA, pagina=3, trabajo=True), "armar", {})}
FALSO = b"""import QtQuick
QtObject { property var pasos: []; property var versiones: []; property string eta: ""; property real progreso: 0; property var fotos: []; property var eventos: ({}); property var datosAnalisis: ({}); property var datosArmado: ({}); property string final: ""; property string finalTexto: ""
  property var de: ({}); function fotoDe(n) { return de[n] || "" } signal abrirVideo(string etq); signal abrirCarpeta(); signal volverClic() }"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("que", choices=["hoja", "mueve"])
    ap.add_argument("cambio", nargs="?", default="sala>fino")
    ap.add_argument("--tam", default="1600x900")
    ap.add_argument("--solo", default="")
    ap.add_argument("--dura", type=int, default=1200)
    ap.add_argument("--cuadros", type=int, default=12)
    ap.add_argument("--salida", default=os.path.join(tempfile.gettempdir(), "ver_isla"))
    ap.add_argument("--quieto", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.salida, exist_ok=True)
    app = QApplication([])
    app.setFont(QFont("Segoe UI Variable Display"))
    e = QQmlEngine()
    avisos = []
    e.warnings.connect(lambda ws: avisos.extend(w.toString() for w in ws))
    e.rootContext().setContextProperty("quieto", a.quieto)
    e.rootContext().setContextProperty("pulido", {})
    c = QQmlComponent(e)
    c.setData(FALSO, QUrl())
    falso = c.create()
    v = QQuickView(e, None)
    v.setResizeMode(QQuickView.SizeRootObjectToView)
    w, h = (int(x) for x in a.tam.split("x"))
    v.setFlags(Qt.FramelessWindowHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus | Qt.Tool)
    v.setOpacity(0.004)
    v.setSource(QUrl.fromLocalFile(os.path.join(PROG, "interfaz", "qml", "Isla.qml")))
    if v.status() == QQuickView.Error:
        print("\n".join(x.toString() for x in v.errors()))
        return 1
    v.resize(w, h)
    v.show()
    r = v.rootObject()
    r.setProperty("familia", "Segoe UI Variable Display")

    def espera(s):
        t = time.perf_counter() + s
        while time.perf_counter() < t:
            app.processEvents()
            QCoreApplication.sendPostedEvents()
            time.sleep(.002)

    def pon(m):
        est, tr, mas = MODOS[m]
        if tr:
            for k, x in dict(dict(final="", finalTexto="", versiones=[], fotos=[F(k) for k in B[4:]], de={"a1": F("boda_09")}), **TRAB[tr]).items():
                falso.setProperty(k, x)
        r.setProperty("t", falso)
        for k, x in (("dh", HOR), ("dv", VER), ("da", AJ)):
            r.setProperty(k, x)
        r.setProperty("arrastra", bool(mas.get("arrastra")))
        r.setProperty("tira", mas.get("tira", QPointF(0, 0)))
        r.setProperty("e", est)
        if "fino" in mas:
            r.setProperty("_mano", True)
            r.setProperty("fino", mas["fino"])
    foto = lambda n: v.grabWindow().convertToFormat(v.grabWindow().format()).save(os.path.join(a.salida, n + ".jpg"), "JPG", 92)
    fs = []
    if a.que == "hoja":
        for m in (a.solo.split(",") if a.solo else MODOS):
            pon(m)
            espera(1.9)
            foto(m)
            fs.append(m)
    else:
        de, al = a.cambio.split(">")
        pon(de)
        espera(1.8)
        t0 = time.perf_counter()
        pon(al)
        for j in range(a.cuadros):
            while (time.perf_counter() - t0) * 1000 < a.dura * (j + .5) / a.cuadros:
                app.processEvents()
            n = "mueve_%04d" % ((time.perf_counter() - t0) * 1000)
            foto(n)
            fs.append(n)
    from PIL import Image, ImageDraw, ImageFont
    an = 640
    al_ = int(an * h / w)
    cols = 3
    hoja = Image.new("RGB", (cols * (an + 6) + 6, -(-len(fs) // cols) * (al_ + 6) + 6), (90, 90, 90))
    d, f = ImageDraw.Draw(hoja), ImageFont.truetype("seguisb.ttf", 17)
    for j, n in enumerate(fs):
        x, y = 6 + j % cols * (an + 6), 6 + j // cols * (al_ + 6)
        hoja.paste(Image.open(os.path.join(a.salida, n + ".jpg")).resize((an, al_), Image.LANCZOS), (x, y))
        d.text((x + 64, y + 6), n, font=f, fill=(210, 40, 40))
    hoja.save(os.path.join(a.salida, "hoja.jpg"), quality=90)
    print("\n".join(sorted(set(avisos)))[:3000] or "sin avisos de QML")
    print(os.path.join(a.salida, "hoja.jpg"), hoja.size)
    return 0


if __name__ == "__main__":
    sys.exit(main())

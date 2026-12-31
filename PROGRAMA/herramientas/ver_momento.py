# -*- coding: utf-8 -*-
"""ver_momento.py - (27-dic, mejora 3170) Las escenas de lo que se le hace a cada toma (ArmadoMomento.qml y, en «Isla», IslaEscenaUne/Limpia), SOLAS: con
las fotos libres del programa y su reloj de verdad, sin abrir el programa ni DaVinci ni repetir un evento grabado (ver_escena.py tarda minutos).

  python PROGRAMA/herramientas/ver_momento.py hoja.jpg              las cuatro, seis cuadros de cada una (~20 s)
  python PROGRAMA/herramientas/ver_momento.py hoja.jpg vertical     como salen con un video vertical
  python PROGRAMA/herramientas/ver_momento.py hoja.jpg isla [vertical]
  Más: --solo voz   (firme · nitida · voz · une)     --cada 0.1 (carpeta con un cuadro cada tanto, para mirar el movimiento)

La ventana queda fuera de la vista, sin foco. Con QSG_RENDER_LOOP=basic: con el bucle de siempre, una ventana que no se ve no mueve sus animaciones."""
import argparse
import glob
import json
import os
import sys
import time

os.environ.setdefault("QSG_RHI_BACKEND", "d3d11" if os.name == "nt" else "metal")
os.environ["QSG_RENDER_LOOP"] = "basic"
PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QML = os.path.join(PROG, "interfaz", "qml")
CLASICA = (("firme", "Dejando firmes las tomas", (.5, 1.2, 1.9, 2.5, 3.1, 4.1)), ("nitida", "Poniendo ruido, nitidez y color", (.4, 1.3, 1.8, 2.9, 3.7, 4.4)),
           ("voz", "Mezclando voces y música", (.5, 1.5, 2.1, 2.7, 3.3, 4.0)), ("une", "Ordenando sus pistas y capítulos", (.4, 1.2, 2.0, 2.7, 3.2, 4.4)),
           # (31-dic, mejora 3308)
           ("encuadra", "Encuadrando a quien habla y las aéreas", (.6, 1.2, 1.7, 2.1, 2.9, 4.0)), ("intro", "Haciendo la intro con las fotos", (.5, .9, 1.9, 2.6, 2.9, 3.6)),
           ("viaja", "Poniendo la intro, acercamientos y transiciones", (.5, 1.1, 2.0, 2.7, 3.0, 4.0)), ("titulo", "Poniendo los títulos y textos", (.6, 1.3, 1.8, 2.5, 3.4, 4.0, .2, 1.3, 1.8, 2.5, 3.4, 4.0)),
           ("golpe", "Poniendo efectos de sonido y luces", (.6, .95, 1.75, 2.68, 3.0, 3.9)))
ISLA = (("nitida", "IslaEscenaLimpia", "f", (.05, .3, .6, .85, .97, 1.0)), ("une", "IslaEscenaUne", "t", (.06, .2, .36, .5, .6, .9)),
        ("viaja", "IslaEscenaViaja", "t", (.5, 1.1, 2.0, 2.7, 3.0, 4.0)), ("golpe", "IslaEscenaGolpe", "t", (.6, .95, 1.75, 2.68, 3.0, 3.9)),
        ("titulo", "IslaEscenaTitulo", "t", (.12, .3, .55, .7, .8, .97, .12, .3, .55, .7, .8, .97)))


def _rotulos(QUrl, textos, largo=0):
    """Los letreros de muestra, dibujados por el programa (datos_armado._dibuja_rotulo) en una carpeta de paso."""
    import tempfile
    sys.path[:0] = [os.path.join(PROG, "nucleo"), os.path.join(PROG, "interfaz")]
    os.environ.setdefault("TRAILER_DATOS", tempfile.mkdtemp(prefix="ver_momento_"))
    import datos_armado
    class Finge:
        def _url(self, r): return QUrl.fromLocalFile(r).toString()
    return [datos_armado.Datos._dibuja_rotulo(Finge(), t, largo) for t in textos]


def main():
    a = argparse.ArgumentParser(); a.add_argument("salida"); a.add_argument("modo", nargs="*"); a.add_argument("--solo", default=""); a.add_argument("--cada", type=float, default=0)
    a = a.parse_args()
    from PySide6.QtCore import QElapsedTimer, QObject, Qt, QUrl
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
    from PySide6.QtQuick import QQuickView
    app = QGuiApplication([])
    de_pie, isla = "vertical" in a.modo, "isla" in a.modo
    fotos = [QUrl.fromLocalFile(f).toString() for f in sorted(glob.glob(os.path.join(PROG, "recursos", "inicio_fotos", "*.jpg")))]
    clips = [{"p": 1, "a": i * 2.0, "b": i * 2.0 + 2, "n": "x%d" % i, "c": i // 4, "v": int(i % 5 == 2), "f": 0, "i": 0} for i in range(len(fotos))]
    linea = {"clips": clips, "vertical": de_pie, "dur": 60, "k4": not de_pie}
    letras = [dict(r, s=9.0 + 9 * k) for k, r in enumerate(_rotulos(QUrl, ("Un sueño que empieza", "Que la fiesta nunca termine", "Gracias"), 13 if de_pie else 26))]
    cab = "import QtQuick\n"
    if isla:
        an, al = 804, 484
        cuerpo = '''Rectangle { width: 804; height: 484; color: "black"
          QtObject { id: pg; property real k: 1; property bool quieta: false; property bool vivo: true; property bool amplia: true; property int vuelta: 1
            property var tomas: %s; property var lineaDato: %s; property var i: ({ "familia": "Segoe UI" })
            property string evento: "Ana y Luis"; property int vaCarta: 0; property int otraCarta: 0; property var cartas: %s }
          %s { objectName: "mm"; p: pg } }'''
    else:
        an, al = 1150, 636
        d = {"fase": "linea", "actual": "v", "haciendo": {}, "lineas": {"v": linea}, "fotos": {"v": fotos}, "rotulo": _rotulos(QUrl, ["ANA Y LUIS"])[0], "letreros": {"v": letras}}
        cuerpo = '''Rectangle { id: r; width: 1150; height: 636; color: "#071013"; property string hace: ""; property var d: (%s)
          onHaceChanged: { var y = Object.assign({}, d); y.haciendo = hace !== "" ? { "x": hace } : {}; d = y }
          QtObject { id: pg; property bool vivo: true; property var datosArmado: r.d; property var datosAnalisis: ({ "novios": {} }) }
          ArmadoMomento { objectName: "mm"; pagina: pg; toca: true; libre: true; width: 1150; height: 636 } }''' % json.dumps(d)

    def abre(texto):
        tmp = os.path.join(QML, "_ver_momento_%d.qml" % os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(cab + texto)
        try:
            v = QQuickView()
            v.setFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput); v.setPosition(-6000, 100)
            v.engine().warnings.connect(lambda ws: [print("QML:", w.toString()[-220:]) for w in ws])
            v.setSource(QUrl.fromLocalFile(tmp))
        finally:
            os.remove(tmp)
        if v.status() == QQuickView.Error:
            sys.exit("\n".join(e.toString() for e in v.errors()))
        v.show()
        return v, v.rootObject(), v.rootObject().findChild(QObject, "mm")

    def gira(ms):
        e = QElapsedTimer(); e.start()
        while e.elapsed() < ms:
            app.processEvents(); time.sleep(0.002)

    def foto(v):
        im = v.grabWindow(); im.setDevicePixelRatio(1)
        return im
    filas = []
    cartas = [{"x": "Ana y Luis", "u": fotos[9]}] + [{"x": r["x"], "u": fotos[int(r["s"] // 2) % len(fotos)]} for r in letras]
    if isla:
        for clave, pieza, cual, ts in ISLA:
            if a.solo and a.solo != clave:
                continue
            v, r, m = abre(cuerpo % (json.dumps(fotos), json.dumps(linea), json.dumps(cartas), pieza)); gira(700); fila, e = [], QElapsedTimer(); e.start()
            for k in range(int(11 / a.cada) if a.cada else 0):       # (once segundos, a su paso)
                while e.elapsed() < k * a.cada * 1000:
                    gira(2)
                fila.append((m.property(cual), foto(v)))
            for t in () if a.cada else ts:
                while (m.property(cual) < t or t == ts[0] and m.property(cual) > t + 0.1) and e.elapsed() < 14000:
                    gira(6)
                fila.append((m.property(cual), foto(v)))
            filas.append(fila); v.close()
    else:
        v, r, m = abre(cuerpo); gira(500)
        for clave, que, ts in CLASICA:
            if a.solo and a.solo != clave:
                continue
            r.setProperty("hace", que); fila, e, antes = [], QElapsedTimer(), 0; e.start()
            for t in ([k * a.cada for k in range(1, int(4.28 / a.cada))] * (3 if clave == "titulo" else 1) if a.cada else ts):
                while t < antes and m.property("t") > t and e.elapsed() < 14000:      # (la pasada siguiente)
                    gira(6)
                antes = t
                while m.property("t") < t and e.elapsed() < 14000:
                    gira(6)
                fila.append((m.property("t"), foto(v)))
            r.setProperty("hace", ""); filas.append(fila)
            while m.property("dentro") and e.elapsed() < 12000:
                gira(20)
    if a.cada:
        os.makedirs(a.salida, exist_ok=True)
        for j, fila in enumerate(filas):
            for i, (t, im) in enumerate(fila):
                im.save(os.path.join(a.salida, "%d_%03d.jpg" % (j, i)), "JPG", 92)
        return print("%d cuadros en %s" % (sum(map(len, filas)), a.salida))
    w, h = 480, round(480 * al / an); o = QImage(w * max(map(len, filas)), h * len(filas), QImage.Format_RGB32); o.fill(QColor("#000")); p = QPainter(o); p.setRenderHint(QPainter.SmoothPixmapTransform)
    for j, fila in enumerate(filas):
        for i, (t, im) in enumerate(fila):
            p.drawImage(w * i, h * j, im.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)); p.setPen(QColor("#ffdd00")); p.drawText(w * i + 6, h * j + 14, "%.2f" % t)
    p.end(); o.save(a.salida, "JPG", 88)
    print("hoja %s · %d x %d" % (a.salida, o.width(), o.height()))


if __name__ == "__main__":
    main()

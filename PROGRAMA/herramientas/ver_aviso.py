# -*- coding: utf-8 -*-
"""ver_aviso.py - (31-dic) Las escenas de los avisos (interfaz/qml/EscenaAviso.qml), SOLAS y cuadro a cuadro, con el reloj puesto a mano: sin abrir el
programa, sin DaVinci y sin robar el foco.

  python PROGRAMA/herramientas/ver_aviso.py hoja.jpg [isla] [--solo clave,baja]
  python PROGRAMA/herramientas/ver_aviso.py avisos.mp4 [isla] [--solo …]      en movimiento, a 30 cuadros por segundo y a su paso
Cada fila, una escena: cinco cuadros de cómo llega y cuatro de lo que hace al contestar. Dice en rojo lo que el QML avise. Una escena nueva se apunta en TODAS."""
import argparse
import os
import sys
import time

os.environ.setdefault("QSG_RHI_BACKEND", "d3d11" if os.name == "nt" else "metal")
os.environ["QSG_RENDER_LOOP"] = "basic"
QML = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "interfaz", "qml")
# nombre: (es, lo suyo, qué botón se contesta; None = no hace nada al contestar)
TODAS = {"clave": ("clave", {"hace": "activa"}, None), "suelta": ("clave", {"hace": "suelta"}, 0), "libre": ("clave", {"hace": "libre"}, None),
         "baja": ("baja", {}, 0), "cola": ("cola", {"n": 4, "empieza": 1}, 1), "vacia": ("cola", {"n": 3, "hace": "vacia"}, 0),
         "carpeta": ("carpeta", {"falta": "video"}, None), "saca": ("carpeta", {"hace": "saca"}, 0),
         "cancela": ("cancela", {"parte": 0.6}, 0), "rearma": ("rearma", {}, 1), "limpio": ("rearma", {"limpio": True}, 1), "borra": ("borra", {}, 0),
         "libera": ("libera", {"de": "C:", "a": "E:", "lleno": 0.9, "parte": 0.3}, 0), "version": ("version", {}, 0), "antivirus": ("antivirus", {"deja": True}, 0)}


def main():
    a = argparse.ArgumentParser(); a.add_argument("salida"); a.add_argument("modo", nargs="*"); a.add_argument("--solo", default=""); a = a.parse_args()
    from PySide6.QtCore import QObject, Qt, QUrl
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
    from PySide6.QtQuick import QQuickView
    app, isla, mal, filas = QGuiApplication([]), "isla" in a.modo, [], []
    tmp = os.path.join(QML, "_ver_aviso_%d.qml" % os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write('import QtQuick\nRectangle { id: r; width: 470; height: 200; color: "%s"; property string cual: ""; property var d: ({})\n'
                'EscenaAviso { objectName: "es"; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }\n'
                'cual: r.cual; d: r.d; e: 0.72; isla: %s; vivo: false } }' % ("black" if isla else "#151516", "true" if isla else "false"))
    v = QQuickView()
    v.setFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput); v.setPosition(-6000, 100)
    v.engine().warnings.connect(lambda ws: [mal.append(w.toString()[-200:]) for w in ws])
    try:
        v.setSource(QUrl.fromLocalFile(tmp))
    finally:
        os.remove(tmp)
    if v.status() == QQuickView.Error:
        sys.exit("\n".join(e.toString() for e in v.errors()))
    v.show()
    r = v.rootObject(); es = r.findChild(QObject, "es")

    def gira(ms):
        fin = time.time() + ms / 1000.0
        while time.time() < fin:
            app.processEvents(); time.sleep(0.002)

    def foto():
        gira(70)
        im = v.grabWindow(); im.setDevicePixelRatio(1)
        return im
    video = None
    if a.salida.lower().endswith(".mp4"):
        import subprocess
        video = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "940x400", "-r", "30", "-i", "-", "-c:v", "libx264", "-crf", "17",
                                  "-pix_fmt", "yuv420p", a.salida], stdin=subprocess.PIPE)
        r.setProperty("scale", 1.0); v.resize(940, 400); r.setProperty("width", 940); r.setProperty("height", 400); es.setProperty("e", 1.44)

    def graba(n=1):
        gira(12)
        im = v.grabWindow().convertToFormat(QImage.Format_ARGB32); im.setDevicePixelRatio(1)
        im = im if (im.width(), im.height()) == (940, 400) else im.scaled(940, 400, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        for _ in range(n):
            video.stdin.write(bytes(im.constBits()))
    for nombre in [x for x in (a.solo.split(",") if a.solo else TODAS) if x in TODAS]:
        cual, d, boton = TODAS[nombre]
        r.setProperty("d", d); r.setProperty("cual", cual); es.setProperty("eligio", -1); es.setProperty("r", 0.0); es.setProperty("t", 9000.0); gira(500)
        dura, fila = es.property("dura"), []
        if video:
            for k in range(int(dura * 0.03) + 1):
                es.setProperty("t", min(dura, k / 0.03)); graba()
            graba(12)
            if boton is not None:
                es.setProperty("eligio", boton)
                for k in range(28):
                    es.setProperty("r", min(1.0, k / 27.0)); graba()
            graba(14)
            continue
        for x in (0.12, 0.34, 0.56, 0.78, 1.0):
            es.setProperty("t", dura * x); fila.append((x, foto()))
        if boton is not None:
            es.setProperty("eligio", boton)
            for x in (0.2, 0.45, 0.7, 1.0):
                es.setProperty("r", x); fila.append((x, foto()))
        filas.append((nombre, fila))
    if video:
        video.stdin.close()
        video.wait()
        print("video %s · %d avisos del QML" % (a.salida, len(set(mal))))
        return 1 if mal else 0
    w, h = 320, 136
    o = QImage(w * 9, h * len(filas), QImage.Format_RGB32); o.fill(QColor("#333")); p = QPainter(o); p.setRenderHint(QPainter.SmoothPixmapTransform)
    for j, (nombre, fila) in enumerate(filas):
        for i, (x, im) in enumerate(fila):
            p.drawImage(w * i + 1, h * j + 1, im.scaled(w - 2, h - 2, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)); p.setPen(QColor("#ffdd00")); p.drawText(w * i + 6, h * j + 14, "%s %.2f" % (nombre if i < 5 else "→", x))
    p.end(); o.save(a.salida, "JPG", 90)
    for m in sorted(set(mal)):
        print("QML:", m)
    print("hoja %s · %d escenas · %d avisos del QML" % (a.salida, len(filas), len(set(mal))))
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())

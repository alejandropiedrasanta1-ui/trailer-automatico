# -*- coding: utf-8 -*-
"""probar_sombreadores.py - (31-dic, mejora 3308) ¿Se dibujan en ESTE equipo todos los sombreadores de la ventana (interfaz/qml/*.frag.qsb)? En una Mac van por
Metal y nadie los había visto ahí: uno que no compila deja su escena en blanco, sin avisar.

  python PROGRAMA/herramientas/probar_sombreadores.py [carpeta]      cada uno, con dos fotos y sus números a medio camino; deja una hoja en la carpeta
Sale con 1 si alguno da error o no pinta nada. No abre el programa ni DaVinci y no roba el foco. ~15 s."""
import glob
import os
import re
import sys
import tempfile
import time

os.environ.setdefault("QSG_RHI_BACKEND", "d3d11" if os.name == "nt" else "metal" if sys.platform == "darwin" else "opengl")
os.environ["QSG_RENDER_LOOP"] = "basic"          # (con el de siempre, una ventana que no se ve no dibuja)
PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QML = os.path.join(PROG, "interfaz", "qml")
AN, AL = 480, 270
# lo que cada número suele ser; los demás, 0.5. (Con todo a cero, casi ninguno pinta: su escena aún no ha empezado)
VALE = {"width": None, "height": None, "qt_Matrix": None, "qt_Opacity": None, "t": 2.6, "razonA": 1.5, "razonB": 1.5, "hayA": 1, "hayB": 1, "trazo": 3, "radio": 18, "cuantas": 8,
        "hueco": 8, "anchoL": 300, "altoL": 230, "echadas": 0, "zoomA": 1, "zoomB": 1, "luz": 1, "borde": 2, "grano": 2, "grosor": 3, "semilla": 3, "lupa": 40, "entera": 0,
        "gris": 0, "desenfoca": 0, "altoH": 135, "hilo": 300, "n": 10, "dpr": 1}
CAJA = {"caja": "60,30,360,200", "fin": "40,20,400,225", "letra": "90,90,300,70", "cara": "0.5,0.45", "parte": "0.56,0.56", "ra": "0,0,1,1", "rb": "0,0,1,1", "banda": "40,170,400,70", "mira": "0.4,0.36,0.58,0.42"}

# y los que con eso no enseñan nada: los suyos
SUYO = {"arco": {"radio": "100", "grosor": "12", "inicio": "-90", "barrido": "270"}, "armado_cuadro": {"tinte": '"#00000000"', "fondo": '"#12181A"'},
        "estallido": {"t": "0.45", "n": "14", "aro": "1", "fino": "0.0033", "grueso": "1", "arriba": "9e3", "abajo": "9e3", "lados": "9e3"},
        "filo": {"t": "0.5", "lado": "Qt.point(%d,%d)" % (AN, AL), "aire": "16", "linea": "4", "cola": "0.55"}}


def lee(frag):
    """(números {nombre: tipo}, imágenes [nombre]) que pide un sombreador, de su texto."""
    t = re.sub(r"//[^\n]*", "", open(frag, encoding="utf-8").read())
    b = re.search(r"uniform\s+\w+\s*\{(.*?)\}", t, re.S)
    nums = dict((n, k) for k, n in re.findall(r"\b(float|int|vec2|vec3|vec4|mat4)\s+(\w+)\s*;", b.group(1))) if b else {}
    return nums, re.findall(r"uniform\s+sampler2D\s+(\w+)\s*;", t)


def pieza(frag, fotos):
    nums, ims = lee(frag)
    fuera, dentro = [], []
    for j, n in enumerate(ims):
        fuera.append('Image { id: im%d; visible: false; asynchronous: false; mipmap: true; source: "%s" }' % (j, fotos[j % len(fotos)]))
        dentro.append("property var %s: im%d" % (n, j))
    for n, k in nums.items():
        if n in ("width", "height", "qt_Matrix", "qt_Opacity"):
            continue
        v, mio = CAJA.get(n), SUYO.get(os.path.basename(frag)[:-5], {}).get(n)
        if mio is not None:
            dentro.append("property %s %s: %s" % ({"float": "real", "int": "real", "vec2": "point"}.get(k, "color"), n, mio))
        elif k in ("float", "int"):
            dentro.append("property real %s: %s" % (n, VALE.get(n, 0.5)))
        elif k == "vec2":
            dentro.append("property point %s: Qt.point(%s)" % (n, v if v and v.count(",") == 1 else "0.5,0.5"))
        elif k == "vec4" and v and v.count(",") == 3:
            dentro.append("property vector4d %s: Qt.vector4d(%s)" % (n, v))
        else:
            dentro.append('property color %s: "%s"' % (n, "#F4F5F5" if n in ("blanco", "uno") else "#E2B04F"))
    return ('import QtQuick\nRectangle { width: %d; height: %d; color: "#20303A"\n  %s\n  ShaderEffect { anchors.fill: parent; blending: true; %s; fragmentShader: "%s" } }'
            % (AN, AL, "\n  ".join(fuera), "; ".join(dentro), os.path.basename(frag) + ".qsb"))


def main(carpeta):
    from PySide6.QtCore import QElapsedTimer, Qt, QUrl, qInstallMessageHandler
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
    from PySide6.QtQuick import QQuickView
    app, dichos = QGuiApplication([]), []
    qInstallMessageHandler(lambda _t, _c, m: dichos.append(m))
    fotos = [QUrl.fromLocalFile(f).toString() for f in sorted(glob.glob(os.path.join(PROG, "recursos", "inicio_fotos", "*.jpg")))[:4]]
    todos = sorted(glob.glob(os.path.join(QML, "*.frag")))
    os.makedirs(carpeta, exist_ok=True)
    mal, hojas = [], []
    for f in todos:
        nombre = os.path.basename(f)[:-5]
        if not os.path.isfile(f + ".qsb") or os.path.getmtime(f + ".qsb") + 2 < os.path.getmtime(f) and os.environ.get("CI") != "true":
            mal.append((nombre, "su .qsb falta o es más viejo que el .frag: herramientas/sombreador.py"))
            if not os.path.isfile(f + ".qsb"):
                continue
        if re.search(r"^layout\(location = [1-9]\) in", open(f, encoding="utf-8").read(), re.M):
            hojas.append((nombre, None))             # (con su propio .vert: lo mira la hoja de su escena, no esto)
            continue
        tmp = os.path.join(QML, "_probar_sombreador_%d.qml" % os.getpid())
        with open(tmp, "w", encoding="utf-8") as h:
            h.write(pieza(f, fotos))
        del dichos[:]
        try:
            v = QQuickView()
            v.setFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
            v.setPosition(-6000, 100)
            v.setSource(QUrl.fromLocalFile(tmp))
        finally:
            os.remove(tmp)
        if v.status() == QQuickView.Error:
            mal.append((nombre, "; ".join(e.toString()[-160:] for e in v.errors())))
            continue
        v.show()
        e = QElapsedTimer(); e.start()
        while e.elapsed() < 260:
            app.processEvents(); time.sleep(0.004)
        im = v.grabWindow().convertToFormat(QImage.Format_RGB32)
        im.setDevicePixelRatio(1)
        malas = [m for m in dichos if re.search(r"shader|pipeline|Metal|MSL|HLSL|compile|failed", m, re.I)]
        if malas:
            mal.append((nombre, malas[0][:300]))
        w, h = max(1, im.width()), max(1, im.height())
        colores = {im.pixel(int(w * (i + 0.5) / 120), int(h * (j + 0.5) / 68)) for i in range(120) for j in range(68)} if im.width() else set()
        if len(colores) < 2:
            mal.append((nombre, "no pinta nada"))
        hojas.append((nombre, im)); v.close(); v.deleteLater()
    c = 6
    o = QImage(c * 320, -(-len(hojas) // c) * 194, QImage.Format_RGB32); o.fill(QColor("#111"))
    p = QPainter(o); p.setRenderHint(QPainter.SmoothPixmapTransform)
    for k, (n, im) in enumerate(hojas):
        x, y = k % c * 320, k // c * 194
        if im is not None:
            p.drawImage(x, y + 14, im.scaled(320, 180, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
        p.setPen(QColor("#ffdd00")); p.drawText(x + 4, y + 11, n + ("" if im is not None else " (con su .vert)"))
    p.end(); o.save(os.path.join(carpeta, "sombreadores.png"))
    for n, que in mal:
        print("  MAL  %s: %s" % (n, que))
    print("%d sombreadores por %s · %s" % (len(todos), os.environ["QSG_RHI_BACKEND"], "TODO BIEN" if not mal else "%d MAL" % len(mal)))
    sys.stdout.flush()
    os._exit(1 if mal else 0)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="sombreadores_"))

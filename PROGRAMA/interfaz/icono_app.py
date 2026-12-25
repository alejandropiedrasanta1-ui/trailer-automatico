# -*- coding: utf-8 -*-
"""
icono_app.py - El icono del programa (el diseno que eligio la persona). Desde el 16-nov: «Oro y terciopelo» (hecho con
Higgsfield): cuadro de terciopelo morado, un play de oro cepillado con la pareja bailando recortada y un destello (la
imagen en recursos/icono_fuente.png; a 16-24 px, _chico). Antes: cuadro morado-azul con borde neon, play con
perforaciones de pelicula, la pareja bailando con el publico, cinta de pelicula, tijeras y destellos (_vectorial, que
queda sin usar).

  dibujar(t) -> QImage t x t con fondo transparente. Lo usan la ventana (barra de tareas) y compilar/icono/icono.py
  (.ico de Windows, .icns de la Mac). Se dibuja con vectores: nitido en todos los tamanos; en los chicos (16-48 px)
  se simplifica para que se lea el play.
  Si existe recursos/icono_fuente.png (una imagen del icono hecha aparte), se usa esa: se recorta el cuadro y se le
  quitan el fondo y la sombra.
"""
import os

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient,
                           QLinearGradient, QPainterPathStroker)


def _fuente():
    try:
        import rutas
        p = os.path.join(rutas.RECURSOS, "icono_fuente.png")
        return p if os.path.exists(p) else None
    except Exception:
        return None


CHICO, MEDIANO = 40, 96        # hasta CHICO px: version simplificada; hasta MEDIANO: la imagen, afilada
# (1.6.0) antes CHICO era 24: a 32 px (barra de tareas al 125-150 %) la pareja era una mancha; ahora hasta 40 px va
# el dibujo propio (play de oro nitido, terciopelo mas claro con canto de luz y el destello) y desde 41 la imagen


def dibujar(t):
    """El icono a t x t. La imagen es muy detallada: a 16-40 px (barra de tareas, pestanas, lista de programas) se
    volveria una mancha. En esos tamanos va la version simplificada (_chico: el cuadro de terciopelo y el play de oro,
    que si se lee); de 41 a 96 px, la imagen con mascara de enfoque; mas grande, tal cual. (El .ico lo arma
    compilar/icono/icono.py: desde 41 px reduce la imagen con Lanczos, mejor que aqui.)"""
    f = _fuente()
    if f and t > CHICO:
        img = _desde_imagen(f, t)
        if img is not None:
            return _afilar(img, 1.1) if t <= MEDIANO else img
    return _chico(t)


# (16-nov) El icono «Oro y terciopelo» (Higgsfield, la persona lo eligio entre 8 propuestas: «solo el icono sin
# texto»): cuadro de terciopelo morado, play de oro cepillado con la pareja bailando recortada y un destello.


def _chico(t):
    """El icono simplificado para 16-40 px (y si faltara la imagen): el cuadro de terciopelo y el play de oro con las
    puntas redondeadas; la pareja recortada no se ve a ese tamano. (1.6.0) Pulido: terciopelo mas claro con un canto
    de luz arriba y un borde oscuro (se lee en la barra oscura y en la clara), el oro con brillo y canto, y desde
    20 px el destello de arriba a la derecha, como el grande. Se dibuja a 4x y se reduce: bordes limpios."""
    k = 4
    T = t * k
    img = QImage(T, T, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    m = T * 0.03
    rect = QRectF(m, m, T - 2 * m, T - 2 * m)
    radio = rect.width() * 0.225
    cuadro = QPainterPath()
    cuadro.addRoundedRect(rect, radio, radio)
    fondo = QLinearGradient(rect.topLeft(), rect.bottomRight())
    fondo.setColorAt(0.0, QColor("#5A1A4E"))                         # el vino del icono grande, un poco mas claro
    fondo.setColorAt(0.55, QColor("#3A0C33"))
    fondo.setColorAt(1.0, QColor("#22061D"))
    p.setPen(QPen(QColor(18, 3, 15, 210), max(1.0, T * 0.035)))      # borde oscuro: se ve en barras claras
    p.setBrush(fondo)
    p.drawPath(cuadro)
    p.save()
    p.setClipPath(cuadro)
    luz = QRadialGradient(QPointF(rect.center().x() - rect.width() * 0.08, rect.top() + rect.height() * 0.30),
                          rect.width() * 0.75)
    luz.setColorAt(0.0, QColor(255, 140, 200, 46))                    # el brillo del terciopelo detras del play
    luz.setColorAt(1.0, QColor(255, 140, 200, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(luz)
    p.drawRect(rect)
    canto = QLinearGradient(rect.topLeft(), QPointF(rect.left(), rect.top() + rect.height() * 0.5))
    canto.setColorAt(0.0, QColor(255, 200, 235, 120))                 # canto de luz arriba: se ve en barras oscuras
    canto.setColorAt(0.12, QColor(255, 200, 235, 0))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(canto, T * 0.05))
    p.drawRoundedRect(rect.adjusted(T * 0.025, T * 0.025, -T * 0.025, -T * 0.025), radio * 0.9, radio * 0.9)
    p.restore()

    def P(x, y):
        return QPointF(m + x * rect.width(), m + y * rect.height())
    tri = QPainterPath()
    tri.addPolygon(QPolygonF([P(x, y) for x, y in ((0.255, 0.200), (0.265, 0.825), (0.815, 0.512))]))
    tri.closeSubpath()
    trazo = QPainterPathStroker()
    trazo.setWidth(T * 0.085)
    trazo.setJoinStyle(Qt.RoundJoin)
    tri = tri.united(trazo.createStroke(tri))                     # las puntas redondeadas, como el de oro
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(20, 4, 16, 140))                            # sombra del play
    p.drawPath(tri.translated(T * 0.012, T * 0.03))
    oro = QLinearGradient(P(0.25, 0.18), P(0.78, 0.86))
    oro.setColorAt(0.0, QColor("#FFF1C4"))
    oro.setColorAt(0.35, QColor("#FFC85A"))
    oro.setColorAt(0.75, QColor("#E09A2C"))
    oro.setColorAt(1.0, QColor("#A8681A"))
    p.setPen(QPen(QColor(120, 70, 10, 200), max(1.0, T * 0.018), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(oro)
    p.drawPath(tri)
    if t >= 24:                                                   # el filo de luz del oro (arriba)
        filo = QPainterPath(P(0.29, 0.25))
        filo.lineTo(P(0.74, 0.50))
        p.setPen(QPen(QColor(255, 250, 225, 150), T * 0.02, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(filo)
    if t >= 20:                                                   # el destello, como en el grande
        _estrella(p, P(0.78, 0.21), T * (0.085 if t >= 32 else 0.10), "#FFE9B0")
    p.end()
    return img.scaled(t, t, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_ARGB32)


def _afilar(img, cuanto):
    """Mascara de enfoque 3 x 3 (solo para iconos chicos: recorre pixel a pixel)."""
    w, h = img.width(), img.height()
    src = [[img.pixelColor(x, y) for x in range(w)] for y in range(h)]
    out = QImage(img)
    for y in range(h):
        for x in range(w):
            c = src[y][x]
            if c.alpha() == 0:
                continue
            r = g = b = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    v = src[min(h - 1, max(0, y + dy))][min(w - 1, max(0, x + dx))]
                    r += v.red()
                    g += v.green()
                    b += v.blue()
            out.setPixelColor(x, y, QColor(*[int(max(0, min(255, a + cuanto * (a - m / 9.0))))
                                             for a, m in ((c.red(), r), (c.green(), g), (c.blue(), b))], c.alpha()))
    return out


# ------------------------------------------------------------------ con la imagen de la persona
def _desde_imagen(ruta, t):
    src = QImage(ruta)
    if src.isNull():
        return None
    if src.hasAlphaChannel():                             # ya limpia (compilar/icono/icono.py limpiar): solo escalar
        return src.scaled(t, t, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_ARGB32)
    src = src.convertToFormat(QImage.Format_ARGB32)
    w, h = src.width(), src.height()
    fondo = QColor(src.pixel(2, 2))

    def es_fondo(x, y):
        c = QColor(src.pixel(x, y))
        return abs(c.red() - fondo.red()) + abs(c.green() - fondo.green()) + abs(c.blue() - fondo.blue()) < 60

    # caja del icono: filas y columnas con bastante "no fondo" (la sombra suave no cuenta)
    paso = max(1, min(w, h) // 300)
    cols = [x for x in range(0, w, paso) if sum(1 for y in range(0, h, paso * 3) if not es_fondo(x, y)) > h / (paso * 3) * 0.25]
    filas = [y for y in range(0, h, paso) if sum(1 for x in range(0, w, paso * 3) if not es_fondo(x, y)) > w / (paso * 3) * 0.25]
    if not cols or not filas:
        return None
    x0, x1, y0, y1 = min(cols), max(cols), min(filas), max(filas)
    lado = max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    caja = QRectF(cx - lado / 2.0, cy - lado / 2.0, lado, lado)
    img = QImage(t, t, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    m = t * 0.02
    rect = QRectF(m, m, t - 2 * m, t - 2 * m)
    camino = QPainterPath()
    camino.addRoundedRect(rect, rect.width() * 0.225, rect.width() * 0.225)
    p.setClipPath(camino)
    p.drawImage(rect, src, caja)
    p.end()
    return img


# ------------------------------------------------------------------ dibujado con vectores
def _estrella(p, c, r, color, alfa=255):
    """Destello de 4 puntas."""
    col = QColor(color)
    col.setAlpha(alfa)
    k = r * 0.22
    pol = QPolygonF([QPointF(c.x(), c.y() - r), QPointF(c.x() + k, c.y() - k), QPointF(c.x() + r, c.y()),
                     QPointF(c.x() + k, c.y() + k), QPointF(c.x(), c.y() + r), QPointF(c.x() - k, c.y() + k),
                     QPointF(c.x() - r, c.y()), QPointF(c.x() - k, c.y() - k)])
    g = QRadialGradient(c, r * 1.6)
    halo = QColor(col)
    halo.setAlpha(int(alfa * 0.35))
    g.setColorAt(0, halo)
    g.setColorAt(1, QColor(0, 0, 0, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(c, r * 1.6, r * 1.6)
    p.setBrush(col)
    p.drawPolygon(pol)

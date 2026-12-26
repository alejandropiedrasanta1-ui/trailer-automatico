# -*- coding: utf-8 -*-
"""
piezas.py - (1.6.0) Piezas del diseño nuevo de la ventana, IGUAL a las maquetas de Higgsfield (la persona, 17-nov:
«hazlo 100% igual»; docs/capturas/propuesta_1..5). Las medidas son las de la maqueta (2048 x 1360) por ESCALA (el ancho
de la ventana / 2048): px(36) es «36 px de la maqueta».

  icono(tipo, color, lado) / qicono(...)   iconos de trazo dibujados (Segoe UI no trae ✓ ☰ ✎ ▶)
  Astrolabio      el boton GO: el astrolabio de la maqueta VIVO (videos de Higgsfield en recursos/animaciones: reposo,
                  despertar, trabajo, hecho, dormir) con el avance real dibujado encima; sin videos, la imagen quieta
                  (recursos/astrolabio_*.png). Su API: poner_estado, poner_progreso...
  Titulo, Adorno, Chip, Segmentado, Pasos, Versiones, Pila, VistaTitulo, BarraUso, Interruptor, BotonIcono, tarjeta()

Solo PySide6: nada pesado al abrir (regla de arranque).
"""
import math
import os
import sys
import random
import re
import time
import unicodedata

from PySide6.QtCore import Qt, QPoint, QRectF, QPointF, QSize, Signal, QTimer, QVariantAnimation, QEasingCurve
from PySide6.QtGui import (QColor, QCursor, QPainter, QPen, QFont, QFontDatabase, QFontMetricsF, QIcon, QImage,
                           QLinearGradient, QPainterPath, QPixmap, QRadialGradient, QRegion)
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

import animacion

# (1.9.33, 1-dic, la persona: «no me gusta que al pasar el mouse en cualquier cosa salga información») NINGUN globo de
# ayuda al pasar el raton: todo setToolTip del programa queda vacio (uno solo aqui, sin filtros de eventos globales).
# TRAILER_GLOBOS=1 los trae de vuelta.
if os.environ.get("TRAILER_GLOBOS") != "1":
    _poner_globo = QWidget.setToolTip
    QWidget.setToolTip = lambda self, _texto: _poner_globo(self, "")
    from PySide6.QtWidgets import QToolTip as _QToolTip      # y los que se muestran a mano (linea_dia, plan_video)
    _QToolTip.showText = staticmethod(lambda *_a, **_k: None)

ORO = "#E2B04F"
ORO_CLARO = "#F6E3B4"
ESMERALDA = "#F2F4F5"          # (1.9.32: el acento verde pasa a blanco, como el instalador)
VERDE_TXT = "#2BD388"
TEXTO = "#EEF4F5"
TENUE = "#97ABB0"            # (18-dic) 4,20 -> 4,62:1 sobre el vidrio (contraste.py)
AZULADO = "#8FA9C0"
AMBAR = "#F2B84B"
ROJO = "#F58E80"             # (18-dic) 4,06 -> 4,78:1
OSCURO = "#04150D"

ESCALA = 0.605                       # la ventana la cambia al cambiar de tamaño (ancho / 2048 de la maqueta)
# (1.6.1, la persona: «no se ve fluido») las animaciones pintaban a 25-30 cuadros por segundo: ahora a 60. Todas
# calculan su movimiento con el reloj (time), no por pasos, asi que solo cambia la suavidad, no la velocidad.
CUADRO_MS = 16

# (1.9.12, la persona: «si no hay ningún proceso no debería estar trabado»; MEDIDO con medir_fluidez.py reposo) EN USO =
# la ventana tiene el foco y el raton se movio hace poco. Sin uso (la persona esta en DaVinci o dejo el programa
# quieto) los adornos que se repiten descansan: las paginas QML dejan de renderizar 60 veces por segundo, el cielo y
# el astrolabio van a media marcha. Al mover el raton vuelven (en menos de medio segundo). Se pregunta, no se
# escucha: nada de filtros de eventos. TRAILER_REPOSO_S cambia la espera (pruebas).
REPOSO_S = float(os.environ.get("TRAILER_REPOSO_S") or 20.0)
_SIEMPRE_EN_USO = os.environ.get("TRAILER_EN_USO") == "1"
_USO = {"pos": None, "t": time.monotonic(), "visto": 0.0, "vale": True}


def tocar_uso():
    """Algo paso (cambio de pagina, un clic): cuenta como uso aunque el raton no se mueva."""
    _USO["t"] = time.monotonic()
    _USO["visto"] = 0.0


def en_uso(w):
    """¿La ventana de w tiene el foco y se uso hace menos de REPOSO_S? (el raton se mira como mucho 5 veces/s)."""
    if _SIEMPRE_EN_USO:                  # TRAILER_EN_USO=1 (pruebas): como si la persona estuviera siempre encima
        return True
    # (1.9.37, la persona: «no importa si no estoy viendo el programa, las animaciones deben correr sin trabones») ya
    # no se frena por no tener el foco o no mover el raton (el mosaico bajaba a 10 cuadros y se veia a tirones): solo
    # con la ventana minimizada o escondida. TRAILER_FRENAR_REPOSO=1 trae lo de antes.
    if os.environ.get("TRAILER_FRENAR_REPOSO") != "1":
        try:
            win = w.window()
            return win.isVisible() and not win.isMinimized()
        except RuntimeError:
            return False
    ahora = time.monotonic()
    if ahora - _USO["visto"] > 0.2:
        _USO["visto"] = ahora
        try:
            win = w.window()
            activa = win.isActiveWindow() and not win.isMinimized()
            pos = QCursor.pos()
            if (pos.x(), pos.y()) != _USO["pos"]:
                _USO["pos"] = (pos.x(), pos.y())
                if activa:
                    _USO["t"] = ahora
            _USO["vale"] = activa and ahora - _USO["t"] < REPOSO_S
        except RuntimeError:
            _USO["vale"] = False
    return _USO["vale"]


def reloj_a_la_vista(cls):
    """(1.9.12) El reloj de la pieza (self._reloj) corre SOLO mientras la pieza se ve: escondida (otra pestaña) no
    despierta a Python 60 veces por segundo para preguntar «¿me veo?»."""
    mostrar, esconder = cls.showEvent, cls.hideEvent

    def showEvent(self, e):
        mostrar(self, e)
        f = getattr(self, "_al_mostrarse", None)       # (15-dic) la pieza pone su reloj a punto antes de arrancarlo
        if f is not None:
            f()
        r = getattr(self, "_reloj", None)
        if r is not None and not r.isActive():
            r.start()

    def hideEvent(self, e):
        esconder(self, e)
        r = getattr(self, "_reloj", None)
        if r is not None:
            r.stop()
        f = getattr(self, "_al_esconderse", None)
        if f is not None:
            f()

    cls.showEvent, cls.hideEvent = showEvent, hideEvent
    return cls


def px(v):
    """Medida de la maqueta (2048 de ancho) a pixeles de la ventana."""
    return max(1, int(round(v * ESCALA)))


# ---------------------------------------------------------------------------------------------------- iconos
def _dibujar(p, tipo, col, s, grosor=None):
    p.setPen(QPen(col, grosor or max(1.2, s * 0.075), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    c = QPainterPath()

    def R(x, y, w, h, r=0.12):
        c.addRoundedRect(QRectF(x * s, y * s, w * s, h * s), r * s, r * s)

    def L(*pts):
        c.moveTo(pts[0][0] * s, pts[0][1] * s)
        for x, y in pts[1:]:
            c.lineTo(x * s, y * s)

    def O(cx, cy, r, ry=None):
        c.addEllipse(QPointF(cx * s, cy * s), r * s, (ry if ry is not None else r) * s)

    relleno = None
    if tipo == "palomita":
        L((0.16, 0.54), (0.40, 0.77), (0.86, 0.25))
    elif tipo == "lapiz":
        L((0.12, 0.88), (0.18, 0.64), (0.68, 0.14), (0.86, 0.32), (0.36, 0.82))
        c.closeSubpath()
        L((0.57, 0.25), (0.75, 0.43))
    elif tipo == "refrescar":                    # (1.6.1) flecha en circulo: proyecto nuevo
        caja = QRectF(0.16 * s, 0.16 * s, 0.68 * s, 0.68 * s)
        c.arcMoveTo(caja, 55)
        c.arcTo(caja, 55, 305)
        L((0.66, 0.42), (0.84, 0.50), (0.94, 0.33))
    elif tipo == "foto":
        R(0.06, 0.16, 0.88, 0.68, 0.10)
        L((0.14, 0.74), (0.38, 0.48), (0.55, 0.64), (0.66, 0.54), (0.86, 0.74))
        O(0.68, 0.34, 0.07)
    elif tipo == "video":
        R(0.05, 0.25, 0.62, 0.50, 0.10)
        L((0.67, 0.43), (0.93, 0.29), (0.93, 0.71), (0.67, 0.57))
    elif tipo == "dron":
        R(0.38, 0.40, 0.24, 0.20, 0.06)
        for (x0, y0), (x1, y1) in (((0.38, 0.45), (0.22, 0.30)), ((0.62, 0.45), (0.78, 0.30)),
                                   ((0.38, 0.55), (0.22, 0.70)), ((0.62, 0.55), (0.78, 0.70))):
            L((x0, y0), (x1, y1))
        for cx, cy in ((0.20, 0.27), (0.80, 0.27), (0.20, 0.73), (0.80, 0.73)):
            O(cx, cy, 0.16, 0.055)
    elif tipo == "calendario":                   # (3-dic) la fecha del evento
        R(0.10, 0.18, 0.80, 0.70, 0.10)
        L((0.10, 0.38), (0.90, 0.38))
        L((0.32, 0.10), (0.32, 0.26))
        L((0.68, 0.10), (0.68, 0.26))
        relleno = [(0.32, 0.56, 0.05), (0.50, 0.56, 0.05), (0.68, 0.56, 0.05), (0.32, 0.72, 0.05), (0.50, 0.72, 0.05)]
    elif tipo == "reloj":
        O(0.5, 0.5, 0.40)
        L((0.5, 0.26), (0.5, 0.5), (0.67, 0.62))
    elif tipo == "carpeta":
        L((0.06, 0.24), (0.38, 0.24), (0.47, 0.34), (0.94, 0.34), (0.94, 0.82), (0.06, 0.82))
        c.closeSubpath()
    elif tipo == "check":
        O(0.5, 0.5, 0.42)
        L((0.31, 0.52), (0.45, 0.66), (0.70, 0.38))
    elif tipo == "info":
        O(0.5, 0.5, 0.42)
        L((0.5, 0.46), (0.5, 0.71))
        relleno = [(0.5, 0.31, 0.05)]
    elif tipo == "atencion":                    # (15-dic, mejora 1047) el «info» al revés: «!» en su círculo
        O(0.5, 0.5, 0.42)
        L((0.5, 0.29), (0.5, 0.55))
        relleno = [(0.5, 0.70, 0.05)]
    elif tipo == "chip":
        R(0.24, 0.24, 0.52, 0.52, 0.10)
        for t in (0.37, 0.5, 0.63):
            L((t, 0.08), (t, 0.24))
            L((t, 0.76), (t, 0.92))
            L((0.08, t), (0.24, t))
            L((0.76, t), (0.92, t))
    elif tipo == "onda":
        for x, h in ((0.12, 0.22), (0.26, 0.46), (0.40, 0.80), (0.54, 0.56), (0.68, 0.34), (0.82, 0.18)):
            L((x, 0.5 - h / 2), (x, 0.5 + h / 2))
    elif tipo == "disco":
        c.addEllipse(QRectF(0.16 * s, 0.10 * s, 0.68 * s, 0.24 * s))
        L((0.16, 0.22), (0.16, 0.78))
        L((0.84, 0.22), (0.84, 0.78))
        for y in (0.50, 0.78):
            c.moveTo(0.16 * s, y * s)
            c.quadTo(0.5 * s, (y + 0.16) * s, 0.84 * s, y * s)
    elif tipo == "engrane":
        O(0.5, 0.5, 0.13)
        dientes = QPainterPath()
        for k in range(16):
            a = k * math.pi / 8
            r = 0.42 if k % 2 == 0 else 0.32
            x, y = 0.5 + r * math.cos(a), 0.5 + r * math.sin(a)
            (dientes.moveTo if k == 0 else dientes.lineTo)(x * s, y * s)
        dientes.closeSubpath()
        c.addPath(dientes)
    elif tipo == "texto":
        L((0.18, 0.20), (0.82, 0.20))
        L((0.5, 0.20), (0.5, 0.84))
    elif tipo == "papelera":
        L((0.14, 0.24), (0.86, 0.24))
        L((0.37, 0.24), (0.41, 0.12), (0.59, 0.12), (0.63, 0.24))
        L((0.22, 0.24), (0.28, 0.88), (0.72, 0.88), (0.78, 0.24))
        L((0.42, 0.40), (0.43, 0.74))
        L((0.58, 0.40), (0.57, 0.74))
    elif tipo == "refrescar":
        caja = QRectF(0.16 * s, 0.16 * s, 0.68 * s, 0.68 * s)
        c.arcMoveTo(caja, 40)
        c.arcTo(caja, 40, 150)
        L((0.20, 0.30), (0.17, 0.46), (0.32, 0.42))
        c.arcMoveTo(caja, 220)
        c.arcTo(caja, 220, 150)
        L((0.80, 0.70), (0.83, 0.54), (0.68, 0.58))
    elif tipo == "pelicula":
        R(0.10, 0.12, 0.80, 0.76, 0.08)
        L((0.30, 0.12), (0.30, 0.88))
        L((0.70, 0.12), (0.70, 0.88))
        for y in (0.31, 0.50, 0.69):
            L((0.10, y), (0.30, y))
            L((0.70, y), (0.90, y))
    elif tipo == "claqueta":
        R(0.10, 0.36, 0.80, 0.54, 0.06)
        L((0.10, 0.36), (0.12, 0.16), (0.88, 0.10), (0.90, 0.30))
        for x in (0.28, 0.48, 0.68):
            L((x, 0.15), (x + 0.07, 0.33))
        L((0.42, 0.52), (0.42, 0.76), (0.62, 0.64))
        c.closeSubpath()
    elif tipo == "corazon":
        c.moveTo(0.5 * s, 0.86 * s)
        c.cubicTo(0.04 * s, 0.56 * s, 0.12 * s, 0.10 * s, 0.5 * s, 0.32 * s)
        c.cubicTo(0.88 * s, 0.10 * s, 0.96 * s, 0.56 * s, 0.5 * s, 0.86 * s)
    elif tipo == "anillo":
        O(0.5, 0.62, 0.28)
        L((0.38, 0.30), (0.5, 0.12), (0.62, 0.30), (0.5, 0.36))
        c.closeSubpath()
    elif tipo in ("brillo", "aplausos"):
        if tipo == "brillo":
            L((0.5, 0.06), (0.59, 0.41), (0.94, 0.5), (0.59, 0.59), (0.5, 0.94), (0.41, 0.59), (0.06, 0.5), (0.41, 0.41))
            c.closeSubpath()
        else:                                            # dos manos que aplauden (contorno simplificado) y chispas
            L((0.22, 0.86), (0.18, 0.52), (0.36, 0.26), (0.48, 0.36), (0.44, 0.58), (0.58, 0.40), (0.70, 0.50),
              (0.54, 0.86))
            L((0.40, 0.22), (0.52, 0.12), (0.66, 0.26), (0.62, 0.38))
            L((0.74, 0.18), (0.84, 0.10))
            L((0.80, 0.30), (0.92, 0.28))
            L((0.18, 0.18), (0.12, 0.08))
    elif tipo == "pastel":
        R(0.10, 0.54, 0.80, 0.32, 0.06)
        R(0.24, 0.34, 0.52, 0.20, 0.05)
        L((0.40, 0.34), (0.40, 0.16))
        L((0.60, 0.34), (0.60, 0.16))
    elif tipo == "copa":
        L((0.30, 0.10), (0.36, 0.42), (0.5, 0.50), (0.64, 0.42), (0.70, 0.10))
        c.closeSubpath()
        L((0.5, 0.50), (0.5, 0.84))
        L((0.34, 0.88), (0.66, 0.88))
    elif tipo == "nota":
        O(0.34, 0.72, 0.12)
        L((0.46, 0.72), (0.46, 0.16), (0.80, 0.26), (0.80, 0.38), (0.46, 0.30))
    elif tipo == "pincel":                               # brocha de maquillaje
        c.addEllipse(QPointF(0.30 * s, 0.70 * s), 0.16 * s, 0.10 * s)
        L((0.40, 0.62), (0.88, 0.14))
        L((0.36, 0.56), (0.80, 0.10), (0.92, 0.22), (0.46, 0.66))
    elif tipo == "iglesia":
        L((0.5, 0.04), (0.5, 0.22))
        L((0.42, 0.11), (0.58, 0.11))
        L((0.36, 0.40), (0.5, 0.22), (0.64, 0.40))
        L((0.40, 0.36), (0.40, 0.92))
        L((0.60, 0.36), (0.60, 0.92))
        L((0.12, 0.60), (0.40, 0.48))
        L((0.88, 0.60), (0.60, 0.48))
        L((0.16, 0.58), (0.16, 0.92), (0.84, 0.92), (0.84, 0.58))
        L((0.46, 0.92), (0.46, 0.72), (0.54, 0.72), (0.54, 0.92))
    elif tipo in ("fiesta", "globo"):                    # bola de disco
        O(0.5, 0.5, 0.40)
        c.addEllipse(QPointF(0.5 * s, 0.5 * s), 0.18 * s, 0.40 * s)
        L((0.10, 0.5), (0.90, 0.5))
        L((0.16, 0.30), (0.84, 0.30))
        L((0.16, 0.70), (0.84, 0.70))
    elif tipo == "cancelar":
        O(0.5, 0.5, 0.40)
        L((0.36, 0.36), (0.64, 0.64))
        L((0.64, 0.36), (0.36, 0.64))
    elif tipo == "min":
        L((0.18, 0.5), (0.82, 0.5))
    elif tipo == "max":
        R(0.20, 0.20, 0.60, 0.60, 0.04)
    elif tipo == "x":
        L((0.20, 0.20), (0.80, 0.80))
        L((0.80, 0.20), (0.20, 0.80))
    elif tipo == "copiar":                      # (23-nov, el registro) dos hojas, una sobre otra
        R(0.36, 0.36, 0.50, 0.50, 0.09)
        L((0.22, 0.64), (0.14, 0.56), (0.14, 0.22), (0.22, 0.14), (0.56, 0.14), (0.64, 0.22))
    elif tipo == "play":
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        tri = QPainterPath()
        tri.moveTo(0.28 * s, 0.16 * s)
        tri.lineTo(0.86 * s, 0.5 * s)
        tri.lineTo(0.28 * s, 0.84 * s)
        tri.closeSubpath()
        p.drawPath(tri)
        return
    elif tipo == "punto":
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawEllipse(QPointF(0.5 * s, 0.5 * s), 0.38 * s, 0.38 * s)
        return
    elif tipo == "check_lleno":                           # circulo verde lleno con palomita blanca (Material)
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawEllipse(QPointF(0.5 * s, 0.5 * s), 0.46 * s, 0.46 * s)
        p.setPen(QPen(QColor("#FFFFFF"), s * 0.11, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        pal = QPainterPath()
        pal.moveTo(0.29 * s, 0.52 * s)
        pal.lineTo(0.44 * s, 0.67 * s)
        pal.lineTo(0.72 * s, 0.37 * s)
        p.drawPath(pal)
        return
    p.drawPath(c)
    for cx, cy, r in relleno or []:
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawEllipse(QPointF(cx * s, cy * s), r * s, r * s)


_MASCARAS = {}                       # (1.6.0) tipo -> QImage de recursos/iconos (Higgsfield) o None
_ICONOS = {}                         # (tipo, color, lado, grosor) -> QPixmap ya hecho (se piden en cada pintada)
# (1.7.8, la persona: «librería de iconos modernas, busca y aplícalo») Los iconos son de LUCIDE (ISC, recursos/iconos/
# lucide/LICENSE.txt; v0.468.0): linea redondeada de 2 px, como los SF Symbols de Apple. Los SVG se pasaron a mascaras
# PNG de 256 px (asi no hace falta QtSvg en el instalador) y se tiñen del color pedido igual que antes. Quedan
# dibujados solo el check relleno y el punto. Si falta uno de Lucide, el de Higgsfield y si no, el dibujo de siempre.
SOLO_DIBUJADOS = {"check_lleno", "punto"}


# (15-dic, mejora 2203, la persona: «sigue puliendo»; VISTO en Ajustes: el engrane salía en «Programa», «API · MCP» y
# «English», el disco en «Caché» y «Caché de render», el brillo en «Nitidez» y «Rescatar movidas», y el de «Entregar en
# 4K» era el cuadrado de maximizar: parecía una casilla vacía) Iconos que faltaban, dibujados con la MISMA regla que los
# de Lucide (rejilla de 24, línea de 2, puntas y uniones redondas) y convertidos en máscara de 256 px como ellos: salen
# teñidos y con el mismo degradado. Figuras: ("r", x, y, w, h, radio) · ("l", puntos…) · ("p", puntos…) cerrada ·
# ("c", cx, cy, r) · ("e", cx, cy, rx, ry).
_FINOS = {
    # una pantalla 16:9 con «4K» trazado dentro
    "pantalla4k": [("r", 2, 4, 20, 16, 2.5), ("l", (9.6, 16), (9.6, 8), (5.6, 13.2), (11, 13.2)),
                   ("l", (14, 8), (14, 16)), ("l", (18.6, 8), (14.2, 12.3)), ("l", (15.6, 11), (18.6, 16))],
    "codigo": [("l", (16, 18), (22, 12), (16, 6)), ("l", (8, 6), (2, 12), (8, 18))],           # < / > de «code»
    "idioma": [("c", 12, 12, 10), ("e", 12, 12, 4.2, 10), ("l", (2, 12), (22, 12))],         # el globo terráqueo
    "avance": [("p", (13, 19), (22, 12), (13, 5)), ("p", (2, 19), (11, 12), (2, 5))],         # adelantar: fluido
    "movida": [("c", 16, 12, 5), ("l", (4, 8.5), (8.5, 8.5)), ("l", (2.5, 12), (8.5, 12)),   # algo que se mueve
               ("l", (4, 15.5), (8.5, 15.5))],
    "celular": [("r", 5, 2, 14, 20, 2.5), ("l", (11, 18), (13, 18))],
    # (24-dic, la persona: «menos texto, motion graphics») los que dicen con un dibujo lo que antes era un rótulo. ("t", trazo de
    # SVG con M, L, C y Z). Formas de Lucide (ISC)
    "ojo": [("t", "M2 12 C4.3 7.2 8 5 12 5 C16 5 19.7 7.2 22 12 C19.7 16.8 16 19 12 19 C8 19 4.3 16.8 2 12 Z"), ("c", 12, 12, 3)],
    "persona": [("t", "M19 21 L19 19 C19 16.8 17.2 15 15 15 L9 15 C6.8 15 5 16.8 5 19 L5 21"), ("c", 12, 7, 4)],
    "personas": [("t", "M16 21 L16 19 C16 16.8 14.2 15 12 15 L6 15 C3.8 15 2 16.8 2 19 L2 21"), ("c", 9, 7, 4),
                 ("t", "M22 21 L22 19 C22 17.2 20.8 15.6 19 15.1"), ("t", "M16 3.1 C17.8 3.6 19 5.2 19 7 C19 8.8 17.8 10.4 16 10.9")],
    "pulso": [("l", (22, 12), (18, 12), (15, 21), (9, 3), (6, 12), (2, 12))],
    "sol": [("c", 12, 12, 4), ("l", (12, 2), (12, 4)), ("l", (12, 20), (12, 22)), ("l", (4.9, 4.9), (6.3, 6.3)),
            ("l", (17.7, 17.7), (19.1, 19.1)), ("l", (2, 12), (4, 12)), ("l", (20, 12), (22, 12)), ("l", (6.3, 17.7), (4.9, 19.1)),
            ("l", (19.1, 4.9), (17.7, 6.3))],
    "altavoz": [("p", (11, 4.5), (6, 8.5), (2, 8.5), (2, 15.5), (6, 15.5), (11, 19.5)), ("t", "M16 9 C17.3 10.8 17.3 13.2 16 15"),
                ("t", "M19.4 5.6 C22.9 9.1 22.9 14.9 19.4 18.4")],
    "llave": [("c", 7.5, 15.5, 5.5), ("l", (21, 2), (11.4, 11.6)), ("l", (15.5, 7.5), (18.5, 10.5), (22, 7), (19, 4))],
    "candado": [("r", 3, 11, 18, 11, 2.5), ("t", "M7 11 L7 7 C7 4.2 9.2 2 12 2 C14.8 2 17 4.2 17 7 L17 11")],
    "bandera": [("t", "M4 15 C4 15 5 14 8 14 C11 14 13 16 16 16 C19 16 20 15 20 15 L20 3 C20 3 19 4 16 4 C13 4 11 2 8 2 C5 2 4 3 4 3 Z"),
                ("l", (4, 22), (4, 15))],
    "enfoque": [("c", 12, 12, 3), ("t", "M3 7 L3 5 C3 3.9 3.9 3 5 3 L7 3"), ("t", "M17 3 L19 3 C20.1 3 21 3.9 21 5 L21 7"),
                ("t", "M21 17 L21 19 C21 20.1 20.1 21 19 21 L17 21"), ("t", "M7 21 L5 21 C3.9 21 3 20.1 3 19 L3 17")],
    "corte": [("c", 6, 6, 3), ("c", 6, 18, 3), ("l", (20, 4), (8.1, 15.9)), ("l", (8.1, 8.1), (12, 12)), ("l", (14.8, 14.8), (20, 20))],
    "risa": [("c", 12, 12, 10), ("t", "M18 13 C17.6 15.9 15 18 12 18 C9 18 6.4 15.9 6 13 Z"), ("l", (9, 9), (9.01, 9)),
             ("l", (15, 9), (15.01, 9))],
    "estrella": [("p", (12, 2), (15.1, 8.3), (22, 9.3), (17, 14.1), (18.2, 21), (12, 17.8), (5.8, 21), (7, 14.1), (2, 9.3), (8.9, 8.3))],
    "lupa": [("c", 11, 11, 8), ("l", (21, 21), (16.7, 16.7))],
    "capas": [("p", (12, 2), (22, 7), (12, 12), (2, 7)), ("l", (2, 12), (12, 17), (22, 12)), ("l", (2, 17), (12, 22), (22, 17))],
    "horizontal": [("r", 2, 5, 20, 14, 2.5)],
    "frase": [("t", "M21 15 C21 16.1 20.1 17 19 17 L7 17 L3 21 L3 5 C3 3.9 3.9 3 5 3 L19 3 C20.1 3 21 3.9 21 5 Z")],
    "descarga": [("t", "M21 15 L21 19 C21 20.1 20.1 21 19 21 L5 21 C3.9 21 3 20.1 3 19 L3 15"), ("l", (7, 10), (12, 15), (17, 10)),
                 ("l", (12, 15), (12, 3))],
    "mas": [("l", (12, 5), (12, 19)), ("l", (5, 12), (19, 12))],
    "flecha": [("l", (5, 12), (19, 12)), ("l", (12, 5), (19, 12), (12, 19))],
    "mazo": [("t", "M14.5 12.5 L6.5 20.5 C5.67 21.33 4.33 21.33 3.5 20.5 C2.67 19.67 2.67 18.33 3.5 17.5 L11.5 9.5"),      # el juez
             ("l", (16, 16), (22, 10)), ("l", (8, 8), (14, 2)), ("l", (9, 7), (17, 15)), ("l", (21, 11), (13, 3))],
    # por qué una toma no va (ArmadoSello.qml): algo delante, no se ve a nadie, a oscuras, dos veces igual, floja y mal encuadrada
    "tapada": [("t", "M10.7 5.1 C15.5 4.5 20.1 7.2 21.9 11.7 C22 11.9 22 12.1 21.9 12.3 C21.6 13.2 21.1 14.1 20.5 14.8"),
               ("t", "M14.1 14.2 C12.9 15.3 11 15.3 9.9 14.1 C8.7 13 8.7 11.1 9.8 9.9"),
               ("t", "M17.5 17.5 C14.8 19.1 11.6 19.4 8.6 18.4 C5.6 17.5 3.3 15.2 2.1 12.3 C2 12.1 2 11.9 2.1 11.7 C2.9 9.5 4.5 7.7 6.5 6.5"),
               ("l", (2, 2), (22, 22))],
    "sinpersona": [("t", "M16 21 L16 19 C16 16.8 14.2 15 12 15 L6 15 C3.8 15 2 16.8 2 19 L2 21"), ("c", 9, 7, 4), ("l", (17, 8), (22, 13)),
                   ("l", (22, 8), (17, 13))],
    "luna": [("t", "M12 3 C9.5 5.5 9.5 9.5 12 12 C14.5 14.5 18.5 14.5 21 12 C21 17 17 21 12 21 C7 21 3 17 3 12 C3 7 7 3 12 3 Z")],
    "repetida": [("r", 8, 8, 14, 14, 2), ("t", "M4 16 C2.9 16 2 15.1 2 14 L2 4 C2 2.9 2.9 2 4 2 L14 2 C15.1 2 16 2.9 16 4")],
    "floja": [("l", (17, 14), (17, 2)), ("t", "M9 18.1 L10 14 L4.2 14 C3.5 14 2.9 13.7 2.6 13.2 C2.2 12.7 2.1 12 2.2 11.4 L4.6 3.4 C4.8 2.6 5.6 2 6.5 2 "
              "L20 2 C21.1 2 22 2.9 22 4 L22 12 C22 13.1 21.1 14 20 14 L17.2 14 C16.5 14 15.8 14.4 15.5 15.1 L12 22 C11 22 10.1 21.5 9.6 20.8 C9 20 8.8 19 9 18.1 Z")],
    "encuadre": [("t", "M6 2 L6 16 C6 17.1 6.9 18 8 18 L22 18"), ("t", "M18 22 L18 8 C18 6.9 17.1 6 16 6 L2 6")],
    # en cámara lenta: un caracol
    "lenta": [("t", "M2 13 C2 16.3 4.7 19 8 19 C11.3 19 14 16.3 14 13 C14 10.8 12.2 9 10 9 C7.8 9 6 10.8 6 13 C6 14.1 6.9 15 8 15 C9.1 15 10 14.1 10 13"),
              ("c", 10, 13, 8), ("t", "M2 21 L14 21 C18.4 21 22 17.4 22 13 L22 7 C22 5.9 21.1 5 20 5 C18.9 5 18 5.9 18 7 L18 13"),
              ("l", (18, 3), (19.1, 5.2)), ("l", (22, 3), (20.9, 5.2))],
    # (24-dic) los de las escenas del análisis: lo que se oye (llanto, campanas), por qué no sirve un trozo (a oscuras, acomodando la
    # cámara) y el nombre nuevo (la etiqueta)
    "lagrima": [("t", "M12 22 C15.9 22 19 18.9 19 15 C19 13 18 11.1 16 9.5 C14 7.9 12.5 5.5 12 3 C11.5 5.5 10 7.9 8 9.5 C6 11.1 5 13 5 15 C5 18.9 8.1 22 12 22 Z")],
    "campana": [("t", "M6 8 C6 4.7 8.7 2 12 2 C15.3 2 18 4.7 18 8 C18 15 21 17 21 17 L3 17 C3 17 6 15 6 8 Z"),
                ("t", "M10.3 21 C10.7 21.6 11.3 22 12 22 C12.7 22 13.3 21.6 13.7 21")],
    "mover": [("l", (5, 9), (2, 12), (5, 15)), ("l", (9, 5), (12, 2), (15, 5)), ("l", (15, 19), (12, 22), (9, 19)),
              ("l", (19, 9), (22, 12), (19, 15)), ("l", (2, 12), (22, 12)), ("l", (12, 2), (12, 22))],
    "anillos": [("c", 8.2, 15.2, 5.6), ("c", 15.8, 15.2, 5.6), ("l", (5.6, 6), (8.2, 9.4), (10.8, 6), (9.6, 3.6), (6.8, 3.6), (5.6, 6))],
    # (lleno de trazos cada vez más chicos: _mascara_fina no rellena)
    "corazon_lleno": [("t", "M12 %.1f C%.1f %.1f %.1f %.1f %.1f %.1f C%.1f %.1f %.1f %.1f 12 %.1f C%.1f %.1f %.1f %.1f %.1f %.1f C%.1f %.1f %.1f %.1f 12 %.1f Z" % (
        12 + 9 * k, 12 - 6.5 * k, 12 + 3.8 * k, 12 - 10 * k, 12 + 0.6 * k, 12 - 10 * k, 12 - 3.5 * k, 12 - 10 * k, 12 - 10.4 * k, 12 - 2.6 * k, 12 - 11 * k, 12 - 6.4 * k,
        12 + 2.6 * k, 12 - 11 * k, 12 + 10 * k, 12 - 10.4 * k, 12 + 10 * k, 12 - 3.5 * k, 12 + 10 * k, 12 + 0.6 * k, 12 + 6.5 * k, 12 + 3.8 * k, 12 + 9 * k)) for k in (1, 0.84, 0.68, 0.52, 0.36, 0.2, 0.06)],
    "al_piso": [("l", (12, 3), (12, 15)), ("l", (6.5, 9.5), (12, 15), (17.5, 9.5)), ("l", (4, 21), (20, 21))],
    "al_techo": [("l", (12, 21), (12, 9)), ("l", (6.5, 14.5), (12, 9), (17.5, 14.5)), ("l", (4, 3), (20, 3))],
    "sin_cara": [("t", "M19 21 L19 19 C19 16.8 17.2 15 15 15 L9 15 C6.8 15 5 16.8 5 19 L5 21"), ("c", 12, 7, 4), ("l", (3.5, 20.5), (20.5, 3.5))],
    "sin_ver": [("t", "M2 12 C4.3 7.2 8 5 12 5 C16 5 19.7 7.2 22 12 C19.7 16.8 16 19 12 19 C8 19 4.3 16.8 2 12 Z"), ("c", 12, 12, 3), ("l", (4, 20), (20, 4))],
    "etiqueta": [("t", "M12.6 2.6 C12.2 2.2 11.7 2 11.2 2 L4 2 C2.9 2 2 2.9 2 4 L2 11.2 C2 11.7 2.2 12.2 2.6 12.6 L11.3 21.3 C12.2 22.2 13.6 22.2 14.4 21.3 "
                       "L21.3 14.4 C22.2 13.6 22.2 12.2 21.3 11.3 Z"), ("c", 7.5, 7.5, 0.6)],
}
_FINOS["lento"] = _FINOS["lenta"]             # (el mismo caracol, con los dos nombres que usan las escenas)


def _mascara_fina(tipo):
    figuras = _FINOS.get(tipo)
    if figuras is None:
        return None
    T = 256
    k = T / 24.0
    img = QImage(T, T, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(255, 255, 255), 2 * k, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    for f in figuras:
        c = QPainterPath()
        if f[0] == "r":
            c.addRoundedRect(QRectF(f[1] * k, f[2] * k, f[3] * k, f[4] * k), f[5] * k, f[5] * k)
        elif f[0] == "c":
            c.addEllipse(QPointF(f[1] * k, f[2] * k), f[3] * k, f[3] * k)
        elif f[0] == "e":
            c.addEllipse(QPointF(f[1] * k, f[2] * k), f[3] * k, f[4] * k)
        elif f[0] == "t":
            for orden, nums in re.findall(r"([MLCZ])([^MLCZ]*)", f[1]):
                v = [float(x) * k for x in nums.split()]
                {"M": c.moveTo, "L": c.lineTo, "C": c.cubicTo, "Z": c.closeSubpath}[orden](*v)
        else:
            c.moveTo(f[1][0] * k, f[1][1] * k)
            for x, y in f[2:]:
                c.lineTo(x * k, y * k)
            if f[0] == "p":
                c.closeSubpath()
        p.drawPath(c)
    p.end()
    return img


def _mascara(tipo):
    if tipo not in _MASCARAS:
        img = None
        if tipo in _FINOS:
            img = _mascara_fina(tipo)
        elif tipo not in SOLO_DIBUJADOS:
            try:
                import rutas
                archivo = {"globo": "fiesta"}.get(tipo, tipo)
                ruta = os.path.join(rutas.RECURSOS, "iconos", "lucide", archivo + ".png")
                if not os.path.isfile(ruta):
                    ruta = os.path.join(rutas.RECURSOS, "iconos", archivo + ".png")
                if os.path.isfile(ruta):
                    img = QImage(ruta).convertToFormat(QImage.Format_ARGB32_Premultiplied)
                    img = None if img.isNull() else img
            except Exception:
                img = None
        _MASCARAS[tipo] = img
    return _MASCARAS[tipo]


def precargar_mascaras():
    """(1.9.32, MEDIDO: leer cada PNG de 256 px al pedir su primer icono frenaba la ventana al armar las paginas) En un
    hilo al abrir: todas las mascaras quedan leidas (QImage se puede leer fuera del hilo de la ventana; el QPixmap no)."""
    try:
        import rutas
        for d in (os.path.join(rutas.RECURSOS, "iconos", "lucide"), os.path.join(rutas.RECURSOS, "iconos")):
            for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                if f.endswith(".png"):
                    _mascara(f[:-4])
    except Exception:
        pass


def _de_mascara(m, color, lado, k):
    """El icono de Higgsfield del color pedido, con un degradado apenas perceptible (mas claro arriba, como el oro
    de la maqueta)."""
    T = max(4, int(round(lado * k)))
    chica = m.scaled(T, T, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    out = QImage(T, T, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.drawImage(QPointF((T - chica.width()) / 2.0, (T - chica.height()) / 2.0), chica)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
    c = QColor(color)
    g = QLinearGradient(0, 0, 0, T)
    g.setColorAt(0.0, c.lighter(118))
    g.setColorAt(0.55, c)
    g.setColorAt(1.0, c.darker(110))
    p.fillRect(QRectF(0, 0, T, T), g)
    p.end()
    pm = QPixmap.fromImage(out)
    pm.setDevicePixelRatio(k)
    return pm


def icono(tipo, color, lado=16, grosor=None):
    """QPixmap del icono (a 4x: nitido en pantallas al 150 %). (1.6.0) Los de dibujo (fotos, video, dron, iglesia...)
    salen de los iconos de Higgsfield (recursos/iconos, herramientas/preparar_iconos.py); si falta uno, el dibujo de
    siempre. Se guardan hechos: se piden en cada pintada."""
    clave = (tipo, QColor(color).name(QColor.HexArgb), int(round(lado * 4)), grosor)
    pm = _ICONOS.get(clave)
    if pm is not None:
        return pm
    k = 4
    m = _mascara(tipo)
    if m is not None:
        pm = _de_mascara(m, color, lado, k)
    else:
        pm = QPixmap(int(lado * k), int(lado * k))
        pm.setDevicePixelRatio(k)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        _dibujar(p, tipo, QColor(color), float(lado), grosor)
        p.end()
    if len(_ICONOS) > 500:
        _ICONOS.clear()
    _ICONOS[clave] = pm
    return pm




def qicono(tipo, color, lado=16):
    return QIcon(icono(tipo, color, lado))


def punto_latido(color, lado, f):
    """(1.6.0) El punto de la pastilla de estado con un halo que late (f de 0 a 1)."""
    k = 3
    pm = QPixmap(int(lado * k), int(lado * k))
    pm.setDevicePixelRatio(k)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    c, m = QColor(color), lado / 2.0
    h0, h1 = QColor(c), QColor(c)
    h0.setAlpha(int(50 + 120 * f))
    h1.setAlpha(0)
    halo = QRadialGradient(QPointF(m, m), m * (0.62 + 0.38 * f))
    halo.setColorAt(0.0, h0)
    halo.setColorAt(1.0, h1)
    p.setPen(Qt.NoPen)
    p.setBrush(halo)
    p.drawEllipse(QPointF(m, m), m, m)
    p.setBrush(c)
    p.drawEllipse(QPointF(m, m), lado * 0.21, lado * 0.21)
    p.end()
    return pm


def _degradado_verde(r):
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0.0, QColor("#FFFFFF"))          # (1.9.32) blanco (antes verde)
    g.setColorAt(1.0, QColor("#D8DEE1"))
    return g


# ---------------------------------------------------------------------------------------------------- piezas
class Chip(QPushButton):
    """Pastilla de vidrio con icono: «442 fotos», «XV años · Valeria». Propiedad tipo: falta (ambar) / oro."""

    def __init__(self, texto="", tipo_icono=None, color=TEXTO, parent=None, nombre="chip2", lado=48):
        super().__init__(texto, parent)
        self.setObjectName(nombre)
        self.setCursor(Qt.PointingHandCursor)
        self._ic = (tipo_icono, color, lado)
        if tipo_icono:
            self.poner_icono(tipo_icono, color, lado)

    def poner_icono(self, tipo, color, lado=48):
        self._ic = (tipo, color, lado)
        self.setIconSize(QSize(px(lado), px(lado)))
        self.setIcon(qicono(tipo, color, px(lado)))

    def reescalar(self):
        if self._ic[0]:
            self.poner_icono(*self._ic)


class ChipGiro(Chip):
    """(1.6.1) Chip cuyo icono da una vuelta al pasar el raton y al pulsarlo (el de refrescar: proyecto nuevo)."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._giro = QVariantAnimation(self, startValue=0.0, endValue=360.0, duration=650,
                                       easingCurve=QEasingCurve.InOutCubic)
        self._giro.valueChanged.connect(self._girado)
        self.clicked.connect(self.girar)

    def girar(self):
        if self._giro.state() != QVariantAnimation.Running:
            self._giro.start()

    def enterEvent(self, e):
        self.girar()
        super().enterEvent(e)

    def _girado(self, grados):
        tipo, color, lado = self._ic
        base = icono(tipo, color, px(lado))
        pm = QPixmap(base.size())
        pm.setDevicePixelRatio(base.devicePixelRatio())
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        lado_l = base.width() / base.devicePixelRatio()
        p.translate(lado_l / 2.0, lado_l / 2.0)
        p.rotate(float(grados))
        p.translate(-lado_l / 2.0, -lado_l / 2.0)
        p.drawPixmap(0, 0, base)
        p.end()
        self.setIcon(QIcon(pm))


class Segmentado(QFrame):
    """Opciones exclusivas juntas en una caja (Horizontal | Vertical; Voz original)."""
    cambio = Signal(int)

    def __init__(self, opciones, actual=0, parent=None, nombre="segb", exclusivo=True, caja="seg"):
        super().__init__(parent)
        self.setObjectName(caja)
        h = QHBoxLayout(self)
        h.setContentsMargins(3, 3, 3, 3)
        h.setSpacing(2)
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(exclusivo)
        self.botones = []
        for i, t in enumerate(opciones):
            b = QPushButton(t, objectName=nombre, checkable=True)
            b.setCursor(Qt.PointingHandCursor)
            self.grupo.addButton(b, i)
            h.addWidget(b)
            self.botones.append(b)
        if self.botones and actual is not None and exclusivo:
            self.botones[max(0, min(actual, len(self.botones) - 1))].setChecked(True)
        self.grupo.idClicked.connect(self.cambio.emit)

    def actual(self):
        return self.grupo.checkedId()

    def poner(self, i):
        if 0 <= i < len(self.botones):
            self.botones[i].setChecked(True)


class Pastillas(QWidget):
    """Opciones exclusivas SEPARADAS, cada una en su pastilla (Tipo de evento; pestañas de la vista previa)."""
    cambio = Signal(int)

    def __init__(self, opciones, actual=0, parent=None, nombre="pill_tipo", espacio=12, estirar=False):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(px(espacio))
        self.grupo = QButtonGroup(self)
        self.botones = []
        for i, t in enumerate(opciones):
            b = QPushButton(t, objectName=nombre, checkable=True)
            b.setCursor(Qt.PointingHandCursor)
            self.grupo.addButton(b, i)
            h.addWidget(b, 1 if estirar else 0)
            self.botones.append(b)
        if self.botones:
            self.botones[max(0, min(actual, len(self.botones) - 1))].setChecked(True)
        self.grupo.idClicked.connect(self.cambio.emit)

    def actual(self):
        return self.grupo.checkedId()

    def poner(self, i):
        if 0 <= i < len(self.botones):
            self.botones[i].setChecked(True)


def sin_recorte(botones):
    """(1.6.1) Las pestañas y pastillas se ponen en negrita al marcarlas, pero su ancho se midio con la letra normal:
    la ultima letra salia cortada («Materia|»). Aqui se les da el ancho de su texto en negrita."""
    for b in botones:
        b.setMinimumWidth(0)
        b.ensurePolished()
        normal = QFont(b.font())
        gruesa = QFont(normal)
        gruesa.setWeight(QFont.Bold)
        extra = QFontMetricsF(gruesa).horizontalAdvance(b.text()) - QFontMetricsF(normal).horizontalAdvance(b.text())
        b.setMinimumWidth(b.sizeHint().width() + max(0, int(math.ceil(extra))) + 2)


def separador_h():
    s = QFrame()
    s.setFixedHeight(1)
    s.setStyleSheet("background: rgba(255,255,255,0.12);")
    return s


def tarjeta(titulo, tipo_icono, color=TEXTO):
    """Tarjeta de vidrio con icono y titulo (Ajustes). Devuelve (frame, layout del contenido)."""
    f = QFrame(objectName="tarjeta")
    v = QVBoxLayout(f)
    v.setContentsMargins(px(46), px(34), px(46), px(36))
    v.setSpacing(px(22))
    cab = QHBoxLayout()
    cab.setSpacing(px(30))
    ic = QLabel()
    ic.setPixmap(icono(tipo_icono, color, px(64)))
    cab.addWidget(ic)
    t = QLabel(titulo, objectName="tarjeta_t")
    cab.addWidget(t)
    cab.addStretch(1)
    v.addLayout(cab)
    v.addWidget(separador_h())
    return f, v


class BotonIcono(QPushButton):
    """Boton sin caja con un icono de trazo (los de la ventana: minimizar, maximizar, cerrar)."""

    def __init__(self, tipo, ayuda="", rojo=False, parent=None):
        super().__init__(parent)
        self.tipo, self.rojo = tipo, rojo
        self.setObjectName("cerrar" if rojo else "ctrl")
        self.setToolTip(ayuda)
        self.setAccessibleName(ayuda)      # (15-dic, mejora 1148) sin texto, el Narrador solo decía «botón»
        self.setCursor(Qt.PointingHandCursor)
        self._punto, self._onda, self._anim = 0.0, -1.0, None
        self.reescalar()

    def reescalar(self):
        self.setFixedSize(px(72), px(60))
        self.setIconSize(QSize(px(34), px(34)))
        self.setIcon(qicono(self.tipo, "#F2F6F7", px(34)))

    def marcado(self):
        return self._punto > 0.5

    def marcar(self, si=True):
        """(23-nov, el icono del registro) Punto rojo arriba a la derecha = hay un error nuevo. Entra con un rebote y
        dos ondas que se abren y se apagan; al quitarlo se encoge. Solo se repinta el boton."""
        if self.marcado() == bool(si) and self._anim is None:
            return
        if self._anim is not None:
            self._anim.stop()
        a = QVariantAnimation(self, startValue=self._punto, endValue=1.0 if si else 0.0,
                              duration=300 if si else 180,
                              easingCurve=QEasingCurve(QEasingCurve.OutBack if si else QEasingCurve.InCubic))
        a.valueChanged.connect(self._poner_punto)
        a.finished.connect(lambda: self._ondas() if si else self._fin_anim())
        self._anim = a
        a.start()

    def _poner_punto(self, v):
        self._punto = float(v)
        self.update()

    def _ondas(self):
        a = QVariantAnimation(self, startValue=0.0, endValue=1.999, duration=1700)
        a.valueChanged.connect(lambda v: (setattr(self, "_onda", float(v) % 1.0), self.update()))
        a.finished.connect(self._fin_anim)
        self._anim = a
        a.start()

    def _fin_anim(self):
        self._onda, self._anim = -1.0, None
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._punto <= 0.01:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2.0 + px(16), self.height() / 2.0 - px(13))      # arriba a la derecha del icono
        r = px(8) * self._punto
        if self._onda >= 0:
            k = self._onda
            p.setPen(QPen(QColor(255, 107, 96, int(210 * (1.0 - k) ** 1.5)), max(1.0, px(2.4))))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, px(8) + px(15) * k, px(8) + px(15) * k)
        p.setPen(QPen(QColor("#0B1A20"), max(1.0, px(3))))      # filo oscuro: se separa del trazo del icono
        p.setBrush(QColor("#FF5A4F"))
        p.drawEllipse(c, r, r)
        p.end()


class AroPrueba(QWidget):
    """(24-dic, la persona: «3 días de prueba gratis» y «menos texto, motion graphics») Lo que queda de la prueba, junto a
    minimizar: tres arcos, uno por día, que se vacían, y el número. Llega volando desde su aviso (Popup.qml, vuelo) y un clic lo
    abre. No va en el layout (correría las pestañas): se pone a la izquierda de `junto` y lo sigue. Quieto no repinta."""

    clic = Signal()

    def __init__(self, ventana, junto):
        super().__init__(ventana)
        self._junto, self._v = junto, None
        self._parte, self._k = 0.0, 0.0                  # lo que queda encendido y la escala (0 = no está)
        self._corre = QVariantAnimation(self, duration=700, easingCurve=QEasingCurve(QEasingCurve.OutCubic))
        self._corre.valueChanged.connect(lambda v: (setattr(self, "_parte", float(v)), self.update()))
        self._entra = QVariantAnimation(self)
        self._entra.valueChanged.connect(lambda v: (setattr(self, "_k", float(v)), self.update()))
        self._entra.finished.connect(lambda: self.hide() if self._k < 0.05 else None)
        self.setCursor(Qt.PointingHandCursor)
        self.hide()
        junto.installEventFilter(self)

    def sitio(self):
        """(x, y, lado) en la ventana: donde aterriza el anillo del aviso."""
        lado = px(60)
        p = self._junto.mapTo(self.parentWidget(), QPoint(0, 0))
        return p.x() - lado - px(12), p.y() + (self._junto.height() - lado) // 2, lado

    def _colocar(self):
        x, y, lado = self.sitio()
        self.setGeometry(x - px(6), y - px(6), lado + px(12), lado + px(12))     # (aire para el rebote)

    def eventFilter(self, o, e):
        if self.isVisible() and e.type() in (e.Type.Move, e.Type.Resize, e.Type.Show):
            QTimer.singleShot(0, self._colocar)
        return False

    def poner(self, v, llega=False):
        """v = prueba_gratis.para_ver(); None o sin empezar: se va. llega=True: el anillo del aviso acaba de posarse aquí."""
        import i18n
        antes, self._v = self._v, None if v is None or v["codigo"] == "nunca" else dict(v)
        self._entra.stop()
        if self._v is None:
            if self.isVisible():
                self._animar(self._k, 0.0, 200, QEasingCurve.InCubic)
            return
        t = {"prueba": "Prueba gratis: %d %s" % (v["n"], v["que"]), "terminada": "Tu prueba gratis terminó",
             "reloj": "Prueba en pausa: corrige la fecha"}[v["codigo"]]
        self.setToolTip(i18n.traducir(t))
        self.setAccessibleName(i18n.traducir(t))
        parte = v["parte"] if v["codigo"] != "terminada" else 0.0
        self._corre.stop()
        if antes is None or not self.isVisible():
            self._parte = parte
            self._colocar()
            self.show()
            self.raise_()
            if llega:                                    # ya venía a su tamaño: solo se posa
                self._k = 1.0
                self._animar(1.0, 1.0, 420, QEasingCurve.OutCubic, medio=1.16)
            else:
                self._animar(0.3, 1.0, 420, QEasingCurve.OutBack)
        else:
            self._k = 1.0
            if abs(parte - self._parte) > 0.002:
                self._corre.setStartValue(self._parte)
                self._corre.setEndValue(parte)
                self._corre.start()
        self.update()

    def _animar(self, de, a, ms, curva, medio=None):
        self._entra.setKeyValues([(0.0, float(de)), (1.0, float(a))] if medio is None
                                 else [(0.0, float(de)), (0.35, float(medio)), (1.0, float(a))])
        self._entra.setEasingCurve(QEasingCurve(curva))
        self._entra.setDuration(ms)
        self._entra.start()

    def mouseReleaseEvent(self, e):
        if self.rect().contains(e.position().toPoint()):
            self.clic.emit()

    def paintEvent(self, e):
        v = self._v
        if self._k < 0.02:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        lado = px(60)
        p.translate(self.width() / 2.0, self.height() / 2.0)
        p.scale(self._k, self._k)
        p.setOpacity(min(1.0, self._k * 1.4))
        g = max(1.6, lado * 0.075)
        r = QRectF(-lado / 2.0 + g / 2, -lado / 2.0 + g / 2, lado - g, lado - g)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawEllipse(r)
        p.setBrush(Qt.NoBrush)
        viva = v is None or v["codigo"] == "prueba"
        oro = QColor("#8E9A9E" if not viva else "#E2B04F" if self._parte > 1.0 / 3 else "#F0803C")   # el último día, naranja
        gastado, paso, hueco = (1.0 - self._parte) * 3.0, 120.0, 20.0
        for i in range(3):
            ini = 90.0 - hueco / 2 - i * paso
            p.setPen(QPen(QColor(255, 255, 255, 34), g, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(r, int(ini * 16), int(-(paso - hueco) * 16))
            a = max(float(i), gastado) - i
            if a < 0.99:
                p.setPen(QPen(oro, g, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(r, int((ini - a * (paso - hueco)) * 16), int(-(1.0 - a) * (paso - hueco) * 16))
        if viva and v is not None:
            f = QFont(self.font())
            f.setPixelSize(max(9, int(lado * 0.40)))
            f.setWeight(QFont.Weight.Bold)
            p.setFont(f)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(r, Qt.AlignCenter, str(v["n"]))
        elif v is not None:
            t = lado * 0.42
            p.drawPixmap(QRectF(-t / 2, -t / 2, t, t), icono("llave" if v["codigo"] == "terminada" else "reloj", "#F2F6F7", t),
                         QRectF(0, 0, t * 4, t * 4))
        p.end()


class Interruptor(QCheckBox):
    """El interruptor verde de la maqueta (Ajustes): pista redonda con perilla blanca que se desliza."""

    def __init__(self, texto=""):
        super().__init__(texto)
        self.setCursor(Qt.PointingHandCursor)
        self._x = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._mover)
        self.toggled.connect(self._cambio)

    def _mover(self, v):
        self._x = float(v)
        self.update()

    def _cambio(self, on):
        if not self.isVisible():
            self._x = 1.0 if on else 0.0
            return
        self._anim.stop()
        self._anim.setStartValue(self._x)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def sizeHint(self):
        return QSize(px(90), px(50))

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(px(88)), float(px(46))
        y = (self.height() - h) / 2
        r = QRectF(self.width() - w - 1, y, w, h)
        t = self._x
        if t > 0.5:
            p.setPen(Qt.NoPen)
            p.setBrush(_degradado_verde(r))
        else:
            p.setPen(QPen(QColor(255, 255, 255, 60), 1))
            p.setBrush(QColor(255, 255, 255, 30))
        p.drawRoundedRect(r, h / 2, h / 2)
        d = h - px(10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF") if self.isEnabled() else QColor(TENUE))
        p.drawEllipse(QRectF(r.left() + px(5) + t * (w - d - px(10)), y + px(5), d, d))


BRILLO_CICLO = 6.0               # (1.6.0) cada cuanto pasa una luz por el titulo y sus adornos, en segundos


def brillo_fase():
    """Segundos dentro del ciclo de la luz: cruza el adorno izquierdo (0,0-0,6), el oro del titulo (0,5-1,7) y el
    adorno derecho (1,6-2,2); el resto del ciclo, quieto. Todas las piezas usan el mismo reloj: van juntas."""
    return time.monotonic() % BRILLO_CICLO


def quieto():
    """(15-dic, mejora 1166) «Menos movimiento» (Ajustes, Windows o TRAILER_QUIETO), también para las piezas de widgets:
    hasta ahora solo lo miraba el QML y la gota de las pestañas, el fundido de páginas y las luces seguían animando."""
    try:
        import barra_qml
        return bool(barra_qml.movimiento_reducido())
    except Exception:
        return False


def _mejora(n):
    """El interruptor de una mejora (nucleo/mejoras.py); si no se puede leer, la mejora va encendida."""
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _color_velo(a=1.0):
    """(15-dic, mejora 1128) El velo de los popups de widgets, del negro neutro de hoy (el mismo de Popup.qml: negro al
    62 %); antes era el verdoso de la época vieja, (2, 10, 12) al 65 %."""
    if _mejora(1128):
        return QColor(0, 0, 0, int(158 * a))
    return QColor(2, 10, 12, int(165 * a))


def ms_hasta_luz(desde, hasta):
    """(15-dic, mejora 1191, MEDIDO con medir_fluidez.py y TRAILER_MEDIR_DESPERTARES=1: Titulo y los dos Adorno
    despertaban la ventana 185 veces por segundo en el Inicio, aunque solo pintan mientras pasa la luz, 2,2 s de cada 6)
    Cada cuánto debe saltar el reloj de una pieza con luz: dentro de su tramo [desde, hasta] de brillo_fase(), a
    CUADRO_MS como siempre; fuera, duerme hasta poco antes de que vuelva la luz (el reloj grueso de Qt puede llegar un
    5 % tarde: despierta al 94 % de la espera y se vuelve a calcular). None con «menos movimiento»: la luz no pasa."""
    if quieto():
        return None
    f = brillo_fase()
    if desde <= f <= hasta:
        return CUADRO_MS
    return max(CUADRO_MS, int(((desde - f) % BRILLO_CICLO) * 940) - 50)


def poner_reloj(pieza, ms):
    """El reloj de la pieza (_reloj) a ms, o parado con None; corre solo si la pieza se ve (reloj_a_la_vista)."""
    r = pieza._reloj
    if ms is None:
        r.stop()
        return
    if r.interval() != ms:
        r.setInterval(ms)                    # (si corría, Qt lo vuelve a arrancar con el intervalo nuevo)
    if not r.isActive() and pieza.isVisible():
        r.start()


def _suave(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def llegando(p, w, sube=16):
    """(24-dic, mejora 2930) La pieza `w` está llegando (`w._llega`, 0 → 1, lo mueve animacion.Llegada): aclara el pincel y lo
    baja lo que le falta. Devuelve la opacidad con que toca pintar (1 = ya está en su sitio). Sin QGraphicsOpacityEffect:
    cuesta lo mismo que pintarla quieta."""
    k = w._llega
    if k >= 1.0:
        return 1.0
    a = 1.0 - (1.0 - k) ** 3
    p.setOpacity(a)
    p.translate(0, px(sube) * (1.0 - k) ** 4)
    return a


class Renglon(QLabel):
    """(24-dic, la persona: «sigue puliendo la interfaz y sus animaciones») El renglón de debajo del título: al cambiar de frase, la
    de antes se apaga y luego sube la nueva, como el título grande (antes cambiaba en seco). Si solo cambia un número, cambia en su
    sitio. Se usa con decir(texto, vestir): `vestir` pone su estilo, que también cambia el color."""
    CRUCE_MS, SALE = 250, 0.36

    def __init__(self, texto="", parent=None, **k):
        super().__init__(texto, parent, **k)
        self._antes = self._ahora = None
        self._va = 1.0
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=self.CRUCE_MS)
        self._anim.valueChanged.connect(lambda v: (setattr(self, "_va", float(v)), self.update()))
        self._anim.finished.connect(self._fin)

    def _fin(self):
        self._va, self._antes, self._ahora = 1.0, None, None
        self.update()

    def decir(self, texto, vestir=None):
        sin = lambda t: re.sub(r"[\d.,]+", "0", t)
        cambia = self.isVisible() and not quieto() and sin(self.text()) != sin(texto or "") and self.width() > 0
        viejo = None
        if cambia:                                       # lo que se ve ahora mismo, aunque esté a medio cambiar
            viejo = self.grab()
        self._anim.stop()
        self._va = 1.0
        self.setText(texto)
        if vestir is not None:
            vestir()
        if cambia:
            padre = self.parentWidget()
            if padre is not None and padre.layout() is not None:
                padre.layout().activate()                # la nueva, con su ancho ya acomodado
            self._antes, self._ahora = viejo, self.grab()
            self._va = 0.0
            self._anim.start()

    def paintEvent(self, e):
        if self._va >= 1.0:
            return super().paintEvent(e)
        p = QPainter(self)
        if self._va < self.SALE:
            pm, f, dy = self._antes, 1.0 - self._va / self.SALE, 0.0
        else:
            k = (self._va - self.SALE) / (1.0 - self.SALE)
            pm, f, dy = self._ahora, k, px(9) * (1.0 - k) ** 3
        if pm is not None and not pm.isNull():
            an, al = pm.width() / pm.devicePixelRatio(), pm.height() / pm.devicePixelRatio()
            p.setOpacity(max(0.0, min(1.0, f)))
            p.drawPixmap(QPointF((self.width() - an) / 2.0, (self.height() - al) / 2.0 + dy), pm)
        p.end()


@reloj_a_la_vista
class Titulo(QWidget):
    """«Un clic y listo» como en la maqueta: blanco, y «listo» con un degradado dorado. setText acepta el
    <span ...>texto</span> de antes: lo de adentro va en oro. (1.6.0) Vivo: una luz cruza el oro cada pocos segundos
    y los puntos de «Trabajando…» laten uno tras otro."""
    LUZ = (0.5, 1.7)
    _llega = 1.0                                     # (24-dic, mejora 2930) llegando()
    vecinos = ()                                     # (24-dic, mejora 2936) los adornos: se recogen y salen con el texto
    _sigue, _cruce, _va = None, None, 1.0            # el texto que espera, su animación y por dónde va (0..1)
    CRUCE_MS, SALE = 260, 0.34                       # el de antes se va en el primer tercio; ahí cambia y entra el nuevo

    def __init__(self, texto="", parent=None, tam=100):
        super().__init__(parent)
        self.tam = tam
        self._texto, self._partes = "", [("", False)]
        self._pintado_luz = False
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self._reloj = QTimer(self, interval=CUADRO_MS)
        self._reloj.timeout.connect(self._tic)
        self.setText(texto)

    def text(self):
        return self._texto

    def setText(self, texto):
        """(24-dic, mejora 2936, VISTO cuadro a cuadro: de «¡Listo!» a «Un clic y listo» el texto nuevo salía un cuadro en
        chiquito, metido en el ancho del viejo, y luego saltaba) a la vista, el de antes se va, el ancho cambia sin nada escrito y
        el nuevo entra. text() ya dice el nuevo. ya() lo termina de una vez."""
        nuevo = texto or ""
        cambia = nuevo != self._texto
        self._texto = nuevo
        if cambia and self._llega >= 1.0 and self.isVisible() and not quieto() and _mejora(2936):
            self._sigue = nuevo
            if self._cruce is None:
                self._cruce = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=self.CRUCE_MS)
                self._cruce.valueChanged.connect(self._paso_cruce)
                self._cruce.finished.connect(self.ya)
            if self._cruce.state() != QVariantAnimation.State.Running:
                self._cruce.start()
            elif self._va > self.SALE:               # otro cambio cuando este ya entraba: se va desde donde está
                self._cruce.setCurrentTime(int(self.CRUCE_MS * self.SALE * max(0.0, 1.0 - self._claridad())))
            return
        self._sigue = nuevo
        self.ya()

    def _claridad(self):
        """Cuánto se ve el texto a mitad del cruce."""
        if self._va < self.SALE:
            return (1.0 - self._va / self.SALE) ** 2
        return 1.0 - (1.0 - (self._va - self.SALE) / (1.0 - self.SALE)) ** 3

    def _paso_cruce(self, v):
        self._va = float(v)
        if self._va >= self.SALE and self._sigue is not None:
            self._vestir()
        lejos = abs(self._va - self.SALE) / (self.SALE if self._va < self.SALE else 1.0 - self.SALE)
        for a in self.vecinos:                       # las líneas doradas se recogen y vuelven a salir del texto
            a._llega = max(0.0, min(1.0, lejos))
            a.update()
        self.update()

    def _vestir(self):
        """Pone el texto que espera, con su ancho ya acomodado (antes el primer cuadro salía con el ancho del otro)."""
        self._sigue = None
        m = re.match(r"^(.*?)<span[^>]*>(.*?)</span>(.*)$", self._texto, re.S)
        self._partes = [(m.group(1), False), (m.group(2), True), (m.group(3), False)] if m else [(self._texto, False)]
        self.updateGeometry()
        padre = self.parentWidget()
        if padre is not None and padre.layout() is not None and self.isVisible():
            padre.layout().activate()
        self.update()
        self._ajustar_reloj()

    def ya(self):
        """El cambio de texto, terminado."""
        if self._cruce is not None and self._cruce.state() == QVariantAnimation.State.Running:
            self._cruce.stop()
        if self._va < 1.0:
            for a in self.vecinos:
                a._llega = 1.0
                a.update()
        self._va = 1.0
        if self._sigue is not None:
            self._vestir()
        self.update()

    def _puntos(self):
        return len(self._partes) == 1 and self._partes[0][0].endswith("…")      # (lo que se ve, no lo que espera)

    def _ajustar_reloj(self):
        """(15-dic, mejora 1191) Los puntos de «Trabajando…» laten siempre (informan); la luz del oro solo despierta
        al reloj mientras pasa (ms_hasta_luz); sin oro ni puntos, nada que animar."""
        if self._puntos():
            poner_reloj(self, CUADRO_MS)
        elif any(oro for _, oro in self._partes):
            poner_reloj(self, ms_hasta_luz(*self.LUZ))
        else:
            poner_reloj(self, None)

    def _al_mostrarse(self):
        self._reloj.setInterval(CUADRO_MS)          # el primer salto vuelve a calcular cuánto dormir

    def _tic(self):
        if not self.isVisible() or self.window().isMinimized():
            return
        f = brillo_fase()
        luz = self.LUZ[0] <= f <= self.LUZ[1] and any(oro for _, oro in self._partes) and not quieto()
        if luz or self._pintado_luz or self._puntos():
            self._pintado_luz = luz
            self.update()
        self._ajustar_reloj()

    def _fuente(self):
        f = QFont(self.font())
        f.setPixelSize(px(self.tam))
        f.setWeight(QFont.Bold)
        return f

    def sizeHint(self):
        fm = QFontMetricsF(self._fuente())
        return QSize(int(fm.horizontalAdvance("".join(t for t, _ in self._partes))) + 24, int(fm.height() * 1.12))

    def minimumSizeHint(self):
        return QSize(80, self.sizeHint().height())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if llegando(p, self) <= 0.0:
            return
        if self._va < 1.0:                           # (mejora 2936) cambiando de texto: sube al irse, entra desde abajo
            k = self._claridad()
            p.setOpacity(k)
            p.translate(0, -px(12) * (1.0 - k) if self._va < self.SALE else px(14) * (1.0 - k))
        f = self._fuente()
        fm = QFontMetricsF(f)
        partes = self._partes
        puntos = self._puntos()
        if puntos:                                   # «Trabajando» + tres puntos que laten
            partes = [(self._partes[0][0][:-1], False)]
        total = fm.horizontalAdvance("".join(t for t, _ in self._partes))
        esc = min(1.0, (self.width() - 8) / max(1.0, total))
        x = (self.width() - total * esc) / 2.0
        base = (self.height() + fm.ascent() * esc - fm.descent() * esc) / 2.0
        p.translate(x, base)
        p.scale(esc, esc)
        cx = 0.0
        fase = brillo_fase()
        for txt, oro in partes:
            if not txt:
                continue
            camino = QPainterPath()
            camino.addText(cx, 0, f, txt)
            if oro:
                caja = camino.boundingRect()
                g = QLinearGradient(0, caja.top(), 0, caja.bottom())
                g.setColorAt(0.0, QColor("#FBE7B0"))
                g.setColorAt(0.5, QColor("#E7B85A"))
                g.setColorAt(1.0, QColor("#B98935"))
                p.fillPath(camino, g)
                u = (fase - self.LUZ[0]) / (self.LUZ[1] - self.LUZ[0])
                if 0.0 < u < 1.0 and not quieto() and _mejora(1030):
                    # (15-dic, mejora 1030, la persona: «no me gusta ese barrido de luz») el oro RESPIRA en su sitio: se
                    # aclara parejo y vuelve (sin nada que lo cruce)
                    p.fillPath(camino, QColor(255, 244, 214, int(105 * math.sin(math.pi * _suave(u)))))
                elif 0.0 < u < 1.0 and not quieto():   # la luz que cruza el oro, en diagonal
                    u = _suave(u)
                    bw = caja.height() * 0.55
                    xc = caja.left() - bw + (caja.width() + 2 * bw) * u
                    yc = caja.center().y()
                    luz = QLinearGradient(QPointF(xc - bw, yc - bw * 0.35), QPointF(xc + bw, yc + bw * 0.35))
                    luz.setColorAt(0.0, QColor(255, 248, 225, 0))
                    luz.setColorAt(0.5, QColor(255, 250, 232, 215))
                    luz.setColorAt(1.0, QColor(255, 248, 225, 0))
                    p.fillPath(camino, luz)
            else:
                p.fillPath(camino, QColor("#FFFFFF"))
            cx += fm.horizontalAdvance(txt)
        if puntos:
            ancho = fm.horizontalAdvance("…") / 3.0
            t = time.monotonic()
            for i in range(3):
                a = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(t * 4.2 - i * 0.9))
                c = QColor("#FFFFFF")
                c.setAlphaF(a)
                camino = QPainterPath()
                camino.addText(cx + i * ancho, 0, f, ".")
                p.fillPath(camino, c)


@reloj_a_la_vista
class Adorno(QWidget):
    """Linea dorada con un rombo, a los lados del titulo (como en la maqueta). (1.6.0) Una luz la recorre hacia la
    derecha y el rombo destella al pasar (el mismo reloj que la luz del titulo)."""
    _llega = 1.0                                     # (24-dic, mejora 2930) sale del título hacia afuera

    def __init__(self, lado="izq", parent=None):
        super().__init__(parent)
        self.lado = lado
        self.ventana = (0.0, 0.6) if lado == "izq" else (1.6, 2.2)
        self._pintado_luz = False
        self.reescalar()
        self._reloj = QTimer(self, interval=CUADRO_MS)
        self._reloj.timeout.connect(self._tic)

    def reescalar(self):
        self.setFixedSize(px(270), px(20) + px(24))

    def _al_mostrarse(self):
        self._reloj.setInterval(CUADRO_MS)          # (mejora 1191) el primer salto vuelve a calcular cuánto dormir

    def _tic(self):
        if not self.isVisible() or self.window().isMinimized():
            return
        f = brillo_fase()
        luz = self.ventana[0] <= f <= self.ventana[1] and not quieto()
        if luz or self._pintado_luz:
            self._pintado_luz = luz
            self.update()
        poner_reloj(self, ms_hasta_luz(*self.ventana))   # (15-dic, mejora 1191) fuera de su luz, duerme

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, y = float(self.width()), self.height() / 2.0
        if self._llega < 1.0:                        # (mejora 2930) la línea se dibuja desde el título
            if self._llega <= 0.0:
                return
            k = 1.0 - (1.0 - self._llega) ** 4
            p.setOpacity(k)
            p.setClipRect(QRectF(w * (1.0 - k) if self.lado == "izq" else 0.0, 0.0, w * k, float(self.height())))
        g = QLinearGradient(0, 0, w, 0)
        c0, c1 = QColor(ORO), QColor(ORO)
        c0.setAlpha(0)
        c1.setAlpha(230)
        g.setColorAt(0.0, c0 if self.lado == "izq" else c1)
        g.setColorAt(1.0, c1 if self.lado == "izq" else c0)
        p.setPen(QPen(g, max(1.0, px(3))))
        p.drawLine(QPointF(0, y), QPointF(w, y))
        x = w * 0.52
        d = px(9)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#F3CF7A"))
        rombo = QPainterPath()
        rombo.moveTo(x, y - d)
        rombo.lineTo(x + d * 0.7, y)
        rombo.lineTo(x, y + d)
        rombo.lineTo(x - d * 0.7, y)
        rombo.closeSubpath()
        p.drawPath(rombo)
        u = (brillo_fase() - self.ventana[0]) / (self.ventana[1] - self.ventana[0])
        if not 0.0 < u < 1.0 or quieto():
            return
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        if _mejora(1030):
            # (15-dic, mejora 1030) sin luz que corra por la línea: el rombo se enciende suave en su sitio y se apaga
            k = math.sin(math.pi * _suave(u))
            halo = QRadialGradient(QPointF(x, y), px(22))
            halo.setColorAt(0.0, QColor(255, 236, 190, int(200 * k)))
            halo.setColorAt(0.35, QColor(240, 190, 90, int(90 * k)))
            halo.setColorAt(1.0, QColor(240, 190, 90, 0))
            p.setBrush(halo)
            p.drawEllipse(QPointF(x, y), px(22), px(22))
            return
        lx = w * u                                       # la luz que corre por la linea
        luz = QRadialGradient(QPointF(lx, y), px(26))
        luz.setColorAt(0.0, QColor(255, 236, 190, 230))
        luz.setColorAt(0.3, QColor(240, 190, 90, 120))
        luz.setColorAt(1.0, QColor(240, 190, 90, 0))
        p.setBrush(luz)
        p.drawEllipse(QPointF(lx, y), px(26), px(26))
        brillo = max(0.0, 1.0 - abs(lx - x) / (w * 0.16))  # el rombo destella cuando pasa la luz
        if brillo > 0:
            largo = d * (1.4 + 2.6 * brillo)
            for dx, dy in ((1, 0), (0, 1)):
                rayo = QLinearGradient(QPointF(x - dx * largo, y - dy * largo), QPointF(x + dx * largo, y + dy * largo))
                rayo.setColorAt(0.0, QColor(255, 240, 200, 0))
                rayo.setColorAt(0.5, QColor(255, 246, 220, int(240 * brillo)))
                rayo.setColorAt(1.0, QColor(255, 240, 200, 0))
                p.setPen(QPen(rayo, max(1.0, px(3))))
                p.drawLine(QPointF(x - dx * largo, y - dy * largo), QPointF(x + dx * largo, y + dy * largo))


class _Emblema(QWidget):
    """El circulo con aro dorado del popup: aviso (triangulo ambar), pregunta, info o error."""
    COLOR = {"aviso": AMBAR, "pregunta": ORO, "info": ESMERALDA, "error": ROJO}

    def __init__(self, tipo, parent=None):
        super().__init__(parent)
        self.tipo = tipo if tipo in self.COLOR else "info"
        self.isla = False                       # (25-dic) lo pone Popup: sin aro ni luz, un círculo gris y su signo
        self.setFixedSize(px(150), px(150))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.isla:
            return self._en_isla(p)
        t = time.time()
        late = 0.5 + 0.5 * math.sin(t * 2.6)                  # vivo: el fondo late y una luz recorre el aro
        r = QRectF(self.rect()).adjusted(px(9), px(9), -px(9), -px(9))
        col = QColor(self.COLOR[self.tipo])
        halo = QRadialGradient(r.center(), r.width() / 2.0)
        fondo = QColor(col)
        fondo.setAlpha(34 + int(50 * late))
        halo.setColorAt(0.0, fondo)
        halo.setColorAt(1.0, QColor(6, 20, 20, 235))
        aro = QLinearGradient(r.topLeft(), r.bottomRight())
        aro.setColorAt(0.0, QColor("#F6E3B4"))
        aro.setColorAt(0.5, QColor("#C9963A"))
        aro.setColorAt(1.0, QColor("#F1CB7A"))
        p.setPen(QPen(aro, max(1.5, px(4))))
        p.setBrush(halo)
        p.drawEllipse(r)
        luz = QColor(255, 244, 214, 235)
        p.setPen(QPen(luz, max(2.0, px(5)), Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(r, int(-(t * 110.0 % 360.0) * 16), 46 * 16)
        c, s = r.center(), r.width()
        k = 1.0 + 0.05 * late                                  # el simbolo respira
        p.translate(c)
        p.scale(k, k)
        p.translate(-c)
        p.setPen(QPen(col, max(2.0, px(7)), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        f = QFont(self.font())
        f.setWeight(QFont.Bold)
        if self.tipo == "aviso":
            t = QPainterPath()
            t.moveTo(c.x(), c.y() - s * 0.24)
            t.lineTo(c.x() + s * 0.26, c.y() + s * 0.19)
            t.lineTo(c.x() - s * 0.26, c.y() + s * 0.19)
            t.closeSubpath()
            p.drawPath(t)
            p.drawLine(QPointF(c.x(), c.y() - s * 0.08), QPointF(c.x(), c.y() + s * 0.04))
            p.drawPoint(QPointF(c.x(), c.y() + s * 0.12))
        elif self.tipo == "error":
            d = s * 0.15
            p.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
            p.drawLine(QPointF(c.x() + d, c.y() - d), QPointF(c.x() - d, c.y() + d))
        else:
            f.setPixelSize(int(s * 0.56))
            p.setFont(f)
            p.setPen(col)
            p.drawText(r, Qt.AlignCenter, "?" if self.tipo == "pregunta" else "i")

    def _en_isla(self, p):
        """(25-dic, estilo «Isla») = el emblema de Popup.qml: un círculo gris liso y el signo; el color, solo si algo va mal."""
        r = QRectF(self.rect()).adjusted(px(9), px(9), -px(9), -px(9))
        c, s = r.center(), r.width()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#1E1E21"))
        p.drawEllipse(r)
        col = QColor({"aviso": "#F2B84B", "error": "#FF7A7F"}.get(self.tipo, "#FFFFFF"))
        p.setPen(QPen(col, max(1.6, px(6)), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        if self.tipo == "aviso":
            p.drawLine(QPointF(c.x(), c.y() - s * 0.19), QPointF(c.x(), c.y() + s * 0.05))
            p.drawPoint(QPointF(c.x(), c.y() + s * 0.19))
        elif self.tipo == "error":
            d = s * 0.13
            p.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
            p.drawLine(QPointF(c.x() + d, c.y() - d), QPointF(c.x() - d, c.y() + d))
        else:
            f = QFont(self.font())
            f.setPixelSize(int(s * 0.46))
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            p.drawText(r, Qt.AlignCenter, "?" if self.tipo == "pregunta" else "i")


class _Destello(QWidget):
    """Un brillo que cruza el boton principal del popup cada 3 s (encima del boton, sin estorbar los clics)."""

    def __init__(self, boton):
        super().__init__(boton)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(boton.rect())
        self.show()

    def paintEvent(self, _):
        u = (time.time() % 3.0) / 0.9
        if u >= 1.0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        camino = QPainterPath()
        camino.addRoundedRect(r, r.height() / 2.0, r.height() / 2.0)
        p.setClipPath(camino)
        x = r.left() - r.width() * 0.3 + r.width() * 1.6 * u
        luz = QLinearGradient(QPointF(x - r.width() * 0.2, 0), QPointF(x + r.width() * 0.2, 0))
        luz.setColorAt(0.0, QColor(255, 255, 255, 0))
        luz.setColorAt(0.5, QColor(255, 255, 255, 80))
        luz.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(r, luz)


def tapar_quick(ventana, menos=None):
    """(1.7) Las piezas en QML (barra_qml, QQuickWidget transparente) se pintan encima de todo: mientras hay un popup
    o una hoja encima, se esconden. Devuelve las escondidas (para destapar_quick)."""
    if "PySide6.QtQuickWidgets" not in sys.modules or ventana is None:
        return []
    from PySide6.QtQuickWidgets import QQuickWidget
    # (24-dic, VISTO por dos revisores: un aviso que sale mientras se arrastra una carpeta escondía «Suelta aquí» y al cerrarse la
    # volvía a enseñar, ya sin arrastre: tapaba la ventana entera y no llegaba ningún clic) la de paso se va sola: no se guarda
    out = [q for q in ventana.findChildren(QQuickWidget) if q.isVisible() and q is not menos and not getattr(q, "_de_paso", False)]
    guarda = _mejora(2831)
    for q in out:
        # (23-dic, mejora 2831, VISTO cuadro a cuadro: al abrir y al cerrar un aviso el título del Inicio bajaba y volvía a
        # subir, porque la barra escondida soltaba su sitio) escondida, lo guarda; al volver queda como estaba
        pol = q.sizePolicy()
        if guarda and not pol.retainSizeWhenHidden():
            pol.setRetainSizeWhenHidden(True)
            q.setSizePolicy(pol)
            q._guarda_sitio = True
        q.hide()
    return out


def pausar_debajo(ventana):
    """(7-dic, VISTO en el registro de la persona: 9 trabones de 1-3 s con el aviso «El armado quedó a medias» abierto
    horas) Un aviso QML tapa TODA la ventana con su foto fija: lo animado de abajo (los relojes a 60 c/s de cada pieza y
    los videos del astrolabio y del cielo) no se ve, y seguia pintando y decodificando. Se detiene y vuelve igual al
    cerrarlo (las animaciones van por tiempo con el paso acotado: no saltan). Devuelve lo detenido (para seguir_debajo)."""
    relojes, pelis = [], []
    if ventana is None:
        return relojes, pelis
    try:
        hijos = ventana.findChildren(QWidget)
    except RuntimeError:
        return relojes, pelis
    for w in hijos:
        r = getattr(w, "_reloj", None)
        if isinstance(r, QTimer) and r.isActive():
            r.stop()
            relojes.append(r)
        p = getattr(w, "_peli", None)
        if p is not None and hasattr(p, "pausar") and hasattr(p, "en_pausa"):
            try:
                if not p.en_pausa():
                    p.pausar(True)
                    pelis.append(p)
            except Exception:
                pass
    return relojes, pelis


def seguir_debajo(detenido):
    relojes, pelis = detenido or ([], [])
    for r in relojes:
        try:
            r.start()
        except RuntimeError:                            # ya borrado
            pass
    for p in pelis:
        try:
            p.pausar(False)
        except Exception:
            pass


def destapar_quick(escondidas):
    for q in escondidas or []:
        try:
            q.show()
            if getattr(q, "_guarda_sitio", False):      # (mejora 2831)
                q._guarda_sitio = False
                pol = q.sizePolicy()
                pol.setRetainSizeWhenHidden(False)
                q.setSizePolicy(pol)
        except RuntimeError:                            # ya borrada
            pass


# ---------------------------------------------------------------------------------------------- (25-dic) el estilo «Isla»
# Los avisos de widgets (los que llevan una pieza propia: canciones, intros, el registro…) con la misma pieza negra, lisa y de esquinas
# de curva continua que los de QML (qml/Popup.qml con isla), sobre lo de atrás en claro. Con el estilo de siempre nada de esto corre.
ISLA_VELO = (237, 237, 241, 189)                # = el velo de Popup.qml con Isla
_HOJA_A_ISLA = (("rgba(226,176,79,", "rgba(255,255,255,"), ("rgba(217,177,92,", "rgba(255,255,255,"),
                ("rgba(34,196,126,", "rgba(255,255,255,"), ("rgba(124,245,192,", "rgba(255,255,255,"),
                ("#E2B04F", "#FFFFFF"), ("#F3D9A0", "#FFFFFF"), ("#22C47E", "#FFFFFF"), ("#7CF5C0", "#FFFFFF"), ("#3EE09A", "#E6E6EA"),
                ("#04150D", "#000000"), ("#9DB0B6", "#A9A9B0"), ("#7E8E93", "#7C7C84"), ("#EAF2EF", "#FFFFFF"), ("#F4F8F6", "#FFFFFF"))


def con_isla(w):
    """¿Tiene puesto el estilo «Isla» la ventana de este widget? (trailer_xv._isla_puesta) Lo que va dentro de un aviso pregunta a SU
    aviso: con él abierto la pieza de Isla está escondida (tapar_quick)."""
    x = w
    while x is not None:
        if isinstance(x, Popup):
            return x.isla
        x = x.parentWidget()
    try:
        f = getattr(w.window(), "_isla_puesta", None) if w is not None else None
        return bool(f is not None and f())
    except Exception:
        return False


def hoja_isla(hoja):
    """Una hoja de estilo de las de siempre, sin su oro ni su verde."""
    for de, a in _HOJA_A_ISLA:
        hoja = hoja.replace(de, a)
    return hoja


def _trazo_isla(r, radio):
    """El contorno de la pieza, como el de isla_forma.frag: la esquina es una curva continua y una pastilla queda redonda de verdad."""
    s = min(r.width(), r.height()) / 2.0
    radio = min(radio, s)
    f = max(0.0, min(1.0, (s - radio) / max(1.0, s * 0.30)))
    q = min(radio * (1.0 + 0.12 * f), s)
    c = q * (1.0 - (0.5523 + 0.1117 * f))        # cuánto se aparta de la esquina cada tirador
    x0, y0, x1, y1 = r.left(), r.top(), r.right(), r.bottom()
    p = QPainterPath(QPointF(x0 + q, y0))
    p.lineTo(x1 - q, y0)
    p.cubicTo(x1 - c, y0, x1, y0 + c, x1, y0 + q)
    p.lineTo(x1, y1 - q)
    p.cubicTo(x1, y1 - c, x1 - c, y1, x1 - q, y1)
    p.lineTo(x0 + q, y1)
    p.cubicTo(x0 + c, y1, x0, y1 - c, x0, y1 - q)
    p.lineTo(x0, y0 + q)
    p.cubicTo(x0, y0 + c, x0 + c, y0, x0 + q, y0)
    p.closeSubpath()
    return p


def _sombra_isla(w, h, radio, sombra, fuerza=0.30):
    """La sombra de la pieza, con la cuenta de isla_forma.frag, en chico (1/8: al pintarla se estira, y es suave de por sí).
    Devuelve (la foto, cuánto se sale de la pieza por cada lado)."""
    aire = sombra * 1.7
    an, al = w + 2 * aire, h + 2 * aire
    im = QImage(max(1, int(round(an / 8.0))), max(1, int(round(al / 8.0))), QImage.Format_ARGB32_Premultiplied)
    im.fill(0)
    p = QPainter(im)
    p.setRenderHint(QPainter.Antialiasing)
    p.setCompositionMode(QPainter.CompositionMode_Source)
    p.setPen(Qt.NoPen)
    p.scale(im.width() / an, im.height() / al)
    base, n = QRectF(aire, aire + sombra * 0.30, w, h), 36
    for i in range(n + 1):                       # de fuera a dentro, cada contorno con su fuerza
        d = sombra * (1.4 - 1.56 * i / n)
        a = fuerza * math.exp(-((max(0.0, d + sombra * 0.16) / (sombra * 0.40)) ** 1.12))
        p.setBrush(QColor(0, 0, 0, int(round(255 * a))))
        p.drawPath(_trazo_isla(base.adjusted(-d, -d, d, d), radio + d))
    p.end()
    return QPixmap.fromImage(im), aire


def _hoja_aviso_isla():
    return ("QFrame#popup { background: transparent; border: none; }"
            "QLabel { background: transparent; border: none; }"
            "QLabel#pt { color: #FFFFFF; font-size: %dpx; font-weight: 600; }"
            "QLabel#px { color: #A9A9B0; font-size: %dpx; }"
            "QPushButton { border-radius: %dpx; padding: 0 %dpx; min-height: %dpx; font-size: %dpx; font-weight: 600; "
            "color: #FFFFFF; background: #1E1E21; border: %dpx solid #1E1E21; }"
            "QPushButton:hover { background: #2A2A2E; border-color: #2A2A2E; }"
            "QPushButton:focus { border-color: #8E8E95; }"
            "QPushButton#si { background: #FFFFFF; color: #000000; border-color: #FFFFFF; }"
            "QPushButton#si:hover { background: #E6E6EA; border-color: #E6E6EA; }"
            % (px(58), px(34), px(88) // 2, px(54), px(88), px(34), max(1, px(2))))       # (un radio de más de medio alto y Qt los deja cuadrados)


def menu_isla(m, donde):
    """(25-dic) El menú del logo (y sus submenús) con el estilo «Isla»: negro, liso, de esquinas suaves y letra blanca; lo que se
    enciende y se apaga lleva un punto blanco o gris. Devuelve dónde sale (`donde`)."""
    from PySide6.QtWidgets import QMenu
    for x in [m] + m.findChildren(QMenu):
        x.setWindowFlags(x.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        x.setAttribute(Qt.WA_TranslucentBackground)
        x.setStyleSheet(
            "QMenu { background: #000000; border: none; border-radius: 24px; padding: 14px 12px; }"
            "QMenu::item { color: #FFFFFF; background: transparent; padding: 9px 40px 9px 18px; border-radius: 12px; font-size: 14px; }"
            "QMenu::item:selected { background: #26262A; }"
            "QMenu::item:disabled { color: #6E6E75; }"
            "QMenu::separator { height: 1px; background: #26262A; margin: 8px 16px; }"
            "QMenu::indicator { width: 8px; height: 8px; border-radius: 4px; background: #3A3A3F; subcontrol-position: center right; right: 16px; }"
            "QMenu::indicator:checked { background: #FFFFFF; }")
    return donde


class Popup(QWidget):
    """(1.6.1, la persona: «las ventanitas se ven muy viejas, hazlas pop up emergentes»; diseño de Higgsfield,
    docs/capturas/propuesta_popup_1.png) Popup DENTRO de la ventana, en vez de los cuadros del sistema: lo de atras
    queda borroso y oscuro; al centro, una tarjeta de vidrio con filo dorado, el emblema, el titulo, el texto y los
    botones en pastilla (verde el principal). Enter = principal, Esc = el de cancelar. Se usa con preguntar()."""

    def __init__(self, ventana, titulo, texto, botones, tipo="info", primario=0, escape=None, contenido=None,
                 compacto=False, lleno=False):
        super().__init__(ventana)
        self.elegido = len(botones) - 1 if escape is None else escape
        self._escape, self._primario = self.elegido, primario
        self._bucle = None
        self.setFocusPolicy(Qt.StrongFocus)
        self._foto = self._fondo = self._retrato = None
        self.isla = con_isla(ventana)               # (25-dic) el estilo «Isla» de la ventana
        self._sombra = self._entera = None
        try:                                        # lo de atras, borroso (achicar y agrandar: barato)
            foto = ventana.grab()
            chica = foto.scaled(max(1, foto.width() // 12), max(1, foto.height() // 12), Qt.IgnoreAspectRatio,
                                Qt.SmoothTransformation)
            fondo = chica.scaled(foto.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            p = QPainter(fondo)                     # (1.9.0) el velo oscuro ya puesto (antes, en cada cuadro)
            p.fillRect(fondo.rect(), QColor(*ISLA_VELO) if self.isla else _color_velo())
            p.end()
            self._foto, self._fondo = foto, fondo
            # (1.9.0, medido: abierto se repintaba 70-116 veces por segundo con todo lo de abajo) pinta su rectangulo
            # entero (la ventana nitida y encima la borrosa): el cielo y las paginas de abajo ya no se repintan
            self.setAttribute(Qt.WA_OpaquePaintEvent)
        except Exception:
            pass
        self._tapados = tapar_quick(ventana)        # (1.7) la barra en QML no se ve encima del popup
        self.setGeometry(ventana.rect())
        fuera = QVBoxLayout(self)
        fuera.addStretch(1)
        fila = QHBoxLayout()
        fila.addStretch(1)
        self.tarjeta = QFrame(objectName="popup")
        self.tarjeta.setMaximumWidth(px(1180))
        self.tarjeta.setMinimumWidth(min(px(820), max(280, ventana.width() - 48)))
        fila.addWidget(self.tarjeta)
        fila.addStretch(1)
        fuera.addLayout(fila)
        fuera.addStretch(1)
        self.tarjeta.setStyleSheet(
            # (1.9.42) negro y dorado, como el popup de QML y el resto (antes verde azulado)
            "QFrame#popup { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(30,29,27,250), "
            "stop:0.5 rgba(19,19,20,251), stop:1 rgba(12,12,13,252)); border: %dpx solid #D9B15C; border-radius: %dpx; }"
            "QLabel { background: transparent; border: none; }"
            "QLabel#pt { color: #FFFFFF; font-size: %dpx; font-weight: 800; }"
            "QLabel#px { color: #B9C6C9; font-size: %dpx; }"
            "QPushButton { border-radius: %dpx; padding: 0 %dpx; min-height: %dpx; font-size: %dpx; font-weight: 600; "
            "color: #FFFFFF; background: rgba(255,255,255,0.04); border: %dpx solid rgba(217,177,92,0.75); }"
            "QPushButton:hover { background: rgba(217,177,92,0.16); border-color: #F1CB7A; }"
            "QPushButton:focus { border-color: #F6E3B4; }"
            "QPushButton#si { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #FFFFFF, stop:1 #DDE2E4); color: #0B0F10; "
            "border: %dpx solid rgba(255,255,255,0.28); font-weight: 800; }"
            "QPushButton#si:hover { background: #FFFFFF; color: #000000; }"
            % (max(1, px(3)), px(64), px(66), px(34), px(46), px(54), px(92), px(34), max(1, px(2)), max(1, px(2))))
        if self.isla:
            self.tarjeta.setStyleSheet(_hoja_aviso_isla())
        v = QVBoxLayout(self.tarjeta)
        v.setContentsMargins(px(70), px(50), px(70), px(58))
        v.setSpacing(px(20))
        self.emblema = _Emblema(tipo, self.tarjeta)
        self.emblema.isla = self.isla
        if lleno:                                   # (1.9.42, la vista «Cine» de una plantilla) la pieza llena la
            self.emblema.hide()                     # tarjeta: solo queda el filo dorado
            v.setContentsMargins(max(1, px(3)), max(1, px(3)), max(1, px(3)), max(1, px(3)))
            v.setSpacing(0)
            self.tarjeta.setMinimumWidth(0)
        elif compacto:                              # (23-nov, el registro) sin emblema ni titulo: la pieza de dentro
            self.emblema.hide()                     # trae su cabecera y le queda todo el alto para su lista
            v.setContentsMargins(px(60), px(46), px(60), px(50))
        else:
            if contenido is not None and tipo == "info":
                self.emblema.hide()                 # (24-dic: «menos texto») lo que enseña va dentro: la «i» no decía nada
            else:
                v.addWidget(self.emblema, 0, Qt.AlignHCenter)
            # (21-dic) el título sin punto final, como en el popup de QML («…» sí se queda)
            t = QLabel(titulo[:-1] if titulo.endswith(".") and not titulo.endswith("..") else titulo, objectName="pt")
            t.setAlignment(Qt.AlignCenter)
            t.setWordWrap(True)
            if self.isla:
                f = QFont(t.font())
                f.setLetterSpacing(QFont.AbsoluteSpacing, -px(1.4))
                t.setFont(f)
            v.addWidget(t)
        if self.isla:                               # la esquina es más redonda: más aire
            m = (px(16),) * 3 if lleno else (px(76), px(64), px(66)) if compacto else (px(88), px(70), px(76))
            v.setContentsMargins(m[0], m[1], m[0], m[2])
        self._radio = px(78 if lleno else 104)
        if texto:
            c = QLabel(texto, objectName="px")
            c.setWordWrap(True)
            c.setTextInteractionFlags(Qt.TextSelectableByMouse)        # se puede copiar (el comando de earshot)
            c.setAlignment((Qt.AlignLeft if "•" in texto else Qt.AlignHCenter) | Qt.AlignVCenter)
            v.addWidget(c)
        if contenido is not None:                   # (18-nov) una pieza propia dentro del popup (canciones, intro)
            v.addWidget(contenido)
        if botones:
            v.addSpacing(px(22))
        fb = QHBoxLayout()
        fb.setSpacing(px(18 if self.isla else 34))
        fb.addStretch(1)
        self.botones = []
        for i, txt in enumerate(botones):
            b = QPushButton(txt, objectName="si" if i == primario else "no")
            b.setCursor(Qt.PointingHandCursor)
            fb.addWidget(b)
            self.botones.append(b)
        fb.addStretch(1)
        v.addLayout(fb)
        ancho = px(70) * 2 + px(34) * (len(self.botones) - 1)
        for i, b in enumerate(self.botones):        # cada boton, tan ancho como su texto (el estilo no lo mide bien)
            b.clicked.connect(lambda _=False, k=i: self._cerrar(k))
            f = QFont(b.font())
            f.setPixelSize(px(34))
            f.setWeight(QFont.ExtraBold)
            b.setMinimumWidth(max(px(250), int(QFontMetricsF(f).horizontalAdvance(b.text())) + px(54) * 2 + px(16)))
            ancho += b.minimumWidth()
        self.tarjeta.setMaximumWidth(max(px(1240), ancho + px(100)) if self.isla else max(px(1180), ancho))
        if lleno:                                   # (2-dic, la persona: «no está bien posicionado») la vista «Cine»
            self.tarjeta.setMaximumWidth(16777215)  # es más ancha que px(1180): se recortaba por la derecha
        self._destello = _Destello(self.botones[primario]) if 0 <= primario < len(self.botones) and not self.isla else None
        # (1.6.1, la persona: «créales las animaciones, no quiero nada estático») entra subiendo y aclarandose, sale
        # desvaneciendose; abierto, el filo dorado respira, una luz recorre el aro del emblema y el boton verde brilla
        self._a = 0.0                               # 0 = invisible, 1 = del todo a la vista
        self._saliendo = False
        self._n = 0
        self._aparece = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=240,
                                          easingCurve=QEasingCurve.OutCubic)
        if self.isla:                               # la pieza nace chica y se abre; las curvas, en _fase
            self._calma, self._desde = quieto(), None
            self._curva = QEasingCurve(QEasingCurve.BezierSpline)
            self._curva.addCubicBezierSegment(QPointF(0.2, 0.9), QPointF(0.24, 1.0), QPointF(1.0, 1.0))
            self._aparece.setEasingCurve(QEasingCurve.Linear)
            self._aparece.setDuration(240 if self._calma else 420)
        self._aparece.valueChanged.connect(self._paso)
        self._aparece.finished.connect(self._fin_anim)
        self._reloj = QTimer(self, interval=CUADRO_MS)
        self._reloj.timeout.connect(self._tic)
        pol = self.tarjeta.sizePolicy()             # (quieta en su sitio mientras se anima su foto)
        pol.setRetainSizeWhenHidden(True)
        self.tarjeta.setSizePolicy(pol)
        self.show()
        self.raise_()
        fuera.activate()
        self._sitio = self.tarjeta.pos()
        self._congelar()
        self._paso(0.0)
        self._aparece.start()
        if not self.isla:                           # (en Isla nada respira: quieto, no pinta)
            self._reloj.start()
        if 0 <= primario < len(self.botones):
            self.botones[primario].setFocus()

    def _congelar(self):
        """(1.9.0, medido: cada cuadro de la entrada tardaba ~22 ms) La tarjeta entra y sale como UNA foto (con todo lo
        de dentro): antes un efecto de opacidad la volvia a pintar entera, con la lista de canciones, en cada cuadro.
        Mientras, la de verdad no se pinta (setUpdatesEnabled: sin esconderla, asi nada se entera)."""
        if self._retrato is not None:
            return
        try:
            t = self.tarjeta
            dpr = t.devicePixelRatioF()
            pm = QPixmap(max(1, int(round(t.width() * dpr))), max(1, int(round(t.height() * dpr))))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.transparent)
            t.render(pm, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
            self._retrato = pm
            t.setUpdatesEnabled(False)
        except Exception:
            self._retrato = None

    def _dy(self):
        return int(round((1.0 - self._a) * px(54))) if self._retrato is not None else 0

    def _anillo(self):
        """Lo que cambia cuando respira el filo: la banda de luz alrededor de la tarjeta y sus esquinas redondeadas
        (no la tarjeta entera: repintaba la lista de canciones 20 veces por segundo)."""
        g = self.tarjeta.geometry()
        r = px(64)
        cruz = QRegion(g.adjusted(r, 0, -r, 0)).united(QRegion(g.adjusted(0, r, 0, -r)))
        return QRegion(g.adjusted(-px(30), -px(30), px(30), px(30))).subtracted(cruz)

    def _paso(self, a):
        self._a = float(a)
        self.update()

    def _fin_anim(self):
        if self._saliendo:
            self._reloj.stop()
            self.hide()
            if self._bucle is not None:
                self._bucle.quit()
        else:                                       # ya entro: la tarjeta de verdad (Qt la pinta una vez)
            self._retrato = None
            self.tarjeta.setUpdatesEnabled(True)
            self.update()

    def _tic(self):
        if self.isVisible() and not self.window().isMinimized() and self._retrato is None:
            self.emblema.update()                   # el aro, a 60 por segundo (es chico)
            self._n = (self._n + 1) % 3
            if self._n == 0:                        # el filo que respira va lento: a 20 basta (solo su banda)
                self.update(self._anillo())
            if self._destello is not None and (time.time() % 3.0) < 1.0:
                self._destello.setGeometry(self._destello.parentWidget().rect())
                self._destello.update()

    def _cerrar(self, k):
        if self._saliendo:
            return
        self.elegido = k
        if self.isla:
            self._desde, self._a = self._fase(), 1.0        # (Esc a media entrada: sale desde donde estaba)
        self._saliendo = True
        self._congelar()                            # sale como foto (la lista pudo cambiar: foto nueva)
        self._aparece.stop()
        self._aparece.setDuration(200 if self.isla else 140)
        self._aparece.setStartValue(self._a)
        self._aparece.setEndValue(0.0)
        self._aparece.start()

    def esperar(self):
        """Espera la respuesta sin congelar la ventana; devuelve el numero del boton elegido."""
        from PySide6.QtCore import QEventLoop
        self._bucle = QEventLoop(self)
        if self.isVisible():
            self._bucle.exec()
        self._bucle = None
        destapar_quick(self._tapados)
        self.setParent(None)
        self.deleteLater()
        return self.elegido

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._cerrar(self._escape)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            foco = [i for i, b in enumerate(self.botones) if b.hasFocus()]
            self._cerrar(foco[0] if foco else self._primario)
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        e.accept()                                  # lo de atras no recibe clics

    # ---- (25-dic) el estilo «Isla»
    def _fase(self):
        """Cómo va el gesto, de 0 a 1: (la pieza abierta, lo de dentro, lo de atrás, la pieza a la vista). Entra en 420 ms, con la salida
        larga y sin rebote; se cierra en 200."""
        a = self._a
        if self._saliendo:
            s, (g, c, v, o) = 1.0 - a, self._desde
            q = max(0.0, (s - 0.2) / 0.8)           # (la pieza espera a que lo de dentro se apague)
            q = 2.0 * q * q if q < 0.5 else 1.0 - 2.0 * (1.0 - q) ** 2
            return g if self._calma else g * (1.0 - q), c * max(0.0, 1.0 - s / 0.34), v * (1.0 - s), o * min(1.0, (1.0 - s) / 0.4)
        c = max(0.0, min(1.0, a if self._calma else (a - 0.24) / 0.5))
        return (1.0 if self._calma else self._curva.valueForProgress(a), c * c * (3.0 - 2.0 * c), 1.0 - (1.0 - min(1.0, a / 0.6)) ** 2,
                a if self._calma else min(1.0, a / 0.14))

    def _pieza_isla(self, p, g, o=1.0):
        """La pieza negra y su sombra en el rectángulo `g`."""
        t = self.tarjeta.geometry()
        medida = (t.width(), t.height())
        if self._sombra is None or self._sombra[2] != medida:
            self._sombra = _sombra_isla(medida[0], medida[1], self._radio, px(130)) + (medida,)
        pm, aire, _m = self._sombra
        ax, ay = aire * g.width() / medida[0], aire * g.height() / medida[1]
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.setOpacity(o)
        p.drawPixmap(g.adjusted(-ax, -ay, ax, ay), pm, QRectF(pm.rect()))
        p.fillPath(_trazo_isla(g, self._radio), QColor(0, 0, 0))
        p.setOpacity(1.0)

    def _pintar_isla(self, p, r):
        fin = QRectF(self.tarjeta.geometry())
        k = self._fondo.width() / max(1.0, float(self.width())) if self._fondo is not None else 1.0
        fuente = QRectF(r.x() * k, r.y() * k, r.width() * k, r.height() * k)
        if self._retrato is None:                   # quieta: todo sale de una foto ya hecha (lo de dentro repinta encima a 60)
            if self._entera is None or self._entera[1] != fin:
                pm = QPixmap(self._fondo) if self._fondo is not None else QPixmap(self.size())
                pm.setDevicePixelRatio(1.0)
                if self._fondo is None:
                    pm.fill(QColor(*ISLA_VELO[:3]))
                q = QPainter(pm)
                q.scale(k, k)
                self._pieza_isla(q, fin)
                q.end()
                self._entera = (pm, fin)
            p.drawPixmap(QRectF(r), self._entera[0], fuente)
            return
        g, c, v, o = self._fase()
        if self._fondo is not None:
            p.drawPixmap(QRectF(r), self._foto, fuente)
            p.setOpacity(v)
            p.drawPixmap(QRectF(r), self._fondo, fuente)
        else:
            p.fillRect(r, QColor(*ISLA_VELO[:3]))
        an, al = min(px(190), fin.width()), min(px(66), fin.height())
        an, al = an + (fin.width() - an) * g, al + (fin.height() - al) * g
        m = fin.center()
        caja = QRectF(m.x() - an / 2, m.y() - al / 2, an, al)
        self._pieza_isla(p, caja, o)
        if c > 0.004:                               # lo de dentro, en foto, cuando la pieza ya le hizo sitio
            p.setOpacity(c)
            if g < 0.995:
                p.setClipRect(caja)
            p.translate(m)
            p.scale(0.97 + 0.03 * g, 0.97 + 0.03 * g)
            p.translate(-m)
            p.drawPixmap(fin.topLeft(), self._retrato)

    def paintEvent(self, e):
        p = QPainter(self)
        a = self._a
        r = e.rect()
        if self.isla:
            return self._pintar_isla(p, r)
        if self._fondo is not None:                 # (1.9.0) solo el trozo que se repinta, de las fotos ya hechas
            k = self._fondo.width() / max(1.0, float(self.width()))
            fuente = QRectF(r.x() * k, r.y() * k, r.width() * k, r.height() * k)
            if a < 0.999:
                p.drawPixmap(QRectF(r), self._foto, fuente)      # la ventana nitida debajo (entrando o saliendo)
                p.setOpacity(a)
            p.drawPixmap(QRectF(r), self._fondo, fuente)
            p.setOpacity(1.0)
        else:
            p.fillRect(r, _color_velo(a))
        g = QRectF(self.tarjeta.geometry()).translated(0, self._dy())
        # el resplandor dorado alrededor de la tarjeta, que respira. Lo de dentro de la tarjeta lo tapa ella: el aro
        # del emblema y los botones (60 por segundo) no lo vuelven a dibujar (6 trazos gruesos: ~1,7 ms)
        rr = QRectF(r)
        tapado = g.adjusted(px(64), 0, -px(64), 0).contains(rr) or g.adjusted(0, px(64), 0, -px(64)).contains(rr)
        if self._retrato is not None or not tapado:
            late = 0.5 + 0.5 * math.sin(time.time() * 2.0)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(Qt.NoBrush)
            for k in range(6):
                c = QColor(226, 176, 79, int((18 + 16 * late - (3 + 2 * late) * k) * a))
                p.setPen(QPen(c, px(6) + k * px(7)))
                p.drawRoundedRect(g, px(64), px(64))
        if self._retrato is not None:               # la tarjeta, en foto, mientras entra o sale
            p.setOpacity(a)
            p.drawPixmap(g.topLeft(), self._retrato)


def preguntar(ventana, titulo, texto="", botones=("Entendido",), tipo="info", primario=0, escape=None, contenido=None,
              compacto=False, lleno=False, datos=None):
    """Popup moderno dentro de la ventana (Popup). Devuelve el numero del boton elegido (Esc = el ultimo o `escape`).
    (1.7) Sin pieza propia, sale el de QML (barra_qml.PopupQML) si la ventana ya lo tiene y no hay otro abierto.
    compacto = sin emblema ni titulo (la pieza de dentro trae su cabecera: el registro).
    datos (24-dic, Popup.qml): {"icono": de qué va, "aro": 0-1, "mas": lo largo, tras la flecha}."""
    import i18n                                      # (25-dic) en inglés, también los que llegan sin pasar por Ventana._popup (la cola, «Cerrar»…)
    titulo, texto, botones = i18n.traducir(titulo), i18n.traducir(texto), tuple(i18n.traducir(b) for b in botones)
    qml = getattr(ventana, "popup_qml", None)
    if qml is None and contenido is None and hasattr(ventana, "_popup_qml_al_momento"):
        qml = ventana._popup_qml_al_momento()       # (17-dic, mejora 2332) aún no armado: ya, nunca el viejo
    if contenido is None and qml is not None and not qml.abierto():
        antes = getattr(ventana, "popup_abierto", None)     # (24-dic) uno dentro de otro: al cerrarse vuelve el de abajo
        ventana.popup_abierto = qml                 # las pruebas: pop.botones[i].click()
        try:
            return qml.preguntar(titulo, texto, botones, tipo, primario, escape, "", datos)[0]
        finally:
            ventana.popup_abierto = antes
    foco = foco_antes()
    if datos and datos.get("mas"):                  # el de widgets no tiene flecha: todo a la vista
        texto = "%s\n\n%s" % (texto, datos["mas"]) if texto else datos["mas"]
    pop = Popup(ventana, titulo, texto, list(botones), tipo, primario, escape, contenido, compacto, lleno)
    antes = getattr(ventana, "popup_abierto", None)
    ventana.popup_abierto = pop                     # las pruebas lo encuentran aqui (pop.botones[i].click())
    try:
        return pop.esperar()
    finally:
        ventana.popup_abierto = antes
        foco_volver(foco)


def foco_antes():
    """(15-dic, mejora 1151) El control que tenía el foco del teclado antes de abrir un popup (o None)."""
    try:
        from PySide6.QtWidgets import QApplication
        return QApplication.focusWidget()
    except Exception:
        return None


def foco_volver(w):
    """Al cerrar el popup, el foco vuelve a ese control (antes quedaba en la ventana y Tab empezaba de cero)."""
    try:
        if w is not None and w.isVisible() and w.isEnabled():
            w.setFocus(Qt.OtherFocusReason)
    except RuntimeError:                            # ya borrado
        pass


class Sala(QWidget):
    """(1.6.1, la persona: «que queden flotando las carpetas que arrastre y que salga el botón Empezar») La sala de
    espera del Inicio.
    (1.9.32, 1-dic, la persona eligio la propuesta 3 de 10, «Fichas con su cuenta»: «elegantes y modernas, no tan IA»)
    Una FICHA plana por carpeta soltada: arriba su nombre en versalitas con el icono de lo que trae (video, fotos o
    dron) y abajo, en grande y fino, cuanto trae («87 videos»); al final una ficha punteada «+» para sumar otra
    carpeta (señal agregar). «Empezar» ya no esta aqui: va en la barra (BarraInicio.qml, conEmpezar). Las cuentas
    las hace un hilo (nada de disco en la ventana). Entra escalonada (fundido y un poco de subida) y luego queda quieta:
    solo repinta al pasar el raton por la ficha «+»."""
    empezar = Signal()                         # (ya no se emite: «Empezar» esta en la barra)
    agregar = Signal()
    quitar = Signal(str)                       # (8-dic, mejora 64) la «×» de una ficha: esa carpeta sale del evento
    contado = Signal()                         # (15-dic, mejora 1035) terminó (o se rindió) una cuenta
    _llega = 1.0                               # (24-dic, mejora 2930) al volver al Inicio, llega con las demás piezas
    _quedan = {}                               # (24-dic) {ruta o clase: su caja de antes}: las que siguen en la sala
    titulo = ""                                # el nombre del evento, en grande encima (Ventana._titulo_espera)
    MAX = 4                                    # fichas a la vista; las demas se cuentan en «+N más»
    CONTAR_TOPE_S = 15.0                       # (mejora 1035) más que esto contando y «Empezar» ya no espera

    def __init__(self, parent=None):
        super().__init__(parent)
        self.carpetas = []                     # nombres
        self._rutas = []
        self._cuentas = {}                     # ruta -> {"foto": n, "video": n, "dron": n} (None: contando)
        self._cajas = []                       # [(QRectF, clase, i)]  clase: «ficha» | «resto» | «mas»
        self._mas = QRectF()
        self._encima = self._apretado = False
        self._sobre = -1                       # (mejora 64) la ficha bajo el raton (enseña su «×»)
        self._sobre_x = self._apretado_x = False
        self._fx = 0.0                         # el fundido de la «×»: 0 -> 1 en 160 ms
        self._f = 1.0                          # la entrada: 0 -> 1
        self.setMouseTracking(True)
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=520,
                                       easingCurve=QEasingCurve(QEasingCurve.Linear))
        self._anim.valueChanged.connect(self._paso)
        self._anim_x = QVariantAnimation(self, duration=160, easingCurve=QEasingCurve(QEasingCurve.OutCubic))
        self._anim_x.valueChanged.connect(self._paso_x)
        self._anim_c = None                    # (mejora 1052) la cuenta que sube: 0 -> 1 en 450 ms
        self._fc = 1.0
        self._subiendo = set()                 # las rutas cuya cuenta esta subiendo
        self._hilos_c = 0                      # (mejora 1035) cuentas en marcha
        self._contando_desde = 0.0
        self.reescalar()

    def poner_origen(self, punto):
        """(15-dic, mejora 1061) Donde se soltó: las fichas NUEVAS de la próxima entrada salen de ahí, la más cercana primero
        (60 ms entre una y otra), en vez de subir todas desde abajo. Vale 10 s. (24-dic) En coordenadas de la VENTANA: al soltar
        la primera carpeta la sala aún está escondida y sin sitio, y su cuenta salía al revés (subían en vez de bajar)."""
        self._origen = (QPointF(punto), time.time())

    def _clave(self, clase, i):
        return self._rutas[i] if clase == "ficha" and i < len(self._rutas) else clase

    def _repite(self):
        """(24-dic, la persona: «menos texto») ¿La única carpeta se llama como el título de encima? Entonces no se escribe otra vez."""
        def solo(t):
            return "".join(c for c in unicodedata.normalize("NFD", t.casefold()) if c.isalnum())
        return len(self.carpetas) == 1 and bool(solo(self.titulo)) and solo(self.carpetas[0]) == solo(self.titulo)

    def contando(self):
        """(15-dic, mejora 1035) ¿Falta alguna cuenta? «Empezar» espera (con su arco) para no armar una carpeta vacía;
        con un tope de CONTAR_TOPE_S por si una carpeta de red tarda: entonces ya no espera."""
        return self._hilos_c > 0 and time.time() - self._contando_desde < self.CONTAR_TOPE_S

    def _paso_c(self, v):
        self._fc = float(v)
        for r, clase, i in self._cajas:
            if clase == "ficha" and i < len(self._rutas) and self._rutas[i] in self._subiendo:
                self.update(r.adjusted(-2, -2, 2, px(14)).toAlignedRect())

    def _paso_x(self, v):
        self._fx = float(v)
        if 0 <= self._sobre < len(self._cajas):
            self.update(self._cajas[self._sobre][0].adjusted(-4, -4, 4, px(16)).toAlignedRect())
        else:
            self.update()

    def _rect_x(self, r):
        lado = px(30)
        return QRectF(r.right() - px(22) - lado, r.top() + px(22), lado, lado)

    def _ficha_en(self, pos):
        for r, clase, i in self._cajas:
            if clase == "ficha" and r.contains(pos):
                return i, r
        return -1, None

    def _mostrar_x(self, i):
        if i == self._sobre:
            return
        self._sobre = i
        self._anim_x.stop()
        self._anim_x.setStartValue(0.0)
        self._anim_x.setEndValue(1.0)
        self._fx = 0.0
        if i >= 0:
            self._anim_x.start()
        self.update()

    def reescalar(self):
        self.setFixedHeight(px(176))
        self._medir()

    def poner(self, carpetas):
        """Las carpetas (rutas) en espera; vacio la esconde."""
        rutas_c = [str(c) for c in carpetas]
        nombres = [os.path.basename(r.rstrip("\\/")) or r for r in rutas_c]
        nuevas = [r for r in rutas_c if r not in self._cuentas]
        if nombres != self.carpetas:
            # (24-dic, VISTO por un revisor: al sumar o quitar una carpeta, la que ya estaba se apagaba y volvía a nacer) las que
            # siguen se corren a su sitio nuevo (260 ms); solo entran las nuevas
            self._quedan = ({self._clave(c, i): QRectF(r) for r, c, i in self._cajas}
                            if self.carpetas and self.isVisible() and not quieto() else {})
            self.carpetas, self._rutas = nombres, rutas_c
            self._medir()
            if nombres and quieto():                # (15-dic, mejora 1166) «menos movimiento»: ya en su sitio
                self._anim.stop()
                self._f = 1.0
                self.update()
            elif nombres:
                self._f = 0.0
                o = getattr(self, "_origen", None)        # (mejora 1061) de donde se soltó, si fue hace poco
                self._desde = o[0] if (o and time.time() - o[1] < 10.0 and _mejora(1061)) else None
                self._origen = None
                self._anim.stop()
                self._anim.start()
        self.setVisible(bool(nombres))
        if nuevas:
            self._contar(nuevas)

    def _contar(self, rutas_c):
        """Cuanto trae cada carpeta (fotos JPG, videos y dron, como analizar_material.tipo_de_archivo), en un hilo."""
        for r in rutas_c:
            self._cuentas[r] = None
        self._hilos_c += 1
        self._contando_desde = time.time()
        QTimer.singleShot(int(self.CONTAR_TOPE_S * 1000) + 100, self.contado.emit)   # el tope también avisa

        def trabajo():
            import analizar_material
            res = {}
            for r in rutas_c:
                c = {"foto": 0, "video": 0, "dron": 0}
                for raiz, _dirs, archivos in os.walk(r):
                    for a in archivos:
                        t = analizar_material.tipo_de_archivo(os.path.join(raiz, a))
                        if t:
                            c[t] += 1
                res[r] = c
            return res

        def listo(res, error):
            self._hilos_c = max(0, self._hilos_c - 1)
            QTimer.singleShot(0, self.contado.emit)          # (mejora 1035) después de poner las cuentas
            if res:
                self._cuentas.update(res)
                # (15-dic, mejora 1052) la cuenta SUBE de 0 a lo que trae (450 ms) en vez de saltar desde «…»; solo
                # repinta esa ficha. Con «menos movimiento», ya el numero
                if _mejora(1052) and not quieto() and self.isVisible():
                    self._subiendo = set(res)
                    self._fc = 0.0
                    if self._anim_c is None:
                        self._anim_c = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=450,
                                                         easingCurve=QEasingCurve(QEasingCurve.OutCubic))
                        self._anim_c.valueChanged.connect(self._paso_c)
                        self._anim_c.finished.connect(lambda: self._subiendo.clear())
                    self._anim_c.stop()
                    self._anim_c.start()
                self.update()

        import qt_kit
        qt_kit.correr_en_hilo(self, trabajo, listo, baja=True)

    def _fuente(self, tam, peso=QFont.Normal, espacio=0.0):
        f = QFont(self.font())
        f.setPixelSize(px(tam))
        f.setWeight(peso)
        if espacio:
            f.setLetterSpacing(QFont.AbsoluteSpacing, px(espacio))
        return f

    def _medir(self):
        vistos = min(len(self.carpetas), self.MAX)
        resto = len(self.carpetas) - vistos
        w, h, hueco = px(340), px(148), px(22)
        anchos = ([(w, "ficha", i) for i in range(vistos)] + ([(px(150), "resto", 0)] if resto > 0 else [])
                  + [(h, "mas", 0)])
        total = sum(a for a, _, _ in anchos) + hueco * (len(anchos) - 1)
        x = max(px(8), (self.width() - total) / 2.0)
        y = (self.height() - h) / 2.0
        self._cajas = []
        for a, clase, i in anchos:
            r = QRectF(x, y, a, h)
            self._cajas.append((r, clase, i))
            if clase == "mas":
                self._mas = r
            x += a + hueco
        self.update()

    def resizeEvent(self, e):
        self._medir()

    def _paso(self, v):
        self._f = float(v)
        self.update()

    def _cuenta(self, ruta, f=1.0, sin_videos=False):
        """[(icono, cifra)] de lo que trae la carpeta, de más a menos (24-dic, la persona: «menos texto»: el icono en vez de «fotos»
        y «videos»). f < 1 (mejora 1052): los números van por esa fracción. [] = contando o nada que sirva."""
        c = self._cuentas.get(ruta) or {}
        partes = sorted(((n, t) for t, n in c.items() if n), reverse=True)[:3]
        return [(t, str(int(round(n * f)) if f < 1 else n)) for n, t in partes] + ([("video", "0")] if sin_videos and partes else [])

    def mouseMoveEvent(self, e):
        pos = e.position()
        encima = self._mas.contains(pos)
        i, r = self._ficha_en(pos)
        self._mostrar_x(i)
        sobre_x = r is not None and self._rect_x(r).adjusted(-6, -6, 6, 6).contains(pos)
        if encima != self._encima or sobre_x != self._sobre_x:
            self._encima, self._sobre_x = encima, sobre_x
            self.setCursor(Qt.PointingHandCursor if (encima or sobre_x) else Qt.ArrowCursor)
            self.update(self._mas.adjusted(-4, -4, 4, 4).toAlignedRect())
            if r is not None:
                self.update(r.adjusted(-4, -4, 4, 4).toAlignedRect())

    def leaveEvent(self, e):
        if self._encima or self._apretado or self._sobre >= 0:
            self._encima = self._apretado = self._sobre_x = self._apretado_x = False
            self._mostrar_x(-1)
            self.unsetCursor()
            self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self._mas.contains(e.position()):
            self._apretado = True
            self.update(self._mas.adjusted(-4, -4, 4, 4).toAlignedRect())
        elif self._sobre_x:
            self._apretado_x = True

    def mouseReleaseEvent(self, e):
        if self._apretado and self._mas.contains(e.position()):
            self._apretado = False
            self.update()
            QTimer.singleShot(0, self.agregar.emit)     # el dialogo, despues del clic
        elif self._apretado_x and self._sobre_x and 0 <= self._sobre < len(self._rutas):
            ruta = self._rutas[self._sobre]
            QTimer.singleShot(0, lambda: self.quitar.emit(ruta))
        self._apretado = self._apretado_x = False

    def paintEvent(self, _):
        if not self.carpetas:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        desde = getattr(self, "_desde", None) if self._f < 1 else None
        llega = llegando(p, self, 0 if desde is not None else 16)     # (si bajan de la esmeralda, sin la otra subida)
        if llega <= 0.0:
            return
        n = len(self._cajas)
        # (15-dic, mejora 1047) el aviso de «sin videos», ya en la ficha: la carpeta sin nada que sirva queda en ámbar
        # con su «!», y si NINGUNA trae video (el evento pide al menos uno: motor.MINIMOS) también las de solo fotos,
        # con «· sin videos» en su cuenta. Color y forma (el «!»), no solo color
        cs = [self._cuentas.get(r) for r in self._rutas]
        sin_videos = (_mejora(1047) and bool(cs) and all(c is not None for c in cs)
                      and sum(c.get("video", 0) + c.get("dron", 0) for c in cs) == 0)
        if desde is not None:                    # (mejora 1061) la más cercana a donde se soltó entra primero
            desde = QPointF(self.mapFrom(self.window(), desde.toPoint()))
            cerca = sorted(range(n), key=lambda j: abs(self._cajas[j][0].center().x() - desde.x()))
            turno = {j: t for t, j in enumerate(cerca)}
        # (24-dic) si hay otras que se corren, la nueva espera un instante y baja derecha a su sitio: no pasa por encima de ellas
        espera = 0.3 if self._quedan and self._f < 1 else 0.0
        for k, (r0, clase, i) in enumerate(self._cajas):
            # entrada escalonada: cada ficha empieza un poco despues y sube mientras aparece
            kk = turno[k] if desde is not None else k
            f = max(0.0, min(1.0, self._f * (1 + 0.35 * (n - 1) + espera) - 0.35 * kk - espera))
            f = 1 - (1 - f) ** 3
            queda = self._quedan.get(self._clave(clase, i)) if self._f < 1 else None
            if queda is not None:                # (24-dic) ya estaba: se corre a su sitio, sin apagarse
                f = 1.0
            if f <= 0:
                continue
            p.setOpacity(f * llega)
            if queda is not None:
                r = r0.translated((queda.x() - r0.x()) * max(0.0, 1.0 - 2.0 * self._f) ** 3, 0)
            elif desde is not None:              # sale de ahí (a medio camino) y llega a su sitio
                d = desde - r0.center()
                r = r0.translated(0.0 if espera else d.x() * (1 - f) * 0.55, max(-px(60), min(px(60), d.y())) * (1 - f) * 0.55)
            else:
                r = r0.translated(0, (1 - f) * px(12))
            if clase == "mas":
                if self._apretado:
                    r = r.adjusted(px(3), px(3), -px(3), -px(3))
                if self._encima:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(255, 255, 255, 14))
                    p.drawRoundedRect(r, px(26), px(26))
                p.setPen(QPen(QColor(255, 255, 255, 110 if self._encima else 64), max(1.0, px(2)), Qt.DashLine))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r.adjusted(1, 1, -1, -1), px(26), px(26))
                c, m = r.center(), px(20)
                p.setPen(QPen(QColor("#C9D2D5" if self._encima else "#9DA9AD"), max(1.0, px(3)), Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(c.x() - m, c.y()), QPointF(c.x() + m, c.y()))
                p.drawLine(QPointF(c.x(), c.y() - m), QPointF(c.x(), c.y() + m))
                continue
            p.setPen(QPen(QColor(255, 255, 255, 24), 1))
            p.setBrush(QColor(16, 17, 18, 168))
            p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), px(26), px(26))
            if clase == "resto":
                p.setPen(QColor("#C9D2D5"))
                p.setFont(self._fuente(30, QFont.Light))
                p.drawText(r, Qt.AlignCenter, "+%d más" % (len(self.carpetas) - self.MAX))
                continue
            c_i = self._cuentas.get(self._rutas[i])
            ambar = c_i is not None and _mejora(1047) and (not any(c_i.values()) or sin_videos)
            hay = self._cuenta(self._rutas[i], 1.0, ambar)      # (mejora 1052) el tamaño se elige con la cuenta final
            va = self._cuenta(self._rutas[i], self._fc, ambar) if self._rutas[i] in self._subiendo and self._fc < 1 else hay
            icono_t = "carpeta"
            lado = px(28)
            if ambar:                                           # (mejora 1047) filo ámbar y su «!»
                p.setPen(QPen(QColor(AMBAR), max(1.0, px(2.4))))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r.adjusted(1, 1, -1, -1), px(26), px(26))
                icono_t = "atencion"
            mudo = not ambar and self._repite()                 # (24-dic) solo sus cuentas, al centro de la ficha
            if not mudo:
                p.drawPixmap(QPointF(r.left() + px(28), r.top() + px(26)), icono(icono_t, AMBAR if ambar else ORO, lado))
                p.setPen(QColor("#9DA9AD"))
                p.setFont(self._fuente(21, QFont.DemiBold, 2.4))
                fm = QFontMetricsF(p.font())
                nombre = fm.elidedText(self.carpetas[i].upper(), Qt.ElideMiddle, r.width() - px(100))
                p.drawText(QRectF(r.left() + px(70), r.top() + px(22), r.width() - px(90), px(36)),
                           Qt.AlignVCenter | Qt.AlignLeft, nombre)
            p.setPen(QColor(AMBAR if ambar else "#F1F5F6"))
            caja_c = QRectF(r.left() + px(28), r.center().y() - px(32) if mudo else r.bottom() - px(84), r.width() - px(50), px(64))
            if not hay:                                         # contando, o una carpeta sin nada que usar
                p.setFont(self._fuente(33, QFont.Light))
                p.drawText(caja_c, Qt.AlignVCenter | Qt.AlignLeft, "…" if c_i is None else __import__("i18n").traducir("Vacía"))
            # (8-dic, mejora 69) la cuenta se achica lo justo antes de cortarse
            for tam in (44, 40, 36, 32, 28) if hay else ():
                p.setFont(self._fuente(tam, QFont.Light))
                fm = QFontMetricsF(p.font())
                ic, aire, entre = px(tam * 0.68), px(tam * 0.26), px(tam * 0.62)
                ancho_c = sum(ic + aire + fm.horizontalAdvance(c) for _t, c in hay) + entre * (len(hay) - 1)
                if ancho_c <= caja_c.width():
                    break
            x = r.center().x() - ancho_c / 2.0 if mudo and hay else caja_c.left()
            for (t_, c_fin), (_t, c_va) in zip(hay, va):        # su icono y su número, cada uno con el sitio de su cifra final
                nada = c_fin == "0"
                p.setOpacity(f * llega * (0.55 if nada else 1.0))
                pm = icono(t_, AMBAR if ambar else ORO, ic)
                p.drawPixmap(QRectF(x, caja_c.center().y() - ic / 2.0, ic, ic), pm, QRectF(pm.rect()))
                p.setOpacity(f * llega)
                p.drawText(QRectF(x + ic + aire, caja_c.top(), fm.horizontalAdvance(c_fin) + px(6), caja_c.height()),
                           Qt.AlignVCenter | Qt.AlignLeft, c_va)
                x += ic + aire + fm.horizontalAdvance(c_fin) + entre
            if i == self._sobre and self._fx > 0:       # (mejora 64) la «×» de quitar, con su fundido
                rx = self._rect_x(r)
                p.setOpacity(f * self._fx * llega)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 40 if self._sobre_x else 18))
                p.drawEllipse(rx.adjusted(-px(5), -px(5), px(5), px(5)))
                p.drawPixmap(rx.topLeft(), icono("x", "#F1F5F6" if self._sobre_x else "#9DA9AD", int(rx.width())))
                p.setOpacity(f * llega)


@reloj_a_la_vista
class Astrolabio(QWidget):
    """El boton GO de la maqueta, vivo: los videos de Higgsfield (recursos/animaciones, animacion.Pelicula) del
    astrolabio en reposo (bucle), despertando al empezar, trabajando (bucle, con el avance real encima: arco verde y
    «62%»), celebrando al terminar y volviendo a dormir; al apretar, una onda y chispas. Sin ffmpeg o sin los videos
    queda la imagen quieta (recursos/astrolabio_*.png) con la esmeralda que respira."""
    clicked = Signal()
    # en astrolabio_trabajo.png: centro de la ventana verde y radio del arco (medidos sobre la imagen)
    CENTRO_T, RADIO_T = (0.523, 0.466), 0.178
    # en astrolabio_inicio.png: centro de la esmeralda y su radio
    CENTRO_I, RADIO_I = (0.502, 0.534), 0.150
    BUCLES = {"reposo": "astro_reposo.mp4", "trabajo": "astro_trabajo.mp4"}
    PASOS = {"despertar": ("astro_despertar.mp4", "trabajo"), "hecho": ("astro_hecho.mp4", "trabajo"),
             "dormir": ("astro_dormir.mp4", "reposo")}
    CRUCE = 0.32                                      # segundos de fundido al cambiar de video
    _llega = 1.0                                      # (24-dic, mejora 2930) llegando(): al volver al Inicio
    _viaja = False                                    # (24-dic, mejora 2933) va de un sitio a otro: lo pinta Fundido, encima
    _claro = 1.0                                      # la opacidad de esta pintada (las suyas se multiplican por ella)

    def __init__(self, ruta_inicio, ruta_trabajo, parent=None):
        super().__init__(parent)
        self.img = {"inicio": QImage(ruta_inicio), "trabajo": QImage(ruta_trabajo)}
        self.estado = "reposo"
        self._prog = self._prog_visto = 0.0
        self._sobre = self._apretado = False
        self._t = 0.0
        self._cache = {}
        self._vuelta = QTimer(self, singleShot=True)
        self._vuelta.timeout.connect(lambda: self.poner_estado("reposo"))
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        # los videos: se arrancan un rato despues de verse la ventana (regla de arranque)
        self._peli = None
        self._cuadro = self._previo = None            # (QImage, bytes): el que se ve y el de antes (fundido)
        self._t_cambio = 0.0
        self._sonando, self._lazo, self._cola = None, "reposo", []
        self._velo = 0.0                              # el arco y el % encima del video (0..1)
        self._onda, self._chispas = -1.0, []
        self._invita, self._inv, self._t_inv, self._inv_n = False, -1.0, 0.0, 0      # (24-dic) invitar()
        self._t_tam = QTimer(self, singleShot=True, interval=260)
        self._t_tam.timeout.connect(self._retomar)
        self._reloj = QTimer(self, interval=CUADRO_MS)
        self._reloj.timeout.connect(self._tic)

    def _al_esconderse(self):
        if self._peli is not None:                    # (1.9.12) otra pestaña: el video (y su ffmpeg) en pausa ya
            self._peli.pausar(True)

    # ---- la API que usa la ventana
    def poner_estado(self, estado, centro=None, tono=None):
        antes = self.estado
        self.estado = estado or "reposo"
        if self.estado in ("hecho", "error"):
            self._vuelta.start(6000)                    # el 100 % (o el error) se ve un rato y vuelve al astrolabio
        if self.estado == "trabajando":
            self._vuelta.stop()
        self._encadenar(celebrar=self.estado == "hecho" and antes == "trabajando")
        self.update()

    def poner_progreso(self, f):
        self._prog = max(0.0, min(1.0, float(f)))
        if self._prog < self._prog_visto:
            self._prog_visto = self._prog

    def poner_fase(self, clave):
        pass

    def seguir_a(self, escena):
        pass

    def poner_lado(self, lado):
        img = self.img["inicio"]
        asp = img.width() / float(img.height()) if not img.isNull() else 1.3
        self.setFixedSize(int(lado * asp), int(lado))

    # ---- los videos
    def _trabajando(self):
        return self.estado in ("trabajando", "hecho", "error")

    def _encadenar(self, celebrar=False):
        """Lo que va despues de lo que suena: el paso al estado pedido y su bucle (o la celebracion)."""
        destino = "trabajo" if self._trabajando() else "reposo"
        if celebrar:
            self._cola = ["hecho", "trabajo"]
        elif destino != self._lazo:
            self._cola = ["despertar" if destino == "trabajo" else "dormir", destino]
        else:
            self._cola = [c for c in self._cola if c in ("hecho", destino)]
        if self._peli is not None and self._sonando in self.BUCLES and self._cola:
            self._siguiente()                         # un bucle se corta ya; un paso termina primero

    def _siguiente(self):
        clave = self._cola.pop(0) if self._cola else self._lazo
        self._tocar(clave)

    def _tam_video(self):
        dpr = self.devicePixelRatioF()
        return int(self.width() * dpr), int(self.height() * dpr)

    def _tocar(self, clave, fundir=True):
        if clave in self.BUCLES:
            archivo, lazo, bucle = self.BUCLES[clave], clave, True
        else:
            (archivo, lazo), bucle = self.PASOS[clave], False
        self._lazo = lazo
        ruta = animacion.ruta(archivo)
        if fundir and self._cuadro is not None:
            self._previo, self._t_cambio = self._cuadro, time.monotonic()
        w, h = self._tam_video()
        fps = 24
        try:                                          # (30-nov) PC humilde (modo liviano): la mitad de cuadros
            import rendimiento
            if rendimiento.liviano_ya():
                fps = rendimiento.ANIM_FPS_LIVIANO
                self._peli.saltar_cuadros = True
        except Exception:
            pass
        if ruta and self._peli.reproducir(ruta, w, h, fps=fps, bucle=bucle, alfa=True):
            self._sonando = clave
            return
        self._sonando = None                          # sin video: la imagen quieta
        self._previo = None                           # (sin cuadros nuevos no hay con qué fundirlo)
        if not bucle:
            self._siguiente()

    def _al_cuadro(self, img, datos):
        if self._previo is not None and self._previo is self._cuadro:
            self._t_cambio = time.monotonic()          # (24-dic) el fundido cuenta desde el primer cuadro nuevo: ffmpeg tarda
        self._cuadro = (img, datos)
        self.update()

    def _arrancar_videos(self):
        if self._peli is not None or not animacion.ruta(self.BUCLES["reposo"]):
            return
        if not self.isVisible():
            # (25-dic, MEDIDO: 0,8 de un núcleo sin que se viera nada) ya no está a la vista: otra pestaña antes de 1,2 s o el estilo
            # Isla, que tapa el Inicio. Su reloj está parado y nadie lo pausaría: arranca la próxima vez que se vea (showEvent)
            return
        self._peli = animacion.Pelicula(self._al_cuadro, self._siguiente, self)
        self._lazo, self._cola = ("trabajo" if self._trabajando() else "reposo"), []
        self._tocar(self._lazo, fundir=False)

    def _retomar(self):
        """Cambio de tamaño: un bucle sigue al tamaño nuevo (mientras, el ultimo cuadro escalado); un paso
        (despertar, hecho, dormir) no se corta: termina escalado y lo que sigue ya sale del tamaño nuevo."""
        if self._peli is not None and self._sonando in self.BUCLES and \
                self._peli.tam != tuple(v // 2 * 2 for v in self._tam_video()):
            # (24-dic, VISTO por un revisor: recién llegado a la sala, la órbita y la luz daban un salto) el bucle empieza de
            # nuevo desde su segundo 0: se funde con lo que se veía
            self._tocar(self._sonando)

    def showEvent(self, e):
        super().showEvent(e)
        if self._peli is None:
            QTimer.singleShot(1200, self._arrancar_videos)
            return
        # (24-dic, VISTO por un revisor: al volver al Inicio el astrolabio «despertaba» y trabajaba 8 s, con todo terminado) lo que
        # quedó a medias mientras no se veía no se enseña después: directo al bucle que toca
        destino = "trabajo" if self._trabajando() else "reposo"
        if self._sonando is not None and self._sonando != destino:
            self._cola, self._previo = [], None
            self._tocar(destino, fundir=False)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._peli is not None:
            # (24-dic, mejora 2933) de viaje, el video a su tamaño nuevo al llegar: rehacerlo a medio camino daba un tirón
            self._t_tam.start(560 if self._viaja else 260)

    # ---- animacion y raton
    def _tic(self):
        ahora = time.monotonic()                      # (1.6.1) por tiempo, no por pasos: a 60 por segundo, igual de rapido
        dt = min(0.1, ahora - getattr(self, "_t_ult", ahora))
        self._t_ult = ahora
        self._t += dt
        ver = self.isVisible() and not self.window().isMinimized()
        if self._peli is not None:
            # trabajando, siempre entera. En reposo: sin el foco (la persona esta en otro programa) el video se
            # detiene en su cuadro (0 pintadas, ffmpeg dormido); con el foco pero quieta un rato, a media marcha
            trab = self._trabajando() or self._sonando not in self.BUCLES
            foco = self.window().isActiveWindow()
            self._peli.pausar(not ver or not (trab or foco))
            self._peli.lento(not (trab or en_uso(self)))
        if self._prog_visto < self._prog:
            self._prog_visto = min(self._prog, self._prog_visto + 0.2 * dt)
        if self._sonando is None:                     # sin video: el arco se ve mientras trabaja
            quiere = 1.0 if self._trabajando() else 0.0
        else:                                         # con video: solo en el bucle de trabajo (no al despertar)
            quiere = 1.0 if self._sonando == "trabajo" else 0.0
        self._velo += (quiere - self._velo) * (1.0 - 0.88 ** (dt / 0.04))
        if self._onda >= 0:
            self._onda = (ahora - self._t_onda) / 0.7
            if self._onda > 1.0:
                self._onda = -1.0
        self._chispas = [c for c in self._chispas if ahora - c[4] < c[5]]
        if self._invita:
            self._tic_invitar(ahora, ver)
        self._par = not getattr(self, "_par", False)
        vivo = self._onda >= 0 or bool(self._chispas) or 0.01 < self._velo < 0.99 or self._previo is not None or self._inv >= 0
        # lo que se mueve de verdad (onda, chispas, cambios), a 60 por segundo. (1.9.12, MEDIDO: 55 pintadas/s en
        # reposo, cada una atravesando cielo y pagina) el halo que respira ya no pide pintadas propias con el video
        # puesto: sale con cada cuadro del video (24/s); solo sin video se pinta el, a 30 y con la ventana en uso
        if ver and (vivo or (self._par and self._sonando is None and en_uso(self))):
            self.update()

    def enterEvent(self, e):
        self._sobre = True
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._sobre = self._apretado = False
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._apretado = True
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._apretado:
            self._apretado = False
            self.update()
            if self.rect().contains(e.position().toPoint()):
                if not self._trabajando():
                    self._explotar()
                self.clicked.emit()

    def esmeralda(self):
        """(24-dic, mejora 2932) El centro de la esmeralda, en coordenadas de esta pieza."""
        r = self._caja("inicio", float(self.width()), float(self.height()))
        return QPointF(r.left() + r.width() * self.CENTRO_I[0], r.top() + r.height() * self.CENTRO_I[1])

    def recibir(self):
        """(24-dic, mejora 2932) La carpeta soltada entró en la esmeralda: su onda y sus chispas, como al apretarla."""
        if not quieto() and not self._trabajando():
            self._explotar(26)                        # (enseguida viaja a la sala: con las 46 cada cuadro costaba 3 ms más)
            self.update()

    # ---- (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») «suelta aquí la carpeta de tu evento», sin
    # decirlo: un ratón trae una carpeta y la suelta en la esmeralda, que la recibe con su onda. Solo a quien aún no ha hecho ningún
    # evento, con el Inicio vacío y la ventana en uso; cuatro veces y se calla
    INV_DURA, INV_CADA, INV_VECES = 2.7, 9.0, 4

    def invitar(self, si):
        if bool(si) != self._invita:
            self._invita, self._inv, self._inv_n = bool(si), -1.0, 0
            self._t_inv = time.monotonic() + 3.0
            self.update()

    def _tic_invitar(self, ahora, ver):
        if self._inv >= 0:
            self._inv = (ahora - self._t_inv) / self.INV_DURA
            if self._inv >= 0.80 and self._onda < 0 and self._inv_n >= 0:
                self._inv_n = -(self._inv_n + 1)          # (en negativo: esta vez ya hizo su onda)
                self._explotar(16)
            if self._inv >= 1.0 or not ver or self._trabajando():
                self._inv, self._inv_n = -1.0, abs(self._inv_n) if self._inv_n < 0 else self._inv_n + 1
                self._t_inv = ahora + self.INV_CADA
                self._invita = self._inv_n < self.INV_VECES
        elif ahora >= self._t_inv and ver and en_uso(self) and not quieto() and not self._sobre and self._onda < 0:
            self._inv, self._t_inv = 0.0, ahora

    def _pintar_invitacion(self, p, cx, cy, rad):
        t = self._inv
        if not 0.0 <= t < 0.86:
            return

        def tramo(a, b):
            k = max(0.0, min(1.0, (t - a) / (b - a)))
            return k * k * (3 - 2 * k)
        entra, viaja, cae, suelta = tramo(0.0, 0.12), tramo(0.14, 0.60), tramo(0.64, 0.84), tramo(0.60, 0.74)
        x0, y0, x1, y1 = cx + rad * 2.25, cy - rad * 1.35, cx + rad * 0.10, cy - rad * 0.55
        x = x0 + (x1 - x0) * viaja - rad * 0.10 * cae
        y = y0 + (y1 - y0) * viaja - rad * 0.55 * math.sin(math.pi * viaja) + rad * 0.55 * cae
        lado = rad * 1.12 * (0.6 + 0.4 * entra) * (1.0 - 0.78 * cae)
        p.save()
        p.translate(x, y)
        p.rotate(-7.0 * math.sin(math.pi * viaja))
        p.setOpacity(self._claro * entra * (1.0 - cae ** 3))
        r = QRectF(-lado / 2, -lado / 2, lado, lado)
        p.setPen(QPen(QColor(226, 176, 79, 190), max(1.0, lado * 0.022)))
        p.setBrush(QColor(13, 16, 17, 226))
        p.drawRoundedRect(r, lado * 0.24, lado * 0.24)
        ic = rad * 0.62
        pm = icono("carpeta", "#F6D27A", ic)
        k = lado * 0.55
        p.drawPixmap(QRectF(-k / 2, -k / 2, k, k), pm, QRectF(pm.rect()))
        p.restore()
        # el ratón que la trae: agarrado a su esquina, la suelta y se aparta
        mx, my = x + lado * 0.30 + rad * 0.55 * suelta, y + lado * 0.26 + rad * 0.45 * suelta
        s = rad * 0.40
        flecha = QPainterPath()
        for i, (a, b) in enumerate(((0, 0), (0, 0.86), (0.21, 0.67), (0.36, 1.0), (0.51, 0.93), (0.37, 0.61), (0.64, 0.61))):
            (flecha.moveTo if i == 0 else flecha.lineTo)(mx + a * s, my + b * s)
        flecha.closeSubpath()
        p.setOpacity(self._claro * entra * (1.0 - suelta))
        p.setPen(QPen(QColor(10, 12, 13), max(1.0, s * 0.075), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(flecha)
        p.setOpacity(self._claro)

    def _explotar(self, chispas=46):
        """Al apretar: una onda verde desde la esmeralda y chispas de oro y esmeralda."""
        self._onda = 0.0
        ahora = self._t_onda = time.monotonic()
        rnd = random.Random()
        for _ in range(chispas):
            ang = rnd.uniform(0, math.tau)
            vel = rnd.uniform(0.35, 1.25)
            col = QColor("#F6D27A") if rnd.random() < 0.45 else QColor("#5CF2B0")
            self._chispas.append((math.cos(ang) * vel, math.sin(ang) * vel, rnd.uniform(1.2, 3.2), col, ahora,
                                  rnd.uniform(0.7, 1.4)))

    def _caja(self, clave, w, h):
        img = self.img[clave]
        if img.isNull():
            return QRectF(0, 0, w, h)
        esc = min(w / img.width(), h / img.height())
        tw, th = img.width() * esc, img.height() * esc
        return QRectF((w - tw) / 2.0, (h - th) / 2.0, tw, th)

    def _escalada(self, clave, w, h):
        """La imagen ya escalada al tamaño (se escala una vez por tamaño, no en cada cuadro)."""
        dpr = self.devicePixelRatioF()
        k = (clave, w, h, dpr)
        if k not in self._cache:
            img = self.img[clave]
            if img.isNull():
                return None, QRectF()
            r = self._caja(clave, w, h)
            pm = QPixmap.fromImage(img.scaled(int(r.width() * dpr), int(r.height() * dpr), Qt.KeepAspectRatio,
                                              Qt.SmoothTransformation))
            pm.setDevicePixelRatio(dpr)
            self._cache = {kk: v for kk, v in self._cache.items() if kk[0] != clave}
            self._cache[k] = (pm, r)
        return self._cache[k]

    def _pintar_cuadro(self, p, cuadro, w, h, opacidad=1.0):
        img = cuadro[0]
        dpr = self.devicePixelRatioF()
        iw, ih = img.width() / dpr, img.height() / dpr
        p.setOpacity(opacidad * self._claro)
        if abs(iw - w) < 2.5 and abs(ih - h) < 2.5:     # mismo tamaño: se copia tal cual (rapido)
            p.drawImage(QRectF((w - iw) / 2.0, (h - ih) / 2.0, iw, ih), img)
        else:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(QRectF(0, 0, w, h), img)
        p.setOpacity(self._claro)

    def paintEvent(self, _):
        if self._viaja:                               # (24-dic, mejora 2933) lo pinta animacion.Fundido mientras viaja
            return
        p = QPainter(self)
        self._claro = llegando(p, self, 20)
        if self._claro > 0.0:
            self.pintar(p)
        self._claro = 1.0

    def pintar(self, p):
        """La pieza entera, del tamaño que tiene ahora, con el pincel que le den (el suyo o, de viaje, el de Fundido)."""
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        trabajando = self._trabajando()
        if self._apretado:
            p.translate(w / 2, h / 2)
            p.scale(0.985, 0.985)
            p.translate(-w / 2, -h / 2)
        ahora = time.monotonic()
        if self._cuadro is not None:                  # el video (y el de antes, desvaneciendose)
            fundido = (ahora - self._t_cambio) / self.CRUCE if self._previo is not None else 1.0
            # (mientras no llega el primer cuadro nuevo, `_previo` ES el que se ve: espera por él, a lo sumo 1,5 s)
            if self._previo is not None and fundido >= (1.0 if self._previo is not self._cuadro else 1.5 / self.CRUCE):
                self._previo = None
            if self._previo is not None and self._previo is not self._cuadro:
                self._pintar_cuadro(p, self._previo, w, h)
                self._pintar_cuadro(p, self._cuadro, w, h, min(1.0, max(0.0, fundido)))
            else:
                self._pintar_cuadro(p, self._cuadro, w, h)
            en_reposo = self._lazo == "reposo" and self._sonando == "reposo"
        else:                                         # la imagen quieta
            pm, r = self._escalada("trabajo" if trabajando else "inicio", w, h)
            if pm is None:
                return
            p.drawPixmap(r.topLeft(), pm)
            en_reposo = not trabajando
        ri = self._caja("inicio", w, h)
        cx, cy = ri.left() + ri.width() * self.CENTRO_I[0], ri.top() + ri.height() * self.CENTRO_I[1]
        rad = ri.width() * self.RADIO_I
        if en_reposo:                                 # la esmeralda respira (y brilla mas con el raton encima)
            a = 16 + 16 * (0.5 + 0.5 * math.sin(self._t * 2.2)) + (36 if self._sobre else 0)
            g = QRadialGradient(QPointF(cx, cy), rad * 1.35)
            g.setColorAt(0.0, QColor(90, 255, 180, int(a)))
            g.setColorAt(1.0, QColor(90, 255, 180, 0))
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.fillRect(QRectF(cx - rad * 1.4, cy - rad * 1.4, rad * 2.8, rad * 2.8), g)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        self._pintar_onda(p, cx, cy, rad, ahora)
        if self._inv >= 0 and en_reposo:
            self._pintar_invitacion(p, cx, cy, rad)
        if self._velo > 0.01:
            self._pintar_avance(p, w, h)

    def _pintar_onda(self, p, cx, cy, rad, ahora):
        if self._onda >= 0:                          # (24-dic) por tiempo: de viaje su reloj está parado y el aro salía quieto
            t = (ahora - self._t_onda) / 0.7
            self._onda = t if t <= 1.0 else -1.0
        if self._onda < 0 and not self._chispas:
            return
        p.setCompositionMode(QPainter.CompositionMode_Plus)
        if self._onda >= 0:                           # el anillo que se abre desde la esmeralda
            t = self._onda
            r = rad * (1.0 + 1.6 * (1 - (1 - t) ** 3))
            col = QColor(110, 255, 190, int(210 * (1 - t)))
            p.setPen(QPen(col, max(1.0, rad * 0.10 * (1 - t))))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(Qt.NoPen)
        for vx, vy, tam, col, t0, vida in self._chispas:
            t = (ahora - t0) / vida
            if t >= 1.0:
                continue
            d = rad * (0.6 + 2.1 * (1 - (1 - t) ** 2))
            x, y = cx + vx * d, cy + vy * d + rad * 0.5 * t * t
            c = QColor(col)
            c.setAlpha(int(255 * (1 - t)))
            p.setBrush(c)
            p.drawEllipse(QPointF(x, y), tam * (1 - 0.5 * t), tam * (1 - 0.5 * t))
            c.setAlpha(int(60 * (1 - t)))
            p.setBrush(c)
            p.drawEllipse(QPointF(x, y), tam * 3, tam * 3)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)

    def _pintar_avance(self, p, w, h):
        """Trabajando: el arco verde del avance y el porcentaje en la ventana verde."""
        r = self._caja("trabajo", w, h)
        cx, cy = r.left() + r.width() * self.CENTRO_T[0], r.top() + r.height() * self.CENTRO_T[1]
        rad = r.width() * self.RADIO_T
        f = 1.0 if self.estado == "hecho" else self._prog_visto
        p.setOpacity(self._velo * self._claro)
        caja = QRectF(cx - rad, cy - rad, rad * 2, rad * 2)
        grueso = max(3.0, r.width() * 0.022)
        p.setPen(QPen(QColor(0, 0, 0, 90), grueso, Qt.SolidLine, Qt.FlatCap))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(caja)
        if f > 0.002:
            col = QColor(ROJO) if self.estado == "error" else QColor("#36F0A0")
            halo = QColor(col)
            halo.setAlpha(70)
            p.setPen(QPen(halo, grueso * 2.4, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(caja, 90 * 16, int(-f * 360 * 16))
            p.setPen(QPen(col, grueso, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(caja, 90 * 16, int(-f * 360 * 16))
            if self.estado == "trabajando":           # la punta del arco brilla y late
                ang = math.radians(90 - f * 360)
                px_, py_ = cx + rad * math.cos(ang), cy - rad * math.sin(ang)
                lat = 0.5 + 0.5 * math.sin(self._t * 5.0)
                g = QRadialGradient(QPointF(px_, py_), grueso * (2.6 + 1.2 * lat))
                g.setColorAt(0.0, QColor(220, 255, 235, 230))
                g.setColorAt(0.35, QColor(54, 240, 160, 150))
                g.setColorAt(1.0, QColor(54, 240, 160, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(g)
                p.drawEllipse(QPointF(px_, py_), grueso * 4, grueso * 4)
        fuente = QFont(self.font())
        fuente.setPixelSize(max(12, int(rad * 0.62)))
        fuente.setWeight(QFont.Bold)
        texto = "%d%%" % int(round(f * 100))
        camino = QPainterPath()
        camino.addText(0, 0, fuente, texto)
        bb = camino.boundingRect()
        camino.translate(cx - bb.center().x(), cy - bb.center().y())
        p.fillPath(camino.translated(0, rad * 0.03), QColor(0, 0, 0, 110))
        p.fillPath(camino, QColor("#FFFFFF"))
        p.setOpacity(self._claro)


class Pasos(QWidget):
    """Los pasos del trabajo en una fila (como la maqueta): hecho (verde con palomita), activo (oro), pendiente.
    (1.6.0) Vivos: el activo late y lo rodea un arco que gira, una luz corre por la linea hacia el y, al quedar hecho,
    la palomita se dibuja con una onda verde."""
    POP = 0.7                                         # segundos de la onda y la palomita al quedar hecho

    def __init__(self, pasos, parent=None):
        super().__init__(parent)
        self.pasos = list(pasos)
        self.estado = {c: "pendiente" for c, _ in self.pasos}
        self._cuando = {}                             # clave -> cuando quedo hecho
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._reloj = QTimer(self, interval=CUADRO_MS)
        self._reloj.timeout.connect(self._tic)
        self.reescalar()

    def reescalar(self):
        self.setFixedHeight(px(118))
        self.update()

    def sizeHint(self):
        return QSize(px(1500), px(118))

    def reiniciar(self):
        self.estado = {c: "pendiente" for c, _ in self.pasos}
        self._cuando = {}
        self.update()

    def _marcar(self, clave, estado):
        if estado == "hecho" and self.estado.get(clave) != "hecho":
            self._cuando[clave] = time.monotonic()
        self.estado[clave] = estado

    def poner(self, clave, estado):
        if clave not in self.estado:
            return
        if estado == "activo":
            for c, _ in self.pasos:
                if c == clave:
                    break
                if self.estado[c] in ("pendiente", "activo"):
                    self._marcar(c, "hecho")
        self._marcar(clave, estado)
        if not self._reloj.isActive():
            self._reloj.start()
        self.update()

    def activo(self):
        return next((c for c, _ in self.pasos if self.estado[c] == "activo"), None)

    def poner_detalles(self, detalles):
        """(23-nov) La misma API que barra_qml.PasosQML; la fila de widgets (si QML no carga) solo lo guarda: el
        detalle de cada paso va como ayuda al pasar el raton."""
        self.detalles = detalles
        self.setToolTip("\n".join("%s: %s %s" % (n, (detalles.get(c) or {}).get("detalle", ""),
                                                  (detalles.get(c) or {}).get("tiempo", "")) for c, n in self.pasos))

    def _anima(self):
        ahora = time.monotonic()
        return "activo" in self.estado.values() or any(ahora - t < self.POP for t in self._cuando.values())

    def _tic(self):
        if not self._anima():
            self._reloj.stop()
        if self.isVisible() and not self.window().isMinimized():
            self.update()

    def showEvent(self, e):
        super().showEvent(e)
        if self._anima():
            self._reloj.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = len(self.pasos)
        if not n:
            return
        ahora = time.monotonic()
        w = float(self.width())
        margen = px(80)
        xs = [margen + (w - 2 * margen) * i / max(1, n - 1) for i in range(n)]
        r = float(px(25))
        y = r + px(4)
        for i in range(n - 1):
            a, b = self.estado[self.pasos[i][0]], self.estado[self.pasos[i + 1][0]]
            x0, x1 = xs[i] + r, xs[i + 1] - r
            if a == "hecho" and b == "activo":
                g = QLinearGradient(xs[i], 0, xs[i + 1], 0)
                g.setColorAt(0.0, QColor(ESMERALDA))
                g.setColorAt(1.0, QColor(ORO))
                p.setPen(QPen(g, px(4)))
                p.drawLine(QPointF(x0, y), QPointF(x1, y))
                u = (ahora % 1.4) / 1.4                   # una luz corre por la linea hacia el paso activo
                lx = x0 + (x1 - x0) * _suave(u)
                luz = QRadialGradient(QPointF(lx, y), px(16))
                luz.setColorAt(0.0, QColor(255, 244, 205, int(235 * (1 - u * 0.4))))
                luz.setColorAt(0.4, QColor(240, 200, 100, 110))
                luz.setColorAt(1.0, QColor(240, 200, 100, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(luz)
                p.drawEllipse(QPointF(lx, y), px(16), px(16))
                continue
            if a == "hecho":
                p.setPen(QPen(QColor(ESMERALDA), px(4)))
            else:
                p.setPen(QPen(QColor(150, 165, 175, 110), px(3)))
            p.drawLine(QPointF(x0, y), QPointF(x1, y))
        f = QFont(self.font())
        f.setPixelSize(px(32))
        f.setWeight(QFont.Medium)
        p.setFont(f)
        for i, (clave, texto) in enumerate(self.pasos):
            e, x = self.estado[clave], xs[i]
            caja = QRectF(x - r, y - r, 2 * r, 2 * r)
            if e == "hecho":
                k = min(1.0, (ahora - self._cuando.get(clave, 0.0)) / self.POP)
                esc = 1.0 + 0.28 * math.sin(math.pi * k) * (1 - k)
                if k < 1.0:                               # la onda verde al quedar hecho
                    p.setPen(QPen(QColor(54, 240, 160, int(200 * (1 - k))), max(1.0, px(4) * (1 - k))))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(QPointF(x, y), r * (1 + 1.3 * k), r * (1 + 1.3 * k))
                halo = QRadialGradient(QPointF(x, y), r * 1.7)
                halo.setColorAt(0.0, QColor(34, 196, 126, 90))
                halo.setColorAt(1.0, QColor(34, 196, 126, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(halo)
                p.drawEllipse(QPointF(x, y), r * 1.7, r * 1.7)
                rc = QRectF(x - r * esc, y - r * esc, 2 * r * esc, 2 * r * esc)
                p.setBrush(_degradado_verde(rc))
                p.drawEllipse(rc)
                p.setPen(QPen(QColor("#FFFFFF"), max(2.0, px(5)), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                pts = [QPointF(x - 0.42 * r, y + 0.02 * r), QPointF(x - 0.10 * r, y + 0.32 * r),
                       QPointF(x + 0.44 * r, y - 0.30 * r)]
                trazo = min(1.0, k * 1.8)                 # la palomita se dibuja
                l1 = math.hypot(pts[1].x() - pts[0].x(), pts[1].y() - pts[0].y())
                l2 = math.hypot(pts[2].x() - pts[1].x(), pts[2].y() - pts[1].y())
                hasta = trazo * (l1 + l2)
                pal = QPainterPath(pts[0])
                if hasta <= l1:
                    pal.lineTo(pts[0] + (pts[1] - pts[0]) * (hasta / l1))
                else:
                    pal.lineTo(pts[1])
                    pal.lineTo(pts[1] + (pts[2] - pts[1]) * ((hasta - l1) / l2))
                p.drawPath(pal)
            elif e == "activo":
                lat = 0.5 + 0.5 * math.sin(ahora * 4.0)
                rh = r * (1.6 + 0.4 * lat)
                halo = QRadialGradient(QPointF(x, y), rh)
                halo.setColorAt(0.0, QColor(226, 176, 79, int(90 + 70 * lat)))
                halo.setColorAt(1.0, QColor(226, 176, 79, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(halo)
                p.drawEllipse(QPointF(x, y), rh, rh)
                p.setPen(QPen(QColor(ORO), max(2.0, px(5))))
                p.setBrush(QColor(28, 24, 12))
                p.drawEllipse(caja)
                giro = int(-(ahora * 360.0 / 1.6) % 360 * 16)   # un arco claro gira alrededor
                ra = r * 1.36
                p.setPen(QPen(QColor(255, 226, 150, 220), max(1.5, px(3)), Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(x - ra, y - ra, 2 * ra, 2 * ra), giro, 80 * 16)
                p.setPen(QPen(QColor(255, 226, 150, 80), max(1.5, px(3)), Qt.SolidLine, Qt.RoundCap))
                p.drawArc(QRectF(x - ra, y - ra, 2 * ra, 2 * ra), giro + 180 * 16, 50 * 16)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#F3CF7A"))
                rd = r * (0.36 + 0.10 * lat)
                p.drawEllipse(QPointF(x, y), rd, rd)
            elif e == "error":
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(ROJO))
                p.drawEllipse(caja)
            else:
                p.setPen(QPen(QColor(150, 165, 175, 160), max(1.5, px(4))))
                p.setBrush(QColor(16, 30, 38))
                p.drawEllipse(caja)
            p.setPen(QColor(ORO) if e == "activo" else QColor(TEXTO) if e == "hecho" else
                     QColor(ROJO) if e == "error" else QColor(AZULADO))
            p.drawText(QRectF(x - px(150), y + r + px(10), px(300), px(50)), Qt.AlignHCenter | Qt.AlignTop, texto)



def con_tiempo(fila, estado, texto):
    """(8-dic, mejora 73) Lo que tardó CADA versión en su tarjeta: «Listo · 2:05» = su armado (de «Armando» a
    «Armada») + su render (del primer % a «Listo»), sin la espera en cola. Lo usan las dos tarjetas (Qt y QML)."""
    ahora = time.monotonic()
    t = fila.__dict__.setdefault("_tiempos", {})
    if estado == "armando":
        t.setdefault("arm", ahora)
    elif estado == "armada" and "arm" in t:
        t.setdefault("d_arm", ahora - t["arm"])
    elif estado == "render":
        t.setdefault("ren", ahora)
    elif estado == "listo" and "arm" in t and "d" not in t:
        d_arm = t.get("d_arm", t.get("ren", ahora) - t["arm"])
        t["d"] = d_arm + (ahora - t["ren"] if "ren" in t else 0.0)
    if estado == "listo" and t.get("d", 0) >= 1 and "·" not in texto:
        d = int(round(t["d"]))
        texto = "%s · %d:%02d" % (texto, d // 60, d % 60)
    return texto

class _FilaVersion(QWidget):
    """Una version en el avance (como la maqueta): claqueta, «15 min · 62% · plano 87 de 140», barra y palomita.
    (1.6.0) Viva: la barra avanza suave con un brillo que la recorre, «Armando…» sin porcentaje es una luz que va y
    viene, y la palomita aparece con un rebote."""

    def __init__(self, etiqueta, parent=None):
        super().__init__(parent)
        self.etiqueta = etiqueta
        self.estado, self.pct, self.texto, self.detalle = "cola", 0.0, "En cola", ""
        self.ultima = False
        self._visto, self._t_listo = 0.0, -10.0
        self._reloj = QTimer(self, interval=CUADRO_MS)
        self._reloj.timeout.connect(self._tic)
        self.reescalar()

    def reescalar(self):
        self.setFixedHeight(px(82))
        self.update()

    def poner(self, estado, texto, pct=None, detalle=""):
        if estado == "listo" and self.estado != "listo":
            self._t_listo = time.monotonic()
        import i18n                              # (8-dic, mejora 68)
        texto = i18n.traducir(con_tiempo(self, estado, texto))
        self.estado, self.texto, self.detalle = estado, texto, detalle or ""
        if pct is not None:
            self.pct = max(0.0, min(1.0, pct))
        if not self._reloj.isActive():
            self._reloj.start()
        self.update()

    def _meta(self):
        return 1.0 if self.estado in ("listo", "armada") else self.pct if self.estado in ("render", "armando") else 0.0

    def _anima(self):
        return (abs(self._meta() - self._visto) > 0.002 or self.estado in ("render", "armando")
                or time.monotonic() - self._t_listo < 0.6)

    def _tic(self):
        meta = self._meta()
        self._visto = meta if meta < self._visto else self._visto + (meta - self._visto) * 0.05    # (a 60 por segundo)
        if not self._anima():
            self._reloj.stop()
        if self.isVisible() and not self.window().isMinimized():
            self.update()

    def showEvent(self, e):
        super().showEvent(e)
        if self._anima():
            self._reloj.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        ahora = time.monotonic()
        p.drawPixmap(QPointF(px(26), (h - px(50)) / 2), icono("claqueta", "#C9D6DA", px(50)))
        f = QFont(self.font())
        f.setPixelSize(px(34))
        f.setWeight(QFont.Medium)
        fb = QFont(f)
        fb.setWeight(QFont.Bold)
        nombre = self.etiqueta.replace("min", " min").replace("VERTICAL", "Vertical")
        partes = [(nombre, f, TEXTO), ("  ·  ", f, TEXTO)]
        if self.estado in ("listo", "armada"):
            partes.append((self.texto, f, VERDE_TXT))
        elif self.estado == "render":
            partes.append((self.texto, fb, TEXTO))
            if self.detalle:
                partes += [("  ·  ", f, TEXTO), (self.detalle, f, AZULADO)]
        elif self.estado == "error":
            partes.append((self.texto, f, ROJO))
        elif self.estado == "armando":
            partes.append((self.texto, f, ORO))
        else:
            partes.append((self.texto, f, AZULADO))
        x = float(px(110))
        for txt, fuente, col in partes:
            p.setFont(fuente)
            p.setPen(QColor(col))
            p.drawText(QRectF(x, 0, w, h), Qt.AlignVCenter | Qt.AlignLeft, txt)
            x += QFontMetricsF(fuente).horizontalAdvance(txt)
        barra = QRectF(w * 0.40, h / 2 - px(8), w * 0.50, px(16))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(120, 140, 150, 70))
        p.drawRoundedRect(barra, barra.height() / 2, barra.height() / 2)
        llena = self._visto
        if self.estado == "armando" and self.pct <= 0.001:  # sin porcentaje: una luz dorada que va y viene
            u = 0.5 + 0.5 * math.sin(ahora * 2.4)
            ancho = barra.width() * 0.22
            seg = QRectF(barra.left() + (barra.width() - ancho) * u, barra.top(), ancho, barra.height())
            g = QLinearGradient(seg.topLeft(), seg.topRight())
            g.setColorAt(0.0, QColor(226, 176, 79, 0))
            g.setColorAt(0.5, QColor(246, 210, 122, 230))
            g.setColorAt(1.0, QColor(226, 176, 79, 0))
            p.setBrush(g)
            p.drawRoundedRect(seg, seg.height() / 2, seg.height() / 2)
        elif llena > 0:
            lr = QRectF(barra.left(), barra.top(), max(barra.height(), barra.width() * llena), barra.height())
            g = QLinearGradient(lr.topLeft(), lr.bottomLeft())
            g.setColorAt(0.0, QColor("#FFFFFF"))
            g.setColorAt(1.0, QColor("#CDD3D6"))
            p.setBrush(g)
            p.drawRoundedRect(lr, lr.height() / 2, lr.height() / 2)
            if self.estado in ("render", "armando"):   # un brillo recorre lo ya hecho
                u = (ahora % 1.8) / 1.8
                bw = max(lr.height() * 4, lr.width() * 0.25)
                xc = lr.left() - bw + (lr.width() + 2 * bw) * u
                brillo = QLinearGradient(QPointF(xc - bw, 0), QPointF(xc + bw, 0))
                brillo.setColorAt(0.0, QColor(255, 255, 255, 0))
                brillo.setColorAt(0.5, QColor(255, 255, 255, 120))
                brillo.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(brillo)
                p.drawRoundedRect(lr, lr.height() / 2, lr.height() / 2)
                pu = QRadialGradient(QPointF(lr.right() - lr.height() / 2, lr.center().y()), lr.height() * 1.6)
                pu.setColorAt(0.0, QColor(200, 255, 225, int(150 + 80 * math.sin(ahora * 5))))
                pu.setColorAt(1.0, QColor(59, 238, 159, 0))
                p.setBrush(pu)
                p.drawEllipse(QPointF(lr.right() - lr.height() / 2, lr.center().y()), lr.height() * 1.6,
                              lr.height() * 1.6)
        if self.estado == "listo":                     # la palomita aparece con un rebote
            k = min(1.0, (ahora - self._t_listo) / 0.5)
            esc = (1.0 + 0.35 * math.sin(math.pi * k) * (1 - k)) if k < 1.0 else 1.0
            lado = px(44)
            c = QPointF(w - px(80) + lado / 2.0, h / 2.0)
            p.save()
            p.translate(c)
            p.scale(max(0.01, esc * min(1.0, k * 3)), max(0.01, esc * min(1.0, k * 3)))
            p.drawPixmap(QPointF(-lado / 2.0, -lado / 2.0), icono("check", "#2FD98F", lado))
            p.restore()
        if not self.ultima:
            p.setPen(QPen(QColor(255, 255, 255, 26), 1))
            p.drawLine(QPointF(px(0), h - 0.5), QPointF(w - px(0), h - 0.5))


class Versiones(QFrame):
    """El avance de cada version mientras trabaja, la hora en que termina y «Cancelar» (como la maqueta)."""
    cancelar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("vidrio")
        v = QVBoxLayout(self)
        v.setContentsMargins(px(44), px(16), px(40), px(26))
        v.setSpacing(0)
        self._filas_lay = QVBoxLayout()
        self._filas_lay.setSpacing(0)
        v.addLayout(self._filas_lay)
        v.addWidget(separador_h())
        pie = QHBoxLayout()
        pie.setContentsMargins(px(6), px(24), 0, 0)
        pie.setSpacing(px(20))
        self.l_reloj = QLabel()
        self.l_reloj.setPixmap(icono("reloj", ORO, px(46)))
        pie.addWidget(self.l_reloj)
        self.l_eta = QLabel("", objectName="eta_t")
        self.l_eta.setTextFormat(Qt.RichText)
        pie.addWidget(self.l_eta, 1)
        self.b_cancelar = QPushButton("Cancelar", objectName="cancelar")
        self.b_cancelar.setCursor(Qt.PointingHandCursor)
        self.b_cancelar.clicked.connect(self.cancelar.emit)
        pie.addWidget(self.b_cancelar)
        v.addLayout(pie)
        self.filas = {}

    def poner_versiones(self, etiquetas):
        for f in self.filas.values():
            f.setParent(None)
            f.deleteLater()
        self.filas = {}
        for e in etiquetas:
            f = _FilaVersion(e)
            self._filas_lay.addWidget(f)
            self.filas[e] = f
        for i, f in enumerate(self.filas.values()):
            f.ultima = i == len(self.filas) - 1
        self.b_cancelar.setEnabled(True)
        self.b_cancelar.setText("Cancelar")

    def poner(self, etiqueta, estado, texto, pct=None, detalle=""):
        f = self.filas.get(etiqueta)
        if f is not None:
            f.poner(estado, texto, pct, detalle)

    def poner_eta(self, html):
        self.l_eta.setText(html)


@reloj_a_la_vista
class Pila(QWidget):
    """Tres fotos en abanico (como la maqueta): la de adelante grande a la izquierda y dos detras, giradas."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.fotos = []
        self._t_abre = -10.0                          # (1.6.0) al llegar las fotos se abren en abanico
        self._reloj = QTimer(self, interval=CUADRO_MS)       # y despues flotan suave, cada una a su ritmo
        self._reloj.timeout.connect(self._tic)
        self._t_pinto = 0.0
        self.reescalar()

    FLOTAR_MS = 66      # (1.9.12, MEDIDO: 4 pilas a 60 por segundo = 221 pintadas/s y 59 % de un nucleo con Material
    # quieto) flotar es lentisimo (3 px en 7 s): a 15 por segundo se ve igual; el abanico al abrirse si va a 60. Sin
    # uso (en_uso) se quedan quietas.

    def _tic(self):
        if not self.isVisible() or self.window().isMinimized():
            return
        ahora = time.monotonic()
        if ahora - self._t_abre < 0.8:
            self.update()
        elif ahora - self._t_pinto >= self.FLOTAR_MS / 1000.0 and en_uso(self):
            self._t_pinto = ahora
            self.update()

    k = 1.0             # (1.9.12) la ventana angosta la encoge para que Material no se corte (Ventana._ajustar_pilas)

    def encoger(self, k):
        k = max(0.3, min(1.0, float(k)))
        if abs(k - self.k) > 0.004:
            self.k = k
            self.reescalar()

    def reescalar(self):
        self.setFixedSize(max(8, int(px(340) * self.k)), max(8, int(px(178) * self.k)))
        self.update()

    def poner(self, pixmaps):
        nuevas = [x for x in pixmaps if x is not None and not x.isNull()][:3]
        if len(nuevas) != len(self.fotos):
            self._t_abre = time.monotonic()
        self.fotos = nuevas
        self.update()

    def _foto(self, p, pm, cx, cy, w, h, ang):
        p.save()
        p.translate(cx, cy)
        p.rotate(ang)
        r = QRectF(-w / 2, -h / 2, w, h)
        sombra = QPainterPath()
        sombra.addRoundedRect(r.translated(px(6), px(8)), px(10), px(10))
        p.fillPath(sombra, QColor(0, 0, 0, 110))
        marco = QPainterPath()
        marco.addRoundedRect(r, px(10), px(10))
        p.fillPath(marco, QColor("#F4F6F7") if pm is not None else QColor(24, 44, 54))
        dentro = QPainterPath()
        borde = px(5)
        dentro.addRoundedRect(r.adjusted(borde, borde, -borde, -borde), px(7), px(7))
        p.setClipPath(dentro)
        if pm is not None:
            esc = max((w - 2 * borde) / pm.width(), (h - 2 * borde) / pm.height())
            tw, th = pm.width() * esc, pm.height() * esc
            p.drawPixmap(QRectF(-tw / 2, -th / 2, tw, th), pm, QRectF(pm.rect()))
        else:
            p.fillRect(r, QColor(16, 32, 40))
        p.restore()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        fotos = list(self.fotos) + [None] * (3 - len(self.fotos))
        W, H = float(self.width()), float(self.height())
        fw, fh = W * 0.70, H * 0.86                   # la de adelante
        ahora = time.monotonic()
        k = 1.0 - (1.0 - min(1.0, max(0.0, (ahora - self._t_abre) / 0.7))) ** 3   # 0 = juntas, 1 = en abanico
        ondas = [math.sin(ahora * v + f) for v, f in ((0.9, 0.0), (0.75, 2.1), (0.6, 4.2))]
        self._foto(p, fotos[2], W * (0.38 + 0.42 * k), H * 0.52 + ondas[2] * px(3), fw * 0.62, fh * 0.80,
                   -3 + 12 * k + ondas[2] * 1.2)
        self._foto(p, fotos[1], W * (0.38 + 0.32 * k), H * 0.51 + ondas[1] * px(3), fw * 0.66, fh * 0.86,
                   -3 + 8 * k + ondas[1] * 1.0)
        self._foto(p, fotos[0], W * 0.38, H * 0.50 + ondas[0] * px(2), fw, fh, -3 + ondas[0] * 0.6)


@reloj_a_la_vista
class BarraUso(QWidget):
    """Barra dorada (y gruesa, como la maqueta) de lo que ocupa la cache."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.frac = self._visto = 0.0                 # (1.6.0) la barra se llena suave y un brillo la recorre
        self._reloj = QTimer(self, interval=CUADRO_MS)
        self._reloj.timeout.connect(self._tic)
        self.reescalar()

    def _tic(self):
        if not self.isVisible() or self.window().isMinimized():
            return
        self._visto += (self.frac - self._visto) * 0.05      # (a 60 por segundo)
        if abs(self.frac - self._visto) > 0.001 or (time.monotonic() % 5.0 < 1.3 and en_uso(self)):
            self.update()

    def reescalar(self):
        self.setFixedHeight(px(32))
        self.update()

    def poner(self, frac):
        self.frac = max(0.0, min(1.0, float(frac)))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0, 1, 0, -1)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(120, 140, 150, 70))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        if self._visto > 0.001:
            lr = QRectF(r.left(), r.top(), max(r.height(), r.width() * self._visto), r.height())
            g = QLinearGradient(lr.topLeft(), lr.bottomLeft())
            g.setColorAt(0.0, QColor("#FBD772"))
            g.setColorAt(1.0, QColor("#D69A2D"))
            p.setBrush(g)
            p.drawRoundedRect(lr, lr.height() / 2, lr.height() / 2)
            u = (time.monotonic() % 5.0) / 1.3
            if u < 1.0:
                bw = max(lr.height() * 3, lr.width() * 0.3)
                xc = lr.left() - bw + (lr.width() + 2 * bw) * _suave(u)
                luz = QLinearGradient(QPointF(xc - bw, 0), QPointF(xc + bw, 0))
                luz.setColorAt(0.0, QColor(255, 255, 255, 0))
                luz.setColorAt(0.5, QColor(255, 250, 230, 140))
                luz.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(luz)
                p.drawRoundedRect(lr, lr.height() / 2, lr.height() / 2)


class FondoPagina(QWidget):
    """Ajustes: el bodegon de la maqueta (claqueta, camara, rosa, tiara, anillos) abajo a la izquierda. (1.6.0) Recortado
    en Higgsfield (recursos/ajustes_bodegon.png) sobre el cielo que se mueve, y vivo: brillos en el oro, la tiara y
    la lente (recursos/animaciones/bodegon.mp4, con su mascara). Sin el video, el recorte quieto."""
    LIENZO = (2048.0, 1360.0)                         # la maqueta de Ajustes
    CAJA = (0.0, 242.0, 624.0, 1054.0)                # donde esta el bodegon en la maqueta

    def __init__(self, ruta, parent=None):
        super().__init__(parent)
        self.img = QImage(ruta) if ruta and os.path.isfile(ruta) else QImage()
        self._cache = None
        self._peli = self._cuadro = None
        self._t_tam = QTimer(self, singleShot=True, interval=350)
        self._t_tam.timeout.connect(self._video)
        self._reloj = QTimer(self, interval=200)
        self._reloj.timeout.connect(self._tic)
        self._reloj.start()

    def _caja(self):
        """El lugar del bodegon como lo ponia la imagen de la maqueta: cubriendo la pagina, anclada abajo."""
        W, H = float(self.width()), float(self.height())
        esc = max(W / self.LIENZO[0], H / self.LIENZO[1])
        x, y, w, h = self.CAJA
        return QRectF(x * esc, H - self.LIENZO[1] * esc + y * esc, w * esc, h * esc)

    def _tic(self):
        if self._peli is not None:
            ver = self.isVisible() and not self.window().isMinimized()
            self._peli.pausar(not ver)
            self._peli.lento(not self.window().isActiveWindow())

    def showEvent(self, e):
        super().showEvent(e)
        if self._peli is None:
            QTimer.singleShot(400, self._video)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._peli is not None:
            self._t_tam.start()

    def _video(self):
        if self.img.isNull():                         # (26-nov) sin bodegon (la persona lo quito): tampoco su video
            return
        ruta = animacion.ruta("bodegon.mp4")
        if not ruta:
            return
        if self._peli is None:
            self._peli = animacion.Pelicula(self._al_cuadro, None, self)
        r, dpr = self._caja(), self.devicePixelRatioF()
        w, h = int(r.width() * dpr) // 2 * 2, int(r.height() * dpr) // 2 * 2
        if self._peli.ruta and self._peli.tam == (w, h):
            return
        self._peli.reproducir(ruta, w, h, fps=24, bucle=True, alfa=True)

    def _al_cuadro(self, img, datos):
        self._cuadro = (img, datos)
        self.update(self._caja().toAlignedRect().adjusted(-2, -2, 2, 2))

    def paintEvent(self, _):
        r = self._caja()
        p = QPainter(self)
        if self._cuadro is not None:
            img = self._cuadro[0]
            dpr = self.devicePixelRatioF()
            if abs(img.width() / dpr - r.width()) < 2.5 and abs(img.height() / dpr - r.height()) < 2.5:
                p.drawImage(QRectF(r.left(), r.top(), img.width() / dpr, img.height() / dpr), img)
            else:
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                p.drawImage(r, img)
            return
        if self.img.isNull():
            return
        dpr = self.devicePixelRatioF()
        clave = (self.width(), self.height(), dpr)
        if self._cache is None or self._cache[0] != clave:
            pm = QPixmap.fromImage(self.img.scaled(int(r.width() * dpr), int(r.height() * dpr), Qt.IgnoreAspectRatio,
                                                   Qt.SmoothTransformation))
            pm.setDevicePixelRatio(dpr)
            self._cache = (clave, pm)
        p.drawPixmap(r.topLeft(), self._cache[1])


@reloj_a_la_vista
class VistaTitulo(QWidget):
    """La vista previa en vivo del titulo (Textos), como la maqueta: la foto de fondo y, a la derecha, el nombre en
    letra de los titulos (Great Vibes) en oro, el adorno y la frase en mayusculas espaciadas."""
    _familias = None

    def __init__(self, carpeta_fuentes, parent=None):
        super().__init__(parent)
        self.carpeta = carpeta_fuentes
        self.fondo = None
        self.modo = "titulo"
        self.textos = {}
        self.setMinimumSize(320, 200)
        sp = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        # (1.6.0) viva, como el titulo en el video: la foto con un zoom lento (Ken Burns) y el texto que aparece
        self._t_modo = time.monotonic()
        self._base = None                             # (ancho, alto, dpr, QPixmap) la foto ya escalada
        self._reloj = QTimer(self, interval=33)
        self._reloj.timeout.connect(self._tic)

    def _tic(self):
        if self.isVisible() and not self.window().isMinimized() and en_uso(self):
            self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self._t_modo = time.monotonic()               # al entrar a Textos el titulo aparece

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return int(w * 0.625)                         # 1312 x 820 en la maqueta

    def _fuentes(self):
        if VistaTitulo._familias is None:
            fid = QFontDatabase.addApplicationFont(os.path.join(self.carpeta, "GreatVibes-Regular.ttf"))
            fam = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
            VistaTitulo._familias = (fam[0] if fam else "Segoe Script", "Georgia")
        return VistaTitulo._familias

    def poner_fondo(self, pm):
        self.fondo = pm if pm is not None and not pm.isNull() else None
        self._base = None
        self._t_modo = time.monotonic()
        self.update()

    def poner(self, modo=None, **textos):
        if modo and modo != self.modo:
            self._t_modo = time.monotonic()           # otro titulo: aparece de nuevo
        if modo:
            self.modo = modo
        self.textos.update(textos)
        self.update()

    def _oro(self, p, texto, fuente, cx, cy, ancho_max):
        camino = QPainterPath()
        camino.addText(0, 0, fuente, texto)
        caja = camino.boundingRect()
        esc = min(1.0, ancho_max / max(1.0, caja.width()))
        p.save()
        p.translate(cx - caja.center().x() * esc, cy - caja.center().y() * esc)
        p.scale(esc, esc)
        g = QLinearGradient(0, caja.top(), 0, caja.bottom())
        g.setColorAt(0.0, QColor("#FFF3D2"))
        g.setColorAt(0.45, QColor("#EFC979"))
        g.setColorAt(1.0, QColor("#B9862F"))
        p.setPen(Qt.NoPen)
        p.fillPath(camino.translated(2, 3), QColor(0, 0, 0, 90))
        p.fillPath(camino, g)
        u = (time.monotonic() - self._t_modo - 0.5) % 7.0 / 1.6     # una luz cruza el nombre cada 7 s
        if 0.0 < u < 1.0:
            u = _suave(u)
            bw = caja.height() * 0.6
            xc = caja.left() - bw + (caja.width() + 2 * bw) * u
            yc = caja.center().y()
            luz = QLinearGradient(QPointF(xc - bw, yc - bw * 0.4), QPointF(xc + bw, yc + bw * 0.4))
            luz.setColorAt(0.0, QColor(255, 250, 230, 0))
            luz.setColorAt(0.5, QColor(255, 252, 240, 200))
            luz.setColorAt(1.0, QColor(255, 250, 230, 0))
            p.fillPath(camino, luz)
        p.restore()

    def _caps(self, p, texto, fuente, cx, cy, color=ORO_CLARO, espacio=175):
        f = QFont(fuente)
        f.setLetterSpacing(QFont.PercentageSpacing, espacio)
        p.setFont(f)
        p.setPen(QColor(color))
        p.drawText(QRectF(cx - self.width(), cy - 40, self.width() * 2, 80), Qt.AlignCenter, texto)

    def _flor(self, p, cx, cy, k, ancho):
        p.setPen(QPen(QColor(226, 176, 79, 200), max(1.0, k * 0.06)))
        p.drawLine(QPointF(cx - ancho, cy), QPointF(cx - k * 0.9, cy))
        p.drawLine(QPointF(cx + k * 0.9, cy), QPointF(cx + ancho, cy))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#EBC271"))
        for ang in (-35, 0, 35):                      # tres petalos (la flor de lis de la maqueta)
            p.save()
            p.translate(cx, cy + k * 0.15)
            p.rotate(ang)
            petalo = QPainterPath()
            petalo.moveTo(0, 0)
            petalo.cubicTo(-k * 0.28, -k * 0.35, -k * 0.12, -k * 0.75, 0, -k * 0.85)
            petalo.cubicTo(k * 0.12, -k * 0.75, k * 0.28, -k * 0.35, 0, 0)
            p.drawPath(petalo)
            p.restore()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        marco = QPainterPath()
        marco.addRoundedRect(r, px(22), px(22))
        p.setClipPath(marco)
        ahora = time.monotonic()
        if self.fondo is not None:
            dpr = self.devicePixelRatioF()
            if self._base is None or self._base[:3] != (self.width(), self.height(), dpr):
                pm = self.fondo                       # la foto escalada una vez (con margen para el zoom)
                esc = max(r.width() / pm.width(), r.height() / pm.height()) * 1.10
                base = pm.scaled(int(pm.width() * esc * dpr), int(pm.height() * esc * dpr), Qt.KeepAspectRatio,
                                 Qt.SmoothTransformation)
                base.setDevicePixelRatio(dpr)
                self._base = (self.width(), self.height(), dpr, base)
            base = self._base[3]
            bw, bh = base.width() / dpr, base.height() / dpr
            u = 0.5 - 0.5 * math.cos(ahora * math.tau / 16.0)          # ida y vuelta en 16 s
            z = (1.0 + 0.09 * u) / 1.10                                 # de 100 % a 109 % de la vista
            tw, th = bw * z, bh * z
            dx, dy = (r.width() - tw) / 2 + (tw - r.width()) * 0.25 * (u - 0.5), (r.height() - th) / 2
            p.drawPixmap(QRectF(dx, dy, tw, th), base, QRectF(base.rect()))
        else:
            g = QLinearGradient(0, 0, 0, r.height())
            g.setColorAt(0.0, QColor("#2A1A22"))
            g.setColorAt(1.0, QColor("#0B0F14"))
            p.fillRect(r, g)
        # el lado del titulo un poco mas oscuro para que se lea (como el velo de los titulos del video)
        vel = QLinearGradient(0, 0, r.width(), 0)
        vel.setColorAt(0.0, QColor(0, 0, 0, 0))
        vel.setColorAt(0.40, QColor(0, 0, 0, 90))     # (18-nov) sobre una foto clara del evento la frase no se leia
        vel.setColorAt(1.0, QColor(0, 0, 0, 175))
        p.fillRect(r, vel)
        script, serif = self._fuentes()
        h, w = r.height(), r.width()
        cx = w * 0.69
        fs = QFont(script)
        fs.setPixelSize(max(20, int(h * 0.30)))
        fsub = QFont(serif)
        fsub.setPixelSize(max(9, int(h * 0.052)))
        t = self.textos
        k = 1.0 - (1.0 - min(1.0, max(0.0, (ahora - self._t_modo) / 1.1))) ** 3   # el texto aparece (1,1 s)
        p.translate(0, (1.0 - k) * h * 0.035)
        p.setOpacity(k)
        esp = 120 + 55 * k                            # las mayusculas se abren al aparecer
        flor = w * 0.14 * (0.15 + 0.85 * k)           # y las lineas de la flor crecen desde el centro
        if self.modo == "capitulo":
            self._caps(p, (t.get("capitulo_n") or "CAPÍTULO I").upper(), fsub, cx, h * 0.33, espacio=esp)
            self._oro(p, t.get("capitulo") or "Los preparativos", fs, cx, h * 0.52, w * 0.56)
        elif self.modo == "gracias":
            self._oro(p, "Gracias", fs, cx, h * 0.44, w * 0.56)
            self._flor(p, cx, h * 0.585, h * 0.03, flor)
            fg = QFont(fsub)
            fg.setPixelSize(max(8, int(h * 0.036)))
            self._caps(p, (t.get("gracias") or "").upper(), fg, cx, h * 0.66, espacio=esp)
        elif self.modo == "final":
            self._oro(p, t.get("nombre") or "Valeria", fs, cx, h * 0.44, w * 0.56)
            self._flor(p, cx, h * 0.585, h * 0.03, flor)
            self._caps(p, t.get("fecha") or "", fsub, cx, h * 0.66, espacio=esp)
        else:
            self._oro(p, t.get("nombre") or "Valeria", fs, cx, h * 0.44, w * 0.58)
            self._flor(p, cx, h * 0.585, h * 0.03, flor)
            self._caps(p, (t.get("frase") or "").upper(), fsub, cx, h * 0.66, espacio=esp)
        p.setOpacity(1.0)
        p.resetTransform()
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), px(22), px(22))


# ---------------------------------------------------------------------------------------------------------------- (1.7.8)
def aparecer_en_cascada(widgets, paso_ms=40, ms=220, al_final=None):
    """(15-dic, mejora 1143) Widgets CHICOS (las pestañas, ~150x40) aparecen uno tras otro con fundido. Cada uno lleva
    su QGraphicsOpacityEffect solo mientras entra y se le quita al terminar (nada pintando de más). Con «quieto», ya."""
    from PySide6.QtWidgets import QGraphicsOpacityEffect
    ws = [w for w in widgets if w.graphicsEffect() is None]
    if quieto() or not ws:
        if al_final is not None:
            al_final()
        return
    for w in ws:
        ef = QGraphicsOpacityEffect(w)
        ef.setOpacity(0.0)
        w.setGraphicsEffect(ef)

    def uno(k, w):
        try:
            ef = w.graphicsEffect()
        except RuntimeError:                     # ya borrado
            return
        if ef is None:
            return
        a = QVariantAnimation(w, startValue=0.0, endValue=1.0, duration=ms,
                              easingCurve=QEasingCurve(QEasingCurve.OutCubic))
        a.valueChanged.connect(lambda v: ef.setOpacity(float(v)))

        def fin():
            if w.graphicsEffect() is ef:
                w.setGraphicsEffect(None)
            if k == len(ws) - 1 and al_final is not None:
                al_final()
        a.finished.connect(fin)
        a.start(QVariantAnimation.DeleteWhenStopped)
    for k, w in enumerate(ws):
        QTimer.singleShot(paso_ms * k, lambda k=k, w=w: uno(k, w))


class BotonLogo(QPushButton):
    """(15-dic, mejora 1042) El logo de arriba como botón que responde: con el ratón encima se aclara (180 ms) y al
    apretarlo se hunde a 0,97; pintado en su rectángulo (el mismo tamaño y QSS que el QPushButton de antes; quieto se
    ve igual). Con «quieto», los cambios van de golpe."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._enc = 0.0
        self._apr = 0.0
        self._a_enc = QVariantAnimation(self, easingCurve=QEasingCurve(QEasingCurve.OutCubic))
        self._a_enc.valueChanged.connect(lambda v: self._poner("_enc", v))
        self._a_apr = QVariantAnimation(self, easingCurve=QEasingCurve(QEasingCurve.OutCubic))
        self._a_apr.valueChanged.connect(lambda v: self._poner("_apr", v))
        self.pressed.connect(lambda: self._ir(self._a_apr, "_apr", 1.0, 90))
        self.released.connect(lambda: self._ir(self._a_apr, "_apr", 0.0, 220))
        self.clicked.connect(lambda: self._ir(self._a_enc, "_enc", 0.0, 200))   # abre el menú: deja de estar encima

    def _poner(self, nombre, v):
        setattr(self, nombre, float(v))
        self.update()

    def _ir(self, anim, nombre, hasta, ms):
        anim.stop()
        if quieto() or not self.isVisible():
            self._poner(nombre, hasta)
            return
        anim.setDuration(ms)
        anim.setStartValue(getattr(self, nombre))
        anim.setEndValue(float(hasta))
        anim.start()

    def enterEvent(self, e):
        self._ir(self._a_enc, "_enc", 1.0, 180)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._ir(self._a_enc, "_enc", 0.0, 260)
        super().leaveEvent(e)

    def paintEvent(self, _):
        lado = self.iconSize()
        dpr = self.devicePixelRatioF()
        pm = self.icon().pixmap(QSize(max(1, int(lado.width() * dpr)), max(1, int(lado.height() * dpr))))
        if pm.isNull():
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        k = 1.0 - 0.03 * self._apr
        w, h = lado.width() * k, lado.height() * k
        r = QRectF((self.width() - w) / 2.0, (self.height() - h) / 2.0, w, h)
        p.drawPixmap(r, pm, QRectF(pm.rect()))
        if self._enc > 0.01:                         # se aclara: el mismo logo sumado encima, tenue
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.setOpacity(0.25 * self._enc)
            p.drawPixmap(r, pm, QRectF(pm.rect()))


class Pestana(QPushButton):
    """(25-dic, la persona: «menos texto y más motions») Una pestaña del menú de arriba: su dibujo y, SOLO en la que se está, su palabra, que se
    despliega al llegar la gota mientras el dibujo hace su gesto (a la casa se le abre la puerta, la pantalla se tiende, el celular se para, los
    mandos corren). El ancho no cambia al abrirse: nada de la barra se mueve. text() sigue siendo su nombre (idioma, lector de pantalla, atajos)."""

    def __init__(self, texto, dibujo):
        super().__init__(texto, objectName="tab", checkable=True)
        self.dibujo, self._k = dibujo, 0.0
        self._anim = QVariantAnimation(self, duration=360, easingCurve=QEasingCurve(QEasingCurve.OutCubic))
        self._anim.valueChanged.connect(lambda v: (setattr(self, "_k", float(v)), self.update()))
        self.toggled.connect(self._abre)

    def _abre(self, si):
        self._anim.stop()
        if quieto() or not self.isVisible():
            self._k = 1.0 if si else 0.0
            self.update()
            return
        self._anim.setDuration(360 if si else 200)
        self._anim.setStartValue(self._k)
        self._anim.setEndValue(1.0 if si else 0.0)
        self._anim.start()

    def a_la_vista(self):
        """Lo que se lee ahora mismo (para contar palabras)."""
        return self.text() if self.isChecked() else ""

    def lado(self):
        return max(12.0, self.fontMetrics().height() * 1.0)

    def aire(self):
        return self.lado() * 0.5

    def _letra(self):
        f = QFont(self.font())
        f.setWeight(QFont.DemiBold)
        return f

    def ancho_abierta(self):
        return self.lado() + self.aire() + QFontMetricsF(self._letra()).horizontalAdvance(self.text())

    def pinta(self, p, r, color):
        """El dibujo y la palabra dentro de r (la gota también la pinta así, en oscuro, mientras pasa por encima)."""
        k, lado, f = self._k, self.lado(), self._letra()
        an = QFontMetricsF(f).horizontalAdvance(self.text())
        x = r.center().x() - (lado + k * (self.aire() + an)) / 2.0
        c = QColor(color)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(x, r.center().y() - lado / 2.0)
        p.scale(lado / 24.0, lado / 24.0)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(c, 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if self.dibujo == "casa":
            t = QPainterPath(QPointF(3.6, 11.2))
            t.lineTo(12, 4.2)
            t.lineTo(20.4, 11.2)
            t.moveTo(5.8, 9.6)
            t.lineTo(5.8, 19.8)
            t.lineTo(18.2, 19.8)
            t.lineTo(18.2, 9.6)
            p.drawPath(t)
            if k > 0.02:                             # la puerta
                p.drawLine(QPointF(12, 19.6), QPointF(12, 19.6 - 5.6 * k))
        elif self.dibujo in ("tendida", "parada"):   # de cuadrada a su forma
            m = 0.55 + 0.45 * k if self.isChecked() or k > 0 else 0.55
            a, b = 13.0 + 6.4 * m, 13.0 - 1.6 * m
            w, h = (a, b) if self.dibujo == "tendida" else (b, a)
            p.drawRoundedRect(QRectF(12 - w / 2, 12 - h / 2, w, h), 3.0, 3.0)
        else:                                        # los mandos
            for y, de, a in ((8.0, 15.5, 8.0), (16.0, 8.5, 16.0)):
                q = de + (a - de) * k
                p.drawLine(QPointF(3.6, y), QPointF(max(3.6, q - 2.6), y))
                p.drawLine(QPointF(min(20.4, q + 2.6), y), QPointF(20.4, y))
                p.drawEllipse(QPointF(q, y), 2.6, 2.6)
        p.restore()
        if k > 0.02:
            p.save()
            c.setAlphaF(c.alphaF() * max(0.0, min(1.0, k * 1.6 - 0.6)))
            p.setPen(c)
            p.setFont(f)
            x0 = x + lado + self.aire()
            p.drawText(QRectF(x0 - self.aire() * 0.7 * (1 - k), r.y(), an + 4, r.height()), Qt.AlignLeft | Qt.AlignVCenter, self.text())
            p.restore()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r, encima = QRectF(self.rect()), self.underMouse()
        if encima and not self.isChecked():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 15))
            p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        if self.hasFocus() and self.window().isActiveWindow() and getattr(self, "_por_teclado", False):
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 150), 1.4))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), r.height() / 2, r.height() / 2)
        oscura = self.isChecked() and bool(self.property("llego"))
        self.pinta(p, r, "#0B0D0E" if oscura else "#FFFFFF" if self.isChecked() or encima else "#B7C1C4")

    def focusInEvent(self, ev):
        self._por_teclado = ev.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
        super().focusInEvent(ev)
        self.update()


class GotaPestanas(QWidget):
    """(1.7.8, la persona: «pule más la interfaz y las animaciones») La gota de VIDRIO verde de la pestaña activa: va
    DETRAS de las pestañas (que la pintan transparente al estar marcadas) y se DESLIZA de una a otra en 280 ms, como el
    selector segmentado de Apple, en vez de saltar. Solo se repinta su rectangulo (nunca la ventana). Al cambiar el
    tamaño de la barra se coloca sin animar."""

    def __init__(self, barra, grupo):
        super().__init__(barra)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._grupo = grupo
        self._viaja = False                 # (23-dic, mejora 2830) va ENCIMA de las pestañas y pinta ella la letra
        self._anim = QVariantAnimation(self, duration=280, easingCurve=QEasingCurve(QEasingCurve.OutCubic))
        self._anim.valueChanged.connect(lambda r: self.setGeometry(r.toAlignedRect()))
        self._anim.finished.connect(self._llego)
        grupo.buttonToggled.connect(lambda b, si: si and self.ir_a(b))
        self._destino = None
        # (15-dic, mejora 2207) cuánto se ve la gota: se apaga en una pestaña escondida (Material, Textos)
        self._alfa = 1.0
        self._anim_alfa = QVariantAnimation(self, duration=180, easingCurve=QEasingCurve(QEasingCurve.OutCubic))
        self._anim_alfa.valueChanged.connect(self._poner_alfa)
        # (1.8.9) esto estaba por error dentro de _llego: ahi «barra» no existe y cada pestaña nueva dejaba un error
        # en el registro (y un tiron al escribirlo) sin seguir a la barra cuando cambiaba de tamaño
        barra.installEventFilter(self)
        for b in grupo.buttons():           # (1.7.9) tambien si un boton se mueve o cambia (la gota quedaba corrida)
            b.installEventFilter(self)
        self.lower()
        self.hide()                         # hasta saber donde va (no se ve en la esquina mientras tanto)
        # (1.7.9, medido) al abrir, los botones ya «se ven» pero aun tienen el sitio provisional (0, 0): la gota lo
        # copiaba y se quedaba en la esquina tapando «Inicio». Se vuelve a colocar varias veces mientras todo se acomoda
        for ms in (0, 150, 400, 900, 1600, 3000):
            QTimer.singleShot(ms, self._recolocar)

    def _marcar(self, boton, si):
        """(1.7.9) La pestaña lleva texto OSCURO solo cuando la gota esta debajo (QSS [llego="true"]): antes se
        oscurecia al instante y, mientras la gota viajaba, quedaba oscura sobre el fondo oscuro."""
        if boton is not None and bool(boton.property("llego")) != si:
            boton.setProperty("llego", si)
            boton.style().unpolish(boton)
            boton.style().polish(boton)
            boton.update()
        self.lower()                        # la gota siempre DEBAJO de las pestañas (el texto encima)

    def _llego(self):
        self._viaja = False
        self._marcar(self._destino, True)

    def _recolocar(self):
        if self._anim.state() != QVariantAnimation.State.Running:
            self.ir_a(self._grupo.checkedButton(), animar=False)

    def _poner_alfa(self, v):
        self._alfa = float(v)
        self.update()

    def _fundir(self, hasta):
        """(mejora 2207) la gota se apaga o se enciende en su sitio (180 ms; con «quieto», de golpe)."""
        if abs(self._alfa - hasta) < 0.01 and self._anim_alfa.state() != QVariantAnimation.State.Running:
            return
        self._anim_alfa.stop()
        if quieto() or not self.isVisible():
            self._poner_alfa(hasta)
            return
        self._anim_alfa.setStartValue(self._alfa)
        self._anim_alfa.setEndValue(float(hasta))
        self._anim_alfa.start()

    def ir_a(self, boton, animar=True, _intento=0):
        if boton is None:
            return
        # (15-dic, mejora 2207, VISTO en las capturas: en Material —una pestaña escondida— la gota blanca se quedaba en
        # «Vertical» con su letra ya gris: parecía que se estaba en Vertical) en una pestaña escondida la gota se apaga
        # en su sitio; al volver a una de las cuatro aparece ya en ella (sin viajar desde la de antes)
        if _mejora(2207):
            if boton.isHidden():
                self._anim.stop()
                for b in self._grupo.buttons():
                    self._marcar(b, False)
                self._destino = None
                self._fundir(0.0)
                return
            if self._alfa < 0.99 and boton.isVisible():
                animar = False
                self._fundir(1.0)
        if not boton.isVisible():
            # (1.7.9) al abrir, las pestañas aun no se ven: se reintenta (antes se quedaba arriba a la izquierda,
            # tapando «Inicio», hasta el primer cambio de pestaña)
            if _intento < 40:
                QTimer.singleShot(50, lambda: self.ir_a(self._grupo.checkedButton(), False, _intento + 1))
            return
        for b in self._grupo.buttons():
            if b is not boton:
                self._marcar(b, False)
        self._destino = boton
        meta = QRectF(boton.geometry())
        if meta.x() < 1 and meta.y() < 1 and _intento < 40:       # sitio provisional: aun no se acomodo
            QTimer.singleShot(50, lambda: self.ir_a(self._grupo.checkedButton(), False, _intento + 1))
            return
        # (15-dic, mejora 1166) con «menos movimiento» la gota salta a su pestaña sin deslizarse
        if not animar or not self.isVisible() or self.width() < 4 or quieto():
            self._anim.stop()
            self._viaja = False
            self.setGeometry(meta.toAlignedRect())
            self.show()
            self.lower()
            self._marcar(boton, True)
            return
        self._marcar(boton, False)
        self.lower()
        self._anim.stop()
        # (23-dic, mejora 2830, VISTO cuadro a cuadro: la letra de la pestaña es blanca hasta que la gota LLEGA, y los
        # últimos 180 ms quedaba una pastilla blanca vacía) de viaje va encima y pinta en oscuro la letra que va tapando
        self._viaja = _mejora(2830)
        if self._viaja:
            self.raise_()
        self._anim.setStartValue(QRectF(self.geometry()))
        self._anim.setEndValue(meta)
        self._anim.start()

    def eventFilter(self, obj, ev):
        if ev.type() in (ev.Type.Resize, ev.Type.LayoutRequest, ev.Type.Show, ev.Type.Move):
            if not self._anim.state() == QVariantAnimation.State.Running:
                QTimer.singleShot(0, lambda: self.ir_a(self._grupo.checkedButton(), animar=False))
        return False

    def paintEvent(self, _):
        if self._alfa <= 0.005:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self._alfa)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radio = r.height() / 2.0
        camino = QPainterPath()
        camino.addRoundedRect(r, radio, radio)
        # (1.9.32, la persona eligio la «Pastilla blanca mate»: «elegantes y modernas, no tan IA») plana: sin
        # degradado, sin reflejo y sin filo de luz
        p.fillPath(camino, QColor("#F4F5F5"))
        if self._viaja:                     # (mejora 2830) la letra de lo que va tapando, cada una en su sitio exacto
            p.setClipPath(camino)
            p.setPen(QColor("#0B0D0E"))
            for b in self._grupo.buttons():
                r_b = QRectF(b.geometry()).translated(-QPointF(self.pos()))
                if b.isVisible() and r_b.intersects(r):
                    if isinstance(b, Pestana):
                        b.pinta(p, r_b, "#0B0D0E")
                        continue
                    f = QFont(b.font())
                    f.setWeight(QFont.DemiBold if b.isChecked() else QFont.Medium)
                    p.setFont(f)
                    p.drawText(r_b, Qt.AlignCenter, b.text())

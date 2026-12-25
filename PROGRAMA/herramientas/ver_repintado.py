# -*- coding: utf-8 -*-
"""
ver_repintado.py - (15-dic, mejora 1199) Ver EN VIVO qué se vuelve a pintar: con TRAILER_VER_REPINTADO=1 la ventana
lleva encima una capa (otra ventana transparente, que no recibe el ratón ni repinta nada de abajo) donde cada zona que
se repinta se marca con un borde de color que se apaga en medio segundo. Es lo mismo que cuenta `_Pinta` en
medir_fluidez.py (TRAILER_MEDIR_PINTA=1), pero a la vista: una pieza que pinta de más se ve parpadear quieta.

  $env:TRAILER_VER_REPINTADO="1"; python PROGRAMA/interfaz/trailer_xv.py

Colores: oro = piezas QML (QQuickWidget), verde = widgets de siempre, rojo = un widget que repinta (casi) la ventana
entera (> 80 %). Cada zona se dibuja una vez aunque se repinte muchas veces (la capa cambia como mucho 10 veces por
segundo: la capa es una ventana transparente del tamaño de la de abajo y cada cambio cuesta).
TRAILER_VER_REPINTADO_FOTO=<archivo.png> guarda a los 8 s una foto de la pantalla con la capa (para comprobarlo).
Solo para mirar: gasta CPU (un filtro de eventos en Python sobre toda la app).
"""
import time

from PySide6.QtCore import QEvent, QObject, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

DURA_S = 0.5            # lo que tarda en apagarse un borde
CAPA_MS = 100           # la capa cambia como mucho 10 veces por segundo


class _Capa(QWidget):
    def __init__(self, dueno, ventana):
        # ventana propia (Tool) DE la ventana: va encima de ella, no de los demás programas
        super().__init__(ventana, Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.dueno = dueno
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

    def paintEvent(self, _):
        ahora = time.monotonic()
        p = QPainter(self)
        p.setBrush(Qt.NoBrush)
        for (x, y, w, h, color), t in self.dueno.zonas.items():
            c = QColor(color)
            c.setAlphaF(0.95 if ahora - t < DURA_S / 2 else 0.45)       # recién pintada, o apagándose
            p.setPen(QPen(c, 2))
            p.drawRect(QRect(x, y, w, h).adjusted(1, 1, -1, -1))
        p.end()


class Repintado(QObject):
    def __init__(self, ventana, app):
        super().__init__()
        self.v, self.zonas = ventana, {}               # (x, y, ancho, alto, color) -> cuándo se pintó por última vez
        self._cambio = False
        try:
            from PySide6.QtQuickWidgets import QQuickWidget
            self._quick = QQuickWidget
        except ImportError:
            self._quick = type(None)
        self.capa = _Capa(self, ventana)
        self.reloj = QTimer(self)
        self.reloj.setInterval(CAPA_MS)                # mientras haya bordes encendidos
        self.reloj.timeout.connect(self._latir)
        app.installEventFilter(self)
        self._seguir()
        import os
        foto = os.environ.get("TRAILER_VER_REPINTADO_FOTO")
        if foto:
            QTimer.singleShot(8000, lambda: self._foto(foto))

    def _seguir(self):
        """La capa encima de la ventana, del mismo tamaño (y escondida si la ventana no se ve)."""
        v = self.v
        if v.isVisible() and not v.isMinimized():
            g = v.geometry()
            if self.capa.geometry() != g:
                self.capa.setGeometry(g)
            if not self.capa.isVisible():
                self.capa.show()
        elif self.capa.isVisible():
            self.capa.hide()

    def eventFilter(self, o, e):
        if e.type() == QEvent.Paint and isinstance(o, QWidget) and o is not self.capa:
            try:
                if o.window() is self.v and o.isVisible():
                    r = e.rect()
                    arriba = o.mapTo(self.v, r.topLeft())
                    zona = QRect(arriba, r.size()).intersected(self.v.rect())
                    if not zona.isEmpty():
                        if isinstance(o, self._quick):
                            color = "#E2B04F"
                        elif zona.width() * zona.height() > 0.8 * self.v.width() * self.v.height():
                            color = "#FF4D4D"
                        else:
                            color = "#3BE3A0"
                        clave = (zona.x(), zona.y(), zona.width(), zona.height(), color)
                        self._cambio = self._cambio or clave not in self.zonas
                        self.zonas[clave] = time.monotonic()
                        if not self.reloj.isActive():
                            self.reloj.start()
            except RuntimeError:                        # una pieza que se está borrando
                pass
        elif o is self.v and e.type() in (QEvent.Move, QEvent.Resize, QEvent.Show, QEvent.Hide,
                                          QEvent.WindowStateChange):
            QTimer.singleShot(0, self._seguir)
        return False

    def _latir(self):
        ahora = time.monotonic()
        viejas = [k for k, t in self.zonas.items() if ahora - t >= DURA_S]
        for k in viejas:
            del self.zonas[k]
        self._seguir()
        if viejas or self._cambio or any(DURA_S / 2 <= ahora - t < DURA_S / 2 + CAPA_MS / 1000.0
                                          for t in self.zonas.values()):
            self.capa.update()
        self._cambio = False
        if not self.zonas:
            self.capa.update()
            self.reloj.stop()

    def _foto(self, ruta):
        g = self.v.geometry()
        pantalla = self.v.screen()
        pm = pantalla.grabWindow(0, g.x() - pantalla.geometry().x(), g.y() - pantalla.geometry().y(), g.width(),
                                 g.height())
        pm.save(ruta)

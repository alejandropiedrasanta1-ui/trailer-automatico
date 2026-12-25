# -*- coding: utf-8 -*-
"""isla.py - (25-dic, la persona, entre diez diseños: «me gustó el 3, pero déjalo en ajustes como interfaz de estilo por si me quedo con
el que tengo») El estilo «Isla» de la ventana (qml/Isla.qml): fondo claro y una sola pieza negra que cambia de forma.

Se elige en Ajustes (en los dos estilos); se guarda en el estado, «estilo_ventana»: "clasico" (de fábrica) o "isla". Es solo la piel: va
ENCIMA de la ventana de siempre, que sigue entera por debajo y es la que hace todo. Aquí se lee lo que ella sabe (las mismas funciones que
alimentan sus páginas: _datos_trailers, _datos_plantillas, _datos_ajustes, y la raíz de Trabajo.qml) y se le pide lo que se pulsa.

  Isla(ventana)      mostrar() · ocultar() · puesta() · arrastra(si, punto) · avisa(texto, tipo, boton, mas) · sincronizar()
Los puntos de unión en trailer_xv.py: _poner_estilo, _isla_puesta, dragEnterEvent/Move/Leave/drop, _avisar, _datos_ajustes, _encolar (forma_cola),
_cuenta_atras (cuenta) y _pedir_licencia (sitio_prueba). El teclado, en `Teclado`: vale para cualquier .qml que diga su Accessible.
Lo que recibe Isla.qml en `e`: _estado (cola = los que esperan, copia = se puede cancelar, faltan = de lo que no hay, analiza = 0-1 o -1).
Se prueba entero con capturas_web/capturar.py isla_uso."""
import math
import os
import time

import motor
import piezas
import registro
import rutas
from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QAccessible, QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QWidget

CLAVE = "estilo_ventana"
SONDEO_MS = 300              # cada cuánto se mira si algo cambió (solo con Isla a la vista)
FOTOS = 8                    # cuántas del evento se turnan en la sala
LADO = 1100                  # de cuántos píxeles


def elegida(est):
    """¿Está puesto el estilo Isla? (TRAILER_ESTILO=isla|clasico manda: las pruebas)"""
    return (os.environ.get("TRAILER_ESTILO") or str((est or {}).get(CLAVE) or "")) == "isla"


def corta(seg):
    """Lo que dura un video, en corto: «1», «2:55», «30» (minutos)."""
    m = round(seg / 60.0)
    return str(int(m)) if m and abs(seg - 60 * m) <= 3 else "%d:%02d" % (int(seg) // 60, int(seg) % 60)


class EscenaCola(QWidget):
    """(25-dic, la persona: «menos texto y más motions») OTRO EVENTO A LA COLA, sin contarlo: el que se está armando, con su aro andando, y la
    carpeta nueva que llega, se forma detrás y late. Si no hay ninguno armándose, el aro va quieto. A los 12 s se queda parada."""

    def __init__(self, isla=True, arma=True):
        super().__init__()
        self._tono, self._arma, self._t = QColor("#FFFFFF" if isla else "#E2B04F"), arma, 0.0
        self._placa = QColor("#1E1E21" if isla else "#242628")
        self.setFixedHeight(piezas.px(176))
        self.setMinimumWidth(piezas.px(620))
        self._reloj = QTimer(self, interval=piezas.CUADRO_MS)
        self._reloj.setTimerType(Qt.PreciseTimer)
        self._reloj.timeout.connect(self._cuadro)
        self._ini = None

    def showEvent(self, ev):
        super().showEvent(ev)
        if piezas.quieto():
            self._t = 2.0
        else:
            self._ini = time.perf_counter()
            self._reloj.start()

    def hideEvent(self, ev):
        super().hideEvent(ev)
        self._reloj.stop()

    def _cuadro(self):
        self._t = time.perf_counter() - self._ini
        if self._t > (12.0 if self._arma else 2.0):
            self._reloj.stop()
        self.update()

    def paintEvent(self, _ev):
        px, t = piezas.px, self._t
        f = lambda a, b: max(0.0, min(1.0, (t - a) / (b - a)))      # noqa: E731
        sale = lambda x: 1 - (1 - x) ** 4                            # noqa: E731
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        lado, medio, cx = px(126), self.height() / 2.0, self.width() / 2.0
        llega = sale(f(0.45, 1.15))

        def ficha(x, dibujo, tam, opaca, crece=1.0):
            p.save()
            p.setOpacity(opaca)
            p.translate(x, medio)
            p.scale(crece, crece)
            p.setPen(Qt.NoPen)
            p.setBrush(self._placa)
            p.drawRoundedRect(QRectF(-lado / 2, -lado / 2, lado, lado), px(34), px(34))
            pm = piezas.icono(dibujo, "#FFFFFF", tam)
            p.drawPixmap(QRectF(-tam / 2, -tam / 2, tam, tam), pm, QRectF(pm.rect()))
            p.restore()
        # el de ahora, con su aro
        a = sale(f(0.0, 0.45))
        ficha(cx - px(112), "pelicula", px(52), a, 0.9 + 0.1 * a)
        r = QRectF(cx - px(112) - px(44), medio - px(44), px(88), px(88))
        p.setOpacity(a)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 36), px(6), Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(r)
        p.setPen(QPen(self._tono, px(6), Qt.SolidLine, Qt.RoundCap))
        p.drawArc(r, int((90 - (t * 150 if self._arma else 0)) * 16), int(-110 * 16))
        # el hilo que los une: tres puntos, uno tras otro
        p.setPen(Qt.NoPen)
        for i in range(3):
            g = sale(f(0.95 + 0.1 * i, 1.3 + 0.1 * i))
            p.setOpacity(g)
            p.setBrush(QColor(255, 255, 255, 150))
            d = px(11) * g
            p.drawEllipse(QRectF(cx - px(24) + i * px(24) - d / 2, medio - d / 2, d, d))
        # y la que llega
        late = 1 + 0.05 * math.sin(math.pi * f(1.25, 1.6))
        ficha(cx + px(112) + px(150) * (1 - llega), "carpeta", px(60), llega, late)
        p.end()


def forma_cola(tipos, puesto, isla=True, arma=True):
    """(cuadro, leer) de otro evento a la cola, en los dos estilos: la carpeta que se forma detrás del que se arma (arma: hay uno armándose), el
    tipo en pastillas, como al ponerle nombre a uno, y el nombre."""
    from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout
    import i18n
    px = piezas.px
    w = QWidget()
    w.setStyleSheet("QPushButton { font-size: %dpx; font-weight: 600; color: #FFFFFF; background: @b; border: %dpx solid @b; border-radius: %dpx; min-height: %dpx; padding: 0; }"
                    "QPushButton:hover { background: #2A2A2E; border-color: #2A2A2E; } QPushButton:focus { border-color: #8E8E95; }"
                    "QPushButton:checked { background: #FFFFFF; color: #000000; border-color: #FFFFFF; } QPushButton:checked:focus { border-color: #8E8E95; }"
                    "QLineEdit { font-size: %dpx; color: #FFFFFF; background: @c; border: %dpx solid #2C2C31; border-radius: %dpx; min-height: %dpx; padding: 0 %dpx; }"
                    "QLineEdit:focus { border-color: #8E8E95; }"
                    .replace("@b", "#1E1E21" if isla else "#242628").replace("@c", "#19191C" if isla else "#17181A")
                    % (px(34), max(1, px(3)), px(44), px(88), px(38), max(1, px(3)), px(30), px(96), px(34)))
    v = QVBoxLayout(w)
    v.setContentsMargins(0, px(14), 0, px(6))
    v.setSpacing(px(18))
    fila, grupo = QHBoxLayout(), QButtonGroup(w)
    fila.setSpacing(px(14))
    for i, (clave, texto) in enumerate(tipos):
        b = QPushButton(i18n.traducir(texto), checkable=True, checked=clave == puesto)
        b.setCursor(Qt.PointingHandCursor)
        b.setMinimumWidth(px(220))
        grupo.addButton(b, i)
        fila.addWidget(b, 1)
    e = QLineEdit()
    e.setPlaceholderText(i18n.traducir("Pon el nombre"))
    e.setAccessibleName(i18n.traducir("Pon el nombre"))
    v.addWidget(EscenaCola(isla, arma))
    v.addLayout(fila)
    v.addWidget(e)
    QTimer.singleShot(0, e.setFocus)
    return w, lambda: (e.text().strip(), tipos[max(0, grupo.checkedId())][0])


class Telon(QWidget):
    """Al abrir con Isla elegida: su fondo y su pieza, pintados, hasta que la de verdad está lista (~0,5 s)."""

    def __init__(self, padre):
        super().__init__(padre)
        self.setGeometry(padre.rect())
        padre.installEventFilter(self)
        self.show()
        self.raise_()

    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize:
            self.setGeometry(o.rect())
        return False

    def quitar(self):
        self.hide()
        self.deleteLater()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        k = max(0.36, min(w / 1600.0, h / 900.0))
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor("#F6F6F8"))
        g.setColorAt(1, QColor("#E4E4E9"))
        p.fillRect(self.rect(), g)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0))
        for x, y, an, al in ((785, 435, 30, 30), (634, 783, 332, 78)):      # donde nace la pieza, y el menú
            p.drawRoundedRect(QRectF(w / 2 + (x - 800) * k, h / 2 + (y - 450) * k, an * k, al * k), al * k / 2, al * k / 2)


class Teclado(QObject):
    """(25-dic) Isla con el teclado: Tab y Mayús+Tab pasan por todo lo que se puede pulsar en el orden en que se lee (lo de la pieza, lo de
    debajo, el menú y los botones de la ventana), Intro o Espacio lo pulsan y las flechas van a lo que hay a ese lado. El aro
    (qml/IslaFoco.qml) sale solo con el teclado; un clic lo quita. Los .qml no tienen que decir nada más: se guía por lo que cada pieza ya le
    dice al lector de pantalla (Accessible.role y onPressAction), así lo nuevo entra solo."""
    PULSA = (QAccessible.Button, QAccessible.CheckBox, QAccessible.RadioButton, QAccessible.PageTab)
    LADOS = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}

    def __init__(self, isla):
        super().__init__(isla)
        from PySide6.QtQml import QQmlComponent
        import barra_qml
        self.i, self.raiz = isla, isla.raiz
        c = QQmlComponent(barra_qml.motor_qml(), QUrl.fromLocalFile(os.path.join(barra_qml.CARPETA, "IslaFoco.qml")), self)
        self.aro = c.create()
        if self.aro is None:
            raise RuntimeError("; ".join(e.toString() for e in c.errors()))
        self.aro.setParent(self.raiz)
        self.aro.setParentItem(self.raiz)
        self.era = None                          # (papel, nombre, centro) de la que lo lleva: si QML la rehace, se busca otra vez
        isla.widget.installEventFilter(self)

    def puesto(self):
        return self.era is not None

    def nombre(self):
        """El de la que lleva el aro (las pruebas)."""
        x = self.aro.property("cosa") if self.puesto() else None
        i = QAccessible.queryAccessibleInterface(x) if x is not None else None
        return i.text(QAccessible.Name) if i is not None else ""

    def todas(self, sin_nombre=False):
        """[(pieza, su sitio, papel, nombre)] de lo que se puede pulsar ahora, en orden (sin_nombre: también lo que no dice qué es)."""
        r = self.raiz
        out, pila = [], [(r, QRectF(0, 0, r.width(), r.height()))]
        while pila:
            x, cabe = pila.pop()
            if x is self.aro or not x.isVisible() or not x.isEnabled() or x.opacity() < 0.4:
                continue
            sitio = x.mapRectToItem(r, QRectF(0, 0, x.width(), x.height()))
            i = QAccessible.queryAccessibleInterface(x)
            if i is not None and i.role() in self.PULSA and sitio.width() > 2 and cabe.contains(sitio.center()):
                nombre = i.text(QAccessible.Name).strip()
                if nombre or sin_nombre:
                    out.append((x, sitio, i.role(), nombre))
            if x.clip():
                cabe = cabe.intersected(sitio)
            pila += [(h, cabe) for h in x.childItems()]
        pieza = self.raiz.property("isla")

        def grupo(c):
            m = c[1].center()
            return 2 if c[2] == QAccessible.PageTab else 0 if pieza.contains(m) else 1 if m.y() > pieza.top() else 3
        out = sorted(((grupo(c), c) for c in out), key=lambda g: (g[0], g[1][1].center().y()))
        filas = []
        for g, c in out:                         # en renglones: lo que está a la misma altura va de izquierda a derecha
            if filas and filas[-1][0] == g and abs(c[1].center().y() - filas[-1][1][-1][1].center().y()) < 0.5 * min(c[1].height(), filas[-1][1][0][1].height()):
                filas[-1][1].append(c)
            else:
                filas.append((g, [c]))
        return [c for _g, f in filas for c in sorted(f, key=lambda c: c[1].center().x())]

    def _cual(self, lista):
        """Dónde está en `lista` la que lleva el aro (o la que ocupa su lugar, si QML la rehízo), o None."""
        x = self.aro.property("cosa")
        n = next((j for j, c in enumerate(lista) if c[0] == x), None) if x is not None else None
        if n is None and self.era is not None:
            papel, nombre, centro = self.era
            cerca = [((c[1].center() - centro).manhattanLength() + (0 if c[3] == nombre else 40), j) for j, c in enumerate(lista) if c[2] == papel]
            if cerca and min(cerca)[0] < 90:
                n = min(cerca)[1]
        return n

    def _pon(self, c):
        x, sitio, papel, nombre = c
        self.era = (papel, nombre, sitio.center())
        radio = max((float(h.property("radius")) for h in x.childItems() if h.metaObject().className().startswith("QQuickRectangle")
                     and h.width() > 0.8 * x.width() and h.height() > 0.8 * x.height()), default=-1.0)
        k, pieza = float(self.raiz.property("k") or 1), self.raiz.property("isla")
        if abs(pieza.width() - sitio.width()) < 3 and abs(pieza.height() - sitio.height()) < 3:
            radio = float(self.raiz.property("islaR"))         # (la pieza entera: «Suelta tu carpeta»)
        self.aro.setProperty("k", max(0.72, k))
        self.aro.setProperty("radio", radio if radio >= 0 else sitio.height() / 2 if abs(sitio.width() - sitio.height()) < 12 else 18 * k)
        self.aro.setProperty("cosa", x)
        self.aro.pega()
        self.aro.setProperty("ver", True)
        if not x.hasActiveFocus():
            x.forceActiveFocus(Qt.TabFocusReason)      # (de verdad: el lector de pantalla dice cuál es)

    def suelta(self):
        """Sin aro (el ratón, otra página); las flechas y el Intro vuelven a ser de la página."""
        if self.puesto():
            self.era = None
            self.aro.setProperty("ver", False)
            self.raiz.forceActiveFocus()

    def sigue(self):
        """Tras cada cambio: si QML rehízo la que lo llevaba, a la nueva; si ya no está, fuera."""
        if not self.puesto():
            return
        x = self.aro.property("cosa")
        if x is not None and x.isVisible() and x.hasActiveFocus():
            return
        lista = self.todas()
        n = self._cual(lista)
        if n is None:
            self.suelta()
        else:
            self._pon(lista[n])

    def mueve(self, paso):
        lista = self.todas()
        if lista:
            n = self._cual(lista) if self.puesto() else None
            self._pon(lista[(0 if paso > 0 else -1) if n is None else (n + paso) % len(lista)])

    def hacia(self, dx, dy):
        lista = self.todas()
        n = self._cual(lista)
        if n is None:
            return
        a, mejor = lista[n][1].center(), None
        for c in lista:
            d = c[1].center() - a
            largo, fuera = (d.x() * dx, abs(d.y())) if dx else (d.y() * dy, abs(d.x()))
            if largo > 4 and fuera < 2.2 * largo + 6 and (mejor is None or largo + 2.4 * fuera < mejor[0]):
                mejor = (largo + 2.4 * fuera, c)
        if mejor is not None:
            self._pon(mejor[1])

    def pulsa(self):
        x = self.aro.property("cosa")
        i = QAccessible.queryAccessibleInterface(x) if x is not None else None
        a = i.actionInterface() if i is not None else None
        if a is not None:
            a.doAction("Press")

    def eventFilter(self, _o, e):
        t = e.type()
        if t == QEvent.MouseButtonPress:
            self.suelta()
        elif t == QEvent.KeyPress and not e.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            k = e.key()
            if k in (Qt.Key_Tab, Qt.Key_Backtab):
                self.mueve(-1 if k == Qt.Key_Backtab or e.modifiers() & Qt.ShiftModifier else 1)
                return True
            if self.puesto() and k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
                if not e.isAutoRepeat():
                    self.pulsa()
                return True
            if self.puesto() and k in self.LADOS and str(self.raiz.property("modo")) not in ("horizontal", "vertical"):    # (ahí cambian de plantilla)
                self.hacia(*self.LADOS[k])
                return True
        return False


class Isla(QObject):
    def __init__(self, ventana):
        super().__init__(ventana)
        import barra_qml
        self.v = ventana
        self.widget = barra_qml._pieza_qml("Isla.qml", ventana.cielo)
        # (las demás piezas QML son transparentes y se pintan por encima de todo; esta es el fondo: opaca y en su sitio, así lo que
        # se levanta delante —los avisos, el registro, los bordes para estirar la ventana— se ve)
        self.widget.setAttribute(Qt.WA_AlwaysStackOnTop, False)
        self.widget.setClearColor(QColor("#EFEFF2"))
        self.widget.setFocusPolicy(Qt.StrongFocus)
        self.widget.hide()
        self.raiz = self.widget.rootObject()
        self.raiz.pide.connect(self._pide)
        self._puesta = False
        self._ultimo = {}                        # propiedad -> lo último que se le puso
        self._fotos, self._fotos_de, self._pidiendo = [], None, None
        self._salidas_t, self._salidas = 0.0, ([], 0)
        self._nueve = set()                      # con más de nueve plantillas, las que están a la vista
        self._hecho_t, self._hecho, self._cola = 0.0, [], []
        self._boton_aviso = None
        self._aviso_t, self._en_trabajo = 0.0, False
        self._aviso_de = ("info", None, False)   # (cómo era, su botón, si se queda) el que está a la vista
        self._en_final = False
        self._haciendo = []                      # las acciones que aún no terminan (un aviso, la ventana de elegir carpeta)
        self.teclado = Teclado(self)
        self.t = QTimer(self, interval=SONDEO_MS)
        self.t.timeout.connect(self.sincronizar)
        ventana.cielo.installEventFilter(self)

    # ------------------------------------------------------------------ poner y quitar
    def puesta(self):
        return self._puesta                      # (no si se ve: con un aviso abierto, todas las piezas QML se esconden)

    def mostrar(self, nace=True):
        v = self.v
        self._puesta = True
        v.paginas.hide()                         # sus piezas QML se pintarían por encima
        self._quieto_debajo(True)
        self.widget.setGeometry(v.cielo.rect())
        self.sincronizar(forzar=True)
        if nace and not piezas.quieto():
            self.raiz.nace()
        self.widget.show()
        self.widget.raise_()
        self.widget.setFocus()
        self.t.start()
        self._lo_demas(True)
        self._version_lista()

    def al_pintar(self, hacer, tope=1500):
        """hacer() en cuanto la pieza haya pintado su primer cuadro (o a los `tope` ms): hasta entonces es un hueco oscuro."""
        vez = []

        def ya():
            if not vez:
                vez.append(1)
                hacer()
        self.widget.quickWindow().afterRendering.connect(lambda: vez or QTimer.singleShot(0, self, ya))
        QTimer.singleShot(tope, self, ya)

    def ocultar(self):
        v = self.v
        self._puesta = False
        i = v.paginas.currentIndex()
        if i in (3, 4, 5) and i not in (getattr(v, "paginas_qml", None) or {}):
            v._pagina_a_qml(i)                   # (su página de siempre aún no se había armado)
        self.t.stop()
        self._lo_demas(False)
        self.widget.hide()
        self._quieto_debajo(False)
        self.v.paginas.show()
        self.teclado.suelta()
        self._version_lista()
        if getattr(v, "_pasos_qml", None):       # las páginas de siempre que con Isla no hacían falta: ahora sí, una a una
            QTimer.singleShot(900, v._siguiente_qml)

    def _version_lista(self):
        """Al cambiar de estilo, el aviso de la versión nueva con su «Instalar ahora» se vuelve a dar en el que queda (se había dado en el otro)."""
        v = self.v
        if getattr(v, "actualizacion", None) and not v.b_actualizar.isHidden():
            v._avisar("La versión %s ya está lista: se instala al cerrar el programa (o pulsa «Instalar ahora»)." % v.actualizacion["version"])

    def _quieto_debajo(self, si):
        """El fondo de siempre no se ve: que no se pinte."""
        c = self.v.cielo
        c.tapado = bool(si)
        try:
            if getattr(c, "_nebulosa", None):
                c._ritmo_nebulosa(not si and c.isVisible())
        except Exception as ex:
            registro.info("Isla: el fondo de siempre sigue moviéndose: %s" % ex)

    def _lo_demas(self, si):
        """Los avisos (Popup.qml) con el mismo aire, y el anillo de la prueba, que aquí va dentro de Ajustes."""
        p = getattr(self.v, "popup_qml", None)
        if p is not None and bool(p.raiz.property("isla")) != bool(si):
            p.raiz.setProperty("isla", bool(si))
        a = getattr(self.v, "aro_prueba", None)
        if a is not None:
            a.setMaximumWidth(0 if si else 16777215)

    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize and self.puesta():
            self.widget.setGeometry(self.v.cielo.rect())
            p = getattr(self.v, "popup_qml", None)
            if p is not None and p.abierto():    # (con un aviso abierto, al maximizar quedaba a su medida de antes y asomaba lo oscuro de detrás)
                p.widget.setGeometry(self.v.rect())
        return False

    # ------------------------------------------------------------------ lo que se arrastra encima
    def arrastra(self, si, punto=None):
        if punto is not None and si:
            w, h = max(1, self.widget.width()), max(1, self.widget.height())
            self.raiz.setProperty("tira", QPointF(max(-1.0, min(1.0, 2.0 * punto.x() / w - 1)), max(-1.0, min(1.0, 2.0 * punto.y() / h - 1))))
        if bool(self.raiz.property("arrastra")) != bool(si):
            self.raiz.setProperty("arrastra", bool(si))

    # ------------------------------------------------------------------ avisos
    def avisa(self, texto, tipo="info", boton=None, mas=False, queda=False):
        """boton: (texto, función). mas: hay más que contar si se pulsa."""
        self._boton_aviso = boton[1] if boton else None
        self._aviso_de, self._aviso_t = (tipo, boton, queda), time.perf_counter()
        texto = str(texto).replace("▶", self._tr("Empezar"))           # (aquí no hay ▶: el botón dice «Empezar»)
        self.raiz.avisa({"t": texto, "tipo": tipo, "boton": boton[0] if boton else "", "mas": bool(mas), "queda": bool(queda)})

    def _aviso_entero(self):
        """Al tocarlo, entero; y su botón sigue ahí (antes se iba: «No apagar», «Instalar ahora»)."""
        todo, self.v._aviso_todo = getattr(self.v, "_aviso_todo", ""), ""
        if todo:
            tipo, boton, queda = self._aviso_de
            self.avisa(todo, tipo, boton, False, queda)

    def cuenta(self, n, ahora_no):
        """«Empiezo en 5» (material nuevo para el mismo evento), en la pastilla: «Empezar» arma ya. n = 0: se acabó."""
        if n > 0:
            self.avisa(self._tr("Empiezo en %d" % n), "info", (self._tr("Ahora no"), ahora_no), queda=True)
        else:
            self._boton_aviso = None
            self.raiz.calla()

    def sitio_prueba(self):
        """(x, y, lado) en la ventana: donde aterriza el anillo de la prueba gratis. Aquí se ve en Ajustes: a su icono del menú."""
        k = float(self.raiz.property("k") or 1)
        lado = 54 * k
        x, y = self.widget.width() / 2 + (18 + 3 * 74 + 37 - 166) * k, self.widget.height() / 2 + (822 - 450) * k
        p = self.widget.mapTo(self.v, self.widget.rect().topLeft())
        return p.x() + x - lado / 2, p.y() + y - lado / 2, lado

    # ------------------------------------------------------------------ lo que hay
    def _pon(self, propiedad, valor, forzar=False):
        if forzar or self._ultimo.get(propiedad) != valor:
            self._ultimo[propiedad] = valor
            self.raiz.setProperty(propiedad, valor)

    def _que_sale(self, forzar=False):
        """Los videos que salen: ([{clave, txt, si}] en horizontal, cuántos en vertical). Cada 2 s (o al pulsar algo)."""
        v = self.v
        if not forzar and time.monotonic() - self._salidas_t < 2.0:
            return self._salidas
        self._salidas_t = time.monotonic()
        filas = []
        try:
            if not motor.solo_plantillas_h() and v.est.get("plantilla_base", True) is not False:
                filas += [{"clave": "d:" + k, "txt": corta(float(motor.SEGUNDOS.get(k, 60))), "si": b.isChecked(), "s": float(motor.SEGUNDOS.get(k, 60))}
                          for k, b in v.pills.items()]
            for pref, seccion in (("t:", "trailer"), ("l:", "largo")):
                filas += [{"clave": pref + p["nombre"], "txt": corta(p["dur"]), "si": bool(p["marcada"]), "s": p["dur"]}
                          for p in v._plantillas_trailer(seccion)]
            filas.sort(key=lambda f: f["s"])
            nombres = {i.get("nombre") for i in v.plantillas.infos}
            vert = len([m for m in v.plantillas.marcadas if m in nombres]) + int("1min" in v.pills_v and v.pills_v["1min"].isChecked())
        except Exception as ex:
            registro.info("Isla: no se leyó lo que sale: %s" % ex)
            return self._salidas
        if len(filas) > 9:                       # (muchas plantillas propias: a la vista, las elegidas y las más cortas)
            # (y las que ya se veían: al apagar una larga desaparecía bajo el ratón, y ahí ya no se podía volver a poner)
            filas = sorted(sorted(filas, key=lambda f: (not f["si"], f["clave"] not in self._nueve))[:9], key=lambda f: f["s"])
            self._nueve = {f["clave"] for f in filas}
        self._salidas = ([{k: f[k] for k in ("clave", "txt", "si")} for f in filas], vert)
        return self._salidas

    def _ya_hecho(self, forzar=False):
        """Lo que se puede hacer con el evento ya terminado: verlo, retocarlo en DaVinci y sacarlo otra vez (también al volver a abrir el
        programa). Y los eventos que esperan en la cola, por su nombre."""
        v = self.v
        if not forzar and time.monotonic() - self._hecho_t < 1.0:
            return self._hecho
        self._hecho_t = time.monotonic()
        try:
            est = motor.leer_estado()
            self._cola = [motor.nombre_en_cola(x) for x in motor.leer_cola(est)]
            hay = bool(est.get("timelines") and motor.evento_terminado())
        except Exception as ex:
            registro.info("Isla: no se leyó lo ya hecho: %s" % ex)
            return self._hecho
        import editores
        if editores.propio():                    # armado sin DaVinci: verlo y llevarlo a su DaVinci gratis o a su Premiere
            self._hecho = ([["videos", self._tr("Videos"), "play"]] if hay or not v.chip_videos.isHidden() else []) + (
                [["editar_en:" + d, self._tr(t), "corte"] for d, t in v._editar_donde()] if hay else [])
            return self._hecho
        self._hecho = [[a, self._tr(t), i] for a, t, i, si in (("videos", "Videos", "play", hay or not v.chip_videos.isHidden()),
                                                               ("editar", "Editar", "corte", hay), ("renderizar", "Renderizar", "video", hay)) if si]
        return self._hecho

    def _analisis(self):
        """Lo que lleva el análisis que corre mientras se elige (0-1), o -1 si no hay ninguno."""
        v = self.v
        pre, pg = getattr(v, "preanalisis", None), getattr(v, "_pg_espera", None)
        if pre is None or not pre.isRunning():
            return -1.0
        try:
            return round(max(0.0, min(1.0, float(pg.estado()["pasos"]["analizar"]["pct"]))), 2) if pg is not None else 0.0
        except Exception:
            return 0.0

    def _estado(self, forzar=False):
        v = self.v
        en_trabajo = v.hueco_boton.isHidden()    # (la página de trabajo está puesta: armando, el final o el fallo)
        espera = v._en_espera and v.trabajo is None and v.copia is None
        carpetas = list(v._carpetas) if espera else []
        cuentas = [v.sala._cuentas.get(c) for c in carpetas]
        suma = {k: sum((c or {}).get(k, 0) for c in cuentas) for k in ("foto", "video", "dron")}
        copia = v.copia is not None and bool(getattr(v, "_copia_a_la_vista", False))       # (de una memoria USB: tarda y se puede cancelar)
        mira = ""
        if v.flujo in ("mirando", "copiando") or v.copia is not None:
            mira = self._tr("Mirando")
            if copia:
                mira = "%s %d %%" % (self._tr("Copiando"), int(100 * float(getattr(v.boton, "_prog", 0) or 0)))
        salidas, verticales = self._que_sale(forzar)
        # (lo ya hecho es del evento de antes: con uno nuevo esperando, ya no toca)
        ya = self._ya_hecho(forzar)
        hecho = [] if carpetas else ya
        if carpetas or en_trabajo and v._carpetas:             # (uno de la cola pasa por la sala en un instante: sus fotos, al trabajar)
            self._pide_fotos(carpetas or list(v._carpetas))
        faltan = [t for t, _n in (getattr(v, "material", None) or {}).get("faltan") or []] if carpetas and not v.sala.contando() else []
        indice = v.paginas.currentIndex()
        return {"pagina": indice if indice in (3, 4, 5) else 0, "trabajo": bool(en_trabajo), "mirando": mira, "copia": copia,
                "cola": list(self._cola), "faltan": faltan, "analiza": self._analisis() if carpetas else -1.0,
                "carpetas": [{"nombre": os.path.basename(c.rstrip("\\/")) or c, "ruta": c} for c in carpetas],
                "nombre": (v.e_nombre.text().strip() if hasattr(v, "e_nombre") else str(v.est.get("nombre_xv") or "")),
                "foto": suma["foto"], "video": suma["video"], "dron": suma["dron"], "contando": bool(carpetas and (v.sala.contando() or getattr(v, "_contando_play", False))),
                "salidas": salidas, "verticales": verticales, "prepara": not salidas and bool(getattr(v, "_pl_prepara", "")), "hecho": hecho, "errores": bool(v.b_registro.marcado()),
                "fotos": self._fotos if (carpetas or en_trabajo) else [], "logo": self._logo()}

    @staticmethod
    def _tr(t):
        import i18n
        return i18n.traducir(t)

    @staticmethod
    def _logo():
        p = os.path.join(rutas.RECURSOS, "icono_fuente.png")
        return QUrl.fromLocalFile(p).toString() if os.path.isfile(p) else ""

    def sincronizar(self, forzar=False):
        v = self.v
        q = getattr(v, "popup_qml", None)
        if not forzar and (not self.widget.isVisible() or getattr(v, "popup_abierto", None) is not None or q is not None and q.abierto()):
            return
        try:
            t = getattr(v, "trabajo_qml", None)
            self._pon("t", t.raiz if t is not None else None)
            e = self._estado(forzar)
            self._pon("e", e, forzar)
            final = e["trabajo"] and v.trabajo is None
            if self._en_final and not final and self._boton_aviso is None and not self._aviso_de[2]:
                self.raiz.calla()                    # (se salió del final: lo que avisaba era de ese evento)
            self._en_final = final
            # (25-dic, visto en las capturas) al empezar a armar, lo que avisaba la sala ya no viene al caso: se quedaba 14 s encima del trabajo. Lo
            # que se avisa AL empezar (hace menos de un segundo) sí se queda
            if e["trabajo"] and not self._en_trabajo and self._boton_aviso is None and not self._aviso_de[2] and time.perf_counter() - self._aviso_t > 1.0:
                self.raiz.calla()
            self._en_trabajo = bool(e["trabajo"])
            if e["pagina"] == 4 or forzar:
                dh = v._datos_trailers()
                if not dh.get("propias") and not dh.get("largas") and getattr(v, "_pl_prepara", ""):
                    dh["prepara"] = v._datos_plantillas().get("prepara", "")      # (la primera vez, sin ninguna aún: cuál se prepara)
                self._pon("dh", dh, forzar)
            if e["pagina"] == 5 or forzar:
                self._pon("dv", v._datos_plantillas(), forzar)
            if e["pagina"] == 3 or forzar:
                self._pon("da", v._datos_ajustes(), forzar)
            activa = self.widget.isVisible() and not v.isMinimized()
            if bool(self.raiz.property("activa")) != activa:
                self.raiz.setProperty("activa", activa)
            self._lo_demas(True)
            self.teclado.sigue()
            if not forzar and v.focusWidget() is not self.widget:
                self.widget.setFocus()               # (tapa todo lo demás: tras un aviso, el teclado siempre vuelve aquí)
        except RuntimeError:                     # la ventana se está cerrando
            self.t.stop()
        except Exception as ex:
            if not getattr(self, "_quejado", False):
                self._quejado = True
                registro.info("Isla: no se pudo leer la ventana: %s" % ex)

    # ------------------------------------------------------------------ las fotos del evento
    def _pide_fotos(self, carpetas):
        """Unas pocas, repartidas por el evento, en su hilo (las JPG primero; sin fotos, cuadros de los videos)."""
        clave = tuple(carpetas)
        if clave == self._fotos_de or clave == self._pidiendo:
            return
        if not set(self._fotos_de or ()) & set(clave):
            self._fotos = []                         # otro evento: ni un momento con las fotos del de antes
        self._pidiendo = clave
        import qt_kit

        def hacer():
            import analizar_material
            import miniaturas
            fotos, videos, tope = [], [], time.monotonic() + 12.0
            for c in clave:
                for raiz, _d, archivos in os.walk(c):
                    for a in sorted(archivos):
                        r = os.path.join(raiz, a)
                        k = analizar_material.tipo_de_archivo(r)
                        if k == "foto":
                            fotos.append((r, k))
                        elif k:
                            videos.append((r, k))
                    if time.monotonic() > tope:
                        break
            ele = []
            for grupo, n in ((fotos, FOTOS), (videos, FOTOS // 2 if fotos else FOTOS)):
                if grupo and len(ele) < FOTOS:
                    paso = max(1, len(grupo) // n)
                    ele += grupo[paso // 2::paso][:FOTOS - len(ele) if grupo is videos else n]
            res = miniaturas.varias([(r, k, None) for r, k in ele], hilos=2, lado=LADO)
            return [QUrl.fromLocalFile(res[r]).toString() for r, _k in ele if res.get(r)]

        def listo(res, error):
            if self._pidiendo != clave:              # (mientras se leían llegó otro evento: estas ya no son)
                return
            self._pidiendo = None
            self._fotos_de = clave
            if error is None and res:
                self._fotos = list(res)
                self.sincronizar()
        qt_kit.correr_en_hilo(self.v, hacer, listo, baja=True)

    # ------------------------------------------------------------------ lo que se pulsa
    def _abre_videos(self):
        """La carpeta de los videos: la de lo recién armado o, al volver a abrir el programa, la del último evento (en su hilo: el Explorador tarda)."""
        import qt_kit
        v = self.v
        if v.chip_videos.isHidden():
            qt_kit.correr_en_hilo(v, v._abrir_terminado, lambda r, e: None, baja=True)
        else:
            v._abrir_videos()

    def _pide(self, accion, valor):
        if hasattr(valor, "toVariant"):
            try:
                valor = valor.toVariant()
            except Exception:
                pass
        if accion == "mover":                    # ya: con el botón aún apretado
            if self.v.windowHandle():
                self.v.windowHandle().startSystemMove()
                if rutas.ES_MAC:                 # macOS puede quedarse con el «soltar» del ratón: el fondo seguía apretado y la vez siguiente no movía
                    self.raiz.sueltaFondo()
            return
        QTimer.singleShot(0, lambda: self._haz(accion, valor))      # después del clic: lo que abre un aviso no corre dentro de QML

    def _haz(self, accion, valor):
        v, q = self.v, getattr(self.v, "popup_qml", None)
        # (doble clic: lo del primero sigue abierto; sin esto salían dos avisos iguales y contestar los dos lanzaba dos trabajos)
        if accion in self._haciendo or getattr(v, "popup_abierto", None) is not None or q is not None and q.abierto():
            return
        self._haciendo.append(accion)
        try:
            if accion == "a:buscar" and getattr(v, "actualizacion", None) and not v.b_actualizar.isHidden():
                v._instalar_ahora()                  # («1.9.150 ↓»: ya está bajada; con el aviso quitado, aquí se instala)
            elif accion[:2] in ("h:", "v:", "a:"):
                f = {"h": v._acciones_trailers, "v": v._acciones_plantillas, "a": v._acciones_ajustes}[accion[0]]().get(accion[2:])
                if f is not None:
                    f(valor)
            elif accion.startswith("editar_en:"):
                v._editar_en(accion.split(":", 1)[1])
            elif accion == "salida":
                clave, nombre = str(valor)[:2], str(valor)[2:]
                if clave == "d:":
                    v.pills[nombre].click()
                else:
                    v._marcar_plantilla_trailer(nombre, "plantillas_largas" if clave == "l:" else "plantillas_trailer")
            elif accion == "aviso_boton":
                f, self._boton_aviso = self._boton_aviso, None
                if f is not None:
                    f()
            elif accion == "cancelar":
                r = v.trabajo_qml.raiz if v.trabajo_qml is not None else None
                if r is not None and r.property("cancelarActivo") is not False and not r.property("final"):      # (cancelando ya, no pregunta otra vez)
                    r.cancelarClic.emit()
            elif accion == "empezar" and v.flujo == "cuenta":        # «Empiezo en 5»: ya
                v._armar_flujo()
            else:
                hacer = {"empezar": v._empezar_barra, "agregar": v._agregar_carpeta, "quitar": lambda: v._quitar_carpeta(str(valor)), "nombre": v._editar_nombre,
                         "ir": lambda: v._ir(str(valor)), "videos": self._abre_videos, "editar": v._editar_en_davinci, "renderizar": v._renderizar_editado,
                         "registro": v._ver_registro, "menu": v._menu_mas, "cola": v._menu_cola, "cancelar_copia": v._cancelar_copia, "min": v.showMinimized, "max": v._maximizar, "cerrar": v.close,
                         "aviso_mas": self._aviso_entero}.get(accion)
                if hacer is None:
                    registro.info("Isla: nadie atiende «%s»" % accion)
                    return
                hacer()
        except Exception as ex:
            registro.info("Isla: «%s» falló: %s: %s" % (accion, type(ex).__name__, ex))
            raise
        finally:
            self._haciendo.remove(accion)
            if self.puesta():
                self._salidas_t = self._hecho_t = 0.0      # (lo que cambió, ya)
                self.sincronizar(forzar=False)

# -*- coding: utf-8 -*-
"""
barra_qml.py - (1.7, la persona 19-nov: «quédate con QML / Qt Quick por partes») piezas de la ventana hechas en QML
(PROGRAMA/interfaz/qml), metidas en la ventana de widgets con QQuickWidget. Las pinta la tarjeta grafica (Qt Quick):
animaciones a 60 por segundo sin repintar la ventana.

    BarraQML(padre)         la barra del Inicio (qml/BarraInicio.qml): señales nombre / plantillas / trailer
    disponible()            False si Qt Quick no carga (la ventana usa entonces los botones de widgets de siempre)
Los iconos son los mismos de la ventana (piezas.icono) por un proveedor de imagenes: image://icono/<tipo>/<RRGGBB>/<lado>.
"""
import os
import sys
import time

from PySide6.QtCore import Qt, QUrl, QTimer, QPoint

import rutas
import piezas

# en el .exe la carpeta qml va junto a todo (sys._MEIPASS/qml); desde el codigo, en interfaz/qml
CARPETA = os.path.join(rutas.PROGRAMA, "qml") if getattr(sys, "frozen", False) else \
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml")


_mejora = rutas.mejora


# (15-dic, «pule más las animaciones y la interfaz») las mejoras de pulido que mira el QML: «pulido.m1102» (Interruptor),
# «m1031»/«m1034» (BarraInicio), «m1088» (Ajustes), «m1113» (Popup). Cada una se apaga con TRAILER_MEJORA_<n>=0.
# Segunda tanda: «m2202» (ayuda en dos líneas) y «m2203» (iconos sin repetir) en Ajustes, «m2204» (BarraInicio sin
# re-acomodar la fila mientras se abre «Empezar»), «m2205» (Tráilers sin plantillas: la pantalla de subir)
# Tercera tanda: «m1036» (el lápiz invita una vez), «m1105» (el icono de una ficha hace su gesto al encenderla),
# «m1156» (zonas de clic de 24 px como mínimo). Cuarta: «m1035» («Empezar» espera a la cuenta), «m1139» (el final
# se repite si terminó sin que nadie lo viera)
# Quinta: «m1157» (el video que no salió lleva «×»), «m1165» (un clic en la miniatura del final abre el video)
# Sexta (17-dic): «m2342» (velo de la ficha del microanálisis, títulos de Ajustes alineados, tarjeta del capítulo)
# Séptima (17-dic): «m2343» («Tu día» sobre el muro y la revisión de la cámara lenta con su tira)
# Octava (17-dic): «m2344» («La música» sobre los capítulos: golpes, compases y hasta dónde llenó DaVinci)
# Novena (17-dic): «m2345» (las pastillas de la revisión: el video solo en la primera de cada uno)
# (21-dic): «m2504» (Horizontal: los puntos del carrusel en dos grupos, «TRÁILERS» y «VIDEOS LARGOS»)
# (22-dic, la persona: «animaciones más impactantes y con datos reales»): 2610-2619, las escenas de «Analizar» e «IA y
# oído» (AnalisisEscena.qml, datos_analisis.py); 2620-2629, las de Armar al final (Armado*.qml, datos_armado.py)
# (24-dic, la persona: «mejora las animaciones»): «m2931» (las entradas de las páginas, en medio segundo), «m2934» (la tira de la
# espera, viva mientras no hay nada medido), «m2935» (se entra al armado por la esmeralda)
PULIDO_QML = (1031, 1034, 1035, 1036, 1102, 1113, 1139, 1156, 1165, 2204, 2205,
              2343, 2344, 2345, 2504, 2830, 2832, 2833, 2834, 2931, 2934, 2935) + tuple(range(2610, 2630)) + (3170, 3260, 3280, 3308, 3309)


def pulido():
    """{"m1102": True, …}: la propiedad de contexto «pulido» del motor QML (se lee una vez, al crearlo)."""
    # (23-dic) 2821: BarraTrabajo.qml, la barra a escala; 2885: los avisos de la página de trabajo, enteros y sin tapar nada
    return {"m%d" % n: bool(_mejora(n)) for n in PULIDO_QML + (2821, 2885)}


def disponible():
    if os.environ.get("TRAILER_QML") == "0":
        return False
    try:
        from PySide6.QtQuickWidgets import QQuickWidget  # noqa: F401
        return os.path.isfile(os.path.join(CARPETA, "BarraInicio.qml"))
    except Exception:
        return False


def _proveedor():
    from PySide6.QtQuick import QQuickImageProvider

    class Iconos(QQuickImageProvider):
        # (1.9.37, PROBADO y quitado: pedirlos en otro hilo —QQuickImageProvider.Image con ForceAsynchronousImageLoading—
        # dejaba la ventana COLGADA al abrir: el hilo de QML necesita el candado de Python y el de la ventana lo tenia)
        def __init__(self):
            super().__init__(QQuickImageProvider.Pixmap)

        def requestPixmap(self, ident, size, pedido):
            try:
                tipo, color, lado = (ident.split("/") + ["FFFFFF", "24"])[:3]
                return piezas.icono(tipo, "#" + color, float(lado))
            except Exception:
                from PySide6.QtGui import QPixmap
                return QPixmap()
    return Iconos()


def _proveedor_analisis():
    """(22-dic, mejora 2610) image://analisis/<nombre>: la película y las trazas que dibuja datos_analisis en su hilo, de
    memoria a la página. SOLO con Image sin «asynchronous» (si no, Qt lo llama desde su hilo: mira Iconos, arriba)."""
    from PySide6.QtQuick import QQuickImageProvider

    class Imagenes(QQuickImageProvider):
        def __init__(self):
            super().__init__(QQuickImageProvider.Pixmap)

        def requestPixmap(self, ident, size, pedido):
            from PySide6.QtGui import QPixmap
            try:
                import datos_analisis
                import mosaico_dia
                im = datos_analisis.la_imagen(ident)
                im = mosaico_dia.IMAGENES.get(ident) if im is None else im
                return QPixmap.fromImage(im) if im is not None else QPixmap()
            except Exception:
                return QPixmap()
    return Imagenes()


_QUIETO = []


def movimiento_reducido():
    """(1.7.8) ¿La persona pidio menos movimiento? Windows: «Mostrar animaciones» apagado (Configuración >
    Accesibilidad > Efectos visuales; SPI_GETCLIENTAREAANIMATION, una llamada que no pesa). TRAILER_QUIETO=1/0 lo
    fuerza (pruebas). Con menos movimiento se paran los adornos que se repiten; lo que informa sigue."""
    if not _QUIETO:
        v = os.environ.get("TRAILER_QUIETO")
        if v is None:                    # (8-dic, mejora 100) Ajustes > «Menos movimiento» manda sobre Windows
            v = menos_movimiento_guardado()
        if v is not None:
            _QUIETO.append(v == "1")
        elif sys.platform == "win32":
            try:
                import ctypes
                si = ctypes.c_int(1)
                ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(si), 0)
                _QUIETO.append(not bool(si.value))
            except Exception:
                _QUIETO.append(False)
        else:
            _QUIETO.append(False)
    return _QUIETO[0]


def menos_movimiento_guardado():
    """«1» / «0» si la persona lo eligió en Ajustes; None = como diga Windows. QSettings: liviano, sin el estado."""
    try:
        import rutas
        v = rutas.ajustes_ventana().value("menos_movimiento")
        return None if v in (None, "") else ("1" if str(v).lower() in ("1", "true") else "0")
    except Exception:
        return None


def poner_movimiento_reducido(si):
    """(8-dic, mejora 100) Ajustes > «Menos movimiento»: se guarda y las piezas QML lo toman YA (la propiedad
    «quieto» del motor compartido); las de widgets lo toman al volver a abrir."""
    try:
        import rutas
        rutas.ajustes_ventana().setValue("menos_movimiento", "1" if si else "0")
    except Exception:
        pass
    if _QUIETO:
        _QUIETO[0] = bool(si)
    else:
        _QUIETO.append(bool(si))
    if _MOTOR["e"] is not None:
        _MOTOR["e"].rootContext().setContextProperty("quieto", bool(si))


_MOTOR = {"e": None, "prov": set()}


def motor_qml():
    """(1.9.45, la persona: «al iniciar se queda trabado unos segundos»; MEDIDO: 0,67 s parada la ventana al crear la
    barra, y otros 0,1-0,2 s con cada pieza) cada QQuickWidget creaba SU motor QML y cada motor volvia a cargar Qt
    Quick (sus modulos, tipos e imagenes). Ahora todas las piezas (barra, mosaico, trabajo, popup y paginas) comparten
    UNO: lo caro se paga una vez."""
    if _MOTOR["e"] is None:
        from PySide6.QtQml import QQmlEngine
        from PySide6.QtWidgets import QApplication
        try:                                     # (8-dic, mejora 68) los qsTr() en inglés si se eligió
            import i18n
            i18n.instalar(QApplication.instance())
        except Exception:
            pass
        e = QQmlEngine(QApplication.instance())
        e.rootContext().setContextProperty("quieto", movimiento_reducido())
        e.rootContext().setContextProperty("pulido", pulido())
        e.addImageProvider("icono", _proveedor())
        e.addImageProvider("analisis", _proveedor_analisis())
        _MOTOR["e"] = e
        _MOTOR["prov"].update(("icono", "analisis"))
    return _MOTOR["e"]


VISTAS = []    # (8-dic, mejora 76) [(archivo, QQuickView)] de las piezas en ventana propia (medir_fluidez las mide)


def _vista_qml(archivo, padre, fondo="#0B0D0E"):
    """(8-dic, mejora 76, la persona eligió «al final, con interruptor») La pieza en una QQuickView DENTRO de la ventana
    (createWindowContainer): Qt la dibuja con SU hilo de dibujo (render loop «threaded») en vez de en el hilo de la
    ventana como un QQuickWidget. Solo con TRAILER_TRABAJO_VENTANA=1 (de fábrica, apagado): una ventana nativa no es
    transparente (se pinta con `fondo` y no con el cielo de detrás) y lo que se dibuja ENCIMA como capa (los popups en
    QQuickWidget) queda debajo de ella. Devuelve el contenedor (QWidget) con .rootObject() como un QQuickWidget."""
    from PySide6.QtQuick import QQuickView
    from PySide6.QtWidgets import QWidget
    from PySide6.QtGui import QColor
    v = QQuickView(motor_qml(), None)
    v.setResizeMode(QQuickView.SizeRootObjectToView)
    v.setColor(QColor(fondo))
    v.setSource(QUrl.fromLocalFile(os.path.join(CARPETA, archivo)))
    if v.status() == QQuickView.Error:
        raise RuntimeError("; ".join(e.toString() for e in v.errors()))
    caja = QWidget.createWindowContainer(v, padre)
    caja.rootObject = v.rootObject
    caja.quickWindow = lambda: v
    caja.source = v.source
    caja._vista = v
    VISTAS.append((archivo, v))
    try:
        v.rootObject().setProperty("familia", padre.font().family())
    except Exception:
        pass
    return caja


def trabajo_en_ventana():
    return os.environ.get("TRAILER_TRABAJO_VENTANA") == "1"


_ADELANTADAS = {}


def adelanta(*archivos):
    """(29-dic, mejora 3297; VISTO en el registro: la ventana 1,8 s trabada al elegir «Isla» por primera vez) Trae y compila esas piezas en el hilo
    de Qt que carga el QML: cuando la ventana las pida, solo le queda crearlas. MEDIDO recién instalado: «Isla», de 900-1100 ms a 100, y mientras
    se traen la ventana no para más de 7."""
    if not _mejora(3297):
        return
    from PySide6.QtQml import QQmlComponent
    motor = motor_qml()
    for a in archivos:
        if a not in _ADELANTADAS:                # (del motor, que las borra con él: guardadas para que lo compilado no se suelte)
            _ADELANTADAS[a] = QQmlComponent(motor, QUrl.fromLocalFile(os.path.join(CARPETA, a)), QQmlComponent.Asynchronous, motor)


def trayendo():
    """¿Queda alguna pieza a medio traer? Crearla ahora haría esperar a la ventana lo que falte."""
    return any(c.isLoading() for c in _ADELANTADAS.values())


def _pieza_qml(archivo, padre, proveedores=None, suelta=False):
    """suelta: ¿esta pieza recibe lo que se arrastra? (24-dic, VISTO con los arrastres repartidos como los del sistema: un
    QQuickWidget acepta de fábrica TODO lo que le pasa por encima y se lo queda sin decir nada: soltar otro evento sobre la
    página del armado nunca llegaba a la cola, en Ajustes no pasaba nada y entrando por la barra de abajo no salía «Suelta
    aquí»). Las que no lo usan lo dejan pasar a la ventana."""
    from PySide6.QtQuickWidgets import QQuickWidget
    motor = motor_qml()
    q = QQuickWidget(motor, padre)
    q.setAcceptDrops(bool(suelta))
    for nombre, prov in (proveedores or {}).items():
        if nombre not in _MOTOR["prov"]:         # (un proveedor por nombre en el motor compartido)
            motor.addImageProvider(nombre, prov)
            _MOTOR["prov"].add(nombre)
    q.setResizeMode(QQuickWidget.SizeRootObjectToView)
    q.setAttribute(Qt.WA_AlwaysStackOnTop, True)     # transparente sobre el cielo de la ventana
    q.setClearColor(Qt.transparent)
    if padre is not None:                           # (25-dic) nace con su letra: en la Mac «Segoe UI» no existe y Qt recorría todas (81-256 ms)
        q.setInitialProperties({"familia": padre.font().family()})
    q.setSource(QUrl.fromLocalFile(os.path.join(CARPETA, archivo)))
    if q.status() == QQuickWidget.Error:
        raise RuntimeError("; ".join(e.toString() for e in q.errors()))
    try:                                            # la misma letra que la ventana (el estilo: Segoe UI Variable)
        q.rootObject().setProperty("familia", padre.font().family())
    except Exception:
        pass
    return q


class BarraQML:
    """La barra del Inicio. Se usa como un widget (self.widget) y avisa con sus señales (callbacks)."""

    def __init__(self, padre, al_nombre, al_plantillas, al_trailer, al_empezar=None):
        self.widget = _pieza_qml("BarraInicio.qml", padre)
        self.raiz = self.widget.rootObject()
        self.raiz.nombreClic.connect(al_nombre)
        self.raiz.plantillasClic.connect(al_plantillas)
        self.raiz.trailerClic.connect(al_trailer)
        if al_empezar is not None:              # (1.9.32) «Empezar» de la sala de espera, dentro de la barra
            self.raiz.empezarClic.connect(lambda: QTimer.singleShot(0, al_empezar))
        self.reescalar()
        # (1.9.12) el destello que cruza los botones verdes solo con la ventana en uso (piezas.en_uso)
        self.t = QTimer(self.widget, interval=500)
        self.t.timeout.connect(self._uso)
        self.t.start()

    def _uso(self):
        try:
            v = self.widget.isVisible() and piezas.en_uso(self.widget)
            if bool(self.raiz.property("activa")) != v:
                self.raiz.setProperty("activa", v)
        except Exception:
            pass

    def reescalar(self):
        px = piezas.px
        self.raiz.setProperty("tam", px(36))
        self.raiz.setProperty("radio", px(40))
        self.raiz.setProperty("icono", px(46))
        self.widget.setFixedHeight(px(150))

    def poner_nombre(self, texto, ayuda=""):
        self.raiz.setProperty("nombre", texto)
        self.widget.setToolTip(ayuda)

    def poner_contando(self, si):
        """(15-dic, mejora 1035) La sala aún cuenta lo que trae: «Empezar» lleva un arco en vez del play y no arma."""
        try:
            if bool(self.raiz.property("contando")) != bool(si):
                self.raiz.setProperty("contando", bool(si))
        except Exception:
            pass

    def invitar(self):
        """(15-dic, mejora 1036) Al entrar al Inicio con «Pon el nombre»: el lápiz gira 8° y vuelve, UNA vez."""
        try:
            self.raiz.setProperty("invitarN", int(self.raiz.property("invitarN") or 0) + 1)
        except Exception:
            pass

    def entrar(self, espera=0):
        """(24-dic, mejora 2930) Al volver al Inicio la barra llega con lo demás: `espera` ms escondida y sube a su sitio."""
        try:
            self.raiz.entrar(int(espera))
        except Exception:
            pass

    def poner_empezar(self, si):
        """(1.9.32) En la sala de espera la barra lleva «Empezar» (propuesta 3, «Fichas con su cuenta»)."""
        if bool(self.raiz.property("conEmpezar")) != bool(si):
            self.raiz.setProperty("conEmpezar", bool(si))

    def poner_eleccion(self, plantillas, trailer):
        """(1.8.5) Lo que va a salir: plantillas = [nombres], trailer = texto («Horizontal y vertical») o "" si no."""
        n = len(plantillas)
        self.raiz.setProperty("plantillasOn", bool(n))
        self.raiz.setProperty("plantillasDetalle", "%d elegida%s" % (n, "" if n == 1 else "s") if n else "")
        self.raiz.setProperty("trailerOn", bool(trailer))
        self.raiz.setProperty("trailerDetalle", trailer or "")


# ---------------------------------------------------------------- (1.7) la pantalla de trabajo (qml/Trabajo.qml)
# Los adaptadores tienen la MISMA API que piezas.Pasos y piezas.Versiones (la ventana los usa igual): guardan el estado
# y se lo pasan al QML en cada cambio.
class PasosQML:
    def __init__(self, vista, pasos, estado=None):
        self._v = vista
        import i18n                              # (8-dic, mejora 68)
        self.pasos = [(c, i18n.traducir(n)) for c, n in pasos]
        self.estado = dict(estado) if estado else {c: "pendiente" for c, _ in self.pasos}
        self.detalles = {}                       # (23-nov) clave -> {detalle, tiempo, pct, desde} (interfaz/progreso.py)

    def _enviar(self):
        filas = []
        for c, n in self.pasos:
            d = self.detalles.get(c) or {}
            filas.append({"clave": c, "nombre": n, "estado": self.estado[c], "detalle": d.get("detalle", ""),
                          "tiempo": d.get("tiempo", ""), "pct": float(d.get("pct", -1.0)),
                          "desde": float(d.get("desde", 0.0)), "resta": float(d.get("resta", -1.0)),
                          "sale": float(d.get("sale", -1.0)),        # (23-dic) lo que le falta al video que sale ahora
                          # (23-dic, mejoras 2820 y 2821) lo que se calcula que tardará, lo que ocupa en la barra (s), sus
                          # tramos (texto JSON: se lee una vez) y en qué va por dentro («analizar» o «ia»: qué escena toca)
                          "est": float(d.get("est", -1.0)), "ancho": float(d.get("ancho", 0.0)),
                          "tramos": d.get("tramos", ""), "fase": d.get("fase", c)})
        self._v.raiz.setProperty("pasos", filas)

    def reiniciar(self):
        self.estado = {c: "pendiente" for c, _ in self.pasos}
        self.detalles = {}
        self._enviar()

    def poner_detalles(self, detalles):
        """(23-nov) Lo que lleva cada paso: {clave: {detalle, tiempo, pct (0-1; -1 sin cuenta), desde (ms)}}. Solo se
        manda si cambio algo (se llama cada 2 s y con cada linea)."""
        if detalles != self.detalles:
            self.detalles = {c: dict(d) for c, d in detalles.items()}
            self._enviar()

    def poner(self, clave, estado):
        if clave not in self.estado:
            return
        if estado == "activo":                       # los de antes quedan hechos
            for c, _ in self.pasos:
                if c == clave:
                    break
                if self.estado[c] in ("pendiente", "activo"):
                    self.estado[c] = "hecho"
        self.estado[clave] = estado
        self._enviar()

    def activo(self):
        return next((c for c, _ in self.pasos if self.estado[c] == "activo"), None)

    def renombrar(self, clave, nombre):
        """(2-dic) El nombre de un paso para este trabajo («Abrir DaVinci» al renderizar lo editado)."""
        nuevos = [(c, nombre if c == clave else n) for c, n in self.pasos]
        if nuevos != self.pasos:
            self.pasos = nuevos
            self._enviar()

    def poner_estados(self, estados):
        """(1.9.33, la persona: «ya armó el video y dice que está analizando») la fila COPIA el estado de cada paso del
        avance real (progreso.Progreso: la unica fuente); un error ya marcado no se pisa. Solo manda si cambio algo."""
        cambio = False
        for c, e in (estados or {}).items():
            if c in self.estado and e and self.estado[c] != e and self.estado[c] != "error":
                self.estado[c] = e
                cambio = True
        if cambio:
            self._enviar()


class _FilaQML:
    def __init__(self, padre, etiqueta):
        self._p = padre
        self.etiqueta = etiqueta
        self.estado, self.pct, self.texto, self.detalle = "cola", 0.0, "En cola", ""
        self.hora = ""                           # (2-dic) «sale ~11:44» / «salió 11:03»
        self.ruta = ""                           # (2-dic) el video terminado (doble clic en su tarjeta lo abre)

    def poner(self, estado, texto, pct=None, detalle=""):
        import piezas                            # (8-dic, mejora 73) «Listo · 2:05»
        import i18n
        texto = i18n.traducir(piezas.con_tiempo(self, estado, texto))
        self.estado, self.texto, self.detalle = estado, texto, detalle or ""
        if pct is not None:
            self.pct = max(0.0, min(1.0, pct))
        self._p._enviar()


class _BotonQML:
    """«Cancelar»: setEnabled / setText como un QPushButton."""

    def __init__(self, padre):
        self._p = padre
        self._activo, self._texto = True, "Cancelar"

    def setEnabled(self, si):
        self._activo = bool(si)
        self._p._v.raiz.setProperty("cancelarActivo", self._activo)

    def isEnabled(self):
        return self._activo

    def setText(self, t):
        self._texto = t
        self._p._v.raiz.setProperty("cancelarTexto", t)

    def text(self):
        return self._texto


class VersionesQML:
    def __init__(self, vista):
        self._v = vista
        self.filas = {}
        self.cortos = {}                         # (23-dic, mejora 2854) etiqueta -> «30 min», «Horizontal 2»: lo que cabe en su tarjeta
        self.nombres = {}                        # (5-dic) etiqueta -> nombre de entrega («TRAILER FINAL ANA (1 MIN)»)
        self.b_cancelar = _BotonQML(self)

    def _enviar(self):
        self._v.raiz.setProperty("versiones", [{"etq": e, "estado": f.estado, "texto": f.texto, "pct": f.pct,
                                                "detalle": f.detalle, "hora": f.hora, "ruta": bool(f.ruta),
                                                "nombre": self.nombres.get(e, ""), "corto": self.cortos.get(e, "")}
                                               for e, f in self.filas.items()])

    def poner_ruta(self, etiqueta, ruta):
        """(2-dic) El archivo terminado de esa version (o su nombre, si aun no se sabe la carpeta): su tarjeta se abre con
        doble clic. Solo manda si cambio."""
        f = self.filas.get(etiqueta)
        if f is not None and ruta and f.ruta != ruta:
            f.ruta = ruta
            self._enviar()

    def ruta(self, etiqueta):
        f = self.filas.get(etiqueta)
        return f.ruta if f is not None else ""

    def poner_nombres(self, nombres, cortos=None):
        """(5-dic) {version: «TRAILER FINAL ANA (1 MIN)»}: el nombre con que sale cada video. Solo manda si cambió."""
        nombres, cortos = dict(nombres or {}), dict(cortos or {})
        if nombres != self.nombres or cortos != self.cortos:
            self.nombres, self.cortos = nombres, cortos
            self._enviar()

    def poner_horas(self, horas):
        """(2-dic) {version: «sale ~11:44»}: cuando sale cada video del render. Solo manda si cambio algo."""
        cambio = False
        for e, f in self.filas.items():
            h = (horas or {}).get(e, "")
            if f.hora != h:
                f.hora, cambio = h, True
        if cambio:
            self._enviar()

    def poner_versiones(self, etiquetas):
        self.filas = {e: _FilaQML(self, e) for e in etiquetas}
        self.b_cancelar.setEnabled(True)
        self.b_cancelar.setText("Cancelar")
        self._enviar()

    def poner(self, etiqueta, estado, texto, pct=None, detalle=""):
        f = self.filas.get(etiqueta)
        if f is not None:
            f.poner(estado, texto, pct, detalle)

    def poner_eta(self, html):
        self._v.raiz.setProperty("eta", html or "")


def abrir_en_hilo(ruta):
    """(2-dic) Abre un archivo o carpeta con el programa del sistema (reproductor, visor de fotos, Explorador) en un hilo
    aparte: ShellExecute / «open» no tocan el hilo de la ventana."""
    import threading

    def abrir():
        try:
            if sys.platform == "win32":
                os.startfile(ruta)
            else:
                import subprocess
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", ruta])
        except Exception:
            pass
    if ruta and os.path.exists(ruta):
        threading.Thread(target=abrir, daemon=True, name="abrir").start()
        return True
    return False


class TrabajoQML:
    """La pantalla de trabajo: self.widget (QQuickWidget), self.pasos y self.versiones (adaptadores)."""

    def __init__(self, padre, pasos, al_cancelar, previo_pasos=None, previo_versiones=None):
        if trabajo_en_ventana():                 # (8-dic, mejora 76) con su propio hilo de dibujo
            try:
                self.widget = _vista_qml("Trabajo.qml", padre)
            except Exception:
                self.widget = _pieza_qml("Trabajo.qml", padre)
        else:
            self.widget = _pieza_qml("Trabajo.qml", padre)
        self.raiz = self.widget.rootObject()
        self.raiz.cancelarClic.connect(al_cancelar)
        # (1.9.38) la hoja REVISAR se abre con el visor de fotos de la PC. (2-dic) en un hilo: ShellExecute en el hilo de
        # la ventana la paraba hasta medio segundo mientras el sistema elegia el programa
        self.raiz.abrirArchivo.connect(lambda ruta: abrir_en_hilo(ruta) if ruta else None)
        self.pasos = PasosQML(self, pasos, getattr(previo_pasos, "estado", None))
        self.versiones = VersionesQML(self)
        if previo_versiones is not None and previo_versiones.filas:     # lo que ya mostraba la de widgets
            self.versiones.poner_versiones(list(previo_versiones.filas))
            for e, f in previo_versiones.filas.items():
                self.versiones.filas[e].poner(f.estado, f.texto, f.pct, f.detalle)
        self.raiz.implicitHeightChanged.connect(self._alto)
        self.reescalar()
        self.pasos._enviar()
        self.versiones._enviar()

    def entrar(self):
        self.raiz.setProperty("ventanaVista", True)
        self.raiz.entrar()
        QTimer.singleShot(0, self._alto)

    def entra_ya(self):
        """(24-dic, mejora 2935) La entrada desde el principio, con el primer cuadro del astrolabio ya pintado: preparar el
        trabajo para la ventana 0,1 s y la página llegaba antes de que él se moviera."""
        try:
            self.raiz.entraYa()
        except Exception:
            pass

    def volver(self):
        """(24-dic, mejora 2930) Se vuelve al Inicio con un trabajo a la vista: la página llega (fundido corto y subida) después
        de que se va la de antes. Nada de su historia empieza de nuevo."""
        try:
            self.raiz.volver()
        except Exception:
            pass

    def poner_ahora(self, texto):
        """(23-nov) La linea de lo que esta haciendo (bajo los pasos)."""
        if self.raiz.property("ahora") != (texto or ""):
            self.raiz.setProperty("ahora", texto or "")

    def poner_inicio(self, t):
        """(23-nov) Desde cuando trabaja (segundos de la epoca): el pie cuenta «Lleva 12:34». None/0 = ya no."""
        self.raiz.setProperty("inicio", float(t) * 1000.0 if t else 0.0)

    # (1-dic, la persona: «que sea toda la página de ese armado con animaciones y procesos») la pagina entera: el orbe
    # con el avance de todo, el escenario de cada paso con las miniaturas reales y el final con su palomita
    def poner_progreso(self, f):
        f = max(0.0, min(1.0, float(f or 0.0)))
        if abs(float(self.raiz.property("progreso") or 0.0) - f) >= 0.002:
            self.raiz.setProperty("progreso", f)

    def poner_fotos(self, rutas_jpg, nombres=None, notas=None):
        """Miniaturas del material (rutas de .jpg) para las escenas; [] = tarjetas de color. (1.9.36) nombres: el archivo
        de cada una (la escena de la IA muestra la toma que esta mirando de verdad). (7-dic) notas: {archivo: nitidez
        0-100} de lo ya analizado: la ola del muro enseña la de cada tesela, como en el ejemplo."""
        self.raiz.setProperty("notasMuro", dict(notas or {}))
        self.raiz.setProperty("fotosNombres", list(nombres or []))
        self.raiz.setProperty("fotos", [QUrl.fromLocalFile(r).toString() for r in rutas_jpg or []])

    def poner_eventos(self, eventos):
        """(1.9.36, la persona: «las animaciones del armado tienen incoherencias y no datos reales») lo que de verdad
        pasa, leido del registro (trailer_xv._evento_trabajo): la toma que mira la IA y lo que vio, las versiones
        armadas con sus clips, el audio masterizado (LUFS antes y ahora) y cada revision del video terminado.
        (23-dic) Lo que llega en la misma vuelta de la ventana se pone UNA vez, con lo último (`eventos` lleva todo lo de
        antes): cada uno le cuesta a la página 3-4 ms, y al volver a armar una boda de 137 videos llegaban diez seguidos
        (MEDIDO: un parón de 56 ms justo al entrar «el día»)."""
        self._eventos = dict(eventos or {})
        if not self._eventos:                        # un trabajo nuevo: a cero ya
            self._eventos_pide = False
            self.raiz.setProperty("eventos", {})
        elif not self.__dict__.get("_eventos_pide"):
            self._eventos_pide = True
            QTimer.singleShot(0, self._eventos_ya)

    def _eventos_ya(self):
        if not self.__dict__.get("_eventos_pide"):
            return
        self._eventos_pide = False
        try:
            self.raiz.setProperty("eventos", self._eventos)
        except RuntimeError:                         # la ventana se cerró entre medias
            pass

    def buzon(self, propiedad):
        """(22-dic) La función entregar(d, parte=False) de esa propiedad de la página («datosAnalisis», «datosArmado»):
        se llama desde cualquier hilo (Buzon)."""
        b = self.__dict__.setdefault("_buzones", {})
        if propiedad not in b:
            b[propiedad] = Buzon(self.raiz, propiedad, self.widget)
        return b[propiedad].entregar

    def poner_final(self, estado, texto=""):
        """«ok», «aviso», «error» o "" (trabajando)."""
        self.raiz.setProperty("finalTexto", texto or "")
        self.raiz.setProperty("final", estado or "")

    def repetir_final(self):
        """(15-dic, mejora 1139) El final terminó sin verse: se repite una vez (destello y tarjetas en cascada)."""
        self.raiz.setProperty("repetirN", int(self.raiz.property("repetirN") or 0) + 1)

    def pagina(self, si):
        """Trabajando, la pieza ocupa toda la pagina (crece con ella); si no, su alto de siempre."""
        from PySide6.QtWidgets import QSizePolicy
        self._pagina = bool(si)
        self.raiz.setProperty("enPagina", bool(si))   # (5-dic) fuera de la página, Trabajo.qml no mueve nada
        q = self.widget
        if si:
            q.setMinimumHeight(0)
            q.setMaximumHeight(16777215)
            q.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        else:
            q.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
            self._alto()

    def _alto(self):
        if getattr(self, "_pagina", False):
            return
        # (medido: si cambia de alto mientras esta escondido, QQuickWidget sigue pintando en el lienzo de antes y
        # todo sale estirado) ya a la vista, se le cambia el alto de nuevo para que rehaga su lienzo
        h = int(self.raiz.property("implicitHeight")) + 2
        q = self.widget
        if q.isVisible() and q.height() == h:
            q.setFixedHeight(h + 1)
        q.setFixedHeight(h)
        if not q.isVisible():
            self._pendiente = True
        elif getattr(self, "_pendiente", False):
            self._pendiente = False
            QTimer.singleShot(0, self._alto)

    def reescalar(self):
        self.raiz.setProperty("escala", piezas.ESCALA)
        self._alto()


# ---------------------------------------------------------------- (1.7, parte 3) los popups (qml/Popup.qml)
from PySide6.QtCore import QObject as _QObject, QEvent as _QEvent, Signal as _Senal


class _AlVerse(_QObject):
    """(15-dic, mejora 1193) Avisa al mostrarse (True) o esconderse (False) un widget: también cuando lo que se
    esconde es su página o su ventana (Qt manda Show/Hide a los hijos que se ven o dejan de verse)."""

    def __init__(self, padre, al_cambiar):
        super().__init__(padre)
        self._f = al_cambiar

    def eventFilter(self, o, e):
        t = e.type()
        if t == _QEvent.Show:
            self._f(True)
        elif t == _QEvent.Hide:
            self._f(False)
        return False


class Buzon(_QObject):
    """(22-dic) Lo que los módulos de datos (datos_analisis.py, datos_armado.py) le mandan a la página de trabajo.
    entregar(d) se llama desde cualquier hilo; lo que llega en JUNTA_MS se junta y se pone UNA vez en el hilo de la
    ventana: el dict entero en `propiedad`, o solo las claves que cambian (parte=True) en «<propiedad>Parte»."""
    JUNTA_MS = 80
    _llego = _Senal(object, bool)

    def __init__(self, raiz, propiedad, padre=None):
        super().__init__(padre)
        self._raiz, self._prop = raiz, propiedad
        self._todo, self._parte = None, {}
        self._t = QTimer(self, singleShot=True, interval=self.JUNTA_MS)
        self._t.timeout.connect(self._soltar)
        # (23-dic, VISTO: «Escuchando 10 de 45» con los 45 ya escuchados) todo por la misma cola: lo que manda la ventana
        # entraba al momento y lo de un hilo, de antes, después: ganaba lo viejo
        self._llego.connect(self._guardar, Qt.QueuedConnection)

    def entregar(self, d, parte=False):
        try:
            self._llego.emit(dict(d or {}), bool(parte))
        except RuntimeError:                 # la ventana ya se cerró
            pass

    def _guardar(self, d, parte):
        if not parte:
            self._todo, self._parte = d, {}
        elif self._todo is not None:
            self._todo.update(d)
        else:
            self._parte.update(d)
        if not self._t.isActive():
            self._t.start()

    def _soltar(self):
        todo, parte = self._todo, self._parte
        self._todo, self._parte = None, {}
        try:
            if todo is not None:
                self._raiz.setProperty(self._prop, todo)
            elif parte:
                self._raiz.setProperty(self._prop + "Parte", parte)
        except RuntimeError:
            pass


class EsperaQML:
    """(22-dic, mejora 2617) La tira de la sala de espera (qml/AnalisisEspera.qml): lo que el análisis va midiendo, oyendo y
    viendo mientras la persona escribe el nombre. entregar(d, parte) recibe su parte de datos_analisis (Datos.poner_tira)."""
    ALTO = 146                               # como en la maqueta (piezas.px)

    def __init__(self, padre):
        self.widget = _pieza_qml("AnalisisEspera.qml", padre)
        self.raiz = self.widget.rootObject()
        self.entregar = Buzon(self.raiz, "datos", self.widget).entregar
        self._vista = _AlVerse(self.widget, lambda si: self.raiz.setProperty("aVista", bool(si)))
        self.widget.installEventFilter(self._vista)
        self.reescalar()

    def entrar(self, espera=0):
        """(24-dic, mejora 2930) Al volver al Inicio, la tira llega con las demás piezas."""
        try:
            self.raiz.entrar(int(espera))
        except Exception:
            pass

    def decir(self, texto):
        """(23-dic, mejora 2834) Lo que hace el análisis en este momento, mientras no hay nada medido que enseñar."""
        self.raiz.setProperty("dice", texto or "")

    def reescalar(self):
        self.raiz.setProperty("escala", piezas.ESCALA)
        self.widget.setFixedHeight(piezas.px(self.ALTO))


class SoltarQML:
    """(24-dic, mejora 2932) «Suelta aquí la carpeta del evento» (qml/Soltar.qml), sobre toda la ventana mientras se arrastra
    algo encima. mostrar() · ocultar() (se fue sin soltar) · caer(punto, al_llegar) (se soltó: la tarjeta se mete en la
    esmeralda). La ventana sigue recibiendo el arrastre: esta pieza no acepta nada."""
    VUELO_S = 0.75                           # lo más que se espera al viaje (dura 0,43 s)

    def __init__(self, ventana):
        self.v = ventana
        self.widget = _pieza_qml("Soltar.qml", ventana)      # (no acepta arrastres: siguen siendo de la ventana)
        self.widget._de_paso = True                          # piezas.tapar_quick no la guarda: se va sola al salir o soltar
        self.widget.setFocusPolicy(Qt.NoFocus)
        self.widget.hide()
        self.raiz = self.widget.rootObject()
        self.raiz.fuera.connect(self._fuera)
        self.raiz.llego.connect(self._llego)
        self._al_llegar, self._cayo = None, 0.0

    def mostrar(self, titulo, texto=""):
        self._cayo = 0.0
        self.raiz.setProperty("escala", piezas.ESCALA)
        self.raiz.setProperty("titulo", titulo)
        self.raiz.setProperty("texto", texto)
        self.widget.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.widget.setGeometry(self.v.rect())
        self.widget.show()
        self.widget.raise_()
        self.raiz.entrar()

    def a_la_vista(self):
        return self.widget.isVisible()

    def ocultar(self):
        if self.widget.isVisible() and not self.volando():
            self.widget.setAttribute(Qt.WA_TransparentForMouseEvents, True)     # yéndose ya no tapa los clics
            self.raiz.salir()

    def caer(self, punto, al_llegar=None):
        if not self.widget.isVisible():
            if al_llegar is not None:
                al_llegar()
            return
        self._al_llegar, self._cayo = al_llegar, time.monotonic()
        self.widget.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.raiz.caer(float(punto.x()), float(punto.y()))

    def volando(self):
        """¿La tarjeta aún va de camino a la esmeralda? (lo que sigue la espera: trailer_xv._fin_copia)"""
        return bool(self._cayo) and time.monotonic() - self._cayo < self.VUELO_S

    def _llego(self):
        self._cayo = 0.0
        f, self._al_llegar = self._al_llegar, None
        if f is not None:
            f()

    def _fuera(self):
        self._cayo = 0.0
        self.widget.hide()


class _Fondo:
    """La foto borrosa de la ventana que va detras del popup (image://fondo/<n>)."""

    def __init__(self):
        from PySide6.QtQuick import QQuickImageProvider

        class Prov(QQuickImageProvider):
            def __init__(self, dueno):
                super().__init__(QQuickImageProvider.Pixmap)
                self.dueno = dueno

            def requestPixmap(self, ident, size, pedido):
                from PySide6.QtGui import QPixmap
                return self.dueno.pm if self.dueno.pm is not None else QPixmap()
        self.pm = None
        self.prov = Prov(self)


class _BotonPrueba:
    """Para las pruebas (piezas.preguntar deja ventana.popup_abierto): pop.botones[i].click() responde."""

    def __init__(self, popup, i):
        self.popup, self.i = popup, i

    def click(self):
        self.popup.raiz.cerrar(self.i)


class _TabAdentro(_QObject):
    """Tab y Mayús+Tab, para lo de dentro del aviso: Qt se los daba a los botones de la ventana (tapados) y ni Intro ni Esc volvían a servir."""

    def eventFilter(self, o, e):
        if e.type() == _QEvent.KeyPress and e.key() in (Qt.Key_Tab, Qt.Key_Backtab):
            from PySide6.QtCore import QCoreApplication
            QCoreApplication.sendEvent(o.quickWindow(), e)
            return True
        return False


class PopupQML:
    """El popup de la ventana en QML. preguntar(...) -> (boton, resultado de la forma). Una sola a la vez: si ya hay
    uno abierto, abierto() es True y piezas.preguntar usa el de widgets."""

    def __init__(self, ventana):
        self.v = ventana
        self.fondo = _Fondo()
        # (suelta: con un aviso abierto, lo que se arrastre encima se queda en él: no cambia el evento por detrás)
        self.widget = _pieza_qml("Popup.qml", ventana, {"fondo": self.fondo.prov}, suelta=True)
        self.widget.setFocusPolicy(Qt.StrongFocus)
        self._tab = _TabAdentro(self.widget)
        self.widget.installEventFilter(self._tab)
        self.widget.hide()
        self.raiz = self.widget.rootObject()
        self.raiz.respuesta.connect(self._respuesta)
        self.raiz.cerrandoChanged.connect(self._saliendo)
        self._tapados = []
        self._bucle, self._r, self._n = None, None, 0
        self.botones = []

    def abierto(self):
        return self._bucle is not None

    def cambiar(self, **p):
        """(25-dic) Cambia el aviso ABIERTO sin cerrarlo (titulo, datos, botones, esc…): «Preparando para editar» pasa a los
        pasos en la misma tarjeta. False si ya no está."""
        if self._bucle is None or self.raiz.property("cerrando"):
            return False
        for k, v in p.items():
            self.raiz.setProperty(k, v)
        if "botones" in p:
            self.botones = [_BotonPrueba(self, i) for i in range(len(p["botones"]))]
        return True

    def _tapar(self, n):
        if self._bucle is not None and n == self._n and not self.raiz.property("cerrando"):
            self._tapados = piezas.tapar_quick(self.v, menos=self.widget)

    def _saliendo(self):
        """(23-dic, mejora 2831, VISTO: el aviso se iba y detrás quedaba el Inicio sin su barra —o Ajustes entero en
        negro— hasta el final) en cuanto empieza a irse, lo de abajo ya está puesto: el aviso, encima, se funde sobre ello."""
        if self.raiz.property("cerrando") and self._bucle is not None and piezas._mejora(2831):
            tapados, self._tapados = self._tapados, []
            piezas.destapar_quick(tapados)
            self.widget.raise_()

    def _respuesta(self, i, js):
        import json
        try:
            self._r = (int(i), json.loads(js or "{}"))
        except Exception:
            self._r = (int(i), {})
        if self._bucle is not None:
            self._bucle.quit()

    def preguntar(self, titulo, texto="", botones=("Entendido",), tipo="info", primario=0, escape=None, forma="",
                  datos=None):
        from PySide6.QtCore import QEventLoop
        v = self.v
        botones = list(botones)
        escape = len(botones) - 1 if escape is None else escape
        try:                                        # lo de atras, borroso (achicar: barato)
            foto = v.grab()
            # (1.9.0) va CHICA: la tarjeta de video la estira suave al tamaño de la ventana (Image smooth, gratis);
            # agrandarla aqui costaba 3-20 ms y subir a la tarjeta una imagen de 10 MB
            self.fondo.pm = foto.scaled(max(1, foto.width() // 12), max(1, foto.height() // 12), Qt.IgnoreAspectRatio,
                                        Qt.SmoothTransformation)
        except Exception:
            self.fondo.pm = None
        foco = piezas.foco_antes()                  # (15-dic, mejora 1151) al cerrar, el foco vuelve a su control
        # la barra y el trabajo (tambien QML) no se ven encima. (23-dic, mejora 2831, VISTO: en Ajustes la página entera se
        # iba a negro antes de que el aviso la tapara) se esconden cuando el aviso YA la tapa (entra en 240 ms, encima)
        tarde = piezas._mejora(2831)
        self._tapados = [] if tarde else piezas.tapar_quick(v)
        detenido = piezas.pausar_debajo(v)          # (7-dic) lo animado de abajo no se ve: ni pinta ni decodifica
        self._n += 1
        r = self.raiz
        r.setProperty("isla", bool(getattr(v, "_isla_puesta", bool)()))     # (25-dic) también el primer aviso, recién abierto el programa
        r.setProperty("escala", piezas.ESCALA)
        r.setProperty("fondo", "image://fondo/%d" % self._n)
        r.setProperty("titulo", titulo or "")
        r.setProperty("texto", texto or "")
        r.setProperty("botones", botones)
        r.setProperty("tipo", tipo or "info")
        r.setProperty("primario", int(primario))
        r.setProperty("esc", int(escape))
        r.setProperty("forma", "")                  # (la forma, de nuevo: reabierta tal cual enseñaba lo escrito y cancelado, y guardaba lo de antes)
        r.setProperty("datos", datos or {})
        r.setProperty("forma", forma or "")
        self.botones = [_BotonPrueba(self, i) for i in range(len(botones))]
        self.widget.setGeometry(v.rect())
        if tarde:
            QTimer.singleShot(320, lambda n=self._n: self._tapar(n))
        self.widget.show()
        self.widget.raise_()
        self.widget.setFocus()
        self._r = None
        r.abrir()
        self._bucle = QEventLoop()
        try:
            self._bucle.exec()
        finally:
            self._bucle = None
            self.widget.hide()
            tapados, self._tapados = self._tapados, []
            piezas.destapar_quick(tapados)
            piezas.seguir_debajo(detenido)
            piezas.foco_volver(foco)
        return self._r if self._r is not None else (escape, {})


# ---------------------------------------------------------------- (1.7, parte 4) las paginas (qml/Trailers, Plantillas, Ajustes)
class PaginaQML:
    """Una pagina hecha en QML. leer() da lo que muestra (dict, de los widgets de siempre, que siguen guardando el
    estado sin verse); cada 400 ms, si cambio y se ve, va al QML (propiedad d). El QML pide con accion(nombre, valor)
    y acciones[nombre](valor) lo hace. entrar() la hace aparecer (el fundido de paginas de Qt no le llega)."""

    def __init__(self, archivo, padre, leer, acciones, soltar=None):
        import json
        self._json = json
        self.widget = _pieza_qml(archivo, padre, suelta=soltar is not None)
        self.raiz = self.widget.rootObject()
        self.leer, self.acciones = leer, acciones
        self.raiz.accion.connect(self._accion)
        if soltar is not None:
            self.raiz.soltado.connect(lambda urls: soltar([QUrl(u).toLocalFile() for u in urls]))
        self._ultimo = None
        self.k, self.encaja, self._c = 1.0, False, None    # encajar(): cuánto se encogió; _c = alto / escala
        # (4-dic, VISTO con los avisos de Qt en el registro: «Binding loop detected for property implicitHeight / alto /
        # y» en Tráilers y Plantillas) _alto pone altoZona, que vuelve a mover implicitHeight DENTRO de su propio aviso:
        # se hace al terminar el aviso, una vez aunque lleguen varios
        self._alto_pedido = False
        self.raiz.implicitHeightChanged.connect(self._alto_luego)
        self.t = QTimer(self.widget, interval=400)
        self.t.timeout.connect(self.sincronizar)
        if self.widget.isVisible():                 # (mejora 1193) si nace escondida, arranca al mostrarse
            self.t.start()
        # (15-dic, mejora 1193, MEDIDO con TRAILER_MEDIR_DESPERTARES=1: las 3 páginas despertaban la ventana 7 veces por
        # segundo aunque no se vieran) el sondeo de 400 ms corre solo con la página a la vista: al esconderse se apaga
        # (y la página queda «activa: false», como hacía el sondeo), al mostrarse vuelve y sincroniza en el acto
        self._vista = _AlVerse(self.widget, self._se_ve)
        self.widget.installEventFilter(self._vista)
        self.reescalar(ya=True)
        self.sincronizar(forzar=True)

    def _se_ve(self, si):
        if si:
            if not self.t.isActive():
                self.t.start()
            QTimer.singleShot(0, self.sincronizar)
        else:
            self.t.stop()
            self._lienzo_ok = False                 # (mejora 1103) al volver a verse, un _alto rehace su lienzo
            try:
                if self.raiz.property("activa") is not None and bool(self.raiz.property("activa")):
                    self.raiz.setProperty("activa", False)
            except Exception:
                pass

    def _accion(self, nombre, valor):
        f = self.acciones.get(nombre)
        if f is None:
            return
        # (2-dic, VISTO en el registro: «'QJSValue' object is not subscriptable» al tocar un interruptor de Ajustes) lo
        # que manda QML como objeto JS llega a Python como QJSValue: se pasa a dict/list de Python
        if hasattr(valor, "toVariant"):
            try:
                valor = valor.toVariant()
            except Exception:
                pass
        try:                                        # despues del clic: lo que abre popups no corre dentro de QML
            QTimer.singleShot(0, lambda: (f(valor), self.sincronizar(forzar=True)))
        except Exception:
            pass

    def sincronizar(self, forzar=False):
        # (1.8.4, auditoria) la pagina sabe si se ve: con el QQuickWidget escondido, para QML todo sigue «visible» y
        # sus animaciones infinitas (vinilo, puntos, brillos) corrian 60 veces por segundo en las 4 pestañas
        vis = self.widget.isVisible()
        try:
            # (1.9.12, MEDIDO: Ajustes y Tráilers renderizaban 62 veces por segundo sin que nadie los tocara) los
            # adornos que se repiten, solo con la ventana EN USO (con el foco y el raton movido hace poco)
            viva = vis and piezas.en_uso(self.widget)
            if self.raiz.property("activa") is not None and bool(self.raiz.property("activa")) != viva:
                self.raiz.setProperty("activa", viva)
        except Exception:
            pass
        if not forzar and not vis:
            return
        if vis and getattr(self, "_escala_vieja", False):
            self.reescalar(ya=True)
        try:
            d = self.leer()
            txt = self._json.dumps(d, sort_keys=True, ensure_ascii=False)
        except Exception:
            return
        if forzar or txt != self._ultimo:
            self._ultimo = txt
            self.raiz.setProperty("d", d)
            # (29-nov) con datos nuevos el contenido puede crecer sin que el QML avise de su alto (_alto_real)
            QTimer.singleShot(0, self._alto)
            if self.encaja:
                QTimer.singleShot(30, self.encajar)

    def entrar(self, dx=0, luego=False):
        """dx: (1.7.8) +1 la pagina entra desde la derecha (pestaña de mas adelante), -1 desde la izquierda. luego (24-dic,
        mejora 2930): escondida y con sus datos al día; entra cuando la de antes empieza a irse (entra_ya)."""
        if getattr(self, "_escala_vieja", False):
            self.reescalar(ya=True)
        self.sincronizar(forzar=True)
        self._dx = dx if luego else None
        if luego:
            self.raiz.setProperty("opacity", 0.0)
        else:
            self.raiz.entrar(dx, 0)
        QTimer.singleShot(0, self._alto)
        if self.encaja:
            QTimer.singleShot(0, self.encajar)

    def entra_ya(self):
        """(24-dic, mejora 2930) Lo que quedó pendiente en entrar(luego=True). Con el primer cuadro de la de antes ya pintado:
        si las dos arrancaban por su lado, la nueva aparecía encima de la que aún no se iba."""
        dx, self._dx = getattr(self, "_dx", None), None
        if dx is not None:
            self.raiz.entrar(dx, 50)                 # (50 ms: lo que tarda en dejar de verse la de antes)

    def _alto_real(self):
        """El alto que la página necesita. (29-nov, MEDIDO en Ajustes con la ventana maximizada en 3440 x 1440: su
        implicitHeight decía 960 —el de antes de que «Rendimiento» recibiera sus filas— y las dos filas de tarjetas
        medían 1034 + el margen: Qt no volvía a calcularlo y la fila de abajo salía cortada aunque sobrara sitio) Lo
        que diga el QML o, si su contenido llega más abajo, hasta donde llega más el margen de abajo."""
        h = float(self.raiz.property("implicitHeight") or 1)
        if not self.encaja:
            # solo en las páginas que encajan (Ajustes: dos filas y nada más). En Tráilers y Plantillas hay piezas
            # que llenan toda la página (soltar archivos): su fondo ES el alto y la página crecería en cada vuelta
            return max(1, int(h))
        try:
            cr = self.raiz.childrenRect()
            fondo = cr.y() + cr.height()
            if fondo > h - 1:
                h = fondo + round(40 * piezas.ESCALA * self.k)
        except Exception:
            pass
        return max(1, int(h))

    def _zona_alto(self):
        """(1.9.32) Lo que se ve de la página a lo alto (su zona con barra de desplazamiento, menos lo de encima), o
        None. Tráilers (la foto a toda la página) lo usa para llenarla: la propiedad `altoZona` del QML."""
        q = self.widget
        zona = q.parentWidget()
        while zona is not None and not hasattr(zona, "viewport"):
            zona = zona.parentWidget()
        if zona is None or zona.widget() is None:
            return None
        # lo que la página pone además del QML (márgenes, espacios: MEDIDO, 24 px de un espaciador abajo que con
        # «-2» a secas sacaba la barra de desplazamiento): su alto mínimo menos el del QML (el mínimo no depende del
        # alto de ahora de la zona, así que no se encoge en cada vuelta)
        resto = max(0, zona.widget().minimumSizeHint().height() - q.height())
        return max(0, zona.viewport().height() - resto - 1)

    def _alto_luego(self):
        if not self._alto_pedido:
            self._alto_pedido = True
            QTimer.singleShot(0, self._alto_ya)

    def _alto_ya(self):
        self._alto_pedido = False
        self._alto()

    def _alto(self):
        if self.raiz.property("altoZona") is not None:
            z = self._zona_alto()
            if z is not None and int(self.raiz.property("altoZona") or 0) != z:
                self.raiz.setProperty("altoZona", z)
        h = self._alto_real()
        q = self.widget
        # (como TrabajoQML) que rehaga su lienzo si cambio escondido. (15-dic, mejora 1103, MEDIDO con
        # «medir_fluidez ajustes»: 5 datos nuevos en Ajustes = 22 _alto y 44 lienzos rehechos, congelones de 276 ms)
        # solo la primera vez que se ve tras esconderse: a la vista, cada cambio de alto ya rehace el lienzo
        if q.isVisible() and q.height() == h and not (getattr(self, "_lienzo_ok", False) and _mejora(1103)):
            q.setFixedHeight(h + 1)
        q.setFixedHeight(h)
        self._lienzo_ok = q.isVisible()

    def reescalar(self, ya=False):
        # (1.9.0, medido) cada pagina re-acomoda todo su QML (7-20 ms): la escondida, al entrar (entrar()). Se mira su
        # pagina, no el QQuickWidget: con un popup abierto (tapar_quick) la de la vista tambien esta escondida; si
        # igual quedo pendiente, sincronizar() la pone al volver a verse
        padre = self.widget.parentWidget()
        if not ya and not (padre.isVisible() if padre is not None else self.widget.isVisible()):
            self._escala_vieja = True
            return
        self._escala_vieja = False
        if self.encaja and self.widget.isVisible():
            k = self._k_justo()                      # de una vez con la escala nueva: un solo reacomodo
            if k is not None:
                self.k = k
        self._poner_escala()
        self._alto()
        if self.encaja:
            self._repasar_luego(3)

    ENCAJE_MIN = 0.70                              # lo más que se encoge una página para caber a lo alto

    def _poner_escala(self):
        import time
        self._t_escala = time.monotonic()
        self.raiz.setProperty("escala", piezas.ESCALA * self.k)

    def _k_justo(self):
        """Cuánto hay que encoger la página para que quepa a lo alto en su zona (1 = nada), o None si no se sabe.
        El alto de la página es proporcional a su escala: se mide UNA vez con la página asentada (alto / escala) y con
        eso se calcula el k de cualquier ventana sin reacomodar para probar. (MEDIDO al maximizar: probar y volver a
        medir hasta asentarse eran hasta 8 reacomodos seguidos y un congelón de 216 ms.)"""
        import time
        q = self.widget
        zona = q.parentWidget()
        while zona is not None and not hasattr(zona, "viewport"):
            zona = zona.parentWidget()
        if zona is None or zona.widget() is None:
            return None
        e = float(self.raiz.property("escala") or 0)
        # recién cambiada la escala el QML aún no se reacomodó: vale la medida guardada
        if e > 0 and (self._c is None or time.monotonic() - getattr(self, "_t_escala", 0.0) > 0.15):
            self._c = self._alto_real() / e
        if not self._c:
            return None
        # lo que hay encima del QML en su página (márgenes) y un respiro abajo no se encogen
        arriba = max(0, q.mapTo(zona.widget(), QPoint(0, 0)).y())
        hay = zona.viewport().height() - arriba - round(24 * piezas.ESCALA) - 2
        return max(self.ENCAJE_MIN, min(1.0, hay / (self._c * piezas.ESCALA)))

    def encajar(self):
        """(29-nov, la persona, con la ventana maximizada en 3440 x 1440: «se corta, mejora la adaptabilidad en mis
        monitores y en diferentes pantallas»; Ajustes tiene dos filas de tarjetas y, donde manda el ALTO de la ventana
        —pantallas anchas—, la de abajo quedaba cortada) Una página con encaja = True se encoge lo justo (hasta
        ENCAJE_MIN) para verse ENTERA en su zona; si ni así cabe, se desplaza como siempre. Con sitio vuelve a 1."""
        if not self.encaja or not self.widget.isVisible():
            return
        k = self._k_justo()
        if k is not None and abs(k - self.k) > 0.012:
            self.k = k
            self._poner_escala()
            self._repasar_luego(max(0, getattr(self, "_repasos", 3) - 1))
        else:
            self._alto()

    def _repasar_luego(self, quedan):
        """El QML se reacomoda en su cuadro siguiente: hasta entonces su alto es el de ANTES (visto en 1366 x 728:
        la página quedaba 138 px más alta que su contenido). Un repaso 220 ms después pone el alto de verdad y, si
        la cuenta no salió exacta (los textos que se parten en dos renglones no encogen en proporción), afina; como
        mucho `quedan` veces, separadas, nunca seguidas."""
        self._repasos = quedan
        if getattr(self, "_repaso", False):
            return
        self._repaso = True
        QTimer.singleShot(220, self._repasar)

    def _repasar(self):
        self._repaso = False
        if not self.widget.isVisible():
            return
        self._alto()
        if self._repasos > 0:
            self.encajar()

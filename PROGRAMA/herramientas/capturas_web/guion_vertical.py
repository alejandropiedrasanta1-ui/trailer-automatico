# -*- coding: utf-8 -*-
"""(6-dic) La página Vertical («Baraja», qml/Plantillas.qml) en la ventana REAL, con datos aparte: pasa cartas con el
teclado y las flechas, marca y desmarca (botón, Espacio, la × de la bandeja, «Todas»/«Ninguna»), cambia a XV años y
vuelve, prueba la ventana chica y la ancha (que no salga barra de desplazamiento) y mide los cuadros mientras pasan las
cartas. Deja las capturas (vertical_*.png) y medida.txt en la carpeta de salida.

    python PROGRAMA/herramientas/capturas_web/capturar.py vertical        (no va con «todas»: lleva portadas de plantillas,
                                                                          que no son para la web)
"""
import os
import time
from PySide6.QtCore import QTimer, Qt, QPoint, QPointF, QObject, SIGNAL
from PySide6.QtTest import QTest


def mover_raton(q, p, botones=Qt.NoButton):
    """El movimiento, por dentro de la ventana: QTest.mouseMove lleva el ratón DE VERDAD de la persona (24-dic, VISTO)."""
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    QApplication.sendEvent(q, QMouseEvent(QEvent.MouseMove, QPointF(p), QPointF(q.mapToGlobal(p)), Qt.NoButton, botones, Qt.NoModifier))


def buscar(item, nombre, todos=None):
    """El primer hijo (árbol visual) con ese objectName; con `todos` (una lista), todos."""
    for h in item.childItems():
        if h.objectName() == nombre:
            if todos is None:
                return h
            todos.append(h)
        r = buscar(h, nombre, todos)
        if r is not None and todos is None:
            return r
    return None


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida = w, app, salida
        self.pasos_anim = []
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        self.notas, self.cuadros, self.huecos = [], [], []
        ancho = int(os.environ.get("CAP_ANCHO", "1700"))
        w.showNormal()
        w.resize(ancho, round(ancho / 1.4418))
        tecla = lambda k: (lambda: QTest.keyClick(self.pag().widget, k))
        self.pasos = [
            (4000, lambda: w.tabs["Plantillas"].click()),
            (4000, lambda: self.foto("vertical_1_al_abrir")),
            (300, lambda: self.clic("todasB")), (1200, lambda: self.clic("todasB") if self.en_uso() else None),
            (1500, lambda: self.foto("vertical_2_ninguna")),
            (300, tecla(Qt.Key_Right)), (600, tecla(Qt.Key_Right)), (600, tecla(Qt.Key_Right)),
            (900, lambda: self.clic("botonUsar")),
            (900, lambda: self.clic("flechaDer")), (600, lambda: self.clic("flechaDer")),
            (900, tecla(Qt.Key_Space)),
            (900, lambda: self.clic("flechaDer")), (600, lambda: self.clic("flechaDer")), (600, lambda: self.clic("flechaDer")),
            (900, lambda: self.clic("botonUsar")), (700, lambda: self.clic("botonCap")),
            (1800, lambda: self.foto("vertical_3_baraja")),
            (300, lambda: self.anota("en uso tras marcar 3: %s" % self.en_uso())),
            (200, lambda: self.clic("flechaDer")), (170, lambda: self.foto("vertical_4_pasando")),
            (900, lambda: self.clic("flechaIzq")),
            (900, lambda: self.clic("quitar")), (1300, lambda: self.anota("en uso tras la × : %s" % self.en_uso())),
            (200, lambda: self.foto("vertical_5_quitada")),
            (300, lambda: self.clic("cat_xv")), (2600, lambda: self.foto("vertical_6_xv")),
            (300, lambda: self.clic("cat_boda")), (2600, lambda: self.foto("vertical_7_boda_de_vuelta")),
            (300, self.medir_ini)] + [(520, tecla(Qt.Key_Right))] * 12 + [(900, self.medir_fin),
            (300, self.reposo_ini), (7000, self.reposo_fin),
            (200, self.rueda), (900, lambda: self.anota("  ...tras la rueda: carta %d" % self.carta())),
            (200, self.arrastre), (900, lambda: self.anota("  ...tras arrastrar: carta %d" % self.carta())),
            (200, self.espiar_acciones), (200, lambda: self.clic("botonVer")), (500, self.doble_clic_carta),
            (700, lambda: self.clic("agregar")), (500, lambda: self.clic("opcion_plantillas_fundidos")),
            (900, lambda: self.anota("opciones: %s" % [(o["clave"], o["si"]) for o in self.pag().leer()["opciones"]])),
            (200, lambda: self.clic("opcion_plantillas_fundidos")),
            (300, lambda: w.resize(900, 600)), (2200, lambda: self.foto("vertical_8_chica", True)),
            (300, lambda: w.resize(2300, 760)), (2200, lambda: self.foto("vertical_9_ancha", True)),
            (300, lambda: w.resize(1300, 1250)), (2200, lambda: self.foto("vertical_10_alta", True)),
            (300, self.salir)]
        self.k = 0
        QTimer.singleShot(100, self.siguiente)

    # ------------------------------------------------------------------ lo de la página
    def pag(self):
        return self.w.paginas_qml[5]

    def raiz(self):
        return self.pag().raiz

    def en_uso(self):
        return int(self.raiz().property("enUso") or 0)

    def clic(self, nombre):
        it = buscar(self.raiz(), nombre)
        if it is None or not it.isVisible():
            return self.anota("NO ESTÁ a la vista: %s" % nombre)
        p = it.mapToScene(QPointF(it.width() / 2, it.height() / 2))
        QTest.mouseClick(self.pag().widget, Qt.LeftButton, Qt.NoModifier, QPoint(round(p.x()), round(p.y())))

    def carta(self):
        return int(buscar(self.raiz(), "carrusel").property("currentIndex")) + 1

    def _centro_mazo(self):
        c = buscar(self.raiz(), "carrusel")
        p = c.mapToScene(QPointF(c.width() * 0.3, c.height() * 0.4))
        return QPoint(round(p.x()), round(p.y()))

    def rueda(self):
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QApplication
        q, p = self.pag().widget, self._centro_mazo()
        self.anota("rueda hacia abajo sobre el mazo, desde la carta %d" % self.carta())
        QApplication.sendEvent(q, QWheelEvent(QPointF(p), QPointF(q.mapToGlobal(p)), QPoint(0, 0), QPoint(0, -120),
                                              Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))

    def arrastre(self):
        q, p = self.pag().widget, self._centro_mazo()
        self.anota("arrastrar la carta del frente a la izquierda, desde la carta %d" % self.carta())
        QTest.mousePress(q, Qt.LeftButton, Qt.NoModifier, p)
        mover_raton(q, p - QPoint(90, 0), Qt.LeftButton)
        QTest.mouseRelease(q, Qt.LeftButton, Qt.NoModifier, p - QPoint(180, 0))

    def espiar_acciones(self):
        """«ver» (popup con el video) y «agregar» (cuadro para elegir archivo) solo se anotan: que el QML las pide."""
        for n in ("ver", "agregar"):
            self.pag().acciones[n] = lambda v, n=n: self.anota("  el QML pidió «%s» (%r)" % (n, v))

    def doble_clic_carta(self):
        QTest.mouseDClick(self.pag().widget, Qt.LeftButton, Qt.NoModifier, self._centro_mazo())

    def anota(self, txt):
        self.notas.append(txt)
        print(txt, flush=True)

    # ------------------------------------------------------------------ medir: cuadros de la página y huecos del hilo
    def medir_ini(self):
        self.cuadros, self.huecos, self.pasos_anim = [], [], []
        # cada paso de la animación del mazo («foco» va de una carta a la otra): a qué ritmo avanza
        QObject.connect(buscar(self.raiz(), "carrusel"), SIGNAL("focoChanged()"), self._paso_anim)
        self.anota("ventana activa: %s, a la vista: %s" % (self.w.isActiveWindow(), self.pag().widget.isVisible()))
        if os.environ.get("CAP_PULIDO") == "1":      # quién pide un segundo cuadro (medir_fluidez._espiar_pulido)
            import importlib.util
            import collections
            sp = importlib.util.spec_from_file_location("medir_fluidez_real", os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "medir_fluidez.py"))
            mf = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(mf)
            self.fase, self.pulido, self._pulidos = "pasando", collections.defaultdict(collections.Counter), []
            mf.Guion._espiar_pulido(self, self.pag().widget, self.pag().widget.quickWindow())
        self._ult = time.perf_counter()
        self._pulso = QTimer(self.w, interval=4)
        self._pulso.timeout.connect(self._late)
        self._pulso.start()
        self.pag().widget.quickWindow().afterRendering.connect(self._cuadro, Qt.DirectConnection)

    def _late(self):
        t = time.perf_counter()
        if t - self._ult > 0.030:
            self.huecos.append(round((t - self._ult) * 1000))
        self._ult = t

    def _cuadro(self):
        self.cuadros.append(time.perf_counter())

    def _paso_anim(self):
        self.pasos_anim.append(time.perf_counter())

    def _parar(self):
        self._pulso.stop()
        try:
            self.pag().widget.quickWindow().afterRendering.disconnect(self._cuadro)
        except Exception:
            pass

    def medir_fin(self):
        self._parar()
        c = self.cuadros
        if len(c) > 2:
            # entre una pasada (460 ms) y la siguiente (cada 520) el mazo descansa ~60 ms sin pintar: eso no es un tirón
            d = sorted((b - a) * 1000 for a, b in zip(c, c[1:]) if b - a < 0.05)
            seg = c[-1] - c[0]
            self.anota("PASANDO 12 cartas: %d cuadros en %.1f s = %.1f c/s; entre cuadros seguidos: mediana %.1f ms, p95 %.1f, "
                       "peor %.1f; cuadros de 25 a 50 ms: %d" % (
                           len(c), seg, (len(c) - 1) / seg, d[len(d) // 2], d[int(len(d) * 0.95)], d[-1],
                           sum(1 for x in d if x > 25)))
        else:
            self.anota("PASANDO: sin cuadros medidos (%d): ¿la ventana quedó tapada?" % len(c))
        a = self.pasos_anim
        # solo los pasos seguidos (dentro de cada pasada de 460 ms; entre una y otra el mazo está quieto)
        d = sorted((y - x) * 1000 for x, y in zip(a, a[1:]) if y - x < 0.05)
        if d:
            self.anota("ANIMACIÓN del mazo: %d pasos; entre pasos: mediana %.1f ms (= %.0f por segundo), p95 %.1f, peor %.1f; "
                       "pasos > 25 ms: %d; huecos del hilo > 30 ms: %s" % (
                           len(a), d[len(d) // 2], 1000 / d[len(d) // 2], d[int(len(d) * 0.95)], d[-1],
                           sum(1 for x in d if x > 25), self.huecos or "ninguno"))

    def reposo_ini(self):
        self.fase = "quieta"
        self.cuadros = []
        self._t_reposo = time.perf_counter()
        self.pag().widget.quickWindow().afterRendering.connect(self._cuadro, Qt.DirectConnection)

    def reposo_fin(self):
        try:
            self.pag().widget.quickWindow().afterRendering.disconnect(self._cuadro)
        except Exception:
            pass
        ult = [t for t in self.cuadros if t - self._t_reposo > 6.2]     # tras el acercamiento lento de la del frente (6 s)
        self.anota("QUIETA: %d cuadros en 7 s, %d después de los 6,2 s (debe ser 0: nada se repinta sola)" % (len(self.cuadros), len(ult)))

    # ------------------------------------------------------------------ pasos, fotos y salir
    def siguiente(self):
        if self.k >= len(self.pasos):
            return
        ms, f = self.pasos[self.k]
        self.k += 1

        def hacer():
            try:
                f()
            except Exception as ex:
                print("paso", self.k, "fallo:", repr(ex), flush=True)
            self.siguiente()
        QTimer.singleShot(ms, hacer)

    def foto(self, nombre, barra=False):
        self.w.grab().save(os.path.join(self.salida, nombre + ".png"))
        txt = "captura %s %dx%d" % (nombre, self.w.width(), self.w.height())
        if barra:                                   # ¿la página pide barra de desplazamiento?
            zona = self.pag().widget.parentWidget()
            while zona is not None and not hasattr(zona, "verticalScrollBar"):
                zona = zona.parentWidget()
            r = self.raiz()
            txt += "; barra vertical: %s; f %.3f de escala %.3f; página %dx%d, altoZona %s" % (
                "NO" if zona is None or zona.verticalScrollBar().maximum() == 0 else "SÍ (%d px)" % zona.verticalScrollBar().maximum(),
                float(r.property("f")), float(r.property("escala")), r.width(), r.height(), r.property("altoZona"))
        self.anota(txt)

    def salir(self):
        for fase, cuenta in getattr(self, "pulido", {}).items():
            for que, n in cuenta.most_common(14):
                self.anota("pulido [%s] %4d  %s" % (fase, n, que))
        with open(os.path.join(self.salida, "medida.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(self.notas) + "\n")
        os._exit(0)

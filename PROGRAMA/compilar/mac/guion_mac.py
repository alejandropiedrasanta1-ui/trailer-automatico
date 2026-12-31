# -*- coding: utf-8 -*-
"""guion_mac.py - (25-dic) La ventana de verdad en una Mac, con el estilo «Isla» y con el de siempre: que se pinte (con Metal), que se mueva,
se estire, se minimice, se agrande y se cierre con el RATÓN de verdad (CoreGraphics), y una foto de cada cosa.

Lo lanza probar_estilos.py y entra por el gancho de medir_fluidez de trailer_xv.py (como los guiones de capturas_web). Variables:
  MAC_PASO=mira        solo mirar y fotografiar (con QT_SCALE_FACTOR=2: como en una pantalla Retina)
  MAC_PASO=raton       mirar y, además, el ratón; se cierra con el botón de cerrar de la ventana
  MAC_PASO=recorrido   el recorrido entero de capturas_web/guion_isla.py, con más tiempo entre pasos (las Mac de GitHub van despacio)
  MAC_PASO=abre        solo cuánto tarda en verse y si el sistema tuvo que rehacer la ventana (un parpadeo) al llegar la primera pieza QML
  MAC_LENTO=1.6        por cuánto se multiplican las esperas
Deja <salida>/resultado.txt con «OK», «FALLA» o «NOTA» por renglón, y las fotos."""
import ctypes
import os
import subprocess
import sys
import threading
import time

from PySide6.QtCore import QEvent, QEventLoop, QObject, QPoint, QPointF, QTimer
from PySide6.QtGui import QCursor, QImage

PASO = os.environ.get("MAC_PASO", "mira")
LENTO = float(os.environ.get("MAC_LENTO", "1.6"))
ISLA = os.environ.get("TRAILER_ESTILO") == "isla"
ES_MAC = sys.platform == "darwin"
NOMBRE = os.environ.get("MAC_NOMBRE") or ("isla" if ISLA else "clasico")


def sin_avisos(w):
    """Los avisos de la primera vez (permisos, prueba gratis, antivirus) taparían la ventana: aquí no se prueban."""
    for f in ("_revisar_permisos", "_pedir_permisos", "_comprobar_licencia", "_pedir_licencia", "_aviso_antivirus", "_ofrecer_continuar", "_ia_por_defecto"):
        setattr(w, f, lambda *a, **k: None)


# ---------------------------------------------------------------- el ratón de verdad
class _Punto(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class Raton:
    """Eventos del sistema (los mismos que da el ratón), desde un hilo: la ventana sigue viva mientras."""
    BAJA, SUBE, MUEVE, ARRASTRA = 1, 2, 5, 6

    def __init__(self):
        self.cg = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        self.cg.CGEventCreateMouseEvent.restype = ctypes.c_void_p
        self.cg.CGEventCreateMouseEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32, _Punto, ctypes.c_uint32]
        self.cg.CGEventPost.restype = None
        self.cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
        self.cg.CFRelease.restype = None
        self.cg.CFRelease.argtypes = [ctypes.c_void_p]

    def _manda(self, que, x, y):
        e = self.cg.CGEventCreateMouseEvent(None, que, _Punto(x, y), 0)
        self.cg.CGEventPost(0, e)
        self.cg.CFRelease(e)

    def _hilo(self, f):
        threading.Thread(target=f, daemon=True).start()

    def ve(self, p):
        self._hilo(lambda: self._manda(self.MUEVE, p.x(), p.y()))

    def clic(self, p):
        def f():
            self._manda(self.MUEVE, p.x(), p.y())
            time.sleep(0.25)
            self._manda(self.BAJA, p.x(), p.y())
            time.sleep(0.09)
            self._manda(self.SUBE, p.x(), p.y())
        self._hilo(f)

    def arrastra(self, p, dx, dy, pasos=16):
        def f():
            self._manda(self.MUEVE, p.x(), p.y())
            time.sleep(0.25)
            self._manda(self.BAJA, p.x(), p.y())
            time.sleep(0.15)
            for k in range(1, pasos + 1):
                self._manda(self.ARRASTRA, p.x() + dx * k / pasos, p.y() + dy * k / pasos)
                time.sleep(0.03)
            time.sleep(0.15)
            self._manda(self.SUBE, p.x() + dx, p.y() + dy)
        self._hilo(f)


# ---------------------------------------------------------------- mirar una foto
def cuadricula(im, an=96, al=60):
    im = im.convertToFormat(QImage.Format.Format_RGB32)
    return [im.pixelColor(int((i + 0.5) * im.width() / an), int((j + 0.5) * im.height() / al)) for j in range(al) for i in range(an)]


def reparto(im):
    """(claro, negro, oscuro, cuántos colores): de 0 a 1, qué parte de la foto es casi blanca, negra del todo u oscura."""
    cs = cuadricula(im)
    n = float(len(cs))
    return (sum(min(c.red(), c.green(), c.blue()) > 205 for c in cs) / n, sum(max(c.red(), c.green(), c.blue()) < 14 for c in cs) / n,
            sum(max(c.red(), c.green(), c.blue()) < 90 for c in cs) / n, len({(c.red() // 8, c.green() // 8, c.blue() // 8) for c in cs}))


def distancia(a, b):
    """Cuánto cambian de media dos fotos del mismo sitio (0-255)."""
    p = list(zip(cuadricula(a), cuadricula(b)))
    return sum(abs(x.red() - y.red()) + abs(x.green() - y.green()) + abs(x.blue() - y.blue()) for x, y in p) / 3.0 / len(p)


class Rehecha(QObject):
    """¿Rehízo el sistema la ventana ya a la vista? Qt lo hace si nació pintada por el procesador y luego le llega una pieza QML, que va por la
    tarjeta: desaparece y vuelve. Lo evita trailer_xv._ancla_rhi (en Windows desde la 1.9.0)."""

    def __init__(self, w):
        super().__init__(w)
        self.w, self.t0, self.antes, self.veces = w, time.perf_counter(), int(w.internalWinId() or 0), []
        w.installEventFilter(self)

    def eventFilter(self, o, e):
        if o is self.w and e.type() == QEvent.Type.WinIdChange:
            n = int(self.w.internalWinId() or 0)
            if n and n != self.antes:
                self.antes = n
                self.veces.append(1000 * (time.perf_counter() - self.t0))
        return False


class Mira:
    """Lo común: apuntar, esperar, fotografiar y buscar dónde se pulsa."""

    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida, self.k, self.van = w, app, salida, 0, 0
        os.makedirs(salida, exist_ok=True)
        sin_avisos(w)
        self.rehecha = getattr(w, "_rehecha", None) or Rehecha(w)
        if PASO == "mira":                           # (a doble escala la pantalla de GitHub «mide» 512×384: la ventana saldría diminuta)
            w.setMinimumSize(880, 580)
            w.resize(1100, 720)
        self.raton = Raton() if ES_MAC and PASO == "raton" else None
        self.pasos = self.mirar() + (self.con_raton() if self.raton else []) + [(300, self.terminar)]
        QTimer.singleShot(int(5200 * LENTO), self.siguiente)

    # ---- apuntar
    def _di(self, que, texto):
        linea = "%-6s %s: %s" % (que, NOMBRE, texto)
        print(linea, flush=True)
        with open(os.path.join(self.salida, "resultado.txt"), "a", encoding="utf-8") as f:
            f.write(linea + "\n")

    def di(self, bien, texto, detalle=""):
        self._di("OK" if bien else "FALLA", texto + (" (%s)" % detalle if detalle else ""))
        return bien

    def nota(self, texto):
        self._di("NOTA", texto)

    def siguiente(self):
        if self.k >= len(self.pasos):
            return
        ms, f = self.pasos[self.k]
        self.k += 1

        def hacer():
            try:
                f()
            except Exception as ex:
                import traceback
                traceback.print_exc()
                self.di(False, "el paso %d no se pudo hacer" % self.k, "%s: %s" % (type(ex).__name__, ex))
            self.siguiente()
        QTimer.singleShot(int(ms * LENTO), hacer)

    # ---- fotos
    def pantalla(self):
        """Lo que se ve de verdad en la pantalla en el sitio de la ventana (con lo que haya encima), o None."""
        if not ES_MAC or os.environ.get("QT_SCALE_FACTOR"):
            return None
        g = self.w.frameGeometry()
        ruta = os.path.join(self.salida, "_pantalla.png")
        subprocess.run(["screencapture", "-x", "-R", "%d,%d,%d,%d" % (g.x(), g.y(), g.width(), g.height()), ruta], timeout=20)
        im = QImage(ruta)
        if os.path.exists(ruta):
            os.remove(ruta)
        return None if im.isNull() else im

    def foto(self, que):
        suya = self.w.grab().toImage()
        suya.save(os.path.join(self.salida, "%s_%s.png" % (NOMBRE, que)))
        vista = self.pantalla()
        if vista is not None:
            vista.save(os.path.join(self.salida, "%s_%s_pantalla.png" % (NOMBRE, que)))
        return suya, vista

    # ---- dónde se pulsa (en la pantalla)
    def _punto(self, x, y):
        return self.w.mapToGlobal(QPoint(int(x), int(y)))

    def _piezas(self, it):
        for h in it.childItems():
            yield h
            yield from self._piezas(h)

    @staticmethod
    def _lee(it, que):
        """Una propiedad de una pieza QML, o None. (25-dic) Las que son otra pieza (un «property alias icono» a un IslaIcono) PySide no las sabe
        pasar y saltaba el error: el guion se quedaba sin encontrar ningún botón de Isla."""
        try:
            return it.property(que)
        except RuntimeError:
            return None

    def de_isla(self, icono="", pagina=""):
        """El centro de un botón de Isla.qml: por su icono («x», «min», «max») o por la página a la que lleva."""
        for it in self._piezas(self.w.isla.raiz):
            if icono and self._lee(it, "icono") == icono and self._lee(it, "punto") is not None:
                break
            m = self._lee(it, "modelData") if pagina else None
            m = m.toVariant() if hasattr(m, "toVariant") else m
            if isinstance(m, (list, tuple)) and len(m) == 4 and m[2] == pagina:
                break
        else:
            raise RuntimeError("no encuentro el botón «%s»" % (icono or pagina))
        c = it.mapToScene(QPointF(it.width() / 2, it.height() / 2))
        g = self.w.isla.widget.mapTo(self.w, QPoint(int(c.x()), int(c.y())))
        return self._punto(g.x(), g.y())

    def boton(self, cual):
        """«min», «max» o «x», los de la ventana."""
        if ISLA:
            return self.de_isla(icono=cual)
        import piezas
        for b in self.w.findChildren(piezas.BotonIcono):
            if b.tipo == cual and b.isVisible():
                c = b.mapTo(self.w, b.rect().center())
                return self._punto(c.x(), c.y())
        raise RuntimeError("no encuentro el botón «%s»" % cual)

    def de_ajustes(self):
        if ISLA:
            return self.de_isla(pagina="Ajustes")
        b = self.w.tabs["Ajustes"]
        c = b.mapTo(self.w, b.rect().center())
        return self._punto(c.x(), c.y())

    def asa(self):
        """Un trozo libre de la barra de arriba: de donde se mueve la ventana."""
        if ISLA:
            return self._punto(self.w.width() * 0.36, 30)
        for x in range(int(self.w.width() * 0.25), int(self.w.width() * 0.9), 6):
            for y in (30, 40, 22):
                h = self.w.childAt(x, y)
                if self.w._en_barra(y) and (h is None or h is self.w.cielo):
                    return self._punto(x, y)
        raise RuntimeError("no hay sitio libre en la barra de arriba")

    # ---- mirar
    def mirar(self):
        salen = [(100, self.que_hay)] + ([(200, self.pintada)] if PASO != "abre" else [])
        if PASO == "mira":                           # y las tres páginas, para verlas con la letra de la Mac
            for pagina, nombre in (("Tráilers", "horizontal"), ("Plantillas", "vertical"), ("Ajustes", "ajustes")):
                salen += [(150, lambda p=pagina: self.w._ir(p)), (2600, lambda n=nombre: self.foto(n))]
        return salen

    def que_hay(self):
        w = self.w
        if ISLA:
            self.di(w.isla is not None and w.isla.puesta() and not w.paginas.isVisible(), "abre con el estilo Isla")
        else:
            self.di(not w._isla_puesta() and w.paginas.isVisible(), "abre con el estilo de siempre")
        q = w.isla.widget if ISLA and w.isla else getattr(getattr(w, "barra_qml", None), "widget", None)
        try:
            api = q.quickWindow().rendererInterface().graphicsApi().name
        except Exception as ex:
            api = "? %s" % ex
        (self.di if not ES_MAC or api == "Metal" else lambda _b, t: self.nota(t))(True, "la pinta %s" % api)
        v = self.rehecha.veces
        self.nota("al abrir, el sistema rehízo la ventana %d %s%s" % (len(v), "vez" if len(v) == 1 else "veces", " (a los %s ms de verse)" % ", ".join("%.0f" % x for x in v) if v else ""))
        g, p = w.geometry(), w.screen().availableGeometry()
        self.nota("ventana de %d×%d en una pantalla de %d×%d (×%g); letra «%s»" % (g.width(), g.height(), p.width(), p.height(), w.devicePixelRatioF(), w.cielo.font().family()))

    def _bien(self, im):
        claro, negro, oscuro, colores = reparto(im)
        txt = "claro %.0f %%, negro %.1f %%, oscuro %.0f %%, %d colores" % (100 * claro, 100 * negro, 100 * oscuro, colores)
        if not ISLA:
            return oscuro > 0.5 and colores > 40, txt
        # la pieza negra es un sombreador (isla_forma.frag.qsb): sin su versión para Metal quedaría todo claro, con el texto en blanco
        r, k = self.w.isla.raiz.property("isla"), im.width() / float(self.w.width())
        # (pegado al borde: por dentro pasa la tira de fotos del Inicio. 25-dic, VISTO: mirando más adentro, a veces caía en una y salía rojo)
        en = [im.pixelColor(int((r.x() + a * r.width()) * k), int((r.y() + b * r.height()) * k)) for a, b in ((0.035, 0.5), (0.965, 0.5), (0.5, 0.05), (0.5, 0.95))]
        pieza = all(max(c.red(), c.green(), c.blue()) < 24 for c in en)
        return claro > 0.6 and pieza, txt + (", la pieza negra está" if pieza else ", SIN la pieza negra")

    def pintada(self):
        suya, vista = self.foto("inicio")
        bien, txt = self._bien(suya)
        # (31-dic, VISTO en macOS 26 con 0,2 GB de memoria libre) la pieza aún se estaba abriendo: se mira otra vez, hasta 12 s, y solo entonces es un fallo
        if not bien and self.van < 24:
            self.van += 1
            self.pasos.insert(self.k, (500, self.pintada))
            return
        if self.van:
            self.nota("el Inicio acabó de abrirse %.1f s después" % (0.5 * self.van * LENTO))
        self.di(bien, "el Inicio está bien pintado", txt)
        if vista is None:
            return
        bien, txt = self._bien(vista)
        d = distancia(suya, vista)
        self.di(bien and d < 24, "y así se ve en la pantalla", "%s; se separan %.1f de 255" % (txt, d))

    # ---- con el ratón
    def con_raton(self):
        w, r = self.w, self.raton

        def apunta():
            w.raise_()
            w.activateWindow()
            self._p = self.asa()
            r.ve(self._p)

        def obedece():
            d = QCursor.pos() - self._p
            self.manda = abs(d.x()) + abs(d.y()) < 4
            if not self.manda:
                self.nota("esta Mac no deja mover el ratón desde un programa: lo de mover, estirar y pulsar no se puede probar")

        def mueve(n, dx, dy):
            def empieza():
                self._antes = w.pos()
                if self.manda:
                    r.arrastra(self.asa(), dx, dy)

            def mira():
                d = w.pos() - self._antes
                if self.manda:
                    self.di(abs(d.x() - dx) < 12 and abs(d.y() - dy) < 12, "se mueve desde arriba, la %d.ª vez" % n, "se pidió %d,%d y fue %d,%d" % (dx, dy, d.x(), d.y()))
            return [(150, empieza), (1500, mira)]

        def estira():
            self._antes = w.size()
            if self.manda:
                r.arrastra(self._punto(w.width() - 3, w.height() - 3), -46, -34)

        def estirada():
            d = w.size() - self._antes
            if self.manda:
                self.di(d.width() < -15 and d.height() < -10, "se estira desde la esquina", "cambió %d×%d" % (d.width(), d.height()))

        def pulsa(donde):
            return lambda: r.clic(donde()) if self.manda else None

        def ajustes():
            if self.manda:
                self.di((w.isla.raiz.property("modo") == "ajustes") if ISLA else w.paginas.currentIndex() == 3, "un clic lleva a Ajustes")
            self.foto("ajustes")

        def minimizada():
            if self.manda:
                self.di(w.isMinimized(), "se minimiza con su botón")
            w.showNormal()
            w.raise_()
            w.activateWindow()

        def vuelta():
            suya, vista = self.foto("vuelta")
            self.di(not w.isMinimized() and w.isVisible() and (vista is None or distancia(suya, vista) < 30), "y vuelve entera")

        def grande():
            if self.manda:
                self.di(w.isMaximized(), "se agranda con su botón", "%d×%d" % (w.width(), w.height()))
            self.foto("grande")
            w.showNormal()

        def cierra():
            self.nota("cierro con su botón")
            with open(os.path.join(self.salida, "cierra.txt"), "w") as f:
                f.write("%.2f" % time.time())
            if self.manda:
                r.clic(self.boton("x"))
            else:
                w.close()
        return ([(100, apunta), (500, obedece)] + mueve(1, 24, 18) + mueve(2, -24, -18) + mueve(3, 12, 10)
                + [(150, estira), (1500, estirada), (150, pulsa(self.de_ajustes)), (2600, ajustes), (150, pulsa(lambda: self.boton("min"))), (1800, minimizada), (2200, vuelta),
                   (150, pulsa(lambda: self.boton("max"))), (1800, grande), (1500, cierra), (12000, lambda: self.di(False, "se cierra con su botón", "a los %.0f s seguía abierta" % (12 * LENTO)))])

    def terminar(self):
        sys.stdout.flush()
        os._exit(0)


def con_plantillas(w, tope=180.0):
    """La primera vez que se abre, el programa prepara sus plantillas horizontales (25-dic, VISTO con el compilado: más de 40 s en la Mac de
    GitHub, de 3 núcleos) y hasta entonces no hay duraciones que elegir: el recorrido llegaba antes. Se esperan con la ventana viva."""
    vuelta, t0, reloj = QEventLoop(), time.perf_counter(), QTimer()

    def mira():
        if w._plantillas_trailer("trailer") or time.perf_counter() - t0 > tope:
            vuelta.quit()
    reloj.timeout.connect(mira)
    reloj.start(700)
    vuelta.exec()
    reloj.stop()
    print("      plantillas: %s a los %.0f s" % ("listas" if w._plantillas_trailer("trailer") else "SIN HACER", time.perf_counter() - t0), flush=True)


class Recorrido:
    """capturas_web/guion_isla.py, sin los avisos de la primera vez y con más tiempo entre pasos."""

    def __new__(cls, w, app, x, salida):
        import guion_isla
        sin_avisos(w)
        g = guion_isla.Guion(w, app, x, salida)
        g.pasos = [(int(ms * LENTO), f) for ms, f in g.pasos]
        g.pasos.insert(1, (100, lambda: con_plantillas(w)))
        return g


Guion = Recorrido if PASO == "recorrido" else Mira

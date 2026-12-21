# -*- coding: utf-8 -*-
"""guion_horizontal.py - (6-dic) La página Horizontal («Carrusel de pantallas») en la ventana REAL, para revisarla tras
tocar qml/Trailers.qml: la recorre con el teclado, el ratón y la rueda, usa una plantilla, llega a las de subir, la mira
en una ventana chica y en una ancha y con muchas plantillas inventadas, y mide la fluidez del viaje entre pantallas.
NO es para la web (lleva portadas de plantillas, que son de terceros): por eso no está en capturar.py.

  python PROGRAMA/herramientas/capturas_web/guion_horizontal.py [carpeta de salida]

Datos aparte (el estado y las plantillas de PROGRAMA/datos, solo su info y portada), sin DaVinci, TRAILER_LIBERAR=0 y
TRAILER_AVISOS=0. Deja h_*.png / .jpg y horizontal.txt (lo medido y los avisos de Qt) en la carpeta.
"""
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(os.path.dirname(AQUI))


class Guion:
    def __init__(self, w, app, _x, salida):
        from PySide6.QtCore import QTimer
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        self.lineas, self.cuadros, self.huecos = [], [], []
        self.t0 = time.perf_counter()
        self._lat = self.t0
        self.pulso = QTimer(w, interval=4)
        self.pulso.timeout.connect(self._latido)
        self.pulso.start()
        self.pasos = self._pasos()
        self.k = 0
        QTimer.singleShot(3500, self.siguiente)

    # ---------------------------------------------------------------- medir
    def _latido(self):
        a = time.perf_counter()
        if a - self._lat > 0.025:
            self.huecos.append((self._lat - self.t0, (a - self._lat) * 1000))
        self._lat = a

    def _conectar(self):
        from PySide6.QtCore import Qt
        qw = self.pq.widget.quickWindow()
        qw.afterRendering.connect(lambda: self.cuadros.append(time.perf_counter() - self.t0), Qt.DirectConnection)

    def marca(self):
        return time.perf_counter() - self.t0

    def tramo(self, nombre, a, b):
        cs = [c for c in self.cuadros if a <= c <= b]
        gaps = [(y - x) * 1000 for x, y in zip(cs, cs[1:])]
        hs = [h for t, h in self.huecos if a <= t <= b]
        self.di("  %-34s %3d cuadros en %4.0f ms (%4.1f c/s) · entre cuadros máx %4.1f ms · huecos del hilo > 25 ms: %s"
                % (nombre, len(cs), (b - a) * 1000, len(cs) / max(0.001, b - a), max(gaps) if gaps else 0,
                   ", ".join("%.0f" % h for h in hs) or "ninguno"))

    def di(self, *a):
        t = " ".join(str(x) for x in a)
        self.lineas.append(t)
        print(t, flush=True)

    # ---------------------------------------------------------------- la pagina
    @property
    def r(self):
        return self.pq.raiz

    def claves(self):
        v = self.r.property("claves")
        return list(v.toVariant() if hasattr(v, "toVariant") else (v or []))

    def estado(self, nombre):
        r = self.r
        self.di("%s: foco=%s (abajo: %s) indice=%s pos=%.2f de %d" % (nombre, r.property("focoVivo"), r.property("pieK"),
                                                                      r.property("indice"), float(r.property("pos")), len(self.claves())))

    def foto(self, nombre):
        from PIL import Image
        p = os.path.join(self.salida, "h_%s.png" % nombre)
        self.w.grab().save(p)
        im = Image.open(p).convert("RGB")
        im.thumbnail((1500, 1500), Image.LANCZOS)
        im.save(p[:-4] + ".jpg", quality=88)

    def tam(self, an, al):
        self.w.showNormal()
        self.w.resize(an, al)

    def tecla(self, k, donde=None):
        from PySide6.QtTest import QTest
        QTest.keyClick(donde or self.pq.widget, k)

    def clic(self, x, y, doble=False):
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt, QPoint
        (QTest.mouseDClick if doble else QTest.mouseClick)(self.pq.widget, Qt.LeftButton, Qt.NoModifier, QPoint(int(x), int(y)))

    def rueda(self, paso):
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtCore import Qt, QPoint, QPointF
        q = self.pq.widget
        p = QPointF(q.width() / 2, q.height() / 3)
        ev = QWheelEvent(p, QPointF(q.mapToGlobal(p.toPoint())), QPoint(0, 0), QPoint(0, paso), Qt.NoButton, Qt.NoModifier,
                         Qt.NoScrollPhase, False)
        self.app.sendEvent(q, ev)

    def zooms(self):
        pila, out = [self.r], []
        while pila:
            it = pila.pop()
            pila.extend(it.childItems())
            if it.property("clave") and it.property("zoom") is not None:
                out.append("%s ×%.2f%s" % (it.property("clave"), float(it.property("zoom")), "" if it.property("medida") else " (sin medir)"))
        self.di("acercamiento de cada portada (franjas negras):", ", ".join(sorted(out)))

    def con_foco(self, cuando):
        from PySide6.QtWidgets import QApplication
        f = QApplication.focusWidget()
        self.di("teclado %s: %s" % (cuando, "en la página" if f is self.pq.widget else type(f).__name__ if f else None))
        if f is not self.pq.widget:
            self.pq.widget.setFocus()

    def pulsar(self, texto):
        """Clic de verdad en el botón de la página que dice `texto` (False si no está a la vista)."""
        from PySide6.QtCore import QPointF
        pila = [self.r]
        while pila:
            it = pila.pop()
            pila.extend(it.childItems())
            if it.property("texto") == texto and it.property("clic") is None and it.isVisible() and it.width() > 0:
                p = it.mapToScene(QPointF(it.width() / 2, it.height() / 2))
                self.clic(p.x(), p.y())
                self.di("clic en «%s» (%d, %d)" % (texto, p.x(), p.y()))
                return True
        self.di("«%s» no está a la vista" % texto)
        return False

    def centro(self, doble=False):
        r = self.r
        self.clic(self.pq.widget.width() / 2, float(r.property("pantY")) + float(r.property("pantH")) / 2, doble)

    def vecina(self, lado):
        """Clic en la pantalla vecina (+1 la de la derecha, -1 la de la izquierda)."""
        r = self.r
        pw, ph, py = (float(r.property(n)) for n in ("pantW", "pantH", "pantY"))
        x = min(self.pq.widget.width() - 8, max(8, self.pq.widget.width() / 2 + lado * (pw * 0.5 + pw * 0.06)))
        self.clic(x, py + ph / 2)

    def una_nueva(self):
        """Tras pedir subir una plantilla llega UNA nueva a la lista: el carrusel debe ir a ella."""
        self.pq.t.stop()
        d = dict(self.pq.leer())
        port = [v.get("portada") for v in (d.get("vistas") or {}).values() if v.get("portada")]
        d["propias"] = list(d.get("propias") or []) + [{"nombre": "nueva1", "titulo": "Recién subida", "marcada": True,
                                                         "portada": port[0] if port else "", "trae_captions": False, "detalle": "1:02 · 31 planos"}]
        self.r.setProperty("d", d)

    def falsos(self):
        """Muchas plantillas inventadas (nombres largos) con las portadas que haya: que quepa y no se rompa."""
        self.pq.t.stop()
        d = dict(self.pq.leer())
        port = [p.get("portada") for p in (d.get("propias") or []) if p.get("portada")] or \
               [v.get("portada") for v in (d.get("vistas") or {}).values() if v.get("portada")]
        d["propias"] = [{"nombre": "f%d" % i, "titulo": ("Boda en la finca El Encanto de los Volcanes %d" % i) if i % 3 == 0
                         else "Mi tráiler %d" % i, "marcada": i == 4, "portada": port[i % len(port)] if port else "",
                         "trae_captions": i % 2 == 0, "detalle": "3:34 · 74 planos · con su música y sus fundidos, medida el 2 de diciembre"
                         + (" y con un texto bastante más largo de lo normal para ver que se corta bien en dos renglones sin empujar los botones" if i == 4 else "")}
                        for i in range(9)]
        d["largas"] = [{"nombre": "g%d" % i, "titulo": "Video largo %d" % i, "marcada": False, "portada": "",
                        "trae_captions": False, "detalle": "22:10"} for i in range(3)]
        self.r.setProperty("d", d)
        self.r.setProperty("foco", "t:f4")

    def _pasos(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        an, al = (int(x) for x in (os.environ.get("CAP_TAM") or "1700x1179").split("x"))
        T = {}

        def ir():
            self.w._ir("Tráilers")
            self.pq = self.w.paginas_qml[4]
            self._conectar()
            # lo que abriría un cuadro para elegir archivo o el reproductor, solo se anota (la señal sí sale del QML)
            for n in ("ver_plantilla", "ver_propia", "agregar_plantilla", "agregar_larga"):
                self.pq.acciones[n] = lambda v, n=n: self.di("   -> Python recibiría accion(%r, %r)" % (n, v))
            self.r.accion.connect(lambda n, v: self.di("   QML: accion(%r, %r)" % (n, v.toVariant() if hasattr(v, "toVariant") else v)))
            T["entra"] = self.marca()

        def datos():
            r = self.r
            self.di("ventana %dx%d · página %dx%d · escala %.3f · altoZona %s · alto %s · pantalla %sx%s en y=%s · pie %s"
                    % (self.w.width(), self.w.height(), self.pq.widget.width(), self.pq.widget.height(),
                       float(r.property("escala")), r.property("altoZona"), r.property("alto"), r.property("pantW"),
                       r.property("pantH"), r.property("pantY"), r.property("pieAlto")))
            self.di("claves:", self.claves())
            self.zooms()
            f = QApplication.focusWidget()
            self.di("foco del teclado al entrar:", type(f).__name__ if f else None, "(la página)" if f is self.pq.widget else "")
            self.tramo("entrada de la página", T["entra"], T["entra"] + 1.6)
            T["reposo"] = self.marca()

        def tecla_sin_clic():
            self.tramo("reposo 2,5 s (debe ser ~0)", T["reposo"] + 0.2, self.marca())
            f = QApplication.focusWidget()
            antes = self.r.property("indice")
            if f is not None:
                self.tecla(Qt.Key_Right, f)
            T["v1"] = self.marca()
            T["sin_clic"] = antes

        def tras_tecla():
            self.di("flecha derecha SIN haber hecho clic en la página:", "pasa" if self.r.property("indice") != T["sin_clic"] else "NO pasa")
            self.estado("tras la flecha")
            if self.r.property("indice") == T["sin_clic"]:
                self.pq.widget.setFocus()
                self.tecla(Qt.Key_Right)
                T["v1"] = self.marca()

        def medir(nombre, clave):
            return lambda: self.tramo(nombre, T[clave], T[clave] + 0.62)

        def hacer(clave, f):
            def g():
                f()
                T[clave] = self.marca()
            return g

        return [
            (100, lambda: self.tam(an, al)), (1200, ir),
            (2200, lambda: self.foto("1_reposo")), (50, datos), (2700, tecla_sin_clic),
            (900, tras_tecla), (900, medir("viaje con la flecha", "v1")), (50, lambda: self.foto("3_segunda")),
            (100, hacer("v2", lambda: self.vecina(1))), (900, medir("viaje con clic en la vecina", "v2")),
            (50, lambda: self.estado("tras el clic en la vecina")), (50, lambda: self.foto("4_tercera")),
            (100, hacer("v3", lambda: self.rueda(120))), (900, medir("viaje con la rueda (atrás)", "v3")),
            (50, lambda: self.estado("tras la rueda")),
            (100, hacer("u", lambda: self.pulsar("Usar esta plantilla"))),
            (1200, lambda: self.foto("5_usada")), (50, lambda: self.estado("tras usar")),
            (100, lambda: self.pulsar("Ver ejemplo")), (300, lambda: self.pulsar("Poner captions") or self.pulsar("Con captions")),
            (300, lambda: self.centro(doble=True)),
            (100, hacer("v4", lambda: self.tecla(Qt.Key_End))), (900, medir("viaje hasta el final (End)", "v4")),
            (50, lambda: self.foto("6_subir_larga")), (50, lambda: self.estado("al final")),
            (100, lambda: self.pulsar("Elegir video")), (300, self.centro),
            (300, lambda: self.tecla(Qt.Key_Right)), (130, lambda: self.foto("6b_tope")),
            (500, lambda: self.tecla(Qt.Key_Left)), (900, lambda: self.foto("7_subir_trailer")), (50, self.centro),
            (300, lambda: self.tecla(Qt.Key_Home)), (900, lambda: self.foto("8_primera")), (50, lambda: self.estado("tras Inicio")),
            (100, lambda: self.tecla(Qt.Key_Right)), (1000, lambda: self.foto("8b_segunda_con_captions")),
            (100, lambda: self.tecla(Qt.Key_Left)),
            (100, lambda: self.tam(1180, 760)), (1500, lambda: self.foto("9_chica")), (50, datos_cortos(self)),
            (100, lambda: self.tam(2300, 1000)), (1500, lambda: self.foto("10_ancha")), (50, datos_cortos(self)),
            (100, lambda: self.tam(an, al)), (600, lambda: self.tecla(Qt.Key_End)), (700, self.centro), (300, self.una_nueva),
            (900, lambda: self.estado("tras llegar una plantilla nueva (debe mirarla: t:nueva1)")), (50, lambda: self.foto("10b_recien_subida")),
            (300, self.falsos), (1500, lambda: self.foto("11_muchas")),
            (50, lambda: self.con_foco("tras cambiar el tamaño de la ventana")), (50, self.zooms),
            (100, hacer("v5", lambda: self.tecla(Qt.Key_Right))), (900, medir("viaje con 14 pantallas", "v5")),
            (50, lambda: self.foto("12_muchas_larga")),
            (100, lambda: self.w._ir("Inicio")), (1500, hacer("e2", lambda: self.w._ir("Tráilers"))),
            (1700, lambda: self.tramo("segunda entrada (ya creada)", T["e2"], T["e2"] + 1.6)),
            (100, lambda: self.tecla(Qt.Key_Left)), (200, lambda: self.foto("2_viajando")),
            (900, lambda: self.w._ir("Inicio")), (1200, lambda: self.w._ir("Tráilers")), (300, lambda: self.foto("0_entrando")),
            (1500, lambda: None), (100, lambda: self.r.setProperty("guardados", True)),
            (1500, lambda: self.foto("13_guardados")), (100, lambda: self.r.setProperty("guardados", False)),
            (100, lambda: self.r.setProperty("foco", "t:f4")), (900, lambda: self.tam(an - 200, al - 140)),
            (1500, lambda: self.foto("14_en_uso_tras_redimensionar")),
            (300, self.salir)]

    def siguiente(self):
        from PySide6.QtCore import QTimer
        if self.k >= len(self.pasos):
            return
        ms, f = self.pasos[self.k]
        self.k += 1

        def hacer():
            try:
                f()
            except Exception as ex:
                self.di("paso", self.k, "falló:", repr(ex))
            self.siguiente()
        QTimer.singleShot(ms, hacer)

    def salir(self):
        with open(os.path.join(self.salida, "horizontal.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(self.lineas) + "\n")
        os._exit(0)


def datos_cortos(g):
    def f():
        r = g.r
        g.di("ventana %dx%d · página %dx%d · escala %.3f · alto %s · pantalla %sx%s en y=%s"
             % (g.w.width(), g.w.height(), g.pq.widget.width(), g.pq.widget.height(), float(r.property("escala")),
                r.property("alto"), r.property("pantW"), r.property("pantH"), r.property("pantY")))
    return f


LANZAR = r'''
import os, sys
sys.path.insert(0, %(aqui)r)
sys.path.insert(0, os.path.join(%(prog)r, "interfaz"))
import guion_horizontal as g
sys.modules["medir_fluidez"] = g
sys.argv = [os.path.join(%(prog)r, "interfaz", "trailer_xv.py")]
import trailer_xv
trailer_xv.main()
'''


def main():
    import shutil
    import subprocess
    import tempfile
    sys.path.insert(0, os.path.join(PROG, "nucleo"))
    import rutas
    salida = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(rutas.DATOS, "pruebas", "aplicado_horizontal")
    os.makedirs(salida, exist_ok=True)
    zona = tempfile.mkdtemp(prefix="guion_horizontal_")
    datos = os.path.join(zona, "datos")
    os.makedirs(os.path.join(datos, "analisis"), exist_ok=True)
    if os.path.exists(rutas.ESTADO):
        shutil.copy2(rutas.ESTADO, os.path.join(datos, "analisis"))
    try:                                         # las plantillas: solo su info y su portada (sin videos)
        for n in os.listdir(os.path.join(rutas.DATOS, "plantillas_ref")):
            o = os.path.join(rutas.DATOS, "plantillas_ref", n)
            os.makedirs(os.path.join(datos, "plantillas_ref", n), exist_ok=True)
            for f in ("info.json", "portada.jpg"):
                if os.path.exists(os.path.join(o, f)):
                    shutil.copy2(os.path.join(o, f), os.path.join(datos, "plantillas_ref", n, f))
        shutil.copytree(os.path.join(rutas.DATOS, "vistas"), os.path.join(datos, "vistas"))     # la portada de la 1
    except OSError:
        pass
    env = dict(os.environ, TRAILER_DATOS=datos, TRAILER_BASE=os.path.join(zona, "trabajo"), TRAILER_LIBERAR="0",
               TRAILER_AVISOS="0", TRAILER_EN_USO="1", TRAILER_VISION_MODELO="ninguno", TRAILER_MEDIR_FLUIDEZ=salida,
               PYTHONIOENCODING="utf-8", RESOLVE_SCRIPT_LIB=os.path.join(zona, "no_hay", "fusionscript"),
               RESOLVE_SCRIPT_API=os.path.join(zona, "no_hay"), TRAILER_SIN_DAVINCI="1")
    sal = os.path.join(salida, "salida_programa.txt")
    with open(sal, "w", encoding="utf-8") as f:
        subprocess.run([sys.executable, "-c", LANZAR % {"aqui": AQUI, "prog": PROG}], env=env, timeout=300,
                       stdout=f, stderr=subprocess.STDOUT)
    avisos = []
    for raiz_, _d, fs in os.walk(datos):                     # los avisos de Qt/QML que el programa anotó en su registro
        for n in fs:
            if n.startswith("registro") and ".log" in n:
                with open(os.path.join(raiz_, n), encoding="utf-8", errors="replace") as f:
                    avisos += [l.rstrip() for l in f if "Qt aviso" in l or "qml" in l.lower() or "ERROR" in l]
    with open(os.path.join(salida, "horizontal.txt"), "a", encoding="utf-8") as f:
        f.write("\nAVISOS EN EL REGISTRO (%d):\n" % len(avisos) + "\n".join(avisos[:80]) + "\n")
    print(open(os.path.join(salida, "horizontal.txt"), encoding="utf-8").read())
    print("salida del programa:", sal)
    shutil.rmtree(zona, ignore_errors=True)


if __name__ == "__main__":
    main()

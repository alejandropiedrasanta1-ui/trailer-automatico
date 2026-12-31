# -*- coding: utf-8 -*-
"""
medir_fluidez.py - (1.8.9, la persona: «aún tiene trabones o tirones, no está nada fluido») Mide la ventana REAL:
recorre Inicio -> Tráilers (carrusel; popups de canciones, de la intro y un aviso) -> Plantillas -> Ajustes -> Inicio
-> cambiar de tamaño -> maximizar y restaurar, y anota los huecos del hilo de la ventana (> 20 ms sin atender), la pila
de Python durante cada hueco (si no hay pila propia, es Qt pintando), los cuadros por segundo de cada pieza QML y el CPU
por fase. (1.9.0) Al final, «CONGELONES > 50 ms»: cada uno con lo que lo empezo > … > donde estaba. Medir con el
equipo tranquilo (Get-Process ffmpeg): otro programa renderizando da congelones que no son de aqui.

  python PROGRAMA/herramientas/medir_fluidez.py [recorrido|musica|reposo]   (abre la ventana ~40 s, con datos aparte)

(15-dic) «raton» (mejora 1006: el ratón da vueltas sobre la ventana mientras se arman las piezas QML; MUEVE el ratón) y
«popups» (mejora 1194: abre y cierra cada popup TRAILER_MEDIR_VECES veces; «1º N ms» = del clic a su primer cuadro).

«reposo» (1.9.12, la persona: «si no hay ningún proceso no debería estar trabado»): cada pagina QUIETA 5 s (Inicio,
Material, Tráilers, Plantillas, Ajustes, y el Inicio y Ajustes con la ventana maximizada): CPU de la ventana y de sus
ffmpeg, cuadros por segundo e intervalo entre cuadros de cada pieza QML. Con TRAILER_MEDIR_PINTA=1 anota ademas QUIEN
pinta (cada paintEvent por pieza y las veces que la ventana entera se vuelve a componer); ese filtro gasta CPU: los
numeros de CPU se leen de la pasada sin el.

Deja el informe en datos/fluidez/fluidez.txt (+ .json; con «musica», capturas del popup de canciones). La ventana se
abre de verdad: no tocar el teclado mientras mide (un Enter cierra el popup).
"""
import os
import sys
import json
import time
import threading
import collections

from PySide6.QtCore import QTimer, Qt, QObject, QEvent


class _Pinta(QObject):
    """(1.9.12) Quien pinta: cada paintEvent por pieza (con su area) y cada recomposicion de la ventana entera."""

    def __init__(self, guion):
        super().__init__()
        self.g = guion

    def eventFilter(self, o, e):
        t = e.type()
        if t == QEvent.Paint:
            g = self.g
            try:
                clave = "%s#%s" % (type(o).__name__, o.objectName())
                r = e.rect()
                g.pinta[g.fase][clave] += 1
                g.area[g.fase][clave] += r.width() * r.height()
            except Exception:
                pass
        elif t == QEvent.UpdateRequest:
            g = self.g
            g.pinta[g.fase]["(se compone) %s" % type(o).__name__] += 1
        return False


class _Despertares(QObject):
    """(15-dic, mejora 1191) TRAILER_MEDIR_DESPERTARES=1: cuántas veces por segundo despierta un temporizador al hilo
    de la ventana (cada QTimerEvent), por quién: «QTimer 90 ms · Ventana», «QQuickWidget Ajustes.qml»… Con todo
    quieto, cada despertar es trabajo de más (y en un portátil, batería). Los relojes del propio medidor no cuentan."""

    def __init__(self, guion):
        super().__init__()
        self.g = guion

    def eventFilter(self, o, e):
        if e.type() == QEvent.Timer:
            g = self.g
            try:
                if o is g.reloj or o is g.t_qml:
                    return False
                tipo = type(o).__name__
                if tipo == "QTimer":
                    p = o.parent()
                    clave = "QTimer %d ms · %s" % (o.interval(), type(p).__name__ if p is not None else "sin padre")
                elif tipo == "QQuickWidget":
                    clave = "QQuickWidget %s" % (o.source().fileName() or o.objectName())
                else:
                    clave = tipo + ("#" + o.objectName() if o.objectName() else "")
                g.desp[g.fase][clave] += 1
            except Exception:
                pass
        return False


class Guion:
    def __init__(self, w, app, carpeta, salida):
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None          # sin el popup de permisos en la prueba
        self.t0 = time.perf_counter()
        if os.environ.get("TRAILER_MEDIR_QT_LOG"):
            self._log_qt()
        self.fase = "arranque"
        self.largos = []                                    # (cuando, fase, pieza, ms del cuadro, ms antes de sincronizar)
        self.fases = [("arranque", 0.0, time.process_time())]
        self.latido = self.t0
        self.huecos = []
        self.grandes = []                                   # [(t, fase, ms, latido)] de los > 50 ms
        self.por_hueco = collections.defaultdict(collections.Counter)
        self.pilas = collections.defaultdict(collections.Counter)
        self.cuadros = collections.defaultdict(list)
        self.main_id = threading.get_ident()
        self.vivo = True
        self.foco = {}                                      # ¿tenia el foco la ventana al empezar la fase?
        self.hijos = {"arranque": 0.0}                      # CPU (s) de los ffmpeg de las animaciones al empezar cada fase
        self.pinta = collections.defaultdict(collections.Counter)
        self.area = collections.defaultdict(collections.Counter)
        if os.environ.get("TRAILER_MEDIR_PINTA") == "1":
            self._filtro = _Pinta(self)
            app.installEventFilter(self._filtro)
        self.reloj = QTimer()
        self.reloj.setTimerType(Qt.PreciseTimer)
        self.reloj.setInterval(4)
        self.reloj.timeout.connect(self._tic)
        self.reloj.start()
        threading.Thread(target=self._vigia, daemon=True, name="vigia").start()
        self.t_qml = QTimer()
        self.t_qml.timeout.connect(self._conectar_qml)
        self.t_qml.start(500)
        self.desp = collections.defaultdict(collections.Counter)      # (mejora 1191) despertares por fase y quién
        if os.environ.get("TRAILER_MEDIR_DESPERTARES") == "1":
            self._filtro_desp = _Despertares(self)
            app.installEventFilter(self._filtro_desp)
        try:                                                # (4-dic) cada pieza QML nueva, medida desde su primer cuadro
            import barra_qml
            crear = barra_qml._pieza_qml

            def crear_y_medir(*a, **k):
                q = crear(*a, **k)
                QTimer.singleShot(0, self._conectar_qml)
                return q
            barra_qml._pieza_qml = crear_y_medir
        except Exception:
            pass
        self._programar()

    # ------------------------------------------------------------------ medir
    def _tic(self):
        ahora = time.perf_counter()
        gap = (ahora - self.latido) * 1000.0
        if gap > 20.0:
            self.huecos.append((round(ahora - self.t0, 2), self.fase, round(gap, 1)))
            if gap > 50.0:                                  # (1.9.0) cada congelon grande, con sus pilas
                self.grandes.append((round(self.latido - self.t0, 2), self.fase, round(gap, 1), self.latido))
        self.latido = ahora

    @staticmethod
    def _resumir(pila):
        """La pila (de dentro hacia fuera) en una linea: lo que la empezo (justo despues de app) … donde esta."""
        fuera = list(reversed(pila))
        corte = max((i for i, x in enumerate(fuera) if x[2] in ("app", "<module>", "main")), default=-1)
        propia = ["%s:%d %s" % x for x in fuera[corte + 1:]]
        if not propia:
            return "(Qt por dentro: pinta, acomoda o crea QML; sin Python)"
        if len(propia) > 7:
            propia = propia[:4] + ["…"] + propia[-3:]
        return " > ".join(propia)

    def _vigia(self):
        while self.vivo:
            time.sleep(0.010)
            inicio = self.latido
            if time.perf_counter() - inicio > 0.030:
                # sin cambiar de hilo mientras se recorre la pila del otro (si no, sus cuadros pueden desaparecer)
                antes = sys.getswitchinterval()
                sys.setswitchinterval(1.0)
                try:
                    f = sys._current_frames().get(self.main_id)
                    pila = []
                    while f is not None and len(pila) < 40:
                        pila.append((os.path.basename(f.f_code.co_filename), f.f_lineno, f.f_code.co_name))
                        f = f.f_back
                finally:
                    sys.setswitchinterval(antes)
                if pila:
                    clave = self._resumir(pila)
                    self.pilas[self.fase][clave] += 1
                    self.por_hueco[inicio][clave] += 1

    def _conectar_qml(self):
        from PySide6.QtQuickWidgets import QQuickWidget
        for q in self.w.findChildren(QQuickWidget):
            if q.property("_medido"):
                continue
            q.setProperty("_medido", True)
            nombre = q.source().fileName() or q.objectName() or "qml"
            qw = q.quickWindow()
            if qw is not None:
                qw.afterRendering.connect(lambda n=nombre: self.cuadros[n].append((time.perf_counter() - self.t0, self.fase)),
                                          Qt.DirectConnection)
                self._cronometrar(q, qw, nombre)
                if os.environ.get("TRAILER_MEDIR_PULIDO") == "1":
                    self._espiar_pulido(q, qw)
        try:                                                 # (8-dic, mejora 76) las piezas en ventana propia
            import barra_qml
            for nombre, v in barra_qml.VISTAS:
                if v.property("_medido"):
                    continue
                v.setProperty("_medido", True)
                v.afterRendering.connect(lambda n=nombre: self.cuadros[n].append((time.perf_counter() - self.t0,
                                                                                   self.fase)), Qt.DirectConnection)
        except Exception:
            pass
        for f in getattr(self, "_pulidos", []):
            f()                                              # las piezas nuevas (Repeater, ListView) tambien

    def _cronometrar(self, q, qw, nombre):
        """(4-dic) Cada cuadro de cada pieza QML, de punta a punta: del temporizador del QQuickWidget (pulir y crear lo
        pendiente) a beforeSynchronizing, y de ahi al final de pintar. Un congelon «Qt por dentro» (sin Python en la
        pila) queda con nombre: la pieza y en que parte se fue el tiempo (lista «CUADROS LARGOS» del informe)."""
        est = {}
        g = self

        class _Inicio(QObject):
            def eventFilter(self, o, e):
                if e.type() == QEvent.Timer:
                    est["t0"] = time.perf_counter()
                return False
        filtro = _Inicio(q)                                 # (hijo de la pieza: vive con ella)
        q.installEventFilter(filtro)

        def fin():
            ahora = time.perf_counter()
            t0, ts = est.pop("t0", None), est.pop("ts", None)
            if ts is None:
                return
            # (29-dic) y si el latido de la ventana corrió entre medias, ese temporizador era de una pieza escondida, no de este cuadro: salían
            # «890 ms» al llegar a Ajustes con todos los cuadros a 16 ms y la ventana sin pararse ni una vez
            if t0 is None or ts - t0 > 1.0 or g.latido > t0:
                t0 = ts
            if ahora - t0 > 0.030:
                g.largos.append((ahora - g.t0, g.fase, nombre, (ahora - t0) * 1000, (ts - t0) * 1000))
        qw.beforeSynchronizing.connect(lambda: est.update(ts=time.perf_counter()), Qt.DirectConnection)
        qw.afterRendering.connect(fin, Qt.DirectConnection)

    def _espiar_pulido(self, q, qw):
        """(4-dic) TRAILER_MEDIR_PULIDO=1: que piezas del QML cambian de sitio o tamaño MIENTRAS se arma un cuadro
        (entre el temporizador del QQuickWidget y beforeSynchronizing: el «pulido» de filas, columnas, listas y
        textos). En un QQuickWidget cada cambio ahi pide OTRO cuadro 5 ms despues (Trabajo.qml pintaba ~120 c/s)."""
        import shiboken6
        estado = {"en": False}
        g = self

        class _Reloj(QObject):
            def eventFilter(self, o, e):
                if e.type() == QEvent.Timer:
                    estado["en"] = True
                    # el temporizador del widget salta 5 ms despues de cada pedido de cuadro: ~5 ms despues de
                    # terminar el anterior = lo pidieron MIENTRAS se pintaba
                    fin = estado.get("fin")
                    if fin is not None:
                        g.pulido[g.fase]["temporizador %2d ms tras el cuadro anterior" % min(
                            20, int((time.perf_counter() - fin) * 1000))] += 1
                return False
        filtro = _Reloj(q)
        q.installEventFilter(filtro)
        qw.beforeSynchronizing.connect(lambda: estado.update(en=False), Qt.DirectConnection)
        qw.afterRendering.connect(lambda: estado.update(fin=time.perf_counter()), Qt.DirectConnection)
        if not hasattr(self, "pulido"):
            self.pulido = collections.defaultdict(collections.Counter)
            self._pulidos = []

        def desc(it):
            partes, x = [], it
            while x is not None and len(partes) < 5:
                c = x.metaObject().className().split("_QML")[0].replace("QQuick", "")
                partes.append(c + ("#" + x.objectName() if x.objectName() else ""))
                x = x.parentItem()
            t = it.property("text")
            return " < ".join(partes) + (" «%s»" % str(t)[:30] if t else "") + " (%dx%d)" % (it.width(), it.height())

        def cambio(it, que):
            if estado["en"]:
                g.pulido[g.fase]["%s: %s" % (que, desc(it))] += 1
        vistos = set()

        def recorrer():
            raiz = q.rootObject()
            pila = [raiz] if raiz is not None else []
            while pila:
                it = pila.pop()
                pila.extend(it.childItems())
                k = shiboken6.getCppPointer(it)[0]
                if k in vistos:
                    continue
                vistos.add(k)
                for que in ("x", "y", "width", "height"):
                    getattr(it, que + "Changed").connect(lambda it=it, que=que: cambio(it, que))
        recorrer()
        self._pulidos.append(recorrer)

    # ------------------------------------------------------------------ el recorrido
    @staticmethod
    def _cpu_hijos():
        """Segundos de CPU gastados por los ffmpeg que decodifican las animaciones (los que siguen vivos)."""
        if sys.platform != "win32":
            return 0.0
        try:
            import ctypes
            from ctypes import wintypes
            import animacion
            total = 0.0
            for p in list(animacion._VIVAS):
                c, e, k, u = (wintypes.FILETIME() for _ in range(4))
                if ctypes.windll.kernel32.GetProcessTimes(wintypes.HANDLE(int(p._handle)), ctypes.byref(c),
                                                          ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
                    for x in (k, u):
                        total += ((x.dwHighDateTime << 32) | x.dwLowDateTime) / 1e7
            return total
        except Exception:
            return 0.0

    def _a_su_hora(self, ms, f):
        """(8-dic) Un QTimer de un disparo EXACTO. QTimer.singleShot es «grueso» (Qt.CoarseTimer: ± 5 %, y a más de 2 s
        se alinea al segundo entero): a los 40 s de medición las fases salían revueltas y varias en el mismo instante,
        y el congelón de una captura se le apuntaba a la fase de al lado («plantilla quieta · congelón de 199 ms» era
        el grab() de «foto plantilla fin»)."""
        t = QTimer(self.app)
        t.setTimerType(Qt.PreciseTimer)
        t.setSingleShot(True)
        t.timeout.connect(f)
        t.timeout.connect(t.deleteLater)
        t.start(ms)

    def _fase(self, nombre, accion=None):
        # (4-dic) cada fase con su nombre: «render 1min» x5 sumaba los cuadros de las 5 y salia «631/s»
        n, vistos = 2, {f[0] for f in self.fases}
        base = nombre
        while nombre in vistos:
            nombre, n = "%s (%d)" % (base, n), n + 1
        self.fase = nombre
        if nombre == os.environ.get("TRAILER_MEDIR_SIN_CAPAS"):   # (4-dic) prueba: ¿las capas piden cuadros de mas?
            self._sin_capas()
        if nombre == os.environ.get("TRAILER_MEDIR_SIN_FORMAS"):  # (4-dic) prueba: ¿y las Shape (arcos)?
            self._sin_capas(formas=True)
        self.hijos[nombre] = self._cpu_hijos()
        self.foco[nombre] = bool(self.w.isActiveWindow())
        self.fases.append((nombre, time.perf_counter() - self.t0, time.process_time()))
        if accion:
            try:
                accion()
            except Exception as ex:
                self.fases.append(("ERROR %s: %s" % (nombre, ex), time.perf_counter() - self.t0, time.process_time()))

    def _sin_capas(self, formas=False):
        """TRAILER_MEDIR_SIN_CAPAS=<fase>: al llegar a esa fase apaga layer.enabled en todo el QML; con
        TRAILER_MEDIR_SIN_FORMAS, esconde las Shape. Se ve distinto: es solo para medir quien pide un cuadro de mas en
        el QQuickWidget."""
        from PySide6.QtQuickWidgets import QQuickWidget
        from PySide6.QtQml import QQmlProperty
        n = 0
        for q in self.w.findChildren(QQuickWidget):
            pila = [q.rootObject()] if q.rootObject() is not None else []
            while pila:
                it = pila.pop()
                pila.extend(it.childItems())
                if formas:
                    if it.metaObject().className().startswith("QQuickShape") and it.isVisible():
                        it.setVisible(False)
                        n += 1
                    continue
                capa = QQmlProperty(it, "layer.enabled")     # (it.property("layer"): PySide no convierte QQuickItemLayer*)
                if capa.isValid() and capa.read():
                    capa.write(False)
                    n += 1
        self.fases.append(("ERROR (aviso) %s apagadas: %d" % ("formas" if formas else "capas", n),
                           time.perf_counter() - self.t0, time.process_time()))

    def _cerrar_popup(self):
        p = getattr(self.w, "popup_abierto", None)
        if p is not None and getattr(p, "botones", None):
            p.botones[-1].click()

    def _estilo(self, i):
        seg = getattr(self.w, "seg_musica", None)
        if seg is not None and i < len(seg.botones):
            seg.botones[i].click()

    # ------------------------------------------------------------------ el popup de canciones (MEDIR_MUSICA=1)
    def _grab(self, nombre):
        self.w.grab().save(os.path.join(self.salida, nombre + ".png"))

    def _canciones(self):
        from PySide6.QtWidgets import QWidget
        return next((x for x in self.w.findChildren(QWidget) if x.objectName() == "canciones"), None)

    def _boton(self, nombre_obj, texto=None, n=0):
        from PySide6.QtWidgets import QPushButton
        c = self._canciones()
        if c is None:
            return None
        bs = [b for b in c.findChildren(QPushButton) if b.objectName() == nombre_obj and b.isVisible()
              and (texto is None or texto.lower() in b.text().lower())]
        return bs[n] if len(bs) > n else None

    def _clic(self, nombre_obj, texto=None, n=0):
        b = self._boton(nombre_obj, texto, n)
        if b is None:
            raise RuntimeError("no hay boton %s %s" % (nombre_obj, texto))
        b.click()

    def _programar_musica(self):
        w = self.w
        pasos = [
            (5.0, "a Tráilers", lambda: w._ir("Tráilers")),
            (2.0, "abrir popup", lambda: QTimer.singleShot(0, lambda: w._ver_canciones(4))),
            (2.0, "foto 1", lambda: self._grab("popup_1")),
            (0.5, "abrir Vals", lambda: self._clic("grupo", "Vals")),
            (1.0, "foto 2", lambda: self._grab("popup_2")),
            (0.5, "agregar", lambda: self._clic("accion", "Agregar")),
            (0.8, "foto 3", lambda: self._grab("popup_3")),
            (0.4, "elegir parte", lambda: self._clic("chip_sugerido")),
            (1.6, "foto 4", lambda: self._grab("popup_4")),
            (0.5, "cambiar", lambda: self._clic("accion", "Cambiar", 2)),
            (1.2, "foto 5", lambda: self._grab("popup_5")),
            (0.5, "usar esta", lambda: self._clic("accion_oro", "Usar esta")),
            (1.6, "foto 6", lambda: self._grab("popup_6")),
            (0.5, "cerrar popup", self._cerrar_popup),
            (1.5, "fin", self._terminar),
        ]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar_trailers(self):
        """(1.9.6) «trailers»: la pagina Tráilers con la Plantilla 1 y con la 2 (fotos trailers_1 / trailers_2)."""
        w = self.w
        pasos = [(5.0, "a Tráilers", lambda: w._ir("Tráilers")),
                 (2.0, "foto 1", lambda: self._grab("trailers_1")),
                 (0.5, "plantilla 2", lambda: w._paginas_accion("plantilla", 2)),
                 (1.5, "foto 2", lambda: self._grab("trailers_2")),
                 (0.5, "plantilla 1", lambda: w._paginas_accion("plantilla", 1)),
                 (1.5, "fin", self._terminar)]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar_trabajo(self):
        """(2-dic, la persona: «más animaciones al terminar un render… evitar trabones») La pantalla de avance con un
        render SIMULADO de 3 videos (sin DaVinci: las mismas lineas que escribe renderizar.py, por w._linea) hasta el
        final, con capturas de cada video que termina y del final; abre el primero con doble clic (sin reproductor:
        anota la ruta que abriria)."""
        import shutil
        w = self.w
        ev = "PRUEBA FLUIDEZ"
        tls = ["%s - VIDEO FINAL %s" % (ev, x) for x in ("1 MIN", "3 MIN", "VERTICAL 1 MIN")]
        etq = ["1min", "3min", "VERTICAL 1min"]
        archivos = ["TRAILER FINAL MIS XV (1 MIN).mov", "TRAILER FINAL MIS XV (3 MIN).mov", "TRAILER FINAL MIS XV VERTICAL.mov"]
        carpeta = os.path.join(self.salida, "VIDEO TERMINADO")
        shutil.rmtree(carpeta, ignore_errors=True)
        os.makedirs(carpeta, exist_ok=True)
        for a in archivos:                                   # videos de mentira (el doble clic los encuentra)
            with open(os.path.join(carpeta, a), "wb") as f:
                f.write(b"\0" * 1024)
        w._abrir_videos = lambda: None                        # sin abrir el Explorador al final
        self.abiertos = []
        w._reproducir = lambda ruta: self.abiertos.append(ruta)   # el doble clic: anota en vez de abrir

        def arrancar():
            from PySide6.QtCore import QThread
            w._ir("Inicio")
            antes = QThread.start
            QThread.start = lambda *a, **k: None             # el hilo del armado NO corre: las lineas las pone esto
            try:
                w._arrancar_vista({"evento": ev, "videos": [t.split(" - ", 1)[1] for t in tls]}, True,
                                  "Prueba de fluidez", funcion=lambda *a, **k: None)
            finally:
                QThread.start = antes
            w._linea("Renderizando 3 timelines: %s" % ", ".join(tls))

        def cola(k, pct):
            partes = []
            for i, e in enumerate(etq):
                partes.append("%s %s %d%%" % (e, "Complete" if i < k else "Rendering" if i == k else "Ready",
                                              100 if i < k else pct if i == k else 0))
            return lambda: w._linea("  %d s  %s" % (pct, " | ".join(partes)))

        def listo(k):
            def f():
                w._linea("  1 s  " + " | ".join(
                    "%s %s %d%%" % (e, "Complete" if i <= k else "Ready", 100 if i <= k else 0) for i, e in enumerate(etq)))
                w._linea("Audio masterizado: %s  (antes -17.9 LUFS / -1 dBTP -> ahora -13.9 LUFS / -1.0 dBTP)" % archivos[k])
                # (17-dic) y lo que se revisa de cada video, como lo da la entrega (sus pastillas, mejora 2345)
                w._linea("Imagen %s: sin cuadros negros ni congelados." % archivos[k])
                w._linea("Revision con IA de %s: nada fuera de lugar (240 cuadros)." % archivos[k])
                w._linea("Audio de %s: sin clics, huecos ni saturación" % archivos[k])
                w._linea("LISTO: %s ya está terminado en su carpeta." % archivos[k])
            return f

        def final():
            for t, a in zip(tls, archivos):
                w._linea("%s: Complete  %s (1 MB)" % (t, os.path.join(carpeta, a)))
            w._fin({"evento": ev, "videos": [(t, True, os.path.join(carpeta, a)) for t, a in zip(tls, archivos)],
                    "carpeta": os.path.dirname(carpeta), "avisos": []})
            w._liberar()                                     # lo que hace el hilo al acabar (finished)

        def tarjeta(i):
            """El centro de la tarjeta i (en la pieza QML) y la pieza: para mover el raton y hacer doble clic de verdad."""
            from PySide6.QtCore import QPointF
            t = getattr(w, "trabajo_qml", None)
            if t is None:
                return None, None
            hallado = []

            def buscar(it):
                for h in it.childItems():
                    if h.property("abriendo") is not None and h.property("orden") == i:
                        hallado.append(h)
                    buscar(h)
            buscar(t.raiz)
            if not hallado:
                return t.widget, None
            p = hallado[0].mapToScene(QPointF(hallado[0].width() / 2, hallado[0].height() / 2))
            return t.widget, p.toPoint()

        def encima():
            q, p = tarjeta(0)
            if p is not None:                # (por dentro: QTest.mouseMove lleva el ratón de verdad de la persona)
                from PySide6.QtCore import QPointF
                from PySide6.QtGui import QMouseEvent
                from PySide6.QtWidgets import QApplication
                QApplication.sendEvent(q, QMouseEvent(QEvent.MouseMove, QPointF(p), QPointF(q.mapToGlobal(p)), Qt.NoButton, Qt.NoButton, Qt.NoModifier))

        def doble_clic():
            from PySide6.QtTest import QTest
            q, p = tarjeta(0)
            if p is None:
                raise RuntimeError("no hay tarjeta")
            QTest.mouseDClick(q, Qt.LeftButton, Qt.NoModifier, p)

        def volver():
            t = getattr(w, "trabajo_qml", None)
            if t is not None:
                t.raiz.volverClic.emit()

        pasos = [(4.0, "Inicio quieto", None), (1.0, "trabajo entra", arrancar), (2.5, "render 1min", None)]
        for k in range(3):
            for p in (20, 45, 70, 95):
                pasos.append((0.5, "render %s" % etq[k], cola(k, p)))
                if k == 0 and p == 45:
                    # (7-dic, la persona: «va muy lento y trabado» en Renderizar) DaVinci da su % cada 10 s: entre aviso
                    # y aviso la pantalla debe quedarse casi quieta (aquí se ve cuántos cuadros pide sin que nada cambie)
                    pasos.append((1.2, "render quieto (entre avisos)", None))   # tras el cruce de la toma
                    pasos.append((4.0, "render sigue", None))
            pasos.append((0.6, "LISTO %s" % etq[k], listo(k)))
            pasos.append((0.9, "foto LISTO %s" % etq[k], lambda k=k: self._grab("trabajo_listo_%d" % (k + 1))))
            pasos.append((2.0, "tras LISTO %s" % etq[k], None))
        pasos += [(0.5, "final", final), (1.0, "foto final", lambda: self._grab("trabajo_final")),
                  (4.0, "final quieto", None), (0.6, "raton encima", encima),
                  (0.6, "foto encima", lambda: self._grab("trabajo_encima")), (1.0, "doble clic", doble_clic),
                  (0.4, "foto doble clic", lambda: self._grab("trabajo_doble_clic")), (2.0, "tras doble clic", None),
                  (6.0, "sigue el final", None), (0.5, "volver", volver), (2.5, "inicio de nuevo", None),
                  (1.0, "fin", lambda: (open(os.path.join(self.salida, "abiertos.txt"), "w", encoding="utf-8").write(
                                         " | ".join(self.abiertos) or "nada"), self._terminar()))]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _log_qt(self):
        """(4-dic) TRAILER_MEDIR_QT_LOG=1: lo que Qt cuenta de si mismo (con QT_LOGGING_RULES, p. ej.
        «qt.scenegraph.time.*=true»: sombreadores, letras, texturas y cuadros) va a qt_log.txt con el segundo y la fase:
        para un congelon «Qt por dentro» sin Python en la pila. El registro del programa tira los avisos de depuracion."""
        from PySide6.QtCore import qInstallMessageHandler
        f = open(os.path.join(self.salida, "qt_log.txt"), "w", encoding="utf-8", buffering=1)

        def anotar(modo, ctx, msg):
            try:
                f.write("%7.3f  %-14s %s\n" % (time.perf_counter() - self.t0, getattr(self, "fase", "?")[:14], msg))
            except Exception:
                pass
        self._qt_log = (f, anotar)                          # vivos mientras dure la prueba
        qInstallMessageHandler(anotar)

    def _programar_armado(self):
        """(4-dic, la persona: «aún sigues mostrando la animación del armado viejo») La escena Armar SIMULADA en la
        ventana real (sin DaVinci ni el hilo del armado), con las mismas líneas que escribe build_trailers: DaVinci se
        prepara, el veredicto de 40 tomas («toma X | sirve: …»), los capítulos de un video y DaVinci llenándolos
        («capitulo k | i/n»). Capturas armado_*.png."""
        import json as _json
        from PySide6.QtCore import QThread
        w = self.w
        tomas = ["VIDEO HORIZONTAL %03d (FIESTA).MP4" % i for i in range(1, 41)]
        caps = [{"t": t, "z": z, "seg": s, "n": n, "h": h, "a": "%d tomas" % (n // 3 + 1), "vivo": v}
                for t, z, s, n, h, v in (
                    ("La intro", "INTRO", 6, 8, "", False), ("Los preparativos", "MAQUILLAJE", 40, 18, "10:05", False),
                    ("La ceremonia", "IGLESIA", 60, 22, "12:10", True), ("Los votos", "IGLESIA", 30, 9, "12:40", True),
                    ("La celebración", "FIESTA", 50, 20, "15:20", False), ("El primer baile", "FIESTA", 25, 8, "16:05", False))]

        # (8-dic) como las manda una PLANTILLA con la IA grande (pulido_ia.capitulos): cada toma de la fila, lo que la
        # IA vio en ella («ia») y su emoción («em»); con las miniaturas de verdad si la ventana ya las tiene
        VIO = ("La novia sonríe mientras le acomodan el velo frente al espejo", "El novio se abrocha el saco y mira a cámara",
               "Entran del brazo por el pasillo, los invitados de pie", "Se toman de las manos y dicen los votos",
               "El anillo entra en su dedo, ella llora", "Salen de la iglesia bajo una lluvia de pétalos",
               "Brindan con todos, las copas arriba", "Primer baile bajo las luces, él la hace girar",
               "Cortan el pastel entre risas")

        def con_ia():
            try:
                v = w.trabajo_qml.raiz.property("fotosNombres")
                v = v.toVariant() if hasattr(v, "toVariant") else v
                reales = [str(x) for x in (v or []) if x]
            except Exception:
                reales = []
            nombres = reales if len(reales) >= 12 else tomas
            out, g = [], 0
            for k, c in enumerate(caps):
                c = dict(c)
                suyas = [nombres[(g + j) % len(nombres)] for j in range(min(6, 3 + k % 3))]
                g += len(suyas)
                c.update(tomas=suyas, portada=suyas[0], ia={x: VIO[(k * 2 + j) % len(VIO)] for j, x in enumerate(suyas)},
                         em={x: 2 + (k + j * 2) % 4 for j, x in enumerate(suyas)},
                         b="aquí sube la canción" if k == 4 else ("2 que emocionan" if k % 2 else ""))
                out.append(c)
            return out

        def arrancar():
            w._ir("Inicio")
            antes = QThread.start
            QThread.start = lambda *a, **k: None             # el hilo del armado NO corre: las lineas las pone esto
            try:
                w._arrancar_vista({"evento": "PRUEBA ARMADO"}, True, "Prueba del armado")
            finally:
                QThread.start = antes
            w._linea("Conectando con DaVinci")

        def veredictos(desde, hasta):
            def f():
                for i in range(desde, hasta):
                    # (5-dic) como los da el armado: con el mapa de sus pedazos, para medir también la animación
                    # del porqué (la tira, la cabeza lectora y el efecto de cada motivo)
                    if i % 5 == 3:
                        w._linea('  toma %s | fuera: %s | {"m":"%s","d":6.0}' % (
                            tomas[i], ("movida", "desenfocada", "al piso o sin gente")[i % 3],
                            ("M12", "D12", "P12")[i % 3]))
                    elif i % 3 == 0:
                        w._linea('  toma %s | sirve: 13 s buenos de 20 (fuera: 4 s desenfocada, 3 s movida) | '
                                 '{"m":"b14.M6.b12.D8","d":20.0}' % tomas[i])
                    else:
                        w._linea('  toma %s | sirve: 20 s buenos | {"m":"b40","d":20.0}' % tomas[i])
            return f

        golpes_p = [round(0.3 + 0.625 * i, 2) for i in range(287)]
        ritmo_prueba = {"n": "Romantica A", "k": 1, "bpm": 96, "ng": 287, "nc": 72, "i": 0.0, "d": 180.0,
                        "g": golpes_p[::2], "c": [round(0.3 + 2.5 * i, 2) for i in range(72)],
                        "p": [[0, 40, 0.4], [40, 110, 0.6], [110, 180, 0.9]], "s": [110.0]}

        def llenar():                                        # tres avisos por capitulo, como los da DaVinci
            t = 0
            for k in range(len(caps)):
                for i in (1, 2, 3):
                    t += 450
                    QTimer.singleShot(t, lambda k=k, i=i: w._linea("capitulo %d | %d/3" % (k, i)))

        pasos = [(4.0, "Inicio quieto", None), (1.0, "trabajo entra", arrancar), (2.5, "DaVinci prepara", None),
                 (0.2, "foto prepara", lambda: self._grab("armado_prepara")),
                 (0.5, "veredictos 1", veredictos(0, 20)), (0.6, "veredictos 2", veredictos(20, 40)),
                 (1.6, "foto eligiendo", lambda: self._grab("armado_eligiendo")), (4.0, "eligiendo", None),
                 # (17-dic, mejora 2344) con su canción: la banda «La música» entra y late con cada plano puesto
                 (0.5, "capitulos llegan", lambda: (w._linea("ritmo 3min | " + _json.dumps(ritmo_prueba)),
                                                    w._linea("capitulos VIDEO FINAL HORIZONTAL 3 MIN | " + _json.dumps(caps)))),
                 (1.6, "foto capitulos", lambda: self._grab("armado_capitulos")),
                 (0.4, "llenando", llenar), (len(caps) * 1.35 + 0.4, "foto llenos", lambda: self._grab("armado_llenos")),
                 (0.3, "puestos", lambda: w._linea("capitulos puestos | %d" % len(caps))),
                 (3.0, "puestos quieto", None), (0.1, "plantilla entra", None),
                 # (8-dic) y una plantilla: su historia con lo que la IA vio de cada toma
                 (0.5, "plantilla llega", lambda: w._linea("capitulos PRUEBA ARMADO - AUTOMATICO 1 | " + _json.dumps(
                     con_ia(), ensure_ascii=False))),
                 (1.4, "plantilla llena", llenar),
                 (2.6, "foto plantilla 1", lambda: self._grab("armado_plantilla_1")),
                 (2.6, "foto plantilla 2", lambda: self._grab("armado_plantilla_2")),
                 (3.4, "foto plantilla 3", lambda: self._grab("armado_plantilla_3")),
                 (0.3, "plantilla lista", lambda: w._linea(
                     "PRUEBA ARMADO - AUTOMATICO 1 lista: 30 planos con la musica de la plantilla")),
                 (2.5, "plantilla quieta", None), (0.1, "foto ya", None),      # (la captura se le apunta a la fase de antes)
                 (0.1, "foto plantilla fin", lambda: self._grab("armado_plantilla_fin")),
                 (1.0, "fin", self._terminar)]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar_analisis(self):
        """(2-dic, la persona: «no sé qué está haciendo ni tiene animación de análisis… incoherencia con los tiempos») El
        principio de un armado SIMULADO en la ventana real (sin DaVinci ni el hilo del armado): el análisis revisa 40
        archivos y la IA del detalle (Florence-2 / Qwen3 / X-CLIP) mira 30, con las mismas líneas que escriben
        analizar_material.py y _Detalle. Capturas analisis_*.png y el texto de cada paso en analisis.txt."""
        from PySide6.QtCore import QThread
        w = self.w
        notas = []
        fotos = ["FOTO %03d (FIESTA).JPG" % i for i in range(1, 41)]

        def arrancar():
            w._ir("Inicio")
            antes = QThread.start
            QThread.start = lambda *a, **k: None
            try:
                w._arrancar_vista({"evento": "PRUEBA ANALISIS"}, True, "Prueba del análisis")
            finally:
                QThread.start = antes
            w._linea("Revisando el material")

        def cuenta(k):
            return lambda: w._linea("  %d/40  %s" % (k, fotos[k - 1]))

        def detalle(k):
            que = ("Ve: novia, vestido, ramo" if k <= 18 else "La novia sonríe junto al pastel"
                   if k <= 24 else "Pasa: bailar, abrazar")
            return lambda: w._linea("  IA detalle %d/30  %s: %s" % (k, fotos[k - 1], que))

        def anotar(nombre):
            def f():
                t = getattr(w, "trabajo_qml", None)
                if t is None:
                    return
                r = t.raiz
                act = next((p for p in (r.property("pasos") or []) if p.get("estado") == "activo"), {})
                notas.append("%-14s paso=%s detalle=%r resta=%s pct=%s | total %.0f%% | %s" % (
                    nombre, act.get("clave"), act.get("detalle"), act.get("resta"), act.get("pct"),
                    100 * float(r.property("progreso") or 0), r.property("eta")))
                self._grab("analisis_" + nombre)
            return f

        pasos = [(4.0, "Inicio quieto", None), (1.0, "arranca", arrancar)]
        for k in range(1, 41, 3):
            pasos.append((0.25, "revisa %d" % k, cuenta(k)))
        pasos += [(0.3, "revisa 40", cuenta(40)), (0.6, "foto revisa", anotar("revisa"))]
        pasos.append((0.4, "detalle empieza", lambda: w._linea(
            "La IA mira el detalle de cada toma: 30 archivos (lo que se ve en cada foto y lo que pasa en cada video)")))
        for k in range(1, 31):
            pasos.append((0.35, "detalle %d" % k, detalle(k)))
            if k in (6, 20):
                pasos.append((0.7, "foto detalle %d" % k, anotar("detalle_%d" % k)))
        pasos += [(0.4, "detalle termina", lambda: w._linea("La IA miró el detalle de 30 archivos en 12 s.")),
                  (1.0, "foto fin detalle", anotar("fin_detalle")),
                  (0.4, "fin empieza", lambda: w._linea(
                      "La IA ve de principio a fin 6 tomas: qué pasa exactamente, quién sale…"))]
        # (8-dic) el pase «de principio a fin» de la IA grande, con las mismas líneas que _detalle_con_ia: una buena,
        # una que se recorta (arranque y final malos), una mala entera y una larga con un pedazo al piso
        import json as _json
        tomas_fin = (
            ("Los novios caminan de la mano por el jardín y se miran sonriendo",
             {"c": [[0.4, "bien"], [1.9, "bien"], [3.6, "bien"], [5.4, "bien"], [7.2, "bien"], [8.6, "bien"]],
              "d": 9.0, "a": 0.0, "b": 9.0, "e": 4, "v": "buena", "p": "general", "k": "siguiendo", "f": "sesion"}),
            ("El novio besa a la novia frente a los invitados que aplauden",
             {"c": [[0.4, "barrida"], [1.9, "borrosa"], [4.0, "bien"], [5.5, "bien"], [7.0, "bien"], [8.8, "piso"],
                    [10.1, "piso"]], "d": 10.5, "a": 3.5, "b": 8.5, "e": 5, "v": "recortar", "p": "medio",
              "k": "fija", "f": "ceremonia"}),
            ("La toma es muy borrosa y oscura; no se distingue a nadie",
             {"c": [[0.4, "borrosa"], [1.5, "oscura"], [2.9, "borrosa"], [4.2, "sin_sujeto"], [5.6, "borrosa"],
                    [6.6, "oscura"]], "d": 7.0, "a": 0.0, "b": 0.0, "e": 1, "v": "mala", "p": "general",
              "k": "desordenada", "f": "fiesta"}),
            ("Los invitados bailan en la pista; al final la cámara baja al piso",
             {"c": [[0.4, "bien"], [4.0, "bien"], [8.0, "bien"], [12.0, "espaldas"], [16.0, "bien"], [20.0, "bien"],
                    [24.0, "bien"], [27.0, "piso"], [29.6, "piso"]], "d": 30.0, "a": 0.0, "b": 25.5, "e": 3,
              "v": "recortar", "p": "gran_general", "k": "paneo", "f": "fiesta"}))
        for k, (que, dato) in enumerate(tomas_fin, 1):
            pasos.append((0.5 if k == 1 else 1.3, "fin %d" % k, lambda k=k, que=que, dato=dato: w._linea(
                "  IA fin %d/6  %s: %s | %s" % (k, fotos[k + 3], que, _json.dumps(dato, ensure_ascii=False)))))
            pasos.append((1.5, "foto fin leyendo %d" % k, anotar("fin_leyendo_%d" % k)))
            pasos.append((1.9, "foto fin veredicto %d" % k, anotar("fin_veredicto_%d" % k)))
        pasos += [(1.2, "fin termina", lambda: w._linea(
                      "De principio a fin (Gemma 4 12B): 6 tomas vistas en 48 s (2 de apoyo —B-roll—, 3 arranques o "
                      "finales que no sirven).")),
                  (1.0, "foto fin fin", anotar("fin_fin")),
                  (1.0, "fin", lambda: (open(os.path.join(self.salida, "analisis.txt"), "w", encoding="utf-8").write(
                      "\n".join(notas)), self._terminar()))]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar_reposo(self):
        """(1.9.12) Cada pagina quieta: 2,5 s para que acabe de entrar y 5 s de reposo que es lo que se mide."""
        w = self.w
        pasos = [(6.0, "Inicio reposo", None)]
        # (7-dic, VISTO en el registro de la persona: 9 trabones de 1-3 s con el aviso «El armado quedó a medias»
        # abierto horas) un aviso abierto y quieto sobre el Inicio: lo de abajo no se ve y no debe gastar
        pasos += [(5.0, "abrir aviso", lambda: QTimer.singleShot(0, lambda: w._popup(
                      "Un aviso quieto para medir.", titulo="Prueba de fluidez"))),
                  (2.5, "aviso abierto reposo", None), (5.0, "aviso esperando", None),
                  (14.0, "aviso dormido reposo", None), (5.0, "cerrar aviso", self._cerrar_popup)]   # duerme a los 20 s
        for nombre in ("Tráilers", "Plantillas", "Ajustes"):
            if nombre in w.tabs:
                pasos += [(5.0 if len(pasos) == 1 else 5.0, "a " + nombre, lambda n=nombre: w._ir(n)),
                          (2.5, nombre + " reposo", None)]
        pasos += [(5.0, "maximizar", w.showMaximized), (3.0, "Ajustes max reposo", None),
                  (5.0, "a Inicio max", lambda: w._ir("Inicio")), (2.5, "Inicio max reposo", None),
                  (5.0, "restaurar", w.showNormal), (1.5, "fin", self._terminar)]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _cerrar_cualquiera(self):
        """Cierra el popup que esté abierto (el último botón, como Esc): el de piezas.preguntar o el QML abierto directo
        (la forma «trailer» de _plantillas_barra no deja popup_abierto)."""
        if getattr(self.w, "popup_abierto", None) is not None:
            return self._cerrar_popup()
        q = getattr(self.w, "popup_qml", None)
        if q is not None and q.abierto() and q.botones:
            q.botones[-1].click()

    def _programar_popups(self):
        """(15-dic, mejora 1194) «popups»: abre y cierra TRAILER_MEDIR_VECES veces (5) cada popup: el aviso (Popup.qml),
        «¿Qué plantillas salen?» (Popup.qml forma «trailer»), las canciones y la intro (piezas.Popup, de widgets). En cada
        «abrir …» la línea «qml Popup.qml» dice «1º N ms»: del clic a su primer cuadro; y los congelones de abrir y cerrar."""
        w = self.w
        veces = max(1, int(os.environ.get("TRAILER_MEDIR_VECES") or 5))
        formas = [("aviso", lambda: w._popup("Un aviso corto para medir.", titulo="Prueba de fluidez")),
                  # (25-dic) las escenas de EscenaAviso.qml: la línea que se parte y se une, y la caché que cae
                  ("escena", lambda: w._si("", "Sí, cancelar", "Seguir", "aviso", "¿Cancelar?", escena={"es": "cancela", "parte": 0.6})),
                  ("rearma", lambda: w._si("", "Volver a armar", "Cancelar", titulo="Prueba", escena={"es": "rearma"})),
                  ("version", lambda: w._si("", "Actualizar", "Más tarde", titulo="Prueba", escena={"es": "version"})),
                  ("celular", lambda: w._si("", "Listo", "Cancelar", titulo="Prueba", escena={"es": "celular", "codigo": "trailer-k7m2p9xq4r8t"})),
                  ("libera", lambda: w._si("", "Liberar", "Ahora no", titulo="Prueba", escena={"es": "libera", "de": "C:", "a": "E:", "lleno": 0.9, "parte": 0.3})),
                  # (31-dic) la llave, lo que se baja, la cola y la carpeta
                  ("clave", lambda: w._popup("", titulo="Prueba", escena={"es": "clave", "hace": "activa"})),
                  ("baja", lambda: w._si("", "Bajar", "Ahora no", titulo="Prueba", escena={"es": "baja"})),
                  ("cola", lambda: w._si("", "Vaciar", "Cancelar", titulo="Prueba", escena={"es": "cola", "hace": "vacia", "n": 4})),
                  ("carpeta", lambda: w._si("", "Quitar", "Dejarla", titulo="Prueba", escena={"es": "carpeta", "hace": "saca"})),
                  ("plantillas", w._plantillas_barra),
                  ("canciones", lambda: w._ver_canciones(4)),
                  ("intro", lambda: w._ver_intro(0))]
        solo = [x for x in os.environ.get("TRAILER_MEDIR_SOLO", "").split(",") if x]      # (p. ej. escena,rearma)
        formas = [x for x in formas if not solo or x[0] in solo]
        pasos = [(6.0, "Inicio quieto", None)]
        for nombre, abrir in formas:
            for _ in range(veces):
                pasos += [(1.0, "abrir " + nombre, lambda a=abrir: QTimer.singleShot(0, a)),
                          (1.4, "cerrar " + nombre, self._cerrar_cualquiera)]
        pasos += [(1.5, "fin", self._terminar)]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _anotar(self, texto):
        """Una línea suelta al principio del informe (no es un error: lo que se comprobó)."""
        self.fases.append(("ERROR (no es error) " + texto, time.perf_counter() - self.t0, time.process_time()))

    def _tecla(self, tecla, a=None):
        """Una tecla de verdad (pulsar y soltar) al control con el foco, o a `a`."""
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtWidgets import QApplication
        destino = a or QApplication.focusWidget() or self.w
        for tipo in (QEvent.KeyPress, QEvent.KeyRelease):
            QApplication.sendEvent(destino, QKeyEvent(tipo, tecla, Qt.NoModifier))

    def _programar_teclado(self):
        """(15-dic, mejoras 1152 y 1163) «teclado»: ← → sobre las pestañas cambian de página (Qt lo hace solo en un
        QButtonGroup exclusivo) y Esc en el armado SIMULADO (sin DaVinci ni hilo) abre «¿Cancelar el trabajo?» con
        «Seguir» por defecto; se cierra con Esc (Seguir) y el trabajo sigue. Lo comprobado sale al principio."""
        from PySide6.QtCore import QThread
        w = self.w

        def flecha(tecla):
            b = w.tabs["Inicio"] if tecla == Qt.Key_Right else w.focusWidget()
            if b is not None:
                b.setFocus(Qt.TabFocusReason)
                self._tecla(tecla, b)

        def ver_pagina(que):
            foco = w.focusWidget()
            self._anotar("%s: página %d, foco en %s «%s»" % (que, w.paginas.currentIndex(), type(foco).__name__ if foco
                                                            else "-", foco.text() if hasattr(foco, "text") else ""))

        def armar():
            w._ir("Inicio")
            antes = QThread.start
            QThread.start = lambda *a, **k: None             # el hilo del armado NO corre
            try:
                w._arrancar_vista({"evento": "PRUEBA TECLADO"}, True, "Prueba del teclado")
            finally:
                QThread.start = antes

        def ver_popup(que):
            p = getattr(w, "popup_abierto", None)
            prim = None
            try:
                prim = int(w.popup_qml.raiz.property("primario")) if p is w.popup_qml else getattr(p, "primario", None)
            except Exception:
                pass
            self._anotar("%s: popup %s (primario %s), trabajando %s" % (que, "abierto" if p is not None else "no",
                                                                     prim, w.trabajo is not None))
        pasos = [(6.0, "Inicio quieto", None),
                 (0.5, "flecha derecha", lambda: flecha(Qt.Key_Right)), (1.2, "ver derecha", lambda: ver_pagina("flecha derecha")),
                 (0.3, "flecha izquierda", lambda: flecha(Qt.Key_Left)), (1.2, "ver izquierda", lambda: ver_pagina("flecha izquierda")),
                 (0.5, "armado entra", armar), (2.5, "esc", lambda: self._tecla(Qt.Key_Escape)),
                 (1.2, "ver esc", lambda: ver_popup("Esc en el armado")),
                 (0.3, "esc otra vez", lambda: self._tecla(Qt.Key_Escape)),
                 (1.2, "ver seguir", lambda: ver_popup("Esc otra vez")), (1.0, "fin", self._terminar)]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar_actualizacion(self):
        """(15-dic, mejora 1127) «actualizacion»: con un armado SIMULADO (sin DaVinci ni hilo) llega una versión nueva
        FALSA (actualizaciones.comprobar cambiada: no se baja nada) como en la búsqueda de cada 4 h: el aviso no debe
        salir mientras arma; al terminar el armado, sí (en ≤ 10 s)."""
        from PySide6.QtCore import QThread
        import actualizaciones
        w = self.w

        def armar():
            os.environ["TRAILER_PROBAR_POPUP_ACT"] = "1"
            actualizaciones.comprobar = lambda *a, **k: {"estado": "nueva", "version": "9.9.9", "notas": "Prueba."}
            w._ir("Inicio")
            antes = QThread.start
            QThread.start = lambda *a, **k: None
            try:
                w._arrancar_vista({"evento": "PRUEBA ACTUALIZACION"}, True, "Prueba de la actualización")
            finally:
                QThread.start = antes

        def ver(que):
            def f():
                self._anotar("%s: aviso de versión nueva %s, trabajando %s" % (
                    que, "A LA VISTA" if getattr(w, "popup_abierto", None) is not None else "no",
                    w.trabajo is not None))
            return f

        def terminar_armado():
            w.trabajo = None

        pasos = [(6.0, "Inicio quieto", None), (0.5, "armado entra", armar),
                 (1.5, "busca (cada 4 h)", lambda: w._buscar_actualizacion()), (3.0, "ver armando", ver("armando")),
                 (8.0, "ver armando 2", ver("armando, 11 s después")), (0.2, "termina el armado", terminar_armado),
                 (11.0, "ver terminado", ver("armado terminado hace 11 s")),
                 (0.3, "cerrar aviso", self._cerrar_cualquiera), (1.5, "fin", self._terminar)]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar_ajustes(self):
        """(15-dic, mejoras 1196 y 1103) «ajustes»: la ventana al tamaño mínimo (880 x 580: Ajustes no cabe y se
        desplaza), Ajustes bajada a la mitad, 5 s quieta, datos nuevos (como los que llegan cada 400 ms) y vuelta desde
        el Inicio. Anota dónde quedó el desplazamiento tras cada cosa (no debe moverse), cuántas veces se cambió el alto
        de la página QML (cada cambio rehace su lienzo) y los congelones. NO toca interruptores (encienden la API, el
        aviso al celular...)."""
        from PySide6.QtCore import QEvent as _Ev
        w = self.w
        g0 = w.geometry()
        cuenta = {"alto": 0, "tam": 0}

        def pagina():
            return getattr(w, "paginas_qml", {}).get(3)

        def barra():
            return w.paginas.widget(3).verticalScrollBar()

        class _Tam(QObject):
            def eventFilter(self, o, e):
                if e.type() == _Ev.Resize:
                    cuenta["tam"] += 1
                return False

        def preparar():
            w.showNormal()
            w.setGeometry(g0.x(), g0.y(), 880, 580)

        def a_ajustes():
            w._ir("Ajustes")
            p = pagina()
            if p is not None and not getattr(self, "_tam_ajustes", None):
                self._tam_ajustes = _Tam()
                p.widget.installEventFilter(self._tam_ajustes)
                viejo = p._alto

                def alto():
                    cuenta["alto"] += 1
                    return viejo()
                p._alto = alto

        def bajar():
            b = barra()
            b.setValue(b.maximum() // 2)
            self._valor_ajustes = b.value()
            self._anotar("Ajustes bajada a %d de %d (alto de la página %d)" % (b.value(), b.maximum(),
                                                                            pagina().widget.height()))
            cuenta["alto"] = cuenta["tam"] = 0
            # qué datos cambian solos con la página quieta (cada cambio = d entera al QML, _alto y encajar)
            p = pagina()
            leer, antes, cambiaron = p.leer, {}, collections.Counter()

            def espiar():
                d = leer()
                for k, v in d.items():
                    if k in antes and antes[k] != v:
                        cambiaron[k] += 1
                antes.clear()
                antes.update(d)
                return d
            p.leer = espiar
            vaiven = collections.Counter()
            rango = lambda a_, b_: vaiven.update(["rango %d" % b_])
            alto_qml = lambda: vaiven.update(["implicitHeight"])
            b.rangeChanged.connect(rango)
            p.raiz.implicitHeightChanged.connect(alto_qml)
            quien = []
            for dueno, nombre in ((p, "encajar"), (p, "_repasar"), (w, "_ajustar_angosta"), (w.cielo, "al_cambiar"),
                                  (w, "_escalar_luego")):
                f = getattr(dueno, nombre, None)
                if f is not None:
                    def envuelta(*a_, f=f, n=nombre, **k_):
                        vaiven.update([n])
                        return f(*a_, **k_)
                    setattr(dueno, nombre, envuelta)
                    quien.append((dueno, nombre, f))
            pilas = list((getattr(w, "pilas", None) or {}).values())
            ks = []
            if pilas:
                f0 = pilas[0].encoger

                def encoger(k, f0=f0):
                    ks.append(round(k, 4))
                    return f0(k)
                pilas[0].encoger = encoger
                quien.append((pilas[0], "encoger", f0))
                self._ks_pilas = ks

            def fin_espia():
                p.leer = leer
                b.rangeChanged.disconnect(rango)
                p.raiz.implicitHeightChanged.disconnect(alto_qml)
                for dueno, nombre, f in quien:
                    if dueno is w.cielo:
                        setattr(dueno, nombre, f)
                    else:
                        try:
                            delattr(dueno, nombre)          # vuelve el método de la clase
                        except AttributeError:
                            setattr(dueno, nombre, f)
                self._anotar("datos que cambiaron solos en 5 s: %s; vaivén: %s; pilas de Material encogidas %d veces %s" % (
                    ", ".join("%s x%d" % kv for kv in cambiaron.most_common(8)) or "ninguno",
                    ", ".join("%s x%d" % kv for kv in vaiven.most_common(6)) or "nada", len(ks), ks[-6:]))
            QTimer.singleShot(4900, fin_espia)

        def ver(que):
            def f():
                b = barra()
                self._anotar("%s: desplazamiento %d de %d (%s), alto rehecho %d veces, lienzo %d" % (
                    que, b.value(), b.maximum(), "igual" if b.value() == getattr(self, "_valor_ajustes", -1)
                    else "SE MOVIÓ", cuenta["alto"], cuenta["tam"]))
                cuenta["alto"] = cuenta["tam"] = 0
            return f

        def datos_nuevos():
            p = pagina()
            leer = p.leer
            k = {"n": 0}

            def otro():
                k["n"] += 1
                d = dict(leer())
                d["_prueba"] = k["n"]
                return d
            p.leer = otro
            for i in range(5):
                QTimer.singleShot(i * 450, lambda: p.sincronizar())
            QTimer.singleShot(5 * 450, lambda: setattr(p, "leer", leer))

        pasos = [(6.0, "Inicio quieto", None), (0.5, "achicar", preparar), (2.0, "a Ajustes", a_ajustes),
                 (2.5, "bajar", bajar), (0.2, "Ajustes bajada reposo", None), (5.0, "datos nuevos", ver("5 s quieta")),
                 (0.01, "datos nuevos (llegan)", datos_nuevos), (3.0, "a Inicio", ver("tras datos nuevos")),
                 (0.01, "a Inicio (va)", lambda: w._ir("Inicio")), (2.0, "volver a Ajustes", a_ajustes),
                 (2.0, "Ajustes de vuelta", ver("de vuelta desde el Inicio")),
                 (0.5, "restaurar", lambda: w.setGeometry(g0)), (2.0, "fin", self._terminar)]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar_raton(self):
        """(15-dic, mejora 1006) «raton»: el ratón da vueltas sobre la ventana de 0,5 a 9,5 s (cuando se arman las piezas
        QML del arranque: trabajo, popups y 3 páginas) y luego queda quieto, dentro, hasta los 19 s. Un congelón > 50 ms
        en «moviendo» es una pieza creada con el ratón en marcha (con la mejora 1006 se esperan a «quieto»).
        OJO: mueve el ratón DE VERDAD; al terminar vuelve a donde estaba."""
        import math
        from PySide6.QtGui import QCursor
        antes = QCursor.pos()
        mov = QTimer(self.app)
        mov.setTimerType(Qt.PreciseTimer)
        mov.setInterval(30)
        t_ini = []

        def mover():
            g = self.w.geometry()
            if not t_ini:
                t_ini.append(time.perf_counter())
            a = (time.perf_counter() - t_ini[0]) * 2.2
            QCursor.setPos(int(g.center().x() + g.width() * 0.25 * math.cos(a)),
                           int(g.center().y() + g.height() * 0.2 * math.sin(a)))
        mov.timeout.connect(mover)

        def fin():
            mov.stop()
            QCursor.setPos(antes)
            self._terminar()
        for t, nombre, accion in ((0.5, "moviendo", mov.start), (9.5, "quieto", mov.stop), (19.0, "fin", fin)):
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar_capturas(self):
        """(1.9.12, «no es adaptable a diferentes pantallas») Foto de cada pagina con la ventana del tamaño pedido:
        TRAILER_MEDIR_TAM = «1366x728» (o «inicial»: el que el programa elige solo; «max»: maximizada) y
        TRAILER_MEDIR_ETIQUETA para el nombre. Otra escala de Windows se imita con QT_SCALE_FACTOR. Deja
        cap_<etiqueta>_<pagina>.png (entera) y .jpg (reducida a 1200 de ancho) en la carpeta de fluidez."""
        from PySide6.QtCore import Qt as _Qt
        w = self.w
        tam = os.environ.get("TRAILER_MEDIR_TAM") or "inicial"
        eti = os.environ.get("TRAILER_MEDIR_ETIQUETA") or tam

        def poner():
            if tam == "max":
                w.showMaximized()
            elif tam != "inicial":
                a, h = (int(v) for v in tam.lower().split("x"))
                g = w.screen().availableGeometry()
                w.setGeometry(g.x() + max(0, (g.width() - a) // 2), g.y() + max(0, (g.height() - h) // 2), a, h)

        def foto(pagina):
            g, s = w.geometry(), w.screen()
            pm = w.grab()
            base = os.path.join(self.salida, "cap_%s_%s" % (eti, pagina.replace("á", "a")))
            pm.save(base + ".png")
            pm.scaledToWidth(min(1200, pm.width()), _Qt.SmoothTransformation).save(base + ".jpg", "JPG", 88)
            av = s.availableGeometry()
            if os.environ.get("TRAILER_MEDIR_ANCHOS") == pagina:      # que pieza pide mas ancho del que hay
                from PySide6.QtWidgets import QWidget as _W
                pag = w.paginas.currentWidget()
                dentro = pag.widget() if hasattr(pag, "widget") else pag
                filas = ["ANCHOS %s: pagina %d, dentro %d (pide %d)" % (pagina, pag.width(), dentro.width(),
                                                                         dentro.minimumSizeHint().width())]
                for c in dentro.findChildren(_W):
                    if c.isVisible() and c.minimumSizeHint().width() > 0.3 * pag.width():
                        filas.append("   %s#%s pide %d, mide %d" % (type(c).__name__, c.objectName(),
                                                                     c.minimumSizeHint().width(), c.width()))
                self.fases.append(("ERROR (no es error) " + "  |  ".join(filas[:40]), 0, 0))
            for pq in (getattr(w, "paginas_qml", None) or {}).values():      # ¿la pagina QML mide lo que pide?
                if pq.widget.isVisible():
                    # la pagina QML ENTERA (tambien lo que queda bajo la rueda)
                    pq.widget.grab().save(base + "_entera.jpg", "JPG", 90)
                    self.fases.append(("ERROR (no es error)    qml %s: alto %d, pide %d, escala %.3f, pagina %dx%d" % (
                        pagina, pq.widget.height(), int(pq.raiz.property("implicitHeight")),
                        float(pq.raiz.property("escala")), pq.widget.parentWidget().width(),
                        pq.widget.parentWidget().height()), 0, 0))
            self.fases.append(("ERROR (no es error) %s %s: ventana %dx%d en pantalla util %dx%d, dpr %.2f, ESCALA %.3f, "
                               "cabe %s" % (eti, pagina, g.width(), g.height(), av.width(), av.height(),
                                            w.devicePixelRatioF(), __import__("piezas").ESCALA,
                                            av.contains(w.frameGeometry())), 0, 0))

        pasos = [(4.0, "tamaño", poner)]
        for nombre in ("Inicio", "Tráilers", "Plantillas", "Ajustes"):
            if nombre in w.tabs:
                pasos += [(2.2, "a " + nombre, lambda n=nombre: w._ir(n)), (2.2, "foto " + nombre, lambda n=nombre: foto(n))]
        pasos += [(1.0, "fin", self._terminar)]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar_cuadro(self):
        """(1.9.12) «cuadro»: abre el cuadro «¿Qué plantillas salen?» del Inicio y le saca foto (cap_cuadro_plantillas)."""
        w = self.w

        def foto():
            w.grab().save(os.path.join(self.salida, "cap_cuadro_plantillas.png"))

        def cerrar():
            try:
                w.popup_qml.raiz.cerrar(2)
            except Exception:
                self._cerrar_popup()
        pasos = [(5.0, "abrir cuadro", lambda: QTimer.singleShot(0, w._plantillas_barra)), (2.0, "foto", foto),
                 (0.5, "cerrar", cerrar), (1.5, "fin", self._terminar)]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    def _programar(self):
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "cuadro":
            return self._programar_cuadro()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "capturas":
            return self._programar_capturas()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "inicio":      # solo el Inicio quieto (17 s)
            for t, n, a in ((6.0, "Inicio reposo", None), (16.0, "fin", self._terminar)):
                QTimer.singleShot(int(t * 1000), lambda n=n, a=a: self._fase(n, a))
            return
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "reposo":
            return self._programar_reposo()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "raton":
            return self._programar_raton()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "popups":
            return self._programar_popups()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "actualizacion":
            return self._programar_actualizacion()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "ajustes":
            return self._programar_ajustes()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "teclado":
            return self._programar_teclado()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "musica":
            return self._programar_musica()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "trailers":
            return self._programar_trailers()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "trabajo":
            return self._programar_trabajo()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "analisis":
            return self._programar_analisis()
        if os.environ.get("TRAILER_MEDIR_FLUIDEZ_RECORRIDO") == "armado":
            return self._programar_armado()
        w = self.w
        g0 = w.geometry()
        pasos = [
            (6.0, "Inicio quieto", None),
            (4.0, "a Tráilers", lambda: w._ir("Tráilers")),
            (1.2, "Tráilers quieto", None),
            (3.0, "carrusel 1", lambda: self._estilo(2)),
            (1.0, "carrusel 2", lambda: self._estilo(3)),
            (1.0, "carrusel 3", lambda: self._estilo(1)),
            (1.0, "carrusel 4", lambda: self._estilo(4)),
            (1.5, "popup canciones", lambda: QTimer.singleShot(0, lambda: w._ver_canciones(4))),
            (3.0, "cerrar popup", self._cerrar_popup),
            (1.5, "popup intro", lambda: QTimer.singleShot(0, lambda: w._ver_intro(0))),
            (2.5, "cerrar intro", self._cerrar_popup),
            (1.5, "popup aviso", lambda: QTimer.singleShot(0, lambda: w._popup("Un aviso corto para medir.",
                                                                                titulo="Prueba de fluidez"))),
            (2.0, "cerrar aviso", self._cerrar_popup),
            (1.5, "a Plantillas", lambda: w._ir("Plantillas")),
            (3.0, "a Ajustes", lambda: w._ir("Ajustes")),
            (3.0, "a Inicio", lambda: w._ir("Inicio")),
            (3.0, "redimensionar", lambda: w.setGeometry(g0.x(), g0.y(), int(g0.width() * 0.8), int(g0.height() * 0.85))),
            (1.5, "volver tamaño", lambda: w.setGeometry(g0)),
            (2.0, "maximizar", w.showMaximized),
            (2.0, "restaurar", w.showNormal),
            (2.5, "fin", self._terminar),
        ]
        t = 0.0
        for dur, nombre, accion in pasos:
            t += dur
            self._a_su_hora(int(t * 1000), lambda n=nombre, a=accion: self._fase(n, a))

    # ------------------------------------------------------------------ el informe
    def _terminar(self):
        self.vivo = False
        fin = time.perf_counter() - self.t0
        cpu_fin = time.process_time()
        lineas, datos = [], {"fases": []}
        fases = [f for f in self.fases if not f[0].startswith("ERROR")] + [("_", fin, cpu_fin)]
        self.hijos["_"] = self._cpu_hijos()
        for f in self.fases:
            if f[0].startswith("ERROR"):
                lineas.append(f[0])
        for (n, a, ca), (_, b, cb) in zip(fases, fases[1:]):
            if n == "fin":
                continue
            hs = [h[2] for h in self.huecos if h[1] == n]
            cpu = 100.0 * (cb - ca) / max(b - a, 1e-3)
            q = {}
            for nom, ts in self.cuadros.items():
                t = [x[0] for x in ts if x[1] == n]
                if len(t) > 2:
                    iv = sorted((y - x) * 1000 for x, y in zip(t, t[1:]))
                    # (15-dic, mejora 1198) y el VAIVÉN: la desviación de los intervalos (sin el 5 % más largo, que ya
                    # cuenta el p95). Un p95 de 17 ms no ve el tirón regular de 62,5 c/s en una pantalla de 59,94 Hz
                    base_iv = iv[:max(2, int(len(iv) * 0.95))]
                    media = sum(base_iv) / len(base_iv)
                    sigma = (sum((x - media) ** 2 for x in base_iv) / len(base_iv)) ** 0.5
                    # (15-dic, mejora 1194) y del comienzo de la fase a su primer cuadro: en «abrir …» es clic -> se ve
                    q[nom] = (len(t), round(len(t) / max(b - a, 1e-3)), round(iv[len(iv) // 2], 1),
                              round(iv[int(len(iv) * 0.95)], 1), round(iv[-1], 1), round(sigma, 1),
                              round((t[0] - a) * 1000))
            pil = self.pilas.get(n, collections.Counter()).most_common(4)
            datos["fases"].append({"fase": n, "seg": round(b - a, 2), "huecos": len(hs), "max_ms": max(hs) if hs else 0,
                                   "huecos_50": sum(1 for h in hs if h > 50), "cpu": round(cpu), "qml": q,
                                   "pilas": pil})
            sig = fases[[f[0] for f in fases].index(n) + 1][0]
            cpu_h = 100.0 * max(0.0, self.hijos.get(sig, 0.0) - self.hijos.get(n, 0.0)) / max(b - a, 1e-3)
            datos["fases"][-1]["cpu_ffmpeg"] = round(cpu_h)
            lineas.append("%-18s %4.1fs cpu %3d%% (+ffmpeg %3d%%) | huecos %3d (>50ms %2d) max %6.1f ms%s" % (
                n, b - a, cpu, cpu_h, len(hs), sum(1 for h in hs if h > 50), max(hs) if hs else 0,
                "" if self.foco.get(n, True) else "  [sin foco]"))
            if self.desp.get(n):                         # (mejora 1191) TRAILER_MEDIR_DESPERTARES=1
                total = sum(self.desp[n].values())
                datos["fases"][-1]["despertares"] = round(total / max(b - a, 1e-3), 1)
                datos["fases"][-1]["despertares_quien"] = self.desp[n].most_common(8)
                lineas.append("     despierta %5.1f/s en total" % (total / max(b - a, 1e-3)))
                for quien, k in self.desp[n].most_common(5):
                    lineas.append("     despierta %-40s %5.1f/s" % (quien[:40], k / max(b - a, 1e-3)))
            if self.pinta.get(n):
                datos["fases"][-1]["pinta"] = self.pinta[n].most_common(12)
                for quien, k in self.pinta[n].most_common(8):
                    lineas.append("     pinta %-44s %5.1f/s  %6d px por vez" % (
                        quien[:44], k / max(b - a, 1e-3), self.area[n][quien] // max(1, k)))
            for nom, (c, fps, p50, p95, mx, sigma, primero) in sorted(q.items()):
                lineas.append("     qml %-16s %4d cuadros %3d/s  intervalo p50 %5.1f p95 %5.1f max %6.1f ms  vaivén %4.1f"
                              "  1º %4d ms" % (nom, c, fps, p50, p95, mx, sigma, primero))
            for quien, k in getattr(self, "pulido", {}).get(n, collections.Counter()).most_common(6):
                lineas.append("     pulido x%-4d %s" % (k, quien[:220]))
            for pila, k in pil[:3]:
                lineas.append("     pila x%-3d %s" % (k, pila[:260]))
        if self.grandes:                                    # (1.9.0) cada congelon grande y lo que lo hizo
            lineas.append("")
            lineas.append("CONGELONES > 50 ms (cuando, fase, cuanto, que hacia el hilo de la ventana):")
        for t, fase, ms, latido in self.grandes:
            lineas.append("  %6.2f s  %-16s %6.1f ms" % (t, fase, ms))
            for pila, k in self.por_hueco.get(latido, collections.Counter()).most_common(3):
                lineas.append("        x%-3d %s" % (k, pila[:300]))
        if self.largos:                                     # (4-dic) los cuadros QML que pasaron de 30 ms, con nombre
            lineas.append("")
            lineas.append("CUADROS LARGOS > 30 ms (cuando, fase, pieza QML, el cuadro entero = pulir y crear + pintar):")
            for t, fase, pieza, ms, antes in self.largos[:40]:
                lineas.append("  %6.2f s  %-16s %-18s %6.1f ms = %5.1f + %5.1f" % (t, fase[:16], pieza[:18], ms, antes, ms - antes))
        datos["largos"] = self.largos
        datos["huecos"] = self.huecos
        datos["grandes"] = [(t, f, ms, self.por_hueco.get(lt, collections.Counter()).most_common(3))
                            for t, f, ms, lt in self.grandes]
        with open(os.path.join(self.salida, "fluidez.json"), "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
        with open(os.path.join(self.salida, "fluidez.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lineas) + "\n")
        # (5-dic) «armado» y «analisis» dejan un trabajo simulado en marcha: al cerrar, la ventana pregunta («el armado
        # se detiene donde va») y la medición se quedaba abierta para siempre. El informe ya está escrito: se sale.
        # (8-dic) el reloj se pone ANTES de quit(): en «armado» la pregunta se abría dentro de quit() y no volvía
        threading.Timer(1.5, lambda: os._exit(0)).start()      # (un QTimer no llega: la pregunta abre su propio bucle)
        self.app.quit()


def main():
    """Abre la ventana con este medidor (datos aparte, con el estado de PROGRAMA/datos) y muestra el informe."""
    try:                                          # (15-dic) una consola cp1252 no tumba el informe por un «→»
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    import shutil
    import subprocess
    aqui = os.path.dirname(os.path.abspath(__file__))
    programa = os.path.dirname(aqui)
    sys.path.insert(0, os.path.join(programa, "nucleo"))
    import rutas
    base = os.path.join(rutas.DATOS, "fluidez")
    datos = os.path.join(base, "datos")
    shutil.rmtree(datos, ignore_errors=True)
    os.makedirs(os.path.join(datos, "analisis"), exist_ok=True)
    if os.path.exists(rutas.ESTADO):
        shutil.copy2(rutas.ESTADO, os.path.join(datos, "analisis"))
    try:                                         # (1.9.6) las plantillas (solo su info y portada: sin videos)
        for n in os.listdir(os.path.join(rutas.DATOS, "plantillas_ref")):
            o = os.path.join(rutas.DATOS, "plantillas_ref", n)
            os.makedirs(os.path.join(datos, "plantillas_ref", n), exist_ok=True)
            for f in ("info.json", "portada.jpg"):
                if os.path.exists(os.path.join(o, f)):
                    shutil.copy2(os.path.join(o, f), os.path.join(datos, "plantillas_ref", n, f))
    except OSError:
        pass
    env = dict(os.environ, TRAILER_DATOS=datos, TRAILER_MEDIR_FLUIDEZ=base, TRAILER_VISION_MODELO="ninguno",
               TRAILER_MEDIR_FLUIDEZ_RECORRIDO=(sys.argv[1] if len(sys.argv) > 1 else "recorrido"),
               # (15-dic, VISTO) con los datos aparte el programa empezaba a bajar sus IA (20 GB) a fluidez/datos/ia y
               # dejaba abierto el aviso «Bajando las IA» toda la medición: lo medido llevaba ese popup encima
               TRAILER_IA_DESCARGA=os.environ.get("TRAILER_IA_DESCARGA", "0"),
               # (15-dic, VISTO en una prueba: con material soltado y ya analizado, la Sala abrió DaVinci ESCONDIDO
               # —motor.abrir_davinci_escondido— y quedó abierto al cerrar la ventana de la prueba) medir nunca abre DaVinci
               TRAILER_ADELANTAR_DAVINCI=os.environ.get("TRAILER_ADELANTAR_DAVINCI", "0"),
               TRAILER_DAVINCI_SIN_VENTANA=os.environ.get("TRAILER_DAVINCI_SIN_VENTANA", "0"),
               PYTHONIOENCODING="utf-8")
    # (15-dic, VISTO) si la ventana se cerraba sin informe, se mostraba el de la medición ANTERIOR como si fuera este
    for viejo in ("fluidez.txt", "fluidez.json"):
        try:
            os.remove(os.path.join(base, viejo))
        except OSError:
            pass
    r = subprocess.run([sys.executable, os.path.join(programa, "interfaz", "trailer_xv.py")], env=env)
    if not os.path.isfile(os.path.join(base, "fluidez.txt")):
        print("SIN INFORME: la ventana se cerró antes de terminar (código %s); mira %s" % (
            r.returncode, os.path.join(datos, "registro", "registro.log")))
        return 2
    with open(os.path.join(base, "fluidez.txt"), encoding="utf-8") as f:
        print(f.read())
    try:
        # solo se compara con mediciones hechas igual («recorrido+quieto» no es «recorrido»)
        etiqueta = env["TRAILER_MEDIR_FLUIDEZ_RECORRIDO"] + "".join(
            "+" + n for n, v in (("quieto", "TRAILER_QUIETO"), ("pinta", "TRAILER_MEDIR_PINTA"),
                                 ("despertares", "TRAILER_MEDIR_DESPERTARES"), ("con_ia", "TRAILER_IA_DESCARGA"))
            if env.get(v) == "1")
        historia(os.path.join(base, "fluidez.json"), etiqueta, programa)
    except Exception as ex:                      # la historia nunca tumba la medición
        print("HISTORIA: no se pudo guardar (%s)" % ex)
    return veredicto(os.path.join(base, "fluidez.json"))


# (15-dic, mejora 1197) Cada medición deja su resumen en DATOS/fluidez/historia.csv (fecha, versión, recorrido, fase,
# pieza, p95, cuadros, hueco máximo, CPU) y avisa si una pieza QML va más lenta que en la medición anterior del mismo
# recorrido: p95 más de un 15 % (y 2 ms) peor. No cambia el veredicto: es para ver la tendencia entre versiones.
HISTORIA_SUBE = 0.15


def historia(ruta_json, recorrido, programa):
    import csv
    with open(ruta_json, encoding="utf-8") as f:
        datos = json.load(f)
    try:
        with open(os.path.join(programa, "config", "version.txt"), encoding="utf-8") as f:
            version = f.read().strip()
    except OSError:
        version = "?"
    ruta = os.path.join(os.path.dirname(ruta_json), "historia.csv")
    campos = ["fecha", "version", "recorrido", "fase", "pieza", "p95_ms", "cuadros", "hueco_max_ms", "cpu"]
    antes = []
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8", newline="") as f:
            antes = [r for r in csv.DictReader(f, delimiter=";") if r.get("recorrido") == recorrido]
    fecha = time.strftime("%Y-%m-%d %H:%M")
    filas = []
    for fa in datos.get("fases") or []:
        fase = str(fa.get("fase") or "")
        filas.append({"fecha": fecha, "version": version, "recorrido": recorrido, "fase": fase, "pieza": "(ventana)",
                      "p95_ms": "", "cuadros": "", "hueco_max_ms": fa.get("max_ms") or 0, "cpu": fa.get("cpu", "")})
        for pieza, v in (fa.get("qml") or {}).items():
            if len(v) >= 4:
                filas.append({"fecha": fecha, "version": version, "recorrido": recorrido, "fase": fase, "pieza": pieza,
                              "p95_ms": v[3], "cuadros": v[0], "hueco_max_ms": "", "cpu": ""})
    nuevo = not os.path.exists(ruta)
    with open(ruta, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos, delimiter=";")
        if nuevo:
            w.writeheader()
        w.writerows(filas)
    if not antes:
        print("HISTORIA: primera medición de «%s» guardada en %s" % (recorrido, ruta))
        return
    ultima = antes[-1]["fecha"]
    previa = {(r["fase"], r["pieza"]): r for r in antes if r["fecha"] == ultima and r["p95_ms"]}
    peores = []
    for r in filas:
        p = previa.get((r["fase"], r["pieza"]))
        if not p or r["p95_ms"] == "" or int(r["cuadros"] or 0) < 30 or any(x in r["fase"] for x in _FASES_LIBRES):
            continue
        viejo, ahora = float(p["p95_ms"]), float(r["p95_ms"])
        if ahora > viejo * (1 + HISTORIA_SUBE) and ahora - viejo >= 2.0:
            peores.append("%s · %s p95 %.1f → %.1f ms" % (r["fase"], r["pieza"], viejo, ahora))
    print("HISTORIA: comparada con la medición del %s (versión %s)%s" % (
        ultima, antes[-1]["version"], ": %d pieza(s) más lentas" % len(peores) if peores else ": nada más lento"))
    for x in peores:
        print("  - " + x)


# (8-dic, mejora 97) La medición también juzga: sale con código 1 si alguna pieza QML pasa de P95_MAX_MS en su p95 o
# hay congelones de más de CONGELON_MAX_MS en el hilo de la ventana (para correrla antes de compilar). Las fases
# «entra» (crear una página) y las de arranque se cuentan aparte: ahí un cuadro largo es esperable.
# 20 y no 17: QML va a 62,5 c/s (16 ms) y un p95 de 17,1-17,6 es el vaivén de un cuadro, no un tirón (MEDIDO 8-dic:
# así salía en casi todas las fases buenas); lo malo de verdad salta a 33 ms o más (un cuadro perdido)
P95_MAX_MS = float(os.environ.get("TRAILER_P95_MAX", "20"))
CONGELON_MAX_MS = float(os.environ.get("TRAILER_CONGELON_MAX", "120"))
# «foto …»: ahí el MEDIDOR hace grab() de la ventana entera en el hilo de la ventana (215-330 ms MEDIDO 8-dic): es la
# medición, no el programa (la persona nunca lo ve)
_FASES_LIBRES = ("arranque", "abrir", "entra", "inicio", "foto")
# piezas que van a menos cuadros A PROPÓSITO: el mosaico del Inicio, 30 c/s (intervalo normal 33 ms)
_LIMITE_PIEZA = {"Nebulosa.qml": 40.0}
# (17-dic) fases QUIETAS a propósito («render quieto (entre avisos)», «… quieto»): la página pinta solo a saltos (el REC
# parpadea como una cámara) y el intervalo entre esos cuadros (~650 ms) no es un tirón: ahí cuenta cuántos cuadros
# pide, no su p95 (el congelón sí se juzga). Antes salía «NO PASA … p95 649 ms» con todo bien
_FASES_QUIETAS = ("quieto",)


def veredicto(ruta_json):
    try:
        with open(ruta_json, encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError):
        print("VEREDICTO: sin informe (fluidez.json no se escribió)")
        return 2
    malos = []
    for fa in datos.get("fases") or []:
        n = str(fa.get("fase") or "")
        if any(x in n for x in _FASES_LIBRES):
            continue
        for pieza, v in (fa.get("qml") or {}).items():
            if any(x in n for x in _FASES_QUIETAS):
                continue
            if len(v) >= 4 and v[0] >= 30 and v[3] > _LIMITE_PIEZA.get(pieza, P95_MAX_MS):
                malos.append("%s · %s p95 %.1f ms" % (n, pieza, v[3]))
        # (8-dic) el congelón que hizo el propio medidor al sacar su foto (grab() en la pila) no cuenta
        if (fa.get("max_ms") or 0) > CONGELON_MAX_MS and not any("_grab" in str(p) for p in fa.get("pilas") or []):
            malos.append("%s · congelón de %.0f ms" % (n, fa["max_ms"]))
    if malos:
        print("VEREDICTO: NO PASA (p95 > %.0f ms o congelón > %.0f ms)" % (P95_MAX_MS, CONGELON_MAX_MS))
        for m in malos:
            print("  - " + m)
        return 1
    print("VEREDICTO: PASA (p95 <= %.0f ms en todas las piezas)" % P95_MAX_MS)
    return 0


def _solo_veredicto():
    """`medir_fluidez.py veredicto`: juzga la última medición sin repetirla."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
    import rutas
    return veredicto(os.path.join(rutas.DATOS, "fluidez", "fluidez.json"))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "veredicto":
        sys.exit(_solo_veredicto())
    sys.exit(main() or 0)

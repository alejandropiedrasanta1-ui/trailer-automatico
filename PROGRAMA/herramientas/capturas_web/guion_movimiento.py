# -*- coding: utf-8 -*-
"""guion_movimiento.py - (24-dic, la persona: «mejora las animaciones») El MOVIMIENTO de la ventana REAL, cuadro a cuadro:
una foto sola no enseña si algo entra de golpe, tarde o a tirones. Abre el programa con datos aparte (sin DaVinci), hace
cada gesto (abrir, cambiar de página, un aviso que abre y cierra, arrastrar y soltar un evento) y mientras tanto
fotografía la ventana tan seguido como puede (~15-20 por segundo; las animaciones van por tiempo: cada foto es lo que
había en ese milisegundo). Deja una hoja por gesto, mov_<gesto>.jpg, con los milisegundos de cada cuadro.

  python PROGRAMA/herramientas/capturas_web/capturar.py movimiento
  CAP_GESTOS=popup_abre,popup_cierra   solo esos   ·   CAP_ANCHO=1500 (la ventana)
  CAP_TRAMO=450-1100   solo esos milisegundos de cada gesto, todos sus cuadros   ·   CAP_MATERIAL_FIJO=<carpeta> guarda ahí
  el material de prueba y no lo hace cada vez   ·   CAP_CUADROS=1 deja además cada foto suelta en cuadros/<gesto>/<ms>.jpg
  CAP_PLANTILLAS=1 con las plantillas de la persona (llevan portadas de terceros: esas hojas no salen de aquí)   ·
  CAP_QUIETO=1 con «menos movimiento»   ·   CAP_PANTALLA=1 a la vista (si no, la ventana va transparente y sin recibir el ratón)
"""
import os
import time

from PySide6.QtCore import QTimer, QMimeData, QUrl, Qt, QPointF, QRect
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QImage, QPainter, QColor, QFont
from PySide6.QtWidgets import QApplication

CARPETA = os.environ.get("CAP_MATERIAL", "")
TRAMO = [int(x) for x in os.environ.get("CAP_TRAMO", "").split("-") if x.isdigit()]
ANCHO_CUADRO = int(os.environ.get("CAP_CUADRO", "700"))     # de cada foto en la hoja
COLUMNAS = int(os.environ.get("CAP_COLUMNAS", "4"))
TOPE = int(os.environ.get("CAP_TOPE", "24"))               # fotos por hoja: todas las del primer medio segundo y luego salteadas


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        # en los 9 primeros segundos la página de antes no se funde (_foto_pagina): aquí, como con el programa ya abierto
        import sys
        for m in ("trailer_xv", "__main__"):
            if hasattr(sys.modules.get(m), "_T_ARRANQUE"):
                sys.modules[m]._T_ARRANQUE -= 30.0
        ancho = int(os.environ.get("CAP_ANCHO", "1500"))
        # transparente, sin foco y sin recibir el ratón (capturar.LANZAR; VISTO: abierta encima, la persona le pulsó una pestaña)
        w.setAttribute(Qt.WA_ShowWithoutActivating, True)
        w.showNormal()
        w.resize(ancho, round(ancho / 1.4418))
        self.fotos, self.t0, self.hasta, self.nombre = [], 0.0, 0.0, ""
        self.reloj = QTimer(w, interval=0)
        self.reloj.timeout.connect(self._foto)
        self.mime = None
        gestos = [
            # (nombre, cuánto se graba en ms, lo que se hace, espera en ms antes del siguiente)
            ("abre", 2600, None, 2600),
            ("a_horizontal", 1100, lambda: w.tabs["Tráilers"].click(), 1500),
            ("a_vertical", 1100, lambda: w.tabs["Plantillas"].click(), 1500),
            ("a_ajustes", 1100, lambda: w.tabs["Ajustes"].click(), 1500),
            ("a_inicio", 1100, lambda: w.tabs["Inicio"].click(), 1500),
            ("otra_vez_a_horizontal", 1100, lambda: w.tabs["Tráilers"].click(), 1500),      # (la primera arma la página)
            ("otra_vez_a_inicio", 1100, lambda: w.tabs["Inicio"].click(), 1500),
            ("popup_abre", 900, lambda: QTimer.singleShot(0, lambda: w._popup(
                "Listo: el material quedó analizado.\n\nYa puedes armar cuando quieras.")), 900),
            ("popup_cierra", 700, self.cerrar, 500),
            ("pregunta_abre", 900, lambda: QTimer.singleShot(0, lambda: w._si(
                "¿Rearmar el evento?\n\nEste evento ya está armado: se rehacen sus videos.", si="Rearmar", no="Cancelar")), 900),
            ("pregunta_cierra", 700, self.cerrar, 500),
            ("arrastra", 700, self.arrastrar, 300),
            ("se_va", 400, self.salir, 300),                 # se fue sin soltar
            ("arrastra_otra", 300, self.arrastrar, 500),
            ("suelta", 2400, self.soltar, 2500),
            ("empieza", 1900, self.empezar, 900),            # la página del armado, con un trabajo de mentira
            ("termina", 300, self.terminar, 4500),
            ("vuelve", 1300, self.volver, 700),
            ("sala_a_horizontal", 1100, lambda: w.tabs["Tráilers"].click(), 1500),
            ("sala_a_inicio", 1300, lambda: w.tabs["Inicio"].click(), 1500),
        ]
        solo = [s for s in os.environ.get("CAP_GESTOS", "").split(",") if s]
        # (29-dic, mejora 3280) poner algo en uso; solo si se piden por su nombre, y con CAP_PLANTILLAS=1 para que haya qué poner
        if "empezar_luz" in solo:
            gestos += [("empezar_luz", 0, self.soltar, 450), ("empezar_luz", 2600, None, 300)]
        for g, que in (("isla_h", "horizontal"), ("isla_v", "vertical")):
            if g in solo:
                gestos += [(g, 0, lambda: w._poner_estilo("isla"), 1800), (g, 0, lambda q=que: self.en_isla(q), 3500), (g, 0, lambda q=que: self.en_isla(q, False), 1500),
                           (g, 1500, lambda q=que: self.en_isla(q, True), 500)]
        for g, tab, pag, antes, hacer in (
                ("pasa_h", "Tráilers", None, "", "mover(1)"), ("usa_h", "Tráilers", None, "if (dato(focoVivo).usada) usar(focoVivo)", "usar(focoVivo)"),
                ("usa_v", "Plantillas", 5, "QUITAR", "MARCAR"), ("ajuste", "Ajustes", None, "", "AJUSTE")):
            if g in solo:
                gestos += [(g, 0, lambda t=tab: w.tabs[t].click(), 2600), (g, 0, lambda a=antes: self.en_pagina(a), 1500),
                           (g, 1500, lambda h=hacer: self.en_pagina(h), 500)]
        self.gestos = [g for g in gestos if not solo or g[0] in solo or (g[0] == "abre" and "abre" in solo)]
        if solo and "abre" not in solo:              # que las páginas en QML y las primeras fotos ya estén hechas
            self.gestos.insert(0, ("_espera", 0, None, 7000))
        self.k = 0
        QTimer.singleShot(0, self.siguiente)

    # ---------------------------------------------------------------- los gestos
    def cerrar(self):
        w = self.w
        p = getattr(w, "popup_abierto", None)
        if p is not None:
            try:
                p.botones[-1].click()
                return
            except Exception:
                pass
        q = getattr(w, "popup_qml", None)
        if q is not None and q.abierto() and q.botones:
            q.botones[-1].click()

    def arrastrar(self):
        self.mime = QMimeData()
        self.mime.setUrls([QUrl.fromLocalFile(CARPETA)])
        self.pos = self.w.rect().center()
        QApplication.sendEvent(self.w, QDragEnterEvent(self.pos, Qt.CopyAction, self.mime, Qt.LeftButton, Qt.NoModifier))

    def empezar(self):
        """Como medir_fluidez («trabajo entra»): la ventana cree que renderiza dos videos; ningún hilo corre."""
        from PySide6.QtCore import QThread
        w = self.w
        w._abrir_videos = lambda: None
        self.tls = ["TRAILER XV - 1min", "TRAILER XV - 3min"]
        antes = QThread.start
        QThread.start = lambda *a, **k: None
        try:
            w._arrancar_vista({"evento": "MIS XV", "videos": ["1min", "3min"]}, True, "Prueba", funcion=lambda *a, **k: None)
        finally:
            QThread.start = antes

    def en_pagina(self, que):
        """Hace `que` (QML) en la página que se ve; QUITAR, MARCAR y AJUSTE, pulsando la pieza de verdad."""
        from PySide6.QtQml import QQmlExpression, qmlContext
        from guion_vertical import buscar
        pag = next((p for p in self.w.paginas_qml.values() if p.widget.isVisible()), None)
        if pag is None or not que:
            return
        r = pag.raiz
        if que in ("QUITAR", "MARCAR"):
            b = buscar(r, "botonUsar")
            if b is not None and (que == "MARCAR" or b.property("texto") == "En uso"):
                b.clic.emit()
            return
        if que == "AJUSTE":
            from PySide6.QtTest import QTest
            from PySide6.QtCore import QPoint
            pila = [r]
            while pila:                          # la primera tarjeta apagada
                it = pila.pop(0)
                pila.extend(it.childItems())
                if it.property("encendida") is False and it.property("fija") is False and it.isVisible():
                    p = it.mapToScene(QPointF(it.width() * 0.4, it.height() * 0.4))
                    QTest.mouseClick(pag.widget, Qt.LeftButton, Qt.NoModifier, QPoint(round(p.x()), round(p.y())))
                    return
            print("no hay ninguna apagada", flush=True)
            return
        e = QQmlExpression(qmlContext(r), r, que)
        e.evaluate()
        if e.hasError():
            print("QML:", e.error().toString(), flush=True)

    def en_isla(self, cual, usar=None):
        """Isla: va a la página; con usar=False quita la que se mira y con True la pone, como sus botones."""
        from PySide6.QtQml import QQmlExpression, qmlContext
        isla = self.w.isla
        if usar is None:
            return isla._haz("ir", {"horizontal": "Tráilers", "vertical": "Plantillas"}[cual])
        pag = {"horizontal": "ho", "vertical": "ve"}[cual]
        e = QQmlExpression(qmlContext(isla.raiz), isla.raiz, ("%s.usa()" if usar else "if (%s.enUso) %s.usa()").replace("%s", pag))
        e.evaluate()
        if e.hasError():
            print("QML:", e.error().toString(), flush=True)

    def terminar(self):
        w, c = self.w, os.path.join(self.salida, "VIDEO TERMINADO")
        os.makedirs(c, exist_ok=True)
        rs = [os.path.join(c, "%s.mov" % t) for t in self.tls]
        for r in rs:
            with open(r, "wb") as f:
                f.write(b"\0" * 1024)
        w._fin({"evento": "MIS XV", "videos": [(t, True, r) for t, r in zip(self.tls, rs)], "carpeta": c, "avisos": []})
        w._liberar()

    def volver(self):
        self.w.trabajo_qml.raiz.volverAlInicio()

    def salir(self):
        from PySide6.QtGui import QDragLeaveEvent
        QApplication.sendEvent(self.w, QDragLeaveEvent())

    def soltar(self):
        if self.mime is None:
            self.arrastrar()
        QApplication.sendEvent(self.w, QDropEvent(QPointF(self.pos), Qt.CopyAction, self.mime, Qt.LeftButton, Qt.NoModifier))

    # ---------------------------------------------------------------- grabar
    def siguiente(self):
        if self.k >= len(self.gestos):
            print("movimiento: listo", flush=True)
            os._exit(0)
        nombre, dura, hacer, espera = self.gestos[self.k]
        self.k += 1
        self._sigue_en = espera
        if not dura:
            if hacer is not None:
                hacer()
            QTimer.singleShot(espera, self.siguiente)
            return
        self.nombre, self.fotos = nombre, []
        self._foto(antes=True)                        # el cuadro de ANTES del gesto
        self.t0 = time.perf_counter()
        self.hasta = self.t0 + dura / 1000.0
        if hacer is not None:
            try:
                hacer()
            except Exception as ex:
                print("gesto", nombre, "falló:", ex, flush=True)
        self.reloj.start()

    def _foto(self, antes=False):
        a = time.perf_counter()
        if not antes and a >= self.hasta:
            self.reloj.stop()
            self._hoja()
            QTimer.singleShot(max(0, self._sigue_en - 0), self.siguiente)
            return
        im = self.w.grab().toImage().scaledToWidth(ANCHO_CUADRO, Qt.SmoothTransformation)
        im.setDevicePixelRatio(1.0)                   # la foto trae la escala de la pantalla: en la hoja salía a medias
        self.fotos.append((-1 if antes else round((a - self.t0) * 1000), im))

    def _hoja(self):
        fotos = self.fotos
        if os.environ.get("CAP_CUADROS") == "1":       # cada foto suelta, con su milisegundo (para hacer un video)
            d = os.path.join(self.salida, "cuadros", self.nombre)
            os.makedirs(d, exist_ok=True)
            for ms, im in fotos:
                im.save(os.path.join(d, "%05d.jpg" % max(0, ms + 1)), "JPG", 90)
        if len(TRAMO) == 2:
            fotos = [f for f in fotos if TRAMO[0] <= f[0] <= TRAMO[1]] or fotos
            paso = max(1, -(-len(fotos) // TOPE))
            fotos = fotos[::paso]
        elif len(fotos) > TOPE:                          # el arranque entero y el resto salteado
            cerca = [f for f in fotos if f[0] <= 520]
            lejos = [f for f in fotos if f[0] > 520]
            cabe = max(1, TOPE - len(cerca))
            paso = max(1, -(-len(lejos) // cabe))
            fotos = cerca + lejos[::paso]
        if not fotos:
            return
        an, al = fotos[0][1].width(), fotos[0][1].height()
        filas = -(-len(fotos) // COLUMNAS)
        hoja = QImage(COLUMNAS * (an + 6) + 6, filas * (al + 6) + 6, QImage.Format_RGB32)
        hoja.fill(QColor("#101214"))
        p = QPainter(hoja)
        f = QFont("Segoe UI")
        f.setPixelSize(22)
        f.setBold(True)
        p.setFont(f)
        for i, (ms, im) in enumerate(fotos):
            x, y = 6 + (i % COLUMNAS) * (an + 6), 6 + (i // COLUMNAS) * (al + 6)
            p.drawImage(x, y, im)
            t = "antes" if ms < 0 else "%d ms" % ms
            p.fillRect(QRect(x, y, 14 + 13 * len(t), 30), QColor(0, 0, 0, 190))
            p.setPen(QColor("#FFD479"))
            p.drawText(x + 7, y + 23, t)
        p.end()
        hoja.save(os.path.join(self.salida, "mov_" + self.nombre + ".jpg"), "JPG", 88)
        tiempos = [ms for ms, _ in self.fotos if ms >= 0]
        saltos = [b - a for a, b in zip(tiempos, tiempos[1:])]
        print("movimiento %-18s %2d fotos · una cada %3.0f ms (máx %3.0f)"
              % (self.nombre, len(self.fotos), (sum(saltos) / len(saltos)) if saltos else 0, max(saltos) if saltos else 0),
              flush=True)

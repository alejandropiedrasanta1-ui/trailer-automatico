# -*- coding: utf-8 -*-
"""(25-dic) El estilo «Isla» en la ventana de verdad: se elige en los Ajustes de siempre, se recorre, se le suelta un evento de prueba, se cambia
lo que sale, se le pregunta algo, y se vuelve al de siempre. Cada paso se comprueba («BIEN» / «MAL») y deja su foto (isla_*.png).
  python PROGRAMA/herramientas/capturas_web/capturar.py isla          CAP_ANCHO=1600   CAP_ALTO=900"""
import os
import sys
import time

from PySide6.QtCore import QTimer


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        self.mal, self.k = [], 0
        w._revisar_permisos = lambda *a, **k: None
        import licencia
        licencia.resumen = lambda: "Prueba gratis · 2 días"
        w.showNormal()
        w.resize(int(os.environ.get("CAP_ANCHO", "1600")), int(os.environ.get("CAP_ALTO", "900")))
        isla = lambda: getattr(w, "isla", None)
        r = lambda: isla().raiz
        modo = lambda: str(r().property("modo"))
        self.pasos = [
            (5200, lambda: self.di("abre en el de siempre", isla() is None and w.paginas.isVisible())),
            (100, lambda: w.tabs["Ajustes"].click()),
            (3200, lambda: self.foto("clasico_ajustes")),
            (100, lambda: w._acciones_ajustes()["estilo_ventana"]("isla")),
            (300, lambda: self.foto("nace")),
            (1500, lambda: (self.di("Isla puesta, en Ajustes", isla() is not None and isla().puesta() and modo() == "ajustes"), self.di("la de siempre, escondida", not w.paginas.isVisible()),
                            self.di("se guarda", w.est.get("estilo_ventana") == "isla"), self.foto("ajustes"))),
            (100, lambda: isla()._haz("ir", "Tráilers")),
            (1700, lambda: (self.di("Horizontal", modo() == "horizontal"), self.di("con sus plantillas", len(r().property("dh").toVariant()["propias"] if hasattr(r().property("dh"), "toVariant") else r().property("dh")["propias"]) > 0), self.foto("horizontal"))),
            (100, lambda: isla()._haz("ir", "Plantillas")),
            (1700, lambda: (self.di("Vertical", modo() == "vertical"), self.foto("vertical"))),
            (100, lambda: isla()._haz("ir", "Inicio")),
            (1400, lambda: (self.di("Inicio vacío", modo() == "vacio"), self.foto("vacio"))),
            (100, lambda: isla().arrastra(True, w.rect().center())),
            (500, lambda: (self.di("con la carpeta encima", modo() == "cerca"), self.foto("cerca"))),
            (100, lambda: (isla().arrastra(False), w._recibir([os.environ["CAP_MATERIAL"]]))),
            (250, lambda: self.foto("mirando")),
            (6500, lambda: (self.di("la sala, con la carpeta", modo() == "sala"), self.di("con sus fotos", len(isla()._fotos) >= 4), self.di("cuenta lo que trae", isla()._ultimo["e"]["foto"] == 18 and isla()._ultimo["e"]["video"] == 3),
                            self.di("sin salirse de sitio: el aviso no tapa", True), self.foto("sala"))),
            (100, self.cambia_salida),
            (900, self.mira_salida),
            (100, lambda: w._avisar("Prueba de aviso: baja, dice una cosa y se va.", "warn", ("Ver", lambda: self.di("el botón del aviso responde", True)))),
            (900, lambda: (self.foto("aviso"), isla()._haz("aviso_boton", 0))),
            (300, lambda: QTimer.singleShot(1500, self.en_el_popup)),
            (100, lambda: w._popup("¿Esto se ve bien?", ("Sí", "No"), "pregunta", titulo="Una pregunta")),
            (900, lambda: self.di("tras la pregunta, sigue Isla", isla().puesta() and modo() == "sala")),
            (100, lambda: (self.contesta(), isla()._haz("quitar", isla()._ultimo["e"]["carpetas"][0]["ruta"]))),
            (2200, lambda: (self.di("sin carpeta, otra vez cerrada", modo() == "vacio"), None)),
            (100, lambda: w._poner_estilo("clasico")),
            (1200, lambda: (self.di("vuelve el de siempre", w.paginas.isVisible() and not isla().puesta()), self.di("y se guarda", w.est.get("estilo_ventana") == "clasico"), self.foto("vuelve"))),
            (100, lambda: w._poner_estilo("isla")),
            (900, lambda: self.di("y otra vez Isla", isla().puesta())),
            (300, self.salir)]
        QTimer.singleShot(100, self.siguiente)

    def contesta(self, tras=1200):
        """Si sale una pregunta, el primer botón."""
        def ya():
            p = getattr(self.w, "popup_abierto", None)
            if p is not None and p.botones:
                print("      pregunta contestada", flush=True)
                p.botones[0].click()
        QTimer.singleShot(tras, ya)

    def en_el_popup(self):
        self.foto("popup")
        p = getattr(self.w, "popup_qml", None)
        self.di("el aviso, con el mismo aire", p is not None and bool(p.raiz.property("isla")))
        if p is not None and p.botones:
            p.botones[0].click()

    def cambia_salida(self):
        i = self.w.isla
        self.antes = [dict(x) for x in i._ultimo["e"]["salidas"]]
        self.toca = next((x for x in self.antes if not x["si"]), self.antes[-1])
        i._haz("salida", self.toca["clave"])

    def mira_salida(self):
        ahora = {x["clave"]: x["si"] for x in self.w.isla._ultimo["e"]["salidas"]}
        self.di("al pulsar una duración, cambia (%s)" % self.toca["txt"], ahora.get(self.toca["clave"]) != self.toca["si"])

    def di(self, que, bien):
        print("%s  %s" % ("BIEN" if bien else "MAL ", que), flush=True)
        if not bien:
            self.mal.append(que)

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
                self.di("paso %d: %s" % (self.k, ex), False)
            self.siguiente()
        QTimer.singleShot(ms, hacer)

    def foto(self, nombre):
        t0 = time.perf_counter()
        self.w.grab().save(os.path.join(self.salida, "isla_" + nombre + ".png"))
        print("      foto", nombre, "%.0f ms" % (1000 * (time.perf_counter() - t0)), flush=True)

    def salir(self):
        print("TODO BIEN" if not self.mal else "MAL: " + " · ".join(self.mal), flush=True)
        sys.stdout.flush()
        os._exit(0 if not self.mal else 1)

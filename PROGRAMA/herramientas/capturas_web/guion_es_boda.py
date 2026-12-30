# -*- coding: utf-8 -*-
"""(29-dic, mejora 3271) «¿Es una boda?» en la ventana REAL: el tipo quedó en «Otro» y la carpeta de arriba dice BODA. Pregunta una vez por material;
con «Boda» el evento queda de boda, con «Otro» no se vuelve a preguntar y con «Cancelar» no se arma.

  python PROGRAMA/herramientas/capturas_web/capturar.py es_boda          (acaba con TODO BIEN o FALLA; deja es_boda.png)"""
import os

from PySide6.QtCore import QTimer


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida, self.mal, self.dijo = w, app, salida, [], []
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        w.showNormal()
        w.resize(1500, 1040)
        self.pasos, self.k = [
            (4000, lambda: self.preparar("BODA 62 - 14 NOV 2026")), (100, self.preguntar), (1800, self.foto), (100, lambda: self.contestar(1)),
            (900, lambda: self.quedo("otro", True, "«Otro»: sigue de ese tipo y arma")), (100, self.preguntar),
            (900, lambda: self.ver(self.popup() is None and self.dijo[-1] is True, "y no vuelve a preguntar por ese material")),
            (100, lambda: self.preparar("BODA 63")), (100, self.preguntar), (1500, lambda: self.contestar(2)),
            (900, lambda: self.quedo("otro", False, "«Cancelar»: no arma")), (100, self.preguntar), (1500, lambda: self.contestar(0)),
            (900, lambda: self.quedo("boda", True, "«Boda»: queda de boda y arma")),
            (100, lambda: self.preparar("Torneo de futbol")), (100, self.preguntar),
            (900, lambda: self.ver(self.popup() is None and self.dijo[-1] is True, "un torneo: no pregunta")), (100, self.salir)], 0
        QTimer.singleShot(100, self.siguiente)

    def siguiente(self):
        if self.k >= len(self.pasos):
            return
        ms, f = self.pasos[self.k]
        self.k += 1

        def hacer():
            QTimer.singleShot(0, self.siguiente)          # (la pregunta abre su propio bucle: lo que sigue no la espera)
            f()
        QTimer.singleShot(ms, hacer)

    def preparar(self, carpeta):
        import motor
        self.w.c_tipo.setCurrentIndex(self.w.c_tipo.findData("otro"))
        motor.poner_datos_evento({"tipo_evento": "otro", "evento": "", "carpetas": [os.path.join("X:\\", carpeta, "03 VIDEO ORIGINAL", "DRON")]})

    def preguntar(self):
        self.dijo.append(self.w._otro_a_proposito())

    def popup(self):
        q = getattr(self.w, "popup_qml", None)
        return q if q is not None and q.abierto() else None

    def contestar(self, i):
        q = self.popup()
        self.ver(q is not None and len(q.botones) == 3, "pregunta")
        if q is not None:
            q.botones[i].click()

    def quedo(self, tipo, sigue, que):
        import motor
        self.ver((self.w.c_tipo.currentData(), motor.leer_estado().get("tipo_evento"), self.dijo[-1]) == (tipo, tipo, sigue), que)

    def ver(self, si, que):
        print("   %s %s" % ("bien" if si else "MAL ", que), flush=True)
        if not si:
            self.mal.append(que)

    def foto(self):
        self.w.grab().save(os.path.join(self.salida, "es_boda.png"))

    def salir(self):
        print("TODO BIEN" if not self.mal else "FALLA: %s" % " | ".join(self.mal), flush=True)
        os._exit(1 if self.mal else 0)

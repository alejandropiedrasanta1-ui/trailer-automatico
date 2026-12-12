# -*- coding: utf-8 -*-
"""Ajustes con la licencia como la ve quien compró («Activa · En 1 de 2 equipos»): desde el código saldría «Sin pedir»."""
import os
from PySide6.QtCore import QTimer


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        import licencia
        licencia.resumen = lambda: 'Licencia TA-ABCD-····-····-WXYZ · activa en 1 de 2 equipos'
        ancho = int(os.environ.get("CAP_ANCHO", "1700"))
        w.showNormal()
        w.resize(ancho, round(ancho / 1.4418))
        self.pasos = [(4000, lambda: w.tabs["Ajustes"].click()), (3500, lambda: self.foto("ajustes")), (300, self.salir)]
        self.k = 0
        QTimer.singleShot(100, self.siguiente)

    def siguiente(self):
        if self.k >= len(self.pasos):
            return
        ms, f = self.pasos[self.k]
        self.k += 1

        def hacer():
            try:
                f()
            except Exception as ex:
                print("paso", self.k, "fallo:", ex, flush=True)
            self.siguiente()
        QTimer.singleShot(ms, hacer)

    def foto(self, nombre):
        self.w.grab().save(os.path.join(self.salida, nombre + ".png"))
        print("captura", nombre, self.w.size(), flush=True)

    def salir(self):
        self.w._forzar_salir = True if hasattr(self.w, "_forzar_salir") else None
        os._exit(0)

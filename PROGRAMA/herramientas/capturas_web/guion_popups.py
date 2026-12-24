# -*- coding: utf-8 -*-
"""(21-dic, la persona: «mejora todos los pop ups emergentes») Fotografía cada tipo de popup en la ventana REAL (datos
aparte, sin DaVinci): aviso, pregunta, error, uno largo, el de plantillas («trailer»), canciones e intro. Deja
popup_*.png en la salida.   python PROGRAMA/herramientas/capturas_web/capturar.py popups"""
import os
from PySide6.QtCore import QTimer


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        ancho = int(os.environ.get("CAP_ANCHO", "1500"))
        w.showNormal()
        w.resize(ancho, round(ancho / 1.4418))
        largo = ("Se armaron 5 videos del evento BODA 2026-12-19.\n\nHORIZONTAL 1 MIN, 3 MIN y 15 MIN, el VERTICAL de "
                 "1 min y el VIDEO DRON quedaron en VIDEO TERMINADO. Cada uno tiene su plantilla .drp por si quieres "
                 "retocarlo en DaVinci.\n\nTardó 1 h 12 min (análisis 38 min, armado 21 min, render 13 min).")
        formas = [
            ("aviso", lambda: w._popup("Listo: el material quedó analizado.\n\nYa puedes armar cuando quieras.")),
            ("pregunta", lambda: w._si("¿Rearmar el evento?\n\nEste evento ya está armado: se rehacen sus videos y "
                                       "se reemplazan los de VIDEO TERMINADO.", si="Rearmar", no="Cancelar")),
            ("error", lambda: w._popup("DaVinci no contestó.\n\nSe cerró solo a mitad del render. Vuelve a abrirlo y "
                                       "pulsa Continuar: lo armado no se pierde.", ("Continuar", "Cerrar"), "error")),
            ("atencion", lambda: w._popup("Poco material de dron.\n\nSolo 1 toma de dron se ve bien: el VIDEO DRON no "
                                          "sale esta vez.", tipo="aviso")),
            ("largo", lambda: w._popup(largo, ("Abrir la carpeta", "Ver en DaVinci", "Cerrar"), titulo="Videos listos")),
            ("plantillas", w._plantillas_barra),
            ("canciones", lambda: w._ver_canciones(4)),
            ("intro", lambda: w._ver_intro(0)),
            ("intros", w._mas_intros), ("finales", w._mas_finales),      # (22-dic, mejora 2546)
        ]
        solo = [s for s in os.environ.get("CAP_POPUPS", "").split(",") if s]
        self.pasos = [(4500, None)]
        for nombre, abrir in formas:
            if solo and nombre not in solo:
                continue
            self.pasos += [(300, lambda a=abrir: QTimer.singleShot(0, a)), (1400, lambda n=nombre: self.foto(n)),
                           (200, self.cerrar)]
        if os.environ.get("CAP_CHICA"):              # y uno en una ventana chica
            self.pasos += [(200, lambda: w.resize(900, 600)), (900, None),
                           (300, lambda: QTimer.singleShot(0, formas[4][1])), (1400, lambda: self.foto("largo_chica")),
                           (200, self.cerrar)]
        self.pasos += [(300, self.salir)]
        self.k = 0
        QTimer.singleShot(100, self.siguiente)

    def siguiente(self):
        if self.k >= len(self.pasos):
            return
        ms, f = self.pasos[self.k]
        self.k += 1

        def hacer():
            try:
                if f:
                    f()
            except Exception as ex:
                print("paso", self.k, "fallo:", ex, flush=True)
            self.siguiente()
        QTimer.singleShot(ms, hacer)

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

    def foto(self, nombre):
        self.w.grab().save(os.path.join(self.salida, "popup_" + nombre + ".png"))
        print("captura", nombre, flush=True)

    def salir(self):
        os._exit(0)

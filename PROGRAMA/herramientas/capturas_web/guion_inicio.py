# -*- coding: utf-8 -*-
"""Inicio con un evento soltado («Boda Ana y José»: fotos de Unsplash y 3 videos hechos con ellas): sala + Empezar."""
import os
from PySide6.QtCore import QTimer, QMimeData, QUrl, Qt, QPointF
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QApplication

CARPETA = os.environ.get("CAP_MATERIAL", "")


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.salida = w, salida
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        ancho = int(os.environ.get("CAP_ANCHO", "1700"))
        w.showNormal()
        w.resize(ancho, round(ancho / 1.4418))
        QTimer.singleShot(4000, self.arrastrar)

    def arrastrar(self):
        self.mime = QMimeData()
        self.mime.setUrls([QUrl.fromLocalFile(CARPETA)])
        self.pos = self.w.rect().center()
        QApplication.sendEvent(self.w, QDragEnterEvent(self.pos, Qt.CopyAction, self.mime, Qt.LeftButton, Qt.NoModifier))
        QTimer.singleShot(700, self.soltar)

    def soltar(self):
        QApplication.sendEvent(self.w, QDropEvent(QPointF(self.pos), Qt.CopyAction, self.mime, Qt.LeftButton, Qt.NoModifier))
        QTimer.singleShot(30000, lambda: self.foto("inicio"))
        QTimer.singleShot(31000, lambda: os._exit(0))

    def foto(self, nombre):
        self.w.grab().save(os.path.join(self.salida, nombre + ".png"))
        print("captura", nombre, getattr(self.w, "flujo", None), flush=True)

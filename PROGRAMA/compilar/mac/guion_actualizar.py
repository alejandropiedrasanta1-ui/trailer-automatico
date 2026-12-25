# -*- coding: utf-8 -*-
"""guion_actualizar.py - (25-dic) Dentro del programa INSTALADO en una Mac de prueba: contesta «Actualizar» cuando sale el aviso de la versión
nueva. Nada más: bajarla, cerrarse, que el servicio la instale y volver a abrirse lo hace el programa solo, y eso es lo que se prueba.

Lo pone probar_arrastrar.sh (paso 5b) como Contents/Frameworks/medir_fluidez.py, el gancho de siempre de trailer_xv.py, y se abre con
TRAILER_MEDIR_FLUIDEZ=<carpeta>. Deja <carpeta>/avisos.txt con cada aviso que salió y lo que contestó."""
import os
import time


class Guion:
    def __init__(self, w, app, _x, salida):
        os.makedirs(salida, exist_ok=True)
        self.ruta = os.path.join(salida, "avisos.txt")
        # los de la primera vez (permisos, prueba gratis, las IA) taparían el que se espera: aquí no se prueban
        for f in ("_revisar_permisos", "_pedir_permisos", "_comprobar_licencia", "_pedir_licencia", "_aviso_antivirus", "_ofrecer_continuar", "_ia_por_defecto"):
            setattr(w, f, lambda *a, **k: None)
        w._popup = self.aviso
        self.di("programa abierto")

    def di(self, texto):
        with open(self.ruta, "a", encoding="utf-8") as f:
            f.write("%s  %s\n" % (time.strftime("%H:%M:%S"), texto))

    def aviso(self, texto, botones=("Entendido",), tipo="info", titulo=None, *a, **k):
        cual = 0 if botones and botones[0] == "Actualizar" else len(botones) - 1
        self.di("«%s» %s -> %s" % (titulo, " ".join(str(texto).split())[:120], botones[cual]))
        return cual

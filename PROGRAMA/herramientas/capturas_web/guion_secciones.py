# -*- coding: utf-8 -*-
"""(25-dic, la persona: «sigue puliendo más y mejora todas las secciones y pestañas, menos texto y más motions») TODAS las secciones de la ventana
de verdad, una foto y sus palabras de cada una (cuenta.py -> palabras.json), en el estilo que se pida: para comparar el antes y el después.
  TRAILER_ESTILO=clasico|isla python PROGRAMA/herramientas/capturas_web/capturar.py secciones      CAP_SECCIONES=inicio,sala,final   solo esas
Las del trabajo por dentro (analizar, armar, revisar…) se miran con ver_isla_trabajo.py, y los avisos con «capturar.py popups»."""
import os

import cuenta
import guion_isla_uso as uso

TODAS = ("inicio", "encima", "sala", "horizontal", "vertical", "ajustes", "aviso", "empieza", "final", "terminado", "error", "cola")


class Guion(uso.Guion):
    def todo(self, _pedidas):
        yield 5200
        if uso.ISLA and not self.w._isla_puesta():
            self.w._poner_estilo("isla", guardar=False)
            yield 1200
        quiere = [x for x in os.environ.get("CAP_SECCIONES", "").split(",") if x] or list(TODAS)
        w, self.quiere = self.w, quiere
        if "inicio" in quiere:
            w._ir("Inicio")
            yield 1800
            self.foto("inicio")
        if "encima" in quiere:
            yield from self.sobre([self.boda], encima="encima")
            yield from self.limpio()
        for clave, pagina in (("horizontal", "Tráilers"), ("vertical", "Plantillas"), ("ajustes", "Ajustes")):
            if clave in quiere:
                self.elige()
                w._ir(pagina)
                yield 3200
                self.foto(clave)
        w._ir("Inicio")
        yield 900
        if {"sala", "aviso", "empieza", "final", "terminado"} & set(quiere):
            yield from self.sobre([self.boda])
            yield from self.en_sala()
            yield 1500
            self.foto("sala")
        if "aviso" in quiere:
            w._avisar("Espera a que termine: después podrás retocarlo en DaVinci.", "warn")
            yield 1100
            self.foto("aviso")
            w._callar_avisos()
        if {"empieza", "final", "terminado"} & set(quiere):
            yield from self.empieza()
            yield from self.avanza(5)
            yield 2600
            self.foto("empieza")
            self.termina()
            yield 4600
            self.foto("final")
            w.trabajo_qml.raiz.volverClic.emit()
            yield 1800
            self.foto("terminado")
            yield from self.limpio()
        if "cola" in quiere:
            yield from self.sobre([self.boda])
            yield from self.en_sala()
            yield from self.empieza()
            yield from self.sobre([os.path.join(os.path.dirname(self.boda), "XV Valeria")])
            yield 2600
            self.foto("cola")
            yield from self.limpio()
        if "error" in quiere:
            yield from self.sobre([self.boda])
            yield from self.en_sala()
            yield from self.empieza()
            yield from self.avanza(4)
            self.luego(lambda: w._fallo("DaVinci se cerró mientras renderizaba."))
            yield 3200
            self.foto("error")
            p = self.aviso()
            if p is not None:
                p.botones[-1].click()
                yield 1400
                self.foto("error_tras")

    def foto(self, nombre):
        self.w.grab().save(os.path.join(self.salida, "secciones_%s.png" % nombre))
        cuenta.anota(self.w, self.salida, nombre)

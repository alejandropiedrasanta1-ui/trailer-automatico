# -*- coding: utf-8 -*-
"""(25-dic) «¿Traigo lo que quedó en D:?» en la ventana REAL, con una carpeta inventada donde se empezó a instalar y se dejó: pregunta una sola vez; «Quitarlo» manda
a la Papelera (aquí, una carpeta que hace de ella) y «Traerlo» lo pone en su sitio. Cómo se mueven los archivos se prueba en herramientas/probar_mudanza_azar.py;
aquí, que la ventana pregunte cuando toca y haga lo que se le contesta.

  python PROGRAMA/herramientas/capturas_web/capturar.py atras          (acaba con TODO BIEN o FALLA; deja atras_<CAP_NOMBRE>_*.png)
  CAP_OTRO_DISCO=D:/algo: la carpeta que se dejó, en otro disco · TRAILER_ESTILO=isla · TRAILER_IDIOMA=en"""
import json
import os

from guion_liberar import Guion as Liberar

BODA = "EVENTO TERMINADO - BODA ANA Y JOSÉ"


class Guion(Liberar):
    def __init__(self, w, app, x, salida):
        self.nombre = os.environ.get("CAP_NOMBRE", "es")
        self.zona = os.path.join(os.path.dirname(salida), "atras")
        self.otra = os.path.join(os.path.abspath(os.environ.get("CAP_OTRO_DISCO") or self.zona), "atras_%d" % os.getpid(), "TrailerAutomatico")
        os.environ["TRAILER_PAPELERA"] = os.path.join(os.path.dirname(self.otra), "papelera")      # (nunca la de verdad)
        super().__init__(w, app, x, salida)

    def preparar(self):
        """Una casa con sus Datos, y otra carpeta con lo que se copió antes de dejarlo: dos tomas y un tráiler que la persona borró de su sitio creyéndolos ya pasados."""
        import rutas
        self.casa = os.path.join(self.zona, "casa")
        os.makedirs(os.path.join(self.casa, "Datos"), exist_ok=True)
        rutas.CASA, rutas.DATOS = self.casa, os.path.join(self.casa, "Datos")
        self.suyos = {os.path.join("Material copiado", "TARJETA 1", "C0001.MP4"): 3_100_000_000, os.path.join("Material copiado", "TARJETA 1", "C0002.MP4"): 2_400_000_000,
                      os.path.join("EVENTOS TERMINADOS", BODA, "VIDEO TERMINADO", "1 TRAILERS", "BODA ANA Y JOSÉ - 1 min.mp4"): 180_000_000}
        self.dejar(1)
        self.w.ESPERA_LIBERAR = 30

    def dejar(self, entre):
        for i, (r, tam) in enumerate(self.suyos.items()):
            p = os.path.join(self.otra, ".mudanza", r)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:                      # (reserva el sitio sin escribirlo: pesa lo que un video y se hace al momento)
                f.write(b"video %d" % i)
                f.truncate(tam // entre)
            os.utime(p, (1_700_000_000 + 100 * i,) * 2)
        with open(os.path.join(self.casa, "Datos", "mudanza.json"), "w", encoding="utf-8") as f:
            json.dump({"cortadas": {self.otra: ["Datos", "Material copiado", os.path.join("EVENTOS TERMINADOS", BODA)]}}, f)

    def guion(self):
        w = self.w
        return [(5000, w._mirar_casa), (3500, lambda: self.foto("atras_%s_pregunta" % self.nombre)), (100, self.abrir_detalle), (1200, lambda: self.foto("atras_%s_detalle" % self.nombre)),
                (100, lambda: self.contestar(0)), (3000, self.a_la_papelera), (100, w._mirar_casa), (2500, lambda: self.ver(self.popup() is None, "no vuelve a preguntar")),
                (100, lambda: self.dejar(1000)), (100, w._mirar_casa), (3000, lambda: self.contestar(1)), (3500, self.traido), (100, self.salir)]

    def abrir_detalle(self):
        """La flecha: qué archivos son."""
        q = self.popup()
        mas = str(q.raiz.property("mas")) if q is not None else ""
        self.ver(len(mas.split("\n")) == 3 and "C0001.MP4" in mas, "dice cuáles, tras la flecha")
        if q is not None:
            q.raiz.setProperty("masAbierto", True)

    def donde(self, raiz):
        return {f for _d, _ds, fs in os.walk(raiz) for f in fs}

    def a_la_papelera(self):
        self.foto("atras_%s_hecho" % self.nombre)
        nombres = {os.path.basename(x) for x in self.suyos}
        self.ver(self.donde(os.environ["TRAILER_PAPELERA"]) == nombres and not nombres & self.donde(self.casa), "«Quitarlo»: los tres están en la Papelera")
        self.ver(not os.path.exists(self.otra), "y la carpeta que se dejó ya no está")
        print("   dice: %s" % self.w.aviso_t.text(), flush=True)

    def traido(self):
        self.foto("atras_%s_traido" % self.nombre)
        self.ver(all(os.path.isfile(os.path.join(self.casa, r)) for r in self.suyos) and not os.path.exists(self.otra), "«Traerlo»: cada cosa en su sitio")
        print("   dice: %s" % self.w.aviso_t.text(), flush=True)

    def salir(self):
        import shutil
        shutil.rmtree(os.path.dirname(self.otra), ignore_errors=True)      # (los «videos» de mentira: 5 GB reservados)
        super().salir()

# -*- coding: utf-8 -*-
"""guion_referencia.py - (24-dic) SUBIR UN VIDEO DE REFERENCIA en la ventana REAL: que se vea, que quede elegido y que se arme, de
pie y acostado; que las que la persona quitó el 8-dic sigan sin salir, y el tipo «Otro» en el cuadro del nombre.

    python PROGRAMA/herramientas/capturas_web/capturar.py referencia

Datos aparte, sin DaVinci ni tarjeta. Usa CAP_REFERENCIA (un video) o el deporte dibujado de datos/pruebas/presentacion; la de pie es la
misma, recortada. Los cortes y la música se sacan de verdad (plantilla_ref.importar); lo que mira la IA, no (tarda minutos). Deja
referencia_*.png y referencia.txt, con BIEN o MAL en cada cosa."""
import json
import os
import subprocess
import time

from PySide6.QtCore import QTimer

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(os.path.dirname(AQUI))
VIEJAS = ("HORIZONTAL 3", "BODA 30")                 # como las que subió antes del 24-dic: sin «subida» y marcadas


def preparar_datos(datos):
    """Las automáticas (solo su info y su portada) y dos subidas de antes, marcadas (lo llama capturar.correr)."""
    import shutil
    ref = os.path.join(datos, "plantillas_ref")
    for de in (os.path.join(PROG, "datos", "plantillas_ref"), os.path.join(PROG, "recursos", "plantillas_ref")):
        for n in os.listdir(de) if os.path.isdir(de) else []:
            if n.startswith("TRAILER PLANTILLA") and n != "TRAILER PLANTILLA 2" or n.startswith("AUTOMATICO"):
                os.makedirs(os.path.join(ref, n), exist_ok=True)
                for f in ("info.json", "portada.jpg"):
                    if os.path.isfile(os.path.join(de, n, f)):
                        shutil.copy2(os.path.join(de, n, f), os.path.join(ref, n, f))
    for n, vertical in zip(VIEJAS, (False, True)):
        os.makedirs(os.path.join(ref, n), exist_ok=True)
        with open(os.path.join(ref, n, "info.json"), "w", encoding="utf-8") as f:
            json.dump({"nombre": n, "vertical": vertical, "dur": 41.7, "ancho": 1080 if vertical else 1920,
                       "alto": 1920 if vertical else 1080, "planos": [{"ini": 0, "fin": 41.7, "dur": 41.7, "entra": "inicio"}],
                       **({} if vertical else {"seccion": "trailer"})}, f)
    with open(os.path.join(datos, "analisis", "estado_programa.json"), "w", encoding="utf-8") as f:
        json.dump({"renderizar": False, "plantillas_solo7": True, "plantillas_ref_persona": True, "tipo_evento": "boda",
                   "plantillas_trailer": [VIEJAS[0]], "plantillas_ref": [VIEJAS[1]]}, f)


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida, self.lineas = w, app, salida, []
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        self.video = os.environ.get("CAP_REFERENCIA") or os.path.join(PROG, "datos", "pruebas", "presentacion", "clips",
                                                                      "referencia_deporte.mp4")
        self.de_pie = os.path.join(salida, "de_pie.mp4")
        w._hacer_preparar = self.preparar
        self.k, self.nuevas = 0, {}
        w.showNormal()
        w.resize(1500, 1040)
        self.pasos = [
            (4500, None), (200, self.tipo_otro), (900, None),
            (200, lambda: w._ir("Tráilers")), (1800, lambda: self.foto("1_horizontal")), (50, self.hay_tarjeta),
            (300, lambda: self.pagina(4).raiz.setProperty("foco", "+t")), (1300, lambda: self.foto("2_subir")),
            (200, self.sube), (1500, lambda: self.foto("3_preparando")),
            (100, lambda: self.espera("trailer")), (4200, lambda: self.foto("4_subida")), (50, lambda: self.revisa("trailer")),
            (200, w._cargar_plantillas), (2500, lambda: self.revisa("trailer", "tras leer otra vez las plantillas")),
            (200, lambda: w._ir("Plantillas")), (1500, lambda: w._importar_plantillas([self.de_pie])),
            (100, lambda: self.espera("vertical")), (4200, lambda: self.foto("5_vertical")), (50, lambda: self.revisa("vertical")),
            (200, lambda: w._categoria_plantillas("xv")), (2500, lambda: self.revisa("vertical", "en la pestaña de XV años")),
            (200, lambda: w._categoria_plantillas("boda")), (2500, lambda: self.revisa("vertical", "y de vuelta en Boda")),
            (100, self.se_arman),
            (300, lambda: QTimer.singleShot(0, w._editar_nombre)), (1600, lambda: self.foto("6_tipo")), (300, self.salir)]
        QTimer.singleShot(100, self.siguiente)

    # ---- lo que hace la persona
    def tipo_otro(self):
        i = self.w.c_tipo.findData("otro")
        self.di(i >= 0, "el tipo «Otro» está en la lista")
        self.w.c_tipo.setCurrentIndex(i)
        import motor
        motor.poner_datos_evento({"tipo_evento": "otro"})

    def sube(self):
        """Como al elegir el video en la tarjeta (subirYa): el carrusel irá a la nueva."""
        self.pagina(4).raiz.setProperty("esperaNueva", True)
        self.w._subir_plantillas_trailer([self.video])

    def preparar(self, archivos, seccion, aviso):
        """En un hilo: los cortes, la música y la portada de verdad; lo demás lo haría la IA."""
        import plantilla_ref
        for a in archivos:
            if a == self.de_pie and not os.path.isfile(a):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", self.video, "-vf", "crop=ih*9/16:ih,scale=720:1280", "-c:v", "libx264",
                                "-preset", "ultrafast", "-crf", "20", "-c:a", "copy", a], check=True)
        res = []
        for a in archivos:
            for i in range(3):
                aviso(i, "")
            info = plantilla_ref.importar(a, seccion=seccion, log=lambda *_a: None)
            res.append(info["nombre"])
            self.nuevas["trailer" if seccion else "vertical"] = (info["nombre"], len(info["planos"]))
        return res

    # ---- lo que tiene que pasar
    def di(self, bien, que):
        t = ("BIEN  " if bien else "MAL   ") + que
        self.lineas.append(t)
        print(t, flush=True)

    def pagina(self, k):
        return self.w.paginas_qml[k]

    def claves(self):
        v = self.pagina(4).raiz.property("claves")
        return list(v.toVariant() if hasattr(v, "toVariant") else (v or []))

    def hay_tarjeta(self):
        c = self.claves()
        self.di(bool(c) and c[-1] == "+t" and len(c) > 1, "la tarjeta de subir, al final del carrusel: %s" % c)
        self.di(not any(v in x for x in c for v in VIEJAS), "la que subió antes («%s») sigue sin salir" % VIEJAS[0])

    def espera(self, cual):
        """Hasta que la referencia esté lista (como mucho 60 s)."""
        t = getattr(self, "_t0", None) or time.time()
        self._t0 = t
        if cual not in self.nuevas and time.time() - t < 60:
            self.pasos.insert(self.k, (400, lambda: self.espera(cual)))
        else:
            self._t0 = None

    def revisa(self, cual, cuando="recién subida"):
        import motor
        nombre, planos = self.nuevas.get(cual) or ("?", 0)
        clave = "plantillas_trailer" if cual == "trailer" else "plantillas_ref"
        est = motor.leer_estado()
        if cual == "trailer":
            self.di("t:" + nombre in self.claves(), "«%s» (%d planos) se ve en Horizontal, %s" % (nombre, planos, cuando))
        else:
            vistas = [i.get("nombre") for i in self.w.plantillas.infos]
            self.di(nombre in vistas, "«%s» se ve en Vertical, %s (se ven: %s)" % (nombre, cuando, ", ".join(vistas)))
            self.di(VIEJAS[1] not in vistas, "la que subió antes («%s») sigue sin salir" % VIEJAS[1])
        self.di(nombre in (est.get(clave) or []) and nombre in (self.w.est.get(clave) or []), "queda elegida, %s (%s)" % (cuando, est.get(clave)))

    def se_arman(self):
        import motor
        van = motor._plantillas_a_armar(motor.leer_estado())[0]
        for cual, (nombre, _n) in self.nuevas.items():
            self.di(nombre in van, "al armar sale «%s» (%s)" % (nombre, cual))
        self.di(not set(VIEJAS) & set(van), "y ninguna de las que quitó: %s" % van)

    # ---- las fotos y los pasos
    def foto(self, nombre):
        self.w.grab().save(os.path.join(self.salida, "referencia_%s.png" % nombre))

    def siguiente(self):
        if self.k >= len(self.pasos):
            return
        ms, f = self.pasos[self.k]
        self.k += 1

        def hacer():
            try:
                if f is not None:
                    f()
            except Exception as ex:
                self.di(False, "el paso %d falló: %r" % (self.k, ex))
            self.siguiente()
        QTimer.singleShot(ms, hacer)

    def salir(self):
        with open(os.path.join(self.salida, "referencia.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(self.lineas) + "\n")
        os._exit(0)

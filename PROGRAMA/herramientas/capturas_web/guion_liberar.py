# -*- coding: utf-8 -*-
"""(24-dic) «¿Libero 112 GB de C:?» en la ventana REAL, con carpetas inventadas: con «Ahora no» no se toca nada y no se vuelve a
preguntar ese día; con «Liberar», lo de antes se va y en su lugar queda el enlace; y si una boda se borró en la carpeta nueva, pregunta
si también se quita de la de antes. Lo que de verdad mueve los archivos se prueba en
herramientas/probar_mudanza.py; aquí, que la ventana pregunte cuando toca y haga lo que se le contesta.

  python PROGRAMA/herramientas/capturas_web/capturar.py liberar          (acaba con TODO BIEN o FALLA; deja liberar_*.png)"""
import json
import os
import time

from PySide6.QtCore import QTimer


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida, self.mal = w, app, salida, []
        os.makedirs(salida, exist_ok=True)
        os.environ.setdefault("TRAILER_PAPELERA", os.path.join(os.path.dirname(salida), "papelera"))      # («Quitarlo» manda a ella: nunca la de verdad)
        w._revisar_permisos = lambda *a, **k: None
        w.showNormal()
        w.resize(1500, 1040)
        self.preparar()
        self.pasos, self.k = self.guion(), 0
        QTimer.singleShot(100, self.siguiente)

    def preparar(self):
        import rutas
        w, salida = self.w, self.salida
        zona = os.path.join(os.path.dirname(salida), "liberar")
        self.casa, self.viejo = os.path.join(zona, "casa"), os.path.join(zona, "de antes", "TrailerAutomatico")
        for raiz in (os.path.join(self.casa, "Datos"), self.viejo):
            os.makedirs(os.path.join(raiz, "analisis"))
            for i in range(40):
                p = os.path.join(raiz, "analisis", "%02d.json" % i)
                with open(p, "w", encoding="utf-8") as f:
                    json.dump({"toma": i}, f)
                os.utime(p, (1_700_000_000 + i, 1_700_000_000 + i))
        # una boda entregada que ya no está en la carpeta nueva
        self.boda, self.nueva = os.path.join(zona, "de antes", "EVENTOS TERMINADOS"), os.path.join(self.casa, "EVENTOS TERMINADOS")
        video = os.path.join(self.boda, "EVENTO TERMINADO - BODA ANA", "VIDEO.mp4")
        for d in (os.path.dirname(video), self.nueva):
            os.makedirs(d)
        with open(video, "wb") as f:
            f.write(b"v" * 3_000_000)
        rutas.CASA, rutas.DATOS = self.casa, os.path.join(self.casa, "Datos")          # (solo los lee mudanza; lo demás de la ventana sigue aparte)
        import mudanza
        mudanza._guardar_lista("lista.gz", {os.path.relpath(video, self.boda): (os.path.getsize(video), os.path.getmtime(video))})
        with open(os.path.join(self.casa, "Datos", "mudanza.json"), "w", encoding="utf-8") as f:
            json.dump({"quitar": [[self.viejo, os.path.join(self.casa, "Datos"), True, None, 112_400_000_000],
                                  [self.boda, self.nueva, True, "lista.gz", 3_000_000]]}, f)
        w.ESPERA_LIBERAR = 10

    def guion(self):
        w = self.w
        return [(5000, w._mirar_casa), (2500, lambda: self.foto("liberar_pregunta")), (100, lambda: self.contestar(1)), (1200, self.nada),
                (100, w._mirar_casa), (2500, lambda: self.ver(self.popup() is None, "ese día no vuelve a preguntar")),
                (100, self.otra_semana), (100, w._mirar_casa), (2500, lambda: self.contestar(0)),
                (2500, lambda: self.foto("liberar_borrado")), (100, lambda: self.contestar(0)), (4000, self.liberado), (100, self.salir)]

    def siguiente(self):
        if self.k >= len(self.pasos):
            return
        ms, f = self.pasos[self.k]
        self.k += 1

        def hacer():
            QTimer.singleShot(0, self.siguiente)          # (la pregunta abre su propio bucle: lo que sigue no la espera)
            if f:
                f()
        QTimer.singleShot(ms, hacer)

    def ver(self, si, que):
        print("   %s %s" % ("bien" if si else "MAL ", que), flush=True)
        if not si:
            self.mal.append(que)

    def popup(self):
        q = getattr(self.w, "popup_qml", None)
        return q if q is not None and q.abierto() else None

    def contestar(self, i):
        q = self.popup()
        self.ver(q is not None and len(q.botones) == 2, "pregunta")
        if q is not None:
            q.botones[i].click()

    def nada(self):
        self.ver(not os.path.isjunction(self.viejo) and len(os.listdir(os.path.join(self.viejo, "analisis"))) == 40, "«Ahora no»: lo de antes sigue entero")

    def otra_semana(self):
        import motor
        with motor._CANDADO_ESTADO:
            est = motor.leer_estado()
            est["liberar_despues"] = time.time() - 8 * 86400
            motor.guardar_estado(est)

    def liberado(self):
        self.foto("liberar_hecho")
        self.ver(os.path.isjunction(self.viejo) and os.path.realpath(self.viejo) == os.path.realpath(os.path.join(self.casa, "Datos")),
                 "«Liberar»: se va y queda su enlace")
        hay = os.listdir(os.path.join(self.casa, "Datos", "analisis"))
        self.ver(all("%02d.json" % i in hay for i in range(40)) and not [x for x in hay if "(de antes" in x], "y en la carpeta sigue todo, sin dobles: %s" % [
            x for x in hay if not x[:2].isdigit() or "(" in x][:6])
        self.ver("112 GB" in self.w.aviso_t.text(), "y lo dice: %s" % self.w.aviso_t.text())
        self.ver(os.path.isjunction(self.boda) and not os.listdir(self.nueva), "la boda que se borró no vuelve (contestó «Quitarlo»)")
        tirado = [f for _d, _ds, fs in os.walk(os.environ["TRAILER_PAPELERA"]) for f in fs]
        self.ver(tirado == ["VIDEO.mp4"], "y no se borró: está en la Papelera")

    def foto(self, nombre):
        self.w.grab().save(os.path.join(self.salida, nombre + ".png"))

    def salir(self):
        print("TODO BIEN" if not self.mal else "FALLA: %s" % " | ".join(self.mal), flush=True)
        os._exit(1 if self.mal else 0)

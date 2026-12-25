# -*- coding: utf-8 -*-
"""(25-dic) El estilo «Isla» USADO de principio a fin en la ventana de verdad, con un trabajo simulado (ningún armado, ni DaVinci, ni licencias
de verdad): la cola de eventos, soltar de todo, cancelar, fallar, continuar, el final, un evento ya armado, minimizar y cambiar de estilo a
mitad, los avisos que piden algo, el teclado y lo que dice el lector de pantalla. Cada cosa se comprueba («BIEN» / «MAL») y deja su foto uso_*.png.
  python PROGRAMA/herramientas/capturas_web/capturar.py isla_uso
  CAP_PARTES=cola,final     solo esas (cola soltar cancelar final armado ventana avisos teclado lector apagado editores)
  TRAILER_ESTILO=clasico    lo mismo en la ventana de siempre, para comparar (las fotos; lo que solo es de Isla no se mira)
  TRAILER_IDIOMA=en         en inglés: además, que no quede nada en español        CAP_QML=<carpeta>  otros .qml de Isla (para probar un cambio)"""
import json
import os
import re
import shutil
import sys
import time

from PySide6.QtCore import QEvent, QMimeData, QObject, QPointF, Qt, QThread, QTimer, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent, QKeyEvent
from PySide6.QtWidgets import QApplication

ISLA = os.environ.get("TRAILER_ESTILO") != "clasico"
INGLES = os.environ.get("TRAILER_IDIOMA") == "en"
PARTES = ("cola", "soltar", "cancelar", "final", "armado", "ventana", "avisos", "teclado", "lector", "apagado", "editores")


def preparar(zona):
    """Lo que se suelta: además de la boda de capturar.material, otro evento, otra carpeta más, una que no sirve y una foto suelta."""
    m = os.path.join(zona, "material")
    boda = os.path.join(m, "Boda Ana y José")
    fotos = sorted(f for f in os.listdir(boda) if f.lower().endswith(".jpg"))
    for nombre, cuales in (("XV Valeria", fotos[:9]), ("Bautizo Mateo", fotos[9:17]), ("Boda Ana y José - fiesta", fotos[3:8])):
        c = os.path.join(m, nombre)
        if not os.path.isdir(c):
            os.makedirs(c)
            for i, f in enumerate(cuales):
                shutil.copy2(os.path.join(boda, f), os.path.join(c, "IMG_%d_%02d.jpg" % (len(nombre), i)))
            shutil.copy2(os.path.join(boda, "C0001.MP4"), os.path.join(c, "MVI_%d.MP4" % len(nombre)))
    c = os.path.join(m, "Solo fotos")
    if not os.path.isdir(c):
        os.makedirs(c)
        for f in fotos[10:14]:
            shutil.copy2(os.path.join(boda, f), os.path.join(c, f))
    c = os.path.join(m, "Facturas")
    os.makedirs(c, exist_ok=True)
    with open(os.path.join(c, "leeme.txt"), "w", encoding="utf-8") as f:
        f.write("nada")
    suelta = os.path.join(m, "foto suelta.jpg")
    if not os.path.isfile(suelta):
        shutil.copy2(os.path.join(boda, fotos[0]), suelta)


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        self.mal = []
        import motor
        self.motor = motor
        self.boda = os.environ["CAP_MATERIAL"]
        self.zona = os.path.dirname(self.boda)
        preparar(os.path.dirname(self.zona))
        w._revisar_permisos = lambda *a, **k: None
        w._comprobar_licencia = lambda *a, **k: None         # nada de la red ni de la licencia de esta computadora
        w._preanalizar = lambda *a, **k: None                # (sin analizar de verdad: aquí se mira la ventana)
        w._buscar_actualizacion = lambda *a, **k: None
        self.abiertos = []
        w._reproducir = lambda ruta: self.abiertos.append(ruta)
        w._abrir_videos = lambda *a: self.abiertos.append("carpeta")
        self._sin_armar()
        w.showNormal()
        w.resize(int(os.environ.get("CAP_ANCHO", "1600")), int(os.environ.get("CAP_ALTO", "900")))
        pedidas = [p for p in os.environ.get("CAP_PARTES", "").split(",") if p] or list(PARTES)
        self.g = self.todo(pedidas)
        QTimer.singleShot(100, self.siguiente)

    # ------------------------------------------------------------------ la mecánica: cada parte cede los ms que hay que esperar
    def _sin_armar(self):
        """El hilo del armado nace y no corre: el resto de la ventana, igual que con uno de verdad."""
        real = QThread.start

        def start(yo, *a, **k):
            if type(yo).__name__ in ("Trabajo", "Preanalisis"):
                return None
            return real(yo, *a, **k)
        QThread.start = start

    def siguiente(self):
        try:
            ms = next(self.g)
        except StopIteration:
            self.salir()
            return
        except Exception as ex:
            import traceback
            traceback.print_exc()
            self.di("se cortó: %s" % ex, False)
            self.salir()
            return
        QTimer.singleShot(max(0, int(ms or 0)), self.siguiente)

    def todo(self, pedidas):
        yield 5200
        if ISLA and os.environ.get("CAP_QML"):       # los .qml de otra carpeta (para probar un cambio sin tocar los del programa)
            import barra_qml
            de = barra_qml.CARPETA
            if self.w._isla_puesta():
                self.w.isla.ocultar()
            self.w.isla, barra_qml.CARPETA = None, os.environ["CAP_QML"]
            self.w._poner_estilo("isla", guardar=False)
            barra_qml.CARPETA = de
            yield 1200
        if ISLA and not self.w._isla_puesta():
            self.w._poner_estilo("isla", guardar=False)
            yield 1200
        for p in pedidas:
            print("---- %s" % p, flush=True)
            yield from getattr(self, "p_" + p)()
            yield from self.limpio()

    def di(self, que, bien):
        print("%s  %s" % ("BIEN" if bien else "MAL ", que), flush=True)
        if not bien:
            self.mal.append(que)
        return bien

    def foto(self, nombre):
        self.w.grab().save(os.path.join(self.salida, "isla_uso_%s%s%s.png" % ("" if ISLA else "clasico_", nombre, "_en" if INGLES else "")))
        print("      foto", nombre, flush=True)
        if INGLES and ISLA and self.aviso() is None and self.w._isla_puesta():
            self.queda_en_espanol(nombre)

    DE_LA_PERSONA = re.compile(r"Ana|Boda|Valeria|Mateo|Solo fotos|Quinceañera")      # (nombres de eventos y carpetas)

    def queda_en_espanol(self, donde, mas=()):
        es = sorted({x for x in self.textos() + list(mas) if self.ESPANOL.search(x) and not self.DE_LA_PERSONA.search(x)})
        self.di("%s: en inglés%s" % (donde, "" if not es else " (queda: %s)" % " | ".join(es)), not es)

    def salir(self):
        print("TODO BIEN" if not self.mal else "MAL: " + " · ".join(self.mal), flush=True)
        sys.stdout.flush()
        os._exit(0 if not self.mal else 1)

    # ------------------------------------------------------------------ lo de cada día
    def luego(self, f):
        QTimer.singleShot(0, f)

    @property
    def raiz(self):
        return self.w.isla.raiz if getattr(self.w, "isla", None) is not None else None

    def modo(self):
        return str(self.raiz.property("modo")) if ISLA and self.raiz is not None else ""

    def e(self):
        self.w.isla.sincronizar(forzar=True)
        return self.w.isla._ultimo["e"]

    def aviso(self):
        """El que esté abierto (los de elegir videos se preguntan directo al de QML, sin anotarse en popup_abierto)."""
        p, q = getattr(self.w, "popup_abierto", None), getattr(self.w, "popup_qml", None)
        return p if p is not None else q if q is not None and q.abierto() else None

    def popup(self, boton=None, foto="", espera=3500, asienta=750):
        """El aviso que salga: su foto y, si se dice, el botón (número, o su texto). Devuelve si salió."""
        t = time.time()
        while self.aviso() is None:
            if 1000 * (time.time() - t) > espera:
                return False
            yield 60
        yield asienta
        p = self.aviso()
        if p is None:
            return False
        if foto:
            self.foto(foto)
        if boton is not None:
            p.botones[boton].click()
            yield 650
        return True

    def sobre(self, rutas, encima=None):
        """Arrastrar desde fuera y soltar (o, con encima=foto, quedarse un momento encima)."""
        m = QMimeData()
        m.setUrls([QUrl.fromLocalFile(r) for r in rutas])
        c = self.w.rect().center()
        ev = QDragEnterEvent(c, Qt.CopyAction, m, Qt.LeftButton, Qt.NoModifier)
        ev.setAccepted(False)
        QApplication.sendEvent(self.w, ev)
        self.acepta = ev.isAccepted()
        if encima:
            yield 520
            self.foto(encima)
        if not self.acepta:
            QApplication.sendEvent(self.w, QDragLeaveEvent())
            return
        QApplication.sendEvent(self.w, QDropEvent(QPointF(c), Qt.CopyAction, m, Qt.LeftButton, Qt.NoModifier))
        yield 0

    def elige(self, n=3):
        """Los videos que saldrían, como los tendría puestos la persona (con los datos en blanco no hay ninguno)."""
        w = self.w
        for seccion, clave, cuantos in (("trailer", "plantillas_trailer", n - 1), ("largo", "plantillas_largas", 1)):
            for p in [x for x in w._plantillas_trailer(seccion)][:cuantos]:
                if not p["marcada"]:
                    w._marcar_plantilla_trailer(p["nombre"], clave)

    def en_sala(self, tope=9000):
        self.elige()
        t = time.time()
        while 1000 * (time.time() - t) < tope:
            if self.w._en_espera and self.w.copia is None and self.w.flujo is None and not self.w.sala.contando():
                break
            yield 120
        yield 1600

    def empieza(self):
        """«Empezar» de verdad (_play), con el armado que no corre."""
        w = self.w
        self.luego(w._empezar_barra)
        for _ in range(60):
            if w.trabajo is not None or self.aviso() is not None:
                break
            yield 100
        yield 200

    def avanza(self, n=6):
        """Como habla el armado: unas líneas del análisis."""
        w = self.w
        fotos = sorted(f for f in os.listdir(w._carpetas[0]) if f.lower().endswith(".jpg")) if w._carpetas and os.path.isdir(w._carpetas[0]) else []
        for i, f in enumerate(fotos[:n]):
            w._linea("  %d/%d  %s | 6000x4000 · Sony ILCE-7M4 · nítida %d %%" % (i + 1, len(fotos), f, 88 + i))
            yield 140

    def termina(self, evento="BODA 2026-12-19", avisos=(), falla=0):
        """El final del armado: los videos que salían, con archivos de verdad (vacíos) para abrir. falla: cuántos no salieron."""
        w, c = self.w, os.path.join(self.salida, "VIDEO TERMINADO")
        os.makedirs(c, exist_ok=True)
        videos = ["%s - %s" % (evento, e) for e in w.versiones.filas]
        falla = videos[len(videos) - falla:]
        print("      salen:", " · ".join(w.versiones.filas), flush=True)
        lista = []
        for v in videos:
            r = os.path.join(c, v + ".mov")
            if v not in falla:
                with open(r, "wb") as f:
                    f.write(b"\0" * 1024)
            lista.append((v, v not in falla, r if v not in falla else ""))
        with self.motor._CANDADO_ESTADO:             # (lo que anota el armado de verdad al terminar)
            d = self.motor.leer_estado()
            d.update(evento=evento, timelines=[v for v, ok, _ in lista if ok])
            self.motor.guardar_estado(d)
        self.motor.marcar_terminado(evento, lista)
        w._fin({"evento": evento, "videos": lista, "carpeta": c, "avisos": list(avisos)})
        w._liberar()

    def limpio(self):
        """Entre parte y parte: sin trabajo, sin cola y sin evento."""
        w, motor = self.w, self.motor
        p = self.aviso()
        if p is not None:
            p.botones[-1].click()
            yield 500
        w._callar_avisos()
        if w.trabajo is not None:
            w._fallo("Cancelado por la persona")
            w._liberar()
        w._callar_avisos()
        motor.vaciar_cola()
        motor.olvidar_pendiente()
        w._final_fijo = False
        w._quitar_reserva()
        w._hacer_proyecto_nuevo()
        for _ in range(60):
            if w.flujo is None and not w._carpetas:
                break
            yield 100
        w._sigue_a_la_pagina()
        w._ir("Inicio")
        if ISLA:
            self.raiz.calla()
        yield 1100

    def textos(self):
        """Todo lo que se lee en Isla ahora mismo: [(texto, pieza)]."""
        out, pila = [], [self.raiz]
        while pila:
            x = pila.pop()
            try:
                if not x.property("visible") or float(x.property("opacity") or 0) < 0.05:
                    continue
            except Exception:
                continue
            if x.metaObject().className().startswith("QQuickText") and str(x.property("text") or "").strip():
                out.append(str(x.property("text")))
            pila += list(x.childItems())
        return out

    def lee(self, *trozos):
        t = " | ".join(self.textos())
        return all(x in t for x in trozos)

    # ================================================================== las partes
    def p_cola(self):
        """Soltar otro evento mientras arma: que se vea en la cola, cuántos y cuáles, y que se pueda quitar."""
        w = self.w
        yield from self.sobre([self.boda])
        yield from self.en_sala()
        yield from self.empieza()
        self.di("empieza a trabajar", w.trabajo is not None)
        yield from self.avanza()
        yield 900
        yield from self.sobre([os.path.join(self.zona, "XV Valeria")], encima="cola_encima")
        self.di("con un armado en marcha recibe otra carpeta", self.acepta)
        if ISLA:
            self.di("y al soltarla, la pieza vuelve a su sitio", not self.raiz.property("arrastra"))
        si = yield from self.popup(0, "cola_pregunta")
        self.di("pregunta de quién es", si)
        yield 700
        self.foto("cola_uno")
        self.di("quedó en la cola", len(self.motor.leer_cola()) == 1)
        yield from self.sobre([os.path.join(self.zona, "Bautizo Mateo")])
        yield from self.popup(0)
        yield 7600
        self.foto("cola_dos")
        self.di("dos en la cola", len(self.motor.leer_cola()) == 2)
        if ISLA:
            c = self.e().get("cola") or []
            self.di("Isla sabe cuáles esperan: %s" % c, c == ["XV Valeria", "Bautizo Mateo"])
        yield from self.sobre([self.boda])
        yield 900
        self.foto("cola_repetida")
        self.luego(w._menu_cola)
        si = yield from self.popup(-1, "cola_lista", espera=6000)
        self.di("la cola se ve entera, con «Vaciar»", si)
        self.termina()
        yield 2600
        self.foto("cola_final")
        if ISLA:                                     # el siguiente, solo: pasa por la sala en un instante y nada es del de antes
            w._empezar_de_cola()
            for _ in range(80):
                if w.trabajo is not None or self.aviso() is not None:
                    break
                yield 100
            yield 2600
            self.foto("cola_sigue")
            self.di("el siguiente empieza solo", w.trabajo is not None and [os.path.basename(c) for c in w._carpetas] == ["XV Valeria"])
            self.di("con sus fotos, no las del de antes", w.isla._fotos_de == tuple(w._carpetas))
            self.di("y queda el otro", self.e()["cola"] == ["Bautizo Mateo"])

    def p_soltar(self):
        """Varias carpetas, una que no sirve, una repetida y una foto suelta."""
        w = self.w
        yield from self.sobre([os.path.join(self.zona, "Facturas")])
        yield 1600
        self.foto("soltar_no_sirve")
        self.di("una que no sirve: lo dice y sigue vacía", not w._carpetas)
        yield from self.sobre([self.boda, os.path.join(self.zona, "Boda Ana y José - fiesta")])
        yield from self.en_sala()
        self.di("dos de una vez", len(w._carpetas) == 2)
        self.foto("soltar_dos")
        yield from self.sobre([self.boda])
        yield from self.en_sala()
        self.di("una repetida no se suma dos veces", len(w._carpetas) == 2)
        self.foto("soltar_repetida")
        yield from self.sobre([os.path.join(self.zona, "Facturas")])
        yield 1800
        self.foto("soltar_no_sirve_con_sala")
        self.di("una que no sirve, con otras puestas: siguen", len(w._carpetas) == 2)
        if ISLA:                                     # lo que lleva el análisis mientras se elige, y copiar de una USB (se puede cancelar)
            class Corre:
                corrio, cancelar = True, False

                def isRunning(yo):
                    return True

                def estado(yo):
                    return {"pasos": {"analizar": {"pct": 0.42}}}
            antes = getattr(w, "preanalisis", None)
            w.preanalisis = w._pg_espera = Corre()
            yield 1500
            self.foto("soltar_analizando")
            self.di("dice lo que lleva el análisis", self.e()["analiza"] == 0.42)
            w.preanalisis, w._pg_espera = antes, None
            w.copia, w._copia_a_la_vista, w.boton._prog = Corre(), True, 0.35
            yield 1500
            self.foto("soltar_copiando")
            self.di("copiando: cuánto va", self.modo() == "mirando" and self.lee("35 %"))
            w.isla._haz("cancelar_copia", 0)
            self.di("y se puede cancelar", w.copia.cancelar is True)
            w.copia = None
            yield 1200
        # ---- material nuevo para un evento con nombre y «Armar solo al soltar»: la cuenta atrás
        w.e_nombre.setText("Ana y José")
        self.motor.poner_datos_evento({"nombre_xv": "Ana y José"})
        w.ch_auto.setChecked(True)
        yield from self.sobre([os.path.join(self.zona, "Bautizo Mateo")])
        for _ in range(60):
            if w.flujo == "cuenta":
                break
            yield 100
        yield 1300
        self.foto("soltar_cuenta")
        self.di("material nuevo: avisa que empieza solo", w.flujo == "cuenta" and (not ISLA or self.lee("Empiezo en") or self.lee("Starting in")))
        if ISLA:
            w.isla._haz("aviso_boton", 0)
        else:
            w.hoja.botones[1].click()
        yield 1500
        self.di("«Ahora no» lo deja en la sala", w.flujo is None and w.trabajo is None and (not ISLA or self.modo() == "sala"))
        w.ch_auto.setChecked(False)
        yield from self.limpio()
        yield from self.sobre([os.path.join(self.zona, "Solo fotos")])
        yield from self.en_sala()
        self.foto("soltar_sin_video")
        if ISLA:
            self.di("sin ningún video: dice qué falta", self.e().get("faltan") == ["video"])
        yield from self.limpio()
        yield from self.sobre([os.path.join(os.path.dirname(self.zona), "material", "foto suelta.jpg")])
        yield 3500
        self.foto("soltar_foto_suelta")
        print("      foto suelta: carpetas %s · en espera %s · material %s" % (w._carpetas, w._en_espera, w.material), flush=True)

    def p_cancelar(self):
        w = self.w
        yield from self.sobre([self.boda])
        yield from self.en_sala()
        yield from self.empieza()
        yield from self.avanza()
        yield 3600
        cancela = (lambda: w.isla._haz("cancelar", 0)) if ISLA else (lambda: w.trabajo_qml.raiz.cancelarClic.emit())
        self.luego(cancela)
        yield from self.popup(1, "cancelar_pregunta")
        self.di("«Seguir» sigue", w.trabajo is not None and not w.versiones.b_cancelar.text().startswith("Cancelando"))
        self.luego(cancela)
        yield from self.popup(0)
        yield 500
        self.foto("cancelar_cancelando")
        self.luego(cancela)
        si = yield from self.popup(-1, "cancelar_otra_vez", espera=900)
        self.di("cancelando ya no vuelve a preguntar", not si)
        w._fallo(__import__("trailer_xv").CANCELADO)
        w._liberar()
        yield 1700
        self.foto("cancelar_cancelado")
        if ISLA:
            self.di("cancelado: lo dice sin tratarlo de fallo", self.modo() == "error" and any(t.lower().startswith("cancel") for t in self.textos()))
        yield 6800
        self.foto("cancelar_vuelve")
        self.di("vuelve a la sala con lo suyo", w._en_espera and len(w._carpetas) == 1 and (not ISLA or self.modo() == "sala"))
        # ---- un fallo de verdad, y seguir donde se quedó
        yield from self.empieza()
        yield from self.avanza(4)
        self.motor._anotar(op=dict(evento="BODA", render=True), evento="BODA Ana y José", etapa="armando los videos", pases=["1min"], plantillas={}, renderizadas=[])
        w._fallo("DaVinci se cerró solo a mitad del render")
        w._liberar()
        si = yield from self.popup(None, "fallo_aviso")
        self.di("el fallo se avisa y ofrece continuar", si and len(self.aviso().botones) == 3)
        self.aviso().botones[2].click()
        yield 900
        self.foto("fallo_pagina")
        yield 7000
        self.foto("fallo_vuelve")
        self.luego(w._ofrecer_continuar)
        si = yield from self.popup(0, "continuar_pregunta")
        self.di("al abrir otra vez, se ofrece seguir", si)
        yield 900
        self.di("«Continuar» sigue", w.trabajo is not None)
        self.foto("continuar_sigue")

    def p_final(self):
        w = self.w
        yield from self.sobre([self.boda])
        yield from self.en_sala()
        yield from self.empieza()
        yield from self.avanza(4)
        self.termina(avisos=["El vertical no se pudo armar: faltan tomas de pie."], falla=1)
        si = yield from self.popup(-1, "final_aviso_popup", espera=2500)
        print("      final con aviso: popup %s" % si, flush=True)
        yield 1500
        self.foto("final_aviso")
        vs = w.trabajo_qml.raiz.property("versiones")
        vs = vs.toVariant() if hasattr(vs, "toVariant") else vs
        for v in vs or []:
            w.trabajo_qml.raiz.abrirVideo.emit(v["etq"])
        yield 900
        print("      abiertos:", self.abiertos, flush=True)
        w.trabajo_qml.raiz.abrirCarpeta.emit()
        yield 300
        self.di("se abre la carpeta", "carpeta" in self.abiertos)
        w.trabajo_qml.raiz.volverClic.emit()
        yield 1500
        self.foto("final_inicio")
        # ---- y otro evento seguido: nada del anterior
        if ISLA:
            antes = list(w.isla._fotos)
        yield from self.sobre([os.path.join(self.zona, "XV Valeria")])
        t, vio = time.time(), False
        while time.time() - t < 6:
            if ISLA and self.modo() == "sala":
                f = list(self.w.isla._ultimo.get("e", {}).get("fotos") or [])
                if f and f == antes:
                    vio = True
            if w._en_espera and w.flujo is None and time.time() - t > 2.5:
                break
            yield 60
        yield 500
        self.foto("final_otro_evento")
        if ISLA:
            self.di("otro evento seguido: ni una foto del anterior", not vio)
            e = self.e()
            self.di("ni sus botones ni su nombre", not e["hecho"] and "Ana" not in str(e["nombre"]))
        yield from self.empieza()
        yield 1200
        self.foto("final_otro_empieza")

    def p_armado(self):
        """Un evento ya armado: verlo, editarlo en DaVinci, sacarlo de nuevo y armarlo otra vez."""
        w, motor = self.w, self.motor
        yield from self.sobre([self.boda])
        yield from self.en_sala()
        import rutas
        ev = "BODA 2026-12-19"
        c = rutas.plantillas_evento(ev)
        os.makedirs(c, exist_ok=True)
        for n in ("VIDEO FINAL HORIZONTAL 1 MIN", "VIDEO FINAL HORIZONTAL 3 MIN"):
            with open(os.path.join(c, n + ".drp"), "wb") as f:
                f.write(b"\0" * 256)
        with motor._CANDADO_ESTADO:
            d = motor.leer_estado()
            d.update(evento=ev, terminado=ev, timelines=[ev + " - VIDEO FINAL HORIZONTAL 1 MIN", ev + " - VIDEO FINAL HORIZONTAL 3 MIN"], huella=motor.huella())
            motor.guardar_estado(d)
        w.resultado = {"evento": ev, "videos": [("x", True, "")], "carpeta": self.salida}
        w._en_espera = False
        w.chip_videos.show()
        w._sub_material()
        yield 1500
        self.foto("armado_inicio")
        if ISLA:
            print("      a mano en Isla:", [h[1] for h in self.e()["hecho"]], "· modo", self.modo(), flush=True)
            hay = [h[0] for h in self.e()["hecho"]]
            self.di("a mano: videos, editar y renderizar lo editado", {"videos", "editar", "renderizar"} <= set(hay))
        hecho = []
        w_editar, w_render = motor.abrir_video_editable, w._arrancar
        motor.abrir_video_editable = lambda info, video, evento=None: (hecho.append(("editar", video)), video)[1]
        self.luego(w._editar_en_davinci)
        yield from self.popup(0, "armado_editar")
        yield 900
        self.di("editar en DaVinci pide cuál y lo abre", hecho and hecho[0][0] == "editar")
        self.foto("armado_editado")
        w._arrancar = lambda op, *a, **k: hecho.append(("render", op.get("videos")))
        self.luego(w._renderizar_editado)
        yield from self.popup(0, "armado_renderizar")
        yield 500
        self.di("renderizar lo editado pregunta cuáles", hecho[-1][0] == "render" and hecho[-1][1])
        self.luego(w._empezar_barra)
        si = yield from self.popup(2, "armado_otra_vez")
        self.di("armar otra vez pregunta antes", si)
        motor.abrir_video_editable, w._arrancar = w_editar, w_render

    # ---- (25-dic, la persona: «debe funcionar con DaVinci Free y Studio y Premiere Pro, y sin ellos también»)
    GRATIS = {"id": "davinci", "nombre": "DaVinci Resolve", "version": "21.2.0", "ruta": "no", "seguro": True}
    PREMIERE = {"id": "premiere", "nombre": "Adobe Premiere", "version": "26.5.0", "ruta": "no", "seguro": True}
    STUDIO = {"id": "davinci_studio", "nombre": "DaVinci Resolve Studio", "version": "21.2.2", "ruta": "no", "seguro": True}

    def linea(self, evento):
        """La línea neutra que deja el armado sin DaVinci (una de una toma: aquí se mira la ventana)."""
        import rutas
        c = os.path.join(rutas.DATOS, "lineas", rutas.limpiar_nombre(evento))
        os.makedirs(c, exist_ok=True)
        toma = os.path.join(self.boda, "C0001.MP4")
        with open(os.path.join(c, "1min.json"), "w", encoding="utf-8") as f:
            json.dump({"version": 1, "nombre": evento + " - 1min", "fps": 25, "ancho": 1920, "alto": 1080, "dura": 100, "inicio": 0, "clips": [
                {"tipo": "video", "ruta": toma, "pista": 1, "desde": 0, "hasta": 100, "entrada_s": 0.5}], "transiciones": [], "textos": [], "sonidos": []}, f)

    def p_apagado(self):
        """Con editores.LISTO apagado, el programa es el de siempre, tenga el cliente lo que tenga (hasta con líneas de un evento)."""
        import editores
        w, ev = self.w, "BODA 2026-12-21"
        antes = editores.LISTO, editores.instalados, os.environ.get("TRAILER_EDITOR"), os.environ.pop("TRAILER_SIN_DAVINCI", None), editores._davinci
        editores.LISTO, editores.instalados, editores._davinci = False, lambda: [dict(self.GRATIS), dict(self.PREMIERE)], lambda con_version=True: None
        os.environ["TRAILER_EDITOR"] = ""
        self.di("apagado y sin ningún DaVinci: como siempre", editores.modo() == "studio" and editores.poner_modo() == "studio")
        self.di("y lo que dejó puesto otro programa abierto antes no manda", os.environ.get("TRAILER_EDITOR_SOLO") == "1")
        os.environ["TRAILER_EDITOR"] = "propio"
        self.di("tampoco para encenderlo", editores.poner_modo() == "studio" and editores.poner_modo(hijo=True) == "studio")
        os.environ["TRAILER_EDITOR"] = "propio"
        os.environ.pop("TRAILER_EDITOR_SOLO", None)
        self.di("solo TRAILER_EDITOR=propio, puesto a mano, lo enciende", editores.modo() == "propio" and editores.poner_modo() == "propio")
        os.environ["TRAILER_EDITOR"] = "studio"
        self.linea(ev)
        w._editores = None
        w._mirar_editores()
        yield 700
        yield from self.sobre([self.boda])
        yield from self.en_sala()
        yield from self.empieza()
        yield from self.avanza(3)
        self.di("el último paso se llama como siempre", "Plantilla DaVinci" in [n for _c, n in w.pasos.pasos] or INGLES)
        self.termina(ev)
        yield 3600
        self.foto("editor_apagado_final")
        t = w.trabajo_qml.raiz.property("editarEn")
        self.di("en el final, ningún botón nuevo", not (t.toVariant() if hasattr(t, "toVariant") else t))
        w.trabajo_qml.raiz.volverClic.emit()
        yield 1500
        if ISLA:
            self.di("en el Inicio, los de siempre: %s" % [h[0] for h in self.e()["hecho"]], [h[0] for h in self.e()["hecho"]] == ["videos", "editar", "renderizar"])
        self.di("ni el botón del estilo de siempre", w.chip_editar.isHidden())
        w._ir("Ajustes")
        yield 1300
        self.foto("editor_apagado_ajustes")
        d = w._datos_ajustes()
        claves = [x["clave"] for x in d["interruptores"] + d["rendimiento"]]
        self.di("en Ajustes, los %d de siempre" % len(claves), "editor" not in claves and set(editores.SOLO_DAVINCI) <= set(claves) and len(claves) == (15 if os.name == "nt" else 14))
        w._ir("Inicio")
        editores.LISTO, editores.instalados, _e, sin, editores._davinci = antes
        os.environ["TRAILER_EDITOR"] = antes[2] or "studio"
        if sin is not None:
            os.environ["TRAILER_SIN_DAVINCI"] = sin

    def renderiza(self):
        """El motor propio, haciendo un video (sus líneas del registro, y ahora.json y ahora.jpg de mentira): la página lo sigue."""
        import rutas
        w, c = self.w, os.path.join(rutas.DATOS, "editor_propio")
        os.makedirs(c, exist_ok=True)
        fotos = sorted(f for f in os.listdir(self.boda) if f.lower().endswith(".jpg"))
        etq = list(w.versiones.filas)[0]
        w._linea("== Renderizando ==")
        vistos, partes = [], []
        for n in range(6):
            shutil.copy2(os.path.join(self.boda, fotos[-1 - n]), os.path.join(c, "ahora.jpg"))
            os.utime(os.path.join(c, "ahora.jpg"))
            with open(os.path.join(c, "ahora.json"), "w", encoding="utf-8") as f:
                json.dump({"v": 1, "linea": "BODA 2026-12-19 - " + etq, "paso": "tomas", "pct": 11.0 + 13 * n, "hora": time.time()}, f)
            w._linea("  %d s  %s Rendering %d%% | 15min Ready for background render 0%%" % (4 * n, etq, 10 + 13 * n))
            yield 2300
            d = next(d for k, d in w._esc_datos if k == "datos_armado").render
            vistos.append(str(d.get("u") or ""))
            partes.append(round(d.get("p") or 0, 2))
            if n == 2:
                yield 1500
                self.foto("editor_sin_render")
        self.di("el render enseña el cuadro que se está haciendo", len(set(vistos)) >= 5 and all("ahora.jpg?" in x for x in vistos[1:]))
        self.di("y su avance de verdad: %s" % partes, partes == sorted(partes) and partes[-1] == 0.76)
        if ISLA:
            tr = [x for x in self.textos()]
            print("      se lee:", tr[:8], flush=True)

    def p_editores(self):
        """Armado SIN DaVinci: sin ningún editor, con el gratis, con Premiere y con los dos; qué botones salen, los pasos, y Ajustes."""
        import editores
        import trabajo_aparte
        w, motor, ev = self.w, self.motor, "BODA 2026-12-20"      # (otro que el de p_armado, que deja sus .drp: ese es de Studio)
        abiertos, pedidos, espera = [], [], {"s": 1.6}
        listo, editores.LISTO = editores.LISTO, True
        reales = editores.instalados, editores.lanzar, trabajo_aparte.correr_y_esperar, editores._carpeta_guiones, editores._corre
        guiones = os.path.join(self.salida, "guiones")
        editores.lanzar = lambda e: abiertos.append(e["id"])
        editores._carpeta_guiones = lambda: guiones       # (nunca en el DaVinci de esta computadora)
        editores._corre = lambda n: False

        def aparte(nombre, op, log, avance=None, seguir=None):
            pedidos.append((nombre, op["editor"]))
            if nombre == "editar_en":
                time.sleep(espera["s"])
                if espera.get("falla"):
                    raise RuntimeError("Ese evento todavía no tiene videos armados.")
                hechos = editores.preparar
                editores.preparar = lambda *a, **k: {"videos": [{"davinci": "D:\\x\\1min.otio", "premiere": "D:\\x\\1min.xml", "linea": linea,
                                                                "faltan": espera.get("faltan") or [], "avisos": ["Los textos van dibujados."]}], "carpeta": self.salida, "juntos": ""}
                try:
                    return True, editores.abrir(op["evento"], op["editor"], lanza=False)
                finally:
                    editores.preparar = hechos
            return True, {}
        trabajo_aparte.correr_y_esperar = aparte
        self.linea(ev)
        linea = editores.lineas_de(ev)[0][1]
        editores.elegir("propio")
        self.di("sin DaVinci, el motor propio", editores.propio() and motor._dvr().__name__ == "davinci_virtual")
        for caso, lista, dice in (("sin", [], []), ("gratis", [self.GRATIS], ["Editar en DaVinci"]), ("premiere", [self.PREMIERE], ["Editar en Premiere"]),
                                  ("dos", [self.GRATIS, self.PREMIERE], ["Editar en DaVinci", "Premiere"])):
            editores.instalados = lambda l=lista: [dict(e) for e in l]
            w._mirar_editores()
            yield 500
            yield from self.sobre([self.boda])
            yield from self.en_sala()
            yield from self.empieza()
            self.di("%s: arma sin pedir nada" % caso, w.trabajo is not None)
            yield from self.avanza(3)
            if caso == "sin":
                self.di("los pasos, sin nombrar a DaVinci", not any("DaVinci" in n for _c, n in w.pasos.pasos))
                yield from self.renderiza()
            pedidos.clear()
            self.termina(ev)
            yield 4200
            self.foto("editor_%s_final" % caso)
            t = w.trabajo_qml.raiz
            hay = [list(x) for x in t.property("editarEn").toVariant()] if hasattr(t.property("editarEn"), "toVariant") else [list(x) for x in t.property("editarEn") or []]
            self.di("%s, al terminar: %s" % (caso, [x[1] for x in hay]), [x[1] for x in hay] == [__import__("i18n").traducir(x) for x in dice])
            self.di("%s: sus archivos se hacen solos" % caso, [p for p in pedidos if p[0] == "preparar_editor"] == [("preparar_editor", e["id"]) for e in lista])
            if ISLA and caso == "sin":
                self.di("sin editor, no se nombra a DaVinci", not any("DaVinci" in x for x in self.textos()))
            if lista:
                abiertos.clear()
                espera.update(faltan=["D:\\a.mp4", "D:\\b.mp4"] if caso == "premiere" else [])
                t.editarClic.emit(hay[0][0])
                si = yield from self.popup(None, "editor_%s_prepara" % caso, asienta=900)
                self.di("%s: dice que lo prepara" % caso, si and w.popup_qml.raiz.property("titulo") == __import__("i18n").traducir("Preparando para editar"))
                yield 1500
                self.foto("editor_%s_pasos" % caso)
                self.di("%s: en el mismo cuadro, los pasos" % caso, self.aviso() is not None and w.popup_qml.raiz.property("titulo") ==
                        __import__("i18n").traducir("Ahora, en %s" % ("Premiere" if caso == "premiere" else "DaVinci")))
                self.di("%s: abre el programa" % caso, abiertos == [lista[0]["id"]])
                copia = QApplication.clipboard().text()
                self.di("%s: la ruta va copiada solo si hay que pegarla" % caso, (copia == "D:\\x\\1min.xml") if caso == "premiere" else copia != "D:\\x\\1min.otio")
                if caso == "gratis":                     # con el teclado: Tab, el aro pasa a «No me sale», Intro
                    for tecla in (Qt.Key_Tab, Qt.Key_Return):
                        for tipo in (QEvent.KeyPress, QEvent.KeyRelease):
                            QApplication.sendEvent(w.popup_qml.widget, QKeyEvent(tipo, tecla, Qt.NoModifier))
                        yield 250
                    yield 1700
                    self.foto("editor_gratis_no_me_sale")
                    self.di("«No me sale»: las teclas, con la ruta copiada", self.aviso() is not None and QApplication.clipboard().text() == "D:\\x\\1min.otio")
                self.aviso().botones[0].click()
                yield 700
                self.di("%s: y se cierra" % caso, self.aviso() is None)
                QApplication.clipboard().clear()
            if caso == "dos":                            # en segundo plano: al acabar, los pasos salen solos; y un fallo se cuenta
                n = len([p for p in pedidos if p[0] == "editar_en"])
                espera["s"] = 3.4
                t.editarClic.emit("premiere")            # (doble clic)
                t.editarClic.emit("premiere")
                yield from self.popup(0, asienta=300)
                self.di("en segundo plano, el cuadro se va, y uno solo", self.aviso() is None)
                t.editarClic.emit("premiere")            # (cerrado y pulsado otra vez: el mismo cuadro, sin empezar de nuevo)
                si = yield from self.popup(0, asienta=300, espera=1200)
                self.di("pulsado otra vez, vuelve el mismo cuadro", si and len([p for p in pedidos if p[0] == "editar_en"]) == n + 1)
                yield from self.popup(0, espera=4000)
                self.di("y los pasos salen solos al acabar", abiertos[-1] == "premiere" and self.aviso() is None)
                espera["s"] = 0.6
                t.editarClic.emit("premiere")
                si = yield from self.popup(0, asienta=1800, espera=2500)
                self.di("y después, «Editar» sigue sirviendo", si and len([p for p in pedidos if p[0] == "editar_en"]) == n + 2)
                espera["s"] = 1.6
                espera["falla"] = True
                t.editarClic.emit("davinci")
                yield 2600
                self.foto("editor_falla")
                self.di("un fallo se cuenta y no se queda preparando", self.aviso() is not None and "todavía no tiene" in str(w.popup_qml.raiz.property("texto")) or INGLES)
                self.aviso().botones[0].click()
                espera["falla"] = False
                yield 600
            t.volverClic.emit()
            yield 1700
            self.foto("editor_%s_inicio" % caso)
            if ISLA:
                self.di("%s, en el Inicio: %s" % (caso, [h[1] for h in self.e()["hecho"]]), [h[0] for h in self.e()["hecho"]] == ["videos"] + ["editar_en:" + e["id"] for e in lista])
            else:
                self.di("%s, en el Inicio: su botón" % caso, w.chip_editar.isHidden() == (not lista))
            w._ir("Ajustes")
            yield 1500
            self.foto("editor_%s_ajustes" % caso)
            fichas = {x["clave"]: x for x in w._datos_ajustes()["interruptores"]}
            self.di("%s, en Ajustes: «%s»" % (caso, fichas.get("editor", {}).get("texto")), fichas["editor"]["texto"] == {"sin": "Sin editor", "premiere": "Premiere"}.get(caso, "DaVinci gratis")
                    and fichas["editor"]["fijo"] and not set(fichas) & set(editores.SOLO_DAVINCI))
            w._ir("Inicio")
            yield from self.limpio()
            self.linea(ev)
        # ---- con DaVinci Studio: todo como siempre, y en Ajustes se puede armar sin él
        hay_studio, editores.hay_studio, editores.instalados = editores.hay_studio, lambda: True, lambda: [dict(self.STUDIO), dict(self.PREMIERE)]
        editores.elegir("studio")
        w._mirar_editores()
        yield 600
        w._ir("Ajustes")
        yield 1500
        self.foto("editor_studio_ajustes")
        ficha = lambda: next(x for x in w._datos_ajustes()["interruptores"] if x["clave"] == "editor")      # noqa: E731
        self.di("con Studio: «%s», encendido" % ficha()["texto"], ficha()["texto"] == "DaVinci Studio" and ficha()["si"] and not ficha()["fijo"])
        self.di("con Studio están los de siempre", {"nitidez", "cache", "super", "rescate"} <= {x["clave"] for x in w._datos_ajustes()["interruptores"]})
        self.di("con Studio, un evento armado en DaVinci: nada nuevo", w._editar_donde("BODA DE STUDIO") == [])
        self.di("y uno armado antes sin DaVinci, a su Studio", [x[0] for x in w._editar_donde(ev)] == ["davinci_studio", "premiere"])
        w._acciones_ajustes()["interruptor"]({"clave": "editor", "si": False})
        yield 1800
        self.foto("editor_studio_sin")
        self.di("apagado: «%s», y se arma sin él" % ficha()["texto"], ficha()["texto"] == "Sin DaVinci" and editores.propio())
        w._acciones_ajustes()["interruptor"]({"clave": "editor", "si": True})
        yield 1500
        self.di("encendido otra vez: DaVinci", ficha()["texto"] == "DaVinci Studio" and not editores.propio() and getattr(motor._dvr, "__name__", "") == "_dvr")
        w._ir("Inicio")
        editores.hay_studio, editores.LISTO = hay_studio, listo
        editores.instalados, editores.lanzar, trabajo_aparte.correr_y_esperar, editores._carpeta_guiones, editores._corre = reales

    def p_ventana(self):
        """Minimizar y volver, maximizar y cambiar de estilo, a mitad del trabajo."""
        w = self.w
        yield from self.sobre([self.boda])
        yield from self.en_sala()
        yield from self.empieza()
        yield from self.avanza()
        yield 3600
        self.foto("ventana_trabajo")
        w.showMinimized()
        yield 1200
        if ISLA:
            self.di("minimizada no se mueve nada", not self.raiz.property("activa"))
        yield from self.avanza(3)
        w.showNormal()
        yield 1200
        if ISLA:
            self.di("al volver, viva otra vez", bool(self.raiz.property("activa")))
        self.foto("ventana_vuelve")
        w._maximizar()
        yield 1200
        self.foto("ventana_maximizada")
        w._maximizar()
        yield 900
        if ISLA:                                     # maximizar con un aviso abierto: lo tapa todo
            self.luego(lambda: w._popup("Se maximiza con él abierto.", titulo="Un aviso"))
            yield from self.popup()
            w._maximizar()
            yield 1100
            self.foto("ventana_aviso_maximizada")
            self.di("un aviso abierto sigue a la ventana", w.popup_qml.widget.size() == w.size())
            w._maximizar()
            yield 700
            self.aviso().botones[0].click()
            yield 700
        w._ir("Ajustes")
        yield 1300
        self.foto("ventana_ajustes_trabajando")
        if not ISLA:
            w._ir("Inicio")
            yield 1500
            self.foto("ventana_vuelve_de_ajustes")
        if ISLA:
            w._acciones_ajustes()["estilo_ventana"]("clasico")
            yield 1800
            self.foto("ventana_a_clasico_ajustes")
            w._ir("Inicio")
            yield 1300
            self.foto("ventana_a_clasico")
            self.di("a mitad, la de siempre con su página", w.paginas.isVisible() and w.panel_trabajo.isVisible() and w.trabajo is not None)
            yield from self.avanza(3)
            w._acciones_ajustes()["estilo_ventana"]("isla")
            yield 1500
            self.foto("ventana_a_isla")
            self.di("y otra vez Isla, trabajando", self.modo() in ("fino", "amplio"))
            self.termina()
            yield 1500
            w._poner_estilo("clasico", guardar=False)
            yield 1500
            self.foto("ventana_final_clasico")
            w._poner_estilo("isla", guardar=False)
            yield 1200
            self.foto("ventana_final_isla")
            self.di("el final sigue ahí tras ir y volver", self.modo() == "final")

    def p_avisos(self):
        w = self.w
        w.actualizacion = {"version": "1.9.150", "ruta": "no"}
        instalar = []
        w._instalar_ahora = lambda: instalar.append(1)
        w.b_actualizar.show()
        w.l_act.setText("Versión 1.9.150 lista: se instala sola al cerrar el programa. ")
        w.l_act.show()
        w._avisar("La versión 1.9.150 ya está lista: se instala al cerrar el programa (o pulsa «Instalar ahora»).")
        yield 1200
        self.foto("avisos_version")
        yield 7000
        self.foto("avisos_version_queda")
        if ISLA:
            self.di("la versión lista se queda, con su botón", self.lee("1.9.150"))
            w.isla._haz("aviso_boton", 0)
            self.di("«Instalar ahora» instala", len(instalar) == 1)
            self.raiz.calla()
            yield 400
            w._ir("Ajustes")
            yield 1500
            self.foto("avisos_version_ajustes")
            w.isla._haz("a:buscar", 0)
            yield 200
            self.di("quitado el aviso, desde Ajustes también se instala", len(instalar) == 2)
            w._ir("Inicio")
        if ISLA:                                     # tocar un aviso para leerlo entero no le quita su botón; y se vuelve a dar al cambiar de estilo
            w._avisar("La versión 1.9.150 ya está lista: se instala al cerrar el programa (o pulsa «Instalar ahora»).")
            yield 700
            w.isla._haz("aviso_mas", 0)
            yield 500
            self.foto("avisos_version_entero")
            self.di("leído entero, su botón sigue", self.lee("se instala al cerrar", "Instalar ahora"))
            self.raiz.calla()
            yield 400
            w._poner_estilo("clasico", guardar=False)
            yield 900
            self.foto("avisos_version_en_clasico")
            self.di("al pasar al de siempre, el aviso con su botón", w.b_actualizar.isVisible())
            w._poner_estilo("isla", guardar=False)
            yield 1300
            self.di("y al volver a Isla", self.lee("1.9.150", "Instalar ahora"))
            self.raiz.calla()
        w.b_actualizar.hide()
        w.actualizacion = None
        w.l_act.setText("")
        w.aviso.hide()
        yield 900
        self.luego(lambda: w._si("Quedan 3.1 GB y hacen falta 12.0.", "Armar sin renderizar", "Cancelar", "aviso", titulo="Disco lleno", icono="disco", aro=3.1 / 12))
        yield from self.popup(1, "avisos_disco")
        w._avisar("Sin espacio para renderizar: libera espacio y vuelve a pulsar ▶.", "warn", ("Borrar caché", lambda: None))
        yield 900
        self.foto("avisos_borrar_cache")
        if ISLA:
            self.raiz.calla()
        self.luego(lambda: w._pedir_permisos([{"nombre": "Rutas largas", "para": "carpetas de eventos con nombres largos"}, {"nombre": "Leer todos los discos", "para": "usar el material donde esté"}]))
        yield from self.popup(1, "avisos_permisos")
        if ISLA:                                     # el anillo de la prueba gratis aterriza en Ajustes, que es donde se ve
            x, y, lado = w.isla.sitio_prueba()
            aj = next((c[1].center() for c in w.isla.teclado.todas() if c[3] in ("Ajustes", "Settings")), None)
            self.di("el anillo de la prueba vuela a Ajustes", aj is not None and abs(x + lado / 2 - aj.x()) < 6 and abs(y + lado / 2 - aj.y()) < 6)
        import licencia
        import prueba_gratis
        guarda = (licencia.local, licencia.saltar, licencia.resumen, prueba_gratis.para_ver, prueba_gratis.empezar, licencia.activar)
        licencia.local, licencia.saltar, prueba_gratis.disponible = (lambda *a: None), (lambda *a: False), (lambda *a: True)
        licencia.activar = lambda *a: (_ for _ in ()).throw(RuntimeError("en la prueba no se activa nada"))
        empezada = []
        prueba_gratis.empezar = lambda *a: empezada.append(1) or True
        try:
            for nombre, v in (("ofrecer", dict(codigo="nunca", n=3, que="días", parte=1.0)), ("prueba", dict(codigo="prueba", n=2, que="días", parte=0.55)),
                              ("terminada", dict(codigo="terminada", n=0, que="", parte=0.0))):
                prueba_gratis.para_ver = lambda v=v: dict(v)
                licencia.resumen = lambda nombre=nombre: {"ofrecer": "Prueba gratis · 3 días", "prueba": "Prueba gratis · 2 días", "terminada": "Prueba gratis · terminada"}[nombre]
                w._lic_resumen = licencia.resumen()
                w._ir("Ajustes")
                yield 1200
                self.foto("avisos_licencia_%s_ajustes" % nombre)
                self.luego(w._gestionar_licencia)
                yield from self.popup(2, "avisos_licencia_%s" % nombre, asienta=1900)
        finally:
            licencia.local, licencia.saltar, licencia.resumen, prueba_gratis.para_ver, prueba_gratis.empezar, licencia.activar = guarda

    def tecla(self, k, mod=Qt.NoModifier, texto=""):
        """Al que tiene el foco, como el teclado (sin tocar el de la persona)."""
        f = self.w.isla.widget if ISLA else (QApplication.focusWidget() or self.w)
        for t in (QEvent.KeyPress, QEvent.KeyRelease):
            QApplication.sendEvent(f, QKeyEvent(t, k, mod, texto))

    def p_teclado(self):
        """Tab, Intro, flechas y Escape; y que se vea dónde se está."""
        if not ISLA:
            return
        w, i = self.w, self.w.isla
        t = i.teclado

        def recorre(n):
            vistos = []
            for _ in range(n):
                self.tecla(Qt.Key_Tab)
                yield 30
                vistos.append(t.nombre())
            return vistos
        self.di("sin tocar el teclado no hay aro", not t.puesto())
        self.tecla(Qt.Key_Tab)
        yield 350
        self.foto("teclado_vacio")
        self.di("Tab en el inicio vacío: la pieza", t.puesto() and t.nombre() != "")
        yield from self.sobre([self.boda])
        yield from self.en_sala()
        t.suelta()
        t0 = time.perf_counter()
        n = len(t.todas())
        print("      mirar lo que se puede pulsar: %.1f ms" % (1000 * (time.perf_counter() - t0)), flush=True)
        vistos = yield from recorre(n + 1)
        print("      sala:", " · ".join(vistos), flush=True)
        self.di("Tab pasa por todo y da la vuelta", len(vistos) > 8 and vistos[0] == vistos[-1] and all(vistos))
        # una duración: Espacio la pone y el aro se queda en ella aunque QML la rehaga
        for _ in range(30):
            if t.nombre().replace(" min", "") in ("2:55", "20", "30"):
                break
            self.tecla(Qt.Key_Tab)
            yield 30
        cual = t.nombre().replace(" min", "")
        antes = {x["txt"]: x["si"] for x in self.e()["salidas"]}
        self.tecla(Qt.Key_Space)
        yield 900
        ahora = {x["txt"]: x["si"] for x in self.e()["salidas"]}
        self.foto("teclado_sala")
        self.di("Espacio pulsa la duración (%s) y el aro sigue en ella" % cual, antes.get(cual) != ahora.get(cual) and t.nombre().replace(" min", "") == cual)
        self.tecla(Qt.Key_Down)
        yield 250
        self.di("la flecha baja: %s" % t.nombre(), t.nombre().replace(" min", "") != cual)
        # Empezar con Intro, y cancelar con Escape
        for _ in range(30):
            if t.nombre() in ("Empezar", "Start"):
                break
            self.tecla(Qt.Key_Tab)
            yield 30
        yield 300
        self.foto("teclado_empezar")
        self.tecla(Qt.Key_Return)
        yield 1500
        self.di("Intro en «Empezar» empieza", w.trabajo is not None)
        self.tecla(Qt.Key_Escape)
        si = yield from self.popup(1, "teclado_escape", espera=1500)
        self.di("Escape pregunta si cancelar", si and w.trabajo is not None)
        yield 600
        self.di("tras el aviso, el teclado vuelve a Isla", w.focusWidget() is i.widget)
        self.tecla(Qt.Key_Tab)
        yield 300
        self.foto("teclado_trabajo")
        w._ir("Tráilers")
        yield 1500
        t.suelta()
        self.di("en Horizontal, el teclado es de Isla", w.focusWidget() is i.widget)
        self.tecla(Qt.Key_Right)
        yield 700
        self.foto("teclado_horizontal")
        w._ir("Ajustes")
        yield 1500
        vistos = yield from recorre(9)
        print("      ajustes:", " · ".join(vistos), flush=True)
        self.tecla(Qt.Key_Down)
        yield 350
        self.foto("teclado_ajustes")

    def p_lector(self):
        """Lo que dice el lector de pantalla de cada cosa que se pulsa: nada sin nombre, ni con el nombre de su dibujo."""
        if not ISLA:
            return
        w, t = self.w, self.w.isla.teclado
        dibujos = {"x", "mas", "min", "max", "pie", "play", "corte", "registro", "casa", "ap", "aj", "ok", "subir", "carpeta", "video", "clasico"}

        def mira(donde):
            l = [c[3] for c in t.todas(sin_nombre=True)]
            print("      %s: %s" % (donde, " · ".join(l)), flush=True)
            malos = [x for x in l if not x or x in dibujos] + sorted({"%s, dos veces" % x for x in l if x and l.count(x) > 1 and x != "Vertical"})      # (Vertical: en la sala y en el menú, y van al mismo sitio)
            if donde == "trabajo" and not {"Cancelar", "Cancel"} & set(l):
                malos.append("no hay Cancelar")
            self.di("%s: cada botón dice qué es%s" % (donde, "" if not malos else " (así no: %s)" % ", ".join(repr(x) for x in malos)), not malos)
            if INGLES:
                self.queda_en_espanol(donde, l)
        mira("vacío")
        for pag, nombre in (("Tráilers", "horizontal"), ("Plantillas", "vertical"), ("Ajustes", "ajustes")):
            w._ir(pag)
            yield 1700
            if INGLES:
                self.foto("lector_" + nombre)
            mira(nombre)
        w._ir("Inicio")
        yield 900
        yield from self.sobre([self.boda, os.path.join(self.zona, "Boda Ana y José - fiesta")])
        yield from self.en_sala()
        self.foto("lector_sala")
        mira("sala")
        yield from self.empieza()
        yield from self.avanza(3)
        yield 3300
        self.foto("lector_trabajo")
        mira("trabajo")
        self.termina(avisos=())
        yield 2200
        self.foto("lector_final")
        mira("final")
        w.trabajo_qml.raiz.volverClic.emit()
        yield 1600
        self.foto("lector_hecho")
        mira("inicio con lo hecho")

    ESPANOL = re.compile(r"[áéíóúñ¿¡«»]|\b(de|la|el|los|las|un|una|del|que|para|tu|tus|listo|suelta|abrir|carpeta|empezar|cancelar|volver|inicio|quitar|ajustes|usar|todas|ninguna|nombre|sin|con|y|al|registro|minimizar|maximizar|editar|agregar|quitar|ver|cola|copia|otra|renderizar|analizar|falló|igualar|luz|estrellas|verticales|movidas|detuvo|fotos|cancelado|ruido|nitidez)\b", re.I)

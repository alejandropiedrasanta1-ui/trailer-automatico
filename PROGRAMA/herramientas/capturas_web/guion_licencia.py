# -*- coding: utf-8 -*-
"""(24-dic, la persona: «3 días de prueba gratis» y «menos texto, motion graphics») El aviso de la licencia en la ventana REAL, cuadro a
cuadro: ofrecer la prueba (los tres arcos), pasar a la clave sin cerrar, el vuelo del anillo a la barra de arriba, lo que queda, que
terminó y la fecha mal puesta. No toca ninguna licencia ni ninguna prueba: solo dibuja.
  python PROGRAMA/herramientas/capturas_web/capturar.py licencia      -> lic_*.png        (CAP_ANCHO=1000 para verlo en chico)
  CAP_FLUJO=1: el recorrido ENTERO en la ventana, contra el servidor, el registro y el reloj de mentira de probar_prueba_gratis.py:
  abrir sin licencia, empezar los 3 días, gastarlos, pulsar ▶, escribir una clave mala y una buena"""
import os
import sys
from PySide6.QtCore import QObject, QPointF, QTimer


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        ancho = int(os.environ.get("CAP_ANCHO", "1500"))
        w.showNormal()
        w.resize(ancho, round(ancho / 1.4418))
        if os.environ.get("CAP_FLUJO") == "1":
            self.flujo()
            return
        P = [(4500, None)]

        def abre(modo, motivo="", **d):
            datos = dict({"modo": modo, "n": 3, "que": "días", "parte": 1.0}, **d)
            datos["destino"] = [int(x) for x in w.aro_prueba.sitio()]
            QTimer.singleShot(0, lambda: w._popup_qml_al_momento().preguntar("", motivo, ("", "", ""), "info", 0, 2, "licencia", datos))

        def fotos(nombre, *ms):
            ya = 0
            for m in ms:
                P.append((m - ya, lambda n="%s_%04d" % (nombre, m): self.foto(n)))
                ya = m

        def pulsa(i):
            P.append((30, lambda: w.popup_qml.raiz.pulsar(i)))

        def escribe(t):
            def f():
                r = w.popup_qml.raiz.property("resultado")
                r = r.toVariant() if hasattr(r, "toVariant") else dict(r or {})
                w.popup_qml.raiz.setProperty("resultado", dict(r, clave=t))
            P.append((30, f))
        P.append((60, lambda: abre("ofrecer")))
        fotos("1_ofrecer", 260, 620, 1050, 1900)
        pulsa(1)                                          # «Tengo una clave»: sin cerrar
        fotos("2_a_la_clave", 90, 220, 800)
        escribe("TA-ABCD-EFGH")
        fotos("3_escribe", 500)
        escribe("TA-ABCD-EFGH-JKLM-NPQR")
        fotos("3_escribe_toda", 700)
        pulsa(2)
        P.append((500, lambda: abre("ofrecer")))
        P.append((1900, None))

        def vuela(t):                                     # el vuelo, a mano: cada foto tarda más que él
            def f():
                r = w.popup_qml.raiz
                a, h = r.findChild(QObject, "aroVuela"), r.findChild(QObject, "heroe")
                if t == 0:
                    p, q = h.mapToItem(r, QPointF(0, 0)), h.mapToItem(r, QPointF(h.width(), 0))
                    a.setProperty("de", [p.x(), p.y(), q.x() - p.x()])
                    a.setProperty("visible", True)
                a.setProperty("t", t)
            return f
        for t in (0, 0.3, 0.5, 0.7, 1):
            P.append((40, vuela(t)))
            fotos("4_vuelo_%03d" % (t * 100), 60)
        P.append((20, lambda: w.popup_qml.raiz.findChild(QObject, "aroVuela").setProperty("visible", False)))
        pulsa(0)                                          # «Empezar»: y ahora de verdad
        P.append((900, None))
        P.append((160, lambda: w.aro_prueba.poner({"codigo": "prueba", "n": 3, "que": "días", "parte": 1.0}, llega=True)))
        fotos("5_se_posa", 140, 700)
        P.append((60, lambda: w.aro_prueba.poner({"codigo": "prueba", "n": 2, "que": "días", "parte": 0.55})))
        P.append((900, lambda: abre("prueba", n=2, parte=0.55)))
        fotos("6_en_prueba", 1900)
        pulsa(2)
        P.append((500, lambda: w.aro_prueba.poner({"codigo": "terminada", "n": 0, "que": "horas", "parte": 0.0})))
        P.append((700, lambda: abre("terminada", n=0, parte=0.0)))
        fotos("7_termino", 300, 900, 1400, 2500)
        pulsa(2)
        P.append((500, lambda: abre("reloj")))
        fotos("8_reloj", 900)
        pulsa(2)
        P.append((500, lambda: abre("clave", "Esta licencia ya está activada en el máximo de computadoras.", clave="TA-ABCD-EFGH-JKLM-NPQR")))
        fotos("9_clave_mal", 900)
        pulsa(2)
        P.append((500, lambda: os._exit(0)))
        self.pasos, self.k = P, 0
        QTimer.singleShot(100, self.siguiente)

    def flujo(self):
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import probar_prueba_gratis as ppg
        import licencia
        import prueba_gratis
        w, mal = self.w, []
        ppg.aparte()

        def raiz():
            return w.popup_qml.raiz

        def ver(que, bien, detalle=""):
            print("  %s %s%s" % ("ok  " if bien else "MAL ", que, "" if bien else "   <- %s" % (detalle,)), flush=True)
            if not bien:
                mal.append(que)

        def modo():
            q = getattr(w, "popup_qml", None)
            return str(raiz().property("modoL")) if q is not None and q.abierto() else "-"

        def escribe(t):
            campo = next(h for h in raiz().findChildren(QObject) if h.inherits("QQuickTextInput") and h.property("maximumLength") == 40)
            campo.setProperty("text", t)

        def pasan(dias):
            ppg.Reloj.pasa(dias * 86400.0)
            prueba_gratis._CACHE["t"] = None

        def fin():
            ppg.recoger()
            print("TODO BIEN" if not mal else "MAL: %s" % mal, flush=True)
            os._exit(1 if mal else 0)
        aro = w.aro_prueba
        self.pasos, self.k = [
            (5000, w._comprobar_licencia),
            (2600, lambda: ver("al abrir sin licencia ofrece la prueba", modo() == "ofrecer", modo())),
            (100, lambda: self.foto("f1_ofrece")),
            (900, lambda: raiz().pulsar(0)),
            (1500, lambda: ver("empieza: el anillo se queda arriba y se puede armar", aro.isVisible() and licencia.vigente(), aro.isVisible())),
            (0, lambda: ver("dice 3", (aro._v or {}).get("n") == 3, aro._v)),
            (0, lambda: self.foto("f2_empezo")),
            (100, lambda: QTimer.singleShot(0, aro.clic.emit)),
            (900, lambda: ver("tocar el anillo enseña lo que queda", modo() == "prueba", modo())),
            (0, lambda: raiz().pulsar(2)),
            (500, lambda: (pasan(3.1), w._ver_prueba())),
            (900, lambda: ver("a los 3 días el anillo se vacía", (aro._v or {}).get("codigo") == "terminada", aro._v)),
            (0, lambda: ver("y no se puede armar", not licencia.vigente())),
            (0, lambda: QTimer.singleShot(0, w._play)),
            (900, lambda: ver("▶ dice que terminó", modo() == "terminada" and w._no_arranco == "sin licencia activa", (modo(), w._no_arranco))),
            (1500, lambda: self.foto("f3_termino")),
            (0, lambda: raiz().pulsar(1)),
            (700, lambda: ver("«Tengo una clave» pasa a escribirla sin cerrar", modo() == "clave", modo())),
            (0, lambda: escribe("TA-ABCD-EFGH-JKLM-NPQS")),
            (500, lambda: raiz().pulsar(0)),
            (2200, lambda: ver("una clave que no existe vuelve, escrita y en rojo", modo() == "clave" and bool(raiz().findChild(QObject, "heroe").property("mal")), modo())),
            (300, lambda: self.foto("f4_mala")),
            (0, lambda: ppg.Servidor.licencias.update({ppg.CLAVE: "activa"})),
            (0, lambda: escribe("  ta-abcd-efgh-jklm-npqr ")),
            (500, lambda: raiz().pulsar(0)),
            (2200, lambda: ver("la buena se activa", licencia.vigente() and licencia.local() is not None, licencia.resumen())),
            (300, lambda: self.foto("f5_activa")),
            (0, lambda: w.popup_qml.botones[0].click() if w.popup_qml.abierto() else None),
            (900, lambda: ver("con licencia, el anillo se va", not aro.isVisible())),
            (0, lambda: ver("y en Ajustes sale activa", "activa" in w._lic_resumen, w._lic_resumen)),
            (100, fin)], 0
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
        QTimer.singleShot(max(0, ms), hacer)

    def foto(self, nombre):
        self.w.grab().save(os.path.join(self.salida, "lic_" + nombre + ".png"))
        print("captura", nombre, flush=True)

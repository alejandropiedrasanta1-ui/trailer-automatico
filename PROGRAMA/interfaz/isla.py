# -*- coding: utf-8 -*-
"""isla.py - (25-dic, la persona, entre diez diseños: «me gustó el 3, pero déjalo en ajustes como interfaz de estilo por si me quedo con
el que tengo») El estilo «Isla» de la ventana (qml/Isla.qml): fondo claro y una sola pieza negra que cambia de forma.

Se elige en Ajustes (en los dos estilos); se guarda en el estado, «estilo_ventana»: "clasico" (de fábrica) o "isla". Es solo la piel: va
ENCIMA de la ventana de siempre, que sigue entera por debajo y es la que hace todo. Aquí se lee lo que ella sabe (las mismas funciones que
alimentan sus páginas: _datos_trailers, _datos_plantillas, _datos_ajustes, y la raíz de Trabajo.qml) y se le pide lo que se pulsa.

  Isla(ventana)      mostrar() · ocultar() · puesta() · arrastra(si, punto) · avisa(texto, tipo, boton, mas) · sincronizar()
Los puntos de unión en trailer_xv.py: _poner_estilo, _isla_puesta, dragEnterEvent/Move/Leave/drop, _avisar y _datos_ajustes."""
import os
import time

import motor
import piezas
import registro
import rutas
from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget

CLAVE = "estilo_ventana"
SONDEO_MS = 300              # cada cuánto se mira si algo cambió (solo con Isla a la vista)
FOTOS = 8                    # cuántas del evento se turnan en la sala
LADO = 1100                  # de cuántos píxeles


def elegida(est):
    """¿Está puesto el estilo Isla? (TRAILER_ESTILO=isla|clasico manda: las pruebas)"""
    return (os.environ.get("TRAILER_ESTILO") or str((est or {}).get(CLAVE) or "")) == "isla"


def corta(seg):
    """Lo que dura un video, en corto: «1», «2:55», «30» (minutos)."""
    m = round(seg / 60.0)
    return str(int(m)) if m and abs(seg - 60 * m) <= 3 else "%d:%02d" % (int(seg) // 60, int(seg) % 60)


class Telon(QWidget):
    """Al abrir con Isla elegida: su fondo y su pieza, pintados, hasta que la de verdad está lista (~0,5 s)."""

    def __init__(self, padre):
        super().__init__(padre)
        self.setGeometry(padre.rect())
        padre.installEventFilter(self)
        self.show()
        self.raise_()

    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize:
            self.setGeometry(o.rect())
        return False

    def quitar(self):
        self.hide()
        self.deleteLater()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        k = max(0.36, min(w / 1600.0, h / 900.0))
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor("#F6F6F8"))
        g.setColorAt(1, QColor("#E4E4E9"))
        p.fillRect(self.rect(), g)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0))
        for x, y, an, al in ((785, 435, 30, 30), (634, 783, 332, 78)):      # donde nace la pieza, y el menú
            p.drawRoundedRect(QRectF(w / 2 + (x - 800) * k, h / 2 + (y - 450) * k, an * k, al * k), al * k / 2, al * k / 2)


class Isla(QObject):
    def __init__(self, ventana):
        super().__init__(ventana)
        import barra_qml
        self.v = ventana
        self.widget = barra_qml._pieza_qml("Isla.qml", ventana.cielo)
        # (las demás piezas QML son transparentes y se pintan por encima de todo; esta es el fondo: opaca y en su sitio, así lo que
        # se levanta delante —los avisos, el registro, los bordes para estirar la ventana— se ve)
        self.widget.setAttribute(Qt.WA_AlwaysStackOnTop, False)
        self.widget.setClearColor(QColor("#EFEFF2"))
        self.widget.setFocusPolicy(Qt.StrongFocus)
        self.widget.hide()
        self.raiz = self.widget.rootObject()
        self.raiz.pide.connect(self._pide)
        self._puesta = False
        self._ultimo = {}                        # propiedad -> lo último que se le puso
        self._fotos, self._fotos_de, self._pidiendo = [], None, None
        self._salidas_t, self._salidas = 0.0, ([], 0)
        self._boton_aviso = None
        self.t = QTimer(self, interval=SONDEO_MS)
        self.t.timeout.connect(self.sincronizar)
        ventana.cielo.installEventFilter(self)

    # ------------------------------------------------------------------ poner y quitar
    def puesta(self):
        return self._puesta                      # (no si se ve: con un aviso abierto, todas las piezas QML se esconden)

    def mostrar(self, nace=True):
        v = self.v
        self._puesta = True
        v.paginas.hide()                         # sus piezas QML se pintarían por encima
        self._quieto_debajo(True)
        self.widget.setGeometry(v.cielo.rect())
        self.sincronizar(forzar=True)
        if nace and not piezas.quieto():
            self.raiz.nace()
        self.widget.show()
        self.widget.raise_()
        self.widget.setFocus()
        self.t.start()
        self._lo_demas(True)

    def al_pintar(self, hacer, tope=1500):
        """hacer() en cuanto la pieza haya pintado su primer cuadro (o a los `tope` ms): hasta entonces es un hueco oscuro."""
        vez = []

        def ya():
            if not vez:
                vez.append(1)
                hacer()
        self.widget.quickWindow().afterRendering.connect(lambda: vez or QTimer.singleShot(0, self, ya))
        QTimer.singleShot(tope, self, ya)

    def ocultar(self):
        v = self.v
        self._puesta = False
        i = v.paginas.currentIndex()
        if i in (3, 4, 5) and i not in (getattr(v, "paginas_qml", None) or {}):
            v._pagina_a_qml(i)                   # (su página de siempre aún no se había armado)
        self.t.stop()
        self._lo_demas(False)
        self.widget.hide()
        self._quieto_debajo(False)
        self.v.paginas.show()
        if getattr(v, "_pasos_qml", None):       # las páginas de siempre que con Isla no hacían falta: ahora sí, una a una
            QTimer.singleShot(900, v._siguiente_qml)

    def _quieto_debajo(self, si):
        """El fondo de siempre no se ve: que no se pinte."""
        c = self.v.cielo
        c.tapado = bool(si)
        try:
            if getattr(c, "_nebulosa", None):
                c._ritmo_nebulosa(not si and c.isVisible())
        except Exception as ex:
            registro.info("Isla: el fondo de siempre sigue moviéndose: %s" % ex)

    def _lo_demas(self, si):
        """Los avisos (Popup.qml) con el mismo aire, y el anillo de la prueba, que aquí va dentro de Ajustes."""
        p = getattr(self.v, "popup_qml", None)
        if p is not None and bool(p.raiz.property("isla")) != bool(si):
            p.raiz.setProperty("isla", bool(si))
        a = getattr(self.v, "aro_prueba", None)
        if a is not None:
            a.setMaximumWidth(0 if si else 16777215)

    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize and self.puesta():
            self.widget.setGeometry(self.v.cielo.rect())
        return False

    # ------------------------------------------------------------------ lo que se arrastra encima
    def arrastra(self, si, punto=None):
        if punto is not None and si:
            w, h = max(1, self.widget.width()), max(1, self.widget.height())
            self.raiz.setProperty("tira", QPointF(max(-1.0, min(1.0, 2.0 * punto.x() / w - 1)), max(-1.0, min(1.0, 2.0 * punto.y() / h - 1))))
        if bool(self.raiz.property("arrastra")) != bool(si):
            self.raiz.setProperty("arrastra", bool(si))

    # ------------------------------------------------------------------ avisos
    def avisa(self, texto, tipo="info", boton=None, mas=False, queda=False):
        """boton: (texto, función). mas: hay más que contar si se pulsa."""
        self._boton_aviso = boton[1] if boton else None
        self.raiz.avisa({"t": texto, "tipo": tipo, "boton": boton[0] if boton else "", "mas": bool(mas), "queda": bool(queda)})

    def _aviso_entero(self):
        todo, self.v._aviso_todo = getattr(self.v, "_aviso_todo", ""), ""
        if todo:
            self.avisa(todo, "info", None, False)

    # ------------------------------------------------------------------ lo que hay
    def _pon(self, propiedad, valor, forzar=False):
        if forzar or self._ultimo.get(propiedad) != valor:
            self._ultimo[propiedad] = valor
            self.raiz.setProperty(propiedad, valor)

    def _que_sale(self, forzar=False):
        """Los videos que salen: ([{clave, txt, si}] en horizontal, cuántos en vertical). Cada 2 s (o al pulsar algo)."""
        v = self.v
        if not forzar and time.monotonic() - self._salidas_t < 2.0:
            return self._salidas
        self._salidas_t = time.monotonic()
        filas = []
        try:
            if not motor.solo_plantillas_h() and v.est.get("plantilla_base", True) is not False:
                filas += [{"clave": "d:" + k, "txt": corta(float(motor.SEGUNDOS.get(k, 60))), "si": b.isChecked(), "s": float(motor.SEGUNDOS.get(k, 60))}
                          for k, b in v.pills.items()]
            for pref, seccion in (("t:", "trailer"), ("l:", "largo")):
                filas += [{"clave": pref + p["nombre"], "txt": corta(p["dur"]), "si": bool(p["marcada"]), "s": p["dur"]}
                          for p in v._plantillas_trailer(seccion)]
            filas.sort(key=lambda f: f["s"])
            nombres = {i.get("nombre") for i in v.plantillas.infos}
            vert = len([m for m in v.plantillas.marcadas if m in nombres]) + int("1min" in v.pills_v and v.pills_v["1min"].isChecked())
        except Exception as ex:
            registro.info("Isla: no se leyó lo que sale: %s" % ex)
            return self._salidas
        if len(filas) > 9:                       # (muchas plantillas propias: a la vista, las elegidas y las más cortas)
            filas = sorted(sorted(filas, key=lambda f: not f["si"])[:9], key=lambda f: f["s"])
        self._salidas = ([{k: f[k] for k in ("clave", "txt", "si")} for f in filas], vert)
        return self._salidas

    def _estado(self, forzar=False):
        v = self.v
        en_trabajo = v.hueco_boton.isHidden()    # (la página de trabajo está puesta: armando, el final o el fallo)
        espera = v._en_espera and v.trabajo is None and v.copia is None
        carpetas = list(v._carpetas) if espera else []
        cuentas = [v.sala._cuentas.get(c) for c in carpetas]
        suma = {k: sum((c or {}).get(k, 0) for c in cuentas) for k in ("foto", "video", "dron")}
        mira = ""
        if v.flujo in ("mirando", "copiando") or v.copia is not None:
            mira = self._tr("Mirando")
            if v.copia is not None and getattr(v, "_copia_a_la_vista", False):
                mira = "%s %d %%" % (self._tr("Copiando"), int(100 * float(getattr(v.boton, "_prog", 0) or 0)))
        salidas, verticales = self._que_sale(forzar)
        hecho = [[a, self._tr(t), i] for a, t, i, ch in (("videos", "Videos", "play", v.chip_videos), ("editar", "Editar en DaVinci", "corte", v.chip_editar),
                                                         ("renderizar", "Renderizar lo editado", "video", v.chip_render)) if not ch.isHidden()]
        if carpetas:
            self._pide_fotos(carpetas)
        indice = v.paginas.currentIndex()
        return {"pagina": indice if indice in (3, 4, 5) else 0, "trabajo": bool(en_trabajo), "mirando": mira,
                "carpetas": [{"nombre": os.path.basename(c.rstrip("\\/")) or c, "ruta": c} for c in carpetas],
                "nombre": (v.e_nombre.text().strip() if hasattr(v, "e_nombre") else str(v.est.get("nombre_xv") or "")),
                "foto": suma["foto"], "video": suma["video"], "dron": suma["dron"], "contando": bool(carpetas and v.sala.contando()),
                "salidas": salidas, "verticales": verticales, "prepara": not salidas and bool(getattr(v, "_pl_prepara", "")), "hecho": hecho, "errores": bool(v.b_registro.marcado()),
                "fotos": self._fotos if (carpetas or en_trabajo) else [], "logo": self._logo()}

    @staticmethod
    def _tr(t):
        import i18n
        return i18n.traducir(t)

    @staticmethod
    def _logo():
        p = os.path.join(rutas.RECURSOS, "icono_fuente.png")
        return QUrl.fromLocalFile(p).toString() if os.path.isfile(p) else ""

    def sincronizar(self, forzar=False):
        v = self.v
        if not forzar and (not self.widget.isVisible() or getattr(v, "popup_abierto", None) is not None):
            return
        try:
            t = getattr(v, "trabajo_qml", None)
            self._pon("t", t.raiz if t is not None else None)
            e = self._estado(forzar)
            self._pon("e", e, forzar)
            if e["pagina"] == 4 or forzar:
                dh = v._datos_trailers()
                if not dh.get("propias") and not dh.get("largas") and getattr(v, "_pl_prepara", ""):
                    dh["prepara"] = v._datos_plantillas().get("prepara", "")      # (la primera vez, sin ninguna aún: cuál se prepara)
                self._pon("dh", dh, forzar)
            if e["pagina"] == 5 or forzar:
                self._pon("dv", v._datos_plantillas(), forzar)
            if e["pagina"] == 3 or forzar:
                self._pon("da", v._datos_ajustes(), forzar)
            activa = self.widget.isVisible() and not v.isMinimized()
            if bool(self.raiz.property("activa")) != activa:
                self.raiz.setProperty("activa", activa)
            self._lo_demas(True)
        except RuntimeError:                     # la ventana se está cerrando
            self.t.stop()
        except Exception as ex:
            if not getattr(self, "_quejado", False):
                self._quejado = True
                registro.info("Isla: no se pudo leer la ventana: %s" % ex)

    # ------------------------------------------------------------------ las fotos del evento
    def _pide_fotos(self, carpetas):
        """Unas pocas, repartidas por el evento, en su hilo (las JPG primero; sin fotos, cuadros de los videos)."""
        clave = tuple(carpetas)
        if clave == self._fotos_de or clave == self._pidiendo:
            return
        self._pidiendo = clave
        import qt_kit

        def hacer():
            import analizar_material
            import miniaturas
            fotos, videos, tope = [], [], time.monotonic() + 12.0
            for c in clave:
                for raiz, _d, archivos in os.walk(c):
                    for a in sorted(archivos):
                        r = os.path.join(raiz, a)
                        k = analizar_material.tipo_de_archivo(r)
                        if k == "foto":
                            fotos.append((r, k))
                        elif k:
                            videos.append((r, k))
                    if time.monotonic() > tope:
                        break
            ele = []
            for grupo, n in ((fotos, FOTOS), (videos, FOTOS // 2 if fotos else FOTOS)):
                if grupo and len(ele) < FOTOS:
                    paso = max(1, len(grupo) // n)
                    ele += grupo[paso // 2::paso][:FOTOS - len(ele) if grupo is videos else n]
            res = miniaturas.varias([(r, k, None) for r, k in ele], hilos=2, lado=LADO)
            return [QUrl.fromLocalFile(res[r]).toString() for r, _k in ele if res.get(r)]

        def listo(res, error):
            self._pidiendo = None
            self._fotos_de = clave
            if error is None and res:
                self._fotos = list(res)
                self.sincronizar()
        qt_kit.correr_en_hilo(self.v, hacer, listo, baja=True)

    # ------------------------------------------------------------------ lo que se pulsa
    def _pide(self, accion, valor):
        if hasattr(valor, "toVariant"):
            try:
                valor = valor.toVariant()
            except Exception:
                pass
        if accion == "mover":                    # ya: con el botón aún apretado
            if self.v.windowHandle():
                self.v.windowHandle().startSystemMove()
                if rutas.ES_MAC:                 # macOS puede quedarse con el «soltar» del ratón: el fondo seguía apretado y la vez siguiente no movía
                    self.raiz.sueltaFondo()
            return
        QTimer.singleShot(0, lambda: self._haz(accion, valor))      # después del clic: lo que abre un aviso no corre dentro de QML

    def _haz(self, accion, valor):
        v = self.v
        try:
            if accion[:2] in ("h:", "v:", "a:"):
                f = {"h": v._acciones_trailers, "v": v._acciones_plantillas, "a": v._acciones_ajustes}[accion[0]]().get(accion[2:])
                if f is not None:
                    f(valor)
            elif accion == "salida":
                clave, nombre = str(valor)[:2], str(valor)[2:]
                if clave == "d:":
                    v.pills[nombre].click()
                else:
                    v._marcar_plantilla_trailer(nombre, "plantillas_largas" if clave == "l:" else "plantillas_trailer")
            elif accion == "aviso_boton":
                f, self._boton_aviso = self._boton_aviso, None
                if f is not None:
                    f()
            elif accion == "cancelar":
                if v.trabajo_qml is not None:
                    v.trabajo_qml.raiz.cancelarClic.emit()
            else:
                hacer = {"empezar": v._empezar_barra, "agregar": v._agregar_carpeta, "quitar": lambda: v._quitar_carpeta(str(valor)), "nombre": v._editar_nombre,
                         "ir": lambda: v._ir(str(valor)), "videos": v._abrir_videos, "editar": v._editar_en_davinci, "renderizar": v._renderizar_editado,
                         "registro": v._ver_registro, "menu": v._menu_mas, "min": v.showMinimized, "max": v._maximizar, "cerrar": v.close,
                         "aviso_mas": self._aviso_entero}.get(accion)
                if hacer is None:
                    registro.info("Isla: nadie atiende «%s»" % accion)
                    return
                hacer()
        except Exception as ex:
            registro.info("Isla: «%s» falló: %s: %s" % (accion, type(ex).__name__, ex))
            raise
        finally:
            if self.puesta():
                self.sincronizar(forzar=False)
                self._salidas_t = 0.0

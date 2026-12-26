# -*- coding: utf-8 -*-
"""
vista_registro.py - (23-nov) Lo que se ve al pulsar el icono del registro (junto a minimizar).

La persona (23-nov): «necesito un icono de registro a la par del icono minimizar que cuando le dé clic pueda ver el
registro de errores». Ese dia el armado acabo en «DaVinci se trabó en armado» y no sabia que habia pasado: la traza
estaba en registro.log, que no se ve desde la ventana.

(1.9.42, la persona eligio la propuesta 5, «Por armado») A la izquierda, cada ARMADO (cuando, de que evento y como
salio: verde bien, ambar a medias/cancelado/cortado, rojo fallo) y los ratos fuera de un armado que dejaron avisos; a
la derecha, el elegido: su evento, cuanto tardo, la barra de sus etapas (analisis, armado, render) y lo que paso,
de lo mas nuevo a lo mas viejo, con Todo | Avisos | Errores arriba (registro.armados). Los avisos y errores llevan
su hora, que quiere decir (registro._EXPLICA) y la traza plegada («Detalle» se abre creciendo). «Copiar este
armado» deja todas sus lineas en el portapapeles con el equipo y la version arriba.

Fluidez: el archivo se lee en un hilo (registro.armados: ~25 ms con 2,5 MB); las tarjetas entran por tandas de 5 ms
por cuadro; al cambiar de armado o de filtro la lista que se va se apaga en foto (_Fundido: una pintada de un pixmap,
sin efectos de opacidad). Abierto, mira cada 3 s la cuenta de errores (sin disco) y se vuelve a leer si hay uno nuevo.
Colores: negro y dorado del programa.
"""
import math
import re
import time

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QGuiApplication, QPainter
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

import piezas
import qt_kit
import registro

px = piezas.px
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
MAX_TARJETAS = 80           # por armado, lo mas nuevo (mas y se nota al abrir)
MAX_ARMADOS = 40            # en la columna de la izquierda
POR_CUADRO = 2              # tarjetas por cuadro (medido: cada una son ~4 ms entre crearla, vestirla y colocarla)
TANDA_S = 0.005             # y nunca mas de esto creando (piezas.CUADRO_MS = 16 ms)
ROJO, AMBAR, TENUE, ORO, VERDE, GRIS = "#F58E80", "#F2B84B", "#9C978E", "#E2B04F", "#4FD39A", "#8E99A3"
COLOR_RESULTADO = {"ok": VERDE, "parcial": AMBAR, "fallo": ROJO, "cancelado": AMBAR, "cortado": AMBAR,
                   "en curso": ORO, "": GRIS}
TEXTO_RESULTADO = {"cancelado": "cancelado", "cortado": "se cortó", "fallo": "falló", "en curso": "en curso"}
FILTROS = ("Todo", "Avisos", "Errores")


# (25-dic, la persona: «menos texto y más motions») cada hito, con el dibujo de su clase: lo que el dibujo ya dice no se escribe. La
# línea entera sigue en registro.log y en «Copiar». (patrón, dibujo, lo que queda escrito)
_V = r"(?P<v>.+?)(?:\.(?:mov|mp4))?"
CLASES = [(re.compile(a, re.I), i, t) for a, i, t in (
    (r"^Analizando material(?:: (?P<x>.+))?$", "ojo", lambda m: (m["x"] or "Material").replace(" y ", " · ")),
    (r"^Plan previo", "claqueta", lambda m: "Plan"),
    (r"^Conectando con DaVinci", "pulso", lambda m: "DaVinci"),
    (r"^Proyecto nuevo de DaVinci", "mas", lambda m: "Proyecto nuevo"),
    (r"^Plantillas: (?P<x>.+)$", "capas", lambda m: " · ".join(_video(x) for x in m["x"].split(", "))),
    (r"^Armando (?:timelines|l[ií]neas)?\s*(?P<v>.*)$", "corte", lambda m: _video(m["v"]) or "Armado"),
    (r"^.+? - (?P<v>[^:]+?) lista: (?P<n>\d+) (?:clips|planos)", "corte", lambda m: "%s · %s tomas" % (_video(m["v"]), m["n"])),
    (r"^Revisión antes del render: (?P<n>\d+)", "lupa", lambda m: "Revisión · %s" % m["n"]),
    (r"^Renderizando (?P<n>\d+)", "pelicula", lambda m: "%s video%s" % (m["n"], "" if m["n"] == "1" else "s")),
    (r"^Audio masterizado: (?P<v>.+?)\.(?:mov|mp4)\s*\(.*ahora (?P<n>-?[\d.,]+) LUFS", "altavoz", lambda m: "%s · %s LUFS" % (_video(m["v"]), m["n"])),
    (r"^Revisi[oó]n con IA de " + _V + r": (?P<x>[^(]+?)\.?(?: \(.*)?$", "lupa", lambda m: "%s · %s" % (_video(m["v"]), m["x"].strip())),
    (r"^LISTO: " + _V + r"(?: ya está terminado.*)?$", "video", lambda m: _video(m["v"])),
    (r"^En MP4: (?:.*[\\/])?(?P<v>[^\\/]+?)\.mp4", "video", lambda m: "MP4 · %s" % _video(m["v"])),
    (r"^Fin del render en (?P<n>\d+) s", "reloj", lambda m: duracion(int(m["n"]))),
    (r"^(?:En DaVinci queda|DaVinci quedó)", "lapiz", lambda m: "Listo para retocar"),
    (r"^Personas reconocidas .*?: (?P<n>\d+) personas", "personas", lambda m: "%s personas" % m["n"]),
    (r"^Cancelado por la persona", "x", lambda m: "Cancelado"),
    (r"^Terminado: (?P<x>.+?)(?: en DaVinci)?(?P<y>, sin renderizar)?$", "bandera", lambda m: m["x"][:1].upper() + m["x"][1:] + (m["y"] or "")))]


def _video(n):
    """«TRAILER FINAL MI BODA (HORIZONTAL 1)» -> «Horizontal 1» · «VIDEO FINAL HORIZONTAL 15 MIN» -> «Horizontal 15 min»."""
    n = str(n or "").strip().rstrip(".")
    m = re.search(r"\(([^()]+)\)$", n)
    n = m.group(1) if m else re.sub(r"^(?:VIDEO|TRAILER) (?:FINAL|LARGO) (?:.+ (?=VERTICAL$))?|^TRAILER (?=PLANTILLA)", "", n)
    if n == n.upper():
        n = n[:1] + n[1:].lower()
    return re.sub(r"\bxv\b", "XV", re.sub(r"^Automatico\b", "Automático", n.strip()), flags=re.I)


def clase(titulo):
    """(dibujo, texto corto) de un hito; el que no se conoce, un punto y su línea entera."""
    for patron, icono, dice in CLASES:
        m = patron.match(titulo)
        if m:
            return icono, dice(m)
    return "punto", titulo


def dia(fecha):
    """«Hoy», «Ayer», «19 nov»."""
    if fecha == time.strftime("%Y-%m-%d"):
        return "Hoy"
    if fecha == time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400)):
        return "Ayer"
    try:
        return "%d %s" % (int(fecha[8:10]), MESES[int(fecha[5:7]) - 1])
    except (ValueError, IndexError):
        return fecha


def duracion(s):
    """«26 min», «1 h 05 min», «40 s»."""
    s = int(round(s or 0))
    if s < 60:
        return "%d s" % s
    if s < 3600:
        return "%d min" % round(s / 60.0)
    return "%d h %02d min" % (s // 3600, (s % 3600) // 60)


def como_texto(x):
    """Un error o aviso, para pegarlo en un mensaje."""
    partes = ["[%s %s] %s%s" % (x["fecha"], x["hora"], x["titulo"],
                                 " (%d veces desde %s)" % (x["veces"], x["desde"][:5]) if x.get("veces", 1) > 1
                                 else "")]
    if x.get("explica"):
        partes.append("  " + x["explica"])
    if x.get("detalle"):
        partes.append(x["detalle"])
    return "\n".join(partes)


def _con_equipo(texto):
    """(30-nov, la persona: «mejora los reportes de log con más detalles del equipo y la versión que tiene») Lo copiado
    lleva arriba la version del programa, Windows, procesador, RAM, video, DaVinci, antivirus y disco (equipo.py: el
    registro de Windows y la lista de procesos, unos ms; lo fijo ya quedo leido al abrir)."""
    try:
        import equipo
        cabeza = equipo.texto(True)
    except Exception as ex:
        cabeza = "Equipo: no se pudo leer (%s)" % ex
    # (4-dic, la persona: «mejora el log en caso de algún problema que pase en Mac, que con pasarte el reporte se
    # solucione») también las caídas de verdad de los últimos días (fallo_nativo.log, sin lo que el sistema atrapa) y,
    # en Mac, el informe de fallo de macOS: sin eso, un cierre de golpe no dejaba nada en lo copiado
    extra = []
    try:
        for c in registro.fallos_nativos():
            extra.append("--- %s (%s) ---\n%s" % (c["cuando"], c["quien"], c["texto"]))
    except Exception as ex:
        extra.append("(no se pudo leer fallo_nativo.log: %s)" % ex)
    try:
        mac = registro.informe_mac()
        if mac:
            extra.append("=== INFORME DE FALLO DE macOS ===\n" + mac)
    except Exception:
        pass
    pie = ("\n=== CAÍDAS DEL PROGRAMA (últimos 3 días) ===\n" + "\n".join(extra)) if extra else ""
    return "=== REPORTE ===\n%s\n=== REGISTRO ===\n%s%s" % (cabeza, texto, pie)


# (25-dic) con el estilo «Isla» de la ventana: blanco donde iba el oro, lo que salió bien en blanco, y el color solo si algo va mal
A_ISLA = {ROJO: "#FF7A7F", AMBAR: "#F2B84B", TENUE: "#8E8E95", ORO: "#FFFFFF", VERDE: "#FFFFFF", GRIS: "#6E6E75"}


def _hoja_isla():
    h = _hoja()
    for de, a in (("rgba(226,176,79,", "rgba(255,255,255,"), ("rgba(217,177,92,", "rgba(255,255,255,"), (ORO, "#FFFFFF"), (VERDE, "#FFFFFF"),
                  (TENUE, "#8E8E95"), ("#1A1407", "#000000"), ("#E8E3DA", "#E4E4E8"), ("#C9C3B8", "#A9A9B0"), ("#D2CCC2", "#C9C9CF"),
                  ("#F6D27A", "#C9C9CF"), ("#F1CB7A", "#FFFFFF")):
        h = h.replace(de, a)
    return h + """
    QLabel#vreg_titulo { font-weight: 600; }
    QLabel#vreg_ev { font-weight: 600; }
    QLabel#vreg_sec { color: #8E8E95; font-weight: 600; letter-spacing: 0px; }
    QFrame#vregcaja { background: #1E1E21; border: 1px solid #1E1E21; }
    QFrame#vreg_arm { background: transparent; border: 1px solid transparent; }
    QFrame#vreg_arm:hover { background: #151517; }
    QFrame#vreg_arm[sel="true"] { background: #26262A; border: 1px solid #26262A; }
    QFrame#vreg_card { background: #151517; border: 1px solid #151517; }
    QFrame#vreg_card[tipo="error"] { border-color: rgba(255,122,127,0.40); }
    QFrame#vreg_card[tipo="aviso"] { border-color: rgba(242,184,75,0.28); }
    QPlainTextEdit#vreg_det { background: #000000; border: 1px solid #26262A; }
    QPushButton#vreg_b { background: #1E1E21; border: 1px solid #1E1E21; }
    QPushButton#vreg_b:hover { background: #2A2A2E; border-color: #2A2A2E; }
    QPushButton#vreg_b:pressed { background: #333338; }
    """


def _hoja():
    return """
    QWidget#vreg, QWidget#vreg_lista, QWidget#vreg_vacio, QWidget#vreg_izq {{ background: transparent; }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollBar:vertical {{ background: transparent; width: {sb}px; margin: 0px; }}
    QScrollBar::handle:vertical {{ background: rgba(226,176,79,0.35); border-radius: {sb2}px; min-height: {sbm}px; }}
    QScrollBar::handle:vertical:hover {{ background: rgba(226,176,79,0.6); }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    QLabel#vreg_titulo {{ color: #FFFFFF; font-size: {f_titulo}px; font-weight: 800; }}
    QFrame#vregcaja {{ background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.16);
                      border-radius: {r_seg}px; }}
    QPushButton#vregseg {{ font-size: {f_seg}px; font-weight: 500; color: #E8E3DA; min-height: 0px;
                          padding: {p_v}px {p_h}px; border-radius: {r_b}px; border: 1px solid transparent;
                          background: transparent; }}
    QPushButton#vregseg:hover {{ background: rgba(255,255,255,0.05); }}
    QPushButton#vregseg:checked {{ background: {oro}; color: #1A1407; font-weight: 700; border: 1px solid {oro}; }}
    QLabel#vreg_sec {{ color: {oro}; font-size: {f_mini}px; font-weight: 700; letter-spacing: {esp}px; }}
    QFrame#vreg_arm {{ border-radius: {r_card}px; background: rgba(255,255,255,0.03);
                      border: 1px solid rgba(255,255,255,0.07); }}
    QFrame#vreg_arm:hover {{ background: rgba(255,255,255,0.06); }}
    QFrame#vreg_arm[sel="true"] {{ background: rgba(226,176,79,0.14); border: {b_sel}px solid {oro}; }}
    QLabel#vreg_arm_t {{ color: #FFFFFF; font-size: {f_arm}px; font-weight: 700; }}
    QLabel#vreg_arm_s {{ color: {tenue}; font-size: {f_mini}px; }}
    QLabel#vreg_ev {{ color: #FFFFFF; font-size: {f_ev}px; font-weight: 800; }}
    QFrame#vreg_card {{ background: rgba(255,255,255,0.035); border: 1px solid rgba(255,255,255,0.08);
                       border-radius: {r_card}px; }}
    QFrame#vreg_card[tipo="error"] {{ border-color: rgba(240,122,106,0.45); }}
    QFrame#vreg_card[tipo="aviso"] {{ border-color: rgba(242,184,75,0.30); }}
    QLabel#vreg_hora {{ color: {tenue}; font-size: {f_chico}px; }}
    QLabel#vreg_nuevo {{ color: #FFFFFF; background: rgba(240,90,79,0.85); font-size: {f_mini}px; font-weight: 700;
                        padding: 0px {p_n}px; border-radius: {r_n}px; }}
    QLabel#vreg_veces {{ color: #E8E3DA; background: rgba(255,255,255,0.08); font-size: {f_mini}px; font-weight: 600;
                        padding: 0px {p_n}px; border-radius: {r_n}px; }}
    QLabel#vreg_tit {{ color: #FFFFFF; font-size: {f_tit}px; font-weight: 600; }}
    QLabel#vreg_hito {{ color: #E8E3DA; font-size: {f_tit}px; }}
    QLabel#vreg_exp {{ color: #C9C3B8; font-size: {f_chico}px; }}
    QLabel#vreg_t {{ color: {tenue}; font-size: {f_chico}px; }}
    QLabel#vreg_vacio_t {{ color: #E8E3DA; font-size: {f_tit}px; font-weight: 600; }}
    QPushButton#vreg_mas {{ background: transparent; border: none; color: {oro}; font-size: {f_chico}px;
                           font-weight: 600; padding: 0px; min-height: 0px; text-align: left; }}
    QPushButton#vreg_mas:hover {{ color: #F6D27A; }}
    QPushButton#vreg_mas[hecho="true"] {{ color: {verde}; }}
    QPlainTextEdit#vreg_det {{ background: rgba(6,6,7,0.9); color: #D2CCC2;
                           border: 1px solid rgba(255,255,255,0.08); border-radius: {r_det}px; font-size: {f_det}px;
                           padding: {p_det}px; }}
    QPushButton#vreg_b {{ font-size: {f_b}px; font-weight: 600; color: #FFFFFF; min-height: {h_b}px; padding: 0px {p_b}px;
                         border-radius: {r_bb}px; background: rgba(255,255,255,0.04);
                         border: 1px solid rgba(217,177,92,0.75); }}
    QPushButton#vreg_b:hover {{ background: rgba(217,177,92,0.16); border-color: #F1CB7A; }}
    QPushButton#vreg_b:pressed {{ background: rgba(217,177,92,0.26); }}
    """.format(f_titulo=px(52), r_seg=px(30), f_seg=px(27), p_v=px(8), p_h=px(26), r_b=px(24), r_card=px(22),
               tenue=TENUE, oro=ORO, verde=VERDE, f_chico=px(24), f_mini=px(21), p_n=px(10), r_n=px(12),
               f_tit=px(27), r_det=px(16), f_det=px(22), p_det=px(10), f_b=px(26), h_b=px(60), p_b=px(30),
               r_bb=px(30), esp=px(4), sb=max(6, px(12)), sb2=max(3, px(6)), sbm=px(60), b_sel=max(1, px(3)), f_arm=px(25), f_ev=px(42))


class _Fundido(QWidget):
    """(animacion de cambio) La lista que se va, en foto, apagandose sobre la que llega: una pintada de un pixmap por
    cuadro (nada de QGraphicsOpacityEffect: repinta la lista entera)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._pm, self._a = None, 0.0
        self._anim = QVariantAnimation(self, startValue=1.0, endValue=0.0, duration=150,
                                       easingCurve=QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._paso)
        self._anim.finished.connect(self._fin)
        self.hide()

    def lanzar(self, pm, sitio):
        self._anim.stop()
        self._pm, self._a = pm, 1.0
        self.setGeometry(sitio)
        self.show()
        self.raise_()
        self._anim.start()

    def _paso(self, v):
        self._a = float(v)
        self.update()

    def _fin(self):
        self._pm = None
        self.hide()

    def paintEvent(self, _):
        if self._pm is None:
            return
        p = QPainter(self)
        p.setOpacity(self._a)
        p.drawPixmap(0, 0, self._pm)


class _Etapas(QWidget):
    """La barra de las etapas del armado (analisis gris, armado dorado, render verde), que crece al elegirlo."""
    COLORES = (("analizar", "#8E99A3"), ("armar", ORO), ("render", VERDE))

    def __init__(self, isla=False):
        super().__init__()
        if isla:                                     # (25-dic) tres grises, el render en blanco
            self.COLORES = (("analizar", "#4E4E54"), ("armar", "#9A9AA1"), ("render", "#FFFFFF"))
        self.setFixedHeight(px(14))
        self.partes, self._k = {}, 1.0
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=420,
                                       easingCurve=QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(lambda v: (setattr(self, "_k", float(v)), self.update()))

    def poner(self, partes):
        self.partes = dict(partes or {})
        self._anim.stop()
        self._k = 0.0
        self._anim.start()

    def paintEvent(self, _):
        total = sum(self.partes.get(k, 0) for k, _ in self.COLORES)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.height() / 2.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), r, r)
        if total <= 0:
            return
        ancho, x = self.width() * self._k, 0.0
        p.setClipRect(QRectF(0, 0, ancho, self.height()))
        for k, c in self.COLORES:
            w = self.width() * self.partes.get(k, 0) / total
            if w > 0:
                p.setBrush(QColor(c))
                p.drawRoundedRect(QRectF(x, 0, w, self.height()), r, r)
                x += w


class _Armado(QFrame):
    """Un armado de la columna de la izquierda: se elige con un clic (el borde dorado aparece suave)."""

    def __init__(self, al_clic):
        super().__init__(objectName="vreg_arm")
        self.al_clic = al_clic
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)

    def marcar(self, si):
        self.setProperty("sel", bool(si))
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.al_clic()
        e.accept()


class VistaRegistro(QWidget):
    """El contenido del popup del registro. visto = «fecha hora» de la ultima vez que se miro (lo de despues: Nuevo).
    pestana = el filtro con que abre (0 Todo, 1 Avisos, 2 Errores)."""

    def __init__(self, ventana, pestana=0, visto=""):
        super().__init__()
        self.setObjectName("vreg")
        self.isla = piezas.con_isla(ventana)         # (25-dic) el estilo «Isla» de la ventana
        self.setStyleSheet(_hoja_isla() if self.isla else _hoja())
        self.visto = visto or ""
        self.datos = None                            # registro.armados()
        self.sel = 0                                 # el armado elegido (indice en datos)
        self._cola = []
        self._sueltas = []                           # tarjetas recien puestas, aun sin su alto fijo (_fijar)
        self._leyendo = False
        self._n = registro.errores()
        self._goteo = QTimer(self, interval=piezas.CUADRO_MS)
        self._goteo.timeout.connect(self._gotear)
        # (1.9.45, la persona con captura: «sigue teniendo problemas visuales»: la derecha se cortaba y el popup se salia
        # por abajo) el popup mide como mucho px(1180) de ancho con px(60) de margen a cada lado: todo cabe en ANCHO;
        # el alto deja sitio a la cabecera, los botones de aqui y el «Cerrar» del popup
        ANCHO = min(px(1040), max(px(700), ventana.width() - px(280)))
        alto = max(px(300), min(px(820), ventana.height() - px(640)))
        ancho_izq = px(300) if ANCHO >= px(900) else px(250)
        ancho_der = ANCHO - ancho_izq - 2 * px(22) - 1
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(px(22))
        # --- cabecera: icono, «Registro», como va y el filtro
        cab = QHBoxLayout()
        cab.setSpacing(px(18))
        ic = QLabel()
        ic.setPixmap(piezas.icono("registro", self._tono(ORO), px(52)))
        cab.addWidget(ic)
        cab.addWidget(QLabel("Registro", objectName="vreg_titulo"))
        cab.addSpacing(px(10))
        self.l_estado = QLabel("Leyendo el registro…", objectName="vreg_t")
        self.l_estado.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # nunca ensancha la cabecera
        cab.addWidget(self.l_estado)
        cab.addStretch(1)
        self.seg = piezas.Segmentado(list(FILTROS), max(0, min(2, pestana)), nombre="vregseg", caja="vregcaja")
        self.seg.cambio.connect(self._filtro)
        cab.addWidget(self.seg)
        v.addLayout(cab)
        # --- cuerpo: armados | lo que paso en el elegido
        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(px(22))
        izq = QWidget(objectName="vreg_izq")
        izq.setFixedSize(ancho_izq, alto)
        self.ancho_izq = ancho_izq
        li = QVBoxLayout(izq)
        li.setContentsMargins(0, 0, 0, 0)
        li.setSpacing(px(14))
        self.sa_izq = QScrollArea()
        self.sa_izq.setWidgetResizable(True)
        self.sa_izq.setFrameShape(QFrame.NoFrame)
        self.sa_izq.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        caja_i = QWidget(objectName="vreg_lista")
        self.lista_izq = QVBoxLayout(caja_i)
        self.lista_izq.setContentsMargins(0, 0, px(10), 0)
        self.lista_izq.setSpacing(px(10))
        self.lista_izq.addStretch(1)
        self.sa_izq.setWidget(caja_i)
        li.addWidget(self.sa_izq, 1)
        cuerpo.addWidget(izq)
        raya = QFrame()
        raya.setFixedWidth(1)
        raya.setStyleSheet("background: rgba(255,255,255,0.08);")
        cuerpo.addWidget(raya)
        der = QWidget(objectName="vreg_izq")
        der.setFixedSize(ancho_der, alto)
        ld = QVBoxLayout(der)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.setSpacing(px(10))
        fila_ev = QHBoxLayout()
        self.l_ev = QLabel("", objectName="vreg_ev")
        fila_ev.addWidget(self.l_ev, 1)
        self.l_meta = QLabel("", objectName="vreg_t")
        fila_ev.addWidget(self.l_meta, 0, Qt.AlignBottom)
        ld.addLayout(fila_ev)
        self.etapas = _Etapas(self.isla)
        ld.addWidget(self.etapas)
        # (25-dic, la persona: «menos texto») lo que tardó cada etapa: su dibujo, del color de su trozo de la barra, y los minutos
        self.l_etapas = QWidget()
        fe = QHBoxLayout(self.l_etapas)
        fe.setContentsMargins(0, 0, 0, 0)
        fe.setSpacing(px(10))
        self.t_etapas = {}
        for (clave, color), icono, nombre in zip(self.etapas.COLORES, ("ojo", "corte", "pelicula"), ("Análisis", "Armado", "Render")):
            ico = QLabel()
            ico.setPixmap(piezas.icono(icono, "#A9A9B0" if self.isla and clave == "analizar" else color, px(28)))
            t = self.t_etapas[clave] = QLabel("", objectName="vreg_t")
            t.setAccessibleName(nombre)
            fe.addWidget(ico)
            fe.addWidget(t)
            fe.addSpacing(px(26))
        fe.addStretch(1)
        ld.addWidget(self.l_etapas)
        ld.addSpacing(px(6))
        self.sa = QScrollArea()
        self.sa.setWidgetResizable(True)
        self.sa.setFrameShape(QFrame.NoFrame)
        self.sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        caja = QWidget(objectName="vreg_lista")
        self.lista = QVBoxLayout(caja)
        self.lista.setContentsMargins(0, 0, px(14), 0)
        self.lista.setSpacing(px(12))
        self.lista.addStretch(1)
        self.sa.setWidget(caja)
        ld.addWidget(self.sa, 1)
        cuerpo.addWidget(der)
        v.addLayout(cuerpo)
        self._fundido = _Fundido(self)
        self.botones_arm = []
        # --- abajo
        abajo = QHBoxLayout()
        abajo.setSpacing(px(18))
        self.b_copiar = QPushButton("Copiar", objectName="vreg_b")
        self.b_copiar.setToolTip("Copia todo lo de este armado, con el equipo y la versión (para pegarlo en un mensaje)")
        # (29-nov, la persona: «agrega un botón para limpiar registro, dejarlo limpio») registro.limpiar: el popup y
        # el punto rojo quedan en cero; registro.log no se borra (lo de antes sigue en «Abrir carpeta»)
        self.b_limpiar = QPushButton("Limpiar", objectName="vreg_b")
        self.b_limpiar.setToolTip("Deja el registro limpio: quita de aquí lo de antes (el archivo registro.log se "
                                  "conserva)")
        # (1.9.43, la persona: «elimina esto») sin «Abrir carpeta»
        for b, icono in ((self.b_copiar, "copiar"), (self.b_limpiar, "papelera")):
            b.setCursor(Qt.PointingHandCursor)
            b.setIcon(piezas.qicono(icono, "#F2F6F7", px(28)))
            b.setIconSize(QSize(px(28), px(28)))
            abajo.addWidget(b)
        self.b_copiar.clicked.connect(self._copiar)
        self.b_limpiar.clicked.connect(self._limpiar)
        abajo.addStretch(1)
        v.addLayout(abajo)
        self._vigia = QTimer(self, interval=3000)    # ¿un error nuevo con esto abierto? (la cuenta, sin disco)
        self._vigia.timeout.connect(self._hay_nuevo)
        self._vigia.start()
        self._pedir()

    def _tono(self, c):
        return A_ISLA.get(c, c) if self.isla else c

    # ---------------------------------------------------------------- leer (en un hilo)
    def _pedir(self):
        if self._leyendo:
            return
        self._leyendo = True
        self._n = registro.errores()
        qt_kit.correr_en_hilo(self, registro.armados, self._leido)

    def _leido(self, res, error):
        self._leyendo = False
        if error is not None or res is None:
            self.l_estado.setText("No pude leer el registro: %s" % (error or "vacío"))
            return
        self.datos = res[:MAX_ARMADOS]
        nuevos = sum(1 for d in self.datos for x in d["errores"] if self._es_nuevo(x))
        self.l_estado.setText(("%d error%s nuevo%s" % (nuevos, "" if nuevos == 1 else "es", "" if nuevos == 1 else "s"))
                              if nuevos else "Leído a las %s" % time.strftime("%H:%M"))
        self.l_estado.setStyleSheet("color: %s; font-weight: 600;" % self._tono(ROJO) if nuevos else "")
        self._poner_armados()
        self._elegir(0, sin_fundido=True)

    def _hay_nuevo(self):
        if registro.errores() != self._n and self.isVisible():
            self._pedir()

    def _es_nuevo(self, x):
        return bool(self.visto) and "%s %s" % (x["fecha"], x["hora"]) > self.visto

    # ---------------------------------------------------------------- la columna de armados
    def _poner_armados(self):
        while self.lista_izq.count() > 1:            # (queda el muelle del final)
            w = self.lista_izq.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        self.botones_arm = []
        for k, d in enumerate(self.datos or []):
            b = _Armado(lambda k=k: self._elegir(k))
            lv = QVBoxLayout(b)
            lv.setContentsMargins(px(20), px(14), px(16), px(14))
            lv.setSpacing(px(2))
            fila = QHBoxLayout()
            fila.setSpacing(px(10))
            punto = QLabel()
            punto.setPixmap(piezas.icono("punto", self._tono(self._color(d)), px(16)))
            fila.addWidget(punto)
            fecha, hora = d["ini"].split(" ")
            t = QLabel("%s %s" % (dia(fecha), hora[:5]), objectName="vreg_arm_t")
            fila.addWidget(t, 1)
            lv.addLayout(fila)
            s = QLabel(objectName="vreg_arm_s")
            s.setContentsMargins(px(26), 0, 0, 0)
            s.ensurePolished()                       # (1.9.45) cabe en su tarjeta: con «…» si es largo
            s.setText(s.fontMetrics().elidedText(self._resumen(d), Qt.ElideRight,
                                                 self.ancho_izq - px(10) - px(36) - px(26) - px(30)))
            for w in (t, s):
                w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            lv.addWidget(s)
            for w in (punto, t, s):
                w.setAttribute(Qt.WA_TransparentForMouseEvents)
            b.setFixedHeight(max(px(86), lv.sizeHint().height()))
            self.lista_izq.insertWidget(self.lista_izq.count() - 1, b)
            self.botones_arm.append(b)
        if not self.datos:                           # (1.9.46) recien limpio: todo vacio de una vez
            self._vaciar()
            self.l_ev.setText("Registro limpio")
            self.l_meta.setText("")
            self.etapas.hide()
            self.l_etapas.hide()
            for i, nombre in enumerate(("Avisos", "Errores"), 1):
                self.seg.botones[i].setText(nombre)
            self.lista.insertWidget(0, self._vacio())

    @staticmethod
    def _color(d):
        if d["tipo"] != "armado":
            return ROJO if d["errores"] else (AMBAR if d["avisos"] else GRIS)
        return COLOR_RESULTADO.get(d["resultado"], GRIS)

    @staticmethod
    def _resumen(d):
        """La segunda linea del armado: de quién es, o «Fuera de un armado · 3 avisos»."""
        if d["tipo"] != "armado":
            n_e, n_a = len(d["errores"]), len(d["avisos"])
            cuenta = ", ".join(x for x in ("%d error%s" % (n_e, "" if n_e == 1 else "es") if n_e else "",
                                           "%d aviso%s" % (n_a, "" if n_a == 1 else "s") if n_a else "") if x)
            return "Fuera de un armado" + (" · " + cuenta if cuenta else "")
        return d["evento"] or "Armado"               # (25-dic: cómo acabó lo dice su punto; y escrito, a la derecha, al elegirlo)

    def _elegir(self, k, sin_fundido=False):
        if not self.datos:
            return
        k = max(0, min(k, len(self.datos) - 1))
        for i, b in enumerate(self.botones_arm):
            b.marcar(i == k)
        if not sin_fundido and self.isVisible():
            self._fundido.lanzar(self.sa.grab(), self.sa.geometry().translated(self.sa.parentWidget().pos()))
        self.sel = k
        d = self.datos[k]
        for i, (nombre, lista) in enumerate((("Avisos", d["avisos"]), ("Errores", d["errores"])), 1):
            self.seg.botones[i].setText("%s · %d" % (nombre, len(lista)) if lista else nombre)
        fecha, hora = d["ini"].split(" ")
        if d["tipo"] == "armado":
            self.l_ev.setText(d["evento"] or "Armado")
            total = sum(d["etapas"].values())
            meta = [duracion(total)]
            if d["videos"]:
                meta.append("%d de %d videos" % d["videos"] if d["videos"][0] != d["videos"][1]
                            else "%d video%s" % (d["videos"][1], "" if d["videos"][1] == 1 else "s"))
            elif d["resultado"] in TEXTO_RESULTADO:
                meta.append(TEXTO_RESULTADO[d["resultado"]])
            self.l_meta.setText(" · ".join(meta))
            self.etapas.show()
            self.etapas.poner(d["etapas"])
            e = d["etapas"]
            for clave, t in self.t_etapas.items():
                t.setText(duracion(e.get(clave)) if e.get(clave) else "–")
            self.l_etapas.show()
        else:
            self.l_ev.setText("Fuera de un armado")
            self.l_meta.setText("%s %s" % (dia(fecha), hora[:5]))
            self.etapas.hide()
            self.l_etapas.hide()
        self._llenar()

    def _filtro(self, _i):
        if self.datos:
            if self.isVisible():
                self._fundido.lanzar(self.sa.grab(), self.sa.geometry().translated(self.sa.parentWidget().pos()))
            self._llenar()

    # ---------------------------------------------------------------- lo que paso en el elegido
    def _vaciar(self):
        self._goteo.stop()
        self._cola, self._sueltas = [], []
        while self.lista.count() > 1:                # (queda el muelle del final)
            w = self.lista.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.deleteLater()

    def _que_se_ve(self):
        """Lo del armado elegido segun el filtro, de lo mas nuevo a lo mas viejo."""
        d = self.datos[self.sel]
        f = max(0, self.seg.actual())
        if f == 1:
            return d["avisos"]
        if f == 2:
            return d["errores"]
        todo = list(d["errores"]) + list(d["avisos"]) + [dict(h, tipo="hito" if h["tipo"] != "listo" else "listo")
                                                         for h in d["hitos"]]
        return sorted(todo, key=lambda x: (x["fecha"], x["hora"]), reverse=True)

    def _llenar(self):
        self._vaciar()
        lista = self._que_se_ve()
        if not lista:
            self.lista.insertWidget(0, self._vacio())
            return
        self._cola = list(lista[:MAX_TARJETAS])
        if len(lista) > MAX_TARJETAS:                # lo que no cabe aqui sigue en el archivo
            self._cola.append(len(lista) - MAX_TARJETAS)
        self._goteo.start()
        self.sa.verticalScrollBar().setValue(0)

    def _vacio(self):
        f = max(0, self.seg.actual())
        w = QWidget(objectName="vreg_vacio")
        w.setMinimumHeight(px(300))
        l = QVBoxLayout(w)
        l.setSpacing(px(14))
        l.addStretch(1)
        ic = QLabel()
        ic.setPixmap(piezas.icono("check", self._tono(VERDE), px(80)))
        l.addWidget(ic, 0, Qt.AlignHCenter)
        l.addWidget(QLabel(("Sin errores" if f == 2 else "Sin avisos" if f == 1 else "Nada anotado") +
                           (" en este armado" if self.datos else " todavía"), objectName="vreg_vacio_t"), 0,
                    Qt.AlignHCenter)
        l.addWidget(QLabel("Si algo falla, aquí queda qué pasó y a qué hora.", objectName="vreg_t"), 0,
                    Qt.AlignHCenter)
        l.addStretch(1)
        return w

    def _gotear(self):
        """(animacion de entrada) una tanda de tarjetas por cuadro (5 ms): se ven llegar y la ventana no se traba."""
        t0, n = time.perf_counter(), 0
        self._fijar()
        while self._cola:
            x = self._cola.pop(0)
            if isinstance(x, int):                   # el final: cuantos mas viejos quedaron fuera
                fin = QLabel("… y %d más antiguos (están en registro.log)" % x, objectName="vreg_t")
                fin.setAlignment(Qt.AlignHCenter)
                self.lista.insertWidget(self.lista.count() - 1, fin)
                continue
            f = self._tarjeta(x) if x["tipo"] in ("error", "aviso") else self._hito(x)
            self.lista.insertWidget(self.lista.count() - 1, f)
            f.ensurePolished()
            self._sueltas.append(f)
            n += 1
            if n >= POR_CUADRO or time.perf_counter() - t0 > TANDA_S:
                return
        if not self._sueltas:
            self._goteo.stop()

    def _fijar(self):
        """La tarjeta ya colocada se queda con su alto (no se vuelve a medir con cada tanda); «Detalle» se lo
        devuelve (_detalle)."""
        quedan = []
        for f in self._sueltas:
            if f.isVisible() and f.height() > 0 and f.height() == f.heightForWidth(f.width()):
                f.setFixedHeight(f.height())
            elif len(quedan) < 400:
                quedan.append(f)
        self._sueltas = quedan

    def _hito(self, x):
        """Una linea de lo que paso (un paso del armado, un video listo): el dibujo de su clase, lo justo y la hora."""
        icono, dice = clase(x["titulo"])
        f = QFrame(objectName="vreg_card")
        l = QHBoxLayout(f)
        l.setContentsMargins(px(22), px(14), px(22), px(14))
        l.setSpacing(px(14))
        punto = QLabel()
        punto.setPixmap(piezas.icono(icono, self._tono(VERDE if x["tipo"] == "listo" else ORO) if x["tipo"] == "listo" or not self.isla else "#A9A9B0",
                                     px(14 if icono == "punto" else 30)))
        punto.setFixedWidth(px(34))
        l.addWidget(punto, 0, Qt.AlignTop)
        t = QLabel(dice, objectName="vreg_hito")
        t.setAccessibleName(x["titulo"])
        t.setWordWrap(True)
        t.setTextFormat(Qt.PlainText)
        l.addWidget(t, 1)
        l.addWidget(QLabel(x["hora"][:5], objectName="vreg_hora"), 0, Qt.AlignTop)
        return f

    def _tarjeta(self, x):
        f = QFrame(objectName="vreg_card")
        f.setProperty("tipo", x["tipo"])
        f.det = None                                 # la traza se crea al pedirla (un QPlainTextEdit pesa)
        l = QVBoxLayout(f)
        l.setContentsMargins(px(22), px(14), px(22), px(16))
        l.setSpacing(px(6))
        cab = QHBoxLayout()
        cab.setSpacing(px(12))
        punto = QLabel()
        punto.setPixmap(piezas.icono("aviso", self._tono(ROJO if x["tipo"] == "error" else AMBAR), px(30)))
        punto.setAccessibleName("Error" if x["tipo"] == "error" else "Aviso")       # (25-dic) lo dice el triángulo, rojo o ámbar
        cab.addWidget(punto)
        cab.addWidget(QLabel(x["hora"][:5], objectName="vreg_hora"))
        if self._es_nuevo(x):
            cab.addWidget(QLabel("Nuevo", objectName="vreg_nuevo"))
        if x.get("veces", 1) > 1:
            cab.addWidget(QLabel("×%d" % x["veces"], objectName="vreg_veces"))
        cab.addStretch(1)
        version = x.get("sesion", "").split("·")[-1].strip()
        if version:
            cab.addWidget(QLabel(version, objectName="vreg_hora"))
        l.addLayout(cab)
        t = QLabel(x["titulo"], objectName="vreg_tit")
        t.setWordWrap(True)
        t.setTextFormat(Qt.PlainText)
        l.addWidget(t)
        if x.get("explica"):
            e = QLabel(x["explica"], objectName="vreg_exp")
            e.setTextFormat(Qt.PlainText)
            e.setWordWrap(True)
            l.addWidget(e)
        pie = QHBoxLayout()
        pie.setSpacing(px(30))
        if x.get("detalle"):
            b = QPushButton("Detalle", objectName="vreg_mas", checkable=True)
            b.setCursor(Qt.PointingHandCursor)
            b.toggled.connect(lambda on, f=f, x=x, b=b: self._detalle(f, x, b, on))
            pie.addWidget(b)
        c = QPushButton("Copiar", objectName="vreg_mas")
        c.setCursor(Qt.PointingHandCursor)
        c.setToolTip("Copia este %s (para pegarlo en un mensaje)" % x["tipo"])
        c.clicked.connect(lambda _=False, x=x, c=c: self._copiar_uno(x, c))
        pie.addWidget(c)
        pie.addStretch(1)
        l.addLayout(pie)
        return f

    def _alto_detalle(self, d, texto):
        """Lo que mide la traza ya partida en renglones (hasta 360): el documento no lo sabe hasta que se pinta."""
        d.ensurePolished()
        fm = d.fontMetrics()
        ancho = max(px(200), self.sa.width() - px(14) - 2 * px(22) - 2 * px(10) - px(34))
        renglones = sum(max(1, int(math.ceil(fm.horizontalAdvance(r) * 1.12 / ancho))) for r in texto.split("\n"))
        return min(px(380), (renglones + 1) * fm.lineSpacing() + 2 * px(10) + px(16))

    def _detalle(self, f, x, b, abrir):
        """La traza crece (200 ms) o se pliega (160 ms)."""
        b.setText("Ocultar" if abrir else "Detalle")
        d = f.det
        if d is None:
            if not abrir:
                return
            d = f.det = QPlainTextEdit(x["detalle"], objectName="vreg_det")
            d.setReadOnly(True)
            d.setMaximumHeight(0)
            if f in self._sueltas:
                self._sueltas.remove(f)
            f.setMinimumHeight(0)                    # (tenia el alto fijo: ahora crece con su traza)
            f.setMaximumHeight(16777215)
            f.layout().addWidget(d)
            d.alto = self._alto_detalle(d, x["detalle"])     # (ya dentro: con la letra de la hoja)
        if abrir:
            d.show()
        a = QPropertyAnimation(d, b"maximumHeight", d)
        a.setDuration(200 if abrir else 160)
        a.setStartValue(d.maximumHeight())
        a.setEndValue(d.alto if abrir else 0)
        a.setEasingCurve(QEasingCurve.OutCubic if abrir else QEasingCurve.InCubic)
        if abrir:                                    # al acabar de abrirse, que se vea entera (sin salirse por abajo)
            a.finished.connect(lambda f=f: self.sa.ensureWidgetVisible(f, 0, px(14)))
        else:
            a.finished.connect(d.hide)
        a.start(a.DeletionPolicy.DeleteWhenStopped)

    # ---------------------------------------------------------------- copiar
    def texto(self):
        """Todo lo del armado elegido, como texto (para pegarlo en un mensaje), con el equipo y la version arriba."""
        if not self.datos:
            return ""
        d = self.datos[self.sel]
        lineas = []
        for e in d["entradas"]:
            lineas.append("%s %s  %-7s %s" % (e["fecha"][5:], e["hora"], e["nivel"], e["texto"].strip()))
            lineas.extend("        " + l for l in e["resto"])
        cabeza = "%s · %s" % (d["evento"] or ("Armado" if d["tipo"] == "armado" else "Fuera de un armado"),
                              self._resumen(d))
        return _con_equipo(cabeza + "\n" + "\n".join(lineas))

    def _copiar(self):
        QGuiApplication.clipboard().setText(self.texto())
        b = self.b_copiar
        b.setText("Copiado")
        b.setIcon(piezas.qicono("check", self._tono(VERDE), px(28)))
        QTimer.singleShot(1800, b, lambda: (b.setText("Copiar"),
                                            b.setIcon(piezas.qicono("copiar", "#F2F6F7", px(28)))))

    def _limpiar(self):
        """Limpia el registro a la vista (registro.limpiar, en un hilo) y lo vuelve a leer: lo que se ve se apaga en
        foto sobre la lista vacía."""
        if self._leyendo or not self.b_limpiar.isEnabled():
            return
        self.b_limpiar.setEnabled(False)

        def listo(_marca, error):
            b = self.b_limpiar
            if error is not None:
                b.setEnabled(True)
                self.l_estado.setText("No pude limpiar el registro: %s" % error)
                return
            if self.isVisible():
                self._fundido.lanzar(self.sa.grab(), self.sa.geometry().translated(self.sa.parentWidget().pos()))
            self.visto = time.strftime("%Y-%m-%d %H:%M:%S")
            self._pedir()
            b.setText("Limpio")
            b.setIcon(piezas.qicono("check", self._tono(VERDE), px(28)))
            QTimer.singleShot(1800, b, lambda: (b.setText("Limpiar"), b.setEnabled(True),
                                                b.setIcon(piezas.qicono("papelera", "#F2F6F7", px(28)))))
        qt_kit.correr_en_hilo(self, registro.limpiar, listo)

    def _copiar_uno(self, x, b):
        QGuiApplication.clipboard().setText(_con_equipo(como_texto(x)))
        self._hecho(b, True, "Copiado")
        QTimer.singleShot(1600, b, lambda: self._hecho(b, False, "Copiar"))

    @staticmethod
    def _hecho(b, si, texto):
        b.setText(texto)
        b.setProperty("hecho", bool(si))
        b.style().unpolish(b)
        b.style().polish(b)

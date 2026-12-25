# -*- coding: utf-8 -*-
"""
vistas_ajustes.py - Lo que se abre con DOBLE CLIC en Ajustes > Sonido (18-nov).

La persona: «si doy doble click, que me salga el pop up con todas las canciones de cada música de estilo, y en las
intro igual: doble click me da el ejemplo de cómo se ve».

    ListaCanciones(carpeta)        las pistas de un estilo, cada una con su boton para oirla (un trozo)
    VistaIntro(cortes, fotos, sfx) las 8 fotos de la apertura entrando con ESE ritmo (y su efecto de sonido), en bucle
    sonar(ruta, desde, seg) / callar()

El sonido no usa QtMultimedia (no va en el instalador): en Windows lo toca MCI (MP3) o winsound (un WAV entero), siempre
desde su propio hilo (_hilo_sonido: la ventana solo deja la orden); si MCI no puede, ffmpeg saca un trozo a WAV. En Mac,
afplay. Sin sonido, las piezas siguen funcionando calladas.
"""
import os
import sys
import time
import shutil
import tempfile
import threading
import subprocess

from PySide6.QtCore import Qt, QRectF, QTimer, QSize, QPointF
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QFont, QFontMetricsF, QPainterPath, QImageReader
from PySide6.QtGui import QLinearGradient, QRadialGradient
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton

import rutas
import piezas
from piezas import px

_sonando = {"n": 0, "proc": None, "hasta": 0.0, "cola": None, "candado": threading.Lock()}


def _mci(orden):
    """Una orden al reproductor de Windows (MCI). Devuelve (codigo de error, respuesta). Solo desde el hilo del
    sonido (_hilo_sonido): cada orden tarda decenas de ms."""
    import ctypes
    buf = ctypes.create_unicode_buffer(256)
    err = ctypes.windll.winmm.mciSendStringW(orden, buf, 255, None)
    return err, buf.value


def estado():
    """«playing» mientras suena el trozo pedido; '' si no (sin preguntarle a MCI: la ventana no espera)."""
    return "playing" if time.time() < _sonando["hasta"] else ""


def callar():
    """Corta lo que suena. Vuelve al instante: lo hace el hilo del sonido."""
    _sonando["n"] += 1
    _sonando["hasta"] = 0.0
    if _sonando["cola"] is not None:
        _sonando["cola"].put(("callar",))


def sonar(ruta, desde=0.0, seg=25.0):
    """Toca un trozo del archivo sin trabar la ventana. Otra llamada o callar() lo corta.

    (18-nov, la persona en el instalado: «hay un error en el pop up, no me deja reproducir») En Windows lo toca el
    reproductor del sistema (MCI) directo del MP3 o WAV; si MCI no puede, queda el camino de antes (ffmpeg + winsound).
    (1.9.0, medido en la ventana real) Las ordenes MCI NO vuelven al instante: 15-135 ms cada una y, con el audio
    ocupado, segundos (4,4 s trabada la ventana con la vista de la intro). Ahora van a un hilo que vive todo el
    programa (el hilo que abre el MCI es el que lo toca); la ventana solo deja la orden en la cola."""
    _sonando["n"] += 1
    _sonando["hasta"] = time.time() + float(seg)
    with _sonando["candado"]:
        if _sonando["cola"] is None:
            import queue
            _sonando["cola"] = queue.SimpleQueue()
            threading.Thread(target=_hilo_sonido, daemon=True, name="sonido").start()
    _sonando["cola"].put(("sonar", ruta, float(desde), float(seg), _sonando["n"]))


def _hilo_sonido():
    abierto = [None]                              # el archivo que tiene abierto MCI (repetir el mismo no lo reabre)
    while True:
        orden = _sonando["cola"].get()
        try:
            if orden[0] == "callar":
                _parar(abierto)
            elif orden[1:] and orden[-1] == _sonando["n"]:      # nadie pidio otra cosa mientras esperaba
                _tocar(abierto, *orden[1:])
        except Exception:
            pass


def _parar(abierto, cerrar=True):
    if os.name == "nt":
        _mci("stop trailer_oir")
        if cerrar:                                # cerrado: el archivo queda libre (Quitar lo puede mover)
            _mci("close trailer_oir")
            abierto[0] = None
        import winsound
        winsound.PlaySound(None, 0)
    elif _sonando["proc"] is not None:
        _sonando["proc"].kill()
        _sonando["proc"] = None


def _tocar(abierto, ruta, desde, seg, turno):
    if os.name == "nt" and desde <= 0.0 and ruta.lower().endswith(".wav"):
        try:                                      # (1.9.0) un WAV entero (el efecto de la intro): winsound empieza en
            _parar(abierto)                       # ~1 ms; MCI tardaba ~150 ms en «play» y el sonido iba tarde
            import winsound
            winsound.PlaySound(ruta, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return
        except Exception:
            pass
    if os.name == "nt":
        try:
            if abierto[0] == ruta:                # el efecto de la intro en bucle: solo volver a empezar (~25 ms)
                _mci("stop trailer_oir")
                err = 0
            else:
                _parar(abierto)
                corto = ruta
                try:                              # MCI no quiere rutas largas ni con caracteres raros: la corta (8.3)
                    import ctypes
                    b = ctypes.create_unicode_buffer(600)
                    if ctypes.windll.kernel32.GetShortPathNameW(ruta, b, 600):
                        corto = b.value
                except Exception:
                    pass
                err, _ = _mci('open "%s" type mpegvideo alias trailer_oir' % corto)
                if not err:
                    abierto[0] = ruta
                    _mci("set trailer_oir time format milliseconds")
            if not err:
                a = int(desde * 1000)
                err, _ = _mci("play trailer_oir from %d to %d" % (a, a + int(seg * 1000)))
                if err:                           # mas corta que el trozo pedido: entera
                    err, _ = _mci("play trailer_oir from 0")
                if not err:
                    return
            _parar(abierto)
        except Exception:
            pass
    else:
        _parar(abierto)
    try:
        if sys.platform == "darwin":
            _sonando["proc"] = subprocess.Popen(["afplay", "-t", "%.1f" % seg, ruta])
            return
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg or os.name != "nt":
            return
        wav = os.path.join(tempfile.gettempdir(), "trailer_oir_%d.wav" % (turno % 4))
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.2f" % desde, "-t", "%.2f" % seg,
                        "-i", ruta, "-ac", "2", "-ar", "44100", wav], capture_output=True, timeout=60,
                       creationflags=rutas.SIN_VENTANA)
        if turno == _sonando["n"] and os.path.exists(wav):       # nadie pidio otra cosa mientras tanto
            import winsound
            winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        pass


PAPEL_TXT = {"apertura": "Apertura", "romantica": "Romántica", "fiesta": "Fiesta", "epica": "Épica"}
GRUPO_TXT = {"VALS": "Vals", "FIESTA": "Fiesta", "MUSICA DE BODA": "Música de boda", "MUSICA DE XV": "Música de XV",
             "INSTRUMENTALES": "Instrumentales"}
_FUERA_TITULO = ("(official music video)", "[official music video]", "(video oficial)", "(official video)",
                 "(official audio)", "sub español", "karaoke♬")


def titulo_cancion(nombre):
    """El nombre para leer: «02 ROMANTICA C - A THOUSAND YEARS (VIOLIN).mp3» -> «A Thousand Years (Violin)»;
    «03 FIESTA CORTA.mp3» -> «Fiesta corta»; los de YouTube sin «(Official Music Video)» ni lo que va tras «｜»."""
    import re

    def mayuscula(w):                                      # «(VIOLIN)» -> «(Violin)», «XV» se queda
        if w in ("XV", "DJ", "II", "III"):
            return w
        i = next((k for k, c in enumerate(w) if c.isalpha()), None)
        return w if i is None else w[:i] + w[i].upper() + w[i + 1:].lower()
    base = os.path.splitext(os.path.basename(nombre))[0]
    m = re.match(r"^\d+\s+(INTRO|ROMANTICA|FIESTA|EPICA)\b\s*\S?\s*-\s+(.+)$", base, re.I)
    if m:
        base = m.group(2)
    elif re.match(r"^\d+\s+(INTRO|ROMANTICA|FIESTA|EPICA)\b", base, re.I):
        p = re.sub(r"^\d+\s+", "", base).split()
        primera = {"ROMANTICA": "Romántica", "EPICA": "Épica"}.get(p[0].upper(), p[0].capitalize())
        return " ".join([primera] + [w.upper() if len(w) == 1 else w.lower() for w in p[1:]])
    base = re.sub(r"@\S+", "", base.split("｜")[0])         # sin «@canal» de YouTube
    for x in _FUERA_TITULO:
        i = base.lower().find(x)
        if i >= 0:
            base = base[:i] + base[i + len(x):]
    base = re.sub(r"\s+", " ", base).strip(" -·")
    if base.isupper():                                     # TODO EN MAYUSCULAS -> Cada Palabra
        base = " ".join(mayuscula(w) for w in base.split())
    return base or nombre


FILAS_AL_ABRIR = 7             # filas de canciones que se crean al abrir el cuadro (las demás, después)


class CancionesEstilo(QWidget):
    """(1.8.9, la persona: «si escojo el estilo de música me sale el pop up, pero si agrego otra canción o cambio
    alguna, que se pueda; ya te di las carpetas de música pero no lo veo ahí aún») El popup de un estilo de música:

      En este estilo   por partes (apertura, romántica…): cada canción con su ▶ (un trozo; mientras suena, sus barras bailan) y, en iconos,
                       cambiar y quitar; las quitadas, con volver a poner
      Tu música        las carpetas de música de la persona (recursos/musica/TU MUSICA), en grupos que se abren;
                       cada una con «Agregar» (y su parte: apertura, romántica, fiesta o épica) o «Usar esta» al cambiar
      Otra de la PC    cualquier archivo de audio

    Lo hace musica_propia (agregar / quitar / devolver): se guarda al momento y el armado lo usa. Una sola hoja de
    estilo para todo (antes una por boton: el popup tardaba 90 ms en abrir) y los grupos se arman al abrirlos."""

    def __init__(self, estilo, mp, ventana=None, parent=None):
        super().__init__(parent)
        self.estilo, self.mp, self.ventana = estilo, mp, ventana
        self._cambiando = None
        self._oyendo = None
        self._nueva = None
        self._abiertos = set()
        self.setObjectName("canciones")
        self.isla = piezas.con_isla(ventana)         # (25-dic) el estilo «Isla»: lo mismo, sin oro ni verde
        self.setStyleSheet(piezas.hoja_isla(self._hoja()) + (
            "QFrame#fila { background: #151517; border: 1px solid #151517; } QFrame#fila:hover { background: #1B1B1E; }"
            "QPushButton#accion, QPushButton#chip { background: #26262A; border: 1px solid #26262A; }"
            "QPushButton#accion:hover, QPushButton#chip:hover { background: #333338; border-color: #333338; }"
            "QPushButton#oir { background: #26262A; border: 1px solid #26262A; } QPushButton#oir:hover { background: #333338; }"
            "QPushButton#grupo { background: #151517; border: 1px solid #151517; } QPushButton#grupo:hover { background: #1B1B1E; }"
            ) if self.isla else self._hoja())
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(px(16))
        self.aviso = QLabel(objectName="aviso")
        self.aviso.setWordWrap(True)
        self.aviso.setMaximumHeight(0)
        v.addWidget(self.aviso)
        from PySide6.QtWidgets import QScrollArea, QFrame
        self.scroll = QScrollArea(objectName="lista")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.scroll, 1)
        pie = QHBoxLayout()
        pie.setSpacing(px(18))
        self.b_pc = QPushButton("Otra canción de la PC…", objectName="accion")
        self.b_pc.setCursor(Qt.PointingHandCursor)
        self.b_pc.clicked.connect(self._de_la_pc)
        self.b_cancelar = QPushButton("No cambiar", objectName="accion")
        self.b_cancelar.setCursor(Qt.PointingHandCursor)
        self.b_cancelar.clicked.connect(lambda: self._modo_cambio(None))
        self.b_cancelar.hide()
        pie.addWidget(self.b_pc)
        pie.addWidget(self.b_cancelar)
        pie.addStretch(1)
        v.addLayout(pie)
        # alto FIJO: el popup no crece despues de abrirse; al salir el aviso de «Cambiar» la lista le cede su sitio
        # (con un minimo para la lista el pie quedaba encima de la ultima fila)
        alto_v = ventana.height() if ventana is not None else 900
        # lo demas del popup (icono, titulo, «Listo» y margenes) se lleva ~px(640): en una ventana baja, menos lista
        self.setFixedHeight(max(px(300), min(int(alto_v * 0.56), alto_v - px(640) - 40, px(1050))))
        self.scroll.setMinimumHeight(px(160))
        self.setMinimumWidth(px(1040))
        self._llenar()

    # ------------------------------------------------------------------ aspecto
    @staticmethod
    def _hoja():
        return (
            "QWidget#canciones, QScrollArea#lista, QWidget#cuerpo { background: transparent; border: none; }"
            "QFrame#fila { border-radius: %(r)dpx; border: 1px solid rgba(255,255,255,0.13);"
            " background: rgba(255,255,255,0.035); }"
            "QFrame#fila:hover { background: rgba(255,255,255,0.075); }"
            "QFrame#fila[estado=\"quitada\"] { background: transparent; border-style: dashed; }"
            "QFrame#fila[estado=\"nueva\"] { border: 1px solid #22C47E; background: rgba(34,196,126,0.16); }"
            "QFrame#fila[estado=\"cambiando\"] { border: 1px solid #E2B04F; background: rgba(226,176,79,0.12); }"
            "QLabel#titulo { font-size: %(f1)dpx; font-weight: 600; color: #F4F8F6; background: transparent; }"
            "QFrame#fila[estado=\"quitada\"] QLabel#titulo { color: #7E8E93; }"
            "QLabel#sub { font-size: %(f2)dpx; color: #9DB0B6; background: transparent; }"
            "QLabel#seccion { font-size: %(f3)dpx; font-weight: 700; color: #E2B04F; background: transparent;"
            " padding-top: %(p)dpx; }"
            "QLabel#nota { font-size: %(f2)dpx; color: #9DB0B6; }"
            "QLabel#aviso { font-size: %(f2)dpx; color: #F3D9A0; background: rgba(226,176,79,0.13);"
            " border: 1px solid rgba(226,176,79,0.55); border-radius: %(r)dpx; padding: %(p)dpx %(p2)dpx; }"
            "QPushButton#oir { padding: 0px; min-width: %(b)dpx; max-width: %(b)dpx; min-height: %(b)dpx;"
            " max-height: %(b)dpx; border-radius: %(br)dpx; border: 1px solid rgba(124,245,192,0.45); background: rgba(34,196,126,0.10); }"
            "QPushButton#oir:hover { background: rgba(34,196,126,0.22); }"
            "QPushButton#oir:checked { background: rgba(34,196,126,0.55); border-color: #7CF5C0; }"
            "QPushButton#accion, QPushButton#chip, QPushButton#chip_sugerido, QPushButton#accion_oro {"
            " padding: 0 %(p2)dpx; min-height: %(ba)dpx; border-radius: %(bar)dpx; font-size: %(f2)dpx;"
            " font-weight: 600; color: #EAF2EF; border: 1px solid rgba(255,255,255,0.22);"
            " background: rgba(255,255,255,0.04); }"
            "QPushButton#accion:hover, QPushButton#chip:hover { background: rgba(255,255,255,0.11); }"
            "QPushButton#chip_sugerido, QPushButton#accion_oro { color: #04150D; border-color: #22C47E;"
            " background: #22C47E; }"
            "QPushButton#chip_sugerido:hover, QPushButton#accion_oro:hover { background: #3EE09A; }"
            "QPushButton#grupo { text-align: left; padding: 0 %(p2)dpx; min-height: %(bg)dpx; border-radius: %(r)dpx;"
            " font-size: %(f1)dpx; font-weight: 600; color: #EAF2EF; border: 1px solid rgba(226,176,79,0.30);"
            " background: rgba(226,176,79,0.06); }"
            "QPushButton#grupo:hover { background: rgba(226,176,79,0.14); }"
            % {"r": px(16), "f1": px(29), "f2": px(24), "f3": px(25), "p": px(10), "p2": px(24), "b": px(58),
               "br": px(29), "ba": px(54), "bar": px(27), "bg": px(66)})

    @staticmethod
    def _repulir(w, **props):
        for k, val in props.items():
            w.setProperty(k, val)
        for x in [w] + w.findChildren(QLabel):
            x.style().unpolish(x)
            x.style().polish(x)

    # ------------------------------------------------------------------ armar la lista
    def _llenar(self, enfocar=None):
        """(Re)hace la lista: las del estilo y los grupos de «Tu música» (cerrados, salvo los que estaban abiertos)."""
        callar()
        self._oyendo = None
        viejo = self.scroll.takeWidget()
        if viejo is not None:
            viejo.deleteLater()
        cuerpo = QWidget(objectName="cuerpo")
        lay = QVBoxLayout(cuerpo)
        lay.setContentsMargins(0, 0, px(14), 0)
        lay.setSpacing(px(10))
        pistas = self.mp.pistas(self.estilo)
        activas = [p for p in pistas if not p["quitada"]]
        # las que ya estan (por su titulo): en «Tu música» dicen «Ya está» en vez de «Agregar» (no se duplican)
        self._ya = {titulo_cancion(p["nombre"]).lower() for p in activas}
        foco = None
        orden = {"apertura": 0, "romantica": 1, "fiesta": 2, "epica": 3}

        def hacer(p):
            # (25-dic, la persona: «menos texto») su parte del video va UNA vez, encima de las suyas; cambiar y quitar, en iconos
            if isinstance(p, str):
                return QLabel(p, objectName="seccion")
            if p["quitada"]:
                return self._fila(titulo_cancion(p["nombre"]), "", p["ruta"],
                                  [("Volver a poner", "accion", lambda _=False, n=p["nombre"]: self._devolver(n), "refrescar")],
                                  estado="quitada")
            return self._fila(titulo_cancion(p["nombre"]), "Vuelve: es la única de su parte" if p.get("volvio") else "", p["ruta"],
                              [("Cambiar", "accion", lambda _=False, x=p: self._modo_cambio(x), "refrescar"),
                               ("Quitar", "accion", lambda _=False, x=p: self._quitar(x), "papelera")],
                              estado="cambiando" if self._cambiando and self._cambiando["ruta"] == p["ruta"] else "")

        # (29-nov, MEDIDO: abrir este cuadro congelaba la ventana ~110 ms; 36 eran crear TODAS las filas y otros 45
        # vestirlas y fotografiarlas para la entrada) al abrir solo se crean las que se ven; las demás llegan de dos en
        # dos por cuadro con el cuadro ya a la vista. Al rehacer la lista con algo que enfocar, todas de una vez.
        self._gen = getattr(self, "_gen", 0) + 1
        ordenadas = sorted(pistas, key=lambda x: (x["quitada"], orden.get(x["papel"], 9), titulo_cancion(x["nombre"])))
        seguidas, parte = [], None
        for p in ordenadas:
            suya = "Quitadas" if p["quitada"] else PAPEL_TXT.get(p["papel"], "")
            if suya and suya != parte:
                seguidas.append(suya)
            parte = suya
            seguidas.append(p)
        ordenadas = seguidas
        ahora = len(ordenadas) if (enfocar or self.isVisible()) else FILAS_AL_ABRIR
        for p in ordenadas[:ahora]:
            fila = hacer(p)
            if enfocar and not isinstance(p, str) and p["ruta"] == enfocar:
                foco = fila
            lay.addWidget(fila)
        resto, sitio, gen = ordenadas[ahora:], [lay.count()], self._gen

        def gotear():
            if gen != self._gen or not resto:
                return
            try:
                for _ in range(2):
                    if resto:
                        lay.insertWidget(sitio[0], hacer(resto.pop(0)))
                        sitio[0] += 1
            except RuntimeError:                       # el cuadro se cerró a medias: la lista ya no existe
                return
            if resto:
                QTimer.singleShot(piezas.CUADRO_MS, cuerpo, gotear)
        if resto:
            QTimer.singleShot(320, cuerpo, gotear)     # (cuando el cuadro ya entró: 240 ms)
        bib = self.mp.biblioteca()
        if bib:
            lay.addWidget(QLabel("Tu música", objectName="seccion"))
            for grupo, rutas_g in bib:
                lay.addWidget(self._grupo(grupo, rutas_g))
        lay.addStretch(1)
        self.scroll.setWidget(cuerpo)
        if foco is not None:
            self._resaltar(foco)

    def _fila(self, titulo, sub, ruta, botones, estado=""):
        from PySide6.QtWidgets import QFrame
        f = QFrame(objectName="fila")
        f.setProperty("estado", estado)
        h = QHBoxLayout(f)
        h.setContentsMargins(px(16), px(10), px(16), px(10))
        h.setSpacing(px(18))
        if ruta:
            oir = _BotonOir(self.isla)
            oir.setCursor(Qt.PointingHandCursor)
            oir.setFixedSize(px(58), px(58))          # (el estilo general de los botones lo estiraba a lo ancho)
            oir.setToolTip("Oír un trozo")
            oir.toggled.connect(lambda si, b=oir, r=ruta: self._oir(b, r, si))
            h.addWidget(oir)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        t = QLabel(titulo, objectName="titulo")
        t.setToolTip(os.path.basename(ruta) if ruta else "")
        t.setWordWrap(True)                            # un titulo largo no ensancha la lista (tapaba los botones)
        textos.addWidget(t)
        if sub:
            s = QLabel(sub, objectName="sub")
            s.setWordWrap(True)
            textos.addWidget(s)
        h.addLayout(textos, 1)
        f._botones = QHBoxLayout()
        f._botones.setSpacing(px(12))
        h.addLayout(f._botones)
        self._poner_botones(f, botones)
        return f

    @staticmethod
    def _poner_botones(fila, botones):
        while fila._botones.count():
            w = fila._botones.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        for texto, nombre, fn, *icono in botones:
            b = QPushButton("" if icono else texto, objectName=nombre)
            if icono:                                  # (25-dic) el dibujo lo dice; el nombre queda para el lector de pantalla
                b.setIcon(piezas.qicono(icono[0], "#E8ECEE", px(30)))
                b.setIconSize(QSize(px(30), px(30)))
                b.setAccessibleName(texto)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(fn)
            fila._botones.addWidget(b)

    def _grupo(self, grupo, rutas_g):
        """Un grupo de «Tu música»: el boton que lo abre y, al abrirlo, sus canciones (se arman en ese momento)."""
        caja = QWidget()
        v = QVBoxLayout(caja)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(px(10))
        nombre = GRUPO_TXT.get(grupo, grupo.capitalize())
        b = QPushButton(objectName="grupo")
        b.setCursor(Qt.PointingHandCursor)
        b.setIcon(piezas.qicono("nota", "#FFFFFF" if self.isla else "#E2B04F", px(30)))
        b.setIconSize(QSize(px(30), px(30)))
        v.addWidget(b)
        cont = QWidget()
        cv = QVBoxLayout(cont)
        cv.setContentsMargins(px(30), 0, 0, 0)
        cv.setSpacing(px(10))
        v.addWidget(cont)

        def texto():
            b.setText("   %s  ·  %d" % (nombre, len(rutas_g)))

        def abrir(animar=True):
            if not cont.property("lleno"):
                for r in rutas_g:
                    cv.addWidget(self._fila_biblioteca(r))
                cont.setProperty("lleno", True)
            cont.show()
            if animar:
                _abrir_alto(cont)

        def alternar():
            if grupo in self._abiertos:
                self._abiertos.discard(grupo)
                cont.hide()
            else:
                self._abiertos.add(grupo)
                abrir()
            texto()
        b.clicked.connect(alternar)
        if grupo in self._abiertos:
            abrir(animar=False)
        else:
            cont.hide()
        texto()
        return caja

    def _fila_biblioteca(self, ruta):
        f = self._fila(titulo_cancion(ruta), "", ruta, [])
        self._botones_biblioteca(f, ruta)
        return f

    def _botones_biblioteca(self, fila, ruta):
        if titulo_cancion(ruta).lower() in getattr(self, "_ya", set()):
            ya = QLabel("Ya está en este estilo", objectName="sub")
            fila._botones.addWidget(ya)
        elif self._cambiando is not None:
            self._poner_botones(fila, [("Usar esta", "accion_oro", lambda _=False: self._usar(ruta))])
        else:
            self._poner_botones(fila, [("Agregar", "accion", lambda _=False: self._elegir_papel(fila, ruta))])

    def _elegir_papel(self, fila, ruta):
        """«Agregar»: aparecen las 4 partes, con la sugerida en verde; un clic la agrega a este estilo."""
        sug = self.mp.papel_sugerido(ruta)
        self._poner_botones(fila, [(PAPEL_TXT[p], "chip_sugerido" if p == sug else "chip",
                                    (lambda _=False, pp=p: self._agregar(ruta, pp)))
                                   for p in ("apertura", "romantica", "fiesta", "epica")])
        _aparecer(fila)

    # ------------------------------------------------------------------ acciones
    def _oir(self, boton, ruta, si):
        if si:
            if self._oyendo is not None and self._oyendo is not boton:
                try:
                    self._oyendo.blockSignals(True)
                    self._oyendo.setChecked(False)
                    self._oyendo.blockSignals(False)
                except RuntimeError:
                    pass
            self._oyendo = boton
            sonar(ruta, 0.0 if "INTRO" in os.path.basename(ruta).upper() else 12.0, 25.0)
        elif self._oyendo is boton:
            self._oyendo = None
            callar()

    def _agregar(self, ruta, papel, quitar=None):
        """Copia en un hilo (10 MB no deben trabar la ventana) y rehace la lista con la nueva resaltada."""
        import qt_kit
        estilo, mp = self.estilo, self.mp

        def trabajo():
            nueva = mp.agregar(estilo, ruta, papel)
            if quitar is not None:
                mp.quitar(estilo, quitar)
            return nueva

        def listo(nueva, error):
            if error is not None:
                self._avisar("No pude agregar «%s»: %s" % (titulo_cancion(ruta), error))
                return
            self._cambiando = None
            self._modo_cambio(None, rehacer=False)
            self._llenar(enfocar=nueva)
        qt_kit.correr_en_hilo(self, trabajo, listo)

    def _quitar(self, pista):
        try:
            self.mp.quitar(self.estilo, pista)
        except Exception as ex:
            self._avisar("No pude quitarla: %s" % ex)
            return
        self._llenar()

    def _devolver(self, nombre):
        self.mp.devolver(self.estilo, nombre)
        self._llenar(enfocar=os.path.join(self.mp.CARPETA, self.estilo, nombre))

    def _modo_cambio(self, pista, rehacer=True):
        """«Cambiar»: arriba el aviso de cual se cambia; en «Tu música» cada una dice «Usar esta» (y la de la PC)."""
        self._cambiando = pista
        if pista is not None:
            self.aviso.setText("¿Cuál va en lugar de «%s»?" % titulo_cancion(pista["nombre"]))
            _abrir_alto(self.aviso, px(160))
            self.b_cancelar.show()
            if not self._abiertos and self.mp.biblioteca():
                self._abiertos.add(self.mp.biblioteca()[0][0])
        else:
            self.aviso.setMaximumHeight(0)
            self.b_cancelar.hide()
        if rehacer:
            self._llenar()
            if pista is not None:
                QTimer.singleShot(60, lambda: self.scroll.verticalScrollBar().setValue(
                    self.scroll.verticalScrollBar().maximum()))

    def _usar(self, ruta):
        if self._cambiando is not None:
            self._agregar(ruta, self._cambiando["papel"], quitar=self._cambiando)

    def _de_la_pc(self):
        from PySide6.QtWidgets import QFileDialog
        inicio = getattr(CancionesEstilo, "_carpeta_pc", "") or os.path.join(os.path.expanduser("~"), "Music")
        ruta, _ = QFileDialog.getOpenFileName(self.window(), "Elige una canción", inicio,
                                              "Audio (*.mp3 *.wav *.m4a *.flac)")
        if not ruta:
            return
        CancionesEstilo._carpeta_pc = os.path.dirname(ruta)
        if titulo_cancion(ruta).lower() in getattr(self, "_ya", set()):
            self._avisar("«%s» ya está en este estilo." % titulo_cancion(ruta))
            return
        if self._cambiando is not None:
            self._usar(ruta)
            return
        # sin cambiar ninguna: una fila arriba con la canción elegida y sus 4 partes
        cuerpo = self.scroll.widget()
        fila = self._fila(titulo_cancion(ruta), "Nueva: ¿en qué parte va?", ruta, [])
        fila.setProperty("estado", "nueva")
        self._elegir_papel(fila, ruta)
        cuerpo.layout().insertWidget(1, fila)
        self.scroll.verticalScrollBar().setValue(0)

    def _resaltar(self, fila):
        self._repulir(fila, estado="nueva")
        QTimer.singleShot(60, lambda: self.scroll.ensureWidgetVisible(fila, 0, px(80)))
        _aparecer(fila)

        def apagar():
            try:
                self._repulir(fila, estado="")
            except RuntimeError:
                pass
        QTimer.singleShot(1600, apagar)

    def _avisar(self, texto):
        self.aviso.setText(texto)
        _abrir_alto(self.aviso, px(160))

    def hideEvent(self, e):
        callar()
        super().hideEvent(e)


_PLAY = {}


class _BotonOir(QPushButton):
    """(25-dic, la persona: «más motions») El ▶ de una canción: mientras suena, cuatro barras que bailan; tocarlo otra vez la calla. El reloj
    corre SOLO con la canción sonando y el botón a la vista."""

    def __init__(self, isla=False):
        super().__init__(objectName="oir", checkable=True)
        self._isla, self._t0 = isla, 0.0
        self.setIcon(_icono_play(isla))
        self.setIconSize(QSize(px(26), px(26)))
        self._reloj = QTimer(self, interval=piezas.CUADRO_MS)
        self._reloj.setTimerType(Qt.PreciseTimer)
        self._reloj.timeout.connect(self._cuadro)
        self.toggled.connect(self._cambia)

    def _cambia(self, si):
        self._t0 = time.perf_counter()
        self.setIcon(QIcon() if si else _icono_play(self._isla))
        self._reloj.start() if si else self._reloj.stop()
        self.update()

    def _cuadro(self):
        if not self.isVisible():
            return
        if time.perf_counter() - self._t0 > 26.0:      # (se toca un trozo de 25 s: al acabar vuelve su ▶)
            self.setChecked(False)
            return
        self.update()

    def paintEvent(self, ev):
        super().paintEvent(ev)
        if not self.isChecked():
            return
        import math
        t = time.perf_counter() - self._t0
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        an, hueco, alto = max(2.0, self.width() * 0.075), self.width() * 0.055, self.height() * 0.46
        x = (self.width() - 4 * an - 3 * hueco) / 2.0
        entra = min(1.0, t / 0.25)
        for i, (v, f) in enumerate(((7.3, 0.0), (9.1, 1.7), (6.2, 3.1), (8.4, 4.6))):
            h = alto * (0.24 + 0.76 * entra * abs(math.sin(t * v * 0.62 + f) * math.cos(t * 1.9 + f * 0.7)))
            p.drawRoundedRect(QRectF(x + i * (an + hueco), (self.height() - h) / 2.0, an, h), an / 2.0, an / 2.0)


def _icono_play(isla=False):
    c = "#FFFFFF" if isla else "#7CF5C0"
    if c not in _PLAY:
        _PLAY[c] = piezas.qicono("play", c, px(26))
    return _PLAY[c]


def _abrir_alto(w, hasta=None):
    """Crece desde 0 hasta su alto (200 ms, OutCubic) y luego queda libre."""
    from PySide6.QtCore import QPropertyAnimation, QEasingCurve
    meta = hasta or max(1, w.sizeHint().height())
    a = QPropertyAnimation(w, b"maximumHeight", w)
    a.setDuration(200)
    a.setStartValue(0)
    a.setEndValue(meta)
    a.setEasingCurve(QEasingCurve.OutCubic)
    if hasta is None:
        a.finished.connect(lambda: w.setMaximumHeight(16777215))
    a.start(a.DeletionPolicy.DeleteWhenStopped)


def _aparecer(w):
    """Entra fundiendose (260 ms) y deja de usar el efecto al terminar (un efecto puesto encarece cada repintado)."""
    from PySide6.QtCore import QPropertyAnimation, QEasingCurve
    from PySide6.QtWidgets import QGraphicsOpacityEffect
    ef = QGraphicsOpacityEffect(w)
    w.setGraphicsEffect(ef)
    a = QPropertyAnimation(ef, b"opacity", w)
    a.setDuration(260)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.OutCubic)

    def fin():
        try:
            w.setGraphicsEffect(None)
        except RuntimeError:
            pass
    a.finished.connect(fin)
    a.start(a.DeletionPolicy.DeleteWhenStopped)


_FOTOS_INTRO = {}               # (1.9.0) ruta -> QImage ya leida (1280 px): otra intro con las mismas fotos no relee


def _leer_foto(ruta):
    """Una foto a 1280 px de ancho como mucho (en un hilo: QImageReader no frena la ventana). None si no se pudo."""
    try:
        lector = QImageReader(ruta)
        lector.setAutoTransform(True)
        tam = lector.size()
        if tam.isValid() and tam.width() > 1280:
            lector.setScaledSize(QSize(1280, int(tam.height() * 1280.0 / tam.width())))
        img = lector.read()
        return None if img.isNull() else img
    except Exception:
        return None


from PySide6.QtCore import QObject, Signal


class PuenteAvance(QObject):
    """El avance que llega de otro hilo (o del proceso aparte) pasa a la ventana por aqui (señal en cola)."""
    paso = Signal(int, str)


class VistaPreparando(QWidget):  # noqa: E302
    """(30-nov, la persona: «haga la animación de como preparando la plantilla y ya tenga lista el armado») Los pasos
    de plantilla_ref.PASOS_PREPARAR: los hechos con su marca, el de ahora con un arco que gira y una barra que avanza
    con un brillo. Al terminar se marca todo y el popup se cierra solo."""

    def __init__(self, pasos, parent=None):
        super().__init__(parent)
        self.pasos = list(pasos)
        self.actual, self.detalle, self.fin, self.error = 0, "", False, ""
        self._t0 = time.monotonic()
        self._barra = 0.0
        self.setMinimumSize(px(760), px(80) + px(62) * len(self.pasos))
        self._reloj = QTimer(self, interval=piezas.CUADRO_MS)
        self._reloj.timeout.connect(self._tic)
        self._reloj.start()

    def poner(self, i, texto=""):
        self.actual = max(self.actual, min(int(i), len(self.pasos) - 1))
        self.detalle = texto or ""
        self.update()

    def terminar(self, ok=True, texto=""):
        self.fin, self.error = True, ("" if ok else (texto or "no se pudo"))
        self.actual = len(self.pasos) - 1
        self.detalle = texto
        self.update()
        QTimer.singleShot(1400 if ok else 4000, self._cerrar_popup)

    def _cerrar_popup(self):
        w = self.parentWidget()
        while w is not None and not hasattr(w, "_cerrar"):
            w = w.parentWidget()
        if w is not None:
            try:
                w._cerrar(0)
            except Exception:
                pass

    def _tic(self):
        if not self.isVisible():
            return
        meta = (self.actual + (1.0 if self.fin else 0.35)) / float(len(self.pasos))
        self._barra += (meta - self._barra) * 0.08
        self.update()

    def hideEvent(self, e):
        self._reloj.stop()
        super().hideEvent(e)

    def showEvent(self, e):
        self._reloj.start()
        super().showEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing)
        verde, oro, tenue = QColor("#3BEE9F"), QColor("#E2B04F"), QColor("#9DB0B6")
        t = time.monotonic() - self._t0
        y = px(10)
        f = QFont(self.font())
        f.setPixelSize(px(26))
        for i, nombre in enumerate(self.pasos):
            hecho = i < self.actual or self.fin and not self.error
            ahora = i == self.actual and not hecho
            cx, cy, r = px(30), y + px(24), px(15)
            if hecho:
                p.setPen(Qt.NoPen)
                p.setBrush(verde)
                p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))
                marca = QPainterPath()
                marca.moveTo(cx - r * 0.45, cy)
                marca.lineTo(cx - r * 0.1, cy + r * 0.38)
                marca.lineTo(cx + r * 0.5, cy - r * 0.35)
                p.setPen(QPen(QColor("#04150D"), px(3.2), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawPath(marca)
            elif ahora:
                p.setPen(QPen(QColor(226, 176, 79, 60), px(3.5)))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))
                p.setPen(QPen(oro, px(3.5), Qt.SolidLine, Qt.RoundCap))
                p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), int(-t * 360 * 16) % (360 * 16), 100 * 16)
            else:
                p.setPen(QPen(QColor(157, 176, 182, 90), px(2.5)))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QRectF(cx - r, cy - r, 2 * r, 2 * r))
            f.setBold(ahora)
            p.setFont(f)
            p.setPen(QColor("white") if (hecho or ahora) else tenue)
            p.drawText(QRectF(px(64), y, self.width() - px(70), px(48)), Qt.AlignVCenter | Qt.AlignLeft, nombre)
            y += px(62)
        # la barra con su brillo que pasa
        caja = QRectF(px(8), y + px(10), self.width() - px(16), px(14))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawRoundedRect(caja, px(7), px(7))
        lleno = QRectF(caja.left(), caja.top(), caja.width() * max(0.02, min(1.0, self._barra)), caja.height())
        g = QLinearGradient(lleno.left(), 0, lleno.right(), 0)
        g.setColorAt(0, QColor("#22C47E"))
        g.setColorAt(1, verde if not self.error else QColor("#E36B5B"))
        p.setBrush(g)
        p.drawRoundedRect(lleno, px(7), px(7))
        x = lleno.left() + ((t * 0.6) % 1.0) * lleno.width()
        b = QLinearGradient(x - px(60), 0, x + px(60), 0)
        b.setColorAt(0, QColor(255, 255, 255, 0))
        b.setColorAt(0.5, QColor(255, 255, 255, 90))
        b.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(b)
        p.drawRoundedRect(lleno, px(7), px(7))
        if self.error or self.detalle and self.detalle not in self.pasos:
            f.setBold(False)
            f.setPixelSize(px(22))
            p.setFont(f)
            p.setPen(QColor("#E36B5B") if self.error else tenue)
            p.drawText(QRectF(px(8), caja.bottom() + px(6), self.width() - px(16), px(36)),
                       Qt.AlignLeft | Qt.AlignVCenter, self.error or self.detalle)


class VistaVideo(QWidget):
    """(30-nov, la persona: la Plantilla 2 «tiene que tener la vista previa igual que Plantilla 1»; eligio «tarjeta con
    imagen y ▶») Un pedazo del video de una plantilla del tráiler, en 16:9, con su sonido. El video lo decodifica
    ffmpeg en su hilo (animacion.Pelicula, como el astrolabio): la ventana solo pinta el ultimo cuadro."""
    SEGUNDOS = 30.0

    def __init__(self, video, parent=None, vertical=False, segundos=None):
        super().__init__(parent)
        # (1-dic, 1.9.29, doble clic en una plantilla) la vertical en 9:16 y todo su sonido (segundos = lo que dura)
        self._prop = 9.0 / 16.0 if vertical else 16.0 / 9.0
        self.setMinimumSize(px(420), px(746)) if vertical else self.setMinimumSize(px(900), px(510))
        self._segundos = float(segundos) if segundos else self.SEGUNDOS
        self._video, self._img, self._arranco = video, None, False
        import animacion
        self._peli = animacion.Pelicula(self._cuadro, None, self)
        self._reloj = QTimer(self, interval=120)
        self._reloj.timeout.connect(self._tic)
        self._reloj.start()

    def _caja(self):
        r = QRectF(self.rect())
        w = min(r.width(), r.height() * self._prop)
        h = w / self._prop
        return QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h)

    def _tic(self):
        # arranca cuando el popup ya entro (su tarjeta va en foto mientras entra: Popup._congelar), imagen y sonido juntos
        if self._arranco or not self.isVisible() or not self.updatesEnabled():
            return
        self._arranco = True
        c, dpr = self._caja(), self.devicePixelRatioF()
        if self._peli.reproducir(self._video, c.width() * dpr, c.height() * dpr, fps=24, bucle=True):
            sonar(self._video, 0.0, self._segundos)

    def _cuadro(self, img, _datos):
        self._img = img
        self.update()

    def hideEvent(self, e):
        self._reloj.stop()
        self._peli.detener()
        callar()
        super().hideEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        caja = self._caja()
        marco = QPainterPath()
        marco.addRoundedRect(caja, px(18), px(18))
        p.setClipPath(marco)
        p.fillRect(caja, QColor("#0B0F12"))
        if self._img is not None:
            p.drawImage(caja, self._img)
        else:                                       # mientras arranca: un brillo que pasa
            t = (time.monotonic() % 1.6) / 1.6
            g = QLinearGradient(caja.left() + caja.width() * (t * 2 - 0.5), 0,
                                caja.left() + caja.width() * (t * 2), 0)
            g.setColorAt(0, QColor(255, 255, 255, 0))
            g.setColorAt(0.5, QColor(255, 255, 255, 22))
            g.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(caja, g)
            self.update()


class VistaCine(QWidget):
    """(1.9.42, la persona eligio la propuesta 5, «Cine») La vista de una plantilla: su video llena la tarjeta; encima,
    arriba el formato y la X, abajo con un degradado «PLANTILLA», su nombre grande, lo que trae, la barra del tiempo
    con pausa y los botones «Usar esta plantilla» (o «En uso · Quitar») y «Cerrar». Va en piezas.preguntar(...,
    lleno=True, botones=()): se cierra con su X, su «Cerrar» o Esc. usar(nombre) marca o quita la plantilla; en_uso
    dice como esta. El video lo decodifica ffmpeg en su hilo (animacion.Pelicula); la ventana pinta el ultimo cuadro y
    lo de encima (solo este cuadro, a 24 c/s mientras corre)."""

    def __init__(self, video, nombre, info, vertical=True, segundos=None, en_uso=False, usar=None, alto_max=None,
                 ancho_max=None, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setCursor(Qt.ArrowCursor)
        self._video, self._nombre, self._info, self._vertical = video, nombre, info, vertical
        self._dur = float(segundos) if segundos else 30.0
        self._en_uso, self._usar = bool(en_uso), usar
        alto_max = alto_max or px(1180)
        ancho_max = ancho_max or px(1600)
        if vertical:
            h = min(alto_max, px(1180))
            w = int(h * 9 / 16.0)
        else:
            w = min(ancho_max, px(1500))
            h = int(w * 9 / 16.0)
            if h > alto_max:
                h = alto_max
                w = int(h * 16 / 9.0)
        self.setFixedSize(w, h)
        self._img, self._arranco, self._pausa = None, False, False
        self._t0, self._off, self._ultima = 0.0, 0.0, 0.0
        self._encima = None
        self._zonas = {}
        self._arrastre = None                        # (2-dic) el segundo bajo el mouse mientras se arrastra la barra
        self._barra_x = (0.0, 1.0)
        import animacion
        self._peli = animacion.Pelicula(self._cuadro, None, self)
        self._reloj = QTimer(self, interval=120)
        self._reloj.timeout.connect(self._tic)
        self._reloj.start()
        self._entra = 0.0                            # los textos de abajo suben y aparecen al empezar
        self._t_entra = None

    # ---------------------------------------------------------------- el video y el sonido
    def _pos(self):
        if self._arrastre is not None:
            return self._arrastre
        if not self._arranco:
            return 0.0
        if self._pausa:
            return self._off % self._dur
        return (self._off + time.monotonic() - self._t0) % self._dur

    def _tic(self):
        if not self._arranco:
            # arranca cuando el popup ya entro (su tarjeta va en foto mientras entra: Popup._congelar)
            if not self.isVisible() or not self.updatesEnabled():
                return
            self._arranco = True
            dpr = self.devicePixelRatioF()
            self._t0, self._t_entra = time.monotonic(), time.monotonic()
            if self._peli.reproducir(self._video, self.width() * dpr, self.height() * dpr, fps=24, bucle=True):
                sonar(self._video, 0.0, self._dur)
            return
        p = self._pos()
        if not self._pausa and p < self._ultima - 1.0:     # dio la vuelta: el sonido otra vez desde el principio
            sonar(self._video, 0.0, self._dur)
        self._ultima = p
        self.update(self._zonas.get("barra_zona", self.rect()).toRect())

    def _cuadro(self, img, _datos):
        self._img = img
        self.update()

    def _alternar_pausa(self):
        if not self._arranco:
            return
        if self._pausa:
            self._t0 = time.monotonic()
            self._pausa = False
            self._peli.pausar(False)
            sonar(self._video, self._off % self._dur, self._dur - self._off % self._dur)
        else:
            self._off = self._pos()
            self._pausa = True
            self._peli.pausar(True)
            callar()
        self.update()

    def _seg_en(self, x):
        """El segundo del video que corresponde a esa x de la barra."""
        x0, x1 = self._barra_x
        return max(0.0, min(self._dur - 0.05, (x - x0) / max(1.0, x1 - x0) * self._dur))

    def _ir_a(self, seg):
        """(2-dic, la persona: «no puedo adelantarlo con el mouse») salta a ese segundo: la imagen (ffmpeg desde ahí)
        y el sonido; si estaba en pausa, sigue andando desde ahí."""
        if not self._arranco:
            return
        seg = max(0.0, min(self._dur - 0.05, float(seg)))
        self._off, self._t0, self._ultima = seg, time.monotonic(), seg
        self._pausa = False
        dpr = self.devicePixelRatioF()
        self._peli.reproducir(self._video, self.width() * dpr, self.height() * dpr, fps=24, bucle=True, desde=seg)
        sonar(self._video, seg, self._dur - seg)
        self.update()

    def mouseReleaseEvent(self, e):
        if self._arrastre is not None and e.button() == Qt.LeftButton:
            seg, self._arrastre = self._arrastre, None
            self._ir_a(seg)
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def hideEvent(self, e):
        self._reloj.stop()
        self._peli.detener()
        callar()
        super().hideEvent(e)

    # ---------------------------------------------------------------- clics
    def _cerrar(self):
        w = self.parentWidget()
        while w is not None and not hasattr(w, "_cerrar"):
            w = w.parentWidget()
        if w is not None:
            w._cerrar(0)

    def mouseMoveEvent(self, e):
        if self._arrastre is not None:               # arrastrando la bolita: se ve el segundo, se salta al soltar
            self._arrastre = self._seg_en(e.position().x())
            self.update(self._zonas.get("barra_zona", self.rect()).toRect())
            return
        antes = self._encima
        self._encima = next((k for k, r in self._zonas.items() if k != "barra_zona" and r.contains(e.position())), None)
        self.setCursor(Qt.PointingHandCursor if self._encima else Qt.ArrowCursor)
        if antes != self._encima:
            self.update()

    def leaveEvent(self, e):
        self._encima = None
        self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        k = next((k for k, r in self._zonas.items() if k != "barra_zona" and r.contains(e.position())), None)
        if k in ("x", "cerrar"):
            self._cerrar()
        elif k == "barra" and self._arranco:         # (2-dic) clic o arrastre en la barra del tiempo
            self._arrastre = self._seg_en(e.position().x())
            self.update(self._zonas.get("barra_zona", self.rect()).toRect())
        elif k == "pausa" or k is None:
            self._alternar_pausa()
        elif k == "usar" and self._usar is not None:
            self._usar(self._nombre)
            self._en_uso = not self._en_uso
            self.update()
        e.accept()

    # ---------------------------------------------------------------- pintar
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        W, H = float(self.width()), float(self.height())
        radio = px(60)
        marco = QPainterPath()
        marco.addRoundedRect(QRectF(0, 0, W, H), radio, radio)
        p.setClipPath(marco)
        p.fillRect(self.rect(), QColor("#0B0B0C"))
        if self._img is not None:                    # el cuadro llena todo (recortado al centro)
            iw, ih = float(self._img.width()), float(self._img.height())
            k = max(W / max(1.0, iw), H / max(1.0, ih))
            p.drawImage(QRectF((W - iw * k) / 2, (H - ih * k) / 2, iw * k, ih * k), self._img)
        else:                                        # mientras arranca: un brillo que pasa
            t = (time.monotonic() % 1.6) / 1.6
            g = QLinearGradient(W * (t * 2 - 0.5), 0, W * (t * 2), 0)
            g.setColorAt(0, QColor(255, 255, 255, 0))
            g.setColorAt(0.5, QColor(255, 255, 255, 20))
            g.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(self.rect(), g)
            self.update()
        # degradados: arriba un poco, abajo hasta casi negro
        g = QLinearGradient(0, 0, 0, H)
        g.setColorAt(0.0, QColor(0, 0, 0, 140))
        g.setColorAt(0.20, QColor(0, 0, 0, 0))
        g.setColorAt(0.52, QColor(0, 0, 0, 0))
        g.setColorAt(0.86, QColor(8, 8, 8, 245))
        g.setColorAt(1.0, QColor(8, 8, 8, 252))
        p.fillRect(self.rect(), g)
        m = px(40)
        # arriba: el formato y la X
        f = QFont(self.font())
        f.setPixelSize(px(26))
        p.setFont(f)
        chip = "Vertical 9:16" if self._vertical else "Horizontal 16:9"
        cw = p.fontMetrics().horizontalAdvance(chip) + px(44)
        r_chip = QRectF(px(30), px(30), cw, px(56))
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(QColor(0, 0, 0, 120))
        p.drawRoundedRect(r_chip, r_chip.height() / 2, r_chip.height() / 2)
        p.setPen(QColor("#F2EEE6"))
        p.drawText(r_chip, Qt.AlignCenter, chip)
        r_x = QRectF(W - px(30) - px(64), px(26), px(64), px(64))
        self._zonas["x"] = r_x
        p.setPen(QPen(QColor(255, 255, 255, 110 if self._encima == "x" else 70), 1))
        p.setBrush(QColor(0, 0, 0, 160 if self._encima == "x" else 110))
        p.drawEllipse(r_x)
        p.setPen(QPen(QColor("#FFFFFF"), max(2.0, px(4)), Qt.SolidLine, Qt.RoundCap))
        c, d = r_x.center(), px(12)
        p.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
        p.drawLine(QPointF(c.x() + d, c.y() - d), QPointF(c.x() - d, c.y() + d))
        # abajo: entra subiendo (0,5 s)
        if self._t_entra is not None:
            self._entra = min(1.0, (time.monotonic() - self._t_entra) / 0.5)
            if self._entra < 1.0:
                self.update()
        e = 1 - (1 - self._entra) ** 3
        dy = (1 - e) * px(30)
        p.setOpacity(0.25 + 0.75 * e)
        y_bot = H - m
        # botones
        h_b = px(84)
        r_cer = QRectF(W - m - px(190), y_bot - h_b + dy, px(190), h_b)
        r_usa = QRectF(m, y_bot - h_b + dy, r_cer.left() - px(20) - m, h_b)
        self._zonas["usar"], self._zonas["cerrar"] = r_usa, r_cer
        oro = QLinearGradient(0, r_usa.top(), 0, r_usa.bottom())
        isla = piezas.con_isla(self)                 # (25-dic) el estilo «Isla»: blanco lo principal, gris lo demás
        if isla:
            c_usa = "#1E1E21" if self._en_uso else "#FFFFFF"
            if self._encima == "usar":
                c_usa = "#2A2A2E" if self._en_uso else "#E6E6EA"
            oro.setColorAt(0, QColor(c_usa))
            oro.setColorAt(1, QColor(c_usa))
            p.setPen(Qt.NoPen)
        elif self._en_uso:
            oro.setColorAt(0, QColor(255, 255, 255, 30))
            oro.setColorAt(1, QColor(255, 255, 255, 18))
            p.setPen(QPen(QColor("#E2B04F"), max(1.5, px(3))))
        else:
            oro.setColorAt(0, QColor("#F6D27A" if self._encima == "usar" else "#F1C866"))
            oro.setColorAt(1, QColor("#E2AE4C" if self._encima == "usar" else "#D9A441"))
            p.setPen(Qt.NoPen)
        p.setBrush(oro)
        p.drawRoundedRect(r_usa, h_b / 2, h_b / 2)
        fb = QFont(self.font())
        fb.setPixelSize(px(30))
        fb.setWeight(QFont.Bold)
        p.setFont(fb)
        color_t = ("#FFFFFF" if self._en_uso else "#000000") if isla else "#F2EEE6" if self._en_uso else "#1A1407"
        texto_u = "En uso · Quitar" if self._en_uso else "Usar esta plantilla"
        lado = px(30)                                # la palomita dibujada (el «✓» no se pide a la fuente)
        ancho_t = p.fontMetrics().horizontalAdvance(texto_u)
        x_i = r_usa.center().x() - (lado + px(12) + ancho_t) / 2
        p.drawPixmap(QRectF(x_i, r_usa.center().y() - lado / 2, lado, lado).toRect(), piezas.icono("palomita", color_t, lado))
        p.setPen(QColor(color_t))
        p.drawText(QRectF(x_i + lado + px(12), r_usa.top(), ancho_t + px(4), r_usa.height()),
                   Qt.AlignVCenter | Qt.AlignLeft, texto_u)
        p.setPen(QPen(QColor(226, 176, 79, 200 if self._encima == "cerrar" else 140), max(1.0, px(2))))
        p.setBrush(QColor(255, 255, 255, 26 if self._encima == "cerrar" else 8))
        if isla:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#2A2A2E" if self._encima == "cerrar" else "#1E1E21"))
        p.drawRoundedRect(r_cer, h_b / 2, h_b / 2)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(r_cer, Qt.AlignCenter, "Cerrar")
        # el tiempo: pausa, barra y 0:12 / 0:29
        y_c = r_usa.top() - px(44) - px(30)
        r_pa = QRectF(m, y_c - px(30), px(60), px(60))
        self._zonas["pausa"] = r_pa
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(r_pa)
        p.setBrush(QColor("#111111"))
        cx, cy = r_pa.center().x(), r_pa.center().y()
        if self._pausa:
            tri = QPainterPath()
            tri.moveTo(cx - px(8), cy - px(12))
            tri.lineTo(cx + px(13), cy)
            tri.lineTo(cx - px(8), cy + px(12))
            tri.closeSubpath()
            p.drawPath(tri)
        else:
            p.drawRoundedRect(QRectF(cx - px(10), cy - px(11), px(7), px(22)), px(2), px(2))
            p.drawRoundedRect(QRectF(cx + px(3), cy - px(11), px(7), px(22)), px(2), px(2))
        pos = self._pos()
        ft = QFont(self.font())
        ft.setPixelSize(px(24))
        p.setFont(ft)
        tiempo = "%d:%02d / %d:%02d" % (int(pos) // 60, int(pos) % 60, int(self._dur) // 60, int(self._dur) % 60)
        tw = p.fontMetrics().horizontalAdvance(tiempo)
        x0, x1 = r_pa.right() + px(24), W - m - tw - px(20)
        p.setBrush(QColor(255, 255, 255, 64))
        p.drawRoundedRect(QRectF(x0, cy - px(4), x1 - x0, px(8)), px(4), px(4))
        xa = x0 + (x1 - x0) * (pos / self._dur if self._dur else 0)
        p.setBrush(QColor("#FFFFFF" if isla else "#E2B04F"))
        p.drawRoundedRect(QRectF(x0, cy - px(4), xa - x0, px(8)), px(4), px(4))
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QPointF(xa, cy), px(11), px(11))
        p.setPen(QColor("#B9B3A9"))
        p.drawText(QRectF(x1 + px(20), cy - px(20), tw + px(4), px(40)), Qt.AlignVCenter | Qt.AlignLeft, tiempo)
        self._zonas["barra_zona"] = QRectF(0, cy - px(30), W, px(60))
        self._zonas["barra"] = QRectF(x0 - px(12), cy - px(24), x1 - x0 + px(24), px(48))   # (2-dic) donde se adelanta
        self._barra_x = (x0, x1)
        # el nombre y lo que trae
        fi = QFont(self.font())
        fi.setPixelSize(px(27))
        p.setFont(fi)
        p.setPen(QColor("#D9D4CA"))
        y_i = y_c - px(30) - px(36)
        p.drawText(QRectF(m, y_i - px(36) + dy, W - 2 * m, px(40)), Qt.AlignLeft | Qt.AlignVCenter, self._info)
        fn = QFont(self.font())
        fn.setPixelSize(px(88))
        fn.setWeight(QFont.ExtraBold)
        p.setFont(fn)
        p.setPen(QColor("#FFFFFF"))
        nombre = p.fontMetrics().elidedText(self._nombre, Qt.ElideRight, int(W - 2 * m))
        y_n = y_i - px(44)
        p.drawText(QRectF(m, y_n - px(96) + dy, W - 2 * m, px(104)), Qt.AlignLeft | Qt.AlignBottom, nombre)
        fe = QFont(self.font())
        fe.setPixelSize(px(22))
        fe.setWeight(QFont.Bold)
        fe.setLetterSpacing(QFont.AbsoluteSpacing, px(7))
        p.setFont(fe)
        p.setPen(QColor("#E2B04F"))
        if not isla:                                 # (en Isla sobra: se está viendo)
            p.drawText(QRectF(m, y_n - px(96) - px(34) + dy, W - 2 * m, px(30)), Qt.AlignLeft | Qt.AlignVCenter,
                       "PLANTILLA")
        p.setOpacity(1.0)


class VistaIntro(QWidget):
    """El ejemplo de una intro: las 8 fotos entrando con su ritmo (cortes en cuadros a 24 por segundo), el impacto y un
    momento del «video»; se repite. Con su efecto de sonido en cada vuelta si se puede."""
    FPS = 24.0
    PAUSA_S = 1.6                # lo que se queda la ultima imagen (el «video») antes de repetir

    def __init__(self, cortes, fotos, sfx=None, parent=None, zoom=False, estilo=None):
        super().__init__(parent)
        self.cortes = [max(1, int(c)) for c in cortes]
        self.sfx = sfx if sfx and os.path.isfile(sfx) else None
        self.zoom = zoom                             # (1.9.0) la intro «Zoom»: cada foto se aleja parejo
        self.estilo = estilo                         # (1.9.28) «destello» o «byn» (build_trailers._intro_comp)
        self.setMinimumSize(px(900), px(590))        # el cuadro 16:9 + la tira del ritmo y sus letras
        # (1.9.0, la persona: «la intro está fatal»; MEDIDO con sus fotos) leer las 9 fotos aqui congelaba la ventana
        # 0,55 s al abrir. Se leen en otro hilo (QImageReader suelta el candado de Python) y quedan guardadas: la
        # siguiente intro abre al instante. Mientras, el cuadro muestra un brillo que pasa.
        self._rutas = list(fotos)[:len(self.cortes) + 1]
        self._fotos, self._listo = [], False
        self._t0 = self._espera0 = time.monotonic()
        self._vuelta = -1
        if all(r in _FOTOS_INTRO for r in self._rutas):
            self._poner()
        else:
            import qt_kit
            faltan = [r for r in self._rutas if r not in _FOTOS_INTRO]
            qt_kit.correr_en_hilo(self, lambda: {r: _leer_foto(r) for r in faltan}, self._leidas)
        self._reloj = QTimer(self, interval=piezas.CUADRO_MS)
        self._reloj.timeout.connect(self._tic)
        self._reloj.start()

    def _leidas(self, res, _err):
        for r, img in (res or {}).items():
            _FOTOS_INTRO[r] = img
        while len(_FOTOS_INTRO) > 10:                # las 9 de la ultima intro (4-10 MB cada una)
            _FOTOS_INTRO.pop(next(iter(_FOTOS_INTRO)))
        try:
            self._poner()
        except RuntimeError:                         # el popup ya se cerro
            pass

    def _poner(self):
        self._fotos = [_FOTOS_INTRO[r] for r in self._rutas if _FOTOS_INTRO.get(r) is not None]
        if self.estilo == "byn":                     # las 8 de la intro en gris; la ultima (el «video») a color
            from PySide6.QtGui import QImage
            n = len(self.cortes)
            self._fotos = [img.convertToFormat(QImage.Format_Grayscale8) if i < n else img
                           for i, img in enumerate(self._fotos)]
        self._listo = True

    def _dur(self):
        return sum(self.cortes) / self.FPS + self.PAUSA_S

    def _tic(self):
        if not self.isVisible():
            return
        if not self._listo or not self.updatesEnabled():
            # (1.9.0) fotos cargando o el popup todavia entrando (su tarjeta va en foto, Popup._congelar): la vuelta no
            # empieza; asi la intro y su sonido arrancan JUNTOS desde la primera foto (antes sonaba con la imagen
            # quieta y al verse ya iba por la segunda o tercera foto)
            self._t0 = time.monotonic()
            self._vuelta = -1
            if self.updatesEnabled():
                self.update()
            return
        vuelta = int((time.monotonic() - self._t0) / self._dur())
        if vuelta != self._vuelta:
            self._vuelta = vuelta
            if self.sfx:
                sonar(self.sfx, 0.0, self._dur())
        self.update()

    def hideEvent(self, e):
        self._reloj.stop()
        callar()
        super().hideEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        # 16:9 centrado
        w = min(r.width(), r.height() * 16.0 / 9.0)
        cuadro = QRectF(r.center().x() - w / 2, r.center().y() - w * 9 / 32.0, w, w * 9 / 16.0)
        marco = QPainterPath()
        marco.addRoundedRect(cuadro, px(18), px(18))
        p.setClipPath(marco)
        p.fillRect(cuadro, QColor(4, 10, 12))
        t = (time.monotonic() - self._t0) % self._dur()
        f = t * self.FPS
        k, ini = 0, 0.0
        while k < len(self.cortes) and f >= ini + self.cortes[k]:
            ini += self.cortes[k]
            k += 1
        en_video = k >= len(self.cortes)
        isla = piezas.con_isla(self)                 # (25-dic) el estilo «Isla»: blanco donde iban el oro y el verde, y sin marco
        u = 0.0 if en_video else (f - ini) / float(self.cortes[k])        # avance dentro de esta foto
        n = len(self._fotos)
        if not self._listo:                          # (1.9.0) las fotos cargando: un brillo dorado que pasa
            a = ((time.monotonic() - self._espera0) % 1.3) / 1.3
            x = cuadro.left() - px(320) + a * (cuadro.width() + px(320))
            luz = QLinearGradient(x, 0, x + px(320), 0)
            luz.setColorAt(0.0, QColor(255, 255, 255, 0) if isla else QColor(226, 176, 79, 0))
            luz.setColorAt(0.5, QColor(255, 255, 255, 26) if isla else QColor(226, 176, 79, 46))
            luz.setColorAt(1.0, QColor(255, 255, 255, 0) if isla else QColor(226, 176, 79, 0))
            p.fillRect(cuadro, luz)
        elif n:
            pm = self._fotos[min(k, n - 1) if n > len(self.cortes) else k % n]
            base = max(cuadro.width() / pm.width(), cuadro.height() / pm.height())
            c = cuadro.center()

            def dibujar(z, alfa=1.0):
                tw, th = pm.width() * base * z, pm.height() * base * z
                p.setOpacity(alfa)
                p.drawImage(QRectF(c.x() - tw / 2, c.y() - th / 2, tw, th), pm, QRectF(pm.rect()))
            if self.estilo and not en_video:
                # (1.9.28) como build_trailers._tamano_intro: «destello» se aleja suave de 1,09; «byn» golpe de zoom
                i = f - ini
                if self.estilo == "destello":
                    z = 1.0 + 0.09 * (1.0 - min(1.0, (i + 1.0) / (self.cortes[k] + 3.0))) ** 3
                else:
                    z = 1.0 + 0.06 * (1.0 - min(1.0, i / 3.0)) ** 3 + 0.004 * i
                dibujar(z)
                p.setOpacity(1.0)
                borde = QRadialGradient(c, max(cuadro.width(), cuadro.height()) * 0.62)
                borde.setColorAt(0.55, QColor(0, 0, 0, 0))
                borde.setColorAt(1.0, QColor(0, 0, 0, 72))
                p.fillRect(cuadro, borde)
                if self.estilo == "destello":         # destello calido en el corte y la luz que cruza
                    d = (0.55, 0.22, 0.07)[int(i)] if i < 3 else 0.0
                    if d:
                        p.fillRect(cuadro, QColor(255, 219, 158, int(255 * d)))
                    cx = cuadro.left() + cuadro.width() * (-0.3 + 1.6 * f / float(sum(self.cortes)))
                    luz = QRadialGradient(QPointF(cx, cuadro.top() + cuadro.height() * 0.25), cuadro.width() * 0.3)
                    luz.setColorAt(0.0, QColor(255, 178, 90, 60))
                    luz.setColorAt(1.0, QColor(255, 178, 90, 0))
                    p.fillRect(cuadro, luz)
                else:                                  # golpe de luz blanca en cada corte
                    d = (0.35, 0.12)[int(i)] if i < 2 else 0.0
                    if d:
                        p.fillRect(cuadro, QColor(255, 255, 255, int(255 * d)))
            elif self.zoom and not en_video:
                # (1.9.0, la «Continuo» que eligio la persona) como en el armado (build_trailers._zoom_rapido): de
                # 1 + 0,045 x sus cuadros a su encuadre, parejo; una estela corta (obturador de 180°: medio cuadro de
                # movimiento) y la viñeta fija
                vel = 0.045                                   # = build_trailers.ZOOM_INTRO_VEL
                z0 = 1.0 + vel * self.cortes[k]
                z = z0 + (1.0 - z0) * u
                dibujar(z)
                p.setRenderHint(QPainter.SmoothPixmapTransform, False)
                for j, alfa in ((1, 0.28), (2, 0.16)):
                    dibujar(z + vel * 0.25 * j, alfa)
                p.setRenderHint(QPainter.SmoothPixmapTransform, True)
                p.setOpacity(1.0)
                borde = QRadialGradient(c, max(cuadro.width(), cuadro.height()) * 0.62)
                borde.setColorAt(0.55, QColor(0, 0, 0, 0))
                borde.setColorAt(1.0, QColor(0, 0, 0, 64))     # = ZOOM_INTRO_BORDES (0,25)
                p.fillRect(cuadro, borde)
            else:
                dibujar(1.06 - 0.06 * u if not en_video else
                        1.0 + 0.03 * min(1.0, (f - ini) / (self.PAUSA_S * self.FPS)))
            p.setOpacity(1.0)
        else:
            p.fillRect(cuadro, QColor.fromHsv((k * 37) % 360, 120, 110))
        if self._listo and not self.zoom and not self.estilo and not en_video and u < 0.35:  # el destello de cada corte (el zoom: seco)
            p.fillRect(cuadro, QColor(255, 255, 255, int(150 * (1.0 - u / 0.35))))
        if self._listo and en_video and (f - ini) < 5:                   # el impacto: donde entra la musica
            p.fillRect(cuadro, QColor(255, 255, 255, int(220 * (1.0 - (f - ini) / 5.0))))
        p.setClipping(False)
        p.setPen(QPen(QColor(217, 177, 92, 200), max(1.0, px(3))))
        p.setBrush(Qt.NoBrush)
        if not isla:
            p.drawRoundedRect(cuadro, px(18), px(18))
        # la tira del ritmo: una marca por foto, del ancho de lo que dura
        total = float(sum(self.cortes))
        x, y, alto = cuadro.left(), cuadro.bottom() + px(18), px(16)
        if y + alto <= r.bottom():
            for i, c in enumerate(self.cortes):
                ancho = cuadro.width() * 0.72 * c / total
                activo = (i == k) and not en_video
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#FFFFFF" if isla else "#22C47E") if activo else QColor(255, 255, 255, 60 if i < k or en_video else 28))
                p.drawRoundedRect(QRectF(x, y, max(2.0, ancho - px(6)), alto), alto / 2, alto / 2)
                x += ancho
            p.setBrush((QColor("#FFFFFF") if en_video else QColor(255, 255, 255, 28)) if isla else
                       QColor("#E2B04F") if en_video else QColor(226, 176, 79, 70))
            p.drawRoundedRect(QRectF(x, y, cuadro.right() - x, alto), alto / 2, alto / 2)
            f2 = QFont(self.font())
            f2.setPixelSize(max(9, px(24)))
            p.setFont(f2)
            p.setPen(QColor("#9DB0B6"))
            p.drawText(QRectF(cuadro.left(), y + alto + px(6), cuadro.width(), px(36)), Qt.AlignLeft | Qt.AlignVCenter,
                       "8 fotos")
            p.drawText(QRectF(cuadro.left(), y + alto + px(6), cuadro.width(), px(36)), Qt.AlignRight | Qt.AlignVCenter,
                       "arranca el video")

    def sizeHint(self):
        return QSize(px(1000), px(640))


class VistaMasIntros(QWidget):
    """(9-dic, la persona: «en la página de Horizontal abajo deja un icono de ver más y metes estas intros, y la que
    seleccione le aplicas la intro») Las intros de fotos «de composición» (armado/intro_fotos.py): arriba el ejemplo
    de la marcada, en video con su sonido (se repite); abajo las 10 en miniatura. Clic = marcar y ver; `clave` es la
    marcada al cerrar. estilos: [(clave, nombre, texto, video o None, miniatura o None)].
    El video lo decodifica ffmpeg en su hilo (animacion.Pelicula); la ventana solo pinta mientras algo se mueve."""
    COLS = 5

    def __init__(self, estilos, elegida=None, parent=None, en_uso=None, sin_video=None):
        super().__init__(parent)
        from PySide6.QtGui import QImage
        self._est = list(estilos)
        self._sin_video = dict(sin_video or {})      # {clave: lo que dice la que no lleva ejemplo a propósito}
        self.COLS = 7 if len(self._est) > 12 else 6 if len(self._est) > 10 else 5
        self._en_uso = en_uso or elegida
        self._n = next((i for i, e in enumerate(self._est) if e[0] == elegida), 0)
        self.clave = self._est[self._n][0] if self._est else None
        self._minis = [QImage(e[4]) if e[4] else QImage() for e in self._est]
        self._img, self._encima, self._arranco = None, -1, False
        self._t_entra = self._t_marca = time.monotonic()
        self.setMouseTracking(True)
        self.setMinimumSize(px(1000), px(600))       # (lo de siempre, en sizeHint: si no cabe de alto, se achica el ejemplo)
        import animacion
        self._peli = animacion.Pelicula(self._cuadro, self._fin, self)
        self._reloj = QTimer(self, interval=piezas.CUADRO_MS)
        self._reloj.timeout.connect(self._tic)
        self._reloj.start()
        self._otra = QTimer(self, singleShot=True, interval=800)      # el ejemplo se repite, imagen y sonido juntos
        self._otra.timeout.connect(self._tocar)

    # ---- donde va cada cosa
    def _medidas(self):
        """Lo que separa las miniaturas, la orilla, sus filas y su ancho."""
        sep, lado = px(12), px(6)                    # (22-dic, VISTO) la marcada crece: en la orilla salía cortada
        return sep, lado, max(1, -(-len(self._est) // self.COLS)), \
            (self.width() - 2 * lado - sep * (self.COLS - 1)) / float(self.COLS)

    def _caja(self):
        # (23-dic, VISTO con la ventana maximizada: el popup no cabía de alto y los botones quedaban encima de la última
        # fila) el ejemplo cede: ocupa lo que dejan las miniaturas y sus textos
        sep, lado, filas, w_mini = self._medidas()
        queda = self.height() - px(84) - filas * w_mini * 9.0 / 16.0 - (filas - 1) * sep - lado
        w = max(px(400), min(self.width(), px(720), queda * 16.0 / 9.0))
        return QRectF((self.width() - w) / 2.0, 0, w, w * 9.0 / 16.0)

    def _mini(self, i):
        sep, lado, filas, w = self._medidas()
        arriba = self._caja().bottom() + px(84)
        h = min(w * 9.0 / 16.0, (self.height() - lado - arriba - sep * (filas - 1)) / float(filas))
        en_fila = min(self.COLS, len(self._est) - (i // self.COLS) * self.COLS)     # la última fila, centrada
        corre = lado + (self.COLS - en_fila) * (w + sep) / 2.0
        return QRectF(corre + (i % self.COLS) * (w + sep), arriba + (i // self.COLS) * (h + sep), w, h)

    def _cual(self, pos):
        return next((i for i in range(len(self._est)) if self._mini(i).contains(QPointF(pos))), -1)

    # ---- el ejemplo
    def _tocar(self):
        if not self._est or not self.isVisible():
            return
        video = self._est[self._n][3]
        c, dpr = self._caja(), self.devicePixelRatioF()
        if video and self._peli.reproducir(video, c.width() * dpr, c.height() * dpr, fps=24, bucle=False):
            sonar(video, 0.0, 12.0)

    def _fin(self):
        self._otra.start()

    def _cuadro(self, img, _datos):
        self._img = img
        self.update()

    def _tic(self):
        # arranca cuando el popup ya entro (su tarjeta va en foto mientras entra: Popup._congelar)
        if not self.isVisible() or not self.updatesEnabled():
            return
        ahora = time.monotonic()
        if not self._arranco:
            self._arranco, self._t_entra, self._t_marca = True, ahora, ahora
            self._tocar()
        if ahora - self._t_entra < 1.0 or ahora - self._t_marca < 0.4 or self._img is None:
            self.update()                            # solo mientras entra, cambia la marcada o carga el video

    def marcar(self, i):
        if not (0 <= i < len(self._est)) or i == self._n:
            return
        self._n, self.clave = i, self._est[i][0]
        self._t_marca = time.monotonic()
        self._img = None
        self._otra.stop()
        callar()
        self._tocar()
        self.update()

    def mouseMoveEvent(self, e):
        i = self._cual(e.position())
        if i != self._encima:
            self._encima = i
            self.setCursor(Qt.PointingHandCursor if i >= 0 else Qt.ArrowCursor)
            self.update()

    def leaveEvent(self, e):
        self._encima = -1
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        i = self._cual(e.position())
        if i >= 0:
            self.marcar(i)

    def keyPressEvent(self, e):
        paso = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_Up: -self.COLS, Qt.Key_Down: self.COLS}.get(e.key())
        if paso is None:
            return super().keyPressEvent(e)
        self.marcar(max(0, min(len(self._est) - 1, self._n + paso)))

    def hideEvent(self, e):
        self._reloj.stop()
        self._otra.stop()
        self._peli.detener()
        callar()
        super().hideEvent(e)

    def paintEvent(self, _):
        if not self._est:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        ahora = time.monotonic()
        suave = lambda x: 1 - (1 - max(0.0, min(1.0, x))) ** 3   # noqa: E731
        cambio = suave((ahora - self._t_marca) / 0.30)
        clave, nombre, texto, video, _m = self._est[self._n]
        # el ejemplo
        caja = self._caja()
        marco = QPainterPath()
        marco.addRoundedRect(caja, px(18), px(18))
        p.save()
        p.setClipPath(marco)
        p.fillRect(caja, QColor("#0B0F12"))
        if self._img is not None:
            p.drawImage(caja, self._img)
        elif not self._minis[self._n].isNull():      # mientras arranca (o sin video): su miniatura, apagada
            p.setOpacity(0.55)
            p.drawImage(caja, self._minis[self._n])
            p.setOpacity(1.0)
        if not video:
            p.fillRect(caja, QColor(0, 0, 0, 120))
            f = QFont(self.font())
            f.setPixelSize(px(24))
            p.setFont(f)
            p.setPen(QColor("#D5DDE0"))
            p.drawText(caja, Qt.AlignCenter, self._sin_video.get(clave) or "El ejemplo en video no está instalado")
        p.restore()
        # su nombre y de que va (entran al cambiar)
        y = caja.bottom() + px(10) + (1 - cambio) * px(8)
        p.setOpacity(cambio)
        f = QFont(self.font())
        f.setPixelSize(px(30))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor("#F4F6F7"))
        p.drawText(QRectF(0, y, self.width(), px(36)), Qt.AlignHCenter | Qt.AlignVCenter, nombre)
        p.setOpacity(1.0)                                       # (24-dic: «menos texto») de qué va se ve arriba, moviéndose
        # las 10
        f = QFont(self.font())
        f.setPixelSize(px(17 if self.COLS == 7 else 20))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        letra = QFontMetricsF(f)
        for i, e in enumerate(self._est):
            a = suave((ahora - self._t_entra - i * 0.04) / 0.32)
            if a <= 0:
                continue
            r = self._mini(i).translated(0, (1 - a) * px(12))
            marcada, encima = i == self._n, i == self._encima
            if marcada:                              # la marcada crece un poco
                d = px(4) * cambio
                r = r.adjusted(-d, -d * 9 / 16.0, d, d * 9 / 16.0)
            p.save()
            p.setOpacity(a)
            ruta = QPainterPath()
            ruta.addRoundedRect(r, px(12), px(12))
            p.setClipPath(ruta)
            p.fillRect(r, QColor("#151B1F"))
            if not self._minis[i].isNull():
                p.setOpacity(a * (1.0 if marcada or encima else 0.72))
                p.drawImage(r, self._minis[i])
                p.setOpacity(a)
            g = QLinearGradient(0, r.bottom() - px(52), 0, r.bottom())
            g.setColorAt(0, QColor(0, 0, 0, 0))
            g.setColorAt(1, QColor(0, 0, 0, 200))
            p.fillRect(QRectF(r.left(), r.bottom() - px(52), r.width(), px(52)), g)
            p.setPen(QColor("#FFFFFF" if marcada or encima else "#C9D2D5"))
            orilla = px(9 if self.COLS == 7 else 12)
            p.drawText(QRectF(r.left() + orilla, r.bottom() - px(36), r.width() - 2 * orilla, px(30)),
                       Qt.AlignLeft | Qt.AlignVCenter,
                       letra.elidedText(e[1], Qt.ElideRight, r.width() - 2 * orilla))
            if e[0] == self._en_uso:                 # la que está elegida hoy
                et = QRectF(r.left() + px(8), r.top() + px(8), px(74), px(26))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#FFFFFF" if piezas.con_isla(self) else "#E2B04F"))
                p.drawRoundedRect(et, px(13), px(13))
                fe = QFont(f)
                fe.setPixelSize(px(15))
                p.setFont(fe)
                p.setPen(QColor("#0B0F10"))
                p.drawText(et, Qt.AlignCenter, "En uso")
                p.setFont(f)
            p.setClipping(False)
            if marcada or encima:
                borde = QColor("#F4F6F7") if marcada else QColor(255, 255, 255, 110)
                if marcada:
                    borde.setAlphaF(0.35 + 0.65 * cambio)
                p.setPen(QPen(borde, px(4) if marcada else px(2)))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r.adjusted(1, 1, -1, -1), px(12), px(12))
            p.restore()

    def sizeHint(self):
        return QSize(px(1000), px(670 if self.COLS == 7 else 730))      # (22-dic) con 7 por fila son más bajas

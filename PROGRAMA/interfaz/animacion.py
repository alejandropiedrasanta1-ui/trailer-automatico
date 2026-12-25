# -*- coding: utf-8 -*-
"""
animacion.py - (1.6.0) Lo que se mueve en la ventana.

  Pelicula(al_cuadro, al_terminar)  un video de recursos/animaciones (Higgsfield) cuadro a cuadro, en bucle o una vez.
        ffmpeg lo decodifica Y LO ESCALA en su propio proceso y lo pasa por un tubo a un hilo; el hilo deja el ultimo
        cuadro listo (QImage) y avisa a la ventana (nunca se juntan cuadros: si la ventana va atrasada, salta). Los
        videos con la mascara abajo (alfa=True: color arriba, alfa abajo) salen con transparencia. En pausa (pagina
        oculta, ventana minimizada) ffmpeg queda quieto: 0 % de CPU; con la ventana atras, a media velocidad.
  Fundido(pagina)  al cambiar de pestaña la pagina de antes se desvanece (y se aleja un poco) sobre la nueva.
  brillo_al_pasar(boton)  un borde de luz que aparece suave al pasar el raton (sin tocar el estilo del boton).
  aparecer(widget)        aparece desvaneciendose; contar(etiqueta, n): el numero sube contando.
  ruta(nombre)     el video en recursos/animaciones, o None (sin el, cada pieza usa su imagen quieta).
  Los videos se hacen con herramientas/preparar_animaciones.py (Higgsfield / Kling 3.0, sobre negro puro).

Nada de esto corre antes de que se vea la ventana (regla de arranque): las piezas lo arrancan un rato despues.
"""
import atexit
import os
import shutil
import subprocess
import threading
import time
import weakref

from PySide6.QtCore import QObject, Qt, Signal, Slot, QVariantAnimation, QEasingCurve, QPoint, QPointF, QRectF, QEvent, QTimer
from PySide6.QtGui import QImage, QPainter, QColor, QPen, QLinearGradient, QRegion
from PySide6.QtWidgets import QWidget

import rutas

CARPETA = os.path.join(rutas.RECURSOS, "animaciones")
_VIVAS = set()


def ruta(nombre):
    r = os.path.join(CARPETA, nombre)
    return r if os.path.isfile(r) else None


_CERRANDO = False
_EXE = {}                                  # (1.8.9) la ruta de ffmpeg, buscada una vez


@atexit.register
def _cerrar_todas():
    global _CERRANDO
    _CERRANDO = True                    # los hilos ya no avisan a una ventana que se esta destruyendo
    for p in list(_VIVAS):
        try:
            p.kill()
        except Exception:
            pass


def _abrir(cmd):
    """ffmpeg con su salida por un tubo -> (proceso, archivo para leer) o None. En Windows el tubo es de 4 MB: con el
    de siempre (4 KB) cada cuadro del cielo eran miles de lecturas (la mitad de la CPU del lector, medido)."""
    if rutas.ES_WIN:
        try:
            import _winapi
            import msvcrt
            leer, escribir = _winapi.CreatePipe(None, 4 << 20)
            try:
                fd = msvcrt.open_osfhandle(escribir, 0)
            except Exception:
                _winapi.CloseHandle(escribir)
                _winapi.CloseHandle(leer)
                raise
            try:
                p = subprocess.Popen(cmd, stdout=fd, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                     creationflags=rutas.SIN_VENTANA)
            except Exception:
                _winapi.CloseHandle(leer)
                raise
            finally:
                os.close(fd)                              # nuestra punta de escritura: sin ella llega el fin
            return p, open(msvcrt.open_osfhandle(leer, 0), "rb", buffering=0)
        except Exception:
            pass
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                             bufsize=0, creationflags=rutas.SIN_VENTANA)
        return p, p.stdout
    except Exception:
        return None


def _leer(tubo, buf, n):
    """Llena buf con un cuadro entero; False al terminar el video (o si se corto)."""
    mv = memoryview(buf)
    hecho = 0
    try:
        while hecho < n:
            m = tubo.readinto(mv[hecho:])
            if not m:
                return False
            hecho += m
    except (OSError, ValueError):
        return False
    return True


_PELIS = weakref.WeakSet()


def detener_todas():
    """(1.6.0) Al cerrar la ventana: para cada video (ffmpeg fuera) antes de que se destruyan sus piezas."""
    global _CERRANDO
    _CERRANDO = True
    for peli in list(_PELIS):
        try:
            peli.detener()
        except RuntimeError:
            pass
    _cerrar_todas()


def _avisar(senal, *args):
    """Emite desde el hilo; False si la ventana ya se destruyo (al cerrar: «Signal source has been deleted»)."""
    if _CERRANDO:
        return False
    try:
        senal.emit(*args)
        return True
    except RuntimeError:
        return False


class Pelicula(QObject):
    _nuevo = Signal()
    _acabo = Signal(int)

    def __init__(self, al_cuadro, al_terminar=None, parent=None):
        super().__init__(parent)
        self._al_cuadro, self._al_terminar = al_cuadro, al_terminar
        self._gen = 0
        self._candado = threading.Lock()
        self._ultimo = None                     # (gen, QImage, bytes): los bytes mantienen viva la memoria del QImage
        self._avisado = False
        self._corre = threading.Event()
        self._corre.set()
        self._factor = 1.0                      # 0,5 con la ventana en segundo plano: a media velocidad, media CPU
        self.saltar_cuadros = False             # (30-nov) True: con fps < 23, ffmpeg entrega menos cuadros (liviano)
        self._proc = None
        self.ruta = None
        self.tam = (0, 0)
        self._nuevo.connect(self._tomar, Qt.QueuedConnection)
        self._acabo.connect(self._fin, Qt.QueuedConnection)
        _PELIS.add(self)

    # ---- desde la ventana
    def reproducir(self, ruta, ancho, alto, fps=24.0, bucle=True, alfa=False, desde=0.0):
        """True si arranco (hace falta ffmpeg y el video). desde: (2-dic) el segundo donde empieza (adelantar en la
        vista de una plantilla); al dar la vuelta, el bucle sigue desde el principio."""
        self.detener()
        if "ffmpeg" not in _EXE:                 # (1.8.9) buscarlo en el PATH tardaba en cada video (al estirar la ventana)
            _EXE["ffmpeg"] = shutil.which("ffmpeg")
        exe = _EXE["ffmpeg"]
        ancho, alto = int(ancho) // 2 * 2, int(alto) // 2 * 2      # pares: el escalador de yuv420 los pide
        if not exe or not ruta or not os.path.isfile(ruta) or ancho < 16 or alto < 16:
            return False
        self.ruta, self.tam = ruta, (ancho, alto)
        gen = self._gen
        threading.Thread(target=self._correr, args=(gen, exe, ruta, ancho, alto, float(fps), bucle, alfa,
                                                    max(0.0, float(desde or 0.0))),
                         daemon=True, name="pelicula").start()
        return True

    def pausar(self, si):
        if si:
            self._corre.clear()
        else:
            self._corre.set()

    def lento(self, si):
        # (1.9.37, la persona: «no importa si no estoy viendo el programa, las animaciones deben correr sin trabones»)
        # ya no se frena con la ventana sin el foco (iba a media velocidad: se veia a tirones); TRAILER_FRENAR_REPOSO=1
        # lo trae de vuelta
        self._factor = 0.5 if si and os.environ.get("TRAILER_FRENAR_REPOSO") == "1" else 1.0

    def en_pausa(self):
        return not self._corre.is_set()

    def detener(self):
        with self._candado:
            self._gen += 1
            p, self._proc = self._proc, None
            self._ultimo = None
        self.ruta = None
        if p is not None:
            _VIVAS.discard(p)
            try:
                p.kill()
            except Exception:
                pass

    # ---- en el hilo de la ventana
    @Slot()
    def _tomar(self):
        with self._candado:
            u, self._ultimo, self._avisado = self._ultimo, None, False
        if u is not None and u[0] == self._gen:
            self._al_cuadro(u[1], u[2])

    @Slot(int)
    def _fin(self, gen):
        if gen == self._gen and self._al_terminar is not None:
            self.ruta = None
            self._al_terminar()

    # ---- en su hilo
    def _correr(self, gen, exe, ruta, w, h, fps, bucle, alfa, desde=0.0):
        if alfa:        # color arriba y mascara abajo: se escalan juntos y se unen (Qt premultiplica al pintar)
            # (1.9.37, la persona: «las animaciones deben correr sin trabones») el cuadro sale YA premultiplicado
            # (premultiply): con ARGB32 a secas Qt lo convertia en CADA pintada del astrolabio (24 veces por segundo)
            vf = ("[0:v]scale=%d:%d:flags=bilinear,split[a][b];[a]crop=%d:%d:0:0[c];[b]crop=%d:%d:0:%d[m];"
                  "[c][m]alphamerge,premultiply=inplace=1,format=bgra[o]" % (w, 2 * h, w, h, w, h, h))
            fmt = QImage.Format_ARGB32_Premultiplied
        else:           # opaco, cubriendo el tamaño pedido (se recorta lo que sobra)
            vf = ("[0:v]scale=%d:%d:force_original_aspect_ratio=increase:flags=bilinear,crop=%d:%d,format=bgra[o]"
                  % (w, h, w, h))
            fmt = QImage.Format_RGB32
        if self.saltar_cuadros and fps < 23:
            # (30-nov) modo liviano (lo pide el astrolabio): ffmpeg entrega menos cuadros y el ritmo sigue siendo el del
            # video. Solo a pedido: un video leido a proposito mas lento (fps bajo = camara lenta) no se toca
            vf = vf.replace("[0:v]", "[0:v]fps=%g," % fps, 1)
        # (1.9.37) la tarjeta decodifica (-hwaccel auto; si no puede, ffmpeg sigue con el procesador): MEDIDO en el
        # astrolabio, 1,05 -> 0,56 s de procesador por cada 5 s de video
        cmd = [exe, "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "1", "-hwaccel", "auto"]
        if bucle:
            cmd += ["-stream_loop", "-1"]
        if desde > 0.05:
            cmd += ["-ss", "%.2f" % desde]
        cmd += ["-i", ruta, "-an", "-filter_complex", vf, "-map", "[o]", "-f", "rawvideo", "-pix_fmt", "bgra",
                "pipe:1"]
        n = w * h * 4
        abierto = _abrir(cmd)
        if abierto is None:
            return
        p, tubo = abierto
        with self._candado:
            if gen != self._gen:
                p.kill()
                tubo.close()
                return
            self._proc = p
        _VIVAS.add(p)
        # memoria reusada (un cuadro nuevo no pide memoria nueva): ~200 ms de cuadros, para que el que se esta
        # pintando no se sobrescriba aunque la ventana se demore
        anillo = [bytearray(n) for _ in range(max(3, int(fps * 0.2) + 2))]
        k = 0
        siguiente = time.perf_counter()
        terminado = False
        try:
            while gen == self._gen:
                if not self._corre.is_set():
                    while not self._corre.wait(0.25):
                        if gen != self._gen:
                            return
                    siguiente = time.perf_counter()
                buf = anillo[k % len(anillo)]
                k += 1
                if not _leer(tubo, buf, n):
                    terminado = True
                    break
                img = QImage(buf, w, h, w * 4, fmt)
                with self._candado:
                    if gen != self._gen:
                        break
                    self._ultimo = (gen, img, buf)
                    avisar, self._avisado = not self._avisado, True
                if avisar and not _avisar(self._nuevo):
                    break
                siguiente += 1.0 / max(1.0, fps * self._factor)
                espera = siguiente - time.perf_counter()
                if espera > 0:
                    time.sleep(espera)
                elif espera < -0.3:                 # se atraso mucho (ventana ocupada): sigue sin correr
                    siguiente = time.perf_counter()
        except Exception:
            pass
        finally:
            _VIVAS.discard(p)
            try:
                p.kill()
            except Exception:
                pass
            try:
                tubo.close()
            except Exception:
                pass
            if terminado and gen == self._gen and not _CERRANDO:
                _avisar(self._acabo, gen)


class _Brillo(QWidget):
    """El brillo al pasar el raton: un borde de luz y un reflejo arriba que aparecen y se van suaves (220 ms)."""

    def __init__(self, boton, color, radio):
        super().__init__(boton)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._color, self._radio, self._v = QColor(color), radio, 0.0
        self._anim = QVariantAnimation(self, duration=220)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._paso)
        boton.installEventFilter(self)
        self.resize(boton.size())
        self.hide()

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Enter and obj.isEnabled():
            self._ir(1.0)
        elif t in (QEvent.Leave, QEvent.Hide, QEvent.EnabledChange):
            self._ir(0.0)
        elif t == QEvent.Resize:
            self.resize(obj.size())
        return False

    def _ir(self, meta):
        if abs(meta - self._v) < 0.01:
            return
        self._anim.stop()
        self._anim.setStartValue(self._v)
        self._anim.setEndValue(meta)
        self._anim.start()
        self.show()
        self.raise_()

    def _paso(self, v):
        self._v = float(v)
        if self._v <= 0.01:
            self.hide()
        self.update()

    def paintEvent(self, _):
        # (18-nov, captura de la persona: dos botones con el filo dorado a la vez) si el raton ya no esta encima y no
        # llego el aviso de salida (pasa al abrir un popup o al mover rapido), el brillo se apaga solo
        padre = self.parentWidget()
        if padre is not None and not padre.underMouse() and self._anim.state() != QVariantAnimation.Running \
                and self._v > 0.01:
            QTimer.singleShot(0, lambda: self._ir(0.0))
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        rad = min(r.height() / 2.0, self._radio if self._radio is not None else r.height() / 2.0)
        abierto = getattr(self, "abierto", "")   # (19-nov) en la barra del Inicio: el lado pegado al vecino, sin esquina
        if abierto:
            p.setClipRect(QRectF(self.rect()))
            r = r.adjusted(-rad - 2 if abierto in ("izq", "ambos") else 0, 0,
                           rad + 2 if abierto in ("der", "ambos") else 0, 0)
        c = QColor(self._color)
        c.setAlpha(int(210 * self._v))
        p.setPen(QPen(c, 1.6))
        luz = QLinearGradient(r.topLeft(), r.bottomLeft())
        luz.setColorAt(0.0, QColor(255, 255, 255, int(34 * self._v)))
        luz.setColorAt(0.6, QColor(255, 255, 255, 0))
        p.setBrush(luz)
        p.drawRoundedRect(r, rad, rad)


def brillo_al_pasar(boton, color="#E2B04F", radio=None, abierto=""):
    """(1.6.0) Que un boton brille suave al pasar el raton (sin tocar su estilo). abierto: "izq", "der" o "ambos",
    los lados que siguen en el boton vecino (las partes de una barra): por ahi el brillo no cierra ni redondea."""
    if getattr(boton, "_brillo", None) is None:
        boton._brillo = _Brillo(boton, color, radio)
    boton._brillo._radio = radio                 # (si la ventana cambio de escala, el radio del estilo tambien)
    boton._brillo.abierto = abierto
    return boton._brillo


def aparecer(widget, ms=380):
    """(1.6.0) El widget aparece desvaneciendose (y sin efecto despues: no queda pintando de mas)."""
    from PySide6.QtWidgets import QGraphicsOpacityEffect
    if widget.graphicsEffect() is not None:          # ya tiene uno (una sombra): no se le quita
        return None
    ef = QGraphicsOpacityEffect(widget)
    ef.setOpacity(0.0)
    widget.setGraphicsEffect(ef)
    anim = QVariantAnimation(widget, startValue=0.0, endValue=1.0, duration=ms)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.valueChanged.connect(lambda v: ef.setOpacity(float(v)))

    def fin():
        if widget.graphicsEffect() is ef:
            widget.setGraphicsEffect(None)
    anim.finished.connect(fin)
    anim.start(QVariantAnimation.DeleteWhenStopped)
    return anim


def contar(etiqueta, hasta, formato="{}", ms=700):
    """(1.6.0) Un numero que sube contando hasta su valor (las tarjetas de Material)."""
    try:
        desde = int(getattr(etiqueta, "_cuenta", 0))
    except (TypeError, ValueError):
        desde = 0
    hasta = int(hasta)
    etiqueta._cuenta = hasta
    viejo = getattr(etiqueta, "_anim_cuenta", None)
    if viejo is not None:
        viejo.stop()
    if desde == hasta or not etiqueta.isVisible():
        etiqueta.setText(formato.format(hasta))
        return
    anim = QVariantAnimation(etiqueta, startValue=float(desde), endValue=float(hasta), duration=ms)
    anim.setEasingCurve(QEasingCurve.OutCubic)
    anim.valueChanged.connect(lambda v: etiqueta.setText(formato.format(int(round(float(v))))))
    etiqueta._anim_cuenta = anim
    anim.start()


def _tramo(t, a, b):
    return max(0.0, min(1.0, (t - a) / float(b - a)))


class Llegada(QObject):
    """(24-dic, mejora 2930) Las piezas de una página de widgets entran una tras otra: cada una aparece y sube a su sitio en su
    tramo (desde, dura), con UN solo reloj. Las que se pintan solas (piezas.Titulo, Adorno, Sala, Astrolabio) llevan `_llega`
    y se aclaran ellas mismas (piezas.llegando); las de Qt (una etiqueta, un botón) usan un efecto, que en una pieza chica no
    cuesta. preparar() las esconde ya; empezar() las hace entrar. Nunca se queda una a medias (`_seguro`)."""

    def __init__(self, padre):
        super().__init__(padre)
        self._piezas, self._total = [], 1.0
        self._anim = QVariantAnimation(self, startValue=0.0, endValue=1.0)
        self._anim.valueChanged.connect(self._paso)
        self._anim.finished.connect(self.fin)
        self._seguro = QTimer(self, singleShot=True, interval=1200)
        self._seguro.timeout.connect(self.fin)

    def preparar(self, piezas):
        """piezas = [(widget, desde ms, dura ms)]"""
        self.fin()
        self._piezas = [(w, float(d), float(m)) for w, d, m in piezas if w is not None and not w.isHidden()]
        for w, _, _ in self._piezas:
            if hasattr(w, "ya"):                     # un título a medio cambiar de texto: ya con el suyo
                w.ya()
        self._total = max([d + m for _, d, m in self._piezas] or [1.0])
        for w, _, _ in self._piezas:
            self._poner(w, 0.0)
        if self._piezas:
            self._seguro.start()

    def empezar(self):
        if self._piezas and self._anim.state() != QVariantAnimation.State.Running:
            self._anim.setDuration(int(self._total))
            self._anim.start()

    def _paso(self, v):
        t = float(v) * self._total
        for w, d, m in self._piezas:
            self._poner(w, _tramo(t, d, d + m))

    def _poner(self, w, k):
        try:
            # lo que aún no se ve no recibe clics (24-dic, VISTO por un revisor: el segundo clic de un doble clic en «Volver al
            # inicio» caía en «Abrir videos terminados», todavía invisible, y abría la carpeta)
            w.setAttribute(Qt.WA_TransparentForMouseEvents, k < 0.5)
            if hasattr(w, "_llega"):
                if w._llega != k:
                    w._llega = k
                    w.update()
                return
            ef = w.graphicsEffect()
            if ef is None and k < 1.0:
                from PySide6.QtWidgets import QGraphicsOpacityEffect
                ef = QGraphicsOpacityEffect(w)
                ef._llegada = True
                w.setGraphicsEffect(ef)
            if ef is None or not getattr(ef, "_llegada", False):     # (ya tenía el suyo: no se le quita)
                return
            if k >= 1.0:
                w.setGraphicsEffect(None)
            else:
                ef.setOpacity(1.0 - (1.0 - k) ** 3)
        except RuntimeError:                         # la pieza ya no existe
            pass

    def fin(self):
        """Todas en su sitio, ya."""
        self._seguro.stop()
        piezas, self._piezas = self._piezas, []
        self._anim.stop()
        for w, _, _ in piezas:
            self._poner(w, 1.0)


class Fundido(QWidget):
    """Encima de las paginas: la de antes (una foto) se desvanece y se aleja un poco mientras la nueva ya esta.
    (24-dic, mejoras 2930 y 2933) irse(): la de antes se va hacia un lado en 0,1 s, ANTES de que se vea la nueva (nunca las dos
    encimadas); y si una pieza cambia de sitio y de tamaño (el astrolabio al pasar a la sala), viaja de uno a otro."""

    def __init__(self, sobre, ventana=None, encima=()):
        """sobre: las páginas (ahí caen la foto y el viaje). ventana (24-dic): donde se pinta de verdad, para que nada se corte en
        el borde de la página (al crecer, el menú le cortaba la punta al astrolabio; la barra se iba sin su curva de abajo).
        encima: lo que sigue por delante (el menú)."""
        super().__init__(ventana or sobre)
        self._sobre, self._encima = sobre, tuple(x for x in encima if x is not None)
        for x in self._encima:                       # (una vez, al armar la ventana: lo que salga después va por delante)
            x.raise_()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()
        self._pm, self._v, self._espera = None, 0.0, False
        self._anim = QVariantAnimation(self, startValue=1.0, endValue=0.0, duration=280)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._paso)
        self._anim.finished.connect(self._listo)
        self._ida = None                             # (2930) lo de irse(): None = el fundido de siempre
        self._reloj_ida = QVariantAnimation(self, startValue=0.0, endValue=1.0)
        self._reloj_ida.valueChanged.connect(self._paso_ida)
        self._reloj_ida.finished.connect(self._listo)

    def _o(self):
        """Dónde empiezan las páginas dentro de esta pieza."""
        p = self.parentWidget()
        return QPoint(0, 0) if self._sobre is p else self._sobre.mapTo(p, QPoint(0, 0))

    def _ponerse(self):
        self.setGeometry(self.parentWidget().rect())
        if self._encima:
            self.stackUnder(self._encima[0])
        else:
            self.raise_()
        self.show()

    def irse(self, pm, ms=100, dx=0, dy=0, viaje=None, al_empezar=None, zona=None, corre=None):
        """(24-dic) La foto `pm` se va hacia (dx, dy) en `ms`. viaje = (pieza, QRectF de antes, QRectF de ahora, ms): la pieza
        (con `pintar(p)` y `_viaja`) va de un rectángulo a otro; con un quinto dato (desde, hasta) además se deshace entre esos
        ms (mejora 2935: se atraviesa, y arranca sin espera). al_empezar: se llama con el primer cuadro ya pintado (ahí
        entra lo nuevo: animacion.Llegada). zona = QRegion donde hay algo en la foto (sin ella, toda): solo eso, y por donde
        pasa al irse, se repinta (MEDIDO: repintar la ventana entera en cada cuadro del viaje lo dejaba en 30 por segundo).
        corre = QPoint que las páginas se movieron desde la foto (se fue un aviso fijo de arriba): se pinta donde estaba."""
        self._cortar()
        if (pm is None or pm.isNull()) and viaje is None:
            self._pm, self._v = None, 0.0             # (lo que aún se iba se apaga: si no, reaparecía 0,25 s después)
            self.hide()
            if al_empezar is not None:
                al_empezar()
            return
        self._pm = pm if pm is not None and not pm.isNull() else None
        pasa, corre = QRegion(), corre or QPoint(0, 0)
        for r in (zona if zona is not None else QRegion(self._sobre.rect())):
            pasa |= QRegion(r.united(r.translated(int(dx), int(dy))).adjusted(-4, -4, 4, 4))
        self._ida = {"ms": float(ms), "dx": dx, "dy": dy, "viaje": viaje, "t": 0.0, "ya": al_empezar, "r": None, "corre": corre,
                     "zona": pasa.translated(self._o() + corre), "total": float(max(ms, viaje[3] if viaje else 0))}
        if viaje is not None:
            viaje[0]._viaja = True
        self._ponerse()
        self._espera = True
        self.update()
        QTimer.singleShot(250, self._ya)              # si nadie la pinta (tapada, minimizada), sigue igual

    def _cortar(self):
        """Lo que estaba a medias termina ya (la pieza que viajaba, en su sitio)."""
        self._anim.stop()
        self._reloj_ida.stop()
        ida, self._ida = self._ida, None
        if ida is not None:
            if ida["viaje"] is not None:
                ida["viaje"][0]._viaja = False
                ida["viaje"][0].update()
            if ida["ya"] is not None:
                ida["ya"]()

    def _paso_ida(self, v):
        ida = self._ida
        if ida is None:
            return
        ida["t"] = float(v) * ida["total"]
        if self._pm is not None:
            self.update(ida["zona"])
            if ida["t"] > ida["ms"]:                 # (la foto ya no se ve: esta fue su última pintada)
                self._pm = None
        if ida["viaje"] is None:
            return
        r = self._sitio(ida).adjusted(-3, -3, 3, 3).toAlignedRect().translated(self._o())    # donde estaba y donde está
        self.update(r if ida["r"] is None else r.united(ida["r"]))
        ida["r"] = r

    @staticmethod
    def _sitio(ida):
        """Dónde va la pieza que viaja (algo que se mueve en su sitio: InOutCubic; si se va, OutQuad: responde ya)."""
        _, a, b, ms = ida["viaje"][:4]
        u = _tramo(ida["t"], 0.0, ms)
        k = 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2.0
        if len(ida["viaje"]) > 4:
            k = 1 - (1 - u) ** 2
        return QRectF(a.left() + (b.left() - a.left()) * k, a.top() + (b.top() - a.top()) * k,
                      a.width() + (b.width() - a.width()) * k, a.height() + (b.height() - a.height()) * k)

    def _pintar_ida(self, p):
        ida = self._ida
        t = ida["t"]
        p.translate(QPointF(self._o()))
        if self._pm is not None:
            u = _tramo(t, 0.0, ida["ms"])
            if u < 1.0:
                s = 1.0 - (1.0 - u) ** 3
                p.setOpacity((1.0 - u) ** 2)
                p.drawPixmap(QPointF(round(ida["dx"] * s) + ida["corre"].x(), round(ida["dy"] * s) + ida["corre"].y()), self._pm)
        if ida["viaje"] is not None:
            pieza, r = ida["viaje"][0], self._sitio(ida)
            claro = 1.0 - _tramo(t, *ida["viaje"][4]) if len(ida["viaje"]) > 4 else 1.0
            if claro <= 0.0:
                return
            p.setOpacity(claro)
            p.save()
            p.translate(r.topLeft())
            p.scale(r.width() / max(1.0, float(pieza.width())), r.height() / max(1.0, float(pieza.height())))
            pieza._claro = claro
            pieza.pintar(p)
            pieza._claro = 1.0
            p.restore()

    def empezar(self, pm, ms=0):
        """ms (23-dic, mejora 2830): lo que dura; y así el fundido espera al primer cuadro pintado: la página QML que entra
        tarda hasta 130 ms en pintar la primera vez y se comía el fundido entero."""
        if pm is None or pm.isNull():
            return
        self._cortar()
        self._pm = pm
        self._espera = bool(ms)
        self._ponerse()
        self._anim.stop()
        if not self._espera:
            self._anim.start()
            return
        # (VISTO cuadro a cuadro: al volver al Inicio la foto entraba con la opacidad con que acabó la vez anterior, 0, y se
        # encendía dos cuadros después: página nueva, página vieja, página nueva) entera desde el primer cuadro
        self._anim.setDuration(int(ms))
        self._v = 1.0
        QTimer.singleShot(250, self._ya)              # si nadie la pinta (tapada, minimizada), se va igual

    def _ya(self):
        self._espera = False
        if self._ida is not None:                     # (24-dic, mejora 2930)
            if self._reloj_ida.state() != QVariantAnimation.State.Running:
                ya, self._ida["ya"] = self._ida["ya"], None
                self._reloj_ida.setDuration(int(self._ida["total"]))
                self._reloj_ida.start()
                if ya is not None:
                    ya()
            return
        if self._pm is not None and self._anim.state() != QVariantAnimation.State.Running:
            self._anim.start()

    def _paso(self, v):
        self._v = float(v)
        self.update()

    def _listo(self):
        self.hide()
        self._pm = None
        ida, self._ida = self._ida, None
        if ida is not None and ida["viaje"] is not None:      # llegó: desde aquí se pinta ella (en este mismo cuadro)
            ida["viaje"][0]._viaja = False
            ida["viaje"][0].update()

    def paintEvent(self, _):
        if self._pm is None and self._ida is None:
            return
        if self._espera:                              # (mejora 2830) ya se pintó: desde aquí corre el tiempo
            self._espera = False
            QTimer.singleShot(0, self._ya)
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if self._ida is not None:
            self._pintar_ida(p)
            return
        p.translate(QPointF(self._o()))
        p.setOpacity(max(0.0, self._v))
        k = 0.97 + 0.03 * self._v                     # se aleja: de 100 % a 97 %
        c = QPointF(self._sobre.width() / 2.0, self._sobre.height() / 2.0)
        p.translate(c)
        p.scale(k, k)
        p.translate(-c)
        p.drawPixmap(0, 0, self._pm)

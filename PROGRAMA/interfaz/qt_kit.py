# -*- coding: utf-8 -*-
"""qt_kit.py - Lo minimo del kit de interfaz de CineCaptions que usa la escena de Inicio (escena_go, estilos_inicio,
orbe_mecanica, boton_go): fuentes en pixeles, trabajo en un hilo e iconos de linea."""
import threading

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QFont, QFontDatabase, QIcon

_FAMILIA = [None]
PESOS = {None: QFont.Weight.Normal, "medio": QFont.Weight.Medium, "negrita": QFont.Weight.Bold,
         "extra": QFont.Weight.ExtraBold}


def familia_ui():
    if _FAMILIA[0] is None:
        hay = set(QFontDatabase.families())
        _FAMILIA[0] = next((f for f in ("Inter", "Segoe UI Variable Display", "Segoe UI", "SF Pro Display",
                                        "Helvetica Neue", "Arial") if f in hay), "Arial")
    return _FAMILIA[0]


def fuente(tam=13, negrita=False, italica=False, subrayada=False, familia=None, peso=None):
    """QFont en PIXELES. peso: 'medio' | 'negrita' | 'extra'."""
    if peso is None and negrita:
        peso = "negrita"
    f = QFont(familia or familia_ui())
    f.setPixelSize(max(1, int(tam)))
    f.setWeight(PESOS.get(peso, QFont.Weight.Normal))
    f.setItalic(italica)
    f.setUnderline(subrayada)
    return f


class _Mensajero(QObject):
    """(1.6.0) Entrega el resultado EN EL HILO DE LA VENTANA: el receptor es este QObject (nace en ese hilo), asi la
    señal emitida desde el hilo de trabajo va en cola. Conectada a una funcion suelta, PySide la llamaba en el hilo de
    trabajo: crear un QPixmap ahi tumbaba el programa (las miniaturas de Material, 17-nov)."""
    listo = Signal(object, object)

    def __init__(self, al_terminar=None):
        super().__init__()
        self._al_terminar = al_terminar
        self.listo.connect(self._entregar)

    @Slot(object, object)
    def _entregar(self, r, e):
        _VIVOS.discard(self)
        if self._al_terminar is not None:
            try:
                self._al_terminar(r, e)
            except Exception:
                # (17-dic, auditoría) antes se perdía sin rastro (79 llamadas): un error en un «listo» dejaba un botón o
                # una marca trabados y nadie sabía por qué. Al registro, sin tumbar la ventana
                try:
                    import logging
                    logging.getLogger("trailer").exception("Error al terminar un trabajo en hilo (%s)" % getattr(
                        self._al_terminar, "__qualname__", "?"))
                except Exception:
                    pass


_VIVOS = set()


class Avisador(QObject):
    """(22-dic) Como _Mensajero, pero para MUCHAS veces: lo que un hilo va contando llega a funcion(...) EN EL HILO DE LA
    VENTANA. Se crea en ese hilo y se llama desde cualquiera; quien lo usa lo guarda mientras dure el trabajo."""
    dice = Signal(object)

    def __init__(self, funcion):
        super().__init__()
        self._funcion = funcion
        self.dice.connect(self._llega)

    @Slot(object)
    def _llega(self, datos):
        try:
            self._funcion(*datos)
        except Exception:
            import logging
            logging.getLogger("trailer").exception("Error al contar el avance de un hilo")

    def __call__(self, *datos):
        try:
            self.dice.emit(datos)
        except RuntimeError:                         # la ventana ya se cerró
            pass


def correr_en_hilo(contexto, trabajo, al_terminar, baja=False):
    """Corre trabajo() en un hilo y llama al_terminar(resultado, error) en el hilo de la ventana."""
    m = _Mensajero(al_terminar)
    _VIVOS.add(m)

    def correr():
        try:
            r, e = trabajo(), None
        except BaseException as ex:
            r, e = None, ex
        try:
            m.listo.emit(r, e)
        except RuntimeError:
            # (17-dic, VISTO 14-dic: «Error en el hilo … RuntimeError: Signal source has been deleted» al cerrar con un
            # trabajo en su hilo) la ventana ya no está: no hay a quién entregarlo, y no es un error de la persona
            _VIVOS.discard(m)
    threading.Thread(target=correr, daemon=True).start()


def icono_linea(nombre, color=None, color_activo=None):
    """Iconos Phosphor de qtawesome si estan instalados; si no, un icono vacio (el estilo sigue funcionando)."""
    try:
        import qtawesome
        return qtawesome.icon(nombre, color=color or "#FFFFFF")
    except Exception:
        return QIcon()

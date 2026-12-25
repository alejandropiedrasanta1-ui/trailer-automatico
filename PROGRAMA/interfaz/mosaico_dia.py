# -*- coding: utf-8 -*-
"""mosaico_dia.py - (23-dic, mejora 2613) EL MOSAICO: todos los cuadros que la IA miró del evento, cada uno por su cuenta. Sale
cada uno de su toma en la tira del día y vuela a su sitio: una pared de la mañana a la noche, columnas (por nota, por momento)
o los de un momento solo, a lo grande. Aquí se dice DÓNDE va cada cuadro y se juntan sus fotos en cuatro hojas; los mueve la
tarjeta de video (qml/Mosaico.qml, mosaico.vert y mosaico.frag): a la ventana, 1.500 cuadros volando le cuestan medio
milisegundo (MEDIDO). Lo usa datos_analisis._Obra (el mural) en su hilo; aquí no hay nada de la ventana."""
import math
import random
from array import array

IMAGENES = {}              # nombre -> QImage: las hojas y las órdenes de viaje, que la página pide por image://analisis/<nombre>
CAJA = (-290.0, -160.0, 1730.0, 960.0)      # x, y, ancho y alto del lienzo donde puede caer un cuadro (cada número, en dos bytes)
CW, CH = 40.0, 22.5        # un cuadro a tamaño 1, en puntos del lienzo (mosaico.vert: cw, ch)
TAM_MAX = 8.0              # el tamaño más grande que cabe en sus dos bytes
AFOROS = (40, 60, 84, 120, 170, 240, 340, 480, 680, 960, 1360, 1920, 2720, 3840, 5400)      # cuántos caben antes de alejar la cámara
NADA, VISTO, SIRVE, CLAVE, FUERA = 0, 1, 2, 3, 4      # cómo está cada uno (mosaico.frag, estado)


def _renglon(dos, uno):
    """Un renglón de la imagen de órdenes: un número de dos bytes (rojo y verde) y otro de uno (azul) por cuadro."""
    return array("I", [0xFF000000 | (a << 8) | b for a, b in zip(dos, uno)])


def _dos(vs, a, largo):
    k = 65535.0 / largo
    return [0 if v <= a else 65535 if v >= a + largo else int((v - a) * k) for v in vs]


class Mosaico:
    def __init__(self, n, ident, px=8.0e6):
        """n: cuántos cuadros (cada uno, su número de 0 a n − 1, en el orden del día). px: los píxeles de todas las hojas."""
        from PySide6.QtGui import QImage
        self.n, self.ident = n, ident
        self.tw = int(min(168, max(36, math.sqrt(px / max(1, n) * CW / CH))))
        self.th = int(round(self.tw * CH / CW))
        por = int(math.ceil(n / 4.0))
        self.pc = max(1, int(math.ceil(math.sqrt(por * self.th * 1.5 / self.tw))))
        self.pf = max(1, int(math.ceil(por / float(self.pc))))
        self.por = self.pc * self.pf
        self.hojas = []
        for _ in range(4):
            im = QImage(self.pc * self.tw, self.pf * self.th, QImage.Format_ARGB32_Premultiplied)
            im.fill(0)
            self.hojas.append(im)
        self.sucias, self.version, self.urls, self.viajes = set(range(4)), [0] * 4, [""] * 4, 0
        self.tira = [0.5] * n                        # su sitio en la tira del día (0 a 1) y su fila
        self.fila = [0] * n
        self.azar = [random.randrange(256) for _ in range(n)]
        self.en_tira = False
        self.x, self.y, self.s, self.luz, self.k = [0.0] * n, [0.0] * n, [0.5] * n, [1.0] * n, [NADA] * n
        for v in [v for v in IMAGENES if not v.startswith("m%d_" % ident)]:      # las del trabajo de antes
            IMAGENES.pop(v, None)

    # ---------------------------------------------------------------- las fotos
    def pon(self, i, foto):
        """La foto de un cuadro (QImage de tw × th) en su hoja."""
        from PySide6.QtGui import QPainter
        h, q = divmod(i, self.por)
        p = QPainter(self.hojas[h])
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.drawImage(q % self.pc * self.tw, q // self.pc * self.th, foto)
        p.end()
        self.sucias.add(h)

    def publica(self, cuantas=4):
        """Las hojas que cambiaron, a la vista (cuantas: como mucho). -> lo que pide Mosaico.qml, o None si ninguna cambió."""
        van = sorted(self.sucias)[:cuantas]
        if not van:
            return None
        for h in van:
            self.sucias.discard(h)
            IMAGENES.pop("m%d_h%d_%d" % (self.ident, h, self.version[h] - 1), None)
            self.version[h] += 1
            nombre = "m%d_h%d_%d" % (self.ident, h, self.version[h])
            IMAGENES[nombre] = self.hojas[h].copy()
            self.urls[h] = "image://analisis/" + nombre
        return {"id": self.ident, "n": self.n, "pc": self.pc, "pf": self.pf, "tw": self.tw, "h": list(self.urls)}

    # ---------------------------------------------------------------- los sitios: {número: (x, y, tamaño)}
    @staticmethod
    def _cabe(cuantos, w, h, minimo=1):
        """Las columnas más anchas con las que esos cuadros caben en w × h."""
        for c in range(minimo, 600):
            if math.ceil(cuantos / float(c)) * w / c * CH / CW <= h:
                return c
        return 600

    def pared(self, ids, caja, justo=False):
        """Una pared a todo lo ancho, por filas, en el orden de ids. Con justo=False deja sitio para los que faltan: al llenarse
        la cámara se aleja (el siguiente aforo) y no con cada uno que llega."""
        x0, y0, w, h = caja
        n = max(1, len(ids))
        cols = self._cabe(n if justo else next((a for a in AFOROS if a >= n), n), w, h, 4)
        tw = w / cols
        th = tw * CH / CW
        return {i: (x0 + (q % cols + 0.5) * tw, y0 + (q // cols + 0.5) * th, tw / CW) for q, i in enumerate(ids)}

    def columnas(self, grupos, caja, aire=0.14):
        """Una columna por grupo, llenándose de abajo arriba. -> (sitios, [(x del centro, y de arriba)] de cada columna)"""
        x0, y0, w, h = caja
        ancho = w / max(1, len(grupos))
        util = ancho * (1.0 - aire)
        por = max([self._cabe(len(g), util, h, 3) for g in grupos if g] or [3])
        tw = util / por
        th = tw * CH / CW
        sitios, topes = {}, []
        for c, g in enumerate(grupos):
            cx = x0 + (c + 0.5) * ancho
            for q, i in enumerate(g):
                sitios[i] = (cx + (q % por - (por - 1) / 2.0) * tw, y0 + h - (q // por + 0.5) * th, tw / CW)
            topes.append((cx, y0 + h - math.ceil(len(g) / float(por)) * th))
        return sitios, topes

    def horas(self, ids, suelo, alto, ancho):
        """Cada uno encima de su rato en la tira del día, el primero de ids abajo del todo. x va de 0 a 1 de la tira (viaja, en_tira);
        ancho: lo que mide la tira, en puntos. En tantas columnas como dejen los cuadros más grandes."""
        mejor = None
        for ratos in range(16, 47, 2):
            montones = {}
            for i in ids:
                montones.setdefault(min(ratos - 1, int(self.tira[i] * ratos)), []).append(i)
            util, por, tope = 0.88 * ancho / ratos, 1, max([len(m) for m in montones.values()] or [1])
            while math.ceil(tope / float(por)) * util / por * CH / CW > alto:
                por += 1
            if mejor is None or util / por > mejor[0]:
                mejor = (util / por, ratos, por, montones)
        tw, ratos, por, montones = mejor
        th = tw * CH / CW
        return {i: ((c + 0.5 + 0.88 * ((q % por + 0.5) / por - 0.5)) / ratos, suelo - (q // por + 0.5) * th, tw / CW)
                for c, m in montones.items() for q, i in enumerate(m)}

    def grandes(self, ids, caja, tope=150.0):
        """Unos cuantos, a lo grande y al centro (cada uno, como mucho, de tope puntos de ancho)."""
        x0, y0, w, h = caja
        cols = max(self._cabe(len(ids), w, h), int(math.ceil(w / tope)))
        tw = w / cols
        th = tw * CH / CW
        cols = min(cols, max(1, len(ids)))
        filas = int(math.ceil(len(ids) / float(cols)))
        ax, ay = x0 + (w - cols * tw) / 2.0, y0 + (h - filas * th) / 2.0
        ult = len(ids) - (filas - 1) * cols                          # la última fila, centrada
        return {i: (ax + (q % cols + 0.5 + ((cols - ult) / 2.0 if q // cols == filas - 1 else 0.0)) * tw, ay + (q // cols + 0.5) * th, tw / CW)
                for q, i in enumerate(ids)}

    # ---------------------------------------------------------------- el viaje
    def viaja(self, sitios, estado, luz=None, tarda=None, nacen=False, delante=(), en_tira=False):
        """De donde está cada uno a donde le toca. sitios: {número: (x, y, tamaño)}; el que no salga se queda donde estaba.
        estado: {número: SIRVE…}; luz: {número: 0 a 1}; tarda: {número: 0 a 1}, cuándo sale; nacen: todos salen de la tira del
        día (y, siempre, los que aún no estaban); delante: los que van por encima; en_tira: x va de 0 a 1 de la tira del día.
        -> el nombre de la imagen con las órdenes."""
        from PySide6.QtGui import QImage
        n = self.n
        ax, ay, asz, al, ak = self.x, self.y, self.s, self.luz, [NADA] * n if nacen else self.k
        bx, by, bs, bl, bk, d = list(ax), list(ay), list(asz), list(al), list(ak), [0] * n
        for i, (x, y, s) in sitios.items():
            bx[i], by[i], bs[i] = x, y, s
        for i, k in estado.items():
            bk[i] = k
        if luz is not None:
            for i, v in luz.items():
                bl[i] = v
        for i, v in (tarda or {}).items():
            d[i] = max(0, min(255, int(255 * v)))
        z = [0] * n
        for i in delante:
            z[i] = 65535
        cx, cy, cw, ch = CAJA
        brillo = lambda ls: [max(0, min(255, int(200 * v))) for v in ls]
        todo = b"".join(r.tobytes() for r in (
            _renglon(_dos(self.tira, 0.0, 1.0), self.fila),
            _renglon(_dos(ax, 0.0, 1.0) if self.en_tira else _dos(ax, cx, cw), brillo(al)), _renglon(_dos(ay, cy, ch), ak), _renglon(_dos(asz, 0.0, TAM_MAX), d),
            _renglon(_dos(bx, 0.0, 1.0) if en_tira else _dos(bx, cx, cw), brillo(bl)), _renglon(_dos(by, cy, ch), bk), _renglon(_dos(bs, 0.0, TAM_MAX), self.azar),
            _renglon(z, [(1 if self.en_tira else 0) + (2 if en_tira else 0)] * n)))
        self.en_tira = en_tira
        self.viajes += 1
        nombre = "m%d_v%d" % (self.ident, self.viajes)
        IMAGENES[nombre] = QImage(todo, n, 8, 4 * n, QImage.Format_RGB32).copy()
        IMAGENES.pop("m%d_v%d" % (self.ident, self.viajes - 4), None)
        self.x, self.y, self.s, self.luz, self.k = bx, by, bs, bl, bk
        return "image://analisis/" + nombre

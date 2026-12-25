# -*- coding: utf-8 -*-
"""(25-dic) Abrir el programa con el estilo «Isla» ya elegido: que la ventana de siempre no llegue a verse, cuánto tarda, y la ventana chica,
ancha y maximizada.  TRAILER_ESTILO=isla python PROGRAMA/herramientas/capturas_web/capturar.py isla_abre"""
import os
import sys
import time

from PySide6.QtCore import QTimer


def foto_real(w):
    """Lo que Windows tiene de verdad en pantalla de esa ventana (PrintWindow con el contenido de la tarjeta), aunque la tape otra."""
    import ctypes
    from ctypes import wintypes as wt
    from PySide6.QtGui import QImage
    u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    for f, r, a in ((u.GetDC, wt.HDC, [wt.HWND]), (u.ReleaseDC, ctypes.c_int, [wt.HWND, wt.HDC]), (g.CreateCompatibleDC, wt.HDC, [wt.HDC]),
                    (g.SelectObject, wt.HGDIOBJ, [wt.HDC, wt.HGDIOBJ]), (g.DeleteObject, wt.BOOL, [wt.HGDIOBJ]), (g.DeleteDC, wt.BOOL, [wt.HDC]),
                    (u.PrintWindow, wt.BOOL, [wt.HWND, wt.HDC, wt.UINT]),
                    (g.CreateDIBSection, wt.HBITMAP, [wt.HDC, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD])):
        f.restype, f.argtypes = r, a
    h, k = int(w.winId()), w.devicePixelRatioF()
    an, al = int(w.width() * k), int(w.height() * k)
    cab = (ctypes.c_byte * 40)()
    ctypes.memmove(cab, __import__("struct").pack("<IiiHHIIiiII", 40, an, -al, 1, 32, 0, 0, 0, 0, 0, 0), 40)
    dc = u.GetDC(None)
    mem, bits = g.CreateCompatibleDC(dc), ctypes.c_void_p()
    bm = g.CreateDIBSection(dc, cab, 0, ctypes.byref(bits), None, 0)
    g.SelectObject(mem, bm)
    u.PrintWindow(h, mem, 2)
    im = QImage(ctypes.string_at(bits, an * al * 4), an, al, an * 4, QImage.Format_RGB32).copy()
    g.DeleteDC(mem)
    g.DeleteObject(bm)
    u.ReleaseDC(None, dc)
    return im


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.salida, self.t0, self.mal = w, salida, time.perf_counter(), []
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        w.showNormal()
        w.resize(1600, 900)
        for ms in (15, 60, 120, 250, 450, 700, 1000, 1500, 2500):
            QTimer.singleShot(ms, lambda ms=ms: self.mira(ms))
        self.k = 0
        self.tams = [(1100, 700), (900, 600), (2560, 1080), (1000, 1300), (1920, 1080)]
        QTimer.singleShot(5200, self.tam)

    def mira(self, ms):
        """¿Claro (Isla) u oscuro (la de siempre)? Se mira una esquina del fondo: barato, sin foto de más."""
        w = self.w
        if os.environ.get("CAP_DETALLE"):
            isla = getattr(w, "isla", None)
            tel = [h for h in w.cielo.children() if type(h).__name__ == "Telon"]
            print("      ventana %s vis %s · cielo %s vis %s · telon %s · isla %s" % (
                w.size().toTuple(), w.isVisible(), w.cielo.geometry().getRect(), w.cielo.isVisible(),
                [(x.geometry().getRect(), x.isVisible()) for x in tel], isla and (isla.widget.isVisible(), isla.widget.geometry().getRect())), flush=True)
        im = foto_real(self.w) if sys.platform == "win32" else self.w.grab().toImage()
        c = im.pixelColor(im.width() // 2, 30)
        claro = min(c.red(), c.green(), c.blue()) > 200
        print("%s  a los %4d ms (%.0f reales): %s" % ("BIEN" if claro else "MAL ", ms, 1000 * (time.perf_counter() - self.t0), "Isla" if claro else "se vio la de siempre %s" % c.name()), flush=True)
        if not claro:
            self.mal.append(str(ms))
        if ms in (15, 250, 700, 1500):
            im.save(os.path.join(self.salida, "isla_abre_%04d.png" % ms))

    def tam(self):
        if self.k >= len(self.tams):
            print("TODO BIEN" if not self.mal else "MAL: " + " ".join(self.mal), flush=True)
            sys.stdout.flush()
            os._exit(0 if not self.mal else 1)
        an, al = self.tams[self.k]
        self.k += 1
        self.w.resize(an, al)

        def foto():
            for pag, n in () if os.environ.get("CAP_SOLO_ABRIR") else ((0, "inicio"), (3, "ajustes")):
                self.w.paginas.setCurrentIndex(pag)
                self.w.isla.sincronizar(forzar=True)
                self.w.isla.raiz.setProperty("p", 1.0)
                t = time.perf_counter() + (1.1 if pag else .5)
                while time.perf_counter() < t:
                    from PySide6.QtWidgets import QApplication
                    QApplication.processEvents()
                self.w.grab().save(os.path.join(self.salida, "isla_tam_%dx%d_%s.png" % (an, al, n)))
            print("      %dx%d -> %dx%d" % (an, al, self.w.width(), self.w.height()), flush=True)
            self.tam()
        QTimer.singleShot(350, foto)

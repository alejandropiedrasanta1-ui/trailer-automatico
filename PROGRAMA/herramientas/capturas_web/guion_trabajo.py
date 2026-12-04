# -*- coding: utf-8 -*-
"""Capturas para la web de la pantalla de trabajo: análisis archivo por archivo y la historia por capítulos, con fotos
de Unsplash (recursos/inicio_fotos) y las MISMAS líneas que manda el armado (Ventana._evento_trabajo)."""
import os, json
from PySide6.QtCore import QTimer

FOTOS = r"E:\RECURSOS PREMIUN\TRAILER XV AUTOMATICO\PROGRAMA\recursos\inicio_fotos"
# nombre de cámara -> foto de Unsplash
MAT = {
    "DSC_0233.jpg": "boda_10", "DSC_0102.jpg": "boda_05", "DSC_0518.jpg": "boda_11", "C0004.MP4": "boda_15",
    "C0012.MP4": "boda_13", "C0015.MP4": "boda_16", "C0021.MP4": "boda_07", "DSC_0611.jpg": "boda_17",
    "DSC_0640.jpg": "boda_14", "DSC_0655.jpg": "boda_09", "C0027.MP4": "boda_03", "C0030.MP4": "boda_18",
    "DSC_0047.jpg": "boda_04", "C0002.MP4": "boda_01", "DSC_0390.jpg": "boda_02", "C0018.MP4": "boda_08",
    "DSC_0702.jpg": "boda_06", "C0033.MP4": "boda_12",
}
FICHA = {
    "jpg": ["6000x4000 · Sony ILCE-7M4 · nítida 94 %", "6000x4000 · Sony ILCE-7M4 · nítida 89 %",
            "4000x6000 · Canon EOS R6 · nítida 91 %"],
    "MP4": ["3840x2160 · 60p · 0:24 · Sony ILCE-7M4 · nítida 88 % · firme",
            "3840x2160 · 30p · 1:12 · Sony ILCE-7M4 · nítida 84 % · firme",
            "1920x1080 · 120p · 0:09 · Sony ILCE-7M4 · nítida 90 % · firme",
            "3840x2160 · 60p · 0:41 · DJI Mini 4 Pro · nítida 92 % · firme"],
}
ANALISIS = ["C0002.MP4", "DSC_0047.jpg", "C0004.MP4", "DSC_0102.jpg", "C0012.MP4", "DSC_0233.jpg", "C0015.MP4",
            "DSC_0390.jpg", "C0018.MP4", "DSC_0518.jpg", "C0021.MP4", "DSC_0611.jpg", "C0027.MP4", "DSC_0640.jpg",
            "C0030.MP4", "DSC_0655.jpg", "C0033.MP4", "DSC_0702.jpg"]
CAPS = [
    {"t": "La intro", "a": "8 fotos", "b": "tus mejores fotos", "vivo": False, "n": 8, "portada": "DSC_0233.jpg",
     "fotos": ["DSC_0102.jpg", "DSC_0233.jpg", "DSC_0518.jpg"]},
    {"t": "Los preparativos", "a": "5 tomas", "b": "0:14", "vivo": False, "n": 5, "portada": "C0004.MP4", "fotos": []},
    {"t": "La ceremonia", "a": "6 tomas", "b": "los anillos", "vivo": False, "n": 6, "portada": "C0012.MP4", "fotos": []},
    {"t": "Los votos", "a": "en vivo", "b": "con su sonido", "vivo": True, "n": 3, "portada": "C0015.MP4", "fotos": []},
    {"t": "El primer baile", "a": "4 tomas", "b": "el primer baile", "vivo": False, "n": 4, "portada": "C0021.MP4", "fotos": []},
    {"t": "El brindis", "a": "3 fotos", "b": "no hubo video", "vivo": False, "n": 3, "portada": "DSC_0640.jpg",
     "fotos": ["DSC_0611.jpg", "DSC_0640.jpg", "DSC_0655.jpg"]},
    {"t": "La celebración", "a": "14 tomas", "b": "bailan", "vivo": False, "n": 14, "portada": "C0027.MP4", "fotos": []},
]


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        ancho = int(os.environ.get("CAP_ANCHO", "1700"))
        w.showNormal()
        w.resize(ancho, round(ancho / 1.4418))
        pasos = [(4500, self.preparar)]
        for i, nombre in enumerate(ANALISIS):
            pasos.append((650, (lambda i=i, nombre=nombre: self.linea(
                "%d/64  %s | %s" % (27 + i, nombre, FICHA[nombre.rsplit(".", 1)[1]][i % len(FICHA[nombre.rsplit(".", 1)[1]])])))))
        pasos += [(4500, lambda: self.foto("analizando")), (200, self.armar),
                  (300, lambda: self.linea("capitulos VIDEO FINAL HORIZONTAL 3 MIN | " + json.dumps(CAPS, ensure_ascii=False)))]
        for k, c in enumerate(CAPS[:4]):
            for i in sorted({max(1, c["n"] // 2), c["n"]}):
                if k == 3 and i == c["n"]:
                    continue
                pasos.append((330, (lambda k=k, i=i, n=c["n"]: self.linea("capitulo %d | %d/%d" % (k, i, n)))))
        pasos += [(4200, lambda: self.foto("capitulos"))]
        for k, c in enumerate(CAPS):
            if k >= 3:
                pasos.append((300, (lambda k=k, n=c["n"]: self.linea("capitulo %d | %d/%d" % (k, n, n)))))
        pasos += [(300, lambda: self.linea("capitulos puestos | 7")), (4200, lambda: self.foto("capitulos_listos")),
                  (300, lambda: os._exit(0))]
        self.pasos, self.k = pasos, 0
        QTimer.singleShot(100, self.siguiente)

    def siguiente(self):
        if self.k >= len(self.pasos):
            return
        ms, f = self.pasos[self.k]
        self.k += 1

        def hacer():
            try:
                f()
            except Exception:
                import traceback
                print("paso", self.k, "fallo:", traceback.format_exc()[-600:], flush=True)
            self.siguiente()
        QTimer.singleShot(ms, hacer)

    def preparar(self):
        import miniaturas
        w = self.w
        w._rutas_mat = {n: (os.path.join(FOTOS, f + ".jpg"), "foto") for n, f in MAT.items()}
        primeros = ["DSC_0047.jpg", "C0002.MP4", "DSC_0390.jpg", "C0018.MP4", "DSC_0702.jpg", "C0033.MP4"]
        res = miniaturas.varias([w._rutas_mat[n] + (None,) for n in primeros], hilos=4)
        w._fotos_t = [res[w._rutas_mat[n][0]] for n in primeros if w._rutas_mat[n][0] in res]
        w._fotos_n = [n for n in primeros if w._rutas_mat[n][0] in res]
        t = w.trabajo_qml
        w.versiones.poner_versiones(["1 min", "3 min", "15 min", "30 min"])
        for v in ["1 min", "3 min", "15 min", "30 min"]:
            w.versiones.poner(v, "cola", "En espera")
        w.dock.hide()
        for a in w.adornos:
            a.hide()
        w.panel_trabajo.show()
        t.poner_final("")
        t.poner_progreso(0.0)
        w._pagina_trabajo(True)
        t.entrar()
        w.sub.hide()
        w.titulo.setText("Trabajando…")
        t.pasos.poner("analizar", "activo")
        t.poner_fotos(w._fotos_t, w._fotos_n)
        t.poner_progreso(0.09)

    def linea(self, s):
        self.w._evento_trabajo(s)

    def armar(self):
        t = self.w.trabajo_qml
        t.pasos.poner("analizar", "hecho")
        t.pasos.poner("ia", "hecho")
        t.pasos.poner("armar", "activo")
        t.poner_progreso(0.41)
        self.w.versiones.poner("1 min", "hecho", "Listo")
        self.w.versiones.poner("3 min", "armando", "Armando…")

    def foto(self, nombre):
        self.w.grab().save(os.path.join(self.salida, nombre + ".png"))
        print("captura", nombre, flush=True)

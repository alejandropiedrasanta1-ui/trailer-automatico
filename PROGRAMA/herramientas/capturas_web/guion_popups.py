# -*- coding: utf-8 -*-
"""(21-dic, la persona: «mejora todos los pop ups emergentes») Fotografía cada tipo de popup en la ventana REAL (datos
aparte, sin DaVinci): aviso, pregunta, error, uno largo, el de plantillas («trailer»), canciones e intro. Deja
popup_*.png en la salida.   python PROGRAMA/herramientas/capturas_web/capturar.py popups
(25-dic, para los dos estilos de ventana) también el nombre con su calendario, los videos, las portadas, la plantilla que se prepara, la
licencia en sus cinco modos, el registro (con anotaciones de mentira) y el menú del logo.
  TRAILER_ESTILO=isla      con el estilo «Isla»                 CAP_ANCHO=900 CAP_ALTO=600   la medida de la ventana
  CAP_POPUPS=nombre,menu   solo esos                            CAP_CUADROS=aviso,registro   además, cómo entran y salen: popups_ent_*.png y popups_sal_*.png
Con TRAILER_QUIETO=1 dos tandas salen idénticas: para comprobar que un cambio no toca el estilo de siempre."""
import os
import time
from PySide6.QtCore import QObject, Qt, QTimer


class Guion:
    def __init__(self, w, app, _x, salida):
        self.w, self.app, self.salida = w, app, salida
        os.makedirs(salida, exist_ok=True)
        w._revisar_permisos = lambda *a, **k: None
        ancho = int(os.environ.get("CAP_ANCHO", "1500"))
        w.showNormal()
        w.resize(ancho, int(os.environ.get("CAP_ALTO") or round(ancho / 1.4418)))
        largo = ("Se armaron 5 videos del evento BODA 2026-12-19.\n\nHORIZONTAL 1 MIN, 3 MIN y 15 MIN, el VERTICAL de "
                 "1 min y el VIDEO DRON quedaron en VIDEO TERMINADO. Cada uno tiene su plantilla .drp por si quieres "
                 "retocarlo en DaVinci.\n\nTardó 1 h 12 min (análisis 38 min, armado 21 min, render 13 min).")
        faltan = [{"id": "rutas_largas", "nombre": "Rutas largas", "para": "carpetas de eventos con nombres largos o muy adentro"},
                  {"id": "discos", "nombre": "Leer todos los discos", "para": "usar el material donde esté"}]
        formas = [                                            # (24-dic) los de verdad, con una frase y su dibujo
            ("aviso", lambda: w._popup("Ya puedes armar cuando quieras.", titulo="Listo: material analizado")),
            ("pregunta", lambda: w._preguntar_ya_armado("Ana y José")),
            ("error", lambda: w._popup("DaVinci se cerró solo a mitad del render. Vuelve a abrirlo y pulsa Continuar: lo armado no se "
                                       "pierde. (Error -1072896713 en la cola, trabajo 2 de 4)", ("Continuar", "Ver el registro", "Entendido"),
                                       "error", "Hubo un error", escena={"es": "corte", "mal": True, "sigue": True, "parte": 0.7})),
            ("continuar", lambda: w._si("Ya hay 2 videos terminados.", "Continuar", "Ahora no", "pregunta", titulo="¿Sigo con «Ana y José»?", mas="Iba en el render.",
                                        escena={"es": "corte", "sigue": True, "parte": 0.5})),
            ("disco", lambda: w._si("", "Armar sin renderizar", "Cancelar", "aviso", titulo="Disco lleno", escena={"es": "lleno", "libre": 3.1, "necesita": 12.0})),
            ("liberar", self.liberar),
            ("permisos", lambda: w._pedir_permisos(faltan)),
            ("actualizar", lambda: w._popup("", ("Actualizar", "Más tarde"), "info", "Versión 1.9.150",
                                            icono="descarga", escena={"es": "version"}, mas="Se instala sola y se vuelve a abrir.\n\nElige dónde se instala todo · Prueba gratis de 3 días")),
            ("cancelar", lambda: w._si("", "Sí, cancelar", "Seguir", "aviso", "¿Cancelar?", escena={"es": "cancela", "parte": 0.6}, mas="Lo ya armado se queda en DaVinci.")),
            # (25-dic, «agrega más motion graphics») los que faltaban para ver el gesto de cada emblema (IslaGestoEmblema.qml)
            # (31-dic) la llave, lo que se baja, la cola, la carpeta y cerrar mientras arma
            ("gracias", lambda: w._popup("¡Gracias por tu compra!", titulo="Listo: licencia activada", escena={"es": "clave", "hace": "activa"})),
            ("soltar", lambda: w._si("Tu clave queda libre para otra computadora.", "Soltar", "Cancelar", "aviso", "¿Soltar este equipo?", escena={"es": "clave", "hace": "suelta"})),
            ("baja", lambda: w._popup("Van 3 de 31 GB. Sigue usando el programa.", ("Entendido", "Ahora no"), "info", "Bajando la inteligencia artificial", escena={"es": "baja"})),
            ("cola", lambda: w._popup("1. BODA ANA Y JOSÉ  ·  62 videos, ~48 min\n2. XV DE SOFÍA  ·  40 videos, ~35 min\n\nTodo listo hacia las 18:40.",
                                      ("Agregar evento…", "Empezar ahora", "Cambiar el orden", "Vaciar la cola", "Cerrar"), "info", "Cola de eventos",
                                      mas="Se arman solos, uno tras otro, cuando termina bien el armado de antes.",
                                      escena={"es": "cola", "n": 2, "fotos": [], "empieza": 1})),
            ("falta", lambda: w._popup("Arrastra aquí la carpeta del evento.", ("Agregar carpeta", "Ahora no"), "aviso", titulo="Falta un video", escena={"es": "carpeta", "falta": "video"})),
            ("quitar", lambda: w._si("Tus archivos no se borran.", "Quitar", "Dejarla", "aviso", titulo="¿Quitar «BODA ANA Y JOSÉ»?", escena={"es": "carpeta", "hace": "saca"})),
            ("cerrar", lambda: w._si("Si cierras ahora, el armado se detiene donde va.", "Cerrar", "Seguir trabajando", "aviso", titulo="Todavía está trabajando", escena={"es": "cancela", "parte": 0.6})),
            ("cache", lambda: w._si("", "Borrar", "Cancelar", titulo="¿Liberar 7.5 GB?", escena={"es": "borra"}, mas="Tus videos y tu material no se tocan.")),
            ("celular", self.celular),
            ("antivirus", lambda: w._popup("Agrégame a sus excepciones.", ("Copiar y abrir", "Ya lo hice", "Después"), "aviso", "Kaspersky puede bloquearme",
                                           escena={"es": "antivirus", "deja": True}, mas="C:\\Program Files\\TrailerAutomatico")),
            ("traer", lambda: w._si("3 archivos · 2.1 GB", "Quitarlo", "Traerlo", titulo="¿Traigo lo que quedó en D:?", primario=1, escena={"es": "trae", "de": "D:", "a": "E:"})),
            ("largo", lambda: w._popup(largo, ("Abrir la carpeta", "Ver en DaVinci", "Cerrar"), titulo="Videos listos")),
            ("plantillas", w._plantillas_barra),
            ("canciones", lambda: w._ver_canciones(4)),
            ("intro", lambda: w._ver_intro(0)),
            ("intros", w._mas_intros), ("finales", w._mas_finales),      # (22-dic, mejora 2546)
            # (25-dic) las formas que faltaban, con datos de mentira
            ("nombre", lambda: self.forma("nombre", "¿De quién es?", ("Guardar", "Evento nuevo", "Cancelar"))),
            ("trailer", lambda: self.forma("trailer", "Horizontal", ("Listo",))),
            ("videos", lambda: self.forma("videos", "Plantillas de Ana y José", ("Abrir en DaVinci", "Renderizar", "Cancelar"))),
            ("portadas", lambda: self.forma("portadas", "Plantillas", ("Listo", "Agregar otra", "Cancelar"), "pregunta")),
            ("preparando", lambda: self.forma("preparando", "Preparando tu plantilla", ("Seguir en segundo plano",))),
            ("preparada", lambda: self.forma("preparando", "Preparando tu plantilla", ("Seguir en segundo plano",), fin=True, actual=5)),
            ("preparando_v", lambda: self.forma("preparando", "Preparando tu plantilla", ("Seguir en segundo plano",), vertical=True, actual=1, detalle="")),
            ("preparando_mal", lambda: self.forma("preparando", "Preparando tu plantilla", ("Entendido",), error="No se pudo leer el video.", actual=1)),
            # (25-dic) el evento, a su DaVinci o a su Premiere (EditorPasos.qml)
            ("editor_prepara", lambda: self.editor("Preparando para editar", ("Seguir en segundo plano",), fase="prepara")),
            ("editor_listo", lambda: self.editor("Listo en DaVinci", ("Entendido",), fase="listo")),
            ("editor_gratis", lambda: self.editor("Ahora, en DaVinci", ("Listo", "No me sale"), pasos=[
                {"e": "reabre", "t": "Cierra y abre DaVinci"}, {"e": "proyecto", "t": "Abre un proyecto"}, {"e": "menu", "t": "Traer mi evento"}])),
            ("editor_otro", lambda: self.editor("Ahora, en DaVinci", ("Listo",), pasos=[
                {"e": "teclas", "t": "Importar línea", "teclas": ["Ctrl", "Mayús", "I"]}, {"e": "pega", "t": "Pega y abre", "teclas": ["Ctrl", "V"]}])),
            ("editor_premiere", lambda: self.editor("Ahora, en Premiere", ("Listo",), texto="Faltan 3 tomas: conecta su disco.", mas="•  Los textos van dibujados", pasos=[
                {"e": "proyecto", "t": "Abre un proyecto"}, {"e": "teclas", "t": "Importar", "teclas": ["Ctrl", "I"]},
                {"e": "pega", "t": "Pega y abre", "teclas": ["Ctrl", "V"]}, {"e": "secuencia", "t": "Doble clic"}])),
            ("creditos", self.creditos),
            ("lic_ofrecer", lambda: self.licencia("ofrecer")), ("lic_vuela", lambda: self.licencia("ofrecer")), ("lic_prueba", lambda: self.licencia("prueba", n=2, parte=0.55)),
            ("lic_terminada", lambda: self.licencia("terminada", n=0, parte=0.0)), ("lic_reloj", lambda: self.licencia("reloj")),
            ("lic_clave", lambda: self.licencia("clave", "Esta licencia ya está activada en el máximo de computadoras.",
                                                clave="TA-ABCD-EFGH-JKLM-NPQR")),
            ("botones", lambda: w._popup("Tres botones que no caben en una fila.", ("Renderizar todos los videos que edité a mano", "Ver el registro "
                                         "de errores completo", "Dejarlo para más tarde"), "pregunta", "¿Qué hago con lo editado?")),
            ("registro", self.registro), ("encima", self.encima), ("cine", self.cine), ("cine_en_uso", lambda: self.cine(True)), ("menu", self.menu),
        ]
        solo = [s for s in os.environ.get("CAP_POPUPS", "").split(",") if s]
        self.pasos = [(4500, None)]
        for nombre, abrir in formas:
            if solo and nombre not in solo:
                continue
            cuadros = nombre in os.environ.get("CAP_CUADROS", "").split(",")
            self.pasos += [(300, lambda a=abrir: QTimer.singleShot(0, a))]
            if cuadros:
                self.pasos += [(0, lambda n=nombre: self.cuadros("popups_ent_" + n))]
            cinta = dict((x.split(":") + ["4200"])[:2] for x in os.environ.get("CAP_CINTA", "").split(",") if x).get(nombre)
            if cinta:                                         # (25-dic) CAP_CINTA=creditos:4200 -> doce momentos de esos ms, en una hoja
                self.pasos += [(0, lambda n=nombre, d=int(cinta): self.cinta(n, d)), (int(cinta) + 500, None)]
                continue
            self.pasos += [(2600 if nombre.startswith("lic_") else 1400, lambda n=nombre: self.foto(n))]
            if nombre == "nombre":                            # y su calendario, abierto desde el cuadro de la fecha
                self.pasos += [(60, lambda: self.pieza("cuadroFecha").abrirCal()), (600, lambda: self.foto("nombre_cal")),
                               (60, lambda: self.pieza("calendario").cerrarCal()), (300, None)]
            if nombre == "registro":                          # el del fallo, con su traza a la vista
                self.pasos += [(60, self.registro_detalle), (700, lambda: self.foto("registro_detalle"))]
            if nombre in ("error", "largo"):                  # lo guardado tras la flecha
                self.pasos += [(100, lambda: w.popup_qml.raiz.setProperty("masAbierto", True)), (600, lambda n=nombre: self.foto(n + "_mas"))]
            self.pasos += [(200, self.cerrar if nombre != "lic_vuela" else lambda: w.popup_qml.botones[0].click())]     # («Empezar»: el anillo vuela)
            if nombre == "encima":                            # quedan los dos: primero el de arriba, luego el de abajo
                self.pasos += [(700, lambda: self.foto("encima_abajo")), (60, self.cerrar)]
            if cuadros:
                self.pasos += [(0, lambda n=nombre: self.cuadros("popups_sal_" + n, 760 if n == "lic_vuela" else 420))]
            self.pasos += [(900 if nombre == "lic_vuela" else 300, None)]
        if os.environ.get("CAP_CHICA"):              # y uno en una ventana chica
            self.pasos += [(200, lambda: w.resize(900, 600)), (900, None),
                           (300, lambda: QTimer.singleShot(0, dict(formas)["largo"])), (1400, lambda: self.foto("largo_chica")),
                           (200, self.cerrar)]
        self.pasos += [(300, self.salir)]
        self.k = 0
        QTimer.singleShot(100, self.siguiente)

    def celular(self):
        """El de verdad, con un código de mentira; «Enviar una prueba» no manda nada."""
        import aviso_celular
        aviso_celular.enviar = lambda *a, **k: True
        self.w._tema_celular = "trailer-k7m2p9xq4r8t"
        self.w._popup_celular()

    def liberar(self):
        """Lo de antes, en otro disco, cuando todo está ya en la carpeta elegida al instalar."""
        import rutas
        casa, rutas.CASA = rutas.CASA, "E:\\TrailerAutomatico"
        try:
            self.w._ofrecer_liberar(112.4e9, ["C:\\Users\\Ana\\Videos\\PROXIES TRAILER AUTOMATICO", "C:\\Users\\Ana\\Desktop\\EVENTO TERMINADO - BODA ANA"], "C:", 0.93, bool(os.environ.get("CAP_FALTA")), 476e9)
        finally:
            rutas.CASA = casa

    def creditos(self):
        """Suben y, al acabar, se abre el documento (aquí, no)."""
        import barra_qml
        abre, barra_qml.abrir_en_hilo = barra_qml.abrir_en_hilo, lambda r: print("   se abre:", os.path.basename(r), os.path.isfile(r), flush=True)
        self.w._ver_creditos()
        barra_qml.abrir_en_hilo = abre

    # ------------------------------------------------------------------ (25-dic) las formas, con datos de mentira
    def pieza(self, nombre):
        return self.w.popup_qml.raiz.findChild(QObject, nombre)

    def forma(self, forma, titulo, botones, tipo="info", **mas):
        import rutas
        from PySide6.QtCore import QUrl
        url = lambda *r: QUrl.fromLocalFile(os.path.join(rutas.RECURSOS, *r)).toString()      # noqa: E731
        fotos = [url("inicio_fotos", f) for f in sorted(os.listdir(os.path.join(rutas.RECURSOS, "inicio_fotos"))) if f.startswith("boda_")]
        datos = {
            "nombre": {"portada": url("fondo_titulo.jpg"), "letra": url("fuentes", "GreatVibes-Regular.ttf"), "tipos": ["XV años", "Boda", "Otro"],
                       "claves": ["xv", "boda", "otro"], "tipo_i": 1, "nombre": "Ana y José", "fecha": "2026-12-19"},
            "trailer": {"formato": 0, "h": ["1min", "3min"], "v": [], "solo": "h", "modo": "ambos", "vacio_ok": True, "pl": ["B"],
                        "versiones": [["1min", "1 min", "0.4 GB", "0.3 GB"], ["3min", "3 min", "1.2 GB", "0.9 GB"],
                                      ["15min", "15 min", "6.1 GB", "4.8 GB"], ["30min", "30 min", "12 GB", "9.7 GB"]],
                        "plantillas": [["A", "Clásica", "1 min · 0.4 GB", fotos[0]], ["B", "Editorial", "2:55 · 1.1 GB", fotos[1]],
                                       ["C", "Al atardecer", "1:20 · 0.5 GB", fotos[2]]]},
            "videos": {"videos": [["1", "1 min"], ["3", "3 min"], ["15", "15 min"], ["30", "30 min"], ["v", "Vertical 1 min"], ["d", "Video dron"]],
                       "varios": True, "elegidos": ["1", "v"]},
            "portadas": {"videos": [[str(i), "Boda %d" % (i + 1), f, "%d s · 0.1 GB" % (18 + 3 * i), "boda"] for i, f in enumerate(fotos[:12])],
                         "varios": True, "categorias": [["boda", "Boda", 12], ["xv", "XV años", 0]], "categoria": "boda", "elegidos": ["0", "2", "3"]},
            "preparando": {"pasos": ["Cortes, fundidos y franjas de cine", "Cómo es cada plano (la IA)", "Textos que trae",
                                     "Cámara lenta y speed ramp", "Huella de imagen de cada plano", "Lista para armar"], "actual": 2,
                           "detalle": "12 de 31 planos", "fin": False, "error": "", "cuadros": fotos[:5], "vertical": False, "nombre": "BODA EN LA PLAYA"},
        }[forma]
        self.w._popup_qml_al_momento().preguntar(titulo, "", botones, tipo, 0, None, forma, dict(datos, **mas))

    def editor(self, titulo, botones, texto="", **d):
        from PySide6.QtCore import QUrl
        rec = os.path.join(__import__("rutas").RECURSOS, "inicio_fotos")
        fotos = [QUrl.fromLocalFile(os.path.join(rec, f)).toString() for f in sorted(os.listdir(rec)) if f.startswith("boda_")][:9] if os.path.isdir(rec) else []
        if os.environ.get("CAP_PASO"):                        # empezar por ese paso (1, 2…)
            d["pasos"] = d.get("pasos", [])[int(os.environ["CAP_PASO"]) - 1:]
        self.w._popup_qml_al_momento().preguntar(titulo, texto, botones, "info", 0, 0, "editor", dict({"fase": "pasos", "menu": ["Espacio de trabajo", "Scripts"], "fotos": fotos}, **d))

    def licencia(self, modo, motivo="", **d):
        """Solo se dibuja: ni la licencia ni la prueba del equipo se tocan (guion_licencia hace el recorrido entero)."""
        datos = dict({"modo": modo, "n": 3, "que": "días", "parte": 1.0}, **d)
        datos["destino"] = [int(x) for x in self.w.aro_prueba.sitio()]
        self.w._popup_qml_al_momento().preguntar("", motivo, ("", "", ""), "info", 0, 2, "licencia", datos)

    def cine(self, en_uso=False):
        """La vista «Cine» de una plantilla (aquí, con el ejemplo de una intro)."""
        import sys
        import rutas
        sys.path.append(os.path.join(rutas.PROGRAMA, "armado"))
        import intro_fotos
        import piezas
        import vistas_ajustes
        v = vistas_ajustes.VistaCine(intro_fotos.muestra("zoom")[0], "Boda 1", "31 planos · 29 s · ritmo rápido", vertical=False, en_uso=en_uso,
                                     usar=lambda n: None, alto_max=self.w.height() - piezas.px(160), ancho_max=self.w.width() - piezas.px(200))
        piezas.preguntar(self.w, "Boda 1", "", (), "info", 0, contenido=v, lleno=True)

    def encima(self):
        """Un aviso (QML) sobre otro (de widgets, con su lista dentro): los dos, del mismo estilo."""
        QTimer.singleShot(900, lambda: self.w._popup("Usa sus propias canciones.", titulo="Un aviso encima de otro", icono="nota"))
        self.w._ver_canciones(4)

    def registro(self):
        import registro
        hoy = time.strftime("%Y-%m-%d")

        def uno(tipo, titulo, hora, **m):
            return dict({"tipo": tipo, "titulo": titulo, "hora": hora, "fecha": hoy, "veces": 1, "desde": hora, "sesion": "PC · 1.9.150"}, **m)
        hitos = [uno("hito", "Analizando material: 87 videos y 214 fotos", "18:02:11"), uno("hito", "Conectando con DaVinci", "18:40:02"),
                 uno("hito", "Armando HORIZONTAL 1 MIN", "18:41:30"), uno("listo", "LISTO: HORIZONTAL 3 MIN", "19:10:44"),
                 uno("listo", "Terminado: 5 de 5 videos", "19:14:20")]
        fallo = uno("error", "DaVinci se cerró solo a mitad del render", "16:22:08", veces=2, desde="16:20:01",
                    explica="Vuelve a abrirlo y pulsa Continuar: lo armado no se pierde.",
                    detalle="Traceback (most recent call last):\n  File \"motor.py\", line 812, in renderizar\n    self._cola(p)\nRuntimeError: "
                            "-1072896713 en la cola, trabajo 2 de 4")
        aviso = uno("aviso", "Quedan 31 GB libres en E:", "16:01:55", explica="Con menos de 12 GB no se puede renderizar.")
        armado = lambda ini, evento, res, videos, et, h, er, av: {                        # noqa: E731
            "tipo": "armado", "ini": "%s %s" % (hoy, ini), "fin": "%s %s" % (hoy, ini), "evento": evento, "resultado": res, "videos": videos,
            "etapas": dict(zip(("analizar", "armar", "render"), et)), "entradas": [], "hitos": h, "errores": er, "avisos": av}
        registro.armados = lambda lista=None: [
            armado("18:02:11", "Ana y José", "ok", (5, 5), (2280, 1260, 780), hitos, [], []),
            armado("16:01:40", "Valeria XV", "fallo", None, (600, 500, 120), hitos[:3], [fallo], [aviso]),
            armado("12:30:00", "Sofía y Luis", "cancelado", None, (300, 0, 0), hitos[:1], [], []),
            armado("10:05:00", "Boda en la playa con un nombre largo", "parcial", (4, 5), (900, 700, 600), hitos, [], [aviso])]
        self.w.est["registro_visto"] = hoy + " 12:00:00"
        self.w._ver_registro()

    def registro_detalle(self):
        from vista_registro import VistaRegistro
        from PySide6.QtWidgets import QPushButton
        v = self.w.findChild(VistaRegistro)
        v._elegir(1)

        def abre():
            b = next((x for x in v.findChildren(QPushButton) if x.isCheckable() and x.objectName() == "vreg_mas"), None)
            if b is not None:
                b.setChecked(True)
        QTimer.singleShot(250, abre)

    def menu(self):
        """El menú del logo: es otra ventana del sistema. Aquí no llega a la pantalla (ni toca el ratón): se pinta en su sitio de la foto."""
        from PySide6 import QtWidgets
        real, yo = QtWidgets.QMenu, self

        class Mudo(real):                          # (cambiar QMenu.exec no sirve: Shiboken llama al suyo y el menú SÍ salía en la pantalla)
            def exec(self, pos, *_a):
                self.setAttribute(Qt.WA_DontShowOnScreen, True)
                self.ensurePolished()
                self.adjustSize()
                yo._menu = (self, self.grab(), yo.w.mapFromGlobal(pos))
        QtWidgets.QMenu = Mudo
        try:
            self.w._menu_mas()
        finally:
            QtWidgets.QMenu = real

    def cinta(self, nombre, dura, n=12, ancho=520):
        """Lo que pasa en `dura` ms, en n momentos: la ventana entera, una hoja de 4 por fila (popup_<nombre>_cinta.png)."""
        lista, t0 = [], time.perf_counter()

        def otra():
            if len(lista) == n // 2 and os.environ.get("CAP_CLIC"):       # (25-dic) a la mitad, ese botón: la escena hace lo elegido
                self.w.popup_qml.raiz.pulsar(int(os.environ["CAP_CLIC"]))
            lista.append((int(1000 * (time.perf_counter() - t0)), self.w.grab().toImage().scaledToWidth(ancho, Qt.SmoothTransformation)))
            if len(lista) < n:
                QTimer.singleShot(max(0, int(len(lista) * dura / (n - 1) - 1000 * (time.perf_counter() - t0))), otra)
                return
            from PySide6.QtGui import QColor, QImage, QPainter
            al = lista[0][1].height()
            f = QImage(4 * (ancho + 6), ((n + 3) // 4) * (al + 6), QImage.Format_RGB32)
            f.fill(QColor("white"))
            p = QPainter(f)
            for i, (ms, im) in enumerate(lista):
                im.setDevicePixelRatio(1.0)
                p.drawImage((i % 4) * (ancho + 6), (i // 4) * (al + 6), im)
                p.setPen(QColor("#E5484D"))
                p.drawText((i % 4) * (ancho + 6) + 8, (i // 4) * (al + 6) + 16, "%d ms" % ms)
            p.end()
            f.save(os.path.join(self.salida, "popup_%s_cinta.png" % nombre))
            q = getattr(self.w, "popup_qml", None)
            if q is not None and q.abierto():
                q.raiz.cerrar(0)
        otra()

    def cuadros(self, nombre, dura=620):
        """Cómo entra o sale, cuadro a cuadro (el nombre lleva los ms de verdad): solo el aviso, que es barato de fotografiar; con la
        ventana entera cada foto tardaba 200 ms. Se guardan al acabar."""
        t0, lista = time.perf_counter(), []

        def otra():
            ms = int(1000 * (time.perf_counter() - t0))
            q = getattr(self.w, "popup_qml", None)
            p = q if q is not None and q.abierto() else getattr(self.w, "popup_abierto", None)
            if p is not None:
                lista.append((ms, p.widget.grabFramebuffer() if hasattr(p, "widget") else p.grab().toImage()))
            if ms < dura:
                QTimer.singleShot(4, otra)
                return
            from PySide6.QtGui import QColor, QImage, QPainter
            for ms, im in lista:
                f = QImage(im.size(), QImage.Format_RGB32)
                f.fill(QColor("#EDEDF1"))
                p = QPainter(f)
                im.setDevicePixelRatio(1.0)
                p.drawImage(0, 0, im)
                p.end()
                f.save(os.path.join(self.salida, "%s_%04d.png" % (nombre, ms)))
        otra()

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
        QTimer.singleShot(ms, hacer)

    def cerrar(self):
        w = self.w
        m, self._menu = getattr(self, "_menu", None), None
        if m is not None:
            m[0].deleteLater()
            return
        p = getattr(w, "popup_abierto", None)
        if p is not None:
            try:
                p.botones[-1].click()
                return
            except Exception:
                if hasattr(p, "_cerrar"):                     # la vista «Cine» no lleva botones
                    p._cerrar(0)
                    return
        q = getattr(w, "popup_qml", None)
        if q is not None and q.abierto() and q.botones:
            q.botones[-1].click()

    def foto(self, nombre):
        f, m = self.w.grab(), getattr(self, "_menu", None)
        if m is not None:
            from PySide6.QtGui import QPainter
            p = QPainter(f)
            p.drawPixmap(m[2], m[1])
            p.end()
        f.save(os.path.join(self.salida, "popup_" + nombre + ".png"))
        import cuenta
        cuenta.anota(self.w, self.salida, "popup_" + nombre)

    def salir(self):
        os._exit(0)

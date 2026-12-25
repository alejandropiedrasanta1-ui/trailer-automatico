# -*- coding: utf-8 -*-
"""ver_isla_trabajo.py - (25-dic) El estilo «Isla» encima de la página de trabajo DE VERDAD, con el evento de muestra «Ana & José» (sin
clientes): las líneas grabadas pasan por la ventana simulada de ver_escena.py, Trabajo.qml las junta por debajo, como en el programa, y se
dibuja Isla. Sin abrir el programa, sin DaVinci, fuera de la pantalla y a su paso (16 ms por cuadro).

  python PROGRAMA/herramientas/ver_isla_trabajo.py ver mide+12 personas-2+10 juez+8 [--cada 1.5]      esos momentos, en una hoja
  python PROGRAMA/herramientas/ver_isla_trabajo.py ver render+30x4                                    cuatro veces más rápido
        momentos: mide ia caras personas oido oye_fin mira_fin gusto dia voces juez juez_fin davinci largo corto vertical dron revisar
        render master final   (con «-2» o «+3» delante de «+segundos»: «personas-2+10» empieza 2 s antes; «render+40+10», 40 después)
  python PROGRAMA/herramientas/ver_isla_trabajo.py ver mide+12 --siempre                              la página de siempre, para comparar
  python PROGRAMA/herramientas/ver_isla_trabajo.py coste mide+6 armar+6 …                             ms de procesador por cuadro: Isla y la de siempre
  python PROGRAMA/herramientas/ver_isla_trabajo.py escenas [dia+11 linea+14 …] [--cada 1] [--video v.mp4]    cada escena de IslaEscena*.qml, sola y a su
        paso, con lo que la muestra dejó en cada momento (rápido: sin la página de siempre). Sin decir cuáles, todas; «fino» = el cambio de paso
  python PROGRAMA/herramientas/ver_isla_trabajo.py casos [--solo nueve,tarde]                         lo raro, con datos inventados: 1 a 9 videos, sin
        fotos, nombres largos, «tarda más», aviso, error, renderizar lo editado…
  Más: --tam 1600x900 · --quieto · --escena oido (en el análisis, solo esa) · --python CÓDIGO (con «isla», «raiz» = Trabajo.qml, en cada foto) · --salida CARPETA"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
FUENTE = os.path.join(PROG, "datos", "pruebas", "presentacion", "fuente")
SALIDA = os.path.join(tempfile.gettempdir(), "ver_isla_trabajo")


# ------------------------------------------------------------------------------------------------ con lo grabado
def _momento(t, horas):
    """«render+40+10x2» -> (evento, segundo del día, segundos, veces)"""
    m = re.match(r"^([a-z_]+?)((?:[-+][\d.]+)?)\+([\d.]+)(?:x([\d.]+))?$", t)
    if not m or m.group(1) not in horas:
        raise SystemExit("momento que no entiendo: «%s» (hay: %s)" % (t, " ".join(horas)))
    ini = horas[m.group(1)] + float(m.group(2) or 0)
    return ("muestra_analisis" if ini < horas["davinci"] else "muestra_armado"), ini, float(m.group(3)), float(m.group(4) or 1)


def dentro(a):
    """Un proceso por evento: lo de ver_muestra (de dónde salen las imágenes), sin escoger la escena, y con Isla encima."""
    sys.path[:0] = [FUENTE, AQUI, os.path.join(AQUI, "capturas_web")]
    import vigila_padre
    vigila_padre.con_mi_padre()                             # (al cortar la prueba, su ventana escondida se va con ella)
    import ver_muestra as vm
    with open(os.path.join(FUENTE, "muestra_horas.json"), encoding="utf-8") as f:
        horas = json.load(f)
    ev = _momento(a.que[0], horas)[0]
    tramos = [_momento(t, horas) for t in a.que]
    clip = "ar_isla" if ev == "muestra_armado" else "an_isla"
    vm.CLIPS[clip] = (ev, "mide", 0.0, 1.0, "", {})
    for c in ("nucleo", "interfaz", "analisis", "armado", "entrega", "herramientas"):
        sys.path.insert(0, os.path.join(PROG, c))
    os.environ.update(TRAILER_DATOS=os.path.join(vm.ESCENAS, ev, "_datos"), TRAILER_LIBERAR="0", TRAILER_AVISOS="0")
    import rutas  # noqa: F401
    import datos_analisis as da
    suyas = {k: getattr(da._Obra, k) for k in ("_director", "_moviola", "_oido", "TIC_S", "RAFAGA_S")}
    vm.preparar(clip, horas, tramos[0][1])
    for k, f in suyas.items():                              # (las escenas, a su turno: como en el programa)
        setattr(da._Obra, k, f)
    import ver_escena as ve
    import barra_qml
    from PySide6.QtCore import Qt, QUrl
    from PySide6.QtGui import QColor
    ve._cielo = lambda w, h, d: None
    de_siempre, hay = barra_qml.TrabajoQML, {}
    fotos = [QUrl.fromLocalFile(x).toString() for x in sorted(glob.glob(os.path.join(PROG, "datos", "pruebas", "redisenos", "comun", "fotos", "boda_*.jpg")))[:5]]

    class ConIsla(de_siempre):
        def __init__(self, padre, *x, **y):
            super().__init__(padre, *x, **y)
            self.debajo, self.widget = self.widget, barra_qml._pieza_qml("Isla.qml", padre)
            self.debajo.resize(padre.size())
            self.debajo.hide()
            self.widget.setClearColor(QColor("#EFEFF2"))
            hay["isla"] = r = self.widget.rootObject()
            r.setProperty("t", self.raiz)
            hay["e"] = e = {"pagina": 0, "trabajo": not a.empieza, "foto": 260, "video": 96, "dron": 4, "carpetas": [{"nombre": "Boda Ana y José", "ruta": "x"}], "nombre": "Ana & José", "fotos": fotos,
                                "salidas": [], "hecho": [], "logo": QUrl.fromLocalFile(os.path.join(PROG, "recursos", "icono_fuente.png")).toString()}
            r.setProperty("e", e)
            if a.abierta:
                r.setProperty("_mano", True)
                r.setProperty("fino", False)

        def pagina(self, si):
            super().pagina(si)
            if a.debajo_quieta:                             # (la de siempre, que no se ve, sin mover nada)
                self.raiz.setProperty("enPagina", False)
    if not a.siempre:
        barra_qml.TrabajoQML = ConIsla

    def leer(archivo):                                      # (con décimas de segundo, como ver_muestra.hacer)
        out = []
        with open(archivo, encoding="utf-8") as f:
            for x in f.read().split("\n"):
                m = re.match(r"^(\d{2}):(\d{2}):(\d{2}(?:\.\d+)?) (.*)$", x)
                if m:
                    out.append((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), m.group(4)))
        return out
    ve.leer_lineas = leer
    ve._minis_grabadas = _minis(vm)
    ventana = ve._ventana_simulada

    def simulada(tx, extra):                                # (quien lee la página en las fotos: también Isla)
        return ventana(tx, extra)
    ve._ventana_simulada = simulada
    texto = ",".join("%s+%g%s" % (time.strftime("%H:%M:%S", time.gmtime(i)), s, "x%g" % v if v != 1 else "") for _e, i, s, v in tramos)
    codigo = a.python.replace("isla.", "HAY['isla'].") if a.python else ""
    if a.empieza:                                           # (a la primera foto, «Empezar»: las siguientes son el cambio, cuadro a cuadro)
        codigo = "HAY['e'].get('trabajo') or HAY['isla'].setProperty('e', dict(HAY['e'], trabajo=True)); HAY['e']['trabajo'] = True\n" + codigo
    ns = argparse.Namespace(nombre=os.path.join(vm.ESCENAS, ev), mas=[], dia="", de="00:00:00", a="23:59:59", tramos=texto, fotos="0.3" if a.empieza else "", cada=0.0 if a.coste or a.empieza else a.cada,
                            video=a.video, tam=a.tam, dpr=a.dpr, cps=30, ancho=1280, sin="", quieto=a.quieto, escena=a.escena, espera=False, rearmado=False, lineas="",
                            salida=a.salida, coste=a.coste, evento="Ana & José", versiones="", base="", recorte="", python=codigo, fluidez="", pantalla=False, como="",
                            dentro="")
    if codigo:
        import builtins
        builtins.HAY = hay
    from PySide6.QtQml import QQmlEngine  # noqa: F401
    motor_de = barra_qml.motor_qml

    def con_avisos(*x, **y):
        m = motor_de(*x, **y)
        if m is not None and "avisos" not in hay:
            hay["avisos"] = set()

            def dice(ws):
                for w in ws:
                    s = w.toString()
                    if s not in hay["avisos"]:
                        hay["avisos"].add(s)
                        print("QML", s, flush=True)
            m.warnings.connect(dice)
        return m
    barra_qml.motor_qml = con_avisos
    _ = Qt
    ve._repetir(ns)


def _minis(vm):
    """Las miniaturas del material, de muestra.cuadro (lo mismo que hace ver_muestra.hacer)."""
    mu = vm.mu

    def minis(donde, _items):
        import miniaturas
        de = {t["ruta"]: t for t in mu.TOMAS}
        de.update({mu.RUTAS + "\\" + t["largo"]: t for t in mu.TOMAS})
        carpeta = os.path.join(donde, "_datos", "miniaturas_muestra")
        os.makedirs(carpeta, exist_ok=True)

        def varias(pedidos, *_x, **_y):
            out = {}
            for p in pedidos:
                t = de.get(p[0]) if p else None
                if t:
                    f = os.path.join(carpeta, "mini_%d.jpg" % t["i"])
                    if not os.path.isfile(f):
                        mu.guardar(mu.cuadro(t, t["dur"] * 0.45, 640), f, 90)
                    out[p[0]] = f
            return out
        miniaturas.varias = varias
    return minis


def fuera(a, mas=()):
    """Corre cada evento en su proceso y devuelve lo que dijeron."""
    with open(os.path.join(FUENTE, "muestra_horas.json"), encoding="utf-8") as f:
        horas = json.load(f)
    dichos = []
    for ev in ("muestra_analisis", "muestra_armado"):
        suyos = [t for t in a.que if _momento(t, horas)[0] == ev]
        if not suyos:
            continue
        orden = [sys.executable, os.path.abspath(__file__), a.modo] + suyos + ["--dentro", "--tam", a.tam, "--dpr", str(a.dpr), "--cada", str(a.cada), "--salida", a.salida] + \
            (["--siempre"] if a.siempre else []) + (["--quieto"] if a.quieto else []) + (["--debajo-quieta"] if a.debajo_quieta else []) + (["--abierta"] if a.abierta else []) + (["--empieza"] if a.empieza else []) + (["--python", a.python] if a.python else []) + \
            (["--video", a.video] if a.video else []) + (["--escena", a.escena] if a.escena else []) + list(mas)
        r = subprocess.run(orden, capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        dichos += [x for x in (r.stdout + "\n" + r.stderr).split("\n") if x.strip()]
    return dichos


def hoja(rutas, destino, cols=4, an=480):
    from PIL import Image, ImageDraw, ImageFont
    if not rutas:
        return
    ims = [Image.open(r).convert("RGB") for r in rutas]
    al = int(an * ims[0].height / ims[0].width)
    h = Image.new("RGB", (cols * (an + 6) + 6, -(-len(ims) // cols) * (al + 6) + 6), (90, 90, 90))
    d, f = ImageDraw.Draw(h), ImageFont.truetype("seguisb.ttf", 15)
    for j, (im, r) in enumerate(zip(ims, rutas)):
        x, y = 6 + j % cols * (an + 6), 6 + j // cols * (al + 6)
        h.paste(im.resize((an, al), Image.LANCZOS), (x, y))
        d.text((x + 46, y + 5), re.sub(r"^muestra_\w+?_|\.jpg$", "", os.path.basename(r)), font=f, fill=(210, 40, 40))
    h.save(destino, quality=88)
    print(destino, h.size)


# ------------------------------------------------------------------------------------------------ cada escena, sola
MUESTRA = os.path.join(PROG, "datos", "pruebas", "isla_motion", "muestra")      # dato_HHMMSS.json: todo lo que la página tenía en ese momento
# escena -> (momento guardado, lo que hay que cambiarle, segundos)
SOLAS = {"empieza": ("110006", {}, 5.2), "mide": ("110006", {}, 11.4), "caras": ("110602", {}, 9), "mira": ("110600", {"escena": "mira"}, 7), "oye": ("110741", {"escena": "oido"}, 9), "voz": ("111846", {}, 5), "dia": ("111537", {}, 11),
         "duelo": ("111525", {}, 6), "cambio": ("112231", {}, 6), "caras1": ("110602", {}, 5), "depie": ("112515", {}, 5), "juez": ("112231", {}, 9), "hilo": ("112231", {}, 8), "iris": ("112305", {}, 6), "carpetas": ("112305", {}, 6), "linea": ("112454", {}, 15), "encuadra": ("112509", {}, 5), "limpia": ("112509", {}, 5), "estable": ("112509", {}, 5.5), "intro": ("112509", {}, 8.5), "titulo": ("112509", {}, 5), "mezcla": ("112509", {}, 8), "capas": ("112509", {}, 9), "revisa": ("112609", {}, 7),
         "fino": ("112609", {}, 4.6), "revela": ("113000", {}, 9), "nivel": ("113220", {}, 5), "final": ("113444", {}, 7), "fallo": ("113444", {}, 3.4), "cancela": ("113444", {}, 3.4)}


def escenas(a):
    import ctypes
    if not glob.glob(os.path.join(MUESTRA, "dato_*.json")):
        raise SystemExit("Falta lo que la muestra tenía en cada momento (%s): lo guarda isla_motion/entera.py, llamado con --python desde «ver»." % MUESTRA)
    for c in ("nucleo", "interfaz", "herramientas", os.path.join("herramientas", "capturas_web")):
        sys.path.insert(0, os.path.join(PROG, c))
    import vigila_padre
    vigila_padre.con_mi_padre()
    os.environ.update(TRAILER_LIBERAR="0", TRAILER_AVISOS="0")
    import rutas  # noqa: F401
    import ver_isla as vi
    import PySide6
    from PySide6.QtCore import QEventLoop, Qt, QUrl, QVariantAnimation
    from PySide6.QtGui import QColor, QFont, QImage
    from PySide6.QtQml import QQmlComponent, QQmlExpression, qmlContext
    from PySide6.QtQuickWidgets import QQuickWidget
    from PySide6.QtWidgets import QApplication, QWidget
    app = QApplication.instance() or QApplication([])
    app.setFont(QFont("Segoe UI Variable Display"))
    padre = QWidget()                                       # (fuera de la pantalla: ni se ve ni quita el foco)
    padre.setAttribute(Qt.WA_DontShowOnScreen, True)
    q = QQuickWidget(padre)
    motor, avisos = q.engine(), []
    motor.warnings.connect(lambda ws: avisos.extend(w.toString() for w in ws))
    motor.rootContext().setContextProperty("quieto", a.quieto)
    motor.rootContext().setContextProperty("pulido", {})
    comp = QQmlComponent(motor)
    comp.setData(vi.FALSO.replace(b"property var de:", b"property bool cancelarActivo: true; property string cancelarTexto: \"\"; property int repetirN: 0; property var de:"), QUrl())
    falso = comp.create()
    q.setResizeMode(QQuickWidget.SizeRootObjectToView)
    q.setClearColor(QColor("#EFEFF2"))
    w, h = (int(x) for x in a.tam.split("x"))
    q.resize(w, h)
    padre.resize(w, h)
    q.setSource(QUrl.fromLocalFile(os.path.join(a.qml or os.path.join(PROG, "interfaz", "qml"), "Isla.qml")))
    r = q.rootObject()
    if r is None:
        print("\n".join(x.toString() for x in q.errors()))
        return 1
    r.setProperty("familia", "Segoe UI Variable Display")
    padre.show()
    # el tiempo, a pasos de 16 ms (como ver_escena.py)
    d = ctypes.WinDLL(os.path.join(os.path.dirname(PySide6.__file__), "Qt6Core.dll"))
    inst = getattr(d, "?instance@QUnifiedTimer@@SAPEAV1@XZ")
    inst.restype = ctypes.c_void_p
    reloj = inst()
    parejo, paso = getattr(d, "?setConsistentTiming@QUnifiedTimer@@QEAAX_N@Z"), getattr(d, "?updateAnimationTimers@QUnifiedTimer@@QEAAXXZ")
    parejo.argtypes, parejo.restype, paso.argtypes, paso.restype = [ctypes.c_void_p, ctypes.c_bool], None, [ctypes.c_void_p], None
    parejo(reloj, True)
    sonda = QVariantAnimation()
    sonda.setStartValue(0.0)
    sonda.setEndValue(1.0)
    sonda.setDuration(2 ** 30)
    sonda.start()

    def avanza():
        antes = sonda.currentTime()
        paso(reloj)
        app.processEvents(QEventLoop.AllEvents, 4)
        return (sonda.currentTime() - antes) / 1000.0

    # lo que la muestra no trae grabado (el juez cuadro a cuadro, lo que cambia por otra y los planos de la revisión), con sus mismas fotos
    def inventa(nombre, j):
        with open(os.path.join(MUESTRA, "dato_112400.json"), encoding="utf-8") as f:
            fs = [u for u in (json.load(f)["da"]["fotos"]["30min"]) if u]
        da = dict(puesto["da"])
        notas = [(9, ""), (3, "movida"), (8, ""), (10, "")]
        if nombre == "revela":
            da["render"] = dict(da["render"], p=min(1.0, 0.27 + 0.028 * j))
        elif nombre == "mezcla":
            d = json.loads(json.dumps(da["lineas"]["1min"]))
            d["encima"] = dict(d["encima"], voces=[{"a": 11, "b": 17}, {"a": 30, "b": 38}, {"a": 47, "b": 51}])
            da["lineas"] = {"1min": d}
        elif nombre == "juez":
            da.update(fase="juez", adelanto=True, cuadros=[{"id": i + 1, "u": fs[(i * 7 + 3) % len(fs)], "n": notas[i % 4][0], "v": notas[i % 4][1]} for i in range(j + 1)])
        elif nombre == "cambio":
            da.update(fase="juez", adelanto=True, cambios=[{"id": 1, "ua": fs[31], "ub": fs[12], "v": "algo delante"}])
        elif nombre == "revisa":
            da["vistos"] = {"VIDEO DRON": {}, "1min": {str(i): [i % 5 != 3, fs[(i * 5 + 2) % len(fs)]] for i in range(12)}}
            da["revisar"] = {"videos": [{"e": "1min", "s": "mira"}]}
        falso.setProperty("datosArmado", da)

    def di(js):
        e = QQmlExpression(qmlContext(r), r, js)
        v = e.evaluate()
        if e.hasError():
            print("QML", e.error().toString())
        return v
    sala = dict(vi.SALA, trabajo=True, nombre="Ana & José")
    r.setProperty("t", falso)
    puesto = {}

    def pon(momento, cambios):
        if puesto.get("m") != momento:
            puesto["m"] = momento
            falso.setProperty("final", "")
            with open(os.path.join(MUESTRA, "dato_%s.json" % momento), encoding="utf-8") as f:
                x = json.load(f)
            for k, v in (("de", x.get("de") or {}), ("fotos", x["fotos"]), ("versiones", x["versiones"]), ("eventos", x["ev"]), ("eta", x["eta"]), ("progreso", x["progreso"]),
                         ("datosArmado", x["da"]), ("datosAnalisis", dict(x["an"], **cambios)), ("pasos", x["pasos"]), ("finalTexto", x["finalTexto"]), ("final", x["final"])):
                falso.setProperty(k, v)
            puesto["da"] = x["da"]
        r.setProperty("e", sala)
        di("tr.sola = true")
    foto = lambda: q.grabFramebuffer().convertToFormat(QImage.Format_RGB32)
    que = []
    for t in a.que or list(SOLAS):
        m = re.match(r"^(\w+?)(?:\+([\d.]+))?$", t)
        if not m or m.group(1) not in SOLAS:
            raise SystemExit("escena que no entiendo: «%s» (hay: %s)" % (t, " ".join(SOLAS)))
        que.append((m.group(1), float(m.group(2) or SOLAS[m.group(1)][2])))
    # el video: cada cuadro a un archivo y al final se juntan (con el equipo cargado, un ffmpeg esperando cuadros por el tubo se iba a la mitad)
    video, cps, rutas_f = (tempfile.mkdtemp(prefix="ver_isla_") if a.video else None), 30, []
    van = [0]

    def guarda():
        foto().scaledToWidth(1280, Qt.SmoothTransformation).save(os.path.join(video, "%06d.jpg" % van[0]), "JPG", 96)
        van[0] += 1
    por_ms = 0.0
    if a.coste:
        sys.path.insert(0, AQUI)
        import ver_escena as ve
        por_ms = ve._ciclos_por_ms()
    for nombre, dura in que:
        momento, cambios, _s = SOLAS[nombre]
        pon(momento, cambios)
        r.setProperty("_mano", nombre != "empieza")
        if nombre == "caras1":                               # quien celebra es una sola persona (un XV)
            with open(os.path.join(MUESTRA, "dato_%s.json" % momento), encoding="utf-8") as f:
                x = json.load(f)["an"]
            falso.setProperty("datosAnalisis", dict(x, personas=dict(x["personas"], protas=1, id=7)))
            puesto["m"] = ""
        if nombre == "empieza":
            r.setProperty("e", dict(sala, trabajo=False))
            falso.setProperty("progreso", 0.0)
        elif nombre in ("fallo", "cancela"):
            falso.setProperty("finalTexto", "DaVinci se cerró. Lo armado está guardado." if nombre == "fallo" else "Cancelado: lo ya armado sigue en DaVinci")
            falso.setProperty("versiones", [])
            falso.setProperty("final", "")
            r.setProperty("fino", True)
            r.setProperty("e", sala)
            for _ in range(70 if not van[0] else 45):
                avanza()
                if video and _ % 2:
                    guarda()
            falso.setProperty("final", "error")
        if nombre in ("juez", "cambio", "revisa", "mezcla", "revela"):
            inventa(nombre, 0)
        if nombre in ("fino", "empieza", "fallo", "cancela"):
            if nombre == "fino" and not van[0]:
                r.setProperty("fino", False)
        elif nombre != "final":
            r.setProperty("fino", False)
            for _ in range(75 if not van[0] else 2):
                avanza()
            time.sleep(0.05)
            di("tr._usados = ({}); tr._pon('%s')" % {"cambio": "duelo", "caras1": "caras", "depie": "encuadra"}.get(nombre, nombre))
        t, sig, sv, k = 0.0, a.cada * 0.5, 0.0, 0
        costes = []
        while t < dura:
            if por_ms:
                c0 = ve._ciclos()
                t += avanza()
                q.grabFramebuffer()
                costes.append((ve._ciclos() - c0) / por_ms)
                continue
            t += avanza()
            k += 1
            if nombre == "empieza" and k in (75, 250):       # se pulsa Empezar; y, un rato después, la pieza se abre
                r.setProperty("e", sala)
                r.setProperty("fino", k == 75)
            if nombre == "mide" and k in (225, 450):         # las siguientes tomas, cada una con otra de sus medidas
                with open(os.path.join(MUESTRA, "dato_%s.json" % ("110323" if k == 225 else "110326")), encoding="utf-8") as f:
                    x = json.load(f)
                falso.setProperty("de", x["de"])
                falso.setProperty("datosAnalisis", x["an"])
            if nombre == "revela" and k % 30 == 0:
                inventa(nombre, k // 30)
            if nombre == "juez" and k % 150 == 0:
                inventa(nombre, k // 150)
            if nombre == "fino" and k == 40:            # acaba un paso y empieza otro
                x = json.load(open(os.path.join(MUESTRA, "dato_112701.json"), encoding="utf-8"))
                r.setProperty("fino", True)
                falso.setProperty("pasos", x["pasos"])
                falso.setProperty("datosArmado", x["da"])
                falso.setProperty("progreso", x["progreso"])
                puesto["m"] = ""
            if k < 40 and k % 4 == 0:
                time.sleep(0.02)                         # (las fotos se leen a su paso de verdad)
            if a.video:
                if t >= sv:
                    sv += 1.0 / cps
                    guarda()
            elif t >= sig:
                sig += a.cada
                f = os.path.join(a.salida, "%s_%05.1f.jpg" % (nombre, t))
                foto().save(f, "JPG", 90)
                rutas_f.append(f)
        if costes:
            costes = costes[2:]
            print("coste %-9s ms por cuadro: mitad %4.1f · 95 %% %4.1f · peor %4.1f" % (nombre, sorted(costes)[len(costes) // 2], sorted(costes)[int(len(costes) * 0.95)], max(costes)), flush=True)
    if video:
        ruta = a.video if os.path.isabs(a.video) else os.path.join(a.salida, a.video)
        for _ in range(3):
            if subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-framerate", str(cps), "-i", os.path.join(video, "%06d.jpg"), "-vf", "scale=1280:-2", "-c:v", "libx264",
                               "-preset", "veryfast", "-crf", "19", "-threads", "3", "-pix_fmt", "yuv420p", "-movflags", "+faststart", ruta], creationflags=0x08000000 if os.name == "nt" else 0).returncode == 0:
                break
        shutil.rmtree(video, ignore_errors=True)
        print("video", ruta, "%.1f s" % (van[0] / cps))
    print("\n".join(sorted(set(avisos)))[:3500] or "sin avisos de QML")
    if rutas_f:
        hoja(rutas_f, os.path.join(a.salida, "hoja.jpg"), a.cols)
    return 0


# ------------------------------------------------------------------------------------------------ lo raro, inventado
def casos(a):
    sys.path[:0] = [AQUI, os.path.join(AQUI, "capturas_web")]
    import vigila_padre
    vigila_padre.con_mi_padre()
    import ver_isla as vi
    F, B, PASOS = vi.F, vi.B, vi.PASOS
    fa = {"30min": [F(B[(i * 5) % 12]) for i in range(30)]}
    li = {"30min": {"clips": [{"a": i * 3, "b": i * 3 + 1.5 + (i * 7 % 5)} for i in range(30)]}}

    def videos(*vs):
        """(etiqueta, nombre corto, de pie, cuántos cuadros)"""
        return dict(versiones=[{"etq": e, "corto": c, "estado": "listo"} for e, c, _v, _n in vs],
                    datosArmado={"final": [{"e": e, "vertical": v, "cuadros": [F(B[(i * 3 + j) % 12]) for j in range(n)]} for i, (e, c, v, n) in enumerate(vs)]})
    H = ("1min", "1 min", False, 3), ("3min", "3 min", False, 2), ("HORIZONTAL 2 HORIZONTAL", "Horizontal 2", False, 2), ("15min", "15 min", False, 2), ("30min", "30 min", False, 3)
    V = ("VERTICAL 1min", "Vertical 1 min", True, 2), ("VERTICAL AUTOMATICO 1", "Automático 1", True, 1), ("VERTICAL VERTICAL 2", "Vertical 2", True, 1)
    D = (("VIDEO DRON", "Dron", False, 1),)
    fin = dict(pasos=PASOS(5), progreso=1, eta="", eventos={}, datosAnalisis={}, final="ok", finalTexto="")
    largo = [dict(p, nombre={"armar": "Abrir DaVinci Resolve", "render": "Renderizar lo editado"}.get(p["clave"], p["nombre"])) for p in PASOS(1)]
    T = {
        "uno": dict(fin, **videos(H[0])), "uno_pie": dict(fin, **videos(V[0])), "dos": dict(fin, **videos(H[0], V[0])), "tres": dict(fin, **videos(H[0], H[4], V[0])),
        "tres_pie": dict(fin, **videos(*V)), "cinco": dict(fin, **videos(H[0], H[2], H[4], V[0], D[0])), "seis_h": dict(fin, **videos(*(H + D))),
        "nueve": dict(fin, **videos(*(H + V + D))), "sin_cuadros": dict(fin, **dict(videos(H[0], H[4], V[0]), datosArmado={}, fotos=[])),
        "aviso": dict(fin, **dict(videos(H[0], H[4]), final="aviso", finalTexto="2 de 3 videos salieron")),
        "error": dict(vi.TRAB["error"]), "cancelado": dict(vi.TRAB["error"], finalTexto="Cancelado: lo ya armado sigue en DaVinci"),
        "error_largo": dict(vi.TRAB["error"], finalTexto="No se pudo armar «TRAILER FINAL MARÍA FERNANDA Y JOSÉ LUIS (30 MIN)»: DaVinci Resolve no contestó en 3 minutos y se cerró. Revisa que tenga la licencia Studio activa y vuelve a intentarlo."),
        "tarde": dict(vi.TRAB["armar"], eta="Está tardando más de lo pensado"), "tarde_fino": dict(vi.TRAB["armar"], eta="Está tardando más de lo pensado"),
        "terminando": dict(vi.TRAB["armar"], pasos=PASOS(4), eta="Terminando…"), "sin_nada": dict(vi.TRAB["armar"], datosArmado={}, eventos={}, fotos=[], eta="", progreso=0),
        "largo_fino": dict(vi.TRAB["armar"], pasos=PASOS(4)), "largo": dict(vi.TRAB["armar"], pasos=largo, eventos=dict(vi.TRAB["armar"]["eventos"], avisos=[{"t": "«30 min»: tres planos repetidos, quedó uno por mirar", "n": 1}])),
        "juez_bien": dict(vi.TRAB["armar"], datosArmado={"fase": "juez", "cuadros": [{"id": 1, "u": F("boda_11"), "n": 9, "v": ""}]}),
        "voz": dict(vi.TRAB["analizar"], datosAnalisis={"escena": "voz", "vozya": {"id": 4, "foto": F("boda_17"), "pal": "Prometo cuidarte todos los días de mi vida".split()}}),
        "juez_mal": dict(vi.TRAB["armar"], datosArmado={"fase": "juez", "cuadros": [{"id": 2, "u": F("boda_03"), "n": 3, "v": "movida"}]}),
        "cancelando": dict(vi.TRAB["armar"], cancelarActivo=False, cancelarTexto="Cancelando…"), "cancelando_fino": dict(vi.TRAB["armar"], cancelarActivo=False, cancelarTexto="Cancelando…"),
        "sin_archivo": dict(fin, **dict(videos(H[0]), versiones=[{"etq": "1min", "corto": "1 min", "estado": "listo", "ruta": False, "texto": "Armada en DaVinci"}])),
        "ninguno": dict(fin, final="aviso", finalTexto="0 de 3 videos salieron", versiones=[], datosArmado={}), "empieza": dict(vi.TRAB["armar"], pasos=PASOS(9), eta="", progreso=0, datosArmado={}, eventos={}),
        "render": dict(vi.TRAB["armar"], pasos=PASOS(3), datosArmado={"render": {"e": "30min", "p": .43, "hechos": []}, "fotos": fa, "lineas": li, "actual": "30min"})}
    for x in T.values():                                    # (lo de un caso no se queda para el siguiente)
        x.setdefault("cancelarActivo", True)
        x.setdefault("cancelarTexto", "Cancelar")
    vi.FALSO = vi.FALSO.replace(b"property var de:", b"property bool cancelarActivo: true; property string cancelarTexto: \"\"; property int repetirN: 0; property var de:")
    vi.TRAB.update(T)
    sala = dict(vi.SALA, trabajo=True)
    fino = ("tarde_fino", "largo_fino", "cancelando_fino")
    vi.MODOS.clear()
    vi.MODOS.update({k: (dict(sala, fotos=[]) if k in ("sin_nada", "sin_cuadros") else sala, k, {"fino": k in fino} if not T[k].get("final") else {}) for k in T})
    sys.argv = ["ver_isla.py", "hoja", "--tam", a.tam, "--salida", a.salida] + (["--solo", a.solo] if a.solo else []) + (["--quieto"] if a.quieto else [])
    return vi.main()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modo", choices=["ver", "coste", "casos", "escenas"])
    ap.add_argument("que", nargs="*")
    ap.add_argument("--cada", type=float, default=1.5)
    ap.add_argument("--tam", default="1600x900")
    ap.add_argument("--dpr", type=float, default=1.0)
    ap.add_argument("--solo", default="")
    ap.add_argument("--siempre", action="store_true", help="la página de siempre, sin Isla")
    ap.add_argument("--abierta", action="store_true", help="la pieza abierta desde el principio")
    ap.add_argument("--empieza", action="store_true", help="desde la sala: a los 0,3 s se pulsa Empezar; con --video e.mp4, el cambio cuadro a cuadro")
    ap.add_argument("--quieto", action="store_true")
    ap.add_argument("--debajo-quieta", action="store_true", help="la página de siempre, tapada, sin mover nada (para medir lo que cuesta)")
    ap.add_argument("--python", default="")
    ap.add_argument("--escena", default="", help="en el análisis, solo esa: moviola caras oido mira mural mejor voz gusto dia nombres")
    ap.add_argument("--video", default="")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--salida", default=SALIDA)
    ap.add_argument("--qml", default="", help="con «escenas»: otra carpeta de qml (la de antes, para comparar lo que cuesta)")
    ap.add_argument("--dentro", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--coste", action="store_true", help="con «escenas»: lo que cuesta cada cuadro, sin guardar nada")
    a = ap.parse_args()
    a.salida = os.path.abspath(a.salida)
    os.makedirs(a.salida, exist_ok=True)
    if a.modo == "casos":
        return casos(a)
    if a.modo == "escenas":
        return escenas(a)
    if not a.que:
        ap.error("di qué momentos: ver mide+12 render+10")
    if a.dentro:
        a.coste = a.modo == "coste"
        return dentro(a)
    if a.modo == "coste":
        for si in (False, True):
            a.siempre = si
            print("== La página de siempre" if si else "== Isla")
            print("\n".join(x for x in fuera(a) if x.startswith(("coste", "QML", "Traceback", "FALLO")) or "Error" in x))
        return 0
    for x in glob.glob(os.path.join(a.salida, "muestra_*.jpg")):
        os.remove(x)
    d = fuera(a)
    print("\n".join(x for x in d if not x.startswith("foto "))[-3500:])
    hoja([x[5:].strip() for x in d if x.startswith("foto ")], os.path.join(a.salida, "hoja.jpg"), a.cols)
    return 0


_ = shutil
if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main())

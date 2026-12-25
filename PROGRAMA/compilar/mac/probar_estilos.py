# -*- coding: utf-8 -*-
"""probar_estilos.py - (25-dic, la persona: «abre un agente para ver que funciona en Mac») Los dos estilos de la ventana, «Isla» y el de
siempre, en una Mac: que se pinten, se muevan, se estiren, se minimicen, se agranden y se cierren, y una foto de cada cosa.

  python3 PROGRAMA/compilar/mac/probar_estilos.py                                        con el código (hace falta PySide6)
  python3 PROGRAMA/compilar/mac/probar_estilos.py --programa <x.app | x.dmg>            con el programa compilado
  --salida <carpeta>    donde deja resultado.txt y las fotos (por defecto, prueba/estilos)
  --solo isla,retina    solo esas (isla, clasico, retina, recorrido, abrir, primera)

  isla · clasico   la ventana con ese estilo, con el ratón de verdad (guion_mac.py)
  retina           las dos a doble escala, como en la pantalla de una Mac de la persona (la de GitHub es de 1024×768 sin Retina)
  recorrido        el de capturas_web/guion_isla.py: del estilo de siempre a Isla, sus páginas, soltar un evento y volver
  abrir            (solo código) si al abrir parpadea y cuánto se va en buscar una letra que no hay: como está y con los dos remedios
                   (LANZAR, MAC_PARCHE=1); nada más informa
  primera          (solo compilado) abrirlo tal cual, como la primera vez que lo abre la persona, con cada estilo

El programa compilado no trae las herramientas: se prueba una COPIA con el guion dentro (Contents/Frameworks/medir_fluidez.py, el gancho
de siempre de trailer_xv.py); «primera» usa la suya, sin tocar. Nada toca los datos de la persona: van aparte (TRAILER_DATOS).
Sale con 1 si algo falla."""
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
PROG = os.path.dirname(os.path.dirname(AQUI))
WEB = os.path.join(PROG, "herramientas", "capturas_web")
INFORMES = os.path.expanduser("~/Library/Logs/DiagnosticReports")
ETIQUETA = "com.cinemaproductions.trailerautomatico.actualizar"
LANZAR = """
import os, sys
sys.path[:0] = [%(aqui)r, %(web)r, os.path.join(%(prog)r, "interfaz")]
import guion_mac
sys.modules["medir_fluidez"] = guion_mac
from PySide6.QtWidgets import QWidget
muestra = QWidget.show


def ver(w):                                          # desde que sale: el guion llega un poco después
    muestra(w)
    if type(w).__name__ == "Ventana" and not hasattr(w, "_rehecha"):
        w._rehecha = guion_mac.Rehecha(w)


QWidget.show = ver
ruta = os.path.join(%(prog)r, "interfaz", "trailer_xv.py")
sys.argv = [ruta]
if os.environ.get("MAC_PARCHE") == "1":
    # dos remedios a prueba, sin tocar el programa: que la ventana nazca ya compuesta por la tarjeta (el _ancla_rhi de Windows) y que cada
    # pieza QML nazca con la letra de la ventana («Segoe UI», la de fábrica, no existe en la Mac y Qt recorre todas las que hay)
    import types
    from PySide6.QtQuickWidgets import QQuickWidget
    pone = QQuickWidget.setSource

    def con_letra(q, url):
        if q.parentWidget() is not None:
            q.setInitialProperties({"familia": q.parentWidget().font().family()})
        pone(q, url)
    QQuickWidget.setSource = con_letra
    with open(ruta, encoding="utf-8") as f:
        s = f.read()
    si = 'if rutas.ES_WIN and os.environ.get("TRAILER_RHI") != "0":'
    if s.count(si) != 1:
        print("NOTA: ya no está la línea del ancla en trailer_xv.py", flush=True)
    m = sys.modules["trailer_xv"] = types.ModuleType("trailer_xv")
    m.__file__ = ruta
    exec(compile(s.replace(si, "if True:"), ruta, "exec"), m.__dict__)
    m.main()
else:
    import trailer_xv
    trailer_xv.main()
"""


class Prueba:
    def __init__(self, salida, zona):
        self.salida, self.zona, self.n, self.mal = salida, zona, 0, 0
        os.makedirs(salida, exist_ok=True)
        self.res = os.path.join(salida, "resultado.txt")
        open(self.res, "w").close()

    def di(self, que, texto):
        linea = "%-6s %s" % (que, texto)
        print(linea, flush=True)
        with open(self.res, "a", encoding="utf-8") as f:
            f.write(linea + "\n")

    def entorno(self, nombre, **mas):
        self.n += 1
        datos = os.path.join(self.zona, "datos_%d_%s" % (self.n, nombre))
        os.makedirs(os.path.join(datos, "analisis"))
        with open(os.path.join(datos, "analisis", "estado_programa.json"), "w", encoding="utf-8") as f:
            json.dump({"renderizar": False}, f)
        env = {k: v for k, v in os.environ.items() if k not in ("TRAILER_ESTILO", "QT_SCALE_FACTOR")}
        env.update(TRAILER_DATOS=datos, TRAILER_BASE=os.path.join(self.zona, "trabajo_%d" % self.n), TRAILER_LIBERAR="0", TRAILER_AVISOS="0",
                   TRAILER_VISION_MODELO="ninguno", TRAILER_IA_DESCARGA="0", TRAILER_ADELANTAR_DAVINCI="0", TRAILER_SIN_DAVINCI="1",
                   TRAILER_NO_ESCRIBIR_MATERIAL="1", PYTHONIOENCODING="utf-8", MAC_NOMBRE=nombre)
        env.update({k: str(v) for k, v in mas.items() if v is not None})
        return env, datos

    def informes(self, desde, nombre):
        """Las caídas que anotó macOS desde ese momento: el motivo y las primeras funciones."""
        for f in glob.glob(os.path.join(INFORMES, "*.ips")):
            try:
                if os.path.getmtime(f) < desde - 1 or not os.path.basename(f).lower().startswith(("trailerautomatico", "python")):
                    continue
                with open(f, encoding="utf-8", errors="replace") as a:
                    b = json.loads(a.read().split("\n", 1)[1])
                im, hilo = b.get("usedImages", []), next((t for t in b.get("threads", []) if t.get("triggered")), {})
                pila = ["%s:%s" % (im[x["imageIndex"]].get("name", "?") if x.get("imageIndex", -1) < len(im) else "?", x.get("symbol", "?")) for x in hilo.get("frames", [])[:12]]
                e = b.get("exception", {})
                self.di("FALLA", "%s: se cayó: %s %s < %s" % (nombre, e.get("type"), e.get("signal"), " < ".join(pila)))
                shutil.copy2(f, self.salida)
            except Exception as ex:
                self.di("NOTA", "%s: hay un informe de caída que no se pudo leer (%s: %s)" % (nombre, os.path.basename(f), ex))

    def correr(self, orden, nombre, tope=240, **mas):
        """Abre la ventana con el guion y espera a que se cierre sola. Lo que apuntó va a resultado.txt."""
        env, datos = self.entorno(nombre, **mas)
        suya = os.path.join(self.salida, "_" + nombre)
        env["TRAILER_MEDIR_FLUIDEZ"] = suya
        ini = time.time()
        with open(os.path.join(self.salida, nombre + "_salida.txt"), "w", encoding="utf-8") as log:
            p = subprocess.Popen(orden, env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            try:
                cod = p.wait(timeout=tope)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
                cod = "no terminó en %d s" % tope
        fin = time.time()
        apuntes = os.path.join(suya, "resultado.txt")
        lineas = open(apuntes, encoding="utf-8").read().splitlines() if os.path.isfile(apuntes) else []
        if nombre == "recorrido":                    # guion_isla.py dice «BIEN» y «MAL»
            with open(os.path.join(self.salida, nombre + "_salida.txt"), encoding="utf-8", errors="replace") as f:
                lineas = ["%-6s recorrido: %s" % ("OK" if x[:4] == "BIEN" else "FALLA", x[6:].strip()) for x in f.read().splitlines() if x.startswith(("BIEN  ", "MAL   "))]
        for x in lineas:
            self.di(*x.split(None, 1))
        if not lineas:
            self.di("FALLA", "%s: la ventana no llegó a mirarse (código %s): %s" % (nombre, cod, self.cola(nombre)))
        cierra = os.path.join(suya, "cierra.txt")
        if os.path.isfile(cierra):                   # la cerró el guion con el botón: ¿se fue sola y bien?
            tardo = fin - float(open(cierra).read())
            self.di("OK" if cod == 0 else "FALLA", "%s: al cerrarla, el programa termina (código %s, %.1f s)" % (nombre, cod, tardo))
        elif lineas and cod not in (0, 1):
            self.di("FALLA", "%s: terminó mal (código %s): %s" % (nombre, cod, self.cola(nombre)))
        for f in sorted(os.listdir(suya)) if os.path.isdir(suya) else []:
            if f.endswith((".png", ".jpg")):
                shutil.move(os.path.join(suya, f), os.path.join(self.salida, f if f.startswith(nombre) else "%s_%s" % (nombre, f)))
        shutil.rmtree(suya, ignore_errors=True)
        self.registro(datos, nombre)
        time.sleep(1.5)                              # (macOS escribe el informe un poco después)
        self.informes(ini, nombre)

    def cola(self, nombre):
        with open(os.path.join(self.salida, nombre + "_salida.txt"), encoding="utf-8", errors="replace") as f:
            return " / ".join(f.read().strip().splitlines()[-4:])[-400:]

    def registro(self, datos, nombre):
        for r in glob.glob(os.path.join(datos, "**", "registro.log"), recursive=True):
            shutil.copy2(r, os.path.join(self.salida, nombre + "_registro.log"))
            with open(r, encoding="utf-8", errors="replace") as f:
                malas = [x.strip() for x in f if "Traceback" in x or "  ERROR " in x or "no cargó" in x or "Isla: «" in x]
            if malas:
                self.di("FALLA", "%s: el registro tiene %d error(es): %s" % (nombre, len(malas), malas[0][:220]))
            else:
                self.di("OK", "%s: registro sin errores" % nombre)
            with open(r, encoding="utf-8", errors="replace") as f:
                letra = [int(x) for x in re.findall(r"Populating font family aliases took (\d+) ms", f.read())]
            if letra:
                self.di("NOTA", "%s: buscó una letra que no hay %d %s (%d ms)" % (nombre, len(letra), "vez" if len(letra) == 1 else "veces", sum(letra)))

    def primera(self, app, estilo):
        """El programa sin tocar, abierto como lo abre la persona la primera vez: que siga en pie, su foto y que se cierre."""
        nombre = "primera_" + estilo
        env, datos = self.entorno(nombre, TRAILER_ESTILO=estilo)
        ini = time.time()
        with open(os.path.join(self.salida, nombre + "_salida.txt"), "w", encoding="utf-8") as log:
            p = subprocess.Popen([ejecutable(app)], env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        for s in (4, 12):
            time.sleep(max(0.0, s - (time.time() - ini)))
            subprocess.run(["screencapture", "-x", os.path.join(self.salida, "%s_%02ds.png" % (nombre, s))])
        self.di("OK" if p.poll() is None else "FALLA", "%s: sigue abierto a los 12 s%s" % (nombre, "" if p.poll() is None else " (código %s)" % p.poll()))
        if p.poll() is None:                         # como «Salir» del menú: el evento de macOS, no una señal
            t = time.time()
            subprocess.run(["osascript", "-e", 'tell application "System Events" to set frontmost of (first process whose unix id is %d) to true' % p.pid,
                            "-e", 'tell application "System Events" to keystroke "q" using command down'], capture_output=True, timeout=60)
            try:
                p.wait(timeout=25)
                self.di("OK", "%s: ⌘Q lo cierra (código %s, %.1f s)" % (nombre, p.returncode, time.time() - t))
            except subprocess.TimeoutExpired:
                self.di("NOTA", "%s: ⌘Q no lo cerró en 25 s (con un aviso abierto o sin permiso para las teclas): lo termino" % nombre)
                p.terminate()
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    p.kill()
        self.registro(datos, nombre)
        time.sleep(1.5)
        self.informes(ini, nombre)


def ejecutable(app):
    return os.path.join(app, "Contents", "MacOS", "TrailerAutomatico")


def app_de(ruta, zona):
    """El .app: el que se da, o el que trae el disco (.dmg de arrastrar o de «Doble clic para instalar»)."""
    if ruta.rstrip("/").endswith(".app"):
        return os.path.abspath(ruta)
    r = subprocess.run(["hdiutil", "attach", ruta, "-nobrowse", "-noverify", "-readonly"], capture_output=True, text=True, check=True)
    disco = [x.split("\t")[-1].strip() for x in r.stdout.splitlines() if "/Volumes/" in x][-1]
    app = os.path.join(zona, "TrailerAutomatico.app")
    try:
        comprimida = os.path.join(disco, "Instalar Trailer automatico.app", "Contents", "Resources", "TrailerAutomatico.zip")
        if os.path.isfile(comprimida):
            subprocess.run(["ditto", "-x", "-k", comprimida, app], check=True)
        else:
            subprocess.run(["ditto", os.path.join(disco, "TrailerAutomatico.app"), app], check=True)
    finally:
        subprocess.run(["hdiutil", "detach", disco, "-force", "-quiet"])
    return app


def con_guion(app, zona):
    """Una copia del programa con el guion dentro (con «cp -c» no ocupa: APFS comparte los bloques)."""
    copia = os.path.join(zona, "con_guion", "TrailerAutomatico.app")
    os.makedirs(os.path.dirname(copia))
    if subprocess.run(["cp", "-cR", app, copia], capture_output=True).returncode:
        shutil.rmtree(copia, ignore_errors=True)
        subprocess.run(["ditto", app, copia], check=True)
    dentro = os.path.join(copia, "Contents", "Frameworks")
    shutil.copy2(os.path.join(AQUI, "guion_mac.py"), os.path.join(dentro, "medir_fluidez.py"))
    shutil.copy2(os.path.join(WEB, "guion_isla.py"), dentro)
    return copia


def material(zona):
    """El evento de prueba de las capturas de la web (18 fotos libres y 3 videos), o None sin ffmpeg."""
    sys.path.insert(0, WEB)
    import capturar
    try:
        return capturar.material(zona)
    except Exception as ex:
        print("sin material de prueba: %s" % ex, flush=True)
        return None


def main(args):
    def valor(k, si_no):
        return args[args.index(k) + 1] if k in args else si_no
    salida = os.path.abspath(valor("--salida", os.path.join(os.environ.get("GITHUB_WORKSPACE") or os.getcwd(), "prueba", "estilos")))
    programa = valor("--programa", "")
    solo = [x for x in valor("--solo", "").split(",") if x] or ["isla", "clasico", "retina", "recorrido", "abrir", "primera"]
    zona = tempfile.mkdtemp(prefix="trailer_estilos_")
    p = Prueba(salida, zona)
    agente = os.path.expanduser("~/Library/LaunchAgents/%s.plist" % ETIQUETA)
    tenia = os.path.exists(agente)
    app = None
    if programa:
        app = app_de(programa, zona)
        orden = [ejecutable(con_guion(app, zona))]
        os.environ["PATH"] += os.pathsep + os.path.join(app, "Contents", "Resources", "ffmpeg") + os.pathsep + os.path.join(app, "Contents", "Frameworks", "ffmpeg")
    else:
        orden = [sys.executable, "-c", LANZAR % {"aqui": AQUI, "web": WEB, "prog": PROG}]
    p.di("NOTA", "se prueba %s" % (app or "el código"))
    try:
        for estilo in ("isla", "clasico"):
            if estilo in solo:
                p.correr(orden, estilo, MAC_PASO="raton", TRAILER_ESTILO=estilo)
        if "retina" in solo:
            for estilo in ("isla", "clasico"):
                p.correr(orden, "retina_" + estilo, MAC_PASO="mira", TRAILER_ESTILO=estilo, QT_SCALE_FACTOR="2")
        if "recorrido" in solo:
            m = material(zona)
            if m:
                p.correr(orden, "recorrido", tope=360, MAC_PASO="recorrido", CAP_MATERIAL=m)
            else:
                p.di("NOTA", "recorrido: sin ffmpeg no hay material de prueba")
        if "abrir" in solo and not app:
            for estilo in ("isla", "clasico"):
                for parche in ("", "1"):
                    p.correr(orden, "abre_%s%s" % (estilo, "_con_remedio" if parche else ""), MAC_PASO="abre", MAC_LENTO="1", TRAILER_ESTILO=estilo, MAC_PARCHE=parche)
        if "primera" in solo and app:
            for estilo in ("isla", "clasico"):
                p.primera(app, estilo)
    finally:
        if not tenia and os.path.exists(agente):     # la copia de prueba dejó su servicio de actualizaciones: fuera
            subprocess.run(["launchctl", "bootout", "gui/%d/%s" % (os.getuid(), ETIQUETA)], capture_output=True)
            os.remove(agente)
        shutil.rmtree(zona, ignore_errors=True)
    with open(p.res, encoding="utf-8") as f:
        todo = f.read()
    fallas = todo.count("\nFALLA")
    print("%s" % ("TODO BIEN" if not fallas else "%d FALLAS" % fallas), flush=True)
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# -*- coding: utf-8 -*-
"""
probar_ias.py - (25-dic) LAS IA en el instalador de Mac, de punta a punta y sin las piezas: el instalador de verdad (instalador/*.swift), en
un .dmg de verdad, con un programa de mentira que cumple compilar/CONTRATO_IAS.md. Sus botones se pulsan con el raton.

    python3 PROGRAMA/compilar/mac/probar_ias.py [carpeta de salida]        (unos 7 min; en GitHub: flujo «Probar ventana del instalador Mac»)

SOLO en GitHub: instala en /Applications de verdad. No borra nada: lo de cada prueba se aparta a su carpeta. Si ya existe
nucleo/paquete_ia.py, las tareas cuanto_ias y poner_ias las hace el programa de verdad en simulacion (TRAILER_IA_SIMULA); si no, las imita
este archivo.
"""
import glob
import json
import os
import plistlib
import shutil
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.dirname(os.path.dirname(AQUI))
COMPILAR = os.path.join(PROGRAMA, "compilar")
APP = "/Applications/TrailerAutomatico.app"
DATOS = os.path.expanduser("~/Library/Application Support/TrailerAutomatico")
REGISTRO = os.path.join(DATOS, "registro", "instalador_mac.log")
VERSION = "9.9.9"
# los botones de la ventana (880 x 580), desde su esquina de arriba a la izquierda
PRIMERO, SEGUNDO = (730, 545), (533, 545)

# ------------------------------------------------------------------------------------------- el programa de mentira
FALSO = r'''
import os, plistlib, sys, time
AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.expanduser("~/Library/Application Support/TrailerAutomatico")
os.makedirs(DATOS + "/registro", exist_ok=True)
E = os.environ.get
a = sys.argv[1:]
tarea = a[1] if a[:1] == ["--tarea"] and len(a) > 1 else ""
estado = a[2] if len(a) > 2 else ""
carpeta = a[3] if len(a) > 3 else ""
with open(DATOS + "/registro/falso.log", "a", encoding="utf-8") as f:
    f.write("%s|%s\n" % (tarea or "abierto", carpeta))
def di(t):
    with open(estado, "a", encoding="utf-8") as f:
        f.write(t + "\n")
if not tarea:
    time.sleep(3)
    sys.exit(0)
if tarea == "instalar":
    di("PROGRESO|40|Fuentes")
    time.sleep(0.6)
    v = plistlib.load(open(os.path.dirname(AQUI) + "/Info.plist", "rb"))["CFBundleShortVersionString"]
    with open(DATOS + "/instalado.txt", "w") as f:
        f.write(v)
    di("OK|Listo")
    sys.exit(0)
if tarea not in ("cuanto_ias", "poner_ias") or E("FALSO_VIEJO"):
    di("ERROR|Tarea desconocida: " + tarea)
    sys.exit(2)
if tarea == "cuanto_ias" and E("FALSO_FALTAN") is not None:
    n = int(E("FALSO_FALTAN"))
    di("OK|%d|60000000000|0|0|%d|31|0" % (n * 800000000, n))
    sys.exit(0)
if tarea == "poner_ias" and E("FALSO_CALLADO"):
    di("IA|1|31|motor|PyTorch|hace andar a las demas")
    time.sleep(120)
    sys.exit(0)
# el fallo que pasa una sola vez: la segunda va bien
if tarea == "poner_ias" and E("FALSO_FALLA_UNA_VEZ"):
    marca = DATOS + "/registro/ya_fallo"
    if not os.path.exists(marca):
        open(marca, "w").close()
        os.environ["TRAILER_IA_SIMULA_FALLO"] = E("FALSO_FALLA_UNA_VEZ")
REAL = E("FALSO_REAL")
if REAL:                                            # el programa de verdad, en simulacion
    os.execv(sys.executable, [sys.executable, REAL, tarea, estado] + ([carpeta] if carpeta else []))
if tarea == "cuanto_ias":
    di("OK|25100000000|60000000000|25100000000|0|31|31|0")
    sys.exit(0)
IAS = [("motor", "PyTorch", "hace andar a las demas"), ("gemma", "Gemma 4", "ve y describe cada toma"),
       ("whisper", "Whisper", "escucha lo que se dice"), ("clip", "CLIP", "encuentra los momentos")]
dura, falla = float(E("TRAILER_IA_SIMULA") or 5), E("TRAILER_IA_SIMULA_FALLO") or ""
di("FUENTE|disco|" + carpeta if carpeta else "FUENTE|internet|")
t0, n, total, va = time.time(), 31, 25100000000, -1
while time.time() - t0 < dura:
    k = (time.time() - t0) / dura
    if int(k * n) != va:
        va = int(k * n)
        di("IA|%d|%d|%s%d|%s|%s" % ((va + 1, n, IAS[va % 4][0], va) + IAS[va % 4][1:]))
    di("BYTES|%d|%d|%d|%d" % (total * k, total, total / dura, dura - (time.time() - t0)))
    di("PROGRESO|%d|Poniendo las IA" % min(99, k * 100))
    if os.path.exists(estado + ".parar"):
        di("FALLO|cancelado|%d|%d" % (total * k, total))
        di("ERROR|Se dejo para despues")
        sys.exit(5)
    if falla and k > 0.35:
        di("FALLO|%s|%d|%s" % (falla, 12000000000, "4" if falla == "faltan_piezas" else "Macintosh HD"))
        di("ERROR|No se pudieron poner todas")
        sys.exit({"sin_sitio": 3, "faltan_piezas": 4, "cancelado": 5}.get(falla, 1))
    time.sleep(0.25)
di("OK|31 IA listas")
'''
LANZA = r'''
#include <mach-o/dyld.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
int main(int n, char **a) {
    static char yo[4096];
    uint32_t t = sizeof yo;
    if (_NSGetExecutablePath(yo, &t)) return 9;
    char *b = strstr(yo, "/MacOS/");
    if (!b) return 9;
    strcpy(b, "/Resources/falso.py");
    char *args[64] = { PY, yo };
    for (int i = 1; i < n && i < 60; i++) args[i + 1] = a[i];
    execv(PY, args);
    return 9;
}
'''
CLIC = r'''
import CoreGraphics
import Foundation
let a = CommandLine.arguments
guard a.count > 3, let pid = Int(a[1]), let dx = Double(a[2]), let dy = Double(a[3]) else { exit(2) }
let lista = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
for v in lista where (v[kCGWindowOwnerPID as String] as? Int) == pid {
    guard let b = v[kCGWindowBounds as String] as? NSDictionary, let r = CGRect(dictionaryRepresentation: b as CFDictionary),
          r.width > 300 else { continue }
    let p = CGPoint(x: r.minX + dx, y: r.minY + dy)
    let pasos: [(CGEventType, Double)] = [(.mouseMoved, 0.25), (.leftMouseDown, 0.09), (.leftMouseUp, 0.05)]
    for (que, espera) in pasos {
        CGEvent(mouseEventSource: nil, mouseType: que, mouseCursorPosition: p, mouseButton: .left)?.post(tap: .cghidEventTap)
        Thread.sleep(forTimeInterval: espera)
    }
    print("clic en \(Int(p.x)),\(Int(p.y)) · ventana de \(Int(r.width))x\(Int(r.height))")
    exit(0)
}
print("sin ventana")
exit(1)
'''


def corre(*args, **k):
    return subprocess.run([str(x) for x in args], check=k.pop("check", True), capture_output=True, text=True, **k)


def escribe(ruta, texto):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)
    return ruta


def lee(ruta):
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


class Prueba:
    def __init__(self, salida, obra):
        self.salida, self.obra, self.n, self.malas = salida, obra, 0, 0
        self.resultado = open(os.path.join(salida, "resultado.txt"), "w", encoding="utf-8")

    def di(self, bien, texto, detalle=""):
        self.malas += 0 if bien else 1
        self.nota("%s %s%s" % ("OK    " if bien else "FALLA ", texto, "" if bien or not detalle else " · " + str(detalle)[:260]))

    def nota(self, texto):
        print(texto, flush=True)
        self.resultado.write(texto + "\n")
        self.resultado.flush()

    # ---- el instalador, como lo hace construir_mac.sh
    def compilar(self):
        etapa = os.path.join(self.obra, "disco")
        ins = os.path.join(etapa, "Instalar Trailer automatico.app", "Contents")
        os.makedirs(ins + "/MacOS")
        os.makedirs(ins + "/Resources")
        fuentes = [os.path.join(AQUI, "instalador", n) for n in ("instalador_mac.swift", "ias_mac.swift")]
        r = corre("swiftc", "-O", "-parse-as-library", "-target", "arm64-apple-macos13.0", *fuentes, "-o", ins + "/MacOS/instalar",
                  check=False)
        escribe(os.path.join(self.salida, "swiftc.txt"), r.stderr)
        self.di(r.returncode == 0, "el instalador compila", r.stderr[:1200])
        if r.returncode:
            return False
        for f in ["banner.jpg", "astro_runas.png", "astro_engr.png", "astro_fili.png", "astro_nucleo.png", "marca.png", "peli_fondo.jpg"] + \
                ["peli_%d.jpg" % i for i in range(1, 8)]:
            shutil.copy(os.path.join(COMPILAR, "windows", "banner", f), ins + "/Resources/")
        shutil.copy(os.path.join(COMPILAR, "icono", "icono.png"), ins + "/Resources/logo.png")
        with open(ins + "/Info.plist", "wb") as f:
            plistlib.dump({"CFBundleExecutable": "instalar", "CFBundleIdentifier": "com.cinemaproductions.trailerautomatico.instalador",
                           "CFBundleName": "Instalar Tráiler automático", "CFBundlePackageType": "APPL", "NSHighResolutionCapable": True,
                           "CFBundleShortVersionString": VERSION, "CFBundleVersion": VERSION, "LSMinimumSystemVersion": "13.0"}, f)
        # el programa de mentira
        app = os.path.join(self.obra, "falso.app", "Contents")
        os.makedirs(app + "/MacOS")
        escribe(app + "/Resources/falso.py", FALSO)
        corre("cc", "-O2", '-DPY="%s"' % sys.executable, escribe(os.path.join(self.obra, "lanza.c"), LANZA), "-o", app + "/MacOS/TrailerAutomatico")
        with open(app + "/Info.plist", "wb") as f:
            plistlib.dump({"CFBundleExecutable": "TrailerAutomatico", "CFBundleIdentifier": "com.cinemaproductions.trailerautomatico",
                           "CFBundleName": "Tráiler automático", "CFBundlePackageType": "APPL", "CFBundleShortVersionString": VERSION,
                           "CFBundleVersion": VERSION, "LSUIElement": True}, f)
        corre("ditto", "-c", "-k", "--zlibCompressionLevel", "0", os.path.dirname(app), ins + "/Resources/TrailerAutomatico.zip")
        corre("codesign", "--force", "--deep", "--sign", "-", os.path.dirname(ins))
        self.dmg = os.path.join(self.obra, "Instalar.dmg")
        for k in range(5):                                   # hdiutil a veces responde «Resource busy»
            r = corre("hdiutil", "create", "-volname", "Trailer automatico prueba", "-srcfolder", etapa, "-fs", "HFS+", "-format", "UDZO",
                      "-ov", self.dmg, check=False)
            if r.returncode == 0:
                break
            time.sleep(8)
        self.di(r.returncode == 0, "el .dmg de prueba", r.stderr)
        self.clic = os.path.join(self.obra, "clic")
        c = corre("swiftc", escribe(os.path.join(self.obra, "clic.swift"), CLIC), "-o", self.clic, check=False)
        self.di(c.returncode == 0, "el raton de prueba compila", c.stderr[:600])
        return r.returncode == 0 and c.returncode == 0

    def caida(self, desde):
        """Si la ventana se cayo, el motivo que da macOS (tarda en escribirlo)."""
        def nuevas():
            return [f for f in glob.glob(os.path.expanduser("~/Library/Logs/DiagnosticReports/instalar*.ips")) if os.path.getmtime(f) >= desde]
        self.espera(nuevas, 60)
        for f in nuevas():
            shutil.copy(f, self.salida)
            b = json.loads((lee(f).split("\n", 1) + ["{}"])[1])
            imgs, hilos = b.get("usedImages", []), [h for h in b.get("threads", []) if h.get("triggered")]
            marcos = ["%s:%s" % (imgs[x["imageIndex"]].get("name", "?") if 0 <= x.get("imageIndex", -1) < len(imgs) else "?", x.get("symbol", "?"))
                      for x in (hilos[0].get("frames", []) if hilos else [])[:12]]
            self.nota("       se cayo: %s · %s · %s" % (b.get("exception", {}).get("type"), str(b.get("asi", ""))[:300], " < ".join(marcos)))

    def ventana_demo(self, modo, segundos):
        """La simulacion de la propia ventana: que no se caiga, y sus fotos."""
        instala = os.path.join(self.obra, "disco", "Instalar Trailer automatico.app", "Contents", "MacOS", "instalar")
        ini = time.time()
        p = subprocess.Popen([instala] + modo.split(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        antes = 0
        for s in segundos:
            time.sleep(s - antes)
            antes = s
            self.foto("ventana%s_%02ds" % (modo.replace("--", "_").replace(" ", ""), s))
        viva = p.poll() is None
        if viva:
            p.terminate()
        err = p.communicate(timeout=20)[1].decode("utf-8", "replace")
        self.di(viva, "la ventana con %s sigue abierta a los %d s" % (modo, segundos[-1]), "codigo %s · %s" % (p.returncode, err[-240:]))
        if not viva:
            self.caida(ini)

    def foto(self, nombre):
        corre("screencapture", "-x", os.path.join(self.salida, nombre + ".png"), check=False)

    # ---- cada prueba empieza sin nada: lo de la anterior se aparta (no se borra)
    def apartar(self):
        self.n += 1
        d = os.path.join(self.obra, "usado_%02d" % self.n)
        os.makedirs(d)
        time.sleep(1)
        for r in (APP, DATOS):
            if os.path.exists(r):
                shutil.move(r, os.path.join(d, os.path.basename(r)))

    def abrir(self, nombre, resumen=None, *args, **entorno):
        """Abre el instalador desde un .dmg puesto en su propia carpeta (con IA/resumen.txt al lado, o sin el)."""
        self.nombre = nombre
        self.carpeta = os.path.join(self.obra, "bajado", nombre.replace(" ", "_") + "_%d" % int(time.time()))
        os.makedirs(self.carpeta)
        if resumen:                                          # (los bytes de mac=, o el archivo entero)
            escribe(os.path.join(self.carpeta, "IA", "resumen.txt"), resumen if isinstance(resumen, str) else
                    "formato=1\nias=31\nwindows=27600000000\nmac=%d\npiezas_windows=24\npiezas_mac=22\n" % resumen)
        dmg = shutil.copy(self.dmg, self.carpeta)
        r = corre("hdiutil", "attach", dmg, "-noverify", "-noautoopen", check=False)
        monte = next((l.split("\t")[-1].strip() for l in r.stdout.splitlines() if "/Volumes/" in l), "")
        self.falso0, self.reg0 = len(lee(DATOS + "/registro/falso.log")), len(lee(REGISTRO))
        real = os.path.join(PROGRAMA, "nucleo", "tareas.py")
        env = dict(os.environ, **{k: str(v) for k, v in entorno.items()})
        if os.path.exists(os.path.join(PROGRAMA, "nucleo", "paquete_ia.py")):
            env["FALSO_REAL"] = real
        self.t0 = time.time()
        self.p = subprocess.Popen([monte + "/Instalar Trailer automatico.app/Contents/MacOS/instalar"] + list(args), env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    def registro(self):
        return lee(REGISTRO)[self.reg0:]

    def llamadas(self):
        """Lo que le pidio al programa, en orden: [(tarea, carpeta)]."""
        return [tuple(l.split("|", 1)) for l in lee(DATOS + "/registro/falso.log")[self.falso0:].splitlines()]

    def espera(self, cosa, tope):
        fin = time.time() + tope
        while time.time() < fin:
            if cosa():
                return True
            time.sleep(0.3)
        return False

    def pulsa(self, donde, boton, efecto):
        """Un clic de verdad en ese boton; si la ventana no era la activa, el primero solo la activa. efecto = lo que tiene que anotar."""
        r, bien = "", False
        for _ in range(3):
            r = corre(self.clic, self.p.pid, donde[0], donde[1], check=False).stdout.strip()
            bien = self.espera(lambda: efecto in self.registro(), 4)
            if bien:
                break
        self.di(bien, "%s: el boton «%s» hace caso" % (self.nombre, boton), r)

    def acaba(self, tope=70):
        """El instalador se cierra solo y deja abierto el programa."""
        self.di(self.espera(lambda: self.p.poll() is not None, tope), "%s: el instalador se cierra solo" % self.nombre,
                self.registro()[-300:].replace("\n", " / "))
        if self.p.poll() is None:
            self.p.terminate()
        err = self.p.communicate(timeout=20)[1].decode("utf-8", "replace").strip()
        if err:
            escribe(os.path.join(self.salida, "errores_%s.txt" % self.nombre.replace(" ", "_")), err)
        self.di(self.espera(lambda: ("abierto", "") in self.llamadas(), 12), "%s: y abre el programa" % self.nombre)
        self.espera(lambda: not os.path.exists("/Volumes/Trailer automatico prueba"), 15)
        escribe(os.path.join(self.salida, "registro_%s.txt" % self.nombre.replace(" ", "_")),
                self.registro() + "\n---- lo que pidio al programa\n" + "\n".join("|".join(x) for x in self.llamadas()))

    def pide(self, *tareas):
        """Las tareas que tenian que pedirse, en ese orden (sin «abierto», que ya se mira)."""
        van = [t for t, _ in self.llamadas() if t != "abierto"]
        self.di(van == list(tareas), "%s: le pide al programa %s" % (self.nombre, " → ".join(tareas) or "nada"), " → ".join(van))

    def pregunta(self, cual, tope=40):
        bien = self.espera(lambda: "pregunta: " + cual in self.registro(), tope)
        time.sleep(1.2)
        self.foto("%s_pregunta" % self.nombre.replace(" ", "_"))
        self.di(bien, "%s: pregunta («%s»)" % (self.nombre, cual), self.registro()[-300:].replace("\n", " / "))
        return bien


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or sys.platform != "darwin":
        sys.exit("Solo en las Mac de GitHub: instala en /Applications.")
    salida = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "salida")
    os.makedirs(salida, exist_ok=True)
    obra = os.path.join(os.environ.get("RUNNER_TEMP") or "/tmp", "probar_ias_%d" % int(time.time()))
    os.makedirs(obra)
    t = Prueba(salida, obra)
    t.nota("equipo: macOS %s · %s" % (corre("sw_vers", "-productVersion").stdout.strip(),
                                     "con el programa de verdad (simulando)" if os.path.exists(os.path.join(PROGRAMA, "nucleo", "paquete_ia.py"))
                                     else "con el programa de mentira"))
    if not t.compilar():
        return 1
    def en_app():
        return os.path.exists(APP + "/Contents/MacOS/TrailerAutomatico")

    t.ventana_demo("--demo-ia", (3, 6, 16, 18, 21))
    for modo in ("--demo-ia-internet", "--demo-ia-piezas", "--demo-ia-sitio", "--demo-ia-nocabe", "--demo-ia-fallo", "--demo-ia --sencilla"):
        t.ventana_demo(modo, (7,))
    t.ventana_demo("--demo", (4, 9))

    # 1. las piezas junto al .dmg: todo seguido
    t.apartar()
    t.abrir("con las piezas", 1_000_000_000, TRAILER_IA_SIMULA=12)
    t.espera(lambda: any(x == "poner_ias" for x, _ in t.llamadas()), 40)
    time.sleep(5)
    t.foto("con_las_piezas_poniendo")
    t.acaba()
    t.pide("cuanto_ias", "poner_ias", "instalar")
    t.di(all(c == t.carpeta for x, c in t.llamadas() if x.endswith("_ias")), "con las piezas: le dice la carpeta del .dmg", t.llamadas())
    t.di("poner_ias: código 0" in t.registro() and "ERROR" not in t.registro(), "con las piezas: acaba bien", t.registro()[-300:])
    t.di(en_app(), "con las piezas: el programa, en Aplicaciones")
    t.di(t.registro().find("hacen falta") < t.registro().find("destino:") and "hacen falta" in t.registro(),
         "con las piezas: mira el sitio ANTES de copiar", t.registro()[:400])

    # 2. abrir otra vez el instalador con todo puesto: solo abre el programa
    t.abrir("otra vez", 1_000_000_000, FALSO_FALTAN=0)
    t.acaba(40)
    t.pide("cuanto_ias")
    t.di("copia:" not in t.registro(), "otra vez: no copia nada")

    # 3. no cabe: lo dice antes de copiar nada, y se puede instalar sin las IA
    t.apartar()
    t.abrir("no cabe", shutil.disk_usage("/").free + 12_400_000_000)
    if t.pregunta("noCabe"):
        t.di(not en_app(), "no cabe: todavia no copio nada")
        t.pulsa(SEGUNDO, "DESPUÉS", "sigue sin las IA")
    t.acaba()
    t.pide("instalar")
    t.di(en_app(), "no cabe: el programa queda puesto igual")

    # 4. faltan piezas y no hay internet: se deja para despues y la instalacion no se deshace
    t.apartar()
    t.abrir("faltan piezas", 1_000_000_000, TRAILER_IA_SIMULA=6, TRAILER_IA_SIMULA_FALLO="faltan_piezas")
    if t.pregunta("faltanPiezas"):
        t.pulsa(SEGUNDO, "DESPUÉS", "las IA, para después")
    t.acaba()
    t.pide("cuanto_ias", "poner_ias", "instalar")
    t.di(en_app(), "faltan piezas: el programa queda puesto igual")

    # 5. «dejar para despues» a la mitad, y seguir otro dia
    t.apartar()
    t.abrir("para despues", 1_000_000_000, TRAILER_IA_SIMULA=90)
    t.espera(lambda: "IA 3 de" in t.registro(), 50)
    ini = time.time()
    t.pulsa(PRIMERO, "DEJAR PARA DESPUÉS", "se dejan para después")
    t.acaba()
    t.nota("       para despues: %.0f s desde el clic hasta cerrarse" % (time.time() - ini))
    t.pide("cuanto_ias", "poner_ias", "instalar")
    t.abrir("sigue otro dia", 1_000_000_000, TRAILER_IA_SIMULA=5)
    t.acaba()
    t.pide("cuanto_ias", "poner_ias")
    t.di("copia:" not in t.registro(), "sigue otro dia: solo pone las IA, no copia el programa otra vez")

    # 6. un tropiezo y «reintentar»
    t.apartar()
    t.abrir("reintentar", 1_000_000_000, TRAILER_IA_SIMULA=6, FALSO_FALLA_UNA_VEZ="disco")
    if t.pregunta("fallo"):
        t.pulsa(PRIMERO, "REINTENTAR", "reintenta las IA")
    t.acaba()
    t.pide("cuanto_ias", "poner_ias", "poner_ias", "instalar")
    t.di("poner_ias: código 0" in t.registro(), "reintentar: a la segunda, puestas")

    # 7. se queda callado: lo dice y no se queda esperando para siempre
    t.apartar()
    t.abrir("callado", 1_000_000_000, FALSO_CALLADO=1, TRAILER_IA_CALLADO=8)
    if t.pregunta("fallo(\"Dejó de avanzar\")"):
        t.pulsa(SEGUNDO, "DESPUÉS", "las IA, para después")
    t.acaba()

    # 8. un programa que no conoce esa tarea: se salta el paso sin decir nada
    t.apartar()
    t.abrir("programa viejo", 1_000_000_000, FALSO_VIEJO=1)
    t.acaba()
    t.pide("cuanto_ias", "poner_ias", "instalar")
    t.di("pregunta:" not in t.registro(), "programa viejo: no pregunta nada")

    # 9. la ventana sencilla (una Mac sin grafica Metal)
    t.apartar()
    t.abrir("sencilla", 1_000_000_000, "--sencilla", TRAILER_IA_SIMULA=8)
    t.espera(lambda: "IA 5 de" in t.registro(), 50)
    t.foto("sencilla_poniendo")
    t.acaba()
    t.pide("cuanto_ias", "poner_ias", "instalar")

    # 10. las IA por nivel de equipo (paquete_ia.nivel): cuenta lo que le toca a ESTA Mac, no la lista entera
    todo = "formato=1\nias=31\nmac=9000000000000000\n" + "".join(
        "mac_%s=%d\nias_%s=%d\n" % (n, b, n, i) for n, b, i in (("m8", 900_000_000, 12), ("m16", 1_000_000_000, 20), ("m24", 1_100_000_000, 28)))
    memoria = int(corre("sysctl", "-n", "hw.memsize").stdout) / 2.0 ** 30
    suyo = ("m8", 12) if memoria < 15.5 else ("m24", 28) if memoria >= 23.5 else ("m16", 20)
    for nombre, (nivel, cuantas), entorno in (("su nivel", suyo, {}), ("nivel forzado", ("m16", 20), {"TRAILER_IA_NIVEL": "m16"})):
        t.apartar()
        t.abrir(nombre, todo, TRAILER_IA_SIMULA=3, **entorno)
        t.acaba()
        t.di("%d para esta Mac (%s)" % (cuantas, nivel) in t.registro() and "pregunta:" not in t.registro(),
             "%s: una Mac de %.0f GB cuenta las %d IA de %s, y cabe" % (nombre, memoria, cuantas, nivel), t.registro()[:400])

    # 11. sin su carpeta IA al lado: solo el programa; ni las ofrece, ni pregunta, ni le pide al programa que las busque (las bajaría)
    for nombre in ("sin carpeta", "sin carpeta otra vez"):       # recién instalado, y con esa versión ya puesta
        if nombre == "sin carpeta":
            t.apartar()
        t.abrir(nombre, TRAILER_IA_SIMULA=6)
        t.acaba()
        t.di(not [x for x in t.llamadas() if x[0] in ("poner_ias", "cuanto_ias")] and "pregunta:" not in t.registro() and
             "sin carpeta IA al lado" in t.registro(), "%s: ni las ofrece ni las baja" % nombre, (t.llamadas(), t.registro()[:400]))

    t.nota("\n%s" % ("TODO BIEN" if not t.malas else "%d FALLAS" % t.malas))
    return 1 if t.malas else 0


if __name__ == "__main__":
    sys.exit(main())

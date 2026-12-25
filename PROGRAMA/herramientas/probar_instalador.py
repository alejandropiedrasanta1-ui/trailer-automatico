# -*- coding: utf-8 -*-
"""
probar_instalador.py - (24-dic) El instalador de Windows DE VERDAD (compilar/windows/Instalador.cs, compilado aquí) con un programa
de mentira y un usuario inventado (probar_mudanza.Usuario): elegir la carpeta, pasar lo de antes, actualizar, cambiar de carpeta y
volver, y fallar a tiempo. No toca la instalación de la persona, ni el registro, ni los accesos (TRAILER_INSTALADOR_PRUEBA=1). Y la
ventana de verdad (25-dic), hecha entera pero sin verse ni quitar el teclado a nadie: que quepa en cualquier pantalla, que instale, que se
pueda cerrar a mitad y seguir, y las IA (de mentira). Regla que valen todas: lo de antes no se borra (en otro disco sigue entero hasta que
la persona diga «Liberar»).

  python PROGRAMA/herramientas/probar_instalador.py [--otro-disco E:/algo] [--solo J,K]
"""
import ctypes
import json
import msvcrt
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
WIN = os.path.join(PROG, "compilar", "windows")
CSC = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe")
sys.path.insert(0, AQUI)
import probar_mudanza as pm  # noqa: E402

SUPLENTE = r'''
using System; using System.Diagnostics; using System.IO; using System.Reflection;
class P {
  static int Main(string[] a) {
    string yo = Assembly.GetExecutingAssembly().Location, casa = Path.GetDirectoryName(Path.GetDirectoryName(yo)), o = "";
    foreach (string x in a) o += " \"" + x + "\"";
    ProcessStartInfo s = new ProcessStartInfo(Environment.GetEnvironmentVariable("PRUEBA_PYTHON"), "\"" + Environment.GetEnvironmentVariable("PRUEBA_PUENTE") + "\"" + o);
    s.UseShellExecute = false; s.CreateNoWindow = true; s.EnvironmentVariables["PRUEBA_YO"] = yo;
    if (File.Exists(Path.Combine(casa, "TrailerAutomatico.casa"))) s.EnvironmentVariables["TRAILER_CASA"] = casa;
    using (Process p = Process.Start(s)) { p.WaitForExit(); return p.ExitCode; }
  }
}
'''
PUENTE = r'''# -*- coding: utf-8 -*-
import os, sys, collections, time
sys.path.insert(0, %r)
import rutas
rutas._VIDEOS[:] = [os.environ["PRUEBA_VIDEOS"]]
rutas._escritorio = lambda: os.environ["PRUEBA_ESCRITORIO"]
import mudanza, tareas
mudanza._FUENTES = r"Software\TrailerAutomatico_probar_mudanza"
mudanza._FICHA = r"Software\TrailerAutomatico_probar_mudanza_ficha"
mudanza._discos = lambda: []                               # (los discos de verdad ni se miran)
_disco = mudanza._disco                                    # «otro disco»: también, todo lo que esté bajo una carpeta que se llame d_algo
mudanza._disco = lambda r: next((x.lower() for x in os.path.abspath(r).split(os.sep) if x.lower().startswith("d_")), None) or _disco(r)
if os.environ.get("PRUEBA_LLENO"):
    mudanza.shutil.disk_usage = lambda p: collections.namedtuple("u", "total used free")(100, 100, 1000)
if os.environ.get("PRUEBA_DESPACIO"):
    real = mudanza._copiar
    mudanza._copiar = lambda *a: (time.sleep(float(os.environ["PRUEBA_DESPACIO"])), real(*a))[1]
if sys.argv[2] in ("cuanto_ias", "poner_ias"):              # las IA, de mentira: solo dicen sus líneas (compilar/CONTRATO_IAS.md)
    casa = os.path.dirname(os.path.dirname(os.environ["PRUEBA_YO"]))
    modo, estado = os.environ.get("PRUEBA_IAS") or "no sabe", sys.argv[3]
    def di(l):
        with open(estado, "a", encoding="utf-8") as f:
            f.write(l + "\n")
    with open(os.environ["PRUEBA_APUNTE"], "a", encoding="utf-8") as f:
        f.write("%s|%s|%s\n" % (sys.argv[2], (sys.argv[4:] or [""])[0], "con lo de antes ya pasado" if os.path.isfile(os.path.join(casa, "TrailerAutomatico.casa")) else "antes de tiempo"))
    open(estado, "w").close()
    if modo == "no sabe":
        di("ERROR|Tarea desconocida: " + sys.argv[2])
        sys.exit(2)
    if sys.argv[2] == "cuanto_ias":
        time.sleep(float(os.environ.get("PRUEBA_CUANTO") or 0))
        di("OK|27600000000|99000000000|%s|3|31|0" % ("0|27600000000" if modo == "bajar" else "27600000000|0"))
        sys.exit(0)
    di("FUENTE|internet|" if modo == "bajar" else "FUENTE|disco|E:/IA")
    for i in range(1, 4):
        di("IA|%d|3|ia%d|IA número %d|ve y describe cada toma ñ" % (i, i, i))
        for k in range(10):
            if modo == "sin_sitio":
                di("FALLO|sin_sitio|12000000000|C:")
                di("ERROR|Faltan 12 GB en C:")
                sys.exit(3)
            if os.path.exists(estado + ".parar"):
                di("FALLO|cancelado|5|30")
                di("ERROR|Cancelado")
                sys.exit(5)
            di("PROGRESO|%d|poniendo" % (i * 30))
            di("BYTES|%d|30000000000|24000000|%d" % ((i * 10 + k) * 10 ** 8, 300 - i * 10 - k))
            time.sleep(float(os.environ.get("PRUEBA_IA_PASO") or 0.05))
    di("OK|3 IA listas")
    sys.exit(0)
c = tareas.correr(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
time.sleep(float(os.environ.get("PRUEBA_TARDA_EN_SALIR") or 0))
sys.exit(c)
'''

PREGUNTA = r'''
using System; using System.Reflection;
class Q {
  static int Main(string[] a) {                              // lo que dice la ventana de elegir, sin abrirla: instalador, disco que falta, carpeta
    BindingFlags b = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static;
    Type t = Assembly.LoadFrom(a[0]).GetType("Instalador");
    t.GetField("SinDisco", b).SetValue(null, a[1] == "-" ? null : a[1]);
    t.GetField("DatosAntes", b).SetValue(null, 0L);
    Console.OutputEncoding = new System.Text.UTF8Encoding(false);
    Console.Write(t.GetMethod("Explicar", b).Invoke(null, new object[] { a[2] }));
    return 0;
  }
}
'''
VIEJO = r'''
using System; using System.Drawing; using System.Windows.Forms;
class V : Form {                                             // el programa de antes, abierto por la persona: una ventana (fuera de la vista) o, con «--mcp», ninguna
  protected override bool ShowWithoutActivation { get { return true; } }
  [STAThread] static void Main(string[] a) {
    if (a.Length > 0) { System.Threading.Thread.Sleep(60000); return; }
    V v = new V(); v.StartPosition = FormStartPosition.Manual; v.Location = new Point(-9000, -9000); v.FormBorderStyle = FormBorderStyle.FixedToolWindow; v.Text = "viejo";
    Timer t = new Timer(); t.Interval = 60000; t.Tick += delegate { v.Close(); }; t.Start(); Application.Run(v);
  }
}
'''
DONDE = r'''# -*- coding: utf-8 -*-
import json, os, sys                                          # el rutas.py de ahora, como lo ve el programa INSTALADO en esa carpeta
sys.frozen, sys.executable = True, os.path.join(sys.argv[1], "TrailerAutomatico.exe")
sys._MEIPASS = os.path.join(sys.argv[1], "_internal")
sys.path.insert(0, %r)
import rutas
rutas._VIDEOS[:] = [os.environ["PRUEBA_VIDEOS"]]
import licencia
print(json.dumps([rutas.CASA, rutas.DATOS, licencia._carpeta(), rutas.carpeta_proxies(), rutas.SALIDA]))
'''


def compilar(zona):
    """El instalador (con los dibujos del repo) + un «programa» que hace las tareas de verdad con el Python de aquí."""
    ico, b = os.path.join(PROG, "compilar", "icono"), os.path.join(WIN, "banner")
    with open(os.path.join(WIN, "Instalador.cs"), encoding="utf-8-sig") as f:
        t = f.read().replace("__VERSION__", "9.9.9")
    cs = os.path.join(zona, "Instalador.cs")
    with open(cs, "w", encoding="utf-8-sig") as f:
        f.write(t)
    exe = os.path.join(zona, "Instalar Trailer automatico 9.9.9.exe")
    rec = ["%s\\icono.png,logo.png" % ico, "%s\\marca.png,marca.png" % b, "%s\\peli_fondo.jpg,peli_fondo.jpg" % b]
    rec += ["%s\\peli_%d.jpg,peli_%d.jpg" % (b, i, i) for i in range(1, 8)]
    r = subprocess.run([CSC, "/nologo", "/target:winexe", "/codepage:65001", "/optimize+", "/out:" + exe,
                        "/win32manifest:" + os.path.join(WIN, "app.manifest")] + ["/reference:%s.dll" % x for x in (
                            "System.IO.Compression", "System.Windows.Forms", "System.Drawing", "System.Management")] +
                       ["/resource:" + x for x in rec] + [cs], capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise SystemExit("el instalador no compila:\n" + r.stdout[-1500:])
    sup = os.path.join(zona, "suplente.cs")
    with open(sup, "w", encoding="utf-8-sig") as f:
        f.write(SUPLENTE)
    prog = os.path.join(zona, "TrailerAutomatico.exe")
    subprocess.run([CSC, "/nologo", "/target:winexe", "/out:" + prog, sup], check=True, capture_output=True)
    with zipfile.ZipFile(os.path.splitext(exe)[0] + ".dat", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(prog, "TrailerAutomatico.exe")
        z.writestr("_internal/version.txt", "9.9.9")
        z.writestr("_internal/recursos/comun.txt", "de la nueva")
        for i in range(30):
            z.writestr("_internal/lib/%d.bin" % i, os.urandom(40000))
    puente = os.path.join(zona, "puente.py")
    with open(puente, "w", encoding="utf-8") as f:
        f.write(PUENTE.replace("%r", repr(pm.NUCLEO), 1))
    return exe, prog, puente


def leer(*p):
    with open(os.path.join(*p), encoding="utf-8-sig") as f:
        return f.read()


def programa_en(casa):
    p = os.path.join(casa, "Programa")
    return os.path.isfile(os.path.join(p, "TrailerAutomatico.exe")) and os.path.isfile(os.path.join(p, "Desinstalar.exe")) \
        and len(os.listdir(os.path.join(p, "_internal", "lib"))) == 30 and os.path.isfile(os.path.join(casa, "TrailerAutomatico.casa"))


class Equipo(pm.Usuario):
    """El usuario inventado, con el programa de antes instalado."""

    def __init__(self, zona, nombre, piezas):
        super().__init__(zona, nombre)
        self.exe, self.prog, self.puente = piezas
        self.viejo = os.path.join(self.yo, "AppData", "Local", "Programs", "TrailerAutomatico")
        pm.poner(os.path.join(self.viejo, "_internal", "recursos", "comun.txt"), "de la vieja")
        pm.poner(os.path.join(self.viejo, "_internal", "recursos", "audio", "con dueño.mp3"), "la música de la persona")
        shutil.copy2(self.prog, os.path.join(self.viejo, "TrailerAutomatico.exe"))
        self.temporal = os.path.join(self.yo, "AppData", "Local", "Temp")
        os.makedirs(self.temporal)

    def abrir(self, args, programa_antes, ventana=False, **mas):
        env = dict(os.environ, USERPROFILE=self.yo, LOCALAPPDATA=os.path.join(self.yo, "AppData", "Local"), TEMP=self.temporal, TMP=self.temporal,
                   TRAILER_INSTALADOR_PRUEBA="1", TRAILER_INSTALADOR_DATOS=self.datos, PRUEBA_PYTHON=sys.executable, PRUEBA_PUENTE=self.puente,
                   PRUEBA_VIDEOS=self.videos, PRUEBA_ESCRITORIO=self.esc, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1",
                   PRUEBA_APUNTE=os.path.join(self.yo, "apunte.txt"), **mas)
        env.pop("TRAILER_ENTORNO_DE_ANTES", None)
        if programa_antes:
            env["TRAILER_INSTALADOR_ANTES"] = programa_antes
        if ventana:                                          # la ventana de verdad, invisible: pulsa ella sola y se cierra al terminar
            env["TRAILER_INSTALADOR_SOLA"] = "1"
        return subprocess.Popen([self.exe, "/noabrir"] + ([] if ventana else ["/silencioso"]) + args, env=env)

    def instalar(self, args, programa_antes, **mas):
        return self.abrir(args, programa_antes, **mas).wait(timeout=1500)         # (con el equipo cargado, arrancar cuatro procesos son minutos)

    def apuntes(self):
        """Lo que se le pidió de las IA."""
        p = os.path.join(self.yo, "apunte.txt")
        hay = leer(p).splitlines() if os.path.isfile(p) else []
        if hay:
            os.remove(p)
        return hay

    def intacto(self, que):
        pm.intacto(self, que)
        pm.ver(os.path.isfile(os.path.join(self.viejo, "TrailerAutomatico.exe")) and not os.path.isjunction(self.viejo), "y el programa de antes, instalado")

    def limpio(self):
        pm.ver(not os.listdir(self.temporal), "nada en los temporales de Windows", os.listdir(self.temporal)[:4])


def cerrar_ventana(pid):
    """Como pulsar la X: se le pide a la ventana de ese proceso que se cierre."""
    from ctypes import wintypes as w
    u, hechas = ctypes.windll.user32, []

    def cada(h, _l):
        d = w.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(d))
        if d.value == pid and u.IsWindowVisible(h):
            u.PostMessageW(h, 0x10, 0, 0)
            hechas.append(h)
        return 1
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_int, w.HWND, w.LPARAM)(cada), 0)
    return bool(hechas)


def pulsar(pid, texto):
    """El botón grande de esa ventana, si dice eso y se puede pulsar: se lo pide a ella (Windows no le da los clics a una ventana que no se ve)."""
    from ctypes import wintypes as w
    u, hechos = ctypes.windll.user32, []
    tipo = ctypes.WINFUNCTYPE(ctypes.c_int, w.HWND, w.LPARAM)

    def cada(h, _l):
        d = w.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(d))

        def hija(x, _l):
            b = ctypes.create_unicode_buffer(80)
            u.GetWindowTextW(x, b, 80)
            if b.value == texto and u.IsWindowEnabled(x):
                hechos.append(u.PostMessageW(h, 0x8001, 0, 0))
            return 1
        if d.value == pid:
            u.EnumChildWindows(h, tipo(hija), 0)
        return 1
    u.EnumWindows(tipo(cada), 0)
    return bool(hechos)


def cuantos(raiz):
    """Cuántos archivos hay (sin abrirlos: se están copiando)."""
    return sum(len(fs) for _d, _ds, fs in os.walk(raiz))


def espera(cosa, tope=120):
    fin = pm.time.time() + tope
    while pm.time.time() < fin:
        if cosa():
            return True
        pm.time.sleep(0.05)
    return False


def pantallas(zona, exe, solo=()):
    """La ventana, entera en cualquier pantalla: {opciones: dónde cayó cada cosa} (/vista: no instala nada). solo: [(momento, pantalla)]."""
    from concurrent.futures import ThreadPoolExecutor
    casos = [(m, a, q) for m, a in (("la pregunta", ["/elegir"]), ("instalando", []), ("con los detalles", ["/detalles"]), ("faltan las IA", ["/escena=falta=bajar,9"])) for q in (
        "1366x768@100", "1366x768@125", "1920x1080@100", "1920x1080@150", "1920x1080@175", "1280x720@100", "1024x768@100")]
    casos = [x for x in casos if not solo or (x[0], x[2]) in solo]

    def una(x):
        modo, args, q = x
        f = os.path.join(zona, "v%d.png" % casos.index(x))
        subprocess.run([exe, "/vista", "/casa=C:\\ninguna", "/pantalla=" + q, "/captura=" + f, "/en=0.8"] + args, env=dict(os.environ, TRAILER_INSTALADOR_PRUEBA="1"), timeout=600)
        r = {}
        for l in leer(f + ".txt").splitlines():
            if l.strip():
                n, m = l.rsplit(" ", 1)
                r[n] = [int(v) for v in m.split(",")]
        s, v = r["sitio"], r["ventana"]
        fuera = [n for n, c in r.items() if c[0] < s[0] or c[1] < s[1] or c[2] > s[2] or c[3] > s[3]]
        return modo, q, fuera, abs(v[0] + v[2] - s[0] - s[2]) <= 2 and abs(v[1] + v[3] - s[1] - s[3]) <= 2
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(una, casos))


def de_siempre(u, base, lejos):
    import mudanza
    ver = pm.ver
    print("A. NO CABE: SE QUEDA TODO COMO ESTABA", flush=True)
    c = u.instalar(["/casa=" + os.path.join(lejos, "llena")], u.viejo, PRUEBA_LLENO="1")
    dentro = os.path.join(lejos, "llena", "TrailerAutomatico")
    ver(c == 1, "lo dice")
    u.intacto("lo de antes, entero")
    ver(not os.path.exists(os.path.join(dentro, "Programa")) and not os.path.exists(os.path.join(dentro, "TrailerAutomatico.casa")),
        "no queda un programa a medias")
    ver("No cabe" in leer(dentro, "Datos", "registro", "instalador.log"), "el motivo queda escrito")

    print("B. CARPETAS QUE NO SIRVEN", flush=True)
    enlace = os.path.join(lejos, "enlace")
    mudanza.enlazar(enlace, os.path.join(u.yo, "Videos"))
    for mala, por in ((os.path.join(u.yo, "AppData", "Local"), "elige otra carpeta"), (os.path.join(u.yo, "AppData", "Local", "Programs"), "elige otra carpeta"),
                      (os.path.join(u.datos, "ia"), "elige otra carpeta"), (enlace, "es un enlace"), (os.path.join(enlace, "dentro"), "es un enlace")):
        rechazo = os.path.join(u.temporal, "trailer_instalador.log")      # sin carpeta buena, el motivo va a los temporales de Windows
        c = u.instalar(["/casa=" + mala], u.viejo)
        ver(c == 1 and os.path.isfile(rechazo) and por in leer(rechazo), "no la deja y dice por qué: …%s" % mala[-22:], c)
        if os.path.isfile(rechazo):
            os.remove(rechazo)
    os.rmdir(enlace)
    u.intacto("y no toca nada")

    print("C. DE LA CARPETA DEL USUARIO A OTRO DISCO (con un programa que tarda en salir después de decir «listo»)", flush=True)
    c = u.instalar(["/casa=" + lejos], u.viejo, PRUEBA_TARDA_EN_SALIR="1.5")
    casa = os.path.join(lejos, "TrailerAutomatico")
    ver(c == 0 and programa_en(casa), "el programa, en <casa>\\Programa, con su marca", (c, leer(casa, "Datos", "registro", "instalador.log")[-500:]))
    pm.todo_en(u, casa)
    pm.rutas_al_dia(u, casa)
    pm.intacto(u, "lo de antes sigue entero hasta que la persona diga")
    ver(leer(casa, "Programa", "_internal", "recursos", "audio", "con dueño.mp3") == "la música de la persona"
        and leer(casa, "Programa", "_internal", "recursos", "comun.txt") == "de la nueva", "la música con dueño viaja; lo demás es de la nueva")
    ver(os.path.isjunction(u.viejo) and os.path.realpath(u.viejo) == os.path.realpath(os.path.join(casa, "Programa")),
        "el programa de antes se va y su enlace abre el nuevo")
    u.limpio()
    u.correr(casa, "liberar")
    pm.enlazado(u, casa)
    pm.todo_en(u, casa, "liberado: sigue todo")
    fuera = []
    for d, ds, fs in os.walk(u.yo):
        ds[:] = [x for x in ds if x != "Fotos mías" and not os.path.isjunction(os.path.join(d, x))]
        fuera += [os.path.join(d, f) for f in fs if not f.startswith("estado ")]
    ver(not fuera, "y no queda ni un archivo del programa fuera de la carpeta", fuera[:3])

    print("D. ACTUALIZAR: EN LA MISMA CARPETA, SIN PASAR NADA", flush=True)
    saltar = ("temporal", "registro")
    foto = pm.huella(os.path.join(casa, "Datos"), saltar)
    for args, antes, que in (([], os.path.join(casa, "Programa"), "a mano"), (["/dir=" + os.path.join(casa, "Programa")], None, "la pide el propio programa (/dir)"),
                             (["/dir=" + os.path.join(casa, "Programa")], u.viejo, "igual aunque el registro diga otra cosa")):
        c = u.instalar(args, antes)
        ver(c == 0 and programa_en(casa) and pm.huella(os.path.join(casa, "Datos"), saltar) == foto and os.path.isjunction(u.viejo), que, c)

    print("E. DOS A LA VEZ", flush=True)
    turno = ctypes.windll.kernel32.CreateMutexW(None, 1, "Local\\TrailerAutomatico.Instalador")      # el turno, ocupado: como si ya hubiera otro abierto
    c = u.instalar([], os.path.join(casa, "Programa"))
    ctypes.windll.kernel32.CloseHandle(turno)
    ver(c == 1 and programa_en(casa) and "Ya hay otro instalador abierto" in leer(casa, "Datos", "registro", "instalador.log"), "con otro abierto, se cierra sin tocar nada", c)
    ps = [u.abrir([], os.path.join(casa, "Programa")) for _ in range(2)]
    cs = sorted(p.wait(timeout=1500) for p in ps)               # (con el equipo cargado, el primero puede acabar antes de que el segundo arranque: 0 y 0)
    ver(cs in ([0, 1], [0, 0]) and programa_en(casa), "y dos de golpe no se pisan", cs)

    print("F. A OTRA CARPETA Y VUELTA", flush=True)
    otra = os.path.join(base, "otra", "TrailerAutomatico")
    c = u.instalar(["/casa=" + os.path.dirname(otra)], os.path.join(casa, "Programa"))
    ver(c == 0 and programa_en(otra), "a otro disco", c)
    pm.todo_en(u, otra)
    pm.rutas_al_dia(u, otra)
    ver(os.path.isjunction(os.path.join(casa, "Programa")) and not os.path.exists(os.path.join(casa, "TrailerAutomatico.casa"))
        and os.path.isfile(os.path.join(casa, "Datos", "config.json")), "en la de antes: los datos siguen; el programa, su enlace")
    c = u.instalar(["/casa=" + lejos], os.path.join(otra, "Programa"))
    ver(c == 0 and programa_en(casa) and not os.path.isjunction(os.path.join(casa, "Programa")), "y otra vez a la primera", c)
    pm.todo_en(u, casa)
    pm.rutas_al_dia(u, casa)
    u.correr(casa, "liberar")
    pm.todo_en(u, casa, "liberado: sigue todo")
    pm.enlazado(u, casa)
    u.limpio()

    print("G. SE CIERRA A LA MITAD Y SE VUELVE A INSTALAR", flush=True)
    v = Equipo(base, "Ana", (u.exe, u.prog, u.puente))
    nueva = os.path.join(lejos, "dos", "TrailerAutomatico")
    p = v.abrir(["/casa=" + os.path.dirname(nueva)], v.viejo, PRUEBA_DESPACIO="0.25")
    llevo = os.path.join(nueva, ".mudanza", "llevo.txt")
    for _ in range(400):
        if os.path.isfile(llevo):
            break
        pm.time.sleep(0.1)
    pm.poner(os.path.join(nueva, "Datos", "temporal", "trailer_mudar.txt.parar"), "")      # lo que deja la ventana al cerrarla (PararTarea)
    c = p.wait(timeout=600)
    ver(c == 1 and "Cancelado" in leer(nueva, "Datos", "registro", "instalador.log"), "para en un punto bueno", c)
    v.intacto("lo de antes, entero")
    ver(not os.path.exists(os.path.join(nueva, "Programa")) and os.path.isfile(llevo), "sin programa a medias; lo copiado queda")
    c = v.instalar(["/casa=" + os.path.dirname(nueva)], v.viejo)
    ver(c == 0 and programa_en(nueva), "la segunda vez termina", c)
    pm.todo_en(v, nueva)
    ver(not os.path.exists(os.path.join(nueva, ".mudanza")), "sin nada a medio camino")
    nueva_casa = nueva

    print("H. ACTUALIZARSE SOLO DESDE LA 1.9.144, EN SU SITIO DE SIEMPRE (nadie lo ve ni contesta nada)", flush=True)
    w = Equipo(base, "Lucía Peña", (u.exe, u.prog, u.puente))
    pm.poner(os.path.join(w.viejo, "_internal", "version.txt"), "1.9.144")
    nueva = os.path.join(w.datos, "actualizacion", "Actualizar_Trailer_automatico_9.9.9.exe")      # la pública: el programa pegado al final (construir.ps1, Unir)
    with open(u.exe, "rb") as a, open(os.path.splitext(u.exe)[0] + ".dat", "rb") as b_, open(nueva, "wb") as f:
        cabeza = a.read()
        f.write(cabeza + b_.read() + struct.pack("<q", len(cabeza)) + b"TRAILER1")
    w.exe = nueva
    sitios = [os.path.join(w.yo, x) for x in ("", "AppData/Local", "AppData/Local/Programs", "Videos", "Desktop")]
    habia = [sorted(os.listdir(x)) for x in sitios]
    for args, que in (([], "como la lanza la 1.9.144 (/silencioso /noabrir)"), (["/dir=" + w.viejo], "como la lanzará esta (/dir)")):
        pm.poner(os.path.join(w.viejo, "_internal", "version.txt"), "1.9.144")
        c = w.instalar(args, w.viejo)
        ver(c == 0 and leer(w.viejo, "_internal", "version.txt") == "9.9.9" and os.path.isfile(os.path.join(w.viejo, "Desinstalar.exe")), que, (c, os.listdir(w.temporal)))
        ver(leer(w.viejo, "_internal", "recursos", "audio", "con dueño.mp3") == "la música de la persona", "la música con dueño, conservada")
        w.intacto("datos, licencia, proxies, copias y eventos: ni un byte distinto, y sin enlaces")
        ver([sorted(os.listdir(x)) for x in sitios] == habia, "ninguna marca ni carpeta nueva", [set(os.listdir(x)) ^ set(y) for x, y in zip(sitios, habia)])
        apunte = leer(w.temporal, "trailer_instalador.log")
        ver("Terminado bien" in apunte and "Pasando" not in apunte, "y no pasó nada de sitio", apunte[-300:])
        os.remove(os.path.join(w.temporal, "trailer_instalador.log"))
    donde = os.path.join(base, "donde.py")
    with open(donde, "w", encoding="utf-8") as f:
        f.write(DONDE % pm.NUCLEO)
    env = dict(os.environ, USERPROFILE=w.yo, LOCALAPPDATA=os.path.join(w.yo, "AppData", "Local"), PRUEBA_VIDEOS=w.videos, PYTHONDONTWRITEBYTECODE="1")
    for x in ("TRAILER_CASA", "TRAILER_DATOS", "TRAILER_BASE", "TRAILER_SALIDA"):
        env.pop(x, None)
    r = subprocess.run([sys.executable, donde, w.viejo], env=env, capture_output=True, text=True)
    ve = json.loads(r.stdout or "[]")
    ver(ve == [None, w.datos, w.lic, w.prox, w.esc], "la versión nueva encuentra sus datos, su licencia, sus proxies y sus eventos donde estaban", (ve, r.stderr[-400:]))

    print("I. EL DISCO DE SU TRABAJO CAMBIÓ DE LETRA (lo que dice la ventana)", flush=True)
    cs, q = os.path.join(base, "pregunta.cs"), os.path.join(base, "pregunta.exe")
    with open(cs, "w", encoding="utf-8-sig") as f:
        f.write(PREGUNTA)
    subprocess.run([CSC, "/nologo", "/target:exe", "/out:" + q, cs], check=True, capture_output=True)

    def dice(falta, donde_):
        return subprocess.run([q, u.exe, falta, donde_], capture_output=True, encoding="utf-8").stdout
    ver("ya está aquí" in dice("Q:", nueva_casa), "la carpeta está, con otra letra: «ya está aquí»", dice("Q:", nueva_casa))
    ver("Q:, que no está conectado" in dice("Q:", os.path.join(lejos, "vacía")), "de verdad sin conectar: lo sigue diciendo", dice("Q:", os.path.join(lejos, "vacía")))
    ver("ya está aquí" in dice("-", nueva_casa), "y sin nada raro, como siempre")


def oficio(base, instalador):
    """Un programita que dice con qué icono sale cada IA: nombre, para qué, nombre, para qué…"""
    cs, exe = os.path.join(base, "oficio.cs"), os.path.join(base, "oficio.exe")
    with open(cs, "w", encoding="utf-8-sig") as f:
        f.write('using System; using System.Reflection; class O { static void Main(string[] a) { MethodInfo m = Assembly.LoadFrom(@"%s").GetType("Pelicula").GetMethod("Oficio");'
                ' for (int i = 0; i + 1 < a.Length; i += 2) Console.WriteLine(((string[])m.Invoke(null, new object[] { a[i], a[i + 1] }))[0]); } }' % instalador)
    subprocess.run([CSC, "/nologo", "/target:exe", "/out:" + exe, cs], check=True, capture_output=True)
    return exe


def nuevas(u, base, lejos, toca):
    ver, piezas = pm.ver, (u.exe, u.prog, u.puente)
    if toca("J", "LA VENTANA CABE EN CUALQUIER PANTALLA, Y CENTRADA"):
        mal = []
        for _vez in range(3):                                # (con el equipo al 100 %, una barra de otro programa mueve la ventana justo entonces. Lo que está mal de verdad, lo está siempre)
            mal = [(m, q, f, c) for m, q, f, c in pantallas(base, u.exe, [x[:2] for x in mal]) if f or not c and m != "con los detalles"]
            if not mal:
                break
        ver(not mal, "28 veces: 7 pantallas y 4 momentos, con sus botones dentro", mal[:4])

    if toca("K", "LA VENTANA DE VERDAD: PREGUNTA, PASA LO DE ANTES Y TERMINA"):
        v = Equipo(base, "Noé", piezas)
        nueva = os.path.join(lejos, "K", "TrailerAutomatico")
        marca = os.path.join(nueva, "TrailerAutomatico.casa")
        p = v.abrir(["/casa=" + os.path.dirname(nueva)], v.viejo, True, PRUEBA_DESPACIO="0.06")
        ver(espera(lambda: os.path.isfile(os.path.join(nueva, ".mudanza", "llevo.txt"))) and not os.path.exists(marca) and os.path.isfile(os.path.join(nueva, "Programa", "TrailerAutomatico.exe")),
            "a mitad, la carpeta aún no lleva la marca: quien abra ese programa trabaja con lo de siempre")
        c = p.wait(timeout=1500)
        ver(c == 0 and programa_en(nueva), "termina, y ahora sí la lleva", (c, leer(nueva, "Datos", "registro", "instalador.log")[-600:]))
        pm.todo_en(v, nueva)
        pm.rutas_al_dia(v, nueva)
        pm.intacto(v)
        v.limpio()

    if toca("L", "SE CIERRA LA VENTANA A MITAD, Y AL VOLVER A ABRIRLA SIGUE SOLA DONDE IBA"):
        v = Equipo(base, "Iñaki", piezas)
        nueva = os.path.join(lejos, "L", "TrailerAutomatico")
        p = v.abrir(["/casa=" + os.path.dirname(nueva)], v.viejo, True, PRUEBA_DESPACIO="0.25")
        espera(lambda: cuantos(os.path.join(nueva, ".mudanza")) > 8)
        t = pm.time.time()
        ver(cerrar_ventana(p.pid), "la X")
        p.wait(timeout=600)
        v.intacto("lo de antes, entero")
        ver(not os.path.exists(os.path.join(nueva, "Programa")) and cuantos(os.path.join(nueva, ".mudanza")) > 5, "sin programa a medias; lo copiado queda (paró en %.0f s)" % (pm.time.time() - t))
        c = v.abrir([], v.viejo, True).wait(timeout=1500)       # sin decirle carpeta: la propone ella
        ver(c == 0 and programa_en(nueva), "abierta otra vez, sin elegir nada: termina en la misma carpeta", (c, leer(nueva, "Datos", "registro", "instalador.log")[-500:]))
        pm.todo_en(v, nueva)
        apunte = os.path.join(v.datos, pm.CORTADA)
        ver(not os.path.exists(os.path.join(nueva, ".mudanza")) and leer(apunte).split("\n")[:-1] == [nueva], "sin restos; el apunte espera a que el programa se abra ahí", leer(apunte))
        v.correr(nueva, "abrir")
        ver(not os.path.exists(apunte), "y al abrirlo se va")

    if toca("M", "LAS IA: DESPUÉS DE LO DE ANTES, Y SI FALLAN NO SE DESHACE NADA"):
        for i, (que, modo, ventana, mas, pide) in enumerate((
                ("el programa aún no sabe ponerlas: se salta", None, True, {}, ["cuanto_ias"]), ("las piezas van con el instalador", "piezas", True, {}, ["cuanto_ias", "poner_ias"]),
                ("hay que bajarlas y nadie ha dicho que sí", "bajar", True, {}, ["cuanto_ias"]), ("«Traer de internet»", "bajar", True, {"TRAILER_INSTALADOR_BAJAR": "1"}, ["cuanto_ias", "poner_ias"]),
                ("no caben", "sin_sitio", True, {}, ["cuanto_ias", "poner_ias"]), ("actualizándose sola, no baja nada", "bajar", False, {}, ["cuanto_ias"]))):
            v = Equipo(base, "Eva %d" % i, piezas)
            nueva = os.path.join(lejos, "M%d" % i, "TrailerAutomatico")
            c = v.abrir(["/casa=" + os.path.dirname(nueva)], v.viejo, ventana, TRAILER_INSTALADOR_IAS="1", PRUEBA_IAS=modo or "", **mas).wait(timeout=1500)
            hay = [x.split("|") for x in v.apuntes()]
            ver(c == 0 and programa_en(nueva) and not pm.todo_en(v, nueva, callado=True), "%s: queda instalado" % que, (c, leer(nueva, "Datos", "registro", "instalador.log")[-500:]))
            ver([x[0] for x in hay] == pide and all(x[1] == base and x[2] == "con lo de antes ya pasado" for x in hay), "   y se le pidió lo justo, con la carpeta del instalador", hay)
        dichas = {"Gemma 4: ve y describe cada toma": "ve", "Caras: reconoce a cada persona": "cara", "Whisper: oye lo que se dice": "oye", "Voz: limpia la voz de los votos": "voz",
                  "Ritmo: encuentra el pulso de la música": "ritmo", "Recorte: separa a la persona del fondo": "recorta", "RIFE: cámara lenta de verdad": "mueve", "Nitidez: quita el ruido": "limpia",
                  "SigLIP: las características de cada escena": "ve", "Títulos: escribe los textos": "escribe", "CUDA: el motor de la tarjeta": "motor"}
        sale = subprocess.run([oficio(base, u.exe)] + [x for k in dichas for x in k.split(": ")], capture_output=True, encoding="utf-8").stdout.split()
        ver(sale == list(dichas.values()), "cada una con su icono", list(zip(dichas, sale)))
        log = leer(lejos, "M1", "TrailerAutomatico", "Datos", "registro", "instalador.log")
        ver("IA 3 de 3: IA número 3 (ve y describe cada toma ñ)" in log and "3 IA listas" in log, "cada una queda apuntada", log[-500:])

    if toca("N", "NO CABEN NI ANTES DE EMPEZAR; Y CON UN ARMADO EN MARCHA NO SE INSTALA"):
        v = Equipo(base, "Raúl", piezas)
        nueva = os.path.join(lejos, "N", "TrailerAutomatico")
        pm.poner(os.path.join(base, "IA", "resumen.txt"), "formato=1\nias=31\nwindows=%d\nde otra version=7\n" % 10 ** 16)
        rechazo = os.path.join(v.temporal, "trailer_instalador.log")
        c = v.instalar(["/casa=" + os.path.dirname(nueva)], v.viejo, TRAILER_INSTALADOR_IAS="1")
        ver(c == 1 and "No cabe: hacen falta" in leer(rechazo) and not os.path.exists(nueva), "lo dice y no deja ni la carpeta", (c, os.path.isfile(rechazo) and leer(rechazo)[-300:]))
        shutil.rmtree(os.path.join(base, "IA"))
        v.intacto("lo de antes, entero")
        c = v.instalar(["/casa=" + os.path.dirname(nueva)], v.viejo, TRAILER_INSTALADOR_ARMANDO="1")
        ver(c == 1 and "Hay un armado corriendo" in leer(nueva, "Datos", "registro", "instalador.log") and not os.path.exists(os.path.join(nueva, "Programa")), "armando: espera su turno")
        v.intacto("y no toca nada")

    if toca("O", "MIENTRAS SE PASA LO DE ANTES, EL PROGRAMA DE ANTES NO SE ABRE"):
        cs, viejo = os.path.join(base, "viejo.cs"), os.path.join(base, "TrailerPruebaVieja%d.exe" % os.getpid())
        with open(cs, "w", encoding="utf-8-sig") as f:
            f.write(VIEJO)
        subprocess.run([CSC, "/nologo", "/target:winexe", "/reference:System.Windows.Forms.dll", "/reference:System.Drawing.dll", "/out:" + viejo, cs], check=True, capture_output=True)
        v = Equipo(base, "Sara", piezas)
        nueva = os.path.join(lejos, "O", "TrailerAutomatico")
        p = v.abrir(["/casa=" + os.path.dirname(nueva)], v.viejo, True, PRUEBA_DESPACIO="0.25", TRAILER_INSTALADOR_PROCESO=os.path.splitext(os.path.basename(viejo))[0])
        espera(lambda: os.path.isfile(os.path.join(nueva, ".mudanza", "llevo.txt")))
        abierto, conexion = subprocess.Popen([viejo]), subprocess.Popen([viejo, "--mcp"])
        try:
            ver(espera(lambda: abierto.poll() is not None, 40) and p.poll() is None, "se cierra solo, y la mudanza sigue")
            ver(conexion.poll() is None, "la conexión con Claude, sin ventana, no se toca")
        finally:
            for x in (abierto, conexion):
                x.poll() is None and x.kill()
        c = p.wait(timeout=1500)
        ver(c == 0 and programa_en(nueva), "y termina", c)
        pm.todo_en(v, nueva)

    if toca("P", "NO CABE EN ESE DISCO: EL BOTÓN «USAR …» LLEVA AL QUE TIENE MÁS SITIO"):
        zona = os.path.join(lejos, "P")
        gb = {"lleno": 1, "chico": 2, "mediano": 50, "grande": 500, "otro": 300}      # carpetas que hacen de disco: nada se escribe en la raíz de los de verdad
        for x in gb:
            os.makedirs(os.path.join(zona, x))

        def discos(*cuales):
            return ";".join("%s=%d" % (os.path.join(zona, x), gb[x] * 10 ** 9) for x in cuales)

        def dice(cuales, **mas):
            """Lo que se ve al elegir el disco lleno: (el botón, ¿se puede pulsar?, el motivo)."""
            f = os.path.join(base, "usar.png")
            subprocess.run([u.exe, "/vista", "/elegir", "/casa=" + os.path.join(zona, "lleno"), "/captura=" + f, "/en=4"], timeout=600,
                           env=dict(os.environ, TRAILER_INSTALADOR_PRUEBA="1", TRAILER_INSTALADOR_DISCOS=discos(*cuales), **mas))
            l = leer(f + ".dice.txt").splitlines()
            os.remove(f + ".dice.txt")
            return l[0], l[1], l[2], os.path.relpath(l[3], zona)
        suyo, letra = os.path.join("lleno", "TrailerAutomatico"), os.path.splitdrive(zona)[0].upper()
        falta = "No cabe: hacen falta 3 GB y en %s hay 1 GB libres." % letra
        ver(dice(("lleno", "chico", "mediano", "grande", "otro")) == ("USAR " + letra, "sí", falta, suyo), "lo dice, y ofrece otro disco", dice(("lleno", "chico", "mediano", "grande", "otro")))
        ver(dice(("lleno", "chico")) == ("INSTALAR", "no", falta, suyo), "si no cabe en ninguno, no ofrece nada ni deja seguir", dice(("lleno", "chico")))
        pm.poner(os.path.join(base, "IA", "resumen.txt"), "ias=31\nwindows=60000000000\n")
        ver(dice(("lleno", "mediano"), TRAILER_INSTALADOR_IAS="1")[:2] == ("INSTALAR", "no") and dice(("lleno", "mediano", "otro"), TRAILER_INSTALADOR_IAS="1")[:2] == ("USAR " + letra, "sí"),
            "y cuenta lo que pesan las IA: en 50 GB ya no caben, en 300 sí")
        shutil.rmtree(os.path.join(base, "IA"))
        v = Equipo(base, "Olga", piezas)
        c = v.abrir(["/casa=" + os.path.join(zona, "lleno")], v.viejo, True, TRAILER_INSTALADOR_DISCOS=discos("lleno", "chico", "mediano", "grande", "otro")).wait(timeout=1500)
        nueva = os.path.join(zona, "grande", "TrailerAutomatico")
        ver(c == 0 and programa_en(nueva), "se pulsa, y se instala en el que tiene más sitio", (c, os.listdir(os.path.join(zona, "grande"))))
        pm.todo_en(v, nueva)
        pm.intacto(v)
        ver(not [x for x in gb if x != "grande" and os.listdir(os.path.join(zona, x))], "y en los demás no queda ni una carpeta", {x: os.listdir(os.path.join(zona, x)) for x in gb})


    def registro(casa):
        p = os.path.join(casa, "Datos", "registro", "instalador.log")
        return leer(p) if os.path.isfile(p) else ""

    def instalado(casa):
        """Del todo: con su marca y con lo que se deja al hacer los accesos y el registro de Windows."""
        return programa_en(casa) and os.path.isfile(os.path.join(casa, "Programa", "Desinstalar.exe"))

    if toca("Q", "SE VA LA LUZ PONIENDO LAS IA: EL PROGRAMA YA ESTÁ INSTALADO, Y NADA DE LO QUE SE HAGA DESPUÉS SE PIERDE"):
        v = Equipo(base, "Luz", piezas)
        nueva = os.path.join(lejos, "Q", "TrailerAutomatico")
        p = v.abrir(["/casa=" + os.path.dirname(nueva)], v.viejo, True, TRAILER_INSTALADOR_IAS="1", PRUEBA_IAS="piezas", PRUEBA_IA_PASO="4")
        ver(espera(lambda: "IA 1 de 3" in registro(nueva), 400) and instalado(nueva), "las IA son lo último: con la primera a medias ya está todo lo demás", registro(nueva)[-500:])
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)      # (este instalador, que lo abrió esta prueba, y su tarea)
        p.wait(timeout=60)
        pm.todo_en(v, nueva)
        pm.intacto(v)
        v.apuntes()
        # lo peor: unos días más con el programa de antes, y otro día se instala en la misma carpeta
        hoy = {os.path.join(v.datos, "config.json"): "config", os.path.join(v.datos, "analisis", "estado_programa.json"): "estado", os.path.join(v.evento, "VIDEO TERMINADO", "15 MIN.mp4"): "video"}
        for x, que in hoy.items():
            pm.poner(x, json.dumps({"de hoy": que}), pm.time.time() + 60)
        c = v.abrir(["/casa=" + os.path.dirname(nueva)], v.viejo, True, TRAILER_INSTALADOR_IAS="1", PRUEBA_IAS="piezas").wait(timeout=1500)
        ev = os.path.join("EVENTOS TERMINADOS", os.path.basename(v.evento), "VIDEO TERMINADO", "15 MIN.mp4")
        hay = [os.path.isfile(os.path.join(nueva, x)) and "de hoy" in leer(nueva, x) for x in (os.path.join("Datos", "config.json"), os.path.join("Datos", "analisis", "estado_programa.json"), ev)]
        ver(c == 0 and instalado(nueva) and all(hay), "instalado otra vez en la misma carpeta, manda lo de hoy", (c, hay, registro(nueva)[-400:]))
        ver([x.split("|")[0] for x in v.apuntes()] == ["cuanto_ias", "poner_ias"] and "3 IA listas" in registro(nueva), "y las IA se terminan de poner")

    if toca("R", "«MÁS TARDE» Y LA X, MIENTRAS AÚN SE MIRA QUÉ IA FALTAN: SE LES HACE CASO"):
        for i, (que, hacer) in enumerate((("«MÁS TARDE»", lambda pid: pulsar(pid, "MÁS TARDE")), ("la X", cerrar_ventana))):
            v = Equipo(base, "Paz %d" % i, piezas)
            nueva = os.path.join(lejos, "R%d" % i, "TrailerAutomatico")
            p = v.abrir(["/casa=" + os.path.dirname(nueva)], v.viejo, True, TRAILER_INSTALADOR_IAS="1", PRUEBA_IAS="piezas", PRUEBA_CUANTO="12", PRUEBA_IA_PASO="0.5")
            ver(espera(lambda: os.path.isfile(os.path.join(nueva, "Datos", "temporal", "trailer_cuanto_ias.txt")), 400) and espera(lambda: hacer(p.pid), 10), que)
            c = p.wait(timeout=600)
            pm.time.sleep(5)
            hay = [x.split("|")[0] for x in v.apuntes()]
            ver(c == 0 and hay == ["cuanto_ias"], "   no se pone ninguna, ni sola después", (c, hay, registro(nueva)[-300:]))
            ver(instalado(nueva) and not pm.todo_en(v, nueva, callado=True), "   y el programa queda instalado")

    if toca("S", "D: -> E: -> D: -> E: SIN «LIBERAR»: CADA VEZ ESTÁ TODO, Y LO ÚLTIMO"):
        for i, con_usb in enumerate((False, True)):
            v = Equipo(base, "Ida %d" % i, piezas)
            if not con_usb:                                  # (aún no ha copiado ninguna memoria USB: la primera, en la tercera parada)
                pm.limpiar(v.usb)
            d, e = (os.path.join(lejos, x, "S%d" % i, "TrailerAutomatico") for x in ("d_d", "d_e"))
            antes, mal = v.viejo, []
            for k, casa in enumerate((d, e, d, e)):
                c = v.instalar(["/casa=" + os.path.dirname(casa)], antes)
                hay = pm.huella(casa, ("Programa", "Lo de antes", ".mudanza"))
                falta = [x for x in (os.path.join("Datos", "config.json"), os.path.join("Datos", "analisis", "estado_programa.json"), os.path.join("Datos", "licencia", "licencia.dat"))
                         + tuple(os.path.join("Datos", "plantillas_eventos", "P%d" % j, "T.drp") for j in range(k))
                         + tuple(os.path.join("EVENTOS TERMINADOS", "EVENTO TERMINADO - N%d" % j, "V.mp4") for j in range(k)) if x not in hay]
                if c or falta or k and '"parada": %d' % (k - 1) not in leer(casa, "Datos", "config.json"):
                    mal.append((k + 1, c, falta, leer(casa, "Datos", "config.json")[:80] if os.path.isfile(os.path.join(casa, "Datos", "config.json")) else "sin config", registro(casa)[-300:]))
                    break
                pm.poner(os.path.join(casa, "Datos", "config.json"), json.dumps({"parada": k}), pm.time.time() + 100 * (k + 1))      # trabaja un poco
                pm.poner(os.path.join(casa, "Datos", "plantillas_eventos", "P%d" % k, "T.drp"), b"drp %d" % k * 50)
                pm.poner(os.path.join(casa, "EVENTOS TERMINADOS", "EVENTO TERMINADO - N%d" % k, "V.mp4"), b"video %d" % k * 90)
                if k == 2:
                    pm.poner(os.path.join(casa, "Material copiado", "tarjeta 1", "C0099.MP4"), b"usb" * 900, 1_700_000_000)
                antes = os.path.join(casa, "Programa")
            ver(not mal, "cuatro paradas, %s" % ("con su copia de la memoria USB" if con_usb else "y la primera memoria USB, en la tercera"), mal)


    if toca("U", "LA CARPETA ELEGIDA SOLO TIENE UN ENLACE A OTRA, DONDE ESTÁ TODO: LO TRAE, Y EL INSTALADOR NO SE QUEDA ESPERANDO"):
        v = Equipo(base, "Ulises", piezas)                   # (se empezó en una, se empezó en otra, y se vuelve a la primera)
        una, otra = (os.path.join(base, x, "TrailerAutomatico") for x in ("U1", "U2"))
        ver(v.instalar(["/casa=" + os.path.dirname(otra)], v.viejo) == 0, "está todo en la otra")
        shutil.rmtree(os.path.join(otra, "Programa"))
        os.remove(os.path.join(otra, "TrailerAutomatico.casa"))      # (que no llegó a registrarse)
        os.makedirs(una)
        for x in ("Datos", "Proxies", "Material copiado"):
            subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(una, x), os.path.join(otra, x)], capture_output=True, check=True)
        os.rmdir(v.datos)
        subprocess.run(["cmd", "/c", "mklink", "/J", v.datos, os.path.join(una, "Datos")], capture_output=True, check=True)
        t = pm.time.time()
        c = v.instalar(["/casa=" + os.path.dirname(una)], v.viejo)
        ver(c == 0 and instalado(una) and not os.path.isjunction(os.path.join(una, "Datos")), "termina bien, en %.0f s" % (pm.time.time() - t), (c, registro(una)[-600:]))
        pm.todo_en(v, una)

    if toca("T", "SI TODO YA LLEGÓ A ESE DISCO, NO PIDE OTRA VEZ EL SITIO"):
        zona, viejo = os.path.join(lejos, "T"), os.path.join(base, "T viejo")
        casa, llego = os.path.join(zona, "lleno", "TrailerAutomatico"), 50 * 10 ** 9
        os.makedirs(viejo), os.makedirs(casa)
        with open(os.path.join(viejo, "de mentira.mov"), "wb") as f:      # dice que mide 50 GB y no ocupa nada
            ctypes.windll.kernel32.DeviceIoControl(ctypes.c_void_p(msvcrt.get_osfhandle(f.fileno())), 0x900C4, None, 0, None, 0, ctypes.byref(ctypes.c_ulong()), None)
            f.truncate(llego)

        def dice():
            f = os.path.join(base, "sitio.png")
            subprocess.run([u.exe, "/vista", "/elegir", "/casa=" + os.path.dirname(casa), "/captura=" + f, "/en=4"], timeout=600,
                           env=dict(os.environ, TRAILER_INSTALADOR_PRUEBA="1", TRAILER_INSTALADOR_DATOS=viejo, TRAILER_INSTALADOR_DISCOS="%s=%d" % (os.path.dirname(casa), 5 * 10 ** 9)))
            l = leer(f + ".dice.txt").splitlines()
            os.remove(f + ".dice.txt")
            return l[1], l[2]
        ver(dice()[0] == "no" and "hacen falta" in dice()[1], "la primera vez, no cabe", dice())
        pm.poner(os.path.join(casa, "Datos", "llego.txt"), str(llego))
        ver(dice()[0] == "sí", "con todo ya allí (no llegó a registrarse), cabe", dice())
        pm.poner(os.path.join(casa, ".mudanza", "llevo.txt"), str(10 ** 9))
        ver(dice()[0] == "no", "a medias manda lo que lleva: aún no cabe", dice())
        shutil.rmtree(os.path.join(casa, ".mudanza"))
        os.rename(os.path.join(casa, "Datos"), os.path.join(zona, "la de verdad"))
        subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(casa, "Datos"), os.path.join(zona, "la de verdad")], capture_output=True, check=True)
        ver(dice()[0] == "no", "y si «Datos» es un enlace a otra carpeta, aquí no hay nada", dice())
        os.rmdir(os.path.join(casa, "Datos"))


def main():
    otro = os.path.abspath(sys.argv[sys.argv.index("--otro-disco") + 1] if "--otro-disco" in sys.argv else os.path.splitdrive(PROG)[0] + "\\")
    base, lejos = tempfile.mkdtemp(prefix="ins_"), tempfile.mkdtemp(prefix="ins_", dir=otro)
    solo = sys.argv[sys.argv.index("--solo") + 1].upper().split(",") if "--solo" in sys.argv else None

    def toca(letra, que):
        if solo and letra not in solo:
            return False
        print("%s. %s" % (letra, que), flush=True)
        return True
    try:
        u = Equipo(base, "José", compilar(base))

        if not solo:
            de_siempre(u, base, lejos)
        nuevas(u, base, lejos, toca)
    finally:
        for d in (base, lejos):
            pm.limpiar(d)
            if os.path.exists(d):
                print("queda por recoger:", d)
    print("TODO BIEN" if not pm.MAL else "FALLAN %d: %s" % (len(pm.MAL), " | ".join(pm.MAL)))
    return 1 if pm.MAL else 0


if __name__ == "__main__":
    sys.exit(main())

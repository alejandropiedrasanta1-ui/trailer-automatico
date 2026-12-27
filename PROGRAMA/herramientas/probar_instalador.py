# -*- coding: utf-8 -*-
"""
probar_instalador.py - (24-dic) El instalador de Windows DE VERDAD (compilar/windows/Instalador.cs, compilado aquí) con un programa
de mentira y un usuario inventado (probar_mudanza.Usuario): elegir la carpeta, pasar lo de antes, actualizar, cambiar de carpeta y
volver, y fallar a tiempo. No toca la instalación de la persona, ni el registro, ni los accesos (TRAILER_INSTALADOR_PRUEBA=1). Y la
ventana de verdad (25-dic), hecha entera pero sin verse ni quitar el teclado a nadie: que quepa en cualquier pantalla, que instale, que se
pueda cerrar a mitad y seguir, y las IA (de mentira). Regla que valen todas: lo de antes no se borra (en otro disco sigue entero hasta que
la persona diga «Liberar»).

  python PROGRAMA/herramientas/probar_instalador.py [--otro-disco E:/algo] [--solo J,K]
  python PROGRAMA/herramientas/probar_instalador.py --ias "D:/TRAILER PAQUETE IA/IA" --en D:/carpeta [--nivel w0] [--fotos <carpeta>]
      el recorrido entero con las piezas de VERDAD al lado (escribe lo que pesen: de 5,6 a 36 GB) y una foto de cada pantalla
"""
import ctypes
import io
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
    if (a.Length > 1 && a[0] == "--mcp")                     // abierto por la conexión con Claude: su .exe y base_library.zip, cogidos IGUAL que el de verdad (COGIDOS): ni borrar ni renombrar
      using (FileStream x = new FileStream(yo, FileMode.Open, FileAccess.Read, FileShare.ReadWrite),
                        y = new FileStream(Path.Combine(Path.GetDirectoryName(yo), "_internal\\base_library.zip"), FileMode.Open, FileAccess.Read, FileShare.ReadWrite)) {
        File.WriteAllText(a[1], "abierto"); System.Threading.Thread.Sleep(240000); return 0; }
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
if sys.argv[2] in ("cuanto_ias", "poner_ias") and os.environ.get("PRUEBA_IAS") == "de verdad":      # (--ias: paquete_ia.py y las piezas de verdad)
    sys.exit(tareas.correr(sys.argv[2], sys.argv[3], (sys.argv[4:] or [None])[0]))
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
NIVEL = r'''
using System; using System.Globalization; using System.Reflection;
class N {
  static void Main(string[] a) {                             // instalador, y pares tarjeta-memoria: el nivel de cada uno; luego, lo que mide aquí y lo que dice de las IA
    BindingFlags b = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static;
    CultureInfo c = CultureInfo.InvariantCulture;
    Type t = Assembly.LoadFrom(a[0]).GetType("Instalador");
    for (int i = 1; i + 1 < a.Length; i += 2) Console.WriteLine(t.GetMethod("NivelDe", b).Invoke(null, new object[] { double.Parse(a[i], c), double.Parse(a[i + 1], c) }));
    Console.WriteLine(((double)t.GetMethod("VideoNvidia", b).Invoke(null, null)).ToString("0.0", c));
    Console.WriteLine(((double)t.GetMethod("Ram", b).Invoke(null, null)).ToString("0.0", c));
    long[] r = (long[])t.GetMethod("ResumenIAs", b).Invoke(null, null);
    Console.WriteLine(r == null ? "sin IA" : r[0] + " " + r[1]);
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
# MEDIDO con la 1.9.147 de verdad abierta con --mcp, sin hacer nada: qué deja hacer con cada archivo (0 = sí; 32 = en uso). [leer compartiendo todo, leer sin dejar escribir, leer sin compartir, escribir
# compartiendo todo, borrar o renombrar]. De sus 4.427 archivos, solo estos dos no se dejan renombrar
COGIDOS = {"TrailerAutomatico.exe": [0, 0, 32, 32, 32], "_internal\\base_library.zip": [0, 0, 32, 0, 32]}


def que_deja(p):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    out = []
    for acceso, comparte in ((0x80000000, 7), (0x80000000, 1), (0x80000000, 0), (0x40000000, 7), (0x10000, 7)):
        h = k.CreateFileW(ctypes.c_wchar_p(p), acceso, comparte, None, 3, 0, None)
        out.append(ctypes.get_last_error() if h in (None, ctypes.c_void_p(-1).value) else 0)
        if not out[-1]:
            k.CloseHandle(ctypes.c_void_p(h))
    return out


class Cogido:
    """Un archivo abierto por otro sin dejar borrarlo ni renombrarlo (compartir: 3, leer y escribir; 0, nada: tampoco leerlo)."""

    def __init__(self, p, compartir=3):
        self.k = ctypes.WinDLL("kernel32")
        self.k.CreateFileW.restype = ctypes.c_void_p
        self.h = self.k.CreateFileW(ctypes.c_wchar_p(p), 0x80000000, compartir, None, 3, 0, None)

    def __enter__(self):
        return self

    def __exit__(self, *_x):
        self.k.CloseHandle(ctypes.c_void_p(self.h))


def modulos(otro_orden=False, otro_contenido=False):
    """Un base_library.zip: los mismos módulos, en ese orden o al revés (pesa igual); con otro_contenido, uno cambiado (y pesa igual)."""
    b, nombres = io.BytesIO(), ["mod_%02d.pyc" % i for i in range(12)]
    with zipfile.ZipFile(b, "w", zipfile.ZIP_STORED) as z:
        for n in reversed(nombres) if otro_orden else nombres:
            c = (n * 200).encode()
            z.writestr(zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), c if not (otro_contenido and n == nombres[3]) else b"X" + c[1:])
    return b.getvalue()


def otra_fecha(exe, bytes_=4):
    """Ese .exe con otra fecha de compilación (como de una versión a otra); con muchos bytes_, otro arrancador que pesa lo mismo."""
    b = bytearray(exe)
    e = int.from_bytes(b[0x3C:0x40], "little")
    for i in range(4):
        b[e + 8 + i] ^= 0x5A
    for i in range(bytes_ - 4):
        b[len(b) // 3 + i] ^= 0x5A
    return bytes(b)


MOTOR = 'public static class M { public static string V = "version %s"; }'
AYUDA = r'''
using System; using System.IO; using System.Runtime.InteropServices; using System.Threading;
class A {                                                    // un .exe del programa con su .dll cargada, y que sigue vivo (la conexión con Claude, un proceso que Windows no suelta)
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern IntPtr LoadLibraryW(string f);
  static void Main(string[] a) {
    IntPtr h = LoadLibraryW(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "motor.dll"));
    File.WriteAllText(a[0], (h == IntPtr.Zero ? "no" : "si") + " version %s");
    Thread.Sleep(240000);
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
    for v in ("uno", "dos"):                                 # dos versiones que pesan lo mismo y por dentro no son iguales
        for fuente, tipo, nombre in ((MOTOR, "library", "motor_%s.dll" % v), (AYUDA, "winexe", "ayuda_%s.exe" % v)):
            with open(os.path.join(zona, "v.cs"), "w", encoding="utf-8-sig") as f:
                f.write(fuente.replace("%s", v))
            subprocess.run([CSC, "/nologo", "/target:" + tipo, "/out:" + os.path.join(zona, nombre), os.path.join(zona, "v.cs")], check=True, capture_output=True)
    with zipfile.ZipFile(os.path.splitext(exe)[0] + ".dat", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(prog, "TrailerAutomatico.exe")
        z.write(os.path.join(zona, "motor_dos.dll"), "_internal/motor.dll")
        z.write(os.path.join(zona, "ayuda_dos.exe"), "_internal/ayuda.exe")
        z.writestr("_internal/version.txt", "9.9.9")
        z.writestr("_internal/base_library.zip", modulos())
        z.writestr("_internal/pagina.qml", "Item { width: 200 }")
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

    def con_las_ia(si=True):
        """La carpeta IA junto al instalador (solo su resumen, y que no pese): sin ella, el instalador ni las nombra."""
        shutil.rmtree(os.path.join(base, "IA"), ignore_errors=True)
        if si:
            pm.poner(os.path.join(base, "IA", "resumen.txt"), "formato=1\nias=3\nwindows=1000\n")

    if toca("M", "LAS IA: DESPUÉS DE LO DE ANTES, Y SI FALLAN NO SE DESHACE NADA; SIN SU CARPETA AL LADO, DE INTERNET"):
        con_las_ia(False)
        for i, ventana in enumerate((True, False)):
            v = Equipo(base, "Sol %d" % i, piezas)
            nueva = os.path.join(lejos, "Sol%d" % i, "TrailerAutomatico")
            c = v.abrir(["/casa=" + os.path.dirname(nueva)], v.viejo, ventana, TRAILER_INSTALADOR_IAS="1", PRUEBA_IAS="bajar", TRAILER_INSTALADOR_BAJAR="1").wait(timeout=1500)
            log = leer(nueva, "Datos", "registro", "instalador.log")
            # (27-dic) antes, ni una palabra, y nadie las ponía: con ventana se bajan de su página; en silencio (una actualización), solo dice que faltan
            ver(c == 0 and programa_en(nueva) and (" IA listas" in log) == ventana and ("Faltan IA por bajar" in log) != ventana,
                "sin la carpeta IA: instalado, y las IA, de internet" if ventana else "sin la carpeta IA, en silencio: instalado, y dice que faltan", (c, log[-300:]))
        con_las_ia()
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
        con_las_ia(False)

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
        con_las_ia()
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
        con_las_ia(False)

    if toca("R", "«MÁS TARDE» Y LA X, MIENTRAS AÚN SE MIRA QUÉ IA FALTAN: SE LES HACE CASO"):
        con_las_ia()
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

        con_las_ia(False)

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


    if toca("V", "UN .exe Y UNA .dll EN USO QUE CAMBIARON (Y PESAN LO MISMO): SE PONEN LOS NUEVOS SIN CERRAR A NADIE"):
        import mudanza
        v = Equipo(base, "Hugo", piezas)
        nueva = os.path.join(lejos, "V", "TrailerAutomatico")
        programa = os.path.join(nueva, "Programa")
        dentro = os.path.join(programa, "_internal")
        cuales = ("motor.dll", "ayuda.exe", os.path.join("lib", "3.bin"), os.path.join("recursos", "comun.txt"))

        def ahora():
            return {x: open(os.path.join(dentro, x), "rb").read() for x in cuales}

        def viejos():
            return sorted(os.path.join(os.path.relpath(d, dentro), f) for d, _ds, fs in os.walk(dentro) for f in fs if ".viejo" in f)

        def de_antes():
            """Como si la instalada fuera la anterior: lo mismo de grande, distinto por dentro."""
            shutil.copyfile(os.path.join(base, "motor_uno.dll"), os.path.join(dentro, "motor.dll"))
            shutil.copyfile(os.path.join(base, "ayuda_uno.exe"), os.path.join(dentro, "ayuda.exe"))
            with open(os.path.join(dentro, "lib", "3.bin"), "wb") as f:
                f.write(b"v" * 40000)
        ver(v.instalar(["/casa=" + os.path.dirname(nueva)], v.viejo) == 0, "instalado")
        buenos = ahora()
        de_antes()
        antes, listo = ahora(), os.path.join(base, "cargada.txt")
        ver(all(len(antes[x]) == len(buenos[x]) for x in cuales) and [x for x in cuales if antes[x] != buenos[x]] == list(cuales[:3]), "la anterior pesa igual, y tres archivos no son iguales")
        vivo = subprocess.Popen([os.path.join(dentro, "ayuda.exe"), listo])
        with open(os.path.join(dentro, "recursos", "comun.txt"), "rb"):      # y un sonido abierto en DaVinci, que no cambió
            espera(lambda: os.path.isfile(listo) and leer(listo))
            c = v.instalar(["/casa=" + os.path.dirname(nueva)], programa)
            ver(c == 0 and vivo.poll() is None and leer(listo) == "si version uno" and ahora() == buenos, "los nuevos en su sitio, y el que estaba abierto sigue vivo",
                (c, vivo.poll(), [x for x in cuales if ahora()[x] != buenos[x]], registro(nueva)[-500:]))
        lista = os.path.join(programa, "_apartados.txt")
        ver(viejos() == [".\\ayuda.exe.viejo", ".\\motor.dll.viejo"] and len(leer(lista).split()) == 2, "los de antes, apartados y apuntados; el que nadie usaba ya se fue", viejos())
        ver(mudanza.limpiar_apartados(programa) == 2 and len(viejos()) == 2, "al abrir el programa, si aún se usan, se quedan")
        de_antes()                                           # otra actualización, con aquel aún vivo y otro de la siguiente
        os.remove(listo)
        otro = subprocess.Popen([os.path.join(dentro, "ayuda.exe"), listo])
        espera(lambda: os.path.isfile(listo) and leer(listo))
        with open(os.path.join(dentro, "recursos", "comun.txt"), "rb"):
            c = v.instalar(["/casa=" + os.path.dirname(nueva)], programa)
        ver(c == 0 and ahora() == buenos and vivo.poll() is None and otro.poll() is None and len(viejos()) == len(leer(lista).split()) == 4, "otra encima: los de las dos veces siguen apuntados", (c, viejos(), leer(lista)))
        vivo.kill(), vivo.wait()
        ver(espera(lambda: mudanza.limpiar_apartados(programa) == 2, 20) and len(viejos()) == 2, "   se cierra uno, y se van los suyos", viejos())
        otro.kill(), otro.wait()
        ver(espera(lambda: mudanza.limpiar_apartados(programa) == 0, 20) and not viejos() and not os.path.exists(lista) and ahora() == buenos, "y cuando nadie los usa, se van", viejos())
        de_antes()
        ctypes.windll.kernel32.CreateFileW.restype = ctypes.c_void_p
        cerrado = ctypes.windll.kernel32.CreateFileW(os.path.join(dentro, "recursos", "comun.txt"), 0x80000000, 0, None, 3, 0, None)      # abierto sin dejar ni leerlo, y no cambió
        c = v.instalar(["/casa=" + os.path.dirname(nueva)], programa)
        ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(cerrado))
        ver(c == 0 and ahora() == buenos and "sin poder leerlos" in registro(nueva), "uno que no se deja ni leer y pesa lo mismo no para la instalación", (c, registro(nueva)[-400:]))
        de_antes()
        with open(os.path.join(dentro, "motor.dll"), "rb"):  # cambió, y quien lo abrió no deja ni renombrarlo
            c = v.instalar(["/casa=" + os.path.dirname(nueva)], programa)
            ver(c == 1 and "archivos ocupados que cambiaron: _internal\\motor.dll" in registro(nueva) and "NO SE PUDO: Otro programa no suelta unos archivos. Reinicia el equipo" in registro(nueva) and ahora() == antes and not viejos() and not os.path.exists(lista),
                "si uno no se deja ni apartar, no se toca nada y lo dice", (c, viejos(), registro(nueva)[-400:]))
        os.rename(os.path.join(dentro, "motor.dll"), os.path.join(dentro, "motor.dll.viejo"))      # se fue la luz entre apartar uno y poner el nuevo
        pm.poner(lista, "_internal\\motor.dll.viejo\n..\\fuera.viejo\n")
        pm.poner(os.path.join(nueva, "fuera.viejo"), "de la persona")
        ver(mudanza.limpiar_apartados(programa) == 1 and viejos() == [".\\motor.dll.viejo"], "si falta el que lo sustituye, el programa no lo borra: es lo único que hay")
        c = v.instalar(["/casa=" + os.path.dirname(nueva)], programa)
        ver(c == 0 and ahora() == buenos and not viejos() and os.path.isfile(os.path.join(nueva, "fuera.viejo")), "instalado otra vez, todo en orden, y lo de fuera ni se mira", (c, viejos()))

    if toca("Y", "LAS IA QUE PUEDE MOVER CADA EQUIPO: LA VENTANA Y EL PROGRAMA DICEN SIEMPRE LO MISMO"):
        import equipo
        import paquete_ia
        import rendimiento
        cs, mide = os.path.join(base, "nivel.cs"), os.path.join(base, "nivel.exe")
        with open(cs, "w", encoding="utf-8-sig") as f:
            f.write(NIVEL)
        subprocess.run([CSC, "/nologo", "/out:" + mide, cs], check=True, capture_output=True)
        equipos = [(0, 8), (0, 64), (2, 16), (4, 32), (5.6, 32), (5.7, 32), (6, 32), (6, 8), (8, 64), (9.9, 64), (10, 23.9), (10, 24), (10, 64), (11.9, 32), (12, 64), (12, 16), (16, 64), (24, 15.8), (24, 128), (16, 0)]
        entorno = {k: v for k, v in os.environ.items() if k not in ("TRAILER_IA_NIVEL", "TRAILER_VRAM_GB")}

        def ventana(*a, **mas):
            return subprocess.run([mide, piezas[0], *(str(x) for e in a for x in e)], env=dict(entorno, **mas), capture_output=True, text=True).stdout.split("\n")
        dice, reales = ventana(*equipos), (rendimiento.vram_gb, equipo.datos)
        os.environ.pop("TRAILER_IA_NIVEL", None), os.environ.pop("TRAILER_VRAM_GB", None)
        suyo = []
        for v, ram in equipos:
            rendimiento.vram_gb, equipo.datos = (lambda v=v: float(v)), (lambda ram=ram: {"ram_gb": ram})
            suyo.append(paquete_ia.nivel())
        rendimiento.vram_gb, equipo.datos = reales
        ver(dice[:len(equipos)] == suyo and set(suyo) == {"w0", "w4", "w6", "w10", "w12"}, "%d equipos inventados" % len(equipos), [(e, a, b) for e, a, b in zip(equipos, dice, suyo) if a != b])
        ver([float(x) for x in dice[len(equipos):len(equipos) + 2]] == [float(rendimiento.vram_gb()), float(equipo._ram()[0])], "y en este miden igual la tarjeta y la memoria",
            (dice[len(equipos):], rendimiento.vram_gb(), equipo._ram()[0]))
        ias = os.path.join(base, "IA")
        pm.poner(os.path.join(ias, "resumen.txt"), "formato=1\nias=23\nwindows=36319229472\nmac=5\nwindows_w0=5560648471\nwindows_w6=14514901856\nwindows_w10=26756161460\nwindows_w12=36319229472\n"
                 "ias_w0=9\nias_w6=15\nias_w10=21\nias_w12=23\n")
        hay = [ventana(TRAILER_IA_NIVEL=n)[2] for n in ("w0", "w6", "w10", "w12")]
        ver(hay == ["9 5560648471", "15 14514901856", "21 26756161460", "23 36319229472"], "el sitio que pide es el de ese equipo", hay)
        pm.poner(os.path.join(ias, "resumen.txt"), "formato=1\nias=31\nwindows=27600000000\n")
        ver(ventana(TRAILER_IA_NIVEL="w0")[2] == "31 27600000000", "con un paquete de antes de los niveles, el de siempre")
        shutil.rmtree(ias)
        # (27-dic, la persona: «que de verdad descargue las IA locales») antes no decía nada y nadie las ponía: ahora cuenta las que bajará de su página oficial
        import ia_origen
        toca_ = {n: [ia for ia in ia_origen.lista() if n in ia["en"] and not ia.get("cerrado")] for n in ("w0", "w4", "w6", "w10", "w12")}
        ver([ventana(TRAILER_IA_NIVEL=n)[2] for n in toca_] == ["%d %d" % (len(v), sum(ia_origen.ocupa(ia) for ia in v)) for v in toca_.values()],
            "sin la carpeta IA, las que bajará de internet para ese equipo")

    if toca("X", "UN PROCESO QUE NO SE SUELTA, Y DOS ACTUALIZACIONES SEGUIDAS: QUEDA LA NUEVA, ENTERA"):
        import mudanza
        x = Equipo(base, "Nora", piezas)
        nueva = os.path.join(lejos, "X", "TrailerAutomatico")
        programa = os.path.join(nueva, "Programa")
        dentro, listo = os.path.join(programa, "_internal"), os.path.join(base, "cargada_x.txt")

        def ahora():
            return {os.path.relpath(os.path.join(d, f), programa): open(os.path.join(d, f), "rb").read() for d, _ds, fs in os.walk(programa) for f in fs
                    if not os.path.relpath(d, programa).startswith(("_anterior", "_nueva")) and ".viejo" not in f and f not in ("_apartados.txt", "Desinstalar.exe")}
        ver(x.instalar(["/casa=" + os.path.dirname(nueva)], x.viejo) == 0, "instalado")
        buenos, vivos = ahora(), []
        for k in range(3):                                 # cada vez, la instalada es «la anterior» (pesa igual, distinta por dentro) y un proceso suyo se queda vivo
            for f, de in (("motor.dll", "motor_uno.dll"), ("ayuda.exe", "ayuda_uno.exe")):
                shutil.copyfile(os.path.join(base, de), os.path.join(dentro, f))
            for f in os.listdir(os.path.join(dentro, "lib")):
                with open(os.path.join(dentro, "lib", f), "wb") as g:
                    g.write(b"v" * 40000)
            pm.poner(os.path.join(dentro, "recursos", "musica", "TU MUSICA", "%d.mp3" % k), "suya %d" % k)
            if os.path.isfile(listo):
                os.remove(listo)
            vivos.append(subprocess.Popen([os.path.join(dentro, "ayuda.exe"), listo]))
            espera(lambda: os.path.isfile(listo) and leer(listo))
            c, hay = x.instalar(["/casa=" + os.path.dirname(nueva)], programa), ahora()
            distintos = [f for f in buenos if hay.get(f) != buenos[f]]
            suya = [j for j in range(k + 1) if not os.path.isfile(os.path.join(dentro, "recursos", "musica", "TU MUSICA", "%d.mp3" % j))]
            ver(c == 0 and not distintos and not suya and all(p.poll() is None for p in vivos), "%dª actualización con %d vivo%s: todo es de la nueva, y su música está" % (k + 1, k + 1, "s" * (k > 0)),
                (c, len(distintos), distintos[:4], "sin su música: %s" % suya, sorted(os.listdir(programa)), registro(nueva)[-500:]))
        for p in vivos:
            p.kill(), p.wait()
        espera(lambda: False, 1)
        ver(x.instalar(["/casa=" + os.path.dirname(nueva)], programa) == 0 and [f for f in os.listdir(programa) if f.startswith("_") and f != "_internal"] == [] and all(ahora().get(f) == buenos[f] for f in buenos),
            "ya cerrados, la siguiente no deja ni un resto", os.listdir(programa))

    if toca("Z", "UN CLIENTE QUE YA TIENE LA CARPETA COMO LA DEJABA LA 1.9.147 CON UN PROCESO ATASCADO: LA ACTUALIZACIÓN LO DEJA BIEN"):
        z = Equipo(base, "Zoe", piezas)
        nueva = os.path.join(lejos, "Z", "TrailerAutomatico")
        programa = os.path.join(nueva, "Programa")
        dentro, listo = os.path.join(programa, "_internal"), os.path.join(base, "cargada_z.txt")
        cancion = os.path.join("recursos", "musica", "TU MUSICA", "suya.mp3")

        def archivos():
            return {os.path.relpath(os.path.join(d, f), programa): open(os.path.join(d, f), "rb").read() for d, _ds, fs in os.walk(programa) for f in fs
                    if not os.path.relpath(d, programa).startswith(("_anterior", "_nueva", "_internal.x")) and ".viejo" not in f and f not in ("_apartados.txt", "Desinstalar.exe")}
        ver(z.instalar(["/casa=" + os.path.dirname(nueva)], z.viejo) == 0, "instalado")
        buenos = {f: x for f, x in archivos().items() if "con dueño" not in f}      # (esa la quita esta prueba al montar cada estado)

        def vieja_en(d, todo=True):
            """La versión de antes (pesa igual, distinta por dentro) en esa carpeta; todo=False: solo lo que un proceso no soltaba."""
            for f, de in (("motor.dll", "motor_uno.dll"), ("ayuda.exe", "ayuda_uno.exe")):
                os.makedirs(d, exist_ok=True)
                shutil.copyfile(os.path.join(base, de), os.path.join(d, f))
            for k in range(30) if todo else ():
                pm.poner(os.path.join(d, "lib", "%d.bin" % k), b"v" * 40000)

        def vivo_en(d):
            if os.path.isfile(listo):
                os.remove(listo)
            p = subprocess.Popen([os.path.join(d, "ayuda.exe"), listo])
            espera(lambda: os.path.isfile(listo) and leer(listo))
            return p
        for que in ("una actualización: «_anterior» atascada", "dos: la versión vieja encima de la nueva, y «_nueva» atascada con su música", "tres: una «_internal.x» suelta con su música", "dos, y la segunda falló: solo quedaron los archivos en uso"):
            pm.limpiar(dentro)
            if que.startswith("una"):
                vieja_en(dentro), pm.poner(os.path.join(dentro, cancion), "de ella")
                atascada = os.path.join(programa, "_anterior", "_internal")
            elif "encima" in que:
                vieja_en(dentro)
                atascada = os.path.join(programa, "_nueva", "_internal.x")
                pm.poner(os.path.join(atascada, cancion), "de ella")
            elif "suelta" in que:
                vieja_en(dentro)
                atascada = os.path.join(programa, "_internal.x")
                pm.poner(os.path.join(atascada, cancion), "de ella"), pm.poner(os.path.join(programa, "TrailerAutomatico.exe.x"), "viejo")
            else:
                atascada = dentro
            vieja_en(atascada, atascada != dentro)
            p = vivo_en(atascada)
            c, hay = z.instalar(["/casa=" + os.path.dirname(nueva)], programa), archivos()
            mal = [f for f in buenos if hay.get(f) != buenos[f]]
            ver(c == 0 and not mal and p.poll() is None and (atascada == dentro or hay.get(os.path.join("_internal", cancion)) == b"de ella"), que, (c, len(mal), mal[:4], sorted(os.listdir(programa)), registro(nueva)[-400:]))
            p.kill(), p.wait()
            espera(lambda: False, 0.5)
            ver(z.instalar(["/casa=" + os.path.dirname(nueva)], programa) == 0 and [f for f in os.listdir(programa) if (f.startswith("_") or f.endswith(".x")) and f != "_internal"] == [] and all(archivos().get(f) == buenos[f] for f in buenos),
                "   y la siguiente no deja ni un resto", sorted(os.listdir(programa)))

    if toca("AA", "EL PROGRAMA ABIERTO TIENE SU .exe Y base_library.zip COGIDOS COMO EL DE VERDAD: SE ACTUALIZA LO DEMÁS, Y CON CUALQUIER OTRO SE NIEGA Y LO DICE EN LLANO"):
        q = Equipo(base, "Berta", piezas)
        nueva = os.path.join(lejos, "AA", "TrailerAutomatico")
        programa = os.path.join(nueva, "Programa")
        dentro, listo = os.path.join(programa, "_internal"), os.path.join(base, "cargada_aa.txt")
        exe, zip_ = os.path.join(programa, "TrailerAutomatico.exe"), os.path.join(dentro, "base_library.zip")

        def todo():
            return {os.path.relpath(os.path.join(d, f), programa): open(os.path.join(d, f), "rb").read() for d, _ds, fs in os.walk(programa) for f in fs if f != "Desinstalar.exe"}

        def pon(p, b):
            with open(p, "wb") as f:
                f.write(b)

        def actualiza():
            return q.instalar(["/casa=" + os.path.dirname(nueva)], programa)
        ver(actualiza() == 0 if os.path.isdir(programa) else q.instalar(["/casa=" + os.path.dirname(nueva)], q.viejo) == 0, "instalado")
        buenos = todo()

        def de_antes(zip_de_antes=None, exe_de_antes=None):
            """La instalada es la versión anterior: esos dos (pesan lo mismo), la versión, una biblioteca y media docena de archivos."""
            pon(exe, exe_de_antes or otra_fecha(buenos["TrailerAutomatico.exe"])), pon(zip_, zip_de_antes or modulos(otro_orden=True))
            pon(os.path.join(dentro, "version.txt"), b"9.9.8"), shutil.copyfile(os.path.join(base, "motor_uno.dll"), os.path.join(dentro, "motor.dll"))
            for i in range(6):
                pon(os.path.join(dentro, "lib", "%d.bin" % i), b"v" * 40000)
        dos = {"TrailerAutomatico.exe", "_internal\\base_library.zip"}
        de_antes()
        ver(all(len(todo()[f]) == len(buenos[f]) and todo()[f] != buenos[f] for f in dos), "en la anterior esos dos pesan lo mismo y no son iguales")
        vivo = subprocess.Popen([exe, "--mcp", listo], env=dict(os.environ, PRUEBA_PYTHON=sys.executable))
        espera(lambda: os.path.isfile(listo) and leer(listo))
        tiene = {f: que_deja(os.path.join(programa, f)) for f in dos}
        ver(tiene == COGIDOS, "los tiene cogidos igual que el de verdad", tiene)
        for vez in (1, 2):                                 # (y otra vez con el mismo atascado: lo mismo, sin restos)
            c, hay = actualiza(), todo()
            otros = {f for f in buenos if hay.get(f) != buenos[f]}
            ver(c == 0 and otros == dos and vivo.poll() is None and set(hay) == set(buenos), "%s: todo es de la nueva menos esos dos" % ("se actualiza sin cerrarlo" if vez == 1 else "y otra vez encima"),
                (c, sorted(otros)[:6], vivo.poll(), sorted(set(hay) ^ set(buenos))[:4], registro(nueva)[-500:]))
        ver(hay["_internal\\version.txt"] == b"9.9.9", "la versión que leen el programa y el actualizador (version.txt) es la nueva: no vuelve a actualizarse", hay["_internal\\version.txt"])
        ver("El programa abierto no suelta TrailerAutomatico.exe ni _internal\\base_library.zip. Se queda el de antes" in registro(nueva), "y el registro dice cuáles y por qué", registro(nueva)[-500:])
        vivo.kill(), vivo.wait()
        espera(lambda: False, 0.5)
        ver(actualiza() == 0 and todo() == buenos, "ya cerrado, la siguiente cambia también esos dos, sin un resto", [f for f in buenos if todo().get(f) != buenos[f]][:5])

        def se_niega(que, cogido, compartir=3, **como):
            de_antes(**como)
            pon(os.path.join(dentro, "pagina.qml"), b"Item { width: 100 }")
            antes = todo()
            with Cogido(os.path.join(programa, cogido), compartir):
                c = actualiza()
            fin = registro(nueva).split("NO SE PUDO: ")[-1].split("\n")[0]
            ver(c == 1 and todo() == antes and fin == "Otro programa no suelta unos archivos. Reinicia el equipo y vuelve a abrirme; mientras, sigue la versión que tenías." and cogido in registro(nueva), que, (c, fin, [f for f in antes if todo().get(f) != antes[f]][:4]))
        se_niega("base_library.zip con un módulo distinto (y pesa igual): se niega", "_internal\\base_library.zip", zip_de_antes=modulos(otro_orden=True, otro_contenido=True))
        se_niega("un .exe con otro arrancador (y pesa igual): se niega", "TrailerAutomatico.exe", exe_de_antes=otra_fecha(buenos["TrailerAutomatico.exe"], 2000))
        se_niega("un .qml viejo que pesa igual: se niega", "_internal\\pagina.qml")
        se_niega("un .qml que no se deja ni leer: se niega (no se sabe si es el mismo)", "_internal\\pagina.qml", 0)
        de_antes()
        fotos = os.path.join(base, "fotos_aa")
        with Cogido(os.path.join(dentro, "motor.dll")):
            p = Pantalla(q, ["/casa=" + os.path.dirname(nueva)], programa, fotos)
            p.hasta("ACTUALIZAR", 60)
            p.decir(0x8001)
            d = p.hasta("REINTENTAR", 120)
            p.mira("se_niega")
        ver(d and "Reinicia el equipo y vuelve a abrirme" in d[2] and "ocupados" not in d[2], "y en la ventana, lo mismo: qué hacer, sin nombres de archivos", d)
        if "--fotos" in sys.argv:
            shutil.copyfile(os.path.join(fotos, "se_niega.png"), sys.argv[sys.argv.index("--fotos") + 1])
        p.cerrar()
        ver(actualiza() == 0 and todo() == buenos, "suelto, se actualiza", [f for f in buenos if todo().get(f) != buenos[f]][:5])

    if toca("W", "SU MÚSICA, QUE VIVE DENTRO DEL PROGRAMA, SOBREVIVE A UN CORTE Y A UN ARCHIVO ABIERTO"):
        import mudanza
        w = Equipo(base, "Ines", piezas)
        nueva = os.path.join(lejos, "W", "TrailerAutomatico")
        programa = os.path.join(nueva, "Programa")
        suya = os.path.join("_internal", "recursos", "musica", "TU MUSICA", "Boda", "la mía.mp3")

        def actualiza():
            return w.instalar(["/casa=" + os.path.dirname(nueva)], programa)

        def musica(*donde):
            p = os.path.join(programa, *donde, suya)
            return leer(p) if os.path.isfile(p) else None
        ver(w.instalar(["/casa=" + os.path.dirname(nueva)], w.viejo) == 0, "instalado")
        pm.poner(os.path.join(programa, suya), "de ella")
        ver(actualiza() == 0 and musica() == "de ella", "una actualización normal la conserva", registro(nueva)[-300:])

        def se_corto():
            """La luz se fue con la versión nueva ya en su sitio y su música todavía en la carpeta de la anterior."""
            os.makedirs(os.path.dirname(os.path.join(programa, "_anterior", suya)), exist_ok=True)
            os.replace(os.path.join(programa, suya), os.path.join(programa, "_anterior", suya))
        se_corto()
        ver(actualiza() == 0 and musica() == "de ella", "se cortó antes de devolverla: la siguiente instalación la devuelve", (musica(), registro(nueva)[-300:]))
        pm.poner(os.path.join(programa, suya), "de ella")
        se_corto()
        with open(os.path.join(programa, "_anterior", suya), "rb"):      # y justo entonces algo la tiene abierta
            c = actualiza()
            ver(c == 0 and "de ella" in (musica(), musica("_anterior")), "si algo la tiene abierta, se instala y no se borra", (c, musica(), musica("_anterior"), registro(nueva)[-300:]))
        mudanza.limpiar_apartados(programa)
        ver(musica() == "de ella", "   al abrir el programa ya está en su sitio", (musica(), musica("_anterior")))
        ver(actualiza() == 0 and musica() == "de ella" and not os.path.exists(os.path.join(programa, "_anterior")), "   y en la siguiente, todo en orden", (musica(), os.listdir(programa)))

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

    if toca("JU", "UNO DE LOS DE ANTES, REPARTIDO, ABIERTO CON VENTANA: PROPONE JUNTARLO TODO EN UNA CARPETA DE SU DISCO, Y LO JUNTA"):
        # (27-dic, la persona: «de verdad instale solo una carpeta») antes proponía «se actualiza donde está» y todo seguía repartido
        zona = os.path.join(base, "JU mismo disco")          # (en otro disco lo de antes se queda hasta «Liberar»: sección J)
        os.makedirs(zona)
        v = Equipo(base, "Junta", piezas)
        antes = sorted(os.listdir(v.datos))
        c = v.abrir([], v.viejo, True, TRAILER_INSTALADOR_JUNTA=zona).wait(timeout=1500)
        nueva = os.path.join(zona, "TrailerAutomatico")
        hay = sorted(os.listdir(os.path.join(nueva, "Datos"))) if os.path.isdir(os.path.join(nueva, "Datos")) else []
        def de_verdad(d, raiz):
            """Sus archivos, sin pasar por los enlaces que deja la mudanza (los proyectos de DaVinci siguen encontrando lo suyo por el camino de antes)."""
            if os.path.isjunction(d) or not os.path.isdir(d):
                return []
            return [y for e in os.scandir(d) for y in (de_verdad(e.path, raiz) if e.is_dir(follow_symlinks=False) or e.is_junction() else [os.path.relpath(e.path, raiz)])]
        queda = {k: sorted(de_verdad(d, d)) for k, d in (("programa", v.viejo), ("datos", v.datos))}
        ver(c == 0 and programa_en(nueva) and not programa_en(os.path.dirname(v.viejo)) and not queda["programa"], "queda en la carpeta propuesta, y el programa de antes ya no está", (c, queda))
        ver(antes and set(antes) - {"actualizacion"} <= set(hay), "con todo lo que tenía (menos el instalador que se bajó)", (antes, hay))
        ver(not [x for x in queda["datos"] if not x.startswith("actualizacion")], "y donde estaba no queda nada suyo", queda["datos"][:12])
        ver(sorted(x for x in os.listdir(zona)) == ["TrailerAutomatico"], "y nada más en ese disco", os.listdir(zona))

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


class Pantalla:
    """La ventana del instalador, transparente: espera en cada pantalla, se le dice qué pulsar y se hace una foto a sí misma (TRAILER_INSTALADOR_FOTOS)."""

    def __init__(self, equipo, args, antes, fotos, **mas):
        os.makedirs(os.path.join(fotos, "de_la_ventana"), exist_ok=True)
        self.fotos, self.n, self.donde = tempfile.mkdtemp(dir=os.path.join(fotos, "de_la_ventana")), 0, fotos      # (una para cada ventana: leía la de la anterior)
        self.p = equipo.abrir(args, antes, True, TRAILER_INSTALADOR_FOTOS=self.fotos, TRAILER_INSTALADOR_IAS="1", PRUEBA_IAS="de verdad", TRAILER_IA_SOLO_AQUI="1", TRAILER_IA_DESCARGA="0", **mas)

    def decir(self, que, w_=0):
        from ctypes import wintypes as w
        u = ctypes.windll.user32

        def cada(h, _l):
            d = w.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(d))
            if d.value == self.p.pid and u.IsWindowVisible(h):
                u.PostMessageW(h, que, w_, 0)
            return 1
        u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_int, w.HWND, w.LPARAM)(cada), 0)

    def mira(self, nombre=None):
        """[lo que dice el botón, si se puede pulsar, la línea grande, «Más tarde»]; con nombre, además guarda la foto."""
        if nombre and "_ias_" not in nombre:
            pm.time.sleep(2.5)                              # (que acabe de cambiar de pantalla)
        self.n += 1
        f = os.path.join(self.fotos, "%d.png" % self.n)
        self.decir(0x8002, self.n)
        if not espera(lambda: os.path.isfile(f + ".txt") and leer(f + ".txt").count("\n") >= 4, 15):
            return ["", "no", "", ""]
        dice = leer(f + ".txt").split("\n")[:4]
        if nombre:
            shutil.copyfile(f, os.path.join(self.donde, nombre + ".png"))
        return dice

    def hasta(self, cual, tope=60):
        """Espera a que el botón diga eso (y se pueda pulsar)."""
        fin = pm.time.time() + tope
        while pm.time.time() < fin and self.p.poll() is None:
            d = self.mira()
            if d[0] == cual and d[1] == "sí":
                return d
            pm.time.sleep(0.25)
        return None

    def cerrar(self):
        self.decir(0x10)
        try:
            return self.p.wait(60)
        except subprocess.TimeoutExpired:
            self.p.kill()
            return -1


def con_ias(ia, en, nivel, fotos):
    """El instalador con las IA de verdad al lado, de principio a fin: el sitio que pide, sus nombres, «MÁS TARDE» y seguir, sin la carpeta, con una pieza dañada y actualizar."""
    import paquete_ia
    base = tempfile.mkdtemp(prefix="ias_", dir=os.path.abspath(en))
    fotos = os.path.abspath(fotos or os.path.join(tempfile.gettempdir(), "instalador_ias_%d" % os.getpid()))
    os.makedirs(fotos, exist_ok=True)
    os.environ["TRAILER_IA_SOLO_AQUI"], os.environ["TRAILER_IA_DESCARGA"] = "1", "0"
    ver, seg = pm.ver, lambda t0: pm.time.time() - t0
    try:
        # una instantánea del paquete (enlaces a las mismas piezas; copias del índice y del resumen): lo están ampliando mientras se prueba, y así no cambia a mitad
        foto = os.path.join(base, "piezas")
        os.makedirs(foto)
        for f in sorted(os.listdir(ia), reverse=True):
            if os.path.isfile(os.path.join(ia, f)):
                (os.link if f.endswith(".ia") else shutil.copyfile)(os.path.join(ia, f), os.path.join(foto, f))
        ia = foto
        os.environ["TRAILER_IA_PAQUETE"] = os.path.join(ia, "indice.json")      # (el índice de ESAS piezas: el del repositorio puede ser ya de otras)
        falta = [q["n"] for x in (paquete_ia.indice() or {"ias": []})["ias"] for q in x["piezas"] if not os.path.isfile(os.path.join(ia, q["n"]))]
        if paquete_ia.indice() is None or falta:
            raise SystemExit("el paquete no está entero (%s): se está haciendo todavía" % (falta[:3] or "su índice no vale"))
        piezas = compilar(base)
        # el instalador, con su carpeta IA al lado (un enlace: las piezas ni se copian ni se tocan)
        import _winapi
        _winapi.CreateJunction(os.path.abspath(ia), os.path.join(base, "IA"))
        ind = paquete_ia.indice()

        def puestas(casa):
            r = os.path.join(casa, "Datos", "ia", "paquete.json")
            return sorted(json.loads(leer(r)).get("puestas") or {}) if os.path.isfile(r) else []

        def log(casa):
            return leer(casa, "Datos", "registro", "instalador.log")

        def elegir(nivel_, nombre, casa, *mas, antes=None, **entorno):
            u = Equipo(base, nombre, piezas)
            if nivel_:
                entorno["TRAILER_IA_NIVEL"] = nivel_
            return u, Pantalla(u, ["/casa=" + os.path.dirname(casa), *mas], antes or u.viejo, fotos, **entorno)

        print("1. EL RECORRIDO%s" % (" (nivel %s)" % nivel if nivel else ", con lo que puede mover este equipo"), flush=True)
        os.environ.pop("TRAILER_IA_NIVEL", None)
        if nivel:
            os.environ["TRAILER_IA_NIVEL"] = nivel
        van = paquete_ia.de_aqui(ind)
        pesan = sum(x["puesto"] for x in van)
        casa = os.path.join(base, "A", "TrailerAutomatico")
        u, p = elegir(nivel, "Ana", casa)
        d = p.hasta("PASAR TODO AQUÍ")
        p.mira("1_elegir")
        ver(d and "Con sus %d IA" % len(van) in d[2], "al elegir dice cuántas: %d, %.1f GB" % (len(van), pesan / 1e9), d)
        p.decir(0x8001)
        ver(p.hasta("MÁS TARDE", 300), "copia, pasa lo de antes y empieza con las IA")
        t0 = pm.time.time()
        for k in (1, 2, 3):
            hechas = len(puestas(casa))
            espera(lambda h=hechas: len(puestas(casa)) > h, 240)
            p.mira("2_ias_%d" % k)
        a_medias = puestas(casa)
        p.decir(0x8001)                                     # «MÁS TARDE»
        t1 = pm.time.time()
        d = p.hasta("CERRAR", 60)
        ver(d and seg(t1) < 25 and "Para seguir con las IA" in d[2], "«MÁS TARDE»: para en %.1f s, y dice cómo seguir" % seg(t1), d)
        p.mira("3_mas_tarde")
        ver(0 < len(a_medias) <= len(puestas(casa)) < len(van), "lo puesto se queda: %d de %d" % (len(puestas(casa)), len(van)))
        antes_de_seguir = puestas(casa)
        fechas = {x: os.path.getmtime(paquete_ia._ruta(next(i["carpeta"] for i in van if i["id"] == x)).replace(paquete_ia.CARPETA, os.path.join(casa, "Datos", "ia"))) for x in antes_de_seguir}
        ver(p.cerrar() == 0, "y se cierra")

        u.viejo, prog = os.path.join(casa, "Programa"), os.path.join(casa, "Programa")
        p = Pantalla(u, ["/casa=" + os.path.dirname(casa)], prog, fotos, **({"TRAILER_IA_NIVEL": nivel} if nivel else {}))
        d = p.hasta("ACTUALIZAR")
        ver(d and "Faltan %d IA" % (len(van) - len(antes_de_seguir)) in d[2], "al volver a abrirlo dice cuántas faltan: %s" % (d and d[2]), d)
        p.mira("4_volver_a_abrir")
        p.decir(0x8001)
        ver(p.hasta("MÁS TARDE", 300), "y sigue con ellas")
        espera(lambda: len(puestas(casa)) > len(antes_de_seguir), 300)
        p.mira("5_sigue")
        ver(p.hasta("CERRAR", 3000), "y termina")
        p.mira("6_listo")
        ver(puestas(casa) == sorted(x["id"] for x in van), "las %d, puestas (%.0f s desde la primera)" % (len(van), seg(t0)), puestas(casa))
        ver(all(abs(os.path.getmtime(os.path.join(casa, "Datos", "ia", *next(i["carpeta"] for i in van if i["id"] == x).split("/"))) - f) < 0.01 for x, f in fechas.items()), "las que ya estaban no se repitieron")
        p.cerrar()

        print("2. ACTUALIZAR CON TODO PUESTO", flush=True)
        estado, tarda = os.path.join(base, "estado.txt"), []
        for _k in range(3):                                 # (la mejor de tres y en prioridad normal: con el equipo cargado y la más baja se medía la cola, no la tarea)
            t0 = pm.time.time()
            r = subprocess.run([sys.executable, "-c", "import sys\nsys.path.insert(0, %r)\nimport rutas\nrutas.CASA, rutas.DATOS = %r, %r\nimport tareas\nsys.exit(tareas.correr('poner_ias', %r, %r))" % (
                pm.NUCLEO, casa, os.path.join(casa, "Datos"), estado, base)], creationflags=subprocess.NORMAL_PRIORITY_CLASS)
            tarda.append(seg(t0))
        ver(r.returncode == 0 and leer(estado).strip().split("\n")[-1].startswith("OK|") and min(tarda) < 2, "la tarea contesta OK en %.2f s" % min(tarda), (["%.2f" % x for x in tarda], leer(estado)[-200:]))
        t0 = pm.time.time()
        c = u.instalar(["/casa=" + os.path.dirname(casa)], prog, TRAILER_INSTALADOR_IAS="1", PRUEBA_IAS="de verdad", TRAILER_IA_SOLO_AQUI="1", TRAILER_IA_DESCARGA="0", **({"TRAILER_IA_NIVEL": nivel} if nivel else {}))
        ver(c == 0 and "IA listas" in log(casa).split("\n")[-3] + log(casa).split("\n")[-2], "y el instalador entero, en silencio, en %.1f s" % seg(t0), log(casa)[-300:])

        print("3. CON UNA PIEZA DAÑADA (nivel w0)", flush=True)
        os.environ["TRAILER_IA_NIVEL"] = "w0"
        chicas = paquete_ia.de_aqui(ind)
        rota = min((q for x in chicas for q in x["piezas"]), key=lambda q: q["tam"])
        cual = next(x for x in chicas if rota in x["piezas"])
        os.rmdir(os.path.join(base, "IA"))
        mala = os.path.join(base, "IA")
        os.makedirs(mala)
        for f in os.listdir(ia):
            if f == rota["n"]:
                with open(os.path.join(ia, f), "rb") as x:
                    y = bytearray(x.read())
                y[len(y) // 2] ^= 0xFF                      # un solo byte
                with open(os.path.join(mala, f), "wb") as x:
                    x.write(y)
            elif f.endswith(".ia"):
                os.link(os.path.join(ia, f), os.path.join(mala, f))
            else:
                shutil.copyfile(os.path.join(ia, f), os.path.join(mala, f))
        casa_b = os.path.join(base, "B", "TrailerAutomatico")
        v, p = elegir("w0", "Bea", casa_b)
        d = p.hasta("PASAR TODO AQUÍ")
        ver(d and "Con sus %d IA" % len(chicas) in d[2], "a un equipo sin tarjeta le dice las suyas: %d" % len(chicas), d)
        p.mira("7_elegir_w0")
        p.decir(0x8001)
        d = p.hasta("BUSCAR CARPETA", 900)
        p.mira("8_falta_una")
        ver(d and "Falta" in d[2] and "¿dónde está su carpeta?" in d[2] and d[3] == "Más tarde", "pone las demás y dice lo que falta: %s" % (d and d[2]), (d, log(casa_b)[-400:]))
        ver(puestas(casa_b) == sorted(x["id"] for x in chicas if x is not cual), "todas menos %s" % cual["nombre"], puestas(casa_b))
        ver(programa_en(casa_b), "y el programa queda instalado")
        p.cerrar()
        os.remove(os.path.join(mala, rota["n"]))
        os.link(os.path.join(ia, rota["n"]), os.path.join(mala, rota["n"]))
        c = v.instalar(["/casa=" + os.path.dirname(casa_b)], os.path.join(casa_b, "Programa"), TRAILER_INSTALADOR_IAS="1", PRUEBA_IAS="de verdad", TRAILER_IA_SOLO_AQUI="1", TRAILER_IA_DESCARGA="0", TRAILER_IA_NIVEL="w0")
        ver(c == 0 and len(puestas(casa_b)) == len(chicas), "con la pieza buena, se completa sola")

        print("4. SIN LA CARPETA IA", flush=True)
        for f in os.listdir(mala):
            os.remove(os.path.join(mala, f))
        os.rmdir(mala)
        casa_c = os.path.join(base, "C", "TrailerAutomatico")
        x, p = elegir("w0", "Cris", casa_c)
        d = p.hasta("PASAR TODO AQUÍ")
        p.mira("9_elegir_sin_carpeta")
        ver(d and " IA" not in d[2], "al elegir no promete nada", d)
        p.decir(0x8001)
        d = p.hasta("TRAER DE INTERNET", 300)
        p.mira("10_sin_carpeta")
        ver(d and "Las IA pesan" in d[2] and d[3] == "Más tarde" and programa_en(casa_c), "instalado; pregunta antes de bajar nada: %s" % (d and d[2]), (d, log(casa_c)[-300:]))
        p.decir(0x8003)
        ver(p.p.wait(60) == 0 and not puestas(casa_c), "«Más tarde»: se cierra, sin bajar nada")

        print("5. NO CABE", flush=True)
        _winapi.CreateJunction(os.path.abspath(ia), os.path.join(base, "IA"))
        for n, cuanto, cabe in (("w0", 16, True), ("w12", 16, False)):      # con 16 GB libres, a un equipo modesto le caben
            donde = os.path.join(base, "D" + n)
            os.makedirs(donde)
            y, p = elegir(n, "Dora" + n, os.path.join(donde, "TrailerAutomatico"), TRAILER_INSTALADOR_DISCOS="%s=%d" % (donde, cuanto * 10 ** 9))
            pm.time.sleep(3)
            d = p.mira("11_%s_con_%d_GB" % (n, cuanto))
            ver(("No cabe" in d[2]) != cabe, "con %d GB libres, %s: %s" % (cuanto, n, d[2][:120]), d)
            p.cerrar()
    finally:
        if os.path.isjunction(os.path.join(base, "IA")):
            os.rmdir(os.path.join(base, "IA"))
        pm.limpiar(base)
        if os.path.exists(base):
            print("queda por recoger:", base)
    print("fotos en", fotos)
    print("TODO BIEN" if not pm.MAL else "FALLAN %d: %s" % (len(pm.MAL), " | ".join(pm.MAL)))
    return 1 if pm.MAL else 0


def main():
    a = sys.argv
    if "--ias" in a:
        return con_ias(a[a.index("--ias") + 1], a[a.index("--en") + 1], a[a.index("--nivel") + 1] if "--nivel" in a else None, a[a.index("--fotos") + 1] if "--fotos" in a else None)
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

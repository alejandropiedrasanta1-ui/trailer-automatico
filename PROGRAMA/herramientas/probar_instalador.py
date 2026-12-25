# -*- coding: utf-8 -*-
"""
probar_instalador.py - (24-dic) El instalador de Windows DE VERDAD (compilar/windows/Instalador.cs, compilado aquí) con un programa
de mentira y un usuario inventado (probar_mudanza.Usuario): elegir la carpeta, pasar lo de antes, actualizar, cambiar de carpeta y
volver, y fallar a tiempo. No toca la instalación de la persona, ni el registro, ni los accesos (TRAILER_INSTALADOR_PRUEBA=1); sin
ventana. Regla que valen todas: lo de antes no se borra (en otro disco sigue entero hasta que la persona diga «Liberar»).

  python PROGRAMA/herramientas/probar_instalador.py [--otro-disco E:/algo]
"""
import json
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
    s.UseShellExecute = false; s.CreateNoWindow = true;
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
if os.environ.get("PRUEBA_LLENO"):
    mudanza.shutil.disk_usage = lambda p: collections.namedtuple("u", "total used free")(100, 100, 1000)
if os.environ.get("PRUEBA_DESPACIO"):
    real = mudanza._copiar
    mudanza._copiar = lambda *a: (time.sleep(float(os.environ["PRUEBA_DESPACIO"])), real(*a))[1]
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
        f.write(PUENTE % pm.NUCLEO)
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

    def abrir(self, args, programa_antes, **mas):
        env = dict(os.environ, USERPROFILE=self.yo, LOCALAPPDATA=os.path.join(self.yo, "AppData", "Local"), TEMP=self.temporal, TMP=self.temporal,
                   TRAILER_INSTALADOR_PRUEBA="1", TRAILER_INSTALADOR_DATOS=self.datos, PRUEBA_PYTHON=sys.executable, PRUEBA_PUENTE=self.puente,
                   PRUEBA_VIDEOS=self.videos, PRUEBA_ESCRITORIO=self.esc, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", **mas)
        env.pop("TRAILER_ENTORNO_DE_ANTES", None)
        if programa_antes:
            env["TRAILER_INSTALADOR_ANTES"] = programa_antes
        return subprocess.Popen([self.exe, "/silencioso", "/noabrir"] + args, env=env)

    def instalar(self, args, programa_antes, **mas):
        return self.abrir(args, programa_antes, **mas).wait(timeout=200)

    def intacto(self, que):
        pm.intacto(self, que)
        pm.ver(os.path.isfile(os.path.join(self.viejo, "TrailerAutomatico.exe")) and not os.path.isjunction(self.viejo), "y el programa de antes, instalado")

    def limpio(self):
        pm.ver(not os.listdir(self.temporal), "nada en los temporales de Windows", os.listdir(self.temporal)[:4])


def main():
    otro = os.path.abspath(sys.argv[sys.argv.index("--otro-disco") + 1] if "--otro-disco" in sys.argv else os.path.splitdrive(PROG)[0] + "\\")
    base, lejos = tempfile.mkdtemp(prefix="ins_"), tempfile.mkdtemp(prefix="ins_", dir=otro)
    ver = pm.ver
    try:
        import mudanza
        u = Equipo(base, "José", compilar(base))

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
        ps = [u.abrir([], os.path.join(casa, "Programa")) for _ in range(2)]
        cs = sorted(p.wait(timeout=200) for p in ps)
        ver(cs == [0, 1] and programa_en(casa), "uno instala y el otro se cierra", cs)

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
        c = p.wait(timeout=60)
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
    finally:
        for d in (base, lejos):
            pm.limpiar(d)
            if os.path.exists(d):
                print("queda por recoger:", d)
    print("TODO BIEN" if not pm.MAL else "FALLAN %d: %s" % (len(pm.MAL), " | ".join(pm.MAL)))
    return 1 if pm.MAL else 0


if __name__ == "__main__":
    sys.exit(main())

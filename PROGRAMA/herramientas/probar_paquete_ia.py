# -*- coding: utf-8 -*-
"""
probar_paquete_ia.py - Las IA del instalador (nucleo/paquete_ia.py) puestas DE VERDAD en una carpeta vacía, como las pone el instalador:
con el proceso aparte, su estado.txt y las piezas de verdad. No toca los datos de la persona ni sale a internet (el «internet» es un
servidor de esta misma prueba, que se corta a propósito).

    python PROGRAMA/herramientas/probar_paquete_ia.py [--piezas "D:/TRAILER PAQUETE IA/IA"] [--en D:/prueba_paquete_ia] [--exe <.exe>]
                                                      [--solo entero,corte,...] [--dejar]

    apagado   el seguro (paquete_ia.PUBLICADAS = False): sin carpeta IA a mano, ni el instalador ni el programa hacen nada con las piezas, y
              lo que cada equipo baja solo es lo mismo que en la última versión publicada (--contra <commit>); ninguna «en espera» se escapa
    entero    desde cero, cuánto tarda, cada archivo igual a su sha256, y la segunda vez no hace nada
    corte     «Dejarlo para después» a la mitad, y seguir
    muerte    el proceso cortado de golpe (como un apagón), y seguir
    danada    una pieza con un byte cambiado: con otra copia, sale de ahí; sin ella y sin internet, lo dice
    internet  sin la carpeta IA: se bajan, con el servidor cortando cada poco; y una que llega mal
    sin_red   sin piezas y sin internet: faltan_piezas y nada a medias
    sin_sitio el disco no da: lo dice antes de copiar; y se llena a la mitad
    ya_estan  las IA que el equipo ya tenía (también la versión sin aligerar) no se repiten ni se tocan
"""
import argparse
import errno
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROGRAMA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bien = [0, 0]


def di(ok, que, detalle=""):
    bien[0 if ok else 1] += 1
    print("  %s %s%s" % ("bien" if ok else "MAL ", que, "" if ok or not detalle else "  <- %s" % str(detalle)[:400]), flush=True)
    return ok


class Servidor(BaseHTTPRequestHandler):
    """Las piezas por http, con Range, cortando la conexión cada CORTE bytes; la primera vez, DANADA llega con un byte cambiado."""
    PIEZAS, CORTE, DANADA, vistos, cortes = "", 700 << 20, "", set(), 0

    def do_GET(self):
        n = os.path.basename(self.path)
        ruta = os.path.join(self.PIEZAS, n)
        if not os.path.isfile(ruta):
            return self.send_error(404)
        tam, r = os.path.getsize(ruta), self.headers.get("Range")
        ini = int(r.split("=")[1].split("-")[0]) if r else 0
        self.send_response(206 if r else 200)
        self.send_header("Content-Length", str(tam - ini))
        self.end_headers()
        van, mala = 0, n == self.DANADA and n not in self.vistos and ini == 0
        with open(ruta, "rb") as f:
            f.seek(ini)
            while True:
                b = f.read(4 << 20)
                if not b:
                    break
                if mala:
                    b, mala = bytes([b[0] ^ 255]) + b[1:], False
                    Servidor.vistos.add(n)
                try:
                    self.wfile.write(b)
                except OSError:
                    return
                van += len(b)
                if van >= self.CORTE and ini + van < tam:
                    Servidor.cortes += 1
                    self.close_connection = True
                    self.connection.close()
                    return

    def log_message(self, *_):
        pass


class Rapido(Exception):
    """(31-dic, VISTO en las Mac de GitHub) los 13 MB de la muestra quedaron puestos antes de llegar a cortar: no hay nada que mirar."""


class Equipo:
    """Un equipo nuevo: su carpeta de datos vacía y el programa que le pone las IA."""

    def __init__(self, a, nombre):
        self.a, self.datos = a, os.path.join(a.en, nombre)
        shutil.rmtree(self.datos, ignore_errors=True)
        os.makedirs(self.datos)
        self.estado = os.path.join(self.datos, "estado.txt")

    def orden(self, tarea, carpeta):
        base = [self.a.exe, "--tarea"] if self.a.exe else [sys.executable, os.path.join(PROGRAMA, "nucleo", "tareas.py")]
        return base + [tarea, self.estado] + ([carpeta] if carpeta else [])

    def lanza(self, tarea, carpeta=None, url="", red=False, como_cliente=False, **mas):
        for x in ("", ".parar"):
            if os.path.exists(self.estado + x):
                os.remove(self.estado + x)
        env = dict(os.environ, TRAILER_DATOS=self.datos, TRAILER_IA_DESCARGA="1" if red else "0", PYTHONIOENCODING="utf-8", **mas)
        env.pop("TRAILER_IA_SIMULA", None)
        if url:
            env["TRAILER_URL_IA"] = url
        # solo valen las piezas que se le dan: si buscara en los discos de esta PC, encontraría siempre las de verdad
        env["TRAILER_IA_SOLO_AQUI"] = "1"
        if como_cliente:                               # ninguna variable de las pruebas: lo que pasa en un equipo de verdad
            for x in ("TRAILER_IA_SOLO_AQUI", "TRAILER_IA_DESCARGA", "TRAILER_URL_IA", "TRAILER_IA_NIVEL", "TRAILER_IA_PAQUETE"):
                env.pop(x, None)
        return subprocess.Popen(self.orden(tarea, carpeta), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", creationflags=0x08000000 if os.name == "nt" else 0)

    def corre(self, tarea, carpeta=None, **k):
        p = self.lanza(tarea, carpeta, **k)
        self.dijo = p.communicate(timeout=3600)[0]
        return p.returncode

    def lineas(self, que=None):
        try:
            with open(self.estado, encoding="utf-8") as f:
                ls = [x.rstrip("\n").split("|") for x in f]
        except OSError:
            ls = []
        return [x for x in ls if que is None or x[0] == que]

    def espera_bytes(self, p, parte):
        """Espera a que lleve esa parte del total."""
        while p.poll() is None:
            b = self.lineas("BYTES")
            if b and int(b[-1][1]) >= parte * int(b[-1][2]):
                return True
            time.sleep(0.005)
        if p.returncode == 0:
            raise Rapido
        return False

    def comprueba(self):
        r = subprocess.run([sys.executable, os.path.join(PROGRAMA, "nucleo", "paquete_ia.py"), "comprobar"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=dict(os.environ, TRAILER_DATOS=self.datos, PYTHONIOENCODING="utf-8"))
        return r.returncode == 0, r.stdout + r.stderr

    def limpio(self):
        """Nada a medias: ni .poniendo, ni .viejo, ni piezas bajadas."""
        sobran = [os.path.join(r, d) for r, ds, _ in os.walk(os.path.join(self.datos, "ia")) for d in ds
                  if d.endswith((".poniendo", ".viejo")) or d == "bajando"]
        return not sobran, sobran

    def fuera(self):
        if not self.a.dejar:
            shutil.rmtree(self.datos, ignore_errors=True)


def acaba_bien(e, codigo, que):
    fin = (e.lineas() or [[""]])[-1]
    ok = di(codigo == 0 and fin[0] == "OK", que, (codigo, fin, e.dijo[-300:]))
    ok &= di(*(lambda r: (r[0], "cada archivo es igual al suyo (sha256)", r[1]))(e.comprueba()))
    ok &= di(*(lambda r: (r[0], "no queda nada a medias", r[1]))(e.limpio()))
    return ok


# los equipos con que se compara qué baja solo el programa: (nombre, sistema, GB de tarjeta, GB de memoria)
EQUIPOS = [("NVIDIA de %s GB, %s de memoria" % (v, r), "win", v, r) for v, r in ((16, 64), (12, 32), (11, 32), (8, 32), (16, 16), (0, 32), (0, 8))] + \
          [("Mac de %d GB" % r, "mac", 0, r) for r in (8, 16, 32, 64)]
PLAN = r'''
import json, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "nucleo"))
import rutas, equipo, ia_propia, rendimiento
sis, vram, ram = sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
d = dict(equipo.datos(), ram_gb=ram, gpus=[("NVIDIA GeForce", vram, "1")] if vram else [])
equipo.datos = lambda *a, **k: d
if sis == "mac":
    rutas.ES_MAC, rutas.ES_WIN = True, False
    ia_propia.variante = lambda: "mac-arm64"
rendimiento.con_bateria = lambda: False
pl = ia_propia.plan()
print("@@" + json.dumps([[p["id"], b, ia_propia._huella(e) if not e.get("paquete") else "PAQUETE"] for p, e, b in pl]))
'''


def _planes(programa, datos, casa):
    out = {}
    for nombre, sis, vram, ram in EQUIPOS:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("TRAILER_", "HF_"))}
        env.update(TRAILER_DATOS=datos, TRAILER_SIN_CINECAPTIONS="1", PYTHONIOENCODING="utf-8", USERPROFILE=casa, HOME=casa, LOCALAPPDATA=casa, APPDATA=casa)
        r = subprocess.run([sys.executable, "-c", PLAN, programa, sis, str(vram), str(ram)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        x = next((y for y in r.stdout.splitlines() if y.startswith("@@")), None)
        out[nombre] = json.loads(x[2:]) if x else "NO CONTESTÓ: " + r.stderr[-300:]
    return out


def apagado(a):
    if _modulo(a).PUBLICADAS:
        return print("  (PUBLICADAS = True: el seguro ya no está puesto)")
    # (31-dic, VISTO: en Windows bajó 12 GB antes de pararla) desde el 27-dic el instalador de Windows baja las IA de su página oficial: como
    # cliente, «poner_ias» es la descarga de verdad. En la Mac no baja ninguna
    if os.name == "nt":
        return print("  (en Windows el instalador ya baja las IA de verdad: aquí no se prueba, serían decenas de GB)")
    e = Equipo(a, "apagado")
    vacia = os.path.join(a.en, "sin_carpeta")
    os.makedirs(vacia, exist_ok=True)
    for que, carpeta in (("sin decirle carpeta", None), ("con la del instalador, sin IA al lado", vacia)):
        t = time.time()
        r = e.corre("cuanto_ias", carpeta, como_cliente=True)
        o = e.lineas()
        di(r == 0 and len(o) == 1 and o[0][:2] == ["OK", "0"] and o[0][3:] == ["0"] * 5, "cuanto_ias, %s: no falta nada" % que, (r, o, e.dijo[-200:]))
        r = e.corre("poner_ias", carpeta, como_cliente=True)
        o = e.lineas()
        di(r == 0 and len(o) == 1 and o[0][0] == "OK", "poner_ias, %s: sale al momento (las dos, %.1f s)" % (que, time.time() - t), (r, o, e.dijo[-200:]))
    di(not os.path.exists(os.path.join(e.datos, "ia")), "no deja nada en el disco", os.listdir(e.datos))
    r = e.corre("cuanto_ias", a.piezas, como_cliente=True)
    o = e.lineas("OK")
    di(r == 0 and o and o[0][4] == "0", "con la carpeta IA al lado, nada que bajar de internet", o)
    e.fuera()
    # lo que baja solo cada equipo: lo de hoy contra lo publicado
    antes = os.path.join(a.en, "publicado")
    shutil.rmtree(antes, ignore_errors=True)
    os.makedirs(antes)
    raiz = os.path.dirname(PROGRAMA)
    r = subprocess.run(["git", "-C", raiz, "archive", "--format=zip", "-o", os.path.join(antes, "p.zip"), a.contra] +
                       ["PROGRAMA/" + x for x in ("nucleo", "analisis", "armado", "entrega", "config")], capture_output=True, text=True)
    if r.returncode and "not a valid object name" in r.stderr:
        return print("  (esta copia no trae la versión %s: no se compara con ella)" % a.contra)
    if r.returncode:
        return di(False, "no se pudo sacar la versión publicada (%s)" % a.contra, r.stderr)
    shutil.unpack_archive(os.path.join(antes, "p.zip"), antes)
    datos, casa = os.path.join(a.en, "plan"), os.path.join(a.en, "casa")
    os.makedirs(datos, exist_ok=True)
    os.makedirs(casa, exist_ok=True)
    x, y = _planes(os.path.join(antes, "PROGRAMA"), datos, casa), _planes(PROGRAMA, datos, casa)
    with open(os.path.join(PROGRAMA, "config", "ia.json"), encoding="utf-8") as f:
        espera = {p["id"] for p in json.load(f)["paquetes"] if p.get("espera")}
    for nombre in x:
        ids = [z[0] for z in y[nombre]] if isinstance(y[nombre], list) else []
        di(isinstance(x[nombre], list) and x[nombre] == y[nombre], "%s: baja lo mismo que la publicada (%s; %.1f GB)" % (
            nombre, ", ".join(ids) or "nada", sum(z[1] for z in y[nombre]) / 1e9 if ids else 0), (x[nombre], y[nombre]))
        di(not espera & set(ids), "   y ninguna de las que esperan (%s)" % ", ".join(sorted(espera)), ids)
    for d in (antes, datos, casa, vacia):
        shutil.rmtree(d, ignore_errors=True)


def entero(a):
    e = Equipo(a, "entero")
    e.corre("cuanto_ias", a.piezas)
    c = e.lineas("OK")[0][1:]
    di(int(c[0]) > 0 and c[3] == "0" and c[6] == "0" and c[4] == c[5], "antes: faltan todas, salen de las piezas y caben", c)
    t = time.time()
    r = e.corre("poner_ias", a.piezas)
    t = time.time() - t
    acaba_bien(e, r, "puestas desde cero en %.0f s (%.1f GB)" % (t, int(c[0]) / 1e9))
    b = [int(x[1]) for x in e.lineas("BYTES")]
    di(b == sorted(b) and [x[1] for x in e.lineas("IA")] == [str(i + 1) for i in range(int(c[5]))], "el avance nunca va para atrás", b[-5:])
    t = time.time()
    r = e.corre("poner_ias", a.piezas)
    di(r == 0 and not e.lineas("IA"), "la segunda vez no hace nada (%.1f s)" % (time.time() - t), e.lineas())
    e.corre("cuanto_ias")
    di(e.lineas("OK")[0][1] == "0" and e.lineas("OK")[0][5] == "0", "después: no falta ninguna, sin la carpeta IA", e.lineas())
    e.fuera()


def corte(a):
    e = Equipo(a, "corte")
    p = e.lanza("poner_ias", a.piezas)
    e.espera_bytes(p, 0.45)
    t = time.time()
    open(e.estado + ".parar", "w").close()
    p.communicate(timeout=60)
    f = e.lineas("FALLO")
    if p.returncode == 0:
        raise Rapido
    di(p.returncode == 5 and f and f[0][1] == "cancelado", "«Dejarlo para después» para en %.1f s" % (time.time() - t), (p.returncode, e.lineas()[-3:]))
    r = e.corre("poner_ias", a.piezas)
    b = e.lineas("BYTES")
    di(int(b[0][1]) > 0.1 * int(b[0][2]), "sigue donde iba (desde %.1f de %.1f GB)" % (int(b[0][1]) / 1e9, int(b[0][2]) / 1e9), b[0])
    acaba_bien(e, r, "y termina")
    e.fuera()


def muerte(a):
    e = Equipo(a, "muerte")
    p = e.lanza("poner_ias", a.piezas)
    e.espera_bytes(p, 0.6)
    p.kill()
    p.communicate()
    if p.returncode == 0:
        raise Rapido
    r = e.corre("poner_ias", a.piezas)
    b = e.lineas("BYTES")
    di(int(b[0][1]) > 0.1 * int(b[0][2]), "tras un corte de golpe sigue desde %.1f de %.1f GB" % (int(b[0][1]) / 1e9, int(b[0][2]) / 1e9), b[0])
    acaba_bien(e, r, "y termina")
    e.fuera()


def _modulo(a):
    """paquete_ia dentro de esta prueba, con los datos en su carpeta. (25-dic, PASÓ: cargado antes de fingir los datos, puso IA de prueba en
    los del código; ahora los finge el arranque, y si no son los de la prueba, no se sigue)"""
    sys.path.insert(0, os.path.join(PROGRAMA, "nucleo"))
    import paquete_ia
    if not os.path.normcase(paquete_ia.CARPETA).startswith(os.path.normcase(a.en)):
        raise SystemExit("la prueba tocaría datos que no son suyos: %s" % paquete_ia.CARPETA)
    return paquete_ia


def _las_suyas(a):
    """Las piezas que de verdad pide este equipo, de menor a mayor (en la carpeta hay de todos los equipos)."""
    paquete_ia = _modulo(a)
    return [p["n"] for p in sorted((p for ia in paquete_ia.de_aqui(paquete_ia.indice()) for p in ia["piezas"]), key=lambda p: (p["tam"], p["n"]))]


def _enlaza(de, a):
    """Un enlace duro, que no ocupa; si es otro disco, una copia."""
    try:
        os.link(de, a)
    except OSError:
        shutil.copyfile(de, a)


def _con_una_mala(a, donde):
    """Las piezas en otra carpeta (enlazadas: no ocupan), y la mayor, copiada con un byte cambiado."""
    d = os.path.join(a.en, donde)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    mala = _las_suyas(a)[-1]
    for n in os.listdir(a.piezas):
        if n == mala:
            shutil.copyfile(os.path.join(a.piezas, n), os.path.join(d, n))
            with open(os.path.join(d, n), "r+b") as f:
                f.seek(os.path.getsize(os.path.join(d, n)) // 2)
                b = f.read(1)
                f.seek(-1, 1)
                f.write(bytes([b[0] ^ 255]))
        else:
            _enlaza(os.path.join(a.piezas, n), os.path.join(d, n))
    return d, mala


def danada(a):
    d, mala = _con_una_mala(a, "malas")
    e = Equipo(a, "danada")
    r = e.corre("poner_ias", d)
    f = e.lineas("FALLO")
    di(r == 4 and f and f[0][1] == "faltan_piezas" and f[0][3] == "1" and e.lineas("AVISO"), "sin otra copia ni internet: dice que falta esa", (r, e.lineas()[-3:]))
    r = e.corre("poner_ias", a.piezas)
    acaba_bien(e, r, "con la carpeta buena, sigue y termina")
    e.fuera()
    e = Equipo(a, "danada2")                           # la dañada, en la carpeta; la buena, en su subcarpeta IA
    os.makedirs(os.path.join(d, "IA"))
    _enlaza(os.path.join(a.piezas, mala), os.path.join(d, "IA", mala))
    r = e.corre("poner_ias", d)
    di(bool(e.lineas("AVISO")), "avisa de la dañada", e.lineas()[-3:])
    acaba_bien(e, r, "con otra copia buena: la toma de ahí")
    e.fuera()
    shutil.rmtree(d, ignore_errors=True)


def internet(a):
    Servidor.PIEZAS, Servidor.cortes = a.piezas, 0
    Servidor.CORTE = min(700 << 20, max(os.path.getsize(os.path.join(a.piezas, n)) for n in os.listdir(a.piezas)) // 3)
    Servidor.DANADA = _las_suyas(a)[0]
    s = ThreadingHTTPServer(("127.0.0.1", 0), Servidor)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % s.server_port
    e = Equipo(a, "internet")
    e.corre("cuanto_ias", url=url, red=True)
    c = e.lineas("OK")[0][1:]
    di(c[2] == "0" and int(c[3]) > 0, "sin la carpeta IA: dice cuánto hay que bajar", c)
    p = e.lanza("poner_ias", url=url, red=True)
    e.espera_bytes(p, 0.4)
    if p.poll() is None:                               # (un paquete chico acaba antes de poder matarlo)
        p.kill()
        p.communicate()
        r = e.corre("poner_ias", url=url, red=True)
    else:
        r, e.dijo = p.returncode, p.communicate()[0]
    b = [int(x[1]) for x in e.lineas("BYTES")]
    di(e.lineas("FUENTE")[0][1] == "internet" and Servidor.cortes > 0, "se bajan aunque se corte %d veces y se mate a la mitad" % Servidor.cortes, e.lineas("FUENTE"))
    di(any("llegó mal" in x[1] for x in e.lineas("AVISO")) or Servidor.DANADA not in Servidor.vistos or b[0] > 0, "la que llegó mal se vuelve a traer")
    acaba_bien(e, r, "y termina")
    e.fuera()
    s.shutdown()


def sin_red(a):
    e = Equipo(a, "sin_red")
    r = e.corre("poner_ias")
    f = e.lineas("FALLO")
    di(r == 4 and f[0][1] == "faltan_piezas" and int(f[0][3]) > 0, "sin piezas ni internet: faltan_piezas", (r, e.lineas()))
    t = time.time()
    r = e.corre("poner_ias", url="http://127.0.0.1:9/", red=True)
    di(r == 4 and time.time() - t < 90, "con la red caída, lo dice en %.0f s" % (time.time() - t), (r, e.lineas()[-3:]))
    d = os.path.join(a.en, "casi")                     # falta una pieza: las demás IA se ponen
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    ns = _las_suyas(a)
    for n in ns[:-1]:
        _enlaza(os.path.join(a.piezas, n), os.path.join(d, n))
    r = e.corre("poner_ias", d)
    di(r == 4 and e.lineas("FALLO")[0][3] == "1", "falta una pieza: pone las demás y dice cuál falta", e.lineas()[-2:])
    r = e.corre("poner_ias", a.piezas)
    acaba_bien(e, r, "con la que faltaba, termina")
    shutil.rmtree(d, ignore_errors=True)
    e.fuera()


def sin_sitio(a):
    """El disco lleno no se puede fabricar sin permisos de administrador: aquí el módulo, con un disco que miente."""
    e = Equipo(a, "dentro")                            # los datos de este mismo proceso
    os.environ.update(TRAILER_IA_DESCARGA="0", TRAILER_IA_SOLO_AQUI="1")
    paquete_ia = _modulo(a)
    import tareas
    de_verdad, abrir = shutil.disk_usage, open
    paquete_ia.shutil.disk_usage = lambda d: type("U", (), {"free": 2 << 30})()
    try:
        r = paquete_ia.tarea("cuanto_ias", tareas.Estado(e.estado), a.piezas)
        c = e.lineas("OK")[0][1:]
        di(r == 0 and int(c[6]) == int(c[0]) + (1 << 30) - (2 << 30), "«cuanto» dice cuánto falta de sitio", c)
        r = paquete_ia.tarea("poner_ias", tareas.Estado(e.estado), a.piezas)
        f = e.lineas("FALLO")
        di(r == 3 and f[0][1] == "sin_sitio" and f[0][2] == c[6] and not os.path.exists(os.path.join(e.datos, "ia", "gguf")),
           "«poner» lo dice antes de copiar nada", (r, e.lineas()))
    finally:
        paquete_ia.shutil.disk_usage = de_verdad
    van = [0]

    class Lleno:
        def __init__(self, f):
            self.f = f

        def write(self, b):
            van[0] += len(b)
            if van[0] > 2 << 30:
                raise OSError(errno.ENOSPC, "No space left on device")
            return self.f.write(b)

        def __getattr__(self, n):
            return getattr(self.f, n)
    paquete_ia.open = lambda r, m="r", *x, **k: Lleno(abrir(r, m, *x, **k)) if ".poniendo" in str(r) and "b" in m and m != "rb" else abrir(r, m, *x, **k)
    try:
        r = paquete_ia.tarea("poner_ias", tareas.Estado(e.estado), a.piezas)
        f = e.lineas("FALLO")
        di(r == 3 and f and f[0][1] == "sin_sitio" and int(f[0][2]) > 0, "se llena a la mitad: lo dice", (r, e.lineas()[-3:]))
    finally:
        del paquete_ia.open
    r = e.corre("poner_ias", a.piezas)
    acaba_bien(e, r, "con sitio otra vez, sigue y termina")
    e.fuera()


def ya_estan(a):
    e = Equipo(a, "ya_estan")
    with open(os.environ.get("TRAILER_IA_PAQUETE") or os.path.join(PROGRAMA, "recursos", "ia", "paquete.json"), encoding="utf-8") as f:
        ias = json.load(f)["ias"]
    una = next((x for x in ias if x.get("tambien")), None)
    if una:                                            # la versión sin aligerar, con sus tamaños
        for rel, tam in una["tambien"][0]:
            r = os.path.join(e.datos, "ia", *rel.split("/"))
            os.makedirs(os.path.dirname(r), exist_ok=True)
            with open(r, "wb") as f:
                f.truncate(tam)
    otra = min((x for x in ias if x["clase"] == "crudo" and x is not una), key=lambda x: x["puesto"])
    for rel, tam, _ in otra["archivos"]:               # y una copiada a mano
        r = os.path.join(e.datos, "ia", *otra["carpeta"].split("/"), *rel.split("/"))
        os.makedirs(os.path.dirname(r), exist_ok=True)
        with open(r, "wb") as f:
            f.truncate(tam)
    e.corre("cuanto_ias", a.piezas)
    c = e.lineas("OK")[0][1:]
    di(int(c[5]) - int(c[4]) == (2 if una else 1), "las que ya tenía no cuentan como que faltan", (c, una and una["id"], otra["id"]))
    with open(os.path.join(e.datos, "ia", "paquete.json"), "w", encoding="utf-8") as f:
        json.dump({"formato": 1, "puestas": {otra["id"]: {"huella": "la de una versión de antes"}}}, f)
    e.corre("cuanto_ias", a.piezas)
    antes, c = int(c[4]), e.lineas("OK")[0][1:]
    di(int(c[4]) == antes + 1, "y la que puso una versión anterior sí, aunque mida lo mismo", c)
    e.fuera()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--piezas", default="D:/TRAILER PAQUETE IA/IA")
    ap.add_argument("--en", default="D:/prueba_paquete_ia")
    ap.add_argument("--exe")
    ap.add_argument("--solo", default="apagado,entero,corte,muerte,danada,internet,sin_red,sin_sitio,ya_estan")
    ap.add_argument("--contra", default="0ee3b22", help="el commit de la última versión publicada (0ee3b22 = 1.9.147)")
    ap.add_argument("--dejar", action="store_true", help="no borrar lo puesto")
    a = ap.parse_args()
    a.piezas, a.en = os.path.abspath(a.piezas), os.path.abspath(a.en)
    os.makedirs(a.en, exist_ok=True)
    os.environ["TRAILER_DATOS"] = os.path.join(a.en, "dentro")         # antes de cargar nada del programa: ver _modulo
    for x in a.solo.split(","):
        print("%s" % x.upper(), flush=True)
        try:
            globals()[x](a)
        except Rapido:
            print("  (acabó antes de poder cortarla: la muestra es demasiado chica para este equipo; eso queda sin probar)")
    if not a.dejar:
        shutil.rmtree(a.en, ignore_errors=True)
    print("%d bien, %d mal" % tuple(bien))
    sys.exit(1 if bien[1] else 0)

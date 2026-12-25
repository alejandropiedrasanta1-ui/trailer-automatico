# -*- coding: utf-8 -*-
"""
probar_mudanza_azar.py - (25-dic) nucleo/mudanza.py contra miles de historias al azar: instalar en un disco, cancelar, cortarse la luz en CUALQUIER operación,
que el antivirus no deje, que un disco se desconecte o se llene, trabajar entre medias, volver a una carpeta de antes, liberar o decir «Ahora no»… El banco (todo
en este proceso, con un usuario inventado y carpetas que hacen de disco: no toca ni el registro, ni fuentes, ni nada de la persona) es del revisor que encontró
que ir y volver sin liberar (D: -> E: -> D: -> E:) dejaba Datos vacío.

  python PROGRAMA/herramientas/probar_mudanza_azar.py                     los casos sueltos, todas las idas y vueltas y 360 historias (~8 min; es la última
                                                                          de probar_mudanza.py)
  python PROGRAMA/herramientas/probar_mudanza_azar.py --casos | --idas    solo los casos sueltos, o solo las idas y vueltas
  python PROGRAMA/herramientas/probar_mudanza_azar.py --azar 5000 2000    2000 historias desde la semilla 5000        (--a-la-vez 6)
  python PROGRAMA/herramientas/probar_mudanza_azar.py --dejadas 5000 500  500 que empiezan dejando una carpeta a medias: por ella se pregunta («¿Traigo lo que quedó?»)
  python PROGRAMA/herramientas/probar_mudanza_azar.py --semilla 5081      una, contada paso a paso           (--semillas: las que un día fallaron)
  python PROGRAMA/herramientas/probar_mudanza_azar.py --exhaustivo 1      un corte en CADA operación, en 34 recorridos (3: una de cada tres…)
  --codigo <carpeta con nucleo dentro>                                    contra otra versión (la publicada, por ejemplo)

Reglas: (1) nada que existiera desaparece del todo, salvo lo que la persona borró o cambió ella; (2) tras una mudanza que dice «bien», lo que se veía en la casa de
antes se ve en la nueva, en su sitio, y los ajustes son los últimos; (3) al final, todo está en la casa (en su sitio o en «Lo de antes»).
"""
import builtins
import collections
import gzip
import itertools
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
A = sys.argv
CODIGO = os.path.abspath(A[A.index("--codigo") + 1]) if "--codigo" in A else os.path.dirname(AQUI)
for x in ("TRAILER_CASA", "TRAILER_DATOS", "TRAILER_CASA_VIEJA", "TRAILER_PROGRAMA_VIEJO"):
    os.environ.pop(x, None)
os.environ["TRAILER_DATOS"] = os.path.join(tempfile.gettempdir(), "sin_uso_mudanza_azar")
sys.path.insert(0, os.path.join(CODIGO, "nucleo"))
import _winapi  # noqa: E402

import mudanza  # noqa: E402
import rutas  # noqa: E402

REAL = {n: getattr(os, n) for n in ("rename", "replace", "remove", "rmdir", "mkdir", "utime", "unlink", "stat", "scandir", "listdir")}
REAL.update(open=builtins.open, junction=_winapi.CreateJunction, isdir=os.path.isdir, isfile=os.path.isfile, lexists=os.path.lexists, isjunction=os.path.isjunction)


class Corte(BaseException):
    """Se fue la luz: a partir de aquí nada más toca el disco."""


class Reloj:
    """Cuenta las operaciones que cambian el disco. en: en cuál pasa algo; que: qué (corte · antivirus · sin disco · lleno); disco: cuál se va."""
    activo, cuenta, en, que, cortado, disco, veces = False, 0, None, "corte", False, "", 0


CANDADO = threading.Lock()


def _en_ese_disco(rutas_):
    return any(isinstance(r, str) and "\\" + Reloj.disco + "\\" in r + "\\" for r in rutas_)


def _toca(*donde, escribe=False):
    if not Reloj.activo:
        return
    with CANDADO:
        if Reloj.cortado:
            raise Corte()
        Reloj.cuenta += 1
        if Reloj.en is None or Reloj.cuenta < Reloj.en:
            return
        if Reloj.que == "corte":
            Reloj.cortado = True
            raise Corte()
        if Reloj.que == "antivirus" and Reloj.veces > 0:
            Reloj.veces -= 1
            raise PermissionError(13, "Acceso denegado", str(donde[0]) if donde else "", 5)
        if Reloj.que == "lleno" and escribe:
            raise OSError(28, "No queda espacio en el disco")
    if Reloj.que == "sin disco" and _en_ese_disco(donde):
        raise OSError(22, "El dispositivo no está conectado", str(donde[0]), 1167)


def _ido(r):
    return Reloj.activo and Reloj.que == "sin disco" and Reloj.en is not None and Reloj.cuenta >= Reloj.en and _en_ese_disco([r])


def _con(nombre):
    f = REAL[nombre]

    def g(*a, **k):
        _toca(*a[:2])
        if nombre in ("rename", "replace") and Reloj.activo and _fisico(a[0]) != _fisico(a[1]):
            raise OSError(18, "El sistema no puede mover el archivo a otra unidad de disco", str(a[0]), 17)
        return f(*a, **k)
    return g


def _fisico(p):
    """En qué disco está de verdad (si se llega por un enlace, el del otro lado)."""
    return _disco(os.path.realpath(os.path.dirname(str(p))))


def _mira(nombre, si_no):
    """Lo que solo mira: con el disco desconectado, no está (o es un error)."""
    f = REAL[nombre]

    def g(r=".", *a, **k):
        if _ido(r):
            if si_no is None:
                raise FileNotFoundError(2, "El dispositivo no está conectado", str(r))
            return si_no
        return f(r, *a, **k)
    return g


for n in ("rename", "replace", "remove", "rmdir", "mkdir", "utime", "unlink"):
    setattr(os, n, _con(n))
for n in ("stat", "scandir", "listdir"):
    setattr(os, n, _mira(n, None))
for n in ("isdir", "isfile", "lexists", "isjunction"):
    setattr(os.path, n, _mira(n, False))


def _junction(hacia, desde):
    """El instante entre quitar una carpeta y poner su enlace no se corta (cambiar de sitio y enlazar son dos operaciones de Windows); ya cortado, nada."""
    if Reloj.activo and Reloj.cortado:
        raise Corte()
    if _ido(desde):
        raise OSError(22, "El dispositivo no está conectado", desde, 1167)
    return REAL["junction"](hacia, desde)


def _abrir_para(p, m="r", *a, **k):
    if any(c in m for c in "wax+"):
        _toca(str(p), escribe=True)
    elif _ido(str(p)):
        raise FileNotFoundError(2, "El dispositivo no está conectado", str(p))
    return REAL["open"](p, m, *a, **k)


_gz, _abre0 = gzip.open, getattr(mudanza, "_abrir", None)


def _gzip(p, m="rb", *a, **k):
    if "w" in m:
        _toca(str(p), escribe=True)
    return _gz(p, m, *a, **k)


def _abrir(p):
    if _ido(p):
        raise FileNotFoundError(2, "El dispositivo no está conectado", p)
    return _abre0(p)


_winapi.CreateJunction = _junction
os.fsync = lambda fd: None
mudanza.open, mudanza.gzip.open = _abrir_para, _gzip
if _abre0:
    mudanza._abrir = _abrir
mudanza.time = type("Tiempo", (), {k: staticmethod(getattr(time, k)) for k in ("time", "time_ns", "monotonic", "strftime")} | {"sleep": staticmethod(lambda _s: None)})
mudanza._fuentes, mudanza._soltar_fuentes, mudanza._poner_fuentes, mudanza._poner_ficha = lambda de: [], lambda de: None, lambda de, a: None, lambda antes: None
mudanza._discos = lambda: [os.path.join(ZONA[1], x) for x in ("disco_d", "disco_e", "aqui")] if ZONA[1] else []
_disco0, REGISTRADO = mudanza._disco, [None]
mudanza._esta_el_disco, mudanza._registrado = lambda r: not _ido(r), lambda: REGISTRADO[0]


def _disco(r):
    m = re.search(r"\\(disco_[a-z])(\\|$)", os.path.abspath(r).lower())
    return m.group(1) if m else "c"


mudanza._disco = _disco
os.environ.setdefault("TRAILER_PAPELERA", "?")                 # (zona() pone la suya: nunca la Papelera de verdad)
ZONA = [None, None]                                        # la de todas, y la de ahora


# ---------------------------------------------------------------- archivos (sin contar operaciones)
def L(p):
    return p if p.startswith("\\\\?\\") else "\\\\?\\" + os.path.abspath(p)


def poner(ruta, contenido=b"x", fecha=None):
    d = L(os.path.dirname(ruta))
    falta = []
    while not REAL["isdir"](d):
        falta.append(d)
        d = os.path.dirname(d)
    for x in reversed(falta):
        REAL["mkdir"](x)
    with REAL["open"](L(ruta), "wb") as f:
        f.write(contenido if isinstance(contenido, bytes) else contenido.encode("utf-8"))
    if fecha:
        REAL["utime"](L(ruta), (fecha, fecha))


def leer(ruta):
    with REAL["open"](L(ruta), "rb") as f:
        return f.read()


def limpiar(d):
    antes, Reloj.activo = Reloj.activo, False
    for raiz, ds, _fs in os.walk(L(d)):
        for x in list(ds):
            p = os.path.join(raiz, x)
            if REAL["isjunction"](p) or os.path.islink(p):
                REAL["rmdir"](p)
                ds.remove(x)

    def otra(fn, p, _e):
        try:
            os.chmod(p, 0o600)
            fn(p)
        except OSError:
            pass
    shutil.rmtree(L(d), onexc=otra)
    Reloj.activo = antes


LEIDOS = {}


def _lee(p):
    """El contenido, sin volver a abrir lo que no cambió (el antivirus mira cada apertura: era la mitad del tiempo). El número de archivo no se repite."""
    s = REAL["stat"](p)
    k = (s.st_ino, s.st_birthtime_ns, s.st_mtime_ns, s.st_size)
    if k not in LEIDOS:
        with REAL["open"](p, "rb") as a:
            LEIDOS[k] = a.read()
    return LEIDOS[k]


def lista(raiz, enlaces=False):
    """{relativa: contenido} sin entrar en enlaces."""
    out, base = {}, L(raiz)
    if not REAL["isdir"](base):
        return out
    for d, ds, fs in os.walk(base):
        for x in list(ds):
            p = os.path.join(d, x)
            if REAL["isjunction"](p):
                if enlaces:
                    out[os.path.relpath(p, base) + " ->"] = os.readlink(p).replace("\\\\?\\", "").encode()
                ds.remove(x)
        for f in fs:
            p = os.path.join(d, f)
            out[os.path.relpath(p, base)] = _lee(p)
    return out


def toks(d):
    """{ficha: [dónde]} de todas las TOK-… que hay bajo d."""
    out = {}
    for r, c in lista(d).items():
        for m in re.findall(rb"TOK-[A-Za-z0-9_]+", c):
            out.setdefault(m.decode(), []).append(r)
    return out


class Est:
    def __init__(self, parar_en=None):
        self.n, self.parar_en, self.dicho = 0, parar_en, []

    def progreso(self, n, t):
        self.dicho.append((n, t))

    def parar(self):
        self.n += 1
        return self.parar_en is not None and self.n >= self.parar_en


class Usuario:
    """Datos, licencia, proxies, copia de USB y eventos en el Escritorio, con el programa de antes; y lo que hace el instalador alrededor de la mudanza."""

    def __init__(self, zona, nombre="José Ñ"):
        self.zona = zona
        self.yo = os.path.join(zona, nombre)
        self.datos = os.path.join(self.yo, "AppData", "Local", "TrailerAutomatico")
        self.lic, self.videos, self.esc = (os.path.join(self.yo, x) for x in (".trailer_automatico", "Videos", "Desktop"))
        self.prox = os.path.join(self.videos, "PROXIES TRAILER AUTOMATICO")
        self.usb = os.path.join(self.videos, "MATERIAL TRAILER AUTOMATICO")
        os.makedirs(self.esc)
        self.casa, self.log, self.preguntado = None, [], []

    def disco(self, letra, nombre="TrailerAutomatico"):
        return os.path.join(self.zona, "disco_" + letra, nombre)

    def entorno(self, casa):
        os.environ["USERPROFILE"], os.environ["LOCALAPPDATA"] = self.yo, os.path.join(self.yo, "AppData", "Local")
        rutas.carpeta_videos = lambda: self.videos
        rutas._escritorio = lambda: self.esc
        rutas.CASA = casa
        rutas.DATOS = os.path.join(casa, "Datos") if casa else self.datos

    def _corre(self, f, corte=None, que="corte", disco="", veces=1):
        Reloj.activo, Reloj.cuenta, Reloj.en, Reloj.cortado, Reloj.que, Reloj.disco, Reloj.veces = True, 0, corte, False, que, disco, veces
        try:
            r = f()
            return ("corte" if Reloj.cortado else "ok"), r
        except Corte:
            return "corte", None
        except mudanza.NoCabe as ex:
            return "nocabe", str(ex)
        except OSError as ex:
            return "error", str(ex)
        finally:
            Reloj.activo = False

    def instalar(self, casa, corte=None, parar_en=None, que="corte", disco="", veces=1, registrar=True, marca=True):
        """Lo que hace el instalador: quitar los enlaces de la casa a la que se vuelve, mudar y, si sale bien, la marca y quitar la de antes.
        registrar=False: se fue la luz justo al terminar la mudanza: el programa instalado sigue siendo el de antes."""
        vieja = self.casa if self.casa and os.path.normcase(self.casa) != os.path.normcase(casa) else None
        self.entorno(casa)
        poner(os.path.join(casa, "Datos", "registro", "instalador.log"), "lo que dice el instalador") if not (vieja and REAL["isjunction"](os.path.join(casa, "Datos"))) else None
        if vieja:
            for s in ("Datos", "Proxies", "Material copiado", "EVENTOS TERMINADOS"):
                q = os.path.join(casa, s)
                if REAL["isjunction"](q):
                    REAL["rmdir"](q)
        poner(os.path.join(casa, "Datos", "temporal", "trailer_mudar.txt"), "")
        poner(os.path.join(casa, "Datos", "registro", "instalador.log"), "lo que dice el instalador")
        self.est = Est(parar_en)
        como, r = self._corre(lambda: mudanza.mudar(self.est, vieja, None), corte, que, disco, veces)
        if como == "ok":
            if marca:
                poner(os.path.join(casa, "TrailerAutomatico.casa"), "marca")
            if registrar:
                if vieja and REAL["isfile"](os.path.join(vieja, "TrailerAutomatico.casa")):
                    REAL["remove"](os.path.join(vieja, "TrailerAutomatico.casa"))
                self.casa = casa
        return como, r

    def abrir(self, corte=None, contesta=None, entre=None, **k):
        """contesta: lo que diría la persona si se le pregunta por lo que quedó en una carpeta a medias (True: «Traerlo», False: «Quitarlo»). entre: lo que hace
        mientras la pregunta está en pantalla."""
        self.entorno(self.casa)
        self.log, self.preguntado = [], []

        def f():
            mudanza.terminar_pendiente(self.log.append)
            atras = mudanza.quedo_atras() if contesta is not None and hasattr(mudanza, "quedo_atras") else None
            if atras:
                self.preguntado = atras[3]
                if entre:
                    vivo, Reloj.activo = Reloj.activo, False
                    entre()
                    Reloj.activo = vivo
                mudanza.traer_atras(contesta, self.log.append)
            return mudanza.pendiente()
        return self._corre(f, corte, **k)

    def faltan(self):
        self.entorno(self.casa)
        return mudanza.faltan()

    def liberar(self, traer=True, corte=None, **k):
        self.entorno(self.casa)
        self.log = []
        return self._corre(lambda: mudanza.liberar(self.log.append, traer=traer), corte, **k)

    def apuntado(self, casa=None):
        try:
            return json.loads(leer(os.path.join(casa or self.casa, "Datos", "mudanza.json")).decode("utf-8"))
        except (OSError, ValueError):
            return {}


def basico(zona, nombre="José Ñ", sufijo="", hace=86400):
    """Un usuario con lo normal, en chico: cada archivo lleva una ficha TOK-… para seguirle la pista."""
    u, t = Usuario(zona, nombre), time.time() - hace

    def ficha(x):
        return "TOK-" + x + sufijo
    poner(os.path.join(u.datos, "config.json"), json.dumps({"tok": ficha("config"), "drp": u.datos + "\\x.drp"}), t)
    poner(os.path.join(u.datos, "analisis", "estado_programa.json"), json.dumps({"tok": ficha("estado"), "c": [u.datos + "\\trabajo\\a"]}), t)
    poner(os.path.join(u.datos, "analisis", "boda.json"), json.dumps({"tok": ficha("analisis")}), t)
    poner(os.path.join(u.datos, "trabajo", "1 MATERIAL", "nota.txt"), ficha("trabajo"), t)
    poner(os.path.join(u.datos, "plantillas_eventos", "BODA ANA", "TRAILER.drp"), ficha("drp"), t)
    poner(os.path.join(u.datos, "miniaturas", "m1.jpg"), ficha("mini"), t)
    poner(os.path.join(u.lic, "licencia.dat"), ficha("licencia"), t)
    poner(os.path.join(u.prox, "a_proxy.mov"), ficha("proxy"), t)
    poner(os.path.join(u.usb, "tarjeta 1", "C0001.MP4"), ficha("toma1"), 1_700_000_000)
    poner(os.path.join(u.usb, "tarjeta 1", "C0002.MP4"), ficha("toma2"), 1_700_000_100)
    poner(os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "FINAL.mp4"), ficha("final"), t)
    return u


def zona(nombre):
    z = os.path.join(ZONA[0], nombre)
    if REAL["isdir"](z):
        limpiar(z)
    os.makedirs(z)
    LEIDOS.clear()
    ZONA[1] = z
    os.environ["TRAILER_PAPELERA"] = os.path.join(z, "papelera")      # (nunca la de verdad: papelera.enviar)
    return z


def en_la_papelera(z, ts):
    """¿Están todas esas fichas en la Papelera, y en ningún otro sitio?"""
    hay = toks(z)
    return all(hay.get(x) and all(d.startswith("papelera\\") for d in hay[x]) for x in ts)


# ---------------------------------------------------------------- una historia al azar
REHACE = ("proxies", "datos\\miniaturas", "datos\\analisis\\cuadros", "datos\\respaldos")


def parte_de(rel):
    """La ruta dentro de la casa (sin .mudanza, aparte, Lo de antes)."""
    r = rel.lower()
    for x in (".mudanza\\aparte\\", ".mudanza\\", "lo de antes\\"):
        if r.startswith(x):
            r = r[len(x):]
    return r


class Caso:
    def __init__(self, semilla):
        self.r, self.s = random.Random(semilla), semilla
        self.r2 = random.Random(semilla * 7 + 3)           # (lo que se añade después lo decide otro azar: así las SEMILLAS siguen contando lo mismo)
        self.r3, self.q, self.nuevas, self.preguntadas = random.Random(semilla * 13 + 5), 0, set(), 0
        self.z = zona("s%d" % semilla)
        self.u = basico(self.z)
        for i in range(self.r.randint(0, 3)):
            poner(os.path.join(self.u.esc, "EVENTO TERMINADO - EV%d" % i, "VIDEO TERMINADO", "V%d.mp4" % i), "TOK-ev%d" % i, time.time() - 5000 * i - 90000)
        self.n, self.hist, self.borrado, self.confiado, self.raro, self.retocado, self.a_medias = 0, [], set(), set(), [], set(), False
        self.pedidas, self.dichas = [], set()
        self.reloj = time.time() - 80000
        self.sitios = [self.u.disco("d"), self.u.disco("e", "Datos\\TrailerAutomatico" if semilla % 2 else "TrailerAutomatico"), os.path.join(self.z, "aqui", "TrailerAutomatico"), self.u.disco("d", "Otra\\TrailerAutomatico"),
                       os.path.join(self.z, "aqui2", "TrailerAutomatico")]
        self.intentada, self.vio, self.destino, self.ultimo = False, None, None, {"config.json": "TOK-config", "analisis\\estado_programa.json": "TOK-estado"}

    def vivos(self):
        """[(ruta absoluta, relativa en la casa)] de lo que la persona ve ahora."""
        u = self.u
        if u.casa:
            base = [(os.path.join(u.casa, x), x) for x in ("Datos", "Material copiado", "EVENTOS TERMINADOS", "Proxies")]
        else:
            base = [(u.datos, "Datos"), (u.usb, "Material copiado"), (u.prox, "Proxies"), (u.lic, "Datos\\licencia")]
            # (cortado en el instante de cambiar un enlace, el de antes se llama «x.~trailer» hasta que se abre el programa o se sigue)
            base += [(os.path.join(u.esc, d), "EVENTOS TERMINADOS\\" + d.removesuffix(".~trailer")) for d in REAL["listdir"](u.esc) if d.startswith("EVENTO")]
        out = []
        for d, a in base:
            d2 = os.path.realpath(d) if REAL["isjunction"](d) else d
            out += [(os.path.join(d2, r), os.path.join(a, r)) for r in lista(d2)]
        return out

    def ve(self):
        """{ficha: {relativas}} de lo que se ve ahora en la casa viva (los eventos, tomas y datos, cada cosa en su sitio)."""
        out = {}
        for p, r in self.vivos():
            if r.endswith(".~trailer"):
                continue                                   # (una copia sin terminar de algo que ya se borró: se guarda, pero no es un video)
            for m in re.findall(rb"TOK-[A-Za-z0-9_]+", leer(p)):
                out.setdefault(m.decode(), set()).add(r.lower())
        return out

    def carpetas(self):
        u = self.u
        if u.casa:
            return os.path.join(u.casa, "Datos"), os.path.join(u.casa, "Material copiado"), os.path.join(u.casa, "EVENTOS TERMINADOS")
        return tuple(os.path.realpath(x) if REAL["isjunction"](x) else x for x in (u.datos, u.usb, u.esc))

    def persona(self, que=None):
        r, u = self.r, self.u
        self.vio = None
        self.reloj += 1000 if r.random() < 0.93 else -400_000      # (sin pila, el reloj de la computadora vuelve atrás)
        que = que or r.choice(["video", "evento", "toma", "dato", "ajuste", "ajuste", "renombra", "borra", "borra_evento", "retoca", "mayusculas", "en_la_de_antes", "borra_datos"])
        datos, usb, esc = self.carpetas()
        self.n += 1
        t = "TOK-n%d" % self.n
        evs = [x for x in (REAL["listdir"](esc) if REAL["isdir"](esc) else []) if x.startswith("EVENTO") and REAL["isdir"](os.path.join(esc, x))]
        v = [x for x in self.vivos() if re.search(rb"TOK-", leer(x[0]))]
        if que == "video" and evs:
            poner(os.path.join(esc, r.choice(evs), "VIDEO TERMINADO", "N%d.mp4" % self.n), t, self.reloj)
        elif que == "evento":
            poner(os.path.join(esc, "EVENTO TERMINADO - N%d" % self.n, "VIDEO TERMINADO", "N%d.mp4" % self.n), t, self.reloj)
        elif que == "toma":
            poner(os.path.join(usb, "tarjeta %d" % r.randint(1, 3), "N%d.MP4" % self.n), t, 1_700_000_000 + self.n * 60)
        elif que == "dato":
            poner(os.path.join(datos, r.choice(["plantillas_eventos", "analisis", "trabajo"]), "n%d.json" % self.n), json.dumps({"tok": t, "ruta": datos + "\\x"}), self.reloj)
        elif que == "ajuste":
            cual = r.choice(["config.json", "analisis\\estado_programa.json"])
            poner(os.path.join(datos, cual), json.dumps({"tok": t, "ruta": datos + "\\x"}), self.reloj)
            self.ultimo[cual] = t
        elif que == "mayusculas":
            c = [x for x in v if x[1].lower().startswith(("material copiado", "eventos"))]
            if not c:
                return
            p = r.choice(c)[0]
            p = p if r.random() < 0.5 else os.path.dirname(p)
            REAL["rename"](L(p), L(os.path.join(os.path.dirname(p), os.path.basename(p).swapcase())))
        elif que == "en_la_de_antes":                      # copia algo con el Explorador en una carpeta que ya pasó y aún no se ha liberado
            c = [x[0] for x in (u.apuntado().get("quitar") or [] if u.casa else []) if REAL["isdir"](x[0]) and not REAL["isjunction"](x[0]) and ".mudanza" not in x[0] and "Lo de antes" not in x[0]
                 and re.search("MATERIAL TRAILER|Material copiado|EVENTO", x[0])]
            if not c:
                return
            poner(os.path.join(r.choice(c), "puesto despues %d.mp4" % self.n), t, 1_650_000_000 + self.n)
        elif que == "borra_datos":                         # canceló, lo cree pasado y borra de C: una carpeta de datos: si hay copia en algún sitio, tiene que aparecer
            p = os.path.join(datos, r.choice(["plantillas_eventos", "trabajo", "analisis"]))
            if u.casa or not self.intentada or not REAL["isdir"](p) or REAL["isjunction"](u.datos):
                return
            antes = set(toks(p))
            limpiar(p)
            quedan = set(toks(self.z))
            self.confiado |= antes & quedan - set(self.ultimo.values())
            self.borrado |= antes - quedan
            if p.endswith("analisis"):
                self.ultimo.pop("analisis\\estado_programa.json", None)
        elif que == "renombra":
            c = [x for x in v if x[1].lower().startswith("material copiado")]
            if not c:
                return
            p = r.choice(c)[0]
            REAL["rename"](L(p), L(os.path.join(os.path.dirname(p), "VIDEO %03d.MP4" % self.n)))
        elif que == "retoca":
            c = [x for x in v if x[1].lower().startswith("eventos")]
            if not c:
                return
            p = r.choice(c)[0]
            self.retocado |= set(re.findall(r"TOK-\w+", leer(p).decode()))
            poner(p, t, self.reloj)
        else:
            c = [x for x in v if x[1].lower().startswith(("eventos", "material"))] if que == "borra" or not evs else [x for x in v if x[1].lower().startswith("eventos")]
            if not c or que in ("video",):
                return
            p = r.choice(c)[0]
            ts = set(re.findall(r"TOK-\w+", leer(p).decode()))
            if que == "borra_evento":
                raiz = re.match(r"(.*\\EVENTO TERMINADO - [^\\]+)", p, re.I)
                if not raiz:
                    return
                raiz = raiz.group(1)
                ts = {m.decode() for x in lista(raiz).values() for m in re.findall(rb"TOK-\w+", x)}
                limpiar(raiz)
            else:
                REAL["remove"](L(p))
            quedan = set(toks(self.z))                     # lo creía ya pasado (canceló) y sí hay copia: tiene que aparecer
            self.confiado -= ts if u.casa else ts - quedan      # (y si lo borra ya en su casa, o no hay otra copia, es que no lo quiere)
            self.confiado |= ts & quedan if not u.casa and self.intentada else set()
            self.borrado |= ts - quedan if not u.casa and self.intentada else ts
        self.hist.append("persona:" + que)

    def mientras(self):
        """Con la pregunta en pantalla (puede pasar horas), la persona copia algo en esa carpeta, o cambia algo de lo que se nombra. Eso no se le preguntó."""
        c = [k for k in mudanza._PREGUNTADO if REAL["isdir"](L(k))]
        if not c:
            return
        r, p = self.r3, self.r3.choice(sorted(c))
        self.q += 1
        t = "TOK-q%d" % self.q
        cual = r.choice(sorted(mudanza._PREGUNTADO[p])) if r.random() < 0.5 else "copiado ahora %d.mp4" % self.q
        if REAL["isfile"](L(os.path.join(p, cual))):
            self.retocado |= set(re.findall(r"TOK-\w+", leer(os.path.join(p, cual)).decode()))
        poner(os.path.join(p, cual), t, self.reloj + self.q)
        self.nuevas.add(t)
        self.hist.append("(mientras: %s)" % ("copia" if "copiado" in cual else "cambia"))

    def programa(self, nombre, f, op):
        antes = self.vio if self.vio is not None else toks(self.z)
        try:
            r = f()
        except Exception as ex:                            # noqa: BLE001
            Reloj.activo = False
            self.raro.append("%s: EXCEPCIÓN %r %s" % (nombre, ex, traceback.format_exc()[-900:]))
            r = ("excepcion", None)
        self.hist.append("%s=%s" % (nombre, r[0]))
        if op == "abrir0":
            self.pedidas = [x.lower().replace(" (a medias)", "") for x in self.u.preguntado]
        if op in ("abrir0", "liberar0"):
            self.dichas |= {t for t, d in antes.items() if self.pedida(d)}      # (dijo «Quitarlo»: si se corta, se termina otro día, y sigue siendo lo que ella dijo)
        ahora = self.vio = toks(self.z)
        for t in self.nuevas - set(ahora):
            self.raro.append("%s: PERDIDA %s, puesta con la pregunta en pantalla" % (nombre, t))
        self.nuevas.clear()
        tiradas = {t for t, d in ahora.items() if all(x.startswith("papelera\\") for x in d)}
        self.confiado -= tiradas & self.dichas             # (se le preguntó y dijo que se quitara: ya no lo espera)
        for t in tiradas - self.dichas - self.borrado - self.retocado:
            if not all(x.startswith("papelera\\") for x in antes.get(t, ["?"])):
                self.raro.append("%s: A LA PAPELERA SIN PREGUNTAR %s, que estaba en %s" % (nombre, t, [x[-110:] for x in antes.get(t, [])][:4]))
        for t in set(antes) - set(ahora):
            if not self.legitimo(t, antes[t], op):
                self.raro.append("%s: PERDIDA %s que estaba en %s" % (nombre, t, [x[-110:] for x in antes[t]][:4]))
        return r

    def pedida(self, donde):
        """¿Se le preguntó por ESE archivo? Por su sitio en la casa («Material copiado\\…»; en C: esa carpeta se llama de otra manera: se compara lo de dentro), y
        solo si en la casa no estaba: que se quite una copia vieja no da permiso para perder el bueno, que se llama igual."""
        casa = os.path.relpath(self.u.casa, self.z) + "\\" if self.u.casa else "?"
        if any(d.startswith(casa) and not d[len(casa):].startswith((".mudanza", "Lo de antes")) for d in donde):
            return False
        return any(("\\" + r).endswith("\\" + p.split("\\", 1)[1]) for r in self.rels(donde) for p in self.pedidas)

    def rels(self, donde):
        out = []
        for d in donde:                                    # d es relativa a la zona
            m = re.search(r"(TrailerAutomatico\\(?:\.mudanza|Lo de antes|Datos|Proxies|Material copiado|EVENTOS TERMINADOS).*)$", d)
            if "AppData\\Local\\TrailerAutomatico" in d:
                resto = d.split("AppData\\Local\\TrailerAutomatico")[1].lstrip("\\")
                out.append("datos\\" + (resto.split("\\", 1)[-1] if ".viejo" in d else resto).lower())
            elif m:
                out.append(parte_de(m.group(1)[len("TrailerAutomatico\\"):]).replace(".viejo", "").replace(".~trailer", ""))
            else:
                out.append(d.lower())
        return out

    def legitimo(self, t, donde, op):
        rels = self.rels(donde)
        if any(r.startswith(REHACE) or "proxies trailer" in r for r in rels) or t in self.retocado:
            return True
        if t in self.borrado and all(r.startswith("datos") or ".viejo" in d for r, d in zip(rels, donde)):
            return True
        casa = self.u.casa or self.destino                 # una versión vieja de un archivo de Datos: en la casa hay otra en su sitio
        return bool(casa) and all(r.startswith("datos\\") for r in rels) and any(REAL["isfile"](os.path.join(casa, re.sub(r"\\cerca\\\d+", "", r))) for r in rels)

    def se_ve_igual(self, nombre, antes):
        """Regla 2: tras una mudanza que dice «bien»."""
        ahora = self.ve()
        for t, rs in antes.items():
            if all(r.startswith(REHACE) for r in rs):
                continue
            if not rs & ahora.get(t, set()):
                self.raro.append("%s: NO SE VE %s, que estaba en %s (ahora: %s)" % (nombre, t, sorted(rs)[:2], sorted(ahora.get(t, []))[:2] or toks(self.z).get(t)))
        datos = self.carpetas()[0]
        for cual, t in self.ultimo.items():
            p = os.path.join(datos, cual)
            usa = re.findall(r"TOK-\w+", leer(p).decode()) if REAL["isfile"](p) else "NO ESTÁ"
            if usa != [t]:
                self.raro.append("%s: usa %s = %s, y el último era %s" % (nombre, cual, usa, t))

    def dejada(self):
        """Lo que hace falta para que haya algo por lo que preguntar: se corta hacia una carpeta, la persona borra lo que cree pasado (y trabaja), se instala en otra y se
        abre el programa. Al azar casi nunca se juntaban: con dos fallos puestos a propósito en esa pregunta, solo cantaba 1 historia de cada 100."""
        r, u = self.r, self.u
        una, otra = r.sample(self.sitios[:3], 2)
        self.instala(una, k=r.choice([{"corte": r.randint(30, 170)}, {"corte": r.randint(70, 130)}, {"registrar": False, "marca": r.random() < 0.7}]))
        for _ in range(r.randint(1, 4)):
            self.persona(r.choice(["borra", "borra", "borra_evento", "borra_datos", "retoca", "ajuste", "renombra", None]))
        if not self.raro:
            self.instala(otra, k={})
        for _ in range(r.randint(1, 2)):
            if u.casa and not self.raro:
                contesta, corte = r.choice([True, False, False]), r.randint(5, 120) if r.random() < 0.3 else None
                que = r.choice(["corte", "corte", "antivirus", "sin disco"])
                self.programa("abrir%s «%s»" % ("(%s %s)" % (corte, que) if corte else "", "Traerlo" if contesta else "Quitarlo"),
                              lambda: u.abrir(corte, contesta, self.mientras if r.random() < 0.5 else None, que=que, disco=r.choice(["disco_d", "disco_e"]), veces=9), "abrir" if contesta else "abrir0")
                self.preguntadas += bool(u.preguntado)
        if u.casa and not self.raro and r.random() < 0.6:  # y la otra pregunta: borra algo en la casa y libera lo de antes sin que vuelva
            for _ in range(r.randint(1, 3)):
                self.persona(r.choice(["borra", "borra", "borra_evento", "renombra", "retoca"]))
            self.pedidas = [x.lower().replace(" (a medias)", "") for x in u.faltan()[2]]
            self.preguntadas += bool(self.pedidas)
            corte, que = r.randint(5, 160) if r.random() < 0.35 else None, r.choice(["corte", "corte", "antivirus", "sin disco", "lleno"])
            self.programa("liberar0%s" % ("(%s %s)" % (corte, que) if corte else ""), lambda: u.liberar(False, corte, que=que, disco=r.choice(["disco_d", "disco_e"]), veces=r.choice([1, 9, 40])), "liberar0")

    def instala(self, d, final=False, k=None):
        u, r = self.u, self.r
        if k is not None:
            que = 2
        else:
            k, que = {}, r.random()
        self.destino = d
        if final:
            que = 1
        if que < 0.40:
            k = {"corte": r.randint(1, 170)}
        elif que < 0.50:
            k = {"parar_en": r.randint(1, 20)}
        elif que < 0.60:
            k = {"registrar": False, "marca": r.random() < 0.7}
        elif que < 0.68:
            k = {"corte": r.randint(1, 170), "que": "antivirus", "veces": r.choice([1, 3, 8, 40])}
        elif que < 0.74:
            k = {"corte": r.randint(1, 170), "que": "sin disco", "disco": r.choice(["disco_d", "disco_e"])}
        elif que < 0.78:
            k = {"corte": r.randint(1, 170), "que": "lleno"}
        nombre = "%sinstalar(%s%s)" % ("FIN " if final else "", os.path.relpath(d, self.z).replace("\\TrailerAutomatico", ""), "".join(", %s=%s" % x for x in k.items()))
        antes = self.ve()
        q = self.programa(nombre, lambda: u.instalar(d, **k), "mudar")
        self.intentada = self.intentada or q[0] != "ok" or k.get("registrar") is False
        self.a_medias = q[0] != "ok" or k.get("registrar") is False
        if q[0] == "ok" and k.get("registrar") is not False:
            self.se_ve_igual(nombre, antes)
        elif q[0] == "error" and not k:
            self.raro.append("%s: error «%s»" % (nombre, str(q[1])[:300]))
        return q

    def corre(self, pasos, dejada=False):
        u, r = self.u, self.r
        if dejada:
            self.dejada()
            pasos = r.randint(0, 5)
            if self.raro:
                return
        for _ in range(pasos):
            x = r.random()
            if x < 0.42:
                self.persona()
            elif x < 0.80 or not u.casa:
                d = r.choice(self.sitios[:3] if r.random() < 0.7 else self.sitios)
                if u.casa and os.path.normcase(d) == os.path.normcase(u.casa):
                    continue
                self.instala(d)
            elif x < 0.90:
                corte = r.randint(1, 60) if r.random() < 0.35 else None
                que = r.choice(["corte", "corte", "antivirus", "sin disco"])
                contesta = self.r2.choice([None, True, False])
                entre = self.mientras if contesta is not None and self.r3.random() < 0.5 else None
                self.programa(("abrir(%s %s)" % (corte, que) if corte else "abrir") + ("" if contesta is None else " «Traerlo»" if contesta else " «Quitarlo»"),
                              lambda: u.abrir(corte, contesta, entre, que=que, disco=r.choice(["disco_d", "disco_e"]), veces=9), "abrir0" if contesta is False else "abrir")
            else:
                traer, corte = r.random() < 0.6, r.randint(1, 160) if r.random() < 0.45 else None
                que = r.choice(["corte", "corte", "antivirus", "sin disco", "lleno"])
                self.pedidas = [x.lower().replace(" (a medias)", "") for x in u.faltan()[2]]
                self.programa("liberar%d%s" % (traer, "(%s %s)" % (corte, que) if corte else ""),
                              lambda: u.liberar(traer, corte, que=que, disco=r.choice(["disco_d", "disco_e"]), veces=r.choice([1, 9, 40])), "liberar%d" % traer)
            if self.raro:
                return
        # y al final termina bien: instala, abre y libera
        d = u.casa if u.casa and not self.a_medias else r.choice([x for x in self.sitios[:3] if x != u.casa])
        if not u.casa or self.a_medias:
            q = self.instala(d, True)
            if q[0] != "ok":
                self.raro.append("al final no instala: %s" % (q,))
                return
        fin = self.r3.random() < 0.5                       # (media historia con la pregunta por lo que quedó en otra carpeta; la otra media, la ventana de la 1.9.147, que no la hace)

        def abre():
            return u.abrir(contesta=True if fin else None)
        for nombre, f, op in (("FIN abrir", abre, "abrir"), ("FIN abrir", abre, "abrir"), ("FIN liberar1", lambda: u.liberar(True), "liberar1"), ("FIN abrir", abre, "abrir"),
                              ("FIN liberar1", lambda: u.liberar(True), "liberar1")):
            ya = nombre == "FIN abrir" and self.hist[-1].startswith("FIN abrir")
            self.programa(nombre, f, op)
            if ya and u.preguntado:
                self.raro.append("%s: VUELVE A PREGUNTAR por %s" % (nombre, u.preguntado[:3]))
        en_casa, todo = toks(d), self.vio                  # regla 3: lo que no está en la casa aunque existe en otro sitio
        for t in set(todo) - set(en_casa):
            if all(x.startswith("papelera\\") for x in todo[t]) and t in self.dichas:
                continue
            if t not in self.borrado | self.retocado and not self.legitimo(t, todo[t], "mudar"):
                self.raro.append("al final, FUERA de la casa: %s en %s" % (t, [x[-120:] for x in todo[t]][:3]))
        for t in self.confiado - self.retocado - set(todo):
            self.raro.append("CONFIADO perdido: %s" % t)


def historias(ini, cuantas, contar=False, dejadas=False):
    malas, t0, preguntas = collections.Counter(), time.time(), 0
    for s in range(ini, ini + cuantas):
        c = Caso(s)
        try:
            c.corre(c.r.randint(4, 14), dejadas)
        except Exception as ex:                            # noqa: BLE001
            Reloj.activo = False
            c.raro.append("BANCO %r %s" % (ex, traceback.format_exc()[-900:]))
        preguntas += c.preguntadas
        if c.raro or contar:
            print("== semilla %s%d: %s" % ("dejada " if dejadas else "", s, " > ".join(c.hist)))
            for x in c.raro[:5]:
                print("     ", x)
            sys.stdout.flush()
        if c.raro:
            malas[re.sub(r"[\dn]+", "#", c.raro[0].split(":", 1)[-1])[:60]] += 1
        limpiar(c.z)
    print("%d historias%s desde %d en %.0f s · malas: %s" % (cuantas, " dejadas (con %d preguntas)" % preguntas if dejadas else "", ini, time.time() - t0, dict(malas) or "ninguna"), flush=True)
    return sum(malas.values())


# ---------------------------------------------------------------- todas las idas y vueltas, sin cortes y sin liberar hasta el final
def ida(ruta, pieza_en):
    z = zona("ida")
    u = basico(z)
    sitio = {"A": os.path.join(z, "aqui", "TrailerAutomatico"), "D": u.disco("d"), "E": u.disco("e")}

    def vivo(casa):
        return {t for t, v in toks(casa).items() if [k for k in v if not k.startswith(("Lo de antes", ".mudanza"))]}
    if pieza_en is not None:
        limpiar(u.usb)
    mal, ultimo = [], None
    for i, s in enumerate(ruta):
        antes = vivo(u.casa) if u.casa else set(toks(u.yo))
        r = u.instalar(sitio[s])
        if r[0] != "ok":
            return ["%d.ª (%s): %s" % (i + 1, s, str(r)[:160])]
        falta = sorted(antes - vivo(u.casa))
        if falta:
            mal.append("%d.ª parada (%s): NO se ve %s" % (i + 1, s, " ".join(x[4:] for x in falta)))
        cfg = re.findall(r"TOK-\w+", lista(u.casa).get("Datos\\config.json", b"").decode())
        if i and cfg != [ultimo]:
            mal.append("%d.ª parada (%s): usa la configuración %s y la última era %s" % (i + 1, s, cfg or "VACÍA", ultimo))
        t, ultimo, c = time.time() + 100 * (i + 1), "TOK-config_%d" % (i + 1), u.casa      # trabaja un poco
        poner(os.path.join(c, "Datos", "config.json"), json.dumps({"tok": ultimo}), t)
        poner(os.path.join(c, "Datos", "plantillas_eventos", "EV%d" % i, "T.drp"), "TOK-drp_%d" % i, t)
        poner(os.path.join(c, "EVENTOS TERMINADOS", "EVENTO TERMINADO - EV%d" % i, "V.mp4"), "TOK-video_%d" % i, t)
        if pieza_en == i:
            poner(os.path.join(c, "Material copiado", "tarjeta %d" % i, "C.MP4"), "TOK-usb_%d" % i, 1_700_000_000 + i)
        if mal:
            break
    if not mal:
        antes = vivo(u.casa)
        u.abrir(), u.abrir()
        f = u.faltan()
        if f[2]:
            mal.append("pregunta por cosas que nadie borró: %s" % f[2][:3])
        r = u.liberar(True)
        falta = sorted(antes - vivo(u.casa))
        if falta:
            mal.append("LIBERAR pierde %s" % " ".join(x[4:] for x in falta))
        if r[0] != "ok" or r[1][1]:
            mal.append("liberar: %s" % str(r)[:200])
    limpiar(z)
    return mal


def idas(largos=(3, 4)):
    n, malas = 0, 0
    for k in largos:
        for ruta in itertools.product("ADE", repeat=k):
            if any(a == b for a, b in zip(ruta, ruta[1:])) or "E" in ruta and "D" not in ruta[:ruta.index("E")]:
                continue                                   # (E = otro disco igual que D: basta con el primero D)
            for pieza in (None, k - 2):
                m = ida(ruta, pieza)
                n += 1
                if m:
                    malas += 1
                    print("   MAL  %s%s: %s" % (" -> ".join(ruta), "" if pieza is None else " (primera USB en la %d.ª)" % (pieza + 1), " | ".join(m)), flush=True)
    print("%d idas y vueltas · malas: %d" % (n, malas), flush=True)
    return malas


# ---------------------------------------------------------------- los casos sueltos: cada uno, una pérdida que hubo
MAL = []


def ver(si, que, detalle=""):
    print("   %s %s%s" % ("bien" if si else "MAL ", que, "" if si else "   <- %s" % (detalle,)), flush=True)
    if not si:
        MAL.append(que)


FIJOS = {"TOK-" + x for x in "config estado analisis trabajo drp licencia toma1 toma2 final".split()}


def _corta_al_poner():
    def cae(*_a, **_k):
        raise Corte()
    antes, mudanza._juntar = mudanza._juntar, cae
    return antes


def caso_mayusculas():
    """Cancelada, y antes de seguir una carpeta (o un archivo) solo cambia en mayúsculas: atascaba la mudanza para siempre."""
    for que, de, a in (("una carpeta", lambda u: os.path.join(u.usb, "tarjeta 1"), "TARJETA 1"), ("un archivo", lambda u: os.path.join(u.usb, "tarjeta 1", "C0001.MP4"), "c0001.mp4"),
                       ("un evento", lambda u: os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA"), "EVENTO TERMINADO - Boda Ana"),
                       ("una de Datos", lambda u: os.path.join(u.datos, "plantillas_eventos", "BODA ANA"), "Boda Ana")):
        z = zona("mayusculas")
        u = basico(z)
        d, antes = u.disco("d"), _corta_al_poner()
        u.instalar(d)
        mudanza._juntar = antes
        REAL["rename"](de(u), os.path.join(os.path.dirname(de(u)), a))
        r = u.instalar(d)
        ver(r[0] == "ok" and not FIJOS - set(toks(d)), que, (r, FIJOS - set(toks(d))))
        u.abrir()
        r = u.liberar()
        ver(r[0] == "ok" and not r[1][1] and not FIJOS - set(toks(d)), "   y liberar", (r, FIJOS - set(toks(d))))
        limpiar(z)


def caso_sin_registrar():
    """La mudanza terminó y la instalación no llegó a registrarse: se sigue trabajando con el programa de antes y otro día se instala en la misma carpeta."""
    z = zona("sin registrar")
    u = basico(z)
    d, t = u.disco("d"), time.time() + 5
    u.instalar(d, registrar=False)
    for p, x in ((os.path.join(u.datos, "config.json"), "config_HOY"), (os.path.join(u.datos, "analisis", "estado_programa.json"), "estado_HOY"), (os.path.join(u.datos, "analisis", "luz.json"), "luz")):
        poner(p, json.dumps({"tok": "TOK-" + x}), t)
    poner(os.path.join(u.esc, "EVENTO TERMINADO - XV LUZ", "VIDEO TERMINADO", "XV.mp4"), "TOK-evento_nuevo", t)
    poner(os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "3 MIN.mp4"), "TOK-video_nuevo", t)
    r = u.instalar(d)
    hay = lista(d)
    ver(r[0] == "ok" and b"config_HOY" in hay["Datos\\config.json"] and b"estado_HOY" in hay["Datos\\analisis\\estado_programa.json"], "la casa usa lo de hoy", r)
    ver({"TOK-luz", "TOK-evento_nuevo", "TOK-video_nuevo"} <= set(toks(d)), "y lo nuevo llegó")
    u.abrir()
    r = u.liberar()
    ver(r[0] == "ok" and not r[1][1] and b"config_HOY" in lista(d)["Datos\\config.json"] and not (FIJOS - {"TOK-config", "TOK-estado"}) - set(toks(d)), "liberado, igual", r)
    limpiar(z)


def caso_borro_datos():
    """Cancela con todo copiado, borra de C: datos que cree pasados y otro día instala (ahí mismo, o en otra carpeta): «Liberar» no quita lo único que quedaba."""
    for donde in ("otra carpeta", "la misma"):
        for borra in ("todo, y el programa hizo otros", "una carpeta"):
            z = zona("borro datos")
            u = basico(z)
            d, antes = u.disco("d"), _corta_al_poner()
            u.instalar(d)
            mudanza._juntar = antes
            if borra == "una carpeta":
                limpiar(os.path.join(u.datos, "plantillas_eventos")), limpiar(os.path.join(u.datos, "trabajo"))
            else:
                limpiar(u.datos)
                poner(os.path.join(u.datos, "config.json"), json.dumps({"tok": "TOK-config2"}), time.time())
            e = u.disco("e") if donde == "otra carpeta" else d
            r = u.instalar(e)
            u.abrir()
            pide, hace = u.faltan()[2], u.liberar(True)
            quedan = FIJOS - set(toks(e)) - ({"TOK-config"} if borra != "una carpeta" else set())
            ver(r[0] == "ok" and hace[0] == "ok" and not hace[1][1] and not quedan, "%s: borró %s" % (donde, borra), (r[0], hace, quedan))
            ver(any("TRAILER.drp" in x for x in pide), "   y se le pregunta por ello", pide)
            limpiar(z)


def caso_no_se_lee():
    """Al liberar, el original de C: no se deja leer (un sector dañado): la copia buena de la casa se queda con su nombre."""
    for que, malo in (("una toma", "C0001.MP4"), ("un .drp", "TRAILER.drp")):
        z = zona("no se lee")
        u = basico(z)
        d = u.disco("d")
        u.instalar(d), u.abrir()
        a0, o0 = mudanza._abrir, mudanza.open

        def roto(p):
            if malo in str(p) and ".viejo" in str(p):
                raise OSError(23, "Error de datos (comprobación de redundancia cíclica)")
        mudanza._abrir = lambda p: (roto(p), a0(p))[1]
        mudanza.open = lambda p, *a, **k: (roto(p), o0(p, *a, **k))[1]
        antes = [k for k in lista(d) if malo in k]
        u.liberar(), u.liberar()
        ver([k for k in lista(d) if malo[:-4] in k] == antes, que, [k for k in lista(d) if malo[:-4] in k])
        mudanza._abrir, mudanza.open = a0, o0
        limpiar(z)


def caso_enlace_por_evento():
    """Volver a una carpeta donde un «Liberar» dejó un enlace por cada evento: los eventos vuelven de verdad, no se quedan en el otro disco."""
    z = zona("enlaces")
    u = basico(z)
    a, d = os.path.join(z, "aqui", "TrailerAutomatico"), u.disco("d")
    u.instalar(a, registrar=False, marca=False), u.instalar(d), u.abrir(), u.liberar()
    r = u.instalar(a)
    u.abrir()
    r2 = u.liberar()
    ver(r[0] == "ok" and r2[0] == "ok" and not r2[1][1], "vuelve y libera", (r, r2))
    limpiar(os.path.join(z, "disco_d"))
    ver(not FIJOS - set(toks(a)), "sin el otro disco no falta nada", FIJOS - set(toks(a)))
    limpiar(z)


def caso_se_desconecta():
    """El disco de lo de antes se desconecta mientras se libera, cuando ya estaba apartado: al conectarlo se termina, con lo que se puso ahí después."""
    z = zona("desconecta")
    u = basico(z)
    a, b = u.disco("d"), u.disco("e")
    u.instalar(a), u.abrir(), u.liberar(), u.instalar(b), u.abrir()
    poner(os.path.join(a, "Material copiado", "tarjeta 9", "HOY.MP4"), "TOK-puesta_despues", 1_700_009_999)
    n = 0
    for en in range(3, 60, 4):
        r = u.liberar(corte=en, que="sin disco", disco="disco_d")
        n += bool(r[1] and r[1][1])
        u.abrir()
    r = u.liberar()
    ver(r[0] == "ok" and not r[1][1] and n > 3 and "TOK-puesta_despues" in toks(b), "se desconectó %d veces, y al final pasa todo" % n, (r, toks(z).get("TOK-puesta_despues")))
    ver(not (FIJOS - set(toks(b))) and not lista(os.path.join(z, "disco_d")), "y en el otro no queda nada", sorted(lista(os.path.join(z, "disco_d")))[:5])
    limpiar(z)


def caso_ida_y_vuelta_cortada():
    """A -> D: -> vuelta a A con un corte en los últimos segundos (o que termina sin registrarse) -> otra vez a A -> «Liberar»."""
    for que in ("corte", "sin registrar"):
        z = zona("vuelta")
        u = basico(z)
        a, d = os.path.join(z, "aqui", "TrailerAutomatico"), u.disco("d")
        u.instalar(a), u.instalar(d), u.abrir()
        if que == "corte":
            ap = mudanza._apuntar

            def corta(**k):
                if k.get("en_curso") is False:
                    raise Corte()
                return ap(**k)
            mudanza._apuntar = corta
            u.instalar(a)
            mudanza._apuntar = ap
        else:
            limpiar(os.path.join(d, "Material copiado"))
            u.instalar(a, registrar=False)
            poner(os.path.join(d, "Material copiado", "tarjeta 5", "C0055.MP4"), "TOK-usb_nueva", 1_700_005_000)
        r = u.instalar(a)
        hay = {t for t, v in toks(a).items() if any(k.startswith("Datos") for k in v)}
        ver(r[0] == "ok" and not {x for x in FIJOS if "toma" not in x and "final" not in x} - hay, "%s: Datos no se queda vacío" % que, (r, hay))
        u.abrir()
        u.liberar(True)
        ver(not FIJOS - set(toks(z)), "   liberado, no falta nada", FIJOS - set(toks(z)))
        limpiar(z)


def caso_cambio_cortado_y_otro_disco():
    """Vive en D:, se cambia a otra carpeta del MISMO disco y se corta en cualquier operación; luego elige otro disco: todo aparece en él."""
    mal, cortes = [], 0
    for k in range(1, 60):
        z = zona("cambio")
        u = basico(z)
        d, o, e = u.disco("d"), u.disco("d", "Otra\\TrailerAutomatico"), u.disco("e")
        u.instalar(d), u.abrir(), u.liberar()
        r1 = u.instalar(o, corte=k)
        if r1[0] == "corte":
            cortes += 1
            r = u.instalar(e)
            falta = FIJOS - {t for t, v in toks(e).items() if [x for x in v if not x.startswith(("Lo de antes", ".mudanza"))]}
            if r[0] != "ok" or falta:
                mal.append((k, r, sorted(falta)))
        limpiar(z)
    ver(cortes > 25 and not mal, "%d cortes distintos" % cortes, mal[:3])


def caso_apuntes_de_entonces():
    """Una casa que se dejó conserva apuntes de ENTONCES («esa carpeta ya se miró, solo falta borrarla»): al volver no se les hace caso."""
    z = zona("apuntes")
    u = basico(z)
    d, e = u.disco("d"), u.disco("e")
    u.instalar(d), u.instalar(e)
    otra = u.datos + ".viejo"
    poner(os.path.join(otra, "analisis", "hoy.json"), json.dumps({"tok": "TOK-aparte_hoy"}), time.time())      # hoy, ahí hay otra cosa sin mirar
    for casa, que in ((d, ""), (e, os.path.join(e, "Datos"))):
        x = u.apuntado(casa)
        poner(os.path.join(casa, "Datos", "mudanza.json"), json.dumps(dict(x, restos={otra: que})))
    r = u.instalar(d)
    u.abrir()
    ver(r[0] == "ok" and "TOK-aparte_hoy" in toks(d), "lo que hoy guarda esa carpeta pasa a la casa", (r, toks(z).get("TOK-aparte_hoy")))
    limpiar(z)


def caso_formateado():
    """Windows recién formateado: en C: hay unos datos nuevos y en D: la casa de siempre. Al instalar en D: manda lo de la casa."""
    z = zona("formateado")
    u = basico(z)
    d = u.disco("d")
    u.instalar(d), u.abrir()
    poner(os.path.join(d, "Datos", "config.json"), json.dumps({"tok": "TOK-config_de_siempre"}), time.time() - 5000)
    limpiar(u.yo)
    os.makedirs(u.esc)
    u.casa = None
    poner(os.path.join(u.datos, "config.json"), json.dumps({"tok": "TOK-config_recien"}), time.time())
    poner(os.path.join(u.datos, "analisis", "nueva.json"), json.dumps({"tok": "TOK-nueva"}), time.time())
    r = u.instalar(d)
    ver(r[0] == "ok" and b"config_de_siempre" in lista(d)["Datos\\config.json"], "los ajustes de siempre", (r, lista(d)["Datos\\config.json"][:80]))
    ver({"TOK-nueva", "TOK-config_recien"} <= set(toks(d)) and not (FIJOS - {"TOK-config"}) - set(toks(d)), "y lo nuevo también está", FIJOS - set(toks(d)))
    limpiar(z)


def caso_red():
    """Si a Datos le falta mucho de lo que llegó (algo fue mal), «Liberar» lo devuelve en vez de darlo por quitado por el programa."""
    for traer in (True, False):
        z = zona("red")
        u = basico(z)
        for i in range(60):
            poner(os.path.join(u.datos, "analisis", "a%d.json" % i), json.dumps({"tok": "TOK-a%d" % i}), 1_700_000_000 + i * 9)
        d = u.disco("d")
        u.instalar(d), u.abrir()
        limpiar(os.path.join(d, "Datos", "analisis"))
        r = u.liberar(traer)
        ver(r[0] == "ok" and len([t for t in toks(d) if re.match(r"TOK-a\d+$", t)]) == 60 and "TOK-estado" in toks(d), "«%s»" % ("Traerlo" if traer else "Quitarlo"), (r, len(toks(d))))
        limpiar(z)


def caso_dos_versiones():
    """D: -> E: -> otra, sin liberar; un video rehecho en E: y borrado en la última: «Traerlo» devuelve la última versión, no la de D:."""
    for atras in (False, True):
        z = zona("versiones")
        u = basico(z)
        a, d, e = u.disco("d"), u.disco("e"), os.path.join(z, "aqui", "TrailerAutomatico")
        u.instalar(a), u.instalar(d)
        v = os.path.join("EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "FINAL.mp4")
        poner(os.path.join(d, v), "TOK-final_rehecho", time.time() - (400_000 if atras else 0))
        u.instalar(e)
        u.abrir()
        REAL["remove"](L(os.path.join(e, v)))
        r = u.liberar(True)
        ver(r[0] == "ok" and not r[1][1] and lista(e).get(v) == b"TOK-final_rehecho", "con el reloj %s" % ("hacia atrás" if atras else "bien"), (r, toks(z).get("TOK-final_rehecho")))
        limpiar(z)


def caso_sin_disco():
    """El disco de la casa de antes no está (o se suelta al empezar): para y lo dice. «No había nada de antes» dejaba el programa instalado y vacío."""
    for en in (0, 1, 2, 5, 12):
        z = zona("sin disco")
        u = basico(z)
        d, e = u.disco("d"), u.disco("e")
        u.instalar(d), u.abrir()
        r = u.instalar(e, corte=en, que="sin disco", disco="disco_d")
        ver(r[0] in ("nocabe", "error"), "se suelta en la operación %d" % en, r)
        r = u.instalar(e)
        ver(r[0] == "ok" and not FIJOS - set(toks(e)), "   y con él conectado, pasa todo", (r, FIJOS - set(toks(e))))
        limpiar(z)


def caso_de_otra_pc():
    """Una casa con vida propia (un disco de otra computadora) donde se instaló y se fue la luz antes de registrar: al elegir después otra carpeta, de ahí no
    se quita nada."""
    z = zona("otra pc")
    otro = basico(z, "Otra", "_otra")
    u = basico(z)
    d, e = u.disco("d"), u.disco("e")
    otro.instalar(d), otro.abrir(), otro.liberar()
    antes = lista(d)
    u.instalar(d, registrar=False)
    r = u.instalar(e)
    u.abrir(), u.abrir()
    ahora = lista(d)
    faltan = [k for k, v in antes.items() if k not in ahora and "mudanza" not in k and "registro" not in k]
    ver(r[0] == "ok" and not faltan, "la otra computadora sigue teniendo lo suyo", (r, faltan[:4]))
    ver(not FIJOS - set(toks(e)), "y la de ahora, lo suyo", FIJOS - set(toks(e)))
    limpiar(z)


def en_su_sitio(casa, fichas=None):
    """Las que NO se ven en su carpeta de esa casa (en «Lo de antes», en .mudanza o con «(de antes)» en el nombre no cuentan)."""
    hay = {t for t, v in toks(casa).items() if [x for x in v if not x.startswith(("Lo de antes", ".mudanza")) and "(de antes" not in x]}
    return sorted((fichas or FIJOS) - hay)


def caso_una_y_otra_y_la_primera():
    """Se empieza en una carpeta del mismo disco, se corta; se empieza en otra, se corta; y se vuelve a la primera (o a un tercer disco): ahí solo había enlaces."""
    mal, cortes = [], 0
    for k in range(20, 110, 6):
        for fin in ("la primera", "otro disco"):
            z = zona("tres")
            u = basico(z)
            a, b = os.path.join(z, "aqui", "TrailerAutomatico"), os.path.join(z, "aqui2", "TrailerAutomatico")
            r1, r2 = u.instalar(a, corte=k)[0], u.instalar(b, corte=k + 9)[0]
            c = a if fin == "la primera" else u.disco("d")
            r = u.instalar(c)
            cortes += r1 == r2 == "corte"
            falta = en_su_sitio(c) if r[0] == "ok" else r
            u.abrir(), u.liberar()
            if falta or en_su_sitio(c):
                mal.append((k, fin, r1, r2, falta, en_su_sitio(c)))
            limpiar(z)
    ver(cortes > 12 and not mal, "%d veces, cortando cada vez en otro punto" % cortes, mal[:3])


def caso_estrena_otra_en_pleno_corte():
    """Se corta en el instante en que la carpeta de datos no está en su sitio ni hay enlace: el programa de antes estrena otra, y se trabaja en ella."""
    for vez, que in ((1, "al sacarla"), (2, "ya puesta en la casa")):
        for fin in ("la misma", "otro disco"):
            z = zona("estrena")
            u = basico(z)
            a, n, e0 = os.path.join(z, "aqui", "TrailerAutomatico"), [0], mudanza.enlazar

            def enlaza(desde, hacia):
                n[0] += desde == u.datos
                if n[0] == vez and desde == u.datos:
                    raise Corte()
                return e0(desde, hacia)
            mudanza.enlazar = enlaza
            r1 = u.instalar(a)[0]
            mudanza.enlazar = e0
            natural = r1 == "corte" and not REAL["lexists"](u.datos)
            t = time.time() + 9
            poner(os.path.join(u.datos, "config.json"), json.dumps({"tok": "TOK-config_estrenada"}), t)
            poner(os.path.join(u.datos, "analisis", "nuevo.json"), json.dumps({"tok": "TOK-nuevo"}), t)
            c = a if fin == "la misma" else u.disco("d")
            r = u.instalar(c)
            falta = en_su_sitio(c, FIJOS - {"TOK-config"} | {"TOK-config_estrenada", "TOK-nuevo"})
            ver(natural and r[0] == "ok" and not falta and "TOK-config" in toks(c), "%s, y se instala en %s: se juntan las dos, y manda la de ahora" % (que, fin), (natural, r, falta))
            limpiar(z)


def caso_lo_vivo_no_sobra():
    """Se pasa a otra carpeta del mismo disco y se corta; se instala en otro disco sin registrar; y se vuelve a la segunda: lo que se usa hoy ya está ahí, y no
    es «Lo de antes»."""
    mal, n = [], 0
    for k in range(20, 90, 4):
        for que in ("corte", "antivirus"):
            z = zona("vivo")
            u = basico(z)
            o, d, a = u.disco("d", "Otra\\TrailerAutomatico"), u.disco("d"), os.path.join(z, "aqui", "TrailerAutomatico")
            u.instalar(o)
            n += u.instalar(d, corte=k, que=que, veces=60)[0] != "ok"
            u.instalar(a, registrar=False)
            r = u.instalar(d)
            falta = en_su_sitio(d) if r[0] == "ok" else r
            u.abrir(), u.liberar()
            if falta or en_su_sitio(d):
                mal.append((k, que, falta, en_su_sitio(d)))
            limpiar(z)
    ver(n > 12 and not mal, "%d cortes" % n, mal[:3])


def caso_sin_registrar_y_borra():
    """Llega todo a una carpeta, pero la instalación no se registra. La persona borra de C: un evento y sus datos creyéndolos pasados, y luego instala en otra."""
    for por_medio in (False, True):
        z = zona("borra")
        u = basico(z)
        e, a, d = u.disco("e"), os.path.join(z, "aqui", "TrailerAutomatico"), u.disco("d")
        u.instalar(e, registrar=False, marca=False)
        limpiar(os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA")), limpiar(os.path.join(u.datos, "plantillas_eventos")), limpiar(os.path.join(u.datos, "trabajo"))
        if por_medio:
            u.instalar(a, registrar=False)                 # (y otra, tampoco registrada, por medio)
        r = u.instalar(d)
        u.abrir()
        pide, r2 = u.faltan()[2], u.liberar(True)
        ver(r[0] == r2[0] == "ok" and not en_su_sitio(d), "%sal liberar vuelve todo" % ("con otra carpeta por medio, " if por_medio else ""), (r, r2, en_su_sitio(d)))
        ver(any("TRAILER.drp" in x for x in pide), "   y se le preguntó por sus datos (el evento entero vuelve sin preguntar)", pide)
        limpiar(z)


def caso_otra_con_el_mismo_nombre():
    """Queda apuntado «esta ya se miró, solo falta borrarla» y luego, en ese mismo sitio, hay OTRA (dos discos que se turnan la letra): esa no se toca."""
    z = zona("misma letra")
    u = basico(z)
    d = u.disco("d")
    u.instalar(d), u.abrir()
    u.liberar(corte=None)
    x = u.datos + ".viejo"
    os.makedirs(x)
    u.entorno(d)
    mudanza._resto(x, mudanza._cual(x))
    limpiar(x)
    poner(os.path.join(z, "relleno", "x.txt"), "x")        # (que Windows no le dé el mismo número a la siguiente)
    poner(os.path.join(x, "de otro.txt"), "TOK-de_otro")
    u.abrir(), u.liberar()
    ver("TOK-de_otro" in toks(z), "lo de la otra sigue ahí", list(toks(z)))
    limpiar(z)


def caso_estrena_otra_al_cambiar_el_enlace():
    """Se corta en el instante de cambiar un enlace de sitio, el programa de antes estrena una carpeta ahí, y se instala en otro disco: no se queda nada atrás."""
    for que in ("datos", "licencia", "evento"):
        for fin in ("D", "la misma"):
            z = zona("estrena enlace")
            u = basico(z)
            a, d, e = os.path.join(z, "aqui", "TrailerAutomatico"), u.disco("d"), u.disco("e")
            u.instalar(a, registrar=False)
            ev = os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA")
            p = {"datos": u.datos, "licencia": u.lic, "evento": ev}[que]
            e0 = mudanza.enlazar

            def corta(desde, hacia):
                if desde == p:
                    raise Corte()
                return e0(desde, hacia)
            mudanza.enlazar = corta
            r1 = u.instalar(e)[0]
            mudanza.enlazar = e0
            natural = r1 == "corte" and not REAL["lexists"](p)
            nuevo, ficha = {"datos": (os.path.join(p, "config.json"), "TOK-config_2"), "licencia": (os.path.join(p, "otro.dat"), "TOK-otro"),
                            "evento": (os.path.join(p, "VIDEO TERMINADO", "FINAL.mp4"), "TOK-final_2")}[que]
            poner(nuevo, ficha, time.time() + 9)
            c = d if fin == "D" else a
            r = u.instalar(c)
            falta = en_su_sitio(c, FIJOS - {ficha[:-2]} | {ficha})
            ver(natural and r[0] == "ok" and not falta, "%s, y a %s" % (que, fin), (natural, r, falta, toks(z).get(ficha)))
            limpiar(z)


def caso_vuelve_a_un_intento_pendiente():
    """Se corta hacia E:, se instala en D:, y lo que quedó en E: no se dejó recoger (algo lo tenía abierto): espera «Liberar». Luego se elige E:: todo en su sitio."""
    mal, n = [], 0
    for k in range(16, 110, 9):
        for por_medio in (False, True):
            z = zona("pendiente")
            u = basico(z)
            d, o, e = u.disco("d"), u.disco("d", "Otra\\TrailerAutomatico"), u.disco("e")
            cortada = u.instalar(e, corte=k)[0] == "corte"
            u.instalar(d)
            if por_medio:
                u.instalar(o)
            recoger, mudanza._recoger = mudanza._recoger, lambda raiz, _a, _estan, _menos=(): {r: (s, f) for r, s, f in mudanza.recorrer(raiz, (), [])}
            u.abrir()                                      # (nada se dejó quitar)
            mudanza._recoger = recoger
            n += cortada and any(".mudanza" in x[0] for x in u.apuntado().get("quitar") or [])
            r = u.instalar(e)
            falta = en_su_sitio(e)
            u.abrir(), u.liberar(True)
            if r[0] != "ok" or falta or en_su_sitio(e):
                mal.append((k, por_medio, r[0], falta, en_su_sitio(e)))
            limpiar(z)
    ver(n > 5 and not mal, "%d veces" % n, mal[:3])


def caso_se_suelta_la_casa():
    """El disco de la CASA se suelta mientras se libera, y la persona había dicho «Quitarlo» por otra cosa: lo de C: no se quita, porque no se pudo comprobar."""
    mal, cayo = [], 0
    for traer in (False, True):
        for en in range(2, 60, 4):
            z = zona("sin casa")
            u = basico(z)
            d = u.disco("d")
            u.instalar(d), u.abrir()
            REAL["remove"](L(os.path.join(d, "Material copiado", "tarjeta 1", "C0002.MP4")))
            u.liberar(traer, corte=en, que="sin disco", disco="disco_d")
            Reloj.que = "corte"
            en_c, en_d = set(toks(u.yo)), set(toks(d))
            sin_mirar = [x for x in FIJOS - {"TOK-toma2"} if x not in en_c and x not in en_d]
            u.abrir()
            r = u.liberar(traer)
            cayo += 1
            if sin_mirar or r[0] != "ok" or FIJOS - {"TOK-toma2"} - set(toks(d)) or traer and "TOK-toma2" not in toks(d):
                mal.append((traer, en, sin_mirar, r, FIJOS - set(toks(d))))
            limpiar(z)
    # y lo mismo, mirando de cerca: con la casa fuera, _rescatar no puede dar nada por borrado
    z = zona("sin casa 2")
    u = basico(z)
    d = u.disco("d")
    u.instalar(d), u.abrir()
    u.entorno(d)
    x = next(x for x in u.apuntado()["quitar"] if "MATERIAL" in x[0])
    REAL["rename"](d, d + " fuera")
    try:
        mudanza._rescatar(x[0], x[1], {r: v for r, v in ((r, (s, f)) for r, s, f in mudanza.recorrer(x[0], (), []))}, False)
        aviso = False
    except OSError:
        aviso = True
    REAL["rename"](d + " fuera", d)
    ver(not mal and cayo > 20, "%d veces, soltándose en otro punto" % cayo, mal[:2])
    ver(aviso, "sin la casa, no da nada por borrado")
    limpiar(z)


def caso_lo_vivo_repartido():
    """Dos cortes seguidos dejan los datos en una carpeta y los eventos en otra. Se rehace un video en el Escritorio y se instala: manda ese, no una copia vieja."""
    mal, n = [], 0
    for k in range(96, 180, 7):
        for fin in ("la primera", "otro disco"):
            for atras in (False, True):
                z = zona("repartido")
                u = basico(z)
                a, e, d = os.path.join(z, "aqui", "TrailerAutomatico"), u.disco("e"), u.disco("d")
                u.instalar(a, corte=60)
                n += u.instalar(e, corte=k)[0] == "corte"
                p = os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "FINAL.mp4")
                if REAL["isfile"](p):
                    poner(p, "TOK-final_2", time.time() - (400_000 if atras else -30))
                    c = a if fin == "la primera" else d
                    r = u.instalar(c)
                    v = lista(c).get(r"EVENTOS TERMINADOS\EVENTO TERMINADO - BODA ANA\VIDEO TERMINADO\FINAL.mp4")
                    if r[0] != "ok" or v != b"TOK-final_2":
                        mal.append((k, fin, atras, r, v))
                limpiar(z)
    ver(n > 20 and not mal, "%d veces, cortando la segunda en otro punto" % n, mal[:3])


def caso_reloj_atrasado_y_lo_de_antes():
    """Un video rehecho con el reloj atrasado, guardado en «Lo de antes», y el viejo que vuelve de C: con su mismo nombre: «Traerlo» no pierde ninguno."""
    z = zona("reloj")
    u = basico(z)
    d, a = u.disco("d"), os.path.join(z, "aqui", "TrailerAutomatico")
    u.instalar(d), u.abrir()
    v = os.path.join("EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "FINAL.mp4")
    poner(os.path.join(d, v), "TOK-final_2", time.time() - 400_000)
    u.instalar(a), u.abrir()
    limpiar(os.path.join(a, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA"))
    u.instalar(d), u.abrir()
    r = u.liberar(True)
    ver(r[0] == "ok" and {"TOK-final", "TOK-final_2"} <= set(toks(d)), "están los dos", (r, toks(z).get("TOK-final"), toks(z).get("TOK-final_2")))
    limpiar(z)


def caso_cadena():
    """Tres carpetas seguidas sin que ninguna llegue a registrarse, y lo borrado de C: solo está en la primera: la última la encuentra igual."""
    mal = []
    for k in (40, 70, 100, 113, 125):
        z = zona("cadena")
        u = basico(z)
        d, e, a = u.disco("d"), u.disco("e"), os.path.join(z, "aqui", "TrailerAutomatico")
        u.instalar(d, registrar=False)
        limpiar(os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA"))
        r1 = u.instalar(e, corte=k)[0]
        r = u.instalar(a)
        u.abrir(), u.liberar()
        if r[0] != "ok" or en_su_sitio(a):
            mal.append((k, r1, r, en_su_sitio(a)))
        limpiar(z)
    ver(not mal, "cortando la de en medio en cinco puntos", mal[:3])


def caso_sin_eventos_en_medio():
    """D: -> E: -> otra, sin liberar; en E: ya no queda ningún evento, y en la carpeta vieja de D: hay un video puesto después: va a la casa de ahora, no a E:."""
    z = zona("en medio")
    u = basico(z)
    d, e, a = u.disco("d"), u.disco("e"), os.path.join(z, "aqui", "TrailerAutomatico")
    u.instalar(d), u.abrir(), u.instalar(e), u.abrir()
    limpiar(os.path.join(e, "EVENTOS TERMINADOS"))
    poner(os.path.join(d, "EVENTOS TERMINADOS", "suelto.mp4"), "TOK-suelto", 1_650_000_000)
    r = u.instalar(a)
    u.abrir()
    r2 = u.liberar(True)
    ver(r[0] == r2[0] == "ok" and "TOK-suelto" in toks(a) and "TOK-suelto" not in toks(e), "está en la de ahora", (r, r2, toks(z).get("TOK-suelto")))
    limpiar(z)


def caso_recoger_no_sigue_enlaces():
    """Al abrir se recogen las copias comprobadas de una carpeta que quedó a medias. Si ahí hay un enlace a otra que aún espera «Liberar», esa ni se toca; y si se
    corta a la mitad de recoger, otro día se sigue."""
    z = zona("enlaces")
    u = basico(z)
    b, e = u.disco("d"), u.disco("e")
    u.instalar(b, registrar=False), u.instalar(e)          # llegó todo a D: y no se registró; luego, a E:. Lo de C: espera a que la persona diga
    limpiar(os.path.join(b, "Material copiado"))
    REAL["junction"](u.usb, os.path.join(b, "Material copiado"))
    antes = lista(u.usb)
    for k in (30, 45, 60, None):
        u.abrir(k)
    ver(antes and lista(u.usb) == antes, "la que espera, entera", sorted(antes))
    ver(not [t for t in toks(b) if t != "TOK-proxy"], "y la que quedó a medias, recogida aunque se cortara", toks(b))
    limpiar(z)


def caso_nombres_que_confunden():
    """La persona elige una carpeta que se llama como una de las nuestras (D:\\Datos, D:\\Lo de antes…): va, vuelve y libera sin confundirse."""
    for n in ("Datos", "Lo de antes", "EVENTOS TERMINADOS", "Proxies", "aparte"):
        z = zona("nombres")
        u = basico(z)
        d, e = u.disco("d", n + "\\TrailerAutomatico"), u.disco("e", n + "\\TrailerAutomatico")
        u.instalar(d), u.abrir(), u.instalar(e), u.abrir()
        poner(os.path.join(e, "Datos", "config.json"), json.dumps({"tok": "TOK-config_2"}), time.time() + 5)
        r = u.instalar(d)
        u.abrir()
        antes, pide = en_su_sitio(d, FIJOS - {"TOK-config"} | {"TOK-config_2"}), u.faltan()[2]
        r2 = u.liberar(True)
        ver(r[0] == r2[0] == "ok" and not antes and not en_su_sitio(d, FIJOS - {"TOK-config"} | {"TOK-config_2"}) and not pide and not r2[1][1], n, (r, r2, antes, pide))
        ver(sorted(REAL["listdir"](os.path.dirname(d))) == ["TrailerAutomatico"], "   y al lado no aparece nada", REAL["listdir"](os.path.dirname(d)))
        limpiar(z)


def caso_suelto_entre_los_eventos():
    """Un video suelto en «EVENTOS TERMINADOS», fuera de cualquier evento: se cancela, se borra de su sitio, se vuelve… y nunca se queda atrás."""
    z = zona("suelto")
    u = basico(z)
    d, e = u.disco("d"), u.disco("e")
    u.instalar(d), u.abrir()
    poner(os.path.join(d, "EVENTOS TERMINADOS", "suelto.mp4"), "TOK-suelto", 1_650_000_000)
    antes = _corta_al_poner()
    u.instalar(e)
    mudanza._juntar = antes
    REAL["remove"](os.path.join(d, "EVENTOS TERMINADOS", "suelto.mp4"))
    r = u.instalar(os.path.join(z, "aqui", "TrailerAutomatico"))
    u.abrir(), u.liberar(True)
    ver(r[0] == "ok" and "TOK-suelto" in toks(u.casa), "cancelada y borrado, está en la de ahora", (r, toks(z).get("TOK-suelto")))
    poner(os.path.join(u.casa, "EVENTOS TERMINADOS", "otro.mp4"), "TOK-otro", 1_650_000_900)
    u.instalar(d), u.abrir()
    REAL["remove"](os.path.join(d, "EVENTOS TERMINADOS", "otro.mp4"))
    r = u.instalar(os.path.join(z, "aqui", "TrailerAutomatico"))
    u.abrir()
    pide = u.faltan()[2]
    u.liberar(True)
    ver(r[0] == "ok" and any("otro.mp4" in x for x in pide) and "TOK-otro" in toks(u.casa), "borrado en la otra y de vuelta: se pregunta, y vuelve", (r, pide, toks(z).get("TOK-otro")))
    limpiar(z)


def caso_sin_estrenar():
    """Todo llegó a D: sin registrarse, se siguió con el programa de antes (y hasta se borró una carpeta de datos), se instaló en E: y luego se vuelve a D:, que
    nunca se abrió: manda lo de E:, no las copias viejas de D:."""
    z = zona("sin estrenar")
    u = basico(z)
    d, e, t = u.disco("d"), u.disco("e"), time.time()
    u.instalar(d, registrar=False)
    limpiar(os.path.join(u.datos, "analisis"))
    poner(os.path.join(u.datos, "config.json"), json.dumps({"tok": "TOK-config_2"}), t + 5)
    poner(os.path.join(u.datos, "analisis", "estado_programa.json"), json.dumps({"tok": "TOK-estado_2"}), t + 5)
    poner(os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "FINAL.mp4"), "TOK-final_2", t + 5)
    u.instalar(e), u.abrir()
    for k in (60, 90, None):
        r = u.instalar(d, corte=k)
    hay = lista(d)
    usa = [hay.get(x) or b"no esta" for x in (r"Datos\config.json", r"Datos\analisis\estado_programa.json", r"EVENTOS TERMINADOS\EVENTO TERMINADO - BODA ANA\VIDEO TERMINADO\FINAL.mp4")]
    ver(r[0] == "ok" and all(re.search(rb"TOK-\w+_2", x) for x in usa), "ajustes, eventos y videos, los últimos", (r, usa))
    limpiar(z)


def _a_medias_y_borra(z, que=("evento", "tomas")):
    """Se corta hacia E: con todo ya copiado, la persona borra de C: lo que cree pasado, y se instala en D:. (usuario, casa, carpeta abandonada)"""
    u = basico(z)
    e, d, antes = u.disco("e"), u.disco("d"), _corta_al_poner()
    u.instalar(e)
    mudanza._juntar = antes
    if "evento" in que:
        limpiar(os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA"))
    if "tomas" in que:
        limpiar(u.usb)
    u.instalar(d)
    return u, d, e


def caso_quedo_atras():
    """Lo que quedó en la carpeta que se dejó: al abrir se pregunta UNA vez, y la respuesta lo resuelve; allí no queda nada."""
    for traer in (True, False):
        z = zona("atras")
        u, d, e = _a_medias_y_borra(z)
        u.abrir(contesta=traer)
        suyas = {"TOK-toma1", "TOK-toma2", "TOK-final"}
        ver(sorted(os.path.basename(x) for x in u.preguntado) == ["C0001.MP4", "C0002.MP4", "FINAL.mp4"], "pregunta por esos tres, y por nada más", u.preguntado)
        ver(not en_su_sitio(d) if traer else en_la_papelera(z, suyas) and not en_su_sitio(d, FIJOS - suyas), "«Traerlo»" if traer else "«Quitarlo»: a la Papelera", (en_su_sitio(d), {t: toks(z).get(t) for t in suyas}))
        ver(not lista(e) and not REAL["isdir"](e), "la carpeta que se dejó ya no está", sorted(lista(e))[:4])
        u.abrir(contesta=traer)
        ver(not u.preguntado and not any(mudanza._de_atras(x) for x in u.apuntado().get("quitar") or []), "y no se vuelve a preguntar", u.preguntado)
        r = u.liberar(True)
        ver(r[0] == "ok" and not r[1][1] and not en_su_sitio(d, FIJOS if traer else FIJOS - suyas), "   lo de C:, aparte, se libera igual", r)
        limpiar(z)


def caso_quitarlo_solo_lo_dicho():
    """«Quitarlo» se lleva lo que se nombró y nada más: lo que llegó a esa carpeta, cambió, o se borró de la casa con la pregunta en pantalla, pasa a la casa."""
    for preguntando in (True, False):
        z = zona("dicho")
        u, d, e = _a_medias_y_borra(z)
        u.entorno(u.casa)
        mudanza.terminar_pendiente(lambda _t: None)
        alla = next(x[0] for x in u.apuntado()["quitar"] if x[1].endswith("Material copiado") and mudanza._de_atras(x))
        for donde in (alla, os.path.join(d, "Material copiado")):
            poner(os.path.join(donde, "repetida.mp4"), "TOK-repetida", 1_650_000_000)      # (igual en los dos sitios: no se pregunta)
        q = mudanza.quedo_atras()
        ver(q and q[0] == len(q[3]) == 3 and not any("repetida" in x for x in q[3]), "pregunta por los tres" if preguntando else "sin haber preguntado", q)
        poner(os.path.join(alla, "recién copiado.mp4"), "TOK-recien")
        poner(os.path.join(alla, "tarjeta 1", "C0001.MP4"), "TOK-cambiada")
        REAL["remove"](L(os.path.join(d, "Material copiado", "repetida.mp4")))
        if not preguntando:
            mudanza._PREGUNTADO.clear()                    # (otra vez que se abre el programa)
        mudanza.traer_atras(False, lambda _t: None)
        hay = toks(d)
        ver(all(x in hay for x in ("TOK-recien", "TOK-cambiada", "TOK-repetida")), "   lo que llegó, lo que cambió y lo que se borró de la casa, en ella", {x: hay.get(x) for x in ("TOK-recien", "TOK-cambiada", "TOK-repetida")})
        ver(en_la_papelera(z, ("TOK-toma2", "TOK-final")) if preguntando else ("TOK-toma2" in hay and "TOK-final" in hay), "   lo que se nombró, en la Papelera" if preguntando else "   no se quita nada: pasa todo",
            {x: toks(z).get(x) for x in ("TOK-toma2", "TOK-final")})
        ver(not en_su_sitio(d, FIJOS - {"TOK-toma1", "TOK-toma2", "TOK-final"}) and not REAL["isdir"](e), "   lo demás, en su sitio, y allí no queda nada", (en_su_sitio(d), sorted(lista(e))[:4]))
        limpiar(z)


def caso_corte_al_contestar():
    """Cortes a lo largo de la respuesta: con «Traerlo» no falta nada; con «Quitarlo», lo que se nombró está en la Papelera (o en la casa). Otro día se termina."""
    suyas = {"TOK-toma1", "TOK-toma2", "TOK-final"}
    for traer in (True, False):
        mal, n = [], 0
        for k in range(20, 200, 6):
            z = zona("contestar")
            u, d, e = _a_medias_y_borra(z)
            n += u.abrir(k, contesta=traer)[0] == "corte" and bool(u.preguntado)
            u.abrir(contesta=True), u.abrir(contesta=True)
            falta = en_su_sitio(d, FIJOS if traer else FIJOS - suyas) + sorted(suyas - set(toks(z)))
            if falta or REAL["isdir"](e) or u.preguntado:
                mal.append((k, falta, sorted(lista(e))[:3], u.preguntado))
            limpiar(z)
        ver(n > 5 and not mal, "«%s», %d cortes después de preguntar" % ("Traerlo" if traer else "Quitarlo", n), mal[:3])


def caso_en_mac_nada():
    """En Mac no hay instalador, ni carpeta elegida, ni nada que se apartara: lo que se mira al abrir no toca el disco ni tarda. En Windows sin carpeta elegida, solo mira si hay lista."""
    congelado, es_win, exe = rutas.CONGELADO, rutas.ES_WIN, sys.executable
    z = zona("mac")
    u = basico(z)
    antes = lista(z)
    try:
        for win in (False, True):
            rutas.CONGELADO, rutas.ES_WIN = True, win
            sys.executable = os.path.join(z, "Aplicaciones", "Tráiler automático.app", "Contents", "MacOS", "TrailerAutomatico")
            t0 = time.perf_counter()
            r = u.abrir(contesta=True)
            ms = (time.perf_counter() - t0) * 1000
            ver(r == ("ok", (0, [])) and Reloj.cuenta <= (2 if win else 0) and ms < 50 and not u.preguntado and lista(z) == antes, "Windows sin carpeta elegida" if win else "Mac: ni una operación de disco",
                (r, "operaciones %d" % Reloj.cuenta, "%.1f ms" % ms))
    finally:
        rutas.CONGELADO, rutas.ES_WIN, sys.executable = congelado, es_win, exe
    limpiar(z)


def caso_sin_papelera():
    """«Quitarlo», y ese disco no tiene Papelera (una memoria USB) o no cabe en ella: se queda allí entero, se dice, y no se vuelve a preguntar."""
    import papelera
    suyas, admite = {"TOK-toma1", "TOK-toma2", "TOK-final"}, papelera.admite
    for que in ("no hay Papelera", "No cabe en la Papelera"):
        z = zona("sin")
        u, d, e = _a_medias_y_borra(z)
        papelera.admite = lambda ruta, pesa=0, larga=0: "disco_e" not in ruta or que.startswith("No") and not pesa
        r = u.abrir(contesta=False)
        ver(len(u.preguntado) == 3 and r[0] == "nocabe" and que in str(r[1]), que, (r, u.preguntado))
        ver(suyas <= set(toks(e)) and not en_su_sitio(d, FIJOS - suyas), "   sigue allí, y lo demás en su sitio", (sorted(suyas - set(toks(e))), en_su_sitio(d, FIJOS - suyas)))
        u.abrir(contesta=False), u.abrir(contesta=True)
        ver(not u.preguntado and suyas <= set(toks(e)) and not any("disco_e" in x[0] for x in u.apuntado().get("quitar") or []), "   y no se vuelve a preguntar", u.preguntado)
        r = u.liberar(True)
        ver(r[0] == "ok" and suyas <= set(toks(e)), "   ni al liberar C:", r)
        papelera.admite = admite
        limpiar(z)


def caso_lo_que_borro_a_la_papelera():
    """La otra pregunta («¿Quito también lo que borraste?»): «Quitarlo» tampoco borra. Si el disco de antes no tiene Papelera, queda a la vista en «Quitado…». Un proyecto que quitó, igual."""
    import papelera
    admite = papelera.admite
    for hay in (True, False):
        z = zona("borro")
        u = basico(z)
        d = u.disco("d")
        poner(os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "FINAL.mp4"), "TOK-final", 1_690_000_123)      # (con la hora de otra toma, no se sabría si es ella)
        u.instalar(d), u.abrir()
        limpiar(os.path.join(d, "Datos", "plantillas_eventos"))
        for x in (r"Material copiado\tarjeta 1\C0001.MP4", r"EVENTOS TERMINADOS\EVENTO TERMINADO - BODA ANA\VIDEO TERMINADO\FINAL.mp4"):      # (el evento entero volvería sin preguntar)
            REAL["remove"](L(os.path.join(d, x)))
        ver(sorted(os.path.basename(x) for x in mudanza.faltan()[2]) == ["C0001.MP4", "FINAL.mp4", "TRAILER.drp"], "pregunta por lo que borró, también por el proyecto", mudanza.faltan())
        papelera.admite = admite if hay else lambda *_a, **_k: False
        r = u.liberar(False)
        papelera.admite = admite
        suyas, donde = {"TOK-final", "TOK-toma1", "TOK-drp"}, toks(z)
        ver(r[0] == "ok" and not r[1][1] and (en_la_papelera(z, suyas) if hay else all(donde.get(x) and all("Quitado 2" in p and p.startswith("José") for p in donde[x]) for x in suyas)),
            "«Quitarlo»: a la Papelera" if hay else "sin Papelera: a la vista, en su disco", (r, {x: donde.get(x) for x in suyas}))
        ver(not en_su_sitio(d, FIJOS - suyas), "   lo demás, en su sitio", en_su_sitio(d, FIJOS - suyas))
        limpiar(z)


def caso_su_material_dentro_de_datos():
    """El material soltado y algún evento terminado viven DENTRO de Datos (trabajo/1 MATERIAL): es suyo, no del programa. Renombrado al armar, no se duplica ni se tira; borrado, se
    pregunta, y «Quitarlo» lo manda a la Papelera. Lo del programa que ya no está, ni se nombra."""
    for traer in (False, True):
        z = zona("suyo")
        u = basico(z)
        suyo = {r"trabajo\1 MATERIAL\XV LUZ\C%d.MP4" % i: "TOK-mat%d" % i for i in range(6)}
        suyo[r"trabajo\EVENTO TERMINADO - BODA 2026\VIDEO TERMINADO\TRAILER.mp4"] = "TOK-term"
        suyo[r"musica\Elegante\02 ROMANTICA - Ana.mp3"], suyo[r"plantillas_ref\Mi boda\info.json"] = "TOK-cancion", "TOK-plantilla"
        for i, (r, tok) in enumerate(suyo.items()):
            poner(os.path.join(u.datos, r), tok + " ." * i, 1_690_000_000 + 100 * i)
        poner(os.path.join(u.datos, "trabajo", "RECORTES", "x.mov"), "TOK-recorte", 1_690_009_000)
        d = u.disco("d")
        u.instalar(d), u.abrir()
        m = os.path.join(d, "Datos", "trabajo")
        REAL["rename"](L(os.path.join(m, "1 MATERIAL", "XV LUZ", "C0.MP4")), L(os.path.join(m, "1 MATERIAL", "XV LUZ", "VIDEO HORIZONTAL 001.MP4")))
        for x in (r"1 MATERIAL\XV LUZ\C1.MP4", r"EVENTO TERMINADO - BODA 2026\VIDEO TERMINADO\TRAILER.mp4", r"RECORTES\x.mov", r"..\musica\Elegante\02 ROMANTICA - Ana.mp3", r"..\plantillas_ref\Mi boda\info.json"):
            REAL["remove"](L(os.path.normpath(os.path.join(m, x))))
        ver(sorted(os.path.basename(x) for x in mudanza.faltan()[2]) == ["02 ROMANTICA - Ana.mp3", "C1.MP4", "TRAILER.mp4", "info.json"], "pregunta por los cuatro que borró, y por nada más", mudanza.faltan())
        r = u.liberar(traer)
        hay = toks(z)
        ver(r[0] == "ok" and (not {"TOK-mat1", "TOK-term", "TOK-cancion", "TOK-plantilla"} - set(toks(d)) if traer else en_la_papelera(z, ("TOK-mat1", "TOK-term", "TOK-cancion", "TOK-plantilla"))),
            "«Traerlo»: vuelven" if traer else "«Quitarlo»: a la Papelera", {x: hay.get(x) for x in ("TOK-mat1", "TOK-term", "TOK-cancion", "TOK-plantilla")})
        ver([os.path.basename(x) for x in hay["TOK-mat0"]] == ["VIDEO HORIZONTAL 001.MP4"] and "TOK-recorte" not in hay and not en_su_sitio(d, FIJOS), "   la renombrada, una sola; lo del programa no vuelve; lo demás, en su sitio", (hay["TOK-mat0"], hay.get("TOK-recorte"), en_su_sitio(d, FIJOS)))
        limpiar(z)


def caso_nombre_acabado_en_punto():
    """Un evento que acaba en punto («… ANA J.»): lo que borró de él llega entero a la Papelera, en una carpeta que el Explorador sí encuentra."""
    z = zona("punto")
    u = basico(z)
    ev = os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA J.")
    for i in range(3):
        poner(os.path.join(ev, "VIDEO TERMINADO", "V%d.mp4" % i), "TOK-p%d" % i + " ." * i, 1_690_000_000 + 100 * i)
    d = u.disco("d")
    u.instalar(d), u.abrir()
    REAL["remove"](L(os.path.join(d, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA J.", "VIDEO TERMINADO", "V1.mp4")))
    r = u.liberar(False)
    donde = toks(z).get("TOK-p1", [])
    ver(r[0] == "ok" and en_la_papelera(z, ("TOK-p1",)) and not re.search(r"[. ]\\", donde[0]), "en la Papelera, y sin el punto", donde)
    ver(any("A la Papelera" in x for x in u.log), "   y el registro lo dice", u.log)
    limpiar(z)


def caso_traerlo_con_algo_abierto():
    """Dijo «Traerlo» y otro programa tenía abierto un video: otro día se trae solo, sin volver a preguntar; y mientras, no se ofrece liberarlo."""
    z = zona("abierto")
    u, d, e = _a_medias_y_borra(z)

    def abierto(*_a, **_k):
        raise PermissionError(32, "lo tiene abierto otro programa")
    mover, mudanza._mover_datos = mudanza._mover_datos, abierto
    r = u.abrir(contesta=True)
    mudanza._mover_datos = mover
    ver(len(u.preguntado) == 3 and "TOK-final" in toks(e), "pregunta, y siguen allí", (u.preguntado, toks(z).get("TOK-final")))
    ver(r[0] == "ok" and r[1][1] and not any("disco_e" in x for x in r[1][1]) and mudanza.faltan()[0] == 0, "   al ofrecer liberar C:, de eso no se habla", r)
    u.abrir(contesta=False)
    ver(not u.preguntado and not en_su_sitio(d) and not REAL["isdir"](e), "otro día: no pregunta, y está todo", (u.preguntado, en_su_sitio(d), sorted(lista(e))[:3]))
    limpiar(z)


def caso_traerlo_no_cabe():
    """Dijo «Traerlo» y no cabe: se dice, no se toca nada, y al abrir otro día se vuelve a preguntar. Si cabía, algo estaba abierto y ya no cabe, también."""
    for abierto in (False, True):
        z = zona("nocabe")
        u, d, e = _a_medias_y_borra(z)
        libres, mover = mudanza._libres, mudanza._mover_datos
        if abierto:
            def falla(*_a, **_k):
                raise PermissionError(32, "lo tiene abierto otro programa")
            mudanza._mover_datos = falla
            u.abrir(contesta=True)
            mudanza._mover_datos = mover
        mudanza._libres = lambda: 5
        r = u.abrir(contesta=True)
        mudanza._libres = libres
        ver(len(u.preguntado) == 3 and r[0] != "ok" and "No cabe" in str(r[1]) and {"TOK-toma1", "TOK-toma2", "TOK-final"} <= set(toks(e)), "lo dice, y todo sigue allí" + (" (y antes estaba abierto)" if abierto else ""), (r, u.preguntado))
        u.abrir(contesta=True)
        ver(len(u.preguntado) == (0 if abierto else 3) and not en_su_sitio(d) and not REAL["isdir"](e), "   con sitio, se trae", (u.preguntado, en_su_sitio(d), sorted(lista(e))[:3]))
        limpiar(z)


def caso_borro_datos_con_pocos():
    """Cortó, borró de C: sus Datos —pocos— creyéndolos pasados, y el programa estrenó otros: se le pregunta, también por sus ajustes."""
    for cuadros in (0, 200):
        z = zona("pocos")
        u = basico(z)
        limpiar(os.path.join(u.datos, "plantillas_eventos"))
        for i in range(5):
            poner(os.path.join(u.datos, "analisis", "a%d.json" % i), json.dumps({"tok": "TOK-a%d" % i}), 1_700_000_000 + i * 9)
        for i in range(cuadros):
            poner(os.path.join(u.datos, "analisis", "cuadros", "%d.jpg" % i), "cuadro %d" % i, 1_700_000_000 + i * 9)
        e, d, antes = u.disco("e"), u.disco("d"), _corta_al_poner()
        u.instalar(e)
        mudanza._juntar = antes
        limpiar(u.datos)
        poner(os.path.join(u.datos, "config.json"), json.dumps({"tok": "TOK-fabrica"}))
        u.instalar(d), u.abrir(contesta=True)
        hay = toks(d)
        ver(any("config.json" in x for x in u.preguntado) and sum("analisis" in x for x in u.preguntado) >= 5, "pregunta por ellos%s" % (", aunque haya %d cuadros" % cuadros if cuadros else ""), u.preguntado)
        ver(all("TOK-a%d" % i in hay and not any("respaldos" in x for x in hay["TOK-a%d" % i]) for i in range(5)) and "TOK-config" in hay, "   y vuelven", {x: hay.get(x) for x in ("TOK-a0", "TOK-config")})
        limpiar(z)


def caso_otra_version_de_un_proyecto():
    """En la carpeta que se dejó hay otra versión de un proyecto que se rehízo después (más nuevo, en la casa): se pregunta, y «Traerlo» no lo tira. Un respaldo suyo que solo estaba allí, tampoco."""
    z = zona("proyecto")
    u = basico(z)
    poner(os.path.join(u.datos, "respaldos", "XV LUZ.drp"), "TOK-respaldo", 1_690_000_000)
    e, d, antes = u.disco("e"), u.disco("d"), _corta_al_poner()
    u.instalar(e)
    mudanza._juntar = antes
    limpiar(os.path.join(u.datos, "respaldos"))
    drp = os.path.join(u.datos, "plantillas_eventos", mudanza.recorrer(os.path.join(u.datos, "plantillas_eventos"))[0][0])
    poner(drp, "TOK-drp_2", time.time() + 5)
    u.instalar(d), u.abrir(contesta=True)
    hay = toks(d)
    ver([os.path.basename(x) for x in u.preguntado] == [os.path.basename(drp)], "pregunta por él, y por nada más", u.preguntado)
    ver("TOK-drp" in hay and lista(d).get(os.path.join("Datos", os.path.relpath(drp, u.datos))) == b"TOK-drp_2" and "TOK-respaldo" in hay, "el de ahora en su sitio, el otro al lado, y el respaldo guardado",
        {x: hay.get(x) for x in ("TOK-drp", "TOK-drp_2", "TOK-respaldo")})
    limpiar(z)


def caso_alla_hay_algo_ilegible():
    """Una carpeta de allí no se deja leer (permisos, un sector malo): no se da por vacía ni se olvida; cuando se deja, se pregunta."""
    z = zona("ilegible")
    u, d, e = _a_medias_y_borra(z)
    recorrer = mudanza.recorrer

    def ciega(raiz, saltar=(), fallos=None, *a, **k):
        if "disco_e" in raiz and "Material copiado" in raiz:
            if fallos is None:
                raise PermissionError(13, "no se deja leer")
            fallos.append(raiz)
            return []
        return recorrer(raiz, saltar, fallos, *a, **k)
    mudanza.recorrer = ciega
    u.abrir(contesta=True)
    mudanza.recorrer = recorrer
    ver([os.path.basename(x) for x in u.preguntado] == ["FINAL.mp4"] and "TOK-toma1" in toks(e), "pregunta por lo que se lee, y lo otro sigue allí", (u.preguntado, toks(z).get("TOK-toma1")))
    u.abrir(contesta=True)
    ver(len(u.preguntado) == 2 and not en_su_sitio(d) and not REAL["isdir"](e), "otro día, por lo demás", (u.preguntado, en_su_sitio(d), sorted(lista(e))[:3]))
    limpiar(z)


def caso_otra_version_de_un_video():
    """En la carpeta que se dejó hay OTRA versión de un video que la persona rehizo después: se pregunta por ella; «Traerlo» la pone al lado."""
    z = zona("version")
    u = basico(z)
    e, d, antes = u.disco("e"), u.disco("d"), _corta_al_poner()
    u.instalar(e)
    mudanza._juntar = antes
    poner(os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "FINAL.mp4"), "TOK-final_2", time.time() + 5)
    u.instalar(d), u.abrir(contesta=True)
    hay = lista(d)
    ver([os.path.basename(x) for x in u.preguntado] == ["FINAL.mp4"], "pregunta por ese", u.preguntado)
    ver(hay.get(r"EVENTOS TERMINADOS\EVENTO TERMINADO - BODA ANA\VIDEO TERMINADO\FINAL.mp4") == b"TOK-final_2" and "TOK-final" in toks(d) and not REAL["isdir"](e), "el bueno, con su nombre; el otro, al lado", toks(d).get("TOK-final"))
    limpiar(z)


def caso_poca_cosa_no_se_pregunta():
    """Unos .json que el programa cambió o quitó después no le dicen nada a nadie: pasan a Datos/respaldos y no se pregunta. Sus proyectos, sí."""
    for que in ("un análisis", "un proyecto"):
        z = zona("poca")
        u = basico(z)
        for i in range(30):
            poner(os.path.join(u.datos, "analisis", "a%d.json" % i), json.dumps({"tok": "TOK-a%d" % i}), 1_700_000_000 + i * 9)
        e, d, antes = u.disco("e"), u.disco("d"), _corta_al_poner()
        u.instalar(e)
        mudanza._juntar = antes
        REAL["remove"](L(os.path.join(u.datos, "analisis", "boda.json")))
        poner(os.path.join(u.datos, "config.json"), json.dumps({"tok": "TOK-config_2"}), time.time() + 5)
        if que == "un proyecto":
            limpiar(os.path.join(u.datos, "plantillas_eventos"))
        u.instalar(d), u.abrir(contesta=True)
        hay = toks(d)
        if que == "un análisis":
            ver(not u.preguntado and all("respaldos" in x for x in hay.get("TOK-analisis", ["no está"]) + hay.get("TOK-config", ["no está"])), "un análisis y los ajustes de antes, a respaldos sin preguntar",
                (u.preguntado, hay.get("TOK-analisis"), hay.get("TOK-config")))
        else:
            ver(any("TRAILER.drp" in x for x in u.preguntado) and not en_su_sitio(d, {"TOK-drp"}), "por un proyecto sí se pregunta, y vuelve a su sitio", (u.preguntado, hay.get("TOK-drp")))
        ver(b"config_2" in lista(d)[r"Datos\config.json"] and not REAL["isdir"](e), "   los ajustes de ahora, y allí no queda nada", sorted(lista(e))[:4])
        limpiar(z)


def caso_cerca_vacia():
    """(semilla 1200202) En la carpeta que se dejó sigue .mudanza/cerca, vacía o con algo dentro: antes no se miraba ni se preguntaba."""
    for dentro in ("vacía", "con un evento", "con un evento, y su diario roto"):
        z = zona("cerca")
        u, d, e = _a_medias_y_borra(z)
        cerca = os.path.join(e, ".mudanza", "cerca")
        os.makedirs(os.path.join(cerca, "4"))
        if dentro != "vacía":
            poner(os.path.join(cerca, "4", "VIDEO TERMINADO", "X.mp4"), "TOK-x", 1_650_000_000)
            diario = json.dumps([[os.path.join(u.esc, "EVENTO TERMINADO - XV LUZ"), os.path.join(cerca, "4")]])      # (el de la 1.9.146)
            poner(os.path.join(e, ".mudanza", "cerca.json"), diario if "roto" not in dentro else diario[:40])
        u.abrir(contesta=True)
        x = toks(d).get("TOK-x", [])
        ver(not en_su_sitio(d) and not REAL["isdir"](e) and (dentro == "vacía" or any("Lo de antes" in r if "roto" in dentro else r.startswith("EVENTOS TERMINADOS\\EVENTO TERMINADO - XV LUZ") for r in x)
                                                             and any("X.mp4" in r for r in u.preguntado)), dentro, (en_su_sitio(d), x, u.preguntado, sorted(lista(e))[:4]))
        limpiar(z)


def caso_se_suelta_al_recoger():
    """(semillas 900039 y 1700203) El disco de esa carpeta se suelta mientras se mira: no se olvida, y otro día se pregunta."""
    mal, n = [], 0
    for k in range(2, 60, 4):
        z = zona("suelta")
        u, d, e = _a_medias_y_borra(z)
        u.abrir(k, contesta=True, que="sin disco", disco="disco_e")
        n += "TOK-final" not in toks(d)
        u.abrir(contesta=True)
        if en_su_sitio(d) or REAL["isdir"](e):
            mal.append((k, en_su_sitio(d), sorted(lista(e))[:3]))
        limpiar(z)
    ver(n > 5 and not mal, "%d veces" % n, mal[:3])


def caso_se_repite_y_no_se_olvida():
    """(semilla 1400362) La mudanza se corta en el último momento, con parte de los enlaces ya cambiados, y se repite: lo que espera en la otra carpeta sigue apuntado."""
    z = zona("repite")
    u = basico(z)
    a, e = os.path.join(z, "aqui", "TrailerAutomatico"), u.disco("e")
    u.instalar(a, registrar=False)
    r0 = mudanza._reenlazar

    def corta(desde, hacia):
        if desde == u.datos:
            raise Corte()
        return r0(desde, hacia)
    mudanza._reapuntar, reapuntar = lambda _e: None, mudanza._reapuntar
    mudanza._reenlazar = corta
    x = u.apuntado(a)
    poner(os.path.join(a, "Datos", "mudanza.json"), json.dumps(dict(x, enlaces=[])))
    u.instalar(e)
    mudanza._reenlazar, mudanza._reapuntar = r0, reapuntar
    ev = os.path.join(u.esc, "EVENTO TERMINADO - BODA ANA")
    if REAL["isjunction"](ev):
        REAL["rmdir"](ev)
        REAL["junction"](os.path.join(e, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA"), ev)      # (ese ya se había cambiado)
    r = u.instalar(e)
    u.abrir()
    donde = " ".join(x[0] for x in u.apuntado().get("quitar") or [])
    ver(r[0] == "ok" and "BODA ANA" in donde and "Material copiado" in donde, "el evento y las tomas de la otra, entre lo pendiente", donde.replace(z, "Z"))
    r = u.liberar(True)
    ver(r[0] == "ok" and not en_su_sitio(e) and not {"TOK-final", "TOK-toma1"} & set(toks(a)), "liberado: en la otra no queda nada", (r, sorted(toks(a))))
    limpiar(z)


def caso_programa_abandonado():
    """Una carpeta donde llegó todo y no se registró conserva su «Programa»: se va al abrir en la buena. Su música con dueño pasa antes; el programa registrado, ni tocarlo."""
    def programa(casa, musica=None):
        for x in ("TrailerAutomatico.exe", "_internal\\python314.dll", "_internal\\recursos\\comun.txt"):
            poner(os.path.join(casa, "Programa", x), "programa")
        if musica:
            poner(os.path.join(casa, "Programa", "_internal", "recursos", "audio", musica), "TOK-musica")
    for registrado in (False, True):
        z = zona("programa")
        u = basico(z)
        e, d = u.disco("e"), u.disco("d")
        u.instalar(e, registrar=False), programa(e, "la mía.mp3")
        u.instalar(d), programa(d)
        REGISTRADO[0] = os.path.join(e, "Programa") if registrado else os.path.join(d, "Programa")
        u.abrir(contesta=True)
        if registrado:
            ver(REAL["isfile"](os.path.join(e, "Programa", "TrailerAutomatico.exe")), "si es el registrado, sigue", sorted(lista(e))[:4])
        else:
            ver(not REAL["isdir"](e) and r"Programa\_internal\recursos\audio\la mía.mp3" in toks(d).get("TOK-musica", []), "se va entero, y la música está en la buena", (sorted(lista(e))[:4], toks(z).get("TOK-musica")))
            ver(REAL["isfile"](os.path.join(d, "Programa", "TrailerAutomatico.exe")), "   el bueno, en su sitio")
        REGISTRADO[0] = None
        limpiar(z)


CASOS = [v for k, v in list(globals().items()) if k.startswith("caso_")]


# ---------------------------------------------------------------- uno a uno: un corte en CADA operación
def trabaja(u, n):
    """Lo que haría la persona tras el corte, con el programa que tenga (el de siempre, o el de su casa): unos ajustes, un análisis, un evento nuevo y un video
    rehecho. Devuelve sus fichas."""
    datos, eventos = (os.path.join(u.casa, "Datos"), os.path.join(u.casa, "EVENTOS TERMINADOS")) if u.casa else (u.datos, u.esc)
    t, hecho = time.time() + 60 * n, set()
    for p, x in ((os.path.join(datos, "config.json"), "config_%d" % n), (os.path.join(datos, "analisis", "n%d.json" % n), "dato_%d" % n),
                 (os.path.join(eventos, "EVENTO TERMINADO - N%d" % n, "VIDEO TERMINADO", "N.mp4"), "video_%d" % n)):
        try:
            poner(p, json.dumps({"tok": "TOK-" + x}), t)
            hecho.add("TOK-" + x)
        except OSError:                                    # (en el instante en que su enlace no lleva a nada, tampoco el programa podría)
            pass
    p = os.path.join(eventos, "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "FINAL.mp4")
    if REAL["isfile"](p):
        poner(p, "TOK-final_%d" % n, t)
        hecho.add("TOK-final_%d" % n)
    return hecho


def exhaustivo(base, primero, luego, paso, ini=1):
    """Vive en `base` (o en C:, «-»), se cambia a `primero` y se corta en cada operación; sigue trabajando y se cambia a `luego`: todo aparece en su sitio, «Liberar»
    no pierde nada y no queda nada suyo fuera."""
    malas = n = 0
    for k in range(ini, 400, paso):
        z = zona("x%d" % k)
        u = basico(z)
        donde = {"D": u.disco("d"), "E": u.disco("e", "Datos\\TrailerAutomatico"), "A": os.path.join(z, "aqui", "TrailerAutomatico"), "B": os.path.join(z, "aqui2", "TrailerAutomatico")}
        if base != "-":
            u.instalar(donde[base]), u.abrir()
        if u.instalar(donde[primero], corte=k)[0] != "corte":
            limpiar(z)
            break
        n += 1
        nuevas = trabaja(u, 1)
        fichas = FIJOS - {x[:-2] for x in nuevas} | nuevas
        c = donde[luego]
        r = u.instalar(c)
        falta = en_su_sitio(c, fichas)
        u.abrir()
        r2 = u.liberar(True)
        u.abrir()
        despues, fuera = en_su_sitio(c, fichas), sorted(set(toks(z)) - set(toks(c)) - {"TOK-mini", "TOK-proxy"})
        if r[0] != "ok" or r2[0] != "ok" or r2[1][1] or falta or despues or fuera:
            malas += 1
            if malas <= 2:
                print("   MAL  %s -> %s cortada en %d -> %s: %s · falta %s · tras liberar %s · fuera %s" % (base, primero, k, luego, r[0] if r[0] == "ok" else r, falta, despues, fuera))
        limpiar(z)
    print("%s -> %s -> %s: %d cortes · malas: %d" % (base, primero, luego, n, malas), flush=True)
    return malas


def aparte(tareas, juntas):
    """Cada tarea (sus opciones), en su proceso; unas cuantas a la vez, y lo que dicen, en orden."""
    cola, vivos, malas = list(tareas), [], []
    while cola or vivos:
        while cola and len(vivos) < juntas:
            x = cola.pop(0)
            vivos.append((x, subprocess.Popen([sys.executable, os.path.abspath(__file__), *x, "--codigo", CODIGO], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                              text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))))
        x, p = vivos.pop(0)
        print(p.communicate()[0].rstrip(), flush=True)
        if p.returncode:
            malas.append(" ".join(x))
    return malas


# Las que un día sacaron un fallo: van siempre primero, y uno repetido sale en un minuto. (Si se toca Caso.persona o Caso.corre, cuentan otra historia: por eso
# cada fallo está además escrito como un caso_…)
SEMILLAS = (1200202, 900039, 1700203, 1400362, 1100118, 700708, 200263, 200304, 200975, 201010, 201154, 201198, 201556, 201739, 202019, 202253)


def al_azar(ini, cuantas, juntas, *mas):
    por = max(1, -(-cuantas // juntas))
    return [["--trozo", str(i), str(min(por, ini + cuantas - i)), *mas] for i in range(ini, ini + cuantas, por)]


def main():
    ZONA[0] = tempfile.mkdtemp(prefix="maz_")
    juntas = int(A[A.index("--a-la-vez") + 1]) if "--a-la-vez" in A else 6
    try:
        if "--trozo" in A or "--semilla" in A:
            k = A.index("--trozo") if "--trozo" in A else A.index("--semilla")
            return 1 if historias(int(A[k + 1]), int(A[k + 2]) if "--trozo" in A else 1, "--semilla" in A, "--dejadas" in A) else 0
        if "--caso" in A:
            f = globals()["caso_" + A[A.index("--caso") + 1]]
            print("· " + f.__doc__.strip(), flush=True)
            try:
                f()
            except Exception as ex:                        # noqa: BLE001
                Reloj.activo = False
                ver(False, f.__name__, "%r %s" % (ex, traceback.format_exc()[-700:]))
            return 1 if MAL else 0
        if "--corte" in A:
            k = A.index("--corte")
            return 1 if exhaustivo(A[k + 1], A[k + 2], A[k + 3], int(A[k + 4])) else 0
        if "--ida" in A:
            return 1 if idas((int(A[A.index("--ida") + 1]),)) else 0
        primero = [["--trozo", str(s), "1"] for s in SEMILLAS]
        casos, ida = [["--caso", f.__name__[5:]] for f in CASOS], [["--ida", "4"], ["--ida", "3"]]
        if "--exhaustivo" in A:
            paso = A[A.index("--exhaustivo") + 1]
            tareas = [["--corte", b, x, y, paso] for b in "-DA" for x in "DEAB" for y in "DEAB" if x != b != y]
        elif "--azar" in A:
            tareas = primero + al_azar(int(A[A.index("--azar") + 1]), int(A[A.index("--azar") + 2]), juntas)
        elif "--dejadas" in A:
            k = A.index("--dejadas")
            tareas = al_azar(int(A[k + 1]), int(A[k + 2]), juntas, "--dejadas")
        elif "--semillas" in A:
            tareas = primero
        else:
            tareas = casos if "--casos" in A else ida if "--idas" in A else primero + ida + casos + al_azar(int(time.time()) % 900_000, 240, juntas) \
                + al_azar(int(time.time()) % 900_000, 120, juntas, "--dejadas")
        malas = aparte(tareas, juntas)
        print("TODO BIEN" if not malas else "FALLAN: %s" % " | ".join(malas))
        return 1 if malas else 0
    finally:
        limpiar(ZONA[0])


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""
probar_mudanza.py - (24-dic) La prueba de nucleo/mudanza.py con instalaciones de MENTIRA (carpetas temporales y un usuario inventado:
no toca la de la persona). Lo que mueve son datos de verdad de la gente: aquí se comprueba, archivo por archivo, que nada se pierde.

  python PROGRAMA/herramientas/probar_mudanza.py [--otro-disco E:/algo] [--solo 3,7] [--a-la-vez 5]        (~6 min, casi todo la 37; con el equipo cargado, más)
  python PROGRAMA/herramientas/probar_mudanza.py --discos D:/carpeta [--gb 3]        (una mudanza de verdad de C: a D:, medida)

Cada prueba sale de una manera REAL de perder archivos que encontró la revisión de la primera versión (la que quitaba lo de antes
sin preguntar). Regla que valen todas: la mudanza no borra nada; lo de antes solo se va con liberar(), y nada de lo que hubiera en
cualquiera de los dos sitios deja de estar en la casa.
"""
import atexit
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
NUCLEO = os.path.join(os.path.dirname(AQUI), "nucleo")
sys.path.insert(0, NUCLEO)
if "TRAILER_PAPELERA" not in os.environ:                     # nunca la Papelera de verdad de la persona (papelera.enviar)
    os.environ["TRAILER_PAPELERA"] = os.path.join(tempfile.gettempdir(), "papelera_de_pruebas_%d" % os.getpid())
    atexit.register(shutil.rmtree, os.environ["TRAILER_PAPELERA"], True)
HIJO = r'''
import os, sys, json, time
sys.path.insert(0, %(nucleo)r)
import rutas
rutas._VIDEOS[:] = [os.path.join(os.path.expanduser("~"), "Videos")]
rutas._escritorio = lambda: os.path.join(os.path.expanduser("~"), "Desktop")
import mudanza, tareas
mudanza._FUENTES = r"Software\TrailerAutomatico_probar_mudanza"
mudanza._FICHA = r"Software\TrailerAutomatico_probar_mudanza_ficha"
mudanza._discos = lambda: []                               # (los discos de verdad ni se miran)
real, n = mudanza._copiar, [0]
def en(k, hacer):
    def _copiar(*a):
        n[0] += 1
        if n[0] == k:
            hacer()
        return real(*a)
    mudanza._copiar = _copiar
%(antes)s
if %(orden)r == "mudar":
    sys.exit(tareas.correr("mudar", %(estado)r))
if %(orden)r == "liberar":
    print("LIBERADO", json.dumps(mudanza.liberar(lambda *_a: None, traer=os.environ.get("PRUEBA_TRAER") != "0")))
if %(orden)r == "faltan":
    print("FALTAN", json.dumps(mudanza.faltan()))
if %(orden)r == "abrir":
    print("ABIERTO", mudanza.terminar_pendiente(lambda *_a: None), json.dumps(mudanza.pendiente()))
if %(orden)r == "movida":
    print("MOVIDA", mudanza.casa_movida(%(estado)r, lambda *_a: None))
'''


def _l(p):
    return "\\\\?\\" + os.path.abspath(p)


def huella(raiz, saltar=()):
    """{relativa: md5} sin entrar en enlaces."""
    out, base = {}, _l(raiz)
    for d, ds, fs in os.walk(base):
        ds[:] = [x for x in ds if not os.path.isjunction(os.path.join(d, x)) and not (d == base and x in saltar)]
        for f in fs:
            p = os.path.join(d, f)
            with open(p, "rb") as a:
                out[os.path.relpath(p, base)] = hashlib.md5(a.read()).hexdigest()
    return out


def poner(ruta, contenido=b"x", fecha=None):
    os.makedirs(os.path.dirname(_l(ruta)), exist_ok=True)
    with open(_l(ruta), "wb") as f:
        f.write(contenido if isinstance(contenido, bytes) else contenido.encode("utf-8"))
    if fecha:
        os.utime(_l(ruta), (fecha, fecha))


class Usuario:
    """Una instalación de antes: datos, licencia, proxies, lo copiado de una USB y un evento en el Escritorio."""

    def __init__(self, zona, nombre="José Ñandú", chico=True):
        self.yo = os.path.join(zona, nombre)
        self.datos = os.path.join(self.yo, "AppData", "Local", "TrailerAutomatico")
        self.lic, self.videos, self.esc = (os.path.join(self.yo, x) for x in (".trailer_automatico", "Videos", "Desktop"))
        self.prox = os.path.join(self.videos, "PROXIES TRAILER AUTOMATICO")
        self.usb = os.path.join(self.videos, "MATERIAL TRAILER AUTOMATICO")
        self.evento = os.path.join(self.esc, "EVENTO TERMINADO - BODA ANA")
        rnd = random.Random(5)
        for sub, cuantos, tam in (("analisis/cuadros/toma %d", 60 if chico else 260, 9000), ("miniaturas", 20, 4000),
                                  ("actualizacion", 2, 50000)):
            for i in range(cuantos):
                poner(os.path.join(self.datos, *((sub % (i // 20)) if "%d" in sub else sub).split("/"), "archivo %04d.jpg" % i), rnd.randbytes(tam + i))
        poner(os.path.join(self.datos, "analisis", "cuadros", "VIDEO HORIZONTAL 027 " + "A-ROLL TOMA PRINCIPAL " * 6, "x" * 60 + ".jpg"), b"largo" * 100)
        poner(os.path.join(self.datos, "ia", "modelos", "model.safetensors"), rnd.randbytes(1 << 20) * (4 if chico else 90))
        d = os.path.abspath(self.datos)
        poner(os.path.join(self.datos, "config.json"), json.dumps({"drp": d + "\\plantillas_eventos\\x.drp", "otra": "D:\\EVENTOS\\Boda", "mio": "de verdad"}))
        poner(os.path.join(self.datos, "analisis", "estado_programa.json"), json.dumps({
            "carpetas": [d + "\\trabajo\\1 MATERIAL\\VIDEOS", "F:\\Bodas\\Ana"], os.path.normcase(d) + "\\trabajo\\a.mp4": 1,
            "barras": d.replace("\\", "/") + "/audio/x.mp3", "parecida": d + "Otro\\no tocar", "casa": os.path.join(self.usb, "tarjeta 1", "C0001.MP4")},
            ensure_ascii=False))
        poner(os.path.join(self.datos, "analisis", "claves.json"), json.dumps({os.path.normcase(d) + "\\a.mp4": 1}))      # en minúsculas y con el acento escapado
        poner(os.path.join(self.lic, "licencia.dat"), "de mentira")
        poner(os.path.join(self.prox, "a_proxy.mov"), rnd.randbytes(70000))
        poner(os.path.join(self.usb, "tarjeta 1", "C0001.MP4"), rnd.randbytes(90000), 1_700_000_000)
        poner(os.path.join(self.evento, "VIDEO TERMINADO", "TRAILER FINAL.mp4"), b"video" * 5000)
        poner(os.path.join(self.esc, "Fotos mías", "no tocar", "TRAILER FINAL.mp4"), b"video" * 5000)
        self.partes = {self.datos: "Datos", self.lic: os.path.join("Datos", "licencia"), self.prox: "Proxies", self.usb: "Material copiado",
                       self.evento: os.path.join("EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA")}
        self.antes = {k: huella(k, ("actualizacion", "temporal", "cache") if v == "Datos" else ()) for k, v in self.partes.items()}

    def lanzar(self, casa, orden="mudar", antes="", vieja=None, estado=None):
        """(proceso ya en marcha, su archivo de estado)"""
        os.makedirs(casa, exist_ok=True)
        archivo = estado or os.path.join(self.yo, "estado %d.txt" % time.time_ns())
        env = dict(os.environ, USERPROFILE=self.yo, LOCALAPPDATA=os.path.join(self.yo, "AppData", "Local"), TRAILER_CASA=casa, PYTHONIOENCODING="utf-8",
                   TRAILER_CASA_VIEJA=vieja or "", TRAILER_PROGRAMA_VIEJO="")
        env.pop("TRAILER_ENTORNO_DE_ANTES", None)
        return subprocess.Popen([sys.executable, "-c", HIJO % {"nucleo": NUCLEO, "antes": antes, "orden": orden, "estado": archivo}], env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace"), archivo

    def correr(self, casa, orden="mudar", antes="", vieja=None, estado=None):
        """(código, última línea, errores)"""
        p, archivo = self.lanzar(casa, orden, antes, vieja, estado)
        sale, err = p.communicate()
        fin = ""
        if orden == "mudar" and os.path.exists(archivo):
            with open(archivo, encoding="utf-8") as f:
                fin = (f.read().strip().splitlines() or [""])[-1]
        return p.returncode, fin or sale.strip()[-6000:], err.strip()[-900:]


MAL = []


def ver(si, que, detalle=""):
    print("   %s %s%s" % ("bien" if si else "MAL ", que, "" if si else "   <- %s" % (detalle,)), flush=True)
    if not si:
        MAL.append(que)


CON_RUTAS = ("config.json", os.path.join("analisis", "estado_programa.json"), os.path.join("analisis", "claves.json"))


def todo_en(u, casa, que="todo está en la casa, igual byte a byte", callado=False):
    """Cada archivo que tenía la persona está en la casa: con su nombre o, si había otro distinto, como «(de antes)»."""
    mal = []
    for de, a in u.partes.items():
        ahora = huella(os.path.join(casa, a), ("temporal", "cache") if a == "Datos" else ())
        for r, h in u.antes[de].items():
            if r in CON_RUTAS and a == "Datos":
                if r not in ahora:
                    mal.append(r)
            elif ahora.get(r) != h and h not in [v for k, v in ahora.items() if " (de antes" in k]:
                mal.append("%s: %s" % (os.path.join(a, r), "distinto" if r in ahora else "falta"))
    if not callado:
        ver(not mal, que, mal[:4])
    return mal


def rutas_mal(u, casa):
    faltan = [r for r in CON_RUTAS if not os.path.isfile(os.path.join(casa, "Datos", r))]
    if faltan:
        return ["no están: %s" % ", ".join(faltan)]
    with open(os.path.join(casa, "Datos", "analisis", "estado_programa.json"), encoding="utf-8") as f:
        e = json.load(f)
    with open(os.path.join(casa, "Datos", "analisis", "claves.json"), encoding="utf-8") as f:
        c = json.load(f)
    nd = os.path.abspath(os.path.join(casa, "Datos"))
    bien = {"carpetas": e["carpetas"] == [nd + "\\trabajo\\1 MATERIAL\\VIDEOS", "F:\\Bodas\\Ana"], "clave": os.path.normcase(nd) + "\\trabajo\\a.mp4" in e,
            "barras": e["barras"] == nd.replace("\\", "/") + "/audio/x.mp3", "parecida": e["parecida"] == os.path.abspath(u.datos) + "Otro\\no tocar",
            "copiado": e["casa"] == os.path.join(os.path.abspath(casa), "Material copiado", "tarjeta 1", "C0001.MP4"),
            "acento escapado": os.path.normcase(nd) + "\\a.mp4" in c}
    return ["ruta sin corregir: %s" % k for k, v in bien.items() if not v]


def rutas_al_dia(u, casa):
    mal = rutas_mal(u, casa)
    ver(not mal, "las rutas del programa al día y las de la persona sin tocar", mal)


CORTADA = "mudanza_cortada.txt"                         # el apunte de la carpeta que quedó a medias (mudanza.CORTADA): es nuestro, no de la persona


def intacto(u, que="lo de antes sigue entero y en su sitio"):
    mal = [d for d in u.partes if os.path.isjunction(d) or {k: v for k, v in huella(
        d, ("actualizacion", "temporal", "cache") if d == u.datos else ()).items() if k != CORTADA} != u.antes[d]]
    ver(not mal, que, mal)


def sin_enlace(u, casa):
    return ["sin enlace: " + d for d, a in u.partes.items()
            if not (os.path.isjunction(d) and os.path.realpath(d) == os.path.realpath(os.path.join(casa, a)))]


def no_ve(u):
    """Lo que el programa de ANTES no encontraría ahora mismo en sus carpetas de siempre (tras un corte)."""
    mal = []
    for d, a in u.partes.items():
        ahora = huella(d, ("temporal", "cache") if a == "Datos" else ()) if os.path.isdir(d) else {}
        mal += ["no ve %s" % os.path.join(d, r) for r in u.antes[d] if r not in ahora]
    return mal


def enlazado(u, casa):
    mal = sin_enlace(u, casa)
    ver(not mal, "donde estaba lo de antes quedan enlaces que llevan a la casa", mal)


# ---------------------------------------------------------------- las pruebas: (aquí = el disco de lo de antes, lejos = otro)
def p1_otro_disco(aqui, lejos):
    """Otro disco: copia, no quita nada hasta que se dice que sí, y entonces quedan enlaces."""
    u, casa = Usuario(aqui, chico=False), os.path.join(lejos, "casa")
    c, fin, err = u.correr(casa)
    ver(c == 0 and "pregunta si lo borra" in fin, "termina y lo dice", (c, fin, err))
    todo_en(u, casa)
    rutas_al_dia(u, casa)
    intacto(u)
    ver(not os.path.exists(os.path.join(casa, ".mudanza")) and not any(k.startswith("actualizacion") for k in huella(os.path.join(casa, "Datos"))),
        "sin nada a medio camino ni instaladores viejos")
    c, fin, _ = u.correr(casa, "abrir")
    ver("ABIERTO 0" in fin and json.loads(fin.split(" ", 2)[2])[0] > 90 << 20, "al abrir no quita nada y sabe cuánto se libera", fin)
    intacto(u)
    c, fin, err = u.correr(casa, "liberar")
    ver(c == 0 and '[]]' in fin, "liberar lo quita", (fin, err))
    enlazado(u, casa)
    ver(not [x for x in os.listdir(os.path.dirname(u.datos)) + os.listdir(u.yo) if "viejo" in x], "ya no ocupa")
    todo_en(u, casa, "y en la casa sigue todo")
    ver(os.path.isfile(os.path.join(u.esc, "Fotos mías", "no tocar", "TRAILER FINAL.mp4")), "lo demás del Escritorio, sin tocar")
    c, fin, _ = u.correr(casa)
    ver(c == 0 and "no había nada" in fin, "otra vez: no hace nada", fin)


def p2_mismo_disco(aqui, _lejos):
    """Mismo disco: cada carpeta cambia de sitio y queda su enlace, sin nada que liberar."""
    u, casa = Usuario(aqui), os.path.join(aqui, "casa")
    c, fin, err = u.correr(casa)
    ver(c == 0, "termina", (fin, err))
    todo_en(u, casa)
    rutas_al_dia(u, casa)
    enlazado(u, casa)
    c, fin, _ = u.correr(casa, "abrir")
    ver(fin.endswith("[0, []]"), "nada que liberar", fin)
    os.rmdir(u.evento)                                   # la persona quita el enlace del Escritorio: no vuelve solo
    u.correr(casa, "abrir")
    ver(not os.path.lexists(u.evento), "un enlace que la persona quita no reaparece")


def p3_corte_copiando(aqui, lejos):
    """Cortada mientras copia (luz, cerrar el instalador): lo de antes, entero; la siguiente vez sigue."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    c, fin, err = u.correr(casa, antes="en(40, lambda: os._exit(9))")
    ver(c == 9, "se cortó", (c, err))
    intacto(u)
    llevaba = len(huella(os.path.join(casa, ".mudanza")))
    c, fin, err = u.correr(casa)
    ver(c == 0 and llevaba >= 30, "la segunda vez sigue (ya llevaba %d)" % llevaba, (fin, err))
    todo_en(u, casa)


# (9 = se fue la luz ahí; 8 = en los milisegundos en que la carpeta cambia de sitio y aún no está su enlace: ese instante no se puede quitar,
# pero la siguiente vez lo termina)
CORTA = ("m, dentro = [0], [0]\ndef cuenta(f, x):\n    def g(*a, **q):\n        m[0] += 1\n        if m[0] == %d:\n            os._exit(8 if x == 'enlazar' or dentro[0] else 9)\n"
         "        dentro[0] += x == '_juntar'\n        try:\n            return f(*a, **q)\n        finally:\n            dentro[0] -= x == '_juntar'\n    return g\n"
         "for x in ('_mover', 'enlazar', '_apuntar', '_guardar_lista', '_borrar', '_juntar', 'corregir_rutas'):\n    setattr(mudanza, x, cuenta(getattr(mudanza, x), x))\n")


def _en_cada_operacion(aqui, donde, que, orden):
    from concurrent.futures import ThreadPoolExecutor
    malos, hechas = [], []

    def uno(k):
        v, c2 = Usuario(aqui, "corte %d" % k), os.path.join(donde, "casa %d" % k)
        if orden == "liberar":
            v.correr(c2)
        corte = v.correr(c2, orden, antes=CORTA % k)[0]
        if corte:
            hechas.append(k)
            ciego = no_ve(v) if corte == 9 else []       # (la luz se fue: ¿y si abre el programa de antes?)
            if ciego:
                malos.append((k, "tras el corte", ciego[:2]))
            c, fin, err = v.correr(c2, orden)
            if orden == "liberar":
                v.correr(c2, "abrir")
            falta = todo_en(v, c2, callado=True) + rutas_mal(v, c2)
            if donde == aqui or orden == "liberar":      # (en otro disco, sin liberar, lo de antes sigue siendo suyo)
                falta += sin_enlace(v, c2)
            sobra = [x for x in os.listdir(c2) if x not in ("Datos", "Proxies", "Material copiado", "EVENTOS TERMINADOS")]
            if c or falta or sobra:
                malos.append((k, fin[-200:], err[-300:], falta[:3], sobra))
        limpiar(v.yo), limpiar(c2)
    with ThreadPoolExecutor(5) as ex:
        list(ex.map(uno, range(1, 44, 2)))
    ver(len(hechas) > 3 and not malos, "%s: cortado en %d operaciones distintas, nunca falta nada" % (que, len(hechas)), malos)


def p4_cortes_mismo_disco(aqui, _lejos):
    """Mismo disco: un corte en cualquier operación."""
    _en_cada_operacion(aqui, aqui, "cambiar de sitio", "mudar")


def p5_cortes_otro_disco(aqui, lejos):
    """Otro disco: un corte en cualquier operación después de copiar."""
    _en_cada_operacion(aqui, lejos, "poner en su sitio", "mudar")


def p17_cortes_al_liberar(aqui, lejos):
    """Otro disco: un corte en cualquier operación al liberar."""
    _en_cada_operacion(aqui, lejos, "liberar", "liberar")


def p6_abierto(aqui, lejos):
    """Un archivo abierto por otro programa."""
    u, casa = Usuario(aqui, "a"), os.path.join(aqui, "casa a")
    with open(os.path.join(u.evento, "VIDEO TERMINADO", "TRAILER FINAL.mp4"), "rb"):
        c, fin, err = u.correr(casa)
    ver(c == 1 and "no se tocó nada" in fin, "mismo disco: avisa", (fin, err))
    intacto(u, "mismo disco: no se movió ninguna carpeta")
    c, fin, err = u.correr(casa)
    ver(c == 0, "mismo disco: cerrado, pasa", (fin, err))
    todo_en(u, casa)
    u, casa = Usuario(aqui, "b"), os.path.join(lejos, "casa b")
    f = os.path.join(u.datos, "miniaturas", "archivo 0001.jpg")
    with open(f, "rb"):
        c, fin, err = u.correr(casa)
        ver(c == 0, "otro disco: copia igual", (fin, err))
        c, fin, _ = u.correr(casa, "liberar")
        ver("TrailerAutomatico" in fin and huella(u.datos) and not os.path.isjunction(u.datos), "liberar deja esa carpeta entera", fin)
    c, fin, _ = u.correr(casa, "liberar")
    ver("[]]" in fin and os.path.isjunction(u.datos), "y otro día la quita", fin)
    todo_en(u, casa)


def p7_sin_sitio(aqui, lejos):
    """No cabe, o el disco se llena a mitad."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    c, fin, _ = u.correr(casa, antes="import collections; mudanza.shutil.disk_usage = lambda p: collections.namedtuple('u', 'total used free')(100, 100, 1000)")
    ver(c == 1 and "No cabe" in fin, "avisa", fin)
    intacto(u)
    t = time.time()
    c, fin, _ = u.correr(casa, antes="k = [0]\ndef lleno(*a):\n    k[0] += 1\n    if k[0] > 20:\n        raise OSError(28, 'lleno')\n    return real(*a)\nmudanza._copiar = lleno")
    ver(c == 1 and "se llenó" in fin and time.time() - t < 20, "lleno a mitad: para enseguida y lo dice", (fin, time.time() - t))
    intacto(u)
    c, fin, _ = u.correr(casa)
    ver(c == 0, "con sitio, termina", fin)
    todo_en(u, casa)


def p8_programa(aqui, lejos):
    """El programa de antes: se quita él (no los datos de nadie) y su enlace abre el nuevo."""
    import mudanza
    viejo, nuevo = os.path.join(aqui, "Programs", "TrailerAutomatico"), os.path.join(lejos, "casa", "Programa")
    for d, extra in ((viejo, "musica con dueño.mp3"), (nuevo, "nuevo.txt")):
        for x in ("TrailerAutomatico.exe", os.path.join("_internal", "recursos", "audio", extra), os.path.join("_internal", "recursos", "comun.txt")):
            poner(os.path.join(d, x), d[-9:])
    mudanza.rutas.DATOS = os.path.join(lejos, "casa", "Datos")
    ver(mudanza.traer_recursos(viejo, nuevo) == 1 and os.path.isfile(os.path.join(nuevo, "_internal", "recursos", "audio", "musica con dueño.mp3")),
        "la música con dueño viaja y lo del nuevo no se pisa")
    ver(not mudanza.quitar_programa(aqui, nuevo) and not mudanza.quitar_programa(nuevo, nuevo), "una carpeta que no es el programa no se quita")
    ver(mudanza.quitar_programa(viejo, nuevo) and os.path.realpath(viejo) == os.path.realpath(nuevo), "el de antes se va y queda su enlace")


def p9_volver(aqui, lejos):
    """De A a B y otra vez a A (borraba los datos enteros), y luego a otro disco: los enlaces siguen a la casa de ahora."""
    u = Usuario(aqui)
    a, b, z = os.path.join(aqui, "A"), os.path.join(aqui, "B"), os.path.join(lejos, "Z")
    ver(u.correr(a)[0] == 0 and u.correr(b, vieja=a)[0] == 0, "A y luego B")
    todo_en(u, b)
    enlazado(u, b)
    c, fin, err = u.correr(a, vieja=b)                   # con los enlaces de A puestos (el instalador los quita; aquí, sin quitar)
    ver(c == 0, "volver a A con sus enlaces puestos", (fin, err))
    todo_en(u, b, "no se perdió nada")
    for x in ("Datos", "Proxies", "Material copiado", "EVENTOS TERMINADOS"):
        if os.path.isjunction(os.path.join(a, x)):
            os.rmdir(os.path.join(a, x))
    c, fin, err = u.correr(a, vieja=b)
    ver(c == 0, "volver a A como lo hace el instalador", (fin, err))
    todo_en(u, a, "todo volvió a A")
    enlazado(u, a)
    c, fin, err = u.correr(z, vieja=a)
    ver(c == 0, "y de A a otro disco", (fin, err))
    todo_en(u, z)
    enlazado(u, z)
    u.correr(z, "liberar")
    todo_en(u, z, "liberado A, sigue todo")


def p10_mientras(aqui, lejos):
    """Lo que nace o cambia: mientras se copia, y después en la carpeta de antes hasta que se libera."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    nuevo, cfg = os.path.join(u.evento, "VIDEO TERMINADO", "OTRO.mp4"), os.path.join(u.datos, "config.json")
    c, fin, err = u.correr(casa, antes="en(30, lambda: (open(%r, 'wb').write(b'nuevo'), open(%r, 'w').write('{\"mio\": \"recien\"}')))" % (nuevo, cfg))
    ver(c == 0, "termina", (fin, err))
    with open(os.path.join(casa, "Datos", "config.json"), encoding="utf-8") as f:
        ver("recien" in f.read(), "un ajuste cambiado mientras se copiaba llega al día")
    ver(os.path.isfile(os.path.join(casa, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "OTRO.mp4")), "un video nuevo también")
    poner(os.path.join(u.usb, "tarjeta 2", "C0009.MP4"), b"de la camara" * 900, 1_600_000_000)       # copiado con el Explorador: fecha vieja
    poner(os.path.join(u.evento, "VIDEO TERMINADO", "TRAILER FINAL.mp4"), b"retocado" * 5000)
    quitado = [os.path.join("miniaturas", "archivo 0003.jpg"), os.path.join("analisis", "cuadros", "toma 1", "archivo 0021.jpg")]
    for r in quitado:                                    # lo que el programa quitó en la casa: un armado acabado, «Borrar caché»
        os.remove(os.path.join(casa, "Datos", r))
        del u.antes[u.datos][r]
    c, fin, err = u.correr(casa, "liberar")
    ver("[]]" in fin, "liberar", (fin, err))
    ver(not [r for r in quitado if os.path.exists(os.path.join(casa, "Datos", r))], "lo que el programa quitó no vuelve")
    ver(os.path.isfile(os.path.join(casa, "Material copiado", "tarjeta 2", "C0009.MP4")), "una grabación puesta después en la carpeta de antes pasa a la casa")
    todo_en(u, casa, "nada se pierde")
    ver(hashlib.md5(b"retocado" * 5000).hexdigest() in huella(os.path.join(casa, "EVENTOS TERMINADOS")).values(), "el video retocado después, también")


def p11_desconectado(aqui, lejos):
    """El disco de antes desaparece a mitad: es un error, no «todo llegó»."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    fuera = u.usb + " fuera"
    c, fin, err = u.correr(casa, antes="en(30, lambda: os.rename(%r, %r))" % (u.usb, fuera))
    ver(c == 1, "lo dice", (c, fin, err))
    os.rename(fuera, u.usb)
    intacto(u)
    c, fin, err = u.correr(casa)
    ver(c == 0, "conectado otra vez, termina", (fin, err))
    todo_en(u, casa)


def p12_juntar(aqui, lejos):
    """Dos archivos distintos con el mismo nombre: se quedan los dos. Y una casa con vida propia manda en la suya."""
    for donde, nombre in ((lejos, "otro disco"), (aqui, "mismo disco")):
        u, casa = Usuario(aqui, "u " + nombre), os.path.join(donde, "casa " + nombre)
        suyo = os.path.join(casa, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "TRAILER FINAL.mp4")
        poner(suyo, b"el de la casa" * 3000, 1_650_000_000)
        poner(os.path.join(casa, "Datos", "config.json"), '{"mio": "el de la casa"}')
        poner(os.path.join(casa, "Datos", "analisis", "estado_programa.json"), "{}")
        c, fin, err = u.correr(casa)
        ver(c == 0, nombre, (fin, err))
        todo_en(u, casa, nombre + ": lo de antes está")
        ver(hashlib.md5(b"el de la casa" * 3000).hexdigest() in huella(os.path.join(casa, "EVENTOS TERMINADOS")).values(), nombre + ": y lo que ya había, también")
        with open(os.path.join(casa, "Datos", "config.json"), encoding="utf-8") as f:
            ver("el de la casa" in f.read(), nombre + ": los ajustes de una casa con vida propia mandan")


def p13_enlaces_y_raros(aqui, lejos):
    """Datos o la IA llevados a otro disco con un enlace, carpetas vacías, ocultos, de solo lectura y el flujo :trailer."""
    import _winapi
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    ia = os.path.join(aqui, "la IA en otro sitio")
    os.rename(os.path.join(u.datos, "ia"), ia)
    _winapi.CreateJunction(ia, os.path.join(u.datos, "ia"))
    u.antes[u.datos] = {k: v for k, v in u.antes[u.datos].items() if not k.startswith("ia\\")}
    os.makedirs(os.path.join(u.evento, "carpeta vacía"))
    toma = os.path.join(u.usb, "tarjeta 1", "C0001.MP4")
    with open(toma + ":trailer", "wb") as f:
        f.write(b"analisis")
    os.utime(toma, (1_700_000_000, 1_700_000_000))
    subprocess.run(["attrib", "+h", "+r", toma], check=True)
    c, fin, err = u.correr(casa)
    ver(c == 0, "termina", (fin, err))
    todo_en(u, casa)
    ver(os.path.isfile(os.path.join(casa, "Datos", "ia", "modelos", "model.safetensors")), "la IA que estaba en otro disco se ve desde la casa")
    ver(os.path.isdir(os.path.join(casa, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA", "carpeta vacía")), "las carpetas vacías también")
    nueva = os.path.join(casa, "Material copiado", "tarjeta 1", "C0001.MP4")
    with open(nueva + ":trailer", "rb") as f:
        ver(f.read() == b"analisis" and os.stat(nueva).st_file_attributes & 3 == 3, "el análisis pegado a la toma, oculta y de solo lectura")
    c, fin, err = u.correr(casa, "liberar")
    ver("[]]" in fin and os.path.isfile(os.path.join(ia, "modelos", "model.safetensors")), "liberar quita también lo de solo lectura, y la IA de verdad no se toca", (fin, err))
    todo_en(u, casa, "y sigue todo")
    u, casa = Usuario(aqui, "dos"), os.path.join(lejos, "casa dos")               # Datos entero detrás de un enlace
    os.rename(u.datos, os.path.join(aqui, "mis datos"))
    _winapi.CreateJunction(os.path.join(aqui, "mis datos"), u.datos)
    c, fin, err = u.correr(casa)
    ver(c == 0, "Datos detrás de un enlace", (fin, err))
    todo_en(u, casa)


def p14_dos_seguidas(aqui, lejos):
    """Una carpeta de la persona que ya se llamaba «….viejo» no se borra, y otra mudanza con la primera sin liberar no lía nada."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    suya = u.usb + ".viejo"
    poner(os.path.join(suya, "boda de mi hermana.mp4"), b"mio")
    ver(u.correr(casa)[0] == 0 and u.correr(casa, "liberar")[0] == 0, "mudar y liberar")
    ver(os.path.isfile(os.path.join(suya, "boda de mi hermana.mp4")), "su carpeta sigue")
    todo_en(u, casa)
    u, a, b = Usuario(aqui, "tres"), os.path.join(lejos, "A3"), os.path.join(lejos, "B3")
    u.correr(a)
    c, fin, err = u.correr(b, vieja=a)                   # con lo del primer disco aún sin liberar
    ver(c == 0, "otra mudanza con la primera sin liberar", (fin, err))
    todo_en(u, b)
    c, fin, _ = u.correr(b, "abrir")
    pend = json.loads(fin.split(" ", 2)[2])
    ver(pend[0] > 0 and all(not x.lower().startswith(lejos.lower()) for x in pend[1]), "lo del primer disco sigue pendiente", fin)
    c, fin, err = u.correr(b, "liberar")
    ver("[]]" in fin, "liberar", (fin, err))
    todo_en(u, b, "todo sigue en la última casa")


def p18_terco(aqui, _lejos):
    """Mismo disco: un archivo no se deja cambiar de sitio (el antivirus): el resto pasa y ese se copia."""
    for i, (terco, que) in enumerate((("archivo 0005.jpg", "un archivo"), ("Datos", "la carpeta entera"))):
        u, casa = Usuario(aqui, "u%d" % i), os.path.join(aqui, "casa %d" % i)
        os.makedirs(os.path.join(casa, "Datos", "miniaturas"))
        c, fin, err = u.correr(casa, antes="m0 = mudanza._mover\ndef m(de, a):\n    if '.mudanza' in de and os.path.basename(a) == %r:\n        raise PermissionError(13, 'no')\n"
                                           "    return m0(de, a)\nmudanza._mover = m" % terco)
        ver(c == 0, que, (fin, err))
        todo_en(u, casa)
        rutas_al_dia(u, casa)
        enlazado(u, casa)
        ver(not os.path.exists(os.path.join(casa, ".mudanza")), "sin restos", os.path.exists(os.path.join(casa, ".mudanza")) and huella(os.path.join(casa, ".mudanza")))


def p21_estropeado(aqui, lejos):
    """Un corte de luz dejó en la casa una toma llena de ceros y otra vacía: el original no se borra sin mirar."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    otra = os.path.join(u.usb, "tarjeta 1", "C0002.MP4")
    poner(otra, b"segunda" * 9000, 1_700_000_100)
    u.antes[u.usb] = huella(u.usb)
    ver(u.correr(casa)[0] == 0, "mudar")
    for i, x in enumerate(("C0001.MP4", "C0002.MP4")):
        p = os.path.join(casa, "Material copiado", "tarjeta 1", x)
        s = os.stat(p)
        poner(p, b"" if i else b"\0" * s.st_size, s.st_mtime)
    with open(os.path.join(casa, "Datos", "analisis", "claves.json"), "r+b") as f:
        f.write(b"\0" * 8)
    os.utime(os.path.join(casa, "Datos", "analisis", "claves.json"), (os.stat(os.path.join(u.datos, "analisis", "claves.json")).st_mtime,) * 2)
    c, fin, err = u.correr(casa, "liberar")
    ver("[]]" in fin, "liberar", (fin, err))
    todo_en(u, casa, "las dos grabaciones buenas están en la casa")
    ahora = huella(os.path.join(casa, "Material copiado"))
    ver(all(ahora[r] == h for r, h in u.antes[u.usb].items()), "y con su nombre")
    with open(os.path.join(casa, "Datos", "analisis", "claves.json"), encoding="utf-8") as f:
        ver(bool(json.load(f)), "y el ajuste estropeado se lee otra vez")


def p22_renombrado_y_borrado(aqui, lejos):
    """Al armar, las tomas se renombran; y una boda entregada se borra en la casa: liberar no trae dobles, y lo borrado se pregunta."""
    for traer in ("0", "1"):
        u, casa = Usuario(aqui, "u" + traer), os.path.join(lejos, "casa" + traer)
        ver(u.correr(casa)[0] == 0, "mudar")
        tarj = os.path.join(casa, "Material copiado", "tarjeta 1")
        os.rename(os.path.join(tarj, "C0001.MP4"), os.path.join(tarj, "VIDEO HORIZONTAL 001 A-ROLL.MP4"))
        limpiar(os.path.join(casa, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA"))
        c, fin, err = u.correr(casa, "faltan")
        n, b, cuales = json.loads(fin.split(" ", 1)[1])
        ver(n == 1 and b == 25000 and "TRAILER FINAL.mp4" in cuales[0], "sabe lo que se borró a propósito (y que lo renombrado sigue)", (fin, err))
        os.environ["PRUEBA_TRAER"] = traer
        c, fin, err = u.correr(casa, "liberar")
        os.environ.pop("PRUEBA_TRAER")
        ver("[]]" in fin, "liberar", (fin, err))
        ver(sorted(os.listdir(tarj)) == ["VIDEO HORIZONTAL 001 A-ROLL.MP4"], "la toma renombrada, una sola vez", os.listdir(tarj))
        ver(os.path.isfile(os.path.join(casa, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "TRAILER FINAL.mp4")) == (traer == "1"),
            "lo borrado, lo que ella dijo: %s" % ("vuelve" if traer == "1" else "se quita"))
        if traer != "1":
            ver(donde_esta(hashlib.md5(b"".join(open(os.path.join(d, f), "rb").read() for d, _d, fs in os.walk(os.environ["TRAILER_PAPELERA"]) for f in fs if f == "TRAILER FINAL.mp4")).hexdigest(),
                           os.environ["TRAILER_PAPELERA"]), "   y no se borra: está en la Papelera")


def p23_cortada_y_a_otra_carpeta(aqui, lejos):
    """Mismo disco: cortada al mover, y la persona elige OTRA carpeta: lo suyo aparece en ella, no se queda perdido en la primera."""
    for i, k in enumerate((4, 6, 8, 10, 12, 26, 30, 34, 38, 42)):
        donde = lejos if i % 2 else aqui
        u, una_, otra = Usuario(aqui, "u%d" % i), os.path.join(aqui, "primera %d" % i), os.path.join(donde, "segunda %d" % i)
        c = u.correr(una_, antes=CORTA % k)[0]
        if c in (0, 8):                                  # (acabó antes de llegar a esa operación, o cayó en ese instante)
            continue
        c2, fin, err = u.correr(otra)
        ver(c == 9 and c2 == 0, "corte en la %d y a %s" % (k, "otra carpeta" if donde == aqui else "otro disco"), (c, c2, fin, err))
        todo_en(u, otra)
        rutas_al_dia(u, otra)


def p24_registro_abierto(aqui, lejos):
    """El registro de la casa lo tiene abierto la propia mudanza, y el de antes siguió escribiendo: termina igual."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    log = os.path.join(u.datos, "registro", "registro.log")
    poner(log, "lo de antes\n")
    u.antes[u.datos] = huella(u.datos, ("actualizacion", "temporal", "cache"))
    c, fin, err = u.correr(casa, antes="import rutas\nd = os.path.join(rutas.DATOS, 'registro')\nos.makedirs(d, exist_ok=True)\nabierto = open(os.path.join(d, 'registro.log'), 'a')\n"
                                       "abierto.write('lo de ahora'); abierto.flush()")
    ver(c == 0, "termina", (fin, err))
    todo_en(u, casa)


def p25_misma_longitud(aqui, lejos):
    """De D: a E: las rutas miden lo mismo: los ajustes con las rutas ya corregidas no son «estropeados»."""
    u = Usuario(aqui)
    a, z = os.path.join(aqui, "A"), os.path.join(lejos, "Z")
    largo = max(len(a), len(z)) + 4
    a, z = a + "a" * (largo - len(a)), z + "z" * (largo - len(z))
    ver(len(a) == len(z) and u.correr(a)[0] == 0 and u.correr(z, vieja=a)[0] == 0, "a otro disco, con rutas igual de largas")
    c, fin, err = u.correr(z, "liberar")
    ver("[]]" in fin, "liberar", (fin, err))
    todo_en(u, z)
    rutas_al_dia(u, z)
    dobles = [k for k in huella(os.path.join(z, "Datos")) if "(de antes" in k]
    ver(not dobles, "sin dobles", dobles)


def p26_despistes(aqui, lejos):
    """«Borrar caché» y luego liberar; el disco de antes sin conectar; y una copia de respaldo de la casa que se abre un día."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    u.correr(casa)
    limpiar(os.path.join(casa, "Proxies"))
    fuera = aqui + " fuera"
    c, fin, _ = u.correr(casa, "liberar", antes="d0 = os.path.isdir\nos.path.isdir = lambda p: False if str(p).lower().startswith(%r) else d0(p)" % os.path.normcase(aqui))
    ver(len(json.loads(fin.split(" ", 1)[1])[1]) == 5, "sin conectar: no se olvida de nada", fin)
    c, fin, err = u.correr(casa, "liberar")
    ver("[]]" in fin and os.path.isjunction(u.prox) and not os.listdir(u.prox), "los proxies se liberan aunque en la casa ya no estén", (fin, err))
    poner(os.path.join(casa, "TrailerAutomatico.casa"), "marca")
    copia = os.path.join(lejos, "respaldo")
    shutil.copytree(_l(casa), _l(copia))
    c, fin, err = u.correr(copia, "movida", estado=casa)
    ver(c == 0, "abrir la copia", (fin, err))
    enlazado(u, casa)
    rutas_al_dia(u, copia)


def p19_volver_sin_liberar(aqui, lejos):
    """Volver a una carpeta de otro disco que aún guarda la copia de antes: manda lo de ahora, no la copia vieja."""
    u, a, z = Usuario(aqui), os.path.join(aqui, "A"), os.path.join(lejos, "Z")
    ver(u.correr(a)[0] == 0 and u.correr(z, vieja=a)[0] == 0, "A y luego otro disco")
    poner(os.path.join(z, "Datos", "config.json"), '{"mio": "lo de ahora"}', time.time() + 60)
    hecho = os.path.join("EVENTO TERMINADO - BODA ANA", "VIDEO TERMINADO", "TRAILER FINAL.mp4")
    poner(os.path.join(z, "EVENTOS TERMINADOS", hecho), b"rehecho" * 5000, time.time() + 60)
    c, fin, err = u.correr(a, vieja=z)
    ver(c == 0, "y otra vez a A, sin haber liberado", (fin, err))
    with open(os.path.join(a, "Datos", "config.json"), encoding="utf-8") as f:
        ver("lo de ahora" in f.read(), "mandan los ajustes de ahora")
    dobles = [k for k in huella(os.path.join(a, "Datos")) if "(de antes" in k]
    ver(not dobles, "sin copias dobles entre los datos", dobles)
    with open(os.path.join(a, "EVENTOS TERMINADOS", hecho), "rb") as f:
        ver(f.read(7) == b"rehecho", "y el video rehecho, con su nombre")
    todo_en(u, a)
    c, fin, _ = u.correr(a, "abrir")
    ver(all(x.lower().startswith(z.lower()) for x in json.loads(fin.split(" ", 2)[2])[1]) and "Z" in fin, "solo queda por liberar el otro disco", fin)
    c, fin, err = u.correr(a, "liberar")
    ver("[]]" in fin, "liberar", (fin, err))
    todo_en(u, a, "liberado: sigue todo")
    enlazado(u, a)
    # y si en la otra las tomas se renombraron al armar y un evento se borró, volver no trae los dobles ni lo borrado
    u, a, z = Usuario(aqui, "dos"), os.path.join(aqui, "A2"), os.path.join(lejos, "Z2")
    ver(u.correr(a)[0] == 0 and u.correr(z, vieja=a)[0] == 0, "otra vez, y en la otra se arma y se borra")
    tarj = os.path.join(z, "Material copiado", "tarjeta 1")
    os.rename(os.path.join(tarj, "C0001.MP4"), os.path.join(tarj, "VIDEO 001.MP4"))
    limpiar(os.path.join(z, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA"))
    c, fin, err = u.correr(a, vieja=z)
    ver(c == 0 and os.listdir(os.path.join(a, "Material copiado", "tarjeta 1")) == ["VIDEO 001.MP4"], "la toma, una sola vez", (fin, err))
    ver(not os.path.exists(os.path.join(a, "EVENTOS TERMINADOS", "EVENTO TERMINADO - BODA ANA")), "el evento borrado no vuelve solo")
    ver(len(huella(os.path.join(a, "Lo de antes"))) == 2, "pero nada se ha tirado: está en «Lo de antes»", os.listdir(a))
    c, fin, _ = u.correr(a, "faltan")
    with open(os.path.join(a, "Datos", "mudanza.json"), encoding="utf-8") as f:
        ver(json.loads(fin.split(" ", 1)[1])[0] == 1, "y se pregunta solo por lo que se borró", (fin, f.read()[:900], os.listdir(os.path.join(a, "Datos"))))
    os.environ["PRUEBA_TRAER"] = "0"
    c, fin, err = u.correr(a, "liberar")
    os.environ.pop("PRUEBA_TRAER")
    ver("[]]" in fin and not os.path.exists(os.path.join(a, "Lo de antes")), "liberado: no queda nada de más", (fin, err))


def p20_se_cierra(aqui, lejos):
    """La persona cierra el instalador: para en un punto bueno y la próxima vez no pide el sitio de lo ya copiado."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    estado = os.path.join(u.yo, "estado cerrar.txt")
    c, fin, err = u.correr(casa, estado=estado, antes="d0 = mudanza._copiar\nmudanza._copiar = lambda *a: (time.sleep(0.05), d0(*a))[1]\n"
                                                       "en2 = [0]\ndef mira(*a):\n    en2[0] += 1\n    if en2[0] == 40:\n        open(%r, 'w').close()\n    return real(*a)\n"
                                                       "d0 = mira" % (estado + ".parar"))
    ver(c == 1 and "Cancelado" in fin, "para", (c, fin, err))
    intacto(u)
    with open(os.path.join(casa, ".mudanza", "llevo.txt")) as f:
        ver(int(f.read()) > 100000, "y deja dicho cuánto llevaba")
    c, fin, err = u.correr(casa)
    ver(c == 0, "la segunda vez termina", (fin, err))
    todo_en(u, casa)


def p15_disco_con_otra_letra(aqui, _lejos):
    """La casa cambia de sitio sola (otra letra): las rutas guardadas la siguen."""
    u, a, b = Usuario(aqui), os.path.join(aqui, "casa ñ"), os.path.join(aqui, "otra letra")
    u.correr(a)
    for d in u.partes:
        if os.path.isjunction(d):
            os.rmdir(d)
    os.rename(a, b)
    c, fin, err = u.correr(b, "movida", estado=a)
    ver(c == 0 and "MOVIDA" in fin, "se entera", (fin, err))
    rutas_al_dia(u, b)


def p16_fuentes(aqui, lejos):
    """Las fuentes de los títulos cargadas por Windows no impiden cambiar de casa en el mismo disco."""
    import ctypes
    import winreg
    clave = r"Software\TrailerAutomatico_probar_mudanza"
    u, a, b = Usuario(aqui), os.path.join(aqui, "A"), os.path.join(aqui, "B")
    u.correr(a)
    ttf, otra = (os.path.join(x, "Datos", "fuentes_windows", "GreatVibes-Regular.ttf") for x in (a, b))
    os.makedirs(os.path.dirname(ttf))
    shutil.copy2(os.path.join(os.path.dirname(NUCLEO), "recursos", "fuentes", "GreatVibes-Regular.ttf"), ttf)
    gdi = ctypes.windll.gdi32
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, clave) as k:
            winreg.SetValueEx(k, "Prueba (TrueType)", 0, winreg.REG_SZ, ttf)
        ver(gdi.AddFontResourceW(ttf) > 0, "la fuente está cargada")
        c, fin, err = u.correr(b, vieja=a)
        ver(c == 0, "cambia de casa con ella cargada", (fin, err))
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, clave) as k:
            v = winreg.QueryValueEx(k, "Prueba (TrueType)")[0]
        ver(v == otra and os.path.isfile(v), "y queda apuntada a la nueva", v)
        todo_en(u, b)
        gdi.AddFontResourceW(otra)                       # y a otro disco: cargadas desde b, el registro ya apunta a z
        z = os.path.join(lejos, "Z")
        c, fin, err = u.correr(z, vieja=b)
        ver(c == 0, "a otro disco con ella cargada", (fin, err))
        c, fin, err = u.correr(z, "liberar")
        ver("[]]" in fin and os.path.isjunction(os.path.join(b, "Datos")), "y lo de antes se libera sin reiniciar", (fin, err))
        todo_en(u, z)
        # se corta cambiando de carpeta y, al arrancar otra vez, Windows las carga desde donde quedaron (por el enlace)
        u, c1, d1 = Usuario(aqui, "corte"), os.path.join(aqui, "C"), os.path.join(aqui, "D")
        u.correr(c1)
        tras = os.path.join(c1, "Datos", "fuentes_windows", "GreatVibes-Regular.ttf")
        os.makedirs(os.path.dirname(tras))
        shutil.copy2(os.path.join(os.path.dirname(NUCLEO), "recursos", "fuentes", "GreatVibes-Regular.ttf"), tras)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, clave) as k:
            winreg.SetValueEx(k, "Prueba (TrueType)", 0, winreg.REG_SZ, tras)
        u.correr(d1, vieja=c1, antes=CORTA % 10)
        ver(os.path.isdir(os.path.join(d1, ".mudanza", "cerca", "0", "fuentes_windows")) and gdi.AddFontResourceW(tras) > 0, "cortada a medias, y cargadas al arrancar")
        c, fin, err = u.correr(d1, vieja=c1)
        ver(c == 0 and os.path.isfile(os.path.join(d1, "Datos", "fuentes_windows", "GreatVibes-Regular.ttf")), "termina igual", (fin, err))
        todo_en(u, d1)
    finally:
        for x in (ttf, otra, os.path.join(aqui, "C", "Datos", "fuentes_windows", "GreatVibes-Regular.ttf"), os.path.join(aqui, "D", "Datos", "fuentes_windows", "GreatVibes-Regular.ttf"), os.path.join(lejos, "Z", "Datos", "fuentes_windows", "GreatVibes-Regular.ttf")):
            for _ in range(30):
                if not gdi.RemoveFontResourceW(x):
                    break
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, clave)


def p27_casa_txt(aqui, lejos):
    """La persona guardó en un evento un «casa.txt» (o un «mudanza.json»): es suyo, no el apunte de la casa."""
    u, casa = Usuario(aqui, "a"), os.path.join(lejos, "casa")
    suyos = [os.path.join(u.evento, x) for x in ("casa.txt", "mudanza.json")]
    for p in suyos:
        poner(p, b"la direccion de la novia")
    ver(u.correr(casa)[0] == 0, "mudar")
    for p in suyos:
        poner(p, b"la direccion buena, escrita despues", time.time() + 60)
    c, fin, err = u.correr(casa, "liberar")
    hay = list(huella(os.path.join(casa, "EVENTOS TERMINADOS")).values())
    ver("[]]" in fin and all(hay.count(hashlib.md5(x).hexdigest()) == 2 for x in (b"la direccion de la novia", b"la direccion buena, escrita despues")),
        "otro disco: lo que escribió después no se pierde", (fin, err))
    u, casa = Usuario(aqui, "b"), os.path.join(aqui, "casa b")
    for raiz, x in ((u.evento, b"la de C:"), (os.path.join(casa, "EVENTOS TERMINADOS", os.path.basename(u.evento)), b"la que ya estaba")):
        poner(os.path.join(raiz, "notas", "casa.txt"), x)
    c, fin, err = u.correr(casa)
    hay = huella(casa).values()
    ver(c == 0 and all(hashlib.md5(x).hexdigest() in hay for x in (b"la de C:", b"la que ya estaba")), "mismo disco: dos distintos, se quedan los dos", (fin, err))


def _foto(k):
    """Un JPG chico, bien formado por dentro: cabecera, EXIF y su imagen."""
    exif = b"Exif\0\0" + b"camara %d" % k + b"." * 300
    return (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif
            + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + random.Random(k).randbytes(40000 + 7 * k) + b"\xff\xd9")


def _video(k):
    """Un MP4/MOV chico, bien formado por dentro: la imagen y, al final, su índice (como los de la cámara)."""
    def atomo(tipo, x):
        return (8 + len(x)).to_bytes(4, "big") + tipo + x
    return (atomo(b"ftyp", b"qt  \0\0\0\0qt  ") + atomo(b"mdat", random.Random(1000 + k).randbytes(90000))
            + atomo(b"moov", atomo(b"mvhd", b"\0" * 100) + atomo(b"trak", atomo(b"tkhd", b"%04d" % k * 20))))


def p28_etiquetas(aqui, lejos):
    """«Ahora no», arma en la casa y otro día «Liberar»: el armado renombró las tomas Y les escribió sus etiquetas dentro."""
    sys.path.insert(0, os.path.join(os.path.dirname(NUCLEO), "analisis"))
    os.environ.pop("TRAILER_NO_ESCRIBIR_MATERIAL", None)      # (aquí todo es de mentira)
    import metadatos
    campos = {"titulo": "VIDEO HORIZONTAL 001", "comentario": "Tráiler automático · los novios bailan " * 9, "etiquetas": "fiesta; vals", "estrellas": "4"}
    dia = 1_700_000_000.5
    for traer in ("0", "1"):
        u, casa = Usuario(aqui, "u" + traer), os.path.join(lejos, "casa" + traer)
        antes = os.path.join(u.usb, "boda")
        tomas = {"C0002.MP4": _video(2), "C0003.MOV": _video(3), "C0004.MP4": _video(4), "C0005.MP4": _video(5), "C0006.MP4": _video(6), "F1.JPG": _foto(1), "F2.JPG": _foto(2),
                 "F3.JPG": _foto(3), "F4.JPG": _foto(4)}
        for i, (n, x) in enumerate(tomas.items()):
            poner(os.path.join(antes, n), x, dia + i * 60 * (n[0] == "C"))          # (las fotos, una ráfaga: todas de la misma hora)
        ver(u.correr(casa)[0] == 0, "mudar")
        en = os.path.join(casa, "Material copiado", "boda")
        for n, a in (("C0002.MP4", "VIDEO HORIZONTAL 001 (FIESTA).MP4"), ("C0003.MOV", None), ("C0004.MP4", "VIDEO HORIZONTAL 002.MP4"),
                     ("C0005.MP4", "VIDEO HORIZONTAL 003.MP4"), ("C0006.MP4", "VIDEO HORIZONTAL 004.MP4"), ("F1.JPG", "FOTO 001.JPG"), ("F2.JPG", "FOTO 002.JPG"), ("F4.JPG", "FOTO 004.JPG")):
            p, s = os.path.join(en, n), os.stat(os.path.join(en, n))
            if not metadatos._escribir_dentro(p, campos) or os.stat(p).st_size == s.st_size or abs(os.stat(p).st_mtime - s.st_mtime) > 0.01:
                ver(False, "el escritor de verdad le puso las etiquetas y conservó la fecha", n)
            if a:
                os.rename(p, os.path.join(en, a))
        os.remove(os.path.join(en, "F3.JPG"))                 # esta la borró la persona
        for n, donde in (("VIDEO HORIZONTAL 002.MP4", 5000), ("VIDEO HORIZONTAL 003.MP4", 90170), ("VIDEO HORIZONTAL 004.MP4", 90036)):
            p = os.path.join(en, n)                           # un corte de luz dejó ceros: en la imagen, en el índice, y en otro índice que ya ni se entiende
            s = os.stat(p)
            with open(p, "r+b") as f:
                f.seek(donde)
                f.write(b"\0" * 64)
            os.utime(p, (s.st_mtime, s.st_mtime))
        etiquetada = huella(en)["C0003.MOV"]
        c, fin, err = u.correr(casa, "faltan")
        ver(json.loads(fin.split(" ", 1)[1])[2] == ["Material copiado\\boda\\F3.JPG"], "solo pregunta por la que se borró", (fin, err))
        os.environ["PRUEBA_TRAER"] = traer
        c, fin, err = u.correr(casa, "liberar")
        os.environ.pop("PRUEBA_TRAER")
        hay = {k: v for k, v in huella(en).items() if not k.startswith(".trailer")}
        quedan = {"VIDEO HORIZONTAL 001 (FIESTA).MP4", "C0003.MOV", "VIDEO HORIZONTAL 002.MP4", "C0004.MP4", "VIDEO HORIZONTAL 003.MP4", "C0005.MP4", "VIDEO HORIZONTAL 004.MP4", "C0006.MP4",
                  "FOTO 001.JPG", "FOTO 002.JPG", "FOTO 004.JPG"} | ({"F3.JPG"} if traer == "1" else set())
        ver("[]]" in fin and set(hay) == quedan, "ni una toma doble%s" % (", y la borrada vuelve" if traer == "1" else ""), (sorted(set(hay) ^ quedan), fin, err))
        ver(hay["C0003.MOV"] == etiquetada, "la que conserva su nombre se queda con sus etiquetas")
        ver(all(hay.get(n) == hashlib.md5(tomas[n]).hexdigest() for n in ("C0004.MP4", "C0005.MP4", "C0006.MP4")),
            "de las tres estropeadas vuelve la buena, aunque diga «Quitarlo»")


def p29_dos_computadoras(_aqui, lejos):
    """La casa en un disco que va de una computadora a otra: la clave vale en dos, y cada una sigue activa al volver."""
    guion = r"""
import json, os, sys, time
sys.path.insert(0, %r)
import rutas, licencia
import prueba_gratis as pg
reg, pc = {}, ["AAAA-0000-0000-0001"]                          # el registro de cada PC, de mentira: el de verdad ni se mira
archivo = lambda: os.path.join(licencia._carpeta(), "prueba.dat")
def textos():
    try:
        with open(archivo(), encoding="utf-8") as f: t = f.read()
    except OSError: t = ""
    return [t, reg.get(pc[0], "")]
def escribir(t):
    os.makedirs(licencia._carpeta(), exist_ok=True)
    with open(archivo(), "w", encoding="utf-8") as f: f.write(t)
    reg[pc[0]] = t
    return True
pg._textos, pg._escribir = textos, escribir
licencia.id_equipo = lambda: pc[0]
servidor = {}
def pedir(accion, clave):
    if accion == "activar": servidor[pc[0]] = "activa"
    if accion == "desactivar": servidor[pc[0]] = "desactivada"
    c = servidor.get(pc[0], "desactivada")
    return {"valida": c == "activa", "codigo": c, "licencia": {"limite": 2, "usados": len(servidor)}}
licencia._pedir = pedir
K, UNO, DOS = "TA-ABCD-EFGH-JKLM-NPQR", "AAAA-0000-0000-0001", "AAAA-0000-0000-0002"
def en(cual):
    pc[0] = cual
    pg._CACHE["t"] = None
d, sale = licencia._carpeta(), {}
leer = lambda n: open(os.path.join(d, n), encoding="utf-8").read()
licencia.activar(K); sale["una"] = licencia.vigente()
en(DOS); sale["la otra, sin activar"] = not licencia.vigente()
licencia.activar(K); sale["la otra, activada"] = licencia.vigente()
en(UNO); sale["de vuelta en la primera, sin escribir nada"] = licencia.vigente() and licencia.comprobar().codigo == "activa"
en(DOS); sale["y en la otra"] = licencia.vigente()
en(UNO); vieja = leer("licencia_%%s.dat" %% UNO); time.sleep(0.02); servidor[UNO] = "bloqueada"
r = licencia.comprobar(); sale["reembolsada: fuera"] = r.codigo == "bloqueada" and not licencia.vigente()
for n in ("licencia_%%s.dat" %% UNO, "licencia.dat"):
    ahora = leer(n)
    with open(os.path.join(d, n), "w", encoding="utf-8") as f: f.write(vieja)
    sale["no revive por la copia vieja de " + n[:9]] = not licencia.vigente() and licencia.falta()[0] == "licencia"
    with open(os.path.join(d, n), "w", encoding="utf-8") as f: f.write(ahora)
servidor[UNO] = "activa"; licencia.comprobar(); en(DOS); licencia.comprobar(); en(UNO)
sale["soltada"] = licencia.desactivar().ok and licencia.local() is None and not licencia.vigente() and [x for x in os.listdir(d) if x.startswith("licencia")] == ["licencia_%%s.dat" %% DOS]
en(DOS); sale["y la otra ni se entera"] = licencia.vigente()
os.replace(os.path.join(d, "licencia_%%s.dat" %% DOS), os.path.join(d, "licencia.dat"))
sale["la guardada por una versión de antes vale igual"] = licencia.vigente()
rutas.CASA = None; suelta = os.path.join(d, "sin casa"); licencia._carpeta = lambda: suelta
licencia.activar(K); sale["sin casa, un archivo como siempre"] = licencia.vigente() and [x for x in os.listdir(suelta) if x.startswith("licencia")] == ["licencia.dat"]
print(json.dumps(sale, ensure_ascii=False))
"""
    yo = os.path.join(lejos, "nadie")
    os.makedirs(yo)
    r = subprocess.run([sys.executable, "-c", guion % NUCLEO], capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(
        os.environ, TRAILER_CASA=os.path.join(lejos, "casa"), TRAILER_CON_LICENCIA="1", USERPROFILE=yo, LOCALAPPDATA=yo, PYTHONIOENCODING="utf-8"))
    try:
        sale = json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return ver(False, "corre", r.stderr[-900:])
    for que, bien in sale.items():
        ver(bien, que)
    ver(not os.listdir(yo), "nada en la carpeta del usuario", os.listdir(yo))


def p30_otra_letra(aqui, _lejos):
    """El disco cambió de letra: la ficha de Aplicaciones, los ajustes escritos hasta el disco, y quien vuelve a INSTALAR antes de abrir."""
    import winreg
    ficha = r"Software\TrailerAutomatico_probar_ficha_%d" % os.getpid()          # (la de verdad ni se mira)
    pre = "mudanza._FICHA = %r\n" % ficha
    al_disco = ("import atexit\nnombres, hechos, a0, s0 = {}, set(), open, os.fsync\ndef abrir(p, *a, **k):\n    f = a0(p, *a, **k)\n"
                "    nombres[f.fileno()] = os.path.basename(str(p)).replace(mudanza.A_MEDIAS, '')\n    return f\nmudanza.open = abrir\n"
                "os.fsync = lambda fd: (hechos.add(nombres.get(fd)), s0(fd))[1]\natexit.register(lambda: print('AL DISCO', sorted(x for x in hechos if x)))\n")

    def casa_en_otra_letra(nombre):
        u, d, e = Usuario(aqui, nombre), os.path.join(aqui, "D " + nombre, "casa ñ"), os.path.join(aqui, "E " + nombre, "casa ñ")
        shutil.copy2(os.path.join(u.datos, "config.json"), os.path.join(u.datos, "config.json.bak"))
        u.correr(d)
        poner(os.path.join(d, "TrailerAutomatico.casa"), "marca")
        os.makedirs(os.path.dirname(e))
        os.rename(d, e)
        return u, d, e

    def como_la_pone_el_instalador(casa):
        p = os.path.join(casa, "Programa")
        return {"DisplayName": "Tráiler automático", "InstallLocation": p, "DisplayIcon": p + r"\TrailerAutomatico.exe,0",
                "UninstallString": '"%s\\Desinstalar.exe" /desinstalar' % p, "QuietUninstallString": '"%s\\Desinstalar.exe" /desinstalar /silencioso' % p}

    def poner_ficha(d):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, ficha) as k:
            for n, v in d.items():
                winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)

    def leer_ficha():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ficha) as k:
                return {n: v for n, v, _t in (winreg.EnumValue(k, i) for i in range(winreg.QueryInfoKey(k)[1]))}
        except OSError:
            return None
    try:
        u, d, e = casa_en_otra_letra("sin ficha")
        c, fin, err = u.correr(e, "movida", antes=pre + al_disco, estado=d)
        ver(c == 0 and "MOVIDA" in fin and leer_ficha() is None, "sin ficha: abre igual y no inventa una", (fin, err))
        ver(all("'%s'" % x in fin for x in ("config.json", "config.json.bak", "estado_programa.json")), "los tres ajustes, escritos hasta el disco", fin)
        otra = como_la_pone_el_instalador(os.path.join(aqui, "otra instalación"))
        poner_ficha(otra)
        u, d, e = casa_en_otra_letra("ajena")
        c, fin, err = u.correr(e, "movida", antes=pre, estado=d)
        ver(c == 0 and leer_ficha() == otra, "la de otra instalación no se toca", (leer_ficha(), err))
        u, d, e = casa_en_otra_letra("suya")
        poner_ficha(como_la_pone_el_instalador(d))
        c, fin, err = u.correr(e, "movida", antes=pre, estado=d)
        ver(c == 0 and leer_ficha() == como_la_pone_el_instalador(e), "la suya dice la carpeta de ahora, como la pone el instalador", (leer_ficha(), err))
        u, d, e = casa_en_otra_letra("instala")
        c, fin, err = u.correr(e, antes=pre)
        ver(c == 0, "volver a instalar sin haberlo abierto", (fin, err))
        todo_en(u, e)
        rutas_al_dia(u, e)
        enlazado(u, e)
    finally:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, ficha)
        except OSError:
            pass


def p31_corte_y_otra_letra(aqui, _lejos):
    """Mismo disco: se corta justo al cambiar de sitio y el disco vuelve con otra letra. Lo que está a medias es lo ÚNICO que hay: no se borra. Si ya se estaba
    poniendo en su sitio, termina sola; si no, dice dónde está."""
    como = []
    for i, k in enumerate((5, 8, 10, 14, 18)):
        u, d, e = Usuario(aqui, "u%d" % i), os.path.join(aqui, "D%d" % i), os.path.join(aqui, "E%d" % i)
        una, otra = os.path.join(d, "una"), os.path.join(d, "otra")
        u.correr(una)
        c = u.correr(otra, vieja=una, antes=CORTA % k)[0]
        os.rename(d, e)
        c2, fin, err = u.correr(os.path.join(e, "otra"))
        hay = set(huella(e).values()) | set(huella(u.yo).values())
        faltan = [r for h in u.antes.values() for r, x in h.items() if x not in hay and r not in CON_RUTAS]
        ver(c in (8, 9) and not faltan, "corte en la %d: reinstalar no borra nada" % k, (c, len(faltan), faltan[:3]))
        como.append(c2)
        if c2 == 0:
            ver(not rutas_mal(u, os.path.join(e, "otra")) and not todo_en(u, os.path.join(e, "otra"), callado=True), "y termina, con las rutas de la letra de ahora", (fin, rutas_mal(u, os.path.join(e, "otra"))))
        else:
            ver(c2 == 1 and "está entero en" in fin and os.path.join(e, "otra", ".mudanza", "cerca") in fin, "y dice dónde está", (c2, fin, err))
        os.rename(e, d)                                  # con su letra de antes, termina como si nada
        c3, fin, err = u.correr(otra, vieja=una)
        ver(c3 == 0 and not os.path.exists(os.path.join(otra, ".mudanza")), "con la letra de antes, la mudanza termina", (c3, fin, err))
        todo_en(u, otra)
        rutas_al_dia(u, otra)
    ver(set(como) == {0, 1}, "probado en los dos momentos", como)


COPIADO_Y_CORTADO = "mudanza._juntar = lambda *a, **k: os._exit(9)"      # todo copiado y comprobado, y se corta antes de ponerlo en su sitio
A_MEDIO_PONER = "j0, k0 = mudanza._juntar, [0]\ndef j(*a, **k):\n    k0[0] += 1\n    if k0[0] == 3:\n        os._exit(9)\n    return j0(*a, **k)\nmudanza._juntar = j"      # o ya poniéndolo


def donde_esta(h, *raices):
    """¿Dónde hay un archivo con ese contenido?"""
    return [os.path.join(r, k) for r in raices for k, v in huella(r).items() if v == h] if h else []


def p32_huerfanos(aqui, lejos):
    """Se cancela hacia una carpeta y luego se instala en OTRA: lo que quedó copiado en la primera se quita si está comprobado aquí, y si no, se dice y se pregunta."""
    for i, (corte, donde) in enumerate(((COPIADO_Y_CORTADO, lejos), ("en(40, lambda: os._exit(9))", lejos), (COPIADO_Y_CORTADO, aqui), (A_MEDIO_PONER, lejos))):
        u, d, e = Usuario(aqui, "sin tocar %d" % i), os.path.join(lejos, "D%d" % i, "TrailerAutomatico"), os.path.join(donde, "E%d" % i, "TrailerAutomatico")
        poner(os.path.join(u.evento, "VIDEO TERMINADO", "3 MIN.mp4"), b"tres minutos" * 5000)
        u.antes[u.evento] = huella(u.evento)
        poner(os.path.join(d, "Datos", "registro", "instalador.log"), "lo que deja el instalador")
        ver(u.correr(d, antes=corte)[0] == 9 and len(huella(d)) > 30, "cancelada con cosas ya copiadas")
        intacto(u)
        c, fin, err = u.correr(e)
        ver(c == 0, "y luego en otra carpeta%s" % (" del disco de antes" if donde == aqui else ""), (fin, err))
        c, fin, err = u.correr(e, "abrir")
        ver(c == 0 and not os.path.exists(d) and os.path.isdir(os.path.dirname(d)), "de la primera no queda nada, y su carpeta de arriba sigue", (os.path.exists(d) and huella(d), err))
        todo_en(u, e)
        rutas_al_dia(u, e)
        ver(not os.path.exists(os.path.join(u.datos, CORTADA)) and not os.path.exists(os.path.join(e, "Datos", CORTADA)), "sin apuntes sueltos")
        if donde == lejos:
            intacto(u)
    # entre un intento y otro la persona siguió trabajando con el programa de antes
    u, d, e = Usuario(aqui, "trabajó"), os.path.join(lejos, "D", "TrailerAutomatico"), os.path.join(lejos, "E", "TrailerAutomatico")
    unico = b"el unico que queda" * 3000
    poner(os.path.join(u.evento, "VIDEO TERMINADO", "EL VALS.mp4"), unico)
    otro = os.path.join(u.esc, "EVENTO TERMINADO - XV LUZ")
    poner(os.path.join(otro, "VIDEO TERMINADO", "XV.mp4"), b"xv de luz" * 3000)
    u.correr(d, antes=COPIADO_Y_CORTADO)
    os.remove(os.path.join(u.evento, "VIDEO TERMINADO", "EL VALS.mp4"))      # borrados creyéndolos ya pasados: uno suelto y un evento entero
    limpiar(otro)
    os.rename(os.path.join(u.usb, "tarjeta 1", "C0001.MP4"), os.path.join(u.usb, "tarjeta 1", "VIDEO 001.MP4"))      # al armar, las tomas se renombran
    poner(os.path.join(u.datos, "config.json"), '{"mio": "lo de ahora"}', time.time() + 60)
    poner(os.path.join(d, "mis cosas", "nota.txt"), b"de la persona")
    ver(u.correr(e)[0] == 0, "otro día, en otra carpeta")
    antes = huella(d)
    c, fin, err = u.correr(e, "abrir")
    pend, queda = json.loads(fin.split(" ", 2)[2]), huella(os.path.join(d, ".mudanza"))
    ver(sorted(os.path.basename(x) for x in queda) == ["EL VALS.mp4", "XV.mp4", "de_quien.json", "llevo.txt"], "en la primera solo queda lo que no está igual aquí", sorted(queda))
    ver([x for x in huella(os.path.join(e, "Datos", "respaldos")) if x.endswith("Datos\\config.json")], "   y los ajustes de entonces, que no se preguntan, en respaldos", sorted(huella(os.path.join(e, "Datos", "respaldos"))))
    ver(len(antes) > 80 and [x for x in pend[1] if x.startswith(d)] and os.path.isfile(os.path.join(d, "mis cosas", "nota.txt")), "se pregunta por ello, y lo de la persona ni se mira", pend)
    os.environ["PRUEBA_TRAER"] = "1"
    c, fin, err = u.correr(e, "liberar")
    os.environ.pop("PRUEBA_TRAER")
    ver("[]]" in fin and not os.path.exists(os.path.join(d, ".mudanza")) and os.path.isfile(os.path.join(d, "mis cosas", "nota.txt")), "liberar la deja limpia", (fin, err))
    ver(all(donde_esta(hashlib.md5(x).hexdigest(), os.path.join(e, "EVENTOS TERMINADOS")) for x in (unico, b"xv de luz" * 3000)), "y lo que solo estaba allí pasó a la casa")
    ver(os.listdir(os.path.join(e, "Material copiado", "tarjeta 1")) == ["VIDEO 001.MP4"], "la toma renombrada, una sola vez")
    with open(os.path.join(e, "Datos", "config.json"), encoding="utf-8") as f:
        ver("lo de ahora" in f.read() and not [x for x in huella(os.path.join(e, "Datos")) if "(de antes" in x], "mandan los ajustes de ahora, sin dobles")


def p33_no_se_toca(aqui, lejos):
    """En la carpeta cancelada puede haber lo ÚNICO que hay (algo del mismo disco a medio mover): sigue allí hasta que conteste, y entonces pasa a la casa. Con su
    disco sin conectar, no se toca nada."""
    for i, resto in enumerate(("cerca", "cerca.json")):
        u, d, e = Usuario(aqui, "u%d" % i), os.path.join(lejos, "D%d" % i), os.path.join(lejos, "E%d" % i)
        u.correr(d, antes=COPIADO_Y_CORTADO)
        if i:
            poner(os.path.join(d, ".mudanza", "cerca.json"), "[]")
        else:
            poner(os.path.join(d, ".mudanza", "cerca", "0", "boda.mp4"), b"lo unico")
        ver(u.correr(e)[0] == 0, "con «%s» dentro, en otra carpeta" % resto)
        c, fin, err = u.correr(e, "abrir")
        if i:
            ver(c == 0 and not os.path.exists(d), "   vacío: se recoge como cualquiera", os.path.exists(d) and sorted(huella(d)))
        else:
            suyo = os.path.join(d, ".mudanza", "cerca", "0")
            ver(c == 0 and list(huella(suyo)) == ["boda.mp4"] and suyo in json.loads(fin.split(" ", 2)[2])[1], "   lo único sigue allí, y se pregunta por ello", (fin, err))
            c, fin, err = u.correr(e, "liberar")
            hay = [x for x in huella(os.path.join(e, "Lo de antes")) if x.endswith("0\\boda.mp4")]
            ver(c == 0 and "[]]" in fin and hay and not os.path.exists(d), "   y pasa a «Lo de antes»", (fin, err, hay))
        todo_en(u, e)
    u, d, e = Usuario(aqui, "sin disco"), os.path.join(lejos, "D"), os.path.join(lejos, "E")
    u.correr(d, antes=COPIADO_Y_CORTADO)
    u.correr(e)
    sin = "d0 = os.path.isdir\nos.path.isdir = lambda p: False if str(p) in (%r, %r) else d0(p)" % (os.path.splitdrive(d)[0] + "\\", os.path.join(d, ".mudanza"))
    antes = huella(os.path.join(d, ".mudanza"))
    u.correr(e, "abrir", antes=sin)
    ver(huella(os.path.join(d, ".mudanza")) == antes, "sin conectar: se deja para otro día")
    u.correr(e, "abrir")
    ver(not os.path.exists(d), "y al conectarlo se recoge", os.path.exists(d) and huella(d))
    todo_en(u, e)


def p34_borro_lo_de_antes(aqui, lejos):
    """Cancela, borra de C: lo que cree ya pasado y vuelve a instalar AHÍ MISMO: lo de .mudanza es lo único que queda. No se pierde nada."""
    from concurrent.futures import ThreadPoolExecutor
    casos = (("todo", lambda u: [limpiar(d) for d in u.partes]), ("solo un evento", lambda u: limpiar(u.evento)), ("un video del evento", lambda u: os.remove(
        os.path.join(u.evento, "VIDEO TERMINADO", "3 MIN.mp4"))), ("una tarjeta", lambda u: limpiar(os.path.join(u.usb, "tarjeta 2"))), ("los datos, y el programa hizo otros", lambda u: (
            limpiar(u.datos), poner(os.path.join(u.datos, "config.json"), '{"nuevo": 1}', time.time() + 90))))

    def uno(x):
        (i, j), out = x, []

        def ver(*a):
            out.append(a)
        que, borrar = casos[i]
        u, casa = Usuario(aqui, "u%d%d" % (i, j)), os.path.join(lejos, "casa %d%d" % (i, j))
        for d in u.partes:                               # (cada archivo, distinto de todos: así se sabe si falta uno)
            for r in huella(d):
                if r not in CON_RUTAS and not r.endswith(".jpg"):
                    p = os.path.join(d, r)
                    poner(p, ("%s %s " % (u.yo, r)).encode() * 700, os.stat(_l(p)).st_mtime)
        poner(os.path.join(u.usb, "tarjeta 2", "C0007.MP4"), b"segunda tarjeta" * 5000, 1_700_000_500)
        poner(os.path.join(u.evento, "VIDEO TERMINADO", "3 MIN.mp4"), b"tres minutos" * 5000)
        u.antes = {k: huella(k, ("actualizacion", "temporal", "cache") if v == "Datos" else ()) for k, v in u.partes.items()}
        ver(u.correr(casa, antes="en(70, lambda: os._exit(9))" if j else COPIADO_Y_CORTADO)[0] == 9, "borró %s (%s)" % (que, "a mitad" if j else "con todo copiado"))
        copiado = set(huella(casa).values())
        borrar(u)
        quedaba = (copiado | set(huella(u.yo).values())) & {h for d in u.partes for h in u.antes[d].values()}
        suyas = {u.antes[u.datos][r] for r in CON_RUTAS}         # (estos tres cambian de contenido al corregir sus rutas: valen en su sitio, o tal cual)

        def falta():
            hay = set(huella(casa).values()) | set(huella(u.yo).values())
            return [h for h in quedaba - hay - suyas] + [r for r in CON_RUTAS if u.antes[u.datos][r] in quedaba and not (
                u.antes[u.datos][r] in hay or i != 4 and os.path.isfile(os.path.join(casa, "Datos", r)))]
        c, fin, err = u.correr(casa)
        ver(c == 0 and not falta(), "   vuelve a instalar: de lo que quedaba (%d), no falta nada" % len(quedaba), (c, fin, err, falta()[:5]))
        ver(not os.path.exists(os.path.join(casa, ".mudanza")), "   y sin restos a medias", os.path.exists(os.path.join(casa, ".mudanza")) and huella(os.path.join(casa, ".mudanza")))
        if i < 2 and not j:                              # lo que se borró ENTERO está en su sitio de siempre dentro de la casa, y con sus rutas al día
            mal = todo_en(u, casa, callado=True) + rutas_mal(u, casa)
            ver(not mal, "   cada cosa en su sitio, y las rutas al día", mal[:4])
        if i == 2 and not j:
            ver(donde_esta(hashlib.md5(b"tres minutos" * 5000).hexdigest(), os.path.join(casa, "Lo de antes")), "   el video suelto, en «Lo de antes»")
            c, fin, _ = u.correr(casa, "faltan")
            ver(json.loads(fin.split(" ", 1)[1])[0] == 1, "   y se pregunta solo por él", fin)
        if i < 4:                                        # (con unos datos nuevos encima, los viejos se quedan en «Lo de antes» hasta que diga que se liberen)
            c, fin, err = u.correr(casa, "liberar")
            ver(c == 0 and "[]]" in fin and not falta(), "   liberado, tampoco", (fin, err, falta()[:5]))
        return out
    with ThreadPoolExecutor(5) as ex:
        for out in ex.map(uno, [(i, j) for i in range(len(casos)) for j in (0, 1)]):
            for a in out:
                ver(*a)


def p35_ceros(aqui, lejos):
    """Se fue la luz copiando: un video quedó con su nombre, su tamaño y su fecha, y dentro ceros. Al seguir no se da por bueno."""
    u, casa = Usuario(aqui), os.path.join(lejos, "casa")
    u.correr(casa, antes=COPIADO_Y_CORTADO)
    malos = [os.path.join(casa, ".mudanza", *x) for x in (("Material copiado", "tarjeta 1", "C0001.MP4"), ("Datos", "ia", "modelos", "model.safetensors"))]
    for p in malos:
        s = os.stat(p)
        with open(p, "r+b") as f:
            f.write(b"\0" * s.st_size)
        os.utime(p, (s.st_mtime, s.st_mtime))
    c, fin, err = u.correr(casa, antes="mudanza._desde_el_corte = lambda _c: time.time() - 3600")      # (el equipo se apagó después de copiarlos)
    ver(c == 0, "sigue", (fin, err))
    todo_en(u, casa)
    ver(not os.path.exists(os.path.join(casa, "Lo de antes")), "y los estropeados no se guardan", os.listdir(casa))


def p36_letras_retenidas(aqui, lejos):
    """Windows (u otro programa) sigue mirando una letra de los títulos más de lo normal: la mudanza y liberar esperan; un video abierto, no."""
    import threading
    for que in ("mudar", "liberar"):
        u, casa = Usuario(aqui, "u " + que), os.path.join(aqui if que == "mudar" else lejos, "casa " + que)
        letra = os.path.join(u.datos, "fuentes_windows", "Letra.ttf")
        poner(letra, b"letra" * 500)
        u.antes[u.datos] = huella(u.datos, ("actualizacion", "temporal", "cache"))
        if que == "liberar":
            u.correr(casa)
        f = open(letra, "rb")
        threading.Timer(9, f.close).start()
        t = time.time()
        c, fin, err = u.correr(casa, que)
        ver(c == 0 and (que == "mudar" or "[]]" in fin) and time.time() - t > 6, "%s: espera a que la suelten y termina" % que, (c, fin, err))
        todo_en(u, casa)
        enlazado(u, casa)
    u, casa = Usuario(aqui, "video"), os.path.join(aqui, "casa video")
    poner(os.path.join(u.datos, "fuentes_windows", "Letra.ttf"), b"letra" * 500)
    u.antes[u.datos] = huella(u.datos, ("actualizacion", "temporal", "cache"))
    with open(os.path.join(u.datos, "miniaturas", "archivo 0001.jpg"), "rb"):
        c, fin, err = u.correr(casa, antes="import atexit\nt0 = time.time()\natexit.register(lambda: print('TARDO', time.time() - t0))")
    ver(c == 1 and "no se tocó nada" in fin, "otra cosa abierta: lo dice sin esperar de más", (c, fin, err))
    intacto(u)


# ---------------------------------------------------------------- entre dos discos DE VERDAD: --discos D:/carpeta [--gb 3]
def _firma(p):
    """Contenido, tamaño, fecha, si es oculto o de solo lectura, y el análisis que lleva pegado (:trailer)."""
    h = hashlib.blake2b(digest_size=16)
    with open(p, "rb", buffering=0) as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    s = os.stat(p)
    try:
        with open(p + ":trailer", "rb") as f:
            pegado = hashlib.md5(f.read()).hexdigest()
    except OSError:
        pegado = ""
    return h.hexdigest(), s.st_size, round(s.st_mtime, 3), s.st_file_attributes & 3, pegado


def inventario(raiz, saltar=()):
    """({relativa: _firma}, {carpetas}) sin entrar en enlaces."""
    from concurrent.futures import ThreadPoolExecutor
    base, todos, carpetas = _l(raiz), [], set()
    for d, ds, fs in os.walk(base):
        ds[:] = [x for x in ds if not os.path.isjunction(os.path.join(d, x)) and not (d == base and x in saltar)]
        carpetas |= {os.path.relpath(os.path.join(d, x), base) for x in ds}
        todos += [os.path.join(d, x) for x in fs]
    with ThreadPoolExecutor(8) as ex:
        return dict(zip((os.path.relpath(x, base) for x in todos), ex.map(_firma, todos))), carpetas


def _frio(raiz):
    """Saca de la memoria lo recién escrito (abrirlo sin caché la vacía): si no, se mediría la memoria y no el disco."""
    import _winapi
    for d, _ds, fs in os.walk(_l(raiz)):
        for x in fs:
            _winapi.CloseHandle(_winapi.CreateFile(os.path.join(d, x), 0x80000000, 7, 0, 3, 0x20000000, 0))


CRONO = r"""
import atexit, threading
marcas, c0 = [], mudanza._copiar
def _copiar(o, d, t, *a):
    i = time.perf_counter()
    c0(o, d, t, *a)
    marcas.append((i, time.perf_counter(), t))
mudanza._copiar = _copiar
nace = time.perf_counter()
def al_salir():
    with open(%r, "w") as f:
        json.dump({"nace": nace, "sale": time.perf_counter(), "marcas": marcas}, f)
atexit.register(al_salir)
"""
LLENO = r"""
queda, o0 = [%d], open
class Lleno:                                            # el disco se llena de verdad: a mitad de un archivo, no antes de empezarlo
    def __init__(self, f): self.f = f
    def write(self, b):
        queda[0] -= len(b)
        if queda[0] < 0:
            self.f.write(bytes(b)[:len(b) // 2])
            raise OSError(28, "No space left on device")
        return self.f.write(b)
    def __getattr__(self, x): return getattr(self.f, x)
    def __enter__(self): return self
    def __exit__(self, *a): self.f.close()
mudanza.open = lambda p, m="r", *a, **k: Lleno(o0(p, m, *a, **k)) if str(p).endswith(mudanza.A_MEDIAS) and "w" in m else o0(p, m, *a, **k)
"""
FUERA = r"""
fuera, disco = [0], os.path.normcase(%r)
def sin(f):
    def g(p, *a, **k):
        if fuera[0] and os.path.normcase(str(p)).replace("\\\\?\\", "").startswith(disco):
            raise OSError(22, "El dispositivo no está conectado", str(p), 1167)
        return f(p, *a, **k)
    return g
mudanza.open = sin(open)
for x in ("makedirs", "replace", "stat", "utime"):
    setattr(os, x, sin(getattr(os, x)))
os.path.isdir = lambda p, f=os.path.isdir: not (fuera[0] and os.path.normcase(str(p)).replace("\\\\?\\", "").startswith(disco)) and f(p)
en(%d, lambda: fuera.__setitem__(0, 1))
"""


def _mucho(u, gb):
    """Un usuario con la forma de uno de verdad (medido: 132 grandes, 99 GB, y 129.000 chicos de 116 KB): grandes, miles de chicos y nombres raros."""
    rnd = random.Random(7)
    ruido = [rnd.randbytes(1 << 20) for _ in range(9)]

    def grande(ruta, mb, fecha=None):
        os.makedirs(os.path.dirname(_l(ruta)), exist_ok=True)
        with open(_l(ruta), "wb") as f:
            for k in range(mb):
                f.write(k.to_bytes(8, "big") + rnd.choice(ruido)[8:])
        if fecha:
            os.utime(_l(ruta), (fecha, fecha))
    grande(os.path.join(u.datos, "ia", "modelos", "grande.safetensors"), int(gb * 300))
    for i in range(int(gb * 4)):
        toma = os.path.join(u.usb, "Boda de Íñigo y Zoë 💍", "cámara %d" % (i % 3), "C%04d.MP4" % i)
        grande(toma, 125, 1_700_000_000 + i * 37)
        with open(_l(toma) + ":trailer", "wb") as f:
            f.write(b"analisis %d" % i)
        os.utime(_l(toma), (1_700_000_000 + i * 37,) * 2)
    for i in range(int(gb * 1700)):
        n = min(900_000, int(rnd.expovariate(1 / 112_000)) + 200)
        poner(os.path.join(u.datos, "analisis", "cuadros", "toma ñandú %03d 🎞️" % (i // 90), "cuadro %05d.jpg" % i), i.to_bytes(8, "big") + ruido[i % 9][:n], 1_710_000_000 + i)
    for i in range(300):
        poner(os.path.join(u.datos, "analisis", "tomas", "toma %d.json" % i), json.dumps({"de": os.path.join(u.usb, "x%d.mp4" % i), "n": list(range(i * 9))}))
    otro = os.path.join(u.esc, "EVENTO TERMINADO - XV DE LUCÍA 👑 (Ñ, 24·12) 祝")
    grande(os.path.join(otro, "VIDEO TERMINADO", "1 TRAILERS", "TRÁILER 1 MIN — «la fiesta».mp4"), 90)
    poner(os.path.join(otro, "VIDEO TERMINADO", "vacío.txt"), b"")
    poner(os.path.join(otro, "VIDEO TERMINADO", "acaba en punto."), b"punto")
    poner(os.path.join(otro, *("carpeta larguísima %d " % i + "ñ" * 60 for i in range(4)), "y al fondo.txt"), b"hondo")       # más de 260 letras
    os.makedirs(_l(os.path.join(otro, "sin nada", "ni dentro")))
    poner(os.path.join(otro, "oculto.db"), b"oculto")
    subprocess.run(["attrib", "+h", "+r", os.path.join(otro, "oculto.db")], check=True)
    u.partes[otro] = os.path.join("EVENTOS TERMINADOS", os.path.basename(otro))


def _todo_llego(u, antes, casa, que):
    mal = []
    for de, a in u.partes.items():
        (fs, ds), (hay, hay_ds) = antes[de], inventario(os.path.join(casa, a))
        for r, x in fs.items():
            y = hay.get(r)
            if a == "Datos" and r == "llego.txt":         # (un apunte nuestro: cuánto llegó a esa casa)
                continue
            if r.endswith(".json") and a == "Datos":      # (sus rutas se corrigen: mismo archivo, misma fecha)
                x, y = x[2:], y and y[2:]
            if x != y:
                mal.append("%s: %s" % (os.path.join(a, r), "falta" if y is None else "distinto"))
        mal += ["carpeta %s" % os.path.join(a, d) for d in ds - hay_ds if a != "Datos" or not d.startswith(("actualizacion", "temporal", "cache"))]
    ver(not mal, "%s (%d archivos: contenido, tamaño, fecha, atributos y lo pegado)" % (que, sum(len(x[0]) for x in antes.values())), mal[:5])


def _sigue_igual(u, antes, que):
    mal = []
    for de, a in u.partes.items():
        fs, _ds = inventario(de, ("actualizacion", "temporal", "cache") if a == "Datos" else ())
        fs.pop(CORTADA, None)
        mal += [os.path.join(de, r) for r in set(fs) ^ set(antes[de][0])] + [r for r in fs if fs[r] != antes[de][0].get(r)]
    ver(not mal, que, mal[:4])


def entre_discos(donde, gb):
    """Una mudanza de verdad de un disco a otro, con datos inventados: medirla, cortarla tres veces, cerrarla, llenar el disco, desconectarlo y liberar."""
    os.makedirs(donde, exist_ok=True)
    base, lejos = tempfile.mkdtemp(prefix="discos_"), tempfile.mkdtemp(prefix="discos_", dir=os.path.abspath(donde))
    reloj = time.perf_counter
    try:
        ver(os.stat(base).st_dev != os.stat(lejos).st_dev, "son dos discos distintos (%s y %s)" % (base[:2], lejos[:2]))
        t, u = reloj(), Usuario(base, "José Ñandú 🎬")
        _mucho(u, gb)
        antes = {d: inventario(d, ("actualizacion", "temporal", "cache") if a == "Datos" else ()) for d, a in u.partes.items()}
        n, b = sum(len(x[0]) for x in antes.values()), sum(y[1] for x in antes.values() for y in x[0].values())
        print("   %.2f GB en %d archivos (hechos y apuntados en %.0f s)" % (b / 1e9, n, reloj() - t), flush=True)
        for d in u.partes:
            _frio(d)

        print("A. DE UN TIRÓN", flush=True)
        casa, medida = os.path.join(lejos, "Tráiler ñ"), os.path.join(base, "medida.json")
        t = reloj()
        c, fin, err = u.correr(casa, antes=CRONO % medida)
        todo = reloj() - t
        ver(c == 0, "termina en %.1f s" % todo, (fin, err))
        with open(medida, encoding="utf-8") as f:
            m = json.load(f)
        g, ch = [x for x in m["marcas"] if x[2] >= 64 << 20], [x for x in m["marcas"] if x[2] < 64 << 20]
        mbs = sum(x[2] for x in g) / 1e6 / max(0.01, sum(x[1] - x[0] for x in g))
        aps = len(ch) / max(0.01, max(x[1] for x in ch) - min(x[0] for x in ch))
        print("   grandes: %d, %.0f MB/s · chicos: %d (media %.0f KB), %.0f archivos/s · lo demás: %.1f s" % (len(g), mbs, len(ch), sum(x[2] for x in ch) / len(ch) / 1024, aps,
              todo - sum(x[1] - x[0] for x in g) - (max(x[1] for x in ch) - min(x[0] for x in ch))), flush=True)
        print("   >> 112 GB (99,4 en 132 grandes y 129.089 chicos): %.0f min copiando" % ((99.4e3 / mbs + 129089 / aps) / 60), flush=True)
        _todo_llego(u, antes, casa, "todo llegó igual")
        _sigue_igual(u, antes, "y lo de antes no se tocó")
        t = reloj()
        c, fin, err = u.correr(casa, "liberar")
        ver(c == 0 and "[]]" in fin, "liberar, comparándolo todo: %.1f s" % (reloj() - t), (fin, err))
        _todo_llego(u, antes, casa, "liberado: sigue todo")
        enlazado(u, casa)

        print("B. CORTADA TRES VECES, CERRADA, SIN SITIO Y SIN DISCO", flush=True)
        u2 = u
        for d, a in u2.partes.items():                       # lo mismo otra vez en el primer disco: se devuelve desde la casa
            if os.path.isjunction(d):
                os.rmdir(d)
            shutil.copytree(_l(os.path.join(casa, a)), _l(d), ignore=(lambda _d, xs: [x for x in xs if x in (
                "licencia", "temporal", "mudanza.json", "casa.txt")]) if a == "Datos" else None)
        limpiar(casa)
        antes = {d: inventario(d, ("actualizacion", "temporal", "cache") if a == "Datos" else ()) for d, a in u.partes.items()}
        casa = os.path.join(lejos, "Otra ñ")

        def llevaba():
            return sum(os.path.getsize(os.path.join(d, x)) for r in (os.path.join(casa, ".mudanza"),) for d, _ds, fs in os.walk(_l(r)) for x in fs) / 1e9
        for hasta in (18, 55, 90):
            p, estado = u.lanzar(casa)
            while p.poll() is None:
                try:
                    with open(estado, encoding="utf-8") as f:
                        va = int((f.read().strip().splitlines() or ["|0"])[-1].split("|")[1])
                except (OSError, ValueError, IndexError):
                    va = 0
                if va >= hasta:
                    p.kill()                                 # de golpe, como un corte de luz o el Administrador de tareas
                    break
                time.sleep(0.02)
            p.communicate()
            ver(p.returncode != 0, "cortada al %d %% (llevaba %.2f GB)" % (va, llevaba()))
            _sigue_igual(u, antes, "   lo de antes, entero")
            if hasta == 18:
                c, fin, err = u.correr(casa, antes=LLENO % (400 << 20))
                ver(c == 1 and "se llenó" in fin, "   el disco se llena a mitad de un archivo: para y lo dice (llevaba %.2f GB)" % llevaba(), (c, fin, err))
                _sigue_igual(u, antes, "   lo de antes, entero")
            if hasta == 55:
                c, fin, err = u.correr(casa, antes=FUERA % (os.path.abspath(lejos), 25))
                ver(c == 1 and "se desconectó" in fin, "   se desconecta el disco: para y lo dice", (c, fin, err))
                print("      «%s»" % fin[:230])
                _sigue_igual(u, antes, "   lo de antes, entero")
                p, estado = u.lanzar(casa, antes="c0 = mudanza._copiar\nmudanza._copiar = lambda *a: (time.sleep(0.01), c0(*a))[1]")
                time.sleep(4)
                open(estado + ".parar", "w").close()
                t = reloj()
                p.communicate()
                ver(p.returncode == 1 and reloj() - t < 15, "   se cierra la ventana: para en %.1f s" % (reloj() - t), p.returncode)
        c, fin, err = u.correr(casa)
        ver(c == 0 and not os.path.exists(os.path.join(casa, ".mudanza")) and not os.path.exists(os.path.join(casa, "Lo de antes")), "y termina, sin restos", (fin, err, os.listdir(casa)))
        _todo_llego(u, antes, casa, "después de todo eso no falta nada")
        _sigue_igual(u, antes, "y lo de antes sigue entero")
    finally:
        for d in (base, lejos):
            limpiar(d)
            print("recogido" if not os.path.exists(d) else "queda por recoger:", d)
    print("TODO BIEN" if not MAL else "FALLAN: %s" % MAL)
    return 1 if MAL else 0


def p37_al_azar(_aqui, _lejos):
    """Miles de historias al azar (probar_mudanza_azar.py): cortes en cualquier operación, discos que se sueltan o se llenan, ir y volver sin liberar, trabajar entre medias."""
    p = subprocess.Popen([sys.executable, os.path.join(AQUI, "probar_mudanza_azar.py")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    for l in p.stdout:
        print("   " + l.rstrip() if not l.startswith("   ") else l.rstrip(), flush=True)
    ver(p.wait() == 0, "ninguna pierde nada")


PRUEBAS = [v for k, v in sorted(((k, v) for k, v in globals().items() if k.startswith("p") and k[1:2].isdigit()), key=lambda x: int(x[0][1:].split("_")[0]))]


def una(i, aqui, lejos):
    os.environ["TRAILER_PAPELERA"] = os.path.join(lejos, "papelera")
    f = PRUEBAS[i]
    print("%s. %s" % (f.__name__[1:].split("_")[0], f.__doc__.strip()), flush=True)
    t = time.time()
    f(aqui, lejos)
    print("   %.0f s" % (time.time() - t))
    return 1 if MAL else 0


def limpiar(d):
    for raiz, ds, _fs in os.walk(_l(d)):                 # los enlaces, primero y sin entrar en ellos
        for x in list(ds):
            p = os.path.join(raiz, x)
            if os.path.isjunction(p):
                os.rmdir(p)
                ds.remove(x)

    def otra(fn, p, _e):
        try:
            os.chmod(p, 0o600)
            fn(p)
        except OSError:
            pass
    shutil.rmtree(_l(d), onexc=otra)


def main():
    a = sys.argv
    if "--una" in a:
        return una(int(a[a.index("--una") + 1]), a[a.index("--aqui") + 1], a[a.index("--lejos") + 1])
    if "--discos" in a:
        return entre_discos(a[a.index("--discos") + 1], float(a[a.index("--gb") + 1]) if "--gb" in a else 3)
    otro = a[a.index("--otro-disco") + 1] if "--otro-disco" in a else os.path.join(AQUI, "..", "datos", "pruebas")
    solo = [int(x) for x in a[a.index("--solo") + 1].split(",")] if "--solo" in a else range(1, len(PRUEBAS) + 1)
    juntas = int(a[a.index("--a-la-vez") + 1]) if "--a-la-vez" in a else 5
    base, lejos, mal = tempfile.mkdtemp(prefix="mud_"), tempfile.mkdtemp(prefix="mud_", dir=os.path.abspath(otro)), []
    print("lo de antes en", base[:2], "· la casa en", lejos[:2], flush=True)
    try:
        cola, vivos = list(solo), []
        while cola or vivos:
            while cola and len(vivos) < juntas:
                i = cola.pop(0)
                d1, d2 = os.path.join(base, str(i)), os.path.join(lejos, str(i))
                os.makedirs(d1), os.makedirs(d2)
                vivos.append((i, subprocess.Popen([sys.executable, os.path.abspath(__file__), "--una", str(i - 1), "--aqui", d1, "--lejos", d2],
                                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                                  env=dict(os.environ, PYTHONIOENCODING="utf-8"))))
            i, p = vivos.pop(0)
            print(p.communicate()[0].rstrip(), flush=True)
            if p.returncode:
                mal.append(i)
    finally:
        for d in (base, lejos):
            limpiar(d)
            if os.path.exists(d):
                print("queda por recoger:", d)
    print("TODO BIEN" if not mal else "FALLAN: %s" % mal)
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())

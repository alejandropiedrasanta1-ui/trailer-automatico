"""revisar_compilado.py - Que NADA del programa se pierda al compilar (8-dic, la persona: «hay muchas animaciones que al
compilarse se pierden, o análisis, y no debería pasar»).

MEDIDO el 8-dic: el último commit era la 1.9.92 (7-dic) y en la carpeta había 42 archivos cambiados y 4 módulos nuevos
sin commit (1.9.93 a 1.9.97 y las 100 mejoras: animaciones, análisis, automáticas, aviso al celular...). Lo que se
compila desde un worktree limpio en HEAD o el Mac en GitHub (solo lo subido) salía SIN todo eso, sin ningún aviso.

  python PROGRAMA/herramientas/revisar_compilado.py antes [--mac]   antes de compilar (construir.ps1 y el del Mac):
        Windows desde la carpeta principal: entra lo de la carpeta; solo avisa de lo que no está en git (no irá al Mac
        ni al repo). Windows desde un WORKTREE: si la carpeta principal tiene código, QML o recursos distintos sin
        commit, PARA y los nombra. --mac: para si hay algo del programa sin commit o sin subir (GitHub no lo ve).
        TRAILER_COMPILAR_IGUAL=1 compila igual (lo que nombra queda fuera, a sabiendas).
  python PROGRAMA/herramientas/revisar_compilado.py despues <carpeta del programa compilado>
        tras PyInstaller: cada .py, QML, recurso, DCTL y archivo de config que la receta (trailer.spec) lleva tiene que
        estar en el compilado (F = falta) y ser IGUAL al de la carpeta (D = distinto); si no, PARA y dice cuáles.
Sale con 0 si todo bien, 1 si algo se perdería.
"""
import hashlib
import os
import subprocess
import sys

PROG = os.path.abspath(os.environ.get("TRAILER_REVISAR_PROGRAMA") or     # la carpeta PROGRAMA que se compila
                       os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GRUPOS = ("nucleo", "analisis", "armado", "entrega", "interfaz")             # los de trailer.spec
FUERA_PY = ("ia_local.py", "motor_local.py", "licencia.py")                  # trailer.spec: no van como .py suelto
CONFIG = ("perfiles_evento.json", "version.txt", "LEEME.txt", "ia.json")
# lo que el programa lleva: código, QML, recursos, DCTL y config (no herramientas, docs, datos, compilar)
LLEVA = tuple("PROGRAMA/%s/" % g for g in GRUPOS + ("recursos", "dctl")) + tuple("PROGRAMA/config/" + x for x in CONFIG)


def _fuera(rel):
    """Lo que trailer.spec deja fuera a propósito (rel con «/», desde PROGRAMA)."""
    r = "/" + rel.lower()
    return ("/.cf/" in r or r.endswith("/desktop.ini") or "/__pycache__/" in r or r.endswith(".pyc")
            or "/musica/xv/" in r or "/musica/_descartadas/" in r
            or (rel.count("/") == 1 and rel.split("/")[0] in GRUPOS and rel.split("/")[1] in ("ia_local.py", "motor_local.py")))


def _git(carpeta, *args):
    r = subprocess.run(["git", "-C", carpeta] + list(args), capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.stdout if r.returncode == 0 else None


def _md5(ruta):
    h = hashlib.md5()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _sin_commit(raiz):
    """[(estado, ruta desde la raíz)] de lo del programa cambiado o nuevo sin commit (lo ignorado por git no sale)."""
    out = _git(raiz, "status", "--porcelain", "--untracked-files=all", "--", "PROGRAMA", ".github") or ""
    res = []
    for linea in out.splitlines():
        est, ruta = linea[:2].strip(), linea[3:].strip().strip('"')
        if " -> " in ruta:
            ruta = ruta.split(" -> ", 1)[1]
        if (ruta.startswith(LLEVA) or ruta.startswith(".github/")) and not _fuera(ruta[len("PROGRAMA/"):]):
            res.append((est, ruta))
    return res


def _nombrar(titulo, lista, n=40):
    print(titulo)
    for est, ruta in lista[:n]:
        print("   %-2s %s" % (est, ruta))
    if len(lista) > n:
        print("   ... y %d más" % (len(lista) - n))


# (9-dic) un «id» y una propiedad con el MISMO nombre en un .qml: dentro del mismo componente gana el id y la cuenta
# da NaN sin avisar. Así se quedó negra la foto de «La IA mira esta toma» (el temblor de la escena se llamó «tiembla»,
# como la propiedad de la foto). Los de esta lista están mirados uno por uno: van calificados (micro.entra) o viven en
# otro componente; cualquier otro PARA el compilado: se le cambia el nombre al id.
QML_NOMBRES_VISTOS = {"Trabajo.qml": {"abajo", "entra", "lado", "lleno", "nace", "paso"}, "Popup.qml": {"baja"},
                      "Vidrio.qml": {"brillo"}}


def qml_nombres_repetidos(carpeta=None):
    """[(archivo, nombre)] de cada id que se llama igual que una propiedad del mismo .qml y no está mirado."""
    import re
    carpeta = carpeta or os.path.join(PROG, "interfaz", "qml")
    malos = []
    for f in sorted(os.listdir(carpeta)):
        if not f.endswith(".qml"):
            continue
        with open(os.path.join(carpeta, f), encoding="utf-8") as fh:
            texto = fh.read()
        ids = set(re.findall(r"\bid:\s*([A-Za-z_]\w*)", texto))
        props = set(re.findall(r"\bproperty\s+(?:[\w.]+(?:<[\w.]+>)?)\s+([A-Za-z_]\w*)", texto))
        malos += [(f, n) for n in sorted((ids & props) - QML_NOMBRES_VISTOS.get(f, set()))]
    return malos


def antes(mac=False):
    repetidos = qml_nombres_repetidos()
    if repetidos:
        print("PARA: en la interfaz hay un «id» que se llama igual que una propiedad (la cuenta daría NaN y la pieza no "
              "se pinta): %s. Cámbiale el nombre al id." % ", ".join("%s: %s" % x for x in repetidos))
        return 1
    raiz = (_git(PROG, "rev-parse", "--show-toplevel") or "").strip()
    if not raiz:
        print("revisar_compilado: no es un repositorio de git; se compila lo que hay.")
        return 0
    comun = os.path.abspath(os.path.join(raiz, (_git(raiz, "rev-parse", "--git-common-dir") or ".git").strip()))
    principal = os.path.dirname(comun) if os.path.basename(comun) == ".git" else raiz
    igual = os.environ.get("TRAILER_COMPILAR_IGUAL") == "1"
    if mac:
        malos = _sin_commit(raiz)
        rama = (_git(raiz, "rev-parse", "--abbrev-ref", "HEAD") or "").strip()
        sin_subir = (_git(raiz, "rev-list", "--count", "origin/%s..HEAD" % rama) or "0").strip()
        if malos:
            _nombrar("PARA: %d archivo(s) del programa sin commit: el Mac (GitHub) saldría SIN ellos:" % len(malos), malos)
        if sin_subir not in ("", "0"):
            print("PARA: %s commit(s) sin subir: GitHub compilaría lo de antes." % sin_subir)
        if (malos or sin_subir not in ("", "0")) and not igual:
            print("Haz commit y push de lo terminado (o TRAILER_COMPILAR_IGUAL=1 para compilar sin eso, a sabiendas).")
            return 1
        print("revisar_compilado: el Mac lleva todo lo del programa.")
        return 0
    if os.path.normcase(os.path.abspath(principal)) == os.path.normcase(os.path.abspath(raiz)):
        nuevos = [x for x in _sin_commit(raiz)]
        if nuevos:
            _nombrar("Aviso: %d archivo(s) sin commit ENTRAN en este Windows, pero no en el Mac ni en el repo hasta el "
                     "commit:" % len(nuevos), nuevos, 15)
        else:
            print("revisar_compilado: todo lo del programa está en git.")
        return 0
    # Windows desde un worktree: ¿la carpeta principal tiene algo distinto que aquí no entra?
    malos = []
    for est, ruta in _sin_commit(principal):
        a, b = os.path.join(principal, ruta), os.path.join(raiz, ruta)
        if not os.path.isfile(a):
            if os.path.isfile(b):
                malos.append(("D", ruta))
            continue
        if not os.path.isfile(b) or _md5(a) != _md5(b):
            malos.append((est, ruta))
    if malos:
        _nombrar("PARA: se compila desde un worktree (%s) y la carpeta principal tiene %d archivo(s) del programa sin "
                 "commit que aquí NO entran:" % (raiz, len(malos)), malos)
        if not igual:
            print("Revisa cuáles están terminados y haz commit de esos (CLAUDE.md > Compilar), o TRAILER_COMPILAR_IGUAL=1.")
            return 1
    print("revisar_compilado: el worktree lleva todo lo de la carpeta principal.")
    return 0


def esperados():
    """{ruta en el compilado: ruta de origen} como lo arma trailer.spec."""
    res = {}
    for g in GRUPOS:
        d = os.path.join(PROG, g)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.endswith(".py") and f not in FUERA_PY:
                res[f] = os.path.join(d, f)
    for x in CONFIG:
        res[x] = os.path.join(PROG, "config", x)
    for origen, destino in (("interfaz/qml", "qml"), ("recursos", "recursos"), ("dctl", "dctl")):
        base = os.path.join(PROG, *origen.split("/"))
        for r, _, fs in os.walk(base):
            for f in fs:
                ruta = os.path.join(r, f)
                rel = os.path.relpath(ruta, base).replace("\\", "/")
                if not _fuera(origen + "/" + rel):
                    res[destino + "/" + rel] = ruta
    return res


def despues(app):
    interno = os.path.join(app, "_internal")
    if not os.path.isdir(interno):
        interno = os.path.join(app, "Contents", "Resources") if os.path.isdir(os.path.join(app, "Contents")) else app
    faltan, distintos = [], []
    for dest, origen in esperados().items():
        d = os.path.join(interno, *dest.split("/"))
        if not os.path.isfile(d):
            faltan.append(("F", dest))
        elif os.path.getsize(d) != os.path.getsize(origen) or _md5(d) != _md5(origen):
            distintos.append(("D", dest))
    if faltan or distintos:
        _nombrar("PARA: el programa compilado no lleva %d archivo(s) y tiene %d distinto(s) de la carpeta:"
                 % (len(faltan), len(distintos)), faltan + distintos)
        return 1
    print("revisar_compilado: el compilado lleva los %d archivos del programa, iguales." % len(esperados()))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    a = sys.argv[1:]
    if a[:1] == ["antes"]:
        sys.exit(antes(mac="--mac" in a))
    if a[:1] == ["despues"] and len(a) > 1:
        sys.exit(despues(a[1]))
    print(__doc__)
    sys.exit(2)

# -*- coding: utf-8 -*-
"""
ia_origen.py - (27-dic, la persona: «que el instalador de verdad descargue las IA locales… en la carpeta que escoja») Las IA, de su página oficial a
DATOS/ia, durante la instalación. Lo usa paquete_ia.py cuando no están las piezas junto al instalador (lo normal): la lista, con cada archivo, su tamaño y
su sha256, es config/ia_origen.json (la hace compilar/ia/origenes.py desde la misma receta del paquete).

  - Cada archivo se baja a DATOS/ia/bajando, se comprueba y pasa a su sitio; lo bajado a medias sigue donde iba la próxima vez.
  - Lo que ya está en este equipo en la caché de Hugging Face, idéntico, se COPIA (no se baja otra vez), y la copia queda dentro de la carpeta elegida: nada
    de lo que use el programa vive fuera de ella.
  - Los motores (Python con PyTorch, y el de la voz) se arman aquí con sus piezas oficiales, una por una, sin instalar nada en el equipo ni abrir consolas:
    una «rueda» de Python es un zip. Se arman aparte y entran enteros; si se corta, sigue con la pieza que tocaba.
  - Las que piden una cuenta («cerrado») no se bajan; el programa funciona sin ellas y lo dice.
"""
import json
import os
import shutil
import types

import rutas

CARPETA = os.path.join(rutas.DATOS, "ia")
BAJANDO = os.path.join(CARPETA, "bajando", "origen")
REGISTRO = os.path.join(CARPETA, "origen.json")              # {id: huella} lo que ya está puesto


def lista():
    """[{id, nombre, para, carpeta, en, archivos | zips, cerrado}] o [] si esta versión no la trae."""
    try:
        with open(os.environ.get("TRAILER_IA_ORIGEN") or os.path.join(rutas.CONFIG_PROG, "ia_origen.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d["ias"] if d.get("formato") == 1 else []
    except (OSError, ValueError, KeyError):
        return []


def _piezas(ia):
    return (ia.get("ruedas") or []) + (ia.get("archivos") or []) + (ia.get("zips") or [])


def _huella(ia):
    import hashlib
    return hashlib.sha256("|".join(sorted(a.get("sha256") or str(a["tam"]) for a in _piezas(ia))).encode()).hexdigest()[:24]


def _registro():
    try:
        with open(REGISTRO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def empezado():
    """¿Las está trayendo esto? (la persona dijo que sí en el instalador): entonces el programa sigue con lo que falte (ia_propia._plan_paquete)."""
    return os.path.isfile(REGISTRO)


def _pesa(ia):
    return sum(a["tam"] for a in _piezas(ia))


def ocupa(ia):
    """El sitio que pide: lo que ocupa ya abierta y, mientras se arma, la pieza más grande todavía empacada."""
    r = ia.get("ruedas") or []
    return sum(x["abierto"] for x in r) + max([x["tam"] for x in r] or [0]) + sum(a["tam"] for a in ia.get("archivos") or []) + 2 * sum(z["tam"] for z in ia.get("zips") or [])


def _sitio(ia):
    return os.path.join(CARPETA, *ia["carpeta"].split("/"))


def puesta(ia, reg=None, paquete=()):
    """¿Está ya en la carpeta del programa? La puso esto, la puso el instalador con sus piezas, o la bajó el programa (los archivos, de su tamaño)."""
    d = _sitio(ia)
    if ia["id"] in paquete and os.path.isdir(d):
        return True
    reg = _registro() if reg is None else reg
    if ia["id"].startswith("motor"):                 # entra entero, pero puede ser el de antes (el de ia-1, sin torchvision ni scipy): ese se cambia
        return os.path.isdir(d) and reg.get(ia["id"]) == _huella(ia)
    if ia.get("zips"):                               # (lleva la versión en su carpeta, y entra entero)
        return os.path.isfile(os.path.join(d, "llama-server.exe"))
    if ia.get("ruedas") and not (reg.get(ia["id"]) == _huella(ia) or os.path.isdir(os.path.join(d, "libs")) or os.path.isdir(os.path.join(CARPETA, "libs_da3"))):
        return False
    if all(os.path.isfile(os.path.join(d, *a["nombre"].split("/"))) and os.path.getsize(os.path.join(d, *a["nombre"].split("/"))) == a["tam"] for a in ia["archivos"]):
        return True
    # en un equipo que ya las tenía (la PC de la persona, 67 GB) muchas están aligeradas, con sus pesos a 16 bits: no se bajan otra vez. En su sitio solo
    # hay carpetas enteras: lo que está a medias vive en «bajando» (lo de aquí, archivo a archivo, lleva su cuenta en REGISTRO)
    if reg.get(ia["id"]) or os.path.isdir(os.path.join(BAJANDO, ia["id"])):
        return False
    hay = sum(os.path.getsize(os.path.join(r, f)) for r, _d, fs in os.walk(d) for f in fs) if os.path.isdir(d) else 0
    return hay >= 0.45 * _pesa(ia) > 0


def de_aqui():
    """Las que van en este equipo (su nivel) y se bajan sin cuenta."""
    import paquete_ia
    n = paquete_ia.nivel()
    return [ia for ia in lista() if n in ia["en"] and not ia.get("cerrado") and _piezas(ia)] if n else []


def falta():
    import paquete_ia
    reg, paq = _registro(), set(paquete_ia._registro())
    return [ia for ia in de_aqui() if not puesta(ia, reg, paq)]


def cuanto():
    """Como paquete_ia.cuanto (compilar/CONTRATO_IAS.md, 3): lo que se bajará de internet y lo que ocupará."""
    import paquete_ia
    ias = falta()
    red = sum(_pesa(ia) for ia in ias)
    ocupan = sum(ocupa(ia) for ia in ias)
    libres = paquete_ia._libres()
    return ocupan, libres, 0, red, len(ias), len(de_aqui()), max(0, ocupan + paquete_ia.MARGEN - libres) if ocupan else 0


def _de_la_cache(ia, a):
    """El mismo archivo, si este equipo ya lo bajó con otra cosa (la caché de Hugging Face, la del oído de antes): se copia y se comprueba igual. O None."""
    if not str(ia.get("origen") or "").startswith("https://huggingface.co/") or "/resolve/" not in a["fuentes"][0]["url"]:
        return None
    from urllib.parse import unquote
    repo = "models--" + ia["origen"][len("https://huggingface.co/"):].replace("/", "--")
    suyo = unquote(a["fuentes"][0]["url"].split("/resolve/", 1)[1].split("/", 1)[1]).split("/")
    casa = os.path.expanduser("~")
    for hub in (os.environ.get("HF_HUB_CACHE"), os.path.join(casa, ".cache", "huggingface", "hub"), os.path.join(casa, ".cache", "earshot", "hf")):
        m = os.path.join(hub, repo) if hub else ""
        try:                                         # en Windows, sin permiso para enlaces, el archivo está en snapshots y no en blobs
            hay = [os.path.join(m, "blobs", a["sha256"])] + [os.path.join(m, "snapshots", x, *suyo) for x in os.listdir(os.path.join(m, "snapshots"))]
        except OSError:
            continue
        for f in hay:
            if os.path.isfile(f) and os.path.getsize(f) == a["tam"]:
                return f
    return None


class _Av:
    """Lo que ia_propia._bajar_archivo espera para contar, dicho a la ventana del instalador."""

    def __init__(self, cuenta):
        self.cuenta, self.texto = cuenta, ""
        self.parar = types.SimpleNamespace(is_set=cuenta.est.parar)      # (mientras espera a que vuelva internet, «MÁS TARDE» también se atiende)

    @property
    def hechos(self):
        return self.cuenta.hechos

    def sumar(self, n=0, forzar=False):
        import ia_propia
        import paquete_ia
        try:
            self.cuenta.sumar(n, forzar)
        except paquete_ia.Cancelado:                 # (el que baja entiende el suyo; con el otro probaría «la siguiente fuente»)
            raise ia_propia.Cancelado()


def _larga(ruta):
    """La misma ruta, sin el tope de 260 letras de Windows."""
    return "\\\\?\\" + os.path.abspath(ruta) if os.name == "nt" else ruta


def _abrir(archivo, raiz, en, fuera, av):
    """Una pieza de Python (una rueda es un zip): sus paquetes, a «en»; lo de «.data», donde lo pondría pip. Con rutas largas: algunas pasan de 260 letras."""
    import zipfile
    base = _larga(raiz)
    hechas = set()
    with zipfile.ZipFile(archivo) as z:
        for k, i in enumerate(z.infolist()):
            p = i.filename.split("/")
            if i.is_dir() or not p[-1]:
                continue
            if ".." in p or "" in p or ":" in i.filename or "\\" in i.filename:
                raise IOError("trae un nombre que no vale: %s" % i.filename[:80])
            if p[0].endswith(".data") and len(p) > 2:
                donde = {"purelib": en, "platlib": en, "data": "python", "scripts": "python/Scripts"}.get(p[1])
                if not donde or not en.startswith("python"):
                    continue
                p = p[2:]
            else:
                donde = en
            rel = donde + "/" + "/".join(p)
            if rel.startswith(tuple(fuera) or ("\0",)):
                continue
            d = os.path.join(base, *rel.split("/"))
            if os.path.dirname(d) not in hechas:
                os.makedirs(os.path.dirname(d), exist_ok=True)
                hechas.add(os.path.dirname(d))
            with z.open(i) as a, open(d, "wb") as b:
                shutil.copyfileobj(a, b, 1 << 20)
            if k % 100 == 0:
                av.sumar(0)                          # sigue dando señales de vida, y atiende el «parar»


def _ruedas(ia, obra, tmp, av, log):
    """Baja y abre cada pieza en su orden (el Python, primero), y la quita ya abierta: nunca están todas dos veces en el disco."""
    import ia_propia
    apunte = os.path.join(tmp, "abiertas.txt")
    abiertas = set()
    if os.path.isdir(obra) and os.path.isfile(apunte):
        with open(apunte, encoding="utf-8") as f:
            abiertas = set(f.read().split("\n"))
    elif os.path.isfile(apunte):
        os.remove(apunte)
    for r in ia["ruedas"]:
        if r["sha256"] in abiertas:
            av.sumar(r["tam"])
            continue
        arch = os.path.join(tmp, r["archivo"])
        ia_propia._bajar_archivo(r, arch, "", av, log)
        _abrir(arch, obra, r["en"], ia.get("fuera") or [], av)
        if r.get("python"):                          # el oficial viene cerrado a otras librerías: se le dice dónde están (como preparar_ia._armar)
            py = os.path.join(obra, "python")
            pth = next(f for f in os.listdir(py) if f.endswith("._pth"))
            with open(os.path.join(py, pth), "w", encoding="ascii") as f:
                f.write(pth[:-5] + ".zip\n.\nLib\\site-packages\nimport site\n")
        with open(apunte, "a", encoding="utf-8") as f:
            f.write(r["sha256"] + "\n")
        os.remove(arch)


class _Callado:
    """Para bajar varios a la vez: lo que llega se cuenta después, al ponerlos en su sitio."""
    hechos, texto, parar = 0, "", None

    def sumar(self, *_):
        pass


def _chicos(archivos, obra, tmp, av):
    """Los archivos pequeños, de ocho en ocho: el oído son 230 y uno por uno tardaban 3 minutos (MEDIDO), casi todo esperando la respuesta."""
    import ia_propia
    from concurrent.futures import ThreadPoolExecutor
    q = [a for a in archivos if 0 < a["tam"] < 1 << 20 and not os.path.isfile(os.path.join(_larga(obra), *a["nombre"].split("/")))]
    if len(q) < 9:
        return
    ex = ThreadPoolExecutor(8)
    try:
        for _ in ex.map(lambda a: ia_propia._bajar_archivo(a, os.path.join(tmp, a["sha256"][:20]), "", _Callado(), None), {a["sha256"]: a for a in q}.values()):
            av.sumar(0)                              # sigue dando señales de vida, y atiende el «parar»
    finally:
        ex.shutdown(wait=True, cancel_futures=True)


def _sueltos(ia, obra, tmp, av, log):
    import ia_propia
    _chicos(ia.get("archivos") or [], obra, tmp, av)
    for a in ia.get("archivos") or []:
        # (a medias, con un nombre corto: con el suyo entero dentro de «bajando», una carpeta elegida algo larga se pasaría de 260 letras)
        dest, ya = os.path.join(tmp, a["sha256"][:20]), os.path.join(_larga(obra), *a["nombre"].split("/"))
        os.makedirs(os.path.dirname(ya), exist_ok=True)
        if os.path.isfile(ya) and os.path.getsize(ya) == a["tam"]:
            av.sumar(a["tam"])
            continue
        if not a["tam"]:                             # un __init__.py vacío: no hay nada que bajar
            open(ya, "wb").close()
            continue
        c = _de_la_cache(ia, a)
        if c and not os.path.exists(dest):
            shutil.copyfile(c, dest + ".copia")
            os.replace(dest + ".copia", dest)
        ia_propia._bajar_archivo(a, dest, "", av, log)          # (si ya está entero, solo lo comprueba)
        os.replace(dest, ya)


def _una(ia, av, log):
    import ia_propia
    import paquete_ia
    final, tmp = _sitio(ia), os.path.join(BAJANDO, ia["id"])
    os.makedirs(tmp, exist_ok=True)
    if ia.get("zips"):                               # llama.cpp y sus bibliotecas de NVIDIA: a la misma carpeta
        nuevo, parte = final + ".nuevo", final + ".parte"
        shutil.rmtree(nuevo, ignore_errors=True)
        for z in ia["zips"]:
            arch = os.path.join(tmp, z["archivo"])
            ia_propia._bajar_archivo(z, arch, "", av, log)
            ia_propia._desempacar(arch, "zip", parte, None)
            for raiz, _d, fs in os.walk(parte):
                for f in fs:
                    d = os.path.join(nuevo, os.path.relpath(os.path.join(raiz, f), parte))
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    os.replace(os.path.join(raiz, f), d)
            shutil.rmtree(parte, ignore_errors=True)
    else:
        nuevo = final + ".nuevo" if ia["id"].startswith("motor") else final      # un motor entra entero, de una vez; un modelo, archivo a archivo
        if ia.get("ruedas"):
            _ruedas(ia, nuevo, tmp, av, log)
        _sueltos(ia, nuevo, tmp, av, log)
        for n, texto in (ia.get("escribe") or {}).items():
            d = os.path.join(_larga(nuevo), *n.split("/"))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            with open(d, "w", encoding="utf-8", newline="\n") as f:
                f.write(texto)
    if nuevo != final and not ia_propia._cambiar(nuevo, final):
        raise IOError("la de antes está en uso: se cambia al abrir otra vez el programa")
    shutil.rmtree(tmp, ignore_errors=True)
    reg = _registro()
    reg[ia["id"]] = _huella(ia)
    paquete_ia._escribir_json(REGISTRO, reg)


def _hay_internet():
    """¿Contesta alguna de las páginas de donde salen? (las tres a la vez no se caen: si no contesta ninguna, no hay internet)."""
    import urllib.request
    for url in ("https://huggingface.co", "https://pypi.org", "https://github.com"):
        try:
            urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "TrailerAutomatico"}), timeout=8,
                                   context=rutas.contexto_ssl()).close()
            return True
        except urllib.error.HTTPError:
            return True                              # contestó, aunque no quiera
        except Exception:
            continue
    return False


def poner(est):
    """Baja y pone todas las que faltan, con las líneas del contrato. Devuelve el texto final; paquete_ia.Fallo si no se pudo."""
    import ia_propia
    import paquete_ia as p
    ias, van = falta(), len(de_aqui())
    if not ias:
        return "%d IA listas" % van
    ocupan, _l, _a, red, _f, _v, mal = cuanto()
    if mal:
        raise p.Fallo("sin_sitio", mal, p._disco(CARPETA), "Faltan %s GB libres en %s para las IA." % (p._gb(mal), p._disco(CARPETA)))
    os.makedirs(CARPETA, exist_ok=True)
    if not empezado():                               # desde aquí, si se corta, el programa sigue solo al abrirse
        p._escribir_json(REGISTRO, {})
    est.linea("FUENTE", "internet", "")
    if not _hay_internet():                          # sin esto, cada IA esperaba minuto y medio a que volviera: media hora parada
        raise p.Fallo("sin_internet", red, len(ias), "No hay internet: las IA se bajan solas al abrir el programa.")
    cuenta, pendientes = p._Cuenta(est, red), []
    av = _Av(cuenta)
    with p._Turno(), p._Despierto():
        for k, ia in enumerate(ias):
            est.linea("IA", k + 1 + van - len(ias), van, ia["id"], ia["nombre"], ia["para"])
            cuenta.nombre, antes = ia["nombre"], cuenta.hechos
            cuenta.sumar(0, True)
            try:
                _una(ia, av, p._al_registro)
                p._estrenar(ia, types.SimpleNamespace(cuenta=cuenta, est=est))      # un motor, abierto una vez: lo mira el antivirus ahora, y si no anda se dice
            except (p.Cancelado, ia_propia.Cancelado):
                raise p.Fallo("cancelado", cuenta.hechos, red, "Las IA se quedaron a medias. Al abrir el programa, siguen donde iban.")
            except Exception as ex:
                p._al_registro("La IA %s no se pudo bajar de %s: %s" % (ia["nombre"], ia["origen"], ex))
                pendientes.append(ia)
                cuenta.hechos = antes + _pesa(ia)
                if not _hay_internet():              # se fue a mitad: lo bajado queda, y no se prueba una por una
                    raise p.Fallo("sin_internet", sum(_pesa(x) for x in falta()), len(falta()), "Se fue internet: las IA que faltan se bajan solas al abrir el programa.")
    if pendientes:
        raise p.Fallo("siguen", sum(_pesa(ia) for ia in pendientes), len(pendientes), "Falta%s %d IA por bajar: %s. Al abrir el programa sigue con ellas." % (
            "n" if len(pendientes) > 1 else "", len(pendientes), ", ".join(ia["nombre"] for ia in pendientes[:4])))
    shutil.rmtree(BAJANDO, ignore_errors=True)
    return "%d IA listas" % van

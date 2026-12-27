# -*- coding: utf-8 -*-
"""
ia_origen.py - (27-dic, la persona: «que el instalador de verdad descargue las IA locales… en la carpeta que escoja») Las IA, de su página oficial a
DATOS/ia, durante la instalación. Lo usa paquete_ia.py cuando no están las piezas junto al instalador (lo normal): la lista, con cada archivo, su tamaño y
su sha256, es config/ia_origen.json (la hace compilar/ia/origenes.py desde la misma receta del paquete).

  - Cada archivo se baja a DATOS/ia/bajando, se comprueba y pasa a su sitio; lo bajado a medias sigue donde iba la próxima vez.
  - Lo que ya está en este equipo en la caché de Hugging Face, idéntico, se COPIA (no se baja otra vez), y la copia queda dentro de la carpeta elegida: nada
    de lo que use el programa vive fuera de ella.
  - Las que piden una cuenta («cerrado») no se bajan; el programa funciona sin ellas y lo dice.
"""
import json
import os
import shutil

import rutas

CARPETA = os.path.join(rutas.DATOS, "ia")
BAJANDO = os.path.join(CARPETA, "bajando", "origen")
REGISTRO = os.path.join(CARPETA, "origen.json")              # {id: huella} lo que ya está puesto


def lista():
    """[{id, nombre, para, carpeta, en, archivos | zips, cerrado}] o [] si esta versión no la trae."""
    try:
        with open(os.environ.get("TRAILER_IA_ORIGEN") or os.path.join(rutas.CONFIG_PROG, "ia_origen.json"), encoding="utf-8") as f:
            d = json.load(f)
        lista.base = d.get("base") or ""
        return d["ias"] if d.get("formato") == 1 else []
    except (OSError, ValueError, KeyError):
        return []


def _huella(ia):
    return "|".join(sorted((a.get("sha256") or str(a["tam"]))[:16] for a in ia.get("archivos") or ia.get("zips") or []))


def _registro():
    try:
        with open(REGISTRO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _pesa(ia):
    return sum(a["tam"] for a in ia.get("archivos") or ia.get("zips") or [])


def ocupa(ia):
    """Lo que ocupa ya puesta: un motor viene empacado, y mientras se abre están las dos cosas a la vez."""
    return _pesa(ia) * (3 if ia["id"].startswith("motor_c") else 2 if ia.get("zips") else 1)


def _sitio(ia):
    return os.path.join(CARPETA, *ia["carpeta"].split("/"))


def puesta(ia, reg=None, paquete=()):
    """¿Está ya en la carpeta del programa? La puso esto, la puso el instalador con sus piezas, o la bajó el programa (los archivos, de su tamaño)."""
    d = _sitio(ia)
    if ia["id"] in paquete and os.path.isdir(d):
        return True
    if ia.get("zips"):
        import ia_propia
        ya = ia_propia._instalado().get(ia["carpeta"]) or {}
        return os.path.isdir(d) and ((_registro() if reg is None else reg).get(ia["id"]) == _huella(ia) or
                                     ya.get("huella") == ia_propia._huella(ia["zips"][0]) if len(ia["zips"]) == 1 else
                                     (_registro() if reg is None else reg).get(ia["id"]) == _huella(ia))
    if all(os.path.isfile(os.path.join(d, *a["nombre"].split("/"))) and os.path.getsize(os.path.join(d, *a["nombre"].split("/"))) == a["tam"] for a in ia["archivos"]):
        return True
    # en un equipo que ya las tenía (la PC de la persona, 67 GB) muchas están aligeradas, con sus pesos a 16 bits: no se bajan otra vez. En su sitio solo
    # hay carpetas enteras: lo que está a medias vive en «bajando» (lo de aquí, archivo a archivo, lleva su cuenta en REGISTRO)
    if (_registro() if reg is None else reg).get(ia["id"]) or os.path.isdir(os.path.join(BAJANDO, ia["id"])):
        return False
    hay = sum(os.path.getsize(os.path.join(r, f)) for r, _d, fs in os.walk(d) for f in fs) if os.path.isdir(d) else 0
    return hay >= 0.45 * _pesa(ia) > 0


def de_aqui():
    """Las que van en este equipo (su nivel) y se bajan sin cuenta."""
    import paquete_ia
    n = paquete_ia.nivel()
    return [ia for ia in lista() if n in ia["en"] and not ia.get("cerrado") and (ia.get("archivos") or ia.get("zips"))] if n else []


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
    """El mismo archivo en la caché de Hugging Face de este equipo (su nombre allí es su sha256), o None."""
    if not a.get("sha256") or not str(ia.get("origen") or "").startswith("https://huggingface.co/"):
        return None
    repo = ia["origen"][len("https://huggingface.co/"):].replace("/", "--")
    for hub in (os.environ.get("HF_HUB_CACHE"), os.path.join(rutas.CASA_DE_LA_PERSONA if hasattr(rutas, "CASA_DE_LA_PERSONA") else os.path.expanduser("~"), ".cache", "huggingface", "hub")):
        f = os.path.join(hub, "models--" + repo, "blobs", a["sha256"]) if hub else None
        if f and os.path.isfile(f) and os.path.getsize(f) == a["tam"]:
            return f
    return None


class _Av:
    """Lo que ia_propia._bajar_archivo espera para contar, dicho a la ventana del instalador."""

    def __init__(self, cuenta):
        self.cuenta, self.texto, self.parar = cuenta, "", None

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


def _una(ia, av, log):
    import ia_propia
    final = _sitio(ia)
    tmp = os.path.join(BAJANDO, ia["id"])
    os.makedirs(tmp, exist_ok=True)
    if ia.get("zips"):
        nuevo = final + ".nuevo"
        shutil.rmtree(nuevo, ignore_errors=True)
        for z in ia["zips"]:
            arch = os.path.join(tmp, z["archivo"])
            ia_propia._bajar_archivo(z, arch, lista.base, av, log)
            if len(ia["zips"]) == 1:
                ia_propia._desempacar(arch, z.get("formato") or "zip", nuevo, None)
            else:                                    # llama.cpp y sus bibliotecas de NVIDIA: a la misma carpeta
                parte = nuevo + ".parte"
                shutil.rmtree(parte, ignore_errors=True)
                ia_propia._desempacar(arch, "zip", parte, None)
                for raiz, _d, fs in os.walk(parte):
                    for f in fs:
                        d = os.path.join(nuevo, os.path.relpath(os.path.join(raiz, f), parte))
                        os.makedirs(os.path.dirname(d), exist_ok=True)
                        os.replace(os.path.join(raiz, f), d)
                shutil.rmtree(parte, ignore_errors=True)
        ia_propia._cambiar(nuevo, final)
        if ia["id"].startswith("motor"):             # el programa lo da por suyo (ia_propia.plan no lo baja otra vez)
            h = ia_propia._instalado()
            h[ia["carpeta"]] = {"huella": ia_propia._huella(ia["zips"][0]), "bytes": _pesa(ia), "archivo": ia["zips"][0]["archivo"]}
            ia_propia._guardar_instalado(h)
    else:
        for a in ia["archivos"]:
            dest, ya = os.path.join(tmp, *a["nombre"].split("/")), os.path.join(final, *a["nombre"].split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            os.makedirs(os.path.dirname(ya), exist_ok=True)
            if os.path.isfile(ya) and os.path.getsize(ya) == a["tam"]:
                av.sumar(a["tam"])
                continue
            c = _de_la_cache(ia, a)
            if c and not os.path.exists(dest):
                shutil.copyfile(c, dest + ".copia")
                os.replace(dest + ".copia", dest)
            ia_propia._bajar_archivo(a, dest, "", av, log)      # (si ya está entero, solo lo comprueba)
            os.replace(dest, ya)
    shutil.rmtree(tmp, ignore_errors=True)
    reg = _registro()
    reg[ia["id"]] = _huella(ia)
    import paquete_ia
    paquete_ia._escribir_json(REGISTRO, reg)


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
    est.linea("FUENTE", "internet", "")
    cuenta, pendientes = p._Cuenta(est, red), []
    av = _Av(cuenta)
    with p._Turno(), p._Despierto():
        for k, ia in enumerate(ias):
            est.linea("IA", k + 1 + van - len(ias), van, ia["id"], ia["nombre"], ia["para"])
            cuenta.nombre, antes = ia["nombre"], cuenta.hechos
            cuenta.sumar(0, True)
            try:
                _una(ia, av, p._al_registro)
            except (p.Cancelado, ia_propia.Cancelado):
                raise p.Fallo("cancelado", cuenta.hechos, red, "Las IA se quedaron a medias. Al abrir otra vez el instalador, siguen donde iban.")
            except Exception as ex:
                p._al_registro("La IA %s no se pudo bajar de %s: %s" % (ia["nombre"], ia["origen"], ex))
                pendientes.append(ia)
                cuenta.hechos = antes + _pesa(ia)
    if pendientes:
        raise p.Fallo("faltan_piezas", sum(_pesa(ia) for ia in pendientes), len(pendientes), "Falta%s %d IA por bajar: %s. Al abrir el programa sigue con ellas." % (
            "n" if len(pendientes) > 1 else "", len(pendientes), ", ".join(ia["nombre"] for ia in pendientes[:4])))
    shutil.rmtree(BAJANDO, ignore_errors=True)
    return "%d IA listas" % van

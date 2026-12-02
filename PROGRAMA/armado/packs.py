# -*- coding: utf-8 -*-
"""
packs.py - (1.9.39, 1-dic, la persona: «aprovecha esto, hay muchos efectos y transiciones… instálalo y aprovéchalo para
el armado y el análisis de las plantillas nuevas y actuales; tiene hasta intros» y «ya no uses transiciones genéricas,
usa esas, ni captions feos, usa esos») Los packs de efectos de DaVinci que la persona tiene (MotionVFX mWedding y
mWedding 2: transiciones, titulos y efectos de Fusion en .drfx), instalados en la carpeta de plantillas de Fusion de
DaVinci (%APPDATA%/Blackmagic Design/DaVinci Resolve/Support/Fusion/Templates). LICENCIA de la persona: viven en
E:/.../PLUGINS (en .gitignore), nunca van al repositorio ni a los instaladores; en otra PC sin el pack todo sigue con
lo de siempre (Cross Dissolve, los PNG propios).

Transiciones (Timeline item AddTransition, categoria «fusion», el nombre del .setting):
  - suave (fundido entre tomas, fotos, camara lenta, planos parecidos): «mWedding 2 Transition Blur» (desenfoque)
  - capitulo (cambio de momento): prisma con destello, alternando 03 / 04 / 07 de mWedding
  - final (al negro): «mWedding 2 Transition Dim»;  luz (destello blanco): «mWedding 2 Transition Brighten»
  Las 01/05/06/08 (acuarela, pintura, con un titulo dentro) y Kaleidoscope / Slide Frame no se usan solas.
"""
import os
import re
import zipfile

NOMBRE_PACK = "mWedding"
TRANSICIONES = {
    "suave": ["mWedding 2 Transition Blur"],
    "capitulo": ["mWedding Transition 03", "mWedding Transition 04", "mWedding Transition 07"],
    "final": ["mWedding 2 Transition Dim"],
    "luz": ["mWedding 2 Transition Brighten"],
    "negro": ["mWedding 2 Transition Dim"],
    "desaturar": ["mWedding 2 Transition Desaturation"],
}
# (de la medida de la referencia: plantilla_ref) como cambia la imagen en el corte -> el rol de la transicion
ROL_DE_CAMBIO = {"fundido": "suave", "destello": "luz", "negro": "negro", "desenfoque": "suave", "gris": "desaturar"}
_CACHE = {"drfx": None, "n": {}}


def carpetas_plantillas():
    """Donde DaVinci busca las plantillas de Fusion (usuario y todos)."""
    out = []
    if os.name == "nt":
        ap = os.environ.get("APPDATA")
        if ap:
            out.append(os.path.join(ap, "Blackmagic Design", "DaVinci Resolve", "Support", "Fusion", "Templates"))
        pd = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
        out.append(os.path.join(pd, "Blackmagic Design", "DaVinci Resolve", "Fusion", "Templates"))
    else:
        home = os.path.expanduser("~")
        out.append(os.path.join(home, "Library", "Application Support", "Blackmagic Design", "DaVinci Resolve",
                                "Fusion", "Templates"))
        out.append("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates")
    return out


def drfx():
    """Los .drfx del pack instalados (rutas)."""
    if _CACHE["drfx"] is None:
        hay = []
        for c in carpetas_plantillas():
            try:
                for f in os.listdir(c):
                    if f.lower().endswith(".drfx") and f.lower().startswith(NOMBRE_PACK.lower()):
                        hay.append(os.path.join(c, f))
            except OSError:
                pass
        _CACHE["drfx"] = hay
    return _CACHE["drfx"]


def instalado():
    if os.environ.get("TRAILER_PACKS") == "0":
        return False
    return bool(drfx())


def nombres(categoria):
    """Los nombres de un tipo («Transitions», «Titles», «Effects») que traen los packs instalados."""
    if categoria not in _CACHE["n"]:
        out = []
        for f in drfx():
            try:
                with zipfile.ZipFile(f) as z:
                    out += [x.split("/")[-1][:-8] for x in z.namelist()
                            if "/%s/" % categoria in x and x.endswith(".setting") and not x.startswith("__")]
            except Exception:
                pass
        _CACHE["n"][categoria] = sorted(set(out))
    return _CACHE["n"][categoria]


def setting(categoria, nombre):
    """El texto del .setting (macro de Fusion) de un titulo / efecto / transicion del pack, o None."""
    for f in drfx():
        try:
            with zipfile.ZipFile(f) as z:
                for x in z.namelist():
                    if "/%s/" % categoria in x and x.split("/")[-1] == nombre + ".setting":
                        return z.read(x).decode("utf-8", "replace")
        except Exception:
            pass
    return None


_VUELTA = {}


def transicion(rol):
    """El nombre de la transicion del pack para ese rol (alterna entre las del rol), o None sin pack."""
    if not instalado():
        return None
    hay = set(nombres("Transitions"))
    lista = [n for n in TRANSICIONES.get(rol) or [] if n in hay]
    if not lista:
        return None
    k = _VUELTA.get(rol, 0)
    _VUELTA[rol] = k + 1
    return lista[k % len(lista)]


def poner(item, rol, dur, posicion, alineaciones=("center", "right", "left")):
    """AddTransition con la del pack para ese rol. True si quedo puesta (si no, el que llama pone la de siempre)."""
    nombre = transicion(rol)
    if not nombre:
        return False
    for al in alineaciones:
        try:
            if item.AddTransition({"type": nombre, "category": "fusion", "position": posicion, "alignment": al,
                                   "duration": int(dur)}):
                return True
        except Exception:
            pass
    return False


def resumen():
    """Para el registro: cuantos titulos, transiciones y efectos hay."""
    if not instalado():
        return "sin pack de efectos"
    return "%s: %d transiciones, %d títulos, %d efectos" % (
        ", ".join(re.sub(r"\.drfx$", "", os.path.basename(f)) for f in drfx()), len(nombres("Transitions")),
        len(nombres("Titles")), len(nombres("Effects")))

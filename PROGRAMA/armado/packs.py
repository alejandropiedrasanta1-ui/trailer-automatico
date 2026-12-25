# -*- coding: utf-8 -*-
"""
packs.py - (1.9.39, 1-dic, la persona: «aprovecha esto, hay muchos efectos y transiciones… instálalo y aprovéchalo para
el armado y el análisis de las plantillas nuevas y actuales; tiene hasta intros» y «ya no uses transiciones genéricas,
usa esas, ni captions feos, usa esos») Los packs de efectos de DaVinci que la persona tiene (MotionVFX mWedding y
mWedding 2: transiciones, titulos y efectos de Fusion en .drfx), instalados en la carpeta de plantillas de Fusion de
DaVinci (%APPDATA%/Blackmagic Design/DaVinci Resolve/Support/Fusion/Templates). LICENCIA de la persona: viven en
PROGRAMA/plugins (en .gitignore), nunca van al repositorio ni a los instaladores; en otra PC sin el pack todo sigue con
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


# (1.9.39, la persona: «aprovecha todo el pack, desde los iconos hasta los títulos, y Date para las fechas») el papel de
# cada titulo del pack (sus textos son entradas del macro: ranuras()). Fuera: los que usan Roboto (solo Light en la PC)
TITULOS = {
    # (PROBADO en la XV: con Date 02 la fecha salia grande y el nombre chico) el nombre, lo grande
    "nombres": ["mWedding 2 Title 03", "mWedding Title 04", "mWedding Lower3rd 04", "mWedding Lower3rd 10"],
    "fecha": ["mWedding 2 Date 01"],
    "capitulo": ["mWedding 2 Title 03", "mWedding 2 Title 04", "mWedding Title 06"],
    # (18-dic) sin «mWedding Title 13»: su frase es diminuta junto a su palabra vertical, que ocupa el 70 % del alto y no
    # deja agrandarla (MEDIDO: a lo más ×1,27, la frase en ~2 % del alto: no se lee)
    "frase": ["mWedding 2 Description 01", "mWedding 2 Title 07", "mWedding 2 Description 02"],
    "gracias": ["mWedding 2 Title 06", "mWedding Title 07"],
    "final": ["mWedding 2 Date 02", "mWedding Lower3rd 05"],
    "icono": ["mWedding Add-on %02d" % k for k in range(1, 11)],
}
# (PROBADO en DaVinci: el texto de ejemplo de cada linea) que dato va en cada linea de cada titulo, en el orden de sus
# entradas de texto. MAYUSCULAS = el dato en mayusculas (como el ejemplo)
CAMPOS = {
    "mWedding 2 Date 02": ["fecha_barras", "nombres", "LUGAR"],              # 04 / 08 / 2023 · Deborah & Timothy · CIUDAD
    "mWedding Lower3rd 04": ["NOMBRES", "fecha_larga"],                       # STEPHANIE & STEWART · September 4, 2022
    "mWedding Title 04": ["palabra", "NOMBRES_LINEAS"],                       # Love · STEPHANIE / & STEWART
    "mWedding Lower3rd 10": ["NOMBRES", "SECUNDARIO"],                        # PATRICIA & JONATHAN · OUR BEAUTIFUL WEDDING
    "mWedding 2 Date 01": ["dia_mes_anio_lineas", "SECUNDARIO"],              # 28 / JUNE / 2023 · SAVE THE DATE
    "mWedding 2 Title 03": ["anio", "principal", "SECUNDARIO"],               # 2023 · Alice & Charles · CELESTIAL BOND
    "mWedding 2 Title 04": ["PRINCIPAL"],                                      # THE HOLY MATRIMONY
    "mWedding Title 06": ["palabra", "PRINCIPAL"],                            # Love · WE ARE SOULMATES
    "mWedding 2 Description 01": ["frase_comillas"],                          # «Sealing love's promise»
    "mWedding 2 Description 02": ["FRASE_COMILLAS"],
    "mWedding 2 Title 07": ["FRASE"],                                         # OUR LOVE LEADS THE WAY TO FOREVER
    "mWedding Title 13": ["palabra", "frase_comillas"],                       # Love · «The best thing to hold onto...»
    "mWedding 2 Title 06": ["principal", "SECUNDARIO"],                       # Honoring family tradition... · JOIN US...
    "mWedding Title 07": ["dia_mes_lineas", "principal"],                     # 07 / 05 · Every heart sings a song...
    "mWedding Lower3rd 05": ["fecha_puntos", "nombres"],                      # 03.08.2022 · Linda and Mark
    "mWedding 2 Intro 01": ["dia_mes", "NOMBRES", "anio", "SECUNDARIO"],     # 06 / 07 · VALERIE & THOMAS · 2023 · OUR WEDDING DAY
    "mWedding 2 Intro 02": ["SECUNDARIO", "lugar", "=Gracias por acompañarnos"],  # OUR DREAM... · Fresno · Thank you...
    "mWedding 2 Intro 03": ["secundario"],                                   # Happily ever after...
    "mWedding 2 Intro 04": ["secundario"],                                   # Our heartfelt celebration
    "mWedding 2 Intro 05": ["NOMBRES"],                                      # JULIETTE & ROBERT
    "mWedding 2 Intro 06": ["NOMBRES_LINEAS", "LUGAR"],                       # LOVE / IN / FRAMES · LOS ANGELES, CALIFORNIA
    "mWedding 2 Intro 07": [],
}
MESES = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE",
         "NOVIEMBRE", "DICIEMBRE"]


def valor(campo, datos):
    """El texto de un campo de CAMPOS con los datos del evento: {"nombres", "fecha" (date), "lugar", "principal",
    "secundario", "frase", "palabra"}."""
    import datetime
    if campo.startswith("="):                    # un texto fijo
        return campo[1:]
    f = datos.get("fecha")
    if isinstance(f, str):
        try:
            f = datetime.date.fromisoformat(f[:10])
        except ValueError:
            f = None
    base = campo.lower()
    nombres = datos.get("nombres") or datos.get("principal") or ""
    if base == "fecha_barras":
        v = f.strftime("%d / %m / %Y") if f else ""
    elif base == "fecha_puntos":
        v = f.strftime("%d.%m.%Y") if f else ""
    elif base == "fecha_larga":
        v = "%d de %s de %d" % (f.day, MESES[f.month - 1].lower(), f.year) if f else ""
    elif base == "dia_mes_anio_lineas":
        v = "%02d\n%s\n%d" % (f.day, MESES[f.month - 1], f.year) if f else ""
    elif base == "dia_mes_lineas":
        v = "%02d\n%02d" % (f.day, f.month) if f else ""
    elif base == "dia_mes":
        v = "%02d / %02d" % (f.day, f.month) if f else ""
    elif base == "anio":
        v = str(f.year) if f else ""
    elif base == "nombres_lineas":
        v = nombres.replace(" & ", "\n& ").replace(" y ", "\ny ")
    elif base in ("nombres", "lugar", "principal", "secundario", "palabra"):
        v = datos.get(base) or (nombres if base == "nombres" else "")
    elif base in ("frase", "frase_comillas"):
        v = datos.get("frase") or datos.get("principal") or ""
        if base == "frase_comillas" and v:
            v = "“%s”" % v.strip("\"“”")
    else:
        v = datos.get(base) or ""
    if campo.isupper() or campo.split("_")[0].isupper():
        return v.upper()
    if base in ("nombres", "nombres_lineas", "lugar", "principal", "secundario", "palabra", "frase", "frase_comillas"):
        import letra_cabe                            # (25-dic) ese renglón es de minúsculas en el título (muchos, manuscritos): no en MAYÚSCULAS
        v = letra_cabe.como_se_escribe(v, "script", nombres, base != "frase" and v.replace("\n", " ") == nombres, base == "lugar")
    return v


INTROS = ["mWedding 2 Intro %02d" % k for k in range(1, 8)]     # efectos: van sobre la primera toma (AddEffect)


def ranuras(nombre):
    """Las entradas de TEXTO del macro (InputN que llevan al Text de un Follower o al StyledText de un Text+), en orden."""
    t = setting("Titles", nombre) or ""
    return [i for i, _op, _s in re.findall(r'(Input\d+)\s*=\s*InstanceInput\s*\{\s*SourceOp\s*=\s*"([^"]+)",\s*'
                                            r'Source\s*=\s*"(Text|StyledText)"', t)]


def titulo(rol, dur=None):
    """El titulo del pack para ese papel (alterna), o None sin pack. (2-dic) Solo uno que sirva en un clip de `dur`
    cuadros (utilizable: sus letras instaladas y la animacion cabe); los que no, quedan en OMITIDOS."""
    if not instalado():
        return None
    hay = set(nombres("Titles"))
    lista = [n for n in TITULOS.get(rol) or [] if n in hay]
    if not lista:
        return None
    k = _VUELTA.get("t_" + rol, 0)
    _VUELTA["t_" + rol] = k + 1
    for j in range(len(lista)):
        n = lista[(k + j) % len(lista)]
        motivo = utilizable(n, dur)
        if motivo is None:
            return n
        OMITIDOS[n] = motivo
    return None


# (2-dic, VISTO en la boda: el render de 30 min falló al 5 % —«Subtitle: Could not find font: Lato: Regular», el capítulo
# con «mWedding Title 06»— y el de 3 min al 97 % —la tarjeta final de 72 cuadros con «mWedding 2 Date 02»: su
# KeyStretcher reparte una animación de 120 cuadros y pedía el cuadro 74 de una composición que acaba en el 71—; cada
# uno hizo perder el video entero y DaVinci se reiniciaba para nada) un título del pack va solo si todas sus letras están
# en el equipo y el clip dura más que su animación; si no, otro del mismo papel o el diseño propio
OMITIDOS = {}
_FUENTES = {"equipo": None}
_ESTILO_NORMAL = ("regular", "normal", "book", "roman")


def _carpetas_fuentes():
    import rutas
    return rutas.carpetas_fuentes_equipo()


def _nombres_tabla(f, base):
    """[(familia, estilo)] de la tabla «name» de la fuente que empieza en `base` (nombres 1/2 y 16/17, en inglés)."""
    import struct
    f.seek(base)
    cab = f.read(12)
    if len(cab) < 12:
        return []
    n = struct.unpack(">H", cab[4:6])[0]
    tablas = f.read(16 * n)
    for k in range(n):
        tag, _s, off, largo = struct.unpack(">4sLLL", tablas[16 * k:16 * k + 16])
        if tag != b"name":
            continue
        f.seek(off)
        d = f.read(min(largo, 1 << 20))
        _fmt, cuantos, ini = struct.unpack(">HHH", d[:6])
        vistos, ingles = {}, set()
        for j in range(cuantos):
            reg = d[6 + 12 * j:18 + 12 * j]
            if len(reg) < 12:
                break
            pid, _eid, lid, nid, ln, o = struct.unpack(">HHHHHH", reg)
            if nid not in (1, 2, 16, 17):
                continue
            s = d[ini + o:ini + o + ln]
            if pid in (0, 3):
                txt, es = s.decode("utf-16-be", "ignore"), pid == 0 or lid == 0x409
            elif pid == 1:
                txt, es = s.decode("latin-1", "ignore"), lid == 0
            else:
                continue
            if txt.strip() and (nid not in vistos or (es and nid not in ingles)):
                vistos[nid] = txt.strip()
                if es:
                    ingles.add(nid)
        pares = [(vistos.get(1), vistos.get(2)), (vistos.get(16) or vistos.get(1), vistos.get(17) or vistos.get(2))]
        return [(a, b) for a, b in pares if a and b]
    return []


def fuentes_del_equipo():
    """{(familia, estilo)} en minúsculas de todas las fuentes instaladas (Windows, la del usuario, las de Fusion)."""
    if _FUENTES["equipo"] is None:
        hay = set()
        for c in _carpetas_fuentes():
            try:
                archivos = os.listdir(c)
            except OSError:
                continue
            for a in archivos:
                if not a.lower().endswith((".ttf", ".otf", ".ttc")):
                    continue
                try:
                    with open(os.path.join(c, a), "rb") as f:
                        cab = f.read(12)
                        bases = [0]
                        if cab[:4] == b"ttcf":
                            import struct
                            cuantas = struct.unpack(">L", cab[8:12])[0]
                            bases = list(struct.unpack(">%dL" % cuantas, f.read(4 * cuantas)))
                        for b in bases:
                            for fam, est in _nombres_tabla(f, b):
                                clave = (" ".join(fam.lower().split()), " ".join(est.lower().split()))
                                hay.add(clave)
                                _FUENTES.setdefault("estilos", {}).setdefault(clave, est.strip())
                except Exception:
                    continue
        _FUENTES["equipo"] = hay
    return _FUENTES["equipo"]


def fuentes_de(texto):
    """[(familia, estilo)] que piden los Text+ de un .setting (cada «Font» con el «Style» que le sigue)."""
    out = []
    for m in re.finditer(r'\bFont\s*=\s*Input\s*\{\s*Value\s*=\s*"([^"]+)"', texto or ""):
        e = re.search(r'\bStyle\s*=\s*Input\s*\{\s*Value\s*=\s*"([^"]+)"', texto[m.end():m.end() + 600])
        par = (m.group(1), e.group(1) if e else "Regular")
        if par not in out:
            out.append(par)
    return out


def faltan_fuentes(texto):
    """Las letras que pide el título y no están en el equipo («Lato Regular»). [] si no se pudo mirar."""
    try:
        hay = fuentes_del_equipo()
    except Exception:
        return []
    if not hay:
        return []
    faltan = []
    for fam, est in fuentes_de(texto):
        f, e = " ".join(fam.lower().split()), " ".join(est.lower().split())
        if (f, e) in hay or (e in _ESTILO_NORMAL and any((f, x) in hay for x in _ESTILO_NORMAL)):
            continue
        faltan.append("%s %s" % (fam, est))
    return faltan


def cuadros_animacion(texto):
    """Lo que dura la animación del macro (el mayor SourceFrames de sus KeyStretcher), o 0."""
    vals = [float(x) for x in re.findall(r'\bSourceFrames\s*=\s*Input\s*\{\s*Value\s*=\s*([\d.]+)', texto or "")]
    return int(max(vals)) if vals else 0


def utilizable(nombre, dur=None, texto=None):
    """None si el título del pack sirve (todas sus letras en el equipo y, con la mejora 2507, su animación cabe en un
    clip de `dur` cuadros); si no, el motivo. (Apagada la 2507, un clip más corto se aceptaba alargando el rango de su
    composición en titulo_en_item: el 21-dic eso no bastó y el render falló.)"""
    texto = texto if texto is not None else setting("Titles", nombre)
    if not texto:
        return "no está en el pack"
    faltan = faltan_fuentes(texto)
    if faltan:
        return "falta la letra %s en el equipo" % ", ".join(faltan)
    # (21-dic, mejora 2507; VISTO dos veces el 21-dic: el VIDEO DRON «Failed» al 95 % con «KFS cannot get Parameter for
    # Fotogramas clave at time 110» —su tarjeta final de 92 cuadros con un título de 120, aunque el rango de la
    # composición ya llegaba a 122—) alargar la composición no siempre basta: el título va solo si su animación cabe
    # en el clip; si no, otro del mismo papel o el diseño propio
    try:
        import mejoras
        estricto = mejoras.activa(2507)
    except Exception:
        estricto = True
    if estricto and dur:
        n_anim = cuadros_animacion(texto)
        if n_anim and n_anim > int(dur):
            return "su animación (%d cuadros) no cabe en el clip de %d" % (n_anim, int(dur))
    return None


# estilo que falta -> los más parecidos, en orden (se usa el primero instalado de esa familia)
_PARECIDOS = {"regular": ["medium", "book", "light", "semibold", "bold"], "light": ["regular", "extralight", "thin"],
              "bold": ["semibold", "extrabold", "black", "medium"], "medium": ["regular", "semibold", "book"]}


def _estilo_instalado(familia, estilo):
    """Otro estilo instalado de esa familia («Light» por «Regular»), con sus mayúsculas, o None."""
    hay = fuentes_del_equipo()
    f = " ".join(familia.lower().split())
    estilos = {e for fam, e in hay if fam == f}
    if not estilos:
        return None
    e = " ".join(estilo.lower().split())
    for x in _PARECIDOS.get(e, []) + sorted(estilos):
        if x in estilos:
            return _FUENTES.get("estilos", {}).get((f, x)) or x.title()
    return None


# (25-dic) Las letras que el programa no puede repartir (rutas.EN_LUGAR_DE): {familia: {fina/gruesa: (familia, estilo, cuánto crece su Size para
# que la letra mida lo mismo, lo que se le quita al espacio entre letras para que el renglón ocupe lo mismo)}}. MEDIDO en DaVinci en el crédito
# de la intro: sin lo segundo, «UN FILM DE» se pegaba a «CINEMA PRODUCTIONS». LEMON MILK dibuja las minúsculas como mayúsculas y su pareja
# no: el texto pasa a mayúsculas
PAREJAS = {"lemon milk": {"fina": ("Outfit", "Light", 1.087, 0.012), "gruesa": ("Outfit", "ExtraBold", 1.055, 0.0)}}


def _pareja(familia, estilo):
    """Lo que va en lugar de esa letra en ESTE equipo (un valor de PAREJAS), o None si está instalada o no es de esas."""
    if not isinstance(familia, str):
        return None
    # sin estilo escrito es la gruesa: así viene «CINEMA PRODUCTIONS» en el molde
    f, e = " ".join(familia.lower().split()), " ".join((estilo if isinstance(estilo, str) else "Bold").lower().split())
    p, hay = PAREJAS.get(f), fuentes_del_equipo()
    if p is None or not hay or (f, e) in hay:
        return None
    return p["fina" if "light" in e or "thin" in e or e in _ESTILO_NORMAL else "gruesa"]


def parejas_de_letra(timeline, log=print):
    """(25-dic) En la línea ACTIVA —la copia del evento, nunca la plantilla—: cada texto de Fusion con una letra que no se puede repartir y que
    este equipo no tiene pasa a su pareja. Sin eso Fusion no procesa la composición (el crédito de la intro) y el render falla al 4 %.
    Donde la letra esté instalada no toca nada. Devuelve cuántos textos cambió."""
    if not any(_pareja(f, e) for f in PAREJAS for e in ("Light", "Regular", "Bold")):
        return 0
    n = 0
    for pista in range(1, int(timeline.GetTrackCount("video") or 0) + 1):
        for it in timeline.GetItemListInTrack("video", pista) or []:
            try:
                comps = [it.GetFusionCompByIndex(k) for k in range(1, int(it.GetFusionCompCount() or 0) + 1)]
            except Exception:
                continue
            for comp in comps:
                for tipo, pres in (("MultiText", ["Text%d." % k for k in range(1, 9)]), ("TextPlus", [""])):
                    try:
                        herrs = list((comp.GetToolList(False, tipo) or {}).values())
                    except Exception:
                        continue
                    for h in herrs:
                        for pre in pres:
                            try:
                                otra = _pareja(h.GetInput(pre + "Font"), h.GetInput(pre + "Style"))
                                if not otra:
                                    continue
                                texto, tam = h.GetInput(pre + "StyledText"), h.GetInput(pre + "Size")
                                h.SetInput(pre + "Font", otra[0])
                                h.SetInput(pre + "Style", otra[1])
                                if isinstance(texto, str) and texto != texto.upper():
                                    h.SetInput(pre + "StyledText", texto.upper())
                                h.SetInput(pre + "Size", (tam if isinstance(tam, (int, float)) else 0.08) * otra[2])
                                if otra[3]:
                                    aire = h.GetInput(pre + "CharacterSpacing")
                                    h.SetInput(pre + "CharacterSpacing", (aire if isinstance(aire, (int, float)) else 1.0) - otra[3])
                                n += 1
                            except Exception:
                                continue
    if n:
        log("«%s»: %d textos con la letra Outfit: la de la plantilla no está en este equipo." % (timeline.GetName(), n))
    return n


def arreglar_titulos(timeline, log=print):
    """(2-dic) ANTES DEL RENDER, en la línea ACTIVA (quien llama la pone): lo que haría fallar el render de un título
    de Fusion se arregla en su sitio (VISTO: 3 videos de 3 «Failed» por esto):
      - un título (composición sin MediaIn) con un KeyStretcher cuya animación pasa del final: el rango de la
        composición se alarga hasta ella (PROBADO: la tarjeta final de 72 cuadros con GlobalEnd 130 se dibuja entera);
      - una letra que el programa no reparte (LEMON MILK) y el equipo no tiene: su pareja (parejas_de_letra);
      - un Text+ con una letra que no está en el equipo: otro estilo instalado de esa familia (Lato Regular -> Light).
    Devuelve cuántos arregló."""
    rango, letra = 0, parejas_de_letra(timeline, log)
    vistas = set()
    for pista in range(1, int(timeline.GetTrackCount("video") or 0) + 1):
        for it in timeline.GetItemListInTrack("video", pista) or []:
            try:
                cuantas = int(it.GetFusionCompCount() or 0)
            except Exception:
                continue
            for k in range(1, cuantas + 1):
                try:
                    comp = it.GetFusionCompByIndex(k)
                    if comp is None:
                        continue
                    if not comp.GetToolList(False, "MediaIn"):          # un título (no transición ni efecto)
                        necesita = 0
                        for kfs in (comp.GetToolList(False, "KeyStretcher") or {}).values():
                            for campo in ("SourceEnd", "SourceFrames"):
                                try:
                                    necesita = max(necesita, int(float(kfs.GetInput(campo) or 0)))
                                except Exception:
                                    pass
                        fin = float((comp.GetAttrs() or {}).get("COMPN_GlobalEnd") or 0)
                        if necesita and fin < necesita:
                            comp.SetAttrs({"COMPN_GlobalEnd": float(necesita + 2)})
                            rango += 1
                    for t in (comp.GetToolList(False, "TextPlus") or {}).values():
                        fam, est = t.GetInput("Font"), t.GetInput("Style")
                        if not isinstance(fam, str) or not fam:
                            continue
                        est = est if isinstance(est, str) and est else "Regular"
                        if not faltan_fuentes('Font = Input { Value = "%s", },\nStyle = Input { Value = "%s", },'
                                              % (fam, est)):
                            continue
                        otro = _estilo_instalado(fam, est)
                        if otro:
                            t.SetInput("Style", otro)
                            letra += 1
                            if (fam, est) not in vistas:
                                vistas.add((fam, est))
                                log("Antes del render: la letra %s %s no está en el equipo; va %s %s." % (
                                    fam, est, fam, otro))
                except Exception:
                    continue
    if rango or letra:
        log("Antes del render: «%s»: %d títulos con su animación completa y %d textos con otra letra." % (
            timeline.GetName(), rango, letra))
    return rango + letra


EFECTOS = {
    # (la persona: «aprovecha los efectos de mWedding») solo los de LUZ (sin los que cambian el color: Film, Retro,
    # Grayscale, Old Video, Skin Retouch... la persona: «nada de color grading»)
    "luz": ["mWedding 2 Flare 01", "mWedding Light Effect", "mWedding 2 Flare 03", "mWedding Flare",
            "mWedding 2 Flare 05", "mWedding Prism Effect", "mWedding 2 Flare 02", "mWedding Light Diffuse"],
    "suave": ["mWedding Light Diffuse", "mWedding Bokeh"],
}


def _cuerpo_macro(texto):
    """(nombre del macro, texto de sus herramientas) del .setting (lo de dentro de «Tools = ordered() {...}»)."""
    m = re.search(r"Tools\s*=\s*ordered\(\)\s*\{", texto)
    i = j = m.end()
    nivel = 1
    while nivel and j < len(texto):
        if texto[j] == "{":
            nivel += 1
        elif texto[j] == "}":
            nivel -= 1
        j += 1
    cuerpo = texto[i:j - 1].rstrip().rstrip(",")
    return re.match(r"\s*(\w+)\s*=", cuerpo).group(1), cuerpo


def _rol_de_texto(defecto):
    """Que es una ranura por el texto de ejemplo que trae: fecha, anio, nombres u otro."""
    d = (defecto or "").strip()
    if re.fullmatch(r"\d{4}", d):
        return "anio"
    if re.search(r"\d", d) and (re.search(r"[/.\-·]", d) or re.search(r"(?i)jan|feb|mar|apr|may|jun|jul|aug|sep|oct|"
                                                                    r"nov|dec|ene|abr|ago|dic", d)):
        return "fecha"
    if "&" in d or re.search(r"(?i)\band\b| y ", d):
        return "nombres"
    return "texto"


NOMBRES_RANURA = ("texto estilizado", "styled text", "texto", "text")


def llenar_campos(macro, ranuras_, nombre, datos):
    """Los textos del evento en las lineas del titulo segun CAMPOS (sin el titulo en CAMPOS: llenar, por el ejemplo)."""
    campos = CAMPOS.get(nombre)
    if not campos:
        return llenar(macro, ranuras_, datos)
    n = 0
    for r, c in zip(ranuras_, campos):
        try:
            macro.SetInput(r, valor(c, datos))
            n += 1
        except Exception:
            pass
    return n


def ranuras_vivas(macro):
    """Las entradas de TEXTO del macro ya cargado en DaVinci (su nombre: «Texto estilizado» / «Styled Text»), en
    orden. (PROBADO: leer el .setting se saltaba lineas)"""
    out = []
    for i in (macro.GetInputList() or {}).values():
        a = i.GetAttrs()
        if str(a.get("INPS_Name") or "").strip().lower() in NOMBRES_RANURA:
            out.append(a.get("INPS_ID"))
    return sorted(out, key=lambda x: int(re.sub(r"\D", "", x) or 0))


def llenar(macro, ranuras_, datos):
    """Pone los textos del evento en las ranuras del macro segun lo que traen de ejemplo: la fecha en la de fecha, el
    anio en la de anio, los nombres en la de nombres y el resto (principal, secundario...) en orden en las demas.
    datos: {"principal", "secundario", "nombres", "fecha", "anio"}. Devuelve cuantas puso."""
    libres = [x for x in (datos.get("principal"), datos.get("secundario")) if x]
    n = 0
    for r in ranuras_:
        try:
            d = macro.GetInput(r)
        except Exception:
            d = ""
        rol = _rol_de_texto(d if isinstance(d, str) else "")
        v = datos.get(rol) if rol in ("fecha", "anio", "nombres") else None
        if v is None and rol == "nombres" and libres:
            v = libres.pop(0)
        if v is None and rol in ("fecha", "anio") and not datos.get(rol):
            v = ""
        if v is None:
            v = libres.pop(0) if libres else ""
        try:
            macro.SetInput(r, str(v))
            n += 1
        except Exception:
            pass
    return n


VELO = 0.4                       # lo oscuro del velo detras de los titulos del pack (0 = sin velo)
# (8-dic, la persona: «aparece una sombra en el centro cuando salen los captions») el velo era un óvalo fijo en el
# CENTRO del cuadro (0,95 x 0,5) que salía entero antes que las letras, aunque la frase fuera abajo. Ahora su forma
# es la propia letra desenfocada (Blur del macro): una sombra suave pegada a cada letra, que entra con ella y va
# donde vaya el texto. Si el Blur no se puede poner, queda el óvalo de antes.
VELO_SOMBRA = 0.6                # lo oscuro de la sombra pegada a las letras
VELO_SOMBRA_BLUR = 10            # cuánto se desenfoca la letra para hacer su sombra (px)
# (18-dic, la persona: «que los textos se lean bien»; PROBADO en DaVinci, proyecto PRUEBA TEXTOS: la frase de
# «mWedding 2 Description 01» —serif fina— sobre el vestido blanco no se leía; la letra desenfocada usada TAL CUAL de
# máscara daba una sombra casi nula: una letra fina desenfocada 14 px se queda en ~5 % de alfa) la letra desenfocada
# pasa por una BitmapMask (su alfa, High VELO_SOMBRA_ALTO: lo que pase de eso, sombra entera) con el borde difuminado
# (SoftEdge VELO_SOMBRA_BORDE): un halo oscuro y suave pegado a las letras, que entra y sale con ellas (no un óvalo ni
# una caja). (la persona, al verla con High 0,12, desenfoque 18 y 0,8: «no tan brusco las sombras»: manchas oscuras
# alrededor de la letra script; 0,5/30/0,55 ya no se veía; 0,15/10/borde 0,02/0,6 = suave y se lee sobre el encaje)
VELO_SOMBRA_ALTO = 0.15
VELO_SOMBRA_BORDE = 0.02
VELO_SOMBRA_SIN_MASCARA = (14, 0.9)   # (desenfoque, oscuro) si no hay BitmapMask: la sombra de antes
# (18-dic, la persona: «MÁS GRANDE EL TEXTO, CASI NI SE LEE») MEDIDO en DaVinci (proyecto PRUEBA TEXTOS: cada título
# sobre negro con textos de una XV, y otra vez con «Content Scale» 1,5 para saber desde dónde crece; herramienta en el
# mapa, tema pack): cuánto se agranda cada título con su «Content Scale» (la letra principal en ~5 % del alto del cuadro;
# los de letra ya grande casi no cambian) · dónde quedan sus letras a escala 1 (x0, x1, y0, y1, fracción del cuadro, y
# hacia abajo) · el punto desde el que crece (su «Content Position», y hacia abajo) · el largo de cada línea (CAMPOS) con
# que se midió: si el texto real es más largo, la caja se ensancha igual. Nunca se sale: pasado el margen se corre
# («Content Position») y, si no cabe, se achica (hasta ESCALA_TITULO_MIN). En vertical, ver agrandar()
TAMANO_TITULO = {
    "mWedding 2 Title 03":         (1.3, (0.252, 0.748, 0.313, 0.691), (0.5, 0.5), [4, 23, 22]),
    "mWedding Title 04":           (1.35, (0.139, 0.602, 0.447, 0.557), (0.5, 0.5), [12, 7]),
    "mWedding Lower3rd 04":        (1.6, (0.075, 0.351, 0.707, 0.858), (0.214, 0.785), [7, 23]),
    "mWedding Lower3rd 10":        (1.7, (0.173, 0.286, 0.731, 0.831), (0.177, 0.794), [7, 11]),
    "mWedding 2 Date 01":          (1.25, (0.398, 0.601, 0.381, 0.658), (0.5, 0.5), [9, 11]),
    "mWedding 2 Title 04":         (1.1, (0.241, 0.758, 0.469, 0.533), (0.5, 0.5), [23]),
    "mWedding 2 Description 01":   (2.4, (0.358, 0.641, 0.867, 0.891), (0.5, 0.874), [36]),
    "mWedding 2 Title 07":         (1.0, (0.157, 0.843, 0.469, 0.548), (0.5, 0.5), [34]),
    "mWedding Title 13":           (1.25, (0.416, 0.841, 0.153, 0.848), (0.5, 0.5), [12, 36]),
    "mWedding 2 Description 02":   (2.0, (0.354, 0.645, 0.849, 0.876), (0.5, 0.858), [36]),
    "mWedding 2 Title 06":         (1.1, (0.170, 0.828, 0.472, 0.549), (0.5, 0.5), [33, 7]),
    "mWedding Title 07":           (2.0, (0.322, 0.608, 0.330, 0.631), (0.5, 0.5), [2, 33]),
    "mWedding 2 Date 02":          (1.4, (0.355, 0.643, 0.467, 0.886), (0.5, 0.5), [14, 7, 9]),
    "mWedding Lower3rd 05":        (2.0, (0.130, 0.254, 0.757, 0.859), (0.192, 0.793), [10, 7]),
}
MARGEN_TITULO = (0.05, 0.06)     # (a los lados, arriba y abajo) que las letras no pasen de ahí
MARGEN_TITULO_V = (0.05, 0.08)   # en vertical (arriba y abajo, lo que tapan las apps del celular)
ESCALA_TITULO_MIN = 0.6
ESCALA_TITULO_MIN_V = 0.3        # en vertical se achica más antes que cortar las letras
ESCALAS_PUESTAS = {}             # nombre: la última escala puesta (para las pruebas)


def _largo_linea(s):
    return max([len(x) for x in str(s or "").splitlines()] or [0])


def agrandar(comp, macro, nombre, datos):
    """(18-dic) El título del pack a su tamaño legible (TAMANO_TITULO), sin que sus letras salgan del cuadro: corre su
    «Content Position» si se pasa del margen y lo achica si ni así cabe. Devuelve la escala puesta o None."""
    medida = TAMANO_TITULO.get(nombre)
    if not medida or macro is None:
        return None
    try:
        an = float(comp.GetPrefs("Comp.FrameFormat.Width") or 0)
        al = float(comp.GetPrefs("Comp.FrameFormat.Height") or 0)
    except Exception:
        an = al = 0.0
    if an <= 0 or al <= 0:                       # sin saber el cuadro: se queda como viene
        return None
    # (18-dic, MEDIDO en una línea 1080x1920, PRUEBA TEXTOS) en vertical el «mLetterbox» del título (modo llenar, 1)
    # agranda su diseño 16:9 hasta el alto: la letra guarda su tamaño respecto del alto, pero solo se ve el centro del
    # ancho del diseño (v = 31,6 %): los títulos se cortaban por los lados y los Lower3rd quedaban fuera del cuadro.
    # Todo se cuenta en el diseño 16:9: lo visible es [0,5 - v/2, 0,5 + v/2] de ancho y el alto entero
    v, (mx, my), piso = 1.0, MARGEN_TITULO, ESCALA_TITULO_MIN
    if al > an:
        mx, my = MARGEN_TITULO_V
        piso = ESCALA_TITULO_MIN_V
        try:
            cajas = list((comp.GetToolList(False, "Letterbox") or {}).values())
            llenar = all(int(c.GetInput("Mode") or 0) == 1 for c in cajas) if cajas else True
        except Exception:
            llenar = True
        if llenar:
            v = min(1.0, (an / al) * (1080.0 / 1920.0))
    lo_x, hi_x = 0.5 - v / 2 + mx * v, 0.5 + v / 2 - mx * v
    lo_y, hi_y = my, 1 - my
    esc, (x0, x1, y0, y1), (px, py), refs = medida
    ids = {}
    for i in (macro.GetInputList() or {}).values():
        a = i.GetAttrs()
        ids.setdefault(a.get("INPS_Name"), (a.get("INPS_ID"), i))
    if "Content Scale" not in ids or ids["Content Scale"][1].GetConnectedOutput() is not None:
        return None                              # sin el control (o animado): no se toca
    r = 1.0
    for campo, ref in zip(CAMPOS.get(nombre, []), refs):
        if ref:
            r = max(r, _largo_linea(valor(campo, datos)) / float(ref))
    cx, w = (x0 + x1) / 2.0, (x1 - x0) * r
    x0, x1 = cx - w / 2.0, cx + w / 2.0
    esc = max(piso, min(esc, (hi_x - lo_x) / max(w, 1e-3), (hi_y - lo_y) / max(y1 - y0, 1e-3)))

    def corrimiento(a, b, p, lo, hi):
        a, b = p + (a - p) * esc, p + (b - p) * esc
        if b - a > hi - lo:                      # ni en el piso cabe (un texto larguísimo): centrado
            return (lo + hi) / 2.0 - (a + b) / 2.0
        return (lo - a) if a < lo else (hi - b) if b > hi else 0.0
    dx, dy = corrimiento(x0, x1, px, lo_x, hi_x), corrimiento(y0, y1, py, lo_y, hi_y)
    pos = ids.get("Content Position")
    if dx or dy:
        if pos is not None and pos[1].GetConnectedOutput() is None:
            v = macro.GetInput(pos[0])
            v = [v[k] for k in sorted(v)] if isinstance(v, dict) else list(v)
            macro.SetInput(pos[0], {1: float(v[0]) + dx, 2: float(v[1]) - dy, 3: 0.0})   # (en Fusion, y hacia arriba)
        else:                                    # no se puede correr: lo que quepa desde su punto
            for a, b, p, lo, hi in ((x0, x1, px, lo_x, hi_x), (y0, y1, py, lo_y, hi_y)):
                if not lo < p < hi:                  # su punto queda fuera de lo visible: ni agrandado entra
                    return None
                if a < p:
                    esc = min(esc, (p - lo) / (p - a))
                if b > p:
                    esc = min(esc, (hi - p) / (b - p))
            esc = max(piso, esc)
    macro.SetInput(ids["Content Scale"][0], round(esc, 3))
    ESCALAS_PUESTAS[nombre] = (round(esc, 3), round(dx, 3), round(dy, 3))
    return esc


def titulo_en_item(item, nombre, datos, carpeta_tmp=None):
    """(PROBADO en DaVinci) El titulo del pack en un clip (el PNG transparente de los textos: NUNCA InsertFusionTitle-
    IntoTimeline, que lo mete en V1 empujando todo; y comp:Paste no pega desde la API): un .comp con el macro y la
    salida, importado con ImportFusionComp; la salida se conecta al macro y los textos van a sus ranuras. Devuelve el
    macro o None."""
    import tempfile
    texto = setting("Titles", nombre)
    if not texto or item is None:
        return None
    try:
        nm, cuerpo = _cuerpo_macro(texto)
        d = max(2, int(item.GetDuration() or 100))
        motivo = utilizable(nombre, d, texto)       # (2-dic) sin sus letras el render falla
        if motivo is not None:
            OMITIDOS[nombre] = motivo
            return None
        # (2-dic, VISTO: «KFS cannot get Parameter … at time 74» en una tarjeta de 72 cuadros) su KeyStretcher reparte
        # una animación de ~120 cuadros en el clip y, si el clip es más corto, pide cuadros más allá del final: el rango
        # de la composición llega hasta la animación (el render sigue siendo de d cuadros). PROBADO en DaVinci
        n_anim = cuadros_animacion(texto)
        alcance = max(d - 1, n_anim + 2)
        # (PROBADO en la XV: blanco sobre el pastel blanco no se leia) un VELO oscuro, ovalado y suave, detras del
        # titulo (como el velo de los textos propios); el clip entra y sale con un fundido corto
        velo = ("\t\tVeloMascara = EllipseMask {\n\t\t\tInputs = {\n\t\t\t\tSoftEdge = Input { Value = 0.3, },\n"
                "\t\t\t\tWidth = Input { Value = 0.95, },\n\t\t\t\tHeight = Input { Value = 0.5, },\n\t\t\t},\n\t\t},\n"
                "\t\tVelo = Background {\n\t\t\tInputs = {\n\t\t\t\tUseFrameFormatSettings = Input { Value = 1, },\n"
                "\t\t\t\tTopLeftRed = Input { Value = 0, },\n\t\t\t\tTopLeftGreen = Input { Value = 0, },\n"
                "\t\t\t\tTopLeftBlue = Input { Value = 0, },\n\t\t\t\tTopLeftAlpha = Input { Value = %.2f, },\n"
                "\t\t\t\tEffectMask = Input { SourceOp = \"VeloMascara\", Source = \"Mask\", },\n\t\t\t},\n\t\t},\n"
                "\t\tVeloMerge = Merge {\n\t\t\tInputs = {\n"
                "\t\t\t\tBackground = Input { SourceOp = \"Velo\", Source = \"Output\", },\n\t\t\t},\n\t\t},\n") % VELO
        comp_txt = ("Composition {\n\tCurrentTime = 0,\n\tRenderRange = { 0, %d },\n\tGlobalRange = { 0, %d },\n"
                    "\tTools = ordered() {\n%s,\n%s\t\tMediaOut1 = MediaOut {\n\t\t\tInputs = {\n"
                    "\t\t\t\tIndex = Input { Value = \"0\", },\n\t\t\t},\n\t\t},\n\t},\n}\n") % (
                        d - 1, alcance, cuerpo, velo if VELO > 0 else "")
        ruta = os.path.join(carpeta_tmp or tempfile.gettempdir(), "trailer_titulo_%s.comp" % re.sub(r"\W+", "_", nombre))
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(comp_txt)
        if not item.ImportFusionComp(ruta):
            return None
        comp = item.GetFusionCompByIndex(int(item.GetFusionCompCount() or 1))
        try:
            item.LoadFusionCompByName(item.GetFusionCompNameList()[-1])
        except Exception:
            pass
        macro = comp.FindTool(nm) if comp else None
        if macro is None:
            return None
        try:                                        # DaVinci deja el rango del clip al importar: otra vez el largo
            if float((comp.GetAttrs() or {}).get("COMPN_GlobalEnd") or 0) < alcance:
                comp.SetAttrs({"COMPN_GlobalEnd": float(alcance)})
        except Exception:
            pass
        llenar_campos(macro, ranuras_vivas(macro), nombre, datos)
        try:                                         # (18-dic) a un tamaño que se lea, sin salirse del cuadro
            agrandar(comp, macro, nombre, datos)
        except Exception:
            pass
        salida = comp.FindTool("MediaOut1")
        mezcla = comp.FindTool("VeloMerge")
        if mezcla is not None:
            mezcla.ConnectInput("Foreground", macro)
            try:                                    # (8-dic) la sombra sigue a las letras, no un óvalo en el centro
                velo_t = comp.FindTool("Velo")
                blur = comp.FindTool("VeloSombra") or comp.AddTool("Blur", -32768, -32768)
                if velo_t is not None and blur is not None:
                    blur.SetAttrs({"TOOLS_Name": "VeloSombra"})
                    blur.SetInput("XBlurSize", float(VELO_SOMBRA_BLUR))
                    blur.ConnectInput("Input", macro)
                    mascara = blur
                    try:                            # (18-dic) la letra desenfocada, reforzada (VELO_SOMBRA_ALTO)
                        bm = comp.FindTool("VeloLetras") or comp.AddTool("BitmapMask", -32768, -32768)
                        bm.SetAttrs({"TOOLS_Name": "VeloLetras"})
                        if bm.ConnectInput("Image", blur) is not False:
                            for k_, v_ in (("Channel", "Alpha"), ("Low", 0.0), ("High", float(VELO_SOMBRA_ALTO)),
                                           ("SoftEdge", float(VELO_SOMBRA_BORDE))):
                                bm.SetInput(k_, v_)
                            mascara = bm
                    except Exception:
                        mascara = blur
                    oscuro = float(VELO_SOMBRA)
                    if mascara is blur:                  # sin BitmapMask: la sombra de antes
                        blur.SetInput("XBlurSize", float(VELO_SOMBRA_SIN_MASCARA[0]))
                        oscuro = float(VELO_SOMBRA_SIN_MASCARA[1])
                    if velo_t.ConnectInput("EffectMask", mascara) is not False:
                        velo_t.SetInput("TopLeftAlpha", oscuro)
            except Exception:
                pass
        if salida is not None:
            salida.ConnectInput("Input", mezcla or macro)
        try:
            f = max(4, min(12, d // 6))
            item.SetFades({"FadeIn": f, "FadeOut": f})
        except Exception:
            pass
        return macro
    except Exception:
        return None


def _id_efecto(resolve, nombre):
    try:
        for e in resolve.GetEffectsList() or []:
            if e.get("name") == nombre and e.get("category") == "fusion":
                return e.get("id")
    except Exception:
        pass
    return None


def efecto(resolve, item, nombre, datos=None):
    """AddEffect de un efecto del pack (intro, luz) sobre la toma; con datos, sus textos (las intros traen nombres,
    fecha y anio). Devuelve True si quedo."""
    ide = _id_efecto(resolve, nombre)
    if not ide or item is None:
        return False
    try:
        e = item.AddEffect("fusion", ide)
        if not e:
            return False
        if datos:
            comp = e.GetFusionComp()
            macro = next((t for t in (comp.GetToolList(False) or {}).values()
                          if t.GetAttrs().get("TOOLS_RegID") in ("MacroOperator", "GroupOperator")), None) if comp else None
            if macro is not None:
                # sus lineas de TEXTO (no «Fuente» ni «Estilo», que tambien son texto), con CAMPOS o por el ejemplo
                llenar_campos(macro, ranuras_vivas(macro), nombre, datos)
        return True
    except Exception:
        return False


def efecto_de(rol):
    """El efecto del pack para ese papel (alterna), o None."""
    if not instalado():
        return None
    hay = set(nombres("Effects"))
    lista = [n for n in EFECTOS.get(rol, []) if n in hay] if rol != "intro" else [n for n in INTROS if n in hay]
    if not lista:
        return None
    k = _VUELTA.get("e_" + rol, 0)
    _VUELTA["e_" + rol] = k + 1
    return lista[k % len(lista)]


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


CARPETA_VERTICALES = "Vertical Video Overlays and Dynamic Sound Effects"


def carpetas_packs():
    """Donde viven los packs de video de la persona (PLUGINS: fuera del repo). TRAILER_PACKS_DIR, DATOS/packs (en el
    programa instalado, un enlace a PLUGINS) y, desde el codigo, la carpeta PLUGINS al lado de PROGRAMA."""
    import rutas
    # (1.9.40) la carpeta vive en PROGRAMA/plugins (la raiz solo lleva PROGRAMA y 3 INSTALADORES); PLUGINS en la raiz,
    # por si queda de antes
    out = [os.environ.get("TRAILER_PACKS_DIR") or "", os.path.join(rutas.DATOS, "packs"),
           os.path.join(rutas.PROGRAMA, "plugins"), os.path.join(os.path.dirname(rutas.PROGRAMA), "PLUGINS")]
    return [c for c in out if c and os.path.isdir(c)]


def overlays_verticales():
    """(1.9.39, la persona: «para las plantillas verticales te agregué una carpeta de overlays») [(video, sonido)] de
    «Vertical Video Overlays and Dynamic Sound Effects»: 50 quemados de pelicula en 2160x3840 sobre negro (van en
    Pantalla) y su «Film sound (N)». Sin la carpeta, []."""
    if "ov_v" in _CACHE:
        return _CACHE["ov_v"]
    out = []
    for c in carpetas_packs():
        base = os.path.join(c, CARPETA_VERTICALES)
        tr, sfx = os.path.join(base, "Transitions"), os.path.join(base, "SFX")
        if not os.path.isdir(tr):
            continue
        for f in sorted(os.listdir(tr)):
            m = re.match(r"vibrant_video_overlays_(\d+)\.mp4$", f, re.I)
            if m:
                son = os.path.join(sfx, "Film sound (%d).mp3" % int(m.group(1)))
                out.append((os.path.join(tr, f), son if os.path.isfile(son) else None))
        if out:
            break
    _CACHE["ov_v"] = out
    return out


def overlay_vertical():
    """El siguiente overlay vertical (alterna por los 50), o None."""
    lista = overlays_verticales()
    if not lista:
        return None
    k = _VUELTA.get("ov_v", 0)
    _VUELTA["ov_v"] = k + 7          # salta de 7 en 7: seguidos no se parecen
    return lista[k % len(lista)]


def resumen():
    """Para el registro: cuantos titulos, transiciones y efectos hay."""
    if not instalado():
        return "sin pack de efectos"
    return "%s: %d transiciones, %d títulos, %d efectos" % (
        ", ".join(re.sub(r"\.drfx$", "", os.path.basename(f)) for f in drfx()), len(nombres("Transitions")),
        len(nombres("Titles")), len(nombres("Effects")))

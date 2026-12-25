# -*- coding: utf-8 -*-
"""
letra_cabe.py - (25-dic, VISTO en la boda 62: «NUESTRA HISTORIA DE AMOR» cortado por los dos lados en el video de dron) Ningún texto se sale del
cuadro, y la letra manuscrita no va en mayúsculas. Lo usan todos los que ponen un texto: el diseño propio (build_trailers.disenar_titulo), los
títulos del molde (textos_plantilla), los captions (edicion_ref.png_linea) y el nombre de la intro (intro_fotos.texto_apertura).

    como_se_escribe(texto, fuente, nombres)     «NUESTRA HISTORIA DE AMOR» en Great Vibes -> «Nuestra historia de amor»
    cabe(texto, fuente, peso, tam, ancho, ...)  (texto, tam) que no se sale: medido con la letra de verdad, como mucho TOPE del ancho; si no
                                                cabe, más chico y, si así queda pequeño, en dos líneas
    ancho(texto, fuente, peso, tam, espacio)    lo que ocupa, en partes del ancho del cuadro

`tam` es el Size de Text+, que va contra el ancho del cuadro. COMPROBADO en DaVinci: el título de ese dron medía 110,5 px de cuerpo y con esta
cuenta (cuerpo_de) salen 110,3. Se prueba con herramientas/probar_letras.py, sin DaVinci.
"""
import functools

import rutas  # noqa: F401  (pone entrega/ en sys.path)
import textos_propios

TOPE = 0.84                    # lo más ancho que va un texto, en partes del cuadro
RENGLON = 0.797                # el Size de Text+ es el alto del RENGLÓN de la letra, no el de su cuerpo: por eso cada una sale de otro tamaño.
#                                MEDIDO en DaVinci: Great Vibes (renglón de 1,252 cuerpos) 0,638; FogtwoNo5 (de 1,0), 0,79-0,80 en cuatro títulos
PEQUENO = (0.030, 0.052)       # el cuerpo de la letra, en anchos del cuadro (horizontal, vertical): por debajo, mejor en dos líneas
MANUSCRITAS = ("vibes", "pacifico", "kaushan", "caveat", "script", "brush", "handwrit", "signature", "allura", "parisienne", "sacramento",
               "dancing", "calligra", "satisfy", "tangerine", "pinyon", "cursive")
SIEMPRE_ASI = {"XV", "XVI", "XVIII", "XX", "XXI", "II", "III", "IV", "VI", "VII", "VIII", "IX", "DJ"}
SEPARAN = {"·", "•", "|", "-", "—"}
ENLACES = {"y", "e", "&", "de", "del", "la", "las", "los", "el", "en", "and", "da", "do", "dos"}
DE_FRASE = {"mi", "mis", "nuestra", "nuestro", "feliz", "xv", "años", "boda", "bautizo", "graduación", "graduacion", "cumpleaños", "quince"}


def es_manuscrita(fuente):
    f = str(fuente or "").lower().replace(" ", "")
    return any(m in f for m in MANUSCRITAS)


def en_mayusculas(texto):
    """¿Va todo (o casi todo) en mayúsculas? Tres letras o más: «XV» no cuenta."""
    letras = [c for c in str(texto or "") if c.isalpha()]
    return len(letras) >= 3 and sum(c.isupper() for c in letras) >= 0.8 * len(letras)


def _pelada(p):
    return "".join(c for c in p if c.isalnum())


def _con_mayuscula(p):
    """La primera letra de la palabra en mayúscula y el resto en minúscula («¡FELIZ» -> «¡Feliz»)."""
    p = p.lower()
    i = next((k for k, c in enumerate(p) if c.isalpha()), None)
    return p if i is None else p[:i] + p[i].upper() + p[i + 1:]


def como_se_escribe(texto, fuente, nombres="", nombre=False, lugar=False):
    """Ese texto como se escribe a mano. En una letra manuscrita, todo en mayúsculas es ancho y casi no se lee; en las demás, tal cual, y lo
    que ya trae sus minúsculas también. `nombres`: los del evento, que conservan su mayúscula dentro de una frase. nombre=True: el texto es
    un nombre («ANA SOFÍA Y LUIS» -> «Ana Sofía y Luis»); lugar=True: el de un sitio («Parroquia Nuestra Señora de Guadalupe»)."""
    texto = str(texto or "")
    if not es_manuscrita(fuente) or not en_mayusculas(texto):
        return texto
    suyos = {_pelada(p).lower() for p in str(nombres or "").split()} - ENLACES - {""}
    nombre = lugar or (nombre and not any(_pelada(p).lower() in DE_FRASE for p in texto.split()))
    fuera, empieza = [], True
    for trozo in _trozos(texto):
        limpia = _pelada(trozo)
        if not limpia:                               # espacios, saltos, signos sueltos
            empieza = empieza or "\n" in trozo or trozo.strip() in (".", "·", "|", "-", "—")
            fuera.append(trozo)
            continue
        if limpia.upper() in SIEMPRE_ASI:
            fuera.append(trozo)
        elif empieza or limpia.lower() in suyos or (nombre and limpia.lower() not in ENLACES):
            fuera.append(_con_mayuscula(trozo))
        else:
            fuera.append(trozo.lower())
        empieza = trozo.rstrip()[-1:] in (".", "!", "?")
    return "".join(fuera)


def _trozos(texto):
    """El texto en palabras y separadores, en orden."""
    out, actual, es = [], "", None
    for c in texto:
        q = c.isspace()
        if es is not None and q != es:
            out.append(actual)
            actual = ""
        actual, es = actual + c, q
    return out + ([actual] if actual else [])


@functools.lru_cache(maxsize=64)
def _fuente(fuente, peso, px=200):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(textos_propios.archivo_fuente(fuente, peso), px)
    except Exception:                                # sin sus letras (una instalación rota): la cuenta con la de Pillow, y el título sale igual
        return ImageFont.load_default(px)


@functools.lru_cache(maxsize=64)
def cuerpo_de(fuente, peso="Regular"):
    """El cuerpo de esa letra por cada Size de Text+, en anchos del cuadro."""
    return RENGLON / (sum(_fuente(fuente, peso, 1000).getmetrics()) / 1000.0)


CAE = {"greatvibes": 0.0725, "fogtwono5": 0.126}      # MEDIDO en DaVinci, en cuerpos (la segunda, en seis títulos de 16:9 y 9:16: 0,124 a 0,127)


def cae(fuente, peso="Regular"):
    """Lo que DaVinci baja el texto respecto a centrar su renglón, en cuerpos de la letra: para él, un renglón empieza un cuerpo entero por
    encima de su línea base. Las letras sin medir, por esa cuenta."""
    n = "".join(c for c in str(fuente or "").lower() if c.isalnum())
    if n in CAE:
        return CAE[n]
    return max(0.0, (1.0 - _fuente(fuente, peso, 1000).getmetrics()[0] / 1000.0) / 2.0)


def cuerpos(texto, fuente, peso="Regular", espacio=1.0):
    """Lo que mide el renglón más largo, en cuerpos de la letra: lo que avanza o su tinta, si sus rabos se salen más. `espacio` es el
    CharacterSpacing de Text+: añade a cada letra (espacio - 1) x Size x ancho del cuadro (MEDIDO en DaVinci con cuatro subtítulos en 16:9 y
    9:16: 0,531 cuerpos a 1,349, los cuatro; con menos se salía «PARROQUIA NUESTRA SEÑORA DE GUADALUPE» en 9:16)."""
    f, an = _fuente(fuente, peso), 0.0
    for r in str(texto or " ").split("\n"):
        x0, _y0, x1, _y1 = f.getbbox(r)
        an = max(an, (max(f.getlength(r), x1 - x0)) / 200.0 + (espacio - 1.0) / cuerpo_de(fuente, peso) * max(0, len(r) - 1))
    return an


def ancho(texto, fuente, peso="Regular", tam=0.1, espacio=1.0):
    """Lo que ocupa el renglón más largo, en partes del ancho del cuadro."""
    return cuerpos(texto, fuente, peso, espacio) * tam * cuerpo_de(fuente, peso)


def renglon(fuente, peso="Regular", tam=0.1):
    """Lo que baja cada renglón, en partes del ANCHO del cuadro."""
    return sum(_fuente(fuente, peso).getmetrics()) / 200.0 * 1.02 * tam * cuerpo_de(fuente, peso)


def en_dos(texto, fuente, peso="Regular"):
    """Ese texto en dos renglones lo más parejos que se pueda; si hay un «y» o un «&» cerca de la mitad, se parte antes de él, y si hay un
    «·» («fecha · lugar»), ahí, y el punto sobra."""
    palabras = str(texto).split()
    mejor = None
    for i in range(1, len(palabras)):
        punto = i > 1 and palabras[i - 1] in SEPARAN
        if palabras[i] in SEPARAN or (palabras[i - 1] in SEPARAN and not punto):
            continue
        a, b = " ".join(palabras[:i - punto]), " ".join(palabras[i:])
        malo = max(ancho(a, fuente, peso), ancho(b, fuente, peso))
        if punto:
            malo *= 0.70
        elif palabras[i].lower() in ("y", "e", "&"):
            malo *= 0.80
        elif palabras[i - 1].lower() in ENLACES:     # un renglón no acaba en «de» ni en «y»
            malo *= 1.25
        if mejor is None or malo < mejor[0]:
            mejor = (malo, a + "\n" + b)
    return mejor[1] if mejor else str(texto)


def cabe(texto, fuente, peso="Regular", tam=0.1, vertical=False, espacio=1.0, crece=1.0, tope=TOPE, lineas=2):
    """(texto, tam) para que no pase de `tope` del ancho ni cuando más grande está (`crece`: lo que crece mientras se ve). `lineas`: en
    cuántas, a lo sumo, va cada renglón suyo si así no queda pequeño (con 4: «Sábado 27… · Parroquia Nuestra Señora de Guadalupe», 9:16)."""
    texto = str(texto or "")
    if not texto.strip():
        return texto, tam

    def entra(t):
        return min(tam, tam * tope / max(1e-6, ancho(t, fuente, peso, tam, espacio) * crece))
    partes, va = texto.split("\n"), entra(texto)
    hasta = lineas * len(partes)
    while va < tam and len(partes) < hasta and va * cuerpo_de(fuente, peso) < PEQUENO[1 if vertical else 0]:
        i = max(range(len(partes)), key=lambda k: ancho(partes[k], fuente, peso, tam, espacio))
        if " " not in partes[i].strip():
            break
        otras = partes[:i] + en_dos(partes[i], fuente, peso).split("\n") + partes[i + 1:]
        otro = entra("\n".join(otras))
        if otro <= 1.1 * va:
            break
        partes, va = otras, otro
    return "\n".join(partes), va

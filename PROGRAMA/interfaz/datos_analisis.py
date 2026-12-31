# -*- coding: utf-8 -*-
"""datos_analisis.py - (22-dic, la persona: «mejorar las animaciones de los análisis… de ia y oído… más impactantes y con
datos reales») Lo REAL que enseñan las escenas de «Analizar» e «IA y oído» (qml/AnalisisEscena.qml).

Dos mitades, en los dos lados del tubo:
  - En el proceso del análisis (sin Qt; se llaman con `_pagina("anotar", d, log)` de analizar_material, caras y oido):
    anotar, anotar_dia, anotar_oido, anotar_mirada, anotar_repaso, recorte, anotar_caras y anotar_personas. Mandan líneas
    «@…» que son SOLO datos para la página: ni van al registro ni a «Lo que hace ahora» (trailer_xv.SOLO_PAGINA). Solo si
    la ventana escucha (TRAILER_PAGINA=1).
        @toma ARCHIVO | {lo medido cada medio segundo, compacto, y sus tramos malos con su motivo}
        @dia | [[archivo, hora, dur, cámara, tipo, momento], …]
        @oye ARCHIVO | {…}   @mira ARCHIVO | {…}   @cara ARCHIVO | {…}   @personas | {…}
        @novios | {imagen: [x, y, ancho, alto]}      (25-dic) lo único que se contesta a pedido de la ventana: _Novios
  - En la ventana: Datos (contrato de trailer_xv._escenas: empezar, linea, terminar). linea() solo mira el principio del
    texto; todo lo demás va en SU hilo (leer, juntar, dibujar la película y las trazas en una imagen) y llega a la página
    por el buzón, en trozos: «dia», «tomas», «mira», «oido», «caras», «nombres», «cifras» y «escena» (la que toca).
Nada inventado: lo que no llega, no se manda, y la escena no lo pinta."""
import json
import math
import os
import queue
import re
import sys
import threading
import time

RELOJ = time.time          # herramientas/ver_escena.py: la hora de lo grabado
BASE = None                # ver_escena.py: la carpeta del análisis grabado (None = rutas.ANALISIS)
FORZAR = ""                # ver_escena.py --escena: solo esa escena (para mirarla), sin turnos
SALIDA = None              # ver_escena.py: dónde dibuja (None = rutas.DATOS/escenas)
PASO = 0.5                 # s por medida (analizar_material, build_trailers.PASO_CALIDAD)
# (22-dic, MEDIDO) las dos imágenes de la moviola van DE MEMORIA a la página («image://analisis/<nombre>», barra_qml):
# guardarlas y volver a leerlas eran 45 de los 60 ms de procesador de cada toma
MEMORIA = {}               # nombre -> QImage; de cada clase (lo de antes del «_») se quedan las últimas, hasta estos MB (la página ya guarda la que enseña)
GUARDA = {"pelicula": 12, "traza": 9, "oido": 9, "foto": 24, "grande": 14, "mejor": 52, "cara": 20, "mini": 18, "oye": 8, "nombre": 14, "gusto": 5, "lupa": 3}
# (26-dic, VISTO al rearmar una boda) de las de _ya, de dónde salió cada una: si su clase se llena antes de que la página la pida (54 miniaturas
# de golpe) o la página la vuelve a pedir, se lee otra vez en vez de quedar el hueco vacío
DE_ARCHIVO = {}            # nombre -> (archivo, ancho, alto)


def leer_foto(ruta, ancho=0, alto=0):
    """La imagen de ese archivo, derecha y sin pasar de ese ancho y ese alto; None si no se puede leer."""
    from PySide6.QtCore import QSize, Qt
    from PySide6.QtGui import QImage, QImageReader
    r = QImageReader(ruta)
    r.setAutoTransform(True)
    s, tope = r.size(), QSize(ancho or 16384, alto or 16384)
    if s.width() > tope.width() or s.height() > tope.height():
        r.setScaledSize(s.scaled(tope, Qt.KeepAspectRatio))
    im = r.read()
    return None if im.isNull() else im if im.format() == QImage.Format_RGB32 else im.convertToFormat(QImage.Format_RGB32)


def la_imagen(nombre):
    """La de image://analisis/<nombre>: de memoria o, si ya se fue, otra vez de su archivo. None si no es de aquí."""
    im = MEMORIA.get(nombre)
    return leer_foto(*DE_ARCHIVO[nombre]) if im is None and nombre in DE_ARCHIVO else im


_B62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_DE62 = {c: i for i, c in enumerate(_B62)}
CELDAS = 240               # como mucho estas medidas por toma en la línea (una toma de 20 min trae 2.400)

# Los límites con los que el ARMADO deja fuera un medio segundo por lo medido (build_trailers.Planificador.vista). Aquí
# solo los que no dependen de las demás tomas; `python datos_analisis.py` avisa si allá cambian
LIMITES = {"BARRIDO_MAX": 4.5, "TEMBLOR_MAX": 2.6, "OSCURA_MAX": 0.07, "QUEMADO_MAX": 0.20, "ENFOQUE_CAIDA": 0.40,
           "ARRANQUE_PAN": 1.6, "ARRANQUE_TEMBLOR": 1.3, "ARRANQUE_FIRME_S": 1.5, "ARRANQUE_MAX_S": 6.0,
           "PARADA_MAX_S": 3.0, "SACUDIDA_X": 3.0, "SACUDIDA_MIN": 1.3}
MOTIVO = {"M": "movida", "O": "oscura", "Q": "luces reventadas", "D": "desenfocada", "A": "acomodando la cámara",
          "S": "un tirón", "P": "al piso o sin gente", "L": "ladeada", "I": "no sirve", "T": "algo delante",
          "J": "no le gustó al juez"}
# (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») cada cosa, con su dibujo (piezas.icono)
ICONO_MOMENTO = {"M": "pincel", "I": "iglesia", "F": "fiesta"}
CORONA = {"boda": "anillos", "xv": "tiara"}


def _aparato(camara):
    """Con qué se grabó, en un dibujo: el dron, un celular o una cámara."""
    c = str(camara or "")
    if re.search(r"\bdji\b|mavic|dron", c, re.I) and not re.search(r"osmo|pocket|action|ronin", c, re.I):
        return "dron"
    if re.search(r"iphone|samsung|galaxy|\bsm-|xiaomi|redmi|\bpoco\b|huawei|honor|motorola|\bmoto\b|pixel|oppo|realme|\bvivo\b|oneplus|infinix|tecno",
                 c, re.I) or re.match(r"\d{4,}[A-Z]\w*$", c):      # («25080RABDG»: así se llaman los Xiaomi)
        return "celular"
    return "video"


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


# ================================================================== en el proceso del análisis: las líneas «@»
def escuchan():
    """¿Hay una página de trabajo al otro lado? (trailer_xv pone TRAILER_PAGINA=1; las pruebas por consola, no.)"""
    return os.environ.get("TRAILER_PAGINA") == "1"


def _num(v, defecto=0.0):
    return float(v) if isinstance(v, (int, float)) and v == v else defecto


def _mediana(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0.0


def _empaca(xs, tope, k, junta=max):
    """La lista en k letras (0-61 de `tope`); cada casilla junta las suyas."""
    n = len(xs)
    if not n or tope <= 0:
        return ""
    k = min(k, n)
    out = []
    for i in range(k):
        tr = xs[i * n // k:max(i * n // k + 1, (i + 1) * n // k)]
        v = junta(tr) if junta is not None else sum(tr) / len(tr)
        out.append(_B62[max(0, min(61, int(round(61.0 * v / tope))))])
    return "".join(out)


def motivos_medidos(d):
    """La letra del motivo de cada medio segundo que NO sirve por lo medido («» = sirve): movida, oscura, luces
    reventadas, un tirón, desenfocada y, al principio y al final, mientras se acomoda la cámara."""
    v = d.get("vista") or {}
    nit = [_num(x) for x in v.get("nit") or []]
    n = len(nit)
    if not n:
        return []
    L = LIMITES
    quem = [_num(x) for x in v.get("quem") or []] + [0.0] * n
    pan = [math.hypot(_num(x[0]), _num(x[1])) if isinstance(x, (list, tuple)) and len(x) > 1 else 0.0
           for x in v.get("pan") or []] + [0.0] * n
    tem = [_num(x) for x in d.get("temblor") or []] + [0.0] * n
    luz = [_num(x[0], 0.3) if isinstance(x, (list, tuple)) and x else 0.3 for x in d.get("color") or []] + [0.3] * n
    ref = _mediana([x for x in nit if x > 0])
    med_t = _mediana(tem[:n])
    out = []
    for i in range(n):
        cerca = max(nit[max(0, i - 4):i + 5])
        out.append("O" if luz[i] < L["OSCURA_MAX"] else "Q" if quem[i] >= L["QUEMADO_MAX"]
                   else "M" if pan[i] > L["BARRIDO_MAX"] or tem[i] > L["TEMBLOR_MAX"]
                   else "S" if n >= 8 and tem[i] > max(L["SACUDIDA_X"] * med_t, L["SACUDIDA_MIN"])
                   else "D" if cerca >= 0.4 * ref and nit[i] < L["ENFOQUE_CAIDA"] * cerca else "")
    firme = [pan[i] <= L["ARRANQUE_PAN"] and tem[i] <= L["ARRANQUE_TEMBLOR"] and not out[i] for i in range(n)]
    seg = max(1, int(round(L["ARRANQUE_FIRME_S"] / PASO)))
    for orden, tope in ((list(range(n)), L["ARRANQUE_MAX_S"]), (list(range(n - 1, -1, -1)), L["PARADA_MAX_S"])):
        k = next((k for k in range(min(n, int(tope / PASO))) if len(orden[k:k + seg]) == seg
                  and all(firme[j] for j in orden[k:k + seg])), 0)
        for i in orden[:k]:
            out[i] = out[i] or "A"
    return out


def tramos_medidos(d):
    """[[desde, hasta, letra]] de lo que no sirve, en segundos; los pegados del mismo motivo van juntos."""
    out = []
    for i, m in enumerate(motivos_medidos(d)):
        if m and out and out[-1][2] == m and abs(out[-1][1] - i * PASO) < 1e-6:
            out[-1][1] = (i + 1) * PASO
        elif m:
            out.append([i * PASO, (i + 1) * PASO, m])
    return out


def _volumen(d):
    """El volumen medido de un video, en letras (0 = -60 dB o menos)."""
    return _empaca([max(0.0, min(60.0, _num(x, -60.0) + 60.0)) for x in d.get("audio") or []], 60.0, CELDAS)


def _tam(ruta):
    """Lo que pesa un archivo (0 si no está): con su nombre, dice cuál es su carpeta de cuadros (_Cuadros.suyas)."""
    try:
        return os.path.getsize(ruta or "")
    except OSError:
        return 0


def cambios_de_nombre(base=None):
    """De dónde viene cada nombre (nombres.json: cada cambio con su fecha): {ruta de ahora: la de antes} y, por si la carpeta
    del evento se movió después, {nombre de ahora: el de antes}."""
    import rutas
    por_ruta, por_nombre = {}, {}
    try:
        with open(os.path.join(base or BASE or rutas.ANALISIS, "nombres.json"), encoding="utf-8") as f:
            for e in json.load(f):
                for a, z in e.get("cambios") or ():
                    if os.path.basename(a) != os.path.basename(z):
                        por_ruta[os.path.normcase(z)] = a
                        por_nombre[os.path.basename(z)] = os.path.basename(a)
    except Exception:
        pass
    return por_ruta, por_nombre


def nombres_de_antes(ruta, cambios):
    """Los nombres que ha llevado un archivo, del más nuevo al más viejo. (El programa renombra al armar, y a veces dos veces:
    los cuadros y lo que dijo la IA se quedan con el nombre que tenía cuando lo miró)"""
    por_ruta, por_nombre = cambios
    out, r, aqui = [], ruta or "", os.path.normcase(ruta or "") in por_ruta
    while r and len(out) < 6:
        a = por_ruta.get(os.path.normcase(r)) if aqui else por_nombre.get(os.path.basename(r))
        n = os.path.basename(a or "")
        if not n or n in out or n == os.path.basename(ruta):
            break
        out.append(n)
        r = a if aqui else os.path.join(os.path.dirname(r), n)
    return out


def toma_de(d):
    """El JSON de «@toma»: lo medido de un video, compacto."""
    v = d.get("vista") or {}
    nit = [_num(x) for x in v.get("nit") or []]
    col = [x for x in d.get("color") or [] if isinstance(x, (list, tuple)) and len(x) >= 6]
    dur = _num(d.get("dur"))
    malos = tramos_medidos(d)
    r = {"h": str(d.get("hora") or "")[:19], "c": str(d.get("camara") or "")[:24], "d": round(dur, 2),
         "t": str(d.get("tipo") or "video"), "v": 0 if d.get("horizontal", True) else 1,
         "q": _empaca(nit, max(nit or [0.0]), CELDAS, None), "p": _empaca([_num(x) for x in d.get("temblor") or []], 5.0, CELDAS),
         "l": _empaca([_num(x[0]) for x in col], 1.0, CELDAS, None), "s": _volumen(d),
         "x": [[round(a, 1), round(min(b, dur or b), 1), m] for a, b, m in malos][:60],
         "b": round(max(0.0, dur - sum(min(b, dur or b) - a for a, b, _m in malos)), 1), "z": _tam(d.get("ruta")),
         "o": int(_num(d.get("girar")))}
    if col:                                          # el tono de la luz (los grises de la imagen): R, G y B
        for k, letra in ((3, "r"), (4, "g"), (5, "a")):
            r[letra] = _empaca([_num(x[k]) for x in col], 1.0, CELDAS, None)
    if d.get("ancho") and d.get("alto"):
        r["f"] = "%d×%d" % (int(d.get("ancho_visto") or d["ancho"]), int(d.get("alto_visto") or d["alto"]))
    if d.get("fps"):
        r["i"] = int(round(_num(d["fps"])))
    return r


def _nota(v):
    """La nota (1 a 10) que la IA le puso a un cuadro de «@mira», o 0 si no la hay (lo analizado antes de la 2555)."""
    return int(v[4]) if len(v) > 5 else 0


def _frase(v):
    """Lo que la IA dijo que se ve en ese cuadro, o «»: con la primera en mayúscula, sin punto final y en dos líneas (en 960
    de un evento la más larga tenía 59 letras; una más larga se corta entre palabras)."""
    f = str(v[5]).strip().rstrip(".") if len(v) > 5 else ""
    if len(f) > 64:
        f = f[:63].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return f[:1].upper() + f[1:]


_INGLES = re.compile(r"\b(the|and|with|at|of|from|behind|wom[ae]n|m[ae]n|people|view|side|bride|groom|couple|girl|boy|standing|sitting|holding|wearing|walking|"
                     r"dancing|looking|smiling|guests)\b", re.I)
_ESPANOL = re.compile(r"\b(el|la|los|las|un|una|del?|con|en|y|al|frente|novi[oa]s?|mujer|hombre|personas?)\b", re.I)


def _en_ingles(f):
    """¿La IA contestó en inglés? (VISTO: una de 1.118 frases de una boda, «Groom and bride at the altar, side view»)"""
    return len(_INGLES.findall(str(f))) >= 2 and not _ESPANOL.search(str(f))


# (24-dic, la persona: «menos texto es mejor») lo que la IA vio, como un subtítulo: siete palabras y que se entienda. Con estas no puede
# acabar («…frente al», «…rodeada de»). Afinado con 1.700 frases de una boda y tres XV
SUBTITULO = 7
_COLGADAS = frozenset("""a al ante bajo con contra de del desde durante e el en entre es está están estando frente fue ha hacia hasta junto la las le les lo los más
    mientras muy ni o para pero por porque que se sin sobre su sus también tras tu tus u un una unas unos y ya luego rodeada rodeado rodeadas rodeados cerca alrededor
    través sosteniendo mirando usando llevando mostrando tapando haciendo apuntando enfocando observando poniendo cortando cargando lanzando recibiendo tomando
    levantando tocando viendo dos tres varias varios algunas algunos otra otro otros otras gran parte cada como cuando donde quien ella primer primera junta juntos
    """.split())
_ACORTA = ((re.compile(r"\b(?:la |el |una? )?(novia|novio)(?: de blanco)?( de espaldas)? y (?:la |el |una? )?(?!\1\b)(?:novio|novia)\b", re.I), r"los novios\2"),
           (re.compile(r"\b(\w{4,}) y (?:la |el )?\1\b", re.I), r"\1"),
           (re.compile(r"\b(festejada|chica|novia|joven) de (?:quince|XV|15) años\b", re.I), r"\1"),
           (re.compile(r"\bfestejada y (?:la |una )?quinceañera\b|\bquinceañera y (?:la )?festejada\b", re.I), "festejada"),
           (re.compile(r"^(?:una |la )?pareja de (?=la |los )", re.I), ""),
           (re.compile(r"^(?:detalles? de(?:l)? (?:los |las |la |el )?|primer plano de(?:l)? |vista (?:aérea |de lejos )?de(?:l)? )", re.I), ""),
           (re.compile(r"\best(?:á|án) (?:de pie |parad[ao]s )?(?=(?:en|frente|junto|con|de|bajo|entre|sobre|sentad\w+|cerca|rodead\w+)\b)", re.I), ""),
           (re.compile(r"\bde pie (?=(?:en|frente|junto|bajo|entre)\b)", re.I), ""),
           (re.compile(r"\bpista de baile\b", re.I), "pista"))


def _subtitulo(frase, tope=SUBTITULO):
    """La frase de la IA en siete palabras como mucho, cortada por su sentido: nunca a media palabra ni en «…de la»."""
    f = re.sub(r"\s+", " ", str(frase or "")).strip().rstrip(".… ")
    for que, por in _ACORTA:
        f = que.sub(por, f).strip()
    ws = f.split()
    if len(ws) > tope:                               # lo que va detrás de una coma se queda fuera
        ws = ws[:next((i + 1 for i, w in enumerate(ws[:tope]) if i >= 2 and w[-1] in ",;:"), tope)]
        while len(ws) > 2 and (ws[-1].lower().strip(",;:") in _COLGADAS or ws[-1].lower() == "lado" and ws[-2].lower() == "al"):
            ws.pop()
    f = " ".join(ws).rstrip(" ,;:")
    return f[:1].upper() + f[1:]


# (24-dic) y de lo que se dijo en una toma, UNA frase: la más sentida, que se entienda sola
_SENTIDA = re.compile(r"\b(?:am(?:o|or|arte|ar|amos|ad[oa]s?)|te quiero|quiero|siempre|vidas?|dios|señor|jesús|bendi\w*|bendec\w*|felic\w*|feliz|felices|gracias|coraz[oó]n|corazones|"
                      r"espos[oa]s?|promet\w*|hij[oa]s?|juntos|etern\w*|matrimonio|elijo|elegir|familia|sueñ\w*|hermos\w*|brind\w*|copa|salud|novi[oa]s|quince\w*|orgullos\w*|"
                      r"alegr[ií]a|respetar\w*|cielo|lado|abrazos|especial|homenaje)\b", re.I)
_MULETA = re.compile(r"\b(?:pues|entonces|verdad|este|ahí|okay|ok|bueno|digamos|o sea|a la una|a las dos)\b|\d", re.I)
_ARRASTRA = frozenset("que y porque pero mientras ya pues entonces como donde cuando si sí a de en con por para del al e o ni sea sino".split())
_TRAS_Y = frozenset("te me nos los les lo yo hoy prometo juro siempre tú nunca".split())
_DICE_QUE = frozenset("quiero sepas saber sabe dice digo pido espero deseo supe sé aprendí sueño creo decir juro prometo para hasta haz pedir pedimos queremos vez".split())
_NO_ACABA = _COLGADAS | frozenset("me te nos ahora hoy tan".split())


def _cita(pasajes, tope=8, vale=2.4):
    """De todo lo que se dijo en una toma, la frase que se enseña: de 3 a 8 palabras. -> (qué es, [palabras], desde qué segundo, hasta cuál)
    o None si nada se entiende solo (Whisper corta por donde respiran, no por donde acaba la frase)."""
    va = None
    for p in pasajes:
        for q0, q1, texto in p[4]:
            ws = texto.split()
            pel = [re.sub(r"[^\w]", "", w).lower() for w in ws]
            corta = lambda i: ws[i - 1][-1] in ".,;:?!…"
            sale = [i for i in range(len(ws)) if i == 0 or corta(i) or pel[i - 1] in ("porque", "pero") or pel[i - 1] == "que" and (i == 1 or pel[i - 2] in _DICE_QUE)
                    or pel[i - 1] == "y" and (pel[i] in _TRAS_Y or pel[i][-4:] in ("arte", "erte", "irte"))]
            for a in sale:
                nueva = not a and not ws[0][0].islower() or a and ws[a - 1][-1] in ".?!…"      # empieza oración
                for b in range(a + 3, min(len(ws), a + tope) + 1):
                    if not (b == len(ws) or corta(b)) or pel[b - 1] in _NO_ACABA or pel[b - 1] == "siempre" and pel[b - 2] in _COLGADAS:
                        continue
                    t = " ".join(ws[a:b])
                    v = (2.0 * min(3, len({x.lower() for x in _SENTIDA.findall(t)})) + (1.2 if nueva else 0.0 if a else -2.0)
                         + (0.9 if ws[b - 1][-1] in ".?!…" else 0.5 if b == len(ws) else 0.0) + 0.25 * min(b - a, 7) - (1.6 if pel[a] in _ARRASTRA else 0.0)
                         - (2.0 if _MULETA.search(t) else 0.0) - 0.5 * t.count(",") - (0.5 if a and not corta(a) else 0.0))
                    if v >= vale and (va is None or v > va[0]) and not _en_ingles(t):
                        va = (v, ws[a:b], q0 + (q1 - q0) * a / len(ws), q0 + (q1 - q0) * b / len(ws), p[0])
    if va is None:
        return None
    ws = va[1]
    if ws[0][0] in "¿¡" and ws[-1][-1] not in "?!":
        ws[0] = ws[0][1:]
    if ws[-1][-1] in "?!" and ws[0][:1] not in "¿¡":
        ws[-1] = ws[-1][:-1]
    k = 1 if ws[0][:1] in "¿¡" else 0
    ws[0] = ws[0][:k] + ws[0][k:k + 1].upper() + ws[0][k + 1:]
    ws[-1] = ws[-1].rstrip(".,;:…")
    return va[4], ws, va[2], va[3]


def _linea(que, nombre, dato):
    return "  @%s%s | %s" % (que, " " + nombre if nombre else "", json.dumps(dato, ensure_ascii=False, separators=(",", ":")))


_DICHAS = set()            # los videos que este proceso ya mandó con «@toma»: su volumen ya está en la página


def anotar(d, log):
    """Un archivo recién medido (analizar_material): su línea «@toma» (de una foto, solo su hora y su cámara). Nunca
    falla ni frena (1,2 ms por video, medido)."""
    try:
        if escuchan():
            _Novios.en_marcha(log)
        if escuchan() and d and not d.get("error"):
            _DICHAS.add(_nom(d))
            log(_linea("toma", _nom(d), toma_de(d) if d.get("tipo") != "foto" else
                       {"h": str(d.get("hora") or "")[:19], "c": str(d.get("camara") or "")[:24], "d": 0, "t": "foto"}))
    except Exception:
        pass


def _nom(d):
    return d.get("nombre") or os.path.basename(str(d.get("ruta")))


def anotar_dia(items, log):
    """Todo el evento de una vez («@dia»): cada archivo con su hora, lo que dura, su cámara y, ya clasificado, su momento."""
    try:
        if escuchan():
            _Novios.en_marcha(log)
            cambios = cambios_de_nombre()
            log(_linea("dia", "", [[d.get("nombre") or "", str(d.get("hora") or "")[:19], round(_num(d.get("dur")), 1),
                                    str(d.get("camara") or "")[:24], str(d.get("tipo") or ""), str(d.get("momento") or ""),
                                    d.get("nombre_original") or "", nombres_de_antes(d["ruta"], cambios), _tam(d["ruta"]),
                                    int(d.get("reloj") == "dudoso"), int(_num(d.get("girar")))]
                                   for d in items if not d.get("error") and d.get("ruta")]))
    except Exception:
        pass


OYE = ("risas", "aplausos", "vitores", "llanto", "habla", "musica", "campanas")


def anotar_oido(d, log):
    """Lo que el oído oyó en una toma, ventana a ventana («@oye»: una letra por ventana y sonido)."""
    try:
        o = d.get("oido") or {}
        if escuchan() and not o.get("error") and any(o.get(g) for g in OYE):
            log(_linea("oye", _nom(d), dict(
                {"p": _num(o.get("paso"), 4.0), "d": round(_num(d.get("dur")), 1)},
                **({} if _nom(d) in _DICHAS else {"s": _volumen(d)}),      # lo de otro día: la onda va con lo que se oye
                **{g: _empaca([_num(x) for x in o.get(g) or []], 1.0, 400) for g in OYE if any(_num(x) >= 0.05 for x in o.get(g) or [])})))
    except Exception:
        pass


def _como_es(texto):
    """Lo que la IA vio, dicho como es en este evento: en una XV no hay novia ni boda (metadatos.sin_novios)."""
    try:
        import metadatos
        if metadatos._tipo_evento() == "boda":       # (y en una boda no hay quinceañera: VISTO «zapatos de quinceañera»)
            return re.sub(r"\b(?:chica|joven|niña|mujer) (?:de )?XV años\b|\bXV años\b|\bquinceañera\b|\bfestejada\b", "novia", texto, flags=re.I)
        return metadatos.sin_novios(texto)
    except Exception:
        return texto


def anotar_mirada(d, log):
    """Lo que la IA contestó de cada cuadro de una toma («@mira»: segundo, momentos clave, si sirve, por qué no y, en lo
    analizado con la pregunta de editor —2555, ia["instantes_dicho"]—, su nota del 1 al 10 y qué ve)."""
    try:
        ia = d.get("ia") or {}
        inst = [x for x in ia.get("instantes") or [] if len(x) >= 3][:420]
        if escuchan() and inst:
            filas = [[round(_num(x[0]), 1), ",".join(str(e) for e in x[1])[:60], -1 if x[2] is None else int(bool(x[2])),
                      str(x[3])[:20] if len(x) > 3 else ""] for x in inst]
            dicho = ia.get("instantes_dicho") or {}
            for f, x in zip(filas, inst):
                q = dicho.get("%.1f" % _num(x[0]))
                if f[2] != -1 and q and len(q) > 1 and _num(q[0]) > 0 and str(q[1] or "").strip():
                    f += [int(_num(q[0])), _como_es(str(q[1]).strip())[:90]]
            log(_linea("mira", _nom(d), {"d": round(_num(d.get("dur")), 1), "i": filas}))
    except Exception:
        pass


def anotar_voz(it, datos, log):
    """(23-dic, mejora 2822) Lo que se dijo en una toma («@voz»): sus pasajes —o, si nadie habla de corrido, sus frases— con
    el segundo de cada oración y sus palabras, tal como quedan guardados (escenas_ia._con_voz)."""
    if not escuchan() or not _mejora(2822):
        return
    ps = [[str(f.get("tipo") or ""), round(_num(f.get("ini")), 1), round(_num(f.get("fin")), 1), int(_num(f.get("palabras"))),
           [[round(_num(o[0]), 1), round(_num(o[1]), 1), str(o[3])[:200]] for o in f["oraciones"][:14] if len(o) > 3]]
          for f in datos.get("pasajes") or [] if f.get("oraciones")]
    ps = ps or [[str(f.get("tipo") or ""), round(_num(f.get("ini")), 1), round(_num(f.get("fin")), 1), len(str(f.get("texto")).split()),
                 [[round(_num(f.get("ini")), 1), round(_num(f.get("fin")), 1), str(f.get("texto"))[:200]]]]
                for f in datos.get("frases") or [] if f.get("texto")]
    log(_linea("voz", _nom(it), {"d": round(_num(it.get("dur")), 1), "p": ps[:6]}))


def anotar_gusto(d, n, total, log):
    """(23-dic, mejora 2824) Las notas que la IA de las tomas acaba de poner a un video («@gusto»: qué tan bonito es y cuánta
    emoción hay en las caras, cada tantos segundos)."""
    x = d.get("ia_tomas") or {}
    notas, emo = x.get("nota") or [], x.get("emo") or []
    if not escuchan() or not _mejora(2824) or d.get("tipo") == "foto" or not any(v is not None for v in notas):
        return
    log(_linea("gusto", _nom(d), {"k": n, "n": total, "p": _num(x.get("paso"), 2.0), "b": [None if v is None else round(_num(v), 2) for v in notas[:240]],
                                  "e": [round(_num(v), 2) for v in emo[:240]]}))


def anotar_repaso(items, log):
    """Un evento YA analizado que se vuelve a armar (analizar_material.repaso_ia): lo que la IA y el oído ya saben de cada
    video, para que el mural, el oído y las cifras salgan enteros (50 videos: 60 KB en 11 ms, medido)."""
    for d in items or []:
        if d.get("tipo") != "foto" and d.get("ruta") and not d.get("error"):
            anotar_mirada(d, log)
            anotar_oido(d, log)


# ---- las caras: un recorte chico de la mejor cara de cada persona en cada archivo (caras._mirar / caras.reconocer)
RECORTE = 168              # px de lado


def _carpeta_caras():
    """Con los cuadros guardados del análisis: «Borrar caché» (limpieza, «cuadros_ia») también se los lleva."""
    import rutas
    return os.path.join(BASE or rutas.ANALISIS, "cuadros", "_caras")


def recorte(guarda, i, img, cara):
    """guarda: {i: (alto, jpg)} de un archivo; se queda la cara más grande de la persona i. img: RGB (alto, ancho, 3);
    cara: (x, y, ancho, alto, …) en puntos de la imagen (caras.detectar)."""
    try:
        if not escuchan() or (i in guarda and guarda[i][0] >= cara[3]):
            return
        import io
        from PIL import Image
        h, w = img.shape[:2]
        lado = 1.55 * max(cara[2], cara[3])
        cx, cy = cara[0] + cara[2] / 2.0, cara[1] + cara[3] * 0.46
        lado = min(lado, w, h)
        x0, y0 = min(max(0.0, cx - lado / 2.0), w - lado), min(max(0.0, cy - lado / 2.0), h - lado)
        im = Image.fromarray(img[int(y0):int(y0 + lado), int(x0):int(x0 + lado)]).resize((RECORTE, RECORTE), Image.BILINEAR)
        b = io.BytesIO()
        im.save(b, "JPEG", quality=86)
        guarda[i] = (float(cara[3]), b.getvalue())
    except Exception:
        pass


def _nombre_recorte(huella):
    """El archivo del recorte sale de la HUELLA de la cara (caras.json, 4 decimales): sigue siendo el suyo aunque el
    video se renombre o cambie de tamaño al escribirle los metadatos."""
    import hashlib
    # (con 4 decimales da lo mismo desde caras.json que desde float32; con 3, los que acaban en 5 redondeaban distinto)
    return "%s.jpg" % hashlib.sha1(",".join("%.4f" % (float(x) + 0.0) for x in huella[:48]).encode("ascii")).hexdigest()[:16]


def anotar_caras(huellas, item, guarda, log):
    """Los recortes de un archivo (recorte) al disco y su línea «@cara». huellas: las de caras._mirar, en su orden."""
    try:
        if not escuchan() or not guarda:
            return
        c = _carpeta_caras()
        os.makedirs(c, exist_ok=True)
        puestos = []
        for i in sorted(guarda):
            n = _nombre_recorte(huellas[i])
            with open(os.path.join(c, n), "wb") as f:
                f.write(guarda[i][1])
            puestos.append([n, int(guarda[i][0])])
        log(_linea("cara", _nom(item), {"c": puestos}))
    except Exception:
        pass


def anotar_personas(por_archivo, todas, de, nombres, log):
    """Las personas ya agrupadas («@personas»), de caras._grupos: todas = [(clave, huella)], de = grupo de cada una,
    nombres = {grupo: «Persona N»}. Cada persona con sus recortes y en cuántos archivos sale, de cuántos mirados."""
    try:
        if not escuchan():
            return
        # (las capturas para la intro las hizo el programa de esos mismos videos: VISTO en una boda, «en 64 de 151 tomas» de 134)
        por, son = {}, lambda clave: not str(clave).startswith("CAPTURA")
        for (clave, h), j in zip(todas, de):
            if j >= 0 and son(clave):
                por.setdefault(nombres[j], {}).setdefault(clave, h)
        c = _carpeta_caras()
        filas = []
        # de las dos primeras (la festejada, los novios), todas sus tomas; de las demás, unas pocas
        for k, (_n, suyas) in enumerate(sorted(por.items(), key=lambda x: (-len(x[1]), int(re.sub(r"\D", "", x[0]) or 0)))[:16]):
            hay = [[a, str(cl).rsplit("|", 1)[0]] for a, cl in ((_nombre_recorte(h), cl) for cl, h in suyas.items())
                   if os.path.isfile(os.path.join(c, a))]
            filas.append([len(suyas), hay[:120 if k < 2 else 6]])
        # (las distintas, contadas como en la línea «Personas reconocidas…»: las dos cifras se ven a la vez)
        log(_linea("personas", "", {"n": len({nombres[j] for j in de if j >= 0}), "t": sum(1 for k in por_archivo if son(k)), "p": filas}))
    except Exception:
        pass


# ---- dónde están los novios en una imagen (25-dic, estilo «Isla»: el visor de «La IA mira», el encuadre y el marco de los verticales van a
# ellos y no al centro). La ventana deja dicho DE QUÉ imágenes lo quiere saber (_Obra._novios_en) y contesta este proceso, que ya tiene abierto su
# detector de caras. (MEDIDO con el equipo ocupado: abrir onnxruntime y el modelo en la propia ventana la paraba de 0,1 a 0,5 s)
NOVIOS_S = 0.4             # cada cuánto mira si la ventana preguntó algo
NOVIOS_GUARDA = 4000       # las que se recuerdan de un día para otro: lo ya mirado no se vuelve a mirar
# sin una cara segura (0,8: caras.PUNTAJE_MIN), vale una menos segura: a contraluz, de perfil. (25-dic, MEDIDO en 3.504 cuadros de bodas, contra la cara
# segura del cuadro de al lado: de 0,6 a 0,8 acierta el 58 % y el centro el 36 %; por debajo de 0,6 da igual. «Lo que destaca» sin caras —residuo
# espectral— no ganaba al centro: no se usa)
NOVIOS_DUDA = 0.6


def _novios_pide():
    import rutas
    return os.path.join(SALIDA or os.path.join(rutas.DATOS, "escenas"), "novios.json")


def _novios_sabe():
    """Con los cuadros guardados del análisis: «Borrar caché» también se lo lleva."""
    import rutas
    return os.path.join(BASE or rutas.ANALISIS, "cuadros", "_novios.json")


def _de_novios(ruta):
    """El nombre con que se recuerda una imagen: su carpeta y su archivo («<toma>_<tamaño>/00012.0.jpg», «miniaturas/<huella>.jpg»)."""
    return "/".join(str(ruta).replace("\\", "/").rsplit("/", 2)[-2:])


def _lee(archivo):
    try:
        with open(archivo, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _deja(archivo, d):
    tmp = "%s.%d.tmp" % (archivo, os.getpid())
    try:
        os.makedirs(os.path.dirname(archivo), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, archivo)
    except OSError:
        pass


def la_pareja(caras, w, h):
    """[x, y, ancho, alto], de 0 a 1, de quien importa en una imagen de w x h, de sus caras (caras.detectar): la más grande —y cuanto más al medio,
    más cuenta— y, si tiene al lado otra de su tamaño, las dos. [] sin ninguna (una cortada por el borde es de alguien que pasa)."""
    ve = [tuple(float(q) for q in c[:4]) for c in caras or []]
    ve = [c for c in ve if c[0] > 0.01 * w and c[0] + c[2] < 0.99 * w]
    if not ve:
        return []
    medio = lambda c: c[0] + c[2] / 2.0
    cuenta = lambda c: c[3] * (1.15 - abs(medio(c) / w - 0.5))
    a = max(ve, key=cuenta)
    otras = [c for c in ve if c is not a and 0.6 * a[3] <= c[3] <= a[3] / 0.6 and math.hypot(medio(c) - medio(a), c[1] - a[1]) <= 3.2 * a[3]]
    van = [a] + ([max(otras, key=cuenta)] if otras else [])
    lim = lambda v: min(1.0, max(0.0, v))
    x0, y0 = lim(min(c[0] for c in van) / w), lim(min(c[1] for c in van) / h)
    x1, y1 = lim(max(c[0] + c[2] for c in van) / w), lim(max(c[1] + c[3] for c in van) / h)
    return [round(x0, 3), round(y0, 3), round(x1 - x0, 3), round(y1 - y0, 3)]


class _Novios(threading.Thread):
    """Contesta a la ventana («@novios») mientras dura el análisis o el armado: 30-40 ms por imagen, de UN hilo del procesador (ni la tarjeta ni la
    sesión con la que el análisis reconoce a la gente). Nunca frena ni hace caer nada: sin modelo, la página se queda con el centro."""
    va, candado, roto = None, threading.Lock(), False

    @classmethod
    def en_marcha(cls, log):
        with cls.candado:
            if cls.roto:
                return
            if cls.va is None or not cls.va.is_alive():
                cls.va = cls()
                cls.va.log = log
                cls.va.start()
            cls.va.log = log

    def __init__(self):
        super().__init__(name="novios", daemon=True)
        self.fin, self.busca, self.sabe = threading.Event(), None, None
        import atexit
        atexit.register(self.para)                   # (que no lo pille a medio mirar el cierre del proceso)

    def para(self):
        self.fin.set()
        if self.is_alive() and threading.current_thread() is not self:
            self.join(1.0)

    @staticmethod
    def _sello(archivo):
        try:
            st = os.stat(archivo)
            return st.st_mtime_ns, st.st_size
        except OSError:
            return None

    def run(self):
        archivo, visto = _novios_pide(), None
        while not self.fin.wait(NOVIOS_S):
            sello = self._sello(archivo)
            if sello is None or sello == visto:
                continue
            visto = sello
            try:
                self._contesta(_lee(archivo).get("v") or [], lambda: self._sello(archivo) != visto)
            except Exception:                        # (sin el modelo o sin sus librerías: no se intenta más)
                type(self).roto = True
                return

    def _contesta(self, piden, otra):
        if self.sabe is None:
            self.sabe = _lee(_novios_sabe())
        ya = {k: self.sabe[k] for k in map(_de_novios, piden) if k in self.sabe}
        if ya:
            self.log(_linea("novios", "", ya))
        nuevas = {}
        for ruta in piden:
            k = _de_novios(ruta)
            if self.fin.is_set() or otra():          # ya pregunta por otras: las que falten vuelven a venir, detrás de esas
                break
            c = None if k in self.sabe else self._mira(ruta)
            if c is not None:
                self.sabe[k] = nuevas[k] = c
                self.log(_linea("novios", "", {k: c}))
        nuevas = {k: c for k, c in nuevas.items() if not k.startswith("escenas/")}      # (las copias de la ventana cambian de foto en cada trabajo)
        if nuevas:
            f = _novios_sabe()
            _deja(f, dict(list({**_lee(f), **nuevas}.items())[-NOVIOS_GUARDA:]))

    def _mira(self, ruta):
        """[x, y, ancho, alto], [] si no sale nadie de frente, o None si la imagen ya no está."""
        import numpy as np
        from PIL import Image, ImageOps
        if self.busca is None:
            import types
            import caras
            import onnxruntime as ort
            ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema
            op = ort.SessionOptions()
            op.log_severity_level, op.intra_op_num_threads, op.inter_op_num_threads = 3, 1, 1
            ses = ort.InferenceSession(caras._ruta("face_detection_yunet_2023mar.onnx"), op, providers=["CPUExecutionProvider"])
            # el MISMO caras.detectar, con su propia sesión: la del análisis puede ir en la tarjeta y con cola
            self.busca = types.FunctionType(caras.detectar.__code__, dict(vars(caras), _sesion=lambda _n: ses, PUNTAJE_MIN=NOVIOS_DUDA), "detectar",
                                            caras.detectar.__defaults__)
            self.segura = caras.PUNTAJE_MIN
        try:
            with Image.open(ruta) as im0:
                im0.draft("RGB", (640, 640))
                im = ImageOps.exif_transpose(im0).convert("RGB")
        except Exception:                            # (ya no está, o está a medias)
            return None
        im.thumbnail((640, 640))
        hay = self.busca(np.asarray(im))
        return la_pareja([c for c in hay if c[5] >= self.segura] or hay, im.width, im.height)


# ================================================================== en la ventana
_ARROBA = re.compile(r"^@(\w+)(?: (.+?))? \| (.*)$", re.S)
# las demás líneas que mira (las del registro): lo que cuenta cada paso
_INTERESA = re.compile(r"^(?:@|\d+/\d+ |oído \d|El oído|personas \d|Reconociendo a las personas|Personas reconocidas|IA |La IA|"
                       r"De principio a fin|Cámara lenta revisada|Clasificacion automatica|Renombrados en su carpeta|"
                       r"Analizando \d|Material YA ANALIZADO|Material NUEVO|Capturas de la intro: \d|(?:MAQUILLAJE|IGLESIA|FIESTA) |"
                       r"escucha \d+/\d+ \||Voces: |== (?:Conectando con DaVinci|Armando timelines|Plantillas)|"
                       r"[^|]{4,300}?\.\w{3,4}: (?:VOTOS|DECLARACION|AMOR|XV|BRINDIS|PASTOR|DISCURSO)\b)")


class Datos:
    """Lo que la ventana usa (trailer_xv._escenas). Todo el trabajo va en el hilo `_Obra`."""

    def __init__(self, ventana, entregar):
        self._ventana, self._pagina = ventana, entregar
        self._cola = queue.Queue()
        self._obra = self._tira = None

    def _entregar(self, d, parte=False):
        self._pagina(d, parte)
        tira = self._tira
        suyo = {k: d[k] for k in ("dia", "carta") if k in d} if tira is not None else None
        if suyo:
            tira(suyo, True)

    def poner_tira(self, entregar):
        """La tira de la sala de espera (barra_qml.EsperaQML.entregar), o None al quitarla."""
        self._tira = entregar
        if entregar is not None:
            self._cola.put(("tira", "", RELOJ()))

    def en_espera(self):
        return self._obra is not None and self._obra.is_alive() and (self._obra.espera or not self._cola.empty())

    def hay_dia(self):
        return self._obra is not None and self._obra.vivo and self._obra.dia_hay

    def _hilo(self):
        if self._obra is None or not self._obra.is_alive():
            self._obra = _Obra(self._ventana, self._entregar, self._cola)
            self._obra.start()

    def esperar(self):
        """Empieza el análisis de la sala de espera: lo que llegue se junta ya (la página aún no se ve)."""
        self._hilo()
        self._cola.put(("esperar", "", RELOJ()))

    def empezar(self, op):
        self._hilo()
        self._cola.put(("empezar", "", RELOJ()))

    def linea(self, s, ev):
        if self._obra is not None and _INTERESA.match(s):
            self._cola.put(("linea", s, RELOJ()))

    def terminar(self):
        self._cola.put(("terminar", "", RELOJ()))

    def novios(self, urls):
        """(datos_armado) La página va a enseñar esas imágenes («file:///…»): dónde están los novios en ellas."""
        if urls and self._obra is not None and self._obra.is_alive():
            self._cola.put(("novios", "\n".join(urls), RELOJ()))

    def ocupado(self):                               # ver_escena.py espera a que el hilo acabe lo suyo (y los cuadros a lo grande)
        o = self._obra
        # (los tres cuadros, solo mientras se sacan: ya contestados se recogen cuando avance la hora, y esperándolos no avanzaba)
        return self._cola.unfinished_tasks > 0 or o is not None and o.vivo and (
            o.mej_pide is not None or o.tres is not None and any(c not in o.grandes for c in o.tres[1]))


def _en_alta():
    """¿Este programa va por encima de lo normal? (rendimiento: la ventana, siempre en alta menos en el modo liviano y en las
    pruebas). True donde no se sabe (Mac): allí no se toca nada."""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        return k.GetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess())) in (0x80, 0x8000, 0x100)
    except Exception:
        return True


def _prioridad_baja():
    """Este hilo, por debajo del de la ventana (Windows). Solo si el programa va en alta: en prioridad normal, un punto menos es
    ir detrás de todo lo que corre en el equipo (MEDIDO el 23-dic con los núcleos ocupados: 0,3 s de cuenta, más de 40)."""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentThread.restype = ctypes.c_void_p
        if _en_alta():
            k.SetThreadPriority(ctypes.c_void_p(k.GetCurrentThread()), -1)
    except Exception:
        pass


def _lector_despierto():
    """El hilo con el que Qt carga las imágenes de la página («QQuickPixmapReader») va siempre a la prioridad más baja: con el
    programa en prioridad normal y el análisis ocupando el equipo no le toca turno, y las escenas salían vacías (VISTO el
    23-dic en las pruebas: sin ondas, ni caras, ni mural). Aquí, a lo normal. -> True si ya está hecho o no hace falta."""
    if os.name != "nt" or _en_alta():
        return True
    try:
        import ctypes
        from ctypes import wintypes as w

        class Hilo(ctypes.Structure):
            _fields_ = [("dwSize", w.DWORD), ("uso", w.DWORD), ("id", w.DWORD), ("proceso", w.DWORD), ("base", w.LONG), ("delta", w.LONG),
                        ("banderas", w.DWORD)]
        k, h, yo, hecho = ctypes.windll.kernel32, Hilo(), os.getpid(), False
        k.CreateToolhelp32Snapshot.restype = k.OpenThread.restype = ctypes.c_void_p
        foto = k.CreateToolhelp32Snapshot(4, 0)
        h.dwSize, sigue = ctypes.sizeof(h), k.Thread32First(ctypes.c_void_p(foto), ctypes.byref(h))
        while sigue:
            t = k.OpenThread(0x60, False, h.id) if h.proceso == yo else None
            if t:
                nombre = ctypes.c_wchar_p()
                if k.GetThreadPriority(ctypes.c_void_p(t)) < 0 and k.GetThreadDescription(ctypes.c_void_p(t), ctypes.byref(nombre)) >= 0 \
                        and "PixmapReader" in (nombre.value or ""):
                    k.SetThreadPriority(ctypes.c_void_p(t), 0)
                    hecho = True
                k.CloseHandle(ctypes.c_void_p(t))
            sigue = k.Thread32Next(ctypes.c_void_p(foto), ctypes.byref(h))
        k.CloseHandle(ctypes.c_void_p(foto))
        return hecho
    except Exception:
        return True


def _abre(letras, tope=1.0):
    return [_DE62.get(c, 0) * tope / 61.0 for c in letras or ""]


def _epoca(hora):
    try:
        return time.mktime(time.strptime(hora[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError, OverflowError):
        return None


def _es_foto(nombre):
    return bool(re.search(r"\.(?:jpe?g|png|heic)$", nombre or "", re.I))


def _hora_del_nombre(nombre):
    """La hora que la cámara puso en el nombre («20261219_140211.mp4»), o None."""
    m = re.search(r"(20\d{2})(\d{2})(\d{2})[_-]?(\d{2})(\d{2})(\d{2})", nombre or "")
    return _epoca("%s-%s-%sT%s:%s:%s" % m.groups()) if m else None


def _limpio(nombre):
    return re.sub(r"[^\w\- ()]", "_", nombre or "")        # como vision_ia._dir_cuadros


GIRA = {90: ",transpose=2", 180: ",hflip,vflip", 270: ",transpose=1"}      # como orientacion.GIRO_FF (grados antihorarios)


def _cuadro_grande(ruta, s, gira=0, ancho=1600):
    """El cuadro de ese segundo EXACTO, sacado del video y derecho (miniaturas.hacer da el cuadro clave más cercano), o «» si no
    se pudo. Queda con las miniaturas: la segunda vez no se saca."""
    import miniaturas
    import rutas
    try:
        n = miniaturas._clave(ruta, "exacto %.1f %d" % (s, gira), ancho)
        if not n:
            return ""
        d = os.path.join(miniaturas.carpeta(), n)
        if not os.path.isfile(d):
            import shutil
            import subprocess
            os.makedirs(miniaturas.carpeta(), exist_ok=True)
            subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-threads", "2",
                            "-ss", "%.2f" % max(0.0, s), "-i", ruta, "-frames:v", "1", "-vf",
                            "scale='if(gt(iw,ih),%d,-2)':'if(gt(iw,ih),-2,%d)'" % (ancho, ancho if gira in (90, 270) else ancho * 5 // 8) +
                            GIRA.get(gira, ""), "-q:v", "3", d + ".tmp.jpg"],
                           capture_output=True, stdin=subprocess.DEVNULL, timeout=20, creationflags=rutas.SIN_VENTANA)
            # (sin prioridad baja: MEDIDO con el equipo ocupado, 3 s; con ella Windows no le daba turno y pasaba de 80)
            if not os.path.isfile(d + ".tmp.jpg") or os.path.getsize(d + ".tmp.jpg") < 2000:
                return ""
            os.replace(d + ".tmp.jpg", d)
        return d
    except Exception:
        return ""


def _mmss(s):
    s = int(round(s))
    return "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60) if s >= 3600 else "%d:%02d" % (s // 60, s % 60)


def _dura(s):
    s = int(round(s))
    return "%d s" % s if s < 60 else "%d:%02d" % (s // 60, s % 60)


def _coma(v, d=1):
    t = ("%." + str(d) + "f") % v
    return (t.rstrip("0").rstrip(".") if "." in t else t).replace(".", ",")


class _Cuadros:
    """Los cuadros que la IA va sacando de cada toma (vision_ia._guardar_cuadro: cuadros/<nombre>_<tamaño>/SSSSS.s.jpg):
    dicen qué toma mira AHORA, aunque la línea solo traiga la cuenta."""

    def __init__(self, base, grabado):
        self.carpeta = os.path.join(base, "cuadros")
        self.grabado = grabado
        self._todo = None                            # lo grabado: [(hora, carpeta, segundo)], por hora
        self._dirs, self._listas, self._leido = {}, {}, 0.0

    CERCA = 65536              # al escribirle los metadatos un archivo cambia unos KB (MEDIDO en 136 de una boda: 5 como mucho)

    def carpetas(self):
        """{nombre limpio: [(carpeta, cuándo cambió, lo que pesaba el archivo, si sus cuadros van enderezados)]}, la más nueva al
        final. Puede haber varias (el tamaño cambia al escribirle los metadatos), y en la nueva solo están los cuadros que la
        IA pidió después."""
        out, self._leido = {}, time.perf_counter()
        try:
            with os.scandir(self.carpeta) as it:
                for e in it:
                    m = re.match(r"^(.*)_(\d+)(g\d+)?$", e.name)      # (vision_ia._dir_cuadros)
                    if m and e.is_dir():
                        out.setdefault(m.group(1), []).append((e.name, e.stat().st_mtime, int(m.group(2)), bool(m.group(3))))
        except OSError:
            pass
        for ds in out.values():
            ds.sort(key=lambda d: d[1])
        self._dirs = out
        return out

    def _lista(self, carpeta):
        """[(segundo, hora en que se guardó)] de una carpeta, por segundo."""
        out = []
        try:
            with os.scandir(os.path.join(self.carpeta, carpeta)) as it:
                for e in it:
                    if e.name.endswith(".jpg"):
                        try:
                            out.append((float(e.name[:-4]), e.stat().st_mtime))
                        except ValueError:
                            pass
        except OSError:
            pass
        out.sort()
        return out

    def suyas(self, nombres, tam=0):
        """Las carpetas de un archivo, por cualquiera de los nombres que ha llevado, la más nueva al final. El nombre solo no
        basta («VIDEO HORIZONTAL 001 (CEREMONIA).MOV» lo hay en cada evento: se verían las fotos de otro cliente): también lo
        que pesa. Sin saberlo (el archivo ya no está), solo la más nueva de cada nombre."""
        out = []
        for n in dict.fromkeys(_limpio(n) for n in nombres if n):
            if n not in self._dirs and time.perf_counter() - self._leido > 1.0:
                self.carpetas()
            ds = self._dirs.get(n) or []
            out += [d for d in ds if abs(d[2] - tam) <= self.CERCA] if tam else ds[-1:]
        if any(d[3] for d in out):                   # sus cuadros se guardaron otra vez, ya enderezados: solo esos
            out = [d for d in out if d[3]]
        return [d[0] for d in sorted(out, key=lambda d: d[1])]

    def de(self, nombres, t, tam=0):
        """[(segundo, ruta)] de esa toma que ya estaban a la hora t. nombres: el de ahora y los de antes."""
        hay = {}
        for c in self.suyas(nombres, tam):
            if not self.grabado:
                lista = self._lista(c)
            elif c in self._listas:
                lista = self._listas[c]
            else:
                lista = self._listas[c] = self._lista(c)
            hay.update((s, c) for s, m in lista if m <= t + 1)
        return [(s, os.path.join(self.carpeta, c, "%07.1f.jpg" % s)) for s, c in sorted(hay.items())]

    def nuevos(self, desde, hasta):
        """[(nombre limpio, segundo, ruta)] de los cuadros guardados entre esas dos horas, en su orden."""
        out = []
        if self.grabado:
            if self._todo is None:
                self._todo = sorted((m, n, s, d[0]) for n, ds in self.carpetas().items() for d in ds for s, m in self._lista(d[0]))
            import bisect
            out = self._todo[bisect.bisect_right(self._todo, (desde, "￿")):bisect.bisect_right(self._todo, (hasta, "￿"))]
        else:
            for n, c in [(n, d[0]) for n, ds in (self._dirs or self.carpetas()).items() for d in ds]:
                try:
                    if os.stat(os.path.join(self.carpeta, c)).st_mtime > desde:      # (la hora que da scandir va atrasada)
                        out += [(m, n, s, c) for s, m in self._lista(c) if desde < m <= hasta]
                except OSError:
                    pass
            out.sort()
        return [(n, s, os.path.join(self.carpeta, c, "%07.1f.jpg" % s)) for _m, n, s, c in out]


class _Obra(threading.Thread):
    TIC_S = 0.25
    RAFAGA_S = 0.12

    def __init__(self, ventana, entregar, cola):
        super().__init__(name="datos_analisis", daemon=True)
        self.v, self.entregar, self.cola = ventana, entregar, cola
        self.vivo = self.espera = self.lector = False
        self.k, self.lector_t = 0, 0.0

    # ---------------------------------------------------------------- el hilo
    def run(self):
        _prioridad_baja()
        while True:
            van, espera = 0, 30.0 if not self.vivo else 5.0 if self.armando else self.TIC_S
            while True:                              # todo lo que llegó junto (al rearmar, cientos de líneas) y UN tic
                try:
                    m = self.cola.get(timeout=espera) if not van else self.cola.get_nowait()
                except queue.Empty:
                    break
                if not van and m[1].startswith("@"):     # vienen en ráfaga (al rearmar, 120 en un segundo): que la ventana
                    time.sleep(self.RAFAGA_S)            # termine con las suyas antes de disputarle a Python
                van += 1
                try:
                    self._mensaje(*m)
                except Exception as ex:
                    self._falla(ex)
            try:
                if self.vivo:
                    self._tic(RELOJ())
                    if not self.lector and time.perf_counter() - self.lector_t > 3.0:      # (ese hilo nace con la primera imagen)
                        self.lector, self.lector_t = _lector_despierto(), time.perf_counter()
            except Exception as ex:
                self._falla(ex)
            for _ in range(van):
                self.cola.task_done()

    def _falla(self, ex):
        clave = "%s:%s" % (type(ex).__name__, str(ex)[:60])
        if clave not in self.__dict__.setdefault("_fallos", set()):
            self._fallos.add(clave)
            import traceback
            try:
                import registro
                registro.info("Escena del análisis: %s" % traceback.format_exc(limit=3)[-600:])
            except Exception:
                traceback.print_exc()

    def _mensaje(self, que, s, t):
        if que == "esperar":
            if self.vivo and self.espera:            # otra carpeta en la misma sala (o una menos): lo medido sigue valiendo
                self.dia_v, self.vuelta_n = "", 0
            else:
                self._empezar(t)
            self.espera = True
        elif que == "tira":
            self.dia_v = ""
        elif que == "empezar":
            if self.vivo and self.espera:            # lo medido en la sala de espera sigue valiendo: es el mismo evento
                self.espera = False
                self.dia_v = ""
                self.midio, self.ya = self.midiendo, False
            else:
                self._empezar(t)
        elif que == "terminar":
            self.vivo = self.espera = False
            self.entregar({"escena": ""}, parte=True)
        elif que == "novios":
            if self.vivo:
                self._novios_en({u: self._archivo_de(u) for u in s.split("\n")})
        elif self.vivo:
            m = _ARROBA.match(s)
            if m:
                f = getattr(self, "_a_" + m.group(1), None)
                if f is not None:
                    f((m.group(2) or "").strip(), json.loads(m.group(3)), t)
            else:
                self._texto(s, t)

    # ---------------------------------------------------------------- de cero
    def _empezar(self, t):
        import rutas
        self.base = BASE or rutas.ANALISIS
        self.cuadros = _Cuadros(self.base, BASE is not None)
        self._caras_viejas()
        self.salida = SALIDA or os.path.join(rutas.DATOS, "escenas")
        os.makedirs(self.salida, exist_ok=True)
        try:                                         # (24-dic, MEDIDO: el molde de cada icono, 0,6 a 2 ms) aquí, y no en la ventana al salir cada escena
            import piezas
            for n in set(self.ICONO.values()) | set(self.ICONO_NO.values()) | set(self.ICONO_ESTADO.values()) | set(ICONO_MOMENTO.values()) | set(CORONA.values()) | {
                    "pulso", "sol", "altavoz", "mover", "persona", "personas", "ojo", "video", "celular", "corazon_lleno", "corte", "lento", "etiqueta", "check", "x", "palomita"}:
                piezas._mascara(n)
        except Exception:
            pass
        for n in [n for n in list(MEMORIA) if n.startswith("cara_")]:      # las caras del trabajo de antes
            MEMORIA.pop(n, None)
        for f in os.listdir(self.salida):            # y sus películas y trazas
            try:
                os.remove(os.path.join(self.salida, f))
            except OSError:
                pass
        self.tomas, self.alias = {}, {}              # nombre -> dict (lo que se sabe de cada archivo); el de antes -> el de ahora
        self.orden = []                              # los del día, por hora
        self.vivo, self.t0 = True, t
        self.dia_v, self.dia_t, self.dia_hay = "", 0.0, False
        self.cola_m, self.vistas_m, self.enviadas = [], set(), []
        self.midiendo, self.fin_medir, self.en_lenta = False, 0.0, False
        self.mide_t, self.tres, self.tres_ya = 0.0, None, set()      # (los tres cuadros que se sacan aquí: _saca_tres)
        self.caras, self.caras_pend, self.caras_n, self.de_cara, self.personas_n = [], [], 0, {}, 0
        self.cara_t, self.ve = 0.0, {}               # (_renueva; y qué tan bien se ve cada recorte: _se_ve)
        self.van = (0, 0)
        self.mur, self.mur_k, self.mur_t, self.mur_de, self.mur_e = None, (0, 0), 0.0, {}, {}      # (mosaico_dia; el número de cada cuadro; lo que dijo la IA)
        self.mur_va, self.mur_que, self.mur_guion, self.mur_vuelta, self.mur_viaje, self.mur_libre = [], "", None, 0, 0, 0.0
        self.mur_n, self.mur_salto, self.mur_tomas, self.mur_falta, self.por_nota, self.retrato_ya = 0, 1, [], {}, {}, False
        self.juicio, self.juicio_pend, self.tintes, self.dia_sitio = {}, [], {}, {}
        self.lupas_n, self.lupas_ya, self.focos_ya = 0, set(), []
        self.mej_n, self.mej_t, self.mej_s, self.mej_pide, self.mej_ya, self.grandes = 0, 0.0, 0.0, None, set(), {}
        self.grande_va, self.nitidos = "", {}        # (_pide_grande: el que se saca ahora; y el que espera cada escena)
        self.rectos, self.chicos = {}, {}            # cuadro guardado -> su copia derecha (_recto); -> sus 8x8 colores (_casi_igual)
        self.mejores, self.con_nota, self.mira_s, self.mira_mas, self.mira_lista = 0, 0, self.MIRA_S, False, False
        self.mira_cola, self.mira_t, self.mira_n, self.mira_va, self.vivo_t, self.vivo_n, self.vivo_cola = [], 0.0, 0, None, t, 0, []
        self.vistas = []                             # lo que ya enseñó la IA (para volver a verlo en los ratos largos)
        self.oye, self.oido_cola, self.oido_ya, self.oido_t, self.oido_n, self.oido_k = {}, [], [], 0.0, 0, (0, 0)
        self.renombra, self.pares, self.nom_n = 0, [], 0
        self.cuentas, self.res_v, self.res_de, self.res_t = {}, None, 0.0, 0.0
        self.cola_t, self.n_mov = [], 0
        self.n_toma, self.mat_n, self.prota, self.centro_t = 0, -1, None, 0.0
        self.carta_t, self.carta_n, self.cartas_de, self.cartas_ya, self.vuelta_n = 0.0, 0, {}, set(), 0
        self.voz_on, self.voz_hay, self.voz_van, self.voz_pide, self.voz_c = False, False, (0, 0), "", False      # (2822)
        self.voz_cola, self.voz_de, self.voz_n, self.voz_t, self.voz_s, self.voz_pal, self.voz_cu, self.voz_con = [], {}, 0, 0.0, 0.0, 0, {}, []
        self.voz_ult, self.voz_previa = "", False    # la última toma que tuvo en el oído; si ya se sabe dónde hablan
        self.voz_antes_n, self.voz_antes_i = [], []  # donde más se habla (_voz_antes): sus nombres y sus números en el día
        self.gusto, self.gusto_k, self.gusto_v, self.gusto_t = {}, (0, 0), False, 0.0      # (2824)
        self.recien, self.recien_ya = [], set()      # (2823) las tomas que la IA acaba de contestar cuadro a cuadro
        self.escena, self.escena_t, self.salio, self.urge = "", 0.0, {}, ""
        self.midio = self.ya = False                 # en este trabajo se midió algo; todo venía ya analizado (_director_ya)
        self.armando = 0.0                           # desde cuándo la página enseña las escenas de Armar en adelante
        # lo suyo ya llegó, pero todavía sin nada que enseñar: la escena no sale hasta tenerlo
        self.gente_j, self.car_llega, self.mur_llega, self.mur_mira, self.mur_hay = None, 0.0, 0.0, 0.0, False
        self.solo_caps = False
        self.oidoc, self.oido_lista = False, False
        self.moms, self._cifras_v = {}, None         # (de un trabajo a otro: con las mismas cuentas, el mural salía sin las suyas)
        self.llego = {}                              # escena -> cuándo llegó lo último suyo
        self.hay = set()                             # las escenas que ya tienen qué enseñar
        self.nov, self.nov_url, self.nov_falta = _lee(_novios_sabe()), {}, {}      # dónde están los novios en cada imagen; las que enseña la página; las preguntadas
        self.nov_isla, self.nov_va = None, {}
        self.k += 1
        self.entregar({"escena": "", "tomas": [], "dia": None, "caras": None, "personas": None, "mural": None, "muralv": None, "retrato": None,
                       "muralc": None, "lupa": None, "mira": None, "miraya": None, "mirag": None, "mejor": None, "oido": None, "oidoc": None,
                       "nombres": None, "resumen": None, "carta": None, "vozya": None, "vozg": None, "vozc": None, "gusto": None, "novios": {}})

    # ---------------------------------------------------------------- dónde están los novios en lo que enseña Isla (25-dic)
    NOVIOS_VAN = 48            # las últimas imágenes que se le dieron a la página

    @staticmethod
    def _archivo_de(url):
        from PySide6.QtCore import QUrl
        return QUrl(str(url)).toLocalFile()

    def _novios_en(self, de):
        """de = {dirección: archivo} de las imágenes que la página va a enseñar. En `novios` va lo que se sabe de ellas, {dirección: [x, y, ancho,
        alto]}; lo que no, se pregunta y llega con «@novios». La página de siempre no encuadra: solo para Isla."""
        if getattr(self.v, "isla", None) is None:
            return
        falta = {}
        for url, ruta in de.items():
            if url and ruta:
                k = _de_novios(ruta)
                self.nov_url.pop(url, None)          # (la última, al final)
                self.nov_url[url] = k
                if k not in self.nov and k not in self.nov_falta:
                    falta[k] = ruta
        for u in list(self.nov_url)[:-self.NOVIOS_VAN]:
            del self.nov_url[u]
        if falta:                                    # lo último que se pide, primero (_Novios, en el proceso del análisis, mira este archivo)
            self.nov_falta = dict(list({**falta, **self.nov_falta}.items())[:24])
            _deja(os.path.join(self.salida, "novios.json"), {"v": list(self.nov_falta.values())})
        self._manda_novios()

    def _a_novios(self, _n, j, t):
        self.nov.update(j)
        for k in j:
            self.nov_falta.pop(k, None)
        self._manda_novios()

    def _manda_novios(self):
        va = {u: self.nov[k] for u, k in self.nov_url.items() if self.nov.get(k)}
        if va != self.nov_va:
            self.nov_va = va
            self.entregar({"novios": va}, parte=True)

    def _fotos_isla(self):
        """Las fotos del evento que Isla va turnando en la sala y en sus páginas (isla.py las escoge)."""
        fs = getattr(getattr(self.v, "isla", None), "_fotos", None)
        if fs and fs != self.nov_isla:
            self.nov_isla = list(fs)
            self._novios_en({u: self._archivo_de(u) for u in self.nov_isla})

    @staticmethod
    def _caras_viejas(dias=45):
        """Los recortes de caras (anotar_caras: unos 6 KB cada uno) de hace más de `dias`, fuera. Solo los suyos."""
        try:
            with os.scandir(_carpeta_caras()) as c:
                for f in c:
                    if re.match(r"^[0-9a-f]{16}\.jpg$", f.name) and time.time() - f.stat().st_mtime > dias * 86400:
                        os.remove(f.path)
        except OSError:
            pass

    def _x(self, nombre):
        """Lo que se sabe de un archivo, con su nombre de ahora o el de antes de renombrarlo ({} si nada)."""
        return self.tomas.get(nombre) or self.tomas.get(self.alias.get(nombre, "")) or {}

    def _nombres(self, nombre):
        """El nombre de ahora de una toma y los que llevó antes, del más nuevo al más viejo."""
        x = self._x(nombre)
        return list(dict.fromkeys([nombre, x.get("nombre") or nombre] + list(x.get("antes") or ())))

    def _cu(self, nombre, t):
        """Sus cuadros guardados, por segundo: los de antes de renombrarla y los de después. (VISTO al rearmar: la carpeta del
        nombre nuevo solo trae 12, y con esa sola quedaba vacío un tercio del mural)"""
        x = self._x(nombre)
        cu, gira = self.cuadros.de(self._nombres(nombre), t, x.get("tam") or 0), x.get("girar") or 0
        return [(s, self._recto(r, gira)) for s, r in cu] if gira in GIRA else cu

    def _recto(self, ruta, gira):
        """El cuadro de una toma grabada con el celular acostado o de cabeza, derecho: una copia entre lo de este trabajo. Los que
        la IA ya guardó derechos (mejora 2776: su carpeta acaba en «g270») se quedan como están."""
        if gira not in GIRA or self._girada(ruta):
            return ruta
        q = self.rectos.get(ruta)
        if q is None:
            from PySide6.QtGui import QImage, QTransform
            im, q = QImage(ruta), os.path.join(self.salida, "recto_%d_%d.jpg" % (self.k, len(self.rectos)))
            if im.isNull() or not im.transformed(QTransform().rotate(360 - gira)).save(q, "JPG", 90):      # (grados antihorarios)
                q = ruta
            self.rectos[ruta] = q
        return q

    def _toma(self, nombre):
        x = self.tomas.get(nombre)
        if x is None:                                # `i`: su número, siempre el mismo (su sitio en el día sí cambia al crecer)
            x = self.tomas[nombre] = {"nombre": nombre, "t0": None, "dur": 0.0, "cam": "", "tipo": "foto" if _es_foto(nombre) else "video",
                                      "mom": "", "medida": False, "color": "", "i": self.n_toma}
            self.n_toma += 1
        return x

    # ---------------------------------------------------------------- las líneas «@»
    def _a_toma(self, nombre, j, t):
        if str(j.get("c") or "").startswith("CAPTURA"):      # las de la intro las hizo el programa: no son del día (_a_dia)
            return
        x = self._toma(nombre)
        x.update(j=j, medida=True, dur=_num(j.get("d")), cam=j.get("c") or x["cam"], tipo=j.get("t") or "video", llega=t,
                 tam=j.get("z") or x.get("tam") or 0, girar=j.get("o") or x.get("girar") or 0)
        if x["girar"] in (90, 270) and "×" in str(j.get("f")):      # (acostada: su medida, la que se ve ya derecha)
            j["f"] = "×".join(reversed(j["f"].split("×")))
        x["t0"] = _epoca(j.get("h")) or x["t0"] or _hora_del_nombre(nombre)
        if x.get("j", {}).get("q"):
            self.cola_m.append(nombre)
        self.dia_v = ""                              # el día cambia

    def _a_dia(self, _n, lista, t):
        """Todo el evento de una vez: los de antes de renombrar toman su nombre nuevo."""
        hoy = {f[0] for f in lista}
        for pos, f in enumerate(lista):
            nombre, hora, dur, cam, tipo, mom = (list(f) + [""] * 6)[:6]
            if str(cam).startswith("CAPTURA"):         # las capturas para la intro las hizo el programa: no son del día
                continue
            # (sus nombres de antes se guardan siempre: sus cuadros siguen en la carpeta que los lleva, y la ventana puede listar
            # el archivo con cualquiera. Pueden ser DOS: VISTO en una boda, C0001.MP4 -> VIDEO HORIZONTAL 001 (MAQUILLAJE).MP4,
            # que es con el que se analizó, -> VIDEO HORIZONTAL 001 A-ROLL…; con solo el primero, nada se encontraba)
            antes = [a for a in dict.fromkeys((list(f[7]) if len(f) > 7 else []) + [f[6] if len(f) > 6 else ""])
                     if a and a != nombre and a not in hoy]
            for a in antes:
                if a in self.tomas:
                    self._cambia_nombre(a, nombre)
                self.alias[a] = nombre
            x = self._toma(nombre)
            x.update(dur=_num(dur) or x["dur"], cam=cam or x["cam"], tipo=tipo or x["tipo"], mom=mom or x["mom"], medida=True,
                     antes=antes or x.get("antes") or [], tam=(f[8] if len(f) > 8 else 0) or x.get("tam") or 0)
            x["t0"] = _epoca(hora) or x["t0"] or _hora_del_nombre(nombre)
            x["pos"] = pos                           # su sitio en el orden del análisis (que a las de reloj dudoso se lo da la IA)
            if len(f) > 9:
                x["duda"] = f[9]
            x["girar"] = f[10] if len(f) > 10 else 0      # grabada con el celular acostado o de cabeza (orientacion)
        self.dia_v, self.vuelta_n = "", 0
        if self.renombra and not self.pares:
            self._junta_nombres(lista, t)
        self.res_v = None
        if self.gente_j:                             # quién es quién llegó antes que el día: ahora sí hay horas y sitios
            self._a_personas("", self.gente_j, t)

    def _cambia_nombre(self, antes, nombre):
        """El archivo se renombró: todo lo suyo (lo que dijo la IA, lo que se oyó, su sitio en el mural) va con él. Sin esto,
        lo que se vuelve a decir con el nombre nuevo se contaba dos veces."""
        x, ya = self.tomas.pop(antes), {k: v for k, v in (self.tomas.get(nombre) or {}).items() if v}
        self.tomas[nombre] = dict(x, **dict(ya, nombre=nombre, antes=[antes] + [a for a in x.get("antes") or () if a != antes], i=x["i"]))
        for q in (self.juicio, self.oye, self.mur_de, self.mur_falta):
            if antes in q:
                q[nombre] = q.pop(antes)
        for q in (self.cola_m, self.juicio_pend, self.oido_cola, self.oido_ya, self.orden, self.mur_tomas):
            q[:] = [nombre if n == antes else n for n in q]
        for i, q in self.mur_e.items():
            if q[3] == antes:
                self.mur_e[i] = q[:3] + (nombre,) + q[4:]
        if antes in self.vistas_m:
            self.vistas_m.add(nombre)

    # ---------------------------------------------------------------- las líneas del registro
    def _texto(self, s, t):
        if s.startswith("Capturas de la intro: "):   # lo único nuevo lo sacó el programa: el evento ya estaba analizado
            self.solo_caps, self.ya = True, not self.midio
            return
        if s.startswith("Analizando "):
            if self.solo_caps:
                self.solo_caps = False
                return
            # (también dice «Analizando» con las capturas para la intro: eso no es medir el evento)
            n = int((re.findall(r"\d+", s) or ["0"])[0])
            self.midiendo = n > 0.3 * sum(1 for x in self.tomas.values() if x["medida"])
            if self.midiendo:
                self.midio, self.ya, self.mide_t = True, False, t
            return
        if s.startswith("Material YA ANALIZADO"):
            self.ya = not self.midio
            return
        if s.startswith("== "):                      # (_INTERESA solo deja pasar las de Armar en adelante)
            self.armando = self.armando or t
            return
        m = re.match(r"^(\d+)/(\d+)\s+(\S.*?) \| (.*)$", s)
        if m:
            self.van = (int(m.group(1)), int(m.group(2)))
            if self.van[0] == self.van[1]:
                self.midiendo = False
            if not m.group(3).startswith("CAPTURA"):     # (las de la intro las hizo el programa: contaban como tomas de más)
                self._toma(m.group(3).strip())
            if m.group(1) == m.group(2):
                self.fin_medir = t
        elif s.startswith("IA revisión "):
            m = re.match(r"^IA revisión (\d+)/(\d+)", s)
            if m:
                # (al final el análisis hace otra pasada con lo que quedó y con las capturas: 175 cuadros, 9…; la cuenta es
                # la de la pasada grande)
                if int(m.group(2)) >= self.mur_k[1]:
                    self.mur_k = (int(m.group(1)), int(m.group(2)))
                self.mur_llega, self.ya = t, False
        elif s.startswith(("La IA revisa cada medio segundo", "Cámara lenta revisada")):
            self.en_lenta = s.startswith("La IA")
            if self.en_lenta:
                self.ya = False
                if self.mira_va:                     # (si aún no hay nada que enseñar, sale con el primer cuadro: _mira)
                    self._llega("mira", t)
        elif s.startswith("IA "):
            self._linea_ia(s, t)
        elif s.startswith(("escucha ", "Voces: ")) or re.match(r"^\d+/\d+ escuchados", s) or re.search(r"\.\w{3,4}: [A-Z]+ ", s):
            self._texto_voz(s, t)
        elif s.startswith("oído "):
            m = re.match(r"^oído (\d+)/(\d+)", s)
            if m:
                self.oido_k = (int(m.group(1)), int(m.group(2)))
        elif s.startswith("Renombrados en su carpeta: "):
            self.renombra = int((re.findall(r"\d+", s) or ["0"])[0])

        elif re.match(r"^(?:MAQUILLAJE|IGLESIA|FIESTA) ", s):
            m = re.match(r"^(\w+)\s+(\d+) fotos \|\s*(\d+) videos \(\s*(\d+) dron\) \|\s*([\d.]+) min de video(?: · (.+))?", s)
            if m:
                self.cuentas[m.group(1)[:1]] = (int(m.group(2)), int(m.group(3)), float(m.group(5)), m.group(6) or "")
                self.res_v, self.dia_v = None, ""
                self._llega("dia", t)
        elif s.startswith("El oído (earshot) escucha"):
            self.midiendo = self.ya = False
        elif s.startswith("Reconociendo a las personas"):
            self.midiendo = False

    # ---------------------------------------------------------------- cada 0,25 s
    def _ya_arma(self):
        """¿La fila de pasos de la ventana va ya por «Armar» o más allá? Lo de aquí es de los pasos de antes, se llamen como se
        llamen y sean cuantos sean."""
        p = getattr(self.v, "_progreso", None)
        try:
            return p is not None and p._i_activo() >= p.pasos.index("armar")
        except (AttributeError, ValueError, TypeError):
            return False

    def _tic(self, t):
        self._fotos_isla()
        if not self.armando and self._ya_arma():     # (también si «Armar» empieza antes de «Conectando con DaVinci»: el juez y las voces)
            self.armando = t
        if self.armando and t - self.armando > 4.0:  # la página ya enseña otras escenas: aquí se suelta todo y se descansa
            if not self.retrato_ya:
                self.retrato_ya = True
                self._retrato()
            elif MEMORIA and not self.escena:        # (la página ya soltó estas escenas: sus fotos también)
                MEMORIA.clear()
            DE_ARCHIVO.clear()
            if self.escena:
                self.escena = ""
                self.entregar({"escena": ""}, parte=True)
            return
        if self.espera and len(getattr(self.v, "_rutas_mat", None) or ()) != self.mat_n:
            self.mat_n, self.dia_v = len(getattr(self.v, "_rutas_mat", None) or ()), ""      # la lista del material cambió
        self._tine(t)
        self._dia(t)
        if self.espera:                              # la página aún no se ve: solo la tira (lo demás se junta para después)
            self._carta(t)
            return
        # (cada una por su lado: un fallo en una dejaba sin turno a todas, y la página congelada en la última)
        for parte in (self._moviola, self._caras, self._mural, self._mira, self._mejor, self._oido, self._voz, self._gusto, self._director, self._resumen, self._nitidos):
            try:
                parte(t)
            except Exception as ex:
                self._falla(ex)

    # ---- qué escena toca: la de lo que está pasando; si pasan varias cosas a la vez, por turnos; en los ratos largos de una
    # sola (la cámara lenta: casi una hora), cada tanto vuelve otra ya vista con otros datos
    TURNO_S = {"moviola": 14.0, "caras": 18.0, "mural": 24.0, "mira": 24.0, "oido": 18.4, "dia": 11.0, "nombres": 13.0, "gusto": 16.0, "voz": 11.0}
    # aún «está pasando» si lo último suyo llegó hace menos de esto
    SIGUE_S = {"moviola": 9.0, "caras": 9.0, "mural": 32.0, "mira": 40.0, "oido": 22.0, "dia": 11.0, "nombres": 13.0, "mejor": 30.0, "gusto": 12.0, "voz": 0.0}
    NUMERO = {"moviola": 2610, "dia": 2611, "caras": 2612, "mural": 2613, "oido": 2614, "nombres": 2615, "mira": 2616, "mejor": 2619, "gusto": 2824, "voz": 2822}
    RATO_S = 50.0              # una sola escena más de esto: entra otra un turno
    LARGO_S = 240.0            # y con «solo lo que pasa en ese momento» (2823), lo mejor del día cada tanto
    DESCANSO_S = 22.0

    def _turno(self, e):
        """Lo que dura el turno de una escena (el de «lo mejor», lo que tarda en pasar entera)."""
        return self.mej_s if e == "mejor" else self.TURNO_S.get(e, 0.0)

    def _llega(self, escena, t):
        self.llego[escena] = t
        self.hay.add(escena)

    def _entra(self, e, t):
        """Le toca a esa escena: lo suyo empieza a contar desde que se ve."""
        self.escena, self.escena_t = e, t
        self.salio[e] = t
        if e == "oido" and self.oido_lista:          # la que ya esperaba corre entera
            self.oido_t, self.oido_lista = t, False
        elif e == "mira" and self.mira_va:
            self.mira_t, self.mira_lista = t, False
        elif e == "mural":                           # el guion del turno, desde el principio (_mural_turno)
            self.mur_guion, self.mur_que = None, ""
            self.entregar({"muralv": None, "lupa": None}, parte=True)      # (lo de la vez anterior ya se vio)
        elif e == "mejor":                           # ya se ve: la próxima vez, otra vuelta con otros cuadros
            self.llego.pop("mejor", None)
        self.entregar({"escena": e}, parte=True)

    # Un evento YA analizado que se vuelve a armar (lo de casi siempre): lo que se sabe de él llega de golpe y a los 15 a 60 s
    # empieza Armar. Todo lo que hay sale por turnos cortos, en este orden, sin esperar a que «pase» nada
    YA_S = {"dia": 4.6, "mural": 11.8, "mejor": 0.0, "caras": 9.0, "oido": 9.2, "mira": 13.4}

    def _director_ya(self, t):
        va, desde = self.escena, self.escena_t
        nombres = self.llego.get("nombres", 0.0) > self.salio.get("nombres", 0.0) and _mejora(2615)      # recién renombrados
        if va == "dia":                              # desde sus últimas cifras (llegan en dos o tres veces)
            desde = max(desde, min(self.res_t, desde + 3.5))
        # (con frases que leer, cada toma de «La IA mira» tarda más: su turno son dos enteras)
        if va and t - desde < (3.0 if nombres else max(self.YA_S.get(va, 11.0), 2 * self.mira_s + 0.2 if va == "mira" else
                                                      self.mej_s if va == "mejor" else 0)):
            return
        otras = ["nombres"] if nombres else [e for e in self.YA_S if e != va and (e == "dia" or e in self.hay) and _mejora(self.NUMERO[e])]
        if otras:
            self._entra(min(otras, key=lambda e: self.salio.get(e, 0.0)), t)

    def _director(self, t):
        if not self.dia_hay:                         # (sin el día la página enseña la de siempre: AnalisisEscena.ocupa)
            return
        if FORZAR and FORZAR in self.hay | {"dia"}:      # ver_escena.py --escena (y al acabar su turno, otra vez desde el principio)
            if self.escena != FORZAR or t - self.escena_t >= max(8.0, self._turno(FORZAR)):
                self._entra(FORZAR, t)
            return
        # (23-dic, mejora 2822) mientras Whisper escucha, la página es esa (VISTO en una boda: 5 minutos paseando por lo de antes)
        if self.voz_hay and (self.voz_on or self.escena == "voz" and t - self.voz_t < self.voz_s):
            if self.escena != "voz":
                self._entra("voz", t)
            return
        # lo que acaba de pasar y no se repite: ya sabe quién es quién. (VISTO en una boda: por turnos no le tocó hasta 21 minutos después)
        if self.urge and not self.ya and (self.escena == self.urge or not self.escena or t - self.escena_t >= 5.0):
            va, self.urge = self.urge, ""
            if self.escena != va:
                self._entra(va, t)
            else:
                self.escena_t = t                    # (si ya estaba la nube, su turno empieza ahora)
            return
        if self.ya:
            self.urge = ""
            return self._director_ya(t)
        pasa = [e for e, c in self.llego.items() if t - c <= self.SIGUE_S[e] and _mejora(self.NUMERO[e])]
        # (mientras mide, la película; pero no con la misma toma: sin ninguna nueva en 11 s, el día, que sí crece)
        if self.midiendo and "moviola" in self.hay and "moviola" not in pasa and _mejora(2610) and self.enviadas and t - self.enviadas[-1] < 11.0:
            pasa.append("moviola")
        va, lleva = self.escena, t - self.escena_t
        nueva = va
        # (VISTO en un análisis nuevo: «2 tomas» y la página vacía 16 s) con unas pocas medidas todavía no hay día que enseñar:
        # sigue el material de antes, con su calidad, hasta la primera toma en la película
        if not va and not pasa and self.midiendo and len(self.orden) < 12 and t - self.mide_t < 24.0 and _mejora(2610):
            return
        if not pasa:
            nueva = va or ("dia" if self.dia_hay and _mejora(2611) else "")
            if va and lleva >= max(self.DESCANSO_S, self._turno(va)):      # nada nuevo en un rato: una vuelta por lo ya visto (todo sigue vivo)
                otras = [e for e in self.hay | {"dia"} if e not in (va, "nombres", "moviola") and _mejora(self.NUMERO[e])]
                nueva = min(otras, key=lambda e: self.salio.get(e, 0)) if otras else va
        elif va not in pasa:
            if not va or lleva >= self._turno(va) or va in ("dia", "moviola"):
                nueva = min(pasa, key=lambda e: self.salio.get(e, 0))
        elif len(pasa) > 1 and lleva >= self._turno(va):
            nueva = min((e for e in pasa if e != va), key=lambda e: self.salio.get(e, 0))
        elif len(pasa) == 1 and lleva >= self.RATO_S and not (self.con_nota and _mejora(2823)):      # (con sus notas, «La IA mira» le da el relevo: self.recien)
            otras = [e for e in self.hay if e not in pasa and e not in ("nombres", "moviola") and _mejora(self.NUMERO[e])]
            if otras:
                nueva = min(otras, key=lambda e: self.salio.get(e, 0))
        # (2619 y 2823) una sola cosa durante minutos (la cámara lenta: hasta una hora): cada tanto, lo mejor que encontró
        if nueva == va and va not in ("mejor", "voz") and lleva >= self.LARGO_S and "mejor" in self.hay and _mejora(2619):
            nueva = "mejor"
        if nueva and nueva != va:
            self._entra(nueva, t)

    def _material(self):
        """Los archivos del evento que ya listó la ventana y aún no se miden: su hora, la del nombre (si la trae)."""
        mat = dict(getattr(self.v, "_rutas_mat", None) or {})
        if self.espera and mat:                      # en la sala se quitan carpetas: lo que ya no está sale del día
            for n in [n for n in self.tomas if not any(q in mat for q in self._nombres(n))]:
                del self.tomas[n]
            self.orden = [n for n in self.orden if n in self.tomas]      # (con menos de tres, `_dia` no lo rehace)
        for n, par in mat.items():
            if n not in self.tomas and n not in self.alias and _hora_del_nombre(n) is not None:
                x = self._toma(n)
                x["t0"], x["tipo"] = _hora_del_nombre(n), par[1]

    def _camara(self, x):
        """La cámara de una toma; sin medir aún, la de las que se llaman igual («VID_#_#.mp4»)."""
        def molde(n):
            return re.sub(r"\d+", "#", os.path.splitext(n)[0])
        # (ya medida y sin cámara: el archivo no la dice. Y los nombres que pone el programa —«VIDEO HORIZONTAL 001…»— son
        # iguales para todas: VISTO en una boda, las de una Sony salían en la fila del iPhone)
        if x["cam"] or x["medida"] or re.match(r"(?:VIDEO|DRON|FOTO) ", x["nombre"]):
            return x["cam"]
        m = molde(x["nombre"])
        return next((y["cam"] for y in self.tomas.values() if y["cam"] and molde(y["nombre"]) == m), "")

    # ---------------------------------------------------------------- «El día»: cada toma en su hora real
    HUECO_S = 40 * 60          # sin grabar más que esto: otra tanda, y el hueco se encoge (con su marca)

    def _sin_hora(self, x):
        """¿La hora de esta toma no vale? Lo dice el análisis (reloj «dudoso»: a esas las ordena por lo que se ve). Mientras
        aún no clasifica, la que cae a más de dos días del evento: una cámara con el reloj sin poner (VISTO: 2018)."""
        if x["t0"] is None or x.get("duda") is not None:
            return x["t0"] is None or bool(x["duda"])
        return bool(self.centro_t) and abs(x["t0"] - self.centro_t) > 2.5 * 86400

    def _cuando(self, x, s=0.0, si_no=None):
        """La hora de una toma, para enseñarla. Con el reloj de su cámara mal puesto no sería verdad: su momento, si se sabe."""
        if x.get("t0") and not self._sin_hora(x):
            return time.strftime("%H:%M", time.localtime(x["t0"] + s))
        if si_no is not None:
            return si_no
        import linea_dia
        m = re.search(r"\((MAQUILLAJE|CEREMONIA|IGLESIA|FIESTA)\)", x.get("nombre") or "")      # (el que lleva en el nombre, si aún no clasifica)
        return linea_dia.NOMBRE.get(x.get("mom") or (m.group(1).replace("CEREMONIA", "IGLESIA") if m else ""), "Sin hora")

    def _en_su_evento(self, frase):
        """Lo que contó la IA de una toma, con las palabras de su evento: en una boda la festejada es la novia."""
        if self._tipo() != "boda" or not frase:
            return frase
        return re.sub(r"\b(la |una )?(?:festejada|quinceañera)\b", lambda m: (m.group(1) or "") + "novia", frase, flags=re.I)

    def _tandas(self, hay):
        """Las tomas del día en tandas: seguidas mientras no pase HUECO_S sin grabar. -> [[(toma, segundo en que va)]] y si la
        primera es la de las que no tienen hora: van delante hasta que el análisis dice detrás de cuál va cada una."""
        self.centro_t = 0.0
        if any(x.get("duda") is None for x in hay):
            ts = sorted(x["t0"] for x in hay if x["t0"] is not None)
            ts = [a for a in ts if abs(time.time() - a) < 400 * 86400] or ts       # (el reloj sin poner da años de antes)
            self.centro_t = ts[len(ts) // 2] if ts else 0.0
        con = sorted(((x, x["t0"]) for x in hay if not self._sin_hora(x)), key=lambda q: (q[1], q[0]["nombre"]))
        sin = sorted((x for x in hay if self._sin_hora(x)), key=lambda x: (x.get("pos", -1), x["t0"] or 0.0, x["nombre"]))
        antes, tras = [], {}
        for x in sin:
            k = -1
            if x.get("pos") is not None:
                k = max((i for i, (y, _s) in enumerate(con) if y.get("pos", 1e9) < x["pos"]), default=-1)
            (antes if k < 0 else tras.setdefault(k, [])).append(x)
        tandas = []
        for i, (x, s) in enumerate(con):
            if not tandas or s - max(b + y["dur"] for y, b in tandas[-1]) > self.HUECO_S:
                tandas.append([])
            tandas[-1].append((x, s))
            if i in tras:                            # entre ella y la siguiente, repartidas
                a = s + x["dur"]
                b = con[i + 1][1] if i + 1 < len(con) and con[i + 1][1] - a <= self.HUECO_S else a + 45.0 * (len(tras[i]) + 1)
                tandas[-1] += [(y, a + (max(b, a) - a) * (n + 1.0) / (len(tras[i]) + 1)) for n, y in enumerate(tras[i])]
        if antes:
            tandas.insert(0, [(x, 60.0 * n) for n, x in enumerate(antes)])
        return tandas, bool(antes)

    def _dia(self, t):
        if t - self.dia_t < 0.4 or self.dia_v == len(self.tomas):
            return
        self._material()
        hay = [x for x in self.tomas.values() if x["t0"] is not None or x.get("pos") is not None]
        if len(hay) < 3:
            if self.espera and self.dia_hay:         # se quitó una carpeta de la sala: el día que se enseñaba ya no es ese
                self.dia_hay = False
                self.entregar({"dia": None}, parte=True)
            return
        self.dia_t, self.dia_v, self.dia_hay = t, len(self.tomas), True
        # el ancho de cada tanda, según lo que dura y cuántas tomas trae
        tandas, sin_hora = self._tandas(hay)
        aire = 0.058 if sin_hora and len(tandas) > 1 else 0.022      # (24-dic) la hora en que empieza el día va delante de su primera toma: ahí en medio
        libre = 1.0 - 0.022 * (len(tandas) - 1) - (aire - 0.022)
        peso = [(0.0 if sin_hora and not k else math.sqrt(max(60.0, tn[-1][1] + tn[-1][0]["dur"] - tn[0][1]))) + 9.0 * len(tn)
                for k, tn in enumerate(tandas)]
        minimo = min(0.02, 0.8 / len(hay))
        de = {x["nombre"]: self._camara(x) for x in hay}
        cuenta = {}
        for c in de.values():
            cuenta[c] = cuenta.get(c, 0) + 1
        cams = sorted((c for c in cuenta if c), key=lambda c: (-cuenta[c], c))[:4]
        if cuenta.get("") and len(cams) < 4:         # aún sin saber de qué cámara: en su propia fila
            cams.append("")
        x0, horas, filas = 0.0, [], []
        for k, (tn, p) in enumerate(zip(tandas, peso)):
            w = libre * p / sum(peso)
            suelta = sin_hora and not k              # las que no tienen hora: una tras otra, todas igual de anchas
            a, b = tn[0][1], max(tn[-1][1] + (60.0 if suelta else tn[-1][0]["dur"]), tn[0][1] + 60.0)
            ult = {}
            for x, s in tn:
                fila = cams.index(de[x["nombre"]]) if de[x["nombre"]] in cams else 0
                u = (s - a) / (b - a)
                an = max(minimo, w * (48.0 if suelta else x["dur"]) / (b - a))
                px = max(x0 + u * (w - minimo), ult.get(fila, -1.0))
                ult[fila] = px + an + 0.0012
                filas.append((x, px, an, fila))
            pasa = max(ult.values()) - (x0 + w)       # las que se empujaron: la tanda se aprieta para caber
            if pasa > 0:
                f = w / (w + pasa)
                filas = [(x, x0 + (px - x0) * f, an * f, fl) if px >= x0 else (x, px, an, fl) for x, px, an, fl in filas]
            de_verdad = [q for q in tn if not self._sin_hora(q[0])]
            horas.append([round(x0, 4), round(w, 4), "", ""] if suelta else
                         [round(x0, 4), round(w, 4), time.strftime("%H:%M", time.localtime(a)),
                          time.strftime("%H:%M", time.localtime(max(s + x["dur"] for x, s in de_verdad)))])
            x0 += w + (aire if suelta else 0.022)
        # (24-dic) cada cámara, su dibujo (el nombre, para el lector de pantalla)
        cams = [[c or ("Otra cámara" if any(x["medida"] and not x["cam"] for x in hay) else ""), _aparato(c)] for c in cams]
        # los momentos, ya clasificado: de su primera a su última toma (dos que se pisan se parten a la mitad)
        import linea_dia
        moms = {}
        for x, px, an, _f in filas:
            if x["mom"]:
                a, b, ps = moms.get(x["mom"], (9.0, 0.0, []))
                moms[x["mom"]] = (min(a, px), max(b, px + an), ps + [px + an / 2])
        tramos = []
        for m in sorted(moms, key=lambda m: sorted(moms[m][2])[len(moms[m][2]) // 2]):
            a, b, _ps = moms[m]
            if tramos and a < tramos[-1][1]:
                c = (a + tramos[-1][1]) / 2.0
                tramos[-1][1], a = c - 0.004, c + 0.004
            fo, vi, mi, horas_ = self.cuentas.get(m[:1], (0, 0, 0.0, ""))
            fo = min(fo, sum(1 for x in self.tomas.values() if x["tipo"] == "foto" and x["mom"][:1] == m[:1]))      # sin las capturas
            dice = [("%d foto%s" % (fo, "" if fo == 1 else "s")) if fo else "",
                    ("%d video%s" % (vi, "" if vi == 1 else "s")) if vi else "", ("%s min" % _coma(mi, 0)) if mi >= 1 else ""]
            tramos.append([a, b, m[:1], linea_dia.NOMBRE.get(m, m.title()), "  ·  ".join(d for d in dice if d)])
        # debajo de cada uno, su nombre, sus cuentas y sus cuadros: con su sitio aunque el momento sea corto (VISTO: una boda con
        # la iglesia en un sexto del día, y lo suyo encima de lo de la fiesta)
        sitio, cabe = [q[0] for q in tramos], min(0.17, 0.94 / max(1, len(tramos)))
        for k in range(1, len(sitio)):
            sitio[k] = max(sitio[k], sitio[k - 1] + cabe + 0.012)
        for k in range(len(sitio) - 1, -1, -1):
            sitio[k] = max(0.0, min(sitio[k], (sitio[k + 1] - 0.012 if k + 1 < len(sitio) else 1.0) - cabe))
        sitio.append(1.012)
        self.orden = [x["nombre"] for x, _p, _a, _f in filas]
        self.dia_sitio = {x["nombre"]: (px, an, fila) for x, px, an, fila in filas}
        self.entregar({"dia": {"id": self.k * 1000 + len(self.tomas), "tandas": horas, "cams": cams,
                               "u": [x["i"] for x, _p, _a, _f in filas],
                               "t": [[round(px, 4), round(an, 4), fila, 1 if x["medida"] else 0, x["color"], x["mom"][:1], x["tipo"][:1]]
                                     for x, px, an, fila in filas],
                               "m": [[round(a, 4), round(max(0.01, b - a), 4), le, no, tx, round(sitio[k], 4),
                                      round(sitio[k + 1] - 0.012 - sitio[k], 4)] for k, (a, b, le, no, tx) in enumerate(tramos)]}}, parte=True)

    def _tine(self, t):
        """El color medio de las tomas ya medidas que aún no lo tienen (de un cuadro suyo): se encienden todas en el día."""
        falta = [x for x in self.tomas.values() if x["medida"] and not x["color"] and x["tipo"] != "foto" and t >= x.get("tinta_t", 0.0)]
        if not falta:
            return
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QImageReader
        if self.ya:                                  # (el evento entero de una vez: de la mañana a la noche)
            falta.sort(key=lambda x: x["t0"] or 0)
        for x in falta[:7 if self.ya else 3]:
            cu = self._cu(x["nombre"], t)
            x["tinta_t"] = t + 4.0
            if not cu:
                continue
            r = QImageReader(cu[len(cu) // 2][1])
            r.setScaledSize(QSize(6, 4))
            f = r.read()
            if f.isNull():
                continue
            cs = [f.pixelColor(a, b) for a in range(6) for b in range(4)]
            x["color"] = self._vivo(sum(c.redF() for c in cs) / 24, sum(c.greenF() for c in cs) / 24, sum(c.blueF() for c in cs) / 24)
            self.dia_v = ""

    # ---------------------------------------------------------------- la tira de la sala de espera (mejora 2617, AnalisisEspera.qml)
    CARTA_S = 3.8              # cada tarjeta, al menos esto
    VUELTA = 14                # sin nada nuevo: una vuelta por el día con estas tomas, y se queda quieta

    def _carta(self, t):
        """Una tarjeta a la vez: la toma recién medida (su película y cuánto sirve), quién es la festejada, lo que se oye o lo
        que la IA acaba de ver en otra. La siguiente la manda a su hora del día."""
        if not _mejora(2617) or not self.dia_hay or t - self.carta_t < self.CARTA_S:
            return
        c = None
        for de in sorted(("mide", "persona", "oye", "mira", "juzga"), key=lambda q: self.cartas_de.get(q, 0.0)):
            c = getattr(self, "_carta_" + de)(t)
            if c:
                self.cartas_de[de] = t
                break
        if not c and t - self.carta_t > self.CARTA_S + 1.4:
            c = self._carta_vuelta(t)
        if not c:
            self.carta_t = max(self.carta_t, t - self.CARTA_S + 0.9) if self.carta_n else self.carta_t
            return
        self.carta_t = t
        self.carta_n += 1
        x = self._x(c.pop("nombre"))
        s = c.pop("s", 0.0)
        c["pista"] = " · ".join(p for p in (self._cuando(x, s) if x else "", c.get("pista", "")) if p)
        c.update(id=self.k * 1000 + self.carta_n, i=x.get("i", -1))
        self.entregar({"carta": c}, parte=True)

    def _carta_nota(self, nombre, vs, t):
        """(2618) La tarjeta de lo mejor que la IA vio en una toma: ese cuadro, con su frase y su nota; None sin notas."""
        v = max((v for v in vs if v[2] == 1 and _nota(v) >= 7), key=lambda v: (_nota(v), len(self._momentos(v))), default=None)
        c = self._carta_cuadro(nombre, v[0], t, _frase(v), [[self.ICONO.get(e, "brillo"), "#E2B04F"] for e in self._momentos(v)
                                                            if self._creible(e, _frase(v))]) if v is not None else None
        return dict(c, nota=_nota(v)) if c else None

    def _carta_cuadro(self, nombre, s, t, pista, iconos=()):
        """El cuadro de ese segundo y, a su lado, lo que pasa en él: `iconos` = [[dibujo, color]]. (`pista`: para el lector de pantalla)"""
        cu = self._cu(nombre, t)
        ruta = min(cu, key=lambda c: abs(c[0] - s))[1] if cu else getattr(self, "foto_va", {}).get(nombre)
        if not ruta:
            return None
        return {"nombre": nombre, "s": s, "url": self._marco(ruta, "%s|c%.1f" % (nombre, s), 168.0, 94.5, 13), "r": 168.0 / 94.5,
                "pista": pista, "iconos": list(iconos)[:3]}

    def _carta_mide(self, t):
        pend = [n for n in self.cola_m if n not in self.cartas_ya and n in self.tomas]
        for n in reversed(pend[-14:]):
            cu = self._cu(n, t)
            if len(cu) >= 3:
                break
        else:
            return None
        self.cartas_ya.add(n)
        x = self.tomas[n]
        url, color = self._pelicula(self.k * 1000 + self.carta_n + 1, x, cu, 0.66, "carta", 34)
        if color:
            x["color"], self.dia_v = color, ""
        b, d = _num(x["j"].get("b")), x["dur"]       # (24-dic) cuánto sirve lo dice su aro
        return {"nombre": n, "url": url, "r": self.ANCHO / float(self.ALTO), "f": round(min(1.0, b / max(0.1, d)), 3), "bien": b >= 0.25,
                "pista": "Sirve entera: %s" % _dura(d) if b >= d - 0.25 else "Sirven %s de %s" % (_dura(b), _dura(d))}

    def _carta_persona(self, t):
        p, self.prota = self.prota, None
        return p

    def _carta_oye(self, t):
        con = [n for n in self.oido_cola if self._especial(self.oye[n])]
        if not con:
            return None
        n = max(con, key=self._trae)
        self.oido_cola = [q for q in self.oido_cola if q not in con]
        j, ks = self.oye[n], self._especial(self.oye[n])
        de = {k: (no, c) for k, no, c, _u in self.SONIDO}
        v = _abre(j.get(ks[0]))
        return self._carta_cuadro(n, (v.index(max(v)) + 0.5) * _num(j.get("p"), 4.0), t, "Se oyen " + ", ".join(de[k][0] for k in ks[:3]),
                                  [[self.ICONO[k], de[k][1]] for k in ks])

    def _carta_mira(self, t):
        while self.mira_cola:
            d = self._dato_mira(t, *self.mira_cola.pop())
            if d:
                self.mira_cola = []
                self._pon_mira(d, t)                 # también para la página: al pulsar «Empezar» ya la tiene
                sirve = [m for m in d["marcas"] if not m[1]] or d["marcas"]
                c = self._carta_cuadro(d["nombre"], sirve[len(sirve) // 2][0] * d["dur"], t, d["frase"]) if d["frase"] else None
                return dict(c, **({"f": 1.0, "bien": d["ver"] != "mala"} if d["ver"] else {"iconos": [["ojo", "#E2B04F"]]})) if c else None
        return None

    def _carta_juzga(self, t):
        for n in list(reversed(self.juicio))[:8]:
            if ("j", n) in self.cartas_ya:
                continue
            self.cartas_ya.add(("j", n))
            c = self._carta_nota(n, self.juicio[n], t)
            if c:
                return c
            v = max((v for v in self.juicio[n] if v[2] == 1 and (self._momentos(v) or "sonrisa" in (v[1] or ""))),
                    key=lambda v: len(self._momentos(v)), default=None)
            if v is not None:
                es = self._momentos(v)[:3] or ["sonrisa"]
                c = self._carta_cuadro(n, v[0], t, ", ".join(self.MOMENTO[e] for e in es).capitalize(), [[self.ICONO.get(e, "brillo"), "#E2B04F"] for e in es])
                if c:
                    return c
        return None

    def _carta_vuelta(self, t):
        import linea_dia
        con = [x for x in (self._x(n) for n in self.orden) if x and x["tipo"] != "foto" and x["medida"]]
        total = min(self.VUELTA, len(con))
        while self.vuelta_n < total and not self.midiendo:
            x = con[int((self.vuelta_n + 0.5) * len(con) / total)]
            self.vuelta_n += 1
            c = self._carta_nota(x["nombre"], self._juzgado(x["nombre"]), t)
            if c:
                return c
            le = x["mom"][:1]
            c = self._carta_cuadro(x["nombre"], x["dur"] / 2.0, t, " · ".join(p for p in (linea_dia.NOMBRE.get(x["mom"], "") if le else "", _dura(x["dur"])) if p),
                                   [[ICONO_MOMENTO[le], self.COLOR_MOM[le]]] if le in ICONO_MOMENTO else [])
            if c:
                return c
        return None

    # ---------------------------------------------------------------- «La moviola»: la toma, su película y lo medido
    def _moviola(self, t):
        if not _mejora(2610) or not (self.midiendo or self.escena == "moviola" or t - self.fin_medir < 14.0):
            return
        pend = [n for n in self.cola_m if n not in self.vistas_m and n in self.tomas]
        if not pend or len(self.enviadas) >= 2 and t - self.enviadas[-2] < 5.0:
            return
        if self.enviadas and t - self.enviadas[-1] < 2.4:
            return
        # la más nueva que ya tenga sus cuadros. (23-dic, MEDIDO en una boda de 137) la IA los guarda por tandas, de 25 a 90 s
        # después de medir la toma: mirando solo las últimas 14 no había ninguna y la página se quedaba 33 s con la misma
        n, con = None, [q for q in reversed(pend) if self.cuadros.suyas(self._nombres(q), self._x(q).get("tam") or 0)]
        # al paso de las que le quedan: con pocas, despacio (VISTO en un XV: se le acababan y se quedaba 36 s en la última)
        if self.midiendo and self.enviadas and t - self.enviadas[-1] < (2.4 if len(con) > 6 else 4.4 if len(con) > 3 else 6.5):
            return
        for q in con[:12]:
            cu = self._cu(q, t)
            if len(cu) >= 3:
                n = q
                break
        if n is None:
            n, cu = self._saca_tres(pend, t)
            if n is None:
                return
        x = self.tomas[n]
        self.vistas_m.add(n)
        self.enviadas = (self.enviadas + [t])[-4:]
        self.n_mov += 1
        ident = self.k * 1000 + self.n_mov
        pel, color = self._pelicula(ident, x, cu)
        x["color"] = color or x["color"]
        tra = self._traza(ident, x)
        j, malos = x["j"], self._juntar(x["j"].get("x") or [], x["dur"])
        # (24-dic) su nombre, su cámara y por qué se corta cada trozo, solo para el lector de pantalla
        dato = {"id": ident, "pelicula": pel, "traza": tra, "luz": self._luz(ident, x, cu), "dur": x["dur"], "bueno": _num(j.get("b")),
                "hora": self._cuando(x, si_no=""), "i": x.get("i", -1), "malos": malos,
                "pista": " · ".join(p for p in [n, x["cam"], j.get("f") or "", "%dp" % j["i"] if j.get("i") else ""] + ["%s %s s" % (MOTIVO.get(m[2], "no sirve"), m[3]) for m in malos] if p),
                "nit": self._corta(j.get("q")), "pul": self._corta(j.get("p")), "lum": self._corta(j.get("l")), "son": self._corta(j.get("s"))}
        self.cola_t = (self.cola_t + [dato])[-4:]
        self.entregar({"tomas": list(self.cola_t)}, parte=True)
        self._llega("moviola", t)
        self.dia_v = ""

    def _saca_tres(self, pend, t):
        """Ninguna toma medida tiene cuadros todavía (al empezar, y entre tanda y tanda): los tres de la última se sacan aquí, de
        su video y en otro hilo. (nombre, cuadros) cuando ya están; si no, (None, [])."""
        if self.tres:
            n, claves, desde = self.tres
            if all(c in self.grandes for c in claves):
                self.tres, cu = None, [(float(c.rsplit("|", 1)[1]), self.grandes[c]) for c in claves if self.grandes[c]]
                if len(cu) == 3 and n in pend:
                    return n, cu
            elif t - desde < 25.0:
                return None, []
            self.tres = None
        import rendimiento
        if self.enviadas and t - self.enviadas[-1] < 3.4 or rendimiento.liviano_ya():
            return None, []
        rutas_de = getattr(self.v, "_rutas_mat", None) or {}
        for n in reversed(pend):
            x = self.tomas[n]
            par = next((rutas_de[q] for q in self._nombres(n) if q in rutas_de), None)
            if x["dur"] >= 2.5 and par and n not in self.tres_ya:
                self.tres_ya.add(n)
                pide = [("%s|%.1f" % (n, x["dur"] * f), par[0], x["dur"] * f, x.get("girar") or 0, 640) for f in (0.25, 0.5, 0.75)]
                self.tres = (n, [q[0] for q in pide], t)
                threading.Thread(target=self._saca_grandes, args=(pide,), name="datos_tres", daemon=True).start()
                break
        return None, []

    # ---------------------------------------------------------------- «Quién es quién»: las caras recortadas y su persona
    CARAS_MAX = 130            # en la nube

    def _a_cara(self, nombre, j, t):
        for archivo, alto in j.get("c") or []:
            self.caras_n += 1
            if archivo not in self.de_cara:
                self.de_cara[archivo] = nombre
                self.caras_pend.append((archivo, alto))
        self.car_llega = t

    def _redonda(self, archivo):
        """El recorte, redondo (la página no pone máscaras: 130 en una sola tanda de la tarjeta). «» si no está."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QTransform
        f = QImage(os.path.join(_carpeta_caras(), archivo))
        if f.isNull():
            return ""
        n = 144
        im = QImage(n, n, QImage.Format_ARGB32_Premultiplied)
        im.fill(0)
        p = QPainter(im)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        b = QBrush(f)
        b.setTransform(QTransform.fromScale(n / float(f.width()), n / float(f.height())))
        p.setBrush(b)
        p.setPen(QPen(QColor(244, 245, 245, 150), 2.6))
        p.drawEllipse(QRectF(2, 2, n - 4, n - 4))
        p.end()
        # (24-dic, VISTO con el equipo ocupado: 130 archivos por leer y la nube salía con cinco caras) de memoria: ni se escriben ni se leen
        return self._en_memoria("cara_" + os.path.splitext(archivo)[0], im)

    def _pon_cara(self, archivo):
        """El recorte en la lista de la nube; su sitio en ella (o -1)."""
        for k, c in enumerate(self.caras):
            if c[2] == archivo:
                return k
        u = self._redonda(archivo)
        if not u:
            return -1
        self.caras.append([u, self._x(self.de_cara.get(archivo, "")).get("i", -1), archivo, 0.0])
        return len(self.caras) - 1

    def _renueva(self, t):
        """La nube ya está llena y siguen llegando caras (VISTO en una boda: un minuto entero quieta, solo subía la cuenta): la que
        mejor se ve de las nuevas toma el sitio de la que peor se ve."""
        if t - self.cara_t < 0.45:
            return
        nueva = max((a for a, _alto in self.caras_pend), key=self._se_ve)
        self.caras_pend, self.cara_t = [], t
        k = min(range(len(self.caras)), key=lambda k: self._se_ve(self.caras[k][2]) + (9.0 if t - self.caras[k][3] < 7.0 else 0.0))
        if self._se_ve(nueva) > self._se_ve(self.caras[k][2]) and not any(c[2] == nueva for c in self.caras):
            u = self._redonda(nueva)
            if u:
                self.caras[k] = [u, self._x(self.de_cara.get(nueva, "")).get("i", -1), nueva, t]
        self._manda_caras()

    def _caras(self, t):
        if not _mejora(2612):
            return
        if self.caras_pend and len(self.caras) >= self.CARAS_MAX:
            self._renueva(t)
        elif self.caras_pend:
            antes = len(self.caras)
            for archivo, _alto in self.caras_pend[:7]:
                if len(self.caras) < self.CARAS_MAX:
                    self._pon_cara(archivo)
            self.caras_pend = self.caras_pend[7:]
            if len(self.caras) != antes or not self.caras_pend:
                self._manda_caras()
        if self.car_llega and self.caras:            # con alguna ya puesta («Borrar caché» se lleva los recortes: sin ellos, no sale)
            self._llega("caras", self.car_llega)
            self.car_llega = 0.0

    def _manda_caras(self):
        self.entregar({"caras": {"n": self.caras_n, "c": [c[:2] for c in self.caras]}}, parte=True)

    def _a_personas(self, _n, j, t):
        gente = j.get("p") or []
        if not gente or not _mejora(2612):
            return
        self.personas_n, self.res_v = int(_num(j.get("n"))), None
        if not gente[0][1]:                          # sin los recortes de la festejada (un evento de antes): solo la cifra
            return
        # al rearmar llega ANTES que el día: sin él no tiene horas ni sitio en la cinta; se hace en cuanto llegue (_a_dia)
        self.gente_j = None if any(self._x(n) for _a, n in gente[0][1]) else j
        if self.gente_j:
            return
        self.caras_pend = []
        tipo = self._tipo()
        protas = min(2 if tipo == "boda" else 1, len(gente))
        for _tomas, suyas in gente:
            for archivo, nombre in suyas:
                self.de_cara.setdefault(archivo, nombre)
        ve = self._se_ve
        # (los novios) sus retratos pasan a la par: los dos en la MISMA toma, a la misma hora
        juntos = []
        if protas == 2:
            a, b = ({n: r for r, n in suyas} for _t, suyas in gente[:2])
            juntos = sorted((n for n in a if n in b and min(ve(a[n]), ve(b[n])) >= 0), key=lambda n: -min(ve(a[n]), ve(b[n])) - 0.3 * max(ve(a[n]), ve(b[n])))[:9]
            juntos = [[[d[n], n] for n in sorted(juntos, key=lambda n: self._x(n).get("t0") or 0)] for d in (a, b)] if len(juntos) >= 4 else []
        # de quienes más salen, los doce que mejor se ven (un grupo de recortes de espaldas o borrosos no enseña a nadie)
        otros = sorted(gente[protas:], key=lambda p: -sorted(ve(r) for r, _n in p[1])[len(p[1]) // 2] if p[1] else 1.0)[:12]
        gente = gente[:protas] + [p for p in gente[protas:] if p in otros]
        filas = []
        for k, (n, suyas) in enumerate(gente):
            # sus mejores recortes (solo para elegir cuáles se enseñan)
            orden = sorted(suyas, key=lambda s: -ve(s[0]))[:5 if k >= protas else 9 if protas == 2 else 14]
            if k == 0:
                mejor = orden[0][0]
            if k < protas:                           # la festejada, en el orden del día
                orden = juntos[k] if juntos else sorted(orden, key=lambda s: self._x(s[1]).get("t0") or 0)
            ks = [q for q in (self._pon_cara(a) for a, _n in orden) if q >= 0]
            if ks:
                filas.append([n, ks])
            elif k == 0:                             # (la cara de otra persona no puede salir como la de la festejada)
                return
        if not self.caras_n:
            self.caras_n = len(self.caras)
        ella = []
        for q in filas[0][1]:
            x = self._x(self.de_cara.get(self.caras[q][2], ""))
            ella.append([q, x.get("i", -1), self._cuando(x, si_no="") if x else ""])
        marcas = sorted({self._x(n)["i"] for p in gente[:protas] for _a, n in p[1] if self._x(n)})
        quien = {"boda": "Los novios", "xv": "La festejada", "otro": "Quien más sale"}.get(tipo, "La persona festejada")
        total = max(1, int(_num(j.get("t"))))
        # (24-dic) quien celebra lleva su tiara o sus anillos; cuánto sale lo dice su aro (`pista`: solo para el lector de pantalla)
        corona, dice = CORONA.get(tipo, ""), "%s · en %s de %d tomas" % (quien, " y ".join(str(p[0]) for p in gente[:protas]), total)
        par = max(range(len(juntos[0])), key=lambda i: min(ve(juntos[0][i][0]), ve(juntos[1][i][0]))) if juntos else 0      # (los dos en la misma toma, donde mejor se ven)
        qs = [q for q in ([self._pon_cara(d[par][0]) for d in juntos] if juntos else [self._pon_cara(mejor)] + [f[1][0] for f in filas[1:protas]]) if q >= 0]
        self.prota = {"nombre": "", "url": self.caras[qs[0]][0], "url2": self.caras[qs[1]][0] if len(qs) > 1 else "", "r": 1.9 if len(qs) > 1 else 1.0, "marcas": marcas,
                      "f": round(gente[0][0] / float(total), 3), "f2": round(gente[1][0] / float(total), 3) if len(qs) > 1 else 0, "corona": corona, "pista": dice} if qs else None
        self._manda_caras()
        self.entregar({"personas": {
            "id": self.k * 1000 + len(filas), "n": j.get("n", 0), "t": j.get("t", 0), "protas": min(protas, len(filas)),
            "corona": corona, "pista": dice, "p": filas, "ella": ella, "marcas": marcas}}, parte=True)
        self._llega("caras", t)
        self.urge = "caras"

    def _se_ve(self, archivo):
        """De 0 a 1, qué tan bien se ve un recorte: con luz, nítido, de frente, con color de piel y sin que la tiña una luz de
        color. Para elegir el retrato. (23-dic, CALIBRADO mirando los 256 de una boda y un XV: el de antes no distinguía una cara
        borrosa; así salen primero las nítidas y de frente. 0,7 ms cada una, casi todo dentro de Qt)"""
        v = self.ve.get(archivo)
        if v is None:
            v = self.ve[archivo] = self._mide_cara(os.path.join(_carpeta_caras(), archivo))
        return v

    @staticmethod
    def _mide_cara(ruta):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage, QPainter
        f = QImage(ruta)
        if f.isNull():
            return -1.0
        f, n = f.convertToFormat(QImage.Format_RGB32), f.width()

        def chica(im, w):
            return im.scaled(w, w, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

        def media(im):
            c = [chica(im, 8).pixelColor(i % 8, i // 8) for i in range(64)]
            return [sum(q) / 64.0 for q in ((x.redF() for x in c), (x.greenF() for x in c), (x.blueF() for x in c))]

        def dista(a, b):                             # cuánto se diferencian dos imágenes, en promedio
            r = QImage(a)
            p = QPainter(r)
            p.setCompositionMode(QPainter.CompositionMode_Difference)
            p.drawImage(0, 0, b)
            p.end()
            c = media(r)
            return c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11

        def tramo(x, a, b):
            return max(0.0, min(1.0, (x - a) / (b - a)))
        m = int(n * 0.2)
        g = f.copy(m, m, n - 2 * m, n - 2 * m)       # la cara, sin el pelo ni el fondo
        w, c = g.width(), media(g)
        luz, tinte = c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11, (max(c) - min(c)) / max(0.05, max(c))
        fino = dista(g, chica(chica(g, w // 3), w))  # lo que se pierde al achicarla: el detalle fino
        q = chica(g, 12)
        lado = dista(q, q.flipped(Qt.Horizontal)) / max(0.05, luz)       # de frente, las dos mitades se parecen
        r, v, z = media(q.copy(3, 3, 6, 6))
        piel = r > v >= 0.9 * z and (r - z) / max(0.05, r) > 0.13
        return (tramo(luz, 0.06, 0.34) * (1 - 0.6 * tramo(luz, 0.72, 0.95)) * (0.15 + 0.85 * tramo(fino, 0.005, 0.017))
                * (0.3 + 0.7 * (1 - tramo(lado, 0.13, 0.42))) * (1 - 0.8 * tramo(tinte, 0.55, 0.85)) * (1.0 if piel else 0.35))

    # ---------------------------------------------------------------- «El mural»: cada cuadro que la IA mira, volando a su sitio
    MURAL = (15.0, 86.0, 1120.0, 436.0)      # dónde cae, en el lienzo (AnalisisMural.qml): x, y, ancho y alto
    MURAL_MAX = 3600           # cuadros; con más, uno de cada tantos de cada toma
    CADA_S, CUANTOS = 3.0, 200                    # vision_ia.INSTANTES_CADA_S y _MAX (los mira `python datos_analisis.py`)
    MOMENTO = {"entrada": "la entrada", "votos": "los votos", "anillos": "los anillos", "beso": "un beso", "primer_baile": "el vals",
               "baile": "bailan", "brindis": "el brindis", "pastel": "el pastel", "risas": "risas", "lagrimas": "lágrimas",
               "sonrisa": "sonrisas"}
    # (24-dic, la persona: «menos texto es mejor») el dibujo de cada momento y de cada sonido, y su nombre en una palabra
    ICONO = {"entrada": "iglesia", "votos": "frase", "anillos": "anillos", "beso": "corazon", "primer_baile": "nota", "baile": "fiesta",
             "brindis": "copa", "pastel": "pastel", "risas": "risa", "lagrimas": "lagrima", "sonrisa": "risa", "prepara": "pincel", "mejores": "estrella",
             "aplausos": "aplausos", "vitores": "fiesta", "llanto": "lagrima", "campanas": "campana", "habla": "microfono", "musica": "nota"}
    PALABRA = {"entrada": "Entrada", "votos": "Votos", "anillos": "Anillos", "beso": "Beso", "primer_baile": "Vals", "baile": "Baile", "brindis": "Brindis",
               "pastel": "Pastel", "risas": "Risas", "lagrimas": "Lágrimas", "sonrisa": "Sonrisas", "prepara": "Preparativos", "mejores": "Lo mejor"}
    SOLO = {"votos": ("boda",), "anillos": ("boda", "xv"), "primer_baile": ("boda", "xv")}       # vision_ia.INSTANTE_SOLO
    NO_SIRVE = {"techo": "al techo", "piso": "al piso", "pared": "a una pared", "tapado": "algo tapa", "equipo": "la cámara tapa",
                "nada": "no se ve nada", "de_cabeza": "ladeada", "al_reves": "al revés", "estorbo": "algo delante",
                "sin_cabeza": "de espaldas o sin cabeza", "sin_cara": "sin caras", "texto_encima": "un logo o una pantalla"}
    ICONO_NO = {"techo": "al_techo", "piso": "al_piso", "tapado": "sin_ver", "equipo": "sin_ver", "estorbo": "sin_ver", "nada": "sin_ver", "de_cabeza": "refrescar",
                "al_reves": "refrescar", "sin_cabeza": "sin_cara", "sin_cara": "sin_cara", "texto_encima": "texto"}

    def _tipo(self):
        return str((getattr(self.v, "est", None) or {}).get("tipo_evento") or "xv")

    def _segundos(self, dur):
        """Los segundos de una toma que la IA mira (vision_ia._tiempos)."""
        if dur <= 0:
            return []
        paso, out = max(self.CADA_S, dur / float(self.CUANTOS)), []
        s = paso / 2.0
        while s < dur - 0.3:
            out.append(s)
            s += paso
        return out or [dur / 2.0]

    def _arma_mural(self):
        """Las hojas de fotos (interfaz/mosaico_dia.py), con sitio para todos los cuadros que la IA va a mirar."""
        self.mur_tomas = [n for n in self.orden if self.tomas[n]["tipo"] == "video"]
        total = max(self.mur_k[1], sum(len(self._segundos(self.tomas[n]["dur"])) for n in self.mur_tomas))
        if total < 12:
            return
        import mosaico_dia
        import rendimiento
        self.mur_salto = int(math.ceil(total / float(self.MURAL_MAX)))
        self.mur = mosaico_dia.Mosaico(int(1.12 * total / self.mur_salto) + 24, self.k, 3.0e6 if rendimiento.liviano_ya() else 8.0e6)
        sitio = {n: i for i, n in enumerate(self.orden)}
        self.juicio_pend.sort(key=lambda n: sitio.get(n, 0))      # si ya hay varias contestadas, de la mañana a la noche

    def _chica(self, nombre, s, cu):
        """El cuadro de ese segundo al tamaño de las hojas, o None. (De paso, su color: _color_de)"""
        from PySide6.QtCore import QRect, QSize, Qt
        from PySide6.QtGui import QImageReader
        c = min(cu, key=lambda c: abs(c[0] - s)) if cu else None
        if c is None or abs(c[0] - s) > 2.0:
            return None
        w, h = self.mur.tw, self.mur.th
        r = QImageReader(c[1])
        z = r.size()
        if not z.isValid() or not z.width():
            return None
        an = max(w, int(math.ceil(h * z.width() / float(z.height()))))
        al = max(h, int(math.ceil(an * z.height() / float(z.width()))))
        r.setScaledSize(QSize(an, al))
        r.setScaledClipRect(QRect((an - w) // 2, int((al - h) * 0.4), w, h))
        f = r.read()
        if f.isNull():
            return None
        cs = self.tintes.setdefault(nombre, [])
        if len(cs) < 6:
            cs.append(f.scaled(1, 1, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).pixelColor(0, 0))
        return f

    def _al_mosaico(self, nombre, t):
        """Los cuadros contestados de una toma, a su hoja y con lo que la IA dijo de cada uno. (Los que las medidas ya habían
        dejado fuera no los miró: esos no salen)"""
        import mosaico_dia as md
        self.mur_falta.pop(nombre, None)
        if nombre not in self.juicio:                # (se renombró mientras esperaba)
            return
        cu, suyos, siguen = self._cu(nombre, t), self.mur_de.setdefault(nombre, {}), set()
        for q, v in enumerate(self.juicio[nombre]):
            s = v[0]
            if v[2] == -1 or q % self.mur_salto:
                continue
            i = suyos.get(s)
            if i is None:
                if self.mur_n >= self.mur.n:         # (más de los que decía: no caben)
                    break
                f = self._chica(nombre, s, cu)
                if f is None:                        # (su cuadro aún no está guardado: se vuelve a mirar)
                    self.mur_falta[nombre] = t
                    continue
                i = suyos[s] = self.mur_n
                self.mur_n += 1
                self.mur.pon(i, f)
            siguen.add(s)
            moms = self._momentos(v) if v[2] == 1 else []
            self.mur_e[i] = (md.FUERA if v[2] == 0 else md.CLAVE if moms or _nota(v) >= self.MEJOR else md.SIRVE, _nota(v), moms, nombre, s)
        for s in [s for s in suyos if s not in siguen]:      # (la miró otra vez y esos ya no cuentan)
            self.mur_e.pop(suyos[s], None)

    def _color_de(self, nombre):
        """El color medio de una toma que no pasó por la moviola, de sus cuadros del mural: se enciende en el día."""
        x, m = self._x(nombre), self.tintes.get(nombre)
        if not x or x["color"] or not m:
            return
        x["color"] = self._vivo(sum(c.redF() for c in m) / len(m), sum(c.greenF() for c in m) / len(m), sum(c.blueF() for c in m) / len(m))
        self.dia_v = ""

    @staticmethod
    def _juicio_de(juicio, s):
        if not juicio:
            return None
        v = min(juicio, key=lambda v: abs(v[0] - s))
        return v if abs(v[0] - s) <= 1.6 else None

    def _momentos(self, v):
        """Los momentos clave de un cuadro que pueden pasar en este tipo de evento."""
        t = self._tipo()
        return [e for e in (v[1] or "").split(",") if e in self.MOMENTO and e != "sonrisa" and t in self.SOLO.get(e, (t,))]

    def _a_mira(self, nombre, j, t):
        nombre = self.alias.get(nombre, nombre)
        if _es_foto(nombre):                         # (el repaso trae también fotos y capturas: el mural es de los videos)
            return
        if nombre not in self.juicio:
            self.juicio_pend.append(nombre)
        filas = j.get("i") or []
        self.juicio[nombre] = [v[:4] if len(v) > 5 and _en_ingles(v[5]) else v for v in filas] if _mejora(2618) else [v[:4] for v in filas]
        self.mur_llega = t
        if self.ya:                                  # (las cifras del día, que ya está a la vista)
            self.res_v = None
        elif nombre not in self.recien_ya and any(_nota(v) for v in filas):
            self.recien_ya.add(nombre)
            self.recien = (self.recien + [(t, nombre)])[-6:]

    def _hay_cuadros(self, t):
        """¿Están los cuadros de las tomas del mural? («Borrar caché» se los lleva: sin ellos era una pared vacía.) En un
        análisis en vivo van saliendo: basta la primera; al rearmar tienen que estar los de un tercio."""
        if not self.mur_hay and t - self.mur_mira > 1.5:
            self.mur_mira = t
            hay = sum(1 for n in self.mur_tomas if self.cuadros.suyas(self._nombres(n), (self._x(n) or {}).get("tam") or 0))
            self.mur_hay = hay >= max(1, len(self.mur_tomas) / 3.0 if self.ya else 1)
        return self.mur_hay

    MURAL_S = 0.11             # por tic, dibujando lo juzgado (al rearmar llega el evento entero: unos 5 s)

    def _mural(self, t):
        if not (self.mur_k[1] or self.juicio):
            return
        self._mural_cifras()                         # (también las cuenta el resumen del día)
        if not _mejora(2613):
            return
        if self.mur is None and self.orden:
            self._arma_mural()
        if self.mur is None or not self._hay_cuadros(t):
            return
        # (2823) con menos de un décimo contestado era una pared vacía (VISTO, el primer minuto): mientras, «La IA mira» toma a toma
        # (31-dic, VISTO en la boda 82: 80 s de página vacía) y con los cuadros ya puestos: lo contestado llega después que la cuenta
        if self.mur_llega and len(self.mur_e) >= (8 if self.ya or self.mur_k[0] >= self.mur_k[1] else 24) and (
                self.ya or not _mejora(2823) or not self.mur_k[1] or self.mur_k[0] >= 0.1 * self.mur_k[1]):
            self._llega("mural", self.mur_llega)
            self.mur_llega = 0.0
        fin = time.perf_counter() + self.MURAL_S
        if not self.juicio_pend and self.mur_falta:
            n = min(self.mur_falta, key=self.mur_falta.get)
            if t - self.mur_falta[n] > 8.0:
                self.juicio_pend.append(n)
        while self.juicio_pend and time.perf_counter() < fin:
            n = self.juicio_pend.pop(0)
            self._al_mosaico(n, t)
            self._color_de(n)
        if self.escena == "mural":
            self._mural_turno(t)

    # lo que pasa en cada turno: [(segundo, qué)]. «nace»: salen todos de su hora del día y arman la pared; «lupa»: uno se
    # agranda con lo que la IA dijo de él; «notas»: se ordenan por su nota; «horas»: cada uno sobre su rato del día; «momento»: los de un momento se vienen al frente
    GUIONES = ([(0.0, "nace"), (2.7, "lupa"), (6.5, "notas"), (11.9, "momento"), (17.2, "momento")],
               [(0.0, "nace"), (2.7, "lupa"), (6.5, "horas"), (11.9, "momento"), (17.2, "momento")])
    GUION_YA = [(0.0, "nace"), (2.6, "notas"), (7.0, "momento")]

    def _mural_turno(self, t):
        if len(self.mur_e) < 8:
            return
        if self.mur_guion is None:                   # le acaba de tocar
            self.mur_guion = list(self.GUION_YA if self.ya else self.GUIONES[self.mur_vuelta % 2])
            self.mur_vuelta += 1
            self.mur_t, self.mur_libre = t, 0.0
        if self.mur.sucias:                          # las fotos primero: a la página, una hoja por vez (al salir, todas)
            d = self.mur.publica(1 if self.mur_que else 4)
            if d:
                self.entregar({"mural": d}, parte=True)
            if self.mur.sucias:
                return
        if self.mur_guion and t - self.mur_t >= self.mur_guion[0][0]:
            que = self.mur_guion.pop(0)[1]
            if que == "lupa":
                self._lupa(t)
            elif que == "nace":
                self._ordena("pared", t, True)
            elif que == "momento":
                e = self._siguiente_momento()
                if e:
                    self._ordena(e, t)
            elif que != "notas" or sum(1 for q in self.mur_e.values() if q[1]) >= 24:      # (sin notas, la pared se queda)
                self._ordena(que, t)
        elif self.mur_que and t >= self.mur_libre and len(self.mur_e) > len(self.mur_va):      # los que acaban de contestar
            self._ordena(self.mur_que, t)

    RETRATO = (80.8, 4.0, 988.4, 556.0)      # el video principal, en grande, en el lienzo (ArmadoFinal.qml: w1 y h1)

    def _retrato(self):
        """Para el final: los cuadros del día llegan de todas partes y forman entre todos la primera imagen del video terminado
        (ArmadoFinal.qml). Se deja listo al empezar a armar: aquí ya no se mueve nada más del mosaico."""
        m, e = self.mur, self.mur_e
        c = int(math.sqrt(len(e))) if m is not None else 0
        if c < 15:                                   # (con menos de 225 no se entiende la foto)
            return
        import random
        d = m.publica(4)
        if d:
            self.entregar({"mural": d}, parte=True)
        ids = sorted(e, key=lambda i: (e[i][0] == 4, random.random()))[:c * c]      # los que sirven, primero
        random.shuffle(ids)
        x0, y0, w, h = self.RETRATO
        sitios, tarda, usa = {}, {}, set(ids)
        for i in range(m.n):
            m.k[i] = 2 if i in usa else 0
            m.luz[i] = 0.0                           # (entran apareciendo: la escena está recortada y se veían partidos en el borde)
        for q, i in enumerate(ids):
            f, k = divmod(q, c)
            sitios[i] = (x0 + (k + 0.5) * w / c, y0 + (f + 0.5) * h / c, w / c / 40.0)
            tarda[i] = min(1.0, 0.72 * math.hypot((k + 0.5) / c - 0.5, (f + 0.5) / c - 0.5) / 0.71 + 0.28 * random.random())
            # de arriba y de los dos lados, los de cada mitad por el suyo (por abajo cruzaban encima de «Abrir carpeta»)
            a = math.pi * (1.0 + (k + random.uniform(-4.0, 5.0)) / float(c)) if random.random() < 0.7 else (math.pi if k < c / 2.0 else 0.0) + random.uniform(-0.25, 0.1)
            m.x[i], m.y[i], m.s[i] = 575.0 + 800.0 * math.cos(a), 300.0 + 440.0 * math.sin(a), random.uniform(1.8, 3.6)
        m.en_tira = False
        self.entregar({"retrato": {"id": self.k * 1000 + 900, "n": c * c, "ms": 2700, "reparte": 1.2, "curva": 0.0,
                                   "datos": m.viaja(sitios, {i: 2 for i in ids}, {i: 1.0 for i in ids}, tarda)}}, parte=True)

    def _siguiente_momento(self):
        """El momento que se viene al frente: el que más cuadros tiene de los que aún no han salido («mejores», los primeros)."""
        moms = dict(self.moms, mejores=self.mejores)
        for _ in range(2):
            faltan = [e for e in moms if moms[e] >= 4 and e not in self.focos_ya]
            if faltan:
                e = "mejores" if "mejores" in faltan else max(faltan, key=moms.get)
                self.focos_ya.append(e)
                return e
            self.focos_ya = []
        return ""

    def _ordena(self, que, t, nacen=False):
        """El mosaico pasa a ese orden: «pared», «notas» o un momento solo, a lo grande y con los demás detrás."""
        m, e, caja = self.mur, self.mur_e, self.MURAL
        todos = self.ya or bool(self.mur_k[1]) and self.mur_k[0] >= self.mur_k[1] and not self.juicio_pend
        van, sitio = set(self.mur_va), {n: k for k, n in enumerate(self.orden)}
        dia = sorted(e, key=lambda i: (sitio.get(e[i][3], 1e9), e[i][4]))      # de la mañana a la noche
        self.mur_va = dia if nacen or todos else [i for i in self.mur_va if i in e] + [i for i in dia if i not in van]
        ids, nuevos = self.mur_va, not nacen and que == self.mur_que
        for n, cs in self.mur_de.items():            # de dónde sale cada uno: su segundo, en la tira del día
            a = self.dia_sitio.get(n)
            if a:
                dur = max(1.0, self._x(n).get("dur") or 1.0)
                for s, i in cs.items():
                    m.tira[i], m.fila[i] = a[0] + a[1] * min(1.0, s / dur), a[2]
        d = {"que": que, "ms": 2300 if nacen else 1100 if nuevos else 1700, "reparte": 1.4 if nacen else 0.9, "curva": 0.0,
             "icono": "", "palabra": "", "cifras": [], "pista": "", "rot": [], "delante": 0}
        luz, tarda, delante = {i: 1.0 for i in ids}, {i: q / float(len(ids)) for q, i in enumerate(ids)}, ()
        if que == "pared":
            sitios, d["curva"] = m.pared(ids, caja, todos), 1.0
        elif que == "notas":
            hay = sorted({e[i][1] for i in ids if e[i][1]})
            grupos = [[i for i in dia if e[i][1] == k] for k in hay]
            x0, y0, w, h = caja
            sitios, topes = m.columnas(grupos, (x0, y0 + 4.0, w, h - 44.0))
            con = [e[i][1] for i in ids if e[i][1]]
            # (24-dic) debajo de cada columna, su nota; las que no sirven en rojo y las mejores en oro. Cuántos hay lo dice su alto
            media = _coma(sum(con) / float(len(con)))
            d["cifras"], d["pista"] = [["estrella", media, "E2B04F"]], "La nota de cada cuadro: de media, %s" % media
            d["rot"] = [[round(cx, 1), k, "oro" if k >= self.MEJOR else "rojo" if k <= 4 else ""] for k, (cx, _y) in zip(hay, topes)]
            tarda = {i: 0.55 * c / max(1, len(grupos) - 1) + 0.45 * q / len(g) for c, g in enumerate(grupos) for q, i in enumerate(g)}
        elif que == "horas":                         # abajo lo que no sirve; arriba, lo mejor
            orden = sorted(dia, key=lambda i: (e[i][0] != 4, e[i][1] or 6, e[i][0], e[i][4]))
            sitios = m.horas(orden, caja[1] + caja[3] + 12.0, caja[3] - 6.0, 1008.0)
            buenos = sum(1 for i in ids if e[i][0] != 4)
            d["cifras"] = [["check", buenos, "5CD69A"], ["x", len(ids) - buenos, "E5534B"]]
            d["pista"] = "Hora por hora: sirven %d de %d cuadros. Abajo lo que no, arriba lo mejor" % (buenos, len(ids))
            tarda = {i: 0.7 * m.tira[i] + 0.3 * q / len(orden) for q, i in enumerate(orden)}
        else:
            # (los mismos que cuenta arriba «Nota 9 y 10»: los que sirven)
            delante = [i for i in dia if e[i][0] != 4 and (e[i][1] >= self.MEJOR if que == "mejores" else que in e[i][2])]
            sitios = m.pared(ids, caja, True)
            sitios.update(m.grandes(delante, caja))
            luz = {i: 0.10 for i in ids}
            luz.update((i, 1.0) for i in delante)
            tarda = {i: 0.8 * q / max(1, len(delante)) for q, i in enumerate(delante)}
            horas = [self._cuando(self._x(e[i][3]), e[i][4], "") for i in delante]
            horas = sorted(h for h in horas if h)
            d["icono"], d["palabra"] = self.ICONO[que], self.PALABRA[que]
            d["pista"] = "%d cuadros%s" % (self.mejores if que == "mejores" else self.moms.get(que, len(delante)),
                                           " de %s a %s" % (horas[0], horas[-1]) if horas and horas[0] != horas[-1] else "")
            d["curva"], d["delante"] = 0.35, 1
        for i in ids:                                # los que no entran en este orden, se encogen en su sitio
            if i not in sitios:
                sitios[i], luz[i], tarda[i] = (88.0 + 1008.0 * m.x[i] if m.en_tira else m.x[i], m.y[i], 0.004), 0.0, 0.0
        fuera = {i: 0 for i in van if i not in e}    # (la IA los volvió a mirar y ya no cuentan)
        self.mur_viaje += 1
        d["datos"] = m.viaja(sitios, dict({i: e[i][0] for i in ids}, **fuera), luz, tarda, nacen, delante, que == "horas")
        d["id"] = self.k * 1000 + self.mur_viaje
        self.mur_que, self.mur_libre = que, t + d["ms"] / 1000.0 + 0.4
        self.entregar({"muralv": d}, parte=True)

    def _mural_cifras(self):
        """Cuántos lleva, los momentos que encontró (en cuadros que sirven) y los que no sirven, con su primer motivo.
        («revisados», como dice el análisis, y no «mirados»: los de en medio que no preguntó —mejora 2599— también cuentan)"""
        clave = (self.mur_k, len(self.juicio))
        if clave == self._cifras_v:
            return
        self._cifras_v = clave
        moms, malos, mot, vistos, sin_ver, self.mejores, self.con_nota, self.por_nota = {}, 0, {}, 0, 0, 0, 0, {}
        for vs in self.juicio.values():
            for v in vs:
                if v[2] == -1:                       # ya estaba fuera por las medidas: la IA no lo miró (y la línea sí lo cuenta)
                    sin_ver += 1
                    continue
                vistos += 1
                self.con_nota += _nota(v) > 0
                self.por_nota[_nota(v)] = self.por_nota.get(_nota(v), 0) + 1
                if v[2] == 0:
                    malos += 1
                    mot[v[3]] = mot.get(v[3], 0) + 1
                elif v[2] == 1:
                    for e in self._momentos(v):
                        moms[e] = moms.get(e, 0) + 1
                    self.mejores += _nota(v) >= self.MEJOR
        self.moms = moms
        mejores = sorted(moms, key=lambda e: -moms[e])[:3]      # (24-dic) pocos y grandes: lo demás ya se ve en la pared
        k = max(vistos, self.mur_k[0] - sin_ver)
        n = max(k, self.mur_k[1] - sin_ver)
        if _mejora(2823) and self.mur_k[1]:          # la misma cuenta que dice el análisis en ese segundo (VISTO: arriba «1461 de
            k, n = self.mur_k                        # 1564» y en el mural «1.211 de 1.315»)
        self.entregar({"muralc": {
            "k": k, "n": n, "malos": malos, "motivo": "No sirven: %s" % self.NO_SIRVE.get(max(mot, key=mot.get), "") if mot else "No sirven",
            "moms": ([["mejores", "estrella", self.mejores, "Con nota 9 y 10"]] if self.mejores >= 4 else []) +
                    [[e, self.ICONO[e], moms[e], self.PALABRA[e]] for e in self.MOMENTO if e in mejores]}}, parte=True)

    MEJOR = 9                  # (2618) desde esta nota, un cuadro es de los mejores: se vienen juntos al frente

    def _lupa(self, t):
        """Un cuadro ya contestado se agranda desde su sitio en la pared con lo que la IA dijo de él."""
        import random
        hechas = [n for n in self.juicio if self.mur_de.get(n)]
        if not hechas or self.mur_que != "pared":
            return
        quiere = ("mejor" if self.mejores else "mom", "mom", "malo", "mom", "bien")[self.lupas_n % 5]
        for intento in range(60):
            # las primeras veces, de las últimas tomas contestadas; después, de cualquiera
            n = hechas[-1 - min(len(hechas) - 1, int(random.random() ** (1 if self.ya else 2) * len(hechas)))]
            suyos = [i for i in self.mur_de[n].values() if i in self.mur_e and i not in self.lupas_ya]
            if not suyos:
                continue
            i = random.choice(suyos)
            nota, moms, s = self.mur_e[i][1], self.mur_e[i][2], self.mur_e[i][4]
            v = self._juicio_de(self.juicio[n], s)
            if v is None or i not in self.mur_va:
                continue
            es = {"malo"} if v[2] == 0 else {"mom" if moms else "bien"} | ({"mejor"} if nota >= self.MEJOR else set())
            # (lo que lleva su frase, primero)
            if intento < 15 and quiere not in es or self.con_nota and intento < 52 and (not nota or quiere not in es and intento < 40):
                continue
            cu = self._cu(n, t)
            if nota:                                 # (lo que dijo es de SU segundo: se enseña ese mismo cuadro)
                s = v[0]
            c = min(cu, key=lambda c: abs(c[0] - s)) if cu else None
            if c is None or abs(c[0] - s) > (0.8 if nota else 2.0) or self._de_lado(n, c[1]):
                continue
            x = self._x(n)
            # (con frase, solo el momento que ella también dice: VISTO «hombre cantando en un escenario · el brindis»)
            es = [e for e in moms if not nota or self._creible(e, _frase(v))][:2] or (["sonrisa"] if "sonrisa" in (v[1] or "") else [])
            self.lupas_ya.add(i)
            self.lupas_n += 1
            de = {self._ya(c[1], "lupa"): c[1], self.v._url_de_ruta(c[1]): c[1]}
            self._novios_en(de)
            self.entregar({"lupa": {
                "nota": nota, "frase": _subtitulo(_frase(v)), "id": self.lupas_n, "url": list(de)[0], "luz": self.v._url_de_ruta(c[1]), "x": round(self.mur.x[i], 1),
                "y": round(self.mur.y[i], 1), "w": round(self.mur.s[i] * 40.0, 2), "i": x.get("i", -1), "bien": v[2] == 1,
                "icono": self._icono_no(v) if v[2] == 0 else self.ICONO[es[0]] if es else "",
                "pista": " · ".join(q for q in [self._cuando(x, s, "") if x else "", _frase(v)] + ([self._porque(v)] if v[2] == 0 else [self.MOMENTO[e] for e in es]) if q)}}, parte=True)
            return

    def _porque(self, v):
        """Por qué no sirve un cuadro. (Con la pregunta de editor, «sin_cabeza» junta «de espaldas» y «sin cabeza» —vision_ia.
        INSTANTE_DEFECTO—, y un tercio son interiores o gente lejos: se dice solo lo que su frase dice)"""
        if v[3] == "sin_cabeza" and _nota(v):
            f = _frase(v).lower()
            return "de espaldas" if "espalda" in f else "sin cabeza" if "cabeza" in f else "queda fuera"
        if v[3] == "nada" and _nota(v):              # (si dijo qué se ve, algo se ve)
            return "queda fuera"
        return self.NO_SIRVE.get(v[3], "no sirve")

    def _icono_no(self, v):
        """Lo mismo, en un dibujo («x» si no se sabe por qué)."""
        return "x" if self._porque(v) in ("queda fuera", "no sirve") else self.ICONO_NO.get(v[3], "x")

    # ---------------------------------------------------------------- «La IA mira»: el detalle, de principio a fin y la cámara lenta
    MIRA_S = 6.6               # cada toma, al menos esto en pantalla
    VIAJE_MS, PARA_MS = 1700, 1900               # (2618) la cabeza de punta a punta, y lo que se para en cada frase
    ESTADO = {"bien": "", "borrosa": "borrosa", "barrida": "barrida", "tapada": "algo tapa", "piso": "al piso", "techo": "al techo",
              "espaldas": "de espaldas", "sin_sujeto": "sin nadie", "oscura": "oscura", "delante": "algo delante",
              "estorbo": "algo delante", "sin_ver": "sin ver"}
    ICONO_ESTADO = {"borrosa": "enfoque", "barrida": "movida", "tapada": "sin_ver", "piso": "al_piso", "techo": "al_techo", "espaldas": "sin_cara", "sin_sujeto": "sin_cara",
                    "oscura": "luna", "delante": "sin_ver", "estorbo": "sin_ver", "sin_ver": "sin_ver"}
    VERDE = {"buena": "Sirve entera", "recortar": "Se recorta", "mala": "No sirve"}

    def _linea_ia(self, s, t):
        m = re.match(r"^IA (?:(detalle|fin|lenta) )?(\d+)/(\d+)\s+(.+?): (.*?)(?: \| (\{.*\}))?$", s)
        if not m:
            return
        try:
            j = json.loads(m.group(6)) if m.group(6) else {}
        except ValueError:
            j = {}
        if m.group(1) == "lenta" and not j:           # «sin tramos firmes»: no hay nada que enseñar
            return
        if m.group(1) == "fin" and len(m.group(5)) > 8 and not _en_ingles(m.group(5)):      # lo que pasa en la toma, entero y con sus tildes (el nombre del archivo lo corta)
            self._x(m.group(4).strip()).update(frase=self._en_su_evento(m.group(5).strip()).rstrip("."))
        self.mira_cola = (self.mira_cola + [(m.group(1) or "ve", int(m.group(2)), int(m.group(3)), m.group(4).strip(), m.group(5), j)])[-3:]

    def _mira(self, t):
        if not _mejora(2616):
            return
        if self.ya:                                  # al rearmar llega todo de golpe: la que está lista espera a que se vea
            if self.con_nota and not self.mira_mas:
                self.mira_mas = True
                self.mira_cola += self._mejores_tomas()
            if self.mira_lista and self.escena != "mira":
                return
        if t - self.mira_t >= self.mira_s:
            self.recien = [q for q in self.recien if t - q[0] < 45.0]      # (pasado un rato ya no es lo que acaba de contestar)
            if not self.mira_cola and self.recien and not self.en_lenta and _mejora(2823) and \
                    not (self.mira_lista and self.escena != "mira" and t - self.mira_t < 8.0):      # (sin verse, la cambia la más nueva)
                n = self.recien.pop()[1]             # (2823) la que la IA ACABA de contestar cuadro a cuadro, con sus notas
                ms = {}
                for v in self.juicio.get(n) or ():
                    for e in self._momentos(v) if v[2] == 1 else ():
                        if not _nota(v) or self._creible(e, _frase(v)):      # (VISTO: «el brindis, los votos» donde nadie brinda ni los dice)
                            ms[e] = ms.get(e, 0) + 1
                self.mira_cola.append(("nota", 0, 0, n, "Pasa: " + ", ".join(self.MOMENTO[e] for e in sorted(ms, key=lambda e: -ms[e])[:3]) if ms else "", {}))
            while self.mira_cola:
                d = self._dato_mira(t, *self.mira_cola.pop(0))
                if d:
                    self._pon_mira(d, t)
                    self.mira_lista = self.escena != "mira"
                    return
        if not (self.en_lenta or self.escena == "mira") or t - self.vivo_t < 0.45:
            return
        # la cámara lenta se mira medio segundo a medio segundo: los cuadros que la IA va sacando AHORA, uno tras otro
        nuevos = self.cuadros.nuevos(self.vivo_t, t) if self.en_lenta else []
        self.vivo_t = t
        self.vivo_cola = (self.vivo_cola + nuevos)[-10:]
        if not self.vivo_cola:
            if self.escena == "mira" and self.vistas and t - self.mira_t >= self.mira_s + 1.5:
                d = self.vistas.pop(0)                 # nada nuevo: otra de las que ya vio
                self.vistas.append(d)
                self._pon_mira(dict(d), t, False)
            return
        if t - self.mira_t < self.mira_s and self.mira_va and self.mira_va["tipo"] != "vivo":
            return
        limpio, s, ruta = self.vivo_cola.pop(0)
        va = self.mira_va
        if va is None or va["tipo"] != "vivo" or limpio not in [_limpio(n) for n in self._nombres(va["nombre"])]:
            n = next((n for n in self.tomas if limpio in [_limpio(q) for q in self._nombres(n)]), None)
            if n is None:
                return
            x = self.tomas[n]
            self._pon_mira({"tipo": "vivo", "nombre": n, "dur": x["dur"], "marcas": [], "frase": "", "a": 0, "b": 0, "emo": 0, "ver": "", "seg": "",
                            "pista": "Mira medio segundo a medio segundo qué puede ir en cámara lenta", "notas": self._barras(n, x["dur"])}, t, False)
            va = self.mira_va
        self.vivo_n += 1
        self._llega("mira", t)
        ruta = self._recto(ruta, self._x(va["nombre"]).get("girar") or 0)
        v = self._al_pasar(va["nombre"], s)
        self.entregar({"miraya": {"n": self.vivo_n, "id": va["id"], "url": self._ya(ruta), "u": round(min(1.0, s / max(0.1, va["dur"])), 4),
                                  "nota": _nota(v), "dice": _subtitulo(_frase(v)), "mal": self._icono_no(v) if v and v[2] == 0 else ""}}, parte=True)

    # ---------------------------------------------------------------- «Lo mejor»: los momentos del evento, a lo ancho (mejora 2619)
    # cada momento, cómo se llama y qué tiene que decir la frase de la IA para creerlo: con la etiqueta sola se colaba de todo
    # («los votos» en un brindis, «el pastel» en la iglesia)
    # (en orden de lo que más vale: si no caben todos, los de abajo se quedan fuera; lo último, lo que mejor lo cuenta)
    GRANDES = (("anillos", "Los anillos", r"anillo|argolla|sortija", r"anillo"), ("entrada", "La entrada", r"camina|pasillo|entrando|alfombra|avanza", r"pasillo"),
               ("primer_baile", "El vals", r"bail|vals|danz", r"vals|centro"), ("pastel", "El pastel", r"pastel|torta", r"cort|parti"),
               ("votos", "Los votos", r"voto", r"voto"), ("beso", "Un beso", r"\bbes", r"novi[oa]s?\b"), ("brindis", "El brindis", r"brind|copa", r"brind"),
               ("lagrimas", "Lágrimas", r"llor|l[aá]grim", r"llor"), ("sonrisa", "Sonrisas", r"sonr|r[ií]e|risa", r"sonr"),
               ("baile", "El baile", r"bail|danz", r"invitad|pista"), ("prepara", "Los preparativos", r"maquill|pein|arregl|visti|zapato|velo|corona|espejo", r"maquill|pein"))
    MEJOR_S, MEJOR_YA_S = 3.4, 2.9        # cada momento (al rearmar, menos: hay medio minuto)

    def _creible(self, momento, frase):
        """¿Lo que la IA dijo que se ve en el cuadro cuadra con ese momento?"""
        return any(re.search(dice, frase, re.I) for m, _n, dice, _c in self.GRANDES if m == {"risas": "sonrisa"}.get(momento, momento))

    def _elige_mejor(self, t, cuantos):
        """El mejor cuadro de cada momento, en el orden del día: el de más nota cuya frase dice ese momento, de tomas distintas.
        Los que ya se enseñaron, solo si no hay otros."""
        sitio, hay = {n: i for i, n in enumerate(self.orden)}, {}
        for n, vs in self.juicio.items():
            if n not in sitio:
                continue
            prep = self._x(n).get("mom") == "MAQUILLAJE"
            for v in vs:
                if _nota(v) >= 8 and v[2] == 1:
                    ms = set(self._momentos(v)) | ({"sonrisa"} if re.search(r"sonrisa|risas", v[1] or "") else set()) | ({"prepara"} if prep else set())
                    for m in ms:
                        hay.setdefault(m, []).append((n, v))
        va, tomas = [], set()
        for m, nombre, dice, claro in self.GRANDES:
            vs = [(n, v) for n, v in hay.get(m, []) if re.search(dice, _frase(v), re.I) and (m == "prepara" or self._x(n).get("mom") != "MAQUILLAJE"
                                                                                      or m in ("lagrimas", "sonrisa"))]
            vs.sort(key=lambda q: ((q[0], q[1][0]) in self.mej_ya, q[0] in tomas, -_nota(q[1]), not re.search(claro, _frase(q[1]), re.I),
                                   self._sin_hora(self._x(q[0])), sitio[q[0]], q[1][0]))
            for n, v in vs[:12]:
                cu = self._cu(n, t)
                c = min(cu, key=lambda c: abs(c[0] - v[0])) if cu else None
                if c and abs(c[0] - v[0]) <= 0.8 and n not in tomas:
                    va.append((sitio[n], v[0], m, nombre, n, v, c[1]))
                    tomas.add(n)
                    break
        # si no caben todos, los de más nota y, entre ellos, los que más valen; en el orden del día (dos cámaras se pisan: por la hora)
        va = sorted(va, key=lambda q: _nota(q[5]) < 9)[:cuantos]

        def cuando(q):
            for n in self.orden[q[0]::-1]:           # sin hora: la de la última que sí la tiene antes que ella
                if not self._sin_hora(self._x(n)):
                    return self._x(n)["t0"] + (q[1] if n == q[4] else self._x(n).get("dur", 0.0) + 1.0)
            return 0.0
        return sorted(va, key=lambda q: (cuando(q), q[0], q[1]))

    @staticmethod
    def _girada(chico):
        """Los grados que la IA enderezó sus cuadros (su carpeta acaba en «g90»: vision_ia._dir_cuadros), o 0."""
        m = re.search(r"_\d+g(\d+)$", os.path.basename(os.path.dirname(chico)))
        return int(m.group(1)) if m else 0

    def _de_lado(self, nombre, ruta):
        """¿Ese cuadro guardado se vería acostado? (la toma hay que girarla y se miró antes de la mejora 2776, que ya los endereza)"""
        return bool(self._x(nombre).get("girar")) and not self._girada(ruta) and not os.path.basename(ruta).startswith("recto_")

    def _pide_grande(self, nombre, s, chico):
        """(24-dic) El cuadro que se queda llenando la escena, del video y nítido: los que guarda la IA miden 448 puntos y a ese tamaño se veían
        blandos. Uno a la vez y solo con núcleos de sobra. -> su clave en self.grandes, None si aún se saca otro y «» si no se puede."""
        import rendimiento
        clave = "%s|%.1f" % (nombre, s)
        if clave in self.grandes:
            return clave
        if self.grande_va in self.grandes:
            self.grande_va = ""
        rutas_de = getattr(self.v, "_rutas_mat", None) or {}
        par = next((rutas_de[q] for q in self._nombres(nombre) if q in rutas_de), None)
        if not par or (os.cpu_count() or 4) < 12 or rendimiento.liviano_ya() or not os.path.isfile(par[0]):
            return ""
        if self.grande_va:
            return None
        self.grande_va = clave
        threading.Thread(target=self._saca_grandes, args=([(clave, par[0], s, self._x(nombre).get("girar") or self._girada(chico))],), name="datos_grande", daemon=True).start()
        return clave

    def _nitidos(self, _t):
        """El cuadro nítido de la escena que se ve: se pide y, cuando está, la página lo pone sobre el blando como quien enfoca."""
        q = self.nitidos.get(self.escena)
        if not q:
            return
        if q[4] is None:
            q[4] = self._pide_grande(*q[1:4])
        if q[4] == "" or q[4] in self.grandes:
            if self.grandes.get(q[4]):
                u = self._ya(self.grandes[q[4]], "grande")
                self._novios_en({u: q[3]})           # (es el mismo instante que el chico)
                self.entregar({self.escena + "g": {"id": q[0], "url": u}}, parte=True)
            self.nitidos[self.escena] = None

    def _saca_grandes(self, pide):
        """(En su hilo) Esos cuadros, del video y a lo ancho de la pantalla: los que guarda la IA son chicos (448 puntos)."""
        from concurrent.futures import ThreadPoolExecutor

        def uno(q):
            self.grandes[q[0]] = _cuadro_grande(*q[1:]) if self.vivo else ""
        with ThreadPoolExecutor(2) as ex:            # (1,3 a 2,5 s cada uno, del 4K)
            list(ex.map(uno, pide))

    def _mejor(self, t):
        """Prepara la vuelta que toca cuando la IA ya miró todo (o al rearmar) y la entrega con sus cuadros listos."""
        if not _mejora(2619) or not self.con_nota or not self.orden or not (self.ya or self.mur_k[1] and self.mur_k[0] >= self.mur_k[1]):
            return
        if self.mej_pide:
            va, claves = self.mej_pide
            if all(c in self.grandes for c in claves) or t - self.mej_t > 14.0:
                self.mej_pide = None
                # (una acostada sin su cuadro derecho saldría de lado: fuera)
                va, claves = zip(*[(q, c) for q, c in zip(va, claves) if self.grandes.get(c) or not self._de_lado(q[4], q[6])] or [((), "")])
                if not va[0]:
                    return
                self.mej_n += 1
                paso = self.MEJOR_YA_S if self.ya else self.MEJOR_S
                self.mej_s = paso * len(va) + 0.9
                urls = [self._ya(self.grandes.get(c) or q[6], "mejor") for q, c in zip(va, claves)]
                self._novios_en({u: q[6] for q, g in zip(va, urls) for u in (g, self.v._url_de_ruta(q[6]))})
                self.entregar({"mejor": {"id": self.k * 1000 + self.mej_n, "paso": int(paso * 1000),
                                         "f": [{"url": g, "chico": self.v._url_de_ruta(chico),
                                                "mom": self.PALABRA[m], "icono": self.ICONO[m], "nota": _nota(v), "i": self._x(n).get("i", -1),
                                                "pista": " · ".join(q for q in (self._cuando(self._x(n), v[0], ""), _frase(v)) if q)}
                                               for (_i, _s, m, _nm, n, v, chico), g in zip(va, urls)]}}, parte=True)
                if self.mej_n == 1:                  # recién terminada la pasada: es lo que toca
                    self._llega("mejor", t)
                else:                                # las otras vueltas, cuando le toque en los ratos largos
                    self.hay.add("mejor")
            return
        if self.escena == "mejor" or self.mej_n and self.salio.get("mejor", 0.0) < self.mej_t or t - self.mej_t < 6.0:
            return                                   # se está viendo, o la preparada aún no salió
        self.mej_t = t
        va = self._elige_mejor(t, 5 if self.ya else 8)
        if len(va) < 3:
            return
        self.mej_ya |= {(q[4], q[5][0]) for q in va}
        rutas_de, pide, claves = getattr(self.v, "_rutas_mat", None) or {}, [], []
        for _i, s, _m, _nm, n, _v, chico in va:
            par = next((rutas_de[q] for q in self._nombres(n) if q in rutas_de), None)
            clave = "%s|%.1f" % (n, s)
            claves.append(clave)
            if not par:
                self.grandes[clave] = ""
            elif clave not in self.grandes:
                pide.append((clave, par[0], s, self._x(n).get("girar") or self._girada(chico)))
        self.mej_pide = (va, claves)
        if pide:
            threading.Thread(target=self._saca_grandes, args=(pide,), name="datos_grandes", daemon=True).start()

    def _al_pasar(self, nombre, s):
        """(2618) Lo que la IA dijo de una toma al pasar por ese segundo: el cuadro con nota más cercano (los de en medio que
        no se preguntaron decían lo mismo que sus vecinos: mejora 2599), o []."""
        vs = self._juzgado(nombre)
        con = [v for v in vs if _nota(v)]
        if not con:
            return []
        v, paso = min(con, key=lambda v: abs(v[0] - s)), vs[1][0] - vs[0][0] if len(vs) > 1 else 3.0
        cerca = self._juicio_de(vs, s)
        return v if abs(v[0] - s) <= 0.55 * paso or cerca is not None and not _nota(cerca) and cerca[2] == v[2] and abs(v[0] - s) <= 1.6 * paso else []

    def _juzgado(self, nombre):
        """Los cuadros contestados de una toma, por cualquiera de sus nombres."""
        return next((self.juicio[n] for n in self._nombres(nombre) if self.juicio.get(n)), [])

    def _mejores_tomas(self, cuantas=8):
        """(2618) Al rearmar, la IA solo repite lo que dijo de un par de tomas (analizar_material.repaso_ia): aquí, las que más
        cuadros de 9 y 10 tienen, sin dos seguidas del mismo momento, para «La IA mira»."""
        de = []
        for n in self.juicio:
            con, c = [v for v in self.juicio[n] if _nota(v) and v[2] == 1], {}
            for v in con:
                for e in self._momentos(v) + (["sonrisa"] if "sonrisa" in (v[1] or "") else []):
                    if e == "sonrisa" or self._creible(e, _frase(v)):
                        c[e] = c.get(e, 0) + 1
            altos = sum(1 for v in con if _nota(v) >= self.MEJOR)
            if altos and c:
                de.append((min(altos, 12) + 3 * min(3, len(c)), n, sorted(c, key=lambda e: (e == "sonrisa", -c[e]))[:3]))
        de.sort(key=lambda q: (-q[0], q[1]))
        va = []
        while de and len(va) < cuantas:
            q = next((q for q in de if not va or q[2][0] != va[-1][2][0]), de[0])
            de.remove(q)
            va.append(q)
        return [("nota", 0, 0, n, "Pasa: " + ", ".join(self.MOMENTO[e] for e in ms), {}) for _p, n, ms in va]

    def _cuentas_de(self, nombre):
        """(2618) De una toma: cuántos cuadros miró la IA, su nota media y cuántos sacaron 9 o 10 (24-dic: para el lector de pantalla)."""
        con = [_nota(v) for v in self._juzgado(nombre) if _nota(v)]
        altos = sum(1 for q in con if q >= self.MEJOR)
        return "%d cuadros mirados, nota media %s%s" % (len(con), _coma(sum(con) / float(len(con))), ", %d de 9 y 10" % altos if altos else "") if len(con) > 1 else ""

    BARRAS = 88                # las notas de una toma, a lo largo de su línea (con más cuadros, la media de cada trozo)

    def _barras(self, nombre, dur):
        """(2618) [dónde, de 0 a 1; nota] de cada cuadro de la toma, para dibujarlas sobre su línea; [] sin notas."""
        vs = [(v[0] / dur, _nota(v)) for v in self._juzgado(nombre) if _nota(v)] if dur > 0 else []
        if len(vs) > self.BARRAS:
            de = {}
            for u, q in vs:
                de.setdefault(int(min(0.9999, u) * self.BARRAS), []).append(q)
            vs = [((i + 0.5) / self.BARRAS, sum(q) / float(len(q))) for i, q in sorted(de.items())]
        return [[round(min(1.0, u), 4), round(q, 1)] for u, q in vs]

    def _paradas(self, nombre, marcas, cu, dur):
        """(2618) Las marcas de una toma con los cuadros en los que la cabeza se para a leer lo que la IA dijo ([…, nota, frase]:
        el que no sirve, si lo hay, y uno bueno) y, aparte, el mejor de la toma, que se queda al final. Sin notas, igual."""
        vale = []
        for v in self._juzgado(nombre):
            c = min(cu, key=lambda c: abs(c[0] - v[0])) if _nota(v) and cu else None
            if c is not None and abs(c[0] - v[0]) <= 0.8:
                vale.append((v, c[1]))
        if not vale:
            return marcas, None
        pon = lambda v, ruta: [round(min(1.0, v[0] / dur), 4), self._icono_no(v) if v[2] == 0 else "", ruta, _mmss(v[0]), _nota(v), _subtitulo(_frase(v))]
        mejor = max(vale, key=lambda q: (_nota(q[0]), len(self._momentos(q[0])) + ("sonrisa" in (q[0][1] or "")), len(q[0][5])))[0]
        lejos = lambda a, b, u: abs(a[0] - b[0]) > u * dur and _frase(a).lower() != _frase(b).lower()
        otros = [q for q in vale if q[0] is not mejor and lejos(q[0], mejor, 0.06)]
        va = []
        for v, ruta in sorted((q for q in otros if q[0][2] == 0 and mejor[2] == 1), key=lambda q: _nota(q[0]))[:1] + \
                sorted((q for q in otros if q[0][2] == mejor[2]), key=lambda q: -_nota(q[0])):
            if len(va) < 2 and all(lejos(v, w, 0.12) for w, _r in va):
                va.append((v, ruta))
        va = [pon(v, r) for v, r in va]
        marcas = [m + [0, ""] for m in marcas if all(abs(m[0] - p[0]) * dur > max(0.9, 0.012 * dur) for p in va)]
        self.mira_chico = next(r for v, r in vale if v is mejor)
        return sorted(marcas + va, key=lambda m: m[0]), pon(mejor, self.mira_chico)

    def _pon_mira(self, d, t, guarda=True):
        self.mira_n += 1
        self.mira_t = t
        # (con frases que leer, la toma se queda lo que tarda su cabeza en pararse en cada una y enseñar la mejor: d["ms"])
        self.mira_s = max(self.MIRA_S, d.get("ms", 0) / 1000.0 + 2.3)
        x = self._x(d["nombre"])
        d.update(id=self.mira_n, i=x.get("i", -1), hora=self._cuando(x, si_no="") if x else "")
        self.mira_va = d
        self.nitidos["mira"] = [d["id"], d["nombre"], d["mejor"][0] * d["dur"], d["chico"], None] if d.get("mejor") else None      # (el mejor es el que se queda)
        if guarda:                                   # (con sus cuadros: una línea sin nada que enseñar no trae la escena)
            # (para volver a verla, sin las capturas de la intro, que no son tomas)
            if not str(d["nombre"]).startswith("CAPTURA"):
                self.vistas = (self.vistas + [dict(d)])[-40:]
            self._llega("mira", t)
        ya = lambda m: m[:2] + [self._ya(m[2])] + m[3:]          # (en `vistas` se queda su archivo: de memoria ya se habría ido al volver a verla)
        ms = d["marcas"]
        con = [m for m in ms if m[2]]                # (los que enseña Isla: IslaTrabajo.qml, _pasa)
        con = ([con[int(len(con) * 0.2)], con[int(len(con) * 0.6)]] if len(con) > 3 else con[:2]) + ([d["mejor"]] if d.get("mejor") else [])
        self._novios_en({self._ya(m[2]): m[2] for m in con})
        self.entregar({"mira": dict(d, marcas=[ya(m) for m in ms], mejor=ya(d["mejor"]) if d.get("mejor") else None,
                                    luz=self.v._url_de_ruta(ms[len(ms) // 2][2]) if ms else "")}, parte=True)

    # lo que puede decir el detalle de una toma -> los momentos de sus cuadros que lo confirman
    CONFIRMA = {"vals": ("primer_baile", "baile"), "bail": ("baile", "primer_baile"), "brind": ("brindis",), "pastel": ("pastel",),
                "anillo": ("anillos",), "votos": ("votos",), "besa": ("beso",), "beso": ("beso",)}

    def _confirmadas(self, nombre, palabras):
        """Lo que el detalle dice que pasa en una toma, sin lo que ninguno de sus cuadros vio. (VISTO en un XV: «bailan el vals» en
        la misa, con 200 cuadros mirados y ninguno bailando; en la boda, «parten el pastel» en la ceremonia)"""
        vs = [v for v in self._juzgado(nombre) if v[2] != -1]
        if len(vs) < 4:
            return palabras
        hay, dicho = {e for v in vs for e in (v[1] or "").split(",")}, " ".join(_frase(v).lower() for v in vs)
        out = []
        for p in palabras:
            k = next((k for k in self.CONFIRMA if k in p.lower()), None)
            if k is None or k in dicho or hay & set(self.CONFIRMA[k]):
                out.append(p)
        return out

    def _dato_mira(self, t, tipo, k, n, nombre, texto, j):
        x = self._x(nombre)
        cu = self._cu(nombre, t)
        dur = _num(j.get("d")) or _num(x.get("dur"))
        url = lambda s: min(cu, key=lambda c: abs(c[0] - s))[1]
        marcas = []
        if cu and dur > 0:
            if j.get("c"):
                marcas = [[round(min(1.0, _num(c[0]) / dur), 4), "" if str(c[1]) == "bien" else self.ICONO_ESTADO.get(str(c[1]), "x"), url(_num(c[0])),
                           _mmss(_num(c[0]))] for c in j["c"][:16] if isinstance(c, list) and len(c) >= 2]
            else:
                m = min(8, len(cu))
                marcas = [[round(min(1.0, c[0] / dur), 4), "", c[1], _mmss(c[0])]
                          for c in (cu[int((i + 0.5) * len(cu) / m)] for i in range(m))]
        elif _es_foto(nombre):
            u = self._foto(nombre)
            marcas = [[0.0, "", u, ""]] if u else []
        if not marcas:
            return None
        mejor = None
        if cu and dur > 0:
            marcas, mejor = self._paradas(nombre, marcas, cu, dur)
        palabras = []
        m = re.match(r"^(?:Pasa|Ve): (.+)$", texto)
        if m:
            palabras = self._confirmadas(nombre, [p.strip() for p in m.group(1).split(", ") if p.strip()][:5])
            palabras[:1] = [p[:1].upper() + p[1:] for p in palabras[:1]]
            if not palabras:                         # nada de lo que dijo se vio: lo que más se repite en sus cuadros
                fs = [_frase(v) for v in self._juzgado(nombre) if _nota(v)]
                texto = max(set(fs), key=fs.count) if fs else ""
        # (24-dic, la persona: «menos texto es mejor») a la vista, UNA frase corta (la del cuadro que se mira o, si no trae, esta); lo demás
        # —su archivo, el plano, la cámara, de dónde a dónde sirve— va en `pista`, solo para el lector de pantalla
        entera = "" if tipo == "lenta" else palabras[0] if palabras else self._en_su_evento(texto.strip())
        d = {"tipo": tipo, "nombre": nombre, "dur": dur, "marcas": marcas, "frase": _subtitulo(entera), "a": 0, "b": 0, "emo": 0, "ver": "", "seg": ""}
        dice = [nombre, ", ".join(palabras) if len(palabras) > 1 else entera if entera != d["frase"] else ""]
        if mejor:
            k = sum(1 for m in marcas if m[4])
            d.update(notas=self._barras(nombre, dur), mejor=mejor, ms=(self.VIAJE_MS if k else 2600) + self.PARA_MS * k, chico=self.mira_chico)
        if tipo == "fin" and j:
            a, b = _num(j.get("a")), _num(j.get("b"))
            d.update(a=round(a / dur, 4), b=round(min(1.0, b / dur), 4), emo=int(_num(j.get("e"))), ver=str(j.get("v") or ""))
            es = self.VERDE.get(str(j.get("v")), "")
            dice += [("%s: de %s a %s" % (es, _mmss(a), _mmss(b)) if j.get("v") == "recortar" and b - a > 0.5 else es)] + \
                    ["%s %s" % (q, str(j.get(c) or "").replace("_", " ").replace("recepcion", "recepción")) for q, c in (("plano", "p"), ("cámara", "k")) if j.get(c)]
        elif tipo == "lenta":
            limpios, sucios = _num(j.get("l")), int(_num(j.get("m")))
            d.update(ver="buena" if limpios >= 0.5 else "mala", seg="%s s" % _coma(limpios) if limpios >= 0.5 else "")
            dice.append("Cámara lenta: %s limpios%s" % (d["seg"], ", %d cuadros fuera" % sucios if sucios else "") if d["seg"] else "No va en cámara lenta")
        d["pista"] = " · ".join(q for q in dice + [self._cuentas_de(nombre)] if q)
        return d

    def _foto(self, nombre):
        """Una foto del evento a tamaño de pantalla (en este hilo), o «»."""
        from PySide6.QtCore import QSize, Qt
        from PySide6.QtGui import QImageReader
        par = (getattr(self.v, "_rutas_mat", None) or {}).get(nombre)
        if not par or not os.path.isfile(par[0]):
            return ""
        r = QImageReader(par[0])
        r.setAutoTransform(True)
        z = r.size()
        if z.isValid():
            r.setScaledSize(z.scaled(QSize(1240, 1240), Qt.KeepAspectRatio))
        f = r.read()
        if f.isNull():
            return ""
        self.n_foto = getattr(self, "n_foto", 0) + 1
        ruta = os.path.join(self.salida, "foto_%d_%d.jpg" % (self.k, self.n_foto))
        f.save(ruta, "JPG", 86)
        self.foto_va = {nombre: ruta}
        return ruta

    # ---------------------------------------------------------------- «El oído»: la onda de la toma y lo que se oye en ella
    OIDO_S = 9.0
    # (clave, nombre, color, desde cuánto se oye: oido.UMBRAL; la voz y la música solo se dibujan)
    SONIDO = (("aplausos", "aplausos", "#E2B04F", 0.3), ("vitores", "vítores", "#F0914A", 0.25), ("risas", "risas", "#E46FA8", 0.2),
              ("llanto", "llanto", "#6FA8E4", 0.2), ("campanas", "campanas", "#9B7BF2", 0.3), ("habla", "voces", "#F4F5F5", 0.5),
              ("musica", "música", "#2FBF71", 0.5))
    ONDA, CARRIL = (1000.0, 126.0), 40.0       # la onda en el lienzo y cada carril de debajo (AnalisisOido.qml)
    FONDO = ("habla", "musica")                # lo de casi todas las tomas: sale, pero manda lo especial

    def _a_oye(self, nombre, j, t):
        nombre = self.alias.get(nombre, nombre)
        nueva = nombre not in self.oye
        self.oye[nombre], self.oidoc = j, True
        j["oyen"] = [k for k, _n, _c, u in self.SONIDO if max(_abre(j.get(k)) or [0.0]) >= u]
        if self.ya:
            self.res_v = None
        if nueva and j["oyen"]:
            self.oido_cola.append(nombre)
            if len(self.oido_cola) > 6:                      # la que menos trae ya no espera
                self.oido_cola.remove(min(self.oido_cola, key=self._trae))
            self._llega("oido", t)

    def _especial(self, j):
        """Lo que se oye además de las voces y la música: aplausos, vítores, risas, llanto, campanas."""
        return [k for k in j["oyen"] if k not in self.FONDO]

    def _trae(self, n):
        return len(self._especial(self.oye[n])), len(self.oye[n]["oyen"])

    def _oido(self, t):
        if not _mejora(2614):
            return
        if self.oidoc:
            self.oidoc, c = False, {}
            for v in self.oye.values():
                for k in v["oyen"]:
                    c[k] = c.get(k, 0) + 1
            self.entregar({"oidoc": {"k": self.oido_k[0], "n": self.oido_k[1], "de": c}}, parte=True)
        ve = self.escena == "oido"
        # (con una ya preparada y sin ver, las demás esperan: al entrar la escena corre entera, no a medias)
        if self.oido_lista and not ve or t - self.oido_t < self.OIDO_S or not (self.oido_cola or ve):
            return
        if self.oido_cola:                                   # la que más cosas trae de las que esperan
            n = max(self.oido_cola, key=self._trae)
            self.oido_cola.remove(n)
        else:
            con = [n for n in self.oye if self._especial(self.oye[n])] or [n for n in self.oye if self.oye[n]["oyen"]]
            if not con:
                return
            n = min(con, key=lambda n: self.oido_ya.index(n) if n in self.oido_ya else -1)
        if n in self.oido_ya:
            self.oido_ya.remove(n)
        self.oido_ya.append(n)
        self.oido_t, self.oido_lista = t, not ve
        x, j = self._x(n), self.oye[n]
        dur = _num(j.get("d")) or _num(x.get("dur"))
        cu = self._cu(n, t)
        if dur <= 0:
            return
        self.oido_n += 1
        carriles = [(k, no, c, u, _abre(j.get(k))) for k, no, c, u in self.SONIDO if max(_abre(j.get(k)) or [0.0]) >= u][:4]
        # (24-dic) cada sonido, su dibujo: late con su pista y salta de la onda cuando suena
        paso = _num(j.get("p"), 4.0)
        m = min(8, len(cu))
        fotos = [cu[int((i + 0.5) * len(cu) / m)] for i in range(m)]
        titulo = self._especial(j) or j["oyen"]              # arriba, lo especial; si no hay, las voces y la música
        alta = self.ONDA[1] + 22 * max(0, 4 - len(carriles))
        vol = _abre((x.get("j") or {}).get("s") or j.get("s")) or []
        lo, hi = (min(vol), max(vol)) if vol else (0.0, 0.0)
        vol = [((v - lo) / (hi - lo)) ** 1.3 if hi - lo > 0.02 else 0.0 for v in vol]
        self.entregar({"oido": {
            "onda": alta, "vol": _empaca(vol, 1.0, 160),
            "id": self.oido_n, "i": x.get("i", -1), "pista": " · ".join(q for q in (self._cuando(x, si_no="") if x else "", n) if q),
            "dur": dur, "img": self._partitura((x.get("j") or {}).get("s") or j.get("s"), dur, carriles, paso,
                                               [(k, no, c, u, _abre(j.get(k))) for k, no, c, u in self.SONIDO[5:]], alta=alta),
            "de": [[k, no[:1].upper() + no[1:], c, self._donde(v, u, paso, dur), 1 if k in titulo else 0, self.ICONO[k]] for k, no, c, u, v in carriles],
            "luz": self.v._url_de_ruta(fotos[len(fotos) // 2][1]) if fotos else "", "fotos": [[round(c[0] / dur, 4), self._ya(c[1], "oye")] for c in fotos]}}, parte=True)

    @staticmethod
    def _donde(v, u, paso, dur):
        """[[desde, hasta]] (0 a 1 de la toma) de los ratos en los que se oye."""
        out = []
        for i, a in enumerate(v):
            if a >= u:
                x0, x1 = i * paso / dur, min(1.0, (i + 1) * paso / dur)
                if out and x0 - out[-1][1] < 0.001:
                    out[-1][1] = round(x1, 4)
                else:
                    out.append([round(x0, 4), round(x1, 4)])
        return out[:40]

    def _partitura(self, volumen, dur, carriles, paso, todo=(), voz_en=None, alta=0):
        """La onda de la toma (su volumen medido), teñida por lo que se oye en cada rato, y debajo un carril por sonido.
        alta: cuánto de alto lleva la onda (con pocos carriles sobra sitio)."""
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen
        k, (W, H) = self.K, self.ONDA
        H = alta or H
        im = QImage(int(W * k), int((H + 14 + len(carriles) * self.CARRIL) * k), QImage.Format_ARGB32_Premultiplied)
        im.fill(0)
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(k, k)
        p.setPen(Qt.NoPen)
        xs = _abre(volumen)
        if xs:
            lo, hi = min(xs), max(xs)
            xs = [0.05 + 0.95 * ((v - lo) / (hi - lo)) ** 1.5 if hi - lo > 0.02 else 0.12 for v in xs]
            n = 200 if len(xs) >= 90 else max(60, len(xs))
            an = W / n
            manda = [c for c in carriles if c[0] not in ("habla", "musica")] or carriles[:1]
            for i in range(n):
                v = xs[min(len(xs) - 1, i * len(xs) // n)]
                s = (i + 0.5) / n * dur
                mejor = max(((c[4][min(len(c[4]) - 1, int(s / paso))] / c[3], c[2]) for c in manda if c[4]), default=(0, ""))
                c = QColor(mejor[1] if mejor[0] >= 1.0 else "#C9D2D5")
                if mejor[0] < 1.0:                           # nada especial: el tono de la voz o de la música, si la hay
                    fondo = {q[0]: q[4][min(len(q[4]) - 1, int(s / paso))] for q in todo if q[4]}
                    voz, mus = fondo.get("habla", 0.0), fondo.get("musica", 0.0)
                    c = QColor((voz_en or "#F4F5F5") if voz >= max(0.5, mus) else "#2FBF71" if mus >= 0.5 else "#C9D2D5")
                    c.setAlpha(255 if voz_en and voz >= max(0.5, mus) else 215 if voz >= max(0.5, mus) else 165 if mus >= 0.5 else 105)
                a = max(2.0, 0.86 * H * min(1.0, v))      # (con sitio para que salte al pasar la cabeza: analisis_onda.frag)
                p.setBrush(c)
                p.drawRoundedRect(QRectF(i * an + an * 0.2, (H - a) / 2, an * 0.6, a), min(2.2, an * 0.3), min(2.2, an * 0.3))
        for f, (_k, _no, color, u, v) in enumerate(carriles):
            y, h = H + 14 + f * self.CARRIL + 5, self.CARRIL - 11
            p.setPen(QPen(QColor(255, 255, 255, 26), 1))
            p.drawLine(QPointF(0, y + h), QPointF(W, y + h))
            pts = [QPointF(min(W, (i + 0.5) * paso / dur * W), y + h * (1 - min(1.0, a))) for i, a in enumerate(v)]
            if not pts:
                continue
            camino = QPainterPath(QPointF(0, pts[0].y()))
            for a, b in zip([QPointF(0, pts[0].y())] + pts, pts + [QPointF(W, pts[-1].y())]):
                m = (a.x() + b.x()) / 2
                camino.cubicTo(QPointF(m, a.y()), QPointF(m, b.y()), b)
            lleno = QPainterPath(camino)
            lleno.lineTo(W, y + h)
            lleno.lineTo(0, y + h)
            g = QLinearGradient(0, y, 0, y + h)
            c0, c1 = QColor(color), QColor(color)
            c0.setAlpha(150)
            c1.setAlpha(14)
            g.setColorAt(0, c0)
            g.setColorAt(1, c1)
            p.fillPath(lleno, g)
            p.setPen(QPen(QColor(color), 1.8))
            p.setBrush(Qt.NoBrush)
            p.drawPath(camino)
        p.end()
        # (24-dic, VISTO con el equipo ocupado: la escena entraba vacía varios segundos, esperando a que se leyera del disco) de memoria,
        # como la película de la moviola: su `Image`, sin «asynchronous»
        return self._en_memoria("oido_%d_%d" % (self.k, self.oido_n), im)

    # ---------------------------------------------------------------- «Lo que dicen»: Whisper escribe las voces (mejora 2822)
    # qué se dijo (escenas_ia.PATRONES, pasajes_de), en un dibujo con su color y, para el lector de pantalla, su nombre
    DICHO = {"VOTOS": ("corazon", "#E46FA8", "De amor"), "DECLARACION": ("corazon", "#E46FA8", "De amor"), "AMOR": ("corazon", "#E46FA8", "De amor"),
             "BRINDIS": ("copa", "#E2B04F", "El brindis"), "XV": ("tiara", "#E46FA8", "De los XV"),
             "PASTOR": ("iglesia", "#9B7BF2", "De fe"), "DISCURSO": ("frase", "#6FA8E4", "Unas palabras")}
    VOZ_PASO_S = 3.6           # una toma sin frase que enseñar, al menos esto

    def _a_voz(self, nombre, j, t):
        nombre = self.alias.get(nombre, nombre)
        ps = [p for p in j.get("p") or [] if len(p) > 4 and p[4]]
        ya = nombre in self.voz_de
        self.voz_de[nombre] = ps
        if ps and not ya:
            self._cuenta_voz(nombre, ps)

    def _cuenta_voz(self, nombre, ps):
        for q in {self.DICHO.get(p[0], self.DICHO["DISCURSO"]) for p in ps}:      # en cuántas tomas se oye cada cosa
            self.voz_cu[q] = self.voz_cu.get(q, 0) + 1
        self.voz_pal += sum(p[3] for p in ps)
        self.voz_con.append(self._x(nombre).get("i", -1))
        c = _cita(ps)                                # (24-dic) UNA frase; sin ninguna que se entienda sola, solo se cuenta
        if c:
            self.voz_cola = (self.voz_cola + [(nombre, c)])[-3:]      # (si se juntan, las últimas: lo que acaba de oír)
        self.voz_c = True

    def _texto_voz(self, s, t):
        m = re.match(r"^escucha (\d+)/(\d+) \| (.+)$", s)
        if m:                                        # la toma que tiene AHORA en el oído
            self.voz_on = self.voz_c = True
            self.voz_van, self.voz_pide = (int(m.group(1)), int(m.group(2))), m.group(3).strip()
            self.voz_ult = self.alias.get(self.voz_pide, self.voz_pide)
            return
        m = re.match(r"^(\d+)/(\d+) escuchados", s)
        if m:
            self.voz_van, self.voz_c = (max(self.voz_van[0], int(m.group(1))), int(m.group(2))), True
            return
        if s.startswith("Voces: "):
            m = re.match(r"^Voces: Whisper escucha (\d+)", s)
            if m:
                self.voz_on, self.voz_van, self.voz_c = True, (0, int(m.group(1))), True
            elif re.match(r"^Voces: \d+ de \d+", s):
                n = [int(x) for x in re.findall(r"\d+", s)[:2]]
                self.voz_on, self.voz_van, self.voz_pide, self.voz_c = False, (n[0], n[1]), "", True
            return
        # «<archivo>: PASTOR 54 s «Y que hoy…» | …»: sin su «@voz» (un análisis de antes), lo que el registro alcanza a decir
        m = re.match(r"^(.+?\.\w{3,4}): (?=[A-Z]+ )", s)
        nombre = self.alias.get(m.group(1), m.group(1)) if m else ""
        # (la toma que tuvo en el oído es esa: sin su «escucha n/total» —un registro grabado, la 2622 apagada— la mitad izquierda
        # de la escena se quedaba vacía mientras a la derecha salía lo que se decía)
        if m and self._x(nombre) and nombre != self.voz_ult:
            self.voz_pide = self.voz_ult = nombre
        if m and nombre not in self.voz_de:
            ps = []
            for tipo, seg, x in re.findall(r"([A-Z]+) (?:(\d+) s )?«([^»]*)»", s[m.end():]):
                x = x[:x.rindex(" ")].rstrip(" ,;:") + "…" if len(x) >= 38 and " " in x else x
                ps.append([tipo, 0.0, float(seg or 0), 0, [[0.0, float(seg or 0), x]]])
            if ps:
                self.voz_de[nombre] = ps
                self._cuenta_voz(nombre, ps)

    @staticmethod
    def _corto(nombre):
        """(«VIDEO HORIZONTAL 022», «Anillos, la novia y el novio…») de un nombre de los que pone el programa; el de la cámara, tal cual."""
        m = re.match(r"^((?:VIDEO|DRON)[A-Z ]*? \d+)(?: [AB]-ROLL)?(?: \([^)]*\))*(?: - ([^-]*[^- ]))?", os.path.splitext(nombre)[0])
        q = (m.group(2) or "") if m else ""
        return (m.group(1) if m else nombre, "" if q.startswith(("USAR", "RECORTAR", "TOMA MALA", "BUENA")) else q[:1] + q[1:].lower())

    def _que_pasa(self, nombre):
        """Lo que pasa en una toma: la frase de la IA o, sin ella (un evento que ya venía analizado), la de su nombre."""
        return self._x(nombre).get("frase") or self._corto(nombre)[1]

    def _hablando(self, nombre, habla, paso, t):
        """(cuadro, lo que se ve en él) de una toma mientras alguien habla: de esos ratos, el que la IA vio mejor (el del volumen más
        alto salía borroso). La frase es la de ese cuadro; sin ella, la de la toma (que a veces dice «no se ve nada» de otro rato)."""
        vs = self._juzgado(nombre)

        def vale(c):
            v, h = self._juicio_de(vs, c[0]), habla[min(len(habla) - 1, int(c[0] / paso))] if habla else 0.0
            return (4 if h >= 0.5 else 0) + ((_nota(v) if v else 0) or 5) - (4 if v and v[2] == 0 else 0) + h
        cu = self._cu(nombre, t)
        if not cu:
            return "", self._que_pasa(nombre)
        c = max(cu, key=vale)
        v = self._juicio_de(vs, c[0])
        return c[1], v and _nota(v) and _frase(v) or self._que_pasa(nombre)

    def _donde_foto(self, nombre, s, t):
        """El archivo del cuadro de una toma más cerca de ese segundo («» si no hay)."""
        cu = self._cu(nombre, t)
        return min(cu, key=lambda c: abs(c[0] - s))[1] if cu else ""

    def _voz(self, t):
        """(24-dic, la persona: «menos texto es mejor») UNA toma a la vez, en grande y con su onda: la que lleva la última frase que escribió
        Whisper; si no hay ninguna esperando, la que tiene en el oído y, mientras arranca (más de un minuto), por donde más se habla."""
        if not _mejora(2822) or not (self.voz_on or self.escena == "voz"):
            return
        if self.voz_on and not self.voz_previa:
            self.voz_previa = self.voz_c = True
            self._voz_antes()
        if self.voz_c:
            self.voz_c = False
            self.entregar({"vozc": {"k": self.voz_van[0], "n": self.voz_van[1], "marcas": [i for i in self.voz_con if i >= 0] or self.voz_antes_i,
                                    "pista": "%d de %d tomas escuchadas · %d palabras" % (self.voz_van + (self.voz_pal,)),
                                    "de": [list(q) + [self.voz_cu[q]] for q in dict.fromkeys(self.DICHO.values()) if self.voz_cu.get(q)][:4]}}, parte=True)
        if t - self.voz_t < self.voz_s:
            return
        if self.voz_cola:
            self._pon_voz(*self.voz_cola.pop(0), t=t)
        elif self.voz_pide:
            n, self.voz_pide = self.voz_pide, ""
            self._pon_voz(n, None, t)
        elif self.voz_antes_n and self.voz_on:
            self.voz_antes_n.append(self.voz_antes_n.pop(0))
            self._pon_voz(self.voz_antes_n[-1], None, t)

    def _pon_voz(self, nombre, cita, t):
        x, j = self._x(nombre), self.oye.get(self.alias.get(nombre, nombre)) or {}
        dur, paso, habla = _num(x.get("dur")) or _num(j.get("d")), _num(j.get("p"), 4.0), _abre(j.get("habla"))
        vol, seg = (x.get("j") or {}).get("s") or j.get("s"), min(dur, sum(paso for v in habla if v >= 0.5))
        foto, que = self._hablando(nombre, habla, paso, t) if x else ("", self._que_pasa(nombre))
        self.voz_n += 1
        self.oido_n += 1                             # (la onda la dibuja _partitura, con el nombre de esa cuenta)
        self.voz_t, self.voz_s, self.voz_hay = t, self.VOZ_PASO_S, True
        d = {"id": self.voz_n, "i": x.get("i", -1), "foto": self._ya(foto), "luz": self.v._url_de_ruta(foto) if foto else "", "f": round(seg / dur, 3) if dur else 0, "pal": [], "a": 0, "b": 1, "ms": 1500, "icono": "", "color": "#E2B04F",
             "img": self._partitura(vol, dur, [], paso, [(k, no, c, u, _abre(j.get(k))) for k, no, c, u in self.SONIDO[5:]], "#E2B04F", 78) if vol and dur else "",
             "pista": " · ".join(q for q in (self._cuando(x, si_no="") if x else "", self._corto(nombre)[0], que, "hablan %s de %s" % (_dura(seg), _dura(dur)) if seg and dur else "") if q)}
        if cita:
            tipo, ws, a, b = cita
            letras = sum(len(w) + 1 for w in ws)
            self.voz_s = max(4.4, min(7.0, 2.6 + letras / 13.0))      # (lo que tarda en leerse, con un respiro)
            d.update(pal=ws, a=round(min(1.0, a / max(0.1, dur)), 4), b=round(min(1.0, b / max(0.1, dur)), 4), ms=int(min(3000, 700 + 42 * letras)))
            d["icono"], d["color"], _nom = self.DICHO.get(tipo, self.DICHO["DISCURSO"])
            cu = self._cu(nombre, t) if x else []
            c = min(cu, key=lambda c: abs(c[0] - (a + b) / 2.0)) if cu else None
            if c:
                d["foto"], d["luz"], self.nitidos["voz"] = self._ya(c[1]), self.v._url_de_ruta(c[1]), [d["id"], nombre, c[0], c[1], None]
        self.entregar({"vozya": d}, parte=True)

    def _voz_antes(self):
        """Las tomas donde más se habla, de más a menos: lo que contestó el oído, ventana a ventana."""
        hablan = []
        for n, j in self.oye.items():
            x, v, paso = self._x(n), _abre(j.get("habla")), _num(j.get("p"), 4.0)
            seg = min(_num(x.get("dur")) or _num(j.get("d")), sum(paso for q in v if q >= 0.5))
            if x and seg >= 2.0:
                hablan.append((-seg, n, x["i"]))
        if len(hablan) >= 3:
            self.voz_antes_n, self.voz_antes_i = [q[1] for q in sorted(hablan)[:14]], sorted(q[2] for q in hablan)

    # ---------------------------------------------------------------- «Las más bonitas»: las notas de la IA de las tomas (mejora 2824)
    GUSTO = 3                  # en cada fila (AnalisisGusto.qml)

    def _a_gusto(self, nombre, j, t):
        nombre = self.alias.get(nombre, nombre)
        b, e = [(_num(v), i) for i, v in enumerate(j.get("b") or []) if v is not None], [_num(v) for v in j.get("e") or []]
        p = _num(j.get("p"), 2.0)
        self.gusto_k = (int(_num(j.get("k"))), int(_num(j.get("n"))))
        if b:
            m = max(b)
            con = sum(1 for v in e if v >= 0.5) / float(len(e)) if len(e) >= 4 else 0.0
            self.gusto[nombre] = (m[0], m[1] * p, con, e.index(max(e)) * p if e else 0.0)
            self.gusto_a = (nombre, m[0], m[1] * p, con, e)
        self.gusto_v = True
        self.ya = False

    def _gusto(self, t):
        """La toma recién medida y, al lado, las tres con mejor nota, las tres con más emoción en las caras y el puesto de cada una."""
        if not self.gusto_v or t - self.gusto_t < 2.4 or not _mejora(2824):      # (24-dic: con menos, la foto no llegaba a pararse nunca)
            return
        self.gusto_v, self.gusto_t = False, t
        filas, con_cara = [], {self.alias.get(n, n) for n in self.de_cara.values()}      # (la emoción, solo donde se reconoció una cara)
        for cual, seg in ((0, 1), (2, 3)):
            va = []
            for n in sorted((n for n in self.gusto if self.gusto[n][cual] > 0 and (cual == 0 or n in con_cara)), key=lambda n: (-self.gusto[n][cual], n)):
                x = self._x(n)
                u = self._donde_foto(n, self.gusto[n][seg], t) if x else ""
                if u:
                    va.append([x.get("i", -1), self._ya(u, "gusto")])
                if len(va) == self.GUSTO:
                    break
            filas.append(va)
        if len(filas[0]) < 3:
            return
        n, nota, s, con, e = self.gusto_a            # la que acaba de medir, con su emoción a lo largo
        x = self._x(n)
        foto = self._donde_foto(n, s, t) if x else ""
        # todas, en el orden en que las midió: cada una, un punto de la menos a la más bonita (24-dic: su sitio entre los puntos es su puesto,
        # y la altura de las barras, su emoción)
        todas = [[self._x(q).get("i", -1), round(g[0], 3)] for q, g in self.gusto.items() if g[0] > 0][:600]
        self.entregar({"gusto": {"k": self.gusto_k[0], "n": self.gusto_k[1], "f": filas, "v": todas, "a": {
            "id": self.gusto_k[0], "i": x.get("i", -1), "foto": self._ya(foto), "luz": self.v._url_de_ruta(foto) if foto else "", "emo": round(con, 3),
            "pista": " · ".join(q for q in (self._cuando(x, si_no="") if x else "", self._corto(n)[0], "la %d.ª más bonita de %d" % (1 + sum(1 for g in self.gusto.values() if g[0] > nota), len(todas)),
                                            "emoción en el %d %% de la toma" % round(100 * con) if con >= 0.005 else "") if q),
            "e": [round(max(e[i * len(e) // 60:max(i * len(e) // 60 + 1, (i + 1) * len(e) // 60)]), 2) for i in range(60)] if len(e) > 60 else [round(q, 2) for q in e]}}}, parte=True)
        self._llega("gusto", t)

    # ---------------------------------------------------------------- «Los nombres»: cada archivo con el nombre que se ganó
    NOMBRES_MAX = 26

    def _junta_nombres(self, lista, t):
        """De «@dia»: [nombre nuevo, hora, …, nombre de antes]; se enseñan repartidos por el día."""
        pares = [(f[0], f[6], f[5]) for f in lista if len(f) > 6 and f[6] and f[6] != f[0]]
        if len(pares) < 3:
            return
        n = min(self.NOMBRES_MAX, len(pares))
        self.pares = [pares[int((i + 0.5) * len(pares) / n)] for i in range(n)]
        self._manda_nombres(t)

    def _manda_nombres(self, t):
        filas = []
        for nuevo, antes, mom in self.pares:
            x = self._x(nuevo)
            cu = self._cu(nuevo, t)
            ruta = min(cu, key=lambda c: abs(c[0] - x.get("dur", 0) / 2))[1] if cu else ""
            # (24-dic, la persona: «menos texto es mejor») de su nombre nuevo se ve lo que dice: su momento, si es de las principales y si no sirve
            if ruta:
                filas.append([self._ya(ruta, "nombre"), (mom or "")[:1], 1 if " A-ROLL" in nuevo else 0, 1 if "TOMA MALA" in nuevo else 0, x.get("i", -1),
                              "%s → %s" % (antes, os.path.splitext(nuevo)[0]), 1 if " VERTICAL " in nuevo else 0, self.v._url_de_ruta(ruta)])
        if len(filas) < 3:
            return
        self.nom_n += 1
        self.entregar({"nombres": {"id": self.nom_n, "n": self.renombra, "f": filas}}, parte=True)
        self._llega("nombres", t)

    def _marco(self, ruta, nombre, w=92.0, h=52.0, radio=6):
        """El cuadro chico con las esquinas redondas (una vez por archivo)."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QImage, QPainter, QPainterPath
        sale = os.path.join(self.salida, "marco_%d_%d_%d.png" % (self.k, w, abs(hash(nombre)) % 10 ** 9))
        if not os.path.isfile(sale):
            f = QImage(ruta)
            k = self.K
            im = QImage(int(w * k), int(h * k), QImage.Format_ARGB32_Premultiplied)
            im.fill(0)
            if not f.isNull():
                p = QPainter(im)
                p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
                p.scale(k, k)
                c = QPainterPath()
                c.addRoundedRect(QRectF(0, 0, w, h), radio, radio)
                p.setClipPath(c)
                e = max(w / f.width(), h / f.height())
                p.drawImage(QRectF((w - f.width() * e) / 2, (h - f.height() * e) * 0.4, f.width() * e, f.height() * e), f)
                p.end()
            im.save(sale, "PNG", 80)
        return self.v._url_de_ruta(sale)

    COLOR_MOM = {"M": "#9B7BF2", "I": "#2FBF71", "F": "#E46FA8"}
    CON = {"risas": "risas", "aplausos": "aplausos", "vitores": "vítores"}

    # ---------------------------------------------------------------- «El día» a página entera: el resumen con todo lo que encontró
    def _resumen(self, t):
        # una vez por visita, y otra si llega algo más (los momentos del día llegan después que las cifras; al rearmar, lo
        # de la IA y el oído un segundo después): cada cifra lleva su clase (su sitio en el modelo de la página), y las que ya
        # estaban se corren para hacerle lugar a la nueva
        visita = self.res_de == self.escena_t and t - self.res_t < 60.0
        lleva = (self.mur_k, len(self.juicio), len(self.tomas), len(self.oye), self.personas_n)
        if visita and _mejora(2823) and t - self.res_t > 4.0 and lleva != getattr(self, "res_lleva", None):
            visita = False                           # (23-dic) con el día a la vista llegó más: las cifras suben con él, no se quedan viejas
        if self.escena != "dia" or not self.dia_hay or visita and self.res_v is not None:
            return
        self.res_v, self.res_t, self.res_de, self.res_lleva = t, t, self.escena_t, lleva
        vids = [x for x in self.tomas.values() if x["tipo"] == "video"]
        fotos = sum(1 for x in self.tomas.values() if x["tipo"] == "foto" and not x["nombre"].startswith("CAPTURA"))
        grab = sum(x["dur"] for x in vids if x["medida"])
        # (22-dic) de lo que el oído distingue, lo que en más tomas se oye (las risas ya casi nunca: antes sobraban)
        oidas = {k: sum(1 for j in self.oye.values() if k in j["oyen"]) for k in self.CON}
        oye = max(oidas, key=oidas.get)
        cuadros = self.mur_k[0] if self.mur_k[1] and _mejora(2823) else sum(1 for vs in self.juicio.values() for v in vs if v[2] != -1)
        # las que el análisis llamó así en su nombre («… - TOMA MALA, NO USAR (…)»); cuántas deja fuera el montaje es otra cuenta, la del
        # armado («N videos fuera del montaje»)
        malas = sum(1 for x in vids if "TOMA MALA" in x["nombre"])
        # (24-dic, la persona: «menos texto es mejor») cinco como mucho: [cuántos, su dibujo, su sitio en la página, lo que son (para el lector de pantalla)]
        cif = [[len(vids), "video", "Videos: %d min grabados%s" % (int(round(grab / 60.0)), ", %d no sirven" % malas if malas else "")], [fotos, "foto", "Fotos"],
               [self.personas_n, "personas", "Personas distintas"], [cuadros, "ojo", "Cuadros que miró la IA"],
               [sum(self.moms.values()), "estrella", "Momentos clave"], [oidas[oye], self.ICONO[oye], "Videos con " + self.CON[oye]]]
        cif = [[n, ic, k, q] for k, (n, ic, q) in enumerate(cif) if n > 0]
        cif = [c for c in cif if len(cif) <= 5 or c[2] != 3]
        moms = {}
        for x in vids:
            if x["mom"] and len(moms.setdefault(x["mom"][:1], [])) < 60:
                moms[x["mom"][:1]].append(x["nombre"])
        ven = {}
        for m, ns in moms.items():
            # (24-dic) las acostadas primero: una de pie, entre las demás, deja dos franjas oscuras a los lados
            echadas = [n for n in ns if (self.tomas[n].get("j") or {}).get("v") != 1]
            ns = echadas if len(echadas) >= 6 else ns
            # (hasta tres filas de seis: la página, llena; cada uno con su puesto: donde caben tres, los tres mejores y no los primeros)
            ven[m] = [[self._ya(r, "mini", 336, 224), k] for r, _q, k in self._mejores(ns, t, 18)]
        # (23-dic, mejora 2823) sin clasificar todavía, debajo del día no había nada (VISTO en una boda: media página vacía): sus
        # cuadros, uno por toma y a su hora
        suelta = [self._ya(r, "mini", 400, 240) for r, _q, _k in self._mejores([x["nombre"] for x in vids], t, 15)] if not moms and _mejora(2823) else []
        self.entregar({"resumen": {"id": int(t), "cifras": cif, "fotos": ven, "suelta": suelta}}, parte=True)

    CASI = 0.098               # (0 a 1, por color y casilla de 8x8) por debajo, dos cuadros se ven iguales. MEDIDO: 14 de 9.180 pares de tomas de una boda

    def _casi_igual(self, a, b):
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QImageReader

        def huella(ruta):
            h = self.chicos.get(ruta)
            if h is None:
                r = QImageReader(ruta)
                r.setScaledSize(QSize(8, 8))
                f = r.read()
                h = self.chicos[ruta] = [] if f.isNull() else [v for i in range(64) for v in f.pixelColor(i % 8, i // 8).getRgbF()[:3]]
            return h
        x, y = huella(a), huella(b)
        return bool(x and y) and sum(abs(p - q) for p, q in zip(x, y)) / len(x) < self.CASI

    def _mini(self, nombre):
        """La miniatura de un archivo que la ventana ya hizo al soltar el material (o la página, para su lista); «» si no hay."""
        import miniaturas
        rutas_de = getattr(self.v, "_rutas_mat", None) or {}
        par = next((rutas_de[q] for q in self._nombres(nombre) if q in rutas_de), None)
        if par:
            giro = 0 if par[1] == "foto" else miniaturas._girar(par[0])
            for lado in (640, miniaturas.LADO):
                c = miniaturas._clave(par[0], "None g%d" % giro if giro else None, lado)
                if c and os.path.isfile(os.path.join(miniaturas.carpeta(), c)):
                    return os.path.join(miniaturas.carpeta(), c)
        return ""

    def _mejores(self, nombres, t, cuantos=6):
        """[(ruta, (toma, segundo), su puesto)] de los mejores cuadros de un momento, uno por toma y en el orden del día: los de más nota (2618)
        y, sin notas, donde la IA vio algo clave. De la que aún no tiene ninguno, la miniatura que ya hizo la ventana."""
        con, sitio = [], {n: i for i, n in enumerate(self.orden)}
        for n in nombres:
            j = self._juzgado(n)
            v = max((v for v in j if v[2] == 1), key=lambda v: (_nota(v), len(self._momentos(v)) + (0.5 if "sonrisa" in (v[1] or "") else 0)), default=None)
            cu = self._cu(n, t)
            if not cu and not j:                     # (al empezar, el día salía con la mitad de la página vacía 26 s: VISTO en un XV)
                r = self._mini(n)
                if r:
                    con.append(((0, -1), sitio.get(n, 0), r, (n, 0.0)))
                continue
            if not cu or (j and v is None):
                continue
            c = min(cu, key=lambda c: abs(c[0] - (v[0] if v else self._x(n).get("dur", 0) / 2)))
            if self._de_lado(n, c[1]):
                continue
            con.append(((_nota(v), len(self._momentos(v))) if v else (0, 0), sitio.get(n, 0), c[1], (n, c[0])))
        if len(con) > cuantos and max(c[0] for c in con) <= (0, 0):      # sin notas todavía: repartidas por todo el día, no las primeras
            con.sort(key=lambda c: c[1])
            con = [con[int((i + 0.5) * len(con) / cuantos)] for i in range(cuantos)]
        con.sort(key=lambda c: c[0], reverse=True)
        va, casi = [], []
        for c in con[:4 * cuantos]:                  # sin dos que sean casi la misma foto (VISTO: la caja de los anillos, dos veces seguidas)
            (casi if any(self._casi_igual(c[2], o[2]) for o in va) else va).append(c)
            if len(va) == cuantos:
                break
        mejores = [c + (k,) for k, c in enumerate((va + casi)[:cuantos])]
        return [(r, q, k) for _p, _t, r, q, k in sorted(mejores, key=lambda c: c[1])]

    @staticmethod
    def _corta(letras, n=96):
        """La curva para el número que corre con la cabeza lectora (como mucho n letras)."""
        s = letras or ""
        return s if len(s) <= n else "".join(s[i * len(s) // n] for i in range(n))

    @staticmethod
    def _juntar(malos, dur):
        """Los tramos que se cortan en la película ([desde, hasta, la letra de su motivo, segundos]): los cortos pegados a otro se le suman y,
        como mucho, 4."""
        out = []                                     # [desde, hasta, motivo del más largo, segundos malos de verdad, el más largo]
        for a, b, m in malos:
            if out and a - out[-1][1] < max(0.6, dur * 0.012):
                u = out[-1]
                if b - a > u[4]:
                    u[2], u[4] = m, b - a
                u[1], u[3] = b, u[3] + b - a
            else:
                out.append([a, b, m, b - a, b - a])
        out = sorted(sorted(out, key=lambda x: x[0] - x[1])[:4])
        seg = max(0.1, dur)
        return [[round(a / seg, 4), round(min(1.0, b / seg), 4), m, _coma(s)] for a, b, m, s, _l in out if (b - a) / seg >= 0.008]

    # ---- las dos imágenes de la moviola se dibujan aquí (QImage en este hilo): la página solo mueve una textura
    K = 1.75                   # puntos de imagen por punto del lienzo
    ANCHO, ALTO = 1100, 284    # la tira en el lienzo (AnalisisMoviola.qml: tira, alto)
    BORDE = 18                 # alto de cada fila de agujeros

    def _pelicula(self, ident, x, cu, k=None, como="pelicula", radio=0):
        from PySide6.QtCore import QRectF, Qt
        from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath
        k, W, H = k or self.K, self.ANCHO, self.ALTO
        elegidos = [min(cu, key=lambda c: abs(c[0] - x["dur"] * f)) for f in (0.25, 0.5, 0.75)]
        im = QImage(int(W * k), int(H * k), QImage.Format_RGB32)
        im.fill(QColor("#16130F"))
        p = QPainter(im)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.scale(k, k)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#040404"))
        for i in range(int(W / 20)):                  # los agujeros de la película
            for y in (5.0, H - 5.0 - 9.0):
                p.drawRoundedRect(QRectF(5.5 + i * 20.0, y, 11.0, 9.0), 2.6, 2.6)
        sep = 7.0
        w, h = (W - sep * 4) / 3.0, H - 2 * self.BORDE
        media = [0, 0, 0, 0]
        for i, (_s, ruta) in enumerate(elegidos):
            f = QImage(ruta)
            if f.isNull():
                continue
            c = f.scaled(4, 4, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            for a in range(4):
                for b in range(4):
                    q = c.pixelColor(a, b)
                    media = [media[0] + q.redF(), media[1] + q.greenF(), media[2] + q.blueF(), media[3] + 1]
            caja = QRectF(sep + i * (w + sep), self.BORDE, w, h)
            camino = QPainterPath()
            camino.addRoundedRect(caja, 5, 5)
            p.setClipPath(camino)
            r = f.width() / float(f.height())
            if r < 1.2:                               # vertical: el cuadro entero al centro, sobre él mismo ampliado y oscuro
                af = w / r
                p.drawImage(QRectF(caja.x(), caja.center().y() - af / 2, w, af), f.scaled(24, 40, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
                p.fillRect(caja, QColor(0, 0, 0, 120))
                p.drawImage(QRectF(caja.center().x() - h * r / 2, caja.y(), h * r, h), f)
            else:
                an = max(w, h * r)
                p.drawImage(QRectF(caja.center().x() - an / 2, caja.center().y() - an / r / 2, an, an / r), f)
            p.setClipping(False)
        p.end()
        if radio:                                     # con las esquinas curvas (la página no pone máscaras)
            llena, im = QBrush(im), QImage(im.size(), QImage.Format_ARGB32_Premultiplied)
            im.fill(0)
            p = QPainter(im)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(llena)
            p.drawRoundedRect(im.rect(), radio * k, radio * k)
            p.end()
        color = ""
        if media[3]:
            color = self._vivo(*[v / media[3] for v in media[:3]])
        if not radio:
            return self._en_memoria("%s_%d" % (como, ident), im), color
        ruta = os.path.join(self.salida, "%s_%d.png" % (como, ident))
        im.save(ruta, "PNG", 80)
        return self.v._url_de_ruta(ruta), color

    @staticmethod
    def _en_memoria(nombre, im):
        MEMORIA.pop(nombre, None)                    # (la más nueva, al final)
        MEMORIA[nombre] = im
        clase = nombre.split("_")[0]
        pesa, tope = 0, GUARDA.get(clase, 16) * 2 ** 20
        for n in [n for n in reversed(list(MEMORIA)) if n.split("_")[0] == clase]:
            pesa += MEMORIA[n].sizeInBytes()
            if pesa > tope and n != nombre:
                MEMORIA.pop(n, None)
        return "image://analisis/" + nombre

    def _ya(self, ruta, clase="foto", ancho=0, alto=0):
        """Un cuadro para la página, YA leído (ancho, alto: sin pasar de ahí). (24-dic, VISTO con el equipo ocupado: el hilo con el que Qt
        lee los archivos va el último de la fila, y la escena entraba vacía varios segundos o con la frase de un cuadro sobre la foto de otro.) De
        memoria sale en el mismo instante en que se pide. Solo para AnalisisFoto y AnalisisMini: lo que se carga con «asynchronous» (ArmadoMini, la
        luz de fondo de la página), por su archivo."""
        import zlib
        if not ruta:
            return ""
        nombre = "%s_%08x" % (clase, zlib.crc32(ruta.encode("utf-8", "replace")))
        im = MEMORIA.get(nombre)
        im = leer_foto(ruta, ancho, alto) if im is None else im
        if im is None:
            return self.v._url_de_ruta(ruta)
        DE_ARCHIVO[nombre] = (ruta, ancho, alto)
        return self._en_memoria(nombre, im)

    def _luz(self, ident, x, cu):
        """La luz de fondo de la página, del cuadro del medio (chica y en un archivo: la página la pide desde otro hilo)."""
        from PySide6.QtCore import QSize, Qt
        from PySide6.QtGui import QImageReader
        r = QImageReader(min(cu, key=lambda c: abs(c[0] - x["dur"] * 0.5))[1])
        r.setScaledSize(r.size().scaled(QSize(224, 126), Qt.KeepAspectRatioByExpanding))
        f = r.read()
        if f.isNull():
            return ""
        ruta = os.path.join(self.salida, "luz_%d.jpg" % ident)
        f.save(ruta, "JPG", 80)
        return self.v._url_de_ruta(ruta)

    @staticmethod
    def _vivo(r, g, b):
        """El color medio de la toma, con más color y luz para que se distinga en el día (#RRGGBB)."""
        import colorsys
        h, l, s = colorsys.rgb_to_hls(max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b)))
        r, g, b = colorsys.hls_to_rgb(h, 0.42 + 0.34 * min(1.0, l * 1.5), min(0.85, s * 1.9))
        return "#%02X%02X%02X" % (int(r * 255), int(g * 255), int(b * 255))

    PISTAS = ((0, 44), (58, 38), (110, 16), (140, 46))     # y y alto de cada pista: nitidez, pulso, luz y sonido (AnalisisMoviola.qml: pistas)

    def _traza(self, ident, x):
        from PySide6.QtCore import QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen
        j, k, W = x["j"], self.K, self.ANCHO
        H = self.PISTAS[-1][0] + self.PISTAS[-1][1]
        im = QImage(int(W * k), int(H * k), QImage.Format_ARGB32_Premultiplied)
        im.fill(0)
        p = QPainter(im)
        p.setRenderHints(QPainter.Antialiasing)
        p.scale(k, k)
        malos = [(a / max(0.1, x["dur"]), b / max(0.1, x["dur"])) for a, b, _m in j.get("x") or []]
        malo = lambda u: any(a <= u < b for a, b in malos)
        # nitidez: la curva llena
        q = _abre(j.get("q"))
        if len(q) > 1:
            y, h = self.PISTAS[0]
            linea = QPainterPath(QPointF(0, y + h * (1 - q[0])))
            paso = W / float(len(q) - 1)
            for i in range(1, len(q)):
                a, b = QPointF((i - 1) * paso, y + h * (1 - q[i - 1])), QPointF(i * paso, y + h * (1 - q[i]))
                linea.cubicTo(QPointF((a.x() + b.x()) / 2, a.y()), QPointF((a.x() + b.x()) / 2, b.y()), b)
            lleno = QPainterPath(linea)
            lleno.lineTo(W, y + h)
            lleno.lineTo(0, y + h)
            g = QLinearGradient(0, y, 0, y + h)
            g.setColorAt(0, QColor(244, 245, 245, 120))
            g.setColorAt(1, QColor(244, 245, 245, 6))
            p.fillPath(lleno, g)
            p.setPen(QPen(QColor("#F4F5F5"), 1.7))
            p.drawPath(linea)
        p.setPen(Qt.NoPen)
        # el pulso (temblor) y el sonido: barras desde el centro; en rojo el pulso que ni el estabilizador arregla
        for letra, pista, color, alto_max in (("p", 1, "#C9D2D5", 1.0), ("s", 3, "#E2B04F", 1.0)):
            xs = _abre(j.get(letra))
            if letra == "s" and xs:                   # el sonido, contra lo más fuerte y lo más callado de la toma
                lo, hi = min(xs), max(xs)
                xs = [0.06 + 0.94 * ((v - lo) / (hi - lo)) ** 1.6 if hi - lo > 0.02 else 0.1 for v in xs]
            y, h = self.PISTAS[pista]
            an = W / float(max(1, len(xs)))
            for i, v in enumerate(xs):
                a = max(1.6, h * alto_max * min(1.0, v))
                rojo = letra == "p" and v * 5.0 > LIMITES["TEMBLOR_MAX"]
                c = QColor("#E0523F" if rojo else color)
                if not rojo and malo((i + 0.5) / len(xs)):
                    c.setAlpha(110)
                p.setBrush(c)
                p.drawRoundedRect(QRectF(i * an + an * 0.18, y + (h - a) / 2, max(1.0, an * 0.64), a), min(2.0, an * 0.3), min(2.0, an * 0.3))
        # la luz: su brillo y su tono de verdad (los grises de la imagen dicen de qué color es la luz)
        l, r, g_, b_ = _abre(j.get("l")), _abre(j.get("r")), _abre(j.get("g")), _abre(j.get("a"))
        if l:
            y, h = self.PISTAS[2]
            camino = QPainterPath()
            camino.addRoundedRect(QRectF(0, y, W, h), 5, 5)
            p.setClipPath(camino)
            p.setRenderHint(QPainter.Antialiasing, False)
            an = W / float(len(l))
            for i, v in enumerate(l):
                c = [r[i], g_[i], b_[i]] if i < len(r) and max(r[i], g_[i], b_[i]) > 0.02 else [1, 1, 1]
                m = max(c)
                c = [max(0.0, 1.0 - (1.0 - x_ / m) * 2.6) for x_ in c]      # el tono, más marcado
                v = min(1.0, 0.10 + 1.25 * v)
                p.fillRect(QRectF(i * an, y, an + 1, h), QColor.fromRgbF(*[min(1.0, x_ * v) for x_ in c]))
            p.setClipping(False)
        p.end()
        return self._en_memoria("traza_%d" % ident, im)


def _comprobar():
    """`python datos_analisis.py`: los límites de aquí contra los del armado (build_trailers), y contra su mapa con el
    evento grabado más nuevo de datos/pruebas/escenas."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
    import rutas  # noqa: F401
    with open(rutas.codigo("build_trailers.py"), encoding="utf-8") as f:
        fuente = f.read()
    mal = 0
    for n, v in LIMITES.items():
        m = re.search(r"^(?:[A-Z_, ]*\b)?%s\b[^=\n]*=\s*([^#\n]+)" % n, fuente, re.M)
        if not m:
            print("no está en build_trailers:", n)
            mal += 1
            continue
        izq = [x.strip() for x in m.group(0).split("=")[0].split(",")]
        der = [x.strip() for x in m.group(1).split(",")]
        alla = float(der[izq.index(n)] if len(der) == len(izq) else der[0])
        if abs(alla - v) > 1e-9:
            print("CAMBIÓ %s: aquí %s, en el armado %s" % (n, v, alla))
            mal += 1
    with open(rutas.codigo("vision_ia.py"), encoding="utf-8") as f:
        fuente = f.read()
    for n, v in (("INSTANTES_CADA_S", _Obra.CADA_S), ("INSTANTES_MAX", _Obra.CUANTOS), ("INSTANTES_DESDE_S", 0.0)):
        m = re.search(r"^%s\s*=\s*([\d.]+)" % n, fuente, re.M)
        if not m or float(m.group(1)) != v:
            print("CAMBIÓ vision_ia.%s: aquí %s, allá %s" % (n, v, m.group(1) if m else "no está"))
            mal += 1
    print("límites iguales a los del armado y de la IA" if not mal else "%d límites que corregir" % mal)
    return mal


if __name__ == "__main__":
    sys.exit(1 if _comprobar() else 0)

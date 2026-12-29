# -*- coding: utf-8 -*-
"""
revisar_premiere.py - (28-dic) ¿El .xml para Premiere dice LO MISMO que la línea de la que sale? Sin Premiere y sin abrir nada: lee el archivo con
un lector aparte (no usa ni una cuenta de exportar_linea) y lo compara, toma por toma, con la línea neutra (docs/LINEA.md).

    python revisar_premiere.py <linea.json> <archivo.xml>        un video
    python revisar_premiere.py <evento.xml> --evento <linea.json> <linea.json> …      el de todo el evento, una secuencia por línea

QUÉ MIRA: que estén todas las tomas, textos y sonidos, cada uno en su pista y su cuadro · el segundo de la toma que se ve al empezar, a la mitad y
al acabar (con su velocidad o su rampa) · que ninguna pida más de lo que dura su archivo · la escala, el sitio, el giro y sus claves · el volumen y
sus claves · que las transiciones toquen las dos tomas y ellas tengan de dónde darlas · que cada archivo exista y su ruta se lea · que nada se
encime y los números de las ligas apunten a lo que dicen. Lo que NO puede decir: cómo lo pinta Premiere.
"""
import json
import math
import os
import sys
import urllib.parse
import xml.etree.ElementTree as ET

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
FOTOS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".heic", ".webp")
TICKS = 254016000000.0


def _n(e, camino, d=None):
    t = e.findtext(camino)
    return d if t is None or not t.strip() else float(t)


def _entre(ks, q):
    """El valor en el cuadro q de unas claves [(cuadro, valor)], recto entre dos."""
    if q <= ks[0][0]:
        return ks[0][1]
    for (a, x), (b, y) in zip(ks, ks[1:]):
        if q <= b:
            return y if b == a else x + (y - x) * (q - a) / float(b - a)
    return ks[-1][1]


def ruta_de(url):
    """Lo que Premiere abriría con esa dirección."""
    u = urllib.parse.unquote(url.split("://", 1)[1])
    u = u[len("localhost"):] if u.startswith("localhost") else u
    return u.lstrip("/") if len(u) > 2 and u[2] == ":" else u


def _param(clip, efecto, pid):
    """(valor fijo, [(cuadro, elemento con su valor)]) de un ajuste, o None si ese efecto no está."""
    for ef in clip.findall("filter/effect"):
        if ef.findtext("effectid") == efecto:
            for p in ef.findall("parameter"):
                if p.findtext("parameterid") == pid:
                    return p.find("value"), [(int(k.findtext("when")), k.find("value")) for k in p.findall("keyframe")]
    return None


def _ajuste(clip, efecto, pid, q, defecto, campo=None):
    """Cuánto vale ese ajuste en el cuadro q del clip (contado como sus claves: sobre su «in»)."""
    p = _param(clip, efecto, pid)
    if p is None:
        return defecto
    leer = (lambda v: float(v.findtext(campo))) if campo else (lambda v: float(v.text))
    return _entre([(c, leer(v)) for c, v in p[1]], q) if p[1] else leer(p[0])


def _segundo(clip, q, fps):
    """Qué segundo del archivo enseña en su cuadro q (contado desde «in»)."""
    v = _n(clip, "in") + q
    g = _param(clip, "timeremap", "graphdict")
    if g is None or not g[1]:
        return v / fps
    return _entre([(c, float(x.text)) for c, x in g[1]], v) / fps


# ------------------------------------------------------------------------------------------------- lo que dice la línea
def _de_linea(c, k, fps):
    if c.get("curva"):
        ks = [(float(a), float(b)) for a, b in c["curva"]]
        return _entre(ks, k)
    return float(c.get("en_s") or 0) + k / fps * float(c.get("velocidad", 1.0))


def _clave(c, prop, k, defecto):
    ks = sorted((int(x["cuadro"]), float(x["valor"]), x.get("curva", "lineal")) for x in c.get("claves") or () if x["prop"] == prop)
    if not ks:
        return float(c.get(prop, defecto)), True
    exacta = all(x[2] == "lineal" for x in ks)            # (en las suaves y las fijas solo valen las propias claves)
    if not exacta and k not in [x[0] for x in ks]:
        return None, False
    return _entre([(a, b) for a, b, _ in ks], k), exacta


def _db(d):
    return 0.0 if d <= -95.9 else 10 ** (min(12.0, d) / 20.0)


# ------------------------------------------------------------------------------------------------- comparar
class Revision:
    def __init__(self):
        self.mal, self.cuenta = [], {}

    def ver(self, bien, que):
        if not bien:
            self.mal.append(que)
        return bien

    def suma(self, que, n=1):
        self.cuenta[que] = self.cuenta.get(que, 0) + n


def _archivos(raiz, r):
    """{id: (ruta, ancho, alto, segundos)} y que cada uno esté escrito entero una sola vez y exista."""
    sal = {}
    for f in raiz.iter("file"):
        if f.find("pathurl") is None:
            continue
        i = f.get("id")
        r.ver(i not in sal, "el archivo %s está escrito dos veces" % i)
        ruta = ruta_de(f.findtext("pathurl"))
        r.ver(os.path.isfile(ruta), "no existe (o su ruta se lee mal): %s" % ruta)
        tasa = _n(f, "rate/timebase", 24.0) * (1000 / 1001.0 if f.findtext("rate/ntsc") == "TRUE" else 1.0)
        sal[i] = (ruta, _n(f, "media/video/samplecharacteristics/width"), _n(f, "media/video/samplecharacteristics/height"),
                  _n(f, "duration", 0) / tasa)
    for f in raiz.iter("file"):
        r.ver(f.get("id") in sal, "una toma pide el archivo %s, que no está" % f.get("id"))
    return sal


def _fila(track, archivos, fps, r, nombre):
    """Los clips de una pista, con su sitio de verdad (junto a una transición la orilla va en -1): [(desde, hasta, corre, clip)]; corre = cuántos
    cuadros de más lleva delante, bajo la transición."""
    hijos = [h for h in track if h.tag in ("clipitem", "generatoritem", "transitionitem")]
    sal, trans = [], []
    for i, h in enumerate(hijos):
        a, b = int(_n(h, "start")), int(_n(h, "end"))
        if h.tag == "transitionitem":
            trans.append((a, b, h.findtext("alignment"), round(_n(h, "cutPointTicks", 0) / TICKS * fps), h.findtext("effect/name"),
                          i > 0 and hijos[i - 1].tag == "clipitem", i + 1 < len(hijos) and hijos[i + 1].tag == "clipitem"))
            continue
        real_a, real_b, desde, hasta = a, b, a, b
        if a == -1:
            t = hijos[i - 1] if i else None
            if r.ver(t is not None and t.tag == "transitionitem", "%s: una toma empieza en una transición que no está" % nombre):
                real_a = int(_n(t, "start"))
                desde = real_a + int(round(_n(t, "cutPointTicks", 0) / TICKS * fps))
        if b == -1:
            t = hijos[i + 1] if i + 1 < len(hijos) else None
            if r.ver(t is not None and t.tag == "transitionitem", "%s: una toma acaba en una transición que no está" % nombre):
                real_b = int(_n(t, "end"))
                hasta = int(_n(t, "start")) + int(round(_n(t, "cutPointTicks", 0) / TICKS * fps))
        que = "%s, cuadro %d" % (nombre, desde)
        r.ver(real_b > real_a, "%s: dura %d" % (que, real_b - real_a))
        r.ver(int(_n(h, "out") - _n(h, "in")) == real_b - real_a, "%s: pide %d cuadros de toma para %d de línea" % (
            que, _n(h, "out") - _n(h, "in"), real_b - real_a))
        r.ver(0 <= _n(h, "in") and _n(h, "out") <= _n(h, "duration"), "%s: su trozo (%d a %d) se sale de su duración (%d)" % (
            que, _n(h, "in"), _n(h, "out"), _n(h, "duration")))
        if sal:
            r.ver(desde >= sal[-1][1], "%s: se encima con la de antes, que acaba en %d" % (que, sal[-1][1]))
        sal.append((desde, hasta, desde - real_a, h))
    for a, b, lado, corte, tipo, izq, der in trans:
        r.suma("transiciones")
        r.ver(b > a and 0 <= corte <= b - a, "%s: la transición de %d a %d corta en %d" % (nombre, a, b, corte))
        r.ver((izq or lado == "start-black") and (der or lado == "end-black"), "%s, cuadro %d: la transición «%s» no toca sus dos tomas" % (nombre, a, tipo))
    return sal


def _imagen(c, x, fila, corre, archivos, fps, W, H, que, r):
    """Una toma de la línea contra su clip del XML."""
    f = archivos.get(x.find("file").get("id"))
    foto = c.get("tipo") == "foto"
    r.ver(os.path.normcase(os.path.abspath(f[0])) == os.path.normcase(os.path.abspath(c["ruta"])), "%s: es otro archivo (%s)" % (que, os.path.basename(f[0])))
    dura = int(c["dura"])
    v = abs(float(c.get("velocidad", 1.0))) or 1.0
    if c.get("curva"):
        ks = c["curva"]
        v = max([1.0] + [abs(b[1] - a[1]) / max(1e-6, (b[0] - a[0]) / fps) for a, b in zip(ks, ks[1:])])
    if not foto:
        for k in (0, dura // 2, dura - 1):
            hay, debe = _segundo(x, corre + k, fps), _de_linea(c, k, fps)
            r.ver(abs(hay - debe) <= (0.51 * max(1.0, v) + 0.02) / fps, "%s: en su cuadro %d enseña el segundo %.3f y es el %.3f" % (que, k, hay, debe))
        fin = _segundo(x, _n(x, "out") - _n(x, "in"), fps)
        r.ver(fin <= f[3] + 1.5 / fps, "%s: pide hasta el segundo %.2f de un archivo de %.2f" % (que, fin, f[3]))
        r.ver(abs(_n(x, "pproTicksIn") / TICKS - _segundo(x, 0, fps)) <= (0.51 * max(1.0, v) + 0.02) / fps, "%s: su otra marca de entrada no cuadra" % que)
    w, h = f[1] or W, f[2] or H
    entera = c.get("ajuste") == "entera"
    ef = {e["tipo"]: e for e in c.get("efectos") or ()}
    borroso = ef.get("fondo_borroso")                      # la toma achicada sobre ella misma: manda su zoom
    entera = entera and not borroso
    base = (min if entera else max)(W / w, H / h) * 100.0
    ini = int(_n(x, "in")) + corre
    for k in (0, dura // 2, dura - 1):
        z, _ = _clave(c, "zoom", k, 1.0)
        if borroso:
            z = float(borroso.get("zoom") or 1.0)
        if "zoom_lento" in ef and z is not None:
            z *= 1.0 / (0.8 + 0.2 * k / float(max(1, dura - 1)))
        if z is not None:
            hay = _ajuste(x, "basic", "scale", ini + k, 100.0)
            r.ver(abs(hay - base * z) <= max(0.6, base * z * 0.012), "%s: en su cuadro %d va al %.1f %% y es al %.1f" % (que, k, hay, base * z))
        for prop, campo, lado, signo in (("x", "horiz", w, 1), ("y", "vert", h, -1)):
            p, _ = _clave(c, prop, k, 0.0)
            if borroso:
                p = float(borroso.get(prop) or 0)
            if p is not None:
                hay = _ajuste(x, "basic", "center", ini + k, 0.0, campo) * lado * signo
                r.ver(abs(hay - p) <= 1.5, "%s: en su cuadro %d va corrida %.0f px en %s y son %.0f" % (que, k, hay, prop, p))
        g, _ = _clave(c, "giro", k, 0.0)
        if g is not None:
            r.ver(abs(-_ajuste(x, "basic", "rotation", ini + k, 0.0) - g) <= 0.2, "%s: su giro no es el de la línea" % que)
    for i, lado in enumerate(("left", "right", "top", "bottom")):
        debe = 100.0 * float((c.get("recorte") or (0, 0, 0, 0))[i])
        r.ver(abs(_ajuste(x, "crop", lado, 0, 0.0) - debe) <= 0.06, "%s: su recorte no es el de la línea" % que)
    r.suma("rampas" if c.get("curva") else "cámara lenta o rápida" if not foto and abs(v - 1) > 1e-3 else "fotos" if foto else "tomas a su ritmo")


def _sonido(a, x, archivos, fps, que, r):
    f = archivos.get(x.find("file").get("id"))
    r.ver(os.path.normcase(os.path.abspath(f[0])) == os.path.normcase(os.path.abspath(a["ruta"])), "%s: es otro archivo (%s)" % (que, os.path.basename(f[0])))
    dura = int(a["dura"])
    for k in (0, dura - 1):
        hay, debe = _segundo(x, k, fps), float(a.get("en_s") or 0) + k / fps * float(a.get("velocidad", 1.0))
        r.ver(abs(hay - debe) <= 0.55 / fps * max(1.0, float(a.get("velocidad", 1.0))), "%s: suena el segundo %.3f y es el %.3f" % (que, hay, debe))
    ini, entra, sale = int(_n(x, "in")), int(a.get("entra") or 0), int(a.get("sale") or 0)
    ks = sorted((int(q), float(d)) for q, d in a.get("claves_db") or ())
    for k in sorted({entra + 1, dura // 2, dura - sale - 2} | {q for q, _ in ks}):
        if not entra < k < dura - sale - 1:                 # (en los fundidos manda el fundido)
            continue
        debe = _db(_entre(ks, k) if ks else float(a.get("db") or 0))
        hay = _ajuste(x, "audiolevels", "level", ini + k, 1.0)
        exacta = not ks or k in dict(ks)                    # (entre dos claves, recta en dB: el editor la hace recta en volumen)
        r.ver(abs(hay - debe) <= (0.012 if exacta else 0.25) * max(1.0, debe), "%s: en su cuadro %d va a %.2f y es a %.2f" % (que, k, hay, debe))


def comparar(linea, seq, archivos, r):
    fps = float(linea["fps"])
    tasa = _n(seq, "rate/timebase") * (1000 / 1001.0 if seq.findtext("rate/ntsc") == "TRUE" else 1.0)
    r.ver(abs(tasa - fps) < 0.01, "la secuencia va a %.3f cuadros por segundo y la línea a %.3f" % (tasa, fps))
    fps = tasa
    W, H = int(linea["ancho"]), int(linea["alto"])
    car = seq.find("media/video/format/samplecharacteristics")
    r.ver((_n(car, "width"), _n(car, "height")) == (W, H), "la secuencia no mide %dx%d" % (W, H))
    r.ver(int(_n(seq, "duration")) == int(linea["cuadros"]), "la secuencia dura %d cuadros y la línea %d" % (_n(seq, "duration"), linea["cuadros"]))
    pistas = seq.findall("media/video/track")
    nombres = [t.get("MZ.TrackName") or "" for t in pistas]
    corre = 1 if nombres and nombres[0] == "FONDOS" else 0
    filas = [_fila(t, archivos, fps, r, "V%d %s" % (i + 1, n)) for i, (t, n) in enumerate(zip(pistas, nombres))]
    vistos = set()
    textos = {t.get("clip") or t.get("id") for t in linea.get("textos") or () if str(t.get("texto") or "").strip()}
    # las pistas sin nada no viajan, y las barras de cine ocupan dos: a qué pista del archivo va cada una de la línea
    viaja = [c for c in linea["clips"] if not (c["tipo"] == "titulo" and c["id"] not in textos and not c.get("efectos"))]
    r.suma("títulos vacíos que no van", len(linea["clips"]) - len(viaja)) if len(viaja) < len(linea["clips"]) else None
    dobles = {int(c["pista"]) for c in viaja if any(e.get("tipo") == "barras" for e in c.get("efectos") or ())}
    usadas = sorted({int(c["pista"]) for c in viaja})
    va = {p: corre + i + sum(1 for q in dobles if q < p) for i, p in enumerate(usadas)}
    for c in viaja:
        n, a, b = va[int(c["pista"])], int(c["desde"]), int(c["desde"]) + int(c["dura"])
        que = "V%d, cuadro %d (%s)" % (n + 1, a, os.path.basename(c.get("ruta") or c.get("nombre") or c["tipo"])[:46])
        suyos = [x for x in (filas[n] if n < len(filas) else ()) if x[0] == a and x[1] == b]
        if not suyos:
            if any(e.get("tipo") == "barras" for e in c.get("efectos") or ()):       # (en dos mitades, cada una en su pista)
                hay = [x for f in filas for x in f if x[0] == a and x[1] == b and "CAPAS" in archivos[x[3].find("file").get("id")][0].upper()]
                if r.ver(len(hay) >= 2, "%s: faltan sus dos mitades" % que):
                    vistos |= {id(x[3]) for x in hay}
                    r.suma("barras de cine")
                continue
            r.ver(False, "%s: NO ESTÁ" % que)
            continue
        x = suyos[0]
        vistos.add(id(x[3]))
        if c["tipo"] in ("titulo", "color"):
            f = archivos[x[3].find("file").get("id")]
            r.ver("CAPAS" in f[0].upper() and os.path.isfile(f[0]) and os.path.getsize(f[0]) > 0, "%s: su dibujo no está" % que)
            r.suma("textos dibujados" if c["tipo"] == "titulo" else "colores")
        else:
            _imagen(c, x[3], filas[n], x[2], archivos, fps, W, H, que, r)
    for i, fila in enumerate(filas):
        apagada = pistas[i].findtext("enabled") == "FALSE"
        for a, _b, _c, x in fila:
            if apagada:
                r.suma("títulos para cambiar")
                r.ver(x.tag == "generatoritem", "V%d, cuadro %d: en la pista apagada hay una toma" % (i + 1, a))
            elif i == 0 and corre:
                r.suma("fondos de los lados")
            elif id(x) not in vistos and nombres[i] != "FRANJAS":
                r.ver("CAPAS" in (archivos[x.find("file").get("id")][0].upper() if x.find("file") is not None else ""), "V%d, cuadro %d: sobra" % (i + 1, a))
    # el sonido: cada pista estéreo son dos seguidas; se mira la izquierda, y que la derecha sea igual
    aud = seq.findall("media/audio/track")
    izq = [t for t in aud if t.get("currentExplodedTrackIndex") == "0"]
    der = [t for t in aud if t.get("currentExplodedTrackIndex") == "1"]
    r.ver(len(izq) == len(der), "a las pistas de sonido les falta un lado")
    cual = {p: i for i, p in enumerate(sorted({int(a["pista"]) for a in linea["audio"]}))}
    fi = [_fila(t, archivos, fps, r, "A%d" % (i + 1)) for i, t in enumerate(izq)]
    fd = [_fila(t, archivos, fps, r, "A%d derecha" % (i + 1)) for i, t in enumerate(der)]
    for a in linea["audio"]:
        i, ini = cual[int(a["pista"])], int(a["desde"])
        que = "A%d, cuadro %d (%s)" % (i + 1, ini, os.path.basename(a["ruta"])[:46])
        suyos = [x for x in (fi[i] if i < len(fi) else ()) if x[0] == ini and x[1] == ini + int(a["dura"])]
        if r.ver(suyos, "%s: NO ESTÁ" % que):
            _sonido(a, suyos[0][3], archivos, fps, que, r)
            r.suma("sonidos de %s" % (a.get("de") or "?"))
            if suyos[0][3].get("premiereChannelType") == "stereo":
                r.ver(any(x[0] == ini and x[1] == ini + int(a["dura"]) for x in fd[i]), "%s: solo tiene un lado" % que)
    # las ligas entre imagen y sonido
    donde = {}
    for medio, ts in (("video", pistas), ("audio", aud)):
        for p, t in enumerate(ts):
            for k, x in enumerate(t.findall("clipitem")):
                r.ver(x.get("id") not in donde, "el número %s está repetido" % x.get("id"))
                donde[x.get("id")] = (medio, p + 1, k + 1)
    for li in seq.iter("link"):
        r.ver(donde.get(li.findtext("linkclipref")) == (li.findtext("mediatype"), int(_n(li, "trackindex")), int(_n(li, "clipindex"))),
              "la liga a %s no apunta a su clip" % li.findtext("linkclipref"))
    return r


def revisar(lineas, xml):
    """Revision de ese .xml contra sus líneas (una secuencia por línea, en su orden)."""
    r = Revision()
    raiz = ET.parse(xml).getroot()
    archivos = _archivos(raiz, r)
    seqs = list(raiz.iter("sequence"))
    if r.ver(len(seqs) == len(lineas), "trae %d secuencias y son %d videos" % (len(seqs), len(lineas))):
        for l, s in zip(lineas, seqs):
            comparar(l, s, archivos, r)
    return r


def decir(r, titulo):
    print("%s  %s: %s" % ("BIEN" if not r.mal else "MAL ", titulo, " · ".join("%d %s" % (n, k) for k, n in sorted(r.cuenta.items()))))
    for m in r.mal[:25]:
        print("      " + m)
    if len(r.mal) > 25:
        print("      … y %d más" % (len(r.mal) - 25))
    return 1 if r.mal else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    A = sys.argv[1:]
    if len(A) < 2:
        print(__doc__)
        sys.exit(2)
    if "--evento" in A:
        xml, cuales = A[0], A[A.index("--evento") + 1:]
    else:
        xml, cuales = A[1], [A[0]]
    ls = []
    for ruta in cuales:
        with open(ruta, encoding="utf-8") as fh:
            ls.append(json.load(fh))
    sys.exit(decir(revisar(ls, xml), os.path.basename(xml)))

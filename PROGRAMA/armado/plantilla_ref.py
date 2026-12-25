# -*- coding: utf-8 -*-
"""
plantilla_ref.py - (18-nov) Un video de referencia (un Reel / TikTok / CapCut) convertido en PLANTILLA.

La persona (18-nov): «te daré videos que quiero que los conviertas en plantillas y detectes los cortes para poner mis
videos, y usa la música de cada plantilla, ya no le metas otra música; crea una sección para escoger qué plantilla quiero
usar en la página de Material».

De cada video se guarda, en DATOS/plantillas_ref/<nombre>/:
    musica.m4a      su audio tal cual (es LA musica del video que sale)
    portada.jpg     el cuadro mas representativo (para la tarjeta de Material)
    info.json       {"nombre", "origen", "dur", "fps", "ancho", "alto", "vertical",
                     "planos": [{"ini", "fin", "dur", "entra": "inicio"|"corte"|"destello"|"fundido"}],
                     "final": segundos del final con logo sobre negro (se cambia por la tarjeta final) o 0}

LOS CORTES. Las plantillas de CapCut cortan con cortes secos, DESTELLOS de luz (blanco o naranja) y FUNDIDOS: el detector
de escenas de ffmpeg (scdet) no veia ninguno en una y en otra daba planos de 23 s (medido). Aqui:
  1. cada cuadro, chico (64 px) y en color: histograma (3 x 16) y brillo;
  2. CAMBIO(t) = distancia entre el histograma de 0,4 s ANTES y el de 0,4 s DESPUES (mas largo que un destello): alto
     solo si el contenido de verdad cambio, venga como venga el cambio; un paneo o un destello dentro del mismo plano no;
  3. picos de CAMBIO separados al menos PLANO_MIN_S; el corte va al cuadro exacto: el mayor salto de un cuadro al
     siguiente (corte seco), el pico de brillo (destello) o la mitad del cambio (fundido);
  4. (24-dic) los cortes secos, también los que van muy juntos (planos de 0,13 s en un video de deporte): _secos.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

import rutas

W, H = 64, 112                 # cuadro de analisis (vertical); se escala sin deformar mas de la cuenta
VENTANA_S = 0.4                # antes / despues para medir el cambio de contenido
UMBRAL = 0.30                  # distancia de histogramas (0-1) que ya es otro plano
PLANO_MIN_S = 0.45
SALTO_SECO = 0.22              # cambio entre DOS cuadros vecinos: corte seco
DESTELLO = 0.16                # el brillo sube esto sobre lo de alrededor: destello
NEGRO = 0.09                   # brillo medio de un cuadro «negro con logo»
FINAL_MIN_S = 1.5
NEGRO_ALREDEDOR = 0.14         # (1.9.10) a los dos lados de un fundido a negro la imagen vuelve a tener esta luz
NEGRO_SALE_MAX_S = 1.5         # lo más que dura apagarse / abrir en un fundido a negro
MISMA_TOMA = 0.10              # distancia entre los cuadros limpios de antes y después de un destello: la misma toma
#                                (MEDIDO en las 21 plantillas: misma toma 0,016 / 0,054 / 0,087; otra toma, de 0,121 arriba:
#                                las novias de blanco de la PLANTILLA 4 se parecen mucho entre sí)
DETECTOR = 3                   # versión del detector: una plantilla guardada con otra se vuelve a leer (lista)
FORMA_PESO = 1.0               # peso del cambio de forma frente al de color
IA_CORTE = 0.6                 # (1.9.30) probabilidad de TransNetV2 desde la que un corte suyo se agrega
RAPIDO_MIN_S = 0.13            # (24-dic) lo que dura al menos un plano entre dos cortes secos (_secos); lo demás, PLANO_MIN_S
SECO_SALTO, SECO_SILUETA = 0.12, 0.12  # un corte seco cambia así entre dos cuadros vecinos, y la silueta también (no solo la luz)
SECO_SOLO = 14.0               # y destaca así sobre lo que cambian los tres cuadros de cada lado: corte, diga lo que diga la IA
SECO_DUDA = (0.07, 0.30, 4.0)  # con menos: la IA de cortes lo sospecha (desde esto), la silueta cambia mucho y destaca algo
SECO_CASI = (0.45, 0.30, 8.0)  # o la IA lo da por probable, y salta y destaca bastante
SECO_IA = (0.22, 3.0)          # o la IA lo da por seguro (IA_CORTE) y salta y destaca al menos así
FOGONAZO_S = 0.6               # lo que dura como mucho un golpe de luz sobre la misma toma: no es corte
FUNDIDO_MIN_S = 0.9            # un plano que entra en fundido dura al menos esto
BN_CROMA = 0.012               # (1.9.6) color medio por debajo de esto: plano en blanco y negro
LUZ_DESTELLO = 0.11            # (1.9.6) pico de brillo (0-1) en un cambio de plano: entra con luz
CALIDO_DESTELLO = 0.07         # o pico de calidez (rojo - azul): luz naranja
TRANS_MIN_S, TRANS_MAX_S = 0.2, 1.5    # lo que puede durar un fundido medido
PLANO_LARGO_S = 6.0            # (1.9.6) un hueco mas largo se parte...
PARTE_LARGA_S = 3.5            # ...en partes de unos 3,5 s que entran en fundido


def carpeta():
    return os.path.join(rutas.DATOS, "plantillas_ref")


def carpeta_fabrica():
    """(26-nov, la persona, con 10 videos: «todas son plantillas que deben venir por defecto») Las plantillas que
    TRAE el programa: recursos/plantillas_ref/<nombre>/ (van dentro del instalador). Las que la persona agrega siguen
    en DATOS/plantillas_ref; si una se llama igual que una de fabrica, manda la suya. Llevan musica con dueño: fuera de
    git y de la actualizacion publica (.gitignore, construir.ps1), como recursos/audio; en Mac van cifradas
    (protegidos.py, paquete «plantillas») y el .dmg completo las guarda tambien en rutas.PROTEGIDOS (2-dic): despues de
    una actualizacion publica, que cambia la app entera, se leen de ahi."""
    propia = os.path.join(rutas.RECURSOS, "plantillas_ref")
    if rutas._con_archivos(propia):
        return propia
    aparte = os.path.join(rutas.PROTEGIDOS, "plantillas_ref")
    return aparte if rutas._con_archivos(aparte) else propia


# (1.9.35, 1-dic, la persona: «renombra bien las plantillas horizontales y verticales» —eligio «por tipo y numero»— y
# «cualquier ejemplo que se suba se renombra por el que sigue») Verticales: «BODA n» / «XV n» segun su categoria;
# horizontales: «HORIZONTAL n» desde el 3 (la 1 es la automatica —los tráilers de siempre— y la 2, «Denis e Iris»:
# su carpeta sigue llamandose TRAILER PLANTILLA 2 y la ventana la muestra como «Horizontal 2»). Las 14 de fabrica
# «PLANTILLA k» pasan a «BODA k» (su carpeta en recursos se renombro; renombrar_todas lleva lo de la persona y su estado).
FABRICA_VIEJA = {"PLANTILLA %d" % k: "BODA %d" % k for k in range(1, 15)}
# (24-dic) y «REFERENCIA n» las que se suben desde hoy, de pie o acostadas y de cualquier tema (importar): «HORIZONTAL 4» se
# confundía con la Horizontal 4 del programa, y a un video de deporte no se le puede llamar «BODA 22»
_NOMBRE_TIPO = re.compile(r"^(BODA|XV|HORIZONTAL|REFERENCIA) (\d+)$")
REFERENCIA = "REFERENCIA"
HORIZONTAL_DESDE = 3
NOMBRE_TRAILER_2 = "TRAILER PLANTILLA 2"


def _usados(prefijo):
    ns = []
    for base in (carpeta(), carpeta_fabrica()):
        try:
            nombres = os.listdir(base)
        except OSError:
            continue
        for n in nombres:
            m = _NOMBRE_TIPO.match(n)
            if m and m.group(1) == prefijo:
                ns.append(int(m.group(2)))
    if prefijo == "BODA":
        ns.append(len(FABRICA_VIEJA))           # las 14 de fabrica, aunque aun tengan su nombre viejo
    return ns


def siguiente_nombre(horizontal, cat="boda"):
    """El nombre que sigue: «HORIZONTAL 4», «BODA 22», «XV 2»..."""
    pref = "HORIZONTAL" if horizontal else ("XV" if cat == "xv" else "BODA")
    return "%s %d" % (pref, max(_usados(pref) + [HORIZONTAL_DESDE - 1 if horizontal else 0]) + 1)


def siguiente_referencia():
    """(24-dic) «REFERENCIA n»: el nombre de la que se sube, sea de lo que sea."""
    return "%s %d" % (REFERENCIA, max(_usados(REFERENCIA) + [0]) + 1)


def _categoria_elegida():
    """La categoria elegida en la pagina Vertical (estado «plantillas_categoria»); sin elegir, «boda»."""
    try:
        with open(rutas.ESTADO, encoding="utf-8") as f:
            c = str(json.load(f).get("plantillas_categoria") or "").lower()
        return c if c in CATEGORIAS else "boda"
    except Exception:
        return "boda"


def renombrar_todas(log=print):
    """(1.9.35) Las plantillas de la persona con nombre viejo («DESCARGA 4», «PLANTILLA XV 1», «PLANTILLA HORIZONTAL
    1») pasan a «BODA n» / «XV n» / «HORIZONTAL n» (carpeta e info.json), y lo marcado en el estado se lleva al nombre
    nuevo. Nada se borra. Se puede llamar siempre: lo ya renombrado no se toca. Devuelve {viejo: nuevo}."""
    base = carpeta()
    mapa = dict(FABRICA_VIEJA)
    cambios = {}
    try:
        nombres = sorted(os.listdir(base), key=_orden_natural) if os.path.isdir(base) else []
    except OSError:
        nombres = []
    for n in nombres:
        if _NOMBRE_TIPO.match(n) or n == NOMBRE_TRAILER_2:
            continue
        ruta_i = os.path.join(base, n, "info.json")
        try:
            with open(ruta_i, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        if d.get("automatico"):     # (1.9.96) AUTOMATICO 1-3 y TRAILER PLANTILLA 4 se llaman asi: renombrarlas en cada
            continue                # arranque las DUPLICABA (automaticas.preparar las volvia a hacer: BODA 22-28...)
        if n in FABRICA_VIEJA:
            nuevo = FABRICA_VIEJA[n]
        else:
            horizontal = d.get("seccion") in ("trailer", "largo") or not d.get("vertical", True)
            nuevo = siguiente_nombre(horizontal, categoria(d))
        if os.path.exists(os.path.join(base, nuevo)):
            continue
        try:
            os.rename(os.path.join(base, n), os.path.join(base, nuevo))
            d["nombre"] = nuevo
            with open(os.path.join(base, nuevo, "info.json"), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
            mapa[n] = cambios[n] = nuevo
        except OSError as ex:
            log("Aviso: no se pudo renombrar la plantilla «%s» (%s)" % (n, ex))
    try:                                         # lo marcado, con el nombre nuevo
        with open(rutas.ESTADO, encoding="utf-8") as f:
            est = json.load(f)
        cambio = False
        for k in ("plantillas_ref", "plantillas_trailer", "plantillas_largas"):
            v = est.get(k)
            if isinstance(v, list):
                nv = [mapa.get(x, x) for x in v]
                if nv != v:
                    est[k], cambio = nv, True
        if cambio:
            tmp = rutas.ESTADO + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(est, f, ensure_ascii=False, indent=1)
            os.replace(tmp, rutas.ESTADO)
    except Exception:
        pass
    if cambios:
        log("Plantillas renombradas: %s." % ", ".join("%s -> %s" % (a, b) for a, b in cambios.items()))
    return cambios


def _nombre_limpio(n):
    n = re.sub(r"[^\w\- ]+", "", os.path.splitext(os.path.basename(n))[0]).strip().upper()
    return re.sub(r"\s+", " ", n) or "PLANTILLA"


def _probe(ruta):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,width,height,r_frame_rate:stream_side_data=rotation",
                        "-of", "json", ruta], capture_output=True, text=True, errors="replace", timeout=60, creationflags=rutas.SIN_VENTANA)
    j = json.loads(r.stdout or "{}")
    v = next((s for s in j.get("streams") or [] if s.get("codec_type") == "video"), {})
    a = any(s.get("codec_type") == "audio" for s in j.get("streams") or [])
    num, _, den = (v.get("r_frame_rate") or "30/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    ancho, alto = int(v.get("width") or 0), int(v.get("height") or 0)
    rot = [d.get("rotation") for d in v.get("side_data_list") or [] if "rotation" in d]
    if rot and abs(int(float(rot[0]))) % 180 == 90:
        ancho, alto = alto, ancho
    return float((j.get("format") or {}).get("duration") or 0), fps, ancho, alto, a


def _franjas(ruta, dur):
    """(1.9.6, «denis y iris»: tráiler de cine 2.39:1 dentro de 16:9) 'crop=w:h:x:y' de las franjas negras que el
    video trae fijas (cropdetect a 1 cuadro por segundo, el recorte que mas se repite), o '' si no tiene."""
    from collections import Counter
    p = subprocess.run(["ffmpeg", "-v", "info", "-i", ruta, "-vf", "fps=1,cropdetect=24:2:0", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace", timeout=600, creationflags=rutas.SIN_VENTANA)
    vistos = Counter(re.findall(r"crop=(\d+:\d+:\d+:\d+)", p.stderr or ""))
    if not vistos:
        return ""
    w, h, x, y = (int(v) for v in vistos.most_common(1)[0][0].split(":"))
    # el mas grande de los que se repiten (en una escena oscura cropdetect recorta de mas)
    comunes = [tuple(int(v) for v in k.split(":")) for k, c in vistos.items() if c >= 0.1 * sum(vistos.values())]
    w, h, x, y = max(comunes, key=lambda c: c[0] * c[1]) if comunes else (w, h, x, y)
    return "crop=%d:%d:%d:%d" % (w, h, x, y) if w >= 16 and h >= 16 else ""


def _cuadros(ruta, fps, vertical=True, recorte=""):
    """[(histograma normalizado (48), brillo 0-1)] de cada cuadro."""
    import numpy as np
    # (1.9.6) el cuadro de analisis va en la orientacion del video y lleno de imagen (sin relleno ni franjas negras):
    # un video horizontal en 64 x 112 era 1/3 imagen y 2/3 negro, y con franjas de cine menos de 1/4; los cambios de
    # plano no llegaban al UMBRAL y el brillo medio parecia «final en negro» (denis y iris: 2 planos en 2:55)
    w, h = (W, H) if vertical else (H, W)
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-vf",
                        "fps=%g,%sscale=%d:%d" % (fps, recorte + "," if recorte else "", w, h),
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, timeout=900, creationflags=rutas.SIN_VENTANA)
    n = len(p.stdout) // (w * h * 3)
    if n < 2:
        return np.zeros((0, 48)), np.zeros(0), np.zeros((0, 112))
    a = np.frombuffer(p.stdout[:n * w * h * 3], np.uint8).reshape(n, h * w, 3)
    hist = np.concatenate([np.stack([np.bincount(c, minlength=16) for c in (a[:, :, k] >> 4)]) for k in range(3)], 1)
    hist = hist.astype(np.float32) / float(h * w * 3)
    brillo = a.mean(axis=(1, 2)) / 255.0
    _cuadros.calido = (a[:, :, 0].astype(np.float32) - a[:, :, 2]).mean(axis=1) / 255.0   # (1.9.6) rojo - azul
    # (1.9.6) cuanto color tiene cada cuadro (Cb y Cr de video, 0-1; un cuadro en blanco y negro da ~0) y una muestra
    # cada medio segundo para medir el color de la referencia (look_ref)
    croma = np.zeros(n, np.float32)
    for i in range(0, n, 400):
        x = a[i:i + 400].astype(np.float32) / 255.0
        y = x @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        croma[i:i + 400] = np.sqrt(((x[..., 2] - y) * 0.5389) ** 2 + ((x[..., 0] - y) * 0.6350) ** 2).mean(axis=1)
    _cuadros.croma = croma
    _cuadros.muestra = a[::max(1, int(round(fps / 2.0)))].astype(np.float32) / 255.0
    # (18-nov, plantilla 1: fundidos lentos entre planos del mismo color rosa) la FORMA de la imagen: gris de 8 x 14,
    # sin su brillo medio (un destello no cuenta como otra forma)
    filas, cols = (14, 8) if vertical else (8, 14)
    g = a.reshape(n, h, w, 3).mean(axis=3).reshape(n, filas, h // filas, cols, w // cols).mean(axis=(2, 4))
    g = g.reshape(n, -1) - g.reshape(n, -1).mean(axis=1, keepdims=True)
    g /= (np.linalg.norm(g, axis=1, keepdims=True) + 1e-6)
    return hist, brillo, g


def _distancia(a, b):
    import numpy as np
    return 0.5 * np.abs(a - b).sum(axis=-1)          # 0 = igual, 1 = nada en comun


def _secos(p1, vecino, silueta, brillo, dist, fps, util, negros):
    """[cuadro] LOS CORTES SECOS, TAMBIÉN LOS RÁPIDOS (24-dic, para que «sube tu video de cualquier tema» respete sus cortes). Un corte
    de verdad salta en UN cuadro: los de al lado casi no cambian (MEDIDO: 0,01 contra 0,2-0,9), y cambia la silueta. Un fundido
    cambia en varios cuadros; un destello o las luces de la pista cambian el color, no la silueta, o vuelven a la misma toma.
    MIRADO cuadro a cuadro en las 24 referencias de boda y XV: salen los 8 planos de 0,13 a 0,3 s con que entra la BODA 9 (no salía
    ninguno), los 5 de la PLANTILLA 2 y los cortes entre luces de la XV 1 (13,7 y 17,7 s), y ningún falso."""
    import numpy as np
    minimo = max(3, int(round(RAPIDO_MIN_S * fps)))
    hay = []
    for f in range(minimo, util - minimo + 1):
        s = float(vecino[f])
        if s < SECO_SALTO or s < vecino[f - 1] or (f + 1 < util and s < vecino[f + 1]) or brillo[f] <= NEGRO:
            continue
        lado = float(np.median([vecino[q] for q in range(max(1, f - 3), min(util, f + 4)) if q != f]))
        sil, destaca = float(silueta(f - 1, f)), s / max(0.01, lado)
        if sil < SECO_SILUETA or min(float(dist(f - 2, f + 1)), float(dist(f - 3, f + 2))) < 0.6 * s:
            continue                                 # la misma silueta con otra luz, o un cuadro suelto que vuelve a lo de antes
        ia = float(max(p1[f - 1:f + 1], default=0.0))
        if not (destaca >= SECO_SOLO or (ia >= SECO_DUDA[0] and sil >= SECO_DUDA[1] and destaca >= SECO_DUDA[2])
                or (ia >= SECO_CASI[0] and s >= SECO_CASI[1] and destaca >= SECO_CASI[2])
                or (ia >= IA_CORTE and s >= SECO_IA[0] and destaca >= SECO_IA[1])):
            continue
        baja = next(((i0, i1) for i0, i1 in negros if i0 <= f <= i1), None)
        if baja and float(brillo[f] - brillo[f - 1]) < 0.5 * float(brillo[baja[1]] - brillo[baja[0]:baja[1] + 1].min()):
            continue                                 # la bajada a negro cuenta como UN cambio: donde vuelve la imagen, si vuelve de golpe
        luz = float(brillo[f] - brillo[f - 1])
        if abs(luz) >= DESTELLO:                     # ¿un golpe de luz? la misma silueta vuelve a verse al apagarse (o se veía antes)
            otros = np.arange(f + 2, min(util, f + int(FOGONAZO_S * fps))) if luz > 0 else np.arange(max(0, f - int(FOGONAZO_S * fps)), f - 1)
            if len(otros) and float(silueta(otros, f - 2 if luz > 0 else f + 2).min()) < SECO_SILUETA:
                continue
        hay.append((s, f))
    van = []
    for _s, f in sorted(hay, reverse=True):
        if all(abs(f - g) >= minimo for g in van):
            van.append(f)
    return sorted(van)


def _con_secos(exactos, formas, secos, vecino, brillo, dist, fps, negros):
    """(exactos, formas) con los cortes secos: cada uno en SU cuadro. Lo que la medida ancha dejó a su lado (2 o 3 cuadros tarde, o
    un «fundido» que era él visto de lejos) se quita; si entraba con un golpe de luz de verdad, sigue entrando con destello. Tras un
    golpe a negro, la toma nueva entra cuando vuelve la imagen (es ahí donde cae el golpe de la música), no en el cuadro más oscuro."""
    import numpy as np
    minimo, w = max(3, int(round(RAPIDO_MIN_S * fps))), max(2, int(round(VENTANA_S * fps)))
    pares = list(zip(exactos, formas[1:]))
    for f in secos:
        if any(g == f for g, _e in pares):
            continue
        m = next((m for m, (i0, i1) in negros.items() if i0 <= f <= i1), None)
        if m is not None:
            i0, i1 = negros.pop(m)
            pares = [x for x in pares if x[0] != m] + [(f, "corte")]
            apaga = next((q for q in range(i0, f) if brillo[q] <= NEGRO), f) - i0
            if apaga > 0.15 * fps:                   # la de antes sí se apaga despacio: sigue siendo un fundido a negro
                negros[f] = (i0, i1)
                pares[-1] = (f, "negro")
            continue
        viejos = [(g, e) for g, e in pares if g not in secos and e != "negro" and
                  (abs(f - g) < minimo or (abs(f - g) <= w // 2 and e != "corte" and vecino[g] < SALTO_SECO))]
        forma = "corte"
        for g, e in viejos:
            a, b = brillo[max(0, f - w):f - 1], brillo[g + 3:g + 3 + w]
            if e == "destello" and len(a) and len(b) and float(brillo[g]) - max(float(np.median(a)), float(np.median(b))) >= LUZ_DESTELLO:
                forma = "destello"
        pares = [x for x in pares if x not in viejos] + [(f, forma)]
    pares.sort()
    # un «fundido» o «destello» pegado a un corte seco (la medida ancha mira a 0,4 s) y con la MISMA toma a los dos lados: era ese
    # corte visto de lejos, o un plano claro entre dos oscuros (VISTO en una referencia de deporte: tres cortes de más)
    fuera = set()
    for g, e in pares:
        if e in ("fundido", "destello") and g not in secos and vecino[g] < SALTO_SECO and any(abs(g - f) <= w for f in secos):
            a, b = max([f for f in secos if f < g] or [0]), min([f for f in secos if f > g] or [len(vecino)])
            lo, hi = max(a + 1, g - w), min(b - 2, g + w, len(vecino) - 1)
            if lo < g < hi and float(dist(lo, hi)) < UMBRAL:
                fuera.add(g)
    pares = [x for x in pares if x[0] not in fuera]
    return [f for f, _e in pares], ["inicio"] + [e for _f, e in pares]


def detectar(ruta, de_todo=False):
    """(info sin guardar). Los planos del video con su forma de entrar y el final con logo. de_todo (24-dic): la referencia de un
    «Otro» —un viaje, un negocio— con un plano de 10 s lo lleva entero, no en trozos con fundido como en una boda."""
    import numpy as np
    dur, fps, ancho, alto, con_audio = _probe(ruta)
    recorte = _franjas(ruta, dur)
    hist, brillo, forma = _cuadros(ruta, fps, alto > ancho, recorte)
    n = len(brillo)
    if n < 4:
        raise RuntimeError("no se pudieron leer los cuadros de %s" % os.path.basename(ruta))
    w = max(2, int(round(VENTANA_S * fps)))

    def dist(i, j):                                  # color O forma: lo que mas cambie
        return np.maximum(_distancia(hist[i], hist[j]), FORMA_PESO * (1.0 - (forma[i] * forma[j]).sum(axis=-1)) / 2.0)
    vecino = np.zeros(n)
    vecino[1:] = dist(np.arange(1, n), np.arange(0, n - 1))
    cambio = np.zeros(n)
    t = np.arange(w, n - w)
    cambio[w:n - w] = dist(t - w, t + w)
    # brillo de alrededor (mediana de una ventana ancha) para ver destellos
    fondo = np.array([np.median(brillo[max(0, t - 3 * w):t + 3 * w + 1]) for t in range(n)])
    # final con logo: los ultimos cuadros casi negros
    final_f = 0
    for t in range(n - 1, -1, -1):
        if brillo[t] > NEGRO:
            break
        final_f += 1
    if final_f / fps < FINAL_MIN_S:
        final_f = 0
    util = n - final_f
    # picos de cambio
    cortes, minimo = [], int(PLANO_MIN_S * fps)
    orden = sorted((t for t in range(w, util - w) if cambio[t] >= UMBRAL), key=lambda t: -cambio[t])
    for t in orden:
        if all(abs(t - c) >= minimo for c in cortes):
            cortes.append(t)
    cortes.sort()
    exactos, formas, ini = [], ["inicio"], 0
    for c in cortes:                                 # el cuadro exacto y la forma de entrar del plano que empieza
        zona = range(max(1, c - w), min(util, c + w + 1))
        seco = max(zona, key=lambda t: vecino[t])
        pico = max(zona, key=lambda t: brillo[t] - fondo[t])
        if brillo[pico] - fondo[pico] >= DESTELLO:
            f, entra = pico, "destello"
        elif vecino[seco] >= SALTO_SECO:
            f, entra = seco, "corte"
        else:
            f, entra = c, "fundido"
        if f - ini < (FUNDIDO_MIN_S * fps if entra == "fundido" else minimo) or util - f < minimo:
            continue                                 # (un fundido dejaba planitos de 0,4 s: su principio y su final)
        exactos.append(f)
        formas.append(entra)
        ini = f
    # (26-nov, la persona: «las plantillas aún no se acoplan bien a los cortes y tomas». MIRADO cuadro a cuadro en su
    # «DESCARGA 2»: 5 tomas unidas con FUNDIDOS A NEGRO y dos destellos DENTRO de la primera; aquí salían 7 planos: el
    # destello de 0,6 s como cambio de plano, un «fundido» inventado a mitad de la 4.ª toma (era su salida lenta a negro,
    # 1,2 s) y cortes secos donde la referencia baja a negro.)
    # 1) FUNDIDOS A NEGRO: el brillo baja hasta casi negro y vuelve a subir en menos de 1 s. El cambio de plano es el
    #    cuadro más oscuro; «sale» = lo que tarda en apagarse la toma de antes, «trans» = lo que tarda en abrir la nueva.
    negros, t = {}, 1
    while t < util - 1:
        if brillo[t] > NEGRO:
            t += 1
            continue
        b = t
        while b + 1 < util and brillo[b + 1] <= NEGRO:
            b += 1
        m = t + int(np.argmin(brillo[t:b + 1]))
        # donde empieza a apagarse / termina de abrir: el último cuadro que aún tiene casi toda la luz de su lado
        # (una bajada lenta trae cuadros iguales por el medio: «mientras baje» se quedaba corto, 0,3 s de 1,2)
        # y el máximo del lado tampoco vale: un destello 1,3 s después se tomaba por «la luz de la toma» y el fundido
        # se tragaba ese corte, PLANTILLA 2) Se camina mientras la luz siga subiendo, perdonando 2 cuadros iguales.
        tope = int(NEGRO_SALE_MAX_S * fps)

        def caminar(desde, paso):
            j, quietos, ultimo = desde, 0, desde
            while 0 < j + paso < util - 1 and abs(j + paso - m) <= tope:
                if brillo[j + paso] - brillo[j] > 0.003:
                    quietos, ultimo = 0, j + paso
                else:
                    quietos += 1
                    if quietos > 2:
                        break
                j += paso
            return ultimo
        i0, i1 = caminar(t, -1), caminar(b, 1)
        if (b - t) < fps and m > minimo and util - m > minimo \
                and brillo[i0] >= NEGRO_ALREDEDOR and brillo[i1] >= NEGRO_ALREDEDOR:
            negros[m] = (i0, i1)
        t = b + 1
    if negros:
        pares = [(f, e) for f, e in zip(exactos, formas[1:])
                 if not any(i0 - w <= f <= i1 + w for i0, i1 in negros.values())]
        pares += [(m, "negro") for m in negros]
        pares.sort()
        exactos, formas = [f for f, _ in pares], ["inicio"] + [e for _, e in pares]
    # 1b) (1.9.30, la persona: «pule más el análisis de los cortes»; con TransNetV2, analisis/cortes_ia.py) la IA de
    #    cortes. MIRADO cuadro a cuadro: en la XV 1 se escapaban cortes rápidos (1,57 y 17,7 s) y en DESCARGA 1 dos
    #    fundidos cruzados (23,8 y 30,8 s); y un «fundido» de 13,1 s era el mismo plano (la IA: 0). Se agregan sus
    #    cortes seguros (>= IA_CORTE) lejos de los que hay y que no son la salida a negro, y se quitan los fundidos de
    #    los píxeles que la IA no ve para nada.
    pr = None
    try:
        import cortes_ia
        pr = cortes_ia.probabilidades(ruta, fps) if cortes_ia.disponible() else None
    except Exception:
        pr = None
    if pr is not None:
        p1, pm = [np.concatenate([a[:n], np.zeros(max(0, n - len(a)))]) for a in pr]
        pares = []
        for f, e in zip(exactos, formas[1:]):
            zona = slice(max(0, f - w), min(n, f + w + 1))
            # (MEDIDO: el falso de DESCARGA 1 a 13,1 s daba 0,000/0,002; uno real de la XV 1, 0,039/0,071, y otro
            # falso, 0,016/0,057: solo se quita lo que la IA ve en CERO)
            if e == "fundido" and float(p1[zona].max()) < 0.01 and float(pm[zona].max()) < 0.02:
                continue                             # un fundido que no es (el mismo plano)
            pares.append((f, e))
        for t in range(1, n - 1):
            if p1[t] < IA_CORTE or p1[t] < p1[t - 1] or p1[t] < p1[t + 1]:
                continue
            f = t + 1                                # la IA marca el último cuadro del plano que sale
            if f < minimo or util - f < minimo or any(abs(f - g) <= w + 2 for g, _e in pares):
                continue
            if any(abs(f - g) < minimo for g, _e in pares):
                continue
            if float(brillo[f:min(util, f + int(0.6 * fps))].min(initial=1.0)) <= NEGRO:
                continue                             # la salida a negro del final, no otro plano
            if float(brillo[max(0, f - int(0.8 * fps)):f].min(initial=1.0)) <= NEGRO:
                continue                             # (XV 1, 3,73 s) la entrada desde negro del mismo plano
            run = int((pm[max(0, t - 6):t + 7] > 0.5).sum())
            pares.append((f, "fundido" if run >= 3 else "corte"))
        pares.sort()
        exactos, formas = [f for f, _ in pares], ["inicio"] + [e for _, e in pares]
    # 2) UN DESTELLO NO ES UN CORTE: si a los dos lados del destello se ve la MISMA toma (cuadros limpios, sin la luz),
    #    el plano sigue; la luz queda apuntada en «destellos» para ponerla encima, a su segundo.
    calido = getattr(_cuadros, "calido", np.zeros(n))
    calido_fondo = np.array([np.median(calido[max(0, t - 3 * w):t + 3 * w + 1]) for t in range(n)])

    def limpio(j):
        return 0 <= j < util and abs(brillo[j] - fondo[j]) < 0.03 and brillo[j] > NEGRO \
            and abs(calido[j] - calido_fondo[j]) < 0.03
    sueltos, quedan = [], []
    for k, f in enumerate(exactos):
        entra = formas[k + 1]
        tope_a = exactos[k - 1] if k else 0
        tope_b = exactos[k + 1] if k + 1 < len(exactos) else util
        a = next((j for j in range(f - 2, max(tope_a, f - int(1.2 * fps)), -1) if limpio(j)), None)
        b = next((j for j in range(f + 2, min(tope_b, f + int(1.2 * fps))) if limpio(j)), None)
        if os.environ.get("TRAILER_DIAG_REF") and a is not None and b is not None:
            print("   diag %.2f s %s: antes %.2f despues %.2f pico %.2f distancia %.3f" % (
                f / fps, entra, a / fps, b / fps, float((brillo[a:b + 1] - fondo[a:b + 1]).max()), float(dist(a, b))))
        if entra != "negro" and a is not None and b is not None \
                and float((brillo[a:b + 1] - fondo[a:b + 1]).max()) >= DESTELLO and float(dist(a, b)) < MISMA_TOMA:
            # (VISTO en la PLANTILLA 2: corte seco y, 4 cuadros después, el destello ya dentro de la toma nueva; los dos
            # cuadros limpios caían en la toma nueva y se perdían 7 cortes de verdad) si más lejos, a +-0,4 s, SÍ es
            # otra toma, el corte existe: va en el cuadro donde cambia, y sigue entrando con destello
            la = next((j for j in range(min(a, f - w), max(tope_a, f - int(1.6 * fps)), -1) if limpio(j)), None)
            lb = next((j for j in range(max(b, f + w), min(tope_b, f + int(1.6 * fps))) if limpio(j)), None)
            if la is not None and lb is not None and float(dist(la, lb)) >= UMBRAL:
                total = float(dist(la, lb))
                lado = range(la + 1, a + 1) if float(dist(la, a)) >= 0.5 * total else range(b, lb + 1)
                ref = la if lado.start == la + 1 else b
                f2 = next((j for j in lado if float(dist(ref, j)) >= 0.5 * total), f)
                if f2 - tope_a >= minimo and tope_b - f2 >= minimo:
                    quedan.append((f2, "destello"))
                    continue
            sueltos.append(a + int(np.argmax(brillo[a:b + 1] - fondo[a:b + 1])))
            continue
        quedan.append((f, entra))
    exactos, formas = [f for f, _ in quedan], ["inicio"] + [e for _, e in quedan]
    secos = _secos(p1 if pr is not None else np.zeros(n), vecino, lambda i, j: FORMA_PESO * (1.0 - (forma[i] * forma[j]).sum(axis=-1)) / 2.0,
                   brillo, dist, fps, util, list(negros.values()))
    exactos, formas = _con_secos(exactos, formas, secos, vecino, brillo, dist, fps, negros)
    sueltos = [s for s in sueltos if all(abs(s - f) > 0.15 * fps for f in secos)]
    # los demás destellos que caen dentro de un plano (ni siquiera llegaron a contarse como corte)
    for j in range(1, util - 1):
        if brillo[j] - fondo[j] >= DESTELLO and brillo[j] >= brillo[j - 1] and brillo[j] > brillo[j + 1] \
                and all(abs(j - f) > 0.3 * fps for f in exactos) and all(abs(j - s) > 0.3 * fps for s in sueltos):
            sueltos.append(j)
    # (1.9.6, la persona: «las transiciones y destellos TAL CUAL como el video») en «denis y iris» la luz (blanca o
    # naranja) entra DURANTE el fundido: un pico de luz o de calidez que sube sobre lo de antes Y lo de despues
    # (un fundido de una toma oscura a una clara solo sube: no cuenta). Medido mirando los cuadros: 20,5 24,5 40,9 52,9
    # 92,9 125,7 134 s eran destellos; con LUZ_DESTELLO 0,11 / CALIDO_DESTELLO 0,07 salen esos y pocos de mas.
    calido = getattr(_cuadros, "calido", np.zeros(n))
    luz_en, durs = {}, {}
    wl = max(2, int(round(0.6 * fps)))               # la luz se busca a +-0,6 s y se compara con 0,6-2,4 s antes/despues
    for f in exactos:
        if f in negros:                              # fundido a negro: sus tiempos ya están medidos
            luz_en[f] = False
            durs[f] = min(TRANS_MAX_S, max(0.1, (negros[f][1] - f) / fps))
            continue

        def pico(serie):
            antes = np.median(serie[max(0, f - 4 * wl):max(1, f - wl)])
            despues = np.median(serie[f + wl:f + 4 * wl + 1]) if f + wl < n else antes
            return float(serie[max(0, f - wl):f + wl + 1].max() - max(antes, despues))
        luz_en[f] = pico(brillo) >= LUZ_DESTELLO or pico(calido) >= CALIDO_DESTELLO
        # lo que dura el fundido: donde el cambio sigue en la mitad de su pico (menos la ventana de medida)
        a0 = b0 = f
        while a0 > 0 and cambio[a0 - 1] >= 0.5 * cambio[f]:
            a0 -= 1
        while b0 < n - 1 and cambio[b0 + 1] >= 0.5 * cambio[f]:
            b0 += 1
        durs[f] = min(TRANS_MAX_S, max(TRANS_MIN_S, (b0 - a0 - 2 * w) / fps))
    croma_s = getattr(_cuadros, "croma", None)

    def _gris_en(f, fps_):
        """(1.9.39, el pack de la persona trae «Transition Desaturation») ¿el fundido pasa por gris? El color cae en el
        corte a menos de la mitad del de los dos lados (y los lados tienen color: no es un plano en blanco y negro)."""
        if croma_s is None or len(croma_s) != n:
            return False
        w2 = max(2, int(round(0.6 * fps_)))
        antes = float(np.median(croma_s[max(0, f - 4 * w2):max(1, f - w2)]))
        despues = float(np.median(croma_s[f + w2:f + 4 * w2 + 1])) if f + w2 < n else antes
        lados = min(antes, despues)
        return lados >= 3 * BN_CROMA and float(croma_s[max(0, f - w2):f + w2 + 1].min()) <= 0.45 * lados
    limites = [0] + exactos + [util]
    lista = []
    for k in range(len(limites) - 1):
        a, b = limites[k], limites[k + 1]
        if b - a < 1:
            continue
        # (1.9.6, «denis y iris»: 1:16-1:31 eran fundidos tan suaves entre tomas parecidas que no se ven: un hueco de
        # 15,7 s salia como UNA toma quieta del evento) un hueco de mas de PLANO_LARGO_S se parte en partes iguales de
        # unos PARTE_LARGA_S que entran en fundido (con tomas del evento queda vivo, como la referencia)
        partes = max(1, int(round((b - a) / fps / PARTE_LARGA_S))) if (b - a) / fps > PLANO_LARGO_S and not de_todo else 1
        for j in range(partes):
            a2, b2 = a + (b - a) * j // partes, a + (b - a) * (j + 1) // partes
            pl = {"ini": round(a2 / fps, 3), "fin": round(b2 / fps, 3), "dur": round((b2 - a2) / fps, 3),
                  "entra": (formas[k] if k < len(formas) else "corte") if j == 0 else "fundido"}
            if j == 0 and a in durs:
                pl["trans"] = round(durs[a], 2)          # segundos del fundido del original
                if a in negros:                          # lo que tarda en apagarse la toma de antes
                    pl["sale"] = round(min(NEGRO_SALE_MAX_S, max(0.1, (a - negros[a][0]) / fps)), 2)
                if luz_en.get(a) and pl["entra"] != "destello":
                    pl["luz"] = True                     # y entra con luz (destello encima del fundido)
                if pl["entra"] == "fundido" and not pl.get("luz") and _gris_en(a, fps):
                    pl["gris"] = True                    # (1.9.39) y pasa por gris (la transicion de desaturar)
            lista.append(pl)
    # (1.9.6, «pule más, no es igual al ejemplo») los planos en BLANCO Y NEGRO de la referencia (casi sin color en
    # su mitad central) y el COLOR del resto (look_ref: luz, contraste y tono en Lab) para llevarlo a las tomas
    croma = getattr(_cuadros, "croma", None)
    color_ref = None
    if croma is not None and len(croma) == n:
        for pl in lista:
            i0, i1 = int(pl["ini"] * fps), int(pl["fin"] * fps)
            m = croma[i0 + (i1 - i0) // 4:i1 - (i1 - i0) // 4 + 1]
            if len(m) and float(np.median(m)) < BN_CROMA:
                pl["bn"] = True
        try:
            import look_ref
            muestra = getattr(_cuadros, "muestra", None)
            paso = max(1, int(round(fps / 2.0)))
            if muestra is not None:
                color = [muestra[k] for k in range(len(muestra))
                         if k * paso < util and croma[min(n - 1, k * paso)] >= BN_CROMA]
                color_ref = look_ref.estadisticas(color)
                # (1.9.6, «mejora el blanco y negro») la luz y el contraste de SUS planos en blanco y negro
                bn = [muestra[k] for k in range(len(muestra))
                      if k * paso < util and croma[min(n - 1, k * paso)] < BN_CROMA]
                if color_ref is not None and len(bn) >= 6:
                    color_ref["bn"] = look_ref.estadisticas(bn)
        except Exception:
            color_ref = None
    return {"dur": round(dur, 3), "fps": round(fps, 3), "ancho": ancho, "alto": alto, "vertical": alto > ancho,
            "con_audio": con_audio, "planos": lista, "final": round(final_f / fps, 2), "franjas": recorte,
            "destellos": sorted(round(j / fps, 2) for j in sueltos), "detector": DETECTOR,
            "color_ref": color_ref}


def importar(ruta, nombre=None, log=print, seccion=None, destino=None):
    """Convierte el video en plantilla (musica + cortes + portada). Devuelve el info.json guardado. seccion="trailer":
    una plantilla del TRÁILER (se elige en Tráilers, no en Plantillas). destino: otra carpeta base (carpeta_fabrica()
    para una que trae el programa; ahi «origen» es solo el nombre del archivo, no la ruta de quien la preparo)."""
    import otro
    info = detectar(ruta, destino is None and otro.activo())
    if destino is None:                          # (24-dic) la sube la persona: se ve y se arma (escondida), y se sabe de qué va
        info["subida"] = time.strftime("%Y-%m-%d")
        if otro.activo():
            info["tema"] = otro.TIPO             # la IA la mira sin buscar novios (_prompt_plano2)
    if nombre is None and destino is None:       # (1.9.35) la que se sube toma el numero que sigue
        nombre = siguiente_referencia()
        if seccion not in ("trailer", "largo") and info.get("vertical", True):
            info["categoria"] = _categoria_elegida()
    nombre = _nombre_limpio(nombre or ruta)
    dest = os.path.join(destino or carpeta(), nombre)
    os.makedirs(dest, exist_ok=True)
    info.update({"nombre": nombre, "origen": os.path.basename(ruta) if destino else os.path.abspath(ruta)})
    if seccion:
        info["seccion"] = seccion
    if info["con_audio"]:
        musica = os.path.join(dest, "musica.m4a")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", ruta, "-vn", "-c:a", "copy", musica],
                           capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA)
        # (1.8.0, auditoria) un audio que no cabe en .m4a (Opus de un webm, PCM de un .mov) dejaba un archivo de 0 bytes
        # que SI existia: la plantilla quedaba muda. Ahora se convierte si ffmpeg fallo o el archivo salio vacio
        if r.returncode != 0 or not os.path.exists(musica) or os.path.getsize(musica) < 1000:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", ruta, "-vn", "-c:a", "aac", "-b:a", "256k", musica],
                           capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA)
        if not os.path.exists(musica) or os.path.getsize(musica) < 1000:
            log("Aviso: no se pudo sacar la música de %s: la plantilla queda sin su canción." % os.path.basename(ruta))
        else:
            try:                                     # (2-dic) hasta donde suena de verdad (TikTok: ~1 min)
                info["musica_hasta"], info["musica_hasta_de"] = fin_de_musica(musica), os.path.getsize(musica)
                if musica_cortada(info):
                    h = float(info["musica_hasta"])
                    log("Aviso: la música de esta plantilla deja de sonar en %d:%02d de %d:%02d (un video bajado de "
                        "TikTok trae solo ~1 min de la canción): al armar, lo que falta lo llevan canciones del "
                        "programa, con los cortes a su ritmo." % (h // 60, h % 60, info["dur"] // 60, info["dur"] % 60))
            except Exception:
                pass
    else:                                            # (24-dic)
        log("Aviso: ese video no trae sonido: el que se arme con él saldrá sin música.")
    # portada: el medio del plano mas largo
    largo = max(info["planos"], key=lambda p: p["dur"]) if info["planos"] else {"ini": 0, "dur": 0}
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % (largo["ini"] + largo["dur"] / 2), "-i", ruta,
                    "-frames:v", "1", "-vf", "scale=-2:640", os.path.join(dest, "portada.jpg")],
                   capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
    try:
        shutil.copy2(ruta, os.path.join(dest, "referencia" + os.path.splitext(ruta)[1].lower()))
    except OSError:
        pass
    with open(os.path.join(dest, "info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    log("Plantilla «%s»: %.1f s, %d planos (%s)%s." % (
        nombre, info["dur"], len(info["planos"]),
        ", ".join("%d %s" % (sum(1 for p in info["planos"] if p["entra"] == e), e)
                  for e in ("corte", "destello", "fundido", "negro") if any(p["entra"] == e for p in info["planos"])),
        "; final con logo de %.1f s" % info["final"] if info["final"] else ""))
    return info


# (2-dic, la persona: «la música se cortó y ya no hay música»; MEDIDO en su HORIZONTAL 3, bajada de TikTok con
# ssstik.io: la referencia suena de 0 a 61 s y luego 153 s de SILENCIO DIGITAL —TikTok solo deja ~1 min de la canción—
# y el video salió mudo desde el minuto) hasta dónde suena de verdad la música de la plantilla. armar_ref sigue desde
# ahí con canciones del programa (_musica_que_falta) y lleva los cortes de esa parte a su ritmo.
MUSICA_SILENCIO_DB = -45.0     # por debajo de esto (cada 0,1 s) ya no suena nada
MUSICA_CORTADA_S = 4.0         # una música que acaba antes que el video por más que esto está cortada


def fin_de_musica(ruta):
    """El segundo en que deja de sonar la música del archivo (lo de después, bajo MUSICA_SILENCIO_DB), o None."""
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                       capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA)
    a = np.frombuffer(r.stdout, np.float32)
    paso = 800                                               # 0,1 s a 8000 Hz
    n = len(a) // paso
    if n < 10:
        return None
    db = 20.0 * np.log10(np.sqrt((a[:n * paso].reshape(n, paso).astype(np.float64) ** 2).mean(1)) + 1e-9)
    suena = np.nonzero(db > MUSICA_SILENCIO_DB)[0]
    return round(float(suena[-1] + 1) * 0.1, 2) if len(suena) else 0.0


def musica_hasta(info, log=None):
    """Hasta dónde suena la música de la plantilla (s), o None si no tiene. Se mide una vez y queda en su info
    («musica_hasta», con el tamaño del archivo medido)."""
    musica = os.path.join(info.get("carpeta") or "", "musica.m4a")
    if not info.get("carpeta") or not os.path.exists(musica):
        return None
    clave = os.path.getsize(musica)
    if info.get("musica_hasta_de") == clave and info.get("musica_hasta") is not None:
        return float(info["musica_hasta"])
    try:
        hasta = fin_de_musica(musica)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo medir hasta dónde suena la música de «%s» (%s)." % (info.get("nombre") or "", ex))
        return None
    if hasta is None:
        return None
    info["musica_hasta"], info["musica_hasta_de"] = hasta, clave
    try:
        _guardar_info(info)
    except Exception:
        pass
    return hasta


def musica_cortada(info):
    """¿La música de la plantilla acaba antes que su video (más de MUSICA_CORTADA_S)?"""
    h = info.get("musica_hasta")
    return h is not None and float(h) < float(info.get("dur") or 0.0) - MUSICA_CORTADA_S


# (2-dic, la persona: «¿puedes buscar la canción completa en mejor calidad?» —la de su Plantilla 3 es «Die With A Smile»,
# cortada por TikTok a los 61 s—) la canción con derechos NO se baja de ningún lado: si la persona deja su copia (comprada
# o suya) en la carpeta de la plantilla, cualquier archivo de audio que no sea musica.m4a, el programa la alinea con lo que
# suena en la referencia y la usa ENTERA en su lugar (armar_ref._musica_que_falta). Nunca va al repositorio.
AUDIO_EXT = (".mp3", ".m4a", ".wav", ".flac", ".aac", ".ogg", ".opus", ".wma")
ALINEAR_HZ = 50                 # envolvente del sonido cada 20 ms
ALINEAR_MIN = 0.7               # parecido desde el que es la misma grabación (MEDIDO: la misma 0,999; otra canción 0,48)


ALARGADA = "_alargada.wav"        # (2-dic) la de la plantilla alargada con ella misma (alargar_cancion)


def cancion_completa(info, log=None):
    """El archivo de audio que la persona dejó en la carpeta de la plantilla (no musica.m4a ni la referencia) o, si no
    dejó ninguno y su música viene cortada, la misma canción ALARGADA con ella misma hasta el final (2-dic, la persona:
    «corrígelo para siempre… no pongas otra canción: si la plantilla tiene esa canción, la rellenas con esa canción»).
    Se hace una vez y queda en la carpeta (ALARGADA); la de la persona siempre manda. None si no hay."""
    c = info.get("carpeta") or ""
    try:
        archivos = sorted(os.listdir(c))
    except OSError:
        return None
    for f in archivos:
        n = f.lower()
        if n.endswith(AUDIO_EXT) and n != "musica.m4a" and not n.startswith("referencia.") and n != ALARGADA:
            return os.path.join(c, f)
    if not musica_cortada(info):
        return None
    hasta, dur = float(info.get("musica_hasta") or 0.0), float(info.get("dur") or 0.0)
    musica, salida = os.path.join(c, "musica.m4a"), os.path.join(c, ALARGADA)
    try:
        if os.path.isfile(salida) and os.path.getmtime(salida) >= os.path.getmtime(musica) \
                and info.get("alargada_de") == [os.path.getsize(musica), round(dur, 2)]:
            return salida
        import alargar_cancion
        if alargar_cancion.alargar(musica, hasta, dur, salida, log or (lambda *_: None)):
            info["alargada_de"] = [os.path.getsize(musica), round(dur, 2)]
            info.pop("cancion_alineada", None)       # la alineación de antes era de otro archivo
            try:
                _guardar_info(info)
            except Exception:
                pass
            return salida
    except Exception as ex:
        if log:
            log("Aviso: no se pudo alargar la música de la plantilla «%s» (%s)." % (info.get("nombre"), ex))
    return None


def _envolvente_audio(ruta, ini=0.0, dur=None):
    """log-RMS normalizado cada 1/ALINEAR_HZ s (numpy) de [ini, ini + dur], o None."""
    import numpy as np
    sr = 8000
    cmd = ["ffmpeg", "-v", "error", "-ss", "%.3f" % max(0.0, ini)] + (["-t", "%.3f" % dur] if dur else []) + \
          ["-i", ruta, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    a = np.frombuffer(subprocess.run(cmd, capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA).stdout,
                      np.float32)
    paso = sr // ALINEAR_HZ
    n = len(a) // paso
    if n < ALINEAR_HZ * 4:
        return None
    e = np.log(np.sqrt((a[:n * paso].reshape(n, paso).astype(np.float64) ** 2).mean(1)) + 1e-6)
    return (e - e.mean()) / (e.std() + 1e-9)


def alinear_cancion(info, cancion, log=None):
    """{"ini": segundo de la canción que suena en el 0 de la plantilla, "parecido"} o None si no es la misma grabación.
    Se compara la envolvente de lo que suena en la referencia (musica.m4a, hasta musica_hasta) con la canción entera.
    Queda en su info («cancion_alineada», con el archivo y su tamaño)."""
    import numpy as np
    clave = [os.path.basename(cancion), os.path.getsize(cancion)]
    guardado = info.get("cancion_alineada") or {}
    if guardado.get("de") == clave:
        return guardado if guardado.get("ini") is not None else None
    musica = os.path.join(info.get("carpeta") or "", "musica.m4a")
    hasta = musica_hasta(info) or float(info.get("dur") or 0.0)
    res = {"de": clave, "ini": None, "parecido": 0.0}
    try:
        a = _envolvente_audio(musica, 0.0, max(8.0, min(hasta, 90.0)))
        b = _envolvente_audio(cancion)
        if a is not None and b is not None and len(b) > len(a):
            n = len(a)
            acum, acum2 = np.concatenate([[0.0], np.cumsum(b)]), np.concatenate([[0.0], np.cumsum(b * b)])
            suma, suma2 = acum[n:] - acum[:-n], acum2[n:] - acum2[:-n]
            var = np.maximum(suma2 / n - (suma / n) ** 2, 1e-9)
            corr = (np.correlate(b, a, mode="valid") / n - (suma / n) * a.mean()) / (np.sqrt(var) * (a.std() + 1e-9))
            k = int(np.argmax(corr))
            res["parecido"] = round(float(corr[k]), 3)
            if corr[k] >= ALINEAR_MIN:
                res["ini"] = round(k / float(ALINEAR_HZ), 2)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo comparar «%s» con la música de la plantilla (%s)." % (os.path.basename(cancion), ex))
        return None
    info["cancion_alineada"] = res
    try:
        _guardar_info(info)
    except Exception:
        pass
    return res if res["ini"] is not None else None


LARGO_DESDE_S = 300.0          # (30-nov) una plantilla de mas de 5 min es de las de 15 a 30 min (seccion «largo»)
PASOS_PREPARAR = ("Cortes, fundidos y franjas de cine", "Cómo es cada plano (la IA)", "Textos que trae",
                  "Cámara lenta y speed ramp", "Huella de imagen de cada plano", "Lista para armar")


def _firma(ruta, dur=None):
    """(3-dic) 2 cuadros por segundo en 16x16 grises: sirve para saber si dos videos son el mismo (recodificado)."""
    import numpy as np
    args = ["ffmpeg", "-v", "quiet", "-i", ruta]
    if dur:
        args += ["-t", "%.2f" % min(float(dur), 90.0)]
    r = subprocess.run(args + ["-vf", "fps=2,scale=16:16,format=gray", "-f", "rawvideo", "-"], capture_output=True,
                       timeout=180, creationflags=rutas.SIN_VENTANA)
    a = np.frombuffer(r.stdout or b"", np.uint8)
    return a[:len(a) // 256 * 256].reshape(-1, 256).astype(np.float32)


def repetida(ruta, log=print):
    """(3-dic, la persona: «verifica que no estén plantillas repetidas») El nombre de la plantilla que ya es ESTE video
    (misma duración ±0.3 s y casi todos sus cuadros iguales, aunque se haya recodificado o tenga otro nombre), o None."""
    import numpy as np
    try:
        dur = _probe(ruta)[0]
    except Exception:
        return None
    firma = None
    for i in lista(todas=True):
        if abs(float(i.get("dur") or 0) - dur) > 0.3 or not i.get("carpeta"):
            continue
        if escondida(i):                         # (24-dic) igual a una de las que ya no salen: se sube de nuevo, a la vista
            continue
        try:
            ref = next((os.path.join(i["carpeta"], f) for f in os.listdir(i["carpeta"])
                        if f.lower().startswith("referencia.")), None)
            if not ref:
                continue
            if firma is None:
                firma = _firma(ruta, dur)
            otra = _firma(ref, dur)
            if not len(firma) or not len(otra):
                continue
            d = np.abs(firma[:, None, :] - otra[None, :, :]).mean(2)
            if (d.min(1) < 6).mean() > 0.8:
                log("Esa plantilla ya está: %s (mismo video)" % i.get("nombre"))
                return i.get("nombre")
        except Exception as ex:
            log("Comparar con %s: %s" % (i.get("nombre"), ex))
    return None


def preparar(ruta, seccion=None, avance=None, log=print, nombre=None):
    """(30-nov, la persona: «necesito mejor análisis cuando suba una plantilla y haga la animación de como preparando la
    plantilla y ya tenga lista el armado para empezar a armarlo en DaVinci») Al SUBIR una plantilla se hace todo lo que
    antes se dejaba para el armado (tipo de cada plano con la IA, textos, velocidades y huella de CLIP de cada plano):
    el armado empieza directo. avance(paso, texto): el paso de PASOS_PREPARAR que empieza. Devuelve el info.json."""
    def paso(i):
        if avance:
            try:
                avance(i, PASOS_PREPARAR[i])
            except Exception:
                pass
    paso(0)
    ya = repetida(ruta, log) if nombre is None else None
    if ya:                                       # (3-dic) no se duplica: queda la que ya estaba (y sale marcada)
        info = next((i for i in lista(todas=True) if i.get("nombre") == ya), None)
        if info:
            info = dict(info, repetida=True)
            paso(len(PASOS_PREPARAR) - 1)
            return info
    info = importar(ruta, nombre=nombre, log=log, seccion=seccion)
    info["carpeta"] = os.path.join(carpeta(), info["nombre"])
    if seccion in ("trailer", "largo"):
        # (30-nov, la persona: «las plantillas de tráilers son para armados de 1 a 3 minutos; crea otra sección de
        # plantillas de 15 a 30 minutos») la duración decide la sección, se suba donde se suba
        s = "largo" if float(info.get("dur") or 0.0) > LARGO_DESDE_S else "trailer"
        if s != info.get("seccion"):
            info["seccion"] = s
            _guardar_info(info)
    ref = [os.path.join(info["carpeta"], f) for f in os.listdir(info["carpeta"]) if f.lower().startswith("referencia.")]
    if not ref:
        paso(5)
        return info
    import edicion_ref
    for i, hacer in ((1, lambda: info.get("tipos") == TIPOS or tipos_de_plano(info, ref[0], log)),
                     (2, lambda: info.get("textos") == TEXTOS_V or textos_de_la_referencia(info, ref[0], log)),
                     # (1-dic, 1.9.29, «analiza los captions y las transiciones para replicarlas igual») cada linea
                     # de sus captions y el color de sus destellos (edicion_ref)
                     (2, lambda: info.get("captions_v") == edicion_ref.CAPTIONS_V
                      or edicion_ref.medir_captions(info, ref[0], log)),
                     (2, lambda: info.get("destellos_v") == edicion_ref.DESTELLOS_V
                      or edicion_ref.medir_destellos(info, ref[0], log)),
                     (2, lambda: info.get("fundidos_v") == edicion_ref.FUNDIDOS_V
                      or edicion_ref.medir_fundidos(info, ref[0], log)),
                     # (1.9.30, «replícalos tal cual») cada caption recortado de la referencia con su animación
                     (2, lambda: info.get("recorte_v") == edicion_ref.RECORTE_V
                      or edicion_ref.recortar_captions(info, ref[0], log)),
                     (3, lambda: info.get("vel") == VEL_V or velocidades(info, ref[0], log)),
                     (4, lambda: info.get("clip") == CLIP_V or huellas_clip(info, ref[0], log)),
                     # (1-dic) lo que se ve en cada plano con las IAs chicas (sin Gemma) y la estructura
                     (1, lambda: info.get("chico") == CHICO_V or describir_chico(info, ref[0], log))):
        paso(i)
        try:
            hacer()
        except Exception as ex:                      # un paso que falla no tira la plantilla: el armado lo reintenta
            log("Aviso: plantilla «%s», paso «%s»: %s" % (info["nombre"], PASOS_PREPARAR[i], ex))
        _guardar_info(info)
    paso(5)
    log("Plantilla «%s» lista para armar: %d planos, tipos %s, huellas de imagen %s, velocidades %s, textos %s." % (
        info["nombre"], len(info.get("planos") or []), "sí" if info.get("tipos") == TIPOS else "no",
        "sí" if info.get("clip") == CLIP_V else "no", "sí" if info.get("vel") == VEL_V else "no",
        "sí" if info.get("textos") == TEXTOS_V else "no"))
    return info


TIPOS = 3                      # versión de lo que se apunta de cada plano de la referencia (tipos_de_plano)
IA_SIN_RESPUESTA = 3           # planos seguidos sin respuesta de la IA para dejar de preguntarle en esa lectura
ETIQUETAS_GENTE = ("novia", "novio", "festejada", "familia", "grupo", "niños", "sacerdote", "risas", "lagrimas", "beso",
                   "baile", "primer_baile", "cortejo", "votos", "brindis", "maquillaje", "peinado")
CARA_CERCA = 0.16              # alto de la cara (parte del cuadro) desde el que el plano es «cerca»
CARA_MEDIO = 0.07              # y desde el que es «medio»; más chica: «abierto»
FORMATO_PLANO = {"type": "object", "properties": {"shot": {"type": "string", "enum": ["detail", "close", "medium",
                                                                                     "wide", "aerial"]}},
                 "required": ["shot"]}
PROMPT_PLANO = ('This is a frame from a wedding video. What kind of shot is it? "detail": a close view of hands, rings, '
                'a bouquet, shoes, a dress or an object, no full person; "close": a face or head and shoulders fills the '
                'frame; "medium": a person from the waist up; "wide": full bodies, a group or the place; "aerial": from a '
                'drone. Answer JSON: {"shot": "detail" | "close" | "medium" | "wide" | "aerial"}')
PLANO_DE = {"detail": "detalle", "close": "cerca", "medium": "medio", "wide": "abierto", "aerial": "abierto"}


# (24-dic) la misma pregunta para una referencia de cualquier tema: sin novios ni momentos de una fiesta
ETIQUETAS_TODO = ("exterior", "dron", "grupo", "niños", "detalle", "risas", "comida", "baile")
PROMPT_PLANO_TODO = (
    "Eres editor de video. Las imágenes son cuadros de UN mismo plano de un video ya editado, de cualquier tema (deporte, viaje, "
    "moda, comida, un negocio, música, naturaleza...). Responde SOLO un JSON con estas claves:\n"
    '"plano": "detalle" = un objeto, una mano, un pie o una parte de algo, de cerca, sin una persona entera; "cerca" = una cara o '
    'cabeza y hombros (también de un animal) llena la imagen; "medio" = una o dos personas de la cintura para arriba, o un objeto '
    'grande que llena el cuadro; "abierto" = cuerpos enteros, un grupo, un vehículo con su entorno, un edificio o el lugar; "aereo" '
    "= desde un dron, muy alto.\n"
    '"momento": escribe siempre "OTRO".\n'
    '"personas": cuántas PERSONAS se ven de verdad en la imagen: 0, 1, 2 o 3 (3 = tres o más).\n'
    '"escena": qué se ve y qué pasa, en 8 palabras o menos, en español.\n'
    '"etiquetas": las palabras de esta lista que SE VEAN: %s.' % ", ".join(ETIQUETAS_TODO))


def _de_todo(info):
    """¿La referencia se subió para un «Otro» (deporte, viaje, un negocio)? (importar)"""
    import otro
    return otro.es((info or {}).get("tema"))


def _prompt_plano2(de_todo=False):
    import vision_ia
    if de_todo:
        return PROMPT_PLANO_TODO
    return ("Eres editor de videos de bodas, quinceañeras y bautizos. Las imágenes son cuadros de UN mismo plano de un "
            "video ya editado. Responde SOLO un JSON con estas claves:\n"
            '"plano": "detalle" = manos, anillos, ramo, zapatos, vestido colgado u otro objeto de cerca, sin una persona '
            'entera; "cerca" = una cara o cabeza y hombros llena la imagen; "medio" = una o dos personas de la cintura '
            'para arriba; "abierto" = cuerpos enteros, un grupo o el lugar; "aereo" = desde un dron, muy alto.\n'
            '"momento": "PREPARATIVOS" (maquillaje, peinado, vestido, traje, detalles antes de salir), "IGLESIA" '
            '(ceremonia, altar, cortejo, salida), "FIESTA" (salón, baile, mesas, pastel, brindis) u "OTRO" (retratos de '
            "la pareja o no se sabe).\n"
            '"personas": cuántas PERSONAS se ven de verdad en la imagen: 0, 1, 2 o 3 (3 = tres o más). Decoración, '
            "flores, mesas puestas, velas, letreros con nombres o iniciales, sillas vacías y un salón vacío son 0.\n"
            '"escena": qué se ve, en 8 palabras o menos, en español.\n'
            '"etiquetas": las palabras de esta lista que SE VEAN: %s. "novia", "novio", "festejada", "familia", "grupo" '
            'y "niños" SOLO si esa persona se ve en la imagen (su nombre en un letrero no cuenta).'
            % ", ".join(vision_ia.ETIQUETAS))


def _formato_plano2():
    import vision_ia
    return {"type": "object", "properties": {
        "plano": {"type": "string", "enum": ["detalle", "cerca", "medio", "abierto", "aereo"]},
        "momento": {"type": "string", "enum": ["PREPARATIVOS", "IGLESIA", "FIESTA", "OTRO"]},
        "personas": {"type": "integer", "minimum": 0, "maximum": 3},
        "escena": {"type": "string"},
        "etiquetas": {"type": "array", "items": {"type": "string", "enum": list(vision_ia.ETIQUETAS)}}},
        "required": ["plano", "momento", "personas", "escena", "etiquetas"]}


def _mirar_plano(ruta, pl, de_todo=False):
    """(TIPOS 2) Lo que la IA ve en ese plano de la referencia (3 cuadros: al 25, 50 y 75 %), o None."""
    import vision_ia
    modelo = vision_ia.modelo()
    if not modelo:
        return None
    ini, dur = float(pl["ini"]), float(pl["dur"])
    tiempos = [ini + dur * 0.5] if dur < 0.7 else [ini + dur * f for f in (0.25, 0.5, 0.75)]
    imgs = []
    for f in vision_ia.cuadros(ruta, tiempos):
        try:
            imgs.append(f.result())
        except Exception:
            pass
    imgs = [x for x in imgs if x]
    if not imgs:
        return None
    cuerpo = {"model": modelo, "stream": False, "format": _formato_plano2(), "keep_alive": "10m",
              "options": {"temperature": 0, "num_predict": 160, "num_ctx": getattr(vision_ia, "NUM_CTX", 4096)},
              "messages": [{"role": "user", "content": _prompt_plano2(de_todo), "images": imgs}]}
    for intento in (0, 1):
        try:
            d = json.loads(vision_ia._pedir("/api/chat", cuerpo, timeout=240.0)["message"]["content"])
            return d if isinstance(d, dict) else None
        except (ValueError, KeyError, TypeError):
            cuerpo["options"] = dict(cuerpo["options"], seed=7, temperature=0.2)      # respuesta rota: otra semilla
        except Exception:
            return None
    return None


def tipos_de_plano(info, ruta, log=print):
    """(1.9.10, la persona: «las plantillas no se acoplan a los cortes y TOMAS»; visto: la referencia son detalles —
    manos, ramo, anillos— y salían planos abiertos) Apunta en cada plano qué tan cerca está: «cerca» / «medio» /
    «abierto» por el alto de la cara más grande (YuNet); sin caras, lo que diga la IA («detalle»...).
    (TIPOS 2, 26-nov, la persona: «el que analiza las plantillas, que lo analice bien cada detalle, que sea más
    inteligente») Ahora mira TRES cuadros de cada plano (25, 50 y 75 %; antes solo el del medio: un plano que empieza en
    un detalle y sube a la cara se leía a medias) y le pregunta SIEMPRE a la IA qué se ve, con las MISMAS etiquetas con
    que describe las tomas del evento (vision_ia.ETIQUETAS): pl["etiquetas"] (anillos, novia, baile...), pl["momento"]
    (MAQUILLAJE / IGLESIA / FIESTA / OTRO), pl["que"] (la escena en pocas palabras), pl["gente"] (caras a la vez: 0, 1,
    2, 3 = grupo) y pl["aerea"]. armar_ref.parecerse busca para cada hueco una toma del evento que muestre lo mismo."""
    try:
        import base64
        import io
        import caras
        import orientacion
        from PIL import Image
    except Exception:
        return 0
    try:
        import vision_ia
        momentos = dict(vision_ia.MOMENTO)
        validas = set(vision_ia.ETIQUETAS)
    except Exception:
        momentos, validas = {}, set()
    n = 0
    # (26-nov, VISTO leyendo la plantilla del tráiler con la gráfica llena —DaVinci reproduciendo y Retouch4me—: la IA no
    # contestó en NINGUNO de los 77 planos, tardó 53 min y la plantilla quedó marcada como leída, sin etiquetas, para
    # siempre) tres planos seguidos sin respuesta = la IA no está: no se le pregunta más y la lectura NO se da por buena
    try:
        hay_ia = bool(vision_ia.modelo())
    except Exception:
        hay_ia = False
    sin_respuesta = 0
    for pl in info.get("planos") or []:
        if TIPOS >= 2:
            ini, dur = float(pl["ini"]), float(pl["dur"])
            alto, gente = 0.0, 0
            for f in ((0.5,) if dur < 0.7 else (0.25, 0.5, 0.75)):
                img = orientacion._cuadro(ruta, ini + dur * f)
                if img is None:
                    continue
                try:
                    cs = [c for c in (caras.detectar(img, 0.03) if caras.disponible() else []) if c[5] >= 0.6]
                except Exception:
                    cs = []
                alto = max([alto] + [float(c[3]) / img.shape[0] for c in cs])
                gente = max(gente, len(cs))
            d = None
            if hay_ia and sin_respuesta < IA_SIN_RESPUESTA:
                try:
                    d = _mirar_plano(ruta, pl, _de_todo(info))
                except Exception:
                    d = None
                sin_respuesta = 0 if d else sin_respuesta + 1
            visto = str((d or {}).get("plano") or "")
            tipo = "cerca" if alto >= CARA_CERCA else "medio" if alto >= CARA_MEDIO else None
            if tipo is None:
                tipo = {"detalle": "detalle", "cerca": "cerca", "medio": "medio", "abierto": "abierto",
                        "aereo": "abierto"}.get(visto) or ("abierto" if alto > 0 else None)
            for k in ("plano", "etiquetas", "momento", "que", "gente", "aerea"):
                pl.pop(k, None)
            if tipo:
                pl["plano"] = tipo
                n += 1
            pl["gente"] = min(3, gente)
            if d:
                et = [e for e in (str(x).strip().lower().replace(" ", "_") for x in d.get("etiquetas") or [])
                      if e in validas]
                if visto == "aereo" and "dron" not in et and "dron" in validas:
                    et.append("dron")
                if visto == "detalle" and "detalle" not in et and "detalle" in validas:
                    et.append("detalle")
                # (TIPOS 3, VISTO armando la PLANTILLA 1, un reel de DECORACIÓN sin nadie: la IA ponía «novia» y «novio»
                # en 5 planos —el letrero con las iniciales— y el armado traía a la pareja) la IA cuenta las personas;
                # si dice 0 y tampoco hay ninguna cara, las etiquetas de gente se quitan
                try:
                    personas = max(0, min(3, int(d.get("personas"))))
                except (TypeError, ValueError):
                    personas = None
                if personas == 0 and gente == 0:
                    et = [e for e in et if e not in ETIQUETAS_GENTE]
                if personas is not None:
                    gente = max(gente, personas)
                    pl["gente"] = min(3, gente)
                pl["etiquetas"] = et
                pl["momento"] = momentos.get(str(d.get("momento") or "").strip().upper(), "OTRO")
                pl["que"] = str(d.get("escena") or "")[:80]
                if visto == "aereo":
                    pl["aerea"] = True
            continue
        img = orientacion._cuadro(ruta, float(pl["ini"]) + float(pl["dur"]) * 0.5)
        if img is None:
            continue
        try:
            alto = max([float(c[3]) / img.shape[0] for c in (caras.detectar(img, 0.03) if caras.disponible() else [])
                        if c[5] >= 0.6] or [0.0])
        except Exception:
            alto = 0.0
        tipo = "cerca" if alto >= CARA_CERCA else "medio" if alto >= CARA_MEDIO else None
        if tipo is None:
            try:
                import vision_ia
                modelo = vision_ia.modelo()
                if modelo:
                    buf = io.BytesIO()
                    Image.fromarray(img).save(buf, "JPEG", quality=88)
                    cuerpo = {"model": modelo, "stream": False, "format": FORMATO_PLANO, "keep_alive": "10m",
                              "options": {"temperature": 0, "num_predict": 30, "num_ctx": 4096},
                              "messages": [{"role": "user", "content": PROMPT_PLANO,
                                            "images": [base64.b64encode(buf.getvalue()).decode("ascii")]}]}
                    d = json.loads(vision_ia._pedir("/api/chat", cuerpo, timeout=180.0)["message"]["content"])
                    tipo = PLANO_DE.get(str(d.get("shot")))
            except Exception:
                tipo = None
            if tipo is None and alto > 0:
                tipo = "abierto"
        if tipo:
            pl["plano"] = tipo
            n += 1
    if TIPOS >= 2 and hay_ia and sin_respuesta >= IA_SIN_RESPUESTA and not any("etiquetas" in p for p in info["planos"]):
        info.pop("tipos", None)                      # se vuelve a intentar la próxima vez (al_dia)
        if log:
            log("Aviso: la IA no contestó al leer la plantilla «%s» (¿la gráfica llena?); se leerá de nuevo la "
                "próxima vez." % (info.get("nombre") or ""))
    else:
        info["tipos"] = TIPOS
    if log:
        log("Plantilla «%s»: planos %s." % (info.get("nombre") or "", " · ".join(
            "%d %s" % (sum(1 for p in info["planos"] if p.get("plano") == t), t)
            for t in ("detalle", "cerca", "medio", "abierto") if any(p.get("plano") == t for p in info["planos"])) or "sin medir"))
        vistos = sum(1 for p in info["planos"] if "etiquetas" in p)
        if vistos:
            from collections import Counter
            mas = Counter(e for p in info["planos"] for e in p.get("etiquetas") or []).most_common(6)
            log("Plantilla «%s»: la IA vio %d de %d planos (%s)." % (
                info.get("nombre") or "", vistos, len(info["planos"]), ", ".join("%s %d" % x for x in mas) or "sin etiquetas"))
    return n


CLIP_V = 1        # (30-nov) version de las huellas de CLIP de cada plano (info["clip"])


def huellas_clip(info, ruta, log=print):
    """(30-nov, la persona: «mejora el análisis de plantillas nuevas») La huella de CLIP de cada plano de la referencia
    (promedio de 3 cuadros, int8 en base64: pl["clip"]) y su belleza (pl["nota"], LAION): armar_ref.parecerse busca la
    toma del evento que SE VE parecida, no solo la que tiene las mismas etiquetas. Con el CLIP de CineCaptions
    (ia_tomas); sin el, nada. Devuelve cuantos planos leyo."""
    try:
        import base64
        import numpy as np
        import ia_tomas
        import orientacion
    except Exception:
        return 0
    if not ia_tomas.con_clip() or not ia_tomas._arrancar(log):
        return 0
    n = 0
    for pl in info.get("planos") or []:
        ini, dur = float(pl["ini"]), float(pl["dur"])
        imgs = [orientacion._cuadro(ruta, ini + dur * f) for f in ((0.5,) if dur < 0.7 else (0.25, 0.5, 0.75))]
        imgs = [i for i in imgs if i is not None]
        if not imgs:
            continue
        hs, notas = ia_tomas._clip(imgs)
        if hs is None:
            continue
        m = hs.mean(axis=0)
        m = m / max(1e-6, float(np.linalg.norm(m)))
        q = np.clip(np.round(m * 127.0 / max(1e-6, float(np.abs(m).max()))), -127, 127).astype(np.int8)
        pl["clip"] = base64.b64encode(q.tobytes()).decode("ascii")
        ns = [x for x in notas if x is not None]
        if ns:
            pl["nota"] = round(sum(ns) / len(ns), 2)
        n += 1
    if n:
        info["clip"] = CLIP_V
        if log:
            log("Plantilla «%s»: huella de imagen (CLIP) de %d planos." % (info.get("nombre") or "", n))
    return n


TEXTOS_V = 1                   # (30-nov) version de los textos leidos en la referencia (info["textos"])
PROMPT_TEXTO = (
    "Este cuadro es de un video de boda o quince años YA EDITADO. ¿Tiene un TÍTULO o TEXTO PUESTO EN LA EDICIÓN encima "
    "de la imagen (letras añadidas, por ejemplo los nombres de la pareja en letra elegante, una frase, una fecha)? NO "
    "cuentan los letreros, carteles, pizarras o letras que están FÍSICAMENTE en el lugar (un letrero «LOVE», «Encuentra "
    "tu mesa», un cartel de bienvenida). Responde SOLO un JSON: {\"titulo\": true o false, \"dice\": \"el texto tal "
    "cual\" o \"\"}.")
FORMATO_TEXTO = {"type": "object", "properties": {"titulo": {"type": "boolean"}, "dice": {"type": "string"}},
                 "required": ["titulo", "dice"]}


def textos_de_la_referencia(info, ruta, log=print):
    """(30-nov, la persona: «compara frame a frame hasta lograr exactamente igual»; VISTO: la referencia pone «Denis &
    Iris» en el plano 4 (7,7 s) y al final (planos 74-76); el armado lo ponia siempre al empezar) La IA lee en el cuadro
    del medio de cada plano si hay un texto PUESTO EN LA EDICION y que dice: pl["titulo"]. armar_ref pone el titulo
    en esos planos. Devuelve cuantos planos llevan texto (None si la IA no esta)."""
    import vision_ia
    modelo = vision_ia.modelo()
    if not modelo:
        return None
    n, sin = 0, 0
    for pl in info.get("planos") or []:
        pl.pop("titulo", None)
        if sin >= IA_SIN_RESPUESTA:
            return None
        imgs = []
        for f in vision_ia.cuadros(ruta, [float(pl["ini"]) + float(pl["dur"]) * 0.5]):
            try:
                imgs.append(f.result())
            except Exception:
                pass
        imgs = [x for x in imgs if x]
        if not imgs:
            continue
        cuerpo = {"model": modelo, "stream": False, "format": FORMATO_TEXTO, "keep_alive": "10m",
                  "options": {"temperature": 0, "num_predict": 60, "num_ctx": getattr(vision_ia, "NUM_CTX", 4096)},
                  "messages": [{"role": "user", "content": PROMPT_TEXTO, "images": imgs}]}
        try:
            d = json.loads(vision_ia._pedir("/api/chat", cuerpo, timeout=240.0)["message"]["content"])
            sin = 0
        except Exception:
            sin += 1
            continue
        dice = str((d or {}).get("dice") or "").strip()
        if (d or {}).get("titulo") is True and 2 <= len(dice) <= 60:
            pl["titulo"] = dice
            n += 1
    info["textos"] = TEXTOS_V
    if log:
        vistos = [p["titulo"] for p in info.get("planos") or [] if p.get("titulo")]
        log("Plantilla «%s»: texto de edición en %d planos%s." % (
            info.get("nombre") or "", n, (" («%s»)" % vistos[0]) if vistos else ""))
    return n


MOV_V = 1                      # (5-dic) version del movimiento de cámara medido en cada plano (info["mov"])
MOV_PARTE = (0.15, 0.85)       # se mide en el medio del plano (los bordes los mueven los fundidos y transiciones)


def movimientos(info, ruta, log=print):
    """(5-dic, la persona: «me interesa entregar reels bonitos… si es una plantilla que me gustó, tienes que analizarla
    y adaptarla para que el material entre ahí») Hacia dónde se mueve la CÁMARA en cada plano de la referencia: paneo a
    un lado, sube o baja, se acerca o se aleja, o quieta. Con la MISMA medida que el barrido del material
    (analizar_material._desplazamientos: correlación de fase a 10 c/s, 192x108 o 108x192 en vertical, px por cuadro), así
    se pueden comparar. pl["mov"] = [dx, dy, zoom] (zoom > 0: se acerca). Devuelve cuántos planos se movían."""
    import numpy as np
    import analizar_material as am
    vertical = bool(info.get("vertical", True))
    W, H = (108, 192) if vertical else (192, 108)
    m_fr = re.match(r"crop=(\d+):(\d+):(\d+):(\d+)", str(info.get("franjas") or ""))
    filtro = "crop=iw:ih*%s/%s:0:ih*%s/%s," % (m_fr.group(2), info.get("alto") or 1080, m_fr.group(4),
                                             info.get("alto") or 1080) if m_fr else ""
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-threads", "4", "-i", ruta, "-vf",
                            filtro + "fps=%d,scale=%d:%d,format=gray" % (am.FPS_TEMBLOR, W, H), "-f", "rawvideo", "-"],
                           capture_output=True, timeout=900, creationflags=rutas.SIN_VENTANA)
        v = np.frombuffer(r.stdout, np.uint8)
        v = v[: (len(v) // (W * H)) * W * H].reshape(-1, H, W).astype(np.float32) / 255.0
    except Exception:
        return 0
    if len(v) < 4:
        return 0
    fps = float(am.FPS_TEMBLOR)
    mitad = W // 2
    n = 0
    for pl in info.get("planos") or []:
        pl.pop("mov", None)
        dur = float(pl["dur"])
        a = int((float(pl["ini"]) + MOV_PARTE[0] * dur) * fps)
        b = int((float(pl["ini"]) + MOV_PARTE[1] * dur) * fps)
        if b - a < 3 or pl.get("entra") == "negro" and dur < 0.6:
            continue
        g = v[a:b]
        d = am._desplazamientos(None, g)
        if not len(d):
            continue
        # el zoom: las dos mitades se van hacia afuera (se acerca) o hacia adentro (se aleja)
        izq = am._desplazamientos(None, g[:, :, :mitad])
        der = am._desplazamientos(None, g[:, :, mitad:])
        zoom = float(np.median(der[:, 0]) - np.median(izq[:, 0])) / 2.0 if len(izq) and len(der) else 0.0
        dx, dy = float(np.median(d[:, 0])), float(np.median(d[:, 1]))
        pl["mov"] = [round(dx, 2), round(dy, 2), round(zoom, 2)]
        n += (dx * dx + dy * dy) ** 0.5 >= MOV_QUIETA or abs(zoom) >= MOV_QUIETA
    info["mov"] = MOV_V
    if log:
        log("Plantilla «%s»: movimiento de cámara medido en la referencia (%d de %d planos se mueven)." % (
            info.get("nombre") or "", n, len(info.get("planos") or [])))
    return n


MOV_QUIETA = 0.35              # px por cuadro: menos es cámara quieta (el pulso de la mano no cuenta)


VEL_V = 1                      # (30-nov) version de la velocidad medida de cada plano (info["vel"])
RAMPA_CAIDA = 2.8              # el movimiento cae esto o mas a mitad del plano: speed ramp (normal -> camara lenta)
RAMPA_MOV_MIN = 1.5            # y antes se movia al menos esto (diferencia media entre cuadros, 0-255)
RAMPA_BORDE_S = 0.25           # sin contar lo pegado a los cortes (los fundidos tambien cambian el movimiento)


def velocidades(info, ruta, log=print):
    """(30-nov, la persona: «tiene speed ramp en algunas tomas y cámara lenta... mira tal cual como se hace»; «mejora el
    análisis de videos de referencia, más crítico, más profesional») Donde la referencia hace SPEED RAMP: el movimiento
    entre cuadros cae de golpe a mitad del plano (normal -> lento). MEDIDO en «denis y iris»: 3, 9, 20, 28, 51, 62, 73
    caen de 3-11 a 0,6-3,5. Apunta pl["rampa"] = parte del plano en que empieza lo lento. Devuelve cuantos."""
    import numpy as np
    m_fr = re.match(r"crop=(\d+):(\d+):(\d+):(\d+)", str(info.get("franjas") or ""))
    filtro = "crop=iw:ih*%s/%s:0:ih*%s/%s," % (m_fr.group(2), info.get("alto") or 1080, m_fr.group(4),
                                             info.get("alto") or 1080) if m_fr else ""
    W, H = 96, 54
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-vf", filtro + "scale=%d:%d,format=gray" % (W, H),
                            "-f", "rawvideo", "-"], capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA)
        v = np.frombuffer(r.stdout, np.uint8)
        v = v[: (len(v) // (W * H)) * W * H].reshape(-1, H, W).astype(np.float32)
    except Exception:
        return 0
    if len(v) < 10:
        return 0
    fps = len(v) / max(0.1, float(info.get("dur") or len(v) / 30.0))
    dif = np.abs(np.diff(v, axis=0)).mean(axis=(1, 2))
    n = 0
    for pl in info.get("planos") or []:
        pl.pop("rampa", None)
        a = int((float(pl["ini"]) + RAMPA_BORDE_S) * fps)
        b = int((float(pl["ini"]) + float(pl["dur"]) - RAMPA_BORDE_S) * fps)
        d = dif[a:b]
        if len(d) < 12 or pl.get("entra") == "negro":
            continue
        # el corte en dos que mas separa «se movia» de «casi quieto»
        mejor = None
        for j in range(len(d) // 4, 3 * len(d) // 4):
            antes, despues = float(np.median(d[:j])), float(np.median(d[j:]))
            if antes >= RAMPA_MOV_MIN and antes / max(0.05, despues) >= RAMPA_CAIDA:
                caida = antes / max(0.05, despues)
                if mejor is None or caida > mejor[0]:
                    mejor = (caida, j)
        if mejor:
            pl["rampa"] = round((RAMPA_BORDE_S + mejor[1] / fps) / float(pl["dur"]), 2)
            n += 1
    info["vel"] = VEL_V
    if log:
        log("Plantilla «%s»: %d speed ramps (normal -> cámara lenta) medidos en la referencia." % (info.get("nombre") or "", n))
    return n


def clip_de(pl):
    """La huella de CLIP de un plano (vector de largo 1) o None."""
    if not pl.get("clip"):
        return None
    try:
        import base64
        import numpy as np
        v = np.frombuffer(base64.b64decode(pl["clip"]), np.int8).astype(np.float32)
        return v / max(1e-6, float(np.linalg.norm(v)))
    except Exception:
        return None


def _al_dia_fabrica(nombre):
    """(1-dic, la persona: «que a la hora de armar no analice 2 veces») Donde queda lo leído de una plantilla de FÁBRICA
    cuando su carpeta es de solo lectura (instalado en Archivos de programa): antes no se guardaba y se volvía a leer
    en CADA armado. lista() lo usa en lugar del info.json de fábrica."""
    return os.path.join(rutas.DATOS, "plantillas_ref_fabrica", nombre, "info.json")


def _guardar_info(info):
    datos = {k: v for k, v in info.items() if k not in ("carpeta", "fabrica")}
    # (2-dic, «mejora la rapidez del armado»; MEDIDO: tras CADA actualización la PLANTILLA 2 se releía 5 min durante el
    # render) instalado, la carpeta de fábrica SÍ se puede escribir (está en AppData\Local\Programs) y lo leído quedaba
    # ahí: la siguiente versión la pisaba con la vieja. Instalado, lo de fábrica va siempre aparte, en DATOS.
    if not (info.get("fabrica") and getattr(sys, "frozen", False)):
        try:
            with open(os.path.join(info["carpeta"], "info.json"), "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=1)
            return
        except OSError:
            pass
    try:                                             # la de fábrica en una carpeta de solo lectura: aparte, en DATOS
        ruta = _al_dia_fabrica(info.get("nombre") or os.path.basename(info["carpeta"]))
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


# ------------------------------------------------------------------------------- lo que se ve, con las IAs chicas
# (1-dic, la persona: «mejora el análisis de las plantillas: analiza las que ya tengo y detecta cómo están armadas, por
# ejemplo al principio es baile y luego fiesta; así con los metadatos sabes qué toma debería ir ahí») Gemma solo corre
# con la tarjeta libre (IAS CHICAS POR DEFECTO): de 22 plantillas, 15 no tenían NADA de lo que se ve en sus planos (la
# PLANTILLA XV 1, 0 de 25) y el armado repartía maquillaje -> iglesia -> fiesta solo por la POSICIÓN del plano. Ahora
# cada plano sin descripción la saca de CLIP (momento por texto, momentos clave, gente) y Florence-2 (qué se ve), en
# el mismo motor que las tomas del evento; y de ahí la ESTRUCTURA de la plantilla (estructura()), que armar_ref usa.
CHICO_V = 1
CLAVE_A_ETIQUETA = {"vals": "baile", "primer baile": "primer_baile", "beso": "beso", "anillos": "anillos",
                    "pastel": "pastel", "brindis": "brindis", "llanto": "lagrimas", "bendicion": "sacerdote"}
FLORENCE_A_ETIQUETA = {"pastel": "pastel", "anillos": "anillos", "zapatos": "zapatos", "vestido": "vestido",
                       "sacerdote": "sacerdote", "iglesia": "altar", "maquillaje": "maquillaje", "peinado": "peinado",
                       "beso": "beso", "brindis": "brindis", "baile": "baile", "mesas": "mesa", "grupo": "grupo",
                       "niños": "niños", "festejada": "festejada", "novia": "novia", "aérea": "dron",
                       "jardín": "exterior"}
MOMENTO_SEGURO = 0.5            # CLIP: desde esta probabilidad el plano es de ese momento; si no, «OTRO»


def _chico_disponible():
    try:
        import ia_tomas
        return ia_tomas.con_clip() and not ia_tomas.CLIP_CPU and os.environ.get("TRAILER_IA_TOMAS") != "0"
    except Exception:
        return False


def describir_chico(info, ruta, log=print):
    """Lo que se ve en cada plano que la IA grande no describió: pl["momento"], pl["etiquetas"] (las de vision_ia),
    pl["clave"] (momentos clave de CLIP), pl["que"] (en español) y pl["que_en"] (Florence-2), pl["visto_por"] =
    «chico». Lo que ya vio Gemma no se toca. Al final, la estructura. Devuelve cuántos planos describió."""
    import numpy as np
    import ia_tomas
    import orientacion
    planos = info.get("planos") or []
    if not _chico_disponible():
        return 0
    faltan = [pl for pl in planos if not pl.get("momento") or pl.get("visto_por") == "chico"]
    tipo, de_todo = categoria(info), _de_todo(info)
    n = 0
    if faltan:
        cuadros, de_plano = [], []
        for k, pl in enumerate(faltan):
            ini, dur = float(pl["ini"]), float(pl["dur"])
            for f in ((0.5,) if dur < 0.7 else (0.25, 0.5, 0.75)):
                img = orientacion._cuadro(ruta, ini + dur * f)
                if img is not None:
                    cuadros.append(img)
                    de_plano.append(k)
        if not cuadros:
            return 0
        medios = {}
        for j, k in enumerate(de_plano):
            medios.setdefault(k, []).append(j)
        medio = {k: js[len(js) // 2] for k, js in medios.items()}
        frases = {}
        ia_tomas.usar()
        try:
            if not ia_tomas._arrancar(log):
                return 0
            hs, _notas = ia_tomas._clip(cuadros)
            txt, mom = ia_tomas._textos()
            gente = ia_tomas.gente_de(hs)
            try:                                     # el cuadro del medio de cada plano, a Florence-2
                import florence
                if florence.disponible():
                    import io
                    import base64
                    from PIL import Image
                    orden = sorted(medio)
                    for a in range(0, len(orden), florence.LOTE):
                        imgs = []
                        for k in orden[a:a + florence.LOTE]:
                            im = Image.fromarray(cuadros[medio[k]])
                            im.thumbnail((florence.LADO, florence.LADO))
                            b = io.BytesIO()
                            im.save(b, "JPEG", quality=90)
                            imgs.append(base64.b64encode(b.getvalue()).decode("ascii"))
                        r = ia_tomas._pedir({"florence": imgs}) or {}
                        for k, t in zip(orden[a:a + florence.LOTE], r.get("textos") or []):
                            frases[k] = " ".join(str(t or "").split())
            except Exception:
                pass
        finally:
            ia_tomas.soltar()
        if hs is None or txt is None:
            return 0
        pm, pf = ia_tomas._suave(hs @ mom.T), ia_tomas._suave(hs @ txt.T)
        for k, pl in enumerate(faltan):
            js = medios.get(k) or []
            if not js:
                continue
            p = pm[js].mean(axis=0)
            m = int(np.argmax(p))
            claves = []
            for j in js:
                c = int(np.argmax(pf[j]))
                if ia_tomas.FRASES[c][0] and pf[j, c] >= ia_tomas.CLAVE_MIN and ia_tomas.FRASES[c][0] not in claves:
                    claves.append(ia_tomas.FRASES[c][0])
            g = float(np.mean(gente[js])) if gente is not None else None
            et = [CLAVE_A_ETIQUETA[c] for c in claves if c in CLAVE_A_ETIQUETA]
            es = []
            if k in frases:
                try:
                    import florence
                    es = florence.etiquetas(frases[k], tipo)
                except Exception:
                    es = []
            et += [FLORENCE_A_ETIQUETA[e] for e in es if e in FLORENCE_A_ETIQUETA]
            if g is not None and g < 0.3 and not pl.get("gente"):
                et.append("detalle")
            pl["momento"] = ia_tomas.MOMENTOS[m][0] if float(p[m]) >= MOMENTO_SEGURO and not de_todo else "OTRO"
            pl["etiquetas"] = [e for e in dict.fromkeys(et) if not de_todo or e in ETIQUETAS_TODO]
            pl["clave"] = [] if de_todo else claves  # (24-dic) en un partido no hay vals ni pastel
            pl["que"] = "" if de_todo else ", ".join(es[:4])
            if k in frases:
                pl["que_en"] = frases[k][:200]
            if g is not None:
                pl["gente_clip"] = round(g, 2)
            pl["visto_por"] = "chico"
            n += 1
    info["estructura"] = estructura(info)
    info["chico"] = CHICO_V
    if log:
        log("Plantilla «%s»: %d planos descritos con las IAs chicas; estructura: %s." % (
            info.get("nombre") or "", n, resumen_estructura(info) or "sin saber"))
    return n


def estructura(info):
    """Cómo está armada la plantilla: [{"desde", "hasta", "momento", "que"}] (segundos). El momento de cada plano se
    suaviza con sus vecinos (5 planos, por duración; «OTRO» no vota) y los planos seguidos del mismo momento forman un
    tramo; «que» = los momentos clave y etiquetas que más se ven en él (baile, pastel, anillos...). Cada plano queda con
    pl["momento_tramo"]. [] si casi nada está descrito."""
    planos = info.get("planos") or []
    vistos = [p for p in planos if p.get("momento") in ("MAQUILLAJE", "IGLESIA", "FIESTA")]
    if not planos or len(vistos) < max(2, 0.5 * len(planos)):
        for p in planos:
            p.pop("momento_tramo", None)
        return []
    suav = []
    for i in range(len(planos)):
        votos = {}
        for j in range(max(0, i - 2), min(len(planos), i + 3)):
            m = planos[j].get("momento")
            if m in ("MAQUILLAJE", "IGLESIA", "FIESTA"):
                votos[m] = votos.get(m, 0.0) + float(planos[j].get("dur") or 0) * (1.5 if j == i else 1.0)
        suav.append(max(votos, key=votos.get) if votos else None)
    for i in range(len(suav)):                       # los que nadie votó: el de antes (o el de después)
        if suav[i] is None:
            suav[i] = next((suav[j] for j in range(i - 1, -1, -1) if suav[j]), None) or \
                next((suav[j] for j in range(i + 1, len(suav)) if suav[j]), "FIESTA")
    tramos = []
    for p, m in zip(planos, suav):
        p["momento_tramo"] = m
        if tramos and tramos[-1]["momento"] == m:
            tramos[-1]["hasta"] = float(p["fin"])
            tramos[-1]["_p"].append(p)
        else:
            tramos.append({"desde": float(p["ini"]), "hasta": float(p["fin"]), "momento": m, "_p": [p]})
    for t in tramos:
        cuenta = {}
        for p in t.pop("_p"):
            for e in list(p.get("clave") or []) + list(p.get("etiquetas") or []):
                if e not in ("grupo", "exterior", "festejada", "novia", "novio", "niños", "familia"):
                    cuenta[e] = cuenta.get(e, 0) + 1
        t["que"] = [e for e, _ in sorted(cuenta.items(), key=lambda x: -x[1])[:3]]
        t["desde"], t["hasta"] = round(t["desde"], 2), round(t["hasta"], 2)
    return tramos


def resumen_estructura(info):
    """«0-8 s maquillaje (peinado) > 8-29 s fiesta (baile, pastel)»."""
    return " > ".join("%d-%d s %s%s" % (t["desde"], t["hasta"], t["momento"].lower(),
                                        " (%s)" % ", ".join(t["que"]) if t.get("que") else "")
                      for t in info.get("estructura") or [])


def _con_chico(info, log=print):
    """(1-dic) Lo que se ve en cada plano y la estructura, si faltan (una vez; queda guardado)."""
    if info.get("chico") == CHICO_V or not info.get("carpeta") or not _chico_disponible():
        return info
    try:
        ref = [os.path.join(info["carpeta"], f) for f in os.listdir(info["carpeta"]) if f.lower().startswith("referencia.")]
        if ref:
            describir_chico(info, ref[0], log)
            _guardar_info(info)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo ver qué muestra cada plano de la plantilla «%s» (%s)." % (info.get("nombre") or "", ex))
    return info


def _con_clip(info, log):
    """(30-nov) Las huellas de CLIP y la velocidad de cada plano, si faltan (una vez; quedan en el info.json)."""
    if (info.get("clip") == CLIP_V and info.get("vel") == VEL_V and info.get("textos") == TEXTOS_V
            and info.get("mov") == MOV_V) or not info.get("carpeta"):
        return info
    try:
        ref = [os.path.join(info["carpeta"], f) for f in os.listdir(info["carpeta"]) if f.lower().startswith("referencia.")]
        cambio = False
        if ref and info.get("textos") != TEXTOS_V and textos_de_la_referencia(info, ref[0], log) is not None:
            cambio = True
        if ref and info.get("vel") != VEL_V:
            velocidades(info, ref[0], log)
            cambio = True
        if ref and info.get("mov") != MOV_V:                     # (5-dic) hacia dónde se mueve la cámara
            movimientos(info, ref[0], log)
            cambio = True
        if ref and info.get("clip") != CLIP_V and huellas_clip(info, ref[0], log):
            cambio = True
        if cambio:
            _guardar_info(info)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo sacar la huella de imagen de la plantilla «%s» (%s)." % (info.get("nombre") or "", ex))
    return info


def esta_al_dia(info):
    """(1.9.33) ¿La plantilla ya esta leida con los detectores de hoy? (si si, al_dia no hace nada: es instantaneo)."""
    if not info.get("carpeta") or info.get("automatico"):   # (7-dic) automaticas.py: sin referencia que releer
        return True
    if info.get("detector") != DETECTOR or info.get("tipos") != TIPOS:
        return False
    if info.get("clip") != CLIP_V or info.get("vel") != VEL_V or info.get("textos") != TEXTOS_V:
        return False
    if info.get("chico") != CHICO_V and _chico_disponible():
        return False
    if info.get("gris_v") != GRIS_V:            # (1.9.39) la marca de los fundidos por gris (pasada ligera)
        return False
    try:
        import edicion_ref
        return (info.get("captions_v") == edicion_ref.CAPTIONS_V and info.get("destellos_v") == edicion_ref.DESTELLOS_V
                and info.get("fundidos_v") == edicion_ref.FUNDIDOS_V and info.get("recorte_v") == edicion_ref.RECORTE_V)
    except Exception:
        return True


GRIS_V = 1                     # (1.9.39) version de la marca «gris» de los fundidos (transicion de desaturar del pack)


def marcar_grises(info, ref, log=print):
    """(1.9.39, la persona: «pule las plantillas actuales horizontales y verticales para que ya sepas cómo se hace el
    armado») Pasada LIGERA sobre lo ya medido (sin volver a detectar los planos): el color de cada cuadro de la
    referencia (12 por segundo, 32 x 56) y, en cada fundido sin luz, si pasa por gris (_gris: el color cae a menos de
    la mitad del de los dos lados). Asi el armado le pone la transicion de desaturar del pack. Devuelve cuantos marco."""
    import numpy as np
    fps_g = 12.0
    vertical = bool(info.get("vertical", True))
    w, h = (32, 56) if vertical else (56, 32)
    p = subprocess.run(["ffmpeg", "-v", "error", "-hwaccel", "auto", "-i", ref, "-vf", "fps=%g,scale=%d:%d" % (fps_g, w, h),
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=600,
                       creationflags=rutas.SIN_VENTANA)
    n = len(p.stdout) // (w * h * 3)
    if n < 4:
        return 0
    x = np.frombuffer(p.stdout[:n * w * h * 3], np.uint8).reshape(n, h * w, 3).astype(np.float32) / 255.0
    y = x @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    croma = np.sqrt(((x[..., 2] - y) * 0.5389) ** 2 + ((x[..., 0] - y) * 0.6350) ** 2).mean(axis=1)
    w2 = max(2, int(round(0.6 * fps_g)))
    marcados = 0
    for pl in info.get("planos") or []:
        pl.pop("gris", None)
        if pl.get("entra") != "fundido" or pl.get("luz"):
            continue
        f = int(round(float(pl.get("ini") or 0) * fps_g))
        if f <= w2 or f >= n - w2:
            continue
        antes = float(np.median(croma[max(0, f - 4 * w2):f - w2]))
        despues = float(np.median(croma[f + w2:f + 4 * w2 + 1]))
        lados = min(antes, despues)
        if lados >= 3 * BN_CROMA and float(croma[f - w2:f + w2 + 1].min()) <= 0.45 * lados:
            pl["gris"] = True
            marcados += 1
    info["gris_v"] = GRIS_V
    return marcados


def _con_grises(info, log=print):
    """La marca «gris» (marcar_grises) si la plantilla aun no la tiene; se guarda en su info.json."""
    if not info.get("carpeta") or info.get("gris_v") == GRIS_V:
        return info
    try:
        ref = [os.path.join(info["carpeta"], f) for f in os.listdir(info["carpeta"]) if f.lower().startswith("referencia.")]
        if not ref:
            return info
        n = marcar_grises(info, ref[0], log)
        _guardar_info(info)                          # (2-dic) instalado, la de fábrica aparte (no la pisa la versión nueva)
        if n:
            log("Plantilla «%s»: %d fundidos pasan por gris (van con la transición de desaturar del pack)."
                % (info.get("nombre") or "", n))
    except Exception as ex:
        log("Aviso: no se pudo revisar el color de los fundidos de «%s» (%s)" % (info.get("nombre") or "", ex))
    return info


def al_dia(info, log=print):
    """(1.9.10) La plantilla leída con un detector anterior (sin fundidos a negro, con destellos contados como cortes)
    se vuelve a leer de su «referencia» y se guarda; lo demás (nombre, sección, música, portada) no cambia. Devuelve
    el info de hoy (el mismo si ya lo estaba o si no se puede releer). (30-nov) Y con la huella de CLIP de cada plano."""
    if info.get("automatico"):                       # (7-dic) automaticas.py: no hay referencia que leer
        return info
    if (info.get("detector") == DETECTOR and info.get("tipos") == TIPOS) or not info.get("carpeta"):
        return _con_grises(_con_chico(_con_edicion(_con_clip(info, log), log), log), log)
    try:
        ref = [os.path.join(info["carpeta"], f) for f in os.listdir(info["carpeta"]) if f.lower().startswith("referencia.")]
        if not ref:
            return info
        if info.get("detector") == DETECTOR:
            nuevo = dict(info)
        else:
            nuevo = detectar(ref[0], _de_todo(info))
            # (1.9.30) lo medido POR PLANO se mide otra vez con los planos nuevos. (1-dic) «tipos», «clip», «chico» y
            # la estructura también: la PLANTILLA XV 1 quedó con «tipos» 3 y ninguno de sus 25 planos descrito
            viejo = {k: v for k, v in info.items() if k not in ("vel", "destellos_v", "fundidos_v", "textos", "tipos",
                                                                "clip", "chico", "estructura")}
            for k, v in viejo.items():
                if k not in nuevo:
                    nuevo[k] = v
        if nuevo.get("tipos") != TIPOS:
            tipos_de_plano(nuevo, ref[0], log)
        if nuevo.get("chico") != CHICO_V:
            try:
                describir_chico(nuevo, ref[0], log)
            except Exception:
                pass
        if nuevo.get("vel") != VEL_V:
            try:
                velocidades(nuevo, ref[0], log)
            except Exception:
                pass
        # (2-dic) por _guardar_info: instalado, la de fábrica va aparte en DATOS (la versión nueva no la pisa)
        _guardar_info(dict(nuevo, carpeta=info["carpeta"], fabrica=info.get("fabrica")))
        log("Plantilla «%s» leída de nuevo: %d planos (antes %d)." % (
            info.get("nombre") or "", len(nuevo["planos"]), len(info.get("planos") or [])))
        nuevo.pop("clip", None)                      # los planos cambiaron: sus huellas se sacan de nuevo
        nuevo["carpeta"] = info["carpeta"]
        return _con_grises(_con_chico(_con_edicion(_con_clip(nuevo, log), log), log), log)
    except Exception as ex:
        log("Aviso: no se pudo volver a leer la plantilla «%s» (%s)." % (info.get("nombre") or "", ex))
        return info


def _con_edicion(info, log=print):
    """(1-dic, 1.9.29) Sus captions línea por línea y el color de sus destellos (edicion_ref), si faltan: las
    plantillas preparadas antes se ponen al día al armar, una vez (se guarda)."""
    try:
        import edicion_ref
        if info.get("captions_v") == edicion_ref.CAPTIONS_V and info.get("destellos_v") == edicion_ref.DESTELLOS_V and \
                info.get("fundidos_v") == edicion_ref.FUNDIDOS_V and info.get("recorte_v") == edicion_ref.RECORTE_V:
            return info
        base = info.get("carpeta") or ""
        ref = [os.path.join(base, f) for f in os.listdir(base) if f.lower().startswith("referencia.")]             if os.path.isdir(base) else []
        if not ref:
            return info
        if info.get("captions_v") != edicion_ref.CAPTIONS_V:
            # (1.9.30) siempre: sin títulos marcados por la IA, los captions salen de los píxeles
            edicion_ref.medir_captions(info, ref[0], log)
        if info.get("destellos_v") != edicion_ref.DESTELLOS_V:
            edicion_ref.medir_destellos(info, ref[0], log)
        if info.get("fundidos_v") != edicion_ref.FUNDIDOS_V:
            edicion_ref.medir_fundidos(info, ref[0], log)
        if info.get("recorte_v") != edicion_ref.RECORTE_V:
            edicion_ref.recortar_captions(info, ref[0], log)
        _guardar_info(info)
    except Exception as ex:
        log("Aviso: plantilla «%s»: captions y destellos sin medir (%s)." % (info.get("nombre") or "", ex))
    return info


# (8-dic, la persona: «elimina las otras plantillas, solo quédate con automático 1-2-3», «en las plantillas verticales»)
# en la página de plantillas verticales solo salen AUTOMATICO 1-3: las demás (BODA n, XV n, de fábrica o de la persona)
# no se ven, no se marcan ni se arman. No se borra nada: de BODA 14, BODA 1 y BODA 4 sale la canción de cada automática
# (automaticas.MUSICA_FIJA). Para traerlas de vuelta: SOLO_AUTOMATICAS = False.
SOLO_AUTOMATICAS = True


# (8-dic noche, la persona, mirando «Horizontal 1» en Tráilers: «elimina la 1, la 2 y la 3 de horizontal y renombra las
# plantillas según el orden») en HORIZONTAL solo salen las automáticas del programa (TRAILER PLANTILLA 4-7, que la
# ventana llama Horizontal 1-4: automaticas.titulo): ni la de siempre (1, 3, 15 y 30 min con las plantillas de DaVinci),
# ni «Denis e Iris» (TRAILER PLANTILLA 2), ni las que subió la persona (HORIZONTAL 3…). No se borra nada (de la
# PLANTILLA 2 sale la canción de la Horizontal 2). Para traerlas de vuelta: SOLO_AUTOMATICAS_H = False.
SOLO_AUTOMATICAS_H = True


def escondida(d):
    """¿Una plantilla que ya no sale? Verticales: todas menos AUTOMATICO 1-3. Horizontales (Tráilers y 15-30 min):
    todas menos las automáticas del programa (SOLO_AUTOMATICAS_H).
    (24-dic, la persona quiere anunciar «puedes subir tu video de referencia») y menos las que ELLA sube desde hoy (info
    «subida», importar): se ven, quedan marcadas y se arman. Las de fábrica y las que subió antes siguen sin salir."""
    if not d or d.get("automatico") or d.get("subida"):
        return False
    horizontal = d.get("seccion") in ("trailer", "largo") or not d.get("vertical", True)
    return bool(SOLO_AUTOMATICAS_H if horizontal else SOLO_AUTOMATICAS)


def lista(todas=False):
    """[info] de las plantillas importadas, por nombre. (1.9.6) Las de Tráilers (info «seccion» = «trailer», p. ej. la
    PLANTILLA 2 del tráiler hecha de «denis y iris») no salen en la página Plantillas: solo con todas=True (el armado)."""
    por_nombre = {}
    for base, fabrica in ((carpeta_fabrica(), True), (carpeta(), False)):     # las de la persona pisan a las de fabrica
        if not os.path.isdir(base):
            continue
        for n in os.listdir(base):
            try:
                with open(os.path.join(base, n, "info.json"), encoding="utf-8") as f:
                    d = json.load(f)
                if fabrica:                          # (1-dic) lo leído de ella en este equipo, si es más nuevo
                    try:
                        aparte = _al_dia_fabrica(d.get("nombre") or n)
                        if os.path.exists(aparte):
                            with open(aparte, encoding="utf-8") as f:
                                a = json.load(f)
                            # (2-dic) al actualizar, el archivo de fábrica queda con fecha de HOY aunque sea el viejo:
                            # manda el que está al día con los detectores de esta versión; si los dos, el más nuevo
                            ok_a = esta_al_dia(dict(a, carpeta=os.path.join(base, n)))
                            ok_f = esta_al_dia(dict(d, carpeta=os.path.join(base, n)))
                            # (5-dic) los textos revisados a mano de fábrica mandan sobre lo medido antes en el equipo
                            mano = int(d.get("captions_a_mano") or 0) > int(a.get("captions_a_mano") or 0)
                            if not mano and ((ok_a and not ok_f) or (ok_a == ok_f and os.path.getmtime(aparte) >=
                                                                     os.path.getmtime(os.path.join(base, n, "info.json")))):
                                d = a
                    except (OSError, ValueError):
                        pass
                d["carpeta"] = os.path.join(base, n)
                d["fabrica"] = fabrica
                if todas or d.get("seccion") not in ("trailer", "largo"):
                    por_nombre[d.get("nombre") or n] = d
            except (OSError, ValueError):
                pass
    for viejo, nuevo in FABRICA_VIEJA.items():   # (1.9.35) una de fabrica vieja que quedo junto a la renombrada
        if viejo in por_nombre and nuevo in por_nombre:
            del por_nombre[viejo]
    # (3-dic, la persona: «verifica que no estén plantillas repetidas»; MEDIDO: BODA 15-21 de la persona eran BODA 5,
    # 6, 7, 9, 10, 11 y 12 de fábrica, el mismo video —repetida() lo confirmó cuadro a cuadro—) una de la persona con
    # la MISMA duración (±0.05 s) y la misma forma que una de fábrica no sale (los cortes no: se releen distinto): queda la de fábrica.
    # No se borra nada: su carpeta sigue en DATOS/plantillas_ref.
    def huella(d):
        return (bool(d.get("vertical", True)), d.get("seccion") or "")
    fab = [d for d in por_nombre.values() if d.get("fabrica")]
    for n in list(por_nombre):
        d = por_nombre[n]
        if d.get("fabrica") or d.get("automatico") or d.get("subida"):
            continue
        igual = next((f for f in fab if f.get("nombre") != n and huella(f) == huella(d)
                      and abs(float(f.get("dur") or 0) - float(d.get("dur") or 0)) <= 0.05), None)
        if igual is not None:
            del por_nombre[n]
    return [por_nombre[n] for n in sorted(por_nombre, key=_orden_natural)
            if todas or not escondida(por_nombre[n])]


# (1-dic, 1.9.29, la persona: «en la página vertical un botón de XV o boda; la de XV solo es 1, el resto es de bodas»)
# cada plantilla vertical es de una categoria (info «categoria»); sin decirlo, de boda. La pagina muestra las de la
# categoria elegida (estado «plantillas_categoria», motor.categoria_plantillas) y el armado solo usa esas.
CATEGORIAS = ("boda", "xv")


def de_las_dos(info):
    """¿Sale en Boda Y en XV años? (7-dic) AUTOMATICO 1-3; (24-dic) y las referencias que sube la persona, de cualquier tema."""
    return bool((info or {}).get("automatico") or (info or {}).get("subida"))


def categoria(info):
    c = str((info or {}).get("categoria") or "").strip().lower()
    return c if c in CATEGORIAS else "boda"


def poner_categoria(nombre, cat):
    """Guarda la categoria de una plantilla de la persona (DATOS/plantillas_ref/<nombre>/info.json). True si quedo."""
    if cat not in CATEGORIAS:
        return False
    ruta = os.path.join(carpeta(), nombre, "info.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
        d["categoria"] = cat
        tmp = ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, ruta)
        return True
    except (OSError, ValueError):
        return False


def _orden_natural(nombre):
    """«PLANTILLA 2» antes que «PLANTILLA 10» (por letras, la 10 iba detras de la 1)."""
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", nombre)]


if __name__ == "__main__":                      # python plantilla_ref.py video1.mov [video2.mov ...]: solo detectar
    import sys
    for r in sys.argv[1:]:
        d = detectar(r)
        print("== %s: %.1f s, %d planos, final %.1f s" % (os.path.basename(r), d["dur"], len(d["planos"]), d["final"]))
        print("   " + "  ".join("%.1f(%s)" % (p["dur"], p["entra"][0]) for p in d["planos"]))

# -*- coding: utf-8 -*-
"""
foto_cabe.py - (25-dic, mejora 2959; la persona: «ninguna toma mala… cabezas cortadas») El encuadre y el movimiento de una foto
dentro del video, sin dejar a nadie importante sin cabeza en NINGÚN momento.

VISTO en los videos terminados de la boda 62: de sus 18 planos malos, 8 eran gente sin cabeza y en cinco la cabeza SÍ estaba en la
foto. La quitaba el Dynamic Zoom de DaVinci: empieza a 1,25 del centro, así que una 3:2 en 16:9 arranca enseñando solo el 67 % de su
alto, y lo más que se puede correr con Tilt deja fuera el 10 % de arriba, que es justo donde está la cabeza de quien sale de pie.
Aquí el movimiento lo pone el programa: dos ventanas, la abierta y la cerrada, la cerrada SIEMPRE dentro de la abierta y las cabezas
dentro de la cerrada. Con las dos claves y el mismo paso, todo lo que se ve en medio contiene a la cerrada: no hace falta mirar más.

    plan(it, dura_s, k)     cómo entra esa foto en 16:9: sus dos ventanas (de 0 a 1 de la foto) y si va entera con los lados llenos
    ventana(p, u)           lo que se ve en el momento u (0 el primer cuadro, 1 el último)
    claves(p, n, w, h)      lo mismo para la línea (docs/LINEA.md): zoom, x, y con sus claves
"""

import json
import os
import re

ASPECTO = 16.0 / 9.0
# cuánto se mueve: lo mismo por segundo dure lo que dure la foto, entre estos dos topes (el de DaVinci era 0,25 siempre)
MUEVE_BASE, MUEVE_S, MUEVE = 0.05, 0.014, (0.08, 0.16)
GOLPE = (1.5, 0.18)          # la que dura esto o menos (las intros rápidas de las plantillas) se mueve de golpe: si no, ni se nota
MUEVE_MIN = 0.035            # con menos sitio que esto alrededor de las cabezas, la foto entra entera con sus lados
AIRE = 0.012                 # lo que queda siempre entre una cabeza y el borde (partes del alto de la foto)
TECHO = 0.05                 # y lo que se procura dejar encima de la más alta: ahí va quien está de espaldas y nadie midió
MANDA, MINIMO = 0.35, 0.04   # mandan las personas que ocupan esta parte de lo que ocupa la mayor, y al menos esto de la foto
MANDA_CARA = 0.5             # lo mismo con caras (por su alto): derivados_fotos.PRINCIPAL
CARA_MIN = 0.03              # una cara más chica es fondo
GENTE = 0.5                  # CLIP: desde aquí la foto es de personas, aunque no se les vea la cara…
# …y lo que dice Florence-2 de ella, que se fija mejor: CLIP le daba 0,95 a unos zapatos sobre la cama («a pair of white shoes»)
PERSONAS = re.compile(r"\b(wom[ae]n|m[ae]n|people|brides?|grooms?|bridesmaids?|girls?|boys?|couples?|group|child(ren)?|persons?|"
                      r"famil(y|ies)|bab(y|ies)|guests?|crowd|priest)\b", re.I)
COSAS = re.compile(r"\b(tables?|shoes?|bed|cakes?|rings?|bouquets?|flowers?|dress(es)?|crown|tiara|church|building|room|plates?|chairs?|"
                   r"letters?|sign|car|box|boxes|altar|decorations?)\b", re.I)
ALTURA_CARA = 0.42           # dónde queda la cara en la ventana cerrada: un poco arriba del centro
LADOS = 0.046                # MEDIDO en DaVinci: a la foto que va entera, el efecto que le llena los lados le quita esta parte de cada uno
CARA_GUIA, CENTRO = 0.045, (0.2, 0.8)     # la cara que dice de quién trata la imagen: ni tan chica ni en la orilla. VISTO: la pareja
#                              bailando al centro, sin que se les viera la cara, y la ventana detrás de un invitado del fondo


def es_de_gente(it):
    """¿La foto es de personas? Con una cara a la vista, sí. Si no: lo primero que nombra Florence-2 («a woman…» o «a table…») y, sin
    ella, lo que dice CLIP."""
    if it.get("caras") or (it.get("mirada") or {}).get("caras"):
        return True
    dice = str((it.get("florence") or {}).get("en") or "")
    if dice:
        a, b = PERSONAS.search(dice), COSAS.search(dice)
        return bool(a) and (b is None or a.start() < b.start())
    try:
        return float(((it.get("ia_tomas") or {}).get("gente") or [0.0])[0]) >= GENTE
    except (TypeError, ValueError):
        return False


def _union(cajas):
    return (min(c[0] for c in cajas), min(c[1] for c in cajas), max(c[2] for c in cajas), max(c[3] for c in cajas))


def _dentro(c):
    return (max(0.0, c[0]), max(0.0, c[1]), min(1.0, c[2]), min(1.0, c[3]))


def de_puntos(gente, w, h):
    """[(cabeza entera con su pelo, cara, peso)] de las personas de la foto con sus 17 puntos (ia_local.puntos): también de espaldas.
    Quien no tiene los ojos dentro de la foto no cuenta: esa cabeza la cortó la cámara."""
    out = []
    r = h / float(w)
    for caja, seg, p in gente:
        if seg < 0.5:
            continue
        peso = (caja[2] - caja[0]) * (caja[3] - caja[1])
        ojos = [q for q in (p[1], p[2]) if q[2] >= 0.35] or [q for q in (p[3], p[4]) if q[2] >= 0.35]
        hombros = [q for q in (p[5], p[6]) if q[2] >= 0.5]
        manos = [q for q in (p[7], p[8], p[9], p[10]) if q[2] >= 0.35]
        cara = [q for q in p[:5] if q[2] >= 0.35]
        if ojos and hombros:
            o, s = min(q[1] for q in ojos), min(q[1] for q in hombros)
            d = max(0.02, s - o)                     # de los ojos a los hombros: la medida de su cabeza
            if o <= 0.004:
                continue
            alza = any(q[1] < o for q in manos)      # con los brazos arriba, la caja empieza en las manos
            arriba = o - 0.95 * d if alza else min(max(caja[1], o - 1.15 * d), o - 0.5 * d)     # (en la orilla, hay cajas que empiezan bajo los ojos)
            abajo, medio, ancho = o + 0.62 * d, 0.5 * d * r, sum(q[0] for q in cara) / len(cara)
            out.append(((ancho - 1.15 * medio, arriba, ancho + 1.15 * medio, abajo),
                        (ancho - 0.75 * medio, o - 0.35 * d, ancho + 0.75 * medio, abajo), peso))
        elif hombros:                                # de espaldas: de lo alto de su caja a los hombros
            s = min(q[1] for q in hombros)
            alza = any(q[1] < s - 0.05 for q in manos)
            alto = max(0.03, 0.16 * (caja[3] - caja[1]))
            arriba = s - 1.3 * alto if alza or s - caja[1] > 0.45 * (caja[3] - caja[1]) else min(caja[1], s - 0.6 * alto)
            if s <= 0.02:
                continue
            x = sum(q[0] for q in hombros) / len(hombros)
            m = 0.6 * max(0.02, s - arriba) * r
            out.append(((x - m, arriba, x + m, s), (x - 0.7 * m, arriba + 0.25 * (s - arriba), x + 0.7 * m, s), peso))
    mayor = max((q[2] for q in out), default=0.0)
    return [(_dentro(a), _dentro(b), c, c >= max(MINIMO, MANDA * mayor)) for a, b, c in out]


def de_caras(caras):
    """Lo mismo con las caras del análisis [x, y, ancho, alto] (de las cejas al mentón): el pelo va por encima."""
    caras = [c for c in caras if c[3] >= CARA_MIN]
    mayor = max((c[3] for c in caras), default=0.0)
    return [(_dentro((x - 0.25 * a, y - 0.6 * b, x + 1.25 * a, y + 1.1 * b)), _dentro((x, y - 0.15 * b, x + a, y + b)), a * b,
             b >= MANDA_CARA * mayor) for x, y, a, b in caras]


def _cabe(caja, w, h):
    """El zoom más cerrado (1 = a lo ancho) con el que esa caja cabe entera en una ventana w x h (partes de la foto)."""
    return min(w / max(1e-6, caja[2] - caja[0]), h / max(1e-6, caja[3] - caja[1]))


def _se_sabe_quien(mandan):
    """¿Entre esas cabezas está la de quien trata la imagen? Si no, está sin medir, y casi siempre más arriba."""
    return any(c[1][3] - c[1][1] >= CARA_GUIA and CENTRO[0] <= (c[1][0] + c[1][2]) / 2.0 <= CENTRO[1] for c in mandan)


def _pon(centro, medida, dentro_de, contiene):
    """El principio de un tramo de ese largo, centrado donde se pide, sin salirse de dentro_de ni dejar fuera contiene."""
    a = centro - medida / 2.0
    a = min(max(a, contiene[1] - medida), contiene[0])
    return min(max(a, dentro_de[0]), dentro_de[1] - medida)


def encuadre(w, h, cabezas, dura_s=5.0, k=0, gente=False, aspecto=ASPECTO, llena=False, todas=False):
    """Las dos ventanas de una foto de w x h: {"entera": bool, "abierta", "cerrada": (x0, y0, x1, y1), "acerca": bool, "mueve"}.
    cabezas: [(caja con pelo, cara, peso, manda)]. gente: es de personas aunque no se les vea la cara (lo de arriba manda). llena: no
    hay con qué llenar los lados, tiene que cubrir el cuadro. todas: son las de la IA (medir), que también ve a quien está de espaldas."""
    f = (w / float(h)) / aspecto
    vw, vh = min(1.0, 1.0 / f), min(1.0, f)          # la ventana 16:9 más grande que cabe en la foto
    mueve = GOLPE[1] if float(dura_s) <= GOLPE[0] else min(MUEVE[1], max(MUEVE[0], MUEVE_BASE + MUEVE_S * float(dura_s)))
    mandan = [c for c in cabezas if c[3]]
    de_pie = f < 0.8                                 # más alta que ancha: siempre entera, con los lados llenos
    entera, todo = de_pie, None
    if mandan:
        conaire = [(c[0][0] - AIRE, c[0][1] - AIRE, c[0][2] + AIRE, c[0][3] + AIRE) for c in mandan]
        todo = _dentro(_union(conaire))
        if not entera and _cabe(todo, vw, vh) < 1.0 + MUEVE_MIN:
            # un primer plano: el pelo puede salir, la cara no
            caras = _dentro(_union([c[1] for c in mandan]))
            if _cabe(caras, vw, vh) >= 1.0 + MUEVE_MIN:
                sitio = vh / (1.0 + MUEVE_MIN) - (caras[3] - caras[1])
                todo = (caras[0], max(todo[1], caras[1] - 0.8 * sitio), caras[2], min(todo[3], caras[3] + 0.2 * sitio))
            else:
                # ni las caras caben a la vez con sitio para moverse: llena el cuadro y se mueve lo que le dejen; si no caben ni quieta, las
                # de quien más ocupa. (VISTO en DaVinci: entera, con los lados llenos, perdía a quien estaba en cada orilla)
                quedan = sorted(mandan, key=lambda c: -c[2])
                while len(quedan) > 1 and _cabe(_dentro(_union([c[1] for c in quedan])), vw, vh) < 1.0:
                    quedan.pop()
                todo = _dentro(_union([c[1] for c in quedan]))
    if entera and llena:                             # sin eso, lo que quepa; y si no cabe todo, lo de arriba
        entera = False
        if todo is None or _cabe(todo, vw, vh) < 1.0:
            todo = (0.5, 0.0, 0.5, 0.5 * vh)
    if entera:
        vw = vh = 1.0                                # la ventana es la foto entera: lo de los lados se llena
        if todo is not None and _cabe(todo, 1.0, 1.0) < 1.0 + MUEVE_MIN:
            caras = _dentro(_union([c[1] for c in mandan]))
            todo = caras if _cabe(caras, 1.0, 1.0) > _cabe(todo, 1.0, 1.0) else todo
        if todo is not None:
            todo = (max(0.0, todo[0] - LADOS), todo[1], min(1.0, todo[2] + LADOS), todo[3])
    if todo is None:                                 # sin cabezas: al centro; de personas sin cara conocida, lo de arriba no se toca
        todo = (0.5, 0.0, 0.5, 0.5) if gente else (0.5, 0.5, 0.5, 0.5)
    else:                                            # y quien no manda, si cabe sin quitarle el movimiento a la foto
        todos = _dentro(_union([todo] + [c[0] for c in cabezas]))
        if _cabe(todos, vw, vh) >= 1.0 + 0.75 * mueve:
            todo = todos
    z = 1.0 + max(0.0, min(mueve, _cabe(todo, vw, vh) - 1.0))
    cy, cx = (todo[1] + todo[3]) / 2.0, (todo[0] + todo[2]) / 2.0
    quien = todas or _se_sabe_quien(mandan)
    if mandan and quien:
        peso = sum(c[2] for c in mandan)
        cx = sum((c[1][0] + c[1][2]) / 2.0 * c[2] for c in mandan) / peso
        cy = sum((c[1][1] + c[1][3]) / 2.0 * c[2] for c in mandan) / peso + (0.5 - ALTURA_CARA) * vh
    else:
        cx, cy = 0.5, 0.0 if gente else 0.5
    techo = (max(0.0, todo[1] - TECHO) if quien or not gente else 0.0) if mandan else todo[1]
    x0 = _pon(0.5, vw, (0.0, 1.0), (todo[0], todo[2]))
    y0 = _pon(0.5, vh, (0.0, 1.0), (max(techo, min(todo[1], todo[3] - vh)), todo[3]))
    abierta = (x0, y0, x0 + vw, y0 + vh)
    a = _pon(cx, vw / z, (abierta[0], abierta[2]), (todo[0], todo[2]))
    b = _pon(cy, vh / z, (abierta[1], abierta[3]), (max(techo, min(todo[1], todo[3] - vh / z)), todo[3]))
    return {"entera": entera, "abierta": tuple(round(v, 5) for v in abierta), "cerrada": tuple(
        round(v, 5) for v in (a, b, a + vw / z, b + vh / z)), "acerca": bool(k % 2), "mueve": round(z - 1.0, 4),
            "guarda": tuple(round(v, 5) for v in todo)}


def _avance(u):
    """Parejo de principio a fin. (25-dic, MEDIDO en el video renderizado: arrancando y frenando, la foto se quedaba quieta en cada corte;
    el Dynamic Zoom que había tampoco frenaba)"""
    return min(1.0, max(0.0, u))


def _puesta(v, vw):
    """(zoom, corrimiento x, corrimiento y) de una ventana, en partes de la foto ya puesta en la línea y contando el zoom."""
    z = vw / max(1e-9, v[2] - v[0])
    return z, (0.5 - (v[0] + v[2]) / 2.0) * z, ((v[1] + v[3]) / 2.0 - 0.5) * z


def ventana(p, u):
    """Lo que se ve en el momento u, con las claves de zoom, x e y al mismo paso (así lo hace el editor)."""
    vw, vh = p["abierta"][2] - p["abierta"][0], p["abierta"][3] - p["abierta"][1]
    a, b = _puesta(p["abierta"], vw), _puesta(p["cerrada"], vw)
    q = _avance(u) if p["acerca"] else 1.0 - _avance(u)
    z, x, y = (m + (n - m) * q for m, n in zip(a, b))
    cx, cy = 0.5 - x / z, 0.5 + y / z
    return cx - vw / z / 2.0, cy - vh / z / 2.0, cx + vw / z / 2.0, cy + vh / z / 2.0


def claves(p, n, w, h, ancho=1920, alto=1080, desde=0, total=None):
    """Lo que lleva la línea neutra: {"ajuste", "zoom", "x", "y", "claves"} para una foto de w x h y n cuadros. Si la foto va en varios
    clips seguidos (armar_ref: DaVinci no la deja durar lo que se pide), los del trozo que empieza en desde, de total cuadros."""
    esc = (min if p["entera"] else max)(ancho / float(w), alto / float(h))
    iw, ih = w * esc, h * esc
    vw = p["abierta"][2] - p["abierta"][0]
    a, b = _puesta(p["abierta"], vw), _puesta(p["cerrada"], vw)
    if not p["acerca"]:
        a, b = b, a
    if total and total > n:
        u0, u1 = (_avance(q / float(max(1, total - 1))) for q in (desde, desde + n - 1))
        a, b = (tuple(m + (o - m) * u for m, o in zip(a, b)) for u in (u0, u1))
    ini, fin = ((z, x * iw, y * ih) for z, x, y in (a, b))
    d = {"ajuste": "entera" if p["entera"] else "llenar", "claves": []}
    for prop, v0, v1 in zip(("zoom", "x", "y"), ini, fin):
        d[prop] = round(v0, 5)
        if abs(v1 - v0) > (1e-4 if prop == "zoom" else 0.02):
            d["claves"] += [{"prop": prop, "cuadro": 0, "valor": round(v0, 5), "curva": "lineal"},
                            {"prop": prop, "cuadro": max(1, int(n) - 1), "valor": round(v1, 5), "curva": "lineal"}]
    return d


def en_video(instantes, zoom, minimo=1.12, techo=0.04):
    """(mejora 2961) Dónde se acerca un plano de video, que se acerca igual todo lo que dura: la ventana (x0, y0, x1, y1) de ese zoom —o de
    uno menor— con las cabezas de quienes mandan en TODOS sus instantes; None: no se acerca. instantes: las caras de cada uno [[x, y,
    ancho, alto]]. Sin una cara a la vista (bailan lejos o de espaldas), se guarda lo de arriba, que es donde están."""
    cabezas = [c for cs in instantes for c in de_caras(cs) if c[3]]
    if not cabezas:
        v = 1.0 / zoom
        return (0.5 - v / 2.0, techo, 0.5 + v / 2.0, techo + v)
    todo = _dentro(_union([(c[0][0] - AIRE, c[0][1] - AIRE, c[0][2] + AIRE, c[0][3] + AIRE) for c in cabezas]))
    z = min(zoom, _cabe(todo, 1.0, 1.0))
    if z < minimo:
        return None
    v, guian = 1.0 / z, [c for c in cabezas if _se_sabe_quien([c])]
    peso = sum(c[2] for c in guian) or 1.0
    cx = sum((c[1][0] + c[1][2]) / 2.0 * c[2] for c in guian) / peso if guian else 0.5
    cy = sum((c[1][1] + c[1][3]) / 2.0 * c[2] for c in guian) / peso + (0.5 - ALTURA_CARA) * v if guian else techo + v / 2.0
    x, y = _pon(cx, v, (0.0, 1.0), (todo[0], todo[2])), _pon(cy, v, (0.0, 1.0), (todo[1], todo[3]))
    return x, y, x + v, y + v


# ------------------------------------------------------------------------------------------------- con las fotos del evento
_PLANES, _PUNTOS = {}, {"d": None, "mt": None}
MEMORIA = "cabezas_fotos.json"
LIBRE_GB = 3.0               # sitio que tiene que haber en la tarjeta para encender esa IA (como cabezas.py): va con DaVinci o con el juez
DURA_JUEZ = 9.0              # el juez las mira con el movimiento más grande que pueden llevar


def _clave(it):
    """Como juez_plan._clave_foto: lo que no cambia aunque el programa la renombre."""
    return "%s|%s" % (it.get("dhash") or "", it.get("hora_camara") or it.get("nombre_original")
                      or os.path.basename(it.get("ruta") or ""))


def _archivo():
    import rutas
    return os.path.join(rutas.ANALISIS, MEMORIA)


def _puntos():
    """{clave de la foto: [[x0, y0, x1, y1, seguridad, [17 puntos]], …]} de las que ya miró la IA (medir)."""
    try:
        mt = os.path.getmtime(_archivo())
    except OSError:
        mt = None
    if _PUNTOS["d"] is None or mt != _PUNTOS["mt"]:
        try:
            with open(_archivo(), encoding="utf-8") as f:
                _PUNTOS.update(d=json.load(f).get("fotos") or {}, mt=mt)
        except Exception:
            _PUNTOS.update(d={}, mt=mt)
        _PLANES.clear()
    return _PUNTOS["d"]


def medir(fotos, log=None, a_la_vez=4):
    """(mejora 2960) Las personas de esas fotos y dónde tienen la cabeza —también de espaldas, de perfil o agachadas, que son las que
    el buscador de caras no ve—, con D-FINE X y ViTPose++ (ia_local.puntos). Se guarda: cada foto, una vez. Devuelve cuántas miró."""
    import mejoras
    if not mejoras.activa(2960):
        return 0
    try:
        import ia_local
        from PIL import Image, ImageOps
        if not ia_local.disponible() or not ia_local._las_de_personas():
            return 0
        sabe, n = dict(_puntos()), 0
        faltan = list({_clave(it): it for it in fotos if it.get("ruta") and _clave(it) not in sabe}.items())
        if faltan and not ia_local.encendido():
            import rendimiento
            if not rendimiento.cuda_sirve() or (rendimiento.vram_libre_gb() or 0.0) < LIBRE_GB:
                return 0                             # (MEDIDO: sin tarjeta, 30 s por foto; y llenarla tumba a DaVinci) valen las caras
        ia_local.usar()
        try:
            for i in range(0, len(faltan), a_la_vez):
                tanda, imgs = faltan[i:i + a_la_vez], []
                for _k, it in tanda:
                    with Image.open(it["ruta"]) as im0:
                        im0.draft("RGB", (1400, 1400))
                        imgs.append(ImageOps.exif_transpose(im0).convert("RGB"))
                r = ia_local.puntos(imgs, log)
                if not r or len(r) != len(tanda):
                    break                            # (sin sitio o sin la IA: valen las caras del análisis)
                for (k, _it), gente in zip(tanda, r):
                    sabe[k] = [[round(float(v), 4) for v in c] + [round(float(s), 3), [[round(float(v), 4) for v in q] for q in p]]
                               for c, s, p in gente]
                    n += 1
        finally:
            ia_local.soltar()                        # (no se queda en la tarjeta lo que dure el armado)
        if n:
            with open(_archivo() + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"version": 1, "fotos": sabe}, f)
            os.replace(_archivo() + ".tmp", _archivo())
            _PUNTOS["d"] = None
        return n
    except Exception:
        return 0


def cabezas_de(it):
    """(las cabezas de una foto del evento, si son todas): con los puntos de la IA si ya la miró; si no, las caras del análisis."""
    import derivados_fotos as df
    w, h = df._forma(it)
    g = _puntos().get(_clave(it))
    if g:
        c = de_puntos([(p[:4], p[4], p[5]) for p in g], w, h)
        if c:
            return c, True
    miro = g is not None                             # la IA ya la miró y no vio a nadie (un pastel con el brazo de alguien)
    cs = [c[:4] for c in (df._leer_cache().get(df._clave(it)) or {}).get("caras") or [] if isinstance(c, (list, tuple)) and len(c) >= 4]
    caja = (it.get("mirada") or {}).get("caja")
    cs = de_caras(cs or ([list(caja)] if isinstance(caja, (list, tuple)) and len(caja) == 4 else []))
    return cs, miro and not cs


def plan(it, dura_s=DURA_JUEZ, k=0):
    """El encuadre (ver encuadre) de una foto del evento. De memoria: el juez y el plan lo piden muchas veces."""
    import derivados_fotos as df
    _puntos()
    caras = df._leer_cache()                         # (las que se miden después de un plan previo también cuentan)
    if _PUNTOS.get("caras") is not caras:
        _PUNTOS["caras"] = caras
        _PLANES.clear()
    cual = (_clave(it), round(float(dura_s), 1), k % 2)
    p = _PLANES.get(cual)
    if p is None:
        w, h = df._forma(it)
        cs, todas = cabezas_de(it)
        p = _PLANES[cual] = encuadre(w, h, cs, dura_s, k, es_de_gente(it) and not (todas and not cs), todas=todas)
    return p


# ------------------------------------------------------------------------------------------------- en la línea
def _con_relleno(x, resolve, efecto):
    """La foto entera en el cuadro, con los lados llenos de ella misma desenfocada (como build_trailers.vestir_verticales)."""
    try:
        if not any("relleno" in str(e.GetInfo()).lower() or "blanking" in str(e.GetInfo()).lower() for e in x.GetEffects("ofx") or []):
            if not efecto or x.AddEffect("ofx", efecto) is None:
                return False
        if not x.SetProperties({"Scaling": resolve.SCALE_FIT}):
            return bool(x.SetProperty("Scaling", resolve.SCALE_FIT))
        return True
    except Exception:
        return False


def poner(fotos, fps, resolve, mp, tl, efecto=None, log=None):
    """Pone el encuadre y el movimiento de esas fotos en la línea, de una vez. fotos: [(clip, foto, cuadros, k)] o, si van en varios
    clips seguidos, [(clip, foto, cuadros, k, desde, total)]. Devuelve {"movidas", "quietas", "enteras"}.
    Sin DaVinci (davinci_virtual), las claves van directas a la línea neutra. En DaVinci la API no deja poner claves, pero sí abrir una
    línea que ya las trae (OTIO, exportar_linea: 30 min entran en 3,7 s) y copiar los atributos de un clip a otro: una línea de paso con
    las mismas fotos y sus claves, se copian zoom y posición y se borra. Quedan en el Inspector, editables, y no cuestan nada al
    renderizar (un Transform de Fusion sobre 22 megapíxeles, sí). Si algo no entra, la foto queda QUIETA en su ventana abierta: nunca
    con una cabeza cortada."""
    import derivados_fotos as df
    r = {"movidas": 0, "quietas": 0, "enteras": 0}
    lista = []
    ancho, alto = (int(float(tl.GetSetting(q) or v)) for q, v in (("timelineResolutionWidth", 1920), ("timelineResolutionHeight", 1080)))
    for x, it, n, k, *trozo in fotos:
        try:
            desde, total = trozo or (0, n)
            p = plan(it, total / float(fps), k)
            if p["entera"]:
                if _con_relleno(x, resolve, efecto):
                    r["enteras"] += 1
                else:                                # sin ese efecto no hay con qué llenar los lados: llena el cuadro
                    w, h = df._forma(it)
                    p = encuadre(w, h, cabezas_de(it)[0], total / float(fps), k, True, llena=True)
            w, h = df._forma(it)
            lista.append((x, it, n, p, claves(p, n, w, h, ancho, alto, desde, total)))
        except Exception as ex:
            if log:
                log("Aviso: una foto queda sin encuadrar (%s)" % ex)
    if not lista:
        return r
    if callable(getattr(lista[0][0], "PonerClaves", None)):     # davinci_virtual (en DaVinci, lo que no existe da None, no un error)
        for x, _it, _n, _p, d in lista:
            x.PonerClaves(d)
        r["movidas"] = len(lista)
        return r
    hechas = _de_paso(lista, fps, ancho, alto, resolve, mp, tl, log)
    for i, (x, it, n, p, d) in enumerate(lista):
        if i in hechas:
            r["movidas"] += 1
        else:
            r["movidas" if _sin_claves(x, it, p, ancho, alto, resolve) else "quietas"] += 1
    return r


DV_ZOOM = 1.25               # el Dynamic Zoom de DaVinci: del 80 % del centro al cuadro entero; la API solo deja encenderlo


def _sin_claves(x, it, p, ancho, alto, resolve):
    """Si no se le pudieron poner claves: el Dynamic Zoom de DaVinci, corrido con Tilt a donde caben las cabezas todo el rato (True) o,
    si no caben, quieta en su ventana abierta (False). Tilt y Pan van en la unidad de la foto ajustada entera y sin contar el zoom."""
    import derivados_fotos as df
    w, h = df._forma(it)
    cabe = min(ancho / float(w), alto / float(h))
    vw, vh = p["abierta"][2] - p["abierta"][0], p["abierta"][3] - p["abierta"][1]
    x0, y0, x1, y1 = p["guarda"]
    sitio = (1.0 - vh) / 2.0                         # lo que se puede correr sin descubrir el borde
    m, n = 0.5 * vw / DV_ZOOM, 0.5 * vh / DV_ZOOM
    menos, mas = max(-sitio, (y1 - 0.5 - n) * DV_ZOOM, y1 - 0.5 - vh / 2.0), min(sitio, (y0 - 0.5 + n) * DV_ZOOM, y0 - 0.5 + vh / 2.0)
    corre = min(max((p["abierta"][1] + p["abierta"][3]) / 2.0 - 0.5, menos), mas)
    dz = menos <= mas and x0 >= 0.5 - m and x1 <= 0.5 + m         # cabe al empezar (1,25) y al acabar (1)
    if not dz:
        corre = (p["abierta"][1] + p["abierta"][3]) / 2.0 - 0.5
    x.SetProperty("Tilt", round(corre * h * cabe, 1))
    x.SetProperty("DynamicZoomEnabled", bool(dz))
    if dz:
        x.SetProperty("DynamicZoomEase", resolve.DYNAMIC_ZOOM_EASE_IN_AND_OUT)
    return dz


def _de_paso(lista, fps, ancho, alto, resolve, mp, tl, log):
    """La línea de paso, en su propia carpeta del Media Pool, que se borra con ella: {puesto de cada foto que quedó con sus claves}."""
    import tempfile
    import time
    import exportar_linea
    clips, pos = [], 0
    for i, (x, _it, n, _p, d) in enumerate(lista):
        ruta = (x.GetMediaPoolItem().GetClipProperty("File Path") or "") if x.GetMediaPoolItem() else ""
        clips.append(dict(d, id="f%d" % i, pista=1, desde=pos, dura=int(n), ruta=ruta, tipo="foto"))
        pos += int(n)
    nombre = "FOTOS DE PASO %d" % os.getpid()
    ruta = os.path.join(tempfile.gettempdir(), "trailer_fotos_%d.otio" % os.getpid())
    paso, bien, estaba, aparte = None, set(), mp.GetCurrentFolder(), None
    try:
        aparte = mp.AddSubFolder(mp.GetRootFolder(), nombre)
        if aparte:
            mp.SetCurrentFolder(aparte)
        exportar_linea.otio({"v": 1, "nombre": nombre, "evento": "", "fps": fps, "ancho": ancho, "alto": alto, "cuadros": pos,
                             "clips": clips}, ruta, capas={})
        paso = mp.ImportTimelineFromFile(ruta, {"timelineName": nombre, "importSourceClips": True, "setProjectSettings": False})
        time.sleep(1.0)
        suyos = (paso.GetItemListInTrack("video", 1) or []) if paso else []
        if len(suyos) != len(lista):
            return bien
        proyecto = resolve.GetProjectManager().GetCurrentProject()
        for activa in (tl, paso):                    # los cambios de clips, con su línea activa (la importada se pone delante sola)
            proyecto.SetCurrentTimeline(activa)
            time.sleep(1.0)                          # recién puesta delante, DaVinci aún no deja tocar bien sus clips
            for i, (y, (x, _it, _n, p, _d)) in enumerate(zip(suyos, lista)):
                x.SetProperty("DynamicZoomEnabled", False)
                # el zoom y la posición cuentan desde cómo entra la foto (llenar o entera), y eso no se copia: igual que en la de paso
                x.SetProperties({"Scaling": resolve.SCALE_FIT if p["entera"] else resolve.SCALE_FILL})
                if y.CopyAttributes([x], {"allZoomAttributes": True, "position": True}):
                    bien.add(i)
                elif not i:                          # ni la primera: con esa línea activa no deja
                    break
            if bien:
                break
    except Exception as ex:
        if log:
            log("Aviso: las fotos quedan sin movimiento (%s)" % ex)
    finally:
        def rescatar():                              # si DaVinci metió ahí una foto que usa la línea, fuera antes de borrar la carpeta
            suyas = {x.GetMediaPoolItem().GetUniqueId() for x, *_r in lista if x.GetMediaPoolItem()}
            dentro = [c for c in (aparte.GetClipList() if aparte else None) or [] if c.GetUniqueId() in suyas]
            if dentro and not mp.MoveClips(dentro, estaba or mp.GetRootFolder()):
                raise RuntimeError("la carpeta de paso se queda")
        se_queda = False
        for hacer in (lambda: resolve.GetProjectManager().GetCurrentProject().SetCurrentTimeline(tl),
                      lambda: paso and mp.DeleteTimelines([paso]), lambda: estaba and mp.SetCurrentFolder(estaba), rescatar,
                      lambda: aparte and not se_queda and mp.DeleteFolders([aparte]), lambda: os.remove(ruta)):
            try:
                hacer()
            except Exception:
                se_queda = se_queda or hacer is rescatar     # sin saber qué hay dentro, no se borra
    return bien

# -*- coding: utf-8 -*-
"""
edicion_ref.py - (1-dic, 1.9.29, la persona: «pule más el análisis: analiza los captions y las transiciones para
replicarlas igual») Lo EDITADO de una plantilla que se puede copiar tal cual: sus CAPTIONS línea por línea y el COLOR de
sus destellos. Se mide al preparar la plantilla (plantilla_ref.preparar) y se pone al armar (armar_ref).

CAPTIONS (medir_captions). VISTO en la PLANTILLA XV 1 (TikTok): «LA FIESTA DE» negro sobre franja amarilla, «TUS 15»
blanco y grueso que al entrar cambia de letra varias veces y «en un reel» cursiva amarilla; entran una tras otra. El
análisis de antes solo leía la frase (cortada) y el armado ponía su título genérico, en otro sitio y otra letra.
  1. cada grupo de planos seguidos con texto de edición (pl["titulo"], plantilla_ref.textos_de_la_referencia): el
     cuadro del 75 % del grupo (ya entró todo)
  2. la IA de visión (qwen3-vl) da cada LÍNEA: texto, caja (0-1000), color, franja de fondo, estilo y si es un nombre
  3. los píxeles afinan la caja y el color: los del color de la letra dentro de la caja de la IA (con margen)
  4. cuadro a cuadro (15 por s, del grupo ±0,6 s): cuánto de la línea se ve -> cuándo entra y sale, si entra de golpe
     o fundiéndose, y si PARPADEA (cambia de letra al entrar)
  info["captions"] = [{texto, caja [x1,y1,x2,y2] 0-1, color, fondo, caja_fondo, estilo, nombre, ini, fin, entra,
                       sale, parpadeo}]; info["captions_v"] = CAPTIONS_V
PONER (poner_captions): cada línea es un PNG transparente del tamaño de la línea de tiempo con la fuente de
recursos/fuentes que mejor iguala su forma (proporción ancho/alto de la línea), su color y su franja, en la pista
CAPTIONS, a su segundo y con su fundido; si parpadea, antes de la suya pasan otras 3 letras (0,1 s cada una). Si la
línea es un nombre o fecha, va el del evento.

DESTELLOS (medir_destellos): cada destello de la referencia (entrada «destello» de un plano y info["destellos"]) con su
color («blanco» = casi sin color y muy claro, como el flash blanco de CapCut; «calido» = luz naranja) y lo que dura.
armar_ref pone el blanco como un flash blanco (PNG blanco con fundido) y el cálido con la luz de siempre (overlays).
"""
import hashlib
import json
import os
import subprocess

import rutas

CAPTIONS_V = 2
DESTELLOS_V = 2                # (2: ventana de 0,25 s, sin repetidos y con su fuerza)
FUNDIDOS_V = 1
FPS_MEDIR = 15.0
MARGEN_S = 0.6
ESTILOS = ("gruesa", "normal", "fina", "cursiva", "elegante")
# fuentes de recursos/fuentes por estilo: se elige la que deja la línea con la misma proporción que la original
FUENTES = {"gruesa": ("Montserrat-Bold.ttf", "LEMONMILK-Bold.otf", "OpenSans-Bold.ttf"),
           "normal": ("Montserrat-SemiBold.ttf", "Montserrat-Medium.ttf", "OpenSans-SemiBold.ttf", "OpenSans-Regular.ttf"),
           "fina": ("Montserrat-Light.ttf", "LEMONMILK-Light.otf", "Montserrat-Regular.ttf"),
           # (1.9.30) cursivas de PINCEL (OFL 1.1, Google Fonts) para letras como «en un reel» de la XV 1
           "cursiva": ("GreatVibes-Regular.ttf", "FogtwoNo5.ttf", "KaushanScript-Regular.ttf", "Pacifico-Regular.ttf",
                       "CaveatBrush-Regular.ttf"),
           # (5-dic) FogtwoNo5 es de SERIFAS (como «BRIDE», «WEDDING», «ISABELLA & ETHAN»): va primero en elegante
           "elegante": ("FogtwoNo5.ttf", "GreatVibes-Regular.ttf", "Montserrat-Light.ttf")}
PARPADEO_FUENTES = ("Montserrat-Light.ttf", "LEMONMILK-Light.otf", "GreatVibes-Regular.ttf")
PARPADEO_F = 3                 # cuadros (a 24-30 por s) de cada letra del parpadeo

PROMPT_LINEAS = (
    "Este cuadro es de un video de boda o de XV años YA EDITADO y tiene TEXTO PUESTO EN LA EDICIÓN encima de la imagen. "
    "Da CADA LÍNEA de ese texto por separado (las palabras de distinto tamaño, color o letra son líneas distintas). NO "
    "cuentan letreros, carteles ni letras que están físicamente en el lugar. Responde SOLO un JSON {\"lineas\": [...]} "
    "y para cada línea: \"texto\" tal cual (respeta mayúsculas y minúsculas); \"caja\": [x1, y1, x2, y2] de esa línea en "
    "coordenadas de 0 a 1000 de la imagen; \"color\": el color de la letra en #RRGGBB; \"fondo\": el color #RRGGBB de "
    "la franja o recuadro que tiene detrás la letra, o \"\" si va directo sobre la imagen; \"estilo\": \"gruesa\" (de "
    "palo, gruesa), \"normal\", \"fina\" (de palo, delgada), \"cursiva\" (manuscrita o caligráfica) o \"elegante\" "
    "(con serifas); \"nombre\": true si la línea es el nombre de una persona, unas iniciales o una fecha del evento.")
FORMATO_LINEAS = {"type": "object", "properties": {"lineas": {"type": "array", "items": {
    "type": "object", "properties": {
        "texto": {"type": "string"}, "caja": {"type": "array", "items": {"type": "integer"}},
        "color": {"type": "string"}, "fondo": {"type": "string"},
        "estilo": {"type": "string", "enum": list(ESTILOS)}, "nombre": {"type": "boolean"}},
    "required": ["texto", "caja", "color", "fondo", "estilo", "nombre"]}}}, "required": ["lineas"]}


# ------------------------------------------------------------------------------------------------ utilidades
def _hex(c, defecto=(255, 255, 255)):
    try:
        c = str(c or "").strip().lstrip("#")
        if len(c) == 3:
            c = "".join(x * 2 for x in c)
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) if len(c) == 6 else defecto
    except ValueError:
        return defecto


def _a_hex(rgb):
    return "#%02X%02X%02X" % tuple(int(max(0, min(255, round(x)))) for x in rgb)


def _leer(ruta, t0, t1, fps, ancho, alto):
    """Cuadros RGB (n, alto, ancho, 3) de t0 a t1 a fps, y sus segundos."""
    import numpy as np
    cmd = ["ffmpeg", "-v", "error", "-ss", "%.3f" % max(0.0, t0), "-t", "%.3f" % max(0.05, t1 - t0), "-i", ruta,
           "-vf", "fps=%g,scale=%d:%d" % (fps, ancho, alto), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    r = subprocess.run(cmd, capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA)
    tam = ancho * alto * 3
    n = len(r.stdout) // tam
    if not n:
        return None, []
    a = np.frombuffer(r.stdout[:n * tam], np.uint8).reshape(n, alto, ancho, 3)
    return a, [max(0.0, t0) + i / fps for i in range(n)]


def _tamano(info, ancho):
    w, h = float(info.get("ancho") or 1080), float(info.get("alto") or 1920)
    return ancho, int(round(ancho * h / w / 2.0)) * 2


LADO_IA = 1000


def _preguntar(ruta, t):
    """Las líneas que la IA lee en el cuadro de ese segundo, con su «caja» ya en fracciones del cuadro. MEDIDO: con el
    cuadro 9:16 tal cual, qwen3-vl daba las x corridas (las mide contra el lado largo); metido en un CUADRADO con bordes
    negros, la altura de cada línea sale bien (el ancho lo exagera: lo afinan los píxeles, _afinar)."""
    import base64
    import io
    import vision_ia
    from PIL import Image
    modelo = vision_ia.modelo()
    if not modelo:
        return None
    L = LADO_IA
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % max(0.0, t), "-i", ruta, "-frames:v", "1", "-vf",
                        "scale=%d:%d:force_original_aspect_ratio=decrease" % (L, L), "-f", "image2pipe", "-vcodec", "png",
                        "-"], capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
    if r.returncode != 0 or not r.stdout:
        return None
    img = Image.open(io.BytesIO(r.stdout)).convert("RGB")
    w, h = img.size
    cuad = Image.new("RGB", (L, L), (0, 0, 0))
    ox, oy = (L - w) // 2, (L - h) // 2
    cuad.paste(img, (ox, oy))
    b = io.BytesIO()
    cuad.save(b, "JPEG", quality=92)
    cuerpo = {"model": modelo, "stream": False, "format": FORMATO_LINEAS, "keep_alive": "10m",
              "options": {"temperature": 0, "num_predict": 700, "num_ctx": getattr(vision_ia, "NUM_CTX", 8192)},
              "messages": [{"role": "user", "content": PROMPT_LINEAS, "images": [base64.b64encode(b.getvalue()).decode()]}]}
    for _ in (0, 1):
        try:
            d = json.loads(vision_ia._pedir("/api/chat", cuerpo, timeout=300.0)["message"]["content"])
            out = []
            for x in (d or {}).get("lineas") or []:
                if not isinstance(x, dict):
                    continue
                try:
                    x1, y1, x2, y2 = [float(v) for v in (x.get("caja") or [])[:4]]
                except (TypeError, ValueError):
                    continue
                x["caja"] = [max(0.0, (x1 / 1000 * L - ox) / w), max(0.0, (y1 / 1000 * L - oy) / h),
                             min(1.0, (x2 / 1000 * L - ox) / w), min(1.0, (y2 / 1000 * L - oy) / h)]
                out.append(x)
            return out
        except (ValueError, KeyError, TypeError):
            cuerpo["options"] = dict(cuerpo["options"], seed=7, temperature=0.2)
        except Exception:
            return None
    return None


def _afinar(cuadros, ts, i_lleno, linea, desde=0.0, techo=None, piso=None, sobre=None):
    """La caja y los colores EXACTOS de una línea: en su franja (la altura que dio la IA) se busca el cuadro en que
    aparece (el salto que más cambia la franja y menos el resto del cuadro: un corte o un fundido cambian todo); lo que
    cambió entre el cuadro de antes y el de después son sus letras (y su franja de fondo, si la tiene). De esos píxeles,
    dos colores: si uno llena su rectángulo, es la franja; el otro, la letra. Devuelve dict o None."""
    import cv2
    import numpy as np
    n, H, W = cuadros.shape[:3]
    try:
        x1, y1, x2, y2 = [float(v) for v in linea["caja"]]
    except (KeyError, TypeError, ValueError):
        return None
    if not (0 <= y1 < y2 <= 1.001) or n < 4:
        return None
    alto = y2 - y1
    # (MEDIDO: la IA da la altura de «en un reel» un poco baja) la franja de busqueda va de la linea de arriba ya
    # medida (techo) a la de abajo (piso), con margen
    arriba = y1 - alto * 0.5 if techo is None else max(techo + 0.002, y1 - alto * 0.8)
    abajo = y2 + alto * 0.5 if piso is None else min(piso, y2 + alto * 0.5)
    Y1, Y2 = int(max(0.0, arriba) * H), int(min(1.0, max(abajo, arriba + 0.01)) * H)
    # (1.9.30) sin IA la caja ya sale de los píxeles de la letra: poco margen (con 0,12 entraba una lámpara)
    mx = 0.02 if linea.get("sin_ia") else 0.12
    X1, X2 = int(max(0.0, x1 - mx) * W), int(min(1.0, x2 + mx) * W)
    if Y2 - Y1 < 4 or X2 - X1 < 4:
        return None
    todo = cuadros.astype(np.int16)

    def cambio(ya, yb):
        if yb - ya < 2:
            return np.zeros(n - 1)
        z = todo[:, ya:yb, X1:X2]
        return (np.abs(np.diff(z, axis=0)).sum(-1) > 90).reshape(n - 1, -1).mean(1)
    banda = todo[:, Y1:Y2, X1:X2]
    d_banda = cambio(Y1, Y2)
    # las franjas vecinas (arriba y abajo, del mismo alto): un corte o un fundido las cambia a ellas tambien; un texto
    # que aparece, solo a la suya
    hb = Y2 - Y1
    d_vecinas = np.maximum(cambio(max(0, Y1 - hb), Y1), cambio(Y2, min(H, Y2 + hb)))
    # MEDIDO en la PLANTILLA XV 1: antes del plano (la toma anterior, el destello, el negro) todo cambia y por azar la
    # franja ganaba; solo desde que empieza el plano y con lo de alrededor casi quieto
    lim = max(1, min(n - 1, i_lleno))
    nota = np.where((np.asarray(ts[1:]) >= desde + 0.05) & (d_vecinas < 0.2), d_banda - d_vecinas, -1.0)[:lim]
    tope = float(nota.max()) if len(nota) else -1.0
    if tope < 0.04:                               # no se la ve aparecer
        return None
    # el PRIMER salto fuerte (MEDIDO en «TUS 15»: aparece a 4,4 s y luego cambia de letra hasta 6,3 s con saltos aun
    # mayores; tomar el mayor dejaba como «antes» un cuadro que ya tenia el texto)
    k = int(np.nonzero(nota >= max(0.04, 0.6 * tope))[0][0])
    antes = np.median(banda[max(0, k - 2):k + 1], axis=0)
    # despues: el de los 4 siguientes que mas se aparta de antes (si entra fundiendose, el ya entero)
    cands = list(range(k + 1, min(n, k + 5)))
    j = max(cands, key=lambda c: float(np.abs(banda[c] - antes).sum()))
    despues = banda[j]
    # (MEDIDO en la PLANTILLA XV 1: la camara avanza y la resta tambien dejaba los bordes de la fachada) lo que cambio
    # al aparecer Y sigue igual en el cuadro con todo el texto (2-3 s despues: el fondo ya se movio): sus letras
    lleno = banda[max(j, min(n - 1, i_lleno))]
    m = ((np.abs(despues - antes).sum(-1) > 80) & (np.abs(lleno - despues).sum(-1) < 45)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    if int(m.sum()) < 30:
        return None
    px = despues[m > 0].astype(np.float32)
    k2 = 2 if len(px) >= 60 else 1
    _c, etq, centros = cv2.kmeans(px, k2, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3,
                                  cv2.KMEANS_PP_CENTERS)
    etq = etq.ravel()
    ys, xs = np.nonzero(m)

    def caja_de(sel):
        if sel.sum() < 10:
            return None
        xa, xb = np.percentile(xs[sel], [0.5, 99.5])
        ya, yb = np.percentile(ys[sel], [0.5, 99.5])
        return [(xa + X1) / W, (ya + Y1) / H, (xb + 1 + X1) / W, (yb + 1 + Y1) / H], (xb - xa + 1) * (yb - ya + 1)

    def bordes(sel):
        """Cuanto de los 4 lados de su rectangulo cubre: una FRANJA los toca casi enteros; unas letras, poco
        (MEDIDO: «TUS 15», blanca y gruesa, llenaba el 50 % de su caja y salia como franja)."""
        if sel.sum() < 10:
            return 0.0
        xa, xb = [int(v) for v in np.percentile(xs[sel], [0.5, 99.5])]
        ya, yb = [int(v) for v in np.percentile(ys[sel], [0.5, 99.5])]
        z = np.zeros((yb - ya + 1, xb - xa + 1), bool)
        ok = (xs[sel] >= xa) & (xs[sel] <= xb) & (ys[sel] >= ya) & (ys[sel] <= yb)
        z[ys[sel][ok] - ya, xs[sel][ok] - xa] = True
        if z.shape[0] < 4 or z.shape[1] < 4:
            return 0.0
        lados = [z[:2].any(0).mean(), z[-2:].any(0).mean(), z[:, :2].any(1).mean(), z[:, -2:].any(1).mean()]
        return float(np.mean(lados))

    grupos = []
    for g in range(k2):
        sel = etq == g
        cb = caja_de(sel)
        if cb:
            grupos.append({"sel": sel, "caja": cb[0], "llena": float(sel.sum()) / max(1.0, cb[1]),
                           "n": int(sel.sum()), "color": centros[g], "bordes": bordes(sel)})
    if not grupos:
        return None
    fondo = None
    if len(grupos) == 2:
        a, b = sorted(grupos, key=lambda g_: -g_["llena"])
        # (MEDIDO en «LA FIESTA DE»: la franja amarilla llena el 41 % de su rectangulo, las letras negras el 9 %)
        if a["llena"] > 0.3 and a["bordes"] > 0.6 and a["n"] > 0.35 * (a["n"] + b["n"]) and b["llena"] < a["llena"] * 0.6:
            fondo, letra = a, b
        else:
            letra = max(grupos, key=lambda g_: g_["n"])
    else:
        letra = grupos[0]
    # (MEDIDO: «TUS 15» cambia de letra hasta 2 s despues de aparecer y «en un reel» se escribe: casi no quedaban
    # pixeles quietos) si quedan pocos o la caja es de todo el ancho: por COLOR PURO en el cuadro con todo el texto
    # (blanco puro, o un color vivo y claro), quitando lo que ya era de ese color antes de aparecer (lamparas)
    lc = letra["caja"]
    col = np.asarray(letra["color"], float)
    dudoso = not (col.min() > 190 or col.max() < 70 or col.max() - col.min() > 90)    # ni blanco, ni negro, ni vivo
    if fondo is None and (letra["n"] < 400 or (lc[2] - lc[0]) > 0.85 or dudoso):
        puro = _por_color(banda, antes, max(j, min(n - 1, i_lleno)), linea)
        if puro is not None:
            letra = puro
            letra["caja"] = [(letra["caja"][0] * (X2 - X1) + X1) / W, (letra["caja"][1] * (Y2 - Y1) + Y1) / H,
                             (letra["caja"][2] * (X2 - X1) + X1) / W, (letra["caja"][3] * (Y2 - Y1) + Y1) / H]
    out = {"texto": str(linea.get("texto") or "").strip(),
           "estilo": linea.get("estilo") if linea.get("estilo") in ESTILOS else "normal",
           # con numeros no es un nombre (MEDIDO: la IA marcaba «TUS 15» como nombre)
           "nombre": bool(linea.get("nombre")) and not any(ch.isdigit() for ch in str(linea.get("texto") or "")),
           "color": _a_hex(letra["color"]),
           "caja": [round(v, 4) for v in letra["caja"]], "fondo": "", "caja_fondo": None, "_aparece": k + 1}
    out["forma"] = _forma(banda[max(j, min(n - 1, i_lleno))], out["caja"], out["color"], X1, Y1, W, H)
    if fondo is None and sobre is not None:
        _subir(out, todo[max(j, min(n - 1, i_lleno))], np.median(todo[max(0, k - 2):k + 1], axis=0), sobre, W, H)
    if fondo is not None:
        out["fondo"] = _a_hex(fondo["color"])
        out["caja_fondo"] = [round(v, 4) for v in fondo["caja"]]
        cf = out["caja_fondo"]                    # las letras van DENTRO de su franja
        out["caja"] = [max(out["caja"][0], cf[0]), max(out["caja"][1], cf[1]),
                       min(out["caja"][2], cf[2]), min(out["caja"][3], cf[3])]
        if out["caja"][2] - out["caja"][0] < 0.02 or out["caja"][3] - out["caja"][1] < 0.005:
            out["caja"] = list(cf)
    if linea.get("sin_ia"):
        out["sin_ia"] = True
    return out if out["texto"] or linea.get("sin_ia") else None


FORMA_ALTO = 24


def _tinta(forma):
    """(ax, bx, ay, by): lo que ocupa la tinta de la forma, en fracciones de su caja: desde la fila más llena, las
    filas seguidas con tinta (huecos de hasta 2: la «l» de «reel» sube sola, con 2-3 píxeles por fila); MEDIDO en
    «TUS 15»: 3 filas de abajo vacías la hacían 17 % más alta. None sin forma."""
    import numpy as np
    fm = np.array([[ch == "1" for ch in fila] for fila in (forma or {}).get("bits") or []])
    if not fm.size or fm.sum() < 20:
        return None
    por_fila = fm.sum(1)
    a = b = int(np.argmax(por_fila))
    while any(a - d >= 0 and por_fila[a - d] >= 1 for d in (1, 2, 3)):
        a = next(a - d for d in (1, 2, 3) if a - d >= 0 and por_fila[a - d] >= 1)
    while any(b + d < len(por_fila) and por_fila[b + d] >= 1 for d in (1, 2, 3)):
        b = next(b + d for d in (1, 2, 3) if b + d < len(por_fila) and por_fila[b + d] >= 1)
    cols = np.nonzero(fm[a:b + 1].sum(0) >= 1)[0]
    if not len(cols):
        return None
    return (cols.min() / float(fm.shape[1]), (cols.max() + 1) / float(fm.shape[1]),
            a / float(fm.shape[0]), (b + 1) / float(fm.shape[0]))


def _subir(out, lleno, antes, sobre, W, H):
    """(1.9.30, VISTO en «en un reel»: su «l» sube al lado del «15» y el techo de la línea de arriba la cortaba: caja
    de 40 px de alto con ~75 de verdad, y ninguna cursiva calzaba) estira la caja hacia ARRIBA con los píxeles de SU
    color que no estaban antes de aparecer, pegados a la caja y fuera de la caja de la línea de arriba (sobre)."""
    import numpy as np
    x1, y1, x2, y2 = out["caja"]
    col = np.array([int(out["color"][i:i + 2], 16) for i in (1, 3, 5)], float)
    a, b = max(0, int((x1 - 0.02) * W)), min(W, int((x2 + 0.02) * W))
    top = int(y1 * H)
    c = max(0, top - int((y2 - y1) * H * 1.2))
    if top - c < 2 or b - a < 4:
        return
    z = lleno[c:top, a:b].astype(float)
    m = (np.abs(z - col).sum(-1) < 90) & (np.abs(antes[c:top, a:b].astype(float) - col).sum(-1) >= 90)
    sx1, sx2, sy2 = int((sobre[0] - 0.01) * W) - a, int((sobre[2] + 0.01) * W) - a, int((sobre[3] + 0.004) * H) - c
    m[:max(0, sy2), max(0, sx1):max(0, sx2)] = False
    r = top - c
    while r > 0 and m[r - 1].sum() >= 2:               # filas seguidas con su color, desde la caja hacia arriba
        r -= 1
    if r < top - c - 1:
        out["caja"][1] = round((c + r) / float(H), 4)
        out["forma"] = _forma(lleno, out["caja"], out["color"], 0, 0, W, H)


def _forma(img, caja, color, X1, Y1, W, H):
    """La forma de las letras (pixeles de su color dentro de su caja) en chico: FORMA_ALTO de alto, como filas de 0/1.
    Con ella se elige la fuente que mas se le parece (_mejor_fuente)."""
    import cv2
    import numpy as np
    x1, y1, x2, y2 = caja
    a, b = int(x1 * W) - X1, int(round(x2 * W)) - X1
    c, d = int(y1 * H) - Y1, int(round(y2 * H)) - Y1
    reg = img[max(0, c):max(c + 1, d), max(0, a):max(a + 1, b)].astype(np.int32)
    if reg.shape[0] < 3 or reg.shape[1] < 3:
        return None
    m = (np.sqrt(((reg - np.array(_hex(color), np.int32)) ** 2).sum(-1)) < 70).astype(np.uint8) * 255
    w = max(4, int(round(FORMA_ALTO * reg.shape[1] / float(reg.shape[0]))))
    m = cv2.resize(m, (w, FORMA_ALTO), interpolation=cv2.INTER_AREA) > 100
    return {"w": w, "h": FORMA_ALTO, "bits": ["".join("1" if v else "0" for v in fila) for fila in m]}


def _por_color(banda, antes, i_lleno, linea):
    """Las letras de una linea por su color puro (ver _afinar). Caja en fracciones de la BANDA, o None."""
    import numpy as np
    lleno = banda[i_lleno].astype(np.int32)
    ant = np.asarray(antes, np.int32)
    hb, wb = lleno.shape[:2]

    def masc(img):
        mx, mn = img.max(-1), img.min(-1)
        blanco = (mn > 215) & (mx - mn < 30)
        vivo = (mx > 170) & (mx - mn > 110)
        return blanco, vivo
    import cv2
    b1, v1 = masc(lleno)
    b0, v0 = masc(ant)
    # lo que ya era de ese color antes de aparecer, con margen (la camara se mueve: las lamparas se corren)
    k15 = np.ones((15, 15), np.uint8)
    b0 = cv2.dilate(b0.astype(np.uint8), k15) > 0
    v0 = cv2.dilate(v0.astype(np.uint8), k15) > 0
    mejor = None
    pide_blanco = sum(_hex(linea.get("color"))) > 650
    for nombre, m in (("blanco", b1 & ~b0), ("vivo", v1 & ~v0)):
        if m.sum() < 40:
            continue
        # (MEDIDO en «TUS 15»: 11 471 pixeles blancos puros y unas lamparas sueltas a los lados que hacian la caja de
        # todo el ancho) la linea es la MANCHA CONECTADA mas grande (letras unidas a lo ancho), no todos los pixeles
        # (MEDIDO: «en un reel» en cursiva salia solo «reel») une las palabras de la linea
        une = cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, wb // 9) | 1, 3)))
        nc, lab, st, _c = cv2.connectedComponentsWithStats(une, 8)
        if nc < 2:
            continue
        mayor = 1 + int(np.argmax([int(m[lab == i].sum()) for i in range(1, nc)]))
        m = m & (lab == mayor)
        if m.sum() < 40:
            continue
        ys, xs = np.nonzero(m)
        xa, xb = np.percentile(xs, [0.5, 99.5])
        ya, yb = np.percentile(ys, [0.5, 99.5])
        if (xb - xa) > 0.92 * wb:
            continue
        # un texto es una mancha COMPACTA (llena su caja); luces sueltas no
        compacta = float(m.sum()) / max(1.0, (xb - xa + 1) * (yb - ya + 1))
        nota = compacta * float(m.sum()) ** 0.5 * (1.5 if (nombre == "blanco") == pide_blanco else 1.0)
        if mejor is None or nota > mejor[0]:
            mejor = (nota, m, [xa / wb, ya / hb, (xb + 1) / wb, (yb + 1) / hb])
    if mejor is None:
        return None
    return {"caja": mejor[2], "n": int(mejor[1].sum()), "color": np.median(lleno[mejor[1]], axis=0), "llena": 0.0}


def _presencia(cuadros, cap):
    """Cuánto de la línea se ve en cada cuadro (píxeles de su color dentro de su caja), sin normalizar."""
    import numpy as np
    n, H, W = cuadros.shape[:3]
    con_fondo = bool(cap.get("fondo") and cap.get("caja_fondo"))
    x1, y1, x2, y2 = cap["caja_fondo"] if con_fondo else cap["caja"]
    X1, X2 = int(x1 * W), max(int(x1 * W) + 1, int(round(x2 * W)))
    Y1, Y2 = int(y1 * H), max(int(y1 * H) + 1, int(round(y2 * H)))
    col = np.array(_hex(cap["fondo"] if con_fondo else cap["color"]), np.int32)
    reg = cuadros[:, Y1:Y2, X1:X2].astype(np.int32)
    return (np.sqrt(((reg - col) ** 2).sum(-1)) < 60).reshape(n, -1).sum(1).astype(float)


def _tiempos(cuenta, ts, i_lleno):
    """(ini, fin, entra, sale, parpadeo) de una línea por su presencia cuadro a cuadro."""
    import numpy as np
    c = np.asarray(cuenta, float)
    base = float(np.percentile(c, 5))
    lleno = max(float(c[i_lleno]), float(np.percentile(c, 90)))
    if lleno - base < 8:
        return None
    r = np.clip((c - base) / (lleno - base), 0, 1.5)
    dentro = r >= 0.5
    a = b = i_lleno
    while a > 0 and (dentro[a - 1] or (a > 1 and dentro[a - 2])):
        a -= 1
    while b < len(r) - 1 and (dentro[b + 1] or (b < len(r) - 2 and dentro[b + 2])):
        b += 1
    paso = ts[1] - ts[0] if len(ts) > 1 else 1.0 / FPS_MEDIR
    # lo que tarda en entrar / salir: de 0,1 a 0,9 de su presencia
    i0 = a
    while i0 > 0 and r[i0 - 1] > 0.1:
        i0 -= 1
    i9 = a
    while i9 < b and r[i9] < 0.9:
        i9 += 1
    j9 = b
    while j9 > a and r[j9] < 0.9:
        j9 -= 1
    j0 = b
    while j0 < len(r) - 1 and r[j0 + 1] > 0.1:
        j0 += 1
    entra = max(0.0, (i9 - i0) * paso)
    sale = max(0.0, (j0 - j9) * paso)
    # parpadeo: al entrar, la presencia sube y baja varias veces (cambia de letra)
    k = r[a:min(b, a + int(1.0 / paso)) + 1]
    cruces = int(np.sum(np.abs(np.diff((k > 0.75).astype(int)))))
    parpadeo = bool(len(k) >= 6 and (cruces >= 3 or float(np.std(k)) > 0.28))
    return ts[a], ts[b] + paso, round(entra, 2), round(sale, 2), parpadeo


# ------------------------------------------------------------------------------------------------ sin IA
def _cajas_por_pixeles(cuadros):
    """(1.9.30, la persona: «debe funcionar en LOCAL el análisis de las plantillas»; VISTO: con DaVinci abierto Gemma
    no cabe en la tarjeta y sin IA no se medía ni un caption) Las líneas de texto PUESTAS en un plano, solo con los
    píxeles: lo que se queda QUIETO mientras el fondo se mueve (o, con la cámara quieta, lo que aparece y se queda),
    con bordes fuertes, en franjas anchas y bajas. Devuelve cajas [x1, y1, x2, y2] en fracciones."""
    import cv2
    import numpy as np
    n, H, W = cuadros.shape[:3]
    if n < 4:
        return []
    f = cuadros.astype(np.int16)
    gris = [cv2.cvtColor(c, cv2.COLOR_RGB2GRAY) for c in cuadros]

    def con_bordes(g):
        b = cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)) > 90
        return cv2.dilate(b.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    # (MEDIDO en la XV 1: quieto en pantalla solo, también lo es el fondo cuando la cámara va lenta) cada cuadro contra
    # el de ~0,5 s después ALINEADO con la cámara (ECC afín): el fondo queda en su sitio y el texto puesto, que no se
    # mueve con ella, no; texto = quieto en pantalla Y fuera de sitio al seguir a la cámara
    k = 4
    votos = np.zeros((H, W), np.int16)
    pares = 0
    esquinas = np.array([[0, 0, 1], [W, 0, 1], [0, H, 1], [W, H, 1]], np.float32).T
    for t in range(0, n - k, 2):
        A = np.eye(2, 3, dtype=np.float32)
        try:
            _cc, A = cv2.findTransformECC(gris[t + k].astype(np.float32), gris[t].astype(np.float32), A,
                                          cv2.MOTION_AFFINE, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 50, 1e-4),
                                          None, 3)
        except cv2.error:
            continue
        mueve = float(np.abs((A @ esquinas) - esquinas[:2]).mean())
        if mueve < 1.5:                             # la camara casi no se movio: este par no dice nada
            continue
        movido = cv2.warpAffine(cuadros[t], A, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                borderMode=cv2.BORDER_REPLICATE).astype(np.int16)
        quieto = np.abs(f[t + k] - f[t]).sum(-1) < 24
        fuera = np.abs(f[t + k] - movido).sum(-1) > 45
        votos += (quieto & fuera & con_bordes(gris[t + k])).astype(np.int16)
        pares += 1
    if pares >= 2:
        cand = (votos >= 2) & (votos >= 0.2 * pares)
    else:                                           # camara quieta: lo que aparece en el plano y se queda
        quieto = (np.abs(np.diff(f, axis=0)).sum(-1) < 18).mean(0)
        fin = np.median(cuadros[-max(2, n // 3):], axis=0).astype(np.uint8)
        ini = np.median(cuadros[:2], axis=0)
        cand = (np.abs(fin.astype(np.int16) - ini.astype(np.int16)).sum(-1) > 60) & (quieto > 0.8) &             con_bordes(cv2.cvtColor(fin, cv2.COLOR_RGB2GRAY))
    m = cv2.morphologyEx(cand.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, max(3, int(W * 0.08))), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    nn, _e, est, _c = cv2.connectedComponentsWithStats(m, 8)
    trozos = []
    for k in range(1, nn):
        x, y, w, h, area = [int(v) for v in est[k]]
        sub = cand[y:y + h, x:x + w]
        if not sub.any():
            continue
        # (MEDIDO: «LA FIESTA DE» y «TUS 15» salían juntas) una línea por cada tramo de filas con tinta
        prof = sub.mean(1)
        hay = prof >= 0.15 * float(prof.max())
        r = 0
        while r < h:
            if not hay[r]:
                r += 1
                continue
            r2 = r
            while r2 + 1 < h and (hay[r2 + 1] or (r2 + 2 < h and hay[r2 + 2])):
                r2 += 1
            cols = np.nonzero(sub[r:r2 + 1].any(0))[0]
            if len(cols):
                trozos.append([x + int(cols.min()), y + r, x + int(cols.max()) + 1, y + r2 + 1])
            r = r2 + 1
    # lo de la misma fila con poco hueco es la misma línea («TUS» y «15»)
    trozos.sort(key=lambda b: (b[1], b[0]))
    juntas = []
    for b in trozos:
        for j in juntas:
            solape = min(j[3], b[3]) - max(j[1], b[1])
            if solape > 0.5 * min(j[3] - j[1], b[3] - b[1]) and max(j[0], b[0]) - min(j[2], b[2]) < 0.12 * W:
                j[:] = [min(j[0], b[0]), min(j[1], b[1]), max(j[2], b[2]), max(j[3], b[3])]
                break
        else:
            juntas.append(list(b))
    cajas = []
    for x1, y1, x2, y2 in juntas:
        w, h = x2 - x1, y2 - y1
        lleno = float(cand[y1:y2, x1:x2].mean()) if w and h else 0.0
        if 0.012 * H <= h <= 0.2 * H and w >= 0.08 * W and w >= 1.2 * h and lleno >= 0.12:
            cajas.append([x1 / float(W), y1 / float(H), x2 / float(W), y2 / float(H), lleno * w * h])
    return cajas


def _puro(rgb):
    """¿Color de letra puesta en la edición? blanco limpio o un color vivo y claro (MEDIDO: los falsos eran grises)."""
    return min(rgb) >= 236 or (max(rgb) - min(rgb) >= 100 and max(rgb) >= 150)


def _de_la_ia(cuadros, i_lleno, linea, W, H):
    """(5-dic, MEDIDO en las BODA de fábrica: la IA leía «O dia do sim / + Thais & Leo» y «ISABELLA & ETHAN», pero el
    título ya estaba al empezar el plano —entra con el corte— y _afinar no lo veía aparecer: 0 captions y salía el
    título del pack) la línea con la caja de la IA: los píxeles del color que ella dijo, en el cuadro lleno."""
    import numpy as np
    x1, y1, x2, y2 = [float(v) for v in linea["caja"]]
    X1, X2 = int(max(0.0, x1 - 0.01) * W), int(min(1.0, x2 + 0.01) * W)
    Y1, Y2 = int(max(0.0, y1 - 0.005) * H), int(min(1.0, y2 + 0.005) * H)
    if X2 - X1 < 8 or Y2 - Y1 < 4:
        return None
    reg = cuadros[i_lleno, Y1:Y2, X1:X2].astype(np.int32)
    col = np.array(_hex(linea.get("color")), np.int32)
    m = np.sqrt(((reg - col) ** 2).sum(-1)) < 60
    if int(m.sum()) < 30 or float(m.mean()) > 0.6:      # nada de su color, o es todo de su color (cielo, pared)
        return None
    ys, xs = np.nonzero(m)
    xa, xb = np.percentile(xs, [0.5, 99.5])
    ya, yb = np.percentile(ys, [0.5, 99.5])
    texto = str(linea.get("texto") or "").strip()
    out = {"texto": texto, "estilo": linea.get("estilo") if linea.get("estilo") in ESTILOS else "normal",
           "nombre": bool(linea.get("nombre")) and not any(ch.isdigit() for ch in texto),
           "color": _a_hex(np.median(reg[m], axis=0)),
           "caja": [round((X1 + xa) / W, 4), round((Y1 + ya) / H, 4), round((X1 + xb + 1) / W, 4),
                    round((Y1 + yb + 1) / H, 4)], "fondo": "", "caja_fondo": None, "_aparece": 0, "de_la_ia": True}
    out["forma"] = _forma(cuadros[i_lleno], out["caja"], out["color"], 0, 0, W, H)
    return out if texto else None


def _afinar_sin_ia(cuadros, ts, i_lleno, linea, techo=None):
    """(1.9.30, MEDIDO en la PLANTILLA HORIZONTAL 1: «MI QUINCEAÑERO: Damaris» entra con un fundido lento y _afinar no
    hallaba su salto) La línea que vieron los píxeles, sin buscar cuándo aparece: alrededor del momento lleno, los
    píxeles QUIETOS de su caja; de sus colores (k-means de 3) el puro con más píxeles es la letra."""
    import cv2
    import numpy as np
    n, H, W = cuadros.shape[:3]
    x1, y1, x2, y2 = [float(v) for v in linea["caja"]]
    al = y2 - y1
    X1, X2 = int(max(0.0, x1 - 0.01) * W), int(min(1.0, x2 + 0.01) * W)
    Y1, Y2 = int(max(0.0, y1 - al * 0.2) * H), int(min(1.0, y2 + al * 0.2) * H)
    if techo is not None:                          # no se come la línea de arriba («MI QUINCEAÑERO:» sobre «Damaris»)
        Y1 = max(Y1, int(techo * H) + 1)
    if X2 - X1 < 8 or Y2 - Y1 < 4:
        return None
    ven = cuadros[max(0, i_lleno - 4):min(n, i_lleno + 5), Y1:Y2, X1:X2].astype(np.float32)
    if len(ven) < 3:
        return None
    quieto = ven.std(0).sum(-1) < 12
    lleno = np.median(ven, axis=0)
    px = lleno[quieto]
    if len(px) < 40:
        return None
    _c, etq, centros = cv2.kmeans(px.astype(np.float32), 3, None,
                                  (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3, cv2.KMEANS_PP_CENTERS)
    etq = etq.ravel()
    mejor = None
    for g in range(3):
        col = [int(v) for v in centros[g]]
        cuantos = int((etq == g).sum())
        if _puro(col) and cuantos >= 30 and (mejor is None or cuantos > mejor[1]):
            mejor = (g, cuantos, col)
    if mejor is None:
        return None
    m = np.zeros(quieto.shape, bool)
    m[quieto] = etq == mejor[0]
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
    ys, xs = np.nonzero(m)
    if len(xs) < 30:
        return None
    xa, xb = np.percentile(xs, [0.5, 99.5])
    ya, yb = np.percentile(ys, [0.5, 99.5])
    texto = str(linea.get("texto") or "").strip()
    out = {"texto": texto, "estilo": linea.get("estilo") if linea.get("estilo") in ESTILOS else "normal",
           "nombre": bool(linea.get("nombre")) and not any(ch.isdigit() for ch in texto), "sin_ia": True,
           "color": _a_hex(mejor[2]),
           "caja": [round((X1 + xa) / W, 4), round((Y1 + ya) / H, 4), round((X1 + xb + 1) / W, 4),
                    round((Y1 + yb + 1) / H, 4)], "fondo": "", "caja_fondo": None, "_aparece": 0}
    out["forma"] = _forma(cuadros[i_lleno], out["caja"], out["color"], 0, 0, W, H)
    # las letras siguen idénticas en ±1 s mientras lo de alrededor cambia (la cámara, la gente); una pared blanca con
    # la cámara casi quieta no cambia ni lo uno ni lo otro
    largo = cuadros[max(0, i_lleno - 8):min(n, i_lleno + 9), Y1:Y2, X1:X2].astype(np.float32)   # ±0,5 s
    anillo = (cv2.dilate(m.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0) & ~(
        cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    sd = largo.std(0).sum(-1)
    quietas = float(np.median(sd[m]))
    mueve = float(np.median(sd[anillo])) if anillo.any() else 0.0
    # trazos: las letras son finas para su alto; el cielo o una ventana quemada son manchas gruesas
    sub = m[int(ya):int(yb) + 1, int(xa):int(xb) + 1].astype(np.uint8)
    grosor = 2.0 * float(np.percentile(cv2.distanceTransform(sub, cv2.DIST_L2, 3)[sub > 0], 95)) if sub.any() else 99.0
    # MEDIDO (HORIZONTAL 1, DESCARGA 1, 1-dic): títulos de verdad 6,8-7,1 quietas y 98-113 alrededor; los falsos se
    # movían (> 20), o eran una pared o un vitral quemados (0,7: sin nada de ruido) o el cielo (mancha gruesa)
    if not (1.5 <= quietas <= 12.0 and mueve >= 2.5 * quietas + 20 and grosor <= 0.35 * sub.shape[0]
            and float(sub.mean()) <= 0.6):
        return None
    return out


def _grupos_sin_ia(info, ruta):
    """[(a, b, lineas)]: los planos con texto puesto (por píxeles, _cajas_por_pixeles), juntando los seguidos cuyas
    líneas se tocan; un logo que está en la mitad de los planos o más no cuenta. lineas = las de la IA sin texto."""
    planos = info.get("planos") or []
    W, H = _tamano(info, 216)
    por_plano = []
    for pl in planos:
        a, d = float(pl["ini"]), float(pl["dur"])
        if d < 0.5:
            por_plano.append((a, a + d, []))
            continue
        cu, _ts = _leer(ruta, a + 0.05, a + d - 0.05, 8, W, H)
        por_plano.append((a, a + d, _cajas_por_pixeles(cu) if cu is not None else []))

    def toca(c1, c2):
        return c1[0] < c2[2] and c2[0] < c1[2] and c1[1] < c2[3] and c2[1] < c1[3]

    def iou(c1, c2):
        i = max(0.0, min(c1[2], c2[2]) - max(c1[0], c2[0])) * max(0.0, min(c1[3], c2[3]) - max(c1[1], c2[1]))
        u = (c1[2] - c1[0]) * (c1[3] - c1[1]) + (c2[2] - c2[0]) * (c2[3] - c2[1]) - i
        return i / u if u > 0 else 0.0
    if len(planos) >= 6:                            # el logo de la cuenta: en el mismo sitio en casi todo
        sacar = []
        for _a, _b, cs in por_plano:
            for c in cs:
                if sum(1 for _x, _y, os_ in por_plano if any(toca(c, o) for o in os_)) >= 0.5 * len(por_plano):
                    sacar.append(c)
        por_plano = [(a, b, [c for c in cs if c not in sacar]) for a, b, cs in por_plano]
    grupos = []
    for a, b, cs in por_plano:
        if not cs:
            continue
        fuerza = sum(c[4] for c in cs)
        # el mismo texto sigue en el plano de despues (MEDIDO: el final de un fundido de texto caia en el siguiente
        # plano y el grupo se medía cuando ya no estaba): se junta solo si se parecen de verdad
        if grupos and a - grupos[-1][1] < 0.15 and any(iou(c, o) > 0.4 for c in cs for o in grupos[-1][2]):
            g = grupos[-1]
            g[1] = b
            if fuerza > g[4]:
                g[3], g[4] = (a, b), fuerza
            for c in cs:
                if not any(toca(c, o) for o in g[2]):
                    g[2].append(c)
        else:
            grupos.append([a, b, list(cs), (a, b), fuerza])
    return [(a, b, [{"texto": "", "estilo": "normal", "nombre": False, "sin_ia": True, "lleno": fuerte,
                     "caja": [max(0.0, c[0] - 0.01), max(0.0, c[1] - (c[3] - c[1]) * 0.1),
                              min(1.0, c[2] + 0.01), min(1.0, c[3] + (c[3] - c[1]) * 0.1)]} for c in cs])
            for a, b, cs, fuerte, _f in grupos]


def _cortes_por_filas(img, caja, m):
    """Dónde partir una caja en m líneas: las m-1 filas con menos tinta de color puro (lejos de los bordes y entre
    sí). En fracciones del cuadro."""
    import numpy as np
    H, W = img.shape[:2]
    x1, y1, x2, y2 = caja
    Y1, Y2, X1, X2 = int(y1 * H), int(round(y2 * H)), int(x1 * W), int(round(x2 * W))
    reg = img[Y1:Y2, X1:X2].astype(np.int16)
    if reg.shape[0] < 3 * m or reg.shape[1] < 4:
        return [y1 + (y2 - y1) * (i + 1) / m for i in range(m - 1)]
    puro = (reg.min(-1) >= 225) | ((reg.max(-1) - reg.min(-1) >= 90) & (reg.max(-1) >= 150))
    prof = np.convolve(puro.mean(1), np.ones(3) / 3.0, mode="same")
    n = len(prof)
    cortes = []
    for _ in range(m - 1):
        mejor = None
        for r in range(int(n * 0.12), int(n * 0.88)):
            if any(abs(r - c) < n * 0.15 for c in cortes):
                continue
            if mejor is None or prof[r] < prof[mejor]:
                mejor = r
        if mejor is None:
            break
        cortes.append(mejor)
    return sorted(y1 + (c + 0.5) / float(n) * (y2 - y1) for c in cortes)


def _juntar(pix, ia, img=None):
    """Las líneas de los píxeles con el texto que lee la IA. MEDIDO en la XV 1: las alturas de la IA vienen corridas
    (le tocaba «TUS 15» a la línea amarilla), así que sus cajas se llevan antes al rango que cubren los píxeles del
    grupo (de arriba de la primera a abajo de la última, en alto y en ancho). A cada línea de los píxeles, la de la IA
    que cae a su altura; si caen dos o más (MEDIDO en la HORIZONTAL 1: «MI QUINCEAÑERO:» y «Damaris» en una caja), se
    parte entre ellas."""
    cajas = []
    for l in ia:
        try:
            cajas.append(([float(v) for v in l["caja"]], l))
        except (KeyError, TypeError, ValueError):
            pass
    if not pix or not cajas:
        return [dict(p, texto="") for p in pix]
    P = [min(p["caja"][0] for p in pix), min(p["caja"][1] for p in pix),
         max(p["caja"][2] for p in pix), max(p["caja"][3] for p in pix)]
    I = [min(c[0] for c, _l in cajas), min(c[1] for c, _l in cajas),
         max(c[2] for c, _l in cajas), max(c[3] for c, _l in cajas)]

    def llevar(v, eje):
        a, b, c, d = (I[eje], I[eje + 2], P[eje], P[eje + 2])
        return c + (v - a) * (d - c) / (b - a) if b - a > 1e-6 else v
    ia_n = [([llevar(c[0], 0), llevar(c[1], 1), llevar(c[2], 0), llevar(c[3], 1)], l) for c, l in cajas]
    # cada línea de la IA va a UNA caja de los píxeles: la de centro más cerca en alto (MEDIDO en la XV 1: «TUS 15»
    # caía también en la caja de «LA FIESTA DE» y la partía)
    de = {}
    for k, ((a1, b1, a2, b2), l) in enumerate(ia_n):
        cy = (b1 + b2) / 2.0
        cerca = [(abs(cy - (p["caja"][1] + p["caja"][3]) / 2.0), j) for j, p in enumerate(pix)
                 if p["caja"][1] - 0.25 * (p["caja"][3] - p["caja"][1]) <= cy <= p["caja"][3] + 0.25 * (p["caja"][3] - p["caja"][1])
                 and min(p["caja"][2], a2) - max(p["caja"][0], a1) > 0]
        if cerca:
            de.setdefault(min(cerca)[1], []).append(k)
    out = []
    for j, p in enumerate(pix):
        x1, y1, x2, y2 = p["caja"]
        ms = [(ia_n[k][0][1], ia_n[k][0][3], ia_n[k][1]) for k in sorted(de.get(j, []))]
        if not ms:
            out.append(dict(p, texto=""))
            continue
        # (MEDIDO en la HORIZONTAL 1: la IA leía «MI QUINCEAÑERO:» y «Damaris» bien, pero la caja de «Damaris» le
        # salía de arriba abajo del cuadro) se parte por las filas con menos tinta, y las líneas van en su ORDEN
        partes = _cortes_por_filas(img, p["caja"], len(ms)) if img is not None and len(ms) > 1 else None
        for i, (b1, b2, l) in enumerate(ms):
            arriba = y1 if i == 0 else max(y1, (ms[i - 1][1] + b1) / 2.0)
            abajo = y2 if i == len(ms) - 1 else min(y2, (b2 + ms[i + 1][0]) / 2.0)
            if partes and len(partes) == len(ms) - 1:
                arriba = y1 if i == 0 else partes[i - 1]
                abajo = y2 if i == len(ms) - 1 else partes[i]
            out.append(dict(p, caja=[x1, arriba, x2, abajo], texto=str(l.get("texto") or "").strip(),
                            estilo=l.get("estilo") or "normal", nombre=bool(l.get("nombre"))))
    return sorted(out, key=lambda l: float(l["caja"][1]))


def _leer_texto(ruta, info, cap):
    """(1.9.30, sin la IA grande) El texto de una línea con el lector local (analisis/ocr_local.py, PP-OCRv5): en dos
    momentos de su vida, sobre la imagen tal cual y sobre sus letras limpias (negro sobre blanco); gana la lectura más
    segura. (texto, confianza)."""
    import ocr_local
    if not ocr_local.disponible():
        return "", 0.0
    W, H = _tamano(info, 1080)
    x1, y1, x2, y2 = cap["caja"]
    a = 0.15 * (y2 - y1)
    mejor = ("", 0.0)
    for fr in (0.85, 0.6):
        t = float(cap["ini"]) + (float(cap["fin"]) - float(cap["ini"])) * fr
        cu, _ts = _leer(ruta, t, t + 0.05, 30, W, H)
        if cu is None:
            continue
        reg = cu[0][max(0, int((y1 - a) * H)):int((y2 + a) * H), max(0, int((x1 - 0.02) * W)):int((x2 + 0.02) * W)]
        if reg.size == 0:
            continue
        for lectura in (ocr_local.leer(reg), ocr_local.leer_mascara(_alfa(reg, _hex(cap["color"])))):
            if lectura[0] and lectura[1] > mejor[1]:
                mejor = lectura
    return mejor


IA_PLANTILLA_LIBRE_GB = 9.3                         # Gemma 4 E4B: MEDIDO 9,0 GB (vision_ia)


def _ia_para_plantilla(vision_ia):
    """(1.9.30, la persona: «debe funcionar en local el análisis de las plantillas tal cual») Sin la IA solo por el
    margen de memoria (MEDIDO: con DaVinci abierto quedaban 9,9 GB libres y el programa pide 10 para Gemma, que usa
    9,0): para este análisis corto, una vez por plantilla, se la deja entrar con IA_PLANTILLA_LIBRE_GB en una tarjeta
    grande. Sin ella el nombre de la plantilla («Damaris») no se reconoce y saldría tal cual. True si quedó."""
    import rendimiento
    try:
        if os.environ.get("TRAILER_IA_GRANDE", "").strip() in ("0", "1") or rendimiento.liviano():
            return False
        libre = rendimiento.vram_libre_gb()
        if rendimiento.vram_cuda_gb() < rendimiento.GRANDE_MIN_GB or libre is None or libre < IA_PLANTILLA_LIBRE_GB:
            return False
        os.environ["TRAILER_IA_GRANDE"] = "1"
        try:
            vision_ia._estado["probado"] = 0.0
            return bool(vision_ia.modelo())
        finally:
            os.environ.pop("TRAILER_IA_GRANDE", None)
    except Exception:
        return False


# ------------------------------------------------------------------------------------------------ medir
def medir_captions(info, ruta, log=print):
    """Mide los captions de la referencia (ver arriba). Devuelve cuántas líneas. Sin la IA (DaVinci ocupa la tarjeta,
    o un equipo sin tarjeta grande) las líneas salen de los píxeles (_grupos_sin_ia), sin leer su texto: se replican
    con el recorte de la referencia (recortar_captions)."""
    import vision_ia
    if info.get("captions_a_mano"):
        # (5-dic, la persona: «los captions verticales no están bien… mejora todas las plantillas») las BODA de fábrica
        # traen sus líneas revisadas a mano (texto, caja, letra y tiempos; ninguna si la referencia no trae texto de
        # edición): no se vuelven a medir encima
        info["captions_v"] = CAPTIONS_V
        info["captions_sin_ia"] = False
        return len(info.get("captions") or [])
    planos = info.get("planos") or []
    forzada = False
    con_ia = bool(vision_ia.modelo())
    if not con_ia:
        con_ia = forzada = _ia_para_plantilla(vision_ia)
    # (1.9.30, MEDIDO en la HORIZONTAL 1 y la XV 1) las cajas, colores y tiempos de los PÍXELES salían mejor que
    # con las cajas de la IA (los títulos que entran fundiéndose): los grupos salen de los píxeles y la IA, si está,
    # solo LEE cada línea (texto, estilo, si es el nombre); los planos con título de la IA que los píxeles no vieron
    # (un título que entra con zoom, «WEDDING» de DESCARGA 2) van como antes
    grupos = [list(g) for g in _grupos_sin_ia(info, ruta)]
    if con_ia:
        for g in grupos:
            g[2][0]["_leer"] = True
        for pl in planos:
            if not pl.get("titulo"):
                continue
            a, b = float(pl["ini"]), float(pl["ini"]) + float(pl["dur"])
            if any(a < g[1] and g[0] < b for g in grupos):
                continue
            ult = grupos[-1] if grupos and grupos[-1][2] is None else None
            if ult is not None and a - ult[1] < 0.15:
                ult[1] = b
            else:
                grupos.append([a, b, None])
        grupos.sort(key=lambda g: g[0])
    dur = float(info.get("dur") or 0)
    lineas = []
    for a, b, sin_ia in grupos:
        t_lleno = a + (b - a) * 0.75
        if sin_ia:                                  # en el plano donde más texto se vio
            fa, fb = sin_ia[0]["lleno"]
            t_lleno = fa + (fb - fa) * 0.75
        W, H = _tamano(info, 540)
        t0, t1 = max(0.0, a - MARGEN_S), min(dur or b + MARGEN_S, b + MARGEN_S)
        cuadros, ts = _leer(ruta, t0, t1, FPS_MEDIR, W, H)
        if cuadros is None or len(ts) < 4:
            continue
        i_lleno = min(range(len(ts)), key=lambda i: abs(ts[i] - t_lleno))
        if sin_ia and sin_ia[0].get("_leer"):        # las de los píxeles, con lo que lee la IA
            # (MEDIDO en la HORIZONTAL 1: una vez leía «MI QUINCEAÑERO:» y «Damaris», otra solo «Damaris») se le
            # pregunta en dos momentos y se junta lo que lea
            leidas = list(_preguntar(ruta, t_lleno) or [])
            fa, fb = sin_ia[0]["lleno"]
            vistas = {"".join(ch for ch in str(l.get("texto") or "").lower() if ch.isalnum()) for l in leidas}
            for l in _preguntar(ruta, fa + (fb - fa) * 0.5) or []:
                clave = "".join(ch for ch in str(l.get("texto") or "").lower() if ch.isalnum())
                if clave and clave not in vistas:
                    vistas.add(clave)
                    leidas.append(l)
            leidas.sort(key=lambda l: (float(l["caja"][1]) + float(l["caja"][3])) / 2.0 if l.get("caja") else 0.0)
            pedidas = _juntar(sin_ia, leidas, cuadros[i_lleno])
        else:
            pedidas = sin_ia if sin_ia is not None else _preguntar(ruta, t_lleno)
        if not pedidas:
            continue
        pedidas.sort(key=lambda x: float(x["caja"][1]))
        techo = sobre = None
        for i_ln, ln in enumerate(pedidas):
            piso = float(pedidas[i_ln + 1]["caja"][3]) if i_ln + 1 < len(pedidas) else None
            cap = _afinar(cuadros, ts, i_lleno, ln, a, techo, piso, sobre)
            if cap is None and not ln.get("sin_ia") and str(ln.get("texto") or "").strip():
                # (5-dic) la IA la leyó pero no se la vio aparecer (ya estaba al empezar el plano): los píxeles quietos
                # de su caja y, si no, su color dentro de la caja de la IA (_de_la_ia)
                for fr in (0.5, 0.75, 0.3):
                    i2 = min(range(len(ts)), key=lambda i: abs(ts[i] - (a + (b - a) * fr)))
                    cap = _afinar_sin_ia(cuadros, ts, i2, ln, techo)
                    if cap is not None:
                        cap.pop("sin_ia", None)
                        break
                if cap is None:
                    cap = _de_la_ia(cuadros, i_lleno, ln, W, H)
            if ln.get("sin_ia"):
                # sin IA: si _afinar no halló la línea, o se fue lejos de lo que vieron los píxeles, o no es de color
                # puro, la vía directa (_afinar_sin_ia)
                c0 = ln["caja"]
                ok = cap is not None and (cap.get("fondo") or _puro(_hex(cap["color"]))) and                     min(cap["caja"][2], c0[2]) - max(cap["caja"][0], c0[0]) > 0.3 * (c0[2] - c0[0]) and                     min(cap["caja"][3], c0[3]) - max(cap["caja"][1], c0[1]) > 0.3 * (c0[3] - c0[1])
                if not ok:
                    # (MEDIDO en DESCARGA 2: «WEDDING» dura 1,2 s y al 75 % del plano ya se iba) en otros momentos
                    fa, fb = ln.get("lleno") or (a, b)
                    cap = None
                    for fr in (0.75, 0.6, 0.45, 0.3, 0.9):
                        i2 = min(range(len(ts)), key=lambda i: abs(ts[i] - (fa + (fb - fa) * fr)))
                        cap = _afinar_sin_ia(cuadros, ts, i2, ln, techo)
                        if cap is not None:
                            break
                    if cap is None and str(ln.get("texto") or "").strip():
                        # (5-dic, MEDIDO en BODA 14: los píxeles vieron «O dia do sim / + Thais & Leo» y la IA los
                        # leyó, pero el título se mueve y no pasaba la prueba de letras quietas) leída por la IA: va
                        cap = _de_la_ia(cuadros, i_lleno, ln, W, H)
            if cap is not None:
                techo = max(cap["caja"][3], (cap.get("caja_fondo") or cap["caja"])[3])
                c_a, c_f = cap["caja"], cap.get("caja_fondo") or cap["caja"]
                sobre = [min(c_a[0], c_f[0]), min(c_a[1], c_f[1]), max(c_a[2], c_f[2]), max(c_a[3], c_f[3])]
            if cap is None:
                continue
            if cap.get("sin_ia") and ((cap["caja"][2] - cap["caja"][0]) < 0.06 or (cap["caja"][3] - cap["caja"][1]) < 0.008
                                      or cap["caja"][0] < 0.01 or cap["caja"][2] > 0.99):
                continue                           # (sin IA) una mancha chica, o pegada al borde (fondo), no es caption
            if cap.get("sin_ia") and not cap.get("fondo"):
                # (MEDIDO en DESCARGA 1: 6 falsos, todos grises claros de la iglesia, #B1ABB0-#F2E1E4; los de verdad de
                # la XV 1: #FCFBFA, #EDC320 y negro sobre franja) sin IA, solo letra de color PURO
                if not _puro(_hex(cap["color"])):   # (tampoco negro sin franja: eran sombras y pelo)
                    continue
            tt = _tiempos(_presencia(cuadros, cap), ts, i_lleno)
            aparece = ts[min(len(ts) - 1, cap["_aparece"])]
            if tt is None:                 # no se le ve cambiar (raro): desde que aparece hasta el final del grupo
                tt = (aparece, b, 0.0, 0.0, False)
            elif tt[4] and aparece < tt[0]:   # parpadea: entra desde el primer salto (MEDIDO «TUS 15»: 4,4 s, no 5,6)
                tt = (aparece, tt[1], 0.0, tt[3], True)
            if not cap.get("texto"):
                # (1.9.30) sin la IA grande la lee el lector local: el texto y si es el NOMBRE (se cambia por el del
                # evento; sin esto se copiaba «Damaris» tal cual)
                cap["ini"], cap["fin"] = round(tt[0], 3), round(tt[1], 3)
                try:
                    import ocr_local
                    texto, conf = _leer_texto(ruta, info, cap)
                    if texto and conf >= 0.6:
                        cap["texto"], cap["nombre"], cap["texto_ocr"] = texto, ocr_local.es_nombre(texto), round(conf, 2)
                    # (MEDIDO en la HORIZONTAL 1, sin IA: «MI QUINCEAÑERO:» y «Damaris» en UNA caja, leída «Damaris»:
                    # como nombre se perdía la frase) un nombre en una caja alta se prueba partido en dos
                    if cap.get("nombre") and (cap["caja"][3] - cap["caja"][1]) > 0.06:
                        corte = _cortes_por_filas(cuadros[i_lleno], cap["caja"], 2)
                        if len(corte) == 1:
                            arriba = dict(cap, caja=[cap["caja"][0], cap["caja"][1], cap["caja"][2], corte[0]])
                            abajo = dict(cap, caja=[cap["caja"][0], corte[0], cap["caja"][2], cap["caja"][3]])
                            ta, ca = _leer_texto(ruta, info, arriba)
                            tb, cb = _leer_texto(ruta, info, abajo)
                            if ta and tb and ca >= 0.6 and cb >= 0.6 and not ocr_local.es_nombre(ta)                                     and ocr_local.es_nombre(tb):
                                arriba.update(texto=ta, nombre=False, texto_ocr=round(ca, 2), forma=_forma(
                                    cuadros[i_lleno], arriba["caja"], cap["color"], 0, 0, W, H))
                                abajo.update(texto=tb, nombre=True, texto_ocr=round(cb, 2), forma=_forma(
                                    cuadros[i_lleno], abajo["caja"], cap["color"], 0, 0, W, H))
                                arriba["ini"], arriba["fin"], arriba["entra"], arriba["sale"], arriba["parpadeo"] =                                     round(tt[0], 3), round(tt[1], 3), tt[2], tt[3], tt[4]
                                arriba.pop("_aparece", None)
                                lineas.append(arriba)
                                cap = abajo
                except Exception:
                    pass
            cap["ini"], cap["fin"], cap["entra"], cap["sale"], cap["parpadeo"] =                 round(tt[0], 3), round(tt[1], 3), tt[2], tt[3], tt[4]
            cap.pop("_aparece", None)
            lineas.append(cap)
    # (MEDIDO en la HORIZONTAL 1, sin IA: «MI QUINCEAÑERO:» salía suelta y también dentro de la caja grande con
    # «Damaris») una línea que cae casi entera dentro de otra del mismo momento sobra
    def dentro(c1, c2):
        i = max(0.0, min(c1[2], c2[2]) - max(c1[0], c2[0])) * max(0.0, min(c1[3], c2[3]) - max(c1[1], c2[1]))
        return i / max(1e-6, (c1[2] - c1[0]) * (c1[3] - c1[1]))
    lineas = [c for c in lineas if not any(
        o is not c and (not c.get("texto") or not o.get("texto") or c["texto"] == o["texto"]) and
        dentro(c["caja"], o["caja"]) > 0.7 and abs(float(o["ini"]) - float(c["ini"])) < 0.6 and
        (o["caja"][2] - o["caja"][0]) * (o["caja"][3] - o["caja"][1]) > (c["caja"][2] - c["caja"][0]) * (c["caja"][3] - c["caja"][1])
        for o in lineas)]
    if forzada:                                     # la tarjeta vuelve a DaVinci
        try:
            vision_ia.soltar_gpu(log)
        except Exception:
            pass
    info["captions"] = captions_validos(lineas)       # (5-dic) sin «CapCut», «@usuario» ni letras sueltas
    info["captions_v"] = CAPTIONS_V
    info["captions_sin_ia"] = not con_ia            # se vuelven a leer con la IA cuando esté (plantilla_ref)
    info.pop("recorte_v", None)                   # captions nuevos: se recortan otra vez (recortar_captions)
    if log:
        log("Plantilla «%s»: %d líneas de caption%s." % (info.get("nombre") or "", len(lineas), (" (%s)" % "; ".join(
            "«%s» %s %.1f-%.1f s%s%s" % (c["texto"], c["estilo"], c["ini"], c["fin"],
                                          ", franja " + c["fondo"] if c.get("fondo") else "",
                                          ", parpadea" if c.get("parpadeo") else "") for c in lineas[:6])) if lineas else ""))
    return len(lineas)


def medir_destellos(info, ruta, log=print):
    """El color («blanco» | «calido») y lo que dura cada destello. info["destellos_color"] = [{t, color, dur}] y
    pl["destello"] = {color, dur} en los planos que entran con destello."""
    import numpy as np
    tiempos = [float(pl["ini"]) for pl in info.get("planos") or [] if pl.get("entra") == "destello"]
    tiempos += [float(s) for s in info.get("destellos") or []]
    W, H = _tamano(info, 64)
    out = []
    unicos = []
    for t in sorted(tiempos):
        if not unicos or t - unicos[-1] > 0.15:
            unicos.append(t)
    for t in unicos:
        # (MEDIDO en la XV 1: con ±0,5 s el destello de 14,1 tapaba el de 14,6 y salian repetidos) ±0,25 s
        cuadros, ts = _leer(ruta, t - 0.25, t + 0.25, 30, W, H)
        if cuadros is None or len(ts) < 5:
            continue
        f = cuadros.astype(float) / 255.0
        luz = f.mean(axis=(1, 2, 3))
        k = int(np.argmax(luz))
        base = float(np.median(np.concatenate([luz[:3], luz[-3:]])))
        pico = float(luz[k])
        if pico - base < 0.08:
            continue
        rgb = f[k].reshape(-1, 3).mean(0)
        croma = float(rgb.max() - rgb.min())
        color = "blanco" if pico > 0.78 and croma < 0.12 else "calido"
        mitad = base + (pico - base) * 0.5
        dur = float((luz >= mitad).sum()) / 30.0
        d = {"t": round(ts[k], 3), "color": color, "dur": round(max(0.1, dur), 2), "fuerza": round(pico - base, 3)}
        if out and abs(out[-1]["t"] - d["t"]) < 0.1:
            continue
        out.append(d)
    for pl in info.get("planos") or []:
        if pl.get("entra") == "destello":
            cerca = min(out, key=lambda d: abs(d["t"] - float(pl["ini"])), default=None)
            if cerca and abs(cerca["t"] - float(pl["ini"])) < 0.3:
                pl["destello"] = {"color": cerca["color"], "dur": cerca["dur"], "fuerza": cerca.get("fuerza")}
    info["destellos_color"] = out
    info["destellos_v"] = DESTELLOS_V
    if log:
        b = sum(1 for d in out if d["color"] == "blanco")
        log("Plantilla «%s»: %d destellos medidos (%d blancos, %d cálidos)." % (info.get("nombre") or "", len(out), b,
                                                                                len(out) - b))
    return len(out)


def medir_fundidos(info, ruta, log=print):
    """(1-dic, 1.9.29, la persona: «pule más el análisis de los cortes»; MEDIDO en la XV 1: los fundidos salían con el
    tope de 1,5 s aunque el plano dura 0,77 s y el armado ponía un fundido que se comía el plano) Lo que dura DE VERDAD
    cada fundido: cada cuadro alrededor del corte es una mezcla (1-a)·A + a·B de la toma de antes (A) y la de después
    (B); el fundido es donde 0,1 < a < 0,9 (se lleva a su 100 %). pl["trans"] = eso (con tope en lo que duran los dos
    planos). Devuelve cuántos midió."""
    import numpy as np
    planos = info.get("planos") or []
    W, H = _tamano(info, 48)
    n = 0
    for i, pl in enumerate(planos):
        if pl.get("entra") != "fundido" or i == 0:
            continue
        prev = planos[i - 1]
        t = float(pl["ini"])
        a0 = max(float(prev["ini"]) + 0.05, t - 1.2)
        b0 = min(float(pl["ini"]) + float(pl["dur"]) - 0.05, t + 1.2)
        cuadros, ts = _leer(ruta, a0, b0, 30, W, H)
        if cuadros is None or len(ts) < 6:
            continue
        f = cuadros.reshape(len(ts), -1).astype(float)
        A, B = f[:2].mean(0), f[-2:].mean(0)
        d = B - A
        dd = float((d * d).sum())
        if dd < 1e-3 * f.shape[1] * 255:
            continue
        alfa = np.clip(((f - A) * d).sum(1) / dd, 0, 1)
        k = min(range(len(ts)), key=lambda j: abs(ts[j] - t))
        a = b = k
        while a > 0 and 0.1 < alfa[a - 1] < 0.9:
            a -= 1
        while b < len(alfa) - 1 and 0.1 < alfa[b + 1] < 0.9:
            b += 1
        medio = sum(1 for j in range(a, b + 1) if 0.1 < alfa[j] < 0.9)
        dur = (medio / 30.0) / 0.8 if medio else 1.0 / 30.0
        tope = max(0.1, min(float(prev["dur"]), float(pl["dur"])) * 0.9)
        pl["trans_medido"] = round(dur, 2)
        pl["trans"] = round(max(1.0 / 30.0, min(dur, tope)), 2)
        n += 1
    info["fundidos_v"] = FUNDIDOS_V
    if log and n:
        log("Plantilla «%s»: %d fundidos medidos (%s s)." % (info.get("nombre") or "", n, ", ".join(
            "%.2f" % p["trans"] for p in planos if p.get("entra") == "fundido" and "trans_medido" in p)))
    return n


# ------------------------------------------------------------------------------------------------ poner
def _fuente(nombre, tam):
    from PIL import ImageFont
    return ImageFont.truetype(rutas.archivo_de_letra(nombre), max(6, int(tam)))      # (25-dic) LEMON MILK: la instalada o su pareja


def _hay_letra(nombre):
    return os.path.isfile(rutas.archivo_de_letra(nombre))


def _medida(fuente, texto):
    x0, y0, x1, y1 = fuente.getbbox(texto)
    return x0, y0, max(1, x1 - x0), max(1, y1 - y0)


def inclinada(m):
    """¿Las letras van inclinadas como una cursiva? (momentos de la forma: el eje se tuerce mas de 0,15)."""
    import numpy as np
    ys, xs = np.nonzero(m)
    if len(xs) < 30:
        return False
    x, y = xs - xs.mean(), ys - ys.mean()
    mu02 = float((y * y).mean())
    return mu02 > 0 and abs(float((x * y).mean()) / mu02) > 0.15


def _forma_de(fuente, texto, w, h):
    """La forma (como _forma) del texto escrito con esa fuente, del mismo tamaño en chico."""
    import numpy as np
    from PIL import Image, ImageDraw
    x0, y0, tw, th = _medida(fuente, texto)
    img = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(img).text((-x0, -y0), texto, font=fuente, fill=255)
    return np.asarray(img.resize((w, h), Image.BILINEAR)) > 100


def _mejor_fuente(texto, estilo, bw, bh, forma=None):
    """(fuente, tamaño) que mejor iguala la línea original. Con su forma medida: la fuente cuyas letras se superponen
    mas a las de la original (de TODAS las de recursos/fuentes: MEDIDO, la IA decia «normal» de «en un reel», que es
    cursiva). Sin forma: de las de su estilo, la que deja la misma proporcion ancho/alto."""
    import math
    import numpy as np
    objetivo = bw / float(max(1, bh))
    if forma and forma.get("bits"):
        ref = np.array([[c == "1" for c in fila] for fila in forma["bits"]])
        # (1.9.30, MEDIDO en «en un reel»: la caja traía vacío a la izquierda, 283x24 contra ~170x24 de tinta, y
        # ninguna cursiva calzaba: ganaba Montserrat) se compara SOLO la tinta, recortada a lo que ocupa
        ti = _tinta(forma)
        if ti:
            ax, bx, ay, by = ti
            ref = ref[int(round(ay * ref.shape[0])):int(round(by * ref.shape[0])),
                      int(round(ax * ref.shape[1])):int(round(bx * ref.shape[1]))]
            bw, bh = bw * (bx - ax), bh * (by - ay)
            objetivo = bw / float(max(1, bh))
        mejor = None
        todas = sorted({f for fs in FUENTES.values() for f in fs})
        for nombre in todas:
            if not _hay_letra(nombre):
                continue
            tam = bh
            for _ in range(6):
                _x, _y, w, h = _medida(_fuente(nombre, tam), texto)
                tam = tam * bh / float(h)
            try:
                m = _forma_de(_fuente(nombre, tam), texto, ref.shape[1], ref.shape[0])
            except Exception:
                continue
            iou = float((m & ref).sum()) / max(1.0, float((m | ref).sum()))
            _x, _y, w, h = _medida(_fuente(nombre, tam), texto)
            # la superposicion favorece a las gruesas: tambien cuenta tener la misma tinta (grosor de trazo)
            # (1.9.30) más angosta no importa tanto: png_linea abre el espacio entre letras hasta su ancho
            prop = math.log((w / float(h)) / objetivo)
            nota = iou - 0.6 * abs(float(m.mean()) - float(ref.mean())) - (0.15 * prop if prop > 0 else 0.03 * -prop)
            if mejor is None or nota > mejor[0]:
                mejor = (nota, nombre, tam)
        if mejor:
            nombre, tam = mejor[1], mejor[2]
            _x, _y, w, h = _medida(_fuente(nombre, tam), texto)
            if w > bw * 1.12:
                tam *= bw * 1.12 / w
            return nombre, tam
    mejor = None
    import letra_cabe as letra
    opciones = FUENTES.get(estilo) or FUENTES["normal"]
    if letra.en_mayusculas(texto):               # (25-dic) la manuscrita no va en mayúsculas: otra de su estilo
        opciones = [f for f in opciones if not letra.es_manuscrita(f)] or opciones
    for nombre in opciones:
        if not _hay_letra(nombre):
            continue
        tam = bh
        for _ in range(8):                       # alto de la línea = alto de la caja
            _x, _y, w, h = _medida(_fuente(nombre, tam), texto)
            tam = tam * bh / float(h)
        _x, _y, w, h = _medida(_fuente(nombre, tam), texto)
        if w > bw * 1.12:                        # que no se pase de ancho
            tam *= bw * 1.12 / w
            _x, _y, w, h = _medida(_fuente(nombre, tam), texto)
        nota = abs(math.log((w / float(h)) / objetivo))
        if mejor is None or nota < mejor[0]:
            mejor = (nota, nombre, tam)
    return (mejor[1], mejor[2]) if mejor else ("Montserrat-SemiBold.ttf", bh)


SOMBRA = 0.45                  # (2-dic, «pule los captions») lo oscuro de la sombra suave detrás de cada línea: se lee
#                                sobre cualquier toma (en la Plantilla 3, blanco sobre gente y luces no se leía). Es la
#                                tinta desenfocada en el PNG, NO la herramienta Shadow de Fusion


def png_linea(cap, ancho, alto, texto=None, fuente=None):
    """El PNG transparente (ancho x alto) con la línea en su sitio. Devuelve su ruta (en DATOS/textos/captions)."""
    from PIL import Image, ImageDraw, ImageFilter
    texto = texto or cap["texto"]
    # (5-dic) las líneas revisadas a mano traen su letra («fuente») y su aire entre letras («aire», en fracción del
    # tamaño): mandan sobre lo que se adivine por la forma
    if cap.get("fuente") and _hay_letra(cap["fuente"]):
        fuente = cap["fuente"]
    original = str(cap.get("texto") or "")
    nuevo = bool(original) and texto != original
    if nuevo:                                    # (5-dic, «como la referencia») sus mayúsculas: «ISABELLA & ETHAN»
        letras = [ch for ch in original if ch.isalpha()]
        if letras and all(ch.isupper() for ch in letras):
            texto = texto.upper()
        elif letras and all(ch.islower() for ch in letras):
            texto = texto.lower()
    import letra_cabe as letra
    if fuente:
        texto = letra.como_se_escribe(texto, fuente, nombre=bool(cap.get("nombre")))
    x1, y1, x2, y2 = cap["caja"]
    bw, bh = (x2 - x1) * ancho, (y2 - y1) * alto
    if fuente:
        ti0 = _tinta(cap.get("forma")) if (texto == original or nuevo) else None
        bh_t = bh * (ti0[3] - ti0[2]) if ti0 else bh
        nombre, tam = fuente, bh_t
        for _ in range(6):
            _x, _y, w, h = _medida(_fuente(nombre, tam), texto)
            tam = tam * bh_t / float(h)
    elif nuevo:
        # (5-dic, VISTO: «Entre risas y nervios» en el sitio de «O dia do sim» salía chica y con las letras muy
        # separadas) la letra y el TAMAÑO de la original (su forma), no los que hacen caber el texto nuevo en su caja
        nombre, tam = _mejor_fuente(original, cap.get("estilo") or "normal", bw, bh, cap.get("forma"))
    else:
        nombre, tam = _mejor_fuente(texto, cap.get("estilo") or "normal", bw, bh,
                                    cap.get("forma") if texto == cap.get("texto") else None)
    clave = hashlib.md5(json.dumps([9, SOMBRA, cap, ancho, alto, texto, nombre, round(tam, 1)], sort_keys=True,
                                   ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
    carpeta = os.path.join(rutas.DATOS, "textos", "captions")
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, "CAPTION_%s.png" % clave)
    if os.path.isfile(ruta):
        return ruta
    img = Image.new("RGBA", (int(ancho), int(alto)), (0, 0, 0, 0))
    con_fondo = bool(cap.get("fondo") and cap.get("caja_fondo"))
    if con_fondo:
        fx1, fy1, fx2, fy2 = cap["caja_fondo"]
        ImageDraw.Draw(img).rectangle([fx1 * ancho, fy1 * alto, fx2 * ancho, fy2 * alto],
                                      fill=_hex(cap["fondo"], (0, 0, 0)) + (255,))
    capa = Image.new("RGBA", (int(ancho), int(alto)), (0, 0, 0, 0))     # las letras, aparte (para su sombra)
    dib = ImageDraw.Draw(capa)
    f = _fuente(nombre, tam)
    x0, y0, w, h = _medida(f, texto)
    cx, cy = (x1 + x2) / 2.0 * ancho, (y1 + y2) / 2.0 * alto
    # (1.9.30, VISTO en «en un reel»: la original lleva las letras separadas y la nuestra salía 25 % más angosta) la
    # tinta medida (forma) da dónde empieza y cuánto ocupa la línea: se centra ahí y se abre el espacio entre letras
    meta = None
    ti = _tinta(cap.get("forma")) if (texto == original or nuevo) else None
    if ti:
        cx = x1 * ancho + (ti[0] + ti[1]) / 2.0 * bw     # (5-dic) el nombre nuevo, donde estaba el de la referencia
        cy = y1 * alto + (ti[2] + ti[3]) / 2.0 * bh
        if not nuevo:
            meta = (ti[1] - ti[0]) * bw
    extra_n = 0.0
    if nuevo and ti and len(original) > 1 and len(texto) > 1 and not cap.get("a_mano"):   # a mano: su «aire»
        # (5-dic) el MISMO aire entre letras que la referencia (en proporción a la letra): lo que su tinta medía de más
        # que su texto escrito en esta fuente, repartido entre sus letras
        w_ref = _medida(f, original)[2]
        sobra = float((ti[1] - ti[0]) * bw - w_ref)
        if sobra > 0.08 * w_ref:
            extra_n = min(tam * 0.5, sobra / float(len(original) - 1))
    if cap.get("aire") and not ti and len(texto) > 1:
        extra_n = float(cap["aire"]) * tam
    limite = max(letra.TOPE, min(0.92, x2 - x1)) * ancho         # (25-dic) el 84 % o, si la referencia iba más ancha, lo que ella
    total_n = w + extra_n * (len(texto) - 1)
    if nuevo and total_n > limite:
        k = float(limite / total_n)
        tam, extra_n = float(tam * k), float(extra_n * k)
        f = _fuente(nombre, tam)
        x0, y0, w, h = _medida(f, texto)
        while w + extra_n * (len(texto) - 1) > limite and tam > 8:      # (cada letra se redondea a su píxel)
            tam = float(int(tam) - 1)
            f = _fuente(nombre, tam)
            x0, y0, w, h = _medida(f, texto)
    if extra_n > 0:
        meta = w + extra_n * (len(texto) - 1)
    if nuevo:                                    # (5-dic) más larga que la original: que no se salga del cuadro
        medio = (meta or w) / 2.0
        cx = min(max(cx, 0.04 * ancho + medio), 0.96 * ancho - medio)
    color = _hex(cap["color"]) + (255,)
    if meta and w < meta * 0.92 and len(texto) > 1:
        extra = min(tam * 0.5, (meta - w) / float(len(texto) - 1))
        anchos = [f.getlength(texto[:i + 1]) - f.getlength(texto[:i]) for i in range(len(texto))]
        total = w + extra * (len(texto) - 1)
        x = cx - total / 2.0 - x0
        for ch, aw in zip(texto, anchos):
            dib.text((x, cy - h / 2.0 - y0), ch, font=f, fill=color)
            x += aw + extra
    else:
        dib.text((cx - w / 2.0 - x0, cy - h / 2.0 - y0), texto, font=f, fill=color)
    if SOMBRA > 0 and not con_fondo:             # la sombra suave: la tinta, oscura y desenfocada, debajo
        a = capa.getchannel("A").filter(ImageFilter.GaussianBlur(max(2.0, tam * 0.12)))
        a = a.point(lambda v: int(min(255, v * 1.6) * SOMBRA))
        sombra = Image.new("RGBA", capa.size, (0, 0, 0, 0))
        sombra.putalpha(a)
        img = Image.alpha_composite(img, sombra)
    img = Image.alpha_composite(img, capa)
    img.save(ruta)
    return ruta


# (5-dic, la persona: «los captions verticales no están bien»; VISTO en BODA 1: la marca de agua «CapCut» de la esquina
# leída como el NOMBRE y cambiada por «Luis & Lesbia»; en BODA 10 una «L» suelta) lo que NO es un caption
MARCAS_AGUA = ("capcut", "tiktok", "inshot", "instagram", "youtube", "shorts", "reels", "canva", "videoleap",
               "kinemaster", "splice", "alightmotion", "vllo", "templates", "template", "zoomcut", "@")


def es_basura(texto, caja=None):
    """True si la línea es una marca de agua, un usuario (@...), una letra suelta o un logo chico pegado al borde."""
    t = "".join(ch for ch in str(texto or "").lower() if ch.isalnum() or ch == "@")
    if texto and any(m in t for m in MARCAS_AGUA):
        return True
    if texto and len([ch for ch in t if ch.isalnum()]) <= 1:
        return True
    if caja:
        x1, y1, x2, y2 = [float(v) for v in caja]
        chica = (x2 - x1) * (y2 - y1) < 0.012
        if chica and (y1 < 0.035 or y2 > 0.965) and (x1 < 0.04 or x2 > 0.96 or (x2 - x1) < 0.25):
            return True                          # un logo en la esquina, arriba o abajo
    return False


# (5-dic, la persona: «si hay muchos textos en las plantillas le pones mensajes bonitos dependiendo de la ocasión»)
# una frase de la referencia en otro idioma («O dia do sim», en portugués; letras árabes) o de OTRA ocasión («WEDDING» en
# unos XV) no va tal cual: va una frase del evento (perfiles_evento.json) con su letra, su sitio y su animación
OTRO_IDIOMA = {"do", "sim", "noiva", "noivo", "noivos", "casamento", "nosso", "nossa", "meu", "minha", "obrigado",
               "obrigada", "voce", "você", "nós", "nao", "não", "pra", "mariage", "mariée", "toujours", "matrimonio"}
DE_OCASION = {"boda": {"wedding", "bride", "groom", "boda", "novia", "novio", "novios", "mr", "mrs", "casamento",
                       "noiva", "married"},
              "xv": {"xv", "quince", "quinceañera", "quinceañero", "quinceanera", "15", "sweet"}}


def no_cuadra(texto, tipo_evento="xv"):
    """¿Esa frase de la referencia no va tal cual en este evento? (otro idioma u otra ocasión; ver OTRO_IDIOMA)"""
    t = str(texto or "").strip()
    if not t:
        return False
    if any(ord(ch) > 0x24F and ch.isalpha() for ch in t):        # árabe, cirílico, chino...: no se lee aquí
        return True
    palabras = {"".join(ch for ch in w if ch.isalnum()) for w in t.lower().replace("&", " ").split()}
    if palabras & OTRO_IDIOMA:
        return True
    for tipo, propias in DE_OCASION.items():
        if tipo != (tipo_evento or "xv") and palabras & propias:
            return True
    return False


def captions_validos(caps):
    """Los captions medidos, sin marcas de agua, letras sueltas ni logos de esquina (es_basura)."""
    return [c for c in caps or [] if not es_basura(c.get("texto"), c.get("caja"))]


def bloques_nombre(caps):
    """(2-dic) {id(línea): número de bloque} de las líneas que van con un NOMBRE: la del nombre y las que la acompañan
    (a la vez en pantalla y pegadas arriba o abajo, como «MI QUINCEAÑERO:» encima de «Damaris»)."""
    bloque, k = {}, 0
    for n in [c for c in caps if c.get("nombre")]:
        if id(n) in bloque:
            continue
        bloque[id(n)] = k
        a0, a1 = float(n["ini"]), float(n["fin"])
        y0, y1 = float(n["caja"][1]), float(n["caja"][3])
        for c in caps:
            if c is n or id(c) in bloque:
                continue
            b0, b1 = float(c["ini"]), float(c["fin"])
            junto = min(a1, b1) - max(a0, b0) >= 0.5 * min(a1 - a0, b1 - b0)
            cerca = float(c["caja"][1]) <= y1 + 0.1 and float(c["caja"][3]) >= y0 - 0.1
            if junto and cerca:
                bloque[id(c)] = k
        k += 1
    return bloque


def fuente_del_nombre(caps):
    """(2-dic, VISTO en la Plantilla 3: el nombre salía en una letra distinta en cada bloque) la fuente que mejor iguala
    las letras del nombre ORIGINAL de la referencia (su forma medida): la misma para todos los nombres. O None."""
    for c in caps:
        if c.get("nombre") and c.get("forma") and c.get("texto"):
            x1, y1, x2, y2 = c["caja"]
            try:
                return _mejor_fuente(c["texto"], c.get("estilo") or "cursiva", (x2 - x1) * 1920.0, (y2 - y1) * 1080.0,
                                     c["forma"])[0]
            except Exception:
                return None
    return None


def poner_captions(tl, mp, carpeta_mp, info, fps, nombre_evento="", log=print, encaja=None, nombre_real=True,
                   poner_nombre=None, frase_de=None, tipo_evento="xv"):
    """Los captions de la referencia en la pista CAPTIONS (encima de todo). Devuelve cuántas líneas quedaron.
    (1.9.41, la persona: «dices "mi primer vals" y muestras un pastel») encaja(texto, ini_s, fin_s): False = esa línea
    nombra un momento que NO se ve en las tomas de este evento puestas debajo: no va (ni su recorte).
    (2-dic, «pule los captions; aprovecha los plugins de mWedding») el BLOQUE del nombre (bloques_nombre) va entero con
    poner_nombre(cuadro, duración, pista) —el título del pack, con su velo— si se da y quedó; si no, el nombre con una
    sola letra (fuente_del_nombre) y lo que lo acompaña como texto: NUNCA el recorte de la referencia (arrastraba trazos
    del nombre de la otra persona: el arco de la «D» de «Damaris» sobre «Mis XV años»). nombre_real=False (el título
    genérico «Mis XV años»): lo que acompaña al nombre («MI QUINCEAÑERO:») no va."""
    caps = captions_validos(info.get("captions"))   # (5-dic) sin marcas de agua ni letras sueltas
    if not caps:
        return 0
    bloque = bloques_nombre(caps) if nombre_evento else {}
    fuente_n = fuente_del_nombre(caps) if bloque else None
    hechos_bloque = set()
    try:
        ancho, alto = int(tl.GetSetting("timelineResolutionWidth")), int(tl.GetSetting("timelineResolutionHeight"))
    except Exception:
        ancho, alto = (1080, 1920) if info.get("vertical", True) else (1920, 1080)
    st = tl.GetStartFrame()
    hechos = 0
    # (MEDIDO en la XV 1: «TUS 15» empieza cuando «LA FIESTA DE» aun se ve y en la MISMA pista DaVinci la mandaba al
    # final: no salia) cada linea que se encima con otra, en su propia pista CAPTIONS
    pistas = []                                  # [(indice de pista, cuadro donde queda libre)]

    def pista_para(ini_f, fin_f):
        for k, (pt_, libre) in enumerate(pistas):
            if ini_f >= libre:
                pistas[k] = (pt_, fin_f)
                return pt_
        tl.AddTrack("video")
        pt_ = tl.GetTrackCount("video")
        tl.SetTrackName("video", pt_, "CAPTIONS" if not pistas else "CAPTIONS %d" % (len(pistas) + 1))
        pistas.append((pt_, fin_f))
        return pt_

    def poner_secuencia(cap, pt):
        """(1.9.30) el caption RECORTADO de la referencia (recortar_captions): una secuencia PNG con su animación."""
        rc = cap.get("recorte") or {}
        carpeta = os.path.join(info.get("carpeta") or "", rc.get("carpeta") or "")
        n = int(rc.get("n") or 0)
        if n < 2 or not os.path.isfile(os.path.join(carpeta, "f_0000.png")):
            return None
        r = mp.ImportMedia([{"FilePath": os.path.join(carpeta, "f_%04d.png"), "StartIndex": 0, "EndIndex": n - 1}])
        clip = r[0] if r else None
        if clip is None:
            return None
        # (MEDIDO 1-dic: la secuencia entraba a 24 c/s en la línea de 30: 118 cuadros ocupaban 146 y el parpadeo iba
        # atrasado 0,3 s) a la velocidad de la línea (probado: SetClipProperty("FPS", "30") -> True)
        try:
            if abs(float(clip.GetClipProperty("FPS") or 0) - fps) > 0.01:
                clip.SetClipProperty("FPS", "%g" % fps)
        except Exception:
            pass
        ini_f = int(round(float(rc.get("t0") or cap["ini"]) * fps))
        dur = min(n, int(clip.GetClipProperty("Frames") or n))
        nn = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": dur - 1,
                                   "trackIndex": pt, "recordFrame": st + ini_f, "mediaType": 1}]) or []
        return nn[0] if nn else None

    def sombra_de(cap):
        """(5-dic, VISTO en BODA 7: «Cinematic» blanco sobre el mantel blanco de ESTE evento no se leía; en la
        referencia iba sobre algo oscuro) la sombra suave de las letras recortadas: su último cuadro (ya entero),
        oscuro y desenfocado, en un PNG que va DEBAJO del recorte."""
        from PIL import Image, ImageFilter
        rc = cap.get("recorte") or {}
        carpeta = os.path.join(info.get("carpeta") or "", rc.get("carpeta") or "")
        n = int(rc.get("n") or 0)
        ult = os.path.join(carpeta, "f_%04d.png" % max(0, n - 1))
        if n < 2 or not os.path.isfile(ult):
            return None
        clave = hashlib.md5(("%s|%s|%d|%d|%d" % (ult, os.path.getmtime(ult), ancho, alto, 3)).encode("utf-8")).hexdigest()[:16]
        d = os.path.join(rutas.DATOS, "textos", "captions")
        os.makedirs(d, exist_ok=True)
        ruta = os.path.join(d, "SOMBRA_%s.png" % clave)
        if os.path.isfile(ruta):
            return ruta
        # (MEDIDO: el último cuadro ya venía vacío —el texto se va con un fundido—) el cuadro con MÁS letra
        cuadros_s = [os.path.join(carpeta, "f_%04d.png" % k) for k in sorted({int(n * f) for f in (0.3, 0.5, 0.6, 0.7, 0.8)})]
        cuadros_s = [Image.open(c).convert("RGBA").resize((ancho, alto)) for c in cuadros_s if os.path.isfile(c)]
        if not cuadros_s:
            return None
        im = max(cuadros_s, key=lambda x: sum(i * c for i, c in enumerate(x.getchannel("A").histogram())))
        alto_l = max(4.0, (float(cap["caja"][3]) - float(cap["caja"][1])) * alto)
        k = max(3, int(alto_l * 0.12) // 2 * 2 + 1)
        a = im.getchannel("A").filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(max(3.0, alto_l * 0.22)))
        a = a.point(lambda v: int(min(255, v * 1.6) * 0.45))   # (5-dic, VISTO en BODA 4: a 0.7 una mancha sobre el cielo)
        som = Image.new("RGBA", im.size, (0, 0, 0, 0))
        som.putalpha(a)
        som.save(ruta)
        return ruta

    def poner_png(ruta, ini_f, dur_f, fades=None, pt=None):
        r = mp.ImportMedia([ruta])
        clip = r[0] if r else None
        if clip is None:
            return None
        n = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": max(1, dur_f) - 1,
                                  "trackIndex": pt, "recordFrame": st + ini_f, "mediaType": 1}]) or []
        it = n[0] if n else None
        if it is None:
            return None
        if it.GetDuration() != dur_f:
            try:
                it.SetRightOffset((it.GetRightOffset() or 0) + it.GetDuration() - dur_f)
            except Exception:
                pass
        if fades:
            try:
                it.SetFades(fades)
            except Exception:
                pass
        return it

    mp.SetCurrentFolder(carpeta_mp)
    recortados = 0
    # (5-dic) un diseño de varias líneas a la vez («In my / BRIDE / Era») con una que no cuadra: la línea más grande lleva
    # la frase del evento y las otras sobran (si no, quedaba «In my <frase> Era»)
    a_cambiar, sobran = set(), set()
    if frase_de is not None:
        frases_l = [c for c in caps if not c.get("nombre")]
        vistos = set()
        for c in frases_l:
            if id(c) in vistos:
                continue
            grupo, nuevo = [c], True
            while nuevo:
                nuevo = False
                for o in frases_l:
                    if o not in grupo and any(float(o["ini"]) < float(x["fin"]) and float(x["ini"]) < float(o["fin"])
                                              for x in grupo):
                        grupo.append(o)
                        nuevo = True
            vistos |= {id(x) for x in grupo}
            if any(no_cuadra(x.get("texto"), tipo_evento) for x in grupo):
                mayor = max(grupo, key=lambda x: (x["caja"][2] - x["caja"][0]) * (x["caja"][3] - x["caja"][1]))
                a_cambiar.add(id(mayor))
                sobran |= {id(x) for x in grupo if x is not mayor}
    for cap in sorted(caps, key=lambda c: float(c["ini"])):
        if id(cap) in sobran:
            continue
        b = bloque.get(id(cap))
        if b is not None and poner_nombre is not None:
            if b in hechos_bloque:
                continue
            del_b = [c for c in caps if bloque.get(id(c)) == b]
            ini_b = int(round(min(float(c["ini"]) for c in del_b) * fps))
            fin_b = max(ini_b + 2, int(round(max(float(c["fin"]) for c in del_b) * fps)))
            try:
                if poner_nombre(ini_b, fin_b - ini_b, pista_para(ini_b, fin_b)):
                    hechos_bloque.add(b)
                    hechos += 1
                    continue
            except Exception as ex:
                log("  título del nombre no puesto con el pack (%s): va como texto." % ex)
            poner_nombre = None                   # no quedó: este y los demás bloques, como texto
        if b is not None and not cap.get("nombre") and not nombre_real:
            continue                              # «MI QUINCEAÑERO:» encima de «Mis XV años»: sobra
        texto = nombre_evento if cap.get("nombre") and nombre_evento else cap["texto"]
        cambiada = False
        if not cap.get("nombre") and id(cap) in a_cambiar:
            try:
                nueva = frase_de(cap)
            except Exception:
                nueva = None
            if not nueva:
                log("  caption «%s» fuera: no cuadra con este evento y no hubo frase para su momento." % cap["texto"])
                continue
            log("  caption «%s» → «%s» (frase del evento, con su letra y su sitio)." % (cap["texto"], nueva))
            texto, cambiada = nueva, True
        if encaja is not None and not cap.get("nombre") and cap.get("texto") and not cambiada:
            try:
                if not encaja(str(cap["texto"]), float(cap["ini"]), float(cap["fin"])):
                    log("  caption «%s» fuera: lo que se ve debajo es otro momento." % cap["texto"])
                    continue
            except Exception:
                pass
        ini_f = int(round(float(cap["ini"]) * fps))
        fin_f = max(ini_f + 2, int(round(float(cap["fin"]) * fps)))
        pt = pista_para(ini_f, fin_f)
        try:
            # (1.9.30, «replícalos tal cual») si no lleva el nombre del evento, el recorte de la propia referencia
            if cap.get("recorte") and not (cap.get("nombre") and nombre_evento) and b is None and not cambiada:
                try:                              # (5-dic) su sombra suave debajo: se lee sobre cualquier toma
                    som = sombra_de(cap)
                    if som:
                        rc_s = cap.get("recorte") or {}
                        ini_s = int(round(float(rc_s.get("t0") or cap["ini"]) * fps))
                        dur_s = max(2, min(int(rc_s.get("n") or 0), fin_f - ini_s))
                        poner_png(som, ini_s, dur_s, {"FadeIn": int(round(float(cap.get("entra") or 0) * fps)) + 2,
                                                      "FadeOut": int(round(float(cap.get("sale") or 0) * fps)) + 2},
                                  pt)
                        pt = pista_para(ini_f, fin_f)       # las letras, en la pista de ARRIBA
                except Exception as ex:
                    log("  caption «%s» sin sombra (%s)" % (cap.get("texto"), ex))
                if poner_secuencia(cap, pt) is not None:
                    hechos += 1
                    recortados += 1
                    continue
            if not texto:                         # sin IA y sin recorte: no hay qué escribir
                continue
            if cap.get("parpadeo"):              # antes de la suya pasan otras letras (como la referencia)
                for k, fu in enumerate(PARPADEO_FUENTES):
                    if ini_f + PARPADEO_F >= fin_f:
                        break
                    if _hay_letra(fu):
                        poner_png(png_linea(cap, ancho, alto, texto, fu), ini_f, PARPADEO_F, None, pt)
                        ini_f += PARPADEO_F
            fades = {"FadeIn": int(round(float(cap.get("entra") or 0) * fps)) if not cap.get("parpadeo") else 0,
                     "FadeOut": int(round(float(cap.get("sale") or 0) * fps))}
            fu = fuente_n if (cap.get("nombre") and nombre_evento and fuente_n) else None
            if poner_png(png_linea(cap, ancho, alto, texto, fu), ini_f, fin_f - ini_f, fades, pt) is not None:
                hechos += 1
        except Exception as ex:
            log("  caption «%s» no se puso: %s" % (cap.get("texto"), ex))
    log("  plantilla: %d líneas de caption como la referencia (%d recortadas de ella, con su animación)." % (
        hechos, recortados))
    return hechos


RECORTE_V = 1
RECORTE_ANCHO = 1080                              # los recortes se sacan a 1080 de ancho (la referencia suele ser menor)


def _alfa(cuadros, color, t0=38.0, t1=95.0):
    """Alfa suave (0-1) de los píxeles que son de ese color (distancia RGB: < t0 entero, > t1 nada)."""
    import numpy as np
    d = np.sqrt(((cuadros.astype(np.float32) - np.array(color, np.float32)) ** 2).sum(-1))
    return np.clip((t1 - d) / (t1 - t0), 0.0, 1.0)


def _fondo_movido(ruta, info, caps, ini, ts, idx, fps, W, H, cx, cy, cw, ch):
    """{cuadro: el fondo de ANTES de la línea, movido como se movió la cámara hasta ese cuadro (recortado)}. MEDIDO en
    «TUS 15»: mientras parpadea, las lámparas blancas de la fachada (la cámara avanza) se colaban como letras. ECC afín
    a 270 de ancho, sin las cajas de los captions."""
    import cv2
    import numpy as np
    t_a = max(0.0, ini - 0.1)
    w_s, h_s = 270, int(round(270 * H / float(W)))
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t_a, "-i", ruta, "-frames:v", "1", "-vf",
                        "scale=%d:%d:flags=lanczos" % (W, H), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA)
    if len(r.stdout) < W * H * 3:
        return {}
    antes = np.frombuffer(r.stdout[:W * H * 3], np.uint8).reshape(H, W, 3)
    chicos, tch = _leer(ruta, ts[idx[0]], ts[idx[-1]] + 0.5 / fps, fps, w_s, h_s)
    if chicos is None:
        return {}
    gris = lambda im: cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32)
    plantilla = gris(cv2.resize(antes, (w_s, h_s), interpolation=cv2.INTER_AREA))
    mascara = np.full((h_s, w_s), 255, np.uint8)
    for c in caps:
        for k_ in ("caja", "caja_fondo"):
            b = c.get(k_)
            if b:
                mascara[max(0, int((b[1] - 0.02) * h_s)):int((b[3] + 0.02) * h_s),
                        max(0, int((b[0] - 0.02) * w_s)):int((b[2] + 0.02) * w_s)] = 0
    esc = W / float(w_s)
    A = np.eye(2, 3, dtype=np.float32)
    salida = {}
    for i in idx:
        j = min(range(len(tch)), key=lambda q: abs(tch[q] - ts[i]))
        try:
            _cc, A = cv2.findTransformECC(gris(chicos[j]), plantilla, A, cv2.MOTION_AFFINE,
                                          (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-4), mascara, 3)
        except cv2.error:
            continue
        Af = A.copy()
        Af[:, 2] *= esc
        movido = cv2.warpAffine(antes, Af, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                borderMode=cv2.BORDER_REPLICATE)
        salida[i] = movido[cy:cy + ch, cx:cx + cw]
    return salida


def recortar_captions(info, ruta, log=print):
    """(1.9.30, la persona: «detecta los captions, replícalos TAL CUAL») Cada línea de la referencia que no es el nombre
    se RECORTA de la propia referencia, cuadro a cuadro: su letra y su franja (con sus bordes de pincel) y su animación
    (parpadeo, escritura, fundido) como una secuencia PNG transparente del tamaño del cuadro. Las letras salen del color
    medido puro (sin el fondo de la toma): alfa = qué tan de ese color es cada píxel, solo donde la línea está cuando ya
    se ve entera (un poco más ancho si parpadea) y no estaba antes de aparecer. Va en <plantilla>/captions/<k>/ y
    cap[«recorte»] = {carpeta, n, t0}. Devuelve cuántas recortó."""
    import cv2
    import numpy as np
    from PIL import Image
    caps = info.get("captions") or []
    base = os.path.dirname(ruta)
    fps = float(info.get("fps") or 30.0)
    W, H = _tamano(info, RECORTE_ANCHO)
    hechos = 0
    for k, cap in enumerate(caps):
        cap.pop("recorte", None)
        if cap.get("nombre"):                    # el nombre cambia por el del evento: va con fuente (png_linea)
            continue
        try:
            cajas = [cap["caja"]] + ([cap["caja_fondo"]] if cap.get("caja_fondo") else [])
            # (MEDIDO en la HORIZONTAL 1: «MI QUINCEAÑERO:» abre el espacio entre letras al entrar) margen a los lados
            x1 = min(c[0] for c in cajas) - 0.08
            x2 = max(c[2] for c in cajas) + 0.08
            alto_l = max(c[3] - c[1] for c in cajas)
            y1 = min(c[1] for c in cajas) - alto_l * 0.35
            y2 = max(c[3] for c in cajas) + alto_l * 0.35
            cx, cy = int(max(0, x1) * W) // 2 * 2, int(max(0, y1) * H) // 2 * 2
            cw = min(W, int(min(1, x2) * W)) - cx
            ch = min(H, int(min(1, y2) * H)) - cy
            cw, ch = cw // 2 * 2, ch // 2 * 2
            if cw < 8 or ch < 8:
                continue
            ini, fin = float(cap["ini"]), float(cap["fin"])
            t0 = max(0.0, ini - 0.4)
            cmd = ["ffmpeg", "-v", "error", "-ss", "%.3f" % t0, "-t", "%.3f" % (fin + 0.1 - t0), "-i", ruta, "-vf",
                   "fps=%g,scale=%d:%d:flags=lanczos,crop=%d:%d:%d:%d" % (fps, W, H, cw, ch, cx, cy),
                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
            r = subprocess.run(cmd, capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA)
            n = len(r.stdout) // (cw * ch * 3)
            if n < 6:
                continue
            cu = np.frombuffer(r.stdout[:n * cw * ch * 3], np.uint8).reshape(n, ch, cw, 3)
            ts = [t0 + i / fps for i in range(n)]
            antes = [i for i, t in enumerate(ts) if t < ini - 0.07]
            vida = [i for i, t in enumerate(ts) if ini - 0.07 <= t <= fin + 0.04]
            # entera: el ultimo 40 % de su vida (MEDIDO: «TUS 15» cambia de letra hasta 2 s despues de aparecer)
            llena = [i for i, t in enumerate(ts) if ini + 0.6 * (fin - ini) <= t <= fin - float(cap.get("sale") or 0) - 0.05]
            if len(llena) < 3 or not vida:
                continue
            col = _hex(cap["color"])
            fondo = _hex(cap["fondo"], None) if cap.get("fondo") else None
            # (5-dic, VISTO en BODA 4: el velo gris claro junto a «In my» entraba como letra) una línea revisada a
            # mano puede pedir un corte de color más estricto
            a_l = _alfa(cu, col, *(cap.get("alfa") or (38.0, 95.0)))
            fijo_l = np.median(a_l[llena], axis=0) > 0.5
            if antes:
                fijo_l &= ~(np.median(a_l[antes], axis=0) > 0.5)
            # (MEDIDO en la XV 1, 1-dic) quieta, la línea sale de la MEDIANA de los cuadros llenos (las lámparas y el
            # vestido se mueven y no quedan); mientras se anima (parpadeo con otras letras, escritura), del cuadro
            # mismo, en el rectángulo de la línea, sin lo que ya era de su color antes de aparecer y sin manchas chicas
            m_l = np.median(a_l[llena], axis=0) * (cv2.dilate(fijo_l.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
            ya_l = (cv2.dilate((np.median(a_l[antes], axis=0) > 0.3).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
                    if antes else np.zeros(fijo_l.shape, bool))
            ys_, xs_ = np.nonzero(fijo_l)
            rect = np.zeros(fijo_l.shape, bool)
            if len(xs_):
                mh = int((ys_.max() - ys_.min()) * 0.25) + 3
                # abajo casi nada: las otras letras del parpadeo comparten la línea de base (MEDIDO: lo que colgaba
                # bajo «TUS 15» era el vestido); arriba sí, hay letras más altas
                rect[max(0, ys_.min() - mh):ys_.max() + 3 + mh // 6, max(0, xs_.min() - mh):xs_.max() + mh] = True
            alto_letra = max(1, (ys_.max() - ys_.min()) if len(ys_) else ch)
            zona_l = rect & ~ya_l
            i_quieta = llena[0]
            # (no si parpadea: sus otras letras son más angostas y dentro de la forma final se colaban las lámparas)
            forma_fin = (cv2.dilate(fijo_l.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0) if not cap.get("parpadeo")                 else np.zeros(fijo_l.shape, bool)
            # las letras del parpadeo cambian cada pocos cuadros; lo que sigue de su color casi TODA la animación y no
            # es de la línea final es el fondo (el vestido blanco bajo «TUS 15»)
            anim = [i for i in vida if i < i_quieta]
            fondo_de = _fondo_movido(ruta, info, caps, ini, ts, anim, fps, W, H, cx, cy, cw, ch) if anim and fondo is None                 else {}
            if len(anim) >= 6:
                quieto = np.percentile(a_l[anim], 30, axis=0) > 0.5
                zona_l &= ~(quieto & ~(cv2.dilate(fijo_l.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0))
            a_b = zona_b = huecos = None
            if fondo is not None:
                a_b = _alfa(cu, fondo)
                fijo_b = np.median(a_b[llena], axis=0) > 0.5
                if antes:
                    fijo_b &= ~(np.median(a_b[antes], axis=0) > 0.5)
                fb = cv2.morphologyEx(fijo_b.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
                # la franja con sus agujeros (las letras) rellenos
                cnts, _h = cv2.findContours(fb, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                lleno_b = np.zeros_like(fb)
                cv2.drawContours(lleno_b, cnts, -1, 1, -1)
                zona_b = cv2.dilate(lleno_b, np.ones((5, 5), np.uint8)) > 0
                huecos = (lleno_b > 0) & ~(fijo_b > 0)       # las letras dentro de la franja
                zona_l = huecos
            if int(fijo_l.sum() if zona_b is None else zona_b.sum()) < 30:
                continue
            carpeta = os.path.join(base, "captions", str(k + 1))
            os.makedirs(carpeta, exist_ok=True)
            for f in os.listdir(carpeta):
                if f.lower().endswith(".png"):
                    os.remove(os.path.join(carpeta, f))
            i0, i1 = vida[0], vida[-1]
            lienzo = np.zeros((H, W, 4), np.uint8)
            for j, i in enumerate(range(i0, i1 + 1)):
                rgba = np.zeros((ch, cw, 4), np.float32)
                if a_b is not None:
                    ab = a_b[i] * zona_b
                    # las letras de la franja se ven donde se ve la franja a su alrededor
                    cerca = cv2.dilate(ab.astype(np.float32), np.ones((9, 9), np.uint8))
                    al = cerca * huecos
                    rgba[..., :3] = np.array(fondo, np.float32)
                    rgba[al > ab, :3] = np.array(col, np.float32)
                    rgba[..., 3] = np.maximum(ab, al)
                else:
                    rgba[..., :3] = np.array(col, np.float32)
                    if i >= i_quieta:                # quieta: su forma limpia, con lo que se vea en ese cuadro (fundido)
                        f_ = float((a_l[i] * fijo_l).sum()) / max(1.0, float((m_l * fijo_l).sum()))
                        rgba[..., 3] = m_l * min(1.0, f_)
                    else:
                        crudo = a_l[i] * zona_l
                        bgw = np.zeros(crudo.shape, bool)
                        if i in fondo_de:            # lo que ya era de su color en el fondo (movido con la cámara)
                            bgw = cv2.dilate((_alfa(fondo_de[i], col) > 0.3).astype(np.uint8),
                                             np.ones((7, 7), np.uint8)) > 0
                        mk = (crudo > 0.4).astype(np.uint8)
                        nn, etq, est, _c = cv2.connectedComponentsWithStats(mk, 8)
                        bien = np.zeros(nn, bool)
                        for e in range(1, nn):
                            sel = etq == e
                            # una letra: alta como media letra o más, y no casi toda fondo (las lámparas de la fachada)
                            bien[e] = (est[e, cv2.CC_STAT_HEIGHT] >= 0.3 * alto_letra and est[e, cv2.CC_STAT_AREA] >= 25
                                       and float(bgw[sel].mean()) < 0.6)
                        queda = bien[etq]
                        # dentro de una letra, el fondo blanco solo se quita LEJOS de su parte segura (si la lámpara
                        # queda detrás del «5», el «5» no pierde su panza)
                        nucleo = (queda & ~bgw).astype(np.uint8)
                        lejos = cv2.distanceTransform(1 - nucleo, cv2.DIST_L2, 3) > 0.25 * alto_letra
                        queda &= ~(bgw & lejos)
                        cerca = cv2.dilate(queda.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
                        # (MEDIDO en la HORIZONTAL 1: al entrar se perdían la «D» y «MI QUINCEAÑERO:») dentro de la
                        # forma final de la línea vale el color del cuadro tal cual
                        rgba[..., 3] = np.maximum(crudo * cerca, a_l[i] * forma_fin)
                lienzo[:] = 0
                lienzo[cy:cy + ch, cx:cx + cw] = np.clip(rgba * [1, 1, 1, 255], 0, 255).astype(np.uint8)
                Image.fromarray(lienzo, "RGBA").save(os.path.join(carpeta, "f_%04d.png" % j), compress_level=3)
            cap["recorte"] = {"carpeta": os.path.relpath(carpeta, base), "n": i1 - i0 + 1, "t0": round(ts[i0], 3),
                              "fps": fps}
            hechos += 1
        except Exception as ex:
            if log:
                log("  caption «%s»: no se pudo recortar (%s)" % (cap.get("texto"), ex))
    info["recorte_v"] = RECORTE_V
    if log and hechos:
        log("Plantilla «%s»: %d captions recortados tal cual de la referencia." % (info.get("nombre") or "", hechos))
    return hechos


def png_flash(ancho, alto):
    """Un PNG blanco del tamaño de la línea (el flash blanco de la referencia)."""
    from PIL import Image
    carpeta = os.path.join(rutas.DATOS, "textos", "captions")
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, "FLASH_BLANCO_%dx%d.png" % (ancho, alto))
    if not os.path.isfile(ruta):
        Image.new("RGB", (int(ancho), int(alto)), (255, 252, 244)).save(ruta)
    return ruta


def poner_flashes(tl, mp, carpeta_mp, info, fps, log=print):
    """Los destellos BLANCOS de la referencia como flash blanco (sube y baja con fundido). Devuelve los segundos que
    puso (para que el destello cálido de siempre no vaya también ahí)."""
    blancos = [d for d in info.get("destellos_color") or [] if d.get("color") == "blanco"]
    if not blancos:
        return []
    try:
        ancho, alto = int(tl.GetSetting("timelineResolutionWidth")), int(tl.GetSetting("timelineResolutionHeight"))
    except Exception:
        ancho, alto = (1080, 1920) if info.get("vertical", True) else (1920, 1080)
    mp.SetCurrentFolder(carpeta_mp)
    r = mp.ImportMedia([png_flash(ancho, alto)])
    clip = r[0] if r else None
    if clip is None:
        return []
    tl.AddTrack("video")
    pt = tl.GetTrackCount("video")
    tl.SetTrackName("video", pt, "FLASH")
    st = tl.GetStartFrame()
    puestos = []
    for d in blancos:
        dur_f = max(4, int(round(float(d["dur"]) * fps)) + 2)
        ini_f = max(0, int(round(float(d["t"]) * fps)) - dur_f // 2)
        n = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": dur_f - 1, "trackIndex": pt,
                                  "recordFrame": st + ini_f, "mediaType": 1}]) or []
        if n:
            it = n[0]
            if it.GetDuration() != dur_f:
                try:
                    it.SetRightOffset((it.GetRightOffset() or 0) + it.GetDuration() - dur_f)
                except Exception:
                    pass
            try:
                it.SetFades({"FadeIn": dur_f // 2, "FadeOut": dur_f - dur_f // 2})
            except Exception:
                pass
            puestos.append(float(d["t"]))
    log("  plantilla: %d flashes blancos como la referencia." % len(puestos))
    return puestos

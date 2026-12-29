# -*- coding: utf-8 -*-
"""
exportar_linea.py - (25-dic, la persona: «debe funcionar con DaVinci Free y Studio y Premiere Pro, y sin ellos también»)
La línea neutra (docs/LINEA.md) convertida en lo que cada editor sabe abrir, con todo EDITABLE: cada toma con su corte,
velocidad, encuadre, fundidos y volumen; textos; música, voz, sonidos y ambiente en pistas aparte; una marca por escena;
los medios enlazados DONDE ESTÁN (o a sus proxies).

    exportar(linea, carpeta, para=("davinci", "premiere"))  -> {"davinci": x.fcpxml, "premiere": x.xml, "avisos": [...]}
    fcpxml(linea, destino) · xmeml(linea, destino)          cada formato suelto
    python PROGRAMA/entrega/exportar_linea.py <linea.json> <carpeta>

DaVinci (gratis y Studio) → FCPXML 1.10 · Premiere → XML de Final Cut 7 (xmeml), el único que entiende: rechaza FCPXML y su
OTIO no trae encuadre, volumen ni transiciones. Qué respeta cada uno, y dónde está probado: docs/EDITORES.md.
Lo que un formato no sabe llevar se DICE en «avisos» (nunca se pierde callado). No escribe nada en la carpeta del material.
"""
import json
import math
import os
import re
import subprocess
import sys
import urllib.parse
from fractions import Fraction
from xml.sax.saxutils import escape

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas

FOTOS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".heic", ".webp")
TICKS = 254016000000                 # los «ticks» de Premiere por segundo
DB_MAX = 12.0                        # Premiere no sube de +12 dB en la línea (3,98109 en su XML)
DB_MUDO = -96.0
PISTA_AUDIO = {"musica": "MÚSICA", "voz": "VOZ", "sfx": "SFX", "ambiente": "AMBIENTE"}


# -------------------------------------------------------------------------------------------------- leer la línea
def leer(linea):
    """La línea (dict, o la ruta de su JSON) con sus valores de siempre puestos y en orden. ValueError si no es v1."""
    if not isinstance(linea, dict):
        with open(linea, encoding="utf-8") as f:
            linea = json.load(f)
    if int(linea.get("v") or 0) != 1:
        raise ValueError("no es una línea neutra v1 (v=%r)" % linea.get("v"))
    if linea.get("_leida"):
        return linea
    x = dict(linea, _leida=True)
    x["fps"] = float(x.get("fps") or 24.0)
    x["ancho"], x["alto"] = int(x.get("ancho") or 1920), int(x.get("alto") or 1080)
    x["nombre"] = str(x.get("nombre") or "LINEA").strip()
    x["clips"] = sorted((dict(_clip(c, x["fps"]), _par=n % 2 == 0) for n, c in enumerate(x.get("clips") or ())
                         if int(c.get("dura") or 0) > 0), key=lambda c: (c["pista"], c["desde"]))
    x["audio"] = sorted((_sonido(a) for a in x.get("audio") or () if int(a.get("dura") or 0) > 0 and a.get("ruta")),
                        key=lambda a: (a["pista"], a["desde"]))
    x["textos"] = _sin_repetir([dict(t) for t in x.get("textos") or () if str(t.get("texto") or "").strip()])
    x["transiciones"] = sorted((dict(t) for t in x.get("transiciones") or () if int(t.get("dura") or 0) > 0),
                               key=lambda t: (int(t.get("pista") or 1), int(t.get("en") or 0)))
    x["marcas"] = sorted((dict(m) for m in x.get("marcas") or ()), key=lambda m: int(m.get("cuadro") or 0))
    fin = max([c["desde"] + c["dura"] for c in x["clips"]] + [a["desde"] + a["dura"] for a in x["audio"]] + [1])
    x["cuadros"] = int(x.get("cuadros") or fin)
    x = _gestos(_sin_vacias(x))
    fr = [max(0.0, min(0.45, _num(n))) for n in (x.get("franjas") or ())][:2]
    if len(fr) == 2 and max(fr) > 0.001:               # las franjas negras de TODO el video: una imagen encima, para quitarla si se quiere
        arriba = max([c["pista"] for c in x["clips"]] + [0]) + 1
        x["clips"].append(dict(_clip({"id": "franjas", "tipo": "color", "color": "#000000", "nombre": "FRANJAS", "pista": arriba, "desde": 0,
                                      "dura": x["cuadros"], "efectos": [{"tipo": "franjas", "alto": fr}]}, x["fps"]), _par=True))
        x["pistas"]["video"] = list(x["pistas"]["video"]) + ["FRANJAS"]
    return x


TELON = (0.072, 0.94)          # las barras de cine de DaVinci, medidas cuadro a cuadro (motor_propio.TELON): empiezan a abrirse y acaban aquí


def _gestos(x):
    """Los efectos que en el editor son claves, tal como los pinta motor_propio y para tocarlos: la foto que se aleja despacio («zoom_lento»:
    el Dynamic Zoom de DaVinci, de 1,25 a 1) y las barras de cine, dos mitades negras que se abren como un telón."""
    visto, barras = {}, []                             # lo que se ve cada toma, con sus fundidos
    for t in x["transiciones"]:
        a, b = int(t.get("en") or 0), int(t.get("en") or 0) + int(t["dura"])
        for lado in ("sale", "entra"):
            v = visto.get(t.get(lado), (a, b))
            visto[t.get(lado)] = (min(v[0], a), max(v[1], b))
    for c in x["clips"]:
        tipos = {e.get("tipo") for e in c["efectos"]}
        if "zoom_lento" in tipos and not any(k.get("prop") == "zoom" for k in c["claves"]):
            a, b = visto.get(c["id"], (c["desde"], c["desde"]))
            a, b = min(a, c["desde"]) - c["desde"], max(b - c["desde"], c["dura"]) - 1
            z = _num(c["zoom"], 1.0) or 1.0
            c["claves"] = list(c["claves"]) + [{"prop": "zoom", "cuadro": int(round(a + (b - a) * u)), "valor": z / (0.8 + 0.2 * u), "curva": "lineal"}
                                               for u in ((0.0, 0.25, 0.5, 0.75, 1.0) if b - a >= 8 else (0.0, 1.0))]
        elif c["tipo"] == "color" and "barras" in tipos and not c["claves"]:
            barras.append(c)
    for c in barras:                                   # la otra mitad, en su pista, justo encima: lo que iba arriba sube una
        p = c["pista"]
        for o in x["clips"]:
            o["pista"] += o["pista"] > p
        for t in x["transiciones"]:
            t["pista"] = int(t.get("pista") or 1) + (int(t.get("pista") or 1) > p)
        x["pistas"]["video"].insert(p, "%s 2" % (x["pistas"]["video"][p - 1] if p <= len(x["pistas"]["video"]) else "BARRAS"))
        a, b = int(round(TELON[0] * c["dura"])), max(1, int(round(TELON[1] * c["dura"])))
        mitades = [dict(c, efectos=[{"tipo": "barras", "alto": partes}], id=str(c["id"]) + mas, pista=p + n, claves=[
            {"prop": "y", "cuadro": a, "valor": 0.0, "curva": "suave"}, {"prop": "y", "cuadro": b, "valor": hacia * x["alto"] / 2.0, "curva": "suave"}])
            for n, (partes, hacia, mas) in enumerate((([0.5, 0.0], 1, ""), ([0.0, 0.5], -1, "-abajo")))]
        x["clips"] = sorted([o for o in x["clips"] if o is not c] + mitades, key=lambda o: (o["pista"], o["desde"]))
    return x


def _sin_repetir(textos):
    """(como motor_propio) El mismo título dos veces a la vez —el del pack y su brillo—: solo el más grande."""
    vistos, sal = [], []
    for t in sorted(textos, key=lambda t: -_num(t.get("tam"))):
        n, a = "".join(ch for ch in str(t["texto"]).upper() if ch.isalnum()), int(t.get("desde") or 0)
        b = a + int(t.get("dura") or 0)
        if any(n == v[0] and a < v[2] and b > v[1] for v in vistos):
            continue
        vistos.append((n, a, b))
        sal.append(t)
    return sal


def _sin_vacias(x):
    """Las pistas de imagen y de sonido sin nada dentro no viajan: al abrir la línea se ven solo las que se usan."""
    con_texto = {t.get("clip") or t.get("id") for t in x["textos"]}
    x["clips"] = [c for c in x["clips"] if c["tipo"] != "titulo" or c["id"] in con_texto]
    nombres = {k: list((x.get("pistas") or {}).get(k) or []) for k in ("video", "audio")}
    for k, cosas, usual in (("video", x["clips"], "V%d"), ("audio", x["audio"], "A%d")):
        usadas = sorted({c["pista"] for c in cosas})
        nueva = {p: i + 1 for i, p in enumerate(usadas)}
        nombres[k] = [nombres[k][p - 1] if p <= len(nombres[k]) and nombres[k][p - 1] else
                      (PISTA_AUDIO.get(next(c["de"] for c in cosas if c["pista"] == p), "") if k == "audio" else "") or usual % (i + 1)
                      for i, p in enumerate(usadas)]
        for c in cosas:
            c["pista"] = nueva[c["pista"]]
        if k == "video":
            x["transiciones"] = [dict(t, pista=nueva[int(t.get("pista") or 1)]) for t in x["transiciones"]
                                 if int(t.get("pista") or 1) in nueva]
    x["pistas"] = nombres
    return x


def _clip(c, fps):
    d = {"id": "", "ruta": "", "tipo": "video", "en_s": 0.0, "velocidad": 1.0, "curva": None, "ajuste": "llenar",
         "zoom": 1.0, "x": 0.0, "y": 0.0, "giro": 0.0, "recorte": None, "voltea": "", "opacidad": 1.0, "modo": "normal",
         "entra": 0, "sale": 0, "claves": [], "color": "#000000", "efectos": []}
    d.update({k: v for k, v in c.items() if v is not None})
    d["pista"], d["desde"], d["dura"] = int(d.get("pista") or 1), int(d.get("desde") or 0), int(d["dura"])
    d["curva"] = _curva(d, fps)
    return d


def _sonido(a):
    d = {"id": "", "en_s": 0.0, "velocidad": 1.0, "db": 0.0, "claves_db": [], "entra": 0, "sale": 0, "de": "sfx"}
    d.update({k: v for k, v in a.items() if v is not None})
    d["pista"], d["desde"], d["dura"] = int(d.get("pista") or 1), int(d.get("desde") or 0), int(d["dura"])
    return d


def _curva(c, fps):
    """La curva de velocidad con los puntos justos (los que hacen falta para no salirse 1/4 de cuadro): así en el editor se
    puede tocar, en vez de una clave por cuadro. None si la toma va a velocidad fija."""
    p = [(float(k), float(s)) for k, s in c.get("curva") or ()]
    if len(p) < 2:
        return None
    p.sort()
    tol = 0.25 / max(1.0, float(c.get("fps_fuente") or 24.0))

    def reducir(a, b):
        (k0, s0), (k1, s1) = p[a], p[b]
        peor, j = 0.0, 0
        for i in range(a + 1, b):
            e = abs(p[i][1] - (s0 + (s1 - s0) * (p[i][0] - k0) / max(1e-9, k1 - k0)))
            if e > peor:
                peor, j = e, i
        return reducir(a, j) + reducir(j, b)[1:] if peor > tol else [p[a], p[b]]

    q = reducir(0, len(p) - 1)
    if q[0][0] > 0:                                   # la curva empieza en el primer cuadro del clip
        (k0, s0), (k1, s1) = q[0], q[1]
        q.insert(0, (0.0, max(0.0, s0 - (s1 - s0) / max(1e-9, k1 - k0) * k0)))
    if q[-1][0] < c["dura"]:                          # y acaba en el último
        (k0, s0), (k1, s1) = q[-2], q[-1]
        q.append((float(c["dura"]), s1 + (s1 - s0) / max(1e-9, k1 - k0) * (c["dura"] - k1)))
    if len(q) == 2:                                   # recta: velocidad fija
        c["en_s"], c["velocidad"] = q[0][1], (q[1][1] - q[0][1]) / max(1e-9, q[1][0] - q[0][0]) * fps
        return None
    return q


def segundo(c, k, fps):
    """El segundo de la toma que se ve en el cuadro k del clip."""
    if c.get("curva"):
        p = c["curva"]
        for (k0, s0), (k1, s1) in zip(p, p[1:]):
            if k <= k1:
                return s0 + (s1 - s0) * (k - k0) / max(1e-9, k1 - k0)
        return p[-1][1]
    return c["en_s"] + k / fps * c["velocidad"]


# ------------------------------------------------------------------------------------------------------- los medios
_MEDIOS = {}


def medio(ruta):
    """Lo que hay que decirle al editor de un archivo: {"tipo", "w", "h" (ya derecho), "fps" (Fraction), "dur" (s), "tc" (s
    del código de tiempo de su primer cuadro), "tc_txt", "df", "canales", "hz", "video", "audio"}. Se pregunta una vez."""
    clave = os.path.normcase(os.path.abspath(ruta))
    if clave in _MEDIOS:
        return _MEDIOS[clave]
    foto = ruta.lower().endswith(FOTOS)
    m = {"tipo": "foto" if foto else "video", "w": 0, "h": 0, "fps": Fraction(0), "dur": 0.0, "tc": Fraction(0), "tc_txt": "",
         "df": False, "canales": 0, "hz": 48000, "video": foto, "audio": False}
    if foto:
        m["w"], m["h"] = _tam_foto(ruta)
        _MEDIOS[clave] = m
        return m
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags=timecode,time_reference:stream="
                            "codec_type,codec_tag_string,width,height,avg_frame_rate,r_frame_rate,nb_frames,duration,channels,sample_rate:stream_tags="
                            "timecode,rotate:stream_side_data=rotation:stream_disposition=attached_pic", "-of", "json", ruta],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                           creationflags=rutas.SIN_VENTANA)
        d = json.loads(r.stdout or "{}")
    except Exception:
        d = {}
    fl = d.get("streams") or []
    v = next((s for s in fl if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")), None)
    a = next((s for s in fl if s.get("codec_type") == "audio"), None)
    m["dur"] = _num((d.get("format") or {}).get("duration")) or max([_num(s.get("duration")) for s in fl] or [0.0])
    if v:
        m["video"] = True
        m["w"], m["h"] = int(v.get("width") or 0), int(v.get("height") or 0)
        giro = next((_num(x.get("rotation")) for x in v.get("side_data_list") or () if x.get("rotation") is not None),
                    _num((v.get("tags") or {}).get("rotate")))
        if int(abs(giro)) % 180 == 90:
            m["w"], m["h"] = m["h"], m["w"]
        m["fps"] = _fps_limpio(v.get("avg_frame_rate"), v.get("r_frame_rate"))
        n = int(_num(v.get("nb_frames")))             # (en los de celular los cuadros no van parejos: manda la duración)
        m["dur"] = _num(v.get("duration")) or (n / float(m["fps"]) if n and m["fps"] else m["dur"])
        tc, de = next(((t, s.get("codec_tag_string")) for s in fl for t in [(s.get("tags") or {}).get("timecode")] if t),
                      (((d.get("format") or {}).get("tags") or {}).get("timecode") or "", ""))
        if tc and de == "rtmd" and m["fps"].denominator == 1001 and _sony_salta(ruta):
            tc = tc[:8] + ";" + tc[9:]                # ffprobe no dice que las Sony saltan cuadros, y DaVinci sí lo sabe
        if tc:
            m["tc"], m["df"] = _segundos_tc(tc, m["fps"])
            m["tc_txt"] = tc if m["tc"] else ""
    if a:
        m["audio"], m["canales"] = True, int(a.get("channels") or 2)
        m["hz"] = int(_num(a.get("sample_rate")) or 48000)
        if not v:
            m["tipo"] = "audio"
            muestras = _num(((d.get("format") or {}).get("tags") or {}).get("time_reference"))
            m["tc"] = Fraction(int(muestras), m["hz"])          # los WAV de estudio traen su hora: DaVinci la cuenta
    if fl:                                            # un fallo pasajero (disco dormido) no se recuerda
        _MEDIOS[clave] = m
    return m


def _sony_salta(ruta):
    """Si el código de tiempo de una cámara Sony salta cuadros (29,97 «drop frame»): lo dice su ficha, dentro del archivo
    (LtcChange: el 4 de las decenas de los cuadros). Sin ficha, sí: es como vienen de fábrica."""
    import struct
    try:
        with open(ruta, "rb") as f:
            f.seek(0, 2)
            n, p = f.tell(), 0
            for _ in range(64):
                f.seek(p)
                h = f.read(16)
                if len(h) < 16:
                    break
                s, t = struct.unpack(">I4s", h[:8])
                s = struct.unpack(">Q", h[8:16])[0] if s == 1 else s
                if t == b"meta":
                    f.seek(p)
                    m = re.search(rb'<LtcChange [^>]*value="(\d)', f.read(min(s, 4 << 20)))
                    if m:
                        return int(m.group(1)) >= 4
                if s < 8 or p + s >= n:
                    break
                p += s
    except (OSError, ValueError, struct.error):
        pass
    return True


def _mirar_medios(x, proxies):
    """Una ffprobe por archivo de la línea, varias a la vez."""
    from concurrent.futures import ThreadPoolExecutor
    rutas_ = sorted({proxies(r["ruta"]) for r in x["clips"] + x["audio"] if r.get("ruta") and os.path.isfile(r["ruta"])})
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(medio, rutas_))


def _num(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def _fps_limpio(avg, r):
    """Los cuadros por segundo de verdad: 24000/1001, 30000/1001, 25, 60… Un celular guarda cuadros desparejos: su «r» puede
    decir 120 con 28 de media; entonces vale el de siempre más cercano a la media."""
    x = []
    for t in (avg, r):
        try:
            f = Fraction(str(t))
        except (ValueError, ZeroDivisionError):
            f = Fraction(0)
        x.append(float(f) if 5 <= f <= 240 else 0.0)
    media, base = x[0] or x[1], x[1] or x[0]
    if not media:
        return Fraction(30)
    if abs(base / media - 1.0) < 0.03:
        return fps_exacto(base)
    return min((Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001), Fraction(50), Fraction(60000, 1001),
                Fraction(120000, 1001), Fraction(240000, 1001)), key=lambda f: abs(math.log(float(f) / media)))


def fps_exacto(fps):
    """24, 25, 30, 60… o sus parientes de TV (23,976 = 24000/1001)."""
    n = int(round(fps))
    if abs(fps - n) < 0.002:
        return Fraction(n)
    if abs(fps - n * 1000.0 / 1001.0) < 0.004:
        return Fraction(n * 1000, 1001)
    return Fraction(fps).limit_denominator(1001)


def _segundos_tc(tc, fps):
    """(segundos exactos, salta cuadros) de «07:40:12;18» con esos cuadros por segundo."""
    m = re.match(r"\s*(\d+):(\d+):(\d+)([:;.,])(\d+)", str(tc))
    if not m or not fps:
        return Fraction(0), False
    h, mi, s, sep, f = int(m[1]), int(m[2]), int(m[3]), m[4], int(m[5])
    n = int(round(float(fps)))
    total = (h * 3600 + mi * 60 + s) * n + f
    df = sep in ";.," and fps.denominator == 1001 and n % 30 == 0
    if df:
        minutos = h * 60 + mi
        total -= (n // 15) * (minutos - minutos // 10)
    return Fraction(total) / fps, df


def _tam_foto(ruta):
    try:
        from PIL import Image
        with Image.open(ruta) as im:
            w, h = im.size
            if (im.getexif() or {}).get(274) in (5, 6, 7, 8):         # de pie por su marca de giro
                w, h = h, w
            return w, h
    except Exception:
        return 0, 0


def con_proxies(ruta):
    """El proxy de esa toma si el programa lo hizo (editable.ruta_proxy); si no, la misma toma."""
    try:
        import editable
        p = editable.ruta_proxy(ruta)
        return p if p and os.path.isfile(p) else ruta
    except Exception:
        return ruta


# ------------------------------------------------------------------------------------------------ textos como capa
def _archivo_fuente(nombre, peso=""):
    """El archivo de esa letra: las del programa y las instaladas en el equipo. '' si no está."""
    pide = re.sub(r"[^a-z0-9]", "", (str(nombre or "") + str(peso or "")).lower())
    solo = re.sub(r"[^a-z0-9]", "", str(nombre or "").lower())
    dirs = list(rutas.carpetas_fuentes()) if hasattr(rutas, "carpetas_fuentes") else []
    if rutas.ES_WIN:
        dirs += [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
    else:
        dirs += ["/Library/Fonts", "/System/Library/Fonts", "/System/Library/Fonts/Supplemental", os.path.expanduser("~/Library/Fonts")]
    mejor = ""
    for d in dirs:
        try:
            archivos = os.listdir(d)
        except OSError:
            continue
        for a in archivos:
            base, ext = os.path.splitext(a)
            if ext.lower() not in (".ttf", ".otf", ".ttc"):
                continue
            b = re.sub(r"[^a-z0-9]", "", base.lower())
            if b == pide:
                return os.path.join(d, a)
            if not mejor and solo and (b in (solo, solo + "regular") or b.startswith(solo)):
                mejor = os.path.join(d, a)
    return mejor


def capa_textos(textos, ancho, alto, destino):
    """Un PNG transparente del tamaño de la línea con esos textos puestos en su sitio (lo que se ve en el video)."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for t in textos:
        tam = max(8, int(round(_num(t.get("tam"), alto * 0.05))))
        ruta = _archivo_fuente(t.get("fuente"), t.get("peso")) or _archivo_fuente("Montserrat", "Medium")
        letra = ImageFont.truetype(ruta, tam) if ruta else ImageFont.load_default(tam)
        x, y = _num(t.get("x"), 0.5) * ancho, _num(t.get("y"), 0.5) * alto
        d.multiline_text((x, y), str(t["texto"]), font=letra, fill=_rgb(t.get("color")) + (255,), anchor="mm", align="center",
                         spacing=tam * 0.2)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    im.save(destino)
    return destino


def capa_color(color, ancho, alto, destino):
    from PIL import Image
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    Image.new("RGB", (ancho, alto), _rgb(color)).save(destino)
    return destino


def capa_barras(color, partes, ancho, alto, destino):
    """Las barras de cine: arriba y abajo (partes del alto), y el centro transparente."""
    from PIL import Image
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    im = Image.new("RGBA", (ancho, alto), _rgb(color) + (0,))
    a, b = (int(round(max(0.0, min(0.5, p)) * alto)) for p in partes)
    if a:
        im.paste(_rgb(color) + (255,), (0, 0, ancho, a))
    if b:
        im.paste(_rgb(color) + (255,), (0, alto - b, ancho, alto))
    im.save(destino)
    return destino


def _rgb(c):
    c = str(c or "#FFFFFF").lstrip("#")
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (255, 255, 255)


# ---------------------------------------------------------------------------------------------- cuentas compartidas
def escala_base(c, m, ancho, alto):
    """Cuánto se agranda la toma para entrar en el cuadro (1 = píxel a píxel): llenarlo, o verse entera."""
    if not m["w"] or not m["h"]:
        return 1.0
    a, b = ancho / float(m["w"]), alto / float(m["h"])
    return min(a, b) if c["ajuste"] == "entera" else max(a, b)


def claves_de(c, prop):
    """[(cuadro, valor, curva)] de esa propiedad, con el valor fijo si no tiene claves."""
    k = sorted((int(x.get("cuadro") or 0), _num(x.get("valor")), str(x.get("curva") or "lineal")) for x in c["claves"]
               if x.get("prop") == prop)
    return k


def claves_db(a):
    """El volumen de un sonido: (dB fijo, [(cuadro, dB)]) con sus fundidos ya puestos como claves (así se tocan)."""
    k = sorted((int(q), max(DB_MUDO, _num(v))) for q, v in a["claves_db"])
    fijo = max(DB_MUDO, _num(a["db"]))

    def en(q):
        if not k:
            return fijo
        if q <= k[0][0]:
            return k[0][1]
        for (q0, v0), (q1, v1) in zip(k, k[1:]):
            if q <= q1:
                return v0 + (v1 - v0) * (q - q0) / float(max(1, q1 - q0))
        return k[-1][1]

    e, s, n = max(0, int(a["entra"] or 0)), max(0, int(a["sale"] or 0)), a["dura"]
    e, s = min(e, n // 2), min(s, n // 2)
    if not e and not s:
        return (k[0][1], []) if len(k) == 1 else (fijo, k)
    dentro = [(q, v) for q, v in k if e < q < n - s]
    sal = ([(0, DB_MUDO), (e, en(e))] if e else [(0, en(0))]) + dentro + ([(n - s, en(n - s)), (n, DB_MUDO)] if s else [(n, en(n))])
    return fijo, sal


def claves_opacidad(c):
    """La opacidad 0-100 de una toma con su entrada y su salida: (fija, [(cuadro, valor)])."""
    k = [(q, v * 100.0) for q, v, _ in claves_de(c, "opacidad")]
    fijo = max(0.0, min(100.0, _num(c["opacidad"], 1.0) * 100.0))
    e, s, n = max(0, int(c["entra"] or 0)), max(0, int(c["sale"] or 0)), c["dura"]
    if e + s > n:
        e, s = min(e, n // 2), min(s, n // 2)
    if not e and not s:
        return fijo, k

    def en(q):
        if not k:
            return fijo
        if q <= k[0][0]:
            return k[0][1]
        for (q0, v0), (q1, v1) in zip(k, k[1:]):
            if q <= q1:
                return v0 + (v1 - v0) * (q - q0) / float(max(1, q1 - q0))
        return k[-1][1]

    dentro = [(q, v) for q, v in k if e < q < n - s]
    return fijo, ([(0, 0.0), (e, en(e))] if e else [(0, en(0))]) + dentro + ([(n - s, en(n - s)), (n, 0.0)] if s else [(n, en(n))])


def _seguro(n):
    return re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", str(n)).strip(" .") or "linea"


def _fuente_de(c, x, capas, proxies):
    """(ruta, medio) de lo que enseña ese clip: su toma, o la capa hecha para los textos y los colores."""
    if c["tipo"] in ("titulo", "color"):
        ruta = capas.get(c["id"] or id(c)) or ""
        return ruta, medio(ruta) if ruta else None
    ruta = proxies(c["ruta"])
    m = medio(ruta)
    if not m["w"] or not m["h"]:                      # no se pudo mirar (falta, o el disco no contesta): como la línea
        m = dict(m, w=x["ancho"], h=x["alto"], video=True, dur=m["dur"] or segundo(c, c["dura"], x["fps"]) + 1.0)
    return ruta, m


def _sobra(c, x, lado, proxies):
    """Cuántos cuadros de más tiene la toma antes de su principio (izq) o después de su final (der): lo que una transición
    le puede pedir."""
    if c["tipo"] != "video":
        return 10 ** 6
    fps = x["fps"]
    if lado == "izq":
        v = (segundo(c, 1, fps) - segundo(c, 0, fps)) * fps
        return int(segundo(c, 0, fps) * fps / v + 1e-6) if v > 1e-3 else 10 ** 6
    n, d = c["dura"], medio(proxies(c["ruta"]))["dur"]
    v = (segundo(c, n, fps) - segundo(c, n - 1, fps)) * fps
    return max(0, int((d - segundo(c, n, fps)) * fps / v + 1e-6)) if v > 1e-3 and d else 10 ** 6


def _transiciones_de(x, pista, clips, proxies=None):
    """Las transiciones de una pista con sus dos tomas («_izq» la que acaba en el corte, «_der» la que empieza), recortadas a
    lo que cada toma tiene de más (si no, el editor enseña un cuadro parado o no la pone)."""
    proxies = proxies or (lambda r: r)
    sal = []
    for t in x["transiciones"]:
        if int(t.get("pista") or 1) != pista:
            continue
        t = dict(t)
        en, dura = int(t.get("en") or 0), int(t["dura"])
        corte = int(t.get("corte", en + dura // 2))
        izq = next((c for c in clips if c["desde"] < corte and abs(c["desde"] + c["dura"] - corte) <= 1), None)
        der = next((c for c in clips if abs(c["desde"] - corte) <= 1), None)
        if izq is None and der is None:
            continue
        corte = der["desde"] if der is not None else izq["desde"] + izq["dura"]
        a = min(max(0, corte - en), _sobra(der, x, "izq", proxies) if der is not None else 10 ** 6,
                izq["dura"] if izq is not None else 0)
        b = min(max(0, en + dura - corte), _sobra(izq, x, "der", proxies) if izq is not None else 10 ** 6,
                der["dura"] if der is not None else 0)
        if der is None:                               # se va a la nada: toda antes del corte
            a, b = min(dura, izq["dura"]), 0
        elif izq is None:
            a, b = 0, min(dura, der["dura"])
        if a + b < 2:
            continue
        t.update(en=corte - a, dura=a + b, corte=corte, _izq=izq, _der=der)
        if sal and sal[-1]["en"] + sal[-1]["dura"] > t["en"]:            # dos mezclas no se pisan
            continue
        sal.append(t)
    return sal


TEXTOS_APAGADOS = "TEXTOS PARA CAMBIAR"      # pista apagada: los mismos textos como títulos del editor


def _filas_de_textos(x):
    """[[(clip, [textos])]] de los títulos en tantas pistas como hagan falta para que no se pisen."""
    por, filas = {}, []
    for t in x["textos"]:
        por.setdefault(t.get("clip") or t.get("id"), []).append(t)
    for c in sorted((c for c in x["clips"] if c["tipo"] == "titulo" and por.get(c["id"])), key=lambda c: c["desde"]):
        fila = next((f for f in filas if f[-1][0]["desde"] + f[-1][0]["dura"] <= c["desde"]), None)
        if fila is None:
            filas.append([])
            fila = filas[-1]
        fila.append((c, sorted(por[c["id"]], key=lambda t: _num(t.get("y"), 0.5))))
    return filas


# ------------------------------------------------------------------------------- DaVinci (gratis y Studio): OTIO
# OpenTimelineIO con lo que DaVinci escribe y lee de lo suyo («Resolve_OTIO»): encuadre con claves, recorte, espejo,
# opacidad, modo, velocidad, fundidos, volumen con claves, títulos suyos, transiciones, marcas y nombres de pista. Con
# FCPXML se pierden el espejo, los nombres de las pistas y los fundidos. DaVinci es delicado con los números: un «0» donde
# espera «0.0» (o un entero con decimales) tira la línea entera sin decir nada; por eso _d() y los tipos de cada valor.
_R = "Resolve_OTIO"
MODOS_DV = {"pantalla": "screen", "suma": "add", "multiplica": "multiply"}
_HTML = ('<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.0//EN" "http://www.w3.org/TR/REC-html40/strict.dtd">\n<html><head><meta '
         'name="qrichtext" content="1" /><style type="text/css">\np, li { white-space: pre-wrap; }\n</style></head><body '
         "style=\" font-family:'MS Shell Dlg 2'; font-size:8.25pt; font-weight:400; font-style:normal;\">\n%s</body></html>")


def _d(x):
    return float(round(float(x), 9))


def _valor(pid, valor, usual, tipo, minimo=None, maximo=None, claves=None, con_claves=True):
    v = {"Default Parameter Value": usual, "Parameter ID": pid, "Parameter Value": valor, "Variant Type": tipo}
    if con_claves:
        v["Key Frames"] = claves or {}
    if minimo is not None:
        v["minValue"], v["maxValue"] = _d(minimo), _d(maximo)
    return v


def _claves_dv(ks, f=lambda v: v):
    """{cuadro: {"Value", …}} de unas claves [(cuadro, valor, curva)]. «suave» lleva las asas planas a un tercio, como las
    pone DaVinci con «Ease In/Out»."""
    ks = _con_fijas(ks)
    sal = {}
    for i, (q, v, cu) in enumerate(ks):
        k = {"Value": _d(f(v)), "Variant Type": "Double"}
        if cu == "suave":
            if i:
                k["InBez"] = {"InBez": [_d(-(q - ks[i - 1][0]) / 3.0), 0.0], "Variant Type": "POINTF"}
            if i + 1 < len(ks):
                k["OutBez"] = {"OutBez": [_d((ks[i + 1][0] - q) / 3.0), 0.0], "Variant Type": "POINTF"}
        sal[str(int(q))] = k
    return sal


def _grupo(nombre, tipo, valores, mostrar=1, llamado=None):
    return {"Display Type": mostrar, "Effect Name": nombre, "Enabled": True, "Name": llamado or nombre, "Parameters": valores,
            "Type": tipo}


def _efecto_dv(*a, **k):
    return {"OTIO_SCHEMA": "Effect.1", "metadata": {_R: _grupo(*a, **k)}, "name": "", "effect_name": "Resolve Effect"}


class _Otio:
    """Escribe la línea en OTIO para DaVinci."""

    def __init__(self, x, capas, proxies, avisos):
        self.x, self.capas, self.proxies, self.avisos = x, capas, proxies, avisos
        self.fps, self.tasa = x["fps"], float(fps_exacto(x["fps"]))
        self.ligas = {}

    def t(self, cuadros):
        return {"OTIO_SCHEMA": "RationalTime.1", "rate": self.tasa, "value": float(cuadros)}

    def rango(self, desde, dura):
        return {"OTIO_SCHEMA": "TimeRange.1", "duration": self.t(dura), "start_time": self.t(desde)}

    def hueco(self, dura):
        return {"OTIO_SCHEMA": "Gap.1", "metadata": {}, "name": "", "source_range": self.rango(0, dura), "effects": [], "markers": [],
                "enabled": True}

    def toma(self, ruta, m, nombre, en_s, dura, efectos, meta):
        """Un clip de la línea. Los tiempos de la toma van desde su código de tiempo, en cuadros de la línea."""
        tc = 0.0 if m["tipo"] == "foto" else float(m["tc"]) * self.tasa
        hay = self.rango(0, 1) if m["tipo"] == "foto" else self.rango(round(tc), max(1, int(m["dur"] * self.tasa + 0.01)))
        ini = 0 if m["tipo"] == "foto" else round(tc + max(0.0, en_s) * self.tasa)      # (con decimales DaVinci corta, no redondea)
        return {"OTIO_SCHEMA": "Clip.2", "metadata": {_R: meta}, "name": nombre, "source_range": self.rango(ini, dura),
                "effects": efectos, "markers": [], "enabled": True, "active_media_reference_key": "DEFAULT_MEDIA",
                "media_references": {"DEFAULT_MEDIA": {
                    "OTIO_SCHEMA": "ExternalReference.1", "metadata": {}, "name": os.path.basename(ruta), "available_range": hay,
                    "available_image_bounds": None, "target_url": os.path.abspath(ruta)}}}

    def velocidad(self, c, m):
        """El cambio de velocidad: uno fijo, o la gráfica [[segundo en la línea, segundo de la toma, curva, …]…]."""
        if m["tipo"] == "foto":
            return []
        if c.get("curva"):
            p, f = c["curva"], self.tasa
            v0 = (p[1][1] - p[0][1]) / max(1e-9, p[1][0] - p[0][0])
            antes = p[0][1] / v0 if v0 > 1e-6 else 0.0          # la gráfica cuenta desde el principio de la toma
            ks = [[0.0, 0.0, False, 0.0, 0.0, 0.0, 0.0]] if antes > 0.01 else []
            ks += [[_d((antes + q) / f), _d(s), False, 0.0, 0.0, 0.0, 0.0] for q, s in p[(1 if antes > 0.01 else 0):]]
            if m["dur"] > p[-1][1] + 0.05:
                ks.append([_d((antes + p[-1][0]) / f + m["dur"] - p[-1][1]), _d(m["dur"]), False, 0.0, 0.0, 0.0, 0.0])
            return [{"OTIO_SCHEMA": "TimeEffect.1", "name": "", "effect_name": "", "metadata": {_R: {
                "Key Frames": ks, "Retime Mode": "NONE", "Speed Ratio": _d(ks[-1][1] / ks[-1][0]) if ks[-1][0] else 1.0}}}]
        if abs(c["velocidad"] - 1.0) < 1e-4:
            return []
        if abs(c["velocidad"]) < 1e-4:
            return [{"OTIO_SCHEMA": "FreezeFrame.1", "name": "", "effect_name": "", "time_scalar": 0.0, "metadata": {}}]
        return [{"OTIO_SCHEMA": "LinearTimeWarp.1", "name": "", "effect_name": "", "time_scalar": _d(c["velocidad"]),
                 "metadata": {_R: {"Retime Mode": "NONE"}}}]

    def imagen(self, c, m):
        """Los efectos de DaVinci de una toma. Pan, Tilt y el recorte van en partes de la toma ya agrandada."""
        W, H = self.x["ancho"], self.x["alto"]
        s0 = escala_base(c, m, W, H)
        w, h = max(1.0, (m["w"] or W) * s0), max(1.0, (m["h"] or H) * s0)
        z, px, py, g = (claves_de(c, p) for p in ("zoom", "x", "y", "giro"))
        zoom = _num(c["zoom"], 1.0) or 1.0
        v = []
        if abs(zoom - 1) > 1e-6 or z:
            for eje in ("transformationZoomX", "transformationZoomY"):
                v.append(_valor(eje, _d(z[0][1] if z else zoom), 1.0, "Double", 0, 100, _claves_dv(z)))
            v.append(_valor("transformationZoomLink", True, False, "Bool", con_claves=False))
        for eje, ks, fijo, lado in (("transformationPan", px, c["x"], w), ("transformationTilt", py, c["y"], h)):
            if abs(_num(fijo)) > 0.01 or ks:
                lim = lambda n, lado=lado: max(-4.0, min(4.0, _num(n) / lado))      # noqa: E731
                v.append(_valor(eje, _d(lim(ks[0][1] if ks else fijo)), 0.0, "Double", -4, 4, _claves_dv(ks, lim)))
        if abs(_num(c["giro"])) > 1e-3 or g:             # (la marca de giro del archivo la aplica DaVinci él solo, también la de 180)
            v.append(_valor("transformationRotationAngle", _d(g[0][1] if g else _num(c["giro"])), 0.0, "Double", -100000,
                            100000, _claves_dv(g)))
        for letra, eje in (("h", "transformationFlipX"), ("v", "transformationFlipY")):
            if letra in str(c["voltea"] or ""):
                v.append(_valor(eje, True, False, "Bool", con_claves=False))
        sal = [_efecto_dv("Transform", 2, v)] if v else []
        r = [max(0.0, min(1.0, _num(n))) for n in (c["recorte"] or ())]
        if len(r) == 4 and max(r) > 0.0005:
            sal.append(_efecto_dv("Cropping", 3, [_valor(n, _d(q), 0.0, "Double", 0, 1) for n, q in zip(
                ("cropLeft", "cropRight", "cropTop", "cropBottom"), r) if q > 0.0005]))
        cuadros = {"repite": 1, "mezcla": 2, "inventa": 3}.get(c.get("entre_cuadros"))
        sal.append(_efecto_dv("Retime and Scaling", 22, ([_valor("retime process", cuadros, 0, "UInt")] if cuadros else []) + [
            _valor("scale", 2 if c["ajuste"] == "entera" else 3, 0, "UInt")]))
        op, ko = max(0.0, min(100.0, _num(c["opacidad"], 1.0) * 100.0)), claves_de(c, "opacidad")
        comp = []
        if c["modo"] in MODOS_DV:
            comp.append(_valor("composite mode", _MODO_NUM[MODOS_DV[c["modo"]]], 0, "UInt"))
        if op < 99.95 or ko:
            comp.append(_valor("opacity", _d(ko[0][1] * 100 if ko else op), 100.0, "Double", 0, 100, _claves_dv(ko, lambda n: n * 100.0)))
        if comp:
            sal.append(_efecto_dv("Composite", 1, comp))
        return sal + self.fundidos(c, "videoFaderIn", "videoFaderOut", "Video Faders", 36, 3)

    def fundidos(self, c, a, b, nombre, tipo, mostrar):
        e, s = max(0, int(c["entra"] or 0)), max(0, int(c["sale"] or 0))
        v = [_valor(n, _d(q), 0.0, "Double", con_claves=False) for n, q in ((a, e), (b, s)) if q]
        return [_efecto_dv(nombre, tipo, v, mostrar)] if v else []

    def titulo(self, c, ts):
        """Un título «Text» de DaVinci (se edita en su Inspector) con sus renglones; cada uno con su letra, tamaño y color."""
        def tramo(t, linea):
            fam, peso = str(t.get("fuente") or "Open Sans"), str(t.get("peso") or "")
            gordo = peso.lower() in ("bold", "negrita", "700", "600", "semibold", "extrabold", "black", "800", "900")
            if peso and not gordo and peso.lower() not in ("regular", "normal", "400", "book") and peso.lower() not in fam.lower():
                fam += " " + peso                      # «Montserrat Light» es su propia familia para DaVinci
            return ("<p align=\"center\" style=\" margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px; "
                    "-qt-block-indent:0; text-indent:0px; line-height:0; -qt-line-height-type: line-distance;\"><span style=\" "
                    "font-family:'%s'; font-size:%spt; font-weight:%d; color:%s;\">%s</span></p>") % (
                        escape(fam), _g(_num(t.get("tam"), 60)), 600 if gordo else 400, _hex(t.get("color")), escape(linea))
        filas = [tramo(t, r) for t in ts for r in str(t["texto"]).split("\n")]
        x = sum(_num(t.get("x"), 0.5) for t in ts) / len(ts)
        y = (min(_num(t.get("y"), 0.5) for t in ts) + max(_num(t.get("y"), 0.5) for t in ts)) / 2.0
        valores = [_valor("rich text", "\n".join(str(t["texto"]) for t in ts), "Title", "String", con_claves=False),
                   {"Parameter ID": "title blob", "Title HTML": _HTML % "\n".join(filas)},
                   _valor("anchor", 4, 4, "UInt", con_claves=False),
                   _valor("position", [_d(x), _d(1.0 - y)], [0.51, 0.5], "POINTF")]
        ref = {"OTIO_SCHEMA": "GeneratorReference.1", "metadata": {_R: {"Generator Type": "Rich"}}, "name": "Text",
               "available_range": None, "available_image_bounds": None, "generator_kind": "Rich",
               "parameters": {_R: [_grupo("Rich Text", 24, valores, 0)]}}
        nombre = " ".join(str(ts[0]["texto"]).split())[:60]
        ef = self.fundidos(c, "videoFaderIn", "videoFaderOut", "Video Faders", 36, 3)
        return {"OTIO_SCHEMA": "Clip.2", "metadata": {_R: {}}, "name": nombre, "source_range": self.rango(0, c["dura"]), "effects": ef,
                "markers": [], "enabled": True, "active_media_reference_key": "DEFAULT_MEDIA", "media_references": {"DEFAULT_MEDIA": ref}}

    def transicion(self, t):
        """La mezcla: DaVinci la quiere entre los dos clips, con cuánto coge de cada lado."""
        a, b, n = t["corte"] - t["en"], t["en"] + t["dura"] - t["corte"], t["dura"]
        tipo = t.get("tipo")
        curva = {"0": {"Value": 0.0, "Variant Type": "Double"}, str(n): {"Value": 1.0, "Variant Type": "Double"}}
        if tipo in ("negro", "blanco"):
            nombre, num, v = "Dip To Color Dissolve", 11, [] if tipo == "negro" else [
                _valor("color", "#ffffff", "#000000", "Color", con_claves=False)]
        elif tipo == "empuje":
            nombre, num, v = "Push", 50, []
        elif tipo == "barrido":
            nombre, num, v = "Edge Wipe", 13, []
        else:
            nombre, num = "Cross Dissolve", 9
            v = [_valor("transitionCustomCurvesKeyframes", 0.0, 0.0, "Double", 0, 1, curva)]
            if tipo not in ("disolver", None):
                self.avisos.add("Una transición «%s» entra como disolvencia." % (t.get("nombre") or tipo))
        return {"OTIO_SCHEMA": "Transition.1", "name": nombre, "in_offset": self.t(a), "out_offset": self.t(b),
                "transition_type": "SMPTE_Dissolve" if num == 9 else "Custom_Transition",
                "metadata": {_R: {"Effects": _grupo(nombre, num, v), "Transition Type": nombre}}}

    def pista(self, nombre, tipo, hijos, meta):
        return {"OTIO_SCHEMA": "Track.1", "metadata": {_R: dict(meta, Locked=False)}, "name": nombre, "source_range": None, "effects": [],
                "markers": [], "enabled": True, "kind": tipo, "children": hijos}

    def documento(self, inicio=3600):
        x, pistas = self.x, []
        por = {}
        for c in x["clips"]:
            por.setdefault(c["pista"], []).append(c)
        for a in x["audio"]:                          # la voz con su imagen: se mueven juntas
            c = next((c for c in x["clips"] if c["ruta"] == a["ruta"] and c["desde"] == a["desde"] and c["dura"] == a["dura"]
                      and abs(segundo(c, 0, self.fps) - a["en_s"]) < 1.5 / self.fps), None)
            if c is not None and id(c) not in self.ligas:
                self.ligas[id(c)] = self.ligas[id(a)] = len(self.ligas) // 2 + 1
        nv, na = ((x.get("pistas") or {}).get(k) or [] for k in ("video", "audio"))
        for n in range(1, max(por or {1: 0}) + 1):
            cs, hijos, pos = por.get(n, []), [], 0
            trs = _transiciones_de(x, n, cs, self.proxies)
            for c in cs:
                antes = next((t for t in trs if t["_der"] is c), None)
                luego = next((t for t in trs if t["_izq"] is c and t["_der"] is None), None)
                if c["desde"] < pos:                  # pisado por el de antes: no cabe en su pista
                    self.avisos.add("Un clip se pisaba con otro en la pista %d y se saltó." % n)
                    continue
                if c["desde"] > pos:
                    hijos.append(self.hueco(c["desde"] - pos))
                if antes is not None:
                    hijos.append(self.transicion(antes))
                hijos.append(self.un_clip(c))
                if luego is not None:
                    hijos.append(self.transicion(luego))
                pos = c["desde"] + c["dura"]
            pistas.append(self.pista(nv[n - 1] if n <= len(nv) and nv[n - 1] else "V%d" % n, "Video", hijos, {}))
        for i, fila in enumerate(_filas_de_textos(x)):
            hijos, pos = [], 0
            for c, ts in fila:
                if c["desde"] > pos:
                    hijos.append(self.hueco(c["desde"] - pos))
                hijos.append(self.titulo(c, ts))
                pos = c["desde"] + c["dura"]
            pistas.append(dict(self.pista(TEXTOS_APAGADOS + (" %d" % (i + 1) if i else ""), "Video", hijos, {}), enabled=False))
        suena = {}
        for a in x["audio"]:
            suena.setdefault(a["pista"], []).append(a)
        for n in sorted(suena):
            hijos, pos = [], 0
            for a in suena[n]:
                ruta = self.proxies(a["ruta"])
                m = medio(ruta)
                if a["desde"] < pos or (not m["audio"] and os.path.isfile(ruta)):
                    self.avisos.add("Un sonido no cupo en su pista (o su archivo no tiene sonido): %s" % os.path.basename(ruta))
                    continue
                if a["desde"] > pos:
                    hijos.append(self.hueco(a["desde"] - pos))
                fijo = max(-100.0, min(30.0, _num(a["db"])))
                ks = sorted((int(q), max(-100.0, min(30.0, _num(v))), "lineal") for q, v in a["claves_db"])
                v = [_valor("volume", _d(ks[0][1] if ks else fijo), 0.0, "Double", -100, 30, _claves_dv(ks))]
                v += [_valor(k, _d(q), 0.0, "Double", con_claves=False) for k, q in (
                    ("faderIn", int(a["entra"] or 0)), ("faderOut", int(a["sale"] or 0))) if q]
                can = 1 if m["canales"] == 1 else 2
                meta = {"Channels": [{"Source Channel ID": k, "Source Track ID": 0} for k in range(can)]}
                if id(a) in self.ligas:
                    meta["Link Group ID"] = self.ligas[id(a)]
                hijos.append(self.toma(ruta, m, os.path.basename(ruta), a["en_s"], a["dura"], self.velocidad(a, m) + [
                    _efecto_dv("Fairlight Clip Volume and Fades", 62, v, 1, "Volume")], meta))
                pos = a["desde"] + a["dura"]
            nombre = na[n - 1] if n <= len(na) and na[n - 1] else PISTA_AUDIO.get(suena[n][0]["de"], "A%d" % n)
            pistas.append(self.pista(nombre, "Audio", hijos, {"Audio Type": "Stereo", "SoloOn": False}))
        marcas = [{"OTIO_SCHEMA": "Marker.2", "metadata": {_R: {"Keywords": [], "Note": str(m.get("nota") or "")}},
                   "name": str(m.get("nombre") or ""), "color": _COLOR_MARCA.get(str(m.get("color") or "").lower(), "BLUE"),
                   "comment": str(m.get("nota") or ""),
                   "marked_range": self.rango(int(m.get("cuadro") or 0), max(1, int(m.get("dura") or 1)))} for m in x["marcas"]]
        doc = {"OTIO_SCHEMA": "Timeline.1", "metadata": {_R: {"Resolve OTIO Meta Version": "1.0"}}, "name": x["nombre"],
               "global_start_time": self.t(round(inicio * self.tasa)),
               "tracks": {"OTIO_SCHEMA": "Stack.1", "metadata": {}, "name": "", "source_range": None, "effects": [], "markers": marcas,
                          "enabled": True, "children": pistas}}
        return json.dumps(doc, ensure_ascii=False, indent=1)

    def un_clip(self, c):
        ruta, m = _fuente_de(c, self.x, self.capas, self.proxies)
        if not ruta:
            return self.hueco(c["dura"])
        nombre = os.path.basename(ruta) if c["tipo"] in ("video", "foto") else os.path.splitext(os.path.basename(ruta))[0]
        meta = {"Link Group ID": self.ligas[id(c)]} if id(c) in self.ligas else {}
        return self.toma(ruta, m, nombre, segundo(c, 0, self.fps), c["dura"], self.velocidad(c, m) + self.imagen(c, m), meta)


_MODO_NUM = {"add": 1, "subtract": 2, "difference": 3, "multiply": 4, "screen": 5}
_COLOR_MARCA = {"blue": "BLUE", "cyan": "CYAN", "green": "GREEN", "yellow": "YELLOW", "red": "RED", "pink": "PINK", "purple": "PURPLE",
                "fuchsia": "MAGENTA", "rose": "PINK", "lavender": "PURPLE", "sky": "CYAN", "mint": "GREEN", "lemon": "YELLOW",
                "sand": "ORANGE", "cocoa": "ORANGE", "cream": "WHITE"}


def _hex(c):
    return "#%02x%02x%02x" % _rgb(c)


def otio(linea, destino, capas=None, proxies=None, avisos=None):
    """La línea en OTIO para DaVinci (gratis o Studio, 18 o más nuevo). Los textos van dibujados (capas_de) y, apagados en
    otra pista, como títulos suyos para cambiarlos. Devuelve su ruta."""
    x = leer(linea)
    avisos = avisos if avisos is not None else set()
    capas = capas if capas is not None else capas_de(x, os.path.join(os.path.dirname(destino), "CAPAS"))
    return _guardar(destino, _Otio(x, capas, proxies or (lambda r: r), avisos).documento())


# ------------------------------------------------------------------------------ Premiere: XML de Final Cut 7 (xmeml)
def _url_premiere(ruta):
    """La ruta como la escribe el propio Premiere (comparado con lo que él exporta): «file://localhost/C%3a/…», con las
    cifras en minúscula y los paréntesis, corchetes y comas SIN tocar. Con «%28» no encuentra la toma, y con muchas dice
    que el proyecto está dañado (y las tomas de este programa llevan paréntesis en el nombre)."""
    u = urllib.parse.quote(os.path.abspath(ruta).replace("\\", "/"), safe="/()[]&~!$'*+,;=@_-.", encoding="utf-8")
    return "file://localhost/" + re.sub(r"%[0-9A-F]{2}", lambda m: m.group(0).lower(), u).lstrip("/")


def _tc_texto(q, fps):
    """«01:04:04:09» de un número de cuadros (sin saltos)."""
    n = int(round(float(fps)))
    return "%02d:%02d:%02d:%02d" % (q // (3600 * n), q // (60 * n) % 60, q // n % 60, q % n)


def _tasa(fps):
    f = fps_exacto(float(fps))
    return "<rate><timebase>%d</timebase><ntsc>%s</ntsc></rate>" % (round(float(f)), "TRUE" if f.denominator != 1 else "FALSE")


def _param(pid, nombre, valor, claves=None, minimo=None, maximo=None):
    v = "<parameter authoringApp=\"PremierePro\"><parameterid>%s</parameterid><name>%s</name>" % (pid, nombre)
    if minimo is not None:
        v += "<valuemin>%s</valuemin><valuemax>%s</valuemax>" % (minimo, maximo)
    v += "<value>%s</value>" % valor
    for k in claves or ():
        cuando, val, extra = (tuple(k) + ("",))[:3]
        v += "<keyframe><when>%d</when><value>%s</value>%s</keyframe>" % (cuando, val, extra)
    return v + "</parameter>"


def _efecto(nombre, eid, cat, tipo, medio_, params):
    return ("<filter><effect><name>%s</name><effectid>%s</effectid><effectcategory>%s</effectcategory><effecttype>%s</effecttype>"
            "<mediatype>%s</mediatype>%s</effect></filter>") % (nombre, eid, cat, tipo, medio_, "".join(params))


def _g(x):
    return ("%.6f" % x).rstrip("0").rstrip(".") or "0"


def _suave(k, prop_curva):
    return "<interpolation><name>FCPCurve</name></interpolation>" if prop_curva == "suave" else ""


def _con_fijas(claves):
    """Una clave «fija» (salta de golpe) hecha con dos: la de antes se repite un cuadro antes de la siguiente."""
    out = []
    for i, (q, v, cu) in enumerate(claves):
        out.append((q, v, cu))
        if cu == "fija" and i + 1 < len(claves) and claves[i + 1][0] - q > 1:
            out.append((claves[i + 1][0] - 1, v, "lineal"))
    return out


class _Xmeml:
    """Escribe el XML de una línea para Premiere."""

    def __init__(self, x, capas, proxies, avisos, archivos=None, pre=""):
        self.x, self.capas, self.proxies, self.avisos = x, capas, proxies, avisos
        self.fps, self.f = x["fps"], fps_exacto(x["fps"])
        self.archivos, self.n, self.pre = {} if archivos is None else archivos, 0, pre     # pre: varias secuencias juntas
        self.puestos = {}                             # id de la toma -> (pista, número en la pista, id del clip en el XML)

    def tiempos(self, en_s, vel, dura, dur_medio, curva=None):
        """(in, out, duration, filtro de velocidad, segundo donde empieza, donde acaba). in/out van en cuadros de la línea
        sobre la toma YA cambiada de velocidad, como los escribe Premiere."""
        f = float(self.f)
        if curva:
            s0, s1 = curva[0][1], curva[-1][1]
            ent = int(round(max(0.0, s0) * f))
            sal = ent + dura
            total = sal + max(0, int(round((dur_medio - s1) * f)))
            virt = "<speedvirtualkf>TRUE</speedvirtualkf>"
            k = [(0, "0", virt + "<speedkfstart>TRUE</speedkfstart>")] if ent > 0 else []
            for i, (q, s) in enumerate(curva):    # las de dentro, sin marca: son los cambios de velocidad que se tocan
                marca = virt + "<speedkfin>TRUE</speedkfin>" if i == 0 else \
                    virt + "<speedkfout>TRUE</speedkfout>" if i == len(curva) - 1 else ""
                k.append((ent + int(round(q)), _g(max(0.0, s) * f), marca))
            if total > sal:
                k.append((total, _g(dur_medio * f), virt + "<speedkfend>TRUE</speedkfend>"))
            return ent, sal, total, self.velocidad(1, (s1 - s0) * f / dura * 100.0, False, k, dur_medio * f), s0, s1
        v = vel if abs(vel) > 1e-4 else 0.0
        if abs(v - 1.0) < 1e-4:
            ent = int(round(en_s * f))
            return ent, ent + dura, max(ent + dura, int(dur_medio * f)), "", en_s, en_s + dura / f
        if v <= 0:                                    # congelada o al revés: la gráfica entera
            c2 = [(0.0, en_s), (float(dura), max(0.0, en_s + dura / f * v))]
            return self.tiempos(en_s, 1.0, dura, dur_medio, c2)
        ent = int(round(en_s * f / v))
        sal, total = ent + dura, max(ent + dura, int(dur_medio * f / v))
        virt = "<speedvirtualkf>TRUE</speedvirtualkf>"
        k = [(0, "0", virt + "<speedkfstart>TRUE</speedkfstart>")] if ent > 0 else []
        k += [(ent, _g(ent * v), virt + "<speedkfin>TRUE</speedkfin>"), (sal, _g(sal * v), virt + "<speedkfout>TRUE</speedkfout>")]
        if total > sal:
            k.append((total, _g(total * v), virt + "<speedkfend>TRUE</speedkfend>"))
        return ent, sal, total, self.velocidad(0, v * 100.0, False, k, dur_medio * f), en_s, en_s + dura / f * v

    @staticmethod
    def velocidad(variable, pct, reves, k, tope, mezcla=False):
        return _efecto("Time Remap", "timeremap", "motion", "motion", "video", [
            _param("variablespeed", "variablespeed", variable, None, 0, 1), _param("speed", "speed", _g(pct), None, -100000, 100000),
            _param("reverse", "reverse", "TRUE" if reves else "FALSE"),
            _param("frameblending", "frameblending", "TRUE" if mezcla else "FALSE"),
            _param("graphdict", "graphdict", 0, k, 0, _g(tope)).replace(
                "</parameter>", "<interpolation><name>FCPCurve</name></interpolation></parameter>")])

    def archivo(self, ruta, m, dura):
        """<file>: entero la primera vez, y solo su número después (repetido, Premiere hace varias tomas de una)."""
        clave = os.path.normcase(ruta)
        if clave in self.archivos:
            return '<file id="%s"/>' % self.archivos[clave]
        fid = self.archivos[clave] = "file-%d" % (len(self.archivos) + 1)
        r = _tasa(m["fps"] or self.f)
        n = dura if m["tipo"] == "foto" else max(1, int(m["dur"] * float(m["fps"] or self.f) + 0.01))
        t = '<file id="%s"><name>%s</name><pathurl>%s</pathurl>%s<duration>%d</duration>' % (
            fid, escape(os.path.basename(ruta)), escape(_url_premiere(ruta)), r, n)
        if m["tipo"] != "foto":
            q = int(round(m["tc"] * (m["fps"] or self.f)))
            t += "<timecode>%s<string>%s</string><frame>%d</frame><displayformat>%s</displayformat></timecode>" % (
                r, m["tc_txt"] or _tc_texto(q, m["fps"] or self.f), q, "DF" if m["df"] else "NDF")
        t += "<media>"
        if m["video"]:
            t += ("<video><samplecharacteristics>%s<width>%d</width><height>%d</height><anamorphic>FALSE</anamorphic>"
                  "<pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance></samplecharacteristics></video>"
                  % (r, m["w"], m["h"]))
        if m["audio"]:
            t += ("<audio><samplecharacteristics><depth>16</depth><samplerate>%d</samplerate></samplecharacteristics>"
                  "<channelcount>%d</channelcount></audio>" % (m["hz"], max(1, m["canales"])))
        return t + "</media></file>"

    # ------------------------------------------------------------------ imagen
    def movimiento(self, c, m, ent):
        """Escala, sitio y giro (en % del tamaño real de la toma y en partes de SU ancho y su alto, como Premiere), opacidad,
        recorte y espejo."""
        W, H = self.x["ancho"], self.x["alto"]
        base = escala_base(c, m, W, H) * 100.0
        w, h = float(m["w"] or W), float(m["h"] or H)
        z, px, py, g = (_con_fijas(claves_de(c, p)) for p in ("zoom", "x", "y", "giro"))
        cen = lambda a, b: "<horiz>%s</horiz><vert>%s</vert>" % (_g(a / w), _g(-b / h))     # noqa: E731
        ps = [_param("scale", "Scale", _g(base * _num(c["zoom"], 1.0)),
                     [(ent + q, _g(base * v), _suave(q, cu)) for q, v, cu in z], 0, 1000),
              _param("rotation", "Rotation", _g(-_num(c["giro"])), [(ent + q, _g(-v), _suave(q, cu)) for q, v, cu in g], -8640, 8640)]
        kc = []
        if px or py:
            def en(ks, fijo, q):
                if not ks:
                    return fijo
                if q <= ks[0][0]:
                    return ks[0][1]
                for (q0, v0, cu), (q1, v1, _) in zip(ks, ks[1:]):
                    if q <= q1:
                        return v0 + (v1 - v0) * (q - q0) / float(max(1, q1 - q0))
                return ks[-1][1]
            curvas = {q: cu for q, _v, cu in px + py}
            kc = [(ent + q, cen(en(px, _num(c["x"]), q), en(py, _num(c["y"]), q)), _suave(q, curvas[q])) for q in sorted(curvas)]
        ps += [_param("center", "Center", cen(_num(c["x"]), _num(c["y"])), kc),
               _param("centerOffset", "Anchor Point", "<horiz>0</horiz><vert>0</vert>"),
               _param("antiflicker", "Anti-flicker Filter", 0, None, "0.0", "1.0")]
        t = _efecto("Basic Motion", "basic", "motion", "motion", "video", ps)
        op, ko = claves_opacidad(c)
        if op < 99.95 or ko:
            t += _efecto("Opacity", "opacity", "motion", "motion", "video", [
                _param("opacity", "opacity", _g(op), [(ent + q, _g(v)) for q, v in ko], 0, 100)])
        r = [max(0.0, min(1.0, _num(v))) * 100.0 for v in (c["recorte"] or ())]
        if len(r) == 4 and max(r) > 0.05:
            t += _efecto("Crop", "crop", "motion", "motion", "video", [
                _param(n, n, _g(v), None, 0, 100) for n, v in zip(("left", "right", "top", "bottom"), r)])
        if c["voltea"]:
            t += _efecto("Flop", "Flop", "Perspective", "filter", "video", [
                _param("direction", "Direction", {"h": 1, "v": 2}.get(c["voltea"], 3))])
            self.avisos.add("Las tomas en espejo hay que voltearlas en Premiere (Efectos > Volteo horizontal).")
        return t

    def clip(self, c, ruta, m, i, izq, der, hay_antes, hay_luego, ligas=""):
        """Un clipitem de imagen; izq/der: los cuadros de más que se le piden bajo la transición de cada lado (junto a una
        transición, su orilla va en -1, como la escribe Premiere)."""
        dura = c["dura"] + izq + der
        if m["tipo"] == "foto":
            ent, sal, total, vel = 0, dura, dura, ""
            s0 = s1 = 0.0
        else:
            cur = c["curva"]
            s_ini = segundo(c, 0, self.fps)
            if cur:
                v0 = (cur[1][1] - cur[0][1]) / max(1e-9, cur[1][0] - cur[0][0])
                v1 = (cur[-1][1] - cur[-2][1]) / max(1e-9, cur[-1][0] - cur[-2][0])
                cur = [(q + izq, s) for q, s in cur]
                if izq:
                    cur.insert(0, (0.0, max(0.0, s_ini - v0 * izq)))
                if der:
                    cur.append((float(dura), cur[-1][1] + v1 * der))
            ent, sal, total, vel, s0, s1 = self.tiempos(max(0.0, s_ini - izq / self.fps * c["velocidad"]), c["velocidad"], dura,
                                                        m["dur"], cur)
        self.n += 1
        cid = c["_xid"]
        t = ('<clipitem id="%s"><masterclipid>master-%s</masterclipid><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s'
             "<start>%d</start><end>%d</end><in>%d</in><out>%d</out>") % (
                 cid, _huella(ruta), escape(os.path.splitext(os.path.basename(ruta))[0][:120]), total, _tasa(self.f),
                 -1 if hay_antes else c["desde"], -1 if hay_luego else c["desde"] + c["dura"], ent, sal)
        if m["tipo"] != "foto":
            t += "<pproTicksIn>%d</pproTicksIn><pproTicksOut>%d</pproTicksOut>" % (round(s0 * TICKS), round(s1 * TICKS))
        t += "<alphatype>%s</alphatype>" % ("straight" if c["tipo"] == "titulo" or c["tipo"] == "color" and any(
            e.get("tipo") in ("velo", "mascara", "barras", "franjas") for e in c["efectos"]) else "none")
        t += "<pixelaspectratio>square</pixelaspectratio><anamorphic>FALSE</anamorphic>" + self.archivo(ruta, m, max(dura, 1))
        modo = {"pantalla": "screen", "suma": "add", "multiplica": "multiply"}.get(c["modo"], "normal")
        t += "<compositemode>%s</compositemode>" % modo
        # (28-dic: las claves cuentan desde el primer cuadro PROPIO de la toma, no desde los que presta a la transición de antes: el
        # zoom y el giro de una toma que entra con una mezcla empezaban esos cuadros antes de tiempo)
        return t + vel + self.movimiento(c, m, ent + izq) + ligas + "</clipitem>"

    def generador(self, c, ts):
        """Un título como «Text» de Final Cut, que Premiere convierte en uno suyo. Su letra cuenta sobre 486 líneas y su
        sitio desde el centro del cuadro (medido por otros en Premiere 2026; ver docs/EDITORES.md)."""
        self.n += 1
        t = max(ts, key=lambda t: _num(t.get("tam")))
        x = sum(_num(q.get("x"), 0.5) for q in ts) / len(ts) - 0.5
        y = (min(_num(q.get("y"), 0.5) for q in ts) + max(_num(q.get("y"), 0.5) for q in ts)) / 2.0 - 0.5
        r, g, b = _rgb(t.get("color"))
        fuente = " ".join(q for q in (str(t.get("fuente") or "Arial"), str(t.get("peso") or "")) if q and q.lower() != "regular")
        texto = "\n".join(str(q["texto"]) for q in ts)
        ps = [("str", "Text", escape(texto)), ("fontname", "Font", escape(fuente)),
              ("fontsize", "Size", max(1, int(round(_num(t.get("tam"), 60) * 486.0 / self.x["alto"])))), ("alignment", "Alignment", 2),
              ("fontcolor", "Font Color", "<alpha>255</alpha><red>%d</red><green>%d</green><blue>%d</blue>" % (r, g, b)),
              ("origin", "Origin", "<horiz>%s</horiz><vert>%s</vert>" % (_g(x), _g(y)))]
        return ('<generatoritem id="%sg%d"><name>%s</name><enabled>TRUE</enabled><duration>%d</duration>%s<start>%d</start><end>%d</end>'
                "<in>0</in><out>%d</out><anamorphic>FALSE</anamorphic><alphatype>straight</alphatype><effect><name>Text</name>"
                "<effectid>Text</effectid><effectcategory>Text</effectcategory><effecttype>generator</effecttype>"
                "<mediatype>video</mediatype>%s</effect></generatoritem>") % (
                    self.pre, self.n, escape(" ".join(texto.split())[:60]), c["dura"], _tasa(self.f), c["desde"], c["desde"] + c["dura"], c["dura"],
                    "".join("<parameter><parameterid>%s</parameterid><name>%s</name><value>%s</value></parameter>" % q for q in ps))

    def transicion(self, t, lado):
        """lado: center, start-black (entra de la nada) o end-black (se va a la nada)."""
        en, dura = int(t["en"]), int(t["dura"])
        corte = max(0, min(dura, int(t.get("corte", en + dura // 2)) - en)) if lado == "center" else 0 if lado == "start-black" else dura
        eid, cat = {"negro": ("Dip to Black", "Dissolve"), "blanco": ("Dip to White", "Dissolve"), "empuje": ("Push Slide", "Slide"),
                    "barrido": ("Edge Wipe", "Wipe"), "zoom": ("Cross Zoom", "Zoom")}.get(t.get("tipo"), ("Cross Dissolve", "Dissolve"))
        if t.get("tipo") not in ("disolver", "negro", "blanco"):
            self.avisos.add("Una transición «%s» entra en Premiere como disolvencia o parecida." % (t.get("nombre") or t.get("tipo")))
        return ("<transitionitem><start>%d</start><end>%d</end><alignment>%s</alignment><cutPointTicks>%d</cutPointTicks>%s<effect>"
                "<name>%s</name><effectid>%s</effectid><effectcategory>%s</effectcategory><effecttype>transition</effecttype>"
                "<mediatype>video</mediatype><wipecode>0</wipecode><wipeaccuracy>100</wipeaccuracy><startratio>0</startratio>"
                "<endratio>1</endratio><reverse>FALSE</reverse></effect></transitionitem>") % (
                    en, en + dura, lado, round(corte / self.f * TICKS), _tasa(self.f), eid, eid, cat)

    def video(self):
        """Las pistas de imagen, de abajo arriba, con sus transiciones."""
        x, pistas, por = self.x, [], {}
        for c in x["clips"]:
            por.setdefault(c["pista"], []).append(c)
        nombres = (x.get("pistas") or {}).get("video") or []
        for n in range(1, max(por or {1: 0}) + 1):
            cs, partes, pos = por.get(n, []), [], {}
            trs = _transiciones_de(x, n, cs, self.proxies)
            for c in cs:
                self.n += 1
                c["_xid"] = "%sv%d" % (self.pre, self.n)
            num = 0
            for c in cs:
                ruta, m = _fuente_de(c, x, self.capas, self.proxies)
                antes = next((t for t in trs if t["_der"] is c), None)
                luego = next((t for t in trs if t["_izq"] is c), None)
                if antes and not antes["_izq"]:
                    partes.append(self.transicion(antes, "start-black"))
                if not ruta:
                    continue
                num += 1
                self.puestos[id(c)] = (len(pistas) + 1, num, c["_xid"])
                pos[id(c)] = len(partes)
                partes.append((c, ruta, m, num, antes["corte"] - antes["en"] if antes else 0,
                               luego["en"] + luego["dura"] - luego["corte"] if luego else 0, bool(antes), bool(luego)))
                if luego:
                    partes.append(self.transicion(luego, "center" if luego["_der"] else "end-black"))
            pistas.append((nombres[n - 1] if n <= len(nombres) else "V%d" % n, partes))
        return pistas

    def audio(self):
        """Las pistas de sonido. Una pista estéreo de Premiere son dos <track> seguidas (izquierda y derecha) con sus marcas."""
        x, por, salida = self.x, {}, []
        for a in x["audio"]:
            por.setdefault(a["pista"], []).append(a)
        nombres = (x.get("pistas") or {}).get("audio") or []
        ligas = {}
        for n in sorted(por):
            nombre = nombres[n - 1] if n <= len(nombres) and nombres[n - 1] else PISTA_AUDIO.get(por[n][0]["de"], "A%d" % n)
            caras = ([], [])
            for a in por[n]:
                ruta = self.proxies(a["ruta"])
                m = medio(ruta)
                if not m["audio"] and os.path.isfile(ruta):
                    self.avisos.add("Sin sonido en su archivo: %s" % os.path.basename(ruta))
                    continue
                ent, sal, total, vel, s0, s1 = self.tiempos(a["en_s"], a["velocidad"], a["dura"], m["dur"] or a["en_s"] + a["dura"])
                fijo, ks = claves_db(a)
                gan = lambda d: 0.0 if d <= DB_MUDO + 0.01 else 10 ** (min(DB_MAX, d) / 20.0)      # noqa: E731
                filtro = _efecto("Audio Levels", "audiolevels", "audiolevels", "audiolevels", "audio", [
                    _param("level", "Level", _g(gan(fijo)), [(ent + q, _g(gan(v))) for q, v in ks], 0, "3.98109")])
                dueno = next((c for c in x["clips"] if c["ruta"] == a["ruta"] and c["desde"] == a["desde"] and c["dura"] == a["dura"]
                              and id(c) in self.puestos and abs(segundo(c, 0, self.fps) - a["en_s"]) < 1.5 / self.fps), None)
                estereo, ids = m["canales"] != 1, []
                for cara in range(2 if estereo else 1):
                    self.n += 1
                    ids.append("%sa%d" % (self.pre, self.n))
                    caras[cara].append((a, ruta, m, ids[-1], cara, (ent, sal, total, vel, s0, s1), filtro, dueno, ids, estereo,
                                        len(caras[cara]) + 1))
                if dueno is not None:
                    ligas[id(dueno)] = [(i, len(salida) + k + 1, len(caras[k])) for k, i in enumerate(ids)]
            salida += [(nombre, 0, caras[0]), (nombre, 1, caras[1])]
        return salida, ligas

    def documento(self):
        return _XML % self.secuencia()

    def secuencia(self):
        x = self.x
        vid = self.video()
        aud, ligas = self.audio()
        por_id = {}

        def liga(c):
            if id(c) not in ligas:
                return ""
            if id(c) not in por_id:
                p, i, cid = self.puestos[id(c)]
                t = "<link><linkclipref>%s</linkclipref><mediatype>video</mediatype><trackindex>%d</trackindex><clipindex>%d" \
                    "</clipindex></link>" % (cid, p, i)
                for aid, ap, ai in ligas[id(c)]:
                    t += "<link><linkclipref>%s</linkclipref><mediatype>audio</mediatype><trackindex>%d</trackindex><clipindex>%d" \
                         "</clipindex><groupindex>1</groupindex></link>" % (aid, ap, ai)
                por_id[id(c)] = t
            return por_id[id(c)]

        o = ['<sequence id="%ssequence-1" explodedTracks="true">' % self.pre,
             "<name>%s</name><duration>%d</duration>%s" % (escape(x["nombre"]), x["cuadros"], _tasa(self.f)),
             "<timecode>%s<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>" % _tasa(self.f),
             "<media>\n<video><format><samplecharacteristics>%s<width>%d</width><height>%d</height><anamorphic>FALSE</anamorphic>"
             "<pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance><colordepth>24</colordepth>"
             "</samplecharacteristics></format>" % (_tasa(self.f), x["ancho"], x["alto"])]
        for nombre, partes in vid:
            o.append('<track MZ.TrackName="%s">' % escape(nombre, {'"': "&quot;"}))
            for p in partes:
                if isinstance(p, str):
                    o.append(p)
                    continue
                c, ruta, m, i, izq, der, hay_antes, hay_luego = p
                o.append(self.clip(c, ruta, m, i, izq, der, hay_antes, hay_luego, liga(c)))
            o.append("<enabled>TRUE</enabled><locked>FALSE</locked></track>")
        for i, fila in enumerate(_filas_de_textos(x)):          # apagada: por si hay que cambiar un texto
            o.append('<track MZ.TrackName="%s">' % (TEXTOS_APAGADOS + (" %d" % (i + 1) if i else "")))
            o += [self.generador(c, ts) for c, ts in fila]
            o.append("<enabled>FALSE</enabled><locked>FALSE</locked></track>")
        o.append("</video>\n<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics><depth>16</depth>"
                 "<samplerate>48000</samplerate></samplecharacteristics></format><outputs>" + "".join(
                     "<group><index>%d</index><numchannels>1</numchannels><downmix>0</downmix><channel><index>%d</index></channel></group>"
                     % (k, k) for k in (1, 2)) + "</outputs>")
        for nombre, cara, cs in aud:
            o.append('<track MZ.TrackName="%s" PannerCurrentValue="0.5" PannerIsInverted="true" PannerStartKeyframe='
                     '"-91445760000000000,0.5,0,0,0,0,0,0" PannerName="Balance" currentExplodedTrackIndex="%d" '
                     'totalExplodedTrackCount="2" premiereTrackType="Stereo">' % (escape(nombre, {'"': "&quot;"}), cara))
            for a, ruta, m, aid, ca, (ent, sal, total, vel, s0, s1), filtro, dueno, ids, estereo, _i in cs:
                o.append(('<clipitem id="%s" premiereChannelType="%s"><masterclipid>master-%s</masterclipid><name>%s</name>'
                          "<enabled>TRUE</enabled><duration>%d</duration>%s<start>%d</start><end>%d</end><in>%d</in><out>%d</out>"
                          "<pproTicksIn>%d</pproTicksIn><pproTicksOut>%d</pproTicksOut>%s<sourcetrack><mediatype>audio</mediatype>"
                          "<trackindex>%d</trackindex></sourcetrack>%s%s%s</clipitem>") % (
                              aid, "stereo" if estereo else "mono", _huella(ruta),
                              escape(os.path.splitext(os.path.basename(ruta))[0][:120]), total, _tasa(self.f), a["desde"],
                              a["desde"] + a["dura"], ent, sal, round(s0 * TICKS), round(s1 * TICKS), self.archivo(ruta, m, a["dura"]),
                              ca + 1, vel, filtro, liga(dueno) if dueno is not None else ""))
            o.append("<enabled>TRUE</enabled><locked>FALSE</locked><outputchannelindex>%d</outputchannelindex></track>" % (cara + 1))
        o.append("</audio>\n</media>")
        for mk in x["marcas"]:
            q, n = int(mk.get("cuadro") or 0), int(mk.get("dura") or 0)
            o.append("<marker><comment>%s</comment><name>%s</name><in>%d</in><out>%d</out></marker>" % (
                escape(str(mk.get("nota") or "")), escape(str(mk.get("nombre") or "")), q, q + n if n > 1 else -1))
        o.append("</sequence>\n")
        return "\n".join(o)


_XML = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="5">\n%s</xmeml>\n'


def xmeml_evento(evento, lineas, destino, proxies=None, avisos=None):
    """TODOS los videos del evento en un solo XML: Premiere los trae de una vez, cada uno como su secuencia y las tomas que
    comparten una sola vez en el proyecto."""
    archivos, partes, avisos = {}, [], avisos if avisos is not None else set()
    for i, linea in enumerate(lineas):
        x = leer(linea)
        _mirar_medios(x, proxies or (lambda r: r))
        x = fondos_de(x, os.path.join(os.path.dirname(destino), "CAPAS"))
        capas = capas_de(x, os.path.join(os.path.dirname(destino), "CAPAS"))
        partes.append(_Xmeml(x, capas, proxies or (lambda r: r), avisos, archivos, "s%d-" % (i + 1)).secuencia())
    return _guardar(destino, _XML % ("<project><name>%s</name><children>\n%s</children></project>\n" % (escape(evento), "".join(partes))))


def _huella(ruta):
    import zlib
    return "%08x" % (zlib.crc32(os.path.normcase(ruta).encode("utf-8")) & 0xFFFFFFFF)


def xmeml(linea, destino, capas=None, proxies=None, avisos=None):
    """La línea en el XML que importa Premiere (y también DaVinci). Devuelve su ruta."""
    x = leer(linea)
    avisos = avisos if avisos is not None else set()
    capas = capas if capas is not None else capas_de(x, os.path.join(os.path.dirname(destino), "CAPAS"))
    t = _Xmeml(x, capas, proxies or (lambda r: r), avisos).documento()
    return _guardar(destino, t)


def _guardar(destino, texto):
    os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
    with open(destino + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    os.replace(destino + ".tmp", destino)
    return destino


def capas_de(x, carpeta, log=None):
    """{id del clip: archivo} de los títulos y los fondos de color de la línea, ya dibujados y transparentes. El título, tal
    como sale en el video (con su animación: textos_propios) en un .mov; si no se puede, quieto en un PNG."""
    por, trabajos = {}, []
    for t in x["textos"]:
        por.setdefault(t.get("clip") or t.get("id"), []).append(t)

    def titulo(c, clave, velo):
        n = "TEXTO %s %s" % (_corto(clave), _seguro(" ".join(str(por[clave][0]["texto"]).split())[:40]))
        try:
            return capa_movida(c, por[clave], x, os.path.join(carpeta, n + ".mov"), velo)
        except Exception as ex:
            if log:
                log("Aviso: el texto «%s» va quieto (%s)" % (por[clave][0]["texto"], ex))
            return capa_quieta(por[clave], x, os.path.join(carpeta, n + ".png"), velo)

    for c in x["clips"]:
        clave = c["id"] or id(c)
        velo = next((e for e in c["efectos"] if e.get("tipo") in ("velo", "mascara")), None)
        barras = next((e for e in c["efectos"] if e.get("tipo") in ("barras", "franjas")), None)
        if c["tipo"] == "color" and barras:
            alto = barras.get("alto") if isinstance(barras.get("alto"), list) else [_num(barras.get("alto"), 0.128)] * 2
            cual = "FRANJAS %s negras" if barras["tipo"] == "franjas" else "BARRAS DE CINE %s abajo" if not alto[0] else "BARRAS DE CINE %s arriba"
            trabajos.append((clave, capa_barras, (c["color"], alto, x["ancho"], x["alto"], os.path.join(carpeta, cual % _corto(clave) + ".png"))))
        elif c["tipo"] == "color" and velo and velo.get("forma"):
            trabajos.append((clave, capa_quieta, ([], x, os.path.join(carpeta, "VELO %s.png" % _corto(clave)), velo)))
        elif c["tipo"] == "color":
            trabajos.append((clave, capa_color, (c["color"], x["ancho"], x["alto"], os.path.join(
                carpeta, "COLOR %s liso.png" % str(c["color"]).lstrip("#").upper()))))      # (acabado en número parece una serie)
        elif c["tipo"] == "titulo" and por.get(clave):
            trabajos.append((clave, titulo, (c, clave, velo)))
    try:                                             # las letras se leen una vez, antes de repartir (no aguanta varios a la vez)
        import textos_propios
        textos_propios.archivo_fuente("Montserrat")
    except Exception:
        pass
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as ex:
        return dict(zip([k for k, _f, _a in trabajos], ex.map(lambda q: q[1](*q[2]), trabajos)))


def _corto(clave):
    return _seguro(str(clave).split("-")[0][:8])


def _alfa_velo(e, W, H):
    """La mancha oscura y suave que va detrás de un título, como la pinta motor_propio (elipse de bordes suaves)."""
    import numpy as np
    f, fuerza = e.get("forma"), float(e.get("fuerza", e.get("alfa", 0.3)))
    if not f:
        return np.full((H, W), fuerza, np.float32)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (xs / W - f["x"]) / max(0.05, f["ancho"] / 2.0)
    dy = (ys / H - f["y"]) / max(0.02, f["alto"] / 2.0 * W / float(H))
    b = max(0.25, f["suave"] * 4.0)
    a = np.clip((1.0 + b / 2.0 - np.sqrt(dx * dx + dy * dy)) / b, 0.0, 1.0)
    return (a * a * (3 - 2 * a) * fuerza).astype(np.float32)


def _cuadro_texto(pintores, velo, base, k):
    """El cuadro k de un título en RGBA sin premultiplicar (lo que esperan los editores), sobre `base` (lo que no cambia: el
    velo, o el color de la letra con alfa 0, para que no salga un filo negro). Solo se calcula el trozo de las letras."""
    import numpy as np
    H, W = base.shape[:2]
    trozos = []
    for desde, p in pintores:
        r = p.cuadro(k - desde)
        if r is None:
            continue
        x, y, bgr, a = r
        h, w = a.shape
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x1 > x0 and y1 > y0:
            trozos.append((x, y, bgr, a, x0, y0, x1, y1))
    if not trozos:
        return base
    X0, Y0, X1, Y1 = (f(q[i] for q in trozos) for f, i in ((min, 4), (min, 5), (max, 6), (max, 7)))
    color = np.zeros((Y1 - Y0, X1 - X0, 3), np.float32)
    alfa = np.zeros((Y1 - Y0, X1 - X0), np.float32) if velo is None else velo[Y0:Y1, X0:X1].copy()
    for x, y, bgr, a, x0, y0, x1, y1 in trozos:
        q = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
        z = (slice(y0 - Y0, y1 - Y0), slice(x0 - X0, x1 - X0))
        resta = 1.0 - a[q]
        color[z] = color[z] * resta[..., None] + bgr[q]
        alfa[z] = alfa[z] * resta + a[q]
    out = base.copy()
    z = out[Y0:Y1, X0:X1]
    hay = alfa > 0.003
    lisa = color[..., ::-1] / np.maximum(alfa, 0.003)[..., None]
    z[..., :3] = np.where(hay[..., None], np.minimum(lisa, 255.0), z[..., :3]).astype(np.uint8)
    z[..., 3] = np.minimum(alfa * 255.0 + 0.5, 255.0).astype(np.uint8)
    return out


def capa_movida(c, ts, x, destino, velo=None):
    """El título de un clip, transparente y con su animación, en un .mov ProRes 4444 (lo leen DaVinci gratis y Premiere, en
    Windows y en Mac). Se rehace solo si cambia."""
    import hashlib
    import textos_propios
    W, H, fps, n = x["ancho"], x["alto"], x["fps"], c["dura"]
    huella = hashlib.md5(json.dumps([ts, velo, W, H, fps, n], sort_keys=True, default=str).encode("utf-8")).hexdigest()
    try:
        with open(destino + ".txt", encoding="utf-8") as f:
            if f.read().strip() == huella and os.path.getsize(destino) > 1000:
                return destino
    except OSError:
        pass
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    pintores = [(int(t.get("desde") or c["desde"]) - c["desde"], textos_propios.Texto(
        dict(t, tam=float(t.get("tam") or 40), dura=int(t.get("dura") or n)), W, H, fps)) for t in ts]
    import numpy as np
    alfa = _alfa_velo(velo, W, H) if velo else None
    base = np.zeros((H, W, 4), np.uint8)
    if velo is None:
        base[..., :3] = _rgb(ts[0].get("color"))
    else:
        base[..., 3] = np.minimum(alfa * 255.0 + 0.5, 255.0).astype(np.uint8)
    f = fps_exacto(fps)
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s",
                          "%dx%d" % (W, H), "-r", "%d/%d" % (f.numerator, f.denominator), "-i", "-", "-c:v", "prores_ks", "-profile:v",
                          "4444", "-pix_fmt", "yuva444p10le", "-alpha_bits", "8", "-qscale:v", "11", "-vendor", "apl0", "-color_primaries",
                          "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-vf", "scale=out_color_matrix=bt709:out_range=tv",
                          destino + ".tmp.mov"], stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=rutas.SIN_VENTANA)
    try:
        for k in range(n):
            p.stdin.write(_cuadro_texto(pintores, alfa, base, k).tobytes())
        p.stdin.close()
        fallo = p.stderr.read().decode("utf-8", "replace")
        if p.wait(timeout=120) != 0:
            raise RuntimeError(fallo[-300:])
    except BaseException:
        p.kill()
        raise
    os.replace(destino + ".tmp.mov", destino)
    with open(destino + ".txt", "w", encoding="utf-8") as g:
        g.write(huella)
    return destino


def capa_quieta(ts, x, destino, velo=None):
    """Un PNG transparente del tamaño de la línea con esos textos puestos en su sitio, sin animación."""
    from PIL import Image
    W, H = x["ancho"], x["alto"]
    im = Image.open(capa_textos(ts, W, H, destino)) if ts else Image.new("RGBA", (W, H), (0, 0, 0, 0))
    im.load()
    if velo:
        import numpy as np
        a = np.zeros((H, W, 4), np.uint8)
        a[..., 3] = np.clip(_alfa_velo(velo, W, H) * 255.0, 0, 255)
        im = Image.alpha_composite(Image.fromarray(a, "RGBA"), im)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    im.save(destino)
    return destino


def fondos_de(x, carpeta):
    """La toma entera con los lados llenos de ella misma (estirada o desenfocada): eso no viaja en ningún formato. Aquí va
    como una foto quieta en su propia pista («FONDOS»), debajo de todo, y la toma encima."""
    con = [c for c in x["clips"] if any(e.get("tipo") in ("relleno_lados", "fondo_borroso") for e in c["efectos"])
           and c["tipo"] in ("video", "foto") and os.path.isfile(c["ruta"])]
    if not con:
        return x
    W, H, nuevos = x["ancho"], x["alto"], []
    for c in con:
        e = next(e for e in c["efectos"] if e.get("tipo") in ("relleno_lados", "fondo_borroso"))
        destino = os.path.join(carpeta, "FONDO %s.jpg" % _corto(c["id"]))
        os.makedirs(carpeta, exist_ok=True)
        if not os.path.isfile(destino):
            s = 0.0 if c["tipo"] == "foto" else segundo(c, c["dura"] / 2.0, x["fps"])
            luz = float(e.get("luz") or 0.62)
            if e["tipo"] == "relleno_lados":           # el «Blanking Fill» de DaVinci (motor_propio._estirada): ella misma, estirada y con su luz
                filtro = ("crop='if(lt(iw/ih,%f),iw*0.9,iw)':'if(lt(iw/ih,%f),ih,ih*0.9)',scale=%d:%d:force_original_aspect_ratio=decrease,"
                          "gblur=sigma=%.1f,scale=%d:%d:flags=bicubic,setsar=1") % (W / float(H), W / float(H), W, H, min(W, H) / 180.0, W, H)
            else:
                filtro = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,scale=%d:-2,gblur=sigma=%d,scale=%d:%d:flags=bicubic,"
                          "colorchannelmixer=rr=%.2f:gg=%.2f:bb=%.2f") % (int(W * 1.12), int(H * 1.12), W, H, max(64, W // 8),
                                                                          max(3, min(W, H) // 160), W, H, luz, luz, luz)
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + (["-ss", "%.3f" % s] if s > 0 else []) + [
                "-i", c["ruta"], "-frames:v", "1", "-vf", filtro, "-q:v", "3", destino], capture_output=True, timeout=120,
                creationflags=rutas.SIN_VENTANA)
        if os.path.isfile(destino):
            nuevos.append(_clip(dict(id="fondo-" + str(c["id"]), pista=1, desde=c["desde"], dura=c["dura"], ruta=destino, tipo="foto",
                                     entra=c["entra"], sale=c["sale"]), x["fps"]))
        if e["tipo"] == "fondo_borroso":
            c.update(ajuste="llenar", zoom=float(e.get("zoom") or 1.0), x=float(e.get("x") or 0), y=float(e.get("y") or 0))
        c["efectos"] = [q for q in c["efectos"] if q is not e]
    if nuevos:
        for c in x["clips"]:
            c["pista"] += 1
        x["transiciones"] = [dict(t, pista=int(t.get("pista") or 1) + 1) for t in x["transiciones"]]
        x["clips"] = nuevos + x["clips"]
        x["pistas"]["video"] = ["FONDOS"] + x["pistas"]["video"]
    return x


def exportar(linea, carpeta, para=("davinci", "premiere"), usar_proxies=False, log=None):
    """Los archivos de esa línea para cada editor, en `carpeta`: {"davinci": .otio, "premiere": .xml, "capas": carpeta de los
    textos dibujados, "avisos": [lo que no se pudo llevar tal cual], "faltan": [medios que no están]}."""
    x = leer(linea)
    avisos, nombre, sal = set(), _seguro(x["nombre"]), {}
    px = con_proxies if usar_proxies else (lambda r: r)
    dir_capas = os.path.join(carpeta, "CAPAS")
    os.makedirs(carpeta, exist_ok=True)
    sal["faltan"] = sorted({r["ruta"] for r in x["clips"] + x["audio"] if r.get("ruta") and not os.path.isfile(r["ruta"])})
    _mirar_medios(x, px)
    x = fondos_de(x, dir_capas)
    capas = capas_de(x, dir_capas, log)
    if "davinci" in para:
        sal["davinci"] = otio(x, os.path.join(carpeta, nombre + ".otio"), capas, px, avisos)
    if "premiere" in para:
        sal["premiere"] = xmeml(x, os.path.join(carpeta, nombre + ".xml"), capas, px, avisos)
    if x["textos"]:
        avisos.add("Los textos van dibujados como en el video y, apagados encima, como títulos para cambiarlos.")
    raros = {str(e.get("tipo")) for c in x["clips"] for e in c["efectos"]} - {"velo", "mascara", "relleno_lados", "fondo_borroso", "zoom_lento", "barras", "franjas"}
    if raros:
        avisos.add("Esto se pone a mano en el editor: %s." % ", ".join(sorted(raros)))
    if any(c.get("lut") for c in x["clips"]):
        avisos.add("El LUT de entrada de las tomas no viaja: se pone a mano.")
    if any(a.get("canales") for a in x["audio"]):
        avisos.add("Hay sonido grabado en un solo canal: en el editor sale por un lado; ponlo en mono.")
    if any(_num(a.get("limpia")) > 0 for a in x["audio"]):
        avisos.add("La limpieza de la voz no viaja (en DaVinci Studio: Voice Isolation).")
    sal["capas"] = dir_capas if os.path.isdir(dir_capas) else ""
    sal["avisos"] = sorted(avisos)
    return sal


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(json.dumps(exportar(sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=1))

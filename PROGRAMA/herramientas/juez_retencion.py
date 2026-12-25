# -*- coding: utf-8 -*-
"""
juez_retencion.py - (18-dic, la persona: «verifica con cuál llama la atención, cuál retiene a la gente; también puedes
colocar una IA local para ver la retención… qué tan llamativo y entretenido… que los textos se lean bien, que todo se
vea profesional y que tenga coherencia y orden cronológico») El JUEZ de un video terminado: mide lo que se puede medir,
estima cuánta gente se queda viéndolo y le pregunta a la IA local (Gemma 4 12B, la de vision_ia) lo que solo se ve.

  python PROGRAMA/herramientas/juez_retencion.py <video o carpeta> [...] [--sin-ia] [--json salida.json]
  python PROGRAMA/herramientas/juez_retencion.py <video> --planos [<línea>]

--planos (24-dic, mejora 2922): la IA grande mira el video YA RENDERIZADO plano a plano, con la pregunta del juez del armado
(juez_plan.video_terminado): lo que el juez del plan no puede ver —el zoom de una foto, un título encima, el recorte de verdad,
lo que cambió después de él—. <línea> es la que escribió el armado en DATOS/vistas_previas (30min, VERTICAL 1min…) o su .json: da
los planos y sus nombres; sin ella, los cortes se buscan en la imagen. Pide la tarjeta (0,8 s por plano: el cuadro del medio y, si
duda, otros dos) y deja <video>.planos.json, que no se vuelve a preguntar, y <video>.planos.jpg, la hoja con los malos. MEDIDO en
277 planos de la boda 62: caza 7 de 18 malos y señala 2 de 187 buenos; de lo que se le escapa, a ojo (hoja_planos.py). Lo que va
encima (una luz, un texto sobre un muro) lo puede tomar por malo: mirar la hoja. Si la IA no contesta lo dice, y no deja nada.

Medido (ffmpeg + numpy, en el procesador):
  · cortes (cambio de imagen entre cuadros a 10 c/s): por minuto, plano medio, el más largo y su VARIEDAD (coeficiente de
    variación del largo: < 0,35 = metralleta pareja, monótono)
  · gancho: cortes y movimiento en los primeros 3 s
  · cuadros negros (fuera del fundido final) y congelados (> 2,5 s casi sin cambio)
  · sonido: LUFS integrados (objetivo -14), silencios > 1 s, y qué parte de los cortes caen en un golpe de la música
  · la RETENCIÓN ESTIMADA: segundo a segundo, el «interés» (corte reciente, movimiento, energía del sonido, novedad de
    la imagen) baja o sube el riesgo de que la gente se vaya; los primeros 3 s pesan más (el gancho). Es un MODELO, no
    una medición de público: sirve para COMPARAR versiones del mismo evento, no como cifra absoluta.
Visto por la IA (Gemma, con dos hojas de cuadros: los primeros 3 s y todo el video): gancho, entretenido, atractivo,
profesional, coherencia (orden del día: preparativos > ceremonia > fiesta), textos que se leen; y lo mejor, lo peor y
qué mejorar. Sin la IA (--sin-ia o sin Gemma) la nota se hace con lo medido.

Deja <video>.juez.json y <video>.juez.jpg (las hojas) junto al video (o en --json).
"""
import io
import json
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nucleo"))
import rutas  # noqa: E402

FPS_M = 10                       # cuadros por segundo que se miran
LADO = (160, 90)                 # a este tamaño (en vertical, al revés)
CORTE_DIST = 0.45                # distancia de histograma desde la que hay corte (y CORTE_X veces la del entorno)
CORTE_X = 3.0
NEGRO = 0.05
CONGELADO_S = 2.5
GOLPE_TOL = 0.12                 # un corte «en el golpe» si cae a menos de esto de uno
SIN = rutas.SIN_VENTANA if hasattr(rutas, "SIN_VENTANA") else 0
PESOS = {"retencion": 30, "gancho": 15, "entretenido": 15, "atractivo": 10, "profesional": 10, "coherencia": 10,
         "tecnico": 10}


def _probe(ruta):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", ruta], capture_output=True, text=True,
                       creationflags=SIN)
    d = json.loads(r.stdout or "{}")
    s = (d.get("streams") or [{}])[0]
    return float((d.get("format") or {}).get("duration") or 0), int(s.get("width") or 0), int(s.get("height") or 0)


def _cuadros(ruta, w, h):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-vf", "fps=%d,scale=%d:%d" % (FPS_M, w, h), "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True, creationflags=SIN)
    x = np.frombuffer(r.stdout, np.uint8)
    n = len(x) // (w * h * 3)
    return x[:n * w * h * 3].reshape(n, h, w, 3)


def _audio(ruta, sr=22050):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, creationflags=SIN)
    return np.frombuffer(r.stdout, np.float32), sr


def _lufs(ruta):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", ruta, "-vn", "-af", "ebur128=peak=true", "-f", "null",
                        "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=SIN)
    txt = r.stderr or ""
    import re
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", txt)
    p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", txt)
    return (float(i[-1]) if i else None), (float(p[-1]) if p else None)


def medir(ruta):
    """Lo medible del video (dict)."""
    import numpy as np
    dur, w, h = _probe(ruta)
    vertical = h > w
    cw, ch = (LADO[1], LADO[0]) if vertical else LADO
    fr = _cuadros(ruta, cw, ch).astype(np.float32) / 255.0
    n = len(fr)
    if n < 3:
        raise RuntimeError("no se pudo leer la imagen de %s" % os.path.basename(ruta))
    t = np.arange(n) / float(FPS_M)
    lum = fr.mean(axis=(1, 2, 3))
    dif = np.r_[0.0, np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2, 3))]
    hist = np.stack([np.concatenate([np.histogram(f[..., c], 16, (0, 1))[0] for c in range(3)]) for f in fr]).astype(
        np.float32)
    hist /= hist.sum(axis=1, keepdims=True) + 1e-9
    hd = np.r_[0.0, 0.5 * np.abs(np.diff(hist, axis=0)).sum(axis=1)]
    cortes = []
    for i in range(1, n):
        entorno = np.median(hd[max(1, i - 6):i + 7])
        entorno_d = np.median(dif[max(1, i - 6):i + 7])
        por_color = hd[i] > CORTE_DIST * 0.5 and hd[i] > CORTE_X * max(entorno, 0.03) and dif[i] > 0.06
        # dos tomas del mismo lugar tienen colores parecidos: el salto de píxeles también es corte
        por_pixel = dif[i] > 0.09 and dif[i] > 4.0 * max(entorno_d, 0.01)
        if por_color or por_pixel:
            if not cortes or t[i] - cortes[-1] > 0.25:
                cortes.append(float(t[i]))
    planos = np.diff([0.0] + cortes + [dur]) if dur else np.array([dur])
    fin_negro = dur - 4.5
    negros, s = [], None
    for i in range(n):
        es = lum[i] < NEGRO and 0.5 < t[i] < fin_negro
        if es and s is None:
            s = t[i]
        if (not es or i == n - 1) and s is not None:
            if t[i] - s >= 0.2:
                negros.append([round(float(s), 1), round(float(t[i] - s), 1)])
            s = None
    congelados, s = [], None
    for i in range(n):
        quieto = dif[i] < 0.004 and lum[i] >= NEGRO
        if quieto and s is None:
            s = t[i]
        if (not quieto or i == n - 1) and s is not None:
            if t[i] - s >= CONGELADO_S:
                congelados.append([round(float(s), 1), round(float(t[i] - s), 1)])
            s = None
    # sonido: energía por segundo, golpes, silencios, LUFS
    au, sr = _audio(ruta)
    seg = max(1, int(math.ceil(dur)))
    rms = np.array([float(np.sqrt(np.mean(au[k * sr:(k + 1) * sr] ** 2))) if len(au[k * sr:(k + 1) * sr]) else 0.0
                    for k in range(seg)])
    db = 20 * np.log10(rms + 1e-9)
    silencios = [k for k in range(seg) if db[k] < -45 and k < dur - 3]
    golpes = []
    try:
        import librosa
        _tempo, bt = librosa.beat.beat_track(y=au, sr=sr, units="time")
        golpes = [float(x) for x in bt]
    except Exception:
        golpes = []
    en_golpe = None
    if golpes and cortes:
        g = np.array(golpes)
        en_golpe = float(np.mean([np.min(np.abs(g - c)) <= GOLPE_TOL for c in cortes]))
    lufs, pico = _lufs(ruta)
    # novedad: lo distinto de cada segundo contra los 10 anteriores (miniaturas)
    mini = fr[::FPS_M].reshape(len(fr[::FPS_M]), -1)
    nov = np.zeros(len(mini))
    for k in range(1, len(mini)):
        prev = mini[max(0, k - 10):k]
        nov[k] = float(np.min(np.abs(prev - mini[k]).mean(axis=1)))
    return {"dur": round(dur, 1), "vertical": vertical, "cortes": [round(c, 2) for c in cortes],
            "cortes_min": round(len(cortes) / max(dur / 60.0, 1e-6), 1),
            "plano_medio": round(float(np.mean(planos)), 2), "plano_max": round(float(np.max(planos)), 1),
            "variedad": round(float(np.std(planos) / max(np.mean(planos), 1e-6)), 2),
            "gancho_cortes": sum(1 for c in cortes if c < 3.0),
            "gancho_mov": round(float(np.mean(dif[t < 3.0])) if (t < 3.0).any() else 0.0, 4),
            "negros": negros, "congelados": congelados, "lufs": lufs, "pico": pico,
            "silencios_s": len(silencios), "en_golpe": None if en_golpe is None else round(en_golpe, 2),
            "_serie": {"t": t.tolist(), "dif": dif.tolist(), "db": db.tolist(), "nov": nov.tolist()}}


def retencion(m, gancho_ia=None):
    """Curva estimada (parte de la gente que sigue viendo, cada segundo) y lo que queda al final. Modelo de interés:
    corte reciente, movimiento, energía del sonido y novedad de la imagen bajan el riesgo de irse; los 3 primeros
    segundos (el gancho) pesan el triple. Calibrado a ojo con tráilers de evento: uno bien hecho de 1 min deja ~60 %."""
    import numpy as np
    s = m["_serie"]
    dur = m["dur"]
    seg = max(1, int(math.ceil(dur)))
    dif = np.array(s["dif"])
    t = np.array(s["t"])
    db = np.array(s["db"])
    nov = np.array(s["nov"])
    cortes = np.array(m["cortes"]) if m["cortes"] else np.array([-99.0])
    mov = np.array([float(np.mean(dif[(t >= k) & (t < k + 1)])) if ((t >= k) & (t < k + 1)).any() else 0.0
                    for k in range(seg)])
    movn = np.clip(mov / 0.05, 0, 1)
    dbn = np.clip((db[:seg] + 35.0) / 25.0, 0, 1) if len(db) >= seg else np.ones(seg) * 0.6
    novn = np.clip(np.r_[nov, np.zeros(max(0, seg - len(nov)))][:seg] / 0.12, 0, 1)
    vivo = np.array([math.exp(-max(0.0, k + 0.5 - float(cortes[cortes <= k + 0.5].max()) if (cortes <= k + 0.5).any()
                                   else 99.0) / 3.0) for k in range(seg)])
    interes = 0.35 * vivo + 0.25 * movn + 0.2 * dbn + 0.2 * novn
    r, curva = 1.0, []
    for k in range(seg):
        # el gancho: los primeros 3 s se va más gente. Un video LARGO (15-30 min, el de la familia) se mira con intención:
        # su riesgo base baja con el largo (× (180 / dur)^0,75)
        base = 0.04 if k < 3 else 0.0055 * min(1.0, (180.0 / max(dur, 1.0)) ** 0.75)
        if k < 3 and gancho_ia is not None:
            base *= (11.0 - float(gancho_ia)) / 6.0
        riesgo = base * (1.45 - interes[k])
        r *= (1.0 - max(0.0, min(0.5, riesgo)))
        curva.append(round(r, 3))
    return curva


_PROMPT = (
    "Eres un editor profesional de videos de eventos (XV años, bodas) y sabes qué retiene a la gente en redes sociales. "
    "Te muestro dos hojas de cuadros de UN video terminado de {dur:.0f} s ({formato}): la PRIMERA son los cuadros de los "
    "primeros 3 segundos (el gancho), en orden; la SEGUNDA, {n} cuadros repartidos de principio a fin, en orden (de "
    "izquierda a derecha y de arriba abajo). Juzga con exigencia profesional y responde SOLO un JSON con notas de 1 a 10: "
    "\"gancho\" (¿los primeros 3 s hacen que uno se quede?), \"entretenido\" (variedad, ritmo, momentos con emoción), "
    "\"atractivo\" (¿se ve bonito, llamativo, con buena luz y color?), \"profesional\" (encuadres, nitidez, nada feo como "
    "pisos, espaldas, gente cortada o cuadros negros), \"coherencia\" (¿cuenta el día en orden: preparativos, ceremonia, "
    "fiesta, sin saltos raros?), \"textos\" (si hay textos en pantalla, ¿se leen bien? 10 si no hay o se leen perfecto); "
    "y en pocas palabras \"lo_mejor\", \"lo_peor\" y \"mejorar\" (una sugerencia concreta)."
)
_FORMATO = {"type": "object", "properties": {k: {"type": "integer", "minimum": 1, "maximum": 10}
                                              for k in ("gancho", "entretenido", "atractivo", "profesional", "coherencia",
                                                        "textos")},
            "required": ["gancho", "entretenido", "atractivo", "profesional", "coherencia", "textos", "lo_mejor",
                         "lo_peor", "mejorar"]}
for _k in ("lo_mejor", "lo_peor", "mejorar"):
    _FORMATO["properties"][_k] = {"type": "string"}


def _hojas(ruta, m, destino):
    """(hoja del inicio, hoja de todo) en JPEG base64, y guarda las dos juntas en destino."""
    import base64
    from PIL import Image
    dur = m["dur"]
    vertical = m["vertical"]
    tw, th = (216, 384) if vertical else (384, 216)

    def cuadro(seg):
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.2f" % max(0.0, seg), "-i", ruta, "-frames:v", "1", "-vf",
                            "scale=%d:%d" % (tw, th), "-f", "image2pipe", "-vcodec", "mjpeg", "-"], capture_output=True,
                           creationflags=SIN)
        try:
            return Image.open(io.BytesIO(r.stdout)).convert("RGB")
        except Exception:
            return Image.new("RGB", (tw, th))
    ini = [cuadro(x) for x in (0.2, 0.9, 1.6, 2.4)]
    n = 16 if not vertical else 15
    todo = [cuadro(dur * (k + 0.5) / n) for k in range(n)]
    col = 4 if not vertical else 5

    def hoja(ims, c):
        filas = int(math.ceil(len(ims) / float(c)))
        out = Image.new("RGB", (c * tw, filas * th), "black")
        for k, im in enumerate(ims):
            out.paste(im, ((k % c) * tw, (k // c) * th))
        return out
    a, b = hoja(ini, 4), hoja(todo, col)
    junta = Image.new("RGB", (max(a.width, b.width), a.height + b.height + 12), (40, 40, 40))
    junta.paste(a, (0, 0))
    junta.paste(b, (0, a.height + 12))
    junta.save(destino, quality=82)

    def b64(im):
        bio = io.BytesIO()
        im.save(bio, "JPEG", quality=85)
        return base64.b64encode(bio.getvalue()).decode()
    return b64(a), b64(b), n


def preguntar_ia(ruta, m, destino_hoja, log=print):
    """Lo que ve Gemma (dict) o None."""
    try:
        import vision_ia
        nombre = vision_ia.modelo(log)
        if not nombre:
            return None
        a, b, n = _hojas(ruta, m, destino_hoja)
        cuerpo = {"model": nombre, "stream": False, "format": _FORMATO, "keep_alive": "10m",
                  "options": {"temperature": 0, "num_predict": 400, "num_ctx": getattr(vision_ia, "NUM_CTX", 8192)},
                  "messages": [{"role": "user", "content": _PROMPT.format(
                      dur=m["dur"], n=n, formato="vertical 9:16" if m["vertical"] else "horizontal 16:9"),
                      "images": [a, b]}]}
        resp = vision_ia._pedir("/api/chat", cuerpo, timeout=300.0)
        return json.loads(resp["message"]["content"])
    except Exception as ex:
        log("Aviso: la IA no pudo juzgar %s (%s)" % (os.path.basename(ruta), str(ex)[:120]))
        return None


def nota(m, ia, curva):
    """(0-100, {parte: puntos})."""
    fin = curva[-1] if curva else 0.0
    partes = {"retencion": PESOS["retencion"] * min(1.0, fin / 0.7)}
    tec = 1.0
    if m["negros"]:
        tec -= 0.3
    if m["congelados"]:
        tec -= 0.2 * min(2, len(m["congelados"]))
    if m["lufs"] is not None and abs(m["lufs"] + 14.0) > 1.5:
        tec -= 0.2
    if m["silencios_s"] > 2:
        tec -= 0.2
    if m["variedad"] < 0.35 and m["dur"] < 240:
        tec -= 0.15                              # metralleta pareja
    partes["tecnico"] = PESOS["tecnico"] * max(0.0, tec)
    for k in ("gancho", "entretenido", "atractivo", "profesional", "coherencia"):
        v = (ia or {}).get(k)
        partes[k] = PESOS[k] * ((float(v) - 1) / 9.0 if isinstance(v, (int, float)) else 0.6)
    if ia and isinstance(ia.get("textos"), (int, float)) and ia["textos"] < 6:
        partes["profesional"] *= 0.8             # textos que no se leen: menos profesional
    return round(sum(partes.values()), 1), {k: round(v, 1) for k, v in partes.items()}


def juzgar(ruta, ia=True, log=print, destino=None):
    m = medir(ruta)
    base = destino or os.path.splitext(ruta)[0]
    firma = [os.path.getsize(ruta), int(os.path.getmtime(ruta))]
    v = None
    try:                                         # lo que ya dijo la IA de ESTE mismo archivo
        with open(base + ".juez.json", encoding="utf-8") as f:
            viejo = json.load(f)
        if viejo.get("firma") == firma and viejo.get("ia"):
            v = viejo["ia"]
    except (OSError, ValueError):
        pass
    if v is None and ia:
        v = preguntar_ia(ruta, m, base + ".juez.jpg", log)
    curva = retencion(m, (v or {}).get("gancho"))
    total, partes = nota(m, v, curva)
    out = {k: x for k, x in m.items() if not k.startswith("_")}
    out.update(firma=firma, video=os.path.basename(ruta), retencion_final=curva[-1] if curva else None,
               retencion_10s=curva[min(9, len(curva) - 1)] if curva else None, curva=curva, ia=v, nota=total,
               partes=partes)
    with open(base + ".juez.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return out


def linea(r):
    ia = r.get("ia") or {}
    return ("%-46s nota %5.1f | retención 10 s %3.0f %% · final %3.0f %% | %4.1f cortes/min · plano %4.1f s (máx %4.1f) "
            "· variedad %.2f · en golpe %s | gancho %s · entretenido %s · atractivo %s · profesional %s · coherencia %s · "
            "textos %s | LUFS %s · negros %d · congelados %d" % (
                r["video"][:46], r["nota"], 100 * (r["retencion_10s"] or 0), 100 * (r["retencion_final"] or 0),
                r["cortes_min"], r["plano_medio"], r["plano_max"], r["variedad"],
                "%.0f %%" % (100 * r["en_golpe"]) if r["en_golpe"] is not None else "—",
                ia.get("gancho", "—"), ia.get("entretenido", "—"), ia.get("atractivo", "—"), ia.get("profesional", "—"),
                ia.get("coherencia", "—"), ia.get("textos", "—"), r["lufs"], len(r["negros"]), len(r["congelados"])))


def _los_planos(ruta, linea=None):
    """[{"a", "b", "toma"}] de lo que se ve en el video: de su línea armada o, sin ella, por sus cortes."""
    if linea:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import hoja_planos
        with open(hoja_planos.la_linea(linea), encoding="utf-8") as f:
            d = json.load(f)
        return [{"a": round(a, 2), "b": round(b, 2), "toma": hoja_planos.corto(c["ruta"])} for a, b, c in hoja_planos.se_ven(d) if c]
    m = medir(ruta)
    bordes = [0.0] + m["cortes"] + [m["dur"]]
    return [{"a": a, "b": b, "toma": ""} for a, b in zip(bordes, bordes[1:]) if b > a]


def los_planos(ruta, linea=None, log=print, destino=None):
    """(2922) El video terminado, plano a plano: imprime los malos con su minuto y deja su hoja. La lista, o None sin IA grande."""
    rutas.codigo("juez_plan.py")                     # (pone su carpeta en el camino)
    os.environ.setdefault("TRAILER_JUEZ_CUADROS", "1")   # aquí se viene a mirar, también desde una prueba en seco
    import juez_plan
    base = destino or os.path.splitext(ruta)[0]
    firma, visto = [os.path.getsize(ruta), int(os.path.getmtime(ruta))], {}
    try:
        with open(base + ".planos.json", encoding="utf-8") as f:
            viejo = json.load(f)
        visto = viejo.get("visto") or {} if viejo.get("firma") == firma else {}
    except (OSError, ValueError):
        pass
    antes = len(visto)
    planos = juez_plan.video_terminado(ruta, _los_planos(ruta, linea), log, visto)
    if planos is None:
        log("La IA grande no está, no cabe o no contesta: %s. Nada mirado." % __import__("vision_ia").quien_ocupa())
        return None
    with open(base + ".planos.json", "w", encoding="utf-8") as f:
        json.dump({"firma": firma, "video": os.path.basename(ruta), "planos": planos, "visto": visto}, f, ensure_ascii=False, indent=0)
    malos, nadie = [p for p in planos if p["malo"]], sum(1 for p in planos if p["nota"] is None)
    log("%s: %d planos, %d malos%s (%d cuadros nuevos)." % (os.path.basename(ruta), len(planos), len(malos),
                                                          ", %d sin mirar (muy cortos o sin respuesta)" % nadie if nadie else "",
                                                          len(visto) - antes))
    for p in malos:
        log("  %d:%04.1f  %-8s %4.1f s  nota %s  %s  «%s»" % (p["a"] // 60, p["a"] % 60, p["toma"], p["b"] - p["a"], p["nota"], p["malo"],
                                                            min(p["notas"], key=lambda n: n[1])[3]))
    if malos:
        _hoja_malos(ruta, malos, base + ".planos.jpg")
    return planos


def _hoja_malos(ruta, malos, destino, ancho=300, cols=4):
    from PIL import Image, ImageDraw
    ims = []
    for p in malos[:60]:
        s = min(p["notas"], key=lambda n: n[1])[0]
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.2f" % s, "-i", ruta, "-frames:v", "1", "-vf", "scale=%d:-2" % ancho, "-f",
                            "image2pipe", "-vcodec", "mjpeg", "-"], capture_output=True, creationflags=SIN)
        try:
            ims.append((p, Image.open(io.BytesIO(r.stdout)).convert("RGB")))
        except Exception:
            pass
    if not ims:
        return
    alto = max(im.height for _p, im in ims) + 20
    hoja = Image.new("RGB", (cols * (ancho + 4), int(math.ceil(len(ims) / float(cols))) * alto), (20, 20, 20))
    dib = ImageDraw.Draw(hoja)
    for k, (p, im) in enumerate(ims):
        x, y = (k % cols) * (ancho + 4), (k // cols) * alto
        dib.text((x + 3, y + 4), "%d:%04.1f %s  %s: %s" % (p["a"] // 60, p["a"] % 60, p["toma"], p["nota"], p["malo"]), fill=(255, 225, 0))
        hoja.paste(im, (x, y + 20))
    hoja.save(destino, quality=85)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--planos" in sys.argv:
        _k = sys.argv.index("--planos")
        los_planos(sys.argv[1], sys.argv[_k + 1] if _k + 1 < len(sys.argv) else None)
        sys.exit()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    con_ia = "--sin-ia" not in sys.argv
    videos = []
    for a in args:
        if os.path.isdir(a):
            for raiz, _d, fs in os.walk(a):
                videos += [os.path.join(raiz, f) for f in sorted(fs) if f.lower().endswith((".mov", ".mp4"))]
        else:
            videos.append(a)
    resultados = []
    for v in videos:
        try:
            r = juzgar(v, con_ia)
            resultados.append(r)
            print(linea(r), flush=True)
            if r.get("ia"):
                print("     IA: lo mejor: %s | lo peor: %s | mejorar: %s" % (
                    r["ia"].get("lo_mejor"), r["ia"].get("lo_peor"), r["ia"].get("mejorar")), flush=True)
        except Exception as ex:
            print("%s: no se pudo juzgar (%s)" % (os.path.basename(v), ex), flush=True)

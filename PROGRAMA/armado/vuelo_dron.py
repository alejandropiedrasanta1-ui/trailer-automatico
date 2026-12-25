# -*- coding: utf-8 -*-
"""vuelo_dron.py - (24-dic, mejora 2893; la persona: «mejora el armado del dron, que deje de tomas malas o estáticas sin
sentido») Lo que un editor ve en cada toma de dron: cuánto vuela DE VERDAD y qué hay en el cuadro. Lo usa video_dron.

VISTO en el VIDEO DRON de la boda 62 (18 s, 3 planos): el segundo era un muro con una camioneta estacionada. Dos causas:
  - El movimiento de la «vista» es el corrimiento de la imagen entera: una vuelta alrededor de la iglesia, donde lo de cerca va
    a un lado y lo de lejos al otro, da CERO. Lo mejor de esa toma (27-66 s) contaba como «dron flotando quieto».
  - El juez de los videos mira personas: al muro le daba un 6 («fachada de una iglesia amarilla»).

  mirar(drones, utiles)   mide y pregunta lo que falte; se recuerda en analisis/vuelo_dron.json (una vez en la vida de la toma)
    movimiento            flujo óptico (DIS) entre los cuadros clave, uno por segundo: `cam` = lo que se mueve la imagen, en % del
                          ancho por segundo (percentil 40 de una rejilla, para que la gente que camina no cuente). MEDIDO en 16
                          tomas de tres eventos: flotando 0,0-0,6 · vuelta lenta 1,0-1,5 · vuelo 2-6 · barrido, de 12 para arriba
    lo que se ve          la IA grande, con una pregunta de director de fotografía aérea (PROMPT): qué es lo principal, si sale
                          entero, qué estorba, una nota y su caja. MIRADO en 80 cuadros: el muro, 3 y «cortado»; los carros, 2-3;
                          los novios frente a la iglesia, 8; el dron quieto con dos personas a oscuras, 3-4
  momento(v, x, dur)      lo que vale ese momento, o None si no entra (ver las reglas ahí)

Sin la IA (equipo liviano, o apagada) no hay notas y video_dron sigue con lo de antes."""
import base64
import json
import os
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

import rutas

VERSION = 1
W, H = 640, 360
QUIETO = 0.7                 # menos que esto (% del ancho por segundo) el dron está flotando
LENTO = 2.2                  # un vuelo del lugar más lento que esto se acelera...
BUSCA = 2.6                  # ... hasta que se mueva así...
ACELERA = 2.0                # ... como mucho al doble; con gente bailando o caminando se nota: hasta ACELERA_GENTE
ACELERA_GENTE = 1.25
GENTE_ACC = 0.12             # parte del cuadro que se mueve por su cuenta: ya hay gente andando
BARRIDO = 11.0               # un segundo más rápido que esto es un barrido
NOTA_MIN, NOTA_MEDIA = 5, 6.0     # ningún cuadro por debajo de NOTA_MIN y de media, NOTA_MEDIA
NOTA_QUIETO = 7.0            # el dron quieto solo entra con los novios (o la festejada) y así de bonito
DESCUBRE_NOTA = 4            # un vuelo que empieza cortado y termina enseñándolo todo: lo cortado, desde esta nota
PERSONAS = ("pareja", "festejada")
CADA_S = 2.0                 # la IA mira un cuadro cada tantos segundos...
CADA_QUIETO_S = 6.0          # ... y menos donde el dron está quieto (se ve lo mismo)
TOPE_IA = 220                # cuadros por evento (a ~4 por segundo)
ANTES_S = 9.0                # (mejora 2894) lo que se mira antes de cada tramo bueno, para la entrada

PROMPT = """Eres director de fotografía aérea. Esta imagen es un cuadro de una toma de DRON de una boda o de unos XV años, y decides si entra en un video de 20 segundos con SOLO lo más hermoso del dron. Contesta lo que VES, sin suponer:
- "que_se_ve": una frase corta.
- "sujeto": lo principal: "pareja" (los novios), "festejada", "grupo" (familia o invitados), "iglesia", "salon" (el lugar de la fiesta o su decoración), "paisaje" o "nada" (un muro, un techo, una calle, un patio, el piso, carros).
- "entero": true si lo principal se ve completo dentro del cuadro; false si el borde lo corta (una fachada sin sus torres, media iglesia, una persona partida).
- "estorba": lo que afea el cuadro (carros o motos estacionados, muros, láminas, cables, basura, un camarógrafo, alguien de espaldas pegado a la cámara): "nada", "poco" o "mucho".
- "oscuro": true si está tan oscuro que casi no se distingue nada.
- "nota": del 1 al 10 como imagen aérea para presumir (10 = de película; 7 = bonita; 5 = pasa; 3 o menos = la quitarías).
- "caja": [x0, y0, x1, y1] de lo principal, de 0 a 1000.
Responde solo con JSON."""
FORMATO = {"type": "object", "properties": {
    "que_se_ve": {"type": "string"},
    "sujeto": {"type": "string", "enum": ["pareja", "festejada", "grupo", "iglesia", "salon", "paisaje", "nada"]},
    "entero": {"type": "boolean"}, "estorba": {"type": "string", "enum": ["nada", "poco", "mucho"]},
    "oscuro": {"type": "boolean"}, "nota": {"type": "integer"},
    "caja": {"type": "array", "items": {"type": "integer"}, "minItems": 4, "maxItems": 4}},
    "required": ["que_se_ve", "sujeto", "entero", "estorba", "oscuro", "nota", "caja"]}

_candado = threading.Lock()
_MEM = {"tomas": None}
_CLAVES = {}


# ------------------------------------------------------------------------------------------------------ la memoria
def _archivo():
    return os.path.join(rutas.ANALISIS, "vuelo_dron.json")


def _memoria():
    if _MEM.get("tomas") is None:
        try:
            with open(_archivo(), encoding="utf-8") as f:
                j = json.load(f)
            _MEM["tomas"] = j.get("tomas") or {} if j.get("v") == VERSION else {}
        except (OSError, ValueError):
            _MEM["tomas"] = {}
    return _MEM["tomas"]


def _guardar():
    with _candado:
        try:
            os.makedirs(rutas.ANALISIS, exist_ok=True)
            tmp = _archivo() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": VERSION, "tomas": _memoria()}, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, _archivo())
        except (OSError, TypeError, ValueError):
            pass


def _clave(v):
    """La toma, por su nombre de cámara y su duración (como el juez: ni el nombre que le pone el programa ni su peso aguantan)."""
    r = v["ruta"]
    if r not in _CLAVES:
        try:
            import juez_plan
            _CLAVES[r] = juez_plan._Fresco(None, True)._toma(v)
        except Exception:
            _CLAVES[r] = "%s|%.1f" % (os.path.basename(r).lower(), float(v.get("dur") or 0.0))
    return _CLAVES[r]


def de(v):
    """Lo que se sabe de esa toma: {"mov": [[cam, acc] por segundo], "ve": {segundo: [nota, sujeto, entero, estorba, oscuro, caja,
    qué se ve]}} o {}."""
    return _memoria().get(_clave(v)) or {}


def sabe(v):
    """¿La IA ya miró esa toma?"""
    return bool(de(v).get("ve"))


# ------------------------------------------------------------------------------------------------------ medir
def _claves_de(v):
    """Los cuadros clave de la toma (los del dron vienen uno por segundo): ([segundo], cuadros BGR de W x H)."""
    import numpy as np
    baja = 0x4000 if os.name == "nt" else 0              # por debajo de lo normal: nunca le quita la PC a la persona
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey", "-show_entries",
                        "frame=pts_time", "-of", "csv=p=0", v["ruta"]], capture_output=True, text=True, timeout=300,
                       creationflags=rutas.SIN_VENTANA | baja)
    ts = [float(x.strip().strip(",")) for x in r.stdout.splitlines() if x.strip().strip(",")]
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-skip_frame", "nokey", "-i", v["ruta"], "-an", "-vf",
                        "scale=%d:%d" % (W, H), "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                       capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA | baja)
    n = min(len(ts), len(r.stdout) // (W * H * 3))
    return ts[:n], np.frombuffer(r.stdout, np.uint8)[:n * W * H * 3].reshape(n, H, W, 3)


def _medir(ts, cuadros):
    """[[cam, acc] por segundo entero de la toma]: lo que se mueve la imagen (% del ancho por segundo) y qué parte del cuadro se
    mueve además por su cuenta (gente, velos, luces)."""
    import cv2
    import numpy as np
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    grises = [cv2.resize(cv2.cvtColor(c, cv2.COLOR_BGR2GRAY), (480, 270), interpolation=cv2.INTER_AREA) for c in cuadros]
    saltos = []
    for a, b, t0, t1 in zip(grises, grises[1:], ts, ts[1:]):
        f = dis.calc(a, b, None)
        m = cv2.resize(np.hypot(f[..., 0], f[..., 1]), (24, 14), interpolation=cv2.INTER_AREA).ravel()
        m = m / 480.0 * 100.0 / max(0.05, t1 - t0)
        cam = float(np.percentile(m, 40))
        saltos.append((t0, t1, round(cam, 2), round(float(np.mean(m > cam + 1.5)), 2)))
    out = []
    for s in range(int(ts[-1]) if ts else 0):
        x = next((q for q in saltos if q[0] <= s + 0.5 < q[1]), saltos[-1] if saltos else None)
        out.append([x[2], x[3]] if x else [0.0, 0.0])
    return out


def _preguntar(modelo, cuadro):
    """[nota, sujeto, entero, estorba, oscuro, caja (0-1), qué se ve] de un cuadro, o None."""
    import cv2
    import vision_ia
    ok, jpg = cv2.imencode(".jpg", cuadro, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        return None
    cuerpo = {"model": modelo, "stream": False, "format": FORMATO, "options": {"temperature": 0, "num_predict": 220},
              "messages": [{"role": "user", "content": PROMPT, "images": [base64.b64encode(jpg.tobytes()).decode("ascii")]}]}
    try:
        t = str(vision_ia._pedir("/api/chat", cuerpo, timeout=120.0)["message"]["content"] or "")
        d = json.loads(t[t.index("{"):t.rindex("}") + 1])
        x0, y0, x1, y1 = [max(0.0, min(1.0, float(c) / 1000.0)) for c in d["caja"][:4]]
        return [max(1, min(10, int(d["nota"]))), str(d["sujeto"]), bool(d["entero"]), str(d["estorba"]), bool(d["oscuro"]),
                [round(min(x0, x1), 3), round(min(y0, y1), 3), round(max(x0, x1), 3), round(max(y0, y1), 3)],
                str(d.get("que_se_ve") or "")[:90]]
    except Exception:
        return None


def _que_mirar(v, mov, buenos, cada):
    """Los segundos de la toma que vale la pena enseñarle a la IA: dentro de lo que se ve bien, sin barridos, y pocos donde el
    dron está quieto."""
    out, ult = [], None
    for s in range(len(mov)):
        if not any(a - 0.5 <= s <= b + 0.5 for a, b in buenos) or mov[s][0] > BARRIDO:
            continue
        hueco = max(CADA_QUIETO_S, cada) if mov[s][0] < QUIETO else cada
        if ult is None or s - ult >= hueco:
            out.append(s)
            ult = s
    # (mejora 2894) lo de justo antes de cada tramo bueno —el arranque, que no sale como momento— por si el video entra volando
    # por ahí
    for a, _b in buenos:
        out += [s for s in range(max(1, int(a - ANTES_S)), int(a)) if (int(a) - s) % 3 == 0 and s < len(mov)
                and QUIETO <= mov[s][0] <= BARRIDO and s not in out]
    return sorted(set(out))


def mirar(drones, utiles, log=None, con_ia=True):
    """Mide y pregunta lo que falte de esas tomas. utiles(v) = [(a, b)] lo que se ve bien de cada una. Lo sabido no se repite.
    Devuelve cuántos cuadros miró la IA."""
    faltan = [v for v in drones if float(v.get("dur") or 0.0) >= 3.0 and os.path.isfile(v.get("ruta") or "")
              and (not de(v).get("mov") or (con_ia and not sabe(v)))]
    if not faltan:
        return 0
    modelo = None
    if con_ia:
        try:
            import juez_plan
            fr = juez_plan._Fresco(None, False)
            modelo = fr.grande if fr._abrir() else None
        except Exception:
            modelo = None
    largo = sum(b - a for v in faltan for a, b in utiles(v))
    cada, n = max(CADA_S, largo / float(TOPE_IA)), 0
    lector = ThreadPoolExecutor(1)                   # la toma que sigue se va leyendo mientras la IA mira ésta
    leidas = {0: lector.submit(_claves_de, faltan[0])}
    for i_v, v in enumerate(faltan):
        if rutas.PARAR.is_set():
            break
        if i_v + 1 < len(faltan):
            leidas[i_v + 1] = lector.submit(_claves_de, faltan[i_v + 1])
        try:
            ts, cuadros = leidas.pop(i_v).result()
            if len(ts) < 2:
                continue
            d = _memoria().setdefault(_clave(v), {})
            d["mov"] = _medir(ts, cuadros)
            if modelo:
                import vision_ia

                def uno(s):
                    k = min(range(len(ts)), key=lambda i: abs(ts[i] - s))
                    return s, _preguntar(modelo, cuadros[k])
                ve, segs = {}, _que_mirar(v, d["mov"], utiles(v), cada)
                with ThreadPoolExecutor(max(1, int(getattr(vision_ia, "PARALELO", 4)))) as ex:
                    ve.update({str(s): r for s, r in ex.map(uno, segs) if r})
                    # donde el dron está quieto PERO salen los novios, un cuadro cada CADA_S: ahí sí importa qué hacen
                    mas = [s for s in range(len(d["mov"])) if s % int(round(CADA_S)) == 0 and str(s) not in ve
                           and d["mov"][s][0] < QUIETO and any(a <= s <= b for a, b in utiles(v))
                           and any(abs(int(k) - s) <= CADA_QUIETO_S and r[1] in PERSONAS and r[0] >= NOTA_MIN
                                   for k, r in list(ve.items()))]
                    ve.update({str(s): r for s, r in ex.map(uno, mas) if r})
                n += len(ve)
                if ve or not segs:
                    d["ve"] = ve
        except Exception as ex:
            if log:
                log("Video de dron: no se pudo mirar %s (%s)." % (os.path.basename(v["ruta"])[:8], ex))
    lector.shutdown(wait=False, cancel_futures=True)
    _guardar()
    if log and n:
        log("Video de dron: la IA miró %d cuadros de %d toma%s, y se midió cuánto vuela cada una." % (
            n, len(faltan), "" if len(faltan) == 1 else "s"))
    return n


# ------------------------------------------------------------------------------------------------------ elegir
def _segs(mov, x, l):
    return mov[max(0, int(x + 0.25)):max(int(x + 0.25) + 1, int(round(x + l)))]


def velocidad(cam, acc, sujeto):
    """A cuánto va ese vuelo: un paseo lento por el lugar, más rápido; con gente, casi como se grabó."""
    if cam < QUIETO or cam >= LENTO or sujeto in PERSONAS:
        return 1.0
    tope = ACELERA_GENTE if acc >= GENTE_ACC and sujeto in ("grupo", "salon") else ACELERA
    return max(1.0, min(tope, round(BUSCA / cam * 4.0) / 4.0))


def momento(v, x, dur, suave=False):
    """Ese momento (dur segundos EN EL VIDEO desde el segundo x de la toma): {"vale", "vel", "mov", "sujeto", "caja", "quieta",
    "descubre", "nota"}, o None si no entra:
      - oscuro, algo que estorba mucho, un muro o un techo, o un cuadro por debajo de NOTA_MIN: fuera;
      - lo principal cortado por el borde: fuera, salvo el vuelo que EMPIEZA así y termina enseñándolo entero (descubre);
      - el dron quieto: fuera, salvo con los novios o la festejada bien vistos; un barrido: fuera.
    suave: lo mismo con medio punto menos de nota (cuando con lo estricto no se llega al mínimo)."""
    d = de(v)
    mov, ve = d.get("mov") or [], d.get("ve") or {}
    if not mov or not ve:
        return None
    vel, r = 1.0, None
    for _vuelta in (0, 1):                           # la velocidad cambia cuánta toma se ve, y eso lo que hay en ella
        fuente = dur * vel
        seg = _segs(mov, x, fuente)
        if not seg or x + fuente > len(mov) + 1.0:
            return None
        cam = sum(s[0] for s in seg) / len(seg)
        aqui = sorted((float(k), q) for k, q in ve.items() if x - 1.0 <= float(k) <= x + fuente + 1.0)
        dentro = [q for q in aqui if x - 0.2 <= q[0] <= x + fuente + 0.2] or aqui
        if not dentro:
            return None
        cuenta = {}
        for _t, q in dentro:
            cuenta[q[1]] = cuenta.get(q[1], 0) + 1
        sujeto = max(cuenta, key=lambda k: (cuenta[k], k in PERSONAS))
        r = (cam, aqui, dentro, sujeto, seg)
        nueva = velocidad(cam, sum(s[1] for s in seg) / len(seg), sujeto)
        if nueva == vel:
            break
        vel = nueva
    cam, aqui, dentro, sujeto, seg = r
    menos = 0.5 if suave else 0.0
    if max(s[0] for s in seg) > BARRIDO or sujeto == "nada" or any(q[4] or q[3] == "mucho" for _t, q in aqui):
        return None
    if cam >= QUIETO and len(dentro) < max(1, int(dur * vel / 6.0)):
        return None                                  # casi nadie lo miró: no se adivina
    fin = dentro[-1][1]
    if not fin[2]:
        return None
    cortados = [t for t, q in dentro if not q[2]]
    descubre = bool(cortados) and max(cortados) <= x + 0.6 * dur * vel and cam >= 1.5
    if cortados and not descubre:
        return None
    notas = [q[0] for _t, q in dentro]
    piso = min(q[0] for _t, q in dentro if q[2])
    if piso < NOTA_MIN or (descubre and min(notas) < DESCUBRE_NOTA):
        return None
    media = sum(notas) / float(len(notas)) if not descubre else (sum(notas) / float(len(notas)) + fin[0]) / 2.0
    if media < NOTA_MEDIA - menos:
        return None
    quieta = cam < QUIETO
    if quieta and (sujeto not in PERSONAS or media < NOTA_QUIETO - menos):
        return None
    anda = cam * vel
    vale = media / 10.0
    vale *= 0.9 if quieta else min(1.0, 0.65 + 0.35 * anda / BUSCA)
    vale *= {"pareja": 1.15, "festejada": 1.15, "grupo": 0.85}.get(sujeto, 1.0)
    vale *= 1.12 if descubre else 1.0
    vale *= 0.93 if any(q[3] == "poco" for _t, q in dentro) else 1.0
    cajas = [q[5] for _t, q in dentro if q[1] == sujeto] or [fin[5]]
    return {"vale": round(vale, 4), "vel": vel, "mov": round(cam, 2), "sujeto": sujeto, "quieta": quieta, "descubre": descubre,
            "nota": round(media, 1), "que": fin[6], "caja": [round(sum(c[i] for c in cajas) / len(cajas), 3) for i in range(4)]}


def estirar(v, x, dur, buenos, tope):
    """Hasta dónde puede crecer ese momento sin dejar de valer: (lo, hi) en segundos de la toma, dentro de lo que se ve bien."""
    m = momento(v, x, dur, True)
    vel = m["vel"] if m else 1.0
    a, b = next(((a, b) for a, b in buenos if a - 0.3 <= x and x + dur * vel <= b + 0.3), (x, x + dur * vel))
    lo, hi = x, x + dur * vel
    while hi + 0.5 <= b and hi + 0.5 - lo <= tope * vel:
        q = momento(v, lo, (hi + 0.5 - lo) / vel, True)
        if q is None or q["vel"] != vel or q["sujeto"] != m["sujeto"]:
            break
        hi += 0.5
    while lo - 0.5 >= a and hi - (lo - 0.5) <= tope * vel:
        q = momento(v, lo - 0.5, (hi - lo + 0.5) / vel, True)
        if q is None or q["vel"] != vel or q["sujeto"] != m["sujeto"]:
            break
        lo -= 0.5
    return round(lo, 2), round(hi, 2)

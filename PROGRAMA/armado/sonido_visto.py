# -*- coding: utf-8 -*-
"""
sonido_visto.py - (26-dic, mejora 3100; la persona, sobre la Horizontal 2: «hay SFX que no cuadran… acorde a lo que pasa y, si es necesario,
créales risas o cosas que pasen») El sonido de lo que SE VE en cada plano, encima de la canción: campanas al salir de la iglesia, gritos cuando
vuela el ramo, aplausos al partir el pastel. Antes solo había golpes y aires puestos por la forma de los cortes, y un golpe
grave caía sobre un abrazo.

  - QUÉ suena sale de lo que la IA vio en la toma (escena y etiquetas); si no está claro, nada. Lo que se confunde pide las dos cosas: la IA llama
    «cortando el pastel» a una bendición de rodillas junto a una mesa.
  - los aplausos de los INVITADOS van primero si el oído los encontró limpios, sin nadie hablando (reales).
  - nunca encima de una voz ni de la intro de fotos, y con aire entre uno y otro.
  - A CUÁNTO: por debajo de ESA canción en ESE momento, siempre a la misma distancia (nivel): se nota y no la tapa.
  - EN LOS LARGOS (27-dic, de_largo) solo donde manda la música y la toma va muda, y gente celebrando solo donde el oído la oyó de verdad en esa toma
    (la regla de los largos: sin vítores de biblioteca). Donde suena el evento, nada.

Los sonidos: recursos/audio/SFX/VISTO/<TIPO> (fuera de git, con licencia o hechos por herramientas/hacer_sonidos_visto.py).
"""
import hashlib
import os
import re
import subprocess
import unicodedata

import rutas

PISTA = "LO QUE PASA"                 # (sin «SFX» en el nombre: mezcla.nivelar no la toca)
SEPARA_S = 3.0                        # aire entre dos sonidos
TRAS_VOZ_S = 0.5                      # y con una voz
FINAL_S = 2.0                         # nada en el cierre
REAL_MIN, REAL_HABLA, REAL_MUSICA = 0.6, 0.25, 0.25      # un aplauso de verdad: cuánto se oye, y cuánto habla o música tiene encima
DEBAJO_DB = -6.0                       # a cuánto queda de la música de ese momento (con sus fundidos, unos 10 dB por debajo en el video terminado: se nota y no la tapa)

# (tipo, lo que dice la escena, etiquetas que tiene que haber, lo que NO puede haber, cuánto más o menos fuerte, segundos, cada cuánto, prioridad)
REGLAS = (
    # (26-dic, la persona al oír la primera tanda: «los SFX están muy mal, rehazlos todos». Se pasaron por el AST de AudioSet: los FOLEY de CineCaptions son sonidos
    # de icono —«labial» un plop, «brindis» un timbre de teléfono, «anillo» y «ramo» un tono de celular—. Quedan SOLO grabaciones de verdad: campanas, gente que
    # celebra y aplausos. El del brindis llevaba gente hablando: fuera. Pocos, largos y por detrás de la canción)
    ("RAMO VUELA", r"lanza\w* (el|su|un) ramo", (), r"", 0.0, 7.0, 40, 9),
    ("SALEN", r"salen? de la iglesia|saliendo de la iglesia", ("exterior",), r"", 0.0, 6.5, 40, 8),
    ("CAMPANA", r"(fachada|vista aerea|exterior) .*(iglesia|templo)|(iglesia|templo) .*(vista aerea|desde arriba)", (), r"", 0.0, 6.0, 40, 7),
    ("APLAUSO", r"cortan(do)? el pastel", ("pastel",), r"rodillas|bendic|orac|rezan", 0.0, 4.5, 40, 5),
)
# (27-dic, mejora 3106; la persona: «mejora los SFX» de todas las plantillas) lo que es cada toma ya lo sabe escenas_dia: con los planos cortos de la fiesta, el
# ramo son tres planos seguidos y solo uno decía «lanza el ramo»
POR_ESCENA = {"ramo": "RAMO VUELA", "entrada a la recepción": "ENTRAN", "pastel": "APLAUSO"}
FIESTA_DB = 4.0                       # la canción de fiesta es densa: ahí los sonidos van esto más fuertes (MEDIDO con el AST: a -6 no se oía a la gente en la entrada)
DE_ESCENA = {"RAMO VUELA": (0.0, 7.0, 40, 9), "ENTRAN": (1.0, 4.0, 60, 9), "APLAUSO": (0.0, 4.5, 40, 5)}      # tipo: (dB, segundos, cada cuánto, prioridad)
# los de los gráficos (graficos_mov) y los textos escritos a mano (textos_movimiento): (dB, segundos antes)
DE_GRAFICO = {"LAPIZ": (-6.0, 0.0), "BRILLO": (-4.0, 0.25), "COLUMNA IZQUIERDA": (0.0, 0.08), "COLUMNA CENTRO": (0.0, 0.08), "COLUMNA DERECHA": (0.0, 0.08)}
PISTA_GRAFICOS = "SONIDO DE LOS GRAFICOS"
LARGO_CADA_S = 90                     # en un largo, el mismo sonido otra vez, como poco tras esto…
LARGO_LEJOS_S = 6.0                   # …ni a esto de otro sonido de gente que el programa ya puso ahí (VISTO: dos aplausos seguidos al entrar)
LARGO_MIN_S = 2.4                     # …y ninguno más corto que esto (VISTO: un vítor de un segundo, cortado)
SE_OYO = 0.6                          # …y lo de gente celebrando, si el oído lo oyó así de claro en ese trozo (sfx.OIDO_SFX_MIN)
ULTIMO = []                           # los segundos de lo que se puso (para no encimarle un aire de cambio de capítulo)


def _mejora(n):
    return rutas.mejora(n)


def _llano(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def carpetas():
    out = []
    for base in (os.path.join(rutas.AUDIO, "SFX", "VISTO"), os.path.join(rutas.RECURSOS, "audio", "SFX", "VISTO"), os.path.join(rutas.DATOS, "sfx", "VISTO")):
        if os.path.isdir(base) and os.path.normcase(base) not in [os.path.normcase(x) for x in out]:
            out.append(base)
    return out


def familias():
    """{TIPO: [archivos]} de lo que hay en este equipo."""
    out = {}
    for base in carpetas():
        for d in sorted(os.listdir(base)):
            if os.path.isdir(os.path.join(base, d)):
                out.setdefault(d.upper(), []).extend(os.path.join(base, d, f) for f in sorted(os.listdir(os.path.join(base, d)))
                                                     if f.lower().endswith((".wav", ".mp3", ".ogg", ".m4a")))
    return {k: v for k, v in out.items() if v}


def oye(it, que, a, b):
    """Lo más fuerte que el oído oyó `que` en la toma entre a y b (0-1)."""
    o = it.get("oido") or {}
    p, v = float(o.get("paso") or 4.0), o.get(que) or []
    x = [float(q) for n, q in enumerate(v) if n * p < b and n * p + p > a]
    return max(x) if x else 0.0


def reales(items, que="aplausos", dura=4.0):
    """[(toma, segundo)] de los mejores aplausos de los invitados: fuertes y sin nadie hablando ni música encima."""
    out = []
    for it in items:
        o = it.get("oido") or {}
        if it.get("tipo") == "foto" or not o.get(que) or not os.path.isfile(it.get("ruta") or ""):
            continue
        p = float(o.get("paso") or 4.0)
        for n, v in enumerate(o[que]):
            h, m = oye(it, "habla", n * p, n * p + dura), oye(it, "musica", n * p, n * p + dura)
            if v >= REAL_MIN and h <= REAL_HABLA and m <= REAL_MUSICA and n * p + dura <= float(it.get("dur") or 0.0):
                out.append((float(v) - h - m, it["ruta"], n * p))
    return [(r, t) for _v, r, t in sorted(out, reverse=True)[:3]]


def que_suena(it, dur, ini=0.0):
    """[(prioridad, TIPO, dB, segundos, cada cuánto)] de lo que se ve en ese trozo de la toma. Vacío: nada claro."""
    ia = it.get("ia") or {}
    texto, etq = _llano(ia.get("escena")), {_llano(e) for e in ia.get("etiquetas") or []}
    out = []
    for tipo, dice, pide, no, db, largo, cada, pri in REGLAS:
        if re.search(dice, texto) and all(e in etq for e in pide) and not (no and re.search(no, texto)):
            out.append((pri, tipo, db, largo, cada))
    if _mejora(3106):
        tipo = POR_ESCENA.get((((it.get("der") or {}).get("escena") or {}).get("nombre")) or "")
        if tipo and tipo not in [x[1] for x in out]:
            db, largo, cada, pri = DE_ESCENA[tipo]
            out.append((pri, tipo, db, largo, cada))
        out = [(p_, t_, db_ + FIESTA_DB * (t_ in DE_ESCENA), l_, c_) for p_, t_, db_, l_, c_ in out]
    return sorted(out, reverse=True)


def guion(planos, dura, hay, evitar=(), desde=0.0):
    """[{t, tipo, db, dura, plano}] del video: planos = [(t, segundos, toma, segundo de la toma)]; hay = familias(); evitar = [(a, b)] voces."""
    pedidos = []
    for k, (t, d, it, ini) in enumerate(planos):
        if it.get("tipo") == "foto" or t < desde:
            continue
        for pri, tipo, db, largo, cada in que_suena(it, d, ini):
            if tipo in hay and not (tipo == "ENTRAN" and t < 0.25 * dura):      # (la entrada suena donde entran, no en el avance)
                # el sonido puede seguir en los planos de al lado si enseñan lo mismo; si no, acaba poco después del corte
                b = t + d
                for t2, d2, it2, ini2 in planos[k + 1:]:
                    if t2 - b > 0.05 or tipo not in [x[1] for x in que_suena(it2, d2, ini2)]:
                        break
                    b = t2 + d2
                pedidos.append((pri, t, {"t": t, "tipo": tipo, "db": db, "dura": min(largo, b - t + 1.8), "cada": cada, "plano": k}))
    puestos = []
    for _pri, _t, c in sorted(pedidos, key=lambda x: (-x[0], x[1])):
        a, b = c["t"], c["t"] + c["dura"]
        for va, vb in evitar:                    # empieza al callar la voz, o acaba antes de que hable
            if a < vb + TRAS_VOZ_S and b > va - TRAS_VOZ_S:
                if va - TRAS_VOZ_S - a >= 1.0:
                    b = va - TRAS_VOZ_S
                else:
                    a, b = vb + TRAS_VOZ_S, vb + TRAS_VOZ_S + c["dura"]
        fin_plano = planos[c["plano"]][0] + planos[c["plano"]][1]
        if a > fin_plano - 0.4 or b - a < 0.8 or b > dura - FINAL_S:
            continue
        for p in puestos:                        # si el que sigue ya está puesto, este acaba antes (si le queda algo)
            if a < p["t"] < b + SEPARA_S and p["t"] - SEPARA_S - a >= 1.6:
                b = min(b, p["t"] - SEPARA_S)
        if any(a < p["t"] + p["dura"] + SEPARA_S and p["t"] < b + SEPARA_S for p in puestos) or \
                any(p["tipo"] == c["tipo"] and abs(p["t"] - a) < c["cada"] for p in puestos):
            continue
        puestos.append(dict(c, t=round(a, 2), dura=round(b - a, 2)))
    return sorted(puestos, key=lambda c: c["t"])


# ---------------------------------------------------------------- el sonido y su volumen
def leer(ruta, ini=0.0, dur=None, sr=24000):
    import numpy as np
    o = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % max(0.0, ini)] + (["-t", "%.3f" % dur] if dur else []) +
                       ["-i", ruta, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA).stdout
    return np.frombuffer(o, np.float32)


def _bandas(x, sr):
    """dB en cada tercio de octava (100 Hz a 10 kHz) de lo más fuerte del trozo."""
    import numpy as np
    n = min(len(x), int(0.4 * sr))
    if n < 512:
        return None
    e = np.convolve(x.astype(np.float64) ** 2, np.ones(n) / n, "valid")
    k = int(e.argmax())
    p = np.abs(np.fft.rfft(x[k:k + n] * np.hanning(n))) ** 2 / (n * n)
    f = np.fft.rfftfreq(n, 1.0 / sr)
    c = 100.0 * 2 ** (np.arange(21) / 3.0)
    return np.array([10 * np.log10(p[(f >= q / 1.122) & (f < q * 1.122)].sum() + 1e-14) for q in c])


def nivel(sonido, musica, sr=24000, db=0.0):
    """Cuántos dB hay que sumarle para que quede a DEBAJO_DB + db de toda la música de ese momento. (26-dic: puesto «a la altura de la música en sus
    bandas» quedaba, MEDIDO en el video terminado, de 12 a 20 dB por debajo de todo: casi no se oía.)"""
    import numpy as np
    s, m = _bandas(sonido, sr), _bandas(musica, sr)
    if s is None or m is None:
        return 0.0
    return float(DEBAJO_DB + db - 10 * np.log10((10 ** (s / 10)).sum()) + 10 * np.log10((10 ** (m / 10)).sum()))


def preparar(ruta, dura, ini=None):
    """(wav, segundo de su pico): el trozo que se usa, desde donde de verdad empieza a sonar y con sus fundidos. Se guarda."""
    import numpy as np
    clave = "%s|%d|%.2f|%s|2" % (os.path.basename(ruta), os.path.getsize(ruta), dura, ini)
    d = os.path.join(rutas.DATOS, "sfx_visto")
    sale = os.path.join(d, hashlib.md5(clave.encode("utf-8")).hexdigest() + ".wav")
    if not os.path.isfile(sale):
        if ini is None:
            x = leer(ruta)
            e = np.sqrt(np.convolve(x ** 2, np.ones(480) / 480, "same"))
            suena = np.flatnonzero(e > e.max() * 0.06)
            ini = max(0.0, (int(suena[0]) if len(suena) else 0) / 24000.0 - 0.02)
        os.makedirs(d, exist_ok=True)
        corto = dura < 2.5
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % ini, "-t", "%.3f" % dura, "-i", ruta, "-vn", "-ac", "2", "-ar", "48000", "-af",
                            "highpass=f=90,afade=t=in:d=%.2f,areverse,afade=t=in:d=%.2f,areverse" % (0.02 if corto else 0.45, min(2.2, dura * 0.45)),
                            "-c:a", "pcm_s24le", sale + ".parte.wav"], capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
        if r.returncode != 0:
            return None
        os.replace(sale + ".parte.wav", sale)
    return sale


def elegir(guion_, hay, los_reales=(), semilla=0):
    """A cada sonido del guion, su archivo: por turnos, sin repetir; los aplausos de los invitados, primero. Devuelve [{…, wav}]."""
    van, out, real = {}, [], list(los_reales)
    for c in guion_:
        if c["tipo"] == "APLAUSO" and real:
            ruta, t = real.pop(0)
            wav = preparar(ruta, c["dura"], t)
            if wav:
                out.append(dict(c, wav=wav, de="los invitados"))
                continue
        lista = hay[c["tipo"]]
        n = van.get(c["tipo"], semilla % len(lista))
        van[c["tipo"]] = n + 1
        ruta = lista[n % len(lista)]
        wav = preparar(ruta, c["dura"])
        if wav:
            out.append(dict(c, wav=wav, de=os.path.basename(ruta)))
    return out


def _de_la_musica(musica, t, dura):
    """Lo que suena de la canción en ese segundo: de su archivo (una plantilla lleva una sola) o de la línea (musica_de_la_linea)."""
    return musica(t, dura) if callable(musica) else leer(musica, t, dura)


def musica_de_la_linea(tl, fps, sr=24000):
    """f(segundo, segundos): la música de la línea ahí, ya a su volumen, sumando las pistas MUSICA. En un largo son varias canciones, con cruces y bajadas."""
    import banco_sfx
    import numpy as np
    st, suyas = tl.GetStartFrame(), []
    for t in range(1, int(tl.GetTrackCount("audio") or 0) + 1):
        if "MUSICA" not in str(tl.GetTrackName("audio", t) or "").upper().replace("Ú", "U"):
            continue
        for x in tl.GetItemListInTrack("audio", t) or []:
            m = x.GetMediaPoolItem()
            ruta = (m.GetClipProperty("File Path") or "") if m else ""
            if not ruta or not os.path.isfile(ruta):
                continue
            vol = 0.0
            for k in ("AudioVolume", "Volume"):
                try:
                    v = x.GetProperty(k)
                    if v not in (None, ""):
                        vol = float(v)
                        break
                except Exception:
                    pass
            suyas.append(((x.GetStart() - st) / float(fps), (x.GetEnd() - st) / float(fps), ruta, float(x.GetLeftOffset() or 0) / banco_sfx._fps_clip(m, fps), vol))

    def suena(t, dura):
        n = int(dura * sr)
        todo = np.zeros(n, np.float32)
        for a, b, ruta, desde, vol in suyas:
            x, y = max(a, t), min(b, t + dura)
            if y - x < 0.05:
                continue
            q = leer(ruta, desde + x - a, y - x, sr) * 10 ** (vol / 20.0)
            i = int((x - t) * sr)
            q = q[:n - i]
            todo[i:i + len(q)] += q
        return todo if float(np.abs(todo).max(initial=0.0)) > 1e-4 else np.zeros(0, np.float32)
    return suena


def pedidos(graficos):
    """[(TIPO, segundo, segundos)] el sonido de cada gráfico puesto [(qué, segundo, segundos, [golpes])]: un brillo cuando una línea se dibuja, un aire por cada imagen que
    entra —desde su lado— o por lo que se abre, y el lápiz mientras se escriben las iniciales. Solo los que ya hay, que son grabaciones de verdad."""
    out = []
    for que, t, _n, gs in graficos or ():
        if que.startswith("marco"):
            out.append(("BRILLO", t + 0.15, 1.8))
        elif que == "anillo":
            out += [("BRILLO", t + 0.10, 1.6), ("COLUMNA CENTRO", t + gs[0], 0.9)]
        elif que == "mosaico":
            out += [("COLUMNA " + lado, t + g, 0.9) for lado, g in zip(("IZQUIERDA", "DERECHA", "DERECHA", "IZQUIERDA", "CENTRO"), gs)]
        elif que == "monograma":
            out += [("LAPIZ", t + 0.30, 1.3), ("BRILLO", t + 1.25, 1.6)]
        else:
            out += [("COLUMNA " + lado, t + g, 0.9) for lado, g in zip(("IZQUIERDA", "CENTRO", "DERECHA"), gs)]
    return out


def de_graficos(tl, mp, carpeta, fps, pedidos, musica, evitar=(), vol_musica=0.0, log=print):
    """El sonido de los gráficos y de las frases que se escriben: pedidos = [(TIPO, segundo, segundos)]. En su pista; nunca sobre una voz. {tipo: cuántos}."""
    import banco_sfx
    hay, cuenta, t_ = familias(), {}, None
    st = tl.GetStartFrame()
    for tipo, t, dura in sorted(pedidos, key=lambda p: p[1]):
        if tipo not in hay or any(t < b + 0.2 and t + dura > a - 0.2 for a, b in evitar):
            continue
        db, antes = DE_GRAFICO.get(tipo, (0.0, 0.0))
        wav, a = preparar(hay[tipo][0], dura), max(0.0, t - antes)
        clip = banco_sfx._clip(mp, carpeta, wav) if wav else None
        if clip is None:
            continue
        t_ = t_ or banco_sfx.pista(tl, PISTA_GRAFICOS)
        if t_ is None:
            break
        debajo = _de_la_musica(musica, a, max(1.0, min(3.0, dura)))
        if callable(musica) and not len(debajo):         # ahí no suena ninguna canción: no hay contra qué medirlo
            continue
        g = nivel(leer(wav), debajo, db=db) + vol_musica
        r = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": max(1, int(round(dura * banco_sfx._fps_clip(clip, fps))) - 1), "mediaType": 2,
                                  "trackIndex": t_, "recordFrame": st + int(round(a * fps))}]) or []
        for x in r:
            try:
                x.SetProperty("AudioVolume", round(max(-30.0, min(12.0, g)), 1))
            except Exception:
                pass
        if r:
            cuenta[tipo] = cuenta.get(tipo, 0) + 1
    if cuenta:
        log("  plantilla: el sonido de los gráficos (%s)." % ", ".join("%d %s" % (n, k.lower()) for k, n in sorted(cuenta.items())))
    return cuenta


def _oyo_gente(it, a, b):
    """¿El oído oyó gente celebrando (aplausos, vítores) en ese trozo de la toma?"""
    return max(oye(it, "aplausos", a, b), oye(it, "vitores", a, b)) >= SE_OYO


def guion_de_largo(planos, dura, hay, evitar=()):
    """El guion de un largo. planos: [(segundo, segundos, toma, segundo de la toma, ¿muda?)], con None si es una foto. Las campanas, donde se ve la iglesia; lo de
    gente celebrando, solo donde el oído la oyó en esa toma, y la toma va sin su sonido; y cada uno, pocas veces y con tiempo de oírse."""
    mudos = [(t, d, it, ini) for t, d, it, ini, muda in planos if muda]
    vivos = [(t, t + d) for t, d, _it, _ini, muda in planos if muda is False]
    van = guion([p if que_suena(p[2], p[1], p[3]) and (que_suena(p[2], p[1], p[3])[0][1] == "CAMPANA" or _oyo_gente(p[2], p[3], p[3] + p[1]))
                 else (p[0], p[1], {"tipo": "foto"}, 0.0) for p in mudos], dura, hay, list(evitar) + vivos)
    out = []
    for c in van:
        if c["dura"] >= LARGO_MIN_S and not any(o["tipo"] == c["tipo"] and abs(o["t"] - c["t"]) < LARGO_CADA_S for o in out):
            out.append(c)
    return out


def _se_ve_el_texto(tl, fps, t):
    """¿Sigue encendida la frase que se escribió en ese segundo? En un largo, lo último de los textos apaga el que queda pegado a otro: sin él, sin lápiz."""
    st = tl.GetStartFrame()
    for k in range(2, int(tl.GetTrackCount("video") or 1) + 1):
        if any(abs((x.GetStart() - st) / float(fps) - t) <= 0.1 and x.GetClipEnabled() for x in tl.GetItemListInTrack("video", k) or []):
            return True
    return False


def de_largo(tl, mp, carpeta, fps, planos, graficos=(), a_mano=(), voces=(), log=print):
    """(27-dic, 3106 en los largos) Tras la mezcla: el lápiz de las frases que se escriben, el brillo de cada marco, un aire por columna y, solo donde manda la
    música, lo que se ve. planos: los de graficos_mov.planos_de_largo; voces: [(a, b)] en segundos. {tipo: cuántos}."""
    musica, cuenta = musica_de_la_linea(tl, fps), {}
    vivos = [(q["a"] / float(fps), q["b"] / float(fps)) for q in planos if q["vivo"] and not q["foto"]]
    evitar = sorted(list(voces) + vivos)
    pide = [("LAPIZ", t + 0.08, e) for t, _n, mano, e in a_mano if mano and _se_ve_el_texto(tl, fps, t)]
    pide += pedidos(graficos)
    if pide:
        cuenta.update(de_graficos(tl, mp, carpeta, fps, pide, musica, evitar, 0.0, log))
    # los sonidos que el programa ya puso ahí (campanas, un aplauso donde el oído lo oyó): uno encima de otro, no
    st = tl.GetStartFrame()
    for t in range(1, int(tl.GetTrackCount("audio") or 0) + 1):
        if str(tl.GetTrackName("audio", t) or "").upper().startswith("SFX") and "WHOOSH" not in str(tl.GetTrackName("audio", t) or "").upper():
            evitar += [((x.GetStart() - st) / float(fps) - LARGO_LEJOS_S, (x.GetEnd() - st) / float(fps) + LARGO_LEJOS_S) for x in tl.GetItemListInTrack("audio", t) or []]
    linea = [(q["a"] / float(fps), q["dur"], q["it"], q["s0"], None if q["foto"] else not q["vivo"]) for q in planos if q["zona"] != "APERTURA"]
    if linea:
        van = guion_de_largo(linea, max(t + d for t, d, _i, _s, _m in linea), familias(), sorted(evitar))
        cuenta.update(_poner(tl, mp, carpeta, fps, van, musica, 0.0, log))
    return cuenta


def poner(tl, mp, carpeta, fps, planos, musica, evitar=(), desde=0.0, items=(), vol_musica=0.0, log=print):
    """Pone el sonido de lo que pasa en la línea, en su pista. planos: [(segundo, dura, toma, segundo de la toma)]. Devuelve {tipo: cuántos}."""
    del ULTIMO[:]
    hay = familias()
    if not hay or not planos:
        return {}
    dura = max(t + d for t, d, _i, _s in planos)
    return _poner(tl, mp, carpeta, fps, guion(planos, dura, hay, evitar, desde), musica, vol_musica, log, reales(items) if items else ())


def _poner(tl, mp, carpeta, fps, guion_, musica, vol_musica=0.0, log=print, los_reales=()):
    """Cada sonido del guion, en la pista PISTA y a su volumen. {tipo: cuántos}."""
    import banco_sfx
    cola = elegir(guion_, familias(), los_reales) if guion_ else []
    if not cola:
        return {}
    t_ = banco_sfx.pista(tl, PISTA)
    if t_ is None:
        return {}
    st, cuenta = tl.GetStartFrame(), {}
    for c in cola:
        clip = banco_sfx._clip(mp, carpeta, c["wav"])
        if clip is None:
            continue
        debajo = _de_la_musica(musica, c["t"], max(1.0, min(3.0, c["dura"])))
        if callable(musica) and not len(debajo):
            continue
        g = nivel(leer(c["wav"]), debajo, db=c["db"]) + vol_musica
        af = banco_sfx._fps_clip(clip, fps)
        r = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": max(1, int(round(c["dura"] * af)) - 1), "mediaType": 2,
                                  "trackIndex": t_, "recordFrame": st + int(round(c["t"] * fps))}]) or []
        for x in r:
            try:
                x.SetProperty("AudioVolume", round(max(-30.0, min(12.0, g)), 1))
            except Exception:
                pass
        if r:
            ULTIMO.append((c["t"], c["t"] + c["dura"]))
            cuenta[c["tipo"]] = cuenta.get(c["tipo"], 0) + 1
    if cuenta:
        log("  plantilla: el sonido de lo que pasa (%s)." % ", ".join("%s a los %d s" % (c["tipo"].lower(), c["t"]) for c in cola))
    return cuenta

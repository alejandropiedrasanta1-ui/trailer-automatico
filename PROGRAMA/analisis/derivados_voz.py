# -*- coding: utf-8 -*-
"""
derivados_voz.py - (21-dic, lista «100 mejoras de análisis y metadatos», sección D: números 39 a 52; interruptores
2439-2452) Lo que se puede saber de la VOZ y el SONIDO de cada toma con lo ya analizado, sin tarjeta ni DaVinci.

Dos partes:
  - medir(items, log, tope_s): lo que hay que sacar del AUDIO (ffmpeg + numpy, en el procesador): se lee la pista una
    vez por toma y se guarda en rutas.ANALISIS/derivados_voz.json por «nombre|tamaño» (lo medido no se vuelve a
    medir). Guarda la curva de la voz (cada 20 ms, 1 byte) y no solo los resultados: así, si después se transcribe la
    toma o cambia lo que oyó el oído, las frases se vuelven a mirar SIN abrir otra vez el archivo. No está enganchada
    a nada: quien la llame decide cuándo (nunca en el hilo de la ventana).
  - aplicar(items, log): rápido, solo con lo que ya hay (transcripción de escenas.json, oído, niveles del análisis y,
    si existe, lo de medir). Deja sus datos en it["der"] (interfaz «derivados»):
      voz_ini           39  [[t_transcrito, t_real, pausa_s, estado]] dónde empieza de verdad cada frase (lo usa
                            armado/frases_voz.arranques_de → unidades)
      momento_por_voz   40  [momento, motivo, frase, segundo]: lo que se oye dice que es ceremonia o fiesta
      habla             41  [[ini, fin, quién, motivo]] quién habla, DEDUCIDO del texto y del momento
      voz_nota          42  [[ini, fin, nota 1-5, motivos]] calidad de la voz de cada pasaje (necesita medir)
      voz_puntos        43  [[ini, fin, puntos, fórmulas]] frases con las palabras clave de este tipo de evento
      nombres_dichos    44  [[segundo, nombre]] los nombres del evento dichos en voz alta
      picos             45  [[grupo, segundo, fuerza]] risas, aplausos y vítores con su segundo
      musica            46  [[ini, fin]] donde lo que suena es música y no voz (+ musica_parte)
      viento / golpes   47  [[ini, fin]] / [segundos] (necesita medir y dos canales)
      saturado          48  [[ini, fin]] (+ saturado_parte; necesita medir)
      canal             49  «izquierdo» | «derecho» | «contrafase»
      sin_sonido / silencios  50  True / [[ini, fin]]
      idioma            51  «en», «fr»…: la toma se habla en OTRO idioma (Whisper lo oyó y la transcribió en ese; solo
                            las escuchadas desde el 21-dic: lo de antes se transcribió en español y no se repite)
  - texto_del_evento(items): 52, lo que se dijo, legible, por momento y toma (no escribe nada).
  - lineas(it): [("VOZ", texto)] para los metadatos legibles.
Nada de aquí lanza: una mejora nueva nunca tumba el análisis ni el armado.
"""
import base64
import json
import os
import re
import subprocess
import time
import unicodedata

import rutas

VERSION = 1
CACHE = os.path.join(rutas.ANALISIS, "derivados_voz.json")

SR = 48000                  # se lee a 48 kHz (lo que graban celular y cámara): la saturación se ve entera
CUADRO = 960                # 20 ms
PASO = CUADRO / float(SR)
LENTO = 5                   # las curvas lentas (nivel total, presencia) van cada 100 ms
TROZO_S = 30                # el audio se lee por trozos (una ceremonia de 20 min no cabe entera en memoria cómodamente)

# 39 · dónde empieza la frase
RETRO_S = 6.5               # cuánto se mira hacia atrás buscando el silencio de antes
CONTRASTE_DB = 9.0          # entre lo callado y lo hablado del tramo debe haber esto; si no (música encima), no se ve
PAUSA_S = 0.30              # silencio justo antes de la primera palabra: la frase empieza ahí
PAUSA_ATRAS_S = 0.35        # silencio entre dos frases al buscar hacia atrás (entre palabras hay hasta ~0,25 s)
CERCA_S = 0.45              # el tiempo de la transcripción se equivoca hasta esto
ADELANTE_S = 2.5            # si en ese segundo aún no habla nadie, la voz se busca hasta aquí más adelante
# 42 · nota de la voz
NOTA_RANGO = (9.0, 13.0, 18.0, 24.0)    # dB entre la voz y lo que hay entre palabras: menos de 9 = 1 … 24 o más = 5
PRESENCIA_LEJOS_DB = -20.0  # la banda de las consonantes (1-3,8 kHz) tantos dB bajo los graves: voz lejana o apagada
# 46 · música
MUSICA_MIN = 0.6            # como escenas_ia.CANCION_MUSICA: el oído oye sobre todo música
# 47 · viento y golpes
VIENTO_GRAVES = 0.5         # parte de la energía por debajo de 300 Hz
VIENTO_COHERENCIA = 0.5     # y los dos micrófonos NO oyen lo mismo (el bajo de una canción sí es igual en los dos)
VIENTO_NIVEL_DB = -45.0
GOLPE_DB = 18.0             # un cuadro tantos dB sobre lo de alrededor, grave y que se va en 0,1 s
# 48 · saturación
TOPE = 32440                # 0,99 de la escala: dos muestras seguidas ahí = recortado
SAT_PARES = 3               # pares de muestras pegadas al tope en 20 ms para contar el cuadro
LIMITE = 29200              # -1 dB: el techo del limitador del celular (-0,6 dB medido) queda por encima
LIMITE_CUADROS = 0.25       # parte de los cuadros de un segundo que tocan el techo para contarlo como aplastado
SAT_PARTE_MIN = 0.005       # de lo que suena, recortado: desde aquí la toma se marca «saturada»
LIM_PARTE_MIN = 0.05        # o esta parte de sus segundos aplastados contra el techo
# 49 · canales (como analizar_material: mejora 883)
LADO_MUDO_DB = 30.0
CONTRAFASE = -0.5
# 50 · silencio
SILENCIO_DB = -60.0
SILENCIO_MIN_S = 1.0
TOPE_LISTA = 10             # las listas de der son cortas
MEJORAS_QUE_MIDEN = (2439, 2442, 2445, 2447, 2448, 2449, 2450)

GRUPOS_OIDO = ("aplausos", "vitores", "risas")
NOMBRE_MOMENTO = {"MAQUILLAJE": "preparativos", "IGLESIA": "ceremonia", "FIESTA": "fiesta"}

# 40 · lo que solo se oye en la ceremonia (tolerante con lo que Whisper oye mal: «Vívanos de todos los males, Señor»)
RITO = (
    (r"\boremos\b|\bel senor este con (ustedes|vosotros)\b|\by con tu espiritu\b|\blevantemos el corazon\b", "oración"),
    (r"\bde todos? (los )?mal(es)?\b|\bpor tu misericordia\b|\bconced\w* la paz\b|\bla paz del senor\b", "oración"),
    (r"\bcordero de dios\b|\bsenor,? ten piedad\b|\bsanto,? santo\b|\bgloria a dios en el cielo\b", "oración"),
    (r"\bpadre nuestro que estas\b|\bvenga a nosotros tu reino\b|\bperdona nuestras ofensas\b", "padrenuestro"),
    (r"\bdanos hoy nuestro pan\b|\bno nos dejes caer en (la )?tentacion\b", "padrenuestro"),
    (r"\bdios te salve,? maria\b|\bruega por nosotros\b|\bcreo en dios padre\b", "oración"),
    (r"\bpalabra de(l)? (dios|senor)\b|\bte alabamos,? senor\b|\bgloria a ti,? senor\b", "lectura"),
    (r"\blectura del? (santo )?evangelio\b", "lectura"),
    (r"\bcuerpo de cristo\b|\btomad y comed\b|\bhagan esto en (memoria|conmemoracion)\b|\beste es el cordero\b",
     "comunión"),
    (r"\bpueden ir en paz\b|\bpodeis ir en paz\b|\bdemos gracias a dios\b|\bla bendicion de dios todopoderoso\b",
     "bendición final"),
    (r"\blos declaro\b|\bmarido y mujer\b|\bpuede[ns]? besar\b|\blo que dios (ha unido|unio)\b", "declaración"),
    (r"\b(aceptas|recibes|quieres recibir) a\b|\bte (recibo|acepto|tomo) (a ti|como)\b|\bsi,? (la |lo |te )?acepto\b",
     "votos"),
    (r"\ben la salud y en la enfermedad\b|\bhasta que la muerte\b|\btodos los dias de (mi|nuestra) vida\b", "votos"),
    (r"\b(recibe|te entrego) est[ae] (anillo|alianza|argolla)\b|\byo te bautizo\b|\brenuncia(n|s) a satanas\b", "rito"),
)
# y lo que solo se oye en la fiesta
FESTEJO = (
    # (22-dic) «brindemos otro fuerte aplauso» es el maestro de ceremonias, no un brindis
    (r"\bbrind(emos(?!(?:[ ,]+\w+){0,4}[ ,]+aplausos?\b)|is|o por)\b|\blevantemos (las|nuestras) copas\b", "brindis"),
    (r"\bbienvenid[oa]s? a (su|la|esta|nuestra) (fiesta|recepcion|celebracion)\b", "bienvenida a la fiesta"),
    (r"\bdamas y caballeros\b|\brecibamos con un\b|\b(un|otro) fuerte aplauso\b", "maestro de ceremonias"),
    (r"\bpista de baile\b|\bprimer baile\b|\bel vals\b|\b(partir|cortar) el pastel\b|\blanzar el ramo\b|\bla liga\b",
     "programa de la fiesta"),
)
# 41 · quién habla, por lo que dice
OFICIANTE = (r"\boremos\b|\bel senor este con\b|\bqueridos hermanos\b|\bhermanos y hermanas\b|\blos declaro\b|"
             r"\bpuede[ns]? besar\b|\bcomo tu (legitim[oa] )?espos[oa]\b|\b(aceptas|recibes) a\b|\brepit[ae]n? "
             r"(despues|conmigo)\b|\blo que dios (ha unido|unio)\b|\bpalabra de(l)? (dios|senor)\b|"
             r"\bcuerpo de cristo\b|\bpueden ir en paz\b|\bde todos? (los )?mal(es)?\b|\bpor tu misericordia\b|"
             r"\byo te bautizo\b")
MAESTRO = (r"\bdamas y caballeros\b|\b(un )?fuerte aplauso\b|\brecibamos\b|\bdemos la bienvenida\b|"
           r"\bbienvenid[oa]s? a (su|la|esta|nuestra)\b|\ba continuacion\b|\bpasemos a\b")
GUIA = (r"\bacercate\b|\bvoltea\b|\bmirame\b|\bmira (el|la|a|hacia|para)\b|\bsonrie\b|\bquedate\b|\botra vez\b|"
        r"\buna mas\b|\bperfecto\b|\bcamina\b|\bgira\b|\bdespacio\b|\b(3|tres),? ?(2|dos),? ?(1|uno)\b|"
        r"\b(2|dos),? ?(1|uno),? ya\b|\bbaja (la|el|tu)\b|\bsube (la|el|tu)\b|\bahi esta\b|\basi,? asi\b")
# (22-dic, mejora 2578; MEDIDO con las 195 frases largas de los eventos guardados, leídas una a una) por nombrar a Dios
# en la ceremonia, los papás, los novios y el maestro de ceremonias salían «oficiante», y las bendiciones de la familia,
# sin nadie. Ahora manda la clase de lo que se dice (armado/frases_voz.clase): de 49 frases con quien habla (76 % bien) a
# 93 (95 % bien)
PREGUNTA_VOTOS = r"\bacept(a|as) (por|a|como)\b|\b(aceptas|entregas|recibes) est[ae]\b|\btomas a \w+ (\w+ )?como\b"
NOTARIO = (r"\byo,? (el |la )?notari[oa]\b|\bdoy fe\b|\bcomunidad de gananciales\b|\bdocumento personal de identi|"
           r"\baltar civil\b|\bmatrimonio civil\b|\bfirmantes?\b|\bratific\w+ la\b")
LECTURA = r"\bpalabra de(l)? (dios|senor)\b"       # al acabar de leer; «está en la palabra de Dios» lo dice cualquiera
PARIENTES = (
    (r"\b(mi|nuestra)( \w+)? (hija|nina|princesa)\b|\b(mi|nuestro)( \w+)? hijo\b|\b(mis|nuestr[ao]s) hij[ao]s\b|"
     r"\bcomo (mama|papa|madre|padre)\b|\bte (amo|quiero|amamos|queremos)( mucho)?,? (mi )?(hij[ao]|nina|princesa)\b",
     "padre o madre", "habla de su hija o su hijo"),
    (r"\bmi niet[ao]\b", "abuelo o abuela", "dice «mi nieta» o «mi nieto»"),
    (r"\bmi ahijad[ao]\b", "padrino o madrina", "dice «mi ahijada» o «mi ahijado»"),
    (r"\bmi herman[ao]\b", "hermano o hermana", "dice «mi hermana» o «mi hermano»"),
    (r"\bcomo (su|tu) ti[ao]\b", "tío o tía", "dice «como su tía» o «como su tío»"),
)
SIN_NOMBRE = {"boda", "bodas", "xv", "mis", "nuestra", "nuestro", "anos", "quince", "bautizo", "graduacion",
              "cumpleanos", "evento", "feliz", "los", "las", "del", "con"}


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _aviso(log, texto):
    try:
        if log:
            log(texto)
    except Exception:
        pass


def _normal(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip()


# ---------------------------------------------------------------------------------------------------- la caché propia
_MEMO = {"t": None, "clips": {}}


def _leer():
    try:
        t = os.path.getmtime(CACHE)
    except OSError:
        return {}
    if _MEMO["t"] != t:
        try:
            with open(CACHE, encoding="utf-8") as f:
                j = json.load(f)
            _MEMO["clips"] = j.get("clips", {}) if isinstance(j, dict) and j.get("v") == VERSION else {}
        except Exception:
            _MEMO["clips"] = {}
        _MEMO["t"] = t
    return _MEMO["clips"]


def _guardar(clips):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"v": VERSION, "clips": clips}, f, ensure_ascii=False)
    os.replace(tmp, CACHE)
    _MEMO["clips"] = clips
    try:
        _MEMO["t"] = os.path.getmtime(CACHE)
    except OSError:
        _MEMO["t"] = None


def _clave(it):
    try:
        return "%s|%d" % (os.path.basename(it["ruta"]), os.path.getsize(it["ruta"]))
    except Exception:
        return None


def _medido(it, clips=None):
    """Lo medido del audio de esta toma (medir) o None."""
    clips = _leer() if clips is None else clips
    if not clips:
        return None
    k = _clave(it)
    d = clips.get(k) if k else None
    return d if isinstance(d, dict) else None


# ------------------------------------------------------------------------------------------- lo que se dijo en la toma
def _voces(it, esc=None):
    """(pasajes, cortos, frases) de la toma: los que ya trae pegados (escenas_ia.aplicar) o, si aún no, los de la caché
    de voces mirados igual que los mira el armado (sin tocar el item)."""
    if any(k in it for k in ("pasajes", "cortos", "frases", "transcrita")):
        return it.get("pasajes") or [], it.get("cortos") or [], it.get("frases") or []
    if not esc:
        return [], [], []
    try:
        import escenas_ia
        d = esc.get(_clave(it)) or {}
        vale = lambda x: escenas_ia.sirve_de_voz(it, x)                               # noqa: E731
        return ([pa for pa in (escenas_ia._retipo(x) for x in d.get("pasajes") or []) if vale(pa)],
                [x for x in d.get("cortos") or [] if vale(x)], [x for x in d.get("frases") or [] if vale(x)])
    except Exception:
        return [], [], []


def _cache_voces(items):
    """La caché de voces, solo si hace falta (algún video sin sus voces pegadas)."""
    try:
        if all(any(k in it for k in ("pasajes", "cortos", "frases", "transcrita")) for it in items
               if it.get("tipo") in ("video", "dron")):
            return {}
        import escenas_ia
        return escenas_ia.leer_cache() or {}
    except Exception:
        return {}


def _frases(it, voces):
    """Cada FRASE entera de la toma como la ve el armado (frases_voz.unidades, SIN corregir por el audio):
    [[ini, fin, texto, tipo, clase, ok_ini]]; las frases clave sueltas que no caen en un pasaje, también."""
    pasajes, cortos, frases = voces
    out = []
    try:
        import frases_voz
    except Exception:
        frases_voz = None
    for clase, grupo in (("pasaje", pasajes), ("corto", cortos)):
        for pa in grupo:
            try:
                us = frases_voz.unidades(pa.get("oraciones") or [], it.get("dur")) if frases_voz else []
                if not us:
                    us = [[float(pa["ini"]), float(pa["fin"]), 0, str(pa.get("texto") or ""), True, True]]
                for u in us:
                    out.append([float(u[0]), float(u[1]), str(u[3]), pa.get("tipo"), clase, bool(u[4])])
            except Exception:
                continue
    for fr in frases:
        try:
            a, b = float(fr["ini"]), float(fr["fin"])
            if not any(u[0] - 0.3 <= a and b <= u[1] + 0.3 for u in out):
                out.append([a, b, str(fr.get("texto") or ""), fr.get("tipo"), "frase", True])
        except Exception:
            continue
    out.sort(key=lambda u: u[0])
    return out


def _tramos_voz(voces):
    """[[ini, fin, tipo, texto]] de cada pasaje, corto y frase suelta (para la nota de la voz y quién habla)."""
    pasajes, cortos, frases = voces
    out = []
    for grupo in (pasajes, cortos):
        for pa in grupo:
            try:
                texto = " ".join(str(o[3]) for o in pa.get("oraciones") or [] if len(o) > 3).strip() or pa.get("texto")
                out.append([float(pa["ini"]), float(pa["fin"]), pa.get("tipo"), str(texto or ""), pa.get("hablante")])
            except Exception:
                continue
    for fr in frases:
        try:
            a, b = float(fr["ini"]), float(fr["fin"])
            if not any(t[0] - 0.3 <= a and b <= t[1] + 0.3 for t in out):
                out.append([a, b, fr.get("tipo"), str(fr.get("texto") or ""), None])
        except Exception:
            continue
    out.sort(key=lambda t: t[0])
    return out


# ------------------------------------------------------------------------------------------------- medir: leer el audio
def _empacar(v, mas, tope=255):
    import numpy as np
    return base64.b64encode(np.clip(np.round(v + mas), 0, tope).astype(np.uint8).tobytes()).decode("ascii")


def _desempacar(texto, mas):
    import numpy as np
    return np.frombuffer(base64.b64decode(texto or ""), np.uint8).astype(np.float32) - mas


def _juntar(marcas, paso, hueco_s=0.5, min_s=0.0):
    """Cuadros marcados (bool) → [[ini, fin]] en segundos, uniendo los que quedan a menos de hueco_s."""
    out = []
    ini = None
    ult = None
    for k, m in enumerate(marcas):
        if not m:
            continue
        if ini is None:
            ini = ult = k
        elif (k - ult) * paso <= hueco_s:
            ult = k
        else:
            out.append([ini * paso, (ult + 1) * paso])
            ini = ult = k
    if ini is not None:
        out.append([ini * paso, (ult + 1) * paso])
    return [[round(a, 2), round(b, 2)] for a, b in out if b - a >= min_s]


def _cortas(tramos, n=TOPE_LISTA):
    """Las n más largas, en orden."""
    if len(tramos) <= n:
        return tramos
    return sorted(sorted(tramos, key=lambda t: t[0] - t[1])[:n])


def _medir_audio(ruta, canales=2, tope_s=600.0):
    """Lee la pista de sonido UNA vez (48 kHz, 2 canales, por trozos) y devuelve lo medido (dict para la caché) o None.
    Solo procesador: ffmpeg decodifica el audio (el video no se toca) y numpy hace la cuenta."""
    import numpy as np
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", ruta, "-map", "0:a:0", "-vn", "-sn", "-dn", "-ac", "2", "-ar",
           str(SR), "-f", "s16le", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                         creationflags=getattr(rutas, "SIN_VENTANA", 0))
    ventana = np.hanning(CUADRO).astype(np.float32)[None, :]
    por_trozo = SR * 4 * TROZO_S
    t0 = time.time()
    col = {k: [] for k in ("lt", "lv", "low", "pre", "sat", "pico", "ll", "rr", "lr", "bll", "brr", "blr")}
    try:
        while True:
            buf = p.stdout.read(por_trozo)
            if not buf or time.time() - t0 > tope_s:
                break
            x = np.frombuffer(buf[:len(buf) // 4 * 4], np.int16).reshape(-1, 2)
            n = len(x) // CUADRO
            if n < 1:
                break
            x = x[:n * CUADRO]
            ab = np.abs(x.astype(np.int32)).max(axis=1).reshape(n, CUADRO)
            arriba = ab >= TOPE
            col["sat"].append((arriba[:, 1:] & arriba[:, :-1]).sum(axis=1))
            col["pico"].append(ab.max(axis=1))
            f = x.astype(np.float32).reshape(n, CUADRO, 2) / 32768.0
            izq, der = f[:, :, 0], f[:, :, 1]
            mono = (izq + der) / 2.0
            pot = (mono * mono).mean(axis=1) + 1e-12
            fl = np.fft.rfft(izq * ventana, axis=1)
            fr = np.fft.rfft(der * ventana, axis=1)
            pm = np.abs((fl + fr) / 2.0) ** 2                      # cada franja son 50 Hz
            todo = pm.sum(axis=1) + 1e-18
            col["lt"].append(10 * np.log10(pot))
            col["lv"].append(10 * np.log10(pot * (pm[:, 4:77].sum(axis=1) + 1e-18) / todo))     # 200-3800 Hz
            col["low"].append(pm[:, 1:7].sum(axis=1) / todo)                                    # 50-300 Hz
            col["pre"].append(10 * np.log10((pm[:, 20:77].sum(axis=1) + 1e-18) / (pm[:, 2:20].sum(axis=1) + 1e-18)))
            col["ll"].append((izq * izq).sum(axis=1))
            col["rr"].append((der * der).sum(axis=1))
            col["lr"].append((izq * der).sum(axis=1))
            bl, br = fl[:, 1:7], fr[:, 1:7]
            col["bll"].append((np.abs(bl) ** 2).sum(axis=1))
            col["brr"].append((np.abs(br) ** 2).sum(axis=1))
            col["blr"].append((bl * np.conj(br)).sum(axis=1))
    finally:
        try:
            p.stdout.close()
        except Exception:
            pass
        try:
            p.kill()
        except Exception:
            pass
        try:
            p.wait(timeout=5)
        except Exception:
            pass
    if not col["lt"]:
        return None
    c = {k: np.concatenate(v) for k, v in col.items()}
    n = len(c["lt"])
    lt, lv = c["lt"], c["lv"]
    suena = lt > -50.0
    out = {"v": VERSION, "dur": round(n * PASO, 2), "env": _empacar(lv, 110.0, 110)}
    nl = n // LENTO
    if nl:
        pot_l = (10 ** (lt[:nl * LENTO] / 10.0)).reshape(nl, LENTO).mean(axis=1)
        out["tot"] = _empacar(10 * np.log10(pot_l + 1e-12), 110.0, 110)
        out["pre"] = _empacar(np.median(c["pre"][:nl * LENTO].reshape(nl, LENTO), axis=1), 60.0, 120)
    # 48 · saturación: muestras pegadas al tope
    sat = c["sat"] >= SAT_PARES
    out["pico"] = round(float(20 * np.log10(max(1.0, float(c["pico"].max())) / 32768.0)), 1)
    if sat.any():
        out["sat"] = _cortas(_juntar(sat, PASO, 0.5))
        out["sat_parte"] = round(float(sat.sum()) / max(1, int(suena.sum())), 3)
    # el celular no recorta: su limitador aplasta el sonido contra un techo (MEDIDO en la boda 19-dic: 20 de 47 tomas
    # con el pico entre -0,5 y -0,8 dB y ninguna muestra recortada). Segundos donde LIMITE_CUADROS de los cuadros lo tocan
    ns = n // 50
    if ns:
        toca = (c["pico"][:ns * 50] >= LIMITE).reshape(ns, 50).mean(axis=1)
        out["lim_parte"] = round(float((toca >= LIMITE_CUADROS).mean()), 3)
        if (toca >= LIMITE_CUADROS).any():
            out["lim"] = _cortas(_juntar(toca >= LIMITE_CUADROS, 1.0, 1.0, 2.0))
            out["lim_max"] = round(float(toca.max()), 2)
    # 50 · silencio real
    calla = lt < SILENCIO_DB
    out["mudo"] = bool(calla.mean() >= 0.98)
    if calla.any() and not out["mudo"]:
        sil = _juntar(calla, PASO, 0.06, SILENCIO_MIN_S)
        if sil:
            out["sil"] = _cortas(sil)
    # 49 · canales
    if canales == 2 and suena.sum() >= 25:
        el, er = float(c["ll"][suena].sum()) + 1e-12, float(c["rr"][suena].sum()) + 1e-12
        dif = 10 * np.log10(el / er)
        corr = float(c["lr"][suena].sum()) / float(np.sqrt(el * er))
        can = {"dif": round(float(dif), 1), "corr": round(corr, 2)}
        if abs(dif) >= LADO_MUDO_DB:
            can["lado"] = "izquierdo" if dif > 0 else "derecho"
        elif corr < CONTRAFASE:
            can["contra"] = True
        out["can"] = can
        # 47 · viento: mucho grave y los dos micrófonos no oyen lo mismo (medio segundo cada vez)
        bloque = 25
        nb = n // bloque
        if nb and "lado" not in can and corr < 0.995:
            def suma(v):
                return v[:nb * bloque].reshape(nb, bloque).sum(axis=1)
            coher = np.abs(suma(c["blr"])) / np.sqrt(suma(c["bll"]) * suma(c["brr"]) + 1e-30)
            graves = suma(c["low"]) / bloque
            nivel = 10 * np.log10(suma(10 ** (lt / 10.0)) / bloque + 1e-12)
            viento = (graves >= VIENTO_GRAVES) & (coher < VIENTO_COHERENCIA) & (nivel > VIENTO_NIVEL_DB)
            if viento.any():
                tr = _juntar(viento, bloque * PASO, 1.0, 1.0)      # un bloque suelto no es viento: al menos 1 s
                if tr:
                    out["viento"] = _cortas(tr)
                    out["viento_parte"] = round(sum(b - a for a, b in tr) / max(0.1, n * PASO), 3)
    # 47 · golpes al micrófono: un cuadro muy por encima de lo de alrededor, grave, que se va enseguida
    if n > 60:
        k = 25
        ancho = np.lib.stride_tricks.sliding_window_view(np.pad(lt, (k, k), mode="edge"), 2 * k + 1)
        base = np.median(ancho, axis=1)
        sube = (lt - base >= GOLPE_DB) & (c["low"] >= 0.5) & (lt > -35.0)
        golpes = []
        for i in np.flatnonzero(sube):
            j = min(n - 1, i + 6)
            if lt[j] - base[i] < 6.0 and (not golpes or i * PASO - golpes[-1] > 0.3):
                golpes.append(round(float(i * PASO), 2))
        if golpes:
            out["golpes"] = golpes[:2 * TOPE_LISTA]
    return out


def medir(items, log=None, tope_s=120.0):
    """Mide el AUDIO de los videos que aún no están en la caché (derivados_voz.json): la curva de la voz, saturación,
    silencios, canales, viento y golpes. En el procesador (ffmpeg + numpy), una toma detrás de otra; al pasar de tope_s
    lo que falte queda para la próxima llamada (lo medido ya quedó guardado). No está enganchada: quien la llame, fuera
    del hilo de la ventana. Nunca lanza. Devuelve {"medidos", "ya", "faltan", "mudos", "seg"}."""
    t0 = time.time()
    res = {"medidos": 0, "ya": 0, "faltan": 0, "mudos": 0, "seg": 0.0}
    if not any(_mejora(n) for n in MEJORAS_QUE_MIDEN):
        return res                                   # todo lo que usa el audio está apagado: no se abre ninguna toma
    try:
        clips = dict(_leer())
        nuevos = 0
        for it in items or []:
            try:
                if it.get("tipo") not in ("video", "dron") or it.get("audio_pista") is False:
                    continue
                k = _clave(it)
                if not k:
                    continue
                if isinstance(clips.get(k), dict):
                    res["ya"] += 1
                    continue
                if time.time() - t0 > tope_s:
                    res["faltan"] += 1
                    continue
                d = _medir_audio(it["ruta"], it.get("audio_canales") or 2, max(20.0, tope_s))
                if d is None:
                    d = {"v": VERSION, "dur": 0.0, "mudo": True, "sin_pista": True}
                clips[k] = d
                res["medidos"] += 1
                res["mudos"] += 1 if d.get("mudo") else 0
                nuevos += 1
                if nuevos % 20 == 0:
                    _guardar(clips)                              # por si se corta: lo medido no se pierde
            except Exception as ex:
                _aviso(log, "El sonido de %s no se pudo medir (%s)." % (str(it.get("nombre"))[:40], ex))
        if nuevos:
            _guardar(clips)
    except Exception as ex:
        _aviso(log, "No se pudo medir el sonido de las tomas (%s)." % ex)
    res["seg"] = round(time.time() - t0, 1)
    if res["medidos"]:
        _aviso(log, "Sonido de las tomas medido: %d (%.0f s)%s." % (
            res["medidos"], res["seg"], "; faltan %d para la próxima" % res["faltan"] if res["faltan"] else ""))
    return res


# ------------------------------------------------------------------------------ 39 · dónde empieza de verdad la frase
def _arranque(lv, t):
    """Con la curva de la voz (dB cada 20 ms) y el segundo t donde la transcripción pone el principio de una frase:
    [t, t_real, pausa_s, estado].
      «pausa»   justo antes de t hay silencio (PAUSA_S o más): la frase empieza en t_real (afinado al audio);
      «atras»   en t la persona venía hablando: el silencio anterior acaba en t_real (< t): ahí empieza la frase;
      «toma»    venía hablando desde que se encendió la cámara: el principio no se grabó;
      «seguido» no hay silencio en RETRO_S hacia atrás;
      «ruido»   no hay contraste entre voz y silencio (música encima): no se ve."""
    import numpy as np
    n = len(lv)
    i = int(round(t / PASO))
    if n < 25 or i >= n:
        return [round(t, 2), round(t, 2), 0.0, "ruido"]
    a, b = max(0, i - int(RETRO_S / PASO)), min(n, i + int(4.0 / PASO))
    v = lv[a:b]
    v = np.convolve(np.pad(v, 1, mode="edge"), np.ones(3) / 3.0, mode="valid")           # 60 ms
    piso, techo = float(np.percentile(v, 10)), float(np.percentile(v, 90))
    if techo - piso < CONTRASTE_DB:
        return [round(t, 2), round(t, 2), 0.0, "ruido"]
    calla = v < piso + 0.35 * (techo - piso)
    k0 = i - a

    def pausa_antes(j):
        """Cuadros callados seguidos justo antes de j (se perdonan chasquidos de hasta 2 cuadros)."""
        m, salto = j - 1, 0
        ult = j
        while m >= 0:
            if calla[m]:
                ult, salto = m, 0
            else:
                salto += 1
                if salto > 2:
                    break
            m -= 1
        return j - ult

    def habla_en(j):
        return j + 5 <= len(calla) and int((~calla[j:j + 5]).sum()) >= 4

    cerca = int(CERCA_S / PASO)
    # 1) ¿empieza a hablar cerca de t tras un silencio? (el primer arranque con pausa suficiente). Si en t todavía no
    # habla nadie (Whisper pone la primera frase en 0,0 s aunque la voz entre después), se mira más adelante
    lejos = cerca
    if int(calla[k0:k0 + 10].sum()) >= 8:
        lejos = int(ADELANTE_S / PASO)
    for j in range(max(1, k0 - cerca), min(len(calla) - 5, k0 + lejos) + 1):
        if not calla[j] and habla_en(j) and calla[j - 1]:
            p = pausa_antes(j)
            if p * PASO >= PAUSA_S:
                return [round(t, 2), round((a + j) * PASO, 2), round(p * PASO, 2), "pausa"]
    # 2) venía hablando: el silencio anterior
    j = min(len(calla) - 1, max(1, k0 - cerca))
    while j > 0:
        if not calla[j] and calla[j - 1]:                        # la voz vuelve en j
            p = pausa_antes(j)
            if p * PASO >= PAUSA_ATRAS_S and habla_en(j):
                return [round(t, 2), round((a + j) * PASO, 2), round(p * PASO, 2), "atras"]
            j -= max(1, p)
        else:
            j -= 1
    return [round(t, 2), round(a * PASO, 2), 0.0, "toma" if a == 0 else "seguido"]


def _arranques(it, voces, med):
    if not med or not med.get("env"):
        return []
    lv = _desempacar(med["env"], 110.0)
    out, vistos = [], set()
    for u in _frases(it, voces):
        t = round(u[0], 2)
        if t in vistos:
            continue
        vistos.add(t)
        out.append(_arranque(lv, t))
    return out


_ARR = {}


def arranques(it):
    """Para armado/frases_voz.arranques_de cuando el item aún no pasó por aplicar: lo mismo que der["voz_ini"], leído de
    la caché de medir (None si esa toma no está medida)."""
    try:
        clips = _leer()
        if not clips:
            return None
        voces = _voces(it, None)
        firma = (_MEMO["t"], tuple(round(float(p.get("ini") or 0.0), 2) for g in voces[:2] for p in g))
        memo = _ARR.get(it.get("ruta"))
        if memo and memo[0] == firma:                            # el armado pregunta muchas veces por la misma toma
            return memo[1]
        med = _medido(it, clips)
        res = (_arranques(it, voces, med) or None) if med else None
        if len(_ARR) > 4000:
            _ARR.clear()
        _ARR[it.get("ruta")] = (firma, res)
        return res
    except Exception:
        return None


# ------------------------------------------------------------------------------------- 40, 41 · lo que dice el texto
def momento_de_voz(texto, tipo=None):
    """(momento, motivo) si lo que se oye solo puede ser de la ceremonia (rito, oración, votos, declaración) o de la
    fiesta (brindis, maestro de ceremonias); None si no dice nada del momento. Una bendición suelta («que Dios te
    bendiga, hija») NO basta: también se da en la casa."""
    n = _normal(texto)
    for patron, motivo in RITO:
        if re.search(patron, n):
            return "IGLESIA", motivo
    if tipo in ("VOTOS", "DECLARACION"):
        return "IGLESIA", "votos"
    for patron, motivo in FESTEJO:
        if re.search(patron, n):
            return "FIESTA", motivo
    if tipo == "BRINDIS":
        return "FIESTA", "brindis"
    return None


def _quien_por_clase(n, k, tipo, momento, evento):
    """(mejora 2578) Como quien_habla, pero la clase de lo que se dice (k = frases_voz.clase) manda sobre las palabras
    de fe."""
    if re.search(PREGUNTA_VOTOS, n):
        return "oficiante", "pregunta los votos"
    if re.search(NOTARIO, n):
        return "notario", "lee el acta"
    if re.search(OFICIANTE.replace(LECTURA, LECTURA + r"\W*($|te alabamos)"), n):
        return "oficiante", "fórmula del rito"
    if k == "votos" or tipo in ("VOTOS", "DECLARACION"):
        if re.search(r"\bcomo mi (\w+ )?esposa\b", n):
            return "novio", "«como mi esposa»"
        if re.search(r"\bcomo mi (\w+ )?esposo\b", n):
            return "novia", "«como mi esposo»"
        return ("uno de los novios", "votos") if evento != "xv" else None
    if momento == "MAQUILLAJE":
        return ("fotógrafo o video", "guía la toma") if len(re.findall(GUIA, n)) >= 2 else None
    if k == "aviso" or (k in ("discurso", "charla") and re.search(MAESTRO, n)):
        return "maestro de ceremonias", "presenta o da la bienvenida"
    suyos = sorted((m.start(), quien, motivo) for p, quien, motivo in PARIENTES for m in [re.search(p, n)] if m)
    if suyos:                                    # el primero que nombra
        return suyos[0][1:]
    if re.search(r"\b(a )?mis (papas|padres|padrinos)\b|\bgracias (mama|papa|mami|papi)\b", n):
        return ("la quinceañera" if evento == "xv" else "uno de los novios" if evento == "boda" else "la persona "
                "festejada"), "habla de «mis papás»"
    if tipo == "BRINDIS":
        return "quien brinda", "brindis"
    if k == "familia":
        return "los festejados o su familia", "agradece o le habla a alguien suyo"
    if k == "oracion" and momento != "IGLESIA":
        return "quien da la bendición", "reza o bendice"
    if tipo == "PASTOR" and momento == "IGLESIA":
        return "oficiante", "habla de fe en la ceremonia"
    if k == "oracion":
        return "quien da la bendición", "reza o bendice"
    return None


def quien_habla(texto, tipo=None, momento=None, evento=None):
    """(quién, motivo) DEDUCIDO de lo que se dice y de cuándo (no de la voz: reconocer timbres pide la IA en la
    tarjeta); None si no se puede decir."""
    n = _normal(texto)
    if _mejora(2578):
        try:
            import frases_voz
            return _quien_por_clase(n, frases_voz.clase(texto), tipo, momento, evento)
        except Exception:                        # sin esas fórmulas: por las palabras, como antes
            pass
    if re.search(OFICIANTE, n):
        return "oficiante", "fórmula del rito"
    if re.search(r"\bcomo (mi )?(legitima |amada )?esposa\b", n):
        return "novio", "«como mi esposa»"
    if re.search(r"\bcomo (mi )?(legitimo |amado )?esposo\b", n):
        return "novia", "«como mi esposo»"
    if tipo in ("VOTOS", "DECLARACION") or re.search(r"\bte (prometo|elijo|escojo|recibo|acepto)\b", n):
        return "uno de los novios", "votos"
    if re.search(r"\b(mi|nuestra) (hija|nina|princesa)\b|\b(mi|nuestro) hijo\b", n):
        return "padre o madre", "dice «mi hija» o «mi hijo»"
    if re.search(MAESTRO, n):
        return "maestro de ceremonias", "presenta o da la bienvenida"
    if re.search(r"\bmi herman[ao]\b", n):
        return "hermano o hermana", "dice «mi hermana» o «mi hermano»"
    if re.search(r"\bmi (ahijad[ao])\b", n):
        return "padrino o madrina", "dice «mi ahijada» o «mi ahijado»"
    if re.search(r"\bmi niet[ao]\b", n):
        return "abuelo o abuela", "dice «mi nieta» o «mi nieto»"
    if re.search(r"\b(a )?mis (papas|padres|padrinos)\b|\bgracias (mama|papa|mami|papi)\b", n):
        return ("la quinceañera" if evento == "xv" else "uno de los novios" if evento == "boda" else "la persona "
                "festejada"), "habla de «mis papás»"
    if tipo == "BRINDIS":
        return "quien brinda", "brindis"
    if momento == "MAQUILLAJE" and len(re.findall(GUIA, n)) >= 2:
        return "fotógrafo o video", "guía la toma"
    if tipo == "PASTOR" and momento == "IGLESIA":
        return "oficiante", "habla de fe en la ceremonia"
    return None


def _nombres_evento():
    """(tipo de evento, {palabras del nombre}) del estado del programa. Sin nombre escrito, conjunto vacío."""
    try:
        with open(rutas.ESTADO, encoding="utf-8") as f:
            est = json.load(f)
    except Exception:
        return None, set()
    tipo = str(est.get("tipo_evento") or "").lower() or None
    pal = re.findall(r"\w+", _normal(est.get("nombre_xv") or ""))
    return tipo, {w for w in pal if len(w) >= 3 and not w.isdigit() and w not in SIN_NOMBRE}


# --------------------------------------------------------------------------------------- 42 · la nota de cada pasaje
def _nota(lv, pre, a, b, it, med):
    """(nota 1-5, [motivos], rango dB) de la voz en [a, b]: cuánto sobresale la voz de lo que hay entre palabras (eco
    del salón o música encima lo rellenan), si llega apagada (lejos del micrófono) y si el tramo está saturado, con
    viento o con música según el oído."""
    import numpy as np
    v = lv[int(a / PASO):max(int(a / PASO) + 1, int(b / PASO))]
    if len(v) < 20:
        return None
    rango = float(np.percentile(v, 90) - np.percentile(v, 10))
    nota = 1 + sum(1 for x in NOTA_RANGO if rango >= x)
    motivos = []
    if nota <= 2:
        motivos.append("la voz casi no sobresale del fondo (eco o ruido)")
    if pre is not None and len(pre):
        p = pre[int(a / (PASO * LENTO)):max(int(a / (PASO * LENTO)) + 1, int(b / (PASO * LENTO)))]
        if len(p) and float(np.median(p)) < PRESENCIA_LEJOS_DB:
            nota -= 1
            motivos.append("apagada, lejos del micrófono")
    mh = _oido_en(it, a, b)
    if mh and mh[0] >= MUSICA_MIN and mh[0] > mh[1]:
        nota -= 1
        motivos.append("música encima")
    if any(x < b and y > a for x, y in (med.get("sat") or []) + (med.get("lim") or [])):
        nota -= 1
        motivos.append("saturada")
    if any(x < b and y > a for x, y in med.get("viento") or []):
        nota -= 1
        motivos.append("viento")
    return max(1, min(5, nota)), motivos, round(rango, 1)


def _oido_en(it, a, b):
    """(música, habla) medias del oído en [a, b] (ventanas de 8 s cada 4 s) o None."""
    o = it.get("oido") or {}
    paso, ven, mus, hab = o.get("paso"), o.get("ventana"), o.get("musica") or [], o.get("habla") or []
    if not (paso and ven and mus):
        return None
    js = [j for j in range(len(mus)) if j * paso < b and j * paso + ven > a]
    if not js:
        return None
    return sum(mus[j] for j in js) / len(js), sum(hab[j] for j in js if j < len(hab)) / len(js)


# ------------------------------------------------------------------------------------------ 45, 46 · lo que oyó el oído
def _musica(it):
    """([[ini, fin]], parte) de la toma donde lo que suena es música y no voz, según el oído (AudioSet, ventanas de 8 s
    cada 4 s: música >= MUSICA_MIN y por encima del habla)."""
    o = it.get("oido") or {}
    paso, ven, mus, hab = o.get("paso"), o.get("ventana"), o.get("musica") or [], o.get("habla") or []
    if not (paso and ven and mus):
        return [], 0.0
    dur = float(it.get("dur") or 0.0) or (len(mus) - 1) * paso + ven
    tr = []
    for j, m in enumerate(mus):
        h = hab[j] if j < len(hab) else 0.0
        if m >= MUSICA_MIN and m > h:
            a, b = j * paso, min(dur, j * paso + ven)
            if tr and a <= tr[-1][1] + 0.01:
                tr[-1][1] = max(tr[-1][1], b)
            elif b > a:
                tr.append([a, b])
    tr = [[round(a, 1), round(b, 1)] for a, b in tr]
    return tr, round(sum(b - a for a, b in tr) / max(0.1, dur), 2)


def _picos(it, med):
    """[[grupo, segundo, fuerza]] de risas, aplausos y vítores. El oído nuevo (CLAP) ya guarda el tramo exacto de cada
    uno (oido["clap"]: [ini, fin, z, veredicto]); aquí solo los «strong» (lo «plausible» el armado tampoco lo pone:
    oido.CLAP_VALOR) y, con la curva de medir, afinados al segundo más fuerte (fuerza = dB sobre lo normal de la toma;
    sin curva, el centro del tramo y su z). Sin CLAP, la ventana de 8 s más segura del oído viejo, afinada igual (sin
    curva no se da: 8 s no es «el segundo exacto»)."""
    o = it.get("oido") or {}
    tot = None
    if med and med.get("tot"):
        try:
            tot = _desempacar(med["tot"], 110.0)
        except Exception:
            tot = None
    paso_l = PASO * LENTO
    out = []
    for g in GRUPOS_OIDO:
        segs = []
        con_clap = g in (o.get("clap") or {})
        for s in (o.get("clap") or {}).get(g) or []:
            try:
                if len(s) < 4 or s[3] == "strong":
                    segs.append((float(s[0]), float(s[1]), float(s[2]), True))
            except Exception:
                continue
        if not con_clap and tot is not None:
            serie = (o.get("sin_clap") or {}).get(g) or o.get(g) or []
            paso, ven = float(o.get("paso") or 4.0), float(o.get("ventana") or 8.0)
            mejor = max(range(len(serie)), key=lambda j: serie[j]) if serie else None
            if mejor is not None and serie[mejor] >= 0.5:
                segs.append((mejor * paso, mejor * paso + ven, float(serie[mejor]), False))
        for a, b, z, exacto in sorted(segs, key=lambda s: -s[2])[:3]:
            t, fuerza = (a + b) / 2.0, None
            if tot is not None and len(tot):
                import numpy as np
                i0, i1 = max(0, int((a - 0.3) / paso_l)), min(len(tot), int((b + 0.3) / paso_l) + 1)
                if i1 > i0:
                    v = tot[i0:i1]
                    v3 = np.convolve(np.pad(v, 1, mode="edge"), np.ones(3) / 3.0, mode="valid")
                    k = int(np.argmax(v3))
                    t = (i0 + k + 0.5) * paso_l
                    fuerza = round(float(v3[k] - np.median(tot)), 1)
            elif not exacto:
                continue
            out.append([g, round(t, 1), fuerza if fuerza is not None else round(z, 1)])
    out.sort(key=lambda p: p[1])
    return out[:TOPE_LISTA]


# ------------------------------------------------------------------------------------------------------------- aplicar
def _muda(it):
    """Como escenas_ia.toma_muda: sin pista o todo su audio medido al analizar por debajo de -70 dB."""
    if it.get("audio_pista") is False:
        return True
    niv = [x for x in (it.get("audio") or []) if isinstance(x, (int, float))]
    return bool(niv) and max(niv) <= -70.0


def _de_un_item(it, esc, clips, evento, nombres):
    """Los datos de UNA toma: {clave de der: valor}. No toca el item."""
    der = {}
    med = _medido(it, clips)
    voces = _voces(it, esc)
    tramos = _tramos_voz(voces)
    frases = _frases(it, voces)
    # 39 · dónde empieza cada frase
    if _mejora(2439) and med and frases:
        arr = _arranques(it, voces, med)
        if arr:
            der["voz_ini"] = arr[:3 * TOPE_LISTA]
    # 40 · la voz manda sobre el momento
    if _mejora(2440):
        for a, b, tipo, texto, _h in tramos:
            m = momento_de_voz(texto, tipo)
            if m:
                der["momento_por_voz"] = [m[0], m[1], texto.strip()[:140], round(a, 1)]
                if m[0] == "IGLESIA":
                    break                                        # la ceremonia manda sobre un «salud» suelto
    # 41 · quién habla (deducido)
    if _mejora(2441):
        habla = []
        for a, b, tipo, texto, hablante in tramos:
            q = quien_habla(texto, tipo, it.get("momento"), evento)
            if q:
                habla.append([round(a, 1), round(b, 1), q[0], "deducido: " + q[1]])
        if habla:
            der["habla"] = habla[:TOPE_LISTA]
    # 42 · nota de la voz de cada pasaje
    if _mejora(2442) and med and med.get("env") and tramos:
        try:
            lv = _desempacar(med["env"], 110.0)
            pre = _desempacar(med["pre"], 60.0) if med.get("pre") else None
            notas = []
            for a, b, _tipo, _texto, _h in tramos:
                r = _nota(lv, pre, a, b, it, med)
                if r:
                    notas.append([round(a, 1), round(b, 1), r[0], ", ".join(r[1]), r[2]])
            if notas:
                der["voz_nota"] = notas[:TOPE_LISTA]
        except Exception:
            pass
    # 43 · palabras clave de este tipo de evento · 44 · nombres dichos
    if frases and (_mejora(2443) or _mejora(2444)):
        try:
            import frases_voz
            pts, dichos = [], []
            for a, b, texto, _tipo, _clase, _ok in frases:
                if _mejora(2443) and evento:
                    p, que = frases_voz.puntos(texto, evento)
                    if p >= 1.0:
                        pts.append([round(a, 1), round(b, 1), p, ", ".join(que[:4])])
                if _mejora(2444) and nombres:
                    for w in frases_voz.nombres_en(texto, nombres):
                        dichos.append([round(a, 1), w.capitalize()])
            if pts:
                der["voz_puntos"] = sorted(pts, key=lambda x: -x[2])[:TOPE_LISTA]
            if dichos:
                der["nombres_dichos"] = dichos[:TOPE_LISTA]
        except Exception:
            pass
    # 45 · risas y aplausos con su segundo
    if _mejora(2445) and it.get("oido"):
        picos = _picos(it, med)
        if picos:
            der["picos"] = picos
    # 46 · la música es música
    if _mejora(2446) and it.get("oido"):
        tr, parte = _musica(it)
        if tr:
            der["musica"] = _cortas(tr)
            der["musica_parte"] = parte
    # 47 · viento y golpes · 48 · saturado
    if med:
        if _mejora(2447):
            if med.get("viento"):
                der["viento"] = med["viento"]
            if med.get("golpes"):
                der["golpes"] = med["golpes"][:TOPE_LISTA]
        if _mejora(2448):
            # recortado de verdad (muestras al tope) o aplastado contra el techo del limitador del celular
            if med.get("sat") and (med.get("sat_parte") or 0.0) >= SAT_PARTE_MIN:
                der["saturado"] = med["sat"]
                der["saturado_parte"] = med.get("sat_parte")
            elif med.get("lim") and (med.get("lim_parte") or 0.0) >= LIM_PARTE_MIN:
                der["saturado"] = med["lim"]
                der["saturado_parte"] = med.get("lim_parte")
    # 49 · un solo canal (ya lo mide el análisis: mejora 883; medir lo repite para las tomas viejas)
    if _mejora(2449):
        can = (med or {}).get("can") or {}
        if it.get("audio_un_lado") or can.get("lado"):
            der["canal"] = it.get("audio_un_lado") or can.get("lado")
        elif it.get("audio_contrafase") is not None or can.get("contra"):
            der["canal"] = "contrafase"
        elif it.get("audio_canales") == 1:
            der["canal"] = "mono"
    # 50 · silencio real
    if _mejora(2450):
        if _muda(it) or (med or {}).get("mudo"):
            der["sin_sonido"] = True
        elif (med or {}).get("sil"):
            der["silencios"] = med["sil"]
    return der


MIS_CLAVES = ("voz_ini", "momento_por_voz", "habla", "voz_nota", "voz_puntos", "nombres_dichos", "picos", "musica",
              "musica_parte", "viento", "golpes", "saturado", "saturado_parte", "canal", "sin_sonido", "silencios",
              "idioma")
IDIOMAS = {"en": "inglés", "fr": "francés", "pt": "portugués", "it": "italiano", "de": "alemán", "ko": "coreano",
           "ja": "japonés", "zh": "chino", "nl": "neerlandés", "ru": "ruso"}


def aplicar(items, log=None):
    """Añade a cada video sus datos de voz y sonido en it.setdefault("der", {}) (claves de MIS_CLAVES; las que ya no
    tocan se quitan). Rápido: solo lee lo ya analizado y, si existe, lo de medir (nunca abre el material). No lanza
    nunca. Devuelve {"dato": cuántos items lo llevan}."""
    cuenta = {}
    try:
        clips = _leer()
        esc = _cache_voces(items or [])
        evento, nombres = _nombres_evento()
        for it in items or []:
            try:
                if not isinstance(it, dict) or it.get("tipo") not in ("video", "dron"):
                    continue
                nuevo = _de_un_item(it, esc, clips, evento, nombres)
                lg = it.get("idioma_voz")
                if lg and lg != "es" and _mejora_51():       # (mejora 2451) solo cuando NO es español
                    nuevo = dict(nuevo or {}, idioma=lg)
                der = it.get("der") if isinstance(it.get("der"), dict) else None
                if der is None and not nuevo:
                    continue
                der = it.setdefault("der", {}) if der is None else der
                for k in MIS_CLAVES:
                    der.pop(k, None)
                der.update(nuevo)
                for k in nuevo:
                    cuenta[k] = cuenta.get(k, 0) + 1
                mv = nuevo.get("momento_por_voz")
                if mv and it.get("momento") and mv[0] != it.get("momento"):
                    cuenta["momento_por_voz_distinto"] = cuenta.get("momento_por_voz_distinto", 0) + 1
            except Exception as ex:
                _aviso(log, "Voz de %s sin derivar (%s)." % (str(it.get("nombre"))[:40], ex))
    except Exception as ex:
        _aviso(log, "No se pudieron derivar los datos de voz (%s)." % ex)
    return cuenta


def _mejora_51():
    try:
        import mejoras
        return bool(mejoras.activa(2451))
    except Exception:
        return True


# -------------------------------------------------------------------------------------------------------------- lineas
def _n(x):
    """Segundos como en los nombres de los archivos: «3,5»."""
    try:
        t = ("%.1f" % float(x)).rstrip("0").rstrip(".")
        return t.replace(".", ",")
    except Exception:
        return str(x)


def _tr(tramos, n=4):
    t = ", ".join("%s-%s s" % (_n(a), _n(b)) for a, b in tramos[:n])
    return t + (" y %d más" % (len(tramos) - n) if len(tramos) > n else "")


def lineas(it):
    """[(grupo, texto)] para los metadatos legibles de la toma: todo en el grupo «VOZ», en español llano."""
    out = []
    try:
        der = it.get("der") or {}
        if not isinstance(der, dict):
            return []
        if der.get("idioma"):
            out.append(("VOZ", "Se habla en %s (transcrito en ese idioma)." % IDIOMAS.get(der["idioma"], der["idioma"])))
        mv = der.get("momento_por_voz")
        if mv:
            t = "Por lo que se oye es %s (%s: «%s»)" % (NOMBRE_MOMENTO.get(mv[0], mv[0]).upper(), mv[1],
                                                        str(mv[2])[:90])
            if it.get("momento") and it.get("momento") != mv[0]:
                t += ", aunque está como %s" % NOMBRE_MOMENTO.get(it["momento"], it["momento"])
            out.append(("VOZ", t + "."))
        con_articulo = {"oficiante": "el oficiante", "novio": "el novio", "novia": "la novia",
                        "maestro de ceremonias": "el maestro de ceremonias", "padre o madre": "el padre o la madre",
                        "fotógrafo o video": "quien graba o toma las fotos"}
        for a, b, quien, motivo in der.get("habla") or []:
            out.append(("VOZ", "De %s a %s s habla %s (%s)." % (_n(a), _n(b), con_articulo.get(quien, quien), motivo)))
        for x in der.get("voz_nota") or []:
            out.append(("VOZ", "Voz de %s a %s s: nota %d de 5%s." % (_n(x[0]), _n(x[1]), x[2],
                                                                     " (%s)" % x[3] if x[3] else "")))
        for t, real, pausa, estado in der.get("voz_ini") or []:
            if estado == "atras":
                out.append(("VOZ", "La frase de %s s empieza de verdad en %s s (venía hablando)." % (_n(t), _n(real))))
            elif estado == "toma":
                out.append(("VOZ", "La frase de %s s ya venía dicha al encender la cámara: su principio no se grabó."
                            % _n(t)))
            elif estado == "pausa" and abs(real - t) >= 0.3:
                out.append(("VOZ", "La frase de %s s empieza en %s s, tras %s s de silencio." % (_n(t), _n(real),
                                                                                              _n(pausa))))
        for a, _b, pts, que in der.get("voz_puntos") or []:
            out.append(("VOZ", "Frase clave en %s s: %s (%s punto%s)." % (_n(a), que, _n(pts),
                                                                         "" if float(pts) == 1.0 else "s")))
        for t, nombre in der.get("nombres_dichos") or []:
            out.append(("VOZ", "Dicen «%s» en %s s." % (nombre, _n(t))))
        nombre_g = {"aplausos": "Aplausos", "vitores": "Vítores", "risas": "Risas"}
        for g in GRUPOS_OIDO:
            ts = [p[1] for p in der.get("picos") or [] if p[0] == g]
            if ts:
                out.append(("VOZ", "%s: lo más fuerte en %s s." % (nombre_g[g], ", ".join(_n(t) for t in ts[:4]))))
        if der.get("musica"):
            parte = float(der.get("musica_parte") or 0.0)
            out.append(("VOZ", "Suena música y no voz %s." % ("en toda la toma" if parte >= 0.95 else
                                                              "en " + _tr(der["musica"]))))
        if der.get("viento"):
            out.append(("VOZ", "Viento en el micrófono en %s: mejor sin su sonido." % _tr(der["viento"])))
        if der.get("golpes"):
            out.append(("VOZ", "Golpes al micrófono en %s s." % ", ".join(_n(t) for t in der["golpes"][:5])))
        if der.get("saturado"):
            out.append(("VOZ", "Sonido saturado en %s (%d %% de lo que suena)." % (
                _tr(der["saturado"]), round(100 * float(der.get("saturado_parte") or 0.0)))))
        if der.get("canal") == "contrafase":
            out.append(("VOZ", "Un canal va invertido: en mono el sonido se anula."))
        elif der.get("canal") == "mono":
            out.append(("VOZ", "Sonido en un solo canal (mono)."))
        elif der.get("canal"):
            out.append(("VOZ", "Solo suena el canal %s." % der["canal"]))
        if der.get("sin_sonido"):
            out.append(("VOZ", "Sin sonido: no sirve «en vivo»."))
        elif der.get("silencios"):
            out.append(("VOZ", "Silencio total en %s." % _tr(der["silencios"])))
    except Exception:
        pass
    return out


# ------------------------------------------------------------------------------------------ 52 · el texto del evento
def _hora(it):
    return str(it.get("hora") or "")


def discursos(items):
    """52 · Lo que se dijo en cada toma, en orden: [{"toma", "ruta", "momento", "hora", "ini", "fin", "tipo", "quien",
    "texto"}] (cada pasaje, corto o frase suelta; el texto entero, juntando sus oraciones). No escribe nada."""
    out = []
    try:
        its = [it for it in items or [] if isinstance(it, dict) and it.get("tipo") in ("video", "dron")]
        esc = _cache_voces(its)
        evento, _nombres = _nombres_evento()
        for it in sorted(its, key=_hora):
            der = it.get("der") or {}
            mv = der.get("momento_por_voz") if _mejora(2440) else None
            for a, b, tipo, texto, _h in _tramos_voz(_voces(it, esc)):
                if not texto.strip():
                    continue
                q = quien_habla(texto, tipo, it.get("momento"), evento) if _mejora(2441) else None
                out.append({"toma": it.get("nombre") or os.path.basename(str(it.get("ruta") or "")),
                            "ruta": it.get("ruta"), "momento": (mv[0] if mv else None) or it.get("momento"),
                            "hora": _hora(it), "ini": round(a, 1), "fin": round(b, 1), "tipo": tipo,
                            "quien": q[0] if q else None, "texto": texto.strip()})
    except Exception:
        pass
    return out


def _reloj(s):
    s = int(round(float(s)))
    return "%d:%02d" % (s // 60, s % 60)


def texto_del_evento(items):
    """52 · El texto legible de todo lo que se dijo, por momento y por toma (para buscar «donde habla el papá» y para
    captions). Solo lo arma: guardarlo junto al material es cosa de quien lo llame. "" si no hay nada o el
    interruptor 2452 está apagado."""
    if not _mejora(2452):
        return ""
    try:
        ds = discursos(items)
        if not ds:
            return ""
        lin = []
        for mom in ("MAQUILLAJE", "IGLESIA", "FIESTA", None):
            suyos = [d for d in ds if (d["momento"] if d["momento"] in NOMBRE_MOMENTO else None) == mom]
            if not suyos:
                continue
            lin.append(NOMBRE_MOMENTO.get(mom, "sin momento").upper())
            toma = None
            for d in suyos:
                if d["toma"] != toma:
                    toma = d["toma"]
                    corto = re.sub(r"\s+-\s+.*$", "", os.path.splitext(toma)[0])[:60]
                    lin.append("  %s%s" % (corto, "  (%s)" % d["hora"][11:16] if len(d["hora"]) >= 16 else ""))
                quien = "%s (deducido)" % d["quien"] if d["quien"] else {
                    "PASTOR": "prédica", "VOTOS": "votos", "BRINDIS": "brindis", "DECLARACION": "declaración"}.get(
                        d["tipo"], "habla")
                lin.append("    %s-%s · %s: «%s»" % (_reloj(d["ini"]), _reloj(d["fin"]), quien, d["texto"]))
            lin.append("")
        return "\n".join(lin).rstrip() + "\n"
    except Exception:
        return ""

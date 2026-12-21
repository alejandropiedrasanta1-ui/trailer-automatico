# -*- coding: utf-8 -*-
"""
banco_sfx.py - (5-dic, la persona: «mejora los SFX, están muy simples los armados y los resultados») El banco de
efectos de sonido REALES y el diseño sonoro que se pone encima de la música.

MEDIDO antes: el programa tenía UN whoosh de verdad, un riser y golpes sintetizados (recursos/sfx, «suenan baratos»
el 30-nov); los 51 «Film sound» del pack de overlays son 15 sonidos distintos repetidos. Ahora:

  recursos/audio/SFX/<TIPO>/   ~170 sonidos con licencia (de la biblioteca de CineCaptions de la persona): WHOOSH,
                               RISER, GOLPE (hits, bass hits, slams), CINE (booms, drops: se clasifican por su forma)
                               y CAMARA (obturadores). recursos/audio va fuera de git y cifrado para Mac (protegidos.py)
  DATOS/sfx/<TIPO>/            los que agregue la persona (mismas carpetas)

Cada sonido se mide UNA vez (cache en DATOS/sfx_banco.json): cuánto dura, dónde está su PICO, cuánto sube antes y su
fuerza (dB RMS en 400 ms alrededor del pico). Con eso:
  - se clasifica: whoosh (pico en medio), golpe (ataque seco), riser (termina en el pico), camara (clic corto);
  - se pone con el PICO en el cuadro que toca (el corte, el título), no con su inicio;
  - lleva SU volumen (OBJ_DB - su fuerza): ni se pierde bajo la música ni la tapa;
  - se turnan: en un mismo evento ningún sonido se repite hasta haber usado los demás de su tipo, y dos seguidos nunca
    son el mismo.

disenar(...) pone la capa del video automático (build_trailers) en la pista «DISEÑO SONORO» (sin «SFX» en el nombre:
mezcla.nivelar no la toca, el volumen de cada uno va aquí). reel(...) la de las plantillas (armar_ref): solo un whoosh
suave en los fundidos donde la música de la referencia no trae ya uno.
"""
import os
import re
import json
import random
import subprocess

import rutas

PISTA = "DISEÑO SONORO"
PISTA_SUBIDAS = "DISEÑO SONORO 2"     # los risers: su pico cae donde entra el golpe (en una pista no se pisan)
CACHE = os.path.join(rutas.DATOS, "sfx_banco.json")
MEDIDA_V = 2                          # (21-dic, mejoras 2495 y 2496) la medida trae además «ataque» y «claro»
# (21-dic, mejora 2495; MEDIDO: de 167 archivos servían 84) un GOLPE cuyo volumen llega a 6 dB de su máximo en este
# tiempo es un golpe aunque su máximo caiga después (el grave «florece» 0,16-1,5 s tras el ataque): los ya aceptados
# miden de 0,00 a 0,06 s; los lentos que siguen fuera, de 0,14 a 0,24
GOLPE_ATAQUE_MAX_S = 0.06
# un obturador se mide por lo que SUENA, no por lo que dura el archivo (traen hasta 2 s de silencio detrás): los ya
# aceptados suenan de 0,26 a 0,84 s
CAMARA_SUENA_MAX_S = 1.0
# (mejora 2499) el cuerpo de un sonido: desde que empieza hasta esto después de su pico; eso no pisa un momento en vivo
CUERPO_COLA_S = 1.0
# (mejora 2496) la música «clara» en un instante: su centro espectral pasa de esto (la mediana de las 40 canciones de
# los estilos, medida el 21-dic; ver color_musica)
COLOR_CLARO_HZ = 1100.0
# carpeta -> tipo (CINE se reparte por la forma de cada sonido)
CARPETAS = {"WHOOSH": "whoosh", "RISER": "riser", "GOLPE": "golpe", "CINE": None, "CAMARA": "camara"}
# fuerza (dB RMS en 400 ms alrededor del pico) a la que suena cada uso. La música va a -18 LUFS (mezcla.OBJETIVOS)
# (5-dic, MEDIDO en BODA 6 con -26: los whoosh 5-15 dB bajo la música, casi no se oían) un poco más arriba
OBJ_DB = {"whoosh": -19.0, "whoosh_suave": -22.0, "golpe": -17.0, "golpe_suave": -20.0, "riser": -20.0,
          "camara": -22.0}
# en las plantillas, cada whoosh respecto a la música de la referencia EN ESE INSTANTE (cada una suena distinto)
REEL_BAJO_MUSICA_DB = 5.0
# (5-dic, MEDIDO en el 1 min vertical: el golpe de la fiesta 5 dB y su riser 9 dB bajo la música fuerte; el del nombre
# 4 dB sobre la intro suave) tras la mezcla (ajustar), cada uno a esta distancia de la música en su pico, sin bajar de
# OBJ_DB - 3 ni subir de OBJ_DB + 7
SOBRE_MUSICA_DB = {"golpe": -1.0, "golpe_suave": -4.0, "riser": -3.0, "whoosh": -3.0, "whoosh_suave": -5.0,
                   "camara": -6.0}
# (5-dic, VISTO: «Pottery Breaking» como golpe de la fiesta) los que no van en una boda ni en unos XV: objetos, terror,
# coches, máquinas, dibujos animados
FUERA = re.compile(r"click|baseball|\bbat\b|metal|plastic|pottery|wooden|table|smack|glitch|creaky|data |hole loop|"
                   r"machine|door|dog|bark|scrape|ghost|growl|rasp|eerie|chopper|wobble|zip up|\bcar\b|rally|blade|"
                   r"fire|splash|cutoff|digital|laser|cartoon|punch|glass|break|titanic|rejected|collapse", re.I)
GANANCIA_MAX = (-30.0, 14.0)
LARGO_MAX_S = {"whoosh": 3.5, "golpe": 4.5, "riser": 6.0, "camara": 1.0}
# separación mínima (s) entre dos sonidos de la capa: que no se amontonen
SEPARACION_S = 1.6
# (como sfx.LARGO_SOBRIO_S) en los videos largos solo lo importante: ni whoosh en los fundidos ni golpes en cada lento
LARGO_SOBRIO_S = 600.0
LENTO_CADA_S = 12.0           # como mucho un golpe suave de cámara lenta cada tantos segundos
WHOOSH_CADA_S = 3.5           # y un whoosh de fundido cada tantos
RIESGO_REF_DB = 6.0           # reel: la referencia ya trae un sonido en el corte si su banda alta sube esto sobre lo normal

_MEDIDAS = {}
_USOS = {}                    # ruta -> veces usada en este evento
_ULTIMO = {}                  # tipo -> ruta del último puesto
_IMPORTADOS = {}              # ruta -> MediaPoolItem
_PUESTOS = {}                 # (pista, cuadro de inicio) -> (nivel, fuerza, cuadro del pico desde el inicio): ajustar


def reiniciar(semilla=None):
    """Al empezar un evento: cuenta de usos a cero (cada evento estrena su orden de sonidos)."""
    _USOS.clear()
    _ULTIMO.clear()
    _IMPORTADOS.clear()
    _RNG.seed(semilla)


_RNG = random.Random()


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _carpetas():
    # (9-dic, VISTO con la 1.9.103 instalada: ningún whoosh del banco en su registro) instalado en Windows rutas.AUDIO
    # es DATOS/audio y ahí solo llegan los archivos sueltos (rutas.guardar_protegidos): la carpeta SFX se queda en
    # recursos/audio del programa, así que también se mira ahí
    out, vistas = [], set()
    for base in (os.path.join(rutas.AUDIO, "SFX"), os.path.join(rutas.RECURSOS, "audio", "SFX"),
                 os.path.join(rutas.DATOS, "sfx")):
        for nombre, tipo in CARPETAS.items():
            d = os.path.join(base, nombre)
            if os.path.isdir(d) and os.path.normcase(d) not in vistas:
                vistas.add(os.path.normcase(d))
                out.append((d, tipo))
    return out


def _leer(ruta, sr=22050):
    import numpy as np
    try:
        p = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                           capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA)
    except Exception:
        return None
    x = np.frombuffer(p.stdout, np.float32)
    return x if x.size > sr // 20 else None


def medir(ruta):
    """{dur, ini, fin, pico, sube, baja, fuerza, grave, ataque, claro} de un sonido (s y dB); None si no se puede leer.
    ataque (mejora 2495): segundos desde que empieza a sonar hasta llegar a 6 dB de su máximo. claro (mejora 2496): el
    centro de su espectro (Hz) en los 400 ms de alrededor del pico: bajo = oscuro (un golpe grave, 40-200), alto =
    claro (aire, brillo: 2000-5000)."""
    import numpy as np
    sr = 22050
    x = _leer(ruta, sr)
    if x is None:
        return None
    hop = sr // 50
    n = x.size // hop
    fr = x[:n * hop].reshape(n, hop)
    rms = np.sqrt((fr ** 2).mean(1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    pk = int(rms.argmax())
    vivo = db > db.max() - 30
    ini = int(np.argmax(vivo))
    fin = n - int(np.argmax(vivo[::-1]))
    a, b = max(0, pk - 10), min(n, pk + 10)                 # 400 ms alrededor del pico
    fuerza = 10 * np.log10(float((rms[a:b] ** 2).mean()) + 1e-12)
    seg = x[a * hop:b * hop]
    sp = np.abs(np.fft.rfft(seg * np.hanning(seg.size))) if seg.size > 256 else None
    if sp is not None:
        f = np.fft.rfftfreq(seg.size, 1.0 / sr)
        grave = float((sp[f < 250] ** 2).sum() / ((sp ** 2).sum() + 1e-12))
        claro = float(((sp ** 2) * f).sum() / ((sp ** 2).sum() + 1e-12))
    else:
        grave, claro = 0.0, 0.0
    ataque = max(0, int(np.argmax(db >= db.max() - 6.0)) - ini)
    return {"dur": round(x.size / float(sr), 3), "ini": round(ini / 50.0, 2), "fin": round(fin / 50.0, 2),
            "pico": round(pk / 50.0, 2), "sube": round((pk - ini) / 50.0, 2), "baja": round((fin - pk) / 50.0, 2),
            "fuerza": round(float(fuerza), 1), "grave": round(grave, 2), "ataque": round(ataque / 50.0, 2),
            "claro": int(round(claro))}


def clasificar(m, pista=None):
    """El tipo de un sonido por su forma (pista: el de su carpeta; manda salvo que la forma diga otra cosa clara)."""
    if m is None:
        return None
    dur, sube, baja = m["dur"], m["sube"], m["baja"]
    riser = sube >= 0.8 and baja <= 0.6 * sube
    recuperar = _mejora(2495)
    if pista == "camara":
        if dur <= 1.5:
            return "camara"
        # (21-dic, mejora 2495) el archivo dura más por el silencio de detrás: cuenta lo que suena
        return "camara" if recuperar and m.get("fin", dur) - m.get("ini", 0.0) <= CAMARA_SUENA_MAX_S else None
    if pista == "riser":
        return "riser" if riser else None
    if pista == "golpe":
        if sube <= 0.15:
            return "golpe"
        # (21-dic, mejora 2495) ataque seco y máximo tardío: sigue siendo un golpe (banco() lo ancla en su ataque)
        return "golpe" if recuperar and m.get("ataque", 9.0) <= GOLPE_ATAQUE_MAX_S else None
    if pista == "whoosh":                          # el whoosh seco (sin subida) no sirve para un fundido
        if riser:
            return "riser"
        return "whoosh" if 0.12 <= sube <= 1.2 and dur >= 0.3 else None
    if riser:                                      # CINE: por la forma
        return "riser"
    if sube <= 0.1 and dur >= 0.4:
        return "golpe"
    return "whoosh" if 0.12 <= sube <= 1.2 and dur <= 4.0 else None


def banco(log=None):
    """{tipo: [(ruta, medida)]} de todo lo que hay (medido una vez; cache en DATOS/sfx_banco.json)."""
    if _MEDIDAS.get("_banco") is not None:
        return _MEDIDAS["_banco"]
    try:
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    except Exception:
        cache = {}
    if cache.get("_v") != MEDIDA_V:
        cache = {"_v": MEDIDA_V}
    out, nuevos = {}, 0
    vistos = set()
    fuera = []                                    # (mejora 2495) [(ruta, motivo)] de lo que no entra: descartes()
    recuperar = _mejora(2495)
    for d, pista in _carpetas():
        for f in sorted(os.listdir(d)):
            if not f.lower().endswith((".wav", ".mp3", ".aif", ".aiff", ".flac", ".m4a")):
                continue
            ruta = os.path.join(d, f)
            try:
                st = os.stat(ruta)
            except OSError:
                continue
            clave = "%s|%d" % (os.path.relpath(ruta, os.path.dirname(d)), st.st_size)
            m = cache.get(clave)
            if m is None:
                m = medir(ruta)
                cache[clave] = m
                nuevos += 1
            if not m:
                fuera.append((ruta, "no se puede leer"))
                continue
            huella = (round(m["dur"], 2), m["pico"], m["fuerza"])  # el mismo sonido con otro nombre: una vez
            if huella in vistos:
                fuera.append((ruta, "repetido (el mismo sonido con otro nombre)"))
                continue
            vistos.add(huella)
            tipo = clasificar(m, pista)
            if FUERA.search(os.path.splitext(f)[0]):
                fuera.append((ruta, "no va en una boda ni en unos XV (por su nombre)"))
                continue
            largo = m["dur"]
            if recuperar and tipo in ("golpe", "camara"):          # (mejora 2495) sin el silencio de detrás del archivo
                largo = min(largo, m.get("fin", largo) - m.get("ini", 0.0))
            if tipo and largo <= LARGO_MAX_S.get(tipo, 6.0) + 4.0:
                if tipo == "golpe" and m["sube"] > 0.15 and m.get("ataque") is not None:
                    # (mejora 2495) golpe de máximo tardío: se pone por su ATAQUE (lo que se oye como el golpe), no por
                    # su máximo, o sonaría antes del corte
                    p = round(m.get("ini", 0.0) + m["ataque"], 2)
                    m = dict(m, pico=p, sube=m["ataque"], baja=round(m.get("fin", m["dur"]) - p, 2), recuperado=True)
                elif recuperar and tipo == "camara" and m["dur"] > 1.5:
                    m = dict(m, recuperado=True)
                out.setdefault(tipo, []).append((ruta, m))
            else:
                fuera.append((ruta, _motivo_forma(m, pista) if not tipo else "demasiado largo (%.1f s)" % largo))
    _MEDIDAS["_fuera"] = fuera
    if nuevos:
        try:
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            with open(CACHE, "w", encoding="utf-8") as f:
                json.dump(cache, f)
        except Exception:
            pass
        if log:
            log("Banco de SFX: %d sonidos medidos por primera vez." % nuevos)
    _MEDIDAS["_banco"] = out
    return out


def _motivo_forma(m, pista):
    """Por qué la forma de un sonido no sirve para lo que dice su carpeta, en llano (mejora 2495)."""
    sube, baja = m["sube"], m["baja"]
    if pista == "camara":
        return "obturador largo (suena %.1f s)" % (m.get("fin", m["dur"]) - m.get("ini", 0.0))
    if pista == "golpe":
        return "golpe blando (tarda %.2f s en llegar a su fuerza)" % m.get("ataque", sube)
    if pista == "riser":
        return "no termina en su pico (sube %.1f s y luego suena %.1f s más)" % (sube, baja) if sube >= 0.8 else \
            "subida muy corta (%.2f s)" % sube
    if pista == "whoosh":
        return "whoosh seco, sin subida (%.2f s): no sirve para un fundido" % sube if sube < 0.12 else \
            "whoosh de subida larga (%.1f s)" % sube
    return "mezcla de subida y golpe en un solo archivo (sube %.1f s, cae %.1f s): no es whoosh, ni golpe ni subida" % (
        sube, baja)


def descartes():
    """(21-dic, mejora 2495) [(ruta, motivo)] de cada sonido del banco que NO se usa, tal como salió de banco()."""
    banco()
    return list(_MEDIDAS.get("_fuera") or [])


def hay():
    b = banco()
    return bool(b.get("whoosh")) and bool(b.get("golpe"))


SUBE_HOLGURA_S = 0.5          # (mejora 2397) una subida puede tardar esto más que su hueco: se le recorta la cabeza


def _por_subida():
    try:
        import mejoras
        return mejoras.activa(2397)
    except Exception:
        return True


def _suena_s(m):
    """Lo que SUENA un sonido (sin el silencio de delante y de detrás del archivo)."""
    return max(0.0, float(m.get("fin", m["dur"])) - float(m.get("ini", 0.0)))


def _por_color(lista, claro):
    """(mejora 2496) La mitad más CLARA (claro=True) o más OSCURA (False) de esos sonidos, por el centro de su
    espectro; la lista entera si son menos de 6 (no vale la pena partirla) o si falta la medida."""
    con = [x for x in lista if x[1].get("claro") is not None]
    if len(con) < 6 or len(con) < len(lista):
        return lista
    medio = sorted(x[1]["claro"] for x in con)[len(con) // 2]
    return [x for x in con if (x[1]["claro"] >= medio) == bool(claro)] or lista


def elegir(tipo, largo_max=None, grave=None, sube_max=None, claro=None):
    """(ruta, medida) del sonido de ese tipo menos usado en este evento (nunca el mismo que el anterior); None.
    sube_max (21-dic, mejora 2397; MEDIDO: de 19 subidas del banco solo 8 duran ≤ 3 s, pero 17 SUBEN en ≤ 3,5 s y
    poner(al="fin") ya les recorta la cabeza): las que terminan en su pico se eligen por lo que tardan en subir, no por
    lo que dura el archivo: el doble de variedad y menos veces la misma subida en un evento.
    claro (21-dic, mejora 2496): True = de los más claros (aire, brillo), False = de los más oscuros; None (lo de
    siempre) = cualquiera. Para que el sonido no caiga donde ya está la música (color_musica)."""
    lista = banco().get(tipo) or []
    if sube_max:
        lista = [x for x in lista if x[1].get("sube", 99.0) <= sube_max] or lista
    elif largo_max:
        if tipo in ("golpe", "camara") and _mejora(2495):  # (mejora 2495) por lo que suena, no por el archivo
            lista = [x for x in lista if min(x[1]["dur"], _suena_s(x[1])) <= largo_max] or lista
        else:
            lista = [x for x in lista if x[1]["dur"] <= largo_max] or lista
    if grave is not None:
        con = [x for x in lista if (x[1].get("grave", 0) >= 0.3) == grave]
        lista = con or lista
    if claro is not None and _mejora(2496):
        lista = _por_color(lista, claro)
    if not lista:
        return None
    ult = _ULTIMO.get(tipo)
    cand = [x for x in lista if x[0] != ult] or lista
    menos = min(_USOS.get(r, 0) for r, _ in cand)
    cand = [x for x in cand if _USOS.get(x[0], 0) == menos]
    r, m = cand[_RNG.randrange(len(cand))]
    _USOS[r] = _USOS.get(r, 0) + 1
    _ULTIMO[tipo] = r
    return r, m


def _clip(mp, carpeta, ruta):
    c = _IMPORTADOS.get(ruta)
    if c is not None:
        return c
    try:
        for x in carpeta.GetClipList() or []:
            if os.path.normcase(x.GetClipProperty("File Path") or "") == os.path.normcase(ruta):
                _IMPORTADOS[ruta] = x
                return x
    except Exception:
        pass
    try:
        antes = mp.GetCurrentFolder()
        mp.SetCurrentFolder(carpeta)
        r = mp.ImportMedia([ruta]) or []
        if antes is not None:
            mp.SetCurrentFolder(antes)
    except Exception:
        r = []
    if r:
        _IMPORTADOS[ruta] = r[0]
        return r[0]
    return None


def _fps_clip(clip, defecto):
    try:
        return float(clip.GetClipProperty("FPS") or 0) or float(defecto)
    except Exception:
        return float(defecto)


def pista(tl, nombre=PISTA):
    for t in range(1, tl.GetTrackCount("audio") + 1):
        if (tl.GetTrackName("audio", t) or "").strip().upper() == nombre.upper():
            tl.SetTrackLock("audio", t, False)
            return t
    if not (tl.AddTrack("audio", "stereo") or tl.AddTrack("audio")):
        return None
    t = tl.GetTrackCount("audio")
    tl.SetTrackName("audio", t, nombre)
    return t


def poner(tl, mp, carpeta, t, tipo, cuadro, fps, ocupado, nivel=None, largo_max=None, grave=None, al="pico",
          fundir=True, objetivo_db=None, golpes=None, evitar=None, claro=None):
    """Un sonido de `tipo` con su PICO (al="pico") o su FIN (al="fin", risers) en `cuadro` (desde el inicio de la
    línea). ocupado: [(a, b)] cuadros ya usados en la pista (se agrega). Devuelve el nombre del sonido o None.
    (21-dic) golpes (mejora 2497): los golpes de la canción (cuadros desde el inicio de la línea); una subida
    (al="fin") EMPIEZA en uno de ellos, recortando su cabeza (lo más flojo) como mucho un tercio. evitar (mejora 2499):
    [(a, b)] momentos en vivo; el CUERPO del sonido (de su inicio a CUERPO_COLA_S tras su pico) no los pisa. claro
    (mejora 2496): ver elegir. Sin esos tres, hace lo de siempre."""
    st = tl.GetStartFrame()
    fin_tl = tl.GetEndFrame() - st
    largo_max = largo_max or LARGO_MAX_S.get(tipo)
    if al == "fin" and largo_max and _por_subida():
        el = elegir(tipo, None, grave, sube_max=largo_max + SUBE_HOLGURA_S, claro=claro)
    else:
        el = elegir(tipo, largo_max, grave, claro=claro)
    if el is None:
        return None
    ruta, m = el
    clip = _clip(mp, carpeta, ruta)
    if clip is None:
        return None
    afps = _fps_clip(clip, fps)
    # desde el inicio audible (sin el silencio del archivo) hasta su fin audible, sin pasar de largo_max
    a_s = float(m.get("ini", 0.0))
    b_s = min(float(m.get("fin", m["dur"])) + 0.25, m["dur"])
    ancla = float(m["pico"])
    if al == "fin":                               # riser: termina en su pico (ahí entra el golpe, en la otra pista)
        b_s = min(b_s, ancla + 0.06)
    if largo_max and b_s - a_s > largo_max:
        if al == "fin":
            a_s = max(a_s, b_s - largo_max)
        b_s = min(b_s, a_s + largo_max)
    ini = int(round(cuadro - (ancla - a_s) * fps))
    if ini < 0:                                   # no cabe antes del inicio: se recorta su cabeza
        a_s += -ini / float(fps)
        ini = 0
    if al == "fin" and golpes and _mejora(2497):
        # (21-dic, mejora 2497) la subida entra en un golpe de la canción: el primero tras su inicio, si no le quita
        # más de un tercio (su cabeza es lo más flojo y además entra con fundido)
        tercio = int(round((b_s - a_s) * fps)) // 3
        g = min((int(x) for x in golpes if ini < int(x) <= ini + tercio), default=None)
        if g is not None:
            a_s += (g - ini) / float(fps)
            ini = g
    dur = int(round((b_s - a_s) * fps))
    if ini + dur > fin_tl:
        dur = fin_tl - ini
    if dur < max(3, int(0.15 * fps)):
        return None
    if any(a < ini + dur and ini < b for a, b in ocupado):
        _USOS[ruta] = max(0, _USOS.get(ruta, 1) - 1)
        return None
    if evitar and _mejora(2499):
        # (21-dic, mejora 2499) nada sobre un momento en vivo: antes solo se miraba el cuadro del pico (una subida de
        # 3 s que termina 0,6 s después de un baile en vivo sonaba 2,4 s encima de él)
        fin_cuerpo = min(ini + dur, ini + int(round((ancla - a_s + CUERPO_COLA_S) * fps)))
        if any(a < fin_cuerpo and ini < b for a, b in evitar):
            _USOS[ruta] = max(0, _USOS.get(ruta, 1) - 1)
            return None
    s0 = int(round(a_s * afps))
    s1 = max(s0 + 1, int(round((a_s + dur / float(fps)) * afps)) - 1)
    r = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": s0, "endFrame": s1, "mediaType": 2,
                              "trackIndex": t, "recordFrame": st + ini}]) or []
    if not r:
        return None
    obj = objetivo_db if objetivo_db is not None else OBJ_DB.get(nivel or tipo, -22.0)
    g = obj - float(m["fuerza"])
    g = round(max(GANANCIA_MAX[0], min(GANANCIA_MAX[1], g)), 1)
    for x in r:
        try:
            if not x.SetProperty("AudioVolume", g):
                x.SetProperty("Volume", g)
        except Exception:
            pass
        if fundir:
            try:
                fi = int(0.06 * fps) if tipo in ("golpe", "camara") else int(0.2 * fps)
                fo = 2 if al == "fin" else int(min(0.6, dur / float(fps) / 3.0) * fps)
                x.SetFades({"FadeIn": fi, "FadeOut": fo})
            except Exception:
                pass
    ocupado.append((ini, ini + dur))
    _PUESTOS[(t, st + ini)] = (nivel or tipo, float(m["fuerza"]), ini + int(round((ancla - a_s) * fps)))
    return os.path.basename(ruta)


def _libre(c, puestos_s, fps, sep=SEPARACION_S):
    return all(abs(c - p) >= sep * fps for p in puestos_s)


def _fuera(c, evitar, fps, margen_s=0.5):
    m = int(margen_s * fps)
    return all(not (a - m <= c <= b + m) for a, b in evitar or [])


_COLOR = {}                   # ruta de una canción -> centro de su espectro (Hz) cada 0,5 s


def color_musica(ruta, t_s):
    """(21-dic, mejora 2496) El centro del espectro (Hz) de esa canción alrededor del segundo t_s (±1 s): alto = suena
    clara (platillos, voces, todo lleno), bajo = oscura (piano, graves). None si no se puede leer. Se mide una vez por
    canción y armado (~0,3 s)."""
    import numpy as np
    if ruta not in _COLOR:
        c = None
        try:
            sr = 16000
            x = _leer(ruta, sr)
            if x is not None:
                h = sr // 2
                n = x.size // h
                esp = np.abs(np.fft.rfft(x[:n * h].reshape(n, h) * np.hanning(h), axis=1)) ** 2
                f = np.fft.rfftfreq(h, 1.0 / sr)
                c = (esp * f).sum(1) / (esp.sum(1) + 1e-12)
        except Exception:
            c = None
        _COLOR[ruta] = c
    c = _COLOR[ruta]
    if c is None or not len(c):
        return None
    i = int(t_s * 2)
    tramo = c[max(0, i - 2):i + 2]
    return float(tramo.mean()) if len(tramo) else None


def _claro_para(tl, c, fps):
    """(mejora 2496) Qué color de sonido conviene en el cuadro `c` de la línea: True (claro) si la música que suena ahí
    es oscura, False (oscuro) si es clara, None si no hay música, no se puede medir o la mejora está apagada."""
    if not _mejora(2496):
        return None
    try:
        st = tl.GetStartFrame()
        for k in range(1, tl.GetTrackCount("audio") + 1):
            if "MUSICA" not in (tl.GetTrackName("audio", k) or "").upper():
                continue
            for it in tl.GetItemListInTrack("audio", k) or []:
                if not (it.GetStart() <= st + c < it.GetEnd()):
                    continue
                mpi = it.GetMediaPoolItem()
                ruta = mpi.GetClipProperty("File Path") if mpi else ""
                if not ruta or not os.path.isfile(ruta):
                    continue
                s = it.GetLeftOffset() / _fps_clip(mpi, fps) + (st + c - it.GetStart()) / float(fps)
                hz = color_musica(ruta, s)
                if hz is not None:
                    return hz < COLOR_CLARO_HZ
    except Exception:
        pass
    return None


def disenar(tl, mp, carpeta, fps, duracion_s, transiciones=(), titulo=None, fiesta=None, final=None,
            fotos=(), evitar=(), log=print, golpes=None):
    """La capa de diseño sonoro del video automático. Todo en cuadros desde el inicio de la línea:
      transiciones: [(cuadro del corte, motivo)] (build_trailers.transiciones: «lento», «suave», «luz», «foto»,
                    «capitulo»...); titulo: donde entra el nombre; fiesta: el corte a la fiesta; final: donde empieza
                    el último fundido; fotos: donde entra cada foto de la intro; evitar: tramos con voz original o
                    con un momento en vivo (mejora 2499: tampoco el cuerpo del sonido los pisa, ver poner);
                    golpes (mejora 2497): los golpes de la canción, para que la subida de la fiesta entre en uno.
    Devuelve {tipo: n}."""
    if not hay():
        return {}
    _PUESTOS.clear()                              # lo de la línea anterior ya no cuenta (ajustar)
    t = pista(tl)
    if not t:
        return {}
    sobrio = duracion_s >= LARGO_SOBRIO_S
    ocupado = [(x.GetStart() - tl.GetStartFrame(), x.GetEnd() - tl.GetStartFrame())
               for x in tl.GetItemListInTrack("audio", t) or []]
    hechos, cuenta = [], {}
    evitar = list(evitar or [])

    def uno(tipo, c, **k):
        if c is None or not _fuera(c, evitar, fps):
            return False
        if not _libre(c, hechos, fps):
            return False
        n = poner(tl, mp, carpeta, t, tipo, c, fps, ocupado, evitar=evitar, **k)
        if n:
            hechos.append(c)
            cuenta[k.get("nivel") or tipo] = cuenta.get(k.get("nivel") or tipo, 0) + 1
        return bool(n)

    # 1) los momentos grandes: subida que termina en un golpe en el nombre, en la fiesta y al final
    if titulo is not None:
        uno("golpe", titulo, grave=True)
    if fiesta is not None and fiesta > 5 * fps:
        t2 = pista(tl, PISTA_SUBIDAS) if _fuera(fiesta, evitar, fps) else None
        if t2 and poner(tl, mp, carpeta, t2, "riser", fiesta, fps, [], al="fin", largo_max=3.0, golpes=golpes,
                        evitar=evitar):
            cuenta["riser"] = cuenta.get("riser", 0) + 1
        uno("golpe", fiesta)
    if final is not None:
        uno("golpe", final, nivel="golpe_suave", grave=True)
    # 2) la cámara lenta entra con un golpe grave suave (el «bwaam» de las películas)
    ult = -10 ** 9
    for c, motivo in sorted(transiciones or []):
        if motivo == "lento" and c - ult >= (LENTO_CADA_S * (3 if sobrio else 1)) * fps:
            if uno("golpe", c, nivel="golpe_suave", grave=True):
                ult = c
    # 3) los fundidos: aire suave que pasa con el pico en el centro del fundido (no en los largos)
    if not sobrio:
        ult = -10 ** 9
        for c, motivo in sorted(transiciones or []):
            if motivo in ("suave", "luz", "foto") and c - ult >= WHOOSH_CADA_S * fps:
                # (21-dic, mejora 2496) el aire, del color que no cae donde ya está la música en ese instante
                if uno("whoosh", c, nivel="whoosh_suave", largo_max=2.2, claro=_claro_para(tl, c, fps)):
                    ult = c
    # 4) las fotos de la intro: obturadores de verdad, cada uno distinto
    for c in fotos or []:
        if any(a <= c < b for a, b in ocupado):
            continue
        n = poner(tl, mp, carpeta, t, "camara", c, fps, ocupado, fundir=False)
        if n:
            cuenta["camara"] = cuenta.get("camara", 0) + 1
    if cuenta and log:
        log("Diseño sonoro: %s." % ", ".join("%d %s" % (v, k.replace("_", " ")) for k, v in sorted(cuenta.items())))
    return cuenta


def _banda_alta(ruta, sr=16000):
    """La energía (dB) por cada 20 ms de la banda alta (> 2,5 kHz) de un audio: donde trae whoosh, platillos, aire."""
    import numpy as np
    x = _leer(ruta, sr)
    if x is None:
        return None
    try:                                           # paso alto simple (diferencia), suficiente para comparar tramos
        y = np.diff(x, prepend=x[:1])
        y = np.diff(y, prepend=y[:1])
    except Exception:
        return None
    hop = sr // 50
    n = y.size // hop
    e = (y[:n * hop].reshape(n, hop) ** 2).mean(1)
    return 10 * np.log10(e + 1e-12)


def _nivel(ruta, sr=16000):
    """dB RMS por cada 20 ms de un audio (toda la banda)."""
    import numpy as np
    x = _leer(ruta, sr)
    if x is None:
        return None
    hop = sr // 50
    n = x.size // hop
    return 10 * np.log10((x[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-12)


def _volumen_musica(tl, ruta):
    """El volumen (dB) que lleva en la línea el clip de esa música (0 si no está)."""
    if not ruta:
        return 0.0
    for t in range(1, tl.GetTrackCount("audio") + 1):
        for it in tl.GetItemListInTrack("audio", t) or []:
            try:
                mpi = it.GetMediaPoolItem()
                if mpi and os.path.normcase(mpi.GetClipProperty("File Path") or "") == os.path.normcase(ruta):
                    for k in ("AudioVolume", "Volume"):
                        v = it.GetProperty(k)
                        if v not in (None, ""):
                            return float(v)
                    return 0.0
            except Exception:
                pass
    return 0.0


def ajustar(tl, fps, log=print):
    """(5-dic) DESPUÉS de mezcla.nivelar (la música ya en su volumen): cada sonido de la capa a SOBRE_MUSICA_DB de lo
    que suena la música en su pico (dB RMS ±0,5 s, sumando las pistas MUSICA con su volumen). Devuelve cuántos movió."""
    import numpy as np
    if not _PUESTOS:
        return 0
    st = tl.GetStartFrame()
    musicas, propias = [], []
    for t in range(1, tl.GetTrackCount("audio") + 1):
        n = (tl.GetTrackName("audio", t) or "").upper()
        if "MUSICA" in n:
            musicas.extend(tl.GetItemListInTrack("audio", t) or [])
        elif n in (PISTA.upper(), PISTA_SUBIDAS.upper()):
            propias.extend((t, x) for x in tl.GetItemListInTrack("audio", t) or [])
    niveles = {}

    def musica_en(c):
        tot = 0.0
        for it in musicas:
            if not (it.GetStart() <= st + c < it.GetEnd()):
                continue
            mpi = it.GetMediaPoolItem()
            ruta = mpi.GetClipProperty("File Path") if mpi else ""
            if not ruta:
                continue
            if ruta not in niveles:
                niveles[ruta] = _nivel(ruta)
            niv = niveles[ruta]
            if niv is None:
                continue
            s = it.GetLeftOffset() / _fps_clip(mpi, fps) + (st + c - it.GetStart()) / float(fps)
            i = int(s * 50)
            tramo = niv[max(0, i - 25):i + 25]
            if tramo.size:
                v = 0.0
                for k in ("AudioVolume", "Volume"):
                    try:
                        x = it.GetProperty(k)
                        if x not in (None, ""):
                            v = float(x)
                            break
                    except Exception:
                        pass
                tot += float((10 ** (tramo / 10.0)).mean()) * 10 ** (v / 10.0)
        return 10 * np.log10(tot) if tot > 0 else None

    n = 0
    for t, x in propias:
        dato = _PUESTOS.get((t, x.GetStart()))
        if not dato:
            continue
        nivel, fuerza, pico = dato
        mus = musica_en(pico)
        if mus is None:
            continue
        base = OBJ_DB.get(nivel, -22.0)
        obj = max(base - 3.0, min(base + 7.0, mus + SOBRE_MUSICA_DB.get(nivel, -4.0)))
        g = round(max(GANANCIA_MAX[0], min(GANANCIA_MAX[1], obj - fuerza)), 1)
        try:
            if x.SetProperty("AudioVolume", g) or x.SetProperty("Volume", g):
                n += 1
        except Exception:
            pass
    if n and log:
        log("Diseño sonoro: %d sonidos a su distancia de la música." % n)
    return n


def ya_suena(alta, t_s, margen_db=RIESGO_REF_DB):
    """¿La referencia ya trae un sonido de transición en t_s? (su banda alta en [t-0,4; t+0,2] sube margen_db sobre la
    mediana de los 6 s de alrededor)."""
    import numpy as np
    if alta is None:
        return False
    i = int(t_s * 50)
    a, b = max(0, i - 20), min(alta.size, i + 10)
    if b <= a:
        return False
    alrededor = alta[max(0, i - 150):min(alta.size, i + 150)]
    return float(alta[a:b].max()) - float(np.median(alrededor)) >= margen_db


def reel(tl, mp, carpeta, fps, cortes_suaves, musica_ref=None, evitar=(), log=print):
    """La capa de las plantillas: un whoosh suave en cada fundido (cuadros desde el inicio de la línea) donde la música
    de la referencia no trae ya uno, como mucho uno cada WHOOSH_CADA_S. Devuelve cuántos puso."""
    if not hay() or not cortes_suaves:
        return 0
    alta = _banda_alta(musica_ref) if musica_ref and os.path.isfile(musica_ref) else None
    nivel = _nivel(musica_ref) if alta is not None else None
    vol_m = _volumen_musica(tl, musica_ref)
    t = pista(tl)
    if not t:
        return 0
    ocupado = [(x.GetStart() - tl.GetStartFrame(), x.GetEnd() - tl.GetStartFrame())
               for x in tl.GetItemListInTrack("audio", t) or []]
    n, ya, ult = 0, 0, -10 ** 9
    for c in sorted(cortes_suaves):
        if c - ult < WHOOSH_CADA_S * fps or not _fuera(c, evitar, fps):
            continue
        if ya_suena(alta, c / float(fps)):
            ya += 1
            continue
        obj = None
        if nivel is not None:
            i = int(c / float(fps) * 50)
            tramo = nivel[max(0, i - 50):i + 50]               # la música ±1 s alrededor del corte
            if tramo.size:
                import numpy as np
                obj = 10 * np.log10(float((10 ** (tramo / 10.0)).mean()) + 1e-12) + vol_m - REEL_BAJO_MUSICA_DB
                obj = max(-30.0, min(-12.0, obj))
        if poner(tl, mp, carpeta, t, "whoosh", c, fps, ocupado, nivel="whoosh_suave", largo_max=2.2,
                 objetivo_db=obj, evitar=evitar):
            n += 1
            ult = c
    if log and (n or ya):
        log("  plantilla: %d whoosh suaves en sus fundidos%s." % (n, (" (%d ya los traía la música)" % ya) if ya else ""))
    return n

# -*- coding: utf-8 -*-
"""video_dron.py - (17-dic, mejora 2350; la persona: «si hay tomas con dron, después de armar los videos haz un video de
las tomas con dron de 30 segundos o 1 minuto con las mejores tomas y ponle música»)

El VIDEO DRON: al terminar de armar los videos del evento, si hay tomas de dron buenas, una línea más en el proyecto del
evento («<evento> - VIDEO DRON», horizontal) solo con lo mejor del dron, al golpe de una canción épica del estilo de
música elegido, y su render con los demás («VIDEO DRON <nombre>.mp4» en VIDEO TERMINADO, su .drp para editarlo).

Cómo se arma (lo arma armar_ref.armar como una plantilla automática más; elegir_tomas, con info «solo» = «dron», pide
las tomas a elegir()):
  - cuánto dron bueno hay: lo útil de cada toma según el planificador de los tráilers (Planificador.utiles: sin el
    despegue ni el aterrizaje, sin lo desenfocado, movido o quemado). Con UN_MINUTO_DESDE_S o más, 1 min; con
    MEDIO_MINUTO_DESDE_S o más, 30 s; con menos no sale (se dice por qué).
  - la música: la épica del estilo (musica_propia.catalogo: «04 EPICA…», con lo que la persona agregó o quitó); para
    1 min, si hay una «CORTA» de ~1 min, entera (acaba sola); si no, un trozo que empieza en un compás para que la
    subida caiga hacia el 40 % del video, con fundido de FUNDIDO_S al final. Se hace una vez (DATOS/video_dron).
  - los cortes: al golpe de esa música (automaticas.planos_al_golpe, por frases de 4 compases), algo más largos que los
    de un tráiler (CORTE: lo aéreo luce lento).
  - cada plano: el tramo de dron que más vale para su largo (Planificador.puntaje: belleza, paneo parejo, sin arrancar
    ni parar dentro del plano), cerca de su sitio en la historia del día (los primeros planos, lo primero que se grabó;
    los últimos, lo último), sin repetir un tramo (SEPARA_S entre dos de la misma toma) y alternando tomas.
"""
import json
import math
import os
import subprocess

import rutas

NOMBRE = "VIDEO DRON"
UN_MINUTO_DESDE_S = 90.0         # segundos de dron bueno para el de 1 min (con 60 s justos se repetiría lo mismo)
MEDIO_MINUTO_DESDE_S = 36.0      # ... y para el de 30 s; con menos no sale
FUNDIDO_S = 2.0                  # la canción se apaga al final (la imagen se funde a negro con ella)
ENTRA_S = 0.25                   # la canción cortada a medias entra con este fundido (sin chasquido)
CORTE = ((3.4, 6.0), (2.4, 4.8))  # largo de los planos (s) antes y después de la subida
SUBIDA_EN = 0.4                  # la subida de la canción, hacia esta parte del video
CORTA_HOLGURA_S = 12.0           # una «EPICA CORTA» sirve entera si dura el video ± esto
SEPARA_S = 1.5                   # entre dos tramos de la misma toma, al menos esto
HISTORIA_ANCHO = 0.3             # qué tanto se aparta un plano de su sitio en la historia del día (gaussiana)
MISMA_SEGUIDA = 0.85             # el mismo dron que el plano de antes vale esto
USO_TOMA = 0.92                  # cada vez que ya salió esa toma, esto
ATRAS = 0.7                      # un tramo ANTES de lo ya usado de esa toma (volver atrás en el vuelo), esto
PASO_S = 0.5
VERSION = 1                      # al subirlo se rehace la música y los cortes


def _mejora(n):
    """mejoras.activa(n); True si no se puede saber."""
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def activo():
    return _mejora(2350)


def carpeta():
    """DATOS/video_dron/VIDEO DRON: su música y su info (fuera de plantillas_ref: no es una plantilla de la ventana)."""
    return os.path.join(rutas.DATOS, "video_dron", NOMBRE)


def es_linea(nombre_linea):
    """¿Esa línea (o etiqueta) es la del VIDEO DRON?"""
    return str(nombre_linea or "").split(" - ")[-1].strip().upper().startswith(NOMBRE)


def tomas(items):
    """Las tomas de dron del material que no se descartaron."""
    return [i for i in items or [] if i.get("tipo") == "dron" and not i.get("descartar") and i.get("ruta")]


def util_s(plan, drones):
    """Segundos de dron que se ven bien (Planificador.utiles)."""
    return sum(b - a for v in drones for a, b in plan.utiles(v))


def duracion(util):
    """60, 30 o None según cuánto dron bueno hay."""
    if util >= UN_MINUTO_DESDE_S:
        return 60.0
    if util >= MEDIO_MINUTO_DESDE_S:
        return 30.0
    return None


# ------------------------------------------------------------------------------------------------- la música
def _durar(ruta):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta],
                           capture_output=True, text=True, timeout=60, creationflags=rutas.SIN_VENTANA)
        return float(r.stdout.strip() or 0)
    except Exception:
        return 0.0


def cancion(tipo_evento, dur):
    """(ruta, largo) de la épica del estilo para este video: para 1 min, una «CORTA» de su largo si la hay."""
    import musica_propia
    epicas = list((musica_propia.catalogo(tipo_evento) or {}).get("epica") or [])
    if not epicas:
        try:                                      # el estilo «Plantilla» (sin canciones): la épica de EMOTIVO
            emo = next((n for n in musica_propia.estilos() if "EMOTIVO" in n.upper()), "")
            epicas = [p["ruta"] for p in musica_propia.pistas(emo) if p["papel"] == "epica" and not p["quitada"]]
        except Exception:
            epicas = []
    con_largo = [(r, _durar(r)) for r in sorted(epicas, key=lambda r: os.path.basename(r).upper())]
    con_largo = [(r, l) for r, l in con_largo if l >= min(dur, 20.0)]
    if not con_largo:
        return None, 0.0
    cortas = [(r, l) for r, l in con_largo if "CORTA" in os.path.basename(r).upper() and abs(l - dur) <= CORTA_HOLGURA_S]
    if cortas:
        return cortas[0]
    largas = [(r, l) for r, l in con_largo if l >= dur] or con_largo
    return largas[0]


def _desde(ruta, largo, dur):
    """Segundo de la canción donde empieza el video: la subida hacia SUBIDA_EN del video, en un compás."""
    if largo <= dur + 0.5:
        return 0.0
    try:
        import musica_ia
        r = musica_ia.analizar(ruta, 0.0, None) or {}
    except Exception:
        r = {}
    subida = r.get("subida")
    if not subida:
        return 0.0
    quiero = max(0.0, min(largo - dur, float(subida) - SUBIDA_EN * dur))
    compases = [float(c) for c in r.get("compases") or [] if float(c) <= quiero + 0.01]
    return compases[-1] if compases else quiero


def _hacer_musica(ruta, desde, dur, salida, log=print):
    """musica.m4a de «dur» segundos desde «desde», con fundido al final (y al entrar, si empieza a media canción)."""
    tmp = salida + ".tmp.m4a"
    af = "afade=t=out:st=%.3f:d=%.3f" % (dur - FUNDIDO_S, FUNDIDO_S)
    if desde > 0.05:
        af = "afade=t=in:st=0:d=%.3f,%s" % (ENTRA_S, af)
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "%.3f" % desde, "-i", ruta, "-t", "%.3f" % dur, "-vn",
                        "-af", af, "-c:a", "aac", "-b:a", "256k", tmp],
                       capture_output=True, timeout=600, creationflags=rutas.SIN_VENTANA)
    if r.returncode != 0 or not os.path.isfile(tmp):
        log("Aviso: no se pudo hacer la música del video de dron (%s)." %
            (r.stderr or b"")[-200:].decode("utf-8", "replace"))
        return False
    os.replace(tmp, salida)
    return True


def preparar(tipo_evento, dur, log=print):
    """La info (como la de una plantilla automática) del VIDEO DRON de «dur» s: su música y sus cortes al golpe. Se
    rehace solo si cambia la canción, el largo o VERSION. None si no hay canción épica."""
    import automaticas
    ruta, largo = cancion(tipo_evento, dur)
    if not ruta:
        log("Video de dron: no hay canción épica en el estilo de música; no sale.")
        return None
    c = carpeta()
    os.makedirs(c, exist_ok=True)
    st = os.stat(ruta)
    clave = "%d|%s|%d|%d|%.0f" % (VERSION, os.path.normcase(ruta), st.st_size, int(st.st_mtime), dur)
    musica = os.path.join(c, "musica.m4a")
    try:
        with open(os.path.join(c, "info.json"), encoding="utf-8") as f:
            info = json.load(f)
        if info.get("clave") == clave and os.path.isfile(musica):
            info["carpeta"] = c
            return info
    except (OSError, ValueError):
        pass
    desde = _desde(ruta, largo, dur)
    dur = min(dur, max(10.0, largo - desde))      # una épica más corta que el video: dura lo que ella
    if not _hacer_musica(ruta, desde, dur, musica, log):
        return None
    golpes, compases, subida = automaticas._ritmo(musica, dur)
    try:
        fuerza = automaticas.acentos(musica, golpes) if golpes else []
    except Exception:
        fuerza = []
    planos = automaticas.planos_al_golpe(golpes, compases, subida, dur, CORTE, 0, semilla=sum(map(ord, NOMBRE)),
                                         acentos_=fuerza)
    info = automaticas._info_base(NOMBRE, False, dur, planos, None, clave)
    info.update({"solo": "dron", "clave": clave, "seccion": "dron", "cancion": os.path.basename(ruta),
                 "cancion_desde": round(desde, 2), "musica_hasta_de": os.path.getsize(musica),
                 "ritmo": {"golpes": [round(g, 3) for g in golpes], "compases": [round(x, 3) for x in compases],
                           "subida": subida, "acentos": fuerza}})
    tmp = os.path.join(c, "info.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(c, "info.json"))
    info["carpeta"] = c
    log("Video de dron: «%s» desde %d:%02d, %.0f s, %d planos al golpe." % (
        os.path.splitext(os.path.basename(ruta))[0], int(desde) // 60, int(desde) % 60, dur, len(planos)))
    return info


# ------------------------------------------------------------------------------------------------- las tomas
def _restar(intervalos, quitar):
    out = []
    for a, b in intervalos:
        partes = [(a, b)]
        for qa, qb in quitar:
            nuevas = []
            for x, y in partes:
                if qb <= x or qa >= y:
                    nuevas.append((x, y))
                    continue
                if qa > x:
                    nuevas.append((x, qa))
                if qb < y:
                    nuevas.append((qb, y))
            partes = nuevas
        out += [(x, y) for x, y in partes if y - x > 1e-6]
    return out


def elegir(plan, info, log=print):
    """[(item, ini, dur)] una por plano de info["planos"]: lo mejor del dron para su largo, cerca de su sitio en la
    historia del día, sin repetir un tramo y alternando tomas. RuntimeError si un plano se queda sin tramo."""
    drones = sorted([v for v in getattr(plan, "vids", []) if v.get("tipo") == "dron"],
                    key=lambda v: (v.get("hora") or "", v.get("ruta") or ""))
    utiles = {v["ruta"]: plan.utiles(v) for v in drones}
    total = sum(b - a for v in drones for a, b in utiles[v["ruta"]])
    if total <= 0:
        raise RuntimeError("no hay tomas de dron que se vean bien")
    # dónde cae cada segundo útil en la historia (0 = lo primero que voló el dron, 1 = lo último)
    antes, inicio = 0.0, {}
    for v in drones:
        inicio[v["ruta"]] = []
        for a, b in utiles[v["ruta"]]:
            inicio[v["ruta"]].append((a, b, antes))
            antes += b - a

    def posicion(v, x):
        for a, b, ac in inicio[v["ruta"]]:
            if a - 1e-6 <= x <= b + 1e-6:
                return (ac + x - a) / total
        return 0.5

    planos = list(info.get("planos") or [])
    largo_total = sum(float(p["dur"]) for p in planos) or 1.0
    usados = {v["ruta"]: [] for v in drones}
    elegidas, t0, previo = [], 0.0, None
    for p in planos:
        l = float(p["dur"])
        sitio = (t0 + l / 2.0) / largo_total
        mejor = None
        for v in drones:
            ya = usados[v["ruta"]]
            libres = _restar(utiles[v["ruta"]], [(a - SEPARA_S, b + SEPARA_S) for a, b in ya])
            hasta_ya = max([b for _a, b in ya] or [0.0])
            for a, b in libres:
                x = a
                while x + l <= b + 1e-6:
                    sc = plan.puntaje(v, x, l) * math.exp(-((posicion(v, x + l / 2.0) - sitio) / HISTORIA_ANCHO) ** 2)
                    sc *= USO_TOMA ** len(ya)
                    if v is previo:
                        sc *= MISMA_SEGUIDA
                    if ya and x < hasta_ya:
                        sc *= ATRAS
                    if mejor is None or sc > mejor[0]:
                        mejor = (sc, v, x)
                    x += PASO_S
        if mejor is None:
            raise RuntimeError("el dron no alcanza para %d planos (se quedó sin tramo en el %d)" % (
                len(planos), len(elegidas) + 1))
        _sc, v, x = mejor
        usados[v["ruta"]].append((x, x + l))
        elegidas.append((v, x, l))
        previo = v
        t0 += l
    log("  video de dron: %d planos de %d toma%s de dron (%.0f s buenos de %.0f s grabados)." % (
        len(elegidas), len({e[0]["ruta"] for e in elegidas}), "" if len(drones) == 1 else "s", total,
        sum(float(v.get("dur") or 0) for v in drones)))
    return elegidas

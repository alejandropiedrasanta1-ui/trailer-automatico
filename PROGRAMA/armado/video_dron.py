# -*- coding: utf-8 -*-
"""video_dron.py - (17-dic, mejora 2350; la persona: «si hay tomas con dron, después de armar los videos haz un video de
las tomas con dron de 30 segundos o 1 minuto con las mejores tomas y ponle música»; y después, viendo la prueba: «el
video de dron debe ser de 15 a 30 segundos y no tomas cortadas de la misma toma, se ve mal»)

El VIDEO DRON: al terminar de armar los videos del evento, si hay tomas de dron buenas, una línea más en el proyecto del
evento («<evento> - VIDEO DRON», horizontal) solo con lo mejor del dron, sobre una canción épica del estilo de música
elegido, y su render con los demás («VIDEO DRON <nombre>.mp4» en VIDEO TERMINADO, su .drp para editarlo).

Cómo se arma (lo arma armar_ref.armar como una plantilla automática más; elegir_tomas, con info «solo» = «dron», pide
las tomas a elegir()):
  - CADA TOMA DE DRON SALE UNA SOLA VEZ Y SEGUIDA: un plano de su mejor tramo continuo que se ve bien (Planificador.utiles:
    sin despegue ni aterrizaje, sin lo desenfocado, movido o quemado; Planificador.puntaje: belleza, paneo parejo), de
    PLANO_MIN_S a PLANO_MAX_S. Nunca dos trozos de la misma toma (se ve mal). Las tomas, en el orden del día.
  - dura lo que sumen esos planos, entre DUR_MIN_S y DUR_MAX_S (con más tomas buenas de las que caben, las mejores; con
    menos de DUR_MIN_S de dron seguido que se vea bien, no sale y se dice por qué).
  - la música: la épica del estilo (musica_propia.catalogo: «04 EPICA…», con lo que la persona agregó o quitó), un trozo
    que empieza en un compás para que la subida caiga hacia el 40 % del video, con fundido de FUNDIDO_S al final (la
    imagen se funde a negro con ella). Se hace una vez por canción y largo (DATOS/video_dron).
  - el paso de una toma a otra: en un compás de esa música (si no, en un golpe), con un fundido corto (FUNDE_S).
"""
import json
import os
import subprocess

import rutas

NOMBRE = "VIDEO DRON"
DUR_MIN_S, DUR_MAX_S = 15.0, 30.0     # (la persona: «de 15 a 30 segundos»)
PLANO_MIN_S = 5.0                # una toma entra si tiene al menos esto SEGUIDO que se ve bien
PLANO_MAX_S = 12.0               # y sale como mucho esto (un plano seguido, sin cortes dentro)
FUNDE_S = 0.6                    # de una toma a la siguiente, un fundido corto
CORTE_HOLGURA_S = 1.6            # el paso de toma se corre como mucho esto para caer en un compás (o en un golpe)
FUNDIDO_S = 2.0                  # la canción se apaga al final (la imagen se funde a negro con ella)
ENTRA_S = 0.25                   # la canción cortada a medias entra con este fundido (sin chasquido)
SUBIDA_EN = 0.4                  # la subida de la canción, hacia esta parte del video
CORTA_HOLGURA_S = 6.0            # una «EPICA CORTA» sirve entera si dura el video ± esto
PASO_S = 0.5
VERSION = 2                      # al subirlo se rehace la música (2: de 15 a 30 s, una toma = un plano)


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
    """Segundos de dron que se ven bien (Planificador.utiles), para el registro."""
    return sum(b - a for v in drones for a, b in plan.utiles(v))


# ------------------------------------------------------------------------------------------------- las tomas
def mejor_tramo(plan, v, largo):
    """(puntaje, segundo) del mejor tramo SEGUIDO de «largo» s de la toma que se ve bien, o (None, None)."""
    mejor = (None, None)
    for a, b in plan.utiles(v):
        x = a
        while x + largo <= b + 1e-6:
            sc = plan.puntaje(v, x, largo)
            if mejor[0] is None or sc > mejor[0]:
                mejor = (sc, x)
            x += PASO_S
    return mejor


def repartir(plan, drones, log=print):
    """(dur, [(toma, largo, seguido)]) en el orden del día: cada toma una vez, con su tramo seguido más largo (hasta
    PLANO_MAX_S); las mejores si no caben todas en DUR_MAX_S. (None, motivo) si no llega a DUR_MIN_S."""
    cands = []
    for v in drones:
        seguido = max([b - a for a, b in plan.utiles(v)] or [0.0])
        if seguido < PLANO_MIN_S:
            continue
        largo = min(seguido, PLANO_MAX_S)
        sc, _x = mejor_tramo(plan, v, largo)
        if sc is not None:
            cands.append([sc, v, largo, seguido])
    cands.sort(key=lambda c: -c[0])
    cands = cands[:int(DUR_MAX_S // PLANO_MIN_S)]
    while cands:
        total = sum(c[2] for c in cands)
        if total <= DUR_MAX_S + 1e-6:
            break
        k = DUR_MAX_S / total                       # no caben: todas un poco más cortas...
        if min(c[2] for c in cands) * k >= PLANO_MIN_S or len(cands) == 1:
            for c in cands:
                c[2] *= k
            break
        cands.pop()                                 # ...y si alguna queda corta, fuera la que menos vale
    total = sum(c[2] for c in cands)
    for c in cands:                                 # (una sola toma, o pocas) se alargan con lo que tienen seguido
        if total >= DUR_MIN_S:                      # hasta llegar a DUR_MIN_S
            break
        mas = min(c[3] - c[2], DUR_MIN_S - total)
        c[2] += mas
        total += mas
    if total < DUR_MIN_S - 1e-6:
        return None, ("de %d toma%s de dron solo %.0f s se ven bien seguidos (tramos de %.0f s o más; hacen falta %.0f)"
                      % (len(drones), "" if len(drones) == 1 else "s", total, PLANO_MIN_S, DUR_MIN_S))
    cands.sort(key=lambda c: (c[1].get("hora") or "", c[1].get("ruta") or ""))
    return float(int(min(total, DUR_MAX_S) + 1e-6)), [(c[1], c[2], c[3]) for c in cands]   # en segundos enteros, hacia abajo


def cortes(info, reparto, log=print):
    """Los planos de info (uno por toma, en su orden) con el paso de una toma a otra en un compás de la música (o un
    golpe) cerca de donde le toca por su largo; cada plano entre PLANO_MIN_S y lo que esa toma tiene seguido. Deja
    info["planos"] e info["dron_tomas"] (la ruta de la toma de cada plano)."""
    dur = float(info["dur"])
    reparto = list(reparto)
    while len(reparto) > 1 and len(reparto) * (PLANO_MIN_S - 0.5) > dur:   # la canción quedó más corta: menos tomas
        reparto.remove(min(reparto, key=lambda r: r[1]))
    largos = [l for _v, l, _s in reparto]
    total = sum(largos) or 1.0
    ritmo = info.get("ritmo") or {}
    compases = sorted(float(c) for c in ritmo.get("compases") or [])
    golpes = sorted(float(g) for g in ritmo.get("golpes") or [])
    marcas, acum, previo = [0.0], 0.0, 0.0
    for k in range(len(reparto) - 1):
        acum += largos[k]
        quiero = dur * acum / total
        _v, _l, seguido = reparto[k]
        lo = max(previo + PLANO_MIN_S - 0.5, dur - sum(x[2] for x in reparto[k + 1:]))   # lo que queda cabe
        hi = min(previo + seguido, dur - (len(reparto) - k - 1) * (PLANO_MIN_S - 0.5))
        elegido = None
        for lista in (compases, golpes):
            buenos = [c for c in lista if lo <= c <= hi and abs(c - quiero) <= CORTE_HOLGURA_S]
            if buenos:
                elegido = min(buenos, key=lambda c: abs(c - quiero))
                break
        if elegido is None:
            elegido = max(lo, min(hi, quiero))
        marcas.append(round(elegido, 3))
        previo = elegido
    marcas.append(dur)
    planos = []
    for k in range(len(reparto)):
        a, b = marcas[k], marcas[k + 1]
        p = {"ini": a, "fin": b, "dur": round(b - a, 3), "entra": "inicio" if k == 0 else "fundido"}
        if k:
            p["trans"] = FUNDE_S
        planos.append(p)
    info["planos"] = planos
    info["dron_tomas"] = [v["ruta"] for v, _l, _s in reparto]
    log("  video de dron: %d toma%s, una vez cada una y seguida: %s." % (
        len(planos), "" if len(planos) == 1 else "s", ", ".join("%.1f s" % p["dur"] for p in planos)))
    return planos


def elegir(plan, info, log=print):
    """[(item, ini, dur)] una por plano de info["planos"]: de SU toma (info["dron_tomas"]), su mejor tramo seguido de
    ese largo. RuntimeError si una toma ya no tiene un tramo así."""
    por_ruta = {v["ruta"]: v for v in getattr(plan, "vids", []) if v.get("tipo") == "dron"}
    elegidas = []
    for p, ruta in zip(info.get("planos") or [], info.get("dron_tomas") or []):
        v = por_ruta.get(ruta)
        l = float(p["dur"])
        _sc, x = mejor_tramo(plan, v, l) if v is not None else (None, None)
        if x is None:
            raise RuntimeError("la toma de dron «%s» ya no tiene %.1f s seguidos que se vean bien" % (
                os.path.basename(ruta or ""), l))
        elegidas.append((v, x, l))
    if len(elegidas) != len(info.get("planos") or []):
        raise RuntimeError("faltan tomas para los planos del video de dron")
    log("  video de dron: %s." % " · ".join("%s %.1f-%.1f s" % (
        (v.get("nombre_original") or os.path.basename(v["ruta"]))[:24], x, x + l) for v, x, l in elegidas))
    return elegidas


# ------------------------------------------------------------------------------------------------- la música
def _durar(ruta):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta],
                           capture_output=True, text=True, timeout=60, creationflags=rutas.SIN_VENTANA)
        return float(r.stdout.strip() or 0)
    except Exception:
        return 0.0


def cancion(tipo_evento, dur):
    """(ruta, largo) de la épica del estilo para este video: una «CORTA» de su largo si la hay; si no, la primera que
    alcance."""
    import musica_propia
    epicas = list((musica_propia.catalogo(tipo_evento) or {}).get("epica") or [])
    if not epicas:
        try:                                      # el estilo «Plantilla» (sin canciones): la épica de EMOTIVO
            emo = next((n for n in musica_propia.estilos() if "EMOTIVO" in n.upper()), "")
            epicas = [p["ruta"] for p in musica_propia.pistas(emo) if p["papel"] == "epica" and not p["quitada"]]
        except Exception:
            epicas = []
    con_largo = [(r, _durar(r)) for r in sorted(epicas, key=lambda r: os.path.basename(r).upper())]
    con_largo = [(r, l) for r, l in con_largo if l >= min(dur, 10.0)]
    if not con_largo:
        return None, 0.0
    cortas = [(r, l) for r, l in con_largo if "CORTA" in os.path.basename(r).upper() and abs(l - dur) <= CORTA_HOLGURA_S]
    if cortas:
        return cortas[0]
    largas = [(r, l) for r, l in con_largo if l >= dur and "CORTA" not in os.path.basename(r).upper()] or \
        [(r, l) for r, l in con_largo if l >= dur] or con_largo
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
    """La info (como la de una plantilla automática, sin planos: los pone cortes()) del VIDEO DRON de «dur» s: su música
    y su ritmo. Se rehace solo si cambia la canción, el largo o VERSION. None si no hay canción épica."""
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
    dur = min(dur, max(DUR_MIN_S, largo - desde))     # una épica más corta que el video: dura lo que ella
    if not _hacer_musica(ruta, desde, dur, musica, log):
        return None
    golpes, compases, subida = automaticas._ritmo(musica, dur)
    info = automaticas._info_base(NOMBRE, False, dur, [], None, clave)
    info.update({"solo": "dron", "clave": clave, "seccion": "dron", "cancion": os.path.basename(ruta),
                 "cancion_desde": round(desde, 2), "musica_hasta_de": os.path.getsize(musica),
                 "ritmo": {"golpes": [round(g, 3) for g in golpes], "compases": [round(x, 3) for x in compases],
                           "subida": subida}})
    tmp = os.path.join(c, "info.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(c, "info.json"))
    info["carpeta"] = c
    log("Video de dron: «%s» desde %d:%02d, %.0f s." % (
        os.path.splitext(os.path.basename(ruta))[0], int(desde) // 60, int(desde) % 60, dur))
    return info

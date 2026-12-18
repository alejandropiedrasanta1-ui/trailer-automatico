# -*- coding: utf-8 -*-
"""video_dron.py - (17-dic, mejora 2350; la persona: «si hay tomas con dron, después de armar los videos haz un video de
las tomas con dron de 30 segundos o 1 minuto con las mejores tomas y ponle música»; viendo la 1.ª prueba: «debe ser de
15 a 30 segundos y no tomas cortadas de la misma toma, se ve mal»; viendo la 2.ª: «que haya más tomas bonitas y que siga
el ritmo de la música», «no tomas quietas: agrégale una animación de zoom in, etc.» y «el video de dron es solo si hay
videos con dron; si no, no se hace»)

El VIDEO DRON: al terminar de armar los videos del evento, si hay tomas de dron (y siguen en su carpeta), una línea más
en el proyecto del evento («<evento> - VIDEO DRON», horizontal) solo con lo mejor del dron, sobre una canción épica del
estilo de música elegido, y su render con los demás («VIDEO DRON <nombre>.mp4» en VIDEO TERMINADO, su .drp).

Cómo se arma (lo arma armar_ref.armar como una plantilla automática más; elegir_tomas, con info «solo» = «dron», pide
las tomas a elegir(); cada plano lleva su zoom animado: movimiento(), que armar_ref pone con aplicar_movimiento):
  - MOMENTOS DISTINTOS, los más bonitos (repartir): ventanas de ~PLANO_S que se ven bien (Planificador.utiles: sin
    despegue ni aterrizaje ni lo desenfocado, movido o quemado; Planificador.puntaje: belleza, paneo parejo), mejor si el
    dron se mueve (lo quieto vale QUIETA_VALE). De una misma toma, solo momentos a MISMA_SEPARA_S o más uno de otro, y
    ninguno que se vea igual a otro ya elegido (huella de la imagen: PARECIDO_BITS): nunca un salto dentro de la toma ni
    volver atrás en el vuelo; cada vez que ya salió una toma, su momento vale USO_TOMA menos.
    En el orden del día. Dura lo que sumen, de DUR_MIN_S a DUR_MAX_S (con menos dron bueno, no sale y se dice por qué).
  - AL RITMO (cortes): cada cambio de plano cae en un compás de la canción (si no, en un golpe); de una toma a otra corte
    seco en el compás; entre dos momentos de la misma toma un fundido corto (FUNDE_MISMA_S), no un salto.
  - NINGUNO QUIETO (movimiento): acercarse, alejarse o acercarse corriéndose de lado, alternados (el primero se acerca, el
    último se aleja mientras se funde a negro); más zoom en lo quieto (ZOOM_QUIETA) que en lo que ya se mueve (ZOOM_MUEVE).
  - la música: la épica del estilo (musica_propia.catalogo), un trozo que empieza en un compás para que la subida caiga
    hacia el 40 % del video, con fundido de FUNDIDO_S al final (la imagen se funde a negro con ella).
"""
import json
import math
import os
import subprocess

import rutas

NOMBRE = "VIDEO DRON"
DUR_MIN_S, DUR_MAX_S = 15.0, 30.0     # (la persona: «de 15 a 30 segundos»)
PLANO_S = 4.5                    # cada momento, ~2 compases (el corte se corre al compás)
PLANO_MIN_S = 3.0                # un plano nunca menos que esto
PLANO_MAX_S = 12.0               # con poco dron, un momento se alarga hasta esto
MAX_PLANOS = 7
# (18-dic, mejora 2371; la persona: «sigue puliendo la plantilla de dron»; MEDIDO en el XV 13-dic: para llenar 30 s
# entraban el dron flotando quieto —movimiento 0,01, valía 0,22— y otro casi quieto —0,29— junto a momentos de 0,58; el
# juez: «muchos planos estáticos») pasado DUR_MIN_S, un momento que vale menos de VALE_MIN_PARTE del mejor ya no entra:
# el video dura menos (de 15 a 30 s) y solo con lo bonito
VALE_MIN_PARTE = 0.5
MISMA_SEPARA_S = 10.0            # dos momentos de la misma toma, al menos esto uno de otro en la toma (otra vista)
FUNDE_MISMA_S = 0.5              # entre dos momentos de la misma toma, un fundido corto (de toma a toma, corte seco)
USO_TOMA = 0.9                   # cada vez que ya salió esa toma, su momento vale esto
PARECIDO_BITS = 12               # (VISTO 17-dic: dos veces el mismo pasillo) dos momentos cuya imagen (huella de 64 bits,
#                                  la «vista») difiere en esto o menos se ven iguales: solo entra uno (como PARECIDAS)
QUIETA = 0.35                    # px por cuadro (plantilla_ref.MOV_QUIETA): menos es el dron flotando quieto
MUEVE_PLENO = 1.0                # desde esto se mueve del todo
RAPIDO = (2.6, 5.0)              # más rápido que esto (un barrido) vale menos, hasta RAPIDO_VALE
RAPIDO_VALE = 0.8
QUIETA_VALE = 0.45               # (VISTO 17-dic: «no tomas quietas») un momento quieto vale esto; moviéndose, hasta 1
ZOOM_QUIETA = 0.12               # lo que se acerca (o aleja) un plano quieto en todo el plano
ZOOM_MUEVE = 0.06                # ... y uno que ya se mueve
DERIVA = 0.025                   # al correrse de lado, esto del ancho a cada lado del centro
CORTE_HOLGURA_S = 1.3            # el cambio de plano se corre como mucho esto para caer en un compás (o en un golpe)
FUNDIDO_S = 2.0                  # la canción se apaga al final (la imagen se funde a negro con ella)
ENTRA_S = 0.25                   # la canción cortada a medias entra con este fundido (sin chasquido)
SUBIDA_EN = 0.4                  # la subida de la canción, hacia esta parte del video
CORTA_HOLGURA_S = 6.0            # una «EPICA CORTA» sirve entera si dura el video ± esto
PASO_S = 0.5
VERSION = 3                      # al subirlo se rehace la música (3: momentos al compás con zoom)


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
def _mov(v, x, largo, paso=0.5):
    """Cuánto se mueve la imagen (px por cuadro, la «vista» de cada medio segundo) en ese tramo, o None. La media de
    lo que se mueve cada medio segundo (no del vector: en una curva o un giro se anularía)."""
    pan = (v.get("vista") or {}).get("pan") or []
    t = [math.hypot(q[0], q[1]) for q in pan[int(x / paso):int(math.ceil((x + largo) / paso))] if q and len(q) >= 2]
    return sum(t) / len(t) if t else None


def _vale_mov(m):
    if m is None or m < QUIETA:
        return QUIETA_VALE
    if m > RAPIDO[0]:
        return 1.0 - (1.0 - RAPIDO_VALE) * min(1.0, (m - RAPIDO[0]) / (RAPIDO[1] - RAPIDO[0]))
    return QUIETA_VALE + (1.0 - QUIETA_VALE) * min(1.0, (m - QUIETA) / (MUEVE_PLENO - QUIETA))


def _choca(elegidos, ruta, x, largo, separa=MISMA_SEPARA_S):
    return any(e["ruta"] == ruta and x < e["ini"] + e["largo"] + separa and e["ini"] < x + largo + separa
               for e in elegidos)


def _huellas(v, x, largo, paso=0.5):
    """Las huellas de la imagen (64 bits) al principio, a la mitad y al final del tramo (las que se midieron)."""
    hs = (v.get("vista") or {}).get("hash") or []
    if not hs:
        return []
    out = []
    for t in (x + 0.25, x + largo / 2.0, x + largo - 0.25):
        try:
            out.append(int(hs[min(len(hs) - 1, max(0, int(t / paso)))], 16))
        except (TypeError, ValueError):
            pass
    return out


def _se_parece(huellas, elegidos):
    return any((a ^ b).bit_count() <= PARECIDO_BITS for e in elegidos for a in e["_h"] for b in huellas)


def repartir(plan, drones, log=print):
    """(dur, [pieza]) en el orden del día: los momentos más bonitos y distintos de las tomas de dron (ver el inicio).
    pieza = {ruta, ini, largo, lo, hi (el tramo bueno donde está), mov, vale}. (None, motivo) si no llega a DUR_MIN_S."""
    cands = []
    for v in drones:
        for a, b in plan.utiles(v):
            if b - a < PLANO_MIN_S:
                continue
            largo = min(PLANO_S, b - a)
            x = a
            while x + largo <= b + 1e-6:
                sc = plan.puntaje(v, x, largo)
                if sc is not None:
                    m = _mov(v, x, largo)
                    # (VISTO 17-dic) el puntaje de los tráilers castiga la cámara que se mueve (Planificador: «arranca»,
                    # «cámara quieta»): aquí pesa la mitad (raíz) y manda el movimiento del dron
                    cands.append((math.sqrt(max(0.0, float(sc))) * _vale_mov(m), v, x, largo, a, b, m))
                x += PASO_S
    cands.sort(key=lambda c: -c[0])
    elegidos, usos = [], {}
    tope_vale = None                                    # (mejora 2371) lo que vale el mejor momento
    while len(elegidos) < MAX_PLANOS and sum(e["largo"] for e in elegidos) < DUR_MAX_S - 1e-6:
        mejor = None
        for c in cands:
            if mejor is not None and c[0] <= mejor[0]:
                break                                   # ordenados: ninguno de los que siguen vale más
            sc, v, x, largo, a, b, m = c
            if _choca(elegidos, v["ruta"], x, largo):
                continue
            h = _huellas(v, x, largo)
            if _se_parece(h, elegidos):
                continue
            val = sc * USO_TOMA ** usos.get(v["ruta"], 0)
            if mejor is None or val > mejor[0]:
                mejor = (val, c)
        if mejor is None:
            break
        if tope_vale is None:
            tope_vale = mejor[0]
        elif (_mejora(2371) and sum(e["largo"] for e in elegidos) >= DUR_MIN_S - 1e-6
              and mejor[0] < VALE_MIN_PARTE * tope_vale):
            log("Video de dron: %d momentos bonitos; los que quedan valen menos de la mitad (quietos o feos): no entran."
                % len(elegidos))
            break
        sc, v, x, largo, a, b, m = mejor[1]
        elegidos.append({"ruta": v["ruta"], "ini": round(x, 2), "largo": largo, "lo": round(a, 2), "hi": round(b, 2),
                         "mov": None if m is None else round(m, 2), "vale": round(mejor[0], 3),
                         "hora": v.get("hora") or "", "_h": _huellas(v, x, largo)})
        usos[v["ruta"]] = usos.get(v["ruta"], 0) + 1
    total = sum(e["largo"] for e in elegidos)
    for e in sorted(elegidos, key=lambda e: -e["vale"]):    # poco dron: los momentos se alargan en su tramo bueno
        if total >= DUR_MIN_S:
            break
        otros = [o for o in elegidos if o is not e]
        while total < DUR_MIN_S and e["largo"] < PLANO_MAX_S:
            if e["ini"] + e["largo"] + PASO_S <= e["hi"] and not _choca(otros, e["ruta"], e["ini"], e["largo"] + PASO_S):
                e["largo"] += PASO_S
            elif e["ini"] - PASO_S >= e["lo"] and not _choca(otros, e["ruta"], e["ini"] - PASO_S, e["largo"] + PASO_S):
                e["ini"] -= PASO_S
                e["largo"] += PASO_S
            else:
                break
            total += PASO_S
    if total < DUR_MIN_S - 1e-6:
        return None, ("de %d toma%s de dron solo %.0f s se ven bien (hacen falta %.0f)"
                      % (len(drones), "" if len(drones) == 1 else "s", total, DUR_MIN_S))
    elegidos.sort(key=lambda e: (e["hora"], e["ruta"], e["ini"]))
    for e in elegidos:
        e.pop("_h", None)                                  # (no va al info.json)
    return float(int(min(total, DUR_MAX_S) + 1e-6)), elegidos


def cortes(info, reparto, log=print):
    """Los planos de info, uno por momento y en su orden, con cada cambio en un compás de la música (o un golpe) cerca
    de donde le toca por su largo. Deja info["planos"] e info["dron_tomas"] (la pieza de cada plano)."""
    dur = float(info["dur"])
    reparto = [dict(p) for p in reparto]
    while len(reparto) > 1 and len(reparto) * PLANO_MIN_S > dur:   # la canción quedó más corta: fuera lo que menos vale
        reparto.remove(min(reparto, key=lambda p: p["vale"]))
    largos = [p["largo"] for p in reparto]
    total = sum(largos) or 1.0
    ritmo = info.get("ritmo") or {}
    compases = sorted(float(c) for c in ritmo.get("compases") or [])
    golpes = sorted(float(g) for g in ritmo.get("golpes") or [])
    marcas, acum, previo = [0.0], 0.0, 0.0
    for k in range(len(reparto) - 1):
        acum += largos[k]
        quiero = dur * acum / total
        cabe = min(PLANO_MAX_S, reparto[k]["hi"] - reparto[k]["lo"])
        resto = reparto[k + 1:]
        lo = max(previo + PLANO_MIN_S, dur - sum(min(PLANO_MAX_S, p["hi"] - p["lo"]) for p in resto))
        hi = min(previo + cabe, dur - len(resto) * PLANO_MIN_S)
        elegido = None
        for lista in (compases, golpes):
            buenos = [c for c in lista if lo <= c <= hi and abs(c - quiero) <= CORTE_HOLGURA_S]
            if buenos:
                elegido = min(buenos, key=lambda c: abs(c - quiero))
                break
        if elegido is None:
            elegido = max(lo, min(hi, quiero)) if lo <= hi else quiero
        marcas.append(round(elegido, 3))
        previo = elegido
    marcas.append(dur)
    planos = []
    for k in range(len(reparto)):
        a, b = marcas[k], marcas[k + 1]
        p = {"ini": a, "fin": b, "dur": round(b - a, 3), "entra": "inicio" if k == 0 else "corte"}
        if k and reparto[k]["ruta"] == reparto[k - 1]["ruta"]:
            p["entra"], p["trans"] = "fundido", FUNDE_MISMA_S
        planos.append(p)
    info["planos"] = planos
    info["dron_tomas"] = reparto
    log("  video de dron: %d momentos al compás (%s), de %d toma%s." % (
        len(planos), ", ".join("%.1f" % p["dur"] for p in planos), len({p["ruta"] for p in reparto}),
        "" if len({p["ruta"] for p in reparto}) == 1 else "s"))
    return planos


def elegir(plan, info, log=print):
    """[(item, ini, dur)] una por plano de info["planos"]: el momento de su pieza (info["dron_tomas"]), dentro de su tramo
    bueno. RuntimeError si una toma ya no está."""
    por_ruta = {v["ruta"]: v for v in getattr(plan, "vids", []) if v.get("tipo") == "dron"}
    elegidas = []
    for p, pz in zip(info.get("planos") or [], info.get("dron_tomas") or []):
        v = por_ruta.get(pz.get("ruta"))
        if v is None:
            raise RuntimeError("la toma de dron «%s» ya no está en el material" % os.path.basename(pz.get("ruta") or ""))
        l = float(p["dur"])
        x = float(pz["ini"])
        if x + l > float(pz["hi"]):                     # el corte al compás lo alargó: se empieza antes en su tramo
            x = max(float(pz["lo"]), float(pz["hi"]) - l)
        elegidas.append((v, x, l))
    if len(elegidas) != len(info.get("planos") or []):
        raise RuntimeError("faltan tomas para los planos del video de dron")
    log("  video de dron: %s." % " · ".join("%s %.1f-%.1f s" % (
        (v.get("nombre_original") or os.path.basename(v["ruta"]))[-10:-6], x, x + l) for v, x, l in elegidas))
    return elegidas


def movimiento(info, k, dur_s=None):
    """El zoom animado del plano k ({"size", "x", "y"}: inicio y fin del Transform de Fusion, como
    armar_ref.plan_movimiento) para armar_ref.aplicar_movimiento, o None. Ningún plano queda quieto."""
    piezas = info.get("dron_tomas") or []
    if k >= len(piezas):
        return None
    n = len(piezas)
    m = piezas[k].get("mov")
    z = ZOOM_QUIETA if m is None or m < QUIETA else ZOOM_MUEVE
    if n > 1 and k == n - 1:
        tipo = "aleja"                                  # el final se aleja mientras se funde a negro
    elif k == 0:
        tipo = "acerca"
    else:
        tipo = ("acerca", "aleja", "deriva")[k % 3]
    if tipo == "acerca":
        return {"size": (1.0, 1.0 + z), "x": (0.5, 0.5), "y": (0.5, 0.5), "tipo": tipo}
    if tipo == "aleja":
        return {"size": (1.0 + z, 1.0), "x": (0.5, 0.5), "y": (0.5, 0.5), "tipo": tipo}
    s0 = 1.0 + max(z, 2.6 * DERIVA)                     # acercado lo bastante para correrse sin bordes
    d = DERIVA if (k // 3) % 2 == 0 else -DERIVA
    return {"size": (s0, s0 + z / 2.0), "x": (0.5 + d, 0.5 - d), "y": (0.5, 0.5), "tipo": tipo}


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
    # (17-dic, auditoría) desde DUR_MIN_S (antes 10 s): con una épica de 10-15 s el video duraba 15 y la música se acababa
    # antes, sin su fundido final
    con_largo = [(r, l) for r, l in con_largo if l >= min(dur, DUR_MIN_S)]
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

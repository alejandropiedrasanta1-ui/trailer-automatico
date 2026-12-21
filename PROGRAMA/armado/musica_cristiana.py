# -*- coding: utf-8 -*-
"""
musica_cristiana.py - (21-dic, mejora 2502; la persona: «sigue puliendo la música cristiana: sonará en todas las
plantillas horizontales manteniendo el armado, solo se reemplaza la música») Con «Música cristiana» encendida, una
plantilla HORIZONTAL de referencia (fábrica o de la persona, «Con plantilla») ya no suena con su canción: se arma IGUAL
(los mismos planos, cortes y largo) y debajo va una pista hecha a su medida con las canciones del estilo cristiano:

  - por su ESTRUCTURA (plantilla_ref.estructura): maquillaje e iglesia con la épica / romántica y, desde el CORTE donde
    empieza la fiesta que llega al final, la canción de FIESTA entrando de golpe en ese corte (cruce corto). Sin
    estructura, la fiesta entra en un corte hacia el último tercio (plantillas de 90 s o más).
  - cada canción arranca donde sus golpes caen en más cortes de la plantilla (se prueba cada centésima en un compás
    alrededor de su primer golpe fuerte): el armado no cambia, la música se acomoda a él.
  - si una canción no llega, sigue otra del mismo papel (o vecino), cruzada en un corte; la última se apaga al final.
  - cada tramo, a la sonoridad (LUFS) de la canción original de la plantilla en ese tramo: la mezcla queda igual.
  - entre plantillas del mismo evento se reparten las canciones (musica_propia.usos_evento).

Las automáticas (Horizontal 1 y 2, AUTOMATICO 1-3) ya se hacen con las canciones cristianas (automaticas.preparar) y
las del programa (1 min, película, largas) con musica_propia: aquí no se tocan. El archivo queda en
DATOS/analisis/musica_cristiana/<firma>.m4a (se reusa mientras no cambien la plantilla ni las canciones).
"""
import hashlib
import os
import subprocess

import rutas

VERSION = 3                      # al subirlo se rehacen las pistas
CARPETA = os.path.join(rutas.ANALISIS, "musica_cristiana")
CRUCE_S = 1.5                    # la que sale se apaga en esto, hasta el corte
PRE_S = 0.5                      # la que entra sube en esto, antes del corte
ENTRA_S = 0.25                   # fundido al entrar una canción a media canción
FUNDIDO_S = 2.0                  # al final del video
FIESTA_MIN_S = 12.0              # la fiesta del final, al menos esto (si no, todo con la misma canción)
SUAVE_MIN_S = 15.0               # lo de antes de la fiesta, al menos esto (si no, todo es fiesta)
SIN_ESTRUCTURA = (0.62, 0.75)    # sin estructura: la fiesta entra en un corte entre esta parte del video
SIN_ESTRUCTURA_MIN_S = 90.0
GOLPE_TOL_S = 0.045              # un corte «cae en el golpe» a esto o menos (poco más de un cuadro a 30)
GANANCIA = (-10.0, 10.0)


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def aplica(info):
    """¿Esta plantilla suena con la pista cristiana? Horizontal, de referencia (no automática) y la opción encendida."""
    try:
        import musica_propia
        if not (_mejora(2502) and musica_propia.cristiana()):
            return False
    except Exception:
        return False
    return not info.get("vertical", True) and not info.get("automatico") and info.get("solo") != "dron"


def _durar(ruta):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta],
                           capture_output=True, text=True, timeout=60, creationflags=rutas.SIN_VENTANA)
        return float(r.stdout.strip() or 0)
    except Exception:
        return 0.0


def _cortes(info):
    return sorted(float(p.get("ini") or 0) for p in (info.get("planos") or [])[1:] if float(p.get("ini") or 0) > 0.3)


def cambio_a_fiesta(info, dur):
    """Segundo (un corte de la plantilla) donde entra la fiesta que llega al final, o None (todo una sola parte)."""
    tramos = info.get("estructura")
    if not tramos:
        try:
            import plantilla_ref
            tramos = plantilla_ref.estructura(dict(info, planos=[dict(p) for p in info.get("planos") or []]))
        except Exception:
            tramos = []
    if tramos:
        desde = None
        for t in reversed(tramos):                   # la fiesta seguida que llega hasta el final
            if t.get("momento") != "FIESTA":
                break
            desde = float(t["desde"])
        if desde is None or dur - desde < FIESTA_MIN_S:
            return None
        return 0.0 if desde < SUAVE_MIN_S else desde
    if dur < SIN_ESTRUCTURA_MIN_S:
        return None
    en = [c for c in _cortes(info) if dur * SIN_ESTRUCTURA[0] <= c <= dur * SIN_ESTRUCTURA[1]]
    obj = dur * (SIN_ESTRUCTURA[0] + SIN_ESTRUCTURA[1]) / 2.0
    return min(en, key=lambda c: abs(c - obj)) if en else None


def _ritmo(ruta):
    try:
        import musica_ia
        r = musica_ia.analizar(ruta, 0.0, None) or {}
        return list(r.get("golpes") or []), list(r.get("compases") or [])
    except Exception:
        return [], []


def _util(ruta):
    """(desde, hasta) lo que se usa de una canción: de su primer golpe fuerte a su final natural."""
    import musica_propia
    try:
        ent, fin, _imp, ent_f, fin_f = musica_propia.medidas(ruta)
        return float(ent_f if ent_f is not None else ent), float(fin_f or fin)
    except Exception:
        return 0.0, _durar(ruta)


def _primer_sonido(ruta):
    """Segundo donde empieza a sonar la canción (musica_propia.medidas: su entrada)."""
    import musica_propia
    try:
        return float(musica_propia.medidas(ruta)[0] or 0.0)
    except Exception:
        return 0.0


def _mejor_inicio(ruta, t0, t1, cortes, entra_en_corte):
    """El segundo de la canción que suena en t0 para que sus golpes caigan en más cortes de [t0, t1). Si entra en un
    corte (fiesta), su primer golpe fuerte cae justo ahí y solo se busca dentro de medio compás hacia atrás."""
    golpes, compases = _ritmo(ruta)
    desde, _hasta = _util(ruta)
    suena = _primer_sonido(ruta)                     # nunca antes: en el corte quedaría su silencio del principio
    if not golpes:
        return desde
    comp = 2.0
    if len(compases) > 2:
        pasos = sorted(b - a for a, b in zip(compases, compases[1:]) if b > a)
        comp = pasos[len(pasos) // 2] if pasos else 2.0
    import bisect
    fuertes = set(round(c, 2) for c in compases)
    dentro = [c - t0 for c in cortes if t0 <= c < t1]

    def puntos(s0):
        n = 0.0
        for c in dentro:
            x = s0 + c
            i = bisect.bisect_left(golpes, x)
            for g in golpes[max(0, i - 1):i + 1]:
                if abs(g - x) <= GOLPE_TOL_S:
                    n += 2.0 if round(g, 2) in fuertes else 1.0
                    break
        return n
    if entra_en_corte:                               # la fiesta: de golpe en el corte; afinar a lo más medio compás
        lo, hi = max(suena, desde - comp / 2.0), max(suena, desde)
    else:
        lo, hi = max(suena, desde - comp / 2.0), max(suena, desde) + comp
    desde = max(suena, desde)
    mejor, pm = desde, puntos(desde) + 0.5           # a igual puntaje, su primer golpe fuerte
    s = lo
    while s <= hi + 1e-6:
        p = puntos(s)
        if p > pm:
            mejor, pm = s, p
        s += 0.01
    return round(mejor, 3)


def _orden(cat, papeles, usos, ref_comp):
    """Las canciones de esos papeles: las menos usadas en el evento, del papel que va primero, de compás parecido."""
    import musica_propia
    out = []
    for k, papel in enumerate(papeles):
        for r in cat.get(papel) or []:
            if r in [x for _, x in out] or not os.path.isfile(r):
                continue
            _g, comps = _ritmo(r) if ref_comp else ([], [])
            dif = 0.0
            if ref_comp and len(comps) > 2:
                pasos = sorted(b - a for a, b in zip(comps, comps[1:]) if b > a)
                c = pasos[len(pasos) // 2] if pasos else ref_comp
                import math
                dif = min(abs(math.log(c * m / ref_comp)) for m in (0.5, 1.0, 2.0))
            out.append(((usos.get(musica_propia._cancion(r), 0), k, round(dif, 2)), r))
    return [r for _, r in sorted(out, key=lambda x: x[0])]


def _llenar(lista, t0, t1, cortes, entra_en_corte):
    """[(ruta, s0, t_ini, t_fin)] de t0 a t1 con las canciones de la lista seguidas: cada una suena hasta su final
    natural y la siguiente entra en el último corte antes de ese final."""
    out, t, k = [], t0, 0
    while t < t1 - 0.5 and lista:
        r = lista[k % len(lista)]
        if out and r == out[-1][0] and len(lista) > 1:
            k += 1
            r = lista[k % len(lista)]
        s0 = _mejor_inicio(r, t, t1, cortes, entra_en_corte or bool(out))
        _d, fin = _util(r)
        alcanza = t + (fin - s0)
        if alcanza >= t1 - 0.3:
            out.append((r, s0, t, t1))
            break
        sig = [c for c in cortes if t + 8.0 <= c <= alcanza - CRUCE_S]
        corte = sig[-1] if sig else max(t + 8.0, alcanza - CRUCE_S)
        if corte <= t + 1.0:                         # canción demasiado corta: la siguiente
            k += 1
            if k > 2 * len(lista):
                break
            continue
        out.append((r, s0, t, corte))
        t, k = corte, k + 1
    return out


def _gain(ref, ruta, s0, t0, largo):
    try:
        import mezcla
        a = mezcla.medir_lufs(ref, t0, largo)          # el tramo entero: la original puede bajar y subir
        b = mezcla.medir_lufs(ruta, s0, largo)
        if a is None or b is None:
            return 0.0
        return round(max(GANANCIA[0], min(GANANCIA[1], a - b)), 1)
    except Exception:
        return 0.0


def plan(info, tipo_evento=None):
    """[(ruta, s0, t_ini, t_fin)] de la pista cristiana de esta plantilla (sin hacerla), o []."""
    import musica_propia
    dur = float(info.get("dur") or 0)
    if dur < 3:
        return []
    cat = musica_propia.catalogo(tipo_evento)
    if not any(cat.get(p) for p in ("romantica", "epica", "fiesta")):
        return []
    usos = musica_propia.usos_evento(info.get("nombre") or "")
    ref = os.path.join(info.get("carpeta") or "", "musica.m4a")
    ref_comp = 0.0
    if os.path.isfile(ref):
        _g, comps = _ritmo(ref)
        if len(comps) > 2:
            pasos = sorted(b - a for a, b in zip(comps, comps[1:]) if b > a)
            ref_comp = pasos[len(pasos) // 2] if pasos else 0.0
    cortes = _cortes(info)
    cambio = cambio_a_fiesta(info, dur) if cat.get("fiesta") else None
    suaves = _orden(cat, ("epica", "romantica", "fiesta"), usos, ref_comp)
    fiestas = _orden(cat, ("fiesta", "epica"), usos, 0.0)
    if cambio is None:
        return _llenar(suaves, 0.0, dur, cortes, False)
    if cambio <= 0.0:
        return _llenar(fiestas, 0.0, dur, cortes, False)
    suaves = [r for r in suaves if r not in (cat.get("fiesta") or [])] or suaves
    a = _llenar(suaves, 0.0, cambio, cortes, False)
    b = _llenar(fiestas, cambio, dur, cortes, True)
    return a + b


def hacer(info, tipo_evento=None, log=print):
    """La ruta del .m4a cristiano de esta plantilla (del largo de su video), o None (suena la suya)."""
    if not aplica(info):
        return None
    try:
        partes = plan(info, tipo_evento)
    except Exception as ex:
        log("Aviso: música cristiana para «%s» no se pudo planear (%s): suena la suya." % (info.get("nombre"), ex))
        return None
    if not partes:
        log("Aviso: «%s» sin canciones cristianas para su música: suena la suya." % info.get("nombre"))
        return None
    dur = float(info["dur"])
    ref = os.path.join(info.get("carpeta") or "", "musica.m4a")
    firma = "|".join(["%d" % VERSION, info.get("nombre") or "", "%.2f" % dur]
                     + ["%s:%d:%.3f:%.3f:%.3f" % (os.path.basename(r), os.path.getsize(r), s0, a, b)
                        for r, s0, a, b in partes]
                     + ["%d" % (os.path.getsize(ref) if os.path.isfile(ref) else 0)])
    salida = os.path.join(CARPETA, "%s.m4a" % hashlib.sha1(firma.encode("utf-8")).hexdigest()[:12])
    if not os.path.isfile(salida):
        os.makedirs(CARPETA, exist_ok=True)
        entradas, filtros, etiquetas = [], [], []
        for k, (r, s0, a, b) in enumerate(partes):
            ultima = k == len(partes) - 1
            # la que sale se apaga en los CRUCE_S de antes del corte; la que entra sube en los PRE_S de antes y en el
            # corte ya suena entera (su golpe cae ahí): de golpe, sin las dos a todo volumen
            pre = min(PRE_S if k else 0.0, s0, a)
            largo = (b - a) + pre
            g = _gain(ref, r, s0, a, b - a) if os.path.isfile(ref) else 0.0
            ent = pre if k else (ENTRA_S if s0 > 0.5 else 0.0)
            sal = FUNDIDO_S if ultima else CRUCE_S
            entradas += ["-i", r]
            f = ("[%d:a]atrim=start=%.3f:duration=%.3f,asetpts=PTS-STARTPTS,aresample=44100,"
                 "aformat=sample_fmts=fltp:channel_layouts=stereo,volume=%.1fdB" % (k, s0 - pre, largo, g))
            if ent > 0:
                f += ",afade=t=in:st=0:d=%.3f" % min(ent, largo / 3)
            f += ",afade=t=out:st=%.3f:d=%.3f" % (max(0.0, largo - sal), min(sal, largo / 3))
            d_ms = int(round((a - pre) * 1000))
            f += ",adelay=%d|%d[p%d]" % (d_ms, d_ms, k)
            filtros.append(f)
            etiquetas.append("[p%d]" % k)
        filtros.append("%samix=inputs=%d:normalize=0:dropout_transition=0,atrim=0:%.3f,alimiter=limit=0.95[o]"
                       % ("".join(etiquetas), len(etiquetas), dur))
        tmp = salida + ".tmp.m4a"
        r = subprocess.run(["ffmpeg", "-y", "-v", "error"] + entradas + ["-filter_complex", ";".join(filtros),
                           "-map", "[o]", "-c:a", "aac", "-b:a", "256k", tmp], capture_output=True, timeout=900,
                           creationflags=rutas.SIN_VENTANA)
        if r.returncode != 0 or not os.path.isfile(tmp):
            log("Aviso: música cristiana para «%s» no se pudo hacer (%s): suena la suya." % (
                info.get("nombre"), (r.stderr or b"")[-200:].decode("utf-8", "replace")))
            return None
        os.replace(tmp, salida)
    try:
        import musica_propia
        musica_propia._anotar_usos(info.get("nombre") or "", [p[0] for p in partes])
    except Exception:
        pass
    log("  plantilla: Música cristiana, mismo armado: %s." % " > ".join(
        "%s (%d-%d s)" % (os.path.splitext(os.path.basename(r))[0], a, b) for r, _s, a, b in partes))
    return salida

# -*- coding: utf-8 -*-
"""
musica_cristiana.py - (21-dic, mejora 2502; la persona: «sigue puliendo la música cristiana: sonará en todas las
plantillas horizontales manteniendo el armado, solo se reemplaza la música») Con «Música cristiana» encendida, una
plantilla HORIZONTAL de referencia (fábrica o de la persona, «Con plantilla») ya no suena con su canción: se arma IGUAL
(los mismos planos, cortes y largo) y debajo va una pista hecha a su medida con las canciones del estilo cristiano:

  - por su ESTRUCTURA (plantilla_ref.estructura): maquillaje e iglesia con la épica / romántica y, desde el CORTE donde
    empieza la fiesta que llega al final, la canción de FIESTA entrando de golpe en ese corte (cruce corto). Sin
    estructura, la fiesta entra en un corte hacia el último tercio (plantillas de 90 s o más).
  - cada canción suena a la velocidad que hace su compás igual al de la plantilla (hasta ±AJUSTE_MAX, con su tono) y
    arranca donde sus golpes caen en más cortes (cada centésima en BUSCA_COMPASES compases desde su primer golpe
    fuerte): el armado no cambia, la música se acomoda a él.
  - si una canción no llega, sigue otra del mismo papel (o vecino), cruzada en un corte; la última se apaga al final.
  - cada tramo, a la sonoridad (LUFS) de la canción original de la plantilla en ese tramo: la mezcla queda igual.
  - entre plantillas del mismo evento se reparten las canciones (musica_propia.usos_evento).

Horizontal 1 y 2 (automáticas) también: se preparan siempre con su canción de siempre (automaticas._sin_cristiana_h)
y aquí se cambia solo la música, con la fiesta desde su «fiesta_desde». AUTOMATICO 1-3 (verticales) se hacen con las
canciones cristianas (automaticas.preparar) y las del programa (1 min, película, largas) cambian cada canción por la
de su papel (musica_propia): aquí no se tocan. El archivo queda en
DATOS/analisis/musica_cristiana/<firma>.m4a (se reusa mientras no cambien la plantilla ni las canciones).
"""
import hashlib
import os
import subprocess

import rutas

VERSION = 5                      # al subirlo se rehacen las pistas
CARPETA = os.path.join(rutas.ANALISIS, "musica_cristiana")
CRUCE_S = 1.5                    # la que sale se apaga en esto, hasta el corte
PRE_S = 0.5                      # la que entra sube en esto, antes del corte
ENTRA_S = 0.25                   # fundido al entrar una canción a media canción
FUNDIDO_S = 2.0                  # al final del video
FIESTA_MIN_S = 12.0              # la fiesta del final, al menos esto (si no, todo con la misma canción)
SUAVE_MIN_S = 15.0               # lo de antes de la fiesta, al menos esto (si no, todo es fiesta)
SIN_ESTRUCTURA = (0.62, 0.75)    # sin estructura: la fiesta entra en un corte entre esta parte del video
SIN_ESTRUCTURA_MIN_S = 90.0
AJUSTE_MAX = 0.08               # la canción se acelera o frena hasta esto para ir al compás de la plantilla
BUSCA_COMPASES = 4              # el arranque se busca en estos compases desde su primer golpe fuerte
GOLPE_TOL_S = 0.045              # un corte «cae en el golpe» a esto o menos (poco más de un cuadro a 30)
GANANCIA = (-10.0, 10.0)
SIEMPRE_SU_MUSICA = ("TRAILER PLANTILLA 5",)     # (mejora 2516) Horizontal 2: nunca otra música que la suya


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
    if info.get("vertical", True) or info.get("solo") == "dron":
        return False
    if not info.get("automatico"):
        return True
    # (21-dic, mejora 2516; la persona: «LA PLANTILLA HORIZONTAL 2 es la música que tiene, no debe tener otra») Horizontal 2
    # (TRAILER PLANTILLA 5) suena SIEMPRE con su canción, también con la música cristiana encendida
    if _mejora(2516) and str(info.get("nombre") or "").upper() in SIEMPRE_SU_MUSICA:
        return False
    try:                                         # las horizontales automáticas (Horizontal 1 y 2): mismo armado
        import automaticas
        return str(info.get("nombre") or "").upper() in automaticas.HORIZONTALES
    except Exception:
        return False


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
    """Segundo (un corte de la plantilla) donde entra la fiesta que llega al final, o None (todo una sola parte).
    Una automática dice dónde (info «fiesta_desde»: ahí pone el armado las tomas de fiesta)."""
    fd = info.get("fiesta_desde")
    if fd is not None and FIESTA_MIN_S <= dur - float(fd) and float(fd) >= SUAVE_MIN_S:
        cortes = _cortes(info)
        return min(cortes, key=lambda c: abs(c - float(fd))) if cortes else float(fd)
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


def _compas(compases, defecto=0.0):
    if len(compases) > 2:
        pasos = sorted(b - a for a, b in zip(compases, compases[1:]) if b > a)
        if pasos:
            return pasos[len(pasos) // 2]
    return defecto


def _factor(ruta, ref_comp):
    """La velocidad a la que suena la canción para que su compás mida lo de la plantilla (sus cortes van a ese compás):
    entre 1 - AJUSTE_MAX y 1 + AJUSTE_MAX (sin cambiar el tono); si no se puede acercar, 1."""
    if not ref_comp:
        return 1.0
    c = _compas(_ritmo(ruta)[1])
    if not c:
        return 1.0
    f = min((c * m / ref_comp for m in (0.5, 1.0, 2.0)), key=lambda x: abs(x - 1.0))
    return round(f, 4) if abs(f - 1.0) <= AJUSTE_MAX else 1.0


def _mejor_inicio(ruta, t0, t1, cortes, entra_en_corte, f=1.0):
    """El segundo de la canción que suena en t0 para que sus golpes caigan en más cortes de [t0, t1) (sonando a la
    velocidad f: en t0 + c suena s0 + f·c). Si entra en un corte (fiesta), su primer golpe fuerte cae justo ahí y solo se
    busca dentro de medio compás hacia atrás; si no, en los BUSCA_COMPASES compases desde su primer golpe fuerte."""
    golpes, compases = _ritmo(ruta)
    desde, _hasta = _util(ruta)
    suena = _primer_sonido(ruta)                     # nunca antes: en el corte quedaría su silencio del principio
    if not golpes:
        return max(suena, desde)
    comp = _compas(compases, 2.0)
    import bisect
    fuertes = set(round(c, 2) for c in compases)
    dentro = [(c - t0) * f for c in cortes if t0 <= c < t1]

    def puntos(s0):
        n = 0.0
        for c in dentro:
            x = s0 + c
            i = bisect.bisect_left(golpes, x)
            for g in golpes[max(0, i - 1):i + 1]:
                if abs(g - x) <= GOLPE_TOL_S * f:
                    n += 2.0 if round(g, 2) in fuertes else 1.0
                    break
        return n
    if entra_en_corte:                               # la fiesta: de golpe en el corte; afinar a lo más medio compás
        lo, hi = max(suena, desde - comp / 2.0), max(suena, desde)
    else:
        lo, hi = max(suena, desde - comp / 2.0), max(suena, desde) + comp * BUSCA_COMPASES
    desde = max(suena, desde)
    mejor, pm = desde, puntos(desde) + 0.5           # a igual puntaje, su primer golpe fuerte
    s = lo
    while s <= hi + 1e-6:
        p = puntos(s)
        if p > pm:
            mejor, pm = s, p
        s += 0.01
    return round(mejor, 3)


def _orden(cat, grupos, usos, ref_comp, sin=()):
    """Las canciones de esos grupos de papeles, el primero antes ((("epica", "romantica"), ("fiesta",)): la fiesta solo
    si no hay otra); dentro de un grupo, la menos usada en el evento y la de compás más parecido. `sin`: al final."""
    import math
    import musica_propia
    out, vistas = [], set()
    for k, papeles in enumerate(grupos):
        for papel in papeles:
            for r in cat.get(papel) or []:
                if r in vistas or not os.path.isfile(r):
                    continue
                vistas.add(r)
                dif = 0.0
                c = _compas(_ritmo(r)[1]) if ref_comp else 0.0
                if c:
                    dif = min(abs(math.log(c * m / ref_comp)) for m in (0.5, 1.0, 2.0))
                out.append(((r in sin, k, usos.get(musica_propia._cancion(r), 0), round(dif, 2)), r))
    return [r for _, r in sorted(out, key=lambda x: x[0])]


def _llenar(lista, t0, t1, cortes, entra_en_corte, ref_comp):
    """[(ruta, s0, t_ini, t_fin, f)] de t0 a t1 con las canciones de la lista seguidas (a su velocidad f): cada una suena
    hasta su final natural y la siguiente entra en el último corte antes de ese final."""
    out, t, k = [], t0, 0
    while t < t1 - 0.5 and lista:
        r = lista[k % len(lista)]
        if out and r == out[-1][0] and len(lista) > 1:
            k += 1
            r = lista[k % len(lista)]
        f = _factor(r, ref_comp)
        s0 = _mejor_inicio(r, t, t1, cortes, entra_en_corte or bool(out), f)
        _d, fin = _util(r)
        alcanza = t + (fin - s0) / f
        if alcanza >= t1 - 0.3:
            out.append((r, s0, t, t1, f))
            break
        sig = [c for c in cortes if t + 8.0 <= c <= alcanza - CRUCE_S]
        corte = sig[-1] if sig else max(t + 8.0, alcanza - CRUCE_S)
        if corte <= t + 1.0:                         # canción demasiado corta: la siguiente
            k += 1
            if k > 2 * len(lista):
                break
            continue
        out.append((r, s0, t, corte, f))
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
    """[(ruta, s0, t_ini, t_fin, f)] de la pista cristiana de esta plantilla (sin hacerla), o []."""
    import musica_propia
    dur = float(info.get("dur") or 0)
    if dur < 3:
        return []
    cat = musica_propia.catalogo(tipo_evento)
    if not any(cat.get(p) for p in ("romantica", "epica", "fiesta")):
        return []
    usos = musica_propia.usos_evento(info.get("nombre") or "")
    ref = os.path.join(info.get("carpeta") or "", "musica.m4a")
    ref_comp = _compas(_ritmo(ref)[1]) if os.path.isfile(ref) else 0.0
    cortes = _cortes(info)
    cambio = cambio_a_fiesta(info, dur) if cat.get("fiesta") else None
    suaves = (("epica", "romantica"), ("fiesta",))
    fiestas = (("fiesta",), ("epica", "romantica"))
    if cambio is None:
        return _llenar(_orden(cat, suaves, usos, ref_comp), 0.0, dur, cortes, False, ref_comp)
    if cambio <= 0.0:
        return _llenar(_orden(cat, fiestas, usos, ref_comp), 0.0, dur, cortes, False, ref_comp)
    a = _llenar(_orden(cat, suaves, usos, ref_comp), 0.0, cambio, cortes, False, ref_comp)
    ya = set(p[0] for p in a)                    # la fiesta, nunca la misma canción que acaba de sonar
    b = _llenar(_orden(cat, fiestas, usos, ref_comp, sin=ya), cambio, dur, cortes, True, ref_comp)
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
                     + ["%s:%d:%.3f:%.3f:%.3f:%.4f" % (os.path.basename(r), os.path.getsize(r), s0, a, b, f)
                        for r, s0, a, b, f in partes]
                     + ["%d" % (os.path.getsize(ref) if os.path.isfile(ref) else 0)])
    salida = os.path.join(CARPETA, "%s.m4a" % hashlib.sha1(firma.encode("utf-8")).hexdigest()[:12])
    if not os.path.isfile(salida):
        os.makedirs(CARPETA, exist_ok=True)
        entradas, filtros, etiquetas = [], [], []
        for k, (r, s0, a, b, f) in enumerate(partes):
            ultima = k == len(partes) - 1
            # la que sale se apaga en los CRUCE_S de antes del corte; la que entra sube en los PRE_S de antes y en el
            # corte ya suena entera (su golpe cae ahí): de golpe, sin las dos a todo volumen
            pre = min(PRE_S if k else 0.0, s0 / f, a)
            largo = (b - a) + pre                    # en la línea; de la canción se usa largo·f
            g = _gain(ref, r, s0, a, b - a) if os.path.isfile(ref) else 0.0
            ent = pre if k else (ENTRA_S if s0 > 0.5 else 0.0)
            sal = FUNDIDO_S if ultima else CRUCE_S
            entradas += ["-i", r]
            fl = ("[%d:a]atrim=start=%.3f:duration=%.3f,asetpts=PTS-STARTPTS,aresample=44100,"
                  "aformat=sample_fmts=fltp:channel_layouts=stereo" % (k, s0 - pre * f, largo * f + 0.05))
            if abs(f - 1.0) > 0.001:                 # a la velocidad del compás de la plantilla, con su tono
                fl += ",atempo=%.4f,asetpts=PTS-STARTPTS" % f
            fl += ",atrim=0:%.3f,volume=%.1fdB" % (largo, g)
            if ent > 0:
                fl += ",afade=t=in:st=0:d=%.3f" % min(ent, largo / 3)
            fl += ",afade=t=out:st=%.3f:d=%.3f" % (max(0.0, largo - sal), min(sal, largo / 3))
            d_ms = int(round((a - pre) * 1000))
            fl += ",adelay=%d|%d[p%d]" % (d_ms, d_ms, k)
            filtros.append(fl)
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
        "%s (%d-%d s%s)" % (os.path.splitext(os.path.basename(r))[0], a, b,
                            "" if abs(f - 1.0) < 0.001 else ", al %+.0f %%" % ((f - 1.0) * 100))
        for r, _s, a, b, f in partes))
    return salida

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
# (23-dic, mejora 2817; VISTO en la boda 14-nov: el video de dron abría con un carro gris en medio de un callejón y el
# fotógrafo con su foco cruzando, y él salía también en los dos últimos planos) lo que la IA ya dijo de cada cuadro: la
# memoria del juez («un callejón con vehículos», «… y un camarógrafo», su nota) y la belleza de cada rato (derivados)
CARROS_RE = r"veh[íi]culo|\bautos?\b|autom[óo]vil|carro|camioneta|\bcoches?\b|\bbus\b|estacionad"
EQUIPO_RE = r"camar[óo]graf|fot[óo]graf|\bdron\b"
FEO = 0.6                        # un momento que vale menos que esto de lo normal no entra (si queda con qué llegar a 15 s)
PAISAJE_RE = r"monta[ñn]a|volc[áa]n|\bcielo\b|atardecer|puesta de sol|\bmar\b|\blago\b|bosque|paisaje|\bvalle\b"
PAISAJE_VALE = 1.4               # ... lo que vale más un momento así, y al elegir con cuál se abre
FINAL_S = 8.0                    # (mejora 2818) el último momento, si es de los hermosos, dura hasta esto
CERCA_TXT_S = (3.0, 1.0)         # los carros no se van (el callejón entero); una persona, en un segundo ya cruzó
BEL_BIEN = 7.5                   # la belleza de una aérea bonita (0 a 10)
MISMO_ENCUADRE = 0.93            # (mejora 2818, dino) el dron flotando quieto da el mismo cuadro minutos después: solo uno
ABRE_S = 20.0                    # (mejora 2541) la primera aérea de otro video, si sale antes de esto, es la que lo abre
VERSION = 3                      # al subirlo se rehace la música (3: momentos al compás con zoom)


_mejora = rutas.mejora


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


def _sabe(v):
    """([(segundo, nota, lo que se ve)], [(segundo, belleza)]) de esa toma de dron: lo que las IA ya dejaron escrito."""
    k = v.get("ruta")
    if k not in _SABE:
        cuadros = []
        try:
            import juez_plan
            fr = juez_plan._Fresco(None, True)
            toma = fr._toma(v)
            for q, d in juez_plan._memoria().items():
                de, _s, t = q.rpartition("|")
                if de == toma and len(d) > 2 and isinstance(d[0], (int, float)):
                    cuadros.append((float(t), float(d[0]), str(d[2] or "")))
        except Exception:
            pass
        bel = [(float(t), float(b)) for t, b in (v.get("der") or {}).get("bel_t") or ()]
        _SABE[k] = (sorted(cuadros), sorted(bel))
    return _SABE[k]


_SABE = {}


def bonito(v, x, largo):
    """(mejora 2817) Lo bonito que es ese momento según lo que las IA ya vieron en él: 1 lo normal (o nadie dijo nada),
    menos con carros delante, con el fotógrafo en el cuadro o con mala nota; hasta 1,15 lo hermoso."""
    if not _mejora(2817):
        return 1.0
    import re
    cuadros, bel = _sabe(v)
    r = 1.0
    aqui = [c for c in cuadros if x - 0.5 <= c[0] <= x + largo + 0.5]
    if aqui:
        n = sum(c[1] for c in aqui) / len(aqui)
        r *= max(0.3, min(1.1, 1.0 + 0.2 * (n - 6.0))) if n < 6.0 else min(1.1, 1.0 + 0.04 * (n - 6.0))
    for rx, cerca, cuesta in ((CARROS_RE, CERCA_TXT_S[0], 0.4), (EQUIPO_RE, CERCA_TXT_S[1], 0.4)):
        ts = [c[2] for c in cuadros if x - cerca <= c[0] <= x + largo + cerca]
        if ts and (4 if rx is CARROS_RE else 6) * sum(1 for q in ts if re.search(rx, q, re.I)) >= len(ts):
            r *= cuesta
    if len(aqui) > 1 and 4 * sum(1 for c in aqui if re.search(PAISAJE_RE, c[2], re.I)) >= len(aqui):
        r *= PAISAJE_VALE
    if bel:
        ns = [_entre(bel, x + largo * p) for p in (0.1, 0.5, 0.9)]
        r *= max(0.5, min(1.15, sum(ns) / 3.0 / BEL_BIEN))
    return r


def _entre(xs, t):
    """El valor en t de una lista [(segundo, valor)] (recta entre los dos de al lado)."""
    antes = [q for q in xs if q[0] <= t]
    luego = [q for q in xs if q[0] > t]
    if not antes or not luego:
        return (antes or luego)[-1 if antes else 0][1]
    (t0, a), (t1, b) = antes[-1], luego[0]
    return a + (b - a) * (t - t0) / max(1e-6, t1 - t0)


def _mismo_encuadre(plan, v, x, largo, elegidos):
    """(mejora 2818) ¿Se ve igual que otro momento ya elegido? (DINO, en medio y en las puntas)."""
    if not _mejora(2818) or not hasattr(plan, "dino_en"):
        return None
    try:
        hs = [plan.dino_en(v, x + largo * p) for p in (0.15, 0.5, 0.85)]
        if hs[1] is None:
            return None
        return any(float(a @ b) >= MISMO_ENCUADRE for e in elegidos for a in e.get("_d") or () if a is not None
                   for b in hs if b is not None)
    except Exception:
        return None


def _dinos(plan, v, x, largo):
    try:
        return [plan.dino_en(v, x + largo * p) for p in (0.15, 0.5, 0.85)]
    except Exception:
        return []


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


def aperturas(drones):
    """(22-dic, mejora 2541; la persona, al ver el VIDEO DRON del XV 13-dic: «las intros del dron no me gusta que sea
    la misma intro de los videos horizontales») [(toma, segundo, largo)] la aérea que ABRE cada otro video ya armado
    con estas tomas: la primera de su línea real (la guarda vista_previa.anotar al terminar cada línea), si sale en
    sus primeros ABRE_S. [] si no hay ninguna."""
    out = []
    try:
        por = {os.path.normcase(os.path.abspath(v["ruta"])): v for v in drones if v.get("ruta")}
        donde = os.path.join(rutas.DATOS, "vistas_previas")
        for n in sorted(os.listdir(donde)):
            if not n.lower().endswith(".json") or n.lower().endswith(".plan.json"):    # (2623) .plan: aún no es su línea
                continue
            try:
                with open(os.path.join(donde, n), encoding="utf-8") as f:
                    j = json.load(f)
            except (OSError, ValueError):
                continue
            if es_linea(j.get("nombre") or ""):
                continue
            aereas = [c for c in j.get("video") or []
                      if c.get("ruta") and os.path.normcase(os.path.abspath(c["ruta"])) in por]
            if not aereas:
                continue
            c = min(aereas, key=lambda c: float(c.get("t0") or 0.0))
            if float(c.get("t0") or 0.0) <= ABRE_S:
                out.append((por[os.path.normcase(os.path.abspath(c["ruta"]))], float(c.get("src") or 0.0),
                            max(PASO_S, float(c.get("src_dur") or 0.0))))
    except Exception:
        pass
    return out


def repartir(plan, drones, log=print, evitar=None):
    """(dur, [pieza]) en el orden del día: los momentos más bonitos y distintos de las tomas de dron (ver el inicio).
    pieza = {ruta, ini, largo, lo, hi (el tramo bueno donde está), mov, vale}. (None, motivo) si no llega a DUR_MIN_S.
    evitar (mejora 2541): [(toma, segundo, largo)] los momentos que ABREN los otros videos (aperturas): ni esos ni los
    que se ven igual (PARECIDO_BITS) entran aquí —el video de dron abre con otra imagen—, mientras siga saliendo."""
    if _mejora(2893):
        r = _repartir_vuelo(plan, drones, log, evitar)
        if r is not None:
            return r
    vistos = []
    if evitar and _mejora(2541):
        vistos = [{"ruta": v["ruta"], "ini": float(a), "largo": float(l), "_h": _huellas(v, float(a), float(l))}
                  for v, a, l in evitar]
    if vistos:
        # sin ese momento puede faltar uno para llegar a DUR_MIN_S: antes que meter uno flojo (vale menos de la mitad
        # del mejor: MEDIDO en el XV 13-dic, entraba el dron casi quieto, movimiento 0,18), se alargan los bonitos
        for sin_flojos in (True, False):
            dichos = []
            dur, r = _repartir(plan, drones, lambda *a: dichos.append(a), vistos, sin_flojos)
            if dur:
                for a in dichos:
                    log(*a)
                log("Video de dron: su propia apertura: el momento aéreo que abre %s (y los que se ven igual) no "
                    "entra aquí." % ("otro video" if len(vistos) == 1 else "los otros %d videos" % len(vistos)))
                return dur, r
        log("Video de dron: sin el momento que abre los otros videos no llega a %.0f s: entra también." % DUR_MIN_S)
    return _repartir(plan, drones, log, [])


# (24-dic, mejora 2893; la persona: «mejora el armado del dron, que deje de tomas malas o estáticas sin sentido») con lo que
# vuelo_dron midió y la IA vio de cada toma
VUELO_PLANO_S = (6.5, 4.5)       # lo que dura un momento en el video: el vuelo que descubre el lugar puede ir más largo
VUELO_TOPE_S = 8.0               # ninguno más largo que esto...
QUIETA_TOPE_S = 6.0              # ... y con el dron quieto (los novios posando), menos
QUIETAS_MAX = 2
VUELO_VALE = 0.78                # pasado DUR_MIN_S, un momento que vale menos que esto del mejor ya no entra
VUELO_LARGO_S = 26.0             # con esto ya no se busca más: corto y bueno
MISMO_TEMA = 0.93                # cada momento más del mismo sujeto vale esto
VUELO_META_S = 18.0              # con pocos momentos buenos, crecen (dentro de lo bueno de su toma) hasta sumar esto
SUJETO_ALTO = 0.60               # con el dron quieto, el cuadro se cierra sobre los novios hasta que midan esto del alto
CIERRA_MAX = 1.9                 # lo más que se cierra una toma 4K en un video de 1080 (sigue nítida hasta 2)
PERSONA_ABAJO = 0.25             # en la tarjeta final, los novios quedan a esta altura (desde abajo) y el nombre va arriba...
FINAL_ABRE = 1.45                # ... y el cuadro se abre solo hasta aquí: más abierto, no pueden quedar tan abajo
FINAL_VIAJE = 1.25
TARJETA_SUBE_MAX = 0.18          # más arriba, la línea de encima del nombre (el año) se sale del cuadro (VISTO)
TARJETA_CHICA = (0.78, 0.24)     # si ni así libra sus cabezas (la fecha rozaba la corona), más chica (tamaño, cuánto sube)


def mirar_antes(analisis, tipo_evento, log=print):
    """(mejora 2893) Antes de abrir DaVinci, con la IA encendida y la tarjeta libre: lo que vuelo_dron no sepa de las tomas."""
    if not (activo() and _mejora(2893)):
        return 0
    drones = [v for v in tomas((analisis or {}).get("items")) if os.path.isfile(v["ruta"])]
    import vuelo_dron
    if not drones or all(vuelo_dron.sabe(v) for v in drones if float(v.get("dur") or 0.0) >= 3.0):
        return 0
    import armar_ref
    plan = armar_ref.planificador(analisis, tipo_evento)
    return vuelo_dron.mirar([v for v in plan.vids if v.get("tipo") == "dron" and os.path.isfile(v.get("ruta") or "")],
                            plan.utiles, log)


def _repartir_vuelo(plan, drones, log, evitar):
    """(mejora 2893) (dur, [pieza]) con lo que de verdad vuela o enseña a los novios; (None, motivo) si no llega a DUR_MIN_S;
    None si la IA no ha visto ninguna toma (va lo de antes)."""
    import vuelo_dron
    vuelo_dron.mirar(drones, plan.utiles, log)
    drones = [v for v in drones if vuelo_dron.sabe(v)]
    if not drones:
        return None
    vistos = [{"ruta": v["ruta"], "ini": float(a), "fuente": float(l), "_h": _huellas(v, float(a), float(l))}
              for v, a, l in evitar or []] if _mejora(2541) else []
    for suave, sin in ((False, vistos), (True, vistos), (False, []), (True, [])) if vistos else ((False, []), (True, [])):
        dichos = []
        dur, r = _repartir_vuelo_de(plan, drones, lambda *a: dichos.append(a), sin, suave)
        if dur:
            for a in dichos:
                log(*a)
            return dur, r
    return dur, r


def _repartir_vuelo_de(plan, drones, log, vistos, suave):
    import vuelo_dron
    por_ruta, cands, quietos_s = {v["ruta"]: v for v in drones}, [], 0
    for v in drones:
        for a, b in plan.utiles(v):
            x = a
            while x + PLANO_MIN_S <= b + 1e-6:
                mejor = None
                for d in VUELO_PLANO_S:
                    m = vuelo_dron.momento(v, x, d, suave)
                    if m is None or x + d * m["vel"] > b + 1e-6 or (d > PLANO_S and not m["descubre"]):
                        continue
                    if mejor is None or m["vale"] > mejor["vale"]:
                        mejor = dict(m, largo=d)
                if mejor is None:
                    quietos_s += 1
                else:
                    f = mejor["largo"] * mejor["vel"]
                    if not (vistos and (_pisa(vistos, v["ruta"], x, f, 0.0) or _se_parece(_huellas(v, x, f), vistos))):
                        cands.append((mejor["vale"], v, x, mejor))
                x += PASO_S
    if quietos_s:
        log("Video de dron: %.0f s de dron no entran: quietos sin que pase nada, muros, carros, a oscuras o con lo principal "
            "cortado." % (quietos_s * PASO_S))
    cands.sort(key=lambda c: -c[0])
    elegidos, usos, temas, tope_vale = [], {}, {}, None
    while len(elegidos) < MAX_PLANOS and sum(e["largo"] for e in elegidos) < VUELO_LARGO_S:
        mejor = None
        for vale, v, x, m in cands:
            if mejor is not None and vale <= mejor[0]:
                break
            f = m["largo"] * m["vel"]
            if (m["quieta"] and sum(1 for e in elegidos if e["quieta"]) >= QUIETAS_MAX) or _pisa(elegidos, v["ruta"], x, f):
                continue
            val = vale * USO_TOMA ** usos.get(v["ruta"], 0) * MISMO_TEMA ** temas.get(m["sujeto"], 0)
            if mejor is not None and val <= mejor[0]:
                continue
            if _se_parece(_huellas(v, x, f), elegidos) or _mismo_encuadre(plan, v, x, f, elegidos):
                continue
            mejor = (val, v, x, m)
        if mejor is None:
            break
        if tope_vale is None:
            tope_vale = mejor[0]
        elif mejor[0] < VUELO_VALE * tope_vale and sum(e["largo"] for e in elegidos) >= DUR_MIN_S - 1e-6:
            break
        val, v, x, m = mejor
        f = m["largo"] * m["vel"]
        tope = QUIETA_TOPE_S if m["quieta"] else VUELO_TOPE_S
        lo, hi = vuelo_dron.estirar(v, x, m["largo"], plan.utiles(v), tope)
        elegidos.append({"ruta": v["ruta"], "ini": round(x, 2), "largo": m["largo"], "fuente": round(f, 2), "lo": lo, "hi": hi,
                         "vel": m["vel"], "tope": tope, "mov": m["mov"], "vale": round(val, 3), "sujeto": m["sujeto"],
                         "quieta": m["quieta"], "descubre": m["descubre"], "caja": m["caja"], "nota": m["nota"],
                         "que": m["que"], "ancho": int(v.get("ancho") or 1920), "hora": v.get("hora") or "",
                         "_h": _huellas(v, x, f), "_d": _dinos(plan, v, x, f) if _mejora(2818) else None})
        usos[v["ruta"]] = usos.get(v["ruta"], 0) + 1
        temas[m["sujeto"]] = temas.get(m["sujeto"], 0) + 1
    total = sum(e["largo"] for e in elegidos)
    while total < VUELO_META_S - 1e-6:                   # poco dron bueno: cada momento un poco más largo, parejo
        crece = [e for e in elegidos if e["largo"] + PASO_S <= min(e["tope"], (e["hi"] - e["lo"]) / e["vel"]) + 1e-6]
        if not crece:
            break
        min(crece, key=lambda e: (e["largo"], -e["vale"]))["largo"] += PASO_S
        total += PASO_S
    if total < DUR_MIN_S - 1e-6:
        return None, ("de %d toma%s de dron solo %.0f s vuelan de verdad o enseñan bien a los novios (hacen falta %.0f)"
                      % (len(drones), "" if len(drones) == 1 else "s", total, DUR_MIN_S))
    elegidos.sort(key=lambda e: (e["hora"], e["ruta"], e["ini"]))
    # abre un vuelo del lugar (el que lo descubre, si lo hay) y cierra con los novios, si salen
    vuelan = [e for e in elegidos if not e["quieta"]]
    if vuelan and elegidos[0]["quieta"]:
        abre = max(vuelan, key=lambda e: (e["descubre"], e["vale"]))
        elegidos.remove(abre)
        elegidos.insert(0, abre)
    if _mejora(2894) and not elegidos[0]["quieta"] and _entrada(elegidos[0], plan, por_ruta[elegidos[0]["ruta"]]):
        total = sum(e["largo"] for e in elegidos)
        log("Video de dron: entra volando: %.0f s de vuelo a toda velocidad que se frenan en un golpe de la canción." %
            elegidos[0]["entrada"]["fuente"])
    novios = [e for e in elegidos[1:] if e["sujeto"] in vuelo_dron.PERSONAS]
    if novios and elegidos[-1]["sujeto"] not in vuelo_dron.PERSONAS:
        elegidos.remove(novios[-1])
        elegidos.append(novios[-1])
    for e in elegidos:
        e.pop("_h", None)
        e.pop("_d", None)
        log("Video de dron:   %s %.0f-%.0f s · %s%s · nota %s · vuela %.1f%s · %s" % (
            os.path.basename(e["ruta"])[:8], e["ini"], e["ini"] + e["fuente"], e["sujeto"],
            ", lo descubre" if e["descubre"] else ", dron quieto: se cierra sobre ellos" if e["quieta"] else "", e["nota"],
            e["mov"], " a x%.2f" % e["vel"] if e["vel"] != 1.0 else "", e["que"]))
    return float(int(min(total, DUR_MAX_S) + 1e-6)), elegidos


# (24-dic, mejora 2894; la persona: «mejora su intro»; VISTO en la boda 62: segundo y medio de imagen quieta y la fecha encima de
# la fachada) el video ENTRA VOLANDO: de negro, el tramo de antes de la misma toma a toda velocidad, que se frena en un golpe de
# la canción cuando ya se ve el lugar entero; ahí entra la línea de apertura, en el cielo (donde no tapa nada)
ENTRADA_S = 2.2                  # lo que dura el vuelo rápido (se corre al golpe más cercano de ENTRADA_LIM)
ENTRADA_LIM = (1.6, 2.7)
ENTRADA_FUENTE_S = 10.0          # la toma que recorre, como mucho...
ENTRADA_VEL = (1.8, 4.6)         # ... a esta velocidad de media (más lento no se nota; más rápido no se entiende)
ENTRADA_PASOS = ((0.5, 1.35), (0.3, 0.75), (0.2, 0.5))     # (parte del tiempo, de la velocidad media): se va frenando
ENTRADA_ANDA = 1.0               # en ese tramo el dron tiene que volar al menos así (vuelo_dron: % del ancho por segundo)
ENTRADA_QUEDA_S = 3.0            # después, el plano a su velocidad dura al menos esto (la línea tiene que leerse)
ENTRADA_NEGRO_S = 0.5


def _entrada(e, plan, v):
    """(mejora 2894) Marca en el primer momento cómo entra volando: {"llega": segundo de la toma en que se frena, "fuente": lo que
    recorre antes}. Si no hay vuelo antes, se queda como está."""
    import vuelo_dron
    d = vuelo_dron.de(v)
    ve = sorted((float(k), q) for k, q in (d.get("ve") or {}).items())
    mov, llega = d.get("mov") or [], e["ini"]
    if e.get("descubre"):                                # se frena cuando ya se ve entero, no antes
        cortos = [t for t, q in ve if e["ini"] - 0.5 <= t <= e["ini"] + e["fuente"] and not q[2]]
        enteros = [t for t, q in ve if t > max(cortos, default=e["ini"]) and q[2]]
        if cortos and enteros:
            llega = round((max(cortos) + enteros[0]) / 2.0, 2)
    a = next((a for a, b in plan.utiles(v) if a - 0.3 <= llega <= b + 0.3), llega)
    fuente = 0.0
    while fuente + 1.0 <= ENTRADA_FUENTE_S and llega - fuente - 1.0 >= 1.0:
        s = int(llega - fuente - 1.0 + 0.25)
        cerca = [q for t, q in ve if abs(t - s) <= 2.0]
        # a toda velocidad vale lo que solo no saldría —media fachada, el arranque—, pero no a oscuras, un muro ni a ciegas
        if s >= len(mov) or mov[s][0] > vuelo_dron.BARRIDO or any(q[4] or q[1] == "nada" or q[0] < 3 for q in cerca) \
                or (s < a and not cerca):
            break
        fuente += 1.0
    seg = mov[int(llega - fuente):int(llega)]
    if e["hi"] - llega < ENTRADA_QUEDA_S or fuente < ENTRADA_VEL[0] * ENTRADA_S or not seg \
            or sum(s[0] for s in seg) / len(seg) < ENTRADA_ANDA:
        return False
    e["entrada"] = {"llega": llega, "fuente": min(fuente, ENTRADA_VEL[1] * ENTRADA_S)}
    e["ini"] = e["lo"] = llega
    e["largo"] = round(ENTRADA_S + max(ENTRADA_QUEDA_S, min(e["hi"] - llega, max(4.0, e["largo"] - 1.0))), 2)
    e["fuente"] = round(e["hi"] - llega, 2)
    cajas = [q[5] for t, q in ve if llega - 0.5 <= t <= e["hi"] + 0.5 and q[1] == e["sujeto"]]
    if cajas:                                            # todo lo que ocupa mientras se lee la línea
        e["caja"] = [min(c[0] for c in cajas), min(c[1] for c in cajas), max(c[2] for c in cajas), max(c[3] for c in cajas)]
    return True


def _entra_volando(planos, reparto, golpes, compases):
    """El primer plano, partido: el vuelo rápido (ENTRADA_PASOS, cada uno más lento) y, desde el golpe, el momento a su velocidad.
    La toma sigue de corrido de un trozo al otro. (planos, reparto, segundo del golpe)."""
    p, e = planos[0], reparto[0]
    tope = min(ENTRADA_LIM[1], p["dur"] - 2.6)
    llega_t = None
    for lista in (compases, golpes):
        buenos = [g for g in lista if ENTRADA_LIM[0] <= g <= tope]
        if buenos:
            llega_t = min(buenos, key=lambda g: abs(g - ENTRADA_S))
            break
    llega_t = llega_t or min(ENTRADA_S, tope)
    if _mejora(3210):                                    # (28-dic) de una pieza: el archivo lo hace vuelo_fluido al armar; si no sale, la toma tal
        import vuelo_fluido                              # cual desde el mismo instante, que llega igual
        x = round(e["entrada"]["llega"] - llega_t, 3)
        e = dict({k: q for k, q in e.items() if k != "entrada"}, ini=x, lo=x, tras_rampa=True, vuelo={
            "llega": e["entrada"]["llega"], "t": round(llega_t, 3), "fuente": round(vuelo_fluido.recorre(llega_t, e["entrada"]["fuente"]), 3)})
        return planos, [e] + reparto[1:], round(llega_t, 3)
    media = max(ENTRADA_VEL[0], min(ENTRADA_VEL[1], e["entrada"]["fuente"] / llega_t))
    trozos_p, trozos_e = [], []
    t, x = 0.0, e["entrada"]["llega"] - media * llega_t
    for parte, vel in ENTRADA_PASOS:
        d = llega_t * parte
        trozos_p.append({"ini": round(t, 3), "fin": round(t + d, 3), "dur": round(d, 3), "entra": "corte" if t else "inicio"})
        trozos_e.append(dict({k: q for k, q in e.items() if k != "entrada"}, ini=round(x, 3), lo=round(x, 3),
                             hi=round(x + d * media * vel, 3), vel=round(media * vel, 3), rampa=True, quieta=False))
        t, x = t + d, x + d * media * vel
    trozos_p.append(dict(p, ini=round(t, 3), dur=round(p["fin"] - t, 3), entra="corte"))
    trozos_e.append(dict(e, tras_rampa=True))
    return trozos_p + planos[1:], trozos_e + reparto[1:], round(llega_t, 3)


def entra_en(info):
    """Segundo en que el vuelo de entrada se frena (y entra la línea de apertura), o None si el video no entra volando."""
    return info.get("dron_entrada_s")


def sitio_apertura(info):
    """(mejora 2894) Cuánto sube (o baja, negativo) la línea de apertura, en partes del alto, para ir donde no tapa el lugar:
    encima de él, en el cielo, o debajo; 0 = en medio, si no hay sitio."""
    ps = info.get("dron_tomas") or []
    e = next((p for p in ps if p.get("tras_rampa")), ps[0] if ps else None)
    if not e or not e.get("caja") or e.get("quieta"):
        return 0.0
    y0, y1 = e["caja"][1], e["caja"][3]
    if y0 >= 0.24:
        return round(0.5 - max(0.15, y0 / 2.0), 3)
    if 1.0 - y1 >= 0.26:
        return round(0.5 - min(0.85, (1.0 + y1) / 2.0), 3)
    return 0.0


def _pisa(elegidos, ruta, x, fuente, separa=MISMA_SEPARA_S):
    return any(e["ruta"] == ruta and x < e["ini"] + e["fuente"] + separa and e["ini"] < x + fuente + separa for e in elegidos)


def _cabe(p):
    """Lo más que puede durar en el video ese momento (a su velocidad, dentro de su tramo bueno)."""
    return min(float(p.get("tope") or PLANO_MAX_S), (p["hi"] - p["lo"]) / float(p.get("vel") or 1.0)) + \
        (ENTRADA_LIM[1] if p.get("entrada") else 0.0)


def con_su_vuelo(info, elegidas, firmes, fps, log=print):
    """(mejora 3210) A lo que ya va firme se le suma el vuelo de entrada, de una pieza (vuelo_fluido). Devuelve la lista."""
    piezas, firmes = info.get("dron_tomas") or [], list(firmes)
    for k, pz in enumerate(piezas[:len(elegidas)]):
        if pz.get("vuelo"):
            try:
                import vuelo_fluido
                firmes[k] = vuelo_fluido.apunte(elegidas[k][0]["ruta"], pz["vuelo"], float(info["planos"][k]["dur"]), log)
            except Exception as ex:
                if type(ex).__name__ == "Detenido":
                    raise
                log("  video de dron: el vuelo de entrada no se pudo hacer de una pieza (%s); va la toma a su velocidad." % ex)
    return firmes


def velocidad_de(info, k):
    """A cuánto va el plano k (1.0 = como se grabó)."""
    ps = info.get("dron_tomas") or []
    return float(ps[k].get("vel") or 1.0) if k < len(ps) else 1.0


def _sobre_ellos(p, final):
    """(mejora 2893) El dron quieto con los novios: el cuadro se cierra sobre ellos (en el final se abre, y ellos quedan abajo
    para que el nombre no los tape). El Transform de Fusion: size y el centro que deja a su caja en su sitio."""
    x0, y0, x1, y1 = p["caja"]
    cx, cy = (x0 + x1) / 2.0, 1.0 - (y0 + y1) / 2.0          # Fusion: y hacia arriba
    tope = max(1.0, min(CIERRA_MAX, 0.95 * float(p.get("ancho") or 1920) / 1920.0))
    z1 = max(min(tope, 1.25), min(tope, SUJETO_ALTO / max(0.05, y1 - y0), 0.8 / max(0.05, x1 - x0)))
    z0 = max(1.0, z1 / 1.4)
    tx, ty = 0.5, PERSONA_ABAJO if final else 0.5

    def centro(z):
        m = (z - 1.0) / 2.0                                  # sin enseñar el borde
        return (0.5 + max(-m, min(m, tx - (cx - 0.5) * z - 0.5)), 0.5 + max(-m, min(m, ty - (cy - 0.5) * z - 0.5)))
    b = max(z0, min(z1, FINAL_ABRE)) if final else z1
    a = min(tope, max(z1, FINAL_VIAJE * b)) if final else z0       # que se note que se abre: quieto se ve una foto
    (xa, ya), (xb, yb) = centro(a), centro(b)
    return {"size": (a, b), "x": (xa, xb), "y": (ya, yb), "tipo": "aleja" if final else "acerca"}


def subir_titulo(info):
    """(mejora 2893; VISTO en la boda 62: «Nuestra boda» encima de las caras de los novios) (cuánto sube la tarjeta final, en
    partes del alto; su tamaño) para quedar por encima de ellos; (0, 1) si el último plano no los enseña."""
    ps = info.get("dron_tomas") or []
    if not ps or not ps[-1].get("caja") or ps[-1].get("sujeto") not in ("pareja", "festejada"):
        return 0.0, 1.0
    p = ps[-1]
    m = movimiento(info, len(ps) - 1) or {"size": (1.0, 1.0), "y": (0.5, 0.5)}
    arriba = max(m["y"][i] + (1.0 - p["caja"][1] - 0.5) * m["size"][i] for i in (0, 1))      # su cabeza, desde abajo
    sube = max(0.0, arriba + 0.20 - 0.5)
    return (round(sube, 3), 1.0) if sube <= TARJETA_SUBE_MAX else (TARJETA_CHICA[1], TARJETA_CHICA[0])


def _repartir(plan, drones, log, vistos, sin_flojos=False):
    if _mejora(2817):                                    # primero sin nada feo; si así no llega a 15 s, con lo menos feo
        dichos = []
        dur, r = _repartir_de(plan, drones, lambda *a: dichos.append(a), vistos, sin_flojos, FEO)
        if dur:
            for a in dichos:
                log(*a)
            return dur, r
        log("Video de dron: sin los ratos feos (carros delante, el fotógrafo, mala nota) no llega a %.0f s: entra lo menos "
            "feo." % DUR_MIN_S)
    return _repartir_de(plan, drones, log, vistos, sin_flojos, 0.0)


def _repartir_de(plan, drones, log, vistos, sin_flojos, piso):
    cands = []
    por_ruta = {v["ruta"]: v for v in drones}
    feos = 0
    for v in drones:
        for a, b in plan.utiles(v):
            if b - a < PLANO_MIN_S:
                continue
            largo = min(PLANO_S, b - a)
            x = a
            while x + largo <= b + 1e-6:
                if vistos and (_choca(vistos, v["ruta"], x, largo, 0.0) or _se_parece(_huellas(v, x, largo), vistos)):
                    x += PASO_S                         # (mejora 2541) abre otro video: aquí no
                    continue
                sc = plan.puntaje(v, x, largo)
                if sc is not None:
                    m = _mov(v, x, largo)
                    # (VISTO 17-dic) el puntaje de los tráilers castiga la cámara que se mueve (Planificador: «arranca»,
                    # «cámara quieta»): aquí pesa la mitad (raíz) y manda el movimiento del dron
                    lindo = bonito(v, x, largo)
                    if lindo < piso:
                        feos += 1
                    else:
                        cands.append((math.sqrt(max(0.0, float(sc))) * _vale_mov(m) * lindo, v, x, largo, a, b, m))
                x += PASO_S
    cands.sort(key=lambda c: -c[0])
    if feos:
        log("Video de dron: %.0f s de dron no entran: carros delante, el fotógrafo en el cuadro o mala nota." % (feos * PASO_S))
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
            if _se_parece(h, elegidos) or _mismo_encuadre(plan, v, x, largo, elegidos):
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
        elif sin_flojos and len(elegidos) >= 3 and mejor[0] < VALE_MIN_PARTE * tope_vale:
            log("Video de dron: %d momentos bonitos, que se alargan; los que quedan valen menos de la mitad: no entran."
                % len(elegidos))
            break
        sc, v, x, largo, a, b, m = mejor[1]
        elegidos.append({"ruta": v["ruta"], "ini": round(x, 2), "largo": largo, "lo": round(a, 2), "hi": round(b, 2),
                         "mov": None if m is None else round(m, 2), "vale": round(mejor[0], 3),
                         "hora": v.get("hora") or "", "_h": _huellas(v, x, largo),
                         "_d": _dinos(plan, v, x, largo) if _mejora(2818) else None})
        usos[v["ruta"]] = usos.get(v["ruta"], 0) + 1
    total = sum(e["largo"] for e in elegidos)
    for e in sorted(elegidos, key=lambda e: -e["vale"]):    # poco dron: los momentos se alargan en su tramo bueno
        if total >= DUR_MIN_S:
            break
        otros = [o for o in elegidos if o is not e]
        while total < DUR_MIN_S and e["largo"] < PLANO_MAX_S:
            v_e = por_ruta[e["ruta"]]
            if e["ini"] + e["largo"] + PASO_S <= e["hi"] and bonito(v_e, e["ini"] + e["largo"] - 1.0, 1.0 + PASO_S) >= piso \
                    and not _choca(otros, e["ruta"], e["ini"], e["largo"] + PASO_S):
                e["largo"] += PASO_S
            elif e["ini"] - PASO_S >= e["lo"] and bonito(v_e, e["ini"] - PASO_S, 1.0 + PASO_S) >= piso and not _choca(otros, e["ruta"], e["ini"] - PASO_S, e["largo"] + PASO_S):
                e["ini"] -= PASO_S
                e["largo"] += PASO_S
            else:
                break
            total += PASO_S
    if total < DUR_MIN_S - 1e-6:
        return None, ("de %d toma%s de dron solo %.0f s se ven bien (hacen falta %.0f)"
                      % (len(drones), "" if len(drones) == 1 else "s", total, DUR_MIN_S))
    elegidos.sort(key=lambda e: (e["hora"], e["ruta"], e["ini"]))
    if _mejora(2818) and len(elegidos) > 1:
        total = _abre_hermoso(elegidos, por_ruta, total, log)
    for e in elegidos:
        e.pop("_h", None)                                  # (no va al info.json)
        e.pop("_d", None)
    return float(int(min(total, DUR_MAX_S) + 1e-6)), elegidos


def _abre_hermoso(elegidos, por_ruta, total, log):
    """(23-dic, mejora 2818) Lo primero que se ve es lo más hermoso de la primera toma del día (o de todas, si la primera es
    bastante menos). Los momentos de su toma de antes de él salen si sin ellos sigue llegando a DUR_MIN_S: nunca volver
    atrás en el vuelo. Cambia elegidos y devuelve cuánto suman."""
    def luce(e):                                         # lo hermoso pesa el doble al elegir con qué se abre
        return e["vale"] * bonito(por_ruta[e["ruta"]], e["ini"], e["largo"]) ** 2
    primera = [e for e in elegidos if e["ruta"] == elegidos[0]["ruta"]]
    abre = max(primera, key=luce)
    todas = max(elegidos[:-1], key=luce)
    if luce(abre) < 0.6 * luce(todas):
        abre = todas
    antes = [e for e in elegidos if e["ruta"] == abre["ruta"] and e["ini"] < abre["ini"]]
    if antes and total - sum(e["largo"] for e in antes) >= DUR_MIN_S - 1e-6:
        for e in antes:
            elegidos.remove(e)
            total -= e["largo"]
    if elegidos[0] is not abre:
        elegidos.remove(abre)
        elegidos.insert(0, abre)
    # el final —los novios saliendo, casi siempre— respira: sigue un poco más si lo que sigue es igual de bonito
    fin = elegidos[-1]
    otros = [e for e in elegidos if e is not fin]
    v = por_ruta[fin["ruta"]]
    while fin["largo"] < FINAL_S and total < DUR_MAX_S and fin["ini"] + fin["largo"] + PASO_S <= fin["hi"]             and bonito(v, fin["ini"], fin["largo"]) >= 1.0 and bonito(v, fin["ini"] + fin["largo"] - 1.0, 1.0 + PASO_S) >= 1.0             and not _choca(otros, fin["ruta"], fin["ini"], fin["largo"] + PASO_S):
        fin["largo"] += PASO_S
        total += PASO_S
    log("Video de dron: abre con lo más hermoso (%s, a los %.0f s de su toma)." % (
        os.path.basename(abre["ruta"])[:8], abre["ini"]))
    return total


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
        cabe = _cabe(reparto[k])
        resto = reparto[k + 1:]
        lo = max(previo + PLANO_MIN_S, dur - sum(_cabe(p) for p in resto))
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
    info.pop("dron_entrada_s", None)
    if reparto and reparto[0].get("entrada"):
        planos, reparto, info["dron_entrada_s"] = _entra_volando(planos, reparto, golpes, compases)
    info["planos"] = planos
    info["dron_tomas"] = reparto
    enteros = [p for p, e in zip(planos, reparto) if not e.get("rampa")]
    log("  video de dron: %d momentos al compás (%s), de %d toma%s." % (
        len(enteros), ", ".join("%.1f" % p["dur"] for p in enteros), len({p["ruta"] for p in reparto}),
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
        x, f = float(pz["ini"]), l * float(pz.get("vel") or 1.0)
        if x + f > float(pz["hi"]) and not (pz.get("rampa") or pz.get("tras_rampa")):    # el corte al compás lo alargó: se
            # empieza antes en su tramo (el vuelo de entrada no: sigue de corrido de un trozo al otro)
            x = max(float(pz["lo"]), float(pz["hi"]) - f)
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
    if piezas[k].get("rampa"):
        return None                                     # el vuelo de entrada ya va a toda velocidad
    if piezas[k].get("sujeto") and _mejora(2893):
        if piezas[k].get("quieta"):
            return _sobre_ellos(piezas[k], n > 1 and k == n - 1)
        z = ZOOM_MUEVE                                  # el vuelo ya se mueve: apenas un empuje, y al cerrar se aleja
        a, b = (1.0 + z, 1.0) if n > 1 and k == n - 1 else (1.0, 1.0 + z)
        return {"size": (a, b), "x": (0.5, 0.5), "y": (0.5, 0.5), "tipo": "aleja" if a > b else "acerca"}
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
    return rutas.duracion(ruta)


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
    rutas.reemplazar(tmp, salida)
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
    eco = _mejora(2708)                               # (23-dic) su música cierra en un golpe con su cola de eco
    clave = "%d|%s|%d|%d|%.0f%s" % (VERSION, os.path.normcase(ruta), st.st_size, int(st.st_mtime), dur,
                                    "|eco" if eco else "")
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
    if eco:                                           # después de medir su ritmo: los cortes son los mismos
        import musica_cristiana
        musica_cristiana.cerrar(musica, dur, golpes, FUNDIDO_S, log)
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

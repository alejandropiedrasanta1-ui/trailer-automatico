# -*- coding: utf-8 -*-
"""baile_limpio.py - (30-dic, mejora 3304) Lo borroso o vacío de un baile, tapado con otra toma: poco, y solo en los de 15 y 30 minutos.

La persona, el 21-dic: «si es un vals, una coreografía o un baile no metas cortes ni fotos encima» (mejora 2389). El 30-dic, viendo el baile
con la orquesta de la boda 62 (los novios se salen del cuadro y quedan las sillas vacías): «tal vez sí, pero solo para los videos de 15 y de
30 minutos y tampoco abusar, ya que es un momento especial».

Así que: solo lo que no enseña el baile (borroso, tapado, el piso, nadie), NUNCA que salgan de espaldas; como mucho POR_BAILE parches, uno cada
CADA_S, cortos, lejos del principio y del final del baile y entre sí; nada de fotos: otra cámara de ese mismo instante o un trozo bueno, en
video, de ese mismo rato. Sin nada bueno que poner, el baile se queda como está. Su música sigue de corrido debajo."""
import math

VERSIONES = ("15min", "30min")
PASO = 0.5
VACIO = ("nada", "tapado", "piso", "techo", "de_cabeza", "al_reves", "equipo")      # lo que la IA vio y no es el baile (de espaldas, sí lo es)
BORROSO = 0.5                 # nitidez de medio segundo contra la de esa misma toma (de noche, la medida suelta engaña: mejora 3303)
BORROSO_S = 2.0               # borrosa este rato y con la cámara barriendo, no hace falta que la IA lo diga
VISTO_LADO_S = 1.0            # lo que vale un cuadro que la IA vio bien, a cada lado
BUENO = 6                     # la nota desde la que la IA da por bueno un cuadro
SACUDIDA = 4.5                # px por cuadro: la cámara barre
JUNTA_S, MIN_S = 1.0, 1.0     # lo malo separado por menos que esto es un solo rato; más corto que MIN_S, no se nota
POR_BAILE, CADA_S = 2, 18.0   # parches de un baile, como mucho, y uno por cada tantos segundos de baile
PARTE = 0.18                  # y nunca más de esta parte del baile
MARGEN_S, PARCHE = 0.3, (1.8, 4.0)
PUNTA_S, ENTRE_S = 3.0, 6.0   # lejos de cómo empieza y acaba, y un parche del otro
RATO_S = 600.0                # un trozo de ese mismo rato: a 10 min como mucho


def _mediana(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0.0


def ratos_malos(v, a, b):
    """[(ini, fin, cuánto molesta)] de lo borroso o vacío de la toma `v` entre los segundos a y b, de lo peor a lo menos malo.
    Con DOS testigos: se ve borroso y además la IA dice que ahí no se ve el baile, o la cámara va barriendo todo ese rato. Y nunca donde la
    IA vio algo bueno. (MIRADO en la boda 62: con uno solo se tapaban los invitados con sus bengalas alrededor del novio y su mamá)."""
    vi, peso, blando = v.get("vista") or {}, {}, set()
    nit, pan = vi.get("nit") or [], vi.get("pan") or []
    k0, k1 = int(a / PASO), min(len(nit), int(math.ceil(b / PASO)))
    med = _mediana(nit[k0:k1])
    for i in range(k0, k1):
        p = math.hypot(pan[i][0], pan[i][1]) if i < len(pan) else 0.0
        if med > 0 and nit[i] < BORROSO * med:
            peso[i] = 1.0 + (0.5 if p > SACUDIDA else 0.0)
            blando.add(i)
    inst = sorted((float(x[0]), x[2], x[3] if len(x) > 3 else "") for x in (v.get("ia") or {}).get("instantes") or [] if len(x) >= 3)
    lado = (_mediana([y[0] - x[0] for x, y in zip(inst, inst[1:])]) or 3.0) / 2.0
    for t, sirve, motivo in inst:
        if sirve is False and motivo in VACIO:
            for i in range(max(k0, int((t - lado) / PASO)), min(k1, int(math.ceil((t + lado) / PASO)))):
                peso[i] = max(peso.get(i, 0.0), 2.0)
    # junto a un cuadro que la IA dio por bueno, el baile se ve: ese pedazo no cuenta
    dicho = (v.get("ia") or {}).get("instantes_dicho") or {}
    for t, sirve, _m in inst:
        if sirve is True and (dicho.get("%.1f" % t) or [BUENO])[0] >= BUENO:
            for i in range(int((t - VISTO_LADO_S) / PASO), int(math.ceil((t + VISTO_LADO_S) / PASO))):
                peso.pop(i, None)
    out = []
    for i in sorted(peso):
        if out and i * PASO - out[-1][1] <= JUNTA_S:
            out[-1] = [out[-1][0], (i + 1) * PASO, out[-1][2] + peso[i]]
        else:
            out.append([i * PASO, (i + 1) * PASO, peso[i]])

    def de_verdad(x, y):
        en = [i for i in blando if x <= i * PASO < y]
        barre = _mediana([math.hypot(pan[i][0], pan[i][1]) for i in range(int(x / PASO), int(y / PASO)) if i < len(pan)])
        if PASO * len(en) >= BORROSO_S and barre >= SACUDIDA:
            return True
        return PASO * len(en) >= MIN_S and any(sirve is False and motivo in VACIO and x - 0.5 <= t <= y + 0.5 for t, sirve, motivo in inst)
    return sorted(((x, y, w) for x, y, w in out if y - x >= MIN_S and de_verdad(x, y)), key=lambda r: -r[2])


def elegir(malos, a, b):
    """[(ini, fin)] de los parches de un baile [a, b], en orden: los peores, pocos, cortos y separados."""
    tope, van, suma = min(POR_BAILE, max(1, int((b - a) / CADA_S))), [], 0.0
    for x, y, _w in malos:
        x, y = x - MARGEN_S, y + MARGEN_S
        if y - x < PARCHE[0]:
            x, y = (x + y - PARCHE[0]) / 2.0, (x + y + PARCHE[0]) / 2.0
        y = min(y, x + PARCHE[1])
        if x < a + PUNTA_S or y > b - PUNTA_S or suma + y - x > PARTE * (b - a) \
                or any(x < y2 + ENTRE_S and x2 < y + ENTRE_S for x2, y2 in van):
            continue
        van.append((x, y))
        suma += y - x
        if len(van) >= tope:
            break
    return sorted(van)


def es_baile(v):
    """¿La toma es de un baile? Por su capítulo del día; sin capítulo, porque casi toda ella es baile o vals. (VISTO: la entrada de los novios
    a la recepción también va «en vivo y limpia» como un baile, y no lo es: ahí no se tapa nada)."""
    sub = str(((v.get("der") or {}) if isinstance(v.get("der"), dict) else {}).get("sub") or "")
    if sub:
        return sub.startswith(("baile", "vals", "primer baile", "hora loca"))
    top = [t[1] for t in (v.get("acciones") or {}).get("top") or [] if len(t) > 1]
    return bool(top) and 2 * sum(1 for t in top if t in ("baile", "vals")) >= len(top)


def _corto(it):
    return " ".join(str(it.get("nombre") or "").split(" ")[1:3])


def _visto(zonas, fps):
    """{ruta: [(ini, fin)]} todo lo que ya se ve en el video, también encima de lo vivo."""
    out = {}
    for _n, _a, _b, ps in zonas:
        for p in ps:
            for q in [p] + [c for _o, c in p.get("cortes_vivo") or []]:
                r = (q.get("item") or {}).get("ruta")
                if r and q.get("tipo") != "foto":
                    x = float(q.get("ini") or 0.0)
                    out.setdefault(r, []).append((x, x + q["dur_f"] / float(fps) * float(q.get("vel") or 1.0)))
    return out


def _buena(w, x, l):
    """¿La IA vio bien ese trozo (y ninguno malo dentro)?"""
    cerca = [i for i in (w.get("ia") or {}).get("instantes") or [] if len(i) >= 3 and x - 1.6 <= float(i[0]) <= x + l + 1.6]
    return any(i[2] is True for i in cerca) and not any(i[2] is False for i in cerca if x <= float(i[0]) <= x + l)


def del_mismo_rato(plan, v, hora, lf, visto, ya, hora_de):
    """Un trozo en video, horizontal y bueno, de otra toma de ese mismo rato, que no salga ya; o None. `ya`: tomas ya puestas de parche."""
    l, mejor = lf / float(plan.fps), None
    for w in plan.vids:
        if w is v or w.get("tipo") != "video" or not w.get("horizontal", True) or w.get("momento") != v.get("momento") or w["ruta"] in ya \
                or w.get("descartar"):
            continue
        for x0, x1 in plan._tramos_apoyo(w, [v.get("momento")], sin_voz=True):
            x = x0
            while x + l <= x1 + 1e-6:
                libre = not any(x < u1 + 1.0 and u0 - 1.0 < x + l for u0, u1 in visto.get(w["ruta"], ()))
                if libre and _buena(w, x, l):
                    dt = abs((hora_de(w, x + l / 2.0) - hora).total_seconds())
                    if dt <= RATO_S and (mejor is None or dt < mejor[0]):
                        mejor = (dt, w, x)
                x += PASO
    if mejor is None:
        return None
    q = plan._pieza(mejor[1], mejor[2], lf)
    q["cobertura"] = True
    return q


def repasar(ver, zonas, plan, fps, hora_de, log=print):
    """Pone los parches en los bailes en vivo de `zonas`. -> [(segundo del video, segundos, baile, con qué)]"""
    if ver.get("sufijo") not in VERSIONES:
        return []
    puestos, visto = [], _visto(zonas, fps)
    for _n, a_z, _b, ps in zonas:
        en = a_z
        for p in ps:
            ini_f, en = en, en + p["dur_f"]
            v = p.get("item") or {}
            if not (p.get("show") and p.get("en_vivo")) or not es_baile(v) or p.get("mensaje") or p.get("cortes_vivo") or v.get("tipo") != "video" or v.get("forzada"):
                continue
            a = float(p.get("ini") or 0.0)
            b, ya, cortes = a + p["dur_f"] / float(fps), set(), []
            for x, y in elegir(ratos_malos(v, a, b), a, b):
                q = None
                for m in (0.0, MARGEN_S):            # con su margen; si no cabe en nada bueno, lo justo
                    if q is None and y - x - 2 * m >= PARCHE[0] - 2 * MARGEN_S:
                        x1, y1 = x + m, y - m
                        lf = int(round((y1 - x1) * fps))
                        q = plan._otra_camara(v, x1, lf)
                        if q is not None and not (_buena(q["item"], float(q["ini"]), y1 - x1) and q["item"].get("horizontal", True)):
                            q = None                 # (VISTO: la otra cámara, de cabeza y con la gente de espaldas)
                        q = q or del_mismo_rato(plan, v, hora_de(v, (x1 + y1) / 2.0), lf, visto, ya, hora_de)
                if q is None:
                    continue
                x, y = x1, y1
                q["parche_vivo"] = q["parche_baile"] = True
                cortes.append((int(round((x - a) * fps)), q))
                w = q["item"]
                ya.add(w["ruta"])
                visto.setdefault(w["ruta"], []).append((float(q["ini"]), float(q["ini"]) + (y - x)))
                puestos.append((ini_f / float(fps) + x - a, y - x, v, w))
            if cortes:
                p["cortes_vivo"], p["parches_vivo"] = cortes, len(cortes)
    if puestos:
        log("%s: en los bailes, %d rato%s borroso%s o sin nadie, con otra toma encima (%s); la música sigue." % (
            ver["sufijo"], len(puestos), *(("" if len(puestos) == 1 else "s",) * 2),
            ", ".join("%d:%02d, %.1f s, %s con %s" % (s // 60, s % 60, d, _corto(v), _corto(w)) for s, d, v, w in puestos)))
    return puestos

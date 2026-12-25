# -*- coding: utf-8 -*-
"""
nota_plan.py - (5-dic, mejoras 43 y 46, la persona: «aplica todo») La NOTA de un plan antes de armar y los PLANES
DORADOS para ver qué cambia un arreglo del código, todo sin DaVinci (con storyboard.planear).

    python PROGRAMA/herramientas/nota_del_plan.py nota 1min [--tipo boda] [--vertical]
        la nota 0-100 del plan: ritmo, variedad, tomas repetidas o seguidas, planos con cuadros malos según la IA,
        fotos, la protagonista, los momentos del día que faltan y el corte contra «Tu estilo»; con qué mejorar
    python PROGRAMA/herramientas/nota_del_plan.py guardar 1min NOMBRE      guarda el plan como dorado (DATOS/pruebas)
    python PROGRAMA/herramientas/nota_del_plan.py comparar 1min NOMBRE     el plan de hoy contra el dorado: planos que
        cambian y cómo se mueve cada medida (correr antes y después de tocar build_trailers / armar_ref)

nota(zonas, fps) también la usa el armado para dejar la nota en el registro (build_trailers, al planear).
"""
import os
import sys
import json

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))


def _piezas(zonas):
    for nombre, _, _, piezas in zonas:
        for p in piezas:
            yield nombre, p


def _malo_ia(it, x):
    """Un instante de la IA ([t, etiquetas, sirve, motivo]) que no sirve, con la regla del armado
    (build_trailers._cuadro_malo): al dron no se le piden caras y desde el aire se mira hacia abajo."""
    if len(x) < 3 or x[2] is not False:
        return False
    if len(x) > 3 and x[3] == "sin_cabeza":      # (21-dic, mejora 2521) el que la toma entera desmiente no cuenta
        try:
            if __import__("derivados_personas").cabeza_falsa(it, x[0]):
                return False
        except Exception:
            pass
    return not (it.get("tipo") == "dron" and len(x) > 3 and x[3] in ("sin_cara", "sin_cabeza", "piso"))


def ventana(p, fps=24.0):
    """(6-dic) (inicio, segundos) de la toma que SE VEN en el plano p, como lo pone el armado (build_trailers.colocar):
    lo lento usa menos toma y va centrado en su ventana; lo de 30 c/s en la línea de 24 va al 80 % (CONFORMAR_30_A_24)
    salvo quien habla con su voz y los tramos de un speed ramp; ini_exacto, desde su inicio."""
    it = p.get("item") or {}
    largo = p.get("dur_f", 0) / float(fps)
    vel = float(p.get("vel") or 1.0)
    vf = float(it.get("fps") or 0.0)
    if vel >= 1.0 and not p.get("sincro") and not p.get("rampa") and round(fps) == 24 and 28.0 <= vf <= 31.0:
        vel = fps / vf
    ini = float(p.get("ini") or 0.0)
    if not p.get("ini_exacto"):
        ini += largo * (1.0 - vel) / 2.0
    return max(0.0, ini), largo * vel


def _malo(p, fps, es_malo=None):
    if p.get("juez"):                            # (22-dic, mejora 2522) lo que el juez del plan da por malo y no pudo
        return True                              # cambiar (juez_plan.repasar) también cuenta en la nota
    it = p.get("item") or {}
    ini, dur = ventana(p, fps)
    inst = [x for x in (it.get("ia") or {}).get("instantes") or [] if ini - 0.5 <= x[0] <= ini + dur + 0.5]
    return any((es_malo or _malo_ia)(it, x) for x in inst)


def _posado(it):
    """1 si la toma es un posado de grupo según el análisis (analizar_material.es_posado); 0 si no o si no se sabe."""
    try:
        import analizar_material
        return int(bool(analizar_material.es_posado(it)))
    except Exception:
        return 0


def _activa(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def nombre_corto(ruta):
    """(14-dic, mejora 354 de las 200) «087» de «VIDEO HORIZONTAL 087 B-ROLL ...mp4»; si no, el nombre recortado."""
    import re
    base = os.path.splitext(os.path.basename(ruta or ""))[0]
    m = re.search(r"\b(\d{2,4})\b", base)
    return m.group(1) if m else base[:18]


# (15-dic, mejora 320 de las 200: «falta el beso», «no salen los papás») los pasos del día que vio CLIP (ia_tomas.FRASES);
# no cuentan las emociones sueltas (aplausos, llanto, abrazo): no son un paso de la historia
CLAVES_HISTORIA = ("entrada", "bendicion", "anillos", "arras", "lazo", "beso", "firma", "salida", "zapatillas", "corona",
                   "muneca", "velas", "vals", "primer baile", "brindis", "pastel", "sorpresa", "ramo", "liga", "hora loca")
CLAVE_HAY_MIN = 3            # una clave «está en el material» si la vio en al menos 3 archivos
VISTO_IGUAL_CERCA = 4        # (mejora 355) planos hacia delante donde una imagen casi igual se nota
VISTO_IGUAL_BITS = 6         # dHash de 64 bits: 6 o menos = la misma imagen (el armado usa 10 para «el mismo encuadre»)
# (15-dic) el momento del día de cada paso: VISTO en la boda 14-nov, «liga» en 4 tomas de la IGLESIA (el novio de
# rodillas en el altar): fuera de su momento no cuenta
CLAVE_MOMENTO = {"entrada": ("IGLESIA", "FIESTA"), "bendicion": ("IGLESIA",), "anillos": ("IGLESIA", "MAQUILLAJE"),
                 "arras": ("IGLESIA",), "lazo": ("IGLESIA",), "beso": ("IGLESIA", "FIESTA"), "firma": ("IGLESIA", "FIESTA"),
                 "salida": ("IGLESIA",), "zapatillas": ("FIESTA",), "corona": ("FIESTA", "IGLESIA"), "muneca": ("FIESTA",),
                 "velas": ("FIESTA",), "vals": ("FIESTA",), "primer baile": ("FIESTA",), "brindis": ("FIESTA",),
                 "pastel": ("FIESTA",), "sorpresa": ("FIESTA",), "ramo": ("FIESTA",), "liga": ("FIESTA",),
                 "hora loca": ("FIESTA",)}
# (16-dic, mejoras 1614, 1629 y 1636 de las 1000, «el oficio del editor») medidas que no restan puntos: el pulso de cada
# capítulo (la fiesta más rápida que la ceremonia), los planos de menos de 6 cuadros (un parpadeo de otra toma) y los
# cortes seguidos en 8 s (rápido sin marear); y las de 1617 (el video abre con decoración) y 1667 (lento con habla)
PLANO_MIN_CUADROS = 6
CORTES_VENTANA_S = 8.0
CORTES_VENTANA_MAX = 12      # más de 1,5 cortes por segundo durante 8 s marea
PULSO_MIN_PLANOS = 90        # el pulso por capítulo se compara en 15/30 (en 1 y 3 min hay pocos planos por capítulo)
LENTO_HABLA = 0.45           # lo que oye el oído (0-1) desde lo que se cuenta como «alguien habla» (EN_VIVO_HABLA)


def _mediana(xs):
    xs = sorted(xs)
    n = len(xs)
    return 0.0 if not n else (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0)


def _habla(it, a, l):
    """Lo que habla la gente (0-1, el oído) en [a, a + l] de la toma; 0 si no se sabe (Planificador._habla_media)."""
    o = it.get("oido") or {}
    paso = float(o.get("paso") or 0.0)
    if paso <= 0:
        return 0.0
    i0 = int(a / paso)
    h = [x for x in (o.get("habla") or [])[i0:max(i0 + 1, int((a + l) / paso))] if isinstance(x, (int, float))]
    return sum(h) / len(h) if h else 0.0


def oficio(zonas, fps=24.0):
    """{pulso: {capítulo: plano mediano en s}, cortos: [tomas], cortes_8s: máximo de cortes en 8 s, abre_deco: el primer
    plano de video es decoración sin gente, lento_habla: [tomas lentas con alguien hablando]}. Solo video (no las fotos)."""
    pulso, cortos, cortes, lento_habla, primero = {}, [], [], [], None
    for nombre, z0, _z1, piezas in zonas:
        pos = z0
        for p in piezas:
            it = p.get("item") or {}
            d = p.get("dur_f", 0)
            if d > 0 and it.get("tipo") != "foto" and p.get("tipo") != "foto":
                if primero is None:
                    primero = it
                if not (p.get("en_vivo") or p.get("sincro") or p.get("cortes_vivo")):
                    pulso.setdefault(nombre, []).append(d / float(fps))   # el pulso, sin los momentos en vivo
                if d < PLANO_MIN_CUADROS:
                    cortos.append(nombre_corto(it.get("ruta")))
                cortes.append(pos / float(fps))
                vel = float(p.get("vel") or 1.0)
                if vel < 1.0 and _habla(it, *ventana(p, fps)) > LENTO_HABLA:
                    lento_habla.append(nombre_corto(it.get("ruta")))
            pos += d
    cortes = sorted(cortes)[1:]                  # el primer plano no es un corte
    mx, j = 0, 0
    for i, t in enumerate(cortes):
        while cortes[j] < t - CORTES_VENTANA_S:
            j += 1
        mx = max(mx, i - j + 1)
    abre_deco = False
    if primero is not None:
        try:
            import analizar_material
            abre_deco = bool(analizar_material.es_decoracion(primero))
        except Exception:
            pass
    return {"pulso": {k: round(_mediana(v), 2) for k, v in pulso.items()}, "cortos": cortos, "cortes_8s": mx,
            "abre_deco": abre_deco, "lento_habla": lento_habla}


def consejos_oficio(o, n):
    """Los consejos de oficio() (no restan puntos)."""
    out = []
    pul = o.get("pulso") or {}
    if _activa(1614) and n >= PULSO_MIN_PLANOS and pul.get("FIESTA") and pul.get("IGLESIA") \
            and pul["FIESTA"] >= pul["IGLESIA"]:
        out.append("la fiesta no va más rápida que la ceremonia (plano mediano %.1f s contra %.1f s)"
                   % (pul["FIESTA"], pul["IGLESIA"]))
    if _activa(1629) and o.get("cortos"):
        out.append("%d plano(s) de menos de %d cuadros (%s)" % (len(o["cortos"]), PLANO_MIN_CUADROS,
                                                              ", ".join(o["cortos"][:6])))
    if _activa(1636) and o.get("cortes_8s", 0) > CORTES_VENTANA_MAX:
        out.append("%d cortes en %d s seguidos: marea" % (o["cortes_8s"], CORTES_VENTANA_S))
    if _activa(1617) and o.get("abre_deco"):
        out.append("el primer plano de video es decoración sin gente")
    if _activa(1667) and o.get("lento_habla"):
        out.append("%d plano(s) lentos con alguien hablando (%s)" % (len(o["lento_habla"]), ", ".join(o["lento_habla"][:6])))
    return out


# (15-dic, mejora 1431 de las 1000) pasos que NO son de ese tipo de evento: CLIP ve «corona» o «muñeca» en una boda y
# «liga» o «arras» en unos XV (tipos sin lista: no se quita nada)
# (en una boda el «vals» de CLIP —vestido de gala bailando con un hombre— ES el primer baile: no se quita)
CLAVE_NO_ES_DE = {"boda": ("zapatillas", "corona", "muneca", "velas"),
                  "xv": ("arras", "lazo", "liga", "ramo", "firma")}


def _activa_1431():
    return _activa(1431)


def clave_en_su_momento(k, momento, tipo=None):
    """El paso k visto en una toma de ese momento del día es creíble (sin momento: sí); con tipo (mejora 1431), además
    que sea un paso de ese tipo de evento."""
    if tipo and k in CLAVE_NO_ES_DE.get(str(tipo).lower(), ()) and _activa_1431():
        return False
    return not momento or momento in CLAVE_MOMENTO.get(k, (momento,))


def claves_de(it):
    """[(segundo, clave)] de los pasos del día que CLIP vio en la toma o la foto."""
    out = []
    for c in (it.get("ia_tomas") or {}).get("clave") or []:
        try:
            t, k = float(c[0] or 0.0), str(c[1]).lower()
        except (TypeError, ValueError, IndexError):
            continue
        if k in CLAVES_HISTORIA:
            out.append((t, k))
    return out


def claves_en_material(items, tipo=None):
    """{clave: archivos} de las claves que están en CLAVE_HAY_MIN archivos o más (en su momento del día)."""
    cuenta = {}
    for it in items:
        for k in {k for _t, k in claves_de(it) if clave_en_su_momento(k, it.get("momento"), tipo)}:
            cuenta[k] = cuenta.get(k, 0) + 1
    return {k: n for k, n in cuenta.items() if n >= CLAVE_HAY_MIN}


def medidas(zonas, fps=24.0, es_malo=None):
    """es_malo(item, instante): si ese cuadro de la IA no sirve (el armado pasa el suyo: Planificador.malo_ia, que
    además da por buena la pista de baile en tripie, más la gente delante); sin él, _malo_ia."""
    durs, rutas_, fotos, malos, prota, cercanos, momentos = [], [], 0, 0, 0, 0, set()
    malos_vivo = 0                               # (21-dic) los malos de un momento en vivo (va entero)
    tapados = []                                 # (mejora 2367) el plano abre tapado con una toma de apoyo
    fuentes = []                                 # (mejora 2589) (de, a) segundos de la toma que enseña cada plano
    horas, posados, racha, racha_max = [], 0, 0, 0
    claves_vistas = set()
    huellas_p = []                               # (15-dic, mejora 355) la huella de imagen (dHash) de cada plano
    for _, p in _piezas(zonas):
        it = p.get("item") or {}
        d = p.get("dur_f", 0) / float(fps)
        if d <= 0:
            continue
        huellas_p.append((p.get("hash"), it.get("ruta") or "", it.get("tipo")))
        a_p = float(p.get("ini") or 0.0)         # (mejora 320) los pasos del día que se ven en el plano
        for t, k in claves_de(it):
            if it.get("tipo") == "foto" or a_p - 0.5 <= t <= a_p + d + 0.5:
                claves_vistas.add(k)
        durs.append(d)
        rutas_.append(it.get("ruta") or "")
        tapados.append(bool(p.get("abre_con_apoyo")))
        v0, vl = ventana(p, fps) if _activa(2717) else (a_p, d * float(p.get("vel") or 1.0))
        fuentes.append((v0, v0 + vl))
        # (8-dic noche, mejora 98) la historia en orden y los posados seguidos también se miden en seco
        if it.get("tipo") != "foto" and it.get("hora") and it.get("reloj") != "dudoso":
            horas.append(str(it["hora"]))
        posa = _posado(it)
        posados += posa
        racha = racha + 1 if posa else 0
        racha_max = max(racha_max, racha)
        if it.get("tipo") == "foto":
            fotos += 1
        elif _malo(p, fps, es_malo):
            # (21-dic; VISTO en el 30 min de la boda 19-dic: 3 de los 4 «malos» eran bailes EN VIVO de 3 min con algún
            # «sin_cabeza» suelto) lo en vivo va entero por regla: no se puede cambiar, se cuenta aparte y no baja nota
            if p.get("en_vivo"):
                malos_vivo += 1
            else:
                malos += 1
        if it.get("prota"):
            prota += 1
        elif it.get("cercano"):
            cercanos += 1
        if it.get("momento"):
            momentos.add(it["momento"])
    n = len(durs)
    if not n:
        return {"planos": 0}
    media = sum(durs) / n
    var = (sum((d - media) ** 2 for d in durs) / n) ** 0.5 / media if media else 0.0
    usos = {}
    for r in rutas_:
        usos[r] = usos.get(r, 0) + 1
    # (22-dic, mejora 2589) si el segundo sigue donde acaba el primero no hay corte a la vista: no cuenta
    corridos = [False] + [abs(b0 - a1) < 1.5 / float(fps) for (_a0, a1), (b0, _b1) in zip(fuentes, fuentes[1:])]
    seguidas = sum(1 for a, b, tb, co in zip(rutas_, rutas_[1:], tapados[1:], corridos[1:])
                   if a and a == b and not tb and not (co and _activa(2589)))
    # (mejora 355 de las 200) lo que SE VE igual cerca en la línea (a menos de VISTO_IGUAL_CERCA planos), aunque sea de
    # otra toma o de otra parte: «la misma imagen dos veces» por huella, no por nombre
    iguales_cerca, nombres_ig = 0, set()
    for i, (h1, r1, t1) in enumerate(huellas_p):
        if h1 is None or t1 == "foto":
            continue
        for k, (h2, r2, t2) in enumerate(huellas_p[i + 1:i + 1 + VISTO_IGUAL_CERCA], i + 1):
            if k == i + 1 and r1 == r2 and corridos[k] and _activa(2589):
                continue                         # (25-dic) el que sigue de corrido no es otra imagen: no se ve el corte
            if h2 is not None and t2 != "foto" and bin(int(h1) ^ int(h2)).count("1") <= VISTO_IGUAL_BITS:
                iguales_cerca += 1
                nombres_ig.add(nombre_corto(r2))
                break
    # (mejora 354) qué tomas: el consejo las nombra para ir a verlas
    nombres_seg = sorted({nombre_corto(a) for a, b, tb, co in zip(rutas_, rutas_[1:], tapados[1:], corridos[1:])
                          if a and a == b and not tb and not (co and _activa(2589))})
    mas = max(usos, key=usos.get)
    return {"planos": n, "segundos": round(sum(durs), 1), "plano_medio_s": round(media, 2),
            "ritmo_variacion": round(var, 2), "tomas_distintas": len(usos), "mas_usada": max(usos.values()),
            "seguidas": seguidas, "nombres_seguidas": nombres_seg, "nombre_mas_usada": nombre_corto(mas),
            "iguales_cerca": iguales_cerca, "nombres_iguales": sorted(nombres_ig),
            "malos": malos, "malos_vivo": malos_vivo, "fotos": fotos, "prota": prota, "cercanos": cercanos,
            "momentos": sorted(momentos), "saltos_atras": sum(1 for a, b in zip(horas, horas[1:]) if b < a),
            "posados": posados, "racha_posados": racha_max, "claves": sorted(claves_vistas)}


def nota(zonas, fps=24.0, momentos_hay=None, estilo_medio=None, es_malo=None, claves_hay=None, cercanos_hay=False):
    """(nota 0-100, [consejos], medidas). momentos_hay: los momentos con material (para decir cuál falta);
    estilo_medio: lo que dura tu plano en medio (estilo.para) para comparar el corte. (mejora 320) claves_hay: los pasos
    del día que tiene el material (claves_en_material) y cercanos_hay: si hay tomas de los papás o los padrinos."""
    m = medidas(zonas, fps, es_malo)
    n = m.get("planos", 0)
    if not n:
        return 0, ["el plan no tiene planos"], m
    puntos, consejos = 100.0, []
    try:                                         # (mejoras 1614, 1629, 1636, 1617 y 1667) medidas de oficio, sin restar
        o = oficio(zonas, fps)
        m.update(o)
        consejos += consejos_oficio(o, n)
    except Exception:
        pass
    rep = 1.0 - m["tomas_distintas"] / float(n)
    if rep > 0.25:
        puntos -= min(20, 40 * (rep - 0.25))
        # (21-dic; REGLA de la persona, mejora 2387: «si dice 30 minutos son 30 minutos») en los largos no se aconseja
        # una versión más corta: lo que falta es material (la película ya se acorta sola hasta donde no repite)
        consejos.append("%d planos de %d tomas: se repite mucho (%s; la que más: %s, %d)"
                        % (n, m["tomas_distintas"], "falta material: más tomas del evento" if m.get("segundos", 0) >= 600
                           else "más material o versión más corta", m["nombre_mas_usada"], m["mas_usada"]))
    if m["seguidas"]:
        puntos -= min(15, 5 * m["seguidas"])
        consejos.append("%d corte(s) a la MISMA toma seguida (%s)" % (m["seguidas"], ", ".join(m["nombres_seguidas"])))
    if m.get("iguales_cerca") and _activa(355):  # (mejora 355)
        puntos -= min(10, 3 * m["iguales_cerca"])
        consejos.append("%d plano(s) que se ven casi iguales a uno de los %d de antes (%s)" % (
            m["iguales_cerca"], VISTO_IGUAL_CERCA, ", ".join(m["nombres_iguales"][:6])))
    if m["malos"]:
        puntos -= min(25, 25.0 * m["malos"] / n * 3)
        consejos.append("%d plano(s) con cuadros que la IA marcó malos (storyboard.py los dice con «MALOS»)" % m["malos"])
    if m["ritmo_variacion"] < 0.15 and n >= 8:
        puntos -= 8
        consejos.append("ritmo plano: todos los planos duran casi igual (%.1f s)" % m["plano_medio_s"])
    vids = n - m["fotos"]
    if vids and m["prota"] / float(n) < 0.25:
        puntos -= 10
        consejos.append("la protagonista sale en solo %d de %d planos" % (m["prota"], n))
    if momentos_hay:
        faltan = [x for x in momentos_hay if x not in m["momentos"]]
        if faltan:
            puntos -= min(15, 5 * len(faltan))
            consejos.append("momentos con material que no salen: %s" % ", ".join(faltan))
    if claves_hay:                               # (mejora 320) los pasos del día que tiene el material y no salen
        faltan_c = [k for k in CLAVES_HISTORIA if k in claves_hay and k not in m["claves"]]
        if faltan_c:
            puntos -= min(10, 2 * len(faltan_c))
            consejos.append("pasos del día que el material tiene y no salen: %s" % ", ".join(faltan_c))
    if cercanos_hay and not m["cercanos"] and n >= 12:
        puntos -= 3
        consejos.append("no salen los papás ni los padrinos (hay tomas de ellos)")
    if estilo_medio and m["plano_medio_s"]:
        r = m["plano_medio_s"] / float(estilo_medio)
        if r > 1.4 or r < 0.7:
            puntos -= 7
            consejos.append("el plano medio dura %.1f s y en tus videos %.1f s (Tu estilo)"
                            % (m["plano_medio_s"], estilo_medio))
    return int(round(max(0.0, puntos))), consejos, m


def texto_nota(nombre, zonas, fps=24.0, momentos_hay=None, estilo_medio=None, es_malo=None, claves_hay=None,
               cercanos_hay=False):
    """Una línea para el registro: «Nota del plan 1min: 86/100 (ritmo..., ...)»."""
    puntos, consejos, m = nota(zonas, fps, momentos_hay, estilo_medio, es_malo, claves_hay, cercanos_hay)
    return "Nota del plan %s: %d/100 (%d planos, plano medio %.1f s%s)." % (
        nombre, puntos, m.get("planos", 0), m.get("plano_medio_s", 0.0),
        "; " + "; ".join(consejos) if consejos else ": sin nada que mejorar")


def _momentos_hay():
    try:
        import analizar_material as am
        with open(am._cache_ruta(), encoding="utf-8") as f:
            items = json.load(f).get("items") or []
        cuenta = {}
        for i in items:
            if not i.get("descartar") and i.get("tipo") != "foto":
                cuenta[i.get("momento")] = cuenta.get(i.get("momento"), 0) + 1
        return [k for k, v in cuenta.items() if k and v >= 2]
    except Exception:
        return None


def _estilo_medio(seg):
    try:
        __import__("rutas")                      # pone el código en sys.path
        import estilo
        e = estilo.para(seg) or {}
        return e.get("medio")
    except Exception:
        return None


def _huella(zonas, fps):
    return [[nombre, os.path.basename((p.get("item") or {}).get("ruta") or ""), round(float(p.get("ini") or 0), 1),
             round(p.get("dur_f", 0) / float(fps), 2)] for nombre, p in _piezas(zonas)]


def _lista_corta(xs, tope=8):
    xs = sorted(xs)
    return ", ".join(xs[:tope]) + (" y %d más" % (len(xs) - tope) if len(xs) > tope else "")


def cambios(nombre, zonas, fps=24.0, guardar=True):
    """(15-dic, mejora 399 de las 200) Al rearmar: qué cambió en la línea «nombre» respecto a su armado anterior
    («12 de 35 planos iguales; entran 023, 041; salen 016»); None la primera vez. Guarda el plan de hoy para la próxima
    (DATOS/analisis/planes_anteriores)."""
    import re
    import rutas
    ruta = os.path.join(rutas.ANALISIS, "planes_anteriores", re.sub(r'[\\/:*?"<>|]+', "_", nombre) + ".json")
    hoy = _huella(zonas, fps)
    antes = None
    try:
        with open(ruta, encoding="utf-8") as f:
            antes = json.load(f).get("plan")
    except (OSError, ValueError):
        antes = None
    if guardar:
        try:
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(ruta + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"plan": hoy}, f, ensure_ascii=False)
            os.replace(ruta + ".tmp", ruta)
        except OSError:
            pass
    if not antes:
        return None
    if antes == hoy:
        return "%s: el mismo plan que el armado anterior." % nombre
    iguales = sum(1 for x in hoy if any(x[1] == y[1] and abs(float(x[2]) - float(y[2])) < 0.5 for y in antes))
    ta, tb = {x[1] for x in antes if x[1]}, {x[1] for x in hoy if x[1]}
    txt = "%s, respecto al armado anterior: %d de %d planos iguales" % (nombre, iguales, len(hoy))
    if len(hoy) != len(antes):
        txt += " (antes %d)" % len(antes)
    entran, salen = {nombre_corto(t) for t in tb - ta}, {nombre_corto(t) for t in ta - tb}
    if entran:
        txt += "; entran %s" % _lista_corta(entran)
    if salen:
        txt += "; salen %s" % _lista_corta(salen)
    return txt + "."


def _claves_hay(o):
    """(21-dic) Los pasos del día que tiene el material, contados como en el armado (build_trailers, al dejar la nota en
    el registro): en 1 y 3 min solo los videos; en 15/30/45 también las fotos; en la película, lo que un video enseña
    (claves_en_video). Antes la prueba en seco no los contaba: un paso que faltaba no bajaba la nota."""
    import storyboard
    g = getattr(storyboard.planear, "g", None) or {}
    plan = g.get("PLAN")
    if plan is None:
        return None
    try:
        if o.version == g.get("PELICULA") and "claves_en_video" in g and _activa(2513):
            return g["claves_en_video"](plan)
        return claves_en_material(list(plan.vids) + (list(plan.fotos) if plan.es_largo() else []), o.tipo)
    except Exception:
        return None


def _dorado(nombre):
    import rutas
    return os.path.join(rutas.DATOS, "pruebas", "planes_dorados", nombre + ".json")


def main():
    import argparse
    a = argparse.ArgumentParser()
    a.add_argument("que", choices=["nota", "guardar", "comparar"])
    a.add_argument("version")
    a.add_argument("nombre", nargs="?", default="")
    a.add_argument("--vertical", action="store_true")
    a.add_argument("--tipo", default="xv")
    a.add_argument("--fps", type=float, default=24.0)
    # (mejora 98) topes para una prueba automática: «--tope malos=0 --tope racha_posados=3» devuelve 1 si se pasan
    a.add_argument("--tope", action="append", default=[], metavar="MEDIDA=MAX")
    o = a.parse_args()
    sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "herramientas"))
    import storyboard
    planes = storyboard.planear(o.version, "vertical" if o.vertical else "horizontal", "", o.tipo)
    if not planes:
        print("sin plan")
        return 1
    zonas = planes[0][3]
    seg = sum(p.get("dur_f", 0) for _, p in _piezas(zonas)) / o.fps
    puntos, consejos, m = nota(zonas, o.fps, _momentos_hay(), _estilo_medio(seg), claves_hay=_claves_hay(o))
    if o.que == "nota":
        print("NOTA %d/100" % puntos)
        print(json.dumps(m, ensure_ascii=False))
        for c in consejos:
            print(" - " + c)
        pasados = []
        for t in o.tope:
            k, _, v = t.partition("=")
            try:
                if float(m.get(k.strip()) or 0) > float(v):
                    pasados.append("%s = %s (tope %s)" % (k.strip(), m.get(k.strip()), v))
            except ValueError:
                pasados.append("tope mal escrito: %s" % t)
        for x in pasados:
            print("FALLA: " + x)
        return 1 if pasados else 0
    if not o.nombre:
        print("falta el NOMBRE del plan dorado")
        return 1
    ruta = _dorado(o.nombre + "_" + o.version + ("_v" if o.vertical else ""))
    hoy = {"nota": puntos, "medidas": m, "plan": _huella(zonas, o.fps)}
    if o.que == "guardar":
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(hoy, f, ensure_ascii=False, indent=1)
        print("dorado guardado: %s (nota %d, %d planos)" % (ruta, puntos, m.get("planos", 0)))
        return 0
    try:
        with open(ruta, encoding="utf-8") as f:
            antes = json.load(f)
    except OSError:
        print("no hay dorado %s: primero «guardar»" % ruta)
        return 1
    a_, b_ = antes["plan"], hoy["plan"]
    iguales = sum(1 for x, y in zip(a_, b_) if x == y)
    print("NOTA %d -> %d | planos %d -> %d | iguales en su sitio %d" % (antes["nota"], puntos, len(a_), len(b_), iguales))
    for k in sorted(set(antes["medidas"]) | set(m)):
        x, y = antes["medidas"].get(k), m.get(k)
        if x != y:
            print("  %-16s %s -> %s" % (k, x, y))
    for i, (x, y) in enumerate(zip(a_, b_)):
        if x != y:
            print("  plano %3d: %s  ->  %s" % (i + 1, " ".join(map(str, x)), " ".join(map(str, y))))
    return 0


if __name__ == "__main__":
    sys.exit(main())

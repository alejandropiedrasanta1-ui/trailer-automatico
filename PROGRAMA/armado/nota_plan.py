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


def medidas(zonas, fps=24.0, es_malo=None):
    """es_malo(item, instante): si ese cuadro de la IA no sirve (el armado pasa el suyo: Planificador.malo_ia, que
    además da por buena la pista de baile en tripie, más la gente delante); sin él, _malo_ia."""
    durs, rutas_, fotos, malos, prota, cercanos, momentos = [], [], 0, 0, 0, 0, set()
    horas, posados, racha, racha_max = [], 0, 0, 0
    for _, p in _piezas(zonas):
        it = p.get("item") or {}
        d = p.get("dur_f", 0) / float(fps)
        if d <= 0:
            continue
        durs.append(d)
        rutas_.append(it.get("ruta") or "")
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
    seguidas = sum(1 for a, b in zip(rutas_, rutas_[1:]) if a and a == b)
    return {"planos": n, "segundos": round(sum(durs), 1), "plano_medio_s": round(media, 2),
            "ritmo_variacion": round(var, 2), "tomas_distintas": len(usos), "mas_usada": max(usos.values()),
            "seguidas": seguidas, "malos": malos, "fotos": fotos, "prota": prota, "cercanos": cercanos,
            "momentos": sorted(momentos), "saltos_atras": sum(1 for a, b in zip(horas, horas[1:]) if b < a),
            "posados": posados, "racha_posados": racha_max}


def nota(zonas, fps=24.0, momentos_hay=None, estilo_medio=None, es_malo=None):
    """(nota 0-100, [consejos], medidas). momentos_hay: los momentos con material (para decir cuál falta);
    estilo_medio: lo que dura tu plano en medio (estilo.para) para comparar el corte."""
    m = medidas(zonas, fps, es_malo)
    n = m.get("planos", 0)
    if not n:
        return 0, ["el plan no tiene planos"], m
    puntos, consejos = 100.0, []
    rep = 1.0 - m["tomas_distintas"] / float(n)
    if rep > 0.25:
        puntos -= min(20, 40 * (rep - 0.25))
        consejos.append("%d planos de %d tomas: se repite mucho (más material o versión más corta)"
                        % (n, m["tomas_distintas"]))
    if m["seguidas"]:
        puntos -= min(15, 5 * m["seguidas"])
        consejos.append("%d corte(s) a la MISMA toma seguida" % m["seguidas"])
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
    if estilo_medio and m["plano_medio_s"]:
        r = m["plano_medio_s"] / float(estilo_medio)
        if r > 1.4 or r < 0.7:
            puntos -= 7
            consejos.append("el plano medio dura %.1f s y en tus videos %.1f s (Tu estilo)"
                            % (m["plano_medio_s"], estilo_medio))
    return int(round(max(0.0, puntos))), consejos, m


def texto_nota(nombre, zonas, fps=24.0, momentos_hay=None, estilo_medio=None, es_malo=None):
    """Una línea para el registro: «Nota del plan 1min: 86/100 (ritmo..., ...)»."""
    puntos, consejos, m = nota(zonas, fps, momentos_hay, estilo_medio, es_malo)
    return "Nota del plan %s: %d/100 (%d planos, plano medio %.1f s%s)." % (
        nombre, puntos, m.get("planos", 0), m.get("plano_medio_s", 0.0),
        "; " + "; ".join(consejos) if consejos else ": sin nada que mejorar")


def _momentos_hay():
    try:
        import analizar_material as am
        import rutas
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
        import rutas  # noqa: F401
        import estilo
        e = estilo.para(seg) or {}
        return e.get("medio")
    except Exception:
        return None


def _huella(zonas, fps):
    return [[nombre, os.path.basename((p.get("item") or {}).get("ruta") or ""), round(float(p.get("ini") or 0), 1),
             round(p.get("dur_f", 0) / float(fps), 2)] for nombre, p in _piezas(zonas)]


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
    puntos, consejos, m = nota(zonas, o.fps, _momentos_hay(), _estilo_medio(seg))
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

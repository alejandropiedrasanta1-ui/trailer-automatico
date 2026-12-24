# -*- coding: utf-8 -*-
"""banco_ia.py - Banco de pruebas fijo de la IA grande (8-dic-2026, mejoras 95 y 33).

Cada cambio en lo que mira la IA grande (menos cuadros, otra pregunta, otro formato) se mide contra LAS MISMAS tomas:
cuánto tarda y si contesta lo mismo. Sin esto no se sabe si «más rápido» salió «peor».

    python PROGRAMA/herramientas/banco_ia.py elegir [20]        elige las tomas del evento analizado (una vez) y guarda
                                                                 lo que la IA contestó de cada una: la REFERENCIA
    python PROGRAMA/herramientas/banco_ia.py correr <nombre> [VAR=valor ...]
                                                                 pregunta otra vez con el código de hoy (y esas
                                                                 variables) y guarda tiempos y respuestas
    python PROGRAMA/herramientas/banco_ia.py comparar <a> [<b>]  <a> contra <b> (sin <b>: contra la referencia)
    python PROGRAMA/herramientas/banco_ia.py lista               las corridas guardadas
    python PROGRAMA/herramientas/banco_ia.py juzgar [<a> <b> …]  cada corrida (sin nombres: todas) contra la VERDAD:
                                                                 lo que alguien vio mirando las tomas (verdad.json).
                                                                 No usa la tarjeta
    python PROGRAMA/herramientas/banco_ia.py guardado <nombre> <carpeta del material>
                                                                 hace una corrida con lo que el análisis del evento
                                                                 tiene GUARDADO hoy (sin tarjeta), para juzgarla

«comparar» mide si dos respuestas COINCIDEN, y eso no dice cuál acierta (18-dic: la Gemma de hoy coincidía con su
propia referencia menos que Qwen). «juzgar» mide si ACIERTAN, y sobre todo los dos errores que cuestan: dar por mala
una toma que sirve (se pierde) y dar por buena entera una que trae un tramo al piso o tapado (entra basura).

Queda en DATOS/banco_ia. Usa la tarjeta (~9,5 GB): nunca con un armado o un render en marcha. No toca el análisis
guardado del evento (lo analizado no se vuelve a analizar): las respuestas del banco viven aparte.
"""
import inspect
import json
import os
import re
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
os.environ.setdefault("TRAILER_LIBERAR", "0")
import rutas  # noqa: E402  (pone el código del programa en sys.path)

CAMPOS = ("veredicto", "mala", "fase", "papel", "quien", "plano", "camara")


def _carpeta():
    d = os.path.join(rutas.DATOS, "banco_ia")
    os.makedirs(d, exist_ok=True)
    return d


def _leer(nombre):
    with open(os.path.join(_carpeta(), nombre + ".json"), encoding="utf-8") as f:
        return json.load(f)


def _guardar(nombre, d):
    ruta = os.path.join(_carpeta(), nombre + ".json")
    with open(ruta + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(ruta + ".tmp", ruta)
    return ruta


def _repartidas(lista, n):
    """n de la lista (ya ordenada), repartidas de punta a punta."""
    if n <= 0 or not lista:
        return []
    if len(lista) <= n:
        return list(lista)
    return [lista[int(round(k * (len(lista) - 1) / float(max(1, n - 1))))] for k in range(n)]


def elegir(n=20):
    import analizar_material as am
    import motor
    with open(am._cache_ruta(), encoding="utf-8") as f:
        j = json.load(f)
    tipo = motor.leer_estado().get("tipo_evento", "xv")
    videos = [it for it in (j.get("items") or []) if it.get("tipo") != "foto" and not it.get("error")
              and float(it.get("dur") or 0) >= 1.0 and isinstance((it.get("ia") or {}).get("detalle"), dict)
              and os.path.isfile(it.get("ruta") or "")]
    if not videos:
        print("No hay tomas con el pase de detalle guardado: primero se analiza el evento.")
        return 1
    por = {}
    for it in sorted(videos, key=lambda x: float(x.get("dur") or 0)):
        por.setdefault(it["ia"]["detalle"].get("veredicto") or "?", []).append(it)
    cuota = {"mala": max(2, n // 5), "recortar": max(3, n // 4)}
    elegidas = []
    for v in ("mala", "recortar"):
        elegidas += _repartidas(por.get(v) or [], cuota[v])
    resto = [it for v, l in por.items() if v not in ("mala", "recortar") for it in l]
    resto.sort(key=lambda x: float(x.get("dur") or 0))
    elegidas += _repartidas(resto, n - len(elegidas))
    notas, oyen = {}, {}
    try:
        import receta
        notas = receta.notas_tecnicas(videos, tipo)
    except Exception as ex:
        print("sin notas técnicas:", ex)
    try:
        import escenas_ia
        voces = escenas_ia.leer_cache() or {}
        for it in elegidas:
            v = voces.get(am._clave(it["ruta"])) or {}
            trozos = sorted(((float(x.get("ini") or 0), float(x.get("fin") or 0), str(x.get("texto") or "").strip(),
                              str(x.get("tipo") or "").lower())
                             for x in (v.get("pasajes") or []) + (v.get("cortos") or []) if x.get("texto")),
                            key=lambda x: x[0])
            if trozos:
                oyen[it["ruta"]] = " ".join("de %d a %d s%s: «%s»" % (a, b, " (%s)" % t if t else "", tx[:140])
                                            for a, b, tx, t in trozos[:4])
    except Exception as ex:
        print("sin lo que se oye:", ex)
    momentos = getattr(motor, "MOMENTO_NOMBRE", {})
    orden = sorted(videos, key=lambda x: (str(x.get("hora") or ""), os.path.basename(x.get("ruta") or "")))
    pos = {it["ruta"]: k for k, it in enumerate(orden)}

    def que(it):
        return str((it.get("ia") or {}).get("escena") or "")
    tomas = []
    for it in elegidas:
        k = pos[it["ruta"]]
        tomas.append({"ruta": it["ruta"], "dur": float(it.get("dur") or 0), "nota": notas.get(it["ruta"], ""),
                      "oye": oyen.get(it["ruta"], ""),
                      "momento": str(momentos.get(it.get("momento"), it.get("momento") or "")).lower(),
                      "antes": que(orden[k - 1]) if k > 0 else "", "despues": que(orden[k + 1]) if k + 1 < len(orden) else "",
                      "cambios": _cambios(it), "ref": it["ia"]["detalle"],
                      "instantes": [list(x) for x in (it["ia"].get("instantes") or [])]})
    ruta = _guardar("banco", {"tipo": tipo, "hecho": time.strftime("%Y-%m-%d %H:%M"), "tomas": tomas})
    cuenta = {}
    for t in tomas:
        cuenta[t["ref"].get("veredicto")] = cuenta.get(t["ref"].get("veredicto"), 0) + 1
    print("Banco: %d tomas (%s), de %.1f a %.0f s, %.0f s en total -> %s" % (
        len(tomas), ", ".join("%s %d" % kv for kv in sorted(cuenta.items(), key=str)),
        min(t["dur"] for t in tomas), max(t["dur"] for t in tomas), sum(t["dur"] for t in tomas), ruta))
    return 0


def _cambios(it):
    """Los segundos donde la toma CAMBIA según las medidas guardadas (para la mejora 9), o []."""
    try:
        import vision_ia
        f = getattr(vision_ia, "cambios_de", None)
        return [round(float(x), 2) for x in f(it)] if f else []
    except Exception:
        return []


def _hallar(tomas):
    """(22-dic, VISTO: el armado le cambia el nombre a cada archivo y el banco preguntaba por 20 que ya no estaban: «0 de
    20 tomas en 1 s») t["abre"] = dónde está HOY cada toma del banco: la del material analizado que dura lo mismo. En
    las respuestas sigue el nombre de cuando se eligió (con él se busca su verdad)."""
    import analizar_material as am
    try:
        with open(am._cache_ruta(), encoding="utf-8") as f:
            hoy = [i for i in json.load(f).get("items") or [] if i.get("tipo") in ("video", "dron")]
    except (OSError, ValueError):
        hoy = []
    for t in tomas:
        t["abre"] = t["ruta"]
        if not os.path.exists(t["ruta"]):
            iguales = [i for i in hoy if abs(float(i.get("dur") or 0.0) - float(t["dur"])) < 0.02]
            if len(iguales) > 1:
                iguales = [i for i in iguales if _clave_toma(i["ruta"]) == _clave_toma(t["ruta"])]
            if len(iguales) == 1:
                t["abre"] = iguales[0]["ruta"]
    faltan = [_clave_toma(t["ruta"]) for t in tomas if not os.path.exists(t["abre"])]
    if faltan:
        print("No están (¿el material se movió o se analizó otro evento?): %s" % ", ".join(faltan))
    return [t for t in tomas if os.path.exists(t["abre"])]


def correr(nombre, variables):
    for v in variables:
        if "=" in v:
            k, x = v.split("=", 1)
            os.environ[k] = x
    import vision_ia
    banco = _leer("banco")
    tomas, tipo = _hallar(banco["tomas"]), banco.get("tipo", "xv")
    if not tomas:
        return 1
    acepta = set(inspect.signature(vision_ia.detalle).parameters)
    from concurrent.futures import ThreadPoolExecutor
    t0 = time.time()
    res = [None] * len(tomas)
    seg = [0.0] * len(tomas)
    vision_ia.modelo(print)                       # la IA grande que ve todo (el servidor de siempre)
    if not vision_ia.grande():
        print("La IA grande no es la que encendió (¿tarjeta ocupada?): no se mide.")
        return 1
    # 1) la revisión cuadro por cuadro (un cuadro cada 3 s, una pregunta por cuadro): lo más largo del análisis
    solo = os.environ.get("BANCO_SOLO", "")      # «instantes» o «detalle»: solo esa mitad (para probar rápido)
    cortas, n_c = [], 0                          # unas 80 preguntas: se compara el tiempo POR cuadro
    for t in ([] if solo == "detalle" else tomas):
        if t["dur"] <= 90.0 and t.get("instantes") and n_c < int(os.environ.get("BANCO_CUADROS", "80")):
            cortas.append(t)
            n_c += len(t["instantes"])
    carga = time.time() - t0
    t_i = time.time()
    inst = []
    with ThreadPoolExecutor(vision_ia.TOMAS_A_LA_VEZ) as ex:      # como el análisis (_instantes_en_pozo)
        inst = list(ex.map(lambda t: vision_ia.instantes(t["abre"], t["dur"], None), cortas))
    total_i = time.time() - t_i
    n_i = sum(len(x or []) for x in inst)
    igual_i = total_c = 0
    for t, x in zip(cortas, inst):
        viejo = {round(float(c[0]), 1): c for c in t["instantes"] if len(c) >= 3 and c[2] is not None}
        for c in x or []:
            v = viejo.get(round(float(c[0]), 1))
            if v is not None and c[2] is not None:
                total_c += 1
                igual_i += bool(v[2]) == bool(c[2])
    print("cuadro por cuadro: %d cuadros de %d tomas en %.0f s (%.2f s por cuadro); sirve / no sirve igual que la "
          "referencia en %d de %d" % (n_i, len(cortas), total_i, total_i / max(1, n_i), igual_i, total_c))
    try:
        v = vision_ia._pedir_uno("/api/version", timeout=3.0, base=vision_ia.url_gemma())
        print("  servidor tras el cuadro por cuadro: leer %.0f s, escribir %.0f s, %d pasos en %d lotes (%.0f ms por paso), "
              "%.0f casillas por pregunta, memoria %.1f GB en uso / %.1f apartada / %.1f de pico, lote %s, atención %s" % (
                  v.get("t_leer", 0), v.get("t_escribir", 0), v.get("pasos", 0), v.get("lotes", 0),
                  1000.0 * v.get("t_escribir", 0) / max(1, v.get("pasos", 0)),
                  v.get("casillas", 0) / float(max(1, v.get("juntas", 0) + v.get("solas", 0))),
                  v.get("mem_en_uso", 0), v.get("mem_apartada", 0), v.get("mem_pico", 0), v.get("lote"), v.get("atencion")))
    except Exception as ex:
        print("  (sin datos del servidor: %s)" % ex)
    if solo == "instantes":
        tomas = []
    with vision_ia._Servidor12b(print) as url:
        if not url:
            print("La IA grande no encendió (¿tarjeta ocupada?): no se mide.")
            return 1
        t1 = time.time()

        def ver(k):
            t = tomas[k]
            extra = {c: t.get(c) for c in ("antes", "despues", "cambios") if c in acepta}
            a = time.time()
            r = vision_ia.detalle(t["abre"], t["dur"], None, tipo, base=url, nota=t.get("nota", ""),
                                  oye=t.get("oye", ""), momento=t.get("momento", ""), **extra)
            seg[k] = time.time() - a
            res[k] = r if isinstance(r, dict) else None
        with ThreadPoolExecutor(vision_ia.DETALLE_A_LA_VEZ_12B) as ex:
            list(ex.map(ver, range(len(tomas))))
        total = time.time() - t1
        memoria = None
        try:
            v = vision_ia._pedir_uno("/api/version", timeout=3.0, base=url)
            memoria = {k: x for k, x in v.items() if isinstance(x, (int, float)) and not isinstance(x, bool)}
        except Exception:
            pass
    d = {"nombre": nombre, "hecho": time.strftime("%Y-%m-%d %H:%M"), "variables": variables, "carga_s": round(carga, 1),
         "total_s": round(total, 1), "memoria": memoria,
         "instantes": {"cuadros": n_i, "s": round(total_i, 1), "igual": igual_i, "comparados": total_c},
         "tomas": [{"ruta": t["ruta"], "dur": t["dur"], "s": round(s, 2), "r": r} for t, s, r in zip(tomas, seg, res)]}
    _guardar("corrida_" + nombre, d)
    hechas = sum(1 for r in res if r)
    cuadros = sum(len(r.get("cuadros") or []) for r in res if r)
    print("%s: %d de %d tomas en %.0f s (%.1f s por toma, %d cuadros, %.2f s por cuadro; carga %.0f s)%s" % (
        nombre, hechas, len(tomas), total, total / max(1, len(tomas)), cuadros, total / max(1, cuadros), carga,
        " | memoria %s" % memoria if memoria else ""))
    comparar(nombre, None)
    return 0


def _malos(r, dur):
    """La parte de los cuadros que la IA da por mala (0-1)."""
    c = r.get("cuadros") or []
    return sum(1 for _t, e in c if e != "bien") / float(max(1, len(c)))


def comparar(a, b=None):
    banco = _leer("banco")
    ca = _leer("corrida_" + a)
    ra = {t["ruta"]: t["r"] for t in ca["tomas"]}
    if b:
        cb = _leer("corrida_" + b)
        rb = {t["ruta"]: t["r"] for t in cb["tomas"]}
        nb, tb = b, cb.get("total_s")
    else:
        rb = {t["ruta"]: t["ref"] for t in banco["tomas"]}
        nb, tb = "referencia", None
    n = igual = 0
    por = {c: 0 for c in CAMPOS}
    emo = puntas = malos = 0
    distintas = []
    for t in banco["tomas"]:
        x, y = ra.get(t["ruta"]), rb.get(t["ruta"])
        if not x or not y:
            continue
        n += 1
        dif = [c for c in CAMPOS if x.get(c) != y.get(c)]
        for c in CAMPOS:
            por[c] += c not in dif
        emo += abs(int(x.get("emocion") or 0) - int(y.get("emocion") or 0)) <= 1
        puntas += abs(float(x.get("ini_s") or 0) - float(y.get("ini_s") or 0)) <= 1.0 and \
            abs(float(x.get("fin_s") or 0) - float(y.get("fin_s") or 0)) <= 1.0
        malos += abs(_malos(x, t["dur"]) - _malos(y, t["dur"])) <= 0.2
        igual += not dif
        if "veredicto" in dif or "mala" in dif:
            distintas.append("  %s (%.0f s): %s -> %s | %s" % (
                os.path.basename(t["ruta"])[:22], t["dur"], y.get("veredicto"), x.get("veredicto"),
                str(x.get("que_pasa") or "")[:90]))
    if not n:
        print("Nada que comparar.")
        return 1
    print("%s contra %s (%d tomas)%s:" % (a, nb, n, " | %.0f s contra %.0f s (%+.0f %%)" % (
        ca["total_s"], tb, 100.0 * (ca["total_s"] - tb) / tb) if tb else ""))
    print("  " + " · ".join("%s %d/%d" % (c, por[c], n) for c in CAMPOS))
    print("  emoción ±1: %d/%d · puntas (ini/fin ±1 s): %d/%d · parte mala ±20 %%: %d/%d · todo igual: %d/%d" % (
        emo, n, puntas, n, malos, n, igual, n))
    for d in distintas[:12]:
        print(d)
    return 0


def lista():
    for f in sorted(os.listdir(_carpeta())):
        if f.startswith("corrida_"):
            d = _leer(f[:-5])
            print("%-22s %s  %5.0f s  %s" % (d.get("nombre"), d.get("hecho"), d.get("total_s") or 0,
                                           " ".join(d.get("variables") or [])))
    return 0


# ------------------------------------------------------------------------------------------- contra la VERDAD
# (21-dic, la persona: «sigue mejorando las IA locales») verdad.json, junto al banco: de cada toma, lo que VALE en cada
# campo (un valor o varios) según alguien que la miró, y «basura»: trae un tramo que no sirve (al piso, al techo,
# tapado). Las tomas se reconocen por su comienzo («VIDEO HORIZONTAL 034») y su duración, no por la ruta: el programa
# renombra el archivo con lo que ve y la carpeta se mueve.
VERDAD = ("veredicto", "fase", "quien", "plano", "camara")


def _clave_toma(ruta):
    m = re.match(r"((?:VIDEO \w+|DRON|\w+) \d{3})", os.path.basename(ruta))
    return m.group(1) if m else os.path.basename(ruta)[:24]


def _vale(dicho, vale):
    """True/False si lo que dijo la IA está entre lo que vale; None si de ese campo no hay verdad (no se cuenta)."""
    if vale is None:
        return None
    return dicho in (vale if isinstance(vale, list) else [vale])


def juzgar(nombres=()):
    try:
        verdad = _leer("verdad")
    except OSError:
        print("No hay verdad.json en %s: alguien tiene que mirar las tomas del banco y escribirla." % _carpeta())
        return 1
    banco = _leer("banco")
    de = {(v["clave"], round(float(v["dur"]))): v for v in verdad["tomas"]}
    nombres = list(nombres) or sorted(f[8:-5] for f in os.listdir(_carpeta()) if f.startswith("corrida_"))
    filas = [("referencia", None, {t["ruta"]: (t["ref"], t["dur"]) for t in banco["tomas"]})]
    for n in nombres:
        c = _leer("corrida_" + n)
        filas.append((n, c.get("total_s"), {t["ruta"]: (t["r"], t["dur"]) for t in c["tomas"]}))
    print("Verdad: %s (%s), %d tomas." % (verdad.get("quien", "?"), verdad.get("hecho", "?"), len(de)))
    print("%-14s %s  tira buenas  deja basura  segundos" % ("", "  ".join("%-9s" % c for c in VERDAD)))
    for nombre, total, resp in filas:
        bien, hay = {c: 0 for c in VERDAD}, {c: 0 for c in VERDAD}
        tira, deja, n_basura, n_sirven = [], [], 0, 0
        for ruta, (r, dur) in resp.items():
            v = de.get((_clave_toma(ruta), round(float(dur))))
            if not v or not r:
                continue
            for c in VERDAD:
                ok = _vale(r.get(c), v.get(c))
                if ok is not None:
                    hay[c] += 1
                    bien[c] += ok
            corto = _clave_toma(ruta).split()[-1]
            if "mala" not in (v["veredicto"] if isinstance(v["veredicto"], list) else [v["veredicto"]]):
                n_sirven += 1
                if r.get("veredicto") == "mala" or r.get("mala"):
                    tira.append(corto)
            if v.get("basura"):                    # la deja pasar si la da por buena Y no marca ningún cuadro malo
                n_basura += 1                      # (con cuadros malos el programa ya saca los tramos que sirven)
                if r.get("veredicto") == "buena" and _malos(r, dur) < 0.1:
                    deja.append(corto)
        print("%-14s %s  %-11s  %-11s  %s" % (
            nombre[:14], "  ".join("%-9s" % ("%d/%d" % (bien[c], hay[c])) for c in VERDAD),
            "%d/%d" % (len(tira), n_sirven), "%d/%d" % (len(deja), n_basura), ("%.0f" % total) if total else "-"))
        if tira or deja:
            print("%-14s   tira: %s · deja pasar: %s" % ("", " ".join(tira) or "-", " ".join(deja) or "-"))
    return 0


def guardado(nombre, carpeta):
    """(21-dic) Una «corrida» SIN tarjeta: lo que el análisis del evento tiene GUARDADO hoy de las tomas del banco (las
    bóvedas `.trailer/analisis.json` que el programa deja junto al material, bajo `carpeta`). Es lo que el programa de
    verdad contestó, con el código y las preguntas del día en que analizó: se juzga como cualquier otra corrida."""
    banco = _leer("banco")
    hay = {}
    for raiz, dirs, archivos in os.walk(carpeta):
        if os.path.basename(raiz) == ".trailer" and "analisis.json" in archivos:
            with open(os.path.join(raiz, "analisis.json"), encoding="utf-8") as f:
                for it in (json.load(f).get("cache") or {}).values():
                    if isinstance(it, dict) and it.get("nombre") and it.get("dur"):
                        hay[(_clave_toma(it["nombre"]), round(float(it["dur"])))] = it
    tomas, faltan = [], []
    for t in banco["tomas"]:
        it = hay.get((_clave_toma(t["ruta"]), round(float(t["dur"]))))
        ia = (it or {}).get("ia") or {}
        if not ia.get("detalle"):
            faltan.append(_clave_toma(t["ruta"]))
            continue
        r = dict(ia["detalle"])
        r.update({"util": ia.get("util"), "belleza": ia.get("belleza"), "escena": ia.get("escena"),
                  "nombre_hoy": it["nombre"], "ia": ia.get("modelo")})
        tomas.append({"ruta": t["ruta"], "dur": t["dur"], "s": None, "r": r})
    if not tomas:
        print("En %s no hay ninguna bóveda con las tomas del banco." % carpeta)
        return 1
    ruta = _guardar("corrida_" + nombre, {"nombre": nombre, "hecho": time.strftime("%Y-%m-%d %H:%M"),
                                          "variables": ["guardado en " + carpeta], "total_s": None, "tomas": tomas})
    print("%s: %d tomas de lo guardado%s" % (ruta, len(tomas), (" · faltan: " + ", ".join(faltan)) if faltan else ""))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("elegir", "correr", "comparar", "lista", "juzgar", "guardado") or (
            a[0] in ("correr", "comparar") and len(a) < 2):
        print(__doc__)
        sys.exit(1)
    if a[0] == "juzgar":
        sys.exit(juzgar(a[1:]))
    if a[0] == "guardado":
        sys.exit(guardado(a[1], a[2]) if len(a) > 2 else (print(__doc__) or 1))
    if a[0] == "elegir":
        sys.exit(elegir(int(a[1]) if len(a) > 1 else 20))
    if a[0] == "correr":
        sys.exit(correr(a[1], a[2:]))
    if a[0] == "comparar":
        sys.exit(comparar(a[1], a[2] if len(a) > 2 else None))
    sys.exit(lista())

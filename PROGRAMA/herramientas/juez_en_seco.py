# -*- coding: utf-8 -*-
"""juez_en_seco.py "<PLANTILLA>" [--datos <carpeta>] [--tipo xv] [--copia <armar_ref.py>] [--planos <salida.json>]
[--diag N] [--tabla] [--todo]

(22-dic) El juez del TRÁILER (armar_ref.el_juez_repasa) en seco y SIN tarjeta: arma el plan de una plantilla
(armar_ref.elegir_tomas) con el material ya analizado y dice qué planos da por malos, qué recambios prueba (otro trozo,
otra toma) y cuáles se quedan. Al final, cuántos recambios se ven como un plano de los 3 de cada lado (2607). Solo lee: ni
escribe material.json, ni los usos, ni la memoria del juez, ni toca DaVinci. Tarda unos 40 s (a los 280 s se corta solo; otro
tope, CORTE_S). Para ver recambios en un evento ya juzgado, TRAILER_MEJORA_2654=0: el plan no sabe lo que el juez ya vio.

  --datos   carpeta DATOS de la que leer (la del instalado: %LOCALAPPDATA%\\TrailerAutomatico); sin ella, la del código
  --tipo    xv, boda… (sin él, el del análisis guardado)
  --copia   otro armar_ref.py que probar (su carpeta va primero: un juez_plan.py al lado también se carga)
  --planos  guarda el plan final [{ruta, ini, dur, tipo}] para hacer una hoja de cuadros
  --diag N  por qué cada toma del momento del plano N no entra como recambio
  --tabla   las tomas por momento, con sus usos
  --todo    todo lo que dice el armado, no solo el juez

OJO: el juez de cuadros trabaja solo de MEMORIA (juez_cuadros.json): un recambio que nunca miró «pasa»; en el armado de
verdad lo mira la IA, así que el seco es optimista con los recambios nuevos. Una plantilla sin calcar da «0 planos»."""
import os, sys, io, copy, json, faulthandler
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")          # nunca la tarjeta: se puede correr con un armado en marcha
os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)   # por debajo de lo normal
    except Exception:
        pass
_a = sys.argv[1:]
if not _a or _a[0].startswith("-"):
    sys.exit(__doc__)


def _op(nombre, con_valor=True):
    if nombre not in _a:
        return None
    i = _a.index(nombre)
    return (_a[i + 1] if i + 1 < len(_a) else None) if con_valor else "1"


que = _a[0]
raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
datos = _op("--datos")
for _env, _v in (("TIPO", _op("--tipo")), ("AR_COPIA", _op("--copia")), ("PLANOS_JSON", _op("--planos")),
                 ("DIAG_I", _op("--diag")), ("TABLA", _op("--tabla", False)), ("DICHO", _op("--todo", False))):
    if _v:
        os.environ[_env] = _v
faulthandler.dump_traceback_later(int(os.environ.get("CORTE_S", "280")), exit=True)
if datos:
    os.environ["TRAILER_DATOS"] = datos
os.environ.update(TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_LIBERAR="0", TRAILER_SIN_CALCAR="1")
for c in ("nucleo", "analisis", "armado", "herramientas"):
    sys.path.insert(0, os.path.join(raiz, "PROGRAMA", c))
if os.environ.get("AR_COPIA"):
    sys.path.insert(0, os.path.dirname(os.environ["AR_COPIA"]))
real = sys.stdout
real.reconfigure(encoding="utf-8", errors="replace")
import florence; florence.SIN_TRADUCIR['si'] = True
import plantilla_ref
sys.stdout = io.TextIOWrapper(open(os.devnull, "wb"), encoding="utf-8", errors="replace")
import armar_ref, juez_plan, probar_en_seco
# (24-dic, VISTO: tras medir dos plantillas, usos_plantillas.json y la memoria del juez de esos datos habían cambiado) de verdad
# solo lee: ni los usos de cada plantilla, ni lo que el juez mide de paso (con --datos pueden ser los de la persona)
armar_ref.anotar_usos = lambda *a, **k: None
for _f in ("_guardar_memoria", "_guardar_fotos", "_guardar_duenos"):
    setattr(juez_plan, _f, lambda *a, **k: None)
real.write("armar_ref de %s\n" % armar_ref.__file__)
def corto(it):
    import re
    b = os.path.basename((it or {}).get("ruta") or "")
    m = re.search(r"(DRON |VIDEO \w+ )?(\d{3})", b)
    return (("D" if "DRON" in b else "") + m.group(2)) if m else b[:12]
traza, juicios = [], []
_mira0, _otra0 = armar_ref._el_juez_mira, armar_ref._otra_de_su_momento
def _mira(r, juicio, limpio, *a, **k):
    elegidas = next(x for x in a if isinstance(x, list))
    antes = list(elegidas)
    def juicio2(it, ini, dur):
        v = juicio(it, ini, dur)
        juicios.append((corto(it), round(float(ini), 1), round(float(dur), 1), bool(v["malo"]), (v["seguros"] or v["dudas"])[:2]))
        return v
    out = _mira0(r, juicio2, limpio, *a, **k)
    t = 0.0
    for i, (e0, e1) in enumerate(zip(antes, elegidas)):
        d = float(e0[2] or 0.0)
        if e0 != e1:
            traza.append("  CAMBIA  L %6.1f  %s@%.1f -> %s@%.1f  (%.1f s)" % (t, corto(e0[0]), float(e0[1] or 0), corto(e1[0]), float(e1[1] or 0), d))
        t += d
    return out
_diag_hecho = set()
def _diag(plan, elegidas, i, piezas, vistos, momento_de, fotos, cronologico, vertical, piso, hg):
    A = armar_ref
    it, ini, dur = elegidas[i]; it = it or {}; dur = float(dur or 0)
    m = momento_de[i] if i < len(momento_de) and momento_de[i] else it.get("momento")
    al_lado = {(elegidas[j][0] or {}).get("ruta") for j in (i - 1, i + 1) if 0 <= j < len(elegidas)}
    h_lados = [A._huellas_en(plan, elegidas[j][0], float(elegidas[j][1] or 0.0) + float(elegidas[j][2] or 0.0) / 2.0)
               for j in (i - 1, i + 1) if 0 <= j < len(elegidas) and (elegidas[j][0] or {}).get("ruta") and j not in fotos]
    n_pos = sum(1 for k, e in enumerate(elegidas) if k != i and A._posado(e[0] or {}) and (e[0] or {}).get("tipo") not in ("dron", "foto"))
    sin_posado = n_pos >= max(1, int(__import__("math").ceil(A.TOPE_POSADO_PL * len(elegidas))))
    traza.append("    DIAG plano %d momento %s cronologico %s piso %.2f sin_posado %s (posados %d)" % (i, m, cronologico, piso, sin_posado, n_pos))
    for v in getattr(plan, "vids", None) or []:
        r = v.get("ruta")
        if not r or r == it.get("ruta") or v.get("tipo") != "video":
            continue
        mom_ok = v.get("momento") == m or any(len(t_) > 2 and t_[2] == m for t_ in v.get("tramos") or [])
        if not mom_ok:
            continue
        por = []
        if r in al_lado: por.append("al lado")
        if v.get("descartar"): por.append("descartar")
        if v.get("ladeada"): por.append("ladeada")
        if len(piezas.get(r, [])) >= A.USOS_TOMA: por.append("usos %d" % len(piezas.get(r, [])))
        if sin_posado and A._posado(v): por.append("posado")
        if not por:
            try: buenos = plan.utiles(v, [m] if m else None)
            except Exception as ex: buenos = []; por.append("utiles: %s" % ex)
            lejos = [(a - A.INTERCALAR_LEJOS_S, b + A.INTERCALAR_LEJOS_S) for a, b in vistos.get(r, [])]
            caben = [(a, b) for a, b in A.restar_tramos(buenos, lejos) if b - a >= dur - 1e-6]
            if not caben:
                por.append("no cabe (utiles %s)" % str([(round(a, 1), round(b, 1)) for a, b in buenos])[:90])
            else:
                best = None; arr = rep = 0
                for a_u, b_u in caben:
                    x = float(a_u)
                    while x + dur <= float(b_u) + 1e-6:
                        sc = float(plan.puntaje(v, x, dur)) - 0.08 * len(piezas.get(r, []))
                        if A._arranca_en(plan, v, x, dur): arr += 1
                        elif h_lados and A._repite(A._huellas_en(plan, v, x + dur / 2.0), h_lados): rep += 1
                        elif best is None or sc > best: best = sc
                        x += 0.5
                por.append("mejor puntaje %s (pide >= %.2f); arranca %d, repite %d" % (None if best is None else round(best, 2), piso - 0.08 * A.USOS_TOMA, arr, rep))
        traza.append("      %s: %s" % (corto(v), "; ".join(por)))
def _otra(plan, elegidas, i, *a, **k):
    if os.environ.get("DIAG_I") and i == int(os.environ["DIAG_I"]) and i not in _diag_hecho:
        _diag_hecho.add(i)
        try: _diag(plan, elegidas, i, *a[:8])
        except Exception as ex: traza.append("    DIAG falló: %r" % ex)
    e0 = elegidas[i]
    ok = _otra0(plan, elegidas, i, *a, **k)
    hg = a[7] if len(a) > 7 else k.get("holgura")
    traza.append("    otra toma para el plano %d (%s@%.1f, %.1f s) holgura %s: %s" % (
        i, corto(e0[0]), float(e0[1] or 0), float(e0[2] or 0), hg,
        ("%s@%.1f" % (corto(elegidas[i][0]), float(elegidas[i][1] or 0))) if ok else "NINGUNA"))
    return ok
armar_ref._el_juez_mira, armar_ref._otra_de_su_momento = _mira, _otra
_repasa0, puestos = armar_ref.el_juez_repasa, {}
def _repasa(plan, elegidas, *a, **k):
    antes = [(e[0] or {}).get("ruta") for e in elegidas]
    out = _repasa0(plan, elegidas, *a, **k)
    for i, e in enumerate(elegidas):                 # los que el juez cambió por otra toma
        if (e[0] or {}).get("ruta") != antes[i]:
            puestos[i] = antes[i]
    return out
armar_ref.el_juez_repasa = _repasa
analisis, _t = probar_en_seco.analisis_guardado()
tipo = os.environ.get("TIPO") or _t
info = copy.deepcopy(next(p for p in plantilla_ref.lista(todas=True) if p.get("nombre") == que))
callado = (lambda *a, **k: None)
try:
    falta = armar_ref._musica_que_falta(info, tipo, callado)
    if falta and not falta.get("completa"):
        info = armar_ref._cortes_al_golpe(info, falta, float(info.get("fps") or 30.0), callado)
except Exception:
    pass
dicho = []
elegidas, _final = armar_ref.elegir_tomas(analisis, info, tipo, lambda *a, **k: dicho.append(" ".join(str(x) for x in a)))
sys.stdout = real
plan = getattr(armar_ref.elegir_tomas, "plan", None)
fotos = getattr(armar_ref.elegir_tomas, "fotos", None) or {}
print("%s (%s): %d planos" % (que, tipo, len(elegidas)))
for d in dicho:
    if "juez" in d or os.environ.get("DICHO"):
        print("  dice: " + d.strip()[:330])
malos = [j for j in juicios if j[3]]
print("  juicios %d, malos %d" % (len(juicios), len(malos)))
for j in malos:
    print("  MALO %s@%.1f %.1f s  %s" % (j[0], j[1], j[2], "; ".join("%s: %s" % x for x in j[4])))
for x in traza:
    print(x)
fr = juez_plan._Fresco(None, True)
fr.se_ve(bool(info.get("vertical")), analisis.get("items") or (), tipo)      # (2600) la toma como se va a ver, ya recortada
t, quedan, flojos, sin = 0.0, 0, 0, 0
for k, e in enumerate(elegidas):
    it, ini, dur = (e[0] or {}), float(e[1] or 0.0), float(e[2] or 0.0)
    if k not in fotos and it.get("tipo") in ("video", "dron") and k != len(elegidas) - 1:
        v = juez_plan.veredicto(plan, it, ini, dur)
        m = "" if v["malo"] else fr.juez(it, ini, dur)
        que_es = "L %6.1f  %s@%.1f  %.1f s" % (t, corto(it), ini, dur)
        if v["malo"] or m:
            quedan += 1
            print("  QUEDA MALO  %s  %s%s" % (que_es, "; ".join("%s: %s" % x for x in v["seguros"][:2]), m))
        elif not fr.visto(it, ini, dur):         # (2601) en seco nadie lo mira: el armado sí
            sin += 1
            print("  SIN MIRAR   %s" % que_es)
        elif fr.flojo(it, ini, dur):             # (2603) pasa, pero no gusta
            flojos += 1
            print("  FLOJO       %s  %s, nota media %.1f" % (que_es, fr.flojo(it, ini, dur), fr.media(it, ini, dur)))
    t += dur
print("  AL FINAL quedan %d planos que el juez da por malos, %d flojos y %d que nadie ha mirado" % (quedan, flojos, sin))
# (2607) ¿el recambio se ve como un plano de los 3 de cada lado, o sale de una toma que ya está ahí mismo?
def _medio(e):
    return armar_ref._huellas_en(plan, e[0], float(e[1] or 0.0) + float(e[2] or 0.0) / 2.0)
iguales, misma, cambiados = [], [], [i for i in sorted(puestos) if i < len(elegidas) and i not in fotos]
for i in cambiados:
    cerca = [j for j in range(max(0, i - 3), min(len(elegidas), i + 4)) if j != i and j not in fotos and (elegidas[j][0] or {}).get("ruta")]
    ruta_i = (elegidas[i][0] or {}).get("ruta")
    misma += [i] if any(elegidas[j][0]["ruta"] == ruta_i for j in cerca) else []
    try:
        dos = [j for j in cerca if elegidas[j][0]["ruta"] != ruta_i and armar_ref._repite(_medio(elegidas[i]), [_medio(elegidas[j])])]
    except Exception:
        dos = []
    iguales += [(i, j) for j in dos[:1]]
print("  RECAMBIOS por otra toma: %d · se ven como un plano a 3 o menos: %d %s · de una toma que sale ahí mismo: %d %s" % (
    len(cambiados), len(iguales), " ".join("%d~%d" % x for x in iguales), len(misma), " ".join(map(str, misma))))
if os.environ.get("PLANOS_JSON"):
    with open(os.environ["PLANOS_JSON"], "w", encoding="utf-8") as f:
        json.dump([{"ruta": (e[0] or {}).get("ruta"), "ini": float(e[1] or 0), "dur": float(e[2] or 0),
                    "tipo": "foto" if k in fotos else (e[0] or {}).get("tipo")} for k, e in enumerate(elegidas)], f, ensure_ascii=False)

if os.environ.get("TABLA"):
    import collections
    usos = collections.Counter((e[0] or {}).get("ruta") for k, e in enumerate(elegidas) if k not in fotos)
    por = collections.defaultdict(list)
    for v in getattr(plan, "vids", None) or []:
        if v.get("tipo") in ("video", "dron"):
            por[str(v.get("momento"))].append("%s(%ds%s)x%d" % (corto(v), float(v.get("dur") or 0), " DESC" if v.get("descartar") else (" LAD" if v.get("ladeada") else ""), usos.get(v.get("ruta"), 0)))
    for m_, l_ in por.items():
        print("  TOMAS %s: %s" % (m_, " ".join(l_)))

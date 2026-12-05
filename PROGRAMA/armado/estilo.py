# -*- coding: utf-8 -*-
"""
estilo.py - (2-dic) TU ESTILO. La persona: «aprende de Plotline, aplica todo». Plotline («Your style») aprende de los
videos terminados de quien edita cómo abre, cuánto sostiene cada plano y cómo cierra, y lo usa en lo que arma después.

Aquí: la persona deja sus videos terminados en DATOS/TU ESTILO (Ajustes > Inteligencia > «Tu estilo» abre la carpeta).
Cada video se mide UNA vez con el detector de cortes de las plantillas (plantilla_ref.detectar): cuánto dura el plano en
la apertura (primer 20 %), en medio y al cierre (último 20 %), el último plano y cuántas transiciones son fundidos. Se
guarda en DATOS/analisis/estilo.json (por nombre y tamaño: un video cambiado se mide otra vez).

Al armar una versión automática (no las de plantilla), los videos de la persona de un largo parecido (de la mitad al
doble) y de la misma orientación ajustan los planos: el resumen del principio con lo que ella hace al abrir, los
capítulos con lo que hace en medio (factores de FACTOR_MIN a FACTOR_MAX sobre lo de fábrica). Sin videos, nada cambia.
Medir es en un hilo (Ajustes) o al armar (solo si hay videos nuevos y caben en MEDIR_AL_ARMAR_S).
"""
import os
import json
import time

import rutas

V = 1
EXT = (".mp4", ".mov", ".m4v", ".mkv")
APERTURA_PARTE, CIERRE_PARTE = 0.2, 0.8
FACTOR_MIN, FACTOR_MAX = 0.6, 1.6
LARGO_MIN, LARGO_MAX = 0.5, 2.0          # un video de la persona cuenta para una versión de la mitad al doble de largo
MEDIR_AL_ARMAR_S = 900                   # al armar se miden los nuevos solo si suman hasta 15 min de video
LEEME = ("Tu estilo (Tráiler automático)\n\n"
         "Pon aquí algunos videos que TÚ terminaste y te gustan (3 a 5 está bien), del tipo que armas: tráilers de 1 a "
         "3 minutos, videos de 15 o 30 minutos.\n\n"
         "El programa mide cada uno una vez: cuánto dura cada plano al abrir, en medio y al cerrar. Al armar, las "
         "versiones automáticas de un largo parecido siguen tu ritmo. Quita un video y deja de contar.\n")


def carpeta():
    c = os.path.join(rutas.DATOS, "TU ESTILO")
    try:
        os.makedirs(c, exist_ok=True)
        leeme = os.path.join(c, "LEEME.txt")
        if not os.path.exists(leeme):
            with open(leeme, "w", encoding="utf-8") as f:
                f.write(LEEME)
    except OSError:
        pass
    return c


def _archivo():
    return os.path.join(rutas.DATOS, "analisis", "estilo.json")


def _leer():
    try:
        with open(_archivo(), encoding="utf-8") as f:
            d = json.load(f)
        if d.get("v") == V:
            return d
    except (OSError, ValueError):
        pass
    return {"v": V, "videos": {}}


def _guardar(d):
    try:
        os.makedirs(os.path.dirname(_archivo()), exist_ok=True)
        tmp = _archivo() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, _archivo())
    except OSError:
        pass


def _videos():
    c = carpeta()
    out = {}
    try:
        for f in sorted(os.listdir(c)):
            r = os.path.join(c, f)
            if f.lower().endswith(EXT) and os.path.isfile(r):
                out["%s|%d" % (f, os.path.getsize(r))] = r
    except OSError:
        pass
    return out


def _mediana(xs):
    xs = sorted(xs)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def medir(ruta):
    """Lo que se aprende de un video terminado (o None si no se pudo leer)."""
    import plantilla_ref
    info = plantilla_ref.detectar(ruta)
    dur = float(info.get("dur") or 0.0)
    planos = [p for p in info.get("planos") or [] if float(p.get("dur") or 0) > 0]
    if dur <= 0 or len(planos) < 3:
        return None
    partes = {"apertura": [], "medio": [], "cierre": []}
    for p in planos:
        mitad = (float(p["ini"]) + float(p["fin"])) / 2.0 / dur
        k = "apertura" if mitad < APERTURA_PARTE else "cierre" if mitad > CIERRE_PARTE else "medio"
        partes[k].append(float(p["dur"]))
    fundidos = sum(1 for p in planos[1:] if p.get("entra") in ("fundido", "negro"))
    return {"dur": round(dur, 2), "vertical": bool(info.get("vertical")), "planos": len(planos),
            "apertura": _mediana(partes["apertura"]), "medio": _mediana(partes["medio"]),
            "cierre": _mediana(partes["cierre"]), "ultimo": round(float(planos[-1]["dur"]), 2),
            "fundidos": round(fundidos / float(max(1, len(planos) - 1)), 2), "medido": time.strftime("%Y-%m-%d")}


def aprender(log=print, tope_s=None):
    """Mide los videos nuevos de la carpeta (y olvida los que se quitaron). tope_s: no mide si los nuevos suman más.
    Devuelve el resumen()."""
    d = _leer()
    hay = _videos()
    for k in list(d["videos"]):
        if k not in hay:
            d["videos"].pop(k)
    nuevos = [(k, r) for k, r in hay.items() if k not in d["videos"]]
    if nuevos and tope_s is not None:
        try:
            import plantilla_ref
            total = sum(plantilla_ref._probe(r)[0] for _, r in nuevos)
        except Exception:
            total = 0.0
        if total > tope_s:
            log("Tu estilo: %d videos nuevos (%.0f min) se miden desde Ajustes, no ahora." % (len(nuevos), total / 60))
            nuevos = []
    for k, r in nuevos:
        if rutas.PARAR.is_set():
            break
        try:
            t0 = time.time()
            m = medir(r)
            if m:
                d["videos"][k] = m
                log("Tu estilo: «%s» medido en %.0f s: %d planos, %.1f s al abrir, %.1f en medio, %.1f al cerrar." % (
                    os.path.basename(r), time.time() - t0, m["planos"], m["apertura"] or 0, m["medio"] or 0,
                    m["cierre"] or 0))
        except Exception as ex:
            log("Aviso: tu estilo: no se pudo medir «%s» (%s)." % (os.path.basename(r), ex))
        _guardar(d)
    _guardar(d)
    return resumen(d)


def resumen(d=None):
    d = d or _leer()
    vs = list(d["videos"].values())
    return {"n": len(vs), "pendientes": len([k for k in _videos() if k not in d["videos"]]),
            "carpeta": carpeta()}


def para(seg, vertical=False):
    """Tu estilo para una versión de seg segundos: {"apertura", "medio", "cierre", "ultimo", "n"} (medianas de los
    videos parecidos) o None."""
    vs = [v for v in _leer()["videos"].values()
          if bool(v.get("vertical")) == bool(vertical) and LARGO_MIN * seg <= v["dur"] <= LARGO_MAX * seg]
    if not vs:
        return None
    out = {"n": len(vs)}
    for k in ("apertura", "medio", "cierre", "ultimo"):
        out[k] = _mediana([v[k] for v in vs if v.get(k)])
    return out


def _lim(x):
    return max(FACTOR_MIN, min(FACTOR_MAX, x))


def ajustar(ver, vertical=False):
    """(ver con «corte» y «apertura» de tu estilo, texto para el registro) o (ver, None) si no hay videos parecidos."""
    e = para(ver["seg"], vertical)
    if not e:
        return ver, None
    nuevo, partes = dict(ver), []
    for clave, de in (("apertura", "apertura"), ("corte", "medio")):
        lo, hi = ver[clave]
        if e.get(de):
            f = _lim(e[de] / ((lo + hi) / 2.0))
            nuevo[clave] = (lo * f, hi * f)
            partes.append("%s x%.2f" % ("resumen" if clave == "apertura" else "capítulos", f))
    if not partes:
        return ver, None
    return nuevo, "Tu estilo (%d video%s tuyo%s): planos %s." % (e["n"], "" if e["n"] == 1 else "s",
                                                                 "" if e["n"] == 1 else "s", ", ".join(partes))

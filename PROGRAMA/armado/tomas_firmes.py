# -*- coding: utf-8 -*-
"""tomas_firmes.py - (26-dic, mejora 3120) Decide y hace las tomas firmes de un armado (las cuentas, en firme.py; el archivo, en
firme_archivo.py).

La persona: «sin que tambaleen, pura gelatina», «si metelo pero pulelo mas haz varias pruebas con diferentes tomas»; su
ejemplo, el Stabilizer de vanbeek.tools: la persona, quieta en el cuadro. Por cada plano elegido, SOLO, una de tres:

  FONDO     el fondo queda quieto (o su paneo, parejo)
  PERSONA   ademas la camara la sigue despacio y ella queda en su sitio
  NADA      ya estaba firme, es del dron, no se puede medir bien o corregida no quedaba mejor

EL FILTRO (`_vale`): nada se cambia si OTRA medida (firme.regla, que no usa los puntos con que se corrige) no dice que queda mejor:
menos temblor en el fondo y en la persona, no mas gelatina, acercando 1,12 como mucho y sin un solo borde a la vista. Lo decidido
y lo hecho se guarda por toma en DATOS/tomas_firmes y no se repite.

En DaVinci entra como ARCHIVO ya corregido con el mismo tamaño, ritmo, color, audio y codigo de tiempo que la toma (probado: es
lo unico que respeta la velocidad y los nodos del clip y se puede mover y recortar; un DCTL no sabe por que cuadro va, y un
Transform no puede corregir linea a linea). `usar()` cambia la toma por su archivo al ponerla en la linea.
"""
import hashlib
import json
import math
import os
import threading
import time

import cv2
import numpy as np

import firme
import rutas

VERSION = 3
MARGEN_S = 0.7                   # lo que se mira de mas a cada lado (el recorrido no empieza de golpe en el corte)
ASAS_S = 0.8                     # lo que lleva de mas el archivo: para fundidos y para recortarlo a mano
LARGO_MAX_S = 24.0               # un discurso o un baile entero se queda como se grabo
QUIETA = (0.45, 3.5)             # temblor y balanceo (px de 1920) por debajo de los que ya esta firme: no se toca
CAMARAS = os.path.join(rutas.DATOS, "tomas_firmes", "camaras.json")
_LLAVE = threading.RLock()
_IA = threading.Lock()


def carpeta():
    return os.path.join(rutas.DATOS, "tomas_firmes")


def activo():
    """La mejora 3120, encendida de fabrica. TRAILER_FIRMES=0 / 1 manda sobre ella."""
    x = os.environ.get("TRAILER_FIRMES")
    if x is not None:
        return x != "0"
    try:
        import mejoras
        return mejoras.activa(3120)
    except Exception:
        return False


# ------------------------------------------------------------------------------------------------------------- memoria
def _json(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def _guarda(ruta, d):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = "%s.%d.%d.tmp" % (ruta, os.getpid(), threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, ruta)


def _toma_id(ruta):
    """La toma, aunque cambie de nombre (al armar se renombran): su tamaño y un trozo de lo que lleva dentro."""
    n = os.path.getsize(ruta)
    h = hashlib.sha1(str(n).encode())
    with open(ruta, "rb") as f:
        for q in (0.3, 0.6):
            f.seek(int(n * q))
            h.update(f.read(65536))
    return h.hexdigest()[:16]


def _camara(s):
    return "|".join(str(x) for x in (s["codec"], s["w"], s["h"], int(round(s["fps"] / 6.0)) * 6, s["pix"], s["curva"]))


def _lectura_de(s, costes=None, idt=""):
    """Lo que tarda en leer el cuadro esta camara, segun lo que dijeron sus tomas: (segundos o None, si es de fiar). Cada toma movida
    la mide mejor; una casi quieta no puede. Un telefono lleva varias lentes y cada una tiene la suya: si las tomas no coinciden,
    cada una va con lo que mida. costes: {ms: coste} de una toma, que se apunta."""
    with _LLAVE:
        d = _json(CAMARAS, {})
        c = d.setdefault(_camara(s), [])
        if costes:
            x = np.array(sorted(costes))
            y = np.array([costes[k] for k in x])
            k = int(np.argmin(y))
            m = float(x[k])
            if 0 < k < len(x) - 1 and y[k - 1] - 2 * y[k] + y[k + 1] > 0:
                m += (x[1] - x[0]) * 0.5 * (y[k - 1] - y[k + 1]) / (y[k - 1] - 2 * y[k] + y[k + 1])
            c[:] = [q for q in c if q[2] != idt][-60:] + [[round(m, 2), round(float(y[0] - y[k]), 1), idt]]
            _guarda(CAMARAS, d)
        if not c:
            return None, False
        q = np.array(sorted([z[0], z[1]] for z in c))
        w = q[:, 1] + 1e-6
        m = float(q[min(len(q) - 1, int(np.searchsorted(np.cumsum(w), 0.5 * w.sum()))), 0])
        cerca = np.abs(q[:, 0] - m) < 3.5
        m = float((q[cerca, 0] * w[cerca]).sum() / w[cerca].sum())
        return m / 1000.0, bool(w.sum() > 800 and cerca.sum() >= 2 and w[cerca].sum() > 0.75 * w.sum())


# ------------------------------------------------------------------------------------------------------------- medir
def siluetas(G, T, giro, cada_s=0.8):
    """{cuadro: silueta 0-1} de la gente cada `cada_s` con la IA de recorte.py. {} si no esta o falla (entonces solo FONDO)."""
    try:
        import firme_archivo
        import recorte
        if not recorte.disponible():
            return {}
        n = len(G)
        paso = max(1, int(round(cada_s / float(np.median(np.diff(T))))))
        ks = sorted(set(range(0, n, paso)) | {n - 1})
        des = {90: 270, 270: 90}.get(giro, giro)
        M = {}
        for k in ks:
            d = cv2.cvtColor(firme_archivo.girada(G[k], giro), cv2.COLOR_BGR2RGB)
            t = (576, 1024) if d.shape[0] > d.shape[1] else (1024, 576)
            with _IA:
                a = recorte._alfa(cv2.resize(d, t, interpolation=cv2.INTER_AREA))
            a = firme_archivo.girada(a, des)
            M[k] = cv2.resize(a, (G.shape[2], G.shape[1]), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        return M
    except Exception as ex:
        print("tomas firmes: sin silueta de la persona (%s)" % ex, flush=True)
        return {}


def _alta(X, seg, f, q):
    return firme._rms((X - firme.gauss(X, seg * f))[q]) * 1920.0 / firme.ANCHO


def _nota(t, b, pt=0.0, pb=0.0):
    """Lo que se ve moverse: temblor (rapido) y balanceo (lento) del fondo y de la persona."""
    return t + pt + 0.06 * (b + pb)


def planes(med):
    """Los caminos posibles, del mejor al peor segun lo que se veria: [(modo, z, S)]. El acercamiento, el menor que da casi lo
    mismo que el maximo."""
    T, q, l_, alto, k0, k1 = med["T"], med["curva"], med["lectura"], med["alto"], med["k0"], med["k1"]
    f = 1.0 / float(np.median(np.diff(T)))
    v = slice(k0, k1)
    borde = firme.Borde(alto, q, T, l_)
    S0 = q(np.asarray(T) + l_ / 2)
    peso = np.where((np.arange(len(T)) >= k0) & (np.arange(len(T)) < k1), 1.0, 0.15)
    gente = med.get("gente")

    def prueba(z, wp):
        S, falta = firme.alisar(T, borde, z, S0, gente, wp, cuadros=peso)
        r = [_alta(S[:, :2], 0.15, f, v), _alta(S[:, :2], 0.9, f, v), 0.0, 0.0]
        if gente:
            p = gente[0] + np.einsum("kec,kc->ke", gente[1], S)
            r[2:] = [_alta(p, 0.15, f, v), _alta(p, 0.9, f, v)]
        return r, S, falta

    def lo_justo(x, wp):                         # el menor acercamiento que da casi lo mismo
        z = firme.ZOOM_MAX
        for z2 in (1.04, 1.07, 1.095):
            y = prueba(z2, wp)
            if y[2] <= x[2] and all(y[0][i] <= 1.15 * x[0][i] + (0.1, 0.8, 0.15, 1.2)[i] for i in range(4)):
                x, z = y, z2
                break
        return z, x[1], x[2]
    F = prueba(firme.ZOOM_MAX, (0.0, 0.0))
    tf, bf, _ptf, pbf = F[0]
    # la camara puede quedar como en un tripode: que la persona se mueva es suyo, y seguirla solo si el fondo no lo paga. Si no
    # puede (va andando, la sigue), lo que se mira es a ella: manda la nota de los dos
    quieta = bf <= 8.0
    ps = []
    if gente:
        for w in ((0.5, 3.0), (1.5, 8.0), (5.0, 30.0)):
            x = prueba(firme.ZOOM_MAX, w)
            t, b, pt, pb = x[0]
            if not quieta or (t <= tf + 0.35 and b <= 1.5 * bf + 3.0 and pb <= 0.85 * pbf):
                ps.append((pt + 0.06 * pb if quieta else _nota(*x[0]), w, x))
    out = [("FONDO", (0.0, 0.0), F)]
    if ps:
        n, w, x = min(ps, key=lambda q: q[0])
        out.insert(0 if quieta or n <= 0.9 * _nota(*F[0]) else 1, ("PERSONA", w, x))
    out = [(m,) + lo_justo(x, w) for m, w, x in out]
    return [(m, z, S) for m, z, S, falta in out if falta < 6.0]


def medir(ruta, ini, dur, dur_toma=None, tarjeta=(), hilos=4, mascaras=None):
    """Todo lo que hace falta saber de ese tramo (ini y dur, en segundos de la toma). None si no se pudo leer o medir."""
    s = firme.sonda(ruta)
    tot = dur_toma or s["dur"] or (ini + dur + 1)
    a = max(0.0, ini - ASAS_S - MARGEN_S)
    b = min(tot, ini + dur + ASAS_S + MARGEN_S)
    C, T = firme.leer(ruta, a, b - a, color=True, tarjeta=tarjeta)
    if C is None or len(C) < 8:
        return None
    G = np.stack([cv2.cvtColor(c, cv2.COLOR_BGR2GRAY) for c in C])
    alto = G.shape[1]
    M = siluetas(C, T, s["giro"]) if mascaras is None else mascaras(C, T)
    del C
    pares = firme.seguir(G, hilos)
    per = firme.persona(T, pares, M, alto) if M else None
    k0, k1 = int(np.searchsorted(T, ini - 1e-3)), int(np.searchsorted(T, ini + dur - 1e-3))
    med = {"idt": "%s@%.1f" % (os.path.basename(ruta)[:24], ini), "T": T, "G": G, "alto": alto, "k0": k0, "k1": max(k0 + 2, min(k1, len(T))), "s": s, "per": per, "pares": pares}
    recorrer(med, per and per["fondo"])
    return med


def recorrer(med, fondo):
    """El recorrido de la camara con esos puntos (los del fondo, o todos si fondo es None)."""
    T, alto, s = med["T"], med["alto"], med["s"]
    previa, fiar = _lectura_de(s)
    if "costes" not in med:                      # lo que dice esta toma, una vez
        r = firme.recorrido(T, med["pares"], alto, fondo=fondo)
        med["costes"] = r["lecturas"]
        gana = r["lecturas"][0.0] - min(r["lecturas"].values())
        previa, fiar = _lectura_de(s, r["lecturas"], med.get("idt") or "?")
        med["suya"] = r["lectura"] if gana > 60.0 or previa is None else previa
        if not fiar and med["suya"] == r["lectura"]:
            previa = None                        # ya esta hecho con la suya
    else:
        r = None
    if r is None or fiar or previa is not None:
        r = firme.recorrido(T, med["pares"], alto, lectura=previa if fiar else med["suya"], fondo=fondo)
    med.update(curva=r["curva"], lectura=r["lectura"], votan=float(np.mean(r["votan"][med["k0"]:med["k1"]])), gente=None)
    per = med["per"]
    if per and 0.02 < per["area"] < 0.85 and (per["puntos"][med["k0"]:med["k1"] - 1] >= 10).mean() > 0.7:
        med["gente"] = firme.donde_va(per, r["curva"], T, r["lectura"], alto)[1]


# ------------------------------------------------------------------------------------------------------------- el filtro
def _ver(med, z, S):
    q, l_, alto, T = med["curva"], med["lectura"], med["alto"], med["T"]
    ks = range(med["k0"], med["k1"])
    N, P = [], []
    for k in ks:
        m = firme.mapa(q, T[k], l_, alto, S[k], z, firme.ANCHO, alto)
        N.append(cv2.remap(med["G"][k], m[0], m[1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT))
        if med["per"]:
            P.append(cv2.remap(med["per"]["silueta"](k), m[0], m[1], cv2.INTER_LINEAR))
    return N, P or None


def _antes(med):
    if "antes" not in med:
        ks = range(med["k0"], med["k1"])
        sil = [med["per"]["silueta"](k) for k in ks] if med["per"] else None
        med["antes"] = firme.regla([med["G"][k] for k in ks], med["T"][med["k0"]:med["k1"]], sil)
    return med["antes"]


def _vale(med, z, S):
    """(vale, numeros, por que no) de ese camino, visto con la otra regla."""
    antes = _antes(med)
    N, P = _ver(med, z, S)
    desp = firme.regla(N, med["T"][med["k0"]:med["k1"]], P)
    a, d = firme.resumen(antes), firme.resumen(desp)
    ga, gd = firme.gelatina(antes), firme.gelatina(antes, desp)
    sale = firme.se_sale(med["curva"], med["T"][med["k0"]:med["k1"]], med["lectura"], med["alto"], S[med["k0"]:med["k1"]], z)
    num = {"antes": a, "despues": d, "gel": [round(ga[1], 2), round(gd[1], 2)], "gel_seguro": round(ga[2], 2), "zoom": z, "sale": sale}
    na = _nota(a["tiembla"], a["balancea"], a.get("p_tiembla", 0.0), a.get("p_balancea", 0.0))
    nd = _nota(d["tiembla"], d["balancea"], d.get("p_tiembla", 0.0), d.get("p_balancea", 0.0))
    if "p_tiembla" in a and "p_tiembla" not in d:
        nd = na
    porque = ""
    if sale > 0.02:
        porque = "se veria el borde"
    elif z > firme.ZOOM_MAX + 1e-6:
        porque = "acerca demasiado"
    elif d["tiembla"] > 0.8 * a["tiembla"] + 0.05:
        porque = "el fondo no tiembla menos"
    elif d.get("p_tiembla", 0.0) > 1.03 * a.get("p_tiembla", 0.0) + 0.1:
        porque = "la persona tiembla mas"
    elif d["balancea"] > 1.15 * a["balancea"] + 2.5 or d.get("p_balancea", 0.0) > 1.15 * a.get("p_balancea", 0.0) + 2.5:
        porque = "se balancea mas"
    elif nd > 0.8 * na:
        porque = "casi no mejora"
    elif abs(gd[1]) > max(abs(ga[1]), 0.35) + 0.1:
        porque = "queda mas gelatina"
    elif d["estira"] > 1.15 * a["estira"] + 0.35:
        porque = "se estira"
    return not porque, num, porque


def decidir(med, tipo=None):
    """{"modo": FONDO | PERSONA | NADA, "zoom", "S", "por", "numeros"} de lo medido."""
    if tipo == "dron":
        return {"modo": "NADA", "por": "es del dron"}
    a = firme.resumen(_antes(med))
    if a["tiembla"] < QUIETA[0] and a["balancea"] < QUIETA[1] and a.get("p_balancea", 0.0) < 2 * QUIETA[1]:
        return {"modo": "NADA", "por": "ya esta firme", "numeros": {"antes": a}}
    ultimo = {"modo": "NADA", "por": "no se pudo medir la camara", "numeros": {"antes": a}}
    vueltas, intentos = [med["per"]["fondo"] if med["per"] else None], []
    if med["per"]:
        vueltas.append(None)                     # si con el fondo solo no sale, con todos los puntos (la gente llena el cuadro)
    for n, fondo in enumerate(vueltas):
        if n:
            recorrer(med, fondo)
        if med["votan"] < 0.25:
            continue
        for modo, z, S in planes(med):
            vale, num, porque = _vale(med, z, S)
            if vale:
                return {"modo": modo, "zoom": z, "S": S, "por": "", "numeros": num, "todos": bool(n), "intentos": intentos}
            intentos.append("%s%s: %s" % (modo, " con todo" if n else "", porque))
            ultimo = {"modo": "NADA", "por": porque, "numeros": num, "intentos": intentos}
    return ultimo


# ------------------------------------------------------------------------------------------------------------- archivos
def carpeta_archivos():
    """Donde quedan las tomas corregidas: al lado de los proxies (con casa, dentro de ella). La linea las usa: no se borran."""
    if os.environ.get("TRAILER_DATOS"):
        return os.path.join(carpeta(), "archivos")
    if rutas.CASA:
        return os.path.join(rutas.CASA, "Tomas firmes")
    return os.path.join(rutas.carpeta_videos(), "TOMAS FIRMES TRAILER AUTOMATICO")


def _nombre(ruta, a, idt):
    n = os.path.splitext(os.path.basename(ruta))[0]
    return "%s - FIRME %s S %s.mov" % (n[:64].strip(), ("%.1f" % a).replace(".", ","), idt[:6])


def _memoria(idt):
    d = _json(os.path.join(carpeta(), idt + ".json"), {})
    return d if d.get("version") == VERSION else {"version": VERSION, "tramos": []}


def guardado(ruta, ini, dur, idt=None):
    """Lo ya decidido para ese trozo (o para uno que lo contiene), o None."""
    idt = idt or _toma_id(ruta)
    for t in _memoria(idt)["tramos"]:
        if t["modo"] == "NADA":
            # lo que se dejo como estaba sirve para casi el mismo trozo
            if abs(t["ini"] - ini) < 0.4 and abs(t["dur"] - dur) < 0.6:
                return t
        elif t["a"] - 1e-3 <= ini and ini + dur <= t["b"] + 1e-3 and abs(t["ini"] - ini) < 1.0 and os.path.isfile(t["archivo"]):
            return t
    return None


def _apunta(idt, t):
    with _LLAVE:
        d = _memoria(idt)
        d["tramos"] = [x for x in d["tramos"] if abs(x["ini"] - t["ini"]) > 1e-3 or abs(x["dur"] - t["dur"]) > 1e-3] + [t]
        _guarda(os.path.join(carpeta(), idt + ".json"), d)


def rejilla_de(s, T, a, b):
    """Los cuadros del archivo: (primer cuadro de la toma, ritmo en texto, cuadros por segundo, indices de T, veces que va cada
    uno). Las camaras van parejas: uno por uno. Las del telefono no: van al ritmo con que DaVinci cuenta la toma, repitiendo donde
    el telefono no grabo."""
    pas = np.diff(T)
    if len(pas) and float(pas.max()) < 1.3 * float(np.median(pas)) and abs(s["fps"] - s["r"]) < 0.02 * s["r"]:
        fps = s["r"]
        ks = np.where((T >= a - 1e-3) & (T <= b + 1e-3))[0]
        return int(round(T[ks[0]] * fps)), s["r_txt"], fps, ks, None
    txt, fps = ritmo_davinci(s)
    i0, i1 = int(math.ceil(max(a, T[0]) * fps - 1e-6)), int(math.floor(min(b, T[-1]) * fps))
    de = np.searchsorted(T, np.arange(i0, i1 + 1) / fps + 1e-4, side="right") - 1
    ks = np.arange(de[0], de[-1] + 1)
    return i0, txt, fps, ks, np.bincount(de - de[0], minlength=len(ks))


def ritmo_davinci(s):
    """A cuantos cuadros por segundo cuenta DaVinci una toma de ritmo variable: el promedio, llevado al ritmo normal mas cercano."""
    for txt, v in (("24000/1001", 24000 / 1001.0), ("25/1", 25.0), ("30/1", 30.0), ("60/1", 60.0)):
        if s["fps"] <= v * 1.02:
            return txt, v
    return s["r_txt"], s["r"]


def hacer(ruta, med, d, ini, dur, idt, tarjeta=()):
    """El archivo corregido de lo que se decidio. Devuelve el apunte (tambien si no salio: entonces NADA)."""
    import firme_archivo
    T, s = med["T"], med["s"]
    a, b = max(float(T[0]), ini - ASAS_S), min(float(T[-1]), ini + dur + ASAS_S)
    i0, ritmo, fps, ks, veces = rejilla_de(s, T, a, b)
    sal = os.path.join(carpeta_archivos(), _nombre(ruta, i0 / fps, idt))
    os.makedirs(os.path.dirname(sal), exist_ok=True)
    bien = firme_archivo.hacer(ruta, sal, T[ks], med["curva"], med["lectura"], d["S"][ks], d["zoom"], med["alto"], repite=veces,
                               ritmo=ritmo, desde=i0, tarjeta=tarjeta)
    n = int(veces.sum()) if veces is not None else len(ks)
    if not bien:
        return {"modo": "NADA", "por": "no se pudo hacer el archivo", "ini": ini, "dur": dur, "pasajero": True}
    return {"modo": d["modo"], "zoom": d["zoom"], "ini": ini, "dur": dur, "archivo": sal, "desde": i0, "fps": fps, "n": n,
            "a": i0 / fps, "b": (i0 + n) / fps, "ruta": ruta, "numeros": d["numeros"]}


def preparar(planos, log=print, paralelo=None):
    """Las tomas firmes de un armado. planos: [{"ruta", "ini", "dur" (segundos de la toma), "tipo", "dur_toma"} o None]. Devuelve, por
    plano, su apunte (con "archivo", "desde", "zoom"…) o None si va como se grabo."""
    out = [None] * len(planos)
    if not activo():
        return out
    from concurrent.futures import ThreadPoolExecutor
    import rendimiento
    t0 = time.time()
    if paralelo is None:
        try:
            paralelo = 2 if rendimiento.liviano() else 4
        except Exception:
            paralelo = 3
    cuenta, porques, hechos = {"FONDO": 0, "PERSONA": 0, "NADA": 0}, {}, [0]
    ya = {}

    def uno(k):
        p = planos[k]
        if not p or not p.get("ruta") or p.get("tipo") in ("foto", "dron") or not 0.2 < p["dur"] <= LARGO_MAX_S:
            return
        rutas.revisar_parada()
        try:
            idt = _toma_id(p["ruta"])
            clave = (idt, round(p["ini"], 2), round(p["dur"], 2))
            with _LLAVE:
                espera = ya.setdefault(clave, threading.Lock())
            with espera:                         # el mismo trozo en dos planos: se hace una vez
                g = guardado(p["ruta"], p["ini"], p["dur"], idt)
                if g is None:
                    with rendimiento.decodificar(p["ruta"]) as gpu:
                        med = medir(p["ruta"], p["ini"], p["dur"], p.get("dur_toma"), tarjeta=gpu)
                    d = decidir(med, p.get("tipo")) if med else {"modo": "NADA", "por": "no se pudo leer"}
                    if d["modo"] == "NADA":
                        g = dict(d, ini=p["ini"], dur=p["dur"])
                    else:
                        with rendimiento.decodificar(p["ruta"]) as gpu:
                            g = hacer(p["ruta"], med, d, p["ini"], p["dur"], idt, tarjeta=gpu)
                    if not g.get("pasajero"):
                        _apunta(idt, g)
                    hechos[0] += 1
            with _LLAVE:
                cuenta[g["modo"]] += 1
                if g["modo"] == "NADA":
                    porques[g.get("por") or "?"] = porques.get(g.get("por") or "?", 0) + 1
                else:
                    out[k] = g
        except Exception as ex:
            if type(ex).__name__ == "Detenido":
                raise
            with _LLAVE:
                porques["fallo: %s" % str(ex)[:60]] = porques.get("fallo: %s" % str(ex)[:60], 0) + 1
    try:
        with ThreadPoolExecutor(paralelo) as ex:
            list(ex.map(uno, range(len(planos))))
    finally:
        try:
            import recorte
            recorte.soltar()                     # la tarjeta, libre para DaVinci
        except Exception:
            pass
    n = cuenta["FONDO"] + cuenta["PERSONA"]
    log("  tomas firmes: %d de %d planos (%d con la persona quieta en su sitio, %d con el fondo quieto) en %.0f s, %d nuevos." % (
        n, len(planos), cuenta["PERSONA"], cuenta["FONDO"], time.time() - t0, hechos[0]))
    if porques:
        log("    como se grabaron: %s." % ", ".join("%d %s" % (v, k) for k, v in sorted(porques.items(), key=lambda x: -x[1])))
    return out

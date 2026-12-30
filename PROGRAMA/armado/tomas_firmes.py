# -*- coding: utf-8 -*-
"""tomas_firmes.py - (26-dic, mejora 3120) Decide y hace las tomas firmes de un armado (las cuentas, en firme.py; el archivo, en
firme_archivo.py).

La persona: «sin que tambaleen, pura gelatina», «si metelo pero pulelo mas haz varias pruebas con diferentes tomas»; su
ejemplo, el Stabilizer de vanbeek.tools: la persona, quieta en el cuadro. Por cada plano elegido, SOLO, una de tres:

  FONDO     el fondo queda quieto (o su paneo, parejo)
  PERSONA   ademas la camara la sigue despacio y ella queda en su sitio
  NADA      ya estaba firme, no se puede medir bien o corregida no quedaba mejor

EL FILTRO (`_vale`): nada se cambia si OTRA medida (firme.regla, que no usa los puntos con que se corrige) no dice que queda mejor:
menos temblor en el fondo y en la persona, no mas gelatina, acercando 1,12 como mucho y sin un solo borde a la vista. Lo decidido
y lo hecho se guarda por toma en DATOS/tomas_firmes y no se repite.

En DaVinci entra como ARCHIVO ya corregido con el mismo tamaño, ritmo, color, audio y codigo de tiempo que la toma (probado: es
lo unico que respeta la velocidad y los nodos del clip y se puede mover y recortar; un DCTL no sabe por que cuadro va, y un
Transform no puede corregir linea a linea). `usar()` cambia la toma por su archivo al ponerla en la linea.
"""
import collections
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

VERSION = 7
MARGEN_S = 0.7                   # lo que se mira de mas a cada lado (el recorrido no empieza de golpe en el corte)
ASAS_S = 0.55                    # lo que lleva de mas el archivo: para fundidos y para recortarlo a mano
RELLENO = True                   # rellenar el borde con cuadros vecinos (flujo optico) donde el recorte no alcanza
LARGO_MAX_S = 24.0               # hasta aqui se mira la toma entera de una vez; lo mas largo (la entrada, los votos, el vals), por trozos (`medir_larga`)
LARGA_MAX_S = 180.0              # y lo que pase de esto se queda como se grabo
TROZO_S = 8.0                    # lo que se lee de cada vez de una toma larga
TOPE_S = 900.0                   # lo que como mucho se lleva un video (o lo que dura, si es mas largo): los planos que falten, los mas
#                                  cortos, van como se grabaron, y la proxima vez, firmes
LIBRE_GB = 25.0                  # lo que siempre queda libre en el disco: el render y DaVinci tambien lo necesitan
QUIETA = (0.45, 3.5)             # temblor y balanceo (px de 1920) por debajo de los que ya esta firme: no se toca
AREA_MIN = 0.06                  # parte del cuadro que ha de ocupar la persona para seguirla (o para que cuente si tiembla)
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


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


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
def siluetas(G, T, giro, cada_s=1.1):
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
    """Temblor (seg = 0,15) o balanceo (0,9) de un recorrido, en px de 1920, como los mide firme.resumen."""
    return firme._rms((firme.rapido(X, seg * f) if seg < 0.3 else X - firme.gauss(X, seg * f))[q]) * 1920.0 / firme.ANCHO


def _nota(t, b, pt=0.0, pb=0.0):
    """Lo que se ve moverse: temblor (rapido) y balanceo (lento) del fondo y de la persona."""
    return t + pt + 0.06 * (b + pb)


def planes(med, extra=0.0, zoom=None, sigue=None):
    """Los caminos posibles, del mejor al peor segun lo que se veria: ([(modo, z, S)], temblor y balanceo previstos del primero). El
    acercamiento, el menor que da casi lo mismo que el maximo. extra: el borde que se puede rellenar con cuadros vecinos. zoom: con ese
    acercamiento y ninguno mas; sigue: los primeros cuadros, ya decididos (plan_largo)."""
    T, q, l_, alto, k0, k1 = med["T"], med["curva"], med["lectura"], med["alto"], med["k0"], med["k1"]
    f = 1.0 / float(np.median(np.diff(T)))
    v = slice(k0, k1)
    borde = firme.Borde(alto, q, T, l_)
    S0 = q(np.asarray(T) + l_ / 2)
    n = np.arange(len(T))
    peso = np.where((n >= k0) & (n < k1), 1.0, 0.15)
    ex = np.where((n >= k0 - 2) & (n < k1 + 2), extra, 0.0) if extra else 0.0       # (en las asas, nada de relleno)
    gente = med.get("gente")

    def prueba(z, wp):
        S, falta = firme.alisar(T, borde, z, S0, gente, wp, cuadros=peso, extra=ex, vecinos=firme.VECINOS if extra else 0, sigue=sigue)
        r = [_alta(S[:, :2], 0.15, f, v), _alta(S[:, :2], 0.9, f, v), 0.0, 0.0]
        if gente:
            p = gente[0] + np.einsum("kec,kc->ke", gente[1], S)
            r[2:] = [_alta(p, 0.15, f, v), _alta(p, 0.9, f, v)]
        return r, S, falta

    def lo_justo(x, wp):                         # el menor acercamiento que da casi lo mismo
        z = zoom or firme.ZOOM_MAX
        for z2 in () if zoom else (1.04, 1.07, 1.095):
            y = prueba(z2, wp)
            if y[2] <= x[2] and all(y[0][i] <= 1.06 * x[0][i] + (0.1, 0.8, 0.15, 1.2)[i] for i in range(4)):
                x, z = y, z2
                break
        return z, x[1], x[2], x[0]
    F = prueba(zoom or firme.ZOOM_MAX, (0.0, 0.0))
    tf, bf, _ptf, pbf = F[0]
    # la camara puede quedar como en un tripode: que la persona se mueva es suyo, y seguirla solo si el fondo no lo paga. Si no
    # puede (va andando, la sigue), lo que se mira es a ella: manda la nota de los dos
    quieta = bf <= 8.0
    ps = []
    if gente:
        for w in ((0.5, 3.0), (1.5, 8.0), (5.0, 30.0)):
            x = prueba(zoom or firme.ZOOM_MAX, w)
            t, b, pt, pb = x[0]
            if (t <= tf + 0.35 and b <= 1.5 * bf + 3.0 and pb <= 0.85 * pbf) if quieta else (t <= 1.5 * tf + 0.5 and b <= 1.25 * bf + 5.0):
                ps.append((pt + 0.06 * pb if quieta else _nota(*x[0]), w, x))
    out = [("FONDO", (0.0, 0.0), F)]
    if ps:
        n_, w, x = min(ps, key=lambda q: q[0])
        out.insert(0 if quieta or n_ <= 0.9 * _nota(*F[0]) else 1, ("PERSONA", w, x))
    out = [(m,) + lo_justo(x, w) for m, w, x in out]
    return [(m, z, S) for m, z, S, falta, _r in out if falta < 6.0], (out[0][4][0], out[0][4][1])


def mirar(ruta, ini, dur, dur_toma=None, tarjeta=(), mascaras=None, cola=0.0, tipo=None):
    """Lo que se lee de ese tramo (ini y dur, en segundos de la toma; cola: lo que la linea pide de mas detras, aunque no se vea: la camara
    lenta): {"G": cuadros en gris, "T": sus segundos, "M": siluetas de la gente}. None si no se pudo leer."""
    s = firme.sonda(ruta)
    tot = dur_toma or s["dur"] or (ini + dur + 1)
    a = max(0.0, ini - ASAS_S - MARGEN_S)
    b = min(tot, ini + dur + max(ASAS_S, cola + 0.2) + MARGEN_S)
    C, T = firme.leer(ruta, a, b - a, color=True, tarjeta=tarjeta)
    if C is None or len(C) < 8:
        return None
    G = np.stack([cv2.cvtColor(c, cv2.COLOR_BGR2GRAY) for c in C])
    # (en un vuelo manda el fondo: ni se busca a la persona; y en una toma ya quieta no hace falta)
    M = {} if tipo == "dron" or (mascaras is None and _ya_quieta(G, T, ini, dur)) else siluetas(C, T, s["giro"]) if mascaras is None \
        else mascaras(C, T)
    return {"G": G, "T": T, "M": M}


def mirar_larga(ruta, ini, dur, dur_toma=None, tarjeta=(), cola=0.0, tipo=None):
    """Lo mismo que mirar() para una toma larga: aqui solo se busca a la gente (la IA); los cuadros los lee por trozos quien hace las cuentas."""
    s = firme.sonda(ruta)
    a, b = _tramo(s, ini, dur, dur_toma, cola)
    M, T = {}, np.zeros(0)
    if tipo != "dron":
        C, t = firme.leer(ruta, a, b - a, color=True, tarjeta=tarjeta, cada=max(2, int(round(1.1 * s["fps"]))))
        if C is not None:
            T, M = t, siluetas(C, t, s["giro"], cada_s=0.0)
    return {"G": np.zeros(0, np.uint8), "T": T, "M": M, "larga": True}


def _tramo(s, ini, dur, dur_toma, cola):
    """Lo que se mira de la toma (con lo de mas a cada lado): (de, hasta) en segundos."""
    tot = dur_toma or s["dur"] or (ini + dur + 1)
    return max(0.0, ini - ASAS_S - MARGEN_S), min(tot, ini + dur + max(ASAS_S, cola + 0.2) + MARGEN_S)


def _ya_quieta(G, T, ini, dur):
    """Un vistazo barato (un cuadro de cada dos, con el flujo): si ni la mitad de lo que se perdona se mueve, sobra buscar a la gente."""
    try:
        k0, k1 = int(np.searchsorted(T, ini - 1e-3)), int(np.searchsorted(T, ini + dur - 1e-3))
        if k1 - k0 < 12:
            return False
        a = firme.resumen(firme.regla([G[k] for k in range(k0, k1, 2)], T[k0:k1:2]))
        return a["tiembla"] < 0.5 * QUIETA[0] and a["balancea"] < 0.7 * QUIETA[1]
    except Exception:
        return False


def medir_de(v, ruta, ini, dur, hilos=4):
    """Las cuentas sobre lo que se leyo (mirar): por donde va la camara y por donde la persona."""
    G, T, M, s = v["G"], v["T"], v["M"], firme.sonda(ruta)
    alto = G.shape[1]
    pares = firme.seguir(G, hilos)
    per = firme.persona(T, pares, M, alto) if M else None
    if per and per["area"] < AREA_MIN:           # gente chiquita (un vuelo, un plano general): manda el fondo
        per = None
    k0, k1 = int(np.searchsorted(T, ini - 1e-3)), int(np.searchsorted(T, ini + dur - 1e-3))
    med = {"idt": "%s@%.1f" % (os.path.basename(ruta)[:24], ini), "T": T, "G": G, "alto": alto, "k0": k0,
           "k1": max(k0 + 2, min(k1, len(T))), "s": s, "per": per, "pares": pares}
    recorrer(med, per and per["fondo"])
    return med


def medir_larga(v, ruta, ini, dur, hilos=4, cola=0.0, tarjeta=(), dur_toma=None):
    """medir_de() para una toma larga: los puntos se siguen por trozos (el ultimo cuadro de uno es el primero del otro) y el recorrido de la
    camara es UNO para toda la toma, asi que no hay costuras. None si no se pudo leer."""
    s = firme.sonda(ruta)
    a, b = _tramo(s, ini, dur, dur_toma, cola)
    paso, t, T, pares, alto = 1.0 / s["fps"], a, None, [], 0
    from concurrent.futures import ThreadPoolExecutor
    lee = ThreadPoolExecutor(1)
    sig = lee.submit(firme.leer, ruta, t, min(TROZO_S, b - t) + paso, tarjeta=tarjeta, hilos=hilos)
    while True:
        G, tt = sig.result()
        if G is None:
            break
        alto = G.shape[1]
        if T is not None:
            i = int(np.argmin(np.abs(tt - T[-1])))
            if abs(tt[i] - T[-1]) > 0.3 * paso:
                return None
            G, tt = G[i:], tt[i:]
        if len(G) < 2:
            break
        T = tt if T is None else np.concatenate([T, tt[1:]])
        t, fin = T[-1] - 0.4 * paso, T[-1] >= b - 1.5 * paso
        if not fin:                              # el siguiente se lee mientras se siguen los puntos de este
            sig = lee.submit(firme.leer, ruta, t, min(TROZO_S, b - t) + paso, tarjeta=tarjeta, hilos=hilos)
        pares += firme.seguir(G, hilos)
        if fin:
            break
    lee.shutdown(wait=False)
    if T is None or T[-1] < ini + dur - 0.2:
        return None
    n = len(T)
    M = {}
    for k, m in v["M"].items():                  # las siluetas, cada una en su cuadro
        j = int(np.argmin(np.abs(T - float(v["T"][k]))))
        if abs(T[j] - float(v["T"][k])) < paso:
            M[j] = m
    per = firme.persona(T, pares, M, alto, ancla=True) if M else None
    if per and per["area"] < AREA_MIN:
        per = None
    k0, k1 = int(np.searchsorted(T, ini - 1e-3)), min(n, int(np.searchsorted(T, ini + dur - 1e-3)))
    med = {"idt": "%s@%.1f" % (os.path.basename(ruta)[:24], ini), "T": T, "G": None, "alto": alto, "k0": k0, "k1": k1, "s": s, "per": per,
           "pares": pares, "gente": None, "larga": True, "M": M}
    # la lectura es UN numero de la camara: la que mejor explica cuatro trozos de 4 s repartidos (con uno solo, un tiron la engañaba)
    med["suya_antes"] = abs(s["fps"] - s["r"]) > 1e-3 or s["r_txt"].endswith("/1")
    previa, fiar = _lectura_de(s)
    if fiar and not med["suya_antes"]:
        propia = previa
    else:
        w, suma = min(n - 1, int(4.0 * s["fps"])), {}
        for i in np.linspace(k0, max(k0, k1 - w), 4).astype(int):
            r = firme.recorrido(T[i:i + w + 1], pares[i:i + w], alto, fondo=per and per["fondo"][i:i + w], al_reves=med["suya_antes"])
            for q, c in r["lecturas"].items():
                suma[q] = suma.get(q, 0.0) + c
        x = np.array(sorted(suma))
        y = np.array([suma[q] for q in x])
        q = int(np.argmin(y))
        propia = float(x[q])
        if 0 < q < len(x) - 1 and y[q - 1] - 2 * y[q] + y[q + 1] > 0:
            propia += (x[1] - x[0]) * 0.5 * (y[q - 1] - y[q + 1]) / (y[q - 1] - 2 * y[q] + y[q + 1])
        propia /= 1000.0
        if suma[0.0] - y.min() < 60.0 and previa is not None and not med["suya_antes"]:
            propia = previa
    med.update(costes={}, lect={"suya": propia, "camara": previa if fiar else propia, "nada": 0.0},
               orden=["suya", "nada", "camara"] if med["suya_antes"] else ["camara", "suya", "nada"])
    recorrer(med, per and per["fondo"])
    return med


def medir(ruta, ini, dur, dur_toma=None, tarjeta=(), hilos=4, mascaras=None, cola=0.0, tipo=None):
    """Todo lo que hace falta saber de ese tramo. None si no se pudo leer."""
    v = mirar(ruta, ini, dur, dur_toma, tarjeta, mascaras, cola, tipo)
    return medir_de(v, ruta, ini, dur, hilos) if v else None


def recorrer(med, fondo, cual=None):
    """El recorrido de la camara con esos puntos (los del fondo, o todos si fondo es None). cual: con que lectura: la que mide esta toma
    ("suya"), la de su camara ("camara") o ninguna ("nada": el telefono que ya la corrige por dentro). None: la que toca primero."""
    T, alto, s = med["T"], med["alto"], med["s"]
    r = None
    if "costes" not in med:                      # lo que dice esta toma, una vez
        # un telefono lleva varias lentes (y ya corrige algo por dentro): primero la que mide la toma
        med["suya_antes"] = abs(s["fps"] - s["r"]) > 1e-3 or s["r_txt"].endswith("/1")
        previa, fiar = _lectura_de(s)
        if fiar and not med["suya_antes"]:       # una camara ya conocida: su lectura es siempre la misma
            r, gana = firme.recorrido(T, med["pares"], alto, lectura=previa, fondo=fondo), 0.0
            med["costes"] = {}
        else:
            r = firme.recorrido(T, med["pares"], alto, fondo=fondo, al_reves=med["suya_antes"])
            med["costes"] = r["lecturas"]
            gana = r["lecturas"][0.0] - min(r["lecturas"].values())
            previa, fiar = _lectura_de(s, r["lecturas"], med.get("idt") or "?")
        propia = r["lectura"] if gana > 60.0 or previa is None or med["suya_antes"] else previa
        med["lect"] = {"suya": propia, "camara": previa if fiar else propia, "nada": 0.0}
        med["orden"] = ["suya", "nada", "camara"] if med["suya_antes"] else ["camara", "suya", "nada"]
    x = med["lect"][cual or med["orden"][0]]
    if r is None or abs(x - r["lectura"]) > 2e-4:
        pares, st = med["pares"], 1 + sum(len(p) for p, _q in med["pares"]) // 250000        # (en una larga sobran puntos: con parte basta)
        if st > 1:
            pares = [(np.ascontiguousarray(p[::st]), np.ascontiguousarray(q[::st])) for p, q in pares]
            fondo = fondo and [q if q is None else q[::st] for q in fondo]
        r = firme.recorrido(T, pares, alto, lectura=x, fondo=fondo)
    med.update(curva=r["curva"], lectura=r["lectura"], votan=float(np.mean(r["votan"][med["k0"]:med["k1"]])), gente=None)
    per = med["per"]
    if per and per["area"] < 0.85 and (per["puntos"][med["k0"]:med["k1"] - 1] >= 10).mean() > 0.7:
        med["gente"] = firme.donde_va(per, r["curva"], T, r["lectura"], alto)[1]


# ------------------------------------------------------------------------------------------------------------- el filtro
def _ver(med, z, S, plan=None):
    q, l_, alto, T, G = med["curva"], med["lectura"], med["alto"], med["T"], med["G"]
    ks = range(med["k0"], med["k1"])
    N, P = [], []
    for k in ks:
        m = firme.mapa(q, T[k], l_, alto, S[k], z, firme.ANCHO, alto)
        if plan and k in plan:
            N.append(firme.cuadro(lambda j: G[j], k, T, q, l_, alto, S[k], z, plan[k]))
        else:
            N.append(cv2.remap(G[k], m[0], m[1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE))
        if med["per"]:
            P.append(cv2.remap(med["per"]["silueta"](k), m[0], m[1], cv2.INTER_LINEAR))
    return N, P or None


def _antes(med):
    if "antes" not in med:
        ks = range(med["k0"], med["k1"])
        sil = [med["per"]["silueta"](k) for k in ks] if med["per"] else None
        med["antes"] = firme.regla([med["G"][k] for k in ks], med["T"][med["k0"]:med["k1"]], sil)
    return med["antes"]


COSTURA_MAX = 24.0               # lo que puede diferir (niveles de gris) lo rellenado de lo que tiene al lado
HUECO_MAX = 0.004                # parte del cuadro que ningun vecino tapa (el ultimo pixel del borde)
DOBLA_MAX = 150.0                # (29-dic, mejora 3299) lo mas que la correccion puede doblar la imagen: ver firme.dobla
SALE_LARGA = 0.25                # % del ancho que se puede salir una toma larga en un latigazo (unos cuadros, barridos): se estira el borde


def _vale(med, z, S, extra=0.0):
    """(vale, numeros, por que no) de ese camino, visto con la otra regla."""
    antes = _antes(med)
    doblada = firme.dobla(med["curva"], med["T"][med["k0"]:med["k1"]], S[med["k0"]:med["k1"]])
    if doblada > DOBLA_MAX and _mejora(3299):
        return False, {"antes": firme.resumen(antes), "dobla": round(doblada, 1)}, "se doblaria la imagen"
    plan, costura, hueco = None, 0.0, 0.0
    if extra:
        T = med["T"]
        ks = range(max(0, med["k0"] - 2), min(len(T), med["k1"] + 2))
        plan, (costura, hueco) = firme.plan_relleno(med["G"], T, med["curva"], med["lectura"], med["alto"], S, z, ks,
                                                      topes=(COSTURA_MAX, HUECO_MAX))
        if costura > COSTURA_MAX or hueco > HUECO_MAX:
            return False, {"antes": firme.resumen(antes), "costura": costura, "hueco": hueco}, "el relleno del borde se notaria (costura %.0f, sin tapar %.1f%%)" % (
                costura, 100 * hueco)
    N, P = _ver(med, z, S, plan)
    desp = firme.regla(N, med["T"][med["k0"]:med["k1"]], P)
    a, d = firme.resumen(antes), firme.resumen(desp)
    ga, gd = firme.gelatina(antes), firme.gelatina(antes, desp)
    sale = firme.se_sale(med["curva"], med["T"][med["k0"]:med["k1"]], med["lectura"], med["alto"], S[med["k0"]:med["k1"]], z)
    num = {"antes": a, "despues": d, "gel": [round(ga[1], 2), round(gd[1], 2)], "gel_seguro": round(ga[2], 2), "gel_queda": round(gd[2], 2), "zoom": z, "sale": sale,
           "dobla": round(doblada, 1), "rellena": len(plan or ()), "costura": round(costura, 1), "hueco": hueco, "plan": plan}
    na = _nota(a["tiembla"], a["balancea"], a.get("p_tiembla", 0.0), a.get("p_balancea", 0.0))
    nd = _nota(d["tiembla"], d["balancea"], d.get("p_tiembla", 0.0), d.get("p_balancea", 0.0))
    if "p_tiembla" in a and "p_tiembla" not in d:
        nd = na
    porque = ""
    # con la camara como en un tripode, lo que se mueva la persona es suyo (baila, camina): no es un defecto
    quieta = d["tiembla"] <= 0.7 and d["balancea"] <= 8.0 and d["balancea"] <= 0.6 * a["balancea"]
    mitad = d["tiembla"] <= 0.5 * a["tiembla"]     # la camara tiembla la mitad o menos: lo que baile la gente de cerca pesa menos
    # (27-dic, VISTO en un paneo por las mesas: el fondo temblaba 61 % menos y los que pasaban andando tapaban la mejora) si el fondo
    # mejora de verdad en las dos cosas, basta con que la gente no salga perdiendo (su propio tope va aparte)
    claro = mitad and d["balancea"] <= 0.75 * a["balancea"]
    # (27-dic, VISTO en un retrato de cuerpo entero) lo que se mira es a ella: si queda clavada y el fondo no paga, es una mejora
    ella = bool(med["per"]) and med["per"]["area"] > 0.2 and d.get("p_tiembla", 9.0) <= 0.45 * a.get("p_tiembla", 0.0) and \
        d.get("p_balancea", 99.0) <= 0.85 * a.get("p_balancea", 0.0) and d["tiembla"] <= 1.15 * a["tiembla"] + 0.05 and d["balancea"] <= 1.05 * a["balancea"]
    if sale > (100.0 * firme.EXTRA + 1.0 if extra else SALE_LARGA if med.get("larga") else 0.02):
        porque = "se veria el borde"
    elif z > firme.ZOOM_MAX + 1e-6:
        porque = "acerca demasiado"
    elif d["tiembla"] > 0.8 * a["tiembla"] + 0.05 and not ella:
        porque = "el fondo no tiembla menos"
    elif d.get("p_tiembla", 0.0) > (1.3 if quieta else 1.2 if mitad else 1.05) * a.get("p_tiembla", 0.0) + 0.3:
        porque = "la persona tiembla mas"
    elif d["balancea"] > 1.15 * a["balancea"] + 2.5 or d.get("p_balancea", 0.0) > 1.4 * a.get("p_balancea", 0.0) + 4.0:
        porque = "se balancea mas"
    elif not quieta and nd > (1.05 if claro else 0.95 if mitad or ella else 0.8) * na:
        porque = "casi no mejora"
    elif abs(gd[1]) > max(abs(ga[1]), 0.35) + 0.1 + min(0.6, 0.5 * max(0.0, a["tiembla"] - d["tiembla"])) and abs(gd[2]) > 0.2:
        porque = "queda mas gelatina"        # (sin relacion clara con la camara, es ruido; y medio pixel mas de gelatina no se ve si el temblor baja uno: 27-dic, en un vuelo)
    elif d["estira"] > 1.5 * a["estira"] + 0.5:     # (esta se ensucia con la gente y la profundidad: solo lo gordo)
        porque = "se estira"
    if porque in ("el fondo no tiembla menos", "casi no mejora", "se balancea mas") and a["tiembla"] > 1.0:
        # el humo y las luces que se mueven engañan al flujo: otra medida antes de descartarla
        ks, T = range(med["k0"], med["k1"]), med["T"][med["k0"]:med["k1"]]
        if "fase" not in med:
            sil = [med["per"]["silueta"](k) for k in ks] if med["per"] else None
            med["fase"] = firme.resumen(firme.regla_fase([med["G"][k] for k in ks], T, sil))
        f0, f1 = med["fase"], firme.resumen(firme.regla_fase(N, T, P))
        num["fase"] = [round(f0["tiembla"], 2), round(f1["tiembla"], 2)]
        if f1["tiembla"] <= 0.45 * f0["tiembla"] and f1["balancea"] <= 0.8 * f0["balancea"] and \
                d.get("p_tiembla", 0.0) <= 1.05 * a.get("p_tiembla", 0.0) + 0.3:
            porque = ""
    return not porque, num, porque


DECIDE_S = 45.0                  # una toma que no sale no se lleva el armado: pasado esto, no se prueban mas caminos


def _afinada(med, num):
    """La lectura que dejaria la toma sin gelatina, segun lo que quedo (27-dic, VISTO en la prueba a ciegas: dos camaras de la misma marca comparten
    ficha y una se corregia de mas). Lo que queda es lo que falto o sobro de correccion: regla de tres. None si no hay nada que afinar."""
    g0, g1 = num.get("gel") or (0.0, 0.0)
    if abs(g1) < 0.45 or abs(num.get("gel_queda") or 0.0) < 0.2 or abs(g0 - g1) < 0.5 or abs(med["lectura"]) < 0.004:
        return None
    x = med["lectura"] * g0 / (g0 - g1)
    return x if -0.02 < x < 0.03 and abs(x - med["lectura"]) > 0.0015 else None


def decidir(med):
    """{"modo": FONDO | PERSONA | NADA, "zoom", "S", "por", "numeros"} de lo medido."""
    a = firme.resumen(_antes(med))
    if a["tiembla"] < QUIETA[0] and a["balancea"] < QUIETA[1] and a.get("p_balancea", 0.0) < 2 * QUIETA[1]:
        return {"modo": "NADA", "por": "ya esta firme", "numeros": {"antes": a}}
    ultimo, t0 = {"modo": "NADA", "por": "no se pudo medir la camara", "numeros": {"antes": a}}, time.time()
    fondo, intentos = med["per"]["fondo"] if med["per"] else None, []
    vueltas = []
    for q in med["orden"]:                       # cada lectura que de verdad cambie algo
        if all(abs(med["lect"][q] - med["lect"][w]) > 0.003 for _f, w in vueltas):
            vueltas.append((fondo, q))
    if med["per"]:                               # con todos los puntos, si con el fondo solo no sale (la gente llena el cuadro)
        vueltas.append((None, med["orden"][0]))
    n, hechas = -1, []
    while vueltas:
        fo, su, desde = (tuple(vueltas.pop(0)) + (0,))[:3]
        n += 1
        if n and time.time() - t0 > DECIDE_S:
            break
        if n:
            recorrer(med, fo, su)
        hechas.append((fo is None, med["lectura"]))
        if med["votan"] < 0.25:
            continue
        justo, (t, b) = planes(med)
        prueba = [(x, 0.0) for x in justo]
        if RELLENO and _mejora(3121) and (t > 0.35 or b > 6.0):     # el recorte no alcanza: con el borde rellenado; si se notara, sin el
            prueba = [(x, firme.EXTRA) for x in planes(med, firme.EXTRA)[0]] + prueba
        no_rellena = False
        for q, ((modo, z, S), extra) in enumerate(prueba):
            if q < desde:
                continue
            if extra and no_rellena:             # si con un camino el relleno se notaba, con el otro tambien
                continue
            vale, num, porque = _vale(med, z, S, extra)
            no_rellena = no_rellena or "se notaria" in porque
            plan = num.pop("plan", None)
            if vale:
                d = {"modo": modo, "zoom": z, "S": S, "plan": plan, "por": "", "numeros": num,
                     "todos": fo is None and bool(med["per"]), "intentos": intentos}
                x = _afinada(med, num) if time.time() - t0 < DECIDE_S else None
                if x is not None:                # queda gelatina: otra vez, con la lectura que la quitaria, y se queda la mejor
                    era = {w: med[w] for w in ("curva", "lectura", "votan", "gente")}
                    med["lect"]["afinada"] = x
                    recorrer(med, fo, "afinada")
                    for (m2, z2, s2) in [o for o in planes(med, extra)[0] if o[0] == modo][:1]:
                        v2, n2, _por = _vale(med, z2, s2, extra)
                        p2 = n2.pop("plan", None)
                        if v2 and abs(n2["gel"][1]) < 0.7 * abs(num["gel"][1]) and n2["despues"]["tiembla"] <= 1.1 * num["despues"]["tiembla"] + 0.05:
                            n2["afinada"] = [round(era["lectura"] * 1e3, 1), round(x * 1e3, 1), num["gel"][1]]
                            return dict(d, zoom=z2, S=s2, plan=p2, numeros=n2)
                    med.update(era)
                return d
            intentos.append("%s %d%s: %s" % (modo, n + 1, " con relleno" if extra else "", porque))
            ultimo = {"modo": "NADA", "por": porque, "numeros": num, "intentos": intentos}
            if porque == "queda mas gelatina":   # antes que otro camino con esta lectura, la que la quitaria (regla de tres); y si no, se vuelve
                g0, g1 = num["gel"]
                x = med["lectura"] * g0 / (g0 - g1) if abs(g0 - g1) > 0.3 else None
                if x is not None and -0.02 < x < 0.03 and all(abs(x - l_) > 0.002 for f_, l_ in hechas if f_ == (fo is None)):
                    med["lect"]["t%d" % n] = x
                    vueltas[:0] = [(fo, "t%d" % n), (fo, su, q + 1)]
                    break
    return ultimo


def _trozo(med, i, j, G=None):
    """Los cuadros i a j de una toma larga, como si fueran una toma."""
    per, g = med["per"], med["gente"]
    if per and G is None:                         # a quien se sigue, visto en esta ventana: en un minuto pasan otras personas
        g = None
        p = firme.persona(med["T"][i:j], med["pares"][i:j - 1], {k - i: m for k, m in med["M"].items() if i <= k < j}, med["alto"])
        if p and AREA_MIN <= p["area"] < 0.85 and (p["puntos"] >= 10).mean() > 0.7:
            g = firme.donde_va(p, med["curva"], med["T"][i:j], med["lectura"], med["alto"])[1]
    else:
        g = g and (g[0][i:j], g[1][i:j])
    q = dict(med, T=med["T"][i:j], G=G, k0=min(j - i - 2, max(0, med["k0"] - i)), k1=max(2, min(j, med["k1"]) - i),
             gente=g, per=per and dict(per, silueta=lambda k: per["silueta"](k + i)))
    for x in ("antes", "fase"):
        q.pop(x, None)
    return q


def plan_largo(med, solo_fondo=False):
    """El recorrido de una toma larga: por ventanas de 12 s, y cada una sale de donde iba la anterior (sus ultimos 3 s se tiran: la siguiente ya
    ve lo que viene despues). Un solo acercamiento para toda la toma. (modo, z, S) o None."""
    n, f = len(med["T"]), med["s"]["fps"]
    lar, ve = int(min(12.0 * f, 420)), int(min(3.0 * f, 105))
    vent = [(i, min(n, i + lar)) for i in range(0, max(1, n - ve), lar - ve - 4)]
    z = 1.0
    for i, j in vent[::max(1, len(vent) // 4)]:                       # el que pide la ventana que mas pide
        ops = planes(_trozo(med, i, j))[0]
        z = max([z] + [o[1] for o in ops[:1]] or [firme.ZOOM_MAX])
        if z >= firme.ZOOM_MAX - 1e-6:
            break
    S, modos = None, []
    for i, j in vent:
        ops = [o for o in planes(_trozo(med, i, j), zoom=z, sigue=None if S is None else S[i:i + 4])[0] if o[0] == "FONDO" or not solo_fondo]
        if not ops:
            return None
        if S is None:
            S = np.zeros((n, ops[0][2].shape[1]))
        S[i if i == 0 else i + 4:j] = ops[0][2][0 if i == 0 else 4:]
        modos.append(ops[0][0])
    return ("PERSONA" if modos.count("PERSONA") > len(modos) / 2 else "FONDO"), z, S


def decidir_larga(med, ruta, tarjeta=(), hilos=4):
    """decidir() de una toma larga: el filtro mira cinco ventanas de 3 s repartidas. Se queda si va bien en casi todas y en ninguna va peor."""
    T, k0, k1, w = med["T"], med["k0"], med["k1"], int(3.0 * med["s"]["fps"])
    vent, antes = [], []
    for i in np.linspace(k0, max(k0, k1 - w), 5).astype(int):
        G, t = firme.leer(ruta, float(T[i]) - 0.4 / med["s"]["fps"], w / med["s"]["fps"], tarjeta=tarjeta, hilos=hilos)
        if G is None or abs(t[0] - T[i]) > 0.3 / med["s"]["fps"]:
            continue
        j = min(len(T), i + len(G))
        q = _trozo(med, int(i), j, G[:j - i])
        q.update(k0=0, k1=j - i)
        vent.append((int(i), j, q))
        antes.append(firme.resumen(_antes(q)))
    if len(vent) < 3:
        return {"modo": "NADA", "por": "no se pudo leer"}
    medio = lambda L: {k: float(np.median([x[k] for x in L if k in x])) for k in L[0]}                # noqa: E731
    if all(a["tiembla"] < QUIETA[0] and a["balancea"] < QUIETA[1] for a in antes):
        return {"modo": "NADA", "por": "ya esta firme", "numeros": {"antes": medio(antes)}}
    ultimo, intentos, t0 = {"modo": "NADA", "por": "no se pudo medir la camara", "numeros": {"antes": medio(antes)}}, [], time.time()
    vueltas = [q for n, q in enumerate(med["orden"]) if all(abs(med["lect"][q] - med["lect"][w_]) > 0.003 for w_ in med["orden"][:n])][:2]
    mejor = None
    for n, cual in enumerate(vueltas):
        if n and (time.time() - t0 > 2 * DECIDE_S or mejor and abs(mejor["numeros"]["gel"][1]) < 0.35 and mejor["nota"] < 0.8):
            break
        if n:
            recorrer(med, med["per"] and med["per"]["fondo"], cual)
        if med["votan"] < 0.25:
            continue
        for solo in (False, True) if med["gente"] else (False,):
            x = plan_largo(med, solo)
            if x is None:
                continue
            modo, z, S = x
            if firme.se_sale(med["curva"], T[k0:k1], med["lectura"], med["alto"], S[k0:k1], z) > SALE_LARGA:
                intentos.append("%s %d: se veria el borde" % (modo, n + 1))
                ultimo = dict(ultimo, por="se veria el borde", intentos=intentos)
                continue
            # (29-dic, mejora 3299; VISTO en el baile del novio con su mama, a los 7 s de una toma de 38) TODA la toma, no solo las cinco ventanas: en un rato
            # a oscuras se quedaba sin puntos que seguir, inventaba la camara y el fondo salia hecho un remolino
            doblada = firme.dobla(med["curva"], T[k0:k1], S[k0:k1])
            if doblada > DOBLA_MAX and _mejora(3299):
                intentos.append("%s %d: se doblaria la imagen (%.0f)" % (modo, n + 1, doblada))
                ultimo = dict(ultimo, por="se doblaria la imagen", intentos=intentos)
                continue
            bien, peor, por, num = 0, "", "", []
            for i, j, q in vent:
                q = dict(q, curva=med["curva"], lectura=med["lectura"])
                vale, m, porque = _vale(q, z, S[i:j])
                num.append(m)
                gel = porque == "queda mas gelatina"           # (la gente que cruza la confunde en una ventana: se mira la de siempre, abajo)
                bien += vale or gel
                if not vale and not gel:
                    por = porque
                    a, d = m["antes"], m.get("despues") or m["antes"]
                    if porque in ("se veria el borde", "acerca demasiado") or d["tiembla"] > 1.15 * a["tiembla"] + 0.15 or \
                            d.get("p_tiembla", 0.0) > 1.3 * a.get("p_tiembla", 0.0) + 0.4:
                        peor = porque
            nums = {"antes": medio([m["antes"] for m in num]), "despues": medio([m["despues"] for m in num if "despues" in m] or [num[0]["antes"]]),
                    "ventanas": "%d de %d" % (bien, len(vent)), "dobla": round(doblada, 1), "gel": [round(float(np.median([m["gel"][e] for m in num if "gel" in m] or [0.0])), 2) for e in (0, 1)]}
            g0, g1 = [float(np.median([abs(m["gel"][e]) for m in num if "gel" in m] or [0.0])) for e in (0, 1)]
            baja = nums["antes"]["tiembla"] - nums["despues"]["tiembla"]           # (como en _vale: medio pixel no se ve si el temblor baja uno)
            if not peor and g1 > max(g0, 0.35) + 0.1 + min(0.6, 0.5 * max(0.0, baja)):
                peor = "queda mas gelatina"
            if not peor and bien >= 0.6 * len(vent):
                d = {"modo": modo, "zoom": z, "S": S, "plan": None, "por": "", "numeros": nums, "intentos": intentos, "curva": med["curva"],
                     "lectura": med["lectura"], "nota": g1 + nums["despues"]["tiembla"]}
                if mejor is None or d["nota"] < 0.85 * mejor["nota"]:
                    mejor = d
                break                                # (el otro camino no; otra lectura de la camara, si queda gelatina)
            intentos.append("%s %d: %s (%s)" % (modo, n + 1, peor or por, nums["ventanas"]))
            ultimo = {"modo": "NADA", "por": peor or por, "numeros": nums, "intentos": intentos}
    if mejor:                                    # el archivo se hace con la lectura con que quedo mejor
        med.update(curva=mejor.pop("curva"), lectura=mejor.pop("lectura"))
    return mejor or ultimo


# ------------------------------------------------------------------------------------------------------------- archivos
def carpeta_archivos():
    """Donde quedan las tomas corregidas: al lado de los proxies (con casa, dentro de ella). La linea las usa: no se borran."""
    if os.environ.get("TRAILER_DATOS"):
        return os.path.join(carpeta(), "archivos")
    if rutas.CASA:
        return os.path.join(rutas.CASA, "Tomas firmes")
    return os.path.join(rutas.carpeta_videos(), "TOMAS FIRMES TRAILER AUTOMATICO")


def _cabe():
    """Si en el disco de los archivos queda sitio para seguir haciendolos."""
    import shutil
    d = carpeta_archivos()
    while not os.path.isdir(d) and os.path.dirname(d) != d:
        d = os.path.dirname(d)
    try:
        return shutil.disk_usage(d).free > LIBRE_GB * 1e9
    except OSError:
        return True


def _limpia_restos():
    """Los archivos a medio hacer que dejo un armado cortado (cancelar, un apagon): solo los de hace mas de dos horas."""
    try:
        for e in os.scandir(carpeta_archivos()):
            if e.name.endswith(".haciendo.mov") and time.time() - e.stat().st_mtime > 7200:
                os.remove(e.path)
    except OSError:
        pass


def _hoy(ruta):
    """Esa toma, con el nombre que tenga hoy (el armado las renombra en su sitio)."""
    if ruta and not os.path.isfile(ruta):
        try:
            import motor
            q = motor.nombres_de_hoy().get(os.path.normcase(os.path.abspath(ruta)))
            return q if q and os.path.isfile(q) else ruta
        except Exception:
            pass
    return ruta


def _nombre(ruta, a, idt, i0, n_):
    """(27-dic, VISTO en un vertical: dos planos de la misma toma con 0,05 s de diferencia se pisaban el archivo) lleva su primer cuadro y cuantos."""
    n = os.path.splitext(os.path.basename(ruta))[0]
    return "%s - FIRME %s S %s %d-%d.mov" % (n[:64].strip(), ("%.1f" % a).replace(".", ","), idt[:6], i0, n_)


def _memoria(idt):
    d = _json(os.path.join(carpeta(), idt + ".json"), {})
    return d if d.get("version") == VERSION else {"version": VERSION, "tramos": []}


def guardado(ruta, ini, dur, idt=None, cola=0.0):
    """Lo ya decidido para ese trozo (o para uno que lo contiene), o None."""
    idt = idt or _toma_id(ruta)
    for t in _memoria(idt)["tramos"]:
        if t["modo"] == "NADA":
            # lo que se dejo como estaba sirve para casi el mismo trozo
            if abs(t["ini"] - ini) < 0.4 and abs(t["dur"] - dur) < 0.6:
                return t
        elif t["dur"] > LARGO_MAX_S and "dobla" not in (t.get("numeros") or {}) and _mejora(3299):
            continue                             # (una larga de antes de mirarla entera: se vuelve a decidir)
        elif t["ini"] - 0.3 <= ini and ini + dur <= t["ini"] + t["dur"] + 0.3 and t["a"] <= ini and \
                ini + dur + cola <= t["b"] + 1e-3 and os.path.isfile(t["archivo"]):
            return t
    return None


def _apunta(idt, t):
    with _LLAVE:
        d = _memoria(idt)
        d["tramos"] = [x for x in d["tramos"] if abs(x["ini"] - t["ini"]) > 1e-3 or abs(x["dur"] - t["dur"]) > 1e-3] + [t]
        _guarda(os.path.join(carpeta(), idt + ".json"), d)


def _indice(f, ruta):
    """De que toma es cada archivo (y desde que segundo): lo miran la revision y las carpetas (original)."""
    with _LLAVE:
        d = _json(os.path.join(carpeta(), "indice.json"), {})
        n = os.path.basename(f["archivo"])
        if d.get(n) != [ruta, f["a"]]:
            d[n] = [ruta, f["a"]]
            _guarda(os.path.join(carpeta(), "indice.json"), d)


def original(ruta):
    """(la toma de la que sale ese archivo corregido, segundo de ella en que empieza); si no es uno, (ruta, 0.0)."""
    x = _json(os.path.join(carpeta(), "indice.json"), {}).get(os.path.basename(ruta or ""))
    return (_hoy(x[0]), float(x[1])) if x else (ruta, 0.0)


def original_de(nombre, hay=None):
    """La toma original de un archivo corregido que ya no esta (motor.reenlazar), o None. hay: {nombre en minusculas: carpeta} donde
    buscarla por su nombre, si es de otra computadora y aqui no hay apunte."""
    import re
    nombre = os.path.basename(nombre or "")
    x = _json(os.path.join(carpeta(), "indice.json"), {}).get(nombre)
    if x and os.path.isfile(_hoy(x[0])):
        return _hoy(x[0])
    m = re.match(r"(.+) - FIRME [\d,]+ S [0-9a-f]{6}( \d+-\d+)?( \(\d+\))?\.mov$", nombre)
    if m:
        for n, d in (hay or {}).items():
            if os.path.splitext(n)[0][:64].strip() == m.group(1).lower() and n.endswith((".mov", ".mp4", ".mxf", ".mts", ".m4v")):
                return os.path.join(d, n)
    return None


def rehacer(nombres, log=print):
    """Hace otra vez, en su sitio y con su mismo nombre, los archivos corregidos que ya no estan (se borraron con la cache): el video ya
    armado queda como estaba. Devuelve los nombres que volvieron."""
    de, van = _json(os.path.join(carpeta(), "indice.json"), {}), {}
    for n in nombres:
        n = os.path.basename(n)
        x = de.get(n)
        toma = _hoy(x[0]) if x else ""
        if not toma or not os.path.isfile(toma):
            continue
        for t in _memoria(_toma_id(toma))["tramos"]:
            if t.get("archivo") and os.path.basename(t["archivo"]) == n:
                van[n] = {"ruta": toma, "ini": t["ini"], "dur": t["dur"], "cola": float(t.get("cola") or 0.0), "tipo": t.get("tipo")}
    if not van:
        return []
    log("Faltan %d tomas firmes: se hacen otra vez (unos %d s)..." % (len(van), 6 * len(van)))
    hechas = preparar(list(van.values()), log, tope_s=max(TOPE_S, 20.0 * len(van)))
    return [n for n, g in zip(van, hechas) if g and os.path.basename(g["archivo"]) == n and os.path.isfile(g["archivo"])]


def quitar_mala(proyecto, motivo, log=print):
    """(27-dic) DaVinci no pudo leer un archivo corregido (lo nombra en `motivo`) y el video no sale: se hace otra vez, y si no se puede va la
    toma original. True si cambio alguno: entonces vale la pena renderizar otra vez."""
    import re
    malas = set(re.findall(r"FIRME [\d,]+ S [0-9a-f]{6}(?: \d+-\d+)?(?: \(\d+\))?\.mov", motivo or ""))
    if not malas:
        return False
    n, de = 0, _json(os.path.join(carpeta(), "indice.json"), {})

    def mira(f):
        for c in f.GetClipList() or []:
            nombre = os.path.basename(c.GetClipProperty("File Path") or "")
            if any(nombre.endswith(q) for q in malas):
                yield c, nombre
        for s in f.GetSubFolderList() or []:
            yield from mira(s)
    for c, nombre in list(mira(proyecto.GetMediaPool().GetRootFolder())):
        toma, g = _hoy((de.get(nombre) or [None])[0]), None
        if not toma or not os.path.isfile(toma):
            continue
        idt = _toma_id(toma)
        d = _memoria(idt)
        t = next((x for x in d["tramos"] if x.get("archivo") and os.path.basename(x["archivo"]) == nombre), None)
        if t:
            with _LLAVE:
                d["tramos"] = [x for x in d["tramos"] if x is not t]
                _guarda(os.path.join(carpeta(), idt + ".json"), d)
            g = preparar([{"ruta": toma, "ini": t["ini"], "dur": t["dur"], "cola": float(t.get("cola") or 0.0), "tipo": t.get("tipo")}], log)[0]
        va = g["archivo"] if g and g["desde"] == t["desde"] and g["n"] == t["n"] else toma
        if c.ReplaceClip(va):
            n += 1
            log("  %s: DaVinci no pudo leerla; va %s." % (nombre[:60], "hecha otra vez" if va != toma else "como se grabo"))
    return n > 0


def de_otros_eventos(carpetas):
    """Los archivos corregidos que no son de esas carpetas (las del evento de ahora): lo que «Borrar cache» puede quitar. Al volver a abrir
    uno de esos eventos se hacen otra vez, solos (motor.reenlazar, rehacer)."""
    d, suyas = carpeta_archivos(), tuple(os.path.normcase(os.path.normpath(c)) + os.sep for c in carpetas or [])
    if not suyas or not os.path.isdir(d):
        return []
    de = _json(os.path.join(carpeta(), "indice.json"), {})
    return [e.path for e in os.scandir(d) if e.is_file() and " - FIRME " in e.name and e.name.endswith(".mov") and
            not os.path.normcase(os.path.normpath((de.get(e.name) or [suyas[0] + "x"])[0])).startswith(suyas)]


def rejilla_de(s, T, a, b):
    """Los cuadros del archivo: (primer cuadro de la toma, ritmo en texto, cuadros por segundo, indices de T, veces que va cada
    uno). Las camaras van parejas: uno por uno. Las del telefono no: van a su ritmo mas rapido, repitiendo donde no grabo (asi no se
    pierde ninguno; en la linea caen en el mismo segundo: probado)."""
    pas = np.diff(T)
    if len(pas) and float(pas.max()) < 1.3 * float(np.median(pas)) and abs(s["fps"] - s["r"]) < 0.02 * s["r"]:
        fps = s["r"]
        ks = np.where((T >= a - 1e-3) & (T <= b + 1e-3))[0]
        return int(round(T[ks[0]] * fps)), s["r_txt"], fps, ks, None
    txt, fps = ritmo_parejo(pas)
    i0, i1 = int(math.ceil(max(a, T[0]) * fps - 1e-6)), int(math.floor(min(b, T[-1]) * fps))
    de = np.searchsorted(T, np.arange(i0, i1 + 1) / fps + 1e-4, side="right") - 1
    ks = np.arange(de[0], de[-1] + 1)
    return i0, txt, fps, ks, np.bincount(de - de[0], minlength=len(ks))


def ritmo_parejo(pasos):
    """El ritmo normal que alcanza para el cuadro mas corto de una toma que no va pareja: (texto, cuadros por segundo)."""
    v = 1.0 / float(np.percentile(pasos, 5))
    for txt, x in (("24000/1001", 24000 / 1001.0), ("25/1", 25.0), ("30/1", 30.0), ("60/1", 60.0), ("120/1", 120.0)):
        if v <= x * 1.02:
            return txt, x
    return "240/1", 240.0


def hacer(ruta, med, d, ini, dur, idt, tarjeta=(), cola=0.0):
    """El archivo corregido de lo que se decidio. Devuelve el apunte (tambien si no salio: entonces NADA)."""
    import firme_archivo
    T, s = med["T"], med["s"]
    a, b = max(float(T[0]), ini - ASAS_S), min(float(T[-1]), ini + dur + max(ASAS_S, cola + 0.2))
    i0, ritmo, fps, ks, veces = rejilla_de(s, T, a, b)
    sal = os.path.join(carpeta_archivos(), _nombre(ruta, i0 / fps, idt, i0, int(veces.sum()) if veces is not None else len(ks)))
    os.makedirs(os.path.dirname(sal), exist_ok=True)
    base, v_ = os.path.splitext(sal)[0], 2
    while os.path.exists(sal):                   # uno que ya este (de otra vez, o roto y abierto en DaVinci) no se pisa
        sal, v_ = "%s (%d).mov" % (base, v_), v_ + 1
    # el plan de relleno, contado desde el primer cuadro del archivo (un vecino que quede fuera de el no sirve: se tapa con los demas)
    p0 = int(ks[0])
    plan = {k - p0: [(x[0] - p0,) + tuple(x[1:]) for x in v if 0 <= x[0] - p0 < len(ks)]
            for k, v in (d.get("plan") or {}).items() if 0 <= k - p0 < len(ks)}
    bien = firme_archivo.hacer(ruta, sal, T[ks], med["curva"], med["lectura"], d["S"][ks], d["zoom"], med["alto"], repite=veces,
                               ritmo=ritmo, desde=i0, tarjeta=tarjeta, plan=plan)
    n = int(veces.sum()) if veces is not None else len(ks)
    if not bien:
        return {"modo": "NADA", "por": "no se pudo hacer el archivo", "ini": ini, "dur": dur, "pasajero": True}
    return {"modo": d["modo"], "zoom": d["zoom"], "ini": ini, "dur": dur, "archivo": sal, "desde": i0, "fps": fps, "n": n,
            "a": i0 / fps, "b": (i0 + n) / fps, "ruta": ruta, "cola": cola, "numeros": d["numeros"]}


def _uno(v, p, idt):
    """De lo leido (mirar) al apunte, con su archivo si toca. Aqui no se usa la tarjeta salvo para leer y codificar el video."""
    import rendimiento
    ini, dur, cola, t = p["ini"], p["dur"], float(p.get("cola") or 0.0), [time.time()]
    if v.get("larga"):
        with rendimiento.decodificar(p["ruta"]) as gpu:
            med = medir_larga(v, p["ruta"], ini, dur, HILOS, cola, gpu, p.get("dur_toma"))
            t.append(time.time())
            d = decidir_larga(med, p["ruta"], gpu, HILOS) if med else {"modo": "NADA", "por": "no se pudo leer"}
    else:
        med = medir_de(v, p["ruta"], ini, dur, HILOS)
        t.append(time.time())
        d = decidir(med)
    t.append(time.time())
    if d["modo"] == "NADA":
        g = {"modo": "NADA", "por": d.get("por"), "numeros": d.get("numeros"), "ini": ini, "dur": dur}
    else:
        with rendimiento.decodificar(p["ruta"]) as gpu:
            g = hacer(p["ruta"], med, d, ini, dur, idt, tarjeta=gpu, cola=cola)
    t.append(time.time())
    return dict(g, tipo=p.get("tipo"), seg=[round(b - a, 1) for a, b in zip(t, t[1:])])       # medir, decidir y hacer: para saber en que se va el tiempo


def con_su_cabeza(planos, out, log=print):
    """(27-dic, mejora 3163; VISTO en la Horizontal 2 de la boda 62, a los 1:04: la camara subia del piso a la novia con su papa y, al quedarse quieta la toma, los
    dejo tres segundos del cuello para abajo; como se grabo, se les ve) La toma firme que le quita la cabeza a quien manda no entra: va como se grabo. Se mira
    en el archivo ya corregido, tres cuadros, y solo si ahi falta se compara con la toma. Lo mirado se recuerda por archivo. Devuelve cuantas quito."""
    import json
    import cabezas
    import orientacion
    from concurrent.futures import ThreadPoolExecutor
    van = [k for k, (p, g) in enumerate(zip(planos, out)) if p and g and g.get("modo") != "NADA" and g.get("archivo") and os.path.isfile(g["archivo"])]
    apunte = os.path.join(rutas.DATOS, "tomas_firmes", "cabezas.json")
    try:
        with open(apunte, encoding="utf-8") as f:
            sabe = json.load(f)
    except (OSError, ValueError):
        sabe = {}
    clave = lambda k: "%s|%.1f|%.1f" % (os.path.basename(out[k]["archivo"]), planos[k]["ini"], planos[k]["dur"])      # noqa: E731
    faltan = [k for k in van if clave(k) not in sabe]
    if faltan and cabezas.disponible(3163):
        partes = (0.2, 0.5, 0.8)

        def fuera(pide):
            """[cuantos de los tres cuadros de cada plano no ensenan la cabeza de quien manda], None donde no se sabe"""
            with ThreadPoolExecutor(6) as ex:
                ims = list(ex.map(lambda x: orientacion._cuadro(x[0], max(0.0, x[1]), 640), pide))
            v = iter(cabezas.cuadros([i for i in ims if i is not None], log))
            v = [next(v) if i is not None else None for i in ims]
            return [None if any(x is None for x in v[i:i + 3]) else sum(1 for x in v[i:i + 3] if x[0] >= cabezas.CORTE_MALO) for i in range(0, len(v), 3)]
        firme_ = fuera([(out[k]["archivo"], planos[k]["ini"] + planos[k]["dur"] * x - out[k]["a"]) for k in faltan for x in partes])
        malas = [k for k, n in zip(faltan, firme_) if n is not None and n >= 2]
        toma = dict(zip(malas, fuera([(planos[k]["ruta"], planos[k]["ini"] + planos[k]["dur"] * x) for k in malas for x in partes]) if malas else ()))
        for k, n in zip(faltan, firme_):
            if n is not None:
                sabe[clave(k)] = bool(n >= 2 and toma.get(k) is not None and toma[k] < n)
        cabezas.soltar()
        os.makedirs(os.path.dirname(apunte), exist_ok=True)
        with open(apunte + ".parte", "w", encoding="utf-8") as f:
            json.dump(sabe, f)
        os.replace(apunte + ".parte", apunte)
    quita = [k for k in van if sabe.get(clave(k))]
    for k in quita:
        out[k] = None                            # (28-dic, VISTO en la boda 62: aqui quedaba un apunte SIN archivo, importar() fallaba y por UNA no entraba NINGUNA)
    if quita:
        log("  tomas firmes: %d van como se grabaron: al quedar quietas, a alguien se le iba la cabeza." % len(quita))
    return len(quita)


HILOS = int(os.environ.get("FIRMES_HILOS") or 4)
_SENIA = "FIRME-HECHA "


def obrero():
    """Un proceso que hace las cuentas (trailer_xv.py --firmes): una linea JSON por plano en la entrada, una por la salida. Las cuentas de
    Python van de una en una dentro de un proceso (MEDIDO: 59 planos, 10 min con cuatro hilos)."""
    import io
    import mcp_puente
    cv2.setNumThreads(HILOS)
    ent, sal = mcp_puente._std()                 # (27-dic) el programa instalado no tiene consola: ahi sys.stdin y sys.stdout pueden no estar
    sal = io.BufferedWriter(sal) if isinstance(sal, io.FileIO) else sal
    for linea in iter(ent.readline, b""):
        t = json.loads(linea)
        try:
            with np.load(t["vista"]) as z:
                v = {"G": z["G"], "T": z["T"], "M": {int(k): m.astype(np.float32) / 255.0 for k, m in zip(z["ks"], z["M"])}, "larga": "larga" in z}
            g = _uno(v, t["p"], t["idt"])
        except Exception as ex:
            g = {"modo": "NADA", "por": "fallo: %s" % str(ex)[:80], "pasajero": True}
        sal.write((_SENIA + json.dumps({"g": g}, default=float) + "\n").encode("ascii"))
        sal.flush()
    return 0


class _Obrero:
    """El otro lado de obrero(): se abre a la primera y se cierra solo."""

    def __init__(self, hilos):
        self.p, self.hilos = None, hilos

    def pide(self, t):
        import subprocess
        import sys
        if self.p is None or self.p.poll() is not None:
            cmd = [sys.executable] if rutas.CONGELADO else [sys.executable, os.path.join(rutas.PROGRAMA, "interfaz", "trailer_xv.py")]
            ent = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", FIRMES_HILOS=str(self.hilos),
                       PYTHONIOENCODING="utf-8")
            self.p = subprocess.Popen(cmd + ["--firmes"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ent,
                                      creationflags=rutas.SIN_VENTANA)
        self.p.stdin.write((json.dumps(t, ensure_ascii=True) + "\n").encode("ascii"))
        self.p.stdin.flush()
        for linea in self.p.stdout:
            linea = linea.decode("utf-8", "replace")
            if linea.startswith(_SENIA):
                return json.loads(linea[len(_SENIA):])["g"]
        raise RuntimeError("el proceso de las cuentas se cerro")

    def cierra(self, ya=False):
        if self.p is not None and self.p.poll() is None:
            try:
                self.p.kill() if ya else self.p.stdin.close()
            except OSError:
                pass


def _cuantos():
    """(procesos de cuentas, hilos de cada uno) para este equipo."""
    n = os.cpu_count() or 4
    try:
        import rendimiento
        if rendimiento.liviano():
            return 2, 2
    except Exception:
        pass
    k = max(2, min(8, n // 4))
    return k, max(2, n // (2 * k))


def segundos(salen, est):
    """Lo que tardara dejar firmes las tomas de esos videos {etiqueta: lo que dura}, para el «faltan X min». 0 si ese evento ya las tiene
    (se guardan). MEDIDO: de 4 a 8 s por plano; un trailer lleva uno cada 2 s y un video largo, uno cada 5."""
    if not salen or not activo():
        return 0.0
    try:
        suyas = tuple(os.path.normcase(os.path.normpath(c)) + os.sep for c in (est or {}).get("carpetas") or [])
        hechas = _json(os.path.join(carpeta(), "indice.json"), {}).values()
        if not suyas or sum(1 for x in hechas if os.path.normcase(os.path.normpath(x[0])).startswith(suyas)) >= 20:
            return 0.0
        import rendimiento
        cada = 12.0 if rendimiento.liviano() else 5.0
    except Exception:
        return 0.0
    # (los largos llevan tomas de un minuto: MEDIDO, casi lo que dura el video)
    return sum(0.9 * float(d) * cada / 5.0 if float(d) >= 480 else min(TOPE_S, cada * float(d) / 2.2) for d in salen.values() if d)


def preparar(planos, log=print, paralelo=None, tope_s=None):
    """Las tomas firmes de un armado. planos: [{"ruta", "ini", "dur" (segundos de la toma), "cola", "tipo", "dur_toma"} o None].
    Devuelve, por plano, su apunte (con "archivo", "desde", "zoom"…) o None si va como se grabo. tope_s: pasado ese tiempo no se empieza
    ninguno mas. Leer y buscar a la gente va aqui (la IA, una sola vez en la tarjeta); las cuentas y el archivo, en procesos aparte."""
    out = [None] * len(planos)
    if not activo():
        return out
    import queue
    import shutil
    import tempfile
    import rendimiento
    # (27-dic, MEDIDO: 878 s en el de 15 min) nunca mas de lo que dura el video, y 15 min para los demas
    t0, tope_s = time.time(), tope_s or max(TOPE_S, 1.1 * sum(p["dur"] for p in planos if p))
    _limpia_restos()
    n, hilos = _cuantos()
    n = paralelo or n
    cuenta, porques, nuevos, tareas = {"FONDO": 0, "PERSONA": 0, "NADA": 0}, {}, [0], {}
    largo = LARGA_MAX_S if _mejora(3122) and not rendimiento.liviano() else LARGO_MAX_S           # (una larga pide memoria: en un equipo liviano, no)

    def apunta(ks, g):
        with _LLAVE:
            for k in ks:
                cuenta[g["modo"]] += 1
                if g["modo"] == "NADA":
                    porques[g.get("por") or "?"] = porques.get(g.get("por") or "?", 0) + 1
                else:
                    out[k] = dict(g)
    for k, p in enumerate(planos):               # lo ya hecho no se repite, y el mismo trozo en dos planos se hace una vez
        if not p or not p.get("ruta") or p.get("tipo") == "foto" or p["dur"] <= 0.2:
            continue
        if p["dur"] > largo:
            apunta([k], {"modo": "NADA", "por": "de mas de %d s" % largo})
            continue
        try:
            idt = _toma_id(p["ruta"])
            g = guardado(p["ruta"], p["ini"], p["dur"], idt, float(p.get("cola") or 0.0))
        except OSError as ex:
            apunta([k], {"modo": "NADA", "por": "no se pudo leer (%s)" % type(ex).__name__})
            continue
        if g is not None:
            if g["modo"] != "NADA":
                _indice(g, p["ruta"])
            apunta([k], g)
        else:
            tareas.setdefault((idt, round(p["ini"], 2), round(p["dur"], 2), round(float(p.get("cola") or 0.0), 2)), []).append(k)
    if tareas:
        tmp = tempfile.mkdtemp(prefix="firmes_")
        # (28-dic, MEDIDO en el de 30 min de la boda 62: con las largas primero, 8 se llevaron los 32 min y las 98 cortas fueron como se grabaron) un
        # lector empieza por las largas y el otro por las cortas, y la mitad de los procesos prefiere cada clase: ninguna deja sin tiempo a la otra
        faltan = collections.deque(sorted(tareas.items(), key=lambda q: -q[0][2]))
        listas, leido, parar = {True: queue.Queue(max(2, n // 2)), False: queue.Queue(n + 1)}, threading.Event(), threading.Event()
        try:                                     # (MEDIDO: buscar a la gente, 0,02 s por cuadro en la tarjeta y 1,3 en el procesador, que es donde
            import recorte                       # cae si Gemma se quedo en la tarjeta con DaVinci abierto)
            import vision_ia
            vision_ia.soltar_gpu()
            recorte.soltar()
        except Exception:
            pass

        def lector(saca):                        # leer el video y buscar a la gente
            while not parar.is_set():
                try:
                    (idt, *_r), ks = saca()
                except IndexError:
                    return
                p, v = planos[ks[0]], None
                if time.time() - t0 > tope_s:
                    apunta(ks, {"modo": "NADA", "por": "se acabo el tiempo"})
                    continue
                if not _cabe():
                    apunta(ks, {"modo": "NADA", "por": "queda poco sitio en el disco"})
                    continue
                try:
                    with rendimiento.decodificar(p["ruta"]) as gpu:
                        v = (mirar_larga(p["ruta"], p["ini"], p["dur"], p.get("dur_toma"), gpu, float(p.get("cola") or 0.0), p.get("tipo"))
                             if p["dur"] > LARGO_MAX_S else
                             mirar(p["ruta"], p["ini"], p["dur"], p.get("dur_toma"), gpu, None, float(p.get("cola") or 0.0), p.get("tipo")))
                    if v is not None:
                        f = os.path.join(tmp, "%d.npz" % ks[0])
                        mk = sorted(v["M"])
                        np.savez(f, G=v["G"], T=v["T"], ks=np.array(mk, int), M=np.array([(v["M"][k] * 255).astype(np.uint8) for k in mk]),
                                 **({"larga": 1} if v.get("larga") else {}))
                        while not parar.is_set():
                            try:
                                listas[bool(v.get("larga"))].put((idt, ks, p, f), timeout=1.0)
                                break
                            except queue.Full:
                                pass
                        continue
                except Exception as ex:
                    apunta(ks, {"modo": "NADA", "por": "fallo: %s" % str(ex)[:60]})
                    continue
                apunta(ks, {"modo": "NADA", "por": "no se pudo leer"})

        def capataz(ob, largas):                 # un proceso de cuentas y lo que le toca (largas: las que prefiere)
            while not parar.is_set():
                fin, x = leido.is_set(), None    # (antes de mirar las colas: despues de «leido» ya no entra nada)
                for q in (listas[largas], listas[not largas]):
                    try:
                        x = q.get_nowait()
                        break
                    except queue.Empty:
                        pass
                if x is None:
                    if fin:
                        return
                    time.sleep(0.2)
                    continue
                idt, ks, p, f = x
                try:
                    q = {w: p.get(w) for w in ("ruta", "ini", "dur", "cola", "tipo", "dur_toma")}
                    g = ob.pide({"vista": f, "p": q, "idt": idt})
                    if not g.get("pasajero"):
                        _apunta(idt, g)
                    if g["modo"] != "NADA":
                        _indice(g, p["ruta"])
                    nuevos[0] += 1
                except Exception as ex:
                    g = {"modo": "NADA", "por": "fallo: %s" % str(ex)[:60]}
                try:
                    os.remove(f)
                except OSError:
                    pass
                apunta(ks, g)
        obs = [_Obrero(hilos) for _ in range(min(n, len(tareas)))]
        L = [threading.Thread(target=lector, args=(s,), daemon=True) for s in (faltan.popleft, faltan.pop)]
        K = [threading.Thread(target=capataz, args=(o, k % 2 == 0), daemon=True) for k, o in enumerate(obs)]
        for t in L + K:
            t.start()
        bien = False
        try:
            while any(t.is_alive() for t in L):
                rutas.revisar_parada()
                time.sleep(0.3)
            try:
                import recorte
                if any(rendimiento.proveedor(s) == "procesador" for s in recorte._sesiones.values()):
                    log("  tomas firmes: sin sitio en la tarjeta, a la gente se la busco con el procesador (tarda mucho mas).")
                recorte.soltar()                 # la tarjeta, libre para DaVinci
            except Exception:
                pass
            leido.set()
            while any(t.is_alive() for t in K):
                rutas.revisar_parada()
                time.sleep(0.3)
            bien = True
        finally:
            parar.set()
            for o in obs:
                o.cierra(ya=not bien)
            shutil.rmtree(tmp, ignore_errors=True)
    f = cuenta["FONDO"] + cuenta["PERSONA"]
    try:
        f -= con_su_cabeza(planos, out, log)
    except Exception as ex:
        log("  tomas firmes: no se pudo mirar si a alguien se le iba la cabeza (%s)" % ex)
    log("  tomas firmes: %d de %d planos (%d con la persona quieta en su sitio, %d con el fondo quieto) en %.0f s, %d nuevos." % (
        f, sum(1 for p in planos if p and p.get("tipo") != "foto"), cuenta["PERSONA"], cuenta["FONDO"], time.time() - t0, nuevos[0]))
    if porques:
        log("    como se grabaron: %s." % ", ".join("%d %s" % (v, k) for k, v in sorted(porques.items(), key=lambda x: -x[1])))
    return out


# ------------------------------------------------------------------------------------------------------------- en DaVinci
def importar(mp, evento, firmes, tomas=None, log=print):
    """Los archivos corregidos, al media pool (VIDEO > evento > TOMAS FIRMES): cada apunte queda con su "clip". tomas: {ruta: clip} de
    las tomas originales, para que entren con su mismo color de entrada. Devuelve {ruta del archivo: clip}."""
    van = [f for f in firmes if f and f.get("archivo")]
    if not van:
        return {}
    try:
        c = mp.GetRootFolder()
        for i, n in enumerate(("VIDEO", str(evento or "EVENTO"), "TOMAS FIRMES")):
            hay = [x for x in c.GetSubFolderList() or [] if x.GetName() == n or
                   (i == 0 and str(x.GetName()).split(" ", 1)[-1] == n)]              # «03 VIDEO» o «VIDEO»
            c = hay[0] if hay else mp.AddSubFolder(c, "03 VIDEO" if i == 0 else n) or c
        clips = {os.path.normcase(x.GetClipProperty("File Path") or ""): x for x in c.GetClipList() or []}
        faltan = sorted({f["archivo"] for f in van if os.path.normcase(f["archivo"]) not in clips})
        if faltan:
            mp.SetCurrentFolder(c)
            for x in mp.ImportMedia(faltan) or []:
                clips[os.path.normcase(x.GetClipProperty("File Path") or "")] = x
        for f in van:
            f["clip"] = clips.get(os.path.normcase(f["archivo"]))
            cu = str(f["clip"].GetClipProperty("Frames") or "") if f["clip"] is not None else ""
            if cu.isdigit() and int(cu) and int(cu) != f["n"]:       # DaVinci no lo ve como se hizo: va la original
                log("  tomas firmes: %s tiene %s cuadros y no %d; va la original." % (os.path.basename(f["archivo"])[-40:], cu, f["n"]))
                f["clip"] = None
            suya = (tomas or {}).get(os.path.normcase(f.get("ruta") or ""))
            if f["clip"] is not None and suya is not None:
                for q in ("Input Color Space", "Input LUT", "Data Level"):
                    try:
                        v = suya.GetClipProperty(q)
                        if v and v != f["clip"].GetClipProperty(q):
                            f["clip"].SetClipProperty(q, v)
                    except Exception:
                        pass
        return clips
    except Exception as ex:
        log("  tomas firmes: no entraron en DaVinci (%s); van las originales." % ex)
        return {}


def usar(f, c, a, b, ritmo):
    """(clip, primer cuadro, ultimo) para poner en la linea lo que se iba a poner de la toma c (cuadros a-b, a `ritmo` por segundo): del
    archivo corregido si lo tiene entero; si no, lo mismo que entro."""
    cl = (f or {}).get("clip")
    if cl is None or not ritmo:
        return c, a, b
    a2 = int(round(a / float(ritmo) * f["fps"])) - f["desde"]
    b2 = a2 + int(round((b - a) / float(ritmo) * f["fps"]))
    if a2 < 0 or b2 > f["n"]:
        return c, a, b
    return cl, a2, b2


def de_plantilla(elegidas, info, lentos, rampas, fps, lento_vel, log=print):
    """Las tomas firmes de una plantilla: un apunte (o None) por hueco, con lo que de verdad se vera de cada toma."""
    if not activo():
        return [None] * len(elegidas)
    pos, planos = 0, []
    for k, (it, ini, _d) in enumerate(elegidas):
        largo = int(round(float(info["planos"][k]["fin"]) * fps)) - pos
        pos += max(0, largo)
        pz = (info.get("dron_tomas") or [])[k:k + 1]
        if it.get("tipo") == "foto" or not it.get("ruta") or largo < 2 or ini is None or pz and pz[0].get("vuelo"):      # (3210: tiene su archivo)
            planos.append(None)
            continue
        h, ini, cola = largo / float(fps), float(ini), 0.0
        fr = (rampas or {}).get(k)
        if fr and largo >= 2 * fps * 0.4:         # velocidad normal y luego camara lenta, de corrido
            d2 = h - int(round(largo * fr)) / float(fps)
            dur, cola = h - d2 * (1 - lento_vel), d2 * (1 - lento_vel)
        elif k in (lentos or ()):
            ini, dur, cola = ini + h * (1 - lento_vel) / 2.0, h * lento_vel, h * (1 - lento_vel)
        else:
            dur = h
            if info.get("solo") == "dron":
                try:
                    import video_dron
                    dur = h * float(video_dron.velocidad_de(info, k) or 1.0)
                    cola = max(0.0, h - dur)
                except Exception:
                    pass
        planos.append({"ruta": it["ruta"], "ini": ini, "dur": dur, "cola": cola, "tipo": it.get("tipo"), "dur_toma": it.get("dur")})
    return preparar(planos, log)


def de_secuencia(secuencia, fps, mp, evento, pool, ritmo_de, conforma, log=print):
    """Las tomas firmes de una linea del programa: a cada plano de `secuencia` [(pista, cuadro, plano)] le deja p["firme"]."""
    if not activo():
        return
    ps = [p for _pista, _pos, p in secuencia]
    planos = []
    for p in ps:
        it = p.get("item") or {}
        c = pool.get(os.path.normcase(it.get("ruta") or ""))
        if p.get("tipo") == "foto" or not it.get("ruta") or c is None or it.get("rescate"):
            planos.append(None)
            continue
        vf, vel, d = float(ritmo_de(c, it) or 0), float(p.get("vel") or 1.0), p["dur_f"] / float(fps)
        if p.get("sincro"):
            vel = 1.0
        elif conforma and vel >= 1.0 and fps == 24 and 28.0 <= vf <= 31.0 and not p.get("rampa"):
            vel = fps / vf
        ini = float(p["ini"]) + (0.0 if p.get("ini_exacto") else d * (1.0 - vel) / 2.0)
        planos.append({"ruta": it["ruta"], "ini": max(0.0, ini), "dur": d * vel, "cola": max(0.0, d * (1.0 - vel)), "tipo": p.get("tipo"),
                       "dur_toma": it.get("dur")})
    firmes = preparar(planos, log)
    pool.update(importar(mp, evento, firmes, pool, log))
    for p, f in zip(ps, firmes):
        p.pop("firme", None)
        if f and f.get("clip") is not None:
            p["firme"] = f

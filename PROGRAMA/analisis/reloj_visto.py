# -*- coding: utf-8 -*-
"""
reloj_visto.py - (23-dic, mejora 2785) La hora verdadera de una cámara con el reloj sin poner, por lo que se VE y lo que
se OYE. VISTO en la boda 62: la Sony marcaba el 3-dic-2018 pero su reloj corría bien; como la fecha no era la del evento,
sus 39 tomas se repartían parejas dentro de cada momento (10:48, 11:09, 11:30… y en la fiesta cada 8 min 38 s) y los
bailes con los papás caían encima de la bendición en la casa. Un reloj que corre solo necesita UN número: cuánto está
corrido. Aquí se busca, para cada reloj por su lado:
  1) por lo visto: las huellas de imagen ya guardadas (DINOv3 y SigLIP 2) dicen a qué tomas de las cámaras en hora se
     parece cada una; se prueba cada corrimiento, minuto a minuto, y gana aquel con el que MÁS tomas quedan al lado de
     las que se les parecen. No lee ningún video. MEDIDO: 0,2-0,5 s; en la boda 62 da 9:20 y lo real es 9:19:02;
  2) por el sonido: dos tomas que grabaron lo mismo a la vez dan el corrimiento al segundo. Primero con los niveles ya
     guardados; si no basta, leyendo el sonido de las tomas que caen juntas (MEDIDO en la boda 62: 12-23 s, una sola vez;
     queda en DATOS/analisis/relojes.json). VISTO: C0010 y IMG_1525, el novio de rodillas con el ramo, a la vez.
Sin una respuesta clara no se toca nada: la cámara se ordena por contenido, como antes.
"""
import datetime
import hashlib
import json
import os
import subprocess
import threading
import time

import rutas

VERSION = 1
SEPARA_H = 16.0               # horas sin grabar entre dos tomas: son dos relojes (otra tarjeta, otro día), cada uno aparte
CERCA_MIN = 15.0              # minutos a los que una toma parecida todavía cuenta como «al lado»
SOLA = -0.5                   # lo que vale una toma que con ese corrimiento cae donde nadie más grabó
REFS_MIN = 8                  # tomas en hora que hacen falta para comparar
CON_HUELLA = 0.6              # parte de las tomas que ya deben tener su huella
MUESTRA_C, MUESTRA_R = 60, 220          # con más archivos, uno de cada tantos: el resultado es el mismo
# lo que la mejor respuesta debe sacarle a la mejor de MÁS LEJOS de media hora, según cuántas haya: (al menos tantas, eso).
# (MEDIDO estropeando a propósito los relojes de XV 13-dic, XV 19-dic y boda 19-dic, 53 pruebas: en video, con 0,3 o más
# siempre quedó a 4-14 min de lo real y los fallos de 42 y 104 min daban 0,16 y 0,05; en fotos sueltas, fallos de horas
# con 0,43)
MARGEN = {"video": ((20, 0.30), (2, 0.50)), "foto": ((12, 0.55),)}
IA_DE_ACUERDO = 0.6           # parte de las tomas cuyo momento (lo que vio la IA) es el de las que le quedan al lado
OTRA_S = 1200                 # segundos entre dos corrimientos candidatos
AFINA_S = 720                 # el sonido se busca a no más de esto del corrimiento visto
OIR_ARCHIVOS, OIR_SEGUNDOS, OIR_A_LA_VEZ = 70, 45.0, 6
HZ, PASO = 8000, 160          # el sonido leído, en trozos de 20 ms
# (MEDIDO en la boda 62, 291 parejas) la que de verdad grabó lo mismo suena 0,86 igual; la mejor casualidad, 0,64
OIDO_IGUAL, OIDO_DESTACA = 0.75, 1.5     # correlación, y cuántas veces mejor que el mejor encaje de esas dos en otro punto
OIDO_FUERZA, OIDO_FUERZA_NIVELES = 14.0, 8.0            # correlación por la raíz de lo que suenan juntas: no unos segundos
_CANDADO = threading.Lock()


def _ruta_memoria():
    return os.path.join(rutas.ANALISIS, "relojes.json")


def _leer_memoria():
    try:
        with open(_ruta_memoria(), encoding="utf-8") as f:
            d = json.load(f)
        return d["r"] if d.get("v") == VERSION else {}
    except Exception:
        return {}


def _guardar_memoria(clave, valor):
    with _CANDADO:
        d = _leer_memoria()
        d[clave] = valor
        d = dict(list(d.items())[-40:])
        tmp = "%s.%d.tmp" % (_ruta_memoria(), os.getpid())
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": VERSION, "r": d}, f)
            os.replace(tmp, _ruta_memoria())
        except OSError:
            try:
                os.remove(tmp)
            except OSError:
                pass


def _seg(t):
    return (t - datetime.datetime(2000, 1, 1)).total_seconds()


def _nombre(i):
    """El nombre con que llegó. El programa renombra los archivos al armar: antes es su nombre; después, nombre_original (sin
    esto la sala de espera y el armado firmaban distinto lo mismo y se volvía a escuchar todo, hasta 70 tomas)."""
    try:
        import analizar_material as am
        return i.get("nombre_original") or am._original_util(i.get("nombre")) or ""
    except Exception:
        return i.get("nombre_original") or ""


def _firma(cs, rs, con):
    h = hashlib.blake2b(digest_size=12)
    for g in (cs, rs):
        for x in sorted("%s|%s|%.1f" % (_nombre(i), i.get("hora_camara") or "", float(i.get("dur") or 0))
                        for i in g):
            h.update(x.encode("utf-8", "surrogatepass"))
        h.update(b"#")
    return "%s|%d" % (h.hexdigest(), con)


# ------------------------------------------------------------------------------------------------------ lo que se ve
def _parecidos(cs, rs, clave):
    """Cuánto se parece cada toma de `cs` a cada una de `rs` (en desvíos de lo normal para esa toma), con las huellas de
    imagen guardadas; y qué parte de `cs` tiene huella. None si no hay huellas."""
    import numpy as np
    import ia_tomas
    suma, n, tienen = None, 0, 0.0
    for leer in (ia_tomas.leer_huellas_dino3, ia_tomas.leer_huellas_sig):
        try:
            h = leer()
        except Exception:
            continue
        if not h:
            continue

        def de(i):
            try:
                v = h.get(clave(i["ruta"]))
            except OSError:
                v = None
            return v[1] if v is not None and len(v[1]) else None
        a, b = [de(i) for i in cs], [de(i) for i in rs]
        if not any(x is not None for x in a) or sum(x is not None for x in b) < REFS_MIN:
            continue
        s = np.full((len(cs), len(rs)), np.nan, np.float32)
        juntas = [k for k, x in enumerate(b) if x is not None]
        cortes = np.cumsum([0] + [len(b[k]) for k in juntas])
        todas = np.concatenate([b[k] for k in juntas])
        for j, x in enumerate(a):
            if x is not None:
                s[j, juntas] = np.maximum.reduceat((x @ todas.T).max(0), cortes[:-1])
        hay = ~np.isnan(s)
        cols = np.where(hay.any(0), np.nansum(s, 0) / np.maximum(1, hay.sum(0)), 0.0)
        s = s - cols                                         # la que se parece a todas (oscura, borrosa) no dice nada
        media = np.nansum(s, 1, keepdims=True) / np.maximum(1, hay.sum(1, keepdims=True))
        s = s - media
        desv = np.sqrt(np.nansum(s * s, 1, keepdims=True) / np.maximum(1, hay.sum(1, keepdims=True)))
        s = np.nan_to_num(s / (desv + 1e-6))
        suma, n = s if suma is None else suma + s, n + 1
        tienen = max(tienen, sum(x is not None for x in a) / float(len(a)))
    return (suma / n, tienen) if n else (None, 0.0)


def _notas(tc, tr, s):
    """(corrimientos en segundos, su nota): de media, lo que se parece cada toma a la más parecida de las que le quedan
    al lado con ese corrimiento."""
    import numpy as np
    o = np.arange(tr.min() - 3600 - tc.max(), tr.max() + 3600 - tc.min(), 60.0)
    v = np.empty(len(o))
    for k, x in enumerate(o):
        w = 1.0 - np.abs(tc[:, None] + x - tr[None]) / 60.0 / CERCA_MIN
        m = np.where(w > 0, s * w, -9.0).max(1)
        v[k] = np.where(m < -8, SOLA, m).mean()
    return o, v


def _candidatos(o, v, cuantos=4):
    """[(corrimiento, nota)] de los mejores, a más de OTRA_S uno de otro."""
    import numpy as np
    out, q = [], v.copy()
    while len(out) < cuantos and q.max() > -8:
        k = int(q.argmax())
        if out and q[k] < out[0][1] - 0.5:
            break
        out.append((float(o[k]), float(v[k])))
        q[np.abs(o - o[k]) < OTRA_S] = -9
    return out


def _acuerdo_ia(cs, tc, rs, tr, off):
    """Parte de las tomas cuyo momento (lo que vio la IA) coincide con el de la mayoría de las que le quedan al lado."""
    bien = n = 0
    for c, t in zip(cs, tc):
        m = (c.get("ia") or {}).get("momento")
        cerca = sorted(((abs(t + off - x), (r.get("ia") or {}).get("momento") or r.get("momento")) for r, x in zip(rs, tr)),
                       key=lambda q: q[0])[:3]       # (23-dic; VISTO en el armado de la persona, con 728 fotos: dos a la misma hora y una sin
        #                                             momento tumbaban toda la búsqueda, y 39 tomas se quedaban sin su hora)
        cerca = [x for d, x in cerca if d <= 2 * 60 * CERCA_MIN and x]
        if m and cerca:
            n += 1
            bien += m in cerca
    return bien / float(n) if n else 1.0


# ------------------------------------------------------------------------------------------------------- lo que se oye
def _lisa(e, k):
    """Sin lo lento (la música que sube, el lugar): solo cómo sube y baja el sonido alrededor de `k` muestras."""
    import numpy as np
    b = e - np.convolve(np.pad(e, (k, k), mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
    return b / (b.std() + 1e-9)


def _niveles(i):
    import numpy as np
    a = np.asarray(i.get("audio") or [], dtype=np.float64)
    if i.get("tipo") == "foto" or len(a) < 16:
        return None
    a = np.maximum(a, -60.0)
    return _lisa(a, 10) if a.std() > 0.5 else None


def _leido(i):
    """El sonido del archivo, cada 20 ms (None si no se puede)."""
    import numpy as np
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", i["ruta"], "-vn", "-af",
                            "aresample=async=1:first_pts=0,highpass=f=300", "-ac", "1", "-ar", str(HZ), "-f", "f32le", "-"],
                           capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA)
    except Exception:
        return None
    a = np.frombuffer(r.stdout, np.float32)
    n = len(a) // PASO
    if n < 250:
        return None
    e = np.log(np.sqrt((a[:n * PASO].reshape(n, PASO) ** 2).mean(1) + 1e-12) + 1e-5)
    return _lisa(e, 100)


def _cruce(a, b, base, paso, junto, cands):
    """(fuerza, corrimiento, cuánto destaca, correlación) del mejor encaje de los dos sonidos a no más de AFINA_S de un candidato, o None.
    base: corrimiento con el que las dos tomas empiezan a la vez; junto: muestras que deben sonar juntas."""
    import numpy as np
    n, m = len(a), len(b)
    if min(n, m) < junto:
        return None
    lag = np.arange(-(n - 1), m)
    off = base + lag * paso
    vale = np.zeros(len(lag), bool)
    for c in cands:
        vale |= np.abs(off - c) <= AFINA_S
    solape = np.minimum(n, m - lag) - np.maximum(0, -lag)
    vale &= solape >= junto
    if not vale.any():
        return None
    largo = 1 << int(np.ceil(np.log2(n + m)))                # por Fourier: dos tomas de 3 min, milésimas
    x = np.fft.irfft(np.fft.rfft(b, largo) * np.conj(np.fft.rfft(a, largo)), largo)
    x = np.concatenate([x[largo - (n - 1):], x[:m]]) if n > 1 else x[:m]
    todo = np.where(solape >= junto, x / np.sqrt(np.maximum(solape, 1)), 0.0)
    k = int(np.where(vale, todo, 0.0).argmax())              # el mejor encaje posible, y…
    aparte = max(1, int(round(1.0 / paso)))
    otro = max(float(todo[:max(0, k - aparte)].max(initial=0.0)), float(todo[k + aparte + 1:].max(initial=0.0)))
    d, h = int(lag[k]), int(solape[k])
    p, q = a[max(0, -d):max(0, -d) + h], b[max(0, d):max(0, d) + h]
    igual = float(((p - p.mean()) * (q - q.mean())).mean() / (p.std() * q.std() + 1e-9))      # correlación de verdad
    return float(todo[k]), float(off[k]), float(todo[k]) / max(otro, 1.0), igual   # …cuánto destaca del resto


def _decidir(enc, fuerza):
    """El corrimiento en que coinciden los sonidos [(_cruce, toma)], o None: hace falta una pareja que suene IGUAL y
    destaque; si dos parejas claras se contradicen, ninguna vale (salvo que otra toma respalde a una)."""
    claros = sorted((x[0], x[1], c) for x, c in enc if x[3] >= OIDO_IGUAL and x[0] >= fuerza and x[2] >= OIDO_DESTACA)[::-1]
    grupos = []
    for z, o, c in claros:
        g = next((g for g in grupos if abs(g["o"] - o) <= 1.5), None)
        if g is None:
            grupos.append({"o": o, "z": z, "t": {c}})
        else:
            g["t"].add(c)
    grupos.sort(key=lambda g: (-len(g["t"]), -g["z"]))
    if not grupos or (len(grupos) > 1 and len(grupos[1]["t"]) == len(grupos[0]["t"])):
        return None
    return grupos[0]["o"], round(grupos[0]["z"], 1), len(grupos[0]["t"])


def _por_el_sonido(cs, tc, rs, tr, s, cands, log):
    """El corrimiento al segundo, o None. Solo pares que caen juntos con alguno de los candidatos."""
    pares = []
    for j, c in enumerate(cs):
        dc = float(c.get("dur") or 0)
        for k, r in enumerate(rs):
            dr = float(r.get("dur") or 0)
            if r.get("tipo") == "foto" or min(dc, dr) < 5.0 or r.get("audio_pista") is False or c.get("audio_pista") is False:
                continue
            if any(-dr - AFINA_S < (tr[k] - tc[j] - o) < dc + AFINA_S for o in cands):
                pares.append((float(s[j, k]), j, k))
    if not pares:
        return None
    niv = {}
    for g in (cs, rs):
        for i in g:
            niv[id(i)] = _niveles(i)
    enc = []
    for _p, j, k in pares:
        a, b = niv[id(cs[j])], niv[id(rs[k])]
        x = _cruce(a, b, tr[k] - tc[j], 0.5, 24, cands) if a is not None and b is not None else None
        if x:
            enc.append((x, j))
    r = _decidir(enc, OIDO_FUERZA_NIVELES)
    if r:
        return r
    pares.sort(reverse=True)                                 # primero los que más se parecen
    leer, usados = {}, []
    for p in pares:
        i, b = cs[p[1]], rs[p[2]]
        nuevos = [x for x in (i, b) if id(x) not in leer]
        if len(leer) + len(nuevos) > OIR_ARCHIVOS:
            continue
        if all(id(x) in leer or os.path.isfile(x.get("ruta") or "") for x in (i, b)):
            for x in nuevos:
                leer[id(x)] = x
            usados.append(p)
    if not usados:
        return None
    if log:
        log("Buscando la hora de una cámara con el reloj sin poner: comparo el sonido de %d tomas (una sola vez)." % len(leer))
    from concurrent.futures import ThreadPoolExecutor
    fin = time.time() + OIR_SEGUNDOS

    def oye(i):
        rutas.revisar_parada()
        return _leido(i) if time.time() < fin else None
    with ThreadPoolExecutor(max(2, min(OIR_A_LA_VEZ, (os.cpu_count() or 4) // 3))) as ex:
        son = dict(zip(leer, ex.map(oye, list(leer.values()))))
    enc = []
    for _p, j, k in usados:
        a, b = son.get(id(cs[j])), son.get(id(rs[k]))
        x = _cruce(a, b, tr[k] - tc[j], PASO / float(HZ), 250, cands) if a is not None and b is not None else None
        if x:
            enc.append((x, j))
    return _decidir(enc, OIDO_FUERZA)


# --------------------------------------------------------------------------------------------------------- todo junto
def corrimiento(cs, rs, inicio, clave, log=None):
    """{"off": segundos que hay que sumarle a su reloj, "por": "sonido" | "vista", …} o None si no está claro."""
    import numpy as np
    vis = [c for c in cs]
    if len(vis) > MUESTRA_C:
        vis = vis[::len(vis) // MUESTRA_C + 1]
    ref = rs if len(rs) <= MUESTRA_R else \
        [r for r in rs if r.get("tipo") != "foto"] + [r for r in rs if r.get("tipo") == "foto"][::len(rs) // MUESTRA_R + 1]
    s, tienen = _parecidos(vis, ref, clave)
    if s is None or tienen < CON_HUELLA:
        return None, False
    tc = np.array([_seg(inicio(c)) for c in vis])
    tr = np.array([_seg(datetime.datetime.fromisoformat(str(r["hora"])[:19])) for r in ref])
    o, v = _notas(tc, tr, s)
    k = int(v.argmax())
    lejos = v[np.abs(o - o[k]) >= 1800]
    margen = float(v[k] - lejos.max()) if len(lejos) else 9.0
    cands = [c for c, _n in _candidatos(o, v)]
    son = _por_el_sonido(vis, tc, ref, tr, s, cands, log)
    if son:
        return {"off": son[0], "por": "sonido", "oido": son[1], "tomas": son[2], "nota": round(float(v[k]), 2)}, True
    acuerdo = _acuerdo_ia(vis, tc, ref, tr, float(o[k]))
    clase = "foto" if sum(1 for c in cs if c.get("tipo") == "foto") * 2 > len(cs) else "video"
    pide = next((m for n, m in MARGEN[clase] if len(cs) >= n), None)
    if pide is None or margen < pide or acuerdo < IA_DE_ACUERDO:
        return {"off": None, "margen": round(margen, 2), "acuerdo": round(acuerdo, 2)}, True
    return {"off": float(o[k]), "por": "vista", "margen": round(margen, 2), "acuerdo": round(acuerdo, 2),
            "nota": round(float(v[k]), 2)}, True


FASES = ("MAQUILLAJE", "IGLESIA", "FIESTA")
FASES_MIN, FASES_CERCA_S, FASES_LEJOS_S = 20, 2700.0, 5400.0      # tomas con su momento visto; a cuánto cuenta una vecina; qué es «otra respuesta»
FASES_NOTA, FASES_MARGEN = 0.08, 0.08
FASES_TOPE = 300                         # tomas que se comparan por lado, repartidas (1.500 contra 1.500 en tres días tardaban 62 s, en cada armado)


def por_fases(cs, rs, inicio):
    """(29-dic, mejora 3291; VISTO en la boda 72: 105 tomas sin sonido y solo 11 del dron para comparar) El corrimiento APROXIMADO de un
    reloj que corre bien, cuando ni lo visto ni el sonido lo aclaran: aquel con el que los preparativos, la ceremonia y la fiesta de esa
    cámara (lo que vio la IA) caen junto a los de las que están en hora. De los igual de buenos, uno de horas justas (otro huso) o el del
    medio. MEDIDO en la boda 62, con su hora sabida: de 16 a 74 min de error; en la 72, 6 h justas. No da el minuto, pero deja a la
    cámara EN SU ORDEN: sin esto sus tomas se repartían parejas y la salida de la iglesia era una «entrada». None si no está claro."""
    import numpy as np

    def fase(i):
        m = (i.get("ia") or {}).get("momento")
        return FASES.index(m) if m in FASES else None
    a = [(_seg(inicio(c)), fase(c)) for c in cs if c.get("tipo") != "foto"]
    b = [(_seg(datetime.datetime.fromisoformat(str(r["hora"])[:19])), fase(r)) for r in rs]
    todas = len(a)
    a, b = [x for x in a if x[1] is not None], [x for x in b if x[1] is not None]
    if len(a) < max(FASES_MIN, 0.6 * todas) or len(b) < REFS_MIN or len({f for _t, f in a}) < 2 or len({f for _t, f in b}) < 2:
        return None
    a, b = [x if len(x) <= FASES_TOPE else [x[int(k * len(x) / FASES_TOPE)] for k in range(FASES_TOPE)] for x in (sorted(a), sorted(b))]
    ta, fa = np.array([x[0] for x in a]), np.array([x[1] for x in a])
    tb, fb = np.array([x[0] for x in b]), np.array([x[1] for x in b])
    igual = (fa[:, None] == fb[None]).astype(float)
    o = np.arange(tb.min() - ta.max(), tb.max() - ta.min(), 300.0)
    v = np.empty(len(o))
    for k, x in enumerate(o):
        w = np.clip(1.0 - np.abs(ta[:, None] + x - tb[None]) / FASES_CERCA_S, 0.0, None)
        t = w.sum(1)
        v[k] = np.where(t > 0, 2.0 * (w * igual).sum(1) / np.maximum(t, 1e-9) - 1.0, 0.0).mean()
    k = int(v.argmax())
    lejos = v[np.abs(o - o[k]) >= FASES_LEJOS_S]
    margen = float(v[k] - lejos.max()) if len(lejos) else 9.0
    if v[k] < FASES_NOTA or margen < FASES_MARGEN:
        return None
    buenos = o[(v >= v[k] - 0.05) & (np.abs(o - o[k]) < FASES_LEJOS_S)]
    medio = float((buenos.min() + buenos.max()) / 2.0)
    justa = round(medio / 3600.0) * 3600.0
    if buenos.min() - 900.0 <= justa <= buenos.max() + 900.0:
        medio = justa
    return {"off": medio, "por": "fases", "nota": round(float(v[k]), 2), "margen": round(margen, 2)}


def _relojes(g, inicio):
    """Los archivos de una cámara, separados por reloj: más de SEPARA_H sin grabar = otra tarjeta u otro día."""
    g = sorted(g, key=lambda i: (inicio(i), i.get("nombre") or ""))
    out = [[g[0]]]
    for a, b in zip(g, g[1:]):
        if (inicio(b) - inicio(a)).total_seconds() > SEPARA_H * 3600:
            out.append([])
        out[-1].append(b)
    return out


_activa = rutas.mejora


def poner_en_hora(items, grupos, confianza, inicio, clave, log=None):
    """Pone en hora, en `items`, las cámaras de reloj «dudoso» que corren bien. grupos: {cámara: items}; confianza(grupo):
    3 = teléfono o dron (su fecha es buena: lo de otro día es de otro día y no se toca). Devuelve los avisos."""
    dudosos = [(k, [i for i in g if i.get("reloj") == "dudoso" and i.get("hora_camara") and not i.get("otro_dia")
                    and i.get("origen_hora") != "archivo"
                    and str(i.get("camara") or "").upper() != "CAPTURA DE VIDEO"]) for k, g in grupos.items()]
    dudosos = [(k, g) for k, g in dudosos if g and confianza(g) < 3]
    memoria, avisos, puestas = _leer_memoria(), [], set()
    for camara, g in sorted(dudosos, key=lambda x: -len(x[1])):
        for cs in sorted(_relojes(g, inicio), key=lambda x: -len(x)):
            rs = [i for k, gg in grupos.items() if k != camara for i in gg
                  if i.get("reloj") not in (None, "dudoso") and i.get("origen_hora") != "archivo" and i.get("hora")
                  and str(i.get("camara") or "").upper() != "CAPTURA DE VIDEO"]
            # (23-dic, mejora 2858; VISTO en el armado de la persona, con 728 fotos de OTRA cámara con el reloj sin poner, alineadas a
            # ojo 12 min antes de lo suyo: tiraban de la de video, el sonido ya no la buscaba en su sitio y 39 tomas quedaban sin
            # hora) primero contra los relojes buenos: el teléfono, el dron y lo ya puesto por el sonido
            fiables = [i for i in rs if i.get("reloj") in ("ok", "audio")]
            if len(fiables) >= REFS_MIN and _activa(2858):
                rs = fiables
            if len(rs) < REFS_MIN or len(cs) < 2:
                continue
            f = _firma(cs, rs, 1)
            r = memoria.get(f)
            if r is None:
                r, listo = corrimiento(cs, rs, inicio, clave, log)
                if listo:
                    _guardar_memoria(f, r)
            if (not r or r.get("off") is None) and _activa(3291):
                r = por_fases(cs, rs, inicio)        # (aproximado: en su orden, aunque no al minuto)
            if not r or r.get("off") is None:
                continue
            marcaba = str(cs[0].get("hora_camara"))[:10]
            for i in cs:
                i["hora"] = (inicio(i) + datetime.timedelta(seconds=round(r["off"]))).isoformat(timespec="seconds")
                i["reloj"] = "audio" if r["por"] == "sonido" else "corregido"
                puestas.add(id(i))
            avisos.append("%s: el reloj estaba sin poner (marcaba %s) pero corre bien: puse sus %d tomas en su hora de "
                          "verdad, de %s a %s, %s." % (
                              camara, marcaba, len(cs), cs[0]["hora"][11:16], cs[-1]["hora"][11:16],
                              "por el sonido que grabó a la vez que las otras cámaras" if r["por"] == "sonido" else
                              "más o menos, por lo que pasa en cada una" if r["por"] == "fases" else
                              "por lo que se ve al lado de las otras cámaras"))
    return avisos + (_afinar(grupos, confianza, inicio, clave, memoria, puestas, log) if _activa(2858) else [])


AFINA_MIN, AFINA_MAX, AFINA_TOMAS = 120.0, 45 * 60.0, 12


def _afinar(grupos, confianza, inicio, clave, memoria, puestas, log):
    """(23-dic, mejora 2858; MEDIDO en la boda 62: 728 fotos de otra cámara sin hora, puestas a ojo por el analizador 11,6 min antes de lo
    suyo) Las que ya se habían alineado («corregido»), otra vez contra los relojes buenos: el teléfono, el dron y lo que el sonido puso
    en su sitio. Solo si está claro, y de 2 a 45 min: menos no se nota y más sería otra cosa."""
    avisos = []
    for camara, g in grupos.items():
        g = [i for i in g if i.get("reloj") == "corregido" and i.get("hora") and i.get("hora_camara") and not i.get("otro_dia")
             and i.get("origen_hora") != "archivo" and id(i) not in puestas
             and str(i.get("camara") or "").upper() != "CAPTURA DE VIDEO"]
        rs = [i for k, gg in grupos.items() if k != camara for i in gg
              if i.get("reloj") in ("ok", "audio") and i.get("origen_hora") != "archivo" and i.get("hora")
              and str(i.get("camara") or "").upper() != "CAPTURA DE VIDEO"]
        if len(g) < AFINA_TOMAS or len(rs) < REFS_MIN or confianza(g) >= 3:
            continue
        for cs in _relojes(g, inicio):
            hoy = [(datetime.datetime.fromisoformat(str(i["hora"])[:19]) - inicio(i)).total_seconds() for i in cs]
            if len(cs) < AFINA_TOMAS or max(hoy) - min(hoy) > AFINA_MIN:
                continue                             # (cada tanda con su corrimiento: el analizador ya la trató aparte)
            f = _firma(cs, rs, 2)
            r = memoria.get(f)
            if r is None:
                r, listo = corrimiento(cs, rs, inicio, clave, log)
                if listo:
                    _guardar_memoria(f, r)
            mueve = r["off"] - hoy[0] if r and r.get("off") is not None else 0.0
            if not AFINA_MIN <= abs(mueve) <= AFINA_MAX:
                continue
            for i in cs:
                i["hora"] = (inicio(i) + datetime.timedelta(seconds=round(r["off"]))).isoformat(timespec="seconds")
            avisos.append("%s: afiné la hora de sus %d archivos (%d min más %s) con lo que grabaron a la vez el teléfono y las otras "
                          "cámaras." % (camara, len(cs), round(abs(mueve) / 60.0), "tarde" if mueve > 0 else "temprano"))
    return avisos

# -*- coding: utf-8 -*-
"""
derivados_calidad.py - Calidad técnica TRAMO POR TRAMO de cada toma de video (21-dic, lista «100 mejoras de análisis y
metadatos», números 13 a 26; un interruptor por número: mejoras 2413-2426).

Dos partes, a propósito separadas:

    aplicar(items)   RÁPIDO (536 items en mucho menos de 1 s, sin numpy ni ffmpeg): saca datos nuevos de lo que el item
                     YA trae (belleza de la IA de las tomas cada 2 s, calidad / temblor / barrido / enfoque cada 0,5 s,
                     el detalle de la 12B) y de lo ya medido por medir(); lo deja en it["der"].
    medir(items)     LENTO (ffmpeg en el PROCESADOR, sin tarjeta; ~1 s por punto, 1 a 6 puntos por toma): lo que solo
                     se ve abriendo el video. Mide solo lo que falta, con tope de tiempo, y lo guarda en
                     DATOS/analisis/derivados_calidad.json por «nombre|tamaño» (lo medido no se repite: «por ley»).
                     NO está enganchada en el análisis: quien la llame decide dónde va.

Qué da cada número (claves de it["der"]):
    13  bel_t, bel_mejor, bel_rango      belleza de cada cuadro del detalle y el tramo más bonito; belleza_tramo(it, a, b)
    14  mejor_s, mejor_por               el mejor segundo de TODAS las tomas (el de la 12B o, si falta, deducido)
    15  foco_sujeto, foco_t              la cara más blanda que el fondo (medido en la caja de la cara)          [medir]
    16  foco_va                          tramos donde el enfoque va y viene con la cámara tranquila
    17  parpadeo, bandas                 la luz cambia de un cuadro al siguiente; bandas de LED que suben y bajan [medir]
    18  quem_piel, quem_ropa             luces reventadas en la cara y en el vestido / traje                      [medir]
    19  ruido_t                          nivel de ruido (1-5) en cada punto de la toma                           [medir]
    20  grados                           cuántos grados está torcido el horizonte (con signo)                    [medir]
    21  mov, mov_dir, mov_t              tipo de movimiento de cámara, de la toma y por tramos
    22  mov_vel, mov_ritmo, mov_lenta    velocidad (% del ancho por segundo) y qué parte aguanta cámara lenta
    23  esquina                          algo (dedo, correa, mano) tapa siempre la misma esquina                 [medir]
    24  zoom, lente                      zoom digital del celular (metadatos de la pista de video)               [medir]
    25  estab                            la cámara ya estabilizó la toma (por el modelo)
    26  cong, saltos                     imagen congelada y saltos de cuadros (tabla de cuadros del archivo)     [medir]

Preguntas por tramo para el armado: belleza_tramo(it, a, b) · movimiento_tramo(it, a, b) · defectos_tramo(it, a, b).
Nada de aquí lanza nunca: una mejora nueva no puede tumbar el análisis ni el armado.
"""
import os
import json
import math
import struct
import threading
import time

import rutas

VERSION = 1                       # sube al cambiar la forma de medir: lo medido antes se vuelve a medir
CACHE = os.path.join(rutas.ANALISIS, "derivados_calidad.json")
PASO = 0.5                        # s por muestra de calidad, temblor, barrido y «vista» (analizar_material.PASO_CALIDAD)
FPS_MEDIDA = 10.0                 # cuadros por segundo con que se midió el barrido (analizar_material.FPS_TEMBLOR)

MIS_CLAVES = ("bel_t", "bel_mejor", "bel_rango", "mejor_s", "mejor_por", "foco_sujeto", "foco_t", "foco_va",
              "parpadeo", "bandas", "quem_piel", "quem_ropa", "ruido_t", "grados", "mov", "mov_dir", "mov_t", "mov_vel",
              "mov_ritmo", "mov_lenta", "esquina", "zoom", "lente", "estab", "cong", "saltos", "rep")

# ---- 13: belleza
BEL_RANGO = (3.8, 6.0)            # la nota de LAION que de verdad sale (build_trailers.ESTETICA_RANGO)
BEL_MOVER = 2.0                   # la nota por tramo mueve la belleza de la toma (0-10, la 12B) como mucho esto
BEL_VENTANA_S = 4.0               # largo del «tramo más bonito»
# ---- 14: el mejor segundo
MEJOR_ALREDEDOR_S = 1.0           # un cuadro que la 12B vio malo tacha esto a cada lado (build_trailers.DETALLE_CUADRO_S)
MEJOR_CLAVE_MIN = 0.65            # confianza de un momento clave de la IA de las tomas (ia_tomas)
# ---- 16: respiración del foco
RESPIRA_VAIVEN = 0.22             # cada ida o vuelta del enfoque, en parte de su nivel de alrededor
RESPIRA_VECES = 3                 # idas y vueltas seguidas para llamarlo «respira»
RESPIRA_EN_S = 6.0                # ...dentro de este tiempo
RESPIRA_VEL = 5.0                 # con la cámara más rápida que esto (% del ancho por s) el enfoque medido no vale
RESPIRA_TEMBLOR = 0.8
RESPIRA_HUELLA = 12               # bits (de 64) que puede cambiar la huella de la imagen dentro del tramo
RESPIRA_LUZ = 0.10               # si la luz media cambia más que esto en el tramo, son las luces (pista), no el foco
# ---- 21 y 22: movimiento
VEL_QUIETA = 2.5                  # % del ancho por segundo: por debajo, la cámara no se mueve (en mano deriva 1-2)
QUIETA_PARTE = 0.60               # la toma es «quieta» si lo está en esta parte de su duración
VEL_LENTA, VEL_RAPIDA = 4.0, 12.0  # lento < 4 <= medio < 12 <= rápido (build_trailers.BARRIDO_MAX 4,5 px = 23 %/s)
TEMBLOR_SACUDIDA = 1.2            # temblor (px de un cuadro de 192) desde el que el medio segundo es una sacudida
LENTA_VEL_MAX = 8.0               # un medio segundo aguanta cámara lenta si no barre más rápido que esto...
LENTA_TEMBLOR_MAX = 0.6           # ...ni tiembla más que esto (desde 0,6 el temblor ya se nota: _temblor_de)
ACERCA_CORRIGE = 1.65             # MEDIDO con un zoom de ±6 %/s puesto sobre 8 cuadros reales: la medida da 3,0-4,2
ACERCA_DUR_MAX = 20.0             # s: «se acerca / se aleja» solo se dice de tomas así de cortas
ACERCA_MIN = 3.0               # % por segundo que crece (o se achica) la imagen para decir «se acerca / se aleja»
# ---- medir
PUNTOS_MAX = 6
RAFAGA = 12                       # cuadros seguidos, al ritmo del archivo, en cada punto
OBREROS = 4
FOCO_RAZON = 0.45                 # bordes de la cara / bordes del fondo: por debajo, el foco está en el fondo
CARA_MIN = 0.06                   # alto de la cara (parte del lado corto) desde el que se mide su foco y su quemado
QUEMADO = 0.955                   # los tres colores pegados al tope (analizar_material._quemado)
QUEM_PIEL_MIN, QUEM_ROPA_MIN = 0.08, 0.15
PARPADEO_MIN, BANDAS_MIN, BANDAS_COH = 1.0, 0.5, 0.6       # % de la luz media; bandas: amplitud y coherencia
# (MEDIDO: bandas del 3 % puestas a propósito dan coherencia 0,78-0,91; 8 ráfagas reales sin bandas, 0,04-0,16; un
# parpadeo parejo del 4 %, 0,18-0,45)
GRADOS_CONF = 0.18                # parte de los bordes casi derechos que caen en el pico (al azar: 0,09)
GRADOS_RECORTE = 2.0              # hasta aquí se endereza con recorte (la lista, n.º 20)
ESQUINA_PARTE = 0.7               # la misma esquina tapada en esta parte de los puntos
ZOOM_MIN = 1.15
RUIDO_UMBRALES = (5.0, 9.0, 16.0, 28.0)      # armado/ruido.py UMBRALES (x1000): niveles 1 a 5
CONG_PARTE = 0.02                 # un cuadro que pesa menos de esto del cuadro normal no trae imagen nueva
CONG_MIN = 3                      # cuadros así seguidos para llamarlo congelado
SALTO_RAZON = 1.6                 # un cuadro que dura más de esto x lo normal es un salto (se cayeron cuadros)

# lentes de los que se sabe su focal equivalente sin zoom (visto en el material de la boda 19-dic, iPhone 17 Pro Max);
# para los demás, la menor focal que se haya visto con ese mismo lente
LENTES_SIN_ZOOM = {"6.765mm": 24.0, "2.22mm": 13.0}

_candado = threading.Lock()
_memo = {"mtime": None, "datos": {}, "huellas": {}}


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _es_video(it):
    return isinstance(it, dict) and it.get("tipo") in ("video", "dron") and bool(it.get("ruta"))


# ------------------------------------------------------------------------------------------------ utilidades chicas
def _f(x, d=None):
    try:
        v = float(x)
        return v if v == v and abs(v) != float("inf") else d
    except (TypeError, ValueError):
        return d


def _lim(x, a, b):
    return a if x < a else b if x > b else x


def _med(v):
    v = sorted(x for x in v if x is not None)
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2.0


def _pct(v, p):
    v = sorted(x for x in v if x is not None)
    if not v:
        return None
    return v[min(len(v) - 1, int(round(p * (len(v) - 1))))]


def _tramos(marcas, paso=PASO, min_s=1.0, pegar_s=0.5):
    """[True/False por muestra] -> [[a, b] en s], pegando huecos cortos y quitando los tramos de menos de min_s."""
    out, ini = [], None
    for i, m in enumerate(list(marcas) + [False]):
        if m and ini is None:
            ini = i
        elif not m and ini is not None:
            a, b = ini * paso, i * paso
            if out and a - out[-1][1] <= pegar_s:
                out[-1][1] = b
            else:
                out.append([a, b])
            ini = None
    return [[round(a, 2), round(b, 2)] for a, b in out if b - a >= min_s]


def _coma(x, dec=1):
    s = ("%.*f" % (dec, x))
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")


def _reloj(t):
    t = max(0.0, float(t))
    return "%d:%02d" % (int(t) // 60, int(t) % 60)


def _rango(a, b):
    return "%s-%s s" % (_coma(a), _coma(b))


def _ancho_medida(it):
    """Ancho (px) del cuadro chico en que se midió el barrido: 192 la horizontal, 108 la vertical."""
    h = it.get("horizontal")
    if h is None:
        h = (_f(it.get("ancho_visto"), 16) or 16) >= (_f(it.get("alto_visto"), 9) or 9)
    return 192.0 if h else 108.0


def _dur(it):
    return _f(it.get("dur"), 0.0) or 0.0


# -------------------------------------------------------------------------------------------- 13: belleza por tramo
def _notas(it):
    t = it.get("ia_tomas") or {}
    paso = _f(t.get("paso"), 0.0) or 0.0
    notas = [_f(x) for x in (t.get("nota") or [])]
    if paso <= 0 or not any(x is not None for x in notas):
        return [], 0.0
    return notas, paso


def _nota_a_10(n):
    lo, hi = BEL_RANGO
    return 10.0 * _lim((n - lo) / (hi - lo), 0.0, 1.0)


def belleza_tramo(it, a=None, b=None):
    """(21-dic, mejora 2413) Belleza de 0 a 10 del tramo [a, b] (s) de la toma; sin a ni b, la de la toma entera.
    Parte de la belleza que la 12B dio a la toma (ia.belleza) y la mueve hasta ±2 puntos según la nota que la IA de
    las tomas (CLIP + LAION, una cada `paso` s) dio a ESE tramo frente a la media de la toma. Sin la nota de la 12B,
    la de LAION llevada a 0-10; sin notas por tramo (o con el interruptor apagado), la de la toma. None si no hay nada.
    """
    try:
        toma = _f((it.get("ia") or {}).get("belleza"))
        notas, paso = _notas(it) if _mejora(2413) else ([], 0.0)
        validas = [x for x in notas if x is not None]
        if not validas:
            return None if toma is None else round(_lim(toma, 0.0, 10.0), 1)
        if a is None and b is None:
            del_tramo = validas
        else:
            a = max(0.0, _f(a, 0.0) or 0.0)
            b = _f(b, a) if b is not None else a
            i0 = _lim(int(a / paso), 0, len(notas) - 1)
            i1 = _lim(int(max(a, b - 1e-6) / paso), i0, len(notas) - 1)
            del_tramo = [x for x in notas[i0:i1 + 1] if x is not None]
            if not del_tramo:                       # ese tramo no tiene nota: la más cercana
                cerca = [(abs(k - i0), x) for k, x in enumerate(notas) if x is not None]
                del_tramo = [min(cerca)[1]]
        nt = sum(del_tramo) / len(del_tramo)
        if toma is None:
            return round(_nota_a_10(nt), 1)
        media = sum(validas) / len(validas)
        mover = (nt - media) * 10.0 / (BEL_RANGO[1] - BEL_RANGO[0])
        return round(_lim(toma + _lim(mover, -BEL_MOVER, BEL_MOVER), 0.0, 10.0), 1)
    except Exception:
        return None


def _belleza(it, der):
    notas, paso = _notas(it)
    if len([x for x in notas if x is not None]) < 1:
        return
    det = (it.get("ia") or {}).get("detalle") or {}
    cuadros = []
    for c in (det.get("cuadros") or [])[:16]:
        t = _f(c[0]) if isinstance(c, (list, tuple)) and c else None
        if t is None:
            continue
        n = belleza_tramo(it, t, t)
        if n is not None:
            cuadros.append([round(t, 2), n])
    if cuadros:
        der["bel_t"] = cuadros
    # el tramo más bonito (ventana corrida) y cuánto cambia la belleza dentro de la toma
    k = max(1, int(round(BEL_VENTANA_S / paso)))
    por_tramo = [belleza_tramo(it, i * paso, (i + 1) * paso) for i in range(len(notas))]
    por_tramo = [x for x in por_tramo if x is not None]
    if len(por_tramo) >= 2:
        der["bel_rango"] = [min(por_tramo), max(por_tramo)]
    if len(notas) > k:
        mejor = None
        for i in range(0, len(notas) - k + 1):
            n = belleza_tramo(it, i * paso, (i + k) * paso)
            if n is not None and (mejor is None or n > mejor[2]):
                mejor = [round(i * paso, 1), round(min(_dur(it) or (i + k) * paso, (i + k) * paso), 1), n]
        if mejor:
            der["bel_mejor"] = mejor


# ------------------------------------------------------------------------------- lo que el item trae cada 0,5 s
def _velocidades(it):
    """% del ancho del cuadro por segundo que barre la cámara en cada medio segundo, y (dx, dy) en esas unidades."""
    pan = (it.get("vista") or {}).get("pan") or []
    k = FPS_MEDIDA * 100.0 / _ancho_medida(it)
    out = []
    for q in pan:
        try:
            dx, dy = float(q[0]) * k, float(q[1]) * k
        except (TypeError, ValueError, IndexError):
            dx = dy = 0.0
        out.append((math.hypot(dx, dy), dx, dy))
    return out


def _malos(it, n):
    """[True por medio segundo] lo que la IA o las medidas ya dieron por malo (para no elegir ahí el mejor segundo)."""
    dur = _dur(it)
    malo = [False] * n

    def tachar(a, b):
        for i in range(max(0, int(a / PASO)), min(n, int(math.ceil(b / PASO)))):
            malo[i] = True
    ia = it.get("ia") or {}
    det = ia.get("detalle") or {}
    ini, fin = _f(det.get("ini_s"), 0.0) or 0.0, _f(det.get("fin_s"), 0.0) or 0.0
    if ini > 0:
        tachar(0.0, ini)
    if fin > 0:
        tachar(dur - fin, dur + PASO)
    for c in det.get("cuadros") or []:
        try:
            if str(c[1]) != "bien":
                tachar(float(c[0]) - MEJOR_ALREDEDOR_S, float(c[0]) + MEJOR_ALREDEDOR_S)
        except (TypeError, ValueError, IndexError):
            pass
    for m in (ia.get("limpio") or {}).get("malos") or []:
        try:
            a = float(m[3]) if len(m) > 4 else float(m[0]) - PASO / 2
            b = float(m[4]) if len(m) > 4 else float(m[0]) + PASO / 2
            tachar(a, b)
        except (TypeError, ValueError, IndexError):
            pass
    for ins in ia.get("instantes") or []:
        try:
            if ins[2] is False:
                tachar(float(ins[0]) - 1.5, float(ins[0]) + 1.5)
        except (TypeError, ValueError, IndexError):
            pass
    for o in it.get("oscuros") or []:
        try:
            tachar(float(o[0]), float(o[1]))
        except (TypeError, ValueError, IndexError):
            pass
    tem = it.get("temblor") or []
    vel = _velocidades(it)
    for i in range(n):
        if (i < len(tem) and (_f(tem[i], 0.0) or 0.0) >= TEMBLOR_SACUDIDA) or (i < len(vel) and vel[i][0] >= 2 * VEL_RAPIDA):
            malo[i] = True
    return malo


# ------------------------------------------------------------------------------------------ 14: el mejor segundo
def _mejor_segundo(it):
    """(segundo, de dónde sale) o None. «ia» = lo dijo la 12B (ia.detalle.mejor_s); si no, de lo que hay."""
    det = (it.get("ia") or {}).get("detalle") or {}
    m = _f(det.get("mejor_s"))
    dur = _dur(it)
    if m is not None:
        return round(m, 2), "ia"
    if dur <= 0:
        return None
    cal = [_f(x, 0.0) or 0.0 for x in (it.get("calidad") or [])]
    n = len(cal)
    if n < 2:
        return round(dur / 2.0, 2), "la mitad"
    malo = _malos(it, n)
    if dur >= 3.0:                                   # el arranque y la parada de la cámara
        malo[0] = malo[-1] = True
    notas, paso = _notas(it)
    validas = [x for x in notas if x is not None]
    media = sum(validas) / len(validas) if validas else None

    def bel(i):                                      # factor suave por belleza del tramo (0,85-1,15)
        if media is None:
            return 1.0
        j = min(len(notas) - 1, int(i * PASO / paso))
        x = notas[j] if notas[j] is not None else media
        return 1.0 + _lim((x - media) / (BEL_RANGO[1] - BEL_RANGO[0]), -0.15, 0.15)
    tem = [_f(x, 0.0) or 0.0 for x in (it.get("temblor") or [])]

    def punt(i):                                     # media de 3 muestras: un pico suelto de nitidez no manda
        v = [cal[k] * bel(k) * (1.0 - 0.25 * _lim((tem[k] if k < len(tem) else 0.0) / TEMBLOR_SACUDIDA, 0.0, 1.0))
             for k in range(max(0, i - 1), min(n, i + 2))]
        return sum(v) / len(v)
    # 1) un momento clave que la IA vio y sirve: el mejor medio segundo a ±1 s de él
    claves = []
    for ins in (it.get("ia") or {}).get("instantes") or []:
        try:
            if ins[1] and ins[2] is True:
                claves.append(float(ins[0]))
        except (TypeError, ValueError, IndexError):
            pass
    for c in (it.get("ia_tomas") or {}).get("clave") or []:
        try:
            if float(c[2]) >= MEJOR_CLAVE_MIN:
                claves.append(float(c[0]))
        except (TypeError, ValueError, IndexError):
            pass
    cand = set()
    for t in claves:
        for i in range(max(0, int((t - 1.0) / PASO)), min(n, int((t + 1.0) / PASO) + 1)):
            if not malo[i]:
                cand.add(i)
    origen = "momento clave"
    if not cand:
        cand = {i for i in range(n) if not malo[i]}
        origen = "belleza y nitidez"
    if not cand:
        cand = set(range(n))
        origen = "lo menos malo"
    i = max(sorted(cand), key=punt)
    return round(min(dur, i * PASO + PASO / 2.0), 2), origen


# -------------------------------------------------------------------------------------- 16: respiración del foco
def _respira(it):
    """Tramos [[a, b]] donde el enfoque va y viene con la cámara tranquila (el celular buscando foco en el salón):
    la nitidez del cuadro (vista.nit) Y la de su zona más nítida (vista.nitz) suben y bajan al menos RESPIRA_VECES
    veces seguidas, cada vez RESPIRA_VAIVEN de su nivel, en RESPIRA_EN_S o menos."""
    vi = it.get("vista") or {}
    nit = [_f(x) for x in (vi.get("nit") or [])]
    nitz = [_f(x) for x in (vi.get("nitz") or [])]
    huellas = vi.get("hash") or []
    n = len(nit)
    if n < 8 or any(x is None for x in nit):
        return []
    vel = _velocidades(it)
    tem = [_f(x, 0.0) or 0.0 for x in (it.get("temblor") or [])]
    quieta = [(vel[i][0] if i < len(vel) else 0.0) < RESPIRA_VEL and (tem[i] if i < len(tem) else 0.0) < RESPIRA_TEMBLOR
              for i in range(n)]
    ref = [_med(nit[max(0, i - 6):i + 7]) or 0.0 for i in range(n)]
    # zigzag: cada cambio de sentido de al menos RESPIRA_VAIVEN x su nivel, mientras la cámara sigue tranquila
    giros = []                                       # (dónde se confirma, +1 sube / -1 baja, dónde empezó, tanda)
    sentido, alto, bajo, tanda = 0, 0, 0, 0
    for i in range(1, n):
        if not quieta[i]:
            sentido, alto, bajo, tanda = 0, i, i, tanda + 1
            continue
        umbral = RESPIRA_VAIVEN * max(ref[i], 1e-6)
        if sentido >= 0 and nit[alto] - nit[i] >= umbral:
            giros.append((i, -1, alto, tanda))
            sentido, bajo = -1, i
        elif sentido <= 0 and nit[i] - nit[bajo] >= umbral:
            giros.append((i, 1, bajo, tanda))
            sentido, alto = 1, i
        else:
            if nit[i] > nit[alto]:
                alto = i
            if nit[i] < nit[bajo]:
                bajo = i
    marcas = [False] * n
    for k in range(len(giros) - RESPIRA_VECES + 1):
        grupo = giros[k:k + RESPIRA_VECES]
        a, b = grupo[0][2], grupo[-1][0]
        if (b - a) * PASO > RESPIRA_EN_S or any(grupo[j][1] == grupo[j + 1][1] or grupo[j][3] != grupo[j + 1][3]
                                                for j in range(len(grupo) - 1)):
            continue
        # la MISMA imagen todo el rato: si lo que se ve cambia (la cámara apunta a otro lado sin barrer rápido, alguien
        # cruza), la nitidez cambia por lo que hay delante, no por el foco (VISTO en la 047 de la boda 19-dic). La
        # huella de 72 bits (vista.hash) casi no cambia con el desenfoque y sí con otra imagen.
        if len(huellas) == n:
            try:
                h0 = int(huellas[a], 16)
                if any(bin(h0 ^ int(huellas[i], 16)).count("1") > RESPIRA_HUELLA for i in range(a + 1, b + 1)):
                    continue
            except (TypeError, ValueError):
                pass
        luz = [_f(c[0]) for c in (it.get("color") or [])[a:b + 1] if isinstance(c, (list, tuple)) and c]
        luz = [x for x in luz if x is not None]
        if luz and (max(luz) - min(luz)) > RESPIRA_LUZ * max(sum(luz) / len(luz), 0.02):
            continue                                 # las luces de la pista suben y bajan: la nitidez medida las sigue
        if len(nitz) == n and all(x is not None for x in nitz[a:b + 1]):     # también en la zona más nítida
            z = nitz[a:b + 1]
            if (max(z) - min(z)) < RESPIRA_VAIVEN * max(_med(z) or 0.0, 1e-6):
                continue
        for i in range(a, b + 1):
            marcas[i] = True
    return _tramos(marcas, min_s=1.5)


# ------------------------------------------------------------------------- 21 y 22: movimiento de cámara y velocidad
def _clase_muestra(v, dx, dy, tem):
    if tem >= TEMBLOR_SACUDIDA:
        return "sacudida"
    if v < VEL_QUIETA:
        return "quieta"
    if abs(dx) >= 2.0 * abs(dy):
        return "paneo"
    if abs(dy) >= 2.0 * abs(dx):
        return "inclinación"
    return "en movimiento"


def _clases(it):
    vel = _velocidades(it)
    tem = [_f(x, 0.0) or 0.0 for x in (it.get("temblor") or [])]
    tem = (tem + [0.0] * len(vel))[:len(vel)]
    cl = [_clase_muestra(v, dx, dy, tem[i]) for i, (v, dx, dy) in enumerate(vel)]
    suave = list(cl)                                 # una muestra suelta entre dos iguales toma la de sus vecinas
    for i in range(1, len(cl) - 1):
        if cl[i - 1] == cl[i + 1] != cl[i]:
            suave[i] = cl[i - 1]
    return suave, vel, tem


def _direccion(clase, dxs, dys):
    """Hacia dónde gira la cámara. dx > 0 = la imagen se corre a la derecha = la cámara gira a la izquierda."""
    if clase == "paneo" and dxs:
        return "izquierda" if sum(dxs) > 0 else "derecha"
    if clase == "inclinación" and dys:
        return "arriba" if sum(dys) > 0 else "abajo"
    return None


def _resumen_mov(cl, vel, tem, ia_camara=None, acerca=None):
    """(tipo, dirección, velocidad media %/s de lo que se mueve, parte que aguanta cámara lenta) de unas muestras."""
    n = len(cl)
    if not n:
        return None
    parte = {c: cl.count(c) / float(n) for c in set(cl)}
    mueve = [vel[i][0] for i in range(n) if cl[i] != "quieta"]
    v_med = _med(mueve) if mueve else (_med([v[0] for v in vel]) or 0.0)
    lenta = sum(1 for i in range(n) if vel[i][0] <= LENTA_VEL_MAX and tem[i] < LENTA_TEMBLOR_MAX) / float(n)
    tipo = "en movimiento"
    if parte.get("sacudida", 0) >= 0.35:
        tipo = "sacudida"
    elif parte.get("quieta", 0) >= QUIETA_PARTE:
        tipo = "quieta"
    else:
        for c in ("paneo", "inclinación"):
            idx = [i for i in range(n) if cl[i] == c]
            if len(idx) >= 0.4 * n:
                eje = [vel[i][1] if c == "paneo" else vel[i][2] for i in idx]
                mismo = max(sum(1 for x in eje if x > 0), sum(1 for x in eje if x < 0)) / float(len(eje))
                if mismo >= 0.7:
                    tipo = c
                    break
    direc = _direccion(tipo, [vel[i][1] for i in range(n) if cl[i] == tipo], [vel[i][2] for i in range(n) if cl[i] == tipo])
    # lo que solo sabe la 12B (mira la escena, no los píxeles) y lo medido en las ráfagas (acercarse no es barrer)
    if tipo in ("quieta", "en movimiento") and acerca is not None and abs(acerca) >= ACERCA_MIN:
        tipo, direc = ("se acerca" if acerca > 0 else "se aleja"), None
    elif ia_camara == "siguiendo" and tipo not in ("quieta", "sacudida"):
        tipo = "sigue al sujeto"
    elif ia_camara == "caminando" and tipo == "en movimiento":
        tipo = "caminando"
    return tipo, direc, round(v_med, 1), round(lenta, 2)


def _ritmo(v):
    return "lento" if v < VEL_LENTA else "medio" if v < VEL_RAPIDA else "rápido"


def movimiento_tramo(it, a, b):
    """(21-dic, mejoras 2421 y 2422) {"tipo", "dir", "vel" (% del ancho por s), "ritmo", "lenta" (True si el tramo
    entero aguanta cámara lenta: ni barre rápido ni tiembla)} del tramo [a, b] s de la toma, con lo medido cada 0,5 s;
    None si no hay medida o está apagado."""
    try:
        if not _mejora(2421):
            return None
        cl, vel, tem = _clases(it)
        if not cl:
            return None
        i0 = _lim(int(max(0.0, float(a)) / PASO), 0, len(cl) - 1)
        i1 = _lim(int(math.ceil(max(float(a), float(b)) / PASO)), i0 + 1, len(cl))
        r = _resumen_mov(cl[i0:i1], vel[i0:i1], tem[i0:i1], ((it.get("ia") or {}).get("detalle") or {}).get("camara"))
        if not r:
            return None
        out = {"tipo": r[0], "dir": r[1]}
        if _mejora(2422):
            out.update({"vel": r[2], "ritmo": _ritmo(r[2] if r[0] != "quieta" else 0.0),
                        "lenta": bool(r[0] != "sacudida" and r[3] >= 0.9)})
        return out
    except Exception:
        return None


def _movimiento(it, der, medido):
    cl, vel, tem = _clases(it)
    if not cl:
        return
    acerca = None
    if medido:
        z = [x for x in (medido.get("acerca") or []) if x is not None]
        # con gente cruzando la medida baila: solo si TODOS los puntos van al mismo lado y con fuerza; y solo en tomas
        # cortas (nadie se acerca 3 minutos seguidos: VISTO en la 036 de la boda 19-dic, un baile de 175 s)
        if len(z) >= 2 and _dur(it) <= ACERCA_DUR_MAX and min(abs(x) for x in z) >= ACERCA_MIN and \
                (all(x > 0 for x in z) or all(x < 0 for x in z)):
            acerca = _med(z)
    r = _resumen_mov(cl, vel, tem, ((it.get("ia") or {}).get("detalle") or {}).get("camara"), acerca)
    if not r:
        return
    tipo, direc, v_med, lenta = r
    if _mejora(2421):
        der["mov"] = tipo
        if direc:
            der["mov_dir"] = direc
        # por tramos: corridas de la misma clase de al menos 1 s (las más cortas se pegan a la de antes)
        tramos = []
        for i, c in enumerate(cl):
            if tramos and tramos[-1][2] == c:
                tramos[-1][1] = i + 1
            else:
                tramos.append([i, i + 1, c])
        pegados = []
        for t in tramos:
            if pegados and (t[1] - t[0]) * PASO < 1.0:
                pegados[-1][1] = t[1]
            elif pegados and pegados[-1][2] == t[2]:
                pegados[-1][1] = t[1]
            else:
                pegados.append(list(t))
        if 2 <= len(pegados) <= 12:
            der["mov_t"] = [[round(t[0] * PASO, 1), round(min(_dur(it) or t[1] * PASO, t[1] * PASO), 1), t[2]]
                            for t in pegados]
    if _mejora(2422):
        der["mov_vel"] = 0.0 if tipo == "quieta" else v_med
        der["mov_ritmo"] = _ritmo(der["mov_vel"])
        der["mov_lenta"] = lenta                     # parte de la toma (0-1) que aguanta cámara lenta


# ------------------------------------------------------------------------------- 25: estabilización que ya trae
def _estabilizada(it):
    """«cámara» si el aparato estabiliza SIEMPRE lo que graba (por el modelo: el archivo no lo dice en ningún campo
    que se pueda leer). iPhone: óptica + electrónica de serie; dron DJI: cardán + electrónica; GoPro HERO: HyperSmooth
    de fábrica. Lo demás, sin dato (None): ahí manda el temblor medido."""
    texto = " ".join(str(it.get(k) or "") for k in ("marca", "camara", "codificador", "handler")).lower()
    if "iphone" in texto or ("apple" in texto and "core media" in texto):
        return "cámara"
    if "dji" in texto:
        return "cámara"
    if "gopro" in texto or "hero" in texto:
        return "cámara"
    return None


# ----------------------------------------------------------------------------------------- caché de lo medido
def _huella(it):
    """Seña que no cambia cuando el programa renombra el archivo o le escribe los metadatos (cambia el tamaño)."""
    orig = it.get("nombre_original")
    if not orig:
        return None
    return "%s|%.2f|%sx%s|%s" % (orig, _dur(it), it.get("ancho"), it.get("alto"), it.get("hora_camara") or "")


def _clave(it):
    try:
        return "%s|%d" % (os.path.basename(it["ruta"]), os.path.getsize(it["ruta"]))
    except (OSError, KeyError, TypeError):
        return None


def _leer():
    """{clave: medida} de lo ya medido (se relee solo si el archivo cambió)."""
    try:
        mt = os.path.getmtime(CACHE)
    except OSError:
        return {}
    with _candado:
        if _memo["mtime"] != mt:
            try:
                with open(CACHE, encoding="utf-8") as f:
                    j = json.load(f)
                datos = j.get("datos") if isinstance(j, dict) and j.get("v") == VERSION else {}
                datos = datos if isinstance(datos, dict) else {}
            except Exception:
                datos = {}
            _memo.update(mtime=mt, datos=datos,
                         huellas={m.get("h"): k for k, m in datos.items() if isinstance(m, dict) and m.get("h")})
        return _memo["datos"]


def _medido(it, datos=None):
    """La medida guardada de esta toma (por «nombre|tamaño»; si el programa la renombró, por su seña) o None."""
    datos = _leer() if datos is None else datos
    if not datos:
        return None
    m = datos.get(_clave(it))
    if m is None:
        k = _memo["huellas"].get(_huella(it))
        m = datos.get(k) if k else None
    return m if isinstance(m, dict) else None


def _guardar(nuevos):
    """Suma {clave: medida} a la caché (vuelve a leer el disco antes: otro proceso pudo escribir)."""
    if not nuevos:
        return
    with _candado:
        try:
            with open(CACHE, encoding="utf-8") as f:
                j = json.load(f)
            datos = j.get("datos") if isinstance(j, dict) and j.get("v") == VERSION else {}
            datos = datos if isinstance(datos, dict) else {}
        except Exception:
            datos = {}
        viejas = {m.get("h"): k for k, m in datos.items() if isinstance(m, dict) and m.get("h")}
        for k, m in nuevos.items():
            otra = viejas.get(m.get("h"))
            if otra and otra != k:                   # la misma toma con el nombre o el tamaño de antes
                datos.pop(otra, None)
            datos[k] = m
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        tmp = CACHE + ".escribiendo"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"v": VERSION, "datos": datos}, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, CACHE)
        _memo["mtime"] = None


# --------------------------------------------------------------------------------- de lo medido a it["der"]
def _nivel_ruido(luz, sombra):
    s = 1000.0 * max(luz or 0.0, sombra or 0.0)
    return 1 + sum(s >= u for u in RUIDO_UMBRALES)


def _de_lo_medido(it, der, m, sin_zoom):
    ts = m.get("t") or []
    if _mejora(2415):
        foco = m.get("foco") or []
        con_cara = [(ts[i], foco[i]) for i in range(min(len(ts), len(foco))) if foco[i] is not None]
        if con_cara:
            malos = [t for t, r in con_cara if r < FOCO_RAZON]
            der["foco_sujeto"] = "fondo" if len(malos) * 2 >= len(con_cara) and malos else \
                "a ratos" if malos else "bien"
            if malos:
                der["foco_t"] = [round(t, 1) for t in malos]
    if _mejora(2417):
        par = [x for x in (m.get("parp") or []) if x is not None]
        ban = [b for b in (m.get("bandas") or []) if b]
        fuerte = [x for x in par if x >= PARPADEO_MIN]
        con_bandas = [b for b in ban if b[0] >= BANDAS_MIN and b[1] >= BANDAS_COH]
        if fuerte and len(fuerte) * 2 >= len(par):   # en la mitad o más de los puntos
            der["parpadeo"] = round(_med(fuerte), 1)
        if con_bandas and len(con_bandas) * 2 >= len(ban):
            der["bandas"] = round(_med([b[0] for b in con_bandas]), 1)
    if _mejora(2418):
        for clave, campo, minimo in (("quem_piel", "q_piel", QUEM_PIEL_MIN), ("quem_ropa", "q_ropa", QUEM_ROPA_MIN)):
            v = m.get(campo) or []
            peor = [(v[i], ts[i]) for i in range(min(len(v), len(ts))) if v[i] is not None and v[i] >= minimo]
            if peor:
                der[clave] = [round(max(peor)[0], 2)] + [round(t, 1) for _, t in sorted(peor, key=lambda p: p[1])][:6]
    if _mejora(2419):
        luz, som = m.get("ruido") or [], m.get("sombra") or []
        niv = [[round(ts[i], 1), _nivel_ruido(luz[i], som[i] if i < len(som) else None)]
               for i in range(min(len(ts), len(luz))) if luz[i] is not None]
        if niv:
            der["ruido_t"] = niv
    if _mejora(2420):
        g = [x for x in (m.get("grados") or []) if x is not None]
        total = len(m.get("grados") or [])
        if g and len(g) * 2 >= total:
            med = _med(g)
            cerca = [x for x in g if abs(x - med) <= 1.5]
            if len(cerca) * 3 >= len(g) * 2 and (len(g) >= 2 or total == 1):
                der["grados"] = round(sum(cerca) / len(cerca), 1)
    if _mejora(2423):
        e = [x for x in (m.get("esq") or []) if x is not None]
        if len(e) >= 2:
            for bit, nombre in ((1, "arriba a la izquierda"), (2, "arriba a la derecha"),
                                (4, "abajo a la izquierda"), (8, "abajo a la derecha")):
                if sum(1 for x in e if x & bit) >= max(2, math.ceil(ESQUINA_PARTE * len(e))):
                    der["esquina"] = nombre
                    break
    if _mejora(2424):
        lente, f35 = m.get("lente"), _f(m.get("f35"))
        if lente:
            der["lente"] = lente if f35 is None else "%s (%s mm)" % (lente, _coma(f35, 0))
            base = sin_zoom.get(lente)
            if f35 and base and f35 / base >= ZOOM_MIN:
                der["zoom"] = round(f35 / base, 1)
    if _mejora(2426):
        if m.get("cong"):
            der["cong"] = [[round(a, 2), round(b, 2)] for a, b in m["cong"][:8]]
        if m.get("saltos"):
            der["saltos"] = [[round(a, 2), round(b, 2)] for a, b in m["saltos"][:8]]
        if (m.get("rep") or 0) >= 3:
            der["rep"] = int(m["rep"])


def _lente_corta(modelo):
    """«iPhone 17 Pro Max back triple camera 6.765mm f/1.78» -> «6.765mm f/1.78» (lo que distingue al lente)."""
    partes = str(modelo or "").split()
    for i, p in enumerate(partes):
        if p.lower().endswith("mm") and p[:1].isdigit():
            return " ".join(partes[i:i + 2])
    return str(modelo or "")[-24:] or None


def _focales_sin_zoom(items, datos):
    """{lente: focal equivalente sin zoom}: la de la tabla o, si no está, la menor vista con ese lente en el evento."""
    vistas = {}
    for it in items:
        if not _es_video(it):
            continue
        m = _medido(it, datos)
        if m and m.get("lente") and _f(m.get("f35")):
            vistas.setdefault(m["lente"], []).append(float(m["f35"]))
    out = {}
    for lente, fs in vistas.items():
        tabla = LENTES_SIN_ZOOM.get(lente.split()[0]) if lente else None
        out[lente] = min([tabla] + fs) if tabla else min(fs)
    return out


def aplicar(items, log=None):
    """Añade a cada toma de video it["der"] lo de los números 13-26 (ver arriba). Rápido: solo usa lo que el item ya
    trae y lo que medir() dejó guardado. No lanza nunca. Devuelve {"dato": cuántos items lo llevan}."""
    cuenta = {}
    try:
        datos = _leer() if any(_mejora(n) for n in (2415, 2417, 2418, 2419, 2420, 2421, 2423, 2424, 2426)) else {}
        sin_zoom = _focales_sin_zoom(items, datos) if datos and _mejora(2424) else {}
    except Exception:
        datos, sin_zoom = {}, {}
    for it in items or []:
        try:
            if not _es_video(it):
                continue
            der = it.setdefault("der", {})
            for k in MIS_CLAVES:
                der.pop(k, None)
            if _mejora(2413):
                _belleza(it, der)
            if _mejora(2414):
                r = _mejor_segundo(it)
                if r:
                    der["mejor_s"], der["mejor_por"] = r
            if _mejora(2416):
                va = _respira(it)
                if va:
                    der["foco_va"] = va
            m = _medido(it, datos) if datos else None
            if _mejora(2421) or _mejora(2422):
                _movimiento(it, der, m)
            if _mejora(2425):
                e = _estabilizada(it)
                if e:
                    der["estab"] = e
            if m:
                _de_lo_medido(it, der, m, sin_zoom)
            if not der:
                it.pop("der", None)
            for k in MIS_CLAVES:
                if k in der:
                    cuenta[k] = cuenta.get(k, 0) + 1
        except Exception as ex:
            if log:
                try:
                    log("Calidad por tramos: %s (%s)" % (it.get("nombre") if isinstance(it, dict) else "?", ex))
                except Exception:
                    pass
    return cuenta


def defectos_tramo(it, a, b):
    """Lo que estropea el tramo [a, b] s según it["der"] (ya aplicado): lista de textos cortos, [] si nada."""
    out = []
    try:
        der = it.get("der") or {}
        a, b = float(a), float(b)

        def toca(tramos):
            return any(x[0] < b and x[1] > a for x in tramos or [])
        if toca(der.get("foco_va")):
            out.append("el enfoque va y viene")
        if toca(der.get("cong")):
            out.append("imagen congelada")
        if any(a - 0.2 <= x[0] <= b for x in der.get("saltos") or []):
            out.append("salto de cuadros")
        if any(a - 1.0 <= t <= b + 1.0 for t in der.get("foco_t") or []):
            out.append("la cara fuera de foco")
        for clave, texto in (("quem_piel", "piel quemada"), ("quem_ropa", "ropa quemada")):
            if any(a - 1.0 <= t <= b + 1.0 for t in (der.get(clave) or [])[1:]):
                out.append(texto)
        if der.get("esquina"):
            out.append("algo tapa la esquina de %s" % der["esquina"])
        if der.get("bandas"):
            out.append("bandas de luz")
        elif der.get("parpadeo"):
            out.append("luces que parpadean")
    except Exception:
        pass
    return out


# ------------------------------------------------------------------------------------- metadatos legibles
def lineas(it):
    """[("CALIDAD", texto)] de lo que vale la pena leer de esta toma ([] si no hay nada que decir)."""
    out = []
    try:
        der = (it or {}).get("der") or {}
        if not der or not _es_video(it):
            return []

        def pon(texto):
            out.append(("CALIDAD", texto))
        # movimiento de cámara
        if der.get("mov"):
            mov = der["mov"]
            if mov in ("quieta", "en movimiento", "caminando"):
                t = "cámara " + mov
            elif mov in ("se acerca", "se aleja", "sigue al sujeto"):
                t = "la cámara " + mov
            elif mov == "sacudida":
                t = "cámara con sacudidas"
            else:
                d = der.get("mov_dir")
                t = mov if not d else "%s hacia %s%s" % (mov, "la " if d in ("izquierda", "derecha") else "", d)
            if der.get("mov_ritmo") and der["mov"] not in ("quieta", "sacudida"):
                t += ", %s (%s %% del ancho por segundo)" % (der["mov_ritmo"], _coma(der.get("mov_vel") or 0.0))
            if "mov_lenta" in der:
                p = der["mov_lenta"]
                t += "; aguanta cámara lenta entera" if p >= 0.9 else "; no aguanta cámara lenta" if p < 0.2 else \
                    "; aguanta cámara lenta en el %d %% de la toma" % round(100 * p)
            pon(t)
        if der.get("estab"):
            tem = _med([_f(x) for x in (it.get("temblor") or [])])
            if tem is not None and tem >= 0.6:
                pon("viene estabilizada por la cámara y aun así tiembla")
            else:
                pon("ya viene estabilizada por la cámara: el estabilizador de DaVinci sobra")
        # belleza y mejor segundo
        if der.get("bel_mejor") and der.get("bel_rango") and der["bel_rango"][1] - der["bel_rango"][0] >= 1.0:
            a, b, n = der["bel_mejor"]
            pon("lo más bonito está en %s (belleza %s de 10; el resto baja hasta %s)" % (
                _rango(a, b), _coma(n), _coma(der["bel_rango"][0])))
        if der.get("mejor_s") is not None and der.get("mejor_por") not in (None, "ia"):
            pon("mejor segundo %s (por %s)" % (_reloj(der["mejor_s"]), der["mejor_por"]))
        # foco
        if der.get("foco_sujeto") in ("fondo", "a ratos"):
            ts = ", ".join(_reloj(t) for t in (der.get("foco_t") or [])[:4])
            pon(("el foco está en el fondo, no en la cara (%s)" if der["foco_sujeto"] == "fondo" else
                 "a ratos la cara queda más blanda que el fondo (%s)") % ts)
        if der.get("foco_va"):
            pon("el enfoque va y viene en %s" % ", ".join(_rango(a, b) for a, b in der["foco_va"][:4]))
        # luz
        if der.get("bandas"):
            pon("bandas de luz que suben y bajan (luces LED): no va en cámara lenta")
        elif der.get("parpadeo"):
            pon("la luz cambia de un cuadro al siguiente (luces de pista o LED que parpadean, %s %%)"
                % _coma(der["parpadeo"]))
        for clave, texto in (("quem_piel", "piel quemada"), ("quem_ropa", "vestido o traje quemado")):
            v = der.get(clave)
            if v:
                pon("%s: hasta %d %% sin textura (%s)" % (texto, round(100 * v[0]),
                                                           ", ".join(_reloj(t) for t in v[1:5])))
        r = der.get("ruido_t") or []
        if r:
            niveles = [x[1] for x in r]
            if max(niveles) - min(niveles) >= 2:
                peor = max(r, key=lambda x: x[1])
                mejor = min(r, key=lambda x: x[1])
                pon("el ruido cambia dentro de la toma: nivel %d de 5 hacia %s y %d hacia %s" % (
                    peor[1], _reloj(peor[0]), mejor[1], _reloj(mejor[0])))
        # encuadre
        g = der.get("grados")
        if g is not None and abs(g) >= 1.0:
            pon("horizonte torcido %s° (cae a la %s): %s" % (
                _coma(abs(g)), "derecha" if g > 0 else "izquierda",
                "se endereza con recorte" if abs(g) <= GRADOS_RECORTE else "es mucho para enderezarlo con recorte"))
        if der.get("esquina"):
            pon("algo (dedo, correa o mano) tapa la esquina de %s" % der["esquina"])
        if der.get("zoom"):
            pon("zoom digital %sx (lente %s): puede salir blanda" % (_coma(der["zoom"]), der.get("lente") or "?"))
        # el archivo
        if der.get("cong"):
            pon("imagen congelada en %s" % ", ".join(_rango(a, b) for a, b in der["cong"][:4]))
        if der.get("saltos"):
            pon("se cayeron cuadros en %s" % ", ".join(_reloj(a) for a, _ in der["saltos"][:5]))
        if der.get("rep"):
            pon("%d cuadros repetidos sueltos (tirones)" % der["rep"])
    except Exception:
        pass
    return out


# ================================================================================================= MEDIR (ffmpeg)
def _atomos(b, ini, fin):
    p = ini
    while p + 8 <= fin:
        tam, tipo = struct.unpack(">I4s", b[p:p + 8])
        cab = 8
        if tam == 1:
            if p + 16 > fin:
                return
            tam, cab = struct.unpack(">Q", b[p + 8:p + 16])[0], 16
        elif tam == 0:
            tam = fin - p
        if tam < cab or p + tam > fin:
            return
        yield tipo, p + cab, p + tam
        p += tam


def _leer_moov(ruta, tope_mb=64):
    """El átomo «moov» de un MOV / MP4 (la ficha del archivo: unos cientos de KB), sin leer el video. None si no es."""
    try:
        total = os.path.getsize(ruta)
        with open(ruta, "rb") as fh:
            p = 0
            for _ in range(64):
                if p + 8 > total:
                    return None
                fh.seek(p)
                cab = fh.read(16)
                if len(cab) < 8:
                    return None
                tam, tipo = struct.unpack(">I4s", cab[:8])
                c = 8
                if tam == 1 and len(cab) == 16:
                    tam, c = struct.unpack(">Q", cab[8:16])[0], 16
                elif tam == 0:
                    tam = total - p
                if tam < c:
                    return None
                if tipo == b"moov":
                    if tam - c > tope_mb << 20:
                        return None
                    fh.seek(p + c)
                    return fh.read(tam - c)
                p += tam
    except Exception:
        return None
    return None


def _meta_atomo(b, ini, fin):
    """{clave: valor} de un átomo «meta» de QuickTime (keys + ilst)."""
    claves, out = [], {}
    for t, a, z in _atomos(b, ini, fin):
        if t == b"keys":
            n = struct.unpack(">I", b[a + 4:a + 8])[0]
            q = a + 8
            for _ in range(min(n, 256)):
                tk = struct.unpack(">I", b[q:q + 4])[0]
                if tk < 8 or q + tk > z:
                    break
                claves.append(b[q + 8:q + tk].decode("utf-8", "replace"))
                q += tk
        elif t == b"ilst":
            for t2, a2, z2 in _atomos(b, a, z):
                i = struct.unpack(">I", t2)[0]
                for t3, a3, z3 in _atomos(b, a2, z2):
                    if t3 == b"data" and 0 < i <= len(claves):
                        tipo = struct.unpack(">I", b[a3:a3 + 4])[0] & 0xffffff
                        v = b[a3 + 8:z3]
                        if tipo == 1:
                            out[claves[i - 1]] = v.decode("utf-8", "replace")
                        elif tipo == 23 and len(v) == 4:
                            out[claves[i - 1]] = struct.unpack(">f", v)[0]
                        elif tipo in (21, 22, 65, 66, 67, 74, 75, 76, 77, 78) and len(v) <= 8:
                            out[claves[i - 1]] = int.from_bytes(v, "big", signed=tipo in (21, 65, 66, 67, 74))
    return out


def _pista_video(b):
    """(inicio, fin) del primer «trak» de video dentro del moov, o None."""
    for t, a, z in _atomos(b, 0, len(b)):
        if t != b"trak":
            continue
        for t2, a2, z2 in _atomos(b, a, z):
            if t2 == b"mdia":
                for t3, a3, z3 in _atomos(b, a2, z2):
                    if t3 == b"hdlr" and b[a3 + 8:a3 + 12] == b"vide":
                        return a, z
    return None


def _lente_del_archivo(b):
    """(24) (lente, focal equivalente a 35 mm) de la pista de video: el iPhone lo escribe ahí (ffprobe no lo enseña)."""
    pv = _pista_video(b)
    if not pv:
        return None, None
    for t, a, z in _atomos(b, pv[0], pv[1]):
        if t == b"meta":
            m = _meta_atomo(b, a, z)
            lente = m.get("com.apple.quicktime.camera.lens_model")
            f35 = _f(m.get("com.apple.quicktime.camera.focal_length.35mm_equivalent"))
            return (_lente_corta(lente) if lente else None), f35
    return None, None


def _tabla_cuadros(b):
    """(26) (duración de cada cuadro en s, peso en bytes de cada cuadro, es cuadro clave) de la pista de video, de las
    tablas stts / stsz / stss del archivo: todos los cuadros de la toma en milisegundos, sin decodificar nada."""
    import numpy as np
    pv = _pista_video(b)
    if not pv:
        return None
    escala, stts, stsz, stss = None, None, None, None
    for t, a, z in _atomos(b, pv[0], pv[1]):
        if t != b"mdia":
            continue
        for t2, a2, z2 in _atomos(b, a, z):
            if t2 == b"mdhd":
                escala = struct.unpack(">I", b[a2 + (20 if b[a2] == 1 else 12):a2 + (24 if b[a2] == 1 else 16)])[0]
            elif t2 == b"minf":
                for t3, a3, z3 in _atomos(b, a2, z2):
                    if t3 == b"stbl":
                        for t4, a4, z4 in _atomos(b, a3, z3):
                            if t4 == b"stts":
                                stts = (a4, z4)
                            elif t4 == b"stsz":
                                stsz = (a4, z4)
                            elif t4 == b"stss":
                                stss = (a4, z4)
    if not escala or not stts or not stsz:
        return None
    n = struct.unpack(">I", b[stts[0] + 4:stts[0] + 8])[0]
    pares = np.frombuffer(b, dtype=">u4", count=2 * n, offset=stts[0] + 8).reshape(n, 2)
    dur = np.repeat(pares[:, 1].astype(np.float64) / escala, pares[:, 0].astype(np.int64))
    fijo, cuantos = struct.unpack(">II", b[stsz[0] + 4:stsz[0] + 12])
    if fijo:
        return None                                  # todos los cuadros pesan lo mismo (sin comprimir): no dice nada
    peso = np.frombuffer(b, dtype=">u4", count=cuantos, offset=stsz[0] + 12).astype(np.float64)
    m = min(len(dur), len(peso))
    dur, peso = dur[:m], peso[:m]
    clave = np.zeros(m, dtype=bool)
    if stss:
        k = struct.unpack(">I", b[stss[0] + 4:stss[0] + 8])[0]
        idx = np.frombuffer(b, dtype=">u4", count=k, offset=stss[0] + 8).astype(np.int64) - 1
        clave[idx[(idx >= 0) & (idx < m)]] = True
    return dur, peso, clave


def _congelados(b):
    """(26) (tramos congelados [[a, b]], saltos [[segundo, cuánto dura el hueco]]) o (None, None) si no se pudo leer.
    Congelado = CONG_MIN cuadros seguidos, no clave, que pesan menos de CONG_PARTE del cuadro normal: el compresor no
    encontró imagen nueva (una escena quieta en trípode no baja tanto: el grano del sensor sigue cambiando).
    Salto = un cuadro que dura más de SALTO_RAZON veces lo normal: la cámara dejó caer cuadros."""
    import numpy as np
    tabla = _tabla_cuadros(b)
    if tabla is None:
        return None, None, 0
    dur, peso, clave = tabla
    if len(dur) < 8:
        return [], [], 0
    t = np.concatenate([[0.0], np.cumsum(dur)])
    normal = float(np.median(dur))
    saltos = [[float(t[i]), float(dur[i])] for i in np.nonzero(dur[:-1] > SALTO_RAZON * normal)[0][:50]]
    ref = float(np.median(peso[~clave])) if (~clave).sum() >= 4 else float(np.median(peso))
    chico = (peso < CONG_PARTE * ref) & ~clave
    cong, ini, sueltos = [], None, 0
    for i, c in enumerate(list(chico) + [False]):
        if c and ini is None:
            ini = i
        elif not c and ini is not None:
            if cong and t[ini] - cong[-1][1] <= 3.5 * normal:
                cong[-1][1] = float(t[i])            # el compresor mete un cuadro «normal» cada tanto: es el mismo tramo
            elif i - ini >= CONG_MIN:
                cong.append([float(t[ini]), float(t[i])])
            else:
                sueltos += i - ini                   # uno o dos cuadros repetidos: un tirón, no un congelado
            ini = None
    return cong[:50], saltos, sueltos


# ---- caras en el procesador (YuNet, el mismo modelo de caras.py, pero SIEMPRE en el procesador: 9 ms por cuadro)
_yunet = {"s": None, "falla": False}
_candado_run = threading.Lock()


def _sesion_caras():
    with _candado:
        if _yunet["s"] is None and not _yunet["falla"]:
            try:
                import onnxruntime as ort
                op = ort.SessionOptions()
                op.log_severity_level = 3
                op.intra_op_num_threads = 1
                _yunet["s"] = ort.InferenceSession(
                    os.path.join(rutas.RECURSOS, "modelos", "face_detection_yunet_2023mar.onnx"), op,
                    providers=["CPUExecutionProvider"])
            except Exception:
                _yunet["falla"] = True
        return _yunet["s"]


def _caras(u8):
    """Caras de una imagen RGB uint8: [(x, y, ancho, alto, puntaje)] de la más grande a la más chica; None si no hay
    detector. La misma lectura de YuNet que caras.detectar (640 x 640, puntaje >= 0,8)."""
    import numpy as np
    s = _sesion_caras()
    if s is None:
        return None
    h, w = u8.shape[:2]
    lado = 640
    esc = lado / float(max(h, w))
    paso_px = max(1, int(round(1.0 / esc)))
    chica = u8[::paso_px, ::paso_px]                 # 1920 -> 640 quitando píxeles (basta para encontrar caras)
    esc = chica.shape[1] / float(w)
    lienzo = np.zeros((lado, lado, 3), np.float32)
    nh, nw = min(lado, chica.shape[0]), min(lado, chica.shape[1])
    lienzo[:nh, :nw] = chica[:nh, :nw, ::-1]
    with _candado_run:
        sal = dict(zip([o.name for o in s.get_outputs()], s.run(None, {"input": lienzo.transpose(2, 0, 1)[None]})))
    cajas = []
    for paso in (8, 16, 32):
        cols = lado // paso
        p = np.sqrt(np.clip(sal["cls_%d" % paso][0, :, 0], 0, 1) * np.clip(sal["obj_%d" % paso][0, :, 0], 0, 1))
        cuales = np.nonzero(p >= 0.80)[0]
        if not len(cuales):
            continue
        bb = sal["bbox_%d" % paso][0][cuales]
        c, r = (cuales % cols).astype(np.float32), (cuales // cols).astype(np.float32)
        cx, cy = (c + bb[:, 0]) * paso, (r + bb[:, 1]) * paso
        ww, hh = np.exp(bb[:, 2]) * paso, np.exp(bb[:, 3]) * paso
        for i in range(len(cuales)):
            cajas.append(((cx[i] - ww[i] / 2) / esc, (cy[i] - hh[i] / 2) / esc, ww[i] / esc, hh[i] / esc,
                          float(p[cuales[i]])))
    cajas.sort(key=lambda q: -q[4])
    out = []
    for q in cajas:
        encima = False
        for o in out:
            x0, y0 = max(q[0], o[0]), max(q[1], o[1])
            x1, y1 = min(q[0] + q[2], o[0] + o[2]), min(q[1] + q[3], o[1] + o[3])
            inter = max(0.0, x1 - x0) * max(0.0, y1 - y0)
            if inter / max(1e-6, q[2] * q[3] + o[2] * o[3] - inter) >= 0.3:
                encima = True
                break
        if not encima:
            out.append(q)
    out.sort(key=lambda q: -q[3])
    return [tuple(float(v) for v in q) for q in out]


# ---- medidas de un cuadro fijo (1920 x 1080 o 1080 x 1920, RGB)
def _caja(x, y, w, h, alto, ancho):
    x0, y0 = int(_lim(x, 0, ancho - 1)), int(_lim(y, 0, alto - 1))
    x1, y1 = int(_lim(x + w, x0 + 1, ancho)), int(_lim(y + h, y0 + 1, alto))
    return x0, y0, x1, y1


def _foco_y_quemado(x, g, caras):
    """(15 y 18) (razón bordes de la cara / bordes del fondo, alto de la cara más grande, parte de la piel quemada,
    parte de la ropa quemada). Los bordes = percentil 95 del laplaciano: en una cara en foco mandan ojos, cejas y
    boca; con el foco en el fondo, ese percentil cae muy por debajo del de lo que hay detrás. La razón es la MEJOR de
    las 3 caras más grandes (VISTO en la 016 de la boda 19-dic: un niño cruza pegado a la cámara, borroso —0,35—, con
    los novios nítidos detrás —0,8—: lo que importa es que alguna cara principal esté en foco). El quemado, el PEOR
    de esas caras."""
    import numpy as np
    alto, ancho = g.shape
    corto = float(min(alto, ancho))
    grandes = [c for c in caras or [] if c[3] >= CARA_MIN * corto]
    if not grandes:
        return None, None, None, None
    ch = grandes[0][3]
    lap = np.abs(g[1:-1, 2:] + g[1:-1, :-2] + g[2:, 1:-1] + g[:-2, 1:-1] - 4 * g[1:-1, 1:-1])
    e_cara = 0.0
    for c in grandes[:3]:
        x0, y0, x1, y1 = _caja(c[0], c[1], c[2], c[3], alto - 2, ancho - 2)
        e_cara = max(e_cara, float(np.percentile(lap[y0:y1, x0:x1], 95)))
    fondo = np.ones(lap.shape, dtype=bool)
    for c in grandes[:6]:                            # fuera las personas: su cara y su cuerpo (3 x 6 caras)
        bx0, by0, bx1, by1 = _caja(c[0] - c[2], c[1] - 0.3 * c[3], 3 * c[2], 6.3 * c[3], alto - 2, ancho - 2)
        fondo[by0:by1, bx0:bx1] = False
    muestra = lap[::2, ::2][fondo[::2, ::2]]
    razon = None
    if muestra.size >= 5000:
        e_fondo = float(np.percentile(muestra, 95))
        razon = round(e_cara / max(e_fondo, 1e-5), 2)
    quem = x.min(axis=2) >= QUEMADO
    q_piel, q_ropa = 0.0, None
    for c in grandes[:3]:
        # piel: el óvalo de la cara (el 70 % central de la caja)
        px0, py0, px1, py1 = _caja(c[0] + 0.15 * c[2], c[1] + 0.15 * c[3], 0.7 * c[2], 0.7 * c[3], alto, ancho)
        q_piel = max(q_piel, float(quem[py0:py1, px0:px1].mean()))
        # ropa: de la barbilla hacia abajo, 3 anchos de cara por 4,5 altos
        rx0, ry0, rx1, ry1 = _caja(c[0] - c[2], c[1] + 1.2 * c[3], 3 * c[2], 4.5 * c[3], alto, ancho)
        if (ry1 - ry0) >= c[3]:
            q_ropa = max(q_ropa or 0.0, float(quem[ry0:ry1, rx0:rx1].mean()))
    return razon, round(ch / corto, 3), round(q_piel, 3), None if q_ropa is None else round(q_ropa, 3)


def _grados(g, lado=16):
    """(20) Grados que está torcida la imagen (> 0: cae a la derecha, el lado derecho del horizonte más abajo) y la
    confianza, de un cuadro gris. La imagen se parte en bloques de 16 px; de cada bloque con UN borde recto (tensor
    de estructura, coherencia >= 0,6) sale su dirección, mucho más fina que la de un píxel; el pico del reparto de
    esas direcciones entre -12 y +12 grados es el giro. Mandan los bordes verticales (columnas, puertas, marcos: no se
    inclinan al girar la cámara a los lados); los horizontales, solo si no hay verticales.
    MEDIDO girando a propósito 8 cuadros de la boda 19-dic (+3, -5 y +1,5 grados): error mediano 0,4 grados, 1,2 en
    el 80 % y hasta 3,9 en un cuadro suelto: por eso la toma solo lleva «grados» si varios puntos coinciden."""
    import numpy as np
    gx = (g[:-2, 2:] + 2 * g[1:-1, 2:] + g[2:, 2:]) - (g[:-2, :-2] + 2 * g[1:-1, :-2] + g[2:, :-2])
    gy = (g[2:, :-2] + 2 * g[2:, 1:-1] + g[2:, 2:]) - (g[:-2, :-2] + 2 * g[:-2, 1:-1] + g[:-2, 2:])
    h, w = (gx.shape[0] // lado) * lado, (gx.shape[1] // lado) * lado
    if h < 8 * lado or w < 8 * lado:
        return None, 0.0

    def bloques(a):
        return a[:h, :w].reshape(h // lado, lado, w // lado, lado).sum(axis=(1, 3))
    jxx, jyy, jxy = bloques(gx * gx), bloques(gy * gy), bloques(gx * gy)
    fuerza = jxx + jyy
    coherencia = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / (fuerza + 1e-9)
    ok = (coherencia >= 0.6) & (fuerza >= np.percentile(fuerza, 40)) & (fuerza > 1e-3)
    ang = 0.5 * np.degrees(np.arctan2(2 * jxy, jxx - jyy))[ok]          # dirección del cambio de luz (-90, 90]
    fi = (ang + 45.0) % 90.0 - 45.0                                     # cuánto se aparta de derecho
    vertical = np.abs(ang) < 45.0
    izquierda = (np.nonzero(ok)[1] < ok.shape[1] // 2)

    def pico_de(f, minimo):
        f = f[np.abs(f) <= 12.0]
        if f.size < minimo:
            return None, 0.0
        hist, bordes = np.histogram(f, bins=96, range=(-12.0, 12.0))
        suave = np.convolve(hist, np.ones(5) / 5.0, mode="same")
        j = int(suave.argmax())
        a, z = max(0, j - 4), min(96, j + 5)
        centros = (bordes[:-1] + bordes[1:]) / 2.0
        return (float((hist[a:z] * centros[a:z]).sum() / max(float(hist[a:z].sum()), 1.0)),
                float(hist[a:z].sum()) / max(float(hist.sum()), 1.0))
    for familia in (vertical, ~vertical):
        pico, conf = pico_de(fi[familia], 60)
        if pico is None or conf < GRADOS_CONF or abs(pico) > 10.0:
            continue
        # con un gran angular mirando hacia abajo (o hacia arriba) las verticales se abren en abanico: la mitad
        # izquierda se inclina a un lado y la derecha al otro. Eso no es el horizonte torcido (VISTO en la 023 de la
        # boda 19-dic, lente de 14 mm fijo en la ceremonia: la armazón de la derecha daba 9 grados)
        pi, ci = pico_de(fi[familia & izquierda], 25)
        pd, cd = pico_de(fi[familia & ~izquierda], 25)
        if pi is not None and pd is not None and abs(pi - pd) > 3.0:
            return None, 0.0
        return round(pico, 2), round(conf, 2)
    return None, 0.0


def _esquinas(x, g2):
    """(23) Qué esquinas parecen tapadas (bits: 1 arriba-izquierda, 2 arriba-derecha, 4 abajo-izquierda, 8
    abajo-derecha): lisa (casi sin bordes frente al centro del cuadro), y oscura o del color de la piel, mientras la
    zona de al lado hacia el centro sí tiene imagen. Una sola medida no dice nada (un techo oscuro también es liso):
    vale cuando la MISMA esquina sale tapada en casi todos los puntos de la toma."""
    import numpy as np
    alto, ancho = g2.shape
    lap = np.zeros_like(g2)                          # del mismo tamaño que la imagen: las zonas se cortan igual
    lap[1:-1, 1:-1] = np.abs(g2[1:-1, 2:] + g2[1:-1, :-2] + g2[2:, 1:-1] + g2[:-2, 1:-1] - 4 * g2[1:-1, 1:-1])
    eh, ew = int(alto * 0.16), int(ancho * 0.12)
    centro_d = float(lap[alto // 4:3 * alto // 4, ancho // 4:3 * ancho // 4].mean())
    centro_l = float(g2[alto // 4:3 * alto // 4, ancho // 4:3 * ancho // 4].mean())
    if centro_d < 0.004 or centro_l < 0.06:          # cuadro sin imagen (a oscuras o todo liso): no se puede decir
        return 0
    color = x[::2, ::2]
    bits = 0
    for bit, (fy, fx) in ((1, (0, 0)), (2, (0, 1)), (4, (1, 0)), (8, (1, 1))):
        ys = slice(0, eh) if fy == 0 else slice(alto - eh, alto)
        xs = slice(0, ew) if fx == 0 else slice(ancho - ew, ancho)
        ys2 = slice(eh, 2 * eh) if fy == 0 else slice(alto - 2 * eh, alto - eh)      # la zona de al lado, hacia dentro
        xs2 = slice(ew, 2 * ew) if fx == 0 else slice(ancho - 2 * ew, ancho - ew)
        d, l = float(lap[ys, xs].mean()), float(g2[ys, xs].mean())
        d2, l2 = float(lap[ys2, xs2].mean()), float(g2[ys2, xs2].mean())
        r, v, a = (float(color[ys, xs][..., k].mean()) for k in range(3))
        lisa = d < 0.25 * centro_d
        oscura = l < 0.45 * centro_l
        piel = (r - a) > 0.10 and r > v > a and l < centro_l
        vecina_viva = d2 >= 3.0 * max(d, 1e-5) or l2 >= 1.6 * max(l, 0.01)
        if lisa and (oscura or piel) and vecina_viva:
            bits |= bit
    return bits


# ---- medidas de una ráfaga (cuadros seguidos, chicos, en gris)
def _fase(a, b):
    """Corrimiento (dx, dy) de b respecto de a por correlación de fase, con el pico afinado entre píxeles."""
    import numpy as np
    h, w = a.shape
    v = np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)
    fa, fb = np.fft.rfft2((a - a.mean()) * v), np.fft.rfft2((b - b.mean()) * v)
    r = fb * np.conj(fa)
    r /= np.abs(r) + 1e-9
    c = np.fft.irfft2(r, s=(h, w))
    py, px = np.unravel_index(int(c.argmax()), c.shape)

    def fino(c0, c1, c2):
        den = c1 - 2 * c0 + c2
        return 0.0 if abs(den) < 1e-9 else 0.5 * (c1 - c2) / den
    dx = px + fino(c[py, px], c[py, (px - 1) % w], c[py, (px + 1) % w])
    dy = py + fino(c[py, px], c[(py - 1) % h, px], c[(py + 1) % h, px])
    return (dx - w if dx > w / 2 else dx), (dy - h if dy > h / 2 else dy)


def _de_rafaga(q, fps):
    """(17 y 21) De n cuadros seguidos (n, alto, ancho) en 0-1: (parpadeo %, [bandas %, razón], acerca % por s)."""
    import numpy as np
    n, h, w = q.shape
    if n < 4:
        return None, None, None
    luz = q.mean(axis=(1, 2))
    media = max(float(luz.mean()), 0.02)
    # parpadeo: cuánto se aparta cada cuadro de la media de sus dos vecinos (una subida lenta de luz no cuenta)
    parp = float(np.median(np.abs(luz[1:-1] - (luz[:-2] + luz[2:]) / 2.0))) / media * 100.0
    # bandas (LED + barrido del sensor): la diferencia entre dos cuadros seguidos es la MISMA a todo lo ancho de cada
    # fila (o de cada columna, con el celular de pie). Coherencia = cuánto de esa diferencia lo explica su perfil por
    # filas (1 = bandas puras; el movimiento de la gente o un cambio de luz parejo dan casi 0). Solo con la cámara
    # quieta en la ráfaga: un paneo sobre columnas o bancas da la misma firma (VISTO en la 005 de la boda 19-dic).
    bandas = None
    try:
        dxq, dyq = _fase(q[0], q[-1])
        if math.hypot(dxq, dyq) < 1.0:
            d = np.diff(q, axis=0)
            d = d - d.mean(axis=(1, 2), keepdims=True)
            total = d.var(axis=(1, 2)) + 1e-12
            mejor = (0.0, 0.0)
            for eje in (2, 1):
                perfil = d.mean(axis=eje)
                coh = float(np.median(perfil.var(axis=1) / total))
                amp = float(np.median(perfil.std(axis=1))) / media * 100.0
                if coh > mejor[1]:
                    mejor = (amp, coh)
            bandas = [round(mejor[0], 2), round(mejor[1], 2)]
    except Exception:
        bandas = None
    # se acerca / se aleja: las dos mitades de la imagen se separan (o se juntan)
    acerca = None
    try:
        vals = []
        for i, j in ((0, n // 2), (n // 2, n - 1)):
            if j <= i:
                continue
            dxi, _ = _fase(q[i][:, :w // 2], q[j][:, :w // 2])
            dxd, _ = _fase(q[i][:, w // 2:], q[j][:, w // 2:])
            _, dya = _fase(q[i][:h // 2], q[j][:h // 2])
            _, dyb = _fase(q[i][h // 2:], q[j][h // 2:])
            crece = ((dxd - dxi) / (w / 2.0) + (dyb - dya) / (h / 2.0)) / 2.0
            vals.append(100.0 * crece / ((j - i) / max(fps, 1.0)))
        if vals:
            acerca = round(ACERCA_CORRIGE * float(sum(vals) / len(vals)), 1)
    except Exception:
        acerca = None
    return round(parp, 2), bandas, acerca


def _leer_punto(ruta, t, forma, con_fijo, con_rafaga):
    """Un punto de la toma con UN ffmpeg en el procesador (sin -hwaccel): el cuadro fijo (alto, ancho, 3 uint8) y la
    ráfaga (n, alto, ancho float 0-1) de RAFAGA cuadros seguidos chicos. Cualquiera puede venir None."""
    import subprocess
    import tempfile
    import numpy as np
    W, H = forma
    w2, h2 = (160, 90) if W >= H else (90, 160)
    grande = "scale=%d:%d:force_original_aspect_ratio=increase:flags=bilinear,crop=%d:%d" % (W, H, W, H)
    chico = "scale=%d:%d:flags=area,format=gray" % (w2, h2)
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-loglevel", "error", "-y", "-threads", "2", "-ss", "%.3f" % t,
           "-i", ruta, "-an", "-sn", "-dn"]
    tmp = None
    if con_fijo and con_rafaga:
        fd, tmp = tempfile.mkstemp(suffix=".raw")
        os.close(fd)
        cmd += ["-filter_complex", "[0:v:0]split=2[a][b];[a]%s[s];[b]%s[q]" % (grande, chico),
                "-map", "[s]", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
                "-map", "[q]", "-frames:v", str(RAFAGA), "-f", "rawvideo", tmp]
    elif con_fijo:
        cmd += ["-map", "0:v:0", "-frames:v", "1", "-vf", grande, "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    else:
        cmd += ["-map", "0:v:0", "-frames:v", str(RAFAGA), "-vf", chico, "-f", "rawvideo", "pipe:1"]
    fijo = rafaga = None
    try:
        b = subprocess.run(cmd, capture_output=True, timeout=60, creationflags=rutas.SIN_VENTANA).stdout
        if con_fijo:
            if len(b) == W * H * 3:
                fijo = np.frombuffer(b, np.uint8).reshape(H, W, 3)
            if tmp:
                with open(tmp, "rb") as f:
                    b = f.read()
        if con_rafaga and (tmp or not con_fijo):
            n = len(b) // (w2 * h2)
            if n >= 4:
                rafaga = np.frombuffer(b[:n * w2 * h2], np.uint8).reshape(n, h2, w2).astype(np.float32) / 255.0
    except Exception:
        pass
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass
    return fijo, rafaga


def _puntos(dur):
    """En qué segundos se abre la toma: 1 punto si dura menos de 2,5 s, 2 hasta 6 s, 3 hasta 12 s y uno más cada
    20 s, hasta PUNTOS_MAX; repartidos por igual, lejos del arranque y de la parada."""
    if dur < 2.5:
        k = 1
    elif dur < 6.0:
        k = 2
    else:
        k = min(PUNTOS_MAX, 3 + int(dur // 20.0))
    cola = RAFAGA / 24.0 + 0.2                       # que quepa la ráfaga antes del final
    return [round(_lim((i + 0.5) / k * dur, 0.0, max(0.0, dur - cola)), 2) for i in range(k)]


GRUPO_ARCHIVO = (2424, 2426)                         # se leen de la ficha del archivo (milisegundos)
GRUPO_FIJO = (2415, 2418, 2419, 2420, 2423)          # piden el cuadro fijo grande
GRUPO_RAFAGA = (2417, 2421)                          # piden la ráfaga de cuadros seguidos
TODOS = GRUPO_ARCHIVO + GRUPO_FIJO + GRUPO_RAFAGA


def _medir_toma(it, faltan, previa=None):
    """La medida de UNA toma para los números de `faltan` (se suma a `previa`, lo que ya tenía medido)."""
    import numpy as np
    ruta, dur = it["ruta"], _dur(it)
    m = dict(previa or {})
    m.update({"v": VERSION, "h": _huella(it), "dur": round(dur, 2)})
    hecho = set(m.get("hecho") or [])
    if any(n in faltan for n in GRUPO_ARCHIVO):
        b = _leer_moov(ruta)
        if b:
            if 2424 in faltan:
                try:
                    lente, f35 = _lente_del_archivo(b)
                    if lente:
                        m["lente"], m["f35"] = lente, f35
                except Exception:
                    pass
            if 2426 in faltan:
                try:
                    cong, saltos, sueltos = _congelados(b)
                    if cong is not None:
                        m["cong"] = [[round(a, 3), round(z, 3)] for a, z in cong]
                        m["saltos"] = [[round(a, 3), round(z, 3)] for a, z in saltos]
                        m["rep"] = int(sueltos)
                except Exception:
                    pass
        hecho.update(n for n in GRUPO_ARCHIVO if n in faltan)
    con_fijo = any(n in faltan for n in GRUPO_FIJO)
    con_rafaga = any(n in faltan for n in GRUPO_RAFAGA)
    if (con_fijo or con_rafaga) and dur > 0.3:
        horizontal = it.get("horizontal")
        if horizontal is None:
            horizontal = (_f(it.get("ancho_visto"), 16) or 16) >= (_f(it.get("alto_visto"), 9) or 9)
        forma = (1920, 1080) if horizontal else (1080, 1920)
        hdr = str(it.get("transferencia") or "").lower() in ("arib-std-b67", "smpte2084")
        girar = int(_f(it.get("girar"), 0) or 0) // 90 % 4       # la IA la vio de cabeza o acostada
        ts = _puntos(dur)
        m["t"] = ts
        listas = {k: [] for k in ("foco", "cara", "q_piel", "q_ropa", "ruido", "sombra", "grados", "esq",
                                  "parp", "bandas", "acerca")}
        leidos = 0
        for t in ts:
            fijo, raf = _leer_punto(ruta, t, forma, con_fijo, con_rafaga)
            razon = alto_cara = qp = qr = luz = som = gr = esq = None
            if fijo is not None:
                leidos += 1
                try:
                    if girar:
                        fijo = np.ascontiguousarray(np.rot90(fijo, girar))
                    x = fijo.astype(np.float32) / 255.0
                    g = x @ np.array((0.2126, 0.7152, 0.0722), dtype=np.float32)
                    a2, n2 = (g.shape[0] // 2) * 2, (g.shape[1] // 2) * 2
                    g2 = g[:a2, :n2].reshape(a2 // 2, 2, n2 // 2, 2).mean(axis=(1, 3))
                    if 2419 in faltan:
                        try:
                            import ruido_tomas
                            r = ruido_tomas.ruido_de_cuadro(x)
                            luz, som = round(float(r.get("luz") or 0.0), 5), round(float(r.get("sombra") or 0.0), 5)
                        except Exception:
                            pass
                    if 2415 in faltan or 2418 in faltan:
                        caras = _caras(fijo)
                        if caras is not None:
                            razon, alto_cara, qp, qr = _foco_y_quemado(x, g, caras)
                            if hdr:                  # HLG / PQ sin convertir: el «quemado» medido así no vale
                                qp = qr = None
                    if 2420 in faltan:
                        gr, _conf = _grados(g)
                    if 2423 in faltan:
                        esq = _esquinas(x, g2)
                except Exception:
                    pass
            parp = ban = ace = None
            if raf is not None:
                leidos += 1
                try:
                    if girar:
                        raf = np.ascontiguousarray(np.rot90(raf, girar, axes=(1, 2)))
                    parp, ban, ace = _de_rafaga(raf, _f(it.get("fps"), 30.0) or 30.0)
                except Exception:
                    pass
            for k, v in (("foco", razon), ("cara", alto_cara), ("q_piel", qp), ("q_ropa", qr), ("ruido", luz),
                         ("sombra", som), ("grados", gr), ("esq", esq), ("parp", parp), ("bandas", ban),
                         ("acerca", ace)):
                listas[k].append(v)
        if not leidos:
            return None                              # no se pudo abrir (disco desconectado...): no se guarda nada
        campos = {2415: ("foco", "cara"), 2418: ("q_piel", "q_ropa"), 2419: ("ruido", "sombra"), 2420: ("grados",),
                  2423: ("esq",), 2417: ("parp", "bandas"), 2421: ("acerca",)}
        for n, cs in campos.items():
            if n in faltan:
                for c in cs:
                    m[c] = listas[c]
                hecho.add(n)
    elif con_fijo or con_rafaga:
        hecho.update(n for n in GRUPO_FIJO + GRUPO_RAFAGA if n in faltan)       # demasiado corta: nada que abrir
    m["hecho"] = sorted(hecho)
    return m


def faltantes(items):
    """[(item, números que le faltan medir)] de las tomas de video, con los interruptores de ahora."""
    activos = [n for n in TODOS if _mejora(n)]
    out = []
    if not activos:
        return out
    datos = _leer()
    for it in items or []:
        if not _es_video(it):
            continue
        m = _medido(it, datos) or {}
        faltan = [n for n in activos if n not in (m.get("hecho") or [])]
        if faltan:
            out.append((it, faltan))
    return out


def medir(items, log=None, tope_s=120.0):
    """Mide con ffmpeg (procesador, sin tarjeta) lo que le falta a cada toma de video y lo guarda en
    DATOS/analisis/derivados_calidad.json por «nombre|tamaño». Lo ya medido no se repite; al llegar a tope_s deja de
    empezar tomas (lo que falte queda para la próxima llamada). No lanza nunca. Devuelve {"medidas": tomas medidas
    ahora, "ya": las que ya estaban, "faltan": las que quedaron sin medir, "s": segundos}."""
    t0 = time.perf_counter()
    res = {"medidas": 0, "ya": 0, "faltan": 0, "s": 0.0}
    try:
        videos = [it for it in items or [] if _es_video(it)]
        pend = faltantes(videos)
        res["ya"] = len(videos) - len(pend)
        if not pend:
            return res
        # primero las que sirven (las descartadas, al final): si el tope corta, que corte lo que menos importa
        pend.sort(key=lambda p: bool(p[0].get("descartar")))
        datos = _leer()
        from concurrent.futures import ThreadPoolExecutor
        nuevos, sin_guardar = {}, [0]
        cand = threading.Lock()

        def una(par):
            it, faltan = par
            if time.perf_counter() - t0 > tope_s:
                return False
            try:
                if not os.path.isfile(it["ruta"]):
                    return False
                m = _medir_toma(it, faltan, _medido(it, datos))
                k = _clave(it)
                if not m or not k:
                    return False
                with cand:
                    nuevos[k] = m
                    sin_guardar[0] += 1
                    if sin_guardar[0] >= 8:
                        _guardar(dict(nuevos))
                        sin_guardar[0] = 0
                return True
            except Exception as ex:
                if log:
                    try:
                        log("Calidad por tramos: no se pudo medir %s (%s)" % (it.get("nombre"), ex))
                    except Exception:
                        pass
                return False
        with ThreadPoolExecutor(max_workers=OBREROS, thread_name_prefix="calidad") as ex:
            hechas = list(ex.map(una, pend))
        _guardar(nuevos)
        res["medidas"] = sum(1 for h in hechas if h)
        res["faltan"] = len(pend) - res["medidas"]
        if log and res["medidas"]:
            try:
                log("Calidad por tramos: %d toma%s medida%s en %.0f s%s." % (
                    res["medidas"], "s" if res["medidas"] != 1 else "", "s" if res["medidas"] != 1 else "",
                    time.perf_counter() - t0, (" (quedan %d)" % res["faltan"]) if res["faltan"] else ""))
            except Exception:
                pass
    except Exception as ex:
        if log:
            try:
                log("Calidad por tramos: la medida falló (%s)." % ex)
            except Exception:
                pass
    res["s"] = round(time.perf_counter() - t0, 1)
    return res

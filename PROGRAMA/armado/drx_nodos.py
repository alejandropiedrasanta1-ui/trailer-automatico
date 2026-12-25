# -*- coding: utf-8 -*-
"""
drx_nodos.py - (1.9.39, 1-dic, la persona: «quiero que en color sea 2 nodos: un nodo del ruido y la nitidez y el otro de
color») El grado de cada toma de video en DOS nodos en serie: «1 RUIDO Y NITIDEZ» y «2 COLOR».

La API de DaVinci no agrega nodos (ni en la 21): el grado se pone con ApplyGradeFromDRX desde un .drx que YA trae los dos
nodos. recursos/ruido/dos_nodos.drx lo hizo la persona en DaVinci (nodo de UltraNR + «Agregar nodo en serie», exportado
como still). Por dentro el .drx es XML y su primer <Body> = 0x81 + zstd de un protobuf: campo 1 = el grafo; dentro, un
campo 7 por nodo (6 = etiqueta, 9 = lo que hace: la reduccion de ruido va en 9.1). Aqui se copia el campo 9 del nodo de
un ruido guardado de UN nodo (Ajustes > «Guardar el del clip actual», o el de fabrica) al nodo 1 de esa plantilla, o se
deja vacio (sin quitar ruido). Si algo falla, el que llama sigue con el .drx de un nodo como antes.
"""
import os
import re

import rutas

PLANTILLA = os.path.join(rutas.RECURSOS, "ruido", "dos_nodos.drx")
VACIO_9 = bytes.fromhex("12050304050612")        # campo 9 de un nodo sin nada: {2: 03 04 05 06 12}
CARPETA = os.path.join(rutas.DATOS, "ruido_davinci", "dos_nodos")
# (2-dic) los .drx hechos antes de esto copiaban mal el nodo 2 de la persona (sin su OFX): se rehacen
_HECHO_DESDE = 1796201960.0


# --- protobuf sin esquema: [(campo, tipo, valor)], valor = int, bytes o lista (mensaje) ----------------------------
def _varint(b, i):
    r = s = 0
    while True:
        x = b[i]
        i += 1
        r |= (x & 0x7F) << s
        s += 7
        if x < 0x80:
            return r, i


def _poner_varint(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n:
            out.append(x | 0x80)
        else:
            out.append(x)
            return bytes(out)


def _leer(b):
    out, i = [], 0
    while i < len(b):
        k, i = _varint(b, i)
        f, w = k >> 3, k & 7
        if w == 0:
            v, i = _varint(b, i)
        elif w == 1:
            v, i = b[i:i + 8], i + 8
        elif w == 5:
            v, i = b[i:i + 4], i + 4
        elif w == 2:
            n, i = _varint(b, i)
            v, i = b[i:i + n], i + n
        else:
            raise ValueError("protobuf: tipo %d" % w)
        out.append([f, w, v])
    return out


def _escribir(campos):
    out = bytearray()
    for f, w, v in campos:
        out += _poner_varint(f << 3 | w)
        if w == 0:
            out += _poner_varint(v)
        elif w == 2:
            out += _poner_varint(len(v)) + v
        else:
            out += v
    return bytes(out)


# --- el .drx --------------------------------------------------------------------------------------------------------
def _zstd():
    """(4-dic) zstd de Python 3.14 (compression.zstd); en un Python anterior, backports.zstd (la misma API). La Mac se
    compilaba con 3.13: sin zstd no se ponia NUNCA el grado de dos nodos (ruido + el nodo 2 de la persona)."""
    try:
        from compression import zstd
    except ImportError:
        from backports import zstd
    return zstd


def _cuerpo(texto):
    """(inicio, fin, bytes del protobuf) del primer <Body> (el grafo)."""
    zstd = _zstd()
    m = re.search(r"<Body>([0-9a-f]+)</Body>", texto)
    crudo = bytes.fromhex(m.group(1))
    if crudo[:1] != b"\x81":
        raise ValueError("Body sin 0x81")
    return m.start(1), m.end(1), zstd.decompress(crudo[1:])


def _nodos(grafo):
    """Los campos del grafo (el 1 de afuera) y los indices de sus nodos (campo 7)."""
    return grafo, [k for k, c in enumerate(grafo) if c[0] == 7 and c[1] == 2]


def _hace_nodo1(ruta_drx):
    """El campo 9 (lo que hace) del primer nodo de un .drx."""
    _, _, pb = _cuerpo(open(ruta_drx, encoding="utf-8").read())
    afuera = _leer(pb)
    grafo = _leer(next(v for f, w, v in afuera if f == 1 and w == 2))
    _, idx = _nodos(grafo)
    nodo = _leer(grafo[idx[0]][2])
    hace = next((v for f, w, v in nodo if f == 9 and w == 2), b"")
    if not hace:
        return b""
    # (la persona: «ahorita no uses LUT ni nada de color grading») solo la herramienta de REDUCCION DE RUIDO (bloque 1
    # con tipo 15): un ruido guardado desde una toma ya corregida traia tambien sus primarias y el LUT de ese nodo
    # (bloque tipo 1: MCP\XV_RUIDO_N3.dctl en el ruido_clip089). La lista del campo 2 queda igual
    campos = _leer(hace)
    solo = []
    for f, w, v in campos:
        if f == 1 and w == 2:
            try:
                tipo = next((x for g, t, x in _leer(v) if g == 1 and t == 0), None)
            except Exception:
                tipo = None
            if tipo != 15:
                continue
        solo.append([f, w, v])
    if not any(f == 1 for f, _, _ in solo):
        return b""
    return _escribir(solo)


def cuantos(ruta_drx):
    """Cuantos nodos trae un .drx (0 si no se puede leer)."""
    try:
        _, _, pb = _cuerpo(open(ruta_drx, encoding="utf-8").read())
        grafo = _leer(next(v for f, w, v in _leer(pb) if f == 1 and w == 2))
        return len(_nodos(grafo)[1])
    except Exception:
        return 0


def _hace_nodo(ruta_drx, k):
    """El campo 9 (TODO lo que hace) del nodo k (0 = el primero) de un .drx."""
    _, _, pb = _cuerpo(open(ruta_drx, encoding="utf-8").read())
    grafo = _leer(next(v for f, w, v in _leer(pb) if f == 1 and w == 2))
    _, idx = _nodos(grafo)
    return next((v for f, w, v in _leer(grafo[idx[k]][2]) if f == 9 and w == 2), b"")


def _poner_9(nodo_pb, hace):
    nodo = [c for c in _leer(nodo_pb) if c[0] != 9]
    # el 9 va donde estaba (antes del 10): el orden de los campos como lo escribe DaVinci
    pos = next((k for k, c in enumerate(nodo) if c[0] > 9), len(nodo))
    nodo.insert(pos, [9, 2, hace])
    return _escribir(nodo)


def hacer(salida, ruido_drx=None, color_drx=None):
    """Escribe en `salida` el .drx de dos nodos con la reduccion de ruido de `ruido_drx` (un nodo) en el nodo 1, o sin
    nada si es None; con `color_drx` (un grado de DOS nodos de la persona), su nodo 2 tal cual. Devuelve `salida` o
    None si no se pudo."""
    try:
        zstd = _zstd()
        # (2-dic, PROBADO en DaVinci: el nodo 2 de la persona con UltraSharpen (IA) llegaba VACÍO) un efecto OFX no va en
        # el campo 9 del nodo: con un nodo 2 de la persona, la base es SU .drx entero (su nodo 2 intacto, con todo lo
        # que trae) y solo el nodo 1 cambia al ruido de este armado
        texto = open(color_drx if color_drx else PLANTILLA, encoding="utf-8").read()
        a, z, pb = _cuerpo(texto)
        hace = _hace_nodo1(ruido_drx) if ruido_drx else VACIO_9
        if ruido_drx and not hace:
            return None
        afuera = _leer(pb)
        k1 = next(k for k, c in enumerate(afuera) if c[0] == 1 and c[1] == 2)
        grafo = _leer(afuera[k1][2])
        _, idx = _nodos(grafo)
        if len(idx) < 2:                          # (2-dic) su grado puede traer 3 nodos (ruido, nitidez, color)
            return None
        grafo[idx[0]][2] = _poner_9(grafo[idx[0]][2], hace)
        afuera[k1][2] = _escribir(grafo)
        nuevo = b"\x81" + zstd.compress(_escribir(afuera))
        os.makedirs(os.path.dirname(salida), exist_ok=True)
        tmp = salida + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(texto[:a] + nuevo.hex() + texto[z:])
        rutas.reemplazar(tmp, salida)
        return salida
    except Exception:
        return None


def _firma(ruta):
    st = os.stat(ruta)
    return "%s_%d_%d" % (re.sub(r"[^\w]+", "_", os.path.splitext(os.path.basename(ruta))[0]), st.st_size,
                         int(st.st_mtime))


def para(ruido_drx=None, color_drx=None):
    """El .drx de dos nodos para ese ruido guardado (o sin ruido) y, si se da, el nodo 2 de la persona; hecho una vez
    y guardado en DATOS. None si no se pudo (el que llama sigue con el de un nodo)."""
    if not os.path.isfile(PLANTILLA):
        return None
    try:
        nombre = ("ruido_" + _firma(ruido_drx) if ruido_drx else "sin_ruido") + \
                 ("_color_" + _firma(color_drx) if color_drx else "") + ".drx"
    except OSError:
        return None
    salida = os.path.join(CARPETA, nombre)
    if os.path.isfile(salida) and os.path.getmtime(salida) >= max(os.path.getmtime(PLANTILLA), _HECHO_DESDE):
        return salida
    return hacer(salida, ruido_drx, color_drx)

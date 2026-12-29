# -*- coding: utf-8 -*-
"""miradas_ia.py - Quién mira a quién en cada foto de una boda (29-dic, mejora 3242): «la novia y el novio se miran», «3 personas miran a la
novia». Solo en fotos y solo cuando la IA lo dice con seguridad; lo dudoso se calla.

Quién es cada cara lo dicen las huellas que el análisis ya tiene (caras.py), y a dónde mira, Gaze-LLE (motor_miradas.py, en el Python de
las IA). «Mira a la cámara» NO sale de aquí: para eso acierta más mirada.mira (MEDIDO en 48 fotos).

    mirar(items)     lo que falta, una vez por foto, detrás de fotos_ia.mirar (motor._describir_fotos)
    aplicar(items)   it["der"]["miradas"] = [[quién, a quién, cuántos], ...] (es un «hermano» de derivados.py)
    lineas(it)       el grupo «MIRADAS» de los metadatos

Queda en ANALISIS/miradas_fotos.json y viaja con el material (boveda.CACHES_MEDIDAS). Sin el modelo (DATOS/ia/modelos/gaze_lle), nada:
todo sigue igual."""
import json
import os
import subprocess
import threading
import time

import rutas
from fotos_ia import Libreta, _boda, _clave, _der

V = 1
MODELO = "gaze_lle"
ARCHIVOS = ("dinov2_vitl14_pretrain.pth", "gazelle_dinov2_vitl14_inout.pt")
CARAS_MAX = 6
CARA_CHICA = 0.12              # una cara de menos de esta parte de la más grande es del fondo
DENTRO = 0.85                  # lo que mira sale en la foto (0-1)
FUERZA = 0.55                  # lo claro que está el punto (0-1)
AIRE = 0.30                    # cuánto crece la caja de la cara mirada (en su tamaño)
A_LA_VEZ = 3                   # las caras, en el procesador
VRAM_GB = 3.0
GUARDAR_S = 20.0
LIBRETA = Libreta("miradas_fotos.json")
_mejora = rutas.mejora


def carpeta_modelo():
    import ia_propia
    d = os.path.join(ia_propia.CARPETA, "modelos", MODELO)
    return d if all(os.path.isfile(os.path.join(d, a)) for a in ARCHIVOS) else None


def _con_gente(it):
    """Fotos con dos caras o más y alguno de los novios reconocido: en las demás no hay nada que decir."""
    return it.get("tipo") == "foto" and not it.get("error") and bool(_der(it).get("pareja")) and int(_der(it).get("n_caras") or 0) >= 2


def faltan(items):
    ya = LIBRETA.leer()
    pares = ((_clave(i), i) for i in items if _con_gente(i))
    return [(k, i) for k, i in pares if k and (ya.get(k) or {}).get("v") != V]


def _los_dos(items):
    """{"novia": huella, "novio": huella} del evento, o {} si no se distinguen."""
    import caras
    import derivados_personas
    papel = {p.get("papel"): p.get("persona") for p in derivados_personas.evento(items).get("pareja") or []}
    if not {"novia", "novio"} <= set(papel):
        return {}
    cs = caras.centros(caras.leer())
    return {q: cs[papel[q]][0] for q in ("novia", "novio") if papel[q] in cs}


def _caras_de(it, dos):
    """[[x, y, ancho, alto, "novia" | "novio" | "otra"]] (0-1), las grandes primero."""
    import caras
    import numpy as np
    img = next(iter(caras._imagenes(it)))
    al, an = img.shape[:2]
    vistas = sorted(caras.detectar(img), key=lambda c: -c[2] * c[3])
    vistas = [c for c in vistas if c[2] * c[3] >= CARA_CHICA * vistas[0][2] * vistas[0][3]][:CARAS_MAX]
    out, parecido = [], {}
    for n, c in enumerate(vistas):
        out.append([float(c[0] / an), float(c[1] / al), float(c[2] / an), float(c[3] / al), "otra"])
        h = np.asarray(caras.huella(img, c[4]), np.float32)
        for q, v in dos.items():
            parecido[(q, n)] = float(h @ np.asarray(v, np.float32) / max(1e-6, float(np.linalg.norm(h))))
    for (q, n), s in sorted(parecido.items(), key=lambda x: -x[1]):      # cada novio, una sola cara: la más parecida
        if s >= caras.PROTA and out[n][4] == "otra" and all(c[4] != q for c in out):
            out[n][4] = q
    return out


def quien_a_quien(cs, puntos):
    """[[quién, a quién, cuántos]] de las caras de una foto y a dónde mira cada una. Solo lo seguro y solo a quién de los novios miran: de
    lado o de espaldas al novio no se le reconoce, y «la novia mira a otra persona» era él."""
    cuenta, faltan_novios = {}, {"novia", "novio"} - {c[4] for c in cs}
    for n, (c, p) in enumerate(zip(cs, puntos)):
        x, y, fuerza, dentro = p
        if dentro < DENTRO or fuerza < FUERZA:
            continue
        a, alto = [], c[3]
        for m, o in enumerate(cs):
            if m != n and o[0] - AIRE * o[2] <= x <= o[0] + (1 + AIRE) * o[2] and o[1] - AIRE * o[3] <= y <= o[1] + (1 + AIRE) * o[3]:
                a.append(o)
        # (si el punto cae en dos caras pegadas, o en su propia cara, no se sabe a quién mira)
        propia = c[0] <= x <= c[0] + c[2] and c[1] <= y <= c[1] + alto
        if len(a) == 1 and not propia and a[0][4] != "otra":
            cuenta[(c[4], a[0][4])] = cuenta.get((c[4], a[0][4]), 0) + 1
    # (una sola persona que nadie reconoce, y el otro novio sin aparecer: puede ser él)
    return [[q, a, k] for (q, a), k in sorted(cuenta.items()) if q != "otra" or k > 1 or not faltan_novios]


class _Motor:
    def __init__(self, carpeta):
        import ia_propia
        py = ia_propia.python_torch()
        if not py:
            raise RuntimeError("sin el motor de IA")
        entorno = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
        self.p = subprocess.Popen([py, "-B", rutas.codigo("motor_miradas.py"), carpeta], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, encoding="utf-8", env=entorno,
                                  cwd=carpeta, creationflags=rutas.SIN_VENTANA)
        if not (json.loads(self._leer(120.0) or "{}")).get("listo"):
            self.cerrar()
            raise RuntimeError("no arrancó")

    def _leer(self, limite):
        """Una línea de su salida; si tarda más de `limite` segundos o la persona empieza algo, se cierra."""
        out = []
        h = threading.Thread(target=lambda: out.append(self.p.stdout.readline()), daemon=True)
        h.start()
        t0 = time.time()
        while h.is_alive():
            h.join(0.2)
            if time.time() - t0 > limite:
                self.cerrar()
                raise RuntimeError("no contesta")
        return out[0] if out else ""

    def puntos(self, ruta, cajas):
        self.p.stdin.write(json.dumps({"f": ruta, "caras": cajas}) + "\n")
        self.p.stdin.flush()
        r = self._leer(60.0)
        if not r:
            raise RuntimeError("se cerró")
        return json.loads(r).get("m")

    def cerrar(self):
        try:
            self.p.stdin.close()
            self.p.wait(5)
        except Exception:
            try:
                self.p.kill()
            except Exception:
                pass


def mirar(items, log=print):
    """Mira las fotos que faltan y lo guarda. Devuelve cuántas miró. Si la persona empieza algo se corta y lo hecho queda."""
    if not _mejora(3242) or not items or not _boda() or not carpeta_modelo():
        return 0
    pend = faltan(items)
    if not pend:
        return 0
    import rendimiento
    libre = rendimiento.vram_libre_gb()
    if rendimiento.liviano() or (libre is not None and libre < VRAM_GB):
        return 0
    dos = _los_dos(items)
    if not dos:
        return 0
    from concurrent.futures import ThreadPoolExecutor
    t0 = guardado = time.time()
    nuevas, n, motor = {}, 0, _Motor(carpeta_modelo())
    ex = ThreadPoolExecutor(A_LA_VEZ)

    def suyas(par):
        try:
            return par[0], par[1], _caras_de(par[1], dos)
        except Exception:
            return par[0], par[1], []
    try:
        for lote in range(0, len(pend), 24):
            for k, it, cs in ex.map(suyas, pend[lote:lote + 24]):
                rutas.revisar_parada()
                pts = motor.puntos(it["ruta"], [c[:4] for c in cs]) if len(cs) >= 2 and any(c[4] != "otra" for c in cs) else None
                nuevas[k] = {"v": V, "m": quien_a_quien(cs, pts) if pts else []}
                n += 1
            if time.time() - guardado >= GUARDAR_S:
                guardado = time.time()
                LIBRETA.sumar(nuevas)
    finally:
        ex.shutdown(wait=True, cancel_futures=True)
        motor.cerrar()
        LIBRETA.sumar(nuevas)
        if log and n:
            log("Quién mira a quién: %d fotos en %.0f s; se dice en %d." % (n, time.time() - t0, sum(bool(d["m"]) for d in nuevas.values())))
    return n


def aplicar(items, log=None):
    datos, n = LIBRETA.leer() if _mejora(3242) else {}, 0
    if not datos:
        return {}
    for it in items:
        if _con_gente(it):
            m = (datos.get(_clave(it) or "") or {}).get("m")
            if m:
                it["der"]["miradas"] = m
                n += 1
    return {"miradas": n} if n else {}


def frase(it):
    """«la novia y el novio se miran; 3 personas miran a la novia», o ""."""
    m = _der(it).get("miradas") or [] if _mejora(3242) else []
    de = {(q, a): k for q, a, k in m}
    el, out = {"novia": "la novia", "novio": "el novio"}, []
    if ("novia", "novio") in de and ("novio", "novia") in de:
        out.append("la novia y el novio se miran")
        de.pop(("novia", "novio")), de.pop(("novio", "novia"))
    for (q, a), k in de.items():
        if q != "otra":
            out.append("%s mira a%s" % (el[q], "l novio" if a == "novio" else " la novia"))
        else:
            out.append("%s a%s" % ("una persona mira" if k == 1 else "%d personas miran" % k, "l novio" if a == "novio" else " la novia"))
    return "; ".join(out)


def lineas(it):
    t = frase(it or {})
    return [("MIRADAS", t)] if t else []

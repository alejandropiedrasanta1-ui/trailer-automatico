# -*- coding: utf-8 -*-
"""
voz_limpia.py - (22-dic, mejora 2575) Las voces elegidas, sacadas de la música y del murmullo con Mel-Band RoFormer
(motor_roformer.py) ANTES de ponerlas en DaVinci. El lugar no desaparece: queda RESTO_DB por debajo (una voz sola, en
un vacío, suena a estudio y no a fiesta).

MEDIDO en 16 trozos del XV del 19-dic (10 min): lo que hay entre palabra y palabra queda 10 dB más abajo (de 12,8 a
23,1 dB por debajo de la voz; con el DJ encima, de -1,2 a 15,3) y tarda unos 5 s por minuto de voz con 2,6 GB de
tarjeta. No se ha comparado con el aislamiento de DaVinci (build_trailers.pulir_voz), que es lo que suena hoy: por eso
nace APAGADA; los pares para oír están en datos/pruebas_voz.

    limpiar([(ruta, ini, fin), ...], log) -> {(ruta, ini, fin): (wav, segundo del original donde empieza el wav)}
Lo ya limpiado no se repite (DATOS/voz_limpia). Sin tarjeta NVIDIA, sin el modelo o sin sitio: {} y va la de DaVinci.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402

VERSION = 1
RESTO_DB = -18.0              # el lugar, tanto por debajo de como sonaba
AIRE_S = 2.0                  # de más a cada lado: los fundidos y el nivelador necesitan de dónde tomar
LIBRE_GB = 3.5                # memoria de video libre que hace falta (usa 2,6)
ARRANQUE_S = 60.0             # cargar torch y el modelo: 9 s aquí; más de esto, algo va mal
VECES = 1.0                   # y como mucho lo que dura la voz (tarda la doceava parte)
CARPETA = os.path.join(rutas.DATOS, "voz_limpia")


def modelo():
    r = os.path.join(rutas.DATOS, "ia", "modelos", "melbandroformer", "MelBandRoformer.ckpt")
    return r if os.path.isfile(r) else None


def disponible():
    """¿Está encendida, con el modelo bajado y un Python con torch?"""
    try:
        import ia_propia
        import mejoras
        return bool(mejoras.activa(2575) and modelo() and ia_propia.python_torch())
    except Exception:
        return False


def _wav(ruta, a, b):
    """Dónde queda el tramo limpio: por el archivo (nombre y tamaño, como el resto de lo analizado) y sus segundos."""
    clave = "%s|%d|%.2f|%.2f|%d|%.0f" % (os.path.basename(ruta), os.path.getsize(ruta), a, b, VERSION, RESTO_DB)
    return os.path.join(CARPETA, hashlib.md5(clave.encode("utf-8")).hexdigest() + ".wav")


def limpiar(pedidos, log=print):
    out, tramos = {}, []
    if not pedidos or not disponible():
        return out
    for ruta, ini, fin in dict.fromkeys(tuple(p) for p in pedidos):
        try:
            a, b = max(0.0, round(ini - AIRE_S, 2)), round(fin + AIRE_S, 2)
            sale = _wav(ruta, a, b)
        except OSError:
            continue
        out[(ruta, ini, fin)] = (sale, a)
        if not os.path.isfile(sale):
            tramos.append({"ruta": ruta, "ini": a, "fin": b, "sale": sale})
    if tramos:
        t0 = time.time()
        os.makedirs(CARPETA, exist_ok=True)
        hechos = _correr(tramos, log)
        if hechos:
            log("Voz limpia: %d de %d tramos en %.0f s (sin la música ni el murmullo de alrededor)." % (
                hechos, len(tramos), time.time() - t0))
    return {k: v for k, v in out.items() if os.path.isfile(v[0])}


def _correr(tramos, log):
    """Arranca el motor con el Python de la IA y espera a que limpie los tramos. Devuelve cuántos salieron."""
    import ia_propia
    tarea = os.path.join(CARPETA, "tarea_%d.json" % os.getpid())
    with open(tarea, "w", encoding="utf-8") as f:
        json.dump({"modelo": modelo(), "ffmpeg": shutil.which("ffmpeg") or "ffmpeg", "resto_db": RESTO_DB,
                   "libre_gb": LIBRE_GB, "tramos": tramos}, f)
    hechos, dijo, tope = 0, False, ARRANQUE_S + VECES * sum(t["fin"] - t["ini"] for t in tramos)
    try:
        p = subprocess.Popen([ia_propia.python_torch(), "-I", rutas.codigo("motor_roformer.py"), tarea],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                             encoding="utf-8", errors="replace", creationflags=rutas.SIN_VENTANA)
        try:
            __import__("apagar").anotar(p.pid, "voz limpia")
        except Exception:
            pass
        acabo = threading.Event()

        def vigia():
            t0 = time.time()
            while not acabo.wait(1.0):
                if rutas.PARAR.is_set() or time.time() - t0 > tope:
                    p.kill()
                    return
        threading.Thread(target=vigia, daemon=True).start()
        for linea in p.stdout:
            try:
                m = json.loads(linea)
            except ValueError:
                continue
            dijo = True
            if m.get("error"):
                log("  voz limpia: %s; esa voz la limpia DaVinci, como siempre." % m["error"])
            elif m.get("sale"):
                hechos += 1
        p.wait(30)
        acabo.set()
        if not dijo and not rutas.PARAR.is_set():
            log("  voz limpia: no arrancó; las voces las limpia DaVinci, como siempre.")
    except Exception as ex:
        log("Aviso: no se pudo limpiar la voz (%s): la limpia DaVinci, como siempre." % str(ex)[:120])
    finally:
        try:
            os.remove(tarea)
        except OSError:
            pass
    return hechos


if __name__ == "__main__":            # python voz_limpia.py <video> <ini> <fin>: deja el wav y dice dónde
    for (_r, _a, _b), (_w, _desde) in limpiar([(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]))]).items():
        print(_w, "desde el segundo", _desde)

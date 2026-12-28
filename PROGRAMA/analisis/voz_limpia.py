# -*- coding: utf-8 -*-
"""
voz_limpia.py - Las voces elegidas, sin la música ni el murmullo de alrededor, ANTES de ponerlas en la línea. El lugar no
desaparece: queda por debajo (una voz sola, en un vacío, suena a estudio y no a fiesta).

Dos IA, la que mejor limpia primero (25-dic, la persona: «agrega más IAs locales para obtener mejores resultados»):
  - Voice Isolator 1.5 (motor_isolator.py, mejora 3051; Inworld AI, Apache-2.0, 0,5 GB). MEDIDO con 10 voces de texto sabido
    puestas sobre el sonido REAL de la boda 62: con la música igual de fuerte la voz queda 12,9 dB por encima de lo demás
    (RoFormer 10,1; sin limpiar, -2,1), con la música más fuerte que ella 10,0 (4,7; -7,1) y entre la gente 12,8 (7,0; -2,1).
    Deja la voz en su lugar, con el eco del sitio. Unos 10 s por minuto de voz y 3,2 GB de tarjeta.
  - Mel-Band RoFormer (motor_roformer.py, mejora 2575, 22-dic): la de antes, si falta la primera.
Y RE-USE (motor_sineco.py, mejora 3057), detrás de la primera, solo para lo que se dijo en una nave que retumba: con menos eco.
Al final, sin IA, su timbre (voz_timbre.py, mejora 3140): con cuerpo, clara y sin altibajos, sobre lo que ya limpiaron ellas.

    limpiar([(ruta, ini, fin), ...], log, vivas) -> {(ruta, ini, fin): (wav, segundo del original donde empieza el wav)}
vivas (mejora 3052): {(ruta, ini, fin): [[a, b], ...]} los discursos que van EN VIVO, con su propio sonido: el lugar se baja
menos (RESTO_VIVO_DB) y en [a, b], donde la gente aplaude, grita o ríe (reacciones), casi nada: eso es parte del momento.
Lo ya limpiado no se repite (DATOS/voz_limpia y voz_limpia_vivo), tampoco si se pide un trozo de algo ya hecho. Con DaVinci
Studio y sin tarjeta NVIDIA, sin el modelo o sin sitio: {} y va la de DaVinci, como siempre (sin Studio, como se grabó).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402

VERSION = 2                   # 2: también a su volumen (voz_archivo.limpio)
RESTO_DB = -18.0              # el lugar, tanto por debajo de como sonaba (la voz que va sobre la canción del video)
RESTO_VIVO_DB = -14.0         # y en un discurso en vivo, que no lleva otra música debajo
REACCION_DB = -2.0            # donde aplauden, gritan o ríen
AIRE_S = 2.0                  # de más a cada lado: los fundidos y el nivelador necesitan de dónde tomar
ARRANQUE_S = 60.0             # cargar torch y el modelo: 9 s aquí; más de esto, algo va mal
VECES, VECES_ECO = 1.5, 4.0   # y como mucho lo que dura la voz y la mitad (tarda la sexta parte); quitando el eco, más (0,8 veces)
CARPETA = os.path.join(rutas.DATOS, "voz_limpia")
CARPETA_VIVO = os.path.join(rutas.DATOS, "voz_limpia_vivo")    # aparte: mezcla.es_voz_limpia les pone otro volumen
CARPETA_SUBIDA = os.path.join(rutas.DATOS, "voz_subida")       # (mejora 3074) las que solo se suben, sin limpiar (subir)
TIMBRE = 1                    # (mejora 3140) la versión de voz_timbre.py: si cambia, se rehace solo eso, no lo de la IA
BAJITA_LUFS, SUBIDA_LUFS, SUBE_MAX_DB = -26.0, -14.0, 36.0      # desde qué tan bajita, a cuánto se deja y lo más que se sube
# (la mejora que la enciende, su motor, su modelo en DATOS/ia/modelos, GB de video libres que pide)
MOTORES = (("isolator", 3051, "motor_isolator.py", ("voz_isolator_v15", "denoiser.safetensors"), 4.0),
           ("roformer", 2575, "motor_roformer.py", ("melbandroformer", "MelBandRoformer.ckpt"), 3.5))
ECO = ("voz_reuse", "model.safetensors")


def modelo(partes=MOTORES[0][3]):
    r = os.path.join(rutas.DATOS, "ia", "modelos", *partes)
    return r if os.path.isfile(r) else None


def motor():
    """(nombre, script, modelo, GB libres) de la primera IA encendida y bajada, o None."""
    try:
        import ia_propia
        import mejoras
        if not ia_propia.python_torch() or ia_propia.variante() not in ("win-cuda", "mac-arm64"):
            return None                          # en el procesador tardaría minutos por cada frase: la limpia DaVinci
        return next(((n, s, modelo(m), gb) for n, mejora, s, m, gb in MOTORES if mejoras.activa(mejora) and modelo(m)), None)
    except Exception:
        return None


def sin_davinci():
    """¿Se arma sin DaVinci Studio? (editores.propio) Entonces nadie más limpia la voz."""
    return os.environ.get("TRAILER_EDITOR", "").strip().lower() == "propio"


def sin_eco(cual="isolator"):
    """(mejora 3057) El modelo que quita el eco, si está encendida y bajado (va detrás de Voice Isolator), o None."""
    try:
        import mejoras
        return modelo(ECO) if cual == "isolator" and mejoras.activa(3057) else None
    except Exception:
        return None


def eco_en_todas():
    """(25-dic, mejora 3075; la persona: «todas las voces deben estar sin eco») ¿A todas, y no solo a lo dicho en una nave que retumba?"""
    try:
        import mejoras
        return mejoras.activa(3075)
    except Exception:
        return False


def pareja():
    """(26-dic, mejora 3110) ¿Se lleva a todos los que hablan en una toma a la misma altura? (voz_archivo.pareja)"""
    return rutas.mejora(3110)


def timbre():
    """(27-dic, mejora 3140) Lo que se le añade al nombre del wav si a la voz ya limpia se le arregla el timbre (voz_timbre.py), o ""."""
    return "" if not rutas.mejora(3140) else "+timbre%d%s" % (TIMBRE, "+clics" if rutas.mejora(3141) else "")


def disponible():
    """¿Está encendida, con el modelo bajado y un Python con torch?"""
    return motor() is not None


def _si_no():
    """Qué pasa con la voz que no se pudo limpiar."""
    return "suena como se grabó" if sin_davinci() else "la limpia DaVinci, como siempre"


def reacciones(item, ini, fin):
    """[[a, b]] del tramo donde la gente aplaude, grita o ríe de verdad (lo que el oído dio por seguro), con su aire."""
    out = []
    for que in ("aplausos", "vitores", "risas"):
        for s in ((item.get("oido") or {}).get("clap") or {}).get(que) or []:
            if len(s) > 3 and s[3] == "strong" and s[1] > ini and s[0] < fin:
                out.append([max(ini, float(s[0]) - 0.3), min(fin, float(s[1]) + 0.3)])
    juntas = []
    for a, b in sorted(out):
        if juntas and a <= juntas[-1][1] + 0.5:
            juntas[-1][1] = max(juntas[-1][1], b)
        else:
            juntas.append([a, b])
    return [[round(a, 2), round(b, 2)] for a, b in juntas]


def hablado(item, ini, fin, parte=0.35):
    """¿En ese tramo de la toma alguien habla de corrido? (un beso o una entrada también van en vivo: ésos, tal cual)"""
    dicho = sorted((max(ini, float(p["ini"])), min(fin, float(p["fin"]))) for q in ("pasajes", "cortos")
                   for p in item.get(q) or [] if float(p["ini"]) < fin and float(p["fin"]) > ini)
    suma, hasta = 0.0, ini
    for a, b in dicho:
        suma += max(0.0, b - max(a, hasta))
        hasta = max(hasta, b)
    return suma >= parte * max(0.1, fin - ini)


def _pie(pie, con):
    """El nombre de lo mismo con su timbre arreglado: sale del de lo que limpió la IA, que se queda como estaba."""
    return hashlib.md5((pie + con).encode("utf-8")).hexdigest()


def _wav(cual, ruta, a, b, viva, con=""):
    """Dónde queda el tramo limpio: por el archivo (nombre y tamaño, como el resto de lo analizado), la IA que lo limpia, lo
    que se deja del lugar y sus segundos. Si ya hay uno que lo contiene (otro video del mismo evento), ese. con: timbre()"""
    seca = "" if not sin_eco(cual) else "+seca" if eco_en_todas() else "+eco"
    clave = "%s|%d|%s|%d|%.0f|%s" % (os.path.basename(ruta), os.path.getsize(ruta), cual + seca + ("+pareja" if pareja() else "") + ("+pausas" if viva is not None and rutas.mejora(3180) else ""),
                                     VERSION, RESTO_DB if viva is None else RESTO_VIVO_DB,
                                     "" if viva is None else json.dumps([REACCION_DB, viva]))
    donde, pie = CARPETA if viva is None else CARPETA_VIVO, hashlib.md5(clave.encode("utf-8")).hexdigest()
    pie = _pie(pie, con) if con else pie
    try:
        for f in os.listdir(donde):
            m = re.fullmatch(pie + r"_(\d+)_(\d+)\.wav", f)
            if m and int(m[1]) <= round(a * 100) and int(m[2]) >= round(b * 100):
                return os.path.join(donde, f), int(m[1]) / 100.0
    except OSError:
        pass
    return os.path.join(donde, "%s_%d_%d.wav" % (pie, round(a * 100), round(b * 100))), a


HECHAS = os.path.join(CARPETA, "hechas.json")                  # (mejora 3113) las carpetas de material con sus voces ya limpias
TARDA = (0.32, 0.16)          # s por segundo de video: uno largo (MEDIDO: 285 s la primera vez en el de 15 min) y una plantilla con voces clave


def _hechas():
    try:
        with open(HECHAS, encoding="utf-8") as f:
            return set(json.load(f))
    except (OSError, ValueError, TypeError):
        return set()


def segundos(salen, est):
    """(26-dic, mejora 3113; MEDIDO: el de 15 min tardó 18 min y se calculaban 13) Lo que tardará limpiar las voces de esos videos {etiqueta: lo que
    dura}. 0 si ese material ya las tiene (se guardan) o si las limpia DaVinci."""
    est = est or {}
    carpetas = [os.path.normcase(os.path.normpath(c)) for c in est.get("carpetas") or []]
    if not rutas.mejora(3113) or not modelo() or not carpetas or _hechas() & set(carpetas):
        return 0.0
    try:
        import ia_propia
        if ia_propia.variante() not in ("win-cuda", "mac-arm64"):
            return 0.0
    except Exception:
        return 0.0
    voz, s = est.get("voz") or {}, 0.0
    for e, dura in (salen or {}).items():
        largo = re.fullmatch(r"(\d+)min|pel[ií]cula", str(e), re.I)
        if largo:
            s += TARDA[0] * dura if dura >= 480 and voz.get(str(e), True) is not False else 0.0
        elif str(e).upper().endswith(" HORIZONTAL") and dura >= 120:
            s += TARDA[1] * dura if voz.get("3min", True) is not False else 0.0
    return s


def limpiar(pedidos, log=print, vivas=None):
    out, tramos, m, con, sin_el = {}, [], motor() if pedidos else None, timbre(), {}
    if not m:
        return out
    for p in dict.fromkeys(tuple(p) for p in pedidos):
        ruta, ini, fin = p
        viva = (vivas or {}).get(p)
        try:
            a, b = max(0.0, round(ini - AIRE_S, 2)), round(fin + AIRE_S, 2)
            sale, desde = _wav(m[0], ruta, a, b, viva, con)
            if con and not os.path.isfile(sale):             # sin su timbre todavía: primero, lo que deja la IA
                sale, desde = _wav(m[0], ruta, a, b, viva)
                sin_el[p] = viva or []
        except OSError:
            continue
        out[p] = (sale, desde)
        if not os.path.isfile(sale):
            tramos.append({"ruta": ruta, "ini": a, "fin": b, "sale": sale,
                           "resto_db": RESTO_DB if viva is None else RESTO_VIVO_DB, "deja": viva or [],
                           "deja_db": REACCION_DB, "pareja": pareja(), "pausas": viva is not None and rutas.mejora(3180)})
    if tramos:
        t0 = time.time()
        for d in {os.path.dirname(t["sale"]) for t in tramos} | {CARPETA}:
            os.makedirs(d, exist_ok=True)
        hechos, secos = _correr(m, tramos, log)
        if hechos:
            log("Voz limpia: %d de %d tramos en %.0f s (sin la música ni el murmullo de alrededor%s)." % (
                hechos, len(tramos), time.time() - t0, "; %d con menos eco" % secos if secos else ""))
        try:                                                 # (mejora 3113) el próximo armado de este material ya no espera por ellas
            ya = _hechas() | {os.path.normcase(os.path.dirname(os.path.normpath(t["ruta"]))) for t in tramos if hechos}
            with open(HECHAS, "w", encoding="utf-8") as f:
                json.dump(sorted(ya)[-200:], f, ensure_ascii=False)
        except OSError:
            pass
    out = {k: v for k, v in out.items() if os.path.isfile(v[0])}
    return _con_timbre(out, sin_el, con, log) if con else out


def _con_timbre(out, sin_el, con, log):
    """(27-dic, mejora 3140) {voz: (wav, desde)} con el timbre arreglado en un wav aparte (voz_timbre.hacer; MEDIDO: 1 o 2 s por minuto de voz). Lo que
    limpió la IA no se toca: apagada, vuelve a sonar eso. sin_el: las que aún no lo tienen, con sus aplausos. La que falle va como estaba."""
    hechas, clics, t0 = {}, 0, time.time()
    for p in [p for p in out if p in sin_el]:
        base, desde = out[p]
        pie, a, b = os.path.basename(base)[:-4].split("_")
        sale = os.path.join(os.path.dirname(base), "%s_%s_%s.wav" % (_pie(pie, con), a, b))
        try:
            if sale not in hechas and not os.path.isfile(sale) and not rutas.PARAR.is_set():
                import voz_timbre
                que = voz_timbre.hacer(shutil.which("ffmpeg") or "ffmpeg", base, sale, [[x - desde, y - desde] for x, y in sin_el[p]],
                                       "+clics" in con)
                hechas[sale] = que
                clics += que.get("clics") or 0
        except Exception as ex:
            log("Aviso: a una voz no se le pudo arreglar el timbre (%s): va como la dejó la IA." % str(ex)[:120])
        if os.path.isfile(sale):
            out[p] = (sale, desde)
    if hechas:
        log("Voz limpia: el timbre de %d, en %.0f s (con cuerpo, clara y sin altibajos%s)." % (
            len(hechas), time.time() - t0, "; %d clics de la cámara de fotos menos" % clics if clics else ""))
    return out


def subir(pedidos, log=print):
    """(25-dic, mejora 3074; la persona: «en la Horizontal 2 los votos no se escuchan») {(ruta, ini, fin): (wav, segundo de la toma
    donde empieza)} de las voces que se grabaron tan bajito que DaVinci, que sube 12 dB por clip como mucho, no las lleva a su
    volumen: el mismo tramo, más fuerte y sin saturar. MEDIDO: los votos de una boda, a -36 LUFS (la pareja de espaldas a la
    cámara); con los 12 dB quedaban debajo de la canción ya bajada. Es para lo que no limpió la IA; lo aísla DaVinci, como siempre."""
    import mezcla
    out = {}
    for ruta, ini, fin in dict.fromkeys(tuple(p) for p in pedidos):
        try:
            med = mezcla.medir_lufs(ruta, ini, fin - ini)
            if med is None or med >= BAJITA_LUFS:
                continue
            a, b = max(0.0, round(ini - AIRE_S, 2)), round(fin + AIRE_S, 2)
            sube = round(min(SUBE_MAX_DB, SUBIDA_LUFS - med), 1)
            clave = "%s|%d|%.1f|%.2f|%.2f" % (os.path.basename(ruta), os.path.getsize(ruta), sube, a, b)
            sale = os.path.join(CARPETA_SUBIDA, hashlib.md5(clave.encode("utf-8")).hexdigest() + ".wav")
            if not os.path.isfile(sale):
                os.makedirs(CARPETA_SUBIDA, exist_ok=True)
                medio = sale[:-4] + ".parte.wav"
                r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.3f" % a, "-t", "%.3f" % (b - a),
                                    "-i", ruta, "-vn", "-ac", "2", "-ar", "48000", "-af",
                                    "highpass=f=70,volume=%.1fdB,alimiter=limit=0.89:attack=4:release=80:level=false" % sube,
                                    "-c:a", "pcm_s24le", medio], capture_output=True, timeout=120,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if r.returncode != 0 or not os.path.isfile(medio):
                    log("Aviso: una voz grabada muy bajito no se pudo subir (%s)." % r.stderr.decode("utf-8", "replace").strip()[:120])
                    continue
                os.replace(medio, sale)
            out[(ruta, ini, fin)] = (sale, a)
            log("Voz grabada muy bajito (%.0f LUFS): %.0f dB más fuerte antes de ponerla." % (med, sube))
        except (OSError, subprocess.SubprocessError) as ex:
            log("Aviso: una voz grabada muy bajito no se pudo subir (%s)." % str(ex)[:120])
    return out


def _correr(m, tramos, log):
    """Arranca el motor con el Python de la IA y espera a que limpie los tramos. (cuántos salieron, a cuántos quitó el eco)"""
    import ia_propia
    nombre, script, pesos, libre = m
    eco = sin_eco(nombre)
    tarea = os.path.join(CARPETA, "tarea_%d.json" % os.getpid())
    with open(tarea, "w", encoding="utf-8") as f:
        json.dump({"modelo": pesos, "ffmpeg": shutil.which("ffmpeg") or "ffmpeg", "resto_db": RESTO_DB,
                   "libre_gb": libre, "sin_eco": eco, "eco_todas": bool(eco) and eco_en_todas(), "tramos": tramos}, f)
    hechos, secos, dijo = 0, 0, False
    tope = ARRANQUE_S + (VECES_ECO if eco else VECES) * sum(t["fin"] - t["ini"] for t in tramos)
    try:
        p = subprocess.Popen([ia_propia.python_torch(), "-I", rutas.codigo(script), tarea],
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
                j = json.loads(linea)
            except ValueError:
                continue
            dijo = True
            if j.get("error"):
                log("  voz limpia: %s; %s." % (j["error"], _si_no()))
            elif j.get("sale"):
                hechos += 1
                secos += bool(j.get("eco"))
        p.wait(30)
        acabo.set()
        if not dijo and not rutas.PARAR.is_set():
            log("  voz limpia: no arrancó; %s." % _si_no())
    except Exception as ex:
        log("Aviso: no se pudo limpiar la voz (%s): %s." % (str(ex)[:120], _si_no()))
    finally:
        try:
            os.remove(tarea)
        except OSError:
            pass
    return hechos, secos


if __name__ == "__main__":            # python voz_limpia.py <video> <ini> <fin>: deja el wav y dice dónde
    for (_r, _a, _b), (_w, _desde) in limpiar([(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]))]).items():
        print(_w, "desde el segundo", _desde)

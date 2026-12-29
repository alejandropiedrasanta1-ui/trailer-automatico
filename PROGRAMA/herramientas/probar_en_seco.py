# -*- coding: utf-8 -*-
"""
probar_en_seco.py - (8-dic, mejora 97, la persona: «aplica el 97») TODAS las plantillas en seco antes de compilar: sin
DaVinci, sin tarjeta y sin gastar, con el evento ya analizado que haya en DATOS.

  python PROGRAMA/herramientas/probar_en_seco.py            todo (lo llama compilar/windows/construir.ps1)
  python PROGRAMA/herramientas/probar_en_seco.py largas     solo los videos del programa (1, 3, 15 y 30 min y el vertical)
  python PROGRAMA/herramientas/probar_en_seco.py plantillas [NOMBRE ...]   solo las plantillas preparadas (o esas)
  python PROGRAMA/herramientas/probar_en_seco.py automaticas   solo herramientas/probar_automaticas.py plan
  python PROGRAMA/herramientas/probar_en_seco.py dron          solo el VIDEO DRON (video_dron.py: momentos, cortes, zoom)
  --completo (al final): también «calcar la referencia» (enciende el motor CLIP y usa la tarjeta: 8-9 min en vez de 2)

Qué mira:
  · Los videos del programa (Horizontal automático): el plan de 1 min, 1 min vertical, 3, 15 y 30 min se hace entero
    (armado/nota_plan.py) y ERROR si el plan revienta, sale vacío, corta dos veces seguidas a la misma toma o su nota
    baja de NOTA_MINIMA.
  · Cada plantilla preparada (verticales, AUTOMATICO 1-3, BODA 1-14, las de la persona...): se eligen sus tomas como
    en el armado (armar_ref.elegir_tomas) y ERROR si revienta, no llena ningún hueco, mete una toma descartada, el
    video de una plantilla, una horizontal / dron / foto en una vertical, o pide un tramo que se sale de la toma.
  · Las automáticas: su canción, sus cortes al golpe y sus captions (probar_automaticas.py plan).
  · El VIDEO DRON (si hay tomas de dron): 15-30 s, cada momento en lo que se ve bien de su toma, sin pisarse ni volver
    atrás, ninguno igual al de antes, cortes en golpes de la música y zoom en cada plano (dron()).

Con qué evento: el que haya en DATOS y, si no hay (lo normal desde el código), una COPIA del último del programa instalado.
TRAILER_SECO_DE=<carpeta de datos> lo hace con una copia de ESA (una zona de pruebas): solo se lee, nunca se escribe en ella.

Sale con 1 si hay ERRORES (los AVISOS no cuentan). Sin material analizado, o con sus videos desconectados, no hay con qué
probar: lo dice y sale con 0. TRAILER_COMPILAR_IGUAL=1: dice los errores pero sale con 0 (compilar igual, a sabiendas).
"""
import copy
import io
import json
import os
os.environ.setdefault("TRAILER_NO_ESCRIBIR_MATERIAL", "1")   # (15-dic) en seco no se escribe NADA en las carpetas del material
import subprocess
import sys
import time

if "--completo" not in sys.argv:      # (23-dic) «sin tarjeta» de verdad: las caras y las huellas se iban a ella si estaba libre
    for _k, _v in (("CUDA_VISIBLE_DEVICES", "-1"), ("TRAILER_DML", "0"), ("TRAILER_ACEL_CUDA", "0")):
        os.environ.setdefault(_k, _v)
# (25-dic, MEDIDO: el de 3 min con el evento del programa instalado, 352 s de procesador con los 24 hilos de numpy y 42 con uno; el plan, el
# mismo) numpy con un solo hilo: los suyos giran en vacío mientras se esperan y, con el equipo cargado, se lo comían entero
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
sys.path.insert(0, os.path.join(PROG, "nucleo"))

NOTA_MINIMA = 60                 # la nota del plan (0-100) por debajo de la cual el plan está roto, no «mejorable»
LARGAS = (("1min", False), ("1min", True), ("3min", False), ("15min", False), ("30min", False), ("45min", False))
A_LA_VEZ = 4                     # plantillas a la vez (procesos): 6-17 s cada una, de a una son 3-4 min
SE_SALE_S = 0.5                  # un tramo puede pasar el final de la toma hasta esto (redondeos del corte)


def _entorno():
    e = dict(os.environ)
    e["TRAILER_LIBERAR"] = "0"                   # una prueba nunca cierra programas de la persona
    e["PYTHONIOENCODING"] = "utf-8"
    return e


def _correr(args, plazo=600):
    try:
        r = subprocess.run([sys.executable] + args, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=_entorno(), timeout=plazo)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 99, "tardó más de %d s" % plazo


def analisis_guardado():
    """({items, fecha}, tipo de evento) del evento que está en DATOS, o (None, None) si no hay nada analizado."""
    import rutas  # noqa: F401  (pone el código en sys.path)
    import analizar_material as am
    import motor
    try:
        with open(am._cache_ruta(), encoding="utf-8") as f:
            j = json.load(f)
    except (OSError, ValueError):
        return None, None
    if not [x for x in (j.get("items") or []) if x.get("tipo") == "video" and not x.get("descartar")]:
        return None, None
    return {"items": j.get("items") or [], "fecha": j.get("fecha")}, motor.leer_estado().get("tipo_evento", "xv")


def _faltan_sus_videos(analisis):
    """(23-dic, VISTO: la persona pasó los videos del último evento a otro disco; «el plan no salió» en los siete videos,
    las 22 plantillas «reventaban» y el compilado paraba por eso) ¿Los videos ya no están donde dice el análisis?"""
    v = [x.get("ruta") or "" for x in analisis["items"] if x.get("tipo") == "video" and not x.get("descartar")]
    return sum(os.path.isfile(r) for r in v) < 0.5 * len(v)


def _seguir_sus_videos():
    """En una COPIA de los datos: la carpeta que la persona movió se busca como lo hace el programa al abrir
    (motor.seguir_mudadas, mejora 2630) y el análisis pasa a su sitio de hoy (lo analizado no se vuelve a analizar)."""
    import rutas
    import analizar_material as am
    import motor
    if motor.seguir_mudadas(print):
        am.analizar(rutas.BASE, log=lambda *_a, **_k: None)
    return analisis_guardado()


def _datos_instalado():
    """(21-dic; pendiente del 20-dic: «el candado de pruebas en seco de construir.ps1 no prueba nada») La carpeta de
    datos del programa INSTALADO si tiene un evento analizado: desde el código (al compilar) DATOS es PROGRAMA/datos,
    casi siempre sin evento, y la prueba decía «no hay con qué probar» y seguía compilando. None si no hay."""
    if sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support/TrailerAutomatico")
    else:
        base = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "TrailerAutomatico")
    try:
        with open(os.path.join(base, "analisis", "material.json"), encoding="utf-8") as f:
            items = json.load(f).get("items") or []
    except (OSError, ValueError):
        return None
    return base if any(x.get("tipo") == "video" and not x.get("descartar") for x in items) else None


def _copiar(a, b):
    """Copia un archivo aunque otro proceso lo esté guardando en ese momento (insiste 3 s); un temporal que ya se fue no
    cuenta."""
    import shutil
    for k in range(10):
        try:
            return shutil.copy2(a, b)
        except FileNotFoundError:
            return b
        except PermissionError:
            if k == 9:
                raise
            time.sleep(0.3)


def _con_copia(base, elegida=False):
    """Las mismas pruebas con una COPIA de su análisis (y sus plantillas) en una carpeta aparte: la prueba nunca
    escribe en los datos de la persona (ni en su material: TRAILER_NO_ESCRIBIR_MATERIAL). Devuelve lo que devuelva."""
    import shutil
    import tempfile
    zona = tempfile.mkdtemp(prefix="seco_")
    try:
        shutil.copytree(os.path.join(base, "analisis"), os.path.join(zona, "analisis"), copy_function=_copiar,
                        ignore=shutil.ignore_patterns("cuadros", "planes_anteriores", "*.tmp"))
        # (22-dic, VISTO con el XV del 19-dic, que no trae fotos: sin sus CAPTURAS —las fotos sacadas del video— decía
        # «el plan no salió» en los siete videos y no dejaba compilar)
        for sub in ("plantillas_ref", "plantillas_ref_huellas", "musica", "musica_automaticas", "video_dron",
                    os.path.join("trabajo", "CAPTURAS")):
            if os.path.isdir(os.path.join(base, sub)):
                shutil.copytree(os.path.join(base, sub), os.path.join(zona, sub), copy_function=_copiar)
        caras = os.path.join("ia_local", "modelos", "w600k_r50.onnx")      # sin él vuelve a mirar todas las caras
        if os.path.isfile(os.path.join(base, caras)):
            os.makedirs(os.path.dirname(os.path.join(zona, caras)), exist_ok=True)
            try:
                os.link(os.path.join(base, caras), os.path.join(zona, caras))
            except OSError:
                shutil.copyfile(os.path.join(base, caras), os.path.join(zona, caras))
        print("Pruebas en seco: con una COPIA de los datos de %s (TRAILER_SECO_DE; solo se leen)." % base if elegida else
              "Pruebas en seco: el código no tiene evento analizado; se prueba con una COPIA del del programa "
              "instalado (%s)." % base, flush=True)
        e = dict(os.environ, TRAILER_DATOS=zona, TRAILER_NO_ESCRIBIR_MATERIAL="1", TRAILER_LIBERAR="0",
                 TRAILER_SECO_COPIA="1", PYTHONIOENCODING="utf-8")
        return subprocess.run([sys.executable, os.path.abspath(__file__)] + sys.argv[1:], env=e).returncode
    except Exception as ex:
        print("Pruebas en seco: AVISO: no se pudo copiar el evento de %s (%s): se compila SIN probar las "
              "plantillas." % (base, ex))
        return 1 if elegida else 0               # la que se pidió por su nombre tiene que probarse
    finally:
        shutil.rmtree(zona, ignore_errors=True)


class _DeSerie:
    """(25-dic; VISTO en la boda 62: la película daba 105 planos detrás de los otros seis videos y 106 sola) Cada plan deja algo en
    los datos —la memoria del juez, la música medida, el material puesto al día— y el siguiente salía con ello: la nota de un
    video dependía de lo que se hubiera probado antes. Guarda cómo estaban y los deja así antes de cada video. Solo en la COPIA
    (_con_copia); si se prueba sobre los datos de verdad, no toca nada."""

    def __init__(self):
        import rutas
        import tempfile
        self.de, self.a, self.eran = rutas.ANALISIS, None, {}
        if os.environ.get("TRAILER_SECO_COPIA") == "1" and os.path.isdir(self.de):
            self.a = tempfile.mkdtemp(prefix="seco_serie_")
            for f in self._sueltos():
                _copiar(os.path.join(self.de, f), os.path.join(self.a, f))
                self.eran[f] = self._marca(f)

    def _sueltos(self):
        return [f for f in os.listdir(self.de) if os.path.isfile(os.path.join(self.de, f))]

    def _marca(self, f):
        x = os.stat(os.path.join(self.de, f))
        return x.st_mtime_ns, x.st_size

    def como_estaban(self):
        if self.a is None:
            return
        for f in self._sueltos():
            if f not in self.eran:
                os.remove(os.path.join(self.de, f))
        for f, m in self.eran.items():
            if not os.path.isfile(os.path.join(self.de, f)) or self._marca(f) != m:
                _copiar(os.path.join(self.a, f), os.path.join(self.de, f))
                self.eran[f] = self._marca(f)

    def fuera(self):
        import shutil
        if self.a is not None:
            shutil.rmtree(self.a, ignore_errors=True)


# ------------------------------------------------------------------------------------------ los videos del programa
def largas(tipo):
    de_serie = _DeSerie()
    try:
        return _largas(tipo, de_serie)
    finally:
        de_serie.fuera()


def _largas(tipo, de_serie):
    errores, avisos, lineas = [], [], []
    try:                                         # (15-dic, mejora 2001) y la película (Horizontal 5)
        import mejoras
        extra = ((("pelicula", False),) if mejoras.activa(2001) else ())
    except Exception:
        extra = ()
    for medida, vertical in LARGAS + extra:
        nombre = medida + (" vertical" if vertical else "")
        de_serie.como_estaban()
        t0 = time.time()
        args = [os.path.join(PROG, "armado", "nota_plan.py"), "nota", medida, "--tipo", tipo, "--tope", "seguidas=0"]
        cod, salida = _correr(args + (["--vertical"] if vertical else []))
        nota = planos = None
        for ln in salida.splitlines():
            if ln.startswith("NOTA "):
                try:
                    nota = int(ln.split()[1].split("/")[0])
                except ValueError:
                    pass
            elif ln.startswith('{"planos"'):
                try:
                    planos = json.loads(ln).get("planos")
                except ValueError:
                    pass
        # (18-dic, mejora 2373; REGLA de la persona: coreografías, votos, prédicas y discursos siempre completos)
        for ln in salida.splitlines():
            if "entra CORTADO" in ln:
                errores.append("%s: %s" % (nombre, ln.strip()[:200]))
        if nota is None or not planos:
            errores.append("%s: el plan no salió (%s)" % (nombre, (salida.strip().splitlines() or ["sin salida"])[-1][:160]))
        elif cod != 0:
            falla = next((ln for ln in salida.splitlines() if ln.startswith("FALLA")), "sale con %d" % cod)
            errores.append("%s: %s" % (nombre, falla[:160]))
        else:
            # (21-dic) el porqué de una nota baja: los consejos de nota_plan («- …» tras la línea NOTA), no solo el número
            porque = [ln.strip()[2:] for ln in salida.splitlines() if ln.startswith(" - ")]
            porque = (" (" + "; ".join(x[:160] for x in porque[:3]) + ")") if porque else ""
            if nota < NOTA_MINIMA:
                errores.append("%s: nota %d de 100 (mínimo %d)%s" % (nombre, nota, NOTA_MINIMA, porque))
            elif nota < 85:
                avisos.append("%s: nota %d de 100%s" % (nombre, nota, porque))
        lineas.append("  %-14s %s planos · nota %s · %.0f s" % (nombre, planos or "—", nota if nota is not None else "—",
                                                               time.time() - t0))
    return errores, avisos, lineas


# -------------------------------------------------------------------------------------------- una plantilla preparada
def una_plantilla(nombre):
    """(nombre, errores, avisos, línea). En su proceso: armar_ref guarda cosas entre plantillas (la variedad)."""
    sys.stdout = io.TextIOWrapper(open(os.devnull, "wb"), encoding="utf-8", errors="replace")   # los avisos del plan
    os.environ["TRAILER_LIBERAR"] = "0"
    if os.environ.get("TRAILER_SECO_COMPLETO") != "1":
        os.environ["TRAILER_SIN_CALCAR"] = "1"       # sin el motor CLIP ni la tarjeta: lo demás del plan, igual
    errores, avisos = [], []
    t0 = time.time()
    try:
        import rutas
        import armar_ref
        import plantilla_ref
        analisis, tipo = analisis_guardado()
        info = next((p for p in plantilla_ref.lista(todas=True) if p.get("nombre") == nombre), None)
        if info is None:
            return nombre, ["no está"], [], ""
        if not plantilla_ref.esta_al_dia(info):
            return nombre, [], ["sin preparar con esta versión: la prepara el armado (no se prueba)"], ""
        if not info.get("planos"):
            return nombre, [], [], "  %-22s del programa (se prueba con los videos largos)" % nombre
        info = copy.deepcopy(info)
        callado = (lambda *a, **k: None)
        try:                                         # como el armado: la música que falta y los cortes al golpe
            falta = armar_ref._musica_que_falta(info, tipo, callado)
            if falta and not falta.get("completa"):
                info = armar_ref._cortes_al_golpe(info, falta, float(info.get("fps") or 30.0), callado)
        except Exception as ex:
            avisos.append("la música no se pudo medir (%s)" % str(ex)[:80])
        huecos = len(info.get("planos") or [])
        elegidas, _final = armar_ref.elegir_tomas(analisis, info, tipo, callado)
        if not elegidas:
            errores.append("no llenó ningún hueco (%d planos)" % huecos)
        elif len(elegidas) < len(info.get("planos") or []):
            avisos.append("llenó %d de %d huecos" % (len(elegidas), len(info.get("planos") or [])))
        usos, vertical = {}, bool(info.get("vertical"))
        for k, e in enumerate(elegidas):
            it, ini, dur = (e[0] or {}), float(e[1] or 0.0), float(e[2] or 0.0)
            ruta = it.get("ruta") or ""
            corto = os.path.basename(ruta)[:40]
            usos[ruta] = usos.get(ruta, 0) + 1
            if it.get("descartar"):
                errores.append("plano %d: toma descartada (%s)" % (k + 1, corto))
            if rutas.es_video_de_plantilla(ruta):
                errores.append("plano %d: el video de una plantilla como toma (%s)" % (k + 1, corto))
            if vertical and not armar_ref.solo_vertical(it) and not (     # (mejora 2365) las fotos de su intro, sí
                    (info.get("planos") or [{}] * (k + 1))[k].get("foto_intro") and it.get("tipo") == "foto"):
                errores.append("plano %d: plantilla vertical con una toma que no es vertical (%s)" % (k + 1, corto))
            largo = float(it.get("dur") or 0.0)
            if it.get("tipo") == "video" and largo and (ini < -0.01 or ini > largo):
                errores.append("plano %d: empieza en %.1f s de una toma de %.1f s (%s)" % (k + 1, ini, largo, corto))
            elif it.get("tipo") == "video" and largo and ini + dur > largo + SE_SALE_S:
                avisos.append("plano %d: pide %.1f-%.1f s de una toma de %.1f s (%s)" % (k + 1, ini, ini + dur, largo, corto))
            if dur <= 0:
                errores.append("plano %d: sin duración (%s)" % (k + 1, corto))
        reales = armar_ref.usos_reales(elegidas, getattr(armar_ref.elegir_tomas, "fotos", None) or ())  # (14-dic) A-apoyo-A = un sitio; los huecos de fotos no cuentan
        mas = max(reales.values()) if reales else 0
        if mas > armar_ref.USOS_TOMA:
            avisos.append("una toma sale en %d sitios" % mas)
        linea = "  %-22s %2d planos · %2d tomas distintas%s · %.0f s" % (
            nombre, len(elegidas), len(usos), " · vertical" if vertical else "", time.time() - t0)
        return nombre, errores, avisos, linea
    except Exception as ex:
        if "no hay tomas verticales" in str(ex):
            # (12-dic) el evento no trae ningún video vertical: no es un fallo del programa (al armar se salta con su
            # porqué: motor.armar_plantillas_ref), pero tampoco hay con qué probarla
            return nombre, [], avisos + ["el evento no tiene videos verticales: no se puede probar (al armar se salta)"], ""
        import traceback
        donde = traceback.extract_tb(ex.__traceback__)[-1]
        return nombre, ["revienta: %s: %s (%s:%d)" % (type(ex).__name__, str(ex)[:120], os.path.basename(donde.filename),
                                                      donde.lineno)], avisos, ""


def plantillas(solo=()):
    import rutas  # noqa: F401
    import plantilla_ref
    from concurrent.futures import ProcessPoolExecutor
    nombres = [p["nombre"] for p in plantilla_ref.lista(todas=True) if not solo or p["nombre"] in solo]
    errores, avisos, lineas = [], [], []
    with ProcessPoolExecutor(max(1, min(A_LA_VEZ, len(nombres) or 1, (os.cpu_count() or 4) // 2))) as ex:
        for nombre, e, a, linea in ex.map(una_plantilla, nombres):
            errores += ["%s: %s" % (nombre, x) for x in e]
            avisos += ["%s: %s" % (nombre, x) for x in a]
            if linea:
                lineas.append(linea)
    return errores, avisos, lineas


# ----------------------------------------------------------------------------------------------- el VIDEO DRON
def dron(analisis, tipo):
    """(17-dic, mejora 2350, la persona: «verifica que no haya errores») El VIDEO DRON en seco: sus momentos, la música
    (en una carpeta aparte, no en DATOS), los cortes y el zoom de cada plano. ERROR si revienta, dura fuera de 15-30 s,
    un tramo se sale de lo que se ve bien de su toma, dos de la misma toma se pisan o vuelven atrás, dos seguidos se ven
    iguales o un plano queda sin zoom. Sin tomas de dron, no sale (bien)."""
    import atexit
    import shutil
    import tempfile
    errores, avisos = [], []
    t0 = time.time()
    try:
        import rutas  # noqa: F401
        import video_dron
        import armar_ref
        tomas = [v for v in video_dron.tomas(analisis["items"]) if os.path.isfile(v.get("ruta") or "")]
        if not tomas:
            return [], [], ["  sin tomas de dron (o ya no están en su carpeta): no se hace, como debe ser"]
        _out = sys.stdout
        sys.stdout = io.TextIOWrapper(open(os.devnull, "wb"), encoding="utf-8", errors="replace")
        try:
            plan = armar_ref.planificador(analisis, tipo)
        finally:
            sys.stdout = _out
        drones = [v for v in plan.vids if v.get("tipo") == "dron" and os.path.isfile(v.get("ruta") or "")]
        callado = lambda *a, **k: None                                  # noqa: E731
        dur, reparto = video_dron.repartir(plan, drones, callado, video_dron.aperturas(drones))
        if not dur:
            return [], ["no sale: %s" % reparto], ["  no sale (poco dron bueno)"]
        carpeta = tempfile.mkdtemp(prefix="seco_dron_")
        atexit.register(shutil.rmtree, carpeta, True)                   # (23-dic) quedaba una en TEMP por cada prueba
        video_dron.carpeta = lambda: carpeta                            # la música, fuera de DATOS
        info = video_dron.preparar(tipo, dur, callado)
        if not info:
            return ["sin canción épica en el estilo de música"], [], []
        planos = video_dron.cortes(info, reparto, callado)
        elegidas = video_dron.elegir(plan, info, callado)
        d = float(info["dur"])
        if not video_dron.DUR_MIN_S - 0.01 <= d <= video_dron.DUR_MAX_S + 0.01:
            errores.append("dura %.1f s (de %.0f a %.0f)" % (d, video_dron.DUR_MIN_S, video_dron.DUR_MAX_S))
        if abs(sum(p["dur"] for p in planos) - d) > 0.05 or len(elegidas) != len(planos):
            errores.append("los planos no llenan el video (%d planos, %.1f de %.1f s)" % (
                len(planos), sum(p["dur"] for p in planos), d))
        ritmo = info.get("ritmo") or {}
        marcas = [float(x) for x in (ritmo.get("compases") or []) + (ritmo.get("golpes") or [])]
        por_toma = {}
        piezas = info.get("dron_tomas") or []
        for k, ((v, x, l), p) in enumerate(zip(elegidas, planos)):
            corto = (v.get("nombre_original") or os.path.basename(v["ruta"]))[:28]
            pz = piezas[k] if k < len(piezas) else {}
            if pz.get("rampa"):                                     # (2894) el vuelo de entrada: cortito y sin zoom, a propósito
                f = l * float(pz.get("vel") or 1.0)
                if k + 1 < len(elegidas) and abs(x + f - elegidas[k + 1][1]) > 0.05:
                    errores.append("la entrada no sigue de corrido del trozo %d al %d (%s)" % (k + 1, k + 2, corto))
                continue
            f = l * float(pz.get("vel") or 1.0)                     # (2893) lo que gasta de la toma, a su velocidad
            if l < video_dron.PLANO_MIN_S - 0.31:
                errores.append("plano %d: %.1f s, muy corto (%s)" % (k + 1, l, corto))
            de = float((pz.get("vuelo") or {}).get("llega") or x)    # (3210) el vuelo pasa por donde sea; desde que llega, ya no
            if not any(a - 0.35 <= de and x + f <= b + SE_SALE_S for a, b in plan.utiles(v)):
                errores.append("plano %d: %.1f-%.1f s se sale de lo que se ve bien de la toma (%s)" % (k + 1, x, x + f, corto))
            por_toma.setdefault(v["ruta"], []).append((x, f, k + 1, corto))
            if k and marcas and min(abs(p["ini"] - m) for m in marcas) > 0.05:
                avisos.append("plano %d: el corte en %.2f s no cae en un golpe de la música" % (k + 1, p["ini"]))
            if video_dron.movimiento(info, k) is None:
                errores.append("plano %d: sin zoom (%s)" % (k + 1, corto))
            if k and not pz.get("tras_rampa"):
                v0, x0, l0 = elegidas[k - 1]
                h0, h1 = video_dron._huellas(v0, x0, l0), video_dron._huellas(v, x, l)
                if h0 and h1 and video_dron._se_parece(h1, [{"_h": h0}]):
                    errores.append("planos %d y %d se ven iguales (%s)" % (k, k + 1, corto))
        for trozos in por_toma.values():
            for (x0, l0, k0, c0), (x1, l1, k1, _c1) in zip(trozos, trozos[1:]):
                if x1 < x0 + l0 - 0.01:
                    errores.append("planos %d y %d: la misma toma se pisa o vuelve atrás (%s)" % (k0, k1, c0))
        linea = "  %.0f s · %d momentos de %d toma%s · «%s» · %.0f s" % (
            d, len(planos), len(por_toma), "" if len(por_toma) == 1 else "s",
            os.path.splitext(info.get("cancion") or "")[0], time.time() - t0)
        return errores, avisos, [linea]
    except Exception as ex:
        import traceback
        donde = traceback.extract_tb(ex.__traceback__)[-1]
        return ["revienta: %s: %s (%s:%d)" % (type(ex).__name__, str(ex)[:120], os.path.basename(donde.filename),
                                              donde.lineno)], avisos, []


# -------------------------------------------------------------------------------------------------- las automáticas
def automaticas():
    cod, salida = _correr([os.path.join(AQUI, "probar_automaticas.py"), "plan"])
    utiles = [ln for ln in salida.splitlines() if ln.strip()]
    errores = [ln.strip()[:200] for ln in utiles if ln.strip().upper().startswith("ERROR")]
    if cod != 0 and not errores:
        errores = ["probar_automaticas: sale con %d (%s)" % (cod, (utiles or ["sin salida"])[-1][:160])]
    # sin su «AVISO»/«ERROR» delante: main ya lo pone (salía «AVISO  AVISO  AUTOMATICO 1: …»)
    avisos = [ln.strip()[5:].strip(" :")[:200] for ln in utiles if ln.strip().upper().startswith("AVISO")]
    errores = [e[5:].strip(" :") if e.upper().startswith("ERROR") else e for e in errores]
    return errores, avisos, ["  " + (utiles[-1][:150] if utiles else "sin salida")]


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    args = [x for x in sys.argv[1:] if x != "--completo"]
    if "--completo" in sys.argv[1:]:
        os.environ["TRAILER_SECO_COMPLETO"] = "1"
    que = args[0] if args else "todo"
    solo = tuple(args[1:])
    t0 = time.time()
    de = os.environ.get("TRAILER_SECO_DE", "").strip()
    if de and not os.environ.get("TRAILER_DATOS"):
        de = os.path.abspath(de)
        if not os.path.isfile(os.path.join(de, "analisis", "material.json")):
            print("Pruebas en seco: ERROR: en %s (TRAILER_SECO_DE) no hay ningún evento analizado." % de)
            return 1
        return _con_copia(de, elegida=True)
    analisis, tipo = analisis_guardado()
    if analisis is not None and _faltan_sus_videos(analisis):
        analisis, tipo = _seguir_sus_videos() if os.environ.get("TRAILER_DATOS") else (None, None)
        if analisis is not None and _faltan_sus_videos(analisis):
            analisis = None
    if analisis is None:
        otro = _datos_instalado()
        if otro and not os.environ.get("TRAILER_DATOS"):
            return _con_copia(otro)
        print("Pruebas en seco: AVISO: no hay ningún evento analizado en DATOS con sus videos a mano (¿se movieron o "
              "están en un disco desconectado?); no hay con qué probar las plantillas (se compila SIN probarlas).")
        return 0
    print("Pruebas en seco con el evento analizado (%s, %d archivos):" % (tipo, len(analisis["items"])))
    errores, avisos = [], []
    for titulo, clave, corre in (("Videos del programa", "largas", lambda: largas(tipo)),
                                 ("Plantillas preparadas", "plantillas", lambda: plantillas(solo)),
                                 ("Automáticas (canción, cortes, captions)", "automaticas", automaticas),
                                 ("Video de dron", "dron", lambda: dron(analisis, tipo))):
        if que not in ("todo", clave):
            continue
        print(titulo + ":")
        e, a, lineas = corre()
        for ln in lineas:
            print(ln)
        errores += e
        avisos += a
    for x in avisos:
        print("  AVISO  " + x)
    for x in errores:
        print("  ERROR  " + x)
    print("Pruebas en seco: %d errores, %d avisos, %.0f s." % (len(errores), len(avisos), time.time() - t0))
    if errores and os.environ.get("TRAILER_COMPILAR_IGUAL", "").strip() == "1":
        print("TRAILER_COMPILAR_IGUAL=1: se sigue con esos errores, a sabiendas.")
        return 0
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())

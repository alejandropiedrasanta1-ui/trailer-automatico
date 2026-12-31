# -*- coding: utf-8 -*-
"""
renderizar.py - Renderiza las timelines de un evento que estan en la cola de DaVinci Resolve y espera a que
terminen, mostrando el avance.  Uso:  python renderizar.py ["XV 2026-11-07"]
(sin argumento renderiza el ultimo evento armado).
"""
import os
import sys
import time
import subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))   # PROGRAMA/nucleo: rutas pone las demas carpetas
import motor  # noqa: E402

RENDER_TRABADO_S = float(os.environ.get("TRAILER_RENDER_TRABADO_S", 20))   # (2-dic) vigilante: ver correr()
# (21-dic, mejora 2517; VISTO en la prueba de todas las plantillas: DaVinci 21 deja los trabajos «Ready for background
# render» y los hace OTRO proceso —Resolve.exe -bgr— que tarda en tomar cada uno; el vigilante veía el % quieto y al
# DaVinci de la ventana sin procesador, cortaba a los 20 s y daba por fallados 8 de 9) con trabajos en esa cola y
# ninguno «Rendering», el vigilante espera esto antes de cortar (el tope largo, RENDER_QUIETO_S, sigue igual)
RENDER_COLA_FONDO_S = 180.0


def _mejora(n):
    """El interruptor de una mejora (nucleo/mejoras.py); si no se puede leer, encendida."""
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True
CALENTAR_VISTA_MAX_S = 600.0  # (mejora 2545) lo más que el motor de vista espera encendido a la revisión
_VISTA = {"evento": None}


def _calentar_vista(log):
    """(22-dic, mejora 2545; MEDIDO en el XV 13-dic: la revisión del video final con la vista ligera, «10 cuadros en
    27 s», y 14 de esos segundos eran el motor de CLIP arrancando en frío: el primer cuadro 13,7 s, los demás 0,09)
    Al acabar el render, si la IA grande no va a caber (DaVinci tiene la tarjeta) y la revisión la hará la vista
    ligera, su motor se enciende YA, mientras se masteriza el sonido (~20 s): la revisión lo encuentra listo. Un solo
    hilo lo pide y lo suelta: cuando la revisión termina (_soltar_vista) o a los 10 min si el camino se cortó."""
    if not _mejora(2545) or _VISTA.get("evento") is not None:
        return
    try:
        import revision_ia
        import vision_ia
        import ia_tomas
        if not revision_ia._ligera_lista():
            return
        if vision_ia.gemma_instalada():           # con sitio para la IA grande, la revisión es suya: no se le quita
            m = vision_ia.memoria_video()
            if not m or m[1] - m[0] >= vision_ia.SEGUNDA_LIBRE_GB:
                return
    except Exception:
        return
    import threading
    listo = threading.Event()

    def tener():
        ia_tomas.usar()
        try:
            if not ia_tomas._arrancar(None):
                ia_tomas._m["probado"] = 0.0      # no pudo ahora: la revisión lo intenta otra vez, como antes
            listo.wait(CALENTAR_VISTA_MAX_S)
        except Exception:
            pass
        finally:
            ia_tomas.soltar()
    _VISTA["evento"] = listo
    threading.Thread(target=tener, name="calentar_vista", daemon=True).start()


def _soltar_vista():
    e, _VISTA["evento"] = _VISTA.get("evento"), None
    if e is not None:
        e.set()


DIRECTO_ESPERA_S = 60.0       # (mejora 2635) renderizando él mismo, su ventana se calla a ratos (MEDIDO: hasta 6 s)
RENDER_MIRAR_S = 1.0          # (2-dic) era 5 s: cada video terminado pasa a masterizarse hasta 4 s antes
# (7-dic, la persona: «al terminar un proyecto solo los videos terminados dame») en VIDEO TERMINADO solo los videos: sin
# «- CAPITULOS YOUTUBE.txt» ni «- PORTADA.jpg» al lado (los .drp para editar van por dentro: rutas.plantillas_evento)
SOLO_VIDEOS = True
RENDER_QUIETO_S = 300      # 5 min sin que suba ni un 1 % NI crezca el archivo: DaVinci pegado (lo normal: ~1 % cada 5-30 s).
#                            (1.8.7, NUESTRA BODA: el de 30 min se quedo en 6 % con la memoria de video llena) 5 min


def _davinci_abierto():
    import subprocess
    try:
        if os.name == "nt":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe", "/NH"], capture_output=True, text=True, errors="replace",
                               timeout=20, creationflags=motor.rutas.SIN_VENTANA)
            return "Resolve.exe" in r.stdout
        return subprocess.run(["pgrep", "-x", "Resolve"], capture_output=True, timeout=20).returncode == 0
    except Exception:
        return False


TARJETA_MIRAR_S = 60.0     # (9-dic) cada cuánto se mira, DURANTE el render, si otro programa entró a la tarjeta de video
TARJETA_ENTRA_GB = 1.0     # lo que tiene que haber tomado de más para decirlo (un programa abierto sin trabajar no cuenta)


def _otros_en_tarjeta():
    """{programa: GB} de lo que usa la tarjeta de video y no es DaVinci ni el escritorio de Windows; None si no se sabe."""
    try:
        import vision_ia
        if not vision_ia.memoria_video() or vision_ia._vram.get("ajenos") is None:
            return None
        return {n: gb for n, gb in vision_ia._vram["ajenos"]
                if "DaVinci" not in n and not n.startswith(vision_ia.DWM_NOMBRE)}
    except Exception:
        return None


def _vigilar_tarjeta(e, log, ahora=None):
    """(9-dic, VISTO en la boda 27-nov: el video de 30 min tardó 113 min en vez de 35 porque OTRO programa —RawFlow con
    Retouch4me— empezó a usar la tarjeta con el render al 44 %; el aviso solo salía al EMPEZAR) Cada TARJETA_MIRAR_S del
    render: si un programa que no estaba (o estaba sin trabajar) toma TARJETA_ENTRA_GB o más, se dice UNA vez con su
    nombre; cuando la suelta, también. Nunca cierra nada (no es del programa). `e` es el estado entre vueltas:
    {"t": hora de la última mirada, "base": lo que había al empezar, "dichos": {programa: GB}}."""
    if e.get("base") is not None and time.time() - e.get("t", 0.0) < TARJETA_MIRAR_S:
        return
    if os.environ.get("TRAILER_EDITOR") == "propio":  # (25-dic) sin DaVinci: sus propios ffmpeg salían como «otro programa»
        return
    e["t"] = time.time()
    ahora = _otros_en_tarjeta() if ahora is None else ahora
    if ahora is None:
        return
    if e.get("base") is None:                         # primera mirada: lo que ya estaba lo dijo el aviso de antes
        e["base"], e["dichos"] = dict(ahora), {}
        return
    for n, gb in sorted(ahora.items()):
        if n not in e["dichos"] and gb >= TARJETA_ENTRA_GB and gb - e["base"].get(n, 0.0) >= TARJETA_ENTRA_GB:
            e["dichos"][n] = gb
            log("AVISO: %s empezó a usar la tarjeta de video a mitad del render (%s GB): DaVinci renderiza varias veces "
                "más lento mientras siga trabajando. Para que el video salga antes, ciérralo o déjalo para después."
                % (n, ("%.1f" % gb).replace(".", ",")))
            try:                                      # el mismo apunte que lee el aviso de «etapa lenta» (mejora 94)
                import json as _json
                with open(os.path.join(os.path.dirname(motor.rutas.REGISTRO), "ocupaba_tarjeta.json"), "w",
                          encoding="utf-8") as f:
                    _json.dump({"t": time.time(), "quien": "%s (%s GB)" % (n, ("%.1f" % gb).replace(".", ",")),
                                "a_mitad": True}, f, ensure_ascii=False)
            except Exception:
                pass
    for n in list(e["dichos"]):
        if ahora.get(n, 0.0) < max(0.5, e["base"].get(n, 0.0) + 0.3):
            del e["dichos"][n]
            log("%s ya soltó la tarjeta de video: el render vuelve a su ritmo." % n)


def _reiniciar_davinci(resolve, project, log=print, espera_s=120):
    """Guarda el proyecto (nunca «Untitled Project»: saca un cuadro y la API se cuelga), cierra DaVinci y espera a que
    salga. Abrirlo de nuevo es de motor.conectar_resolve."""
    try:
        if project is not None and project.GetName() != "Untitled Project":
            motor.rutas.guardar_proyecto(resolve.GetProjectManager())
    except Exception:
        pass
    try:
        resolve.Quit()
    except Exception:
        pass
    t0 = time.time()
    while _davinci_abierto() and time.time() - t0 < espera_s:
        time.sleep(3)
        # (1.8.7, NUESTRA BODA) con un render pegado, al cerrar DaVinci pregunta «Continuar tareas / Cancelar tareas y
        # salir» y se queda esperando: el proyecto YA se guardo arriba, asi que a los 45 s se cierra a la fuerza
        if time.time() - t0 > 45 and _cerrar_a_la_fuerza(log):
            break
    if _davinci_abierto():
        raise RuntimeError("DaVinci no se cerró")
    time.sleep(3)


def _cerrar_a_la_fuerza(log=print):
    """(1.8.7) DaVinci con su cuadro «Mensaje» (las tareas pendientes al salir) no se cierra solo: se termina el
    proceso (el proyecto ya esta guardado). True si lo cerro."""
    try:
        import motor as _m
        if "Mensaje" not in (_m.dialogos_resolve() or []):
            return False
        log("DaVinci se quedó preguntando por sus tareas al cerrar: lo cierro (el proyecto ya está guardado).")
        if os.name == "nt":
            subprocess.run(["taskkill", "/IM", "Resolve.exe", "/F"], capture_output=True, timeout=30,
                           creationflags=motor.rutas.SIN_VENTANA)
        else:
            subprocess.run(["pkill", "-9", "-x", "Resolve"], capture_output=True, timeout=30)
        time.sleep(5)
        return True
    except Exception:
        return False


# (16-dic, mejora 2106; VISTO: RawFlow con 3 motores de Retouch4me llenó la tarjeta —1,7 GB libres de 16— y Resolve.exe
# MURIÓ dos veces a mitad del render, sin nada en ResolveDebug.txt, sin volcado ni evento de Windows: el .mov quedó sin
# «moov» y el armado acabó en «'NoneType' object is not callable») durante el render se mira que Resolve siga vivo ANTES
# de cada llamada a la API (muerto, la API da objetos huecos o se cuelga: _Pulso); si se cerró solo se dice quién ocupaba
# la tarjeta, se espera a que haya sitio y se abre otra vez con el proyecto (guardado antes del render) para renderizar
# solo lo que faltaba (renderizar._tras_caida). Nunca se cierra el programa ajeno.
CAIDA_REAPERTURAS = 2       # veces que se abre DaVinci otra vez en un render; a la siguiente caída se dice qué hacer
CAIDA_ESPERA_S = 600.0      # lo más que se espera a que la tarjeta tenga sitio (10 min)
CAIDA_MIRAR_S = 10.0        # cada cuánto se mira la tarjeta mientras se espera
CAIDA_PASO_S = 1.0          # cada cuánto se mira «Cancelar» (y el proceso, al confirmar) mientras se espera
CAIDA_CONFIRMAR_S = 10.0    # la API lanzó o dio hueco: lo que se mira el proceso antes de darlo por vivo
CAIDA_LIBRE_GB = 6.0        # lo que DaVinci necesita libre en la tarjeta para renderizar (como mucho, la mitad de ella)
QUE_HACER = "Cierra el programa que usa la tarjeta de video%s y pulsa «Renderizar lo editado»."


class _DavinciCayo(Exception):
    """Resolve.exe se cerró solo a mitad del render (mejora 2106)."""


class DavinciSeCerro(RuntimeError):
    """DaVinci se cerró solo más veces de las que se abre otra vez: el armado termina diciendo qué hacer."""


def _gb(x):
    return ("%.1f" % x).replace(".", ",")


def _libre_en_tarjeta():
    """(GB libres, GB que DaVinci necesita) en la tarjeta de video ahora; None si no se sabe (sin nvidia-smi)."""
    try:
        import vision_ia
        m = vision_ia.memoria_video()
        if not m:
            return None
        usado, total = float(m[0]), float(m[1])
        return total - usado, min(CAIDA_LIBRE_GB, total * 0.5)
    except Exception:
        return None


class _Pulso:
    """(mejora 2106) ¿Sigue vivo Resolve.exe? Se mira ANTES de cada llamada a la API del render, por su PID
    (vigia_davinci._pids al empezar cada tanda; luego vigia_davinci._vive, sin abrir procesos). Sin PID (no se ve la
    lista de procesos) se mira con vigia_davinci.abierto() solo cuando la API ya falló: un tasklist por llamada es caro
    y una lista que no se ve no puede dar a DaVinci por muerto."""

    def __init__(self):
        import vigia_davinci
        self.v = vigia_davinci
        try:
            self.pids = list(vigia_davinci._pids() or [])
        except Exception:
            self.pids = []

    def vivo(self, fresco=False):
        if self.pids:
            try:
                return any(self.v._vive(x) for x in self.pids)
            except Exception:
                pass
        return bool(self.v.abierto()) if fresco else True

    def mirar(self):
        """Sin proceso dos miradas seguidas (RENDER_MIRAR_S entre ellas): _DavinciCayo."""
        if self.vivo():
            return
        time.sleep(RENDER_MIRAR_S)
        if not self.vivo(fresco=True):
            raise _DavinciCayo("Resolve.exe ya no está")

    def confirmar(self, motivo):
        """La API lanzó o dio hueco: si el proceso falta dos miradas seguidas, _DavinciCayo; si en CAIDA_CONFIRMAR_S
        sigue vivo, None (no se cerró: lo de siempre)."""
        sin, t0 = 0, time.time()
        while True:
            sin = 0 if self.vivo(fresco=True) else sin + 1
            if sin >= 2:
                return _DavinciCayo(motivo)
            if time.time() - t0 >= CAIDA_CONFIRMAR_S:
                return None
            time.sleep(CAIDA_PASO_S)

    def llamar(self, f, hueco=False):
        """f() (una llamada a la API) solo con Resolve vivo; si lanza (o da None, con hueco) y el proceso se fue:
        _DavinciCayo."""
        self.mirar()
        try:
            v = f()
        except Exception as ex:
            c = self.confirmar("la API dio «%s»" % ex)
            if c is not None:
                raise c from ex
            raise
        if v is None and hueco:
            c = self.confirmar("la API no contestó")
            if c is not None:
                raise c
        return v


def _decir_caida(log, caida, faltan):
    """Lo dice en el registro, con quién ocupaba la tarjeta (_otros_en_tarjeta). Devuelve (quién, casi llena)."""
    otros = _otros_en_tarjeta() or {}
    pesados = sorted(((n, gb) for n, gb in otros.items() if gb >= TARJETA_ENTRA_GB), key=lambda x: -x[1])
    quien = ", ".join("%s %s GB" % (n, _gb(gb)) for n, gb in pesados)
    s = _libre_en_tarjeta()
    llena = s is not None and s[0] < s[1]
    if quien and llena:
        por = ": la tarjeta de video estaba casi llena (%s)" % quien
    elif quien:
        por = " (también usaba la tarjeta de video: %s)" % quien
    elif llena:
        por = ": la tarjeta de video estaba casi llena"
    else:
        por = ""
    log("AVISO: DaVinci se cerró solo a mitad del render%s.%s" % (
        por, " Faltaba: %s." % ", ".join(motor.rutas.etiqueta_de(n) for n in faltan) if faltan else ""))
    try:
        import vigilante
        vigilante.REINICIOS.append((time.time(), "render", "DaVinci se cerró solo"))
        vigilante.anotar("VIGILANTE: DaVinci se cerró solo a mitad del render (%s)%s." % (
            caida, "; en la tarjeta: %s" % quien if quien else ""))
    except Exception:
        pass
    return quien, llena


def _esperar_sitio(log, quien=""):
    """(mejora 2106) Con la tarjeta casi llena, espera (CAIDA_ESPERA_S como mucho) a que el otro programa la suelte;
    nunca lo cierra. Lo dice UNA vez y respeta «Cancelar». True si hay sitio; False si pasó el tope (se sigue igual)."""
    s = _libre_en_tarjeta()
    if s is None or s[0] >= s[1]:
        return True
    log("Espero a que la tarjeta de video tenga sitio para DaVinci (quedan %s GB libres y necesita unos %s): %s. No "
        "cierro nada; en cuanto haya sitio sigo solo (%d min como mucho)." % (
            _gb(s[0]), _gb(s[1]), "si puedes, cierra %s" % quien if quien else "si puedes, cierra lo que la usa",
            CAIDA_ESPERA_S // 60))
    t0 = t_m = time.time()
    while time.time() - t0 < CAIDA_ESPERA_S:
        if motor.rutas.PARAR.is_set():
            log("Render detenido: lo pidió la persona.")
            raise motor.rutas.Detenido()
        time.sleep(CAIDA_PASO_S)
        if time.time() - t_m >= CAIDA_MIRAR_S:
            t_m = time.time()
            s = _libre_en_tarjeta()
            if s is None or s[0] >= s[1]:
                log("La tarjeta de video ya tiene sitio%s: abro DaVinci otra vez." % (
                    " (%s GB libres)" % _gb(s[0]) if s else ""))
                return True
    log("Pasaron %d min y la tarjeta de video sigue casi llena: abro DaVinci igual y lo intento." % (
        CAIDA_ESPERA_S // 60))
    return False


def _registro_davinci():
    if os.name == "nt":
        return os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Support", "logs",
                            "davinci_resolve.log")
    return os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/logs/davinci_resolve.log")


def _motivo_fallo(desde, ruta=None):
    """(lo que DaVinci dice del render que fallo, [fuentes que le faltan]) leido del final de SU registro, solo lo
    escrito despues de `desde` (time.time() al empezar el render). ("", []) si no dice nada o no se puede leer.
    En el registro: «Render Error: error message: ..., error string: <motivo>» y «Texto 2 : Could not find font:
    LEMON MILK: Light» (una linea por cuadro: se cuentan una vez)."""
    import re
    import datetime
    motivo, fuentes = "", []
    try:
        ruta = ruta or _registro_davinci()
        with open(ruta, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 400000))
            lineas = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return motivo, fuentes
    limite = datetime.datetime.fromtimestamp(desde - 5.0)
    for l in lineas:
        m = re.search(r"\| (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),\d+ \| (.*)$", l)
        if not m:
            continue
        try:
            if datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S") < limite:
                continue
        except ValueError:
            continue
        texto = m.group(2)
        f = re.search(r"Could not find font: (.+)$", texto)
        if f:
            nombre = " ".join(x.strip() for x in f.group(1).split(":") if x.strip())
            if nombre not in fuentes:
                fuentes.append(nombre)
        e = re.search(r"Render Error:.*error string: (.+)$", texto)
        if e:
            motivo = e.group(1).strip()
    return motivo, fuentes


_ES_VIDEO = (".mov", ".mp4", ".m4v", ".mxf", ".mts", ".avi", ".mkv", ".braw", ".insv", ".lrv")


def _clip_en(tl, cuadro):
    """El clip de material que se VE en ese cuadro de la línea: el de la pista de video más alta que no sea un título,
    un generador ni una capa de luz (modo de fusión distinto de Normal)."""
    for pista in range(int(tl.GetTrackCount("video") or 0), 0, -1):
        for it in tl.GetItemListInTrack("video", pista) or []:
            if not (it.GetStart() <= cuadro < it.GetEnd()):
                continue
            try:
                mpi = it.GetMediaPoolItem()
                if mpi is None or int(it.GetProperty("CompositeMode") or 0) != 0:
                    continue
                # (PROBADO en DaVinci) el PNG del texto de la plantilla («TEXTO PLANTILLA») también es un clip con
                # material y modo Normal: solo vale un VIDEO
                if not (mpi.GetClipProperty("File Path") or "").lower().endswith(_ES_VIDEO):
                    continue
            except Exception:
                continue
            return it
    return None


def _es_foto_derecha(tl, cuadro):
    """(29-dic, mejora 3295) ¿Lo que se VE en ese cuadro de la línea es una foto? Las fotos van a DaVinci ya derechas (armado/fotos_derechas.py)."""
    import fotos_derechas
    for pista in range(int(tl.GetTrackCount("video") or 0), 0, -1):
        for it in tl.GetItemListInTrack("video", pista) or []:
            if not (it.GetStart() <= cuadro < it.GetEnd()):
                continue
            mpi = it.GetMediaPoolItem()
            if mpi is None or int(it.GetProperty("CompositeMode") or 0) != 0:
                continue
            ruta = mpi.GetClipProperty("File Path") or ""
            if ruta.lower().endswith(_ES_VIDEO):
                return False
            if ruta.lower().endswith((".jpg", ".jpeg")):
                return fotos_derechas.derecha(ruta) == ruta and not float(it.GetProperty("RotationAngle") or 0.0)
    return False


def _avisar_de_lado(log, jobs, rutas_v, de_lado, revisar_imagen):
    """(29-dic, mejora 3295; VISTO en el de 30 min de la boda 62: «TOMA AL REVÉS» en una foto derecha, la de una mujer inclinada hacia atrás para
    beber) Lo que parece de lado en el video ya hecho se avisa solo si no es una foto: mirando a quien se echa hacia atrás, las caras engañan."""
    por_linea = {j["TimelineName"]: j for j in jobs}
    for nombre, tramos in list(de_lado.items()):
        j, ruta, quedan = por_linea.get(nombre), rutas_v.get(nombre), list(tramos)
        if not tramos or not ruta:
            continue
        # (30-dic, VISTO en el de 30 min de la boda 62: el aviso en rojo, y cuatro minutos después «el archivo está derecho y DaVinci no lo gira: no lo
        # está») lo de boca abajo ya lo miró _corregir_al_reves: si lo descartó o lo giró, su marca ya no está y no hay nada que avisar
        quedan = [x for x in quedan if x[2] != 180 or any(abs(s - x[0]) <= 0.6 for s in revisar_imagen.get(nombre, []))]
        tramos = [x for x in quedan if x[2] != 180]
        if not tramos:
            _orientacion_avisa(ruta, quedan, log)
            continue
        try:
            with motor.CANDADO:
                p = motor.conectar_resolve(log).GetProjectManager().GetCurrentProject()
                tl = next((t for t in (p.GetTimelineByIndex(i) for i in range(1, p.GetTimelineCount() + 1)) if t.GetName() == nombre), None)
                fps = float(tl.GetSetting("timelineFrameRate") or 30.0)
                inicio = int((j or {}).get("MarkIn") or 0) or tl.GetStartFrame()
                fotos = [x for x in tramos if _es_foto_derecha(tl, inicio + int(round((x[0] + x[1]) / 2.0 * fps)))]
            for x in fotos:
                quedan.remove(x)
                log("Parecía de lado en %d:%02d de %s, pero es una foto y está derecha: no lo está (sin marcador)." % (
                    int(x[0] // 60), int(x[0] % 60), nombre))
                revisar_imagen[nombre] = [s for s in revisar_imagen.get(nombre, []) if abs(s - x[0]) > 0.6]
            if not revisar_imagen.get(nombre):
                revisar_imagen.pop(nombre, None)
        except (motor.rutas.Detenido, DavinciSeCerro):
            raise
        except Exception:
            pass                                          # (sin DaVinci a mano: se avisa, como antes)
        _orientacion_avisa(ruta, quedan, log)


def _orientacion_avisa(ruta, tramos, log):
    import orientacion
    orientacion.avisar(ruta, tramos, log)


def _puede_venir_al_reves(it):
    """(1.9.28) ¿Este clip puede verse al reves sin culpa del armado? Si el archivo trae rotacion de 180 (celular de
    cabeza) o el analisis de lo que se ve dijo 180. Si no se puede saber, True (como antes)."""
    try:
        mpi = it.GetMediaPoolItem()
        ruta = motor.rutas.toma_original(mpi.GetClipProperty("File Path") or "")[0] if mpi else ""      # (3120: una firme, por su toma)
        if not ruta or not os.path.isfile(ruta):
            return True
        import json as _json
        import subprocess as _sp
        r = _sp.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                     "stream_side_data=rotation:stream_tags=rotate", "-of", "json", ruta],
                    capture_output=True, text=True, errors="replace", timeout=30, creationflags=getattr(motor.rutas, "SIN_VENTANA", 0))
        j = _json.loads(r.stdout or "{}")
        for st in j.get("streams") or []:
            for sd in st.get("side_data_list") or []:
                if abs(int(float(sd.get("rotation") or 0))) % 360 == 180:
                    return True
            if abs(int(float((st.get("tags") or {}).get("rotate") or 0))) % 360 == 180:
                return True
        try:
            import analizar_material as am
            for x in am.leer_ultimo().get("items") or []:
                if os.path.normcase(x.get("ruta") or "") == os.path.normcase(ruta):
                    return x.get("girar") == 180
        except Exception:
            pass
        return False
    except Exception:
        return True


def _girar_180(it, volver=None):
    """Gira el clip media vuelta (o lo deja en `volver`). Devuelve el ángulo que tenía."""
    antes = float(it.GetProperty("RotationAngle") or 0.0)
    nuevo = antes + 180.0 if volver is None else volver
    while nuevo > 180.0:
        nuevo -= 360.0
    while nuevo <= -180.0:
        nuevo += 360.0
    it.SetProperty("RotationAngle", nuevo)
    return antes


def _la_toma(it):
    """(la toma original, si es la ya firme, los grados que tiene puestos) de un clip: con las tres iguales, dos planos se ven igual de
    girados. None si no se puede saber."""
    try:
        ruta = it.GetMediaPoolItem().GetClipProperty("File Path") or ""
        suya = motor.rutas.toma_original(ruta)[0]
        return (os.path.normcase(suya), suya != ruta, round(float(it.GetProperty("RotationAngle") or 0.0)) % 360) if suya else None
    except Exception:
        return None


def _hermanos(tl, it, vistos):
    """(31-dic, VISTO en la boda 82: del video de 1 min se giró un plano de la 015 y otro de la misma toma, a los 0:23, salió de cabeza) Los
    demás planos de esa toma en la línea, puestos igual: el celular marca la toma ENTERA, así que si uno está boca abajo lo están todos,
    aunque en ellos no se vea ninguna cara."""
    de = _la_toma(it)
    out = []
    for pista in range(1, int(tl.GetTrackCount("video") or 0) + 1) if de else ():
        for x in tl.GetItemListInTrack("video", pista) or []:
            if (x.GetStart(), x.GetName()) not in vistos and _la_toma(x) == de:
                vistos.add((x.GetStart(), x.GetName()))
                out.append(x)
    return out


def _corregir_al_reves(log, jobs, rutas_v, al_reves, revisar_imagen, correr, terminar, evento):
    """Gira en la línea las tomas que el video terminado enseña boca abajo y renderiza otra vez SOLO esos videos."""
    por_linea ={j["TimelineName"]: j for j in jobs}
    for nombre, tramos in list(al_reves.items()):
        j, ruta = por_linea.get(nombre), rutas_v.get(nombre)
        if not j or not ruta or not any(g == 180 for _, _, g in tramos):
            continue
        girados = []
        with motor.CANDADO:
            r = motor.conectar_resolve(log)
            p = r.GetProjectManager().GetCurrentProject()
            tl = next((p.GetTimelineByIndex(i) for i in range(1, p.GetTimelineCount() + 1)
                       if p.GetTimelineByIndex(i).GetName() == nombre), None)
            if tl is None:
                continue
            p.SetCurrentTimeline(tl)                  # los cambios de clips, solo en la línea activa
            time.sleep(1.0)
            fps = float(tl.GetSetting("timelineFrameRate") or 30.0)
            inicio = int(j.get("MarkIn") or 0) or tl.GetStartFrame()
            vistos = set()
            for a, b, g in tramos:
                if g != 180:
                    continue
                it = _clip_en(tl, inicio + int(round((a + b) / 2.0 * fps)))
                if it is None or (it.GetStart(), it.GetName()) in vistos:
                    continue
                if not _puede_venir_al_reves(it):
                    # (1.9.28, MEDIDO en la boda 14-nov: el pastel con muñequitos de VIDEO 087 salio «boca abajo» en el
                    # 1 y el 30 min, se giro y quedo DE CABEZA; el archivo esta derecho de principio a fin) solo se gira
                    # lo que PUEDE venir al reves: el celular que marca -180 (DaVinci no lo aplica) o lo que el
                    # analisis midio girado. Lo demas, solo el aviso
                    vistos.add((it.GetStart(), it.GetName()))
                    try:
                        import mejoras
                        quitar = mejoras.activa(405)
                    except Exception:
                        quitar = False
                    if quitar:
                        # (15-dic, mejora 405; VISTO en el 1 min vertical de PRUEBA VIGIA: la 072 con hojas desenfocadas
                        # delante «boca abajo» en 0:03, y el cuadro está derecho) si el archivo está derecho y DaVinci no
                        # lo gira, el video no puede salir al revés: es la medida la que falla. Sin marcador morado
                        revisar_imagen[nombre] = [s for s in revisar_imagen.get(nombre, []) if abs(s - a) > 0.6]
                        if not revisar_imagen[nombre]:
                            revisar_imagen.pop(nombre, None)
                        log("%s parecía al revés en %d:%02d, pero el archivo está derecho y DaVinci no lo gira: no lo "
                            "está (sin marcador)." % (it.GetName(), int(a // 60), int(a % 60)))
                    else:
                        log("Aviso: %s parece al revés en %d:%02d pero el archivo está derecho: no lo giro (revísalo)."
                            % (it.GetName(), int(a // 60), int(a % 60)))
                    continue
                vistos.add((it.GetStart(), it.GetName()))
                # (1.9.28) el TRAMO entero del plano en segundos del video: para saber despues si sigue marcado
                p0 = (it.GetStart() - inicio) / fps
                p1 = (it.GetEnd() - inicio) / fps
                # (antes de girarla: después ya no está puesta como sus hermanos)
                de, hermanos = _la_toma(it), _hermanos(tl, it, vistos)
                girados.append((it, _girar_180(it), (p0, p1), de))
                log("TOMA AL REVÉS: giro «%s» (%d:%02d) en %s y renderizo ese video otra vez." % (
                    it.GetName(), int(a // 60), int(a % 60), nombre))
                for x in hermanos:
                    x0, x1 = (x.GetStart() - inicio) / fps, (x.GetEnd() - inicio) / fps
                    girados.append((x, _girar_180(x), (x0, x1), de))
                    log("TOMA AL REVÉS: y su otro plano de %d:%02d, que es la misma toma." % (int(x0 // 60), int(x0 % 60)))
            if not girados:
                continue
            r.OpenPage("deliver")
            if not correr([j["JobId"]]):
                log("AVISO: la toma ya está girada en la línea de %s, pero DaVinci no empezó el render: pulsa "
                    "«Renderizar lo editado»." % nombre)
                continue
        revisar_imagen.pop(nombre, None)
        al_reves.pop(nombre, None)
        terminar(nombre, ruta)                        # masteriza y revisa de nuevo (vuelve a llenar al_reves[nombre])
        siguen = [t for t in al_reves.get(nombre, []) if t[2] == 180]
        # (1.9.28, MEDIDO en el de 30 min de la boda 14-nov: el pastel con figuritas con cara salio «boca abajo» 23:38-23:42,
        # se giro, y despues salio marcado 23:42-23:47, el MISMO plano; como solo se miraba ±1 s del primer aviso, quedo
        # girado y de cabeza en el video) si DESPUES del giro algo de ese plano sigue marcado, la medida no es de fiar:
        # vuelve a como estaba
        malas = [(it, de) for it, _antes, (p0, p1), de in girados
                 if any(x <= p1 + 0.5 and p0 - 0.5 <= y for x, y, _ in siguen)]
        # (31-dic) y con ella sus otros planos: se giraron por lo que se vio en ese
        mal = [(it, antes) for it, antes, _p, de in girados if any(it is x or (de and de == d) for x, d in malas)]
        if mal:                                       # girada sigue «al revés»: la medida falló; vuelve a como estaba
            with motor.CANDADO:
                r = motor.conectar_resolve(log)
                for it, antes in mal:
                    _girar_180(it, antes)
                log("AVISO: %s sigue viéndose al revés después de girarla: la dejo como estaba y queda marcada." % nombre)
                r.OpenPage("deliver")
                correr([j["JobId"]])
            terminar(nombre, ruta)
        else:
            log("%s: toma al revés corregida." % nombre)
    with motor.CANDADO:                               # DaVinci vuelve a quedar en Edición con la línea del evento
        r = motor.conectar_resolve(log)
        motor.dejar_editable(r, r.GetProjectManager().GetCurrentProject(), evento,
                             [motor.rutas.etiqueta_de(j["TimelineName"]) for j in jobs])


LARGO_CUADROS = 14400                  # 10 min a 24 c/s: desde aquí un video es «largo» (se renderiza al final)


def _cuadros_trabajo(j):
    """Los cuadros que renderiza un trabajo de la cola (0 si no se sabe: cuenta como corto)."""
    try:
        return max(0, int(j.get("MarkOut") or 0) - int(j.get("MarkIn") or 0))
    except (TypeError, ValueError):
        return 0


def _solo_render(log=print):
    """(4-dic, la persona: «cuando esté renderizando quita todas las IA locales... ya revisó y armó, solo es de
    renderizar») Antes de StartRendering: la IA local suelta la memoria de video (1.8.7) y sus servidores se CIERRAN
    (`apagar.cerrar_ia`: Gemma, nuestro Ollama, el motor CLIP, los de la ventana y los del armado). Durante el render no
    corre nada más del programa: ni proxies (`editable.adelantar`, solo con TRAILER_PROXIES_EN_RENDER=1) ni el terminado
    de cada video (va al final). La revisión con IA del video final los vuelve a abrir cuando ya no hay render."""
    for m in ("ia_tomas", "ia_local"):              # los motores que el armado tenga abiertos en este proceso
        try:
            __import__(m).apagar(esperar=False)
        except Exception:
            pass
    try:
        import apagar
        apagar.cerrar_ia(log)
    except Exception as ex:
        log("Aviso: no pude cerrar la IA local antes del render (%s)" % ex)
    # (12-dic, la persona: «mejora la fluidez y rendimiento»; VISTO 10-dic: Retouch4me Arams volvió a abrirse durante la
    # hora de armado y ocupaba 4,3 GB de la tarjeta en el render: los cortos tardaron 2066 s y la ventana se trabó 6
    # veces) DxO y Retouch4me, que solo se cerraban al empezar a armar, se cierran OTRA VEZ justo antes del render
    # (solo ellos: liberar._FORZABLES; TRAILER_LIBERAR=0 lo apaga, como al abrir)
    try:
        import liberar
        quien = sorted(liberar.de_google_y_claude()) if liberar._dxo_activo() else []
        if quien and liberar.cerrar_google_y_claude(lambda m: None, espera_s=2.0):
            log("Cerrados antes del render (usaban la tarjeta): %s." % ", ".join(quien))
    except Exception as ex:
        log("Aviso: no pude cerrar DxO/Retouch4me antes del render (%s)" % ex)
    import gc
    gc.collect()
    try:                  # lo que no es del programa no se cierra (antivirus, reglas): se dice quién ocupa la tarjeta
        import vision_ia
        otros = [(n, gb) for n, gb in ((vision_ia.memoria_video() and vision_ia._vram.get("ajenos")) or []) if "DaVinci" not in n and gb >= 1.0]
        if os.environ.get("TRAILER_EDITOR") == "propio":      # (25-dic) sin DaVinci, la tarjeta no manda en lo que tarda
            otros = []
        quien = " y ".join("%s (%s GB)" % (n, ("%.1f" % gb).replace(".", ",")) for n, gb in otros)
        if otros:
            log("AVISO: para que DaVinci renderice más rápido, cierra lo que también usa la tarjeta: %s." % quien)
        try:                                        # (mejora 94) queda anotado para el aviso de «etapa lenta»
            import json as _json
            with open(os.path.join(os.path.dirname(motor.rutas.REGISTRO), "ocupaba_tarjeta.json"), "w", encoding="utf-8") as f:
                _json.dump({"t": time.time(), "quien": quien}, f, ensure_ascii=False)
        except Exception:
            pass
        # (8-dic noche, mejora 86) la IA tarda un momento en soltar la tarjeta: se espera (10 s como mucho) a que la
        # memoria en uso deje de bajar, y se dice con cuánta arranca el render
        antes_gb = None
        for _ in range(10):
            m = vision_ia.memoria_video()
            if not m:
                break
            if antes_gb is not None and antes_gb - m[0] < 0.2:
                log("Tarjeta al empezar el render: %s de %s GB en uso." % (
                    ("%.1f" % m[0]).replace(".", ","), ("%.0f" % m[1])))
                break
            antes_gb = m[0]
            time.sleep(1.0)
    except Exception:
        pass


# (18-dic, VISTO en la XV: el vertical salió bien de DaVinci a las 12:53 y a las 12:54 lo mandaron a la papelera desde
# el Explorador; el final decía «FALLO» a secas, como si el render hubiera fallado) ruta: por qué ese video no está
MOTIVO_FALLO = {}


def _sin_archivo(ruta, log):
    """Un video que DaVinci dio por terminado y ya no está en su carpeta: si está en la Papelera de reciclaje, cuándo
    se borró (papelera.buscar); lo anota en MOTIVO_FALLO para el resumen del final y avisa qué hacer."""
    try:
        import papelera
        en = papelera.buscar(ruta)
    except Exception:
        en = None
    nombre = os.path.basename(ruta)
    if en:
        hora = en[0].strftime(" a las %H:%M") if en[0] else ""
        MOTIVO_FALLO[ruta] = "salió bien de DaVinci, pero lo borraron%s: está en la Papelera de reciclaje" % hora
        log("Aviso: «%s» salió bien de DaVinci, pero lo mandaron a la Papelera de reciclaje%s (el programa no borra "
            "videos). Restáuralo desde la papelera o sácalo otra vez con «Renderizar lo editado»." % (nombre, hora))
    else:
        MOTIVO_FALLO[ruta] = "salió bien de DaVinci, pero ya no está en su carpeta (se movió o se borró)"
        log("Aviso: «%s» salió bien de DaVinci, pero ya no está en su carpeta (se movió o se borró). Sácalo otra vez "
            "con «Renderizar lo editado»." % nombre)


def renderizar(log=print, evento=None, progreso=None, solo=None):
    """Renderiza los trabajos en cola del evento. progreso(pct, texto) es opcional. Devuelve [(timeline, ok, ruta)].
    solo: ["3min", "VERTICAL 1min", ...] = solo esas versiones, por su etiqueta (lo que va tras « - » en el nombre de
    la linea); las demas que sigan en la cola de un armado anterior no se tocan."""
    evento = evento or motor.leer_estado().get("evento")
    with motor.CANDADO:
        r = motor.conectar_resolve(log)
        p = r.GetProjectManager().GetCurrentProject()
        jobs = [j for j in p.GetRenderJobList() or [] if evento and j.get("TimelineName", "").startswith(evento + " - ")]
        if solo:
            jobs = [j for j in jobs if motor.rutas.etiqueta_de(j["TimelineName"]) in solo]
        # (19-nov, visto) dos trabajos de la misma linea (uno viejo, con su carpeta ya borrada por la persona) y DaVinci
        # no empezaba ninguno: queda solo el ultimo de cada linea y su carpeta se crea si falta
        ultimo = {}
        for j in jobs:
            ultimo[j.get("TimelineName")] = j
        for j in jobs:
            if ultimo.get(j.get("TimelineName")) is not j:
                try:
                    p.DeleteRenderJob(j["JobId"])
                except Exception:
                    pass
        jobs = list(ultimo.values())
        for j in jobs:
            try:
                if j.get("TargetDir"):
                    os.makedirs(j["TargetDir"], exist_ok=True)
            except OSError:
                pass
        if not jobs:
            log("No hay trabajos de render para %s en la cola." % evento)
            return []
        # (2-dic, VISTO: los 3 videos de la boda «Failed» —una letra que faltaba y títulos del pack más cortos que su
        # animación— y DaVinci se reiniciaba para nada) antes de renderizar, cada línea con sus títulos arreglados
        # (packs.arreglar_titulos, en la línea activa). Vale también para «Renderizar lo editado» y líneas viejas
        try:
            import packs
            lineas = {p.GetTimelineByIndex(i).GetName(): p.GetTimelineByIndex(i)
                      for i in range(1, p.GetTimelineCount() + 1)}
            arreglados = 0
            for j in jobs:
                tl_j = lineas.get(j.get("TimelineName"))
                if tl_j is not None:
                    p.SetCurrentTimeline(tl_j)            # los cambios de clips, solo en la línea activa
                    arreglados += packs.arreglar_titulos(tl_j, log)
            if arreglados and not motor._sin_titulo(p.GetName()):
                motor.rutas.guardar_proyecto(r.GetProjectManager())
        except Exception as ex:
            log("Aviso: no se pudieron revisar los títulos antes del render (%s)" % ex)
        tpl = [p.GetTimelineByIndex(i) for i in range(1, p.GetTimelineCount() + 1)
               if p.GetTimelineByIndex(i).GetName().startswith("TRAILER XV")]
        if tpl:                                   # el visor queda en la plantilla, no en el evento
            p.SetCurrentTimeline(tpl[0])
        try:                                      # (19-nov) proxies mientras DaVinci renderiza: (4-dic) solo con
            import editable                       # TRAILER_PROXIES_EN_RENDER=1; si no, después (la tarjeta, para el render)
            editable.adelantar(p, log)
        except Exception as ex:
            log("Aviso: los proxies se haran despues del render (%s)" % ex)
        r.OpenPage("deliver")
        ids = [j["JobId"] for j in jobs]
        log("Renderizando %d timelines: %s" % (len(ids), ", ".join(j["TimelineName"] for j in jobs)))
        t0 = time.time()
        # (18-nov, la persona: «necesito procesos más rápidos o en segundo plano») Cada video se TERMINA (audio a
        # -14 LUFS, medida de la imagen, cuadros negros, oido) en cuanto sale del render, en un hilo, mientras DaVinci
        # renderiza el siguiente: el de 1 min queda listo en su carpeta sin esperar a los largos y el final ya no suma
        # el masterizado de todos. La revision con la IA de vista va despues del render (usa la tarjeta).
        import masterizar
        from concurrent.futures import ThreadPoolExecutor
        revisar, revisar_audio, revisar_imagen, al_reves, de_lado = {}, {}, {}, {}, {}
        post, en_post = ThreadPoolExecutor(1), {}
        cuadros_de = {j.get("TimelineName"): _cuadros_trabajo(j) for j in jobs}    # (mejora 394)
        # (mejora 2106) DaVinci que se cierra solo a mitad del render: _Pulso y _tras_caida. estados = lo último que dijo
        # DaVinci de cada trabajo; ya_hechos = los que terminaron antes de una caída (tras reabrir no se repiten)
        try:
            import mejoras
            vigilar_caida = mejoras.activa(2106)
        except Exception:
            vigilar_caida = False
        caidas, estados, lanzados, ya_hechos = {"n": 0}, {}, set(), set()
        nombre_de_id = {j["JobId"]: j["TimelineName"] for j in jobs}
        proy_nombre = None
        if vigilar_caida:
            try:
                proy_nombre = p.GetName()
            except Exception:
                pass

        def terminar(nombre, ruta):
            # (1.9.38, la persona eligio «más rápido») las tres revisiones solo LEEN el archivo y no dependen una de
            # otra: a la vez (antes en fila; el video queda «LISTO» con la mas lenta). (8-dic, MEDIDO en el 15 min de
            # la boda 27-nov: masterizar 33 s y DESPUÉS la imagen 38 s) la imagen y las tomas al revés no miran el
            # audio (el masterizado copia el video tal cual): van A LA VEZ que el masterizado, que espera a que
            # terminen de leer antes de reemplazar el archivo; el audio se revisa ya masterizado
            def imagen():
                masterizar.verificar_imagen(ruta, log)   # mide saturacion y luz del video final
                try:                                     # (15-dic, mejora 394) dura lo que su línea en DaVinci
                    import mejoras
                    if mejoras.activa(394):
                        masterizar.revisar_duracion(ruta, cuadros_de.get(nombre), log)
                except Exception as ex:
                    log("Aviso: no se pudo medir lo que dura %s (%s)" % (os.path.basename(ruta), ex))
                try:                                     # (1.6.0) cuadros negros o congelados
                    return [s for s, _, _ in (masterizar.revisar_cortes(ruta, log) or [])]
                except Exception as ex:
                    log("Aviso: no se pudo revisar la imagen de %s (%s)" % (os.path.basename(ruta), ex))
                    return []

            def girada():                                # (1.9.10) tomas boca abajo o de lado en el video YA terminado
                try:
                    import orientacion
                    de_lado[nombre] = []
                    return orientacion.revisar_video(ruta, log, lado=de_lado[nombre] if motor.rutas.mejora(3295) else None) or []
                except Exception as ex:
                    log("Aviso: no se pudo revisar si hay tomas al revés en %s (%s)" % (os.path.basename(ruta), ex))
                    return []

            def audio():                                 # (1.5.9) el oido: clics sueltos, huecos y saturacion
                try:
                    import oido
                    seg = list(oido.revisar_audio(ruta, log) or [])
                except Exception as ex:
                    log("Aviso: no se pudo revisar el audio de %s (%s)" % (os.path.basename(ruta), ex))
                    seg = []
                try:                                     # (mejora 2104) y lo que casi no suena (no solo el silencio digital)
                    seg += [a for a, _ in masterizar.tramos_callados(ruta, log)]
                except Exception:
                    pass
                return seg
            a_la_vez = 3
            try:                                         # PC humilde (modo liviano): en fila, como antes
                import rendimiento
                if rendimiento.liviano():
                    a_la_vez = 1
            except Exception:
                pass
            with ThreadPoolExecutor(a_la_vez, thread_name_prefix="revisar_final") as tres:
                if a_la_vez > 1:
                    f_img, f_gir = tres.submit(imagen), tres.submit(girada)
                    masterizar.masterizar(ruta, log, antes_de_reemplazar=lambda: (f_img.exception(), f_gir.exception()))
                else:                                    # en fila: primero el audio del archivo, como antes
                    masterizar.masterizar(ruta, log)
                    f_img, f_gir = tres.submit(imagen), tres.submit(girada)
                f_aud = tres.submit(audio)
                cortes, giradas, seg = f_img.result(), f_gir.result(), f_aud.result()
            if cortes or giradas:
                revisar_imagen[nombre] = sorted(set(cortes + [a for a, _, _ in giradas]))
            if giradas:
                al_reves[nombre] = giradas
            if seg:
                revisar_audio[nombre] = seg
            log("LISTO: %s ya está terminado en su carpeta." % os.path.basename(ruta))
            try:                                         # (1.9.40) si algo se corta despues, este ya no se repite
                motor.marcar_renderizado(nombre, ruta)
            except Exception:
                pass

        def recoger():
            """Manda a terminar los videos que ya salieron del render."""
            for j in jobs:
                if j["TimelineName"] in en_post:
                    continue
                if (p.GetRenderJobStatus(j["JobId"]) or {}).get("JobStatus") != "Complete":
                    continue
                ruta = os.path.join(j.get("TargetDir", ""), j.get("OutputFilename", ""))
                if os.path.exists(ruta) and os.path.getsize(ruta) > 0:
                    en_post[j["TimelineName"]] = post.submit(terminar, j["TimelineName"], ruta)

        def correr(cuales):
            """Renderiza esos trabajos y espera. False si DaVinci no pudo ni empezar. (mejora 2106) Si DaVinci se
            cierra solo a mitad, _tras_caida lo abre otra vez y renderiza lo que faltaba."""
            if caidas["n"]:                       # (mejora 2106) DaVinci reabierto: los trabajos tienen otro JobId
                ahora = {j["TimelineName"]: j["JobId"] for j in jobs}
                cuales = [ahora.get(nombre_de_id.get(x), x) for x in cuales]
            try:
                if not motor.render_directo(r, log):           # (22-dic, mejora 2635)
                    return _correr(cuales)
                import vigia_davinci
                with vigia_davinci.paciencia("render", DIRECTO_ESPERA_S):
                    return _correr(cuales)
            except _DavinciCayo as caida:
                return _tras_caida(caida, cuales)

        def _tras_caida(caida, cuales):
            """(mejora 2106) Resolve.exe se cerró solo a mitad del render: se dice (con quién ocupaba la tarjeta), se
            espera a que la tarjeta tenga sitio, se abre DaVinci con el proyecto (guardado antes del render:
            build_trailers y motor tras armar cada línea, revision_previa, «Renderizar lo editado») y se renderiza
            otra vez SOLO lo que no había terminado (su .mov roto se reescribe). Como mucho CAIDA_REAPERTURAS veces;
            a la siguiente caída, DavinciSeCerro con lo que hay que hacer (en vez de un error de la API)."""
            nonlocal r, p
            if motor.rutas.PARAR.is_set():
                log("Render detenido: lo pidió la persona.")
                raise motor.rutas.Detenido()
            ya_hechos.update(n for n in lanzados if estados.get(n) == "Complete")
            faltan = [j["TimelineName"] for j in jobs if j["JobId"] in cuales and j["TimelineName"] not in ya_hechos]
            quien, llena = _decir_caida(log, caida, faltan)
            if caidas["n"] >= CAIDA_REAPERTURAS:
                msg = "DaVinci se cerró solo a mitad del render %d veces%s. %s" % (
                    caidas["n"] + 1, " (la tarjeta de video estaba casi llena)" if llena else "",
                    QUE_HACER % (" (%s)" % quien if quien else ""))
                log("ERROR: " + msg)
                raise DavinciSeCerro(msg)
            caidas["n"] += 1
            _esperar_sitio(log, quien if llena else "")
            log("Abro DaVinci otra vez (%d de %d) con el proyecto del evento%s." % (
                caidas["n"], CAIDA_REAPERTURAS, " y renderizo lo que faltaba" if faltan else ""))
            try:
                motor._CONEXION["r"] = None       # la conexión de antes era del DaVinci caído: ni tocarla
                r = motor.conectar_resolve(log)
                pm = r.GetProjectManager()
                p = pm.GetCurrentProject()
                if proy_nombre and (p is None or p.GetName() != proy_nombre):
                    ev_n, ev_c = motor.proyecto_evento()
                    carpeta = (motor._PROYECTO_VIDEO.get("carpeta") if proy_nombre == motor._PROYECTO_VIDEO.get("nombre")
                               else ev_c if proy_nombre == ev_n else None)
                    p = motor.cargar_proyecto(pm, proy_nombre, carpeta) or p
                if p is None:
                    raise RuntimeError("DaVinci abrió sin proyecto")
                cola = {j.get("TimelineName"): j for j in p.GetRenderJobList() or []}
                sin_cola = [n for n in faltan if n not in cola]
                if sin_cola:                       # (no debería: la cola se guarda con el proyecto) se pone otra vez
                    lineas = {p.GetTimelineByIndex(i).GetName(): p.GetTimelineByIndex(i)
                              for i in range(1, p.GetTimelineCount() + 1)}
                    for n in sin_cola:
                        if n in lineas and motor.encolar_render(p, lineas[n], evento):
                            log("%s no estaba en la cola de render: lo pongo otra vez." % n)
                    cola = {j.get("TimelineName"): j for j in p.GetRenderJobList() or []}
                for j in jobs:                     # los trabajos siguen en la cola del proyecto guardado
                    if j["TimelineName"] in cola:
                        j.update(cola[j["TimelineName"]])
                        nombre_de_id[j["JobId"]] = j["TimelineName"]
                r.OpenPage("deliver")
            except motor.rutas.Detenido:
                raise
            except Exception as ex:
                msg = "DaVinci se cerró solo a mitad del render y no pude abrirlo otra vez (%s). %s" % (
                    ex, QUE_HACER % (" (%s)" % quien if quien else ""))
                log("ERROR: " + msg)
                raise DavinciSeCerro(msg)
            if not faltan:
                return True
            return correr([j["JobId"] for j in jobs if j["TimelineName"] in faltan])

        def _correr(cuales):
            """(5-dic) Con «Super Scale x2 Enhanced» encendido va por TANDAS (calidad.tandas): el Super Scale es del
            clip y lo comparten todas las líneas, así que cada línea se renderiza con las tomas como ELLA las necesita
            (la horizontal de 1080, punto por punto y a su velocidad de siempre; la vertical, con sus tomas agrandadas
            mejoradas)."""
            cuales = list(cuales)
            try:
                import calidad
                partes = calidad.tandas(p, [j for j in jobs if j["JobId"] in cuales], log)
            except Exception as ex:
                log("Aviso: no se pudo repartir el Super Scale por línea (%s): el render sale como está." % ex)
                partes = [(cuales, None)]
            alguno = False
            for ids_t, preparar in partes:
                if preparar is not None:
                    try:
                        preparar()
                    except Exception as ex:
                        log("Aviso: no se pudo preparar el Super Scale de esta tanda (%s)." % ex)
                alguno = _correr_tanda(ids_t) or alguno
            return alguno

        def _correr_tanda(cuales):
            """Renderiza esos trabajos y espera. False si DaVinci no pudo ni empezar."""
            try:                                  # (4-dic, revisión) los proxies lanzados tras un render anterior
                import editable                   # acaban antes: mientras se renderiza, solo DaVinci
                editable.esperar_adelanto(log)
            except Exception:
                pass
            # (mejora 2106) Resolve.exe vivo antes de cada llamada a la API (muerto, da huecos o se cuelga)
            pulso = _Pulso() if vigilar_caida else None
            ver = pulso.llamar if pulso is not None else (lambda f, hueco=False: f())
            for j in jobs:
                if j["JobId"] in cuales:          # lo de un render anterior de esta línea ya no vale
                    lanzados.add(j["TimelineName"])
                    estados.pop(j["TimelineName"], None)
                    ya_hechos.discard(j["TimelineName"])
            if not ver(lambda: p.StartRendering(cuales, False)):
                return False
            ultimo = ""
            # (1.8.0, auditoria) si el % no se mueve en RENDER_QUIETO_S, DaVinci se quedo pegado (NVENC, un clip roto):
            # se detiene y los trabajos sin terminar van por el reintento y, si siguen, por el reinicio de DaVinci
            visto, t_visto = -1.0, time.time()
            pesos = {}
            fases = []                               # (mejora 2631) en qué va cada trabajo
            tarjeta = {}                             # (9-dic) quién más usa la tarjeta: _vigilar_tarjeta
            # (2-dic, «si se traba y no responde en 10 o 20 segundos reinicia») además del tope largo, el VIGILANTE: si
            # en RENDER_TRABADO_S no sube el %, no crece el archivo Y DaVinci no usa procesador (< ¼ de núcleo) ni
            # disco (< 1 MB/s), está pegado de verdad (un render lento —Speed Warp, UltraNR— sí gasta procesador y
            # lee las tomas): se detiene ya y va por el reintento / reinicio de DaVinci de abajo
            try:
                import vigilante
                mir = vigilante.quieto_davinci()
            except Exception:
                vigilante, mir = None, None
            while ver(lambda: p.IsRenderingInProgress(), hueco=True):
                if motor.rutas.PARAR.is_set():       # (1.6.0) «Cancelar»: se detiene el render en DaVinci
                    ver(lambda: p.StopRendering())
                    log("Render detenido: lo pidió la persona.")
                    raise motor.rutas.Detenido()
                estado, total, crece = [], 0.0, False
                en_fondo, corriendo = False, False   # (mejora 2517) trabajos en la cola de render en segundo plano
                fases, antes = [], fases
                for j in jobs:
                    s = ver(lambda: p.GetRenderJobStatus(j["JobId"])) or {}
                    if s.get("JobStatus"):
                        estados[j["TimelineName"]] = s.get("JobStatus")
                    st_j = str(s.get("JobStatus") or "")
                    # (23-dic) sin respuesta no es una fase: DaVinci pegado al 40 % que a ratos contesta y a ratos no
                    # «cambiaba de fase» a cada paso y no se detenía nunca
                    fases.append(st_j or (antes[len(fases)] if len(fases) < len(antes) else ""))
                    corriendo = corriendo or st_j == "Rendering"
                    en_fondo = en_fondo or ("background" in st_j.lower() and "cancel" not in st_j.lower()
                                            and "fail" not in st_j.lower() and "complete" not in st_j.lower())
                    pct = float(s.get("CompletionPercentage", 0) or 0)
                    total += pct if s.get("JobStatus") != "Complete" else 100.0
                    estado.append("%s %s %d%%" % (motor.rutas.etiqueta_de(j["TimelineName"]), s.get("JobStatus", "?"), pct))
                    # (20-nov, MEDIDO) 7 camaras lentas seguidas con Speed Warp en el de 30 min: ~1 cuadro por segundo,
                    # mas de 5 min sin subir un 1 %, y se detenia un render que SI avanzaba. Ahora tambien cuenta que
                    # crezca el archivo que DaVinci esta escribiendo (solo el del trabajo en curso: el masterizado de
                    # uno ya terminado tambien reescribe su archivo).
                    if s.get("JobStatus") == "Rendering":
                        ruta_j = os.path.join(j.get("TargetDir", ""), j.get("OutputFilename", ""))
                        try:
                            tam_j = os.path.getsize(ruta_j)
                        except OSError:
                            tam_j = None
                        if tam_j is not None:
                            crece = crece or (ruta_j in pesos and tam_j != pesos[ruta_j])
                            pesos[ruta_j] = tam_j
                linea = " | ".join(estado)
                if linea != ultimo:
                    log("%5.0f s  %s" % (time.time() - t0, linea))
                    ultimo = linea
                if progreso:
                    progreso(int(total / len(jobs)), "Renderizando")
                # (mejora 2517) esperando a que el render en segundo plano tome el siguiente: más plazo
                trabado_s = (RENDER_COLA_FONDO_S if en_fondo and not corriendo and _mejora(2517)
                             else RENDER_TRABADO_S)
                # (22-dic, mejora 2631; VISTO en el render del XV 19-dic: 31 s en la cola del segundo plano, el trabajo pasó
                # a «Rendering 0%» y en ese mismo segundo el plazo bajó de 180 a 20 s: lo cortó justo cuando empezaba y
                # dijo «falló en 3 de 3») cambiar de fase también es avanzar
                if total > visto + 0.01 or crece or (fases != antes and _mejora(2631)):
                    visto, t_visto = max(visto, total), time.time()
                elif time.time() - t_visto > RENDER_QUIETO_S or (
                        mir is not None and time.time() - t_visto > trabado_s
                        and mir.quieto() >= trabado_s):
                    q = time.time() - t_visto
                    log("El render lleva %.0f s sin avanzar: lo detengo y lo intento otra vez." % q)
                    if vigilante is not None:
                        vigilante.REINICIOS.append((time.time(), "render", "%.0f s sin avanzar" % q))
                        vigilante.anotar("VIGILANTE: el render de DaVinci no avanzó en %.0f s (ni %%, ni archivo, ni "
                                         "procesador): lo reinicio y sigue con lo que faltaba." % q)
                    for _ in range(4):               # (1.8.7) con la tarjeta llena la primera orden no siempre llega
                        ver(lambda: p.StopRendering())
                        time.sleep(4)
                        if not ver(lambda: p.IsRenderingInProgress(), hueco=True):
                            break
                    break
                _vigilar_tarjeta(tarjeta, log)
                time.sleep(RENDER_MIRAR_S)
            if pulso is not None:                    # (mejora 2106) cómo quedó cada uno (el último pudo acabar entre
                for j in jobs:                       # dos miradas): lo terminado antes de una caída no se repite
                    st = (ver(lambda: p.GetRenderJobStatus(j["JobId"])) or {}).get("JobStatus") if j["JobId"] in cuales else None
                    if st:
                        estados[j["TimelineName"]] = st
            # (4-dic, la persona: «cuando esté renderizando... que solo trabaje el renderizado») cada video se termina
            # (masterizado, revisiones) DESPUÉS de todo el render, no mientras DaVinci hace el siguiente
            return True

        def fallados():
            return [j for j in jobs if j["TimelineName"] not in ya_hechos       # (mejora 2106) ya salió antes de caer
                    and (p.GetRenderJobStatus(j["JobId"]) or {}).get("JobStatus") != "Complete"]
        _solo_render(log)                         # (4-dic) mientras se renderiza, solo DaVinci
        # (8-dic noche, mejora 85, la persona: «aplica el 85»; VISTO: 5 videos cortos 12 min DESPUÉS del de 15 min,
        # solos ~4,5) primero los cortos y al final los largos (>= LARGO_CUADROS), en dos órdenes de render: los cortos
        # salen con DaVinci recién abierto y están listos aunque el largo falle. Cada grupo anota lo que tardó.
        grupos = [ids]
        try:
            import mejoras
            if mejoras.activa(85):
                cortos = [j for j in jobs if _cuadros_trabajo(j) < LARGO_CUADROS]
                largos = sorted((j for j in jobs if _cuadros_trabajo(j) >= LARGO_CUADROS), key=_cuadros_trabajo)
                if cortos and largos:
                    grupos = [[j["JobId"] for j in cortos], [j["JobId"] for j in largos]]
                    log("Render en dos partes: primero %d corto(s) (%s) y al final %d largo(s) (%s)." % (
                        len(cortos), ", ".join(motor.rutas.etiqueta_de(j["TimelineName"]) for j in cortos),
                        len(largos), ", ".join(motor.rutas.etiqueta_de(j["TimelineName"]) for j in largos)))
        except Exception as ex:
            log("Aviso: no se pudo ordenar el render (cortos primero): %s" % ex)
            grupos = [ids]
        empezo = False
        for k, grupo in enumerate(grupos):
            t_g = time.time()
            empezo = correr(grupo) or empezo
            if len(grupos) > 1:
                log("Render de los %s: %.0f s." % ("cortos" if k == 0 else "largos", time.time() - t_g))
        if not empezo:
            log("ERROR: Resolve no pudo iniciar el render.")
            return []
        # (18-nov, la persona: «hay un error, no me está dando los videos renderizados») Los 4 trabajos dieron «Failed»
        # en 16 s y el programa siguio como si nada, sin videos. En el registro de DaVinci: «NVENC ... Internal Error,
        # Nvidia codec cannot be initialized». MEDIDO: dentro de una sesion de DaVinci, despues de renderizar UNA vez
        # con un codificador del procesador (H265), el de la tarjeta (H265_NVIDIA / H264_NVIDIA) ya no abre mas, con
        # ningun ajuste; cerrando y abriendo DaVinci vuelve a funcionar. Por eso: NUNCA se cambia de codificador desde
        # el programa; si el render falla se reintenta y, si sigue, se reinicia DaVinci y se renderiza otra vez.
        mal = fallados()
        # (26-nov, VISTO en un equipo recien instalado) los 2 trabajos «Failed 4 %» y NO era el codificador: a DaVinci
        # le faltaba la fuente del credito de la intro (LEMON MILK Light) y Fusion no podia procesar esa composicion.
        # El programa reintento, reinicio DaVinci y volvio a fallar (110 s perdidos) diciendo «el codificador no
        # responde». Ahora se LEE el motivo en el registro de DaVinci: si falta una fuente se instala (las del programa)
        # y se va directo a reiniciar DaVinci (solo ve las fuentes nuevas al abrir); reintentar igual no arregla nada.
        motivo, faltan_fuentes = _motivo_fallo(t0) if mal else ("", [])
        puestas = 0
        if mal and faltan_fuentes:
            log("El render falló porque a DaVinci le falta una fuente de los títulos: %s." % ", ".join(faltan_fuentes))
            try:
                puestas = motor.instalar_fuentes(log)
            except Exception:
                puestas = 0
            if not puestas:
                log("AVISO: esa fuente no viene con el programa: instálala en el equipo y pulsa «Renderizar lo editado».")
        elif mal:
            log("El render falló en %d de %d (%s)%s: reintento en unos segundos…" % (
                len(mal), len(jobs), ", ".join(motor.rutas.etiqueta_de(j["TimelineName"]) for j in mal),
                " — DaVinci dice: %s" % motivo if motivo else ""))
            time.sleep(10)
            try:                                      # (27-dic, 3120) si no pudo con una toma firme, otra en su sitio antes de repetir
                import tomas_firmes
                tomas_firmes.quitar_mala(p, motivo, log)
            except Exception as ex:
                log("Aviso: la toma que DaVinci no pudo leer sigue igual (%s)" % ex)
            correr([j["JobId"] for j in mal])
            mal = fallados()
        if mal and faltan_fuentes and not puestas:
            pass                                      # reiniciar no pone la fuente: se informa abajo como «Failed»
        elif mal:
            log("%s: cierro y abro DaVinci y renderizo otra vez (el proyecto queda guardado)…" % (
                "DaVinci tiene que abrir de nuevo para ver la fuente" if faltan_fuentes
                else "El codificador de video de DaVinci no responde"))
            nombres = {j["TimelineName"] for j in mal}
            try:
                _reiniciar_davinci(r, p, log)
                r = motor.conectar_resolve(log)
                p = r.GetProjectManager().GetCurrentProject()
                cola = {j.get("TimelineName"): j for j in p.GetRenderJobList() or []}
                for j in jobs:                           # los trabajos siguen en la cola del proyecto guardado
                    if j["TimelineName"] in cola:
                        j.update(cola[j["TimelineName"]])
                r.OpenPage("deliver")
                correr([j["JobId"] for j in jobs if j["TimelineName"] in nombres])
            except (motor.rutas.Detenido, DavinciSeCerro):
                raise
            except Exception as ex:
                log("Aviso: no pude reiniciar DaVinci para renderizar (%s). Ciérralo, ábrelo y pulsa «Renderizar lo "
                    "editado»." % ex)
        log("Fin del render en %.0f s" % (time.time() - t0))
        _calentar_vista(log)                      # (mejora 2545) el motor de la revisión, listo mientras se masteriza
        try:                                      # (4-dic) ya sin render: los proxies a la vez que se termina cada video
            import editable
            editable.adelantar(p, log, ya_sin_render=True)
        except Exception as ex:
            log("Aviso: los proxies se haran despues (%s)" % ex)
        res = []
        for j in jobs:
            s = p.GetRenderJobStatus(j["JobId"]) or {}
            if j["TimelineName"] in ya_hechos:       # (mejora 2106) salió antes de que DaVinci se cerrara solo
                s = dict(s, JobStatus="Complete")
            ruta = os.path.join(j.get("TargetDir", ""), j.get("OutputFilename", ""))
            tam = os.path.getsize(ruta) / 1e6 if os.path.exists(ruta) else 0
            ok = s.get("JobStatus") == "Complete" and tam > 0
            log("%s: %s  %s (%.0f MB)" % (j["TimelineName"], s.get("JobStatus"), ruta, tam))
            if s.get("JobStatus") == "Complete" and not os.path.exists(ruta):
                _sin_archivo(ruta, log)              # (18-dic) DaVinci lo hizo y ya no está: decir qué pasó
            res.append((j["TimelineName"], ok, ruta))
        # DaVinci queda en Edicion con la linea del evento abierta: lista para retocar lo que no guste
        abierta = motor.dejar_editable(r, p, evento, [motor.rutas.etiqueta_de(j["TimelineName"]) for j in jobs])
        if abierta:
            log("En DaVinci queda abierta y editable: %s" % abierta)
    # lo que faltara por terminar (el ultimo video suele estar en eso) y, ya sin render, la IA de vista mira cada uno
    # (4-dic, la persona: «aprovecha la cpu»; revisión con agentes: tras el render cada video se terminaba de a uno
    # —masterizar son pasadas de ffmpeg de UN núcleo, ~2 min el de 30 min— con 25 de 28 hilos libres) ya sin render,
    # lo que falta se termina A LA VEZ (los más largos primero); mientras DaVinci renderiza sigue de a uno, como antes
    try:
        import rendimiento
        varios = rendimiento.a_la_vez(1, 3, 0.2)
    except Exception:
        varios = 1
    if varios > 1:
        faltan = [(nombre, ruta) for nombre, ok, ruta in res if ok and nombre not in en_post]
        if len(faltan) > 1:
            despues = ThreadPoolExecutor(varios, thread_name_prefix="terminar")
            for nombre, ruta in sorted(faltan, key=lambda nr: -(os.path.getsize(nr[1]) if os.path.exists(nr[1]) else 0)):
                en_post[nombre] = despues.submit(terminar, nombre, ruta)
            despues.shutdown(wait=False)
    for k, (nombre, ok, ruta) in enumerate(res, 1):
        if not ok:
            continue
        if progreso:
            progreso(100, "Terminando el audio %d de %d" % (k, len(res)))
        try:
            if nombre not in en_post:
                en_post[nombre] = post.submit(terminar, nombre, ruta)
            en_post[nombre].result()
        except Exception as ex:
            log("Aviso: no se pudo terminar %s (%s)" % (os.path.basename(ruta), ex))
    # (1.9.10, la persona: «hay tomas verticales que se ponen boca abajo... que nunca pase») Lo que el video YA terminado
    # enseña boca abajo se gira en la línea y ese video se renderiza otra vez, sin preguntar. Si después de girarlo
    # sigue saliendo al revés (la medida se equivocó), se deja como estaba. De lado (90) no se toca: solo se marca.
    if any(g == 180 for t in al_reves.values() for _, _, g in t) and not motor.rutas.PARAR.is_set():
        try:
            _corregir_al_reves(log, jobs, {n_: ru_ for n_, ok_, ru_ in res if ok_}, al_reves, revisar_imagen, correr, terminar, evento)
        except (motor.rutas.Detenido, DavinciSeCerro):
            raise
        except Exception as ex:
            log("Aviso: no pude girar sola la toma al revés (%s): queda marcada en la línea." % ex)
    if any(de_lado.values()) and not motor.rutas.PARAR.is_set():
        _avisar_de_lado(log, jobs, {n_: ru_ for n_, ok_, ru_ in res if ok_}, de_lado, revisar_imagen)
    post.shutdown(wait=True)
    hechos = [(nombre, ruta) for nombre, ok, ruta in res if ok]
    if not hechos:
        _soltar_vista()
    if hechos:
        # (1.5.7) la IA local mira los videos finales. (18-nov, medido en la boda: 4 min 13 s, y despues 4 min 56 s de
        # plantillas .drp, una detras de otra) Ahora va EN SEGUNDO PLANO: la IA usa la GPU y las plantillas DaVinci y
        # el disco; sus marcadores rojos los pone poner_revision_ia() cuando termina (motor lo llama al final).
        # (19-nov) lo que la IA ya vio bien al analizar no se vuelve a preguntar (se lee de la linea aqui, con DaVinci)
        vistos = {}
        try:
            import revision_ia
            ini = {j["TimelineName"]: int(j.get("MarkIn") or 0) for j in jobs}
            por_nombre = dict(hechos)
            with motor.CANDADO:
                pv = motor.conectar_resolve(log, quedarse=True).GetProjectManager().GetCurrentProject()
                for i in range(1, pv.GetTimelineCount() + 1):
                    tl = pv.GetTimelineByIndex(i)
                    if tl.GetName() in por_nombre:
                        vistos[por_nombre[tl.GetName()]] = revision_ia.tramos_vistos(tl, ini.get(tl.GetName()) or None)
        except Exception as ex:
            log("Aviso: la revision con IA mirara todo (%s)" % ex)

        def revisar_ia(lista=list(hechos)):
            import revision_ia
            try:
                malos = revision_ia.revisar_varios([r for _, r in lista], log, vistos)
            finally:
                _soltar_vista()                   # (mejora 2545) el motor calentado al acabar el render
            return {nombre: malos[ruta] for nombre, ruta in lista if malos.get(ruta)}
        from concurrent.futures import ThreadPoolExecutor as _TP
        _ia = _TP(1, thread_name_prefix="revision_ia")
        _PENDIENTE["revision"] = (_ia.submit(revisar_ia), {j["TimelineName"]: int(j.get("MarkIn") or 0) for j in jobs})
        _ia.shutdown(wait=False)
        log("Revisando con IA los %d videos en segundo plano (mientras se hacen los proxies y las plantillas)." % len(hechos))
    if revisar or revisar_audio or revisar_imagen:       # marcadores en la linea de DaVinci, para corregir a mano
        try:
            import revision_ia
            with motor.CANDADO:
                p = motor.conectar_resolve(log).GetProjectManager().GetCurrentProject()
                desde = {j["TimelineName"]: int(j.get("MarkIn") or 0) for j in jobs}
                for i in range(1, p.GetTimelineCount() + 1):
                    tl = p.GetTimelineByIndex(i)
                    inicio = desde.get(tl.GetName()) or tl.GetStartFrame()
                    if tl.GetName() in revisar:
                        n = revision_ia.marcar(tl, revisar[tl.GetName()], inicio - tl.GetStartFrame())
                        log("%s: %d marcadores rojos «REVISAR (IA)» en la linea." % (tl.GetName(), n))
                    if tl.GetName() in revisar_audio:
                        n = revision_ia.marcar(tl, revisar_audio[tl.GetName()], inicio - tl.GetStartFrame(),
                                               revision_ia.COLOR_AUDIO, revision_ia.MARCA_AUDIO, revision_ia.NOTA_AUDIO)
                        log("%s: %d marcadores amarillos «REVISAR (AUDIO)» en la linea." % (tl.GetName(), n))
                    if tl.GetName() in revisar_imagen:
                        n = revision_ia.marcar(tl, revisar_imagen[tl.GetName()], inicio - tl.GetStartFrame(),
                                               revision_ia.COLOR_IMAGEN, revision_ia.MARCA_IMAGEN, revision_ia.NOTA_IMAGEN)
                        log("%s: %d marcadores morados «REVISAR (IMAGEN)» en la linea." % (tl.GetName(), n))
        except Exception as ex:
            log("Aviso: no se pudieron poner los marcadores de revision (%s)" % ex)
    hechos = {nombre: ruta for nombre, ok, ruta in res if ok}
    if hechos and not SOLO_VIDEOS:                       # (1.6.0) capitulos para YouTube junto a cada video
        try:
            import capitulos
            with motor.CANDADO:
                p = motor.conectar_resolve(log).GetProjectManager().GetCurrentProject()
                desde = {j["TimelineName"]: int(j.get("MarkIn") or 0) for j in jobs}
                for i in range(1, p.GetTimelineCount() + 1):
                    tl = p.GetTimelineByIndex(i)
                    if tl.GetName() in hechos:
                        capitulos.escribir(tl, desde.get(tl.GetName()) or tl.GetStartFrame(), hechos[tl.GetName()], log)
        except Exception as ex:
            log("Aviso: no se pudieron escribir los capítulos para YouTube (%s)" % ex)
        # (7-dic, la persona: «al terminar un proyecto solo los videos terminados dame») sin «- PORTADA.jpg» junto a
        # cada video (5-dic, portada.py): en VIDEO TERMINADO quedan solo los videos. SOLO_VIDEOS = False lo vuelve a poner
        if not SOLO_VIDEOS:
            try:                                         # (5-dic) y su portada (sin DaVinci: solo ffmpeg, ~2 s c/u)
                import portada
                portada.hacer_todas(list(hechos.values()), log)
            except Exception as ex:
                log("Aviso: no se pudieron hacer las portadas (%s)" % ex)
    return res


_PENDIENTE = {}


def poner_revision_ia(log=print, progreso=None):
    """Espera la revision con IA que dejo en marcha renderizar() y pone sus marcadores rojos «REVISAR (IA)» en las
    lineas. Devuelve cuantas lineas marco (0 si no habia nada pendiente)."""
    pend = _PENDIENTE.pop("revision", None)
    if not pend:
        return 0
    fut, desde = pend
    if progreso and not fut.done():
        progreso(99, "Terminando la revisión con IA")
    try:
        # (1.8.0, auditoria) con tope y oyendo «Cancelar»: si Ollama se cuelga, el evento no se queda en «99 %» para siempre
        import concurrent.futures as _cf
        t_lim = time.time() + 900
        while True:
            if motor.rutas.PARAR.is_set():
                raise motor.rutas.Detenido()
            try:
                revisar = fut.result(timeout=2)
                break
            except _cf.TimeoutError:
                if time.time() > t_lim:
                    log("Aviso: la revisión con IA tardó más de 15 min: sigo sin sus marcas.")
                    return 0
    except motor.rutas.Detenido:
        raise
    except Exception as ex:
        log("Aviso: no se pudo revisar con IA (%s)" % ex)
        return 0
    if not revisar:
        return 0
    try:
        import revision_ia
        with motor.CANDADO:
            # quedarse: tras «Renderizar lo editado» se marca la linea del proyecto del video, sin cambiar de proyecto
            p = motor.conectar_resolve(log, quedarse=True).GetProjectManager().GetCurrentProject()
            pendientes = {}
            for i in range(1, p.GetTimelineCount() + 1):
                tl = p.GetTimelineByIndex(i)
                if tl.GetName() in revisar:
                    inicio = desde.get(tl.GetName()) or tl.GetStartFrame()
                    n = revision_ia.marcar(tl, revisar[tl.GetName()], inicio - tl.GetStartFrame())
                    log("%s: %d marcadores rojos «REVISAR (IA)» en la linea." % (tl.GetName(), n))
                    pendientes[tl.GetName()] = [inicio - tl.GetStartFrame(), list(revisar[tl.GetName()])]
            if motor.es_proyecto_de_trabajo(p.GetName()) and pendientes:     # (1.9.39) o el del evento
                # (19-nov) los proyectos por video ya estaban hechos: cada uno los recibe al abrirse
                # (motor.abrir_proyecto_video)
                with motor._CANDADO_ESTADO:
                    est = motor.leer_estado()
                    est["marcas_ia"] = dict(est.get("marcas_ia") or {}, **pendientes)
                    motor.guardar_estado(est)
    except Exception as ex:
        log("Aviso: no se pudieron poner los marcadores de la revision con IA (%s)" % ex)
    return len(revisar)


if __name__ == "__main__":
    def _log(m):
        print(time.strftime("%H:%M:%S  ") + str(m), flush=True)
    res = renderizar(_log, sys.argv[1] if len(sys.argv) > 1 else None)
    sys.exit(0 if res and all(ok for _, ok, _ in res) else 1)

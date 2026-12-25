# -*- coding: utf-8 -*-
"""
tareas.py - Trabajos sin ventana que llama el instalador (o la compilacion) con
    TrailerAutomatico.exe --tarea <instalar|verificar> <archivo_estado.txt>

El archivo de estado recibe lineas "PROGRESO|n|texto" y termina con "OK|texto" o "ERROR|texto"; el instalador
lo va leyendo (mismo patron que CineCaptions).

  instalar          carpetas de trabajo, musica/SFX guardados aparte, fuentes, DCTL/LUT de color, datos de la version anterior,
                    y (Windows) la tarea programada de actualizaciones
  cuanto_ias, poner_ias [carpeta]   las IA que vienen con el instalador (paquete_ia.py; el contrato, en compilar/CONTRATO_IAS.md)
  verificar         autoprueba: librerias, recursos, firma de actualizaciones, ffmpeg y el scripting de DaVinci (sin abrirlo)
  actualizar_fondo  actualizaciones con el programa cerrado (tarea programada de Windows / servicio de la Mac)
  instalar_dmg      Mac: reemplaza la app instalada con la del .dmg que se le pasa (lo mismo que hace una actualizacion)
"""
import os
import sys
import shutil
import subprocess
import time
import traceback

import rutas


class Estado:
    def __init__(self, ruta):
        self.ruta = ruta
        if ruta:
            open(ruta, "w", encoding="utf-8").close()

    def _escribir(self, linea):
        if self.ruta:
            # (1.6.0) el instalador lo lee cada 250 ms: si justo lo tiene abierto, Windows no deja escribir
            # («Permission denied», 13-nov). Se reintenta un rato; si ni asi, la tarea sigue (no se cae por esto).
            for _ in range(60):
                try:
                    with open(self.ruta, "a", encoding="utf-8") as f:
                        f.write(linea + "\n")
                    return
                except PermissionError:
                    time.sleep(0.05)
        else:
            print(linea, flush=True)

    def progreso(self, n, texto):
        self._escribir("PROGRESO|%d|%s" % (n, texto))

    def linea(self, *campos):
        """Una línea de campos separados por «|» (las IA del instalador: compilar/CONTRATO_IAS.md)."""
        self._escribir("|".join(" ".join(str(c).replace("|", "/").split()) for c in campos))

    def fin(self, ok, texto):
        self._escribir("%s|%s" % ("OK" if ok else "ERROR", texto))

    def parar(self):
        """(24-dic) ¿Cerró la persona la ventana del instalador? (deja un archivo: así la mudanza para en un punto bueno)"""
        return bool(self.ruta) and os.path.exists(self.ruta + ".parar")


def instalar(est):
    import motor
    est.progreso(10, "Creando las carpetas de trabajo")
    rutas.crear_carpetas()                         # por dentro (1.5.7): a la vista solo los EVENTO TERMINADO
    notas = []
    n_a = rutas.pasar_adentro(notas.append)        # lo que habia a la vista en la carpeta de trabajo de antes
    est.progreso(20, "Guardando la musica, los SFX y las plantillas aparte")
    n_p = rutas.guardar_protegidos(lambda m: None)
    est.progreso(35, "Instalando las fuentes de los titulos")
    n_f = motor.instalar_fuentes(lambda m: None)
    est.progreso(60, "Instalando el color y la reduccion de ruido en DaVinci")
    n_l = 0
    try:
        os.makedirs(rutas.DIR_LUT_MCP, exist_ok=True)
        for f in os.listdir(rutas.DCTL):
            if not f.lower().endswith((".cube", ".dctl")):      # ni desktop.ini ni .cf (icono de la carpeta)
                continue
            o, d = os.path.join(rutas.DCTL, f), os.path.join(rutas.DIR_LUT_MCP, f)
            if not os.path.exists(d) or os.path.getsize(d) != os.path.getsize(o):
                shutil.copy2(o, d)
                n_l += 1
    except Exception as ex:
        est.progreso(70, "Aviso: no se pudo escribir en la carpeta de LUT de DaVinci (%s)" % ex)
    est.progreso(85, "Trayendo los analisis anteriores")
    n_m = rutas.migrar_datos()
    n_t = ""
    if rutas.ES_MAC:                               # la carpeta compartida sirve a cualquier usuario de la Mac
        for raiz, carpetas, _ in os.walk(rutas.PROTEGIDOS):
            for d in [raiz] + [os.path.join(raiz, c) for c in carpetas]:
                try:
                    os.chmod(d, 0o777)
                except OSError:
                    pass
            break
    if rutas.CONGELADO and (rutas.ES_WIN or rutas.ES_MAC):
        est.progreso(92, "Programando las actualizaciones automaticas")
        try:
            import actualizar_fondo
            n_t = " · actualizaciones: " + actualizar_fondo.asegurar_programada()
        except Exception as ex:                    # el programa la vuelve a intentar al abrirse
            n_t = " · aviso: sin tarea de actualizaciones (%s)" % str(ex)[:160]
    texto = "Listo: carpeta %s · %d de musica guardados · %d fuentes · %d archivos de color · %d datos%s%s" % (
        rutas.BASE, n_p, n_f, n_l, n_m, n_t,
        (" · %d de antes pasados a su sitio (%s)" % (n_a, "; ".join(notas))) if n_a or notas else "")
    try:
        import registro                            # main() ya lo preparo: queda en registro.log para revisar
        registro.info("Instalacion: " + texto)
    except Exception:
        pass
    try:                                           # hecho para esta version (ver primer_arranque)
        os.makedirs(rutas.DATOS, exist_ok=True)
        with open(MARCA_INSTALADO, "w", encoding="utf-8") as f:
            f.write(rutas.version())
    except OSError:
        pass
    est.fin(True, texto)


MARCA_INSTALADO = os.path.join(rutas.DATOS, "instalado.txt")


def primer_arranque():
    """Mac: el programa se arrastra a Aplicaciones (no hay instalador que pida contrasena), asi que lo que hacia el .pkg lo
    hace el programa al abrirse: una vez por version, las tareas de instalar() (carpetas, musica guardada aparte, fuentes,
    color en DaVinci); siempre, el servicio de actualizaciones del usuario. Corre en un hilo. Devuelve un texto para el registro."""
    if not (rutas.ES_MAC and rutas.CONGELADO):
        return "no aplica"
    try:
        with open(MARCA_INSTALADO, encoding="utf-8") as f:
            hecho = f.read().strip()
    except OSError:
        hecho = ""
    if hecho != rutas.version():
        ruta = os.path.join(rutas.DATOS, "instalacion.txt")
        os.makedirs(rutas.DATOS, exist_ok=True)
        instalar(Estado(ruta))
        try:
            with open(ruta, encoding="utf-8") as f:
                return "primer arranque de la %s: %s" % (rutas.version(), f.read().strip().splitlines()[-1])
        except (OSError, IndexError):
            return "primer arranque de la %s" % rutas.version()
    import actualizar_fondo
    return "actualizaciones: " + actualizar_fondo.asegurar_programada()


def verificar(est):
    fallas = []

    def prueba(nombre, fn):
        try:
            r = fn()
            if r is False:
                fallas.append(nombre)
        except Exception as ex:
            fallas.append("%s (%s)" % (nombre, ex))
    est.progreso(10, "Librerias")
    prueba("PySide6", lambda: __import__("PySide6.QtWidgets"))
    prueba("numpy", lambda: __import__("numpy"))
    prueba("Pillow", lambda: __import__("PIL.Image"))
    # (4-dic) los que la Mac NO traia (caras, vertical, ritmo, estabilizador, recorte de persona y el grado de 2 nodos)
    prueba("onnxruntime", lambda: __import__("onnxruntime").get_available_providers())
    prueba("OpenCV", lambda: __import__("cv2").__version__)
    prueba("zstd", lambda: __import__("drx_nodos")._zstd())
    # (5-dic) las redes ABIERTAS de verdad: el instalado las importaba sin su libreria y ninguna foto se leia (ojos
    # cerrados, sonrisa, mirada: gestos.py y, desde el 25-dic, malla_cara.py en vez de MediaPipe)
    prueba("ojos y sonrisa de las fotos", _probar_gestos)
    for m in ("motor", "analizar_material", "renderizar", "masterizar", "mezcla", "ritmo", "ruido", "sfx", "indexar",
              "escenas_ia", "actualizaciones", "actualizar_fondo"):
        prueba(m, lambda m=m: __import__(m))
    est.progreso(40, "Recursos")
    for r in ("build_trailers.py", "perfiles_evento.json", "LEEME.txt", "version.txt"):
        prueba(r, lambda r=r: os.path.exists(rutas.codigo(r) if r.endswith(".py") else os.path.join(rutas.CONFIG_PROG, r)))
    prueba("plantillas .drp", lambda: os.path.exists(rutas.PLANTILLAS_DRP))
    if os.environ.get("TRAILER_SIN_MUSICA") != "1":         # el instalador publico (actualizacion) no la trae
        prueba("musica y SFX", lambda: len(os.listdir(rutas.AUDIO)) >= 15)
    prueba("fuentes", lambda: len(os.listdir(rutas.FUENTES)) >= 5)
    prueba("firma de actualizaciones", lambda: _probar_firma())
    prueba("DCTL", lambda: any(f.endswith(".dctl") for f in os.listdir(rutas.DCTL)))
    est.progreso(60, "ffmpeg")
    if rutas.CONGELADO:          # (4-dic) el SUYO: en la Mac de GitHub el de Homebrew hacia pasar la prueba sin el propio
        prueba("ffmpeg propio", lambda: all(os.path.isfile(os.path.join(rutas.PROGRAMA, "ffmpeg", b + (".exe" if rutas.ES_WIN else "")))
                                            for b in ("ffmpeg", "ffprobe")))
    prueba("ffmpeg",lambda: subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=30,
                                            creationflags=rutas.SIN_VENTANA).returncode == 0)
    prueba("ffprobe", lambda: subprocess.run(["ffprobe", "-version"], capture_output=True, timeout=30,
                                             creationflags=rutas.SIN_VENTANA).returncode == 0)
    est.progreso(80, "Scripting de DaVinci")
    if os.path.exists(rutas.SCRIPT_LIB):
        import motor
        prueba("DaVinciResolveScript", lambda: motor._dvr() is not None)
    if fallas:
        est.fin(False, "Fallan: " + ", ".join(fallas))
    else:
        est.fin(True, "Autoprueba completa")
    return not fallas


def probar_davinci(est):
    """(1.9.27) --tarea davinci: donde esta DaVinci, si carga su conexion y si contesta (DaVinci ya abierto; no lo abre
    ni toca ningun proyecto). Para el cliente al que no le conectaba y para probar el .exe compilado."""
    import motor
    est.progreso(10, "Buscando DaVinci")
    lib = rutas.buscar_davinci()
    est.progreso(30, "fusionscript: %s · abrir: %s" % (lib or "NO", rutas.RESOLVE_APP))
    if not lib:
        est.fin(False, "No encuentro fusionscript.dll en: %s" % (", ".join(rutas.carpetas_davinci()) or "-"))
        return False
    dvr = motor._dvr()
    est.progreso(60, "Conexion cargada; DaVinci abierto: %s" % motor.resolve_abierto())
    r = dvr.scriptapp("Resolve")
    if r is None or r.GetProjectManager() is None:
        est.fin(False, "DaVinci no contesta (¿abierto? ¿Preferencias > Sistema > General > Scripting externo = Local?)")
        return False
    est.fin(True, "DaVinci %s contesta · %s" % (r.GetVersionString(), os.path.dirname(lib)))
    return True


def _probar_gestos():
    import gestos
    if gestos.disponible():
        return True
    raise RuntimeError(gestos.ULTIMO_ERROR or "no arranca")


def _probar_firma():
    """La verificacion Ed25519 del programa funciona (si fallara, no aceptaria ninguna actualizacion)."""
    import firma_ed25519
    k = firma_ed25519.nueva_privada()
    s = firma_ed25519.firmar(k, b"trailer")
    return firma_ed25519.verificar(firma_ed25519.publica(k), b"trailer", s) and \
        not firma_ed25519.verificar(firma_ed25519.publica(k), b"trailer!", s)


def correr(nombre, archivo, extra=None):
    if extra is None and "--tarea" in sys.argv:     # lo que va detrás del estado (la carpeta de las piezas de las IA)
        extra = (sys.argv[sys.argv.index("--tarea") + 3:] + [None])[0]
    if nombre == "actualizar_fondo":
        import actualizar_fondo
        return actualizar_fondo.correr()
    if nombre == "instalar_dmg":                    # Mac: instala la version de ese .dmg (lo usa la prueba de arrastrar)
        import actualizar_fondo
        try:
            actualizar_fondo._instalar_mac(archivo, reabrir=False)
            return 0
        except Exception as ex:
            print("ERROR|%s" % ex, flush=True)
            return 1
    if nombre == "material_prueba":                 # un evento de mentira para la prueba de arrastre (prueba_arrastre.py)
        import prueba_arrastre
        try:
            prueba_arrastre.crear_material(archivo, lambda m: None)
            return 0
        except Exception as ex:
            with open(os.path.join(archivo, "error.txt"), "w", encoding="utf-8") as f:
                f.write("%s\n%s" % (ex, traceback.format_exc()))
            return 1
    est = Estado(archivo)
    try:
        if nombre == "mudar":                       # (24-dic) lo de la instalación anterior, a la carpeta elegida
            import mudanza
            try:
                aqui = os.path.join(rutas.CASA or "", "Programa")
                n = mudanza.traer_recursos(os.environ.get("TRAILER_PROGRAMA_VIEJO"), aqui) if rutas.CASA else 0
                est.fin(True, "Listo: %s%s" % (mudanza.mudar(est, os.environ.get("TRAILER_CASA_VIEJA") or None,
                                                             os.environ.get("TRAILER_PROGRAMA_VIEJO") or None),
                                               " · %d archivos de música, efectos y plantillas que ya tenías" % n if n else ""))
            except mudanza.NoCabe as ex:
                est.fin(False, str(ex))
                return 1
        elif nombre == "quitar_viejo":              # con todo ya en su sitio: el programa de antes
            import mudanza
            viejo = os.environ.get("TRAILER_PROGRAMA_VIEJO") or ""
            hecho = bool(rutas.CASA) and mudanza.quitar_programa(viejo, os.path.join(rutas.CASA, "Programa"))
            est.fin(True, ("Listo: se quitó el programa de %s" if hecho else "Listo: lo de %s se queda (ocupado o no hacía falta)") % viejo)
        elif nombre == "cuanto":                    # cuánto ocupa lo que pasaría (lo pregunta el instalador antes de empezar)
            import mudanza
            est.fin(True, "%d|%d" % mudanza.cuanto(os.environ.get("TRAILER_CASA_VIEJA") or None))
        elif nombre in ("cuanto_ias", "poner_ias"):  # (25-dic) las IA que vienen con el instalador
            import paquete_ia
            return paquete_ia.tarea(nombre, est, extra)
        elif nombre == "instalar":
            instalar(est)
        elif nombre == "verificar":
            return 0 if verificar(est) else 1
        elif nombre == "davinci":
            return 0 if probar_davinci(est) else 1
        else:
            est.fin(False, "Tarea desconocida: %s" % nombre)
            return 2
    except Exception as ex:
        est.fin(False, "%s | %s" % (ex, traceback.format_exc().replace("\n", " · ")[-600:]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(correr(*(sys.argv[1:4] + [None, None])[:3]))

# -*- coding: utf-8 -*-
"""
preajuste.py - (1.9.28, 1-dic, la persona: «Full HD 1080p, siempre H.265, 20-35 Mbps, VBR»; «deja el preajuste… para
que siempre lo escojas, pero hazlo todo tú») El preajuste de render de DaVinci con el que sale TODO video.

MEDIDO en DaVinci 21.2: SetRenderSettings({"VideoQuality": ...}) devuelve False con CUALQUIER valor (25000, "Best",
"High", 0; H.265 NVIDIA o no, mov o mp4): por eso los videos salian a la calidad automatica, ~9,6 Mb/s, aunque el
programa pedia 18. Lo que SI funciona: un preajuste exportado (resolve.ExportRenderPreset) con h264_datarate (tambien
manda en H.265) y h264_passes editados, importado (resolve.ImportRenderPreset) y cargado (LoadRenderPreset):
4 s de la toma 069 salen H.265 Main 10, 10 bits, 1920x1080 a 22,2 Mb/s (objetivo 25, VBR; con el automatico, 10,7).

    recursos/render/TRAILER AUTOMATICO 1080p.xml   H.265 NVIDIA, Main10, 1920x1080, 25 000 kb/s, 2 pasadas, AAC 320
    recursos/render/TRAILER AUTOMATICO 4K.xml      lo mismo en 3840x2160 a 80 000 kb/s (Ajustes > «Entregar en 4K»)

(16-dic, mejora 2107, la persona: «SIEMPRE USA ESTE») Primero va «H.265 Master», el de DaVinci: los dos de arriba
quedan solo si DaVinci no lo tiene o no carga.

Si el preajuste ya existe en DaVinci se usa el que hay (la persona puede retocarlo en Entrega y guardarlo con el mismo
nombre): solo se importa si falta.
"""
import os

import rutas

NOMBRE = "TRAILER AUTOMATICO 1080p"
NOMBRE_4K = "TRAILER AUTOMATICO 4K"


def _formato_bien(project):
    """¿El render quedo en un VIDEO (mov o mp4)? (con el preajuste dañado quedaba «dpx»: imagenes sueltas)."""
    try:
        return str((project.GetCurrentRenderFormatAndCodec() or {}).get("format") or "").lower() in ("mov", "mp4")
    except Exception:
        return True


MAESTRO = "H.265 Master"      # (mejora 2107) el preajuste de DaVinci que la persona quiere SIEMPRE


_mejora = rutas.mejora


def en_4k():
    """¿Los videos horizontales salen en 4K? La mejora 3151 (la persona, 27-dic: «Si»; antes, el 1 y el 17-dic, «siempre 1080p»), y nunca en modo liviano.
    TRAILER_4K=0|1 manda. Los verticales van a redes: siempre en HD."""
    if os.environ.get("TRAILER_4K") in ("0", "1"):
        return os.environ["TRAILER_4K"] == "1"
    try:
        import rendimiento
        return _mejora(3151) and not rendimiento.liviano()
    except Exception:
        return False


def _de_mentira(tl):
    """¿Esa línea es del DaVinci de mentira (motor propio, Premiere…)? Ahí todo sigue en 1080, que es lo probado."""
    return type(tl).__module__.split(".")[-1].startswith("davinci_virtual")


def doble(tl, vertical=False):
    """(27-dic; la persona: «sigue puliendo») A cuántas veces 1920x1080 se dibuja lo nuestro (gráficos, frases, la intro): 2 si ese video va a salir con la
    línea en 4K, 1 si no. Dibujado a 1920 lo agrandaba DaVinci, y las letras y las líneas finas quedaban blandas al lado del video."""
    return 2 if not vertical and en_4k() and not _de_mentira(tl) else 1


def doble_intro(vertical=False):
    """Lo mismo que doble(), para la intro y el cierre de fotos: se dibujan antes de que haya línea. Con el motor propio, 1."""
    return 2 if not vertical and en_4k() and os.environ.get("TRAILER_EDITOR", "").strip().lower() != "propio" else 1


def linea_en_4k(tl, log=None):
    """(27-dic, mejora 3151; la persona: «mejora la calidad del video») La LÍNEA horizontal a 3840x2160, lo último antes de mandarla a renderizar. True si quedó.
    MEDIDO en DaVinci 21.2 con el de 15 min de la boda 62: pedir 4K solo en Entrega agranda la imagen de 1080 (el mismo detalle fino, aunque el archivo diga
    4K); con la línea en 4K gana de 3 a 8,6 dB de detalle, todo queda en su sitio (intro, frases, marcos, columnas y fotos: 1,2 de 255) y tarda igual. Va lo
    último porque Pan y Tilt se pusieron en píxeles de la de 1080: DaVinci los lleva él."""
    if _de_mentira(tl):
        return False
    try:
        w, h = int(tl.GetSetting("timelineResolutionWidth")), int(tl.GetSetting("timelineResolutionHeight"))
        if (w, h) == (3840, 2160):
            return True
        if (w, h) != (1920, 1080):
            return False
        tl.SetSetting("useCustomSettings", "1")
        tl.SetSetting("timelineResolutionWidth", "3840")
        tl.SetSetting("timelineResolutionHeight", "2160")
        if (int(tl.GetSetting("timelineResolutionWidth")), int(tl.GetSetting("timelineResolutionHeight"))) == (3840, 2160):
            return True
        tl.SetSetting("timelineResolutionWidth", "1920")
        tl.SetSetting("timelineResolutionHeight", "1080")
    except Exception as ex:
        if log:
            log("Aviso: la línea no pasó a 4K (%s): sale en 1080p" % ex)
    return False


MBPS_4K = 50                     # (28-dic, la persona: «Sí, súbelo a 50»; «H.265 Master» da ~20 también en 4K)
MAESTRO_4K = "H.265 Master 4K %d Mbps" % MBPS_4K


def con_calidad(xml, kbps):
    """El mismo preajuste exportado, con esa calidad en kb/s, o None si no la dice (h264_datarate manda también en H.265)."""
    import re
    s, n = re.subn(r"(<DbKey>h264_datarate</DbKey>\s*<DbVal>)[^<]*(</DbVal>)", lambda m: "%s%d%s" % (m.group(1), kbps, m.group(2)), xml)
    # y en 8 bits (Main), como sale «H.265 Master»: una tele o un reproductor viejo no abre 10 bits
    s = re.sub(r"(<DbKey>h264_profile</DbKey>\s*<DbVal>)2(</DbVal>)", r"\g<1>1\g<2>", s)
    return s if n else None


def _maestro_4k(resolve, project, log=None):
    """(28-dic, mejora 3211) El «H.265 Master» de la persona a 50 Mbps, para los videos en 4K: se saca de su DaVinci, se le cambia SOLO la calidad y se
    guarda como otro preajuste (el suyo no se toca). El de la persona no dice calidad: va el nuestro de 4K con la misma. Devuelve su nombre o None."""
    if resolve is None or not _mejora(3211):
        return None
    if MAESTRO_4K in (project.GetRenderPresetList() or []):
        return MAESTRO_4K
    d = os.path.join(rutas.DATOS, "temporal", "render")
    os.makedirs(d, exist_ok=True)
    suyo, nuevo, xml = os.path.join(d, "maestro.xml"), os.path.join(d, MAESTRO_4K + ".xml"), None
    try:
        if resolve.ExportRenderPreset(MAESTRO, suyo) and os.path.isfile(suyo):
            with open(suyo, encoding="utf-8", errors="surrogateescape", newline="") as f:
                xml = con_calidad(f.read(), MBPS_4K * 1000)
    except Exception as ex:
        if log:
            log("Aviso: no se pudo leer «%s» de DaVinci (%s)." % (MAESTRO, ex))
    if xml is None:
        with open(os.path.join(rutas.RECURSOS, "render", NOMBRE_4K + ".xml"), encoding="utf-8", errors="surrogateescape", newline="") as f:
            xml = con_calidad(f.read(), MBPS_4K * 1000)
    if not xml:
        return None
    with open(nuevo, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(xml)
    resolve.ImportRenderPreset(nuevo)
    return MAESTRO_4K if MAESTRO_4K in (project.GetRenderPresetList() or []) else None


def _poner_maestro(project, cuatro_k, log, resolve=None):
    """(mejora 2107, 16-dic, la persona —con la captura del menú de Entrega—: «H.265 Master… SIEMPRE USA ESTE») El
    preajuste «H.265 Master» que trae DaVinci, en todo render (versiones, plantillas, vertical, «Renderizar lo editado»):
    se carga y se pone el tamaño (1920x1080, o 3840x2160 con «Entregar en 4K»; el vertical lo pone después quien llama,
    como siempre). Lo demás (formato, códec, calidad, audio) es el del preajuste. True si quedó; si DaVinci no lo tiene o
    no carga un video, False y va el preajuste de antes (TRAILER AUTOMATICO 1080p/4K)."""
    if MAESTRO not in (project.GetRenderPresetList() or []):
        if log:
            log("Aviso: DaVinci no tiene el preajuste «%s»: va «%s»." % (MAESTRO, NOMBRE_4K if cuatro_k else NOMBRE))
        return False
    cual = None
    if cuatro_k:
        try:
            cual = _maestro_4k(resolve, project, log)
            if cual and not (project.LoadRenderPreset(cual) and _formato_bien(project)):
                # (29-dic, VISTO en la boda 62: el de 30 min salió a 20 Mbps) al reiniciarse DaVinci, el preajuste guardado vuelve dañado («dpx», como
                # los nuestros el 1-dic): se borra, se saca otra vez del suyo y se carga de nuevo
                project.DeleteRenderPreset(cual)
                cual = _maestro_4k(resolve, project, log)
                if cual and not (project.LoadRenderPreset(cual) and _formato_bien(project)):
                    cual = None
        except Exception as ex:
            cual = None
            if log:
                log("Aviso: el 4K a %d Mbps no se pudo poner (%s)." % (MBPS_4K, ex))
        if not cual and log and _mejora(3211):
            log("Aviso: el 4K sale con la calidad de «%s» (unos 20 Mbps)." % MAESTRO)
    if not cual and (not project.LoadRenderPreset(MAESTRO) or not _formato_bien(project)):
        if log:
            log("Aviso: el preajuste «%s» no cargó un video: va «%s»." % (MAESTRO, NOMBRE_4K if cuatro_k else NOMBRE))
        return False
    project.SetRenderSettings({"FormatWidth": 3840 if cuatro_k else 1920, "FormatHeight": 2160 if cuatro_k else 1080})
    try:
        fc = project.GetCurrentRenderFormatAndCodec() or {}
        print("Render con «%s» de DaVinci (%s %s%s)." % (cual or MAESTRO, fc.get("format"), fc.get("codec"),
                                                         ", 4K" if cuatro_k else ""))
    except Exception:
        pass
    return True


def poner(resolve, project, cuatro_k=False, log=None):
    """Elige el preajuste de entrega en la pagina Entrega del proyecto. True si quedo puesto."""
    if _mejora(2107):
        try:
            if _poner_maestro(project, cuatro_k, log, resolve):
                return True
        except Exception as ex:
            if log:
                log("Aviso: preajuste «%s»: %s" % (MAESTRO, ex))
    nombre = NOMBRE_4K if cuatro_k else NOMBRE
    try:
        if nombre not in (project.GetRenderPresetList() or []):
            ruta = os.path.join(rutas.RECURSOS, "render", nombre + ".xml")
            if not os.path.isfile(ruta) or not resolve.ImportRenderPreset(ruta):
                if log:
                    log("Aviso: no se pudo importar el preajuste de render «%s»: va con la calidad de DaVinci." % nombre)
                return False
        ok = bool(project.LoadRenderPreset(nombre))
        # (1-dic, 1.9.29, VISTO: tras reiniciar DaVinci el preajuste guardado cargaba DPX y el armado dejo 875 imagenes
        # sueltas en VIDEO TERMINADO) se mira el formato que quedo: si no es mov/mp4, el preajuste de DaVinci se borra y
        # se importa otra vez del XML (PROBADO: vuelve a salir MOV H.265); si aun asi no, MOV H.265 a mano
        if not _formato_bien(project):
            ruta = os.path.join(rutas.RECURSOS, "render", nombre + ".xml")
            try:
                project.DeleteRenderPreset(nombre)
            except Exception:
                pass
            ok = bool(os.path.isfile(ruta) and resolve.ImportRenderPreset(ruta) and project.LoadRenderPreset(nombre))
            if not _formato_bien(project):
                ok = False
                for codec in ("H265_NVIDIA", "H265"):
                    if project.SetCurrentRenderFormatAndCodec("mov", codec):
                        break
                if log:
                    log("Aviso: el preajuste «%s» no cargaba un video; va MOV H.265 con la calidad de DaVinci." % nombre)
            elif log:
                log("El preajuste de render «%s» estaba dañado en DaVinci: importado de nuevo." % nombre)
        if not ok and log:
            log("Aviso: DaVinci no cargó el preajuste de render «%s»." % nombre)
        return ok
    except Exception as ex:
        if log:
            log("Aviso: preajuste de render «%s»: %s" % (nombre, ex))
        return False

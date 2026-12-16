"""Videos HDR (HLG, lo normal en un iPhone): entran a DaVinci convertidos a Rec.709 gamma 2.4.

(1-dic, la persona eligio la conversion «suave» viendo el antes/despues del XV 21-nov) Los proyectos son DaVinci YRGB SIN
gestion de color: DaVinci marca el clip «Rec.2100 HLG» pero lo muestra sin convertir (plano y con el rojo naranja; el
vestido de la foto Canon es carmesi). La conversion propia de DaVinci (CST con o sin DRT) quemaba 10-29 % de la imagen.
Aqui: un LUT propio (dctl/XV_HLG_A_REC709.cube, 33 puntos) puesto como «Input LUT» del clip del media pool: entra ANTES
de todo el color (base DCTL, CDL por toma, guardian), asi que el «natural limpio» no cambia; el render lo respeta.
Matematica del LUT (BT.2100 / BT.2408): HLG inverso -> OOTF 1000 nits (gamma 1,2) -> el blanco de referencia (HLG 75 %
= 203 nits) a 0,75 de pantalla -> rodilla suave desde 0,60 en el max RGB (no quema) -> primarios 2020 -> 709 (lo fuera de
gama va hacia el gris de su luz) -> BT.1886 gamma 2.4 -> color x 0,85.
Las medidas de color (analisis y color_guardia) se hacen sobre el cuadro YA convertido (filtro lut3d de ffmpeg con el
mismo LUT): si no, el CDL se calcularia sobre la imagen plana.
"""
import os
import subprocess
import threading

import rutas

LUT = "XV_HLG_A_REC709.cube"
# Input LUT del clip: SIN «.cube» (MEDIDO: con la extension, con la ruta completa o con barra invertida la API devuelve
# False). La API no deja quitarlo ("" o "None" = False): si un dia hiciera falta, se pone un LUT identidad
LUT_RESOLVE = "MCP/XV_HLG_A_REC709"
CARPETA = os.path.join(rutas.PROGRAMA, "dctl")

_ES = {}
_CANDADO = threading.Lock()


def es_hlg(ruta):
    """True si el video esta grabado en HLG (lo dice el archivo; se pregunta una vez por archivo)."""
    if not ruta:
        return False
    try:
        k = (os.path.normcase(ruta), os.path.getsize(ruta))
    except OSError:
        return False
    with _CANDADO:
        if k in _ES:
            return _ES[k]
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=color_transfer", "-of", "csv=p=0", ruta], capture_output=True, text=True, errors="replace",
                           timeout=30, creationflags=rutas.SIN_VENTANA)
        si = r.stdout.strip().lower().startswith("arib-std-b67")
    except Exception:
        si = False
    with _CANDADO:
        _ES[k] = si
    return si


def filtro(ancho, alto=-2, flags="area"):
    """Filtro de ffmpeg que deja un cuadro HLG como lo vera DaVinci con el Input LUT (rgb24). ffmpeg debe correr con
    cwd=CARPETA (el LUT va por nombre: una ruta de Windows con «:» y espacios no pasa bien dentro del filtro)."""
    return ("scale=%d:%d:in_color_matrix=bt2020:in_range=tv:out_range=pc:flags=%s,format=rgb48le,lut3d=file=%s,"
            "format=rgb24" % (ancho, alto, flags, LUT))


def hay_lut():
    return os.path.exists(os.path.join(CARPETA, LUT))


# (1.9.39, 1-dic, la persona: «desactiva cualquier LUT o color que le hagas a los videos») APAGADO, como todo el color
# (build_trailers.SIN_COLOR; TRAILER_COLOR=1 lo vuelve a poner): el HLG entra como lo trae el archivo. Un clip que ya
# tenia esta conversion de un armado anterior queda con el LUT IDENTIDAD (la API no deja quitar un Input LUT)
ACTIVO = os.environ.get("TRAILER_COLOR", "") == "1"
LUT_IDENTIDAD = "MCP/XV_IDENTIDAD"


def entrada(clip, item):
    """Pone el Input LUT a un clip del media pool si su toma es HLG (item["hdr"] del analisis). Devuelve True si lo
    puso o ya lo tenia. Apagado (ACTIVO False): le quita la conversion si un armado anterior se la puso."""
    if not ACTIVO:
        try:
            if clip and (clip.GetClipProperty("Input LUT") or "").replace("\\", "/").lower() == LUT_RESOLVE.lower():
                clip.SetClipProperty("Input LUT", LUT_IDENTIDAD)
        except Exception:
            pass
        return False
    if not clip or not item or item.get("hdr") != "HLG" or not hay_lut():
        return False
    try:
        actual = (clip.GetClipProperty("Input LUT") or "").replace("\\", "/")
        if actual.lower() == LUT_RESOLVE.lower():
            return True
        return bool(clip.SetClipProperty("Input LUT", LUT_RESOLVE))
    except Exception:
        return False

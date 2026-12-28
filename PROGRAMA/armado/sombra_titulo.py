# -*- coding: utf-8 -*-
"""
sombra_titulo.py - (25-dic, la hoja «SOMBRA DONDE HACE FALTA» de la boda 62) Una sombra suave ALREDEDOR de un título del molde, y solo si lo que
hay detrás de sus letras es claro: «NUESTRA BODA», blanco sobre el vestido blanco, casi no se leía, y un velo sobre la imagen entera la apagaba.

ENCENDIDA (mejora 3072): la llama build_trailers justo después de velos_plantilla.

FALTA VERLA en DaVinci. (25-dic) La primera no se veía, ni el velo de siempre: tenían su composición, pero lo armado por guion no llega al render
hasta exportarlo y volverlo a importar (estabilizar._hacer_suyo, MEDIDO en 1.9.0 y 1.9.28); ya lo hace.

La luz se mira en DaVinci (Timeline.ExportFrame) cada CADA_S durante TODO lo que dura el título, no en un cuadro: la cámara se mueve y lo oscuro se
vuelve blanco. Si hace falta en algún momento, lo acompaña entero, entrando antes que las letras y yéndose después, despacio.
"""
import base64
import io
import math
import time

FUERZA = 0.30                  # lo oscuro en el centro (0 = apagada). La persona la quiso «sutil, leve»: la de la hoja era 0,45
DESDE = 0.60                   # la luz (0-1) detrás de las letras desde la que hace falta: 0,90 sobre el vestido; 0,35 y 0,38 donde ya se leía
CADA_S = 0.5
FUNDIDO_S = 0.5


def caja_de(g, it, comp, an, al):
    """(centro x, centro y desde abajo, ancho, alto) de las letras de un título de pack del molde en la pantalla, en partes de ella; None si no se
    sabe. Las mismas cuentas que davinci_virtual, que quedan a 1 px de lo que se ve en DaVinci."""
    import letra_cabe as letra
    h = comp.FindTool("Title") or comp.FindTool("MainText_Start")
    texto = g["_texto_de"](comp)
    if h is None or not texto:
        return None
    xf = comp.FindTool("ContentXf")
    fuente, peso = str(h.GetInput("Font") or "FogtwoNo5"), str(h.GetInput("Style") or "Regular")
    (tx, ty), (cx, cy) = g["_punto"](h.GetInput("Center")), g["_punto"](xf.GetInput("Center")) if xf is not None else (0.5, 0.5)
    s = float(xf.GetInput("Size") or 1.0) if xf is not None else 1.0
    z = float(it.GetProperty("ZoomX") or 1.0)
    cuerpo = float(h.GetInput("Size") or 0.06) * s * z * letra.cuerpo_de(fuente, peso)          # en anchos del cuadro
    diseno = an * 9.0 / 16.0 / al if al > an else 1.0                                              # su 16:9 dentro del vertical
    x = 0.5 + (cx + (tx - 0.5) * s - 0.5) * z + float(it.GetProperty("Pan") or 0.0) / an
    y = 0.5 + (cy + (ty - 0.5) * s - 0.5) * z * diseno + float(it.GetProperty("Tilt") or 0.0) / al - letra.cae(fuente, peso) * cuerpo * an / al
    return x, y, letra.cuerpos(texto, fuente, peso) * cuerpo, 0.75 * cuerpo * an / al


def luz_detras(tl, k, caja):
    """La luz (0-1, la mediana) de lo que se ve en esa caja en el cuadro k de la línea, con el título apagado; None si DaVinci no da el cuadro."""
    import numpy as np
    from PIL import Image
    im = None
    for vez in range(4):                                     # recién tocada la línea, DaVinci a veces contesta «Failed to render frame»
        try:
            r = tl.ExportFrame(int(k), {"outputType": "encodedString", "encodedImageFormat": "jpg", "maxDimension": 480, "quality": 80}) or {}
            im = np.asarray(Image.open(io.BytesIO(base64.b64decode(r["data"]))).convert("L"), dtype=np.float32) / 255.0
            break
        except Exception:
            time.sleep(0.5 * (vez + 1))
    if im is None:
        return None
    h, w = im.shape
    x, y, an, al = caja
    x0, x1 = max(0, int((x - an / 2.0) * w)), min(w, int(math.ceil((x + an / 2.0) * w)))
    y0, y1 = max(0, int((1.0 - y - al / 2.0) * h)), min(h, int(math.ceil((1.0 - y + al / 2.0) * h)))
    return float(np.median(im[y0:y1, x0:x1])) if x1 > x0 and y1 > y0 else None


def titulos_del_molde(g, tl, pt, fps, an, al, intro_f):
    """[(inicio, fin, clip, caja)] de los títulos encendidos del molde, en orden."""
    st, out = tl.GetStartFrame(), []
    for t in range(pt + 1, tl.GetTrackCount("video") + 1):
        nombre = (tl.GetTrackName("video", t) or "").upper()
        if "TITULO" not in nombre and "TEXTO" not in nombre:
            continue
        for x in tl.GetItemListInTrack("video", t) or []:
            a, b = x.GetStart() - st, x.GetEnd() - st
            if x.GetMediaPoolItem() is not None or not x.GetClipEnabled() or a < intro_f or b - a < fps:
                continue
            try:
                comp = x.GetFusionCompByIndex(1) if x.GetFusionCompCount() else None
                caja = caja_de(g, x, comp, an, al) if comp is not None else None
            except Exception:
                caja = None
            if caja:
                out.append((a, b, x, caja))
    return sorted(out, key=lambda q: q[0])


def _dura(it):
    """Lo que dura el clip recién puesto. (27-dic, VISTO en el de 30 min, probando todas las plantillas) DaVinci a veces contesta None mientras lo asienta, y
    por eso el video se quedaba sin NINGUNA sombra en sus títulos: se le da hasta un segundo y medio."""
    for vez in range(6):
        d = it.GetDuration()
        if d is not None:
            return d
        time.sleep(0.1 * (vez + 1) if vez < 5 else 0)
    return None


def poner(g, tl, mp, png, fps, intro_f=0):
    """Pone las sombras que hagan falta en la pista TEXTOS (debajo de los títulos y encima del video). Devuelve cuántas."""
    if png is None or FUERZA <= 0 or not callable(getattr(tl, "ExportFrame", None)):
        return 0
    st, an, al = tl.GetStartFrame(), float(tl.GetSetting("timelineResolutionWidth") or 1920), float(tl.GetSetting("timelineResolutionHeight") or 1080)
    pt = g["pista"](tl, "video", g["PISTA_TEXTOS"], 3)
    tl.SetTrackLock("video", pt, False)
    ocupado = [(x.GetStart() - st, x.GetEnd() - st) for x in tl.GetItemListInTrack("video", pt) or [] if x.GetClipEnabled() is not False]
    ts, claros, paso = titulos_del_molde(g, tl, pt, fps, an, al, intro_f), [], max(1, int(round(CADA_S * fps)))
    try:
        for q in ts:                                         # sus letras son blancas: apagados mientras se mira lo de detrás
            q[2].SetClipEnabled(False)
        for a, b, x, caja in ts:
            luces = [v for v in (luz_detras(tl, k, caja) for k in sorted(set(list(range(a, b, paso)) + [b - 1]))) if v is not None]
            if luces and max(luces) >= DESDE:
                claros.append((a, b, caja, max(luces)))
    finally:
        for q in ts:
            q[2].SetClipEnabled(True)
    n, q = 0, int(round(FUNDIDO_S * fps))
    for i, (a, b, (x, y, w, alto), luz) in enumerate(claros):
        antes = max([e for _s, e in ocupado if e <= a] or [0])
        sigue = min([s for s, _e in ocupado if s >= b] + [c[0] for c in claros[i + 1:i + 2]] + [tl.GetEndFrame() - st])
        ini, fin = max(antes, a - q // 2), min(sigue, b + q // 2)
        if fin - ini < fps or any(s < fin and ini < e for s, e in ocupado):
            continue
        r = mp.AppendToTimeline([{"mediaPoolItem": png, "startFrame": 0, "endFrame": fin - ini - 1, "trackIndex": pt, "recordFrame": st + ini,
                                  "mediaType": 1}])
        it = r[0] if r else None
        if it is None:
            continue
        dura = _dura(it)
        if dura is not None and dura != fin - ini:
            it.SetRightOffset(g["_der"](it) + dura - (fin - ini))
        it.SetName("VELO SOMBRA")
        comp = g["comp_de_texto"](tl, it, "VELO SOMBRA")
        if comp is None:
            continue
        comp.Lock()
        try:
            velo = comp.AddTool("Background", -32768, -32768)
            velo.SetAttrs({"TOOLS_Name": "Velo"})
            velo.SetInput("UseFrameFormatSettings", 1)
            for k, v in (("TopLeftRed", 0.0), ("TopLeftGreen", 0.0), ("TopLeftBlue", 0.0), ("TopLeftAlpha", FUERZA)):
                velo.SetInput(k, v)
            forma = comp.AddTool("EllipseMask", -32768, -32768)
            forma.SetAttrs({"TOOLS_Name": "VeloForma"})
            for k, v in (("Width", min(1.1, w * 1.10)), ("Height", alto * al / an * 1.05), ("SoftEdge", 0.11), ("Center", {1: x, 2: y, 3: 0.0})):
                forma.SetInput(k, v)                         # (en Fusion el alto de la elipse también va en anchos)
            velo.ConnectInput("EffectMask", forma)
            comp.FindTool("MediaOut1").ConnectInput("Input", velo)
        finally:
            comp.Unlock()
        import estabilizar
        if not estabilizar._hacer_suyo(it, print):           # una sombra que no se ve no se cuenta ni se queda
            tl.DeleteClips([it], False)
            continue
        it.SetFades({"FadeIn": min(q, (fin - ini) // 3), "FadeOut": min(q, (fin - ini) // 3)})
        ocupado.append((ini, fin))
        n += 1
        print("Sombra suave detrás de un título (%s): lo de detrás es claro (%.2f)." % (g["_tc"](a, fps), luz))
    return n

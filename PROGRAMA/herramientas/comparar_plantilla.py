# -*- coding: utf-8 -*-
"""
comparar_plantilla.py - (5-dic, la persona: «cada plantilla o video referencia que te subo, replícala igual: analiza los
cortes, los textos, replica todo… sigue haciendo pruebas con las plantillas actuales para lograr resultados perfectos»)

Mide qué tan IGUAL salió un video armado con una plantilla frente a su referencia, sin DaVinci:
    cortes      los de la referencia que están en el video (± CORTE_TOL s) y los que sobran
    entradas    corte / fundido / destello / negro como la referencia, en los cortes que casan
    movimiento  cámara que se mueve hacia el mismo lado en cada plano (armar_ref.mov_parecido)
    luz         la curva de brillo del video contra la de la referencia (correlación) y la diferencia media
    textos      en cada caption de la referencia (su caja y su tiempo) también hay letras en el video
    duración    la del video contra la de la referencia
y da una nota 0-100 (pesos en PESOS) con lo que más se aleja.

    python PROGRAMA/herramientas/comparar_plantilla.py "<video.mp4>" ["BODA 14"]   (sin nombre: lo saca del archivo)
    python PROGRAMA/herramientas/comparar_plantilla.py --carpeta "<VIDEO TERMINADO>"   (todos los «(BODA N)»)
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import rutas  # noqa: E402

CORTE_TOL = 0.12            # s: 3-4 cuadros; un corte más lejos ya se nota fuera del golpe
FPS_MIRA = 10.0             # cuadros por segundo que se miran (brillo, letras)
LADO = (108, 192)           # vertical (ancho, alto); horizontal al revés
TEXTO_BORDES = 0.02         # fracción de bordes en la caja del caption que ya es «hay letras»
TEXTO_ANCHO = 360           # px de ancho para mirar las letras
TEXTO_HOLGURA = 0.06        # la caja se mira con este margen (el texto propio puede caer un poco más arriba o abajo)
PESOS = {"cortes": 35, "entradas": 10, "movimiento": 15, "luz": 15, "textos": 15, "duracion": 10}


def _grises(ruta, vertical, recorte=None):
    """[(alto, ancho) uint8] a FPS_MIRA cuadros por segundo, del tamaño LADO."""
    import numpy as np
    w, h = LADO if vertical else LADO[::-1]
    vf = ("%s," % recorte if recorte else "") + "fps=%g,scale=%d:%d,format=gray" % (FPS_MIRA, w, h)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", ruta, "-an", "-vf", vf, "-f", "rawvideo",
                        "-"], capture_output=True, timeout=600, creationflags=getattr(rutas, "SIN_VENTANA", 0))
    datos = np.frombuffer(r.stdout or b"", dtype=np.uint8)
    n = len(datos) // (w * h)
    return datos[:n * w * h].reshape(n, h, w)


def _cuadro(ruta, t, vertical, recorte=None, ancho=TEXTO_ANCHO):
    """El cuadro en el segundo t en grises, de `ancho` px (las letras finas no se ven a 108 px)."""
    import numpy as np
    w = ancho if vertical else int(ancho * 16 / 9)
    h = int(w * 16 / 9) if vertical else ancho
    vf = ("%s," % recorte if recorte else "") + "scale=%d:%d,format=gray" % (w, h)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.3f" % t, "-i", ruta, "-an",
                        "-frames:v", "1", "-vf", vf, "-f", "rawvideo", "-"], capture_output=True, timeout=60,
                       creationflags=getattr(rutas, "SIN_VENTANA", 0))
    datos = np.frombuffer(r.stdout or b"", dtype=np.uint8)
    return datos[:w * h].reshape(h, w) if len(datos) >= w * h else None


def _todos(ruta, vertical, recorte=None):
    """(cuadros en grises 54x96 a su fps, fps) para ver cómo se pasa de un plano a otro."""
    import numpy as np
    w, h = (54, 96) if vertical else (96, 54)
    vf = ("%s," % recorte if recorte else "") + "fps=30,scale=%d:%d,format=gray" % (w, h)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", ruta, "-an", "-vf", vf, "-f", "rawvideo",
                        "-"], capture_output=True, timeout=600, creationflags=getattr(rutas, "SIN_VENTANA", 0))
    datos = np.frombuffer(r.stdout or b"", dtype=np.uint8)
    n = len(datos) // (w * h)
    return datos[:n * w * h].reshape(n, h, w).astype(np.float32), 30.0


def forma_paso(cuadros, fps, t):
    """«corte» si el cambio de plano en t pasa en UN cuadro; «transición» si se reparte (fundido, blur, destello, negro)."""
    import numpy as np
    a, b = max(1, int((t - 0.35) * fps)), min(len(cuadros) - 1, int((t + 0.35) * fps))
    if b - a < 4:
        return "corte"
    d = np.array([np.abs(cuadros[k] - cuadros[k - 1]).mean() for k in range(a, b + 1)])
    if d.sum() <= 1e-6:
        return "corte"
    base = float(np.median(d))                     # el movimiento normal de la toma no cuenta
    exceso = np.clip(d - base, 0, None)
    if exceso.sum() <= 1e-6:
        return "corte"
    return "corte" if exceso.max() / exceso.sum() >= 0.55 else "transición"


def _bordes(cuadro, caja):
    """Fracción de píxeles con borde fuerte dentro de la caja [x0, y0, x1, y1] (0-1)."""
    import numpy as np
    h, w = cuadro.shape
    x0, y0, x1, y1 = caja
    a, b = max(0, int(y0 * h) - 1), min(h, int(round(y1 * h)) + 2)
    c, d = max(0, int(x0 * w) - 1), min(w, int(round(x1 * w)) + 2)
    z = cuadro[a:b, c:d].astype(np.int16)
    if z.shape[0] < 2 or z.shape[1] < 2:
        return 0.0
    g = np.abs(np.diff(z, axis=1))[:-1, :] + np.abs(np.diff(z, axis=0))[:, :-1]
    return float((g > 60).mean())


def _cortes(planos):
    return [float(p["ini"]) for p in planos[1:]]


def comparar(video, nombre=None, log=print):
    import numpy as np
    import plantilla_ref as pr
    import armar_ref as ar
    nombre = nombre or (re.search(r"\(([^()]+)\)\.\w+$", os.path.basename(video)) or [None, None])[1]
    info = next((i for i in pr.lista() if i.get("nombre") == nombre), None)
    if info is None:
        raise SystemExit("No hay plantilla «%s»" % nombre)
    ref = next((os.path.join(info["carpeta"], f) for f in os.listdir(info["carpeta"])
                if f.lower().startswith("referencia.")), None)
    planos = info.get("planos") or []
    vertical = bool(info.get("vertical"))
    res, malos = {}, []
    # cortes y entradas (el mismo detector que leyó la plantilla, sobre el video)
    hecho = pr.detectar(video)
    rc, vc = _cortes(planos), _cortes(hecho.get("planos") or [])
    usados, casan, desfase = set(), [], []
    for i, t in enumerate(rc):
        j = min(range(len(vc)), key=lambda k: abs(vc[k] - t)) if vc else None
        if j is not None and j not in usados and abs(vc[j] - t) <= CORTE_TOL:
            usados.add(j)
            casan.append((i, j))
            desfase.append(vc[j] - t)
        else:
            malos.append("falta el corte de %.2f s" % t)
    sobran = [vc[k] for k in range(len(vc)) if k not in usados]
    # un corte que sobra dentro de la tarjeta final / logo no cuenta (no es de la referencia)
    fin_ref = float(info.get("dur") or 0) - float(info.get("final") or 0)
    sobran = [t for t in sobran if t < fin_ref - 0.2]
    for t in sobran:
        malos.append("sobra un corte en %.2f s" % t)
    res["cortes"] = len(casan) / max(1.0, len(rc) + 0.5 * len(sobran))
    # (el blur del pack o el fundido sin negro de la regla «ningún cuadro negro» también son transición: no se compara
    # CUÁL, solo si el paso es seco o suave, que es lo que se siente)
    c_ref, f_ref = _todos(ref, vertical, info.get("franjas")) if ref else (None, 30.0)
    c_vid, f_vid = _todos(video, vertical)
    iguales = 0
    for i, j in casan:
        a = forma_paso(c_ref, f_ref, rc[i]) if c_ref is not None else "corte"
        b = forma_paso(c_vid, f_vid, vc[j])
        iguales += a == b
        if a != b:
            malos.append("en %.2f s la referencia pasa con %s y el video con %s" % (rc[i], a, b))
    res["entradas"] = iguales / max(1, len(casan))
    # movimiento por plano (la misma medida de la plantilla, en los tiempos de la referencia)
    # (sin las franjas de la referencia: el video sale sin ellas)
    copia = {"planos": [{k: v for k, v in p.items() if k != "mov"} for p in planos], "vertical": vertical,
             "dur": info.get("dur")}
    try:
        pr.movimientos(copia, video, None)
        par = []
        for p, c in zip(planos, copia["planos"]):
            if p.get("mov") and c.get("mov"):
                par.append(ar.mov_parecido(c["mov"], p["mov"]))
        res["movimiento"] = float(np.mean([x >= ar.MOV_PARECE for x in par])) if par else None
    except Exception as ex:
        log("movimiento sin medir: %s" % ex)
        res["movimiento"] = None
    # luz y letras, cuadro a cuadro
    g_ref = _grises(ref, vertical, info.get("franjas")) if ref else None
    g_vid = _grises(video, vertical)
    if g_ref is not None and len(g_ref) and len(g_vid):
        n = min(len(g_ref), len(g_vid))
        a, b = g_ref[:n].reshape(n, -1).mean(1), g_vid[:n].reshape(n, -1).mean(1)
        cor = float(np.corrcoef(a, b)[0, 1]) if a.std() > 1 and b.std() > 1 else 0.0
        dif = float(np.abs(a - b).mean())
        res["luz"] = max(0.0, cor) * 0.6 + max(0.0, 1.0 - dif / 40.0) * 0.4
        res["luz_detalle"] = "correlación %.2f, diferencia media %.0f de 255 (ref %.0f, video %.0f)" % (
            cor, dif, a.mean(), b.mean())
        if dif > 20:
            malos.append("brillo distinto: referencia %.0f, video %.0f (de 255)" % (a.mean(), b.mean()))
        # textos
        caps = [c for c in info.get("captions") or [] if c.get("caja") and c.get("fin")]
        tit = [(float(p["ini"]), float(p["fin"])) for p in planos if p.get("titulo")]
        bien, total = 0, 0
        for c in caps:
            a_c, b_c = float(c["ini"]), float(c["fin"])
            ts = [a_c + (b_c - a_c) * f for f in (0.4, 0.6, 0.8)]
            x0, y0, x1, y1 = c["caja"]
            caja = [max(0, x0 - 0.02), max(0, y0 - TEXTO_HOLGURA), min(1, x1 + 0.02), min(1, y1 + TEXTO_HOLGURA)]
            # letras = bordes en la caja MENOS los del mismo sitio un poco antes (lo que ya había en la imagen)
            e_ref = np.median([_bordes(q, caja) for q in (_cuadro(ref, t, vertical, info.get("franjas")) for t in ts)
                               if q is not None] or [0])
            e_vid = np.median([_bordes(q, caja) for q in (_cuadro(video, t, vertical) for t in ts)
                               if q is not None] or [0])
            if e_ref < TEXTO_BORDES:
                continue                           # la referencia no se lee ahí a este tamaño: no se juzga
            total += 1
            if e_vid >= 0.4 * e_ref:
                bien += 1
            else:
                malos.append("el texto «%s» (%.1f-%.1f s) no se ve en su sitio" % (c.get("texto"), c["ini"], c["fin"]))
        res["textos"] = bien / total if total else None
        res["textos_detalle"] = "%d de %d captions en su caja y su tiempo; %d planos con título" % (bien, total, len(tit))
    else:
        res["luz"] = res["textos"] = None
    d_ref, d_vid = float(info.get("dur") or 0), float(hecho.get("dur") or 0)
    res["duracion"] = max(0.0, 1.0 - abs(d_ref - d_vid) / max(1.0, 0.1 * d_ref))
    if abs(d_ref - d_vid) > 0.5:
        malos.append("dura %.1f s y la referencia %.1f s" % (d_vid, d_ref))
    suma = sum(PESOS[k] for k in PESOS if res.get(k) is not None)
    nota = 100.0 * sum(PESOS[k] * res[k] for k in PESOS if res.get(k) is not None) / max(1, suma)
    res.update(nota=round(nota), malos=malos, cortes_ref=len(rc), cortes_video=len(vc), casan=len(casan),
               desfase=float(np.median(desfase)) if desfase else None)
    return res


def texto(nombre, r):
    partes = ["%s %d%%" % (k, round(100 * r[k])) for k in PESOS if r.get(k) is not None]
    t = "%-9s nota %3d | %s | cortes %d/%d (video %d, desfase %s)" % (
        nombre, r["nota"], ", ".join(partes), r["casan"], r["cortes_ref"], r["cortes_video"],
        "%+.2f s" % r["desfase"] if r["desfase"] is not None else "-")
    return t


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    if args[0] == "--carpeta":
        vids = sorted(os.path.join(args[1], f) for f in os.listdir(args[1])
                      if re.search(r"\((BODA|XV|HORIZONTAL|VERTICAL|PLANTILLA)[^()]*\)\.(mp4|mov)$", f, re.I))
        vistos = {}
        for v in vids:                             # el render (.mp4) si está: la imagen es la misma que la del .mov
            k = re.sub(r"\.(mp4|mov)$", "", v, flags=re.I)
            if k not in vistos or v.lower().endswith(".mp4"):
                vistos[k] = v
        notas = []
        for v in sorted(vistos.values(), key=lambda s: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]):
            nombre = re.search(r"\(([^()]+)\)\.\w+$", os.path.basename(v)).group(1)
            try:
                r = comparar(v, nombre)
            except Exception as ex:
                print("%-9s error: %s" % (nombre, ex))
                continue
            notas.append(r["nota"])
            print(texto(nombre, r))
            for m in r["malos"][:4]:
                print("            · " + m)
        if notas:
            print("media %.0f" % (sum(notas) / len(notas)))
        return
    r = comparar(args[0], args[1] if len(args) > 1 else None)
    print(texto(args[1] if len(args) > 1 else os.path.basename(args[0]), r))
    for k in ("luz_detalle", "textos_detalle"):
        if r.get(k):
            print("  " + r[k])
    for m in r["malos"]:
        print("  · " + m)


if __name__ == "__main__":
    main()

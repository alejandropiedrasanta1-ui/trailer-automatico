"""Mide los títulos de texto del pack (packs.TITULOS) en DaVinci para la tabla packs.TAMANO_TITULO (18-dic).

Con DaVinci abierto en el proyecto de pruebas «PRUEBA TEXTOS» (nunca en uno de un evento): crea una línea con cada título
sobre negro y los textos de una XV, exporta sus cuadros, mide dónde quedan sus letras (caja, alto de cada línea) y,
con «Content Scale» 1,5, desde qué punto crece. Imprime una línea por título para pegar en TAMANO_TITULO (la escala se
elige mirando la hoja de contacto <carpeta>/hoja.jpg: la letra principal en ~5 % del alto) y deja medidas.json.

    python herramientas/medir_titulos_pack.py <carpeta de salida> [--vertical]
"""
import sys, os, time, json
from pathlib import Path
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "nucleo")); sys.path.insert(0, AQUI)
import rutas, davinci_abierto, packs
import numpy as np
from PIL import Image
VERTICAL = "--vertical" in sys.argv
OUT = [a for a in sys.argv[1:] if not a.startswith("--")][0]; os.makedirs(OUT, exist_ok=True)
ANCHO, ALTO = (1080, 1920) if VERTICAL else (1920, 1080)
packs.TAMANO_TITULO = {}                          # medir a su tamaño de fábrica
negro = os.path.join(OUT, "NEGRO_1920.png")
Image.new("RGB", (ANCHO, ALTO), (0, 0, 0)).save(negro)
c = davinci_abierto.conectar()
r = next((x for x in (c if isinstance(c, tuple) else (c,)) if hasattr(x, "GetProjectManager")), None)
pm = r.GetProjectManager(); p = pm.GetCurrentProject()
assert p.GetName() == "PRUEBA TEXTOS", p.GetName()
mp = p.GetMediaPool()
png = os.path.join(rutas.RECURSOS, "TEXTO_TRANSPARENTE.png")
items = mp.ImportMedia([negro, png]) or []
neg_it = next(x for x in items if x.GetName().upper().startswith("NEGRO"))
png_it = next(x for x in items if x.GetName().upper().startswith("TEXTO_TRANSPARENTE"))
BASE = {"nombres": "Valeria", "fecha": "2026-12-13", "lugar": "Guatemala", "subtitulo": "MIS XV AÑOS"}
REF = {"nombres": ("Valeria", "MIS XV AÑOS"), "capitulo": ("Un sueño hecho realidad", "QUE COMIENCE LA FIESTA"),
       "frase": ("Gracias, Dios, por mis quince años", ""), "gracias": ("Gracias por ser parte de este día", ""),
       "final": ("Valeria", "13 de diciembre de 2026 · Guatemala"), "fecha": ("Valeria", "MIS XV AÑOS")}
def datos_rol(rol):
    p1, p2 = REF[rol]
    d = dict(BASE, principal=p1, secundario=p2, frase=p1, palabra="Preparativos")
    if rol in ("nombres", "final"):
        d["principal"] = BASE["nombres"]; d["secundario"] = p2 or BASE["subtitulo"]
    if rol == "gracias":
        d["secundario"] = "GRACIAS"
    return d
lista = [(rol, t) for rol, ts in packs.TITULOS.items() if rol != "icono" for t in ts]
tl = mp.CreateEmptyTimeline("MEDIR TITULOS%s %s" % (" VERTICAL" if VERTICAL else "", time.strftime("%H%M%S")))
p.SetCurrentTimeline(tl); tl.AddTrack("video")
if VERTICAL:
    for k_, v_ in (("useCustomSettings", "1"), ("timelineResolutionWidth", "1080"), ("timelineResolutionHeight", "1920")):
        tl.SetSetting(k_, v_)
st = tl.GetStartFrame(); N = 120
clips = []
for k in range(len(lista)):
    clips.append({"mediaPoolItem": neg_it, "startFrame": 0, "endFrame": N - 1, "trackIndex": 1, "recordFrame": st + k * N})
    clips.append({"mediaPoolItem": png_it, "startFrame": 0, "endFrame": N - 1, "trackIndex": 2, "recordFrame": st + k * N})
mp.AppendToTimeline(clips); time.sleep(2)
textos = sorted(tl.GetItemListInTrack("video", 2) or [], key=lambda x: x.GetStart())
r.OpenPage("edit")
def tc(F, fps=24):
    s, f = divmod(F, fps); m, s = divmod(s, 60); h, m = divmod(m, 60)
    return "%02d:%02d:%02d:%02d" % (h, m, s, f)
def foto(F, ruta):
    tl.SetCurrentTimecode(tc(F)); time.sleep(0.15)
    ok = p.ExportCurrentFrameAsStill(ruta)
    return ok and os.path.exists(ruta)
def medir(ruta):
    a = np.asarray(Image.open(ruta).convert("RGB")).max(axis=2)
    h, w = a.shape
    m = a > 48
    n = int(m.sum())
    if n < 50:
        return {"n": n}
    ys, xs = np.where(m)
    filas = m.any(axis=1)
    bandas, y = [], 0
    while y < h:
        if filas[y]:
            y0 = y
            hueco = 0
            while y < h and (filas[y] or hueco < 4):
                hueco = 0 if filas[y] else hueco + 1
                y += 1
            y1 = y - hueco
            bandas.append((y0 / h, (y1 - y0) / h))
        y += 1
    return {"n": n, "caja": [xs.min() / w, xs.max() / w, ys.min() / h, ys.max() / h],
            "bandas": [(round(a_, 4), round(b_, 4)) for a_, b_ in bandas]}
def macro_de(it):
    comp = it.GetFusionCompByIndex(1)
    return comp, next((t for t in (comp.GetToolList(False) or {}).values()
                       if t.GetAttrs().get("TOOLS_RegID") in ("MacroOperator", "GroupOperator")), None)
def entrada(macro, nombre):
    for i in (macro.GetInputList() or {}).values():
        if i.GetAttrs().get("INPS_Name") == nombre:
            return i.GetAttrs().get("INPS_ID")
    return None
res = []
for k, ((rol, t), it) in enumerate(zip(lista, textos)):
    m = packs.titulo_en_item(it, t, datos_rol(rol))
    fila = {"rol": rol, "titulo": t, "puesto": m is not None, "datos": REF[rol]}
    if m is None:
        res.append(fila); continue
    comp, macro = macro_de(it)
    ce = entrada(macro, "Content Scale") if macro else None
    fila["content_scale"] = ce
    mejor = None
    for f in (30, 48, 66, 84, 102):
        ruta = os.path.join(OUT, "t%02d_f%03d.png" % (k, f))
        if foto(st + k * N + f, ruta):
            md = medir(ruta)
            if mejor is None or md["n"] > mejor[1]["n"]:
                mejor = (f, md, ruta)
    if mejor is None:
        fila["error"] = "sin cuadros"; res.append(fila); continue
    fila.update(cuadro=mejor[0], **mejor[1]); fila["ruta"] = mejor[2]
    if ce and mejor[1].get("caja"):
        macro.SetInput(ce, 1.5)
        ruta = os.path.join(OUT, "t%02d_x15.png" % k)
        if foto(st + k * N + mejor[0], ruta):
            fila["caja15"] = medir(ruta).get("caja")
        macro.SetInput(ce, 1.0)
    res.append(fila)
    print(k, rol, t, "| caja", [round(float(x), 3) for x in fila.get("caja", [])], "| x1,5",
          [round(float(x), 3) for x in fila.get("caja15") or []], "| bandas", fila.get("bandas"))
for fila in res:
    for k_ in ("caja", "caja15"):
        if fila.get(k_):
            fila[k_] = [float(x) for x in fila[k_]]
Path(OUT, "medidas.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
# una línea por título para TAMANO_TITULO (la medida más ancha si va en dos papeles; el punto, de las dos escalas)
def largo(s):
    return max([len(x) for x in str(s or "").splitlines()] or [0])
mejor = {}
for f in res:
    if f.get("caja") and (f["titulo"] not in mejor or (f["caja"][1] - f["caja"][0]) > (mejor[f["titulo"]]["caja"][1] - mejor[f["titulo"]]["caja"][0])):
        mejor[f["titulo"]] = f
print("\nPara packs.TAMANO_TITULO (la escala, a ojo con la hoja):")
for t_, f in mejor.items():
    x0, x1, y0, y1 = f["caja"]; a0, a1, b0, b1 = f.get("caja15") or f["caja"]
    def punto(c0, c1, d0, d1):                   # (si a 1,5 tocó un borde, del otro lado; si los dos, su centro)
        return 3 * c0 - 2 * d0 if d0 > 0.002 else 3 * c1 - 2 * d1 if d1 < 0.998 else (c0 + c1) / 2
    px, py = punto(x0, x1, a0, a1), punto(y0, y1, b0, b1)
    refs = [largo(packs.valor(c, datos_rol(f["rol"]))) for c in packs.CAMPOS.get(t_, [])]
    print('    %-30s (1.0, (%.3f, %.3f, %.3f, %.3f), (%.3f, %.3f), %s),   # bandas %s' % ('"%s":' % t_, x0, x1, y0, y1, px, py, refs, f.get("bandas")))
# hoja de contacto
W, H = (240, 427) if VERTICAL else (480, 270)
COL = 8 if VERTICAL else 4
hoja = Image.new("RGB", (W * COL, (H + 22) * ((len(res) + COL - 1) // COL)), (40, 40, 40))
from PIL import ImageDraw
d = ImageDraw.Draw(hoja)
for k, fila in enumerate(res):
    if not fila.get("ruta"): continue
    im = Image.open(fila["ruta"]).convert("RGB").resize((W, H))
    x, y = (k % COL) * W, (k // COL) * (H + 22)
    hoja.paste(im, (x, y + 22)); d.text((x + 4, y + 4), "%d %s (%s)" % (k, fila["titulo"].replace("mWedding ", ""), fila["rol"]), fill=(255, 255, 0))
hoja.save(os.path.join(OUT, "hoja.jpg"), quality=88)
print("guardado:", rutas.guardar_proyecto(pm), "| línea:", tl.GetName())

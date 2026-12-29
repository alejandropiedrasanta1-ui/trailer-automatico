# -*- coding: utf-8 -*-
"""
probar_editores.py - (25-dic) Prueba lo que se entrega para DaVinci Free y Premiere (entrega/exportar_linea.py).

    python PROGRAMA/herramientas/probar_editores.py                    las cuentas y los archivos, sin abrir nada (segundos)
    … --linea <linea.json>      con esa línea neutra (o una vista previa vieja: DATOS/vistas_previas/<etiqueta>.json)
    … --dtd <carpeta>           además el de Premiere contra la DTD de Apple (xmeml_v5.dtd en esa carpeta); pide lxml
    … --otio                    y con un lector que no es nuestro (OpenTimelineIO); pide opentimelineio y otio-fcp-adapter
Por DaVinci de verdad: con TURNO (turno_tarjeta.py), editores.traer_por_api("PRUEBA EDITORES …", videos).

Los medios de calibración (contador de cuadros y cuadrícula; nombres con acentos, paréntesis y un emoji) quedan en
datos/pruebas/editores/medios; lo que sale, en datos/pruebas/editores/salida. Nada de clientes.
"""
import argparse
import glob
import json
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
for _c in ("nucleo", "entrega", "armado", "analisis", "herramientas"):
    sys.path.insert(0, os.path.join(PROG, _c))
import rutas
import exportar_linea as ex

PRUEBAS = os.path.join(PROG, "datos", "pruebas", "editores")
MEDIOS = os.path.join(PRUEBAS, "medios")
SALIDA = os.path.join(PRUEBAS, "salida")
# nombre, ancho, alto, cuadros por segundo, segundos, código de tiempo
VIDEOS = (("H 1080 24 «ñandú» 💍 (TOMA 1) [+2] 50% & más.mp4", 1920, 1080, "24", 20, ""),
          ("V 2160x3840 60 - reel (USAR 5-11,5 S).mp4", 1080, 1920, "60", 12, ""),
          ("H 4K 2997 con código de tiempo.mov", 3840, 2160, "30000/1001", 12, "07:40:12;18"),
          ("H 2520x1080 30.mp4", 2520, 1080, "30", 12, "10:00:00:00"))


def _ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True, creationflags=rutas.SIN_VENTANA, cwd=MEDIOS)


def medios():
    """{trozo del nombre: ruta} de los medios de calibración (los hace la primera vez)."""
    os.makedirs(MEDIOS, exist_ok=True)
    letra = os.path.join(MEDIOS, "letra.ttf")
    if not os.path.isfile(letra):
        import shutil
        shutil.copyfile(os.path.join(rutas.RECURSOS, "fuentes", "Montserrat-Bold.ttf"), letra)
    for n, w, h, f, s, tc in VIDEOS:
        if not os.path.isfile(os.path.join(MEDIOS, n)):
            _ff("-f", "lavfi", "-i", "testsrc2=size=%dx%d:rate=%s:duration=%d" % (w, h, f, s), "-f", "lavfi", "-i",
                "sine=frequency=440:sample_rate=48000:duration=%d" % s, "-vf",
                "drawgrid=w=iw/10:h=ih/10:t=2:c=white@0.5,drawtext=fontfile=letra.ttf:text='%%{n}':x=(w-tw)/2:y=(h-th)/2:"
                "fontsize=%d:fontcolor=white:box=1:boxcolor=black@0.7" % (h // 9), "-c:v", "libx264", "-preset", "veryfast", "-crf",
                "20", "-g", "24", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2", *(["-timecode", tc] if tc else []), n)
    for n, orden in (("FOTO 3x2 á.jpg", ("testsrc2=size=3000x2000:rate=1:duration=1", "-vf", "drawgrid=w=iw/10:h=ih/10:t=4:c=white@0.6",
                                         "-frames:v", "1", "-q:v", "3")),
                     ("MÚSICA prueba.wav", ("sine=frequency=220:sample_rate=48000:duration=60", "-ac", "2"))):
        if not os.path.isfile(os.path.join(MEDIOS, n)):
            _ff("-f", "lavfi", "-i", *orden, n)
    if not os.path.isfile(os.path.join(MEDIOS, "mono con hora.wav")):
        _ff("-f", "lavfi", "-i", "sine=frequency=660:sample_rate=48000:duration=20", "-ac", "1", "-write_bext", "1", "-metadata",
            "time_reference=%d" % (3844 * 48000), "mono con hora.wav")
    if not os.path.isfile(os.path.join(MEDIOS, "de cabeza.mp4")):
        _ff("-display_rotation", "180", "-i", VIDEOS[0][0], "-c", "copy", "-t", "10", "de cabeza.mp4")
    m = {os.path.basename(x): x for x in glob.glob(os.path.join(MEDIOS, "*"))}
    de = lambda t: next(r for n, r in m.items() if t in n)      # noqa: E731
    return {"mono": de("mono con hora"), "cabeza": de("de cabeza"), "h": de("ñandú"), "v": de("reel"), "tc": de("2997"), "ancha": de("2520"), "foto": de("FOTO"), "musica": de("MÚSICA")}


def calibracion(ancho=1080, alto=1920):
    """Una línea neutra con un caso de cada cosa, sobre los medios de calibración."""
    m = medios()
    f = 24.0
    c = [dict(id="c1", pista=1, desde=0, dura=48, ruta=m["h"], tipo="video", en_s=2.0, fps_fuente=24),
         dict(id="c2", pista=1, desde=48, dura=48, ruta=m["h"], tipo="video", en_s=5.0, fps_fuente=24, zoom=1.3, x=200, y=-150, giro=10),
         dict(id="c3", pista=1, desde=96, dura=48, ruta=m["v"], tipo="video", en_s=3.0, fps_fuente=60, velocidad=0.5),
         dict(id="c4", pista=1, desde=144, dura=48, ruta=m["tc"], tipo="video", en_s=4.0, fps_fuente=29.97),
         dict(id="c5", pista=1, desde=192, dura=48, ruta=m["ancha"], tipo="video", en_s=3.0, fps_fuente=30, ajuste="entera", opacidad=0.5,
              recorte=[0.1, 0.05, 0.0, 0.1]),
         dict(id="c6", pista=1, desde=240, dura=48, ruta=m["foto"], tipo="foto", zoom=1.0, voltea="h",
              claves=[dict(prop="zoom", cuadro=0, valor=1.0, curva="lineal"), dict(prop="zoom", cuadro=48, valor=1.25, curva="lineal"),
                      dict(prop="x", cuadro=0, valor=0, curva="lineal"), dict(prop="x", cuadro=48, valor=-120, curva="lineal")]),
         dict(id="c7", pista=1, desde=288, dura=72, ruta=m["h"], tipo="video", en_s=8.0, fps_fuente=24, sale=12,
              curva=[[0, 8.0], [24, 10.0], [48, 10.5], [72, 11.5]]),
         dict(id="d1", pista=2, desde=200, dura=40, ruta=m["v"], tipo="video", en_s=6.0, fps_fuente=60, zoom=0.4, x=300, y=500,
              entra=8, sale=8),
         dict(id="d2", pista=2, desde=300, dura=30, ruta=m["h"], tipo="video", en_s=1.0, fps_fuente=24, modo="pantalla", opacidad=0.6),
         dict(id="t1", pista=3, desde=24, dura=72, tipo="titulo", entra=10, sale=10),
         dict(id="t2", pista=3, desde=200, dura=60, tipo="titulo")]
    t = [dict(id="x1", clip="t1", desde=24, dura=72, texto="Ñandú & María", fuente="Montserrat", peso="Bold", tam=120, color="#FFFFFF",
              x=0.5, y=0.25, estilo="", entra=10, sale=10),
         dict(id="x2", clip="t2", desde=200, dura=60, texto="14 · 11 · 2026\nPara siempre", fuente="Montserrat", peso="Light", tam=64,
              color="#F2D9A0", x=0.5, y=0.8)]
    a = [dict(id="a1", pista=1, desde=0, dura=360, ruta=m["musica"], en_s=1.0, db=-12.0, entra=24, sale=48, de="musica",
              claves_db=[[0, -12], [140, -12], [150, -24], [186, -24], [196, -12]]),
         dict(id="a2", pista=2, desde=144, dura=48, ruta=m["tc"], en_s=4.0, db=3.0, entra=4, sale=4, de="voz"),
         dict(id="a3", pista=3, desde=96, dura=96, ruta=m["h"], en_s=5.0, db=-18.0, de="ambiente")]
    tr = [dict(pista=1, en=42, dura=12, corte=48, tipo="disolver", nombre="Cross Dissolve"),
          dict(pista=1, en=187, dura=10, corte=192, tipo="negro", nombre="Dip To Color Dissolve")]
    mk = [dict(cuadro=0, dura=1, nombre="PREPARATIVOS", color="Blue", nota="la novia"),
          dict(cuadro=144, dura=48, nombre="CEREMONIA", color="Green", nota=""), dict(cuadro=240, dura=1, nombre="FIESTA", color="Pink")]
    return dict(v=1, nombre="CALIBRACIÓN «ñ» %dx%d" % (ancho, alto), evento="PRUEBA EDITORES", fps=f, ancho=ancho, alto=alto,
                cuadros=360, clips=c, transiciones=tr, textos=t, audio=a, marcas=mk,
                pistas=dict(video=["TOMAS", "DETALLES", "TÍTULOS"], audio=["MÚSICA", "VOZ", "AMBIENTE"]))


def calibracion_2(ancho=1920, alto=1080, fps=29.97):
    """Lo menos común: lados desenfocados, claves suaves y de golpe, congelada, transiciones raras, sonido mono y con hora."""
    m = medios()
    k = lambda prop, *v: [dict(prop=prop, cuadro=q, valor=n, curva=c) for q, n, c in v]      # noqa: E731
    v = lambda i, desde, dura, ruta, en_s, **x: dict(id="k%d" % i, pista=1, desde=desde, dura=dura, ruta=ruta, tipo="video",      # noqa: E731
                                                     en_s=en_s, **x)
    c = [v(1, 0, 60, m["v"], 2.0, ajuste="entera", efectos=[dict(tipo="relleno_lados")]),
         v(2, 60, 60, m["h"], 3.0, efectos=[dict(tipo="fondo_borroso", zoom=0.7, x=200, y=0)]),
         v(3, 120, 60, m["h"], 6.0, claves=k("zoom", (0, 1.0, "suave"), (59, 1.6, "suave")) + k("giro", (0, 0, "lineal"), (59, 20, "lineal"))),
         v(4, 180, 60, m["h"], 9.0, claves=k("x", (0, 0, "fija"), (30, -300, "fija")) + k("opacidad", (0, 1.0, "lineal"), (59, 0.3, "lineal"))),
         v(5, 240, 60, m["tc"], 5.0, velocidad=0.0),
         v(6, 300, 60, m["cabeza"], 2.0, giro_archivo=180),
         dict(id="k7", pista=1, desde=360, dura=60, tipo="color", color="#204060"),
         v(8, 420, 60, m["ancha"], 4.0, velocidad=0.5, entre_cuadros="mezcla", voltea="v"),
         dict(id="t1", pista=2, desde=130, dura=80, tipo="titulo", efectos=[dict(tipo="velo", fuerza=0.55, forma=dict(
             ancho=0.9, alto=0.27, suave=0.16, x=0.5, y=0.5))])]
    t = [dict(id="x1", clip="t1", desde=130, dura=80, texto="Primera línea", fuente="Great Vibes", tam=150, color="#FFFFFF", x=0.5, y=0.42),
         dict(id="x2", clip="t1", desde=130, dura=80, texto="SEGUNDA, CON <OTRA> LETRA", fuente="Montserrat", peso="Medium", tam=40,
              color="#FFD890", x=0.5, y=0.58)]
    a = [dict(id="a1", pista=1, desde=0, dura=300, ruta=m["mono"], en_s=2.0, db=0.0, de="sfx"),
         dict(id="a2", pista=2, desde=180, dura=60, ruta=m["h"], en_s=9.0, db=-3.0, de="voz", claves_db=[[0, -3], [30, 6], [59, -40]])]
    tr = [dict(pista=1, en=55, dura=10, corte=60, tipo="blanco"), dict(pista=1, en=115, dura=10, corte=120, tipo="barrido"),
          dict(pista=1, en=175, dura=10, corte=180, tipo="empuje"), dict(pista=1, en=235, dura=10, corte=240, tipo="otra", nombre="mWedding 3")]
    return dict(v=1, nombre="CALIBRACIÓN 2 %dx%d" % (ancho, alto), evento="PRUEBA EDITORES", fps=fps, ancho=ancho, alto=alto, cuadros=480,
                clips=c, transiciones=tr, textos=t, audio=a, marcas=[], pistas=dict(video=["TOMAS", "TÍTULOS"], audio=["SFX", "VOZ"]))


def de_vista_previa(j):
    """Una línea neutra a partir de una vista previa vieja (vista_previa.anotar): sirve de prueba con líneas de verdad."""
    f = float(j["fps"])
    q = lambda s: int(round(float(s) * f))      # noqa: E731
    cs, au = [], []
    for i, v in enumerate(j.get("video") or ()):
        a, b = q(v["t0"]), q(v["t1"])
        d = dict(id="c%d" % i, pista=int(v["pista"]), desde=a, dura=max(1, b - a), ruta=v["ruta"], en_s=v["src"],
                 tipo="foto" if v["ruta"].lower().endswith(ex.FOTOS) else "video",
                 velocidad=round(float(v.get("src_dur") or 0) / max(1e-6, (b - a) / f), 4) or 1.0)
        if abs(d["velocidad"] - 1) < 0.02:
            d["velocidad"] = 1.0
        if v.get("enc"):
            z, x, y = v["enc"]
            m = ex.medio(v["ruta"])
            un = max((m["w"] / float(m["h"] or 1)) * j["alto"] / j["ancho"], (m["h"] / float(m["w"] or 1)) * j["ancho"] / j["alto"])
            d.update(zoom=z, x=round(x * un, 2), y=round(y * un, 2))
        cs.append(d)
    for i, v in enumerate(j.get("audio") or ()):
        a, b = q(v["t0"]), q(v["t1"])
        au.append(dict(id="a%d" % i, pista=int(v["pista"]), desde=a, dura=max(1, b - a), ruta=v["ruta"], en_s=v["src"], db=0.0,
                       de="musica" if "MUSICA" in v["ruta"].upper() else "sfx"))
    tr = [dict(pista=1, en=q(s) - 4, dura=8, corte=q(s), tipo="disolver", nombre=n) for s, n in j.get("transiciones") or ()]
    return dict(v=1, nombre=j["nombre"], evento=j["nombre"].split(" - ")[0], fps=f, ancho=j["ancho"], alto=j["alto"], cuadros=q(j["dur"]),
                clips=cs, transiciones=tr, textos=[], audio=au, marcas=[])


def dtd(archivo, carpeta):
    """[] si el archivo cumple su DTD; si no, lo que incumple (sin lo que Premiere añade de lo suyo al xmeml)."""
    from lxml import etree
    arbol = etree.parse(archivo, etree.XMLParser(remove_blank_text=True))
    for e in arbol.iter():
        for a in [k for k in e.attrib if k not in ("id", "version")]:
            del e.attrib[a]
    for tag in ("pproTicksIn", "pproTicksOut", "cutPointTicks", "numOutputChannels"):
        for e in list(arbol.iter(tag)):
            e.getparent().remove(e)
    d = etree.DTD(os.path.join(carpeta, "xmeml_v5.dtd"))
    return [] if d.validate(arbol) else [str(e) for e in d.error_log.filter_from_errors()][:20]


def con_otio(archivo):
    """Lo que entiende OpenTimelineIO de ese archivo: [(pista, tipo, [(desde, dura, inicio en la toma, nombre)])] en cuadros."""
    import opentimelineio as o
    t = o.adapters.read_from_file(archivo, adapter_name="fcp_xml" if archivo.lower().endswith(".xml") else None)
    if not isinstance(t, o.schema.Timeline):
        t = next(x for x in t if isinstance(x, o.schema.Timeline))
    sal = []
    for p in t.tracks:
        fila = []
        for i in p:
            if isinstance(i, o.schema.Clip):
                r = i.trimmed_range_in_parent() or i.range_in_parent()
                fila.append((int(r.start_time.value), int(r.duration.value), round(i.source_range.start_time.to_seconds(), 3), i.name[:30]))
        sal.append((p.name, p.kind, fila))
    return sal


def _con_hueco(c, capas):
    """Un color con forma (velo, barras de cine) sale como una imagen con partes transparentes: que lo sea."""
    from PIL import Image
    corto = ex._corto(c["id"])
    f = next((os.path.join(capas, n) for n in os.listdir(capas) if corto in n), "") if capas else ""
    return bool(f) and Image.open(f).convert("RGBA").getextrema()[3][0] == 0


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--linea")
    ap.add_argument("--dtd")
    ap.add_argument("--otio", action="store_true")
    a = ap.parse_args()
    if a.linea:
        j = json.load(open(a.linea, encoding="utf-8"))
        lineas = [j if j.get("v") == 1 else de_vista_previa(j)]
    else:
        lineas = [calibracion(), calibracion(1920, 1080), calibracion_2()]
    mal = 0
    for ln in lineas:
        r = ex.exportar(ln, os.path.join(SALIDA, ex._seguro(ln["nombre"])))
        print("\n«%s»: %d tomas, %d textos, %d sonidos" % (ln["nombre"], len(ln["clips"]), len(ln["textos"]), len(ln["audio"])))
        for k in ("davinci", "premiere"):
            if not r.get(k):
                continue
            print("  %-9s %s (%.0f KB)" % (k, r[k], os.path.getsize(r[k]) / 1024.0))
            if a.dtd and r[k].endswith(".xml"):       # (el .otio no tiene DTD: lo juzga su propio lector)
                e = dtd(r[k], a.dtd)
                mal += len(e)
                print("    DTD:", "cumple" if not e else "\n      ".join(["NO CUMPLE"] + e))
            if a.otio:
                try:
                    for n, tipo, fila in con_otio(r[k]):
                        print("    otio %-6s %-12s %3d  %s" % (tipo, n, len(fila), fila[:3]))
                except Exception as e2:
                    mal += 1
                    print("    otio NO lo lee:", repr(e2)[:300])
        if r.get("premiere"):                         # (28-dic) toma por toma contra la línea, con un lector que no es el que lo escribe
            import revisar_premiere
            mal += revisar_premiere.decir(revisar_premiere.revisar([ln], r["premiere"]), "el de Premiere contra la línea")
        tapan = [c["nombre"] for c in ln["clips"] if c.get("tipo") == "color" and c.get("efectos") and not _con_hueco(c, r["capas"])]
        mal += len(tapan)                             # (25-dic: las barras de cine salían como un negro entero encima del video)
        if tapan:
            print("  MAL: tapan la imagen entera:", tapan)
        for x in r["avisos"]:
            print("  aviso:", x)
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())

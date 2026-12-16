# -*- coding: utf-8 -*-
"""
medidas_material.py - (15-dic, mejora 989 de las 1000) Qué medidas tiene cada archivo del material ya analizado, sin
abrir ningún archivo ni la IA: lee DATOS/analisis/material.json y cuenta, por medida, cuántos archivos la tienen y
cuántos no. Sirve para saber qué le falta a lo VIEJO (lo analizado no se vuelve a analizar: lo nuevo de una mejora
vale para material nuevo o se recalcula desde lo guardado) y qué quedó a medias tras un corte.

  python PROGRAMA/herramientas/medidas_material.py            el resumen (fotos y videos)
  python PROGRAMA/herramientas/medidas_material.py faltan X   los archivos a los que les falta la medida X
  python PROGRAMA/herramientas/medidas_material.py --json     lo mismo en JSON

Con TRAILER_DATOS mira esos datos (las pruebas).
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nucleo"))
import rutas  # noqa: E402

# (medida, de qué tipo, qué es). «nuevo»: solo la tiene el material analizado desde que existe (no se vuelve a medir)
MEDIDAS = (
    ("hora", "todos", "hora real"),
    ("nombre_original", "todos", "nombre con que llegó"),
    ("ia_tomas", "todos", "IA de las tomas (belleza, momentos clave, emoción)"),
    ("brillo", "foto", "luz"),
    ("nitidez", "foto", "nitidez"),
    ("dhash", "foto", "huella (copias y ráfagas)"),
    ("color", "todos", "color por cuadro"),
    ("mirada", "foto", "ojos y mirada"),
    ("florence", "foto", "descripción de la foto"),
    ("camara", "foto", "marca y modelo (EXIF)"),
    ("subseg", "foto", "centésimas del disparo (nuevo, 940)"),
    ("serie", "foto", "número de serie del cuerpo (nuevo, 940)"),
    ("iso", "foto", "ISO (nuevo, 940)"),
    ("calidad", "video", "nitidez/luz/movimiento cada 0,5 s"),
    ("temblor", "video", "temblor cada 0,5 s"),
    ("vista", "video", "lo que se ve (vista ligera)"),
    ("audio", "video", "nivel del sonido cada 0,5 s"),
    ("ia", "video", "IA local (Gemma)"),
    ("oido", "video", "el oído (aplausos, risas, habla)"),
    ("acciones", "video", "X-CLIP (acciones)"),
    ("rango", "video", "rango de color (nuevo, 954)"),
    ("pix_fmt", "video", "bits y croma (nuevo, 954)"),
    ("bitrate", "video", "bitrate (nuevo, 954)"),
    ("codificador", "video", "codificador del archivo (nuevo, 954; vale si lo trae)"),
    ("audio_dur", "video", "largo del audio (nuevo, 954)"),
)


def _tiene(d, campo):
    v = d.get(campo)
    if v is None or v == "" or v == [] or v == {}:
        return False
    return True


def _tipo(d):
    return "foto" if d.get("tipo") == "foto" else "video"


def leer():
    with open(os.path.join(rutas.ANALISIS, "material.json"), encoding="utf-8") as f:
        todo = json.load(f)
    return [v for v in (todo.get("cache") or {}).values() if isinstance(v, dict) and not v.get("error")]


def resumen(archivos):
    """[(medida, tipo, qué es, tienen, de cuántos)]"""
    out = []
    for campo, tipo, que in MEDIDAS:
        sel = [d for d in archivos if tipo == "todos" or _tipo(d) == tipo]
        if sel:
            out.append((campo, tipo, que, sum(1 for d in sel if _tiene(d, campo)), len(sel)))
    return out


def main():
    try:
        archivos = leer()
    except (OSError, ValueError) as ex:
        print("No hay material analizado en %s (%s)" % (rutas.ANALISIS, ex))
        return 0
    args = sys.argv[1:]
    if args[:1] == ["faltan"] and len(args) > 1:
        campo = args[1]
        tipo = next((t for c, t, _ in MEDIDAS if c == campo), "todos")
        for d in sorted(archivos, key=lambda d: d.get("nombre") or ""):
            if (tipo == "todos" or _tipo(d) == tipo) and not _tiene(d, campo):
                print(d.get("nombre"))
        return 0
    filas = resumen(archivos)
    if "--json" in args:
        print(json.dumps([{"medida": c, "tipo": t, "que": q, "tienen": n, "de": m} for c, t, q, n, m in filas],
                         ensure_ascii=False, indent=1))
        return 0
    n_f = sum(1 for d in archivos if _tipo(d) == "foto")
    print("Material analizado: %d fotos y %d videos (%s)" % (n_f, len(archivos) - n_f, rutas.ANALISIS))
    completas = 0
    for c, t, q, n, m in filas:
        falta = m - n
        completas += falta == 0
        print("  %-16s %-6s %5d de %-5d %s%s" % (c, t, n, m, q, "" if not falta else "  — faltan %d" % falta))
    print("Medidas completas: %d de %d" % (completas, len(filas)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

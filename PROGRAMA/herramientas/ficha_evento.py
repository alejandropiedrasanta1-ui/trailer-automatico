# -*- coding: utf-8 -*-
"""
ficha_evento.py - (21-dic, mejora 2476; «100 mejoras de análisis y metadatos», n.º 76) LA FICHA DEL EVENTO: una hoja
HTML en UN solo archivo (sin internet: estilos y miniaturas van dentro) con qué hay, qué sirve y por qué, momento por
momento. Para enseñarla a un cliente o pasarla a otro editor; desde el navegador, Imprimir > Guardar como PDF.

    python PROGRAMA/herramientas/ficha_evento.py <salida.html>
    python PROGRAMA/herramientas/ficha_evento.py <salida.html> --miniaturas        (saca las que falten: lee el material)
    python PROGRAMA/herramientas/ficha_evento.py <salida.html> --analisis <material.json> --tipo boda --evento "BODA 19"

Lee el análisis guardado (rutas.ANALISIS/material.json) y NO analiza nada: lo que dice de cada toma es lo mismo que el
programa escribe dentro del archivo (metadatos.campos_de: el resumen de una línea, las estrellas) y sus cortes
(receta.cortes). Las miniaturas son las que la ventana ya hizo (DATOS/miniaturas); sin «--miniaturas» no se abre ningún
archivo del material. No escribe nada más que la hoja.
"""
import base64
import html
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nucleo"))
import rutas  # noqa: E402

MOMENTOS = ("MAQUILLAJE", "IGLESIA", "FIESTA")
NOMBRE = {"MAQUILLAJE": "Preparativos", "IGLESIA": "Ceremonia", "FIESTA": "Fiesta", "": "Sin momento"}
COLOR = {"MAQUILLAJE": "#8e5bd0", "IGLESIA": "#3f9b63", "FIESTA": "#d0558f", "": "#8a8a8a"}   # = los de DaVinci
FOTOS_POR_MOMENTO = 18        # las mejores fotos de cada momento que salen con su tarjeta (el resto, en números)
MINIS_TOPE = 400              # miniaturas que caben en la hoja (cada una ~12 KB dentro del HTML)


def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def _reloj(s):
    s = int(round(float(s or 0)))
    return "%d:%02d" % (s // 60, s % 60) if s < 3600 else "%d h %02d min" % (s // 3600, s % 3600 // 60)


def _minutos(s):
    s = float(s or 0)
    return "%d s" % round(s) if s < 60 else "%d min %02d s" % (int(s) // 60, int(s) % 60)


def cargar(ruta=None):
    """El análisis guardado: {"items": [...], "fecha", "camaras", "momentos", "avisos"}."""
    ruta = ruta or os.path.join(rutas.ANALISIS, "material.json")
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def _corto(nombre):
    """«VIDEO HORIZONTAL 015 A-ROLL (…) (CEREMONIA) - EL SACERDOTE…» -> «VIDEO HORIZONTAL 015»."""
    import re
    m = re.match(r"^(FOTO|DRON|VIDEO HORIZONTAL|VIDEO VERTICAL) (\d{3,})", str(nombre or ""), re.I)
    return "%s %s" % (m.group(1).upper(), m.group(2)) if m else os.path.splitext(str(nombre or "?"))[0][:60]


def _mini_existente(it):
    """La miniatura que la ventana ya hizo de ese archivo (DATOS/miniaturas), o None. No abre el material."""
    try:
        import miniaturas
        n = miniaturas._clave(it["ruta"], None)
        p = os.path.join(miniaturas.carpeta(), n) if n else None
        return p if p and os.path.isfile(p) else None
    except Exception:
        return None


def modelo(analisis, tipo_evento=None, evento=None, hacer_minis=False, log=print):
    """Lo que la hoja enseña, ya contado: {"evento", "fecha", "tipo", "resumen", "momentos": [{...}], "fuera": [...]}."""
    items = [i for i in analisis.get("items") or [] if isinstance(i, dict) and i.get("ruta")]
    est = {}
    try:
        import motor
        est = motor.leer_estado() or {}
    except Exception:
        pass
    tipo_evento = tipo_evento or est.get("tipo_evento") or "xv"
    if not evento:
        evento = str(est.get("evento") or "").strip()
    if not evento:                                    # sin estado: la carpeta común del material
        try:
            evento = os.path.basename(os.path.dirname(os.path.commonpath([i["ruta"] for i in items])).rstrip("\\/")) \
                or os.path.basename(os.path.commonpath([i["ruta"] for i in items]))
        except Exception:
            evento = "Evento"
    videos = [i for i in items if i.get("tipo") != "foto"]
    notas = {}
    try:                                              # el papel y los cortes de cada toma (sin DaVinci, 1-3 s)
        import analizar_material as am
        mod_r, _ = am._receta()
        notas = mod_r.cortes(videos, tipo_evento)
    except Exception as ex:
        log("Aviso: la ficha va sin los cortes de cada toma (%s)." % ex)
    try:
        import metadatos
        metadatos._TIPO.update(t=time.time(), v=tipo_evento)
        ref_ia = metadatos.ref_evento(items)
    except Exception:
        metadatos, ref_ia = None, {}
    tomas = []
    for it in items:
        foto = it.get("tipo") == "foto"
        nota = notas.get(os.path.normcase(it["ruta"])) or {}
        campos = {}
        if metadatos is not None:
            try:
                ref = dict(ref_ia.get("foto" if foto else "video") or {})
                campos = metadatos.campos_de(it, None, it.get("caras"),
                                             {"cortes": nota.get("texto") or "", "papel": nota.get("papel") or ""}, ref)
            except Exception:
                campos = {}
        com = str(campos.get("comentario") or "")
        resumen = com.split(" | ")[0][9:] if com.startswith("RESUMEN: ") else str(campos.get("titulo") or "")
        fuera = bool(it.get("descartar")) or (it.get("ia") or {}).get("util") is False
        ver = "fuera" if fuera else (nota.get("veredicto") or ("buena" if foto else ""))
        buenos = sum(b - a for a, b in nota.get("buenos") or []) if not fuera else 0.0
        if not fuera and ver == "buena" and not foto:
            buenos = float(it.get("dur") or 0)
        por = str(it.get("por_descarte") or "").replace("ia: ", "") if fuera else \
            (str(nota.get("texto") or "") if ver in ("mala", "recortar") else "")
        tomas.append({"it": it, "foto": foto, "nombre": _corto(it.get("nombre")), "momento": it.get("momento") or "",
                      "resumen": resumen, "estrellas": int(campos.get("estrellas") or 0), "veredicto": ver, "por": por,
                      "buenos": buenos, "dur": float(it.get("dur") or 0), "papel": nota.get("papel") or "",
                      "a_mano": "DECIDIDO POR TI: " in com, "caras": len(it.get("caras") or []),
                      "nota": (metadatos._nota(it) if metadatos is not None else None) or 0.0,
                      "mini": _mini_existente(it), "hora": str(it.get("hora") or "")})
    momentos = []
    for m in list(MOMENTOS) + sorted({t["momento"] for t in tomas} - set(MOMENTOS)):
        suyas = [t for t in tomas if t["momento"] == m]
        if not suyas:
            continue
        v = sorted((t for t in suyas if not t["foto"]), key=lambda t: (t["hora"], t["nombre"]))
        f = [t for t in suyas if t["foto"]]
        f_bien = sorted((t for t in f if t["veredicto"] != "fuera"), key=lambda t: (-t["estrellas"], -t["nota"], t["nombre"]))
        horas = sorted(t["hora"][11:16] for t in suyas if len(t["hora"]) >= 16)
        momentos.append({
            "clave": m, "nombre": NOMBRE.get(m, m.capitalize()), "color": COLOR.get(m, COLOR[""]), "videos": v,
            "horas": (horas[0], horas[-1]) if horas else None,
            "dur": sum(t["dur"] for t in v), "sirve": sum(t["buenos"] for t in v),
            "veredictos": {k: sum(1 for t in v if t["veredicto"] == k) for k in ("buena", "recortar", "mala", "fuera")},
            "fotos": len(f), "fotos_fuera": sum(1 for t in f if t["veredicto"] == "fuera"),
            "fotos_estrellas": {e: sum(1 for t in f_bien if t["estrellas"] == e) for e in (5, 4, 3, 2, 1)},
            "mejores_fotos": f_bien[:FOTOS_POR_MOMENTO]})
    if hacer_minis:                                   # solo las de las tarjetas que salen y que la ventana no hizo ya
        try:
            import miniaturas
            faltan = [t for mo in momentos for t in mo["videos"] + mo["mejores_fotos"] if not t["mini"]][:MINIS_TOPE]
            hechas = miniaturas.varias([(t["it"]["ruta"], t["it"].get("tipo") or "video", None) for t in faltan], hilos=3)
            for t in faltan:
                t["mini"] = hechas.get(t["it"]["ruta"])
        except Exception as ex:
            log("Aviso: no se pudieron sacar las miniaturas (%s)." % ex)
    fuera = sorted((t for t in tomas if t["veredicto"] in ("fuera", "mala")), key=lambda t: (t["momento"], t["nombre"]))
    vids = [t for t in tomas if not t["foto"]]
    return {"evento": evento, "tipo": tipo_evento, "fecha": str(analisis.get("fecha") or ""),
            "camaras": analisis.get("camaras") or [], "avisos": [str(a) for a in analisis.get("avisos") or []],
            "videos": len(vids), "fotos": len(tomas) - len(vids), "dur": sum(t["dur"] for t in vids),
            "sirve": sum(t["buenos"] for t in vids), "con_cortes": bool(notas), "momentos": momentos, "fuera": fuera,
            "minis": sum(1 for mo in momentos for t in mo["videos"] + mo["mejores_fotos"] if t["mini"]),
            "a_mano": sum(1 for t in tomas if t["a_mano"])}


ESTILO = """
*{box-sizing:border-box}body{font:14px/1.45 'Segoe UI',system-ui,-apple-system,Arial,sans-serif;color:#1d1d1f;margin:0;
background:#f4f3f1}main{max-width:1180px;margin:0 auto;padding:28px 22px 60px}h1{font-size:30px;margin:0 0 2px}
h2{font-size:21px;margin:34px 0 4px;padding-left:12px;border-left:6px solid var(--c,#888)}h3{font-size:15px;margin:18px 0 8px;
color:#444}.sub{color:#666;margin:0 0 14px}.cifras{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0}
.cifra{background:#fff;border-radius:10px;padding:10px 16px;min-width:130px;box-shadow:0 1px 2px #0001}
.cifra b{display:block;font-size:22px}.cifra span{color:#666;font-size:12px}
.rejilla{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:12px}
.toma{background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 1px 2px #0001;break-inside:avoid;
border-top:4px solid var(--c,#888)}.toma img,.toma .sin{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;
background:#e3e1dd}.toma .sin{display:flex;align-items:center;justify-content:center;color:#8a8780;font-size:12px}
.toma .t{padding:9px 11px 11px}.toma .n{font-weight:600;font-size:13px;display:flex;justify-content:space-between;gap:6px}
.toma p{margin:5px 0 0;font-size:12.5px;color:#333}.toma .por{color:#8a4a00}.e{color:#c79200;letter-spacing:1px;
white-space:nowrap}.chip{display:inline-block;border-radius:20px;padding:1px 9px;font-size:11px;font-weight:600;
margin:6px 4px 0 0;background:#eee;color:#333}.chip.buena{background:#dff3e6;color:#17633a}
.chip.recortar{background:#fff0cf;color:#7a5400}.chip.mala,.chip.fuera{background:#fde0de;color:#8f1d15}
.chip.mano{background:#e3ebff;color:#1f3f99}table{border-collapse:collapse;width:100%;background:#fff;border-radius:10px;
overflow:hidden;box-shadow:0 1px 2px #0001}td,th{padding:6px 10px;text-align:left;font-size:12.5px;
border-bottom:1px solid #eee;vertical-align:top}th{background:#faf9f7;color:#555}.barra{height:8px;border-radius:5px;
background:#e3e1dd;overflow:hidden;margin-top:6px}.barra i{display:block;height:100%;background:var(--c,#3f9b63)}
footer{color:#888;font-size:12px;margin-top:36px}ul{margin:6px 0 0 18px;padding:0}
@media print{body{background:#fff}main{padding:0}.toma,.cifra,table{box-shadow:none;border:1px solid #ddd}h2{break-after:avoid}}
"""


def _img(ruta):
    try:
        with open(ruta, "rb") as f:
            return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode("ascii")
    except OSError:
        return ""


def _tarjeta(t, color):
    e = html.escape
    src = _img(t["mini"]) if t["mini"] else ""
    cab = '<img alt="" loading="lazy" src="%s">' % src if src else '<div class="sin">%s</div>' % e(t["nombre"])
    chips = []
    ver = {"buena": "Buena completa", "recortar": "Sirve, recortando", "mala": "Toma mala", "fuera": "Fuera"}.get(t["veredicto"])
    if ver and not (t["foto"] and t["veredicto"] == "buena"):
        chips.append('<span class="chip %s">%s</span>' % (t["veredicto"], ver))
    if t["papel"]:
        chips.append('<span class="chip">%s-roll</span>' % e(t["papel"]))
    if not t["foto"] and t["dur"]:
        chips.append('<span class="chip">%s%s</span>' % (_reloj(t["dur"]), " · sirven %s" % _minutos(t["buenos"])
                                                        if t["veredicto"] == "recortar" else ""))
    if t["caras"]:
        chips.append('<span class="chip">%d cara%s</span>' % (t["caras"], "" if t["caras"] == 1 else "s"))
    if t["a_mano"]:
        chips.append('<span class="chip mano">decidido por ti</span>')
    # el porqué ya va en el resumen («Toma mala, no usar: movida»); de las que se recortan, además, qué se quita
    quita = t["por"].split(" · ", 1)[1] if t["veredicto"] == "recortar" and " · " in t["por"] else ""
    por = '<p class="por">%s</p>' % e(quita[:1].upper() + quita[1:]) if quita else ""
    return ('<div class="toma" style="--c:%s">%s<div class="t"><div class="n"><span>%s</span><span class="e">%s</span></div>'
            '<p>%s</p>%s%s</div></div>') % (color, cab, e(t["nombre"]), "★" * t["estrellas"] + "☆" * (5 - t["estrellas"])
                                             if t["estrellas"] else "", e(t["resumen"]), por, "".join(chips))


def hoja(m):
    """El HTML entero (un solo archivo) del modelo de modelo()."""
    e = html.escape
    x = ['<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
         'initial-scale=1"><title>Ficha del evento · %s</title><style>%s</style></head><body><main>' % (e(m["evento"]), ESTILO)]
    x.append("<h1>%s</h1><p class='sub'>Ficha del evento%s · %s · hecha el %s con Tráiler automático %s</p>" % (
        e(m["evento"]), " del " + e(m["fecha"]) if m["fecha"] else "", e(str(m["tipo"]).upper()),
        time.strftime("%d/%m/%Y"), e(rutas.version())))
    pct = round(100.0 * m["sirve"] / m["dur"]) if m["dur"] else 0
    x.append('<div class="cifras">' + "".join('<div class="cifra"><b>%s</b><span>%s</span></div>' % c for c in (
        (m["videos"], "videos y tomas aéreas"), (m["fotos"], "fotos"), (_minutos(m["dur"]), "de video grabado"),
        ("%s (%d %%)" % (_minutos(m["sirve"]), pct) if m["con_cortes"] else "—", "de video que sirve"),
        (len(m["fuera"]), "tomas y fotos fuera"), (m["a_mano"], "decididas por ti"))) + "</div>")
    if m["camaras"]:
        x.append("<h3>Con qué se grabó</h3><ul>%s</ul>" % "".join(
            "<li>%s: %s archivos%s</li>" % (e(str(c.get("camara"))), c.get("archivos"),
                                           {"corregido": " (reloj corregido)", "dudoso": " (reloj dudoso)"}.get(c.get("reloj"), ""))
            for c in m["camaras"] if isinstance(c, dict)))
    for mo in m["momentos"]:
        v = mo["veredictos"]
        x.append('<h2 style="--c:%s">%s</h2>' % (mo["color"], e(mo["nombre"])))
        partes = []
        if mo["horas"]:
            partes.append("de %s a %s" % mo["horas"])
        if mo["videos"]:
            partes.append("%d videos (%s)" % (len(mo["videos"]), _minutos(mo["dur"])))
            if m["con_cortes"]:
                partes.append("sirven %s: %d buenas completas, %d recortando, %d malas, %d fuera" % (
                    _minutos(mo["sirve"]), v["buena"], v["recortar"], v["mala"], v["fuera"]))
        if mo["fotos"]:
            partes.append("%d fotos (%s%s)" % (mo["fotos"], ", ".join(
                "%d de %d★" % (n, k) for k, n in mo["fotos_estrellas"].items() if n),
                "; %d fuera" % mo["fotos_fuera"] if mo["fotos_fuera"] else ""))
        x.append("<p class='sub'>%s</p>" % e(" · ".join(partes)))
        if mo["videos"] and mo["dur"] and m["con_cortes"]:
            x.append('<div class="barra" style="--c:%s"><i style="width:%d%%"></i></div>' % (
                mo["color"], round(100.0 * mo["sirve"] / mo["dur"])))
        if mo["videos"]:
            x.append("<h3>Videos, en el orden del día</h3><div class='rejilla'>%s</div>" % "".join(
                _tarjeta(t, mo["color"]) for t in mo["videos"]))
        if mo["mejores_fotos"]:
            x.append("<h3>Las %d mejores fotos de %d</h3><div class='rejilla'>%s</div>" % (
                len(mo["mejores_fotos"]), mo["fotos"], "".join(_tarjeta(t, mo["color"]) for t in mo["mejores_fotos"])))
    if m["fuera"]:
        x.append('<h2 style="--c:#b3382c">Lo que queda fuera y por qué</h2><table><tr><th>Archivo</th><th>Momento</th>'
                 "<th>Qué es</th><th>Por qué</th></tr>%s</table>" % "".join(
                     "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                         e(t["nombre"]), e(NOMBRE.get(t["momento"], t["momento"])), e(t["resumen"].split(". ")[0][:110]),
                         e(t["por"] or ("descartada" if t["veredicto"] == "fuera" else "toma mala"))) for t in m["fuera"]))
    if m["avisos"]:
        x.append("<h3>Avisos del análisis</h3><ul>%s</ul>" % "".join("<li>%s</li>" % e(a) for a in m["avisos"][:20]))
    x.append("<footer>Lo que dice cada tarjeta es lo mismo que el programa escribe dentro de cada archivo (Propiedades &gt; "
             "Detalles). %s Para un PDF: Imprimir &gt; Guardar como PDF.</footer></main></body></html>" % (
                 "Miniaturas: %d." % m["minis"] if m["minis"] else
                 "Sin miniaturas guardadas: con «--miniaturas» se sacan (lee el material, no lo cambia)."))
    return "".join(x)


def hacer(salida, analisis=None, tipo_evento=None, evento=None, hacer_minis=False, log=print):
    """Escribe la hoja en `salida`. Devuelve el modelo (para contar lo que se puso)."""
    m = modelo(cargar(analisis), tipo_evento, evento, hacer_minis, log)
    texto = hoja(m)
    os.makedirs(os.path.dirname(os.path.abspath(salida)) or ".", exist_ok=True)
    tmp = salida + ".escribiendo"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    os.replace(tmp, salida)
    return m


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if not _mejora(2476):
        print("La ficha del evento está apagada (mejora 2476).")
        return 1
    op = {"--analisis": None, "--tipo": None, "--evento": None}
    resto, k = [], 0
    while k < len(argv):
        if argv[k] in op and k + 1 < len(argv):
            op[argv[k]] = argv[k + 1]
            k += 2
        else:
            resto.append(argv[k])
            k += 1
    salida = next((a for a in resto if not a.startswith("--")), None)
    if not salida:
        print(__doc__)
        return 1
    t0 = time.time()
    try:
        m = hacer(salida, op["--analisis"], op["--tipo"], op["--evento"], "--miniaturas" in resto)
    except FileNotFoundError as ex:
        print("No hay análisis guardado que leer (%s). Analiza el evento o pasa --analisis <material.json>." % ex)
        return 1
    print("Ficha de «%s»: %d videos y %d fotos en %d momentos; sirven %s de %s; %d fuera; %d miniaturas. %s (%.0f KB, %.1f s)"
          % (m["evento"], m["videos"], m["fotos"], len(m["momentos"]), _minutos(m["sirve"]), _minutos(m["dur"]),
             len(m["fuera"]), m["minis"], os.path.abspath(salida), os.path.getsize(salida) / 1024.0, time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

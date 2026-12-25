# -*- coding: utf-8 -*-
"""
probar_letras.py - (25-dic) Que ningún texto se salga del cuadro y que la letra manuscrita no vaya en mayúsculas (armado/letra_cabe.py). Minuto
y medio: sin DaVinci, sin tarjeta y con datos aparte.

    python PROGRAMA/herramientas/probar_letras.py                con lo de ahora: TODO BIEN, sale 0
    python PROGRAMA/herramientas/probar_letras.py --sin-reglas   sin las dos reglas, como antes: tiene que FALLAR (sale 1)

Pasa TODAS las letras del programa (recursos/fuentes) por las frases de todos los tipos de evento y por los nombres y lugares más largos, en
16:9 y en 9:16, por los mismos caminos que un armado (sobre el DaVinci de mentira, davinci_virtual, que guarda lo que se le pone):
  1. cada letra, sola: letra_cabe.cabe con los tamaños de los títulos;
  2. el diseño propio: nombre, tarjeta final, frases, actos y fecha (build_trailers.nuevo_texto);
  3. los títulos del molde con el texto de cada evento (textos_plantilla y, en 9:16, titulos_a_vertical);
  4. los captions dibujados (edicion_ref.png_linea);
  5. el nombre de la intro (intro_fotos);
  6. si DaVinci no crea la composición de un texto o de un velo, su clip no se queda vacío en la línea, y se dice.
Falla si uno ocupa más del 84 % del ancho, si sale por arriba o por abajo, si el subtítulo pisa el título o si una manuscrita va en mayúsculas.
Se mide dibujándolo con su letra, y la cuenta se compara antes con lo que miden siete títulos en DaVinci (MEDIDO).
"""
import glob
import json
import os
import shutil
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
ZONA = tempfile.mkdtemp(prefix="probar_letras_")
os.environ.update(TRAILER_CASA=ZONA, TRAILER_DATOS=os.path.join(ZONA, "datos"), TRAILER_PRIORIDAD="0", TRAILER_LIBERAR="0", TRAILER_AVISOS="0",
                  TRAILER_IA_DESCARGA="0", TRAILER_SIN_DAVINCI="1", TRAILER_EDITOR="propio", CUDA_VISIBLE_DEVICES="-1")
sys.path[:0] = [AQUI, os.path.join(PROG, "nucleo")]
import rutas  # noqa: E402  (pone las demás carpetas en sys.path)
import letra_cabe as letra  # noqa: E402
import textos_propios  # noqa: E402

TOPE, HOLGURA = 0.84, 0.006
# lo que miden de verdad en DaVinci 21.2.2 (25-dic): texto, letra, Size, separación, ancho del cuadro, píxeles de la tinta
MEDIDO = (("NUESTRA HISTORIA DE AMOR", "Great Vibes", 0.0902, 1.0, 1920, 2239), ("27 DE SEPTIEMBRE DE 2026", "Montserrat", 0.031, 1.349, 1920, 1031),
          ("QUE COMIENCE LA FIESTA", "Montserrat", 0.031, 1.349, 1920, 962), ("27 DE SEPTIEMBRE DE 2026", "Montserrat", 0.0496, 1.349, 1080, 928),
          ("QUE COMIENCE LA FIESTA", "Montserrat", 0.0496, 1.349, 1080, 866), ("NUESTRA BODA", "FogtwoNo5", 0.12053, 1.0, 1920, 1091),
          ("NUESTRA BODA", "FogtwoNo5", 0.13499, 1.0, 1080, 685))
NOMBRES = ("Ana", "Guadalupe Montserrat Hernández", "María Fernanda y Luis Alejandro", "MARÍA FERNANDA Y LUIS ALEJANDRO",
           "María Guadalupe de los Ángeles & José Francisco Alejandro")
LUGARES = ("", "27 de septiembre de 2026", "Sábado 27 de septiembre de 2026 · Parroquia Nuestra Señora de Guadalupe")
TIPOS = ("xv", "boda", "bautizo", "graduacion", "cumpleanos")
MAL, HECHAS = [], {}


def mira(donde, formato, texto, bien, que):
    HECHAS[donde] = HECHAS.get(donde, 0) + 1
    if not bien:
        MAL.append((donde, formato, texto.replace("\n", " / "), que))


def como_davinci():
    """La cuenta de letra_cabe contra lo que midió DaVinci."""
    for texto, fuente, tam, esp, ancho, px in MEDIDO:
        sale = letra.ancho(texto, fuente, "Regular", tam, esp) * ancho
        mira("como en DaVinci", "%d" % ancho, texto, abs(sale / px - 1.0) < 0.02, "%s: %d px de cuenta y %d en DaVinci" % (fuente, sale, px))


def tinta(texto, fuente, peso, cuerpo, espacio=1.0):
    """(ancho, alto) en píxeles de ese texto DIBUJADO: la tinta, con sus rabos, o lo que avanza la letra si es más."""
    from PIL import ImageFont
    f = ImageFont.truetype(textos_propios.archivo_fuente(fuente, peso), 200)
    an = 0.0
    for r in texto.split("\n"):
        x0, _y0, x1, _y1 = f.getbbox(r)
        an = max(an, max(x1 - x0, f.getlength(r)) + (espacio - 1.0) * sum(f.getmetrics()) / 0.797 * max(0, len(r) - 1))
    return an * cuerpo / 200.0, sum(f.getmetrics()) * 1.02 * (texto.count("\n") + 1) * cuerpo / 200.0


def reglas(donde, formato, texto, fuente, parte):
    mira(donde, formato, texto, parte <= TOPE + HOLGURA, "ocupa el %.0f %% del ancho (%s)" % (100 * parte, fuente))
    mira(donde, formato, texto, not (letra.es_manuscrita(fuente) and letra.en_mayusculas(texto)), "manuscrita en mayúsculas (%s)" % fuente)


def frases():
    """(tipo, texto) de todos los perfiles."""
    with open(os.path.join(PROG, "config", "perfiles_evento.json"), encoding="utf-8") as f:
        p = json.load(f)
    out = []

    def anda(t, o):
        if isinstance(o, str) and len(o) > 2:
            out.append((t, o.replace("{anio}", "2026").replace("{nombre}", NOMBRES[1]).replace("{fecha}", LUGARES[1])))
        elif isinstance(o, dict):
            for v in o.values():
                anda(t, v)
        elif isinstance(o, list):
            for v in o:
                anda(t, v)
    for t in TIPOS:
        for k in ("titulo", "frase", "actos", "plantilla", "capitulos", "frases", "gracias"):
            anda(t, (p.get(t) or {}).get(k))
    return p, sorted(set(out))


def letra_sola(todas):
    fuentes = sorted(glob.glob(os.path.join(rutas.RECURSOS, "fuentes", "*.[ot]tf")))
    from PIL import ImageFont
    largas = sorted({t for _, t in todas}, key=len)[-12:]
    textos = set(largas) | {t.upper() for t in largas} | set(NOMBRES) | {x for x in LUGARES if x}
    for f in fuentes:
        fam, peso = ImageFont.truetype(f, 20).getname()
        for vertical in (False, True):
            for t in textos:
                for tam in ((0.15, 0.085) if not vertical else (0.30, 0.12)):
                    x, s = letra.cabe(letra.como_se_escribe(t, fam), fam, peso, tam, vertical, crece=1.045)
                    an, _al = tinta(x, fam, peso, s * 1.045 * letra.cuerpo_de(fam, peso))
                    reglas("cada letra, sola", "9:16" if vertical else "16:9", x, fam, an)
    return len(fuentes)


def _linea_neutra(donde, tl, vertical):
    import davinci_virtual
    li = davinci_virtual.linea_de(tl)
    W, H, por_clip = li["ancho"], li["alto"], {}
    formato = "9:16" if H > W else "16:9"
    mira(donde, formato, tl.GetName(), (H > W) == vertical, "la línea no es de ese formato")
    for t in li["textos"]:
        if t["texto"].upper().startswith("TEXTO "):       # los huecos del molde: el armado los llena o los apaga
            continue
        det = t.get("detalle") or {}
        cuerpo = t["tam"] * max(1.0, float(det.get("crece") or 1.0))
        an, al = tinta(t["texto"], t["fuente"], t["peso"], cuerpo, max(det.get("espacio") or [1.0]))
        izq, der = t["x"] - an / W / 2.0, t["x"] + an / W / 2.0
        reglas(donde, formato, t["texto"], t["fuente"], an / W)
        mira(donde, formato, t["texto"], izq >= 0.04 and der <= 0.96, "sale por un lado (%.2f a %.2f)" % (izq, der))
        arriba, abajo = t["y"] - al / H / 2.0, t["y"] + al / H / 2.0
        mira(donde, formato, t["texto"], arriba >= 0.01 and abajo <= 0.99, "sale por arriba o por abajo (%.2f a %.2f)" % (arriba, abajo))
        por_clip.setdefault(t["clip"], {})[t["estilo"]] = (t, cuerpo)
    for par in por_clip.values():                         # el subtítulo, debajo del título y sin pisarlo (de letra a letra)
        if "escritura" in par and "subtitulo" in par:
            (a, ca), (b, cb) = par["escritura"], par["subtitulo"]
            pie = a["y"] * H + (0.63 * a["texto"].count("\n") + 0.30) * ca
            cima = b["y"] * H - (0.61 * b["texto"].count("\n") + 0.36) * cb
            mira(donde, formato, b["texto"], cima >= pie, "el subtítulo pisa el título «%s» (%.0f px)" % (a["texto"].replace("\n", " / "), pie - cima))


def _proyecto(resolve, nombre, vertical):
    p = resolve.GetProjectManager().CreateProject(nombre)
    for k, v in (("timelineResolutionWidth", 1080 if vertical else 1920), ("timelineResolutionHeight", 1920 if vertical else 1080),
                 ("timelineFrameRate", 24)):
        p.SetSetting(k, str(v))
    return p


def diseno_propio(resolve, perfiles, todas):
    import bt_suelto
    for vertical in (False, True):
        bt = bt_suelto.cargar(FORMATO="vertical" if vertical else "horizontal", resolve=resolve)
        p = _proyecto(resolve, "LETRAS %s" % ("V" if vertical else "H"), vertical)
        mp = p.GetMediaPool()
        png = bt["png_texto"](mp, mp.GetRootFolder(), vertical)
        cosas = [("TEXTO FRASE", t, "", True) for _, t in todas]
        for t in TIPOS:
            perfil = perfiles[t]
            cosas += [("TEXTO ACTO 3", a[0], a[1], False) for a in (perfil.get("actos") or {}).values()]
            cosas.append(("TEXTO NOMBRE XV", perfil.get("titulo"), str(perfil.get("frase")).replace("{anio}", "2026"), False))
        for n in NOMBRES:
            cosas += [("TEXTO NOMBRE XV", n, x, False) for x in LUGARES] + [("TEXTO FINAL", n, x, False) for x in LUGARES]
        for a in range(0, len(cosas), 60):
            tl = mp.CreateEmptyTimeline("LETRAS %s %d" % (vertical, a))
            p.SetCurrentTimeline(tl)
            for k, (nombre, p1, p2, frase) in enumerate(cosas[a:a + 60]):
                bt["NOMBRE_XV"] = p1 if nombre in ("TEXTO NOMBRE XV", "TEXTO FINAL") and p1 in NOMBRES else ""
                if not bt["nuevo_texto"](tl, mp, png, 1, k * 100, 96, nombre, p1, p2, frase, 24):
                    mira("diseño propio", "9:16" if vertical else "16:9", p1, False, "no se pudo poner")
                elif nombre == "TEXTO FINAL":             # la tarjeta final va en el tercio de abajo (titulos)
                    bt["disenar_titulo"](tl.GetItemListInTrack("video", 1)[-1], p1, p2, abajo=True)
            _linea_neutra("diseño propio", tl, vertical)


def molde(resolve, perfiles):
    import bt_suelto
    pm = resolve.GetProjectManager()
    for vertical in (False, True):
        bt = bt_suelto.cargar(FORMATO="vertical" if vertical else "horizontal", resolve=resolve)
        nombre = "MOLDE %s" % ("V" if vertical else "H")
        pm.ImportProject(rutas.PLANTILLAS_DRP, nombre)
        p = pm.LoadProject(nombre)
        base = p.GetTimelineByIndex(1)
        for tipo in TIPOS:
            tl = base.DuplicateTimeline("MOLDE %s" % tipo)
            p.SetCurrentTimeline(tl)
            if vertical:
                bt["poner_vertical"](tl)
            perfil = json.loads(json.dumps(perfiles[tipo]).replace("{anio}", "2026"))
            bt["textos_plantilla"](tl, perfil)
            if vertical:
                bt["titulos_a_vertical"](tl)
            _linea_neutra("títulos del molde", tl, vertical)


def captions(todas):
    import edicion_ref
    from PIL import Image
    edicion_ref.SOMBRA = 0                                # (la sombra no cuenta y es lo que tarda)
    fuentes = sorted({f for fs in edicion_ref.FUENTES.values() for f in fs})
    textos = sorted({t for _, t in todas}, key=len)[-3:] + list(NOMBRES[-2:])
    for (an, al), caja in (((540, 960), [0.2, 0.45, 0.8, 0.50]), ((960, 540), [0.3, 0.45, 0.7, 0.53])):          # (a medio tamaño: más rápido)
        for original in ("Un día para siempre", "LUIS & LESBIA"):
            for f in fuentes:
                for t in textos:
                    cap = {"texto": original, "caja": caja, "color": "#FFFFFF", "estilo": "normal", "fuente": f, "a_mano": True}
                    im = Image.open(edicion_ref.png_linea(cap, an, al, t)).getchannel("A").point(lambda v: 255 if v > 200 else 0)
                    b = im.getbbox() or (0, 0, 0, 0)
                    dice = letra.como_se_escribe(t.upper() if original.isupper() else t, f)
                    mira("captions", "9:16" if al > an else "16:9", t, (b[2] - b[0]) / float(an) <= TOPE + HOLGURA and b[0] > 0 and b[2] < an,
                         "ocupa el %.0f %% del ancho (%s)" % (100.0 * (b[2] - b[0]) / an, f))
                    mira("captions", "9:16" if al > an else "16:9", dice, not (letra.es_manuscrita(f) and letra.en_mayusculas(dice)),
                         "manuscrita en mayúsculas (%s)" % f)


def intro():
    import cv2
    import numpy as np
    import intro_fotos

    class L:
        pass
    L.cv2, L.np = cv2, np
    for clave in intro_fotos.ESTILOS:
        for n in NOMBRES:
            for sub in LUGARES[1:]:
                tx = intro_fotos.texto_apertura(n, sub)
                t = intro_fotos._Texto(L, clave, tx, 80, 24)
                mira("intro", "16:9", tx[0], t.ancho1 / 1920.0 <= TOPE + HOLGURA, "ocupa el %.0f %% del ancho" % (100 * t.ancho1 / 1920.0))
                mira("intro", "16:9", sub, 2 * t.medio2 / 1920.0 <= 0.90, "la línea de abajo ocupa el %.0f %%" % (200 * t.medio2 / 1920.0))
                mira("intro", "16:9", tx[0], t.bloque or not letra.en_mayusculas(tx[0]), "manuscrita en mayúsculas")


def vacios(resolve):
    """DaVinci no crea la composición: ni el que pone el texto ni la revisión de antes del render dejan ese clip vacío y callado."""
    import bt_suelto
    import davinci_virtual
    import revision_previa
    bt = bt_suelto.cargar(FORMATO="horizontal")
    bt["resolve"], dicho = resolve, []
    p = _proyecto(resolve, "VACIOS", False)
    mp = p.GetMediaPool()
    png = bt["png_texto"](mp, mp.GetRootFolder(), False)
    tl = mp.CreateEmptyTimeline("VACIOS")
    p.SetCurrentTimeline(tl)
    crea, espera, avisa = davinci_virtual.TimelineItem.AddFusionComp, bt["time"].sleep, bt["aviso"]
    try:
        davinci_virtual.TimelineItem.AddFusionComp = lambda self: None
        bt["aviso"], bt["time"].sleep = lambda s: dicho.append(str(s)), lambda s: None
        ok = bt["nuevo_texto"](tl, mp, png, 1, 0, 96, "TEXTO FRASE", "Para siempre", "", True, 24)
        mira("clips vacíos", "16:9", "nuevo_texto", not ok and not tl.GetItemListInTrack("video", 1), "dejó el clip vacío en la línea")
        mira("clips vacíos", "16:9", "nuevo_texto", any("TEXTO FRASE" in s for s in dicho), "no lo dijo")
    finally:
        davinci_virtual.TimelineItem.AddFusionComp, bt["time"].sleep, bt["aviso"] = crea, espera, avisa
    bt["nuevo_texto"](tl, mp, png, 1, 0, 96, "TEXTO FRASE", "Para siempre", "", True, 24)
    st = tl.GetStartFrame()
    x = mp.AppendToTimeline([{"mediaPoolItem": png, "startFrame": 0, "endFrame": 47, "trackIndex": 1, "recordFrame": st + 200, "mediaType": 1}])[0]
    x.SetName("VELO PLANTILLA")
    with tempfile.TemporaryDirectory() as d:                 # y un título que puso la persona: su imagen, con un nombre como los del programa
        from PIL import Image
        Image.new("RGBA", (64, 36), (255, 255, 255, 255)).save(os.path.join(d, "TEXTO NOVIOS.png"))
        suyo = mp.ImportMedia([os.path.join(d, "TEXTO NOVIOS.png")])[0]
        s = mp.AppendToTimeline([{"mediaPoolItem": suyo, "startFrame": 0, "endFrame": 47, "trackIndex": 1, "recordFrame": st + 300, "mediaType": 1}])[0]
        s.SetName("TEXTO NOVIOS")
        dicho = []
        vio = revision_previa.avisar_vacios(tl, dicho.append)
        quedan = [i.GetName() for i in tl.GetItemListInTrack("video", 1)]
    mira("clips vacíos", "16:9", "avisar_vacios", vio == ["VELO PLANTILLA"] and quedan == ["TEXTO FRASE", "VELO PLANTILLA", "TEXTO NOVIOS"],
         "vio %s y quedan %s" % (vio, quedan))
    mira("clips vacíos", "16:9", "avisar_vacios", len(dicho) == 1 and "VELO PLANTILLA" in dicho[0], "no lo dijo: %s" % dicho)
    cuenta = davinci_virtual.TimelineItem.GetFusionCompCount
    try:                                                     # DaVinci no contesta: no se sabe, así que no se dice nada
        davinci_virtual.TimelineItem.GetFusionCompCount = lambda self: None
        mira("clips vacíos", "16:9", "avisar_vacios", not revision_previa.avisar_vacios(tl, dicho.append), "dijo que está vacío sin saberlo")
    finally:
        davinci_virtual.TimelineItem.GetFusionCompCount = cuenta


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--sin-reglas" in sys.argv:                        # como antes del 25-dic
        letra.cabe = lambda texto, fuente, peso="Regular", tam=0.1, *_a, **_k: (str(texto or ""), tam)
        letra.como_se_escribe = lambda texto, *_a, **_k: str(texto or "")
    import davinci_virtual
    t0 = time.time()
    resolve = davinci_virtual.scriptapp("Resolve")
    perfiles, todas = frases()
    como_davinci()
    n = letra_sola(todas)
    print("%d letras del programa, %d frases, %d nombres" % (n, len(todas), len(NOMBRES)))
    diseno_propio(resolve, perfiles, todas)
    molde(resolve, perfiles)
    captions(todas)
    intro()
    vacios(resolve)
    print("en %.0f s" % (time.time() - t0))
    for donde, k in HECHAS.items():
        malas = [m for m in MAL if m[0] == donde]
        print("%s  %-18s %6d comprobaciones%s" % ("BIEN" if not malas else "MAL ", donde, k, "" if not malas else ", %d fallan" % len(malas)))
        for m in sorted(set(malas), key=lambda m: m[3], reverse=True)[:6]:
            print("        %s  «%s»: %s" % (m[1], m[2][:70], m[3]))
    print("TODO BIEN" if not MAL else "FALLA: %d" % len(MAL))
    sys.stdout.flush()
    shutil.rmtree(ZONA, ignore_errors=True)
    os._exit(1 if MAL else 0)


if __name__ == "__main__":
    main()

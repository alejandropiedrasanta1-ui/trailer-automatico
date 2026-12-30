# -*- coding: utf-8 -*-
"""
metadatos.py - Los METADATOS VISIBLES de cada video analizado, DENTRO del archivo original (MP4 / MOV).

(18-nov, la persona: «no hay metadatos en los videos y deberían estar») El analisis ya viajaba con cada archivo en un
flujo oculto de NTFS («video.mp4:trailer», analizar_material._incrustar), pero eso no se ve en Windows ni en ningun
programa. Aqui se escribe lo que se entiende de la toma como etiquetas normales del contenedor (iTunes / QuickTime
«udta/meta/ilst»): titulo (que pasa), comentario (momento · escena · belleza · si sirve) y palabras clave. Se ven en
Propiedades > Detalles del Explorador, en DaVinci, VLC, MediaInfo o ffprobe.

COMO, para no arriesgar el original:
  - Solo se toca la CABECERA («moov»), que en los videos de camara, celular y dron va DESPUES de la imagen («mdat»):
    la imagen y el sonido no se mueven ni se reescriben (ni un byte), y los indices siguen valiendo.
  - Antes de escribir se guarda la cola original del archivo (desde «moov») en «.trailer/original/» de su carpeta:
    restaurar(ruta) lo deja exactamente como estaba.
  - Si la cabecera va ANTES de la imagen (videos exportados, «faststart») no se toca: devolveria False.
  - La fecha del archivo (la hora de la camara) se conserva.
El archivo crece unos cientos de bytes: quien lo llama (analizar_material) cambia su clave nombre|tamaño.

    python PROGRAMA/analisis/metadatos.py leer <video>
    python PROGRAMA/analisis/metadatos.py restaurar <video>
    python PROGRAMA/analisis/metadatos.py restaurar --carpeta <carpeta>   (todo lo de la carpeta, y quita «:trailer»)
    python PROGRAMA/analisis/metadatos.py comprobar <archivo>             (¿se abre y lo escrito se lee desde fuera?)
    python PROGRAMA/analisis/metadatos.py todo <archivo>                  (lo de dentro o, si no, lo del archivo de al lado)

(21-dic, «100 mejoras de análisis y metadatos», 65-75, cada una con su interruptor 2465-2475) El comentario empieza con
un RESUMEN de una línea y lleva DECIDIDO POR TI, LUGAR, los grupos de los datos derivados (derivados.lineas), VERSIÓN e
HISTORIAL; en las fotos, además, las palabras clave sumadas a las que ya traiga, el color de etiqueta, las personas y
el lugar en sus campos estándar (xmp:Label, Iptc4xmpExt:PersonInImage, Iptc4xmpCore:Location). Al escribir se sella la
versión y se lleva el historial (_sellar), 1 de cada 20 se comprueba con ffprobe (comprobar) y lo que no se puede
escribir dentro queda en «.trailer/metadatos/<archivo>.trailer.json» (escribir_al_lado).
"""
import os
import struct
import sys

MARCA = "Tráiler automático"


def _mejora(n):
    """El interruptor de cada mejora (nucleo/mejoras.py); sin él (script suelto), encendida."""
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True
RESPALDO = os.path.join(".trailer", "original")


def se_puede_escribir():
    """(15-dic) False con TRAILER_NO_ESCRIBIR_MATERIAL=1 (las pruebas en seco: storyboard.py y probar_en_seco.py lo
    ponen): ni etiquetas, ni respaldo en .trailer/original, ni restaurar; leer sigue igual."""
    return os.environ.get("TRAILER_NO_ESCRIBIR_MATERIAL", "").strip() != "1"
CLAVES = {"titulo": b"\xa9nam", "comentario": b"\xa9cmt", "descripcion": b"desc", "etiquetas": b"keyw"}
EXT = (".mp4", ".mov", ".m4v")


def _med(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def _t(seg):
    return "%d:%02d" % (int(seg) // 60, int(seg) % 60)


def _pct(x, xs):
    """Que parte de xs (ordenada) queda por debajo de x: 0-1, o None."""
    if not isinstance(x, (int, float)) or not xs:
        return None
    import bisect
    return (bisect.bisect_left(xs, x) + bisect.bisect_right(xs, x)) / (2.0 * len(xs))


NOMBRES_CLAVE = {"bendicion": "bendición"}
EMO_FUERTE = 0.9                  # emocion en las caras (HSEmotion, 0-1): la mediana de las fotos del XV 21-nov es 0,76


def _nota(item):
    """La estetica (LAION, 1-10) de una foto, o de una toma lo mejor de ella (la media de su mitad de arriba)."""
    notas = [x for x in (item.get("ia_tomas") or {}).get("nota") or [] if isinstance(x, (int, float))]
    if not notas:
        return None
    if len(notas) > 3:
        notas = sorted(notas)[len(notas) // 2:]
    return sum(notas) / len(notas)


def _cal(item):
    cal = [x for x in (item.get("ia_tomas") or {}).get("cal") or [] if isinstance(x, (int, float))]
    return sorted(cal)[len(cal) // 2] if cal else None


def ref_evento(items):
    """{"foto"|"video": {"notas": [...], "cals": [...]}} ordenadas: contra eso se dicen la belleza y la calidad de cada
    archivo (las fotos contra las fotos; videos y dron contra los videos)."""
    out = {"foto": {"notas": [], "cals": []}, "video": {"notas": [], "cals": []}}
    for it in items:
        g = out["foto" if it.get("tipo") == "foto" else "video"]
        n, c = _nota(it), _cal(it)
        if n is not None:
            g["notas"].append(n)
        if c is not None:
            g["cals"].append(c)
    for g in out.values():
        g["notas"].sort()
        g["cals"].sort()
    return out


_EVENTO = {"t": 0.0, "v": ""}
_CARPETA_MOMENTO = {"MAQUILLAJE": "01 MAQUILLAJE", "IGLESIA": "02 IGLESIA", "FIESTA": "03 FIESTA"}   # = build_trailers


def poner_evento(nombre):
    """(25-dic, mejora 3081; MEDIDO en la boda 62: 864 archivos reescritos al rearmar) El nombre que va a llevar el evento,
    dicho por quien escribe los metadatos: el estado del programa lo tiene recién al TERMINAR de armar, y la primera vez salían
    sin nombre (o con el del evento de antes) y al rearmar se reescribían todos. '' o None: otra vez el del estado."""
    _EVENTO["dicho"] = str(nombre or "").strip()


def _evento():
    """El nombre del evento (se recuerda 30 s, como _tipo_evento)."""
    import time
    if _EVENTO.get("dicho"):
        return _EVENTO["dicho"]
    if time.time() - _EVENTO["t"] > 30:
        try:
            import motor
            _EVENTO["v"] = str(motor.leer_estado().get("evento") or "").strip()
        except Exception:
            _EVENTO["v"] = ""
        _EVENTO["t"] = time.time()
    return _EVENTO["v"]


def _carpetas(item):
    """(20-dic, mejora 2380; la persona: «deja carpetas en los metadatos para que no se pierdan nunca») A qué carpeta
    pertenece cada foto y video, escrito DENTRO del archivo: el evento, la carpeta en la que llegó («carpeta_original»,
    que el análisis anota una vez y no cambia aunque se mueva) y su carpeta del media pool de DaVinci (la misma que arma
    `build_trailers.organizar_pool`: 03 VIDEO o 04 FOTOS / evento / momento / CAMARA, CELULAR o DRON). Si los archivos se
    mezclan o se pasan a otro disco sueltos, cada uno sigue diciendo de dónde es."""
    evento = _evento()
    partes = []
    if evento:
        partes.append("evento " + evento)
    orig = str(item.get("carpeta_original") or "").strip()
    if orig:
        partes.append("llegó en " + orig)
    mom = "99 DESCARTADOS" if item.get("descartar") else _CARPETA_MOMENTO.get(str(item.get("momento") or ""))
    if mom:
        foto = item.get("tipo") == "foto"
        fuente = "" if foto else ("DRON" if item.get("tipo") == "dron" or item.get("origen_hora") == "dji"
                                  else "CELULAR" if item.get("origen_hora") == "iphone" else "CAMARA")
        partes.append("en DaVinci " + " / ".join(x for x in ("04 FOTOS" if foto else "03 VIDEO", evento, mom, fuente) if x))
    return " · ".join(partes)


_TIPO = {"t": 0.0, "v": None}


def _tipo_evento():
    """xv / boda / ... (se recuerda 30 s: campos_de se llama una vez por archivo)."""
    import time
    if time.time() - _TIPO["t"] > 30:
        try:
            import motor
            _TIPO["v"] = motor.leer_estado().get("tipo_evento")
        except Exception:
            _TIPO["v"] = None
        _TIPO["t"] = time.time()
    return _TIPO["v"]


def _clip(item, ref=None):
    """(1-dic, «mejora el análisis y la incrustación de metadatos») Lo que vio la IA de las tomas (ia_tomas.py: CLIP +
    LAION, SigLIP, HSEmotion) y no llegaba a los metadatos: en el XV 21-nov las 343 fotos no pasan por Gemma
    (MAX_FOTOS_IA) y su comentario no decia que se ve, ni que tan bonita es, ni si hay emocion o un momento clave.
    Devuelve (partes del CONTENIDO, etiquetas, puntaje 0-1 para las estrellas o None). La belleza se da contra las
    demas fotos (o tomas) del MISMO evento (ref «notas»): LAION da 4,3-6,1 en todo un evento y el numero solo no dice nada."""
    t = item.get("ia_tomas") or {}
    nota = _nota(item)
    if nota is None:
        return [], [], None
    paso = float(t.get("paso") or 0)
    partes, et = [], []
    ref = ref or {}
    p_nota = _pct(nota, ref.get("notas"))
    txt = ("estética IA %.1f de 10" % nota).replace(".", ",")
    if p_nota is not None:
        txt += " (mejor que el %d %% del evento)" % round(100 * p_nota)
        if p_nota >= 0.9:
            et.append("de las más bonitas")
    partes.append(txt)
    emo = [x for x in t.get("emo") or [] if isinstance(x, (int, float))]
    pico = max(emo) if emo else 0.0
    if pico >= EMO_FUERTE:
        cuando = (" en %s" % _t(emo.index(pico) * paso)) if paso and len(emo) > 1 else ""
        partes.append("emoción en las caras %d %%%s" % (round(100 * pico), cuando))
        et.append("emoción")
    clave = {}
    for x in t.get("clave") or []:
        if len(x) > 1 and x[1]:
            clave.setdefault(NOMBRES_CLAVE.get(x[1], x[1]), []).append(float(x[0] or 0))
    if clave:
        partes.append("momentos clave: " + ", ".join(
            (k + (" (%s)" % ", ".join(_t(s) for s in ts[:3]) if paso else "")) for k, ts in sorted(clave.items())))
        et.extend(sorted(clave))
    if clave and _mejora(2596):                   # (22-dic) en las palabras clave, solo lo que CLIP ve de verdad en la toma
        caps = _capitulos(item)
        muestras = max(1, len([x for x in t.get("nota") or [] if x is not None]))
        flojas = [k for k, ts in clave.items() if caps is not None and k not in caps and len(ts) < CLIP_PARTE * muestras]
        et = [e for e in et if e not in flojas]
    c = _cal(item)
    p_cal = None
    if c is not None:
        p_cal = _pct(c, ref.get("cals"))
        partes.append("calidad de imagen IA %d %%" % round(100 * c))
    gente = [x for x in t.get("gente") or [] if isinstance(x, (int, float))]
    if gente and sorted(gente)[len(gente) // 2] < 0.3:
        partes.append("sin gente (detalle o lugar)")
        et.append("detalle")
    # (16-dic, mejora 2301) lo que vio SigLIP 2 en palabras (ia_tomas.vistas_de): a las Palabras clave, para buscar
    # en DaVinci en español lo que Gemma no nombró (vestido colgado, letras LOVE, velo…)
    vistas = [str(x[0]) for x in t.get("vistas") or [] if isinstance(x, (list, tuple)) and x and x[0]
              and (len(x) < 2 or not _mejora(2338) or float(x[1] or 0) >= VISTA_ETIQUETA)]
    if vistas:
        partes.append("se ve: " + ", ".join(vistas))
        et.extend(v for v in vistas if v not in et)
    if p_nota is None:
        return partes, et, None
    puntaje = 0.6 * p_nota + 0.25 * (p_cal if p_cal is not None else 0.5) + (0.15 if pico >= EMO_FUERTE else 0.0)
    return partes, et, puntaje


def _estrellas(item, sirve, ref=None, clip=None):
    """(24-nov) De 1 a 5 estrellas, para ordenar y buscar en el Explorador de Windows. Con la «belleza» de la IA (1-10):
    la mitad, hacia arriba. Sin ella (las fotos de un evento grande no pasan por la IA): 3, +1 si sale la persona
    festejada, +1 / -1 por su nitidez contra la tipica del evento, -1 si tiene luces quemadas; ojos cerrados, a lo
    sumo 2. Lo que no sirve: 1."""
    if not sirve:
        return 1
    b = (item.get("ia") or {}).get("belleza")
    if isinstance(b, (int, float)) and b > 0:
        return max(1, min(5, int((min(10, b) + 1) // 2)))
    if clip is not None:
        # (1-dic) con la IA de las tomas: estetica (LAION) y calidad (SigLIP) contra el resto del evento y la emocion;
        # 2 a 5, y encima lo de siempre (festejada, luces quemadas, ojos cerrados)
        e = 5 if clip >= 0.8 else 4 if clip >= 0.6 else 3 if clip >= 0.33 else 2
        if item.get("prota") and e < 4 and clip >= 0.45:          # la festejada: un poco arriba, no a 5 por si sola
            e += 1
        if isinstance(item.get("quemado"), (int, float)) and item["quemado"] >= 0.10:
            e -= 1
        if (item.get("mirada") or {}).get("ojos_cerrados"):
            e = min(e, 2)
        return max(1, min(5, e))
    e = 3
    if item.get("prota"):
        e += 1
    nit, tipica = item.get("nitidez"), (ref or {}).get("nitidez")
    if isinstance(nit, (int, float)) and tipica:
        e += 1 if nit >= 1.3 * tipica else -1 if nit < 0.55 * tipica else 0
    if isinstance(item.get("quemado"), (int, float)) and item["quemado"] >= 0.10:
        e -= 1
    if (item.get("mirada") or {}).get("ojos_cerrados"):
        e = min(e, 2)
    return max(1, min(5, e))


def _porque_foto(item, estrellas, ref=None):
    """(28-dic, mejora 3231; la persona: «que diga por qué sirve o no sirve») Detrás de las estrellas de una foto, lo que de verdad
    las sube o las baja, con lo YA medido: quién sale, si sonríen, su belleza contra el resto del evento, la ráfaga, la luz, lo
    movida y los ojos. Nada dudoso: una sonrisa sin emoción en la cara, o poca nitidez con buena calidad (fondo desenfocado a
    propósito), no se dicen. "" si no hay nada que decir."""
    if not _mejora(3231):
        return ""
    d, sube, baja = _der(item), [], []
    pareja = set(d.get("pareja") or ())
    if str(_tipo_evento() or "").lower() == "boda":
        if pareja:
            sube.append("salen los novios" if {"novia", "novio"} <= pareja else "sale la novia" if "novia" in pareja else "sale el novio")
    elif item.get("prota"):
        sube.append("sale la persona festejada")
    emo = [x for x in (item.get("ia_tomas") or {}).get("emo") or () if isinstance(x, (int, float))]
    if d.get("sonrisa") and emo and max(emo) >= 0.5:
        varias = int(d.get("n_caras") or 0) != 1
        sube.append(("se ríen" if varias else "se ríe") if d["sonrisa"] == "rie" else "sonríen" if varias else "sonríe")
    n, c = _nota(item), _cal(item)
    p = _pct(n, (ref or {}).get("notas"))
    if p is not None and p >= 0.8:
        sube.append("es de las más bonitas del evento")
    if d.get("mejor_de_rafaga"):
        sube.append("es la mejor de %d casi iguales" % int(d.get("rafaga_n") or 2))
    if p is not None and 0.6 <= p < 0.8:
        sube.append("es más bonita que la mayoría")
    if (item.get("mirada") or {}).get("ojos_cerrados"):
        baja.append("puede tener los ojos cerrados")
    if isinstance(item.get("quemado"), (int, float)) and item["quemado"] >= 0.10:
        baja.append("tiene luces quemadas")
    if d.get("luz_cara") in ("oscura", "reventada"):
        baja.append("las caras están oscuras" if d["luz_cara"] == "oscura" else "las caras están quemadas por la luz")
    nit, tipica = item.get("nitidez"), (ref or {}).get("nitidez")
    if isinstance(nit, (int, float)) and tipica and nit < 0.55 * tipica and c is not None and c < 0.5:
        baja.append("es poco nítida")
    if d.get("mejor_de_rafaga") is False:
        baja.append("hay otra casi igual mejor")
    if p is not None and p <= 0.2:
        baja.append("es de las menos bonitas del evento")
    elif p is not None and p <= 0.4:
        baja.append("es menos bonita que la mayoría")
    e = int(estrellas)
    if e <= 2:
        return _lista(baja[:3])
    if e == 3:
        a, b = _lista(sube[:2]), (baja or [""])[0]
        return a + (", pero " if a and b else "") + b
    return _lista(sube[:3])


def _imagen(item, ref=None):
    """(texto, etiquetas) de como se ve: exposicion, luces quemadas, contraste, color, enfoque y estabilidad.
    Los limites salen de lo medido en eventos reales (XV 8-nov: luz mediana 0,41; nitidez 26; temblor 0,85).
    ref: {"nit": la nitidez tipica de SU camara} (24-nov, boda de JUTIAPA: la GoPro gran angular mide 14,6 y sus tomas
    buenas salian como «enfoque suave o desenfocado»: el enfoque se nombra contra lo suyo, como en el armado)."""
    partes, et = [], []
    color = item.get("color") or []
    if color and not isinstance(color[0], (list, tuple)):          # en una foto es una sola medida, no una serie
        color = [color]
    color = [c for c in color if isinstance(c, (list, tuple)) and len(c) >= 7]
    vista = {k: (v if isinstance(v, list) else [v]) for k, v in (item.get("vista") or {}).items()
             if isinstance(v, (list, int, float))}
    if isinstance(item.get("temblor"), (int, float)):
        item = dict(item, temblor=[item["temblor"]])
    if isinstance(item.get("quemado"), (int, float)) and "quem" not in vista:      # fotos: una sola medida
        vista["quem"] = [item["quemado"]]
    luz = _med([c[0] for c in color if c])
    if luz is not None:
        nombre = ("muy oscura (subexpuesta)" if luz < 0.20 else "algo oscura" if luz < 0.30 else
                  "correcta" if luz <= 0.58 else "clara" if luz <= 0.68 else "muy clara (sobreexpuesta)")
        negro = _med([c[1] for c in color if c]) or 0.0
        quem = _med(vista.get("quem") or []) or 0.0
        partes.append("exposición %s (luz media %d %%, negros %d %%, luces quemadas %d %%)"
                      % (nombre, round(luz * 100), round(negro * 100), round(quem * 100)))
        et.append("exposición " + nombre.split(" (")[0])
        if quem >= 0.10:
            et.append("luces quemadas")
        sat = _med([c[2] for c in color if c]) or 0.0
        gr = [(c[3], c[5]) for c in color if c and c[6] > 0.02]
        calido = _med([r - b for r, b in gr]) if gr else None
        tono = "" if calido is None else (", tono cálido" if calido > 0.03 else ", tono frío" if calido < -0.03 else ", tono neutro")
        partes.append("color: saturación %d %%%s" % (round(sat * 100), tono))
    con = _med(vista.get("con") or [])
    if con is not None:
        partes.append("contraste %s" % ("bajo" if con < 0.19 else "alto" if con > 0.31 else "medio"))
    nit = _med(vista.get("nit") or [])
    if nit is not None:
        tipica = (ref or {}).get("nit")
        if tipica:
            nombre = "nítido" if nit >= 1.3 * tipica else "normal" if nit >= 0.6 * tipica else "suave o desenfocado"
        else:
            nombre = "nítido" if nit >= 35 else "normal" if nit >= 15 else "suave o desenfocado"
        partes.append("enfoque %s (nitidez %d)" % (nombre, round(nit)))
        et.append("enfoque " + nombre)
    tem = _med(item.get("temblor") or [])
    if tem is not None:
        nombre = "muy estable (trípode)" if tem < 0.45 else "estable" if tem < 1.2 else "algo movida" if tem < 2.5 else "muy movida"
        if _mejora(2596):                         # el pulso no dice si la cámara se mueve («trípode» en tomas a mano)
            partes.append("pulso %s (temblor %.1f)" % (nombre.replace("movida", "movido").replace(" (trípode)", ""), tem))
        else:
            partes.append("cámara %s (temblor %.1f)" % (nombre, tem))
        et.append("cámara " + nombre.split(" (")[0])
    if nit is None and isinstance(item.get("nitidez"), (int, float)):               # la escala de las fotos es otra
        partes.append("nitidez de la foto %s" % (("%.0f" % item["nitidez"]) if item["nitidez"] >= 10 else ("%.2f" % item["nitidez"])))
    oscuros = item.get("oscuros") or []
    if oscuros:
        partes.append("%d tramos en negro" % len(oscuros))
    return "; ".join(partes), et


def _sonido(item, voz):
    """(texto, etiquetas) de lo que se oye: nivel, aplausos / vitores / risas del oido (con su minuto), musica del lugar
    y si hay VOZ UTIL (pasajes de alguien hablando de corrido, de escenas_ia: pastor, brindis, discursos)."""
    if item.get("audio_pista") is False:
        return "sin pista de sonido", ["sin sonido"]
    partes, et = [], []
    nivel = _med(item.get("audio") or [])
    if nivel is not None:
        pico = max(item.get("audio") or [nivel])
        partes.append("nivel %s (%d dB, picos %d dB)" % ("bajo" if nivel < -38 else "fuerte" if nivel > -24 else "medio",
                                                         round(nivel), round(pico)))
    oido = item.get("oido") or {}
    paso = float(oido.get("paso") or 4.0)
    emocion = []
    for g, nombre, minimo in (("aplausos", "aplausos", 0.45), ("vitores", "gritos y vítores", 0.4), ("risas", "risas", 0.35),
                              ("llanto", "llanto", 0.35), ("campanas", "campanas", 0.4)):
        serie = oido.get(g) or []
        if serie and max(serie) >= minimo:
            emocion.append("%s en %s" % (nombre, _t(serie.index(max(serie)) * paso)))
            et.append(nombre)
    if emocion:
        partes.append("sonido útil: " + ", ".join(emocion))
    elif oido:
        partes.append("sin aplausos, gritos ni risas claros")
    if (oido.get("musica") or [0])and max(oido.get("musica") or [0]) >= 0.6:
        partes.append("suena música del lugar")
        et.append("música del lugar")
    pasajes = (voz or {}).get("pasajes") or []
    if pasajes:
        total = sum(float(p.get("fin", 0)) - float(p.get("ini", 0)) for p in pasajes)
        p0 = max(pasajes, key=lambda p: float(p.get("fin", 0)) - float(p.get("ini", 0)))
        texto = " ".join(str(p0.get("texto") or "").split())[:110]
        tipo = str(p0.get("tipo") or "").strip().lower()
        partes.append("VOZ ÚTIL: %d pasaje%s, %d s en total%s; el más largo en %s–%s: «%s%s»" % (
            len(pasajes), "" if len(pasajes) == 1 else "s", round(total), " (%s)" % tipo if tipo else "",
            _t(float(p0.get("ini", 0))), _t(float(p0.get("fin", 0))), texto, "…" if len(texto) >= 110 else ""))
        et.append("voz útil")
    elif (oido.get("habla") or [0]) and max(oido.get("habla") or [0]) >= 0.7:
        partes.append("se oye hablar, pero sin un pasaje de voz útil")
    else:
        partes.append("sin voz útil")
    return "; ".join(partes), et


def _coma(x):
    """1.5 -> «1,5»; 2.0 -> «2» (segundos como se escriben en español)."""
    try:
        return ("%.1f" % float(x or 0)).rstrip("0").rstrip(".").replace(".", ",")
    except (TypeError, ValueError):
        return "0"


LENTO_NOMBRES = {"estorbo": "algo delante", "espaldas": "de espaldas", "borrosa": "borrosa", "sin_ver": "sin ver"}
FASES = {"preparativos": "preparativos", "ceremonia": "ceremonia", "sesion": "sesión de retratos",
         "recepcion": "recepción", "fiesta": "fiesta"}
PLANOS = {"gran_general": "gran plano general", "general": "plano general", "medio": "plano medio",
          "primer_plano": "primer plano", "detalle": "plano detalle"}


def _lento(item):
    """(17-dic, mejora 2338) (texto, etiquetas) de lo que la 12B revisó para la cámara lenta (revision_lenta): cuántos
    segundos firmes quedaron limpios y por qué se quedó fuera lo demás."""
    lim = (item.get("ia") or {}).get("limpio") or {}
    try:
        vistos = [(float(a), float(b)) for a, b in lim.get("vistos") or []]
        malos = [m for m in lim.get("malos") or [] if len(m) > 4]
        sucios = sorted((float(m[3]), float(m[4])) for m in malos)
    except (TypeError, ValueError):
        return "", []
    if not vistos:
        return "", []
    total, sucio, fin = sum(b - a for a, b in vistos), 0.0, None
    for a, b in sucios:                                 # lo sucio sin contar dos veces lo que se pisa
        a = max(a, fin) if fin is not None else a
        if b > a:
            sucio += b - a
        fin = b if fin is None else max(fin, b)
    limpio = max(0.0, total - sucio)
    motivos = {}
    for m in malos:
        motivos[str(m[1])] = motivos.get(str(m[1]), 0) + 1
    texto = "%s s limpios de %s s firmes revisados" % (_coma(limpio), _coma(total))
    if motivos:
        texto += " (fuera: %s)" % ", ".join("%s %s s" % (LENTO_NOMBRES.get(k, k), _coma(n * float(lim.get("paso") or 0.5)))
                                           for k, n in sorted(motivos.items(), key=lambda kv: -kv[1]))
    return texto, (["cámara lenta limpia"] if limpio >= 2.0 else [])


VISTA_ETIQUETA = 0.3            # (mejora 2338) lo que SigLIP ve con menos seguridad es ruido: en la XV del 13-dic
#                                «maquillaje» 0,12-0,23 en fotos de la ceremonia y de la fiesta y en la fogata; las
#                                fotos del maquillaje, 0,42-0,91; «pista de baile» buena desde 0,31


def _nombre_clave(k):
    """(mejora 2338) Cómo se escribe un momento clave: «primer baile» (en una XV, «vals»), «lágrimas»."""
    k = str(k)
    if k == "primer_baile" and str(_tipo_evento() or "").lower() == "xv":
        return "vals"
    return {"lagrimas": "lágrimas", "ultima_muneca": "última muñeca", "coronacion": "coronación",
            "bendicion": "bendición", "pinata": "piñata"}.get(k, k.replace("_", " "))


# (22-dic, mejora 2551; VISTO en los nombres del XV 13-dic: «LA NOVIA Y EL NOVIO DURANTE LA CEREMONIA», «ZAPATOS DE NOVIA
# CON UN PATITO ROSA», «NOVIO DE ESPALDAS FRENTE AL ALTAR DE BODA») lo que la IA dice de boda, dicho como es en una XV.
# EN ORDEN: lo largo antes que lo corto
_XV_DICE = (
    (r"(?:(?:la|una) )?novia y (?:(?:el|su|un) )?novio|(?:(?:el|un) )?novio y (?:(?:la|su|una) )?novia|"
     r"(?:(?:los|unos) )?novios|(?:los )?reci[eé]n casados", "la festejada y su acompañante"),
    (r"(dama|damas) de honor", r"\1"),
    (r"de novia", "de la festejada"),
    (r"novia", "festejada"),
    (r"al novio", "a su acompañante"), (r"del novio", "de su acompañante"), (r"(?:el|un) novio", "su acompañante"),
    (r"novio", "acompañante"),
    (r"primer baile", "vals"),
    (r"de (?:una )?bodas?", "de XV años"), (r"bodas?", "fiesta de XV años"))


def _con_su_caja(de, a):
    """«a» escrito como estaba «de»: TODO EN MAYÚSCULAS, con la Primera en mayúscula o en minúsculas."""
    return a.upper() if de.isupper() and len(de) > 1 else a[:1].upper() + a[1:] if de[:1].isupper() else a


# (25-dic, mejora 3083; la persona, de una boda: «UNA MAQUILLADORA APLICA MAQUILLAJE A LA FESTEJADA», «LA FESTEJADA SOSTIENE
# UNA CANASTA DE FLORES»; VISTO en la boda 62, analizada antes de decirle el tipo: 15 de 137 tomas con palabras de XV) y al
# revés: en una boda no hay festejada ni quinceañera. EN ORDEN
_BODA_DICE = (
    (r"((?:la|una|su) )?fiesta de (?:(?:una )?quincea[ñn]eras?|(?:los )?(?:xv|quince)(?: a[ñn]os)?)", r"\1boda"),
    (r"(?:(?:los|sus|mis) )?(?:xv|quince) a[ñn]os", "boda"),
    (r"(?:(?:la|una) )?(?:festejada|quincea[ñn]era) y (?:(?:su|un|el) )?(?:acompañante|chambel[aá]n|festejado|novio)",
     "la novia y el novio"),
    (r"festejados|quincea[ñn]eros", "novios"), (r"festejado|quincea[ñn]ero|cumplea[ñn]ero", "novio"),
    (r"festejada|quincea[ñn]era|cumplea[ñn]era", "novia"),
    (r"chambelanes", "acompañantes"), (r"chambel[aá]n", "acompañante"),
    (r"((?:la )?novia) y (?:la )?novia", r"\1"))
_DICE_DE = {"xv": (2551, _XV_DICE), "boda": (3083, _BODA_DICE)}


def sin_novios(texto, tipo=None):
    """(2551) El texto de la IA con las palabras de ESTE evento: en una XV no hay novia, novio ni boda. (3083) Y en una boda no
    hay festejada, quinceañera ni XV años."""
    import re
    texto = str(texto or "")
    n, dicho = _DICE_DE.get(str((_tipo_evento() if tipo is None else tipo) or "").lower()) or (0, ())
    if not texto or not dicho or not _mejora(n):
        return texto
    for patron, dice in dicho:
        texto = re.sub(r"\b(?:%s)\b" % patron, lambda m: _con_su_caja(m.group(0), m.expand(dice)), texto, flags=re.I)
    return texto


def _como_xv(texto):
    """(mejora 2338) En una XV no hay novia: la 12B le dice así a la festejada por el vestido. (Desde la 2551, tampoco
    novio, novios ni boda: sin_novios.)"""
    import re
    texto = sin_novios(texto, "xv")
    texto = re.sub(r"\bnovia\b", "festejada", texto)
    texto = re.sub(r"\bNovia\b", "Festejada", texto)
    return re.sub(r"\bNOVIA\b", "FESTEJADA", texto)


# ------------------------------------------------------------------ (22-dic, mejora 2596) que diga la verdad y se encuentre
# VISTO en la XV del 19-dic (50 videos mirados uno por uno contra lo escrito en sus archivos): 18 palabras clave por toma,
# 70 distintas. Unas no separan nada («sirve» en 45, «música del lugar» en 42, «cámara muy estable» en 38) y otras mienten:
# «vals» en 19 tomas y era en 4, «entrada» en 19 y era en 4, «brindis» en 9 y era en 1, «anillos» en 3 y en ninguna. En
# DaVinci cada palabra clave es una carpeta inteligente y un filtro del buscador: con menos y ciertas, se encuentra
RELLENO = frozenset(("sirve", "exposición correcta", "exposición clara", "exposición algo oscura", "enfoque normal",
                     "cámara estable", "cámara muy estable", "cámara algo movida", "música del lugar", "plano general",
                     "baile libre"))
IGUALES = {"cámara muy movida": "cámara movida"}           # dos medidas de lo mismo: una sola palabra
GESTOS = ("sonrisa", "risas", "beso", "lagrimas", "abrazo")
GESTO_EMO = 0.5             # emoción de las caras (HSEmotion, cada 2 s) junto al cuadro: de 22 sonrisas de verdad guarda 20
GESTO_LADO = 1              # y de 22 falsas (de espaldas o lejos) quita 15; se miran esa muestra y sus vecinas
# un beso o unas lágrimas no los prueba una cara sonriente. MIRADOS los 54 cuadros con «beso» de tres eventos: abrazos, bailes
# y la bendición de los padres; besos, 3 a lo sumo. En un video valen si también los dice quien vio la toma entera, CLIP o
# X-CLIP (que de 2.282 ratos solo llamó «beso» a 2)
GESTO_DICHO = {"beso": r"\bbes(o|a|á|e|ó)", "lagrimas": r"llor|l[aá]grima"}
GESTO_DICHO_S = 4.0
CLIP_PARTE = 0.2            # un momento clave de CLIP vale para toda la toma si lo ve en esta parte de ella
BAILES = frozenset(("baile libre", "vals", "primer baile", "hora loca", "baile sorpresa", "baile con la mamá"))
# (23-dic, mejora 2843; VISTO en la boda del 14-nov: «PASTEL, UNA MUJER SIRVE COMIDA A LOS NOVIOS EN UNA RECEPCIÓN» y son
# los familiares poniendo pétalos a los novios de rodillas) la frase de la 12B que contradice al capítulo seguro de la
# toma (el que manda en derivados.FRASE_SUB) se cambia por lo que pasa. {capítulo: (lo que lo contradice, lo que pasa)}
# «hace su lanzamiento»: en esa boda el novio tiró una caja, no la liga. La que solo habla de la cámara (al piso, tapada)
# se queda: dice por qué no sirve
FRASE_CIERTA = {
    "bendición de la familia": (r"\b(sirve|comida|comer|recepci|pastel|brind|copa|posan?|oficiante|sentad|de pie|"
                                r"invitad|caminan|observa|mesa|sal[oó]n|ceremonia|fiesta)",
                                "la familia bendice a los novios"),
    "liga": (r"\b(habla|brinda|copa|posan?|bailan?|recepci|invitad)", "el novio hace su lanzamiento a los hombres"),
    "ramo": (r"\b(baila|posa|camina|de pie)", "la novia lanza el ramo a las invitadas"),
    "baile con la mamá": (r"\b(novios|novia|pareja)", "el novio baila con su mamá")}


def _frase_cierta(item, frase):
    """(mejora 2843) `frase`, o lo que pasa de verdad si contradice al capítulo seguro de esa toma (ver FRASE_CIERTA)."""
    import re
    d = item.get("der") if isinstance(item.get("der"), dict) else {}
    par = FRASE_CIERTA.get(d.get("sub")) if d.get("sub_mom") == "FIESTA" and item.get("tipo") != "foto" else None
    if not par or not d.get("sub_firme") or not _mejora(2843) or not re.search(par[0], str(frase or "").lower()) \
            or re.match(r"(la )?(c[aá]mara|toma)\b.*(suelo|piso|techo|tapa|no se)", str(frase or "").lower()):
        return frase
    return par[1]


# (25-dic, mejora 3085; MIRADAS las 137 tomas de la boda 62 contra su texto) UNA frase por toma —título, resumen, nombre y
# DaVinci—, y que no contradiga lo que ya se sabe de ella. La de principio a fin (12 cuadros) acierta más que la primera
# mirada (3 cuadros): en las tomas donde dicen cosas distintas, 17 contra 4. Menos cuando solo habla de la cámara
HABLA_DE_LA_CAMARA = r"(?:la |una )?(?:c[aá]mara|toma|imagen|video|grabaci[oó]n|no se)\b"
DE_LA_IGLESIA = r"(?:iglesia|ceremonia|altar|oficiante|sacerdote|misa)"
EN_LA_IGLESIA = (r",?\s*\b(?:durante|en|frente al?|dentro de|afuera de|junto al?|ante|con) (?:(?:el|la|una|un) )?" + DE_LA_IGLESIA +
                 r"(?: (?:religiosa|civil|de (?:la )?bodas?))*")
FASE_DE = {"preparativos": "MAQUILLAJE", "ceremonia": "IGLESIA", "recepcion": "FIESTA", "fiesta": "FIESTA"}
CLAVE_DE = {"pastel": "pastel", "ramo": "ramo", "liga": "liga", "brindis": "brindis", "primer_baile": "primer baile"}
PREPARATIVOS_DICE = r"antes del evento|prepar[aá]n|maquill|colgad|peinad|peinando|visti[eé]n"
FRASE_DE_SUB = {"brindis": "los novios brindan con sus invitados", "pastel": "los novios con el pastel"}


def _der(item):
    return item.get("der") if isinstance(item.get("der"), dict) else {}


def _frase_de_su_momento(item, frase):
    """La frase sin lo que contradice al momento de la toma: antes de la ceremonia nadie «sale de la iglesia» (es su casa: lo
    dice el GPS, analizar_material._momento_por_el_lugar) y en el brindis no hay «oficiante»."""
    import re
    f = str(frase or "").strip()
    bajo, mom, sub = f.lower(), item.get("momento"), str(_der(item).get("sub") or "")
    if mom == "MAQUILLAJE" and ((item.get("ia") or {}).get("en_casa") or _der(item).get("lugar_es") == "Casa"):
        if re.search(r"\bsal(?:en?|iendo)\b.*\b(?:%s|edificio|casa)\b" % DE_LA_IGLESIA, bajo):
            return "La novia sale de su casa con su familia"
        f = re.sub(EN_LA_IGLESIA, "", f, flags=re.I)
    elif mom == "FIESTA" and re.search(r"\b%s\b" % DE_LA_IGLESIA, bajo):
        if sub in FRASE_DE_SUB:
            return FRASE_DE_SUB[sub]
    elif mom == "IGLESIA" and _der(item).get("lugar_mom") == "IGLESIA":
        f = re.sub(r"\b(?:un|el) edificio(?: hist[oó]rico| antiguo| colonial)?\b", "la iglesia", f, flags=re.I)
    if sub and sub != "primer baile":
        f = re.sub(r"\b(bailan?) su primer baile\b", r"\1", f, flags=re.I)
    return f if len(f.split()) >= 3 else str(frase or "").strip()


def frase_de(item):
    """(3085) Lo que pasa en la toma, en una frase: la misma para el título, el resumen, el nombre y DaVinci."""
    import re
    ia = item.get("ia") or {}
    if item.get("tipo") == "foto" and not ia.get("escena"):       # (3095) sin la IA grande, con lo que ya hay
        return _frase_de_la_ia(item) or _frase_foto(item)
    limpia = lambda t: " ".join(str(t or "").split()).rstrip(". ")
    toda, primera = limpia((ia.get("detalle") or {}).get("que_pasa")), limpia(ia.get("escena"))
    otra_vez = limpia((ia.get("quien_es") or {}).get("que_pasa")) if _mejora(3097) else ""
    if otra_vez:                                         # (3097) se le preguntó de nuevo quién sale, con la foto de los novios
        return otra_vez
    if str(ia.get("momento_1") or ia.get("momento") or "").upper() == "MAQUILLAJE" and item.get("momento") in (
            "IGLESIA", "FIESTA") and re.search(PREPARATIVOS_DICE, primera, re.I):
        primera = ""                                 # creyó ver los preparativos en plena fiesta: su frase no vale
    if not toda or _salvada(item) or re.match(HABLA_DE_LA_CAMARA, toda, re.I):
        resto = re.match(r".*?\b(?:mostrando|muestra|sobre) (?:a )?(.+)$", toda, re.I)
        toda = primera or (resto.group(1) if resto else "")
    f = _por_su_nombre(item, _lo_que_se_repite(item, str(_frase_cierta(item, _frase_de_su_momento(item, toda)) or "")))
    f = re.sub(r"\b([yY]) (?=(?:i|hi)(?![aeou]))", lambda m: "e " if m.group(1) == "y" else "E ", f)     # «novios e invitados»
    if _mejora(3298) and str(_tipo_evento() or "").lower() == "boda":       # (29-dic, VISTO: «maquilla a la festejada» en una boda)
        f = re.sub(r"\bfiesta de quincea[ñn]era\b", "boda", re.sub(r"\b(?:festejada|quincea[ñn]era)\b", "novia", f, flags=re.I) if not re.search(
            r"fiesta de quincea[ñn]era", f, re.I) else f, flags=re.I)
    return f[:1].upper() + f[1:]


# (29-dic, mejora 3243; MIRADAS las 137 tomas de la boda 62) {capítulo: (qué dicen los instantes, en qué parte de ellos, la acción con uno y con dos)}
ACCION_DE_SUB = {"pastel": (r"\bcort\w+ (?:el|un|su) pastel", 0.25, "corta el pastel", "cortan el pastel"),
                 "brindis": (r"\bbrind", 0.30, "brinda con los invitados", "brindan con los invitados"),
                 "votos": (r"\btom\w+ de (?:las|la) manos?", 0.20, "", "se toman de las manos ante el altar")}
LOS_DOS = r"^(?:la novia y el novio|el novio y la novia|los novios)\b"


def _lo_que_se_repite(item, frase):
    """(29-dic, mejora 3243; la persona: «sigue mejorando») La acción que la IA vio en varios instantes de la toma (ia["instantes_dicho"], ya
    guardado) y que la frase no dice: «están frente a una mesa con el pastel» eran los novios cortándolo. Un instante suelto se equivoca
    («brindando con copas» en el baile): solo vale si es lo de su capítulo, o si se repite. Y antes de la ceremonia, en su casa, a la
    camioneta se SUBE. No arregla lo que los instantes también dicen mal."""
    import re
    if not frase or item.get("tipo") == "foto" or not _mejora(3243):
        return frase
    ia, d = item.get("ia") or {}, _der(item)
    if item.get("momento") == "MAQUILLAJE" and (ia.get("en_casa") or d.get("lugar_es") == "Casa"):
        frase = re.sub(r"\b(?:sale|baja)(n?) de (una?|la|el) (?=(?:camioneta|auto|autom[oó]vil|carro|coche|veh[ií]culo|limusina)\b)",
                       r"sube\1 a \2 ", frase, flags=re.I).replace(" a el ", " al ")
        if _mejora(3292):                                # (29-dic, VISTO en la boda 72: «sale del coche», «la ayuda a bajar» y el que maneja, «el novio»)
            coche = r"(?:camioneta|auto|autom[oó]vil|carro|coche|veh[ií]culo|limusina)\b"
            frase = re.sub(r"\b(?:sale|baja)(n?) del (?=" + coche + ")", r"sube\1 al ", frase, flags=re.I)
            if re.search(r"\bsuben? al? ", frase, re.I):
                frase = re.sub(r"\bayuda(n?) a bajar\b", r"ayuda\1 a subir", frase, flags=re.I)
            if re.search(r"\b" + coche, frase, re.I) and re.search(r"\bnovia\b", frase, re.I) and "novio" not in (d.get("pareja") or ()):
                frase = re.sub(r"\bel novio\b", "un hombre", re.sub(r"\bal novio\b", "a un hombre", frase, flags=re.I), flags=re.I)
    dicho = [str(v[1]).lower() for v in (ia.get("instantes_dicho") or {}).values() if isinstance(v, (list, tuple)) and len(v) > 1]
    if not dicho:
        return frase
    parte = lambda r: sum(bool(re.search(r, t)) for t in dicho) / float(len(dicho))
    que, minimo, uno, dos = ACCION_DE_SUB.get(d.get("sub")) or ("", 0, "", "")
    if que and not re.search(que, frase.lower()) and parte(que) >= minimo:
        quien = re.match(LOS_DOS, frase, re.I)
        solo = None if quien else re.match(r"^(?:el novio|la novia)\b(?! y\b)", frase, re.I)
        if quien or (solo and uno):
            return "Los novios " + dos if quien else "%s %s" % (solo.group(0), uno)
    if re.search(r"\bhablan? (?=.*\bmicr[oó]fono)", frase, re.I) and parte(r"\bcant") >= 0.30:
        return re.sub(r"\bhabla(n?) (?=.*\bmicr[oó]fono)", r"canta\1 ", frase, count=1, flags=re.I)
    m = re.match(r"^(.{4,40}?) en (?:el interior de )?la iglesia$", frase, re.I)          # sin verbo: «Novio y familia en el interior…»
    if m and item.get("momento") == "IGLESIA" and parte(r"\bcamina\w* por el pasillo") >= 0.30 and not re.search(
            r"\b(?:es|son|est[aá]n?|\w+(?:ando|iendo)|camina\w*|posan?|\w{3,}(?:an|en))\b", m.group(1), re.I):
        varios = re.search(r" y |^(?:los|las|varios|varias|unos|unas|dos|tres|invitados)\b", m.group(1), re.I)
        return "%s camina%s por el pasillo de la iglesia" % (m.group(1), "n" if varios else "")
    return frase


UNA_MUJER = r"(?:mujer|joven|chica|muchacha|señorita)"


def _por_su_nombre(item, frase):
    """(26-dic, mejora 3098; VISTO en la boda 62: «Una mujer peina a otra», y la cara reconocida es la de la novia) La IA mira la
    toma sin saber quién es quién. En los preparativos, si a la novia se la reconoce, es ella a quien arreglan; y la de la
    corona que se ve de blanco toda la toma, también."""
    import re
    if not frase or not _mejora(3098) or re.search(r"\b(?:novi[oa]s?|festejad[oa]s?|quinceañera)\b", frase, re.I):
        return frase
    boda = str(_tipo_evento() or "").lower() == "boda"
    fest = [x for x in (item.get("ia_tomas") or {}).get("festejada") or [] if isinstance(x, (int, float))]
    es = "novia" in (_der(item).get("pareja") or ()) if boda else bool(item.get("prota"))
    se_ve = es or (len(fest) > 0 and sum(x >= 0.6 for x in fest) >= 0.5 * len(fest))
    ella = "la novia" if boda else "la festejada"
    f = frase
    if se_ve:
        f = re.sub(r"\b(?:una|la|otra) %s con (?:una )?corona\b" % UNA_MUJER, ella, f, count=1, flags=re.I)
    if f == frase and es and item.get("momento") == "MAQUILLAJE":
        f = re.sub(r"\ba otra(?: %s)?\b" % UNA_MUJER, "a " + ella, frase, count=1, flags=re.I)
        if f == frase:
            f = re.sub(r"^una %s\b" % UNA_MUJER, ella, frase, flags=re.I)
    if f != frase:
        f = re.sub(r"\bmientras otra\b", "mientras una mujer", f)
    return f


A_LA_CAMARA = r",?\s*(?:\b(?:y|mientras)\s+)?(?:\bmira(?:n|ndo)?\s+)?(?:de frente\s+)?\b(?:a|hacia) la c[aá]mara\b"


def _frase_de_la_ia(item):
    """(29-dic, mejora 3240; MEDIDO en la boda 62) La frase de la IA grande, que miró la foto (fotos_ia). "" si no la miró y en la bendición de
    la familia: ahí manda el capítulo (creía que era la misa o la comida). Y «a la cámara» solo si lo dice la mirada, que acierta más."""
    import re
    try:
        import fotos_ia
        q = str(fotos_ia.de(item).get("q") or "")
    except Exception:
        return ""
    if not q or _der(item).get("sub") == "bendición de la familia":
        return ""
    if (item.get("mirada") or {}).get("mira") is False:
        sin = " ".join(re.sub(A_LA_CAMARA, "", q, flags=re.I).split())
        q = sin if len(sin.split()) >= 4 else q
    return _el_reconocido(item, q)


ROPA = r"(?: (?:de|con) (?:un |una )?(?:traje|vestido|camisa|camiseta|blusa|ropa|saco|chaqueta)(?: [a-záéíóúñ]+(?:o|a|e|l|is|s|n))?(?= |,|$))?"


def _el_reconocido(item, q):
    """(3240) «Un hombre de traje azul posa…», y la única cara reconocida es la del novio: «El novio posa…». Solo si la frase habla de un
    hombre (o de una mujer) y de ninguno más: con dos no se sabe cuál es."""
    import re
    if str(_tipo_evento() or "").lower() != "boda":
        return q
    q = re.sub(r"\buna novia\b", "la novia", re.sub(r"\bun novio\b", "el novio", q, flags=re.I), flags=re.I)      # novia solo hay una
    q = re.sub(r"\ba el novio\b", "al novio", re.sub(r"\bde el novio\b", "del novio", q))
    q = q[:1].upper() + q[1:]
    p = set(_der(item).get("pareja") or ())
    if re.search(r"\bnovi[oa]s?\b", q, re.I) or not p:
        return q
    mujeres = r"\b(?:mujer(?:es)?|joven|jóvenes|señoras?|niñas?|grupo|personas?|otra)\b"
    if "novia" in p and item.get("momento") == "MAQUILLAJE" and len(re.findall(mujeres, q, re.I)) == 2:
        # la peinan o la maquillan: ella es a quien se lo hacen
        f = re.sub(r"\b(a|de) una mujer\b(?! (?:mayor|joven))(?: con (?:tiara|corona))?" + ROPA, r"\1 la novia", q, count=1)
        if f != q:
            return f
    if len(p) != 1:
        return q
    un, todos, el = (r"\bun hombre\b(?! (?:mayor|joven|con sombrero))", r"\b(?:hombres?|joven|jóvenes|señor(?:es)?|grupo|personas?)\b", "el novio") if p == {"novio"} else (
        r"\buna mujer\b(?! (?:mayor|joven))", mujeres, "la novia")
    if len(re.findall(todos, q, re.I)) != 1 or not re.search(un, q, re.I):
        return q
    f = re.sub(r"\ba el\b", "al", re.sub(r"\bde el\b", "del", re.sub(un + ROPA, el, q, count=1, flags=re.I)))
    return f[:1].upper() + f[1:]


def _frase_foto(item):
    """(26-dic, mejora 3095) Qué se ve en una foto que la IA grande no miró: Florence-2, las caras y el capítulo (frase_foto)."""
    if not _mejora(3095):
        return ""
    try:
        import frase_foto
        return frase_foto.frase(item, str(_tipo_evento() or "boda").lower())
    except Exception:
        return ""


def _fase_cierta(item, det):
    """(3085) La fase que dijo la IA, si no contradice al momento de la toma («recepción» en el maquillaje)."""
    fase, mom = det.get("fase") or "", item.get("momento")
    return "" if _mejora(3085) and mom in FASE_DE.values() and FASE_DE.get(fase, mom) != mom else fase


def _clave_cierta(item, det):
    """(3085) El momento clave de la IA, si no es el de otro capítulo («pastel» en la bendición de la familia)."""
    clave, d = det.get("clave"), _der(item)
    return "" if _mejora(3085) and d.get("sub_firme") and CLAVE_DE.get(clave, d.get("sub")) != d.get("sub") else clave


def _protagonistas(item):
    """(3083) Quién de los festejados sale, dicho como en ESTE evento."""
    if str(_tipo_evento() or "").lower() != "boda" or not _mejora(3083):
        return "la persona festejada"
    d = _der(item)
    p = {str(x).strip() for x in d["pareja"]} if isinstance(d.get("pareja"), list) else set()
    p |= {"novios y su familia": {"novia", "novio"}, "novio y su mamá": {"novio"}}.get(d.get("quien"), {d.get("quien")})
    return "los novios" if {"novia", "novio"} <= p else "la novia" if "novia" in p else "el novio" if "novio" in p else \
        "uno de los novios"


CAPITULO_FLOJO = ("baile libre", "comida", "lectura")      # los que no se anuncian al principio de la descripción


def _capitulos(item):
    """{subcapítulos} de un video (derivados.py, mejora 2597), o None si no se calcularon (fotos, análisis viejo)."""
    der = item.get("der")
    if not isinstance(der, dict) or item.get("tipo") == "foto" or not _mejora(2597):
        return None
    return {str(x) for x in [der.get("sub")] + [t[2] for t in der.get("subs") or () if len(t) > 2] if x}


def _con_testigo(item):
    """(mejora 2596) La función vale(palabra, segundo=None): si lo que la 12B vio en un cuadro suelto (o en la primera
    mirada) lo sostiene otro testigo: un momento clave, el subcapítulo de la toma (derivados: con sus testigos); un gesto,
    la emoción medida en las caras a esa hora de la toma."""
    import re
    t = item.get("ia_tomas") or {}
    det = (item.get("ia") or {}).get("detalle") or {}
    dicho = ("%s %s" % (det.get("que_pasa") or "", (item.get("ia") or {}).get("escena") or "")).lower()
    emo = [x if isinstance(x, (int, float)) else 0.0 for x in t.get("emo") or []]
    paso = float(t.get("paso") or 0)
    caps = _capitulos(item)
    xv = str(_tipo_evento() or "").lower() == "xv"
    try:
        import derivados
        claves = derivados.CLAVE_SUB
    except Exception:
        claves = {}

    def vale(palabra, seg=None):
        p = str(palabra)
        if p in GESTO_DICHO and item.get("tipo") != "foto":
            acc = item.get("acciones") if isinstance(item.get("acciones"), dict) else {}
            return det.get("clave") == p or bool(re.search(GESTO_DICHO[p], dicho)) or any(
                len(c) == 3 and str(c[1]) == p and float(c[2] or 0) >= 0.5
                and (seg is None or abs(float(c[0]) - float(seg)) <= GESTO_DICHO_S)
                for c in list(t.get("clave") or ()) + list(acc.get("top") or ()))
        if p in GESTOS:
            if not emo or not paso:
                return True
            i = int(float(seg) / paso) if seg is not None else 0
            cerca = emo if seg is None else emo[max(0, i - GESTO_LADO):i + GESTO_LADO + 1]
            return bool(cerca) and max(cerca) >= GESTO_EMO
        if caps is None or p not in claves:
            return True
        if p == "baile":
            return bool(caps & BAILES)
        n = claves[p][1]
        if n == "bendición" and "bendición de la familia" in caps:
            return True
        return ("vals" if xv and n == "primer baile" else n) in caps
    return vale


def _etiquetas_ciertas(item, etiquetas, vale):
    """(mejora 2596) Las etiquetas de la primera mirada de la 12B que se sostienen: sin momentos clave ni gestos sin
    testigo, sin el «vestido» ni el «traje» de quien ya se nombra (valen en los preparativos: el vestido colgado), y en
    una XV «novio» solo si al verla entera también habló de un hombre (llamaba así al saxofonista y a los invitados)."""
    import re
    ia = item.get("ia") or {}
    que = str((ia.get("detalle") or {}).get("que_pasa") or "").lower()
    xv = str(_tipo_evento() or "").lower() == "xv"
    alguien = {"festejada", "novia", "novio"} & set(etiquetas)
    out = []
    for e in etiquetas:
        if not vale(e) or (e in ("vestido", "traje") and alguien and item.get("momento") != "MAQUILLAJE"):
            continue
        if e == "novio" and xv and que and not re.search(r"novio|acompa|chambel|hombre|joven|muchacho|pap[aá]|padre", que):
            continue
        out.append(_nombre_clave(e))
    return out


def _mala_de_verdad(item):
    """Si la toma es mala entera por la decisión del programa (derivados_personas.lugar_con_gente: la 12B y sus
    testigos), que es la que manda en su nombre y en el armado; None si no se puede saber."""
    try:
        import derivados_personas
        return bool(derivados_personas.lugar_con_gente(item)[1])
    except Exception:
        return None


def _salvada(item):
    """True si la 12B dio la toma por mala entera y la decisión del programa es que no (mejora 2590): lo que dijo al
    verla de principio a fin (la frase, el plano) habla de un defecto que no es."""
    return bool(((item.get("ia") or {}).get("detalle") or {}).get("mala")) and _mala_de_verdad(item) is False


def _lo_mejor(item, cortes):
    """El segundo de lo mejor de la toma (la 12B; si cae fuera de lo que se usa, el medido: der.mejor_s), o None. «Buena de
    3,5 a 12 s; lo mejor, en 0:14» se contradecía. MEDIDO en la XV del 19-dic: el segundo de la 12B está en lo que se usa
    en 30 de 42 tomas; con el medido, en 34."""
    import re
    det = (item.get("ia") or {}).get("detalle") or {}
    der = item.get("der") if isinstance(item.get("der"), dict) else {}
    usar = cortes.split(" · ")[0] if cortes.startswith("usar ") else ""
    tramos = [(float(a.replace(",", ".")), float(b.replace(",", "."))) for a, b in re.findall(r"([\d,]+)-([\d,]+) s", usar)]
    for s in (det.get("mejor_s"), der.get("mejor_s")):
        if isinstance(s, (int, float)) and not isinstance(s, bool) and (not tramos or "(+" in usar and s is det.get("mejor_s")
                                                                        or any(a <= s <= b for a, b in tramos)):
            return float(s)
    return None


def _cuadros_en_corto(item, det):
    """«12 cuadros vistos: 9 bien y 3 de espaldas (0,4, 1,5 y 48,7 s)» en vez de la lista entera."""
    try:
        import derivados_personas
        cuadros = derivados_personas.lugar_con_gente(item)[0] or det.get("cuadros") or ()
    except Exception:
        cuadros = det.get("cuadros") or ()
    por = {}
    for c in cuadros:
        if len(c) == 2:
            por.setdefault(str(c[1]), []).append(c[0])
    if not por:
        return ""
    nombre = {"espaldas": "de espaldas", "sin_sujeto": "sin sujeto", "piso": "al piso", "techo": "al techo"}
    partes = ["%d bien" % len(por["bien"])] if por.get("bien") else []
    for k in sorted((k for k in por if k != "bien"), key=lambda k: -len(por[k])):
        partes.append("%d %s (%s%s)" % (len(por[k]), nombre.get(k, k.replace("_", " ")),
                                        ", ".join(_coma(t) + " s" for t in por[k][:3]), "…" if len(por[k]) > 3 else ""))
    n = sum(len(v) for v in por.values())
    return "%d cuadro%s visto%s: %s" % (n, "" if n == 1 else "s", "" if n == 1 else "s", _lista(partes))


def _palabras(todas, item, det, receta):
    """(mejora 2596) Las palabras clave definitivas: sin relleno, sin repetir (tampoco «fiesta» junto a «FIESTA») y con lo
    que se busca: el capítulo, quién sale, cómo se mueve la cámara, si es vertical y si se usa entera o no se usa."""
    caps = _capitulos(item) or set()
    cam = ""
    try:
        import derivados
        cam = {"la cámara sigue a alguien": "cámara siguiendo", "cámara en mano, caminando": "cámara caminando",
               "movimiento suave y estable": "cámara en movimiento"}.get(derivados.camara(item), derivados.camara(item))
    except Exception:
        pass
    cortes = str((receta or {}).get("cortes") or "")
    mas = sorted(caps) + ["baile" if "baile libre" in caps else "",
                          {"familia": "familia", "invitados": "invitados", "novios": "novios"}.get(det.get("quien") or "", ""),
                          "abrazo" if det.get("accion") == "abrazan" else "", cam,
                          "vertical" if item.get("horizontal") is False else "",
                          "buena completa" if cortes.startswith("buena completa") else
                          "toma mala" if cortes.startswith("toma mala") else ""]
    out, vistos = [], set()
    for e in todas[:1] + mas + todas[1:]:
        e = str(e or "").strip()
        e = IGUALES.get(e, e)
        if e and e not in RELLENO and e.lower() not in vistos:
            vistos.add(e.lower())
            out.append(e)
    return out


# ------------------------------------------------------------------ (21-dic, «100 mejoras de análisis y metadatos», 63-76)
# Lo que sigue son piezas de campos_de y de escribir, cada una detrás de su interruptor (2465-2475). Con todos apagados,
# campos_de devuelve exactamente lo de antes (la misma huella: nada se reescribe).
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
HISTORIAL_TOPE = 8            # (mejora 2472) cambios que se guardan por toma (los últimos)
# (mejora 2468) el color de la etiqueta de cada momento: el MISMO que su clip lleva en DaVinci (build_trailers.COLORES)
COLOR_MOMENTO = {"MAQUILLAJE": "Purple", "IGLESIA": "Green", "FIESTA": "Pink"}
COLOR_DESCARTE = "Brown"
POR_MOMENTO = {"hora": "por la hora", "ia": "por lo que vio la IA", "contenido": "por lo que se ve",
               "manual": "decidido por ti", "audio": "por el sonido"}
_ESTADO = {"t": 0.0, "v": {}}


def _estado():
    """El estado del programa (se recuerda 30 s, como _evento): lo decidido a mano y los nombres de los lugares."""
    import time
    if time.time() - _ESTADO["t"] > 30:
        try:
            import motor
            _ESTADO["v"] = motor.leer_estado() or {}
        except Exception:
            _ESTADO["v"] = {}
        _ESTADO["t"] = time.time()
    return _ESTADO["v"]


def _hoy():
    import time
    t = time.localtime()
    return "%d-%s-%d" % (t.tm_mday, MESES[t.tm_mon - 1], t.tm_year)


def _derivados(item):
    """[(GRUPO, texto)] de los datos derivados de la toma (analisis/derivados.py, it["der"]), si el módulo existe."""
    try:
        import derivados
        return [(str(g).strip().upper(), " ".join(str(t).split())) for g, t in derivados.lineas(item) or []
                if str(g).strip() and str(t).strip()]
    except Exception:
        return []


def decidido_por_ti(item):
    """(21-dic, mejora 2473) Lo que la persona decidió A MANO de esta toma, para que quede escrito en el archivo: el
    momento («por» = manual: Línea del día → CLASIFICACION «archivos»), sacarla o forzarla («Qué entra al video»: estado
    tomas_no / tomas_si, que build_trailers.decisiones aplica al armar como a_mano) y la hora ajustada a mano."""
    out = []
    if str(item.get("por") or "") == "manual" and item.get("momento"):
        out.append("el momento (%s)" % item["momento"])
    nombre = str(item.get("nombre") or os.path.basename(str(item.get("ruta") or ""))).upper()
    est = _estado()
    no = {str(n).upper() for n in est.get("tomas_no") or []}
    si = {str(n).upper() for n in est.get("tomas_si") or []}
    if item.get("a_mano") == "no" or (nombre and nombre in no):
        out.append("no usar esta toma")
    elif item.get("a_mano") == "si" or (nombre and nombre in si):
        out.append("usarla de todos modos")
    if item.get("reloj") == "manual":
        out.append("la hora de su cámara")
    return out


def _nombres_ia(k):
    return {"ia": "IA", "ia_tomas": "IA tomas", "oido": "oído", "mirada": "mirada",
            "florence": "Florence-2", "der": "derivados", "vista": "medidas de imagen"}.get(k, str(k).replace("_", " "))


def versiones_de(item):
    """(21-dic, mejora 2471) {qué: versión} con que se analizó la toma: la del análisis («v» del item) y la de cada IA
    que dejó algo en él (su «v», su modelo y sus «…_v»: ia.v, ia.modelo, ia.instantes_v, ia.medidas_v, ia.detalle.v,
    ia.limpio.v, ia_tomas.v, ia_tomas.festejada_v, oido.clap_v…). Cualquier IA nueva que guarde «v» sale sola."""
    out = {}
    if item.get("v") is not None:
        out["análisis"] = str(item["v"])

    def de(nombre, d):
        if d.get("v") is not None:
            out[nombre] = str(d["v"]) + (".%s" % d["v2"] if d.get("v2") is not None else "")
        for k in ("modelo", "ia"):
            if isinstance(d.get(k), str) and d[k].strip():
                out[nombre + " " + ("modelo" if k == "modelo" else "con")] = d[k].strip().replace(" ", "-")
        for k in sorted(d):
            if k.endswith("_v") and d[k] is not None and not isinstance(d[k], (dict, list)):
                out["%s %s" % (nombre, k[:-2].replace("_", " "))] = str(d[k])
            elif k.endswith("_con") and isinstance(d[k], str) and d[k].strip():
                out["%s %s con" % (nombre, k[:-4].replace("_", " "))] = d[k].strip().replace(" ", "-")
    for k in sorted(item):
        d = item[k]
        if isinstance(d, dict) and (d.get("v") is not None or any(str(x).endswith("_v") for x in d)):
            de(_nombres_ia(k), d)
            for k2 in sorted(d):                    # un nivel más: ia.detalle, ia.limpio
                if isinstance(d[k2], dict) and d[k2].get("v") is not None:
                    de("%s %s" % (_nombres_ia(k), k2.replace("_", " ")), d[k2])
    return out


def _version_texto(item):
    return " · ".join("%s %s" % (k, v) for k, v in versiones_de(item).items())


def _entrada_historial(e):
    """«21-dic-2026: momento MAQUILLAJE → IGLESIA, por lo que vio la IA» (sin «|» ni «;»: son los separadores)."""
    t = "%s: %s %s → %s%s" % (e.get("f", ""), e.get("que", ""), e.get("de") or "(nada)", e.get("a", ""),
                               (", " + e["por"]) if e.get("por") else "")
    return " ".join(t.replace("|", "/").replace(";", ",").split())


def historial_escrito(comentario):
    """Las entradas del grupo HISTORIAL de un comentario (textos, de la más vieja a la más nueva)."""
    import re
    m = re.search(r"HISTORIAL: ([^|]*)", str(comentario or ""))
    return [x.strip() for x in m.group(1).split(";") if x.strip()] if m else []


def _veredicto_escrito(comentario):
    """El veredicto que dice un comentario nuestro: «no sirve», «toma mala», «recortar», «buena completa» o «sirve»."""
    import re
    c = str(comentario or "")
    if re.search(r"· NO SIRVE\b|CONTENIDO: NO SIRVE\b", c):
        return "no sirve"
    m = re.search(r"CORTES: (toma mala|buena completa|usar)", c)
    if m:
        return {"usar": "recortar"}.get(m.group(1), m.group(1))
    return "sirve" if re.search(r"· SIRVE\b|CONTENIDO: SIRVE\b", c) else ""


def _momento_escrito(comentario):
    import re
    m = re.search(r"CONTENIDO: (MAQUILLAJE|IGLESIA|FIESTA)\b", str(comentario or ""))
    return m.group(1) if m else ""


def _sin_grupo(comentario, grupo):
    """El comentario sin ese grupo («HISTORIAL: … | »)."""
    import re
    return re.sub(r"(^|\| )%s: [^|]*(\| |$)" % re.escape(grupo), lambda m: m.group(1) if m.group(2) else "",
                  str(comentario or ""))


# (25-dic, mejora 3080) lo que sale del PLAN de los videos y no de la toma: cambia un poco en cada armado
DEL_PLAN = ("PLANTILLAS", "AJUSTES SUGERIDOS")


def _estable(comentario):
    """El comentario sin lo que se pone AL ESCRIBIR (mejoras 2471 y 2472: el sello «programa X» de VERSIÓN y el grupo
    HISTORIAL): con eso fuera se compara si un archivo ya está al día.
    (25-dic, mejora 3080; MEDIDO en la boda 62, sin cambiar nada: 242 archivos reescritos, 194 porque el plan de prueba salió
    otro) Tampoco cuenta lo del plan (DEL_PLAN) ni «mejor que el N % del evento», que cambia en TODOS al llegar una foto más:
    van con el archivo cuando se escribe por algo suyo, pero no obligan a escribirlo."""
    import re
    c = _sin_grupo(comentario, "HISTORIAL")
    if _mejora(3080):
        for g in DEL_PLAN:
            c = _sin_grupo(c, g)
        c = re.sub(r" \(mejor que el \d+ % del evento\)", "", c)
        # (las estrellas se comparan aparte: al_dia). Su porqué (3231) cuenta contra el resto del evento («es más bonita que la
        # mayoría»): se escribe una vez, y que cambie al llegar fotos nuevas no obliga a escribir las demás
        c = re.sub(r"\b[1-5] de 5 estrellas(: [^|]*)?", lambda m: "# de 5 estrellas" + (": # " if m.group(1) else ""), c)
    return re.sub(r"(VERSIÓN: )programa [^·|]+ · ", r"\1", c)


# (25-dic, mejora 3080; MEDIDO: al entrar 5 archivos se reescribían 467 fotos) la hora de una cámara con el reloj sin poner se saca
# comparándola con las demás: con unos archivos más o menos sale unos segundos corrida, y «10:28», «a 4 min» o «7 h 03 min antes
# de la puesta de sol» cambian en un minuto sin que la foto sea otra
HORA_DA_IGUAL_MIN = 5
_EN_MINUTOS = r"(?:(\d+) h )?(\d+) min\b|(\d{2}):(\d{2})(?= \(reloj corregido\))"


def _misma_hora(a, b):
    """True si los dos comentarios (ya _estables) solo se diferencian en unos minutos de una hora calculada."""
    import re

    def partir(t):
        t = str(t or "").replace("por el archivo con GPS de esa misma hora", "por el archivo con GPS más cercano en hora (a 0 min)")
        return re.sub(_EN_MINUTOS, "#", t), [int(h1 or h2 or 0) * 60 + int(m1 or m2) for h1, m1, h2, m2 in re.findall(_EN_MINUTOS, t)]
    (ta, na), (tb, nb) = partir(a), partir(b)
    return ta == tb and len(na) == len(nb) and all(abs(x - y) <= HORA_DA_IGUAL_MIN for x, y in zip(na, nb))


def lo_propio(campos):
    """(mejora 3080) Los campos sin lo que no obliga a escribir el archivo: de aquí sale su huella (analizar_material)."""
    return dict(campos, comentario=_estable(campos.get("comentario")))


def grupo(comentario, nombre):
    """El texto de un grupo del comentario («PLANTILLAS: …»), o ''."""
    for g in str(comentario or "").split(" | "):
        if g.startswith(nombre + ": "):
            return g[len(nombre) + 2:].strip()
    return ""


def _sellar(campos, ya):
    """(21-dic, mejoras 2471 y 2472) Lo que se añade al comentario en el momento de escribir, mirando lo que el archivo
    YA traía: el sello «programa X» del grupo VERSIÓN (el de antes si las versiones del análisis no cambiaron: dice con
    qué programa se analizó, no con cuál se reescribió) y el HISTORIAL: lo que el archivo ya llevaba, lo que trae el
    item (anotar_cambio) y, si el momento o el veredicto escritos son otros que los nuevos, ese cambio con su fecha."""
    import re
    com = str(campos.get("comentario") or "")
    if not com or MARCA not in com:
        return campos
    viejo = str((ya or {}).get("comentario") or "")
    c = dict(campos)
    if _mejora(2471) and "VERSIÓN: " in com:
        sello = ""
        v_viejo = re.search(r"VERSIÓN: programa ([^·|]+) · ([^|]*)", viejo)
        v_nuevo = re.search(r"VERSIÓN: ([^|]*)", com)
        if v_viejo and v_nuevo and v_viejo.group(2).strip() == v_nuevo.group(1).strip():
            sello = v_viejo.group(1).strip()
        if not sello:
            try:
                import rutas
                sello = str(rutas.version()).strip()
            except Exception:
                sello = ""
        if sello:
            com = com.replace("VERSIÓN: ", "VERSIÓN: programa %s · " % sello.replace("|", "/"), 1)
    if _mejora(2472):
        entradas = historial_escrito(viejo) if MARCA in viejo else []
        entradas += [e for e in historial_escrito(com) if e not in entradas]
        por = campos.get("motivos") if isinstance(campos.get("motivos"), dict) else {}
        if MARCA in viejo:
            for que, antes, ahora in (("momento", _momento_escrito(viejo), _momento_escrito(com)),
                                      ("veredicto", _veredicto_escrito(viejo), _veredicto_escrito(com))):
                if antes and ahora and antes != ahora:
                    e = _entrada_historial({"f": _hoy(), "que": que, "de": antes, "a": ahora, "por": por.get(que, "")})
                    sin_fecha = e.split(": ", 1)[-1]
                    if not (entradas and entradas[-1].split(": ", 1)[-1] == sin_fecha):
                        entradas.append(e)
        com = _sin_grupo(com, "HISTORIAL")
        if entradas:
            cola = " | " + MARCA
            texto = "HISTORIAL: " + "; ".join(entradas[-HISTORIAL_TOPE:])
            com = com[:-len(cola)] + " | " + texto + cola if com.endswith(cola) else com + " | " + texto
    c["comentario"] = com
    return c


LUGAR_GENERICO = {"MAQUILLAJE": "Preparativos", "IGLESIA": "Iglesia", "FIESTA": "Salón"}


def _lugar(item, der=()):
    """(21-dic, mejora 2470) El nombre del lugar de la toma. El que la persona escribió UNA vez para el evento (estado
    «lugares»: {"IGLESIA": "Iglesia San Lucas", "FIESTA": "Salón Los Olivos"}; también por número, {"2": …}); si no lo
    escribió y los datos derivados ya separaron los sitios por GPS (derivados.py: it["der"]["lugar"] = número del sitio,
    «lugar_mom» = lo que pasa allí), su nombre llano: «Iglesia», «Salón». Sin una cosa ni otra, nada: la ubicación no
    se guarda (analizar_material: «solo si lo trae») y no se inventa."""
    d = item.get("der") if isinstance(item.get("der"), dict) else {}
    num = d.get("lugar")
    mom = str(d.get("lugar_mom") or item.get("momento") or "")
    n = ""
    try:
        lugares = _estado().get("lugares") or {}
        if isinstance(lugares, dict):
            n = str(lugares.get(str(num)) or lugares.get(mom) or "").strip()
    except Exception:
        n = ""
    if not n and isinstance(num, int) and d.get("lugar_mom") in LUGAR_GENERICO:
        # (25-dic, mejora 3084) donde la novia se arregla y la familia la bendice no es el «Salón»: es su casa
        n = str(d.get("lugar_es") or "") or LUGAR_GENERICO[d["lugar_mom"]]
    return " ".join(n.replace("|", "/").replace(";", ",").split())


def _personas_campo(item, caras):
    """(21-dic, mejora 2469) Quién sale, con su papel, para el campo de personas. Con los datos derivados
    (derivados_personas: it["der"]["pareja"] = los papeles que salen, «familia» y «equipo_cand» = caras), «Novia»,
    «Novio», «Persona 12 (familia cercana)», «Persona 7 (posible fotógrafo)»; sin ellos, «Novia», «Novios» o
    «Festejada» por lo que ya se sabe (prota, lo que dijo la IA). Después, las demás caras reconocidas. Hasta 12."""
    out = []
    boda = str(_tipo_evento() or "").lower() == "boda"
    d = item.get("der") if isinstance(item.get("der"), dict) else {}
    quien = str(((item.get("ia") or {}).get("detalle") or {}).get("quien") or "")
    cierto = str(d.get("quien") or "")                     # (23-dic, mejora 2844) por el capítulo: ver derivados.QUIEN_SUB
    if cierto:
        out += {"novios y su familia": ["Novia", "Novio"] if _mejora(3099) else ["Novios", "Familia"], "novio": ["Novio"], "novia": ["Novia"],
                "novio y su mamá": ["Novio", "Mamá del novio"]}.get(cierto, [])
    papel = {}
    if isinstance(d.get("pareja"), list):
        for p in d["pareja"]:
            p = str(p).strip()
            if p in ("novia", "novio", "festejada", "festejado"):
                out.append(p.capitalize())
            elif p:
                papel[p] = "pareja"
    elif cierto:
        pass
    elif quien == "novios" and boda:
        out += ["Novia", "Novio"] if _mejora(3099) else ["Novios"]
    elif item.get("prota") or quien in ("novia", "festejada"):
        out.append("Novia" if boda else "Festejada")
    for clave, texto in (("familia", "familia cercana"), ("equipo_cand", "posible fotógrafo o equipo")):
        for p in d.get(clave) or [] if isinstance(d.get(clave), list) else []:
            papel.setdefault(str(p).strip(), texto)
    nombres = [str(c.get("nombre") if isinstance(c, dict) else c).strip() for c in caras or []]
    es = d.get("personajes") if isinstance(d.get("personajes"), dict) else {}
    if es:                                              # (29-dic, 3298) quién es cada una, y no «Persona 3»; los novios, una vez
        out += [x[:1].upper() + x[1:] for x in es.values() if x not in ("novia", "novio", "festejada", "festejado") or x.capitalize() not in out]
        papel = {p: t for p, t in papel.items() if p not in es}
        # la cara suelta de un invitado que casi no sale no dice nada: se queda quien se sabe de parte de quién viene
        nombres = [n for n in nombres if n not in es and ((d.get("de_parte") or {}).get(n) or papel.get(n))]
    for p, texto in (d.get("de_parte") or {}).items():      # (3191) «de parte del novio» dice más que «familia cercana»
        if papel.get(p) in (None, "familia cercana"):
            papel[p] = texto
    for n in list(papel) + nombres:
        if n:
            out.append("%s (%s)" % (n, papel[n]) if papel.get(n) else n)
    vistos, limpio = set(), []
    for x in out:                                    # «Persona 3 (pareja)» y «Persona 3» son la misma: la primera
        k = x.split(" (")[0]
        if k not in vistos:
            vistos.add(k)
            limpio.append(x.replace(";", ","))
    return limpio[:12]


def _resumen(item, receta, sirve, por, titulo, estrellas, ref=None):
    """(21-dic, mejora 2465) UNA línea pensada para leer, al principio del comentario: qué es y qué se hace con ella.
    «El sacerdote bendice a los novios mientras los invitados observan en la iglesia, plano medio. Buena de 2,5 a
    20,5 s; lo mejor, en 0:11»."""
    import re
    ia = item.get("ia") or {}
    det = ia.get("detalle") or {}
    que = str(det.get("que_pasa") or ia.get("escena") or (item.get("florence") or {}).get("es") or titulo or "")
    if _mejora(2596) and _mejora(3085):
        salvada = _salvada(item)
        que = _con_capitulo(item, frase_de(item) or que)
    elif _mejora(2596):
        # (22-dic) una toma que la 12B dio por mala entera y no lo es: su frase solo dice lo malo («Cámara apuntando al
        # techo»); la de la primera mirada dice lo que sale. Y el capítulo delante, si la frase no lo nombra
        salvada = _salvada(item)
        if salvada and ia.get("escena"):
            que = str(ia["escena"])
        que = _con_capitulo(item, que)
    que = " ".join(que.split()).rstrip(". ")
    plano = "" if _mejora(2596) and salvada else PLANOS.get(det.get("plano") or "", "")
    if plano and plano not in que.lower():
        que += ", " + plano
    cortes = str((receta or {}).get("cortes") or "").strip()
    foto = item.get("tipo") == "foto"
    if not sirve:
        if _mejora(2596) and por.strip(" .").lower() == str(ia.get("escena") or "").strip(" .").lower():
            m = re.search(r"\((.*)\)", cortes)           # el «por qué» que era la misma descripción: lo que dicen los cortes
            por = m.group(1) if m else ""
        v = "No sirve" + (": " + por if por else "")
    elif cortes.startswith("toma mala"):
        m = re.search(r"\((.*)\)", cortes)
        v = "Toma mala, no usar" + (": " + m.group(1) if m else "")
    elif cortes.startswith("buena completa"):
        v = "Buena completa" + (" (%s)" % cortes.split(", ", 1)[1] if ", " in cortes else "")
    elif cortes.startswith("usar "):
        usar = cortes.split(" · ")[0][5:]
        mas = re.search(r" \(\+(\d+)\)$", usar)
        tramos = re.findall(r"([\d,]+)-([\d,]+) s", usar)
        v = "Buena " + _lista(["de %s a %s s" % t for t in tramos])
        if mas:
            v += " (y %s tramo%s más)" % (mas.group(1), "" if mas.group(1) == "1" else "s")
    else:
        v = "Sirve"
    if sirve and foto and estrellas:
        v += ", %s de 5 estrellas" % estrellas
        porque = _porque_foto(item, estrellas, ref)
        if porque:
            v += ": " + porque
    mejor = (_lo_mejor(item, cortes) if _mejora(2596) else det["mejor_s"] if isinstance(det.get("mejor_s"), (int, float))
             else None)
    if sirve and not foto and mejor is not None and not cortes.startswith("toma mala"):
        v += "; lo mejor, en " + _t(mejor)
    return (que[:1].upper() + que[1:] + ". " if que else "") + v


def _con_capitulo(item, frase):
    """«Vals: la festejada baila con un hombre en la pista» (mejora 2596): el capítulo delante si la frase no lo dice."""
    sub = str(((item.get("der") or {}) if isinstance(item.get("der"), dict) else {}).get("sub") or "")
    frase = str(_frase_cierta(item, frase) or "").strip()
    if frase.lower().startswith(DICE_CAPITULO.get(sub, "\0")):
        return frase
    if not sub or sub in CAPITULO_FLOJO or _capitulos(item) is None or not frase or sub[:5].lower() in frase.lower():
        return frase
    return "%s: %s" % (sub[:1].upper() + sub[1:], frase[:1].lower() + frase[1:])


DICE_CAPITULO = {"bendición de la familia": "la familia bendice", "baile con la mamá": "el novio baila con su mam"}
NOMBRE_CAPITULO_CERCA = 36    # el capítulo ya se lee en el nombre si está en las primeras letras de la frase


def que_se_ve(item):
    """(22-dic, mejora 2596) Lo que se ve en la toma, listo para el NOMBRE del archivo: «vals, la festejada baila con un
    hombre en la pista». Con su capítulo delante (el nombre se acorta por el final: si el capítulo va al final, se pierde)
    y, si la 12B la dio por mala entera y no lo es, lo de la primera mirada (lo otro solo habla del defecto). "" si no hay."""
    ia = item.get("ia") or {}
    det = ia.get("detalle") or {}
    frase = " ".join(str((ia.get("escena") if _salvada(item) else "") or det.get("que_pasa") or ia.get("escena") or
                         "").split()).rstrip(". ")
    if _mejora(3085) and (item.get("tipo") != "foto" or ia.get("escena")):      # (3095) las fotos no cambian de nombre
        frase = frase_de(item)
    frase = _frase_cierta(item, frase)
    sub = str(((item.get("der") or {}) if isinstance(item.get("der"), dict) else {}).get("sub") or "")
    if not frase or not sub or sub in CAPITULO_FLOJO or _capitulos(item) is None or \
            sub[:5].lower() in frase[:NOMBRE_CAPITULO_CERCA].lower() or \
            frase.lower().startswith(DICE_CAPITULO.get(sub, "\0")):
        return frase
    return "%s, %s" % (sub, frase[:1].lower() + frase[1:])


def para_davinci(item, campos, receta=None):
    """(22-dic, mejora 2598) Lo que se escribe en el clip de DaVinci, {campo: texto}: los cuatro de siempre —Description,
    Comments, Keywords y Scene— y los que su panel Metadatos ya tiene aparte y quedaban vacíos: Shot (el capítulo: vals,
    pastel…, para que las carpetas inteligentes de Escena y Toma ordenen solas el evento), Shot Type (el plano), Move
    (cómo se mueve la cámara), Environment (exterior o interior) y Day / Night. «People» NO va aquí: es donde DaVinci
    apunta a quién reconoció él (escenas_ia._personas lo lee). Un campo sin dato no sale: no borra lo que hubiera."""
    ia = item.get("ia") or {}
    det = ia.get("detalle") or {}
    der = item.get("der") if isinstance(item.get("der"), dict) else {}
    out = {"Description": campos.get("titulo") or "", "Comments": campos.get("comentario") or "",
           "Keywords": str(campos.get("etiquetas") or "").replace("; ", ","), "Scene": campos.get("descripcion") or ""}
    if not _mejora(2598):
        return out
    try:
        import derivados
        cam = "" if item.get("tipo") == "foto" else derivados.camara(item)
    except Exception:
        cam = ""
    etq = set(ia.get("etiquetas") or [])
    mas = {"Shot": der.get("sub") or "", "Shot Type": "" if _salvada(item) else PLANOS.get(det.get("plano") or "", ""),
           "Move": cam, "Environment": "Exterior" if "exterior" in etq else "Interior" if {"altar", "bancas"} & etq else "",
           "Day / Night": {"dia": "Día", "atardecer": "Atardecer", "noche": "Noche"}.get(der.get("luz_dia") or "", "")}
    out.update((k, str(v)[:1].upper() + str(v)[1:]) for k, v in mas.items() if v)
    return out


CAMPOS_BASE = ("Description", "Comments", "Keywords", "Scene")       # los de siempre en DaVinci: seguro que existen
_CAMPOS_MAS = {}            # {campo: True | False}: los demás, si esta versión de DaVinci los conoce (se prueba una vez)


def poner_en_davinci(clip, item, campos):
    """(22-dic, mejora 2598) Escribe lo de para_davinci en ese clip del media pool. True si quedó escrito. Va todo en UNA
    llamada (cada una cuesta ~65 ms); un campo nuevo se prueba solo con el primer clip que lo trae y, si DaVinci no lo
    guarda, no se vuelve a intentar: así un nombre que no conozca nunca deja sin escribir los de siempre."""
    nuevo = para_davinci(item, campos)
    mas = {k: v for k, v in nuevo.items() if k not in CAMPOS_BASE}
    ok = bool(clip.SetMetadata({k: v for k, v in nuevo.items() if k in CAMPOS_BASE or _CAMPOS_MAS.get(k)}))
    for k, v in mas.items():
        if k not in _CAMPOS_MAS:
            try:
                _CAMPOS_MAS[k] = bool(clip.SetMetadata({k: v})) and (clip.GetMetadata(k) or "") == v
            except Exception:
                _CAMPOS_MAS[k] = False
    return ok


def _lista(xs):
    """«a, b y c»."""
    xs = [x for x in xs if x]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1] if xs else ""


def campos_de(item, voz=None, caras=None, receta=None, ref=None):
    """Lo que se escribe de una toma analizada (item del analisis): titulo, comentario, descripcion y etiquetas.
    voz: lo que DaVinci entendio al escucharla (escenas_ia: «pasajes»); caras: las personas reconocidas (personas.json).
    (18-nov, la persona: «mejora más los metadatos: nivel de exposición, si hay sonido o voz útil, más metadatos
    útiles aunque crezca el triple») El comentario va por partes: CONTENIDO | IMAGEN | SONIDO | PERSONAS | TÉCNICO."""
    import otro
    if otro.activo():                             # (24-dic) un «Otro» (deporte, viajes, un negocio): ni ceremonia, ni vals
        item = otro.sin_fiesta(item)
    ia = item.get("ia") or {}
    momento = str(item.get("momento") or "").strip()
    escena = str(ia.get("escena") or "").strip()
    etiquetas = [str(e) for e in ia.get("etiquetas") or []]
    inst = [x for x in ia.get("instantes") or [] if len(x) > 2]
    cierto = _mejora(2596)                        # (22-dic) solo lo que otro testigo sostiene: _con_testigo
    vale = _con_testigo(item) if cierto else (lambda e, t=None: True)
    if cierto:
        etiquetas = _etiquetas_ciertas(item, etiquetas, vale)
    clave = {}
    for x in inst:
        for e in x[1] or []:
            if vale(e, x[0]):
                clave.setdefault(_nombre_clave(e) if _mejora(2338) else str(e), []).append(x[0])
    cont = [p for p in (momento, escena) if p]
    if etiquetas:
        cont.append("se ve: " + ", ".join(etiquetas))
    if clave:
        cont.append("momentos: " + ", ".join("%s (%s)" % (k, ", ".join(_t(t) for t in ts[:3]) + ("…" if len(ts) > 3 else ""))
                                             for k, ts in sorted(clave.items())))
    if ia.get("belleza"):
        cont.append("belleza %s de 10" % ia["belleza"])
    clip_partes, et_c, clip = _clip(item, ref)
    cont.extend(clip_partes)
    # (1-dic) lo que vio Florence-2 (florence.py), si Gemma no la miro: la frase en ingles y etiquetas en español
    flo = str((item.get("florence") or {}).get("en") or "").strip()
    flo_es = str((item.get("florence") or {}).get("es") or "").strip()      # (1-dic) traducida con Qwen3
    et_f = []
    if flo and not escena:
        try:
            import florence
            et_f = florence.etiquetas(flo, _tipo_evento())
        except Exception:
            et_f = []
    malos = [x for x in inst if x[2] is False]
    if inst and malos:
        motivos = {}
        for x in malos:
            motivos[x[3] if len(x) > 3 else "?"] = motivos.get(x[3] if len(x) > 3 else "?", 0) + 1
        try:
            import vision_ia
            nombres = vision_ia.MOTIVOS
        except Exception:
            nombres = {}
        m = max(motivos, key=motivos.get)
        cont.append("%d %% de la toma no sirve (%s)" % (round(100.0 * len(malos) / len(inst)), nombres.get(m, m)))
    sirve = not (ia.get("util") is False or item.get("descartar"))
    por = str(item.get("por_descarte") or "").replace("ia: ", "")    # (1.9.3) por que quedo fuera, si se sabe
    cont.append("SIRVE" if sirve else ("NO SIRVE (%s)" % por if por else "NO SIRVE"))
    imagen, et_i = _imagen(item, ref)
    sonido, et_s = ("", []) if item.get("tipo") == "foto" else _sonido(item, voz)
    caras = caras if caras is not None else item.get("caras")
    personas = []
    if caras is not None:
        personas.append("%d persona%s reconocida%s" % (len(caras), "" if len(caras) == 1 else "s", "" if len(caras) == 1 else "s")
                        if caras else "nadie reconocido de frente")
    protas = _protagonistas(item) if item.get("prota") else ""
    if protas:
        personas.append(("salen " if protas == "los novios" else "sale ") + protas)
    tec = []
    if item.get("ancho") and item.get("alto"):
        tec.append("%dx%d %s" % (item["ancho"], item["alto"], "horizontal" if item.get("horizontal", True) else "vertical"))
    if item.get("fps"):
        tec.append(("%.2f" % float(item["fps"])).rstrip("0").rstrip(".") + " c/s")
    if item.get("dur"):
        tec.append("dura " + _t(float(item["dur"])))
    if item.get("camara") or item.get("marca"):
        cam = item.get("camara")
        if _mejora(2341):
            try:
                import analizar_material
                cam = analizar_material.nombre_camara(item) or cam
            except Exception:
                pass
        tec.append("cámara " + str(cam))
    if item.get("hora"):
        tec.append("grabado " + str(item["hora"]).replace("T", " ")[:16] +
                   (" (reloj corregido)" if item.get("reloj") == "corregido" else ""))
    detallado = _mejora(2338)
    if detallado and item.get("tipo") != "foto":
        try:                                        # códec y bits, Mbps, HLG, «grabada a 120p», «sin audio»
            import analizar_material
            tec.extend(analizar_material.tecnica(item))
        except Exception:
            pass
    if item.get("nombre_original") and item.get("nombre_original") != item.get("nombre"):
        tec.append("nombre original " + str(item["nombre_original"]))
    # (18-nov, la persona: «sugerir: estas tomas podrían ir en las plantillas tal en el minuto tal, corrección de color
    # tal y reducción de ruido») la receta del armado (armado/receta.py): donde entra y con que ajuste
    receta = receta or {}
    ajustes = [x for x in (("color " + receta["color"]) if receta.get("color") else "",
                           ("reducción de ruido " + receta["ruido"]) if receta.get("ruido") else "") if x]
    # (8-dic tarde, la persona: «si hay tomas malas que hay que recortar anótalo también en los metadatos») el papel
    # de la toma (A-roll / B-roll, analizar_material.papel) y dónde se corta (receta.cortes)
    papel_t = {"B": "B-roll (toma de apoyo)", "A": "A-roll (toma principal)"}.get(receta.get("papel") or "", "")
    det = ia.get("detalle") or {}
    mala = _mala_de_verdad(item) if cierto and det.get("mala") else None
    cam_medida = ""
    if cierto:
        try:
            import derivados
            cam_medida = derivados.camara(item)
        except Exception:
            cam_medida = ""
    visto = [p for p in (
        _cuadros_en_corto(item, det) if cierto else
        ("cuadro por cuadro: " + ", ".join("%s s %s" % (_coma(c[0]), str(c[1]).replace("_", " "))
                                           for c in det.get("cuadros") or () if len(c) == 2))
        if det.get("cuadros") else "",
        str(_frase_cierta(item, _frase_de_su_momento(item, det.get("que_pasa")) if _mejora(3085) else det.get("que_pasa"))
            or "").strip(),
        ("sujeto: " + str((item.get("der") or {}).get("quien") or det.get("quien")).replace("_", " "))
        if det.get("quien") else "",
        {"gran_general": "gran plano general", "general": "plano general", "medio": "plano medio",
         "primer_plano": "primer plano", "detalle": "plano detalle"}.get(det.get("plano") or "", ""),
        cam_medida or {"fija": "cámara fija", "paneo": "paneo", "siguiendo": "la cámara sigue a alguien",
                       "suave": "movimiento suave y estable", "caminando": "cámara en mano, caminando",
                       "desordenada": "cámara desordenada"}.get(det.get("camara") or "", ""),
        {"preparativos": "fase: preparativos", "ceremonia": "fase: ceremonia", "sesion": "fase: sesión de retratos",
         "recepcion": "fase: recepción", "fiesta": "fase: fiesta"}.get(_fase_cierta(item, det), ""),
        ("emoción %d de 5" % det["emocion"]) if isinstance(det.get("emocion"), int) else "",
        ("el arranque no sirve (sobran %s s)" % _coma(det.get("ini_s"))) if det.get("inicio") is False else "",
        ("el final no sirve (sobran %s s)" % _coma(det.get("fin_s"))) if det.get("final") is False else "",
        ("veredicto de la IA: " + det["veredicto"]) if det.get("veredicto") and mala is not False else "",
        "" if not det.get("mala") else "toma mala de principio a fin" if mala is not False else
        "la IA la dio por mala entera, pero vista cuadro a cuadro sirve",
        {"12B": "vista por Gemma 4 12B", "E4B": "vista por Gemma 4 E4B"}.get(det.get("ia") or "", "")) if p]
    lento, et_l = _lento(item) if detallado else ("", [])
    et_d = []
    if detallado:                                   # para buscar en DaVinci y en el Explorador
        et_d = [x for x in (FASES.get(_fase_cierta(item, det), ""),
                            str(det.get("clave") or "").replace("_", " ") if _clave_cierta(item, det) not in (None, "", "ninguno")
                            and vale(det.get("clave")) else "",
                            "" if cierto and _salvada(item) else PLANOS.get(det.get("plano") or "", ""),
                            {"B": "B-roll", "A": "A-roll"}.get(receta.get("papel") or "", "")) if x]
        if item.get("tipo") == "foto":              # (3240) los objetos que vio la IA grande, para buscarlos
            try:
                import fotos_ia
                et_d += fotos_ia.objetos(item, para_buscar=True)
            except Exception:
                pass
    grupos = [("ANALIZADO", "sí (no hace falta volver a analizarlo)"), ("TIPO DE TOMA", papel_t),
              ("CORTES", receta.get("cortes") or ""), ("DE PRINCIPIO A FIN (IA)", " · ".join(visto)),
              ("CÁMARA LENTA (IA)", lento),
              ("CONTENIDO", " · ".join(cont)),
              ("SE VE (IA)", flo_es if flo_es and not escena else ""),
              ("SE VE (IA, en inglés)", flo if flo and not flo_es and not escena and not _frase_foto(item) else ""),
              ("SE VE", ", ".join(et_f)),
              ("PLANTILLAS", receta.get("usos") or ""), ("AJUSTES SUGERIDOS", "; ".join(ajustes)), ("IMAGEN", imagen),
              ("SONIDO", sonido), ("PERSONAS", "; ".join(personas)),
              ("CARPETAS", _carpetas(item) if _mejora(2380) else ""), ("TÉCNICO", ", ".join(tec))]
    # (21-dic, mejoras 2470-2473 y los datos derivados) grupos nuevos: lo decidido a mano va delante; el lugar y lo
    # que den los derivados (it["der"]), antes de TÉCNICO; la versión del análisis y el historial, al final
    extra, mano, lugar = {}, [], ""
    try:
        der = _derivados(item)
        mano = decidido_por_ti(item) if _mejora(2473) else []
        lugar = _lugar(item, der) if _mejora(2470) else ""
        antes_tec = [("LUGAR", lugar)] if lugar else []
        for g, t in der:
            propio = next((k for k, (n, _) in enumerate(grupos) if n == g), None)
            previo = next((k for k, (n, _) in enumerate(antes_tec) if n == g), None)
            if propio is not None:                  # un grupo que ya existe (PERSONAS, SONIDO…): se suma a lo suyo
                grupos[propio] = (g, "; ".join(x for x in (grupos[propio][1], t) if x))
            elif previo is not None:                # dos líneas del mismo grupo nuevo (o el LUGAR con nombre + el suyo)
                ya_t = antes_tec[previo][1]
                antes_tec[previo] = (g, ya_t if t == ya_t else ya_t + " · " + t)
            else:
                antes_tec.append((g, t))
        grupos[-1:-1] = antes_tec
        if mano:
            grupos.insert(0, ("DECIDIDO POR TI", "; ".join(mano)))
        if _mejora(2471):
            grupos.append(("VERSIÓN", _version_texto(item)))
        if _mejora(2472):
            hist = [x for x in item.get("historial") or [] if isinstance(x, dict)][-HISTORIAL_TOPE:]
            grupos.append(("HISTORIAL", "; ".join(_entrada_historial(e) for e in hist)))
            extra["motivos"] = {
                "momento": POR_MOMENTO.get(str(item.get("por") or "").split(" (")[0], "") +
                (" (%s)" % str(item["por"]).split(" (", 1)[1].rstrip(")") if " (" in str(item.get("por") or "") else ""),
                "veredicto": "decidido por ti" if item.get("a_mano") or any("toma" in m for m in mano) else
                ("por el análisis" + (": " + por if por else ""))}
    except Exception:
        pass
    comentario = " | ".join("%s: %s" % (n, t) for n, t in grupos if t) + " | " + MARCA
    todas = ([momento] if momento else []) + etiquetas + sorted(clave) + et_c + et_f + et_i + et_s + \
        ([{"los novios": "novios", "la novia": "novia", "el novio": "novio", "uno de los novios": ""}.get(protas, "festejada")]
         if protas else []) + et_d + et_l + (["sirve"] if sirve else ["no sirve"]) + \
        (["decidido por ti"] if mano else []) + ([lugar] if lugar else [])
    if cierto:
        todas = _palabras(todas, item, det, receta)
    titulo = _con_capitulo(item, frase_de(item) if _mejora(3085) else escena) if cierto else escena
    if not titulo:
        # (1.9.3) sin lo que ve la IA (con mas de 200 fotos no las mira: MAX_FOTOS_IA) el titulo decia solo
        # «MAQUILLAJE»: ahora el momento, que es y a quien se ve, con lo que el analisis si sabe
        que = {"foto": "foto", "dron": "toma aérea"}.get(item.get("tipo"), "toma")
        if protas:
            que += {"los novios": " de los novios", "la novia": " de la novia", "el novio": " del novio",
                    "uno de los novios": " con uno de los novios"}.get(protas, " de la festejada")
        elif caras:
            que += " con %d persona%s" % (len(caras), "" if len(caras) == 1 else "s")
        titulo = "%s · %s" % (momento.capitalize(), que) if momento else que.capitalize()
        # (1-dic) y el momento clave que vio CLIP: «Iglesia · foto de la festejada · bendición»
        claves = [e for e in et_c if e not in ("emoción", "de las más bonitas", "detalle")]
        objetos = [e for e in et_f if e not in ("festejada", "novia", "grupo", "pareja", "niños", "sonrisa", "de noche",
                                               "jardín", "luces", "sillas", "mesas", "fotógrafo")]
        if flo_es and _mejora(2340):              # (17-dic) lo que se ve, en español (Florence-2 + la 12B)
            titulo = "%s · %s" % (momento.capitalize(), flo_es.rstrip(". ")) if momento else flo_es.rstrip(". ")
        elif claves:
            titulo += " · " + claves[0]
        elif objetos:                             # (1-dic) lo que vio Florence-2: «Maquillaje · foto · zapatos y corona»
            titulo += " · " + " y ".join(objetos[:2])
        elif "detalle" in et_c:
            titulo += " · detalle"
    estrellas = str(_estrellas(item, sirve, ref, clip))
    # (21-dic, mejora 2467; VISTO en la ficha de la boda 19-dic: «toma mala, no usar (movida)» con 3 estrellas, las de
    # su belleza) las estrellas de un video cuentan también su veredicto: una toma mala, 1; una buena completa, una más
    if _mejora(2467) and sirve and item.get("tipo") != "foto":
        veredicto_c = str(receta.get("cortes") or "")
        if veredicto_c.startswith("toma mala"):
            estrellas = "1"
        elif veredicto_c.startswith("buena completa"):
            estrellas = str(min(5, int(estrellas) + 1))
    if _mejora(2465):                             # (21-dic) una línea para leer, lo primero del comentario
        try:
            resumen = _resumen(item, receta, sirve, por, titulo, estrellas, ref)
            if resumen:
                comentario = "RESUMEN: %s | %s" % (" ".join(resumen.replace("|", "/").split()), comentario)
        except Exception:
            pass
    if detallado and str(_tipo_evento() or "").lower() == "xv":
        titulo, comentario = _como_xv(titulo), _como_xv(comentario)
        todas = [_como_xv(e) for e in todas]
    elif str(_tipo_evento() or "").lower() == "boda" and _mejora(3083):
        titulo, comentario = sin_novios(titulo, "boda"), sin_novios(comentario, "boda")
        todas = [x for x in dict.fromkeys(sin_novios(e, "boda") for e in todas) if x]
    campos = {"titulo": titulo, "comentario": comentario, "descripcion": momento,
              "etiquetas": "; ".join(dict.fromkeys(todas)), "estrellas": estrellas}
    try:                                          # (21-dic) campos estándar de más (hoy solo se escriben en las fotos JPG)
        if _mejora(2468):                         # el color de etiqueta del momento (xmp:Label)
            color = COLOR_DESCARTE if item.get("descartar") else COLOR_MOMENTO.get(momento)
            if color:
                extra["color"] = color
        if _mejora(2469):                         # las personas con su papel (Iptc4xmpExt:PersonInImage)
            gente = _personas_campo(item, caras)
            if gente:
                extra["personas"] = "; ".join(gente)
        if lugar:                                 # el lugar con nombre (Iptc4xmpCore:Location)
            extra["lugar"] = lugar
        campos.update(extra)
    except Exception:
        pass
    return campos


def _atomos(b, ini, fin):
    """[(tipo, inicio, tamaño, cabecera)] de los atomos de b[ini:fin]."""
    out, pos = [], ini
    while pos + 8 <= fin:
        n, t = struct.unpack(">I4s", b[pos:pos + 8])
        cab = 8
        if n == 1:
            n, cab = struct.unpack(">Q", b[pos + 8:pos + 16])[0], 16
        elif n == 0:
            n = fin - pos
        if n < cab or pos + n > fin:
            raise ValueError("atomo roto en %d" % pos)
        out.append((t, pos, n, cab))
        pos += n
    return out


def _atomo(tipo, cuerpo):
    return struct.pack(">I4s", 8 + len(cuerpo), tipo) + cuerpo


def _dato(clave, texto):
    return _atomo(clave, _atomo(b"data", struct.pack(">II", 1, 0) + texto.encode("utf-8")))


def _arriba(ruta):
    """Los atomos de primer nivel: [(tipo, inicio, tamaño)], sin leer el archivo entero."""
    out, pos, fin = [], 0, os.path.getsize(ruta)
    with open(ruta, "rb") as f:
        while pos + 8 <= fin:
            f.seek(pos)
            h = f.read(16)
            n, t = struct.unpack(">I4s", h[:8])
            if n == 1:
                n = struct.unpack(">Q", h[8:16])[0]
            elif n == 0:
                n = fin - pos
            if n < 8 or pos + n > fin:
                raise ValueError("archivo con estructura rara")
            out.append((t, pos, n))
            pos += n
    return out


# ------------------------------------------------------------------ (24-nov) lo que el Explorador de Windows SI muestra
# La persona (24-nov): «mejora los metadatos a los archivos originales». Windows no lee «keyw» como Etiquetas ni sabe
# de «belleza 7 de 10»: en un MP4/MOV las Etiquetas y la Clasificacion (estrellas) de Propiedades > Detalles —y de las
# columnas, el orden y la busqueda del Explorador— salen del atomo «Xtra» de udta (WM/Category y WM/SharedUserRating).
# Cada entrada: largo(4) · largo del nombre(4) · nombre · cuantos valores(4) · [largo(4) · tipo(2) · dato]; tipo 8 =
# texto UTF-16LE acabado en cero, tipo 19 = entero de 64 bits. Lo nuestro se marca en una entrada propia (XTRA_MARCA):
# si la persona pone SUS estrellas o SUS etiquetas en el Explorador, no se le pisan.
XTRA_MARCA = "TrailerAutomatico"
XTRA_ESTRELLAS, XTRA_ETIQUETAS = "WM/SharedUserRating", "WM/Category"
PORCIENTO = {1: 1, 2: 25, 3: 50, 4: 75, 5: 99}          # como guarda Windows de 1 a 5 estrellas


def _xtra_entrada(nombre, valores):
    n = nombre.encode("ascii")
    cuerpo = struct.pack(">I", len(n)) + n + struct.pack(">I", len(valores))
    for tipo, dato in valores:
        cuerpo += struct.pack(">IH", 6 + len(dato), tipo) + dato
    return struct.pack(">I", 4 + len(cuerpo)) + cuerpo


def _xtra_texto(t):
    return (8, str(t).encode("utf-16-le") + b"\x00\x00")


def _xtra_leer(cuerpo):
    """{nombre: (entrada tal cual, [(tipo, dato)])} de un atomo Xtra, en su orden. ValueError si no se entiende."""
    out, pos = {}, 0
    while pos + 12 <= len(cuerpo):
        n, ln = struct.unpack(">II", cuerpo[pos:pos + 8])
        if n < 12 + ln or pos + n > len(cuerpo):
            raise ValueError("Xtra con estructura rara")
        nombre = cuerpo[pos + 8:pos + 8 + ln].decode("ascii", "replace")
        q = pos + 8 + ln
        cuantos = struct.unpack(">I", cuerpo[q:q + 4])[0]
        q += 4
        vals = []
        for _ in range(cuantos):
            lv, tipo = struct.unpack(">IH", cuerpo[q:q + 6])
            if lv < 6 or q + lv > pos + n:
                raise ValueError("Xtra con estructura rara")
            vals.append((tipo, cuerpo[q + 6:q + lv]))
            q += lv
        out[nombre] = (cuerpo[pos:pos + n], vals)
        pos += n
    if pos != len(cuerpo):
        raise ValueError("Xtra con estructura rara")
    return out


def _xtra_nuestro(entradas):
    """(estrellas que pusimos o None, True si las etiquetas son nuestras, estrellas de OTRO o None)."""
    marca = entradas.get(XTRA_MARCA)
    texto = marca[1][0][1].decode("utf-16-le", "replace").rstrip("\x00") if marca and marca[1] else ""
    a = dict(x.split("=", 1) for x in texto.split(";") if "=" in x)
    puse = int(a["estrellas"]) if a.get("estrellas", "").isdigit() else None
    hay = entradas.get(XTRA_ESTRELLAS)
    pct = struct.unpack("<Q", hay[1][0][1][:8])[0] if hay and hay[1] and len(hay[1][0][1]) >= 8 else None
    mias = puse is not None and pct == PORCIENTO.get(puse)
    return (puse if mias else None), a.get("etiquetas") == "1", (None if (pct is None or mias) else pct)


def _xtra_nuevo(viejo, campos):
    """El cuerpo del atomo Xtra con nuestras estrellas y etiquetas; lo de otros (y lo que puso la persona) se conserva.
    None = no se entiende el que hay: no se toca."""
    try:
        entradas = _xtra_leer(viejo) if viejo else {}
    except (ValueError, struct.error):
        return None
    puse, etq_mias, ajenas = _xtra_nuestro(entradas)
    est = int(campos["estrellas"]) if str(campos.get("estrellas") or "").isdigit() else None
    etq = [e.strip() for e in str(campos.get("etiquetas") or "").split(";") if e.strip()]
    nuevas = {k: v[0] for k, v in entradas.items() if k != XTRA_MARCA}
    marca = []
    if est in PORCIENTO and ajenas is None:                      # (sin estrellas de la persona)
        nuevas[XTRA_ESTRELLAS] = _xtra_entrada(XTRA_ESTRELLAS, [(19, struct.pack("<Q", PORCIENTO[est]))])
        marca.append("estrellas=%d" % est)
    elif puse is not None and ajenas is None:
        marca.append("estrellas=%d" % puse)
    if etq and (XTRA_ETIQUETAS not in entradas or etq_mias):     # (sin etiquetas de la persona)
        nuevas[XTRA_ETIQUETAS] = _xtra_entrada(XTRA_ETIQUETAS, [_xtra_texto(e) for e in etq])
        marca.append("etiquetas=1")
    elif etq_mias:
        marca.append("etiquetas=1")
    if marca:
        nuevas[XTRA_MARCA] = _xtra_entrada(XTRA_MARCA, [_xtra_texto(";".join(marca))])
    return b"".join(nuevas.values())


def _moov_nuevo(moov, campos):
    """La cabecera con nuestras etiquetas en udta/meta/ilst (lo que ya hubiera ahi de otros se conserva) y, para el
    Explorador de Windows, las Etiquetas y las estrellas en udta/Xtra."""
    nuestras = {CLAVES[k]: v for k, v in campos.items() if k in CLAVES and v}
    hijos = _atomos(moov, 8, len(moov))
    udta = next((h for h in hijos if h[0] == b"udta"), None)
    otros_udta, items_viejos, hdlr, xtra = b"", b"", None, None
    if udta is not None:
        for t, p, n, cab in _atomos(moov, udta[1] + udta[3], udta[1] + udta[2]):
            if t == b"Xtra" and xtra is None:
                xtra = moov[p + cab:p + n]
                continue
            if t != b"meta":
                otros_udta += moov[p:p + n]
                continue
            try:
                for t2, p2, n2, cab2 in _atomos(moov, p + cab + 4, p + n):
                    if t2 == b"hdlr":
                        hdlr = moov[p2:p2 + n2]
                    elif t2 == b"ilst":
                        for t3, p3, n3, _ in _atomos(moov, p2 + cab2, p2 + n2):
                            if t3 not in CLAVES.values():
                                items_viejos += moov[p3:p3 + n3]
            except ValueError:
                otros_udta += moov[p:p + n]          # un «meta» que no es de etiquetas: se deja tal cual
    hdlr = hdlr or _atomo(b"hdlr", struct.pack(">II4s4sIIH", 0, 0, b"mdir", b"appl", 0, 0, 0)[:25])
    ilst = _atomo(b"ilst", items_viejos + b"".join(_dato(k, v) for k, v in nuestras.items()))
    cuerpo_xtra = _xtra_nuevo(xtra or b"", campos)
    if cuerpo_xtra is None:                                    # un Xtra que no se entiende: queda como estaba
        cuerpo_xtra = xtra or b""
    udta_n = _atomo(b"udta", otros_udta + _atomo(b"meta", struct.pack(">I", 0) + hdlr + ilst)
                    + (_atomo(b"Xtra", cuerpo_xtra) if cuerpo_xtra else b""))
    cuerpo = b"".join(udta_n if h is udta else moov[h[1]:h[1] + h[2]] for h in hijos)
    if udta is None:
        cuerpo += udta_n
    return _atomo(b"moov", cuerpo)


def _carpeta_respaldo(ruta):
    return os.path.join(os.path.dirname(ruta), RESPALDO)


# ------------------------------------------------------------------ fotos JPG
# (18-nov, la persona: «y también en las fotos») En un JPG las etiquetas van en un paquete XMP (segmento APP1 propio),
# sin tocar la imagen (no se recomprime: los bytes de la foto quedan iguales) ni el EXIF de la camara. Si la foto ya
# trae XMP (las de DxO traen 17 KB) se le AGREGA un bloque nuestro, marcado, y lo demas queda como estaba.
EXT_FOTO = (".jpg", ".jpeg")
XMP_ID = b"http://ns.adobe.com/xap/1.0/\x00"
# nuestro bloque se reconoce por un atributo propio (con comentarios XML <!-- --> Windows dejaba de leer TODO el paquete,
# hasta las etiquetas que la foto ya traia)
ESPACIO = 'xmlns:trailer="https://cinemaproductions.gt/trailer/1.0/" trailer:v="1"'
BLOQUE_RE = r'<rdf:Description[^>]*trailer:v="1"[^>]*>.*?</rdf:Description>'


def _xml(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _jpg_cabecera(b):
    """([(marcador, inicio, largo)] de los segmentos antes de la imagen, posicion donde empieza la imagen)."""
    if b[:2] != b"\xff\xd8":
        raise ValueError("no es JPEG")
    pos, out = 2, []
    while pos + 4 <= len(b):
        if b[pos] != 0xFF:
            raise ValueError("JPEG con estructura rara")
        m = b[pos + 1]
        if m == 0xDA:
            return out, pos
        if m == 0x01 or 0xD0 <= m <= 0xD8:
            pos += 2
            continue
        n = struct.unpack(">H", b[pos + 2:pos + 4])[0]
        out.append((m, pos, n + 2))
        pos += n + 2
    raise ValueError("JPEG sin imagen")


RATING_RE = r'xmp:Rating(="|>)\s*(-?\d)'             # las estrellas de la foto: como atributo o como elemento


def _atr(t):
    """Texto para un atributo XML entre comillas dobles."""
    return _xml(t).replace('"', "&quot;")


def _des_xml(t):
    return str(t).replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


# (21-dic, mejora 2468) la etiqueta de color de la foto (xmp:Label): vacía («<xmp:Label/>», como la deja RawFlow con
# ExifTool en las 479 fotos de la boda 19-dic) o con valor, como elemento o como atributo
LABEL_VACIA_RE = r"<xmp:Label\s*/>|<xmp:Label>\s*</xmp:Label>|xmp:Label=(?:\"\"|'')"
LABEL_RE = r"<xmp:Label>([^<]+)</xmp:Label>|xmp:Label=([\"'])([^\"']+)\2"
SUJETO_RE = r"(<dc:subject>\s*<rdf:(Bag|Seq)>)(.*?)(</rdf:\2>\s*</dc:subject>)"


def _sumar_palabras(texto, etiquetas, previas):
    """(21-dic, mejora 2466) Nuestras palabras clave DENTRO de las que la foto ya trae (dc:subject de otro bloque: las de
    su programa —«Boda, Ceremonia, Horizontal»— se quedan tal cual y delante), para que el Explorador, Lightroom y
    DaVinci las encuentren. previas: las que pusimos la vez pasada (trailer:palabras), que se quitan antes de poner las
    de hoy. Devuelve (texto, las que se pusieron) o (texto, None) si no se entiende lo que hay."""
    import re
    m = re.search(SUJETO_RE, texto, re.S)
    if not m:
        return texto, None
    mias = {str(p).strip().lower() for p in previas or []}
    suyas = [x for x in re.findall(r"<rdf:li[^>]*>(.*?)</rdf:li>", m.group(3), re.S)
             if _des_xml(x).strip().lower() not in mias]
    hay = {_des_xml(x).strip().lower() for x in suyas}
    nuevas = [e for e in dict.fromkeys(e.strip() for e in etiquetas if e.strip()) if e.lower() not in hay]
    cuerpo = "".join("<rdf:li>%s</rdf:li>" % x for x in suyas) + "".join("<rdf:li>%s</rdf:li>" % _xml(e) for e in nuevas)
    return texto[:m.start(3)] + cuerpo + texto[m.end(3):], nuevas


def _poner_color(texto, color, mio):
    """(mejora 2468) La etiqueta de color en el XMP que la foto ya trae (sin nuestro bloque): si su «xmp:Label» está
    vacía o es la que pusimos antes (`mio`), se cambia ALLÍ (dos en un paquete no valen); si lleva otra, es de la
    persona y no se toca. Devuelve (texto, "aqui" = va en nuestro bloque | "alli" = quedó en el suyo | None = no va)."""
    import re
    m = re.search(LABEL_RE, texto)
    if m:
        valor = m.group(1) if m.group(1) is not None else m.group(3)
        if not (mio and _des_xml(valor).strip() == mio):
            return texto, None
        a, b = (m.start(1), m.end(1)) if m.group(1) is not None else (m.start(3), m.end(3))
        return texto[:a] + _atr(color) + texto[b:], "alli"
    v = re.search(LABEL_VACIA_RE, texto)
    if v:
        nuevo = "<xmp:Label>%s</xmp:Label>" % _xml(color) if v.group(0).startswith("<") else 'xmp:Label="%s"' % _atr(color)
        return texto[:v.start()] + nuevo + texto[v.end():], "alli"
    return texto, "aqui"


def _bloque_xmp(campos, con_palabras, estrellas=None, propias=True, color=None, palabras=None):
    """estrellas (1-5): las que ponemos (quedan anotadas en trailer:estrellas); propias = van en ESTE bloque (si la foto
    ya traia «xmp:Rating» en otro bloque, se cambia alli: _escribir_jpg). (21-dic) color = (etiqueta, True si va en este
    bloque), anotada en trailer:color; palabras = las que se sumaron a las de la foto (trailer:palabras)."""
    alt = '<rdf:Alt><rdf:li xml:lang="x-default">%s</rdf:li></rdf:Alt>'
    gente = [p.strip() for p in str(campos.get("personas") or "").split(";") if p.strip()]
    lugar = str(campos.get("lugar") or "").strip()
    x = ['<rdf:Description rdf:about="" ' + ESPACIO + (' trailer:estrellas="%d"' % estrellas if estrellas else "")
         + (' trailer:color="%s"' % _atr(color[0]) if color else "")
         + (' trailer:palabras="%s"' % _atr("; ".join(palabras)) if palabras else "")
         + ' xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:exif="http://ns.adobe.com/exif/1.0/" '
         'xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/" xmlns:xmp="http://ns.adobe.com/xap/1.0/" '
         'xmlns:MicrosoftPhoto="http://ns.microsoft.com/photo/1.0/"'
         + (' xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/"' if gente else "")
         + (' xmlns:Iptc4xmpCore="http://iptc.org/std/Iptc4xmpCore/1.0/xmlns/"' if lugar else "") + '>']
    if estrellas:                                    # (24-nov) las estrellas de Propiedades > Detalles y del Explorador
        if propias:
            x.append("<xmp:Rating>%d</xmp:Rating>" % estrellas)
        x.append("<MicrosoftPhoto:Rating>%d</MicrosoftPhoto:Rating>" % PORCIENTO[estrellas])
    if color and color[1]:                           # (mejora 2468) la etiqueta de color: Lightroom, Bridge
        x.append("<xmp:Label>%s</xmp:Label>" % _xml(color[0]))
    if gente:                                        # (mejora 2469) «Persona mostrada» de IPTC: Lightroom, Bridge
        x.append("<Iptc4xmpExt:PersonInImage><rdf:Bag>%s</rdf:Bag></Iptc4xmpExt:PersonInImage>" % "".join(
            "<rdf:li>%s</rdf:li>" % _xml(p) for p in gente))
    if lugar:                                        # (mejora 2470) el lugar con nombre («Sublocalidad» de IPTC)
        x.append("<Iptc4xmpCore:Location>%s</Iptc4xmpCore:Location>" % _xml(lugar))
    if campos.get("titulo"):
        x.append("<dc:title>" + alt % _xml(campos["titulo"]) + "</dc:title>")
        x.append("<photoshop:Headline>%s</photoshop:Headline>" % _xml(campos["titulo"]))
    if campos.get("comentario"):
        x.append("<dc:description>" + alt % _xml(campos["comentario"]) + "</dc:description>")
        x.append("<exif:UserComment>" + alt % _xml(campos["comentario"]) + "</exif:UserComment>")
    if campos.get("etiquetas") and con_palabras:
        x.append("<dc:subject><rdf:Bag>%s</rdf:Bag></dc:subject>" % "".join(
            "<rdf:li>%s</rdf:li>" % _xml(e.strip()) for e in campos["etiquetas"].split(";") if e.strip()))
    x.append("</rdf:Description>")
    return "".join(x)


def _leer_jpg(ruta):
    import re
    out = {}
    try:
        with open(ruta, "rb") as f:
            b = f.read(4 << 20)
        segs, _ = _jpg_cabecera(b)
        for m, p, n in segs:
            if m == 0xE1 and b[p + 4:p + 4 + len(XMP_ID)] == XMP_ID:
                t = b[p + 4 + len(XMP_ID):p + n].decode("utf-8", "replace")
                r0 = re.search(BLOQUE_RE, t, re.S)
                if not r0:
                    return out
                blo = r0.group(0)
                # (24-nov) nuestras estrellas, y si la foto lleva OTRAS (las puso la persona o su programa)
                mias = re.search(r'trailer:estrellas="(\d)"', blo)
                ajena = re.search(RATING_RE, re.sub(BLOQUE_RE, "", t, flags=re.S))
                extra = {}
                if mias and (ajena is None or ajena.group(2) == mias.group(1)):
                    extra["estrellas"] = mias.group(1)
                elif ajena is not None and ajena.group(2) not in ("0", "-"):
                    extra["estrellas_ajenas"] = "1"

                def uno(etq):
                    r = re.search(r"<%s>.*?<rdf:li[^>]*>(.*?)</rdf:li>" % etq, blo, re.S)
                    return r.group(1).replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&") if r else ""
                out = {"titulo": uno("dc:title"), "comentario": uno("dc:description")}
                pal = re.search(r"<dc:subject><rdf:Bag>(.*?)</rdf:Bag>", blo, re.S)
                if pal:
                    out["etiquetas"] = "; ".join(x.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
                                                 for x in re.findall(r"<rdf:li>(.*?)</rdf:li>", pal.group(1)))
                # (21-dic, mejoras 2466-2470) lo que se sumó a las palabras de la foto, el color, las personas y el lugar
                cab = blo[:blo.index(">") + 1]
                sumadas = re.search(r'trailer:palabras="([^"]*)"', cab)
                if sumadas and not pal:
                    out["etiquetas"] = _des_xml(sumadas.group(1))
                col = re.search(r'trailer:color="([^"]*)"', cab)
                resto = re.sub(BLOQUE_RE, "", t, flags=re.S)
                otra = re.search(LABEL_RE, resto)
                if col:
                    out["color"] = _des_xml(col.group(1))
                if otra and not (col and _des_xml(otra.group(1) if otra.group(1) is not None else otra.group(3)).strip()
                                 == _des_xml(col.group(1))):
                    extra["color_ajeno"] = "1"
                gen = re.search(r"<Iptc4xmpExt:PersonInImage><rdf:Bag>(.*?)</rdf:Bag>", blo, re.S)
                if gen:
                    out["personas"] = "; ".join(_des_xml(x) for x in re.findall(r"<rdf:li>(.*?)</rdf:li>", gen.group(1)))
                lug = re.search(r"<Iptc4xmpCore:Location>(.*?)</Iptc4xmpCore:Location>", blo, re.S)
                if lug:
                    out["lugar"] = _des_xml(lug.group(1))
                return dict({k: v for k, v in out.items() if v}, **extra)
    except (ValueError, OSError):
        pass
    return out


def _escribir_jpg(ruta, campos):
    import re
    with open(ruta, "rb") as f:
        b = f.read()
    segs, sos = _jpg_cabecera(b)
    xmp = next(((p, n) for m, p, n in segs if m == 0xE1 and b[p + 4:p + 4 + len(XMP_ID)] == XMP_ID), None)
    est = int(campos["estrellas"]) if str(campos.get("estrellas") or "") in ("1", "2", "3", "4", "5") else None
    if xmp is not None:
        texto = b[xmp[0] + 4 + len(XMP_ID):xmp[0] + xmp[1]].decode("utf-8")
        viejo = re.search(BLOQUE_RE, texto, re.S)
        mias = re.search(r'trailer:estrellas="(\d)"', viejo.group(0)) if viejo else None
        texto = re.sub(BLOQUE_RE, "", texto, flags=re.S)
        if "</rdf:RDF>" not in texto:
            return None
        # (24-nov) las estrellas: la camara suele dejar «xmp:Rating="0"» (sin estrellas) en SU bloque: se cambia ahi
        # (dos «xmp:Rating» en un paquete no valen). Si lleva de 1 a 5 y no las pusimos nosotros, son de la persona:
        # no se tocan.
        ajena, propias = re.search(RATING_RE, texto), True
        if est and ajena is not None:
            if ajena.group(2) in ("0", "-") or (mias and ajena.group(2) == mias.group(1)):
                texto = texto[:ajena.start(2)] + str(est) + texto[ajena.end(2):]
                propias = False
            else:
                est = None
        con_palabras, color, sumadas = "<dc:subject" not in texto, None, None
        cab_vieja = viejo.group(0)[:viejo.group(0).index(">") + 1] if viejo else ""
        if campos.get("color") and _mejora(2468):   # (21-dic) la etiqueta de color: en su «xmp:Label» si está vacía
            mio = re.search(r'trailer:color="([^"]*)"', cab_vieja)
            texto, donde = _poner_color(texto, campos["color"], _des_xml(mio.group(1)) if mio else None)
            color = (campos["color"], donde == "aqui") if donde else None
        previas = re.search(r'trailer:palabras="([^"]*)"', cab_vieja)
        sumar = bool(campos.get("etiquetas")) and _mejora(2466)
        if not con_palabras and (sumar or previas):
            # (21-dic) la foto ya trae palabras clave (las de su programa): las nuestras se suman a las suyas (y con el
            # interruptor apagado, las que pusimos antes se quitan: quedan solo las suyas)
            texto, sumadas = _sumar_palabras(texto, campos["etiquetas"].split(";") if sumar else [],
                                             _des_xml(previas.group(1)).split(";") if previas else [])
        bloque = _bloque_xmp(campos, con_palabras, est, propias, color, sumadas)   # las palabras que ya traiga, quedan
        texto = texto.replace("</rdf:RDF>", bloque + "</rdf:RDF>", 1)
        if len(texto.encode("utf-8")) > 65000:                       # sin el relleno en blanco del paquete
            texto = re.sub(r"[ \t\r\n]{3,}", "\n", texto)
        ini, fin = xmp[0], xmp[0] + xmp[1]
    else:
        texto = ('<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/">'
                 '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">%s</rdf:RDF></x:xmpmeta>'
                 '<?xpacket end="w"?>' % _bloque_xmp(campos, True, est, True,
                                                     (campos["color"], True) if campos.get("color") and _mejora(2468)
                                                     else None))
        tras = [s for s in segs if s[0] in (0xE0, 0xE1)]               # despues del JFIF y del EXIF
        ini = fin = (tras[-1][1] + tras[-1][2]) if tras else 2
    carga = XMP_ID + texto.encode("utf-8")
    if len(carga) + 2 > 65535:
        return None
    nuevo = b[:ini] + b"\xff\xe1" + struct.pack(">H", len(carga) + 2) + carga + b[fin:]
    # (15-dic, mejora 980 de las 1000) antes de escribir: la imagen (desde el inicio del escaneo) tiene que ser la misma,
    # byte a byte; si no, no se escribe
    if _mejora(1980) and nuevo[_jpg_cabecera(nuevo)[1]:] != b[sos:]:
        return None
    return nuevo, b[:sos]


def _reemplazar_entero(ruta, datos, st):
    """Escribe el archivo nuevo al lado y lo cambia de golpe (si se corta la luz, queda el anterior entero)."""
    if not se_puede_escribir():
        raise PermissionError("TRAILER_NO_ESCRIBIR_MATERIAL=1: el material no se toca")
    tmp = ruta + ".escribiendo"
    try:
        with open(tmp, "wb") as f:
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        import rutas
        rutas.reemplazar(tmp, ruta, hasta=2.0)           # (corto: con muchas fotos abiertas en otro programa se sumaría)
    except BaseException:
        # (4-dic, VISTO en D:\14 NOV ZONA 11 BODA\ORIGINAL\FOTOS: 25 «FOTO nnn.jpg.escribiendo» de 1,9 MB del 3-dic, todos
        # en 6 s: la foto estaba abierta en otro programa y os.replace fallo) la copia es NUESTRA: se quita; la foto
        # queda como estaba
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    os.utime(ruta, ns=(st.st_atime_ns, st.st_mtime_ns))
    if os.name == "nt":                          # la fecha de creacion tambien, como estaba
        try:
            import ctypes
            from ctypes import wintypes
            k = ctypes.windll.kernel32
            k.CreateFileW.restype = wintypes.HANDLE
            h = k.CreateFileW(ruta, 0x0100, 7, None, 3, 0x02000000, None)      # FILE_WRITE_ATTRIBUTES, OPEN_EXISTING
            if h and h != wintypes.HANDLE(-1).value:
                t = int(getattr(st, "st_birthtime_ns", st.st_ctime_ns) // 100 + 116444736000000000)
                ft = wintypes.FILETIME(t & 0xFFFFFFFF, t >> 32)
                k.SetFileTime(wintypes.HANDLE(h), ctypes.byref(ft), None, None)
                k.CloseHandle(wintypes.HANDLE(h))
        except Exception:
            pass


def leer(ruta):
    """{"titulo", "comentario", "descripcion", "etiquetas"} que haya en el archivo (los que haya)."""
    if ruta.lower().endswith(EXT_FOTO):
        return _leer_jpg(ruta)
    out = {}
    try:
        arriba = _arriba(ruta)
        t, p, n = next(a for a in arriba if a[0] == b"moov")
        with open(ruta, "rb") as f:
            f.seek(p)
            moov = f.read(n)
        udta = next(h for h in _atomos(moov, 8, len(moov)) if h[0] == b"udta")
        try:                                                   # (24-nov) las estrellas que se ven en Windows
            x = next(h for h in _atomos(moov, udta[1] + udta[3], udta[1] + udta[2]) if h[0] == b"Xtra")
            puse, _, ajenas = _xtra_nuestro(_xtra_leer(moov[x[1] + x[3]:x[1] + x[2]]))
            if puse is not None:
                out["estrellas"] = str(puse)
            if ajenas is not None:
                out["estrellas_ajenas"] = "1"
        except StopIteration:
            pass
        except (ValueError, struct.error):                     # un Xtra que no se entiende no se toca: como si fuera
            out["estrellas_ajenas"] = "1"                      # de la persona (asi no se intenta en cada pasada)
        meta = next(h for h in _atomos(moov, udta[1] + udta[3], udta[1] + udta[2]) if h[0] == b"meta")
        ilst = next(h for h in _atomos(moov, meta[1] + meta[3] + 4, meta[1] + meta[2]) if h[0] == b"ilst")
        al_reves = {v: k for k, v in CLAVES.items()}
        for t3, p3, n3, cab3 in _atomos(moov, ilst[1] + ilst[3], ilst[1] + ilst[2]):
            if t3 in al_reves:
                d = next(h for h in _atomos(moov, p3 + cab3, p3 + n3) if h[0] == b"data")
                out[al_reves[t3]] = moov[d[1] + d[3] + 8:d[1] + d[2]].decode("utf-8", "replace")
    except (StopIteration, ValueError, OSError):
        pass
    return out


def al_dia(ruta, campos, ya=None):
    """True si el archivo YA lleva eso (no hay que escribirlo): titulo, comentario y, salvo que la persona haya puesto
    las suyas, las estrellas; en los videos tambien las etiquetas. Los espacios de mas no cuentan."""
    ya = leer(ruta) if ya is None else ya
    junto = lambda t: " ".join(str(t or "").split())
    foto = ruta.lower().endswith(EXT_FOTO)
    claves = ["titulo", "comentario"] + ([] if foto else ["etiquetas"])
    # (21-dic, mejoras 2471 y 2472) el sello «programa X» y el HISTORIAL se ponen al escribir: no cuentan al comparar
    limpio = lambda k, t: junto(_estable(t)) if k == "comentario" else junto(t)
    if _mejora(3080):                            # ni una etiqueta que sale de comparar con el resto del evento
        quita, limpio_1 = lambda t: "; ".join(x for x in str(t or "").split("; ") if x != "de las más bonitas"), limpio
        limpio = lambda k, t: limpio_1(k, quita(t) if k == "etiquetas" else t)
    if any(limpio(k, ya.get(k)) != limpio(k, campos.get(k)) and not (
            k == "comentario" and _mejora(3080) and _misma_hora(limpio(k, ya.get(k)), limpio(k, campos.get(k)))) for k in claves):
        return False
    if foto:                                     # (21-dic) el color, las personas y el lugar de las fotos, si van
        if campos.get("color") and not ya.get("color_ajeno") and junto(ya.get("color")) != junto(campos["color"]):
            return False
        if any(campos.get(k) and junto(ya.get(k)) != junto(campos[k]) for k in ("personas", "lugar")):
            return False
    if ya.get("estrellas_ajenas") or junto(ya.get("estrellas")) == junto(campos.get("estrellas")):
        return True
    # (25-dic, mejora 3080) con todo lo demás igual, una estrella arriba o abajo es que el evento con que se compara creció
    try:
        return _mejora(3080) and abs(int(ya["estrellas"]) - int(campos["estrellas"])) <= 1
    except (KeyError, TypeError, ValueError):
        return False


# ------------------------------------------------------------------ (21-dic, mejora 2475) al lado, si dentro no se puede
# Un video con la cabecera antes de la imagen («faststart»: exportado), un formato que no es MP4/MOV/JPG (.mts, .avi,
# .png), un JPG con el paquete XMP lleno, un disco de solo lectura o un archivo abierto en otro programa: hasta hoy sus
# metadatos legibles no quedaban en ningún sitio (el análisis sí: .trailer/analisis.json, el flujo «:trailer» y
# DATOS/fichas). Ahora van en «.trailer/metadatos/<archivo>.trailer.json» de SU carpeta (la misma carpeta oculta del
# respaldo) y, si esa carpeta tampoco deja escribir, en DATOS/fichas/al_lado/<llave de la carpeta>/.
AL_LADO = os.path.join(".trailer", "metadatos")
AL_LADO_EXT = ".trailer.json"


def _rutas_al_lado(ruta):
    """[junto al material, en DATOS] donde puede ir el archivo de al lado de `ruta`."""
    nombre = os.path.basename(ruta) + AL_LADO_EXT
    out = [os.path.join(os.path.dirname(os.path.abspath(ruta)), AL_LADO, nombre)]
    try:
        import hashlib
        import rutas
        llave = os.path.normcase(os.path.dirname(os.path.abspath(ruta)))
        h = hashlib.blake2b(llave.encode("utf-8", "surrogatepass"), digest_size=8).hexdigest()
        out.append(os.path.join(rutas.DATOS, "fichas", "al_lado", h, nombre))
    except Exception:
        pass
    return out


def leer_al_lado(ruta):
    """Los campos que quedaron en el archivo de al lado (o {}): los mismos de leer(), más «porque»."""
    import json
    for p in _rutas_al_lado(ruta):
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("campos"), dict):
                return dict(d["campos"], porque=str(d.get("porque") or ""))
        except Exception:
            continue
    return {}


def leer_todo(ruta):
    """Lo escrito DENTRO del archivo y, si dentro no hay nada nuestro, lo del archivo de al lado."""
    d = leer(ruta)
    return d if MARCA in str(d.get("comentario") or "") else (leer_al_lado(ruta) or d)


def escribir_al_lado(ruta, campos, porque=""):
    """Deja los campos en el archivo de al lado. True si quedaron (o ya estaban iguales). No lanza nunca."""
    import json
    try:
        if not se_puede_escribir():
            return False
        limpios = {k: " ".join(str(v).split()) for k, v in campos.items() if isinstance(v, str) and v}
        ya = leer_al_lado(ruta)
        if ya and {k: v for k, v in ya.items() if k != "porque"} == limpios:
            return True
        try:
            tam = os.path.getsize(ruta)
        except OSError:
            tam = None
        datos = {"marca": MARCA, "archivo": os.path.basename(ruta), "tamano": tam, "porque": porque, "campos": limpios}
        for p in _rutas_al_lado(ruta):
            try:
                d = os.path.dirname(p)
                os.makedirs(d, exist_ok=True)
                tmp = p + ".escribiendo"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(datos, f, ensure_ascii=False, indent=1)
                import rutas
                rutas.reemplazar(tmp, p, hasta=2.0)
                if os.name == "nt" and p.startswith(os.path.dirname(os.path.abspath(ruta))):
                    try:
                        import ctypes
                        ctypes.windll.kernel32.SetFileAttributesW(os.path.dirname(d), 2)     # «.trailer», oculta
                    except Exception:
                        pass
                return True
            except OSError:
                continue
    except Exception:
        pass
    return False


def _quitar_al_lado(ruta):
    """Ya quedó escrito DENTRO: el archivo de al lado (nuestro) sobra y diría otra cosa con el tiempo."""
    for p in _rutas_al_lado(ruta):
        try:
            if os.path.isfile(p):
                os.remove(p)
        except OSError:
            pass


# ------------------------------------------------------------------ (21-dic, mejora 2474) que lo escrito se pueda leer
# escribir() ya vuelve a leer con NUESTRO lector cada archivo que escribe; lo que no se sabía es si OTRO programa lo abre.
# 1 de cada COMPROBAR_CADA archivos escritos (y el primero) se abre con ffprobe: que el archivo se entienda entero y,
# en un video, que el comentario y el título se lean tal cual. Si no, un aviso en el registro (y en comprobaciones()).
COMPROBAR_CADA = 20
_COMPROBADO = {"escritos": 0, "vistos": 0, "fallos": []}


def _avisar(msg):
    try:
        import registro
        registro.aviso(msg, "metadatos")
    except Exception:
        try:
            print(msg, file=sys.stderr)
        except Exception:
            pass


def comprobar(ruta, campos=None):
    """"" si el archivo se abre y lo escrito se lee desde fuera; si no, el motivo. Con ffprobe (el del programa); sin
    él, con nuestro lector y la estructura del archivo."""
    import json
    import shutil
    import subprocess
    junto = lambda t: " ".join(str(t or "").split())
    try:
        propio = leer(ruta)
        if campos and campos.get("comentario") and junto(propio.get("comentario")) != junto(campos["comentario"]):
            return "el comentario leído no es el escrito"
        foto = ruta.lower().endswith(EXT_FOTO)
        if foto:
            with open(ruta, "rb") as f:
                b = f.read()
            _jpg_cabecera(b)
            if b.rstrip(b"\x00")[-2:] != b"\xff\xd9" and b"\xff\xd9" not in b[-4096:]:
                return "el JPG no termina como un JPG"
        else:
            arriba = _arriba(ruta)
            if not any(a[0] == b"moov" for a in arriba) or not any(a[0] == b"mdat" for a in arriba):
                return "al video le falta la cabecera o la imagen"
        exe = shutil.which("ffprobe")
        if not exe:
            return ""
        sin_ventana = 0
        try:
            import rutas
            sin_ventana = rutas.SIN_VENTANA
        except Exception:
            pass
        r = subprocess.run([exe, "-v", "error", "-show_entries",
                            "format=duration:format_tags=comment,title:stream=codec_type,width,height", "-of", "json",
                            ruta], capture_output=True, stdin=subprocess.DEVNULL, timeout=60, creationflags=sin_ventana)
        if r.returncode != 0:
            return "ffprobe no lo abre (%s)" % junto(r.stderr.decode("utf-8", "replace"))[:120]
        d = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
        if not any(s.get("codec_type") == "video" and s.get("width") for s in d.get("streams") or []):
            return "ffprobe no ve la imagen"
        if not foto and campos and campos.get("comentario"):
            tags = {str(k).lower(): v for k, v in ((d.get("format") or {}).get("tags") or {}).items()}
            # «dentro de»: un MOV de cámara con su propio comentario en otro sitio de la cabecera sale junto al nuestro
            if junto(campos["comentario"]) not in junto(tags.get("comment")):
                return "ffprobe no lee el comentario escrito"
        return ""
    except Exception as ex:
        return "%s: %s" % (type(ex).__name__, ex)


def _comprobar_uno_de_cada(ruta, campos):
    try:
        _COMPROBADO["escritos"] += 1
        if _COMPROBADO["escritos"] % COMPROBAR_CADA != 1:
            return
        _COMPROBADO["vistos"] += 1
        mal = comprobar(ruta, campos)
        if mal:
            _COMPROBADO["fallos"].append((ruta, mal))
            _avisar("Aviso: los metadatos escritos en %s no se pueden leer desde fuera (%s). El original está en su "
                    "carpeta .trailer/original: «python PROGRAMA/analisis/metadatos.py restaurar <archivo>»."
                    % (os.path.basename(ruta), mal))
    except Exception:
        pass


def escribir(ruta, campos):
    """Pone las etiquetas en el archivo. campos: {"titulo", "comentario", "descripcion", "etiquetas", "estrellas"}
    (textos; estrellas «1» a «5»; en las fotos también «color», «personas» y «lugar»). True si quedaron escritas (o ya
    estaban iguales); False si el archivo no es de los que se pueden tocar sin riesgo.
    (21-dic) Al escribir se sella la versión y se lleva el historial (_sellar: mejoras 2471 y 2472); 1 de cada 20 se
    comprueba desde fuera (2474) y, si dentro no se puede, los campos quedan en un archivo de al lado (2475)."""
    if not se_puede_escribir():                  # (15-dic) prueba en seco: el material no se toca
        return False
    ya = None
    try:
        if _mejora(2471) or _mejora(2472):
            ya = leer(ruta)
            campos = _sellar(campos, ya)
    except Exception:
        ya = None
    estado = {}
    try:
        ok = _escribir_dentro(ruta, campos, ya, estado)
    except Exception as ex:
        if _mejora(2475):
            escribir_al_lado(ruta, campos, "no se pudo abrir para escribir (%s)" % type(ex).__name__)
        raise
    if ok:
        if estado.get("escrito") and _mejora(2474):
            _comprobar_uno_de_cada(ruta, estado.get("campos") or campos)
        if _mejora(2475):
            _quitar_al_lado(ruta)
    elif _mejora(2475):
        escribir_al_lado(ruta, campos, estado.get("porque") or "este archivo no admite metadatos dentro")
    return ok


def _escribir_dentro(ruta, campos, ya=None, estado=None):
    """El trabajo de escribir(): dentro del archivo. ya = lo ya leído de él (para no leerlo dos veces); estado recibe
    «escrito» (True si se tocó el archivo), «campos» (lo que quedó) y «porque» (por qué no se pudo)."""
    estado = {} if estado is None else estado
    if ruta.lower().endswith(EXT_FOTO):
        campos = {k: " ".join(str(v).split()) for k, v in campos.items()
                  if k in ("titulo", "comentario", "etiquetas", "estrellas", "color", "personas", "lugar")
                  and v and isinstance(v, str)}
        ya = _leer_jpg(ruta) if ya is None else ya
        if ya and al_dia(ruta, campos, ya):
            return True
        st = os.stat(ruta)
        r = _escribir_jpg(ruta, campos)
        if r is None:
            estado["porque"] = "el paquete XMP de la foto no admite más (o no se entiende)"
            return False
        nuevo, cabecera = r
        _jpg_cabecera(nuevo)                                     # que lo nuevo se pueda leer antes de escribir
        d = _carpeta_respaldo(ruta)
        if not any(f.startswith(os.path.basename(ruta) + ".") for f in (os.listdir(d) if os.path.isdir(d) else [])):
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "%s.%d.cabecera" % (os.path.basename(ruta), st.st_size)), "wb") as f:
                f.write(cabecera)
        _reemplazar_entero(ruta, nuevo, st)
        estado["escrito"], estado["campos"] = True, campos
        return bool(_leer_jpg(ruta).get("comentario") == campos.get("comentario"))
    if not ruta.lower().endswith(EXT):
        estado["porque"] = "formato sin metadatos dentro (%s)" % (os.path.splitext(ruta)[1].lower() or "sin extensión")
        return False
    campos = {k: str(v) for k, v in campos.items() if (k in CLAVES or k == "estrellas") and v}
    ya = leer(ruta) if ya is None else ya
    if _mejora(1972):        # (mejora 972) lo que el video ya traía (de la cámara o de la persona) se conserva
        try:
            campos = _con_ajenos(campos, _ilst_original(ruta) if MARCA in (ya.get("comentario") or "") else ya)
        except Exception:
            pass
    if al_dia(ruta, campos, ya) and ya.get("descripcion", "") == campos.get("descripcion", ""):
        return True
    arriba = _arriba(ruta)
    tipos = [a[0] for a in arriba]
    if b"moov" not in tipos or b"mdat" not in tipos:
        estado["porque"] = "el video no tiene la estructura de un MP4/MOV"
        return False
    i_moov = tipos.index(b"moov")
    if any(t == b"mdat" for t in tipos[i_moov + 1:]):          # cabecera antes de la imagen: no se toca
        estado["porque"] = "video con la cabecera antes de la imagen (exportado «faststart»): no se toca"
        return False
    ini = arriba[i_moov][1]
    st = os.stat(ruta)
    with open(ruta, "rb") as f:
        f.seek(ini)
        cola = f.read()
    moov = cola[:arriba[i_moov][2]]
    nueva = _moov_nuevo(moov, campos) + cola[len(moov):]
    _atomos(nueva, 0, len(nueva))                              # que lo nuevo se pueda leer entero antes de escribir
    resp = os.path.join(_carpeta_respaldo(ruta), "%s.%d.cola" % (os.path.basename(ruta), st.st_size))
    if not any(f.startswith(os.path.basename(ruta) + ".") for f in
               (os.listdir(_carpeta_respaldo(ruta)) if os.path.isdir(_carpeta_respaldo(ruta)) else [])):
        os.makedirs(os.path.dirname(resp), exist_ok=True)       # la primera cola es la ORIGINAL: no se pisa nunca
        with open(resp, "wb") as f:
            f.write(struct.pack(">Q", ini) + cola)
    with open(ruta, "r+b") as f:
        f.seek(ini)
        f.write(nueva)
        f.truncate()
        f.flush()
        os.fsync(f.fileno())
    os.utime(ruta, ns=(st.st_atime_ns, st.st_mtime_ns))
    estado["escrito"], estado["campos"] = True, campos
    return al_dia(ruta, campos)


def _ilst_de(moov):
    """{clave: texto} de udta/meta/ilst de una cabecera «moov» (bytes desde su propio encabezado)."""
    out = {}
    try:
        udta = next(h for h in _atomos(moov, 8, len(moov)) if h[0] == b"udta")
        meta = next(h for h in _atomos(moov, udta[1] + udta[3], udta[1] + udta[2]) if h[0] == b"meta")
        ilst = next(h for h in _atomos(moov, meta[1] + meta[3] + 4, meta[1] + meta[2]) if h[0] == b"ilst")
        al_reves = {v: k for k, v in CLAVES.items()}
        for t3, p3, n3, cab3 in _atomos(moov, ilst[1] + ilst[3], ilst[1] + ilst[2]):
            if t3 in al_reves:
                d = next(h for h in _atomos(moov, p3 + cab3, p3 + n3) if h[0] == b"data")
                out[al_reves[t3]] = moov[d[1] + d[3] + 8:d[1] + d[2]].decode("utf-8", "replace")
    except (StopIteration, ValueError, struct.error):
        pass
    return out


def _ilst_original(ruta):
    """Lo que el video traía ANTES de la primera escritura (su cola guardada en .trailer/original), o {}."""
    d = _carpeta_respaldo(ruta)
    try:
        resp = next(os.path.join(d, f) for f in os.listdir(d) if f.startswith(os.path.basename(ruta) + ".")
                    and f.endswith(".cola"))
        with open(resp, "rb") as f:
            cola = f.read()[8:]
        n, t = struct.unpack(">I4s", cola[:8])
        if t != b"moov":
            return {}
        if n == 1:
            n = struct.unpack(">Q", cola[8:16])[0]
        o = _ilst_de(cola[:n])
        # (22-dic, mejora 2596; VISTO al escribir dos veces en copias) un video ya escrito por el programa que llega a
        # otra carpeta sin su .trailer: su «original» también es nuestro, y el título y las palabras viejos se tomaban
        # por ajenos y se quedaban para siempre
        return {} if _mejora(2596) and MARCA in (o.get("comentario") or "") else o
    except (OSError, StopIteration, struct.error):
        return {}


def _con_ajenos(campos, ajenos):
    """(15-dic, mejora 972 de las 1000) Hasta hoy _moov_nuevo cambiaba el titulo, el comentario, la descripcion y las
    palabras clave que el video ya traia. Ahora el titulo ajeno se queda, el comentario y la descripcion ajenos van
    delante de los nuestros («suyo · nuestro») y las palabras se suman. Lo que lleva nuestra MARCA no es ajeno."""
    import re
    c = dict(campos)
    aj = {k: " ".join(str(v).split()) for k, v in (ajenos or {}).items()
          if k in CLAVES and str(v or "").strip() and MARCA not in str(v)}
    if aj.get("titulo"):
        c["titulo"] = aj["titulo"]
    for k in ("comentario", "descripcion"):
        if aj.get(k) and not str(c.get(k) or "").startswith(aj[k]):
            c[k] = aj[k] + (" · " + c[k] if c.get(k) else "")
    if aj.get("etiquetas"):
        todas = [e.strip() for e in re.split(r"[;,]", aj["etiquetas"] + ";" + c.get("etiquetas", "")) if e.strip()]
        c["etiquetas"] = "; ".join(dict.fromkeys(todas))
    return c


TRAILER_FLUJO = ":trailer"          # el flujo NTFS que deja analizar_material._incrustar (es nuestro)


def restaurar_carpeta(carpeta, log=print):
    """(15-dic, mejora 978 de las 1000) Cada foto y video de la carpeta vuelve a su cabecera original (.trailer/original)
    y pierde el flujo «:trailer»: originales limpios para entregar. No borra ningun archivo de la persona ni toca un
    byte de imagen; los respaldos de .trailer/original quedan."""
    hechos = flujos = 0
    if not se_puede_escribir():
        log("TRAILER_NO_ESCRIBIR_MATERIAL=1: no se restaura nada")
        return 0
    for r, dirs, fs in os.walk(carpeta):
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for f in fs:
            ruta = os.path.join(r, f)
            if not f.lower().endswith(EXT_FOTO + EXT + (".mts", ".m2ts", ".mxf", ".avi", ".mkv", ".wmv")):
                continue
            try:
                hechos += bool(restaurar(ruta))
            except Exception as ex:
                log("%s: no se pudo restaurar (%s)" % (f, ex))
            if os.name == "nt":
                try:
                    os.remove(ruta + TRAILER_FLUJO)      # solo el flujo propio; el archivo sigue
                    flujos += 1
                except OSError:
                    pass
    log("restaurados %d archivos; %d flujos «:trailer» quitados" % (hechos, flujos))
    return hechos, flujos


def restaurar(ruta):
    """Deja el archivo exactamente como antes de la primera escritura. True si habia que restaurar y se pudo."""
    if not se_puede_escribir():
        return False
    d = _carpeta_respaldo(ruta)
    if ruta.lower().endswith(EXT_FOTO):
        try:
            resp = next(os.path.join(d, f) for f in os.listdir(d) if f.startswith(os.path.basename(ruta) + ".")
                        and f.endswith(".cabecera"))
        except (OSError, StopIteration):
            return False
        st = os.stat(ruta)
        with open(ruta, "rb") as f:
            b = f.read()
        with open(resp, "rb") as f:
            cabecera = f.read()
        _reemplazar_entero(ruta, cabecera + b[_jpg_cabecera(b)[1]:], st)
        return True
    try:
        resp = next(os.path.join(d, f) for f in os.listdir(d) if f.startswith(os.path.basename(ruta) + ".")
                    and f.endswith(".cola"))
    except (OSError, StopIteration):
        return False
    st = os.stat(ruta)
    with open(resp, "rb") as f:
        b = f.read()
    ini, cola = struct.unpack(">Q", b[:8])[0], b[8:]
    with open(ruta, "r+b") as f:
        f.seek(ini)
        f.write(cola)
        f.truncate()
    os.utime(ruta, ns=(st.st_atime_ns, st.st_mtime_ns))
    return True


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "leer":
        print(leer(sys.argv[2]))
    elif len(sys.argv) > 3 and sys.argv[1] == "restaurar" and sys.argv[2] == "--carpeta":
        restaurar_carpeta(sys.argv[3])
    elif len(sys.argv) > 2 and sys.argv[1] == "restaurar":
        print(restaurar(sys.argv[2]))
    elif len(sys.argv) > 2 and sys.argv[1] == "comprobar":          # (mejora 2474) ¿se abre y se lee desde fuera?
        print(comprobar(sys.argv[2]) or "bien: se abre y lo escrito se lee")
    elif len(sys.argv) > 2 and sys.argv[1] == "todo":               # (mejora 2475) lo de dentro o lo del archivo de al lado
        print(leer_todo(sys.argv[2]))
    else:
        print(__doc__)

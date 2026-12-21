# -*- coding: utf-8 -*-
"""
musica_propia.py - Musica ORIGINAL por estilo en lugar de las canciones de la plantilla.

(17-nov, la persona: «la musica no es acorde, crea musica adecuada para reutilizarla, hay cortes feos») Las plantillas XV
traen canciones de boda y una mezcla de DJ (con sus propios cambios adentro: de ahi los cortes feos) y todas tienen dueño.
Aqui cada cancion de la plantilla tiene un PAPEL (apertura, epica, romantica, fiesta) y se cambia, en el DUPLICADO del
evento (la plantilla no se toca), por pistas propias de recursos/musica/<ESTILO>/ con ese papel (sirven para XV y boda):

    01 INTRO.mp3            -> «apertura» (pista MUSICA INTRO). La apertura es la rampa de velocidad de las 8 fotos y
                               luego arranca el video: la intro va a 144 por minuto (una corchea = 5 cuadros = una
                               foto), con 8 golpes y un IMPACTO; se coloca para que el impacto caiga al terminar las fotos.
    02 ROMANTICA *.mp3      -> «romantica» (preparativos e iglesia)
    03 FIESTA *.mp3         -> «fiesta»
    04 EPICA *.mp3          -> «epica» (llegada, versiones de 3 min en adelante)

Estilos (carpetas): 1 CINE LATINO, 2 JUVENIL, 3 CLASICO, 4 EMOTIVO; se elige con el estado «musica_estilo» o
TRAILER_MUSICA_ESTILO (sin elegir, el primero). Las pistas de un estilo (Higgsfield / ElevenLabs Music, instrumentales)
van en el mismo tono, empiezan en el primer golpe y terminan en un acorde. Un tramo de la plantilla mas largo que una
pista se llena con varias SEGUIDAS: cada una suena hasta su final natural y la siguiente entra ahi (como un disco), sin
cortes a media cancion. Para un tramo corto se prefiere la pista mas corta que lo cubre (las «CORTA» entran de golpe).
Sin carpeta o con TRAILER_MUSICA=plantilla todo sigue como antes.
"""
import json
import os
import subprocess

import rutas

CARPETA = os.path.join(rutas.RECURSOS, "musica")
MIN_S = 5.0                      # tramos mas cortos (risers, golpes) no son canciones
COLA_MIN_S = 8.0                 # una pista no entra para sonar menos que esto: la anterior se corta antes
FOTOS_S = 40 / 24.0              # las 8 fotos de 5 cuadros de la apertura: ahi cae el impacto de la intro
# papel de cada cancion de plantilla, por una palabra de su nombre (lo demas: romantica)
PALABRAS = (("fiesta", ("MIX ", "FIESTA", "BAILABLE", "BAILE")), ("epica", ("FORZA", "EPIC", "EPICA")))
EXT = (".mp3", ".wav", ".m4a", ".flac")
_medidas = None


def activa():
    return os.environ.get("TRAILER_MUSICA", "").lower() != "plantilla" and bool(estilos())


def estilos():
    """Las carpetas de estilo, en orden («1 CINE LATINO», «2 JUVENIL»...)."""
    try:
        return sorted(n for n in os.listdir(CARPETA) if n[:1].isdigit() and os.path.isdir(os.path.join(CARPETA, n)))
    except OSError:
        return []


# (17-nov) sin elegir estilo en Ajustes («Auto»), el del tipo de evento
POR_TIPO = {"xv": "CINE LATINO", "boda": "EMOTIVO", "bautizo": "CLASICO", "graduacion": "JUVENIL", "cumpleanos": "JUVENIL"}


def estilo_guardado(est, tipo):
    """(1.9.3, el cliente de la boda de JUTIAPA: «la canción del principio es de 15 años, no de boda») Lo elegido a
    mano en Ajustes PARA ESE tipo de evento («musica_estilo_tipo»), o ''. Antes habia uno solo para todo: CINE LATINO
    elegido para un XV sonaba tambien en la boda. Lo elegido antes de 1.9.3 (sin tipo) cuenta solo para XV."""
    t = str(tipo or "xv").lower()
    por = est.get("musica_estilo_tipo") or {}
    if t in por:
        return str(por[t] or "")
    if t == "xv" and est.get("musica_estilo_persona"):
        return str(est.get("musica_estilo") or "")
    return ""


# (21-dic, mejora 2393; la persona: «en la página horizontal, una opción para cambiar a música cristiana en todas las
# plantillas, para personas religiosas, y nada de reguetón o banda») con la opción encendida (estado «musica_cristiana»)
# TODO suena con el estilo CRISTIANA («5 CRISTIANA»: las canciones las pone la persona en Ajustes › Música, o en
# DATOS/musica/5 CRISTIANA con su papel en el nombre —01 INTRO, 02 ROMANTICA, 03 FIESTA, 04 EPICA—); mientras no tenga
# ninguna, con el CLASICO (instrumental). Y nunca el mix de fiesta ni la canción suelta del de 1 min, que son de fiesta.
CRISTIANA = "CRISTIANA"
CRISTIANA_SIN = "CLASICO"


def cristiana():
    """¿Está encendida «Música cristiana»? (TRAILER_MUSICA_CRISTIANA=1/0 manda sobre el estado)."""
    v = os.environ.get("TRAILER_MUSICA_CRISTIANA", "").strip()
    try:
        import mejoras
        if not mejoras.activa(2393):
            return False
    except Exception:
        pass
    if v in ("0", "1"):
        return v == "1"
    try:
        import motor
        return bool(motor.leer_estado().get("musica_cristiana"))
    except Exception:
        return False


def canciones_cristianas():
    """[pista] las canciones que hay hoy en el estilo CRISTIANA (del programa o de la persona), sin las quitadas."""
    c = next((n for n in estilos() if CRISTIANA in n.upper()), "")
    return [p for p in pistas(c) if not p["quitada"]] if c else []


def estilo_cristiano():
    """El estilo que suena con «Música cristiana»: CRISTIANA si ya tiene canciones; si no, CLASICO; si no, ''."""
    hay = estilos()
    c = next((n for n in hay if CRISTIANA in n.upper()), "")
    if c and any(not p["quitada"] for p in pistas(c)):
        return c
    return next((n for n in hay if CRISTIANA_SIN in n.upper()), "")


def estilo_elegido(tipo=None):
    """El estilo de Ajustes para este tipo de evento (estilo_guardado) o TRAILER_MUSICA_ESTILO; «Auto», el del tipo
    (POR_TIPO); sin elegir, EMOTIVO; si no existe, el primero. (mejora 2393) Con «Música cristiana», el cristiano."""
    hay = estilos()
    if cristiana():
        e = estilo_cristiano()
        if e:
            return e
    quiero = os.environ.get("TRAILER_MUSICA_ESTILO", "")
    if not quiero:
        try:
            import motor
            est = motor.leer_estado()
            if tipo is None:
                tipo = est.get("tipo_evento", "xv")
            # (1.8.5, la persona) de fabrica EMOTIVO, hasta que se elija otro en Ajustes / Tráilers
            quiero = estilo_guardado(est, tipo) or "EMOTIVO"
        except Exception:
            quiero = ""
    q = str(quiero).strip().upper()
    if q == "PLANTILLA":                                    # Ajustes > Sonido > Música > Plantilla
        return ""
    if q in ("", "AUTO"):
        if tipo is None:
            try:
                import motor
                tipo = motor.leer_estado().get("tipo_evento", "xv")
            except Exception:
                tipo = "xv"
        q = POR_TIPO.get(str(tipo or "xv").lower(), "")
    if q and CRISTIANA in q:                                # elegido en Ajustes y todavía sin canciones: el clásico
        return estilo_cristiano() or (hay[0] if hay else "")
    return next((n for n in hay if q and q in n.upper()), hay[0] if hay else "")


def _medir(ruta):
    """(entrada_s, final_s, impacto_s): donde empieza y termina de sonar la pista (-40 dB) y, en sus primeros 6 s, el
    mayor salto de volumen (el impacto de una intro)."""
    import array
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", ruta, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                           capture_output=True, timeout=300, creationflags=rutas.SIN_VENTANA).stdout
    m = array.array("h")
    m.frombytes(crudo[:len(crudo) // 2 * 2])
    n = 400                                                          # trozos de 50 ms
    e = [sum(x * x for x in m[i:i + n]) / float(n) for i in range(0, len(m) - n + 1, n)]
    suena = [i for i, v in enumerate(e) if v > 107374.0]             # -40 dB
    if not suena:
        return 0.0, len(m) / 8000.0, 0.0
    r = [v ** 0.5 for v in e]
    mejor, imp, cerca, imp_c = 0.0, 0.0, 0.0, 0.0
    for i in range(16, min(len(r) - 4, 120)):                        # de 0,8 a 6 s: 150 ms despues contra 300 ms antes
        salto = sum(r[i:i + 3]) / 3.0 - sum(r[i - 6:i]) / 6.0
        if salto > mejor:
            mejor, imp = salto, i * 0.05
        if 1.3 <= i * 0.05 <= 2.1 and salto > cerca:                 # el que ya cae donde terminan las fotos (1,67 s)
            cerca, imp_c = salto, i * 0.05
    # (medido: 3 de las 4 intros traen un impacto a 1,7 s y otro mayor a 3,35 s) si hay uno fuerte donde acaban las
    # fotos, ese: la intro empieza en su principio y suena hasta que entra la cancion siguiente (con el de 3,35 s
    # quedaba 1 s casi en silencio antes de la romantica)
    if cerca >= 0.6 * mejor:
        imp = imp_c
    # (17-nov, medido en el de 15 min: 2,5 s casi en silencio donde una fiesta acababa y entraba la otra) para
    # ENCADENAR no vale el -40 dB: la cola del acorde final y la subida inicial son muy bajas. Entrada fuerte: -32 dB;
    # final fuerte: -27 dB (ahi se apaga la que sale y entra la siguiente).
    fuerte_e = next((i for i, v in enumerate(e) if v > 677000.0), suena[0])          # -32 dB
    fuerte_f = next((i for i in range(len(e) - 1, -1, -1) if e[i] > 2142000.0), suena[-1])   # -27 dB
    return (max(0.0, suena[0] * 0.05 - 0.03), min(len(m) / 8000.0, (suena[-1] + 1) * 0.05), imp,
            max(0.0, fuerte_e * 0.05 - 0.03), min(len(m) / 8000.0, (fuerte_f + 1) * 0.05 + 0.4))


def medidas(ruta):
    """Las de _medir, guardadas por nombre y tamaño (datos/analisis/musica_propia.json)."""
    global _medidas
    cache = os.path.join(rutas.ANALISIS, "musica_propia.json")
    if _medidas is None:
        try:
            with open(cache, encoding="utf-8") as f:
                _medidas = json.load(f)
        except Exception:
            _medidas = {}
    k = "v3|%s|%d|%d" % (os.path.basename(os.path.dirname(ruta)) + "/" + os.path.basename(ruta), os.path.getsize(ruta),
                         int(os.path.getmtime(ruta)))
    if k not in _medidas:
        try:
            _medidas[k] = list(_medir(ruta))
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            with open(cache, "w", encoding="utf-8") as f:
                json.dump(_medidas, f)
        except Exception:
            return [0.0, 0.0, 0.0, 0.0, 0.0]
    return _medidas[k]


# ---------------------------------------------------------------- (21-dic, mejoras 2487-2494) la ficha de cada canción
# analisis/musica_ficha.py mide UNA vez cada canción (volumen entero, pico real, tono, partes, energía, finales) y lo
# guarda en datos/analisis/musica_ficha.json. Aquí, lo que el armado necesita a mano. Nada de esto lanza.
def _mejora(n):
    try:
        import mejoras
        return mejoras.activa(n)
    except Exception:
        return True


def ficha(ruta):
    """La ficha de la canción (musica_ficha.ficha) o {}."""
    try:
        import musica_ficha
        return musica_ficha.ficha(ruta) or {}
    except Exception:
        return {}


def baja_pico(ruta, ganancia_db=None, tope=-1.0):
    """(mejora 2488) Cuántos dB hay que BAJAR esta canción (≥ 0) para que su pico real no pase de `tope` dBTP con
    `ganancia_db` puesta (None: la que le dará mezcla.nivelar al llevarla a -18 LUFS). MEDIDO el 21-dic: de las 40
    canciones de los estilos, ninguna pasa de -1 dBTP ya nivelada (la peor queda en -2,1: todas suenan más fuerte que
    -18 LUFS y nivelar las BAJA); de las 42 de «Tu música» pasa una (Nuvole Bianche en vivo: -25,5 LUFS con pico -5,3,
    nivelada sube 7,5 dB y su pico queda en +2,2). 0.0 si cabe o no hay medida."""
    try:
        import musica_ficha
        return musica_ficha.baja_pico(ruta, ganancia_db, tope)
    except Exception:
        return 0.0


def sin_letra(ruta):
    """(mejora 2492) True si se SABE que la canción no lleva letra: una pista original del programa (instrumentales
    por encargo: están en recursos/musica/<estilo> y no llevan « - » en el nombre), o lo dice su nombre («(PIANO)»,
    «INSTRUMENTAL»…) o suena a piano solo (musica_ficha.letra). False = no se sabe (trátala como cantada)."""
    if not _mejora(2492):
        return False
    try:
        if not con_derechos(ruta) and os.path.normcase(os.path.abspath(ruta)).startswith(
                os.path.normcase(os.path.abspath(CARPETA)) + os.sep) and BIBLIOTECA not in ruta:
            return True
        import musica_ficha
        return musica_ficha.letra(ruta) == "no"
    except Exception:
        return False


def _choque(previa, r):
    """(mejora 2490) 0 si `r` combina con la canción que suena antes (mismo tono, su relativo o uno vecino en el
    círculo de quintas), 1 si choca. 0 también sin canción previa, sin medida o con la mejora apagada: solo desempata."""
    if not previa or previa == r or not _mejora(2490):
        return 0
    try:
        import musica_ficha
        c = musica_ficha.combinan(previa, r)
        return 0 if c is None or c else 1
    except Exception:
        return 0


# (mejora 2494) qué canciones lleva ya cada video del evento, para repartirlas: datos/analisis/musica_usos.json =
# {"evento": nombre, "videos": {"3min": ["4 EMOTIVO/02 ROMANTICA A.mp3", ...]}}. El «video» es su duración (1min, 3min,
# 15min, 30min; «V» si es vertical): la línea de la plantilla (tramos_ritmo) y la del evento (aplicar) se llaman
# distinto, pero duran lo mismo. Otro evento = cuenta nueva.
USOS = "musica_usos.json"
_VISTO = {}                      # lo que vio tramos_ritmo: aplicar reparte con LO MISMO (los cortes van a esa música)


def _cancion(ruta):
    return os.path.basename(os.path.dirname(ruta)) + "/" + os.path.basename(ruta)


def _evento():
    try:
        with open(rutas.ESTADO, encoding="utf-8") as f:
            e = json.load(f)
        return str(e.get("evento") or e.get("huella") or "")
    except Exception:
        return ""


def _video(tl, fps, fin_f=None):
    """«1min» / «3min» / «15min» / «30min» (+ «V» en vertical) de esa línea."""
    try:
        seg = (fin_f or (tl.GetEndFrame() - tl.GetStartFrame())) / float(fps)
    except Exception:
        return ""
    v = "1min" if seg < 100 else "3min" if seg < 600 else "15min" if seg < 1320 else "30min"
    try:
        if int(tl.GetSetting("timelineResolutionHeight")) > int(tl.GetSetting("timelineResolutionWidth")):
            v += "V"
    except Exception:
        pass
    return v


def _leer_usos():
    try:
        with open(os.path.join(rutas.ANALISIS, USOS), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d.get("videos"), dict) and d.get("evento") == _evento() else {"videos": {}}
    except Exception:
        return {"videos": {}}


def usos_evento(video=""):
    """{canción («carpeta/nombre»): en cuántos OTROS videos de este evento suena ya}; {} con la mejora apagada."""
    if not _mejora(2494):
        return {}
    out = {}
    for v, lista in _leer_usos()["videos"].items():
        if v != video:
            for c in set(lista or []):
                out[c] = out.get(c, 0) + 1
    return out


def _anotar_usos(video, rutas_m):
    if not video or not _mejora(2494):
        return
    try:
        d = _leer_usos()
        d["evento"] = _evento()
        d["videos"][video] = sorted({_cancion(r) for r in rutas_m})
        os.makedirs(rutas.ANALISIS, exist_ok=True)
        with open(os.path.join(rutas.ANALISIS, USOS), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except Exception:
        pass


def catalogo(tipo=None):
    """{papel: [rutas]} de las pistas del estilo elegido (por una palabra del nombre del archivo), con lo que la
    persona agrego o quito en el popup de canciones (pistas)."""
    if os.environ.get("TRAILER_MUSICA", "").lower() == "plantilla":
        return {}
    estilo = estilo_elegido(tipo)
    cat = {}
    if not estilo:
        # (30-nov, la persona: «déjalas por defecto para las intros; arma intros chileras con esas canciones los primeros
        # segundos y ya arrancas con el video») con la musica de la plantilla, la INTRO igual es la que la persona agrego
        # al estilo del tipo de evento (DATOS/musica/<estilo>/01 INTRO - ...); el resto queda como en la plantilla
        if tipo is None:
            try:
                import motor
                tipo = motor.leer_estado().get("tipo_evento", "xv")
            except Exception:
                tipo = "xv"
        q = POR_TIPO.get(str(tipo or "xv").lower(), "EMOTIVO")
        del_tipo = next((n for n in estilos() if q in n.upper()), "")
        intros = [p["ruta"] for p in (pistas(del_tipo) if del_tipo else [])
                  if p["propia"] and p["papel"] == "apertura"]
        return {"apertura": intros} if intros else cat
    for p in pistas(estilo):
        if not p["quitada"]:
            cat.setdefault(p["papel"], []).append(p["ruta"])
    return cat


# ---------------------------------------------------------------- (1.8.9) las canciones de cada estilo, a gusto
# La persona (22-nov): «si escojo el estilo de música me sale el pop up, pero si agrego otra canción o cambio alguna,
# que se pueda; ya te di las carpetas de música pero no lo veo ahí aún». En el popup de un estilo se oye, se cambia,
# se quita y se agrega (de «Tu música» = sus carpetas dentro del programa, o de cualquier archivo). Lo agregado se
# COPIA a DATOS/musica/<estilo>/ con su papel en el nombre (sobrevive a las actualizaciones); lo quitado del programa
# queda en el estado («musica_quitadas»); nada del programa ni de la persona se borra.
PAPELES = (("apertura", "INTRO"), ("epica", "EPICA"), ("romantica", "ROMANTICA"), ("fiesta", "FIESTA"))
PREFIJO = {"apertura": "01 INTRO", "romantica": "02 ROMANTICA", "fiesta": "03 FIESTA", "epica": "04 EPICA"}
BIBLIOTECA = os.path.join(CARPETA, "TU MUSICA")


def propias():
    return os.path.join(rutas.DATOS, "musica")


def papel_archivo(nombre):
    n = (nombre or "").upper()
    return next((papel for papel, palabra in PAPELES if palabra in n), None)


def _quitadas(estilo):
    try:
        import motor
        return set((motor.leer_estado().get("musica_quitadas") or {}).get(estilo) or [])
    except Exception:
        return set()


def pistas(estilo):
    """[{ruta, nombre, papel, propia, quitada}] del estilo: las del programa (las que la persona quito, marcadas) y las
    que agrego. Un papel nunca se queda sin canciones: si se quitaron todas las de uno, vuelven (el armado las pide)."""
    fuera = _quitadas(estilo)
    out = []
    for d, propia in ((os.path.join(CARPETA, estilo), False), (os.path.join(propias(), estilo), True)):
        try:
            archivos = sorted(os.listdir(d))
        except OSError:
            continue
        for f in archivos:
            if f.startswith(".") or os.path.splitext(f)[1].lower() not in EXT:
                continue
            papel = papel_archivo(f)
            if papel:
                out.append({"ruta": os.path.join(d, f), "nombre": f, "papel": papel, "propia": propia,
                            "quitada": not propia and f in fuera})
    activos = {p["papel"] for p in out if not p["quitada"]}
    for p in out:
        if p["quitada"] and p["papel"] not in activos:
            p["quitada"] = False
            p["volvio"] = True
    return out


def biblioteca():
    """[(grupo, [rutas])] de «Tu música» (recursos/musica/TU MUSICA/<grupo>/)."""
    out = []
    try:
        grupos = sorted(os.listdir(BIBLIOTECA))
    except OSError:
        return out
    for g in grupos:
        d = os.path.join(BIBLIOTECA, g)
        if os.path.isdir(d):
            fs = sorted(f for f in os.listdir(d) if not f.startswith(".") and os.path.splitext(f)[1].lower() in EXT)
            if fs:
                out.append((g, [os.path.join(d, f) for f in fs]))
    return out


INTRO_MAX_S = 45.0               # (21-dic) una canción así de corta, sin papel en el nombre, va de INTRO


def papel_sugerido(ruta, medir=False):
    """El papel mas probable de una cancion nueva, por su nombre y su carpeta (la persona lo cambia si no). medir
    (21-dic): mide su largo si aún no está en musica_ficha (ffmpeg: NUNCA desde el hilo de la ventana, que lo llama
    sin medir y usa solo lo ya medido)."""
    import re
    n = (ruta or "").upper().replace("\\", "/")
    if papel_archivo(os.path.basename(n)):
        return papel_archivo(os.path.basename(n))
    if re.search(r"\b(FORZA|TIME|EPIC|EPICA|CAROL OF THE BELLS|POTTER)\b", n):
        return "epica"
    if "/FIESTA/" in n or any(p in n for p in ("DANCE", "MACARENA", "CALMA", "PALETA", "AFTERMOVIE")):
        return "fiesta"
    # (21-dic, la persona: «mejora la música cristiana») las palabras de las canciones cristianas: la adoración que sube
    # es la épica, la alabanza alegre la fiesta, el himno y el piano lo suave (preparativos y ceremonia)
    if re.search(r"ADORACI|WORSHIP|MAJEST|PODEROS|GLORIA|\bSANTO\b|ESP[IÍ]RITU|AVIVAMIENTO", n):
        return "epica"
    if re.search(r"HIMNO|HYMN|ORACI[OÓ]N|\bPAZ\b|PIANO|INSTRUMENTAL|VALS|BENDICI", n):
        return "romantica"
    if re.search(r"ALABANZA|PRAISE|CELEBRA|J[UÚ]BILO|GOZO|DANZA|ALEGR|FIESTA|CUMBIA", n):
        return "fiesta"
    # sin nada en el nombre: una canción de 45 s o menos es una INTRO (MEDIDO: las del programa duran 20-35 s y las
    # demás 60 s o más); la energía y el tempo NO separan una romántica de una de fiesta (medido con las 40: se solapan)
    try:
        import musica_ficha
        if 3.0 < float(musica_ficha.ficha(ruta, medir_si_falta=medir).get("dur") or 0) <= INTRO_MAX_S:
            return "apertura"
    except Exception:
        pass
    return "romantica"


def agregar(estilo, origen, papel):
    """Copia `origen` a DATOS/musica/<estilo>/ con el papel en el nombre («02 ROMANTICA - Titulo.mp3»). La ruta nueva."""
    import re
    import shutil
    d = os.path.join(propias(), estilo)
    os.makedirs(d, exist_ok=True)
    base, ext = os.path.splitext(os.path.basename(origen))
    titulo = re.sub(r'[<>:"/\\|?*]+', " ", re.sub(r"^\d+\s+(INTRO|ROMANTICA|FIESTA|EPICA)\S*\s*(-\s*)?", "", base,
                                                     flags=re.I)).strip() or "cancion"
    destino = os.path.join(d, "%s - %s%s" % (PREFIJO[papel], titulo, ext.lower()))
    n = 2
    while os.path.exists(destino):
        destino = os.path.join(d, "%s - %s (%d)%s" % (PREFIJO[papel], titulo, n, ext.lower()))
        n += 1
    shutil.copy2(origen, destino)
    return destino


def quitar(estilo, pista):
    """La saca del estilo: una del programa queda en el estado; una agregada se aparta a DATOS/musica/_quitadas/."""
    if pista.get("propia"):
        import shutil
        d = os.path.join(propias(), "_quitadas", estilo)
        os.makedirs(d, exist_ok=True)
        base, ext = os.path.splitext(pista["nombre"])
        destino, n = os.path.join(d, pista["nombre"]), 2
        while os.path.exists(destino):          # otra con el mismo nombre ya apartada antes: no se pisa
            destino = os.path.join(d, "%s (%d)%s" % (base, n, ext))
            n += 1
        shutil.move(pista["ruta"], destino)
        return
    _marcar_quitada(estilo, pista["nombre"], True)


def devolver(estilo, nombre):
    """Vuelve a poner una del programa que se habia quitado."""
    _marcar_quitada(estilo, nombre, False)


def _marcar_quitada(estilo, nombre, si):
    import motor
    est = motor.leer_estado()
    q = dict(est.get("musica_quitadas") or {})
    lista = [x for x in (q.get(estilo) or []) if x != nombre] + ([nombre] if si else [])
    q[estilo] = lista
    est["musica_quitadas"] = q
    motor.guardar_estado(est)


def papel_de(nombre_clip, nombre_pista):
    n = (nombre_clip or "").upper()
    if "INTRO" in (nombre_pista or "").upper():
        return "apertura"
    for papel, palabras in PALABRAS:
        if any(p in n for p in palabras):
            return papel
    return "romantica"


FINAL_FUNDIDO_S = 2.0            # (1.8.7) fundido de la ultima cancion al terminar el video
FINAL_FUNDIDO_LARGO_S = 4.0      # (3-dic) en 15/30: igual que build_trailers.FINAL_NEGRO_LARGO_S
FINAL_FUNDIDO_CORTO_S = 3.0      # (3-dic) en el de 3 min: igual que build_trailers.FINAL_NEGRO_CORTO_S


def _llenar(papel, lista, dur, fps, turno, final=False, previa=None, usos=None):
    """Los trozos [{ini (cuadros desde el inicio del tramo), dur, ruta, desde_s, natural}] que llenan un tramo de `dur`
    cuadros con las pistas de ese papel.
    (21-dic) Entre candidatas IGUAL de usadas en este video desempatan, por este orden: la que combina de tono con la
    que suena antes (`previa`: la última canción del tramo de antes; mejora 2490) y la que menos suena en los otros
    videos del evento (`usos`, mejora 2494). MEDIDO en una línea de mentira (scratch ag7/p_musica.py: 3, 15 y 1 min
    seguidos): con Emotivo, los cruces que chocan de tono bajan de 1 a 0 en el de 3 min y de 3 a 1 en el de 15 (el que
    queda no tiene otra candidata) y las canciones repetidas entre el de 3 y el de 15, de 2 a 1; con Juvenil (7
    canciones), de 2 choques a 1 y las mismas repetidas. Sin `usos` ni `previa`, o con las mejoras apagadas, elige lo
    de siempre."""
    usos = usos or {}

    def extra(r, antes):                         # (choque de tono, otros videos del evento): (0, 0) = como antes
        return _choque(antes, r), usos.get(_cancion(r), 0)
    falta_s = dur / float(fps)
    util = {}
    for r in lista:
        ent, fin, imp, ent_f, fin_f = medidas(r)
        if papel == "apertura":                  # la intro suena entera, con su cola
            desde = max(ent, imp - FOTOS_S) if imp > FOTOS_S else ent
        else:                                    # las demas se encadenan por lo fuerte: sin colas ni subidas en silencio
            desde, fin = ent_f, (fin_f or fin)
        util[r] = (desde, max(0.0, fin - desde))
    if papel == "apertura":                                 # una sola; si termina un poco antes, suena hasta su final
        r = max(lista, key=lambda r: util[r][1])
        if util[r][1] < falta_s - 4.0:
            return []
        return [{"ini": 0, "dur": min(dur, int(util[r][1] * fps)), "ruta": r, "desde_s": util[r][0],
                 "natural": util[r][1] < falta_s}]
    buenas = [r for r in lista if util[r][1] >= COLA_MIN_S * 2]
    if not buenas:
        return []
    out, pos = [], 0
    while pos < dur:
        falta_s = (dur - pos) / float(fps)
        cubren = [r for r in buenas if util[r][1] >= falta_s + 0.3]
        # la menos usada hasta ahora (turno = usos por pista): si alguna cubre lo que falta, la mas corta de esas;
        # si no, la mas larga, que suena hasta su final natural y deja entrar a la siguiente
        antes = out[-1]["ruta"] if out else previa
        if cubren:
            r = min(cubren, key=lambda r: (turno.get(r, 0),) + extra(r, antes) + (util[r][1],))
        else:
            r = min(buenas, key=lambda r: (turno.get(r, 0) + (1 if out and out[-1]["ruta"] == r else 0),)
                    + extra(r, antes) + (-util[r][1],))
        turno[r] = turno.get(r, 0) + 1
        trozo = min(int(util[r][1] * fps), dur - pos)
        resto = dur - pos - trozo
        natural = trozo < dur - pos
        if 0 < resto < int(COLA_MIN_S * fps):               # la que sigue sonaria muy poco: esta se corta antes
            trozo -= int(COLA_MIN_S * fps) - resto
            natural = False
        out.append({"ini": pos, "dur": trozo, "ruta": r, "desde_s": util[r][0], "natural": natural})
        pos += trozo
    if final and out:
        # (1.8.7, la persona: «mejora el final») MEDIDO en el de 15 min: la musica seguia a -13 LUFS hasta el ultimo
        # cuadro y se cortaba con el video. La ultima cancion entra mas adelante en su archivo para que su FINAL
        # natural (el ultimo acorde y su cola) caiga justo cuando termina el video.
        z = out[-1]
        fin_natural = medidas(z["ruta"])[1]
        desde = fin_natural - z["dur"] / float(fps)
        if desde > z["desde_s"]:
            z["desde_s"] = round(desde, 3)
        z["final"] = True
    return out


UNA_CANCION_HASTA_S = 90.0       # (2-dic) hasta este largo de video, una sola canción después de la intro
CARPETA_1MIN = "musica_1min"     # (2-dic) DATOS/musica_1min: la canción que la persona hizo para los videos de 1 min


CRUCE_SUAVE_S = 6.0           # (3-dic) dos canciones seguidas (romántica, épica) se cruzan esto, en otra pista libre
CRUCE_FIESTA_S = 2.5          # en la fiesta, más corto (al golpe)
CRUCE_NATURAL_S = 4.0         # si la de antes termina sola, la nueva entra sobre su cola esto


def _suena(tl, a, b):
    """¿Suena alguna canción (pistas de MUSICA, no la intro ni la bajada) entre los cuadros a y b?"""
    if b <= a:
        return False
    for t in range(1, tl.GetTrackCount("audio") + 1):
        n = (tl.GetTrackName("audio", t) or "").upper()
        if not n.startswith("MUSICA") or "BAJA" in n or "INTRO" in n:
            continue
        if any(x.GetStart() < b and x.GetEnd() > a for x in tl.GetItemListInTrack("audio", t) or []):
            return True
    return False


def _pistas_libres(tl, a, b):
    """Las pistas de MUSICA (no la intro ni la bajada) sin nada que suene entre los cuadros a y b."""
    out = []
    for t in range(1, tl.GetTrackCount("audio") + 1):
        n = (tl.GetTrackName("audio", t) or "").upper()
        if not n.startswith("MUSICA") or "BAJA" in n or "INTRO" in n:
            continue
        if all(x.GetEnd() <= a or x.GetStart() >= b for x in tl.GetItemListInTrack("audio", t) or []):
            out.append(t)
    return out


CARPETA_FIESTA = "musica_fiesta"
CRUCE_S = 4.0                 # (3-dic) la última de piano y la fiesta se cruzan esto (en otra pista): no se nota el cambio


def mezcla_fiesta():
    """(3-dic, la persona: «de 20 minutos al 30 este mix; del 20 para abajo música de boda, piano; haz bien el corte de
    canciones, que no se note») El mix de fiesta de la persona para el final de 15/30 (el más nuevo de
    DATOS/musica_fiesta), o None. Tiene dueño: vive en sus datos, nunca en el repositorio ni en el instalador.
    (mejora 2393) Con «Música cristiana», ninguno: la fiesta suena con las canciones de FIESTA de ese estilo."""
    if cristiana():
        return None
    d = os.path.join(rutas.DATOS, CARPETA_FIESTA)
    try:
        fs = [os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(EXT)]
    except OSError:
        return None
    return max(fs, key=os.path.getmtime) if fs else None


def cancion_1min():
    """(2-dic, la persona: «hice una yo, escúchala y aplícala para el video de un minuto») La canción de los videos de
    1 min (la más nueva de DATOS/musica_1min), o None. Es de la persona: vive en sus datos, nunca en el repositorio.
    (mejora 2393) Con «Música cristiana», ninguna: el de 1 min suena con el estilo cristiano."""
    if cristiana():
        return None
    d = os.path.join(rutas.DATOS, CARPETA_1MIN)
    try:
        fs = [os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(EXT)]
    except OSError:
        return None
    return max(fs, key=os.path.getmtime) if fs else None


ECO_DESDE_S = 58.0               # (2-dic, la persona: «fundido en la música con eco… del 58 a 60»)


def _con_eco(ruta, largo_s, desde_s=ECO_DESDE_S):
    """(2-dic) La canción de la persona cortada a `largo_s` (lo que dura el video) que desde `desde_s` entra en un eco
    que se apaga al final (para el fundido a negro). Se hace una vez (DATOS/musica_1min/_final) y se rehace si cambia la
    canción o el largo. Si ffmpeg falla, la canción tal cual."""
    if largo_s - desde_s < 0.5:
        desde_s = max(0.0, largo_s - 2.0)
    d = os.path.join(os.path.dirname(ruta), "_final")
    salida = os.path.join(d, "%s - eco %.1f-%.1f.wav" % (os.path.splitext(os.path.basename(ruta))[0], desde_s, largo_s))
    try:
        if os.path.exists(salida) and os.path.getmtime(salida) >= os.path.getmtime(ruta):
            return salida
        os.makedirs(d, exist_ok=True)
        cola = largo_s - desde_s
        filtro = ("[0:a]atrim=0:%.3f,asetpts=PTS-STARTPTS[a];"
                  "[0:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS,aecho=0.8:0.85:260|520|780:0.55|0.4|0.28,"
                  "afade=t=out:st=0:d=%.3f:curve=exp[b];[a][b]concat=n=2:v=0:a=1[o]" % (desde_s, desde_s, largo_s, cola))
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", ruta, "-filter_complex", filtro, "-map", "[o]",
                            "-ar", "48000", salida], capture_output=True, creationflags=rutas.SIN_VENTANA, timeout=120)
        if r.returncode == 0 and os.path.exists(salida):
            return salida
    except Exception:
        pass
    return ruta


def _plan_1min(todos, tl, fps):
    """(2-dic) Un video de 1 min con la canción de la persona: suena ELLA SOLA de principio a fin (también donde iba la
    intro de la plantilla), desde su segundo 0, y acaba en su final natural o con el fundido final. [] si no aplica."""
    ruta = cancion_1min()
    if not ruta or not todos:
        return []
    try:
        st = tl.GetStartFrame()
        largo_s = (tl.GetEndFrame() - st) / float(fps)
    except Exception:
        return []
    if largo_s > UNA_CANCION_HASTA_S:
        return []
    ini = min(g["ini"] for g in todos)
    fin = max(g["fin"] for g in todos)
    util = medidas(ruta)[1] or 0.0
    dur = min(fin - ini, int(util * fps)) if util > 0 else fin - ini
    # (2-dic) termina con eco desde el 58 (junto con el fundido a negro de la imagen: build_trailers.final_a_negro)
    ruta = _con_eco(ruta, dur / float(fps))
    primero = min(todos, key=lambda g: (g["ini"], "INTRO" not in g["nombre_pista"]))
    return [{"pista": primero["pista"], "ini": ini - st, "dur": fin - ini, "papel": "1min", "intro": False,
             "nombre": primero["nombre"],
             "trozos": [{"ini": 0, "dur": dur, "ruta": ruta, "desde_s": 0.0, "natural": dur < fin - ini,
                         "final": True}],
             "borrar": [(g["pista"], g["nombre"], g["ini"], g["fin"]) for g in todos]}]
DOS_CANCIONES_HASTA_S = 240.0    # y hasta este, como mucho dos


def _unir_cortos(todos, tl, fps):
    """(2-dic, la persona: «en el video de 1 y 3 minutos mejora la música» —en los horizontales—; VISTO: el de 1 min
    cambiaba 3 canciones en 60 s y el de 3 min 4: una por cada trozo de canción de la plantilla) En los cortos los
    trozos de canción (sin la intro) se unen: 1 tramo en el de 1 min, 2 en el de 3 (la frontera donde la plantilla
    cambia de papel —romántica -> fiesta— o la más cercana a la mitad). El tramo unido borra lo de todas sus pistas."""
    try:
        largo_s = (tl.GetEndFrame() - tl.GetStartFrame()) / float(fps)
    except Exception:
        return todos
    # (2-dic, la persona sobre el de 1 min con una sola canción: «es muy simple»; ahora suena SU canción, _plan_1min)
    # sin ella, el de 1 min queda con las canciones de la plantilla, sin unir
    maximo = 0 if largo_s <= UNA_CANCION_HASTA_S else 2 if largo_s <= DOS_CANCIONES_HASTA_S else 0
    cuerpo = sorted((g for g in todos if "INTRO" not in g["nombre_pista"]), key=lambda g: g["ini"])
    if not maximo or len(cuerpo) <= maximo:
        return todos
    grupos = [[g] for g in cuerpo]
    while len(grupos) > maximo:
        # se une la frontera menos importante: primero donde no cambia el papel, luego la más lejos de la mitad
        mitad = (cuerpo[0]["ini"] + cuerpo[-1]["fin"]) / 2.0
        mejor, k_mejor = None, 0
        for k in range(len(grupos) - 1):
            a, b = grupos[k][-1], grupos[k + 1][0]
            cambia = papel_de(a["nombre"], a["nombre_pista"]) != papel_de(b["nombre"], b["nombre_pista"])
            nota = (1 if cambia else 0, -abs(b["ini"] - mitad))
            if mejor is None or nota < mejor:
                mejor, k_mejor = nota, k
        grupos[k_mejor:k_mejor + 2] = [grupos[k_mejor] + grupos[k_mejor + 1]]
    unidos = []
    for gs in grupos:
        largo = max(gs, key=lambda g: g["fin"] - g["ini"])     # el papel del trozo más largo manda
        unidos.append({"nombre": largo["nombre"], "ini": gs[0]["ini"], "fin": gs[-1]["fin"], "pista": gs[0]["pista"],
                       "nombre_pista": gs[0]["nombre_pista"],
                       "borrar": [(g["pista"], g["nombre"], g["ini"], g["fin"]) for g in gs]})
    return [g for g in todos if "INTRO" in g["nombre_pista"]] + unidos


def plan(tl, fps, tipo=None, fin_f=None, seccion=None, usos=None):
    """Que cancion de la linea se cambia por cuales: [{pista, ini (cuadros desde el inicio), dur, papel, intro, nombre,
    trozos}]. Los trozos seguidos de una misma cancion (la intro viene partida) cuentan como un solo tramo.
    (3-dic) fin_f: el video largo se ACORTÓ a fin_f cuadros (build_trailers.acortar_largo): lo que empieza después no
    va y la canción que cruza ese punto se llena solo hasta ahí (es la última: se apaga suave).
    (3-dic, la persona: «una música suavecita, elegante, y a partir del minuto 20 el pachangón») seccion = (cuadro,
    papel): desde ese cuadro la música es de ese papel (fiesta, o épica en un final tierno) y antes nunca es de fiesta
    (romántica); la canción que cruza ese punto se parte ahí.
    (21-dic, mejora 2494) usos: {canción: en cuántos otros videos del evento suena} (usos_evento); None = lo lee aquí."""
    if usos is None:
        usos = usos_evento(_video(tl, fps, fin_f))
    cat = catalogo(tipo)
    if not cat and not cancion_1min():            # (2-dic) la canción del de 1 min va con cualquier estilo
        return []
    st, todos, turno = tl.GetStartFrame(), [], {}
    for t in range(1, tl.GetTrackCount("audio") + 1):
        pista = (tl.GetTrackName("audio", t) or "").upper()
        if not pista.startswith("MUSICA") or "BAJA" in pista:
            continue
        grupos = []                                        # trozos pegados del mismo archivo -> un tramo
        for it in sorted(tl.GetItemListInTrack("audio", t) or [], key=lambda x: x.GetStart()):
            nombre = it.GetName() or ""
            if grupos and grupos[-1]["nombre"] == nombre and it.GetStart() - grupos[-1]["fin"] <= 1:
                grupos[-1]["fin"] = it.GetEnd()
            else:
                grupos.append({"nombre": nombre, "ini": it.GetStart(), "fin": it.GetEnd()})
        if fin_f:
            grupos = [dict(g, fin=min(g["fin"], st + fin_f), cortada=g["fin"] > st + fin_f)
                      for g in grupos if g["ini"] < st + fin_f - MIN_S * fps]
        todos += [dict(g, pista=t, nombre_pista=pista) for g in grupos if g["fin"] - g["ini"] >= MIN_S * fps]
    solo = _plan_1min(todos, tl, fps)            # (2-dic) el de 1 min con la canción de la persona
    if solo:
        return solo
    todos = _unir_cortos(todos, tl, fps)
    if seccion:
        todos = _partir_en(todos, st + int(seccion[0]), seccion[1], fps)
        if len(seccion) > 2 and seccion[2]:      # (mejora 2021) la boda cierra con una romántica de su estilo
            todos = _cierre_suave(todos, st + int(seccion[2]), fps)
    out = []
    ultimo_fin = max([g["fin"] for g in todos if "INTRO" not in g["nombre_pista"]] or [0])
    for g in sorted(todos, key=lambda g: g["ini"]):        # en el orden en que suenan: no repite la misma seguida
        ini, dur = g["ini"], g["fin"] - g["ini"]
        papel = g.get("papel") or papel_de(g["nombre"], g["nombre_pista"])
        intro = "INTRO" in g["nombre_pista"]
        # (1.8.7, MEDIDO: «1 hueco de silencio (0:19, 1.2 s)» en todos los de 15 min con Emotivo) la intro suena hasta su
        # final natural (la de Emotivo dura 20 s); si acaba antes que su tramo, la cancion que sigue entra en ese
        # momento en vez de en el de la plantilla (antes quedaba 1,3 s en silencio despues del titulo)
        ant = out[-1] if out else None
        if ant and ant["intro"] and not intro and ant.get("hueco", 0) >= int(0.3 * fps):
            fin_ant = st + ant["ini"] + ant["dur"]
            desde = fin_ant - ant["hueco"]
            if abs(ini - fin_ant) <= int(0.5 * fps) and all(
                    x.GetEnd() <= desde or x.GetStart() >= ini for x in tl.GetItemListInTrack("audio", g["pista"]) or []):
                ini, dur = desde, dur + (ini - desde)
        final = not intro and g["fin"] >= ultimo_fin
        lista = cat.get(papel) or []
        if g.get("piano"):                       # (3-dic) antes de la fiesta: música de boda de piano
            lista = [r for r in lista if "PIANO" in os.path.basename(r).upper()] or lista
        if g.get("mezcla"):                      # (3-dic) el mix de la persona, de corrido, hasta el final
            ent = medidas(g["mezcla"])[0]
            trozos = [{"ini": 0, "dur": dur, "ruta": g["mezcla"], "desde_s": ent, "natural": False,
                       "final": not g.get("antes_del_cierre")}]
        else:
            previa = out[-1]["trozos"][-1]["ruta"] if out and out[-1].get("trozos") else None
            trozos = _llenar(papel, lista, dur, fps, turno, final, previa=previa, usos=usos) if lista else []
        if trozos:
            p = {"pista": g["pista"], "ini": ini - st, "dur": dur, "papel": papel, "intro": intro, "nombre": g["nombre"],
                 "trozos": trozos, "borrar": g.get("borrar"), "cortada": g.get("cortada"), "nueva": g.get("nueva"),
                 "entra_f": g.get("entra_f"), "sale_f": g.get("sale_f")}
            if intro:
                p["hueco"] = max(0, dur - (trozos[-1]["ini"] + trozos[-1]["dur"]))
            out.append(p)
    return out


def _partir_en(todos, corte, papel, fps):
    """(3-dic) Los tramos de música partidos en `corte` (cuadro de la línea): antes, música de boda de PIANO (romántica,
    solo las de piano si las hay); desde ahí, `papel`. La canción que cruza el corte: su primera parte borra la de la
    plantilla entera («borrar») y se apaga en CRUCE_S. Con el mix de la persona (fiesta): TODO lo de después es un solo
    tramo con el mix, en otra pista de música libre, que entra CRUCE_S antes del corte (se cruzan)."""
    mezcla = mezcla_fiesta() if papel == "fiesta" else None
    cruce = int(CRUCE_S * fps)
    out, tarde, borrar_tarde, pista_corte = [], [], [], None
    for g in todos:
        if "INTRO" in g["nombre_pista"]:
            out.append(g)
            continue
        if g["fin"] <= corte + MIN_S * fps:
            out.append(dict(g, papel="romantica", piano=True))
        elif g["ini"] >= corte - MIN_S * fps:
            if mezcla:
                tarde.append(g)
                borrar_tarde += g.get("borrar") or [(g["pista"], g["nombre"], g["ini"], g["fin"])]
            else:
                out.append(dict(g, papel=papel))
        else:
            borrar = g.get("borrar") or [(g["pista"], g["nombre"], g["ini"], g["fin"])]
            out.append(dict(g, fin=corte, papel="romantica", piano=True, borrar=borrar, sale_f=cruce))
            pista_corte = g["pista"]
            if mezcla:
                tarde.append(dict(g, ini=corte))
            else:
                out.append(dict(g, ini=corte, papel=papel, borrar=None, nueva=True, entra_f=cruce))
    if mezcla and tarde:
        fin = max(g["fin"] for g in tarde)
        # una pista de música que antes del cruce ya no suena (para que las dos se crucen)
        libres = []
        for p in sorted({g["pista"] for g in todos if "INTRO" not in g["nombre_pista"]}):
            ultimo = max([g["fin"] for g in todos if g["pista"] == p and g["ini"] < corte - cruce] or [0])
            if p != pista_corte and ultimo <= corte - cruce:
                libres.append(p)
        pista = libres[0] if libres else (pista_corte or tarde[0]["pista"])
        ini = corte - cruce if libres else corte
        base = next(g for g in tarde)
        out.append({"pista": pista, "nombre_pista": base["nombre_pista"], "nombre": os.path.basename(mezcla),
                    "ini": ini, "fin": fin, "papel": "fiesta", "mezcla": mezcla, "nueva": True,
                    "borrar": borrar_tarde or None, "entra_f": cruce if libres else int(fps)})
    return out


def _cierre_suave(todos, c, fps):
    """(mejora 2021, 16-dic; una pareja: «la selección musical al final del video no tiene ninguna relación con el estilo
    de nuestra boda y da la impresión de haber sido editado a la carrera») En la boda, el video largo NO acaba con el mix
    de la fiesta: desde `c` (cuadro de la línea, en un corte: build_trailers.fiesta_final lo deja en ver["cierre_f"])
    suena una romántica del estilo (de piano si la hay), que entra cruzándose CRUCE_S con lo que sonaba (en otra pista
    libre) y acaba en su final NATURAL con el fundido a negro (plan: es la última, _llenar final=True). Lo que sonaba
    se apaga en el cruce; la música de plantilla de después se borra."""
    cruce = int(CRUCE_S * fps)
    fin = max([g["fin"] for g in todos if "INTRO" not in g["nombre_pista"]] or [0])
    if not c or fin - c < 2 * MIN_S * fps:
        return todos
    out, borrar, base, desde = [], [], None, c
    for g in todos:
        if "INTRO" in g["nombre_pista"] or g["fin"] <= c + MIN_S * fps:
            out.append(g)
            continue
        base = base or g
        if g["ini"] >= c - MIN_S * fps:               # todo después del cierre se quita (lo de plantilla, se borra)
            desde = min(desde, g["ini"])              # la que empezaba un poco antes: el cierre entra ahí (sin hueco)
            if not (g.get("mezcla") or g.get("nueva")):
                borrar += g.get("borrar") or [(g["pista"], g["nombre"], g["ini"], g["fin"])]
            elif g.get("borrar"):
                borrar += g["borrar"]
            continue
        # cruza el cierre: suena hasta c + el cruce y se apaga en él (la de plantilla se borra entera: «cortada»)
        out.append(dict(g, fin=c + cruce, cortada=True, sale_f=cruce, antes_del_cierre=True))
    if base is None:
        return todos
    out.append({"pista": base["pista"], "nombre_pista": base["nombre_pista"], "nombre": "", "ini": desde, "fin": fin,
                "papel": "romantica", "piano": True, "nueva": True, "entra_f": cruce, "borrar": borrar or None,
                "cierre": True})
    return out


# ---------------------------------------------------------------- (mejora 2001) la película: una canción por capítulo
# (15-dic, la persona: «un video espectacular, bien editado, con audio, su música y efectos») cada capítulo de la
# película (build_trailers.musica_capitulos) entra con SU canción original del estilo (la de su papel que menos ha
# sonado); si el capítulo dura más que ella, sigue otra (primero del mismo papel, luego de uno vecino), nunca la misma
# seguida; todas se cruzan como siempre (aplicar: CRUCE_SUAVE_S / CRUCE_FIESTA_S en otra pista libre) y la última acaba
# en su final natural con el video. La música de la plantilla (salvo la de la intro) se quita entera.
VECINOS = {"epica": ("romantica", "fiesta"), "romantica": ("epica",), "fiesta": ("epica",), "apertura": ("epica",)}
COLA_CAPITULO_S = 30.0           # la última de un capítulo suena al menos esto (no 8 s de otra canción antes del cambio)


def _util(r):
    """(desde, segundos que se pueden usar) de una pista: de su primer golpe fuerte a su final (como _llenar)."""
    ent, fin, _imp, ent_f, fin_f = medidas(r)
    desde = ent_f
    return desde, max(0.0, (fin_f or fin) - desde)


def _llenar_capitulo(papel, cat, dur, fps, turno, final=False, previa=None):
    """Los trozos de un capítulo de `dur` cuadros: primero la canción del capítulo y, si no alcanza, las que siguen.
    (21-dic, mejora 2490) previa: la canción con que acabó el capítulo de antes; entre candidatas igual de usadas y del
    mismo papel, primero la que combina de tono con la que suena antes."""
    propias = list(cat.get(papel) or [])
    otras = [r for v in VECINOS.get(papel, ()) for r in cat.get(v) or [] if r not in propias]
    todas = [r for r in propias + otras if _util(r)[1] >= COLA_MIN_S * 2]
    if not todas:
        return []
    out, pos = [], 0
    while pos < dur:
        falta_s = (dur - pos) / float(fps)
        prev = out[-1]["ruta"] if out else None
        cand = [r for r in todas if r != prev] or todas

        ya = {z["ruta"] for z in out}

        def orden(r):                            # nunca dos veces en el capítulo; luego la que menos sonó en la película
            u = _util(r)[1]                      # y, entre iguales, la de su papel
            cubre = u >= falta_s + 0.3
            return (r in ya, turno.get(r, 0), 0 if r in propias else 1, _choque(prev or previa, r),
                    0 if cubre else 1, u if cubre else -u, r)
        r = min(cand, key=orden)
        turno[r] = turno.get(r, 0) + 1
        desde, util_s = _util(r)
        trozo = min(int(util_s * fps), dur - pos)
        resto = dur - pos - trozo
        natural = trozo < dur - pos
        cola = int(min(COLA_CAPITULO_S, max(COLA_MIN_S, 0.25 * trozo / float(fps))) * fps)
        if 0 < resto < cola:                     # la que sigue sonaría muy poco: esta se corta antes
            trozo -= cola - resto
            natural = False
        out.append({"ini": pos, "dur": trozo, "ruta": r, "desde_s": desde, "natural": natural})
        pos += trozo
    if final and out:                            # la última acaba en su final natural con el video (como _llenar)
        z = out[-1]
        d2 = medidas(z["ruta"])[1] - z["dur"] / float(fps)
        if d2 > z["desde_s"]:
            z["desde_s"] = round(d2, 3)
        z["final"] = True
    return out


def _capitulos(capitulos, fps, tipo=None):
    """[{ini, dur, papel, capitulo, trozos}] de la película (capitulos: [(inicio_f, fin_f, papel, nombre)]); [] sin
    música propia (queda la de la plantilla)."""
    cat = catalogo(tipo)
    if not any(cat.get(p) for p in ("romantica", "epica", "fiesta")):
        return []
    turno, out = {}, []
    for k, (a, b, papel, nombre) in enumerate(capitulos or []):
        trozos = _llenar_capitulo(papel, cat, int(b) - int(a), fps, turno, final=k == len(capitulos) - 1,
                                  previa=out[-1]["trozos"][-1]["ruta"] if out else None)
        if trozos:
            out.append({"ini": int(a), "dur": int(b) - int(a), "papel": papel, "capitulo": nombre, "trozos": trozos})
    return out


def tramos_capitulos(capitulos, fps, tipo=None):
    """Los tramos de música de la película para medir su ritmo: [(ruta, desde_s, inicio_s, dur_s)]."""
    return [(z["ruta"], round(z["desde_s"], 3), round((c["ini"] + z["ini"]) / float(fps), 3), round(z["dur"] / float(fps), 3))
            for c in _capitulos(capitulos, fps, tipo) for z in c["trozos"]]


def plan_capitulos(tl, fps, tipo, capitulos, fin_f=None):
    """Lo que aplicar() pone en la película: la intro como siempre (plan) y una entrada por capítulo; la primera
    quita toda la música de la plantilla que no es de la intro (borrar) y las demás entran nuevas, con su volumen."""
    caps = _capitulos(capitulos, fps, tipo)
    if not caps:
        return []
    st = tl.GetStartFrame()
    borrar, pista_m, vol = [], None, None
    for t in range(1, tl.GetTrackCount("audio") + 1):
        pista = (tl.GetTrackName("audio", t) or "").upper()
        if not pista.startswith("MUSICA") or "BAJA" in pista or "INTRO" in pista:
            continue
        pista_m = pista_m or t
        grupos = []
        for it in sorted(tl.GetItemListInTrack("audio", t) or [], key=lambda x: x.GetStart()):
            nombre = it.GetName() or ""
            if vol is None:
                try:
                    vol = it.GetProperty("AudioVolume")
                except Exception:
                    vol = None
            if grupos and grupos[-1][1] == nombre and it.GetStart() - grupos[-1][3] <= 1:
                grupos[-1][3] = it.GetEnd()
            else:
                grupos.append([t, nombre, it.GetStart(), it.GetEnd()])
        for g in grupos:
            if fin_f and g[2] >= st + fin_f - MIN_S * fps:
                continue                         # aplicar ya quitó lo que empieza después del final
            borrar.append((g[0], g[1], g[2], min(g[3], st + fin_f) if fin_f else g[3]))
    if pista_m is None:
        return []
    intro = [p for p in plan(tl, fps, tipo, fin_f) if p.get("intro")]
    out = list(intro)
    for k, c in enumerate(caps):
        out.append({"pista": pista_m, "ini": c["ini"], "dur": c["dur"], "papel": c["papel"], "intro": False,
                    "nombre": "(capitulo %s)" % c["capitulo"], "trozos": c["trozos"],
                    "borrar": (borrar or None) if k == 0 else None, "cortada": None, "nueva": True,
                    "entra_f": None, "sale_f": None, "vol": vol})
    return out


def tramos_ritmo(tl, fps, tipo, de_plantilla, fin_f=None, seccion=None):
    """Los tramos de musica para medir el ritmo (ruta, desde_s, inicio_s, dur_s): los de la plantilla, con las canciones
    que se cambian ya cambiadas. La apertura no cuenta (igual que la intro de la plantilla). fin_f: ver plan()."""
    if fin_f:
        fin_s = fin_f / float(fps)
        de_plantilla = [(r, s, i, min(d, fin_s - i)) for r, s, i, d in de_plantilla if i < fin_s - 1.0]
    # (21-dic, mejora 2494) lo que ya suena en los otros videos del evento se mira UNA vez aquí y aplicar() reparte con
    # lo mismo: los cortes se ponen a los golpes de ESTAS canciones y tienen que ser las que luego se ponen
    _VISTO["usos"] = usos_evento(_video(tl, fps, fin_f))
    cambios = [p for p in plan(tl, fps, tipo, fin_f, seccion, usos=_VISTO["usos"]) if not p["intro"]]
    if not cambios:
        return de_plantilla
    if cambios[0].get("papel") == "1min":         # (2-dic) toda la música es esa canción: su ritmo, de principio a fin
        c = cambios[0]
        return [(z["ruta"], round(z["desde_s"], 3), round((c["ini"] + z["ini"]) / float(fps), 3),
                 round(z["dur"] / float(fps), 3)) for z in c["trozos"]]
    out = []
    for ruta, src, ini, dur in de_plantilla:
        c = next((p for p in cambios if abs(p["ini"] / float(fps) - ini) < 0.5), None)
        if c is None:
            out.append((ruta, src, ini, dur))
            continue
        for z in c["trozos"]:
            out.append((z["ruta"], round(z["desde_s"], 3), round((c["ini"] + z["ini"]) / float(fps), 3),
                        round(z["dur"] / float(fps), 3)))
    for c in cambios:                             # (3-dic) la parte nueva de una canción partida (seccion)
        if c.get("nueva"):
            for z in c["trozos"]:
                out.append((z["ruta"], round(z["desde_s"], 3), round((c["ini"] + z["ini"]) / float(fps), 3),
                            round(z["dur"] / float(fps), 3)))
    return sorted(out, key=lambda x: x[2])


def aplicar(tl, mp, carpeta_mp, fps, tipo=None, log=print, fin_f=None, seccion=None, capitulos=None):
    """Cambia las canciones en la linea del evento (activa y asentada). Devuelve cuantas canciones de plantilla cambio.
    fin_f (3-dic): el video largo acortado: la música de la plantilla que empieza después se quita.
    capitulos (mejora 2001): la película, una canción por capítulo (plan_capitulos)."""
    visto = _VISTO.pop("usos", None)             # (mejora 2494) lo que vio tramos_ritmo para este video (o None)
    cambios = (plan_capitulos(tl, fps, tipo, capitulos, fin_f) if capitulos else []) or \
        plan(tl, fps, tipo, fin_f, seccion, usos=visto)
    if not cambios:
        return 0
    st, hechos, items = tl.GetStartFrame(), 0, {}
    if fin_f:
        for t in range(1, tl.GetTrackCount("audio") + 1):
            pista = (tl.GetTrackName("audio", t) or "").upper()
            if pista.startswith("MUSICA") and "BAJA" not in pista:
                tarde = [x for x in tl.GetItemListInTrack("audio", t) or [] if x.GetStart() - st >= fin_f - MIN_S * fps]
                if tarde:
                    tl.SetTrackLock("audio", t, False)
                    tl.DeleteClips(tarde, False)
    try:
        hay = {os.path.normcase(c.GetClipProperty("File Path") or ""): c for c in carpeta_mp.GetClipList() or []}
        faltan = [r for r in sorted({z["ruta"] for p in cambios for z in p["trozos"]}) if os.path.normcase(r) not in hay]
        if faltan:
            mp.SetCurrentFolder(carpeta_mp)
            for c in mp.ImportMedia(faltan) or []:
                hay[os.path.normcase(c.GetClipProperty("File Path") or "")] = c
        items = hay
    except Exception as ex:
        log("AVISO: no se pudo traer la musica propia (%s): queda la de la plantilla." % ex)
        return 0
    pistas, puestos = 0, []                      # puestos: lo que ya suena (para cruzar la que entra)
    for p in cambios:
        if any(items.get(os.path.normcase(z["ruta"])) is None for z in p["trozos"]):
            continue
        try:
            tl.SetTrackLock("audio", p["pista"], False)
            if p.get("borrar"):                 # (2-dic) el tramo unido de un video corto: lo de todas sus pistas
                viejos = []
                for pista_b, nombre_b, a_b, b_b in p["borrar"]:
                    tl.SetTrackLock("audio", pista_b, False)
                    # (7-dic, VISTO en el de 30 min de la boda 27-nov, acortado a 22:31: la canción de la plantilla
                    # que cruzaba el nuevo final no se borraba —su tramo ya venía cortado en fin_f y ella seguía
                    # hasta 23:45—, el mix de la fiesta «no cabe sin pisar otra canción» y quedaron 2:15 sin música
                    # y 74 s de audio después de la imagen) la que llega al final acortado se borra entera
                    al_final = bool(fin_f) and b_b >= st + fin_f - 1
                    viejos += [x for x in tl.GetItemListInTrack("audio", pista_b) or []
                               if x.GetStart() >= a_b and (x.GetEnd() <= b_b or (al_final and x.GetStart() < b_b))
                               and (x.GetName() or "") == nombre_b]
                viejos.sort(key=lambda x: x.GetStart())
            else:
                # (3-dic) la canción que cruza el nuevo final: también su trozo que pasa de ahí
                viejos = [x for x in tl.GetItemListInTrack("audio", p["pista"]) or []
                          if x.GetStart() - st >= p["ini"] and (x.GetEnd() - st <= p["ini"] + p["dur"] or
                                                                 (p.get("cortada") and x.GetStart() - st < p["ini"] + p["dur"]))
                          and (x.GetName() or "") == p["nombre"]]
            if not viejos and not p.get("nueva"):
                continue
            fa = (viejos[0].GetFades() or {}).get("FadeIn", 0) if viejos else int(fps * 0.5)
            fo = (viejos[-1].GetFades() or {}).get("FadeOut", 0) if viejos else int(fps)
            vol = viejos[0].GetProperty("AudioVolume") if viejos else p.get("vol")
            if viejos and not tl.DeleteClips(viejos, False):
                continue
            n = len(p["trozos"])
            for j, z in enumerate(p["trozos"]):
                mpi = items[os.path.normcase(z["ruta"])]
                k = float(mpi.GetClipProperty("FPS") or fps) / float(fps)
                s0 = int(round(z["desde_s"] * fps * k))
                rec0 = st + p["ini"] + z["ini"]
                rec, pista_z, cruza = rec0, p["pista"], 0
                # (3-dic, la persona: «haz bien el corte de canciones, que no se note», «mejora las difuminaciones entre
                # canciones») TODA canción que entra donde termina otra (del mismo tramo o del tramo de antes) se cruza
                # con ella: en una pista de música libre, CRUCE_*_S antes; las dos se funden a la vez
                prev = None
                largo = z["dur"]
                if not p["intro"] and not (j == 0 and p.get("entra_f")):
                    # la última que sonó antes (aunque haya terminado antes de tiempo: si no, quedaba un silencio)
                    cerca = [q for q in puestos if not q["intro"] and rec0 - int(60 * fps) <= q["fin"]
                             <= rec0 + int(CRUCE_SUAVE_S * fps)]
                    prev = max(cerca, key=lambda q: q["fin"]) if cerca else None
                if prev is not None and rec0 - prev["fin"] > int(1.5 * fps) and \
                        _suena(tl, prev["fin"], rec0 - int(0.5 * fps)):
                    prev = None                      # (3-dic) en ese hueco ya suena otra: no hay silencio que tapar
                if prev is not None and prev["fin"] > rec0:
                    # ya se pisan (la plantilla las cruza): ese solape es el cruce, en otra pista
                    solape = min(prev["fin"] - rec0, int(0.4 * z["dur"]))
                    libres = [t for t in _pistas_libres(tl, rec0, rec0 + z["dur"]) if t != prev["pista"]]
                    if libres and solape >= int(0.5 * fps):
                        pista_z = pista_z if pista_z in libres else libres[0]
                        cruza = solape
                    prev = prev if cruza else None
                elif prev is not None:
                    cr = int((CRUCE_FIESTA_S if p["papel"] == "fiesta" else CRUCE_SUAVE_S) * fps)
                    if prev["natural"]:              # la de antes termina sola: la nueva entra sobre su cola
                        cr = min(cr, int(CRUCE_NATURAL_S * fps))
                    cr = min(cr, int(0.4 * prev["dur"]), int(0.4 * z["dur"]))
                    inicio = min(rec0, prev["fin"]) - cr     # la nueva suena junto con los últimos `cr` de la anterior
                    libres = [t for t in _pistas_libres(tl, inicio, rec0 + z["dur"]) if t != prev["pista"]]
                    alt = pista_z if pista_z in libres else (libres[0] if libres else None)
                    if alt is not None and cr >= int(0.5 * fps):
                        antes_f = rec0 - inicio
                        if s0 >= int(round(antes_f * k)):    # tiene música antes de su entrada: se usa
                            s0 -= int(round(antes_f * k))
                        # si no (empieza en su segundo 0), la canción entera se adelanta: suena hasta donde tenga
                        disp = int((medidas(z["ruta"])[1] - s0 / (fps * k)) * fps)
                        largo = max(int(fps), min(rec0 + z["dur"] - inicio, disp))
                        pista_z, cruza, rec = alt, min(cr, largo // 2), inicio
                # (3-dic, VISTO en el de 3 min del XV 21-nov: la romántica y la fiesta en la MISMA pista se pisaban 2 s y
                # DaVinci borró la romántica entera: 80 s sin música) nunca encima de otra: otra pista libre o, si no
                # hay, desde donde termina la que está
                ocupa = [x for x in tl.GetItemListInTrack("audio", pista_z) or []
                         if x.GetStart() < rec + largo and x.GetEnd() > rec]
                if ocupa:
                    otras = [t for t in _pistas_libres(tl, rec, rec + largo)
                             if prev is None or t != prev["pista"]]
                    if otras:
                        pista_z = otras[0]
                    else:
                        corre = max(x.GetEnd() for x in ocupa) - rec
                        if corre >= largo - int(fps):
                            log("AVISO: %s no cabe sin pisar otra canción." % os.path.basename(z["ruta"]))
                            continue
                        rec, s0, largo = rec + corre, s0 + int(round(corre * k)), largo - corre
                nuevo = mp.AppendToTimeline([{"mediaPoolItem": mpi, "startFrame": s0,
                                              "endFrame": s0 + int(round(largo * k)), "mediaType": 2,
                                              "trackIndex": pista_z, "recordFrame": rec}]) or []
                if not nuevo:
                    log("AVISO: no se pudo poner %s en la linea." % os.path.basename(z["ruta"]))
                    continue
                y = nuevo[0]
                if cruza:
                    try:
                        prev["item"].SetFades({"FadeIn": prev["entra"], "FadeOut": cruza})
                    except Exception:
                        pass
                if vol is not None:
                    y.SetProperty("AudioVolume", float(vol))
                # la intro y las pistas seguidas entran en su primer golpe; la que se corta antes de su final, se apaga
                # (medido en los 4 estilos: con el fundido de 1 s de la plantilla quedaba un hueco de -27 a -35 dB al
                # pasar de la intro a la romantica) la pista propia empieza en su primer golpe: entra casi de golpe
                entra = 0 if p["intro"] or j else min(int(fa), 6)
                if j and not p["trozos"][j - 1]["natural"]:
                    entra = int(fps * 0.5)
                sale = int(max(fo, fps)) if j == n - 1 else (int(fps * 0.4) if z["natural"] else int(fps * 1.5))
                if j == 0 and p.get("entra_f"):     # (3-dic) el cruce con la canción de antes
                    entra = int(p["entra_f"])
                if j == n - 1 and p.get("sale_f"):
                    sale = int(p["sale_f"])
                if z.get("final"):                  # (1.8.7) el video termina con la cancion, que se apaga suave
                    # (3-dic) en el video largo, igual que el fundido a negro de su último plano
                    largo_v = p["ini"] + p["dur"] >= 600 * fps
                    fin_s = (p["ini"] + p["dur"]) / float(fps)
                    sale = int(max(sale, (FINAL_FUNDIDO_LARGO_S if largo_v else FINAL_FUNDIDO_CORTO_S if fin_s > 90
                                          else FINAL_FUNDIDO_S) * fps))
                if cruza:
                    entra = cruza
                y.SetFades({"FadeIn": entra, "FadeOut": sale})
                puestos.append({"fin": rec + largo, "item": y, "entra": entra, "pista": pista_z,
                                "natural": z["natural"], "dur": largo, "intro": p["intro"]})
                pistas += 1
            hechos += 1
        except Exception as ex:
            log("AVISO: musica propia, %s: %s" % (p["papel"], ex))
    if hechos:
        log("Música propia (%s): %d canciones de la plantilla cambiadas por %d pistas originales (%s)." % (
            estilo_elegido(tipo), hechos, pistas, ", ".join(sorted({p["papel"] for p in cambios}))))
        avisar_derechos({z["ruta"] for p in cambios for z in p["trozos"]}, log)
        # (21-dic, mejora 2494) las canciones de este video quedan apuntadas: el siguiente del evento estrena otras
        _anotar_usos(_video(tl, fps, fin_f), {z["ruta"] for p in cambios if not p["intro"] for z in p["trozos"]})
    return hechos


def con_derechos(ruta):
    """(15-dic, mejora 273 de las 200) Una canción con derechos: por la regla de la casa lleva « - » y su título en el
    nombre («ARTISTA - TITULO.mp3»); las pistas originales del programa, no."""
    return " - " in os.path.splitext(os.path.basename(ruta or ""))[0]


def avisar_derechos(rutas_m, log=print):
    """Avisa una vez por armado si suena una canción con derechos (las redes pueden silenciar o bloquear el video)."""
    try:
        import mejoras
        if not mejoras.activa(273):
            return []
    except Exception:
        pass
    malas = sorted({os.path.splitext(os.path.basename(r))[0] for r in rutas_m if con_derechos(r)})
    if malas:
        log("AVISO: suena%s con derechos (%s): en Instagram, Facebook o YouTube pueden silenciar o bloquear el video; "
            "para subirlo a redes, mejor una pista original." % ("n canciones" if len(malas) > 1 else " una canción",
                                                                ", ".join(malas[:3])))
    return malas
